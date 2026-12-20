#include "VCSuperposition.h"

#include "Animation/AnimInstance.h"
#include "Engine/SkeletalMesh.h"
#include "ReferenceSkeleton.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCSuperposition, Log, All);

EVCGeste VCGesteDepuisId(const FString& Id)
{
	static const TMap<FString, EVCGeste> M = {
		{TEXT("hoche_la_tete"), EVCGeste::HocheLaTete}, {TEXT("secoue_la_tete"), EVCGeste::SecoueLaTete},
		{TEXT("detourne_le_regard"), EVCGeste::DetourneLeRegard}, {TEXT("croise_les_bras"), EVCGeste::CroiseLesBras},
		{TEXT("montre_du_doigt"), EVCGeste::MontreDuDoigt}, {TEXT("soupire"), EVCGeste::Soupire}, {TEXT("sourit"), EVCGeste::Sourit},
		{TEXT("rit"), EVCGeste::Rit}, {TEXT("signe_de_croix"), EVCGeste::SigneDeCroix}, {TEXT("agite_les_clefs"), EVCGeste::AgiteLesClefs},
		{TEXT("hausse_les_epaules"), EVCGeste::HausseLesEpaules}, {TEXT("se_retourne"), EVCGeste::SeRetourne},
		{TEXT("salut"), EVCGeste::Salut}, {TEXT("reflechit"), EVCGeste::Reflechit}};
	const EVCGeste* G = M.Find(Id);
	return G ? *G : EVCGeste::Aucun;
}

namespace
{
	constexpr int32 NR = int32(EVCRole::Nombre);

	FQuat Rot(float Lacet, float Tangage, float Roulis)
	{
		const FQuat Z(FVector(0, 0, 1), FMath::DegreesToRadians(Lacet));
		const FQuat X(FVector(1, 0, 0), FMath::DegreesToRadians(Tangage));
		const FQuat Y(FVector(0, 1, 0), FMath::DegreesToRadians(Roulis));
		return Z * X * Y;
	}

	float Lisse(float A, float B, float Dt, float Tau)
	{
		return A + (B - A) * (1.f - FMath::Exp(-Dt / FMath::Max(Tau, 0.001f)));
	}

	int32 Trouver(const USkeletalMeshComponent* M, const TCHAR* Nom)
	{
		int32 I = M->GetBoneIndex(FName(Nom));
		if (I == INDEX_NONE)
		{
			FString S(Nom);
			I = M->GetBoneIndex(FName(*S.Replace(TEXT(" "), TEXT("-"))));
			if (I == INDEX_NONE)
			{
				I = M->GetBoneIndex(FName(*S.Replace(TEXT(" "), TEXT("_"))));
			}
		}
		return I;
	}
}

FVCSuperposition::~FVCSuperposition()
{
	Detacher();
}

bool FVCSuperposition::Attacher(USkeletalMeshComponent* M)
{
	Detacher();
	if (!M || !M->GetSkeletalMeshAsset())
	{
		return false;
	}
	Mesh = M;
	for (int32 i = 0; i < NR; ++i)
	{
		Os[i] = INDEX_NONE;
		Cible[i] = FVector::ZeroVector;
		Actuel[i] = FVector::ZeroVector;
	}
	bOsResolus = false;
	ResoudreOs();
	if (Gabarit == EVCGabarit::Inconnu)
	{
		UE_LOG(LogVCSuperposition, Warning, TEXT("squelette inconnu : %s"), *M->GetSkeletalMeshAsset()->GetName());
		Mesh.Reset();
		return false;
	}
	Hasard.Initialize(int32(GetTypeHash(M->GetOwner() ? M->GetOwner()->GetFName() : FName(TEXT("x")))));
	ProchainClin = 1.f + Hasard.FRand() * 3.f;
	ProchaineSaccade = 0.3f + Hasard.FRand();
	ProchainDecrochage = 3.f + Hasard.FRand() * 4.f;
	Poignee = M->RegisterOnBoneTransformsFinalizedDelegate(FOnBoneTransformsFinalizedMultiCast::FDelegate::CreateRaw(this, &FVCSuperposition::SurOsFinalises));
	return Poignee.IsValid();
}

bool FVCSuperposition::AttacherVisage(USkeletalMeshComponent* Corps)
{
	if (!Corps)
	{
		return false;
	}
	if (PoigneeVisage.IsValid() && Visage.IsValid())
	{
		Visage->UnregisterOnBoneTransformsFinalizedDelegate(PoigneeVisage);
	}
	Visage = Corps;
	PoigneeVisage = Corps->RegisterOnBoneTransformsFinalizedDelegate(FOnBoneTransformsFinalizedMultiCast::FDelegate::CreateRaw(this, &FVCSuperposition::SurCorpsFinalise));
	return PoigneeVisage.IsValid();
}

