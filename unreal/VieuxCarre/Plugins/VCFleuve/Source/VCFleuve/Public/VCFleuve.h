// Route du fleuve : tout ce qui n'est pas dans le niveau (sol, route, eau, ciel) est posé au démarrage d'après Data/fleuve/fleuve.json
// (tools/fleuve_plan.py) : bâtiments, canne, arbres, herbes, bêtes, gens, sons, lampes, bateau à aubes ; l'heure du jour ; les voitures
// qu'on prend (F) et les passages vers les autres lieux (E). Voir docs/FLEUVE.md.
#pragma once

#include "CoreMinimal.h"
#include "Dom/JsonObject.h"
#include "GameFramework/Actor.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCVehicule.h"
#include "VCFleuve.generated.h"

class ACameraActor;
class ACharacter;
class APlayerController;
class APostProcessVolume;
class UAnimSequence;
class UAudioComponent;
class UBoxComponent;
class UDirectionalLightComponent;
class UExponentialHeightFogComponent;
class UInstancedStaticMeshComponent;
class UMaterialParameterCollection;
class UPointLightComponent;
class USkeletalMeshComponent;
class USkyLightComponent;
class UStaticMeshComponent;
class SWidget;

/** Acteur vide qui porte des composants posés à l'exécution. */
UCLASS()
class AVCFleuvePorteur : public AActor
{
	GENERATED_BODY()
public:
	AVCFleuvePorteur();
};

struct FVCFleuveLampe { TWeakObjectPtr<UPointLightComponent> L; float W = 10.f; bool bToujours = false, bJour = false; };
struct FVCFleuveLieu { FString Nom, Texte; FVector2D P; bool bVu = false; };
struct FVCFleuveGens { TWeakObjectPtr<USceneComponent> Q; FString Quand; };
struct FVCFleuveMarcheur
{
	TWeakObjectPtr<USkeletalMeshComponent> Corps, Chien;
	TArray<FVector2D> Pts;
	FVector2D P;
	int32 Vers = 1, Sens = 1;
	float V = 1.f, Cap = 0.f, Z = 0.f;
	FString Quand;
};
struct FVCFleuveVol { FVector C; float R = 20.f, V = 0.2f, Phase = 0.f; TWeakObjectPtr<USceneComponent> Q; };
struct FVCFleuveBande { FVector A, B; float V = 9.f, T = 0.f; TWeakObjectPtr<UInstancedStaticMeshComponent> Ism; TArray<FVector> Ecarts; };
struct FVCFleuveBete
{
	FString M, Quand;
	FVector P0, P;
	float Cap0 = 0.f, Cap = 0.f, Fuit = 9.f, E = 1.f, T = 0.f, Phase = 0.f;
	int32 Etat = 0;
	bool bEnvol = false;
	TWeakObjectPtr<UStaticMeshComponent> Corps, Vol;
};
struct FVCFleuveLuciole { FVector P; float Phase; };
struct FVCFleuveAuto
{
	TSharedPtr<FJsonObject> Def;
	TUniquePtr<FVCVehicule> V;
	TWeakObjectPtr<UBoxComponent> Boite;
	bool bPhares = false;
};
struct FVCFleuvePassage { FVector2D P; float R = 8.f; FString Nom, Carte; int32 Lieu = 0; };
struct FVCFleuveSon { TWeakObjectPtr<UAudioComponent> C; float Vol = 1.f; FString Quand; };

UCLASS()
class VCFLEUVE_API UVCFleuveSousSysteme : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& W) override;
	virtual void Deinitialize() override;
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override;

	void ReglerHeure(float H) { Heure = FMath::Fmod(H + 24.f, 24.f); NuitEcrite = -1.f; }

	// ---- lus par le dessin
	float TitreAlpha() const;
	FString Titre, SousTitre;
	const FString& Invite() const { return InviteF; }
	/** Compteur en voiture, vide à pied. */
	FString Compteur() const;

