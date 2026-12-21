// Évitement local des passants (chantier M4, voir docs/UNREAL.md, « Évitement des passants »).
//
// Les marcheurs (BP_Passant, écrits par unreal/scripts/foule.py) roulent sur un rail : une spline fermée `Chemin`, une distance `Dist`
// avancée à chaque image par leur Tick, qui pose le composant `Corps`. Ce sous-système du monde de jeu, qui passe APRÈS le Tick des
// acteurs (FTickableGameObject, entre TG_PostPhysics et TG_PostUpdateWork), leur ajoute, sans physique ni navigation et sans toucher
// au Blueprint :
//  - une sonde devant chaque groupe (un passant seul est un groupe d'un), espacée (une image sur `vc.foule.pas`, en décalé), qui lit une
//    grille de 4 m : Camille, les autres marcheurs (position et vitesse), les figurants debout (foule.py les tient à 0,75 m des lignes ;
//    les assis sont sur des sièges que les trajets contournent), les voitures et calèches qui roulent ;
//  - un écart latéral (cm, à droite de la ligne) choisi hors des personnes à venir et DANS la place libre que foule.py a inscrite dans la
//    spline (échelle Y : place à gauche, Z : à droite, en m, calculée contre les objets solides et le bord de la voie, obstacles.py) :
//    jamais dans un objet ; le `Corps` de chaque membre est reposé à sa place + l'écart ;
//  - une retenue (0 : allure normale, 1 : arrêt) quand aucun écart ne suffit, devant une voiture, ou le temps de s'écarter : la part
//    retenue de l'avance que le Blueprint vient de faire est retirée de `Dist` ; la cadence du pas suit (au moins 35 %) ; arrêté, le
//    marcheur joue son `AnimArret`, puis reprend `Anim`.
// L'écart revient à 0 en douceur quand la voie est libre. Les membres d'un groupe (étiquette vc_groupe=) reçoivent les mêmes valeurs.
// Sortie de blocage : un groupe arrêté plus de 2,5 s par d'autres passants ou un figurant (trottoir trop étroit pour se croiser) ignore
// les passants pendant 3 s et passe (au travers d'eux : défaut connu) ; devant Camille ou une voiture, il attend sans limite.
// Variables console : vc.foule.evitement (1/0), vc.foule.pas (sonde toutes les N images, 4), vc.foule.journal (1 : bilan toutes les 5 s).
//
// Quartier vivant (chantier M7, VCVivant.cpp, docs/UNREAL.md « Quartier vivant ») :
//  - devant Camille, les marcheurs gardent une distance personnelle (vc.vivant.camille.rayon) et s'écartent plus tôt (vc.vivant.camille.portee) ;
//    s'ils restent bloqués par elle, la distance se réduit peu à peu (ils se faufilent au lieu d'attendre sans fin) ;
//  - arrêts des marcheurs (zones d'arrêt de la spline) : devant une vitrine, le corps se tourne vers elle et la tête la parcourt ; un groupe
//    arrêté ailleurs se met face à face, un seul parle (gestes de discussion), les autres écoutent et le regardent ;
//  - figurants debout en discussion (vc_activite=discussion) : groupes de 2 à 4 près de Camille, tour de parole, clips de parole et d'écoute
//    changés à la fin de chaque boucle, têtes vers celui qui parle.
// Variables : vc.vivant (1/0), vc.vivant.rayon (m autour de Camille, 30).
#pragma once

#include "CoreMinimal.h"
#include "Math/RandomStream.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCFouleSousSysteme.generated.h"

class USplineComponent;
class USceneComponent;
class FDoubleProperty;
class FVCRegard;
class FVCMetiers;
class UAnimSequenceBase;
class USkeletalMeshComponent;

