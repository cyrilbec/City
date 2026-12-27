// Voir VCBras.h.
#include "VCBras.h"
#include "VCNatif.h"

#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "Components/SkeletalMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace
{
	struct FEntree { FVCBrasConsigne C; uint64 Image = 0; };
	TMap<FObjectKey, FEntree> Consignes;                    // fil de jeu seulement
	TSet<FObjectKey> Noeuds;

	/** Bornes « à regarder » du contrôle des animations (jamais écrites d'ici). */
	void LireLimites(float& Pli, float& Pron)
	{
		static float P = 70.f, R = 90.f;
		static bool bLu = false;
		if (!bLu)
		{
			bLu = true;
			FString T;
			TSharedPtr<FJsonObject> O;
			if (FFileHelper::LoadFileToString(T, *(FPaths::ProjectDir() / TEXT("../../data/anim/limites.json")))
				&& FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(T), O) && O.IsValid())
			{
				const TSharedPtr<FJsonObject>* M = nullptr;
				const TSharedPtr<FJsonObject>* X = nullptr;
				if (O->TryGetObjectField(TEXT("mesures"), M))
				{
					if ((*M)->TryGetObjectField(TEXT("poignet_pli"), X)) (*X)->TryGetNumberField(TEXT("alerte"), P);
					if ((*M)->TryGetObjectField(TEXT("pronation"), X)) (*X)->TryGetNumberField(TEXT("alerte"), R);
				}
			}
		}
		Pli = P;
		Pron = R;
	}

	FVector Perp(const FVector& V, const FVector& Axe) { return (V - Axe * FVector::DotProduct(V, Axe)).GetSafeNormal(); }
	double Angle(const FVector& A, const FVector& B) { return FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(A.GetSafeNormal(), B.GetSafeNormal()), -1.0, 1.0))); }

	/** Nom d'os du mannequin et du MetaHuman, sinon du Rocketbox (Bip01, espaces devenues « - » ou « _ » à l'import). */
	int32 Chercher(const FReferenceSkeleton& R, const FString& Ue, const FString& Bip)
	{
		int32 I = R.FindBoneIndex(FName(*Ue));
		if (I != INDEX_NONE) return I;
		for (const TCHAR* Sep : { TEXT(" "), TEXT("-"), TEXT("_") })
		{
			const FString N = (TEXT("Bip01 ") + Bip).Replace(TEXT(" "), Sep);
			I = R.FindBoneIndex(FName(*N));
			if (I != INDEX_NONE) return I;
		}
		return INDEX_NONE;
	}

	// flexion des trois phalanges (degrés) des quatre doigts puis du pouce, et part de l'écart entre les doigts reprise
	struct FForme { float Doigt[3], Pouce[3], Serre; };
	const FForme FORMES[VCBras::NbFormes] = {
		{ { 14, 22, 16 }, { 4, 10, 10 }, 0.35f },       // repos
		{ { 62, 78, 48 }, { 12, 26, 30 }, 0.85f },      // poing
		{ { 42, 80, 58 }, { 8, 14, 14 }, 0.8f },        // anse
		{ { 8, 10, 8 }, { 0, 4, 4 }, 0.7f },            // plat
		{ { 22, 30, 20 }, { 8, 12, 12 }, 0.4f },        // boule
		{ { 42, 38, 24 }, { 20, 24, 16 }, 0.6f },       // pince
	};
}

namespace VCBras
{
	void Poser(const USkeletalMeshComponent* Maillage, const FVCBrasConsigne& C)
	{
		if (!Maillage) return;
		FEntree& E = Consignes.FindOrAdd(FObjectKey(Maillage));
		E.C = C;
		E.Image = GFrameCounter;
		// gardée par rapport au maillage tel qu'il est maintenant : si le personnage avance avant l'animation suivante, les bras avancent avec lui
		const FTransform T = Maillage->GetComponentTransform();
		for (FVCMain& H : E.C.Main)
		{
			H.Paume = T.InverseTransformPosition(H.Paume);
			for (FVector* D : { &H.Doigts, &H.Pouce, &H.Coude, &H.DirBras, &H.DirAvant, &H.Ecart }) *D = T.InverseTransformVectorNoScale(*D);
			if (H.bGene) H.Gene = H.Gene.GetRelativeTransform(T);
		}
	}

