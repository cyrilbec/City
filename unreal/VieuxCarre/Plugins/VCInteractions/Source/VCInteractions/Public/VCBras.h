// Bras selon son anatomie, à l'exécution : le nœud d'animation « VCBras », posé à la fin d'ABP_Camille (unreal/scripts/interactions.py abp),
// remplace la pose des bras de l'image courante d'après une consigne : où va la main (posée sur une prise, ou libre comme dans le geste), comment
// elle est tournée. Règles (les mêmes que blender/poignets.py) : le coude est une charnière, l'avant-bras ne vrille pas (c'est la main qui porte la
// pronation, les os de vrille la répartissent), et le poignet reste dans les bornes « à regarder » de data/anim/limites.json (lecture seule).
// Sans consigne fraîche, le nœud ne change rien. Voir docs/GESTES.md, « Poignets ».
#pragma once

#include "CoreMinimal.h"
#include "BoneContainer.h"
#include "BoneControllers/AnimNode_SkeletalControlBase.h"
#include "ReferenceSkeleton.h"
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
	// doigts posés d'après la forme de la prise (VCBras::EForme), sur la pose de repos ; poids 0 : ceux de l'animation
	int32 Forme = 0;
	float PoidsForme = 0.f;
	// plein de l'objet tenu (boîte dans son repère) : le coude se place pour que l'avant-bras n'y entre pas. Sans lui, rien ne change.
	bool bGene = false;
	FTransform Gene = FTransform::Identity;
	FVector GeneMin = FVector::ZeroVector, GeneMax = FVector::ZeroVector;
};

struct FVCNatif;

struct FVCBrasConsigne
{
	FVCMain Main[2];                            // 0 gauche, 1 droite
	// essai de comparaison seulement (VCNatif.h) : les mains sont alors placées par l'IK Rig d'Unreal et non par FVCBrasSolveur
	TSharedPtr<FVCNatif> Natif;
};

namespace VCBras
{
	/** Formes de main d'une prise : au repos, poing sur une poignée, crochet sous une anse, main à plat, sur un arrondi, pince. */
	enum EForme { Repos, Poing, Anse, Plat, Boule, Pince, NbFormes };
	/** D'après le nom d'une fiche (« poing », « anse », « plat », « boule », « pince ») ; repos sinon. */
	VCINTERACTIONS_API int32 FormeDe(const FString& Nom);
	/** La consigne fraîche d'un maillage (deux images), dans le repère de son composant ; fil de jeu. */
	VCINTERACTIONS_API bool Lire(const USkeletalMeshComponent* Maillage, FVCBrasConsigne& C, float& LimPli, float& LimPron);
	/** La consigne n'attend pas l'image suivante : pour l'arrêter tout de suite. */
	VCINTERACTIONS_API void Retirer(const USkeletalMeshComponent* Maillage);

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

/** Le calcul des bras et des doigts, commun au nœud d'animation « VCBras » et à VCGesteAnim. Indices d'os du maillage. */
struct VCINTERACTIONS_API FVCBrasSolveur
{
	struct FDoigt
	{
		TArray<int32> Chaine;                   // os de la main (exclue) au bout du doigt, dans l'ordre
		int32 Os[3] = { INDEX_NONE, INDEX_NONE, INDEX_NONE };
		FQuat Repos[3];                         // rotation locale de repos de chaque phalange
		FVector Flexion[3];                     // axe de flexion, dans le repère de l'os parent
		FVector Serre = FVector::ZeroVector;    // axe qui ramène la première phalange vers le majeur (repère du parent)
		float Ecart = 0.f;                      // écart au repos avec le majeur (radians)
		bool bOk = false;
	};
	struct FBras
	{
		int32 Haut = INDEX_NONE, Bas = INDEX_NONE, Main = INDEX_NONE, Majeur = INDEX_NONE;
		// au repos, repère du composant
		FQuat QHaut, QBas, QMain;
		FVector A0, B0, N0, Doigts0, Pouce0, Neutre0;
		float Poignet0 = 0.f;
		float Pivot = 0.f;                      // coude tourné autour de l'axe épaule-poignet pour soulager le poignet (radians, lissé)
		float Roule = 0.f;                      // prise tournée autour de sa barre, pour la même raison (radians, lissé)
		FDoigt Doigts[5];                       // pouce, index, majeur, annulaire, auriculaire
		bool bOk = false;
	};
	FBras Bras[2];
	TArray<int32> Parent;

	void Preparer(const FReferenceSkeleton& R);
	/** Bras `c` (0 gauche) : `Comp(i)` rend la pose reçue (espace composant) ; les os changés sont ajoutés à `Sorties`, parents d'abord. */
	void Resoudre(int32 c, const FVCMain& H, float Dt, float LimPli, float LimPron, TFunctionRef<FTransform(int32)> Comp, TArray<TPair<int32, FTransform>>& Sorties);
};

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

	FVCBrasSolveur Solveur;
	FVCBrasConsigne Consigne;                   // dans le repère du composant
	bool bConsigne = false;
	// tenue du dos : bassin, spine_03, spine_04, spine_05, neck_01, head ; inclinaisons du repos (degrés) et redressement du moment
	int32 Dos[6] = { INDEX_NONE, INDEX_NONE, INDEX_NONE, INDEX_NONE, INDEX_NONE, INDEX_NONE };
	float Bas0 = 0.f, Courbe0 = 0.f, Redresse = 0.f;
	float Dt = 0.f;
	float LimPli = 70.f, LimPron = 90.f;
};
