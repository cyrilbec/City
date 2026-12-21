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
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCFouleSousSysteme.generated.h"

class USplineComponent;
class USceneComponent;
class FDoubleProperty;
class FVCRegard;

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
	TSharedPtr<FVCRegard> Regard;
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