void FVCSuperposition::Detacher()
{
	if (Mesh.IsValid() && Poignee.IsValid())
	{
		Mesh->UnregisterOnBoneTransformsFinalizedDelegate(Poignee);
	}
	if (Visage.IsValid() && PoigneeVisage.IsValid())
	{
		Visage->UnregisterOnBoneTransformsFinalizedDelegate(PoigneeVisage);
	}
	Poignee.Reset();
	PoigneeVisage.Reset();
	Mesh.Reset();
	Visage.Reset();
}

void FVCSuperposition::ResoudreOs()
{
	USkeletalMeshComponent* M = Mesh.Get();
	if (!M || bOsResolus)
	{
		return;
	}
	bOsResolus = true;
	struct FNoms { EVCRole R; const TCHAR* UE5; const TCHAR* RB; };
	static const FNoms Tab[] = {
		{EVCRole::Torse1, TEXT("spine_02"), TEXT("Bip01 Spine")},
		{EVCRole::Torse2, TEXT("spine_03"), TEXT("Bip01 Spine1")},
		{EVCRole::Torse3, TEXT("spine_05"), TEXT("Bip01 Spine2")},
		{EVCRole::Cou, TEXT("neck_01"), TEXT("Bip01 Neck")},
		{EVCRole::Tete, TEXT("head"), TEXT("Bip01 Head")},
		{EVCRole::EpauleG, TEXT("clavicle_l"), TEXT("Bip01 L Clavicle")},
		{EVCRole::EpauleD, TEXT("clavicle_r"), TEXT("Bip01 R Clavicle")},
		{EVCRole::BrasG, TEXT("upperarm_l"), TEXT("Bip01 L UpperArm")},
		{EVCRole::BrasD, TEXT("upperarm_r"), TEXT("Bip01 R UpperArm")},
		{EVCRole::AvBrasG, TEXT("lowerarm_l"), TEXT("Bip01 L Forearm")},
		{EVCRole::AvBrasD, TEXT("lowerarm_r"), TEXT("Bip01 R Forearm")},
		{EVCRole::MainG, TEXT("hand_l"), TEXT("Bip01 L Hand")},
		{EVCRole::MainD, TEXT("hand_r"), TEXT("Bip01 R Hand")},
		{EVCRole::OeilG, TEXT("FACIAL_L_Eye_none"), TEXT("Bip01 LEye")},
		{EVCRole::OeilD, TEXT("FACIAL_R_Eye_none"), TEXT("Bip01 REye")},
	};
	if (Trouver(M, TEXT("Bip01 Head")) != INDEX_NONE)
	{
		Gabarit = EVCGabarit::Rocketbox;
	}
	else if (Trouver(M, TEXT("head")) != INDEX_NONE && Trouver(M, TEXT("spine_03")) != INDEX_NONE)
	{
		Gabarit = EVCGabarit::UE5;
	}
	else
	{
		Gabarit = EVCGabarit::Inconnu;
		return;
	}
	for (const FNoms& N : Tab)
	{
		Os[int32(N.R)] = Trouver(M, Gabarit == EVCGabarit::Rocketbox ? N.RB : N.UE5);
	}
	if (Gabarit == EVCGabarit::Rocketbox)
	{
		OsCoinBoucheG = Trouver(M, TEXT("Bip01 LMouthCorner"));
		OsCoinBoucheD = Trouver(M, TEXT("Bip01 RMouthCorner"));
		OsSourcilIntG = Trouver(M, TEXT("Bip01 LInnerEyebrow"));
		OsSourcilIntD = Trouver(M, TEXT("Bip01 RInnerEyebrow"));
		OsSourcilExtG = Trouver(M, TEXT("Bip01 LOuterEyebrow"));
		OsSourcilExtD = Trouver(M, TEXT("Bip01 ROuterEyebrow"));
		OsPaupiereHG = Trouver(M, TEXT("Bip01 LEyeBlinkTop"));
		OsPaupiereHD = Trouver(M, TEXT("Bip01 REyeBlinkTop"));
		OsPaupiereBG = Trouver(M, TEXT("Bip01 LEyeBlinkBottom"));
		OsPaupiereBD = Trouver(M, TEXT("Bip01 REyeBlinkBottom"));
	}
}

// ------------------------------------------------------------------ commandes

void FVCSuperposition::Regarder(const FVector& Point, float Poids)
{
	PointRegard = Point;
	bRegard = true;
	PoidsRegardCible = Poids;
}

void FVCSuperposition::Geste(EVCGeste G, float Intensite, float Duree)
{
	if (G == EVCGeste::Aucun)
	{
		return;
	}
	static const TMap<int32, float> Defauts = {
		{int32(EVCGeste::HocheLaTete), 1.5f}, {int32(EVCGeste::SecoueLaTete), 1.7f}, {int32(EVCGeste::DetourneLeRegard), 2.2f}, {int32(EVCGeste::CroiseLesBras), 5.f},
		{int32(EVCGeste::MontreDuDoigt), 2.2f}, {int32(EVCGeste::Soupire), 3.2f}, {int32(EVCGeste::Sourit), 3.5f}, {int32(EVCGeste::Rit), 2.8f},
		{int32(EVCGeste::SigneDeCroix), 4.2f}, {int32(EVCGeste::AgiteLesClefs), 2.2f}, {int32(EVCGeste::HausseLesEpaules), 2.0f}, {int32(EVCGeste::SeRetourne), 2.5f},
		{int32(EVCGeste::Salut), 2.4f}, {int32(EVCGeste::Reflechit), 3.f}, {int32(EVCGeste::Ecoute), 1.2f}, {int32(EVCGeste::Parle), 1.5f}};
	for (FGesteActif& A : Gestes)
	{
		if (A.G == G)
		{
			A.T = 0.f;
			A.Intensite = Intensite;
			A.Duree = Duree > 0.f ? Duree : *Defauts.Find(int32(G));
			return;
		}
	}
	FGesteActif A;
	A.G = G;
	A.Intensite = Intensite;
	A.Duree = Duree > 0.f ? Duree : *Defauts.Find(int32(G));
	Gestes.Add(A);
}

