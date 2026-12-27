// Voir VCBras.h.
#include "VCBras.h"

#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "Components/SkeletalMeshComponent.h"
#include "Dom/JsonObject.h"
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
	FName Chercher(const FReferenceSkeleton& R, const FString& Ue, const FString& Bip)
	{
		if (R.FindBoneIndex(FName(*Ue)) != INDEX_NONE) return FName(*Ue);
		for (const TCHAR* Sep : { TEXT(" "), TEXT("-"), TEXT("_") })
		{
			const FString N = (TEXT("Bip01 ") + Bip).Replace(TEXT(" "), Sep);
			if (R.FindBoneIndex(FName(*N)) != INDEX_NONE) return FName(*N);
		}
		return NAME_None;
	}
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
		}
	}

	bool ALeNoeud(const USkeletalMeshComponent* Maillage) { return Maillage && Noeuds.Contains(FObjectKey(Maillage)); }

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

void FAnimNode_VCBras::PreUpdate(const UAnimInstance* I)
{
	bConsigne = false;
	const USkeletalMeshComponent* M = I ? I->GetSkelMeshComponent() : nullptr;
	if (!M) return;
	Noeuds.Add(FObjectKey(M));
	const FEntree* E = Consignes.Find(FObjectKey(M));
	if (!E || GFrameCounter > E->Image + 2) return;
	LireLimites(LimPli, LimPron);
	Consigne = E->C;                            // déjà dans le repère du composant
	bConsigne = Consigne.Main[0].Poids > 0.001f || Consigne.Main[1].Poids > 0.001f;
}

void FAnimNode_VCBras::UpdateInternal(const FAnimationUpdateContext& Contexte)
{
	FAnimNode_SkeletalControlBase::UpdateInternal(Contexte);
	Dt = Contexte.GetDeltaTime();
}

void FAnimNode_VCBras::InitializeBoneReferences(const FBoneContainer& Requis)
{
	const FReferenceSkeleton& R = Requis.GetReferenceSkeleton();
	const TArray<FTransform>& Locales = R.GetRefBonePose();
	auto Repos = [&](int32 I)
	{
		FTransform T = Locales[I];
		for (I = R.GetParentIndex(I); I != INDEX_NONE; I = R.GetParentIndex(I)) T = T * Locales[I];
		return T;
	};
	for (int32 c = 0; c < 2; ++c)
	{
		FBras& B = Bras[c];
		const TCHAR* Ue = c ? TEXT("_r") : TEXT("_l");
		const TCHAR* Bip = c ? TEXT("R ") : TEXT("L ");
		B.bOk = true;
		auto Os = [&](FBoneReference& Ref, const TCHAR* NomUe, const TCHAR* NomBip, FTransform& T)
		{
			Ref.BoneName = Chercher(R, FString(NomUe) + Ue, FString(Bip) + NomBip);
			Ref.Initialize(Requis);
			const int32 I = R.FindBoneIndex(Ref.BoneName);
			if (I == INDEX_NONE || !Ref.IsValidToEvaluate(Requis)) B.bOk = false;
			else T = Repos(I);
		};
		FTransform H, L, M, Ix, Mj, P;
		Os(B.Haut, TEXT("upperarm"), TEXT("UpperArm"), H);
		Os(B.Bas, TEXT("lowerarm"), TEXT("Forearm"), L);
		Os(B.Main, TEXT("hand"), TEXT("Hand"), M);
		Os(B.Index, TEXT("index_01"), TEXT("Finger1"), Ix);
		Os(B.Majeur, TEXT("middle_01"), TEXT("Finger2"), Mj);
		Os(B.Petit, TEXT("pinky_01"), TEXT("Finger4"), P);
		if (!B.bOk) continue;
		B.QHaut = H.GetRotation();
		B.QBas = L.GetRotation();
		B.QMain = M.GetRotation();
		B.A0 = (L.GetLocation() - H.GetLocation()).GetSafeNormal();
		B.B0 = (M.GetLocation() - L.GetLocation()).GetSafeNormal();
		B.N0 = FVector::CrossProduct(B.A0, B.B0).GetSafeNormal();            // bras de référence un peu pliés : la charnière s'y lit
		B.Doigts0 = (Mj.GetLocation() - M.GetLocation()).GetSafeNormal();
		B.Pouce0 = Perp(Ix.GetLocation() - P.GetLocation(), B.B0);
		B.Neutre0 = Perp(FVector::CrossProduct(B.N0, B.B0), B.B0);
		B.Poignet0 = Angle(B.B0, B.Doigts0);
	}
}

