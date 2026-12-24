// Avancement du démarrage : étapes réelles (signalées par le moteur), pesées par la durée qu'elles ont prise au dernier lancement (Saved/VCChargement.txt).
// La barre ne recule jamais et n'atteint 100 % que lorsque tout est prêt. Lisible depuis n'importe quel fil.
#pragma once

#include "CoreMinimal.h"
#include "Widgets/SLeafWidget.h"

class VCCHARGEMENT_API FVCProgression
{
public:
	enum EEtape : int32 { Moteur, Quartier, Rues, Facades, Fini };
	static void Entrer(int32 Etape);
	/** De 0 à 1 ; ne recule jamais. */
	static float Fraction();
	static FString Libelle();
	/** Autre trajet (changement de lieu en jeu) : repart de zéro avec une seule étape de cette durée. */
	static void Trajet(const FString& Libelle, float Duree);
};

/** Écran de chargement : le même pendant le chargement (fil de Slate) et sur les premières images du jeu. */
class VCCHARGEMENT_API SVCChargement : public SLeafWidget
{
public:
	SLATE_BEGIN_ARGS(SVCChargement) {}
	SLATE_END_ARGS()
	void Construct(const FArguments& A);
	virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& G, const FSlateRect& R, FSlateWindowElementList& Liste, int32 Couche, const FWidgetStyle& Style, bool bActif) const override;
	virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(1920, 1080); }
	/** 1 : opaque ; 0 : invisible. */
	float Opacite = 1.f;

private:
	mutable float Affichee = 0.f;
	mutable double Dernier = 0.0;
	double Debut = 0.0;
};
