// Les funérailles sur l'eau (docs/BAYOU.md, chantier M31) : à l'aube, cinq barques en file rejoignent la chapelle oubliée. Lanterne à la proue, cercueil couvert de fleurs blanches,
// trompette seule, pétales laissés sur l'eau ; on peut les suivre. Repère du plan : mètres, y vers le nord, eau à z = 0.
#pragma once

#include "CoreMinimal.h"
#include "VCBayouRepere.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCFunerailles.generated.h"

class UAudioComponent;
class UInstancedStaticMeshComponent;
class UPointLightComponent;
class USkeletalMeshComponent;

UCLASS()
class VCBAYOU_API UVCFuneraillesSousSysteme : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& W) override;

	bool bInstalle = false;          // grande carte : rien n'est posé avant qu'on approche (VCBayouRepere)
	void Installer(UWorld& W);
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override;

	/** Place la barque de tête à tant de mètres du départ (essais). */
	void Placer(float Metres);

private:
	void Montrer(bool bVisible);
	FVector Point(float Metres) const;
	static FVector Ue(const FVector& P) { return VCBayouRepere::Ue(P); }

	UPROPERTY(Transient) TArray<TObjectPtr<AActor>> Barques;
	UPROPERTY(Transient) TArray<TObjectPtr<UPointLightComponent>> Lanternes;
	UPROPERTY(Transient) TObjectPtr<AActor> Porteur;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> Petales;
	UPROPERTY(Transient) TObjectPtr<UAudioComponent> Trompette;

	float S = 30.f, Horloge = 0.f, DernierPetale = 0.f;
	bool bActif = false, bVu = false, bDit = false;
};
