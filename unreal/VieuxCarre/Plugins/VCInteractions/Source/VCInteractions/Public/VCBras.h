// Bras selon son anatomie, à l'exécution : le nœud d'animation « VCBras », posé à la fin d'ABP_Camille (unreal/scripts/interactions.py abp),
// remplace la pose des bras de l'image courante d'après une consigne : où va la main (posée sur une prise, ou libre comme dans le geste), comment
// elle est tournée. Règles (les mêmes que blender/poignets.py) : le coude est une charnière, l'avant-bras ne vrille pas (c'est la main qui porte la
// pronation, les os de vrille la répartissent), et le poignet reste dans les bornes « à regarder » de data/anim/limites.json (lecture seule).
// Sans consigne fraîche, le nœud ne change rien. Voir docs/GESTES.md, « Poignets ».
#pragma once

#include "CoreMinimal.h"
#include "BoneContainer.h"
#include "BoneControllers/AnimNode_SkeletalControlBase.h"
#include "VCBras.generated.h"

class USkeletalMeshComponent;

/** Consigne d'une main. Positions et directions dans le monde (cm), sauf DoigtsRel et PouceRel. */
struct FVCMain
{
	float Poids = 0.f;                          // 0 : le bras garde la pose reçue
	float Tient = 0.f;                          // 0 : main libre (DirBras, DirAvant, DoigtsRel, PouceRel) .. 1 : main sur une prise
	// main sur une prise
	FVector Paume = FVector::ZeroVector;        // place de la base du majeur
	FVector Doigts = FVector::ForwardVector;    // poignet -> base du majeur
	FVector Pouce = FVector::UpVector;          // de l'auriculaire vers l'index
	FVector Coude = FVector::ZeroVector;        // côté où va le coude
	// main libre : la forme du bras du geste, aux longueurs du personnage
	FVector DirBras = -FVector::UpVector, DirAvant = -FVector::UpVector;
	FVector DoigtsRel = FVector(1, 0, 0), PouceRel = FVector(0, 0, -1);   // dans le repère du coude (VCBras::Repere de l'avant-bras et de la charnière)
	FVector Ecart = FVector::ZeroVector;        // décalage du poignet libre (vêtement plus large que celui du personnage du geste)
	// le poignet du geste, que le coude et la prise cherchent à retrouver quand la main tient (VCBras::AnglesRel)
	float PliVoulu = 0.f, PronVoulu = 0.f;
	bool bPoignee = false;                      // poing fermé sur une barre : la main peut tourner autour (axe Pouce) sans lâcher
};

struct FVCBrasConsigne
{
	FVCMain Main[2];                            // 0 gauche, 1 droite
};

namespace VCBras
{
	/** Donne la consigne de l'image à un maillage (fil de jeu). Elle vaut deux images. */
	VCINTERACTIONS_API void Poser(const USkeletalMeshComponent* Maillage, const FVCBrasConsigne& C);
	/** Vrai si l'animation de ce maillage contient le nœud (sinon l'appelant garde son ancien réglage des bras). */
	VCINTERACTIONS_API bool ALeNoeud(const USkeletalMeshComponent* Maillage);
	/** Repère d'un segment et d'une direction qui lui est à peu près perpendiculaire. */
	VCINTERACTIONS_API FQuat Repere(const FVector& Axe, const FVector& Autre);
	/** Poignet plié et pronation (degrés) d'une main donnée dans le repère du coude. */
	VCINTERACTIONS_API void AnglesRel(const FVector& DoigtsRel, const FVector& PouceRel, float& Pli, float& Pron);
	/** Charnière du coude d'après l'épaule, le coude et le poignet (normale du plan du bras). */
	VCINTERACTIONS_API FVector Charniere(const FVector& Epaule, const FVector& Coude, const FVector& Poignet);
}

USTRUCT()
struct VCINTERACTIONS_API FAnimNode_VCBras : public FAnimNode_SkeletalControlBase
{
	GENERATED_BODY()

	virtual bool HasPreUpdate() const override { return true; }
	virtual void PreUpdate(const UAnimInstance* I) override;
	virtual void EvaluateSkeletalControl_AnyThread(FComponentSpacePoseContext& Sortie, TArray<FBoneTransform>& Os) override;
	virtual bool IsValidToEvaluate(const USkeleton* Squelette, const FBoneContainer& Requis) override;
	virtual void UpdateInternal(const FAnimationUpdateContext& Contexte) override;

private:
	virtual void InitializeBoneReferences(const FBoneContainer& Requis) override;

	struct FBras
	{
		FBoneReference Haut, Bas, Main, Index, Majeur, Petit;
		// au repos, repère du composant
		FQuat QHaut, QBas, QMain;
		FVector A0, B0, N0, Doigts0, Pouce0, Neutre0;
		float Poignet0 = 0.f;
		float Pivot = 0.f;                      // coude tourné autour de l'axe épaule-poignet pour soulager le poignet (radians, lissé)
		float Roule = 0.f;                      // prise tournée autour de sa barre, pour la même raison (radians, lissé)
		bool bOk = false;
	};
	FBras Bras[2];
	FVCBrasConsigne Consigne;                   // dans le repère du composant
	bool bConsigne = false;
	float Dt = 0.f;
	float LimPli = 70.f, LimPron = 90.f;
};
