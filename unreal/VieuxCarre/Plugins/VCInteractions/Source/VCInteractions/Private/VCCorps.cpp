// Voir VCCorps.h.
#include "VCCorps.h"

#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Rendering/SkeletalMeshModel.h"
#include "MeshDescription.h"
#include "SkeletalMeshAttributes.h"
#include "ReferenceSkeleton.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCCorps, Log, All);

namespace
{
	struct FSommet
	{
		FVector3f P;
		int32 Os[4];
		float W[4];
		uint8 Zone;
	};

	struct FNuage
	{
		TArray<FSommet> S;
		TArray<FTransform> Repos;               // pose de repos de chaque os, espace composant
	};

	/** La zone d'un os, d'après le premier de ses parents qui dit quelque chose (noms du mannequin ou Bip01). */
	uint8 Zone(const FReferenceSkeleton& R, int32 I)
	{
		for (; I != INDEX_NONE; I = R.GetParentIndex(I))
		{
			const FString N = R.GetBoneName(I).ToString().ToLower();
			auto Contient = [&N](const TCHAR* A) { return N.Contains(A); };
			if (N == TEXT("hand_l") || N == TEXT("hand_r") || N.EndsWith(TEXT(" hand")) || N.EndsWith(TEXT("-hand")) || N.EndsWith(TEXT("_hand"))) return VCCorps::Mains;
			if (Contient(TEXT("upperarm"))) return VCCorps::Bras;
			if (Contient(TEXT("thigh"))) return VCCorps::Jambes;
			if (Contient(TEXT("neck")) || N.EndsWith(TEXT("head"))) return VCCorps::Tete;
		}
		return VCCorps::Tronc;
	}