private:
	static FVector Ue(double X, double Y, double Z) { return FVector(X * 100.0, -Y * 100.0, Z * 100.0); }
	static FVector Plan(const FVector& P) { return FVector(P.X / 100.0, -P.Y / 100.0, P.Z / 100.0); }

	void PoserDecor(const FJsonObject& O);
	void PoserVie(const FJsonObject& O);
	void PoserAutos(const FJsonObject& O);
	UStaticMeshComponent* Piece(const FString& Nom, USceneComponent* Parent, const FTransform& T);
	UInstancedStaticMeshComponent* Copies(const FString& Nom, int32 Perso = 0);
	UBoxComponent* Boite(const FVector& Centre, const FVector& Demi, const FRotator& R);
	USkeletalMeshComponent* Gens(const FString& Nom, USceneComponent* Parent, const FVector& P, float Lacet);
	USkeletalMeshComponent* Animal(const FString& Espece, const FString& Robe, const FVector& P, float Lacet);
	UAudioComponent* Son(const FString& Nom, const FVector& P, float Volume, float Rayon, float Portee, USceneComponent* Parent = nullptr);
	void Sonner(const FString& Nom, const FVector& P, float Volume, float Portee, float Grave = 1.f);
	float Sol(double X, double Y, double Haut) const;

	void TickHeure(float Dt);
	void TickVie(float Dt);
	void TickBetes(float Dt, const FVector& J);
	void TickVapeur(float Dt, const FVector& J);
	void TickTrafic(float Dt);
	void TickConduite(float Dt);
	void TickLieux(float Dt);
	void TickSons(float Dt);
	void TickEssai(float Dt);
	void TickEssaiDepart(float Dt);
	void Actionner();
	void Monter(int32 i);
	void Descendre();
	void Garer(FVCFleuveAuto& A, bool bJoueur);
	void Camera(float Dt, bool bArriere);
	void Voyager(const FVCFleuvePassage& P);

	UPROPERTY() TObjectPtr<AVCFleuvePorteur> Porteur;
	UPROPERTY() TObjectPtr<AVCFleuvePorteur> Vapeur;
	UPROPERTY() TObjectPtr<ACameraActor> Cam;
	UPROPERTY() TObjectPtr<APostProcessVolume> Etalon;
	UPROPERTY() TObjectPtr<class UMaterialInstanceDynamic> Couchant;          // le sol et les arbres restent sombres quand le ciel rougit
	UPROPERTY() TObjectPtr<UMaterialParameterCollection> MpcVille;
	UPROPERTY() TMap<FString, TObjectPtr<UInstancedStaticMeshComponent>> Ism;

	TWeakObjectPtr<APlayerController> PC;
	TWeakObjectPtr<ACharacter> Perso;
	TWeakObjectPtr<UDirectionalLightComponent> Soleil;
	TWeakObjectPtr<USkyLightComponent> Ciel;
	TWeakObjectPtr<UExponentialHeightFogComponent> Brume;
	TWeakObjectPtr<class USkyAtmosphereComponent> Atmo;
	TWeakObjectPtr<UStaticMeshComponent> Etoiles, Roue;
	TSharedPtr<SWidget> Ecran;

	TArray<FVCFleuveLampe> Lampes;
	TArray<FVCFleuveLieu> Lieux;
	TArray<FBox> Maisons;
	TArray<TWeakObjectPtr<class ULocalFogVolumeComponent>> Brumes;
	TArray<FVCFleuveGens> Fixes;
	TArray<FVCFleuveMarcheur> Marcheurs;
	TArray<FVCFleuveVol> Mouettes, Vautours;
	TArray<FVCFleuveBande> Bandes;
	TArray<FVCFleuveBete> Betes;
	TArray<FVCFleuveLuciole> Lucioles;
	TArray<FVCFleuveAuto> Autos;
	TArray<FVCFleuvePassage> Passages;
	TArray<FVCFleuveSon> Sons, Fonds;
	TArray<FVector2D> Route;
	FVCFleuveAuto Trafic;
	FVector2D TraficP;
	double TraficS = 0.0;
	int32 TraficSens = 1;
	float TraficV = 0.f, TraficVMax = 12.f;

	double VapeurX = 0.0, VapeurY = 260.0, VapeurX0 = -1500.0, VapeurX1 = 1500.0;
	float VapeurV = 2.6f, Corne = 20.f;

	float Heure = 10.f, NuitEcrite = -1.f, Dedans = 0.f, Voute = 0.f, Horloge = 0.f, TTitre = 100.f, ProchainCri = 3.f;
	int32 Trouves = 0, AuVolant = INDEX_NONE;
	float OeilCap = 0.f, OeilZ = 0.f, TVol = 0.f;
	bool bArriereVue = false;
	FString InviteF;

	// essai automatique (-VCFleuveEssai=dossier)
	struct FVue { FString Nom, Action; FVector P; float Cap = 0, Tangage = 0, Heure = 10, Champ = 70, Duree = 4, Pluie = -1; double Bateau = -1e9; };
	TArray<FVue> Vues;
	FString Dossier, Mesures;
	int32 IVue = -1, NbDt = 0;
	float TVue = 0.f, TPose = 0.f, SommeDt = 0.f, SommeGpu = 0.f, TDepart = 0.f;
	bool bPris = false;
};
