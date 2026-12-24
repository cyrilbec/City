// Scènes animées du bayou (docs/BAYOU.md, « Scènes ») : la nuit des lanternes et le fais-do-do au village, les pêcheurs de l'aube.
// Déclenchées par l'heure ; rien ne tourne quand elles sont cachées. Repère du plan : mètres, y vers le nord, eau à z = 0.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCScenesBayou.generated.h"

class UAudioComponent;
class UInstancedStaticMeshComponent;
class UPointLightComponent;
class USkeletalMeshComponent;
class UVCBayouSousSysteme;

USTRUCT()
struct FVCSceneGroupe
{
	GENERATED_BODY()
	UPROPERTY(Transient) TObjectPtr<AActor> Acteur;
	UPROPERTY(Transient) TArray<TObjectPtr<UAudioComponent>> Sons;
	UPROPERTY(Transient) TArray<TObjectPtr<UPointLightComponent>> Lampes;
	bool bVu = false;
};

UCLASS()
class VCBAYOU_API UVCScenesBayouSousSysteme : public UTickableWorldSubsystem
{
	GENERATED_BODY()
public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override;

private:
	void Poser(UVCBayouSousSysteme& B);
	void PoserFete(UVCBayouSousSysteme& B);
	void PoserLanternes(UVCBayouSousSysteme& B);
	void PoserPecheurs(UVCBayouSousSysteme& B);
	void Montrer(FVCSceneGroupe& G, bool b);

	UPROPERTY(Transient) FVCSceneGroupe Fete;
	UPROPERTY(Transient) FVCSceneGroupe Lanternes;
	UPROPERTY(Transient) FVCSceneGroupe Pecheurs;
	// bal
	struct FDanseur { TWeakObjectPtr<USkeletalMeshComponent> Corps; float Angle = 0.f, Cote = 1.f; };
	TArray<FDanseur> Danseurs;
	// lanternes
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> Ciel;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> Eau;
	TArray<FVector4> Departs;          // plan : x, y, z, décalage (s)
	TArray<FVector4> Flots;            // plan : x, y, cap, phase
	TArray<FTransform> AvantCiel, AvantEau;
	// pêcheurs
	struct FBarquePeche { TWeakObjectPtr<AActor> Acteur; FVector P; float Cap = 0.f; };
	TArray<FBarquePeche> Barques;

	bool bPose = false, bAnnonceFete = false, bAnnoncePeche = false;
	float Horloge = 0.f;
};
