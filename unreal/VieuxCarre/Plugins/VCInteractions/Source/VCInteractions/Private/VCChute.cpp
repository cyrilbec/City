// Saut (Espace), franchissement des garde-corps et des murets, chutes et réceptions selon la hauteur, mains qui écartent la végétation.
// Même principe que les bancs : un second mannequin masqué joue l'animation, ABP_Camille en copie la pose (InterAlpha) ; la capsule est conduite ici.
#include "VCInteractionSousSysteme.h"
#include "VCPoseAnim.h"

#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimSequence.h"
#include "AnimationRuntime.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"
#include "UObject/UnrealType.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCChute, Log, All);

static TAutoConsoleVariable<int32> CVarSaut(TEXT("vc.saut"), 1, TEXT("Camille : saut, franchissement et réceptions animées (1) ou non (0)."));
static TAutoConsoleVariable<int32> CVarBroussaille(TEXT("vc.broussaille"), 1, TEXT("Camille écarte la végétation des mains (1) ou non (0)."));

// ------------------------------------------------------------------ lecteur de pose
struct FVCPoseProxy : public FAnimInstanceProxy
{
	explicit FVCPoseProxy(UAnimInstance* I) : FAnimInstanceProxy(I) {}
	UAnimSequence* S0 = nullptr;
	UAnimSequence* S1 = nullptr;
	float T0 = 0.f, T1 = 0.f, P = 1.f;

	virtual void PreUpdate(UAnimInstance* I, float Dt) override
	{
		FAnimInstanceProxy::PreUpdate(I, Dt);
		const UVCPoseAnim* A = CastChecked<UVCPoseAnim>(I);
		S0 = A->S0; S1 = A->S1; T0 = A->T0; T1 = A->T1; P = FMath::SmoothStep(0.f, 1.f, A->Poids);
	}
	virtual bool Evaluate(FPoseContext& Sortie) override
	{
		if (!S1) { Sortie.ResetToRefPose(); return true; }
		auto Lire = [](UAnimSequence* S, float T, FPoseContext& C)
		{
			C.ResetToRefPose();
			FAnimationPoseData D(C);
			S->GetAnimationPose(D, FAnimExtractContext(double(T), true));
		};
		if (!S0 || P >= 1.f) { Lire(S1, T1, Sortie); return true; }
		FPoseContext A(Sortie), B(Sortie);
		Lire(S0, T0, A);
		Lire(S1, T1, B);
		const FAnimationPoseData Da(A), Db(B);
		FAnimationPoseData Ds(Sortie);
		FAnimationRuntime::BlendTwoPosesTogether(Da, Db, 1.f - P, Ds);
		return true;
	}
};

FAnimInstanceProxy* UVCPoseAnim::CreateAnimInstanceProxy() { return new FVCPoseProxy(this); }
float UVCPoseAnim::Duree() const { return S1 ? S1->GetPlayLength() : 0.f; }

void UVCPoseAnim::Jouer(UAnimSequence* S, float Debut, float Fondu, float InVitesse, bool bInBoucle)
{
	S0 = S1; T0 = T1; Vitesse0 = Vitesse; bBoucle0 = bBoucle;
	S1 = S; T1 = Debut; Vitesse = InVitesse; bBoucle = bInBoucle;
	DureeFondu = Fondu;
	Poids = S0 && Fondu > 0.f ? 0.f : 1.f;
}

void UVCPoseAnim::Avancer(float Dt)
{
	auto Pas = [Dt](UAnimSequence* S, float& T, float V, bool bB)
	{
		if (!S) return;
		T += Dt * V;
		const float L = S->GetPlayLength();
		T = bB ? FMath::Fmod(T, FMath::Max(L, 0.01f)) : FMath::Min(T, L);
	};
	Pas(S0, T0, Vitesse0, bBoucle0);
	Pas(S1, T1, Vitesse, bBoucle);
	Poids = DureeFondu > 0.f ? FMath::Min(1.f, Poids + Dt / DureeFondu) : 1.f;
}

// ------------------------------------------------------------------ animations
namespace
{
	const TCHAR* DOSSIER = TEXT("/Game/Characters/UEFN_Mannequin/Animations/");
	FTransform RacineA(const UAnimSequence* S, float T)
	{
		return S ? S->ExtractRootTrackTransform(FAnimExtractContext((double)FMath::Clamp(T, 0.f, S->GetPlayLength())), nullptr) : FTransform::Identity;
	}
}

