#include "VCProgression.h"

#include "HAL/PlatformTime.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Misc/ScopeLock.h"
#include "VCHabillage.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCChargement, Log, All);

namespace
{
	FCriticalSection Verrou;
	const int32 NB_ETAPES = FVCProgression::Fini;
	double Durees[NB_ETAPES] = { 8.0, 30.0, 15.0, 30.0 };      // durées attendues, remplacées par celles du dernier lancement
	double Mesurees[NB_ETAPES] = { 0.0, 0.0, 0.0, 0.0 };
	int32 Courante = 0;
	double DebutEtape = 0.0;
	float Atteinte = 0.f;
	bool bTrajet = false;
	bool bLu = false;
	FString LibelleTrajet;
	double DureeTrajet = 1.0;

	FString Fichier() { return FPaths::ProjectSavedDir() / TEXT("VCChargement.txt"); }

	const TCHAR* const Conseils[] = {
		TEXT("Près d'un banc ou d'une chaise de terrasse, la touche F permet de s'asseoir."),
		TEXT("Les portes de la cathédrale et de la Napoleon House s'ouvrent avec la touche F."),
		TEXT("La touche N fait tomber le soir : les lanternes à gaz s'allument une à une."),
		TEXT("Tourner la molette rapproche ou éloigne la caméra."),
		TEXT("Un double appui sur Maj lance la course."),
	};
}

void FVCProgression::Entrer(int32 E)
{
	FScopeLock L(&Verrou);
	const double T = FPlatformTime::Seconds();
	if (!bLu)
	{
		bLu = true;
		FString Texte;
		TArray<FString> P;
		if (FFileHelper::LoadFileToString(Texte, *Fichier()) && Texte.ParseIntoArray(P, TEXT(" ")) == NB_ETAPES)
		{
			for (int32 i = 0; i < NB_ETAPES; ++i) { Durees[i] = FMath::Clamp(FCString::Atod(*P[i]), 0.5, 600.0); }
		}
	}
	else if (E <= Courante)
	{
		return;
	}
	else
	{
		Mesurees[Courante] = T - DebutEtape;
		UE_LOG(LogVCChargement, Display, TEXT("étape %d finie en %.1f s"), Courante, T - DebutEtape);
	}
	Courante = E;
	DebutEtape = T;
	if (E == Fini && !bTrajet)               // un trajet en jeu ne remplace pas les durées du démarrage
	{
		FString Texte;
		for (int32 i = 0; i < NB_ETAPES; ++i) { Texte += FString::Printf(TEXT("%.2f "), Mesurees[i]); }
		FFileHelper::SaveStringToFile(Texte.TrimEnd(), *Fichier());
	}
}

void FVCProgression::Trajet(const FString& T, float D)
{
	FScopeLock L(&Verrou);
	bTrajet = true;
	LibelleTrajet = T;
	DureeTrajet = FMath::Max(D, 0.5f);
	DebutEtape = FPlatformTime::Seconds();
	Atteinte = 0.f;
	Courante = Facades;
}

float FVCProgression::Fraction()
{
	FScopeLock L(&Verrou);
	const double Passe = FPlatformTime::Seconds() - DebutEtape;
	// dans l'étape : linéaire jusqu'à 85 % de la durée attendue, puis de plus en plus lent, sans jamais atteindre la fin
	auto Part = [](double t, double D) { const double x = t / D; return x < 0.85 ? x : 1.0 - 0.15 * FMath::Exp(-(x - 0.85) / 0.6); };
	double F;
	if (Courante >= Fini) { F = 1.0; }
	else if (bTrajet) { F = Part(Passe, DureeTrajet); }
	else
	{
		double Total = 0.0, Avant = 0.0;
		for (int32 i = 0; i < NB_ETAPES; ++i) { Total += Durees[i]; if (i < Courante) { Avant += Durees[i]; } }
		F = (Avant + Durees[Courante] * Part(Passe, Durees[Courante])) / Total;
	}
	Atteinte = FMath::Max(Atteinte, float(F));
	return Atteinte;
}

