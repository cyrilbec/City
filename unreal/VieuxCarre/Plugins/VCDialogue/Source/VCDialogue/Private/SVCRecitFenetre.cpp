#include "SVCRecitFenetre.h"

#include "HAL/IConsoleManager.h"
#include "HAL/PlatformTime.h"
#include "InputCoreTypes.h"
#include "VCDialogueSousSysteme.h"
#include "VCHabillage.h"
#include "VCRecit.h"

static TAutoConsoleVariable<float> CVarTaille(TEXT("vc.soustitres.taille"), 1.f, TEXT("Taille des sous-titres et des choix (0,7 à 1,6)."));
static TAutoConsoleVariable<float> CVarFond(TEXT("vc.soustitres.fond"), 0.78f, TEXT("Force du voile sombre derrière les sous-titres (0 à 1)."));

namespace
{
	const FLinearColor OR(1.f, 0.80f, 0.42f);
	const float BAS = 1022.f, PAS = 46.f, LARGE = 1180.f;
	float Taille() { return FMath::Clamp(CVarTaille.GetValueOnGameThread(), 0.7f, 1.6f); }
	float HautChoix(int32 n, float K) { return BAS - n * PAS * K; }
}

void SVCRecitFenetre::Construct(const FArguments&, UVCDialogueSousSysteme* InS)
{
	S = InS;
	SetCanTick(false);
	ForceVolatile(true);
	FVCHabillage::Obtenir().Charger();
}