UAnimSequence* UVCInteractionSousSysteme::AnimVol(const TCHAR* Nom)
{
	if (const TObjectPtr<UAnimSequence>* S = AnimsVol.Find(Nom)) return *S;
	const FString N(Nom);
	FString Court = N;
	int32 I;
	if (N.FindLastChar(TEXT('/'), I)) Court = N.Mid(I + 1);
	UAnimSequence* S = LoadObject<UAnimSequence>(nullptr, *(FString(DOSSIER) + N + TEXT(".") + Court), nullptr, LOAD_NoWarn);
	if (!S) UE_LOG(LogVCChute, Warning, TEXT("animation absente : %s (unreal/scripts/chutes.py)"), Nom);
	AnimsVol.Add(Nom, S);
	return S;
}

bool UVCInteractionSousSysteme::JouerVol(const TCHAR* Nom, float T0, float InFondu, float Vitesse, bool bBoucle)
{
	UAnimSequence* S = AnimVol(Nom);
	if (!S || !PrepareMeshInter()) return false;
	USkeletalMeshComponent* M = MeshInter.Get();
	UVCPoseAnim* A = Cast<UVCPoseAnim>(M->GetAnimInstance());
	if (!A)
	{
		M->SetAnimInstanceClass(UVCPoseAnim::StaticClass());
		A = Cast<UVCPoseAnim>(M->GetAnimInstance());
	}
	if (!A) return false;
	if (Alpha <= 0.02f) A->S1 = nullptr;           // rien d'affiché : pas de fondu avec une ancienne pose
	A->Jouer(S, T0, InFondu, Vitesse, bBoucle);
	AlphaVise = 1.f;
	return true;
}

UVCPoseAnim* UVCInteractionSousSysteme::PoseVol() const { return MeshInter.IsValid() ? Cast<UVCPoseAnim>(MeshInter->GetAnimInstance()) : nullptr; }

void UVCInteractionSousSysteme::BloquerMarche(bool bOui)
{
	if (bOui == bMarcheBloquee) return;
	if (APlayerController* PC = Perso.IsValid() ? Cast<APlayerController>(Perso->GetController()) : nullptr)
	{
		PC->SetIgnoreMoveInput(bOui);
		bMarcheBloquee = bOui;
	}
}

