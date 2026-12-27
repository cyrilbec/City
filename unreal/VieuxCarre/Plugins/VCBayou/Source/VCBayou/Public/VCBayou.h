// Vie du niveau L_Bayou (docs/BAYOU.md) : pose les plantes, les bêtes et les lampes d'après Data/bayou, fait avancer l'heure, conduit la barque.
// Repère du plan : mètres, x vers l'est, y vers le nord, eau à z = 0. Unreal : cm, y retourné, lacet opposé.
#pragma once

#include "CoreMinimal.h"
#include "VCBayouRepere.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCBayou.generated.h"

class ACharacter;
class APlayerController;
class APostProcessVolume;
class UAudioComponent;
class UCapsuleComponent;
class UDirectionalLightComponent;
class UExponentialHeightFogComponent;
class UInstancedStaticMeshComponent;
class ULocalFogVolumeComponent;
class UMaterialParameterCollection;
class UPointLightComponent;
class USkyAtmosphereComponent;
class USkyLightComponent;
class UStaticMeshComponent;

UCLASS(NotPlaceable, Transient)
class VCBAYOU_API AVCBayouPorteur : public AActor
{
	GENERATED_BODY()
public:
	AVCBayouPorteur();
};

struct FVCBete
{
	int32 Esp = 0, Ind = 0, Groupe = 0;
	uint8 Conduite = 0;
	uint8 Etat = 0;              // 0 tranquille, 1 fuit, 2 absent
	FVector P0, P;               // plan, mètres
	float Cap0 = 0.f, Cap = 0.f, Taille = 1.f, Phase = 0.f, T = 0.f, Vz = 0.f, Tangage = 0.f, Roulis = 0.f;
};

UCLASS()
class VCBAYOU_API UVCBayouSousSysteme : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& W) override;

	bool bInstalle = false;          // grande carte : rien n'est posé avant qu'on approche (VCBayouRepere)
	void Installer(UWorld& W);
	virtual void Deinitialize() override;
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override;

	void ReglerHeure(float A) { Heure = HeureVisee = FMath::Fmod(A + 24.f, 24.f); }
	float LireHeure() const { return Heure; }
	// ---- pour les histoires (VCHistoires)
	bool ABord() const { return bABord; }
	void MonterBarque();
	/** Fait quitter la barque sans chercher de berge : on est emmené ailleurs (scène d'histoire). */
	void Lacher();
	/** Remous dans l'eau autour de P (cm Unreal), tant qu'on l'appelle : plongeon, bête qui se débat. */
	void Remuer(const FVector& P, float Force) { RemueP = P; RemueF = Force; RemueReste = 0.15f; }
	/** Position (cm Unreal) et lacet (degrés Unreal) de la barque. */
	bool BarqueOu(FVector& P, float& Lacet) const;
	/** Amène la barque en P, cm Unreal (avec ceux qui sont dedans). */
	void PlacerBarque(const FVector& P, float Lacet);
	/** Commandes imposées pour l'image en cours (essai scripté). */
	void Piloter(float Gaz, float Barre) { PiloteGaz = Gaz; PiloteBarre = Barre; PiloteReste = 0.25f; }
	/** 1 : fanal normal ; 0 : éteint. */
	void Fanal_Regler(float K) { FanalK = K; }
	/** Le plan et la grille sont lus : les scènes peuvent se poser. */
	bool Pret() const { return NX > 0; }
	/** Personne ne regarde un essai et aucun titre n'est à l'écran. */
	bool Libre() const { return IVue < 0 && TTitre > 6.5f; }
	/** Texte au bas de l'écran (F, commandes de la barque). */
	FString Invite() const;
	/** Faux quand une caméra de scène (cinématique, dialogue) a la vue : rien de l'écran de jeu ne s'affiche. */
	bool VueDuJoueur() const;
	FString Titre, SousTitre;
	float TitreAlpha() const;

