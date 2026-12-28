// Relevé de ce que les quartiers posent en jeu, pour comparer avant et après un changement (tools/releve_monde.py).
// -VCReleve=<dossier> [-VCReleveZones=garden,fleuve] : va à chaque quartier de la carte, attend la fin de la pose, puis écrit
// <zone>.tsv (un composant par ligne) et <zone>.bin (ses positions). Rien sans cette option.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCReleve.generated.h"

UCLASS()
class VCMONDE_API UVCReleveSousSysteme : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& W) override;
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override;

private:
	int32 Compter() const;
	void Ecrire(const FString& Nom) const;

	FString Dossier;
	TArray<FString> Zones;
	int32 IZone = -1, Avant = -1;
	double TZone = 0.0, TStable = 0.0;
};
