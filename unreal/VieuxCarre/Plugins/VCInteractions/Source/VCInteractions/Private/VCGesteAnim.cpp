// Voir VCGesteAnim.h.
#include "VCGesteAnim.h"
#include "VCBras.h"
#include "VCNatif.h"
#include "VCCorps.h"

#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimationPoseData.h"
#include "AnimationRuntime.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "ReferenceSkeleton.h"

namespace
{
	enum EOs { Bassin, Dos0, Dos1, Dos2, Cou, Tete, BrasG, AvantG, MainG, BrasD, AvantD, MainD, CuisseG, TibiaG, PiedG, CuisseD, TibiaD, PiedD,
		ClavG, ClavD, OrteilG, OrteilD, NbOs };
	const TCHAR* UE5[NbOs] = { TEXT("pelvis"), TEXT("spine_01"), TEXT("spine_03"), TEXT("spine_05"), TEXT("neck_01"), TEXT("head"),
		TEXT("upperarm_l"), TEXT("lowerarm_l"), TEXT("hand_l"), TEXT("upperarm_r"), TEXT("lowerarm_r"), TEXT("hand_r"),
		TEXT("thigh_l"), TEXT("calf_l"), TEXT("foot_l"), TEXT("thigh_r"), TEXT("calf_r"), TEXT("foot_r"), TEXT("clavicle_l"), TEXT("clavicle_r"), TEXT("ball_l"), TEXT("ball_r") };
	const TCHAR* BIP[NbOs] = { TEXT("Pelvis"), TEXT("Spine"), TEXT("Spine1"), TEXT("Spine2"), TEXT("Neck"), TEXT("Head"),
		TEXT("L UpperArm"), TEXT("L Forearm"), TEXT("L Hand"), TEXT("R UpperArm"), TEXT("R Forearm"), TEXT("R Hand"),
		TEXT("L Thigh"), TEXT("L Calf"), TEXT("L Foot"), TEXT("R Thigh"), TEXT("R Calf"), TEXT("R Foot"), TEXT("L Clavicle"), TEXT("R Clavicle"), TEXT("L Toe0"), TEXT("R Toe0") };
	/** Os suivant de la chaîne (direction de l'os) ; -1 : pas de correction d'axe. */
	const int32 SUIVANT[NbOs] = { -1, Dos1, Dos2, Cou, Tete, -1, AvantG, MainG, -1, AvantD, MainD, -1, TibiaG, PiedG, OrteilG, TibiaD, PiedD, OrteilD, BrasG, BrasD, -1, -1 };
	// cinq doigts, trois phalanges, deux mains
	const TCHAR* DOIGT_UE[5] = { TEXT("thumb"), TEXT("index"), TEXT("middle"), TEXT("ring"), TEXT("pinky") };

	int32 Trouver(const FReferenceSkeleton& R, const TCHAR* UE, const TCHAR* Bip)
	{
		int32 I = R.FindBoneIndex(UE);
		if (I != INDEX_NONE) return I;
		for (const TCHAR* Sep : { TEXT(" "), TEXT("-"), TEXT("_") })
		{
			const FString N = (FString(TEXT("Bip01 ")) + Bip).Replace(TEXT(" "), Sep);
			I = R.FindBoneIndex(*N);
			if (I != INDEX_NONE) return I;
		}
		return INDEX_NONE;
	}

	struct FCarte
	{
		int32 Os[NbOs];
		int32 Doigt[2][5][3];
		TArray<FTransform> Ref;               // pose de référence, espace composant
		TArray<int32> Parent;
		bool bOk = false;

