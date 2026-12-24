#include "SVCMenu.h"

#include "HAL/PlatformTime.h"
#include "InputCoreTypes.h"
#include "VCHabillage.h"
#include "VCMenuSousSysteme.h"

namespace
{
	const float GAUCHE = 150.f, HAUT = 496.f, PAS = 58.f, LARGE = 640.f, VALEUR = 400.f;
	const TCHAR* const TOUCHES[][2] = {
		{ TEXT("Z Q S D  ou flèches"), TEXT("marcher") },
		{ TEXT("Maj, tenue"), TEXT("trotter, puis courir") },
		{ TEXT("Ctrl ou Alt, tenue"), TEXT("flâner") },
		{ TEXT("Souris et molette"), TEXT("regarder, approcher la caméra") },
		{ TEXT("Espace"), TEXT("sauter, enjamber un garde-corps") },
		{ TEXT("F"), TEXT("s'asseoir, ouvrir une porte, monter en barque") },
		{ TEXT("E"), TEXT("parler à quelqu'un") },
		{ TEXT("N"), TEXT("jour ou soir ; T, au bayou : plus tard") },
		{ TEXT("M"), TEXT("la carte, et le repère de la boussole") },
		{ TEXT("J"), TEXT("le carnet des histoires (manette : croix vers le haut)") },
		{ TEXT("O"), TEXT("réglages de l'image") },
		{ TEXT("Échap"), TEXT("ce menu") },
	};
}

void SVCMenu::Construct(const FArguments&, UVCMenuSousSysteme* InS)
{
	S = InS;
	SetCanTick(false);
	ForceVolatile(true);
	Debut = FPlatformTime::Seconds();
}

int32 SVCMenu::OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&, FSlateWindowElementList& Liste, int32 Couche, const FWidgetStyle&, bool) const
{
	const UVCMenuSousSysteme* X = S.Get();
	if (!X)
	{
		return Couche;
	}
	const double T = FPlatformTime::Seconds();
	const float Dt = float(FMath::Min(T - Dernier, 0.1)), t = float(T - Debut);
	Dernier = T;
	{
		FVCToile F(G, Liste, Couche);
		F.Aplat(0, 0, F.Largeur(), 1080, FLinearColor(0, 0, 0, X->GetNoir()));
	}
	FVCToile C(G, Liste, Couche + 1, X->GetOpacite());
	const float W = C.Largeur();
	C.Image(TEXT("voile"), 0, 0, FMath::Min(W * 0.72f, 1500.f), 1080, FLinearColor(1, 1, 1, 0.94f));
	FLinearColor A = VCCouleur::Nuit, B = VCCouleur::Nuit;
	A.A = 0.f;
	B.A = 0.8f;
	C.Suivante();
	C.Degrade(0, 820, W, 260, A, B);
	C.Degrade(0, 0, W, 240, B, A);
	C.Suivante();
	C.Frise(0, 132);
	C.Suivante();
	C.Image(TEXT("titre"), GAUCHE - 14, 186, 700, 212.5f);
	C.Image(TEXT("filet"), GAUCHE, 420, 620, 38.6f);
	C.Suivante();
	if (X->PageCommandes())
	{
		DessinerCommandes(C);
		return C.GetCouche() + 3;
	}
	const float Flamme = 0.72f + 0.12f * FMath::Sin(t * 7.3f) * FMath::Sin(t * 3.1f) + 0.08f * FMath::Sin(t * 13.7f);
	for (int32 i = 0; i < UVCMenuSousSysteme::NombreEntrees; ++i)
	{
		const bool bSel = i == X->GetChoix();
		Glisse[i] = FMath::FInterpTo(Glisse[i], bSel ? 1.f : 0.f, Dt, 12.f);
		const float g = Glisse[i], Y = HAUT + i * PAS;
		if (g > 0.01f)
		{
			C.Image(TEXT("halo"), GAUCHE - 105, Y - 66, 170, 170, FLinearColor(1, 1, 1, Flamme * g * 0.75f));
			C.Image(TEXT("fleur"), GAUCHE - 38, Y + 1, 36, 36, FLinearColor(1, 1, 1, g));
		}
		const FLinearColor Coul = FMath::Lerp(VCCouleur::Creme.CopyWithNewOpacity(0.82f), FLinearColor(1.f, 0.80f, 0.42f), g);
		C.Texte(X->Titre(i), GAUCHE + 18 * g, Y, 25, Coul);
		const FString V = X->Valeur(i);
		if (!V.IsEmpty())
		{
			const float D = GAUCHE + VALEUR;
			C.Texte(TEXT("‹"), D - 34, Y, 25, Coul.CopyWithNewOpacity(0.35f + 0.6f * g));
			const float L = C.Texte(V, D, Y + 1, 23, Coul, 0.f, true);
			C.Texte(TEXT("›"), D + L + 22, Y, 25, Coul.CopyWithNewOpacity(0.35f + 0.6f * g));
		}
	}
	C.Texte(X->Aide(X->GetChoix()), GAUCHE, 958, 16, VCCouleur::Creme.CopyWithNewOpacity(0.85f), 0.f, true);
	C.Texte(X->EnPause() ? TEXT("Entrée : valider     Flèches : choisir, changer     Échap : reprendre") : TEXT("Entrée : valider     Flèches : choisir, changer"), W - 110, 1016, 13, VCCouleur::Creme.CopyWithNewOpacity(0.6f), 1.f);
	return C.GetCouche() + 3;
}

