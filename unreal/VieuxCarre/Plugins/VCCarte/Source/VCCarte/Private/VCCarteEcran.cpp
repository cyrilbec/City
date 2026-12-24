// Dessin de la carte plein écran et de la boussole. Écran virtuel de 1080 de haut (FVCToile).
#include "VCCarteDonnees.h"

#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "InputCoreTypes.h"
#include "Rendering/DrawElements.h"
#include "Styling/CoreStyle.h"
#include "VCCarteSousSysteme.h"
#include "VCHabillage.h"

namespace
{
	const FLinearColor ENCRE = FLinearColor(FColor(62, 38, 20));
	const FLinearColor ENCRE_PALE = FLinearColor(FColor(108, 76, 48));
	const FLinearColor PAPIER = FLinearColor(FColor(236, 219, 180));
	const FLinearColor ROUGE = FLinearColor(FColor(138, 46, 28));
	const FLinearColor EAU = FLinearColor(FColor(36, 62, 58));
	const float ZOOM_MAX = 7.f;

	/** Dessin libre en plus de la toile : images tournées, textes tournés ou à liseré de papier. */
	struct FPinceau
	{
		const FGeometry& G;
		FSlateWindowElementList& L;
		float S;

		FPaintGeometry Boite(float X, float Y, float W, float H) const { return G.ToPaintGeometry(FVector2f(W * S, H * S), FSlateLayoutTransform(FVector2f(X * S, Y * S))); }
		void Image(int32 Couche, const FSlateBrush* B, FVector2D C, float W, float H, float Alpha = 1.f, float Angle = 0.f) const
		{
			if (!B) { return; }
			const FPaintGeometry P = Boite(float(C.X) - W * 0.5f, float(C.Y) - H * 0.5f, W, H);
			if (Angle == 0.f) { FSlateDrawElement::MakeBox(L, Couche, P, B, ESlateDrawEffect::None, FLinearColor(1, 1, 1, Alpha)); }
			else
			{
				FSlateDrawElement::MakeRotatedBox(L, Couche, P, B, ESlateDrawEffect::None, Angle, FVector2f(W * S, H * S) * 0.5f, FSlateDrawElement::RelativeToElement, FLinearColor(1, 1, 1, Alpha));
			}
		}
		FSlateFontInfo Police(float Taille, bool bItalique, FLinearColor Lisere) const
		{
			FSlateFontInfo F = FVCHabillage::Obtenir().Police(Taille * S, bItalique);
			if (Lisere.A > 0.f)
			{
				F.OutlineSettings.OutlineSize = FMath::Max(1, FMath::RoundToInt(2.2f * S));
				F.OutlineSettings.OutlineColor = Lisere;
			}
			return F;
		}
		FVector2D Mesure(const FString& T, float Taille, bool bItalique = false) const
		{
			return FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(T, FVCHabillage::Obtenir().Police(Taille * S, bItalique)) / S;
		}
		/** Texte centré en C, tourné de Angle (radians, sens horaire). */
		void Ecrire(int32 Couche, const FString& T, FVector2D C, float Taille, FLinearColor Coul, FLinearColor Lisere, bool bItalique = false, float Angle = 0.f) const
		{
			const FVector2D M = Mesure(T, Taille, bItalique) + FVector2D(6, 2);
			const FPaintGeometry P = Angle == 0.f
				? Boite(float(C.X - M.X * 0.5), float(C.Y - M.Y * 0.5), float(M.X), float(M.Y))
				: G.ToPaintGeometry(FVector2f(M * S), FSlateLayoutTransform(FVector2f((C - M * 0.5) * S)), FSlateRenderTransform(FQuat2D(Angle)), FVector2f(0.5f, 0.5f));
			FSlateDrawElement::MakeText(L, Couche, P, T, Police(Taille, bItalique, Lisere), ESlateDrawEffect::None, Coul);
		}
		void Trait(int32 Couche, const TArray<FVector2D>& P, FLinearColor C, float E) const
		{
			TArray<FVector2f> Q;
			for (const FVector2D& X : P) { Q.Add(FVector2f(X * S)); }
			FSlateDrawElement::MakeLines(L, Couche, G.ToPaintGeometry(), Q, ESlateDrawEffect::None, C, true, E * S);
		}
	};

