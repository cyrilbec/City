#include "VCObstacles.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SceneComponent.h"
#include "CollisionQueryParams.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Actor.h"

void FVCObstacles::Recenser(UWorld* W, float Dt)
{
	if (!W || (Attente -= Dt) > 0.0) { return; }
	Attente = 1.0;
	if (!ClassePassant.IsValid()) { ClassePassant = LoadClass<AActor>(nullptr, TEXT("/Game/Foule/BP_Passant.BP_Passant_C"), nullptr, LOAD_NoWarn | LOAD_Quiet); }
	if (!ClasseFigurant.IsValid()) { ClasseFigurant = LoadClass<AActor>(nullptr, TEXT("/Game/Foule/BP_Figurant.BP_Figurant_C"), nullptr, LOAD_NoWarn | LOAD_Quiet); }
	if (!ClasseVoiture.IsValid()) { ClasseVoiture = LoadClass<AActor>(nullptr, TEXT("/Game/Foule/BP_Voiture.BP_Voiture_C"), nullptr, LOAD_NoWarn | LOAD_Quiet); }
	auto Composant = [](AActor* A, const TCHAR* Nom) -> USceneComponent*
	{
		for (UActorComponent* C : A->GetComponents()) { if (C && C->GetFName() == Nom) { return Cast<USceneComponent>(C); } }
		return nullptr;
	};
	TMap<const AActor*, FVector2D> Anciens;
	for (const FPieton& P : Pietons) { if (P.bVu) { Anciens.Add(P.A.Get(), P.Avant); } }
	for (const FAutre& V : Autos) { if (V.bVu) { Anciens.Add(V.A.Get(), V.Avant); } }
	Pietons.Reset();
	Autos.Reset();
	auto Retrouve = [&Anciens](const AActor* A, FVector2D& Avant, bool& bVu) { if (const FVector2D* P = Anciens.Find(A)) { Avant = *P; bVu = true; } };
	for (UClass* Cl : { ClassePassant.Get(), ClasseFigurant.Get() })
	{
		if (!Cl) { continue; }
		for (TActorIterator<AActor> It(W, Cl); It; ++It)
		{
			FPieton& P = Pietons.AddDefaulted_GetRef();
			P.A = *It;
			USceneComponent* C = Composant(*It, TEXT("Corps"));
			P.Corps = C ? C : It->GetRootComponent();
			Retrouve(*It, P.Avant, P.bVu);
		}
	}
	if (ClasseVoiture.IsValid())
	{
		for (TActorIterator<AActor> It(W, ClasseVoiture.Get()); It; ++It)
		{
			FAutre& V = Autos.AddDefaulted_GetRef();
			V.A = *It;
			USceneComponent* C = Composant(*It, TEXT("Corps"));
			V.Corps = C ? C : It->GetRootComponent();
			if (const UInstancedStaticMeshComponent* I = Cast<UInstancedStaticMeshComponent>(Composant(*It, TEXT("Caisse"))); I && I->GetStaticMesh())
			{
				const FBox B = I->GetStaticMesh()->GetBoundingBox();         // maillage tourné de -90 degrés : sa longueur est son Y
				V.Arriere = B.Min.Y;
				V.Devant = B.Max.Y;
			}
			if (const UInstancedStaticMeshComponent* I = Cast<UInstancedStaticMeshComponent>(Composant(*It, TEXT("Mule"))); I && I->GetInstanceCount() > 0) { V.bMule = true; V.Devant = FMath::Max(V.Devant, 515.f); }
			Retrouve(*It, V.Avant, V.bVu);
		}
	}
}

