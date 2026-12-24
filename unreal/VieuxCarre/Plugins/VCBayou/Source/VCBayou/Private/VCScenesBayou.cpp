#include "VCScenesBayou.h"

#include "Camera/PlayerCameraManager.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "VCBayou.h"
#include "VCMagie.h"
#include "VCMeteo.h"

namespace
{
	const FString MAGIE = TEXT("/Game/Magie/");
	const FVector2D PISTE(457.0, 134.0);          // la piste de bal, sur la terre ferme du village
	constexpr float PERIODE = 75.f;               // vie d'une lanterne céleste, s

	FVector Ue(double X, double Y, double Z) { return FVector(X * 100.0, -Y * 100.0, Z * 100.0); }
	float Lacet(float CapDeg) { return -CapDeg; }          // cap du plan (degrés, 0 = est, sens direct) -> lacet Unreal
}

bool UVCScenesBayouSousSysteme::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* W = Cast<UWorld>(Outer);
	return W && (W->WorldType == EWorldType::Game || W->WorldType == EWorldType::PIE) && W->GetName().Contains(TEXT("L_Bayou"));
}

TStatId UVCScenesBayouSousSysteme::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UVCScenesBayouSousSysteme, STATGROUP_Tickables); }

void UVCScenesBayouSousSysteme::Poser(UVCBayouSousSysteme& B)
{
	bPose = true;
	FActorSpawnParameters SP; SP.ObjectFlags |= RF_Transient;
	for (FVCSceneGroupe* G : { &Fete, &Lanternes, &Pecheurs }) G->Acteur = GetWorld()->SpawnActor<AVCBayouPorteur>(SP);
	PoserFete(B);
	PoserLanternes(B);
	PoserPecheurs(B);
	for (FVCSceneGroupe* G : { &Fete, &Lanternes, &Pecheurs }) { G->bVu = true; Montrer(*G, false); }
}

void UVCScenesBayouSousSysteme::Montrer(FVCSceneGroupe& G, bool b)
{
	if (G.bVu == b) return;
	G.bVu = b;
	TArray<UAudioComponent*> S; for (const TObjectPtr<UAudioComponent>& Q : G.Sons) S.Add(Q.Get());
	TArray<UPointLightComponent*> L; for (const TObjectPtr<UPointLightComponent>& Q : G.Lampes) L.Add(Q.Get());
	VCMagie::Montrer(G.Acteur, b, S, L);
	TArray<AActor*> Portes;          // les pirogues : des acteurs à part, attachés
	if (G.Acteur) G.Acteur->GetAttachedActors(Portes);
	for (AActor* A : Portes) A->SetActorHiddenInGame(!b);
}