		void Lire(const FReferenceSkeleton& R)
		{
			const int32 N = R.GetNum();
			Parent.SetNum(N);
			Ref = R.GetRefBonePose();
			for (int32 i = 0; i < N; ++i)
			{
				Parent[i] = R.GetParentIndex(i);
				if (Parent[i] >= 0) Ref[i] = Ref[i] * Ref[Parent[i]];
			}
			for (int32 k = 0; k < NbOs; ++k) Os[k] = Trouver(R, UE5[k], BIP[k]);
			for (int32 c = 0; c < 2; ++c) for (int32 d = 0; d < 5; ++d) for (int32 p = 0; p < 3; ++p)
			{
				const FString Ue = FString::Printf(TEXT("%s_0%d_%s"), DOIGT_UE[d], p + 1, c ? TEXT("r") : TEXT("l"));
				const FString Bi = FString::Printf(TEXT("%s Finger%d%s"), c ? TEXT("R") : TEXT("L"), d, p == 0 ? TEXT("") : (p == 1 ? TEXT("1") : TEXT("2")));
				Doigt[c][d][p] = Trouver(R, *Ue, *Bi);
			}
			bOk = Os[Bassin] >= 0 && Os[Tete] >= 0 && Os[MainD] >= 0 && Os[PiedD] >= 0;
		}
	};
}

struct FVCGesteProxy : public FAnimInstanceProxy
{
	explicit FVCGesteProxy(UAnimInstance* I) : FAnimInstanceProxy(I) {}

	UAnimSequence* A0 = nullptr;
	UAnimSequence* A1 = nullptr;
	float T0 = 0.f, T1 = 0.f, P = 1.f, PR = 0.f;
	FVCGeste G;
	FCarte Carte, CarteSrc;
	const USkeletalMesh* Lu = nullptr;
	const USkeletalMesh* LuSrc = nullptr;
	TArray<FTransform> Src;
	TSharedPtr<FVCNatif> Natif;                // comparaison : report par l'IK Retargeter
	// bras et doigts posés d'après une consigne (VCBras), comme le nœud d'ABP_Camille : passants du système générique
	FVCBrasSolveur Bras;
	const USkeletalMesh* BrasLu = nullptr;
	FVCBrasConsigne Consigne;
	bool bConsigne = false;
	float LimPli = 70.f, LimPron = 90.f, Pas = 0.f;

	// pose de travail : locale et composant, indices du squelette du maillage
	TArray<FTransform> L, C;
	TArray<int32> Ordre;

	virtual void PreUpdate(UAnimInstance* I, float Dt) override
	{
		FAnimInstanceProxy::PreUpdate(I, Dt);
		const UVCGesteAnim* A = CastChecked<UVCGesteAnim>(I);
		A0 = A->S0; A1 = A->S1; T0 = A->T0; T1 = A->T1; P = FMath::SmoothStep(0.f, 1.f, A->Melange);
		G = A->G;
		const USkeletalMeshComponent* Moi = A->GetSkelMeshComponent();
		if (Moi && Moi->GetSkeletalMeshAsset() != Lu)
		{
			Lu = Moi->GetSkeletalMeshAsset();
			if (Lu) Carte.Lire(Lu->GetRefSkeleton());
		}
		Pas = Dt;
		bConsigne = VCBras::Lire(Moi, Consigne, LimPli, LimPron);
		if (bConsigne && Lu && BrasLu != Lu)
		{
			BrasLu = Lu;
			Bras.Preparer(Lu->GetRefSkeleton());
		}
		Natif = A->Natif;
		PR = 0.f;
		if (const USkeletalMeshComponent* S = A->Source.Get(); S && S->GetSkeletalMeshAsset() && A->PoidsReport > 0.f)
		{
			if (S->GetSkeletalMeshAsset() != LuSrc)
			{
				LuSrc = S->GetSkeletalMeshAsset();
				CarteSrc.Lire(LuSrc->GetRefSkeleton());
			}
			Src = S->GetComponentSpaceTransforms();
			if (Src.Num() == CarteSrc.Ref.Num() && CarteSrc.bOk) PR = A->PoidsReport;
		}
	}

	void Composer(int32 Depuis = 0)
	{
		for (int32 i = Depuis; i < L.Num(); ++i) C[i] = Carte.Parent[i] < 0 ? L[i] : L[i] * C[Carte.Parent[i]];
	}

