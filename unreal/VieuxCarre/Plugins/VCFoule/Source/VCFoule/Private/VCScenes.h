// Scènes de rue (galeries habitées, public des musiciens, photos, visite guidée, file du café, visiteurs des commerces, occupations des gens seuls) et heures de présence.
//
// unreal/scripts/scenes.py choisit les places et écrit le déroulement entier de chaque scène (Data/scenes_vie.json, vérifié hors du jeu par tools/verif_scenes.py) ;
// ici on le joue : une horloge par scène, des programmes de clips tirés au sort avec fondu, l'objet tenu de chaque clip (Data/clips_vie.json), le regard. L'horloge d'une
// scène mobile s'arrête quand l'un de ses marcheurs a quelqu'un devant lui. Rien n'est calculé au-delà de 60 m, sauf la position des scènes mobiles (une image sur huit).
//
// Heures : vc_seuil et vc_profil_h sur l'acteur ; présent si profil(heure) > seuil. On n'apparaît et ne disparaît que hors de l'image ou à plus de 90 m.
// Variables : vc.vivant2 (0 : la foule d'avant), vc.vivant2.heure (-1 : 15 h de jour, 21 h 30 de nuit), vc.vivant2.rayon.
#pragma once

#include "CoreMinimal.h"
#include "Math/RandomStream.h"
#include "UObject/StrongObjectPtr.h"
#include "VCMetiers.h"

class AActor;
class UAnimSequenceBase;
class USkeletalMeshComponent;
class UStaticMesh;
class UStaticMeshComponent;

/** Ce que le sous-système prête aux scènes : la vue, et ses fonctions de fondu et de tête. */
struct FVCScenesVue
{
	FVector Oeil = FVector::ZeroVector, Pion = FVector::ZeroVector;
	bool bPion = false, bNuit = false;
	const AActor* Parle = nullptr;                                       // celui à qui le joueur parle (VCDialogue le tourne et le fait parler : on ne le touche plus)
	TFunction<bool(const FVector2D&, double&)> DansLeChamp;
	TFunction<void(USkeletalMeshComponent*, float)> Fondu;              // avant de changer de clip
	TFunction<void(USkeletalMeshComponent*)> Garde;                     // garde la pose relevée d'une image à l'autre (pour le fondu)
	TFunction<void(USkeletalMeshComponent*, const FVector&, float)> Tete;
};

