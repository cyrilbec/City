// Trajets de vol des oiseaux : courbes de Data/oiseaux.json (écrites et vérifiées par unreal/scripts/vols_oiseaux.py : mêmes formules, à changer ensemble),
// vitesse bornée par le virage et le freinage, inclinaison. Tout est en ligne : VCAnimaux (mouettes à squelette) s'en sert sans se lier à VCFoule.
#pragma once

#include "CoreMinimal.h"
#include "Algo/Reverse.h"
#include "Dom/JsonObject.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

/** cm/s et cm/s² : vitesse au plus, au saut, poussée du saut, accélération, freinage, latérale (virage), vitesse de pose. */
struct FVCReglesVol
{
	double VMax = 680.0, V0 = 160.0, Saut = 1400.0, Acc = 480.0, Frein = 380.0, Lateral = 620.0, VFin = 70.0;
};

/** Une courbe échantillonnée à abscisse régulière. */
struct FVCTrajet
{
	TArray<FVector> P;
	TArray<double> V;                               // vitesse permise en chaque point
	double L = 0.0;
	bool bFerme = false;

	void Construit(const TArray<FVector>& Q, const FVCReglesVol& R, double VFin, int32 N, bool bBoucle)
	{
		bFerme = bBoucle;
		TArray<double> S;
		S.Add(0.0);
		for (int32 i = 1; i < Q.Num(); ++i) S.Add(S.Last() + FVector::Dist(Q[i - 1], Q[i]));
		L = FMath::Max(1.0, S.Last());
		P.SetNum(N + 1);
		int32 j = 0;
		for (int32 i = 0; i <= N; ++i)
		{
			const double X = L * i / N;
			while (j < Q.Num() - 2 && S[j + 1] < X) ++j;
			P[i] = FMath::Lerp(Q[j], Q[j + 1], FMath::Clamp((X - S[j]) / FMath::Max(1e-6, S[j + 1] - S[j]), 0.0, 1.0));
		}
		Limites(R, VFin);
	}

	void Limites(const FVCReglesVol& R, double VFin)
	{
		const int32 N = P.Num() - 1;
		V.SetNum(N + 1);
		for (int32 i = 0; i <= N; ++i)
		{
			const int32 k = bFerme ? i : FMath::Clamp(i, 1, N - 1);
			const FVector A = P[(k + N - 1) % N], B = P[k % N], C = P[k == N ? 1 : k + 1];
			const FVector T0 = (B - A).GetSafeNormal(), T1 = (C - B).GetSafeNormal();
			const double K = (T1 - T0).Size() / FMath::Max(1e-3, .5 * (FVector::Dist(A, B) + FVector::Dist(B, C)));
			V[i] = FMath::Min(R.VMax, FMath::Sqrt(R.Lateral / FMath::Max(1e-7, K)));
		}
		if (bFerme) return;
		V[N] = FMath::Min(V[N], VFin);
		for (int32 i = N - 1; i >= 0; --i) V[i] = FMath::Min(V[i], FMath::Sqrt(V[i + 1] * V[i + 1] + 2.0 * R.Frein * L / N));
	}

	/** Demi-tour : la même courbe, dans l'autre sens. */
	void Retourne(const FVCReglesVol& R, double VFin)
	{
		Algo::Reverse(P);
		Limites(R, VFin);
	}

