// Zone montagneuse (carte L_Montagne) : le niveau ne porte que le terrain, les eaux et le ciel. La forêt, les rochers, les bâtiments, les lampes,
// les sons et les lieux sont posés par la base commune VCQuartier d'après Data/secteurs/montagne.json (tools/montagne_plan.py) ; ici, la vie, les
// effets, l'heure du jour et ce qui arrête le joueur. Voir docs/MONTAGNE.md.
// Dans la grande carte L_Monde (zone « montagne » de Data/zones.json) : posée à la place dite à l'approche et retirée au loin ; le soleil, le ciel,
// l'heure, l'exposition et les réglages de console restent ceux de la ville ; pas de passages.
#pragma once

#include "CoreMinimal.h"
#include "VCQuartier.h"
#include "VCVehicule.h"
#include "VCMontagne.generated.h"

struct FVCMontLampe { TWeakObjectPtr<UPointLightComponent> L; float W = 10.f, Phase = 0.f; bool bToujours = false, bJour = false, bFeu = false; };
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
struct FVCMontSon { TWeakObjectPtr<UAudioComponent> C; float Vol = 1.f; FString Quand; };
struct FVCMontTronc { FVector P; float R; };
/** Une feuille qui tombe (autour de la caméra, sous les arbres). */
struct FVCMontFeuille { FVector P = FVector::ZeroVector; float Sol = 0.f, V = 70.f, Phase = 0.f, Taille = 1.f, Age = 0.f; bool bVive = false; };
struct FVCMontFumee { FVector P; int32 N = 0; };
/** Le lac, dans le plan (m) : « lac » de la fiche. Une ellipse (x, y, cap en degrés, demi-axes a et b), ou le contour s'il est donné ;
    z est le niveau de l'eau. Par défaut, le lac de la carte à part (tools/montagne_plan.py, LAC), un peu élargi. */
struct FVCMontLac { double X = 170.0, Y = -20.0, Cap = 12.0, A = 300.0, B = 180.0, Z = 0.0; TArray<FVector2D> Contour; };
/** D'où l'on cherche le sol (altitudes du plan, m) : « recherche_sol » de la fiche. */
struct FVCMontRecherche { double Arrivee = 66.0, Haut = 130.0, Bas = -20.0; };

UCLASS()
class VCMONTAGNE_API UVCMontagneSousSysteme : public UVCQuartierSousSysteme
{
	GENERATED_BODY()

public:
	UVCMontagneSousSysteme();
	virtual void Initialize(FSubsystemCollectionBase& Systemes) override;
	virtual void Deinitialize() override;
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override;
	virtual void ReglerHeure(float H) override { Super::ReglerHeure(H); NuitEcrite = -1.f; }
	/** Comparaisons de fluidité : montre, cache ou allège les lots dont le maillage commence par Prefixe (vis, rt, ombre, vent). */
	void ReglerLot(const FString& Prefixe, const FString& Quoi, bool bOui);

protected:
	virtual const TCHAR* Cle() const override { return TEXT("montagne"); }
	virtual const TCHAR* Carte() const override { return TEXT("L_Montagne"); }
	virtual const TCHAR* Option() const override { return TEXT("VCMontagne"); }
	virtual FString Collection() const override { return TEXT("/Game/Montagne/Materiaux/MPC_Montagne.MPC_Montagne"); }
	virtual void Preparer(const FJsonObject& O) override;
	virtual void PoserPropre(const FJsonObject& O) override;
	virtual void Fini() override;
	virtual void ACharger(const FJsonObject& O, TFunctionRef<void(const FString&)> Ajoute) override;
	virtual void Vide() override;
	virtual void LotPose(const FString& Nom, const FVCRegles& R, const TArray<FTransform>& T) override;
	virtual void LampePosee(UPointLightComponent* L, const FJsonObject& Q) override;
	virtual void SonPose(UAudioComponent* C, const FJsonObject& Q) override;

private:
	void PoserVoiture(const TSharedPtr<FJsonObject>& Q);
	void PoserEffets(const FJsonObject& O);
	void PoserVie(const FJsonObject& O);
	void Recaler(float Dt);

	void TickHeure(float Dt);
	void TickHeureMonde(float Nuit);
	void Ombrer(float IL);
	void TickNappes(bool bMeteo);
	void TickLampes(float Nuit, float Soir);
	void TickDedans();
	void TickCouvert();
	void TickVie(float Dt);
	void TickBetes(float Dt, const FVector& J);
	void TickProche(float Dt);
	void TickSons(float Dt);
	void TickAller(float Dt);
	void TickFeuilles(float Dt);
	void TickFumees(float Dt);
	void Actionner();

	UPROPERTY(Transient) TObjectPtr<APostProcessVolume> Ombrage;          // grande carte : sous les arbres, sans toucher à l'exposition du monde
	UPROPERTY(Transient) TArray<TObjectPtr<UBoxComponent>> Troncs;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> Embrun;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> Feuillage;          // les feuilles qui tombent
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> Fumee;

	TWeakObjectPtr<UStaticMeshComponent> Roue;
	TSharedPtr<FVCVehicule> Auto;

	TArray<FVCMontLampe> Lampes;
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
	TArray<FVCMontSon> Sons;
	TMap<FIntPoint, TArray<FVCMontTronc>> Grille;          // les troncs, rangés par carreaux de 8 m dans le repère du porteur

	FQuat RoueQ = FQuat::Identity;
	float Couvert = 0.f, RoueA = 0.f, TTronc = 0.f, TRecale = 0.f, TAller = 0.f;
	FVector Feu = FVector(1e9);                 // le foyer dont la lampe vacille (plan, m)
	FVector Sur = FVector::ZeroVector;          // dernière position au sec
	FVCMontLac Lac;
	FVCMontRecherche Recherche;
	bool bReglages = false, bAnnonce = false;
};
