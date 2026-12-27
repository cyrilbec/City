// Épaisseur du corps (animations génériques) : les points de la peau et des vêtements d'un personnage dans sa pose du moment, et le volume plein
// d'un objet. Sert à écarter l'objet porté du ventre et des jambes, à soulever un corps assis, et à mesurer la pénétration en cm.
// Rien n'est propre à un personnage : les points sont lus sur le maillage lui-même (données d'éditeur ; pour un jeu empaqueté, il faudra
// garder ce nuage dans un actif). Voir docs/ANIMATIONS_GENERIQUES.md, « Épaisseur du corps ».
#pragma once

#include "CoreMinimal.h"

class USkeletalMeshComponent;
class USkinnedMeshComponent;

namespace VCCorps
{
	enum EZone : uint8 { Tronc, Jambes, Bras, Mains, Tete };

	struct FPoint { FVector P; uint8 Zone; };

	/** Points du personnage (le maillage `Corps` et les vêtements qui le suivent) dans sa pose affichée, repère du monde ; un sur `Pas`,
	 *  ou avec Pas = 0 environ 4000 par maillage (ce qu'il faut pour écarter un objet : un point tous les 2 cm de peau). */
	VCINTERACTIONS_API void Points(const USkeletalMeshComponent* Corps, int32 Pas, TArray<FPoint>& Sortie);
	/** Avance du corps au repos (cm) : ce dont le ventre, les hanches et les cuisses dépassent le bassin vers l'avant ; `Devant` : repère du composant. */
	VCINTERACTIONS_API float Avance(const USkeletalMeshComponent* Corps);
}

/** Temps passé dans chaque partie, pour le compte rendu de fin d'essai (les courses entre fils sont sans importance ici). */
namespace VCChrono
{
	enum EPartie { ReportMaison, ReportNatif, MainsMaison, MainsNatif, Epaisseur, NbParties };
	inline double Somme[NbParties] = {};
	inline int64 Fois[NbParties] = {};
	struct FMesure
	{
		EPartie P;
		double T0 = FPlatformTime::Seconds();
		explicit FMesure(EPartie InP) : P(InP) {}
		~FMesure() { Somme[P] += FPlatformTime::Seconds() - T0; ++Fois[P]; }
	};
}

/** Volume plein d'un objet, dans le repère de son maillage (cm, avant son échelle) : boîte, ou cylindre debout. */
struct VCINTERACTIONS_API FVCVolume
{
	FVector Min = FVector::ZeroVector, Max = FVector::ZeroVector;
	bool bCylindre = false;

	bool Dedans(const FVector& P) const;
	/** Depuis un point intérieur, longueur du trajet `P + t U` jusqu'à la sortie (t) ; négatif si le point est dehors. */
	double Sortie(const FVector& P, const FVector& U) const;
	/** Profondeur d'un point intérieur : distance à la paroi la plus proche (repère du maillage). */
	double Profondeur(const FVector& P) const;
};
