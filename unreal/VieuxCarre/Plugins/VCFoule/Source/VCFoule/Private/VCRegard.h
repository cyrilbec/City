// Regard (chantier M3, voir docs/UNREAL.md, « Regard du joueur et des passants »).
//
// Le joueur : à chaque image, une cible est choisie parmi ce qui l'entoure (passants proches qui la croisent, musiciens, vitrines, étals et
// menus de vie.json, calèches, pigeon qui s'envole), avec une priorité, une durée (1 à 3 s), un repos avant la suivante, une mémoire des
// cibles déjà regardées et un trace de visibilité au choix puis toutes les 0,5 s (pas de regard à travers un mur). Les yeux partent
// d'abord (ressort rapide), la tête suit (±70 degrés de lacet), le buste ne s'y met qu'au-delà de 45 degrés. Les rotations (repère du
// composant, ajoutées) sont écrites dans les variables `RegardBuste`, `RegardCou`, `RegardTete` de son plan d'animation (`ABP_Camille`,
// noeuds ModifyBone écrits par unreal/scripts/regard.py, après la copie de pose du mannequin) ; les yeux, par les courbes
// CTRL_expressions_eyeLook* du corps MetaHuman, que le visage recopie (comme la mise en scène D4). Rien pendant une conversation (D4 commande
// alors son regard) ni quelques secondes après.
//
// Passants : une petite part des marcheurs (empreinte du nom < vc.regard.part) qui croisent le joueur de près, face à lui, tournent la tête
// et les yeux vers elle 0,8 à 1,6 s, une fois par rencontre ; au plus 3 à la fois. Rotation des os du cou, de la tête et des yeux
// (squelette Rocketbox) ajoutée à la pose finale (OnBoneTransformsFinalized), seulement le temps du coup d'oeil : aucun coût pour les autres.
#pragma once

#include "CoreMinimal.h"
#include "Math/RandomStream.h"
#include "UObject/StrongObjectPtr.h"

class AActor;
class UWorld;
class USceneComponent;
class USkeletalMeshComponent;
class UAnimSequence;
class USkeleton;

