// Vie du niveau L_Bayou : voir VCBayou.h et docs/BAYOU.md.
#include "VCBayou.h"
#include "VCObjets.h"
#include "VCRituel.h"
#include "VCEnvol.h"
#include "VCFunerailles.h"

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/LocalFogVolumeComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "InputCoreTypes.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "VCInteractionSousSysteme.h"
#include "VCMeteo.h"

IMPLEMENT_MODULE(FDefaultModuleImpl, VCBayou)
DEFINE_LOG_CATEGORY_STATIC(LogVCBayou, Log, All);

using namespace VCOutils;

static TAutoConsoleVariable<float> CVarVitesse(TEXT("vc.bayou.heure.vitesse"), 90.f, TEXT("Bayou : secondes réelles pour une heure (0 : l'heure est arrêtée)."));
static TAutoConsoleVariable<float> CVarExpo(TEXT("vc.bayou.expo"), 0.f, TEXT("Bayou : décalage d'exposition (IL)."));
static FAutoConsoleCommandWithWorldAndArgs CmdHeure(TEXT("vc.bayou.heure"), TEXT("Bayou : règle l'heure (0 à 24)."), FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& A, UWorld* W)
{
	if (UVCBayouSousSysteme* S = W ? W->GetSubsystem<UVCBayouSousSysteme>() : nullptr; S && A.Num()) S->ReglerHeure(FCString::Atof(*A[0]));
}));

namespace
{
	enum : uint8 { Guet, Nage, Flotte, Saute, Vol, Broute, Repos, Plane };
	const TMap<FString, uint8> CONDUITES = { { TEXT("guet"), Guet }, { TEXT("nage"), Nage }, { TEXT("flotte"), Flotte }, { TEXT("saute"), Saute }, { TEXT("vol"), Vol }, { TEXT("broute"), Broute }, { TEXT("repos"), Repos }, { TEXT("plane"), Plane } };
	float Lisse(float A, float B, float X) { return FMath::SmoothStep(A, B, X); }
	float Tire(uint32 G) { G = (G ^ 61u) ^ (G >> 16); G *= 9u; G ^= G >> 4; G *= 0x27d4eb2du; G ^= G >> 15; return float(G & 0xffffffu) / 16777216.f; }
}

UVCBayouSousSysteme::UVCBayouSousSysteme()
{
	Heure = 7.4f;
	ProchainCri = 4.f;
	RayonLieux = 32.f;
	AttenteEssai = 12.f;
	VueType.Heure = 9.f; VueType.Champ = 80.f; VueType.Duree = 3.f; VueType.Pas = 0.2f;
}

bool UVCBayouSousSysteme::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* W = Cast<UWorld>(Outer);
	return VCBayouRepere::Ici(W);
}

TStatId UVCBayouSousSysteme::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UVCBayouSousSysteme, STATGROUP_Tickables); }

// ------------------------------------------------------------------ données
bool UVCBayouSousSysteme::LireGrille()
{
	TArray<uint8> B;
	if (!FFileHelper::LoadFileToArray(B, *(FPaths::ProjectDir() / TEXT("Data/bayou/grille.bin"))) || B.Num() < 12) return false;
	const int32* E = reinterpret_cast<const int32*>(B.GetData());
	NX = E[0]; NY = E[1]; Pas = E[2] / 100.f;
	const int64 N = int64(NX) * NY;
	if (B.Num() < 12 + N * 3) return false;
	Haut.SetNumUninitialized(N); FMemory::Memcpy(Haut.GetData(), B.GetData() + 12, N * 2);
	Obst.SetNumUninitialized(N); FMemory::Memcpy(Obst.GetData(), B.GetData() + 12 + N * 2, N);
	return true;
}

float UVCBayouSousSysteme::Sol(double X, double Y) const
{
	if (!NX) return 0.f;
	const double U = FMath::Clamp(X / Pas, 0.0, NX - 1.001), V = FMath::Clamp(Y / Pas, 0.0, NY - 1.001);
	const int32 I = int32(U), J = int32(V);
	const float A = U - I, B = V - J;
	const int16* L = Haut.GetData() + int64(J) * NX + I;
	return 0.01f * FMath::Lerp(FMath::Lerp(float(L[0]), float(L[1]), A), FMath::Lerp(float(L[NX]), float(L[NX + 1]), A), B);
}

bool UVCBayouSousSysteme::Tronc(double X, double Y) const
{
	const int32 I = FMath::RoundToInt(X / Pas), J = FMath::RoundToInt(Y / Pas);
	return I < 0 || J < 0 || I >= NX || J >= NY || Obst[int64(J) * NX + I] != 0;
}

/** La grille du sol, puis ce qui arrête le marcheur ou la barque : prêts avant toute pose. */
void UVCBayouSousSysteme::Preparer(const FJsonObject& O)
{
	if (!LireGrille()) UE_LOG(LogVCBayou, Error, TEXT("Data/bayou/grille.bin illisible"));
	LireObstacles(O);
	MpcBayou = Actif<UMaterialParameterCollection>(TEXT("/Game/Bayou/Materiaux/MPC_Bayou.MPC_Bayou"));
	// l'eau lit sa carte des fonds dans le repère du bayou
	const FVector Or = Zone.T.GetLocation();
	if (UMaterialParameterCollectionInstance* I = MpcBayou ? GetWorld()->GetParameterCollectionInstance(MpcBayou) : nullptr) I->SetVectorParameterValue(TEXT("Origine"), FLinearColor(Or.X, Or.Y, 0, 0));
}

/** obstacles.bin (tools/bayou_secteur.py) : x, y, rayon, genre. */
void UVCBayouSousSysteme::LireObstacles(const FJsonObject& O)
{
	enum { Marcheur, Buste, Couvre, Coque };
	const auto Lire = [this](const TCHAR* Fichier)
	{
		TArray<uint8> B;
		if (!FFileHelper::LoadFileToArray(B, *(FPaths::ProjectDir() / TEXT("Data/secteurs/bayou") / Fichier))) { UE_LOG(LogVCBayou, Warning, TEXT("obstacles illisibles : %s"), Fichier); return; }
		const float* L = reinterpret_cast<const float*>(B.GetData());
		for (int32 i = 0; i < B.Num() / 16; ++i, L += 4)
		{
			const FPied P{ FVector2f(L[0], L[1]), L[2] };
			const int32 Genre = int32(L[3]);
			if (Genre == Marcheur) Pieds.Add(int32(L[1] / 10.f) * 1000 + int32(L[0] / 10.f), P);
			else if (Genre == Buste) Touffes.FindOrAdd(int32(L[1] * 0.5f) * 1000 + int32(L[0] * 0.5f)).Add(P);
			else if (Genre == Couvre) Cimes.Add(FVector3f(L[0], L[1], L[2]));
			else          // arbre absent de la grille : la barque le contourne
			{
				const int32 I0 = FMath::RoundToInt(L[0] / Pas), J0 = FMath::RoundToInt(L[1] / Pas), R = FMath::CeilToInt(L[2] / Pas);
				for (int32 a = -R; a <= R; ++a) for (int32 b = -R; b <= R; ++b)
					if (const int64 Ob = int64(J0 + a) * NX + I0 + b; float(a * a + b * b) * Pas * Pas <= L[2] * L[2] && Obst.IsValidIndex(Ob)) Obst[Ob] = 1;
			}
		}
	};
	Pieds.Empty(); Touffes.Empty(); Cimes.Empty();
	Lire(TEXT("obstacles.bin"));
	if (!Zone.bMonde) Lire(TEXT("hors_carte/obstacles.bin"));
	UE_LOG(LogVCBayou, Display, TEXT("%d troncs et branches, %d cimes"), Pieds.Num(), Cimes.Num());
}

UInstancedStaticMeshComponent* UVCBayouSousSysteme::Lot(const FString& Nom, float Loin, float Vent, bool bOmbre, const TCHAR* Cache)
{
	if (const TObjectPtr<UInstancedStaticMeshComponent>* D = Ism.Find(Nom)) return D->Get();
	UInstancedStaticMeshComponent* C = Copies(Chemin(Nom));
	Ism.Add(Nom, C);
	if (!C) return nullptr;
	FVCRegles R;
	R.CullDebut = Loin * 0.8; R.CullFin = Loin; R.Vent = Vent; R.bOmbre = bOmbre; R.bRayons = R.bChamp = false; R.Cache = Cache;
	R.Appliquer(*C);
	C->MarkRenderStateDirty();
	return C;
}

void UVCBayouSousSysteme::PoserBetes(const FJsonObject& O)
{
	for (const auto& V : Liste(Section(O, TEXT("vie")), TEXT("betes")))
	{
		const FJsonObject& Q = *V->AsObject();
		FVCBete B;
		B.Esp = Especes.AddUnique(Texte(Q, TEXT("e")));
		B.Conduite = CONDUITES.FindRef(Texte(Q, TEXT("c")));
		B.P0 = B.P = V3(Liste(Q, TEXT("p")));
		B.Cap0 = B.Cap = Nombre(Q, TEXT("a"));
		B.Taille = Nombre(Q, TEXT("t"));
		B.Groupe = int32(Nombre(Q, TEXT("g")));
		B.Phase = Tire(Betes.Num() * 7919 + 3) * 100.f;
		Betes.Add(B);
	}
	for (FVCBete& B : Betes)
	{
		UInstancedStaticMeshComponent* C = Lot(Especes[B.Esp], B.Conduite == Plane ? 0.f : 340.f, 0.f, true, TEXT(""));
		if (!C) { B.Ind = -1; continue; }
		B.Ind = C->AddInstance(FTransform(FQuat(FVector::UpVector, -B.Cap), Monde(B.P), FVector(B.Taille)), true);
		if (B.Conduite == Vol || B.Conduite == Plane) C->SetHasPerInstancePrevTransforms(true);          // elles volent : vecteurs de vitesse justes
	}
}

