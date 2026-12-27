// Le rite de l'îlot des tambours : voir VCRituel.h et docs/BAYOU.md, « Rituel ».
#include "VCRituel.h"
#include "GameFramework/Actor.h"
#include "VCBayou.h"
#include "VCMagie.h"

#include "Animation/AnimSequence.h"
#include "Animation/Skeleton.h"
#include "Components/AudioComponent.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/LocalFogVolumeComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "ReferenceSkeleton.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCRite, Log, All);

static TAutoConsoleVariable<int32> CVarRite(TEXT("vc.rite"), 1, TEXT("Rite de l'îlot du bayou : 1 posé, 0 caché (mesure du coût)."));

namespace
{
	const float TEMPS = 11.633f / 24.f;
	float Lisse(float A, float B, float X) { return FMath::SmoothStep(A, B, X); }
	float Tire(uint32 G) { G = (G ^ 61u) ^ (G >> 16); G *= 9u; G ^= G >> 4; G *= 0x27d4eb2du; G ^= G >> 15; return float(G & 0xffffffu) / 16777216.f; }
	FVector V3(const TArray<TSharedPtr<FJsonValue>>& A) { return FVector(A[0]->AsNumber(), A[1]->AsNumber(), A.Num() > 2 ? A[2]->AsNumber() : 0.0); }
	template <class T> T* Charge(const FString& Chemin) { return LoadObject<T>(nullptr, *FString::Printf(TEXT("%s.%s"), *Chemin, *FPaths::GetBaseFilename(Chemin)), nullptr, LOAD_NoWarn); }
	int32 Os(const USkeletalMeshComponent* M, const TCHAR* Nom)
	{
		for (const TCHAR* S : { TEXT("-"), TEXT(" "), TEXT("_") })
		{
			const int32 I = M->GetBoneIndex(FName(*FString(Nom).Replace(TEXT("-"), S)));
			if (I != INDEX_NONE) return I;
		}
		return INDEX_NONE;
	}
	/** Position au repos d'un os, dans le repère du composant. */
	FTransform Repos(const USkeletalMeshComponent* M, int32 I)
	{
		const FReferenceSkeleton& R = M->GetSkeletalMeshAsset()->GetRefSkeleton();
		FTransform T = R.GetRefBonePose()[I];
		for (int32 P = R.GetParentIndex(I); P != INDEX_NONE; P = R.GetParentIndex(P)) T = T * R.GetRefBonePose()[P];
		return T;
	}
}

bool UVCRituelSousSysteme::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* W = Cast<UWorld>(Outer);
	return VCBayouRepere::Ici(W);
}

TStatId UVCRituelSousSysteme::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UVCRituelSousSysteme, STATGROUP_Tickables); }

bool UVCRituelSousSysteme::Lire()
{
	FString S;
	return FFileHelper::LoadFileToString(S, *(FPaths::ProjectDir() / TEXT("Data/bayou/rituel.json"))) && FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(S), Fiche) && Fiche.IsValid();
}

UStaticMeshComponent* UVCRituelSousSysteme::Piece(const TCHAR* Nom, USceneComponent* Parent, const FVector& Pos, bool bOmbre)
{
	UStaticMesh* M = Charge<UStaticMesh>(FString::Printf(TEXT("/Game/Bayou/Maillages/SM_%s"), Nom));
	if (!M) { UE_LOG(LogVCRite, Warning, TEXT("maillage absent : %s"), Nom); return nullptr; }
	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(Porteur, NAME_None, RF_Transient);
	C->SetMobility(EComponentMobility::Movable);
	C->SetStaticMesh(M);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetCastShadow(bOmbre);
	C->SetupAttachment(Parent ? Parent : Porteur->GetRootComponent());
	C->SetRelativeLocation(Pos);
	C->RegisterComponent();
	return C;
}

UInstancedStaticMeshComponent* UVCRituelSousSysteme::Copies(const TCHAR* Nom, bool bOmbre, bool bRayons)
{
	UStaticMesh* M = Charge<UStaticMesh>(FString::Printf(TEXT("/Game/Bayou/Maillages/SM_%s"), Nom));
	if (!M) { UE_LOG(LogVCRite, Warning, TEXT("maillage absent : %s"), Nom); return nullptr; }
	UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(Porteur, NAME_None, RF_Transient);
	C->SetMobility(EComponentMobility::Movable);
	C->SetStaticMesh(M);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetCastShadow(bOmbre);
	C->bVisibleInRayTracing = bRayons;
	C->SetupAttachment(Porteur->GetRootComponent());
	C->RegisterComponent();
	return C;
}

UPointLightComponent* UVCRituelSousSysteme::Lampe(const FVector& P, float Rayon, float Kelvin, float Vol, bool bOmbre)
{
	UPointLightComponent* C = NewObject<UPointLightComponent>(Porteur, NAME_None, RF_Transient);
	C->SetMobility(EComponentMobility::Movable);
	C->SetupAttachment(Porteur->GetRootComponent());
	C->SetRelativeLocation(Ue(P));
	C->IntensityUnits = ELightUnits::Candelas;
	C->Intensity = 0.f;
	C->bUseTemperature = true; C->Temperature = Kelvin;
	C->AttenuationRadius = Rayon;
	C->SourceRadius = 6.f;
	C->VolumetricScatteringIntensity = Vol;
	C->CastShadows = bOmbre;
	C->bAllowMegaLights = true;
	C->MaxDrawDistance = 22000.f; C->MaxDistanceFadeRange = 4000.f;
	C->RegisterComponent();
	Lampes.Add(C);
	return C;
}

void UVCRituelSousSysteme::OnWorldBeginPlay(UWorld& W)
{
	Super::OnWorldBeginPlay(W);
	if (!VCBayouRepere::Zone.bMonde) Installer(W);          // ailleurs : au Tick
}

