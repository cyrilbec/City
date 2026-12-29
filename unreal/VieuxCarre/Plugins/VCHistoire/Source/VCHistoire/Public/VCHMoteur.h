// Cœur du moteur d'histoire : pur C++, sans acteur ni rendu. Lit Data/histoire/partie.json (tools/histoire_export.py) et le fait vivre image par image.
// Ordre d'évaluation, sens des signaux : docs/histoire/dernieres_peaux/P2_IMPLEMENTATION.md, 2.2 à 2.5.
// Le monde (Unreal, ou le monde factice des tests) n'est vu qu'à travers IVCHMonde. Places en mètres de la carte (x est, y nord), caps en degrés (0 est, 90 nord).
#pragma once

#include "CoreMinimal.h"

class FJsonObject;

enum class EVCHSignal : uint8 { Distance, Arrivee, Zone, ArmeLevee, Tir, Coup, Geste, Choix, Replique, Etat, Mort, Attente, Issue, Partis, Drapeau, Regard, FinDe, Un, Tous, DebutDePartie, Chez, Rapproche };
enum class EVCHAction : uint8 { Marcher, Prendre, Poser, Regarder, Frapper, Tirer, Nombre };
enum class EVCHMode : uint8 { Appui, Maintien, MaintienRelache, Continu };

struct FVCHSignal
{
	EVCHSignal Sorte = EVCHSignal::Un;
	FName Qui, Cible, Point, Nom, Chez;          // Nom : zone, geste, choix, réplique, état, drapeau, nœud ou objet
	bool bInverse = false, bPlus = false;
	float M = 0.f;                               // mètres, ou secondes pour « attente »
	int32 Fois = 0;
	TArray<FName> Issues;
	TArray<FVCHSignal> De;
};

struct FVCHCondition
{
	enum class ESorte : uint8 { Toujours, Var, Vivant, Mort, Fait, PasFait, Sait, Tous, Un, Non } Sorte = ESorte::Toujours;
	FName Nom, Quoi;
	TArray<FString> Valeurs;
	TArray<FVCHCondition> De;
};

struct FVCHEffet
{
	enum class ESorte : uint8 { Ecrit, Ajoute, Tue, Apprend, Objet } Sorte = ESorte::Ecrit;
	FName Nom, Quoi, Chez;
	FString Valeur;
	double De = 0.0;
	FVCHCondition Si;
};

struct FVCHGeste
{
	FName Id, Point, Acteur, Objet, Apres, Montre, Place, Posture, Devient;
	TArray<FName> Pieges;                        // états de piège auxquels il s'applique
	EVCHAction Action = EVCHAction::Prendre;
	EVCHMode Mode = EVCHMode::Appui;
	float Portee = 1.8f, Duree = 0.f, SansCourse = 0.f;
	int32 FoisMax = 0;
	bool bAuto = false, bEnMarchant = false, bSansInvite = false, bImmobile = false, bSignal = false;
	FVCHSignal Signal;
	FVCHCondition Si;
	TArray<FVCHEffet> Effets;
	bool SansLieu() const { return Point.IsNone() && Acteur.IsNone() && Objet.IsNone() && !Pieges.Num(); }
};

struct FVCHParole { FName Id, Qui; FString Texte; bool bUneFois = false, bSignal = false; FVCHSignal Signal; FVCHCondition Si; };
struct FVCHPas { FName Id, Pose, Joue, Tait, Posture; FVCHSignal Quand; TArray<FName> Paroles, Lances; };
struct FVCHIssue { FName Id; bool bSignal = false; FVCHSignal Signal; TArray<FVCHEffet> Effets; };

struct FVCHReprise
{
	FName Point, Posture = TEXT("debout"), Moment;
	bool bXY = false;
	FVector2D XY = FVector2D::ZeroVector;
	float Cap = 0.f;
	TArray<FName> Drapeaux, Dites;
	TMap<FName, int32> Gestes;
	TMap<FName, FName> Etats, Places;
};