	int32 Indice(double S, double& F) const
	{
		const int32 N = P.Num() - 1;
		if (bFerme) { S = FMath::Fmod(S, L); if (S < 0.0) S += L; }
		const double X = FMath::Clamp(S / L, 0.0, 1.0) * N;
		const int32 i = FMath::Min(N - 1, (int32)X);
		F = X - i;
		return i;
	}
	FVector Point(double S) const { double F; const int32 i = Indice(S, F); return FMath::Lerp(P[i], P[i + 1], F); }
	double Permise(double S) const { double F; const int32 i = Indice(S, F); return FMath::Lerp(V[i], V[i + 1], F); }
	/** Direction lissée sur 60 cm de part et d'autre. */
	FVector Tangente(double S) const
	{
		const double H = 60.0;
		return bFerme ? (Point(S + H) - Point(S - H)).GetSafeNormal() : (Point(FMath::Min(L, S + H)) - Point(FMath::Max(0.0, S - H))).GetSafeNormal();
	}
	/** Virage à plat (1/cm), positif vers la droite (lacet croissant d'Unreal). */
	double Virage(double S) const
	{
		const double H = 90.0;
		const FVector A = Tangente(bFerme ? S - H : FMath::Max(0.0, S - H)), B = Tangente(bFerme ? S + H : FMath::Min(L, S + H));
		const double D = FMath::Atan2(A.X * B.Y - A.Y * B.X, A.X * B.X + A.Y * B.Y);
		return D / (2.0 * H);
	}
	/** Avance d'un pas ; Butee : ne pas aller plus loin que cette abscisse pour l'instant (quelqu'un sur le passage). */
	void Avance(double& S, double& Vit, double Dt, const FVCReglesVol& R, double Butee = 1e12) const
	{
		double But = Permise(S);
		if (Butee < 1e11) But = FMath::Min(But, FMath::Sqrt(2.0 * R.Frein * FMath::Max(0.0, Butee - S)));
		if (But > Vit) Vit = FMath::Min(But, Vit + (Vit < R.V0 ? R.Saut : R.Acc) * Dt);
		else Vit = FMath::Max(But, Vit - 1.35 * R.Frein * Dt);
		S += Vit * Dt;
		if (!bFerme) S = FMath::Min(L, S);
	}
};

namespace VCVol
{
	/** Inclinaison d'un virage équilibré, en degrés, dans le sens de FRotator.Roll (positif : aile droite en bas, virage à droite). */
	inline double Inclinaison(double Vit, double Virage, double Max) { return FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan(Vit * Vit * Virage / 981.0)), -Max, Max); }

	/** Trajet entre deux lieux : voir `trajet` de vols_oiseaux.py. */
	inline TArray<FVector> Lien(const FVector& A, const FVector& B, double Fleche, double Haut, double Rampe)
	{
		constexpr int32 N = 64;
		const FVector2D D(B - A);
		const double Lp = FMath::Max(1.0, D.Size());
		const FVector2D K = FVector2D(A + B) * .5 + FVector2D(-D.Y, D.X) / Lp * Fleche;
		TArray<FVector> Q;
		TArray<double> S;
		for (int32 i = 0; i <= N; ++i)
		{
			const double T = (double)i / N;
			const FVector2D X = FVector2D(A) * ((1 - T) * (1 - T)) + K * (2 * T * (1 - T)) + FVector2D(B) * (T * T);
			S.Add(i ? S.Last() + FVector2D::Distance(X, FVector2D(Q.Last())) : 0.0);
			Q.Add(FVector(X, 0.0));
		}
		for (int32 i = 0; i <= N; ++i) Q[i].Z = A.Z + (B.Z - A.Z) * S[i] / S[N] + Haut * FMath::Sin(HALF_PI * FMath::Min(1.0, FMath::Min(S[i], S[N] - S[i]) / Rampe));
		return Q;
	}

	inline TArray<FVector> Bezier(const FVector& A, const FVector& B, const FVector& C, const FVector& D)
	{
		TArray<FVector> Q;
		for (int32 i = 0; i <= 48; ++i)
		{
			const double T = i / 48.0, U = 1.0 - T;
			Q.Add(A * (U * U * U) + B * (3 * T * U * U) + C * (3 * T * T * U) + D * (T * T * T));
		}
		return Q;
	}

	inline FVector Vecteur(const TArray<TSharedPtr<FJsonValue>>& L) { return L.Num() >= 3 ? FVector(L[0]->AsNumber(), L[1]->AsNumber(), L[2]->AsNumber()) : FVector::ZeroVector; }

	inline FVCReglesVol Regles(const TSharedPtr<FJsonObject>& O, const TCHAR* Genre)
	{
		FVCReglesVol R;
		const TSharedPtr<FJsonObject>* A = nullptr;
		const TSharedPtr<FJsonObject>* B = nullptr;
		if (O.IsValid() && O->TryGetObjectField(TEXT("regles"), A) && (*A)->TryGetObjectField(FString(Genre), B))
		{
			(*B)->TryGetNumberField(TEXT("vmax"), R.VMax); (*B)->TryGetNumberField(TEXT("v0"), R.V0); (*B)->TryGetNumberField(TEXT("saut"), R.Saut);
			(*B)->TryGetNumberField(TEXT("acc"), R.Acc); (*B)->TryGetNumberField(TEXT("frein"), R.Frein); (*B)->TryGetNumberField(TEXT("lateral"), R.Lateral);
			(*B)->TryGetNumberField(TEXT("vfin"), R.VFin);
		}
		return R;
	}

	inline TSharedPtr<FJsonObject> LitDonnees()
	{
		FString Texte;
		TSharedPtr<FJsonObject> O;
		if (!FFileHelper::LoadFileToString(Texte, *FPaths::Combine(FPaths::ProjectDir(), TEXT("Data"), TEXT("oiseaux.json")))) return nullptr;
		if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Texte), O)) return nullptr;
		return O;
	}
}

