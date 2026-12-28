// Évitement local des passants (chantier M4, voir docs/UNREAL.md, « Évitement des passants »).
//
// Les marcheurs (BP_Passant, écrits par unreal/scripts/foule.py) roulent sur un rail : une spline fermée `Chemin`, une distance `Dist`
// avancée à chaque image par leur Tick, qui pose le composant `Corps`. Ce sous-système du monde de jeu, qui passe APRÈS le Tick des
// acteurs (FTickableGameObject, entre TG_PostPhysics et TG_PostUpdateWork), leur ajoute, sans physique ni navigation et sans toucher
// au Blueprint :
//  - une sonde devant chaque groupe (un passant seul est un groupe d'un), espacée (une image sur `vc.foule.pas`, en décalé), qui lit une
//    grille de 4 m : le joueur, les autres marcheurs (position et vitesse), les figurants debout (foule.py les tient à 0,75 m des lignes ;
//    les assis sont sur des sièges que les trajets contournent), les voitures et calèches qui roulent ;
//  - un écart latéral (cm, à droite de la ligne) choisi hors des personnes à venir et DANS la place libre que foule.py a inscrite dans la
//    spline (échelle Y : place à gauche, Z : à droite, en m, calculée contre les objets solides et le bord de la voie, obstacles.py) :
//    jamais dans un objet ; le `Corps` de chaque membre est reposé à sa place + l'écart ;
//  - une retenue (0 : allure normale, 1 : arrêt) quand aucun écart ne suffit, devant une voiture, ou le temps de s'écarter : la part
//    retenue de l'avance que le Blueprint vient de faire est retirée de `Dist` ; la cadence du pas suit (au moins 35 %) ; arrêté, le
//    marcheur joue son `AnimArret`, puis reprend `Anim`.
// L'écart revient à 0 en douceur quand la voie est libre. Les membres d'un groupe (étiquette vc_groupe=) reçoivent les mêmes valeurs.
// Sortie de blocage (avant le lot 2, vc.foule.lot2 0) : un groupe arrêté plus de 2,5 s par d'autres passants ignorait les passants 3 s et
// passait au travers d'eux.
// Lot 2 (vc.foule.lot2 1, défaut ; docs/UNREAL.md, « Évitement, lot 2 ») :
//  - anticipation : une personne est vue dès que la rencontre est à moins de 3,2 s (vitesse relative), jusqu'à 9 m ; l'écart se fait à la
//    vitesse latérale qui le finit 1 s avant la rencontre (15 à 70 cm/s, accélération bornée : pas de zigzag) ;
//  - croisement : deux marcheurs face à face se décalent chacun vers sa droite (ou chacun vers sa gauche s'ils sont déjà décalés ainsi :
//    les deux font le même choix) ; chacun compte sur la moitié de l'écart de l'autre ; sans assez de place, ils se croisent de profil
//    (épaules effacées : 48 cm entre les axes) ; sinon l'un (empreinte du nom) s'efface sur le côté et recule d'un pas ou plus jusqu'à une
//    place assez large, l'autre passe ; jamais l'un au travers de l'autre (garde à chaque image : aucun pas qui rapproche deux corps à moins
//    de 46 cm, ou un corps du joueur à moins de 62 cm) ;
//  - les positions données à la sonde sont celles des corps écartés (avant le lot 2 : celles de la ligne, sans l'écart) ;
//  - voitures et calèches : elles ralentissent puis s'arrêtent devant un piéton ou le joueur sur leur trajectoire (couloir de la caisse,
//    position prédite à 1,2 s), et repartent ; un piéton n'avance pas devant une voiture proche en mouvement, mais celui pour qui une
//    voiture s'arrête continue (il est sur la chaussée) ;
//  - devant le joueur : distance personnelle jamais réduite sous le contact (70 cm entre les axes) ; le joueur qui arrive de côté ou de dos est
//    vue à moins de 2 m (le marcheur s'écarte, il ne s'arrête pas pour elle).
// Variables console : vc.foule.evitement (1/0), vc.foule.pas (sonde toutes les N images, 4), vc.foule.journal (1 : bilan toutes les 5 s),
// vc.foule.lot2 (1/0), vc.foule.voitures (1 : les voitures voient les piétons).
//
// Quartier vivant (chantier M7, VCVivant.cpp, docs/UNREAL.md « Quartier vivant ») :
//  - devant le joueur, les marcheurs gardent une distance personnelle (vc.vivant.joueur.rayon) et s'écartent plus tôt (vc.vivant.joueur.portee) ;
//    s'ils restent bloqués par elle, la distance se réduit peu à peu (ils se faufilent au lieu d'attendre sans fin) ;
//  - arrêts des marcheurs (zones d'arrêt de la spline) : devant une vitrine, le corps se tourne vers elle et la tête la parcourt ; un groupe
//    arrêté ailleurs se met face à face, un seul parle (gestes de discussion), les autres écoutent et le regardent ;
//  - figurants debout en discussion (vc_activite=discussion) : groupes de 2 à 4 près du joueur, tour de parole, clips de parole et d'écoute
//    changés à la fin de chaque boucle, têtes vers celui qui parle.
// Variables : vc.vivant (1/0), vc.vivant.rayon (m autour du joueur, 30).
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
class FVCScenes;
class FVCTrafic;
struct FVCTraficVehicule;
class FVCOiseaux;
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

	/** Regard du joueur et coups d'oeil des passants (chantier M3, VCRegard.h) en JSON : cible, angles, passants qui la regardent, temps (ms). */
	UFUNCTION(BlueprintCallable, Category = "Foule", meta = (WorldContext = "Contexte"))
	static FString EtatRegard(const UObject* Contexte);

	/** Vrai si ce marcheur fait partie de la part qui regarde le joueur en le croisant (vc.regard.part, empreinte du nom). */
	UFUNCTION(BlueprintCallable, Category = "Foule")
	static bool EstRegardeur(const AActor* Acteur);

	/** Quartier vivant (M7) en JSON : marcheurs qui s'écartent devant le joueur, distance minimale, arrêts devant les vitrines, conversations, temps (ms). */
	UFUNCTION(BlueprintCallable, Category = "Foule", meta = (WorldContext = "Contexte"))
	static FString EtatVivant(const UObject* Contexte);

	/** Remet à zéro les compteurs du quartier vivant (M7). */
	UFUNCTION(BlueprintCallable, Category = "Foule", meta = (WorldContext = "Contexte"))
	static void RemiseAZeroVivant(const UObject* Contexte);

	/** (M7) Serveurs, livreurs, balayeurs (VCMetiers) : nombres, étapes, distances au joueur, coût en millisecondes, en JSON. */
	UFUNCTION(BlueprintCallable, Category = "Foule", meta = (WorldContext = "Contexte"))
	static FString EtatMetiers(const UObject* Contexte);

	/** (M7) Remet à zéro les mesures des métiers. */
	UFUNCTION(BlueprintCallable, Category = "Foule", meta = (WorldContext = "Contexte"))
	static void RemiseAZeroMetiers(const UObject* Contexte);

	/** (M7) Commande d'essai pour un métier (vc_metier_id) : "etape=aller", "etape=pousse", "etape=coups", "table=<k>", "pause=<s>". */
	UFUNCTION(BlueprintCallable, Category = "Foule", meta = (WorldContext = "Contexte"))
	static bool CommandeMetier(const UObject* Contexte, int32 Id, const FString& Commande);

	/** Scènes de rue et heures de présence (VCScenes) : présents par genre, scènes mobiles et leur horloge, clips remplacés, coût en millisecondes, en JSON. */
	UFUNCTION(BlueprintCallable, Category = "Foule", meta = (WorldContext = "Contexte"))
	static FString EtatScenes(const UObject* Contexte);

	/** Remet à zéro les mesures des scènes. */
	UFUNCTION(BlueprintCallable, Category = "Foule", meta = (WorldContext = "Contexte"))
	static void RemiseAZeroScenes(const UObject* Contexte);

	/** Oiseaux (VCOiseaux.cpp, vc.oiseaux) en JSON : posés, en vol, vitesse et accélération maximales, passages cédés, demi-tours, trajets contrôlés, coût (ms). */
	UFUNCTION(BlueprintCallable, Category = "Foule", meta = (WorldContext = "Contexte"))
	static FString EtatOiseaux(const UObject* Contexte);

	/** Heure (0 à 24) qui règle le monde dans les rues ; négative : 15 h de jour, 21 h 30 de nuit. Pour une future horloge de jeu. */
	UFUNCTION(BlueprintCallable, Category = "Foule")
	static void ReglerHeureFoule(float Heure);

	/** Applaudissements en ce moment pour le musicien le plus proche de Lieu : 0 à 1, -1 s'il n'y a pas de musicien à moins de 30 m. */
	UFUNCTION(BlueprintCallable, Category = "Foule", meta = (WorldContext = "Contexte"))
	static float Applaudissements(const UObject* Contexte, FVector Lieu);

	/** (Lot 2) Croisements face à face en cours (meneurs, distance, place, qui cède) et voitures arrêtées pour un piéton, en JSON. */
	UFUNCTION(BlueprintCallable, Category = "Foule", meta = (WorldContext = "Contexte"))
	static FString Croisements(const UObject* Contexte);

	/** (Lot 2) État d'une voiture ou calèche (BP_Voiture) : retenue, cause, distance au piéton, vitesse ; "{}" si elle n'est pas suivie. */
	UFUNCTION(BlueprintCallable, Category = "Foule", meta = (WorldContext = "Contexte"))
	static FString EtatVoiture(const UObject* Contexte, const AActor* Acteur);

	/** Circulation (VCTrafic.cpp, vc.trafic) en JSON : recouvrements entre véhicules, arrêtés plus de 60 s, vitesse moyenne, temps (ms) ; relevé si vc.trafic.mesure 1. */
	UFUNCTION(BlueprintCallable, Category = "Foule", meta = (WorldContext = "Contexte"))
	static FString EtatTrafic(const UObject* Contexte);

	/** Remet à zéro les mesures de la circulation. */
	UFUNCTION(BlueprintCallable, Category = "Foule", meta = (WorldContext = "Contexte"))
	static void RemiseAZeroTrafic(const UObject* Contexte);

	/** Véhicule conduit hors de la circulation (VCCourse) : les marcheurs l'attendent et ne marchent pas dedans, les voitures de la ville s'arrêtent
	 *  devant lui. À redire à chaque image (oublié 0,4 s après le dernier appel). Demi : demi-longueur (cm) ; Id : un par véhicule. */
	static void SignalerVehicule(const UObject* Contexte, const FVector& Centre, const FVector& Avant, float Demi, const FVector& Vitesse, int32 Id);

	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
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
		// lot 3 : décalage (cm, monde) vers sa place dans le cercle ouvert d'un groupe arrêté de trois ou quatre
		FVector2D Rond = FVector2D::ZeroVector, RondCible = FVector2D::ZeroVector;
		// P2 (VCNatif.cpp)
		TWeakObjectPtr<class UPrimitiveComponent> Capsule;
		bool bPris = false, bCollision = true;
		uint8 Collision = 0;
	};
	/** (Lot 2) ce qu'une sonde a vu devant elle : de quoi refaire les intervalles d'écart interdits (croisement de profil). */
	struct FVu
	{
		double Le = 0.0, La = 0.0;    // cm devant, à droite (repère de la ligne du groupe), position prédite
		double Rayon = 0.0;           // somme des rayons + jeu
		double Rapproche = 0.0;       // cm/s de rapprochement le long de la ligne
		bool bArriere = false;        // Le joueur de côté ou de dos : on s'écarte, on ne s'arrête pas pour lui
		int32 Groupe = -1;
		bool bFace = false;           // marcheur qui vient en face
		bool bCede = false;           // il s'efface pour nous
		uint8 Genre = 0;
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
		bool bBloqueParGens = false;  // dernière sonde : arrêté par un passant ou un figurant (pas par le joueur ni une voiture)
		double Bloque = 0.0;          // s passées arrêté par des gens
		double Faufile = 0.0;         // s restantes où le groupe ignore les autres passants (sortie d'un blocage)
		double DPrec = 0.0;           // Dist écrite à l'image précédente
		bool bDPrec = false;
		bool bArretM4 = false;        // joue son AnimArret à cause de la retenue
		uint8 Cause = 0;              // dernière sonde, retenue > 0,9 : 1 passant ou figurant, 2 le joueur, 3 voiture
		double CauseDist = 0.0;       // cm devant
		// M7
		double BloqueJoueur = 0.0;   // s arrêté par le joueur
		bool bEcarteJoueur = false;  // dernière sonde : s'écarte à cause de lui
		uint8 ModeArret = 0;          // 0 rien, 1 vitrine, 2 conversation, 3 seul (arrêt au hasard)
		bool bArretM7 = false;
		double TArret = 0.0;
		FVector Vitrine = FVector::ZeroVector;
		FVector2D VitrineN = FVector2D::ZeroVector;
		int32 Orateur = 0;
		double ProchainOrateur = 0.0;
		// lot 3 : groupe arrêté de trois ou quatre en cercle ouvert, tourné vers ce foyer (monde, cm)
		FVector2D Foyer = FVector2D::ZeroVector;
		bool bRond = false;
		// lot 2
		FVector2D Axe = FVector2D::ZeroVector, Dir = FVector2D::ZeroVector;    // point et sens de la ligne à Dist (à chaque image)
		double EcartV = 0.0;          // cm/s latéraux
		double VLat = 70.0;           // vitesse latérale visée (dernière sonde)
		int32 Cote = 1;               // côté de croisement : +1 droite, -1 gauche
		double CoteGarde = 0.0;       // s pendant lesquelles ce côté est gardé
		TWeakObjectPtr<AActor> CauseQui;    // meneur du groupe qui nous arrête (cause 1)
		bool bCede = false;           // s'efface pour laisser passer CedeQui
		TWeakObjectPtr<AActor> CedeQui;
		double CedeT = 0.0;           // s depuis le début
		double Recul = 0.0;           // cm reculés pendant ce croisement
		bool bRecule = false;         // recule à cette image
		bool bProfil = false;         // dernière sonde : croisement de profil
		bool bPrioVoiture = false;    // une voiture s'arrête pour lui : il ne l'attend pas
		double PrioVoitureT = 0.0;
		bool bEcartFace = false;      // l'écart en cours est dû à un marcheur qui vient en face (mesure de la distance de début)
		double Impasse = 0.0;         // s bloqué par des gens sans solution
		uint32 Prio = 0;
		TWeakObjectPtr<AActor> FaceQui;    // dernière sonde : marcheur le plus proche qui vient en face
		double FaceDist = 0.0;
		double FaceLa = 0.0;          // décalage latéral (cm, à droite) de celui qui vient en face, sans notre écart
		double EcartPrec = 0.0;
		bool bEcartPrec = false;
		// P2 : temps cumulé depuis le dernier passage, passage à cette image
		double DtAcc = 0.0;
		bool bTraite = true;
		// heures de présence et allure (VCScenes)
		float Seuil = -1.f;
		FName Profil;
		double AllureK = 1.0;
	};
	struct FEntite
	{
		FVector2D Pos;
		FVector2D Vit;
		float Rayon;
		int32 Groupe;                 // -1 : pas un marcheur
		uint8 Genre;                  // 0 personne, 1 voiture, 2 le joueur
		int32 Voiture = -1;           // (genre 1) indice dans Voitures
	};

	struct FExterne { FVector2D P, F, V; float Demi = 250.f; double Quand = 0.0; };
	TMap<int32, FExterne> Externes;   // véhicules signalés (SignalerVehicule) : genre 1, Voiture = -2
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
		bool bGarde = false;          // (scènes) pose relevée même sans regard, pour les fondus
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
		// lot 3 : figurant tourné vers le milieu du groupe s'il lui tournait le dos (lacets en degrés, monde)
		float LacetOrig = 0.f, Lacet = 0.f, LacetV = 0.f, LacetCible = 0.f;
		bool bCorrige = false;
		float DbgEcart = -1.f;        // (essais) dernier écart calculé (degrés)
	};
	struct FConv
	{
		TArray<FConvMembre> Membres;
		FVector Centre = FVector::ZeroVector;
		int32 Orateur = 0;
		int32 Tours = 0;
		bool bVu = false;
		int32 Etat = 0;                // (essais) 1 : loin du joueur, 2 : un membre caché ou sans maillage, 3 : animée
		double FinTour = 0.0;         // le tour de parole passe à cet instant (les clips de parole durent ~30 s)
	};
	TMap<FString, FConv> Convs;       // clé : nom du premier membre
	double ProchainConv = 0.0;
	TArray<TWeakObjectPtr<AActor>> Discutants;   // figurants vc_activite=discussion (recensement)
	void RecenseConversations(const FVector& Joueur);
	void TickConversations(float Dt, const FVector& Joueur);
	void TickArrets(float Dt, const FVector& Joueur);
	void FormeRond(FGroupe& G, double D, double L);       // lot 3 : places du cercle ouvert d'un groupe arrêté de trois ou quatre
	FString AnglesGroupes() const;                         // lot 3 : écart (degrés) entre le corps et le milieu du groupe, pour les essais
	void JoueClip(class USkeletalMeshComponent* M, bool bFemme, bool bParle, uint32 Graine, bool bDebutHasard = false);
	UPROPERTY() TArray<TObjectPtr<class UAnimSequenceBase>> ParleF;
	UPROPERTY() TArray<TObjectPtr<class UAnimSequenceBase>> ParleM;
	UPROPERTY() TArray<TObjectPtr<class UAnimSequenceBase>> EcouteF;
	UPROPERTY() TArray<TObjectPtr<class UAnimSequenceBase>> EcouteM;
	bool bClipsLus = false;
	void ChargeClips();
	FRandomStream HasardM7{ 4242 };
	// mesures M7
	TSet<FString> EcartesJoueur, ArretesJoueur, ArretsVitrine, ArretsConversation;
	double DistMinJoueur = 1e9;
	FString DistMinQui;
	int64 NbFaufileJoueur = 0, NbToursParole = 0, NbClipsConv = 0;
	int64 NbFigurantsTournes = 0;     // (lot 3) figurants en discussion tournés vers leur groupe
	double TempsVivant = 0.0, TempsVivantMax = 0.0;
	int64 NbTicksVivant = 0;
	int32 NbConvActives = 0, NbMembresConv = 0, NbTetes = 0;
	TSharedPtr<FVCRegard> Regard;
	TSharedPtr<FVCMetiers> Metiers;             // (M7) serveurs, livreurs, balayeurs
	void TickMetiers(float Dt, const TArray<FEntite>* Ent);
	TSharedPtr<FVCScenes> Scenes;               // galeries, public, scènes de rue, heures (VCScenes)
	struct FHeure { TWeakObjectPtr<AActor> Acteur; float Seuil = -1.f; FName Profil; FVector2D Pos = FVector2D::ZeroVector; };
	TArray<FHeure> Heures;                      // figurants hors scène qui suivent l'heure (conversations)
	void TickScenes(float Dt, const TArray<FEntite>* Ent);
	void TickHeures();
	double Allure(FGroupe& G);                  // variation lente de l'allure et brèves hésitations d'un marcheur
	TArray<TWeakObjectPtr<AActor>> Musiciens;   // figurants vc_activite=musicien (regard du joueur)
	void Sonde(int32 G, const TArray<FEntite>& Ent, const TMap<FIntPoint, TArray<int32>>& Grille);
	static FIntPoint Case(const FVector2D& P) { return FIntPoint(FMath::FloorToInt(P.X / 400.0), FMath::FloorToInt(P.Y / 400.0)); }

	TArray<FGroupe> Groupes;
	TArray<FEntite> Fixes;            // figurants (immobiles), recensés avec les groupes
	struct FVoiture
	{
		TWeakObjectPtr<AActor> Acteur; USceneComponent* Corps = nullptr; float DemiLong = 230.f; float Avant = 0.f; FVector2D PosPrec = FVector2D::ZeroVector; bool bPos = false;
		// lot 2 : piétons sur la trajectoire
		USplineComponent* Chemin = nullptr;
		class UPrimitiveComponent* Mule = nullptr;
		class UPrimitiveComponent* Sonde = nullptr;  // boîte devant le capot (Blueprint : attendre la voiture de devant)
		bool bReprend = false;        // le Blueprint l'arrête pour le joueur (disque de 4,2 m) : c'est ce greffon qui la conduit
		FVector2D Vit = FVector2D::ZeroVector;
		double Retenue = 0.0, RetenueCible = 0.0;
		double DPrec = 0.0; bool bDPrec = false;
		bool bPietons = false;        // freine ou arrêtée pour un piéton (ou le joueur)
		double Gap = 1e9;             // cm entre l'avant et le piéton
		int32 Qui = -1;               // groupe du piéton (-1 : autre, -2 : le joueur)
		int32 Phase = 0;
		// P2 (VCNatif.cpp)
		TWeakObjectPtr<class UPrimitiveComponent> Volume;
		bool bPris = false, bCollision = true;
		uint8 Collision = 0, CollisionSonde = 0;
		bool bFile = false;           // une autre voiture devant le capot
		double DtAcc = 0.0;
		// circulation (VCTrafic.cpp)
		FVCTraficVehicule* Suivi = nullptr;   // remis à jour à chaque recensement (RecenseTrafic)
		double TArret = 0.0;                  // s à l'arrêt (relevé)
	};
	TArray<FVoiture> Voitures;
	// ---- circulation sans recouvrement (VCTrafic.cpp)
	TSharedPtr<FVCTrafic> Trafic;
	bool TraficActif() const;
	void RecenseTrafic();
	void EntreTrafic(FVoiture& V);
	void TickTrafic(double Dt);
	void AvanceTrafic(int32 Vi, double Dt);
	void PoseTrafic(FVoiture& V, double Dt);
	void MesureTrafic(double Ecoule);
	FDoubleProperty* PDistV = nullptr;
	FDoubleProperty* PVitesseV = nullptr;
	FDoubleProperty* PMarcheV = nullptr;
	FDoubleProperty* PAttenteV = nullptr;
	FDoubleProperty* PTempsArretV = nullptr;
	FDoubleProperty* PRayonSonde = nullptr;
	void SondeVoiture(int32 Vi, const TArray<FEntite>& Ent, const TMap<FIntPoint, TArray<int32>>& Grille);
	void Heurts(int32 Vi, const TArray<FEntite>& Ent, const TMap<FIntPoint, TArray<int32>>& Grille);
	void AppliqueVoiture(FVoiture& V, double Dt);
	void Intervalles(const FGroupe& G, const TArray<FVu>& Vus, bool bProfil, TArray<FVector2D, TInlineAllocator<16>>& Out) const;
	bool GardeContact(const FGroupe& G, int32 Gi, const TArray<FEntite>& Ent, const TMap<FIntPoint, TArray<int32>>& Grille, double Dn, double EcartN) const;
	void Mesure(const TArray<FEntite>& Ent, const TMap<FIntPoint, TArray<int32>>& Grille);
	FGroupe* GroupeDe(const AActor* Membre);
	TMap<const AActor*, int32> ParActeur;     // membre -> indice du groupe (recensement)
	void RegleRayonSonde(bool bActif);         // arrêt du Blueprint devant le joueur : rendu aux marcheurs M4 quand l'évitement est coupé
	// mesures du lot 2
	TSet<uint64> PairesProches;       // paires de marcheurs à moins de 40 cm (entrée comptée une fois)
	int64 NbTraversees = 0, NbFrolements = 0, NbGardes = 0, NbCedes = 0, NbReculs = 0, NbProfils = 0, NbImpasses = 0;
	TSet<uint64> PairesFrolees;
	TSet<uint64> PairesHeurts;          // (voiture, marcheur) déjà comptés : une fois par rencontre et par relevé
	int64 NbHeurts = 0, NbHeurtsJoueur = 0;
	double DistMinPaire = 1e9;
	TArray<double> DebutsEcartFace;   // cm devant au début d'un écart pour un marcheur qui vient en face
	int64 NbVoituresArretees = 0, NbVoituresFreinent = 0;
	double GapMinVoiture = 1e9;
	FString DistMinJoueurDetail;
	// UPROPERTY : sans cela le ramasse-miettes décharge la classe sur les cartes qui n'en ont aucun exemplaire (plantage sur la montagne)
	UPROPERTY()
	UClass* ClassePassant = nullptr;
	UPROPERTY()
	UClass* ClasseFigurant = nullptr;
	UPROPERTY()
	UClass* ClasseVoiture = nullptr;
	FDoubleProperty* PDist = nullptr;
	FDoubleProperty* PVitesse = nullptr;
	FDoubleProperty* PCote = nullptr;
	FDoubleProperty* PAvance = nullptr;
	FDoubleProperty* PCadence = nullptr;
	class FBoolProperty* PEnMarche = nullptr;
	class FObjectProperty* PAnim = nullptr;
	class FObjectProperty* PAnimArret = nullptr;
	void Applique(FGroupe& G, int32 Gi, double Dt, const TArray<FEntite>& Ent, const TMap<FIntPoint, TArray<int32>>& Grille);
	void RepriseMarche(FGroupe& G);
	// ---- conduite native (P2, VCNatif.cpp)
	static bool Natif();
	void MajVue();
	bool DansLeChamp(const FVector2D& P, double& Dist) const;
	int32 PasMarcheur(const FVector2D& P) const;
	int32 PasVoiture(const FVector2D& P) const;
	float PasAnimation(const FVector2D& P) const;
	void RegleCollision(class UPrimitiveComponent* C, bool& bPres, const FVector2D& P, uint8 Origine) const;
	void PrendLaMain(bool bNatif);
	void AvanceGroupe(FGroupe& G, double Dt);
	FVector2D PoseMembre(const FGroupe& G, FMembre& M, double D, double L, double Ecart, double Dt) const;
	void AvanceVoiture(int32 Vi, double Dt);
	void PoseVoiture(FVoiture& V, double D, double Dt);
	void RecensePigeons(bool bNatif);
	void TickPigeons();
	void TickOiseaux(double Dt, const TArray<FEntite>* Ent);      // vc.oiseaux 1 : trajets vérifiés (VCOiseaux.cpp) ; sinon TickPigeons
	TSharedPtr<FVCOiseaux> Oiseaux;
	bool bOiseauxPrec = false;
	double ProchainJournalOiseaux = 0.0;
	void TickLampes();
	void TickFigurants();
	FVector Oeil = FVector::ZeroVector, Regarde = FVector::ForwardVector, Pion = FVector::ZeroVector;
	double CosChamp = 0.0;
	bool bPion = false;
	bool bNatifPrec = false;
	struct FPigeon
	{
		TWeakObjectPtr<AActor> Acteur;
		USceneComponent* Sol = nullptr;
		USceneComponent* Vol = nullptr;
		double Etat = 0.0, T0 = 0.0, Cap = 0.0, Phase = 0.0, Periode = 6.0, Yaw = 1e9;
		FVector Home = FVector::ZeroVector, Autre = FVector::ZeroVector, Dep = FVector::ZeroVector, Loc = FVector(1e12);
		int32 Montre = -1;
	};
	TArray<FPigeon> Pigeons;
	struct FLampe { TWeakObjectPtr<class ULightComponent> Lumiere; int32 Allumee = -1; };
	TArray<FLampe> Lampes;
	bool bNuit = false, bNuitLue = false;
	TArray<TWeakObjectPtr<class USkeletalMeshComponent>> MeshFigurants;
	UPROPERTY() TObjectPtr<UClass> ClassePigeon;
	UPROPERTY() TObjectPtr<UClass> ClasseLampe;
	UPROPERTY() TObjectPtr<class UMaterialParameterCollection> Parametres;
	FDoubleProperty* PEtatPigeon = nullptr;
	FDoubleProperty* PAttente = nullptr;
	FDoubleProperty* PTempsArret = nullptr;
	FDoubleProperty* PTete = nullptr;
	FDoubleProperty* PAnimPos = nullptr;
	FDoubleProperty* PBouchonV = nullptr;
	// recensement seulement quand une case arrive ou part (et de temps en temps par sécurité) ; mesures de traversée seulement si un essai lit le bilan
	FDelegateHandle CaseAjoutee, CaseRetiree;
	bool bCasesChangees = true;
	mutable bool bMesures = false;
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