void UVCBayouSousSysteme::PoserFumees(const FJsonObject& O)
{
	for (const auto& V : Liste(Section(O, TEXT("effets")), TEXT("fumees"))) Cheminees.Add(V3(V->AsArray()));
	UStaticMesh* Boule = Actif<UStaticMesh>(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	UMaterialInterface* MF = Actif<UMaterialInterface>(TEXT("/Game/Bayou/Materiaux/M_BFumee.M_BFumee"));
	if (!Boule || !MF || !Cheminees.Num()) return;
	Fumee = NewObject<UInstancedStaticMeshComponent>(Porteur, NAME_None, RF_Transient);
	Fumee->SetMobility(EComponentMobility::Movable);
	Fumee->SetStaticMesh(Boule);
	Fumee->SetMaterial(0, MF);
	Fumee->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Fumee->SetCastShadow(false);
	Fumee->bVisibleInRayTracing = false;
	Fumee->NumCustomDataFloats = 1;
	Fumee->SetupAttachment(Porteur->GetRootComponent());
	Fumee->RegisterComponent();
	TArray<FTransform> T; T.Init(FTransform(FQuat::Identity, FVector(0, 0, -50000), FVector(0.001)), Cheminees.Num() * 22);
	Fumee->AddInstances(T, false, true);
}

/** Nappes de brume (volumes de brouillard locaux) couchées sur les chenaux. */
void UVCBayouSousSysteme::PoserNappes(const FJsonObject& O)
{
	int32 K = 0;
	for (const auto& V : Liste(Section(O, TEXT("traces")), TEXT("chenaux")))
	{
		const FVals& L = Liste(*V->AsObject(), TEXT("p"));
		for (int32 i = 4; i < L.Num(); i += 11, ++K)
		{
			ULocalFogVolumeComponent* C = NewObject<ULocalFogVolumeComponent>(Porteur, NAME_None, RF_Transient);
			C->SetMobility(EComponentMobility::Movable);
			C->SetupAttachment(Porteur->GetRootComponent());
			C->SetRelativeLocation(Ici(V3(L[i]->AsArray()) + FVector(Tire(K * 13) * 8 - 4, Tire(K * 17) * 8 - 4, 0.2)));
			C->SetRelativeScale3D(FVector(3.2 + 2.0 * Tire(K * 19), 3.2 + 2.0 * Tire(K * 23), 0.45 + 0.35 * Tire(K * 29)));
			C->RadialFogExtinction = 0.f; C->HeightFogExtinction = 0.f; C->HeightFogFalloff = 900.f; C->HeightFogOffset = -0.35f; C->FogPhaseG = 0.45f;
			C->FogAlbedo = FLinearColor(0.93f, 0.95f, 1.f);
			C->RegisterComponent();
			Nappes.Add(C);
		}
	}
}

/** Insectes et chauves-souris autour de la caméra ; genre 0 jour sur l'eau, 1 jour sur terre, 2 luciole, 3 crépuscule, 4 hirondelle. */
void UVCBayouSousSysteme::PoserInsectes()
{
	struct { const TCHAR* M; int32 N, G; } INS[] = { { TEXT("libellule"), 16, 0 }, { TEXT("demoiselle"), 8, 0 }, { TEXT("monarque"), 7, 1 }, { TEXT("papillon_tigre"), 6, 1 }, { TEXT("luciole"), 520, 2 }, { TEXT("chauve_souris"), 9, 3 }, { TEXT("hirondelle"), 8, 4 }, { TEXT("lune"), 3, 2 } };
	for (int32 k = 0; k < UE_ARRAY_COUNT(INS); ++k)
	{
		UInstancedStaticMeshComponent* C = Lot(INS[k].M, 0.f, 0.f, INS[k].G != 2, TEXT("statique"));
		if (!C) continue;
		for (int32 i = 0; i < INS[k].N; ++i)
		{
			FInsecte& I = Insectes.AddDefaulted_GetRef();
			I.Genre = k * 10 + INS[k].G; I.Phase = Tire(k * 1000 + i) * 60.f; I.T = 0.f; I.P = I.Cible = FVector(0, 0, -80); I.V = FVector::ZeroVector;
			I.Ind = C->AddInstance(FTransform(FQuat::Identity, FVector(0, 0, -8000), FVector(0.001)), true);
		}
	}
	for (int32 k = 0; k < 3; ++k) Lot(FString::Printf(TEXT("gazon%d"), k), 38.f, 45.f, false, TEXT("statique"));
	for (int32 k = 0; k < 3; ++k) Lot(FString::Printf(TEXT("litiere%d"), k), 30.f, 45.f, false, TEXT("statique"));
}

/** La barque, au plus près du ponton du village où l'eau est assez profonde, et les capsules qui rendent les troncs solides. */
void UVCBayouSousSysteme::PoserBarque()
{
	FVector2D C0(456, 150); double Mieux = 1e9;
	for (double X = 430; X < 480; X += 0.5) for (double Y = 146; Y < 166; Y += 0.5)
	{
		const double Q = FVector2D::Distance(FVector2D(X, Y), C0);
		if (Q < Mieux && Libre(X, Y, 0.f)) { Mieux = Q; BP = FVector2D(X, Y); }
	}
	FActorSpawnParameters SP; SP.ObjectFlags |= RF_Transient;
	Barque = GetWorld()->SpawnActor<AVCBayouPorteur>(SP);
	Piece(Chemin(TEXT("barque")), Barque->GetRootComponent());
	Fanal = NewObject<UPointLightComponent>(Barque, NAME_None, RF_Transient);
	Fanal->SetMobility(EComponentMobility::Movable);
	Fanal->SetupAttachment(Barque->GetRootComponent());
	Fanal->SetRelativeLocation(FVector(196, 0, 92));
	Fanal->IntensityUnits = ELightUnits::Candelas; Fanal->Intensity = 0.f; Fanal->bUseTemperature = true; Fanal->Temperature = 2300.f; Fanal->AttenuationRadius = 2200.f; Fanal->SourceRadius = 4.f; Fanal->VolumetricScatteringIntensity = 1.8f;
	Fanal->bAllowMegaLights = true;
	Fanal->RegisterComponent();
	for (int32 i = 0; i < 64; ++i)
	{
		UCapsuleComponent* C = NewObject<UCapsuleComponent>(Porteur, NAME_None, RF_Transient);
		C->SetMobility(EComponentMobility::Movable);
		C->InitCapsuleSize(60.f, 260.f);
		C->SetCollisionProfileName(TEXT("BlockAll"));
		C->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
		C->SetCanEverAffectNavigation(false);
		C->SetupAttachment(Porteur->GetRootComponent());
		C->SetRelativeLocation(FVector(0, 0, -5000));
		C->RegisterComponent();
		Troncs.Add(C);
	}
}

void UVCBayouSousSysteme::PoserPropre(const FJsonObject& O)
{
	const FJsonObject* Tout = &O;          // Donnees le garde tant que la pose dure
	Etaler([this, Tout] { PoserBetes(*Tout); });
	Etaler([this] { PoserInsectes(); });
	Etaler([this, Tout]
	{
		PoserFumees(*Tout);
		if (const FVals& Piv = Liste(Section(*Tout, TEXT("propre")), TEXT("cloche")); Piv.Num() == 3)
		{
			PivotCloche = V3(Piv);
			Cloche = Piece(Chemin(TEXT("cloche")), nullptr, FTransform(Ici(PivotCloche)));
		}
		PoserNappes(*Tout);
		PoserBarque();
		for (const TCHAR* S : { TEXT("bayou_insectes_jour_0"), TEXT("bayou_insectes_nuit_0"), TEXT("bayou_feuillage_0"), TEXT("bayou_grenouilles_0"), TEXT("bayou_moteur_0"), TEXT("bayou_clapotis_0"), TEXT("bayou_aube_0"), TEXT("bayou_eau_0") })
		{
			USoundBase* B = Actif<USoundBase>(CheminSon(S));
			if (!B) { UE_LOG(LogVCBayou, Warning, TEXT("son absent : %s"), S); continue; }
			UAudioComponent* C = NewObject<UAudioComponent>(Porteur, NAME_None, RF_Transient);
			C->SetSound(B); C->bAutoActivate = false; C->bAllowSpatialization = false; C->bIsUISound = false; C->SetVolumeMultiplier(0.001f);
			C->RegisterComponent();
			Boucles.Add(S, C);
		}
	});
}

void UVCBayouSousSysteme::ACharger(const FJsonObject& O, TFunctionRef<void(const FString&)> Ajoute)
{
	for (const auto& V : Liste(Section(O, TEXT("vie")), TEXT("betes"))) Ajoute(Chemin(Texte(*V->AsObject(), TEXT("e"))));
	for (const TCHAR* N : { TEXT("barque"), TEXT("cloche"), TEXT("libellule"), TEXT("demoiselle"), TEXT("monarque"), TEXT("papillon_tigre"), TEXT("luciole"), TEXT("chauve_souris"), TEXT("hirondelle"), TEXT("lune"),
		TEXT("gazon0"), TEXT("gazon1"), TEXT("gazon2"), TEXT("litiere0"), TEXT("litiere1"), TEXT("litiere2") }) Ajoute(Chemin(N));
}

void UVCBayouSousSysteme::LampePosee(UPointLightComponent* L, const FJsonObject& Q)
{
	Lampes.Add(L); LampesW.Add(Nombre(Q, TEXT("w")));
}

/** Les essais de la faune et des objets se jouent au village, où que le menu ait mis le joueur. */
bool UVCBayouSousSysteme::Force() const
{
	static const bool bAutre = [] { const FString C = FCommandLine::Get(); return C.Contains(TEXT("VCFauneEssai=")) || C.Contains(TEXT("VCObjetsEssai=")); }();
	return EnEssai() || bAutre;
}

void UVCBayouSousSysteme::Fini()
{
	if (EnEssai()) CVarVitesse->Set(0.f);
	UE_LOG(LogVCBayou, Display, TEXT("%d bêtes, %d lampes, %d nappes ; barque en %.1f, %.1f"), Betes.Num(), Lampes.Num(), Nappes.Num(), BP.X, BP.Y);
}

// ------------------------------------------------------------------ boucle
void UVCBayouSousSysteme::Tick(float Dt)
{
	Super::Tick(Dt);
	if (!Suivre(Dt) || !NX) return;
	if (!Force() && Zone.Distance(PC->PlayerCameraManager->GetCameraLocation()) >= Zone.Rayon + 200.0)          // grande carte, loin : rien ne tourne, les fonds sonores se taisent
	{
		for (const auto& P : Boucles) if (P.Value && P.Value->IsPlaying()) P.Value->Stop();
		return;
	}
	Dt = FMath::Min(Dt, 0.1f);
	const double T0 = FPlatformTime::Seconds();
	TickEssai(Dt);
	TickHeure(Dt);
	TickBarque(Dt);
	if (Perso.IsValid() && !bABord) TickMarche(Dt);
	const double T1 = FPlatformTime::Seconds();
	TickBetes(Dt);
	const double T2 = FPlatformTime::Seconds();
	if (SurPlace()) { TickInsectes(Dt); TickHerbe(); }          // herbe et insectes suivent la caméra : pas hors du bayou
	TickVieChoses(Dt);
	TickLieux(Dt);
	TickSons(Dt);
	const double T3 = FPlatformTime::Seconds();
	SommeMs += FVector(T1 - T0, T2 - T1, T3 - T2) * 1000.0; ++NbMs;
}

bool UVCBayouSousSysteme::SurPlace() const
{
	return !Zone.bMonde || (PC.IsValid() && PC->PlayerCameraManager && Zone.Distance(PC->PlayerCameraManager->GetCameraLocation()) <= 0.0);
}

// ------------------------------------------------------------------ heure du jour
void UVCBayouSousSysteme::TickHeure(float Dt)
{
	UWorld* W = GetWorld();
	const float V = CVarVitesse.GetValueOnGameThread();
	if (V > 1.f) Heure = FMath::Fmod(Heure + Dt / V, 24.f);
	UMaterialParameterCollectionInstance* IV = MpcVille ? W->GetParameterCollectionInstance(MpcVille) : nullptr;
	// la touche N et l'entrée « Moment » du menu changent le paramètre Nuit : on les suit en changeant d'heure
	float Lue = 0.f;
	if (IV) IV->GetScalarParameterValue(TEXT("Nuit"), Lue);
	if (NuitEcrite >= 0.f && FMath::Abs(Lue - NuitEcrite) > 0.4f && IVue < 0) ReglerHeure(Lue > 0.5f ? 21.6f : 7.6f);
	if (Zone.bMonde && IVue < 0) Heure = Lue > 0.5f ? 21.6f : 9.5f;
	if (!Zone.bMonde && (PC->WasInputKeyJustPressed(EKeys::T) || PC->WasInputKeyJustPressed(EKeys::Gamepad_DPad_Right)))
	{
		const float PASSAGES[] = { 6.9f, 9.5f, 13.f, 17.6f, 18.7f, 21.6f };
		float Suivante = 6.9f;
		for (float P : PASSAGES) if (P > Heure + 0.2f) { Suivante = P; break; }
		ReglerHeure(Suivante);
		Annoncer(FString::Printf(TEXT("%d h %02d"), int32(Heure), int32(FMath::Frac(Heure) * 60)), TEXT("Le temps passe sur le bayou."));
	}
	// soleil : lever à l'est à 6 h 15, coucher à l'ouest à 18 h 45, côté sud ; la nuit, la même lumière devient celle de la lune
	const float A = (Heure - 6.25f) / 12.5f * PI;
	const FVector DS = FVector(FMath::Cos(A), 0.62f * FMath::Sin(A), 0.80f * FMath::Sin(A)).GetSafeNormal();
	const float Site = FMath::RadiansToDegrees(FMath::Asin(DS.Z));
	const float HN = Heure < 12.f ? Heure + 24.f : Heure;
	const float B = FMath::Clamp((HN - 18.2f) / 13.f, 0.04f, 0.96f) * PI;
	const FVector DL = FVector(FMath::Cos(B), 0.85f * FMath::Sin(B), 0.62f * FMath::Sin(B) + 0.06f).GetSafeNormal();
	const float KS = Lisse(-1.5f, 7.f, Site), KL = Lisse(-4.f, -9.f, Site) + (Site < -9.f ? 0.f : 0.f);
	const float Lune = Site < -4.f ? Lisse(4.f, 9.f, -Site) : 0.f;
	const bool bLune = Site < -4.f;
	const float Nuit = Courbe({ { 5.7f, 1.f }, { 6.6f, 0.f }, { 18.4f, 0.f }, { 19.1f, 1.f } }, Heure);
	const bool bMeteo = [&]() { const UVCMeteoSousSysteme* M = UVCMeteoSousSysteme::Obtenir(this); return M && M->GetChoix() > 0; }();
	if (UDirectionalLightComponent* S = Soleil.Get())
	{
		S->SetWorldRotation((-(bLune ? DL : DS)).Rotation());
		S->SetIntensity(bLune ? 0.34f * Lune : FMath::Max(0.02f, 10.5f * KS));
		S->SetLightColor(bLune ? FLinearColor(0.62f, 0.76f, 1.f) : FLinearColor(1.f, 0.985f, 0.96f));
		// rayons à travers les arbres quand le soleil est bas
		S->SetVolumetricScatteringIntensity(bLune ? 1.6f : Courbe({ { 6.f, 2.2f }, { 7.2f, 3.4f }, { 9.5f, 2.2f }, { 12.f, 1.35f }, { 16.f, 1.5f }, { 17.8f, 3.f }, { 18.8f, 2.f } }, Heure));
	}
	if (USkyLightComponent* S = Ciel.Get())
	{
		S->SetIntensity(FMath::Lerp(1.1f, 1.5f, Nuit));
		S->SetLightColor(FMath::Lerp(FLinearColor(1.f, 0.95f, 0.87f), FLinearColor(0.85f, 0.95f, 1.f), Nuit));
	}
	if (USkyAtmosphereComponent* S = Atmo.Get(); S && !bMeteo)
	{
		// après le coucher, le bleu du crépuscule dure ; la nuit, le ciel de lune reste profond
		const float Crep = Courbe({ { 5.0f, 0.f }, { 5.9f, 1.f }, { 7.f, 0.f }, { 18.1f, 0.f }, { 19.f, 1.f }, { 20.f, 0.f } }, Heure);
		const FLinearColor L = FMath::Lerp(FLinearColor(1.f, 0.98f, 0.95f), FLinearColor(0.42f, 0.52f, 0.70f), Nuit) * (1.f + 5.f * Crep);
		if (!S->SkyLuminanceFactor.Equals(L, 0.01f)) S->SetSkyLuminanceFactor(L);
	}
	if (UExponentialHeightFogComponent* F = Brume.Get(); F && !bMeteo)
	{
		F->SetFogDensity(Courbe({ { 5.f, 0.014f }, { 6.6f, 0.022f }, { 8.f, 0.016f }, { 9.5f, 0.008f }, { 12.f, 0.0025f }, { 16.f, 0.003f }, { 18.3f, 0.009f }, { 21.f, 0.006f } }, Heure));
		F->SetFogHeightFalloff(Courbe({ { 7.f, 0.20f }, { 12.f, 0.10f }, { 18.f, 0.14f }, { 22.f, 0.20f } }, Heure));
		F->SetStartDistance(0.f);
	}
	const float KN = Courbe({ { 5.f, 0.7f }, { 6.8f, 1.f }, { 9.2f, 0.25f }, { 11.f, 0.f }, { 17.6f, 0.f }, { 19.f, 0.45f }, { 22.f, 0.6f } }, Heure);
	for (int32 i = 0; i < Nappes.Num(); ++i)
	{
		const float K = KN * (0.55f + 0.45f * FMath::Sin(Horloge * 0.05f + i * 1.7f));
		Nappes[i]->SetHeightFogExtinction(FMath::Max(0.f, K) * 0.75f);
		Nappes[i]->SetRadialFogExtinction(FMath::Max(0.f, K) * 0.12f);
	}
	if (IV)
	{
		if (FMath::Abs(Nuit - NuitEcrite) > 0.003f || NuitEcrite < 0.f) { if (!Zone.bMonde) IV->SetScalarParameterValue(TEXT("Nuit"), Nuit); NuitEcrite = Nuit; }
	}
	if (UStaticMeshComponent* E = Etoiles.Get())
	{
		UMaterialInstanceDynamic* M = Cast<UMaterialInstanceDynamic>(E->GetMaterial(0));
		if (!M) M = E->CreateDynamicMaterialInstance(0);
		if (M) M->SetVectorParameterValue(TEXT("LuneDir"), FLinearColor(DL.X, DL.Y, DL.Z, 0));
	}
	const float Eclat = Courbe({ { 5.9f, 1.f }, { 6.9f, 0.f }, { 17.6f, 0.f }, { 18.6f, 1.f } }, Heure);
	for (int32 i = 0; i < Lampes.Num(); ++i) Lampes[i]->SetIntensity(Eclat * LampesW[i] * 6.f * (0.94f + 0.06f * FMath::Sin(Horloge * 7.f + i * 2.1f) * FMath::Sin(Horloge * 3.1f + i)));
	if (Fanal) Fanal->SetIntensity(Eclat * 60.f * FanalK);
	if (Etalon)
	{
		FPostProcessSettings& S = Etalon->Settings;
		S.bOverride_AutoExposureMethod = S.bOverride_AutoExposureBias = true;
		S.AutoExposureMethod = AEM_Manual;
		S.AutoExposureBias = Courbe({ { 5.2f, 11.6f }, { 6.1f, 12.9f }, { 6.9f, 12.5f }, { 8.f, 11.9f }, { 12.f, 11.45f }, { 16.5f, 11.7f }, { 17.8f, 12.4f }, { 18.4f, 12.9f }, { 19.0f, 12.2f }, { 19.8f, 11.3f }, { 21.f, 11.1f } }, Heure) + CVarExpo.GetValueOnGameThread();
		// l'œil s'habitue à l'ombre des grands arbres
		if (PC.IsValid() && PC->PlayerCameraManager)
		{
			const FVector Oeil = Plan(PC->PlayerCameraManager->GetCameraLocation());
			float K = 0.f;
			for (const FVector3f& Ci : Cimes)
			{
				const float D2 = FMath::Square(Ci.X - float(Oeil.X)) + FMath::Square(Ci.Y - float(Oeil.Y));
				if (D2 < Ci.Z * Ci.Z) K += FMath::Min(1.f, 1.8f * (1.f - FMath::Sqrt(D2) / Ci.Z)) * (Ci.Z > 4.f ? 1.f : 0.4f);
			}
			Couvert = FMath::FInterpTo(Couvert, Oeil.Z < 9.0 ? FMath::Min(K, 1.f) : 0.f, FApp::GetDeltaTime(), 0.9f);
			S.AutoExposureBias += Couvert * FMath::Lerp(2.2f, 1.3f, Nuit);
		}
		S.bOverride_LumenSkylightLeaking = true; S.LumenSkylightLeaking = 0.05f + 0.09f * Couvert;          // sous les grands arbres, un peu du ciel passe quand même
		S.bOverride_BloomIntensity = true; S.BloomIntensity = FMath::Lerp(0.5f, 0.75f, Nuit);
		S.bOverride_WhiteTemp = true; S.WhiteTemp = Courbe({ { 6.f, 6900.f }, { 8.f, 6600.f }, { 12.f, 6350.f }, { 17.5f, 6800.f }, { 19.f, 6300.f }, { 22.f, 5900.f } }, Heure);
		S.bOverride_ColorSaturation = true; S.ColorSaturation = FVector4(1, 1, 1, FMath::Lerp(1.02f, 0.66f, Nuit));
	}
}

// ------------------------------------------------------------------ barque
bool UVCBayouSousSysteme::Libre(double X, double Y, float Lacet) const
{
	const double C = FMath::Cos(Lacet), S = FMath::Sin(Lacet);
	static const FVector2D PTS[] = { { 2.3, 0 }, { 1.5, 0.55 }, { 1.5, -0.55 }, { 0, 0.7 }, { 0, -0.7 }, { -1.3, 0.65 }, { -1.3, -0.65 }, { -2.2, 0.3 }, { -2.2, -0.3 } };
	for (const FVector2D& P : PTS)
	{
		const double U = X + P.X * C - P.Y * S, V = Y + P.X * S + P.Y * C;
		if (U < 4 || V < 4 || U > (NX - 1) * Pas - 4 || V > (NY - 1) * Pas - 4 || Sol(U, V) > -0.28f || Tronc(U, V)) return false;
	}
	return true;
}

void UVCBayouSousSysteme::MonterBarque()
{
	if (Barque && PC.IsValid() && !bABord) { Embarquer(); }
}

bool UVCBayouSousSysteme::BarqueOu(FVector& P, float& Lacet) const
{
	if (!Barque) { return false; }
	P = Barque->GetActorLocation();
	Lacet = Barque->GetActorRotation().Yaw;
	return true;
}

void UVCBayouSousSysteme::PlacerBarque(const FVector& P, float Lacet)
{
	const FVector Q = Plan(P);
	BP = FVector2D(Q.X, Q.Y);
	BLacet = -FMath::DegreesToRadians(Lacet);
	BV = BW = 0.f;
	TBord = 0.f;                  // le passager suit la barque : ne pas le croire débarqué
}

void UVCBayouSousSysteme::Embarquer()
{
	bABord = true;
	BV = BW = 0.f;
	PC->SetControlRotation(FRotator(-8.f, -FMath::RadiansToDegrees(BLacet), 0.f));
}

void UVCBayouSousSysteme::Lacher()
{
	if (!bABord) return;
	bABord = false;
	BV = 0.f;
	if (UVCInteractionSousSysteme* I = GetWorld()->GetSubsystem<UVCInteractionSousSysteme>()) I->QuitterSiege();
}

bool UVCBayouSousSysteme::Debarquer()
{
	ACharacter* C = Perso.Get();
	if (!C) return false;
	UWorld* W = GetWorld();
	const float R = C->GetCapsuleComponent()->GetScaledCapsuleRadius(), Hc = C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	FCollisionQueryParams Q(SCENE_QUERY_STAT(VCBayou), true, C);
	FVector Mieux; double Note = 1e9;
	for (float D = 1.3f; D <= 4.6f; D += 0.55f) for (int32 k = 0; k < 16; ++k)
	{
		const double A = BLacet + (k + 0.5) * TWO_PI / 16.0;
		const FVector P = Monde(FVector(BP.X + D * FMath::Cos(A), BP.Y + D * FMath::Sin(A), 0));
		FHitResult Hit;
		if (!W->LineTraceSingleByChannel(Hit, P + FVector(0, 0, 190), P - FVector(0, 0, 160), ECC_Pawn, Q)) continue;
		const double Z = Hit.ImpactPoint.Z - Zone.T.GetLocation().Z;
		if (Z < -62.0 || Hit.ImpactNormal.Z < 0.7) continue;
		const FVector Centre = FVector(P.X, P.Y, Hit.ImpactPoint.Z + Hc + 6.0);
		if (W->OverlapBlockingTestByChannel(Centre, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(R, Hc), Q)) continue;
		const double N = D * 40.0 + FMath::Max(0.0, 8.0 - Z) * 2.5 + FMath::Max(0.0, Z - 70.0);          // de préférence un ponton ou la rive, tout près
		if (N < Note) { Note = N; Mieux = Centre; }
	}
	if (Note > 1e8) return false;
	bABord = false;
	if (UVCInteractionSousSysteme* I = W->GetSubsystem<UVCInteractionSousSysteme>()) I->QuitterSiege();
	C->TeleportTo(Mieux, FRotator(0, C->GetActorRotation().Yaw, 0), false, true);
	DernierBon = Mieux;
	BV = 0.f;
	return true;
}

void UVCBayouSousSysteme::TickBarque(float Dt)
{
	const bool bF = PC->WasInputKeyJustPressed(EKeys::F) || PC->WasInputKeyJustPressed(EKeys::Gamepad_FaceButton_Left);
	const FVector2D J = Perso.IsValid() ? FVector2D(Plan(Perso->GetActorLocation())) : FVector2D(-1e6, 0);
	bPresBarque = !bABord && Perso.IsValid() && Perso->GetCharacterMovement()->MovementMode == MOVE_Walking && FVector2D::Distance(J, BP) < 3.9;
	Refus = FMath::Max(0.f, Refus - Dt);
	if (bABord && FVector2D::Distance(J, BP) > 9.0 && BP.X > 0 && IVue < 0 && TBord > 1.f)          // emmenée ailleurs par le menu
	{
		bABord = false;
		if (UVCInteractionSousSysteme* I = GetWorld()->GetSubsystem<UVCInteractionSousSysteme>()) I->QuitterSiege();
	}
	TBord = bABord ? TBord + Dt : 0.f;
	if (bF)
	{
		if (bABord) { if (FMath::Abs(BV) > 2.2f || !Debarquer()) Refus = 2.5f; }
		else if (bPresBarque) Embarquer();
	}
	float Gaz = 0.f, Barre = 0.f;
	if (bABord)
	{
		auto K = [&](std::initializer_list<FKey> L) { for (const FKey& Q : L) if (PC->IsInputKeyDown(Q)) return 1.f; return 0.f; };
		Gaz = K({ EKeys::Z, EKeys::W, EKeys::Up }) - 0.6f * K({ EKeys::S, EKeys::Down });
		Barre = K({ EKeys::Q, EKeys::A, EKeys::Left }) - K({ EKeys::D, EKeys::Right });
		const float GX = PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftX), GY = PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftY);
		if (FMath::Abs(GY) > 0.15f) Gaz = GY > 0 ? GY : GY * 0.6f;
		if (FMath::Abs(GX) > 0.15f) Barre = -GX;
		if (PC->IsInputKeyDown(EKeys::LeftShift) || PC->IsInputKeyDown(EKeys::Gamepad_LeftShoulder)) Gaz *= 1.7f;
	}
	if (PiloteReste > 0.f) { PiloteReste -= Dt; Gaz = PiloteGaz; Barre = PiloteBarre; }
	if (Vues.IsValidIndex(IVue) && Vues[IVue].Action == TEXT("barque")) { Gaz = 1.f; Barre = 0.25f * FMath::Sin(TVue * 0.9f); }
	// coque : poussée de l'hélice, traînée, dérapage dans les virages ; elle glisse longtemps quand on coupe
	BV += (Gaz * 1.5f - BV * 0.36f - 0.02f * BV * FMath::Abs(BV)) * Dt;
	const float Prise = FMath::Clamp(FMath::Abs(BV) / 1.2f, 0.f, 1.f) + 0.25f * FMath::Abs(Gaz);
	BW += (Barre * 0.95f * Prise * (BV < -0.1f ? -1.f : 1.f) - BW * 1.5f) * Dt;
	BLateral = FMath::FInterpTo(BLateral, -BW * BV * 0.35f, Dt, 1.4f);
	const float L1 = BLacet + BW * Dt;
	const FVector2D Av(FMath::Cos(BLacet), FMath::Sin(BLacet)), Co(-Av.Y, Av.X);
	const FVector2D N = BP + (Av * BV + Co * BLateral) * Dt;
	if (Libre(N.X, N.Y, L1)) { BP = N; BLacet = L1; }
	else
	{
		// contact : on garde ce qui passe (rotation, puis glissement le long de l'obstacle), le choc est mou
		bool bOk = false;
		for (float E : { 0.f, 0.25f, -0.25f, 0.6f, -0.6f, 1.1f, -1.1f })
		{
			const FVector2D D(FMath::Cos(BLacet + E), FMath::Sin(BLacet + E));
			const FVector2D M = BP + D * BV * Dt * FMath::Cos(E);
			const float LE = BLacet + E * FMath::Min(1.f, Dt * 1.5f);
			if (E != 0.f && Libre(M.X, M.Y, LE)) { BP = M; BLacet = LE; BV *= 1.f - 0.9f * Dt; bOk = true; break; }
		}
		if (!bOk) { if (Libre(BP.X, BP.Y, L1)) BLacet = L1; BV *= -0.18f; BW *= 0.3f; BLateral = 0.f; }
	}
	const float Clapot = 0.6f + 0.25f * FMath::Abs(BV);
	BRoulis = FMath::FInterpTo(BRoulis, BW * BV * 2.2f + Clapot * FMath::Sin(Horloge * 1.31f), Dt, 2.5f);
	BTang = FMath::FInterpTo(BTang, FMath::Clamp(BV, -1.f, 5.f) * 0.75f + 0.45f * Clapot * FMath::Sin(Horloge * 0.97f + 1.f), Dt, 2.f);
	const float Zb = 1.2f * FMath::Sin(Horloge * 0.83f) + 0.8f * FMath::Sin(Horloge * 1.7f);
	const FVector U = Monde(FVector(BP.X, BP.Y, 0)) + FVector(0, 0, Zb);
	const float Yaw = -FMath::RadiansToDegrees(BLacet);
	if (Barque) Barque->SetActorLocationAndRotation(U, FRotator(BTang, Yaw, BRoulis));
	if (bABord)
	{
		const FTransform Tb(FRotator(BTang, Yaw, BRoulis), U);
		if (UVCInteractionSousSysteme* I = GetWorld()->GetSubsystem<UVCInteractionSousSysteme>(); !I || !I->SiegeMobile(Tb.TransformPosition(FVector(-133, 0, 27)), Yaw, Tb.TransformPosition(FVector(-95, 0, -8)).Z))
		{
			if (Perso.IsValid()) Perso->SetActorLocation(U + FVector(0, 0, 100));
		}
	}
	if (UMaterialParameterCollectionInstance* I = MpcBayou ? GetWorld()->GetParameterCollectionInstance(MpcBayou) : nullptr)
	{
		I->SetVectorParameterValue(TEXT("Barque"), FLinearColor(U.X, U.Y, -BLacet, FMath::Abs(BV) * 100.f));
		const FVector P = Perso.IsValid() ? Perso->GetActorLocation() : FVector(-1e6);
		RemueReste = FMath::Max(0.f, RemueReste - Dt);
		I->SetVectorParameterValue(TEXT("Joueur"), RemueReste > 0.f ? FLinearColor(RemueP.X, RemueP.Y, RemueF, 0) : FLinearColor(P.X, P.Y, Remous, 0));
		// la végétation s'écarte autour du corps, et derrière lui se relève avec un peu de retard
		const FVector Q = bABord ? FVector(0, 0, -1e5) : P;
		Trace = FVector::DistSquared(Trace, Q) > 1e6 ? Q : FMath::VInterpTo(Trace, Q, Dt, 2.6f);
		I->SetVectorParameterValue(TEXT("Corps"), FLinearColor(Q.X, Q.Y, Q.Z, 0));
		I->SetVectorParameterValue(TEXT("Trace"), FLinearColor(Trace.X, Trace.Y, Trace.Z, 0));
		FVector G(0, 0, -1e5), D(0, 0, -1e5); float Am = 0.f;
		if (const UVCInteractionSousSysteme* In = GetWorld()->GetSubsystem<UVCInteractionSousSysteme>()) Am = In->Mains(G, D);
		I->SetVectorParameterValue(TEXT("MainG"), FLinearColor(G.X, G.Y, G.Z, Am));
		I->SetVectorParameterValue(TEXT("MainD"), FLinearColor(D.X, D.Y, D.Z, Am));
	}
}

