#include "VCScenesGarden.h"

#include "Animation/AnimationAsset.h"
#include "Animation/Skeleton.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "VCGarden.h"
#include "VCMagie.h"
#include "VCMeteo.h"

namespace
{
	const FString MAGIE = TEXT("/Game/Magie/");
	constexpr double RUE = -4.85;                 // axe de la chaussée nord de l'avenue
	constexpr double BOUT = 48.0;                 // le défilé fait l'aller et le retour entre -48 et 48
	constexpr float ALLURE = 0.8f;
	FVector Ue(double X, double Y, double Z) { return FVector(X * 100.0, -Y * 100.0, Z * 100.0); }
	double Sol(double Y) { return Y < -3.55 && Y > -6.3 ? -0.14 : 0.02; }
}

bool UVCScenesGardenSousSysteme::ShouldCreateSubsystem(UObject* Outer) const
{
	FVCZone Z;
	return VCZones::Ici(Cast<UWorld>(Outer), TEXT("garden"), TEXT("L_GardenDistrict"), Z);
}

TStatId UVCScenesGardenSousSysteme::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UVCScenesGardenSousSysteme, STATGROUP_Tickables); }

void UVCScenesGardenSousSysteme::Poser()
{
	bPose = true;
	FActorSpawnParameters SP; SP.ObjectFlags |= RF_Transient;
	Defile = GetWorld()->SpawnActor<AVCQuartierPorteur>(SP);
	Bal = GetWorld()->SpawnActor<AVCQuartierPorteur>(SP);
	const FTransform Place = GetWorld()->GetSubsystem<UVCGardenSousSysteme>()->LaZone().T;
	Defile->SetActorTransform(Place);
	Bal->SetActorTransform(Place);
	PoserDefile();
	PoserBal();
	bDefile = bBal = true;
	Montrer(0, false);
	Montrer(1, false);
}

void UVCScenesGardenSousSysteme::Montrer(int32 Scene, bool b)
{
	bool& Vu = Scene ? bBal : bDefile;
	if (Vu == b) return;
	Vu = b;
	TArray<UAudioComponent*> S; for (const TObjectPtr<UAudioComponent>& Q : Scene ? SonsBal : SonsDefile) S.Add(Q.Get());
	TArray<UPointLightComponent*> L; if (Scene) for (const TObjectPtr<UPointLightComponent>& Q : LampesBal) L.Add(Q.Get());
	VCMagie::Montrer(Scene ? Bal : Defile, b, S, L);
	if (!Scene && b) Tete = 40.f;          // le cortège repart du même endroit : la fanfare arrive devant les maisons
}