void UVCRituelSousSysteme::Installer(UWorld& W)
{
	bInstalle = true;
	if (!Lire()) { UE_LOG(LogVCRite, Warning, TEXT("Data/bayou/rituel.json illisible : pas de rite")); return; }
	const double D0 = FPlatformTime::Seconds();
	Poser(W);
	Personnes();
	UE_LOG(LogVCRite, Display, TEXT("rite posé en %.2f s : %d personnes, %d lampes"), FPlatformTime::Seconds() - D0, Gens.Num(), Lampes.Num());
}

void UVCRituelSousSysteme::Poser(UWorld& W)
{
	FActorSpawnParameters SP; SP.ObjectFlags |= RF_Transient;
	Porteur = W.SpawnActor<AActor>(SP);
	USceneComponent* Racine = NewObject<USceneComponent>(Porteur, TEXT("Racine"), RF_Transient);
	Porteur->SetRootComponent(Racine);
	Racine->RegisterComponent();
	const float Sol = Fiche->GetNumberField(TEXT("sol"));
	const TArray<TSharedPtr<FJsonValue>>& Cj = Fiche->GetArrayField(TEXT("centre"));
	Centre = FVector(Cj[0]->AsNumber(), Cj[1]->AsNumber(), Sol);
	Foyer = V3(Fiche->GetArrayField(TEXT("feu")));
	const FVector Poteau = V3(Fiche->GetArrayField(TEXT("poteau"))), Autel = V3(Fiche->GetArrayField(TEXT("autel"))), Dessin = V3(Fiche->GetArrayField(TEXT("veve")));
	Mpc = Charge<UMaterialParameterCollection>(TEXT("/Game/Bayou/Materiaux/MPC_Rite"));

	for (const TCHAR* N : { TEXT("rite_sol"), TEXT("rite_feu"), TEXT("rite_poteau"), TEXT("rite_autel"), TEXT("rite_tambours"), TEXT("rite_bancs"), TEXT("rite_guirlandes"), TEXT("rite_racines"), TEXT("rite_ponton") })
		Piece(N, nullptr, FVector::ZeroVector, FCString::Strcmp(N, TEXT("rite_sol")) != 0);
	Veve = Piece(TEXT("rite_veve"), nullptr, FVector::ZeroVector, false);
	VeveJour = Piece(TEXT("rite_veve_jour"), nullptr, FVector::ZeroVector, false);

	// ce qu'on ne traverse pas
	auto Bloc = [&](const FVector& P, const FVector& Demi, float Lacet)
	{
		UBoxComponent* B = NewObject<UBoxComponent>(Porteur, NAME_None, RF_Transient);
		B->SetMobility(EComponentMobility::Movable);
		B->SetupAttachment(Porteur->GetRootComponent());
		B->SetRelativeLocation(Ue(P)); B->SetRelativeRotation(FRotator(0, -Lacet, 0));
		B->SetBoxExtent(Demi);
		B->SetCollisionProfileName(TEXT("BlockAll"));
		B->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
		B->RegisterComponent();
	};
	Bloc(Foyer + FVector(0, 0, 0.6), FVector(95, 95, 60), 0.f);
	Bloc(Poteau + FVector(0, 0, 1.0), FVector(55, 55, 100), 45.f);
	Bloc(Autel + FVector(0, 0, 0.6), FVector(175, 80, 60), 0.f);
	for (const auto& V : Fiche->GetArrayField(TEXT("bancs")))
	{
		const auto& L = V->AsArray();
		Bloc(V3(L) + FVector(0, 0, 0.3), FVector(120, 22, 30), L[3]->AsNumber());
	}

	// bougies, radeaux, lanternes
	UInstancedStaticMeshComponent* Cire = Copies(TEXT("rite_bougie"), false, false);
	FlammesBougies = Copies(TEXT("rite_flamme"), false, true);
	for (const auto& V : Fiche->GetArrayField(TEXT("bougies")))
	{
		const auto& L = V->AsArray();
		const FTransform T(FQuat(FVector::UpVector, Tire(Cire ? Cire->GetInstanceCount() : 0) * TWO_PI), Ue(V3(L)), FVector(L[3]->AsNumber()));
		if (Cire) Cire->AddInstance(T, true);
		if (FlammesBougies) FlammesBougies->AddInstance(T, true);
	}
	if (UInstancedStaticMeshComponent* R = Copies(TEXT("rite_radeau"), false, true))
		for (const auto& V : Fiche->GetArrayField(TEXT("radeaux")))
		{
			const auto& L = V->AsArray();
			R->AddInstance(FTransform(FQuat(FVector::UpVector, -FMath::DegreesToRadians(L[3]->AsNumber())), Ue(V3(L))), true);
		}
	UInstancedStaticMeshComponent* Lant[3] = { Copies(TEXT("rite_lanterne0"), false, true), Copies(TEXT("rite_lanterne1"), false, true), Copies(TEXT("rite_lanterne2"), false, true) };
	int32 K = 0;
	for (const auto& V : Fiche->GetArrayField(TEXT("lanternes")))
	{
		const auto& L = V->AsArray();
		const int32 Teinte = FMath::Clamp(int32(L[3]->AsNumber()), 0, 2);
		if (Lant[Teinte]) Lant[Teinte]->AddInstance(FTransform(FQuat(FVector::UpVector, K * 0.7f), Ue(V3(L)), FVector(1.15)), true);
		if (K % 2 == 0 || K < 4)
		{
			UPointLightComponent* P = Lampe(V3(L), 900.f, 3000.f, 1.2f, false);
			P->bUseTemperature = false;
			P->SetLightColor(Teinte == 1 ? FLinearColor(1.f, .38f, .08f) : FLinearColor(1.f, .5f, .14f));
			Feux.Add({ 2, 2.2f, K * 1.7f });
		}
		++K;
	}

	// lumières : le feu d'abord (deux sources qui vacillent : les ombres bougent), puis l'autel, le poteau, le vévé et la rive
	Lampe(Foyer + FVector(0.1, -0.05, 1.25), 3200.f, 1900.f, 1.6f, true); Feux.Add({ 0, 150.f, 0.f });
	Lampe(Foyer + FVector(-0.25, 0.2, 0.75), 2000.f, 1700.f, 0.6f, true); Feux.Add({ 0, 45.f, 2.6f });
	Lampe(Autel + FVector(0, -0.95, 1.55), 800.f, 2100.f, 0.8f, true); Feux.Add({ 1, 3.5f, 1.f });
	Lampe(Poteau + FVector(0, -0.8, 0.6), 600.f, 2000.f, 0.8f, false); Feux.Add({ 1, 1.2f, 3.f });
	Lampe(Dessin + FVector(0, 0, 1.1), 700.f, 2300.f, 0.5f, false); Feux.Add({ 1, 1.2f, 5.f });
	const auto& Bougies = Fiche->GetArrayField(TEXT("bougies"));
	for (int32 i = 0; i < 9; ++i)
	{
		const float A = -0.75f * PI + i * TWO_PI / 9.f;
		Lampe(Centre + FVector(14.6 * FMath::Cos(A), 14.6 * FMath::Sin(A), -0.25), 750.f, 1850.f, 1.4f, false); Feux.Add({ 1, 1.8f, i * 2.3f });
	}

	// grandes flammes, fumée, étincelles
	Voiles = Copies(TEXT("rite_carte"), false, false);
	Fumee = Copies(TEXT("rite_carte"), false, false);
	Etincelles = Copies(TEXT("rite_etincelle"), false, false);
	if (Voiles)
	{
		Voiles->SetNumCustomDataFloats(2);
		for (int32 i = 0; i < 22; ++i)
		{
			const float A = Tire(i * 31 + 1) * TWO_PI, D = i < 3 ? 0.08f * i : 0.14f + 0.36f * Tire(i * 7 + 2);
			Langues.Add({ Foyer + FVector(D * FMath::Cos(A), D * FMath::Sin(A), 0.08 + 0.2 * Tire(i * 5)), i < 3 ? 1.45f - 0.2f * i : 0.36f + 0.55f * Tire(i * 11), i < 3 ? 3.0f - 0.4f * i : 0.8f + 1.3f * Tire(i * 13), Tire(i * 17) * 10.f });
			Voiles->AddInstance(FTransform(Ue(Langues[i].P)), true);
			Voiles->SetCustomDataValue(i, 0, Tire(i * 23));
			Voiles->SetCustomDataValue(i, 1, i < 3 ? 0.85f : 0.62f);
		}
	}
	if (Fumee)
	{
		Fumee->SetNumCustomDataFloats(2);
		if (UMaterialInterface* M = Charge<UMaterialInterface>(TEXT("/Game/Bayou/Materiaux/MI_r_fumee"))) Fumee->SetMaterial(0, M);
		for (int32 i = 0; i < 34; ++i)
		{
			FBraise& B = Bouffees.AddDefaulted_GetRef();
			B.Vie = 9.f + 4.f * Tire(i * 41); B.Age = B.Vie * i / 34.f; B.Phase = Tire(i * 43) * 20.f; B.Taille = 0.7f + 0.7f * Tire(i * 47);
			Fumee->AddInstance(FTransform(FQuat::Identity, Ue(Foyer + FVector(0, 0, 2)), FVector(0.001)), true);
		}
	}
	if (Etincelles)
		for (int32 i = 0; i < 230; ++i)
		{
			FBraise& B = Braises.AddDefaulted_GetRef();
			B.Vie = 1.2f + 3.6f * FMath::Square(Tire(i * 53)); B.Age = B.Vie * Tire(i * 59); B.Phase = Tire(i * 61) * 30.f; B.Taille = 0.5f + 1.1f * Tire(i * 67);
			B.P = Foyer + FVector(Tire(i * 3) - 0.5, Tire(i * 5) - 0.5, 0.5 + 2.5 * Tire(i * 9));
			Etincelles->AddInstance(FTransform(FQuat::Identity, Ue(B.P), FVector(0.001)), true);
		}

	// brume basse autour de l'îlot, et une nappe de fumée que le feu éclaire
	auto Nappe = [&](const FVector& P, const FVector& E, float Radial, float Haut, const FLinearColor& Alb)
	{
		ULocalFogVolumeComponent* C = NewObject<ULocalFogVolumeComponent>(Porteur, NAME_None, RF_Transient);
		C->SetMobility(EComponentMobility::Movable);
		C->SetupAttachment(Porteur->GetRootComponent());
		C->SetRelativeLocation(Ue(P));
		C->SetRelativeScale3D(E);
		C->RadialFogExtinction = Radial; C->HeightFogExtinction = Haut; C->HeightFogFalloff = 700.f; C->HeightFogOffset = -0.3f; C->FogPhaseG = 0.55f;
		C->FogAlbedo = Alb;
		C->RegisterComponent();
		Brumes.Add(C);
	};
	for (int32 i = 0; i < 9; ++i)
	{
		const float A = i * TWO_PI / 9.f + 0.35f;
		const double D = 22.0 + 5.0 * Tire(i * 71);
		if (FMath::Abs(FMath::FindDeltaAngleRadians(A, -HALF_PI)) < 0.5f) continue;
		Nappe(Centre + FVector(D * FMath::Cos(A), D * FMath::Sin(A), -0.1), FVector(1.7 + Tire(i * 73), 1.7 + Tire(i * 79), 0.34), 0.08f, 0.6f, FLinearColor(0.75f, 0.83f, 1.f));
	}

	auto Son = [&](const TCHAR* Nom, const FVector& P, float Plein, float Chute, float Sourd) -> UAudioComponent*
	{
		USoundBase* S = Charge<USoundBase>(FString::Printf(TEXT("/Game/Sons/%s"), Nom));
		if (!S) { UE_LOG(LogVCRite, Warning, TEXT("son absent : %s"), Nom); return nullptr; }
		UAudioComponent* C = NewObject<UAudioComponent>(Porteur, NAME_None, RF_Transient);
		C->SetupAttachment(Porteur->GetRootComponent());
		C->SetRelativeLocation(Ue(P));
		C->SetSound(S); C->bAutoActivate = false; C->bAllowSpatialization = true;
		C->bOverrideAttenuation = true;
		FSoundAttenuationSettings& R = C->AttenuationOverrides;
		R.bAttenuate = R.bSpatialize = true; R.AttenuationShapeExtents = FVector(Plein, 0, 0); R.FalloffDistance = Chute;
		R.DistanceAlgorithm = EAttenuationDistanceModel::NaturalSound; R.dBAttenuationAtMax = -38.f;
		R.bAttenuateWithLPF = true; R.LPFRadiusMin = Plein; R.LPFRadiusMax = Sourd; R.LPFFrequencyAtMin = 16000.f; R.LPFFrequencyAtMax = 700.f;
		C->SetVolumeMultiplier(0.001f);
		C->RegisterComponent();
		return C;
	};
	Tambours = Son(TEXT("rite_tambours"), Foyer + FVector(-7, 0, 1.0), 900.f, 30000.f, 16000.f);
	Crepite = Son(TEXT("rite_feu"), Foyer + FVector(0, 0, 0.8), 250.f, 3500.f, 3000.f);

	// étalonnage de l'îlot : la nuit bleue du bayou est désaturée ; ici le feu garde ses couleurs
	UBoxComponent* Zone = NewObject<UBoxComponent>(Porteur, NAME_None, RF_Transient);
	Zone->SetupAttachment(Porteur->GetRootComponent());
	Zone->SetRelativeLocation(Ue(Centre));
	Zone->SetBoxExtent(FVector(2800, 2800, 1500));
	Zone->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Zone->RegisterComponent();
	Etalon = NewObject<UPostProcessComponent>(Porteur, NAME_None, RF_Transient);
	Etalon->SetupAttachment(Zone);
	Etalon->bUnbound = false; Etalon->BlendRadius = 2600.f; Etalon->Priority = 0.75f; Etalon->BlendWeight = 0.f;
	FPostProcessSettings& S = Etalon->Settings;
	S.bOverride_ColorSaturation = true; S.ColorSaturation = FVector4(1, 1, 1, 1.04);
	S.bOverride_ColorContrast = true; S.ColorContrast = FVector4(1, 1, 1, 1.06);
	S.bOverride_BloomIntensity = true; S.BloomIntensity = 0.75f;
	S.bOverride_BloomThreshold = true; S.BloomThreshold = -1.f;
	S.bOverride_WhiteTemp = true; S.WhiteTemp = 5600.f;
	S.bOverride_VignetteIntensity = true; S.VignetteIntensity = 0.5f;
	Etalon->RegisterComponent();
}