	FString Metres(double D) { return D < 995.0 ? FString::Printf(TEXT("%d m"), int32(D / 5.0 + 0.5) * 5) : FString::Printf(TEXT("%.1f km"), D / 1000.0); }
	/** Angle à l'écran (radians, sens horaire depuis le haut de la carte) d'un cap compté depuis le nord. */
	float SurCarteAngle(float Cap, const FVector2D& Nord) { return FMath::DegreesToRadians(Cap) + float(FMath::Atan2(Nord.X, Nord.Y)); }
	FString Rose(const FVector2D& D, const FVector2D& Nord)
	{
		static const TCHAR* const R[] = { TEXT("au nord"), TEXT("au nord-est"), TEXT("à l'est"), TEXT("au sud-est"), TEXT("au sud"), TEXT("au sud-ouest"), TEXT("à l'ouest"), TEXT("au nord-ouest") };
		const double a = FMath::RadiansToDegrees(FMath::Atan2(FVector2D::DotProduct(D, FVector2D(Nord.Y, -Nord.X)), FVector2D::DotProduct(D, Nord)));
		return R[(FMath::RoundToInt(a / 45.0) + 8) % 8];
	}
	FString NomPicto(const FString& I)
	{
		static const TMap<FString, FString> N = {
			{ TEXT("cathedrale"), TEXT("Cathédrale") }, { TEXT("place"), TEXT("Place") }, { TEXT("maison"), TEXT("Maison, rue") }, { TEXT("cafe"), TEXT("Café") }, { TEXT("verre"), TEXT("Bar") },
			{ TEXT("gateau"), TEXT("Pâtisserie") }, { TEXT("livre"), TEXT("Librairie") }, { TEXT("clef"), TEXT("Antiquités") }, { TEXT("musique"), TEXT("Musique") }, { TEXT("hotel"), TEXT("Hôtel") },
			{ TEXT("piscine"), TEXT("Piscine") }, { TEXT("cimetiere"), TEXT("Cimetière") }, { TEXT("chapelle"), TEXT("Chapelle") }, { TEXT("tramway"), TEXT("Tramway") }, { TEXT("barque"), TEXT("Barque") },
			{ TEXT("ancre"), TEXT("Berge") }, { TEXT("village"), TEXT("Village") }, { TEXT("pont"), TEXT("Pont, passerelle") }, { TEXT("arbre"), TEXT("Chênes") }, { TEXT("ruine"), TEXT("Ruine") },
			{ TEXT("cypres"), TEXT("Grands cyprès") }, { TEXT("lotus"), TEXT("Lotus") }, { TEXT("heron"), TEXT("Oiseaux") }, { TEXT("epave"), TEXT("Épave") }, { TEXT("cabane"), TEXT("Cabane") },
			{ TEXT("luciole"), TEXT("Lucioles") }, { TEXT("tambour"), TEXT("Tambours") } };
		const FString* X = N.Find(I);
		return X ? *X : I;
	}
}

// ================================================================== carte plein écran
void SVCCarte::Construct(const FArguments& Args)
{
	S = Args._Systeme;
	ForceVolatile(true);
	SetCanTick(false);
	Montrer(S.IsValid() ? FMath::Max(0, S->CarteCourante()) : 0);
}

SVCCarte::FVue SVCCarte::Vue() const
{
	FVue V;
	V.W = Largeur - V.X - 352.f;
	return V;
}

float SVCCarte::Ajuste(const FVCCarte& C) const
{
	const FVue V = Vue();
	const FVector2D T = C.Emprise.GetSize();
	return float(FMath::Min(V.W / T.X, V.H / T.Y));
}

FVector2D SVCCarte::Ecran(const FVCCarte& C, const FVector2D& P) const
{
	const FVue V = Vue();
	const float k = Ajuste(C) * Zoom;
	return FVector2D(V.X + V.W * 0.5f + (P.X - Centre.X) * k, V.Y + V.H * 0.5f - (P.Y - Centre.Y) * k);
}

FVector2D SVCCarte::Plan(const FVCCarte& C, const FVector2D& E) const
{
	const FVue V = Vue();
	const float k = Ajuste(C) * Zoom;
	return FVector2D(Centre.X + (E.X - V.X - V.W * 0.5f) / k, Centre.Y - (E.Y - V.Y - V.H * 0.5f) / k);
}

void SVCCarte::Borner()
{
	FVCCarte* C = S.IsValid() ? S->Carte(N) : nullptr;
	if (!C) { return; }
	const FVue V = Vue();
	const float k = Ajuste(*C) * Zoom;
	const FVector2D Demi(V.W * 0.5f / k, V.H * 0.5f / k), Milieu = C->Emprise.GetCenter(), Marge = C->Emprise.GetExtent() - Demi;
	Centre.X = Marge.X > 0 ? FMath::Clamp(Centre.X, Milieu.X - Marge.X, Milieu.X + Marge.X) : Milieu.X;
	Centre.Y = Marge.Y > 0 ? FMath::Clamp(Centre.Y, Milieu.Y - Marge.Y, Milieu.Y + Marge.Y) : Milieu.Y;
}

void SVCCarte::Montrer(int32 n)
{
	N = (n + 3) % 3;
	FVCCarte* C = S.IsValid() ? S->Carte(N) : nullptr;
	if (!C) { return; }
	if (!C->bImages)
	{
		C->bImages = true;
		C->Grande = VCImages::Lire(C->Cle);
		C->Petite = VCImages::Lire(C->Cle + TEXT("_petit"));
	}
	Zoom = 1.f;
	Centre = C->Emprise.GetCenter();
}

