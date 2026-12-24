// Interface des dialogues écrits, dans le style du menu : invite, sous-titres (qui parle, ce qu'il dit) et choix (1 à 5, flèches, souris, manette).
#pragma once

#include "CoreMinimal.h"
#include "Widgets/SLeafWidget.h"

class UVCDialogueSousSysteme;

class SVCRecitFenetre : public SLeafWidget
{
public:
	SLATE_BEGIN_ARGS(SVCRecitFenetre) {}
	SLATE_END_ARGS()
	void Construct(const FArguments&, UVCDialogueSousSysteme* InS);

	virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&, FSlateWindowElementList& Liste, int32 Couche, const FWidgetStyle&, bool) const override;
	virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(1920, 1080); }
	virtual bool SupportsKeyboardFocus() const override { return true; }
	virtual FReply OnKeyDown(const FGeometry&, const FKeyEvent& E) override;
	virtual FReply OnMouseMove(const FGeometry& G, const FPointerEvent& E) override;
	virtual FReply OnMouseButtonDown(const FGeometry& G, const FPointerEvent& E) override;

private:
	int32 Sous(const FGeometry& G, const FPointerEvent& E) const;
	TWeakObjectPtr<UVCDialogueSousSysteme> S;
	mutable FString TexteCoupe;
	mutable float TailleCoupe = 0.f;
	mutable TArray<FString> Lignes;
	mutable float Voile = 0.f, Glisse[8] = {};
	mutable double Dernier = 0.0;
};