	bool ALeNoeud(const USkeletalMeshComponent* Maillage) { return Maillage && Noeuds.Contains(FObjectKey(Maillage)); }

	int32 FormeDe(const FString& Nom)
	{
		static const TCHAR* NOMS[NbFormes] = { TEXT("repos"), TEXT("poing"), TEXT("anse"), TEXT("plat"), TEXT("boule"), TEXT("pince") };
		for (int32 i = 0; i < NbFormes; ++i) if (Nom == NOMS[i]) return i;
		return Repos;
	}

	bool Lire(const USkeletalMeshComponent* Maillage, FVCBrasConsigne& C, float& LimPli, float& LimPron)
	{
		const FEntree* E = Maillage ? Consignes.Find(FObjectKey(Maillage)) : nullptr;
		if (!E || GFrameCounter > E->Image + 2) return false;
		LireLimites(LimPli, LimPron);
		C = E->C;
		return C.Main[0].Poids > 0.001f || C.Main[1].Poids > 0.001f || C.Main[0].PoidsForme > 0.001f || C.Main[1].PoidsForme > 0.001f;
	}

	void Retirer(const USkeletalMeshComponent* Maillage) { if (Maillage) Consignes.Remove(FObjectKey(Maillage)); }

	FQuat Repere(const FVector& Axe, const FVector& Autre) { return FRotationMatrix::MakeFromXY(Axe, Autre).ToQuat(); }

	void AnglesRel(const FVector& DoigtsRel, const FVector& PouceRel, float& Pli, float& Pron)
	{
		// repère du coude : X le long de l'avant-bras ; paume vers le corps (pronation nulle) = pouce vers -Z. 10° : le poignet du repos
		Pli = FMath::Max(0.0, Angle(FVector(1, 0, 0), DoigtsRel) - 10.0);
		const FVector Neutre(0, 0, -1), P = Perp(PouceRel, FVector(1, 0, 0));
		Pron = FMath::RadiansToDegrees(FMath::Atan2(FVector::DotProduct(FVector::CrossProduct(Neutre, P), FVector(1, 0, 0)), FVector::DotProduct(Neutre, P)));
	}

	FVector Charniere(const FVector& Epaule, const FVector& Coude, const FVector& Poignet)
	{
		return FVector::CrossProduct(Coude - (Epaule + Poignet) * 0.5, Poignet - Epaule).GetSafeNormal();
	}
}