// ------------------------------------------------------------------ saut et franchissement
void UVCInteractionSousSysteme::Sauter()
{
	if (CVarSaut.GetValueOnGameThread() == 0 || !TrouverCamille() || EnConversation()) return;
	if (Etat_ != EEtat::Libre && Etat_ != EEtat::Retour) return;
	ACharacter* C = Perso.Get();
	UCharacterMovementComponent* Cm = C->GetCharacterMovement();
	if (!Cm || !Cm->IsMovingOnGround()) return;
	const float Vit = Cm->Velocity.Size2D();
	const FVector F = Vit > 60.f ? Cm->Velocity.GetSafeNormal2D() : C->GetActorForwardVector().GetSafeNormal2D();
	const FVector L = C->GetActorLocation();
	const float Demi = C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	const float Pied = L.Z - Demi;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(VCSaut), false, C);
	if (Enfant.IsValid() && Enfant->GetChildActor()) Q.AddIgnoredActor(Enfant->GetChildActor());
	UWorld* W = GetWorld();
	// muret ou garde-corps devant : dessus entre 50 et 135 cm, passage libre au-dessus
	float Debut = -1.f, Fin = -1.f, Haut = 0.f;
	const FCollisionShape Bille = FCollisionShape::MakeSphere(7.f);
	for (float D = 20.f; D <= 175.f; D += 7.f)
	{
		FHitResult H;
		const FVector A = FVector(L.X, L.Y, Pied + 168.f) + F * D;
		const bool bT = W->SweepSingleByChannel(H, A, A - FVector(0, 0, 160.f), FQuat::Identity, ECC_Pawn, Bille, Q);
		const float Z = bT ? H.ImpactPoint.Z - Pied : 0.f;
		if (bT && (H.bStartPenetrating || Z > 135.f)) { if (Debut < 0.f) break; Fin = -1.f; Debut = -1.f; break; }
		if (Z > 50.f)
		{
			if (Debut < 0.f && D > 125.f) break;
			if (Debut < 0.f) Debut = D;
			Fin = D; Haut = FMath::Max(Haut, Z);
		}
		else if (Debut >= 0.f) break;
	}
	if (Debut >= 0.f && Fin - Debut < 90.f)
	{
		const FVector Arr = L + F * (Fin + 48.f);
		FHitResult H;
		const FVector Cote(0, 0, Haut + 24.f);
		const bool bBouche = W->SweepSingleByChannel(H, FVector(L.X, L.Y, L.Z) + Cote, Arr + Cote, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(20.f, 48.f), Q);
		if (!bBouche)
		{
			const bool bCourse = Vit > 260.f;
			if (JouerVol(bCourse ? TEXT("Traversal/Vault/M_Relaxed_Traversal_Vault_1_0_run_F_Lfoot") : TEXT("Traversal/Vault/M_Relaxed_Traversal_Vault_1_0_stand_F_Lfoot"), bCourse ? 0.6f : 0.f, 0.f, 1.f, false))
			{
				FrA = L; FrB = Arr; FrHaut = Haut; FrMilieu = (Debut + Fin) * 0.5f;
				FrT0 = bCourse ? 0.6f : 0.f; FrT1 = bCourse ? 1.4f : 0.86f;
				VitVol = F * FMath::Max(Vit * 0.7f, 170.f);
				Cm->StopMovementImmediately();
				Cm->SetMovementMode(MOVE_Flying);
				C->SetActorRotation(F.Rotation());
				C->GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Ignore);
				C->GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Ignore);
				BloquerMarche(true);
				Fondu = 0.14f;
				Vol_ = EVol::Franchir; Etat_ = EEtat::Vol; TEtat = 0.0;
				Noter(FString::Printf(TEXT("franchit %.0f cm à %.0f cm"), Haut, Debut));
				return;
			}
		}
	}
	const bool bElan = Vit > 200.f;
	JouerVol(bElan ? TEXT("Jump/M_Neutral_Jump_F_Start_Run_Lfoot") : TEXT("Jump/M_Relaxed_Jump_F_Start_Stand_Lfoot"), bElan ? 0.1f : 0.5f, 0.f, bElan ? 1.f : 1.4f, false);
	Fondu = 0.1f;
	VitVol = F * (Vit > 60.f ? Vit : 0.f);
	Vol_ = EVol::Elan; Etat_ = EEtat::Vol; TEtat = 0.0;
	Cible = Proposee = BaieProposee = INDEX_NONE;
	Noter(TEXT("saute"));
}

void UVCInteractionSousSysteme::Noter(const FString& Mot)
{
	DernierMot = Mot;
	Historique.Add(Mot);
	UE_LOG(LogVCChute, Display, TEXT("%s"), *Mot);
}

/** À chaque image, avant les états : perte du sol, limite de la boiterie. */
void UVCInteractionSousSysteme::GuetterChute(float Dt)
{
	ACharacter* C = Perso.Get();
	UCharacterMovementComponent* Cm = C->GetCharacterMovement();
	if (!Cm) return;
	if (Lente > 0.f && Etat_ == EEtat::Libre)      // elle s'est fait mal : elle marche doucement un moment
	{
		Lente -= Dt;
		if (FBoolProperty* P = FindFProperty<FBoolProperty>(C->GetClass(), TEXT("bLent"))) P->SetPropertyValue_InContainer(C, Lente > 0.f);
	}
	const float Z = C->GetActorLocation().Z;
	if (!Cm->IsFalling() || bMobile)
	{
		if (AirT > 0.f) HChute = ZHaut - Z;        // gardée : l'état Air ne lit le contact qu'ensuite
		AirT = 0.f; ZHaut = Z;
		return;
	}
	if (AirT <= 0.f) ZHaut = Z;
	AirT += Dt;
	ZHaut = FMath::Max(ZHaut, Z);
	if (CVarSaut.GetValueOnGameThread() == 0 || (Etat_ != EEtat::Libre && Etat_ != EEtat::Retour) || AirT < 0.12f) return;
	FHitResult H;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(VCChute), false, C);
	const float Pied = C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	const FVector A = C->GetActorLocation();
	if (GetWorld()->LineTraceSingleByChannel(H, A, A - FVector(0, 0, Pied + 55.f), ECC_Pawn, Q)) return;   // une marche ou un trottoir
	if (!JouerVol(TEXT("Jump/M_Relaxed_Jump_Loop_Fall"), 0.f, 0.f, 1.f, true)) return;
	Fondu = 0.25f;
	Vol_ = EVol::Air; Etat_ = EEtat::Vol; TEtat = 0.0;
	Noter(TEXT("tombe"));
}

