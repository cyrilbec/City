// Route du fleuve (docs/FLEUVE.md), posée par la base commune VCQuartier d'après Data/secteurs/fleuve.json (tools/fleuve_plan.py) : bâtiments,
// canne, arbres, herbes, lampes, lieux, sons et passages. Ici, ce qui n'est qu'à elle : bêtes, gens, bateau à aubes et brumes, heure du jour,
// ombres de l'allée, voitures qu'on prend (F), trafic et départ par les passages (E).
// Dans la grande carte L_Monde (zone « fleuve » de Data/zones.json) : le soleil, le ciel, l'heure et l'exposition restent ceux de la ville.
#pragma once

#include "CoreMinimal.h"
#include "VCQuartier.h"
#include "VCVehicule.h"
#include "VCFleuve.generated.h"

/** La voûte de l'allée de chênes, dans le plan (m) : « voute » de la fiche ; par défaut, la carte à part. */
struct FVCFleuveAllee { double X = 0.0, Y0 = -175.0, Y1 = 30.0, Demi = 13.0, Bord = 22.0, Z = 12.0; };
struct FVCFleuveLampe { TWeakObjectPtr<UPointLightComponent> L; float W = 10.f; bool bToujours = false, bJour = false; };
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
struct FVCFleuveSon { TWeakObjectPtr<UAudioComponent> C; float Vol = 1.f; FString Quand; };

UCLASS()
class VCFLEUVE_API UVCFleuveSousSysteme : public UVCQuartierSousSysteme
{
	GENERATED_BODY()

public:
	virtual void Deinitialize() override;
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override;
	virtual FString Compteur() const override;

	/** Ici, régler l'heure fait aussi réécrire la nuit (et la grande carte reprend l'heure de la ville). */
	virtual void ReglerHeure(float H) override { Super::ReglerHeure(H); NuitEcrite = -1.f; }

protected:
	virtual const TCHAR* Cle() const override { return TEXT("fleuve"); }
	virtual const TCHAR* Carte() const override { return TEXT("L_RouteFleuve"); }
	virtual const TCHAR* Option() const override { return TEXT("VCFleuve"); }
	virtual FString Collection() const override { return TEXT("/Game/Fleuve/Materiaux/MPC_Fleuve.MPC_Fleuve"); }
	virtual void Preparer(const FJsonObject& O) override;
	virtual void PoserPropre(const FJsonObject& O) override;
	virtual void Fini() override;
	virtual void ACharger(const FJsonObject& O, TFunctionRef<void(const FString&)> Ajoute) override;
	virtual void Vide() override;
	virtual bool PeutSeRetirer(const FVector& Joueur) const override;
	virtual void LampePosee(UPointLightComponent* L, const FJsonObject& Q) override;
	virtual void SonPose(UAudioComponent* C, const FJsonObject& Q) override;
	virtual bool PoserVue(const FVCVue& X) override;
	virtual FVector PositionEssai() const override;

private:
	void PoserVie(const FJsonObject& O);
	void PoserAutos(const FJsonObject& O);

	void TickHeure(float Dt);
	void TickHeureMonde(float Nuit);
	void Ombrer(float IL);
	void TickVie(float Dt);
	void TickBetes(float Dt, const FVector& J);
	void TickVapeur(float Dt);
	void TickTrafic(float Dt);
	void Recaler(float Dt);
	void TickConduite(float Dt);
	void TickSons(float Dt);
	void TickEssaiDepart(float Dt);
	void Actionner();
	void Monter(int32 i);
	void Descendre();
	void Garer(FVCFleuveAuto& A, bool bJoueur);
	void Camera(float Dt, bool bArriere);
	void Voyager(const FVCPassage& P);

	UPROPERTY(Transient) TObjectPtr<AVCQuartierPorteur> Vapeur;
	UPROPERTY(Transient) TObjectPtr<AVCQuartierPorteur> Nappes;          // les brumes du fleuve
	UPROPERTY(Transient) TObjectPtr<APostProcessVolume> Ombrage;          // grande carte : sous les arbres, sans toucher à l'exposition du monde
	UPROPERTY(Transient) TObjectPtr<class UMaterialInstanceDynamic> Couchant;          // le sol et les arbres restent sombres quand le ciel rougit

	TWeakObjectPtr<UStaticMeshComponent> Roue;
	TWeakObjectPtr<UInstancedStaticMeshComponent> Nuee;          // les lucioles

	TArray<FVCFleuveLampe> Lampes;
	TArray<FBox> Maisons;
	TArray<TWeakObjectPtr<class ULocalFogVolumeComponent>> Brumes;
	TArray<FVCFleuveGens> Fixes;
	TArray<FVCFleuveMarcheur> Marcheurs;
	TArray<FVCFleuveVol> Mouettes, Vautours;
	TArray<FVCFleuveBande> Bandes;
	TArray<FVCFleuveBete> Betes;
	TArray<FVCFleuveLuciole> Lucioles;
	TArray<FVCFleuveAuto> Autos;
	TArray<FVCFleuveSon> Sons, Fonds;
	TArray<FVector2D> Route;
	FVCFleuveAuto Trafic;
	double TraficS = 0.0;
	int32 TraficSens = 1;
	float TraficV = 0.f, TraficVMax = 12.f;

	double VapeurX = 0.0, VapeurY = 260.0, VapeurX0 = -1500.0, VapeurX1 = 1500.0;
	float VapeurV = 2.6f, Corne = 20.f;
	double EauZ = -0.45;                                // niveau du fleuve dans le plan (m) : « matiere_sol » / « eau_z »
	FVCFleuveAllee Allee;

	float Voute = 0.f, TRecale = 0.f, OeilCap = 0.f, OeilZ = 0.f, TDepart = 0.f;
	int32 AuVolant = INDEX_NONE;
};
