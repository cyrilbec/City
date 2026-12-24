#include "VCPhysiqueSousSysteme.h"

#include "Animation/AnimInstance.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/ChildActorComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "PhysicsEngine/ConstraintInstance.h"
#include "Animation/Skeleton.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "Sound/SoundBase.h"
#include "UObject/UnrealType.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCPhysique, Log, All);

static TAutoConsoleVariable<int32> CVarPhys(TEXT("vc.physique"), 0, TEXT("Ragdoll actif (1 : actif ; 0 : tout coupé, défaut tant que les défauts du bayou ne sont pas vérifiés corrigés)."));
static TAutoConsoleVariable<int32> CVarLeger(TEXT("vc.physique.leger"), 1, TEXT("Réaction permanente du buste, des bras et de la tête."));
static TAutoConsoleVariable<float> CVarPoids(TEXT("vc.physique.leger.poids"), 0.55f, TEXT("Part de physique en mode léger (0..1)."));
static TAutoConsoleVariable<float> CVarInertie(TEXT("vc.physique.inertie"), 2.2f, TEXT("Gain de l'accélération de la capsule sur le haut du corps."));
static TAutoConsoleVariable<int32> CVarChocs(TEXT("vc.physique.chocs"), 1, TEXT("Chocs contre les murs, les meubles, les passants, les voitures."));
static TAutoConsoleVariable<float> CVarDureeChoc(TEXT("vc.physique.choc.duree"), 0.4f, TEXT("Retour après un choc (s)."));
static TAutoConsoleVariable<float> CVarGros(TEXT("vc.physique.desequilibre"), 330.f, TEXT("Vitesse d'impact (cm/s) à partir de laquelle elle perd l'équilibre."));
static TAutoConsoleVariable<float> CVarChute(TEXT("vc.physique.chute"), 590.f, TEXT("Hauteur de chute (cm) qui la met à terre (VCChute : 620 ; 0 : jamais)."));
static TAutoConsoleVariable<float> CVarEscalier(TEXT("vc.physique.escalier"), 170.f, TEXT("Hauteur de chute (cm) qui la met à terre si le sol est en marches ou en pente (0 : jamais)."));
static TAutoConsoleVariable<int32> CVarPassants(TEXT("vc.physique.passants"), 1, TEXT("Les passants bousculés encaissent aussi."));
static TAutoConsoleVariable<float> CVarDistance(TEXT("vc.physique.passants.distance"), 800.f, TEXT("Au-delà (cm), aucun passant n'est simulé."));
static TAutoConsoleVariable<int32> CVarJournal(TEXT("vc.physique.journal"), 0, TEXT("Écrit les évènements au journal."));

namespace
{
	const TCHAR* PHYS_CAMILLE = TEXT("/Game/Physique/PA_CamillePhysique.PA_CamillePhysique");
	const TCHAR* PHYS_PASSANT = TEXT("/Game/Characters/UEFN_Mannequin/Rigs/PA_UEFN_Mannequin.PA_UEFN_Mannequin");
	const TCHAR* RELEVE_FACE = TEXT("/Game/Characters/UEFN_Mannequin/Animations/Ragdoll/M_ragdoll_getup_stand_F.M_ragdoll_getup_stand_F");
	const TCHAR* RELEVE_DOS = TEXT("/Game/Characters/UEFN_Mannequin/Animations/Ragdoll/M_ragdoll_getup_stand_B.M_ragdoll_getup_stand_B");
	/** Haut du bras gauche : squelette du mannequin (MetaHuman, UEFN) ou Biped des passants ; NAME_None si ni l'un ni l'autre. */
	FName BrasGauche(const USkeletalMeshComponent* M)
	{
		for (const TCHAR* N : { TEXT("upperarm_l"), TEXT("Bip01-L-UpperArm") })
		{
			if (M->GetBoneIndex(N) != INDEX_NONE) return FName(N);
		}
		return NAME_None;
	}

	/** Le mélange physique parallèle échange les tampons d'os avec ceux de l'évaluation d'animation : essai du bayou, le corps de
	 *  Camille se retrouvait avec 0 os (lue à l'origine au relevé, puis plantage). Mélange sur le fil de jeu tant que le ragdoll est prêt. */
	void MelangeParallele(bool bCoupe)
	{
		static int32 Avant = -1;
		IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(TEXT("a.ParallelBlendPhysics"));
		if (!V) return;
		if (bCoupe && Avant < 0) { Avant = V->GetInt(); V->Set(0, ECVF_SetByCode); }
		else if (!bCoupe && Avant >= 0) { V->Set(Avant, ECVF_SetByCode); Avant = -1; }
	}

	/** Faux si le maillage n'a pas de pose lisible à cet instant. */
	bool PoseLisible(const USkeletalMeshComponent* M)
	{
		return M && M->GetSkeletalMeshAsset() && M->GetNumComponentSpaceTransforms() == M->GetSkeletalMeshAsset()->GetRefSkeleton().GetNum();
	}

	const TCHAR* MANNEQUIN = TEXT("/Game/Characters/UEFN_Mannequin/Meshes/SKM_UEFN_Mannequin.SKM_UEFN_Mannequin");

	/** Moteurs des articulations du PhysicsAsset ; le moteur leur donne la pose animée (bUpdateJointsFromAnimation), au bon moment de l'image.
	 *  (UPhysicalAnimationComponent lisait les transformations locales pendant leur calcul parallèle : plantage « 2 from an array of size 0 ».) */
	void Regler(USkeletalMeshComponent* M, float Force, float Amorti)
	{
		for (FConstraintInstance* C : M->Constraints)
		{
			if (!C) continue;
			C->SetAngularDriveMode(EAngularDriveMode::TwistAndSwing);
			C->SetOrientationDriveTwistAndSwing(true, true);
			C->SetAngularVelocityDriveTwistAndSwing(true, true);
			C->SetAngularDriveAccelerationMode(true);
			C->SetAngularDriveParams(Force, Amorti, 0.f);
		}
	}

	/** Axe du corps (bassin vers tête) et devant de la poitrine, d'après trois os. */
	void Axes(const FVector& Bassin, const FVector& Tete, const FVector& CuisseG, const FVector& CuisseD, FVector& Haut, FVector& Devant)
	{
		Haut = (Tete - Bassin).GetSafeNormal();
		const FVector Droite = (CuisseD - CuisseG).GetSafeNormal();
		Devant = FVector::CrossProduct(Haut, Droite).GetSafeNormal();     // repère gaucher d'Unreal : sera jugé par comparaison avec l'animation
	}
}

