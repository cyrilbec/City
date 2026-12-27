// Voir VCCorps.h.
#include "VCCorps.h"
#include "Kismet/GameplayStatics.h"
#include "Camera/PlayerCameraManager.h"
#include "UObject/UObjectIterator.h"
#include "ClothingSystemRuntimeTypes.h"
#include "ChaosClothAsset/ClothComponent.h"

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

	void Ajouter(const USkeletalMeshComponent* C, int32 Pas, TArray<VCCorps::FPoint>& Sortie, bool bRepos)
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
					Peau[B] = bRepos ? C->GetComponentTransform() : N->Repos[B].Inverse() * C->GetBoneTransform(B);     // suit aussi le meneur de pose d'un vêtement
				}
				P += Peau[B].TransformPosition(FVector(S.P)) * S.W[k];
			}
			Sortie.Add({ P, S.Zone });
		}
	}
}

void VCCorps::Points(const USkeletalMeshComponent* Corps, int32 Pas, TArray<FPoint>& Sortie, bool bRepos)
{
	Sortie.Reset();
	if (!Corps) return;
	Ajouter(Corps, Pas, Sortie, bRepos);
	// les vêtements : maillages à os visibles accrochés au corps (le visage et les cheveux n'y changent rien)
	TArray<USceneComponent*> Enfants;
	Corps->GetChildrenComponents(true, Enfants);
	for (USceneComponent* E : Enfants)
		if (const USkeletalMeshComponent* C = Cast<USkeletalMeshComponent>(E); C && C->IsVisible() && !C->bHiddenInGame && C->GetSkeletalMeshAsset()
			&& !C->GetName().Contains(TEXT("Face")))
			Ajouter(C, Pas, Sortie, bRepos);
}

void VCCorps::Tissus(const USkeletalMeshComponent* Corps, TArray<FPoint>& Sortie)
{
	if (!Corps) return;
	TArray<USceneComponent*> Enfants;
	Corps->GetChildrenComponents(true, Enfants);
	for (USceneComponent* E : Enfants)
	{
		const USkinnedMeshComponent* C = Cast<USkinnedMeshComponent>(E);
		if (!C || E->IsA<USkeletalMeshComponent>() || !C->IsVisible() || C->bHiddenInGame) continue;
		// le calcul du tissu court à côté : tant qu'il n'est pas fini le composant ne donne rien
		if (UChaosClothComponent* T = Cast<UChaosClothComponent>(const_cast<USkinnedMeshComponent*>(C))) T->WaitForExistingParallelClothSimulation_GameThread();
		TMap<int32, FClothSimulData> Donnees;
		FMatrix Monde;
		float Poids = 0.f;
		C->GetUpdateClothSimulationData_AnyThread(Donnees, Monde, Poids);
		for (const TPair<int32, FClothSimulData>& D : Donnees)
		{
			const FTransform T = D.Value.ComponentRelativeTransform * C->GetComponentTransform();
			for (const FVector3f& P : D.Value.Positions) Sortie.Add({ T.TransformPosition(FVector(P)), Tissu });
		}
	}
}