void UVCInteractionSousSysteme::Recevoir()
{
	ACharacter* C = Perso.Get();
	UCharacterMovementComponent* Cm = C->GetCharacterMovement();
	const float H = HChute;
	const float Vit = FMath::Max(float(Cm->Velocity.Size2D()), VitAir);
	const bool bMarche = ToucheMarche() || bMarcheEssai;
	const TCHAR* N;
	float V = 1.f, Fd = 0.09f, T0 = 0.f;           // T0 : juste avant le contact dans l'animation (journal de chutes.py)
	bRacine = true; SortieLibre = 0.45f; Vol_ = EVol::Sol;
	if (H < 180.f)
	{
		const bool bC = bMarche && Vit > 200.f;
		N = bC ? TEXT("Jump/M_Neutral_Jump_F_Land_Run_Light_Lfoot") : TEXT("Jump/M_Relaxed_Jump_F_Land_Stand_Light_Lfoot");
		bRacine = false; T0 = 0.47f; SortieLibre = 0.22f;
	}
	else if (H < 290.f)
	{
		const bool bC = bMarche && Vit > 200.f;
		N = bC ? TEXT("Jump/M_Neutral_Jump_F_Land_Run_Heavy_Lfoot") : TEXT("Jump/M_Relaxed_Jump_F_Land_Stand_Heavy_Lfoot");
		T0 = bC ? 0.98f : 0.93f; SortieLibre = bC ? 0.45f : 0.75f;
	}
	else if (H < 620.f)
	{
		const bool bRoule = Vit > 210.f;           // de l'élan : elle roule ; sinon elle s'accroupit, mains au sol
		N = bRoule ? TEXT("Jump/M_Neutral_Jump_F_Land_Roll_Lfoot") : TEXT("Jump/M_Relaxed_Jump_F_Land_Stand_Heavy_Lfoot");
		V = bRoule ? 1.f : 0.72f; T0 = bRoule ? 0.95f : 0.93f; SortieLibre = bRoule ? 1.05f : 1.5f;
		Lente = bRoule ? 2.5f : 5.f;
	}
	else                                           // trop haut : elle reste à terre, puis se relève
	{
		N = TEXT("Ragdoll/M_ragdoll_getup_stand_F");
		V = 0.f; SortieLibre = 99.f; Lente = 9.f; Fd = 0.16f; Vol_ = EVol::ATerre;
	}
	if (!JouerVol(N, T0, Fd, V, false)) { Cesser(); return; }
	BloquerMarche(H >= 180.f);
	if (H >= 180.f) Cm->Velocity = FVector::ZeroVector;
	TEtat = 0.0;
	const float Force = FMath::GetMappedRangeValueClamped(FVector2f(30.f, 500.f), FVector2f(0.25f, 1.f), H);
	static const TCHAR* SONS[] = { TEXT("02"), TEXT("06"), TEXT("12"), TEXT("15") };
	const FString Nom = FString(TEXT("Foley_fs_1p_sneaker_concrete_land_")) + SONS[FMath::RandRange(0, 3)];
	if (USoundBase* S = LoadObject<USoundBase>(nullptr, *(TEXT("/Game/Audio/Foley/SoundWaves/Sneaker/Concrete/") + Nom + TEXT(".") + Nom), nullptr, LOAD_NoWarn))
	{
		UGameplayStatics::PlaySoundAtLocation(this, S, C->GetActorLocation() - FVector(0, 0, 80), Force, FMath::GetMappedRangeValueClamped(FVector2f(100.f, 600.f), FVector2f(1.05f, 0.72f), H));
	}
	Noter(FString::Printf(TEXT("réception : %.0f cm, élan %.0f cm/s, %s"), H, Vit, N));
}

/** Fin du vol : le motion matching reprend. */
void UVCInteractionSousSysteme::Cesser()
{
	BloquerMarche(false);
	if (ACharacter* C = Perso.Get())
	{
		C->GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
		C->GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Block);
	}
	Vol_ = EVol::Rien;
	AlphaVise = 0.f;
	Fondu = 0.3f;
	Etat_ = EEtat::Retour;
	TEtat = 0.0;
}