void FVCSuperposition::ArreterGestes()
{
	Gestes.Reset();
}

bool FVCSuperposition::GesteEnCours(EVCGeste G) const
{
	for (const FGesteActif& A : Gestes)
	{
		if (A.G == G)
		{
			return true;
		}
	}
	return false;
}

void FVCSuperposition::FixerExpression(const TMap<FName, float>& Courbes, float Tau)
{
	CourbesCibles = Courbes;
	TauExpression = Tau;
}

// ------------------------------------------------------------------ calcul des cibles

float FVCSuperposition::Env(float T, float Duree, float Montee, float Descente)
{
	if (T < 0.f || T > Duree)
	{
		return 0.f;
	}
	const float A = FMath::SmoothStep(0.f, FMath::Max(Montee, 0.001f), T);
	const float D = 1.f - FMath::SmoothStep(Duree - Descente, Duree, T);
	return FMath::Min(A, D);
}

void FVCSuperposition::Ajoute(EVCRole R, float Lacet, float Tangage, float Roulis, float Poids)
{
	Cible[int32(R)] += FVector(Lacet, Tangage, Roulis) * Poids * Gain;
}

void FVCSuperposition::Contribuer(const FGesteActif& A, float Dt)
{
	const float T = A.T, D = A.Duree, I = A.Intensite;
	const float E = Env(T, D) * I;
	const float Tw = 2.f * PI;
	switch (A.G)
	{
	case EVCGeste::HocheLaTete:
	{
		// deux signes de la tête, le cou suit, les épaules à peine
		const float P = FMath::Sin(Tw * T / 0.62f);
		const float Ph = FMath::Max(-P, 0.f) * 14.f - FMath::Max(P, 0.f) * 3.f;
		Ajoute(EVCRole::Tete, 0.f, -Ph * 0.75f, 0.f, E);
		Ajoute(EVCRole::Cou, 0.f, -Ph * 0.3f, 0.f, E);
		Ajoute(EVCRole::Torse3, 0.f, -Ph * 0.08f, 0.f, E);
		break;
	}
	case EVCGeste::SecoueLaTete:
	{
		const float P = FMath::Sin(Tw * T / 0.55f);
		Ajoute(EVCRole::Tete, P * 20.f, 0.f, P * 2.f, E);
		Ajoute(EVCRole::Cou, P * 6.f, 0.f, 0.f, E);
		break;
	}
	case EVCGeste::DetourneLeRegard:
	{
		// regard et tête partent de côté et vers le bas, puis reviennent
		const float W = Env(T, D, 0.35f, 0.6f) * I;
		Ajoute(EVCRole::Tete, 26.f, -12.f, 0.f, W);
		Ajoute(EVCRole::Cou, 8.f, -3.f, 0.f, W);
		Ajoute(EVCRole::Torse3, 4.f, 0.f, 0.f, W);
		break;
	}
	case EVCGeste::CroiseLesBras:
	{
		const float W = Env(T, D, 0.6f, 0.7f) * I;
		for (int32 s = 0; s < 2; ++s)
		{
			const bool bD = s == 1;
			// le personnage regarde +Y, sa droite est -X : roulis + écarte le bras droit (rapproche le gauche du corps), lacet + tourne vers sa droite
			const float Sg = bD ? 1.f : -1.f;
			Ajoute(bD ? EVCRole::BrasD : EVCRole::BrasG, 0.f, 14.f, -Sg * 14.f, W);
			Ajoute(bD ? EVCRole::AvBrasD : EVCRole::AvBrasG, -Sg * 56.f, 86.f, 0.f, W);
			Ajoute(bD ? EVCRole::MainD : EVCRole::MainG, -Sg * 8.f, 0.f, 0.f, W);
		}
		Ajoute(EVCRole::Torse3, 0.f, 2.f, 0.f, W);
		break;
	}
	case EVCGeste::MontreDuDoigt:
	{
		const float W = Env(T, D, 0.45f, 0.5f) * I;
		Ajoute(EVCRole::BrasD, 0.f, 78.f, 4.f, W);
		Ajoute(EVCRole::AvBrasD, 0.f, 8.f, 0.f, W);
		Ajoute(EVCRole::MainD, 0.f, 0.f, 0.f, W);
		Ajoute(EVCRole::Torse3, 5.f, 0.f, 0.f, W);
		Ajoute(EVCRole::Tete, -4.f, 0.f, 0.f, W);
		break;
	}
	case EVCGeste::Soupire:
	{
		const float U = T / D;
		const float Insp = FMath::SmoothStep(0.f, 0.28f, U) * (1.f - FMath::SmoothStep(0.28f, 0.42f, U));
		const float Exp = FMath::SmoothStep(0.28f, 0.45f, U) * (1.f - FMath::SmoothStep(0.65f, 1.f, U));
		Ajoute(EVCRole::Torse2, 0.f, 3.5f, 0.f, Insp * I);
		Ajoute(EVCRole::Torse3, 0.f, 3.f, 0.f, Insp * I);
		Ajoute(EVCRole::EpauleG, 0.f, 0.f, -5.f, Insp * I);
		Ajoute(EVCRole::EpauleD, 0.f, 0.f, 5.f, Insp * I);
		Ajoute(EVCRole::Tete, 0.f, 4.f, 0.f, Insp * I);
		Ajoute(EVCRole::Torse2, 0.f, -4.5f, 0.f, Exp * I);
		Ajoute(EVCRole::Torse3, 0.f, -3.5f, 0.f, Exp * I);
		Ajoute(EVCRole::EpauleG, 0.f, 0.f, 4.f, Exp * I);
		Ajoute(EVCRole::EpauleD, 0.f, 0.f, -4.f, Exp * I);
		Ajoute(EVCRole::Tete, 0.f, -11.f, 0.f, Exp * I);
		Ajoute(EVCRole::Cou, 0.f, -4.f, 0.f, Exp * I);
		break;
	}
	case EVCGeste::Sourit:
	{
		SourireCible = FMath::Max(SourireCible, Env(T, D, 0.4f, 1.f) * I);
		Ajoute(EVCRole::Tete, 0.f, 2.f, 3.f, E * 0.5f);
		break;
	}
	case EVCGeste::Rit:
	{
		SourireCible = FMath::Max(SourireCible, Env(T, D, 0.2f, 0.7f) * I * 1.25f);
		const float P = FMath::Sin(Tw * T * 4.6f);
		Ajoute(EVCRole::Tete, 0.f, 5.f + P * 2.5f, -4.f, E);
		Ajoute(EVCRole::Torse2, 0.f, P * 1.8f, 0.f, E);
		Ajoute(EVCRole::Torse3, 0.f, P * 2.2f - 2.f, 0.f, E);
		Ajoute(EVCRole::EpauleG, 0.f, 0.f, -P * 2.f - 2.f, E);
		Ajoute(EVCRole::EpauleD, 0.f, 0.f, P * 2.f + 2.f, E);
		break;
	}
	case EVCGeste::AgiteLesClefs:
	{
		const float W = Env(T, D, 0.4f, 0.45f) * I;
		const float P = FMath::Sin(Tw * T * 5.5f);
		Ajoute(EVCRole::BrasD, 0.f, 24.f, 6.f, W);
		Ajoute(EVCRole::AvBrasD, 0.f, 88.f, 0.f, W);
		Ajoute(EVCRole::MainD, 0.f, P * 9.f, P * 16.f, W);
		break;
	}
	case EVCGeste::HausseLesEpaules:
	{
		const float W = Env(T, D, 0.3f, 0.55f) * I;
		Ajoute(EVCRole::EpauleG, 0.f, 0.f, -6.f, W);
		Ajoute(EVCRole::EpauleD, 0.f, 0.f, 6.f, W);
		Ajoute(EVCRole::BrasG, 0.f, 8.f, -3.f, W);
		Ajoute(EVCRole::BrasD, 0.f, 8.f, 3.f, W);
		Ajoute(EVCRole::AvBrasG, 0.f, 78.f, 0.f, W);
		Ajoute(EVCRole::AvBrasD, 0.f, 78.f, 0.f, W);
		Ajoute(EVCRole::MainG, 0.f, 0.f, -24.f, W);
		Ajoute(EVCRole::MainD, 0.f, 0.f, 24.f, W);
		Ajoute(EVCRole::Tete, 0.f, -3.f, 6.f, W);
		Ajoute(EVCRole::Cou, 0.f, 0.f, 3.f, W);
		break;
	}
	case EVCGeste::SigneDeCroix:
	{
		// la main droite : front, poitrine, épaule gauche, épaule droite, puis retombe
		struct FCle { float U; float BrasP, BrasR, BrasL, AvP, AvL, MainP; };
		static const FCle Cles[] = {
			{0.00f, 0.f, 0.f, 0.f, 0.f, 0.f, 0.f},
			{0.15f, 80.f, 4.f, -6.f, 112.f, -4.f, 0.f},     // front
			{0.38f, 38.f, -4.f, -2.f, 104.f, -14.f, 0.f},   // poitrine
			{0.58f, 52.f, -6.f, -18.f, 98.f, -40.f, 0.f},   // épaule gauche
			{0.78f, 50.f, 16.f, 0.f, 98.f, -8.f, 0.f},      // épaule droite
			{1.00f, 0.f, 0.f, 0.f, 0.f, 0.f, 0.f},
		};
		const float U = FMath::Clamp(T / D, 0.f, 1.f);
		int32 K = 0;
		while (K < 4 && U > Cles[K + 1].U)
		{
			++K;
		}
		const float F = FMath::SmoothStep(0.f, 1.f, (U - Cles[K].U) / (Cles[K + 1].U - Cles[K].U));
		auto Lerp = [&](float FCle::*Champ) { return FMath::Lerp(Cles[K].*Champ, Cles[K + 1].*Champ, F); };
		Ajoute(EVCRole::BrasD, Lerp(&FCle::BrasL), Lerp(&FCle::BrasP), Lerp(&FCle::BrasR), I);
		Ajoute(EVCRole::AvBrasD, Lerp(&FCle::AvL), Lerp(&FCle::AvP), 0.f, I);
		Ajoute(EVCRole::MainD, 0.f, Lerp(&FCle::MainP), 0.f, I);
		Ajoute(EVCRole::Tete, 0.f, -6.f, 0.f, Env(T, D, 0.5f, 0.6f) * I);
		break;
	}
	case EVCGeste::SeRetourne:
	{
		const float W = Env(T, D, 0.5f, 0.6f) * I;
		Ajoute(EVCRole::Tete, 30.f, 0.f, 0.f, W);
		Ajoute(EVCRole::Cou, 12.f, 0.f, 0.f, W);
		Ajoute(EVCRole::Torse3, 8.f, 0.f, 0.f, W);
		break;
	}
	case EVCGeste::Salut:
	{
		const float W = Env(T, D, 0.4f, 0.5f) * I;
		const float P = FMath::Sin(Tw * T * 2.8f);
		// main levée à hauteur d'épaule, coude légèrement écarté (le bras tendu de côté traversait Camille)
		Ajoute(EVCRole::BrasD, 0.f, 20.f, 24.f, W);
		Ajoute(EVCRole::AvBrasD, 0.f, 100.f, 0.f, W);
		Ajoute(EVCRole::MainD, 0.f, 0.f, P * 22.f, W);
		Ajoute(EVCRole::Tete, 0.f, 3.f, -2.f, W);
		break;
	}
	case EVCGeste::Reflechit:
	{
		const float W = Env(T, D, 0.6f, 0.8f) * I;
		Ajoute(EVCRole::Tete, 0.f, 0.f, 4.f, W);
		Ajoute(EVCRole::Cou, 0.f, 0.f, 2.f, W);
		break;
	}
	case EVCGeste::Ecoute:
	{
		const float P = FMath::Sin(Tw * T / 0.7f);
		Ajoute(EVCRole::Tete, 0.f, -FMath::Max(-P, 0.f) * 4.f, 0.f, E);
		break;
	}
	case EVCGeste::Parle:
	{
		// un battement de la main droite : l'avant-bras monte un peu et la main balaie
		const float W = Env(T, D, 0.3f, 0.45f) * I;
		const float P = FMath::Sin(Tw * T / 0.9f);
		Ajoute(EVCRole::BrasD, 0.f, 9.f + P * 3.f, 8.f, W);
		Ajoute(EVCRole::AvBrasD, -(6.f + P * 7.f), 32.f + P * 8.f, 0.f, W);
		Ajoute(EVCRole::MainD, 0.f, P * 6.f, P * 10.f, W);
		Ajoute(EVCRole::Tete, 0.f, -FMath::Max(-P, 0.f) * 3.f, 0.f, W);
		break;
	}
	default:
		break;
	}
}

