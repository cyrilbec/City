// Conversations en jeu (voir docs/UNREAL.md, « Dialogue en jeu ») :
//  - dialogue.dll est ouverte et le modèle chargé à la PREMIÈRE conversation (rien au démarrage : ~8,3 Go de mémoire graphique) ;
//  - tout appel à la bibliothèque passe par un fil de travail unique (un appel à la fois, jamais sur le fil du jeu) ;
//  - touche E près d'un acteur étiqueté VC_Dialogue (foule.py, etiquette_dialogue) : conversation, saisie au clavier, sous-titres.
#pragma once

#include "CoreMinimal.h"
#include "Containers/Ticker.h"
#include <atomic>
#include "Subsystems/GameInstanceSubsystem.h"
#include "VCDialogueSousSysteme.generated.h"

class FVCDialogueDll;
class FVCDialogueFil;
class SVCDialogueFenetre;
class AVCDialogueTouches;
class FVCScene;
class FVCRecit;
class SVCRecitFenetre;

/** Une réponse du personnage (champ `tour` de vc_dialogue_dire). */
USTRUCT(BlueprintType)
struct VCDIALOGUE_API FVCDialogueTour
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "Dialogue") FString Texte;
	/** Identifiants du moteur : neutre, amuse, mefiant… */
	UPROPERTY(BlueprintReadOnly, Category = "Dialogue") FString Emotion;
	/** hoche_la_tete, sourit… (aucun : pas de geste) */
	UPROPERTY(BlueprintReadOnly, Category = "Dialogue") FString Geste;
	/** Comment il a pris la réplique de Camille : touche_juste, aimable, ordinaire, insistant, blessant. */
	UPROPERTY(BlueprintReadOnly, Category = "Dialogue") FString Jugement;
	UPROPERTY(BlueprintReadOnly, Category = "Dialogue") TArray<FString> NouveauxFaits;
	UPROPERTY(BlueprintReadOnly, Category = "Dialogue") int32 ConfianceAvant = 0;
	UPROPERTY(BlueprintReadOnly, Category = "Dialogue") int32 ConfianceApres = 0;
	/** Le personnage met fin à la conversation. */
	UPROPERTY(BlueprintReadOnly, Category = "Dialogue") bool bFin = false;
	/** Secondes de calcul (fil de travail). */
	UPROPERTY(BlueprintReadOnly, Category = "Dialogue") float Duree = 0.f;
};

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FVCDialogueSurOuverture, const FString&, FicheJson);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FVCDialogueSurTour, const FVCDialogueTour&, Tour);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FVCDialogueSurFermeture, const FString&, MemoireJson);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FVCDialogueSurErreur, const FString&, Message);
/** Gain (0..1) que le son d'ambiance doit prendre pendant la conversation (1 : normal). Aucun système sonore n'existe encore (chantier S1) : à lier à son SoundMix. */
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FVCDialogueSurAmbiance, float, Gain);

UENUM(BlueprintType)
enum class EVCDialogueEtat : uint8
{
	Libre,        // pas de conversation
	Chargement,   // ouverture de dialogue.dll et chargement du modèle (première conversation)
	Ouverture,    // fiche et mémoire du personnage
	Attente,      // à Camille de parler
	Calcul,       // le personnage réfléchit (« … »)
	Adieu,        // il a pris congé : dernière réplique affichée, fermeture dans quelques secondes
};