/** Densité de la végétation à hauteur de buste devant P (m, repère du plan) : 0 rien, 1 fourré. */
float UVCBayouSousSysteme::Fourre(const FVector& P, const FVector& Avant) const
{
	const FVector2f A(P.X + Avant.X * 0.45f, P.Y + Avant.Y * 0.45f);
	float D = 0.f;
	for (int32 j = -1; j <= 1; ++j) for (int32 i = -1; i <= 1; ++i)
		if (const TArray<FPied>* L = Touffes.Find((int32(A.Y * 0.5f) + j) * 1000 + int32(A.X * 0.5f) + i))
			for (const FPied& T : *L) D += FMath::Clamp((T.R + 0.35f - FVector2f::Distance(T.P, A)) / 0.45f, 0.f, 1.f);
	return FMath::Min(D, 1.f);
}

// ------------------------------------------------------------------ à pied
void UVCBayouSousSysteme::TickMarche(float Dt)
{
	ACharacter* C = Perso.Get();
	UCharacterMovementComponent* M = C->GetCharacterMovement();
	const FVector U = C->GetActorLocation(), P = Plan(U);
	const float Pied = P.Z - C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() / 100.f;
	const float Eau = FMath::Clamp(-Pied, 0.f, 1.5f);
	Remous = FMath::FInterpTo(Remous, (Eau > 0.03f && Eau < 1.3f) ? FMath::Clamp(float(M->Velocity.Size2D()) / 160.f, 0.12f, 1.f) : 0.f, Dt, 2.f);
	const bool bBord = !Zone.bMonde && (P.X < 3 || P.Y < 3 || P.X > (NX - 1) * Pas - 3 || P.Y > (NY - 1) * Pas - 3);
	if (SurPlace() && (M->MovementMode == MOVE_Walking || M->MovementMode == MOVE_Falling))
	{
		if (Eau > 0.92f || bBord)
		{
			if (!DernierBon.IsZero()) C->SetActorLocation(FVector(DernierBon.X, DernierBon.Y, DernierBon.Z), false, nullptr, ETeleportType::None);
			M->Velocity = FVector::ZeroVector;
			if (Refus <= 0.f) Refus = 1.6f;
		}
		else if (Eau < 0.86f && M->MovementMode == MOVE_Walking) DernierBon = U;
	}
	if (UVCInteractionSousSysteme* I = GetWorld()->GetSubsystem<UVCInteractionSousSysteme>())
	{
		const FVector V = M->Velocity.Size2D() > 30.0 ? M->Velocity.GetSafeNormal2D() : C->GetActorForwardVector();
		I->Broussaille(Fourre(P, FVector(V.X, -V.Y, 0)));
	}
	// troncs solides autour d'elle
	if ((ProchainPied -= Dt) > 0.f) return;
	ProchainPied = 0.15f;
	TArray<FPied, TInlineAllocator<256>> L;
	for (int32 j = -1; j <= 1; ++j) for (int32 i = -1; i <= 1; ++i)
		for (auto It = Pieds.CreateConstKeyIterator((int32(P.Y / 10) + j) * 1000 + int32(P.X / 10) + i); It; ++It) L.Add(It.Value());
	const FVector2f A(P.X, P.Y);
	L.Sort([&](const FPied& X, const FPied& Y) { return FVector2f::DistSquared(X.P, A) < FVector2f::DistSquared(Y.P, A); });
	for (int32 k = 0; k < Troncs.Num(); ++k)
	{
		if (!L.IsValidIndex(k)) { Troncs[k]->SetRelativeLocation(FVector(0, 0, -5000 - k * 600)); continue; }
		Troncs[k]->SetCapsuleSize(L[k].R * 100.f, 260.f, false);
		Troncs[k]->SetWorldLocation(Monde(FVector(L[k].P.X, L[k].P.Y, 0.9)));
	}
}

