// Base commune des quartiers posés dans la grande carte ou sur leur carte à part (docs/STRUCTURE.md, « Poser un quartier »).
// Lit la fiche du secteur, Data/secteurs/<cle>.json (copie de monde/zones/<NN>/<secteur>.json, format monde/formats/contenu.schema.json) et pose :
// copies avec leurs règles d'affichage, collisions, lampes, lieux, passages. Dans la grande carte, tout se pose à l'approche, réparti sur
// plusieurs images, et se retire au loin. Chaque greffon ne garde que ce qui lui est propre (tramway, bateau à aubes, roue du moulin…).
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCOutils.h"
#include "VCZones.h"
#include "VCQuartier.generated.h"

class ACameraActor;
class ACharacter;
class APlayerController;
class APostProcessVolume;
class UAnimSequence;
class UAudioComponent;
class UBoxComponent;
class UDirectionalLightComponent;
class UExponentialHeightFogComponent;
class UInstancedStaticMeshComponent;
class UMaterialParameterCollection;
class UPointLightComponent;
class USkeletalMeshComponent;
class USkyAtmosphereComponent;
class USkyLightComponent;
class UStaticMeshComponent;
struct FStreamableHandle;

/** L'acteur vide qui porte tout ce qu'un quartier pose. */
UCLASS(NotPlaceable, Transient)
class VCMONDE_API AVCQuartierPorteur : public AActor
{
	GENERATED_BODY()
public:
	AVCQuartierPorteur();
};

/** Règles d'affichage d'un lot de copies (« regles » d'une pose). Sans règle : visible de partout, avec ombre, sans collision. */
struct VCMONDE_API FVCRegles
{
	double CullDebut = 0.0, CullFin = 0.0;          // m : la copie s'efface entre les deux ; 0 : jamais
	double Des = 0.0;                                // m : invisible en deçà
	double Vent = 0.0;                               // m : au-delà, le vent ne bouge plus la copie ; 0 : partout
	double Tronc = 0.0;                              // m : rayon du tronc à l'échelle 1, pour ce qui arrête le joueur ; 0 : rien
	bool bOmbre = true, bRayons = true, bChamp = true, bIndirect = true, bSolide = false, bSeul = false;
	FString Cache;                                   // cache des ombres : « statique », « rigide » ou vide
	void Lire(const FJsonObject& O);
	void Appliquer(UInstancedStaticMeshComponent& C) const;
};

/** Une vue d'essai (Data/<cle>/vues.json). */
struct FVCVue
{
	FString Nom, Action, Cmd;
	FVector P = FVector::ZeroVector;
	float Cap = 0.f, Tangage = 0.f, Heure = 10.f, Champ = 75.f, Duree = 5.f, Pluie = -1.f, Elan = 0.f, Pas = 1.f;
	double Bateau = -1e9;
	float Cote = 0.f, Avant = -1.f;          // m : caméra de profil qui suit le joueur, à côté et devant lui
	int32 Images = 1;
};

struct FVCLieu { FString Nom, Texte; FVector2D P; bool bVu = false; };
struct FVCPassage { FVector2D P; float R = 8.f; FString Nom, Carte; int32 Lieu = 0; };

UCLASS(Abstract)
class VCMONDE_API UVCQuartierSousSysteme : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& W) override;
	virtual void Deinitialize() override;

	/** Le quartier est-il posé en entier ? Dans la grande carte, il ne l'est que près du joueur. */
	bool Posee() const { return Porteur != nullptr && !AFaire.Num(); }
	const FVCZone& LaZone() const { return Zone; }

	// ---- lus par le dessin
	float TitreAlpha() const { return FMath::SmoothStep(0.f, 1.f, TTitre) * (1.f - FMath::SmoothStep(5.f, 6.5f, TTitre)); }
	virtual FString Invite() const { return InviteF; }
	/** Compteur en voiture, vide à pied. */
	virtual FString Compteur() const { return FString(); }
	/** Faux : rien ne s'écrit à l'écran (dialogue, cinématique). */
	virtual bool EcranVisible() const { return true; }
	/** Hauteur de l'invite, sur 1080. */
	virtual float HauteurInvite() const { return 930.f; }
	FString Titre, SousTitre;
	void Annoncer(const FString& T, const FString& S) { Titre = T; SousTitre = S; TTitre = 0.f; }
	/** Aucun essai en cours, aucun titre à l'écran. */
	bool Libre() const { return IVue < 0 && TTitre > 6.5f; }
	virtual void ReglerHeure(float A) { Heure = FMath::Fmod(A + 24.f, 24.f); }
	float LireHeure() const { return Heure; }

