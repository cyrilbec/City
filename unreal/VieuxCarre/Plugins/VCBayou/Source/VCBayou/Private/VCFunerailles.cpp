// Les funérailles sur l'eau : voir VCFunerailles.h et docs/BAYOU.md.
#include "VCFunerailles.h"
#include "VCBayou.h"
#include "VCMagie.h"

#include "Animation/AnimSequence.h"
#include "Components/AudioComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInterface.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCFunerailles, Log, All);

static TAutoConsoleVariable<int32> CVarFunerailles(TEXT("vc.funerailles"), 1, TEXT("Cortège de barques à l'aube sur le bayou : 1 oui, 0 non."));

namespace
{
	// du chenal de l'est au ponton de la chapelle, entre les troncs (chemin calculé sur le semis)
	const FVector2D CHEMIN[] = { { 470, 418 }, { 408.5, 425.5 }, { 400, 424 }, { 387.5, 419.5 }, { 371, 418 }, { 346.5, 425.5 }, { 299, 396.5 }, { 292.5, 396 }, { 284, 389 } };
	const int32 NB = 5;
	const float ECART = 7.5f, ALLURE = 1.15f;
	template <class T> T* Charge(const FString& Chemin) { return LoadObject<T>(nullptr, *FString::Printf(TEXT("%s.%s"), *Chemin, *FPaths::GetBaseFilename(Chemin)), nullptr, LOAD_NoWarn); }
	float Longueur()
	{
		float L = 0.f;
		for (int32 i = 1; i < UE_ARRAY_COUNT(CHEMIN); ++i) L += float(FVector2D::Distance(CHEMIN[i - 1], CHEMIN[i]));
		return L;
	}
}

bool UVCFuneraillesSousSysteme::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* W = Cast<UWorld>(Outer);
	return VCBayouRepere::Ici(W);
}

TStatId UVCFuneraillesSousSysteme::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UVCFuneraillesSousSysteme, STATGROUP_Tickables); }

FVector UVCFuneraillesSousSysteme::Point(float Metres) const
{
	float D = FMath::Max(Metres, 0.f);
	for (int32 i = 1; i < UE_ARRAY_COUNT(CHEMIN); ++i)
	{
		const float L = float(FVector2D::Distance(CHEMIN[i - 1], CHEMIN[i]));
		if (D <= L || i == UE_ARRAY_COUNT(CHEMIN) - 1) { const FVector2D P = FMath::Lerp(CHEMIN[i - 1], CHEMIN[i], double(FMath::Min(D / L, 1.f))); return FVector(P.X, P.Y, 0); }
		D -= L;
	}
	return FVector(CHEMIN[0].X, CHEMIN[0].Y, 0);
}

void UVCFuneraillesSousSysteme::OnWorldBeginPlay(UWorld& W)
{
	Super::OnWorldBeginPlay(W);
	if (!VCBayouRepere::Zone.bMonde) Installer(W);          // ailleurs : au Tick
}

