// Regard de Camille et des passants (chantier M3) : voir VCRegard.h et docs/UNREAL.md, « Regard de Camille et des passants ».
#include "VCRegard.h"

#include "Animation/AnimInstance.h"
#include "Animation/AnimSequence.h"
#include "Animation/Skeleton.h"
#include "Components/ChildActorComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialParameterCollection.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "ReferenceSkeleton.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "UObject/UnrealType.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCRegard, Log, All);

static TAutoConsoleVariable<int32> CVarRegard(TEXT("vc.regard"), 1, TEXT("Regard de Camille (M3) : 1 actif, 0 coupé (tête et yeux reviennent devant elle)."));
static TAutoConsoleVariable<int32> CVarRegardPassants(TEXT("vc.regard.passants"), 1, TEXT("Coups d'oeil des passants vers Camille (M3) : 1 actif, 0 coupé."));
static TAutoConsoleVariable<float> CVarRegardPart(TEXT("vc.regard.part"), 0.3f, TEXT("Part des marcheurs qui regardent Camille en la croisant (0..1, empreinte du nom)."));
static TAutoConsoleVariable<int32> CVarRegardJournal(TEXT("vc.regard.journal"), 0, TEXT("Regard (M3) : 1 = chaque cible choisie et chaque fin dans le journal."));
static TAutoConsoleVariable<int32> CVarSalut(TEXT("vc.salut"), 1, TEXT("Saluts (M7) : un passant qui regarde Camille pendant qu'elle le regarde hoche la tête ou fait un signe de la main ; 0 coupé."));
static TAutoConsoleVariable<float> CVarSalutHoche(TEXT("vc.salut.hoche"), 0.6f, TEXT("Saluts (M7) : part des passants qui regardent Camille et hochent la tête quand elle les regarde (empreinte du nom)."));
static TAutoConsoleVariable<float> CVarSalutSigne(TEXT("vc.salut.signe"), 0.25f, TEXT("Saluts (M7) : part qui fait un signe de la main (main libre ; sinon hochement)."));
static TAutoConsoleVariable<float> CVarSalutMutuel(TEXT("vc.salut.mutuel"), 1.5f, TEXT("Saluts (M7) : bonus de score d'un passant qui regarde Camille (elle lui rend son regard)."));
static TAutoConsoleVariable<float> CVarSalutFace(TEXT("vc.salut.face"), 22.f, TEXT("Saluts (lot 3) : un passant qui la regarde croise son regard si elle le regarde OU si son regard (corps, tête, yeux) passe à moins de N degrés de lui, à moins de 4,5 m."));
extern TAutoConsoleVariable<int32> CVarLot3;           // VCVivant.cpp : quartier vivant, lot 3

namespace
{
	constexpr float LACET_TETE = 70.f;       // tête + cou par rapport au buste
	constexpr float SEUIL_BUSTE = 45.f;      // le buste ne suit qu'au-delà
	constexpr float BUSTE_MAX = 22.f;
	constexpr float YEUX_LACET = 28.f;
	constexpr float YEUX_TANGAGE = 20.f;
	constexpr float LIMITE_CHOIX = 100.f;    // au-delà, une cible n'est pas choisie
	constexpr float LIMITE_SUIVI = 118.f;    // au-delà, le regard est abandonné

	FQuat Rz(float D) { return FQuat(FVector(0, 0, 1), FMath::DegreesToRadians(D)); }
	FQuat Rx(float D) { return FQuat(FVector(1, 0, 0), FMath::DegreesToRadians(D)); }

	/** Rotation à ajouter (repère du composant) à un os dont le parent a déjà reçu (Yp, Pp) pour que l'os porte en tout (Y, P). */
	FQuat Delta(float Y, float P, float Yp, float Pp)
	{
		return Rz(Y) * Rx(P) * Rx(-Pp) * Rz(-Yp);
	}

	/** Ressort critique (solution exacte, stable pour tout pas de temps). */
	void Ressort(float& X, float& V, float Cible, float Omega, float Dt)
	{
		const float Y = X - Cible;
		const float E = FMath::Exp(-Omega * Dt);
		const float Tmp = (V + Omega * Y) * Dt;
		X = Cible + (Y + Tmp) * E;
		V = (V - Omega * Tmp) * E;
	}

	/** Lacet (+ vers la droite du personnage) et tangage (+ vers le haut), en degrés, d'un point vu depuis Origine, dans le repère d'un composant
	 *  dont le personnage regarde +Y (sa droite est -X). */
	FVector2D Angles(const FTransform& Comp, const FVector& OrigineCS, const FVector& PointMonde)
	{
		const FVector C = Comp.InverseTransformPosition(PointMonde) - OrigineCS;
		return FVector2D(FMath::RadiansToDegrees(FMath::Atan2(-C.X, C.Y)), FMath::RadiansToDegrees(FMath::Atan2(C.Z, FMath::Sqrt(C.X * C.X + C.Y * C.Y))));
	}

	FIntPoint CaseP(const FVector& P) { return FIntPoint((int32)FMath::FloorToInt(P.X / 400.0), (int32)FMath::FloorToInt(P.Y / 400.0)); }

	const TCHAR* NomGenre(uint8 G)
	{
		static const TCHAR* N[] = { TEXT("aucun"), TEXT("passant"), TEXT("musicien"), TEXT("vitrine"), TEXT("caleche"), TEXT("oiseau"), TEXT("essai") };
		return G < UE_ARRAY_COUNT(N) ? N[G] : TEXT("?");
	}

#if WITH_EDITOR
	FString Nom(const AActor* A) { return A ? A->GetActorLabel() : FString(); }
#else
	FString Nom(const AActor* A) { return A ? A->GetName() : FString(); }
#endif

	/** Part fixe d'un acteur (0..1), empreinte de son nom avec un multiplicateur propre à l'usage. */
	float Part(const AActor* A, uint32 Mul)
	{
		const uint32 H = FCrc::StrCrc32(*A->GetName()) * Mul;
		return float((H >> 8) % 10000u) / 10000.f;
	}
}

FQuat VCOs::Delta(float Y, float P, float Yp, float Pp) { return ::Delta(Y, P, Yp, Pp); }
void VCOs::Ressort(float& X, float& V, float Cible, float Omega, float Dt) { ::Ressort(X, V, Cible, Omega, Dt); }
FVector2D VCOs::Angles(const FTransform& Comp, const FVector& OrigineCS, const FVector& PointMonde) { return ::Angles(Comp, OrigineCS, PointMonde); }
int32 VCOs::Os(const USkeletalMeshComponent* M, const TCHAR* N) { return FVCRegard::OsRBPublic(M, N); }

void VCOs::Tourne(USkeletalMeshComponent* M, TArray<TPair<int32, FQuat>, TInlineAllocator<8>>& E)
{
	if (!M || !M->GetSkeletalMeshAsset() || E.Num() == 0) return;
	TArray<FTransform>& CS = const_cast<TArray<FTransform>&>(M->GetComponentSpaceTransforms());
	const int32 N = CS.Num();
	E.RemoveAll([N](const TPair<int32, FQuat>& X) { return X.Key == INDEX_NONE || X.Key >= N; });
	if (E.Num() == 0) return;
	E.Sort([](const TPair<int32, FQuat>& A, const TPair<int32, FQuat>& B) { return A.Key < B.Key; });
	// propagation aux descendants (même méthode que la surcouche D4) : D[i] = ancien^-1 * nouveau ; un fils reçoit CS * D[parent]
	const FReferenceSkeleton& Ref = M->GetSkeletalMeshAsset()->GetRefSkeleton();
	TArray<FTransform, TInlineAllocator<128>> D;
	TArray<bool, TInlineAllocator<128>> aD;
	D.SetNum(N);
	aD.Init(false, N);
	int32 K = 0;
	for (int32 i = E[0].Key; i < N; ++i)
	{
		const int32 Pi = Ref.GetParentIndex(i);
		const bool bHerite = Pi >= 0 && Pi < N && aD[Pi];
		FQuat Q = FQuat::Identity;
		bool bPropre = false;
		while (K < E.Num() && E[K].Key == i)
		{
			Q = E[K].Value * Q;
			bPropre = true;
			++K;
		}
		if (!bHerite && !bPropre) continue;
		FTransform New = bHerite ? CS[i] * D[Pi] : CS[i];
		if (bPropre) New.SetRotation((Q * New.GetRotation()).GetNormalized());
		D[i] = CS[i].Inverse() * New;
		aD[i] = true;
		CS[i] = New;
	}
}

