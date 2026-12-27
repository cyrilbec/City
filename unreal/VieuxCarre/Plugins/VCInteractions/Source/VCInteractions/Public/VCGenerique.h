// Système d'animations générique (docs/ANIMATIONS_GENERIQUES.md), à l'essai : des fiches d'objets (famille de prise, points des mains et d'assise,
// qui peut), des gestes faits une fois par famille sur un corps de référence, et le reste calculé à l'exécution pour n'importe quel corps :
// place devant l'objet, report du geste, mains collées aux prises (VCBras : poignets bornés, doigts selon la prise), objet porté dans les mains,
// tenue superposée à la marche. Éteint par défaut : -VCGenerique, -VCGeneriqueEssai=<dossier> ou vc.generique 1. Rien du système actuel n'en dépend.
#pragma once

#include "Subsystems/WorldSubsystem.h"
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

/** Point de prise d'un objet, dans le repère de son maillage (cm). */
struct FVCGPrise
{
	FVector P = FVector::ZeroVector;
	int32 Forme = VCBras::Poing;
	FString Piece;                  // pièce mobile (ou os) que la main suit ; vide : l'objet
};

struct FVCGPiece
{
	FString Maillage;
	FVector Pivot = FVector::ZeroVector, Axe = FVector(0, 1, 0);
	float Angle = 0.f;              // degrés, ouverte
	float T0 = 0.f, T1 = 1.f;       // pendant le geste « ouvrir » (s)
};

struct FVCGFiche
{
	FString Famille, Maillage;
	TArray<TPair<FString, FVector>> Parties;           // maillages fixes posés avec l'objet, chacun à sa place (cm)
	FVector Origine = FVector::ZeroVector, Assise = FVector::ZeroVector;
	float Echelle = 1.f, Poids = 0.f;
	bool bRond = false;
	TArray<FString> Qui, Actions;
	TMap<FString, FVCGPrise> Prises;
	TMap<FString, FVCGPiece> Pieces;
	TMap<FString, FString> Gestes;  // geste propre à l'objet, à la place de celui de la famille (action -> clip)
};

struct FVCGAction
{
	FString Clip, Main, Point, Piece;
	float Contact = 0.f, Leve = 0.f, Pose = 0.f, Lache = 0.f, Assis = 1.2f, Debout = 0.9f;
	bool bBoucle = false;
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
	float Ouverture = 0.f;          // 0..1
	int32 Porteur = INDEX_NONE;     // personnage qui s'en occupe
	TArray<FVCVolume> Volumes;      // le plein de l'objet (repère du maillage) : ce que le corps ne doit pas traverser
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
	int32 CreerJoueur(const FVector& Ou);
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
	void Autonomie(int32 k);
	void TickEssai(float Dt);
	void ChoisirPlan(int32 i, int32 v);
	double Sol(const FVector& Ou) const;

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