// ------------------------------------------------------------------ bêtes
void UVCBayouSousSysteme::TickBetes(float Dt)
{
	const FVector Vue = Plan(PC->PlayerCameraManager->GetCameraLocation());
	const FVector J = bABord ? FVector(BP.X, BP.Y, 0) : (Perso.IsValid() ? Plan(Perso->GetActorLocation()) : Vue);
	const float Bruit = (bABord ? 1.f + 0.25f * FMath::Abs(BV) : 0.6f + (Perso.IsValid() ? float(Perso->GetVelocity().Size2D()) / 500.f : 0.f));
	TSet<UInstancedStaticMeshComponent*> Touches;
	for (int32 i = 0; i < Betes.Num(); ++i)
	{
		FVCBete& B = Betes[i];
		if (B.Ind < 0) continue;
		UInstancedStaticMeshComponent* C = Ism.FindRef(Especes[B.Esp]);
		if (!C) continue;
		const double DC = FVector::Dist2D(B.P, Vue), DJ = FVector::Dist2D(B.P, J);
		if (DC > 170.0 && B.Conduite != Plane && B.Conduite != Vol && B.Etat == 0) continue;
		B.T += Dt;
		const FVector Loin = (B.P - J).GetSafeNormal2D();
		float Ech = B.Taille;
		float Z = B.P0.Z;
		auto Tourne = [&](float Vise, float V) { B.Cap += FMath::Clamp(FMath::FindDeltaAngleRadians(B.Cap, Vise), -V * Dt, V * Dt); };
		auto Revient = [&](float Delai) { if (B.T > Delai && DJ > 45.0) { B.Etat = 0; B.T = 0.f; B.P = B.P0; B.Cap = B.Cap0; B.Tangage = 0.f; } };
		const float Ta = Horloge + B.Phase;
		switch (B.Conduite)
		{
		case Guet:       // échassiers : immobiles, un quart de tour de temps en temps ; ils s'envolent quand on approche
			if (B.Etat == 0)
			{
				Tourne(B.Cap0 + 0.9f * FMath::Sin(FMath::FloorToFloat(Ta / 11.f) * 2.4f), 0.5f);
				B.Tangage = 2.f * FMath::Sin(Ta * 0.7f) * FMath::Max(0.f, FMath::Sin(Ta * 0.19f));
				if (DJ < 11.0 * Bruit) { B.Etat = 1; B.T = 0.f; B.Vz = 1.2f; B.Cap = FMath::Atan2(Loin.Y, Loin.X) + 0.8f * FMath::Sin(B.Phase); }
			}
			else { Ech = 0.001f; Revient(70.f); if (B.Etat == 1 && B.T > 0.05f) B.Etat = 2; }
			break;
		case Vol:        // vols lents d'un point à l'autre, en boucles larges
		{
			const float R = 26.f + 30.f * Tire(i * 31), W = 6.2f / R * (Tire(i * 37) > 0.5f ? 1.f : -1.f), Q = Ta * W;
			const FVector P1 = B.P0 + FVector(R * FMath::Cos(Q), 0.6 * R * FMath::Sin(Q), 0);
			B.Cap = FMath::Atan2(0.6f * FMath::Cos(Q) * W, -FMath::Sin(Q) * W);
			B.P.X = P1.X; B.P.Y = P1.Y;
			Z = FMath::Max(2.6f, FMath::Max(float(B.P0.Z), 4.f + 9.f * Tire(i * 41))) + 1.2f * FMath::Sin(Ta * 0.31f);
			B.Roulis = -14.f * FMath::Sign(W);
			break;
		}
		case Plane:
		{
			const float R = 45.f + 60.f * Tire(i * 31), W = 9.f / R, Q = Ta * W;
			B.P = B.P0 + FVector(R * FMath::Cos(Q), R * FMath::Sin(Q), 0);
			B.Cap = Q + HALF_PI; Z = FMath::Max(38.f, float(B.P0.Z)) + 5.f * FMath::Sin(Ta * 0.07f); B.Roulis = -18.f;
			break;
		}
		case Nage:
		{
			const bool bGator = Especes[B.Esp] == TEXT("alligator");
			const float V = B.Etat == 1 ? (bGator ? 0.9f : 1.7f) : (bGator ? 0.34f : 0.28f) * FMath::Max(0.f, 0.35f + FMath::Sin(Ta * 0.11f));
			if (B.Etat == 0 && DJ < (bGator ? 7.0 : 10.0) * Bruit) { B.Etat = 1; B.T = 0.f; }
			if (B.Etat == 1 && B.T > 7.f && DJ > 14.0) { B.Etat = 0; B.T = 0.f; }
			float Vise = B.Etat == 1 ? FMath::Atan2(Loin.Y, Loin.X) : B.Cap0 + 2.2f * FMath::Sin(Ta * 0.045f) + 0.6f * FMath::Sin(Ta * 0.21f);
			if (FVector::Dist2D(B.P, B.P0) > 16.0 && B.Etat == 0) Vise = FMath::Atan2(B.P0.Y - B.P.Y, B.P0.X - B.P.X);
			const FVector Dv(FMath::Cos(B.Cap), FMath::Sin(B.Cap), 0);
			const FVector N = B.P + Dv * (V * Dt), Sonde = B.P + Dv * (bGator ? 2.6 : 0.9);
			if (Sol(Sonde.X, Sonde.Y) < (bGator ? -0.38f : -0.22f) && !Tronc(Sonde.X, Sonde.Y)) { B.P.X = N.X; B.P.Y = N.Y; Tourne(Vise, 0.55f); }
			else { B.Cap += 0.8f * Dt; }
			B.Vz = FMath::FInterpTo(B.Vz, bGator && B.Etat == 1 && DJ < 9.0 ? -0.55f : 0.f, Dt, 0.6f);          // l'alligator s'enfonce sans bruit
			Z = B.P0.Z + B.Vz + 0.012f * FMath::Sin(Ta * 1.6f);
			B.Roulis = 1.5f * FMath::Sin(Ta * 1.3f);
			break;
		}
		case Flotte:     // tortues au soleil : elles se laissent glisser à l'eau
			if (B.Etat == 0 && DJ < 7.5 * Bruit) { B.Etat = 1; B.T = 0.f; }
			if (B.Etat == 1)
			{
				B.P += FVector(FMath::Cos(B.Cap), FMath::Sin(B.Cap), 0) * (0.55 * Dt);
				Z = B.P0.Z - 0.25f * B.T * B.T * 2.f; B.Tangage = -FMath::Min(38.f, B.T * 40.f);
				if (B.T > 1.6f) B.Etat = 2;
			}
			else if (B.Etat == 2) { Ech = 0.001f; Revient(45.f); }
			break;
		case Saute:
			if (B.Etat == 0 && DJ < 2.6 * Bruit) { B.Etat = 1; B.T = 0.f; B.Cap = FMath::Atan2(Loin.Y, Loin.X); }
			if (B.Etat == 1)
			{
				const float A = B.T / 0.55f;
				B.P += FVector(FMath::Cos(B.Cap), FMath::Sin(B.Cap), 0) * (2.4 * Dt);
				Z = B.P0.Z + 1.5f * A * (1.f - A); B.Tangage = 35.f * (1.f - 2.f * A);
				if (A >= 1.f) { B.Etat = 2; B.T = 0.f; }
			}
			else if (B.Etat == 2)
			{
				const float S = Sol(B.P.X, B.P.Y); B.Tangage = 0.f; Z = FMath::Max(S, -0.4f);
				if (S < -0.1f) Ech = 0.001f;
				Revient(25.f);
			}
			break;
		case Broute:     // bêtes à poil : elles tournent la tête du corps, puis détalent
		{
			const bool bGrand = Especes[B.Esp] == TEXT("biche") || Especes[B.Esp] == TEXT("cerf");
			if (B.Etat == 0)
			{
				Tourne(B.Cap0 + 1.2f * FMath::Sin(FMath::FloorToFloat(Ta / 9.f) * 1.9f), 0.6f);
				if (DJ < (bGrand ? 17.0 : 6.5) * Bruit) { B.Etat = 1; B.T = 0.f; }
				Z = Sol(B.P.X, B.P.Y) + (B.P0.Z - Sol(B.P0.X, B.P0.Y));
			}
			else if (B.Etat == 1)
			{
				Tourne(FMath::Atan2(Loin.Y, Loin.X) + 0.5f * FMath::Sin(B.T * 2.f), 5.f);
				const float V = bGrand ? 7.5f : 2.6f, F = bGrand ? 1.7f : 3.4f, Hs = bGrand ? 0.55f : 0.07f;
				const FVector N = B.P + FVector(FMath::Cos(B.Cap), FMath::Sin(B.Cap), 0) * (V * Dt);
				if (Sol(N.X, N.Y) > -0.35f && !Tronc(N.X, N.Y)) { B.P.X = N.X; B.P.Y = N.Y; } else B.Cap += 4.f * Dt;
				const float A = FMath::Frac(B.T * F);
				Z = FMath::Max(Sol(B.P.X, B.P.Y), -0.3f) + 4.f * Hs * A * (1.f - A); B.Tangage = (bGrand ? 13.f : 5.f) * (1.f - 2.f * A);
				if ((B.T > 5.f && DJ > 34.0) || B.T > 12.f) { B.Etat = 2; B.T = 0.f; }
			}
			else { Ech = 0.001f; Revient(80.f); }
			break;
		}
		default: break;
		}
		B.P.Z = Z;
		const FTransform X(FRotator(B.Tangage, -FMath::RadiansToDegrees(B.Cap), B.Roulis), Monde(B.P), FVector(Ech));
		if (B.Conduite == Vol || B.Conduite == Plane)
		{
			FTransform Avant;
			C->GetInstanceTransform(B.Ind, Avant, true);
			C->BatchUpdateInstancesTransforms(B.Ind, TArray<FTransform>{ X }, TArray<FTransform>{ Avant }, true, false, false);
		}
		else C->UpdateInstanceTransform(B.Ind, X, true, false, false);
		Touches.Add(C);
		// l'échassier qui part est relayé par un oiseau en vol : la première bête volante la plus éloignée de la vue sert de doublure
		if (B.Conduite == Guet && B.Etat == 2 && B.T < 0.2f)
		{
			FVCBete* D = nullptr; double Max = 90.0;
			for (FVCBete& V : Betes) if (V.Conduite == Vol && V.Etat == 0) if (const double Q = FVector::Dist2D(V.P, Vue); Q > Max) { Max = Q; D = &V; }
			if (D) { D->P0 = B.P0 + FVector(FMath::Cos(B.Cap), FMath::Sin(B.Cap), 0) * 26.0; D->P0.Z = 6.0; D->P = B.P; }
		}
	}
	for (UInstancedStaticMeshComponent* C : Touches) C->MarkRenderTransformDirty(), C->MarkRenderInstancesDirty();
}

