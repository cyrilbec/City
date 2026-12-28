#include "VCReleve.h"

#include "Animation/AnimSequenceBase.h"
#include "Components/AudioComponent.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformMisc.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Sound/SoundBase.h"
#include "VCZones.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCReleve, Log, All);

namespace
{
	/** Un acteur posé par le greffon d'un quartier. */
	bool DeQuartier(const AActor* A)
	{
		const FString P = A->GetClass()->GetOutermost()->GetName();
		for (const TCHAR* N : { TEXT("/Script/VCGarden"), TEXT("/Script/VCFleuve"), TEXT("/Script/VCMontagne"), TEXT("/Script/VCBayou"), TEXT("/Script/VCMonde") }) if (P == N) return true;
		return false;
	}
}

bool UVCReleveSousSysteme::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* W = Cast<UWorld>(Outer);
	FString D;
	return W && (W->WorldType == EWorldType::Game || W->WorldType == EWorldType::PIE) && FParse::Value(FCommandLine::Get(), TEXT("VCReleve="), D);
}

TStatId UVCReleveSousSysteme::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UVCReleveSousSysteme, STATGROUP_Tickables); }

void UVCReleveSousSysteme::OnWorldBeginPlay(UWorld& W)
{
	Super::OnWorldBeginPlay(W);
	FParse::Value(FCommandLine::Get(), TEXT("VCReleve="), Dossier);
	FString Z = TEXT("garden,fleuve,montagne,bayou");
	FParse::Value(FCommandLine::Get(), TEXT("VCReleveZones="), Z, false);
	if (VCZones::GrandeCarte(&W)) Z.ParseIntoArray(Zones, TEXT(","));
	else Zones = { W.GetName() };          // la carte à part d'un quartier : tout est posé d'entrée
}

int32 UVCReleveSousSysteme::Compter() const
{
	int32 N = 0;
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
		if (DeQuartier(*It))
			for (const UActorComponent* C : It->GetComponents())
			{
				++N;
				if (const UInstancedStaticMeshComponent* I = Cast<UInstancedStaticMeshComponent>(C)) N += I->GetInstanceCount();
			}
	return N;
}

void UVCReleveSousSysteme::Tick(float Dt)
{
	Super::Tick(Dt);
	UWorld* W = GetWorld();
	APlayerController* PC = W->GetFirstPlayerController();
	ACharacter* Perso = PC ? Cast<ACharacter>(PC->GetPawn()) : nullptr;
	if (!W->HasBegunPlay() || !Perso || IZone >= Zones.Num()) return;
	const double T = FPlatformTime::Seconds();
	auto Suivante = [&]
	{
		TZone = TStable = T; Avant = -1;
		FVCZone Z;
		if (++IZone >= Zones.Num()) { UE_LOG(LogVCReleve, Display, TEXT("relevé terminé")); FPlatformMisc::RequestExit(false); return; }
		if (!VCZones::GrandeCarte(W) || !VCZones::Lire(*Zones[IZone], Z)) return;
		const FVector2D C = Z.Emprise.GetCenter();
		Perso->GetCharacterMovement()->SetMovementMode(MOVE_Flying);
		Perso->SetActorEnableCollision(false);
		Perso->SetActorLocation(Z.Monde(FVector(C.X * 100.0, -C.Y * 100.0, 20000.0)), false, nullptr, ETeleportType::TeleportPhysics);
	};
	if (IZone < 0) { Suivante(); return; }
	Perso->GetCharacterMovement()->StopMovementImmediately();
	const int32 N = Compter();
	if (N != Avant) { Avant = N; TStable = T; }
	if ((T - TStable > 6.0 && T - TZone > 15.0 && N > 1) || T - TZone > 120.0)
	{
		UE_LOG(LogVCReleve, Display, TEXT("%s : %d éléments en %.0f s%s"), *Zones[IZone], N, T - TZone, T - TZone > 120.0 ? TEXT(" (délai dépassé)") : TEXT(""));
		Ecrire(Zones[IZone]);
		Suivante();
	}
}

