// Ce que l'histoire écrit à l'écran : sous-titres, choix, invite, « ce qu'il a à faire », lettre, viseur, bandes des séquences, blanc de la chute.
#pragma once

#include "Widgets/SLeafWidget.h"

class UVCHistoireJeu;

class SVCHEcran : public SLeafWidget
{
public:
	SLATE_BEGIN_ARGS(SVCHEcran) {}
		SLATE_ARGUMENT(TWeakObjectPtr<UVCHistoireJeu>, Jeu)
	SLATE_END_ARGS()
	void Construct(const FArguments& A) { Jeu = A._Jeu; SetVisibility(EVisibility::HitTestInvisible); SetCanTick(false); ForceVolatile(true); }
	virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(100, 100); }
	virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& G, const FSlateRect& Coupe, FSlateWindowElementList& Liste, int32 Couche, const FWidgetStyle& Style, bool bParent) const override;

private:
	TWeakObjectPtr<UVCHistoireJeu> Jeu;
};