void FVCBrasSolveur::Preparer(const FReferenceSkeleton& R)
{
	const int32 N = R.GetNum();
	TArray<FTransform> Ref = R.GetRefBonePose();
	const TArray<FTransform>& Locales = R.GetRefBonePose();
	Parent.SetNum(N);
	for (int32 i = 0; i < N; ++i)
	{
		Parent[i] = R.GetParentIndex(i);
		if (Parent[i] >= 0) Ref[i] = Ref[i] * Ref[Parent[i]];
	}
	static const TCHAR* DOIGT[5] = { TEXT("thumb"), TEXT("index"), TEXT("middle"), TEXT("ring"), TEXT("pinky") };
	for (int32 c = 0; c < 2; ++c)
	{
		FBras& B = Bras[c];
		const float Pivot = B.Pivot, Roule = B.Roule;          // lissés : gardés quand le niveau de détail change
		B = FBras();
		B.Pivot = Pivot;
		B.Roule = Roule;
		const TCHAR* Ue = c ? TEXT("_r") : TEXT("_l");
		const TCHAR* Cote = c ? TEXT("R") : TEXT("L");
		const FString Bip = FString(Cote) + TEXT(" ");
		B.Haut = Chercher(R, FString(TEXT("upperarm")) + Ue, Bip + TEXT("UpperArm"));
		B.Bas = Chercher(R, FString(TEXT("lowerarm")) + Ue, Bip + TEXT("Forearm"));
		B.Main = Chercher(R, FString(TEXT("hand")) + Ue, Bip + TEXT("Hand"));
		const int32 Index = Chercher(R, FString(TEXT("index_01")) + Ue, Bip + TEXT("Finger1"));
		const int32 Petit = Chercher(R, FString(TEXT("pinky_01")) + Ue, Bip + TEXT("Finger4"));
		B.Majeur = Chercher(R, FString(TEXT("middle_01")) + Ue, Bip + TEXT("Finger2"));
		B.bOk = B.Haut >= 0 && B.Bas >= 0 && B.Main >= 0 && B.Majeur >= 0 && Index >= 0 && Petit >= 0;
		if (!B.bOk) continue;
		const FVector PH = Ref[B.Haut].GetLocation(), PL = Ref[B.Bas].GetLocation(), PM = Ref[B.Main].GetLocation();
		B.QHaut = Ref[B.Haut].GetRotation();
		B.QBas = Ref[B.Bas].GetRotation();
		B.QMain = Ref[B.Main].GetRotation();
		B.A0 = (PL - PH).GetSafeNormal();
		B.B0 = (PM - PL).GetSafeNormal();
		B.N0 = FVector::CrossProduct(B.A0, B.B0).GetSafeNormal();                // bras de référence un peu pliés : la charnière s'y lit
		B.Doigts0 = (Ref[B.Majeur].GetLocation() - PM).GetSafeNormal();
		B.Pouce0 = Perp(Ref[Index].GetLocation() - Ref[Petit].GetLocation(), B.B0);
		B.Neutre0 = Perp(FVector::CrossProduct(B.N0, B.B0), B.B0);
		B.Poignet0 = Angle(B.B0, B.Doigts0);
		// la paume au repos : vers le corps ou vers le bas
		FVector Paume = FVector::CrossProduct(Ref[Index].GetLocation() - PM, Ref[Petit].GetLocation() - PM).GetSafeNormal();
		if (c == 1) Paume = -Paume;
		if (FVector::DotProduct(Paume, FVector(-FMath::Sign(PM.X), 0, -1)) < 0.0) Paume = -Paume;
		const FVector VersMajeur = B.Doigts0;
		for (int32 d = 0; d < 5; ++d)
		{
			FDoigt& F = B.Doigts[d];
			for (int32 p = 0; p < 3; ++p)
				F.Os[p] = Chercher(R, FString::Printf(TEXT("%s_0%d"), DOIGT[d], p + 1) + Ue,
					Bip + FString::Printf(TEXT("Finger%d%s"), d, p == 0 ? TEXT("") : (p == 1 ? TEXT("1") : TEXT("2"))));
			F.bOk = F.Os[0] >= 0 && F.Os[1] >= 0 && F.Os[2] >= 0;
			if (!F.bOk) continue;
			for (int32 i = F.Os[2]; i >= 0 && i != B.Main; i = Parent[i]) F.Chaine.Insert(i, 0);
			const FVector Bout = Ref[F.Os[2]].GetLocation() - Ref[F.Os[1]].GetLocation();
			for (int32 p = 0; p < 3; ++p)
			{
				const FVector Dir = (p < 2 ? Ref[F.Os[p + 1]].GetLocation() - Ref[F.Os[p]].GetLocation() : Bout).GetSafeNormal();
				// le pouce se ferme vers la paume et vers l'auriculaire
				const FVector Vers = d == 0 ? (Paume - B.Pouce0 * 0.8).GetSafeNormal() : Paume;
				const FVector Axe = FVector::CrossProduct(Dir, Vers).GetSafeNormal();
				const int32 Pa = Parent[F.Os[p]];
				F.Flexion[p] = Ref[Pa].GetRotation().UnrotateVector(Axe);
				F.Repos[p] = Locales[F.Os[p]].GetRotation();
			}
			const FVector D0 = (Ref[F.Os[1]].GetLocation() - Ref[F.Os[0]].GetLocation()).GetSafeNormal();
			const FVector DP = Perp(D0, Paume), MP = Perp(VersMajeur, Paume);
			const FVector Axe = FVector::CrossProduct(DP, MP);
			F.Ecart = d == 0 || d == 2 ? 0.f : FMath::Acos(FMath::Clamp(FVector::DotProduct(DP, MP), -1.0, 1.0));
			F.Serre = Ref[Parent[F.Os[0]]].GetRotation().UnrotateVector(Axe.GetSafeNormal());
		}
	}
}

