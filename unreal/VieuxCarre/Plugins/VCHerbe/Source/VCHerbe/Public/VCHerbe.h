// Herbe, fleurs et feuilles mortes de la grande carte L_Monde, semées autour de la caméra par cases de 50 m d'après Data/monde/herbe
// (tools/herbe_monde.py, réglages monde/commun/herbe.json). Rien n'est enregistré dans le niveau ; même place, même herbe.
// Le tirage se fait hors du fil du jeu ; une à quatre cases sont posées par image. `vc.Herbe 0` l'ôte, `vc.HerbeDensite 0.5` l'éclaircit.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCHerbe.generated.h"

class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UStaticMesh;

/** Acteur vide qui porte les cases d'herbe. */
UCLASS()
class AVCHerbePorteur : public AActor
{
	GENERATED_BODY()
public:
	AVCHerbePorteur();
};

/** Un bloc de 500 m : hauteurs et densités tous les 2 m, lues au premier besoin (sur n'importe quel fil). */
struct FVCHerbeBloc
{
	FString Fichier;
	double X = 0, Y = 0, Pas = 2;
	int32 Bas = 0, N = 0;
	TArray<uint8> D;
	FCriticalSection Verrou;
	bool bLu = false;

	void Charger();
	double Haut(int32 I, int32 J) const;
	uint8 Octet(int32 Couche, int32 I, int32 J) const { return D[(2 + Couche) * N * N + J * N + I]; }
	/** Hauteur (m) du sol, sur les triangles du maillage de tools/socle_maillages.py. */
	double Z(double PX, double PY) const;
	float Poids(int32 Couche, double PX, double PY) const;
};

struct FVCHerbeTapis
{
	TArray<FString> Pres, Loin;
	int32 Couche = 0;                    // 0 herbe, 1 litière, 2 culture
	float Densite = 1.f, Emin = 1.f, Emax = 1.f, Taches = 0.f;
	float Rang = 0.f, Part0 = 0.f, Part1 = 1.f;          // culture : écart des rangs (m, 0 sans) et part des parcelles
	bool bMatiere = false;
	FLinearColor Teinte = FLinearColor::White;
	float Clair = 1.f, Saturation = 1.f;
};

struct FVCHerbePlan
{
	TArray<FVCHerbeTapis> Tapis;
	TArray<TArray<int32>> Milieux;
	TMap<FIntPoint, TSharedPtr<FVCHerbeBloc, ESPMode::ThreadSafe>> Blocs;
	double Theta = 0, CarteX = 0, CarteY = 0, VilleX = 0, VilleY = 0, Taille = 500;
	double Pres = 38, Loin = 150, Ombre = 18;          // m

	FVector Monde(double X, double Y, double Z) const;
	FVector2D Carte(const FVector& P) const;
};

/** Un lot de copies d'une case : tapis, variante, et les places relatives au milieu de la case. */
struct FVCHerbeLot { int32 Tapis = 0, Variante = 0; TArray<FTransform> T; };
struct FVCHerbeSemis { FIntPoint Case; FVector Centre = FVector::ZeroVector; TArray<FVCHerbeLot> Lots; };

struct FVCHerbeCase
{
	bool bPrete = false, bPres = false;
	FVector Centre = FVector::ZeroVector;
	TArray<FVCHerbeLot> Lots;
	TArray<TWeakObjectPtr<UInstancedStaticMeshComponent>> CPres, CLoin;
};

UCLASS()
class UVCHerbeSousSysteme : public UTickableWorldSubsystem
{
	GENERATED_BODY()
public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& W) override;
	virtual void Deinitialize() override;
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UVCHerbeSousSysteme, STATGROUP_Tickables); }

private:
	bool LirePlan();
	UStaticMesh* Maille(const FString& Chemin);
	UInstancedStaticMeshComponent* Copies(const FVCHerbeCase& C, const FVCHerbeLot& L, const TArray<FTransform>& T, bool bLoin, double Debut, double Fin, bool bOmbre);
	void Oter(TArray<TWeakObjectPtr<UInstancedStaticMeshComponent>>& L);
	void Vider();

	TSharedPtr<FVCHerbePlan, ESPMode::ThreadSafe> Plan;
	TSharedPtr<TQueue<TSharedPtr<FVCHerbeSemis, ESPMode::ThreadSafe>, EQueueMode::Mpsc>, ESPMode::ThreadSafe> Semis;
	TMap<FIntPoint, FVCHerbeCase> Cases;
	int32 EnCours = 0;
	float Densite = 1.f;

	UPROPERTY(Transient) TObjectPtr<AVCHerbePorteur> Porteur;
	UPROPERTY(Transient) TMap<FString, TObjectPtr<UStaticMesh>> Mailles;
	UPROPERTY(Transient) TMap<FString, TObjectPtr<UMaterialInstanceDynamic>> Matieres;
};
