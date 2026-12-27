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
//  - porte (bâtiments qui ont un intérieur : portail de la cathédrale, porte d'angle et portes-fenêtres du Napoléon ; `Data/portes.json`,
//    écrit par unreal/scripts/portes.py) : près d'une baie, « F  Ouvrir la porte » ou « F  Fermer la porte » ; les deux vantaux tournent
//    sur leur charnière (acteurs mobiles, collision en boîte qui suit), vers l'intérieur, en douceur ; Camille porte la main à la poignée
//    de son côté (TwoBoneIK des bras d'ABP_Camille, ceux de l'accoudoir, l'autre bras gardé à sa place). Un vantail s'arrête s'il allait
//    heurter Camille. Une porte fermée par défaut qu'on a ouverte (Napoléon) se referme seule au bout de 20 à 30 s (`vc.porte.refermer`),
//    quand Camille n'est ni dans l'embrasure ni sur la trajectoire d'un vantail ; la cathédrale et les portes ouvertes par défaut ne bougent pas.
//  - intérieurs (greffon VCCommerces) : l'acteur d'une salle présente porte des étiquettes `vc_siege=x,y,z,lacet,hauteur` et `vc_lampe=x,y,z,clé` ;
//    fauteuils, canapés et bancs s'utilisent comme une chaise, une lampe à pied ou de chevet s'allume et s'éteint (« F  Éteindre la lampe »).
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
	void SurSaut();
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

	/** Qui passe avant les rencontres, les bancs et les portes (histoires) : vrai s'il a pris la touche ; Retient : l'invite ordinaire se tait. */
	static TFunction<bool(UWorld*)>& PriseExterne();
	static TFunction<bool(UWorld*)>& RetientExterne();
	/** Invite d'un autre système, affichée à la place de la nôtre quand elle n'est pas vide. */
	static TFunction<FString(UWorld*)>& InviteExterne();

	/** Siège qui bouge (barque du bayou) : à rappeler à chaque image ; assied Camille au premier appel. Assise et Plancher : hauteurs du monde (cm). */
	bool SiegeMobile(const FVector& Assise, float Lacet, float Plancher);
	void QuitterSiege();

	/** Espace : saute, ou franchit le garde-corps ou le muret devant elle (VCChute.cpp). */
	UFUNCTION(BlueprintCallable, Category = "Interactions")
	void Sauter();
	/** Végétation à hauteur de buste devant Camille (0 rien, 1 dense), à rappeler à chaque image : elle l'écarte des mains. */
	void Broussaille(float Densite);
	/** Mains occupées à écarter : poids du geste et positions (monde). */
	float Mains(FVector& G, FVector& D) const;
	bool bMarcheEssai = false;               // essais automatiques : comme une touche de marche tenue

	// Rencontres (VCRencontres.h) : elles empruntent le mannequin masqué et les bras d'ABP_Camille le temps d'une scène.
	/** Met le mannequin sous la classe d'animation donnée et l'affiche sur Camille ; nul si elle est occupée. */
	USkeletalMeshComponent* GesteDebut(UClass* ClasseAnim);
	void GesteFin();
	bool Occupee() const { return Etat_ != EEtat::Libre && Etat_ != EEtat::Retour; }
	bool Marche() const { return bMarcheEssai || ToucheMarche(); }
	ACharacter* Camille() { return TrouverCamille() ? Perso.Get() : nullptr; }
	USkeletalMeshComponent* CorpsCamille() const { return Corps.Get(); }
	/** Bras de Camille vers des points du monde : poids, mains et coudes visés, poignets (rotation locale) ; poids 0 : rien. */
	void Bras(float Poids, const FVector& G, const FVector& D, const FVector& CoudeG, const FVector& CoudeD, const FRotator& Pg, const FRotator& Pd)
	{
		BrasPoids = Poids; BrasG = G; BrasD = D; BrasCoudeG = CoudeG; BrasCoudeD = CoudeD; BrasPg = Pg; BrasPd = Pd;
	}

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

	/** Portes (JSON) : baies, vantaux, ouverture (0 fermé, 1 ouvert), visée, acteur trouvé, lacet actuel, blocage par Camille. */
	UFUNCTION(BlueprintCallable, Category = "Interactions", meta = (WorldContext = "Contexte"))
	static FString Portes(const UObject* Contexte);

	/** Ouvre (vrai) ou ferme une baie (nom de baie ou de vantail) sans Camille ; Immediat : sans animation. Faux si elle est inconnue. */
	UFUNCTION(BlueprintCallable, Category = "Interactions", meta = (WorldContext = "Contexte"))
	static bool Porte(const UObject* Contexte, const FString& Nom, bool bOuvrir, bool bImmediat);