void UVCInteractionSousSysteme::TickVol(float Dt)
{
	ACharacter* C = Perso.Get();
	UCharacterMovementComponent* Cm = C->GetCharacterMovement();
	UVCPoseAnim* A = PoseVol();
	if (!A || !Cm) { Cesser(); return; }
	const float Avant = A->Temps();
	A->Avancer(Dt);
	switch (Vol_)
	{
	case EVol::Elan:                               // appui, puis détente
		if (TEtat > 0.13)
		{
			C->LaunchCharacter(VitVol + FVector(0, 0, 370.f), true, true);
			AirT = 0.01f; ZHaut = C->GetActorLocation().Z;
			Vol_ = EVol::Air; TEtat = 0.0;
		}
		break;
	case EVol::Franchir:
	{
		// la capsule suit la racine de l'animation : avance recalée pour que l'appui des mains (racine vers y = 40) tombe sur la lisse, hauteur à l'échelle de l'obstacle
		const FVector R = RacineA(A->Courante(), A->Temps()).GetLocation(), R0 = RacineA(A->Courante(), FrT0).GetLocation(), R1 = RacineA(A->Courante(), FrT1).GetLocation();
		const float D = FVector::Dist2D(FrA, FrB);
		const float X = R.Y < 40.0 ? FMath::GetMappedRangeValueClamped(FVector2f(R0.Y, 40.f), FVector2f(0.f, FrMilieu), float(R.Y)) : FMath::GetMappedRangeValueClamped(FVector2f(40.f, R1.Y), FVector2f(FrMilieu, D), float(R.Y));
		C->SetActorLocation(FMath::Lerp(FrA, FrB, X / FMath::Max(D, 1.f)) + FVector(0, 0, FMath::Max(0.0, R.Z) * FrHaut / 100.0), false, nullptr, ETeleportType::None);
		const float U = A->Temps() >= FrT1 ? 1.f : 0.f;
		if (U >= 1.f)
		{
			C->GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
			C->GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Block);
			BloquerMarche(false);
			Cm->SetMovementMode(MOVE_Falling);
			Cm->Velocity = VitVol;
			AirT = 0.01f; ZHaut = C->GetActorLocation().Z;
			Vol_ = EVol::Air; TEtat = 0.0;
		}
		break;
	}
	case EVol::Air:
	{
		const FVector V = Cm->Velocity;
		if (Cm->IsFalling())
		{
			VitAir = V.Size2D();
			const bool bLoin = V.Z < -820.f;       // plus de 3,5 m : elle perd l'équilibre, bras écartés
			const TCHAR* N = bLoin ? TEXT("Ragdoll/M_ragdoll_flail_legsFirst") : TEXT("Jump/M_Relaxed_Jump_Loop_Fall");
			if ((V.Z < -120.f || TEtat > 0.55) && A->Courante() != AnimVol(N)) JouerVol(N, 0.f, bLoin ? 0.35f : 0.22f, 1.f, true);
			if (TEtat > 12.0) Cesser();
			break;
		}
		if (Cm->IsMovingOnGround()) Recevoir();
		else if (TEtat > 0.3) Cesser();            // eau, ou mouvement coupé par autre chose
		break;
	}
	case EVol::ATerre:
		Cm->Velocity = FVector::ZeroVector;
		if (A->Vitesse <= 0.f && TEtat > 1.7) A->Vitesse = 0.9f;
		if (A->Temps() > A->Duree() - 0.35f) Cesser();
		break;
	case EVol::Sol:
	{
		if (bRacine)
		{
			// le déplacement de l'animation (roulade, pas de rattrapage) passe par la vitesse : sol, murs et marches restent respectés
			const FTransform R0 = RacineA(A->Courante(), Avant), R1 = RacineA(A->Courante(), A->Temps());
			const FVector Dl = R0.InverseTransformPosition(R1.GetLocation());
			const FVector Dm = MeshMM->GetComponentQuat().RotateVector(FVector(Dl.X, Dl.Y, 0.0));
			if (Dt > 1e-4f) Cm->Velocity = FVector(Dm.X, Dm.Y, 0.0).GetClampedToMaxSize(620.f * Dt) / Dt;
		}
		const bool bMarche = ToucheMarche() || bMarcheEssai;
		if ((TEtat > SortieLibre && bMarche) || A->Temps() > A->Duree() - 0.3f) Cesser();
		if (Cm->IsFalling() && AirT > 0.2f) { BloquerMarche(false); Vol_ = EVol::Air; TEtat = 0.0; }
		break;
	}
	default:
		Cesser();
	}
}