FVector FVCSuperposition::CibleOeil() const
{
	return FVector(OeilLacet, OeilTangage, 0.f);
}

void FVCSuperposition::Calculer(float Dt)
{
	USkeletalMeshComponent* M = Mesh.Get();
	for (int32 i = 0; i < NR; ++i)
	{
		Cible[i] = FVector::ZeroVector;
	}
	Temps += Dt;
	SourireCible = 0.f;
	SourcilBasCible = 0.f;

	for (int32 i = 0; i < NR; ++i)
	{
		Cible[i] += Essai[i];
	}
	// respiration
	const float Resp = FMath::Sin(Temps * 2.f * PI * 0.27f);
	Ajoute(EVCRole::Torse2, 0.f, Resp * 0.45f, 0.f);
	Ajoute(EVCRole::Torse3, 0.f, Resp * 0.6f, 0.f);
	Ajoute(EVCRole::EpauleG, 0.f, 0.f, Resp * 0.5f);
	Ajoute(EVCRole::EpauleD, 0.f, 0.f, -Resp * 0.5f);

	// gestes
	for (int32 i = Gestes.Num() - 1; i >= 0; --i)
	{
		FGesteActif& A = Gestes[i];
		A.T += Dt;
		if (A.T > A.Duree)
		{
			Gestes.RemoveAt(i);
			continue;
		}
		Contribuer(A, Dt);
	}

	// battements de la parole et de l'écoute, au hasard
	ProchainTemps -= Dt;
	if (ProchainTemps <= 0.f)
	{
		if (bParle)
		{
			ProchainTemps = 1.0f + Hasard.FRand() * 1.6f;
			if (!GesteEnCours(EVCGeste::Parle) && Hasard.FRand() < 0.8f)
			{
				Geste(EVCGeste::Parle, 0.7f + Hasard.FRand() * 0.6f, 1.2f + Hasard.FRand() * 0.9f);
			}
		}
		else if (bEcoute)
		{
			ProchainTemps = 2.6f + Hasard.FRand() * 3.5f;
			if (Hasard.FRand() < 0.55f)
			{
				Geste(EVCGeste::Ecoute, 0.7f + Hasard.FRand() * 0.5f, 1.2f);
			}
		}
		else
		{
			ProchainTemps = 1.f;
		}
	}

	// regard
	PoidsRegard = Lisse(PoidsRegard, PoidsRegardCible, Dt, 0.25f);
	Reflexion = Lisse(Reflexion, ReflexionCible, Dt, 0.5f);
	ProchaineSaccade -= Dt;
	if (ProchaineSaccade <= 0.f)
	{
		ProchaineSaccade = 0.5f + Hasard.FRand() * 2.4f;
		SaccadeCible = FVector2D((Hasard.FRand() - 0.5f) * 6.f, (Hasard.FRand() - 0.5f) * 3.f);
	}
	Saccade.X = Lisse(Saccade.X, SaccadeCible.X, Dt, 0.06f);
	Saccade.Y = Lisse(Saccade.Y, SaccadeCible.Y, Dt, 0.06f);
	ProchainDecrochage -= Dt;
	if (DecrochageRestant > 0.f)
	{
		DecrochageRestant -= Dt;
	}
	else if (ProchainDecrochage <= 0.f)
	{
		ProchainDecrochage = 4.5f + Hasard.FRand() * 6.f;
		if (!bParle)
		{
			DecrochageRestant = 0.5f + Hasard.FRand() * 0.9f;
			const float Cote = Hasard.FRand() < 0.5f ? -1.f : 1.f;
			Decrochage = FVector2D(Cote * (10.f + Hasard.FRand() * 14.f), -4.f - Hasard.FRand() * 8.f);
		}
	}
	const float Dec = DecrochageRestant > 0.f ? 1.f : 0.f;
	DecrochageLisse = Lisse(DecrochageLisse, Dec, Dt, 0.12f);

	float Ly = 0.f, Lp = 0.f;
	if (M && bRegard && PoidsRegard > 0.001f)
	{
		const int32 Ot = Os[int32(EVCRole::Tete)];
		FVector Tete = FVector::ZeroVector;
		if (Ot != INDEX_NONE && Ot < M->GetComponentSpaceTransforms().Num())
		{
			Tete = M->GetComponentSpaceTransforms()[Ot].GetLocation();
			if (FMath::Abs(M->GetComponentSpaceTransforms()[Ot].GetScale3D().X) > 10.f)
			{
				// racine à l'échelle 100 (Rocketbox) : la position est déjà en centimètres du composant
			}
		}
		const FVector Cible_ = M->GetComponentTransform().InverseTransformPosition(PointRegard) - Tete;
		Ly = FMath::RadiansToDegrees(FMath::Atan2(-Cible_.X, Cible_.Y));
		Lp = FMath::RadiansToDegrees(FMath::Atan2(Cible_.Z, FMath::Sqrt(Cible_.X * Cible_.X + Cible_.Y * Cible_.Y)));
		if (Cible_.Y < 0.f && FMath::Abs(Ly) > 90.f)
		{
			Ly = FMath::Sign(Ly) * 90.f;   // derrière lui : il ne se tord pas, il regarde de biais
		}
		Ly = FMath::Clamp(Ly, -LacetMax_, LacetMax_);
		Lp = FMath::Clamp(Lp, -TangageMax_, TangageMax_);
	}
	// regard détourné : « il réfléchit » (vers le haut et le côté), ou décrochage bref
	const float PoidsR = PoidsRegard * (1.f - Reflexion) * (1.f - DecrochageLisse);
	float Ty = Ly * PoidsR + (Saccade.X + Decrochage.X * DecrochageLisse) * PoidsRegard;
	float Tp = Lp * PoidsR + (Saccade.Y + Decrochage.Y * DecrochageLisse) * PoidsRegard;
	Ty += Reflexion * 22.f;
	Tp += Reflexion * 7.f;
	RegardLacetTangage = FVector2D(Ty, Tp);
	// répartition : les yeux d'abord, puis la tête, le cou, le buste
	Ajoute(EVCRole::Tete, Ty * 0.42f, Tp * 0.5f, FMath::Clamp(-Ty * 0.06f, -4.f, 4.f));
	Ajoute(EVCRole::Cou, Ty * 0.16f, Tp * 0.25f, 0.f);
	Ajoute(EVCRole::Torse3, Ty * 0.07f, 0.f, 0.f);
	Ajoute(EVCRole::Torse2, Ty * 0.04f, 0.f, 0.f);
	Ajoute(EVCRole::OeilG, Ty * 0.31f, Tp * 0.25f, 0.f);
	Ajoute(EVCRole::OeilD, Ty * 0.31f, Tp * 0.25f, 0.f);
	OeilLacet = Ty * 0.4f;
	OeilTangage = Tp * 0.35f;

	// clignements (os de paupières des passants ou courbes du visage de Camille)
	if (bClignements)
	{
		ProchainClin -= Dt;
		if (TempsClin < 0.f && ProchainClin <= 0.f)
		{
			TempsClin = 0.f;
			ProchainClin = 2.2f + Hasard.FRand() * 4.2f;
		}
		if (TempsClin >= 0.f)
		{
			TempsClin += Dt;
			const float D = 0.2f;
			const float U = TempsClin / D;
			EtatClin = U < 0.35f ? U / 0.35f : FMath::Max(0.f, 1.f - (U - 0.35f) / 0.65f);
			if (TempsClin > D)
			{
				TempsClin = -1.f;
				EtatClin = 0.f;
			}
		}
	}

	// os de visage des passants : lissage
	Sourire = Lisse(Sourire, SourireCible, Dt, 0.25f);
	SourcilBas = Lisse(SourcilBas, SourcilBasCible, Dt, 0.3f);
	Clin = EtatClin;

	// ressorts
	for (int32 i = 0; i < NR; ++i)
	{
		const EVCRole R = EVCRole(i);
		float Tau = 0.11f;
		if (R == EVCRole::OeilG || R == EVCRole::OeilD)
		{
			Tau = 0.045f;
		}
		else if (R == EVCRole::Tete)
		{
			Tau = 0.14f;
		}
		else if (R == EVCRole::Cou || R == EVCRole::Torse1 || R == EVCRole::Torse2 || R == EVCRole::Torse3)
		{
			Tau = 0.2f;
		}
		Actuel[i].X = Lisse(Actuel[i].X, Cible[i].X, Dt, Tau);
		Actuel[i].Y = Lisse(Actuel[i].Y, Cible[i].Y, Dt, Tau);
		Actuel[i].Z = Lisse(Actuel[i].Z, Cible[i].Z, Dt, Tau);
	}

	// courbes du visage de Camille
	for (TPair<FName, float>& P : CourbesActuelles)
	{
		const float* C = CourbesCibles.Find(P.Key);
		P.Value = Lisse(P.Value, C ? *C : 0.f, Dt, TauExpression);
	}
	for (const TPair<FName, float>& P : CourbesCibles)
	{
		if (!CourbesActuelles.Contains(P.Key))
		{
			CourbesActuelles.Add(P.Key, Lisse(0.f, P.Value, Dt, TauExpression));
		}
	}
}

