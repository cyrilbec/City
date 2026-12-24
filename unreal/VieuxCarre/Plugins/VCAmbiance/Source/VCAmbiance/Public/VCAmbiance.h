// Ambiance du Vieux Carré : l'acteur placé dans le niveau par ambiance.py porte les références ; le sous-système ne pose à chaque instant que
// les points proches de la caméra (instances) et fait vaciller la lumière des lanternes à gaz. Tout le mouvement est dans les matériaux.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCAmbiance.generated.h"

class UInstancedStaticMeshComponent;
class UMaterialInterface;
class UMaterialParameterCollection;
class ULightComponent;
class UStaticMesh;

UCLASS()
class VCAMBIANCE_API AVCAmbianceActeur : public AActor
{
	GENERATED_BODY()

public:
	AVCAmbianceActeur();

	/** Maillage par nom (celui de `mesh` dans Data/ambiance.json). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ambiance")
	TMap<FName, TObjectPtr<UStaticMesh>> Maillages;

	/** Matériaux de remplacement (`materiau` dans les données). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ambiance")
	TMap<FName, TObjectPtr<UMaterialInterface>> Materiaux;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ambiance")
	TObjectPtr<UMaterialParameterCollection> Collection;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Ambiance")
	TObjectPtr<UMaterialParameterCollection> CollectionVille;
};

USTRUCT()
struct FVCAmbiancePoint
{
	GENERATED_BODY()

	FVector Pos = FVector::ZeroVector;
	float Lacet = 0.f, Echelle = 1.f, C0 = 0.f, C1 = 0.f, C2 = 0.f;
};

USTRUCT()
struct FVCAmbianceType
{
	GENERATED_BODY()

	FName Nom, Maillage, Materiau;
	double Rayon = 3000.0, Grille = 0.0;
	int32 Max = 16;
	int32 Quand = 0;                        // 0 toujours, 1 jour, 2 nuit
	TArray<FVCAmbiancePoint> Points;
	TMap<FIntPoint, TArray<int32>> Cases;   // cases de 16 m
	TArray<int64> Montres;                  // clés des copies posées

	UPROPERTY()
	TObjectPtr<UInstancedStaticMeshComponent> Copies;
};

struct FVCAmbianceLampe
{
	TWeakObjectPtr<ULightComponent> Lumiere;
	float Base = 0.f;
	float Phase = 0.f;
};

UCLASS()
class VCAMBIANCE_API UVCAmbianceSousSysteme : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;

private:
	bool Charge();
	void Vide();
	void MajCopies(const FVector& Cam, bool bNuit);
	void CherchePresDesFlammes(const FVector& Cam);
	void Vacille(double T);
	void Eteint();

	UPROPERTY()
	TObjectPtr<AVCAmbianceActeur> Acteur;

	UPROPERTY()
	TArray<FVCAmbianceType> Types;

	TArray<FVector> Flammes;
	TArray<FVCAmbianceLampe> Lampes;
	double ProchaineRecherche = 0.0, ProchaineMaj = 0.0, ProchainesLampes = 0.0, ProchainJournal = 0.0;
	double CoutMs = 0.0;
	bool bLu = false, bEchec = false, bEteint = false, bNuit = false;
	uint32 Image = 0;
};
