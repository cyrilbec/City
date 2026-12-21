// Regard (chantier M3, voir docs/UNREAL.md, « Regard de Camille et des passants »).
//
// Camille : à chaque image, une cible est choisie parmi ce qui l'entoure (passants proches qui la croisent, musiciens, vitrines, étals et
// menus de vie.json, calèches, pigeon qui s'envole), avec une priorité, une durée (1 à 3 s), un repos avant la suivante, une mémoire des
// cibles déjà regardées et un trace de visibilité au choix puis toutes les 0,5 s (pas de regard à travers un mur). Les yeux partent
// d'abord (ressort rapide), la tête suit (±70 degrés de lacet), le buste ne s'y met qu'au-delà de 45 degrés. Les rotations (repère du
// composant, ajoutées) sont écrites dans les variables `RegardBuste`, `RegardCou`, `RegardTete` de son plan d'animation (`ABP_Camille`,
// noeuds ModifyBone écrits par unreal/scripts/regard.py, après la copie de pose du mannequin) ; les yeux, par les courbes
// CTRL_expressions_eyeLook* du corps MetaHuman, que le visage recopie (comme la mise en scène D4). Rien pendant une conversation (D4 commande
// alors son regard) ni quelques secondes après.
//
// Passants : une petite part des marcheurs (empreinte du nom < vc.regard.part) qui croisent Camille de près, face à elle, tournent la tête
// et les yeux vers elle 0,8 à 1,6 s, une fois par rencontre ; au plus 3 à la fois. Rotation des os du cou, de la tête et des yeux
// (squelette Rocketbox) ajoutée à la pose finale (OnBoneTransformsFinalized), seulement le temps du coup d'oeil : aucun coût pour les autres.
#pragma once

#include "CoreMinimal.h"
#include "Math/RandomStream.h"

class AActor;
class UWorld;
class USceneComponent;
class USkeletalMeshComponent;

struct FVCRegardPersonne
{
	AActor* Acteur = nullptr;
	USceneComponent* Corps = nullptr;
	USkeletalMeshComponent* Mesh = nullptr;
	FVector2D Vit = FVector2D::ZeroVector;
};

struct FVCRegardObjet
{
	AActor* Acteur = nullptr;
	USceneComponent* Comp = nullptr;
	FVector2D Vit = FVector2D::ZeroVector;
};

class FVCRegard
{
public:
	~FVCRegard();
	// T0 : instant (FPlatformTime::Seconds) où l'appelant a commencé à préparer les listes, pour que le temps mesuré les compte aussi.
	void Tick(UWorld* W, float Dt, const TArray<FVCRegardPersonne>& Marcheurs, const TArray<FVCRegardObjet>& Musiciens, const TArray<FVCRegardObjet>& Caleches, double T0 = 0.0);
	FString Etat() const;
	void RemiseAZero();
	/** Vrai si ce marcheur fait partie de la part qui regarde Camille (empreinte du nom). */
	static bool EstRegardeur(const AActor* A);
	/** Vrai si vc.regard vaut 1, ou s'il reste quelque chose à ramener au repos (tête de Camille, coups d'œil des passants). */
	bool AFaire() const;

private:
	enum class EGenre : uint8 { Aucun, Passant, Musicien, Vitrine, Caleche, Oiseau };
	struct FCible
	{
		EGenre Genre = EGenre::Aucun;
		TWeakObjectPtr<AActor> Acteur;
		TWeakObjectPtr<USceneComponent> Comp;
		int32 Point = -1;              // vitrine : indice dans Points
		FVector Pos = FVector::ZeroVector;
		float Score = 0.f;
		FString Nom;
	};
	struct FPoint { FVector Pos; FVector2D N; uint8 Genre; };
	struct FCoup
	{
		TWeakObjectPtr<USkeletalMeshComponent> Mesh;
		TWeakObjectPtr<AActor> Acteur;
		FDelegateHandle H;
		int32 Id = 0;
		int32 Os[5] = { INDEX_NONE, INDEX_NONE, INDEX_NONE, INDEX_NONE, INDEX_NONE };    // cou, tête, oeil g, oeil d, (réserve)
		float T = 0.f, Duree = 1.f, Poids = 0.f, PoidsV = 0.f;
		float Lacet = 0.f, LacetV = 0.f, Tangage = 0.f, TangageV = 0.f;
		FVector Vise = FVector::ZeroVector;
		FTransform Inv = FTransform::Identity;   // inverse du repère du composant (fil du jeu, au moment du calcul)
	};

