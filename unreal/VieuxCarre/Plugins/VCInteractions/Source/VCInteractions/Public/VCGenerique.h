// Système d'animations générique (docs/ANIMATIONS_GENERIQUES.md), à l'essai : des fiches d'objets (famille de prise, points des mains et d'assise,
// qui peut), des gestes faits une fois par famille sur un corps de référence, et le reste calculé à l'exécution pour n'importe quel corps :
// place devant l'objet, report du geste, mains collées aux prises (VCBras : poignets bornés, doigts selon la prise), objet porté dans les mains,
// tenue superposée à la marche. Éteint par défaut : -VCGenerique, -VCGeneriqueEssai=<dossier> ou vc.generique 1. Rien du système actuel n'en dépend.
#pragma once

#include "Subsystems/WorldSubsystem.h"
#include "InputCoreTypes.h"
#include "VCCorps.h"
#include "VCBras.h"
#include "VCGenerique.generated.h"

class ACameraActor;
class UAnimSequence;
class USkeletalMesh;
class USkeletalMeshComponent;
class UStaticMeshComponent;
class UVCGesteAnim;
class FJsonObject;
class FJsonValue;
class UPointLightComponent;

/** Point de prise d'un objet, dans le repère de son maillage (cm). */
struct FVCGPrise
{
	FVector P = FVector::ZeroVector;
	int32 Forme = VCBras::Poing;
	FString Piece;                  // pièce mobile (ou os) que la main suit ; vide : l'objet
};

struct FVCGPiece
{
	FString Maillage, Parent;       // Parent : pièce qui porte celle-ci (le loquet sur le vantail)
	FVector Pivot = FVector::ZeroVector;
};

/** Mouvement d'une pièce, repris tel quel des animations d'objet de data/modeles/secteur_bayou.json. */
struct FVCGPiste
{
	FString Piece;
	bool bRotation = true;
	int32 Axe = 0;
	TArray<FVector2D> Cles;         // (s depuis le départ, degrés ou m)
};
struct FVCGAnim
{
	float Depart = 0.f;             // instant du geste où elle commence (s)
	TArray<FVCGPiste> Pistes;
};
/** Une prise tenue par une main pendant un geste d'usage. */
struct FVCGFenetre
{
	FString Prise;
	float T0 = 0.f, T1 = 99.f;
	int32 Forme = -1;               // -1 : celle de la fiche
};
/** Ce que fait une action : prise, portage, assise (le jeu les connaît) ; usage de l'objet à sa place ; usage de l'objet tenu ; lever ou
 *  baisser ce qu'on tient ; sans geste (l'objet bouge seul). */
enum class EVCGType : uint8 { Tenue, Usage, UsagePorte, Haut, Bas, SansGeste };

/** Coude, forme et place des mains pendant un geste d'usage, à cette image. */
struct FVCGMainUsage
{
	FVector Paume = FVector::ZeroVector;            // base du majeur voulue (monde) : la prise de l'objet réel, plus l'écart du geste de référence
	FVector Doigts = FVector::ForwardVector, Pouce = FVector::UpVector;
	float Tient = 0.f;
	int32 Forme = 0;
	bool bPiece = false;
	float Poids = -1.f;                             // poids propre de la main (la main qui porte) ; -1 : celui du geste
};

struct FVCGAction
{
	EVCGType Type = EVCGType::Tenue;
	FString Clip, Reference, Neutre, BoucleHaut;
	float Contact = 0.f, Leve = 0.f, Pose = 0.f, Lache = 0.f, Assis = 1.2f, Debout = 0.9f, Duree = 0.f;
	// Suit : l'objet suit la piste « objet » du geste ; SurPlace : enchaîné sans se replacer ; Garde : l'objet reste où le geste l'a mené
	bool bBoucle = false, bSuit = false, bSurPlace = false, bGarde = false;
	bool bSensFixe = false;          // une prise hors de l'axe (molette, queue de la nasse) : pas de demi-tour de l'objet
	TArray<FVCGFenetre> Mains[2];       // 0 gauche, 1 droite
	TArray<TPair<float, FString>> Ev;
};