void SVCCarte::Recentrer()
{
	FVector2D P;
	float a, b;
	if (!S.IsValid()) { return; }
	if (N != S->CarteCourante()) { Montrer(S->CarteCourante()); }
	if (S->Joueur(P, a, b))
	{
		Centre = P;
		Zoom = FMath::Max(Zoom, 2.4f);
		Borner();
	}
}

void SVCCarte::Zoomer(float Facteur, const FVector2D& Autour)
{
	FVCCarte* C = S.IsValid() ? S->Carte(N) : nullptr;
	if (!C) { return; }
	const FVector2D Avant = Plan(*C, Autour);
	Zoom = FMath::Clamp(Zoom * Facteur, 1.f, ZOOM_MAX);
	Centre += Avant - Plan(*C, Autour);
	Borner();
}

int32 SVCCarte::LieuSous(const FVCCarte& C, const FVector2D& E) const
{
	int32 Mieux = INDEX_NONE;
	double D = 22.0;
	for (int32 i = 0; i < C.Lieux.Num(); ++i)
	{
		const FVCLieu& L = C.Lieux[i];
		if ((L.bSecret && !S->Connu(L.Id)) || Zoom < L.ZMin) { continue; }
		const double d = FVector2D::Distance(E, Ecran(C, L.P));
		if (d < D) { D = d; Mieux = i; }
	}
	return Mieux;
}