// Outils partagés avec le quartier vivant (M7, VCVivant.cpp).
namespace VCOs
{
	/** Rotation à ajouter (repère du composant) à un os dont le parent a déjà reçu (Yp, Pp) pour que l'os porte en tout (Y, P). */
	FQuat Delta(float Y, float P, float Yp, float Pp);
	/** Ressort critique (solution exacte, stable pour tout pas de temps). */
	void Ressort(float& X, float& V, float Cible, float Omega, float Dt);
	/** Lacet (+ vers la droite) et tangage (+ vers le haut), en degrés, d'un point vu depuis OrigineCS, personnage regardant +Y du composant. */
	FVector2D Angles(const FTransform& Comp, const FVector& OrigineCS, const FVector& PointMonde);
	/** Os d'un squelette Rocketbox (« Bip01 Head », écrit aussi avec des tirets ou des soulignés). */
	int32 Os(const USkeletalMeshComponent* M, const TCHAR* Nom);
	/** Ajoute des rotations (repère du composant) à des os de la pose finale et les propage à leurs descendants. */
	void Tourne(USkeletalMeshComponent* M, TArray<TPair<int32, FQuat>, TInlineAllocator<8>>& E);
	/** Rotations, pour les os listés (croissants, un sous-arbre), mélangées vers celles d'un clip à l'instant T (poids W) ; pose finale recalculée. */
	void CopieClip(USkeletalMeshComponent* M, const UAnimSequence* Seq, const TArray<int32>& OsMaillage, const TArray<int32>& OsSquelette, double T, float W);
}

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
	/** Vrai si ce marcheur fait partie de la part qui regarde le joueur (empreinte du nom). */
	static bool EstRegardeur(const AActor* A);
	/** Vrai si vc.regard vaut 1, ou s'il reste quelque chose à ramener au repos (tête du joueur, coups d'œil des passants). */
	bool AFaire() const;
	/** (M7) Vitrine ou étal (Data/regard_cibles.json, genre 0 ou 1) le plus proche de P à moins de Rayon cm, P étant devant elle ; faux sinon. */
	bool VitrineProche(const FVector2D& P, double Rayon, FVector& OutPos, FVector2D& OutN);
	static int32 OsRBPublic(const USkeletalMeshComponent* M, const TCHAR* Nom) { return OsRB(M, Nom); }
	/** (M7) Acteur que le joueur regarde en ce moment (nul si ce n'est pas une personne). */
	const AActor* CibleActeur() const;
	/** (M7) Saluts depuis la dernière remise à zéro : hochements de tête, signes de la main, regards rendus par le joueur. */
	int64 NbHochements = 0, NbSignes = 0, NbRegardsMutuels = 0;
	/** (lot 3) Marcheurs qui croisent le joueur de près, face à lui (même filtre que les coups d'oeil, sans tirer qui regarde), une fois par rencontre ;
	 *  regards croisés comptés parce qu'elle lui faisait face (sans l'avoir choisi pour cible). */
	int64 NbCroisements = 0, NbMutuelsFace = 0;
	TArray<FString> Saluts;              // derniers saluts (essais)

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
		bool bMutuel = false;          // (M7) passant qui la regarde : peut interrompre le regard d'un autre passant
	};
	struct FPoint { FVector Pos; FVector2D N; uint8 Genre; };
	struct FCoup
	{
		TWeakObjectPtr<USkeletalMeshComponent> Mesh;
		TWeakObjectPtr<AActor> Acteur;
		FDelegateHandle H;
		int32 Id = 0;
		int32 Os[7] = { INDEX_NONE, INDEX_NONE, INDEX_NONE, INDEX_NONE, INDEX_NONE, INDEX_NONE, INDEX_NONE };    // cou, tête, oeil g, oeil d, (réserve), (lot 3) Spine1, Spine2
		float T = 0.f, Duree = 1.f, Poids = 0.f, PoidsV = 0.f;
		float Lacet = 0.f, LacetV = 0.f, Tangage = 0.f, TangageV = 0.f;
		FVector Vise = FVector::ZeroVector;
		FTransform Inv = FTransform::Identity;   // inverse du repère du composant (fil du jeu, au moment du calcul)
		// (M7) salut quand le joueur le regarde aussi : 0 aucun, 1 hochement de tête, 2 signe de la main (clip wave_0x, bras seul)
		uint8 Salut = 0;
		bool bSalutFait = false;
		bool bMutuelFace = false;                 // (lot 3) le regard croisé vient de ce qu'elle lui fait face
		float Mutuel = 0.f;                       // s passées à se regarder l'un l'autre
		float TSalut = -1.f, DureeSalut = 0.f, PoidsBras = 0.f, PoidsBrasV = 0.f, VitesseClip = 1.f;
		int32 Clip = -1;                          // indice dans ClipsSalut
		TArray<int32> Bras, BrasSq;               // os du bras qui salue (maillage, squelette), clavicule et descendants
	};
	struct FClipSalut
	{
		TStrongObjectPtr<UAnimSequence> Seq;
		USkeleton* Squelette = nullptr;
		bool bDroite = true;
		float T0 = 0.f, T1 = 1.f;                 // fenêtre jouée du clip (main levée, plus la montée et la descente)
	};
	TArray<FClipSalut> ClipsSalut;
	bool bClipsSalutLus = false;
	void ChargerClipsSalut();
	void Saluer(FCoup& C, float Dt, bool bMutuel);
	float HocheJoueurT = -100.f;             // s depuis le début du hochement que le joueur rend (négatif : à venir ; -100 : aucun)

	bool TrouverJoueur(UWorld* W);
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

	// Le joueur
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
	TStrongObjectPtr<UClass> ClassePigeon;        // référence forte : sans pigeon chargé (grande carte) la classe était libérée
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
	TMap<TWeakObjectPtr<AActor>, double> DejaCroises;      // (lot 3) mesure des croisements
	double ProchainPassants = 0.0;
	int32 ProchainId = 1;

	// mesures
public:
	double TempsTotal = 0.0, TempsMax = 0.0;
	int64 NbTicks = 0, NbTraces = 0, NbChoix = 0, NbCoups = 0;
	double Horloge = 0.0;
};