void VCOs::CopieClip(USkeletalMeshComponent* M, const UAnimSequence* Seq, const TArray<int32>& OsM, const TArray<int32>& OsS, double T, float W)
{
	if (!M || !Seq || !M->GetSkeletalMeshAsset() || OsM.Num() == 0 || OsM.Num() != OsS.Num() || W < 1e-3f) return;
	TArray<FTransform>& CS = const_cast<TArray<FTransform>&>(M->GetComponentSpaceTransforms());
	const int32 N = CS.Num();
	const FReferenceSkeleton& Ref = M->GetSkeletalMeshAsset()->GetRefSkeleton();
	// rotations locales d'origine (toutes, avant de rien changer), puis reconstruction de haut en bas
	TArray<FTransform, TInlineAllocator<48>> Loc;
	Loc.SetNum(OsM.Num());
	for (int32 k = 0; k < OsM.Num(); ++k)
	{
		const int32 i = OsM[k], Pi = Ref.GetParentIndex(i);
		if (i >= N || Pi < 0 || Pi >= N) return;
		Loc[k] = CS[i].GetRelativeTransform(CS[Pi]);
	}
	const FAnimExtractContext Ctx(T, false);
	for (int32 k = 0; k < OsM.Num(); ++k)
	{
		const int32 i = OsM[k], Pi = Ref.GetParentIndex(i);
		if (OsS[k] != INDEX_NONE)
		{
			FTransform A;
			Seq->GetBoneTransform(A, FSkeletonPoseBoneIndex(OsS[k]), Ctx, false);
			Loc[k].SetRotation(FQuat::Slerp(Loc[k].GetRotation(), A.GetRotation(), W).GetNormalized());
		}
		CS[i] = Loc[k] * CS[Pi];
	}
}

FVCRegard::~FVCRegard()
{
	if (Corps.IsValid() && PoigneeCorps.IsValid())
	{
		Corps->UnregisterOnBoneTransformsFinalizedDelegate(PoigneeCorps);
	}
	for (FCoup& C : Coups)
	{
		LacherPassant(C);
	}
}

bool FVCRegard::EstRegardeur(const AActor* A)
{
	if (!A) return false;
	const uint32 H = FCrc::StrCrc32(*A->GetName()) * 2654435761u;
	return float(H % 10000u) / 10000.f < FMath::Clamp(CVarRegardPart.GetValueOnGameThread(), 0.f, 1.f);
}

int32 FVCRegard::OsRB(const USkeletalMeshComponent* M, const TCHAR* N)
{
	int32 I = M->GetBoneIndex(FName(N));
	if (I == INDEX_NONE)
	{
		const FString S(N);
		I = M->GetBoneIndex(FName(*S.Replace(TEXT(" "), TEXT("-"))));
		if (I == INDEX_NONE) I = M->GetBoneIndex(FName(*S.Replace(TEXT(" "), TEXT("_"))));
	}
	return I;
}

// ------------------------------------------------------------------ Camille et données

bool FVCRegard::TrouverCamille(UWorld* W)
{
	APawn* P = UGameplayStatics::GetPlayerPawn(W, 0);
	if (P && P == Pion.Get() && Corps.IsValid())
	{
		return true;
	}
	if (Horloge < ProchaineRecherche) return false;
	ProchaineRecherche = Horloge + 2.0;
	if (Corps.IsValid() && PoigneeCorps.IsValid()) Corps->UnregisterOnBoneTransformsFinalizedDelegate(PoigneeCorps);
	PoigneeCorps.Reset();
	Corps.Reset();
	Enfant.Reset();
	Pion = P;
	if (!P) return false;
	TInlineComponentArray<UChildActorComponent*> Enfants(P);
	for (UChildActorComponent* C : Enfants)
	{
		AActor* F = C ? C->GetChildActor() : nullptr;
		if (!F) continue;
		TInlineComponentArray<USkeletalMeshComponent*> Ms(F);
		for (USkeletalMeshComponent* M : Ms)
		{
			if (M && M->GetFName() == FName(TEXT("Body")))
			{
				Corps = M;
				Enfant = F;
			}
		}
	}
	if (!Corps.IsValid())
	{
		return false;
	}
	PoigneeCorps = Corps->RegisterOnBoneTransformsFinalizedDelegate(FOnBoneTransformsFinalizedMultiCast::FDelegate::CreateRaw(this, &FVCRegard::SurCorpsFinalise));
	ClasseAbp = nullptr;
	const FVector Av = Corps->GetComponentTransform().TransformVectorNoScale(FVector(0, 1, 0));
	UE_LOG(LogVCRegard, Log, TEXT("Camille trouvée (%s) ; avant du corps (+Y) . avant du pion = %.2f"), *Nom(Enfant.Get()), FVector::DotProduct(Av.GetSafeNormal2D(), P->GetActorForwardVector().GetSafeNormal2D()));
	return true;
}

void FVCRegard::ChargerPoints()
{
	if (bPointsLus) return;
	bPointsLus = true;
	const FString F = FPaths::Combine(FPaths::ProjectDir(), TEXT("Data"), TEXT("regard_cibles.json"));
	FString Texte;
	if (!FFileHelper::LoadFileToString(Texte, *F))
	{
		UE_LOG(LogVCRegard, Log, TEXT("pas de %s : ni vitrines ni étals (regard.py cibles)"), *F);
		return;
	}
	TSharedPtr<FJsonObject> O;
	if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Texte), O) || !O.IsValid()) return;
	const TArray<TSharedPtr<FJsonValue>>* L = nullptr;
	if (!O->TryGetArrayField(TEXT("cibles"), L)) return;
	for (const TSharedPtr<FJsonValue>& V : *L)
	{
		const TArray<TSharedPtr<FJsonValue>>& A = V->AsArray();
		if (A.Num() < 6) continue;
		FPoint P;
		P.Pos = FVector(A[0]->AsNumber(), A[1]->AsNumber(), A[2]->AsNumber());
		P.N = FVector2D(A[3]->AsNumber(), A[4]->AsNumber());
		P.Genre = (uint8)A[5]->AsNumber();
		GrillePoints.FindOrAdd(CaseP(P.Pos)).Add(Points.Add(P));
	}
	UE_LOG(LogVCRegard, Log, TEXT("%d cibles fixes (vitrines, menus, étals, toiles) lues"), Points.Num());
}

bool FVCRegard::EnConversation(UWorld* W)
{
	static UClass* Classe = nullptr;
	static bool bCherche = false;
	if (!bCherche)
	{
		bCherche = true;
		Classe = FindObject<UClass>(nullptr, TEXT("/Script/VCDialogue.VCDialogueSousSysteme"));
	}
	UGameInstance* GI = W->GetGameInstance();
	if (Classe && GI)
	{
		if (UGameInstanceSubsystem* S = GI->GetSubsystemBase(Classe))
		{
			if (UFunction* F = S->FindFunction(TEXT("EstOuverte")))
			{
				struct { bool R = false; } Parms;
				S->ProcessEvent(F, &Parms);
				if (Parms.R) return true;
			}
		}
	}
	// caméra de la mise en scène (ACineCameraActor transitoire de VCScene), encore en place pendant la sortie
	if (APlayerController* PC = W->GetFirstPlayerController())
	{
		const AActor* V = PC->GetViewTarget();
		if (V && V != PC->GetPawn() && V->GetClass()->GetName().Contains(TEXT("CineCamera"))) return true;
	}
	return false;
}

FVector FVCRegard::PointDe(const FCible& C) const
{
	switch (C.Genre)
	{
	case EGenre::Passant:
	case EGenre::Musicien:
		if (USceneComponent* S = C.Comp.Get())
		{
			if (USkeletalMeshComponent* M = Cast<USkeletalMeshComponent>(S))
			{
				const int32 O = OsRB(M, TEXT("Bip01 Head"));
				if (O != INDEX_NONE) return M->GetBoneLocation(M->GetBoneName(O));
			}
			return S->GetComponentLocation() + FVector(0, 0, 150);
		}
		if (const AActor* A = C.Acteur.Get()) return A->GetActorLocation() + FVector(0, 0, 60);
		return C.Pos;
	case EGenre::Caleche:
		if (USceneComponent* S = C.Comp.Get()) return S->GetComponentLocation() + S->GetForwardVector() * 220.0 + FVector(0, 0, 170);
		return C.Pos;
	case EGenre::Oiseau:
		if (const AActor* A = C.Acteur.Get()) return A->GetActorLocation() + FVector(0, 0, 12);
		return C.Pos;
	default:
		return C.Pos;
	}
}