UCLASS()
class VCDIALOGUE_API UVCDialogueSousSysteme : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

	/** Le sous-système du jeu de ce monde (aussi pour Python : unreal.VCDialogueSousSysteme.obtenir(monde)). */
	UFUNCTION(BlueprintPure, Category = "Dialogue", meta = (WorldContext = "Contexte"))
	static UVCDialogueSousSysteme* Obtenir(const UObject* Contexte);

	/** Touche E : aborde la personne étiquetée la plus proche devant Camille. Faux si personne ou conversation déjà ouverte. */
	UFUNCTION(BlueprintCallable, Category = "Dialogue")
	bool Parler();

	/** Aborde cet acteur (étiquettes vc_graine, vc_activite, vc_profil, vc_personnage, vc_sexe, vc_objet). */
	UFUNCTION(BlueprintCallable, Category = "Dialogue")
	bool ParlerA(AActor* Acteur);

	/** Personnage écrit (dialogue/personnages/<Id>.json : hippolyte, lucien, wendell, odile, delery). Acteur facultatif (il s'arrête et se tourne). */
	UFUNCTION(BlueprintCallable, Category = "Dialogue")
	bool ParlerPersonnage(const FString& Id, AActor* Acteur = nullptr);

	/** Réplique de Camille (ignorée pendant un calcul ; « fin » ferme). */
	UFUNCTION(BlueprintCallable, Category = "Dialogue")
	void Dire(const FString& Replique);

	/** Termine la conversation : souvenir et mémoire écrits par le fil de travail (Saved/Dialogue/<id>.json). */
	UFUNCTION(BlueprintCallable, Category = "Dialogue")
	void Fermer();

	/** Remplace le jour et l'heure (en attendant l'horloge du jeu) ; Heure vide : heure de jour ou de nuit des réglages. */
	UFUNCTION(BlueprintCallable, Category = "Dialogue")
	void ReglerMoment(const FString& Jour, int32 JourDeJeu, const FString& Heure);

	/** Indices du carnet envoyés dans la situation. */
	UFUNCTION(BlueprintCallable, Category = "Dialogue")
	void ReglerIndices(const TArray<FString>& Indices) { Indices_ = Indices; }

	UFUNCTION(BlueprintPure, Category = "Dialogue") EVCDialogueEtat GetEtat() const { return Etat; }
	UFUNCTION(BlueprintPure, Category = "Dialogue") FString GetEtatTexte() const;
	UFUNCTION(BlueprintPure, Category = "Dialogue") bool EstOuverte() const { return Etat != EVCDialogueEtat::Libre; }
	/** Vrai tant que le fil de travail a quelque chose à faire (y compris une fermeture en cours). */
	UFUNCTION(BlueprintPure, Category = "Dialogue") bool EstOccupe() const;
	UFUNCTION(BlueprintPure, Category = "Dialogue") FString GetNomAffiche() const { return NomAffiche; }
	UFUNCTION(BlueprintPure, Category = "Dialogue") FString GetFicheJson() const { return FicheJson; }
	UFUNCTION(BlueprintPure, Category = "Dialogue") FString GetDerniereReplique() const { return DerniereReplique; }
	UFUNCTION(BlueprintPure, Category = "Dialogue") FVCDialogueTour GetDernierTour() const { return DernierTour; }
	UFUNCTION(BlueprintPure, Category = "Dialogue") int32 GetNombreDeTours() const { return NombreDeTours; }
	UFUNCTION(BlueprintPure, Category = "Dialogue") FString GetDerniereErreur() const { return DerniereErreur; }
	UFUNCTION(BlueprintPure, Category = "Dialogue") FString GetSauvegarde() const { return Sauvegarde; }
	UFUNCTION(BlueprintPure, Category = "Dialogue") FString GetMemoireFermeture() const { return MemoireFermeture; }
	UFUNCTION(BlueprintPure, Category = "Dialogue") int32 GetNombreDeFermetures() const { return NombreDeFermetures; }
	UFUNCTION(BlueprintPure, Category = "Dialogue") float GetDureeChargement() const { return DureeChargement; }
	UFUNCTION(BlueprintPure, Category = "Dialogue") bool EstModeleCharge() const { return bModeleCharge; }
	/** Secondes entre l'envoi de la réplique de Camille et le premier mot affiché (-1 : aucun mot affiché pour la dernière réplique). */
	UFUNCTION(BlueprintPure, Category = "Dialogue") float GetDelaiPremierMot() const { return float(DelaiPremierMotMesure); }
	/** Texte partiel actuellement affiché (vide hors calcul). */
	UFUNCTION(BlueprintPure, Category = "Dialogue") FString GetTextePartiel() const { return TextePartiel; }
	/** Situation envoyée avec la prochaine réplique (jour, heure, lieu, météo). */
	UFUNCTION(BlueprintCallable, Category = "Dialogue") FString SituationJson();
	/** Rue ou place la plus proche de Camille (city.json, lieux.json). */
	UFUNCTION(BlueprintCallable, Category = "Dialogue") FString LieuActuel();
	/** Personne étiquetée à portée devant Camille (nul si aucune). */
	UFUNCTION(BlueprintCallable, Category = "Dialogue") AActor* PersonneProche();
	UFUNCTION(BlueprintPure, Category = "Dialogue") AActor* GetInterlocuteur() const { return Interlocuteur.Get(); }

	/** Essais : capture de la vue du jeu AVEC l'interface (sous-titres, saisie) dans un PNG. */
	UFUNCTION(BlueprintCallable, Category = "Dialogue|Essais")
	bool CaptureEcran(const FString& Fichier);

	/** Essais : envoie à Slate un appui de touche (« E », « Enter », « Escape ») comme le clavier ; hors conversation, le focus passe d'abord à la vue du jeu (comme un clic dans la fenêtre). */
	UFUNCTION(BlueprintCallable, Category = "Dialogue|Essais")
	void SimulerTouche(const FString& Touche);

	/** Essais : envoie ces caractères à Slate comme une frappe au clavier (vont au champ de saisie s'il a le focus). */
	UFUNCTION(BlueprintCallable, Category = "Dialogue|Essais")
	void SimulerFrappe(const FString& Texte);

	/** Réplique partielle (texte du personnage au fil de l'écriture) : appelée par Tick (12 fois par seconde pendant un calcul, d'après
	 *  vc_dialogue_partiel du moteur) ; sans appel, « … » reste affiché jusqu'à la réponse complète. Le personnage cesse alors de
	 *  « réfléchir » et se met à parler. */
	UFUNCTION(BlueprintCallable, Category = "Dialogue")
	void ReplicPartielle(const FString& Texte);

	/** Essais automatiques : ignore E et la ligne de saisie du clavier réel (une frappe égarée ne doit pas ouvrir une vraie conversation pendant un essai scripté). */
	UFUNCTION(BlueprintCallable, Category = "Dialogue|Essais")
	void BloquerClavier(bool bBloquer) { bClavierBloque = bBloquer; }

	/** Essais : ouvre une conversation SANS moteur (ni modèle) avec cet acteur ; les réponses sont celles de ProgrammerTour, après DelaiEssai secondes. */
	UFUNCTION(BlueprintCallable, Category = "Dialogue|Essais")
	bool OuvrirEssai(AActor* Acteur);
	UFUNCTION(BlueprintCallable, Category = "Dialogue|Essais")
	void ProgrammerTour(const FString& Texte, const FString& Emotion, const FString& Geste, bool bFin);
	UFUNCTION(BlueprintCallable, Category = "Dialogue|Essais")
	void ReglerDelaiEssai(float Secondes) { DelaiEssai = Secondes; }
	/** Essais : plan imposé de la caméra (0 champ, 1 contrechamp, -1 automatique). */
	UFUNCTION(BlueprintCallable, Category = "Dialogue|Essais")
	void ScenePlan(int32 Plan);
	UFUNCTION(BlueprintCallable, Category = "Dialogue|Essais")
	void SceneGeste(const FString& Id);
	UFUNCTION(BlueprintCallable, Category = "Dialogue|Essais")
	void SceneExpression(const FString& Emotion, const FString& Geste);
	UFUNCTION(BlueprintCallable, Category = "Dialogue|Essais")
	void SceneEssaiOs(int32 Role, float Lacet, float Tangage, float Roulis);
	UFUNCTION(BlueprintCallable, Category = "Dialogue|Essais")
	FString SceneResume() const;
	UFUNCTION(BlueprintPure, Category = "Dialogue|Essais")
	bool SceneEstPrete() const;

	/** Dialogue écrit à choix (Data/recit, tools/ecrit_recit.py) avec cet acteur ; Id vide : la conversation qui lui revient. Aucun modèle de langage. */
	UFUNCTION(BlueprintCallable, Category = "Dialogue|Récit")
	bool OuvrirRecit(AActor* Acteur, const FString& Id);
	/** Essais : passe la réplique ou valide un choix (0, 1, 2…) ; état lisible. */
	UFUNCTION(BlueprintCallable, Category = "Dialogue|Récit")
	void RecitPasser();
	UFUNCTION(BlueprintCallable, Category = "Dialogue|Récit")
	void RecitChoisir(int32 i);
	UFUNCTION(BlueprintPure, Category = "Dialogue|Récit")
	FString RecitEtat() const;
	/** Pour le greffon VCHistoire : souvenirs d'une partie (fichier vide : ceux de la balade) et conversations menées jusqu'au bout. */
	void RecitFichierSouvenirs(const FString& Fichier);
	/** Conversations d'une histoire, nommées « <Prefixe><conversation> ». */
	void RecitCharger(const FString& Fichier, const FString& Prefixe);
	/** {féminin|masculin} et {nom}. */
	static FString RecitAccorder(const FString& T);
	void RecitOublier();
	bool RecitSouvenir(const FString& X) const;
	void RecitRetenir(const FString& X);
	int32 RecitTermines() const;
	FString RecitDernier() const;
	/** Essais : la réplique ou le choix en cours. */
	bool RecitEnChoix(int32& Nombre, int32& Selection) const;
	/** La caméra et les gestes passent au personnage du groupe qui parle (étiquette vc_qui). */
	void DonnerParole(const FString& Qui);
	/** La bouche de celui qui parle suit le son (volume 30 fois par seconde). */
	void DonnerLevres(const FString& Qui, const TArray<float>& Env);
	/** Pour VCRecit et sa fenêtre. */
	FVCRecit* GetRecit() const { return Recit.Get(); }
	void JouerReplique(bool bCamille, const FString& Texte, const FString& Emotion, const FString& Geste);
	void SurChoix(bool bOuvert);

	UPROPERTY(BlueprintAssignable, Category = "Dialogue") FVCDialogueSurOuverture SurOuverture;
	UPROPERTY(BlueprintAssignable, Category = "Dialogue") FVCDialogueSurTour SurTour;
	UPROPERTY(BlueprintAssignable, Category = "Dialogue") FVCDialogueSurFermeture SurFermeture;
	UPROPERTY(BlueprintAssignable, Category = "Dialogue") FVCDialogueSurErreur SurErreur;
	UPROPERTY(BlueprintAssignable, Category = "Dialogue") FVCDialogueSurAmbiance SurAmbiance;
	/** Pour la scène : baisse (ou rend) l'ambiance. */
	void DiffuserAmbiance(float Gain) { SurAmbiance.Broadcast(Gain); }

	/** Pour l'interface. */
	bool AfficherInvite() const;
	/** Appelé par le menu (VCMenu) : cache « E Parler » tant qu'il est à l'écran ou pendant un trajet. */
	void MasquerInvite(bool bMasquer) { bInviteMasquee = bMasquer; }
	FString TexteAffiche() const;
	FString GesteAffiche() const;
	FString StatutAffiche() const;
	/** Ligne validée par Entrée : vrai si elle est prise (sinon elle reste dans le champ, p. ex. pendant un calcul). */
	bool Saisie(const FString& Texte);