void UVCRituelSousSysteme::Personnes()
{
	auto Faire = [&](const TSharedPtr<FJsonObject>& O, uint8 Role) -> FVCRiteur*
	{
		const FString Nom = O->GetStringField(TEXT("nom")), Sexe = O->GetStringField(TEXT("sexe"));
		const FString Perso = FString::Printf(TEXT("/Game/Passants/Personnages/%s/SKM_%s_v%d"), *Nom, *Nom, int32(O->GetNumberField(TEXT("variante"))));
		USkeletalMesh* M = Charge<USkeletalMesh>(Perso);
		auto Clip = [&](const FString& C) { return Charge<UAnimSequence>(FString::Printf(TEXT("/Game/Passants/Animations/%s/A_%s_%s"), *Sexe, *Sexe, *C)); };
		const FString NomClip = Role == 0 ? O->GetStringField(TEXT("clip")) : Role == 1 ? FString(TEXT("joue_tambour")) : FString(TEXT("danse_2"));
		UAnimSequence* A = Clip(NomClip), *Repos_ = Clip(TEXT("idle_neutral_01"));
		if (!M || !A || !Repos_) { UE_LOG(LogVCRite, Warning, TEXT("personne absente : %s %s"), *Perso, *NomClip); return nullptr; }
		const int32 Rang = Gens.Num();
		FVCRiteur& G = Gens.AddDefaulted_GetRef();
		G.Role = Role; G.Calme = Repos_;
		G.Retard = 0.05f + 1.1f * Tire(Rang * 101 + 5); G.Seuil = 0.12f + 0.8f * Tire(Rang * 103 + 1); G.TCalme = 6.f * Tire(Rang * 107);
		USkeletalMeshComponent* C = NewObject<USkeletalMeshComponent>(Porteur, NAME_None, RF_Transient);
		G.Mesh = C;
		C->SetMobility(EComponentMobility::Movable);
		C->SetSkeletalMeshAsset(M);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetupAttachment(Porteur->GetRootComponent());
		C->SetRelativeScale3D(FVector(O->GetNumberField(TEXT("echelle"))));
		VCMagie::SansLunettes(C);
		C->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
		C->RegisterComponent();
		C->SetAnimationMode(EAnimationMode::AnimationSingleNode);
		C->PlayAnimation(A, true);
		C->SetPlayRate(Role == 2 ? 0.55f : 1.f);
		// la tenue : blanc et écru (M_Passant reteint d'après les données primitives 0 à 5), le teint en 6 à 8
		const auto& Teint = O->GetArrayField(TEXT("teint"));
		const float Ton = 0.88f + 0.12f * Tire(Rang * 109);
		const float Blanc[6] = { 0.80f * Ton, 0.76f * Ton, 0.66f * Ton, 0.74f * Ton, 0.70f * Ton, 0.62f * Ton };
		for (int32 i = 0; i < 6; ++i) C->SetCustomPrimitiveDataFloat(i, Blanc[i]);
		for (int32 i = 0; i < 3; ++i) C->SetCustomPrimitiveDataFloat(6 + i, Teint[i]->AsNumber());
		C->SetCustomPrimitiveDataFloat(9, 1.f);          // pas de veste ou de haut brun : tout le tissu est blanc
		G.Cou = Os(C, TEXT("Bip01-Neck")); G.Tete = Os(C, TEXT("Bip01-Head"));
		const FReferenceSkeleton& R = M->GetRefSkeleton();
		for (int32 i = 0; i < R.GetNum(); ++i) G.OsCalme.Add(Repos_->GetSkeleton() ? Repos_->GetSkeleton()->GetReferenceSkeleton().FindBoneIndex(R.GetBoneName(i)) : INDEX_NONE);
		// habits portés, modelés debout au repos : fixés à l'os, ils le suivent
		auto Porte = [&](const FString& Piece_, int32 Os_, const FVector& Ou)
		{
			if (Os_ == INDEX_NONE) return;
			UStaticMeshComponent* S = Piece(*Piece_, C, FVector::ZeroVector);
			if (!S) return;
			S->AttachToComponent(C, FAttachmentTransformRules::KeepRelativeTransform, C->GetBoneName(Os_));
			S->SetRelativeTransform(FTransform(Ou).GetRelativeTransform(Repos(C, Os_)));
			G.Habits.Add(S);
		};
		const bool bFemme = Sexe == TEXT("F");
		const int32 Bassin = Os(C, TEXT("Bip01-Pelvis"));
		if (bFemme) Porte(FString::Printf(TEXT("rite_jupe%d"), Role == 2 ? 3 : Rang % 3), Bassin, FVector::ZeroVector);
		else Porte(FString::Printf(TEXT("rite_ceinture%d"), Rang % 3), Bassin, FVector::ZeroVector);
		const bool bFoulard = Role == 2 || (bFemme && Nom != TEXT("Female_Adult_09") && Nom != TEXT("Female_Adult_11") && Nom != TEXT("Female_Adult_15")) || (!bFemme && Rang % 3 == 0);
		if (bFoulard && G.Tete != INDEX_NONE)
			Porte(FString::Printf(TEXT("rite_foulard%d"), Role == 2 ? 3 : Rang % 5 == 2 ? 2 : Rang % 2), G.Tete, Repos(C, G.Tete).GetLocation() + FVector(0, 1.0, 9.5));
		C->RegisterOnBoneTransformsFinalizedDelegate(FOnBoneTransformsFinalizedMultiCast::FDelegate::CreateUObject(this, &UVCRituelSousSysteme::Finir, Rang));
		return &G;
	};
	int32 K = 0;
	for (const auto& V : Fiche->GetArrayField(TEXT("danseurs")))
		if (FVCRiteur* G = Faire(V->AsObject(), 0))
		{
			const auto O = V->AsObject();
			G->Angle = FMath::DegreesToRadians(O->GetNumberField(TEXT("angle"))); G->Rayon = O->GetNumberField(TEXT("rayon"));
			G->Mesh->SetPosition(FMath::Fmod(O->GetNumberField(TEXT("temps")) * TEMPS + 0.05f * Tire(++K * 113), 11.6f), false);
		}
	for (const auto& V : Fiche->GetArrayField(TEXT("tambourinaires")))
		if (FVCRiteur* G = Faire(V->AsObject(), 1))
		{
			const auto O = V->AsObject();
			G->Place = V3(O->GetArrayField(TEXT("p"))); G->Lacet = FMath::DegreesToRadians(O->GetNumberField(TEXT("cap")));
			// baguettes : modelées dans le repère du joueur à l'instant 0, puis fixées aux mains
			USkeletalMeshComponent* C = G->Mesh;
			C->SetPosition(0.f, false); C->TickAnimation(0.f, false); C->RefreshBoneTransforms();
			for (const TCHAR* Main : { TEXT("baguette_d"), TEXT("baguette_g") })
			{
				const int32 I = Os(C, FCString::Strcmp(Main, TEXT("baguette_d")) == 0 ? TEXT("Bip01-R-Hand") : TEXT("Bip01-L-Hand"));
				UStaticMesh* M = Charge<UStaticMesh>(FString::Printf(TEXT("/Game/Passants/Accessoires/SM_%s"), Main));
				if (I == INDEX_NONE || !M) continue;
				UStaticMeshComponent* S = NewObject<UStaticMeshComponent>(Porteur, NAME_None, RF_Transient);
				S->SetMobility(EComponentMobility::Movable);
				S->SetStaticMesh(M); S->SetCollisionEnabled(ECollisionEnabled::NoCollision); S->SetCastShadow(false);
				S->SetupAttachment(C, C->GetBoneName(I));
				S->SetRelativeTransform(FTransform::Identity.GetRelativeTransform(C->GetSocketTransform(C->GetBoneName(I), RTS_Component)));
				S->RegisterComponent();
				G->Habits.Add(S);
			}
			C->SetPosition(FMath::Fmod(O->GetNumberField(TEXT("temps")) * TEMPS, 11.6f), false);
		}
	const auto M = Fiche->GetObjectField(TEXT("mambo"));
	if (FVCRiteur* G = Faire(M, 2))
	{
		G->Place = V3(M->GetArrayField(TEXT("p"))); G->Lacet = FMath::DegreesToRadians(M->GetNumberField(TEXT("cap")));
		Asson = Piece(TEXT("rite_asson"), nullptr, Ue(G->Place), false);
	}
}