// ------------------------------------------------------------------ le second line : le meneur, les ombrelles, la fanfare, ceux qui suivent en dansant
void UVCScenesGardenSousSysteme::PoserDefile()
{
	struct FP { const TCHAR* Perso; const TCHAR* Buste; float Recul, Cote; int32 Ombrelle; const TCHAR* Son; int32 Habit; };          // habit : 0 fanfare, 1 meneur, 2 fête
	const FP Gens[] = {
		{ TEXT("Male_Adult_07"), TEXT("danse_2"), 0.f, 0.f, -1, nullptr, 1 },
		{ TEXT("Female_Adult_12"), TEXT("umbrella_idle_01"), 1.6f, -0.65f, 0, nullptr, 2 }, { TEXT("Female_Adult_09"), TEXT("umbrella_idle_01"), 1.9f, 0.65f, 1, nullptr, 2 },
		{ TEXT("Male_Adult_13"), TEXT("joue_trombone"), 3.6f, -0.6f, -1, TEXT("fanfare_trombone_0"), 0 }, { TEXT("Male_Adult_01"), TEXT("joue_trompette"), 3.8f, 0.6f, -1, TEXT("fanfare_trompette_0"), 0 },
		{ TEXT("Female_Adult_06"), TEXT("joue_saxophone"), 5.3f, -0.6f, -1, TEXT("fanfare_saxophone_0"), 0 }, { TEXT("Male_Adult_06"), TEXT("joue_trompette"), 5.5f, 0.6f, -1, TEXT("fanfare_trompette_1"), 0 },
		{ TEXT("Male_Adult_17"), TEXT("joue_souba"), 7.2f, 0.f, -1, TEXT("fanfare_souba_0"), 0 },
		{ TEXT("Male_Adult_08"), TEXT("joue_tambour"), 8.8f, -0.6f, -1, TEXT("fanfare_caisse_0"), 0 }, { TEXT("Male_Adult_16"), TEXT("joue_grosse_caisse"), 9.0f, 0.6f, -1, TEXT("fanfare_grosse_caisse_0"), 0 },
		{ TEXT("Female_Party_01"), TEXT("umbrella_idle_01"), 11.0f, -0.6f, 2, nullptr, 2 }, { TEXT("Male_Adult_20"), TEXT("danse_1"), 11.3f, 0.6f, -1, nullptr, 2 },
		{ TEXT("Female_Adult_15"), TEXT("danse_3"), 12.5f, 0.55f, -1, nullptr, 2 }, { TEXT("Male_Adult_05"), TEXT("umbrella_idle_01"), 12.9f, -0.55f, 3, nullptr, 2 },
		{ TEXT("Female_Adult_01"), TEXT("umbrella_idle_01"), 14.4f, 0.6f, 0, nullptr, 2 }, { TEXT("Male_Adult_11"), TEXT("claphands_01"), 14.1f, -0.6f, -1, nullptr, 2 },
		{ TEXT("Female_Party_02"), TEXT("danse_2"), 15.9f, -0.3f, -1, nullptr, 2 }, { TEXT("Female_Adult_14"), TEXT("umbrella_idle_01"), 17.0f, 0.45f, 1, nullptr, 2 } };
	const FLinearColor Blanc(0.72f, 0.70f, 0.64f), Noir(0.015f, 0.014f, 0.018f), Or(0.62f, 0.34f, 0.04f);
	const FLinearColor Vifs[] = { { 0.50f, 0.03f, 0.05f }, { 0.03f, 0.20f, 0.55f }, { 0.65f, 0.45f, 0.03f }, { 0.04f, 0.34f, 0.16f }, { 0.45f, 0.04f, 0.32f }, { 0.75f, 0.72f, 0.66f } };
	int32 i = 0;
	for (const FP& Q : Gens)
	{
		const FString Perso = Q.Perso;
		const FLinearColor Haut = Q.Habit == 0 ? Blanc : Q.Habit == 1 ? Or : Vifs[i % 6];
		const FLinearColor Bas = Q.Habit == 2 ? Vifs[(i + 3) % 6] * 0.6f : Noir;
		USkeletalMeshComponent* C = VCMagie::Gens(Defile, Perso, 0, TEXT("walk_stroll_02"), FVector::ZeroVector, 0.f, 0.37f * i, &Haut, &Bas);
		++i;
		if (!C) continue;
		C->bEnableUpdateRateOptimizations = false;
		FMembre M;
		M.Corps = C; M.Recul = Q.Recul; M.Cote = Q.Cote; M.Phase = 0.77f * i;
		M.Buste = VCMagie::Clip(Perso, Q.Buste);
		const USkeletalMesh* Sk = C->GetSkeletalMeshAsset();
		const FReferenceSkeleton& Ref = Sk->GetRefSkeleton();
		const int32 Echine = C->GetBoneIndex(VCMagie::Os(C, TEXT("Bip01-Spine")));
		for (int32 b = 0; b < Ref.GetNum(); ++b)
		{
			bool bHaut = false;
			for (int32 p = b; p != INDEX_NONE; p = Ref.GetParentIndex(p)) bHaut |= p == Echine;
			M.Os.Add(bHaut && Sk->GetSkeleton() ? Sk->GetSkeleton()->GetReferenceSkeleton().FindBoneIndex(Ref.GetBoneName(b)) : INDEX_NONE);
		}
		VCMagie::Instrument(Defile, C, Q.Buste);
		if (Q.Ombrelle >= 0) M.Ombrelle = VCMagie::Piece(Defile, FString::Printf(TEXT("%sSM_ombrelle%d"), *MAGIE, Q.Ombrelle), FVector::ZeroVector);
		if (Q.Son) SonsDefile.Add(VCMagie::Son(Defile, Q.Son, FVector(0, 0, 130), 0.75f, 700.f, 6000.f, C));
		const int32 Rang = Membres.Add(M);
		C->RegisterOnBoneTransformsFinalizedDelegate(FOnBoneTransformsFinalizedMultiCast::FDelegate::CreateWeakLambda(this, [this, Rang]() { Finir(Rang); }));
	}
}