struct FVCGFiche
{
	FString Famille, Maillage;
	TArray<TPair<FString, FVector>> Parties;           // maillages fixes posés avec l'objet, chacun à sa place (cm)
	FVector Origine = FVector::ZeroVector, Assise = FVector::ZeroVector;
	float Echelle = 1.f, Poids = 0.f;
	bool bRond = false, bTournant = false, bCouche = false, bFixe = false, bALEau = false;
	TArray<FString> Qui, Actions;
	TMap<FString, FVCGPrise> Prises;
	TMap<FString, FVCGPiece> Pieces;
	TMap<FString, FVCGAction> Gestes;   // gestes propres à l'objet, à la place de ceux de sa famille
	TMap<FString, FVCGAnim> Anims;      // action -> mouvement des pièces
	FString Reference;                  // fiche avec laquelle les gestes de cet objet ont été faits (vide : celle de la famille)
	FString F, R, RPorte;               // touches : « a|b » alterne, « a+b » enchaîne
	TMap<FString, FString> Libelles;
	TArray<TPair<FVCVolume, FString>> Volumes;      // plein de l'objet quand sa boîte ne suffit pas (volume, pièce qu'il suit)
	TSharedPtr<FJsonObject> Lumiere;
	TSharedPtr<FJsonValue> Routines;    // ce qu'un passant en fait de lui-même
};

struct FVCGFamille
{
	TArray<FString> Mains;          // « droite », « gauche »
	FString Reference;              // fiche de l'objet avec lequel les gestes de la famille ont été faits
	bool bCourse = false;
	TMap<FString, FVCGAction> Actions;
};

/** Ce qu'un geste de la famille dit, lu sur le corps de référence à l'instant du contact. */
struct FVCGRef
{
	FTransform Objet;               // repère composant de la source
	FVector Milieu = FVector::ZeroVector;           // milieu des prises
	FVector Decalage[2];            // base du majeur - prise, repère de l'objet
	FVector Doigts[2], Pouce[2];    // repère de l'objet
	bool bOk = false;
};

struct FVCGObjet
{
	FString Nom, Fiche;
	FTransform Monde;               // repère du maillage
	FTransform Pose0;
	TWeakObjectPtr<AActor> Acteur;
	TArray<TPair<FString, TWeakObjectPtr<UStaticMeshComponent>>> Pieces;
	TArray<TWeakObjectPtr<UStaticMeshComponent>> Maillages;
	int32 Porteur = INDEX_NONE;     // personnage qui s'en occupe
	TArray<FVCVolume> Volumes;      // le plein de l'objet (repère du maillage) : ce que le corps ne doit pas traverser
	TArray<FString> VolumePieces;   // pièce que suit chaque volume (vide : l'objet)
	FTransform Repos;               // sa place quand personne ne le manie (elle change quand on le pose ou le pousse)
	bool bPose = true;              // faux : penché, en attente du geste suivant
	bool bOuvert = false, bAllume = false, bCollision = false;
	FBox Boite = FBox(ForceInit);   // du maillage principal
	TMap<FString, FVector> Angles, Depl;            // état des pièces mobiles (repère des fiches : degrés, m)
	FString AnimSeule;              // action sans geste en cours (porte qui se referme)
	float TAnim = 0.f;
	TWeakObjectPtr<UPointLightComponent> Lumiere;
};

struct FVCNatif;