/** Boucle d'un groupe en vol : ellipse tournée, hauteur en sinus. */
struct FVCBoucle
{
	struct FOiseau { int32 Forme = 0; double Retard = 0.0, Cote = 0.0, Haut = 0.0, Echelle = 1.0, Phase = 0.0; };
	FVCTrajet Tr;
	FVector C = FVector::ZeroVector;
	double A = 1.0, B = 1.0, Ang = 0.0, Dz = 0.0, Ph = 0.0, Sens = 1.0, V = 800.0;
	bool bPigeon = false;
	TArray<FOiseau> Oiseaux;
	TArray<double> SU;                              // abscisse à chaque 1/192e de tour

	FVector Point(double U) const
	{
		const double X = A * FMath::Cos(U), Y = B * FMath::Sin(U) * Sens, Co = FMath::Cos(Ang), Si = FMath::Sin(Ang);
		return C + FVector(X * Co - Y * Si, X * Si + Y * Co, Dz * FMath::Sin(U + Ph));
	}
	double Abscisse(double U) const
	{
		const double X = FMath::Fmod(U / (2.0 * PI), 1.0) * 192.0;
		const int32 i = FMath::Clamp((int32)X, 0, 191);
		return FMath::Lerp(SU[i], SU[i + 1], X - i);
	}
	bool Lit(const TSharedPtr<FJsonObject>& O, const FVCReglesVol& Rp, const FVCReglesVol& Rm)
	{
		const TArray<TSharedPtr<FJsonValue>>* L = nullptr;
		if (!O.IsValid() || !O->TryGetArrayField(TEXT("c"), L)) return false;
		C = VCVol::Vecteur(*L);
		A = O->GetNumberField(TEXT("a")); B = O->GetNumberField(TEXT("b")); Ang = O->GetNumberField(TEXT("ang")); Dz = O->GetNumberField(TEXT("dz"));
		Ph = O->GetNumberField(TEXT("ph")); Sens = O->GetNumberField(TEXT("sens")); V = O->GetNumberField(TEXT("v"));
		bPigeon = O->GetStringField(TEXT("genre")) == TEXT("pigeon");
		if (O->TryGetArrayField(TEXT("oiseaux"), L))
		{
			for (const TSharedPtr<FJsonValue>& W : *L)
			{
				const TArray<TSharedPtr<FJsonValue>>& Q = W->AsArray();
				if (Q.Num() < 6) continue;
				Oiseaux.Add({ (int32)Q[0]->AsNumber(), Q[1]->AsNumber(), Q[2]->AsNumber(), Q[3]->AsNumber(), Q[4]->AsNumber(), Q[5]->AsNumber() });
			}
		}
		TArray<FVector> Q;
		for (int32 i = 0; i <= 192; ++i)
		{
			Q.Add(Point(2.0 * PI * i / 192.0));
			SU.Add(i ? SU.Last() + FVector::Dist(Q[i - 1], Q[i]) : 0.0);
		}
		Tr.Construit(Q, bPigeon ? Rp : Rm, 0.0, 192, true);
		return true;
	}
};
