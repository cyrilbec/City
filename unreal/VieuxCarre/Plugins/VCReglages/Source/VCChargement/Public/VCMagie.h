// Outils communs des scènes animées (VCScenesBayou.cpp, VCScenesGarden.cpp) : pièces posées à la volée, habitants qui jouent ou dansent, lampes et sons.
// En-tête seul : rien à lier. Repère Unreal (cm). Les maillages des personnages regardent +Y : lacet Unreal = lacet voulu - 90.
#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimSequence.h"
#include "Components/AudioComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundWave.h"

namespace VCMagie
{
	template <class T> T* Charge(const FString& Chemin) { return LoadObject<T>(nullptr, *FString::Printf(TEXT("%s.%s"), *Chemin, *FPaths::GetBaseFilename(Chemin)), nullptr, LOAD_NoWarn | LOAD_Quiet); }

	/** Les lunettes de soleil cuites dans certaines variantes (verres « carglass ») : ôtées pour les scènes de nuit et de cérémonie. */
	inline void SansLunettes(USkeletalMeshComponent* C)
	{
		USkeletalMesh* M = C ? C->GetSkeletalMeshAsset() : nullptr;
		if (!M) return;
		const TArray<FSkeletalMaterial>& S = M->GetMaterials();
		int32 Verre = INDEX_NONE;
		for (int32 i = 0; i < S.Num(); ++i) if (S[i].MaterialSlotName.ToString().Contains(TEXT("carglass"))) Verre = i;
		if (Verre == INDEX_NONE) return;
		for (int32 i = 0; i < S.Num(); ++i)
		{
			const FString N = S[i].MaterialSlotName.ToString();
			if (N.Contains(TEXT("carglass")) || N.Contains(TEXT("acc_rubber")))
				for (int32 L = 0; L < M->GetLODNum(); ++L) C->ShowMaterialSection(i, i, false, L);
		}
	}

	inline UStaticMeshComponent* Piece(AActor* A, const FString& Chemin, const FVector& Pos, const FRotator& R = FRotator::ZeroRotator, const FVector& Ech = FVector(1), USceneComponent* Parent = nullptr)
	{
		UStaticMesh* M = Charge<UStaticMesh>(Chemin);
		if (!M) { UE_LOG(LogTemp, Warning, TEXT("scène : maillage absent %s"), *Chemin); return nullptr; }
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(A, NAME_None, RF_Transient);
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(M);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetGenerateOverlapEvents(false);
		C->SetCanEverAffectNavigation(false);
		C->SetupAttachment(Parent ? Parent : A->GetRootComponent());
		C->SetRelativeTransform(FTransform(R, Pos, Ech));
		C->RegisterComponent();
		return C;
	}

	inline UInstancedStaticMeshComponent* Copies(AActor* A, const FString& Chemin, bool bOmbre)
	{
		UStaticMesh* M = Charge<UStaticMesh>(Chemin);
		if (!M) { UE_LOG(LogTemp, Warning, TEXT("scène : maillage absent %s"), *Chemin); return nullptr; }
		UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(A, NAME_None, RF_Transient);
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(M);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetGenerateOverlapEvents(false);
		C->SetCanEverAffectNavigation(false);
		C->CastShadow = C->bCastDynamicShadow = bOmbre;
		C->SetupAttachment(A->GetRootComponent());
		C->RegisterComponent();
		return C;
	}

	/** Copies qui bougent : mouvement écrit dans les vecteurs de vitesse (sans lui, l'antialiasing temporel laisse des traînées). */
	inline void Deplacer(UInstancedStaticMeshComponent* C, const TArray<FTransform>& T, TArray<FTransform>& Avant)
	{
		if (!C) return;
		if (C->GetInstanceCount() != T.Num()) { C->ClearInstances(); C->AddInstances(T, false, true); C->SetHasPerInstancePrevTransforms(true); Avant = T; return; }
		C->BatchUpdateInstancesTransforms(0, T, Avant.Num() == T.Num() ? Avant : T, true, true, false);
		Avant = T;
	}

	inline UAnimSequence* Clip(const FString& Perso, const FString& Nom)
	{
		const TCHAR* S = Perso.StartsWith(TEXT("Female")) ? TEXT("F") : TEXT("M");
		return Charge<UAnimSequence>(FString::Printf(TEXT("/Game/Passants/Animations/%s/A_%s_%s"), S, S, *Nom));
	}

	inline FName Os(const USkeletalMeshComponent* C, const TCHAR* Nom)          // noms avec « - », espace ou « _ » selon l'import
	{
		for (const TCHAR* Sep : { TEXT("-"), TEXT(" "), TEXT("_") })
		{
			const FName N(*FString(Nom).Replace(TEXT("-"), Sep));
			if (C->GetBoneIndex(N) != INDEX_NONE) return N;
		}
		return NAME_None;
	}