// ------------------------------------------------------------------ pose finale : mélange vers le clip calme, puis cou et tête tournés
void UVCRituelSousSysteme::Finir(int32 Rang)
{
	if (!Gens.IsValidIndex(Rang)) return;
	FVCRiteur& G = Gens[Rang];
	USkeletalMeshComponent* M = G.Mesh;
	if (!M || !M->GetSkeletalMeshAsset() || (G.Calmer < 1e-3f && FMath::Abs(G.Tourne) < 0.3f && FMath::Abs(G.Leve) < 0.3f)) return;
	TArray<FTransform>& CS = const_cast<TArray<FTransform>&>(M->GetComponentSpaceTransforms());
	const FReferenceSkeleton& Ref = M->GetSkeletalMeshAsset()->GetRefSkeleton();
	const int32 N = FMath::Min(CS.Num(), G.OsCalme.Num());
	if (N < 3) return;
	TArray<FTransform, TInlineAllocator<128>> Loc;
	Loc.SetNum(N);
	for (int32 i = 1; i < N; ++i) Loc[i] = CS[i].GetRelativeTransform(CS[Ref.GetParentIndex(i)]);
	if (G.Calmer > 1e-3f && G.Calme)
	{
		const FAnimExtractContext Ctx(double(FMath::Fmod(Horloge + G.TCalme, G.Calme->GetPlayLength())), false);
		const float W = G.Calmer * G.Calmer * (3.f - 2.f * G.Calmer);
		const int32 Bassin = Os(M, TEXT("Bip01-Pelvis"));
		for (int32 i = 1; i < N; ++i)
		{
			if (G.OsCalme[i] == INDEX_NONE) continue;
			FTransform A;
			G.Calme->GetBoneTransform(A, FSkeletonPoseBoneIndex(G.OsCalme[i]), Ctx, false);
			Loc[i].SetRotation(FQuat::Slerp(Loc[i].GetRotation(), A.GetRotation(), W).GetNormalized());
			if (i == Bassin) Loc[i].SetTranslation(FMath::Lerp(Loc[i].GetTranslation(), A.GetTranslation(), double(W)));
		}
	}
	for (int32 i = 1; i < N; ++i)
	{
		CS[i] = Loc[i] * CS[Ref.GetParentIndex(i)];
		if (i == G.Cou || i == G.Tete)
		{
			// le personnage regarde +y dans son repère : lacet autour de z, tangage autour de x, partagés entre le cou et la tête
			const float P = i == G.Cou ? 0.4f : 0.6f;
			const FQuat Q = FQuat(FVector::UpVector, FMath::DegreesToRadians(G.Tourne * P)) * FQuat(FVector::ForwardVector, FMath::DegreesToRadians(G.Leve * P));
			CS[i].SetRotation((Q * CS[i].GetRotation()).GetNormalized());
		}
	}
}