void FVCBrasSolveur::Resoudre(int32 c, const FVCMain& H, float Dt, float LimPli, float LimPron, TFunctionRef<FTransform(int32)> Comp,
	TArray<TPair<int32, FTransform>>& Sorties)
{
	FBras& B = Bras[c];
	if (!B.bOk) return;
	const FTransform Tm = Comp(B.Main);
	FTransform Fm = Tm;
	if (H.Poids > 0.001f)
	{
		const FTransform Th = Comp(B.Haut), Tl = Comp(B.Bas);
		const FVector S = Th.GetLocation();
		const double La = FVector::Dist(S, Tl.GetLocation()), Lb = FVector::Dist(Tl.GetLocation(), Tm.GetLocation());
		if (La < 1.0 || Lb < 1.0) return;
		const double Main_ = FVector::Dist(Tm.GetLocation(), Comp(B.Majeur).GetLocation());

		// ---- où va le poignet et de quel côté va le coude : libre (la forme du bras du geste) ou posé sur une prise
		const FVector ELibre = S + H.DirBras.GetSafeNormal() * La;
		const FVector WLibre = ELibre + H.DirAvant.GetSafeNormal() * Lb + H.Ecart;
		const FVector PoleLibre = (ELibre - (S + WLibre) * 0.5).GetSafeNormal();
		const FVector Pole = FMath::Lerp(PoleLibre, H.Coude.GetSafeNormal(), double(H.Tient)).GetSafeNormal();
		const FVector Barre = H.Pouce.GetSafeNormal();

		// ---- la pose pour un coude tourné de Pivot autour de l'axe épaule-poignet, et une prise roulée de Roule autour de sa barre
		struct FEssai { FVector E, Wf; FQuat Haut, Bas, Main; double Exces, Ecart; };
		auto Essayer = [&](double Pivot, double Roule)
		{
			FEssai X;
			const FQuat Qr(Barre, Roule);
			const FVector Doigts = Qr.RotateVector(H.Doigts.GetSafeNormal());
			const FVector WTient = H.Paume - Doigts * Main_;
			const FVector W = FMath::Lerp(WLibre, WTient, double(H.Tient));
			FVector D = W - S;
			const double Len = FMath::Clamp(D.Size(), FMath::Abs(La - Lb) + 0.5, La + Lb - 0.3);
			D = D.GetSafeNormal();
			FVector Cote = Perp(Pole, D);
			if (Cote.IsNearlyZero()) Cote = Perp(Tl.GetLocation() - S, D);
			const double Cos = FMath::Clamp((La * La + Len * Len - Lb * Lb) / (2.0 * La * Len), -1.0, 1.0);
			const double Sin = FMath::Sqrt(1.0 - Cos * Cos);
			const FVector Wf = S + D * Len;
			X.Wf = Wf;
			const FVector Ct = FQuat(D, Pivot).RotateVector(Cote);
			X.E = S + D * (La * Cos) + Ct * (La * Sin);
			const FVector A = (X.E - S).GetSafeNormal(), Bv = (Wf - X.E).GetSafeNormal();
			const FVector N = FVector::CrossProduct(Ct, D).GetSafeNormal();             // charnière : même sens que bras x avant-bras
			X.Haut = VCBras::Repere(A, N) * VCBras::Repere(B.A0, B.N0).Inverse() * B.QHaut;
			const FQuat Avant = VCBras::Repere(Bv, N), Avant0 = VCBras::Repere(B.B0, B.N0);
			X.Bas = Avant * Avant0.Inverse() * B.QBas;
			// la main : ce qu'elle fait dans le geste par rapport au coude, ou tournée comme la prise le demande
			const FQuat Ref = VCBras::Repere(B.Doigts0, B.Pouce0).Inverse() * B.QMain;
			const FQuat Libre = VCBras::Repere(Avant.RotateVector(H.DoigtsRel), Avant.RotateVector(H.PouceRel)) * Ref;
			const FQuat Tient = VCBras::Repere(Doigts, H.Pouce) * Ref;
			X.Main = FQuat::Slerp(Libre, Tient, H.Tient);
			// ---- bornes du poignet
			const FVector Neutre = Perp((Avant * Avant0.Inverse()).RotateVector(B.Neutre0), Bv);
			const FVector Pouce = Perp((X.Main * B.QMain.Inverse()).RotateVector(B.Pouce0), Bv);
			const double Pron = FMath::RadiansToDegrees(FMath::Atan2(FVector::DotProduct(FVector::CrossProduct(Neutre, Pouce), Bv), FVector::DotProduct(Neutre, Pouce)));
			const FVector Dg = (X.Main * B.QMain.Inverse()).RotateVector(B.Doigts0);
			const double Pli = Angle(Bv, Dg) - B.Poignet0;
			X.Ecart = FMath::Abs(FMath::Max(0.0, Pli) - H.PliVoulu) + 0.6 * FMath::Abs(FMath::FindDeltaAngleDegrees(double(H.PronVoulu), Pron));
			X.Exces = FMath::Max(0.0, FMath::Abs(Pron) - LimPron) + FMath::Max(0.0, Pli - LimPli);
			if (FMath::Abs(Pron) > LimPron)
				X.Main = FQuat(Bv, FMath::DegreesToRadians(FMath::Sign(Pron) * LimPron - Pron)) * X.Main;
			const FVector Dg2 = (X.Main * B.QMain.Inverse()).RotateVector(B.Doigts0);
			const double Pli2 = Angle(Bv, Dg2) - B.Poignet0;
			if (Pli2 > LimPli)
				X.Main = FQuat(FVector::CrossProduct(Dg2, Bv).GetSafeNormal(), FMath::DegreesToRadians(Pli2 - LimPli)) * X.Main;
			return X;
		};
		// main posée : le coude se replace (40° au plus) et la poignée roule (50° au plus) pour retrouver le poignet du geste ; libre, la forme
		// du geste est gardée et le coude ne bouge que si le poignet sort de ses bornes
		// ce que l'avant-bras enfonce dans le plein de l'objet tenu (cm, cumulés sur quatre points, l'avant-bras ayant 4 cm de rayon)
		auto Gene = [&H](const FEssai& E)
		{
			if (!H.bGene) return 0.0;
			const FBox Plein(H.GeneMin, H.GeneMax);
			const double Ech = H.Gene.GetScale3D().X;
			double Somme = 0.0;
			for (const double T : { 0.0, 0.25, 0.5, 0.72 })
			{
				const FVector Q = H.Gene.InverseTransformPosition(FMath::Lerp(E.E, E.Wf, T));
				if (Plein.IsInsideOrOn(Q))
				{
					const FVector A = Q - Plein.Min, B_ = Plein.Max - Q;
					Somme += 4.0 + Ech * FMath::Min(FMath::Min3(A.X, A.Y, A.Z), FMath::Min3(B_.X, B_.Y, B_.Z));
				}
				else Somme += FMath::Max(0.0, 4.0 - Ech * FMath::Sqrt(Plein.ComputeSquaredDistanceToPoint(Q)));
			}
			return Somme;
		};
		double VouluP = 0.0, VouluR = 0.0;
		const bool bCherche = H.Tient > 0.05f || Essayer(0.0, 0.0).Exces > 0.5;
		if (bCherche)
		{
			double Mieux = TNumericLimits<double>::Max();
			const int32 Nr = H.bPoignee && H.Tient > 0.05f ? 10 : 0;
			const int32 Np = H.bGene ? 16 : 8;                 // autour d'un objet, le coude peut s'écarter davantage
			for (int32 k = -Np; k <= Np; ++k) for (int32 j = -Nr; j <= Nr; ++j)
			{
				const double P = FMath::DegreesToRadians(5.0 * k), R = FMath::DegreesToRadians(5.0 * j);
				const FEssai E = Essayer(P, R);
				const double Cout = 4.0 * E.Exces + H.Tient * E.Ecart + 1.2 * FMath::Abs(k) + 1.0 * FMath::Abs(j) + H.Tient * 6.0 * Gene(E);
				if (Cout < Mieux) { Mieux = Cout; VouluP = P; VouluR = R; }
			}
		}
		B.Pivot = FMath::FInterpTo(B.Pivot, float(VouluP), Dt, 7.f);
		B.Roule = FMath::FInterpTo(B.Roule, float(VouluR), Dt, 7.f);
		const FEssai X = Essayer(B.Pivot, B.Roule);

		// ---- mélange avec la pose reçue, en local
		const int32 Ip = Parent[B.Haut];
		const FTransform Tp = Ip >= 0 ? Comp(Ip) : FTransform::Identity;
		FTransform Lh = Th.GetRelativeTransform(Tp), Ll = Tl.GetRelativeTransform(Th), Lm = Tm.GetRelativeTransform(Tl);
		FTransform Nh(X.Haut, S, Th.GetScale3D()), Nl(X.Bas, X.E, Tl.GetScale3D()), Nm(X.Main, X.Wf, Tm.GetScale3D());
		const FTransform NLh = Nh.GetRelativeTransform(Tp), NLl = Nl.GetRelativeTransform(Nh), NLm = Nm.GetRelativeTransform(Nl);
		Lh.SetRotation(FQuat::Slerp(Lh.GetRotation(), NLh.GetRotation(), H.Poids));
		Ll.SetRotation(FQuat::Slerp(Ll.GetRotation(), NLl.GetRotation(), H.Poids));
		Lm.SetRotation(FQuat::Slerp(Lm.GetRotation(), NLm.GetRotation(), H.Poids));
		const FTransform Fh = Lh * Tp, Fl = Ll * Fh;
		Fm = Lm * Fl;
		Sorties.Emplace(B.Haut, Fh);
		Sorties.Emplace(B.Bas, Fl);
		Sorties.Emplace(B.Main, Fm);
	}
	if (H.PoidsForme <= 0.001f) return;
	// ---- les doigts : la forme de la prise, posée sur le repos, les doigts resserrés
	const FForme& Forme = FORMES[FMath::Clamp(H.Forme, 0, VCBras::NbFormes - 1)];
	for (int32 d = 0; d < 5; ++d)
	{
		const FDoigt& F = B.Doigts[d];
		if (!F.bOk) continue;
		FTransform Recu = Tm, Neuf = Fm;                        // parent : pose reçue, pose rendue
		for (int32 i : F.Chaine)
		{
			const FTransform Ici = Comp(i);
			FTransform L = Ici.GetRelativeTransform(Recu);
			for (int32 p = 0; p < 3; ++p)
			{
				if (F.Os[p] != i) continue;
				const float Deg = FMath::Lerp(d == 0 ? FORMES[0].Pouce[p] : FORMES[0].Doigt[p], d == 0 ? Forme.Pouce[p] : Forme.Doigt[p], H.Tient)
					* (d == 0 ? 1.f : 1.f + 0.05f * (d - 2));
				FQuat Q = F.Repos[p];
				if (p == 0 && F.Ecart > 0.02f && !F.Serre.IsNearlyZero()) Q = FQuat(F.Serre, F.Ecart * FMath::Lerp(FORMES[0].Serre, Forme.Serre, H.Tient)) * Q;
				Q = FQuat(F.Flexion[p], FMath::DegreesToRadians(Deg)) * Q;
				L.SetRotation(FQuat::Slerp(L.GetRotation(), Q, H.PoidsForme));
			}
			Recu = Ici;
			Neuf = L * Neuf;
			Sorties.Emplace(i, Neuf);
		}
	}
}

