// Outils communs aux objectifs.
#pragma once

#include "VCObjectif.h"
#include "VCJeu.h"

namespace VCObj
{
	inline float Dist(FVCJeu& J, const FVector& P) { return FVector::Dist2D(J.PosJoueur(), P); }
	inline FString Metres(float Cm) { return FString::Printf(TEXT("à %d m"), FMath::Max(1, FMath::RoundToInt(Cm / 100.f))); }

	/** Le chemin parcouru par quelqu'un : l'essai le suit (il est forcément praticable). */
	struct FTrace
	{
		TArray<FVector> P;
		void Noter(const FVector& Q) { if (!P.Num() || FVector::Dist2D(Q, P.Last()) > 50.f) { P.Add(Q); } }
		/** Point visé par le joueur pour rester à Ecart cm derrière ; I avance au fil du chemin. */
		bool Derriere(const FVector& Joueur, float Ecart, int32& I, FVector& Vise) const
		{
			float Reste = 0.f;
			int32 Fin = P.Num() - 1;
			while (Fin > 0 && Reste < Ecart) { Reste += FVector::Dist2D(P[Fin], P[Fin - 1]); --Fin; }
			while (I < Fin && (FVector::Dist2D(Joueur, P[I]) < 130.f || FVector::Dist2D(Joueur, P[I + 1]) < FVector::Dist2D(P[I], P[I + 1]))) { ++I; }          // atteint, ou dépassé (en barque, on reste à l'arrière)
			if (I >= Fin || !P.IsValidIndex(I)) { return false; }
			Vise = P[I];
			return true;
		}
	};
}
