// Mise en scène d'une conversation (voir docs/UNREAL.md, « Mise en scène des conversations »).
// Le joueur s'approche de l'interlocuteur (vraies animations de marche du mouvement par appariement), les passants se tournent
// par petits pas, une caméra de cinéma joue le champ / contrechamp au-dessus de l'épaule, les regards, les visages et les gestes
// suivent ce que renvoie le moteur de dialogue (émotion, geste).
#pragma once

#include "CoreMinimal.h"
#include "VCSuperposition.h"
#include "UObject/StrongObjectPtr.h"

class AActor;
class ACameraActor;
class ACineCameraActor;
class APawn;
class UVCDialogueSousSysteme;
class UVCMelangeAnim;
class USkeletalMeshComponent;
class USceneComponent;
class UAnimSequence;
struct FVCDialogueTour;

class VCDIALOGUE_API FVCScene : public TSharedFromThis<FVCScene>
{
public:
	explicit FVCScene(UVCDialogueSousSysteme* Sous);
	~FVCScene();

	/** Début de conversation : Principal et son groupe (le principal est le premier). Activite : étiquette vc_activite. */
	void Ouvrir(AActor* Principal, const TArray<AActor*>& Groupe, const FString& Activite);
	/** Fin de conversation : salut, retour de la caméra derrière le joueur, reprise des passants (après un court délai). */
	void Fermer(bool bAvecSalut = true);
	/** Le joueur envoie sa réplique. */
	void SurRepliqueJoueur(const FString& Texte);
	/** La réponse arrive : émotion, geste, texte. */
	void SurTour(const FVCDialogueTour& Tour);
	/** Premier texte partiel de la réponse : l'interlocuteur cesse de réfléchir et se met à parler (facultatif). */
	void SurTextePartiel(const FString& Texte);
	void Tick(float Dt);
	/** Dialogue à plusieurs : cette personne du groupe devient l'interlocuteur (caméra, regard du joueur, gestes). */
	void DonnerParole(AActor* A);
	AActor* Principal() const { return Personnes.Num() ? Personnes[0].Acteur.Get() : nullptr; }

	bool EstActive() const { return Phase != EPhase::Aucune; }
	/** Le joueur en place et regardant l'interlocuteur. */
	bool EstPrete() const { return bPrete; }
	FString Resume() const;
	/** Essais : impose un plan (0 = champ sur l'interlocuteur, 1 = contrechamp sur le joueur, 2 = plan large). */
	void ForcerPlan(int32 Plan);
	void RejouerGeste(const FString& Id);
	/** Essais : rotation constante d'un rôle de l'interlocuteur (axes du squelette). */
	void EssaiOs(int32 Role, float Lacet, float Tangage, float Roulis);
	void ForcerExpression(const FString& Emotion, const FString& Geste);

private:
	enum class EPhase : uint8 { Aucune, Entree, Conversation, Sortie };
	enum class EClip : uint8 { Origine, Ecoute, Parle, Pas, Reflechit };

	struct FPersonne
	{
		TWeakObjectPtr<AActor> Acteur;
		TWeakObjectPtr<USkeletalMeshComponent> Mesh;
		TWeakObjectPtr<USceneComponent> Corps;
		TSharedPtr<FVCSuperposition> Sup;
		TWeakObjectPtr<UVCMelangeAnim> Melange;
		bool bPrincipal = false, bAssis = false, bFige = false, bPeutTourner = false, bFemme = false;
		bool bTourne = false;
		EClip Clip = EClip::Origine;
		TWeakObjectPtr<UAnimSequence> ClipOrigine;
		TEnumAsByte<EAnimationMode::Type> ModeOrigine = EAnimationMode::AnimationSingleNode;
		float PositionOrigine = 0.f;
		bool bBoucleOrigine = true;
		float CadenceOrigine = 1.f;
		float Facteur = 1.f;
		float RegardAutre = 0.f;   // membres du groupe : temps jusqu'au prochain changement de cible
		bool bRegardInterlocuteur = false;
		float LacetOrigine = 0.f;
		float DecalageLacet = 0.f; // « se retourne »
		float TempsDecalage = -1.f;
		TWeakObjectPtr<UAnimInstance> AnimOrigine;
	};