void UVCFuneraillesSousSysteme::Installer(UWorld& W)
{
	bInstalle = true;
	FActorSpawnParameters SP; SP.ObjectFlags |= RF_Transient;
	Porteur = W.SpawnActor<AVCBayouPorteur>(SP);

	auto Piece = [&](AActor* A, const TCHAR* Chemin, const FVector& Pos, const FRotator& R, const FVector& Echelle) -> UStaticMeshComponent*
	{
		UStaticMesh* M = Charge<UStaticMesh>(Chemin);
		if (!M) { UE_LOG(LogVCFunerailles, Warning, TEXT("maillage absent : %s"), Chemin); return nullptr; }
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(A, NAME_None, RF_Transient);
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(M);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetupAttachment(A->GetRootComponent());
		C->SetRelativeTransform(FTransform(R, Pos, Echelle));
		C->RegisterComponent();
		return C;
	};
	// une personne : position dans la barque (cm), cap par rapport à la proue (degrés), clip ; vêtue de noir
	auto Personne = [&](AActor* A, const TCHAR* Nom, int32 Variante, const TCHAR* Clip, const FVector& Pos, float Cap, float Temps) -> USkeletalMeshComponent*
	{
		const TCHAR* Sexe = FCString::Strncmp(Nom, TEXT("Female"), 6) == 0 ? TEXT("F") : TEXT("M");
		USkeletalMesh* M = Charge<USkeletalMesh>(FString::Printf(TEXT("/Game/Passants/Personnages/%s/SKM_%s_v%d"), Nom, Nom, Variante));
		UAnimSequence* An = Charge<UAnimSequence>(FString::Printf(TEXT("/Game/Passants/Animations/%s/A_%s_%s"), Sexe, Sexe, Clip));
		if (!M || !An) { UE_LOG(LogVCFunerailles, Warning, TEXT("personne absente : %s %s"), Nom, Clip); return nullptr; }
		USkeletalMeshComponent* C = NewObject<USkeletalMeshComponent>(A, NAME_None, RF_Transient);
		C->SetMobility(EComponentMobility::Movable);
		C->SetSkeletalMeshAsset(M);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		VCMagie::SansLunettes(C);
		C->SetupAttachment(A->GetRootComponent());
		C->SetRelativeLocationAndRotation(Pos, FRotator(0, Cap - 90.f, 0));          // le maillage regarde +y
		C->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
		C->RegisterComponent();
		C->SetAnimationMode(EAnimationMode::AnimationSingleNode);
		C->PlayAnimation(An, true);
		C->SetPosition(FMath::Fmod(Temps, An->GetPlayLength()), false);
		const float Noir[6] = { 0.014f, 0.013f, 0.016f, 0.009f, 0.008f, 0.010f };
		for (int32 i = 0; i < 6; ++i) C->SetCustomPrimitiveDataFloat(i, Noir[i]);
		const float Peau[3] = { 0.30f, 0.17f, 0.10f };
		for (int32 i = 0; i < 3; ++i) C->SetCustomPrimitiveDataFloat(6 + i, Peau[i] * (0.6f + 0.2f * float((int32(Temps * 7)) % 5)));
		return C;
	};
	const TCHAR* BARQUE = TEXT("/Game/Bayou/Maillages/SM_barque");
	UMaterialInterface* Bois = Charge<UMaterialInterface>(TEXT("/Game/Bayou/Materiaux/MI_m_planche"));
	const TCHAR* GENS[] = { TEXT("Male_Adult_13"), TEXT("Female_Adult_04"), TEXT("Male_Adult_01"), TEXT("Female_Adult_09"), TEXT("Male_Adult_06"), TEXT("Female_Adult_12"), TEXT("Male_Adult_20"), TEXT("Female_Adult_02") };
	const int32 VAR[] = { 0, 1, 0, 0, 0, 0, 0, 0 };          // variantes sans sac à dos
	int32 K = 0;
	for (int32 b = 0; b < NB; ++b)
	{
		AActor* A = W.SpawnActor<AVCBayouPorteur>(SP);
		Barques.Add(A);
		Piece(A, BARQUE, FVector::ZeroVector, FRotator::ZeroRotator, FVector(1));
		Piece(A, TEXT("/Game/Bayou/Maillages/SM_lampe_tempete"), FVector(250, 0, 99), FRotator::ZeroRotator, FVector(1));
		UPointLightComponent* L = NewObject<UPointLightComponent>(A, NAME_None, RF_Transient);
		L->SetMobility(EComponentMobility::Movable);
		L->SetupAttachment(A->GetRootComponent());
		L->SetRelativeLocation(FVector(252, 0, 108));
		L->IntensityUnits = ELightUnits::Candelas; L->Intensity = 0.f; L->bUseTemperature = true; L->Temperature = 2400.f; L->AttenuationRadius = 900.f; L->SourceRadius = 4.f; L->VolumetricScatteringIntensity = 1.2f;
		L->CastShadows = false; L->bAllowMegaLights = true; L->MaxDrawDistance = 18000.f; L->MaxDistanceFadeRange = 3000.f;
		L->RegisterComponent();
		Lanternes.Add(L);
		// le passeur, debout à l'arrière avec sa perche
		Personne(A, b % 2 ? TEXT("Male_Adult_14") : TEXT("Male_Adult_15"), 0, TEXT("idle_neutral_01"), FVector(-178, 0, -8), 0.f, 1.7f * b);
		if (UStaticMeshComponent* P = Piece(A, TEXT("/Engine/BasicShapes/Cylinder"), FVector(-160, 42, 55), FRotator(-22.f, 0, 8.f), FVector(0.035, 0.035, 3.0))) if (Bois) P->SetMaterial(0, Bois);
		if (b == 0)
		{
			// en tête, le trompettiste
			if (USkeletalMeshComponent* C = Personne(A, TEXT("Male_Adult_07"), 0, TEXT("joue_trompette"), FVector(55, 0, -8), 0.f, 0.f))
			{
				C->TickAnimation(0.f, false); C->RefreshBoneTransforms();
				const FName Main = C->GetBoneIndex(TEXT("Bip01-Spine2")) != INDEX_NONE ? FName(TEXT("Bip01-Spine2")) : C->GetBoneIndex(TEXT("Bip01 Spine2")) != INDEX_NONE ? FName(TEXT("Bip01 Spine2")) : FName(TEXT("Bip01_Spine2"));          // l'os qui la porte (tools/pose_musiciens.py)
				if (UStaticMesh* M = Charge<UStaticMesh>(TEXT("/Game/Passants/Accessoires/SM_trompette")); M && C->GetBoneIndex(Main) != INDEX_NONE)
				{
					UStaticMeshComponent* T = NewObject<UStaticMeshComponent>(A, NAME_None, RF_Transient);
					T->SetMobility(EComponentMobility::Movable);
					T->SetStaticMesh(M); T->SetCollisionEnabled(ECollisionEnabled::NoCollision);
					T->SetupAttachment(C, Main);          // maillage écrit dans le repère de l'os (tools/pose_musiciens.py) : sans décalage
					T->RegisterComponent();
				}
			}
			Trompette = NewObject<UAudioComponent>(A, NAME_None, RF_Transient);
			Trompette->SetupAttachment(A->GetRootComponent());
			Trompette->SetRelativeLocation(FVector(70, 0, 160));
			Trompette->bAutoActivate = false;
			Trompette->SetSound(Charge<USoundBase>(TEXT("/Game/Sons/bayou_lamento_0")));
			Trompette->bOverrideAttenuation = true;
			FSoundAttenuationSettings& R = Trompette->AttenuationOverrides;
			R.bAttenuate = R.bSpatialize = true; R.AttenuationShapeExtents = FVector(700.f, 0, 0); R.FalloffDistance = 11000.f; R.bAttenuateWithLPF = true; R.LPFRadiusMin = 3000.f; R.LPFRadiusMax = 11000.f;
			Trompette->RegisterComponent();
		}
		else if (b == 1)
			Piece(A, TEXT("/Game/Bayou/Maillages/SM_cercueil"), FVector(40, 0, 26), FRotator::ZeroRotator, FVector(1));
		else
			for (int32 i = 0; i < (b == 4 ? 2 : 3); ++i, ++K)          // la famille, assise sur les bancs
				Personne(A, GENS[K % 8], VAR[K % 8], TEXT("sit_chair_idle_neutral_01"), FVector(i == 0 ? 112 : i == 1 ? 10 : -92, (i % 2 ? 6 : -6), -22), 0.f, 2.3f * K);
	}
	Petales = NewObject<UInstancedStaticMeshComponent>(Porteur, NAME_None, RF_Transient);
	Petales->SetMobility(EComponentMobility::Movable);
	Petales->SetStaticMesh(Charge<UStaticMesh>(TEXT("/Game/Bayou/Maillages/SM_petales")));
	Petales->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Petales->SetCastShadow(false);
	Petales->SetupAttachment(Porteur->GetRootComponent());
	Petales->RegisterComponent();
	Montrer(false);
}

