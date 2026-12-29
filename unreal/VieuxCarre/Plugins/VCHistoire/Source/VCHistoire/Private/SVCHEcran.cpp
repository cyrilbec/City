#include "SVCHEcran.h"
#include "VCHJeu.h"
#include "VCHabillage.h"

namespace
{
	/** Coupe un texte en lignes de Large au plus (écran virtuel de 1080 de haut). */
	TArray<FString> Lignes(const FVCToile& X, const FString& T, float Large, float Taille, bool bItalique = false)
	{
		TArray<FString> Mots, R;
		T.ParseIntoArray(Mots, TEXT(" "));
		FString L;
		for (const FString& W : Mots)
		{
			const FString Y = L.IsEmpty() ? W : L + TEXT(" ") + W;
			if (!L.IsEmpty() && X.Mesurer(Y, Taille, bItalique) > Large) { R.Add(L); L = W; } else { L = Y; }
		}
		if (!L.IsEmpty()) { R.Add(L); }
		return R;
	}
	const TCHAR* Touche(EVCHAction A)
	{
		switch (A)
		{
		case EVCHAction::Marcher: return TEXT("Avancer");
		case EVCHAction::Prendre: return TEXT("E");
		case EVCHAction::Poser: return TEXT("F");
		case EVCHAction::Regarder: return TEXT("R");
		default: return TEXT("Clic gauche");
		}
	}
}

int32 SVCHEcran::OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&, FSlateWindowElementList& Liste, int32 Couche, const FWidgetStyle&, bool) const
{
	const UVCHistoireJeu* J = Jeu.Get();
	const FVCHMoteur* M = J ? J->Moteur() : nullptr;
	if (!M || J->bSansEcran) { return Couche; }
	FVCHabillage::Obtenir().Charger();
	FVCToile X(G, Liste, Couche);
	const float L = X.Largeur(), C = L / 2;
	const FLinearColor Creme = VCCouleur::Creme, Blanc(0.95f, 0.95f, 0.93f);
	auto Ecrit = [&](const FString& T, float x, float y, float Taille, FLinearColor K, float Al, bool bItalique = false)
	{
		X.Texte(T, x + 2, y + 2, Taille, FLinearColor(0, 0, 0, 0.8f * K.A), Al, bItalique);
		X.Suivante();
		X.Texte(T, x, y, Taille, K, Al, bItalique);
	};
	if (M->EnFilm()) { X.Aplat(0, 0, L, 92, FLinearColor::Black); X.Aplat(0, 988, L, 92, FLinearColor::Black); X.Suivante(); }
	if (J->PhraseA > 0.01f) { Ecrit(M->Phrase(), 70, 74, 34, FLinearColor(Creme.R, Creme.G, Creme.B, J->PhraseA), 0.f, true); }
	if (J->bVisee)
	{
		X.Aplat(C - 1, 540 - 13, 2, 9, Blanc); X.Aplat(C - 1, 540 + 4, 2, 9, Blanc); X.Aplat(C - 13, 539, 9, 2, Blanc); X.Aplat(C + 4, 539, 9, 2, Blanc);
		Ecrit(FString::Printf(TEXT("%d / %d"), M->S.Chargees, M->S.Reserve), L - 70, 980, 28, Creme, 1.f);
	}
	if (!M->Lettre.IsEmpty())
	{
		const TArray<FString> T = Lignes(X, M->Lettre, 700, 34, true);
		const float H = T.Num() * 48 + 110;
		X.Aplat(C - 410, 430 - H / 2, 820, H, FLinearColor(0.62f, 0.53f, 0.36f, 0.96f));
		X.Suivante();
		for (int32 i = 0; i < T.Num(); ++i) { X.Texte(T[i], C - 350, 430 - H / 2 + 55 + 48 * i, 34, FLinearColor(0.03f, 0.02f, 0.015f), 0.f, true); }
	}
	float Bas = M->EnFilm() ? 900.f : 940.f;
	if (const int32 N = M->ChoixAffiches.Num())
	{
		Bas -= 50.f * N;
		for (int32 i = 0; i < N; ++i)
		{
			const FString T = FString::Printf(TEXT("%d   %s"), i + 1, *M->ChoixAffiches[i]);
			const float W = X.Mesurer(T, 30);
			X.Aplat(C - 420, Bas + 50 * i, FMath::Max(840.f, W + 60), 44, FLinearColor(0.01f, 0.012f, 0.014f, i == J->ChoixVise ? 0.85f : 0.55f));
			X.Suivante();
			X.Texte(T, C - 395, Bas + 50 * i + 4, 30, i == J->ChoixVise ? VCCouleur::Laiton : Creme);
		}
		Bas -= 22.f;
	}
	if (!M->VoixTexte.IsEmpty())
	{
		const FString* Qui = J->Partie().Noms.Find(M->VoixQui);
		const TArray<FString> T = Lignes(X, (Qui ? *Qui + TEXT(" : ") : FString()) + M->VoixTexte, 1150, 32);
		Bas -= 44.f * T.Num();
		for (int32 i = 0; i < T.Num(); ++i) { Ecrit(T[i], C, Bas + 44 * i, 32, Blanc, 0.5f); }
		Bas -= 12.f;
	}
	if (const FVCHGeste* I = M->Invite; I && !M->EnFilm())
	{
		const FString* V = J->Partie().Textes.Find(FName(*(TEXT("geste:") + I->Id.ToString())));
		const bool bTenir = I->Mode == EVCHMode::Maintien || I->Mode == EVCHMode::MaintienRelache;
		const FString K = Touche(I->Action), T = (V ? *V : I->Id.ToString()) + (I->Mode == EVCHMode::MaintienRelache ? TEXT(" (maintenir jusqu'au déclic, lâcher)") : bTenir ? TEXT(" (maintenir)") : TEXT(""));
		const float Wk = X.Mesurer(K, 26) + 24, Wt = X.Mesurer(T, 26), x0 = C - (Wk + 16 + Wt) / 2;
		X.Aplat(x0, Bas - 46, Wk, 38, FLinearColor(Creme.R, Creme.G, Creme.B, 0.9f));
		X.Suivante();
		X.Texte(K, x0 + Wk / 2, Bas - 44, 26, FLinearColor(0.02f, 0.02f, 0.02f), 0.5f);
		Ecrit(T, x0 + Wk + 16, Bas - 44, 26, Creme, 0.f);
	}
	if (J->DepuisFin >= 0.0 && M->T > 0.0)
	{
		const float t = float(M->T - J->DepuisFin);
		if (t < 9.f) { const TArray<FString> T = Lignes(X, J->Partie().FinProvisoire, 1100, 36, true); const float a = FMath::Clamp(FMath::Min(t, 9.f - t), 0.f, 1.f); for (int32 i = 0; i < T.Num(); ++i) { Ecrit(T[i], C, 420 + 52 * i, 36, FLinearColor(Creme.R, Creme.G, Creme.B, a), 0.5f, true); } }
	}
	if (M->Fondu > 0.f) { X.Suivante(); X.Aplat(0, 0, L, 1080, FLinearColor(0.93f, 0.95f, 0.98f, M->Fondu)); }
	if (J->Voile > 0.f) { X.Suivante(); X.Aplat(0, 0, L, 1080, FLinearColor(0, 0, 0, J->Voile)); }
	return X.GetCouche() + 1;
}
