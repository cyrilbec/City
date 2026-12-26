// Zone montagneuse (carte L_Montagne) : le niveau ne porte que le terrain, les eaux et le ciel ; la forêt, les rochers, les bâtiments,
// la vie, les sons et l'heure du jour sont posés au démarrage d'après Data/montagne (tools/montagne_plan.py). Voir docs/MONTAGNE.md.
#pragma once

#include "CoreMinimal.h"
#include "Dom/JsonObject.h"
#include "GameFramework/Actor.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCVehicule.h"
#include "VCMontagne.generated.h"

class ACameraActor;
class ACharacter;
class APlayerController;
class APostProcessVolume;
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
class AVCMontagnePorteur : public AActor
{
	GENERATED_BODY()
public:
	AVCMontagnePorteur();
};

struct FVCMontLampe { TWeakObjectPtr<UPointLightComponent> L; float W = 10.f, Phase = 0.f; bool bToujours = false, bJour = false, bFeu = false; };
struct FVCMontLieu { FString Nom, Texte; FVector2D P; bool bVu = false; };
struct FVCMontGens { TWeakObjectPtr<USceneComponent> Q; FString Quand; };
struct FVCMontMarcheur
{
	TWeakObjectPtr<USkeletalMeshComponent> Corps;
	TArray<FVector2D> Pts;
	FVector2D P;
	int32 Vers = 1, Sens = 1;
	float V = 1.f, Cap = 0.f, Z = 0.f;
	FString Quand;
};
struct FVCMontVol { FVector C; float R = 40.f, V = 0.1f, Phase = 0.f; TWeakObjectPtr<USceneComponent> Q; };
struct FVCMontBete
{
	FString M, Quand;
	FVector P0, P;
	float Cap0 = 0.f, Cap = 0.f, Fuit = 9.f, T = 0.f, Phase = 0.f;
	int32 Etat = 0;
	bool bEnvol = false;
	TWeakObjectPtr<UStaticMeshComponent> Corps, Vol;
};
struct FVCMontEmbrun { FVector C; float R = 4.f, H = 5.f, Phase = 0.f; };
struct FVCMontPassage { FVector2D P; float R = 6.f; FString Nom, Carte; };
struct FVCMontSon { TWeakObjectPtr<UAudioComponent> C; float Vol = 1.f; FString Quand; };
struct FVCMontTronc { FVector P; float R; };
/** Une feuille qui tombe (autour de la caméra, sous les arbres). */
struct FVCMontFeuille { FVector P = FVector::ZeroVector; float Sol = 0.f, V = 70.f, Phase = 0.f, Taille = 1.f, Age = 0.f; bool bVive = false; };
struct FVCMontFumee { FVector P; int32 N = 0; };

UCLASS()
class VCMONTAGNE_API UVCMontagneSousSysteme : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void OnWorldBeginPlay(UWorld& W) override;
	virtual void Deinitialize() override;
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override;

	void ReglerHeure(float H) { Heure = FMath::Fmod(H + 24.f, 24.f); NuitEcrite = -1.f; }
	/** Comparaisons de fluidité : montre, cache ou allège les lots dont le maillage commence par Prefixe (vis, rt, ombre, vent). */
	void ReglerLot(const FString& Prefixe, const FString& Quoi, bool bOui);

	// lus par le dessin
	float TitreAlpha() const;
	FString Titre, SousTitre;
	const FString& Invite() const { return InviteF; }