bool FVCRegard::Visible(UWorld* W, const FVector& De, const FCible& C)
{
	FVector A = PointDe(C);
	if (C.Genre == EGenre::Vitrine && Points.IsValidIndex(C.Point))
	{
		A += FVector(Points[C.Point].N, 0.0) * 45.0;        // devant la vitre (la vitre elle-même arrêterait le trace)
	}
	FCollisionQueryParams Q(SCENE_QUERY_STAT(VCRegard), false);
	if (Pion.IsValid()) Q.AddIgnoredActor(Pion.Get());
	if (Enfant.IsValid()) Q.AddIgnoredActor(Enfant.Get());
	if (C.Acteur.IsValid()) Q.AddIgnoredActor(C.Acteur.Get());
	FHitResult H;
	++NbTraces;
	const bool bTouche = W->LineTraceSingleByChannel(H, De, A, ECC_Visibility, Q);
	return !bTouche || H.Distance > (A - De).Size() - 40.0;
}

// ------------------------------------------------------------------ choix d'une cible

void FVCRegard::Choisir(UWorld* W, const TArray<FVCRegardPersonne>& Marcheurs, const TArray<FVCRegardObjet>& Musiciens, const TArray<FVCRegardObjet>& Caleches)
{
	USkeletalMeshComponent* B = Corps.Get();
	if (!B) return;
	const bool bInterruption = Actuelle.Genre != EGenre::Aucun;
	const FTransform Tc = B->GetComponentTransform();
	const int32 OT = B->GetBoneIndex(FName(TEXT("head")));
	const FVector TeteCS = (OT != INDEX_NONE && OT < B->GetComponentSpaceTransforms().Num()) ? B->GetComponentSpaceTransforms()[OT].GetLocation() : FVector(0, 0, 160);
	const FVector Tete = Tc.TransformPosition(TeteCS);
	const FVector2D C2(Tete.X, Tete.Y);
	const APawn* P = Cast<APawn>(Pion.Get());
	const FVector2D VCam = P ? FVector2D(P->GetVelocity().X, P->GetVelocity().Y) : FVector2D::ZeroVector;
	const float Vitesse = VCam.Size();
	const float Allure = FMath::Clamp(1.4f - Vitesse / 400.f, 0.3f, 1.f);    // en courant, on regarde devant soi
	TArray<FCible, TInlineAllocator<32>> Cands;
	auto Note = [&](FCible& C, float Base, float Portee, float DMin)
	{
		const FVector Pt = PointDe(C);
		const float D = FVector::Dist2D(Pt, Tete);
		if (D > Portee || D < DMin) return;
		const FVector2D An = Angles(Tc, TeteCS, Pt);
		if (FMath::Abs(An.X) > LIMITE_CHOIX) return;
		if (const double* Jusque = Memoire.Find(C.Nom); Jusque && *Jusque > Horloge) return;
		float S = Base * (1.f - 0.65f * (D - DMin) / FMath::Max(Portee - DMin, 1.f));
		S *= 1.f - 0.35f * FMath::Clamp((FMath::Abs(An.X) - 50.f) / 50.f, 0.f, 1.f);   // de face plutôt que tout à fait de côté
		S *= 0.75f + 0.5f * Hasard.FRand();
		C.Pos = Pt;
		C.Score = S;
		Cands.Add(C);
	};
	// pigeons qui viennent de s'envoler (moins de 1,2 s), à moins de 10 m
	for (const TPair<TWeakObjectPtr<AActor>, double>& Kv : PigeonEnVolDepuis)
	{
		if (!Kv.Key.IsValid() || Horloge - Kv.Value > 1.2) continue;
		FCible C; C.Genre = EGenre::Oiseau; C.Acteur = Kv.Key; C.Nom = TEXT("o:") + Kv.Key->GetName();
		Note(C, 5.f, 1000.f, 0.f);
	}
	// calèches à moins de 18 m
	for (const FVCRegardObjet& O : Caleches)
	{
		if (!O.Acteur || !O.Comp) continue;
		FCible C; C.Genre = EGenre::Caleche; C.Acteur = O.Acteur; C.Comp = O.Comp; C.Nom = TEXT("c:") + O.Acteur->GetName();
		Note(C, 3.f * Allure, 1800.f, 150.f);
	}
	if (bInterruption && CVarSalut.GetValueOnGameThread())
	{
		// (M7) pendant un autre regard (vitrine, musicien, autre passant) : un passant qui la regarde peut l'interrompre
		for (const FCoup& Cp : Coups)
		{
			if (Cp.Poids < 0.2f || Cp.bSalutFait || !Cp.Acteur.IsValid() || !Cp.Mesh.IsValid() || Cp.Acteur.Get() == Actuelle.Acteur.Get()) continue;
			FCible C; C.Genre = EGenre::Passant; C.Acteur = Cp.Acteur; C.Comp = Cp.Mesh.Get(); C.Nom = TEXT("p:") + Cp.Acteur->GetName(); C.bMutuel = true;
			Note(C, (2.4f + CVarSalutMutuel.GetValueOnGameThread()) * Allure, 600.f, 80.f);
		}
	}
	if (!bInterruption)
	{
		// musiciens à moins de 14 m
		for (const FVCRegardObjet& O : Musiciens)
		{
			if (!O.Acteur) continue;
			FCible C; C.Genre = EGenre::Musicien; C.Acteur = O.Acteur; C.Nom = TEXT("m:") + O.Acteur->GetName();
			C.Comp = O.Acteur->FindComponentByClass<USkeletalMeshComponent>();
			Note(C, 3.f * Allure, 1400.f, 120.f);
		}
		// passants qui la croisent, de 0,8 à 6 m
		for (const FVCRegardPersonne& M : Marcheurs)
		{
			if (!M.Acteur || !M.Corps) continue;
			const FVector L = M.Corps->GetComponentLocation();
			const FVector2D Rel = FVector2D(L.X, L.Y) - C2;
			const float D = Rel.Size();
			if (D > 600.f || D < 80.f) continue;
			const FVector2D U = Rel / FMath::Max(D, 1.f);
			const float Rapproche = -FVector2D::DotProduct(M.Vit - VCam, U);        // > 0 : la distance diminue
			FCible C; C.Genre = EGenre::Passant; C.Acteur = M.Acteur; C.Comp = M.Mesh ? (USceneComponent*)M.Mesh : M.Corps; C.Nom = TEXT("p:") + M.Acteur->GetName();
			// (M7) un passant qui la regarde attire son regard : elle le lui rend (et il peut alors la saluer)
			float Mutuel = 0.f;
			if (CVarSalut.GetValueOnGameThread()) for (const FCoup& Cp : Coups) if (Cp.Acteur.Get() == M.Acteur && Cp.Poids > 0.2f) Mutuel = CVarSalutMutuel.GetValueOnGameThread();
			Note(C, (1.6f + (Rapproche > 20.f ? 0.8f : 0.f) + Mutuel) * Allure, 600.f, 80.f);
		}
		// vitrines, menus, étals : à moins de 4,5 m, côté rue, plus attirantes la nuit (éclairées)
		const FIntPoint K = CaseP(Tete);
		for (int32 dx = -1; dx <= 1; ++dx)
		{
			for (int32 dy = -1; dy <= 1; ++dy)
			{
				const TArray<int32>* Liste = GrillePoints.Find(FIntPoint(K.X + dx, K.Y + dy));
				if (!Liste) continue;
				for (int32 i : *Liste)
				{
					const FPoint& Pt = Points[i];
					const FVector2D VersCamille = C2 - FVector2D(Pt.Pos.X, Pt.Pos.Y);
					if (FVector2D::DotProduct(VersCamille.GetSafeNormal(), Pt.N) < 0.25f) continue;      // derrière la vitrine
					FCible C; C.Genre = EGenre::Vitrine; C.Point = i;
					C.Nom = FString::Printf(TEXT("v:%d:%d"), (int32)FMath::FloorToInt(Pt.Pos.X / 300.0), (int32)FMath::FloorToInt(Pt.Pos.Y / 300.0));
					C.Pos = Pt.Pos;
					const float Base = (Pt.Genre == 0 ? 1.4f : 1.1f) * (1.f + 0.7f * Nuit) * Allure;
					Note(C, Base, 450.f, 70.f);
				}
			}
		}
	}
	if (Cands.Num() == 0) return;
	Cands.Sort([](const FCible& A, const FCible& Bc) { return A.Score > Bc.Score; });
	int32 Essais = 0;
	for (FCible& C : Cands)
	{
		if (C.Score < 0.45f) break;
		if (bInterruption && !(C.bMutuel && C.Acteur.Get() != Actuelle.Acteur.Get() && C.Score > Actuelle.Score) && (C.Score < Actuelle.Score * 1.5f || C.Genre == Actuelle.Genre)) continue;
		if (++Essais > 2) break;
		if (!Visible(W, Tete, C))
		{
			Memoire.Add(C.Nom, Horloge + 3.0);
			continue;
		}
		float Duree = 1.5f;
		switch (C.Genre)
		{
		case EGenre::Passant: Duree = 1.0f + 1.2f * Hasard.FRand(); break;
		case EGenre::Musicien: Duree = 2.0f + 1.0f * Hasard.FRand(); break;
		case EGenre::Caleche: Duree = 2.0f + 1.0f * Hasard.FRand(); break;
		case EGenre::Oiseau: Duree = 1.4f + 1.0f * Hasard.FRand(); break;
		case EGenre::Vitrine: Duree = 1.2f + 1.3f * Hasard.FRand(); break;
		default: break;
		}
		if (bInterruption)
		{
			DerniereFin = TEXT("interrompu");
			Memoire.Add(Actuelle.Nom, Horloge + 10.0);
		}
		Actuelle = C;
		Debut = Horloge;
		Fin = Horloge + Duree;
		ProchainTrace = Horloge + 0.5;
		++NbChoix;
		const FVector2D An = Angles(Tc, TeteCS, C.Pos);
		const FString Ligne = FString::Printf(TEXT("%.2f %s %s d=%.0f lacet=%.0f tangage=%.0f score=%.2f duree=%.1f"), Horloge, NomGenre((uint8)C.Genre),
			*C.Nom, FVector::Dist(C.Pos, Tete), An.X, An.Y, C.Score, Duree);
		Historique.Add(Ligne);
		if (Historique.Num() > 24) Historique.RemoveAt(0);
		if (CVarRegardJournal.GetValueOnGameThread()) UE_LOG(LogVCRegard, Log, TEXT("regarde : %s"), *Ligne);
		return;
	}
}

