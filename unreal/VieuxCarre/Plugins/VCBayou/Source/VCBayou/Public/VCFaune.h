// Les bêtes du secteur d'essai du village (docs/ANIMAUX.md) : chiens, poules, grand héron, alligator à squelette, menés d'après
// data/faune/referentiel.json et placés d'après « vie.faune » de Data/secteurs/bayou.json. Animation : UVCAnimauxAnim (greffon VCAnimaux). Sol, eau, troncs et heure :
// UVCBayouSousSysteme. Rien n'est enregistré dans le niveau. Retour arrière : -VCFauneNon, ou « vc.faune 0 », ou retirer « vie.faune » de la fiche du bayou.
// Repère du plan : mètres, x est, y nord, eau à z = 0 ; caps en radians, 0 = +x, sens direct.
#pragma once

#include "CoreMinimal.h"
#include "VCBayouRepere.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCFaune.generated.h"

class ACameraActor;
class UAnimSequence;
class UCapsuleComponent;
class USkeletalMesh;
class USkeletalMeshComponent;
class USoundAttenuation;
class USoundBase;
class UVCAnimauxAnim;
class UVCBayouSousSysteme;
class AVCBayouPorteur;
class FJsonObject;

struct FVCEvenement { float T = 0.f; FName Nom; };
struct FVCInfoClip { float Duree = 1.f; bool bBoucle = true; float Vitesse = 0.f; TArray<FVCEvenement> Ev; };
struct FVCPlage { float De = 0.f, A = 24.f; TArray<TPair<FName, float>> Choix; };

struct FVCEspeceFaune
{
	FName Id;
	float Rayon = 0.2f, Fuite = 0.f, Approche = 1.f;
	TMap<FName, FVCInfoClip> Clips;
	TArray<FVCPlage> Activites;
	// déplacements portés par les clips d'envol, d'atterrissage (mètres ; x vers l'avant, z vers le haut)
	FVector2D Envol = FVector2D::ZeroVector, Pose = FVector2D::ZeroVector;
};

/** Un pas du programme d'une bête. */
struct FVCPas
{
	enum EGenre : uint8 { Joue, Va, Nage, Glisse, Vol };
	EGenre G = Joue;
	FName Clip;
	float Duree = 0.f, Vitesse = 0.f, Fondu = 0.25f, Cadence = 1.f;
	FVector Cible = FVector::ZeroVector;          // Va, Nage, Glisse, Vol : point visé (plan) ; Glisse et Vol : z de départ repris de la bête
	FName Marque;
};

struct FVCIndividu
{
	FString Nom;
	int32 Esp = 0;
	TWeakObjectPtr<USkeletalMeshComponent> C;
	TWeakObjectPtr<UVCAnimauxAnim> An;
	TWeakObjectPtr<UCapsuleComponent> Capsule;
	TSharedPtr<FJsonObject> Fiche;
	FVector Chez = FVector::ZeroVector, Nuit = FVector::ZeroVector, P = FVector::ZeroVector;
	float Cap = 0.f, CapChez = 0.f, Tangage = 0.f, Rayon = 6.f, V = 0.f;
	TArray<FVCPas> File;
	FVCPas Pas;
	bool bPas = false, bEau = false, bVol = false, bEvenements = true;
	float TPas = 0.f, TClip = 0.f, Cadence = 1.f, Bloque = 0.f, Calme = 0.f, DepuisReaction = 100.f, Regard = 0.f;
	FVector Depart = FVector::ZeroVector;
	FName Activite, Reaction, Clip;
	int32 Poste = 0;
};

UCLASS()
class VCBAYOU_API UVCFauneSousSysteme : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& W) override;

	bool bInstalle = false;          // grande carte : rien n'est posé avant qu'on approche (VCBayouRepere)
	void Installer(UWorld& W);
	virtual void Deinitialize() override;
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override;

	/** Impose une activité, « clip:<nom> », « fuite » ou « alerte » à une bête (essai et console). */
	void Ordonner(const FString& Nom, const FString& Ordre);
	void Remettre(const FString& Nom);

private:
	bool Charger();
	void Activer(bool b);
	int32 Trouver(const FString& Nom) const;

	// comportement
	void Choisir(FVCIndividu& B);
	void Programme(FVCIndividu& B, FName Activite);
	void Reagir(FVCIndividu& B, float Dt);
	void Avancer(FVCIndividu& B, float Dt);
	void Commencer(FVCIndividu& B, const FVCPas& P);
	void Finir(FVCIndividu& B);
	void Poser(FVCIndividu& B);
	void Couper(FVCIndividu& B);          // abandonne le programme en cours

	// briques du programme
	const FVCInfoClip* Info(const FVCIndividu& B, FName Clip) const;
	void J(FVCIndividu& B, const TCHAR* Clip, float Duree = 0.f, float Fondu = 0.3f);
	void V(FVCIndividu& B, const FVector& Cible, const TCHAR* Clip, float Vitesse = 0.f, FName Marque = NAME_None);
	void Vers(FVCIndividu& B, FVCPas::EGenre G, const FVector& Cible, const TCHAR* Clip, float Duree = 0.f, float Vitesse = 0.f);
	bool Point(const FVCIndividu& B, const FVector& Centre, float RMin, float RMax, FVector& Sortie);
	void Envoler(FVCIndividu& B, const FVector& Arrivee);

	// monde
	float Sol(const FVCIndividu& B, double X, double Y, double ZRef) const;          // hauteur du sol (planches comprises), m
	bool Permis(const FVCIndividu& B, const FVector& Ou, float& Z) const;
	bool Barre(const FVCIndividu& B, const FVector& De, const FVector& A) const;
	static FVector Ue(const FVector& P) { return VCBayouRepere::Ue(P); }
	static FVector Plan(const FVector& U) { return VCBayouRepere::Plan(U); }

	void Sonner(FVCIndividu& B, FName Evenement);
	UAnimSequence* Sequence(int32 Esp, FName Clip);
	void TickEssai(float Dt);

	UPROPERTY(Transient) TObjectPtr<AVCBayouPorteur> Porteur;
	UPROPERTY(Transient) TMap<FString, TObjectPtr<UAnimSequence>> Sequences;
	UPROPERTY(Transient) TMap<FString, TObjectPtr<USoundBase>> Sons;
	UPROPERTY(Transient) TMap<int32, TObjectPtr<USoundAttenuation>> Portees;
	UPROPERTY(Transient) TArray<TObjectPtr<USkeletalMeshComponent>> Comps;
	UPROPERTY(Transient) TArray<TObjectPtr<UCapsuleComponent>> Capsules;
	TArray<FVCEspeceFaune> Especes;
	TArray<FVCIndividu> Betes;
	TMap<FString, int32> PorteeSon;          // « espèce_événement » -> portée en mètres (sons.json)
	TWeakObjectPtr<UVCBayouSousSysteme> Bayou;
	FRandomStream Hasard;
	bool bPret = false, bActif = true;
	double Horloge = 0.0;
	float Heure = 8.f;
	FVector Joueur = FVector(-1e6, 0, 0), Camera = FVector::ZeroVector;
	float VitesseJoueur = 0.f;
	bool bAccroupi = false;
	int32 SonsJoues = 0, SonsAbsents = 0;

	// essai automatique (-VCFauneEssai=<dossier>)
	TArray<TSharedPtr<FJsonObject>> Vues;
	FString Dossier, Journal;
	int32 IVue = -1, NbPris = 0;
	float TVue = 0.f, ProchaineImage = 0.f, CapVue = 0.f;
	double FinEssai = 0.0;
	TWeakObjectPtr<ACameraActor> Cam;
};