void FVCObstacles::Relever(const FVector& Autour, float Rayon, float Dt, TArray<FVCDisque>& Out)
{
	const FVector2D O(Autour.X, Autour.Y);
	auto Vitesse = [Dt](const FVector2D& P, FVector2D& Avant, bool& bVu)
	{
		FVector2D V = bVu && Dt > 0.f ? (P - Avant) / Dt : FVector2D::ZeroVector;
		if (V.SizeSquared() > 3000.0 * 3000.0) { V = FVector2D::ZeroVector; }
		Avant = P;
		bVu = true;
		return V;
	};
	for (FPieton& X : Pietons)
	{
		AActor* A = X.A.Get();
		const USceneComponent* C = X.Corps.Get();
		if (!A || !C || A->IsHidden()) { X.bVu = false; continue; }
		const FVector L = C->GetComponentLocation();
		const FVector2D P(L.X, L.Y);
		if (FVector2D::DistSquared(P, O) > double(Rayon) * Rayon || FMath::Abs(L.Z - Autour.Z) > 300.0) { X.bVu = false; continue; }
		const FVector2D V = Vitesse(P, X.Avant, X.bVu);
		Out.Add({ P, V, 32.f, FVCDisque::Pieton, A });
	}
	for (FAutre& X : Autos)
	{
		AActor* A = X.A.Get();
		const USceneComponent* C = X.Corps.Get();
		if (!A || !C || A->IsHidden()) { X.bVu = false; continue; }
		const FVector L = C->GetComponentLocation();
		const FVector2D P(L.X, L.Y);
		if (FVector2D::DistSquared(P, O) > FMath::Square(double(Rayon) + 600.0)) { X.bVu = false; continue; }
		const FVector2D F = FVector2D(C->GetForwardVector().X, C->GetForwardVector().Y).GetSafeNormal();
		const FVector2D V = Vitesse(P, X.Avant, X.bVu);
		const float Fin = X.bMule ? 240.f : X.Devant;
		for (float S = X.Arriere + 95.f; ; S += 140.f)
		{
			const float Si = FMath::Min(S, Fin - 95.f);
			Out.Add({ P + F * Si, V, 100.f, FVCDisque::Circulation, A });
			if (S >= Fin - 95.f) { break; }
		}
		if (X.bMule) { for (float S = 300.f; S <= X.Devant; S += 80.f) { Out.Add({ P + F * S, V, 48.f, FVCDisque::Circulation, A }); } }
	}
}

void FVCObstacles::Ignorer(FCollisionQueryParams& Q) const
{
	for (const FPieton& P : Pietons) { if (P.A.IsValid()) { Q.AddIgnoredActor(P.A.Get()); } }
	for (const FAutre& V : Autos) { if (V.A.IsValid()) { Q.AddIgnoredActor(V.A.Get()); } }
}

void FVCObstacles::Degager(const TArray<FVector>& Ligne, float Couloir, const FVector& Vehicule, const FVector& Oeil, const FVector& Regard, bool bTout)
{
	if (Couloir <= 0.f || Ligne.Num() < 2) { return; }
	for (const FAutre& X : Autos)
	{
		AActor* A = X.A.Get();
		const USceneComponent* C = X.Corps.Get();
		if (!A || !C || A->IsHidden()) { continue; }
		const FVector P = C->GetComponentLocation();
		bool bDans = false;
		for (int32 i = 0; i + 1 < Ligne.Num() && !bDans; ++i) { bDans = FMath::PointDistToSegment(FVector(P.X, P.Y, 0), FVector(Ligne[i].X, Ligne[i].Y, 0), FVector(Ligne[i + 1].X, Ligne[i + 1].Y, 0)) < Couloir; }
		if (!bDans) { continue; }
		if (!bTout)
		{
			const bool bLoin = FVector::Dist2D(P, Vehicule) > 7000.0;
			const bool bDerriere = FVector::DotProduct((P - Oeil).GetSafeNormal2D(), Regard.GetSafeNormal2D()) < 0.2 && FVector::Dist2D(P, Vehicule) > 2000.0;
			if (!bLoin && !bDerriere) { continue; }
		}
		A->SetActorHiddenInGame(true);
		Caches.Add(A);
	}
}

void FVCObstacles::Rendre()
{
	for (const TWeakObjectPtr<AActor>& A : Caches) { if (A.IsValid()) { A->SetActorHiddenInGame(false); } }
	Caches.Reset();
}
