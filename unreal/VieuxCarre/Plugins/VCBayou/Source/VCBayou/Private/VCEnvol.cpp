// L'envol des hérons : voir VCEnvol.h et docs/BAYOU.md.
#include "VCEnvol.h"
#include "VCBayou.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCEnvol, Log, All);

static TAutoConsoleVariable<float> CVarPeur(TEXT("vc.envol.distance"), 34.f, TEXT("Distance (m) à laquelle les aigrettes de l'île s'envolent, à pied ou en barque lente."));
static FAutoConsoleCommandWithWorldAndArgs CmdEnvol(TEXT("vc.envol"), TEXT("Fait partir les aigrettes de l'île."), FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>&, UWorld* W)
{
	if (UVCEnvolSousSysteme* S = W ? W->GetSubsystem<UVCEnvolSousSysteme>() : nullptr) S->Effrayer(FVector(740, 600, 1));
}));

namespace
{
	float TireE(uint32 G) { G = (G ^ 61u) ^ (G >> 16); G *= 9u; G ^= G >> 4; G *= 0x27d4eb2du; G ^= G >> 15; return float(G & 0xffffffu) / 16777216.f; }
	/** Part de la colonie présente selon l'heure : toutes la nuit, peu le jour. */
	float Presence(float H)
	{
		if (H < 6.9f || H > 18.6f) return 1.f;
		if (H < 8.2f) return FMath::Lerp(1.f, 0.3f, (H - 6.9f) / 1.3f);
		if (H < 16.8f) return 0.3f;
		return FMath::Lerp(0.3f, 1.f, (H - 16.8f) / 1.8f);
	}
	const FTransform RIEN(FQuat::Identity, FVector(0, 0, -50000), FVector(0.001));
}

bool UVCEnvolSousSysteme::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* W = Cast<UWorld>(Outer);
	return VCBayouRepere::Ici(W);
}

TStatId UVCEnvolSousSysteme::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UVCEnvolSousSysteme, STATGROUP_Tickables); }

UInstancedStaticMeshComponent* UVCEnvolSousSysteme::Copies(const TCHAR* Nom, int32 N, int32 Donnees)
{
	UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Bayou/Maillages/SM_%s.SM_%s"), Nom, Nom), nullptr, LOAD_NoWarn);
	if (!M) { UE_LOG(LogVCEnvol, Warning, TEXT("maillage absent : %s"), Nom); return nullptr; }
	UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(Porteur, NAME_None, RF_Transient);
	C->SetMobility(EComponentMobility::Movable);
	C->SetStaticMesh(M);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetGenerateOverlapEvents(false);
	C->SetCanEverAffectNavigation(false);
	C->NumCustomDataFloats = Donnees;
	C->WorldPositionOffsetDisableDistance = 0;
	C->SetupAttachment(Porteur->GetRootComponent());
	C->RegisterComponent();
	TArray<FTransform> T; T.Init(RIEN, N);
	C->AddInstances(T, false, true);
	return C;
}

void UVCEnvolSousSysteme::OnWorldBeginPlay(UWorld& W)
{
	Super::OnWorldBeginPlay(W);
	if (!VCBayouRepere::Zone.bMonde) Installer(W);          // ailleurs : au Tick
}