	/** Tourne un os (repère composant) sans toucher ses voisins ; ses enfants suivent. */
	void Tourner(int32 I, const FQuat& D)
	{
		if (I < 0) return;
		const int32 Pa = Carte.Parent[I];
		const FQuat Qp = Pa < 0 ? FQuat::Identity : C[Pa].GetRotation();
		FQuat Q = Qp.Inverse() * D * C[I].GetRotation();
		Q.Normalize();
		L[I].SetRotation(Q);
		Composer(I);
	}
	void Orienter(int32 I, const FQuat& Voulu) { if (I >= 0) Tourner(I, Voulu * C[I].GetRotation().Inverse()); }
	FVector Pos(int32 I) const { return C[I].GetLocation(); }

	/** Cinématique inverse à deux os : Racine -> Milieu -> Bout vers Cible, le milieu du côté de Pole. */
	void Atteindre(int32 Ra, int32 Mi, int32 Bo, const FVector& Cible, const FVector& Pole, float Poids)
	{
		if (Ra < 0 || Mi < 0 || Bo < 0 || Poids <= 0.001f) return;
		const FVector A = Pos(Ra), B = Pos(Mi), E = Pos(Bo);
		const double L1 = FVector::Dist(A, B), L2 = FVector::Dist(B, E);
		if (L1 < 1.0 || L2 < 1.0) return;
		const FVector T = FMath::Lerp(E, Cible, double(Poids));
		FVector D = T - A;
		const double Len = FMath::Clamp(D.Size(), FMath::Abs(L1 - L2) + 0.5, L1 + L2 - 0.3);
		D = D.GetSafeNormal();
		FVector Cote = Pole - D * FVector::DotProduct(Pole, D);
		if (!Cote.Normalize()) Cote = FVector(1, 0, 0);
		// le coude garde la place de l'animation quand le poids est faible
		FVector Ancien = (B - A) - D * FVector::DotProduct(B - A, D);
		if (Ancien.Normalize()) Cote = FMath::Lerp(Ancien, Cote, double(Poids)).GetSafeNormal();
		const double Cos = FMath::Clamp((L1 * L1 + Len * Len - L2 * L2) / (2.0 * L1 * Len), -1.0, 1.0);
		const FVector M = A + D * (L1 * Cos) + Cote * (L1 * FMath::Sqrt(1.0 - Cos * Cos));
		Tourner(Ra, FQuat::FindBetweenVectors(B - A, M - A));
		const FVector F = A + D * Len;
		Tourner(Mi, FQuat::FindBetweenVectors(Pos(Bo) - Pos(Mi), F - Pos(Mi)));
	}

	/** Axes de la main dans son propre repère : doigts et paume (calculés sur la pose de référence). */
	bool AxesMain(int32 Cote, FVector& Doigts, FVector& Paume) const
	{
		const int32 M = Carte.Os[Cote ? MainD : MainG], Maj = Carte.Doigt[Cote][2][0], Ind = Carte.Doigt[Cote][1][0], Aur = Carte.Doigt[Cote][4][0];
		if (M < 0 || Maj < 0 || Ind < 0 || Aur < 0) return false;
		const FVector O = Carte.Ref[M].GetLocation();
		const FVector F = (Carte.Ref[Maj].GetLocation() - O).GetSafeNormal();
		FVector N = FVector::CrossProduct(Carte.Ref[Ind].GetLocation() - O, Carte.Ref[Aur].GetLocation() - O).GetSafeNormal();
		if (Cote == 1) N = -N;
		// garde-fou : bras de référence écartés du corps, la paume regarde vers le bas ou vers le corps
		const FVector VersCorps(-FMath::Sign(O.X), 0, -1);
		if (FVector::DotProduct(N, VersCorps) < 0.0) N = -N;
		const FQuat Inv = Carte.Ref[M].GetRotation().Inverse();
		Doigts = Inv.RotateVector(F);
		Paume = Inv.RotateVector(N);
		return true;
	}

