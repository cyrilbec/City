// Fenêtre des réglages (Slate, posée sur la vue du jeu), dessinée avec l'habillage du menu principal (VCChargement/VCHabillage).
// Clavier : haut/bas choisit, gauche/droite change, F1 à F3 préréglages, O, Échap ou Tab ferme. Souris : flèches de chaque ligne, molette pour faire défiler.
#pragma once

#include "CoreMinimal.h"
#include "Widgets/SLeafWidget.h"

class UVCReglagesSousSysteme;

class SVCReglagesMenu : public SLeafWidget
{
public:
	SLATE_BEGIN_ARGS(SVCReglagesMenu) {}
		SLATE_ARGUMENT(UVCReglagesSousSysteme*, SousSysteme)
	SLATE_END_ARGS()

	void Construct(const FArguments& InArgs);
	virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& G, const FSlateRect& R, FSlateWindowElementList& Liste, int32 Couche, const FWidgetStyle& Style, bool bActif) const override;
	virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(1920, 1080); }
	virtual bool SupportsKeyboardFocus() const override { return true; }
	virtual FReply OnKeyDown(const FGeometry& MyGeometry, const FKeyEvent& InKeyEvent) override;
	virtual FReply OnMouseMove(const FGeometry& G, const FPointerEvent& E) override;
	virtual FReply OnMouseButtonDown(const FGeometry& G, const FPointerEvent& E) override;
	virtual FReply OnMouseWheel(const FGeometry& G, const FPointerEvent& E) override;

private:
	void Deplacer(int32 Delta);
	/** Position dans l'écran virtuel de 1080 de haut, et ligne sous la souris (INDEX_NONE sinon). */
	int32 Sous(const FGeometry& G, const FPointerEvent& E, FVector2D& P) const;
	void Montrer(int32 i);
	float Defilement(float D) const;

	TWeakObjectPtr<UVCReglagesSousSysteme> S;
	TArray<float> Hauts;             // haut de chaque ligne dans la liste
	float Total = 0.f;
	float Cible = 0.f;               // défilement voulu
	mutable float Vu = 0.f;          // défilement affiché (glisse vers Cible)
	mutable TArray<float> Lueur;     // 0 à 1 : ligne choisie
	mutable double Dernier = 0.0;
	double Debut = 0.0;
	int32 Sel = 0;
};
