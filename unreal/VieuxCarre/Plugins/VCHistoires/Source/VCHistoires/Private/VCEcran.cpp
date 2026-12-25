// Voir VCEcran.h. Écran virtuel de 1080 de haut (VCHabillage).
#include "VCEcran.h"
#include "VCHistoiresSousSysteme.h"
#include "VCHabillage.h"

#include "Framework/Application/SlateApplication.h"
#include "Widgets/SLeafWidget.h"

namespace
{
	const FLinearColor OR(0.95f, 0.72f, 0.36f), NOIR(0, 0, 0, 1);

	void Ombre(FVCToile& T, const FString& S, float X, float Y, float Taille, FLinearColor C, float Alig, bool bItalique = false)
	{
		T.Texte(S, X + 1.6f, Y + 1.6f, Taille, FLinearColor(0, 0, 0, 0.9f), Alig, bItalique); T.Suivante();
		T.Texte(S, X, Y, Taille, C, Alig, bItalique); T.Suivante();
	}

	TArray<FString> Couper(const FVCToile& T, const FString& Texte, float Large, float Taille, bool bItalique)
	{
		TArray<FString> Mots, Lignes;
		Texte.ParseIntoArray(Mots, TEXT(" "));
		FString L;
		for (const FString& M : Mots)
		{
			const FString E = L.IsEmpty() ? M : L + TEXT(" ") + M;
			// les signes doubles français ne passent jamais seuls à la ligne
			if (!L.IsEmpty() && M.Len() > 1 && T.Mesurer(E, Taille, bItalique) > Large) { Lignes.Add(L); L = M; }
			else { L = E; }
		}
		if (!L.IsEmpty()) { Lignes.Add(L); }
		return Lignes;
	}

