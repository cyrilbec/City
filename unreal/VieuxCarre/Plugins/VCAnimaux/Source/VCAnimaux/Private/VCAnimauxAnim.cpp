#include "VCAnimauxAnim.h"

#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimNodeBase.h"
#include "Animation/AnimSequenceBase.h"
#include "Animation/AnimationPoseData.h"
#include "AnimationRuntime.h"

namespace
{
	struct FPisteAnimal
	{
		const UAnimSequenceBase* Seq = nullptr;
		float T = 0.f;
		bool bBoucle = true;

		void Avance(float Dt)
		{
			if (!Seq) return;
			const float L = FMath::Max(Seq->GetPlayLength(), KINDA_SMALL_NUMBER);
			T += Dt;
			if (bBoucle)
			{
				T = FMath::Fmod(T, L);
				if (T < 0.f) T += L;
			}
			else T = FMath::Clamp(T, 0.f, L);
		}
	};
	const FName OS_REGARD[3] = { TEXT("cou1"), TEXT("cou2"), TEXT("tete") };
	const float PART_REGARD[3] = { .25f, .30f, .45f };
}

class FVCAnimauxProxy : public FAnimInstanceProxy
{
public:
	FVCAnimauxProxy() = default;
	explicit FVCAnimauxProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}

	virtual void PreUpdate(UAnimInstance* Instance, float Dt) override
	{
		FAnimInstanceProxy::PreUpdate(Instance, Dt);
		const UVCAnimauxAnim* A = Cast<UVCAnimauxAnim>(Instance);
		if (!A) return;
		Cadence = A->Cadence;
		VLacet = A->Lacet;
		VTangage = A->Tangage;
		VFretille = A->Fretille;
		Battements = A->Battements;
		VPenche = A->Penche;
		VGueule = A->Gueule;
		const UVCAnimauxAnim::FDemande& D = A->Demande;
		if (D.Numero == Vu) return;
		Vu = D.Numero;
		Prec = Cur.Seq && D.Fondu > 0.f ? Cur : FPisteAnimal();
		Fondu = Prec.Seq ? 0.f : 1.f;
		DureeFondu = FMath::Max(D.Fondu, .01f);
		Cur.Seq = D.Clip;
		Cur.bBoucle = D.bBoucle;
		Cur.T = D.Debut >= 0.f ? D.Debut : (D.Clip ? FMath::FRand() * D.Clip->GetPlayLength() : 0.f);
	}

	virtual void Update(float Dt) override
	{
		Cur.Avance(Dt * Cadence);
		Fretille = FMath::FInterpTo(Fretille, VFretille, Dt, 4.f);
		Penche = FMath::FInterpTo(Penche, VPenche, Dt, 2.5f);
		Gueule = FMath::FInterpTo(Gueule, VGueule, Dt, 6.f);
		Phase = FMath::Fmod(Phase + Dt * Battements * TWO_PI, TWO_PI * 100.f);
		if (Prec.Seq)
		{
			Prec.Avance(Dt);
			Fondu += Dt / DureeFondu;
			if (Fondu >= 1.f)
			{
				Fondu = 1.f;
				Prec = FPisteAnimal();
			}
		}
		Lacet = FMath::FInterpTo(Lacet, VLacet, Dt, 3.2f);
		Tangage = FMath::FInterpTo(Tangage, VTangage, Dt, 3.2f);
	}

	virtual bool Evaluate(FPoseContext& Sortie) override
	{
		Sortie.ResetToRefPose();
		if (!Cur.Seq) return true;
		auto Lit = [](const FPisteAnimal& P, FPoseContext& Out)
		{
			Out.ResetToRefPose();
			const FAnimExtractContext Ctx(static_cast<double>(P.T), false, FDeltaTimeRecord(), P.bBoucle);
			FAnimationPoseData Donnees(Out);
			P.Seq->GetAnimationPose(Donnees, Ctx);
		};
		if (!Prec.Seq) Lit(Cur, Sortie);
		else
		{
			FPoseContext A(this), B(this);
			Lit(Prec, A);
			Lit(Cur, B);
			FAnimationPoseData DA(A), DB(B), DS(Sortie);
			FAnimationRuntime::BlendTwoPosesTogether(DA, DB, 1.f - FMath::SmoothStep(0.f, 1.f, Fondu), DS);
		}
		if (FMath::Abs(Lacet) > .3f || FMath::Abs(Tangage) > .3f) Regarde(Sortie.Pose);
		if (Fretille > .3f) for (int32 k = 0; k < 5; ++k)
		{
			static const FName QUEUE[5] = { TEXT("queue1"), TEXT("queue2"), TEXT("queue3"), TEXT("queue4"), TEXT("queue5") };
			Tourne(Sortie.Pose, QUEUE[k], FQuat(FVector::ZAxisVector, FMath::DegreesToRadians(Fretille * (.35f + .12f * k) * FMath::Sin(Phase - .55f * k))));
		}
		if (FMath::Abs(Penche) > .3f) Tourne(Sortie.Pose, OS_REGARD[2], FQuat(FVector::YAxisVector, FMath::DegreesToRadians(Penche)));
		if (Gueule > .3f) Tourne(Sortie.Pose, TEXT("machoire"), FQuat(FVector::XAxisVector, FMath::DegreesToRadians(-Gueule)));
		return true;
	}