int32 SVCCarte::OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&, FSlateWindowElementList& Liste, int32 Couche, const FWidgetStyle&, bool) const
{
	UVCCarteSousSysteme* X = S.Get();
	FVCCarte* C = X ? X->Carte(N) : nullptr;
	if (!C) { return Couche; }
	FVCToile T(G, Liste, Couche);
	Largeur = T.Largeur();
	const FPinceau P{ G, Liste, T.Echelle() };
	const FVue V = Vue();
	const float W = Largeur;
	// fond de parchemin
	T.Aplat(0, 0, W, 1080, FLinearColor(0.02f, 0.012f, 0.006f, 1.f));
	P.Image(Couche + 1, VCImages::Picto(TEXT("fond")), FVector2D(W * 0.5f, 540.f), FMath::Max(W, 1920.f), 1080.f);
	// onglets des quartiers
	const TCHAR* const ONGLETS[3] = { TEXT("Vieux Carré"), TEXT("Bayou"), TEXT("Garden District") };
	for (int32 i = 0; i < 3; ++i)
	{
		const FVector2D C0(V.X + 130.f + i * 250.f, 55.f);
		P.Ecrire(Couche + 2, ONGLETS[i], C0, i == N ? 30.f : 24.f, i == N ? ENCRE : ENCRE_PALE.CopyWithNewOpacity(0.75f), FLinearColor::Transparent, i != N);
		if (i == N) { P.Trait(Couche + 2, { C0 + FVector2D(-100, 27), C0 + FVector2D(100, 27) }, ROUGE, 3.f); }
		if (i == X->CarteCourante()) { P.Image(Couche + 3, VCImages::Picto(TEXT("i_joueur")), C0 + FVector2D(-P.Mesure(ONGLETS[i], i == N ? 30.f : 24.f, i != N).X * 0.5 - 20, 0), 22, 22, 1.f, 0.f); }
	}
	P.Ecrire(Couche + 2, TEXT("Tab : quartier suivant"), FVector2D(V.X + 870.f, 57.f), 15.f, ENCRE_PALE, FLinearColor::Transparent, true);

	// ---------------- la carte
	Liste.PushClip(FSlateClippingZone(P.Boite(V.X, V.Y, V.W, V.H)));
	T.Aplat(V.X, V.Y, V.W, V.H, FLinearColor(FColor(196, 168, 118)));
	const float k = Ajuste(*C) * Zoom;
	const FVector2D HG = Ecran(*C, FVector2D(C->Emprise.Min.X, C->Emprise.Max.Y)), Taille = C->Emprise.GetSize() * k;
	const bool bPetit = C->Petite.IsValid() && Taille.X * T.Echelle() <= C->Petite->GetImageSize().X * 1.2f;
	const FSlateBrush* Fond = bPetit ? C->Petite.Get() : C->Grande.Get();
	const int32 K = Couche + 4;
	if (Fond) { FSlateDrawElement::MakeBox(Liste, K, P.Boite(float(HG.X), float(HG.Y), float(Taille.X), float(Taille.Y)), Fond, ESlateDrawEffect::None, FLinearColor::White); }

	const bool bIci = N == X->CarteCourante();
	FVector2D Jp;
	float Corps = 0.f, Regard = 0.f;
	const bool bJ = bIci && X->Joueur(Jp, Corps, Regard);
	const int32 Survol = V.X < Curseur.X && Curseur.X < V.X + V.W && V.Y < Curseur.Y && Curseur.Y < V.Y + V.H ? LieuSous(*C, Curseur) : INDEX_NONE;

	// noms de rues, quartiers, eaux
	for (const FVCNom& Nm : C->Noms)
	{
		if (Zoom < Nm.ZMin || Zoom > Nm.ZMax) { continue; }
		const FVector2D E = Ecran(*C, Nm.P);
		if (E.X < V.X - 200 || E.X > V.X + V.W + 200 || E.Y < V.Y - 200 || E.Y > V.Y + V.H + 200) { continue; }
		const bool bQ = Nm.Genre == TEXT("quartier"), bE = Nm.Genre == TEXT("eau");
		const float Ta = Nm.Taille * (bQ || bE ? FMath::Min(FMath::Pow(Zoom, 0.25f), 1.4f) : FMath::Min(FMath::Pow(Zoom, 0.3f), 1.5f));
		P.Ecrire(K + 1, Nm.T, E, Ta, bE ? EAU : bQ ? ENCRE : ENCRE, (bE ? FLinearColor(FColor(160, 176, 160)) : PAPIER).CopyWithNewOpacity(bQ ? 0.8f : 0.55f), bE || !bQ, FMath::DegreesToRadians(-Nm.Angle));
	}
	// lieux : pictogrammes, puis les noms qui trouvent leur place
	TArray<FBox2D> Pris;
	TArray<int32> Ordre;
	for (const FVCNom& Nm : C->Noms)          // les noms de quartier gardent leur place
	{
		if (Nm.Genre != TEXT("quartier") || Nm.Angle != 0.f || Zoom < Nm.ZMin || Zoom > Nm.ZMax) { continue; }
		const FVector2D E = Ecran(*C, Nm.P), M = P.Mesure(Nm.T, Nm.Taille);
		Pris.Add(FBox2D(E - M * 0.5, E + M * 0.5));
	}
	for (int32 i = 0; i < C->Lieux.Num(); ++i)
	{
		const FVCLieu& L = C->Lieux[i];
		if ((L.bSecret && !X->Connu(L.Id)) || Zoom < L.ZMin) { continue; }
		const FVector2D E = Ecran(*C, L.P);
		const float Ta = (L.bPetit ? 22.f : 34.f) * (i == Survol ? 1.3f : 1.f);
		P.Image(K + (L.bPetit ? 2 : 3), VCImages::Picto(TEXT("i_") + L.Icone), E, Ta, Ta);
		Pris.Add(FBox2D(E - FVector2D(Ta * 0.45), E + FVector2D(Ta * 0.45)));
		if (!L.bPetit) { Ordre.Add(i); }
	}
	if (bJ)          // le nom du joueur et la distance du repère gardent leur place
	{
		const FVector2D E = Ecran(*C, Jp);
		Pris.Add(FBox2D(E + FVector2D(-48, -45), E + FVector2D(48, 20)));
		FVector2D R;
		if (X->Repere(N, R)) { const FVector2D F = Ecran(*C, R); Pris.Add(FBox2D(F + FVector2D(-34, -20), F + FVector2D(34, 42))); }
	}
	Ordre.StableSort([C](int32 a, int32 b) { return C->Lieux[a].bRepere && !C->Lieux[b].bRepere; });
	for (const int32 i : Ordre)
	{
		const FVCLieu& L = C->Lieux[i];
		const FVector2D E = Ecran(*C, L.P), M = P.Mesure(L.Nom, 17.f);
		const FVector2D Places[6] = { FVector2D(M.X * 0.5 + 22, 0), FVector2D(-M.X * 0.5 - 22, 0), FVector2D(0, 27), FVector2D(0, -27), FVector2D(0, 48), FVector2D(M.X * 0.5 + 50, 0) };
		for (const FVector2D& D : Places)
		{
			const FBox2D B(E + D - M * 0.5 + FVector2D(2, 3), E + D + M * 0.5 - FVector2D(2, 3));
			if (!Pris.ContainsByPredicate([&B](const FBox2D& Q) { return Q.Intersect(B); }))
			{
				Pris.Add(B);
				P.Ecrire(K + 4, L.Nom, E + D, 17.f, ENCRE, PAPIER.CopyWithNewOpacity(0.9f));
				break;
			}
		}
	}
	// repère
	FVector2D Rp;
	if (X->Repere(N, Rp))
	{
		P.Image(K + 5, VCImages::Picto(TEXT("i_repere")), Ecran(*C, Rp), 40, 40);
		if (bJ) { P.Ecrire(K + 6, Metres(FVector2D::Distance(Jp, Rp)), Ecran(*C, Rp) + FVector2D(0, 30), 16.f, ROUGE, PAPIER); }
	}
	// histoires à découvrir
	for (const FVector2D& Mq : X->MarqueursDe(N))
	{
		const FVector2D F = Ecran(*C, Mq);
		P.Trait(K + 6, { F + FVector2D(0, -9), F + FVector2D(9, 0), F + FVector2D(0, 9), F + FVector2D(-9, 0), F + FVector2D(0, -9) }, ROUGE, 4.f);
	}
	// objectif de l'histoire : losange doré et son nom
	FVector2D Ob;
	FString NomOb;
	if (X->ObjectifSur(N, Ob, NomOb))
	{
		const FVector2D F = Ecran(*C, Ob);
		for (const float D : { 17.f, 11.f, 5.f })
		{
			P.Trait(K + 6, { F + FVector2D(0, -D), F + FVector2D(D, 0), F + FVector2D(0, D), F + FVector2D(-D, 0), F + FVector2D(0, -D) }, D > 14.f ? ENCRE : FLinearColor(0.75f, 0.36f, 0.02f), D > 14.f ? 3.f : 6.f);
		}
		P.Ecrire(K + 9, NomOb, F + FVector2D(0, 34), 19.f, ROUGE, PAPIER, true);
	}
	// le joueur : cône du regard et flèche du corps
	if (bJ)
	{
		const FVector2D E = Ecran(*C, Jp);
		P.Image(K + 7, VCImages::Picto(TEXT("i_cone")), E, 190, 190, 1.f, SurCarteAngle(Regard, C->Nord));
		P.Image(K + 8, VCImages::Picto(TEXT("i_joueur")), E, 36, 36, 1.f, SurCarteAngle(Corps, C->Nord));
		P.Ecrire(K + 9, X->Homme() ? TEXT("Rémy") : TEXT("Camille"), E + FVector2D(0, -32), 19.f, ROUGE, PAPIER, true);
	}
	Liste.PopClip();
	const int32 H = K + 12;
	P.Trait(H, { FVector2D(V.X, V.Y), FVector2D(V.X + V.W, V.Y), FVector2D(V.X + V.W, V.Y + V.H), FVector2D(V.X, V.Y + V.H), FVector2D(V.X, V.Y) }, ENCRE, 4.f);
	P.Trait(H, { FVector2D(V.X - 7, V.Y - 7), FVector2D(V.X + V.W + 7, V.Y - 7), FVector2D(V.X + V.W + 7, V.Y + V.H + 7), FVector2D(V.X - 7, V.Y + V.H + 7), FVector2D(V.X - 7, V.Y - 7) }, ENCRE_PALE, 1.5f);

	// ---------------- légende et aide
	const float GX = V.X + V.W + 36.f;
	P.Ecrire(H, TEXT("Légende"), FVector2D(GX + 130, 108), 28.f, ENCRE, FLinearColor::Transparent);
	P.Trait(H, { FVector2D(GX + 30, 134), FVector2D(GX + 230, 134) }, ROUGE, 2.f);
	TArray<FString> Pictos;
	for (const FVCLieu& L : C->Lieux)
	{
		if (!(L.bSecret && !X->Connu(L.Id))) { Pictos.AddUnique(L.Icone); }
	}
	float Y = 164.f;
	const float Pas = FMath::Min(33.f, 560.f / FMath::Max(1, Pictos.Num() + 2));
	auto Ligne = [&](const TCHAR* Picto, const FString& Nom)
	{
		P.Image(H, VCImages::Picto(Picto), FVector2D(GX + 16, Y), 28, 28);
		const FVector2D M = P.Mesure(Nom, 18.f);
		P.Ecrire(H, Nom, FVector2D(GX + 44 + M.X * 0.5, Y), 18.f, ENCRE, FLinearColor::Transparent);
		Y += Pas;
	};
	Ligne(TEXT("i_joueur"), TEXT("Vous êtes ici"));
	Ligne(TEXT("i_repere"), TEXT("Votre repère"));
	for (const FString& I : Pictos) { Ligne(*(TEXT("i_") + I), NomPicto(I)); }
	const TCHAR* const AIDE[][2] = {
		{ TEXT("Molette, + -"), TEXT("approcher") }, { TEXT("Glisser, ZQSD"), TEXT("déplacer") }, { TEXT("Clic droit, R"), TEXT("repère") },
		{ TEXT("Espace"), TEXT("revenir sur soi") }, { TEXT("M, Échap"), TEXT("refermer") } };
	Y = 836.f;
	for (const auto& A : AIDE)
	{
		const FVector2D M = P.Mesure(A[0], 16.f);
		P.Ecrire(H, A[0], FVector2D(GX + M.X * 0.5, Y), 16.f, ROUGE, FLinearColor::Transparent);
		const FVector2D M2 = P.Mesure(A[1], 16.f, true);
		P.Ecrire(H, A[1], FVector2D(GX + 156 + M2.X * 0.5, Y), 16.f, ENCRE, FLinearColor::Transparent, true);
		Y += 34.f;
	}
	// ---------------- bas : le lieu survolé, sinon où l'on est
	FString Bas, Detail;
	if (Survol != INDEX_NONE)
	{
		const FVCLieu& L = C->Lieux[Survol];
		Bas = L.Nom;
		Detail = L.Texte;
		if (bJ)
		{
			Detail += FString::Printf(TEXT("%s%s %s%s."), Detail.IsEmpty() ? TEXT("À ") : TEXT("  À "), *Metres(FVector2D::Distance(Jp, L.P)), *Rose(L.P - Jp, C->Nord), L.bBarque ? TEXT(", en barque") : TEXT(""));
		}
	}
	else if (bJ)
	{
		Bas = X->Homme() ? TEXT("Rémy") : TEXT("Camille");
		const FVCZone* Z = C->Zones.FindByPredicate([&](const FVCZone& Q) { return (Q.Secret.IsEmpty() || X->Connu(Q.Secret)) && Q.Contient(Jp); });
		Detail = FString::Printf(TEXT("%s, %s."), *(Z ? Z->Nom : C->QuartierEn(Jp)), *C->Quartier);
	}
	if (!Bas.IsEmpty())
	{
		const FVector2D M = P.Mesure(Bas, 24.f), M2 = P.Mesure(Detail, 18.f, true);
		P.Ecrire(H, Bas, FVector2D(V.X + M.X * 0.5, 1048.f), 24.f, ENCRE, FLinearColor::Transparent);
		P.Ecrire(H, Detail, FVector2D(V.X + M.X + 30 + M2.X * 0.5, 1050.f), 18.f, ENCRE_PALE, FLinearColor::Transparent, true);
	}
	return H + 2;
}