bool UVCPhysiqueSousSysteme::DoesSupportWorldType(const EWorldType::Type T) const
{
	return T == EWorldType::Game || T == EWorldType::PIE;
}

TStatId UVCPhysiqueSousSysteme::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UVCPhysiqueSousSysteme, STATGROUP_Tickables);
}

void UVCPhysiqueSousSysteme::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	AvantActeurs = FWorldDelegates::OnWorldPreActorTick.AddUObject(this, &UVCPhysiqueSousSysteme::SurAvantActeurs);
}

void UVCPhysiqueSousSysteme::Deinitialize()
{
	FWorldDelegates::OnWorldPreActorTick.Remove(AvantActeurs);
	Super::Deinitialize();
}

bool UVCPhysiqueSousSysteme::TrouverCamille()
{
	ACharacter* C = Cast<ACharacter>(UGameplayStatics::GetPlayerPawn(GetWorld(), 0));
	if (C && C == Perso.Get() && Corps.IsValid()) return true;
	Oublier();
	Perso = C;
	if (!C) return false;
	TInlineComponentArray<UChildActorComponent*> Enfants(C);
	for (UChildActorComponent* E : Enfants)
	{
		AActor* F = E ? E->GetChildActor() : nullptr;
		if (!F) continue;
		TInlineComponentArray<USkeletalMeshComponent*> Ms(F);
		for (USkeletalMeshComponent* M : Ms)
		{
			if (M->GetFName() == FName(TEXT("Body"))) { Corps = M; break; }
		}
	}
	if (!Corps.IsValid()) return false;
	C->LandedDelegate.AddUniqueDynamic(this, &UVCPhysiqueSousSysteme::SurAtterrissage);
	C->GetCapsuleComponent()->OnComponentHit.AddUniqueDynamic(this, &UVCPhysiqueSousSysteme::SurBlocage);
	PosPrec = C->GetActorLocation();
	SolSur = PosPrec;
	Depuis = 0.f;
	return true;
}

/** Donne au corps son PhysicsAsset, sa collision et ses moteurs ; place les maillages qui le suivent après la physique. */
bool UVCPhysiqueSousSysteme::Preparer()
{
	if (bPret) return true;
	USkeletalMeshComponent* B = Corps.Get();
	if (!Phys) Phys = LoadObject<UPhysicsAsset>(nullptr, PHYS_CAMILLE, nullptr, LOAD_NoWarn);
	if (!B || !Phys)
	{
		if (Dernier.IsEmpty()) { Dernier = TEXT("PA_CamillePhysique absent : unreal/scripts/physique.py"); UE_LOG(LogVCPhysique, Warning, TEXT("%s"), *Dernier); }
		return false;
	}
	if (CVarJournal.GetValueOnGameThread())
	{
		auto Decrire = [](const UPhysicsAsset* A)
		{
			if (!A) return;
			FString T;
			for (const USkeletalBodySetup* S : A->SkeletalBodySetups)
			{
				if (S) T += FString::Printf(TEXT("%s[c%d s%d b%d h%d] "), *S->BoneName.ToString(), S->AggGeom.SphylElems.Num(), S->AggGeom.SphereElems.Num(), S->AggGeom.BoxElems.Num(), S->AggGeom.ConvexElems.Num());
			}
			UE_LOG(LogVCPhysique, Display, TEXT("%s : %d corps, %d contraintes : %s"), *A->GetName(), A->SkeletalBodySetups.Num(), A->ConstraintSetup.Num(), *T);
		};
		Decrire(B->GetPhysicsAsset());
		Decrire(Phys);
	}
	MelangeParallele(true);
	B->SetPhysicsAsset(Phys, true);
	B->PhysicsTransformUpdateMode = EPhysicsTransformUpdateMode::ComponentTransformIsKinematic;
	B->SetCollisionObjectType(ECC_PhysicsBody);
	B->SetCollisionResponseToAllChannels(ECR_Ignore);
	B->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
	B->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Block);
	B->SetCollisionEnabled(ECollisionEnabled::PhysicsOnly);
	Racine = NAME_None;
	for (const TCHAR* N : { TEXT("spine_02"), TEXT("spine_03"), TEXT("spine_04") })
	{
		if (Phys->FindBodyIndex(FName(N)) != INDEX_NONE) { Racine = FName(N); break; }
	}
	if (Racine.IsNone() || Phys->FindBodyIndex(TEXT("pelvis")) == INDEX_NONE) return false;
	B->bUpdateJointsFromAnimation = true;
	// visage, cheveux, robe : lisent le corps APRÈS le mélange de la physique (sinon décalage au cou d'une image)
	TInlineComponentArray<USkinnedMeshComponent*> Autres(B->GetOwner());
	for (USkinnedMeshComponent* M : Autres)
	{
		if (M == B) continue;
		M->AddTickPrerequisiteComponent(B);
		M->SetTickGroup(TG_PostPhysics);
	}
	ForceCourante = -1.f;
	bPret = true;
	return true;
}

void UVCPhysiqueSousSysteme::Simuler(bool bOui)
{
	USkeletalMeshComponent* B = Corps.Get();
	if (!B || bOui == bSimule) return;
	if (bOui)
	{
		if (!Preparer()) return;
		B->SetAllBodiesBelowSimulatePhysics(Racine, true, true);
		bSimule = true;
		bGravite = true;
		Gravite(false);
		ForceCourante = -1.f;
	}
	else
	{
		B->SetAllBodiesSimulatePhysics(false);
		B->SetAllBodiesPhysicsBlendWeight(0.f);
		PoidsCourant = 0.f;
		bSimule = false;
	}
}

void UVCPhysiqueSousSysteme::Moteurs(float Force, float Amorti)
{
	USkeletalMeshComponent* B = Corps.Get();
	if (!B || FMath::Abs(Force - ForceCourante) < FMath::Max(1.f, ForceCourante * 0.04f)) return;
	ForceCourante = Force;
	Regler(B, Force, Amorti);
}

void UVCPhysiqueSousSysteme::Poids(float P)
{
	USkeletalMeshComponent* B = Corps.Get();
	if (!B || !bSimule) return;
	PoidsCourant = P;
	if (Mode == EMode::Terre || Mode == EMode::Releve) B->SetAllBodiesPhysicsBlendWeight(P);
	else B->SetAllBodiesBelowPhysicsBlendWeight(Racine, P, false, true);
}