void FVCSuperposition::Tick(float Dt)
{
	if (!Mesh.IsValid())
	{
		return;
	}
	Dt = FMath::Clamp(Dt, 0.f, 0.1f);
	Calculer(Dt);
}

// ------------------------------------------------------------------ application aux os

void FVCSuperposition::SurOsFinalises()
{
	USkeletalMeshComponent* M = Mesh.Get();
	if (!M)
	{
		return;
	}
	TArray<FTransform>& CS = const_cast<TArray<FTransform>&>(M->GetComponentSpaceTransforms());
	const int32 N = CS.Num();
	if (N == 0 || !M->GetSkeletalMeshAsset())
	{
		return;
	}
	struct FEntree { int32 Os; FQuat Q; FVector Dep; };
	TArray<FEntree, TInlineAllocator<24>> E;
	auto AjouteRole = [&](EVCRole R)
	{
		const int32 O = Os[int32(R)];
		if (O == INDEX_NONE || O >= N)
		{
			return;
		}
		const FVector& V = Actuel[int32(R)];
		if (FMath::Abs(V.X) + FMath::Abs(V.Y) + FMath::Abs(V.Z) < 0.01f)
		{
			return;
		}
		E.Add({O, Rot(V.X, V.Y, V.Z), FVector::ZeroVector});
	};
	for (int32 i = 0; i < NR; ++i)
	{
		AjouteRole(EVCRole(i));
	}
	// os de visage des passants (translations dans le repère du composant, en centimètres)
	if (Gabarit == EVCGabarit::Rocketbox)
	{
		auto Dep = [&](int32 O, const FVector& D)
		{
			if (O != INDEX_NONE && O < N && D.SizeSquared() > 1e-6f)
			{
				E.Add({O, FQuat::Identity, D});
			}
		};
		const float S = Sourire;
		Dep(OsCoinBoucheG, FVector(0.55f, -0.15f, 0.5f) * S);
		Dep(OsCoinBoucheD, FVector(-0.55f, -0.15f, 0.5f) * S);
		const float B = SourcilBas;
		Dep(OsSourcilIntG, FVector(0.f, 0.f, -0.45f) * B);
		Dep(OsSourcilIntD, FVector(0.f, 0.f, -0.45f) * B);
		Dep(OsPaupiereHG, FVector(0.f, 0.f, -0.35f) * Clin);
		Dep(OsPaupiereHD, FVector(0.f, 0.f, -0.35f) * Clin);
		Dep(OsPaupiereBG, FVector(0.f, 0.f, 0.12f) * Clin);
		Dep(OsPaupiereBD, FVector(0.f, 0.f, 0.12f) * Clin);
	}
	if (E.Num() == 0)
	{
		return;
	}
	E.Sort([](const FEntree& A, const FEntree& B) { return A.Os < B.Os; });
	const FReferenceSkeleton& Ref = M->GetSkeletalMeshAsset()->GetRefSkeleton();
	const int32 Debut = E[0].Os;
	TArray<FTransform> D;
	TArray<bool> aD;
	D.SetNum(N);
	aD.Init(false, N);
	int32 K = 0;
	for (int32 i = Debut; i < N; ++i)
	{
		const int32 P = Ref.GetParentIndex(i);
		const bool bHerite = P >= 0 && aD[P];
		FQuat Q = FQuat::Identity;
		FVector Dep = FVector::ZeroVector;
		bool bPropre = false;
		while (K < E.Num() && E[K].Os == i)
		{
			Q = E[K].Q * Q;
			Dep += E[K].Dep;
			bPropre = true;
			++K;
		}
		if (!bHerite && !bPropre)
		{
			continue;
		}
		FTransform New = bHerite ? CS[i] * D[P] : CS[i];
		if (bPropre)
		{
			New.SetRotation((Q * New.GetRotation()).GetNormalized());
			New.AddToTranslation(Dep);
		}
		D[i] = CS[i].Inverse() * New;
		aD[i] = true;
		CS[i] = New;
	}
	// D[i] est exprimé dans l'ancien repère de l'os : les fils utilisent l'ancien CS[c] * D[p] ; CS[i] a déjà été remplacé, mais
	// les fils sont traités après leur parent et lisent leur propre CS, resté intact : voir ci-dessus.
}