// ------------------------------------------------------------------ image

bool FVCRegard::AFaire() const
{
	return CVarRegard.GetValueOnGameThread() != 0 || Poids > 1e-3f || Coups.Num() > 0 || FMath::Abs(Hy) + FMath::Abs(Ty) + FMath::Abs(Ey) > 0.05f;
}

void FVCRegard::Tick(UWorld* W, float DtIn, const TArray<FVCRegardPersonne>& Marcheurs, const TArray<FVCRegardObjet>& Musiciens, const TArray<FVCRegardObjet>& Caleches, double T0In)
{
	const double T0 = T0In > 0.0 ? T0In : FPlatformTime::Seconds();
	Horloge = W->GetTimeSeconds();
	const float Dt = FMath::Clamp(DtIn, 0.f, 0.2f);
	const bool bActif = CVarRegard.GetValueOnGameThread() != 0;
	if (EnConversation(W)) FinConversation = Horloge;
	bConversation = Horloge - FinConversation < 3.0;          // et 3 s après : la scène D4 rend la tête, la caméra revient
	const bool bPermis = bActif && !bConversation;
	const bool bCamille = TrouverCamille(W);
	if (bCamille)
	{
		ChargerPoints();
		USkeletalMeshComponent* B = Corps.Get();
		const FVector Ici = B->GetComponentLocation();
		// pigeons : recensement toutes les secondes (à moins de 20 m), envol relevé à chaque image
		if (!ClassePigeon.IsValid()) ClassePigeon.Reset(LoadClass<AActor>(nullptr, TEXT("/Game/Oiseaux/BP_Pigeon.BP_Pigeon_C")));
		if (ClassePigeon.IsValid() && !PEtatPigeon) PEtatPigeon = FindFProperty<FNumericProperty>(ClassePigeon.Get(), TEXT("Etat"));
		if (Horloge >= ProchainsPigeons)
		{
			ProchainsPigeons = Horloge + 1.0;
			Pigeons.Reset();
			if (ClassePigeon.IsValid() && PEtatPigeon)
			{
				for (TActorIterator<AActor> It(W, ClassePigeon.Get()); It; ++It)
				{
					if (FVector::DistSquared2D((*It)->GetActorLocation(), Ici) < 2000.0 * 2000.0) Pigeons.Add(*It);
				}
			}
			if (!Mpc) Mpc = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Ville/Materiaux/MPC_Ville.MPC_Ville"));
			Nuit = Mpc ? FMath::Clamp(UKismetMaterialLibrary::GetScalarParameterValue(W, Mpc, TEXT("Nuit")), 0.f, 1.f) : 0.f;
			for (auto It = Memoire.CreateIterator(); It; ++It) if (It.Value() < Horloge) It.RemoveCurrent();
		}
		for (const TWeakObjectPtr<AActor>& Pg : Pigeons)
		{
			AActor* A = Pg.Get();
			if (!A) continue;
			const double E = PEtatPigeon->GetFloatingPointPropertyValue(PEtatPigeon->ContainerPtrToValuePtr<void>(A));
			if (E > 0.5) { if (!PigeonEnVolDepuis.Contains(Pg)) PigeonEnVolDepuis.Add(Pg, Horloge); }
			else PigeonEnVolDepuis.Remove(Pg);
		}
		// fin du regard en cours
		if (Actuelle.Genre != EGenre::Aucun)
		{
			const FTransform Tc = B->GetComponentTransform();
			const int32 OT = B->GetBoneIndex(FName(TEXT("head")));
			const FVector TeteCS = (OT != INDEX_NONE && OT < B->GetComponentSpaceTransforms().Num()) ? B->GetComponentSpaceTransforms()[OT].GetLocation() : FVector(0, 0, 160);
			const bool bValide = Actuelle.Genre == EGenre::Vitrine || Actuelle.Acteur.IsValid();
			FString Raison;
			if (!bPermis) Raison = bActif ? TEXT("conversation") : TEXT("coupe");
			else if (!bValide) Raison = TEXT("disparu");
			else if (Horloge >= Fin) Raison = TEXT("duree");
			else
			{
				Actuelle.Pos = PointDe(Actuelle);
				const FVector2D An = Angles(Tc, TeteCS, Actuelle.Pos);
				if (FMath::Abs(An.X) > LIMITE_SUIVI) Raison = TEXT("angle");
				else if (FVector::Dist(Actuelle.Pos, Tc.TransformPosition(TeteCS)) > 2400.0) Raison = TEXT("loin");
				else if (Horloge >= ProchainTrace)
				{
					ProchainTrace = Horloge + 0.5;
					if (!Visible(W, Tc.TransformPosition(TeteCS), Actuelle)) Raison = TEXT("cache");
				}
			}
			if (!Raison.IsEmpty())
			{
				DerniereFin = Raison;
				Memoire.Add(Actuelle.Nom, Horloge + (Actuelle.Genre == EGenre::Vitrine ? 25.0 : Actuelle.Genre == EGenre::Oiseau ? 30.0 : 14.0));
				if (CVarRegardJournal.GetValueOnGameThread()) UE_LOG(LogVCRegard, Log, TEXT("fin du regard (%s) : %s après %.1f s"), *Raison, *Actuelle.Nom, Horloge - Debut);
				Historique.Add(FString::Printf(TEXT("%.2f fin %s (%s)"), Horloge, *Actuelle.Nom, *Raison));
				if (Historique.Num() > 24) Historique.RemoveAt(0);
				Actuelle = FCible();
				Repit = Horloge + 0.8 + 1.8 * Hasard.FRand();
			}
		}
		// un pigeon qui vient de s'envoler (moins de 1,2 s) attire le regard même pendant le répit qui suit un regard
		bool bEnvol = false;
		for (const TPair<TWeakObjectPtr<AActor>, double>& Kv : PigeonEnVolDepuis) bEnvol |= Horloge - Kv.Value < 1.2;
		// (M7) un passant la regarde : elle peut le lui rendre sans attendre la fin du répit
		if (CVarSalut.GetValueOnGameThread()) for (const FCoup& Cp : Coups) bEnvol |= Cp.Poids > 0.2f && !Cp.bSalutFait;
		if (bPermis && Horloge >= ProchainChoix && (Actuelle.Genre != EGenre::Aucun || Horloge >= Repit || bEnvol))
		{
			ProchainChoix = Horloge + 0.2;
			Choisir(W, Marcheurs, Musiciens, Caleches);
		}
		// regard voulu, puis ressorts : yeux d'abord, tête ensuite, buste au-delà de 45 degrés
		Gy = Gp = 0.f;
		if (Actuelle.Genre != EGenre::Aucun)
		{
			const FTransform Tc = B->GetComponentTransform();
			const int32 OT = B->GetBoneIndex(FName(TEXT("head")));
			const FVector TeteCS = (OT != INDEX_NONE && OT < B->GetComponentSpaceTransforms().Num()) ? B->GetComponentSpaceTransforms()[OT].GetLocation() : FVector(0, 0, 160);
			const FVector2D An = Angles(Tc, TeteCS, Actuelle.Pos);
			Gy = FMath::Clamp(An.X, -LIMITE_SUIVI, LIMITE_SUIVI);
			Gp = FMath::Clamp(An.Y, -35.f, 30.f);
		}
		const float Tt = FMath::Sign(Gy) * FMath::Clamp((FMath::Abs(Gy) - SEUIL_BUSTE) * 0.45f, 0.f, BUSTE_MAX);
		Ressort(Ty, TyV, Tt, 4.5f, Dt);
		Ressort(Hy, HyV, FMath::Clamp(Gy * 0.9f - Ty, -LACET_TETE, LACET_TETE), 6.5f, Dt);
		Ressort(Hp, HpV, FMath::Clamp(Gp * 0.75f, -28.f, 22.f), 6.5f, Dt);
		Ressort(Ey, EyV, FMath::Clamp(Gy - Ty - Hy, -YEUX_LACET, YEUX_LACET), 32.f, Dt);
		Ressort(Ep, EpV, FMath::Clamp(Gp - Hp, -YEUX_TANGAGE, YEUX_TANGAGE), 32.f, Dt);
		Poids += ((bPermis ? 1.f : 0.f) - Poids) * (1.f - FMath::Exp(-Dt / (bPermis ? 0.35f : 0.15f)));
		if (HocheCamilleT > -50.f) { HocheCamilleT += Dt; if (HocheCamilleT > 0.65f) HocheCamilleT = -100.f; }
		Ecrire(Poids);
	}
	Passants(W, Dt, Marcheurs, bPermis && CVarRegardPassants.GetValueOnGameThread() != 0 && bCamille);
	const double Duree = FPlatformTime::Seconds() - T0;
	TempsTotal += Duree;
	TempsMax = FMath::Max(TempsMax, Duree);
	++NbTicks;
}

