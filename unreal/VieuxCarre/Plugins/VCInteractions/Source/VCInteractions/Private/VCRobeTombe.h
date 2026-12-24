// Jupe de Camille à genoux, assise ou en boule : sa base portée par les os y fait une plaque tendue entre les cuisses. Quand le bassin descend,
// l'écart permis autour de la base et la butée s'élargissent : le tissu retombe alors sur les jambes (collisions) au lieu de garder cette plaque.
// vc.robe.tombe 0 pour comparer sans.
#pragma once
#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCRobeTombe.generated.h"

class UChaosClothComponent;
class USkeletalMeshComponent;

UCLASS()
class UVCRobeTombe : public UTickableWorldSubsystem
{
	GENERATED_BODY()
public:
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UVCRobeTombe, STATGROUP_Tickables); }
	virtual bool IsTickableInEditor() const override { return false; }
	virtual void Tick(float Dt) override;

private:
	void Chercher();

	TWeakObjectPtr<USkeletalMeshComponent> Corps;
	TWeakObjectPtr<UChaosClothComponent> Jupe;
	float Part = 0.f, Ecrite = -1.f, Attente = 0.f;
};