	/** Habitant : variante, clip en boucle à partir de `Temps` secondes, couleurs (haut, bas) facultatives. */
	inline USkeletalMeshComponent* Gens(AActor* A, const FString& Perso, int32 Variante, const FString& NomClip, const FVector& Pos, float Lacet, float Temps,
		const FLinearColor* Haut = nullptr, const FLinearColor* Bas = nullptr, USceneComponent* Parent = nullptr)
	{
		USkeletalMesh* M = Charge<USkeletalMesh>(FString::Printf(TEXT("/Game/Passants/Personnages/%s/SKM_%s_v%d"), *Perso, *Perso, Variante));
		if (!M) M = Charge<USkeletalMesh>(FString::Printf(TEXT("/Game/Passants/Personnages/%s/SKM_%s_v0"), *Perso, *Perso));
		UAnimSequence* An = Clip(Perso, NomClip);
		if (!M || !An) { UE_LOG(LogTemp, Warning, TEXT("scène : personne absente %s %s"), *Perso, *NomClip); return nullptr; }
		USkeletalMeshComponent* C = NewObject<USkeletalMeshComponent>(A, NAME_None, RF_Transient);
		C->SetMobility(EComponentMobility::Movable);
		C->SetSkeletalMeshAsset(M);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetGenerateOverlapEvents(false);
		C->SetCanEverAffectNavigation(false);
		C->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
		C->bEnableUpdateRateOptimizations = true;
		C->LDMaxDrawDistance = 9000.f;
		C->SetupAttachment(Parent ? Parent : A->GetRootComponent());
		C->SetRelativeLocationAndRotation(Pos, FRotator(0, Lacet - 90.f, 0));
		C->RegisterComponent();
		C->SetAnimationMode(EAnimationMode::AnimationSingleNode);
		C->PlayAnimation(An, true);
		C->SetPosition(FMath::Fmod(Temps, An->GetPlayLength()), false);
		for (int32 i = 0; i < 9; ++i) C->SetCustomPrimitiveDataFloat(i, 1.f);
		if (Haut) { C->SetCustomPrimitiveDataFloat(0, Haut->R); C->SetCustomPrimitiveDataFloat(1, Haut->G); C->SetCustomPrimitiveDataFloat(2, Haut->B); }
		if (Bas) { C->SetCustomPrimitiveDataFloat(3, Bas->R); C->SetCustomPrimitiveDataFloat(4, Bas->G); C->SetCustomPrimitiveDataFloat(5, Bas->B); }
		SansLunettes(C);
		return C;
	}

	/** Accessoire de musicien (modelé dans le repère de l'os : sans décalage). */
	inline void Objet(AActor* A, USkeletalMeshComponent* C, const TCHAR* Nom, const TCHAR* OsNom)
	{
		if (!C) return;
		const FName O = Os(C, OsNom);
		UStaticMesh* M = Charge<UStaticMesh>(FString::Printf(TEXT("/Game/Passants/Accessoires/SM_%s"), Nom));
		if (!M || O.IsNone()) { UE_LOG(LogTemp, Warning, TEXT("scène : accessoire absent %s"), Nom); return; }
		UStaticMeshComponent* T = NewObject<UStaticMeshComponent>(A, NAME_None, RF_Transient);
		T->SetMobility(EComponentMobility::Movable);
		T->SetStaticMesh(M);
		T->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		T->LDMaxDrawDistance = 7000.f;
		T->SetupAttachment(C, O);
		T->RegisterComponent();
	}

	inline void Instrument(AActor* A, USkeletalMeshComponent* C, const FString& Clip_)
	{
		if (Clip_ == TEXT("joue_trompette")) Objet(A, C, TEXT("trompette"), TEXT("Bip01-Spine2"));
		else if (Clip_ == TEXT("joue_trombone")) { Objet(A, C, TEXT("trombone"), TEXT("Bip01-Spine2")); Objet(A, C, TEXT("trombone_coulisse"), TEXT("Bip01-R-Hand")); }
		else if (Clip_ == TEXT("joue_saxophone")) Objet(A, C, TEXT("saxophone"), TEXT("Bip01-Spine2"));
		else if (Clip_ == TEXT("joue_souba")) Objet(A, C, TEXT("soubassophone"), TEXT("Bip01-Spine2"));
		else if (Clip_ == TEXT("joue_tambour")) { Objet(A, C, TEXT("tambour"), TEXT("Bip01-Spine2")); Objet(A, C, TEXT("baguette_d"), TEXT("Bip01-R-Hand")); Objet(A, C, TEXT("baguette_g"), TEXT("Bip01-L-Hand")); }
		else if (Clip_ == TEXT("joue_grosse_caisse")) { Objet(A, C, TEXT("grosse_caisse"), TEXT("Bip01-Spine2")); Objet(A, C, TEXT("mailloche"), TEXT("Bip01-R-Hand")); Objet(A, C, TEXT("tige"), TEXT("Bip01-L-Hand")); }
		else if (Clip_ == TEXT("joue_guitare")) Objet(A, C, TEXT("guitare"), TEXT("Bip01-Spine2"));
		else if (Clip_.StartsWith(TEXT("chante"))) Objet(A, C, TEXT("micro"), TEXT("Bip01-R-Hand"));
	}

