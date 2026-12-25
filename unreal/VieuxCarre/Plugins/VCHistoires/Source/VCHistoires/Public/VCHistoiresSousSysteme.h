// Moteur des histoires (docs/HISTOIRES.md) : charge Data/histoires/*/histoire.json, joue les étapes, sauvegarde, découverte, carnet (J).
// Il ne connaît aucun type d'objectif (voir VCObjectif.h).
#pragma once

#include "CoreMinimal.h"
#include "Containers/Ticker.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "VCJeu.h"
#include "VCHistoiresSousSysteme.generated.h"

class FVCMonde;
class FVCObjectif;
class ACameraActor;



UCLASS(NotPlaceable, Transient)
class AVCHistoireTouches : public AActor
{
	GENERATED_BODY()
public:
	AVCHistoireTouches();
	void Brancher(APlayerController* PC, class UVCHistoiresSousSysteme* S);
	TWeakObjectPtr<APlayerController> Controleur;
private:
	void SurCarnet();
	void SurPasser();
	TWeakObjectPtr<class UVCHistoiresSousSysteme> Sous;
};

struct FVCHistoire
{
	FString Id, Titre, Resume, Niveau, Duree, Genres, Dossier;
	TSharedPtr<FJsonObject> O;
	TSharedPtr<FJsonObject> Etape(const FString& E) const;
};

struct FVCPartie
{
	FString Etat, Etape;              // « en_cours » ou « finie »
	TArray<FString> Fins;
	FVector Joueur = FVector::ZeroVector;
	float Cap = 0.f;
	// dernier acte commencé : de quoi le reprendre
	int32 Acte = 0;
	FString ActeEtape;
	FVector ActeJoueur = FVector::ZeroVector;
	float ActeCap = 0.f;
	TArray<FString> ActeSouvenirs;
};

/** Ce que montre l'écran (lu par VCEcran.cpp). */
struct FVCEcranDonnees
{
	FString Titre, Objectif, Detail, Invite, Qui, Replique, Toast, JaugeNom, CartonTitre, CartonTexte, FicheTitre, FicheTexte, FicheImage;
	float RepliqueT = 0.f, RepliqueDuree = 0.f, ToastT = 100.f, Jauge = -1.f, Bandes = 0.f, Voile = 0.f, CartonT = 0.f, CartonDuree = 0.f, TitreT = 100.f;
	bool bBandes = false, bCinema = false, bPasser = false, bFiche = false, bCache = false;
};

