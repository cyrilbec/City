// Le rite de l'îlot des tambours (docs/BAYOU.md, « Rituel ») : pose le décor, les bougies, le feu, les participants et leurs tambours d'après « propre.rituel » de la fiche du bayou,
// la nuit (19 h 30 à 5 h) ; tout s'arrête et les têtes se tournent quand le joueur approche. Repère du plan : mètres, y vers le nord (Unreal : cm, y retourné).
#pragma once

#include "CoreMinimal.h"
#include "VCBayouRepere.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCRituel.generated.h"

class UAnimSequence;
class UAudioComponent;
class UInstancedStaticMeshComponent;
class ULocalFogVolumeComponent;
class UMaterialParameterCollection;
class UPointLightComponent;
class UPostProcessComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;

/** Une personne du rite. */
USTRUCT()
struct FVCRiteur
{
	GENERATED_BODY()
	UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> Mesh;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> Calme;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Habits;
	uint8 Role = 0;                  // 0 danse, 1 tambour, 2 mambo
	float Angle = 0.f, Rayon = 4.f;  // danse : place sur la ronde (radians, plan)
	FVector Place = FVector::ZeroVector;
	float Lacet = 0.f;               // cap du plan (radians) pendant le rite
	float Retard = 0.f, Calmer = 0.f, Tourner = 0.f, Seuil = 0.f, TCalme = 0.f;
	TArray<int32> OsCalme;           // pour chaque os du maillage, l'os du squelette dans le clip calme
	int32 Cou = INDEX_NONE, Tete = INDEX_NONE;
	float Tourne = 0.f, Leve = 0.f;  // lacet et tangage de la tête ajoutés (degrés, repère du composant)
	bool bVisible = false;
};

UCLASS()
class VCBAYOU_API UVCRituelSousSysteme : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& W) override;

	bool bInstalle = false;          // grande carte : rien n'est posé avant qu'on approche (VCBayouRepere)
	void Installer(UWorld& W);
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override;

	/** Part du volume des grillons et grenouilles que le rite laisse passer (1 loin ou de jour). */
	float Silence() const { return Calme; }
	/** Pas d'herbe sur la terre battue du rite (mètres du plan). */
	static bool SansHerbe(double X, double Y) { return FMath::Square(X - 562.0) + FMath::Square(Y - 546.0) < 13.0 * 13.0; }

private:
	bool Lire();
	void Poser(UWorld& W);
	void Personnes();
	void Animer(float Dt);
	void Flammes(float Dt, const FVector& Camera);
	void Finir(int32 Rang);                       // pose finale d'une personne : mélange vers le calme, tête
	static FVector Ue(const FVector& P) { return VCBayouRepere::Ue(P); }
	UStaticMeshComponent* Piece(const TCHAR* Nom, USceneComponent* Parent, const FVector& Pos, bool bOmbre = true);
	UInstancedStaticMeshComponent* Copies(const TCHAR* Nom, bool bOmbre, bool bRayons);
	UPointLightComponent* Lampe(const FVector& PlanPos, float Rayon, float Kelvin, float Vol, bool bOmbre);

	TSharedPtr<class FJsonObject> Fiche;
	UPROPERTY(Transient) TObjectPtr<AActor> Porteur;
	UPROPERTY(Transient) TArray<FVCRiteur> Gens;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Veve;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> VeveJour;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Asson;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> FlammesBougies;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> Voiles;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> Fumee;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> Etincelles;
	UPROPERTY(Transient) TArray<TObjectPtr<UPointLightComponent>> Lampes;
	UPROPERTY(Transient) TArray<TObjectPtr<ULocalFogVolumeComponent>> Brumes;
	UPROPERTY(Transient) TObjectPtr<UAudioComponent> Tambours;
	UPROPERTY(Transient) TObjectPtr<UAudioComponent> Crepite;
	UPROPERTY(Transient) TObjectPtr<UPostProcessComponent> Etalon;
	UPROPERTY(Transient) TObjectPtr<UMaterialParameterCollection> Mpc;

	struct FBraise { FVector P, V; float Age = 0.f, Vie = 1.f, Phase = 0.f, Taille = 1.f; };
	TArray<FBraise> Braises, Bouffees;
	struct FVoile { FVector P; float L, H, Phase; };
	TArray<FVoile> Langues;
	struct FFeu { int32 Genre; float Cd; float Phase; };
	TArray<FFeu> Feux;                            // une entrée par lampe : 0 feu, 1 bougies, 2 lanternes

	FVector Centre = FVector(562, 546, 0.6), Foyer = FVector(562, 545, 0.6);
	float Nuit = -1.f, Allume = 0.f, Calme = 1.f, Tambour = 0.f, Horloge = 0.f;
	float Alerte = 0.f, Loin = 0.f, Immobile = 0.f;
	bool bAlerte = false, bAccepte = false, bCache = false;
};