// ------------------------------------------------------------------ le fais-do-do : piste de planches, guirlandes, quatre musiciens, six couples
void UVCScenesBayouSousSysteme::PoserFete(UVCBayouSousSysteme& B)
{
	AActor* A = Fete.Acteur;
	const float Z = B.Sol(PISTE.X, PISTE.Y) + 0.07f, ZP = Z + 0.06f;          // dessus des planches
	const auto P = [&](double Dx, double Dy, double Dz = 0.0) { return Ue(PISTE.X + Dx, PISTE.Y + Dy, ZP + Dz); };
	VCMagie::Piece(A, MAGIE + TEXT("SM_piste"), Ue(PISTE.X, PISTE.Y, Z));

	// poteaux et guirlandes en ceinture, deux traverses en croix
	TArray<FTransform> Fils, Ampoules;
	const FVector2D Coins[] = { { -4.1, -3.5 }, { 4.1, -3.5 }, { 4.1, 3.5 }, { -4.1, 3.5 } };
	for (const FVector2D& C : Coins) VCMagie::Piece(A, MAGIE + TEXT("SM_poteau"), P(C.X, C.Y, -0.06));
	for (int32 i = 0; i < 4; ++i) VCMagie::Guirlande(Fils, Ampoules, P(Coins[i].X, Coins[i].Y, 3.2), P(Coins[(i + 1) % 4].X, Coins[(i + 1) % 4].Y, 3.2), 45.f, 48.f);
	for (int32 i = 0; i < 2; ++i) VCMagie::Guirlande(Fils, Ampoules, P(Coins[i].X, Coins[i].Y, 3.25), P(Coins[i + 2].X, Coins[i + 2].Y, 3.25), 55.f, 55.f);
	// une guirlande descend vers l'eau, pour appeler les barques
	for (double Dx : { -4.1, 4.1 })
	{
		VCMagie::Piece(A, MAGIE + TEXT("SM_poteau"), Ue(PISTE.X + Dx, PISTE.Y + 8.0, B.Sol(PISTE.X + Dx, PISTE.Y + 8.0) - 0.4));
		VCMagie::Guirlande(Fils, Ampoules, P(Dx, 3.5, 3.2), Ue(PISTE.X + Dx, PISTE.Y + 8.0, B.Sol(PISTE.X + Dx, PISTE.Y + 8.0) + 2.8), 35.f, 50.f);
	}
	if (UInstancedStaticMeshComponent* C = VCMagie::Copies(A, MAGIE + TEXT("SM_fil"), false)) C->AddInstances(Fils, false, true);
	if (UInstancedStaticMeshComponent* C = VCMagie::Copies(A, MAGIE + TEXT("SM_ampoule"), false)) C->AddInstances(Ampoules, false, true);
	for (const FVector2D& C : { FVector2D(-2.4, -1.8), FVector2D(2.4, -1.8), FVector2D(0, 2.0) })
		Fete.Lampes.Add(VCMagie::Lampe(A, P(C.X, C.Y, 2.75), 15.f, 2300.f, 900.f));

	// musiciens, à l'est de la piste, tournés vers l'ouest
	struct FMusicien { const TCHAR* Perso; const TCHAR* Clip; double Dx, Dy; float Cap; };
	const FMusicien Orchestre[] = { { TEXT("Male_Adult_17"), TEXT("joue_guitare"), 4.7, -1.6, 190.f }, { TEXT("Female_Adult_06"), TEXT("chante"), 4.4, -0.2, 180.f },
		{ TEXT("Male_Adult_08"), TEXT("joue_tambour"), 4.8, 1.2, 172.f }, { TEXT("Male_Adult_16"), TEXT("joue_guitare"), 4.5, 2.4, 160.f } };
	const FLinearColor Chemise(0.55f, 0.50f, 0.40f), Toile(0.05f, 0.035f, 0.025f);
	for (const FMusicien& M : Orchestre)
	{
		const FString Clip = M.Clip == FString(TEXT("chante")) && FString(M.Perso).StartsWith(TEXT("Female")) ? TEXT("chante_f") : M.Clip;
		if (USkeletalMeshComponent* C = VCMagie::Gens(A, M.Perso, 0, Clip, P(M.Dx, M.Dy), Lacet(M.Cap), 0.f, &Chemise, &Toile)) VCMagie::Instrument(A, C, Clip);
	}
	Fete.Sons.Add(VCMagie::Son(A, TEXT("magie_cajun"), P(4.6, 0.4, 1.3), 0.85f, 900.f, 7000.f));

	// les couples
	const TCHAR* F[] = { TEXT("Female_Party_01"), TEXT("Female_Adult_12"), TEXT("Female_Party_02"), TEXT("Female_Adult_09"), TEXT("Female_Adult_15"), TEXT("Female_Adult_01") };
	const TCHAR* H[] = { TEXT("Male_Adult_01"), TEXT("Male_Adult_13"), TEXT("Male_Adult_06"), TEXT("Male_Adult_20"), TEXT("Male_Adult_05"), TEXT("Male_Adult_11") };
	for (int32 i = 0; i < 6; ++i)
		for (int32 s = 0; s < 2; ++s)
		{
			const FString Nom = s ? H[i] : F[i];
			const FString Clip = FString::Printf(TEXT("danse_%d"), 1 + (i % 3));
			USkeletalMeshComponent* C = VCMagie::Gens(A, Nom, 0, Clip, P(0, 0), 0.f, 1.7f * i + 0.35f * s);
			Danseurs.Add({ C, float(i) * UE_TWO_PI / 6.f, s ? -1.f : 1.f });
		}
	// ceux qui regardent : au bord de la piste
	struct FBadaud { const TCHAR* Perso; const TCHAR* Clip; double Dx, Dy; float Cap; };
	const FBadaud Badauds[] = { { TEXT("Female_Adult_08"), TEXT("claphands_01"), -4.9, -1.2, 10.f }, { TEXT("Male_Adult_02"), TEXT("drink_idle"), -5.1, 0.2, -8.f }, { TEXT("Female_Adult_10"), TEXT("discussion"), -4.6, 2.3, -40.f },
		{ TEXT("Male_Adult_10"), TEXT("discussion_detendue"), -5.3, 3.0, 130.f }, { TEXT("Male_Adult_12"), TEXT("tape_du_pied"), -1.6, -4.6, 85.f }, { TEXT("Female_Adult_13"), TEXT("applaudit_debout"), 0.2, -4.8, 92.f }, { TEXT("Female_Adult_17"), TEXT("eventail"), 1.9, -4.5, 100.f } };
	int32 k = 0;
	for (const FBadaud& Q : Badauds) VCMagie::Gens(A, Q.Perso, 0, Q.Clip, Ue(PISTE.X + Q.Dx, PISTE.Y + Q.Dy, B.Sol(PISTE.X + Q.Dx, PISTE.Y + Q.Dy)), Lacet(Q.Cap), 2.3f * ++k);
}