	void OrienterMain(int32 Cote)
	{
		const float W = G.PoidsPaume[Cote];
		const int32 M = Carte.Os[Cote ? MainD : MainG];
		FVector Fl, Nl;
		if (W <= 0.001f || M < 0 || !AxesMain(Cote, Fl, Nl)) return;
		const FQuat Monde = FRotationMatrix::MakeFromXZ(G.Doigts[Cote], G.Paume[Cote]).ToQuat();
		const FQuat Local = FRotationMatrix::MakeFromXZ(Fl, Nl).ToQuat();
		Orienter(M, FQuat::Slerp(C[M].GetRotation(), Monde * Local.Inverse(), W));
	}

	void Fermer(int32 Cote)
	{
		const float W = G.Poing[Cote];
		const int32 M = Carte.Os[Cote ? MainD : MainG];
		FVector Fl, Nl;
		if (FMath::Abs(W) <= 0.001f || M < 0 || !AxesMain(Cote, Fl, Nl)) return;
		const FVector N = C[M].GetRotation().RotateVector(Nl);
		for (int32 d = 0; d < 5; ++d) for (int32 p = 0; p < 3; ++p)
		{
			const int32 I = Carte.Doigt[Cote][d][p];
			if (I < 0) continue;
			const int32 Sv = p < 2 ? Carte.Doigt[Cote][d][p + 1] : INDEX_NONE;
			const FVector Dir = (Sv >= 0 ? Pos(Sv) - Pos(I) : Pos(I) - Pos(Carte.Parent[I])).GetSafeNormal();
			const FVector Axe = FVector::CrossProduct(Dir, N).GetSafeNormal();
			const float Deg = (d == 0 ? 22.f : (p == 0 ? 48.f : 62.f)) * W * (1.f + 0.06f * (d - 2));
			Tourner(I, FQuat(Axe, FMath::DegreesToRadians(Deg)));
		}
	}

