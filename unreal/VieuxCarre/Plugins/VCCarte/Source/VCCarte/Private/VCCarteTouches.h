// Acteur invisible posé par le sous-système : touche M (manette : « Vue »). La touche n'est pas consommée.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "VCCarteTouches.generated.h"

UCLASS(NotPlaceable, Transient)
class AVCCarteTouches : public AActor
{
	GENERATED_BODY()

public:
	AVCCarteTouches();
	void Brancher(APlayerController* PC);

private:
	void SurCarte();
	TWeakObjectPtr<APlayerController> Controleur;
};