UCLASS()
class VCFOULE_API UVCFouleSousSysteme : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;

	/** Bilan en JSON (pour Python : unreal.VCFouleSousSysteme.bilan(monde)) : agents, groupes, temps moyen du Tick (ms), écarts en cours... */
	UFUNCTION(BlueprintCallable, Category = "Foule", meta = (WorldContext = "Contexte"))
	static FString Bilan(const UObject* Contexte);

	/** État du groupe d'un marcheur en JSON (écart et retenue actuels et visés, place libre, cause d'arrêt) ; "{}" s'il n'est pas suivi. */
	UFUNCTION(BlueprintCallable, Category = "Foule", meta = (WorldContext = "Contexte"))
	static FString EtatGroupe(const UObject* Contexte, const AActor* Acteur);

	/** Remet à zéro les compteurs de temps du bilan (et ceux du regard). */
	UFUNCTION(BlueprintCallable, Category = "Foule", meta = (WorldContext = "Contexte"))
	static void RemiseAZero(const UObject* Contexte);

	/** Regard de Camille et coups d'oeil des passants (chantier M3, VCRegard.h) en JSON : cible, angles, passants qui la regardent, temps (ms). */
	UFUNCTION(BlueprintCallable, Category = "Foule", meta = (WorldContext = "Contexte"))
	static FString EtatRegard(const UObject* Contexte);

	/** Vrai si ce marcheur fait partie de la part qui regarde Camille en la croisant (vc.regard.part, empreinte du nom). */
	UFUNCTION(BlueprintCallable, Category = "Foule")
	static bool EstRegardeur(const AActor* Acteur);

	/** Quartier vivant (M7) en JSON : marcheurs qui s'écartent devant Camille, distance minimale, arrêts devant les vitrines, conversations, temps (ms). */
	UFUNCTION(BlueprintCallable, Category = "Foule", meta = (WorldContext = "Contexte"))
	static FString EtatVivant(const UObject* Contexte);

	/** Remet à zéro les compteurs du quartier vivant (M7). */
	UFUNCTION(BlueprintCallable, Category = "Foule", meta = (WorldContext = "Contexte"))
	static void RemiseAZeroVivant(const UObject* Contexte);

	/** (M7) Serveurs, livreurs, balayeurs (VCMetiers) : nombres, étapes, distances à Camille, coût en millisecondes, en JSON. */
	UFUNCTION(BlueprintCallable, Category = "Foule", meta = (WorldContext = "Contexte"))
	static FString EtatMetiers(const UObject* Contexte);

	/** (M7) Remet à zéro les mesures des métiers. */
	UFUNCTION(BlueprintCallable, Category = "Foule", meta = (WorldContext = "Contexte"))
	static void RemiseAZeroMetiers(const UObject* Contexte);

	/** (M7) Commande d'essai pour un métier (vc_metier_id) : "etape=aller", "etape=pousse", "etape=coups", "table=<k>", "pause=<s>". */
	UFUNCTION(BlueprintCallable, Category = "Foule", meta = (WorldContext = "Contexte"))
	static bool CommandeMetier(const UObject* Contexte, int32 Id, const FString& Commande);

	virtual void Deinitialize() override;

