// Rencontres : voir VCRencontres.h et docs/UNREAL.md, « Rencontres ». Les scènes elles-mêmes sont dans VCRencontresScenes.cpp.
#include "VCRencontres.h"
#include "VCRencontresBase.h"
#include "VCInteractionSousSysteme.h"
#include "VCAnimauxAnim.h"

#include "Animation/AnimSequence.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "DynamicRHI.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "ReferenceSkeleton.h"
#include "RenderTimer.h"
#include "RHIStats.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundWaveProcedural.h"
#include "UnrealClient.h"
#include "VCHabillage.h"
#include "Widgets/SLeafWidget.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCRencontre, Log, All);

static TAutoConsoleVariable<int32> CVarRencontres(TEXT("vc.rencontres"), 1, TEXT("Rencontres (personnages et animaux) : 1 actives, 0 coupées."));
static TAutoConsoleVariable<int32> CVarCamera(TEXT("vc.rencontres.camera"), 1, TEXT("Rencontres : caméra posée pour la scène (1) ou caméra du joueur (0)."));
static TAutoConsoleVariable<float> CVarFlou(TEXT("vc.rencontres.flou"), 4.f, TEXT("Rencontres : ouverture (f/) du flou d'arrière-plan pendant la scène, 0 : aucun."));

namespace
{
	FRotator Sens(float Cap) { return FRotator(0.f, Cap, 0.f); }

	class SVCRencontreEcran : public SLeafWidget
	{
	public:
		SLATE_BEGIN_ARGS(SVCRencontreEcran) {}
		SLATE_END_ARGS()
		void Construct(const FArguments&, UVCRencontres* S) { Moi = S; SetVisibility(EVisibility::HitTestInvisible); FVCHabillage::Obtenir().Charger(); }
		virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(1920, 1080); }
		virtual bool ComputeVolatility() const override { return true; }
		virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&, FSlateWindowElementList& L, int32 C, const FWidgetStyle&, bool) const override
		{
			const UVCRencontres* S = Moi.Get();
			if (!S) return C;
			if (!S->Replique.IsEmpty())
			{
				const float A = FMath::Clamp(FMath::Min(S->RepliqueT * 3.f, (S->RepliqueDuree - S->RepliqueT) * 2.f), 0.f, 1.f);
				if (A > 0.01f)
				{
					FVCToile T(G, L, C, A);
					const float X = T.Largeur() * 0.5f;
					if (!S->Qui.IsEmpty())
					{
						T.Texte(S->Qui, X + 1.5f, 841.5f, 22, FLinearColor(0, 0, 0, 0.85f), 0.5f); T.Suivante();
						T.Texte(S->Qui, X, 840, 22, FLinearColor(0.95f, 0.72f, 0.36f), 0.5f); T.Suivante();
					}
					T.Texte(S->Replique, X + 1.5f, 875.5f, 27, FLinearColor(0, 0, 0, 0.9f), 0.5f, true); T.Suivante();
					T.Texte(S->Replique, X, 874, 27, VCCouleur::Creme, 0.5f, true);
					C = T.GetCouche() + 1;
				}
			}
			if (!S->Invite.IsEmpty())
			{
				FVCToile T(G, L, C, 1.f);
				const float X = T.Largeur() * 0.5f;
				T.Texte(S->Invite, X + 1.5f, 941.5f, 24, FLinearColor(0, 0, 0, 0.85f), 0.5f); T.Suivante();
				T.Texte(S->Invite, X, 940, 24, VCCouleur::Creme, 0.5f);
			}
			return C + 4;
		}
		TWeakObjectPtr<UVCRencontres> Moi;
	};

	/** WAV 16 bits (Data/rencontres) lu une fois. */
	struct FVCWav { TArray<uint8> Pcm; int32 Frequence = 0, Canaux = 1; };
	const FVCWav* LireWav(const FString& Nom)
	{
		static TMap<FString, FVCWav> Lus;
		if (const FVCWav* W = Lus.Find(Nom)) return W->Pcm.Num() ? W : nullptr;
		FVCWav& W = Lus.Add(Nom);
		TArray<uint8> B;
		if (!FFileHelper::LoadFileToArray(B, *(FPaths::ProjectDir() / TEXT("Data/rencontres") / (Nom + TEXT(".wav")))) || B.Num() < 44)
		{
			UE_LOG(LogVCRencontre, Warning, TEXT("son absent : %s (tools/rencontres_sons.py)"), *Nom);
			return nullptr;
		}
		int32 I = 12;
		while (I + 8 <= B.Num())
		{
			const uint32 Id = *reinterpret_cast<const uint32*>(&B[I]), Long = *reinterpret_cast<const uint32*>(&B[I + 4]);
			if (Id == 0x20746d66u) { W.Canaux = *reinterpret_cast<const uint16*>(&B[I + 10]); W.Frequence = *reinterpret_cast<const int32*>(&B[I + 12]); }
			if (Id == 0x61746164u) { W.Pcm.Append(&B[I + 8], FMath::Min<int32>(Long, B.Num() - I - 8)); break; }
			I += 8 + Long + (Long & 1);
		}
		return W.Pcm.Num() ? &W : nullptr;
	}

	USoundAttenuation* Portee(UObject* Qui, float Cm)
	{
		USoundAttenuation* A = NewObject<USoundAttenuation>(Qui);
		A->Attenuation.bAttenuate = true;
		A->Attenuation.bSpatialize = true;
		A->Attenuation.AttenuationShapeExtents = FVector(150.f);
		A->Attenuation.FalloffDistance = Cm;
		return A;
	}
}

AVCRencontrePorteur::AVCRencontrePorteur()
{
	PrimaryActorTick.bCanEverTick = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Racine"));
	RootComponent->SetMobility(EComponentMobility::Movable);
}

// ================================================================== scène : outils communs

void FVCRencontre::Demonter()
{
	for (const TWeakObjectPtr<UActorComponent>& C : Choses) if (C.IsValid()) C->DestroyComponent();
	Choses.Reset();
	bMontee = false;
}

