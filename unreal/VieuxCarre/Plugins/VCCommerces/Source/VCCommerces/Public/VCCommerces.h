// Intérieurs des commerces et des appartements (docs/UNREAL.md, « Commerces et appartements ») : Data/commerces.json, écrit par unreal/scripts/commerces.py.
// Rien n'est dans le niveau. À l'approche : chargement asynchrone, puis pose étalée sur plusieurs images (coque, meubles en copies instanciées, vantaux,
// lampes, exposition, vendeur et clients) ; la fausse devanture de la ville est masquée le temps de la visite. En s'éloignant : tout est détruit et rendu à la mémoire.
// Console : vc.commerces.max <n> (0 : aucun intérieur) ; vc.commerces.rayon <cm> ; vc.commerces.etat ; vc.commerces.essai (passage des portes à la capsule).
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCCommerces.generated.h"

class UInstancedStaticMeshComponent;
class ULightComponent;
class UMaterialParameterCollection;
class UPostProcessComponent;
struct FStreamableHandle;

struct FVCObjets { FSoftObjectPath Maillage; TArray<float> Teinte; bool bSolide = false; TArray<FTransform> Copies; };
struct FVCLampe { FVector Pos; float Candelas = 0, Kelvin = 3000, Rayon = 700, Source = 6; FSoftObjectPath Profil; };
struct FVCGens { FSoftObjectPath Maillage, Anim, Objet; FTransform Pose; FLinearColor Teint = FLinearColor::White; float Debut = 0; bool bAssis = false; FVector Decalage = FVector::ZeroVector; FRotator Rotation = FRotator::ZeroRotator; };
struct FVCInterrupteur { FSoftObjectPath Maillage; FVector Pos; TArray<int32> Lampes; bool bEteint = false; };
struct FVCVantailCom { FString Nom; FSoftObjectPath Maillage; };

struct FVCSalle
{
	int32 Id = 0;
	FString Genre;
	FTransform Repere;
	FVector Porte = FVector::ZeroVector, Taille = FVector::ZeroVector;
	FSoftObjectPath Coque;
	TArray<FVCGens> Gens;            // vendeur au travail, clients
	TArray<FVCInterrupteur> Interrupteurs;
	TArray<TPair<FVector, FVector2D>> Sieges;            // place dans la salle ; lacet, hauteur d'assise
	TArray<FVCObjets> Objets;
	TArray<FVCLampe> Lampes;
	TArray<FVCVantailCom> Vantaux;
	TArray<FVector2D> Remplace;
	float ExpoJour = 8.5f, ExpoNuit = 9.5f, Blancs = 5500.f;

	// état
	int32 Etat = 0;                 // 0 absent, 1 chargement, 2 pose en cours, 3 présent
	int32 Etape = 0, Rang = 0;
	double Debut = 0.0;
	TSharedPtr<FStreamableHandle> Poignee;
	TArray<TWeakObjectPtr<AActor>> Acteurs;
	TArray<TWeakObjectPtr<ULightComponent>> LampesPosees;
	TWeakObjectPtr<UPostProcessComponent> Post;
	struct FMasquee { TWeakObjectPtr<UInstancedStaticMeshComponent> C; int32 I; FTransform T; };
	TArray<FMasquee> Masquees;
	double ProchainMasque = 0.0;
	int32 BaiesVues = 0;             // baies de la devanture trouvées dans la ville ; la case peut n'arriver qu'après la salle
};

UCLASS()
class VCCOMMERCES_API UVCCommercesSousSysteme : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual void OnWorldBeginPlay(UWorld& W) override;
	virtual void Deinitialize() override;
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override;
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual bool DoesSupportWorldType(const EWorldType::Type T) const override;
	void Etat() const;
	void Essai();
	/** Allume ou éteint la lampe `Cle` (identifiant de salle x 100 + rang ; étiquette vc_lampe de l'acteur de la salle). Appelée par VCInteractions, touche F. */
	UFUNCTION()
	bool BasculerLampe(int32 Cle);

private:
	bool Lire();
	double Distance(const FVCSalle& S, const FVector& P) const;
	void Demander(FVCSalle& S);
	bool Poser(FVCSalle& S);
	void Oter(FVCSalle& S);
	void Masquer(FVCSalle& S);
	void Eclairer(FVCSalle& S);

	TArray<FVCSalle> Salles;
	double Prochain = 0.0;
	float Nuit = 0.f, NuitPosee = -1.f;
	UPROPERTY() TObjectPtr<UMaterialParameterCollection> Ville;
};
