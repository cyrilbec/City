// Animaux du Vieux Carré (chantier M10) : l'acteur placé par animaux.py porte les références (maillages, clips, matériaux) ; le sous-système crée en jeu,
// près de la caméra seulement, les chiens tenus en laisse par les marcheurs étiquetés vc_chien=<race>, les chats, les pigeons proches (à la place des
// BP_Pigeon, masqués le temps qu'il faut) et les mouettes de la berge. Rien n'est enregistré dans le niveau.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCAnimaux.generated.h"

class UAnimSequenceBase;
class UCableComponent;
class UMaterialInterface;
class USkeletalMesh;
class USkeletalMeshComponent;
class UVCAnimauxAnim;
struct FVCBoucle;
struct FVCReglesVol;
struct FVCTrajet;

UCLASS()
class VCANIMAUX_API AVCAnimauxActeur : public AActor
{
	GENERATED_BODY()

public:
	AVCAnimauxActeur();

	/** espèce -> maillage */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Animaux")
	TMap<FName, TObjectPtr<USkeletalMesh>> Maillages;

	/** « espèce/clip » -> clip */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Animaux")
	TMap<FName, TObjectPtr<UAnimSequenceBase>> Clips;

	/** « espèce_robe », « espèce_plumes_robe », « chat_moustaches_noires », « collier_rouge »... */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Animaux")
	TMap<FName, TObjectPtr<UMaterialInterface>> Materiaux;
};

/** Un animal à l'écran : son composant et le clip en cours. */
struct FVCBete
{
	TWeakObjectPtr<USkeletalMeshComponent> C;
	TWeakObjectPtr<UVCAnimauxAnim> An;
	FName Espece, Clip;
	double DebutClip = 0.0;
	bool bMontre = true;
	bool Valide() const { return C.IsValid() && An.IsValid(); }
};

struct FVCChien
{
	TWeakObjectPtr<AActor> Maitre;
	TWeakObjectPtr<USkeletalMeshComponent> Main;
	TWeakObjectPtr<UCableComponent> Laisse;
	FName OsMain, OsAttache;
	FVector Attache = FVector::ZeroVector;          // point d'attache dans le repère de l'os du cou
	FVCBete B;
	FVector P = FVector::ZeroVector, PMaitre = FVector::ZeroVector;
	FVector2D V = FVector2D::ZeroVector, VMaitre = FVector2D::ZeroVector;
	double Yaw = 0.0, ZSol = 0.0, Vitesse = 0.0, Fin = 0.0, ProchainTest = 0.0, ProchainFlaire = 0.0, FinFlaire = 0.0, Immobile = 0.0;
	int32 Etat = 0;                                 // 0 marche, 1 debout, 2 s'assoit, 3 assis, 4 flaire, 5 se lève
	int32 Place = 0;
	bool bPose = false;
};

struct FVCChat
{
	FVector Pos = FVector::ZeroVector, P = FVector::ZeroVector;
	double Lacet = 0.0, Yaw = 0.0, Echelle = 1.0;
	FName Robe, Support;
	TArray<FName> Postures;
	TArray<TArray<FVector>> Fuites;
	FVCBete B;
	TArray<FName> File;                             // clips à enchaîner
	TArray<FVector> Route;
	double Fin = 0.0, Chute = 0.0, ZDepart = 0.0, Loin = 0.0;
	int32 Etat = 0;                                 // 0 chez lui, 1 fuit, 2 au refuge, 3 rentre
	int32 Refuge = INDEX_NONE;
	bool bCale = false;
};

struct FVCPigeon
{
	TWeakObjectPtr<AActor> A;
	FVCBete B;
	FVector P = FVector::ZeroVector, Dep = FVector::ZeroVector, Arr = FVector::ZeroVector, Home = FVector::ZeroVector, Autre = FVector::ZeroVector, Cible = FVector::ZeroVector;
	double Yaw = 0.0, Roulis = 0.0, T0 = 0.0, Duree = 1.0, Fin = 0.0, Depart = 0.0, Rayon = 400.0, Haut = 350.0;
	int32 Etat = 0;                                 // 0 au sol, 1 marche, 2 vole vers Autre, 3 tour avec le groupe
	bool bParti = false;                            // Etat du BP_Pigeon au tour précédent
	double Allure = 0.0;                            // cm/s mesurés sur l'acteur suivi (vc.oiseaux 1)
};

