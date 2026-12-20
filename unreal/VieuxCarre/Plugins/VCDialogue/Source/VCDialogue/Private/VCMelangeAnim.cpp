#include "VCMelangeAnim.h"

#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimNodeBase.h"
#include "Animation/AnimSequenceBase.h"
#include "Animation/AnimationPoseData.h"
#include "AnimationRuntime.h"

namespace
{
	struct FPiste
	{
		const UAnimSequenceBase* Seq = nullptr;
		float T = 0.f;
		float Cadence = 1.f;
		bool bBoucle = true;

		float Duree() const { return Seq ? Seq->GetPlayLength() : 0.f; }
		void Avancer(float Dt)
		{
			if (!Seq)
			{
				return;
			}
			const float L = FMath::Max(Duree(), KINDA_SMALL_NUMBER);
			T += Dt * Cadence;
			if (bBoucle)
			{
				T = FMath::Fmod(T, L);
				if (T < 0.f)
				{
					T += L;
				}
			}
			else
			{
				T = FMath::Clamp(T, 0.f, L);
			}
		}
	};
}

class FVCMelangeProxy : public FAnimInstanceProxy
{
public:
	FVCMelangeProxy() = default;
	explicit FVCMelangeProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}

	virtual void PreUpdate(UAnimInstance* Instance, float Dt) override
	{
		FAnimInstanceProxy::PreUpdate(Instance, Dt);
		UVCMelangeAnim* A = Cast<UVCMelangeAnim>(Instance);
		if (!A)
		{
			return;
		}
		const UVCMelangeAnim::FDemande& D = A->Demande;
		if (D.Numero != NumeroVu)
		{
			NumeroVu = D.Numero;
			if (Cur.Seq && D.Fondu > 0.f)
			{
				Prec = Cur;
				Fondu = 0.f;
				DureeFondu = D.Fondu;
			}
			else
			{
				Prec = FPiste();
				Fondu = 1.f;
			}
			Cur.Seq = D.Clip;
			Cur.Cadence = D.Cadence;
			Cur.bBoucle = D.bBoucle;
			const float L = Cur.Duree();
			Cur.T = D.Debut >= 0.f ? D.Debut : (L > 0.f ? FMath::FRand() * L : 0.f);
		}
		if (D.NumeroCadence != NumeroCadenceVu)
		{
			NumeroCadenceVu = D.NumeroCadence;
			Cur.Cadence = D.CadenceSeule;
		}
		A->PositionClip = Cur.T;
	}

	virtual void Update(float Dt) override
	{
		Cur.Avancer(Dt);
		if (Prec.Seq)
		{
			Prec.Avancer(Dt);
			Fondu += Dt / FMath::Max(DureeFondu, 0.01f);
			if (Fondu >= 1.f)
			{
				Fondu = 1.f;
				Prec = FPiste();
			}
		}
	}

	virtual bool Evaluate(FPoseContext& Sortie) override
	{
		Sortie.ResetToRefPose();
		if (!Cur.Seq)
		{
			return true;
		}
		auto Echantillonner = [](const FPiste& P, FPoseContext& Out)
		{
			Out.ResetToRefPose();
			const FAnimExtractContext Ctx(static_cast<double>(P.T), false, FDeltaTimeRecord(), P.bBoucle);
			FAnimationPoseData Donnees(Out);
			P.Seq->GetAnimationPose(Donnees, Ctx);
		};
		if (!Prec.Seq || Fondu >= 1.f)
		{
			Echantillonner(Cur, Sortie);
			return true;
		}
		FPoseContext A(this), B(this);
		Echantillonner(Prec, A);
		Echantillonner(Cur, B);
		const float W = FMath::SmoothStep(0.f, 1.f, Fondu);
		FAnimationPoseData DA(A), DB(B), DS(Sortie);
		FAnimationRuntime::BlendTwoPosesTogether(DA, DB, 1.f - W, DS);
		return true;
	}

private:
	FPiste Cur, Prec;
	float Fondu = 1.f;
	float DureeFondu = 0.3f;
	int32 NumeroVu = 0;
	int32 NumeroCadenceVu = 0;
};

FAnimInstanceProxy* UVCMelangeAnim::CreateAnimInstanceProxy()
{
	return new FVCMelangeProxy(this);
}

void UVCMelangeAnim::Jouer(UAnimSequenceBase* NouveauClip, float Fondu, float Cadence, bool bBoucle, float Debut)
{
	if (Clip)
	{
		Anciens.Add(Clip);
		while (Anciens.Num() > 3)
		{
			Anciens.RemoveAt(0);
		}
	}
	Clip = NouveauClip;
	Demande.Clip = NouveauClip;
	Demande.Fondu = Fondu;
	Demande.Cadence = Cadence;
	Demande.bBoucle = bBoucle;
	Demande.Debut = Debut;
	Demande.Numero = ++NumeroDemande;
}

void UVCMelangeAnim::FixerCadence(float Cadence)
{
	Demande.CadenceSeule = Cadence;
	Demande.NumeroCadence = ++NumeroCadenceDemande;
}