struct FVCHEtape
{
	FName Id, Fin, IssueDefaut;
	FString Titre, Objectif;
	float Heure = 9.f, Vent = 0.f;
	bool bViolente = false;
	FVCHSignal Declencheur;
	TArray<FVCHCondition> Conditions;
	TArray<FVCHPas> Pas;
	TArray<FVCHGeste> Gestes;
	TArray<FVCHParole> Paroles;
	TArray<FVCHIssue> Issues;
	TArray<FVCHEffet> EffetsFin;
	TArray<FName> Lances, Faits;
	FVCHReprise Reprise;
};

struct FVCHQuete { FName Id; FString Titre; TArray<FVCHCondition> Conditions; TArray<FVCHEtape> Etapes; };

struct FVCHChoix { FName Id, Vers, Issue; FString Texte; bool bSignal = false, bFait = false; FVCHSignal Signal, Fait; };
struct FVCHReplique
{
	FName Id, Qui, Defaut;
	FString Texte;
	float Duree = 2.f, Delai = 0.f;
	bool bSignal = false, bGarde = false, bOffre = false;
	FVCHSignal Signal, Garde, Offre;
	FVCHCondition Si;
	TArray<FName> Vers;
	TArray<FVCHChoix> Choix;
};

struct FVCHAgit
{
	FName Sorte, Point, Cible, Regarde, Posture, Chemin, Arme, Ouvre;
	float Vitesse = 1.2f, Distance = 0.f, Portee = 3.f;
	FVector2D Place = FVector2D::ZeroVector, Decal = FVector2D::ZeroVector;
};
struct FVCHPassage { FName Etat; FVCHSignal Signal; };
struct FVCHEtatActeur { FName Id; FVCHAgit Agit; TArray<FVCHPassage> Passages; };
struct FVCHRole { FName Qui; TArray<FVCHEtatActeur> Etats; int32 Index(FName E) const { return Etats.IndexOfByPredicate([E](const FVCHEtatActeur& X) { return X.Id == E; }); } };

struct FVCHRegle { FName Id, Quand, Issue, Lance; bool bSignal = false; FVCHSignal Signal; FVCHCondition Si; TArray<FVCHEffet> Alors; };
struct FVCHPlan
{
	int32 N = 0;
	float Duree = 3.f, Delai = 0.6f, Focale = 35.f;
	FVCHCondition Si;
	TArray<FName> Repliques;
	FVector Pos = FVector::ZeroVector, Vise = FVector::ZeroVector, PosFin = FVector::ZeroVector, ViseFin = FVector::ZeroVector;
};
struct FVCHMarque { FName Qui, Posture; FVector Pos = FVector::ZeroVector; TArray<int32> Plans; FVCHCondition Si; };
struct FVCHCap { FName Qui; float Cap = 0.f; TArray<int32> Plans; };

struct FVCHMoment
{
	enum class ESorte : uint8 { Dialogue, Comportement, Script, Sequence } Sorte = ESorte::Dialogue;
	FName Id;
	TArray<FVCHCondition> Conditions;
	// dialogue
	bool bFilme = false;
	TArray<FName> Debut;
	TArray<FVCHReplique> Repliques;
	// comportement
	TArray<FVCHRole> Roles;
	// script
	TMap<FName, FVCHSignal> Declencheurs;
	TArray<FVCHRegle> Regles;
	TArray<FName> OrdreIssues;
	// séquence filmée
	FName Dialogue, OriginePoint;
	FVector2D Origine = FVector2D::ZeroVector;
	TArray<FVCHPlan> Plans;
	TArray<FVCHMarque> Marques;
	TArray<FVCHCap> Caps;
	const FVCHReplique* Replique(FName R) const { return Repliques.FindByPredicate([R](const FVCHReplique& X) { return X.Id == R; }); }
};

