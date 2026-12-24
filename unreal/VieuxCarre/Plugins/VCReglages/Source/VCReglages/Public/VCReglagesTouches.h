// Acteur invisible posé par le sous-système : touches O (menu ; Échap aussi hors éditeur) et F1/F2/F3 (préréglages).
// Les liaisons ne consomment pas la touche : le graphe de BP_Promeneur (F1 à F3) la voit encore.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "VCReglagesTouches.generated.h"

UCLASS(NotPlaceable, Transient)
class VCREGLAGES_API AVCReglagesTouches : public AActor
{
	GENERATED_BODY()

public:
	AVCReglagesTouches();
	void Brancher(APlayerController* PC);

private:
	class UVCReglagesSousSysteme* Sys() const;
	void SurMenu();
	void SurEchap();
	void SurF1();
	void SurF2();
	void SurF3();
	TWeakObjectPtr<APlayerController> Controleur;
};