// ------------------------------------------------------------------ boucle
void UVCRituelSousSysteme::Tick(float Dt)
{
	Super::Tick(Dt);
	if (!bInstalle)
	{
		const UVCBayouSousSysteme* Lui = GetWorld()->GetSubsystem<UVCBayouSousSysteme>();
		if (!Lui || !Lui->Pret() || !GetWorld()->HasBegunPlay()) return;
		Installer(*GetWorld());
	}
	UWorld* W = GetWorld();
	if (!Porteur || !W->HasBegunPlay()) return;
	const bool bCoupe = CVarRite.GetValueOnGameThread() == 0;
	if (bCoupe != bCache)
	{
		bCache = bCoupe;
		for (UActorComponent* C : Porteur->GetComponents()) if (USceneComponent* S = Cast<USceneComponent>(C)) S->SetVisibility(!bCoupe);
		if (bCoupe) Nuit = -1.f;
	}
	if (bCoupe) return;
	Dt = FMath::Min(Dt, 0.1f);
	Horloge += Dt;
	APlayerController* PC = W->GetFirstPlayerController();
	const UVCBayouSousSysteme* Bayou = W->GetSubsystem<UVCBayouSousSysteme>();
	if (!PC || !PC->PlayerCameraManager || !Bayou) return;
	const float H = Bayou->LireHeure();
	const FVector Cam = PC->PlayerCameraManager->GetCameraLocation();
	const APawn* Elle = PC->GetPawn();
	const FVector PE = Elle ? Elle->GetActorLocation() : FVector(1e8);
	const double Dist = FVector::Dist2D(PE, Ue(Centre)) / 100.0;

	// la nuit du rite : 19 h 30 à 5 h, avec une entrée et une sortie progressives
	const float Cible = H >= 12.f ? Lisse(19.0f, 19.7f, H) : 1.f - Lisse(4.7f, 5.2f, H);
	Nuit = Nuit < 0.f ? Cible : FMath::FInterpConstantTo(Nuit, Cible, Dt, 0.6f);
	Allume = Nuit;

	// elle approche : tout s'arrête ; elle s'éloigne, ou reste immobile assez longtemps : le rite reprend
	const float Vite = Elle ? float(Elle->GetVelocity().Size()) : 0.f;
	Immobile = Vite < 20.f ? Immobile + Dt : 0.f;
	Loin = Dist > 19.0 ? Loin + Dt : 0.f;
	if (!bAlerte)
	{
		if (bAccepte && Dist > 19.0) bAccepte = false;
		if (Nuit > 0.5f && Dist < (bAccepte ? 6.0 : 13.5) && FMath::Abs(VCBayouRepere::Plan(PE).Z - Centre.Z) < 6.0) { bAlerte = true; Alerte = 0.f; Immobile = 0.f; bAccepte = false; UE_LOG(LogVCRite, Display, TEXT("elle approche (%.1f m) : les tambours se taisent"), Dist); }
	}
	else
	{
		Alerte += Dt;
		if (Loin > 4.f || Nuit < 0.3f) { bAlerte = false; UE_LOG(LogVCRite, Display, TEXT("elle est partie : le rite reprend")); }
		else if (Immobile > 18.f && Alerte > 18.f && Dist > 6.0) { bAlerte = false; bAccepte = true; UE_LOG(LogVCRite, Display, TEXT("elle reste immobile : le rite reprend")); }
	}
	Tambour = FMath::FInterpConstantTo(Tambour, bAlerte ? 0.f : Nuit, Dt, bAlerte ? 2.8f : 0.25f);
	const float Pres = Nuit * (1.f - Lisse(22.f, 75.f, float(Dist)));
	Calme = FMath::FInterpTo(Calme, 1.f - (bAlerte ? 0.95f : 0.8f) * Pres, Dt, 1.5f);
	auto Jouer = [&](UAudioComponent* C, float V)
	{
		if (!C) return;
		if (V > 0.004f && !C->IsPlaying()) C->Play();
		else if (V <= 0.004f && C->IsPlaying()) C->Stop();
		if (C->IsPlaying()) C->SetVolumeMultiplier(FMath::Max(0.001f, V));
	};
	Jouer(Tambours, Tambour * 1.0f);
	Jouer(Crepite, Allume * 0.7f);

	if (Mpc)
		if (UMaterialParameterCollectionInstance* I = W->GetParameterCollectionInstance(Mpc))
		{
			I->SetScalarParameterValue(TEXT("Feu"), Lisse(0.f, 0.55f, Allume));
			I->SetScalarParameterValue(TEXT("Bougies"), Lisse(0.1f, 0.8f, Allume));
			I->SetScalarParameterValue(TEXT("Lanternes"), Lisse(0.f, 0.7f, Allume));
		}
	for (int32 i = 0; i < Lampes.Num(); ++i)
	{
		const FFeu& F = Feux[i];
		const float T = Horloge + F.Phase;
		float V = Lisse(F.Genre == 1 ? 0.1f : 0.f, 0.75f, Allume);
		if (F.Genre == 0)
		{
			V *= 0.80f + 0.13f * FMath::PerlinNoise1D(T * 5.1f) + 0.16f * FMath::PerlinNoise1D(T * 13.f + 7.f) + 0.07f * FMath::Sin(T * 23.f);
			Lampes[i]->SetRelativeLocation(Ue(Foyer + FVector((i % 2 ? -0.25 : 0.1) + 0.10 * FMath::PerlinNoise1D(T * 3.3f), (i % 2 ? 0.2 : -0.05) + 0.10 * FMath::PerlinNoise1D(T * 2.9f + 31.f),
				(i % 2 ? 0.75 : 1.25) + 0.12 * FMath::PerlinNoise1D(T * 4.2f + 11.f))));
		}
		else V *= 0.90f + 0.07f * FMath::Sin(T * 7.f) * FMath::Sin(T * 3.1f) + 0.05f * FMath::PerlinNoise1D(T * 6.f);
		Lampes[i]->SetIntensity(F.Cd * V);
		Lampes[i]->SetVisibility(V > 0.002f);
	}
	if (Veve) Veve->SetVisibility(Cible > 0.02f);
	if (VeveJour) VeveJour->SetVisibility(Cible <= 0.02f);
	if (FlammesBougies) FlammesBougies->SetVisibility(Allume > 0.08f);
	for (ULocalFogVolumeComponent* C : Brumes) C->SetVisibility(Nuit > 0.05f);
	if (Etalon) Etalon->BlendWeight = Nuit;

	Animer(Dt);
	Flammes(Dt, Cam);
}

