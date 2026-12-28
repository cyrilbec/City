// Zones faites à part (bayou, Garden District, route du fleuve, montagne) posées dans la grande carte L_Monde (docs/CARTE.md, lot C2).
// Chaque zone garde son plan d'origine ; Data/zones.json dit où ce plan se pose (place et cap). Sur sa carte d'origine, rien ne change.
// En-tête seul : rien à lier (le module qui l'inclut dépend de Json).
#pragma once

#include "CoreMinimal.h"
#include "Components/StaticMeshComponent.h"
#include "CollisionQueryParams.h"
#include "Dom/JsonObject.h"
#include "Engine/HitResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

struct FVCZone
{
	bool bMonde = false;                              // dans la grande carte
	FTransform T = FTransform::Identity;              // repère Unreal de la zone (cm) -> monde
	FBox2D Emprise = FBox2D(FVector2D(-1e7, -1e7), FVector2D(1e7, 1e7));          // plan de la zone, m
	double Rayon = 500.0;                             // m au-delà de l'emprise où le contenu est déjà posé

	FVector Monde(const FVector& Local) const { return T.TransformPosition(Local); }
	FVector Local(const FVector& M) const { return T.InverseTransformPosition(M); }
	float Lacet(float LacetLocal) const { return LacetLocal + float(T.Rotator().Yaw); }
	FRotator Tourner(const FRotator& R) const { return FRotator(R.Pitch, Lacet(float(R.Yaw)), R.Roll); }
	/** Distance horizontale (m) d'un point du monde à l'emprise ; 0 dedans. */
	double Distance(const FVector& M) const
	{
		const FVector L = Local(M);
		const FVector2D P(L.X / 100.0, -L.Y / 100.0);
		const double X = FMath::Max3(Emprise.Min.X - P.X, 0.0, P.X - Emprise.Max.X);
		const double Y = FMath::Max3(Emprise.Min.Y - P.Y, 0.0, P.Y - Emprise.Max.Y);
		return FMath::Sqrt(X * X + Y * Y);
	}
};

namespace VCZones
{
	inline bool GrandeCarte(const UWorld* W) { return W && W->GetName().Contains(TEXT("L_Monde")); }

	/** Place de la zone `Id` d'après Data/zones.json : « u », « v », « z » (m, repère de la ville), « cap » (degrés, sens direct vu de dessus). */
	inline bool Lire(const TCHAR* Id, FVCZone& Z)
	{
		FString S; TSharedPtr<FJsonObject> O;
		if (!FFileHelper::LoadFileToString(S, *(FPaths::ProjectDir() / TEXT("Data/zones.json")))) return false;
		if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(S), O) || !O.IsValid()) return false;
		const TSharedPtr<FJsonObject>* Zs; const TSharedPtr<FJsonObject>* Q;
		if (!O->TryGetObjectField(TEXT("zones"), Zs) || !(*Zs)->TryGetObjectField(Id, Q)) return false;
		bool bActive = false;
		if (!(*Q)->TryGetBoolField(TEXT("actif"), bActive) || !bActive) return false;
		const double U = (*Q)->GetNumberField(TEXT("u")), V = (*Q)->GetNumberField(TEXT("v"));
		const double H = (*Q)->GetNumberField(TEXT("z")), Cap = (*Q)->GetNumberField(TEXT("cap"));
		Z.bMonde = true;
		Z.T = FTransform(FRotator(0.0, -Cap, 0.0), FVector(U * 100.0, -V * 100.0, H * 100.0));
		const TArray<TSharedPtr<FJsonValue>>* E;
		if ((*Q)->TryGetArrayField(TEXT("emprise"), E) && E->Num() == 4)
			Z.Emprise = FBox2D(FVector2D((*E)[0]->AsNumber(), (*E)[1]->AsNumber()), FVector2D((*E)[2]->AsNumber(), (*E)[3]->AsNumber()));
		(*Q)->TryGetNumberField(TEXT("rayon"), Z.Rayon);
		return true;
	}

	/** Donne aux matières d'une zone sa place (collection « Origine » et « Axe », unreal/scripts/repere_zone.py). Sur sa carte, rien à écrire :
	 *  les valeurs par défaut de la collection sont l'identité. Chaque monde a ses propres valeurs : la carte à part n'est pas touchée. */
	inline void Placer(UWorld& W, const TCHAR* Collection, const FVCZone& Z)
	{
		if (!Z.bMonde) return;
		const UMaterialParameterCollection* C = LoadObject<UMaterialParameterCollection>(nullptr, Collection, nullptr, LOAD_NoWarn | LOAD_Quiet);
		UMaterialParameterCollectionInstance* I = C ? W.GetParameterCollectionInstance(C) : nullptr;
		if (!I) { UE_LOG(LogTemp, Warning, TEXT("zone : collection de matières absente, %s (voir repere_zone.py)"), Collection); return; }
		const FVector O = Z.T.GetLocation();
		const double A = FMath::DegreesToRadians(Z.T.Rotator().Yaw);
		I->SetVectorParameterValue(TEXT("Origine"), FLinearColor(float(O.X), float(O.Y), float(O.Z), 0.f));
		I->SetVectorParameterValue(TEXT("Axe"), FLinearColor(float(FMath::Cos(A)), float(FMath::Sin(A)), 0.f, 0.f));
	}

	/** Hauteur (cm, monde) du sol propre à la zone (un maillage rangé dans `Dossier`) à moins de `Portee` cm de P. Faux tant que ses pièces
	 *  ne sont pas chargées : dans la grande carte elles arrivent après la pose, et l'on trouve alors le terrain de la carte, un mètre plus bas. */
	inline bool SolCharge(const UWorld* W, const FVector& P, const TCHAR* Dossier, const AActor* Perso, const AActor* Porteur, double Portee, double& Z)
	{
		FHitResult H;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(VCZoneSol), true);
		if (Perso) Q.AddIgnoredActor(Perso);
		if (Porteur) Q.AddIgnoredActor(Porteur);          // ses boîtes, ses arbres et ses voitures
		const FVector D(0, 0, Portee);
		if (!W || !W->LineTraceSingleByObjectType(H, P + D, P - D, FCollisionObjectQueryParams(ECC_WorldStatic), Q)) return false;
		const UStaticMeshComponent* C = Cast<UStaticMeshComponent>(H.GetComponent());
		if (!C || !C->GetStaticMesh() || !C->GetStaticMesh()->GetPathName().StartsWith(Dossier)) return false;
		Z = H.ImpactPoint.Z;
		return true;
	}

	/** Ce monde concerne-t-il la zone ? Sa propre carte (`Carte`, place d'origine) ou la grande carte (place de Data/zones.json). */
	inline bool Ici(const UWorld* W, const TCHAR* Id, const TCHAR* Carte, FVCZone& Z)
	{
		if (!W || (W->WorldType != EWorldType::Game && W->WorldType != EWorldType::PIE)) return false;
		Z = FVCZone();
		if (W->GetName().Contains(Carte)) return true;
		return GrandeCarte(W) && Lire(Id, Z);
	}
}