void FAnimNode_VCBras::PreUpdate(const UAnimInstance* I)
{
	bConsigne = false;
	const USkeletalMeshComponent* M = I ? I->GetSkelMeshComponent() : nullptr;
	if (!M) return;
	Noeuds.Add(FObjectKey(M));
	bConsigne = VCBras::Lire(M, Consigne, LimPli, LimPron);
}

void FAnimNode_VCBras::UpdateInternal(const FAnimationUpdateContext& Contexte)
{
	FAnimNode_SkeletalControlBase::UpdateInternal(Contexte);
	Dt = Contexte.GetDeltaTime();
}

namespace
{
	/** Inclinaison vers l'avant (degrés depuis la verticale) d'un segment, les personnages regardant +Y. */
	float Incline(const FVector& De, const FVector& A) { return float(FMath::RadiansToDegrees(FMath::Atan2(A.Y - De.Y, A.Z - De.Z))); }
}

void FAnimNode_VCBras::InitializeBoneReferences(const FBoneContainer& Requis)
{
	const FReferenceSkeleton& R = Requis.GetReferenceSkeleton();
	Solveur.Preparer(R);
	static const TCHAR* NOMS[6] = { TEXT("pelvis"), TEXT("spine_03"), TEXT("spine_04"), TEXT("spine_05"), TEXT("neck_01"), TEXT("head") };
	for (int32 i = 0; i < 6; ++i) Dos[i] = R.FindBoneIndex(NOMS[i]);
	if (Dos[0] < 0 || Dos[1] < 0 || Dos[4] < 0) return;
	auto Repos = [&R](int32 I) { FTransform T = R.GetRefBonePose()[I]; for (I = R.GetParentIndex(I); I >= 0; I = R.GetParentIndex(I)) T = T * R.GetRefBonePose()[I]; return T.GetLocation(); };
	Bas0 = Incline(Repos(Dos[0]), Repos(Dos[1]));
	Courbe0 = Incline(Repos(Dos[1]), Repos(Dos[4])) - Bas0;
}

