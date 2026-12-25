#include "VCVehicule.h"

#include "CollisionQueryParams.h"
#include "Components/AudioComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace
{
	FVector2D Dir2(float Deg) { float S, C; FMath::SinCos(&S, &C, FMath::DegreesToRadians(Deg)); return FVector2D(C, S); }
	const FCollisionObjectQueryParams Decor(ECC_WorldStatic);
}

bool FVCVehicule::Creer(UWorld* W, const TSharedPtr<FJsonObject>& Def, const FString& MeshDefaut, const FVector& Lieu, float CapDeg, bool bJoueur)
{
	Detruire();
	if (!W) { return false; }
	Monde = W;
	FActorSpawnParameters S;
	S.ObjectFlags |= RF_Transient;
	AActor* H = W->SpawnActor<AActor>(S);
	if (!H) { return false; }
	USceneComponent* R = NewObject<USceneComponent>(H, TEXT("Racine"), RF_Transient);
	R->SetMobility(EComponentMobility::Movable);
	H->SetRootComponent(R);
	R->RegisterComponent();
	Acteur = H;

	FString Mesh = MeshDefaut;
	double LacetMesh = -90.0;                 // les modules de la ville ont l'avant vers +y
	bool bPhares = true;
	const TArray<TSharedPtr<FJsonValue>>* Teinte = nullptr;
	if (Def.IsValid())
	{
		Def->TryGetStringField(TEXT("mesh"), Mesh);
		Def->TryGetNumberField(TEXT("lacet"), LacetMesh);
		Def->TryGetBoolField(TEXT("phares"), bPhares);
		Def->TryGetArrayField(TEXT("teinte"), Teinte);
	}
	const FRotator Tourne(0.f, float(LacetMesh), 0.f);
	float Haut = 200.f;
	for (const FString& Chemin : { Mesh, Mesh + TEXT("__verre") })
	{
		UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, *Chemin, nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (!M) { continue; }
		const FBox B = M->GetBoundingBox();
		if (Chemin == Mesh)
		{
			const FBox T = B.TransformBy(FTransform(Tourne));
			DemiLong = FMath::Clamp(float(T.GetExtent().X), 180.f, 340.f);
			DemiLarge = FMath::Clamp(float(T.GetExtent().Y), 85.f, 110.f);
			Haut = float(B.Max.Z);
		}
		UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(H, NAME_None, RF_Transient);
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(M);
		C->NumCustomDataFloats = 7;
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetupAttachment(R);
		C->SetRelativeRotation(Tourne);
		C->RegisterComponent();
		C->AddInstance(FTransform::Identity);
		// comme les voitures garées : teinte, seconde teinte, tirage
		for (int32 k = 0; k < 7; ++k)
		{
			const float Val = k < 3 && Teinte && Teinte->Num() == 3 ? float((*Teinte)[k]->AsNumber()) : k == 6 ? 0.37f : 0.02f;
			C->SetCustomDataValue(0, k, Val, k == 6);
		}
	}
	auto Lampe = [H, R](UPointLightComponent* L, const FVector& Ou, float Cd, const FLinearColor& Couleur, float Rayon)
	{
		L->SetMobility(EComponentMobility::Movable);
		L->SetupAttachment(R);
		L->SetRelativeLocation(Ou);
		L->RegisterComponent();
		L->SetIntensityUnits(ELightUnits::Candelas);
		L->SetIntensity(Cd);
		L->SetLightColor(Couleur);
		L->SetAttenuationRadius(Rayon);
		L->SetCastShadows(false);
	};
	if (bPhares)
	{
		for (const float Y : { -0.62f, 0.62f })
		{
			USpotLightComponent* L = NewObject<USpotLightComponent>(H, NAME_None, RF_Transient);
			Lampe(L, FVector(DemiLong + 12.f, Y * DemiLarge, Haut * 0.42f), bJoueur ? 420.f : 300.f, FLinearColor(1.f, 0.87f, 0.64f), 3200.f);
			L->SetRelativeRotation(FRotator(-4.f, 0.f, 0.f));
			L->SetOuterConeAngle(33.f);
			L->SetInnerConeAngle(14.f);
			UPointLightComponent* F = NewObject<UPointLightComponent>(H, NAME_None, RF_Transient);
			Lampe(F, FVector(-DemiLong - 14.f, Y * DemiLarge, Haut * 0.46f), 1.2f, FLinearColor(1.f, 0.03f, 0.01f), 380.f);
			Feux.Add(F);
		}
	}
	auto Son = [H, R, bJoueur, W](const TCHAR* Chemin) -> UAudioComponent*
	{
		USoundBase* B = LoadObject<USoundBase>(nullptr, Chemin, nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (!B) { return nullptr; }
		UAudioComponent* A = NewObject<UAudioComponent>(H, NAME_None, RF_Transient);
		A->SetupAttachment(R);
		A->bAutoActivate = false;
		A->bAutoDestroy = false;
		A->SetSound(B);
		A->bAllowSpatialization = !bJoueur;
		A->bIsUISound = false;
		if (!bJoueur)
		{
			A->bOverrideAttenuation = true;
			A->AttenuationOverrides.bAttenuate = true;
			A->AttenuationOverrides.bSpatialize = true;
			A->AttenuationOverrides.AttenuationShape = EAttenuationShape::Sphere;
			A->AttenuationOverrides.AttenuationShapeExtents = FVector(500.f);
			A->AttenuationOverrides.FalloffDistance = 4500.f;
		}
		A->RegisterComponent();
		return A;
	};
	Moteur = Son(TEXT("/Game/Sons/voiture_moteur_0"));
	Roulement = Son(TEXT("/Game/Sons/voiture_roulement_0"));
	Placer(Lieu, CapDeg);
	return true;
}

void FVCVehicule::Detruire()
{
	if (Moteur.IsValid()) { Moteur->Stop(); }
	if (Roulement.IsValid()) { Roulement->Stop(); }
	if (Acteur.IsValid()) { Acteur->Destroy(); }
	Acteur.Reset();
	Feux.Reset();
}

void FVCVehicule::Placer(const FVector& Lieu, float CapDeg)
{
	P = Lieu;
	Lacet = CapDeg;
	V = VPrec = FVector2D::ZeroVector;
	Roue = Tangage = Roulis = Gite = Plonge = Bosse = 0.f;
	if (UWorld* W = Monde.Get())
	{
		FHitResult H;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(VCCourseSol), true);
		if (Acteur.IsValid()) { Q.AddIgnoredActor(Acteur.Get()); }
		if (W->LineTraceSingleByObjectType(H, P + FVector(0, 0, 120), P - FVector(0, 0, 300), Decor, Q)) { P.Z = H.ImpactPoint.Z; }
	}
	if (Acteur.IsValid()) { Acteur->SetActorLocationAndRotation(P, FRotator(0.f, Lacet, 0.f)); }
}