// pose finale : les os du buste prennent les rotations du second clip (mêmes os, mêmes longueurs)
void UVCScenesGardenSousSysteme::Finir(int32 Rang)
{
	if (!Membres.IsValidIndex(Rang)) return;
	const FMembre& M = Membres[Rang];
	USkeletalMeshComponent* C = M.Corps.Get();
	const UAnimSequence* An = M.Buste.Get();
	if (!C || !An || !C->GetSkeletalMeshAsset()) return;
	TArray<FTransform>& CS = const_cast<TArray<FTransform>&>(C->GetComponentSpaceTransforms());
	const FReferenceSkeleton& Ref = C->GetSkeletalMeshAsset()->GetRefSkeleton();
	const int32 N = FMath::Min(CS.Num(), M.Os.Num());
	if (N < 3) return;
	TArray<FTransform, TInlineAllocator<128>> Loc;
	Loc.SetNum(N);
	for (int32 i = 1; i < N; ++i) Loc[i] = CS[i].GetRelativeTransform(CS[Ref.GetParentIndex(i)]);
	const FAnimExtractContext Ctx(double(FMath::Fmod(Temps + (M.Buste.Get()->GetName().Contains(TEXT("joue_")) ? 0.f : M.Phase), An->GetPlayLength())), false);
	for (int32 i = 1; i < N; ++i)
	{
		if (M.Os[i] != INDEX_NONE)
		{
			FTransform A;
			An->GetBoneTransform(A, FSkeletonPoseBoneIndex(M.Os[i]), Ctx, false);
			Loc[i].SetRotation(A.GetRotation());
		}
		CS[i] = Loc[i] * CS[Ref.GetParentIndex(i)];
	}
}

