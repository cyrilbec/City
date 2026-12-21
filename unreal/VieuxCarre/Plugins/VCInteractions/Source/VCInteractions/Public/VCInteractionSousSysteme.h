// Interactions de Camille (chantier M6, voir docs/UNREAL.md, « Interactions de Camille »).
//
// Touche F (manette : bouton gauche de la croix des faces) près d'un point d'intérêt de `Data/interactions.json` (interactions.py points) :
//  - banc ou chaise libre (pas de figurant assis dessus, place libre devant) : Camille marche jusqu'au point de départ, puis un second
//    mannequin UEFN masqué (`VC_MeshInteraction`, créé ici, attaché au maillage du promeneur) joue les animations de banc du Game
//    Animation Sample (arrivée de face : fin de la marche, demi-tour, s'asseoir ; boucle assise ; se relever) ; `ABP_Camille` mélange sa
//    copie de pose à celle du mannequin du motion matching (`InterAlpha`). La racine des animations est verrouillée dans la pose et
//    rejouée ici sur la capsule (mouvement du personnage coupé, MOVE_None), recalée sur le siège pendant le demi-tour (« motion warping »
//    linéaire) ; le bassin de Camille est posé à `vc.interaction.bassin` cm au-dessus de l'assise (décalage vertical du composant enfant).
//    La robe (Chaos Cloth) touche alors l'environnement et une boîte invisible posée sur l'assise.
//  - rambarde : Camille se place face à la lisse, se penche, pose les coudes dessus (TwoBoneIK des bras dans ABP_Camille, cibles écrites
//    ici à chaque image, buste penché jusqu'à ce que le haut du bras atteigne le coude).
// F de nouveau, ou une touche de marche, la relève (ou la redresse). Pendant une conversation (greffon VCDialogue) elle se relève.
// La touche E reste au dialogue : F ne parle jamais, E ne fait jamais asseoir.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCInteractionSousSysteme.generated.h"

class UAnimSequence;
class UBoxComponent;
class UChildActorComponent;
class USkeletalMeshComponent;
class ACharacter;
class APlayerController;
class SWidget;

/** Acteur invisible : s'inscrit dans la pile d'entrées du contrôleur (liaison classique de F, non consommée) et porte la boîte de l'assise
 *  que touche la robe. Aucun Blueprint ni fichier d'entrées n'est modifié. */
UCLASS(NotPlaceable, Transient)
class VCINTERACTIONS_API AVCInteractionTouches : public AActor
{
	GENERATED_BODY()

public:
	AVCInteractionTouches();
	void Brancher(APlayerController* PC);
	APlayerController* GetControleur() const { return Controleur.Get(); }

	UPROPERTY(Transient)
	TObjectPtr<UBoxComponent> Siege;

private:
	void SurAction();
	TWeakObjectPtr<APlayerController> Controleur;
};

UCLASS()
class VCINTERACTIONS_API UVCInteractionSousSysteme : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;

	/** Touche F. */
	void Action();

	/** État en JSON (pour Python : unreal.VCInteractionSousSysteme.etat(monde)). */
	UFUNCTION(BlueprintCallable, Category = "Interactions", meta = (WorldContext = "Contexte"))
	static FString Etat(const UObject* Contexte);

	/** Comme la touche F. */
	UFUNCTION(BlueprintCallable, Category = "Interactions", meta = (WorldContext = "Contexte"))
	static void Agir(const UObject* Contexte);

	/** Points (JSON) d'un genre (banc, chaise, rambarde, ou vide : tous) à moins de Rayon cm de Pres, avec leur indice, la place de départ et
	 *  s'ils sont utilisables (raison sinon : occupe, encombre, rambarde introuvable...). */
	UFUNCTION(BlueprintCallable, Category = "Interactions", meta = (WorldContext = "Contexte"))
	static FString Points(const UObject* Contexte, const FString& Genre, FVector Pres, float Rayon);

	/** Lance l'interaction avec le point d'indice donné, même s'il n'est pas le plus proche ; faux s'il n'est pas utilisable. */
	UFUNCTION(BlueprintCallable, Category = "Interactions", meta = (WorldContext = "Contexte"))
	static bool Viser(const UObject* Contexte, int32 Indice);