// ------------------------------------------------------------------ mains dans la végétation
void UVCInteractionSousSysteme::Broussaille(float Densite) { BrDens = Densite; BrVu = Horloge; }

float UVCInteractionSousSysteme::Mains(FVector& G, FVector& D) const
{
	if (!Corps.IsValid() || BrAlpha < 0.02f) return 0.f;
	G = Corps->GetBoneLocation(TEXT("hand_l")); D = Corps->GetBoneLocation(TEXT("hand_r"));
	return BrAlpha;
}

void UVCInteractionSousSysteme::TickBroussaille(float Dt)
{
	USkeletalMeshComponent* B = Corps.Get();
	ACharacter* C = Perso.Get();
	if (!B || !C) return;
	const float Vit = C->GetVelocity().Size2D();
	const bool bLibre = (Etat_ == EEtat::Libre || (Etat_ == EEtat::Retour && AccAlpha <= 0.f)) && MainAlpha <= 0.f && !EnConversation();
	const float Dens = Horloge - BrVu < 0.2 && CVarBroussaille.GetValueOnGameThread() != 0 ? BrDens : 0.f;
	const float Vise = bLibre && Vit > 35.f ? FMath::SmoothStep(0.25f, 0.8f, Dens) * 0.92f : 0.f;
	BrAlpha = bLibre ? FMath::FInterpTo(BrAlpha, Vise, Dt, Vise > BrAlpha ? 5.f : 2.8f) : FMath::FInterpConstantTo(BrAlpha, 0.f, Dt, 5.f);
	if (BrAlpha < 0.01f) { BrAlpha = Vise > 0.f ? BrAlpha : 0.f; if (BrAlpha <= 0.f) return; }
	BrPhase = FMath::Frac(BrPhase + Dt * FMath::GetMappedRangeValueClamped(FVector2f(60.f, 450.f), FVector2f(0.42f, 0.95f), Vit));
	const FVector F = C->GetActorForwardVector(), T = C->GetActorRightVector(), Z(0, 0, 1);
	auto Bras = [&](const TCHAR* Cote, float S, float Dec, FVector& Main, FVector& Coude, FRotator& Poignet)
	{
		const FVector E = B->GetBoneLocation(*FString::Printf(TEXT("upperarm_%s"), Cote));
		const float Long = FVector::Dist(E, B->GetBoneLocation(*FString::Printf(TEXT("lowerarm_%s"), Cote))) * 2.f;
		const float K = Long / 52.f;
		// un tour : la main part du milieu devant la poitrine, écarte vers l'extérieur, revient plus bas et plus près
		const float U = FMath::Frac(BrPhase + Dec);
		const bool bEcarte = U < 0.58f;
		const float X = bEcarte ? FMath::SmoothStep(0.f, 1.f, U / 0.58f) : 1.f - FMath::SmoothStep(0.f, 1.f, (U - 0.58f) / 0.42f);
		const float Creux = bEcarte ? 0.f : FMath::Sin((U - 0.58f) / 0.42f * PI);
		const float Lat = FMath::Lerp(-13.f, 24.f, X), Av = FMath::Lerp(40.f, 30.f, X) - 13.f * Creux, H = FMath::Lerp(-6.f, -13.f, X) - 13.f * Creux + 2.5f * FMath::Sin(Horloge * 2.3f + Dec * 9.f);
		Main = E + (F * Av + T * S * Lat + Z * H) * K;
		Coude = E + F * 6.f + T * S * 34.f - Z * 38.f;
		const int32 I = B->GetBoneIndex(*FString::Printf(TEXT("hand_%s"), Cote));
		if (I != INDEX_NONE && B->GetSkinnedAsset()) Poignet = B->GetSkinnedAsset()->GetRefSkeleton().GetRefBonePose()[I].Rotator();
	};
	Bras(TEXT("l"), -1.f, 0.f, AccMainG, AccCoudeG, PoignetG);
	Bras(TEXT("r"), 1.f, 0.5f, AccMainD, AccCoudeD, PoignetD);
	AccBuste1 = FQuat::Identity;
	AccBuste2 = FQuat::Identity;
}
