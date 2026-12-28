// Réglages du dialogue (Réglages du projet > Jeu > VC Dialogue, ou Config/DefaultGame.ini, section [/Script/VCDialogue.VCDialogueReglages]).
// Chaque chemin vide prend la variable d'environnement indiquée, sinon le chemin du dépôt (dialogue/ à côté de unreal/).
#pragma once

#include "CoreMinimal.h"
#include "Engine/DeveloperSettings.h"
#include "VCDialogueReglages.generated.h"

UCLASS(config = Game, defaultconfig, meta = (DisplayName = "VC Dialogue"))
class VCDIALOGUE_API UVCDialogueReglages : public UDeveloperSettings
{
	GENERATED_BODY()

public:
	UVCDialogueReglages();

	/** dialogue.dll (variable VC_DIALOGUE_DLL ; défaut <dépôt>/dialogue/target/release/dialogue.dll). */
	UPROPERTY(config, EditAnywhere, Category = "Chemins")
	FString CheminDll;

	/** Modèle GGUF (VC_DIALOGUE_MODELE ; défaut <dépôt>/dialogue/modeles/gemma4/gemma-4-E4B-it-Q3_K_S.gguf). */
	UPROPERTY(config, EditAnywhere, Category = "Chemins")
	FString CheminModele;

	/** Dossier des DLL de llama.cpp (VC_LLAMA ; défaut <dépôt>/dialogue/llama/b13512). */
	UPROPERTY(config, EditAnywhere, Category = "Chemins")
	FString DossierLlama;

	/** Fiches des personnages écrits (VC_DIALOGUE_PERSONNAGES ; défaut <dépôt>/dialogue/personnages). */
	UPROPERTY(config, EditAnywhere, Category = "Chemins")
	FString DossierPersonnages;

	/** city.json et lieux.json de la ville, pour nommer la rue ou la place (VC_DIALOGUE_VILLE ; défaut <dépôt>/out/vieux_carre). */
	UPROPERTY(config, EditAnywhere, Category = "Chemins")
	FString DossierVille;

	/** Partie : sous-dossier de Saved/Dialogue (vide : Saved/Dialogue lui-même ; VC_DIALOGUE_PARTIE). Les ragots courent entre les sauvegardes d'un même dossier. */
	UPROPERTY(config, EditAnywhere, Category = "Partie")
	FString Partie;

	/** Couches du modèle sur la carte graphique : 0 = processeur seul, rien en mémoire graphique (défaut, VC_COUCHES_GPU).
	 *  Gemma 4 E4B tourne sur le processeur seul pour ne pas toucher aux performances graphiques du jeu. */
	UPROPERTY(config, EditAnywhere, Category = "Modèle")
	int32 CouchesGpu = 0;

	/** Fils de calcul du modèle sur le processeur (VC_DIALOGUE_FILS ; défaut 2). Mesuré en jeu (docs/UNREAL.md, « Dialogue en jeu ») : le temps d'image
	 *  du jeu s'allonge pendant un calcul d'environ 8 % avec 1 ou 2 fils, 11 à 14 % avec 3, 20 % avec 4 (mémoire vive partagée avec le jeu) ; une réplique
	 *  demande 10 s avec 2 fils, 7 s avec 4, 23 s avec 1. */
	UPROPERTY(config, EditAnywhere, Category = "Modèle")
	int32 Fils = 2;

	/** Distance maximale (cm) entre le joueur et la personne abordée. */
	UPROPERTY(config, EditAnywhere, Category = "Jeu")
	float DistanceParler = 250.f;

	/** Jour de la semaine et jour de jeu (1 = lundi, jour d'arrivée du joueur), en attendant l'horloge du jeu. */
	UPROPERTY(config, EditAnywhere, Category = "Jeu")
	FString Jour = TEXT("lundi");

	UPROPERTY(config, EditAnywhere, Category = "Jeu")
	int32 JourDeJeu = 1;

	/** Heure de jour, et heure quand MPC_Ville.Nuit dépasse 0,5. */
	UPROPERTY(config, EditAnywhere, Category = "Jeu")
	FString HeureJour = TEXT("10 h 30");

	UPROPERTY(config, EditAnywhere, Category = "Jeu")
	FString HeureNuit = TEXT("21 h 30");

	virtual FName GetCategoryName() const override { return TEXT("Game"); }

	/** Chemins effectifs (réglage, sinon variable d'environnement, sinon dépôt). */
	FString Dll() const;
	FString Modele() const;
	FString Llama() const;
	FString Personnages() const;
	FString Ville() const;
	FString DossierPartie() const;
	int32 Couches() const;
	int32 NombreDeFils() const;
	static FString Depot();
};
