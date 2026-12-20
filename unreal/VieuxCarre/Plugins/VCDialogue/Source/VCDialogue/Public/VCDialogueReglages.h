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

	/** Modèle GGUF (VC_DIALOGUE_MODELE ; défaut <dépôt>/dialogue/modeles/Mistral-Nemo-Instruct-2407-Q4_K_M.gguf). */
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

	/** Couches du modèle (40 en tout) sur la carte graphique (999 : toutes, ~8,3 Go ; 0 : processeur seul ; VC_COUCHES_GPU).
	 *  24 par défaut : à côté du jeu (~12 Go), le modèle entier déborde de la mémoire graphique (« Video memory has been exhausted »,
	 *  réponses de 60 à 70 s) ; avec 24 couches le jeu reste dans son budget (mesures dans docs/UNREAL.md, « Dialogue en jeu »). */
	UPROPERTY(config, EditAnywhere, Category = "Modèle")
	int32 CouchesGpu = 24;

	/** Images par seconde du jeu tant que le modèle calcule (t.MaxFPS ; 0 : pas de limite ; VC_DIALOGUE_IPS) : la carte graphique
	 *  sert alors surtout au modèle. Le réglage précédent de t.MaxFPS est rendu dès que le calcul est fini. */
	UPROPERTY(config, EditAnywhere, Category = "Modèle")
	float ImagesParSecondeCalcul = 0.f;

	/** Distance maximale (cm) entre Camille et la personne abordée. */
	UPROPERTY(config, EditAnywhere, Category = "Jeu")
	float DistanceParler = 250.f;

	/** Jour de la semaine et jour de jeu (1 = lundi, jour d'arrivée de Camille), en attendant l'horloge du jeu. */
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
	float IpsCalcul() const;
	static FString Depot();
};
