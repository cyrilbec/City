// Petites fonctions partagées par les fichiers de VCSons.
#pragma once

#include "CoreMinimal.h"
#include "Dom/JsonObject.h"
#include "HAL/IConsoleManager.h"

DECLARE_LOG_CATEGORY_EXTERN(LogVCSons, Log, All);

extern TAutoConsoleVariable<float> CVarSonsPluie, CVarSonsRayons;
extern TAutoConsoleVariable<int32> CVarSonsOccultation, CVarSonsEspaces, CVarSonsCasque, CVarSonsEvenements, CVarSonsVivant, CVarSonsPas, CVarSonsPassants, CVarSonsJournal, CVarSonsTalons;

namespace VCSons
{
	inline bool DansHeures(float H, const FVector2D& I)
	{
		return I.X <= I.Y ? (H >= I.X && H <= I.Y) : (H >= I.X || H <= I.Y);
	}

	/** Mètres du plan (y vers le nord) -> centimètres d'Unreal. */
	inline FVector Ue(double X, double Y, double Z) { return FVector(100 * X, -100 * Y, 100 * Z); }
	inline FVector2D Plan(const FVector& P) { return FVector2D(P.X / 100.0, -P.Y / 100.0); }

	inline float Lin(float Db) { return FMath::Pow(10.f, Db / 20.f); }

	/** Interpolation géométrique : les fréquences s'entendent en octaves. */
	inline float MelangeHz(float A, float B, float T) { return A * FMath::Pow(B / A, FMath::Clamp(T, 0.f, 1.f)); }

	inline double Nombre(const TSharedPtr<FJsonObject>& O, const TCHAR* Nom, double Defaut)
	{
		double V;
		return O->TryGetNumberField(Nom, V) ? V : Defaut;
	}

	inline FString Texte(const TSharedPtr<FJsonObject>& O, const TCHAR* Nom)
	{
		FString V;
		O->TryGetStringField(Nom, V);
		return V;
	}

	inline TArray<double> Nombres(const TSharedPtr<FJsonObject>& O, const TCHAR* Nom)
	{
		TArray<double> R;
		const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
		double V;
		if (O->TryGetArrayField(Nom, A)) for (const TSharedPtr<FJsonValue>& E : *A) if (E.IsValid() && E->TryGetNumber(V)) R.Add(V);
		return R;
	}

	inline bool Paire(const TSharedPtr<FJsonObject>& O, const TCHAR* Nom, FVector2D& R)
	{
		const TArray<double> A = Nombres(O, Nom);
		if (A.Num() < 2) return false;
		R = FVector2D(A[0], A[1]);
		return true;
	}

	/** Liste de listes de nombres : points, plages d'heures, courbes. */
	inline TArray<TArray<double>> Lignes(const TSharedPtr<FJsonObject>& O, const TCHAR* Nom)
	{
		TArray<TArray<double>> R;
		const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
		const TArray<TSharedPtr<FJsonValue>>* B;
		double V;
		if (O->TryGetArrayField(Nom, A))
		{
			for (const TSharedPtr<FJsonValue>& E : *A)
			{
				if (!E.IsValid() || !E->TryGetArray(B)) continue;
				TArray<double>& L = R.AddDefaulted_GetRef();
				for (const TSharedPtr<FJsonValue>& N : *B) if (N.IsValid() && N->TryGetNumber(V)) L.Add(V);
			}
		}
		return R;
	}

	inline TArray<FVector2D> Points(const TSharedPtr<FJsonObject>& O, const TCHAR* Nom)
	{
		TArray<FVector2D> R;
		for (const TArray<double>& P : Lignes(O, Nom)) if (P.Num() >= 2) R.Add(FVector2D(P[0], P[1]));
		return R;
	}

	inline double DistSegment(const FVector2D& P, const FVector2D& A, const FVector2D& B)
	{
		const FVector2D D = B - A;
		const double T = FMath::Clamp(FVector2D::DotProduct(P - A, D) / FMath::Max(D.SizeSquared(), 1e-6), 0.0, 1.0);
		return FVector2D::Distance(P, A + D * T);
	}

	inline bool DansPolygone(const FVector2D& P, const TArray<FVector2D>& Q)
	{
		bool In = false;
		for (int32 I = 0, J = Q.Num() - 1; I < Q.Num(); J = I++)
		{
			if ((Q[I].Y > P.Y) != (Q[J].Y > P.Y) && P.X < (Q[J].X - Q[I].X) * (P.Y - Q[I].Y) / (Q[J].Y - Q[I].Y) + Q[I].X) In = !In;
		}
		return In;
	}
}