void FVCRegard::Ecrire(float W)
{
	USkeletalMeshComponent* B = Corps.Get();
	UAnimInstance* A = B ? B->GetAnimInstance() : nullptr;
	if (!A) return;
	if (A->GetClass() != ClasseAbp)
	{
		ClasseAbp = A->GetClass();
		auto Trouve = [&](const TCHAR* N) -> FStructProperty*
		{
			FStructProperty* P = FindFProperty<FStructProperty>(ClasseAbp, N);
			return (P && P->Struct == TBaseStructure<FRotator>::Get()) ? P : nullptr;
		};
		PBuste = Trouve(TEXT("RegardBuste"));
		PCou = Trouve(TEXT("RegardCou"));
		PTete = Trouve(TEXT("RegardTete"));
		if ((!PBuste || !PCou || !PTete) && !bAvertiVariables)
		{
			bAvertiVariables = true;
			UE_LOG(LogVCRegard, Warning, TEXT("%s n'a pas les variables RegardBuste, RegardCou, RegardTete (unreal/scripts/regard.py abp) : tête immobile, yeux seuls"), *ClasseAbp->GetName());
		}
	}
	// (M7) hochement de tête rendu à un passant qui la salue : 0,65 s, 9 degrés vers le bas, tête seule
	const float AmpC = CVarLot3.GetValueOnGameThread() != 0 ? 14.f : 9.f;          // (lot 3) un peu plus ample
	const float Hoche = HocheCamilleT >= 0.f && HocheCamilleT < 0.65f ? -AmpC * FMath::Sin(PI * HocheCamilleT / 0.65f) : 0.f;
	const float Yt = Ty * W, Yn = Hy * W * 0.35f, Yh = Hy * W * 0.65f, Pn = Hp * W * 0.4f, Ph = Hp * W * 0.6f + Hoche * W;
	SortieBuste = Rz(Yt * 0.5f).Rotator();                           // spine_04 et spine_05, chacun la moitié
	SortieCou = Delta(Yt + Yn, Pn, Yt, 0.f).Rotator();
	SortieTete = Delta(Yt + Yn + Yh, Pn + Ph, Yt + Yn, Pn).Rotator();
	OeilLacet = Ey * W;
	OeilTangage = Ep * W;
	if (PBuste) *PBuste->ContainerPtrToValuePtr<FRotator>(A) = SortieBuste;
	if (PCou) *PCou->ContainerPtrToValuePtr<FRotator>(A) = SortieCou;
	if (PTete) *PTete->ContainerPtrToValuePtr<FRotator>(A) = SortieTete;
}

void FVCRegard::SurCorpsFinalise()
{
	// yeux : courbes du corps MetaHuman, recopiées par le visage (même chemin que la mise en scène D4) ; rien pendant une conversation
	if (Poids < 0.01f || bConversation) return;
	USkeletalMeshComponent* B = Corps.Get();
	UAnimInstance* A = B ? B->GetAnimInstance() : nullptr;
	if (!A) return;
	const float Ly = FMath::Clamp(OeilLacet / YEUX_LACET, -1.f, 1.f);
	const float Lp = FMath::Clamp(OeilTangage / 28.f, -1.f, 1.f);
	// lacet + : vers la droite du personnage
	A->AddCurveValue(TEXT("CTRL_expressions_eyeLookRightL"), FMath::Max(Ly, 0.f));
	A->AddCurveValue(TEXT("CTRL_expressions_eyeLookRightR"), FMath::Max(Ly, 0.f));
	A->AddCurveValue(TEXT("CTRL_expressions_eyeLookLeftL"), FMath::Max(-Ly, 0.f));
	A->AddCurveValue(TEXT("CTRL_expressions_eyeLookLeftR"), FMath::Max(-Ly, 0.f));
	A->AddCurveValue(TEXT("CTRL_expressions_eyeLookUpL"), FMath::Max(Lp, 0.f));
	A->AddCurveValue(TEXT("CTRL_expressions_eyeLookUpR"), FMath::Max(Lp, 0.f));
	A->AddCurveValue(TEXT("CTRL_expressions_eyeLookDownL"), FMath::Max(-Lp, 0.f));
	A->AddCurveValue(TEXT("CTRL_expressions_eyeLookDownR"), FMath::Max(-Lp, 0.f));
}

// ------------------------------------------------------------------ passants

void FVCRegard::LacherPassant(FCoup& C)
{
	if (C.Mesh.IsValid() && C.H.IsValid()) C.Mesh->UnregisterOnBoneTransformsFinalizedDelegate(C.H);
	C.H.Reset();
}

