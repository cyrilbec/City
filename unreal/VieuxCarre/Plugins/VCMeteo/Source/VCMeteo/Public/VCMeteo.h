// Temps qu'il fait (voir docs/UNREAL.md, « Météo ») : réglages de Data/meteo.json, fondus d'un temps à l'autre.
//  - brume, ciel et soleil : l'acteur Brume, le soleil et la lumière du ciel sont multipliés, jamais remplacés (la touche N garde la main sur jour et nuit) ;
//  - halos : diffusion des lampes de nuit dans l'air ;
//  - sols et murs : MPC_Ville.Humide et MPC_Meteo, lus par les matériaux (materiaux_ue.py) ;
//  - abri : hauteur des toits vue de dessus autour de la caméra (RT_Abri) : ni pluie ni mouillé sous les galeries ;
//  - pluie : traits et éclaboussures calculés par la carte graphique (meteo.py), sons par vc.sons.pluie.
// Console : vc.meteo <nom ou numéro> [immediat] ; vc.meteo.regle <grandeur> <valeur> [...] : essai en direct, rien n'est enregistré.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCMeteo.generated.h"

class AExponentialHeightFog;
class APostProcessVolume;
class UInstancedStaticMeshComponent;
class ULightComponent;
class UMaterialInstanceDynamic;
class UMaterialParameterCollection;
class USceneCaptureComponent2D;
class USkyLightComponent;
class UTextureRenderTarget2D;

/** Grandeurs d'un temps, une valeur de jour et une de nuit ; tout se fond linéairement. */
struct FVCTemps
{
	FString Id, Nom, Aide;
	TMap<FName, FVector2f> V;
};

UCLASS()
class VCMETEO_API UVCMeteoSousSysteme : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	static UVCMeteoSousSysteme* Obtenir(const UObject* Contexte);
	virtual void OnWorldBeginPlay(UWorld& W) override;
	virtual void Deinitialize() override;
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override;
	virtual bool DoesSupportWorldType(const EWorldType::Type T) const override;

	/** Choix du menu : les temps du fichier, puis « Changeant ». */
	int32 Nombre() const { return Temps.Num() ? Temps.Num() + 1 : 0; }
	int32 GetChoix() const { return Choix; }
	FString Nom(int32 i) const;
	FString Aide(int32 i) const;
	void Choisir(int32 i, bool bImmediat = false, bool bEnregistre = true);
	bool ChoisirNom(const FString& N, bool bImmediat);
	/** Essai : remplace une grandeur du temps en cours. */
	void Regle(FName N, float V) { Valeur.Add(N, FVector2f(V, V)); Cible.Add(N, FVector2f(V, V)); }
	float GetPluie() const { return Lu(TEXT("pluie")); }

private:
	bool Charger();
	void Trouver();
	void Vise(int32 i, bool bImmediat);
	float Lu(FName N, float Defaut = 0.f) const;
	void Applique(float Dt, const FVector& Cam);
	void Halos(float K);
	void Abri(const FVector& Cam);
	void Precipitations(const FVector& Cam);
	void Pret(UWorld& W);
	void Lune(const FVector& Cam);
	bool Dedans(const FVector& P) const;

	TArray<FVCTemps> Temps;
	TMap<FName, FVector2f> Depart, Cible, Valeur;
	int32 Choix = 0, Courant = 0;
	float Fondu = 1.f, Duree = 12.f, Changer = 0.f, Nuit = 0.f, Interieur = 0.f;
	bool bPret = false, bActif = false, bAbriPret = false, bMonde = false;
	double ProchaineRecherche = 0.0;
	int32 Attendu = INDEX_NONE;                     // temps choisi avant l'arrivée de la ville (grande carte)
	double ProchainVolume = 0.0, ProchainesLampes = 0.0, ProchainEclair = 0.0, Eclair = -10.0;
	float HaloPose = -1.f;
	FVector CentreAbri = FVector(1e9);
	double DernierAbri = 0.0;

	struct FBase { float Lue = -1.f, Ecrite = -1.f; float Suit(float Actuelle) { if (Ecrite < 0.f || !FMath::IsNearlyEqual(Actuelle, Ecrite, 1e-4f * FMath::Max(1.f, Ecrite))) Lue = Actuelle; return Lue; } };
	FBase Soleil, Ciel;
	struct FBrume { float Densite = 0, Chute = 0, Debut = 0, Distance = 0, Diffusion = 0; FLinearColor Teinte = FLinearColor::White, Lueur = FLinearColor::Black; } Brume0;
	TArray<FBox> Interieurs;
	double LuneCap = -110.0, LuneSite = 22.0, LunePhase = 0.7, LuneRayon = 0.014;

	UPROPERTY() TObjectPtr<AActor> Porteur;
	UPROPERTY() TObjectPtr<class ADirectionalLight> ClairDeLune;
	UPROPERTY() TObjectPtr<class ADirectionalLight> LueurNuit;
	UPROPERTY() TObjectPtr<APostProcessVolume> Etalonnage;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Traits;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Eclats;
	UPROPERTY() TObjectPtr<USceneCaptureComponent2D> Vue;
	UPROPERTY() TObjectPtr<UTextureRenderTarget2D> Toits;
	UPROPERTY() TObjectPtr<UMaterialParameterCollection> Ville;
	UPROPERTY() TObjectPtr<UMaterialParameterCollection> Meteo;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> Etoiles;
	TWeakObjectPtr<class UExponentialHeightFogComponent> Brume;
	TWeakObjectPtr<ULightComponent> LumiereSoleil;
	TWeakObjectPtr<USkyLightComponent> LumiereCiel;
	TWeakObjectPtr<class USkyAtmosphereComponent> Voute;
	FLinearColor VouteLue = FLinearColor::White, VouteEcrite = FLinearColor(-1, -1, -1);
	TArray<TWeakObjectPtr<ULightComponent>> Lampes;
	TWeakObjectPtr<APostProcessVolume> VolumeNuit;   // PP_Nuit : exposition du soir, que « expo » décale
	float Etoiles0 = 1.5f, Lune0 = 4.f;
};