void UVCPhysiqueSousSysteme::Gravite(bool bOui)
{
	USkeletalMeshComponent* B = Corps.Get();
	if (!B || bOui == bGravite) return;
	bGravite = bOui;
	B->ForEachBodyBelow(TEXT("pelvis"), true, false, [bOui](FBodyInstance* BI) { BI->SetEnableGravity(bOui); });
}

/** Coupe totale : le corps redevient ce qu'il était (cinématique, sans collision). */
void UVCPhysiqueSousSysteme::Oublier()
{
	TickPassants(0.f, true);
	if (ACharacter* C = Perso.Get())
	{
		if (Mode == EMode::Terre || Mode == EMode::Releve) Finir();
		C->LandedDelegate.RemoveDynamic(this, &UVCPhysiqueSousSysteme::SurAtterrissage);
		C->GetCapsuleComponent()->OnComponentHit.RemoveDynamic(this, &UVCPhysiqueSousSysteme::SurBlocage);
	}
	Simuler(false);
	if (USkeletalMeshComponent* B = Corps.Get(); B && bPret)
	{
		B->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		B->bUpdateJointsFromAnimation = false;
	}
	if (Releveur.IsValid()) Releveur->DestroyComponent();
	Releveur.Reset(); Corps.Reset(); Perso.Reset();
	bPret = bSimule = false;
	MelangeParallele(false);
	Mode = EMode::Coupe;
	PoidsCourant = 0.f;
}

// ------------------------------------------------------------------ évènements
void UVCPhysiqueSousSysteme::SurAtterrissage(const FHitResult& Hit)
{
	ACharacter* C = Perso.Get();
	if (!C || CVarPhys.GetValueOnGameThread() == 0 || Mode == EMode::Terre || Mode == EMode::Releve || Depuis < 2.f) return;   // pose au démarrage : pas une chute
	const float H = ZHaut - C->GetActorLocation().Z;
	const FVector V = C->GetCharacterMovement()->Velocity;
	const float Haut = CVarChute.GetValueOnGameThread(), Marches = CVarEscalier.GetValueOnGameThread();
	bool bIrregulier = false;
	if (Marches > 0.f && H >= Marches)
	{
		// marches ou pente : le sol varie de plus de 22 cm sur 50 cm autour du point d'arrivée
		float Min = 1e9f, Max = -1e9f;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(VCPhysSol), false, C);
		const FVector L = C->GetActorLocation(), F = V.Size2D() > 30.f ? V.GetSafeNormal2D() : C->GetActorForwardVector();
		for (float D : { -35.f, 0.f, 45.f })
		{
			FHitResult R;
			const FVector A = L + F * D;
			if (GetWorld()->LineTraceSingleByChannel(R, A, A - FVector(0, 0, 220), ECC_Visibility, Q))
			{
				Min = FMath::Min(Min, float(R.ImpactPoint.Z)); Max = FMath::Max(Max, float(R.ImpactPoint.Z));
			}
		}
		bIrregulier = Max - Min > 22.f && Max - Min < 120.f;
	}
	if ((Haut > 0.f && H >= Haut) || bIrregulier)
	{
		ATerre(FVector(V.X, V.Y, FMath::Max(V.Z * 0.45f, -450.f)));
	}
	else if (H > 120.f)
	{
		// réception lourde : le buste plonge et revient
		RecevoirChoc(C->GetActorLocation() + FVector(0, 0, 40), FVector(0, 0, -FMath::Min(H * 0.6f, 280.f)));
	}
}

void UVCPhysiqueSousSysteme::SurBlocage(UPrimitiveComponent* Moi, AActor* Autre, UPrimitiveComponent* Comp, FVector Impulsion, const FHitResult& Hit)
{
	if (!Perso.IsValid() || CVarChocs.GetValueOnGameThread() == 0 || Mode == EMode::Terre || Mode == EMode::Releve || DernierChoc < 0.6f) return;
	const FVector N = FVector(Hit.ImpactNormal.X, Hit.ImpactNormal.Y, 0.0).GetSafeNormal();
	if (N.IsNearlyZero() || FMath::Abs(Hit.ImpactNormal.Z) > 0.6f) return;          // le sol, une marche
	if (Hit.ImpactPoint.Z < Perso->GetActorLocation().Z - 45.f) return;             // bordure, marche : les pieds s'en chargent
	const FVector VAutre = Autre ? Autre->GetVelocity() : FVector::ZeroVector;
	// la vitesse d'avant le contact (deux images : le mouvement a déjà retiré la composante normale de l'image courante)
	const FVector V = VitPrec.SizeSquared2D() > VitPrec2.SizeSquared2D() ? VitPrec : VitPrec2;
	const float Vit = FVector::DotProduct(VAutre - V, N);
	if (Vit < 90.f) return;
	RecevoirChoc(Hit.ImpactPoint, N * Vit);
	if (Autre && CVarPassants.GetValueOnGameThread() != 0)
	{
		TInlineComponentArray<USkeletalMeshComponent*> Ms(Autre);
		for (USkeletalMeshComponent* M : Ms)
		{
			if (M->IsVisible() && !BrasGauche(M).IsNone()) { Bousculer(M, Hit.ImpactPoint, -N * Vit); break; }
		}
	}
}

