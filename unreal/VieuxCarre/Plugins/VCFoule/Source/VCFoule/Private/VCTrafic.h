// Circulation des voitures et calèches sans recouvrement (docs/UNREAL.md, « Circulation sans recouvrement »).
//
// La règle est dans VCTraficNoyau.h (et, à l'identique, dans unreal/scripts/trafic.py). Ici : ce que ce greffon garde pour elle. Les fonctions sont
// des membres de UVCFouleSousSysteme (RecenseTrafic, TickTrafic, AvanceTrafic, MesureTrafic, EtatTrafic), écrites dans VCTrafic.cpp.
// Remplace, tant que vc.trafic vaut 1 et vc.natif 1, AvanceVoiture (VCNatif.cpp) et AppliqueVoiture ; SondeVoiture (piétons devant) continue.
#pragma once

#include "CoreMinimal.h"
#include "VCTraficNoyau.h"

/** Un véhicule suivi : sa place dans le réseau et ce qui le relie à son acteur. */
struct FVCTraficVehicule
{
	VCTrafic::FVehicule Ve;
	TWeakObjectPtr<AActor> Acteur;
	double Z = 0.0;                 // cm, hauteur de la voie
	double DEcrit = 0.0;            // dernière `Dist` écrite : une autre valeur vient d'un script d'essai
	double ProchainEssai = 0.0;     // sans place sur son circuit : caché, on réessaie
	bool bCache = false;
	bool bVu = false;               // (recensement) toujours chargé
};

/** État de la circulation et ses mesures. */
class FVCTrafic
{
public:
	VCTrafic::FTrafic Reseau;
	TMap<const AActor*, TUniquePtr<FVCTraficVehicule>> Par;
	int32 ProchainId = 0;
	bool bActif = false;
	int64 NbDeplaces = 0;           // entrés plus loin que leur départ (la place était prise)
	// temps
	double Temps = 0.0, TempsImage = 0.0, TempsMax = 0.0;
	int64 NbImages = 0;
	// relevé (vc.trafic.mesure)
	double ProchainReleve = 0.0;
	TSet<uint64> Dedans, DedansPietons;
	int64 NbVoitVoit = 0, NbVoitCal = 0, NbCalCal = 0, NbPietonsArret = 0, NbReleves = 0, NbVitesses = 0;
	double SommeVitesses = 0.0, ArretMax = 0.0;
	TSet<const AActor*> Longs;      // arrêtés plus de 60 s
	TArray<FString> Exemples;
	void Remise();
};