void SVCMenu::DessinerCommandes(FVCToile& C) const
{
	for (int32 i = 0; i < UE_ARRAY_COUNT(TOUCHES); ++i)
	{
		const float Y = 488.f + i * 44.f;
		C.Texte(TOUCHES[i][0], GAUCHE, Y, 20, FLinearColor(1.f, 0.80f, 0.42f));
		C.Texte(TOUCHES[i][1], GAUCHE + 330, Y, 20, VCCouleur::Creme, 0.f, true);
	}
	C.Texte(TEXT("Échap ou clic : retour"), C.Largeur() - 110, 1016, 13, VCCouleur::Creme.CopyWithNewOpacity(0.6f), 1.f);
}

int32 SVCMenu::Sous(const FGeometry& G, const FPointerEvent& E, float& X) const
{
	const float K = FMath::Max(float(G.GetLocalSize().Y) / 1080.f, 0.05f);
	const FVector2D P = FVector2D(G.AbsoluteToLocal(E.GetScreenSpacePosition())) / K;
	X = float(P.X) - GAUCHE;
	const int32 i = FMath::FloorToInt((float(P.Y) - HAUT + 10.f) / PAS);
	return X > -60.f && X < LARGE + 180.f && i >= 0 && i < UVCMenuSousSysteme::NombreEntrees ? i : INDEX_NONE;
}

FReply SVCMenu::OnMouseMove(const FGeometry& G, const FPointerEvent& E)
{
	float X;
	const int32 i = Sous(G, E, X);
	if (UVCMenuSousSysteme* M = S.Get(); M && i != INDEX_NONE && !E.GetCursorDelta().IsNearlyZero())
	{
		M->Choisir(i);
	}
	return FReply::Handled();
}

FReply SVCMenu::OnMouseButtonDown(const FGeometry& G, const FPointerEvent& E)
{
	UVCMenuSousSysteme* M = S.Get();
	if (!M)
	{
		return FReply::Unhandled();
	}
	if (M->PageCommandes())
	{
		M->Retour();
		return FReply::Handled();
	}
	float X;
	const int32 i = Sous(G, E, X);
	if (i != INDEX_NONE)
	{
		M->Choisir(i);
		if (!M->Valeur(i).IsEmpty() && X > VALEUR - 60.f)
		{
			M->Changer(X < VALEUR ? -1 : +1);
		}
		else
		{
			M->Valider();
		}
	}
	return FReply::Handled().SetUserFocus(AsShared());
}

FReply SVCMenu::OnKeyDown(const FGeometry&, const FKeyEvent& E)
{
	UVCMenuSousSysteme* M = S.Get();
	if (!M)
	{
		return FReply::Unhandled();
	}
	const FKey K = E.GetKey();
	const int32 N = UVCMenuSousSysteme::NombreEntrees;
	if (K == EKeys::Escape || K == EKeys::Gamepad_FaceButton_Right || K == EKeys::BackSpace) { M->Retour(); }
	else if (M->PageCommandes()) { if (K == EKeys::Enter || K == EKeys::SpaceBar || K == EKeys::Gamepad_FaceButton_Bottom) { M->Retour(); } }
	else if (K == EKeys::Up || K == EKeys::Z || K == EKeys::W || K == EKeys::Gamepad_DPad_Up) { M->Choisir((M->GetChoix() + N - 1) % N); }
	else if (K == EKeys::Down || K == EKeys::S || K == EKeys::Gamepad_DPad_Down) { M->Choisir((M->GetChoix() + 1) % N); }
	else if (K == EKeys::Left || K == EKeys::Q || K == EKeys::A || K == EKeys::Gamepad_DPad_Left) { M->Changer(-1); }
	else if (K == EKeys::Right || K == EKeys::D || K == EKeys::Gamepad_DPad_Right) { M->Changer(+1); }
	else if (K == EKeys::Enter || K == EKeys::SpaceBar || K == EKeys::Gamepad_FaceButton_Bottom) { if (!E.IsRepeat()) { M->Valider(); } }
	return FReply::Handled();
}