private:
	enum class EEtat : uint8 { Libre, Approche, Entree, Assise, Sortie, Retour, AccApproche, AccTourne, AccEntree, Accoudee, AccSortie };
	enum class EGenre : uint8 { Banc, Chaise, Rambarde };
	struct FPoint
	{
		EGenre Genre = EGenre::Banc;
		FVector Pos = FVector::ZeroVector;    // sol, au droit du bassin (siège) ou de la place debout (rambarde)
		float Lacet = 0.f;                    // sens où regarde Camille assise ou accoudée
		float Siege = 45.f;                   // hauteur de l'assise au-dessus de Pos
		bool bTable = false;
	};
	struct FPlan                            // ce qu'il faut pour un point, calculé au choix
	{
		bool bOk = false;
		FString Raison;
		FVector Depart = FVector::ZeroVector; // capsule (xy) au début de l'animation, ou place devant la rambarde
		float LacetDepart = 0.f;
		FVector Bassin = FVector::ZeroVector; // assise : bassin visé (xy), z = dessus de l'assise
		FTransform W = FTransform::Identity;  // assise : repère de l'animation (composant du mannequin = racine(t) * W)
		FVector Lisse = FVector::ZeroVector;  // rambarde : dessus de la lisse, au droit de la place
	};

	bool TrouverCamille();
	void Brancher();
	void ChargerPoints();
	void RecenserAssis();
	bool PrepareMeshInter();
	FPlan Planifier(int32 I);
	int32 Proche(FPlan* Plan);
	bool Lancer(int32 I, const FPlan& P);
	bool ToucheMarche() const;
	bool EnConversation() const;
	void EcrireAbp();
	void Poser(const FTransform& CompMonde);
	FTransform Ideal(UAnimSequence* S, float T) const;
	void TickAssise(float Dt);
	void TickAccoude(float Dt);
	void Finir(const TCHAR* Pourquoi);
	void RobeEnvironnement(bool bOui);
	FString TexteInvite() const;
	FString EtatJson() const;

	TArray<FPoint> Pts;
	bool bPtsLus = false;
	TArray<FVector> Assis;                   // figurants assis (position de l'acteur)
	double ProchainRecensement = 0.0;
	double Horloge = 0.0;

	TWeakObjectPtr<ACharacter> Perso;
	TWeakObjectPtr<USkeletalMeshComponent> MeshMM;     // mannequin du motion matching (Mesh)
	TWeakObjectPtr<USkeletalMeshComponent> MeshInter;  // mannequin des interactions
	TWeakObjectPtr<UChildActorComponent> Enfant;       // composant « Camille »
	TWeakObjectPtr<USkeletalMeshComponent> Corps;      // Body de Camille
	TWeakObjectPtr<UActorComponent> Robe;
	TWeakObjectPtr<AVCInteractionTouches> Touches;
	FVector EnfantRel0 = FVector::ZeroVector;
	bool bPrerequis = false;

	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> AnimEntree;
	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> AnimBoucle;
	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> AnimSortie;
	UPROPERTY(Transient)
	TObjectPtr<UClass> ClasseAbp;

	EEtat Etat_ = EEtat::Libre;
	int32 Cible = INDEX_NONE;
	FPlan Plan;
	double TEtat = 0.0;
	float Alpha = 0.f, AlphaVise = 0.f;
	float AccAlpha = 0.f, AccVise = 0.f;
	float Penche = 0.f;                      // degrés
	int32 SignePenche = 0;                   // 0 inconnu (déterminé à la première image), 1 ou -1
	FVector2D Ecart = FVector2D::ZeroVector; // recalage au départ de l'animation (cm)
	float EcartLacet = 0.f;
	float OffZ = 0.f, OffZAssis = 0.f;
	bool bOffZMesure = false;
	float RapportJambes = 0.93f;
	int32 Etape = 0;                         // sous-étape de l'approche (point avant le départ)
	FString DernierMot;                      // dernier évènement (journal, état)
	TArray<FString> Historique;
	int32 Proposee = INDEX_NONE;             // point proposé à l'écran
	FPlan PlanPropose;
	double ProchainChoix = 0.0;
	TSharedPtr<SWidget> Invite;
	bool bArreterSortie = false;
	FVector AccMainG = FVector::ZeroVector, AccMainD = FVector::ZeroVector, AccCoudeG = FVector::ZeroVector, AccCoudeD = FVector::ZeroVector;
	FQuat AccBuste1 = FQuat::Identity, AccBuste2 = FQuat::Identity;
	FRotator PoignetG = FRotator::ZeroRotator, PoignetD = FRotator::ZeroRotator;
	float MesureBras = 0.f;                  // |épaule - coude visé| - longueur du bras (cm), dernière image
};
