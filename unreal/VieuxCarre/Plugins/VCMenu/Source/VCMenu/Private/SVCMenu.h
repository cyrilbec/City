#pragma once

#include "CoreMinimal.h"
#include "Widgets/SLeafWidget.h"

class UVCMenuSousSysteme;

class SVCMenu : public SLeafWidget
{
public:
	SLATE_BEGIN_ARGS(SVCMenu) {}
	SLATE_END_ARGS()
	void Construct(const FArguments& A, UVCMenuSousSysteme* InS);
	virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& G, const FSlateRect& R, FSlateWindowElementList& Liste, int32 Couche, const FWidgetStyle& Style, bool bActif) const override;
	virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(1920, 1080); }
	virtual bool SupportsKeyboardFocus() const override { return true; }
	virtual FReply OnKeyDown(const FGeometry& G, const FKeyEvent& E) override;
	virtual FReply OnMouseMove(const FGeometry& G, const FPointerEvent& E) override;
	virtual FReply OnMouseButtonDown(const FGeometry& G, const FPointerEvent& E) override;
	virtual FReply OnMouseWheel(const FGeometry& G, const FPointerEvent& E) override { return FReply::Handled(); }
	virtual FCursorReply OnCursorQuery(const FGeometry& G, const FPointerEvent& E) const override { return FCursorReply::Cursor(EMouseCursor::Default); }

private:
	int32 Sous(const FGeometry& G, const FPointerEvent& E, float& X) const;
	void DessinerCommandes(class FVCToile& C) const;
	TWeakObjectPtr<UVCMenuSousSysteme> S;
	mutable float Glisse[8] = {};
	mutable double Dernier = 0.0;
	double Debut = 0.0;
};