FVector FVCRencontre::SolCamille() const { return Perso ? Perso->GetActorLocation() - FVector(0, 0, DemiCapsule) : FVector::ZeroVector; }
FVector FVCRencontre::AvantCamille() const { return Perso ? Perso->GetActorForwardVector().GetSafeNormal2D() : FVector::ForwardVector; }
FVector FVCRencontre::OsCamille(const TCHAR* Os) const
{
	const USkeletalMeshComponent* B = In ? In->CorpsCamille() : nullptr;
	return B && B->GetBoneIndex(Os) != INDEX_NONE ? B->GetBoneLocation(Os) : SolCamille() + FVector(0, 0, 150);
}

bool FVCRencontre::Sol(const FVector& P, float& Z, float Haut, float Bas) const
{
	UWorld* W = S->GetWorld();
	FCollisionQueryParams Q(SCENE_QUERY_STAT(VCRencontre), true);
	if (Perso) Q.AddIgnoredActor(Perso);
	if (S->Porteur) Q.AddIgnoredActor(S->Porteur);
	FHitResult H;
	if (!W->LineTraceSingleByChannel(H, P + FVector(0, 0, Haut), P - FVector(0, 0, Bas), ECC_Visibility, Q)) return false;
	Z = H.ImpactPoint.Z;
	return true;
}

UObject* FVCRencontre::Charge(const FString& Chemin) const
{
	UObject* O = StaticLoadObject(UObject::StaticClass(), nullptr, *Chemin, nullptr, LOAD_NoWarn);
	if (O) S->Gardes.AddUnique(O);
	else UE_LOG(LogVCRencontre, Warning, TEXT("absent : %s"), *Chemin);
	return O;
}

UStaticMeshComponent* FVCRencontre::Piece(const FString& Chemin, const FTransform& Tr, bool bOmbre)
{
	UStaticMesh* M = Actif<UStaticMesh>(Chemin);
	if (!M) return nullptr;
	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(S->Porteur, NAME_None, RF_Transient);
	C->SetMobility(EComponentMobility::Movable);
	C->SetStaticMesh(M);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetGenerateOverlapEvents(false);
	C->CastShadow = bOmbre;
	C->SetupAttachment(S->Porteur->GetRootComponent());
	C->RegisterComponent();
	C->SetWorldTransform(Tr);
	Choses.Add(C);
	return C;
}