// ------------------------------------------------------------------ le bal sous les chênes : lampions tendus des grilles aux troncs, orchestre, valseurs
void UVCScenesGardenSousSysteme::PoserBal()
{
	TArray<FTransform> Fils, Ampoules, Lampions[3];
	const double X0 = -9.0, X1 = 9.0;
	// zigzag de lampions entre la grille (nord) et les chênes (sud), deux lignes d'ampoules le long
	for (int32 i = 0; i < 8; ++i)
	{
		const double Xa = X0 + i * 2.3, Xb = Xa + 2.3;
		TArray<FTransform> L;
		VCMagie::Guirlande(Fils, L, Ue(Xa, i % 2 ? -6.5 : -0.25, 3.45), Ue(Xb, i % 2 ? -0.25 : -6.5, 3.45), 38.f, 78.f, 15.f);
		for (int32 k = 0; k < L.Num(); ++k) Lampions[(i + k) % 3].Add(L[k]);
	}
	for (double Y : { -0.25, -6.5 })
		for (int32 i = 0; i < 3; ++i) VCMagie::Guirlande(Fils, Ampoules, Ue(X0 + i * 6.0, Y, 3.5), Ue(X0 + (i + 1) * 6.0, Y, 3.5), 28.f, 50.f);
	for (double X : { X0, -3.0, 3.0, X1 })
		for (double Y : { -0.25, -6.5 }) VCMagie::Piece(Bal, MAGIE + TEXT("SM_poteau"), Ue(X, Y, Sol(Y)), FRotator::ZeroRotator, FVector(1, 1, 1.08));
	if (UInstancedStaticMeshComponent* C = VCMagie::Copies(Bal, MAGIE + TEXT("SM_fil"), false)) C->AddInstances(Fils, false, false);
	if (UInstancedStaticMeshComponent* C = VCMagie::Copies(Bal, MAGIE + TEXT("SM_ampoule"), false)) C->AddInstances(Ampoules, false, false);
	for (int32 k = 0; k < 3; ++k)
		if (UInstancedStaticMeshComponent* C = VCMagie::Copies(Bal, FString::Printf(TEXT("%sSM_lampion%d"), *MAGIE, k), false)) C->AddInstances(Lampions[k], false, false);
	for (double X : { -6.5, -2.0, 2.5, 7.0 }) LampesBal.Add(VCMagie::Lampe(Bal, Ue(X, -3.4, 3.0), 20.f, 2300.f, 800.f));

	// l'orchestre sur le trottoir, à l'est, tourné vers l'ouest
	struct FMusicien { const TCHAR* Perso; const TCHAR* Clip; double X, Y; };
	const FMusicien Orchestre[] = { { TEXT("Male_Adult_02"), TEXT("joue_guitare"), 8.2, -1.2 }, { TEXT("Female_Adult_10"), TEXT("chante_f"), 7.4, -2.4 }, { TEXT("Male_Adult_10"), TEXT("joue_saxophone"), 8.1, -3.4 },
		{ TEXT("Male_Adult_12"), TEXT("joue_trompette"), 8.4, -4.7 } };
	const FLinearColor Creme(0.60f, 0.55f, 0.44f), Sombre(0.02f, 0.018f, 0.022f);
	for (const FMusicien& M : Orchestre)
		if (USkeletalMeshComponent* C = VCMagie::Gens(Bal, M.Perso, 0, M.Clip, Ue(M.X, M.Y, Sol(M.Y)), 180.f, 0.f, &Creme, &Sombre)) VCMagie::Instrument(Bal, C, M.Clip);
	SonsBal.Add(VCMagie::Son(Bal, TEXT("musique_bar_jazz_0"), Ue(7.8, -2.8, 1.4), 1.f, 800.f, 5500.f));

	// les couples
	const TCHAR* F[] = { TEXT("Female_Party_01"), TEXT("Female_Adult_08"), TEXT("Female_Party_02"), TEXT("Female_Adult_13"), TEXT("Female_Adult_03"), TEXT("Female_Adult_17"), TEXT("Female_Adult_05") };
	const TCHAR* H[] = { TEXT("Male_Adult_03"), TEXT("Male_Adult_04"), TEXT("Male_Adult_09"), TEXT("Male_Adult_14"), TEXT("Male_Adult_15"), TEXT("Male_Adult_18"), TEXT("Male_Adult_19") };
	const FVector2D Places[] = { { -6.8, -2.2 }, { -4.9, -4.9 }, { -2.7, -2.6 }, { -0.4, -4.6 }, { 1.2, -1.9 }, { 3.2, -4.4 }, { 5.0, -2.5 } };
	for (int32 i = 0; i < 7; ++i)
		for (int32 s = 0; s < 2; ++s)
		{
			const FString Nom = s ? H[i] : F[i];
			USkeletalMeshComponent* C = VCMagie::Gens(Bal, Nom, 0, FString::Printf(TEXT("danse_%d"), 1 + i % 3), FVector::ZeroVector, 0.f, 1.3f * i + 0.4f * s);
			Danseurs.Add({ C, Places[i], 1.3f * i, s ? -1.f : 1.f });
		}
	// au bord, on regarde et on bavarde
	struct FBadaud { const TCHAR* Perso; const TCHAR* Clip; double X, Y; float Cap; };
	const FBadaud Badauds[] = { { TEXT("Female_Adult_11"), TEXT("discussion"), -9.3, -1.4, -20.f }, { TEXT("Male_Adult_21"), TEXT("discussion_detendue"), -8.4, -0.8, 205.f }, { TEXT("Female_Adult_07"), TEXT("claphands_01"), -3.4, -0.8, -95.f },
		{ TEXT("Male_Adult_05"), TEXT("drink_idle"), -1.9, -0.75, -80.f }, { TEXT("Female_Adult_04"), TEXT("applaudit_debout"), 4.2, -0.8, -100.f }, { TEXT("Male_Adult_11"), TEXT("tape_du_pied"), -10.0, -4.4, 0.f } };
	int32 k = 0;
	for (const FBadaud& Q : Badauds) VCMagie::Gens(Bal, Q.Perso, 0, Q.Clip, Ue(Q.X, Q.Y, Sol(Q.Y)), -Q.Cap, 2.1f * ++k);
}