	void Reports()
	{
		if (PR <= 0.001f || !Carte.bOk) return;
		VCChrono::FMesure Mesure(Natif && Natif->SaitReporter() ? VCChrono::ReportNatif : VCChrono::ReportMaison);
		if (Natif && Natif->SaitReporter())
		{
			TArray<FTransform> T;
			if (!Natif->Reporter(Src, Pas, T) || T.Num() != C.Num()) return;
			for (int32 i = 1; i < C.Num(); ++i)
			{
				FTransform M;
				M.Blend(C[i], T[i], PR);
				M.SetScale3D(C[i].GetScale3D());
				C[i] = M;
			}
			for (int32 i = 1; i < C.Num(); ++i) L[i] = C[i].GetRelativeTransform(C[Carte.Parent[i]]);
			Composer();
			return;
		}
		auto Dir = [](const FCarte& K, int32 k, const TArray<FTransform>& T)
		{
			const int32 A = K.Os[k], B = SUIVANT[k] < 0 ? INDEX_NONE : K.Os[SUIVANT[k]];
			return A >= 0 && B >= 0 ? (T[B].GetLocation() - T[A].GetLocation()).GetSafeNormal() : FVector::ZeroVector;
		};
		auto Rot = [this, &Dir](int32 I, int32 J, const FVector& Ds, const FVector& Dt, const FQuat* Autre = nullptr)
		{
			if (I < 0 || J < 0) return;
			const FQuat Delta = (Autre ? *Autre : Src[J].GetRotation()) * CarteSrc.Ref[J].GetRotation().Inverse();
			const FQuat Aligne = Ds.IsZero() || Dt.IsZero() ? FQuat::Identity : FQuat::FindBetweenNormals(Dt, Ds);
			const FQuat Voulu = Delta * Aligne * Carte.Ref[I].GetRotation();
			Orienter(I, FQuat::Slerp(C[I].GetRotation(), Voulu, PR));
		};
		// bassin : hauteur et balancement à l'échelle des jambes
		const int32 Bt = Carte.Os[Bassin], Bs = CarteSrc.Os[Bassin];
		if (Bt >= 0 && Bs >= 0)
		{
			const double Rapport = Carte.Ref[Bt].GetLocation().Z / FMath::Max(1.0, CarteSrc.Ref[Bs].GetLocation().Z);
			const FVector Voulu = Carte.Ref[Bt].GetLocation() + (Src[Bs].GetLocation() - CarteSrc.Ref[Bs].GetLocation()) * Rapport;
			const int32 Pa = Carte.Parent[Bt];
			const FVector Neuf = FMath::Lerp(Pos(Bt), Voulu, double(PR));
			L[Bt].SetLocation(Pa < 0 ? Neuf : C[Pa].InverseTransformPosition(Neuf));
			Composer(Bt);
		}
		// le dos droit : les gestes faits sur le corps de référence arrondissent le haut du dos en se penchant (30° de plus en haut qu'en bas) ;
		// les trois segments du buste et un peu le bassin se rapprochent d'une même inclinaison : on se plie aux hanches
		static const bool bCourbe = FParse::Param(FCommandLine::Get(), TEXT("VCTenueAvant"));
		auto Delta = [this](int32 k) { const int32 J = CarteSrc.Os[k]; return J < 0 ? FQuat::Identity : Src[J].GetRotation() * CarteSrc.Ref[J].GetRotation().Inverse(); };
		const FQuat Moyen = FQuat::Slerp(Delta(Dos0), Delta(Dos2), 0.55f);
		auto Droit = [&](int32 k) { return bCourbe ? Delta(k) : FQuat::Slerp(Delta(k), Moyen, k == Bassin ? 0.25f : 0.75f); };
		// parents avant enfants ; le cou et la tête avant les clavicules, que les Rocketbox accrochent au cou (les tourner après le cou
		// ferait pivoter les épaules avec lui : le cou s'étirait et se tordait quand le personnage se penchait)
		static const int32 ORDRE[] = { Bassin, Dos0, Dos1, Dos2, Cou, Tete, ClavG, ClavD, BrasG, AvantG, MainG, BrasD, AvantD, MainD, CuisseG, TibiaG, PiedG, CuisseD, TibiaD, PiedD };
		// -VCCouAvant : comme avant ces deux corrections, pour comparer
		static const bool bAvant = FParse::Param(FCommandLine::Get(), TEXT("VCCouAvant"));
		static const int32 AVANT[] = { Bassin, Dos0, Dos1, Dos2, ClavG, ClavD, Cou, Tete, BrasG, AvantG, MainG, BrasD, AvantD, MainD, CuisseG, TibiaG, PiedG, CuisseD, TibiaD, PiedD };
		for (int32 k : bAvant ? AVANT : ORDRE)
		{
			const bool bSans = k == Bassin || k == Dos0 || k == Dos1 || k == Dos2 || k == Cou || k == Tete;
			FQuat Tronc;
			const bool bTronc = (k == Bassin || k == Dos0 || k == Dos1 || k == Dos2) && CarteSrc.Os[k] >= 0 && !bCourbe;
			if (bTronc) Tronc = Droit(k) * CarteSrc.Ref[CarteSrc.Os[k]].GetRotation();
			// une clavicule de Rocketbox est portée par le cou : ce qu'elle fait est lu par rapport au cou et reporté sur le buste, sans quoi les
			// épaules suivent la tête qui se relève (elles montaient jusqu'au menton quand le personnage se penchait)
			FQuat SansCou;
			const FQuat* Autre = nullptr;
			const int32 J = CarteSrc.Os[k], Nc = CarteSrc.Os[Cou], Bu = CarteSrc.Os[Dos2];
			if ((k == ClavG || k == ClavD) && !bAvant && J >= 0 && Nc >= 0 && Bu >= 0 && CarteSrc.Parent[J] == Nc)
			{
				SansCou = Droit(Dos2) * CarteSrc.Ref[Bu].GetRotation() * (CarteSrc.Ref[Bu].GetRotation().Inverse() * CarteSrc.Ref[Nc].GetRotation()) * (Src[Nc].GetRotation().Inverse() * Src[J].GetRotation());
				Autre = &SansCou;
			}
			if (bTronc) Autre = &Tronc;
			Rot(Carte.Os[k], J, bSans ? FVector::ZeroVector : Dir(CarteSrc, k, CarteSrc.Ref), bSans ? FVector::ZeroVector : Dir(Carte, k, Carte.Ref), Autre);
			if (k == Tete && !bAvant) LimiterCou(PR);
		}
		for (int32 c = 0; c < 2; ++c) for (int32 d = 0; d < 5; ++d) for (int32 p = 0; p < 2; ++p)
		{
			const int32 I = Carte.Doigt[c][d][p], J = CarteSrc.Doigt[c][d][p], I2 = Carte.Doigt[c][d][p + 1], J2 = CarteSrc.Doigt[c][d][p + 1];
			if (I < 0 || J < 0 || I2 < 0 || J2 < 0) continue;
			Rot(I, J, (CarteSrc.Ref[J2].GetLocation() - CarteSrc.Ref[J].GetLocation()).GetSafeNormal(), (Carte.Ref[I2].GetLocation() - Carte.Ref[I].GetLocation()).GetSafeNormal());
		}
	}

