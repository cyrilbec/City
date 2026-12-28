// Parcours de mesure (chantier P1, voir docs/UNREAL.md, « Performances ») : actif seulement avec -VCPerf=<plan.json> sur la ligne de commande.
// Marche dans le .exe, avec « UnrealEditor.exe projet -game » et hors écran (-RenderOffScreen : la seule mesure juste quand la session Windows est
// verrouillée, car une fenêtre y est bridée à 8 images/s).
// Le plan : { "sortie": dossier, "etapes": [ { "nom", "lieu": [x, y, z, lacet], "nuit": 0|1, "preset": 0|1|2, "reglages": { id: valeur }, "commandes": [..] (à l'arrivée), "debut": [..], "fin": [..] (autour de la mesure),
//   "pose": s de repos, "duree": s de mesure, "tour": degrés/s de la caméra, "vitesse": cm/s (déplacement en ligne droite selon « cap », sans collision),
//   "marche": 1 (le personnage marche vraiment, droit devant selon le lacet de « lieu » ; « pas » dans le résultat, lu par tools/marche_monde.py),
//   "cap": degrés, "capture": 0|1, "csv": 0|1 } ] }
// Résultat : <sortie>/mesures.json (réécrit après chaque étape), <nom>.png et <nom>.csv. Le jeu se ferme à la fin. Saved/VCReglages.json n'est ni lu ni écrit.
#pragma once

#include "CoreMinimal.h"
#include "Containers/Ticker.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "VCPerfSousSysteme.generated.h"

class FJsonObject;

UCLASS()
class VCREGLAGES_API UVCPerfSousSysteme : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	/** Vrai si le jeu est lancé pour mesurer. */
	static bool EnMesure();
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override { return EnMesure(); }
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

private:
	enum class EPhase : uint8 { Demarrage, Aller, Charge, Repos, Mesure, Capture, Fin };
	bool Tick(float Dt);
	void Aller();
	void FinMesure();
	void Commandes(const TSharedPtr<FJsonObject>& E, const TCHAR* Cle) const;
	void Suite(EPhase P);
	void Ecrire() const;

	TArray<TSharedPtr<FJsonObject>> Etapes;
	TArray<TSharedPtr<FJsonObject>> Resultats;
	FString Sortie;
	FTSTicker::FDelegateHandle Ticker;
	EPhase Phase = EPhase::Demarrage;
	int32 Etape = 0;
	double Depuis = 0.0;
	double Charge = 0.0;
	double DernierTick = 0.0;
	float Lacet = 0.f;
	bool bNuit = false;
	bool bCsv = false;
	FVector Position = FVector::ZeroVector;
	TArray<float> Images, Jeu, Rendu, Rhi, Gpu;
	TArray<TArray<double>> Pas;          // marche : s, x, y, z des pieds (cm), mode de déplacement, vitesse (cm/s)
};
