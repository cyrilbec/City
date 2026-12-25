#include "VCEffets.h"
#include "VCBayou.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace
{
	// matière translucide et mouillée des images dures ; sans elle (dur.py pas encore passé), une matière opaque du moteur
	UInstancedStaticMeshComponent* Nuee(AActor* H, const FLinearColor& Couleur, float Opacite, int32 N)
	{
		UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere"));
		UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Histoires/Dur/Mat/M_Dur_verre"), nullptr, LOAD_NoWarn);
		const bool bVerre = Base != nullptr;
		if (!Base) { Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial")); }
		if (!M || !Base) { return nullptr; }
		UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(H, NAME_None, RF_Transient);
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(M);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCastShadow(false);
		C->SetupAttachment(H->GetRootComponent());
		C->RegisterComponent();
		UMaterialInstanceDynamic* Mi = UMaterialInstanceDynamic::Create(Base, C);
		if (bVerre)
		{
			Mi->SetVectorParameterValue(TEXT("Teinte"), Couleur);
			Mi->SetScalarParameterValue(TEXT("Alpha"), Opacite);
			Mi->SetScalarParameterValue(TEXT("Rug"), 0.18f);
			Mi->SetScalarParameterValue(TEXT("Spec"), 0.12f);
		}
		else { Mi->SetVectorParameterValue(TEXT("Color"), Couleur); }
		C->SetMaterial(0, Mi);
		for (int32 i = 0; i < N; ++i) { C->AddInstance(FTransform(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector)); }
		return C;
	}
}

void FVCEffets::Montrer(AActor* A, bool bOui)
{
	if (!A) { return; }
	A->SetActorHiddenInGame(!bOui);
	TArray<AActor*> E;
	A->GetAttachedActors(E, true, true);
	for (AActor* X : E) { X->SetActorHiddenInGame(!bOui); }
}

void FVCEffets::Eau(UWorld* W, const FVector& P, float Force, float Duree, float Rayon, bool bSang)
{
	if (!W) { return; }
	FActorSpawnParameters S;
	S.ObjectFlags |= RF_Transient;
	AActor* H = W->SpawnActor<AActor>(S);
	if (!H) { return; }
	USceneComponent* R = NewObject<USceneComponent>(H, TEXT("Racine"), RF_Transient);
	R->SetMobility(EComponentMobility::Movable);
	H->SetRootComponent(R);
	R->RegisterComponent();
	H->SetActorLocation(P);
	FGerbe G;
	G.A = H;
	G.P = P;
	G.Duree = Duree;
	G.Force = Force;
	G.Rayon = Rayon;
	G.Alea.Initialize(GetTypeHash(P.ToString()) + Gerbes.Num());
	const int32 NG = FMath::Clamp(int32(220 * Force), 60, 420), NE = 170;
	G.Gouttes = Nuee(H, bSang ? FLinearColor(0.11f, 0.004f, 0.002f) : FLinearColor(0.20f, 0.19f, 0.15f), bSang ? 0.9f : 0.5f, NG);
	G.Ecume = Nuee(H, bSang ? FLinearColor(0.06f, 0.002f, 0.001f) : FLinearColor(0.24f, 0.22f, 0.16f), bSang ? 0.45f : 0.3f, NE);
	auto Jet = [&G](int32 i, float Naissance)
	{
		const float A = G.Alea.FRandRange(0.f, 2.f * PI), Rr = G.Rayon * FMath::Sqrt(G.Alea.FRand());
		const FVector Dir(FMath::Cos(A), FMath::Sin(A), 0.f);
		G.D[i] = Dir * Rr * 0.6f;
		G.V[i] = Dir * G.Alea.FRandRange(20.f, 170.f) * G.Force + FVector(0, 0, G.Alea.FRandRange(110.f, 430.f) * FMath::Sqrt(G.Force));
		G.N[i] = Naissance;
	};
	G.D.SetNum(NG);
	G.V.SetNum(NG);
	G.N.SetNum(NG);
	// la moitié part d'un coup (le choc), le reste par à-coups tant que ça se débat
	for (int32 i = 0; i < NG; ++i) { Jet(i, i < NG / 2 ? G.Alea.FRandRange(0.f, 0.12f) : G.Alea.FRandRange(0.15f, FMath::Max(0.2f, Duree * 0.75f))); }
	for (int32 i = 0; i < NE; ++i)
	{
		const float A = G.Alea.FRandRange(0.f, 2.f * PI);
		// les bulles se serrent au centre du remous, quelques-unes partent au bord
		G.E.Emplace(FMath::Cos(A), FMath::Sin(A), G.Rayon * (0.08f + 0.92f * FMath::Square(G.Alea.FRand())));
	}
	Gerbes.Add(MoveTemp(G));
}

void FVCEffets::Chute(ACharacter* C, const FVector& De, const FVector& Vers, float Cap, float Bascule, float Duree)
{
	if (!C) { return; }
	bChute = true;
	bEclabousse = false;
	ChuteT = 0.f;
	ChuteD = FMath::Max(0.2f, Duree);
	ChuteCap = Cap;
	ChuteBascule = Bascule;
	ChuteDe = De;
	ChuteVers = Vers;
	// en barque : on la quitte, sinon le siège reprend le personnage à chaque image
	if (UWorld* W = C->GetWorld()) { if (UVCBayouSousSysteme* Ba = W->GetSubsystem<UVCBayouSousSysteme>()) { Ba->Lacher(); } }
	C->GetCharacterMovement()->StopMovementImmediately();
	C->GetCharacterMovement()->DisableMovement();
	C->SetActorEnableCollision(false);
	C->SetActorLocationAndRotation(De + FVector(0, 0, C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()), FRotator(0, Cap, 0), false, nullptr, ETeleportType::TeleportPhysics);
	Montrer(C, true);
}

void FVCEffets::Fin(ACharacter* C)
{
	if (!bChute) { return; }
	bChute = false;
	if (!C) { return; }
	Montrer(C, false);          // sous l'eau : la scène (ou la fin) reprend la main
	C->SetActorRotation(FRotator(0, ChuteCap, 0), ETeleportType::TeleportPhysics);
	C->SetActorEnableCollision(true);
	C->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
}

void FVCEffets::Tick(UWorld* W, ACharacter* C, float Dt)
{
	UVCBayouSousSysteme* Ba = W ? W->GetSubsystem<UVCBayouSousSysteme>() : nullptr;
	if (bChute && C)
	{
		ChuteT += Dt;
		const float K = FMath::Clamp(ChuteT / ChuteD, 0.f, 1.f);
		const float Haut = C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
		// le buste part d'abord, puis tout le corps tombe et s'enfonce
		const float Kh = K * K, Kz = FMath::Pow(K, 2.6f);
		FVector Pied = FMath::Lerp(ChuteDe, ChuteVers, Kh);
		Pied.Z = FMath::Lerp(ChuteDe.Z, ChuteVers.Z, Kz);
		const float Pitch = -ChuteBascule * FMath::Pow(K, 1.6f);
		const FQuat Q = FRotator(Pitch, ChuteCap, 0.f).Quaternion();
		// on pivote autour des pieds, pas du milieu du corps
		C->SetActorLocationAndRotation(Pied + Q.RotateVector(FVector(0, 0, Haut)), Q, false, nullptr, ETeleportType::TeleportPhysics);
		if (!bEclabousse && K > 0.72f)
		{
			bEclabousse = true;
			const FVector Tete = Pied + Q.RotateVector(FVector(0, 0, Haut * 1.4f));
			Eau(W, FVector(Tete.X, Tete.Y, 2.f), 1.3f, 2.6f, 75.f);
		}
		if (ChuteT > ChuteD + 0.9f) { Fin(C); }
	}
	for (int32 g = Gerbes.Num() - 1; g >= 0; --g)
	{
		FGerbe& G = Gerbes[g];
		G.T += Dt;
		if (!G.A.IsValid() || G.T > G.Duree + 2.5f)
		{
			if (G.A.IsValid()) { G.A->Destroy(); }
			Gerbes.RemoveAt(g);
			continue;
		}
		const float Vie = FMath::Clamp((G.Duree - G.T) / 0.8f, 0.f, 1.f);
		if (Ba && Vie > 0.f) { Ba->Remuer(G.P + FVector(G.Alea.FRandRange(-0.5f, 0.5f), G.Alea.FRandRange(-0.5f, 0.5f), 0.f) * G.Rayon, FMath::Min(1.f, G.Force)); }
		if (UInstancedStaticMeshComponent* I = G.Gouttes.Get())
		{
			for (int32 i = 0; i < G.N.Num(); ++i)
			{
				const float t = G.T - G.N[i];
				FVector Q = G.D[i] + G.V[i] * t + FVector(0, 0, -490.f * t * t);
				const bool bVisible = t > 0.f && Q.Z > -2.f;
				// gouttes étirées dans le sens de leur course
				const FVector Vt = G.V[i] + FVector(0, 0, -980.f * t);
				const float Taille = bVisible ? 0.003f + 0.009f * float((i * 37) % 11) / 10.f : 0.f;
				const FRotator Ro = Vt.Rotation();
				I->UpdateInstanceTransform(i, FTransform(Ro, Q, FVector(Taille * 3.f, Taille, Taille)), false, i == G.N.Num() - 1, true);
			}
		}
		if (UInstancedStaticMeshComponent* I = G.Ecume.Get())
		{
			const float Ouvre = 1.f - FMath::Exp(-G.T * 1.3f);
			for (int32 i = 0; i < G.E.Num(); ++i)
			{
				const float Bout = 0.5f + 0.5f * FMath::Sin(G.T * (5.f + (i % 7)) + i * 1.7f);
				const float Calme = FMath::Clamp((G.Duree + 2.5f - G.T) / 2.5f, 0.f, 1.f);
				const float Rr = G.E[i].Z * (0.35f + 1.1f * Ouvre);
				const FVector Q(G.E[i].X * Rr, G.E[i].Y * Rr, 0.5f);
				const float D = (0.005f + 0.020f * FMath::Square(float((i * 53) % 9) / 8.f)) * Calme * (0.55f + 0.45f * Bout);
				// petits dômes : des bulles qui crèvent et reviennent, pas des disques posés sur l'eau
				const float Plat = G.T < G.Duree ? 0.35f + 0.4f * Bout : 0.3f;
				I->UpdateInstanceTransform(i, FTransform(FQuat::Identity, Q, FVector(D, D, D * Plat)), false, i == G.E.Num() - 1, true);
			}
		}
	}
}

void FVCEffets::Arreter(ACharacter* C)
{
	if (bChute) { Fin(C); Montrer(C, true); }
	for (FGerbe& G : Gerbes) { if (G.A.IsValid()) { G.A->Destroy(); } }
	Gerbes.Reset();
}
