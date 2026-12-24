// Animation native d'un animal : deux clips en fondu, puis le regard (cou et tête tournés vers un point). Aucun graphe.
#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "VCAnimauxAnim.generated.h"

UCLASS(Transient)
class VCANIMAUX_API UVCAnimauxAnim : public UAnimInstance
{
	GENERATED_BODY()

public:
	void Joue(UAnimSequenceBase* NouveauClip, float Fondu, float Cadence, bool bBoucle, float Debut);
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;

	struct FDemande
	{
		UAnimSequenceBase* Clip = nullptr;
		float Fondu = 0.2f, Debut = 0.f;
		bool bBoucle = true;
		int32 Numero = 0;
	};
	FDemande Demande;
	float Cadence = 1.f;
	/** Regard voulu, en degrés dans le repère de l'animal (lacet > 0 vers sa droite, tangage > 0 vers le haut). */
	float Lacet = 0.f, Tangage = 0.f;
	/** Additifs (0 par défaut) : queue qui frétille (degrés, battements par seconde), tête penchée de côté, gueule ouverte (degrés). */
	float Fretille = 0.f, Battements = 3.f, Penche = 0.f, Gueule = 0.f;

private:
	UPROPERTY(Transient) TArray<TObjectPtr<UAnimSequenceBase>> Tenus;          // les clips en cours de fondu restent en mémoire
};
