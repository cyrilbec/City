// Surcouche d'animation « corps vivant » (voir docs/UNREAL.md, « Mise en scène des conversations »).
// Elle ne remplace aucune animation : après chaque évaluation de squelette (OnBoneTransformsFinalized), elle ajoute des rotations
// aux os de la pose finale, dans le repère du composant (le personnage regarde +Y, sa droite est -X, le haut +Z ; lacet + : vers sa droite ; tangage + : vers le haut ou l'avant ; roulis + : le bras droit s'écarte, la tête penche à gauche) :
//  - regard : les yeux, puis la tête, le cou et le buste suivent un point du monde, avec de petits décrochages et des clignements ;
//  - gestes : hochement, haussement d'épaules, bras croisés, salut... joués en procédural sur des os nommés par rôle (squelette
//    UE5/MetaHuman ou Rocketbox des passants) ; pas de clip nécessaire ;
//  - visage de Camille : courbes CTRL_expressions_* ajoutées à l'instance d'animation du corps, que le visage MetaHuman recopie.
#pragma once

#include "CoreMinimal.h"
#include "Components/SkeletalMeshComponent.h"
#include "Math/RandomStream.h"

enum class EVCGabarit : uint8
{
	Inconnu,
	UE5,        // mannequin UE5, MetaHuman : pelvis, spine_01..05, neck_01, head, clavicle_l, upperarm_l...
	Rocketbox,  // passants : Bip01 Spine, Bip01 Head, Bip01 L UpperArm...
};

enum class EVCRole : uint8
{
	Torse1, Torse2, Torse3, Cou, Tete, EpauleG, EpauleD, BrasG, BrasD, AvBrasG, AvBrasD, MainG, MainD, OeilG, OeilD,
	Nombre
};

/** Gestes du moteur de dialogue (champ « geste », identifiants de dialogue/src/moteur.rs) plus quelques gestes d'ambiance. */
enum class EVCGeste : uint8
{
	Aucun, HocheLaTete, SecoueLaTete, DetourneLeRegard, CroiseLesBras, MontreDuDoigt, Soupire, Sourit, Rit, SigneDeCroix, AgiteLesClefs,
	HausseLesEpaules, SeRetourne,
	// ambiance
	Salut, Reflechit, Ecoute, Parle,
};

EVCGeste VCGesteDepuisId(const FString& Id);

class FVCSuperposition : public TSharedFromThis<FVCSuperposition>
{
public:
	~FVCSuperposition();

	/** Branche la surcouche sur ce composant (détecte le squelette : UE5 ou Rocketbox). */
	bool Attacher(USkeletalMeshComponent* Mesh);
	/** Visage de Camille : courbes CTRL_expressions_* (expression, regard, clignements) ajoutées à l'instance d'animation de ce composant (le corps MetaHuman), que le visage recopie. */
	bool AttacherVisage(USkeletalMeshComponent* Corps);
	void Detacher();
	bool EstAttache() const { return Mesh.IsValid() && Poignee.IsValid(); }
	EVCGabarit GetGabarit() const { return Gabarit; }
	USkeletalMeshComponent* GetMesh() const { return Mesh.Get(); }

	/** Regard : point du monde ; Poids 0..1 (fondu). */
	void Regarder(const FVector& PointMonde, float Poids = 1.f);
	void FixerPoidsRegard(float Poids) { PoidsRegardCible = Poids; }
	/** Rotation maximale de la tête vers le regard (degrés) : un personnage assis ou de dos ne se tord pas. */
	void FixerLimites(float LacetMax, float TangageMax) { LacetMax_ = LacetMax; TangageMax_ = TangageMax; }
	/** Le regard se détourne vers le haut et le côté (« il réfléchit ») : 0..1. */
	void FixerReflexion(float Niveau) { ReflexionCible = Niveau; }
	void FixerParle(bool b) { bParle = b; }
	void FixerEcoute(bool b) { bEcoute = b; }
	void FixerGain(float G) { Gain = G; }
	/** Essais : rotation constante (lacet, tangage, roulis en degrés) ajoutée à un rôle, pour vérifier les axes d'un squelette. */
	void FixerEssai(EVCRole R, const FVector& Degres) { Essai[int32(R)] = Degres; }
	/** Lance un geste (plusieurs peuvent se superposer). Duree <= 0 : durée par défaut. */
	void Geste(EVCGeste G, float Intensite = 1.f, float Duree = 0.f);
	void ArreterGestes();
	bool GesteEnCours(EVCGeste G) const;
	/** Visage : courbes cibles (noms CTRL_expressions_*), mélangées en douceur. */
	void FixerExpression(const TMap<FName, float>& Courbes, float Tau = 0.35f);
	/** Point de mire pour le regard de Camille (aucun clignement tant qu'elle regarde ailleurs...). */
	void ActiverClignements(bool b) { bClignements = b; }

