// Menu de réglages en jeu (voir docs/UNREAL.md, « Menu de réglages ») :
//  - touche O (et Échap hors éditeur) : ouvre ou ferme le menu ; F1/F2/F3 : préréglages Balade, Qualité, Photo (les mêmes que BP_Promeneur, plus les réglages des objets) ;
//  - réglages de rendu : variables de console (lues à chaque affichage : le menu montre toujours l'état réel, même après F1 à F3) ;
//  - réglages des objets : distance d'affichage et ombres des copies (composants d'instances BP_Modules), par famille de module tirée du nom du maillage (SM_<module>) ;
//    appliqués à chaque case du World Partition chargée ; rien n'est enregistré dans le niveau ;
//  - lampes de nuit (BP_LampeNuit) : distance d'affichage, ombres toutes, proches ou aucune ;
//  - valeurs enregistrées dans Saved/VCReglages.json à la fermeture du menu, rechargées au démarrage.
#pragma once

#include "CoreMinimal.h"
#include <limits>
#include "Containers/Ticker.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "VCReglagesSousSysteme.generated.h"

class SVCReglagesMenu;
class AVCReglagesTouches;
class UInstancedStaticMeshComponent;
class ULightComponent;
class ULevel;

/** Familles de modules (classement par nom, voir FamilleDe dans VCReglagesSousSysteme.cpp). */
enum class EVCFamille : uint8
{
	Architecture,   // jamais touchée : portes, fenêtres, boutiques, lucarnes, cheminées, maisons lointaines...
	Detritus,       // papiers, canettes, mégots, herbes des fentes
	Petit,          // pots, boîtes aux lettres, chaises, panneaux, climatiseurs, pigeons...
	Plante,         // herbes, fougères, lierre, massifs, bananiers
	Figurant,       // personnes immobiles (assis, debout, marche figée)
	Mobilier,       // voitures, calèches, étals, enseignes, drapeaux, guirlandes
	Arbre,          // chênes, arbres, palmiers
	Galerie,        // balustres, solives, frises, consoles, poteaux et colonnes des galeries
	Nombre
};

enum class EVCTypeReglage : uint8
{
	Titre,      // intitulé de section (non sélectionnable)
	Preset,     // Balade / Qualité / Photo
	CVar,       // variable de console
	Interne,    // appliqué par le greffon (objets, lampes, portée des cases)
};

struct FVCChoix
{
	FString Libelle;
	float Valeur = 0.f;
};

struct FVCReglage
{
	FString Id;
	FString Nom;
	FString Aide;
	EVCTypeReglage Type = EVCTypeReglage::CVar;
	FString CVar;
	TArray<FVCChoix> Choix;
	/** Valeurs des préréglages Balade, Qualité, Photo ; NaN : le préréglage ne touche pas ce réglage. */
	float Pre[3] = { std::numeric_limits<float>::quiet_NaN(), std::numeric_limits<float>::quiet_NaN(), std::numeric_limits<float>::quiet_NaN() };
	/** Index du choix courant (réglages internes ; pour les variables : relu à chaque affichage). */
	int32 Index = 0;
	/** Variable lue dans Saved/VCReglages.json (sinon ToutAppliquer n'y touche pas). */
	bool bDuFichier = true;
};