	/** La tête ne se renverse pas sur le buste : au-delà de 28° avec lui, le reste est amorti (44° au plus), à moitié par le cou. Les gestes
	 *  du corps de référence gardent la tête levée, buste couché (68° entre les deux), ce qui étirait et vrillait le cou à l'écran. */
	void LimiterCou(float Poids)
	{
		const int32 B = Carte.Os[Dos2], N = Carte.Os[Cou], H = Carte.Os[Tete];
		if (B < 0 || N < 0 || H < 0) return;
		const FQuat Qb = C[B].GetRotation(), Rb = Carte.Ref[B].GetRotation();
		// ce que la tête ajoute au repos, dans le repère du buste
		const FQuat Rh = Rb.Inverse() * Carte.Ref[H].GetRotation();
		FQuat Dh = (Qb.Inverse() * C[H].GetRotation()) * Rh.Inverse();
		Dh.Normalize();
		if (Dh.W < 0.f) Dh *= -1.f;
		const double A = FMath::RadiansToDegrees(Dh.GetAngle());
		if (A <= 28.0) return;
		const double Vise = 28.0 + 16.0 * FMath::Tanh((A - 28.0) / 16.0);
		const FQuat Dv = FQuat::Slerp(FQuat::Identity, Dh, float(Vise / A));
		const FQuat Tete_ = Qb * Dv * Rh, Cou_ = Qb * FQuat::Slerp(FQuat::Identity, Dv, 0.5f) * (Rb.Inverse() * Carte.Ref[N].GetRotation());
		Orienter(N, FQuat::Slerp(C[N].GetRotation(), Cou_, Poids));
		Orienter(H, FQuat::Slerp(C[H].GetRotation(), Tete_, Poids));
	}

