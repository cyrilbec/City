// Zone montagneuse (carte L_Montagne) : le niveau ne porte que le terrain, les eaux et le ciel ; la forêt, les rochers, les bâtiments,
// la vie, les sons et l'heure du jour sont posés au démarrage d'après Data/montagne (tools/montagne_plan.py). Voir docs/MONTAGNE.md.
// Dans la grande carte L_Monde (zone « montagne » de Data/zones.json) : mêmes données posées à la place dite, étalées sur plusieurs images
// à l'approche et retirées au loin ; le soleil, le ciel, l'heure, l'exposition et les réglages de console restent ceux de la ville ; pas de passages.
#pragma once

#include "CoreMinimal.h"
#include "Dom/JsonObject.h"
#include "GameFramework/Actor.h"
#include "Subsystems/WorldSubsystem.h"
#include "Templates/Function.h"
#include "VCVehicule.h"
#include "VCZones.h"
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
struct FStreamableHandle;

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
/** Le lac, dans le plan (m) : « lac » de montagne.json. Une ellipse (x, y, cap en degrés, demi-axes a et b), ou le contour s'il est donné ;
    z est le niveau de l'eau. Par défaut, le lac de la carte à part (tools/montagne_plan.py, LAC), un peu élargi. */
struct FVCMontLac { double X = 170.0, Y = -20.0, Cap = 12.0, A = 300.0, B = 180.0, Z = 0.0; TArray<FVector2D> Contour; };
/** D'où l'on cherche le sol (altitudes du plan, m) : « recherche_sol » de montagne.json. */
struct FVCMontRecherche { double Arrivee = 66.0, Haut = 130.0, Bas = -20.0; };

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
	void TickNappes(bool bMeteo);
	void TickLampes(float Nuit, float Soir);
	void TickDedans();
	void TickCouvert();

	void PoserForet();
	void PoserLot(const FString& Fichier, const FString& Nom);
	void PoserBoites(const FJsonObject& O);
	void PoserDecor(const FJsonObject& O);
	void PoserVie(const FJsonObject& O);
	UStaticMeshComponent* Piece(const FString& Nom, USceneComponent* Parent, const FTransform& T);
	UInstancedStaticMeshComponent* Copies(const FString& Nom, const TArray<FTransform>& T, const TArray<float>* Teintes);
	UBoxComponent* Boite(const FVector& Centre, const FVector& Demi, const FRotator& R);
	USkeletalMeshComponent* Gens(const FString& Nom, const FVector& P, float Lacet);
	UAudioComponent* Son(const FString& Nom, const FVector& P, float Volume, float Rayon, float Portee);
	void Sonner(const FString& Nom, const FVector& P, float Volume, float Portee);
	float Sol(double X, double Y, double Haut) const;
	void Recaler(float Dt);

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
	UPROPERTY() TObjectPtr<APostProcessVolume> Ombrage;          // grande carte : sous les arbres, sans toucher à l'exposition du monde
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
	TWeakObjectPtr<UBoxComponent> AutoBoite;
	bool bAutoCalee = false;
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
	float Couvert = 0.f, RoueA = 0.f, Heure = 10.f, NuitEcrite = -1.f, Dedans = 0.f, Horloge = 0.f, TTitre = 100.f, ProchainCri = 3.f, TTronc = 0.f, TRecale = 0.f;
	int32 NbCopies = 0;
	FVector Sur = FVector::ZeroVector;          // dernière position au sec
	FVCMontLac Lac;
	FVCMontRecherche Recherche;
	FString InviteF;

	FVCZone Zone;                                       // sur sa carte : identité ; dans la grande carte : la place de Data/zones.json
	TSharedPtr<FJsonObject> Donnees;                    // montagne.json, gardé tant que la zone est posée
	TArray<TFunction<void()>> AFaire;                   // les étapes de pose qui restent
	int32 Rang = 0;
	TSharedPtr<FStreamableHandle> Prepare;              // maillages, personnages et sons chargés en tâche de fond
	TArray<TWeakObjectPtr<AActor>> ARetirer;            // acteurs qu'on vide image après image
	TSet<FString> Decouverts;                           // lieux déjà nommés, gardés quand la zone est retirée
	bool bEtale = false, bIllisible = false, bReglages = false, bAnnonce = false;

	// essai automatique (-VCMontagneEssai=dossier)
	struct FVue { FString Nom, Action, Cmd; FVector P; float Cap = 0, Tangage = 0, Heure = 10, Champ = 70, Duree = 4, Pluie = -1; };
	TArray<FVue> Vues;
	FString Dossier, Mesures;
	int32 IVue = -1, NbDt = 0;
	float TVue = 0.f, SommeDt = 0.f, SommeGpu = 0.f, TAller = 0.f;
	bool bPris = false;
};
