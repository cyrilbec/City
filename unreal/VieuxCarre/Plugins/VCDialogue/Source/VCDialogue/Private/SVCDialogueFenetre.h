// Interface du dialogue, en Slate (aucun asset) : invite « E  Parler », sous-titres (nom et rôle, réplique, émotion et geste),
// « … » pendant le calcul, ligne de saisie de Camille. Tout est lu à chaque image dans le sous-système.
#pragma once

#include "CoreMinimal.h"
#include "Widgets/SCompoundWidget.h"

class UVCDialogueSousSysteme;
class SEditableTextBox;

class SVCDialogueFenetre : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SVCDialogueFenetre) {}
		SLATE_ARGUMENT(TWeakObjectPtr<UVCDialogueSousSysteme>, SousSysteme)
	SLATE_END_ARGS()

	void Construct(const FArguments& InArgs);

	/** Donne le focus clavier au champ de saisie (vidé). */
	void FocaliserSaisie();
	TSharedPtr<SWidget> GetSaisie() const;
	void Vider();

	virtual bool SupportsKeyboardFocus() const override { return true; }
	virtual FReply OnKeyDown(const FGeometry& Geo, const FKeyEvent& Evt) override;

private:
	FReply SurToucheSaisie(const FGeometry& Geo, const FKeyEvent& Evt);
	EVisibility VisPanneau() const;
	EVisibility VisInvite() const;
	EVisibility VisSaisie() const;
	EVisibility VisGeste() const;
	EVisibility VisReplique() const;
	EVisibility VisStatut() const;

	TWeakObjectPtr<UVCDialogueSousSysteme> S;
	TSharedPtr<SEditableTextBox> Saisie;
};