// ------------------------------------------------------------------ la nuit des lanternes : elles montent de la rive, d'autres dérivent sur l'eau
void UVCScenesBayouSousSysteme::PoserLanternes(UVCBayouSousSysteme& B)
{
	AActor* A = Lanternes.Acteur;
	FRandomStream R(31);
	Ciel = VCMagie::Copies(A, MAGIE + TEXT("SM_lanterne_ciel"), false);
	Eau = VCMagie::Copies(A, MAGIE + TEXT("SM_lanterne_eau"), false);
	// sur la rive, une file de gens qui lâchent les leurs, tournés vers l'eau
	const TCHAR* Gens[] = { TEXT("Female_Adult_03"), TEXT("Male_Adult_04"), TEXT("Female_Adult_11"), TEXT("Male_Adult_07"), TEXT("Female_Adult_05"), TEXT("Male_Adult_14"), TEXT("Female_Adult_14"), TEXT("Male_Adult_15"), TEXT("Female_Adult_02"), TEXT("Male_Adult_09") };
	const TCHAR* Clips[] = { TEXT("idle_look_around_02"), TEXT("idle_neutral_01"), TEXT("wave_01"), TEXT("idle_breathe_01"), TEXT("montre_du_doigt"), TEXT("photo_telephone"), TEXT("idle_neutral_02"), TEXT("idle_waiting_01"), TEXT("claphands_01"), TEXT("idle_look_around_02") };
	TArray<FVector> Mains;
	for (int32 i = 0; i < 10; ++i)
	{
		const double X = 450.0 + i * 3.6 + R.FRandRange(-0.6f, 0.6f);
		double Y = 143.5;
		while (Y > 134.0 && B.Sol(X, Y) < 0.55f) Y -= 0.3;
		Y -= R.FRandRange(0.f, 0.7f);
		VCMagie::Gens(A, Gens[i], 0, Clips[i], Ue(X, Y, B.Sol(X, Y)), Lacet(90.f + R.FRandRange(-25.f, 25.f)), 1.9f * i);
		Mains.Add(FVector(X, Y + 0.45, B.Sol(X, Y) + 1.15));
	}
	for (int32 i = 0; i < 90; ++i)
	{
		const FVector M = Mains[i % Mains.Num()];
		Departs.Add(FVector4(M.X + R.FRandRange(-1.5f, 1.5f), M.Y + R.FRandRange(-0.2f, 0.8f), M.Z, (i + R.FRandRange(-0.3f, 0.3f)) * PERIODE / 90.f));
	}
	for (int32 i = 0; Flots.Num() < 110 && i < 600; ++i)
	{
		const double X = 462.0 + R.FRandRange(-24.f, 30.f), Y = 147.0 + FMath::Square(R.FRand()) * 17.f;
		if (B.Sol(X, Y) > -0.15f || B.Tronc(X, Y) || FMath::Square(X - 456.0) + FMath::Square(Y - 150.0) < 16.0) continue;          // ni la berge ni la barque
		Flots.Add(FVector4(X, Y, R.FRandRange(0.f, UE_TWO_PI), R.FRandRange(0.f, 100.f)));
	}
	for (const FVector2D& P : { FVector2D(451, 149), FVector2D(463, 151), FVector2D(477, 150), FVector2D(470, 158) })
		Lanternes.Lampes.Add(VCMagie::Lampe(A, Ue(P.X, P.Y, 0.55), 7.f, 2000.f, 750.f));
	for (double X : { 455.0, 474.0 })
		Lanternes.Lampes.Add(VCMagie::Lampe(A, Ue(X, 142.0, 2.6), 10.f, 2000.f, 800.f));
}