struct FVCHPiege { FVector2D XY = FVector2D::ZeroVector; int32 N = 0; FName Etat; FString Prise, Niche; };
struct FVCHObjet { FString Etat, Texte; FName Chez; bool bXY = false; FVector2D XY = FVector2D::ZeroVector; };
struct FVCHBatiment { FName Id; FBox2D Boite = FBox2D(ForceInit); TArray<FVector2D> Chaine; };
struct FVCHSortie { FName Quete, Batiment, Drapeau; TArray<FName> Objets; };
struct FVCHFiche { FName Id, Corps, XY, Regarde, Posture = TEXT("debout"), Arme, Etape; float Taille = 1.f, Cap = 0.f; bool bCap = false, bFrappable = false, bTuque = false; FLinearColor Couleur = FLinearColor::Gray; };
struct FVCHPresence { FName Etape; TArray<FName> Faits, Morts, Acteurs; };

/** Tout ce que l'export a écrit ; ne change plus après la lecture. */
struct VCHISTOIRE_API FVCHPartie
{
	FName Heros;
	TMap<FName, float> Reglages;
	TMap<FName, FString> Defauts, Noms, Textes;
	TSet<FName> Sauvegardees;
	TMap<FName, FVCHObjet> Objets;
	TMap<FName, FVector2D> Points;
	TMap<FName, TArray<FVector2D>> Contours, Chemins;
	TArray<FVCHPiege> Pieges;
	TArray<FVCHBatiment> Batiments;
	TArray<FVCHSortie> Sorties;
	TArray<FVCHFiche> Acteurs;
	TArray<FVCHPresence> Presences;
	TArray<FVCHQuete> Quetes;
	TMap<FName, FVCHMoment> Moments;
	TMap<FName, TArray<FVCHEffet>> MortsHorsScript;
	TArray<FVCHEffet> Violence;
	TSet<FName> Muets;
	FBox2D Monde = FBox2D(ForceInit);
	FName PoleBorne, CourZone, CourQuete;        // PoleBorne : texte dit au bord du monde
	float CourMarge = 8.f;
	FVector2D Obstacle = FVector2D::ZeroVector;
	float RayonObstacle = 0.f;
	FName TraineauDepart, TraineauVers, Meneur;
	float TraineauMarche = 6.f, TraineauHalte = 16.f;
	FString FinProvisoire;
	FVector2D CCarte = FVector2D::ZeroVector, CVille = FVector2D::ZeroVector;
	double Theta = 0.0;

	bool Lire(const FString& Json, FString& Erreur);
	float Regle(FName N, float Defaut = 0.f) const { const float* V = Reglages.Find(N); return V ? *V : Defaut; }
	/** Mètres de la carte -> centimètres d'Unreal (x, y) ; et l'inverse. */
	FVector2D Ue(const FVector2D& P) const;
	FVector2D Carte(const FVector2D& Cm) const;
	float LacetUe(float Cap) const;
};

VCHISTOIRE_API bool VCHLireSignal(const TSharedPtr<FJsonObject>& O, FVCHSignal& S);

/** Ce que le joueur tient et presse pendant une image. */
struct FVCHEntree
{
	bool bAvant = false, bCourt = false, bViseur = false, bTire = false, bRecharge = false, bDemande = false;
	bool Appui[int32(EVCHAction::Nombre)] = {};
	bool Tenu[int32(EVCHAction::Nombre)] = {};
	int32 Choix = INDEX_NONE;                    // ligne choisie parmi celles qui sont affichées
};

class IVCHMonde
{
public:
	virtual ~IVCHMonde() = default;
	virtual FVector2D Heros() const = 0;
	virtual void PlacerHeros(const FVector2D& XY, float Cap) = 0;
	/** L'appareil regarde ce point à moins de Deg degrés. bVoit : rien d'opaque entre les deux. */
	virtual bool Regarde(const FVector2D& XY, float Deg, bool bVoit) const = 0;
	/** L'arme est pointée sur le buste de cet acteur à moins de Deg degrés, rien d'opaque entre. */
	virtual bool Vise(FName Acteur, float Deg) const = 0;
	/** La balle part : l'acteur touché, ou rien. */
	virtual FName Tirer(float DispersionDeg, float PorteeM) = 0;
	virtual void Son(FName Id, const FVector2D& XY) {}
	virtual void Enregistrer(const FString& Json) {}
	virtual void Journal(const FString& Ligne) {}
};