	void Retouches()
	{
		if (!Carte.bOk) return;
		const int32 Bt = Carte.Os[Bassin];
		const FVector Pg = Pos(Carte.Os[PiedG]), Pd = Pos(Carte.Os[PiedD]);
		const FQuat Qg = C[Carte.Os[PiedG]].GetRotation(), Qd = C[Carte.Os[PiedD]].GetRotation();
		const bool bBas = FMath::Abs(G.Descente) > 0.05f;           // négative : bassin relevé (siège plus haut que celui du geste)
		if (bBas)
		{
			const int32 Pa = Carte.Parent[Bt];
			const FVector Neuf = Pos(Bt) + FVector(0, -G.Descente * (0.28f - 0.2f * G.Genou), -G.Descente);
			L[Bt].SetLocation(Pa < 0 ? Neuf : C[Pa].InverseTransformPosition(Neuf));
			Composer(Bt);
		}
		if (FMath::Abs(G.Penche) > 0.1f || FMath::Abs(G.Tourne) > 0.1f)
		{
			static const float PART[3] = { 0.42f, 0.34f, 0.24f };
			for (int32 k = 0; k < 3; ++k)
			{
				Tourner(Carte.Os[Dos0 + k], FQuat(FVector(0, 0, 1), FMath::DegreesToRadians(G.Tourne * PART[k]))
					* FQuat(FVector(1, 0, 0), FMath::DegreesToRadians(-G.Penche * PART[k])));
			}
		}
		if (bBas)
		{
			// genou droit à terre : le pied droit recule, talon levé
			const FVector Cg = Pg + FVector(2.0 * G.Genou, 6.0 * G.Genou, 0);
			const FVector Cd = Pd + FVector(-2.0 * G.Genou, -44.0 * G.Genou, 7.0 * G.Genou);
			Atteindre(Carte.Os[CuisseG], Carte.Os[TibiaG], Carte.Os[PiedG], Cg, FVector(0.18, 1, 0.1), 1.f);
			Atteindre(Carte.Os[CuisseD], Carte.Os[TibiaD], Carte.Os[PiedD], Cd, FMath::Lerp(FVector(-0.18, 1, 0.1), FVector(0, 0.45, -1), double(G.Genou)), 1.f);
			Orienter(Carte.Os[PiedG], Qg);
			Orienter(Carte.Os[PiedD], FQuat(FVector(1, 0, 0), FMath::DegreesToRadians(-48.f * G.Genou)) * Qd);
		}
		// regard : le cou fait 40 %, la tête le reste
		const int32 H = Carte.Os[Tete], N = Carte.Os[Cou];
		if (G.PoidsRegard > 0.001f && H >= 0)
		{
			auto Avant = [this, H]() { return (C[H].GetRotation() * Carte.Ref[H].GetRotation().Inverse()).RotateVector(FVector(0, 1, 0)); };
			const FVector V = (G.Regard - (Pos(H) + FVector(0, 0, 7))).GetSafeNormal();
			const FVector A = Avant();
			FQuat D = FQuat::FindBetweenNormals(A, V);
			FVector Axe; float Angle;
			D.ToAxisAndAngle(Axe, Angle);
			Angle = FMath::Clamp(Angle, -1.05f, 1.05f) * G.PoidsRegard;
			Tourner(N, FQuat(Axe, Angle * 0.4f));
			Tourner(H, FQuat(Axe, Angle * 0.6f));
			if (FMath::Abs(G.RoulisTete) > 0.1f) Tourner(H, FQuat(Avant(), FMath::DegreesToRadians(G.RoulisTete)));
		}
		for (int32 c = 0; c < 2; ++c)
		{
			if (G.PoidsMain[c] > 0.001f) Atteindre(Carte.Os[c ? BrasD : BrasG], Carte.Os[c ? AvantD : AvantG], Carte.Os[c ? MainD : MainG], G.Main[c], G.Coude[c], G.PoidsMain[c]);
			OrienterMain(c);
			Fermer(c);
		}
	}