// ------------------------------------------------------------------ les pêcheurs de l'aube : trois pirogues, des cannes, l'eau lisse
void UVCScenesBayouSousSysteme::PoserPecheurs(UVCBayouSousSysteme& B)
{
	AActor* Racine = Pecheurs.Acteur;
	FActorSpawnParameters SP; SP.ObjectFlags |= RF_Transient;
	struct FP { FVector2D P; float Cap; const TCHAR* Arriere; const TCHAR* Avant; };
	const FP Places[] = { { { 447.0, 160.5 }, 15.f, TEXT("Male_Adult_02"), nullptr }, { { 474.0, 157.0 }, 165.f, TEXT("Male_Adult_10"), TEXT("Female_Adult_08") }, { { 489.0, 163.0 }, 80.f, TEXT("Male_Adult_18"), nullptr } };
	int32 k = 0;
	for (const FP& Q : Places)
	{
		AActor* A = GetWorld()->SpawnActor<AVCBayouPorteur>(SP);
		A->AttachToActor(Racine, FAttachmentTransformRules::KeepRelativeTransform);
		VCMagie::Piece(A, TEXT("/Game/Bayou/Maillages/SM_barque"), FVector::ZeroVector);
		// assis sur un banc, de profil, la canne dans les mains vers bâbord ou tribord
		const float Cote = k % 2 ? -1.f : 1.f;
		VCMagie::Gens(A, Q.Arriere, 0, TEXT("sit_chair_idle_neutral_01"), FVector(-85, 0, -22), 90.f * Cote, 2.f * k);
		VCMagie::Piece(A, MAGIE + TEXT("SM_canne"), FVector(-85, 38 * Cote, 62), FRotator(0, 90.f * Cote, 0));
		if (Q.Avant)
		{
			VCMagie::Gens(A, Q.Avant, 0, TEXT("sit_chair_idle_neutral_01"), FVector(105, 0, -22), -90.f * Cote, 5.f + k);
			VCMagie::Piece(A, MAGIE + TEXT("SM_canne"), FVector(105, -38 * Cote, 62), FRotator(0, -90.f * Cote, 0));
		}
		VCMagie::Piece(A, TEXT("/Game/Bayou/Maillages/SM_lampe_tempete"), FVector(250, 0, 99));
		Barques.Add({ A, FVector(Q.P.X, Q.P.Y, 0), Q.Cap });
		A->SetActorLocationAndRotation(Ue(Q.P.X, Q.P.Y, 0), FRotator(0, -Q.Cap, 0));
		Pecheurs.Lampes.Add(VCMagie::Lampe(A, FVector(252, 0, 110), 5.f, 2300.f, 600.f));
		++k;
	}
}