void FVCSuperposition::SurCorpsFinalise()
{
	USkeletalMeshComponent* C = Visage.Get();
	UAnimInstance* A = C ? C->GetAnimInstance() : nullptr;
	if (!A)
	{
		return;
	}
	// regard (courbes des yeux), clignement, expression
	TMap<FName, float> Sortie = CourbesActuelles;
	auto Max = [&](const TCHAR* Nom, float V)
	{
		float& R = Sortie.FindOrAdd(FName(Nom));
		R = FMath::Max(R, V);
	};
	const float Emax = 28.f;
	const float Pw = PoidsRegard;
	const float Ly = FMath::Clamp(OeilLacet, -Emax, Emax) / Emax;
	const float Lp = FMath::Clamp(OeilTangage, -Emax, Emax) / Emax;
	if (Pw > 0.01f)
	{
		// lacet + : vers la droite du personnage (-X)
		Max(TEXT("CTRL_expressions_eyeLookRightL"), FMath::Max(Ly, 0.f));
		Max(TEXT("CTRL_expressions_eyeLookRightR"), FMath::Max(Ly, 0.f));
		Max(TEXT("CTRL_expressions_eyeLookLeftL"), FMath::Max(-Ly, 0.f));
		Max(TEXT("CTRL_expressions_eyeLookLeftR"), FMath::Max(-Ly, 0.f));
		Max(TEXT("CTRL_expressions_eyeLookUpL"), FMath::Max(Lp, 0.f));
		Max(TEXT("CTRL_expressions_eyeLookUpR"), FMath::Max(Lp, 0.f));
		Max(TEXT("CTRL_expressions_eyeLookDownL"), FMath::Max(-Lp, 0.f));
		Max(TEXT("CTRL_expressions_eyeLookDownR"), FMath::Max(-Lp, 0.f));
	}
	if (Clin > 0.001f)
	{
		Max(TEXT("CTRL_expressions_eyeBlinkL"), Clin);
		Max(TEXT("CTRL_expressions_eyeBlinkR"), Clin);
	}
	for (const TPair<FName, float>& P : Sortie)
	{
		A->AddCurveValue(P.Key, P.Value);
	}
}

FString FVCSuperposition::Resume() const
{
	return FString::Printf(TEXT("tete (%.1f, %.1f, %.1f) regard (%.1f, %.1f) poids %.2f gestes %d sourire %.2f"), Actuel[int32(EVCRole::Tete)].X, Actuel[int32(EVCRole::Tete)].Y,
		Actuel[int32(EVCRole::Tete)].Z, RegardLacetTangage.X, RegardLacetTangage.Y, PoidsRegard, Gestes.Num(), Sourire);
}

bool FVCSuperposition::PositionTete(FVector& Pos) const
{
	const USkeletalMeshComponent* M = Mesh.Get();
	const int32 O = Os[int32(EVCRole::Tete)];
	if (!M || O == INDEX_NONE || O >= M->GetComponentSpaceTransforms().Num())
	{
		return false;
	}
	Pos = M->GetComponentTransform().TransformPosition(M->GetComponentSpaceTransforms()[O].GetLocation());
	return true;
}