void FVCRegard::Passants(UWorld* W, float Dt, const TArray<FVCRegardPersonne>& Marcheurs, bool bPermis)
{
	USkeletalMeshComponent* B = Corps.Get();
	FVector TeteCamille = FVector::ZeroVector;
	if (B)
	{
		const int32 OT = B->GetBoneIndex(FName(TEXT("head")));
		TeteCamille = OT != INDEX_NONE ? B->GetBoneLocation(B->GetBoneName(OT)) : B->GetComponentLocation() + FVector(0, 0, 160);
	}
	for (int32 k = Coups.Num() - 1; k >= 0; --k)
	{
		FCoup& C = Coups[k];
		USkeletalMeshComponent* M = C.Mesh.Get();
		AActor* A = C.Acteur.Get();
		if (!M || !A || !A->IsActorTickEnabled() || !B)
		{
			LacherPassant(C);
			Coups.RemoveAt(k);
			continue;
		}
		C.T += Dt;
		C.Vise = TeteCamille;
		const TArray<FTransform>& CS = M->GetComponentSpaceTransforms();
		const FVector TeteCS = (C.Os[1] != INDEX_NONE && C.Os[1] < CS.Num()) ? CS[C.Os[1]].GetLocation() : FVector(0, 0, 160);
		const FVector2D An = Angles(M->GetComponentTransform(), TeteCS, TeteCamille);
		if (FMath::Abs(An.X) > 80.f) C.T = FMath::Max(C.T, C.Duree);              // elle est passée derrière lui
		Ressort(C.Poids, C.PoidsV, (bPermis && C.T < C.Duree) ? 1.f : 0.f, 7.f, Dt);
		Ressort(C.Lacet, C.LacetV, FMath::Clamp(An.X, -60.f, 60.f), 8.f, Dt);
		Ressort(C.Tangage, C.TangageV, FMath::Clamp(An.Y, -15.f, 15.f), 8.f, Dt);
		// (M7) elle le regarde aussi : il la salue (hochement de tête ou signe de la main), une fois
		bool bMutuel = bPermis && Poids > 0.5f && Actuelle.Genre == EGenre::Passant && Actuelle.Acteur.Get() == A;
		if (!bMutuel && bPermis && CVarLot3.GetValueOnGameThread() != 0 && !C.bSalutFait)
		{
			// (lot 3) ou bien elle lui fait face : son regard (corps, buste, tête, yeux) passe près de sa tête, de près. Avant, il fallait qu'elle
			// l'ait choisi pour cible, ce qui n'arrivait presque jamais pendant le court coup d'oeil d'un passant qui la croise.
			const TArray<FTransform>& CSc = B->GetComponentSpaceTransforms();
			const int32 OT = B->GetBoneIndex(FName(TEXT("head")));
			const FVector TeteCSc = (OT != INDEX_NONE && OT < CSc.Num()) ? CSc[OT].GetLocation() : FVector(0, 0, 160);
			const FVector TeteLui = (C.Os[1] != INDEX_NONE && C.Os[1] < CS.Num()) ? M->GetComponentTransform().TransformPosition(CS[C.Os[1]].GetLocation()) : M->GetComponentLocation() + FVector(0, 0, 160);
			const FVector2D AnC = Angles(B->GetComponentTransform(), TeteCSc, TeteLui);
			const float Regard = (Ty + Hy + Ey) * Poids;              // où vont ses yeux, par rapport à l'avant de son corps
			const bool bFace = FVector::Dist2D(TeteLui, TeteCamille) < 450.0 && FMath::Abs(FMath::FindDeltaAngleDegrees(Regard, AnC.X)) < CVarSalutFace.GetValueOnGameThread();
			if (bFace && C.Poids > 0.5f)
			{
				bMutuel = true;
				if (!C.bMutuelFace) { C.bMutuelFace = true; ++NbMutuelsFace; }
			}
		}
		Saluer(C, Dt, bMutuel);
		if (C.T > C.Duree && C.Poids < 0.02f && C.PoidsBras < 0.02f && C.TSalut < 0.f)
		{
			LacherPassant(C);
			Coups.RemoveAt(k);
		}
	}
	if (!bPermis || Horloge < ProchainPassants || !B) return;
	ProchainPassants = Horloge + 0.25;
	{
		// (lot 3) mesure : marcheurs qui la croisent de près, face à elle (le filtre ci-dessous, sans tirer qui regarde), une fois par rencontre
		const APawn* Pc = Cast<APawn>(Pion.Get());
		const FVector2D Vc = Pc ? FVector2D(Pc->GetVelocity().X, Pc->GetVelocity().Y) : FVector2D::ZeroVector;
		for (auto It = DejaCroises.CreateIterator(); It; ++It) if (It.Value() < Horloge || !It.Key().IsValid()) It.RemoveCurrent();
		for (const FVCRegardPersonne& M : Marcheurs)
		{
			if (!M.Acteur || !M.Corps) continue;
			const FVector L = M.Corps->GetComponentLocation();
			const FVector2D Rel = FVector2D(TeteCamille.X, TeteCamille.Y) - FVector2D(L.X, L.Y);
			const float D = Rel.Size();
			const float V = M.Vit.Size();
			if (D < 120.f || D > 450.f || V < 30.f) continue;
			const FVector2D U = Rel / D;
			if (FVector2D::DotProduct(M.Vit / V, U) < 0.42f || FVector2D::DotProduct(M.Vit - Vc, U) < 10.f) continue;
			if (DejaCroises.Contains(M.Acteur)) continue;
			DejaCroises.Add(M.Acteur, Horloge + 25.0);
			++NbCroisements;
		}
	}
	if (Coups.Num() >= 3) return;
	const APawn* P = Cast<APawn>(Pion.Get());
	const FVector2D VCam = P ? FVector2D(P->GetVelocity().X, P->GetVelocity().Y) : FVector2D::ZeroVector;
	const FVector2D C2(TeteCamille.X, TeteCamille.Y);
	const FVCRegardPersonne* Meilleur = nullptr;
	float DMeilleur = 1e9f;
	for (const FVCRegardPersonne& M : Marcheurs)
	{
		if (!M.Acteur || !M.Mesh || !M.Corps) continue;
		const FVector L = M.Corps->GetComponentLocation();
		const FVector2D Rel = C2 - FVector2D(L.X, L.Y);          // du passant vers Camille
		const float D = Rel.Size();
		if (D < 120.f || D > 450.f || D >= DMeilleur) continue;
		const float V = M.Vit.Size();
		if (V < 30.f) continue;                                   // il marche (« en la croisant »)
		const FVector2D U = Rel / D;
		if (FVector2D::DotProduct(M.Vit / V, U) < 0.42f) continue;      // elle est devant lui (moins de 65 degrés)
		if (FVector2D::DotProduct(M.Vit - VCam, U) < 10.f) continue;    // ils se rapprochent
		if (const double* J = DejaVus.Find(M.Acteur); J && *J > Horloge) continue;
		bool bDeja = false;
		for (const FCoup& C : Coups) bDeja |= C.Acteur.Get() == M.Acteur;
		if (bDeja || !EstRegardeur(M.Acteur)) continue;
		Meilleur = &M;
		DMeilleur = D;
	}
	if (!Meilleur) return;
	for (auto It = DejaVus.CreateIterator(); It; ++It) if (It.Value() < Horloge || !It.Key().IsValid()) It.RemoveCurrent();
	DejaVus.Add(Meilleur->Acteur, Horloge + 25.0);
	FCoup C;
	C.Mesh = Meilleur->Mesh;
	C.Acteur = Meilleur->Acteur;
	C.Id = ProchainId++;
	C.Os[0] = OsRB(Meilleur->Mesh, TEXT("Bip01 Neck"));
	C.Os[1] = OsRB(Meilleur->Mesh, TEXT("Bip01 Head"));
	C.Os[2] = OsRB(Meilleur->Mesh, TEXT("Bip01 LEye"));
	C.Os[3] = OsRB(Meilleur->Mesh, TEXT("Bip01 REye"));
	C.Os[5] = OsRB(Meilleur->Mesh, TEXT("Bip01 Spine1"));
	C.Os[6] = OsRB(Meilleur->Mesh, TEXT("Bip01 Spine2"));
	if (C.Os[1] == INDEX_NONE) return;
	C.Duree = 0.8f + 0.8f * Hasard.FRand();
	// (M7) celui qui la saluera si elle le regarde la regarde un peu plus longtemps (le temps qu'elle tourne la tête)
	if (CVarSalut.GetValueOnGameThread() && Part(Meilleur->Acteur, 0x85EBCA6Bu) < FMath::Clamp(CVarSalutSigne.GetValueOnGameThread() + CVarSalutHoche.GetValueOnGameThread(), 0.f, 1.f))
	{
		C.Duree = FMath::Max(C.Duree, 2.0f + 0.4f * Hasard.FRand());
	}
	C.Vise = TeteCamille;
	const int32 Id = C.Id;
	C.H = Meilleur->Mesh->RegisterOnBoneTransformsFinalizedDelegate(FOnBoneTransformsFinalizedMultiCast::FDelegate::CreateLambda([this, Id]() { SurPassantFinalise(Id); }));
	Coups.Add(C);
	++NbCoups;
	const FString Ligne = FString::Printf(TEXT("%.2f passant %s la regarde (%.0f cm, %.1f s)"), Horloge, *Nom(Meilleur->Acteur), DMeilleur, C.Duree);
	Historique.Add(Ligne);
	if (Historique.Num() > 24) Historique.RemoveAt(0);
	if (CVarRegardJournal.GetValueOnGameThread()) UE_LOG(LogVCRegard, Log, TEXT("%s"), *Ligne);
}