struct FVCMouette
{
	FVCBete B;
	FVector P = FVector::ZeroVector, V = FVector::ZeroVector;
	double Yaw = 0.0, Roulis = 0.0, Fin = 0.0, Bat = 0.0;
	int32 Perchoir = INDEX_NONE, Vol = INDEX_NONE;
	int32 Etat = 0;                                 // 0 posée, 1 en vol, 2 revient se poser
	// vc.oiseaux 1 : sur des courbes vérifiées (Data/oiseaux.json)
	TSharedPtr<FVCTrajet> Tr;                       // départ ou retour ; nul : posée ou sur sa boucle
	int32 Boucle = INDEX_NONE;
	double S = 0.0, Vit = 0.0, Tangage = 0.0;
};

UCLASS()
class VCANIMAUX_API UVCAnimauxSousSysteme : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual void Deinitialize() override;

	/** Bilan en JSON (nombres à l'écran, états, coût) pour les essais. */
	UFUNCTION(BlueprintCallable, Category = "Animaux", meta = (WorldContext = "Contexte"))
	static FString Etat(const UObject* Contexte);

private:
	bool Charge();
	void Eteint();
	bool Cree(FVCBete& B, FName Espece, FName Robe, double Echelle);
	void Detruit(FVCBete& B);
	void Montre(FVCBete& B, bool bMontre);
	bool Joue(FVCBete& B, FName Clip, float Fondu = .2f, float Cadence = 1.f, bool bBoucle = true, float Debut = -1.f);
	double DureeClip(FName Espece, FName Clip) const;
	void Place(FVCBete& B, const FVector& P, double Yaw, double Roulis = 0.0, double Tangage = 0.0);
	void Regard(FVCBete& B, const FVector& P, double Yaw, double HautTete, double Poids);
	bool Sol(const FVector& P, double Dessus, double Dessous, const AActor* Sauf, double& Z) const;

	void RecenseChiens();
	void TickChien(FVCChien& D, float Dt);
	void TickChat(FVCChat& D, float Dt);
	void Fuit(FVCChat& D);
	void RecensePigeons();
	void TickPigeon(FVCPigeon& D, float Dt);
	void Rend(FVCPigeon& D);
	void SuitPigeon(FVCPigeon& D, const AActor* A, float Dt);
	void TickMouettes(float Dt);
	void TickMouettesGuidees(float Dt);
	bool ChargeVols();

	UPROPERTY() TObjectPtr<AVCAnimauxActeur> Acteur;
	UPROPERTY() TObjectPtr<AActor> Hote;
	UPROPERTY() TObjectPtr<UClass> ClassePigeon;

	struct FVol { FVector Centre; double Rayon = 1500.0, Hauteur = 1200.0, Vitesse = 850.0, Sens = 1.0, Phase = 0.0; };
	TMap<FName, TArray<FName>> Robes;
	TMap<FName, double> Vitesses;                   // « espèce/clip » -> cm/s
	TMap<FName, TPair<FName, FVector>> Attaches;
	TArray<FVCChien> Chiens;
	TArray<FVCChat> Chats;
	TArray<FVCPigeon> Pigeons;
	TArray<FVCMouette> Mouettes;
	TArray<TWeakObjectPtr<AActor>> TousPigeons;
	TArray<TPair<FVector, double>> Perchoirs;
	TArray<FVol> Vols;
	struct FPerchoirVol { FVector P = FVector::ZeroVector; double Lacet = 0.0; int32 Boucle = 0; double UDepart = 0.0, URetour = 0.0; FVector D1, D2, R1, R2; };
	TArray<FPerchoirVol> PerchoirsVol;
	TArray<TSharedPtr<FVCBoucle>> Boucles;
	TSharedPtr<FVCReglesVol> ReglesMouette;
	bool bVolsLus = false, bGuidees = false;
	FDoubleProperty* PEtat = nullptr;
	FVector Cam = FVector::ZeroVector, Pion = FVector::ZeroVector, VPion = FVector::ZeroVector;
	bool bPion = false, bLu = false, bEchec = false;
	double T = 0.0, ProchainChiens = 0.0, ProchainTous = 0.0, ProchainPigeons = 0.0, ProchainesMouettes = 0.0, ProchainJournal = 0.0, ProchaineRecherche = 0.0;
	double CoutMs = 0.0;
	FRandomStream Hasard;
};
