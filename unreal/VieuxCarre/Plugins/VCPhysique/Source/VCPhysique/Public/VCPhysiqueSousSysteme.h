// Ragdoll actif (chantier M29, voir docs/UNREAL.md, « Ragdoll actif »).
//
// Le corps visible du joueur (composant Body de BP_Camille) garde son animation (ABP_Camille, inchangé) ; des corps Chaos de
// PA_CamillePhysique la suivent par les moteurs de leurs articulations (repère du parent). Selon la situation :
//   léger (permanent)  haut du corps, poids faible, l'accélération de la capsule est ajoutée aux corps ;
//   choc               impulsion à l'endroit touché, moteurs assouplis, retour en vc.physique.choc.duree ;
//   déséquilibre       gros choc : moteurs presque lâchés, gravité, bras écartés, puis reprise ;
//   à terre            grande chute : tous les corps simulés, la capsule suit le bassin ; puis relevé (face ou dos) depuis un mannequin
//                      masqué (VC_MeshReleve) mis dans ABP_Camille (SourceInter, InterAlpha) juste avant le tick des acteurs.
// Passants à moins de vc.physique.passants.distance : chocs légers seulement, quand le joueur les bouscule.
#pragma once

#include "CoreMinimal.h"
#include "Engine/HitResult.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCPhysiqueSousSysteme.generated.h"

class ACharacter;
class UAnimSequence;
class UPrimitiveComponent;
class UPhysicsAsset;
class USkeletalMeshComponent;

UCLASS()
class VCPHYSIQUE_API UVCPhysiqueSousSysteme : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;

	/** Choc sur le joueur : Point d'impact (monde), Vitesse = vitesse relative de l'obstacle vers lui (cm/s). */
	UFUNCTION(BlueprintCallable, Category = "Physique", meta = (WorldContext = "Contexte"))
	static void Choc(const UObject* Contexte, FVector Point, FVector Vitesse);

	/** Met le joueur en ragdoll avec cette vitesse (cm/s), puis relevé. */
	UFUNCTION(BlueprintCallable, Category = "Physique", meta = (WorldContext = "Contexte"))
	static void Tomber(const UObject* Contexte, FVector Vitesse);

	/** État en JSON (essais automatiques). */
	UFUNCTION(BlueprintCallable, Category = "Physique", meta = (WorldContext = "Contexte"))
	static FString Etat(const UObject* Contexte);

private:
	enum class EMode : uint8 { Coupe, Leger, Choc, Desequilibre, Terre, Releve };

	struct FPassant
	{
		TWeakObjectPtr<USkeletalMeshComponent> Mesh;
		TWeakObjectPtr<UPhysicsAsset> PhysAvant;
		FName Profil;
		FName Haut;
		float T = 0.f;
		uint8 Collision = 0;
		uint8 Transform = 0;
		bool bArticulations = false;
	};

	bool TrouverJoueur();
	bool Preparer();
	void Simuler(bool bOui);
	void Moteurs(float Force, float Amorti);
	void Poids(float P);
	void Gravite(bool bOui);
	void Oublier();
	void SurAvantActeurs(UWorld* W, ELevelTick Type, float Dt);
	UFUNCTION()
	void SurAtterrissage(const FHitResult& Hit);
	UFUNCTION()
	void SurBlocage(UPrimitiveComponent* Moi, AActor* Autre, UPrimitiveComponent* Comp, FVector Impulsion, const FHitResult& Hit);
	void RecevoirChoc(const FVector& Point, const FVector& Vitesse);
	void ATerre(const FVector& Vitesse);
	void TickTerre(float Dt);
	bool SolPour(const FVector& Bassin, FVector& Capsule) const;
	void CommencerReleve();
	void TickReleve(float Dt);
	void Finir();
	void Voisins(float Dt);
	void Bousculer(USkeletalMeshComponent* M, const FVector& Point, const FVector& Vitesse);
	void TickPassants(float Dt, bool bTous);

	TWeakObjectPtr<ACharacter> Perso;
	TWeakObjectPtr<USkeletalMeshComponent> Corps;
	TWeakObjectPtr<USkeletalMeshComponent> Releveur;

	UPROPERTY(Transient)
	TObjectPtr<UPhysicsAsset> Phys;
	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> ReleveFace;
	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> ReleveDos;
	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> Releve;

	EMode Mode = EMode::Coupe;
	bool bPret = false, bSimule = false, bGravite = false, bMarcheBloquee = false, bReleveDemande = false;
	float TMode = 0.f, PoidsCourant = 0.f, ForceCourante = -1.f;
	FName Racine;                     // premier os simulé en mode léger
	FVector PosPrec = FVector::ZeroVector, VitPrec = FVector::ZeroVector, VitPrec2 = FVector::ZeroVector, Acc = FVector::ZeroVector;
	FVector SolSur = FVector::ZeroVector;      // dernière place debout connue (capsule)
	FVector DerniereCapsule = FVector::ZeroVector, Repere = FVector::ZeroVector;
	float RepereT = 0.f;
	float Depuis = 0.f;
	float ZHaut = 0.f, DernierChoc = 10.f, Immobile = 0.f, AlphaReleve = 0.f, TempsVoisins = 0.f;
	int32 NbChocs = 0, NbChutes = 0;
	double CoutMs = 0.0, CoutSomme = 0.0;
	int32 CoutN = 0;
	TArray<FPassant> Passants;
	FDelegateHandle AvantActeurs;
	FString Dernier;
};