FVector2D SVCCarte::Souris(const FGeometry& G, const FPointerEvent& E) const
{
	const float K = FMath::Max(float(G.GetLocalSize().Y) / 1080.f, 0.05f);
	return FVector2D(G.AbsoluteToLocal(E.GetScreenSpacePosition())) / K;
}

FReply SVCCarte::OnMouseMove(const FGeometry& G, const FPointerEvent& E)
{
	Curseur = Souris(G, E);
	FVCCarte* C = S.IsValid() ? S->Carte(N) : nullptr;
	if (bTire && C)
	{
		if (FVector2D::Distance(Curseur, Appui) > 4.0) { bGlisse = true; }
		const FVector2D D = (Curseur - Dernier) / (Ajuste(*C) * Zoom);
		Centre += FVector2D(-D.X, D.Y);
		Borner();
		Dernier = Curseur;
	}
	return FReply::Handled();
}

FReply SVCCarte::OnMouseButtonDown(const FGeometry& G, const FPointerEvent& E)
{
	Curseur = Appui = Dernier = Souris(G, E);
	if (!S.IsValid()) { return FReply::Handled(); }
	// onglets
	if (Curseur.Y < 86.f && Curseur.X < 40.f + 750.f && Curseur.X > 40.f)
	{
		Montrer(int32((Curseur.X - 40.f - 5.f) / 250.f));
		return FReply::Handled();
	}
	FVCCarte* C = S->Carte(N);
	if (C && E.GetEffectingButton() == EKeys::RightMouseButton)
	{
		FVector2D R;
		if (S->Repere(N, R) && FVector2D::Distance(Ecran(*C, R), Curseur) < 26.0) { S->OterRepere(N); }
		else
		{
			const int32 i = LieuSous(*C, Curseur);
			S->PoserRepere(N, i != INDEX_NONE ? C->Lieux[i].P : Plan(*C, Curseur));
		}
		return FReply::Handled();
	}
	bTire = true;
	bGlisse = false;
	return FReply::Handled().CaptureMouse(AsShared()).SetUserFocus(AsShared());
}