private:
	/** Tourne un os dans le repère du composant. */
	static void Tourne(FCompactPose& Pose, FName Nom, const FQuat& D)
	{
		const FBoneContainer& Os = Pose.GetBoneContainer();
		const int32 M = Os.GetPoseBoneIndexForBoneName(Nom);
		if (M == INDEX_NONE) return;
		const FCompactPoseBoneIndex I = Os.MakeCompactPoseIndex(FMeshPoseBoneIndex(M));
		if (I == INDEX_NONE || !Pose.IsValidIndex(I)) return;
		FQuat Parent = FQuat::Identity;
		for (FCompactPoseBoneIndex P = Os.GetParentBoneIndex(I); P != INDEX_NONE; P = Os.GetParentBoneIndex(P)) Parent = Pose[P].GetRotation() * Parent;
		FQuat Q = Parent.Inverse() * D * Parent * Pose[I].GetRotation();
		Q.Normalize();
		Pose[I].SetRotation(Q);
	}

	/** Tourne cou et tête dans le repère du composant (l'animal regarde +Y, Z en haut). */
	void Regarde(FCompactPose& Pose) const
	{
		const FBoneContainer& Os = Pose.GetBoneContainer();
		for (int32 k = 0; k < 3; ++k)
		{
			const int32 M = Os.GetPoseBoneIndexForBoneName(OS_REGARD[k]);
			if (M == INDEX_NONE) continue;
			const FCompactPoseBoneIndex I = Os.MakeCompactPoseIndex(FMeshPoseBoneIndex(M));
			if (I == INDEX_NONE || !Pose.IsValidIndex(I)) continue;
			FQuat Parent = FQuat::Identity;
			for (FCompactPoseBoneIndex P = Os.GetParentBoneIndex(I); P != INDEX_NONE; P = Os.GetParentBoneIndex(P)) Parent = Pose[P].GetRotation() * Parent;
			const FQuat D = FQuat(FVector::ZAxisVector, FMath::DegreesToRadians(Lacet * PART_REGARD[k])) * FQuat(FVector::XAxisVector, FMath::DegreesToRadians(Tangage * PART_REGARD[k]));
			FQuat Q = Parent.Inverse() * D * Parent * Pose[I].GetRotation();
			Q.Normalize();
			Pose[I].SetRotation(Q);
		}
	}

	FPisteAnimal Cur, Prec;
	float Fondu = 1.f, DureeFondu = .2f, Cadence = 1.f;
	float Lacet = 0.f, Tangage = 0.f, VLacet = 0.f, VTangage = 0.f;
	int32 Vu = 0;
	float Fretille = 0.f, VFretille = 0.f, Battements = 3.f, Penche = 0.f, VPenche = 0.f, Gueule = 0.f, VGueule = 0.f, Phase = 0.f;
};

FAnimInstanceProxy* UVCAnimauxAnim::CreateAnimInstanceProxy()
{
	return new FVCAnimauxProxy(this);
}

void UVCAnimauxAnim::Joue(UAnimSequenceBase* NouveauClip, float Fondu, float NouvelleCadence, bool bBoucle, float Debut)
{
	Tenus.Add(NouveauClip);
	while (Tenus.Num() > 4) Tenus.RemoveAt(0);
	Demande.Clip = NouveauClip;
	Demande.Fondu = Fondu;
	Demande.Debut = Debut;
	Demande.bBoucle = bBoucle;
	++Demande.Numero;
	Cadence = NouvelleCadence;
}
