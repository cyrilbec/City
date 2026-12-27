// Objets à saisir du village sur pilotis (secteur d'essai, voir docs/GESTES.md, « Dans le bayou ») : chaise, banc, table, seau, caisse, tonneau, lanterne,
// nasse, pirogue, pagaie, porte (dans une petite remise). Posés à l'entrée du niveau d'après Data/bayou/objets.json ; maillages
// /Game/Modeles/Secteur (unreal/scripts/modeles.py), pièces mobiles animées d'après data/modeles/secteur_bayou.json, gestes du personnage
// d'après data/modeles/gestes_secteur.json.
//
// Un geste est joué par un personnage masqué (le squelette Rocketbox des gestes, os « objet » compris) ; sa pose est reportée sur le
// mannequin des interactions (VCGesteAnim), que Camille copie, et l'objet suit l'os « objet ». F : s'asseoir, se lever, prendre, poser,
// ouvrir. R : l'autre usage (verser, vider, ouvrir la caisse, allumer, lever la lanterne...). vc.objets 0 : tout est retiré.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCBras.h"
#include "VCObjets.generated.h"

class ACameraActor;
class ACharacter;
class APlayerController;
class AVCBayouPorteur;
class FJsonObject;
class UAnimSequence;
class UPointLightComponent;
class USceneComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;

struct FVCPisteObj { FString Os; bool bRotation = true; int32 Axe = 0; TArray<FVector2D> Cles; };
struct FVCAnimObj { float Duree = 1.f; int32 Images = 30; TArray<FVCPisteObj> Pistes; };
struct FVCGesteObj
{
	FString Id, AnimObj;
	float Duree = 1.f, DebutAnim = 0.f;
	bool bBoucle = false;
	TArray<TPair<float, FString>> Ev;
	TWeakObjectPtr<UAnimSequence> Seq;
};
struct FVCCatalogue
{
	FString Id;
	FVector Origine = FVector::ZeroVector;                 // origine du geste (main droite) dans le repère du maillage, cm
	TMap<FString, FVector> Prises;                          // repère du maillage, cm
	TMap<FString, FString> Fichiers;                        // partie -> nom du maillage
	TMap<FString, FVector> Pivots;                          // partie -> pivot, cm
	TMap<FString, FString> Parents;                         // partie -> partie qui la porte (hors « corps »)
	TMap<FString, FVCAnimObj> Anims;
	TMap<FString, FVCGesteObj> Gestes;
};
struct FVCEtatPartie { FVector Depl = FVector::ZeroVector; FVector Angles = FVector::ZeroVector; };
struct FVCObjet
{
	FString Nom, Id, Libelle, Genre;                        // Genre : siege, porter, porte, usage, decor
	TSharedPtr<FJsonObject> Regle;
	TWeakObjectPtr<AVCBayouPorteur> Acteur;
	TWeakObjectPtr<USceneComponent> Racine;
	TMap<FString, TWeakObjectPtr<UStaticMeshComponent>> Parties;
	TMap<FString, FVCEtatPartie> Etats;
	TWeakObjectPtr<UPointLightComponent> Lumiere;
	FTransform Place;                                       // placement de départ
	bool bOuvert = false, bAllume = false;
	bool bRemplace = false;                                 // repris par le système générique (VCGenerique)
};

UCLASS()
class VCBAYOU_API UVCObjetsSousSysteme : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool DoesSupportWorldType(const EWorldType::Type T) const override { return T == EWorldType::Game || T == EWorldType::PIE; }
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& W) override;
	virtual void Deinitialize() override;
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UVCObjetsSousSysteme, STATGROUP_Tickables); }

	/** L'invite à l'écran (vide : rien à proposer), dessinée par VCBayou. */
	FString Invite() const;
	/** Touche F (bAutre : touche R). Vrai si la touche est prise. */
	bool Action(bool bAutre);