void UVCReleveSousSysteme::Ecrire(const FString& Nom) const
{
	FString S = TEXT("classe\tobjet\tn\tdebut\treglages\tmatieres\n");
	TArray<float> V;          // par copie ou composant : position, rotation (quaternion), échelle, puis valeurs par copie
	auto Pose = [&V](const FTransform& T)
	{
		const FVector P = T.GetLocation(), E = T.GetScale3D();
		FQuat Q = T.GetRotation(); if (Q.W < 0) Q *= -1.0;
		for (double X : { P.X, P.Y, P.Z, Q.X, Q.Y, Q.Z, Q.W, E.X, E.Y, E.Z }) V.Add(float(X));
	};
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		if (!DeQuartier(*It)) continue;
		for (const UActorComponent* A : It->GetComponents())
		{
			const USceneComponent* C = Cast<USceneComponent>(A);
			if (!C) continue;
			FString Objet = TEXT("-"), Mat = TEXT("-"), R = TEXT("-");
			int32 N = 1;
			const int32 Debut = V.Num();
			if (const UPrimitiveComponent* P = Cast<UPrimitiveComponent>(C))
			{
				R = FString::Printf(TEXT("ombre=%d,%d rt=%d df=%d gi=%d loin=%.0f col=%s,%d pas=%d vis=%d"), P->CastShadow, P->bCastDynamicShadow, P->bVisibleInRayTracing, P->bAffectDistanceFieldLighting,
					P->bAffectDynamicIndirectLighting, P->LDMaxDrawDistance, *P->GetCollisionProfileName().ToString(), int32(P->GetCollisionEnabled()), int32(P->CanCharacterStepUpOn), P->GetVisibleFlag());
				Mat.Reset();
				for (int32 i = 0; i < P->GetNumMaterials(); ++i) Mat += (i ? TEXT(",") : TEXT("")) + GetNameSafe(P->GetMaterial(i) ? P->GetMaterial(i)->GetBaseMaterial() : nullptr) + TEXT("/") + (Cast<UMaterialInstance>(P->GetMaterial(i)) && !P->GetMaterial(i)->HasAnyFlags(RF_Transient) && P->GetMaterial(i)->IsAsset() ? P->GetMaterial(i)->GetName() : FString());
			}
			if (const UStaticMeshComponent* M = Cast<UStaticMeshComponent>(C))
			{
				Objet = GetNameSafe(M->GetStaticMesh());
				R += FString::Printf(TEXT(" wpo=%d cache=%d"), M->WorldPositionOffsetDisableDistance, int32(M->ShadowCacheInvalidationBehavior));
			}
			if (const UInstancedStaticMeshComponent* I = Cast<UInstancedStaticMeshComponent>(C))
			{
				int32 D0 = 0, D1 = 0; I->GetCullDistances(D0, D1);
				N = I->GetInstanceCount();
				R += FString::Printf(TEXT(" cull=%d,%d pres=%d perso=%d"), D0, D1, I->InstanceMinDrawDistance, I->NumCustomDataFloats);
				const int32 K = I->NumCustomDataFloats;
				for (int32 i = 0; i < N; ++i)
				{
					FTransform T; I->GetInstanceTransform(i, T); Pose(T);
					for (int32 k = 0; k < K; ++k) V.Add(I->PerInstanceSMCustomData.IsValidIndex(i * K + k) ? I->PerInstanceSMCustomData[i * K + k] : -1.f);
				}
			}
			else Pose(C->GetRelativeTransform());
			if (const USkeletalMeshComponent* K = Cast<USkeletalMeshComponent>(C)) Objet = GetNameSafe(K->GetSkeletalMeshAsset());
			if (const UAudioComponent* U = Cast<UAudioComponent>(C))
			{
				Objet = GetNameSafe(U->Sound.Get());
				R = FString::Printf(TEXT("spatial=%d rayon=%.0f portee=%.0f"), U->bAllowSpatialization, U->AttenuationOverrides.AttenuationShapeExtents.X, U->AttenuationOverrides.FalloffDistance);
			}
			if (const UBoxComponent* B = Cast<UBoxComponent>(C)) { const FVector E = B->GetUnscaledBoxExtent(); for (double X : { E.X, E.Y, E.Z }) V.Add(float(X)); }
			if (const UPointLightComponent* L = Cast<UPointLightComponent>(C))
				R = FString::Printf(TEXT("t=%.0f r=%.0f src=%.0f loin=%.0f,%.0f ombre=%d spec=%.2f mega=%d"), L->Temperature, L->AttenuationRadius, L->SourceRadius, L->MaxDrawDistance, L->MaxDistanceFadeRange, L->CastShadows, L->SpecularScale, L->bAllowMegaLights);
			S += FString::Printf(TEXT("%s\t%s\t%d\t%d\t%s\t%s\n"), *C->GetClass()->GetName(), *Objet, N, Debut, *R, *Mat);
		}
	}
	FFileHelper::SaveStringToFile(S, *(Dossier / Nom + TEXT(".tsv")), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
	FFileHelper::SaveArrayToFile(TArrayView<const uint8>(reinterpret_cast<const uint8*>(V.GetData()), V.Num() * sizeof(float)), *(Dossier / Nom + TEXT(".bin")));
}