void UVCFuneraillesSousSysteme::Placer(float Metres)
{
	S = Metres; bActif = true; DernierPetale = 0.f;
	if (!Petales || !Petales->GetStaticMesh()) return;
	Petales->ClearInstances();
	for (float D = FMath::Max(0.f, Metres - 70.f); D < Metres - ECART - 2.6f; D += 1.1f)
	{
		const FVector P = Point(D) + FVector(FMath::FRandRange(-0.5f, 0.5f), FMath::FRandRange(-0.5f, 0.5f), 0.012);
		Petales->AddInstance(FTransform(FRotator(0, FMath::FRandRange(0.f, 360.f), 0), Ue(P), FVector(FMath::FRandRange(0.6f, 1.15f))), true);
		DernierPetale = D;
	}
}

void UVCFuneraillesSousSysteme::Montrer(bool bVisible)
{
	bVu = bVisible;
	for (AActor* A : Barques) if (A) A->SetActorHiddenInGame(!bVisible);
	if (Petales) Petales->SetVisibility(bVisible);
	if (Trompette) { if (bVisible) Trompette->FadeIn(3.f); else Trompette->Stop(); }
	if (!bVisible) for (UPointLightComponent* L : Lanternes) if (L) L->SetIntensity(0.f);
}

void UVCFuneraillesSousSysteme::Tick(float Dt)
{
	Super::Tick(Dt);
	if (!bInstalle)
	{
		const UVCBayouSousSysteme* Lui = GetWorld()->GetSubsystem<UVCBayouSousSysteme>();
		if (!Lui || !Lui->Pret() || !GetWorld()->HasBegunPlay()) return;
		Installer(*GetWorld());
	}
	UVCBayouSousSysteme* B = GetWorld()->GetSubsystem<UVCBayouSousSysteme>();
	if (!B || !Barques.Num()) return;
	Horloge += Dt;
	const float H = B->LireHeure();
	const bool bHeure = H >= 5.3f && H < 8.0f && CVarFunerailles.GetValueOnGameThread() > 0;
	if (!bHeure) { if (bVu) Montrer(false); bActif = false; return; }
	if (!bActif) { bActif = true; S = 30.f; }
	const float Fin = Longueur();
	if (!bVu) { Montrer(true); DernierPetale = 0.f; }
	S = FMath::Min(S + ALLURE * Dt, Fin);
	const float Lampe = FMath::GetMappedRangeValueClamped(FVector2f(6.4f, 7.8f), FVector2f(3.f, 0.7f), H);
	for (int32 b = 0; b < Barques.Num(); ++b)
	{
		const float Sb = FMath::Min(S - b * ECART, Fin - b * ECART);
		const FVector P = Point(Sb), T = Point(Sb + 3.f) - Point(Sb - 3.f);
		const float Yaw = -FMath::RadiansToDegrees(FMath::Atan2(T.Y, FMath::IsNearlyZero(T.X) && FMath::IsNearlyZero(T.Y) ? -1.0 : T.X));
		const float Zb = 1.2f * FMath::Sin(Horloge * 0.8f + b * 1.9f);
		if (Barques[b]) Barques[b]->SetActorLocationAndRotation(Ue(P) + FVector(0, 0, Zb), FRotator(0.3f * FMath::Sin(Horloge * 0.9f + b), Yaw, 0.7f * FMath::Sin(Horloge * 1.1f + b * 2.3f)));
		Lanternes[b]->SetIntensity(Lampe * (0.92f + 0.08f * FMath::Sin(Horloge * 7.f + b * 3.1f) * FMath::Sin(Horloge * 2.3f + b)));
	}
	// les pétales tombés de la barque du cercueil restent sur l'eau
	const float Sc = S - ECART - 2.6f;
	if (Petales && Petales->GetStaticMesh() && Sc > 0.f && FMath::Abs(Sc - DernierPetale) > 1.1f && Petales->GetInstanceCount() < 260)
	{
		DernierPetale = Sc;
		const FVector P = Point(Sc) + FVector(FMath::FRandRange(-0.5f, 0.5f), FMath::FRandRange(-0.5f, 0.5f), 0.012);
		Petales->AddInstance(FTransform(FRotator(0, FMath::FRandRange(0.f, 360.f), 0), Ue(P), FVector(FMath::FRandRange(0.6f, 1.15f))), true);
	}
	if (!bDit)
		if (const APlayerController* PC = GetWorld()->GetFirstPlayerController())
			if (const APawn* Moi = PC->GetPawn(); Moi && Barques[0] && FVector::Dist2D(Moi->GetActorLocation(), Barques[0]->GetActorLocation()) < 4500.f)
			{
				bDit = true;
				B->Annoncer(TEXT("Les funérailles sur l'eau"), TEXT("Ils remontent vers la chapelle oubliée."));
			}
}
