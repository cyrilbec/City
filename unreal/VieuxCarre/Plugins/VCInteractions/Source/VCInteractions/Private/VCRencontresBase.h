// Ce que partagent les scènes de rencontre : la classe de base et ses outils (personnages, animaux, accessoires, sons, caméra, le joueur).
#pragma once

#include "CoreMinimal.h"
#include "VCGesteAnim.h"

class ACharacter;
class ACameraActor;
class APlayerController;
class UAnimSequence;
class UAudioComponent;
class UPointLightComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;
class UVCAnimauxAnim;
class UVCRencontres;
class UVCInteractionSousSysteme;
class FJsonObject;
class USoundBase;

/** Un personnage Rocketbox de la scène. */
struct FVCPerso
{
	TWeakObjectPtr<USkeletalMeshComponent> C;
	TWeakObjectPtr<UVCGesteAnim> A;
	FVector P = FVector::ZeroVector;            // pieds
	float Cap = 0.f, CapVoulu = 0.f;
	FString Sexe;
	FVCGeste Vise;                              // retouches voulues (monde) ; lissées à chaque image
	bool Valide() const { return C.IsValid() && A.IsValid(); }
};

/** Un animal à squelette (greffon VCAnimaux). */
struct FVCAnimal
{
	TWeakObjectPtr<USkeletalMeshComponent> C;
	TWeakObjectPtr<UVCAnimauxAnim> A;
	FString Espece, Clip;
	FVector P = FVector::ZeroVector;
	float Cap = 0.f;
	double DebutClip = 0.0;
	bool Valide() const { return C.IsValid() && A.IsValid(); }
};

/** Ce que la scène demande au joueur (monde). */
struct FVCJoueur
{
	float Descente = 0.f, Genou = 0.f, Penche = 0.f;
	FVector Regard = FVector::ZeroVector;
	float PoidsRegard = 0.f, RoulisTete = 0.f;
	FVector Main[2] = { FVector::ZeroVector, FVector::ZeroVector };       // 0 gauche, 1 droite
	float PoidsMain[2] = { 0.f, 0.f };
	FVector Doigts[2] = { FVector::ZeroVector, FVector::ZeroVector };
	FVector Paume[2] = { FVector::ZeroVector, FVector::ZeroVector };
	float Poing[2] = { 0.f, 0.f };
};

struct FVCRencontre : public TSharedFromThis<FVCRencontre>
{
	virtual ~FVCRencontre() = default;

	FString Id, Titre;
	FVector Lieu = FVector::ZeroVector;          // sol (cm), recalé à la création
	float Cap = 0.f;                             // sens de la scène (degrés)
	float Heure = -1.f;                          // heure conseillée aux essais
	TSharedPtr<FJsonObject> Cfg;
	UVCRencontres* S = nullptr;
	bool bMontee = false;
	int32 Phase = 0;                             // 0 rien ; 1 le joueur rejoint sa place ; 2 scène ; 3 sortie
	float T = 0.f, TPhase = 0.f;

	// ---- à écrire par chaque scène
	virtual void Monter() {}
	virtual void Demonter();
	virtual void Veiller(float Dt) {}                            // personne ne joue : vie propre
	/** Invite si le joueur (en P) peut commencer, vide sinon. */
	virtual FString Proposer(const FVector& P) { return FString(); }
	/** Place et sens où le joueur doit se mettre avant de commencer. */
	virtual void Place(FVector& P, float& C) { P = Lieu; C = Cap; }
	virtual void Debut() {}
	virtual void Jouer(float Dt) {}                              // Phase 2
	virtual bool Sortir(float Dt) { return TPhase > 1.0f; }      // Phase 3 : vrai quand fini
	virtual void Fin() {}
	/** Instants (s après le début) des images d'essai. */
	virtual TArray<float> Instants() const { return { 3.f, 7.f, 11.f }; }

	// ---- commun
	void Commencer();
	void Arreter();                                              // F ou marche : passe à la sortie
	bool Avancer(float Dt);                                      // faux quand la rencontre est terminée