void UVCBayouSousSysteme::TickInsectes(float Dt)
{
	const FVector Vue = Plan(PC->PlayerCameraManager->GetCameraLocation());
	static const TCHAR* NOMS[] = { TEXT("libellule"), TEXT("demoiselle"), TEXT("monarque"), TEXT("papillon_tigre"), TEXT("luciole"), TEXT("chauve_souris"), TEXT("hirondelle"), TEXT("lune") };
	const float Jour = Courbe({ { 6.4f, 0.f }, { 8.f, 1.f }, { 17.2f, 1.f }, { 18.7f, 0.f } }, Heure), Noir = Courbe({ { 5.2f, 1.f }, { 6.2f, 0.f }, { 18.5f, 0.f }, { 19.4f, 1.f } }, Heure);
	const float Soir = Courbe({ { 5.2f, 0.f }, { 6.f, 1.f }, { 7.f, 0.f }, { 18.f, 0.f }, { 18.8f, 1.f }, { 21.f, 0.5f } }, Heure);
	const bool bClairiere = FVector2D::Distance(FVector2D(Vue), FVector2D(694, 548)) < 60.0;
	TSet<UInstancedStaticMeshComponent*> Touches;
	for (int32 i = 0; i < Insectes.Num(); ++i)
	{
		FInsecte& I = Insectes[i];
		UInstancedStaticMeshComponent* C = Ism.FindRef(NOMS[I.Genre / 10]);
		if (!C) continue;
		const int32 G = I.Genre % 10;
		const bool bLuc = I.Genre / 10 == 4;
		const float Pres = G == 2 ? Noir : G == 3 ? Soir : Jour;
		const float Portee = G >= 3 ? 45.f : bLuc ? 32.f : 15.f;
		I.T -= Dt;
		if (FVector::Dist2D(I.P, Vue) > Portee * 1.4)          // trop loin : elle reparaît ailleurs autour de la vue
		{
			const float A = FMath::FRand() * TWO_PI, R = Portee * FMath::Sqrt(FMath::FRandRange(0.08f, 1.f));
			I.P = Vue + FVector(R * FMath::Cos(A), R * FMath::Sin(A), 0);
			I.P.Z = FMath::Max(Sol(I.P.X, I.P.Y), 0.f) + FMath::FRandRange(0.3f, G >= 3 ? 9.f : 2.2f); I.Cible = I.P; I.V = FVector::ZeroVector; I.T = 0.f;
		}
		if (I.T <= 0.f)
		{
			const float R = G >= 3 ? 24.f : bLuc ? 2.2f : 4.5f;
			I.Cible = I.P + FVector(FMath::FRandRange(-R, R), FMath::FRandRange(-R, R), 0);
			const float S = FMath::Max(Sol(I.Cible.X, I.Cible.Y), 0.f);
			I.Cible.Z = S + (G == 0 ? FMath::FRandRange(0.15f, 1.1f) : G >= 3 ? FMath::FRandRange(3.f, 11.f) : FMath::FRandRange(0.4f, 2.3f));
			I.T = G == 0 ? FMath::FRandRange(0.7f, 3.f) : FMath::FRandRange(1.2f, 4.f);
		}
		const float Vm = G == 0 ? 3.2f : G >= 3 ? 7.5f : bLuc ? 0.45f : 1.3f;
		I.V = FMath::VInterpTo(I.V, ((I.Cible - I.P) * 2.2).GetClampedToMaxSize(Vm), Dt, G == 0 ? 5.f : 1.8f);
		I.P += I.V * Dt;
		if (G == 1) I.P.Z += 0.35 * FMath::Sin(Horloge * 9.0 + I.Phase) * Dt;
		float E = Pres > Tire(i * 97 + 5) * 0.98f ? 1.f : 0.001f;
		if (bLuc)
		{
			const float F = FMath::Frac((Horloge + I.Phase) / (2.6f + 1.8f * Tire(i * 53)));          // éclair d'une demi-seconde, puis le noir
			const float Onde = FMath::Frac((Horloge - float(I.P.X + I.P.Y) * 0.05f + 0.22f * Tire(i * 59)) / 3.4f);          // dans la clairière elles s'accordent : des vagues de lumière
			if (!bClairiere && i % 5) E = 0.001f;
			E = E > 0.5f ? FMath::Max(0.001f, 4.5f * Lisse(0.f, 0.06f, bClairiere ? Onde : F) * (1.f - Lisse(0.16f, 0.34f, bClairiere ? Onde : F))) : E;
			if (E > 0.001f) E *= FMath::Clamp(float(FVector::Dist2D(I.P, Vue)) / 7.f, 0.2f, 1.f);          // tout près de l'œil, l'éclat grossissait en boule verte
		}
		const float Yaw = I.V.SizeSquared2D() > 0.01 ? -FMath::RadiansToDegrees(FMath::Atan2(I.V.Y, I.V.X)) : I.Phase * 6.f;
		C->UpdateInstanceTransform(I.Ind, FTransform(FRotator(0, Yaw, 0), Monde(I.P), FVector(E)), true, false, false);
		Touches.Add(C);
	}
	for (UInstancedStaticMeshComponent* C : Touches) C->MarkRenderTransformDirty(), C->MarkRenderInstancesDirty();
}