void UVCPhysiqueSousSysteme::RecevoirChoc(const FVector& Point, const FVector& Vitesse)
{
	USkeletalMeshComponent* B = Corps.Get();
	if (!B || Mode == EMode::Terre || Mode == EMode::Releve || !PoseLisible(B) || !Preparer()) return;
	Simuler(true);
	if (!bSimule) return;
	const float Vit = Vitesse.Size();
	const bool bGros = Vit >= CVarGros.GetValueOnGameThread() && FMath::Abs(Vitesse.Z) < Vit * 0.7f;
	// l'os simulé le plus proche du point touché
	FName Os = TEXT("spine_05");
	float D = 1e12f;
	for (const TCHAR* N : { TEXT("upperarm_l"), TEXT("upperarm_r"), TEXT("lowerarm_l"), TEXT("lowerarm_r"), TEXT("spine_03"), TEXT("spine_05"), TEXT("head") })
	{
		const FName F(N);
		if (B->GetBoneIndex(F) == INDEX_NONE || Phys->FindBodyIndex(F) == INDEX_NONE) continue;
		const float X = FVector::DistSquared(B->GetBoneLocation(F), Point) * (F == TEXT("head") ? 2.5f : 1.f);
		if (X < D) { D = X; Os = F; }
	}
	const FVector Sens = Vitesse.GetSafeNormal();
	const float Force = FMath::Clamp(Vit * 1.2f, 110.f, 480.f);
	B->AddImpulse(Sens * Force, Os, true);
	B->AddImpulse(Sens * Force * 0.45f, TEXT("spine_03"), true);
	Mode = bGros ? EMode::Desequilibre : EMode::Choc;
	TMode = 0.f;
	DernierChoc = 0.f;
	++NbChocs;
	if (bGros)
	{
		// les bras s'écartent pour rattraper l'équilibre
		const FVector R = Perso->GetActorRightVector();
		B->AddImpulse((-R * 0.8f + FVector(0, 0, 1)) * 260.f, TEXT("lowerarm_l"), true);
		B->AddImpulse((R * 0.8f + FVector(0, 0, 1)) * 260.f, TEXT("lowerarm_r"), true);
		if (UCharacterMovementComponent* Cm = Perso->GetCharacterMovement()) Cm->Velocity *= 0.35f;
	}
	Dernier = FString::Printf(TEXT("%s sur %s, %.0f cm/s"), bGros ? TEXT("déséquilibre") : TEXT("choc"), *Os.ToString(), Vit);
	if (CVarJournal.GetValueOnGameThread()) UE_LOG(LogVCPhysique, Display, TEXT("%s"), *Dernier);
}

// ------------------------------------------------------------------ à terre et relevé
void UVCPhysiqueSousSysteme::ATerre(const FVector& Vitesse)
{
	ACharacter* C = Perso.Get();
	USkeletalMeshComponent* B = Corps.Get();
	if (!C || !B || !PoseLisible(B) || !Preparer()) return;
	Simuler(true);
	if (!bSimule) return;
	Mode = EMode::Terre;
	TMode = 0.f;
	Immobile = 0.f;
	bReleveDemande = false;
	DerniereCapsule = C->GetActorLocation();
	Repere = B->GetBoneLocation(TEXT("pelvis"));
	RepereT = 0.f;
	++NbChutes;
	B->SetAllBodiesSimulatePhysics(true);
	bGravite = false;
	Gravite(true);
	B->SetAllPhysicsLinearVelocity(Vitesse);
	Poids(1.f);
	ForceCourante = -1.f;
	Moteurs(45.f, 9.f);                       // un reste de tonus : elle ne se plie pas comme un chiffon
	UCharacterMovementComponent* Cm = C->GetCharacterMovement();
	Cm->StopMovementImmediately();
	Cm->DisableMovement();
	C->GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	if (APlayerController* PC = Cast<APlayerController>(C->GetController()); PC && !bMarcheBloquee) { PC->SetIgnoreMoveInput(true); bMarcheBloquee = true; }
	if (USoundBase* S = LoadObject<USoundBase>(nullptr, TEXT("/Game/Audio/Foley/SoundWaves/Sneaker/Concrete/Foley_fs_1p_sneaker_concrete_land_12.Foley_fs_1p_sneaker_concrete_land_12"), nullptr, LOAD_NoWarn))
	{
		UGameplayStatics::PlaySoundAtLocation(this, S, C->GetActorLocation() - FVector(0, 0, 80), 1.f, 0.75f);
	}
	Dernier = TEXT("à terre");
	UE_LOG(LogVCPhysique, Display, TEXT("à terre, %.0f cm/s"), Vitesse.Size());
}

/** Place de capsule valide (sol praticable, rien dedans) au droit du bassin, sinon tout près, sinon la dernière place debout connue. */
bool UVCPhysiqueSousSysteme::SolPour(const FVector& Bassin, FVector& Capsule) const
{
	ACharacter* C = Perso.Get();
	const float Demi = C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight(), Rayon = C->GetCapsuleComponent()->GetScaledCapsuleRadius();
	FCollisionQueryParams Q(SCENE_QUERY_STAT(VCPhysPlace), false, C);
	const float MinZ = C->GetCharacterMovement()->GetWalkableFloorZ();
	for (float R = 0.f; R <= 160.f; R += 20.f)
	{
		const int32 N = R > 0.f ? 12 : 1;
		for (int32 I = 0; I < N; ++I)
		{
			const FVector P = Bassin + FRotator(0.f, I * 360.f / N, 0.f).Vector() * R;
			FHitResult H;
			if (!GetWorld()->LineTraceSingleByChannel(H, P + FVector(0, 0, 50), P - FVector(0, 0, 220), ECC_Pawn, Q)) continue;
			if (H.ImpactNormal.Z < MinZ) continue;
			const FVector L(P.X, P.Y, H.ImpactPoint.Z + Demi + 2.f);
			if (GetWorld()->OverlapBlockingTestByChannel(L + FVector(0, 0, 3), FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(Rayon * 0.92f, Demi - 4.f), Q)) continue;
			// pas à travers un mur
			FHitResult M;
			if (R > 0.f && GetWorld()->LineTraceSingleByChannel(M, Bassin + FVector(0, 0, 20), L, ECC_Pawn, Q)) continue;
			Capsule = L;
			return true;
		}
	}
	Capsule = SolSur;
	return false;
}

void UVCPhysiqueSousSysteme::TickTerre(float Dt)
{
	ACharacter* C = Perso.Get();
	USkeletalMeshComponent* B = Corps.Get();
	const FVector Bassin = B->GetBoneLocation(TEXT("pelvis"));
	// un reste de tonus à l'impact, puis presque rien : avec plus, elle restait accroupie, tenue par les moteurs
	Moteurs(TMode < 0.35f ? 45.f : 4.f, TMode < 0.35f ? 9.f : 3.f);
	// immobile : le bassin n'a pas bougé de 8 cm sur la dernière demi-seconde (sa vitesse instantanée reste bruitée par les articulations)
	RepereT += Dt;
	if (RepereT >= 0.5f) { Immobile = FVector::Dist(Bassin, Repere) < 8.f ? RepereT : 0.f; Repere = Bassin; RepereT = 0.f; }
	if (Bassin.Z < SolSur.Z - 3000.f) { C->SetActorLocation(SolSur, false, nullptr, ETeleportType::TeleportPhysics); Finir(); return; }
	if ((TMode > 1.4f && Immobile > 0.4f) || TMode > 3.5f) bReleveDemande = true;
}