TArray<float> FVCVehicule::Decalages() const
{
	const float Bout = FMath::Max(0.f, DemiLong - DemiLarge);
	return { -Bout, 0.f, Bout };
}

void FVCVehicule::Disques(TArray<FVCDisque>& Out, FVCDisque::EGenre Genre) const
{
	const FVector2D F = Dir2(Lacet);
	for (const float D : Decalages()) { Out.Add({ FVector2D(P.X, P.Y) + F * D, V, DemiLarge, Genre, Acteur }); }
}

bool FVCVehicule::Encombre(const FVector2D& Ou, float CapDeg, const FCollisionQueryParams& Ignore) const
{
	UWorld* W = Monde.Get();
	if (!W) { return false; }
	const FVector2D F = Dir2(CapDeg);
	const float R = DemiLarge - 4.f;
	for (const float D : Decalages())
	{
		const FVector2D C = Ou + F * D;
		if (W->OverlapAnyTestByObjectType(FVector(C.X, C.Y, P.Z + R + 24.f), FQuat::Identity, Decor, FCollisionShape::MakeSphere(R), Ignore)) { return true; }
	}
	return false;
}

void FVCVehicule::Conduire(float Dt, const FVCCommandes& C, const TArray<FVCDisque>& Autres, const FCollisionQueryParams& Ignore, TArray<FVCChoc>& Chocs)
{
	UWorld* W = Monde.Get();
	if (!W || !Acteur.IsValid() || Dt <= 0.f) { return; }
	const int32 Pas = FMath::Clamp(FMath::CeilToInt(Dt * 60.f), 1, 6);
	const float H = Dt / Pas;
	const TArray<float> Dec = Decalages();
	const float R = DemiLarge - 4.f, Z = P.Z + R + 24.f;               // le bas des disques passe au-dessus des bordures (16 cm)
	float ImpactDecor = 0.f;
	FVector OuDecor = P;
	bFreine = C.bFrein || (C.Gaz < -0.05f && Allure() > 40.f);
	for (int32 k = 0; k < Pas; ++k)
	{
		FVector2D F = Dir2(Lacet), D(-F.Y, F.X);
		double Long = V | F, Lat = V | D;
		// volant : le clavier est tout ou rien, les roues suivent à leur rythme et reviennent plus vite
		const float Vers = FMath::Clamp(C.Volant, -1.f, 1.f);
		Roue = FMath::FInterpConstantTo(Roue, Vers, H, FMath::Abs(Vers) < FMath::Abs(Roue) || Vers * Roue < 0.f ? 5.f : 2.8f);
		// moteur, freins, résistances
		double Acc = 0.0;
		if (C.Gaz > 0.f) { Acc = Long < -20.0 ? 1800.0 * C.Gaz : 950.0 * C.Gaz * (1.0 - FMath::Square(FMath::Max(0.0, Long) / (VMax * 1.08))); }
		else if (C.Gaz < 0.f) { Acc = (Long > 20.0 ? 1900.0 : 600.0) * C.Gaz; }
		Acc -= 0.12 * Long + (FMath::Abs(Long) > 4.0 ? 45.0 * FMath::Sign(Long) : 0.0);
		Long += Acc * H;
		if (C.bFrein) { Long -= FMath::Sign(Long) * FMath::Min(FMath::Abs(Long), 650.0 * H); }
		if (C.Gaz == 0.f && FMath::Abs(Long) < 12.0) { Long = 0.0; }
		Long = FMath::Clamp(Long, -550.0, double(VMax));
		// adhérence : la vitesse latérale s'éteint vite, sauf frein à main tiré
		Lat *= FMath::Exp(-(C.bFrein ? 1.8 : 8.0) * H);
		V = F * Long + D * Lat;
		// direction : modèle bicyclette, braquage réduit à grande vitesse, accélération latérale bornée
		const float Braquage = FMath::Lerp(34.f, 12.f, FMath::Clamp((float(FMath::Abs(Long)) - 300.f) / 1500.f, 0.f, 1.f));
		double Rot = Long / (DemiLong * 1.25) * FMath::Tan(FMath::DegreesToRadians(Braquage * Roue)) * (C.bFrein ? 1.45 : 1.0);   // rad/s
		const double Lim = (C.bFrein ? 2600.0 : 1550.0) / FMath::Max(FMath::Abs(Long), 1.0);
		Rot = FMath::Clamp(Rot, -Lim, Lim);
		const float Cap0 = Lacet;
		float Cap1 = Lacet + float(FMath::RadiansToDegrees(Rot)) * H;
		const FVector2D P0(P.X, P.Y);
		FVector2D Pn = P0 + V * H;

		// ---- disques mobiles : on ne les pénètre jamais
		for (int32 Tour = 0; Tour < 3; ++Tour)
		{
			bool bTouche = false;
			const FVector2D F1 = Dir2(Cap1);
			for (const float Off : Dec)
			{
				for (const FVCDisque& O : Autres)
				{
					const FVector2D Ecart = Pn + F1 * Off - O.P;
					const double Min = DemiLarge + O.R, D2 = Ecart.SizeSquared();
					if (D2 >= Min * Min) { continue; }
					const double Dist = FMath::Sqrt(D2);
					const FVector2D N = Dist > 1.0 ? Ecart / Dist : -F1;
					Pn += N * (Min - Dist + 0.5);
					const double Vn = (V - O.V) | N;
					if (Vn < 0.0)
					{
						V -= N * (V | N) * ((V | N) < 0.0 ? 1.1 : 0.0);
						if (-Vn > 60.0) { Chocs.Add({ O.Genre == FVCDisque::Pieton ? FVCChoc::Pieton : FVCChoc::Vehicule, float(-Vn), FVector(O.P.X, O.P.Y, P.Z + 90.f) }); }
					}
					bTouche = true;
				}
			}
			if (!bTouche) { break; }
		}

		// ---- décor : on glisse le long
		bool bDecor = false;
		for (int32 Tour = 0; Tour < 3; ++Tour)
		{
			bool bTouche = false;
			for (const float Off : Dec)
			{
				const FVector2D A = P0 + Dir2(Cap0) * Off, F1 = Dir2(Cap1);
				const FVector2D B = Pn + F1 * Off;
				FHitResult Hit;
				if (!W->SweepSingleByObjectType(Hit, FVector(A.X, A.Y, Z), FVector(B.X, B.Y, Z), FQuat::Identity, Decor, FCollisionShape::MakeSphere(R), Ignore)) { continue; }
				FVector2D N(Hit.Normal.X, Hit.Normal.Y);
				if (Hit.bStartPenetrating)
				{
					// déjà dedans au départ : on ne regarde que l'arrivée
					FHitResult Ici;
					if (!W->SweepSingleByObjectType(Ici, FVector(B.X, B.Y, Z), FVector(B.X, B.Y, Z + 0.2f), FQuat::Identity, Decor, FCollisionShape::MakeSphere(R), Ignore) || !Ici.bStartPenetrating) { continue; }
					N = FVector2D(Ici.Normal.X, Ici.Normal.Y);
					if (!N.Normalize()) { N = -F1; }
					Pn += N * FMath::Min(Ici.PenetrationDepth + 1.0, 45.0);
				}
				else
				{
					if (!N.Normalize()) { continue; }
					const FVector2D Reste = B - FVector2D(Hit.Location.X, Hit.Location.Y);
					const double Dn = Reste | N;
					if (Dn < 0.0) { Pn -= N * Dn; }
					Pn += N * 1.0;
				}
				const double Vn = V | N;
				if (Vn < 0.0)
				{
					if (-Vn > ImpactDecor) { ImpactDecor = float(-Vn); OuDecor = Hit.ImpactPoint; }
					V -= N * Vn * 1.15;
					V *= 0.995;
					// un coup au nez ou à la queue fait pivoter la caisse
					const FVector2D Bras = F1 * Off;
					Cap1 += float(FMath::Clamp((Bras.X * N.Y - Bras.Y * N.X) * -Vn * 2.0e-6, -2.5, 2.5));
				}
				bTouche = bDecor = true;
			}
			if (!bTouche) { break; }
		}
		if (bDecor && Encombre(Pn, Cap1, Ignore) && !Encombre(P0, Cap0, Ignore))
		{
			// coincé : on ne passe pas au travers, on reste où l'on était
			Pn = P0;
			Cap1 = Cap0;
			V *= -0.15;
		}
		P.X = Pn.X;
		P.Y = Pn.Y;
		Lacet = float(FRotator::NormalizeAxis(Cap1));
	}
	if (ImpactDecor > 120.f) { Chocs.Add({ FVCChoc::Decor, ImpactDecor, OuDecor }); }
}