void FVCRegard::SurPassantFinalise(int32 Id)
{
	FCoup* C = Coups.FindByPredicate([Id](const FCoup& X) { return X.Id == Id; });
	if (!C) return;
	USkeletalMeshComponent* M = C->Mesh.Get();
	if (!M || !M->GetSkeletalMeshAsset()) return;
	const bool bLot3 = CVarLot3.GetValueOnGameThread() != 0;
	// (M7) hochement de tête du salut : 0,75 s, 14 degrés vers le bas (6 avec un signe de la main)
	// (lot 3) 0,9 s, 24 degrés (10 avec un signe) : descente en 0,32 s, tenue 0,1 s, remontée en 0,48 s ; le haut du buste s'incline avec la
	// tête (un quart de l'angle : les épaules avancent et descendent un peu) ; le hochement ne dépend plus du poids du regard (avant, un regard
	// qui finissait l'effaçait à moitié)
	float Hoche = 0.f, Buste = 0.f;
	if (C->Salut != 0 && C->TSalut >= 0.f)
	{
		if (bLot3)
		{
			const float Amp = C->Salut == 1 ? 24.f : 10.f, Tt = C->Salut == 1 ? C->TSalut : C->TSalut - 0.25f;
			if (Tt >= 0.f && Tt < 0.9f)
			{
				const float F = Tt < 0.32f ? FMath::SmoothStep(0.f, 0.32f, Tt) : (Tt < 0.42f ? 1.f : 1.f - FMath::SmoothStep(0.42f, 0.9f, Tt));
				Hoche = -Amp * F;
				Buste = -0.4f * Amp * F;                    // buste et épaules : 10 degrés au plus bas (hochement)
			}
		}
		else
		{
			const float Amp = C->Salut == 1 ? 14.f : 6.f, Tt = C->Salut == 1 ? C->TSalut : C->TSalut - 0.25f;
			if (Tt >= 0.f && Tt < 0.75f) Hoche = -Amp * FMath::Sin(PI * Tt / 0.75f);
		}
	}
	if (C->Poids < 0.005f && C->PoidsBras < 0.005f && Hoche == 0.f) return;
	const float W = C->Poids;
	const float L = C->Lacet * W, T = bLot3 ? C->Tangage * W + Hoche : (C->Tangage + Hoche) * W;
	// cou 30 %, tête 55 %, yeux 15 % de plus (tangage : cou 40 %, tête 60 %)
	TArray<TPair<int32, FQuat>, TInlineAllocator<8>> E;
	// (lot 3) buste : Spine1 40 %, Spine2 60 % (rotation autour de l'axe gauche-droite du composant, + vers le haut comme Delta)
	if (Buste != 0.f)
	{
		if (C->Os[5] != INDEX_NONE) E.Add({ C->Os[5], Rx(Buste * 0.4f) });
		if (C->Os[6] != INDEX_NONE) E.Add({ C->Os[6], Rx(Buste * 0.6f) });
	}
	if (C->Os[0] != INDEX_NONE) E.Add({ C->Os[0], Delta(L * 0.3f, T * 0.4f, 0.f, 0.f) });
	const float Lt = C->Os[0] != INDEX_NONE ? L * 0.3f : 0.f, Pt = C->Os[0] != INDEX_NONE ? T * 0.4f : 0.f;
	E.Add({ C->Os[1], Delta(L * 0.85f, T, Lt, Pt) });
	for (int32 j = 2; j <= 3; ++j)
	{
		if (C->Os[j] != INDEX_NONE) E.Add({ C->Os[j], Rz(L * 0.15f) });
	}
	if (W >= 0.005f || Hoche != 0.f) VCOs::Tourne(M, E);
	// (M7) signe de la main : rotations locales du bras (clavicule et descendants) prises dans le clip wave_0x, mélangées à la marche
	if (C->Salut == 2 && C->PoidsBras > 0.005f && ClipsSalut.IsValidIndex(C->Clip))
	{
		const FClipSalut& K = ClipsSalut[C->Clip];
		const double Tc = FMath::Clamp((double)K.T0 + FMath::Max(0.f, C->TSalut < 0.f ? C->DureeSalut : C->TSalut) * C->VitesseClip, (double)K.T0, (double)K.T1);
		VCOs::CopieClip(M, K.Seq.Get(), C->Bras, C->BrasSq, Tc, FMath::Clamp(C->PoidsBras, 0.f, 1.f));
	}
}

// ------------------------------------------------------------------ saluts (M7)

namespace
{
	int32 OsSq(const FReferenceSkeleton& R, const TCHAR* N)
	{
		const FString S(N);
		int32 I = R.FindBoneIndex(FName(N));
		if (I == INDEX_NONE) I = R.FindBoneIndex(FName(*S.Replace(TEXT(" "), TEXT("-"))));
		if (I == INDEX_NONE) I = R.FindBoneIndex(FName(*S.Replace(TEXT(" "), TEXT("_"))));
		return I;
	}
}

void FVCRegard::ChargerClipsSalut()
{
	if (bClipsSalutLus) return;
	bClipsSalutLus = true;
	for (const TCHAR* Sexe : { TEXT("F"), TEXT("M") })
	{
		for (const TCHAR* Clip : { TEXT("wave_01"), TEXT("wave_02") })
		{
			const FString Chemin = FString::Printf(TEXT("/Game/Passants/Animations/%s/A_%s_%s.A_%s_%s"), Sexe, Sexe, Clip, Sexe, Clip);
			UAnimSequence* Seq = LoadObject<UAnimSequence>(nullptr, *Chemin);
			if (!Seq || !Seq->GetSkeleton())
			{
				UE_LOG(LogVCRegard, Log, TEXT("salut : %s absent (unreal/scripts/vivant.py anims)"), *Chemin);
				continue;
			}
			const FReferenceSkeleton& R = Seq->GetSkeleton()->GetReferenceSkeleton();
			const int32 Main[2] = { OsSq(R, TEXT("Bip01 R Hand")), OsSq(R, TEXT("Bip01 L Hand")) };
			if (Main[0] == INDEX_NONE || Main[1] == INDEX_NONE) continue;
			const double Long = Seq->GetPlayLength();
			auto Hauteur = [&](int32 Os, double T)
			{
				FTransform X = FTransform::Identity;
				const FAnimExtractContext Ctx(T, false);
				for (int32 i = Os; i != INDEX_NONE; i = R.GetParentIndex(i))
				{
					FTransform Lc;
					Seq->GetBoneTransform(Lc, FSkeletonPoseBoneIndex(i), Ctx, false);
					X = X * Lc;
				}
				return X.GetLocation().Z;
			};
			TArray<double> Z[2];
			const int32 Nb = FMath::Max(2, FMath::CeilToInt(Long * 30.0));
			for (int32 s = 0; s < 2; ++s) for (int32 k = 0; k <= Nb; ++k) Z[s].Add(Hauteur(Main[s], Long * k / Nb));
			double Leve[2];
			for (int32 s = 0; s < 2; ++s) Leve[s] = FMath::Max(Z[s]) - Z[s][0];
			const int32 S = Leve[0] >= Leve[1] ? 0 : 1;
			const double Seuil = Z[S][0] + 0.55 * Leve[S];
			int32 K0 = -1, K1 = -1;
			for (int32 k = 0; k <= Nb; ++k) if (Z[S][k] > Seuil) { if (K0 < 0) K0 = k; K1 = k; }
			if (K0 < 0) continue;
			FClipSalut C;
			C.Seq.Reset(Seq);
			C.Squelette = Seq->GetSkeleton();
			C.bDroite = S == 0;
			C.T0 = (float)FMath::Max(0.0, Long * K0 / Nb - 0.55);
			C.T1 = (float)FMath::Min(Long, Long * K1 / Nb + 0.5);
			UE_LOG(LogVCRegard, Log, TEXT("salut : %s, main %s levée de %.0f (unités du clip), fenêtre %.2f à %.2f s sur %.2f"), *Chemin, C.bDroite ? TEXT("droite") : TEXT("gauche"),
				Leve[S], C.T0, C.T1, Long);
			ClipsSalut.Add(MoveTemp(C));
		}
	}
}

