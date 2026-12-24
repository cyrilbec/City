// Habillage commun au chargement et au menu : images de Data/menu (tools/habillage_menu.py), police Palatino de Windows (lue sur la machine, jamais copiée), outils de dessin.
// Tout est exprimé dans un écran virtuel de 1080 de haut : FVCToile convertit.
#pragma once

#include "CoreMinimal.h"
#include "Brushes/SlateDynamicImageBrush.h"
#include "Fonts/SlateFontInfo.h"
#include "Layout/Geometry.h"
#include "Rendering/DrawElements.h"

namespace VCCouleur
{
	const FLinearColor Creme(0.89f, 0.79f, 0.60f);
	const FLinearColor Laiton(0.86f, 0.56f, 0.20f);
	const FLinearColor Volet(0.014f, 0.040f, 0.028f);
	const FLinearColor Nuit(0.003f, 0.006f, 0.008f);
}

class VCCHARGEMENT_API FVCHabillage
{
public:
	static FVCHabillage& Obtenir();
	/** Lit les images (fil du jeu, Slate prêt). Sans effet la deuxième fois. */
	void Charger();
	void Liberer();
	const FSlateBrush* Image(const TCHAR* Nom) const;
	FSlateFontInfo Police(float Taille, bool bItalique = false) const;

private:
	TMap<FString, TSharedPtr<FSlateDynamicImageBrush>> Images;
	TSharedPtr<const FCompositeFont> Romain, Italique;
	bool bCharge = false;
};

/** Dessin dans un écran virtuel de 1080 unités de haut. */
class VCCHARGEMENT_API FVCToile
{
public:
	FVCToile(const FGeometry& InG, FSlateWindowElementList& InListe, int32 InCouche, float InAlpha = 1.f);
	float Largeur() const { return L; }
	float Echelle() const { return S; }
	void Suivante() { ++Couche; }
	int32 GetCouche() const { return Couche; }
	void Image(const TCHAR* Nom, float X, float Y, float W, float H, FLinearColor C = FLinearColor::White);
	void Aplat(float X, float Y, float W, float H, FLinearColor C);
	/** Dégradé vertical entre deux couleurs. */
	void Degrade(float X, float Y, float W, float H, FLinearColor Haut, FLinearColor Bas);
	/** Alignement : 0 gauche, 0.5 centre, 1 droite. Rend la largeur du texte. */
	float Texte(const FString& T, float X, float Y, float Taille, FLinearColor C, float Alignement = 0.f, bool bItalique = false);
	float Mesurer(const FString& T, float Taille, bool bItalique = false) const;
	/** Texte italique coupé en lignes de Large au plus. */
	void Paragraphe(const FString& T, float X, float Y, float Large, float Taille, FLinearColor C);
	/** Limite le dessin à une zone, jusqu'à FinDecoupe. */
	void Decouper(float X, float Y, float W, float H);
	void FinDecoupe();
	/** Image qui couvre tout l'écran, agrandie de Zoom. */
	void Fond(const TCHAR* Nom, float Zoom, FLinearColor C = FLinearColor::White);
	/** Ferronnerie de galerie sur toute la largeur. */
	void Frise(float Y, float H);

private:
	FPaintGeometry Boite(float X, float Y, float W, float H) const;
	const FGeometry& G;
	FSlateWindowElementList& Liste;
	int32 Couche;
	float Alpha, S, L;
};