protected:
	// ---- ce que chaque quartier dit de lui
	/** Nom du quartier dans Data/zones.json, Data/secteurs/ et Data/<cle>/vues.json. */
	virtual const TCHAR* Cle() const PURE_VIRTUAL(UVCQuartierSousSysteme::Cle, return TEXT(""););
	/** Sa carte à part. */
	virtual const TCHAR* Carte() const PURE_VIRTUAL(UVCQuartierSousSysteme::Carte, return TEXT(""););
	/** Début des options de lancement : -<Nom>Essai=, -<Nom>Vues=, -<Nom>Heure=. */
	virtual const TCHAR* Option() const PURE_VIRTUAL(UVCQuartierSousSysteme::Option, return TEXT(""););
	/** Collection de matières qui porte la place du quartier ; vide s'il n'en a pas. */
	virtual FString Collection() const { return FString(); }
	/** Lit ce qui lui est propre, avant toute pose. */
	virtual void Preparer(const FJsonObject& O) {}
	/** Pose ce qui lui est propre, après les copies, les lampes et les lieux. */
	virtual void PoserPropre(const FJsonObject& O) {}
	/** Dernière étape : tout est posé. */
	virtual void Fini() {}
	/** Assets propres à charger en tâche de fond avant la pose. */
	virtual void ACharger(const FJsonObject& O, TFunctionRef<void(const FString&)> Ajoute) {}
	/** Vide ce qui lui est propre, quand le quartier se retire. */
	virtual void Vide() {}
	/** Faux tant que le joueur se sert de quelque chose d'ici (voiture, tramway). */
	virtual bool PeutSeRetirer(const FVector& Joueur) const { return true; }
	/** Posé d'emblée et jamais retiré, où que soit le joueur (essai automatique). */
	virtual bool Force() const { return EnEssai(); }
	/** Un lot de copies vient d'être posé (repère du porteur, cm). */
	virtual void LotPose(const FString& Nom, const FVCRegles& R, const TArray<FTransform>& T) {}
	/** Une copie à règle « seul » : un composant à elle (ce qui tourne ou bouge). */
	virtual void SeulePosee(const FString& Nom, UStaticMeshComponent* C) {}
	virtual void LampePosee(UPointLightComponent* L, const FJsonObject& Q) {}
	virtual void SonPose(UAudioComponent* C, const FJsonObject& Q) {}

	// ---- essai automatique : vues libres et marche sont communes, le reste est propre au quartier
	/** Met en place une vue dont l'action est propre au quartier ; faux : vue libre, ou marche. */
	virtual bool PoserVue(const FVCVue& X) { return false; }
	virtual void SuivreVue(const FVCVue& X, float Dt) {}
	/** Position (monde) notée avec les mesures. */
	virtual FVector PositionEssai() const;
	/** Colonnes de plus dans mesures.txt. */
	virtual FString Notes() const { return FString(); }
	void VueLibre(const FVCVue& X);
	void VueJoueur(const FVCVue& X);
	void MontrerJoueur(bool b);

	// ---- repères : Ue (VCOutils) = repère du porteur ; Monde = position dans le monde ; Plan = d'un point du monde au plan
	static FVector Ue(double X, double Y, double Z) { return VCOutils::Ue(X, Y, Z); }
	FVector Monde(double X, double Y, double Z) const { return Zone.Monde(Ue(X, Y, Z)); }
	FVector Plan(const FVector& M) const { const FVector L = Zone.Local(M); return FVector(L.X / 100.0, -L.Y / 100.0, L.Z / 100.0); }

	// ---- briques
	UStaticMeshComponent* Piece(const FString& Nom, USceneComponent* Parent = nullptr, const FTransform& T = FTransform::Identity);
	/** Lot vide de copies, à remplir par le quartier. */
	UInstancedStaticMeshComponent* Copies(const FString& Nom, int32 NbPerso = 0);
	/** Boîte de collision (cm, repère du porteur ou de l'acteur). */
	UBoxComponent* Boite(const FVector& Centre, const FVector& Demi, const FRotator& R, AActor* A = nullptr);
	/** [x, y, z, demi-tailles, angle, tangage] : mètres et radians du plan. */
	UBoxComponent* Boite(const TArray<double>& Q, AActor* A = nullptr);
	USkeletalMeshComponent* Gens(const FString& Nom, const FVector& P, float Lacet, USceneComponent* Parent = nullptr);
	USkeletalMeshComponent* Animal(const FString& Espece, const FString& Robe, const FVector& P, float Lacet);
	UAnimSequence* Clip(const FString& Sexe, const FString& Nom) const;
	void Jouer(USkeletalMeshComponent* C, UAnimSequence* A, float Depart = -1.f) const;
	/** Son en boucle ; Portee 0 : à plat, partout. */
	UAudioComponent* Son(const FString& Nom, const FVector& P, float Volume, float Rayon, float Portee, USceneComponent* Parent = nullptr);
	void Sonner(const FString& Nom, const FVector& P, float Volume = 1.f, float Portee = 40.f, float Grave = 1.f);
	UPointLightComponent* Lampe(const FJsonObject& Q);
	/** Dessus du sol (m du plan) sous un point, cherché depuis Haut sur 12 m. */
	float Sol(double X, double Y, double Haut) const;

	// ---- pose : tout de suite sur sa carte, répartie sur plusieurs images dans la grande carte
	void Etaler(TFunction<void()> F);
	void ParElement(const FJsonObject& O, const TCHAR* Nom, TFunction<void(const TSharedPtr<FJsonValue>&)> F);
	/** À appeler en tête de Tick : pose à l'approche, retrait au loin. Vrai si le quartier est posé et le joueur prêt. */
	bool Suivre(float Dt);
	bool EnEssai() const { return !Dossier.IsEmpty(); }
	void TickEssai(float Dt);
	/** Nomme les lieux qu'on découvre. */
	void TickLieux(float Dt);

	float LoinGens = 9000.f, LoinAnimaux = 14000.f, RayonCris = 800.f;          // cm
	float RayonLieux = 14.f;                                                      // m
	bool bCompteLieux = true;                                                     // « (3 / 21) » après le nom du lieu
	float AttenteEssai = 16.f;                                                    // s avant la première vue
	bool bLieuxCoupent = false;                                                   // un lieu découvert remplace le titre à l'écran
	bool bVuesParDebut = false;                                                   // -<Nom>Vues= donne des débuts de noms et non des noms entiers

	UPROPERTY(Transient) TObjectPtr<AVCQuartierPorteur> Porteur;
	UPROPERTY(Transient) TObjectPtr<APostProcessVolume> Etalon;
	UPROPERTY(Transient) TObjectPtr<UMaterialParameterCollection> MpcVille;
	UPROPERTY(Transient) TObjectPtr<ACameraActor> Cam;
	TWeakObjectPtr<UDirectionalLightComponent> Soleil;          // le ciel de sa carte ; rien dans la grande carte, on n'y touche pas
	TWeakObjectPtr<USkyLightComponent> Ciel;
	TWeakObjectPtr<UExponentialHeightFogComponent> Brume;
	TWeakObjectPtr<USkyAtmosphereComponent> Atmo;
	TWeakObjectPtr<UStaticMeshComponent> Etoiles;
	TWeakObjectPtr<APlayerController> PC;
	TWeakObjectPtr<ACharacter> Perso;

	FVCZone Zone;                                       // sur sa carte : identité ; dans la grande carte : la place de Data/zones.json
	TSharedPtr<FJsonObject> Donnees;                    // la fiche, gardée tant que le quartier est posé
	TArray<FVCLieu> Lieux;
	TArray<FVCPassage> Passages;
	TSet<FString> Decouverts;                           // lieux déjà nommés, gardés quand le quartier se retire
	TArray<FVCVue> Vues;
	FVCVue VueType;                                     // valeurs d'une vue qui ne dit rien
	FString Dossier, Mesures, InviteF;                  // Dossier : essai automatique (-<Nom>Essai=dossier)
	int32 IVue = INDEX_NONE, NbCopies = 0, NbLots = 0, Trouves = 0;
	float Heure = 10.f, NuitEcrite = -1.f, Dedans = 0.f, Horloge = 0.f, TTitre = 1e3f, ProchainCri = 3.f;
	float TVue = 0.f, TPose = 0.f;                      // essai : temps depuis la dernière image, depuis le début de la vue
	bool bEtale = false;

private:
	void Poser();
	void Retirer();
	void PoserCopies(const FJsonObject& O);
	void PoserCommun(const FJsonObject& O);
	void Terminer(double Debut);
	void Precharger(const FJsonObject& O);
	void Avancer(double Budget);
	void Vider(double Budget);
	void ChangerVue(int32 k);
	void Lacher();                                      // écran, chargements, étapes en attente

	TSharedPtr<class SWidget> Ecran;
	TArray<TFunction<void()>> AFaire;                   // les étapes de pose qui restent
	int32 Rang = 0;
	TSharedPtr<FStreamableHandle> Prepare;
	bool bIllisible = false;
	int32 NbPris = 0, NbDt = 0;
	float SommeDt = 0.f, SommeGpu = 0.f, SommeJeu = 0.f, SommeRendu = 0.f;
	bool bPris = false, bSuite = false;

protected:
	TArray<TWeakObjectPtr<AActor>> ARetirer;            // acteurs qu'on vide image après image
};
