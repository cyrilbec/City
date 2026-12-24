// Rencontres (docs/UNREAL.md, « Rencontres ») : quelques scènes jouées avec un personnage ou un animal, dans les trois quartiers. Lieux et réglages :
// Data/rencontres.json ; sons : Data/rencontres/*.wav (tools/rencontres_sons.py). Rien dans les niveaux : tout est créé en jeu à l'approche.
// F (manette : bouton gauche de la croix des faces) commence, F de nouveau ou une touche de marche arrête. vc.rencontres 0 coupe tout.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCRencontres.generated.h"

struct FVCRencontre;

UCLASS(NotPlaceable, Transient)
class VCINTERACTIONS_API AVCRencontrePorteur : public AActor
{
	GENERATED_BODY()
public:
	AVCRencontrePorteur();
};

UCLASS()
class VCINTERACTIONS_API UVCRencontres : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override;
	virtual void Deinitialize() override;

	/** Touche F : vrai si une rencontre l'a prise. */
	bool Touche();
	/** Histoires : rencontres retirées du monde (leurs personnages jouent ailleurs), et identifiant de celle qui se joue ou se propose. */
	void Masquer(const TSet<FString>& Ids) { Masquees = Ids; }
	FString IdEnCours() const;
	FString IdProposee() const;

	/** Vrai si une rencontre est proposée ou en cours (l'invite des bancs se tait). */
	bool Retient() const { return Proposee != INDEX_NONE || Jouee != INDEX_NONE; }

	/** État en JSON (essais). */
	UFUNCTION(BlueprintCallable, Category = "Rencontres", meta = (WorldContext = "Contexte"))
	static FString Etat(const UObject* Contexte);

	// ---- pour les scènes (VCRencontresBase.h)
	FString Invite, Qui, Replique, Mot;
	float RepliqueT = 0.f, RepliqueDuree = 0.f;
	double Horloge = 0.0;
	UPROPERTY(Transient) TObjectPtr<AVCRencontrePorteur> Porteur;
	UPROPERTY(Transient) TArray<TObjectPtr<UObject>> Gardes;          // ressources chargées, tenues tant que le monde vit

private:
	void Charger();
	void TickEssai(float Dt);
	TArray<TSharedPtr<FVCRencontre>> Scenes;
	int32 Proposee = INDEX_NONE, Jouee = INDEX_NONE;
	TSet<FString> Masquees;
	bool bCharge = false, bCamera = false;
	TSharedPtr<class SWidget> Ecran;

	// essai automatique (-VCRencontreEssai=<dossier> [-VCRencontres=id,id])
	FString Dossier, Mesures;
	TArray<FString> Choix;
	int32 IEssai = -1, IPrise = 0, EtapeEssai = 0;
	float TEssai = 0.f;
	double SommeDt = 0.0, SommeGpu = 0.0, SommeJeu = 0.0;
	int32 NbDt = 0;
};