	virtual bool Evaluate(FPoseContext& Sortie) override
	{
		auto Lire = [](UAnimSequence* S, float T, FPoseContext& Cx)
		{
			Cx.ResetToRefPose();
			FAnimationPoseData D(Cx);
			S->GetAnimationPose(D, FAnimExtractContext(double(T), false, {}, true));
		};
		Sortie.ResetToRefPose();
		if (A1)
		{
			if (!A0 || P >= 1.f) Lire(A1, T1, Sortie);
			else
			{
				FPoseContext A(Sortie), B(Sortie);
				Lire(A0, T0, A);
				Lire(A1, T1, B);
				const FAnimationPoseData Da(A), Db(B);
				FAnimationPoseData Ds(Sortie);
				FAnimationRuntime::BlendTwoPosesTogether(Da, Db, 1.f - P, Ds);
			}
		}
		if (!Carte.bOk) return true;
		// pose complète du squelette (mêmes indices que le maillage)
		const int32 N = Carte.Parent.Num();
		L.SetNum(N); C.SetNum(N);
		const FBoneContainer& Os = Sortie.Pose.GetBoneContainer();
		const TArray<FTransform>& RefLocale = Lu->GetRefSkeleton().GetRefBonePose();
		for (int32 i = 0; i < N; ++i)
		{
			const FCompactPoseBoneIndex I = Os.MakeCompactPoseIndex(FMeshPoseBoneIndex(i));
			L[i] = I != INDEX_NONE ? Sortie.Pose[I] : RefLocale[i];
		}
		// la racine ne bouge pas : c'est le personnage qui se déplace
		L[0] = RefLocale[0];
		Composer();
		Reports();
		Retouches();
		if (bConsigne && Consigne.Natif)
		{
			VCChrono::FMesure Mesure(VCChrono::MainsNatif);
			TArray<int32> Changes;
			Consigne.Natif->Tenir(Consigne, C, Changes);
			for (int32 i = 1; i < N; ++i) L[i] = C[i].GetRelativeTransform(C[Carte.Parent[i]]);
			Composer();
		}
		else if (bConsigne)
		{
			VCChrono::FMesure Mesure(VCChrono::MainsMaison);
			auto Comp = [this](int32 I) { return C.IsValidIndex(I) ? C[I] : FTransform::Identity; };
			for (int32 c = 0; c < 2; ++c)
			{
				TArray<TPair<int32, FTransform>> Changes;
				Bras.Resoudre(c, Consigne.Main[c], Pas, LimPli, LimPron, Comp, Changes);
				for (const TPair<int32, FTransform>& P_ : Changes)
				{
					const int32 I = P_.Key, Pa = Carte.Parent[I];
					C[I] = P_.Value;
					L[I] = Pa < 0 ? C[I] : C[I].GetRelativeTransform(C[Pa]);
				}
				Composer();
			}
		}
		// os de cinématique inverse du mannequin : ils suivent les mains et les pieds (le retargeter de Camille les lit)
		const FReferenceSkeleton& R = Lu->GetRefSkeleton();
		auto Suivre = [&](const TCHAR* Ik, int32 Vrai)
		{
			const int32 I = R.FindBoneIndex(Ik);
			if (I == INDEX_NONE || Vrai < 0) return;
			const int32 Pa = Carte.Parent[I];
			L[I] = Pa < 0 ? C[Vrai] : C[Vrai].GetRelativeTransform(C[Pa]);
			Composer(I);
		};
		Suivre(TEXT("ik_foot_l"), Carte.Os[PiedG]);
		Suivre(TEXT("ik_foot_r"), Carte.Os[PiedD]);
		Suivre(TEXT("ik_hand_gun"), Carte.Os[MainD]);
		Suivre(TEXT("ik_hand_r"), Carte.Os[MainD]);
		Suivre(TEXT("ik_hand_l"), Carte.Os[MainG]);
		for (int32 i = 0; i < N; ++i)
		{
			const FCompactPoseBoneIndex I = Os.MakeCompactPoseIndex(FMeshPoseBoneIndex(i));
			if (I != INDEX_NONE) Sortie.Pose[I] = L[i];
		}
		return true;
	}
};

FAnimInstanceProxy* UVCGesteAnim::CreateAnimInstanceProxy() { return new FVCGesteProxy(this); }

void UVCGesteAnim::Jouer(UAnimSequence* S, float Fondu, float Vitesse, float Debut)
{
	if (!S || S == S1) return;
	S0 = S1; T0 = T1; V0 = V1;
	S1 = S; T1 = Debut; V1 = Vitesse;
	DureeFondu = Fondu;
	Melange = S0 && Fondu > 0.f ? 0.f : 1.f;
}

void UVCGesteAnim::Avancer(float Dt)
{
	auto Pas = [Dt](const UAnimSequence* S, float& T, float V)
	{
		if (S) T = FMath::Fmod(T + Dt * V, FMath::Max(S->GetPlayLength(), 0.01f));
	};
	Pas(S0, T0, V0);
	Pas(S1, T1, V1);
	Melange = DureeFondu > 0.f ? FMath::Min(1.f, Melange + Dt / DureeFondu) : 1.f;
}

void UVCGesteAnim::Reporter(USkeletalMeshComponent* S, float Poids)
{
	Source = S;
	PoidsReport = S ? Poids : 0.f;
}