private:
	// données
	bool LireGrille();
	bool LirePlan();
	void Semer();
	float Sol(double X, double Y) const;         // hauteur du sol, m
	bool Tronc(double X, double Y) const;
	static FVector Ue(const FVector& P) { return VCBayouRepere::Ue(P); }
	static FVector Plan(const FVector& U) { return VCBayouRepere::Plan(U); }
	UStaticMeshComponent* Piece(const TCHAR* Nom, USceneComponent* Parent);
	UInstancedStaticMeshComponent* Copies(const FString& Nom, float Loin, bool bOmbre, bool bRayons);

	void TickHeure(float Dt);
	bool SurPlace() const;              // dans l'emprise (toujours vrai sur sa carte)
	void TickBarque(float Dt);
	void TickMarche(float Dt);
	void TickBetes(float Dt);
	void TickInsectes(float Dt);
	void TickHerbe();
	void TickVieChoses(float Dt);      // fumée des cheminées, cloche de la chapelle
	void TickLieux(float Dt);
	void TickSons(float Dt);
	void TickEssai(float Dt);
	void Embarquer();
	bool Debarquer();
	bool Libre(double X, double Y, float Lacet) const;
	void Dire(const FString& T, const FString& S = FString());
	friend class UVCFuneraillesSousSysteme;          // son titre à l'écran
	friend class UVCScenesBayouSousSysteme;          // le sol, les troncs, les titres
	friend class UVCFauneSousSysteme;                // le sol, les troncs (bêtes du village)
	friend class UVCObjetsSousSysteme;               // le sol, l'heure (objets à saisir du village)

	TArray<int16> Haut;
	TArray<uint8> Obst;
	int32 NX = 0, NY = 0;
	float Pas = 0.5f;

	UPROPERTY(Transient) TObjectPtr<AVCBayouPorteur> Porteur;
	UPROPERTY(Transient) TMap<FString, TObjectPtr<UInstancedStaticMeshComponent>> Ism;
	UPROPERTY(Transient) TObjectPtr<UMaterialParameterCollection> MpcBayou;
	UPROPERTY(Transient) TObjectPtr<UMaterialParameterCollection> MpcVille;
	UPROPERTY(Transient) TObjectPtr<APostProcessVolume> Etalon;
	UPROPERTY(Transient) TArray<TObjectPtr<UCapsuleComponent>> Troncs;
	UPROPERTY(Transient) TMap<FString, TObjectPtr<UAudioComponent>> Boucles;
	UPROPERTY(Transient) TObjectPtr<AVCBayouPorteur> Barque;
	UPROPERTY(Transient) TObjectPtr<UPointLightComponent> Fanal;
	UPROPERTY(Transient) TArray<TObjectPtr<UPointLightComponent>> Lampes;
	UPROPERTY(Transient) TArray<TObjectPtr<ULocalFogVolumeComponent>> Nappes;
	TArray<float> LampesW;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> Fumee;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Cloche;
	TArray<FVector> Cheminees;
	FVector PivotCloche = FVector::ZeroVector;
	float BattantAvant = 0.f, Branle = 0.f;
	UPROPERTY(Transient) TObjectPtr<class USoundAttenuation> PorteeCloche;
	TWeakObjectPtr<UDirectionalLightComponent> Soleil;
	TWeakObjectPtr<USkyLightComponent> Ciel;
	TWeakObjectPtr<USkyAtmosphereComponent> Voute;
	TWeakObjectPtr<UExponentialHeightFogComponent> Brume;
	TWeakObjectPtr<UStaticMeshComponent> Etoiles;

	struct FPied { FVector2f P; float R; };
	TMap<int32, TArray<FPied>> Touffes;       // plantes à hauteur de buste, par case de 2 m
	float Fourre(const FVector& P, const FVector& Avant) const;
	TArray<FVector3f> Cimes;                   // grands chênes et bosquets : x, y, rayon (m)
	float Couvert = 0.f;                       // ombre des arbres au-dessus de la caméra, 0..1, lissée
	TMultiMap<int32, FPied> Pieds;               // troncs par case de 10 m
	void PoserPieds(const FString& Nom, float X, float Y, float Cap, float Echelle);
	float ProchainPied = 0.f;

	// heure
	float Heure = 7.4f, HeureVisee = 7.4f, NuitEcrite = -1.f;
	bool bHeureLibre = true;

	// barque
	FVector2D BP = FVector2D::ZeroVector;
	float BLacet = 0.f, BV = 0.f, BW = 0.f, BRoulis = 0.f, BTang = 0.f, BLateral = 0.f;
	bool bABord = false, bPresBarque = false;
	FVector RemueP = FVector::ZeroVector;
	float RemueF = 0.f, RemueReste = 0.f;
	float PiloteGaz = 0.f, PiloteBarre = 0.f, PiloteReste = 0.f, FanalK = 1.f;
	float Refus = 0.f, TBord = 0.f;

	// marche
	FVector DernierBon = FVector::ZeroVector;
	float Remous = 0.f;

	TArray<FString> Especes;
	TArray<FVCBete> Betes;
	struct FInsecte { FVector P, V, Cible; float Phase, T; int32 Genre, Ind; };
	TArray<FInsecte> Insectes;
	FVector2D HerbeA = FVector2D(-1e6, -1e6);

	struct FLieuB { FString Nom, Texte; FVector2D P; float Cap; bool bVu = false; };
	TArray<FLieuB> Lieux;
	int32 Dernier = INDEX_NONE, Trouves = 0;
	float TTitre = 1e3f;
	TSharedPtr<class SWidget> Ecran;
	TWeakObjectPtr<APlayerController> PC;
	TWeakObjectPtr<ACharacter> Perso;
	float ProchainCri = 4.f, ProchaineRame = 2.f, Foulee = 0.f;
	FVector DernierPas = FVector::ZeroVector;
	void TickPas(float Dt);             // pas sur l'herbe ou sur le bois, rame quand la barque glisse
	double Horloge = 0.0;
	FVector Trace = FVector(0, 0, -1e5);
	FVector SommeMs = FVector::ZeroVector;

	// essai automatique (-VCBayouEssai=<dossier>)
	struct FVue { FString Console; float Avant = -1.f; float Cote = 0.f, Elan = 0.f, Pas = 0.2f; int32 Images = 1; FString Nom, Action; FVector P; float Cap = 0.f, Tangage = 0.f, Heure = 9.f, Champ = 80.f, Duree = 3.f; };
	TArray<FVue> Vues;
	bool bSauteVue = false;
	int32 NbPris = 0;
	FString Dossier;
	int32 IVue = -1;
	float TVue = 0.f, SommeDt = 0.f, SommeGpu = 0.f;
	int32 NbDt = 0;
	bool bPris = false;
	FString Mesures;
	TWeakObjectPtr<AActor> Camera;
};
