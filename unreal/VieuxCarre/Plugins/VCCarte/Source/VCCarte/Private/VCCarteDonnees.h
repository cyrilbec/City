// Contenu d'une carte (Data/carte/<nom>.json et <nom>.png) et pictogrammes. Mètres du plan : x, y vers le haut de la carte.
#pragma once

#include "Brushes/SlateDynamicImageBrush.h"
#include "CoreMinimal.h"
#include "Widgets/SLeafWidget.h"

class UVCCarteSousSysteme;

struct FVCLieu
{
	FString Id, Nom, Texte, Icone;
	FVector2D P = FVector2D::ZeroVector;
	float R = 0.f, ZMin = 0.f, Decouvre = 0.f;
	bool bSecret = false, bRepere = false, bPetit = false, bBarque = false;
};

struct FVCNom
{
	FString T, Genre;
	FVector2D P = FVector2D::ZeroVector;
	float Angle = 0.f, Taille = 14.f, ZMin = 0.f, ZMax = 100.f;
};

struct FVCZone
{
	FString Nom, Secret;
	FVector2D P = FVector2D::ZeroVector, A = FVector2D::ZeroVector, B = FVector2D::ZeroVector;
	float R = 0.f;
	bool bRect = false, bLarge = false;
	bool Contient(const FVector2D& Q) const
	{
		return bRect ? Q.X >= A.X && Q.X <= B.X && Q.Y >= A.Y && Q.Y <= B.Y : FVector2D::DistSquared(P, Q) <= double(R) * R;
	}
};

struct FVCCarte
{
	FString Cle, Titre, Quartier, Ailleurs;
	FBox2D Emprise = FBox2D(FVector2D(-100, -100), FVector2D(100, 100));
	FVector2D Nord = FVector2D(0, 1);
	TArray<FVCLieu> Lieux;
	TArray<FVCNom> Noms;
	TArray<FVCZone> Zones;
	// quartiers en grille (ville)
	FVector2D GrilleO = FVector2D::ZeroVector;
	float Pas = 0.f;
	int32 NX = 0, NY = 0;
	TArray<FString> NomsGrille;
	FString Cases;
	TSharedPtr<FSlateDynamicImageBrush> Grande, Petite;
	bool bImages = false;

	FString QuartierEn(const FVector2D& P) const
	{
		if (Pas > 0.f)
		{
			const int32 i = FMath::FloorToInt((P.X - GrilleO.X) / Pas), j = FMath::FloorToInt((P.Y - GrilleO.Y) / Pas);
			if (i >= 0 && j >= 0 && i < NX && j < NY && Cases.IsValidIndex(j * NX + i))
			{
				const int32 k = Cases[j * NX + i] - TEXT('0');
				if (NomsGrille.IsValidIndex(k)) { return NomsGrille[k]; }
			}
		}
		return Ailleurs;
	}
};

/** Images de Data/carte, lues une fois. */
namespace VCImages
{
	TSharedPtr<FSlateDynamicImageBrush> Lire(const FString& Nom);
	const FSlateBrush* Picto(const FString& Nom);
	void Liberer();
}

/** Carte plein écran. */
class SVCCarte : public SLeafWidget
{
public:
	SLATE_BEGIN_ARGS(SVCCarte) {}
		SLATE_ARGUMENT(UVCCarteSousSysteme*, Systeme)
	SLATE_END_ARGS()

	void Construct(const FArguments& Args);
	virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect& R, FSlateWindowElementList& L, int32 C, const FWidgetStyle&, bool) const override;
	virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(1920, 1080); }
	virtual bool SupportsKeyboardFocus() const override { return true; }
	virtual FReply OnKeyDown(const FGeometry& G, const FKeyEvent& E) override;
	virtual FReply OnMouseMove(const FGeometry& G, const FPointerEvent& E) override;
	virtual FReply OnMouseButtonDown(const FGeometry& G, const FPointerEvent& E) override;
	virtual FReply OnMouseButtonUp(const FGeometry& G, const FPointerEvent& E) override;
	virtual FReply OnMouseWheel(const FGeometry& G, const FPointerEvent& E) override;
	virtual FCursorReply OnCursorQuery(const FGeometry&, const FPointerEvent&) const override { return FCursorReply::Cursor(bTire ? EMouseCursor::GrabHandClosed : EMouseCursor::Crosshairs); }

private:
	struct FVue { float X = 40.f, Y = 92.f, W = 1500.f, H = 924.f; };
	FVue Vue() const;
	float Ajuste(const FVCCarte& C) const;
	FVector2D Ecran(const FVCCarte& C, const FVector2D& P) const;
	FVector2D Plan(const FVCCarte& C, const FVector2D& E) const;
	FVector2D Souris(const FGeometry& G, const FPointerEvent& E) const;
	void Montrer(int32 n);
	void Recentrer();
	void Zoomer(float Facteur, const FVector2D& Autour);
	void Borner();
	int32 LieuSous(const FVCCarte& C, const FVector2D& E) const;

	TWeakObjectPtr<UVCCarteSousSysteme> S;
	int32 N = 0;                          // carte regardée
	FVector2D Centre = FVector2D::ZeroVector;
	float Zoom = 1.f;
	FVector2D Curseur = FVector2D(-1000, -1000), Appui = FVector2D::ZeroVector, Dernier = FVector2D::ZeroVector;
	bool bTire = false, bGlisse = false;
	mutable float Largeur = 1920.f;
};

/** Boussole et nom du lieu, en jeu. */
class SVCBoussole : public SLeafWidget
{
public:
	SLATE_BEGIN_ARGS(SVCBoussole) {}
		SLATE_ARGUMENT(UVCCarteSousSysteme*, Systeme)
	SLATE_END_ARGS()

	void Construct(const FArguments& Args);
	virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect& R, FSlateWindowElementList& L, int32 C, const FWidgetStyle&, bool) const override;
	virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(1920, 1080); }

private:
	TWeakObjectPtr<UVCCarteSousSysteme> S;
};