int32 SVCRecitFenetre::OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&, FSlateWindowElementList& Liste, int32 Couche, const FWidgetStyle&, bool) const
{
	const UVCDialogueSousSysteme* X = S.Get();
	const FVCRecit* R = X ? X->GetRecit() : nullptr;
	if (!R) { return Couche; }
	const double T = FPlatformTime::Seconds();
	const float Dt = float(FMath::Min(T - Dernier, 0.1));
	Dernier = T;
	const float K = Taille();
	Voile = FMath::FInterpTo(Voile, R->EstActif() ? 1.f : 0.f, Dt, 5.f);
	FVCToile C(G, Liste, Couche);
	const float W = C.Largeur(), M = W * 0.5f;
	if (Voile > 0.01f)
	{
		FLinearColor H = VCCouleur::Nuit, B = VCCouleur::Nuit;
		H.A = 0.f;
		B.A = FMath::Clamp(CVarFond.GetValueOnGameThread(), 0.f, 1.f) * Voile;
		const float Haut = R->EnChoix() ? 640.f : 760.f;
		C.Degrade(0, Haut, W, (1080.f - Haut) * 0.55f, H, B);
		C.Aplat(0, Haut + (1080.f - Haut) * 0.55f, W, (1080.f - Haut) * 0.45f, B);
		C.Suivante();
	}
	if (!R->EstActif())
	{
		if (X->AfficherInvite())
		{
			const FString Mot = TEXT("Parler");
			const float Y = 992.f;          // sous les invites F des rencontres, du tramway et des voitures (930 à 988), au-dessus de celle du bayou (1036)
			const float L = C.Mesurer(Mot, 20.f, true) + 46.f;
			FLinearColor F = VCCouleur::Nuit;
			F.A = 0.55f;
			C.Aplat(M - L * 0.5f - 20.f, Y, L + 40.f, 44.f, F);
			C.Suivante();
			C.Texte(TEXT("E"), M - L * 0.5f, Y + 7.f, 21.f, OR);
			C.Texte(Mot, M - L * 0.5f + 38.f, Y + 7.f, 20.f, VCCouleur::Creme, 0.f, true);
		}
		return C.GetCouche() + 2;
	}
	const TArray<const FVCChoix*>& Ch = R->Choix();
	const int32 n = R->EnChoix() ? Ch.Num() : 0;
	if (R->Texte() != TexteCoupe || K != TailleCoupe)
	{
		TexteCoupe = R->Texte();
		TailleCoupe = K;
		Lignes.Reset();
		TArray<FString> Mots;
		TexteCoupe.ParseIntoArray(Mots, TEXT(" "));
		FString L;
		for (const FString& Mot : Mots)
		{
			const FString Essai = L.IsEmpty() ? Mot : L + TEXT(" ") + Mot;
			// jamais de ponctuation double seule en début de ligne
			if (!L.IsEmpty() && Mot.Len() > 1 && C.Mesurer(Essai, 27.f * K) > LARGE) { Lignes.Add(L); L = Mot; } else { L = Essai; }
		}
		if (!L.IsEmpty()) { Lignes.Add(L); }
	}
	const float PasT = 38.f * K;
	const float Pied = n ? HautChoix(n, K) - 34.f : BAS;
	const float Attenue = n ? 0.72f : 1.f;
	float Y = Pied - Lignes.Num() * PasT;
	if (!R->Texte().IsEmpty())
	{
		C.Texte(R->Nom(), M, Y - 33.f * K, 18.f * K, OR.CopyWithNewOpacity(Attenue), 0.5f, true);
		for (const FString& L : Lignes)
		{
			C.Texte(L, M + 1.5f, Y + 1.5f, 27.f * K, FLinearColor(0, 0, 0, 0.8f * Attenue), 0.5f);
			C.Suivante();
			C.Texte(L, M, Y, 27.f * K, FLinearColor(0.96f, 0.92f, 0.84f, Attenue), 0.5f);
			Y += PasT;
		}
	}
	for (int32 i = 0; i < UE_ARRAY_COUNT(Glisse); ++i)
	{
		Glisse[i] = i < n ? FMath::FInterpTo(Glisse[i], i == R->Selection() ? 1.f : 0.f, Dt, 14.f) : 0.f;
	}
	if (n)
	{
		C.Aplat(M - 170.f, HautChoix(n, K) - 16.f, 340.f, 1.5f, VCCouleur::Laiton.CopyWithNewOpacity(0.55f));
		C.Suivante();
		for (int32 i = 0; i < n; ++i)
		{
			const float g = i < UE_ARRAY_COUNT(Glisse) ? Glisse[i] : 0.f, Yc = HautChoix(n, K) + i * PAS * K;
			const FLinearColor Coul = FMath::Lerp(VCCouleur::Creme.CopyWithNewOpacity(0.80f), OR, g);
			const float L = C.Mesurer(Ch[i]->Texte, 24.f * K);
			if (g > 0.02f)
			{
				C.Image(TEXT("fleur"), M - L * 0.5f - 78.f * K, Yc + 2.f, 30.f * K, 30.f * K, FLinearColor(1, 1, 1, g));
			}
			C.Texte(FString::FromInt(i + 1), M - L * 0.5f - 28.f * K, Yc + 5.f * K, 17.f * K, VCCouleur::Laiton.CopyWithNewOpacity(0.55f + 0.45f * g));
			C.Texte(Ch[i]->Texte, M, Yc, 24.f * K, Coul, 0.5f);
		}
	}
	if (const float Reste = R->ChoixReste(); n && Reste >= 0.f)
	{
		// le temps se vide par les deux bouts, et rougit à la fin
		const float Larg = 340.f * Reste;
		C.Aplat(M - Larg * 0.5f, HautChoix(n, K) - 18.f, Larg, 5.f, FMath::Lerp(FLinearColor(0.55f, 0.03f, 0.02f, 0.95f), OR, FMath::Clamp(Reste * 2.f - 0.4f, 0.f, 1.f)));
		C.Suivante();
	}
	const TCHAR* Aide = n ? (R->PeutQuitter() ? TEXT("Entrée : choisir     Échap : partir") : TEXT("Entrée : choisir")) : TEXT("Espace : passer");
	C.Texte(Aide, W - 60.f, 1040.f, 13.f, VCCouleur::Creme.CopyWithNewOpacity(0.5f), 1.f);
	return C.GetCouche() + 2;
}

