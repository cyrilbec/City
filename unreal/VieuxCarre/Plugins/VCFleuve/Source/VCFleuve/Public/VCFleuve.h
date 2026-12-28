// Route du fleuve : tout ce qui n'est pas dans le niveau (sol, route, eau, ciel) est posé au démarrage d'après Data/fleuve/fleuve.json
// (tools/fleuve_plan.py) : bâtiments, canne, arbres, herbes, bêtes, gens, sons, lampes, bateau à aubes ; l'heure du jour ; les voitures
// qu'on prend (F) et les passages vers les autres lieux (E). Voir docs/FLEUVE.md.
// Dans la grande carte L_Monde (zone « fleuve » de Data/zones.json) : mêmes données posées à la place dite, étalées sur plusieurs images
// à l'approche et retirées au loin ; le soleil, le ciel, l'heure et l'exposition restent ceux de la ville ; pas de passages.
#pragma once

#include "CoreMinimal.h"
#include "Dom/JsonObject.h"
#include "GameFramework/Actor.h"
#include "Subsystems/WorldSubsystem.h"
#include "Templates/Function.h"
#include "VCVehicule.h"
#include "VCZones.h"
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
struct FStreamableHandle;

/** Acteur vide qui porte des composants posés à l'exécution. */
UCLASS()
class AVCFleuvePorteur : public AActor
{
	GENERATED_BODY()
public:
	AVCFleuvePorteur();
};

/** La voûte de l'allée de chênes, dans le plan (m) : « voute » de fleuve.json ; par défaut, la carte à part. */
struct FVCFleuveAllee { double X = 0.0, Y0 = -175.0, Y1 = 30.0, Demi = 13.0, Bord = 22.0, Z = 12.0; };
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
	bool bPhares = false, bCalee = false;          // bCalee : posée sur le sol du quartier (grande carte)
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
	/** Plan de la zone (m) -> monde (cm) ; Ue reste le repère du porteur, où sont posés les composants. */
	FVector Monde(double X, double Y, double Z) const { return Zone.Monde(Ue(X, Y, Z)); }
	/** Monde (cm) -> plan de la zone (m). */
	FVector Plan(const FVector& P) const { const FVector L = Zone.Local(P); return FVector(L.X / 100.0, -L.Y / 100.0, L.Z / 100.0); }

	// pose et retrait : tout de suite sur sa carte, étalés sur plusieurs images dans la grande carte
	void Poser();
	void Retirer();
	void Precharger(const FJsonObject& O);
	void Etaler(TFunction<void()> F);
	void ParElement(const FJsonObject& O, const TCHAR* Nom, TFunction<void(const TSharedPtr<FJsonValue>&)> F);
	void Avancer(double Budget);
	void Vider(double Budget);
	void TickHeureMonde(float Nuit);
	void Ombrer(float IL);

	void PoserBoites(const FJsonObject& O);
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
	void Recaler(float Dt);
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
	UPROPERTY() TObjectPtr<AVCFleuvePorteur> Nappes;          // les brumes du fleuve
	UPROPERTY() TObjectPtr<ACameraActor> Cam;
	UPROPERTY() TObjectPtr<APostProcessVolume> Etalon;
	UPROPERTY() TObjectPtr<APostProcessVolume> Ombrage;          // grande carte : sous les arbres, sans toucher à l'exposition du monde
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
	double EauZ = -0.45;                                // niveau du fleuve dans le plan (m) : « matiere_sol » / « eau_z »
	FVCFleuveAllee Allee;

	float Heure = 10.f, NuitEcrite = -1.f, Dedans = 0.f, Voute = 0.f, Horloge = 0.f, TTitre = 100.f, ProchainCri = 3.f, TRecale = 0.f;
	int32 Trouves = 0, AuVolant = INDEX_NONE;
	float OeilCap = 0.f, OeilZ = 0.f, TVol = 0.f;
	bool bArriereVue = false;
	FString InviteF;

	FVCZone Zone;                                       // sur sa carte : identité ; dans la grande carte : la place de Data/zones.json
	TSharedPtr<FJsonObject> Donnees;                    // fleuve.json, gardé tant que la zone est posée
	TArray<TFunction<void()>> AFaire;                   // les étapes de pose qui restent
	int32 Rang = 0;
	TSharedPtr<FStreamableHandle> Prepare;              // maillages, personnages et sons chargés en tâche de fond
	TArray<TWeakObjectPtr<AActor>> ARetirer;            // acteurs qu'on vide image après image
	TSet<FString> Decouverts;                           // lieux déjà nommés, gardés quand la zone est retirée
	bool bEtale = false, bIllisible = false;

	// essai automatique (-VCFleuveEssai=dossier)
	struct FVue { FString Nom, Action; FVector P; float Cap = 0, Tangage = 0, Heure = 10, Champ = 70, Duree = 4, Pluie = -1; double Bateau = -1e9; };
	TArray<FVue> Vues;
	FString Dossier, Mesures;
	int32 IVue = -1, NbDt = 0;
	float TVue = 0.f, TPose = 0.f, SommeDt = 0.f, SommeGpu = 0.f, TDepart = 0.f;
	bool bPris = false;
};
