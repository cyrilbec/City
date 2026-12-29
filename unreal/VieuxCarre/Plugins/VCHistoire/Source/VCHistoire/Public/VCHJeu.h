// Le moteur de l'histoire dans Unreal : joueur, appareil, acteurs, objets, écran, sauvegarde et essais. Ne tourne que sur la carte de l'histoire (L_P2).
// Tout ce qui décide est dans VCHMoteur ; ici on montre, et on dit au moteur où est le joueur et ce qu'il regarde.
#pragma once

#include "Subsystems/WorldSubsystem.h"
#include "Components/ActorComponent.h"
#include "VCHMoteur.h"
#include "VCHJeu.generated.h"

class ACharacter;
class ACameraActor;
class ADirectionalLight;
class APostProcessVolume;
class UAnimSequence;
class UMaterialInterface;
class UPoseableMeshComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;
class SVCHEcran;

/** Impose la vitesse de l'histoire après le Tick de BP_Promeneur (qui réécrit la sienne à chaque image) et avant le déplacement. */
UCLASS(Transient)
class UVCHAllure : public UActorComponent
{
	GENERATED_BODY()
public:
	UVCHAllure();
	virtual void TickComponent(float Dt, ELevelTick Type, FActorComponentTickFunction* F) override;
	float Vitesse = 0.f;          // cm/s
};

/** Une silhouette grise : un acteur de l'histoire, ou la doublure d'Abel. */
USTRUCT()
struct FVCHFigure
{
	GENERATED_BODY()
	UPROPERTY() TObjectPtr<AActor> Acteur;
	UPROPERTY() TObjectPtr<USkeletalMeshComponent> Corps;
	UPROPERTY() TObjectPtr<UPoseableMeshComponent> Pose;          // postures sans animation : jambes et bras dirigés à la main
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Arme;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Gaffe;
	UPROPERTY() TObjectPtr<UAnimSequence> Anim;
	FName Id, Posture;
	bool bChien = false;
	float Taille = 1.f, Z = 0.f;
	bool bPosee = false;
};

UCLASS()
class VCHISTOIRE_API UVCHistoireJeu : public UTickableWorldSubsystem, public IVCHMonde
{
	GENERATED_BODY()
public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& W) override;
	virtual void Deinitialize() override;
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UVCHistoireJeu, STATGROUP_Tickables); }

	static bool Active(const UWorld* W);
	static FString FichierSauvegarde();
	static bool Sauvegardee();
	/** Vrai : l'histoire attend (voile de chargement, menu ouvert) ; tenu par VCMenu. */
	static bool& Retenue();

	// IVCHMonde
	virtual FVector2D Heros() const override;
	virtual void PlacerHeros(const FVector2D& XY, float Cap) override;
	virtual bool Regarde(const FVector2D& XY, float Deg, bool bVoit) const override;
	virtual bool Vise(FName Acteur, float Deg) const override;
	virtual FName Tirer(float DispersionDeg, float PorteeM) override;
	virtual void Son(FName Id, const FVector2D& XY) override;
	virtual void Enregistrer(const FString& Json) override;
	virtual void Journal(const FString& Ligne) override;

	// lus par l'écran
	const FVCHMoteur* Moteur() const { return M.Get(); }
	const FVCHPartie& Partie() const { return P; }
	float PhraseA = 0.f;          // opacité de « ce qu'il a à faire »
	float Voile = 1.f;            // noir du début
	int32 ChoixVise = 0;
	double DepuisFin = -1.0;
	bool bVisee = false, bSansEcran = false;

private:
	bool Preparer();
	void Commencer();
	void Clavier(FVCHEntree& E);
	void Pilote(FVCHEntree& E, float Dt);
	void Vue(float Dt);
	void Lumiere(float Dt, bool bTout);
	void Figures(float Dt);
	void Poser(FVCHFigure& F, FName Posture, float Vitesse, bool bJoue, float Dt);
	void CreerFigure(FVCHFigure& F, FName Id, const FLinearColor& C, bool bChien, float Taille, bool bTuque);
	void CreerObjets();
	void Objets(float Dt);
	void Capturer(const FString& Nom);
	void FinEssai();
	float Sol(const FVector2D& XY) const;
	FVector Lieu(const FVector2D& XY, float Haut = 0.f) const { const FVector2D U = P.Ue(XY); return FVector(U, Sol(XY) + 100.f * Haut); }
	FVector Avant(float Cap) const { return FRotator(0.f, P.LacetUe(Cap), 0.f).Vector(); }
	FVector Buste(const FVCHActeur& A) const;
	bool Libre(const FVector& De, const FVector& A, float Marge) const;
	void Montrer(bool bOui);
	UStaticMeshComponent* Forme(USceneComponent* Parent, const TCHAR* Nom, const FVector& Dim, const FLinearColor& C, const FVector& Lieu = FVector::ZeroVector, const FRotator& R = FRotator::ZeroRotator, float Eclat = 0.f);
	USceneComponent* Groupe(const FVector& L, float Lacet = 0.f);

	FVCHPartie P;
	TUniquePtr<FVCHMoteur> M;
	TUniquePtr<FVCHPilote> Pi;
	TSharedPtr<SVCHEcran> Ecran;
	UPROPERTY() TObjectPtr<ACharacter> Pion;
	UPROPERTY() TObjectPtr<UVCHAllure> Allure;
	UPROPERTY() TObjectPtr<ACameraActor> Appareil;
	UPROPERTY() TObjectPtr<AActor> Decor;
	UPROPERTY() TObjectPtr<ADirectionalLight> Soleil;
	UPROPERTY() TObjectPtr<APostProcessVolume> Image;
	UPROPERTY() TArray<FVCHFigure> Fig;
	UPROPERTY() FVCHFigure Doublure;
	UPROPERTY() TArray<TObjectPtr<UObject>> Retenus;
	UPROPERTY() TMap<FName, TObjectPtr<UAnimSequence>> Anims;
	UPROPERTY() TObjectPtr<UMaterialInterface> Gris;
	UPROPERTY() TMap<FName, TObjectPtr<USceneComponent>> Choses;
	UPROPERTY() TArray<TObjectPtr<USceneComponent>> Pieges;
	TArray<FName> PiegesVus;
	enum class EVue : uint8 { Jeu, Dedans, Visee, Film } Mode = EVue::Jeu;
	FVector VueP = FVector::ZeroVector, FilmDe = FVector::ZeroVector;
	FRotator VueR = FRotator::ZeroRotator, FilmDeR = FRotator::ZeroRotator;
	float VueFov = 90.f, Heure = -1.f, OeilZ = 0.f, Porte = 0.f, HerosCap = 0.f;
	FVector2D Avant2 = FVector2D::ZeroVector;
	FString PhraseVue;
	double TPhrase = -100.0, T = 0.0, TPret = 0.0, TFinEssai = -1.0, TImage = -1.0;
	bool bPret = false, bRate = false, bPionVu = true;
	FString Essai, Sorties, Note;
	int32 Images = 0;
	double Reel0 = 0.0;
};