void UVCRituelSousSysteme::Animer(float Dt)
{
	const APlayerController* PC = GetWorld()->GetFirstPlayerController();
	const APawn* Elle = PC ? PC->GetPawn() : nullptr;
	const FVector PE = Elle ? Elle->GetActorLocation() : FVector::ZeroVector;
	for (FVCRiteur& G : Gens)
	{
		const bool bLa = Allume > G.Seuil;
		if (bLa != G.bVisible || !bLa)
		{
			G.bVisible = bLa;
			G.Mesh->SetVisibility(bLa, true);
			for (UStaticMeshComponent* S : G.Habits) S->SetVisibility(bLa);
			G.Mesh->SetComponentTickEnabled(bLa);
			if (!bLa) continue;
		}
		const float Vise = bAlerte && Alerte > G.Retard * 0.45f ? 1.f : 0.f;
		G.Calmer = FMath::FInterpConstantTo(G.Calmer, Vise, Dt, Vise > G.Calmer ? 1.4f : 0.5f);
		G.Tourner = FMath::FInterpConstantTo(G.Tourner, bAlerte && Alerte > G.Retard ? 1.f : 0.f, Dt, bAlerte ? 1.0f : 0.45f);
		double LacetPlan = G.Lacet;
		FVector P = G.Place;
		if (G.Role == 0)
		{
			G.Angle = FMath::Fmod(G.Angle + Dt * 0.062f * (1.f - G.Calmer), TWO_PI);
			P = Foyer + FVector(G.Rayon * FMath::Cos(G.Angle), G.Rayon * FMath::Sin(G.Angle), 0.0);
			LacetPlan = G.Angle + FMath::DegreesToRadians(128.f + 22.f * FMath::Sin(Horloge * 0.31f + G.Retard * 7.f));      // vers le feu, en avançant
		}
		const FVector U = Ue(P);
		float Lacet = -FMath::RadiansToDegrees(float(LacetPlan));
		const float VersElle = FMath::RadiansToDegrees(float(FMath::Atan2(PE.Y - U.Y, PE.X - U.X)));
		const float S = G.Tourner * G.Tourner * (3.f - 2.f * G.Tourner);
		Lacet += FMath::FindDeltaAngleDegrees(Lacet, VersElle) * S * (G.Role == 1 ? 0.25f : 0.55f);
		G.Mesh->SetRelativeLocationAndRotation(U, FRotator(0, Lacet - 90.f, 0));
		const float Reste = FMath::FindDeltaAngleDegrees(Lacet, VersElle);
		G.Tourne = FMath::Clamp(Reste, -75.f, 75.f) * S;
		G.Leve = -4.f * S;
	}
	if (Asson && Gens.Num() && Gens.Last().Role == 2)
	{
		const FVCRiteur& G = Gens.Last();
		Asson->SetVisibility(G.bVisible);
		const int32 I = Os(G.Mesh, TEXT("Bip01-R-Hand"));
		if (I != INDEX_NONE)
		{
			const float Sec = (1.f - G.Calmer) * FMath::Sin(Horloge * TWO_PI / TEMPS);
			Asson->SetWorldLocationAndRotation(G.Mesh->GetBoneTransform(I).GetLocation() + FVector(0, 0, -2), FRotator(14.f * Sec, G.Mesh->GetComponentRotation().Yaw, 9.f * Sec));
		}
	}
}