struct FVCHActeur
{
	const FVCHFiche* Fiche = nullptr;
	FVector2D XY = FVector2D::ZeroVector;
	float Cap = 0.f, Vitesse = 0.f;
	FName Posture;
	bool bPresent = false, bFilm = false, bSuit = false;
	double TerreJusqua = -1.0, PerduDepuis = -1.0;
	TArray<FVector2D> Route;
	// automate
	const FVCHRole* Role = nullptr;
	int32 Etat = INDEX_NONE;
	double T0 = 0.0;
	bool bActe = false;                          // l'acte unique de l'état (tir, coup) est fait
	int32 Coups = 0;                             // coups de feu d'Abel à l'entrée de l'état
	FVector2D HerosAlors = FVector2D::ZeroVector;
};

/** Ce qui se retrouve en rechargeant (sys.sauvegarde). */
struct FVCHEtat
{
	TMap<FName, FString> Vars;
	TSet<FName> Morts, Faits;
	TSet<FString> Savoirs;                       // « qui:quoi »
	TMap<FName, FVCHObjet> Objets;
	TArray<FName> Pieges;
	TArray<FString> Ceinture;
	int32 Chargees = 6, Reserve = 14;
	FVector2D Traineau = FVector2D::ZeroVector;
	bool bTraineauParti = false;
	FName Quete;
	TArray<FName> Commencees;                    // étapes ouvertes de la quête en cours
	TMap<FName, int32> Comptes;
	TSet<FName> PasFaits, Dites, IssuesPrises;
};

struct FVCHFilm { const FVCHMoment* M = nullptr; TArray<const FVCHPlan*> Plans; TArray<const FVCHMarque*> Marques; int32 I = 0; double T0 = 0.0, Debut = 0.0; bool bOuvertIci = false; };

struct FVCHDialogue
{
	const FVCHMoment* M = nullptr;
	const FVCHReplique* R = nullptr;             // en cours : dite, ou en attente d'un choix
	bool bChoix = false, bFini = false, bDite = false;
	double T0 = 0.0, TChoix = 0.0;
	float DistChoix = 0.f;
	TArray<FName> Suite, Dues;
	TSet<FName> Armees;
};

class VCHISTOIRE_API FVCHMoteur
{
public:
	FVCHMoteur(const FVCHPartie& P, IVCHMonde& M);

	void Neuve();
	/** Départ direct à une étape : tout ce qui précède est tenu pour fait. */
	bool Depart(FName Etape);
	FString Ecrire() const;
	bool Lire(const FString& Json);
	void Avancer(float Dt, const FVCHEntree& E);

	// ---- lus par le monde et l'écran
	const FVCHPartie& Donnees() const { return P; }
	FVCHEtat S;
	double T = 0.0;
	TArray<FVCHActeur> Acteurs;
	FName Posture = TEXT("debout");
	FString Phrase() const;
	const FVCHEtape* Courante() const;
	bool EnFilm() const { return Film.M != nullptr; }
	bool Fini() const { return bFini; }
	FName VoixQui;
	FString VoixTexte;
	TArray<FString> ChoixAffiches;
	TArray<FName> ChoixIds;
	const FVCHGeste* Invite = nullptr;
	FVector2D InviteXY = FVector2D::ZeroVector;
	const FVCHGeste* GesteEnCours() const { return EnCours; }
	bool AuClaquement() const;
	FString Lettre;
	float Fondu = 0.f;                           // blanc de la chute
	bool bPorteOuverte = false, bTraineauVisible = false, bTraineauRoule = false;
	float CapTraineau = 20.f;
	TSet<FName> Airs;                            // sons continus demandés par les pas (joue, tait)
	bool bArmeLevee = false;
	bool FilmVue(FVector2D& Origine, FVector& Pos, FVector& Vise, float& Focale, float& Alpha, int32& Plan) const;
	/** Vitesse du héros en m/s, selon le lieu, les raquettes et la quête ; 0 s'il ne peut pas marcher. */
	float VitesseHeros(bool bCourt) const;
	/** Le pas de De à Vers est-il permis ? (porte, cour, eau, bord du monde) */
	bool Permis(const FVector2D& De, const FVector2D& Vers);