bool FAnimNode_VCBras::IsValidToEvaluate(const USkeleton* Squelette, const FBoneContainer& Requis)
{
	static const bool bCourbe = FParse::Param(FCommandLine::Get(), TEXT("VCTenueAvant"));
	const bool bDos = !bCourbe && Dos[0] >= 0 && Dos[1] >= 0 && Dos[2] >= 0 && Dos[3] >= 0 && Dos[4] >= 0 && Dos[5] >= 0;
	return bDos || (bConsigne && (Solveur.Bras[0].bOk || Solveur.Bras[1].bOk));
}

void FAnimNode_VCBras::EvaluateSkeletalControl_AnyThread(FComponentSpacePoseContext& Sortie, TArray<FBoneTransform>& Os)
{
	const FBoneContainer& Requis = Sortie.Pose.GetPose().GetBoneContainer();
	auto Compact = [&Requis](int32 I) { return Requis.MakeCompactPoseIndex(FMeshPoseBoneIndex(I)); };
	if (Consigne.Natif)
	{
		// comparaison (VCNatif) : pose entière en espace composant, les os absents de ce niveau de détail à leur repos
		const FReferenceSkeleton& R = Requis.GetReferenceSkeleton();
		TArray<FTransform> Pose;
		Pose.SetNum(R.GetNum());
		for (int32 i = 0; i < R.GetNum(); ++i)
		{
			const FCompactPoseBoneIndex I = Compact(i);
			const int32 Pa = R.GetParentIndex(i);
			Pose[i] = I != INDEX_NONE ? Sortie.Pose.GetComponentSpaceTransform(I) : R.GetRefBonePose()[i] * (Pa >= 0 ? Pose[Pa] : FTransform::Identity);
		}
		TArray<int32> Changes;
		Consigne.Natif->Tenir(Consigne, Pose, Changes);
		for (int32 i : Changes)
			if (const FCompactPoseBoneIndex I = Compact(i); I != INDEX_NONE) Os.Emplace(I, Pose[i]);
		return;
	}
	auto Recu = [&Sortie, &Compact](int32 I)
	{
		const FCompactPoseBoneIndex K = Compact(I);
		return K != INDEX_NONE ? Sortie.Pose.GetComponentSpaceTransform(K) : FTransform::Identity;
	};
	TArray<TPair<int32, FTransform>> Sorties;
	// ---- la tenue : la locomotion reportée sur un MetaHuman lui arrondit le haut du dos (le mannequin a le dos plat, lui non) : au-delà de
	// 8° de plus qu'au repos, le haut se redresse, sauf buste très penché (le geste le veut). La tête garde son regard.
	TMap<int32, FTransform> Change;
	const FReferenceSkeleton& Sq = Requis.GetReferenceSkeleton();
	TFunction<FTransform(int32)> Comp = [&](int32 I) -> FTransform
	{
		if (const FTransform* T = Change.Find(I)) return *T;
		const int32 Pa = Sq.GetParentIndex(I);
		if (!Change.Num() || Pa < 0 || I < Dos[1]) return Recu(I);
		const FTransform T = Recu(I).GetRelativeTransform(Recu(Pa)) * Comp(Pa);
		return Change.Add(I, T);
	};
	static const bool bCourbe = FParse::Param(FCommandLine::Get(), TEXT("VCTenueAvant"));
	if (!bCourbe && Dos[5] >= 0 && Compact(Dos[1]) != INDEX_NONE && Compact(Dos[5]) != INDEX_NONE)
	{
		const float Bas = Incline(Recu(Dos[0]).GetLocation(), Recu(Dos[1]).GetLocation());
		const float Trop = Incline(Recu(Dos[1]).GetLocation(), Recu(Dos[4]).GetLocation()) - Bas - Courbe0;
		const float Voulu = FMath::Clamp(Trop - 8.f, 0.f, 16.f) * (1.f - FMath::SmoothStep(15.f, 35.f, FMath::Abs(Bas - Bas0)));
		Redresse = FMath::FInterpTo(Redresse, Voulu, Dt, 5.f);
		if (Redresse > 0.3f)
		{
			auto Tourner = [&](int32 I, float Deg)
			{
				const int32 Pa = Sq.GetParentIndex(I);
				FTransform T = Recu(I).GetRelativeTransform(Recu(Pa)) * (Change.Contains(Pa) ? Change[Pa] : Recu(Pa));
				T.SetRotation(FQuat(FVector(1, 0, 0), FMath::DegreesToRadians(Deg)) * T.GetRotation());
				Change.Add(I, T);
			};
			for (int32 i = 1; i <= 3; ++i) Tourner(Dos[i], Redresse * 0.5f);
			Tourner(Dos[4], -Redresse * 0.75f);
			FTransform Tete = Comp(Dos[5]);
			Tete.SetRotation(Recu(Dos[5]).GetRotation());
			Change.Add(Dos[5], Tete);
			for (int32 i = 1; i < 6; ++i) Sorties.Emplace(Dos[i], Change[Dos[i]]);
			// les bras pendent comme avant (sans cela le buste relevé les balancerait devant le corps) ; l'épaule, elle, recule avec le buste
			for (const FVCBrasSolveur::FBras& Br : Solveur.Bras)
				if (Br.bOk && Compact(Br.Haut) != INDEX_NONE)
				{
					FTransform T = Comp(Br.Haut);
					T.SetRotation(Recu(Br.Haut).GetRotation());
					Change.Add(Br.Haut, T);
					Sorties.Emplace(Br.Haut, T);
				}
		}
	}
	for (int32 c = 0; c < 2 && bConsigne; ++c)
	{
		const FVCBrasSolveur::FBras& B = Solveur.Bras[c];
		if (B.bOk && Compact(B.Haut) != INDEX_NONE && Compact(B.Bas) != INDEX_NONE && Compact(B.Main) != INDEX_NONE && Compact(B.Majeur) != INDEX_NONE)
			Solveur.Resoudre(c, Consigne.Main[c], Dt, LimPli, LimPron, Comp, Sorties);
	}
	// un os une seule fois : ce que la main calcule l'emporte sur la tenue
	TMap<int32, FTransform> Rendus;
	for (const TPair<int32, FTransform>& P : Sorties) Rendus.Add(P.Key, P.Value);
	for (const TPair<int32, FTransform>& P : Rendus)
		if (const FCompactPoseBoneIndex K = Compact(P.Key); K != INDEX_NONE) Os.Add(FBoneTransform(K, P.Value));
	Os.Sort(FCompareBoneTransformIndex());
}