UCLASS()
class VCHISTOIRES_API UVCHistoiresSousSysteme : public UGameInstanceSubsystem, public FVCJeu
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

	// ---- carnet et touches
	void BasculerCarnet();
	bool CarnetOuvert() const;
	void FermerCarnet();
	/** Action principale sur une histoire du carnet (commencer, reprendre, rejouer). */
	void Choisir(int32 i);
	void Abandonner(int32 i);
	/** Carnet : reprendre au début du dernier acte, avec les choix qu'on avait à ce moment-là. */
	void ReprendreActe(int32 i);
	/** « Acte 2 sur 5 — titre », ou vide. */
	FString ActeDe(const FVCHistoire& H) const;
	const TArray<FVCHistoire>& Histoires() const { return Liste; }
	/** « à faire », « en cours », « terminée ». */
	FString EtatDe(const FVCHistoire& H) const;
	bool EstSuivie(const FVCHistoire& H) const;
	FString NiveauCourant() const;
	static FString NomNiveau(const FString& N);
	bool ToucheAction(UWorld* W);
	bool RetientAction(UWorld* W) const;
	void TouchePasser();
	const FVCEcranDonnees& Donnees() const { return E; }
	struct FSlateBrush* Image(const FString& Fichier);

	// ---- FVCJeu
	virtual UWorld* Monde() const override;
	virtual ACharacter* Joueur() const override;
	virtual APlayerController* Controleur() const override;
	virtual FVector PosJoueur() const override;
	virtual bool Homme() const override;
	virtual FVCActeur* Acteur(const FString& Id) override;
	virtual bool Point(const TSharedPtr<FJsonValue>& V, FVector& P) override;
	virtual TArray<FVector> Chemin(const TSharedPtr<FJsonObject>& O, const TCHAR* Cle) override;
	virtual void Sol(FVector& P) const override;
	virtual void Marcher(const FString& Id, const TArray<FVector>& Points, float Vitesse) override;
	virtual void Halte(const FString& Id) override;
	virtual void Placer(const FString& Id, const FVector& P, float Cap) override;
	virtual void Animer(const FString& Id, const FString& Clip, float Fondu) override;
	virtual void Geste(const FString& Id, const FString& Clip, float Duree) override;
	virtual void Regarder(const FString& Id, const FString& Cible) override;
	virtual void Tourner(const FString& Id, const FString& Cible) override;
	virtual void Montrer(const FString& Id, bool bOui) override;
	virtual bool Voit(const FVector& De, const FVector& Vers) const override;
	virtual void Action(const TSharedPtr<FJsonObject>& A, bool bFin) override;
	virtual void Dire(const FString& Qui, const FString& Texte, float Duree, const FString& Voix) override;
	virtual void Notifier(const FString& Texte) override;
	virtual void Fiche(const FString& Image_, const FString& Titre, const FString& Texte) override;
	virtual bool FicheOuverte() const override { return E.bFiche; }
	virtual void FermerFiche() override { E.bFiche = false; }
	virtual void Jauge(float V, const FString& Nom) override { E.Jauge = V; E.JaugeNom = Nom; }
	virtual void Camera(const FVector& Position, const FVector& Cible_, float Champ, float Ouverture) override;
	virtual void CameraRendre(float Fondu) override;
	virtual void Lumiere(const FVector& Position, float Candelas) override;
	virtual void Expo(float EV) override;
	virtual bool ABord() const override;
	virtual bool Barque(FVector& P, float& Lacet) const override;
	virtual void Monter() override;
	virtual void PlacerBarque(const FVector& P, float Lacet) override;
	virtual void Fanal(float K) override;
	void TickBord();
	class UVCBayouSousSysteme* GetWorldBayou() const;
	virtual void Bandes(bool bOui) override { E.bBandes = bOui; }
	virtual void Cinema(bool bOui) override { E.bCinema = bOui; E.bPasser = bOui; if (!bOui) { Taire(); E.Replique.Reset(); } }
	void Taire();
	TWeakObjectPtr<class UAudioComponent> DernierSon, VoixDite;
	TWeakObjectPtr<AActor> Bouche;   // celui dont les lèvres suivent la réplique en cours
	virtual bool Parle() const override { return !E.Replique.IsEmpty() && E.RepliqueT < E.RepliqueDuree; }
	virtual void Carton(const FString& Titre, const FString& Texte, float Duree) override;
	virtual void Voile(float Noir_) override { E.Voile = Noir_; VitesseVoile = 0.f; }
	virtual float Noir() const override { return E.Voile; }
	virtual void Devoiler(float Duree) override { VitesseVoile = 1.f / FMath::Max(Duree, 0.05f); }
	virtual void Installation() override;
	virtual void Figer(bool bOui) override;
	virtual void SonA(const FString& Son, const FString& Id, float Volume, float Portee) override;
	virtual bool ToucheAppuyee(const FName& Touche) const override;
	virtual FString Accorder(const FString& T) const override;
	virtual void Retenir(const FString& X) override;
	virtual bool Souvenir(const FString& X) const override;
	virtual void Reussir(const FString& Issue) override { bReussi = true; IssueReussite = Issue; }
	virtual void Echouer(const FString& Raison) override { RaisonEchec = Raison; bEchec = true; }
	virtual bool Parler(const FString& Qui, const FString& Dialogue) override;
	virtual bool EnDialogue() const override;
	virtual bool DialogueFini(const FString& Dialogue) const override { return Finis.Contains(Dialogue); }
	virtual void Moment(const FString& M, const FString& Temps) override;
	virtual bool Nuit() const override;
	virtual class UVCInteractionSousSysteme* Interactions() const override;
	virtual void Porter(const FString& Id) override;
	virtual FString Porte() const override { return Porte_; }
	virtual void Finir(const FString& Titre, const FString& Texte, const FString& Fin) override;
	virtual bool EssaiAller(const FVector& P, float Dt, float Rayon, bool bCourir) override;
	virtual void EssaiPhoto(const FString& Nom) override;
	virtual bool EssaiRate() const override { return bEssaiRate; }

