// Pose de geste (rencontres, docs/UNREAL.md, « Rencontres ») : une animation de base (fondue avec la précédente), le report éventuel d'une pose d'un autre
// squelette (Rocketbox vers le mannequin), puis des retouches calculées : s'accroupir ou poser un genou, se pencher, regarder un point,
// placer les mains (cinématique inverse) et les orienter, refermer les doigts. Marche sur le mannequin UEFN comme sur les Rocketbox.
#pragma once

#include "Animation/AnimInstance.h"
#include "VCGesteAnim.generated.h"

class UAnimSequence;
class USkeletalMeshComponent;
struct FVCNatif;

/** Retouches demandées, dans le repère du composant (cm ; les personnages regardent +Y). */
struct FVCGeste
{
	float Descente = 0.f;                       // bassin abaissé (cm), pieds maintenus
	float Genou = 0.f;                          // 0..1 : le genou droit se pose au sol, pied droit en arrière
	float Penche = 0.f;                         // buste vers l'avant (degrés)
	float Tourne = 0.f;                         // buste vers sa gauche (degrés)
	FVector Regard = FVector::ZeroVector;
	float PoidsRegard = 0.f;
	float RoulisTete = 0.f;
	FVector Main[2] = { FVector::ZeroVector, FVector::ZeroVector };     // 0 gauche, 1 droite : poignet visé
	FVector Coude[2] = { FVector::ZeroVector, FVector::ZeroVector };    // direction voulue du coude
	float PoidsMain[2] = { 0.f, 0.f };
	FVector Doigts[2] = { FVector::ZeroVector, FVector::ZeroVector };   // direction des doigts
	FVector Paume[2] = { FVector::ZeroVector, FVector::ZeroVector };    // côté de la paume
	float PoidsPaume[2] = { 0.f, 0.f };
	float Poing[2] = { 0.f, 0.f };              // 0 main ouverte .. 1 fermée
};

UCLASS(Transient, NotBlueprintable)
class VCINTERACTIONS_API UVCGesteAnim : public UAnimInstance
{
	GENERATED_BODY()

public:
	/** Change d'animation de base avec un fondu (sans effet si c'est déjà elle). */
	void Jouer(UAnimSequence* S, float Fondu = 0.4f, float Vitesse = 1.f, float Debut = 0.f);
	void Avancer(float Dt);
	/** Pose d'un autre composant (espace composant) reportée sur ce squelette, poids 0..1 ; nul : aucune. */
	void Reporter(USkeletalMeshComponent* Source, float Poids);

	FVCGeste G;

	UPROPERTY(Transient) TObjectPtr<UAnimSequence> S0;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> S1;
	float T0 = 0.f, T1 = 0.f, Melange = 1.f, DureeFondu = 0.4f, V0 = 1.f, V1 = 1.f;
	TWeakObjectPtr<USkeletalMeshComponent> Source;
	float PoidsReport = 0.f;
	TSharedPtr<FVCNatif> Natif;                 // comparaison seulement (VCNatif.h) : nul en jeu

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
};