bool FAnimNode_VCBras::IsValidToEvaluate(const USkeleton* Squelette, const FBoneContainer& Requis)
{
	return bConsigne && (Bras[0].bOk || Bras[1].bOk);
}

void FAnimNode_VCBras::EvaluateSkeletalControl_AnyThread(FComponentSpacePoseContext& Sortie, TArray<FBoneTransform>& Os)
{
	const FBoneContainer& Requis = Sortie.Pose.GetPose().GetBoneContainer();
	for (int32 c = 0; c < 2; ++c)
	{
		FBras& B = Bras[c];
		const FVCMain& H = Consigne.Main[c];
		if (!B.bOk || H.Poids <= 0.001f) continue;
		const FCompactPoseBoneIndex Ih = B.Haut.GetCompactPoseIndex(Requis), Il = B.Bas.GetCompactPoseIndex(Requis), Im = B.Main.GetCompactPoseIndex(Requis);
		const FTransform Th = Sortie.Pose.GetComponentSpaceTransform(Ih), Tl = Sortie.Pose.GetComponentSpaceTransform(Il), Tm = Sortie.Pose.GetComponentSpaceTransform(Im);
		const FVector S = Th.GetLocation();
		const double La = FVector::Dist(S, Tl.GetLocation()), Lb = FVector::Dist(Tl.GetLocation(), Tm.GetLocation());
		if (La < 1.0 || Lb < 1.0) continue;
		const double Main_ = FVector::Dist(Tm.GetLocation(), Sortie.Pose.GetComponentSpaceTransform(B.Majeur.GetCompactPoseIndex(Requis)).GetLocation());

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
		double VouluP = 0.0, VouluR = 0.0;
		const bool bCherche = H.Tient > 0.05f || Essayer(0.0, 0.0).Exces > 0.5;
		if (bCherche)
		{
			double Mieux = TNumericLimits<double>::Max();
			const int32 Nr = H.bPoignee && H.Tient > 0.05f ? 10 : 0;
			for (int32 k = -8; k <= 8; ++k) for (int32 j = -Nr; j <= Nr; ++j)
			{
				const double P = FMath::DegreesToRadians(5.0 * k), R = FMath::DegreesToRadians(5.0 * j);
				const FEssai E = Essayer(P, R);
				const double Cout = 4.0 * E.Exces + H.Tient * E.Ecart + 1.2 * FMath::Abs(k) + 1.0 * FMath::Abs(j);
				if (Cout < Mieux) { Mieux = Cout; VouluP = P; VouluR = R; }
			}
		}
		B.Pivot = FMath::FInterpTo(B.Pivot, float(VouluP), Dt, 7.f);
		B.Roule = FMath::FInterpTo(B.Roule, float(VouluR), Dt, 7.f);
		const FEssai X = Essayer(B.Pivot, B.Roule);

		// ---- mélange avec la pose reçue, en local
		const FCompactPoseBoneIndex Ip = Requis.GetParentBoneIndex(Ih);
		const FTransform Tp = Ip != INDEX_NONE ? Sortie.Pose.GetComponentSpaceTransform(Ip) : FTransform::Identity;
		FTransform Lh = Th.GetRelativeTransform(Tp), Ll = Tl.GetRelativeTransform(Th), Lm = Tm.GetRelativeTransform(Tl);
		FTransform Nh(X.Haut, S, Th.GetScale3D()), Nl(X.Bas, X.E, Tl.GetScale3D()), Nm(X.Main, X.Wf, Tm.GetScale3D());
		const FTransform NLh = Nh.GetRelativeTransform(Tp), NLl = Nl.GetRelativeTransform(Nh), NLm = Nm.GetRelativeTransform(Nl);
		Lh.SetRotation(FQuat::Slerp(Lh.GetRotation(), NLh.GetRotation(), H.Poids));
		Ll.SetRotation(FQuat::Slerp(Ll.GetRotation(), NLl.GetRotation(), H.Poids));
		Lm.SetRotation(FQuat::Slerp(Lm.GetRotation(), NLm.GetRotation(), H.Poids));
		const FTransform Fh = Lh * Tp, Fl = Ll * Fh, Fm = Lm * Fl;
		Os.Add(FBoneTransform(Ih, Fh));
		Os.Add(FBoneTransform(Il, Fl));
		Os.Add(FBoneTransform(Im, Fm));
	}
	Os.Sort(FCompareBoneTransformIndex());
}