	bool Vrai(const FVCHSignal& Sg, double T0 = 0.0, float Ref = 0.f);
	bool Vrai(const FVCHCondition& C) const;
	bool Vrai(const TArray<FVCHCondition>& L) const { for (const FVCHCondition& C : L) { if (!Vrai(C)) return false; } return true; }
	void Appliquer(const TArray<FVCHEffet>& L);
	bool Position(FName Qui, FVector2D& XY) const;
	const FVCHGeste* Geste(FName Id) const;
	bool LieuDuGeste(FName Id, FVector2D& XY, float& Portee) const;
	TArray<FVector2D> Route(const FVector2D& De, const FVector2D& Vers) const;
	FName EtatDe(FName Qui) const;
	FName IssueAtteinte() const { return Ordre.IsValidIndex(Rang) ? Ordre[Rang] : NAME_None; }
	FVCHActeur* Acteur(FName Qui) { return Acteurs.FindByPredicate([Qui](const FVCHActeur& A) { return A.Fiche->Id == Qui; }); }
	const FVCHActeur* Acteur(FName Qui) const { return Acteurs.FindByPredicate([Qui](const FVCHActeur& A) { return A.Fiche->Id == Qui; }); }
	bool Chez(FName Objet, FName Qui) const { const FVCHObjet* O = S.Objets.Find(Objet); return O && O->Chez == Qui; }
	bool Drapeau(FName D) const { return Drapeaux.Contains(D); }
	bool Dedans(const FVector2D& XY, FName Contour) const;
	const FVCHBatiment* Batiment(const FVector2D& XY) const;

	// ---- pour les tests
	void Evenement(EVCHSignal Sorte, FName Qui, FName Nom, FName Cible = NAME_None) { Prochains.Add({ Sorte, Qui, Nom, Cible }); }
	void PoserDrapeau(FName D) { Drapeaux.Add(D); }
	void Lancer(FName Moment);
	bool Tuer(FName Qui);
	void MettreEtat(FName Qui, FName Etat);
	void Monter(FName Issue);
	int32 Chutes = 0;

private:
	struct FEvt { EVCHSignal Sorte; FName Qui, Nom, Cible; };

	void Vider();
	void Placer(const FVCHEtape& E, bool bAuPoint);
	void Reprendre();
	void Sauver();
	void OuvrirQuete(int32 Q);
	void Commencer(const FVCHEtape& E, bool bEnregistre);
	const FVCHQuete* Quete() const;
	const FVCHEtape* Etape(FName Id) const;
	void Entrees(const FVCHEntree& E);
	bool Disponible(const FVCHGeste& G, FVector2D& XY, int32& Piege, float& D);
	void Reussir(const FVCHGeste& G, int32 Piege);
	void Rater(const FVCHGeste& G, int32 Piege);
	void Tirs(const FVCHEntree& E);
	void Script();
	void Automates();
	void Dialogues(const FVCHEntree& E);
	void Dialogue(FVCHDialogue& D, const FVCHEntree& E);
	bool Jouable(const FVCHDialogue& D, const FVCHReplique& R);
	void Dire(FVCHDialogue& D, const FVCHReplique& R);
	void Suivre(FVCHDialogue& D, const TArray<FName>& Vers);
	void Prendre(FVCHDialogue& D, const FVCHChoix& C);
	bool DansLePlan(FName R) const;
	void Paroles();
	void Filmer();
	void Plan();
	void LesPas();
	void Fins();
	void Presences();
	void Bouger(float Dt);
	bool Marcher(FVCHActeur& A, const FVector2D& Vers, float V, float Arret, float Dt);
	void Tourner(FVCHActeur& A, FName Vers, float Dt);
	FVector2D LePoint(FName N) const;
	void Entrer(FVCHActeur& A, int32 Etat);
	bool Emmene() const;
	void Noter(const FString& L) { Monde.Journal(L); }