void UVCRituelSousSysteme::Flammes(float Dt, const FVector& Cam)
{
	const bool bVu = Allume > 0.01f && FVector::Dist2D(Cam, Ue(Centre)) < 26000.0;
	for (UInstancedStaticMeshComponent* C : { Voiles.Get(), Fumee.Get(), Etincelles.Get() }) if (C) C->SetVisibility(bVu);
	if (!bVu) return;
	auto Face = [&](const FVector& U) { return FQuat(FVector::UpVector, FMath::Atan2(Cam.Y - U.Y, Cam.X - U.X) - HALF_PI); };
	TArray<FTransform> T;
	if (Voiles)
	{
		T.Reset();
		for (const FVoile& V : Langues)
		{
			const float A = Horloge + V.Phase;
			const float H = V.H * Lisse(0.f, 0.8f, Allume) * (0.84f + 0.3f * FMath::PerlinNoise1D(A * 3.7f) + 0.1f * FMath::Sin(A * 11.f));
			const FVector U = Ue(V.P);
			T.Add(FTransform(Face(U), U, FVector(V.L * (0.9f + 0.18f * FMath::PerlinNoise1D(A * 2.3f + 5.f)), 1.0, FMath::Max(0.01f, H))));
		}
		Voiles->BatchUpdateInstancesTransforms(0, T, true, true, true);
	}
	const FVector Vent(0.22, 0.10, 0.0);
	if (Etincelles)
	{
		T.Reset();
		for (int32 i = 0; i < Braises.Num(); ++i)
		{
			FBraise& B = Braises[i];
			B.Age += Dt;
			if (B.Age > B.Vie)
			{
				B.Age = FMath::Fmod(B.Age, B.Vie);
				const float A = FMath::FRand() * TWO_PI, D = 0.4f * FMath::FRand();
				B.P = Foyer + FVector(D * FMath::Cos(A), D * FMath::Sin(A), 0.3 + 0.6 * FMath::FRand());
				B.V = FVector(FMath::FRandRange(-0.25f, 0.25f), FMath::FRandRange(-0.25f, 0.25f), FMath::FRandRange(0.8f, 2.4f));
			}
			const float A = Horloge * 2.1f + B.Phase;
			const FVector Tourb = FVector(FMath::Sin(A) + FMath::Sin(A * 2.7f), FMath::Cos(A * 1.3f) + FMath::Sin(A * 3.1f), 0.4 * FMath::Sin(A * 1.9f)) * 0.42;
			const FVector Vit = B.V + Tourb + Vent * FMath::Min(B.Age, 3.f);
			B.P += Vit * Dt;
			B.V.Z = FMath::Max(0.25, B.V.Z - 0.28 * Dt);
			const float K = B.Age / B.Vie;
			const float E = B.Taille * Allume * Lisse(0.f, 0.06f, K) * (1.f - Lisse(0.55f, 1.f, K));
			const FVector DirU = FVector(Vit.X, -Vit.Y, Vit.Z).GetSafeNormal();
			T.Add(FTransform(FQuat::FindBetweenNormals(FVector::UpVector, DirU), Ue(B.P), FVector(FMath::Max(0.001f, E))));
		}
		Etincelles->BatchUpdateInstancesTransforms(0, T, true, true, true);
	}
	if (Fumee)
	{
		T.Reset();
		for (int32 i = 0; i < Bouffees.Num(); ++i)
		{
			FBraise& B = Bouffees[i];
			B.Age = FMath::Fmod(B.Age + Dt, B.Vie);
			const float K = B.Age / B.Vie;
			const float Haut = 1.5f + 8.5f * FMath::Pow(K, 0.8f);
			const float Larg = (0.55f + 2.9f * K) * B.Taille;
			const FVector P = Foyer + Vent * (Haut * Haut * 0.11) + FVector(0.5 * K * FMath::Sin(Horloge * 0.5f + B.Phase), 0.5 * K * FMath::Cos(Horloge * 0.37f + B.Phase), Haut - Larg * 0.5);
			const FVector U = Ue(P);
			T.Add(FTransform(Face(U), U, FVector(Larg, 1.0, Larg)));
			Fumee->SetCustomDataValue(i, 0, 0.11f * Lisse(0.f, 0.12f, K) * (1.f - Lisse(0.45f, 1.f, K)) * Allume);
			Fumee->SetCustomDataValue(i, 1, 1.f - Lisse(0.f, 0.3f, K));
		}
		Fumee->BatchUpdateInstancesTransforms(0, T, true, true, true);
	}
}