struct FVCGPerso
{
	TSharedPtr<FVCNatif> Natif, NatifMannequin;   // comparaison avec la voie native (VCNatif.h) : nuls en jeu
	FString Nom, Age = TEXT("adulte");
	bool bJoueur = false, bSeul = false;
	TWeakObjectPtr<AActor> Acteur;
	TWeakObjectPtr<USkeletalMeshComponent> Corps;       // affiché
	TWeakObjectPtr<USkeletalMeshComponent> Mannequin;   // joueur : mannequin du geste en cours
	TWeakObjectPtr<USkeletalMeshComponent> Source;      // corps de référence caché qui joue le geste
	TWeakObjectPtr<UAnimSequence> Marche, Course, Repos;
	float VMarche = 130.f, VCourse = 170.f;             // allure propre des clips du passant (cm/s), pour que les pieds ne glissent pas
	float K = 1.f;                  // taille : hauteur du bassin / celle de la référence
	// état
	enum class EEtat : uint8 { Libre, Aller, Tourner, Geste, Porte, Assis };
	EEtat Etat = EEtat::Libre;
	TArray<TArray<FString>> Ordres;                     // {verbe, cible, allure}
	TArray<FVector> Chemin;         // points de passage avant But, pour contourner les objets
	int32 Objet = INDEX_NONE;
	FString Action;
	float T = 0.f, TEtat = 0.f, Attente = 0.f;
	FVector But = FVector::ZeroVector;
	float Lacet = 0.f;
	FTransform Scene;               // repère composant de la source -> monde
	FVCGRef Ref;
	float Dz = 0.f;                 // prise réelle - prise du geste (cm), à la hauteur du corps
	FTransform Avant;               // objet au début d'une pose ou d'un portage
	FTransform AvantRel;            // le même par rapport au personnage : la tenue se raccorde sans rester en arrière quand il part
	FTransform Brut;                // place de l'objet d'après le geste, avant que Degager ne l'écarte du corps : les raccords partent d'elle
	float Allure = 0.f;
	float Portee[2] = { 0.f, 0.f };                     // bras tendu jusqu'à la base du majeur (cm)
	float LacetObjet = 0.f;                             // objet rond : son lacet par rapport au personnage, gardé tant qu'il le tient
	float Extra = 0.f;                                  // flexion ajoutée au geste pour que ce corps atteigne les prises (cm)
	float Tendu[2] = { 0.f, 0.f };                      // mesure : épaule - prise demandée, en part de la portée
	// épaisseur du corps (VCCorps)
	float Ecart = 0.f;                                  // objet porté écarté du corps (cm)
	float Haut = 0.f;                                   // et relevé (ou baissé) (cm)
	float Incline = 0.f, HautVise = 0.f, DegVise = 0.f;  // caisse basculée autour de ses prises (degrés)
	float Releve = 0.f;                                 // relevé de plus pour rester à portée des mains (cm)
	float Levee = 0.f;                                  // corps assis soulevé hors du siège (cm)
	bool bRobe = false;             // la robe touche l'environnement (allumé par ce système)
	FVector Degage = FVector::ZeroVector, LargeAvant = FVector::ZeroVector;   // devant un siège : sens « loin de lui », détour du demi-tour
	float Retrait = 0.f;                                // recul à la prise d'un corps plus avancé que celui du geste (cm)
	// gestes d'usage (VCGeneriqueUsage.cpp)
	FQuat Flip = FQuat::Identity;       // symétrie de l'objet employée : le maillage tel qu'on le voit = Flip puis sa place
	FTransform Neutre;                  // piste « objet » du geste quand l'objet est à sa place
	FVCGMainUsage MainU[2];
	bool bUsage = false, bSuite = false;
	int32 EvFait = 0;
	float Duree = 0.f;                  // durée d'un geste en boucle
	// objet tenu levé (lanterne)
	bool bHaut = false;
	float TLever = 0.f, THaut = 0.f;
	// mesures
	FVector Vise[2];                // consigne précédente, repère composant
	bool bVise[2] = { false, false };
};

UCLASS()
class VCINTERACTIONS_API UVCGeneriqueSousSysteme : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Deinitialize() override;
	/** Vrai si ce système a posé, à la place de l'ancien, l'objet du village de ce nom : VCObjets le retire alors. */
	static bool Remplace(const UWorld* W, const FString& Nom);
	/** Touche F (bAutre : R) pour le personnage joué ; vrai si elle est prise. */
	bool Touche(bool bAutre);
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UVCGeneriqueSousSysteme, STATGROUP_Tickables); }