UCLASS()
class VCREGLAGES_API UVCReglagesSousSysteme : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

	// ---- menu
	void Basculer();
	/** Échap en jeu : le menu principal (greffon VCMenu) s'y branche ; sinon Échap ouvre les réglages. */
	static FSimpleDelegate& SurEchap();
	bool EstOuvert() const { return bOuvert; }
	const TArray<FVCReglage>& GetReglages() const { return Reglages; }
	/** Index du choix courant (relit la variable de console). */
	int32 IndexCourant(int32 i) const;
	FString LibelleCourant(int32 i) const;
	/** Change le réglage i de Delta choix (pas de bouclage). */
	void Changer(int32 i, int32 Delta);
	/** Préréglage 0 Balade, 1 Qualité, 2 Photo. */
	void AppliquerPreset(int32 p);
	FString TextePerf() const;
	static float ImagesAffichees();

	// ---- pour les scripts (jeu_reglages.py) et les Blueprints
	UFUNCTION(BlueprintPure, Category = "Reglages", meta = (WorldContext = "Contexte"))
	static UVCReglagesSousSysteme* Obtenir(const UObject* Contexte);
	/** 0 Balade, 1 Qualité, 2 Photo. */
	UFUNCTION(BlueprintCallable, Category = "Reglages")
	void Preset(int32 Numero) { AppliquerPreset(Numero); }
	/** Règle un réglage par son identifiant (echelle, hwrt, obj_petits, lampe_ombres...) au choix le plus proche de Valeur. Faux si l'identifiant n'existe pas. */
	UFUNCTION(BlueprintCallable, Category = "Reglages")
	bool Regler(const FString& Id, float Valeur);
	/** Valeurs courantes de tous les réglages, en JSON (comme Saved/VCReglages.json), plus le préréglage reconnu. */
	UFUNCTION(BlueprintCallable, Category = "Reglages")
	FString EtatJson() const;
	UFUNCTION(BlueprintCallable, Category = "Reglages")
	void Ouvrir(bool bOui) { if (bOui != bOuvert) { Basculer(); } }
	UFUNCTION(BlueprintPure, Category = "Reglages")
	float ImageMs() const { return DtLisse * 1000.f; }
	UFUNCTION(BlueprintPure, Category = "Reglages")
	float GpuMs() const { return GpuLisse; }
	/** Nombre de composants d'objets et de lampes suivis (pour vérifier le classement). */
	UFUNCTION(BlueprintCallable, Category = "Reglages")
	FString Bilan() const;
	/** Capture de la vue du jeu AVEC le menu (Slate), en PNG. */
	UFUNCTION(BlueprintCallable, Category = "Reglages")
	bool CaptureEcran(const FString& Fichier);
	/** Envoie une touche à Slate comme le clavier (essais : « O », « Down », « Right »...). */
	UFUNCTION(BlueprintCallable, Category = "Reglages")
	void SimulerTouche(const FString& Touche);

private:
	bool Tick(float Dt);
	void Installer();
	void Construire();
	void Appliquer(int32 i);
	void AppliquerValeur(FVCReglage& R, float Valeur);
	void ToutAppliquer();
	int32 PresetCourant() const;
	float ValeurInterne(const FString& Id) const;

	// objets et lampes
	void SurNiveauAjoute(ULevel* Niveau, UWorld* Monde);
	void TraiterNiveau(ULevel* Niveau);
	void ReglerComposant(UInstancedStaticMeshComponent* C);
	void ReglerLampe(ULightComponent* L);
	void RefaireObjets();
	void RefaireLampes();
	void MettreAJourOmbresLampes();
	void AppliquerPortee();

	void Charger();
	void Enregistrer() const;

	TArray<FVCReglage> Reglages;
	FTSTicker::FDelegateHandle Ticker;
	FDelegateHandle NiveauAjoute;
	TSharedPtr<SVCReglagesMenu> Menu;
	TWeakObjectPtr<AVCReglagesTouches> Touches;
	TWeakObjectPtr<UWorld> MondeInstalle;
	bool bOuvert = false;
	bool bFichierLu = false;
	double ReappliquerA = 0.0;      // second passage après le démarrage (BeginPlay du promeneur)
	double ProchainesLampes = 0.0;
	float PorteeEnvoyee = -2.f;      // dernière portée envoyée au World Partition

	struct FOrigine { int32 Debut = 0; int32 Fin = 0; bool bOmbre = true; EVCFamille Famille = EVCFamille::Architecture; };
	TMap<TWeakObjectPtr<UInstancedStaticMeshComponent>, FOrigine> Composants;
	struct FOrigineLampe { float Distance = 0.f; float Fondu = 0.f; bool bOmbre = true; };
	TMap<TWeakObjectPtr<ULightComponent>, FOrigineLampe> Lampes;

	// mesure des images
	float DtLisse = 0.016f;
	float GpuLisse = 0.f;
};