	/** À appeler à chaque image du jeu, avant l'évaluation (ressorts, gestes, hasard). */
	void Tick(float Dt);

	/** Dernières valeurs (essais) : rotation du rôle en degrés (lacet, tangage, roulis). */
	FVector GetRotation(EVCRole R) const { return Actuel[int32(R)]; }
	FString Resume() const;
	/** Position de la tête dans le monde (pose du dernier calcul) ; faux si inconnue. */
	bool PositionTete(FVector& Pos) const;

private:
	struct FGesteActif
	{
		EVCGeste G = EVCGeste::Aucun;
		float T = 0.f;
		float Duree = 1.f;
		float Intensite = 1.f;
	};
	void SurOsFinalises();
	void SurCorpsFinalise();
	void Calculer(float Dt);
	void Contribuer(const FGesteActif& A, float Dt);
	void Ajoute(EVCRole R, float Lacet, float Tangage, float Roulis, float Poids = 1.f);
	void ResoudreOs();
	static float Env(float T, float Duree, float Montee = 0.25f, float Descente = 0.35f);
	FVector CibleOeil() const;

	TWeakObjectPtr<USkeletalMeshComponent> Mesh;
	TWeakObjectPtr<USkeletalMeshComponent> Visage;
	FDelegateHandle Poignee, PoigneeVisage;
	EVCGabarit Gabarit = EVCGabarit::Inconnu;
	float OeilLacet = 0.f, OeilTangage = 0.f;   // direction des yeux demandée (degrés), pour les courbes du visage
	int32 Os[int32(EVCRole::Nombre)];
	int32 OsMachoire = INDEX_NONE;
	int32 OsMainDroiteRB = INDEX_NONE;
	bool bOsResolus = false;

	// bouches, sourcils des passants (os de visage Rocketbox)
	int32 OsCoinBoucheG = INDEX_NONE, OsCoinBoucheD = INDEX_NONE, OsSourcilIntG = INDEX_NONE, OsSourcilIntD = INDEX_NONE,
	      OsSourcilExtG = INDEX_NONE, OsSourcilExtD = INDEX_NONE, OsPaupiereHG = INDEX_NONE, OsPaupiereHD = INDEX_NONE, OsPaupiereBG = INDEX_NONE, OsPaupiereBD = INDEX_NONE;
	float Sourire = 0.f, SourireCible = 0.f;
	float SourcilBas = 0.f, SourcilBasCible = 0.f;   // > 0 : froncés ; < 0 : relevés
	float Clin = 0.f;

	// regard
	FVector PointRegard = FVector::ZeroVector;
	bool bRegard = false;
	float PoidsRegard = 0.f, PoidsRegardCible = 0.f;
	float LacetMax_ = 85.f, TangageMax_ = 35.f;
	float ReflexionCible = 0.f, Reflexion = 0.f;
	FVector2D Saccade = FVector2D::ZeroVector, SaccadeCible = FVector2D::ZeroVector;
	float ProchaineSaccade = 0.5f;
	float ProchainDecrochage = 4.f, DecrochageRestant = 0.f;
	FVector2D Decrochage = FVector2D::ZeroVector;
	float DecrochageLisse = 0.f;
	FVector2D RegardLacetTangage = FVector2D::ZeroVector;   // en degrés, repère du composant

	// canaux
	FVector Cible[int32(EVCRole::Nombre)];
	FVector Actuel[int32(EVCRole::Nombre)];
	FVector Essai[int32(EVCRole::Nombre)] = {};
	float Gain = 1.f;
	bool bParle = false, bEcoute = false;
	float ProchainTemps = 1.f;
	float Temps = 0.f;
	FGesteActif Parle_;
	TArray<FGesteActif> Gestes;
	FRandomStream Hasard;

	// visage
	TMap<FName, float> CourbesCibles, CourbesActuelles;
	float TauExpression = 0.35f;
	bool bClignements = true;
	float ProchainClin = 2.f, TempsClin = -1.f;
	float EtatClin = 0.f;
	TArray<FName> CourbesEcrites;
};
