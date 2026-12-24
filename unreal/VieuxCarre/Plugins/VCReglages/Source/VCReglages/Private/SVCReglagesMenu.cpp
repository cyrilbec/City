#include "SVCReglagesMenu.h"

#include "HAL/PlatformTime.h"
#include "InputCoreTypes.h"
#include "VCHabillage.h"
#include "VCReglagesSousSysteme.h"

namespace
{
	// même marge, mêmes couleurs et même ferronnerie que SVCMenu
	const float GAUCHE = 150.f, LISTE_Y = 326.f, LISTE_H = 590.f, LIGNE = 35.f, SECTION = 58.f;
	const float FLECHE_G = GAUCHE + 420.f, FLECHE_D = GAUCHE + 700.f, FIN = GAUCHE + 740.f;
	const FLinearColor Dore(1.f, 0.80f, 0.42f);
}

void SVCReglagesMenu::Construct(const FArguments& InArgs)
{
	S = InArgs._SousSysteme;
	SetCanTick(false);
	ForceVolatile(true);
	Debut = FPlatformTime::Seconds();
	if (const UVCReglagesSousSysteme* X = S.Get())
	{
		for (const FVCReglage& R : X->GetReglages())
		{
			Hauts.Add(Total);
			Total += R.Type == EVCTypeReglage::Titre ? SECTION : LIGNE;
		}
		Lueur.Init(0.f, Hauts.Num());
	}
}

float SVCReglagesMenu::Defilement(float D) const
{
	return FMath::Clamp(D, 0.f, FMath::Max(0.f, Total - LISTE_H));
}