void UVCBayouSousSysteme::TickHerbe()
{
	// herbe des levées : tirée case par case autour de la vue, toujours la même au même endroit
	const FVector2D Vue(Plan(PC->PlayerCameraManager->GetCameraLocation()));
	if (FVector2D::Distance(Vue, HerbeA) < 7.0) return;
	HerbeA = Vue;
	TArray<FTransform> L[3];
	const float M = 0.85f; const int32 R = 44;
	const int32 I0 = FMath::FloorToInt(Vue.X / M), J0 = FMath::FloorToInt(Vue.Y / M);
	for (int32 j = -R; j <= R; ++j) for (int32 i = -R; i <= R; ++i)
	{
		if (i * i + j * j > R * R) continue;
		const uint32 G = uint32((I0 + i) * 73856093) ^ uint32((J0 + j) * 19349663);
		const float X = (I0 + i + Tire(G)) * M, Y = (J0 + j + Tire(G + 1)) * M, S = Sol(X, Y);
		const float Tache = FMath::PerlinNoise2D(FVector2D(X * 0.09, Y * 0.09)) + 0.5f * FMath::PerlinNoise2D(FVector2D(X * 0.4 + 9, Y * 0.4));
		if (S < 0.10f || Tache < 0.02f - 0.35f * Lisse(0.1f, 0.5f, S) || Tronc(X, Y) || UVCRituelSousSysteme::SansHerbe(X, Y)) continue;
		L[G % 3].Add(FTransform(FRotator(0, Tire(G + 2) * 360.f, 0), Monde(FVector(X, Y, S - 0.02)), FVector(0.7f + 0.7f * Tire(G + 3))));
	}
	for (int32 k = 0; k < 3; ++k) if (UInstancedStaticMeshComponent* C = Ism.FindRef(FString::Printf(TEXT("gazon%d"), k))) { C->ClearInstances(); C->AddInstances(L[k], false, true); }

	// feuilles mortes : partout au sec, serrées sous les chênes, couchées sur la pente
	for (TArray<FTransform>& T : L) T.Reset();
	const float Mf = 1.25f; const int32 Rf = 22;
	const int32 If = FMath::FloorToInt(Vue.X / Mf), Jf = FMath::FloorToInt(Vue.Y / Mf);
	TArray<FVector3f> Sous;
	for (const FVector3f& C : Cimes) if (FVector2D::Distance(Vue, FVector2D(C.X, C.Y)) < Rf * Mf + C.Z) Sous.Add(C);
	for (int32 j = -Rf; j <= Rf; ++j) for (int32 i = -Rf; i <= Rf; ++i)
	{
		if (i * i + j * j > Rf * Rf) continue;
		const uint32 G = uint32((If + i) * 83492791) ^ uint32((Jf + j) * 49979687);
		const float X = (If + i + Tire(G)) * Mf, Y = (Jf + j + Tire(G + 1)) * Mf, S = Sol(X, Y);
		if (S < 0.09f || UVCRituelSousSysteme::SansHerbe(X, Y)) continue;
		const bool bCime = Sous.ContainsByPredicate([&](const FVector3f& C) { return FVector2f::Distance(FVector2f(C.X, C.Y), FVector2f(X, Y)) < C.Z; });
		if (Tire(G + 4) > (bCime ? 0.95f : 0.42f)) continue;
		const float Px = (Sol(X + 0.6f, Y) - Sol(X - 0.6f, Y)) / 1.2f, Py = (Sol(X, Y + 0.6f) - Sol(X, Y - 0.6f)) / 1.2f;          // pente du plan
		const FQuat Q = FQuat::FindBetweenNormals(FVector::UpVector, FVector(-Px, Py, 1.0).GetSafeNormal()) * FQuat(FVector::UpVector, Tire(G + 2) * TWO_PI);
		L[G % 3].Add(FTransform(Q, Monde(FVector(X, Y, S + 0.004)), FVector(0.75f + 0.55f * Tire(G + 3))));
	}
	for (int32 k = 0; k < 3; ++k) if (UInstancedStaticMeshComponent* C = Ism.FindRef(FString::Printf(TEXT("litiere%d"), k))) { C->ClearInstances(); C->AddInstances(L[k], false, true); }
}