private:
	static FVector Ue(double X, double Y, double Z) { return FVector(X * 100.0, -Y * 100.0, Z * 100.0); }
	static FVector Plan(const FVector& P) { return FVector(P.X / 100.0, -P.Y / 100.0, P.Z / 100.0); }

	void PoserForet();
	void PoserDecor(const FJsonObject& O);
	void PoserVie(const FJsonObject& O);
	UStaticMeshComponent* Piece(const FString& Nom, USceneComponent* Parent, const FTransform& T);
	UInstancedStaticMeshComponent* Copies(const FString& Nom, const TArray<FTransform>& T, const TArray<float>* Teintes);
	UBoxComponent* Boite(const FVector& Centre, const FVector& Demi, const FRotator& R);
	USkeletalMeshComponent* Gens(const FString& Nom, const FVector& P, float Lacet);
	UAudioComponent* Son(const FString& Nom, const FVector& P, float Volume, float Rayon, float Portee);
	void Sonner(const FString& Nom, const FVector& P, float Volume, float Portee);
	float Sol(double X, double Y, double Haut) const;

	void TickHeure(float Dt);
	void TickVie(float Dt);
	void TickBetes(float Dt, const FVector& J);
	void TickProche(float Dt);
	void TickLieux(float Dt);
	void TickSons(float Dt);
	void TickEssai(float Dt);
	void TickAller(float Dt);
	void TickFeuilles(float Dt);
	void TickFumees(float Dt);
	void Actionner();

	UPROPERTY() TObjectPtr<AVCMontagnePorteur> Porteur;
	UPROPERTY() TObjectPtr<ACameraActor> Cam;
	UPROPERTY() TObjectPtr<APostProcessVolume> Etalon;
	UPROPERTY() TObjectPtr<UMaterialParameterCollection> MpcVille;
	UPROPERTY() TArray<TObjectPtr<UBoxComponent>> Troncs;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Embrun;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Feuillage;          // les feuilles qui tombent
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Fumee;

	TWeakObjectPtr<APlayerController> PC;
	TWeakObjectPtr<ACharacter> Perso;
	TWeakObjectPtr<UDirectionalLightComponent> Soleil;
	TWeakObjectPtr<USkyLightComponent> Ciel;
	TWeakObjectPtr<UExponentialHeightFogComponent> Brume;
	TWeakObjectPtr<class USkyAtmosphereComponent> Atmo;
	TWeakObjectPtr<UStaticMeshComponent> Etoiles, Roue;
	TSharedPtr<SWidget> Ecran;
	TSharedPtr<FVCVehicule> Auto;

	TArray<FVCMontLampe> Lampes;
	TArray<FVCMontLieu> Lieux;
	TArray<TSharedPtr<FJsonObject>> Maisons;
	TArray<TWeakObjectPtr<class ULocalFogVolumeComponent>> Brumes;
	TArray<float> BrumesK;
	TArray<FVCMontGens> Fixes;
	TArray<FVCMontMarcheur> Marcheurs;
	TArray<FVCMontVol> Vautours;
	TArray<FVCMontBete> Betes;
	TArray<FVCMontEmbrun> Embruns;
	TArray<FVCMontFeuille> Feuilles;
	TArray<FVCMontFumee> Fumees;
	TArray<bool> BrumesFixes;
	TArray<FVCMontPassage> Passages;
	TArray<FVCMontSon> Sons;
	TMap<FIntPoint, TArray<FVCMontTronc>> Grille;

	FQuat RoueQ = FQuat::Identity;
	float Couvert = 0.f, RoueA = 0.f, Heure = 10.f, NuitEcrite = -1.f, Dedans = 0.f, Horloge = 0.f, TTitre = 100.f, ProchainCri = 3.f, TTronc = 0.f;
	int32 NbCopies = 0;
	FVector Sur = FVector::ZeroVector;          // dernière position au sec
	FString InviteF;

	// essai automatique (-VCMontagneEssai=dossier)
	struct FVue { FString Nom, Action, Cmd; FVector P; float Cap = 0, Tangage = 0, Heure = 10, Champ = 70, Duree = 4, Pluie = -1; };
	TArray<FVue> Vues;
	FString Dossier, Mesures;
	int32 IVue = -1, NbDt = 0;
	float TVue = 0.f, SommeDt = 0.f, SommeGpu = 0.f, TAller = 0.f;
	bool bPris = false;
};
