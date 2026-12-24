// Lecteur de pose de Camille pendant un saut, une chute ou un franchissement : deux animations fondues l'une dans l'autre, temps conduits par
// VCInteractions (le lecteur ordinaire à une animation passe de l'une à l'autre d'un coup).
#pragma once

#include "Animation/AnimInstance.h"
#include "VCPoseAnim.generated.h"

class UAnimSequence;

UCLASS(Transient, NotBlueprintable)
class VCINTERACTIONS_API UVCPoseAnim : public UAnimInstance
{
	GENERATED_BODY()

public:
	void Jouer(UAnimSequence* S, float T0, float Fondu, float InVitesse, bool bInBoucle);
	void Avancer(float Dt);
	float Temps() const { return T1; }
	float Duree() const;
	UAnimSequence* Courante() const { return S1; }

	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> S0;
	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> S1;
	float T0 = 0.f, T1 = 0.f, Poids = 1.f;      // poids de S1
	float DureeFondu = 0.2f, Vitesse = 1.f, Vitesse0 = 1.f;
	bool bBoucle = false, bBoucle0 = false;

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
};