int32 SVCReglagesMenu::OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&, FSlateWindowElementList& Liste, int32 Couche, const FWidgetStyle&, bool) const
{
	const UVCReglagesSousSysteme* X = S.Get();
	if (!X)
	{
		return Couche;
	}
	const double T = FPlatformTime::Seconds();
	const float Dt = float(FMath::Min(T - Dernier, 0.1)), t = float(T - Debut);
	Dernier = T;
	Vu = FMath::FInterpTo(Vu, Cible, Dt, 14.f);

	FVCToile C(G, Liste, Couche);
	const float W = C.Largeur();
	C.Image(TEXT("voile"), 0, 0, FMath::Min(W * 0.78f, 1750.f), 1080);
	C.Image(TEXT("voile"), 0, 0, FMath::Min(W * 0.62f, 1350.f), 1080, FLinearColor(1, 1, 1, 0.6f));
	FLinearColor A = VCCouleur::Nuit, B = VCCouleur::Nuit;
	A.A = 0.f;
	B.A = 0.8f;
	C.Suivante();
	C.Degrade(0, 860, W, 220, A, B);
	C.Degrade(0, 0, W, 240, B, A);
	C.Suivante();
	C.Frise(0, 132);
	C.Suivante();
	C.Texte(TEXT("Réglages"), GAUCHE, 166, 40, Dore);
	C.Texte(X->TextePerf(), GAUCHE + 2, 244, 12.5f, VCCouleur::Creme.CopyWithNewOpacity(0.75f), 0.f, true);
	C.Image(TEXT("filet"), GAUCHE, 272, 620, 38.6f);
	C.Suivante();
	C.Suivante();

	const float Flamme = 0.72f + 0.12f * FMath::Sin(t * 7.3f) * FMath::Sin(t * 3.1f) + 0.08f * FMath::Sin(t * 13.7f);
	const TArray<FVCReglage>& R = X->GetReglages();
	C.Decouper(0, LISTE_Y, FIN + 60.f, LISTE_H);
	for (int32 i = 0; i < R.Num(); ++i)
	{
		const float Y = LISTE_Y + Hauts[i] - Vu;
		if (Y < LISTE_Y - SECTION || Y > LISTE_Y + LISTE_H)
		{
			Lueur[i] = 0.f;
			continue;
		}
		// les lignes s'estompent aux deux bords de la liste au lieu d'être coupées net
		const float Haut = R[i].Type == EVCTypeReglage::Titre ? SECTION : LIGNE;
		const float Bord = FMath::Square(FMath::Clamp(FMath::Min(1.f + (Y - LISTE_Y) / Haut, 1.f - (Y + Haut - LISTE_Y - LISTE_H) / Haut), 0.f, 1.f));
		if (R[i].Type == EVCTypeReglage::Titre)
		{
			const float L = C.Texte(R[i].Nom, GAUCHE, Y + 17, 19, Dore.CopyWithNewOpacity(Bord), 0.f, true);
			C.Aplat(GAUCHE + L + 18, Y + 36, FMath::Max(0.f, FIN - GAUCHE - L - 18), 1, VCCouleur::Laiton.CopyWithNewOpacity(0.4f * Bord));
			continue;
		}
		Lueur[i] = FMath::FInterpTo(Lueur[i], i == Sel ? 1.f : 0.f, Dt, 14.f);
		const float g = Lueur[i];
		if (g > 0.01f)
		{
			C.Image(TEXT("halo"), GAUCHE - 77, Y - 41, 110, 110, FLinearColor(1, 1, 1, Flamme * g * 0.75f));
			C.Image(TEXT("fleur"), GAUCHE - 34, Y + 2, 24, 24, FLinearColor(1, 1, 1, g));
		}
		FLinearColor Coul = FMath::Lerp(VCCouleur::Creme.CopyWithNewOpacity(0.85f), Dore, g);
		Coul.A *= Bord;
		C.Texte(R[i].Nom, GAUCHE + 10 * g, Y, 16, Coul);
		C.Texte(X->LibelleCourant(i), (FLECHE_G + FLECHE_D) * 0.5f, Y, 16, Coul, 0.5f, true);
		C.Texte(TEXT("‹"), FLECHE_G, Y - 1, 18, Coul.CopyWithNewOpacity((0.4f + 0.6f * g) * Bord), 0.5f);
		C.Texte(TEXT("›"), FLECHE_D, Y - 1, 18, Coul.CopyWithNewOpacity((0.4f + 0.6f * g) * Bord), 0.5f);
	}
	C.FinDecoupe();
	if (Total > LISTE_H)
	{
		const float H = LISTE_H * LISTE_H / Total;
		C.Aplat(FIN + 24, LISTE_Y, 2, LISTE_H, VCCouleur::Creme.CopyWithNewOpacity(0.14f));
		C.Aplat(FIN + 23, LISTE_Y + (LISTE_H - H) * Vu / (Total - LISTE_H), 4, H, VCCouleur::Laiton.CopyWithNewOpacity(0.9f));
	}
	if (R.IsValidIndex(Sel))
	{
		C.Paragraphe(R[Sel].Aide, GAUCHE, 938, FIN - GAUCHE, 13.5f, VCCouleur::Creme.CopyWithNewOpacity(0.85f));
	}
	C.Texte(TEXT("Flèches : choisir, changer     F1 Balade   F2 Qualité   F3 Photo     Échap : fermer et enregistrer"), W - 110, 1016, 13, VCCouleur::Creme.CopyWithNewOpacity(0.6f), 1.f);
	return C.GetCouche() + 3;
}

void SVCReglagesMenu::Montrer(int32 i)
{
	const UVCReglagesSousSysteme* X = S.Get();
	if (!X || !Hauts.IsValidIndex(i))
	{
		return;
	}
	// le titre de la section reste visible en remontant
	const float Haut = (i > 0 && X->GetReglages()[i - 1].Type == EVCTypeReglage::Titre) ? Hauts[i - 1] : Hauts[i];
	const float Bas = Hauts[i] + LIGNE;
	if (Haut < Cible) { Cible = Defilement(Haut); }
	else if (Bas > Cible + LISTE_H) { Cible = Defilement(Bas - LISTE_H); }
}