void UVCBayouSousSysteme::TickVieChoses(float Dt)
{
	// fumée : bouffées qui montent, grossissent, dérivent et s'effacent ; plus forte aux heures des repas
	if (Fumee)
	{
		const float Feu = Courbe({ { 5.f, 0.5f }, { 7.f, 1.f }, { 10.f, 0.45f }, { 12.f, 0.8f }, { 15.f, 0.35f }, { 18.5f, 1.f }, { 23.f, 0.55f } }, Heure);
		for (int32 c = 0; c < Cheminees.Num(); ++c)
			for (int32 k = 0; k < 22; ++k)
			{
				const int32 i = c * 22 + k;
				const float A = FMath::Frac(Horloge / 11.f + k / 22.f + Tire(c * 31));
				const float G = Tire(i * 7 + 1);
				const FVector P = Cheminees[c] + FVector(A * A * 3.6f + 0.25f * FMath::Sin(Horloge * 0.7f + i), A * A * 1.2f + 0.2f * FMath::Cos(Horloge * 0.6f + i * 2.f), 0.15f + A * 4.6f);
				const float R = 0.22f + 1.25f * A + 0.15f * G;
				Fumee->UpdateInstanceTransform(i, FTransform(FQuat::Identity, Monde(P), FVector(R)), true, false, true);
				Fumee->SetCustomDataValue(i, 0, Feu * 0.34f * Lisse(0.f, 0.08f, A) * (1.f - A), false);
			}
		Fumee->MarkRenderInstancesDirty();
	}
	// cloche : elle sonne le matin, à midi et au soir
	if (Cloche)
	{
		const bool bSonne = FMath::Abs(Heure - 7.f) < 0.2f || FMath::Abs(Heure - 12.f) < 0.2f || FMath::Abs(Heure - 18.f) < 0.2f;
		Branle = FMath::FInterpConstantTo(Branle, bSonne ? 1.f : 0.f, Dt, 0.22f);
		const float S = FMath::Sin(Horloge * 2.9f), Angle = 34.f * Branle * S;
		Cloche->SetRelativeRotation(FQuat(FVector::ForwardVector, FMath::DegreesToRadians(Angle)));
		if (Branle > 0.4f && FMath::Sign(S - 0.85f * FMath::Sign(S)) != BattantAvant)
		{
			BattantAvant = FMath::Sign(S - 0.85f * FMath::Sign(S));
			if (FMath::Abs(S) > 0.85f)
				if (USoundBase* B = LoadObject<USoundBase>(nullptr, TEXT("/Game/Sons/bayou_cloche_0.bayou_cloche_0"), nullptr, LOAD_NoWarn))
				{
					if (!PorteeCloche)
					{
						PorteeCloche = NewObject<USoundAttenuation>(Porteur);
						FSoundAttenuationSettings& R = PorteeCloche->Attenuation;
						R.bAttenuate = R.bSpatialize = true; R.AttenuationShapeExtents = FVector(1500.f, 0, 0); R.FalloffDistance = 45000.f; R.bAttenuateWithLPF = true; R.LPFRadiusMin = 6000.f; R.LPFRadiusMax = 40000.f;
					}
					UGameplayStatics::PlaySoundAtLocation(this, B, Monde(PivotCloche), 0.8f * Branle, 1.f, 0.f, PorteeCloche);
				}
		}
	}
}

// ------------------------------------------------------------------ lieux, écran, sons
bool UVCBayouSousSysteme::EcranVisible() const
{
	const APlayerController* C = PC.Get();
	return !C || IVue >= 0 || (C->GetViewTarget() == C->GetPawn() && !(C->PlayerCameraManager && C->PlayerCameraManager->PendingViewTarget.Target));
}

FString UVCBayouSousSysteme::Invite() const
{
	if (IVue >= 0) return FString();
	if (const UVCObjetsSousSysteme* O = GetWorld()->GetSubsystem<UVCObjetsSousSysteme>(); O && !O->Invite().IsEmpty() && !bPresBarque && !bABord) return O->Invite();
	if (Refus > 0.f) return bABord ? TEXT("Rien où poser le pied ici : approche d'un ponton ou d'une rive") : TEXT("L'eau est trop profonde : il faut la barque");
	if (bPresBarque) return TEXT("F  Monter dans la barque");
	if (bABord && FMath::Abs(BV) < 0.4f) return TEXT("Z Q S D  Conduire      Maj  Plus vite      F  Descendre");
	return FString();
}

// volume d'ensemble de l'ambiance du bayou (fonds, cris, pas, rame) : 1 = les fichiers tels quels
static TAutoConsoleVariable<float> CVarVolumeBayou(TEXT("vc.bayou.volume"), 0.45f, TEXT("Volume des sons d'ambiance du bayou (0 à 1)."));

void UVCBayouSousSysteme::TickSons(float Dt)
{
	// les fonds suivent l'heure ; les fichiers sont déjà réglés entre eux (tools/bayou_sons.py), les volumes glissent d'une valeur à l'autre
	const float Jour = Courbe({ { 6.f, 0.f }, { 7.5f, 1.f }, { 17.8f, 1.f }, { 19.f, 0.f } }, Heure);
	const float Pres = Zone.bMonde && PC.IsValid() && PC->PlayerCameraManager
		? 1.f - FMath::Clamp(float(Zone.Distance(PC->PlayerCameraManager->GetCameraLocation()) / 80.0), 0.f, 1.f) : 1.f;
	auto Volume = [&](const TCHAR* N, float V, float Ton = 1.f)
	{
		UAudioComponent* C = Boucles.FindRef(N);
		if (!C) return;
		V *= CVarVolumeBayou.GetValueOnGameThread() * Pres;
		if (V > 0.005f && !C->IsPlaying()) C->Play();
		if (C->IsPlaying()) { C->SetVolumeMultiplier(FMath::Max(0.001f, FMath::FInterpTo(C->VolumeMultiplier, V, Dt, 1.2f))); C->SetPitchMultiplier(Ton); }
	};
	Volume(TEXT("bayou_insectes_jour_0"), Courbe({ { 6.5f, 0.f }, { 9.f, 0.35f }, { 12.f, 0.85f }, { 14.f, 1.f }, { 16.5f, 0.85f }, { 18.f, 0.5f }, { 19.5f, 0.f } }, Heure));
	const UVCRituelSousSysteme* Rite = GetWorld()->GetSubsystem<UVCRituelSousSysteme>();
	const float Tais = Rite ? Rite->Silence() : 1.f;          // près des tambours, les grillons se taisent
	Volume(TEXT("bayou_insectes_nuit_0"), Tais * Courbe({ { 0.f, 0.75f }, { 5.f, 0.5f }, { 6.8f, 0.f }, { 18.f, 0.f }, { 20.f, 1.f }, { 22.f, 0.9f }, { 24.f, 0.75f } }, Heure));
	Volume(TEXT("bayou_grenouilles_0"), Tais * Courbe({ { 0.f, 0.65f }, { 4.f, 0.4f }, { 6.f, 0.3f }, { 8.f, 0.08f }, { 16.5f, 0.08f }, { 18.f, 0.5f }, { 19.5f, 1.f }, { 22.f, 0.9f }, { 24.f, 0.65f } }, Heure));
	Volume(TEXT("bayou_aube_0"), Courbe({ { 4.5f, 0.f }, { 6.2f, 1.f }, { 8.5f, 0.8f }, { 10.5f, 0.f } }, Heure));
	Volume(TEXT("bayou_eau_0"), 0.8f);
	TickPas(Dt);
	Volume(TEXT("bayou_feuillage_0"), Courbe({ { 0.f, 0.6f }, { 6.f, 0.5f }, { 10.f, 0.85f }, { 14.f, 1.f }, { 19.f, 0.75f }, { 24.f, 0.6f } }, Heure));
	const float Dist = Perso.IsValid() ? float(FVector2D::Distance(FVector2D(Plan(Perso->GetActorLocation())), BP)) : 99.f;
	Volume(TEXT("bayou_clapotis_0"), FMath::Clamp(0.25f * FMath::Abs(BV) + (bABord ? 0.3f : 0.f) + 0.8f * Remous, 0.f, 1.f));
	Volume(TEXT("bayou_moteur_0"), bABord ? 0.45f + 0.15f * FMath::Abs(BV) : 0.f, 0.72f + 0.17f * FMath::Abs(BV));

	// les cris : ceux de l'heure qu'il est, jamais deux fois le même de suite, plus serrés à l'aube qu'en plein jour
	if ((ProchainCri -= Dt) > 0.f || Pres < 0.3f) return;
	static const TCHAR* AUBE[] = { TEXT("bayou_tourterelle_0"), TEXT("bayou_cardinal_0"), TEXT("bayou_moqueur_0"), TEXT("bayou_cardinal_0"), TEXT("bayou_tourterelle_0"), TEXT("bayou_heron_0") };
	static const TCHAR* MIDI[] = { TEXT("bayou_cigale_0"), TEXT("bayou_moqueur_0"), TEXT("bayou_pic_0"), TEXT("bayou_cardinal_0"), TEXT("bayou_heron_0"), TEXT("bayou_cigale_0") };
	static const TCHAR* SOIR[] = { TEXT("bayou_tourterelle_0"), TEXT("bayou_ouaouaron_0"), TEXT("bayou_heron_0"), TEXT("bayou_plouf_0"), TEXT("bayou_moqueur_0"), TEXT("bayou_ouaouaron_1") };
	static const TCHAR* NUIT[] = { TEXT("bayou_ouaouaron_0"), TEXT("bayou_ouaouaron_1"), TEXT("bayou_chouette_0"), TEXT("bayou_plouf_0"), TEXT("bayou_ouaouaron_0"), TEXT("bayou_heron_0") };
	const bool bAube = Heure >= 5.3f && Heure < 9.5f, bMidi = Heure >= 9.5f && Heure < 17.f, bSoir = Heure >= 17.f && Heure < 20.5f;
	const TCHAR* const* Liste = bAube ? AUBE : bMidi ? MIDI : bSoir ? SOIR : NUIT;
	ProchainCri = bAube ? FMath::FRandRange(5.f, 12.f) : bMidi ? FMath::FRandRange(10.f, 22.f) : bSoir ? FMath::FRandRange(8.f, 17.f) : FMath::FRandRange(10.f, 24.f);
	static const TCHAR* Precedent = nullptr;
	const TCHAR* N = Liste[FMath::RandRange(0, 5)];
	for (int32 k = 0; k < 6 && Precedent && FCString::Strcmp(N, Precedent) == 0; ++k) N = Liste[FMath::RandRange(0, 5)];
	Precedent = N;
	// les noms finissent par _0 ou _1 : on tire une des prises qui existent (_0 à _2)
	const FString Base = FString(N).LeftChop(2);
	const FString Prise = FString::Printf(TEXT("%s_%d"), *Base, FMath::RandRange(0, 2));
	USoundBase* S = LoadObject<USoundBase>(nullptr, *FString::Printf(TEXT("/Game/Sons/%s.%s"), *Prise, *Prise), nullptr, LOAD_NoWarn);
	if (!S) S = LoadObject<USoundBase>(nullptr, *FString::Printf(TEXT("/Game/Sons/%s.%s"), N, N), nullptr, LOAD_NoWarn);
	if (S)
	{
		static TWeakObjectPtr<USoundAttenuation> At;
		if (!At.IsValid())
		{
			At = NewObject<USoundAttenuation>(Porteur); FSoundAttenuationSettings& R = At->Attenuation;
			R.bAttenuate = R.bSpatialize = true; R.AttenuationShapeExtents = FVector(900.f, 0, 0); R.FalloffDistance = 9000.f;
			R.DistanceAlgorithm = EAttenuationDistanceModel::NaturalSound; R.dBAttenuationAtMax = -30.f;
			R.bAttenuateWithLPF = true; R.LPFRadiusMin = 1500.f; R.LPFRadiusMax = 9000.f; R.LPFFrequencyAtMin = 12000.f; R.LPFFrequencyAtMax = 1500.f;
		}
		const float A = FMath::FRand() * TWO_PI, D = FMath::FRandRange(1500.f, 6000.f);
		UGameplayStatics::PlaySoundAtLocation(this, S, PC->PlayerCameraManager->GetCameraLocation() + FVector(D * FMath::Cos(A), D * FMath::Sin(A), 200), CVarVolumeBayou.GetValueOnGameThread() * FMath::FRandRange(0.65f, 0.95f), FMath::FRandRange(0.95f, 1.05f), 0.f, At.Get());
	}
}

