// Vie du niveau L_Bayou (docs/BAYOU.md) : la pose commune (VCQuartier) met en place les plantes et les lampes
// d'après Data/secteurs/bayou.json ; ici, les bêtes, les insectes, l'herbe, l'heure et la barque.
// Repère du plan : mètres, x vers l'est, y vers le nord, eau à z = 0. Unreal : cm, y retourné, lacet opposé.
#pragma once

#include "CoreMinimal.h"
#include "VCBayouRepere.h"
#include "VCQuartier.h"
#include "VCBayou.generated.h"

class UCapsuleComponent;
class ULocalFogVolumeComponent;

/** Acteur vide : la barque, et ce que posent les autres modules du bayou. */
UCLASS(NotPlaceable, Transient)
class VCBAYOU_API AVCBayouPorteur : public AVCQuartierPorteur
{
	GENERATED_BODY()
};

struct FVCBete
{
	int32 Esp = 0, Ind = 0, Groupe = 0;
	uint8 Conduite = 0;
	uint8 Etat = 0;              // 0 tranquille, 1 fuit, 2 absent
	FVector P0, P;               // plan, mètres
	float Cap0 = 0.f, Cap = 0.f, Taille = 1.f, Phase = 0.f, T = 0.f, Vz = 0.f, Tangage = 0.f, Roulis = 0.f;
};

UCLASS()
class VCBAYOU_API UVCBayouSousSysteme : public UVCQuartierSousSysteme
{
	GENERATED_BODY()

public:
	UVCBayouSousSysteme();
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override;

	/** Hauteur du sol (m) au point du plan. */
	float Sol(double X, double Y) const;
	/** Un tronc ou une construction tient-il ce point ? */
	bool Tronc(double X, double Y) const;
	// ---- la barque
	bool ABord() const { return bABord; }
	void MonterBarque();
	/** Fait quitter la barque sans chercher de berge : on est emmené ailleurs (scène d'histoire). */
	void Lacher();
	/** Remous dans l'eau autour de P (cm Unreal), tant qu'on l'appelle : plongeon, bête qui se débat. */
	void Remuer(const FVector& P, float Force) { RemueP = P; RemueF = Force; RemueReste = 0.15f; }
	/** Position (cm Unreal) et lacet (degrés Unreal) de la barque. */
	bool BarqueOu(FVector& P, float& Lacet) const;
	/** Amène la barque en P, cm Unreal (avec ceux qui sont dedans). */
	void PlacerBarque(const FVector& P, float Lacet);
	/** Commandes imposées pour l'image en cours (essai scripté). */
	void Piloter(float Gaz, float Barre) { PiloteGaz = Gaz; PiloteBarre = Barre; PiloteReste = 0.25f; }
	/** 1 : fanal normal ; 0 : éteint. */
	void Fanal_Regler(float K) { FanalK = K; }
	/** Tout est posé : les autres modules du bayou peuvent se mettre en place. */
	bool Pret() const { return NX > 0 && Posee(); }
	/** L'acteur qui porte le décor posé, à ignorer dans les sondages. */
	const AActor* Acteur() const { return Porteur; }
	using UVCQuartierSousSysteme::Libre;
	/** Texte au bas de l'écran (F, commandes de la barque). */
	virtual FString Invite() const override;
	/** Faux quand une caméra de scène (cinématique, dialogue) a la vue : rien de l'écran de jeu ne s'affiche. */
	virtual bool EcranVisible() const override;
	virtual float HauteurInvite() const override { return 1028.f; }          // sous les sous-titres

protected:
	virtual const TCHAR* Cle() const override { return TEXT("bayou"); }
	virtual const TCHAR* Carte() const override { return TEXT("L_Bayou"); }
	virtual const TCHAR* Option() const override { return TEXT("VCBayou"); }
	virtual void Preparer(const FJsonObject& O) override;
	virtual void PoserPropre(const FJsonObject& O) override;
	virtual void Fini() override;
	virtual void ACharger(const FJsonObject& O, TFunctionRef<void(const FString&)> Ajoute) override;
	virtual bool PeutSeRetirer(const FVector& Joueur) const override { return false; }          // la faune, le rite et les scènes tiennent au bayou
	virtual bool Force() const override;
	virtual void LampePosee(UPointLightComponent* L, const FJsonObject& Q) override;
	virtual bool PoserVue(const FVCVue& X) override;
	virtual void SuivreVue(const FVCVue& X, float Dt) override;
	virtual FString Notes() const override;

private:
	bool LireGrille();
	void LireObstacles(const FJsonObject& O);
	using UVCQuartierSousSysteme::Monde;
	FVector Monde(const FVector& P) const { return Monde(P.X, P.Y, P.Z); }
	static FVector Ici(const FVector& P) { return Ue(P.X, P.Y, P.Z); }          // dans le repère du porteur
	static FString Chemin(const FString& Nom) { return FString::Printf(TEXT("/Game/Bayou/Maillages/SM_%s.SM_%s"), *Nom, *Nom); }
	/** Copies que le bayou remue lui-même (bêtes, insectes, herbe) ; Loin et Vent en mètres. */
	UInstancedStaticMeshComponent* Lot(const FString& Nom, float Loin, float Vent, bool bOmbre, const TCHAR* Cache);
	void PoserBetes(const FJsonObject& O);
	void PoserInsectes();
	void PoserFumees(const FJsonObject& O);
	void PoserNappes(const FJsonObject& O);
	void PoserBarque();
	void DiagPerso(const FVCVue& X) const;