UStaticMeshComponent* FVCRencontre::Forme(const TCHAR* Quoi, const FVector& P, const FVector& Taille, const FLinearColor& Couleur, const FRotator& R)
{
	UStaticMeshComponent* C = Piece(FString::Printf(TEXT("/Engine/BasicShapes/%s.%s"), Quoi, Quoi), FTransform(R, P, Taille / 100.0), Taille.GetMax() > 6.0);
	if (!C) return nullptr;
	if (UMaterialInterface* Base = Actif<UMaterialInterface>(TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial")))
	{
		UMaterialInstanceDynamic* M = UMaterialInstanceDynamic::Create(Base, C);
		M->SetVectorParameterValue(TEXT("Color"), Couleur);
		C->SetMaterial(0, M);
	}
	return C;
}

void FVCRencontre::Placer(UStaticMeshComponent* C, const FVector& P, const FRotator& R)
{
	if (C) C->SetWorldLocationAndRotation(P, R);
}

void FVCRencontre::Tendre(UStaticMeshComponent* C, const FVector& A, const FVector& B, float Diametre)
{
	if (!C) return;
	const FVector D = B - A;
	C->SetWorldTransform(FTransform(FRotationMatrix::MakeFromZ(D).ToQuat(), (A + B) * 0.5, FVector(Diametre / 100.0, Diametre / 100.0, FMath::Max(D.Size(), 0.1) / 100.0)));
}

UPointLightComponent* FVCRencontre::Lampe(const FVector& P, const FLinearColor& Couleur, float Candelas, float Rayon)
{
	UPointLightComponent* L = NewObject<UPointLightComponent>(S->Porteur, NAME_None, RF_Transient);
	L->SetMobility(EComponentMobility::Movable);
	L->SetIntensityUnits(ELightUnits::Candelas);
	L->SetIntensity(Candelas);
	L->SetLightColor(Couleur);
	L->SetAttenuationRadius(Rayon);
	L->SetCastShadows(false);
	L->SetupAttachment(S->Porteur->GetRootComponent());
	L->RegisterComponent();
	L->SetWorldLocation(P);
	Choses.Add(L);
	return L;
}

UAudioComponent* FVCRencontre::Son(const FString& Nom, const FVector& P, float Volume, bool bBoucle, float Dist)
{
	const FVCWav* W = LireWav(Nom);
	if (!W) return nullptr;
	USoundWaveProcedural* O = NewObject<USoundWaveProcedural>(S->Porteur, NAME_None, RF_Transient);
	O->SetSampleRate(W->Frequence);
	O->NumChannels = W->Canaux;
	O->Duration = bBoucle ? INDEFINITELY_LOOPING_DURATION : float(W->Pcm.Num()) / (2 * W->Canaux * W->Frequence);
	O->bLooping = bBoucle;
	O->QueueAudio(W->Pcm.GetData(), W->Pcm.Num());
	if (bBoucle)
	{
		const TArray<uint8> Copie = W->Pcm;
		O->OnSoundWaveProceduralUnderflow.BindLambda([Copie](USoundWaveProcedural* V, int32) { V->QueueAudio(Copie.GetData(), Copie.Num()); });
	}
	UAudioComponent* A = UGameplayStatics::SpawnSoundAtLocation(S->GetWorld(), O, P, FRotator::ZeroRotator, Volume, 1.f, 0.f, Portee(S->Porteur, Dist));
	if (A)
	{
		A->bAutoDestroy = !bBoucle;
		if (bBoucle) Choses.Add(A);
		else if (!O->bLooping) A->StopDelayed(O->Duration + 0.1f);
	}
	return A;
}

UAudioComponent* FVCRencontre::SonActif(const FString& Chemin, const FVector& P, float Volume, float Dist)
{
	USoundBase* B = Actif<USoundBase>(Chemin);
	UAudioComponent* A = B ? UGameplayStatics::SpawnSoundAtLocation(S->GetWorld(), B, P, FRotator::ZeroRotator, Volume, 1.f, 0.f, Portee(S->Porteur, Dist), nullptr, false) : nullptr;
	if (A) Choses.Add(A);
	return A;
}

void FVCRencontre::Dire(const FString& Qui, const FString& Texte, float Duree)
{
	S->Qui = Qui;
	S->Replique = Texte;
	S->RepliqueT = 0.f;
	S->RepliqueDuree = Duree;
	UE_LOG(LogVCRencontre, Log, TEXT("%s : %s"), *Qui, *Texte);
}

// ------------------------------------------------------------------ personnages

UAnimSequence* FVCRencontre::Clip(const FString& Sexe, const FString& Nom) const
{
	const FString N = FString::Printf(TEXT("A_%s_%s"), *Sexe, *Nom);
	return Actif<UAnimSequence>(FString::Printf(TEXT("/Game/Passants/Animations/%s/%s.%s"), *Sexe, *N, *N));
}

FVCPerso FVCRencontre::NouveauPerso(const FString& Nom, const FVector& P, float InCap, const FString& NomClip, bool bCorps)
{
	FVCPerso F;
	USkeletalMesh* M = Actif<USkeletalMesh>(FString::Printf(TEXT("/Game/Passants/Personnages/%s/SKM_%s_v0.SKM_%s_v0"), *Nom, *Nom, *Nom));
	if (!M) return F;
	USkeletalMeshComponent* C = NewObject<USkeletalMeshComponent>(S->Porteur, NAME_None, RF_Transient);
	C->SetMobility(EComponentMobility::Movable);
	C->SetSkeletalMeshAsset(M);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetGenerateOverlapEvents(false);
	C->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	C->SetupAttachment(S->Porteur->GetRootComponent());
	C->RegisterComponent();
	C->SetWorldLocationAndRotation(P, Sens(InCap - 90.f));
	// M_Passant multiplie la tenue et la peau par ces neuf valeurs (haut, bas, teint) : sans elles, habits et mains sortent noirs
	for (int32 i = 0; i < 9; ++i) C->SetCustomPrimitiveDataFloat(i, 1.f);
	C->SetAnimInstanceClass(UVCGesteAnim::StaticClass());
	Choses.Add(C);
	F.C = C;
	F.A = Cast<UVCGesteAnim>(C->GetAnimInstance());
	F.P = P;
	F.Cap = F.CapVoulu = InCap;
	F.Sexe = Nom.StartsWith(TEXT("Female")) || Nom.Contains(TEXT("_Female")) ? TEXT("F") : TEXT("M");
	if (F.A.IsValid()) F.A->Jouer(Clip(F.Sexe, NomClip), 0.f, 1.f, FMath::FRandRange(0.f, 2.f));
	if (bCorps)
	{
		UCapsuleComponent* K = NewObject<UCapsuleComponent>(S->Porteur, NAME_None, RF_Transient);
		K->SetMobility(EComponentMobility::Movable);
		K->InitCapsuleSize(26.f, 88.f);
		K->SetCollisionProfileName(TEXT("BlockAll"));
		K->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
		K->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
		K->SetupAttachment(S->Porteur->GetRootComponent());
		K->RegisterComponent();
		K->SetWorldLocation(P + FVector(0, 0, 90));
		Choses.Add(K);
	}
	return F;
}

void FVCRencontre::JouerClip(FVCPerso& F, const FString& Nom, float Fondu, float Vitesse)
{
	if (F.Valide()) F.A->Jouer(Clip(F.Sexe, Nom), Fondu, Vitesse);
}

void FVCRencontre::Animer(FVCPerso& F, float Dt)
{
	if (!F.Valide()) return;
	F.Cap = FMath::FixedTurn(F.Cap, F.CapVoulu, 140.f * Dt);
	F.C->SetWorldLocationAndRotation(F.P, Sens(F.Cap - 90.f));
	const FTransform Tm = F.C->GetComponentTransform();
	const FVCGeste& V = F.Vise;
	FVCGeste& G = F.A->G;
	const float K = 4.f;
	G.Descente = FMath::FInterpTo(G.Descente, V.Descente, Dt, K);
	G.Genou = FMath::FInterpTo(G.Genou, V.Genou, Dt, K);
	G.Penche = FMath::FInterpTo(G.Penche, V.Penche, Dt, K);
	G.Tourne = FMath::FInterpTo(G.Tourne, V.Tourne, Dt, K);
	G.PoidsRegard = FMath::FInterpTo(G.PoidsRegard, V.PoidsRegard, Dt, K);
	G.RoulisTete = FMath::FInterpTo(G.RoulisTete, V.RoulisTete, Dt, K);
	const FVector Rg = Tm.InverseTransformPosition(V.Regard);
	G.Regard = G.Regard.IsZero() ? Rg : FMath::VInterpTo(G.Regard, Rg, Dt, 6.f);
	for (int32 c = 0; c < 2; ++c)
	{
		G.PoidsMain[c] = FMath::FInterpTo(G.PoidsMain[c], V.PoidsMain[c], Dt, K);
		G.PoidsPaume[c] = FMath::FInterpTo(G.PoidsPaume[c], V.PoidsMain[c], Dt, K);
		G.Poing[c] = FMath::FInterpTo(G.Poing[c], V.Poing[c], Dt, K);
		if (V.PoidsMain[c] > 0.f)
		{
			const FVector M = Tm.InverseTransformPosition(V.Main[c]);
			G.Main[c] = G.Main[c].IsZero() ? M : FMath::VInterpTo(G.Main[c], M, Dt, 10.f);
			G.Doigts[c] = Tm.InverseTransformVectorNoScale(V.Doigts[c]);
			G.Paume[c] = Tm.InverseTransformVectorNoScale(V.Paume[c]);
			G.Coude[c] = FVector(c ? -0.6 : 0.6, -0.5, -0.7);         // en bas, vers l'extérieur et l'arrière (+Y devant, droite en -X)
		}
	}
	F.A->Avancer(Dt);
}

FVector FVCRencontre::OsPerso(const FVCPerso& F, const TCHAR* Bip) const
{
	if (!F.Valide()) return Lieu;
	for (const TCHAR* Sep : { TEXT(" "), TEXT("-"), TEXT("_") })
	{
		const FName N(*(FString(TEXT("Bip01 ")) + Bip).Replace(TEXT(" "), Sep));
		if (F.C->GetBoneIndex(N) != INDEX_NONE) return F.C->GetBoneLocation(N);
	}
	return F.P + FVector(0, 0, 150);
}

// ------------------------------------------------------------------ animaux

FVCAnimal FVCRencontre::NouvelAnimal(const FString& E, const FString& Robe, const FVector& P, float InCap)
{
	FVCAnimal B;
	USkeletalMesh* M = Actif<USkeletalMesh>(FString::Printf(TEXT("/Game/Animaux/%s/SK_%s.SK_%s"), *E, *E, *E));
	if (!M) return B;
	USkeletalMeshComponent* C = NewObject<USkeletalMeshComponent>(S->Porteur, NAME_None, RF_Transient);
	C->SetMobility(EComponentMobility::Movable);
	C->SetSkeletalMeshAsset(M);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetGenerateOverlapEvents(false);
	C->SetupAttachment(S->Porteur->GetRootComponent());
	C->RegisterComponent();
	C->SetAnimInstanceClass(UVCAnimauxAnim::StaticClass());
	// mêmes emplacements que VCAnimaux : robe, collier, moustaches
	const TArray<FName> Slots = C->GetMaterialSlotNames();
	for (int32 i = 0; i < Slots.Num(); ++i)
	{
		const FString Slot = Slots[i].ToString();
		FString Nom = E + TEXT("_") + Robe;
		if (Slot.EndsWith(TEXT("collier"))) Nom = TEXT("collier_cuir");
		else if (Slot.EndsWith(TEXT("moustaches"))) Nom = E + (Robe == TEXT("noir") || Robe == TEXT("gris") ? TEXT("_moustaches_noires") : TEXT("_moustaches_claires"));
		const FString N = TEXT("MI_") + Nom;
		if (UMaterialInterface* Mi = Actif<UMaterialInterface>(FString::Printf(TEXT("/Game/Animaux/Materiaux/%s.%s"), *N, *N))) C->SetMaterial(i, Mi);
	}
	Choses.Add(C);
	B.C = C;
	B.A = Cast<UVCAnimauxAnim>(C->GetAnimInstance());
	B.Espece = E;
	B.P = P;
	B.Cap = InCap;
	PoserBete(B);
	JouerBete(B, TEXT("debout"), 0.f);
	return B;
}

bool FVCRencontre::JouerBete(FVCAnimal& B, const FString& Nom, float Fondu, bool bBoucle, float Cadence)
{
	if (!B.Valide()) return false;
	B.A->Cadence = Cadence;
	if (B.Clip == Nom) return true;
	const FString N = FString::Printf(TEXT("A_%s_%s"), *B.Espece, *Nom);
	UAnimSequence* Q = Actif<UAnimSequence>(FString::Printf(TEXT("/Game/Animaux/%s/%s.%s"), *B.Espece, *N, *N));
	if (!Q) return false;
	B.A->Joue(Q, Fondu, Cadence, bBoucle, bBoucle ? -1.f : 0.f);
	B.Clip = Nom;
	B.DebutClip = S->Horloge;
	return true;
}

void FVCRencontre::PoserBete(FVCAnimal& B) const
{
	if (B.Valide()) B.C->SetWorldLocationAndRotation(B.P, Sens(B.Cap - 90.f));
}

FVector FVCRencontre::OsBete(const FVCAnimal& B, const TCHAR* Os) const
{
	return B.Valide() && B.C->GetBoneIndex(Os) != INDEX_NONE ? B.C->GetBoneLocation(Os) : B.P + FVector(0, 0, 40);
}

// ------------------------------------------------------------------ caméra

void FVCRencontre::Camera(const FVector& Cible, float Lacet, float Distance, float Haut, float Champ)
{
	if (!PC || CVarCamera.GetValueOnGameThread() == 0) return;
	const float Derive = 5.f * FMath::Sin(S->Horloge * 0.17);
	FVector P = Cible + Sens(Cap + Lacet + Derive).Vector() * Distance + FVector(0, 0, Haut);
	FCollisionQueryParams Q(SCENE_QUERY_STAT(VCCam), false);
	if (Perso) Q.AddIgnoredActor(Perso);
	Q.AddIgnoredActor(S->Porteur);
	FHitResult H;
	if (S->GetWorld()->SweepSingleByChannel(H, Cible, P, FQuat::Identity, ECC_Camera, FCollisionShape::MakeSphere(14.f), Q) && !H.bStartPenetrating) P = H.Location;
	if (!Vue.IsValid())
	{
		Vue = S->GetWorld()->SpawnActor<ACameraActor>(P, (Cible - P).Rotation());
		if (!Vue.IsValid()) return;
		Vue->GetCameraComponent()->bConstrainAspectRatio = false;
		bCamPosee = false;
	}
	ACameraActor* A = Vue.Get();
	if (!bCamPosee)
	{
		CamP = P; CamC = Cible;
		A->SetActorLocationAndRotation(CamP, (CamC - CamP).Rotation());
		PC->SetViewTargetWithBlend(A, 1.4f, VTBlend_EaseInOut, 2.f);
		bCamPosee = true;
	}
	CamP = FMath::VInterpTo(CamP, P, Dt_, 1.3f);
	CamC = FMath::VInterpTo(CamC, Cible, Dt_, 2.2f);
	A->SetActorLocationAndRotation(CamP, (CamC - CamP).Rotation());
	UCameraComponent* C = A->GetCameraComponent();
	C->SetFieldOfView(Champ);
	const float F = CVarFlou.GetValueOnGameThread();
	C->PostProcessSettings.bOverride_DepthOfFieldFstop = F > 0.f;
	C->PostProcessSettings.DepthOfFieldFstop = F;
	C->PostProcessSettings.bOverride_DepthOfFieldFocalDistance = F > 0.f;
	C->PostProcessSettings.DepthOfFieldFocalDistance = FVector::Dist(CamP, CamC);
}

void FVCRencontre::CameraRendre()
{
	if (bCamPosee && PC && Perso) PC->SetViewTargetWithBlend(Perso, 1.1f, VTBlend_EaseInOut, 2.f);
	if (Vue.IsValid()) Vue->SetLifeSpan(2.f);
	Vue.Reset();
	bCamPosee = false;
}

// ------------------------------------------------------------------ déroulement

void FVCRencontre::Commencer()
{
	Phase = 1;
	T = TPhase = 0.f;
	Estompe = 1.f;
	Cam = FVCCamille();
	LisseG = FVCGeste();
	PoidsBras[0] = PoidsBras[1] = 0.f;
	MainLisse[0] = MainLisse[1] = FVector::ZeroVector;
}

void FVCRencontre::Arreter()
{
	if (Phase == 3 || Phase == 0) return;
	const bool bJamais = Phase == 1;
	Phase = 3;
	TPhase = bJamais ? 10.f : 0.f;
}

void FVCRencontre::TickApproche(float Dt)
{
	UCharacterMovementComponent* Cm = Perso->GetCharacterMovement();
	FVector But; float Sns;
	Place(But, Sns);
	const FVector L = Perso->GetActorLocation();
	const FVector2D V(But.X - L.X, But.Y - L.Y);
	const float D = V.Size();
	if (TPhase > 0.5f && In->Marche()) { Arreter(); return; }
	if (D > 12.f && TPhase < 5.f && Cm->MovementMode == MOVE_Walking)
	{
		const FVector2D U = V / D;
		Perso->AddMovementInput(FVector(U.X, U.Y, 0), FMath::Clamp(D / 120.f, 0.3f, 0.75f));
		if (TPhase > 2.f && Cm->Velocity.Size2D() < 8.f) TPhase = 5.f;
		return;
	}
	// derniers centimètres et demi-tour : glissés, marche coupée
	if (Cm->MovementMode != MOVE_None) { Cm->StopMovementImmediately(); Cm->DisableMovement(); TPhase = 5.f; }
	const FVector N(FMath::FInterpTo(L.X, But.X, Dt, 5.f), FMath::FInterpTo(L.Y, But.Y, Dt, 5.f), L.Z);
	const float Yaw = FMath::FixedTurn(Perso->GetActorRotation().Yaw, Sns, 220.f * Dt);
	Perso->SetActorLocationAndRotation(N, FRotator(0, Yaw, 0));
	if (FVector::Dist2D(N, But) < 4.f && FMath::Abs(FMath::FindDeltaAngleDegrees(Yaw, Sns)) < 3.f || TPhase > 6.5f)
	{
		Phase = 2;
		TPhase = T = 0.f;
		if (!bAssise)
		{
			USkeletalMeshComponent* M = In->GesteDebut(UVCGesteAnim::StaticClass());
			AnimCamille = M ? Cast<UVCGesteAnim>(M->GetAnimInstance()) : nullptr;
			if (!AnimCamille.IsValid()) { Arreter(); return; }
			if (!Repos) Repos = Actif<UAnimSequence>(TEXT("/Game/Characters/UEFN_Mannequin/Animations/Idle/M_Relaxed_Stand_Idle_Loop.M_Relaxed_Stand_Idle_Loop"));
			AnimCamille->Jouer(Repos, 0.f);
		}
		Debut();
	}
}

/** Retouches lissées sur le mannequin, et bras de Camille par la cinématique inverse d'ABP_Camille. */
void FVCRencontre::AppliquerCamille(float Dt)
{
	USkeletalMeshComponent* B = In->CorpsCamille();
	USkeletalMeshComponent* M = AnimCamille.IsValid() ? AnimCamille->GetSkelMeshComponent() : nullptr;
	const float K = 3.2f, E = Estompe;
	LisseG.Descente = FMath::FInterpTo(LisseG.Descente, Cam.Descente * E, Dt, K);
	LisseG.Genou = FMath::FInterpTo(LisseG.Genou, Cam.Genou * E, Dt, K);
	LisseG.Penche = FMath::FInterpTo(LisseG.Penche, Cam.Penche * E, Dt, K);
	LisseG.PoidsRegard = FMath::FInterpTo(LisseG.PoidsRegard, Cam.PoidsRegard * E, Dt, K);
	LisseG.RoulisTete = FMath::FInterpTo(LisseG.RoulisTete, Cam.RoulisTete * E, Dt, K);
	for (int32 c = 0; c < 2; ++c) LisseG.Poing[c] = FMath::FInterpTo(LisseG.Poing[c], Cam.Poing[c] * E, Dt, K);
	if (M)
	{
		const FVector R = M->GetComponentTransform().InverseTransformPosition(Cam.Regard);
		LisseG.Regard = LisseG.Regard.IsZero() ? R : FMath::VInterpTo(LisseG.Regard, R, Dt, 5.f);
		AnimCamille->G = LisseG;
		AnimCamille->Avancer(Dt);
	}
	if (!B) return;
	FVector Vise[2], Coude[2];
	FRotator Poignet[2];
	float Max = 0.f;
	const FVector Av = AvantCamille(), Dr = Perso->GetActorRightVector();
	for (int32 c = 0; c < 2; ++c)
	{
		const FString Co = c ? TEXT("r") : TEXT("l");
		const FName Ep(*(TEXT("upperarm_") + Co)), Av_(*(TEXT("lowerarm_") + Co)), Ma(*(TEXT("hand_") + Co));
		PoidsBras[c] = FMath::FInterpTo(PoidsBras[c], Cam.PoidsMain[c] * E, Dt, 3.5f);
		const float W = PoidsBras[c];
		Max = FMath::Max(Max, W);
		const FVector Epaule = B->GetBoneLocation(Ep);
		// bras libre : comme le mannequin (la cinématique d'ABP_Camille a un seul poids pour les deux bras)
		FVector Libre = B->GetBoneLocation(Ma);
		FQuat LibreQ = FQuat::Identity;
		if (M && M->GetBoneIndex(Ep) != INDEX_NONE)
		{
			Libre = Epaule + (M->GetBoneLocation(Ma) - M->GetBoneLocation(Ep)) * 0.95f;
			LibreQ = M->GetBoneQuaternion(Av_).Inverse() * M->GetBoneQuaternion(Ma);
		}
		if (Cam.PoidsMain[c] > 0.f) MainLisse[c] = MainLisse[c].IsZero() ? Cam.Main[c] : FMath::VInterpTo(MainLisse[c], Cam.Main[c], Dt, 12.f);
		Vise[c] = MainLisse[c].IsZero() ? Libre : FMath::Lerp(Libre, MainLisse[c], double(FMath::SmoothStep(0.f, 1.f, W)));
		Coude[c] = Epaule + FVector(0, 0, -34) + Dr * (c ? 26.f : -26.f) - Av * 12.f;
		FQuat Q = LibreQ;
		// poignet orienté : doigts et paume voulus, d'après les axes de la main dans la pose de référence du corps
		const USkeletalMesh* SKM = B->GetSkeletalMeshAsset();
		if (SKM && !Cam.Doigts[c].IsNearlyZero() && W > 0.01f)
		{
			const FReferenceSkeleton& Rs = SKM->GetRefSkeleton();
			const int32 I = Rs.FindBoneIndex(Ma), Ij = Rs.FindBoneIndex(*(TEXT("middle_01_") + Co)), Ix = Rs.FindBoneIndex(*(TEXT("index_01_") + Co)), Ik = Rs.FindBoneIndex(*(TEXT("pinky_01_") + Co));
			if (I >= 0 && Ij >= 0 && Ix >= 0 && Ik >= 0)
			{
				auto CS = [&Rs](int32 J) { FTransform Tr = Rs.GetRefBonePose()[J]; for (int32 p = Rs.GetParentIndex(J); p >= 0; p = Rs.GetParentIndex(p)) Tr = Tr * Rs.GetRefBonePose()[p]; return Tr; };
				const FTransform H = CS(I);
				const FVector O = H.GetLocation();
				const FVector F = (CS(Ij).GetLocation() - O).GetSafeNormal();
				FVector N = FVector::CrossProduct(CS(Ix).GetLocation() - O, CS(Ik).GetLocation() - O).GetSafeNormal();
				if (c == 1) N = -N;
				if (FVector::DotProduct(N, FVector(-FMath::Sign(O.X), 0, -1)) < 0.0) N = -N;
				const FQuat Inv = H.GetRotation().Inverse();
				const FQuat Monde = FRotationMatrix::MakeFromXZ(Cam.Doigts[c], Cam.Paume[c]).ToQuat() * FRotationMatrix::MakeFromXZ(Inv.RotateVector(F), Inv.RotateVector(N)).ToQuat().Inverse();
				const FQuat Loc = B->GetBoneQuaternion(Av_).Inverse() * Monde;
				Q = FQuat::Slerp(LibreQ, Loc, W);
			}
		}
		Poignet[c] = Q.Rotator();
	}
	In->Bras(Max > 0.005f ? FMath::Min(1.f, Max * 2.5f) : 0.f, Vise[0], Vise[1], Coude[0], Coude[1], Poignet[0], Poignet[1]);
}

bool FVCRencontre::Avancer(float Dt)
{
	Dt_ = Dt;
	T += Dt;
	TPhase += Dt;
	UCharacterMovementComponent* Cm = Perso->GetCharacterMovement();
	if (Phase == 1)
	{
		TickApproche(Dt);
		return Phase != 0;
	}
	if (Phase == 2)
	{
		Jouer(Dt);
		if (TPhase > 1.2f && In->Marche()) Arreter();
		else AppliquerCamille(Dt);
		return true;
	}
	// sortie
	Estompe = FMath::FInterpConstantTo(Estompe, 0.f, Dt, 1.f);
	const bool bFini = Sortir(Dt);
	if (AnimCamille.IsValid() || bAssise) AppliquerCamille(Dt);
	if (!bFini) return true;
	In->Bras(0.f, FVector::ZeroVector, FVector::ZeroVector, FVector::ZeroVector, FVector::ZeroVector, FRotator::ZeroRotator, FRotator::ZeroRotator);
	if (!bAssise) In->GesteFin();
	Fin();
	CameraRendre();
	if (Cm && Cm->MovementMode == MOVE_None) Cm->SetMovementMode(MOVE_Walking);
	AnimCamille.Reset();
	Phase = 0;
	return false;
}

// ================================================================== sous-système

bool UVCRencontres::DoesSupportWorldType(const EWorldType::Type WorldType) const
{
	return WorldType == EWorldType::Game || WorldType == EWorldType::PIE;
}

TStatId UVCRencontres::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UVCRencontres, STATGROUP_Tickables); }

