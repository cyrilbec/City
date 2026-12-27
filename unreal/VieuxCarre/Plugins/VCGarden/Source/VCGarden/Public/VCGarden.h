// Vie du niveau L_GardenDistrict (docs/GARDEN.md) : pose le quartier d'après Data/garden/garden.json, fait rouler le tramway, ouvre les portes, anime les gens et les bêtes.
// Repère du plan : mètres, x vers l'est, y vers le nord. Unreal : cm, y retourné, lacet opposé. Les personnages et la plupart des meubles regardent +Y (lacet 90°).
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCZones.h"
#include "VCGarden.generated.h"

class ACharacter;
class APlayerController;
class APostProcessVolume;
class ACameraActor;
class UAnimSequence;
class UAudioComponent;
class UBoxComponent;
class UDirectionalLightComponent;
class UExponentialHeightFogComponent;
class UInstancedStaticMeshComponent;
class UMaterialParameterCollection;
class UPointLightComponent;
class UPoseableMeshComponent;
class USkeletalMeshComponent;
class USkyLightComponent;
class USoundAttenuation;
class UStaticMeshComponent;
class FJsonObject;

UCLASS(NotPlaceable, Transient)
class VCGARDEN_API AVCGardenPorteur : public AActor
{
	GENERATED_BODY()
public:
	AVCGardenPorteur();
};

USTRUCT()
struct FVCGardenTram
{
	GENERATED_BODY()
	UPROPERTY(Transient) TObjectPtr<AVCGardenPorteur> Acteur;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> PercheA;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> PercheB;
	UPROPERTY(Transient) TObjectPtr<UAudioComponent> Roule;
	double X = 0.0, Y = 0.0;          // plan, m
	float V = 0.f, Attente = 0.f, Sonne = 0.f;
	int32 Sens = 1, Arret = INDEX_NONE;
};

USTRUCT()
struct FVCGardenMarcheur
{
	GENERATED_BODY()
	UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> Corps;
	UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> Chien;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Laisse;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> Marche;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> Arret;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> ChienMarche;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> ChienArret;
	TArray<FVector> Pts;               // x, y, attente
	float V = 1.1f, Attente = 0.f, Cap = 0.f, Z = 0.02f;
	int32 Vers = 1, Sens = 1;
	bool bBoucle = true, bArrete = false;
	FVector2D P = FVector2D::ZeroVector;
};

USTRUCT()
struct FVCGardenVehicule
{
	GENERATED_BODY()
	UPROPERTY(Transient) TObjectPtr<AVCGardenPorteur> Acteur;
	UPROPERTY(Transient) TObjectPtr<UAudioComponent> Son;
	TArray<FVector2D> Pts;
	FVector2D P = FVector2D::ZeroVector;
	float V = 2.f, Z = 0.f, Cap = 0.f;
	int32 Vers = 1;
};

USTRUCT()
struct FVCGardenBete
{
	GENERATED_BODY()
	UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> Corps;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Statique;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> Pose;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> Mouvement;
	TArray<FVector> Pts;
	FVector P = FVector::ZeroVector, P0 = FVector::ZeroVector;
	float T = 0.f, Attente = 0.f;
	int32 Vers = 0;
	bool bFuit = false;
};

UCLASS()
class VCGARDEN_API UVCGardenSousSysteme : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& W) override;
	virtual void Deinitialize() override;
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override;

	void ReglerHeure(float A) { Heure = FMath::Fmod(A + 24.f, 24.f); }
	FString Invite() const;
	float LireHeure() const { return Heure; }
	/** Aucun essai en cours, aucun titre à l'écran. */
	bool Libre() const { return IVue < 0 && TTitre > 6.5f; }
	/** Le quartier est-il posé ? Dans la grande carte, il ne l'est que près du joueur. */
	bool Posee() const { return Porteur != nullptr; }
	const FVCZone& LaZone() const { return Zone; }
	void Annoncer(const FString& T, const FString& S) { Titre = T; SousTitre = S; TTitre = 0.f; }
	/** Scènes animées : la calèche attend pendant une fête ; le bal occupe la chaussée et le trottoir devant les maisons. */
	void Ceder(bool bCaleche, bool bBal);
	FString Titre, SousTitre;
	float TitreAlpha() const;