class FVCScenes
{
public:
	~FVCScenes();
	static bool Actif();
	void Charger();
	static int32 Etiquette(const AActor* A, const TCHAR* Cle, int32 Defaut = -1);
	bool EstScene(const AActor* A) const { return Etiquette(A, TEXT("vc_scene_id=")) >= 0; }
	void Recense(UWorld* W, const TArray<AActor*>& Acteurs);
	/** Marcheurs qui tiennent un objet (vc_tient=gobelet). */
	void Tient(AActor* A, USkeletalMeshComponent* M);
	void Tick(UWorld* W, float Dt, const FVCScenesVue& Vue, const TArray<FVCMetierEntite>& Gens);
	/** Corps debout au sol, pour l'évitement des marcheurs. */
	void Entites(TArray<FVCMetierEntite>& Out) const;
	float Heure(bool bNuit) const;
	/** Vrai si un acteur de ce seuil est là à cette heure. */
	bool Present(float Seuil, FName Profil, bool bNuit) const;
	static void Lit(const AActor* A, float& Seuil, FName& Profil, bool& bNouveau);
	static void Montre(AActor* A, bool bMontre);
	/** 0 à 1 : applaudissements en ce moment pour le musicien le plus proche de Lieu (à moins de 30 m) ; -1 : aucun. */
	float Applaudissements(const FVector& Lieu) const;
	FString Etat(bool bNuit) const;
	void RemiseAZero() { Temps = TempsMax = 0.0; NbTicks = NbClips = NbSaluts = NbBascules = NbAttentes = 0; }
	static float HeureVoulue;
	mutable int64 NbBascules = 0;

private:
	struct FClip { FName C, Haut; float P = 1.f, D0 = 8.f, D1 = 16.f; bool bCale = false; };
	struct FProgramme { TArray<FClip> Clips; FName Tete, Salut, Applaudit; float Somme = 0.f; };
	struct FObjetClip { FName Objet; bool bGauche = false; FVector Decalage[2] = { FVector::ZeroVector, FVector::ZeroVector } /* homme, femme */; FRotator Rotation = FRotator::ZeroRotator; };
	enum class EEtape : uint8 { Pose, Marche, Cache, Penche };
	struct FEtape
	{
		EEtape Type = EEtape::Pose;
		double T0 = 0.0, T1 = 0.0;
		FName Prog, Clip, Objet;
		TArray<FVector> P;
		TArray<double> S;
		float V = 100.f, Cap = 0.f;
		FVector Vise = FVector::ZeroVector;
	};
	struct FMembre
	{
		TWeakObjectPtr<AActor> Acteur;
		TWeakObjectPtr<USkeletalMeshComponent> Mesh;
		TWeakObjectPtr<UAnimSequenceBase> Propre;       // clip du niveau (celui des assis)
		bool bFemme = true, bAssis = false, bPret = false;
		float Echelle = 1.f;
		double Decale = 0.0;
		TArray<FEtape> Etapes;
		int32 Etape = -1;
		FName Clip, Haut, Objet;
		double Fin = 0.0, FinTete = 0.0, SalutPret = 0.0;
		bool bApplaudit = false;
		FVector Regard = FVector::ZeroVector;
		bool bRegard = false;
		FVector Pos = FVector::ZeroVector;
		float Lacet = 0.f;
		FVector2D Vit = FVector2D::ZeroVector;
		bool bMarche = false, bDedans = false, bParle = false;
		float Penche = 0.f, PoidsHaut = 0.f, PoidsHautV = 0.f;
		TWeakObjectPtr<UAnimSequenceBase> SeqHaut;
		TArray<int32> Bras, BrasSq;
		double THaut = 0.0;
		TMap<FName, TWeakObjectPtr<UStaticMeshComponent>> Objets;
		FDelegateHandle H;
		FRandomStream R;
	};
	struct FScene
	{
		int32 Id = -1, Musique = -1, Suit = -1;
		FName Genre;
		double Periode = 0.0, T = 0.0, DtAcc = 0.0, Bloque = 0.0, Ignore = 0.0;
		float Allure = 1.f;
		FVector Vise = FVector::ZeroVector;
		bool bVise = false, bPresent = true, bComplet = false, bNouveau = false, bSol = true;
		float Seuil = -1.f;
		FName Profil;
		TArray<FMembre> M;
		int32 Pres = 0;                 // membres dans le niveau
	};
	struct FMusique { int32 Id = -1; FVector P = FVector::ZeroVector; double Decalage = 0.0; TWeakObjectPtr<USkeletalMeshComponent> Meneur; };

	UAnimSequenceBase* Clip(FName C, bool bFemme, FName* Reel = nullptr);
	void Joue(FMembre& O, FName C, const FVCScenesVue& Vue, const FMusique* Cale = nullptr);
	void MetHaut(FMembre& O, FName C);
	void MontreObjet(FMembre& O, FName ClipReel, FName Force = NAME_None);
	UStaticMeshComponent* Attache(AActor* A, USkeletalMeshComponent* M, const FObjetClip& Ob, bool bFemme, float Echelle);
	void Programme(FScene& S, FMembre& O, const FProgramme& P, double T, const FVCScenesVue& Vue);
	void Tetes(FScene& S, int32 k, const FProgramme& P, double T, const FVCScenesVue& Vue);
	void TickScene(FScene& S, double Dt, double T, const FVCScenesVue& Vue, const TArray<FVCMetierEntite>& Gens, bool bPres);
	void SurFinalise(int32 S, int32 M);
	void Lacher(FMembre& O);
	const FEtape& EtapeA(const FMembre& O, double T, int32& i) const;
	static FVector Au(const FEtape& E, double T, FVector2D* Dir = nullptr);
	bool Vu(const FVCScenesVue& Vue, const FVector& P) const;

	bool bLu = false;
	TArray<FScene> Scenes;
	TMap<int32, int32> ParId;
	TMap<FName, FProgramme> Programmes;
	TMap<FName, TArray<FName>> Replis;
	TMap<FName, FObjetClip> ObjetsClips;
	TMap<FName, TArray<float>> Profils;
	TArray<FMusique> Musiques;
	double PeriodeMusique = 92.0, Applaudit = 8.0;
	TMap<FName, TStrongObjectPtr<UAnimSequenceBase>> Clips;
	TMap<FName, FName> Reels;
	TMap<FName, TStrongObjectPtr<UStaticMesh>> Maillages;
	TSet<TWeakObjectPtr<AActor>> Tiennent;
	TWeakObjectPtr<UWorld> Monde;
	uint64 Image = 0;
	bool bActifPrec = true;
	double Temps = 0.0, TempsMax = 0.0, Horloge = 0.0;
	int64 NbTicks = 0, NbClips = 0, NbSaluts = 0, NbAttentes = 0;
	int32 NbPres = 0, NbMembresPres = 0, NbAbsentes = 0;
};