void SVCReglagesMenu::Deplacer(int32 Delta)
{
	const UVCReglagesSousSysteme* X = S.Get();
	if (!X)
	{
		return;
	}
	const TArray<FVCReglage>& R = X->GetReglages();
	int32 k = Sel + Delta;
	while (R.IsValidIndex(k) && R[k].Type == EVCTypeReglage::Titre) { k += Delta; }
	if (R.IsValidIndex(k))
	{
		Sel = k;
		Montrer(k);
	}
}

int32 SVCReglagesMenu::Sous(const FGeometry& G, const FPointerEvent& E, FVector2D& P) const
{
	const UVCReglagesSousSysteme* X = S.Get();
	P = FVector2D(G.AbsoluteToLocal(E.GetScreenSpacePosition())) / FMath::Max(double(G.GetLocalSize().Y) / 1080.0, 0.05);
	if (!X || P.X < GAUCHE - 60 || P.X > FIN + 15 || P.Y < LISTE_Y || P.Y >= LISTE_Y + LISTE_H)
	{
		return INDEX_NONE;
	}
	const float Y = float(P.Y) - LISTE_Y + Vu;
	for (int32 i = 0; i < Hauts.Num(); ++i)
	{
		if (X->GetReglages()[i].Type != EVCTypeReglage::Titre && Y >= Hauts[i] && Y < Hauts[i] + LIGNE)
		{
			return i;
		}
	}
	return INDEX_NONE;
}

FReply SVCReglagesMenu::OnMouseMove(const FGeometry& G, const FPointerEvent& E)
{
	FVector2D P;
	const int32 i = Sous(G, E, P);
	if (i != INDEX_NONE && !E.GetCursorDelta().IsNearlyZero())
	{
		Sel = i;
	}
	return FReply::Handled();
}

FReply SVCReglagesMenu::OnMouseButtonDown(const FGeometry& G, const FPointerEvent& E)
{
	FVector2D P;
	const int32 i = Sous(G, E, P);
	UVCReglagesSousSysteme* X = S.Get();
	if (X && i != INDEX_NONE)
	{
		Sel = i;
		if (P.X > FLECHE_G - 30.f)
		{
			X->Changer(i, P.X < (FLECHE_G + FLECHE_D) * 0.5f ? -1 : +1);
		}
	}
	return FReply::Handled().SetUserFocus(AsShared());
}

FReply SVCReglagesMenu::OnMouseWheel(const FGeometry&, const FPointerEvent& E)
{
	Cible = Defilement(Cible - E.GetWheelDelta() * LIGNE * 3.f);
	return FReply::Handled();
}

FReply SVCReglagesMenu::OnKeyDown(const FGeometry& MyGeometry, const FKeyEvent& InKeyEvent)
{
	UVCReglagesSousSysteme* X = S.Get();
	if (!X)
	{
		return FReply::Unhandled();
	}
	const FKey K = InKeyEvent.GetKey();
	if (K == EKeys::Up || K == EKeys::Gamepad_DPad_Up)
	{
		Deplacer(-1);
	}
	else if (K == EKeys::Down || K == EKeys::Gamepad_DPad_Down)
	{
		Deplacer(+1);
	}
	else if (K == EKeys::Left || K == EKeys::Gamepad_DPad_Left)
	{
		X->Changer(Sel, -1);
	}
	else if (K == EKeys::Right || K == EKeys::Enter || K == EKeys::Gamepad_DPad_Right)
	{
		X->Changer(Sel, +1);
	}
	else if (K == EKeys::F1 || K == EKeys::F2 || K == EKeys::F3)
	{
		X->AppliquerPreset(K == EKeys::F1 ? 0 : (K == EKeys::F2 ? 1 : 2));
	}
	else if (K == EKeys::O || K == EKeys::Escape || K == EKeys::Tab || K == EKeys::Gamepad_Special_Right || K == EKeys::Gamepad_FaceButton_Right)
	{
		X->Basculer();
	}
	else
	{
		return FReply::Unhandled();
	}
	return FReply::Handled();
}