void UVCScenesBayouSousSysteme::Tick(float Dt)
{
	Super::Tick(Dt);
	UWorld* W = GetWorld();
	UVCBayouSousSysteme* B = W->GetSubsystem<UVCBayouSousSysteme>();
	const APlayerController* PC = W->GetFirstPlayerController();
	if (!B || !W->HasBegunPlay() || !PC || !PC->PlayerCameraManager) return;
	Dt = FMath::Min(Dt, 0.1f);
	Horloge += Dt;
	if (!bPose) { if (Horloge < 1.5f || !B->Pret()) return; Poser(*B); }
	const float H = B->LireHeure();
	const UVCMeteoSousSysteme* Meteo = UVCMeteoSousSysteme::Obtenir(this);
	const bool bPluie = Meteo && Meteo->GetChoix() >= 2;          // on rentre quand il pleut
	const bool bFete = !bPluie && (H >= 18.4f || H < 0.5f), bNuit = !bPluie && (H >= 19.6f || H < 0.5f), bAube = !bPluie && H >= 5.2f && H < 9.f;
	Montrer(Fete, bFete);
	Montrer(Lanternes, bNuit);
	Montrer(Pecheurs, bAube);

	const FVector Oeil = PC->PlayerCameraManager->GetCameraLocation();
	const double Dist = FVector::Dist2D(Oeil, Ue(PISTE.X, PISTE.Y, 0));
	if (B->Libre())
	{
		if (bFete && !bAnnonceFete && Dist < 7000.0) { bAnnonceFete = true; B->Dire(TEXT("Fais-do-do au village"), TEXT("On danse sous les ampoules ; les lanternes partent de la rive à la nuit.")); }
		if (bAube && !bAnnoncePeche && Dist < 6000.0) { bAnnoncePeche = true; B->Dire(TEXT("Les pêcheurs de l'aube"), TEXT("Trois pirogues attendent sur l'eau lisse.")); }
	}
	if (Dist > 40000.0) return;

	if (bFete)          // les couples tournent sur eux-mêmes et font le tour de la piste
	{
		const float Z = B->Sol(PISTE.X, PISTE.Y) + 0.13f;
		for (const FDanseur& D : Danseurs)
			if (USkeletalMeshComponent* C = D.Corps.Get())
			{
				const float Tour = D.Angle + Horloge * 0.11f, Soi = D.Angle * 2.3f + Horloge * 0.75f;
				const FVector2D M(PISTE.X + 2.45 * FMath::Cos(Tour) * 1.08, PISTE.Y + 2.45 * FMath::Sin(Tour) * 0.95);
				const FVector2D P = M + FVector2D(FMath::Cos(Soi), FMath::Sin(Soi)) * 0.43 * D.Cote;
				const float Cap = FMath::RadiansToDegrees(FMath::Atan2(float(M.Y - P.Y), float(M.X - P.X)));          // face à face
				C->SetRelativeLocationAndRotation(Ue(P.X, P.Y, Z), FRotator(0, Lacet(Cap) - 90.f, 0));
			}
	}
	if (bNuit)
	{
		TArray<FTransform> T;
		T.Reserve(Departs.Num());
		for (const FVector4& D : Departs)
		{
			const float Age = FMath::Fmod(Horloge + float(D.W) + PERIODE * 0.6f, PERIODE);
			const float Vol = FMath::Max(0.f, Age - 4.f);          // quatre secondes dans les mains, le temps que l'air chauffe
			const float Balance = FMath::Min(1.f, Vol / 6.f);
			const double X = D.X - 0.16 * Vol + Balance * 0.55 * FMath::Sin(Vol * 0.23 + D.W), Y = D.Y + 0.34 * Vol + Balance * 0.55 * FMath::Cos(Vol * 0.19 + D.W * 2.0);
			const double Z = D.Z + 0.52 * Vol + 0.0015 * Vol * Vol;
			const float E = FMath::SmoothStep(0.f, 2.5f, Age) * (1.f - FMath::SmoothStep(PERIODE - 6.f, PERIODE, Age));
			T.Add(FTransform(FRotator(Balance * 4.f * FMath::Sin(Vol * 0.7f + D.W), Vol * 4.f + D.W * 30.f, 0), Ue(X, Y, Z), FVector(FMath::Max(0.01f, E) * 1.15f)));
		}
		VCMagie::Deplacer(Ciel, T, AvantCiel);
		T.Reset();
		for (const FVector4& F : Flots)
		{
			const double X = F.X + 0.9 * FMath::Sin(Horloge * 0.021 + F.W), Y = F.Y + 0.6 * FMath::Sin(Horloge * 0.027 + F.W * 1.7);
			T.Add(FTransform(FRotator(0, FMath::RadiansToDegrees(F.Z) + Horloge * 3.f, 0), Ue(X, Y, 0.006 * FMath::Sin(Horloge * 1.3 + F.W))));
		}
		VCMagie::Deplacer(Eau, T, AvantEau);
	}
	if (bAube)
		for (int32 i = 0; i < Barques.Num(); ++i)
			if (AActor* A = Barques[i].Acteur.Get())
			{
				const float Ph = Horloge * 0.8f + i * 2.1f;
				A->SetActorLocationAndRotation(Ue(Barques[i].P.X + 0.25 * FMath::Sin(Horloge * 0.031 + i), Barques[i].P.Y, 0.012 * FMath::Sin(Ph)),
					FRotator(0.3f * FMath::Sin(Ph * 0.7f), -Barques[i].Cap + 4.f * FMath::Sin(Horloge * 0.043f + i), 0.6f * FMath::Sin(Ph)));
			}
}
