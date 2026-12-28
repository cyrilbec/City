// Ombres du relief dans la grande carte L_Monde. Le moteur garde en mémoire les pages d'ombre du soleil ; celles calculées avant l'arrivée du
// terrain détaillé (Nanite) montrent un terrain grossier qui dépasse du vrai : grandes taches anguleuses sur les pentes. Elles sont donc refaites
// quand la caméra a bougé, puis quelques fois après son arrêt. `vc.OmbresMonde 0` l'arrête.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCOmbresMonde.generated.h"

UCLASS()
class UVCOmbresMondeSousSysteme : public UTickableWorldSubsystem
{
	GENERATED_BODY()
public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Deinitialize() override;
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UVCOmbresMondeSousSysteme, STATGROUP_Tickables); }

private:
	void Forcer(bool bOui);
	FVector Vu = FVector(1e12);
	float Attente = 0.f;
	int32 Reste = 0;                     // passes encore dues depuis le dernier déplacement
	bool bForce = false;
};