void UVCScenesGardenSousSysteme::Tick(float Dt)
{
	Super::Tick(Dt);
	UWorld* W = GetWorld();
	UVCGardenSousSysteme* G = W->GetSubsystem<UVCGardenSousSysteme>();
	const APlayerController* PC = W->GetFirstPlayerController();
	if (!G || !W->HasBegunPlay() || !PC || !PC->PlayerCameraManager) return;
	Dt = FMath::Min(Dt, 0.1f);
	if (!G->Posee())          // grande carte : le quartier a été retiré, les scènes aussi
	{
		if (bPose)
		{
			if (Defile) Defile->Destroy();
			if (Bal) Bal->Destroy();
			Defile = nullptr; Bal = nullptr;
			Membres.Empty(); Danseurs.Empty(); SonsDefile.Empty(); SonsBal.Empty(); LampesBal.Empty();
			bPose = bDefile = bBal = false; Horloge = 0.f;
		}
		return;
	}
	Horloge += Dt; Temps += Dt;
	if (!bPose) { if (Horloge < 1.5f) return; Poser(); }
	const float H = G->LireHeure();
	const UVCMeteoSousSysteme* Meteo = UVCMeteoSousSysteme::Obtenir(this);
	const bool bPluie = Meteo && Meteo->GetChoix() >= 2;
	const bool bJ = !bPluie && H >= 14.5f && H < 18.3f, bS = !bPluie && H >= 18.3f && H < 23.5f;
	Montrer(0, bJ);
	Montrer(1, bS);
	G->Ceder(bJ || bS, bS);          // la calèche attend ; le soir, les promeneurs contournent le bal
	const FVector Oeil = PC->PlayerCameraManager->GetCameraLocation();
	if (G->Libre())
	{
		if (bJ && !bAnnonceDefile && Membres.Num() && Membres[0].Corps.IsValid() && FVector::Dist2D(Oeil, Membres[0].Corps->GetComponentLocation()) < 2500.0)
		{ bAnnonceDefile = true; G->Annoncer(TEXT("Second line"), TEXT("La fanfare descend l'avenue : ombrelles, mouchoirs, qui veut suit.")); }
		if (bS && !bAnnonceBal && FVector::Dist2D(Oeil, G->LaZone().Monde(Ue(0, -3, 0))) < 3000.0)
		{ bAnnonceBal = true; G->Annoncer(TEXT("Le bal sous les chênes"), TEXT("Ce soir la rue est aux danseurs.")); }
	}

	if (bJ)          // le cortège avance ; la position d'un membre est celle de la tête moins son recul, sur un aller et retour
	{
		Tete += ALLURE * Dt;
		const double Tour = 4.0 * BOUT;
		for (const FMembre& M : Membres)
		{
			USkeletalMeshComponent* C = M.Corps.Get();
			if (!C) continue;
			const double S = FMath::Fmod(FMath::Fmod(Tete - M.Recul, Tour) + Tour, Tour);
			const bool bAller = S < 2.0 * BOUT;
			const double X = bAller ? -BOUT + S : 3.0 * BOUT - S;
			const double Y = RUE + (bAller ? M.Cote : -M.Cote) + 0.12 * FMath::Sin(Temps * 1.7f + M.Phase);
			const float Balance = 6.f * FMath::Sin(Temps * 3.2f + M.Phase * (M.Buste.IsValid() && M.Buste->GetName().Contains(TEXT("danse")) ? 1.f : 0.2f));
			C->SetRelativeLocationAndRotation(Ue(X, Y, Sol(Y)), FRotator(0, (bAller ? 0.f : 180.f) - 90.f + Balance, 0));
			if (UStaticMeshComponent* O = M.Ombrelle.Get())
			{
				const FVector MainD = C->GetSocketLocation(VCMagie::Os(C, TEXT("Bip01-R-Hand"))), MainG = C->GetSocketLocation(VCMagie::Os(C, TEXT("Bip01-L-Hand")));
				const FVector Main = MainD.Z > MainG.Z ? MainD : MainG;
				const float Haut = FMath::Max(0.f, 6.f * FMath::Sin(Temps * 3.2f + M.Phase));
				O->SetWorldLocationAndRotation(Main + FVector(0, 0, Haut), FRotator(5.f * FMath::Sin(Temps * 2.3f + M.Phase), Temps * 50.f + M.Phase * 40.f, 6.f * FMath::Sin(Temps * 1.9f + M.Phase)));
			}
		}
	}
	if (bS)
		for (const FDanseur& D : Danseurs)          // les couples tournent, et dérivent un peu
			if (USkeletalMeshComponent* C = D.Corps.Get())
			{
				const float Soi = D.Phase + Temps * 0.8f;
				const FVector2D M = D.C + FVector2D(0.45 * FMath::Sin(Temps * 0.13f + D.Phase), 0.3 * FMath::Cos(Temps * 0.17f + D.Phase));
				const FVector2D P = M + FVector2D(FMath::Cos(Soi), FMath::Sin(Soi)) * 0.43 * D.Cote;
				const float Cap = FMath::RadiansToDegrees(FMath::Atan2(float(M.Y - P.Y), float(M.X - P.X)));
				C->SetRelativeLocationAndRotation(Ue(P.X, P.Y, Sol(P.Y)), FRotator(0, -Cap - 90.f, 0));
			}
}