void UVCRencontres::Deinitialize()
{
	if (Ecran.IsValid() && GEngine && GEngine->GameViewport) GEngine->GameViewport->RemoveViewportWidgetContent(Ecran.ToSharedRef());
	Ecran.Reset();
	Scenes.Reset();
	Super::Deinitialize();
}

void UVCRencontres::Charger()
{
	bCharge = true;
	FString Texte;
	TSharedPtr<FJsonObject> O;
	const FString F = FPaths::ProjectDir() / TEXT("Data/rencontres.json");
	if (!FFileHelper::LoadFileToString(Texte, *F) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Texte), O) || !O.IsValid()) return;
	const FString Carte = GetWorld()->GetMapName();
	for (const auto& Paire : O->Values)
	{
		const FString Niveau(*Paire.Key);
		// la grande carte contient la ville à sa place d'origine : ses rencontres y valent
		if (!Carte.Contains(Niveau) && !(Niveau.Contains(TEXT("L_VieuxCarre")) && Carte.Contains(TEXT("L_Monde")))) continue;
		for (const TSharedPtr<FJsonValue>& V : Paire.Value->AsArray())
		{
			const TSharedPtr<FJsonObject> C = V->AsObject();
			TSharedPtr<FVCRencontre> R = VCCreerRencontre(C->GetStringField(TEXT("type")));
			const TArray<TSharedPtr<FJsonValue>>* P = nullptr;
			if (!R.IsValid() || !C->TryGetArrayField(TEXT("p"), P) || P->Num() < 3) continue;
			R->Id = C->GetStringField(TEXT("id"));
			R->Lieu = FVector((*P)[0]->AsNumber(), (*P)[1]->AsNumber(), (*P)[2]->AsNumber());
			R->Cap = float(C->GetNumberField(TEXT("cap")));
			double H = -1.0;
			C->TryGetNumberField(TEXT("heure"), H);
			R->Heure = float(H);
			R->Cfg = C;
			R->S = this;
			Scenes.Add(R);
		}
	}
	UE_LOG(LogVCRencontre, Log, TEXT("%d rencontres dans %s"), Scenes.Num(), *Carte);
}