private:
	bool Charger();
	bool CreerObjet(const TSharedPtr<FJsonObject>& R);
	void Robe(int32 k, bool bVoulu);
	void Suivre(int32 k, float Dt);
	void Degager(int32 k, FTransform& Obj, float Poids, float Dt, float Vertical = 1.f);
	void Penetration(int32 k);
	FString Penetrations;
	TArray<FString> APasser, Vues;  // essai : personnages à passer dans ce lancement, vues demandées (vide : toutes)
	int32 IPerso = 0;
	float Reprise = 0.f;            // essai : instant où le corps du joueur a fini de changer
	TSharedPtr<FJsonObject> Vue_(int32 v) const;
	int32 CreerPassant(const FString& Nom, const FVector& Ou, bool bSeul);
	int32 CreerJoueur(const FVector& Ou, bool bDeplacer = true);
	USkeletalMeshComponent* CreerSource();
	void Vider();
	void TickPerso(int32 k, float Dt);
	bool Commencer(int32 k, const FString& Verbe, int32 Objet);
	void Jouer(int32 k, const FString& Action);
	void Finir(int32 k);
	void Tracer(int32 k, const FVector& Depart, const FVector& But);
	bool LireRef(int32 k, const FString& Action);
	FTransform ObjetSource(const USkeletalMeshComponent* Source, const FVector& Origine) const;
	const FVCGAction* Act(const FVCGPerso& P, const FString& Action) const;
	UAnimSequence* Clip(const FVCGPerso& P, const FString& Action);
	float Lire(USkeletalMeshComponent* Source, UAnimSequence* S, float T) const;
	void Bras(int32 k, const FTransform& Obj, float Tient, float Poids, float Forme);
	void Porter(int32 k, float Dt);
	void Ramener(int32 k, FTransform& Obj, float Poids) const;
	void Mesurer(int32 k);
	void TickEssai(float Dt);
	void ChoisirPlan(int32 i, int32 v);
	double Sol(const FVector& Ou) const;

	// VCGeneriqueUsage.cpp : gestes d'usage, pièces, touches, village, autonomie
	bool CommencerUsage(int32 k, const FString& Verbe, int32 Objet);
	void TickUsage(int32 k, float Dt);
	void PoserPieces(FVCGObjet& O, const FVCGFiche& F);
	void AnimerPieces(FVCGObjet& O, const FVCGFiche& F, const FString& Action, float T);
	void Evenement(FVCGObjet& O, const FString& Nom);
	void SansGeste(FVCGObjet& O, const FString& Action);
	const FVCGFiche* FicheRef(const FVCGPerso& P, const FString& Action) const;
	void BrasUsage(int32 k, int32 c, struct FVCMain& H, const FTransform& Sc) const;
	void Jeu(float Dt);
	void Proposer();
	FString Invite() const;
	void Brancher(bool b);
	void Village();
	void Collisions();
	int32 Joueur() const;
	void Autonomie(int32 k);
	void EssaiTouches(const TSharedPtr<FJsonObject>& Plan_, float Avant);
	void SuivreObjets(float Dt);
	FVector PlaceDuPlan(const TSharedPtr<FJsonObject>& Plan_) const;
	/** Transformation (repère du maillage au repos -> du moment) d'une pièce mobile, parents compris. */
	static FTransform PieceT(const FVCGFiche& F, const FVCGObjet& O, const FString& Nom);
	/** Un point du maillage ramené dans le repère du volume n° v (qui peut suivre une pièce). */
	FVector DansVolume(const FVCGObjet& O, int32 v, const FVector& P) const;

	TSharedPtr<FJsonObject> Modeles;    // data/modeles/secteur_bayou.json : animations des pièces
	TSet<FString> Remplaces;            // noms des objets du village repris
	int32 Propose = INDEX_NONE, ITouche = 0;
	bool bVillage = false, bBranche = false;
	FKey ALacher;
	TFunction<bool(UWorld*)> PriseAvant, RetientAvant;
	TFunction<FString(UWorld*)> InviteAvant;

	bool bActif = false, bPret = false;
	float Horloge = 0.f;
	TMap<FString, FVCGFiche> Fiches;
	TMap<FString, FVCGFamille> Familles;
	TArray<FVCGObjet> Objets;
	TArray<FVCGPerso> Persos;
	TSharedPtr<FJsonObject> Essai;
	FString Dossier, Perso = TEXT("passant");
	// essai
	int32 IPlan = -1, IVue = 0, NbPris = 0, RefsEcrites = 0;
	float TPlan = 0.f, Prochaine = 0.f;
	TArray<int32> Plans;
	FString NomPlan, NomVue, Mains, JournalOs;
	FVector CentreCam = FVector::ZeroVector;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UObject>> Gardes;
	UPROPERTY(Transient)
	TObjectPtr<ACameraActor> Cam;
	UPROPERTY(Transient)
	TObjectPtr<AActor> Porteur;
};