	// Le joueur
	FVCJoueur Cam;
	ACharacter* Perso = nullptr;
	APlayerController* PC = nullptr;
	UVCInteractionSousSysteme* In = nullptr;
	float DemiCapsule = 90.f;
	FVector SolJoueur() const;                                  // sous ses pieds
	FVector AvantJoueur() const;
	FVector OsJoueur(const TCHAR* Os) const;
	/** Plante le joueur en place sans approche (assis). */
	bool bAssise = false;

	// monde
	bool Sol(const FVector& P, float& Z, float Haut = 250.f, float Bas = 400.f) const;
	UObject* Charge(const FString& Chemin) const;
	template <class U> U* Actif(const FString& Chemin) const { return Cast<U>(Charge(Chemin)); }
	UStaticMeshComponent* Piece(const FString& Chemin, const FTransform& T, bool bOmbre = true);
	/** Forme simple du moteur (cube, cylindre, sphère) teintée. Dimensions en cm. */
	UStaticMeshComponent* Forme(const TCHAR* Quoi, const FVector& P, const FVector& Taille, const FLinearColor& Couleur, const FRotator& R = FRotator::ZeroRotator);
	static void Placer(UStaticMeshComponent* C, const FVector& P, const FRotator& R = FRotator::ZeroRotator);
	/** Tige entre deux points (forme cylindre). */
	static void Tendre(UStaticMeshComponent* C, const FVector& A, const FVector& B, float Diametre);
	UPointLightComponent* Lampe(const FVector& P, const FLinearColor& Couleur, float Candelas, float Rayon);
	UAudioComponent* Son(const FString& Nom, const FVector& P, float Volume = 1.f, bool bBoucle = false, float Portee = 1500.f);
	UAudioComponent* SonActif(const FString& Chemin, const FVector& P, float Volume, float Portee);
	void Dire(const FString& Qui, const FString& Texte, float Duree = 4.f);

	// personnages
	FVCPerso NouveauPerso(const FString& Nom, const FVector& P, float Cap, const FString& Clip, bool bCorps = true);
	UAnimSequence* Clip(const FString& Sexe, const FString& Nom) const;
	void JouerClip(FVCPerso& F, const FString& Nom, float Fondu = 0.5f, float Vitesse = 1.f);
	void Animer(FVCPerso& F, float Dt);                          // position, sens, retouches
	FVector OsPerso(const FVCPerso& F, const TCHAR* Bip) const;

	// animaux
	FVCAnimal NouvelAnimal(const FString& Espece, const FString& Robe, const FVector& P, float Cap);
	bool JouerBete(FVCAnimal& B, const FString& Clip, float Fondu = 0.3f, bool bBoucle = true, float Cadence = 1.f);
	void PoserBete(FVCAnimal& B) const;
	FVector OsBete(const FVCAnimal& B, const TCHAR* Os) const;

	// caméra : vise Cible depuis (Lacet autour du sens de la scène, distance, hauteur), avec une lente dérive
	void Camera(const FVector& Cible, float Lacet, float Distance, float Haut, float Champ = 55.f);
	void CameraRendre();

	TArray<TWeakObjectPtr<UActorComponent>> Choses;
	TWeakObjectPtr<ACameraActor> Vue;
	bool bCamPosee = false;
	FVector CamP = FVector::ZeroVector, CamC = FVector::ZeroVector;
	float Dt_ = 0.016f;

protected:
	void TickApproche(float Dt);
	void AppliquerJoueur(float Dt);
	FVCGeste LisseG;                              // retouches lissées du mannequin du joueur
	float PoidsBras[2] = { 0.f, 0.f };
	FVector MainLisse[2] = { FVector::ZeroVector, FVector::ZeroVector };
	float Estompe = 1.f;                          // 1 pendant la scène, redescend à la sortie
	TWeakObjectPtr<UVCGesteAnim> AnimJoueur;
	UAnimSequence* Repos = nullptr;
};

TSharedPtr<FVCRencontre> VCCreerRencontre(const FString& Type);