	bool TrouverCamille(UWorld* W);
	void ChargerPoints();
	bool EnConversation(UWorld* W);
	FVector PointDe(const FCible& C) const;
	bool Visible(UWorld* W, const FVector& De, const FCible& C);
	void Choisir(UWorld* W, const TArray<FVCRegardPersonne>& Marcheurs, const TArray<FVCRegardObjet>& Musiciens, const TArray<FVCRegardObjet>& Caleches);
	void Ecrire(float Poids);
	void SurCorpsFinalise();
	void Passants(UWorld* W, float Dt, const TArray<FVCRegardPersonne>& Marcheurs, bool bPermis);
	void SurPassantFinalise(int32 Id);
	void LacherPassant(FCoup& C);
	static int32 OsRB(const USkeletalMeshComponent* M, const TCHAR* Nom);

	// Camille
	TWeakObjectPtr<AActor> Pion;
	TWeakObjectPtr<AActor> Enfant;
	TWeakObjectPtr<USkeletalMeshComponent> Corps;
	FDelegateHandle PoigneeCorps;
	class FStructProperty* PBuste = nullptr;
	class FStructProperty* PCou = nullptr;
	class FStructProperty* PTete = nullptr;
	UClass* ClasseAbp = nullptr;
	double ProchaineRecherche = 0.0;
	bool bAvertiVariables = false;

	// cibles fixes (Data/regard_cibles.json) et pigeons
	bool bPointsLus = false;
	TArray<FPoint> Points;
	TMap<FIntPoint, TArray<int32>> GrillePoints;
	UClass* ClassePigeon = nullptr;
	class FNumericProperty* PEtatPigeon = nullptr;
	TArray<TWeakObjectPtr<AActor>> Pigeons;
	TMap<TWeakObjectPtr<AActor>, double> PigeonEnVolDepuis;
	double ProchainsPigeons = 0.0;
	class UMaterialParameterCollection* Mpc = nullptr;
	float Nuit = 0.f;

	// état du regard
	FCible Actuelle;
	double Debut = 0.0, Fin = 0.0, Repit = 0.0, ProchainChoix = 0.0, ProchainTrace = 0.0;
	double FinConversation = -100.0;
	bool bConversation = false;
	TMap<FString, double> Memoire;      // clé de cible -> instant jusqu'auquel on ne la regarde plus
	FRandomStream Hasard{ 31337 };
	float Gy = 0.f, Gp = 0.f;             // regard voulu (degrés, repère du corps : lacet + vers sa droite, tangage + vers le haut)
	float Ty = 0.f, TyV = 0.f;            // buste (lacet)
	float Hy = 0.f, HyV = 0.f, Hp = 0.f, HpV = 0.f;    // tête + cou, relatif au buste
	float Ey = 0.f, EyV = 0.f, Ep = 0.f, EpV = 0.f;    // yeux, relatif à la tête
	float Poids = 0.f;                    // 0 : rien n'est ajouté (conversation, vc.regard 0)
	FRotator SortieBuste = FRotator::ZeroRotator, SortieCou = FRotator::ZeroRotator, SortieTete = FRotator::ZeroRotator;
	float OeilLacet = 0.f, OeilTangage = 0.f;
	FString DerniereFin;
	TArray<FString> Historique;

	// coups d'oeil des passants
	TArray<FCoup> Coups;
	TMap<TWeakObjectPtr<AActor>, double> DejaVus;
	double ProchainPassants = 0.0;
	int32 ProchainId = 1;

	// mesures
public:
	double TempsTotal = 0.0, TempsMax = 0.0;
	int64 NbTicks = 0, NbTraces = 0, NbChoix = 0, NbCoups = 0;
	double Horloge = 0.0;
};