void FVCVehicule::Imposer(float Dt, const FVector2D& Ou, float CapDeg)
{
	if (Dt > 0.f) { V = (Ou - FVector2D(P.X, P.Y)) / Dt; }
	Roue = FMath::FInterpTo(Roue, FMath::Clamp(FMath::FindDeltaAngleDegrees(Lacet, CapDeg) / FMath::Max(Dt, 0.01f) / 60.f, -1.f, 1.f), Dt, 6.f);
	P.X = Ou.X;
	P.Y = Ou.Y;
	Lacet = CapDeg;
}

void FVCVehicule::Poser(float Dt, float Gaz, const FCollisionQueryParams& Ignore)
{
	UWorld* W = Monde.Get();
	if (!W || !Acteur.IsValid()) { return; }
	const FVector2D F = Dir2(Lacet), D(-F.Y, F.X);
	const float Ax = DemiLong * 0.68f, Ay = DemiLarge * 0.85f;
	float Zr[4];
	int32 k = 0;
	for (const float Sx : { 1.f, -1.f })
	{
		for (const float Sy : { -1.f, 1.f })
		{
			const FVector2D Q = FVector2D(P.X, P.Y) + F * (Sx * Ax) + D * (Sy * Ay);
			FHitResult H;
			Zr[k++] = W->LineTraceSingleByObjectType(H, FVector(Q.X, Q.Y, P.Z + 70.f), FVector(Q.X, Q.Y, P.Z - 300.f), Decor, Ignore) ? float(H.ImpactPoint.Z) : float(P.Z);
		}
	}
	const float Zm = (Zr[0] + Zr[1] + Zr[2] + Zr[3]) * 0.25f;
	const float Saut = FMath::Abs(Zm - float(P.Z));
	if (Saut > 3.f && V.SizeSquared() > 200.0 * 200.0) { Bosse = FMath::Min(1.f, Bosse + Saut / 30.f); }
	Bosse = FMath::Max(0.f, Bosse - Dt * 2.5f);
	P.Z = FMath::FInterpTo(float(P.Z), Zm, Dt, 16.f);
	const float Tg = FMath::RadiansToDegrees(FMath::Atan2((Zr[0] + Zr[1] - Zr[2] - Zr[3]) * 0.5f, 2.f * Ax));
	const float Rl = FMath::RadiansToDegrees(FMath::Atan2((Zr[0] + Zr[2] - Zr[1] - Zr[3]) * 0.5f, 2.f * Ay));
	Tangage = FMath::FInterpTo(Tangage, Tg, Dt, 12.f);
	Roulis = FMath::FInterpTo(Roulis, Rl, Dt, 12.f);
	// la caisse penche dans les virages et plonge au freinage
	const FVector2D Acc = Dt > 0.f ? (V - VPrec) / Dt : FVector2D::ZeroVector;
	VPrec = V;
	Gite = FMath::FInterpTo(Gite, FMath::Clamp(float(Acc | D) / 400.f, -3.2f, 3.2f), Dt, 5.f);
	Plonge = FMath::FInterpTo(Plonge, FMath::Clamp(float(Acc | F) / 800.f, -2.f, 1.4f), Dt, 5.f);
	Acteur->SetActorLocationAndRotation(P, FRotator(Tangage + Plonge, Lacet, Roulis + Gite));
	const float Va = FMath::Clamp(float(V.Size()) / VMax, 0.f, 1.f);
	if (UAudioComponent* M = Moteur.Get())
	{
		// trois rapports : le régime monte puis retombe
		const float Rapport = Va < 0.33f ? Va / 0.33f : Va < 0.66f ? 0.35f + (Va - 0.33f) / 0.33f * 0.65f : 0.45f + (Va - 0.66f) / 0.34f * 0.55f;
		M->SetPitchMultiplier(0.72f + 0.75f * Rapport + 0.1f * FMath::Max(0.f, Gaz));
		M->SetVolumeMultiplier(0.42f + 0.33f * FMath::Abs(Gaz));
		if (!M->IsPlaying()) { M->Play(); }
	}
	if (UAudioComponent* Ro = Roulement.Get())
	{
		Ro->SetVolumeMultiplier(FMath::Max(0.01f, Va * 1.1f));
		Ro->SetPitchMultiplier(0.8f + 0.5f * Va);
		if (!Ro->IsPlaying()) { Ro->Play(); }
	}
	for (const TWeakObjectPtr<UPointLightComponent>& L : Feux) { if (L.IsValid()) { L->SetIntensity(bFreine ? 6.f : 1.2f); } }
}