private:
	enum class EEtat : uint8 { Libre, Approche, Geste, Boucle, Porte };

	bool Charger();
	bool Creer(FVCObjet& O, const TSharedPtr<FJsonObject>& R);
	void Activer(bool b);
	double Sol(double X, double Y) const;
	const FVCCatalogue* Cat(const FVCObjet& O) const;
	ACharacter* Camille() const;
	bool Evaluer(const FVCCatalogue& C, const FString& Geste, float T);
	FTransform ObjetRel(const FVCCatalogue& C) const;       // l'objet (repère du maillage) par rapport au personnage des gestes
	FVector OsSource(const TCHAR* Nom) const;               // repère du composant
	bool Lancer(int32 I, const FString& Geste, bool bAligner);
	void Commencer();
	void Terminer();
	void Lacher();
	void Animer(FVCObjet& O, const FString& Anim, float T);
	void PoserParties(FVCObjet& O);
	void Mains(const FTransform& Base, float Dt, bool bPorte);
	void Bras(const USkeletalMeshComponent* Corps, bool bPorte);     // consigne du nœud VCBras
	void SuivreBras(float Dt);
	void Suivre(const FVCCatalogue& C, const USkeletalMeshComponent* Corps, float Dt);   // en portant : l'objet va dans la main (déplace Scene)
	void Proposer();
	int32 Trouver(const FString& Nom) const;
	void Remettre();
	void TickEssai(float Dt);
	void Noter(const FString& Quoi);

	UPROPERTY(Transient) TObjectPtr<AVCBayouPorteur> Porteur;
	UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> Source;
	UPROPERTY(Transient) TArray<TObjectPtr<UAnimSequence>> Gardees;
	UPROPERTY(Transient) TObjectPtr<ACameraActor> Cam;

	TMap<FString, FVCCatalogue> Catalogue;
	TArray<FVCObjet> Objets;
	FTransform RefObjet = FTransform::Identity;             // os « objet » au repos, repère du composant
	bool bPret = false, bActif = true, bMoi = false;

	EEtat Etat = EEtat::Libre;
	int32 Courant = INDEX_NONE, Propose = INDEX_NONE, Porte_ = INDEX_NONE;
	FString GesteCourant, Suivant;                          // geste en cours, geste enchaîné à la fin
	TArray<FString> Boucles;                                // [boucle, sortie]
	float TGeste = 0.f, TApproche = 0.f, TPorte = 0.f, Invisible = 0.f;
	int32 EvFait = 0;
	FVector DepartPos = FVector::ZeroVector, CiblePos = FVector::ZeroVector;
	float DepartLacet = 0.f, CibleLacet = 0.f;
	FTransform Scene;                                       // repère du personnage pendant le geste (monde)
	float PoidsMain[2] = { 0.f, 0.f };
	float PoidsBras = 0.f;                                  // poids du nœud VCBras
	float Entree = 0.f;                                     // début d'un portage
	FVCBrasConsigne Consigne;                               // dernière consigne donnée au nœud
	bool bLeve = false;                                     // lanterne tenue haut
	TWeakObjectPtr<USkeletalMeshComponent> Mannequin;       // le mannequin qui joue le geste en cours
	TWeakObjectPtr<AActor> SiegeIgnore;                     // siège que la capsule traverse encore
	FVector Buste = FVector::ZeroVector;                    // écart du buste de Camille à son repos, suivi par l'objet porté
	FTransform PorteCour = FTransform::Identity;            // objet porté par rapport au maillage de Camille

	// essai automatique
	FString Dossier, Journal, JournalOs;
	int32 RefsEcrites = 0;                                  // squelettes dont la pose de référence est dans os.txt
	TArray<TSharedPtr<FJsonObject>> Vues;
	int32 IVue = -1, NbPris = 0, IAction = 0;
	float TVue = 0.f, Prochaine = 0.f, Horloge = 0.f;
	double FinEssai = 0.0;
};