FString FVCProgression::Libelle()
{
	FScopeLock L(&Verrou);
	if (bTrajet) { return LibelleTrajet; }
	switch (Courante)
	{
	case Moteur: return TEXT("Préparation du voyage");
	case Quartier: return TEXT("Ouverture du quartier");
	case Rues: return TEXT("Les passants prennent place dans les rues");
	default: return TEXT("Les façades et les lumières se dessinent");
	}
}

void SVCChargement::Construct(const FArguments&)
{
	SetCanTick(false);
	ForceVolatile(true);
	Debut = FPlatformTime::Seconds();
	Affichee = 0.f;
}

int32 SVCChargement::OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&, FSlateWindowElementList& Liste, int32 Couche, const FWidgetStyle&, bool) const
{
	const double T = FPlatformTime::Seconds();
	const float Dt = Dernier > 0.0 ? float(FMath::Min(T - Dernier, 0.25)) : 1.f;
	Dernier = T;
	const float Cible = FVCProgression::Fraction();
	Affichee = Affichee <= 0.f || Cible < Affichee ? Cible : FMath::Lerp(Affichee, Cible, FMath::Min(1.f, Dt * 4.f));

	FVCToile C(G, Liste, Couche, Opacite);
	const float W = C.Largeur(), M = 110.f;
	C.Aplat(0, 0, W, 1080, VCCouleur::Nuit);
	C.Suivante();
	C.Fond(TEXT("fond"), 1.02f + 0.03f * FMath::Sin(float(T - Debut) * 0.05f), FLinearColor(0.62f, 0.62f, 0.62f));
	C.Suivante();
	FLinearColor Clair = VCCouleur::Nuit, Sombre = VCCouleur::Nuit;
	Clair.A = 0.f;
	Sombre.A = 0.96f;
	C.Degrade(0, 480, W, 600, Clair, Sombre);
	C.Suivante();
	C.Frise(0, 118);
	C.Image(TEXT("titre"), M - 12, 640, 620, 188);
	C.Suivante();
	// barre : rail de fer, laiton, fleur de lys portée par une lueur de lanterne
	const float Y = 936.f, LB = W - 2 * M, X1 = M + LB * Affichee;
	const FString Pct = FString::Printf(TEXT("%d %%"), FMath::Min(100, FMath::FloorToInt(Affichee * 100.f + 0.5f)));
	C.Texte(FVCProgression::Libelle(), M, Y - 58, 19, VCCouleur::Creme);
	C.Texte(Pct, W - M, Y - 58, 19, VCCouleur::Creme, 1.f);
	C.Texte(Conseils[int32((T - Debut) / 8.0) % UE_ARRAY_COUNT(Conseils)], M, Y + 36, 14, VCCouleur::Creme.CopyWithNewOpacity(0.72f), 0.f, true);
	C.Suivante(); C.Suivante();
	C.Aplat(M, Y, LB, 6, FLinearColor(0.05f, 0.075f, 0.062f, 0.95f));
	C.Aplat(M, Y + 6, LB, 1, VCCouleur::Laiton.CopyWithNewOpacity(0.35f));
	C.Suivante();
	C.Aplat(M, Y, LB * Affichee, 6, VCCouleur::Laiton);
	C.Aplat(M, Y, LB * Affichee, 2, FLinearColor(1.f, 0.82f, 0.48f));
	C.Suivante();
	const float t = float(T - Debut), Flamme = 0.75f + 0.12f * FMath::Sin(t * 7.3f) * FMath::Sin(t * 3.1f) + 0.08f * FMath::Sin(t * 13.7f);
	C.Image(TEXT("halo"), X1 - 95, Y + 3 - 95, 190, 190, FLinearColor(1, 1, 1, Flamme * 0.8f));
	C.Suivante();
	C.Image(TEXT("fleur"), X1 - 20, Y + 3 - 20, 40, 40);
	return C.GetCouche() + 1;
}