private:
	enum class EEtat : uint8 { Libre, Approche, Entree, Assise, Sortie, Retour, AccApproche, AccTourne, AccEntree, Accoudee, AccSortie, Vol, Geste };
	enum class EGenre : uint8 { Banc, Chaise, Rambarde, Lampe };
	struct FPoint
	{
		EGenre Genre = EGenre::Banc;
		FVector Pos = FVector::ZeroVector;    // sol, au droit du bassin (siège) ou de la place debout (rambarde)
		float Lacet = 0.f;                    // sens où regarde Camille assise ou accoudée
		float Siege = 45.f;                   // hauteur de l'assise au-dessus de Pos
		bool bTable = false;
		int32 Cle = 0;                        // lampe : clé de VCCommerces
		bool bEteinte = false;
		bool bSalle = false;                  // point d'une salle : pas à travers les murs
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
	void RecenserSalles(const TArray<FString>& Marques);
	void BasculerLampe(int32 I);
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

	// portes
	struct FVantail
	{
		FString Nom, Acteur;
		FVector Charniere = FVector::ZeroVector;   // cm
		float LacetFerme = 0.f, LacetOuvert = 0.f;  // degrés
		float Largeur = 0.f, Epaisseur = 0.f;
		int32 Sens = 1;                             // côté extérieur : +Sens en Y local de l'acteur
		FVector Poignee = FVector::ZeroVector, PoigneeInt = FVector::ZeroVector;   // repère local de l'acteur, cm
		TWeakObjectPtr<AActor> A;
		float P = 0.f;                              // ouverture 0..1
		bool bBloque = false;
	};
	struct FBaie
	{
		FString Nom;
		TArray<int32> V;
		float Vise = 0.f;                           // ouverture visée
		FVector Centre = FVector::ZeroVector;       // milieu de la baie fermée, au sol
		double Delai = 0.0;                         // attente avant de bouger (main vers la poignée)
		float Defaut = 0.f;                         // état par défaut (portes.json)
		FString Batiment;
		float Largeur = 0.f;                        // somme des vantaux (cm)
		FVector Axe = FVector(1, 0, 0);             // le long de la baie fermée
		double Refermer = -1.0;                     // temps restant avant de se refermer seule (s, temps de jeu) ; < 0 : rien de prévu
		int32 Ouvertures = 0;                       // tirage du délai (graine fixe)
	};
	void ChargerPortes();
	void TrouverVantaux();
	int32 BaieProche(float* Dist) const;
	void Basculer(int32 B, bool bAvecCamille);
	void TickPortes(float Dt);
	FTransform TransformVantail(const FVantail& V, float P) const;
	bool HeurteCamille(const FVantail& V, float P) const;
	bool GeneRefermer(const FBaie& B) const;      // Camille dans l'embrasure ou sur la trajectoire d'un vantail
	void ArmerRefermer(FBaie& B);
	void TickMain(float Dt);

	// saut, chute, végétation (VCChute.cpp)
	enum class EVol : uint8 { Rien, Elan, Franchir, Air, Sol, ATerre };
	UAnimSequence* AnimVol(const TCHAR* Nom);
	bool JouerVol(const TCHAR* Nom, float T0, float InFondu, float Vitesse, bool bBoucle);
	class UVCPoseAnim* PoseVol() const;
	void BloquerMarche(bool bOui);
	void GuetterChute(float Dt);
	void Recevoir();
	void Cesser();
	void TickVol(float Dt);
	void TickBroussaille(float Dt);
	void Noter(const FString& Mot);
	UPROPERTY(Transient)
	TMap<FString, TObjectPtr<UAnimSequence>> AnimsVol;
	EVol Vol_ = EVol::Rien;
	float AirT = 0.f, ZHaut = 0.f, VitAir = 0.f, Lente = 0.f, Fondu = 0.35f, SortieLibre = 0.f, HChute = 0.f, FrT0 = 0.f, FrT1 = 1.f;
	bool bRacine = false, bMarcheBloquee = false;
	FVector FrA = FVector::ZeroVector, FrB = FVector::ZeroVector, VitVol = FVector::ZeroVector;
	float FrHaut = 0.f, FrMilieu = 0.f;
	float BrDens = 0.f, BrAlpha = 0.f, BrPhase = 0.f;
	double BrVu = -10.0;

	TArray<FVantail> Vantaux;
	TArray<FBaie> Baies;
	bool bPortesLues = false;
	double ProchaineRecherche = 0.0;
	int32 BaieProposee = INDEX_NONE;
	float DistBaie = 0.f, DistPoint = 0.f;
	// main vers la poignée
	int32 MainVantail = INDEX_NONE;
	bool bMainExt = true, bMainDroite = true;
	float MainT = -1.f;                         // < 0 : pas de geste
	float MainAlpha = 0.f;
	FVector MainCible = FVector::ZeroVector;
	float MainEcart = 0.f;                      // distance main - poignée au plus près (cm), mesure

	TArray<FPoint> Pts;
	bool bPtsLus = false;
	int32 PtsFixes = 0;                      // au-delà : points des salles présentes, relus à chaque recensement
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
	float BrasPoids = 0.f;                   // rencontres
	FVector BrasG = FVector::ZeroVector, BrasD = FVector::ZeroVector, BrasCoudeG = FVector::ZeroVector, BrasCoudeD = FVector::ZeroVector;
	FRotator BrasPg = FRotator::ZeroRotator, BrasPd = FRotator::ZeroRotator;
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
	bool bMobile = false;                    // assise dans la barque
	double MobileZ = 0.0;                    // hauteur de la capsule pendant ce temps
	FVector AccMainG = FVector::ZeroVector, AccMainD = FVector::ZeroVector, AccCoudeG = FVector::ZeroVector, AccCoudeD = FVector::ZeroVector;
	FQuat AccBuste1 = FQuat::Identity, AccBuste2 = FQuat::Identity;
	FRotator PoignetG = FRotator::ZeroRotator, PoignetD = FRotator::ZeroRotator;
	float MesureBras = 0.f;                  // |épaule - coude visé| - longueur du bras (cm), dernière image
};