private:
	struct FMembre
	{
		TWeakObjectPtr<AActor> Acteur;
		USceneComponent* Corps = nullptr;
		class USkeletalMeshComponent* Mesh = nullptr;
		double Cote = 0.0;
		double Avance = 0.0;
		FVector2D Pos = FVector2D::ZeroVector;
		FVector2D PosPrec = FVector2D::ZeroVector;
		FVector2D Vit = FVector2D::ZeroVector;
		bool bPosConnue = false;
		// M7 : corps tourné pendant un arrêt (vitrine, conversation)
		bool bTourne = false;
		float Lacet = 0.f, LacetV = 0.f;          // degrés, monde
	};
	struct FGroupe
	{
		TArray<FMembre> Membres;
		USplineComponent* Chemin = nullptr;
		bool bM4 = false;             // placé avec la place libre dans la spline (étiquette vc_m4)
		double CoteMin = 0.0, CoteMax = 0.0, AvanceMax = 0.0;
		double Ecart = 0.0, EcartCible = 0.0;
		double Retenue = 0.0, RetenueCible = 0.0;
		double Garde = 0.0;           // s avant de revenir sur la ligne (évite de zigzaguer)
		double PlaceG = 0.0, PlaceD = 0.0;    // cm, dernière sonde
		int32 Phase = 0;
		bool bMenace = false;
		bool bBloqueParGens = false;  // dernière sonde : arrêté par un passant ou un figurant (pas par Camille ni une voiture)
		double Bloque = 0.0;          // s passées arrêté par des gens
		double Faufile = 0.0;         // s restantes où le groupe ignore les autres passants (sortie d'un blocage)
		double DPrec = 0.0;           // Dist écrite à l'image précédente
		bool bDPrec = false;
		bool bArretM4 = false;        // joue son AnimArret à cause de la retenue
		uint8 Cause = 0;              // dernière sonde, retenue > 0,9 : 1 passant ou figurant, 2 Camille, 3 voiture
		double CauseDist = 0.0;       // cm devant
		// M7
		double BloqueCamille = 0.0;   // s arrêté par Camille
		bool bEcarteCamille = false;  // dernière sonde : s'écarte à cause d'elle
		uint8 ModeArret = 0;          // 0 rien, 1 vitrine, 2 conversation, 3 seul (arrêt au hasard)
		bool bArretM7 = false;
		double TArret = 0.0;
		FVector Vitrine = FVector::ZeroVector;
		FVector2D VitrineN = FVector2D::ZeroVector;
		int32 Orateur = 0;
		double ProchainOrateur = 0.0;
	};
	struct FEntite
	{
		FVector2D Pos;
		FVector2D Vit;
		float Rayon;
		int32 Groupe;                 // -1 : pas un marcheur
		uint8 Genre;                  // 0 personne, 1 voiture, 2 Camille
	};

	void Recense();
	void TickRegard(float Dt);
	// ---- quartier vivant (M7, VCVivant.cpp)
	void TickVivant(float Dt);
	struct FTete                      // tête (cou, tête, yeux Rocketbox) tournée vers un point, ajoutée à la pose finale
	{
		TWeakObjectPtr<class USkeletalMeshComponent> Mesh;
		FDelegateHandle H;
		int32 Os[4] = { INDEX_NONE, INDEX_NONE, INDEX_NONE, INDEX_NONE };
		FVector Vise = FVector::ZeroVector;
		bool bVoulu = false;
		float Poids = 0.f, PoidsV = 0.f, Lacet = 0.f, LacetV = 0.f, Tangage = 0.f, TangageV = 0.f;
		float MaxLacet = 60.f;
		// fondu entre deux clips (le composant d'un seul clip ne mélange pas) : pose brute de l'image précédente, figée au changement, puis
		// mélangée vers la nouvelle pendant FonduDuree (repère du composant)
		TArray<FTransform> Brut, Depart;
		float Fondu = 0.f, FonduDuree = 0.35f;
	};
	TMap<TWeakObjectPtr<class USkeletalMeshComponent>, FTete> Tetes;
	void VeutTete(class USkeletalMeshComponent* M, const FVector& Vise, float MaxLacet = 60.f);
	FTete* TeteDe(class USkeletalMeshComponent* M);
	void DemarreFondu(class USkeletalMeshComponent* M, float Duree = 0.35f);
	void TickTetes(float Dt);
	void SurTeteFinalise(TWeakObjectPtr<class USkeletalMeshComponent> Cle);
	void LacherTetes();
	struct FConvMembre
	{
		TWeakObjectPtr<AActor> Acteur;
		class USkeletalMeshComponent* Mesh = nullptr;
		bool bFemme = true;
		bool bParle = false;          // joue un clip de parole
		float PosPrec = 0.f;
		int32 Clips = 0;
		double ProchainVise = 0.0;
		int32 ViseQui = 0;
	};
	struct FConv
	{
		TArray<FConvMembre> Membres;
		FVector Centre = FVector::ZeroVector;
		int32 Orateur = 0;
		int32 Tours = 0;
		bool bVu = false;
		double FinTour = 0.0;         // le tour de parole passe à cet instant (les clips de parole durent ~30 s)
	};
	TMap<FString, FConv> Convs;       // clé : nom du premier membre
	double ProchainConv = 0.0;
	TArray<TWeakObjectPtr<AActor>> Discutants;   // figurants vc_activite=discussion (recensement)
	void RecenseConversations(const FVector& Camille);
	void TickConversations(float Dt, const FVector& Camille);
	void TickArrets(float Dt, const FVector& Camille);
	void JoueClip(class USkeletalMeshComponent* M, bool bFemme, bool bParle, uint32 Graine, bool bDebutHasard = false);
	UPROPERTY() TArray<TObjectPtr<class UAnimSequenceBase>> ParleF;
	UPROPERTY() TArray<TObjectPtr<class UAnimSequenceBase>> ParleM;
	UPROPERTY() TArray<TObjectPtr<class UAnimSequenceBase>> EcouteF;
	UPROPERTY() TArray<TObjectPtr<class UAnimSequenceBase>> EcouteM;
	bool bClipsLus = false;
	void ChargeClips();
	FRandomStream HasardM7{ 4242 };
	// mesures M7
	TSet<FString> EcartesCamille, ArretesCamille, ArretsVitrine, ArretsConversation;
	double DistMinCamille = 1e9;
	FString DistMinQui;
	int64 NbFaufileCamille = 0, NbToursParole = 0, NbClipsConv = 0;
	double TempsVivant = 0.0, TempsVivantMax = 0.0;
	int64 NbTicksVivant = 0;
	int32 NbConvActives = 0, NbMembresConv = 0, NbTetes = 0;
	TSharedPtr<FVCRegard> Regard;
	TSharedPtr<FVCMetiers> Metiers;             // (M7) serveurs, livreurs, balayeurs
	void TickMetiers(float Dt, const TArray<FEntite>* Ent);
	TArray<TWeakObjectPtr<AActor>> Musiciens;   // figurants vc_activite=musicien (regard de Camille)
	void Sonde(int32 G, const TArray<FEntite>& Ent, const TMap<FIntPoint, TArray<int32>>& Grille);
	static FIntPoint Case(const FVector2D& P) { return FIntPoint(FMath::FloorToInt(P.X / 400.0), FMath::FloorToInt(P.Y / 400.0)); }

	TArray<FGroupe> Groupes;
	TArray<FEntite> Fixes;            // figurants (immobiles), recensés avec les groupes
	struct FVoiture { TWeakObjectPtr<AActor> Acteur; USceneComponent* Corps = nullptr; float DemiLong = 230.f; float Avant = 0.f; FVector2D PosPrec = FVector2D::ZeroVector; bool bPos = false; };
	TArray<FVoiture> Voitures;
	UClass* ClassePassant = nullptr;
	UClass* ClasseFigurant = nullptr;
	UClass* ClasseVoiture = nullptr;
	FDoubleProperty* PDist = nullptr;
	FDoubleProperty* PVitesse = nullptr;
	FDoubleProperty* PCote = nullptr;
	FDoubleProperty* PAvance = nullptr;
	FDoubleProperty* PCadence = nullptr;
	class FBoolProperty* PEnMarche = nullptr;
	class FObjectProperty* PAnim = nullptr;
	class FObjectProperty* PAnimArret = nullptr;
	void Applique(FGroupe& G, double Dt);
	void RepriseMarche(FGroupe& G);
	double ProchainRecensement = 0.0;
	uint64 Image = 0;
	bool bActifPrec = true;
	// mesures
	double TempsTotal = 0.0;
	double TempsMax = 0.0;
	int64 NbTicks = 0;
	int64 NbSondes = 0;
	int32 NbEcartes = 0, NbRetenus = 0, NbArretes = 0;
	int64 NbFaufiles = 0;
	double ProchainJournal = 0.0;
};