void UVCPhysiqueSousSysteme::CommencerReleve()
{
	ACharacter* C = Perso.Get();
	USkeletalMeshComponent* B = Corps.Get();
	if (!ReleveFace) ReleveFace = LoadObject<UAnimSequence>(nullptr, RELEVE_FACE, nullptr, LOAD_NoWarn);
	if (!ReleveDos) ReleveDos = LoadObject<UAnimSequence>(nullptr, RELEVE_DOS, nullptr, LOAD_NoWarn);
	USkeletalMesh* SKM = LoadObject<USkeletalMesh>(nullptr, MANNEQUIN);
	const FVector Bassin = B->GetBoneLocation(TEXT("pelvis"));
	FVector Place;
	SolPour(Bassin, Place);
	if (!ReleveFace || !SKM) { C->SetActorLocation(Place, false, nullptr, ETeleportType::TeleportPhysics); Finir(); return; }
	if (!Releveur.IsValid())
	{
		USkeletalMeshComponent* M = NewObject<USkeletalMeshComponent>(C, TEXT("VC_MeshReleve"));
		M->SetSkeletalMeshAsset(SKM);
		M->SetupAttachment(C->GetMesh());
		M->SetHiddenInGame(true);
		M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		M->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
		M->RegisterComponent();
		Releveur = M;
		B->AddTickPrerequisiteComponent(M);
	}
	USkeletalMeshComponent* M = Releveur.Get();
	// sur le dos ou sur le ventre : on compare le devant de la poitrine à celui de chaque animation à sa première image
	FVector HautC, DevantC;
	Axes(Bassin, B->GetBoneLocation(TEXT("head")), B->GetBoneLocation(TEXT("thigh_l")), B->GetBoneLocation(TEXT("thigh_r")), HautC, DevantC);
	auto Lire = [M](UAnimSequence* S, FVector& Haut, FVector& Devant, FVector& P)
	{
		M->PlayAnimation(S, false);
		M->SetPlayRate(0.f);
		M->SetPosition(0.f, false);
		M->TickAnimation(0.f, false);
		M->RefreshBoneTransforms();
		auto O = [M](const TCHAR* N) { return M->GetSocketTransform(N, RTS_Component).GetLocation(); };
		P = O(TEXT("pelvis"));
		Axes(P, O(TEXT("head")), O(TEXT("thigh_l")), O(TEXT("thigh_r")), Haut, Devant);
	};
	FVector HautA, DevantA, PA;
	Releve = ReleveFace;
	Lire(ReleveFace, HautA, DevantA, PA);
	if (ReleveDos && DevantA.Z * DevantC.Z < 0.f)
	{
		FVector H2, D2, P2;
		Lire(ReleveDos, H2, D2, P2);
		if (D2.Z * DevantC.Z > 0.f) { Releve = ReleveDos; HautA = H2; DevantA = D2; PA = P2; }
		else Lire(ReleveFace, HautA, DevantA, PA);
	}
	// cap : l'axe bassin-tête de l'animation posé sur celui du corps au sol ; place : son bassin sur le bassin du corps
	const float LacetRel = C->GetMesh()->GetRelativeRotation().Yaw;
	const float Lacet = FMath::UnwindDegrees(HautC.Rotation().Yaw - HautA.Rotation().Yaw - LacetRel);
	const FVector Rel = C->GetMesh()->GetRelativeLocation();
	const FVector Decal = FRotator(0.f, Lacet + LacetRel, 0.f).RotateVector(FVector(PA.X, PA.Y, 0.0));
	FVector Voulu;
	const FVector Cible(Bassin.X - Decal.X, Bassin.Y - Decal.Y, Bassin.Z);
	SolPour(Cible, Voulu);
	// les simulés ne bougent pas avec la capsule : on la replace d'un coup, sans téléporter la physique
	C->SetActorLocationAndRotation(Voulu, FRotator(0.f, Lacet, 0.f), false, nullptr, ETeleportType::None);
	DerniereCapsule = C->GetActorLocation();
	Mode = EMode::Releve;
	TMode = 0.f;
	AlphaReleve = 1.f;
	Dernier = FString::Printf(TEXT("relevé %s"), Releve == ReleveDos ? TEXT("dos") : TEXT("ventre"));
	UE_LOG(LogVCPhysique, Display, TEXT("%s (devant z %.2f)"), *Dernier, DevantC.Z);
}

void UVCPhysiqueSousSysteme::TickReleve(float Dt)
{
	ACharacter* C = Perso.Get();
	USkeletalMeshComponent* M = Releveur.Get();
	if (!M || !Releve) { Finir(); return; }
	const float L = Releve->GetPlayLength();
	const float Fondu = 0.6f;
	// d'abord le corps rejoint la première image (la physique s'efface), puis l'animation se déroule
	if (TMode < Fondu)
	{
		Poids(1.f - FMath::SmoothStep(0.f, 1.f, TMode / Fondu));
		return;
	}
	if (bSimule)
	{
		Simuler(false);
		M->SetPlayRate(1.f);
	}
	const float T = M->GetPosition();
	// le déplacement de la racine de l'animation est rejoué par la capsule
	const FTransform R0 = Releve->ExtractRootTrackTransform(FAnimExtractContext((double)FMath::Max(T - Dt, 0.f)), nullptr);
	const FTransform R1 = Releve->ExtractRootTrackTransform(FAnimExtractContext((double)T), nullptr);
	const FVector Dl = R0.InverseTransformPosition(R1.GetLocation());
	const FVector Dm = C->GetMesh()->GetComponentQuat().RotateVector(FVector(Dl.X, Dl.Y, 0.0));
	if (Dm.SizeSquared() < FMath::Square(60.f)) C->AddActorWorldOffset(Dm, true);
	DerniereCapsule = C->GetActorLocation();
	if (T > L - 0.35f)
	{
		AlphaReleve = FMath::Max(0.f, AlphaReleve - Dt / 0.3f);
		if (AlphaReleve <= 0.f) Finir();
	}
}

