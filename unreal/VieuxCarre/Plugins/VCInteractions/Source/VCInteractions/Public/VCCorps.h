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
	enum EZone : uint8 { Tronc, Jambes, Bras, Mains, Tete, Tissu, NbZones };

	struct FPoint { FVector P; uint8 Zone; };

	/** Points du personnage (le maillage `Corps` et les vêtements qui le suivent) dans sa pose affichée, repère du monde ; un sur `Pas`,
	 *  ou avec Pas = 0 environ 4000 par maillage (ce qu'il faut pour écarter un objet : un point tous les 2 cm de peau). `bRepos` : le corps
	 *  debout au repos à la place du composant, quoi qu'il fasse en ce moment (pour choisir à l'avance où se tenir). */
	VCINTERACTIONS_API void Points(const USkeletalMeshComponent* Corps, int32 Pas, TArray<FPoint>& Sortie, bool bRepos = false);
	/** Ajoute les points des vêtements simulés (tissu Chaos accroché au corps), à leur place simulée du moment. */
	VCINTERACTIONS_API void Tissus(const USkeletalMeshComponent* Corps, TArray<FPoint>& Sortie);
	/** Mesure du cou (-VCCou=<fichier>) : une ligne par maillage à tête visible près du joueur. Colonnes : temps, acteur, composant, longueur
	 *  du cou et au repos, buste-tête et au repos, épaules-tête et au repos, flexion et vrille du cou et de la tête depuis le repos (degrés),
	 *  écart au corps qui le porte (cm, visage à part). */
	VCINTERACTIONS_API void Cou(const UWorld* Monde, float Temps, FString& Journal, const FString& Etat);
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
	/** Distance d'un point au volume (0 dedans), repère du maillage. */
	double Distance(const FVector& P) const;
	/** Depuis un point intérieur, longueur du trajet `P + t U` jusqu'à la sortie (t) ; négatif si le point est dehors. */
	double Sortie(const FVector& P, const FVector& U) const;
	/** Profondeur d'un point intérieur : distance à la paroi la plus proche (repère du maillage). */
	double Profondeur(const FVector& P) const;
};
