// Ce qu'un objectif voit et commande : le joueur, les acteurs de l'histoire, les paroles, la caméra, les souvenirs.
#pragma once

#include "CoreMinimal.h"
#include "Dom/JsonObject.h"
#include "VCGesteAnim.h"

class AActor;
class ACharacter;
class APlayerController;
class USkeletalMeshComponent;
class UAudioComponent;
class UVCAnimauxAnim;
class UVCInteractionSousSysteme;

/** Un acteur de l'histoire : personne (passant Rocketbox), bête (VCAnimaux), ou décor (objet, lampe, enseigne, assemblage). */
struct FVCActeur
{
	enum class EGenre : uint8 { Personne, Bete, Decor };
	FString Id, Nom, Sexe = TEXT("M"), Espece;
	EGenre Genre = EGenre::Decor;
	TWeakObjectPtr<AActor> A;                         // son lacet est son cap
	TWeakObjectPtr<USkeletalMeshComponent> C;
	TWeakObjectPtr<UVCGesteAnim> G;                   // personnes
	TWeakObjectPtr<UVCAnimauxAnim> B;                 // bêtes
	FVector P = FVector::ZeroVector;                  // au sol, cm
	float Cap = 0.f, CapVoulu = 0.f;
	FString Repos = TEXT("idle_neutral_01"), Clip, Geste;
	float GesteReste = 0.f;
	// marche
	TArray<FVector> Chemin;
	int32 IChemin = 0;
	float Vitesse = 0.f, VitesseVoulue = 0.f;
	bool bArrive = true;
	bool bBloque = false;                              // décor solide : arrête le pas et le regard
	// regard : « joueur », l'identifiant d'un acteur, ou rien
	FString Regarde;
	// retouches lissées (accroupi, main...) voulues par un objectif
	float Descente = 0.f, Penche = 0.f;
	bool bDialogue = false;                           // repassé en animation simple le temps d'une conversation
	// course : mannequin caché qui joue la boucle du Game Animation Sample, reportée sur le personnage
	TWeakObjectPtr<USkeletalMeshComponent> Source;
	TWeakObjectPtr<UVCGesteAnim> SourceAnim;
	float PoidsCourse = 0.f;
	TWeakObjectPtr<UAudioComponent> Son;
	TSharedPtr<FJsonObject> Def;
	FString Porteur;                                  // décor tenu par cet acteur
	float Temps = 0.f;
	float Secousse = 0.f;                             // décor qui se débat en suivant son chemin (degrés)
	bool bBord = false;                               // à bord de la barque du bayou : place dans son repère
	FVector Bord = FVector::ZeroVector;
	float BordCap = 0.f;
};

class VCHISTOIRES_API FVCJeu
{
public:
	virtual ~FVCJeu() = default;

	// ---- joueur
	virtual UWorld* Monde() const = 0;
	virtual ACharacter* Joueur() const = 0;
	virtual APlayerController* Controleur() const = 0;
	/** Sous ses pieds. */
	virtual FVector PosJoueur() const = 0;
	virtual bool Homme() const = 0;

	// ---- barque (bayou)
	virtual bool ABord() const = 0;
	/** Position (cm) et lacet de la barque ; faux hors du bayou. */
	virtual bool Barque(FVector& P, float& Lacet) const = 0;
	virtual void Monter() = 0;
	virtual void PlacerBarque(const FVector& P, float Lacet) = 0;
	virtual void Fanal(float K) = 0;

	// ---- acteurs
	virtual FVCActeur* Acteur(const FString& Id) = 0;
	/** [x, y, z] (cm), ["id", avant, droite, haut] (repère de l'acteur), identifiant d'un acteur ou « joueur ». */
	virtual bool Point(const TSharedPtr<FJsonValue>& V, FVector& P) = 0;
	bool PointDe(const TCHAR* Cle, const TSharedPtr<FJsonObject>& O, FVector& P) { return O.IsValid() && Point(O->TryGetField(Cle), P); }
	virtual TArray<FVector> Chemin(const TSharedPtr<FJsonObject>& O, const TCHAR* Cle = TEXT("chemin")) = 0;
	virtual void Sol(FVector& P) const = 0;
	virtual void Marcher(const FString& Id, const TArray<FVector>& Points, float Vitesse) = 0;
	virtual void Halte(const FString& Id) = 0;
	virtual void Placer(const FString& Id, const FVector& P, float Cap) = 0;
	virtual void Animer(const FString& Id, const FString& Clip, float Fondu = 0.4f) = 0;
	/** Geste ponctuel : joue Clip pendant Duree puis revient au repos. */
	virtual void Geste(const FString& Id, const FString& Clip, float Duree) = 0;
	virtual void Regarder(const FString& Id, const FString& Cible) = 0;
	virtual void Tourner(const FString& Id, const FString& Cible) = 0;
	virtual void Montrer(const FString& Id, bool bOui) = 0;
	/** Ligne droite dégagée entre deux points. */
	virtual bool Voit(const FVector& De, const FVector& Vers) const = 0;
	/** Une action écrite (cinéma, scène, entrée d'étape) ; bFin : seulement son état final (passage). */
	virtual void Action(const TSharedPtr<FJsonObject>& A, bool bFin = false) = 0;

