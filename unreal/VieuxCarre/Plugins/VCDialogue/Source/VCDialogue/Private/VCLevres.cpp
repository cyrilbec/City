#include "VCLevres.h"

#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"

namespace
{
	constexpr float Pas = 30.f;   // valeurs par seconde

	struct FBouche
	{
		TArray<float> Env;
		double Debut = 0.0;
		float Ouverture = 0.f;
		double Avant = 0.0;
		int32 Machoire = INDEX_NONE;
		int32 LevreHaute = INDEX_NONE;
		FQuat RefInverse = FQuat::Identity;   // mâchoire au repos, pour suivre l'inclinaison de la tête
		TArray<bool> Fils;
		FDelegateHandle Poignee;
	};
	TMap<TWeakObjectPtr<USkeletalMeshComponent>, TSharedPtr<FBouche>> Bouches;

	void Appliquer(TWeakObjectPtr<USkeletalMeshComponent> Poids, TSharedPtr<FBouche> B)
	{
		USkeletalMeshComponent* M = Poids.Get();
		if (!M || !M->GetWorld() || B->Env.Num() == 0) { return; }
		const double T = M->GetWorld()->GetTimeSeconds();
		const float I = float(T - B->Debut) * Pas;
		float Cible = 0.f;
		if (I >= 0.f && I < B->Env.Num() - 1)
		{
			const int32 K = int32(I);
			Cible = FMath::Lerp(B->Env[K], B->Env[K + 1], I - K);
		}
		const float Dt = FMath::Clamp(float(T - B->Avant), 0.f, 0.1f);
		B->Avant = T;
		B->Ouverture = FMath::FInterpTo(B->Ouverture, Cible, Dt, Cible > B->Ouverture ? 28.f : 16.f);
		if (B->Ouverture < 0.02f) { return; }
		TArray<FTransform>& CS = const_cast<TArray<FTransform>&>(M->GetComponentSpaceTransforms());
		if (!CS.IsValidIndex(B->Machoire) || CS.Num() != B->Fils.Num()) { return; }
		// le personnage regarde +Y : la mâchoire descend et recule un peu
		const FQuat Tourne = CS[B->Machoire].GetRotation() * B->RefInverse;
		const FVector Bas = Tourne.RotateVector(FVector(0.f, -0.18f, -0.95f)) * B->Ouverture;
		for (int32 k = 0; k < CS.Num(); ++k)
		{
			if (B->Fils[k]) { CS[k].AddToTranslation(Bas); }
		}
		if (CS.IsValidIndex(B->LevreHaute)) { CS[B->LevreHaute].AddToTranslation(Bas * -0.12f); }
	}

	USkeletalMeshComponent* Maillage(AActor* Qui)
	{
		if (!Qui) { return nullptr; }
		TArray<USkeletalMeshComponent*> Tous;
		Qui->GetComponents(Tous);
		for (USkeletalMeshComponent* M : Tous)
		{
			if (M->GetSkeletalMeshAsset() && M->GetSkeletalMeshAsset()->GetRefSkeleton().FindBoneIndex(TEXT("Bip01-MJaw")) != INDEX_NONE) { return M; }
			if (M->GetSkeletalMeshAsset() && M->GetSkeletalMeshAsset()->GetRefSkeleton().FindBoneIndex(TEXT("Bip01 MJaw")) != INDEX_NONE) { return M; }
		}
		return nullptr;
	}

	int32 Os(const FReferenceSkeleton& R, const TCHAR* Nom)
	{
		const int32 I = R.FindBoneIndex(FName(Nom));
		return I != INDEX_NONE ? I : R.FindBoneIndex(FName(*FString(Nom).Replace(TEXT(" "), TEXT("-"))));
	}
}

TArray<float> FVCLevres::Enveloppe(const uint8* Pcm, int32 Octets, int32 Frequence, int32 Canaux)
{
	TArray<float> E;
	const int32 N = Octets / (2 * FMath::Max(Canaux, 1));
	const int32 Fenetre = FMath::Max(1, int32(Frequence / Pas));
	const int16* S = reinterpret_cast<const int16*>(Pcm);
	for (int32 D = 0; D < N; D += Fenetre)
	{
		double Somme = 0.0;
		const int32 F = FMath::Min(D + Fenetre, N);
		for (int32 i = D; i < F; ++i) { const double V = S[i * Canaux] / 32768.0; Somme += V * V; }
		E.Add(float(FMath::Sqrt(Somme / FMath::Max(1, F - D))));
	}
	if (E.Num() == 0) { return E; }
	TArray<float> Tri = E;
	Tri.Sort();
	const float Haut = FMath::Max(Tri[int32((Tri.Num() - 1) * 0.92f)], 0.02f);
	for (float& V : E) { V = FMath::Pow(FMath::Clamp((V - 0.008f) / Haut, 0.f, 1.f), 0.8f); }
	E.Add(0.f);
	return E;
}

void FVCLevres::Parler(AActor* Qui, const TArray<float>& Env)
{
	for (auto It = Bouches.CreateIterator(); It; ++It)
	{
		if (!It.Key().IsValid()) { It.RemoveCurrent(); }
	}
	USkeletalMeshComponent* M = Maillage(Qui);
	if (!M || !M->GetWorld()) { return; }
	TSharedPtr<FBouche>& B = Bouches.FindOrAdd(M);
	if (!B.IsValid())
	{
		B = MakeShared<FBouche>();
		const FReferenceSkeleton& R = M->GetSkeletalMeshAsset()->GetRefSkeleton();
		B->Machoire = Os(R, TEXT("Bip01 MJaw"));
		B->LevreHaute = Os(R, TEXT("Bip01 MUpperLip"));
		B->Fils.Init(false, R.GetNum());
		FQuat Ref = FQuat::Identity;
		for (int32 i = B->Machoire; i != INDEX_NONE; i = R.GetParentIndex(i)) { Ref = R.GetRefBonePose()[i].GetRotation() * Ref; }
		B->RefInverse = Ref.Inverse();
		for (int32 i = 0; i < R.GetNum(); ++i)
		{
			const int32 P = R.GetParentIndex(i);
			B->Fils[i] = i == B->Machoire || (P != INDEX_NONE && B->Fils[P]);
		}
		B->Poignee = M->RegisterOnBoneTransformsFinalizedDelegate(
			FOnBoneTransformsFinalizedMultiCast::FDelegate::CreateStatic(&Appliquer, TWeakObjectPtr<USkeletalMeshComponent>(M), B));
	}
	B->Env = Env;
	B->Debut = B->Avant = M->GetWorld()->GetTimeSeconds();
}

void FVCLevres::Taire(AActor* Qui)
{
	if (const TSharedPtr<FBouche>* B = Bouches.Find(Maillage(Qui))) { (*B)->Env.Reset(); (*B)->Ouverture = 0.f; }
}
