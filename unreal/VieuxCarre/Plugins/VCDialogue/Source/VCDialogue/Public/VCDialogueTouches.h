// Acteur invisible posé par le sous-système dans le monde du jeu : il s'inscrit dans la pile d'entrées du contrôleur
// du joueur et lie la touche E (« parler »). Aucun Blueprint n'est modifié (BP_Promeneur est réécrit par des scripts).
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "VCDialogueTouches.generated.h"

UCLASS(NotPlaceable, Transient)
class VCDIALOGUE_API AVCDialogueTouches : public AActor
{
	GENERATED_BODY()

public:
	AVCDialogueTouches();

	/** Lie les touches au contrôleur donné (appelé par le sous-système dès qu'il existe). */
	void Brancher(APlayerController* PC);
	APlayerController* GetControleur() const { return Controleur.Get(); }

private:
	void SurParler();
	TWeakObjectPtr<APlayerController> Controleur;
};