	const FNuage* Nuage(const USkeletalMesh* M)
	{
		static TMap<FObjectKey, TUniquePtr<FNuage>> Cache;
		if (!M) return nullptr;
		if (const TUniquePtr<FNuage>* N = Cache.Find(FObjectKey(M))) return N->Get();
		TUniquePtr<FNuage>& N = Cache.Add(FObjectKey(M), MakeUnique<FNuage>());
#if WITH_EDITORONLY_DATA
		const FReferenceSkeleton& R = M->GetRefSkeleton();
		N->Repos = R.GetRefBonePose();
		for (int32 i = 0; i < N->Repos.Num(); ++i)
			if (R.GetParentIndex(i) >= 0) N->Repos[i] = N->Repos[i] * N->Repos[R.GetParentIndex(i)];
		const FMeshDescription* D = M->HasMeshDescription(0) ? M->GetMeshDescription(0) : nullptr;
		if (D)
		{
			const FSkeletalMeshConstAttributes A(*D);
			const auto Pos = A.GetVertexPositions();
			const auto Poids = A.GetVertexSkinWeights();
			// les indices d'os des poids sont ceux de la description, qui peut avoir sa propre liste d'os
			TArray<int32> Os;
			if (A.HasBones())
			{
				const auto Noms = A.GetBoneNames();
				for (const FBoneID B : A.Bones().GetElementIDs()) Os.Add(R.FindBoneIndex(Noms.Get(B)));
			}
			TArray<uint8> Zones;
			Zones.SetNum(R.GetNum());
			for (int32 i = 0; i < R.GetNum(); ++i) Zones[i] = Zone(R, i);
			N->S.Reserve(D->Vertices().Num());
			for (const FVertexID V : D->Vertices().GetElementIDs())
			{
				FSommet S;
				S.P = Pos[V];
				int32 n = 0;
				float Total = 0.f, Fort = 0.f;
				S.Zone = VCCorps::Tronc;
				for (const UE::AnimationCore::FBoneWeight W : Poids.Get(V))
				{
					int32 B = W.GetBoneIndex();
					if (Os.Num()) B = Os.IsValidIndex(B) ? Os[B] : INDEX_NONE;
					const float P = W.GetWeight();
					if (B < 0 || B >= R.GetNum() || n >= 4 || P <= 0.f) continue;
					S.Os[n] = B; S.W[n] = P; ++n; Total += P;
					if (P > Fort) { Fort = P; S.Zone = Zones[B]; }
				}
				if (!n || Total <= 0.f) continue;
				for (int32 k = 0; k < 4; ++k) { if (k < n) S.W[k] /= Total; else { S.Os[k] = 0; S.W[k] = 0.f; } }
				N->S.Add(S);
			}
		}
		// pas de description de maillage (import ancien) : les sommets du modèle importé, pondérés par section
		const FSkeletalMeshModel* Modele = N->S.Num() ? nullptr : M->GetImportedModel();
		if (Modele && Modele->LODModels.Num())
			for (const FSkelMeshSection& Sec : Modele->LODModels[0].Sections)
				for (const FSoftSkinVertex& V : Sec.SoftVertices)
				{
					FSommet S;
					S.P = V.Position;
					S.Zone = VCCorps::Tronc;
					int32 n = 0;
					float Total = 0.f, Fort = 0.f;
					for (int32 i = 0; i < MAX_TOTAL_INFLUENCES; ++i)
					{
						const float P = V.InfluenceWeights[i] / 65535.f;
						if (P <= 0.f || !Sec.BoneMap.IsValidIndex(V.InfluenceBones[i])) continue;
						const int32 B = Sec.BoneMap[V.InfluenceBones[i]];
						if (B >= R.GetNum()) continue;
						if (P > Fort) { Fort = P; S.Zone = Zone(R, B); }
						// les quatre plus forts suffisent : ils sont rangés par poids décroissant
						if (n < 4) { S.Os[n] = B; S.W[n] = P; ++n; Total += P; }
					}
					if (!n || Total <= 0.f) continue;
					for (int32 k = 0; k < 4; ++k) { if (k < n) S.W[k] /= Total; else { S.Os[k] = 0; S.W[k] = 0.f; } }
					N->S.Add(S);
				}
		UE_LOG(LogVCCorps, Display, TEXT("%s : %d points de peau (%s)"), *M->GetName(), N->S.Num(), D ? TEXT("description") : TEXT("modèle importé"));
#endif
		if (!N->S.Num()) UE_LOG(LogVCCorps, Warning, TEXT("%s : pas de points de peau, l'épaisseur de ce corps est ignorée"), *M->GetName());
		return N.Get();
	}

	void Ajouter(const USkeletalMeshComponent* C, int32 Pas, TArray<VCCorps::FPoint>& Sortie)
	{
		const USkeletalMesh* M = C->GetSkeletalMeshAsset();
		const FNuage* N = Nuage(M);
		if (!N || !N->S.Num()) return;
		if (Pas <= 0) Pas = FMath::Max(1, N->S.Num() / 4000);
		TArray<FTransform> Peau;
		TArray<bool> Fait;
		Peau.SetNum(N->Repos.Num());
		Fait.SetNumZeroed(N->Repos.Num());
		for (int32 i = 0; i < N->S.Num(); i += Pas)
		{
			const FSommet& S = N->S[i];
			FVector P = FVector::ZeroVector;
			for (int32 k = 0; k < 4 && S.W[k] > 0.f; ++k)
			{
				const int32 B = S.Os[k];
				if (!Fait[B])
				{
					Fait[B] = true;
					Peau[B] = N->Repos[B].Inverse() * C->GetBoneTransform(B);     // suit aussi le meneur de pose d'un vêtement
				}
				P += Peau[B].TransformPosition(FVector(S.P)) * S.W[k];
			}
			Sortie.Add({ P, S.Zone });
		}
	}
}