	inline UPointLightComponent* Lampe(AActor* A, const FVector& Pos, float Candelas, float Kelvin, float Rayon, USceneComponent* Parent = nullptr)
	{
		UPointLightComponent* L = NewObject<UPointLightComponent>(A, NAME_None, RF_Transient);
		L->SetMobility(EComponentMobility::Movable);
		L->SetupAttachment(Parent ? Parent : A->GetRootComponent());
		L->SetRelativeLocation(Pos);
		L->IntensityUnits = ELightUnits::Candelas; L->Intensity = Candelas; L->bUseTemperature = true; L->Temperature = Kelvin;
		L->AttenuationRadius = Rayon; L->SourceRadius = 8.f; L->CastShadows = false; L->bAllowMegaLights = true;
		L->MaxDrawDistance = 12000.f; L->MaxDistanceFadeRange = 1500.f; L->VolumetricScatteringIntensity = 1.2f;
		L->RegisterComponent();
		return L;
	}

	/** Son en boucle, spatialisé : plein jusqu'à `Rayon`, éteint à `Rayon + Portee` (cm). Créé arrêté. */
	inline UAudioComponent* Son(AActor* A, const TCHAR* Nom, const FVector& Pos, float Volume, float Rayon, float Portee, USceneComponent* Parent = nullptr)
	{
		USoundBase* S = Charge<USoundBase>(FString::Printf(TEXT("/Game/Sons/%s"), Nom));
		if (!S) { UE_LOG(LogTemp, Warning, TEXT("scène : son absent %s"), Nom); return nullptr; }
		if (USoundWave* W = Cast<USoundWave>(S)) W->bLooping = true;
		UAudioComponent* C = NewObject<UAudioComponent>(A, NAME_None, RF_Transient);
		C->SetSound(S);
		C->SetupAttachment(Parent ? Parent : A->GetRootComponent());
		C->SetRelativeLocation(Pos);
		C->SetVolumeMultiplier(Volume);
		C->bAutoActivate = false;
		C->bOverrideAttenuation = true;
		FSoundAttenuationSettings& R = C->AttenuationOverrides;
		R.bAttenuate = R.bSpatialize = true; R.AttenuationShapeExtents = FVector(Rayon, 0, 0); R.FalloffDistance = Portee;
		R.bAttenuateWithLPF = true; R.LPFRadiusMin = Rayon; R.LPFRadiusMax = Rayon + Portee;
		C->RegisterComponent();
		return C;
	}

	/** Guirlande entre deux points : fil tombant et ampoules (ou lampions) tous les `Pas` cm. */
	inline void Guirlande(TArray<FTransform>& Fils, TArray<FTransform>& Lueurs, const FVector& A, const FVector& B, float Fleche, float Pas, float Pendant = 5.f)
	{
		const int32 N = FMath::Max(2, FMath::RoundToInt(FVector::Dist(A, B) / Pas));
		FVector P = A;
		for (int32 i = 1; i <= N; ++i)
		{
			const float T = float(i) / N;
			const FVector Q = FMath::Lerp(A, B, T) - FVector(0, 0, Fleche * 4.f * T * (1.f - T));
			const FVector D = Q - P;
			Fils.Add(FTransform(D.Rotation(), (P + Q) * 0.5f, FVector(D.Size() / 100.0, 1, 1)));
			if (i < N) Lueurs.Add(FTransform(Q - FVector(0, 0, Pendant)));
			P = Q;
		}
	}

	inline void Montrer(AActor* A, bool b, const TArray<UAudioComponent*>& Sons, const TArray<UPointLightComponent*>& Lampes)
	{
		if (!A) return;
		A->SetActorHiddenInGame(!b);
		for (UAudioComponent* S : Sons) if (S) { if (b) S->Play(FMath::FRand() * 2.f); else S->Stop(); }
		for (UPointLightComponent* L : Lampes) if (L) L->SetVisibility(b);
	}
}