	const FVCHPartie& P;
	IVCHMonde& Monde;
	TSet<FName> Drapeaux;
	TArray<FEvt> Evts, Prochains;
	TMap<FName, FName> Photo;
	TMap<FName, double> TEtapes, Regards;
	TArray<FName> Ordre;
	int32 Rang = INDEX_NONE;
	const FVCHMoment* ScriptM = nullptr;
	double TScript = -1.0;
	TMap<FName, bool> ReglesAvant;
	TArray<FVCHDialogue> Dialogs;
	FVCHFilm Film;
	// voix des paroles
	TArray<const FVCHParole*> File;
	const FVCHParole* EnVoix = nullptr;
	double FinVoix = 0.0;
	FString Borne;
	double FinBorne = -1.0;
	// gestes
	const FVCHGeste* EnCours = nullptr;
	int32 PiegeEnCours = INDEX_NONE;
	double TGeste = 0.0, Verrou = 0.0, SansCourse = 0.0;
	bool bReussi = false, bMarcheRelachee = true, bClaque = false;
	// armes
	double ProchainTir = 0.0, ProchainCoup = 0.0, TRecharge = -1.0, ArmeSlighPrete = 0.0;
	int32 CoupsDeFeu = 0;
	bool bFusilVide = false;
	FVector2D HerosAvant = FVector2D::ZeroVector;
	float VitesseReelle = 0.f;
	double TChute = -1.0;
	bool bRepris = false, bFini = false;
	FString Dernier;
	double PhaseTraineau = 0.0;
};

/** Joue un scénario (écrits par tools/histoire_essais/scenarios.py) : le même dans le monde factice et dans Unreal. */
class VCHISTOIRE_API FVCHPilote
{
public:
	bool Lire(const FString& Json, FString& Erreur);
	/** Remplit les commandes ; vrai tant que le scénario n'est pas fini. */
	bool Avancer(FVCHMoteur& M, const FVector2D& H, float Dt, FVCHEntree& E);
	/** Écarts entre l'attendu et l'état ; vide si tout est bon. */
	TArray<FString> Verifier(const FVCHMoteur& M) const;
	FString Action() const;

	FString Nom, Raison;                         // Raison : pourquoi il a renoncé
	FName Depart;
	bool bVers = false;                          // marcher vers ce point
	FVector2D Vers = FVector2D::ZeroVector;
	FName Cible;                                 // acteur visé ou regardé
	bool bACote = false;                         // viser à côté de lui
	bool bRegard = false;                        // regarder ce point
	FVector2D RegardXY = FVector2D::ZeroVector;
	TArray<FString> Images;                      // captures demandées depuis la dernière image
	TArray<FString> Echecs;                      // contrôles faits en route

private:
	bool Aller(FVCHMoteur& M, const FVector2D& H, const FVector2D& But, float Arret, FVCHEntree& E);
	void Suivant();
	TArray<TSharedPtr<FJsonObject>> Actions;
	TSharedPtr<FJsonObject> Attendu;
	int32 I = 0;
	double T0 = -1.0, TTenu = -1.0, TLache = -1.0;
	float Ecoule = 0.f;
	int32 Compte0 = -1, Fait = 0;
	bool bAppuye = false;
	TArray<FVector2D> Route;
	bool bRoute = false, bMarchait = false;
};