void FVCRegard::Saluer(FCoup& C, float Dt, bool bMutuel)
{
	AActor* A = C.Acteur.Get();
	USkeletalMeshComponent* M = C.Mesh.Get();
	if (!C.bSalutFait && A && M && CVarSalut.GetValueOnGameThread())
	{
		C.Mutuel = (bMutuel && C.Poids > 0.5f) ? C.Mutuel + Dt : FMath::Max(0.f, C.Mutuel - Dt);
		if (C.Mutuel >= 0.3f)
		{
			C.bSalutFait = true;
			++NbRegardsMutuels;
			const float P = Part(A, 0x85EBCA6Bu);
			const float PS = FMath::Clamp(CVarSalutSigne.GetValueOnGameThread(), 0.f, 1.f), PH = FMath::Clamp(CVarSalutHoche.GetValueOnGameThread(), 0.f, 1.f);
			uint8 S = P < PS ? 2 : (P < PS + PH ? 1 : 0);
			if (S == 2)
			{
				// main libre ? (sac à la main droite, téléphone) ; clip de son squelette
				bool bDroiteLibre = true, bGaucheLibre = true;
				for (const FName& Tg : A->Tags)
				{
					const FString X = Tg.ToString();
					if (X == TEXT("vc_objet=telephone") || X.StartsWith(TEXT("vc_objet=sac")) || X.StartsWith(TEXT("vc_objet=cabas"))) bDroiteLibre = false;
				}
				ChargerClipsSalut();
				USkeleton* Sq = M->GetSkeletalMeshAsset() ? M->GetSkeletalMeshAsset()->GetSkeleton() : nullptr;
				C.Clip = -1;
				const int32 Pref = P < PS * 0.5f ? 0 : 1;            // l'un des deux clips, selon la personne
				for (int32 Essai = 0; Essai < 2 && C.Clip < 0; ++Essai)
				{
					int32 Vu = 0;
					for (int32 k = 0; k < ClipsSalut.Num(); ++k)
					{
						const FClipSalut& K = ClipsSalut[k];
						if (K.Squelette != Sq || !(K.bDroite ? bDroiteLibre : bGaucheLibre)) continue;
						if (Essai == 0 && Vu++ != Pref) continue;
						C.Clip = k;
						break;
					}
				}
				if (C.Clip >= 0)
				{
					const FClipSalut& K = ClipsSalut[C.Clip];
					const int32 Cl = OsRB(M, K.bDroite ? TEXT("Bip01 R Clavicle") : TEXT("Bip01 L Clavicle"));
					const FReferenceSkeleton& Ref = M->GetSkeletalMeshAsset()->GetRefSkeleton();
					C.Bras.Reset();
					C.BrasSq.Reset();
					if (Cl != INDEX_NONE)
					{
						TSet<int32> Dans;
						Dans.Add(Cl);
						C.Bras.Add(Cl);
						for (int32 i = Cl + 1; i < Ref.GetNum(); ++i)
						{
							if (Dans.Contains(Ref.GetParentIndex(i))) { Dans.Add(i); C.Bras.Add(i); }
						}
						for (int32 i : C.Bras) C.BrasSq.Add(Sq->GetSkeletonBoneIndexFromMeshBoneIndex(M->GetSkeletalMeshAsset(), i));
					}
					if (C.Bras.Num() == 0) C.Clip = -1;
				}
				if (C.Clip < 0) S = 1;
			}
			C.Salut = S;
			if (S != 0)
			{
				C.TSalut = 0.f;
				if (S == 2)
				{
					const FClipSalut& K = ClipsSalut[C.Clip];
					C.VitesseClip = FMath::Max(1.f, (K.T1 - K.T0) / 2.6f);
					C.DureeSalut = (K.T1 - K.T0) / C.VitesseClip;
					++NbSignes;
				}
				else
				{
					C.DureeSalut = CVarLot3.GetValueOnGameThread() != 0 ? 1.0f : 0.8f;
					++NbHochements;
				}
				C.Duree = FMath::Max(C.Duree, C.T + C.DureeSalut + 0.4f);
				HocheCamilleT = -0.35f;                                  // elle le lui rend, un peu après
			}
			const FString Ligne = FString::Printf(TEXT("%.2f salut %s : %s"), Horloge, *Nom(A), S == 2 ? TEXT("signe de la main") : S == 1 ? TEXT("hochement") : TEXT("aucun (regard seul)"));
			Saluts.Add(Ligne);
			if (Saluts.Num() > 24) Saluts.RemoveAt(0);
			Historique.Add(Ligne);
			if (Historique.Num() > 24) Historique.RemoveAt(0);
			if (CVarRegardJournal.GetValueOnGameThread()) UE_LOG(LogVCRegard, Log, TEXT("%s"), *Ligne);
		}
	}
	if (C.TSalut >= 0.f)
	{
		C.TSalut += Dt;
		if (C.TSalut > C.DureeSalut) C.TSalut = -1.f;
	}
	Ressort(C.PoidsBras, C.PoidsBrasV, (C.Salut == 2 && C.TSalut >= 0.f && C.TSalut < C.DureeSalut - 0.3f) ? 1.f : 0.f, 6.f, Dt);
}

bool FVCRegard::VitrineProche(const FVector2D& P, double Rayon, FVector& OutPos, FVector2D& OutN)
{
	ChargerPoints();
	double Mieux = Rayon * Rayon;
	bool bTrouve = false;
	const FIntPoint K = CaseP(FVector(P, 0.0));
	const int32 R = FMath::CeilToInt(Rayon / 400.0);
	for (int32 dx = -R; dx <= R; ++dx)
	{
		for (int32 dy = -R; dy <= R; ++dy)
		{
			const TArray<int32>* Liste = GrillePoints.Find(FIntPoint(K.X + dx, K.Y + dy));
			if (!Liste) continue;
			for (int32 i : *Liste)
			{
				const FPoint& Pt = Points[i];
				const FVector2D V = P - FVector2D(Pt.Pos.X, Pt.Pos.Y);
				const double D2 = V.SizeSquared();
				if (D2 >= Mieux || FVector2D::DotProduct(V.GetSafeNormal(), Pt.N) < 0.2) continue;
				Mieux = D2;
				OutPos = Pt.Pos;
				OutN = Pt.N;
				bTrouve = true;
			}
		}
	}
	return bTrouve;
}

const AActor* FVCRegard::CibleActeur() const
{
	return (Actuelle.Genre == EGenre::Passant || Actuelle.Genre == EGenre::Musicien) ? Actuelle.Acteur.Get() : nullptr;
}

// ------------------------------------------------------------------ état (essais)

void FVCRegard::RemiseAZero()
{
	TempsTotal = TempsMax = 0.0;
	NbTicks = NbTraces = NbChoix = NbCoups = 0;
	NbHochements = NbSignes = NbRegardsMutuels = 0;
	NbCroisements = NbMutuelsFace = 0;
	DejaCroises.Reset();
	Saluts.Reset();
}

FString FVCRegard::Etat() const
{
	FString Pass;
	for (const FCoup& C : Coups)
	{
		Pass += FString::Printf(TEXT("%s{\"acteur\": \"%s\", \"t\": %.2f, \"duree\": %.2f, \"poids\": %.2f, \"lacet\": %.1f, \"tangage\": %.1f, \"salut\": %d, \"t_salut\": %.2f, \"poids_bras\": %.2f, \"mutuel\": %.2f}"), Pass.IsEmpty() ? TEXT("") : TEXT(", "),
			*Nom(C.Acteur.Get()), C.T, C.Duree, C.Poids, C.Lacet, C.Tangage, (int32)C.Salut, C.TSalut, C.PoidsBras, C.Mutuel);
	}
	FString Hist;
	for (const FString& H : Historique) Hist += FString::Printf(TEXT("%s\"%s\""), Hist.IsEmpty() ? TEXT("") : TEXT(", "), *H.ReplaceCharWithEscapedChar());
	FString Sal;
	for (const FString& H : Saluts) Sal += FString::Printf(TEXT("%s\"%s\""), Sal.IsEmpty() ? TEXT("") : TEXT(", "), *H.ReplaceCharWithEscapedChar());
	const FString NomCible = Actuelle.Acteur.IsValid() ? Nom(Actuelle.Acteur.Get()) : Actuelle.Nom;
	return FString::Printf(TEXT("{\"actif\": %d, \"camille\": %d, \"conversation\": %d, \"poids\": %.3f, \"cible\": {\"genre\": \"%s\", \"nom\": \"%s\", \"t\": %.2f, \"reste\": %.2f, \"x\": %.0f, \"y\": %.0f, \"z\": %.0f}, "
		"\"voulu\": [%.1f, %.1f], \"buste\": %.1f, \"tete\": [%.1f, %.1f], \"yeux\": [%.1f, %.1f], \"sortie_tete\": [%.1f, %.1f, %.1f], \"variables_abp\": %d, "
		"\"derniere_fin\": \"%s\", \"cibles_fixes\": %d, \"pigeons\": %d, \"nuit\": %.2f, \"passants\": [%s], "
		"\"ticks\": %lld, \"ms_moyen\": %.4f, \"ms_max\": %.4f, \"traces\": %lld, \"choix\": %lld, \"coups_d_oeil\": %lld, \"regards_mutuels\": %lld, \"hochements\": %lld, \"signes\": %lld, \"saluts\": [%s], \"historique\": [%s], "
		"\"lot3\": %d, \"croisements\": %lld, \"mutuels_face\": %lld}"),
		CVarRegard.GetValueOnGameThread(), Corps.IsValid() ? 1 : 0, bConversation ? 1 : 0, Poids, NomGenre((uint8)Actuelle.Genre), *NomCible.ReplaceCharWithEscapedChar(),
		Actuelle.Genre != EGenre::Aucun ? Horloge - Debut : 0.0, Actuelle.Genre != EGenre::Aucun ? Fin - Horloge : 0.0, Actuelle.Pos.X, Actuelle.Pos.Y, Actuelle.Pos.Z,
		Gy, Gp, Ty * Poids, Hy * Poids, Hp * Poids, OeilLacet, OeilTangage, SortieTete.Pitch, SortieTete.Yaw, SortieTete.Roll, (PBuste && PCou && PTete) ? 1 : 0,
		*DerniereFin, Points.Num(), Pigeons.Num(), Nuit, *Pass,
		NbTicks, NbTicks ? 1000.0 * TempsTotal / NbTicks : 0.0, 1000.0 * TempsMax, NbTraces, NbChoix, NbCoups, NbRegardsMutuels, NbHochements, NbSignes, *Sal, *Hist,
		CVarLot3.GetValueOnGameThread(), NbCroisements, NbMutuelsFace);
}