FReply SVCCarte::OnMouseButtonUp(const FGeometry&, const FPointerEvent&)
{
	bTire = false;
	return FReply::Handled().ReleaseMouseCapture();
}

FReply SVCCarte::OnMouseWheel(const FGeometry& G, const FPointerEvent& E)
{
	Zoomer(FMath::Pow(1.22f, E.GetWheelDelta()), Souris(G, E));
	return FReply::Handled();
}

FReply SVCCarte::OnKeyDown(const FGeometry&, const FKeyEvent& E)
{
	const FKey K = E.GetKey();
	FVCCarte* C = S.IsValid() ? S->Carte(N) : nullptr;
	if (!C) { return FReply::Handled(); }
	const FVue V = Vue();
	const FVector2D Milieu(V.X + V.W * 0.5f, V.Y + V.H * 0.5f);
	const double Pas = 90.0 / (Ajuste(*C) * Zoom);
	if (K == EKeys::M || K == EKeys::Escape || K == EKeys::BackSpace || K == EKeys::Gamepad_FaceButton_Right || K == EKeys::Gamepad_Special_Left)
	{
		if (!E.IsRepeat()) { S->Fermer(); }
	}
	else if (K == EKeys::Tab || K == EKeys::Gamepad_RightShoulder) { Montrer(N + 1); }
	else if (K == EKeys::Gamepad_LeftShoulder) { Montrer(N - 1); }
	else if (K == EKeys::Add || K == EKeys::Equals || K == EKeys::PageUp || K == EKeys::Gamepad_RightTrigger) { Zoomer(1.3f, Milieu); }
	else if (K == EKeys::Subtract || K == EKeys::Hyphen || K == EKeys::PageDown || K == EKeys::Gamepad_LeftTrigger) { Zoomer(1.f / 1.3f, Milieu); }
	else if (K == EKeys::Z || K == EKeys::W || K == EKeys::Up || K == EKeys::Gamepad_DPad_Up || K == EKeys::Gamepad_LeftStick_Up) { Centre.Y += Pas; Borner(); }
	else if (K == EKeys::S || K == EKeys::Down || K == EKeys::Gamepad_DPad_Down || K == EKeys::Gamepad_LeftStick_Down) { Centre.Y -= Pas; Borner(); }
	else if (K == EKeys::Q || K == EKeys::A || K == EKeys::Left || K == EKeys::Gamepad_DPad_Left || K == EKeys::Gamepad_LeftStick_Left) { Centre.X -= Pas; Borner(); }
	else if (K == EKeys::D || K == EKeys::Right || K == EKeys::Gamepad_DPad_Right || K == EKeys::Gamepad_LeftStick_Right) { Centre.X += Pas; Borner(); }
	else if (K == EKeys::SpaceBar || K == EKeys::C || K == EKeys::Gamepad_FaceButton_Top) { Recentrer(); }
	else if (K == EKeys::R || K == EKeys::Gamepad_FaceButton_Bottom)
	{
		// au clavier ou à la manette : le repère se pose au milieu de la carte affichée
		FVector2D R;
		if (S->Repere(N, R) && FVector2D::Distance(Ecran(*C, R), Milieu) < 26.0) { S->OterRepere(N); }
		else { S->PoserRepere(N, Plan(*C, Milieu)); }
	}
	return FReply::Handled();
}

