// Essai des animations génériques : la voie « native » d'Unreal, pour la comparer à la nôtre (docs/ANIMATIONS_GENERIQUES.md, « Comparaison »).
// Éteint par défaut : il faut le système générique et -VCGeneriqueNatif=1 (report par l'IK Retargeter, IK des bras allumée, sans les prises) ou 2
// (1 plus un IK Rig aux prises). Les actifs sont des copies faites par unreal/scripts/generique_natif.py dans /Game/Essais/AnimGenerique.
#pragma once

#include "CoreMinimal.h"
#include "Retargeter/IKRetargetProcessor.h"
#include "Retargeter/IKRetargetProfile.h"
#include "Rig/IKRigProcessor.h"
#include "VCBras.h"

class UIKRigDefinition;
class UIKRetargeter;
class USkeletalMesh;

struct VCINTERACTIONS_API FVCNatif
{
	/** Fil de jeu. Report d'un squelette sur un autre par un actif IK Retargeter. */
	bool PreparerReport(const UIKRetargeter* Actif, const USkeletalMesh* Source, const USkeletalMesh* Cible);
	/** Fil de jeu. IK Rig (solveurs et buts de l'actif) pour mettre les mains aux prises. */
	bool PreparerPrises(const UIKRigDefinition* Rig, const USkeletalMesh* Maillage);
	bool SaitReporter() const { return Report.IsInitialized(); }
	bool SaitTenir() const { return Prises.IsInitialized(); }

	/** `Source` : pose en espace composant ; rend la pose de la cible (mêmes indices que son maillage). */
	bool Reporter(const TArray<FTransform>& Source, float Dt, TArray<FTransform>& Sortie);
	/** Mains aux prises de la consigne (repère du composant) : `Pose` est modifiée, `Changes` liste les os déplacés, dans l'ordre. */
	void Tenir(const FVCBrasConsigne& C, TArray<FTransform>& Pose, TArray<int32>& Changes);

private:
	FCriticalSection Verrou;                    // un même objet peut servir deux instances d'animation, évaluées en parallèle
	FIKRetargetProcessor Report;
	FRetargetProfile Profil;
	const UIKRetargeter* ActifReport = nullptr;
	// les Rocketbox ont une racine à l'échelle 100 et des os en mètres : la chaîne FK des processeurs d'Unreal rend les os de la cible dans ces
	// unités, sans l'échelle. On leur parle dans l'unité de la cible et on remet à l'échelle en sortie (sans cela le corps s'écrase dans le sol)
	double UniteCible = 1.0, UnitePrises = 1.0;
	TArray<FTransform> Entree;
	FIKRigProcessor Prises;
	FVCBrasSolveur Os;                          // pour les os des bras et la forme de la main au repos
};