	class SVCHistoireEcran : public SLeafWidget
	{
	public:
		SLATE_BEGIN_ARGS(SVCHistoireEcran) {}
		SLATE_END_ARGS()
		void Construct(const FArguments&, UVCHistoiresSousSysteme* S) { Moi = S; SetVisibility(EVisibility::HitTestInvisible); FVCHabillage::Obtenir().Charger(); }
		virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(1920, 1080); }
		virtual bool ComputeVolatility() const override { return true; }
		virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&, FSlateWindowElementList& L, int32 C, const FWidgetStyle&, bool) const override
		{
			UVCHistoiresSousSysteme* S = Moi.Get();
			if (!S) { return C; }
			const FVCEcranDonnees& E = S->Donnees();
			if (E.bCache) { return C; }
			FVCToile T(G, L, C, 1.f);
			const float W = T.Largeur(), X = W * 0.5f;
			if (E.Bandes > 0.01f)
			{
				const float H = 132.f * FMath::SmoothStep(0.f, 1.f, E.Bandes);
				T.Aplat(0, 0, W, H, NOIR);
				T.Aplat(0, 1080 - H, W, H + 1, NOIR);
				T.Suivante();
			}
			if (E.Voile > 0.004f) { T.Aplat(-2, -2, W + 4, 1084, FLinearColor(0, 0, 0, E.Voile)); T.Suivante(); }
			const bool bCinema = E.bCinema || E.bBandes;
			// objectif, en haut à gauche
			if (!E.Objectif.IsEmpty() && !bCinema)
			{
				const TArray<FString> Lg = Couper(T, E.Objectif, 520, 22, false);
				const float H = 58.f + Lg.Num() * 30.f + (E.Detail.IsEmpty() ? 0.f : 28.f);
				T.Aplat(34, 34, 570, H, FLinearColor(0.004f, 0.008f, 0.008f, 0.62f));
				T.Aplat(34, 34, 4, H, OR);
				T.Suivante();
				Ombre(T, E.Titre, 56, 48, 17, OR, 0.f, true);
				float Y = 76;
				for (const FString& S_ : Lg) { Ombre(T, S_, 56, Y, 22, VCCouleur::Creme, 0.f); Y += 30; }
				if (!E.Detail.IsEmpty()) { Ombre(T, E.Detail, 56, Y + 2, 17, VCCouleur::Creme.CopyWithNewOpacity(0.75f), 0.f, true); }
			}
			if (E.Jauge >= 0.f && !bCinema)
			{
				const float V = FMath::Clamp(E.Jauge, 0.f, 1.f);
				const FLinearColor Cj = FMath::Lerp(FLinearColor(0.85f, 0.7f, 0.3f), FLinearColor(0.9f, 0.08f, 0.04f), V);
				T.Aplat(X - 182, 96, 364, 22, FLinearColor(0, 0, 0, 0.6f)); T.Suivante();
				T.Aplat(X - 178, 100, 356 * V, 14, Cj); T.Suivante();
				Ombre(T, E.JaugeNom, X, 64, 19, V > 0.66f ? Cj : VCCouleur::Creme, 0.5f, true);
			}
			if (!E.Toast.IsEmpty() && E.ToastT < 4.5f && !E.bFiche)
			{
				const float A = FMath::Clamp(FMath::Min(E.ToastT * 3.f, (4.5f - E.ToastT) * 2.f), 0.f, 1.f);
				Ombre(T, E.Toast, X, E.Bandes > 0.5f ? 56 : 170, 26, OR.CopyWithNewOpacity(A), 0.5f, true);
			}
			if (!E.Replique.IsEmpty() && !E.bFiche)
			{
				const float A = FMath::Clamp(FMath::Min(E.RepliqueT * 4.f, (E.RepliqueDuree - E.RepliqueT) * 3.f), 0.f, 1.f);
				// sous les bandes de cinéma : lignes longues, serrées, pour rester dans le noir
				const bool bSous = E.Bandes > 0.5f;
				const float Pas = bSous ? 31.f : 36.f;
				const int32 Corps = bSous ? 26 : 28;
				const TArray<FString> Lg = Couper(T, E.Replique, bSous ? 1560 : 1150, Corps, E.Qui.IsEmpty());
				float Y = (bSous ? 984.f : 900.f) - (Lg.Num() - 1) * (bSous ? 18.f : 36.f);
				if (!E.Qui.IsEmpty()) { Ombre(T, E.Qui, X, Y - (bSous ? 29.f : 34.f), bSous ? 19 : 21, OR.CopyWithNewOpacity(A), 0.5f); }
				for (const FString& S_ : Lg) { Ombre(T, S_, X, Y, Corps, VCCouleur::Creme.CopyWithNewOpacity(A), 0.5f, E.Qui.IsEmpty()); Y += Pas; }
			}
			if (!E.Invite.IsEmpty() && !bCinema && !E.bFiche) { Ombre(T, E.Invite, X, 966, 25, VCCouleur::Creme, 0.5f); }
			if (E.bCinema && E.bPasser) { Ombre(T, TEXT("Entrée : passer"), W - 40, 1038, 15, VCCouleur::Creme.CopyWithNewOpacity(0.45f), 1.f, true); }
			if (!E.CartonTitre.IsEmpty() && E.CartonT < E.CartonDuree)
			{
				const float A = FMath::Clamp(FMath::Min(E.CartonT * 1.4f, (E.CartonDuree - E.CartonT) * 1.2f), 0.f, 1.f);
				Ombre(T, E.CartonTitre, X, 410, 58, OR.CopyWithNewOpacity(A), 0.5f, true);
				T.Aplat(X - 180, 490, 360, 2, OR.CopyWithNewOpacity(A * 0.8f)); T.Suivante();
				float Y = 510;
				for (const FString& S_ : Couper(T, E.CartonTexte, 1000, 25, false)) { Ombre(T, S_, X, Y, 25, VCCouleur::Creme.CopyWithNewOpacity(A), 0.5f); Y += 36; }
			}
			if (E.bFiche)
			{
				T.Aplat(0, 0, W, 1080, FLinearColor(0, 0, 0, 0.55f)); T.Suivante();
				const FSlateBrush* Img = E.FicheImage.IsEmpty() ? nullptr : S->Image(E.FicheImage);
				float Y = 860;
				if (Img)
				{
					const FVector2D Taille = Img->ImageSize;
					const float H = 640.f, Lg = H * Taille.X / FMath::Max(1.0, Taille.Y), Lf = FMath::Min(Lg, 1100.f), Hf = H * Lf / Lg;
					const float K = T.Echelle();
					FSlateDrawElement::MakeBox(L, T.GetCouche(), G.ToPaintGeometry(FVector2f(Lf * K, Hf * K), FSlateLayoutTransform(FVector2f((X - Lf * 0.5f) * K, 130.f * K))), Img);
					T.Suivante();
					Y = 130 + Hf + 30;
				}
				else { Y = 420; }
				Ombre(T, E.FicheTitre, X, Y, 32, OR, 0.5f, true);
				float Yy = Y + 50;
				for (const FString& S_ : Couper(T, E.FicheTexte, 1100, 23, true)) { Ombre(T, S_, X, Yy, 23, VCCouleur::Creme, 0.5f, true); Yy += 32; }
				Ombre(T, TEXT("F  Reposer"), X, 1016, 19, VCCouleur::Creme.CopyWithNewOpacity(0.8f), 0.5f);
			}
			return T.GetCouche() + 1;
		}
		TWeakObjectPtr<UVCHistoiresSousSysteme> Moi;
	};

	class SVCCarnet : public SLeafWidget
	{
	public:
		SLATE_BEGIN_ARGS(SVCCarnet) {}
		SLATE_END_ARGS()
		void Construct(const FArguments&, UVCHistoiresSousSysteme* S) { Moi = S; FVCHabillage::Obtenir().Charger(); }
		virtual bool SupportsKeyboardFocus() const override { return true; }
		virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(1920, 1080); }
		virtual bool ComputeVolatility() const override { return true; }

		virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&, FSlateWindowElementList& L, int32 C, const FWidgetStyle&, bool) const override
		{
			UVCHistoiresSousSysteme* S = Moi.Get();
			if (!S) { return C; }
			FVCToile T(G, L, C, 1.f);
			const float W = T.Largeur(), X0 = W * 0.5f - 700;
			T.Aplat(0, 0, W, 1080, FLinearColor(0.002f, 0.005f, 0.005f, 0.9f)); T.Suivante();
			Ombre(T, TEXT("Carnet des histoires"), X0, 70, 46, OR, 0.f, true);
			T.Aplat(X0, 140, 1400, 2, OR.CopyWithNewOpacity(0.6f)); T.Suivante();
			const TArray<FVCHistoire>& H = S->Histoires();
			const int32 N = H.Num(), Premier = FMath::Clamp(Sel - 5, 0, FMath::Max(0, N - 11));
			for (int32 k = 0; k < 11 && Premier + k < N; ++k)
			{
				const int32 i = Premier + k;
				const float Y = 172 + k * 68;
				const FString Etat = S->EtatDe(H[i]);
				if (i == Sel) { T.Aplat(X0 - 10, Y - 8, 610, 60, FLinearColor(0.12f, 0.07f, 0.02f, 0.85f)); T.Aplat(X0 - 10, Y - 8, 4, 60, OR); T.Suivante(); }
				Ombre(T, H[i].Titre, X0 + 10, Y - 4, 27, i == Sel ? OR : VCCouleur::Creme, 0.f);
				const FString Sous_ = Etat + (S->EstSuivie(H[i]) ? TEXT(" (suivie)") : TEXT("")) + TEXT("  ·  ") + UVCHistoiresSousSysteme::NomNiveau(H[i].Niveau);
				Ombre(T, Sous_, X0 + 10, Y + 28, 16, Etat == TEXT("en cours") ? OR : VCCouleur::Creme.CopyWithNewOpacity(0.65f), 0.f, true);
			}
			if (H.IsValidIndex(Sel))
			{
				const FVCHistoire& X = H[Sel];
				const float Xd = X0 + 660;
				Ombre(T, X.Titre, Xd, 172, 34, OR, 0.f, true);
				Ombre(T, X.Genres + (X.Duree.IsEmpty() ? FString() : TEXT("  ·  ") + X.Duree), Xd, 228, 18, VCCouleur::Creme.CopyWithNewOpacity(0.7f), 0.f, true);
				float Y = 280;
				for (const FString& S_ : Couper(T, S->Accorder(X.Resume), 720, 23, false)) { Ombre(T, S_, Xd, Y, 23, VCCouleur::Creme, 0.f); Y += 34; }
				const FString Etat = S->EtatDe(X);
				const FString Action_ = Etat == TEXT("à faire") ? TEXT("Commencer") : (Etat == TEXT("terminée") ? TEXT("Rejouer") : TEXT("Reprendre au dernier point"));
				Ombre(T, TEXT("Entrée  ·  ") + Action_, Xd, 860, 26, OR, 0.f);
				if (Etat == TEXT("en cours")) { Ombre(T, TEXT("Suppr  ·  Abandonner"), Xd, 904, 21, VCCouleur::Creme.CopyWithNewOpacity(0.75f), 0.f); }
				if (const FString Acte = S->ActeDe(X); !Acte.IsEmpty())
				{
					Ombre(T, Acte, Xd, 812, 21, OR, 0.f, true);
					Ombre(T, TEXT("R  ·  Reprendre cet acte depuis son début"), Xd, 946, 21, VCCouleur::Creme.CopyWithNewOpacity(0.75f), 0.f);
				}
			}
			Ombre(T, TEXT("Flèches : choisir     J ou Échap : fermer     Manette : A valider, Y abandonner, B fermer"), X0, 1016, 15, VCCouleur::Creme.CopyWithNewOpacity(0.6f), 0.f);
			return T.GetCouche() + 1;
		}

		virtual FReply OnKeyDown(const FGeometry&, const FKeyEvent& E) override
		{
			UVCHistoiresSousSysteme* S = Moi.Get();
			if (!S) { return FReply::Unhandled(); }
			const FKey K = E.GetKey();
			const int32 N = FMath::Max(S->Histoires().Num(), 1);
			if (K == EKeys::Up || K == EKeys::Z || K == EKeys::W || K == EKeys::Gamepad_DPad_Up || K == EKeys::Gamepad_LeftStick_Up) { Sel = (Sel + N - 1) % N; }
			else if (K == EKeys::Down || K == EKeys::S || K == EKeys::Gamepad_DPad_Down || K == EKeys::Gamepad_LeftStick_Down) { Sel = (Sel + 1) % N; }
			else if (K == EKeys::Enter || K == EKeys::SpaceBar || K == EKeys::Gamepad_FaceButton_Bottom) { S->Choisir(Sel); }
			else if (K == EKeys::Delete || K == EKeys::BackSpace || K == EKeys::Gamepad_FaceButton_Top) { S->Abandonner(Sel); }
			else if (K == EKeys::R || K == EKeys::Gamepad_FaceButton_Left) { S->ReprendreActe(Sel); }
			else if (K == EKeys::Escape || K == EKeys::J || K == EKeys::Gamepad_FaceButton_Right || K == EKeys::Gamepad_Special_Right) { S->FermerCarnet(); }
			return FReply::Handled();
		}
		int32 Sous_(const FGeometry& G, const FPointerEvent& E) const
		{
			const float K = FMath::Max(float(G.GetLocalSize().Y) / 1080.f, 0.05f);
			const FVector2D P = FVector2D(G.AbsoluteToLocal(E.GetScreenSpacePosition())) / K;
			const float X0 = float(G.GetLocalSize().X) / K * 0.5f - 700;
			const int32 N = Moi.IsValid() ? Moi->Histoires().Num() : 0, Premier = FMath::Clamp(Sel - 5, 0, FMath::Max(0, N - 11));
			const int32 i = Premier + FMath::FloorToInt((float(P.Y) - 164.f) / 68.f);
			return P.X > X0 - 10 && P.X < X0 + 600 && i >= 0 && i < N && P.Y > 164 ? i : INDEX_NONE;
		}
		virtual FReply OnMouseMove(const FGeometry& G, const FPointerEvent& E) override
		{
			if (const int32 i = Sous_(G, E); i != INDEX_NONE && !E.GetCursorDelta().IsNearlyZero()) { Sel = i; }
			return FReply::Handled();
		}
		virtual FReply OnMouseButtonDown(const FGeometry& G, const FPointerEvent& E) override
		{
			if (const int32 i = Sous_(G, E); i != INDEX_NONE && Moi.IsValid()) { Sel = i; Moi->Choisir(i); }
			return FReply::Handled();
		}
		TWeakObjectPtr<UVCHistoiresSousSysteme> Moi;
		int32 Sel = 0;
	};
}

TSharedRef<SWidget> VCCreerEcran(UVCHistoiresSousSysteme* S) { return SNew(SVCHistoireEcran, S); }
TSharedRef<SWidget> VCCreerCarnet(UVCHistoiresSousSysteme* S) { return SNew(SVCCarnet, S); }