void UVCPhysiqueSousSysteme::Finir()
{
	ACharacter* C = Perso.Get();
	Simuler(false);
	AlphaReleve = 0.f;
	if (UAnimInstance* Ai = Corps.IsValid() ? Corps->GetAnimInstance() : nullptr; Ai && Releveur.IsValid())
	{
		FDoubleProperty* PAlpha = FindFProperty<FDoubleProperty>(Ai->GetClass(), TEXT("InterAlpha"));
		FObjectProperty* PSource = FindFProperty<FObjectProperty>(Ai->GetClass(), TEXT("SourceInter"));
		if (PAlpha && PSource && PSource->GetObjectPropertyValue_InContainer(Ai) == Releveur.Get())
		{
			PAlpha->SetPropertyValue_InContainer(Ai, 0.0);
			PSource->SetObjectPropertyValue_InContainer(Ai, nullptr);
		}
	}
	Mode = EMode::Coupe;
	if (!C) return;
	C->GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	if (C->GetCharacterMovement()->MovementMode == MOVE_None) C->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
	PosPrec = C->GetActorLocation();
	ZHaut = PosPrec.Z;
	if (APlayerController* PC = Cast<APlayerController>(C->GetController()); PC && bMarcheBloquee) PC->SetIgnoreMoveInput(false);
	bMarcheBloquee = false;
	DernierChoc = 0.f;
	Dernier = TEXT("debout");
	UE_LOG(LogVCPhysique, Display, TEXT("debout"));
}

/** Pendant le relevé : la source de la pose est notre mannequin, écrite après les autres greffons et avant le tick des acteurs. */
void UVCPhysiqueSousSysteme::SurAvantActeurs(UWorld* W, ELevelTick Type, float Dt)
{
	if (W != GetWorld() || !Corps.IsValid() || !Perso.IsValid() || !PoseLisible(Corps.Get())) return;
	// la capsule n'est déplacée qu'ici, AVANT l'animation et la physique : déplacée après, elle décalerait d'une image la pose déjà calculée
	if (Mode == EMode::Terre)
	{
		ACharacter* C = Perso.Get();
		if (bReleveDemande)
		{
			bReleveDemande = false;
			CommencerReleve();
		}
		else
		{
			// la capsule (et la caméra) suit le bassin, sans rien pousser
			const FVector Bassin = Corps->GetBoneLocation(TEXT("pelvis")), L = C->GetActorLocation();
			const float Demi = C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
			const FVector Vise(Bassin.X, Bassin.Y, FMath::Max(Bassin.Z + Demi - 15.f, L.Z - 2000.f * Dt));
			C->SetActorLocation(FMath::VInterpTo(L, Vise, Dt, 7.f), false, nullptr, ETeleportType::None);
			DerniereCapsule = C->GetActorLocation();
		}
	}
	if (Mode != EMode::Releve || !Releveur.IsValid()) return;
	UAnimInstance* A = Corps->GetAnimInstance();
	if (!A) return;
	FDoubleProperty* PAlpha = FindFProperty<FDoubleProperty>(A->GetClass(), TEXT("InterAlpha"));
	FObjectProperty* PSource = FindFProperty<FObjectProperty>(A->GetClass(), TEXT("SourceInter"));
	if (!PAlpha || !PSource) return;
	PSource->SetObjectPropertyValue_InContainer(A, Releveur.Get());
	PAlpha->SetPropertyValue_InContainer(A, double(AlphaReleve));
}

// ------------------------------------------------------------------ passants
void UVCPhysiqueSousSysteme::Voisins(float Dt)
{
	TempsVoisins += Dt;
	ACharacter* C = Perso.Get();
	if (TempsVoisins < 0.08f || !C || DernierChoc < 0.7f) return;
	TempsVoisins = 0.f;
	const FVector V = C->GetVelocity();
	if (V.Size2D() < 80.f) return;
	const FVector L = C->GetActorLocation() + V.GetSafeNormal2D() * 25.f;
	TArray<FOverlapResult> R;
	FCollisionObjectQueryParams O;
	O.AddObjectTypesToQuery(ECC_Pawn);
	O.AddObjectTypesToQuery(ECC_WorldDynamic);
	FCollisionQueryParams Q(SCENE_QUERY_STAT(VCPhysVoisins), false, C);
	GetWorld()->OverlapMultiByObjectType(R, L, FQuat::Identity, O, FCollisionShape::MakeSphere(32.f), Q);
	for (const FOverlapResult& H : R)
	{
		AActor* A = H.GetActor();
		if (!A || A == C || A->GetAttachParentActor() == C) continue;
		TInlineComponentArray<USkeletalMeshComponent*> Ms(A);
		for (USkeletalMeshComponent* M : Ms)
		{
			if (!M->IsVisible() || BrasGauche(M).IsNone()) continue;
			const FVector D = M->GetComponentLocation() - C->GetActorLocation();
			if (D.Size2D() > 65.f || FVector::DotProduct(D.GetSafeNormal2D(), V.GetSafeNormal2D()) < 0.25f) continue;
			const FVector Point = (M->GetBoneLocation(BrasGauche(M)) + C->GetActorLocation()) * 0.5f;
			const FVector N = -D.GetSafeNormal2D();
			const float Vit = FMath::Max(90.f, FVector::DotProduct(V - A->GetVelocity(), -N));
			RecevoirChoc(Point, N * FMath::Min(Vit, CVarGros.GetValueOnGameThread() - 10.f));
			if (CVarPassants.GetValueOnGameThread() != 0) Bousculer(M, Point, -N * Vit);
			return;
		}
	}
}