FString UVCRencontres::IdEnCours() const { return Scenes.IsValidIndex(Jouee) ? Scenes[Jouee]->Id : FString(); }
FString UVCRencontres::IdProposee() const { return Scenes.IsValidIndex(Proposee) ? Scenes[Proposee]->Id : FString(); }

bool UVCRencontres::Touche()
{
	if (Jouee != INDEX_NONE)
	{
		Scenes[Jouee]->Arreter();
		return true;
	}
	if (Proposee == INDEX_NONE || CVarRencontres.GetValueOnGameThread() == 0) return false;
	UVCInteractionSousSysteme* In = GetWorld()->GetSubsystem<UVCInteractionSousSysteme>();
	if (!In || In->Occupee() || !In->Camille()) return false;
	Jouee = Proposee;
	Proposee = INDEX_NONE;
	Invite.Reset();
	Scenes[Jouee]->Commencer();
	UE_LOG(LogVCRencontre, Log, TEXT("commence : %s"), *Scenes[Jouee]->Id);
	return true;
}

void UVCRencontres::Tick(float DeltaTime)
{
	UWorld* W = GetWorld();
	if (!W || !W->IsGameWorld()) return;
	const float Dt = FMath::Clamp(DeltaTime, 0.f, 0.1f);
	Horloge += Dt;
	if (!bCharge)
	{
		Charger();
		if (FParse::Value(FCommandLine::Get(), TEXT("VCRencontreEssai="), Dossier))
		{
			FString L;
			if (FParse::Value(FCommandLine::Get(), TEXT("VCRencontres="), L, false)) L.ParseIntoArray(Choix, TEXT(","));
		}
	}
	if (!Scenes.Num()) return;
	APlayerController* PC = UGameplayStatics::GetPlayerController(W, 0);
	UVCInteractionSousSysteme* In = W->GetSubsystem<UVCInteractionSousSysteme>();
	ACharacter* C = In ? In->Camille() : nullptr;
	if (!PC || !C) return;
	if (!Porteur)
	{
		FActorSpawnParameters P;
		P.ObjectFlags |= RF_Transient;
		Porteur = W->SpawnActor<AVCRencontrePorteur>(P);
	}
	if (!Ecran.IsValid() && W->GetGameInstance())
	{
		if (UGameViewportClient* V = W->GetGameInstance()->GetGameViewportClient())
		{
			Ecran = SNew(SVCRencontreEcran, this);
			V->AddViewportWidgetContent(Ecran.ToSharedRef(), 31);
		}
	}
	RepliqueT += Dt;
	if (RepliqueT > RepliqueDuree) Replique.Reset();
	const bool bActif = CVarRencontres.GetValueOnGameThread() != 0;
	const FVector P = C->GetActorLocation();
	Invite.Reset();
	Proposee = INDEX_NONE;
	for (int32 i = 0; i < Scenes.Num(); ++i)
	{
		FVCRencontre& R = *Scenes[i];
		R.Perso = C; R.PC = PC; R.In = In; R.DemiCapsule = C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
		if (!bActif && Jouee == i) { R.Arreter(); }
		if (Jouee == i)
		{
			if (!R.Avancer(Dt)) { Jouee = INDEX_NONE; UE_LOG(LogVCRencontre, Log, TEXT("finie : %s"), *R.Id); }
			else if (R.Phase == 2 && R.TPhase > 0.5f && R.TPhase < 7.f) Invite = TEXT("F  Arrêter");
			continue;
		}
		if (Masquees.Contains(R.Id))
		{
			if (R.bMontee) R.Demonter();
			continue;
		}
		const float D = FVector::Dist2D(P, R.Lieu);
		if (!R.bMontee)
		{
			// le sol doit être chargé
			float Z;
			if (bActif && D < 4500.f && R.Sol(R.Lieu, Z))
			{
				R.Lieu.Z = Z;
				R.bMontee = true;
				R.Monter();
				UE_LOG(LogVCRencontre, Log, TEXT("montée : %s à z %.0f"), *R.Id, Z);
			}
			continue;
		}
		if (D > 6000.f || !bActif) { R.Demonter(); continue; }
		R.Veiller(Dt);
		if (Jouee == INDEX_NONE && !In->Occupee() && FMath::Abs(P.Z - R.DemiCapsule - R.Lieu.Z) < 250.f)
		{
			const FString I = R.Proposer(P);
			if (!I.IsEmpty()) { Invite = I; Proposee = i; }
		}
	}
	if (!Dossier.IsEmpty()) TickEssai(Dt);
}

