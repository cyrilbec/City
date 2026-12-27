// Voir VCNatif.h.
#include "VCNatif.h"

#include "Engine/SkeletalMesh.h"
#include "Retargeter/IKRetargeter.h"
#include "Rig/IKRigDefinition.h"

namespace
{
	double Unite(const USkeletalMesh* M)
	{
		const TArray<FTransform>& R = M->GetRefSkeleton().GetRefBonePose();
		return R.Num() ? FMath::Max(1e-4, R[0].GetScale3D().X) : 1.0;
	}
}

bool FVCNatif::PreparerReport(const UIKRetargeter* Actif, const USkeletalMesh* Source, const USkeletalMesh* Cible)
{
	if (!Actif || !Source || !Cible) return false;
	ActifReport = Actif;
	Profil.FillProfileWithAssetSettings(Actif);
	FRetargetInitParameters P;
	P.SourceSkeletalMesh = Source;
	P.TargetSkeletalMesh = Cible;
	P.RetargeterAsset = Actif;
	P.CustomProfile = &Profil;
	Report.Initialize(P);
	UniteCible = Unite(Cible);
	return Report.IsInitialized();
}

bool FVCNatif::PreparerPrises(const UIKRigDefinition* Rig, const USkeletalMesh* Maillage)
{
	if (!Rig || !Maillage) return false;
	Prises.Initialize(Rig, Maillage, FIKRigGoalContainer());
	UnitePrises = Unite(Maillage);
	Os.Preparer(Maillage->GetRefSkeleton());
	return Prises.IsInitialized();
}

bool FVCNatif::Reporter(const TArray<FTransform>& Source, float Dt, TArray<FTransform>& Sortie)
{
	FScopeLock Ferme(&Verrou);
	if (!Report.IsInitialized()) return false;
	Entree = Source;
	for (FTransform& T : Entree) { T.SetScale3D(FVector::OneVector); T.SetTranslation(T.GetTranslation() / UniteCible); }
	Report.ApplySourceScaleToPose(Entree);
	FRetargetRunParameters P;
	P.SourceGlobalPose = &Entree;
	P.Profile = &Profil;
	P.OverrideSetsToApply = ActifReport->GetOverrideSetsToApply();
	P.DeltaTime = Dt;
	Sortie = Report.RunRetargeter(P);
	for (FTransform& T : Sortie) T.SetTranslation(T.GetTranslation() * UniteCible);
	return true;
}

void FVCNatif::Tenir(const FVCBrasConsigne& C, TArray<FTransform>& Pose, TArray<int32>& Changes)
{
	FScopeLock Ferme(&Verrou);
	Changes.Reset();
	if (!Prises.IsInitialized()) return;
	// rien à tenir : la pose reçue reste telle quelle
	if (C.Main[0].Tient * C.Main[0].Poids < 0.001f && C.Main[1].Tient * C.Main[1].Poids < 0.001f) return;
	TArray<FTransform> Dedans = Pose;
	for (FTransform& T : Dedans) { T.SetScale3D(FVector::OneVector); T.SetTranslation(T.GetTranslation() / UnitePrises); }
	Prises.SetInputPoseGlobal(Dedans);
	// chaque but part de son os dans la pose reçue (pieds et mains libres ne bougent pas) ; une main qui tient va à sa prise
	TArray<FName> Noms;
	for (const FIKRigGoal& G : Prises.GetGoalContainer().GetGoalArray()) Noms.Add(G.Name);
	for (const FName& Nom : Noms)
	{
		const FGoalBone* B = Prises.GetGoalBone(Nom);
		if (!B || !Pose.IsValidIndex(B->BoneIndex)) continue;
		FVector Ou = Pose[B->BoneIndex].GetLocation();
		FQuat Q = Pose[B->BoneIndex].GetRotation();
		for (int32 c = 0; c < 2; ++c)
		{
			const FVCBrasSolveur::FBras& A = Os.Bras[c];
			const FVCMain& H = C.Main[c];
			const float W = H.Tient * H.Poids;
			if (!A.bOk || B->BoneIndex != A.Main || W < 0.001f || !Pose.IsValidIndex(A.Majeur)) continue;
			// même main visée que pour notre solveur : base du majeur à `Paume`, doigts et pouce tournés comme la consigne
			const FQuat D = FRotationMatrix::MakeFromXZ(H.Doigts, H.Pouce).ToQuat() * FRotationMatrix::MakeFromXZ(A.Doigts0, A.Pouce0).ToQuat().Inverse();
			const FQuat Qv = D * A.QMain;
			const FVector Majeur = Pose[A.Main].InverseTransformPosition(Pose[A.Majeur].GetLocation());
			Ou = FMath::Lerp(Ou, H.Paume - Qv.RotateVector(Majeur), double(W));
			Q = FQuat::Slerp(Q, Qv, W);
		}
		Prises.SetIKGoal(FIKRigGoal(Nom, Prises.GetGoalBone(Nom)->BoneName, Ou / UnitePrises, Q, 1.f, 1.f, EIKRigGoalSpace::Component, EIKRigGoalSpace::Component, true));
	}
	Prises.Solve();
	TArray<FTransform> Out;
	Prises.GetOutputPoseGlobal(Out);
	if (Out.Num() != Pose.Num()) return;
	for (int32 i = 0; i < Pose.Num(); ++i)
	{
		Out[i].SetScale3D(Pose[i].GetScale3D());
		Out[i].SetTranslation(Out[i].GetTranslation() * UnitePrises);
		if (!Out[i].Equals(Pose[i], 0.001)) { Pose[i] = Out[i]; Changes.Add(i); }
	}
}