void UVCEnvolSousSysteme::Installer(UWorld& W)
{
	bInstalle = true;
	FString S; TSharedPtr<FJsonObject> J;
	if (!FFileHelper::LoadFileToString(S, *(FPaths::ProjectDir() / TEXT("Data/bayou/envol.json"))) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(S), J) || !J.IsValid())
	{
		UE_LOG(LogVCEnvol, Warning, TEXT("Data/bayou/envol.json illisible : pas de dortoir")); return;
	}
	FActorSpawnParameters SP; SP.ObjectFlags |= RF_Transient;
	Porteur = W.SpawnActor<AVCBayouPorteur>(SP);
	const TArray<TSharedPtr<FJsonValue>>& L = J->GetArrayField(TEXT("perchoirs"));
	for (int32 i = 0; i < L.Num(); ++i)
	{
		const auto& Q = L[i]->AsArray();
		FOiseau O;
		O.Perchoir = O.P = FVector(Q[0]->AsNumber(), Q[1]->AsNumber(), Q[2]->AsNumber());
		O.Bande = int32(Q[3]->AsNumber());
		O.Alea = TireE(i * 7919 + 11);
		O.Cap0 = O.Cap = (TireE(O.Bande * 31 + 5) + 0.25f * (TireE(i * 13) - 0.5f)) * TWO_PI;          // face au même vent
		O.Taille = 0.84f + 0.2f * TireE(i * 101);
		O.Ecart = FVector(TireE(i * 3 + 1) - 0.5f, TireE(i * 5 + 2) - 0.5f, 0.6f * (TireE(i * 7 + 3) - 0.5f)) * 11.0;
		Oiseaux.Add(O);
	}
	IDort = Copies(TEXT("aigrette_dort"), L.Num(), 0);
	IGuet = Copies(TEXT("aigrette_guet"), L.Num(), 0);
	IVol = Copies(TEXT("aigrette_envol"), L.Num(), 1);
	Plumes.SetNum(60);
	IPlumes = Copies(TEXT("plume"), Plumes.Num(), 0);
	if (IVol) IVol->SetHasPerInstancePrevTransforms(true);
	if (IPlumes) { IPlumes->SetCastShadow(false); IPlumes->bVisibleInRayTracing = false; }
	Portee = NewObject<USoundAttenuation>(Porteur);
	FSoundAttenuationSettings& R = Portee->Attenuation;
	R.bAttenuate = R.bSpatialize = true; R.AttenuationShapeExtents = FVector(1800.f, 0, 0); R.FalloffDistance = 16000.f; R.bAttenuateWithLPF = true; R.LPFRadiusMin = 4000.f; R.LPFRadiusMax = 16000.f;
	UE_LOG(LogVCEnvol, Display, TEXT("%d aigrettes au dortoir"), Oiseaux.Num());
}

void UVCEnvolSousSysteme::Son(const TCHAR* Nom, const FVector& Ou, float Vol, float Ton)
{
	if (USoundBase* S = LoadObject<USoundBase>(nullptr, *FString::Printf(TEXT("/Game/Sons/%s.%s"), Nom, Nom), nullptr, LOAD_NoWarn))
		UGameplayStatics::PlaySoundAtLocation(this, S, Ue(Ou), Vol, Ton, 0.f, Portee);
}

void UVCEnvolSousSysteme::Effrayer(const FVector& De)
{
	if (Horloge - TPeur < 12.f) return;
	TPeur = Horloge; Peur = De; Calme = 0.f;
	int32 Premier = INDEX_NONE; double Pres = 1e12;
	for (int32 i = 0; i < Oiseaux.Num(); ++i)
		if (Oiseaux[i].Etat <= Guette) if (const double D = FVector::DistSquared(Oiseaux[i].P, De); D < Pres) { Pres = D; Premier = i; }
	if (Premier == INDEX_NONE) return;
	const FVector P0 = Oiseaux[Premier].P;
	// une sentinelle part seule ; deux secondes plus tard l'alarme se propage d'arbre en arbre
	for (int32 i = 0; i < Oiseaux.Num(); ++i)
	{
		FOiseau& O = Oiseaux[i];
		if (O.Etat > Guette) continue;
		O.Depart = Horloge + (i == Premier ? 0.f : 1.9f + float(FVector::Dist(O.P, P0)) / 9.f + 1.5f * O.Alea * O.Alea);
	}
	Son(TEXT("bayou_heron_0"), P0, 1.f, 1.12f);
	Son(TEXT("bayou_envol_0"), Ile + FVector(0, 0, 8), 1.f, 1.f);
}

void UVCEnvolSousSysteme::Reposer()
{
	for (FOiseau& O : Oiseaux) { O.Etat = Dort; O.P = O.Perchoir; O.V = FVector::ZeroVector; O.Depart = -1.f; O.T = 0.f; O.bSale = true; }
	for (FPlume& Q : Plumes) Q.Age = -1.f;
	TPeur = -1e3f; Calme = 0.f;
}

FVector UVCEnvolSousSysteme::Meneur(int32 B) const
{
	// tour du lac, chaque bande sur son orbite, un peu en avance ou en retard ; toutes dans le même sens
	const float A = TireE(B * 17 + 1), C = TireE(B * 29 + 2), T = Horloge - TPeur;
	const float R = 33.f + 22.f * A, W = 8.2f / R;
	const float An = 2.4f + T * W + 1.3f * C;
	return Ile + FVector(R * 1.12f * FMath::Cos(An), R * 0.86f * FMath::Sin(An), 13.f + 12.f * C + 3.5f * FMath::Sin(T * 0.23f + 6.f * A));
}