	// ---- interface
	virtual void Dire(const FString& Qui, const FString& Texte, float Duree = 0.f, const FString& Voix = FString()) = 0;
	virtual void Notifier(const FString& Texte) = 0;
	virtual void Fiche(const FString& Image, const FString& Titre, const FString& Texte) = 0;
	virtual bool FicheOuverte() const = 0;
	virtual void FermerFiche() = 0;
	/** Jauge d'attention (0..1) ; négatif : cachée. */
	virtual void Jauge(float V, const FString& Nom = FString()) = 0;
	virtual void Camera(const FVector& Position, const FVector& Cible, float Champ = 45.f, float Ouverture = 0.f) = 0;
	virtual void CameraRendre(float Fondu = 0.8f) = 0;
	/** Éclairage d'appoint chaud, sans ombre, pour les visages la nuit ; 0 cd : éteint (éteint aussi au changement d'étape). */
	virtual void Lumiere(const FVector& Position, float Candelas) = 0;
	/** Pose les lumières ou les corrige sur la caméra en cours (jamais celle du joueur) : « expo », en diaphragmes (-0.7 = plus sombre). */
	virtual void Expo(float EV) = 0;
	virtual void Bandes(bool bOui) = 0;
	/** Scène jouée : objectif et invites masqués, F et Entrée la passent. */
	virtual void Cinema(bool bOui) = 0;
	/** Une réplique est encore en cours (voix ou temps de lecture). */
	virtual bool Parle() const = 0;
	virtual void Carton(const FString& Titre, const FString& Texte, float Duree) = 0;
	/** Noir de l'écran, 0..1 (fondus). */
	virtual void Voile(float Noir) = 0;
	virtual float Noir() const = 0;
	/** Le noir se dissipe de lui-même en « Duree » secondes (après un changement d'étape). */
	virtual void Devoiler(float Duree) = 0;
	/** Présences, heure et temps de l'étape : fait à l'entrée, sauf pour un cinéma qui l'appelle sous le noir. */
	virtual void Installation() = 0;
	/** Bloque le déplacement du joueur (scènes jouées). */
	virtual void Figer(bool bOui) = 0;
	virtual void SonA(const FString& Son, const FString& Id, float Volume = 1.f, float Portee = 2500.f) = 0;
	/** Vérité des touches du clavier et de la manette (infiltration : accroupi). */
	virtual bool ToucheAppuyee(const FName& Touche) const = 0;

	// ---- histoire
	/** Accords ({féminin|masculin}) et {nom}. */
	virtual FString Accorder(const FString& T) const = 0;
	virtual void Retenir(const FString& X) = 0;
	virtual bool Souvenir(const FString& X) const = 0;
	virtual void Reussir(const FString& Issue = FString()) = 0;
	virtual void Echouer(const FString& Raison) = 0;
	virtual bool Parler(const FString& Qui, const FString& Dialogue) = 0;
	virtual bool EnDialogue() const = 0;
	/** Vrai une fois la conversation demandée menée à son terme. */
	virtual bool DialogueFini(const FString& Dialogue) const = 0;
	virtual void Moment(const FString& Moment, const FString& Temps) = 0;
	virtual bool Nuit() const = 0;
	virtual UVCInteractionSousSysteme* Interactions() const = 0;
	/** Objet porté par le joueur (vide : poser). */
	virtual void Porter(const FString& Id) = 0;
	virtual FString Porte() const = 0;
	virtual void Finir(const FString& Titre, const FString& Texte, const FString& Fin) = 0;

	// ---- essai scripté
	/** Le personnage marche (ou court) vers P ; vrai à moins de Rayon cm. */
	virtual bool EssaiAller(const FVector& P, float Dt, float Rayon = 120.f, bool bCourir = false) = 0;
	virtual void EssaiPhoto(const FString& Nom) = 0;
	/** Vrai si l'essai doit d'abord échouer (infiltration repérée, poursuite perdue). */
	virtual bool EssaiRate() const = 0;
	/** « si » / « sauf » (souvenirs), « images » : « dures » ou « sobres ». Ajouter les méthodes à la fin : d'autres greffons héritent de la table. */
	virtual bool Condition(const TSharedPtr<FJsonObject>& C) const { return true; }
};

/** Lecture commode des clés d'une étape. */
namespace VCCle
{
	inline FString S(const TSharedPtr<FJsonObject>& O, const TCHAR* K, const FString& D = FString())
	{
		FString V;
		return O.IsValid() && O->TryGetStringField(K, V) ? V : D;
	}
	inline float N(const TSharedPtr<FJsonObject>& O, const TCHAR* K, float D)
	{
		double V = 0.0;
		return O.IsValid() && O->TryGetNumberField(K, V) ? float(V) : D;
	}
	inline bool B(const TSharedPtr<FJsonObject>& O, const TCHAR* K, bool D = false)
	{
		bool V = D;
		if (O.IsValid()) { O->TryGetBoolField(K, V); }
		return V;
	}
	inline TArray<TSharedPtr<FJsonValue>> A(const TSharedPtr<FJsonObject>& O, const TCHAR* K)
	{
		const TArray<TSharedPtr<FJsonValue>>* V = nullptr;
		return O.IsValid() && O->TryGetArrayField(K, V) ? *V : TArray<TSharedPtr<FJsonValue>>();
	}
	inline TSharedPtr<FJsonObject> Obj(const TSharedPtr<FJsonObject>& O, const TCHAR* K)
	{
		const TSharedPtr<FJsonObject>* V = nullptr;
		return O.IsValid() && O->TryGetObjectField(K, V) ? *V : nullptr;
	}
}