	void TickHeure(float Dt);
	bool SurPlace() const;              // dans l'emprise (toujours vrai sur sa carte)
	void TickBarque(float Dt);
	void TickMarche(float Dt);
	void TickBetes(float Dt);
	void TickInsectes(float Dt);
	void TickHerbe();
	void TickVieChoses(float Dt);      // fumée des cheminées, cloche de la chapelle
	void TickSons(float Dt);
	void Embarquer();
	bool Debarquer();
	bool Libre(double X, double Y, float Lacet) const;

	TArray<int16> Haut;
	TArray<uint8> Obst;
	int32 NX = 0, NY = 0;
	float Pas = 0.5f;

	UPROPERTY(Transient) TMap<FString, TObjectPtr<UInstancedStaticMeshComponent>> Ism;
	UPROPERTY(Transient) TObjectPtr<UMaterialParameterCollection> MpcBayou;
	UPROPERTY(Transient) TArray<TObjectPtr<UCapsuleComponent>> Troncs;
	UPROPERTY(Transient) TMap<FString, TObjectPtr<UAudioComponent>> Boucles;
	UPROPERTY(Transient) TObjectPtr<AVCBayouPorteur> Barque;
	UPROPERTY(Transient) TObjectPtr<UPointLightComponent> Fanal;
	UPROPERTY(Transient) TArray<TObjectPtr<UPointLightComponent>> Lampes;
	UPROPERTY(Transient) TArray<TObjectPtr<ULocalFogVolumeComponent>> Nappes;
	TArray<float> LampesW;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> Fumee;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Cloche;
	TArray<FVector> Cheminees;
	FVector PivotCloche = FVector::ZeroVector;
	float BattantAvant = 0.f, Branle = 0.f;
	UPROPERTY(Transient) TObjectPtr<class USoundAttenuation> PorteeCloche;

	struct FPied { FVector2f P; float R; };
	TMap<int32, TArray<FPied>> Touffes;       // plantes à hauteur de buste, par case de 2 m
	float Fourre(const FVector& P, const FVector& Avant) const;
	TArray<FVector3f> Cimes;                   // grands chênes et bosquets : x, y, rayon (m)
	float Couvert = 0.f;                       // ombre des arbres au-dessus de la caméra, 0..1, lissée
	TMultiMap<int32, FPied> Pieds;               // troncs par case de 10 m
	float ProchainPied = 0.f;

	// barque
	FVector2D BP = FVector2D::ZeroVector;
	float BLacet = 0.f, BV = 0.f, BW = 0.f, BRoulis = 0.f, BTang = 0.f, BLateral = 0.f;
	bool bABord = false, bPresBarque = false;
	FVector RemueP = FVector::ZeroVector;
	float RemueF = 0.f, RemueReste = 0.f;
	float PiloteGaz = 0.f, PiloteBarre = 0.f, PiloteReste = 0.f, FanalK = 1.f;
	float Refus = 0.f, TBord = 0.f;

	// marche
	FVector DernierBon = FVector::ZeroVector;
	float Remous = 0.f;

	TArray<FString> Especes;
	TArray<FVCBete> Betes;
	struct FInsecte { FVector P, V, Cible; float Phase, T; int32 Genre, Ind; };
	TArray<FInsecte> Insectes;
	FVector2D HerbeA = FVector2D(-1e6, -1e6);

	float ProchaineRame = 2.f, Foulee = 0.f;
	FVector DernierPas = FVector::ZeroVector;
	void TickPas(float Dt);             // pas sur l'herbe ou sur le bois, rame quand la barque glisse
	FVector Trace = FVector(0, 0, -1e5);
	FVector SommeMs = FVector::ZeroVector;          // coût du bayou pendant l'essai
	int32 NbMs = 0;
	bool bSauteVue = false, bDiag = false;
};