FString UVCRencontres::Etat(const UObject* Contexte)
{
	const UWorld* W = GEngine ? GEngine->GetWorldFromContextObject(Contexte, EGetWorldErrorMode::ReturnNull) : nullptr;
	const UVCRencontres* S = W ? W->GetSubsystem<UVCRencontres>() : nullptr;
	if (!S) return TEXT("{}");
	FString R = FString::Printf(TEXT("{\"jouee\":\"%s\",\"phase\":%d,\"proposee\":\"%s\",\"invite\":\"%s\",\"montees\":["),
		S->Jouee >= 0 ? *S->Scenes[S->Jouee]->Id : TEXT(""), S->Jouee >= 0 ? S->Scenes[S->Jouee]->Phase : 0, S->Proposee >= 0 ? *S->Scenes[S->Proposee]->Id : TEXT(""), *S->Invite);
	bool bPremier = true;
	for (const auto& X : S->Scenes) if (X->bMontee) { R += (bPremier ? TEXT("\"") : TEXT(",\"")) + X->Id + TEXT("\""); bPremier = false; }
	return R + TEXT("]}");
}

// ------------------------------------------------------------------ essai automatique
void UVCRencontres::TickEssai(float Dt)
{
	if (Horloge < 14.0) return;
	UWorld* W = GetWorld();
	APlayerController* PC = UGameplayStatics::GetPlayerController(W, 0);
	ACharacter* C = Cast<ACharacter>(PC ? PC->GetPawn() : nullptr);
	if (!C) return;
	auto Capture = [&](const FString& Nom) { FScreenshotRequest::RequestScreenshot(Dossier / Nom + TEXT(".png"), true, false); };
	auto Suivant = [&]()
	{
		for (++IEssai; IEssai < Scenes.Num(); ++IEssai) if (!Choix.Num() || Choix.Contains(Scenes[IEssai]->Id)) break;
		TEssai = 0.f; EtapeEssai = 0; IPrise = 0;
	};
	if (IEssai < 0) Suivant();
	if (!Scenes.IsValidIndex(IEssai))
	{
		FFileHelper::SaveStringToFile(Mesures, *(Dossier / TEXT("mesures.txt")), FFileHelper::EEncodingOptions::ForceUTF8);
		FPlatformMisc::RequestExit(false);
		return;
	}
	FVCRencontre& R = *Scenes[IEssai];
	TEssai += Dt;
	FVector But; float Sns;
	R.Perso = C; R.DemiCapsule = C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	auto Mesurer = [&]()
	{
		SommeDt += FApp::GetDeltaTime();
		SommeGpu += FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles());
		SommeJeu += FPlatformTime::ToMilliseconds(GGameThreadTime);
		++NbDt;
	};
	auto Noter = [&](const TCHAR* Quoi)
	{
		if (NbDt) Mesures += FString::Printf(TEXT("%s %s : image %.2f ms, gpu %.2f ms, jeu %.2f ms (%d images)\n"), *R.Id, Quoi, 1000.0 * SommeDt / NbDt, SommeGpu / NbDt, SommeJeu / NbDt, NbDt);
		SommeDt = SommeGpu = SommeJeu = 0.0; NbDt = 0;
	};
	switch (EtapeEssai)
	{
	case 0:
	{
		if (R.Heure >= 0.f)
		{
			const FString Carte = W->GetMapName();
			PC->ConsoleCommand(FString::Printf(TEXT("%s %f"), Carte.Contains(TEXT("L_Bayou")) ? TEXT("vc.bayou.heure") : Carte.Contains(TEXT("Garden")) ? TEXT("vc.garden.heure") : TEXT("vc.foule.heure"), R.Heure));
		}
		R.Place(But, Sns);
		const FVector Dep = R.Lieu + FRotator(0, R.Cap, 0).Vector() * -190.f;
		C->TeleportTo(Dep + FVector(0, 0, R.DemiCapsule + 25.f), FRotator(0, R.Cap, 0), false, true);
		PC->SetControlRotation(FRotator(-12.f, R.Cap, 0));
		EtapeEssai = 1; TEssai = 0.f;
		break;
	}
	case 1:          // laisser charger, puis placer à côté du point de départ
		if (TEssai > 5.f)
		{
			R.Place(But, Sns);
			if (R.Proposer(C->GetActorLocation()).IsEmpty())
			{
				const FVector Dep = But - FRotator(0, Sns, 0).Vector() * 70.f;
				float Z = R.Lieu.Z;
				R.Sol(Dep, Z);
				C->TeleportTo(FVector(Dep.X, Dep.Y, Z + R.DemiCapsule + 4.f), FRotator(0, Sns, 0), false, true);
				PC->SetControlRotation(FRotator(-12.f, Sns, 0));
			}
			EtapeEssai = 2; TEssai = 0.f;
		}
		break;
	case 2:          // repos : image de l'invite et mesure
		if (TEssai > 4.f) Mesurer();
		if (TEssai > 8.f)
		{
			Noter(TEXT("repos"));
			Mesures += FString::Printf(TEXT("%s avant : %s ; camille %s ; lieu %s\n"), *R.Id, *Etat(this), *C->GetActorLocation().ToCompactString(), *R.Lieu.ToCompactString());
			Capture(R.Id + TEXT("_0"));
			EtapeEssai = 3; TEssai = 0.f;
		}
		break;
	case 3:
		if (TEssai > 0.5f)
		{
			if (!Touche()) { Mesures += R.Id + TEXT(" : non proposée\n"); Suivant(); break; }
			EtapeEssai = 4; TEssai = 0.f;
		}
		break;
	case 4:
	{
		const TArray<float> I = R.Instants();
		if (R.Phase != 2) TEssai = 0.f;
		else if (TEssai > 2.f) Mesurer();
		if (R.Phase == 2 && I.IsValidIndex(IPrise) && R.TPhase >= I[IPrise]) { Capture(FString::Printf(TEXT("%s_%d"), *R.Id, ++IPrise)); Mesures += FString::Printf(TEXT("%s t=%.1f main droite %s camille %s\n"), *R.Id, R.TPhase, *R.OsCamille(TEXT("hand_r")).ToCompactString(), *R.Cam.Main[1].ToCompactString()); }
		if (!I.IsValidIndex(IPrise) && TEssai > 0.3f && R.Phase == 2) { Noter(TEXT("scene")); Touche(); EtapeEssai = 5; TEssai = 0.f; }
		if (Jouee == INDEX_NONE) { Mesures += R.Id + TEXT(" : interrompue\n"); EtapeEssai = 5; TEssai = 0.f; }
		break;
	}
	case 5:
		if (TEssai > 4.f)
		{
			Mesures += FString::Printf(TEXT("%s apres : %s ; mouvement %d\n"), *R.Id, *Etat(this), int32(C->GetCharacterMovement()->MovementMode));
			Capture(R.Id + TEXT("_fin"));
			EtapeEssai = 6; TEssai = 0.f;
		}
		break;
	default:
		if (TEssai > 1.f) { FFileHelper::SaveStringToFile(Mesures, *(Dossier / TEXT("mesures.txt")), FFileHelper::EEncodingOptions::ForceUTF8); Suivant(); }
		break;
	}
}