private:
	bool Tick(float Dt);
	void Installer();
	bool OuvrirConversation(AActor* Acteur, const FString& IdPersonnage);
	void Erreur(const FString& Message);
	void ArreterInterlocuteur(AActor* Acteur, const FString& Activite);
	/** Traite une réponse (moteur ou essai) : état, scène, diffusion. */
	void AppliquerTour(const FVCDialogueTour& Tour);
	void RelacherInterlocuteur();
	void ModeSaisie(bool bActif);
	APawn* Promeneur() const;
	FString DossierPartie() const;
	float Nuit() const;
	void ChargerVille();
	/** Lit le texte partiel du moteur (fil du jeu, 12 fois par seconde pendant un calcul) et l'affiche. */
	void LirePartiel();

	/** Exécuté par le fil de travail, dans l'ordre (rien d'autre ne touche à la bibliothèque, au cerveau ni aux conversations). */
	void Envoyer(TUniqueFunction<void()> Travail);
	/** Prépare la bibliothèque et le modèle (dans le fil) ; faux et message si impossible. */
	bool PreparerDansFil(FString& Message);

	TSharedPtr<FVCDialogueDll> Dll;
	TSharedPtr<FVCDialogueFil> Fil;
	TSharedPtr<SVCDialogueFenetre> Fenetre;
	TWeakObjectPtr<AVCDialogueTouches> Touches;
	FTSTicker::FDelegateHandle Ticker;

	// Seulement dans le fil de travail.
	void* Cerveau = nullptr;
	void* Conv = nullptr;

	// Fil du jeu.
	EVCDialogueEtat Etat = EVCDialogueEtat::Libre;
	bool bArretEnCours = false;
	double TempsPartiel = 0.0;
	double TempsDire = 0.0;
	double TempsPremierMot = -1.0;
	double DelaiPremierMotMesure = -1.0;
	uint64 VersionPartiel = 0;
	int32 GenerationPartielle = 0;
	std::atomic<int32> TravauxEnCours{0};
	bool bModeleCharge = false;
	float DureeChargement = 0.f;
	FString NomAffiche, FicheJson, DerniereReplique, DerniereErreur, Sauvegarde, IdConversation, MemoireFermeture;
	FVCDialogueTour DernierTour;
	FString TextePartiel;
	int32 NombreDeTours = 0;
	int32 NombreDeFermetures = 0;
	std::atomic<int32> Generation{0};
	double TempsAdieu = 0.0;
	double TempsMessage = 0.0;
	FString Message;
	FString JourForce, HeureForcee;
	int32 JourDeJeuForce = 0;
	TArray<FString> Indices_;

	TSharedPtr<FVCScene> Scene;
	TSharedPtr<FVCRecit> Recit;
	TSharedPtr<SVCRecitFenetre> RecitFenetre;
	bool bRecit = false;
	bool bClavierBloque = false;
	bool bInviteMasquee = false;
	bool bEssai = false;
	float DelaiEssai = 4.f;
	TArray<FVCDialogueTour> ToursEssai;
	TWeakObjectPtr<AActor> Interlocuteur;
	struct FArret { TWeakObjectPtr<AActor> Acteur; bool bTick = true; bool bTourne = false; bool bActeurTourne = false; FRotator Rotation; };
	TArray<FArret> EtatsArret;

	TArray<TWeakObjectPtr<AActor>> Etiquetes;
	double TempsEtiquetes = -100.0;
	TWeakObjectPtr<UWorld> MondeEtiquetes;
	TWeakObjectPtr<AActor> Proche;
	double TempsProche = 0.0;

	bool bVilleChargee = false;
	struct FRue { FString Nom; TArray<FVector2D> Points; };
	TArray<FRue> Rues;
	struct FLieu { FString Nom; FVector2D Pos; float Rayon; };
	TArray<FLieu> Lieux;
};
