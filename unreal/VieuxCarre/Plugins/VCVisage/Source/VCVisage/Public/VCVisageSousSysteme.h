// Visage vivant des passants (docs/UNREAL.md, « Visages vivants des passants »).
//
// Les têtes MetaHuman de la foule (blender/tetes_mh.py, blender/visage_mh.py) sont pesées sur les os de visage du squelette Rocketbox. Pour les
// passants à moins de vc.visage.distance de la caméra et à l'écran, ces os sont posés après l'animation (OnBoneTransformsFinalized, comme VCRegard,
// VCVivant et VCMetiers), par rapport à l'os de la tête : ce que les autres greffons font du cou, de la tête et des yeux est gardé.
//  - clignements (2 à 7 s, doubles parfois, fermeture 80 ms), aussi lors d'un grand mouvement des yeux ;
//  - saccades et fixations, paupières qui suivent le regard, yeux tournés autour du vrai centre du globe ;
//  - parole et rires : lèvres, mâchoire, joues et sourcils du clip en cours, relevés par tools/export_visage.py (Data/visage_clips.json), au temps du clip ;
//    pour l'interlocuteur de Camille, une piste de parole jouée le temps de sa réplique ;
//  - sourire léger quand Camille et lui se regardent (salut), plus franc s'il lève la main, ou selon l'émotion du dialogue ;
//  - souffle : le haut du buste, à moins de 5 m, pour ceux qui ne marchent pas et ne portent rien.
// Variables : vc.visage (1/0), vc.visage.distance (12 m), vc.visage.max (24), vc.visage.essai (0 ; 1 yeux fermés, 2 côté, 3 « a », 4 « o », 5 sourire, 6 rire).
#pragma once

#include "CoreMinimal.h"
#include "Math/RandomStream.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCVisageSousSysteme.generated.h"

class USkeletalMesh;
class USkeletalMeshComponent;

UCLASS()
class VCVISAGE_API UVCVisageSousSysteme : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;
	virtual void OnWorldBeginPlay(UWorld& InWorld) override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;

	/** Bilan en JSON (unreal.VCVisageSousSysteme.etat(monde)) : visages animés, qui parle, clips connus, temps moyen (ms par image). */
	UFUNCTION(BlueprintCallable, Category = "Visage", meta = (WorldContext = "Contexte"))
	static FString Etat(const UObject* Contexte);

private:
	static constexpr int32 NC = 16;       // canaux de Data/visage_clips.json (tools/export_visage.py, CANAUX)
	enum ECanal { Machoire, BasAvant, BasHaut, HautAvant, HautHaut, GDehors, GHaut, GAvant, DDehors, DHaut, DAvant, Joue, Sourcil, SourcilExt, CClin, Plisse };
	enum EOs
	{
		OTete, OOeilG, OOeilD, OMachoire, OLevreBas, OBasG, OBasD, OLangue, OLevreHaut, OHautG, OHautD, OCoinG, OCoinD, OCanG, OCanD, OJoueG, OJoueD,
		OSourcG, OSourcD, OSourcM, OSourcEG, OSourcED, OPaupHG, OPaupHD, OPaupBG, OPaupBD, OBuste, OCou, NOs
	};
	struct FPiste
	{
		int32 N = 0;
		bool bParole = false;
		TArray<uint8> D;
	};
	struct FGabarit                       // par maillage : os et pose de repos dans le repère du composant
	{
		int32 Os[NOs];
		FTransform Repos[NOs];
		FTransform InvTete;
		FVector Centre[2];                // centre des globes
		bool bMH = false;
	};
	struct FVisage
	{
		TWeakObjectPtr<USkeletalMeshComponent> Mesh;
		TSharedPtr<FGabarit> G;
		FDelegateHandle H;
		FRandomStream Hasard;
		float Dist2 = 0.f, Poids = 0.f;
		bool bVoulu = true, bSouffle = false;
		// clignement
		float ProchainClin = 1.f, TClin = -1.f, Clin = 0.f;
		bool bDouble = false;
		// yeux
		FVector2f Saccade = FVector2f::ZeroVector, SaccadeCible = FVector2f::ZeroVector;    // lacet (+ gauche), tangage (+ haut), degrés
		float ProchaineSaccade = .3f, ProchainEcart = 3.f;
		// clip
		TWeakObjectPtr<const UObject> Clip;
		const FPiste* Piste = nullptr;
		float C[NC] = {}, Depart[NC] = {};
		float Fondu = 0.f;
		// parole de l'interlocuteur de Camille
		bool bInterlocuteur = false;
		float TPiste = 0.f, PoidsParole = 0.f;
		// expression
		float Sourire = 0.f, SourireCible = 0.f, Mutuel = 0.f, Humeur = 0.f, Plis = 0.f;
		float Phase = 0.f;
		FVector2D PosPrec = FVector2D::ZeroVector;
		float Vitesse = 0.f;
	};

	void Charger();
	TSharedPtr<FGabarit> GabaritDe(USkeletalMeshComponent* M);
	void Recenser();
	void Choisir(const FVector& Camera, float Portee);
	void LireDialogue(float Dt);
	void Avancer(FVisage& V, float Dt, const FVector& TeteCamille, bool bCamille);
	void Poser(TWeakObjectPtr<USkeletalMeshComponent> Cle);
	void Lacher(FVisage& V);
	void ToutLacher();

	bool bCharge = false;
	TMap<FName, FPiste> Pistes;
	float Fps = 15.f, Echelles[NC];
	TArray<const FPiste*> Paroles;
	TMap<TWeakObjectPtr<USkeletalMesh>, TSharedPtr<FGabarit>> Gabarits;
	TArray<TWeakObjectPtr<USkeletalMeshComponent>> Connus;
	TMap<TWeakObjectPtr<USkeletalMeshComponent>, FVisage> Visages;
	double ProchainRecensement = 0.0, ProchainChoix = 0.0, ProchainDialogue = 0.0;
	double Horloge = 0.0;

	// dialogue (greffon VCDialogue, par réflexion : aucune dépendance)
	TWeakObjectPtr<AActor> Interlocuteur;
	int32 Tours = -1;
	double FinParole = 0.0;
	float SourireDialogue = 0.f;

	TWeakObjectPtr<USkeletalMeshComponent> CorpsCamille;
	double TempsPose = 0.0, Cumul = 0.0;
	int64 Images = 0;
	float MsMax = 0.f;
};