/** Choc léger sur un passant : haut du corps seulement, très court, puis tout est rendu. */
void UVCPhysiqueSousSysteme::Bousculer(USkeletalMeshComponent* M, const FVector& Point, const FVector& Vitesse)
{
	ACharacter* C = Perso.Get();
	if (!C || !M || M == Corps.Get() || Passants.Num() >= 3 || FVector::Dist(M->GetComponentLocation(), C->GetActorLocation()) > CVarDistance.GetValueOnGameThread()) return;
	for (const FPassant& P : Passants) if (P.Mesh == M) return;
	const bool bBiped = BrasGauche(M) == FName(TEXT("Bip01-L-UpperArm"));
	const TCHAR* Chemin = PHYS_PASSANT;
	if (bBiped)
	{
		const USkeletalMesh* SKM = M->GetSkeletalMeshAsset();
		const bool bFemme = SKM && SKM->GetSkeleton() && SKM->GetSkeleton()->GetName().EndsWith(TEXT("_F"));
		Chemin = bFemme ? TEXT("/Game/Physique/PA_Passant_F.PA_Passant_F") : TEXT("/Game/Physique/PA_Passant_M.PA_Passant_M");
	}
	UPhysicsAsset* A = LoadObject<UPhysicsAsset>(nullptr, Chemin, nullptr, LOAD_NoWarn);
	if (!A) return;
	const FName Haut = bBiped ? TEXT("Bip01-Spine1") : TEXT("spine_02");
	const FName Poitrine = bBiped ? TEXT("Bip01-Spine2") : TEXT("spine_03");
	const FName BrasG = bBiped ? TEXT("Bip01-L-UpperArm") : TEXT("upperarm_l");
	const FName BrasD = bBiped ? TEXT("Bip01-R-UpperArm") : TEXT("upperarm_r");
	if (A->FindBodyIndex(Haut) == INDEX_NONE) return;
	FPassant P;
	P.Mesh = M;
	P.Haut = Haut;
	P.PhysAvant = M->GetPhysicsAsset();
	P.Profil = M->GetCollisionProfileName();
	P.Collision = uint8(M->GetCollisionEnabled());
	P.Transform = uint8(M->PhysicsTransformUpdateMode);
	P.bArticulations = M->bUpdateJointsFromAnimation;
	M->SetPhysicsAsset(A, true);
	M->PhysicsTransformUpdateMode = EPhysicsTransformUpdateMode::ComponentTransformIsKinematic;
	M->SetCollisionResponseToAllChannels(ECR_Ignore);
	M->SetCollisionEnabled(ECollisionEnabled::PhysicsOnly);
	M->bUpdateJointsFromAnimation = true;
	M->SetAllBodiesBelowSimulatePhysics(Haut, true, true);
	M->SetAllBodiesBelowPhysicsBlendWeight(Haut, 0.8f, false, true);
	Regler(M, 500.f, 35.f);
	M->SetEnableGravityOnAllBodiesBelow(false, Haut, true);
	const FVector Sens = Vitesse.GetSafeNormal();
	const float F = FMath::Clamp(Vitesse.Size() * 0.8f, 80.f, 300.f);
	const bool bGauche = FVector::DistSquared(M->GetBoneLocation(BrasG), Point) < FVector::DistSquared(M->GetBoneLocation(BrasD), Point);
	M->AddImpulse(Sens * F, bGauche ? BrasG : BrasD, true);
	M->AddImpulse(Sens * F * 0.6f, Poitrine, true);
	Passants.Add(P);
}

void UVCPhysiqueSousSysteme::TickPassants(float Dt, bool bTous)
{
	for (int32 I = Passants.Num() - 1; I >= 0; --I)
	{
		FPassant& P = Passants[I];
		P.T += Dt;
		USkeletalMeshComponent* M = P.Mesh.Get();
		const float Duree = CVarDureeChoc.GetValueOnGameThread() * 1.4f;
		if (M && !bTous && P.T < Duree)
		{
			const float U = FMath::SmoothStep(0.45f, 1.f, P.T / Duree);
			M->SetAllBodiesBelowPhysicsBlendWeight(P.Haut, 0.8f * (1.f - U), false, true);
			continue;
		}
		if (M)
		{
			M->SetAllBodiesSimulatePhysics(false);
			M->SetAllBodiesPhysicsBlendWeight(0.f);
			M->SetCollisionProfileName(P.Profil);
			M->SetCollisionEnabled(ECollisionEnabled::Type(P.Collision));
			M->PhysicsTransformUpdateMode = EPhysicsTransformUpdateMode::Type(P.Transform);
			M->SetPhysicsAsset(P.PhysAvant.Get(), true);
			M->bUpdateJointsFromAnimation = P.bArticulations;
		}
		Passants.RemoveAtSwap(I);
	}
}