int32 SVCRecitFenetre::Sous(const FGeometry& G, const FPointerEvent& E) const
{
	const FVCRecit* R = S.IsValid() ? S->GetRecit() : nullptr;
	if (!R || !R->EnChoix()) { return INDEX_NONE; }
	const float K = FMath::Max(float(G.GetLocalSize().Y) / 1080.f, 0.05f), T = Taille();
	const FVector2D P = FVector2D(G.AbsoluteToLocal(E.GetScreenSpacePosition())) / K;
	const int32 n = R->Choix().Num(), i = FMath::FloorToInt((float(P.Y) - HautChoix(n, T) + 5.f) / (PAS * T));
	return i >= 0 && i < n && FMath::Abs(P.X - G.GetLocalSize().X / K * 0.5) < 480.0 ? i : INDEX_NONE;
}

FReply SVCRecitFenetre::OnMouseMove(const FGeometry& G, const FPointerEvent& E)
{
	const int32 i = Sous(G, E);
	if (i != INDEX_NONE && !E.GetCursorDelta().IsNearlyZero()) { S->GetRecit()->Selectionner(i); }
	return FReply::Handled();
}

FReply SVCRecitFenetre::OnMouseButtonDown(const FGeometry& G, const FPointerEvent& E)
{
	if (FVCRecit* R = S.IsValid() ? S->GetRecit() : nullptr)
	{
		const int32 i = Sous(G, E);
		if (i != INDEX_NONE) { R->Valider(i); } else { R->Passer(); }
	}
	return FReply::Handled().SetUserFocus(AsShared());
}

FReply SVCRecitFenetre::OnKeyDown(const FGeometry&, const FKeyEvent& E)
{
	FVCRecit* R = S.IsValid() ? S->GetRecit() : nullptr;
	if (!R || !R->EstActif()) { return FReply::Unhandled(); }
	const FKey K = E.GetKey();
	if (K == EKeys::Escape || K == EKeys::Gamepad_FaceButton_Right)
	{
		if (R->PeutQuitter()) { S->Fermer(); }
		return FReply::Handled();
	}
	if (R->EnChoix())
	{
		// rangée du haut : sur un clavier français, 1 à 5 donnent « & é " ' ( » ; Slate rend quand même la touche physique ou son signe
		static const TArray<FKey> Rang[5] = {{EKeys::One, EKeys::NumPadOne, EKeys::Ampersand}, {EKeys::Two, EKeys::NumPadTwo, EKeys::E_AccentAigu}, {EKeys::Three, EKeys::NumPadThree, EKeys::Quote},
			{EKeys::Four, EKeys::NumPadFour, EKeys::Apostrophe}, {EKeys::Five, EKeys::NumPadFive, EKeys::LeftParantheses}};
		for (int32 i = 0; i < 5; ++i)
		{
			if (Rang[i].Contains(K)) { if (!E.IsRepeat()) { R->Valider(i); } return FReply::Handled(); }
		}
		if (K == EKeys::Up || K == EKeys::Z || K == EKeys::W || K == EKeys::Gamepad_DPad_Up || K == EKeys::Gamepad_LeftStick_Up) { R->Selectionner(R->Selection() - 1); }
		else if (K == EKeys::Down || K == EKeys::S || K == EKeys::Gamepad_DPad_Down || K == EKeys::Gamepad_LeftStick_Down) { R->Selectionner(R->Selection() + 1); }
		else if ((K == EKeys::Enter || K == EKeys::SpaceBar || K == EKeys::E || K == EKeys::Gamepad_FaceButton_Bottom) && !E.IsRepeat()) { R->Valider(); }
	}
	else if ((K == EKeys::Enter || K == EKeys::SpaceBar || K == EKeys::E || K == EKeys::Gamepad_FaceButton_Bottom) && !E.IsRepeat())
	{
		R->Passer();
	}
	return FReply::Handled();
}