private:
	bool Tick(float Dt);
	void Charger();
	void Lire();
	void Ecrire() const;
	FString DossierPartie() const;
	void NouveauMonde(UWorld* W);
	void Installer(UWorld* W);
	void Demarrer(int32 i, bool bDuDebut, bool bRejoindre);
	void Entrer(const FString& Etape, bool bRejouee = false);
	void Quitter(bool bRetirerActeurs);
	void SuiteEtape();
	void Echec(float Dt);
	TSharedPtr<FJsonObject> Presents(const FString& Etape, int32 Profondeur = 0) const;
	void Synchroniser(const TSharedPtr<FJsonObject>& P, bool bForcer);
	FVCActeur* Poser(const FString& Id, const TSharedPtr<FJsonObject>& Place, bool bForcer);
	TSharedPtr<FJsonObject> DefActeur(const FString& Id) const;
	virtual bool Condition(const TSharedPtr<FJsonObject>& C) const override;
	void Decouverte();
	void TickDialogue(float Dt);
	void TickActions(float Dt);
	void TickCarte();
	void Teleporter(const FVector& P, float Cap);
	void RejoindreSiBesoin(float Dt);
	void TickEssai(float Dt);
	void Journal(const FString& L);

	TArray<FVCHistoire> Liste;
	TMap<FString, FVCPartie> Parties;
	FString Suivie;
	TSharedPtr<FVCMonde> M;
	TSharedPtr<FVCObjectif> Obj;
	int32 Active = INDEX_NONE;
	FString IdEtape, IssueReussite, RaisonEchec, Porte_;
	bool bReussi = false, bEchec = false, bRejouee_ = false;
	float VitesseVoile = 0.f;
	float TEchec = -1.f, TEtape = 0.f;
	TMap<int32, FString> Decouvertes;      // histoires dont les personnages de découverte sont là
	int32 ProposeeDecouverte = INDEX_NONE;

	struct FAction { float T = 0.f; TSharedPtr<FJsonObject> A; };
	TArray<FAction> Actions;
	float TActions = 0.f;

	// conversations
	FString DialogueEnCours, DialogueQui;
	int32 TerminesAvant = 0;
	TSet<FString> Finis;
	bool bDialogueOuvert = false;

	FVCEcranDonnees E;
	TSharedPtr<class SWidget> Ecran;
	TSharedPtr<class SWidget> Carnet;
	TWeakObjectPtr<AVCHistoireTouches> Touches;
	TWeakObjectPtr<ACameraActor> Vue;
	TWeakObjectPtr<class UPointLightComponent> Appoint;
	float VitesseHeure = -1.f;                  // vitesse de l'heure du bayou mise de côté
	float HeureAvant = -1.f;                    // heure du bayou ou du Garden avant l'histoire
	bool bFige = false, bSouvenirsHistoire = false, bCharge = false;
	double Horloge = 0.0, DepuisMonde = 0.0;
	TWeakObjectPtr<UWorld> MondeConnu;
	FTSTicker::FDelegateHandle Ticker;
	TMap<FString, TSharedPtr<struct FSlateDynamicImageBrush>> Images;
	// voyage vers un autre niveau
	bool bARejoindre = false;
	FVector RejoindreP = FVector::ZeroVector;
	float RejoindreCap = 0.f;

	// essai scripté
	FString Dossier, EssaiId, JournalTexte;
	int32 EssaiReprises = 0;
	float EssaiTEtape = 0.f;
	float EssaiRecule = 0.f;
	int32 EssaiCoinces = 0;
	float MenuDans = -1.f;
	float ActeT = -1.f;                         // carton d'acte à l'écran : l'étape attend
	float TLimite = 0.f;                        // étape à temps limité
	bool bFigeActe = false, bActePhoto = false, bSilence = false, bEssaiRepris = false;
	bool bMort = false;                         // fin avec « menu » : noir et personnage caché jusqu'au menu
	FVector MortRetour = FVector::ZeroVector;
	float MortCap = 0.f;
	TSharedPtr<class FVCEffets> Effets;
	TArray<int32> EssaiChoix;
	int32 IChoix = 0, EssaiPhase = 0, EssaiNb = 0;
	bool bEssaiRate = false;
	float EssaiT = 0.f, EssaiTLigne = 0.f, EssaiBloque = 0.f;
	FString EssaiLigne, EssaiEtapeVue;
	bool bEssaiPhotoEtape = false, bEssaiPhotoDialogue = false;
	FVector EssaiAvant = FVector::ZeroVector;
	double SommeDt = 0.0, SommeGpu = 0.0, SommeJeu = 0.0;
	int32 NbImages = 0;
};