// ------------------------------------------------------------------ à chaque image
void UVCPhysiqueSousSysteme::Tick(float DeltaTime)
{
	const double T0 = FPlatformTime::Seconds();
	const float Dt = FMath::Clamp(DeltaTime, 0.001f, 0.1f);
	if (CVarPhys.GetValueOnGameThread() == 0)
	{
		if (Perso.IsValid()) Oublier();
		return;
	}
	if (!TrouverCamille()) return;
	ACharacter* C = Perso.Get();
	USkeletalMeshComponent* B = Corps.Get();
	UCharacterMovementComponent* Cm = C->GetCharacterMovement();
	DernierChoc += Dt;
	Depuis += Dt;
	// garde-fou : sans pose lisible, on ne lit rien et on rend le corps (une position lue à vide vaut l'origine du monde)
	if (bPret && !PoseLisible(B))
	{
		UE_LOG(LogVCPhysique, Warning, TEXT("pose du corps illisible (%d os) en mode %d : ragdoll coupé pour cette image"), B->GetNumComponentSpaceTransforms(), int32(Mode));
		if (Mode == EMode::Terre || Mode == EMode::Releve) Finir(); else Simuler(false);
		return;
	}
	TMode += Dt;
	const FVector Pos = C->GetActorLocation();
	const bool bSaut = FVector::Dist(Pos, PosPrec) > 180.f && !Cm->IsFalling() && Mode != EMode::Terre && Mode != EMode::Releve;   // téléportation
	PosPrec = Pos;
	const FVector V = Cm->Velocity;
	const FVector A = ((V - VitPrec) / Dt).GetClampedToMaxSize(1800.f);
	Acc = FMath::VInterpTo(Acc, FVector(A.X, A.Y, 0.0), Dt, 10.f);
	VitPrec2 = VitPrec;
	VitPrec = V;
	if (Cm->IsFalling()) ZHaut = FMath::Max(ZHaut, float(Pos.Z));
	else
	{
		ZHaut = Pos.Z;
		if (Cm->IsMovingOnGround() && Mode != EMode::Terre && Mode != EMode::Releve) SolSur = Pos;
	}
	TickPassants(Dt, false);

	// téléportation ou mouvement repris par autre chose (essai, barque, saut) pendant qu'elle est à terre ou se relève : on rend la main
	if ((Mode == EMode::Terre || Mode == EMode::Releve) && (FVector::Dist(Pos, DerniereCapsule) > 120.f || Cm->MovementMode != MOVE_None))
	{
		UE_LOG(LogVCPhysique, Display, TEXT("abandon : capsule reprise (%.0f cm, mouvement %d)"), FVector::Dist(Pos, DerniereCapsule), int32(Cm->MovementMode));
		Finir();
	}

	if (bSaut && bSimule) Simuler(false);             // reprise à l'image suivante, les corps partent de la pose animée
	else switch (Mode)
	{
	case EMode::Terre: TickTerre(Dt); break;
	case EMode::Releve: TickReleve(Dt); break;
	default:
	{
		// assise, accoudée, main sur une poignée ou dans la végétation : les mains doivent rester où les place l'IK
		float Occupee = 0.f;
		if (UAnimInstance* Ai = B->GetAnimInstance())
		{
			for (const TCHAR* N : { TEXT("InterAlpha"), TEXT("AccAlpha") })
			{
				if (FDoubleProperty* P = FindFProperty<FDoubleProperty>(Ai->GetClass(), N)) Occupee = FMath::Max(Occupee, float(P->GetPropertyValue_InContainer(Ai)));
			}
		}
		const float Leger = CVarLeger.GetValueOnGameThread() != 0 ? CVarPoids.GetValueOnGameThread() * (1.f - FMath::Clamp(Occupee, 0.f, 1.f)) : 0.f;
		float P = Leger, K = 1400.f, D = 80.f;
		const float Duree = CVarDureeChoc.GetValueOnGameThread();
		if (Mode == EMode::Choc)
		{
			const float U = FMath::SmoothStep(0.25f, 1.f, TMode / Duree);
			P = FMath::Lerp(0.95f, Leger, U); K = FMath::Lerp(200.f, 1400.f, U); D = FMath::Lerp(18.f, 80.f, U);
			if (TMode >= Duree) { Mode = EMode::Leger; }
		}
		else if (Mode == EMode::Desequilibre)
		{
			const float U = FMath::SmoothStep(0.4f, 1.f, TMode / 1.3f);
			P = FMath::Lerp(1.f, Leger, U); K = FMath::Lerp(70.f, 1400.f, U * U); D = FMath::Lerp(11.f, 80.f, U);
			if (TMode >= 1.3f) { Mode = EMode::Leger; }
		}
		else Mode = EMode::Leger;
		if (P > 0.01f)
		{
			Simuler(true);
			if (bSimule)
			{
				Moteurs(K, D);
				Gravite(Mode == EMode::Desequilibre && TMode < 0.7f);
				Poids(P);
				if (Mode == EMode::Desequilibre && TMode < 0.6f)
				{
					const FVector R = C->GetActorRightVector();
					const float U = 1.f - TMode / 0.6f;
					B->AddForce((-R + FVector(0, 0, 0.8f)) * 2600.f * U, TEXT("lowerarm_l"), true);
					B->AddForce((R + FVector(0, 0, 0.8f)) * 2600.f * U, TEXT("lowerarm_r"), true);
				}
				// inertie : le haut du corps reste en arrière au départ, part en avant à l'arrêt, vers l'extérieur dans les virages
				const FVector F = -Acc * CVarInertie.GetValueOnGameThread();
				if (F.SizeSquared() > FMath::Square(150.f))
				{
					for (const TCHAR* N : { TEXT("spine_05"), TEXT("head"), TEXT("lowerarm_l"), TEXT("lowerarm_r") })
					{
						if (Phys->FindBodyIndex(N) != INDEX_NONE) B->AddForce(F, N, true);
					}
				}
			}
		}
		else if (bSimule && Mode == EMode::Leger) Simuler(false);
		if (CVarChocs.GetValueOnGameThread() != 0) Voisins(Dt);
		break;
	}
	}
	CoutMs = (FPlatformTime::Seconds() - T0) * 1000.0;
	CoutSomme += CoutMs;
	++CoutN;
}

// ------------------------------------------------------------------ Python
static UVCPhysiqueSousSysteme* Trouve(const UObject* Contexte)
{
	const UWorld* W = Contexte ? Contexte->GetWorld() : nullptr;
	return W ? W->GetSubsystem<UVCPhysiqueSousSysteme>() : nullptr;
}

void UVCPhysiqueSousSysteme::Choc(const UObject* Contexte, FVector Point, FVector Vitesse)
{
	if (UVCPhysiqueSousSysteme* S = Trouve(Contexte); S && S->TrouverCamille() && CVarPhys.GetValueOnGameThread()) S->RecevoirChoc(Point, Vitesse);
}

void UVCPhysiqueSousSysteme::Tomber(const UObject* Contexte, FVector Vitesse)
{
	if (UVCPhysiqueSousSysteme* S = Trouve(Contexte); S && S->TrouverCamille() && CVarPhys.GetValueOnGameThread()) S->ATerre(Vitesse);
}

FString UVCPhysiqueSousSysteme::Etat(const UObject* Contexte)
{
	UVCPhysiqueSousSysteme* S = Trouve(Contexte);
	if (!S) return TEXT("{}");
	static const TCHAR* MODES[] = { TEXT("coupe"), TEXT("leger"), TEXT("choc"), TEXT("desequilibre"), TEXT("terre"), TEXT("releve") };
	FVector Bassin = FVector::ZeroVector, Tete = FVector::ZeroVector, Capsule = FVector::ZeroVector;
	if (USkeletalMeshComponent* B = S->Corps.Get()) { Bassin = B->GetBoneLocation(TEXT("pelvis")); Tete = B->GetBoneLocation(TEXT("head")); }
	if (ACharacter* C = S->Perso.Get()) Capsule = C->GetActorLocation();
	return FString::Printf(TEXT("{\"mode\":\"%s\",\"simule\":%s,\"poids\":%.2f,\"chocs\":%d,\"chutes\":%d,\"passants\":%d,\"bassin\":[%.1f,%.1f,%.1f],\"tete\":[%.1f,%.1f,%.1f],\"capsule\":[%.1f,%.1f,%.1f],\"cout_ms\":%.3f,\"cout_moyen_ms\":%.4f,\"dernier\":\"%s\"}"),
		MODES[int32(S->Mode)], S->bSimule ? TEXT("true") : TEXT("false"), S->PoidsCourant, S->NbChocs, S->NbChutes, S->Passants.Num(),
		Bassin.X, Bassin.Y, Bassin.Z, Tete.X, Tete.Y, Tete.Z, Capsule.X, Capsule.Y, Capsule.Z, S->CoutMs, S->CoutN ? S->CoutSomme / S->CoutN : 0.0, *S->Dernier);
}