void UVCBayouSousSysteme::TickPas(float Dt)
{
	auto Joue = [&](const TCHAR* Base, int32 Nb, const FVector& P, float V)
	{
		const FString N = FString::Printf(TEXT("%s_%d"), Base, FMath::RandRange(0, Nb - 1));
		if (USoundBase* S = LoadObject<USoundBase>(nullptr, *FString::Printf(TEXT("/Game/Sons/%s.%s"), *N, *N), nullptr, LOAD_NoWarn))
			UGameplayStatics::PlaySoundAtLocation(this, S, P, V * CVarVolumeBayou.GetValueOnGameThread(), FMath::FRandRange(0.94f, 1.06f));
	};
	ACharacter* C = Perso.Get();
	if (!C) return;
	// la rame : un coup dans l'eau de temps en temps quand la barque glisse doucement
	if (bABord && FMath::Abs(BV) > 0.15f && FMath::Abs(BV) < 1.6f && (ProchaineRame -= Dt) <= 0.f)
	{
		ProchaineRame = FMath::FRandRange(2.4f, 3.6f);
		Joue(TEXT("bayou_rame"), 3, C->GetActorLocation() - FVector(0, 0, 90), 0.6f);
	}
	const FVector P = C->GetActorLocation();
	const float D = float(FVector::Dist2D(P, DernierPas));
	DernierPas = P;
	if (bABord || !C->GetCharacterMovement()->IsMovingOnGround() || D > 200.f) { Foulee = 0.f; return; }     // saut, téléportation
	const float Vitesse = float(C->GetVelocity().Size2D());
	if (Vitesse < 30.f) return;
	if ((Foulee += D) < FMath::Clamp(55.f + 0.12f * Vitesse, 65.f, 130.f)) return;
	Foulee = 0.f;
	bool bBois = false;
	FHitResult Hit;
	FCollisionQueryParams Q; Q.AddIgnoredActor(C);
	if (GetWorld()->LineTraceSingleByChannel(Hit, P, P - FVector(0, 0, 220), ECC_Pawn, Q))
		if (const UStaticMeshComponent* M = Cast<UStaticMeshComponent>(Hit.GetComponent()); M && M->GetStaticMesh())
		{
			const FString Nom = M->GetStaticMesh()->GetName();
			for (const TCHAR* Mot : { TEXT("pont"), TEXT("passerelle"), TEXT("village_bati"), TEXT("village_decor"), TEXT("cabane"), TEXT("chapelle"), TEXT("sucrerie") })
				bBois |= Nom.Contains(Mot);
		}
	Joue(bBois ? TEXT("bayou_pas_bois") : TEXT("bayou_pas_herbe"), 6, P - FVector(0, 0, 90), 0.8f);
}

// ------------------------------------------------------------------ essai automatique : ce que le bayou ajoute aux vues communes (docs/BAYOU.md)
bool UVCBayouSousSysteme::PoserVue(const FVCVue& X)
{
	SommeMs = FVector::ZeroVector; NbMs = 0; bSauteVue = bDiag = false;
	if (X.Nom.Contains(TEXT("funerailles"))) if (auto* F = GetWorld()->GetSubsystem<UVCFuneraillesSousSysteme>()) F->Placer(X.Elan);
	Lacher();
	if (X.Nom.Contains(TEXT("envol")) || X.Nom.Contains(TEXT("dortoir"))) if (auto* E = GetWorld()->GetSubsystem<UVCEnvolSousSysteme>()) E->Reposer();
	if (X.Action.IsEmpty() || X.Action == TEXT("envol"))          // le promeneur reste où il est : près de la caméra, il ferait fuir les bêtes
	{
		if (!Cam) Cam = GetWorld()->SpawnActor<ACameraActor>();
		Cam->GetCameraComponent()->SetFieldOfView(X.Champ); Cam->GetCameraComponent()->bConstrainAspectRatio = false;
		Cam->SetActorLocationAndRotation(Monde(X.P), FRotator(X.Tangage, -X.Cap, 0));
		PC->SetViewTarget(Cam);
		return true;
	}
	PC->SetViewTarget(Perso.Get());
	PC->SetControlRotation(FRotator(-9.f, -X.Cap, 0));
	if (X.Action == TEXT("barque")) { if (X.P.Z > -1.0) { BP = FVector2D(X.P); BLacet = FMath::DegreesToRadians(X.Cap); } BV = 0.f; Embarquer(); }
	else { Perso->TeleportTo(Monde(X.P), FRotator(0, -X.Cap, 0), false, true); DernierBon = FVector::ZeroVector; Perso->LaunchCharacter(FRotator(0, -X.Cap, 0).Vector() * X.Elan, true, false); }
	return true;
}

void UVCBayouSousSysteme::SuivreVue(const FVCVue& X, float Dt)
{
	if (UVCInteractionSousSysteme* In = GetWorld()->GetSubsystem<UVCInteractionSousSysteme>())
	{
		const bool bSaut = X.Action == TEXT("saut");
		In->bMarcheEssai = bSaut || X.Action == TEXT("marche");
		if (bSaut) Perso->AddMovementInput(FRotator(0, -X.Cap, 0).Vector(), 1.f);
		if (bSaut && !bSauteVue && TVue > X.Duree - 0.1f) { bSauteVue = true; In->Sauter(); }      // saute juste avant la première image
	}
	// les premières images montrent les oiseaux posés, l'alarme part ensuite
	if (X.Action == TEXT("envol") && TPose > 1.5f) if (auto* E = GetWorld()->GetSubsystem<UVCEnvolSousSysteme>(); E && !E->EnVol()) E->Effrayer(X.P);
	if (!X.Action.IsEmpty() && X.Cote != 0.f)      // caméra de profil, qui la suit
	{
		if (!Cam) Cam = GetWorld()->SpawnActor<ACameraActor>();
		const FRotator R(0, -X.Cap, 0);
		const FVector Va = Perso->GetActorLocation(), Oeil = Va + FRotationMatrix(R).GetUnitAxis(EAxis::Y) * X.Cote * 100.f + R.Vector() * (X.Avant >= 0.f ? X.Avant * 100.f : FMath::Abs(X.Cote) * 25.f) + FVector(0, 0, 35);
		Cam->GetCameraComponent()->SetFieldOfView(X.Champ); Cam->GetCameraComponent()->bConstrainAspectRatio = false;
		Cam->SetActorLocationAndRotation(Oeil, (Va - Oeil).Rotation());
		PC->SetViewTarget(Cam);
	}
	if (!bDiag && TVue > X.Duree) { bDiag = true; if (FParse::Param(FCommandLine::Get(), TEXT("VCDiagPerso"))) DiagPerso(X); }
}

FString UVCBayouSousSysteme::Notes() const
{
	const FVector M = SommeMs / FMath::Max(1, NbMs);
	return FString::Printf(TEXT("\tbayou (barque %.2f betes %.2f insectes et herbe %.2f)\tbarque %.1f %.1f v %.2f"), M.X, M.Y, M.Z, BP.X, BP.Y, BV);
}

/** -VCDiagPerso : où sont les pièces du personnage (cheveux, visage, robe) au moment de l'image. */
void UVCBayouSousSysteme::DiagPerso(const FVCVue& X) const
{
	TArray<AActor*> Ac{ Perso.Get() };
	Perso->GetAllChildActors(Ac, true);
	for (const AActor* A : Ac)
	{
		TInlineComponentArray<USceneComponent*> Cs(A);
		for (const USceneComponent* S : Cs)
		{
			UE_LOG(LogVCBayou, Display, TEXT("diag %s %s (%s) sur %s os %s : z %.0f, bornes z %.0f +- %.0f, rel %s%s"), *X.Nom, *S->GetName(), *S->GetClass()->GetName(),
				S->GetAttachParent() ? *S->GetAttachParent()->GetName() : TEXT("-"), *S->GetAttachSocketName().ToString(), S->GetComponentLocation().Z, S->Bounds.Origin.Z, S->Bounds.BoxExtent.Z, *S->GetRelativeLocation().ToCompactString(), S->IsVisible() ? TEXT("") : TEXT(" (caché)"));
		}
		TInlineComponentArray<UPrimitiveComponent*> Ps(A);
		for (const UPrimitiveComponent* S : Ps)
		{
			if (S->GetFName() == TEXT("Hair") || S->GetFName() == TEXT("Face")) UE_LOG(LogVCBayou, Display, TEXT("diag %s boîte de %s : centre %s, demi %s"), *X.Nom, *S->GetName(), *S->Bounds.Origin.ToCompactString(), *S->Bounds.BoxExtent.ToCompactString());
		}
		TInlineComponentArray<USkeletalMeshComponent*> Ms(A);
		for (const USkeletalMeshComponent* M : Ms)
		{
			if (M->GetBoneIndex(TEXT("head")) != INDEX_NONE) UE_LOG(LogVCBayou, Display, TEXT("diag %s tête de %s : %s, LOD %d, rot %s"), *X.Nom, *M->GetName(), *M->GetBoneLocation(TEXT("head")).ToCompactString(), M->GetPredictedLODLevel(), *M->GetBoneQuaternion(TEXT("head")).Rotator().ToCompactString());
		}
	}
}