void UVCEnvolSousSysteme::Decoller(FOiseau& O, const FVector& Fuite, bool bPanique)
{
	const float L = (O.Alea - 0.5f) * 1.5f;
	const FVector D = FVector(Fuite.X * FMath::Cos(L) - Fuite.Y * FMath::Sin(L), Fuite.X * FMath::Sin(L) + Fuite.Y * FMath::Cos(L), 0);
	O.V = D * 2.2 + FVector(0, 0, bPanique ? 2.6 : 1.7);
	O.Cap = FMath::Atan2(D.Y, D.X);
	O.Etat = Vole; O.T = 0.f; O.Depart = -1.f; O.Ampli = 1.f; O.Tangage = 45.f; O.Roulis = 0.f;
	if (bPanique && O.Alea > 0.8f)
		for (FPlume& Q : Plumes) if (Q.Age < 0.f) { Q.P = O.P + FVector(0, 0, 0.5); Q.Age = 0.f; Q.Phase = O.Alea * 50.f; break; }
}

void UVCEnvolSousSysteme::Voler(FOiseau& O, float Dt)
{
	O.T += Dt;
	FVector Vise; float Vit = 8.f + 1.6f * O.Alea, Acc = 6.5f;
	bool bFreine = false;
	const float H = GetWorld()->GetSubsystem<UVCBayouSousSysteme>()->LireHeure();
	if (O.Etat == Rentre)
	{
		// passe derrière la branche, puis se laisse tomber dessus face au vent
		const FVector Vent(FMath::Cos(O.Cap0), FMath::Sin(O.Cap0), 0);
		const double D = FVector::Dist(O.P, O.Perchoir);
		const FVector Porte = O.Perchoir - Vent * 9.0 + FVector(0, 0, 2.6);
		if (O.Depart < -1.5f && FVector::DistSquared(O.P, Porte) < 16.0) O.Depart = -1.f;          // la porte est passée
		const bool bFinale = O.Depart > -1.5f;
		Vise = bFinale ? O.Perchoir + FVector(0, 0, FMath::Min(0.5, D * 0.12)) : Porte;
		if (bFinale) { Vit = FMath::Clamp(FMath::Sqrt(4.2f * float(D)), 0.9f, 7.f); Acc = 12.f; bFreine = D < 5.0; }
		if (bFinale && (D < 0.30 || O.T > 60.f))
		{
			O.Etat = Guette; O.P = O.Perchoir; O.V = FVector::ZeroVector; O.T = 0.f; O.Depart = -1.f; O.Cap0 = O.Cap; O.bSale = true;
			return;
		}
	}
	else if (O.T < 2.6f) { Vise = O.P + FVector(FMath::Cos(O.Cap), FMath::Sin(O.Cap), 0) * 10.0 + FVector(0, 0, 6.0); Vit = 4.f + 1.8f * O.T; Acc = 5.5f; }          // arrachement
	else if (TireE(O.Bande * 53 + 7) > Presence(H) && Horloge - TPeur > 26.f)          // la bande quitte le lac pour la journée
	{
		const float A = 2.2f + 1.2f * TireE(O.Bande * 41);
		Vise = Ile + FVector(FMath::Cos(A) * 600, FMath::Sin(A) * 600, 46) + O.Ecart;
		if (FVector::DistSquared2D(O.P, Ile) > 330.0 * 330.0) { O.Etat = Absent; O.bSale = true; return; }
	}
	else
	{
		Vise = Meneur(O.Bande) + O.Ecart;
		Vit *= FMath::Clamp(0.75f + 0.03f * float(FVector::Dist(O.P, Vise)), 0.8f, 1.35f);
	}
	const FVector Va = O.V;
	const FVector Veut = (Vise - O.P).GetSafeNormal() * Vit;
	O.V += (Veut - O.V).GetClampedToMaxSize(Acc * Dt);
	if (O.Etat != Rentre && O.P.Z < 2.5 && O.V.Z < 0) O.V.Z = 0;
	O.P += O.V * Dt;
	const double Plat = O.V.Size2D();
	const float CapV = Plat > 0.4 ? FMath::Atan2(O.V.Y, O.V.X) : O.Cap;
	const float dC = FMath::FindDeltaAngleRadians(O.Cap, CapV) * FMath::Min(1.f, 5.f * Dt);
	O.Cap += dC;
	const float Virage = dC / FMath::Max(Dt, 1e-3f);
	O.Roulis = FMath::FInterpTo(O.Roulis, FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan(float(Plat) * Virage / 9.8f)), -42.f, 42.f), Dt, 4.f);
	const float Monte = float(O.V.Z);
	const float TaV = O.Etat == Vole && O.T < 2.6f ? FMath::Lerp(42.f, 12.f, O.T / 2.6f) : bFreine ? 34.f : FMath::Clamp(Monte * 5.f, -16.f, 16.f);
	O.Tangage = FMath::FInterpTo(O.Tangage, TaV, Dt, 5.f);
	// amplitude : pleine à l'arrachement et au freinage, moyenne en croisière, planés de temps en temps et en descente
	const float Plane = FMath::SmoothStep(0.55f, 0.8f, FMath::Sin(Horloge * 0.55f + O.Alea * 40.f + O.Bande));
	float A = O.T < 2.6f && O.Etat == Vole ? 1.f : bFreine ? 0.95f : FMath::Clamp(0.55f + 0.16f * Monte, 0.10f, 0.9f) * (1.f - 0.85f * Plane);
	O.Ampli = FMath::FInterpTo(O.Ampli, A, Dt, 2.5f);
}