void VCCorps::Points(const USkeletalMeshComponent* Corps, int32 Pas, TArray<FPoint>& Sortie)
{
	Sortie.Reset();
	if (!Corps) return;
	Ajouter(Corps, Pas, Sortie);
	// les vêtements : maillages à os visibles accrochés au corps (le visage et les cheveux n'y changent rien)
	TArray<USceneComponent*> Enfants;
	Corps->GetChildrenComponents(true, Enfants);
	for (USceneComponent* E : Enfants)
		if (const USkeletalMeshComponent* C = Cast<USkeletalMeshComponent>(E); C && C->IsVisible() && !C->bHiddenInGame && C->GetSkeletalMeshAsset()
			&& !C->GetName().Contains(TEXT("Face")))
			Ajouter(C, Pas, Sortie);
}

float VCCorps::Avance(const USkeletalMeshComponent* Corps)
{
	const FNuage* N = Corps ? Nuage(Corps->GetSkeletalMeshAsset()) : nullptr;
	if (!N || !N->S.Num()) return 0.f;
	const FReferenceSkeleton& R = Corps->GetSkeletalMeshAsset()->GetRefSkeleton();
	int32 Bassin = R.FindBoneIndex(TEXT("pelvis"));
	for (int32 i = 0; Bassin == INDEX_NONE && i < R.GetNum(); ++i)
		if (R.GetBoneName(i).ToString().EndsWith(TEXT("Pelvis"))) Bassin = i;
	if (Bassin == INDEX_NONE) return 0.f;
	// les personnages regardent +Y ; le 99e centile écarte les points isolés
	TArray<float> Y;
	for (const FSommet& S : N->S) if (S.Zone == Tronc || S.Zone == Jambes) Y.Add(S.P.Y);
	if (!Y.Num()) return 0.f;
	Y.Sort();
	return Y[int32((Y.Num() - 1) * 0.99f)] - N->Repos[Bassin].GetLocation().Y;
}

bool FVCVolume::Dedans(const FVector& P) const
{
	if (P.Z <= Min.Z || P.Z >= Max.Z) return false;
	if (!bCylindre) return P.X > Min.X && P.X < Max.X && P.Y > Min.Y && P.Y < Max.Y;
	const FVector2D C((Min.X + Max.X) * 0.5, (Min.Y + Max.Y) * 0.5);
	return (FVector2D(P.X, P.Y) - C).SizeSquared() < FMath::Square((Max.X - Min.X) * 0.5);
}

double FVCVolume::Sortie(const FVector& P, const FVector& U) const
{
	if (!Dedans(P)) return -1.0;
	double T = 1e9;
	auto Tranche = [&T](double p, double u, double a, double b)
	{
		if (u > 1e-6) T = FMath::Min(T, (b - p) / u);
		else if (u < -1e-6) T = FMath::Min(T, (a - p) / u);
	};
	Tranche(P.Z, U.Z, Min.Z, Max.Z);
	if (!bCylindre)
	{
		Tranche(P.X, U.X, Min.X, Max.X);
		Tranche(P.Y, U.Y, Min.Y, Max.Y);
	}
	else
	{
		const FVector2D C((Min.X + Max.X) * 0.5, (Min.Y + Max.Y) * 0.5), Q = FVector2D(P.X, P.Y) - C, V(U.X, U.Y);
		const double R = (Max.X - Min.X) * 0.5, a = V.SizeSquared();
		if (a > 1e-9)
		{
			const double b = FVector2D::DotProduct(Q, V), c = Q.SizeSquared() - R * R;
			T = FMath::Min(T, (-b + FMath::Sqrt(FMath::Max(0.0, b * b - a * c))) / a);
		}
	}
	return T < 1e9 ? T : -1.0;
}

double FVCVolume::Profondeur(const FVector& P) const
{
	if (!Dedans(P)) return 0.0;
	double D = FMath::Min(P.Z - Min.Z, Max.Z - P.Z);
	if (!bCylindre) return FMath::Min(D, FMath::Min(FMath::Min(P.X - Min.X, Max.X - P.X), FMath::Min(P.Y - Min.Y, Max.Y - P.Y)));
	const FVector2D C((Min.X + Max.X) * 0.5, (Min.Y + Max.Y) * 0.5);
	return FMath::Min(D, (Max.X - Min.X) * 0.5 - (FVector2D(P.X, P.Y) - C).Size());
}