void VCCorps::Cou(const UWorld* Monde, float Temps, FString& Journal, const FString& Etat)
{
	const APlayerCameraManager* J = UGameplayStatics::GetPlayerCameraManager(Monde, 0);
	if (!J) return;
	auto Trouve = [](const FReferenceSkeleton& R, std::initializer_list<const TCHAR*> Noms)
	{
		for (const TCHAR* N : Noms) if (const int32 I = R.FindBoneIndex(FName(N)); I != INDEX_NONE) return I;
		return int32(INDEX_NONE);
	};
	for (TObjectIterator<USkeletalMeshComponent> It; It; ++It)
	{
		const USkeletalMeshComponent* C = *It;
		if (C->GetWorld() != Monde || !C->IsRegistered() || !IsValid(C->GetOwner()) || C->GetOwner()->IsActorBeingDestroyed() || !C->GetSkeletalMeshAsset()) continue;
		if (FVector::DistSquared(C->GetComponentLocation(), J->GetCameraLocation()) > FMath::Square(3000.0)) continue;
		const FReferenceSkeleton& R = C->GetSkeletalMeshAsset()->GetRefSkeleton();
		const int32 H = Trouve(R, { TEXT("head"), TEXT("Bip01-Head"), TEXT("Bip01_Head"), TEXT("Bip01 Head") });
		const int32 N = Trouve(R, { TEXT("neck_01"), TEXT("Bip01-Neck"), TEXT("Bip01_Neck"), TEXT("Bip01 Neck") });
		const int32 N2 = Trouve(R, { TEXT("neck_02") });
		const int32 B = Trouve(R, { TEXT("spine_05"), TEXT("Bip01-Spine2"), TEXT("Bip01_Spine2"), TEXT("Bip01 Spine2"), TEXT("spine_03") });
		const int32 Eg = Trouve(R, { TEXT("upperarm_l"), TEXT("Bip01-L-UpperArm"), TEXT("Bip01_L_UpperArm"), TEXT("Bip01 L UpperArm") });
		const int32 Ed = Trouve(R, { TEXT("upperarm_r"), TEXT("Bip01-R-UpperArm"), TEXT("Bip01_R_UpperArm"), TEXT("Bip01 R UpperArm") });
		if (H < 0 || N < 0 || B < 0 || Eg < 0 || Ed < 0) continue;
		auto Repos = [&R](int32 I) { FTransform T = R.GetRefBonePose()[I]; for (I = R.GetParentIndex(I); I >= 0; I = R.GetParentIndex(I)) T = T * R.GetRefBonePose()[I]; return T; };
		const FTransform Cm = C->GetComponentTransform();
		auto Ici = [&](int32 I) { return C->GetBoneTransform(I, Cm); };
		const FTransform Th = Ici(H), Tn = Ici(N), Tb = Ici(B), Rh = Repos(H), Rn = Repos(N), Rb = Repos(B);
		const double S = Cm.GetScale3D().X;
		const double L = N2 >= 0 ? FVector::Dist(Tn.GetLocation(), Ici(N2).GetLocation()) + FVector::Dist(Ici(N2).GetLocation(), Th.GetLocation()) : FVector::Dist(Tn.GetLocation(), Th.GetLocation());
		const double L0 = (N2 >= 0 ? FVector::Dist(Rn.GetLocation(), Repos(N2).GetLocation()) + FVector::Dist(Repos(N2).GetLocation(), Rh.GetLocation()) : FVector::Dist(Rn.GetLocation(), Rh.GetLocation())) * S;
		const double E = FVector::Dist((Ici(Eg).GetLocation() + Ici(Ed).GetLocation()) * 0.5, Th.GetLocation());
		const double E0 = FVector::Dist((Repos(Eg).GetLocation() + Repos(Ed).GetLocation()) * 0.5, Rh.GetLocation()) * S;
		// flexion du cou : angle entre buste -> cou et cou -> tête, moins celui du repos ; puis la tête par rapport au buste (angle total et vrille
		// autour de l'axe du cou)
		auto Angle = [](const FVector& U, const FVector& V) { return FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(U.GetSafeNormal() | V.GetSafeNormal(), -1.0, 1.0))); };
		const double Flex = Angle(Tn.GetLocation() - Tb.GetLocation(), Th.GetLocation() - Tn.GetLocation()) - Angle(Rn.GetLocation() - Rb.GetLocation(), Rh.GetLocation() - Rn.GetLocation());
		const FQuat Rel = Tb.GetRotation().Inverse() * Th.GetRotation(), Rel0 = Rb.GetRotation().Inverse() * Rh.GetRotation();
		FQuat Delta = Rel * Rel0.Inverse();                       // repère du buste
		const FVector Axe = Tb.GetRotation().UnrotateVector(Th.GetLocation() - Tn.GetLocation()).GetSafeNormal();
		FQuat Sw, Tw;
		Delta.ToSwingTwist(Axe, Sw, Tw);
		const double Vrille = FMath::RadiansToDegrees(FMath::UnwindRadians(Tw.GetAngle()));
		// un visage à part : son cou doit rester sur celui du corps qui le porte
		double Ecart = 0.0;
		if (const USkeletalMeshComponent* P = Cast<USkeletalMeshComponent>(C->GetAttachParent()))
			if (const FName Nom = C->GetBoneName(N); P->GetBoneIndex(Nom) != INDEX_NONE) Ecart = FVector::Dist(P->GetBoneLocation(Nom), Tn.GetLocation());
		// ce que chaque articulation ajoute au repos (degrés) : buste-cou, cou-cou, cou-tête
		auto Joint = [&](int32 A, int32 B_) { return A < 0 || B_ < 0 ? 0.0 : FMath::RadiansToDegrees((Ici(A).GetRotation().Inverse() * Ici(B_).GetRotation()).AngularDistance(Repos(A).GetRotation().Inverse() * Repos(B_).GetRotation())); };
		// et les clavicules par rapport au buste (chez les Rocketbox elles sont portées par le cou)
		const int32 Cl = Trouve(R, { TEXT("clavicle_l"), TEXT("Bip01-L-Clavicle"), TEXT("Bip01_L_Clavicle"), TEXT("Bip01 L Clavicle") });
		Journal += FString::Printf(TEXT("%.0f\t%.0f\t%.0f\t%.0f\t"), Joint(B, N), N2 >= 0 ? Joint(N, N2) : 0.0, Joint(N2 >= 0 ? N2 : N, H), Joint(B, Cl));
		// la tenue du dos, vue de profil (degrés depuis la verticale, positif vers l'avant) : bas du dos, haut du dos, cou ; et l'avancée des
		// épaules sur la base du cou (cm) ; chaque valeur suivie de celle du repos
		const int32 Pv = Trouve(R, { TEXT("pelvis"), TEXT("Bip01-Pelvis"), TEXT("Bip01_Pelvis"), TEXT("Bip01 Pelvis") });
		const int32 Mi = Trouve(R, { TEXT("spine_03"), TEXT("Bip01-Spine1"), TEXT("Bip01_Spine1"), TEXT("Bip01 Spine1") });
		if (Pv < 0 || Mi < 0) continue;
		const FVector Devant = Cm.TransformVectorNoScale(FVector(0, 1, 0)).GetSafeNormal(), Haut = Cm.TransformVectorNoScale(FVector(0, 0, 1)).GetSafeNormal();
		auto Incl = [&](const FVector& V, const FVector& F, const FVector& Z) { return FMath::RadiansToDegrees(FMath::Atan2(V | F, V | Z)); };
		const FVector F0(0, 1, 0), Z0(0, 0, 1);
		Journal += FString::Printf(TEXT("%s\t%.1f\t%.1f\t%.1f\t%.1f\t%.1f\t%.1f\t%.1f\t%.1f\t"), *Etat,
			Incl(Ici(Mi).GetLocation() - Ici(Pv).GetLocation(), Devant, Haut), Incl(Repos(Mi).GetLocation() - Repos(Pv).GetLocation(), F0, Z0),
			Incl(Tn.GetLocation() - Ici(Mi).GetLocation(), Devant, Haut), Incl(Rn.GetLocation() - Repos(Mi).GetLocation(), F0, Z0),
			Incl(Th.GetLocation() - Tn.GetLocation(), Devant, Haut), Incl(Rh.GetLocation() - Rn.GetLocation(), F0, Z0),
			((Ici(Eg).GetLocation() + Ici(Ed).GetLocation()) * 0.5 - Tn.GetLocation()) | Devant, (((Repos(Eg).GetLocation() + Repos(Ed).GetLocation()) * 0.5 - Rn.GetLocation()) | F0) * S);
		Journal += FString::Printf(TEXT("%.3f\t%s\t%s\t%.2f\t%.2f\t%.2f\t%.2f\t%.2f\t%.2f\t%.1f\t%.1f\t%.1f\t%.2f\n"), Temps, *(C->GetOwner()->GetName() + (C->IsVisible() && !C->bHiddenInGame ? TEXT("") : TEXT(" (cache)"))), *(C->GetName() + TEXT(" ") + C->GetSkeletalMeshAsset()->GetName()), L, L0,
			FVector::Dist(Tb.GetLocation(), Th.GetLocation()), FVector::Dist(Rb.GetLocation(), Rh.GetLocation()) * S, E, E0, Flex, Delta.GetAngle() * 180.0 / PI > 180.0 ? 360.0 - Delta.GetAngle() * 180.0 / PI : Delta.GetAngle() * 180.0 / PI, Vrille, Ecart);
	}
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

double FVCVolume::Distance(const FVector& P) const
{
	if (!bCylindre)
	{
		const FVector Q(FMath::Clamp(P.X, Min.X, Max.X), FMath::Clamp(P.Y, Min.Y, Max.Y), FMath::Clamp(P.Z, Min.Z, Max.Z));
		return FVector::Dist(P, Q);
	}
	const FVector2D C((Min.X + Max.X) * 0.5, (Min.Y + Max.Y) * 0.5);
	const double R = FMath::Max(0.0, (FVector2D(P.X, P.Y) - C).Size() - (Max.X - Min.X) * 0.5);
	const double H = FMath::Max3(0.0, Min.Z - P.Z, P.Z - Max.Z);
	return FMath::Sqrt(R * R + H * H);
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