void UVCEnvolSousSysteme::Montrer(int32 i)
{
	FOiseau& O = Oiseaux[i];
	const bool bVol = O.Etat == Vole || O.Etat == Rentre;
	if (bVol)
	{
		const FRotator R(O.Tangage, -FMath::RadiansToDegrees(O.Cap), O.Roulis);
		// le corps monte un peu à chaque abattée : même horloge que les ailes, dans le matériau
		const FTransform Ici(R, Ue(O.P + FVector(0, 0, 0.55)), FVector(O.Taille));
		FTransform Avant;
		IVol->GetInstanceTransform(i, Avant, true);
		if (FVector::DistSquared(Avant.GetLocation(), Ici.GetLocation()) > 90000.0) Avant = Ici;          // apparition : pas de traînée
		IVol->BatchUpdateInstancesTransforms(i, TArray<FTransform>{ Ici }, TArray<FTransform>{ Avant }, true, false, false);
		IVol->SetCustomDataValue(i, 0, O.Ampli, false);
	}
	if (!O.bSale) return;
	O.bSale = false;
	const FTransform T(FQuat(FVector::UpVector, -O.Cap), Ue(O.P - FVector(0, 0, 0.012)), FVector(O.Taille));
	IDort->UpdateInstanceTransform(i, O.Etat == Dort ? T : RIEN, true, false, true);
	IGuet->UpdateInstanceTransform(i, O.Etat == Guette ? T : RIEN, true, false, true);
	if (!bVol) IVol->UpdateInstanceTransform(i, RIEN, true, false, true);
}