private:
	// Ue : repère de la zone (composants attachés au porteur) ; Monde : position dans le monde ; Plan : d'un point du monde au plan de la zone.
	static FVector Ue(double X, double Y, double Z) { return FVector(X * 100.0, -Y * 100.0, Z * 100.0); }
	FVector Monde(double X, double Y, double Z) const { return Zone.Monde(Ue(X, Y, Z)); }
	FVector Plan(const FVector& U) const { const FVector L = Zone.Local(U); return FVector(L.X / 100.0, -L.Y / 100.0, L.Z / 100.0); }
	void Poser();
	void Retirer();
	FVCZone Zone;

	UStaticMeshComponent* Piece(const FString& Nom, USceneComponent* Parent, const FTransform& T = FTransform::Identity);
	UBoxComponent* Boite(const TArray<double>& Q, AActor* A);
	USkeletalMeshComponent* Gens(const FString& Perso, USceneComponent* Parent, const FVector& P, float Lacet);
	USkeletalMeshComponent* Animal(const FString& Espece, const FString& Robe, const FVector& P, float Lacet);
	UAnimSequence* Clip(const FString& Sexe, const FString& Nom) const;
	void Jouer(USkeletalMeshComponent* C, UAnimSequence* A, float Depart = -1.f) const;
	UAudioComponent* Son(const FString& Nom, const FVector& P, float Volume, float Rayon, float Portee, USceneComponent* Parent = nullptr);
	void Sonner(const TCHAR* Nom, const FVector& P, float Volume = 1.f, float Portee = 40.f);

	void PoserDecor(const FJsonObject& O);
	void PoserTram(const FJsonObject& O);
	void PoserVie(const FJsonObject& O);
	void PoserCycliste(AActor* Velo, const FString& Perso);

	void TickHeure(float Dt);
	void TickHeureMonde(float Nuit);
	void TickTram(float Dt);
	void TickPortes(float Dt);
	void TickVie(float Dt);
	void TickLieux(float Dt);
	void TickSons(float Dt);
	void TickEssai(float Dt);
	void Actionner();
	void Asseoir(int32 Tram, int32 Siege);
	void Lever();

	UPROPERTY(Transient) TObjectPtr<AVCGardenPorteur> Porteur;
	UPROPERTY(Transient) TMap<FString, TObjectPtr<UInstancedStaticMeshComponent>> Ism;
	UPROPERTY(Transient) TArray<FVCGardenTram> Trams;
	UPROPERTY(Transient) TArray<FVCGardenMarcheur> Marcheurs;
	UPROPERTY(Transient) TArray<FVCGardenVehicule> Vehicules;
	UPROPERTY(Transient) TArray<FVCGardenBete> Ecureuils;
	UPROPERTY(Transient) TArray<FVCGardenBete> Pigeons;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Battants;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Chaises;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Ventilos;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Oiseaux;
	UPROPERTY(Transient) TArray<TObjectPtr<UPointLightComponent>> Lampes;
	UPROPERTY(Transient) TObjectPtr<APostProcessVolume> Etalon;
	UPROPERTY(Transient) TObjectPtr<UMaterialParameterCollection> MpcVille;
	UPROPERTY(Transient) TObjectPtr<ACameraActor> Camera;
	TWeakObjectPtr<UDirectionalLightComponent> Soleil;
	TWeakObjectPtr<USkyLightComponent> Ciel;
	TWeakObjectPtr<UExponentialHeightFogComponent> Brume;
	TWeakObjectPtr<UStaticMeshComponent> Etoiles;

	struct FLampe { float W = 0.f; uint8 Genre = 0; };       // 0 rue, 1 galerie, 2 intérieur
	TArray<FLampe> LampesInfo;
	struct FPorte { FVector P; float T = 0.f; bool bOuverte = false; };
	TArray<FPorte> Portes;
	TArray<FBox> Maisons;                                     // plan, m
	TArray<FTransform> ChaisesBase;
	TArray<float> Arrets;
	TArray<FVector> Sieges;                                   // repère de la voiture, m
	double BoutX = 96.0;
	float VitesseTram = 6.f;
	TArray<FVector2D> Transversales;                          // chaussées des rues transversales (x0, x1), m
	struct FLieuG { FString Nom, Texte; FVector2D P; bool bVu = false; };
	TArray<FLieuG> Lieux;
	bool bLieuxLus = false;
	int32 Trouves = 0;
	float TTitre = 1e3f, Horloge = 0.f, Heure = 9.5f, ProchainCri = 2.f, Dedans = 0.f, NuitEcrite = -1.f;
	int32 ABord = INDEX_NONE, Assis = INDEX_NONE;             // voiture occupée ; siège
	FString InviteF;

	TSharedPtr<class SWidget> Ecran;
	TWeakObjectPtr<APlayerController> PC;
	TWeakObjectPtr<ACharacter> Perso;

	// essai automatique
	struct FVue { FString Nom, Action; FVector P = FVector::ZeroVector; float Cap = 0.f, Tangage = 0.f, Heure = 10.f, Champ = 70.f, Duree = 4.f, Elan = 0.f, Pas = 1.f; int32 Images = 1; };
	TArray<FVue> Vues;
	FString Dossier, Mesures;
	int32 IVue = INDEX_NONE, NbPris = 0, NbDt = 0;
	float TVue = 0.f, SommeDt = 0.f, SommeGpu = 0.f, SommeJeu = 0.f, SommeRendu = 0.f;
	bool bFeteCaleche = false, bFeteBal = false;
	float TPose = 0.f;                 // temps depuis le début de la vue (TVue repart à chaque image)
	int32 NbF = 0;                     // essai « tramF » : appuis déjà donnés sur la touche F
	bool bPris = false;
};
