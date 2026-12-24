// Premières réflexions des façades : quatre retards placés à gauche ou à droite, en sous-mix (docs/SONS.md).
#pragma once

#include "CoreMinimal.h"
#include "Sound/SoundEffectSubmix.h"
#include "VCSonsEcho.generated.h"

USTRUCT()
struct FVCSonsEchoSettings
{
	GENERATED_BODY()
	UPROPERTY() float RetardMs[4] = { 20.f, 20.f, 20.f, 20.f };
	UPROPERTY() float Gauche[4] = { 0.f, 0.f, 0.f, 0.f };
	UPROPERTY() float Droite[4] = { 0.f, 0.f, 0.f, 0.f };
	/** L'enduit et les volets mangent les aigus. */
	UPROPERTY() float CoupureHz = 5000.f;
};

class FVCSonsEcho : public FSoundEffectSubmix
{
public:
	virtual void Init(const FSoundEffectSubmixInitData& Donnees) override;
	virtual void OnPresetChanged() override;
	virtual void OnProcessAudio(const FSoundEffectSubmixInputData& Entree, FSoundEffectSubmixOutputData& Sortie) override;

private:
	TArray<float> Ligne;
	int32 Tete = 0;
	float Cadence = 48000.f, Filtre = 0.5f;
	float Retard[4] = {}, RetardCible[4] = {}, G[4] = {}, GCible[4] = {}, D[4] = {}, DCible[4] = {};
	float Etat[2] = {};
};

UCLASS()
class UVCSonsEchoPreset : public USoundEffectSubmixPreset
{
	GENERATED_BODY()
public:
	EFFECT_PRESET_METHODS(VCSonsEcho)
	UPROPERTY() FVCSonsEchoSettings Settings;
};