// ================================================================== boussole et nom du lieu
void SVCBoussole::Construct(const FArguments& Args)
{
	S = Args._Systeme;
	ForceVolatile(true);
	SetCanTick(false);
	SetVisibility(EVisibility::HitTestInvisible);
}

int32 SVCBoussole::OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&, FSlateWindowElementList& Liste, int32 Couche, const FWidgetStyle&, bool) const
{
	UVCCarteSousSysteme* X = S.Get();
	if (!X) { return Couche; }
	const float AB = X->AlphaBoussole(), AN = X->EstOuverte() ? 0.f : X->AlphaNom();
	if (AB <= 0.01f && AN <= 0.01f) { return Couche; }
	FVCHabillage::Obtenir().Charger();
	FVCToile T(G, Liste, Couche);
	const FPinceau P{ G, Liste, T.Echelle() };
	const float W = T.Largeur();
	const FLinearColor Creme = VCCouleur::Creme, Ombre(0.f, 0.f, 0.f, 0.85f);
	FVector2D J;
	float Corps = 0.f, Cap = 0.f;
	FVCCarte* C = X->Carte(X->CarteCourante());
	if (AB > 0.01f && C && X->Joueur(J, Corps, Cap))
	{
		const float Mx = W * 0.5f, Y = 46.f, Demi = 310.f, Champ = 80.f;       // degrés visibles de chaque côté
		P.Image(Couche, VCImages::Picto(TEXT("i_ombre")), FVector2D(Mx, Y + 8), Demi * 2.7f, 130.f, 0.55f * AB);
		auto Fondu = [&](float d) { return AB * (1.f - FMath::SmoothStep(Champ * 0.65f, Champ, FMath::Abs(d))); };
		P.Trait(Couche + 1, { FVector2D(Mx - Demi, Y + 15), FVector2D(Mx - Demi * 0.55f, Y + 15) }, Creme.CopyWithNewOpacity(0.25f * AB), 1.2f);
		P.Trait(Couche + 1, { FVector2D(Mx - Demi * 0.55f, Y + 15), FVector2D(Mx + Demi * 0.55f, Y + 15) }, Creme.CopyWithNewOpacity(0.6f * AB), 1.2f);
		P.Trait(Couche + 1, { FVector2D(Mx + Demi * 0.55f, Y + 15), FVector2D(Mx + Demi, Y + 15) }, Creme.CopyWithNewOpacity(0.25f * AB), 1.2f);
		P.Trait(Couche + 2, { FVector2D(Mx - 7, Y + 27), FVector2D(Mx, Y + 17), FVector2D(Mx + 7, Y + 27) }, VCCouleur::Laiton.CopyWithNewOpacity(AB), 2.5f);
		static const TCHAR* const PTS[] = { TEXT("N"), TEXT("NE"), TEXT("E"), TEXT("SE"), TEXT("S"), TEXT("SO"), TEXT("O"), TEXT("NO") };
		for (int32 a = 0; a < 360; a += 15)
		{
			const float d = FMath::FindDeltaAngleDegrees(Cap, float(a));
			if (FMath::Abs(d) >= Champ) { continue; }
			const float x = Mx + d / Champ * Demi, F = Fondu(d);
			if (a % 45 == 0)
			{
				const bool bCard = a % 90 == 0;
				P.Ecrire(Couche + 3, PTS[a / 45], FVector2D(x, Y - 4), bCard ? 24.f : 16.f, (a == 0 ? FLinearColor(1.f, 0.42f, 0.22f) : Creme).CopyWithNewOpacity(F), Ombre.CopyWithNewOpacity(F * 0.8f));
			}
			P.Trait(Couche + 2, { FVector2D(x, Y + (a % 45 == 0 ? 9 : 11)), FVector2D(x, Y + 15) }, Creme.CopyWithNewOpacity(F * 0.8f), 1.2f);
		}
		// lieux proches, sous la règle
		const float Portee = X->CarteCourante() == 2 ? 120.f : X->CarteCourante() == 1 ? 220.f : 240.f;
		struct FVu { const FVCLieu* L; double D; float Ang; };
		TArray<FVu> Vus;
		auto Angle = [&](const FVector2D& Q)
		{
			const FVector2D D = Q - J;
			const float a = FMath::RadiansToDegrees(float(FMath::Atan2(FVector2D::DotProduct(D, FVector2D(C->Nord.Y, -C->Nord.X)), FVector2D::DotProduct(D, C->Nord))));
			return FMath::FindDeltaAngleDegrees(Cap, a);
		};
		for (const FVCLieu& L : C->Lieux)
		{
			if (!L.bRepere || (L.bSecret && !X->Connu(L.Id))) { continue; }
			const double D = FVector2D::Distance(J, L.P);
			if (D > Portee || D < 6.0) { continue; }
			const float a = Angle(L.P);
			if (FMath::Abs(a) < Champ) { Vus.Add({ &L, D, a }); }
		}
		Vus.Sort([](const FVu& a, const FVu& b) { return a.D < b.D; });
		TArray<float> Places;
		const FVu* Vise = nullptr;
		for (const FVu& U : Vus)
		{
			const float x = Mx + U.Ang / Champ * Demi;
			if (Places.Num() >= 6 || Places.ContainsByPredicate([x](float q) { return FMath::Abs(q - x) < 30.f; })) { continue; }
			Places.Add(x);
			const float Proche = 1.f - 0.45f * float(U.D / Portee);
			P.Image(Couche + 4, VCImages::Picto(TEXT("i_") + U.L->Icone), FVector2D(x, Y + 38), 24.f * Proche + 10.f, 24.f * Proche + 10.f, Fondu(U.Ang));
			if (FMath::Abs(U.Ang) < 9.f && (!Vise || FMath::Abs(U.Ang) < FMath::Abs(Vise->Ang))) { Vise = &U; }
		}
		if (Vise)
		{
			P.Ecrire(Couche + 5, FString::Printf(TEXT("%s, %s"), *Vise->L->Nom, *Metres(Vise->D)), FVector2D(Mx, Y + 68), 17.f, Creme.CopyWithNewOpacity(AB), Ombre.CopyWithNewOpacity(AB * 0.8f), true);
		}
		FVector2D R;
		if (X->Repere(X->CarteCourante(), R))
		{
			const float a = FMath::Clamp(Angle(R), -Champ * 0.92f, Champ * 0.92f), x = Mx + a / Champ * Demi;
			P.Image(Couche + 6, VCImages::Picto(TEXT("i_repere")), FVector2D(x, Y - 30), 26, 26, AB);
			P.Ecrire(Couche + 7, Metres(FVector2D::Distance(J, R)), FVector2D(x + 42, Y - 30), 16.f, FLinearColor(1.f, 0.62f, 0.4f, AB), Ombre.CopyWithNewOpacity(AB * 0.8f));
		}
		FVector2D Ob;
		FString NomOb;
		if (X->ObjectifSur(X->CarteCourante(), Ob, NomOb))
		{
			const float a = FMath::Clamp(Angle(Ob), -Champ * 0.92f, Champ * 0.92f), x = Mx + a / Champ * Demi, D = 10.f;
			const FLinearColor Dore(1.f, 0.72f, 0.18f, AB);
			const FVector2D F(x, Y - 4);
			P.Trait(Couche + 8, { F + FVector2D(0, -D), F + FVector2D(D, 0), F + FVector2D(0, D), F + FVector2D(-D, 0), F + FVector2D(0, -D) }, Dore, 3.5f);
		}
	}
	if (AN > 0.01f)
	{
		const FString& A = X->NomLieu();
		const FString& B = X->SousNom();
		const FVector2D M = P.Mesure(A, 36.f);
		P.Image(Couche + 1, VCImages::Picto(TEXT("i_ombre")), FVector2D(70 + M.X * 0.5, 966), float(M.X) * 1.7f + 160.f, 190.f, 0.6f * AN);
		P.Ecrire(Couche + 8, A, FVector2D(70 + M.X * 0.5, 948), 36.f, Creme.CopyWithNewOpacity(AN), Ombre.CopyWithNewOpacity(AN * 0.7f));
		P.Trait(Couche + 8, { FVector2D(72, 978), FVector2D(72 + FMath::Max(M.X, 180.0), 978) }, VCCouleur::Laiton.CopyWithNewOpacity(AN), 1.6f);
		if (!B.IsEmpty())
		{
			const FVector2D M2 = P.Mesure(B, 20.f, true);
			P.Ecrire(Couche + 8, B, FVector2D(72 + M2.X * 0.5, 998), 20.f, Creme.CopyWithNewOpacity(AN * 0.9f), Ombre.CopyWithNewOpacity(AN * 0.7f), true);
		}
	}
	return Couche + 10;
}
