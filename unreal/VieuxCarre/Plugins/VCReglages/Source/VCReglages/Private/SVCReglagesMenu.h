// Menu de réglages (Slate, posé sur la vue du jeu). Clavier : haut/bas choisit, gauche/droite change, F1 à F3 préréglages,
// O, Échap ou Tab ferme. Souris : flèches de chaque ligne, molette pour faire défiler.
#pragma once

#include "CoreMinimal.h"
#include "Widgets/SCompoundWidget.h"

class UVCReglagesSousSysteme;
class SScrollBox;

class SVCReglagesMenu : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SVCReglagesMenu) {}
		SLATE_ARGUMENT(UVCReglagesSousSysteme*, SousSysteme)
	SLATE_END_ARGS()

	void Construct(const FArguments& InArgs);
	virtual bool SupportsKeyboardFocus() const override { return true; }
	virtual FReply OnKeyDown(const FGeometry& MyGeometry, const FKeyEvent& InKeyEvent) override;

private:
	void Deplacer(int32 Delta);
	FReply Changer(int32 i, int32 Delta);

	TWeakObjectPtr<UVCReglagesSousSysteme> S;
	TSharedPtr<SScrollBox> Defilement;
	TArray<TSharedPtr<SWidget>> Lignes;
	int32 Sel = 0;
};