void UVCEnvolSousSysteme::Tick(float DtR)
{
	Super::Tick(DtR);
	if (!bInstalle)
	{
		const UVCBayouSousSysteme* Lui = GetWorld()->GetSubsystem<UVCBayouSousSysteme>();
		if (!Lui || !Lui->Pret() || !GetWorld()->HasBegunPlay()) return;
		Installer(*GetWorld());
	}
	if (!IDort || !IGuet || !IVol) return;
	const float Dt = FMath::Min(DtR, 0.05f);
	Horloge += Dt;
	const APlayerController* PC = GetWorld()->GetFirstPlayerController();
	const APawn* Moi = PC ? PC->GetPawn() : nullptr;
	UVCBayouSousSysteme* B = GetWorld()->GetSubsystem<UVCBayouSousSysteme>();
	if (!Moi || !B) return;
	const FVector J = Plan(Moi->GetActorLocation());
	const float Vit = Dernier.IsZero() ? 0.f : float(FVector::Dist2D(J, Dernier)) / FMath::Max(DtR, 1e-3f);
	Dernier = J;
	const float D = float(FVector::Dist2D(J, Ile)), H = B->LireHeure();
	if (D < CVarPeur.GetValueOnGameThread() * FMath::GetMappedRangeValueClamped(FVector2f(1.2f, 4.5f), FVector2f(0.8f, 1.3f), Vit) && Vit < 30.f) Effrayer(J);
	Calme = D > 40.f || Vit < 0.6f ? Calme + Dt : 0.f;

	NbVol = 0;
	bool bVole = false, bPose = false;
	const float Reveil = H > 6.3f && H < 18.9f ? 0.45f : 0.04f;          // part des oiseaux réveillés
	for (int32 i = 0; i < Oiseaux.Num(); ++i)
	{
		FOiseau& O = Oiseaux[i];
		const float Seuil = TireE(O.Bande * 53 + 7);
		const bool bLa = Seuil <= Presence(H);
		switch (O.Etat)
		{
		case Dort: case Guette:
		{
			O.T += Dt;
			if (O.Depart > 0.f && Horloge >= O.Depart)
			{
				Decoller(O, ((O.P - Peur) * FVector(1, 1, 0)).GetSafeNormal(), true);
				O.bSale = true;
			}
			else if (O.Depart < 0.f && !bLa)          // départ tranquille du matin, bande par bande
				O.Depart = 0.f, O.T = 0.f;
			else if (O.Depart == 0.f && O.T > 5.f * O.Alea)
			{
				if (Horloge - TPeur > 90.f) TPeur = Horloge - 40.f;
				Decoller(O, FVector(FMath::Cos(O.Cap0), FMath::Sin(O.Cap0), 0), false);
				O.bSale = true;
			}
			else
			{
				const bool bAlarme = O.Depart > 0.f || D < 62.f;
				const uint8 E = bAlarme ? (O.Alea < 0.85f ? Guette : Dort) : (FMath::Frac(O.Alea * 7.f + FMath::FloorToFloat(Horloge / 23.f + O.Alea * 3.f) * 0.37f) < Reveil ? Guette : Dort);
				if (E != O.Etat && O.T > 1.5f * O.Alea) { O.Etat = E; O.T = 0.f; O.bSale = true; }
				if (O.Etat == Guette && FMath::Frac(Horloge * 0.13f + O.Alea * 9.f) < Dt * 0.13f) { O.Cap = O.Cap0 + 1.2f * (FMath::FRand() - 0.5f); O.bSale = true; }
			}
			break;
		}
		case Vole:
			// quand tout est calme, les bandes rentrent l'une après l'autre
			if (bLa && Calme > 8.f && Horloge - TPeur > 42.f + 26.f * TireE(O.Bande * 71) + 5.f * O.Alea) { O.Etat = Rentre; O.T = 0.f; O.Depart = -2.f; }
			break;
		case Absent:
			if (bLa && FMath::FRand() < Dt * 0.25f)
			{
				const float A = 2.2f + 1.2f * TireE(O.Bande * 41);
				O.P = Ile + FVector(FMath::Cos(A) * 300, FMath::Sin(A) * 300, 38) + O.Ecart; O.V = (Ile - O.P).GetSafeNormal() * 8.0; O.Cap = FMath::Atan2(O.V.Y, O.V.X);
				O.Etat = Rentre; O.T = -50.f; O.Depart = -2.f;
			}
			break;
		default: break;
		}
		if (O.Etat == Vole || O.Etat == Rentre) { Voler(O, Dt); ++NbVol; bVole = true; }
		bPose |= O.bSale;
		Montrer(i);
	}
	if (bVole || bPose) IVol->MarkRenderInstancesDirty();
	if (bPose) { IDort->MarkRenderInstancesDirty(); IGuet->MarkRenderInstancesDirty(); }

	bool bPlume = false;
	for (int32 k = 0; k < Plumes.Num() && IPlumes; ++k)
	{
		FPlume& Q = Plumes[k];
		if (Q.Age < 0.f) continue;
		bPlume = true;
		Q.Age += Dt;
		const float S = Q.Phase + Q.Age * 2.1f;
		if (Q.P.Z > 0.015) Q.P += FVector(0.55 * FMath::Sin(S) + 0.12, 0.4 * FMath::Cos(S * 0.8f), -0.42 - 0.25 * FMath::Cos(2 * S)) * Dt;          // elle se balance en tombant, puis flotte
		if (Q.Age > 70.f) Q.Age = -1.f;
		const bool bEau = Q.P.Z <= 0.015;
		IPlumes->UpdateInstanceTransform(k, Q.Age < 0.f ? RIEN : FTransform(FRotator(bEau ? 0.f : 28.f * FMath::Cos(S), S * (bEau ? 2.f : 25.f), bEau ? 0.f : 35.f * FMath::Sin(S)), Ue(Q.P), FVector(1.1)), true, false, true);
	}
	if (bPlume) IPlumes->MarkRenderInstancesDirty();

	if (Horloge > ProchainCri)
	{
		ProchainCri = Horloge + (NbVol > 40 ? FMath::FRandRange(0.5f, 1.8f) : FMath::FRandRange(6.f, 18.f));
		if (D < 170.f && Oiseaux.Num()) if (const FOiseau& O = Oiseaux[FMath::RandRange(0, Oiseaux.Num() - 1)]; O.Etat != Absent) Son(TEXT("bayou_heron_0"), O.P, NbVol > 40 ? 0.55f : 0.35f, FMath::FRandRange(0.85f, 1.3f));
	}
}