	struct FPlan
	{
		FVector Position = FVector::ZeroVector;
		FRotator Rotation = FRotator::ZeroRotator;
		float Focale = 38.f;
		float Ouverture = 2.8f;
		float Distance = 250.f;
	};

	void TrouverJoueur();
	bool PreparerPersonne(FPersonne& P, AActor* A, bool bPrincipal, const FString& Activite);
	void RendrePersonne(FPersonne& P);
	void CalculerPlacement();
	bool PointLibre(const FVector& Centre, const TArray<const AActor*>& Ignores) const;
	void TickJoueur(float Dt);
	void TickPersonne(FPersonne& P, float Dt);
	void TickCamera(float Dt);
	void DefinirClip(FPersonne& P, EClip C, const FString& Emotion = FString());
	UAnimSequence* ChargerClip(bool bFemme, const TCHAR* Nom);
	FVector TeteJoueur() const;
	FVector TetePersonne(const FPersonne& P) const;
	FPlan CalculerPlan(int32 Plan) const;
	FVector EviterObstacles(const FVector& Pivot, const FVector& Voulue) const;
	void ExpressionJoueur(const FString& Emotion, const FString& Geste);
	float DureeParole(const FString& Texte) const;
	float CapVers(const FVector& De, const FVector& Vers) const;
	void DetruireCamera();
	FVector PositionDe(const AActor* A) const;

	UVCDialogueSousSysteme* Sous = nullptr;
	EPhase Phase = EPhase::Aucune;
	float Temps = 0.f;
	float TempsPhase = 0.f;
	bool bPrete = false;

	// Le joueur
	TWeakObjectPtr<APawn> Pion;
	TWeakObjectPtr<USkeletalMeshComponent> MeshJoueur, CorpsMetaHuman, VisageMetaHuman;
	TSharedPtr<FVCSuperposition> SupJoueur;
	FVector Arrivee = FVector::ZeroVector;
	float CapArrivee = 0.f;
	bool bArriveeCalculee = false;
	bool bMarche = false;
	float TempsMarche = 0.f;
	bool bLentAvant = false;
	bool bAttacheLentTrouve = false;

	// interlocuteurs
	TArray<FPersonne> Personnes;
	FString Activite;
	bool bAssis = false;

	// états de la conversation
	bool bJoueurParle = false;
	float FinParoleJoueur = 0.f;
	bool bAttenteReponse = false;
	bool bReponseAffichee = false;
	float FinParoleInterlocuteur = 0.f, DebutParoleInterlocuteur = 0.f;
	bool bReactionFaite = false;
	float TempsAttente = 0.f;
	FString EmotionActuelle;
	bool bAdieu = false;
	float TempsSortie = 0.f;
	bool bSalutFait = false;

	// caméra
	TWeakObjectPtr<ACineCameraActor> Camera;
	int32 PlanVoulu = 0;
	float PlanMelange = 0.f;       // 0 : champ (épaule du joueur), 1 : contrechamp (épaule de l'interlocuteur)
	float PlanMelangeCible = 0.f;
	float TempsEntree = 0.f;
	FVector PosCamera = FVector::ZeroVector;
	FRotator RotCamera = FRotator::ZeroRotator;
	float FocaleCamera = 12.5f, OuvertureCamera = 16.f, DistanceNettete = 300.f;
	bool bCameraInit = false;
	bool bCouperCamera = false;
	float DerivePhase = 0.f;
	float DureePlan = 0.f;
	bool bPlanForce = false;
	int32 PlanLarge = 0;   // 2 ou 3 : plan large imposé (essais)
	int32 AltChoix = 0;    // 0 : plan direct ; 1, 2, 3 : variante choisie contre un obstacle (collant)
	int32 SensOrbite = 0;
	TMap<FString, TStrongObjectPtr<UAnimSequence>> CacheClips;
	TMap<FString, TMap<FName, float>> Expressions;   // happy, sad, anger, fear, surprise
	bool bExpressionsChargees = false;
	float TempsExpression = 0.f;
	FRandomStream Hasard;
	TArray<TWeakObjectPtr<AActor>> TousLesActeurs;
};
