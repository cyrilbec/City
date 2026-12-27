// Garden District praticable : voir VCGarden.h et docs/GARDEN.md.
#include "VCGarden.h"
#include "Engine/OverlapResult.h"

#include "Animation/AnimSequence.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SkyLightComponent.h"
#include "RenderTimer.h"
#include "InputKeyEventArgs.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/GameViewportClient.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "EngineUtils.h"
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
#include "RHIStats.h"
#include "DynamicRHI.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundWave.h"
#include "UnrealClient.h"
#include "VCHabillage.h"
#include "VCMeteo.h"
#include "Widgets/SLeafWidget.h"

IMPLEMENT_MODULE(FDefaultModuleImpl, VCGarden)
DEFINE_LOG_CATEGORY_STATIC(LogVCGarden, Log, All);

static TAutoConsoleVariable<float> CVarExpo(TEXT("vc.garden.expo"), 0.f, TEXT("Garden District : décalage d'exposition (IL)."));
static FAutoConsoleCommandWithWorldAndArgs CmdHeure(TEXT("vc.garden.heure"), TEXT("Garden District : règle l'heure (0 à 24)."), FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& A, UWorld* W)
{
	if (UVCGardenSousSysteme* S = W ? W->GetSubsystem<UVCGardenSousSysteme>() : nullptr; S && A.Num()) S->ReglerHeure(FCString::Atof(*A[0]));
}));

namespace
{
	float Courbe(std::initializer_list<FVector2f> K, float H)
	{
		const FVector2f* A = K.end() - 1; float HA = A->X - 24.f;
		for (const FVector2f& B : K)
		{
			if (H <= B.X) return FMath::Lerp(A->Y, B.Y, FMath::SmoothStep(0.f, 1.f, (H - HA) / FMath::Max(0.01f, B.X - HA)));
			A = &B; HA = B.X;
		}
		return FMath::Lerp(A->Y, K.begin()->Y, FMath::SmoothStep(0.f, 1.f, (H - HA) / FMath::Max(0.01f, K.begin()->X + 24.f - HA)));
	}
	TSharedPtr<FJsonObject> Json(const FString& F)
	{
		FString S; TSharedPtr<FJsonObject> O;
		if (FFileHelper::LoadFileToString(S, *F)) FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(S), O);
		return O;
	}
	using FVals = TArray<TSharedPtr<FJsonValue>>;
	TArray<double> Nombres(const TSharedPtr<FJsonValue>& V) { TArray<double> R; for (const auto& Q : V->AsArray()) R.Add(Q->AsNumber()); return R; }
	FVector V3(const FVals& A) { return FVector(A[0]->AsNumber(), A[1]->AsNumber(), A.Num() > 2 ? A[2]->AsNumber() : 0.0); }
	const FVals& Liste(const FJsonObject& O, const TCHAR* N)
	{
		static const FVals Vide;
		const FVals* A;
		return O.TryGetArrayField(N, A) ? *A : Vide;
	}
	FString Texte(const FJsonObject& O, const TCHAR* N) { FString S; O.TryGetStringField(N, S); return S; }
	double Nombre(const FJsonObject& O, const TCHAR* N, double D = 0.0) { O.TryGetNumberField(N, D); return D; }
	template <class T> T* Actif(const FString& Chemin) { return LoadObject<T>(nullptr, *Chemin, nullptr, LOAD_NoWarn | LOAD_Quiet); }
	FString Ressource(const FString& Nom)          // « gd_xxx » ou chemin complet /Game/...
	{
		if (Nom.StartsWith(TEXT("/Game/"))) { FString Court = FPaths::GetBaseFilename(Nom); return Nom + TEXT(".") + Court; }
		return FString::Printf(TEXT("/Game/Bayou/Maillages/SM_%s.SM_%s"), *Nom, *Nom);
	}
	/** Lacet Unreal d'un modèle qui regarde +Y pour un cap du plan (radians, 0 vers l'est). */
	float Regarde(double CapPlan) { return float(-FMath::RadiansToDegrees(CapPlan) - 90.0); }

	class SVCGardenEcran : public SLeafWidget
	{
	public:
		SLATE_BEGIN_ARGS(SVCGardenEcran) {}
		SLATE_END_ARGS()
		void Construct(const FArguments&, UVCGardenSousSysteme* S) { Moi = S; SetVisibility(EVisibility::HitTestInvisible); FVCHabillage::Obtenir().Charger(); }
		virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(1920, 1080); }
		virtual bool ComputeVolatility() const override { return true; }
		virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&, FSlateWindowElementList& L, int32 C, const FWidgetStyle&, bool) const override
		{
			const UVCGardenSousSysteme* S = Moi.Get();
			if (!S) return C;
			if (const float A = S->TitreAlpha(); A > 0.01f)
			{
				FVCToile T(G, L, C, A);
				const float X = T.Largeur() * 0.5f;
				T.Texte(S->Titre, X + 2, 212, 52, FLinearColor(0, 0, 0, 0.75f), 0.5f); T.Suivante();
				T.Texte(S->Titre, X, 210, 52, VCCouleur::Creme, 0.5f);
				T.Texte(S->SousTitre, X + 1.5f, 285.5f, 24, FLinearColor(0, 0, 0, 0.8f), 0.5f, true); T.Suivante();
				T.Texte(S->SousTitre, X, 284, 24, VCCouleur::Creme, 0.5f, true);
			}
			if (const FString I = S->Invite(); !I.IsEmpty())
			{
				FVCToile T(G, L, C, 1.f);
				T.Texte(I, T.Largeur() * 0.5f + 1.5f, 931.5f, 25, FLinearColor(0, 0, 0, 0.85f), 0.5f); T.Suivante();
				T.Texte(I, T.Largeur() * 0.5f, 930, 25, VCCouleur::Creme, 0.5f);
			}
			return C + 4;
		}
		TWeakObjectPtr<UVCGardenSousSysteme> Moi;
	};
}

AVCGardenPorteur::AVCGardenPorteur()
{
	PrimaryActorTick.bCanEverTick = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Racine"));
	RootComponent->SetMobility(EComponentMobility::Movable);
}

bool UVCGardenSousSysteme::ShouldCreateSubsystem(UObject* Outer) const
{
	FVCZone Z;
	return VCZones::Ici(Cast<UWorld>(Outer), TEXT("garden"), TEXT("L_GardenDistrict"), Z);
}

TStatId UVCGardenSousSysteme::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UVCGardenSousSysteme, STATGROUP_Tickables); }

// ------------------------------------------------------------------ briques
UStaticMeshComponent* UVCGardenSousSysteme::Piece(const FString& Nom, USceneComponent* Parent, const FTransform& T)
{
	UStaticMesh* M = Actif<UStaticMesh>(Ressource(Nom));
	if (!M) { UE_LOG(LogVCGarden, Warning, TEXT("maillage absent : %s"), *Nom); return nullptr; }
	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(Parent->GetOwner(), NAME_None, RF_Transient);
	C->SetMobility(EComponentMobility::Movable);
	C->SetStaticMesh(M);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetGenerateOverlapEvents(false);
	C->SetCanEverAffectNavigation(false);
	C->SetupAttachment(Parent);
	C->SetRelativeTransform(T);
	C->RegisterComponent();
	return C;
}

UBoxComponent* UVCGardenSousSysteme::Boite(const TArray<double>& Q, AActor* A)
{
	// Q : centre, demi-tailles, lacet et tangage (repère du plan ou de la voiture, m et radians)
	UBoxComponent* B = NewObject<UBoxComponent>(A, NAME_None, RF_Transient);
	B->SetMobility(EComponentMobility::Movable);
	B->InitBoxExtent(FVector(Q[3], Q[4], Q[5]) * 100.0);
	B->SetCollisionProfileName(TEXT("BlockAll"));
	B->SetGenerateOverlapEvents(false);
	B->SetCanEverAffectNavigation(false);
	B->CanCharacterStepUpOn = ECB_Yes;
	B->SetupAttachment(A->GetRootComponent());
	B->SetRelativeLocationAndRotation(Ue(Q[0], Q[1], Q[2]), FRotator(FMath::RadiansToDegrees(Q.Num() > 7 ? Q[7] : 0.0), -FMath::RadiansToDegrees(Q.Num() > 6 ? Q[6] : 0.0), 0));
	B->RegisterComponent();
	return B;
}

UAnimSequence* UVCGardenSousSysteme::Clip(const FString& Sexe, const FString& Nom) const
{
	const FString N = FString::Printf(TEXT("A_%s_%s"), *Sexe, *Nom);
	return Actif<UAnimSequence>(FString::Printf(TEXT("/Game/Passants/Animations/%s/%s.%s"), *Sexe, *N, *N));
}

void UVCGardenSousSysteme::Jouer(USkeletalMeshComponent* C, UAnimSequence* A, float Depart) const
{
	if (!C || !A) return;
	C->PlayAnimation(A, true);
	C->SetPosition(Depart >= 0.f ? Depart : FMath::FRand() * A->GetPlayLength(), false);
}

USkeletalMeshComponent* UVCGardenSousSysteme::Gens(const FString& Nom, USceneComponent* Parent, const FVector& P, float Lacet)
{
	USkeletalMesh* M = Actif<USkeletalMesh>(FString::Printf(TEXT("/Game/Passants/Personnages/%s/SKM_%s_v0.SKM_%s_v0"), *Nom, *Nom, *Nom));
	if (!M) { UE_LOG(LogVCGarden, Warning, TEXT("personnage absent : %s"), *Nom); return nullptr; }
	USkeletalMeshComponent* C = NewObject<USkeletalMeshComponent>(Parent->GetOwner(), NAME_None, RF_Transient);
	C->SetMobility(EComponentMobility::Movable);
	C->SetSkeletalMeshAsset(M);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetGenerateOverlapEvents(false);
	C->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	C->bEnableUpdateRateOptimizations = true;
	C->LDMaxDrawDistance = 9000.f;
	C->SetupAttachment(Parent);
	C->SetRelativeLocationAndRotation(P, FRotator(0, Lacet, 0));
	C->RegisterComponent();
	for (int32 i = 0; i < 9; ++i) C->SetCustomPrimitiveDataFloat(i, 1.f);          // teintes d'origine
	return C;
}

USkeletalMeshComponent* UVCGardenSousSysteme::Animal(const FString& E, const FString& Robe, const FVector& P, float Lacet)
{
	USkeletalMesh* M = Actif<USkeletalMesh>(FString::Printf(TEXT("/Game/Animaux/%s/SK_%s.SK_%s"), *E, *E, *E));
	if (!M) return nullptr;
	USkeletalMeshComponent* C = NewObject<USkeletalMeshComponent>(Porteur, NAME_None, RF_Transient);
	C->SetMobility(EComponentMobility::Movable);
	C->SetSkeletalMeshAsset(M);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	C->LDMaxDrawDistance = 6000.f;
	C->SetupAttachment(Porteur->GetRootComponent());
	C->SetRelativeLocationAndRotation(P, FRotator(0, Lacet, 0));
	C->RegisterComponent();
	const FString N = FString::Printf(TEXT("MI_%s_%s"), *E, *Robe);
	if (UMaterialInterface* Mi = Actif<UMaterialInterface>(FString::Printf(TEXT("/Game/Animaux/Materiaux/%s.%s"), *N, *N))) C->SetMaterial(0, Mi);
	return C;
}

UAudioComponent* UVCGardenSousSysteme::Son(const FString& Nom, const FVector& P, float Volume, float Rayon, float Portee, USceneComponent* Parent)
{
	USoundBase* S = Actif<USoundBase>(FString::Printf(TEXT("/Game/Sons/%s.%s"), *Nom, *Nom));
	if (!S) { UE_LOG(LogVCGarden, Warning, TEXT("son absent : %s"), *Nom); return nullptr; }
	if (USoundWave* W = Cast<USoundWave>(S)) W->bLooping = true;          // en mémoire seulement
	USceneComponent* R = Parent ? Parent : Porteur->GetRootComponent();
	UAudioComponent* C = NewObject<UAudioComponent>(R->GetOwner(), NAME_None, RF_Transient);
	C->SetSound(S);
	C->SetupAttachment(R);
	C->SetRelativeLocation(P);
	C->SetVolumeMultiplier(Volume);
	C->bAllowSpatialization = true;
	C->bOverrideAttenuation = true;
	FSoundAttenuationSettings& A = C->AttenuationOverrides;
	A.bAttenuate = A.bSpatialize = true; A.AttenuationShapeExtents = FVector(Rayon * 100.f, 0, 0); A.FalloffDistance = Portee * 100.f;
	C->bAutoActivate = false;
	C->RegisterComponent();
	C->Play();
	return C;
}

void UVCGardenSousSysteme::Sonner(const TCHAR* Nom, const FVector& P, float Volume, float Portee)
{
	USoundBase* S = Actif<USoundBase>(FString::Printf(TEXT("/Game/Sons/%s.%s"), Nom, Nom));
	if (!S) return;
	USoundAttenuation* At = NewObject<USoundAttenuation>(Porteur);
	FSoundAttenuationSettings& R = At->Attenuation;
	R.bAttenuate = R.bSpatialize = true; R.AttenuationShapeExtents = FVector(300.f, 0, 0); R.FalloffDistance = Portee * 100.f;
	UGameplayStatics::PlaySoundAtLocation(this, S, P, Volume, FMath::FRandRange(0.95f, 1.05f), 0.f, At);
}

// ------------------------------------------------------------------ le décor
void UVCGardenSousSysteme::PoserDecor(const FJsonObject& O)
{
	// grande carte seulement : « degage » (capsules x0, y0, x1, y1, rayon) ôte les arbres du quartier tombés sur la route et les chemins
	// neufs ; « copies_monde » et « boites_monde » ajoutent les bords du quartier (tools/gd_bords.py)
	TArray<TArray<double>> Degage;
	if (Zone.bMonde) for (const auto& V : Liste(O, TEXT("degage"))) Degage.Add(Nombres(V));
	auto Degagee = [&Degage](const TArray<double>& Q)
	{
		const FVector2D P(Q[0], Q[1]);
		for (const TArray<double>& D : Degage)
			if (FVector2D::DistSquared(P, FMath::ClosestPointOnSegment2D(P, FVector2D(D[0], D[1]), FVector2D(D[2], D[3]))) < D[4] * D[4]) return true;
		return false;
	};
	TMap<FString, TArray<TSharedPtr<FJsonValue>>> Toutes;
	auto Ajoute = [&](const TCHAR* Cle)
	{
		const TSharedPtr<FJsonObject>* Copies;
		if (!O.TryGetObjectField(Cle, Copies)) return;
		for (const auto& Paire : (*Copies)->Values)
		{
			const FString Nom(*Paire.Key);
			const bool bDegageable = FCString::Strcmp(Cle, TEXT("copies")) == 0 && (Nom.Contains(TEXT("chene")) || Nom.Contains(TEXT("cypres")));
			for (const auto& V : Paire.Value->AsArray())
				if (!(bDegageable && Degagee(Nombres(V)))) Toutes.FindOrAdd(Nom).Add(V);
		}
	};
	Ajoute(TEXT("copies"));
	if (Zone.bMonde) Ajoute(TEXT("copies_monde"));
	for (const auto& Paire : Toutes)
	{
		const FString& Nom = Paire.Key;
		// « _loin » : décor de la seule carte du quartier (dans la grande carte, au-delà de l'emprise, c'est le terrain de la carte)
		if (Zone.bMonde && Nom.EndsWith(TEXT("_loin"))) continue;
		UStaticMesh* M = Actif<UStaticMesh>(Ressource(Nom));
		if (!M) { UE_LOG(LogVCGarden, Warning, TEXT("maillage absent : %s"), *Nom); continue; }
		if (Nom == TEXT("gd_m_ceiling_fan"))          // ils tournent : composants à part
		{
			for (const auto& V : Paire.Value)
			{
				const TArray<double> Q = Nombres(V);
				if (UStaticMeshComponent* C = Piece(Nom, Porteur->GetRootComponent(), FTransform(FRotator(0, -FMath::RadiansToDegrees(Q[3]), 0), Ue(Q[0], Q[1], Q[2])))) { C->LDMaxDrawDistance = 6000.f; C->MarkRenderStateDirty(); Ventilos.Add(C); }
			}
			continue;
		}
		UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(Porteur, NAME_None, RF_Transient);
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(M);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetGenerateOverlapEvents(false);
		C->SetCanEverAffectNavigation(false);
		C->ShadowCacheInvalidationBehavior = EShadowCacheInvalidationBehavior::Static;
		const bool bMeuble = Nom.StartsWith(TEXT("gd_m_")), bDedans = Nom.StartsWith(TEXT("gd_int_")) || Nom.StartsWith(TEXT("gd_meub_"));
		const bool bArbre = Nom.Contains(TEXT("chene")) || Nom.Contains(TEXT("cypres"));
		if (bArbre) C->WorldPositionOffsetDisableDistance = 6000;
		if (Nom.Contains(TEXT("cypres"))) { C->bCastDynamicShadow = C->CastShadow = false; }
		// les intérieurs et les meubles ne sont dessinés que de près
		if (bMeuble) C->SetCullDistances(3800, 4500);
		else if (bDedans) C->SetCullDistances(6000, 7000);
		if (Nom.StartsWith(TEXT("gazon"))) { C->SetCullDistances(2200, 3200); C->bCastDynamicShadow = C->CastShadow = false; C->bAffectDistanceFieldLighting = false; C->bVisibleInRayTracing = false; }
		C->SetupAttachment(Porteur->GetRootComponent());
		C->RegisterComponent();
		TArray<FTransform> T;
		for (const auto& V : Paire.Value)
		{
			const TArray<double> Q = Nombres(V);
			T.Add(FTransform(FRotator(0, -FMath::RadiansToDegrees(Q[3]), 0), Ue(Q[0], Q[1], Q[2]), FVector(Q.Num() > 4 ? Q[4] : 1.0)));
		}
		C->AddInstances(T, false, false);
		Ism.Add(Nom, C);
	}
	// dans la grande carte, pas de mur en travers de l'avenue : la route y arrive aux deux bouts
	TSet<int32> Hors;
	if (Zone.bMonde) for (const auto& V : Liste(O, TEXT("boites_hors_monde"))) Hors.Add(int32(V->AsNumber()));
	int32 Rang = 0;
	for (const auto& V : Liste(O, TEXT("boites"))) if (!Hors.Contains(Rang++)) Boite(Nombres(V), Porteur);
	if (Zone.bMonde) for (const auto& V : Liste(O, TEXT("boites_monde"))) Boite(Nombres(V), Porteur);
	for (const auto& V : Liste(O, TEXT("lampes")))
	{
		const auto Q = V->AsObject();
		const FVector P = V3(Q->GetArrayField(TEXT("p")));
		const FString Genre = Texte(*Q, TEXT("n"));
		FLampe I; I.W = float(Nombre(*Q, TEXT("w"), 10.0)); I.Genre = Genre == TEXT("int") ? 2 : Genre == TEXT("galerie") ? 1 : 0;
		UPointLightComponent* L = NewObject<UPointLightComponent>(Porteur, NAME_None, RF_Transient);
		L->SetMobility(EComponentMobility::Movable);
		L->SetupAttachment(Porteur->GetRootComponent());
		L->SetRelativeLocation(Ue(P.X, P.Y, P.Z));
		L->IntensityUnits = ELightUnits::Candelas; L->Intensity = 0.f; L->bUseTemperature = true;
		L->Temperature = I.Genre == 2 ? 2900.f : 2200.f;
		L->AttenuationRadius = I.Genre == 2 ? 750.f : I.Genre == 1 ? 1100.f : 1900.f;
		L->SourceRadius = I.Genre == 2 ? 8.f : 6.f;
		L->MaxDrawDistance = I.Genre == 2 ? 3200.f : 12000.f; L->MaxDistanceFadeRange = 600.f;
		L->CastShadows = true;
		L->bAllowMegaLights = true;
		L->RegisterComponent();
		Lampes.Add(L); LampesInfo.Add(I);
	}
	for (const auto& V : Liste(O, TEXT("portes")))
	{
		const auto Q = V->AsObject();
		FPorte P; P.P = V3(Q->GetArrayField(TEXT("p")));
		if (UStaticMeshComponent* C = Piece(Texte(*Q, TEXT("maille")), Porteur->GetRootComponent(), FTransform(Ue(P.P.X, P.P.Y, P.P.Z))))
		{
			// vantail solide une fois ouvert (l'ouverture se fait avant qu'on l'atteigne, il ne coince donc personne)
			const FBox Bo = C->GetStaticMesh()->GetBoundingBox();
			UBoxComponent* Bx = NewObject<UBoxComponent>(Porteur, NAME_None, RF_Transient);
			Bx->SetMobility(EComponentMobility::Movable);
			Bx->InitBoxExtent(FVector(Bo.GetExtent().X, 4.0, Bo.GetExtent().Z));
			Bx->SetCollisionProfileName(TEXT("BlockAll"));
			Bx->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Bx->SetupAttachment(C);
			Bx->SetRelativeLocation(FVector(Bo.GetCenter().X, 0.0, Bo.GetCenter().Z));
			Bx->RegisterComponent();
			Battants.Add(C); Portes.Add(P);
		}
	}
	for (const auto& V : Liste(O, TEXT("maisons")))
	{
		const auto Q = V->AsObject();
		const FVector A = V3(Q->GetArrayField(TEXT("min"))), B = V3(Q->GetArrayField(TEXT("max")));
		Maisons.Add(FBox(A, B));
	}
	for (const auto& V : Liste(O, TEXT("lieux")))
	{
		if (bLieuxLus) break;          // gardés d'une pose à l'autre : ce qui est découvert le reste
		const auto Q = V->AsObject();
		const FVector P = V3(Q->GetArrayField(TEXT("p")));
		Lieux.Add({ Texte(*Q, TEXT("nom")), Texte(*Q, TEXT("texte")), FVector2D(P.X, P.Y) });
	}
	bLieuxLus = true;
}

// ------------------------------------------------------------------ le tramway
void UVCGardenSousSysteme::PoserTram(const FJsonObject& O)
{
	const TSharedPtr<FJsonObject>* T;
	if (!O.TryGetObjectField(TEXT("tram"), T)) return;
	BoutX = Nombre(**T, TEXT("x"), 96.0);
	for (const auto& V : Liste(**T, TEXT("arrets"))) Arrets.Add(float(V->AsNumber()));
	for (const auto& V : Liste(**T, TEXT("sieges"))) Sieges.Add(V3(V->AsArray()));
	const FVals& Voies = Liste(**T, TEXT("voies"));
	const FVector PP = V3((*T)->GetArrayField(TEXT("perche")));
	for (int32 k = 0; k < Voies.Num(); ++k)
	{
		FVCGardenTram Q;
		Q.Y = Voies[k]->AsNumber();
		Q.Sens = k ? -1 : 1;
		Q.X = k ? 38.0 : -44.0;
		FActorSpawnParameters SP; SP.ObjectFlags |= RF_Transient;
		Q.Acteur = GetWorld()->SpawnActor<AVCGardenPorteur>(SP);
		USceneComponent* R = Q.Acteur->GetRootComponent();
		Q.Acteur->SetActorLocationAndRotation(Monde(Q.X, Q.Y, 0), Zone.Tourner(FRotator::ZeroRotator));
		for (const TCHAR* N : { TEXT("gd_tram"), TEXT("gd_tram_int"), TEXT("gd_tram_vitres__verre") }) Piece(N, R);
		Q.PercheA = Piece(TEXT("gd_tram_perche"), R, FTransform(Ue(PP.X, PP.Y, PP.Z)));
		Q.PercheB = Piece(TEXT("gd_tram_perche"), R, FTransform(Ue(-PP.X, PP.Y, PP.Z)));
		for (const auto& V : Liste(**T, TEXT("boites"))) Boite(Nombres(V), Q.Acteur);
		for (float X : { -4.2f, 0.f, 4.2f })
		{
			UPointLightComponent* L = NewObject<UPointLightComponent>(Q.Acteur, NAME_None, RF_Transient);
			L->SetMobility(EComponentMobility::Movable); L->SetupAttachment(R); L->SetRelativeLocation(FVector(X * 100.f, 0, 320));
			L->IntensityUnits = ELightUnits::Candelas; L->Intensity = 3.f; L->bUseTemperature = true; L->Temperature = 3800.f; L->AttenuationRadius = 420.f; L->CastShadows = false; L->MaxDrawDistance = 6000.f;
			L->RegisterComponent();
		}
		Q.Roule = Son(TEXT("tramway_passage_0"), FVector(0, 0, 100), 0.001f, 4.f, 45.f, R);
		Trams.Add(Q);
	}
}

void UVCGardenSousSysteme::TickTram(float Dt)
{
	const FVector J = Perso.IsValid() ? Plan(Perso->GetActorLocation()) : FVector(1e6, 1e6, 0);
	ABord = INDEX_NONE;
	for (int32 k = 0; k < Trams.Num(); ++k)
	{
		FVCGardenTram& T = Trams[k];
		if (Assis >= 0 && Assis / 100 == k) ABord = k;
		else if (FMath::Abs(J.X - T.X) < 6.9 && FMath::Abs(J.Y - T.Y) < 1.45 && J.Z > 1.2 && J.Z < 3.4) ABord = k;
		const float Avant = float(J.X - T.X) * T.Sens;
		const bool bGene = ABord != k && FMath::Abs(J.Y - T.Y) < 1.7 && J.Z < 2.6 && Avant > 6.f && Avant < 22.f;
		if (IVue >= 0 && Vues[IVue].Action.StartsWith(TEXT("tramfige"))) { /* immobile pour la photo */ }
		else if (T.Attente > 0.f)
		{
			T.Attente -= Dt;
			if (T.Attente <= 0.f) Sonner(TEXT("tramway_cloche_0"), T.Acteur->GetActorLocation() + FVector(0, 0, 250), 1.f, 70.f);
		}
		else
		{
			// prochain point d'arrêt devant : arrêts puis bout de ligne
			float Reste = float(BoutX - T.X * T.Sens);
			int32 Vise = INDEX_NONE;
			for (int32 i = 0; i < Arrets.Num(); ++i)
			{
				const float D = float((Arrets[i] - T.X) * T.Sens);
				if (i != T.Arret && D > -0.3f && D < Reste) { Reste = D; Vise = i; }
			}
			float Vmax = FMath::Min(VitesseTram, FMath::Sqrt(FMath::Max(0.f, 1.6f * Reste) + 0.02f));
			if (bGene) Vmax = FMath::Min(Vmax, FMath::Sqrt(FMath::Max(0.f, 2.4f * (Avant - 10.f))));
			T.V = T.V < Vmax ? FMath::Min(Vmax, T.V + 0.8f * Dt) : FMath::Max(Vmax, T.V - 3.f * Dt);
			T.X += T.V * Dt * T.Sens;
			if ((T.Sonne -= Dt) < 0.f && bGene) { T.Sonne = 2.5f; Sonner(TEXT("tramway_cloche_0"), T.Acteur->GetActorLocation() + FVector(0, 0, 250), 1.f, 70.f); }
			if (Reste < 0.12f && !bGene)
			{
				T.V = 0.f; T.Attente = 9.f; T.Arret = Vise;
				if (Vise == INDEX_NONE) { T.Sens = -T.Sens; T.Attente = 12.f; }
			}
		}
		T.Acteur->SetActorLocation(Monde(T.X, T.Y, 0));
		// la perche traîne derrière : celle de l'arrière monte au fil, l'autre est rabattue
		for (int32 s = 0; s < 2; ++s)
		{
			UStaticMeshComponent* P = s ? T.PercheB : T.PercheA;
			if (!P) continue;
			const bool bLevee = (s ? -1 : 1) == -T.Sens;
			P->SetRelativeRotation(bLevee ? FRotator(0, T.Sens > 0 ? 180.f : 0.f, 0) : FRotator(-17.f, s ? 0.f : 180.f, 0));
		}
		if (T.Roule) { T.Roule->SetVolumeMultiplier(FMath::Clamp(T.V / 6.f, 0.001f, 1.f) * 0.9f); T.Roule->SetPitchMultiplier(0.8f + 0.05f * T.V); }
	}
	if (ABord >= 0 && Camera && Assis >= 0) { /* la caméra est attachée à la voiture */ }
}

void UVCGardenSousSysteme::Ceder(bool bCaleche, bool bBal)
{
	if (bCaleche != bFeteCaleche && Vehicules.Num() && Vehicules[0].Acteur)
	{
		Vehicules[0].Acteur->SetActorHiddenInGame(bCaleche);
		if (Vehicules[0].Son) { if (bCaleche) Vehicules[0].Son->Stop(); else Vehicules[0].Son->Play(); }
		bFeteCaleche = bCaleche;
	}
	if (!bBal && !bFeteBal) return;
	bFeteBal = bBal;
	for (const FVCGardenMarcheur& M : Marcheurs)          // ceux qui passeraient au travers des danseurs s'effacent le temps de la traversée
	{
		const bool bDans = bBal && FMath::Abs(M.P.X) < 11.0 && M.P.Y > -7.0 && M.P.Y < 0.0;
		for (USceneComponent* Q : { static_cast<USceneComponent*>(M.Corps.Get()), static_cast<USceneComponent*>(M.Chien.Get()), static_cast<USceneComponent*>(M.Laisse.Get()) })
			if (Q) Q->SetVisibility(!bDans);
	}
}

FString UVCGardenSousSysteme::Invite() const { return IVue >= 0 ? FString() : InviteF; }

void UVCGardenSousSysteme::Asseoir(int32 Tram, int32 Siege)
{
	if (!Perso.IsValid() || !Trams.IsValidIndex(Tram) || !Sieges.IsValidIndex(Siege)) return;
	const FVCGardenTram& T = Trams[Tram];
	if (!Camera) Camera = GetWorld()->SpawnActor<ACameraActor>();
	Camera->GetCameraComponent()->SetFieldOfView(82.f);
	Camera->GetCameraComponent()->bConstrainAspectRatio = false;
	Camera->AttachToActor(T.Acteur, FAttachmentTransformRules::KeepRelativeTransform);
	Camera->SetActorRelativeLocation(Ue(Sieges[Siege].X + (T.Sens > 0 ? 0.44 : -0.04), Sieges[Siege].Y, Sieges[Siege].Z + 0.80));          // devant son propre dossier
	Perso->GetCharacterMovement()->DisableMovement();
	Perso->SetActorHiddenInGame(true);
	TArray<AActor*> Enfants; Perso->GetAttachedActors(Enfants, true, true);
	for (AActor* E : Enfants) E->SetActorHiddenInGame(true);
	Perso->SetActorEnableCollision(false);
	Perso->AttachToActor(T.Acteur, FAttachmentTransformRules::KeepWorldTransform);
	Perso->SetActorRelativeLocation(Ue(Sieges[Siege].X, 0, 1.9));
	Assis = Tram * 100 + Siege;
	if (PC.IsValid())
	{
		PC->SetControlRotation(FRotator(-4.f, Zone.Lacet(T.Sens > 0 ? 0.f : 180.f), 0));
		PC->SetViewTargetWithBlend(Camera, 0.4f);
	}
}

void UVCGardenSousSysteme::Lever()
{
	if (Assis < 0 || !Perso.IsValid()) return;
	const FVCGardenTram& T = Trams[Assis / 100];
	const FVector S = Sieges[Assis % 100];
	Perso->DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
	Perso->SetActorHiddenInGame(false);
	TArray<AActor*> Enfants; Perso->GetAttachedActors(Enfants, true, true);
	for (AActor* E : Enfants) E->SetActorHiddenInGame(false);
	Perso->SetActorEnableCollision(true);
	Perso->TeleportTo(Monde(T.X + S.X, T.Y, 0.92 + 0.95), Perso->GetActorRotation(), false, true);
	Perso->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
	Assis = INDEX_NONE;
	if (PC.IsValid()) PC->SetViewTargetWithBlend(Perso.Get(), 0.3f);
}

void UVCGardenSousSysteme::Actionner()
{
	InviteF.Reset();
	if (!Perso.IsValid() || !PC.IsValid()) return;
	const bool bF = PC->WasInputKeyJustPressed(EKeys::F) || PC->WasInputKeyJustPressed(EKeys::Gamepad_FaceButton_Left);
	if (Assis >= 0)
	{
		if (Camera) Camera->SetActorRotation(PC->GetControlRotation());
		InviteF = TEXT("F  Se lever");
		if (bF) Lever();
		return;
	}
	const FVector J = Plan(Perso->GetActorLocation());
	if (ABord >= 0)
	{
		const FVCGardenTram& T = Trams[ABord];
		int32 Mieux = INDEX_NONE; double D = 3.0;
		for (int32 i = 0; i < Sieges.Num(); ++i)
		{
			const double Q = FVector2D::Distance(FVector2D(T.X + Sieges[i].X, T.Y + Sieges[i].Y), FVector2D(J));
			if (Q < D) { D = Q; Mieux = i; }
		}
		InviteF = Mieux >= 0 ? TEXT("F  S'asseoir") : TEXT("En voiture");
		if (bF && Mieux >= 0) Asseoir(ABord, Mieux);
		return;
	}
	for (int32 k = 0; k < Trams.Num(); ++k)
	{
		const FVCGardenTram& T = Trams[k];
		if (T.V < 0.3f && FMath::Abs(J.X - T.X) < 8.0 && FMath::Abs(J.Y - T.Y) < 3.0 && J.Z < 2.0)
		{
			InviteF = TEXT("F  Monter dans le tramway");
			if (bF)
			{
				const double Bout = J.X > T.X ? 6.0 : -6.0;
				Perso->TeleportTo(Monde(T.X + Bout, T.Y, 0.92 + 0.95), FRotator(0, Zone.Lacet(Bout > 0 ? 180.f : 0.f), 0), false, true);
				PC->SetControlRotation(FRotator(-8.f, Zone.Lacet(Bout > 0 ? 180.f : 0.f), 0));
				Sonner(TEXT("tramway_cloche_0"), T.Acteur->GetActorLocation() + FVector(0, 0, 250), 0.6f, 30.f);
			}
			return;
		}
	}
}

// ------------------------------------------------------------------ les portes
void UVCGardenSousSysteme::TickPortes(float Dt)
{
	const FVector J = Perso.IsValid() ? Plan(Perso->GetActorLocation()) : FVector(1e6, 1e6, 0);
	for (int32 i = 0; i < Portes.Num(); ++i)
	{
		FPorte& P = Portes[i];
		const bool bPres = FVector2D::Distance(FVector2D(P.P.X + 0.6, P.P.Y), FVector2D(J)) < 2.4 && FMath::Abs(J.Z - P.P.Z - 0.9) < 1.6;
		if (bPres != P.bOuverte) { P.bOuverte = bPres; Sonner(bPres ? TEXT("porte_bois_0") : TEXT("porte_bois_1"), Monde(P.P.X + 0.6, P.P.Y, P.P.Z + 1.2), 0.7f, 18.f); }
		const float Avant = P.T;
		P.T = FMath::FInterpConstantTo(P.T, bPres ? 1.f : 0.f, Dt, 1.4f);
		if (P.T != Avant)
		{
			// à angle droit, pas plus : au-delà, le battant et son bouton barraient le pied de l'escalier et traversaient le promeneur
			Battants[i]->SetRelativeRotation(FRotator(0, -89.f * FMath::SmoothStep(0.f, 1.f, P.T), 0));
			for (USceneComponent* E : Battants[i]->GetAttachChildren())
				if (UBoxComponent* Bx = Cast<UBoxComponent>(E)) Bx->SetCollisionEnabled(P.T > 0.99f ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
		}
	}
}

// ------------------------------------------------------------------ la vie
// Os Rocketbox : « Bip01 Pelvis », écrit « Bip01-Pelvis » ou « Bip01_Pelvis » selon l'import.
static FName OsDe(const USkinnedMeshComponent* M, const TCHAR* Nom)
{
	for (const TCHAR* Sep : { TEXT(" "), TEXT("-"), TEXT("_") })
	{
		const FName N(*FString(Nom).Replace(TEXT(" "), Sep));
		if (M && M->GetBoneIndex(N) != INDEX_NONE) return N;
	}
	return FName(Nom);
}

void UVCGardenSousSysteme::PoserCycliste(AActor* Velo, const FString& Nom)
{
	USkeletalMesh* M = Actif<USkeletalMesh>(FString::Printf(TEXT("/Game/Passants/Personnages/%s/SKM_%s_v0.SKM_%s_v0"), *Nom, *Nom, *Nom));
	if (!M) return;
	UPoseableMeshComponent* P = NewObject<UPoseableMeshComponent>(Velo, NAME_None, RF_Transient);
	P->SetMobility(EComponentMobility::Movable);
	P->SetSkinnedAssetAndUpdate(M);
	P->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	P->SetupAttachment(Velo->GetRootComponent());
	P->RegisterComponent();
	for (int32 i = 0; i < 9; ++i) P->SetCustomPrimitiveDataFloat(i, 1.f);
	auto Ou = [&](const TCHAR* B) { return P->GetBoneLocationByName(OsDe(P, B), EBoneSpaces::ComponentSpace); };
	auto Tourner = [&](const TCHAR* B, const FQuat& Q)
	{
		const FQuat R = P->GetBoneRotationByName(OsDe(P, B), EBoneSpaces::ComponentSpace).Quaternion();
		P->SetBoneRotationByName(OsDe(P, B), (Q * R).Rotator(), EBoneSpaces::ComponentSpace);
		P->RefreshBoneTransforms();
	};
	P->RefreshBoneTransforms();
	// selle : bassin posé dessus, buste penché vers le guidon (+Y)
	const FVector Selle(0, -28, 104);
	P->SetRelativeLocation(Selle - Ou(TEXT("Bip01 Pelvis")));
	const FVector Decal = P->GetRelativeLocation();
	Tourner(TEXT("Bip01 Spine"), FQuat(FVector(1, 0, 0), FMath::DegreesToRadians(-30.f)));
	Tourner(TEXT("Bip01 Head"), FQuat(FVector(1, 0, 0), FMath::DegreesToRadians(20.f)));
	auto Chaine = [&](const TCHAR* A, const TCHAR* B, const TCHAR* C, const FVector& But, const FVector& Pole)
	{
		const FVector Cible = But - Decal;
		const FVector Pa = Ou(A);
		const double L1 = FVector::Distance(Pa, Ou(B)), L2 = FVector::Distance(Ou(B), Ou(C));
		const FVector D = (Cible - Pa).GetSafeNormal();
		const double Dist = FMath::Clamp(FVector::Distance(Pa, Cible), FMath::Abs(L1 - L2) + 1.0, L1 + L2 - 0.5);
		const double Cos = FMath::Clamp((L1 * L1 + Dist * Dist - L2 * L2) / (2 * L1 * Dist), -1.0, 1.0);
		const FVector Cote = (Pole - D * FVector::DotProduct(Pole, D)).GetSafeNormal();
		const FVector Coude = Pa + D * (L1 * Cos) + Cote * (L1 * FMath::Sqrt(1 - Cos * Cos));
		Tourner(A, FQuat::FindBetweenNormals((Ou(B) - Pa).GetSafeNormal(), (Coude - Pa).GetSafeNormal()));
		Tourner(B, FQuat::FindBetweenNormals((Ou(C) - Ou(B)).GetSafeNormal(), (Pa + D * Dist - Ou(B)).GetSafeNormal()));
	};
	// le côté gauche du personnage (qui regarde +Y) est vers +X
	const double G = Ou(TEXT("Bip01 L Thigh")).X > 0 ? 1.0 : -1.0;
	Chaine(TEXT("Bip01 L Thigh"), TEXT("Bip01 L Calf"), TEXT("Bip01 L Foot"), FVector(13 * G, -2, 24), FVector(0, 1, 0.3));
	Chaine(TEXT("Bip01 R Thigh"), TEXT("Bip01 R Calf"), TEXT("Bip01 R Foot"), FVector(-13 * G, -12, 52), FVector(0, 1, 0.3));
	Chaine(TEXT("Bip01 L UpperArm"), TEXT("Bip01 L Forearm"), TEXT("Bip01 L Hand"), FVector(23 * G, 24, 108), FVector(G, -0.4, -0.6));
	Chaine(TEXT("Bip01 R UpperArm"), TEXT("Bip01 R Forearm"), TEXT("Bip01 R Hand"), FVector(-23 * G, 24, 108), FVector(-G, -0.4, -0.6));
}

void UVCGardenSousSysteme::PoserVie(const FJsonObject& O)
{
	const TSharedPtr<FJsonObject>* Pv;
	if (!O.TryGetObjectField(TEXT("vie"), Pv)) return;
	const FJsonObject& V = **Pv;
	USceneComponent* R = Porteur->GetRootComponent();
	FRandomStream Hasard(17);
	for (const auto& E : Liste(V, TEXT("marcheurs")))
	{
		const auto Q = E->AsObject();
		FVCGardenMarcheur M;
		for (const auto& P : Q->GetArrayField(TEXT("pts"))) M.Pts.Add(V3(P->AsArray()));
		if (M.Pts.Num() < 2) continue;
		const FString S = Texte(*Q, TEXT("sexe"));
		M.V = float(Nombre(*Q, TEXT("v"), 1.1));
		M.bBoucle = !Q->HasField(TEXT("allee"));
		FString NomClip = Texte(*Q, TEXT("clip"));
		bool bSac = false; Q->TryGetBoolField(TEXT("sac"), bSac);
		const FString Chien = Texte(*Q, TEXT("chien"));
		if (bSac) NomClip = TEXT("marche_sac");
		if (!Chien.IsEmpty()) NomClip = TEXT("promene_chien");
		const double Dec = Nombre(*Q, TEXT("decal"));
		const int32 N = M.Pts.Num();
		M.Vers = (int32(Dec * N) + 1) % N;
		M.P = FVector2D(M.Pts[(M.Vers + N - 1) % N]);
		M.Corps = Gens(Texte(*Q, TEXT("perso")), R, Ue(M.P.X, M.P.Y, 0.02), 0.f);
		if (!M.Corps) continue;
		M.Marche = Clip(S, NomClip); if (!M.Marche) M.Marche = Clip(S, TEXT("marche"));
		M.Arret = Clip(S, TEXT("idle_look_around_02")); if (!M.Arret) M.Arret = Clip(S, TEXT("idle_neutral_01"));
		Jouer(M.Corps, M.Marche);
		if (!Chien.IsEmpty())
		{
			M.Chien = Animal(Chien, Chien == TEXT("labrador") ? TEXT("sable") : TEXT("roux"), Ue(M.P.X, M.P.Y, 0.02), 0.f);
			if (M.Chien)
			{
				M.ChienMarche = Actif<UAnimSequence>(FString::Printf(TEXT("/Game/Animaux/%s/A_%s_marche.A_%s_marche"), *Chien, *Chien, *Chien));
				M.ChienArret = Actif<UAnimSequence>(FString::Printf(TEXT("/Game/Animaux/%s/A_%s_assis.A_%s_assis"), *Chien, *Chien, *Chien));
				Jouer(M.Chien, M.ChienMarche);
				M.Laisse = NewObject<UStaticMeshComponent>(Porteur, NAME_None, RF_Transient);
				M.Laisse->SetMobility(EComponentMobility::Movable);
				M.Laisse->SetStaticMesh(Actif<UStaticMesh>(TEXT("/Engine/BasicShapes/Cylinder.Cylinder")));
				if (UMaterialInterface* Mi = Actif<UMaterialInterface>(TEXT("/Game/Animaux/Materiaux/MI_collier_cuir.MI_collier_cuir"))) M.Laisse->SetMaterial(0, Mi);
				M.Laisse->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				M.Laisse->SetupAttachment(R);
				M.Laisse->RegisterComponent();
			}
		}
		Marcheurs.Add(M);
	}
	// habitants dans leurs fauteuils à bascule
	for (const auto& E : Liste(V, TEXT("berceuses")))
	{
		const auto Q = E->AsObject();
		const FVector P = V3(Q->GetArrayField(TEXT("p")));
		const FTransform T(FRotator(0, Regarde(Nombre(*Q, TEXT("cap"))), 0), Ue(P.X, P.Y, P.Z));
		UStaticMeshComponent* C = Piece(TEXT("gd_m_Rockingchair_01"), R, T);
		if (!C) continue;
		C->LDMaxDrawDistance = 7000.f; C->MarkRenderStateDirty();
		const FString Nom = Texte(*Q, TEXT("perso"));
		if (!Nom.IsEmpty())
		{
			if (USkeletalMeshComponent* G = Gens(Nom, C, FVector(0, -4, 2), 0.f)) Jouer(G, Clip(Texte(*Q, TEXT("sexe")), Texte(*Q, TEXT("clip"))));
			Chaises.Add(C); ChaisesBase.Add(T);
		}
	}
	// ceux qui restent en place : galeries, jardin, piano
	for (const auto& E : Liste(V, TEXT("gens")))
	{
		const auto Q = E->AsObject();
		const FVector P = V3(Q->GetArrayField(TEXT("p")));
		if (USkeletalMeshComponent* G = Gens(Texte(*Q, TEXT("perso")), R, Ue(P.X, P.Y, P.Z), Regarde(Nombre(*Q, TEXT("cap")))))
			Jouer(G, Clip(Texte(*Q, TEXT("sexe")), Texte(*Q, TEXT("clip"))));
	}
	// café, cimetière, galeries des maisons voisines (lots du second chantier) : assis (hauteur de l'assise), debout, transats
	const TCHAR* F[] = { TEXT("Female_Adult_03"), TEXT("Female_Adult_06"), TEXT("Female_Adult_08"), TEXT("Female_Adult_10"), TEXT("Female_Adult_11"), TEXT("Female_Adult_13"), TEXT("Female_Adult_15"), TEXT("Female_Adult_17") };
	const TCHAR* H[] = { TEXT("Male_Adult_02"), TEXT("Male_Adult_04"), TEXT("Male_Adult_06"), TEXT("Male_Adult_07"), TEXT("Male_Adult_10"), TEXT("Male_Adult_12"), TEXT("Male_Adult_14"), TEXT("Male_Adult_15") };
	int32 nF = 0, nH = 0;
	auto Qui = [&](FString& Sexe) -> FString
	{
		if (Hasard.FRand() < 0.5f) { Sexe = TEXT("F"); return F[nF++ % 8]; }
		Sexe = TEXT("M"); return H[nH++ % 8];
	};
	TMap<FString, int32> Rang;
	for (const auto& E : Liste(V, TEXT("assis")))
	{
		const auto Q = E->AsObject();
		const FString Lieu = Texte(*Q, TEXT("lieu"));
		const int32 k = Rang.FindOrAdd(Lieu)++;
		// les tables et les bancs ne sont pas tous pris
		if ((Lieu == TEXT("cafe") && k % 5 > 1) || (Lieu == TEXT("galerie") && k % 4 != 0) || (Lieu == TEXT("cimetiere") && k % 3 != 1)) continue;
		const FVector P = V3(Q->GetArrayField(TEXT("p")));
		const double Cap = Nombre(*Q, TEXT("cap_rad"));
		FString S; const FString Nom = Qui(S);
		if (USkeletalMeshComponent* G = Gens(Nom, R, Ue(P.X, P.Y, P.Z - 0.47), Regarde(Cap)))
		{
			const TCHAR* Cafe[] = { TEXT("sit_table_idle_relaxed_01"), TEXT("sit_table_idle_neutral_01"), TEXT("sit_table_gestic_thoughtful") };
			Jouer(G, Clip(S, Lieu == TEXT("cafe") ? Cafe[k % 3] : TEXT("sit_chair_idle_neutral_01")));
		}
	}
	for (const auto& E : Liste(V, TEXT("debout")))
	{
		const auto Q = E->AsObject();
		const FVector P = V3(Q->GetArrayField(TEXT("p")));
		const FString Lieu = Texte(*Q, TEXT("lieu"));
		FString S; const FString Nom = Qui(S);
		if (USkeletalMeshComponent* G = Gens(Nom, R, Ue(P.X, P.Y, P.Z), Regarde(Nombre(*Q, TEXT("cap_rad")))))
			Jouer(G, Clip(S, Lieu == TEXT("cafe") ? TEXT("range_comptoir") : TEXT("idle_look_around_02")));
	}
	for (const auto& E : Liste(V, TEXT("transats")))
	{
		const auto Q = E->AsObject();
		const FVector P = V3(Q->GetArrayField(TEXT("p")));
		FString S; const FString Nom = Qui(S);
		if (USkeletalMeshComponent* G = Gens(Nom, R, Ue(P.X, P.Y, P.Z - 0.40), Regarde(Nombre(*Q, TEXT("cap_rad"))))) Jouer(G, Clip(S, TEXT("sit_chair_idle_neutral_01")));
	}
	// promeneurs des allées (cimetière, terrasse, jardins) : aller et retour, lentement
	int32 na = 0;
	for (const auto& E : Liste(V, TEXT("allees")))
	{
		const auto Q = E->AsObject();
		const FString Lieu = Texte(*Q, TEXT("lieu"));
		if (Lieu == TEXT("jardin") && na++ % 3 != 0) continue;
		FVCGardenMarcheur M;
		for (const auto& P : Q->GetArrayField(TEXT("pts"))) M.Pts.Add(V3(P->AsArray()));
		if (M.Pts.Num() < 2) continue;
		M.bBoucle = false; M.V = 0.75f;
		M.Pts[0].Z = 4.f; M.Pts.Last().Z = 7.f;
		M.P = FVector2D(M.Pts[0]);
		FString S; const FString Nom = Qui(S);
		M.Corps = Gens(Nom, R, Ue(M.P.X, M.P.Y, 0.02), 0.f);
		if (!M.Corps) continue;
		M.Marche = Clip(S, TEXT("walk_stroll_02")); if (!M.Marche) M.Marche = Clip(S, TEXT("marche"));
		M.Arret = Clip(S, TEXT("idle_look_around_02"));
		Jouer(M.Corps, M.Marche);
		Marcheurs.Add(M);
	}
	// chats
	for (const auto& E : Liste(V, TEXT("chats")))
	{
		const auto Q = E->AsObject();
		const FVector P = V3(Q->GetArrayField(TEXT("p")));
		const FString C = Texte(*Q, TEXT("clip"));
		if (USkeletalMeshComponent* G = Animal(TEXT("chat"), Texte(*Q, TEXT("robe")), Ue(P.X, P.Y, P.Z), Regarde(Nombre(*Q, TEXT("cap")))))
			Jouer(G, Actif<UAnimSequence>(FString::Printf(TEXT("/Game/Animaux/chat/A_chat_%s.A_chat_%s"), *C, *C)));
	}
	for (const auto& E : Liste(V, TEXT("pigeons")))
	{
		FVCGardenBete B; B.P = B.P0 = V3(E->AsArray());
		B.Corps = Animal(TEXT("pigeon"), Hasard.FRand() < 0.7f ? TEXT("biset") : TEXT("sombre"), Ue(B.P.X, B.P.Y, B.P.Z), Hasard.FRandRange(-180.f, 180.f));
		if (!B.Corps) continue;
		B.Pose = Actif<UAnimSequence>(TEXT("/Game/Animaux/pigeon/A_pigeon_picore.A_pigeon_picore"));
		B.Mouvement = Actif<UAnimSequence>(TEXT("/Game/Animaux/pigeon/A_pigeon_vol.A_pigeon_vol"));
		Jouer(B.Corps, B.Pose);
		Pigeons.Add(B);
	}
	for (const auto& E : Liste(V, TEXT("ecureuils")))
	{
		FVCGardenBete B;
		for (const auto& P : E->AsObject()->GetArrayField(TEXT("pts"))) B.Pts.Add(V3(P->AsArray()));
		if (B.Pts.Num() < 2) continue;
		B.P = B.Pts[0];
		B.Statique = Piece(TEXT("ecureuil"), R, FTransform(Ue(B.P.X, B.P.Y, B.P.Z)));
		if (!B.Statique) continue;
		B.Statique->LDMaxDrawDistance = 3500.f; B.Statique->MarkRenderStateDirty();
		B.Attente = Hasard.FRandRange(1.f, 4.f);
		Ecureuils.Add(B);
	}
	for (const auto& E : Liste(V, TEXT("oiseaux")))
	{
		const FVector P = V3(E->AsArray());
		for (int32 i = 0; i < 4; ++i)
			if (UStaticMeshComponent* C = Piece(TEXT("hirondelle"), R, FTransform(Ue(P.X, P.Y, P.Z))))
			{
				C->WorldPositionOffsetDisableDistance = 0;
				Oiseaux.Add(C);
			}
	}
	// calèche et bicyclette
	for (const auto& E : Liste(V, TEXT("vehicules")))
	{
		const auto Q = E->AsObject();
		FVCGardenVehicule Vh;
		for (const auto& P : Q->GetArrayField(TEXT("pts"))) { const FVector A = V3(P->AsArray()); Vh.Pts.Add(FVector2D(A)); }
		if (Vh.Pts.Num() < 2) continue;
		const bool bCaleche = Texte(*Q, TEXT("genre")) == TEXT("caleche");
		Vh.V = float(Nombre(*Q, TEXT("v"), 2.0)); Vh.Z = float(Nombre(*Q, TEXT("z")));
		Vh.P = Vh.Pts[0];
		FActorSpawnParameters SP; SP.ObjectFlags |= RF_Transient;
		Vh.Acteur = GetWorld()->SpawnActor<AVCGardenPorteur>(SP);
		USceneComponent* Ra = Vh.Acteur->GetRootComponent();
		if (bCaleche)
		{
			Piece(TEXT("/Game/Ville/Modules/SM_caleche_verte"), Ra);
			Piece(TEXT("/Game/Ville/Modules/SM_mule"), Ra, FTransform(FVector(0, 355, 0)));
			if (USkeletalMeshComponent* G = Gens(Texte(*Q, TEXT("cocher")), Ra, FVector(0, 72, 82), 0.f)) Jouer(G, Clip(TEXT("M"), TEXT("sit_chair_idle_neutral_01")));
			Vh.Son = Son(TEXT("caleche_pas_0"), FVector(0, 300, 40), 0.6f, 3.f, 30.f, Ra);
		}
		else
		{
			Piece(TEXT("/Game/Ville/Modules/SM_bike"), Ra);
			PoserCycliste(Vh.Acteur, Texte(*Q, TEXT("cycliste")));
		}
		Vehicules.Add(Vh);
	}
	// sons posés
	for (const auto& E : Liste(V, TEXT("sons")))
	{
		const auto Q = E->AsObject();
		const FVector P = V3(Q->GetArrayField(TEXT("p")));
		const float Vol = float(Nombre(*Q, TEXT("vol"), 0.5));
		if (Vol > 0.f) Son(Texte(*Q, TEXT("nom")), Ue(P.X, P.Y, P.Z), Vol, float(Nombre(*Q, TEXT("rayon"), 3.0)), float(Nombre(*Q, TEXT("portee"), 15.0)));
	}
	for (const FLieuG& L : Lieux)
		if (L.Nom.Contains(TEXT("Odalie"))) Son(TEXT("salle_restaurant_0"), Ue(L.P.X + 6.0, L.P.Y + 6.0, 1.6), 0.45f, 4.f, 18.f);
}

void UVCGardenSousSysteme::TickVie(float Dt)
{
	const FVector J = Perso.IsValid() ? Plan(Perso->GetActorLocation()) : FVector(1e6, 1e6, 0);
	const FVector Oeil = PC.IsValid() && PC->PlayerCameraManager ? Plan(PC->PlayerCameraManager->GetCameraLocation()) : J;
	for (FVCGardenMarcheur& M : Marcheurs)
	{
		const int32 N = M.Pts.Num();
		const FVector2D But(M.Pts[M.Vers]);
		const FVector2D D = But - M.P;
		const double L = D.Size();
		const FVector2D Dir = L > 1e-3 ? D / L : FVector2D(1, 0);
		// on s'arrête si le joueur est devant
		const FVector2D Vj = FVector2D(J) - M.P;
		const bool bGene = J.Z < 2.0 && Vj.Size() < 1.3 && FVector2D::DotProduct(Vj.GetSafeNormal(), Dir) > 0.4;
		M.Attente -= Dt;
		const bool bStop = M.Attente > 0.f || bGene;
		if (bStop != M.bArrete)
		{
			M.bArrete = bStop;
			Jouer(M.Corps, bStop ? M.Arret : M.Marche);
			if (M.Chien) Jouer(M.Chien, bStop ? M.ChienArret : M.ChienMarche, 0.f);
		}
		if (!bStop)
		{
			const double Pas = M.V * Dt;
			if (L <= Pas)
			{
				M.P = But;
				M.Attente = float(M.Pts[M.Vers].Z);
				if (M.bBoucle) M.Vers = (M.Vers + 1) % N;
				else { if (M.Vers + M.Sens < 0 || M.Vers + M.Sens >= N) M.Sens = -M.Sens; M.Vers += M.Sens; }
			}
			else M.P += Dir * Pas;
			M.Cap = float(FMath::FixedTurn(M.Cap, Regarde(FMath::Atan2(Dir.Y, Dir.X)), 260.f * Dt));
		}
		// sur la chaussée, les pieds descendent
		const bool bChaussee = (M.P.Y > -21.1 && M.P.Y < -18.6) || (M.P.Y > -6.1 && M.P.Y < -3.6) || Transversales.ContainsByPredicate([&](const FVector2D& R) { return M.P.X > R.X && M.P.X < R.Y; });
		// les pieds suivent le sol : dessus de la boîte de collision sous eux (perrons, terrasse de l'hôtel, salles), sinon trottoir ou chaussée
		FHitResult H;
		float Z = bChaussee ? -0.14f : 0.02f;
		double Haut = -1e9;                                     // le plus haut sous les pieds, un pas devant et derrière compris : franchit les petites fentes
		if (FVector2D::Distance(M.P, FVector2D(Oeil)) > 110.0) { M.Z = Z; }          // trop loin pour être vu : pas de rayons
		else for (const double E : { 0.0, 0.25, -0.25 })
		{
			const FVector2D Q = M.P + Dir * E;
			if (GetWorld()->LineTraceSingleByChannel(H, Monde(Q.X, Q.Y, M.Z + 0.6), Monde(Q.X, Q.Y, M.Z - 0.6), ECC_Visibility)) Haut = FMath::Max(Haut, Plan(H.ImpactPoint).Z);
		}
		if (Haut > -1e8) Z = float(Haut);
		M.Z = Z = FMath::FInterpTo(M.Z, Z, Dt, 14.f);
		M.Corps->SetRelativeLocationAndRotation(Ue(M.P.X, M.P.Y, Z), FRotator(0, M.Cap, 0));
		if (M.Chien)
		{
			const FVector Droite = FRotator(0, M.Cap, 0).RotateVector(FVector(-70, 35, 0));
			const FVector Pc = Ue(M.P.X, M.P.Y, Z) + Droite;
			M.Chien->SetRelativeLocationAndRotation(Pc, FRotator(0, M.Cap, 0));
			if (M.Laisse)
			{
				const FVector A = M.Corps->GetSocketLocation(OsDe(M.Corps, TEXT("Bip01 R Hand"))), B = Zone.Monde(Pc + FRotator(0, M.Cap, 0).RotateVector(FVector(0, 22, 44)));
				const FVector Ab = B - A;
				M.Laisse->SetWorldTransform(FTransform(FRotationMatrix::MakeFromZ(Ab.GetSafeNormal()).ToQuat(), (A + B) * 0.5, FVector(0.012, 0.012, Ab.Size() / 100.0)));
			}
		}
	}
	for (int32 i = 0; i < Chaises.Num(); ++i)
	{
		const float A = 3.2f * FMath::Sin(Horloge * (1.7f + 0.13f * (i % 4)) + i * 2.3f);
		Chaises[i]->SetRelativeRotation((ChaisesBase[i].GetRotation() * FQuat(FVector(1, 0, 0), FMath::DegreesToRadians(A))).Rotator());
	}
	for (int32 i = 0; i < Ventilos.Num(); ++i) Ventilos[i]->AddLocalRotation(FRotator(0, 210.f * Dt, 0));
	for (int32 i = 0; i < Vehicules.Num(); ++i)
	{
		FVCGardenVehicule& V = Vehicules[i];
		const FVector2D But = V.Pts[V.Vers], D = But - V.P;
		const double L = D.Size();
		const FVector2D Dir = L > 1e-3 ? D / L : FVector2D(1, 0);
		const FVector2D Vj = FVector2D(J) - V.P;
		const bool bGene = J.Z < 2.0 && Vj.Size() < 6.5 && FVector2D::DotProduct(Vj.GetSafeNormal(), Dir) > 0.7;
		const double Pas = bGene ? 0.0 : V.V * Dt;
		if (L <= FMath::Max(Pas, 0.05)) V.Vers = (V.Vers + 1) % V.Pts.Num(); else V.P += Dir * Pas;
		V.Cap = float(FMath::FixedTurn(V.Cap, Regarde(FMath::Atan2(Dir.Y, Dir.X)), 75.f * Dt));
		V.Acteur->SetActorLocationAndRotation(Monde(V.P.X, V.P.Y, V.Z), FRotator(0, Zone.Lacet(V.Cap), 0));
		if (V.Son) V.Son->SetVolumeMultiplier(bGene ? 0.001f : 0.6f);
	}
	for (FVCGardenBete& B : Ecureuils)
	{
		B.T += Dt;
		const bool bPeur = FVector2D::Distance(FVector2D(J), FVector2D(B.P)) < 3.5;
		if ((B.Attente -= Dt * (bPeur ? 8.f : 1.f)) > 0.f) continue;
		const FVector But = B.Pts[(B.Vers + 1) % B.Pts.Num()];
		const FVector D = But - B.P;
		const double L = D.Size(), Pas = (bPeur ? 3.4 : 1.6) * Dt;
		if (L <= Pas) { B.P = But; B.Vers = (B.Vers + 1) % B.Pts.Num(); B.Attente = FMath::FRandRange(1.5f, 6.f); }
		else B.P += D / L * Pas;
		const float Saut = L <= Pas ? 0.f : 0.09f * FMath::Abs(FMath::Sin(B.T * 11.f));
		B.Statique->SetRelativeLocationAndRotation(Ue(B.P.X, B.P.Y, B.P.Z + Saut), FRotator(Saut * 120.f, float(FMath::RadiansToDegrees(FMath::Atan2(-D.Y, D.X))), 0));
	}
	for (FVCGardenBete& B : Pigeons)
	{
		if (!B.bFuit && FVector::DistXY(J, B.P0) < 2.6)
		{
			B.bFuit = true; B.T = 0.f;
			Jouer(B.Corps, B.Mouvement);
			Sonner(TEXT("envol_pigeons_0"), Monde(B.P.X, B.P.Y, B.P.Z), 0.6f, 20.f);
		}
		if (!B.bFuit) continue;
		B.T += Dt;
		const FVector Fuite = (B.P0 - J).GetSafeNormal2D();
		if (B.T < 7.f) B.P += (Fuite * 3.0 + FVector(0, 0, 1.6 * FMath::Max(0.f, 3.f - B.T))) * Dt;
		else if (B.T > 25.f && FVector::DistXY(J, B.P0) > 8.0) { B.bFuit = false; B.P = B.P0; Jouer(B.Corps, B.Pose); }
		B.Corps->SetVisibility(B.T < 7.f || !B.bFuit);
		B.Corps->SetRelativeLocationAndRotation(Ue(B.P.X, B.P.Y, B.P.Z), FRotator(0, Regarde(FMath::Atan2(Fuite.Y, Fuite.X)), 0));
	}
	for (int32 i = 0; i < Oiseaux.Num(); ++i)
	{
		const float A = Horloge * (0.35f + 0.04f * (i % 5)) + i * 1.57f + (i / 4) * 2.f;
		const FVector C = Oiseaux.Num() ? FVector((i / 4 - 1) * 30.0, -12.0 + (i / 4) * 8.0, 15.0 + (i / 4) * 1.5) : FVector::ZeroVector;
		const double Rr = 9.0 + 2.5 * (i % 4);
		const FVector P = C + FVector(Rr * FMath::Cos(A), Rr * FMath::Sin(A), 1.2 * FMath::Sin(A * 2.7f));
		Oiseaux[i]->SetRelativeLocationAndRotation(Ue(P.X, P.Y, P.Z), FRotator(0, -FMath::RadiansToDegrees(A) - 90.f, 0));
		Oiseaux[i]->SetVisibility(NuitEcrite < 0.6f);
	}
}

// ------------------------------------------------------------------ titres, sons
float UVCGardenSousSysteme::TitreAlpha() const { return FMath::SmoothStep(0.f, 1.f, TTitre) * (1.f - FMath::SmoothStep(5.f, 6.5f, TTitre)); }

void UVCGardenSousSysteme::TickLieux(float Dt)
{
	TTitre += Dt;
	if (IVue >= 0 || !Perso.IsValid() || TTitre < 6.5f) return;
	const FVector2D J = FVector2D(Plan(Perso->GetActorLocation()));
	for (FLieuG& L : Lieux)
		if (!L.bVu && FVector2D::Distance(J, L.P) < 7.0)
		{
			L.bVu = true; ++Trouves;
			Titre = L.Nom; SousTitre = FString::Printf(TEXT("%s   (%d / %d)"), *L.Texte, Trouves, Lieux.Num()); TTitre = 0.f;
			break;
		}
}

void UVCGardenSousSysteme::TickSons(float Dt)
{
	if ((ProchainCri -= Dt) > 0.f || !PC.IsValid() || !PC->PlayerCameraManager) return;
	if (Zone.bMonde && Zone.Distance(PC->PlayerCameraManager->GetCameraLocation()) > 40.0) return;
	ProchainCri = FMath::FRandRange(1.2f, 5.f);
	const bool bNuit = NuitEcrite > 0.5f;
	const TCHAR* Jour[] = { TEXT("moineau_0"), TEXT("moineau_2"), TEXT("moineau_4"), TEXT("moqueur_0"), TEXT("moqueur_3"), TEXT("tourterelle_1"), TEXT("cigale_seule_0"), TEXT("chien_lointain"), TEXT("velo_sonnette_1"), TEXT("chat_miaule") };
	const TCHAR* Nuit[] = { TEXT("cigale_seule_0"), TEXT("chien_lointain"), TEXT("chat_miaule"), TEXT("tourterelle_0") };
	const TCHAR* N = bNuit ? Nuit[FMath::RandRange(0, 3)] : Jour[FMath::RandRange(0, 9)];
	const float A = FMath::FRand() * TWO_PI, D = FMath::FRandRange(600.f, 2500.f);
	Sonner(N, PC->PlayerCameraManager->GetCameraLocation() + FVector(D * FMath::Cos(A), D * FMath::Sin(A), 350), 0.55f, 40.f);
}

// ------------------------------------------------------------------ heure du jour
void UVCGardenSousSysteme::TickHeure(float Dt)
{
	UWorld* W = GetWorld();
	UMaterialParameterCollectionInstance* IV = MpcVille ? W->GetParameterCollectionInstance(MpcVille) : nullptr;
	float Lue = 0.f;
	if (IV) IV->GetScalarParameterValue(TEXT("Nuit"), Lue);
	if (Zone.bMonde) { TickHeureMonde(Lue); return; }
	if (NuitEcrite >= 0.f && FMath::Abs(Lue - NuitEcrite) > 0.4f && IVue < 0) ReglerHeure(Lue > 0.5f ? 21.f : 9.5f);          // touche N, menu « Moment »
	if (PC->WasInputKeyJustPressed(EKeys::T) || PC->WasInputKeyJustPressed(EKeys::Gamepad_DPad_Right))
	{
		const float Passages[] = { 7.2f, 9.5f, 13.f, 17.4f, 18.7f, 21.f };
		float S = 7.2f;
		for (float P : Passages) if (P > Heure + 0.2f) { S = P; break; }
		ReglerHeure(S);
		Titre = FString::Printf(TEXT("%d h %02d"), int32(Heure), int32(FMath::Frac(Heure) * 60)); SousTitre = TEXT("Le temps passe sur le Garden District."); TTitre = 0.f;
	}
	const float A = (Heure - 6.25f) / 12.5f * PI;
	const FVector DS = FVector(FMath::Cos(A), 0.62f * FMath::Sin(A), 0.80f * FMath::Sin(A)).GetSafeNormal();
	const float Site = FMath::RadiansToDegrees(FMath::Asin(DS.Z));
	const float HN = Heure < 12.f ? Heure + 24.f : Heure;
	const float B = FMath::Clamp((HN - 18.2f) / 13.f, 0.04f, 0.96f) * PI;
	const FVector DL = FVector(FMath::Cos(B), 0.85f * FMath::Sin(B), 0.62f * FMath::Sin(B) + 0.06f).GetSafeNormal();
	const bool bLune = Site < -4.f;
	const float Nuit = Courbe({ { 5.7f, 1.f }, { 6.6f, 0.f }, { 18.4f, 0.f }, { 19.1f, 1.f } }, Heure);
	const UVCMeteoSousSysteme* Meteo = UVCMeteoSousSysteme::Obtenir(this);
	const bool bMeteo = Meteo && Meteo->GetChoix() > 0;
	if (UDirectionalLightComponent* S = Soleil.Get())
	{
		// le soleil vient du sud (la façade des maisons éclairée) : y du monde vers +
		S->SetWorldRotation((-(bLune ? DL : DS)).Rotation());
		S->SetIntensity(bLune ? 0.34f * FMath::SmoothStep(4.f, 9.f, -Site) : FMath::Max(0.02f, 10.f * FMath::SmoothStep(-1.5f, 7.f, Site)));
		S->SetLightColor(bLune ? FLinearColor(0.62f, 0.76f, 1.f) : FLinearColor(1.f, 0.975f, 0.94f));
	}
	if (USkyLightComponent* S = Ciel.Get()) S->SetIntensity(FMath::Lerp(1.15f, 1.5f, Nuit));
	if (UExponentialHeightFogComponent* F = Brume.Get(); F && !bMeteo)
	{
		F->SetFogDensity(Courbe({ { 5.f, 0.012f }, { 7.f, 0.016f }, { 10.f, 0.004f }, { 16.f, 0.003f }, { 18.5f, 0.008f }, { 21.f, 0.006f } }, Heure));
		F->SetStartDistance(0.f);
	}
	if (IV && (FMath::Abs(Nuit - NuitEcrite) > 0.003f || NuitEcrite < 0.f)) { IV->SetScalarParameterValue(TEXT("Nuit"), Nuit); NuitEcrite = Nuit; }
	else if (!IV) NuitEcrite = Nuit;
	if (UStaticMeshComponent* E = Etoiles.Get())
	{
		UMaterialInstanceDynamic* M = Cast<UMaterialInstanceDynamic>(E->GetMaterial(0));
		if (!M) M = E->CreateDynamicMaterialInstance(0);
		if (M) M->SetVectorParameterValue(TEXT("LuneDir"), FLinearColor(DL.X, DL.Y, DL.Z, 0));
	}
	// la caméra dans une maison : la pose s'adapte à l'intérieur
	const FVector Oeil = PC->PlayerCameraManager ? Plan(PC->PlayerCameraManager->GetCameraLocation()) : FVector::ZeroVector;
	bool bDedans = false;
	for (const FBox& M : Maisons) bDedans |= M.IsInsideOrOn(Oeil);
	Dedans = IVue >= 0 ? (bDedans ? 1.f : 0.f) : FMath::FInterpTo(Dedans, bDedans ? 1.f : 0.f, FApp::GetDeltaTime(), 1.6f);
	const float Soir = Courbe({ { 5.9f, 1.f }, { 6.9f, 0.f }, { 17.6f, 0.f }, { 18.6f, 1.f } }, Heure);
	for (int32 i = 0; i < Lampes.Num(); ++i)
	{
		const FLampe& L = LampesInfo[i];
		// de jour, vues du dehors, les lampes des pièces brûleraient les fenêtres et les portes : elles montent quand on entre
		Lampes[i]->SetIntensity(L.Genre == 2 ? L.W * FMath::Lerp(FMath::Lerp(1.4f, 5.f, Dedans), 2.6f, Soir) : Soir * L.W * 5.f);
	}
	if (Etalon)
	{
		FPostProcessSettings& S = Etalon->Settings;
		S.bOverride_AutoExposureMethod = S.bOverride_AutoExposureBias = true;
		S.AutoExposureMethod = AEM_Manual;
		const float Dehors = Courbe({ { 5.2f, 11.6f }, { 6.1f, 12.9f }, { 6.9f, 11.9f }, { 8.f, 11.2f }, { 12.f, 10.75f }, { 16.5f, 11.05f }, { 17.8f, 12.0f }, { 18.4f, 12.8f }, { 19.0f, 12.1f }, { 19.8f, 11.3f }, { 21.f, 11.0f } }, Heure);
		const float Int = Courbe({ { 5.f, 8.1f }, { 9.f, 8.1f }, { 17.f, 8.1f }, { 21.f, 7.8f } }, Heure);
		S.AutoExposureBias = FMath::Lerp(Dehors, Int, Dedans) + CVarExpo.GetValueOnGameThread();
		S.bOverride_LumenSkylightLeaking = true; S.LumenSkylightLeaking = 0.06f;
		S.bOverride_BloomIntensity = true; S.BloomIntensity = FMath::Lerp(0.5f, 0.75f, Nuit);
		S.bOverride_WhiteTemp = true; S.WhiteTemp = FMath::Lerp(Courbe({ { 6.f, 6900.f }, { 8.f, 6600.f }, { 12.f, 6350.f }, { 17.5f, 6800.f }, { 19.f, 6300.f }, { 22.f, 5900.f } }, Heure), 4600.f, Dedans);
	}
}

// ------------------------------------------------------------------ départ et boucle
// Grande carte : le ciel, l'heure et le temps sont ceux de la ville ; le quartier suit (lampes le soir, exposition dans les pièces).
void UVCGardenSousSysteme::TickHeureMonde(float Nuit)
{
	// le matin le jour, le soir la nuit (calèche, puis bal) ; l'heure n'est reprise que quand la ville change de moment
	if (NuitEcrite < 0.f || (NuitEcrite > 0.5f) != (Nuit > 0.5f)) Heure = Nuit > 0.5f ? 21.f : 9.5f;
	NuitEcrite = Nuit;
	// T, dans le quartier : passer à l'après-midi (le défilé) et revenir au matin
	if (Nuit <= 0.5f && PC->PlayerCameraManager && Zone.Distance(PC->PlayerCameraManager->GetCameraLocation()) <= 0.0
		&& (PC->WasInputKeyJustPressed(EKeys::T) || PC->WasInputKeyJustPressed(EKeys::Gamepad_DPad_Right)))
	{
		ReglerHeure(Heure < 12.f ? 15.5f : 9.5f);
		Titre = Heure < 12.f ? TEXT("Le matin") : TEXT("L'après-midi"); SousTitre = TEXT("Le temps passe sur le Garden District."); TTitre = 0.f;
	}
	const FVector Oeil = PC->PlayerCameraManager ? Plan(PC->PlayerCameraManager->GetCameraLocation()) : FVector::ZeroVector;
	bool bDedans = false;
	for (const FBox& M : Maisons) bDedans |= M.IsInsideOrOn(Oeil);
	Dedans = IVue >= 0 ? (bDedans ? 1.f : 0.f) : FMath::FInterpTo(Dedans, bDedans ? 1.f : 0.f, FApp::GetDeltaTime(), 1.6f);
	for (int32 i = 0; i < Lampes.Num(); ++i)
	{
		const FLampe& L = LampesInfo[i];
		Lampes[i]->SetIntensity(L.Genre == 2 ? L.W * FMath::Lerp(FMath::Lerp(1.4f, 5.f, Dedans), 2.6f, Nuit) : Nuit * L.W * 5.f);
	}
	if (Etalon)
	{
		Etalon->BlendWeight = Dedans;
		FPostProcessSettings& S = Etalon->Settings;
		S.bOverride_AutoExposureMethod = S.bOverride_AutoExposureBias = true;
		S.AutoExposureMethod = AEM_Manual;
		S.AutoExposureBias = FMath::Lerp(8.1f, 7.8f, Nuit) + CVarExpo.GetValueOnGameThread();
		S.bOverride_WhiteTemp = true; S.WhiteTemp = 4600.f;
	}
}

void UVCGardenSousSysteme::OnWorldBeginPlay(UWorld& W)
{
	Super::OnWorldBeginPlay(W);
	if (!VCZones::Ici(&W, TEXT("garden"), TEXT("L_GardenDistrict"), Zone)) return;
	FString Essai;
	if (!Zone.bMonde || FParse::Value(FCommandLine::Get(), TEXT("VCGardenEssai="), Essai)) Poser();          // grande carte : à l'approche (Tick)
}

void UVCGardenSousSysteme::Retirer()
{
	UWorld* W = GetWorld();
	if (UGameViewportClient* V = W->GetGameViewport(); V && Ecran.IsValid()) V->RemoveViewportWidgetContent(Ecran.ToSharedRef());
	Ecran.Reset();
	for (FVCGardenTram& T : Trams) if (T.Acteur) T.Acteur->Destroy();
	for (FVCGardenVehicule& V : Vehicules) if (V.Acteur) V.Acteur->Destroy();
	if (Porteur) Porteur->Destroy();
	if (Etalon) Etalon->Destroy();
	Porteur = nullptr; Etalon = nullptr;
	Ism.Empty(); Trams.Empty(); Marcheurs.Empty(); Vehicules.Empty(); Ecureuils.Empty(); Pigeons.Empty(); Battants.Empty(); Chaises.Empty();
	Ventilos.Empty(); Oiseaux.Empty(); Lampes.Empty(); LampesInfo.Empty(); Portes.Empty(); Maisons.Empty(); ChaisesBase.Empty(); Arrets.Empty(); Sieges.Empty(); Transversales.Empty();
	NuitEcrite = -1.f; Dedans = 0.f; ABord = INDEX_NONE; InviteF.Reset(); bFeteCaleche = bFeteBal = false;
	UE_LOG(LogVCGarden, Display, TEXT("quartier retiré (le joueur est loin)"));
}

void UVCGardenSousSysteme::Poser()
{
	UWorld& W = *GetWorld();
	const double D0 = FPlatformTime::Seconds();
	FActorSpawnParameters SP; SP.ObjectFlags |= RF_Transient;
	Porteur = W.SpawnActor<AVCGardenPorteur>(SP);
	Porteur->SetActorTransform(Zone.T);
	const TSharedPtr<FJsonObject> O = Json(FPaths::ProjectDir() / TEXT("Data/garden/garden.json"));
	if (!O.IsValid()) { UE_LOG(LogVCGarden, Error, TEXT("Data/garden/garden.json illisible")); return; }
	VitesseTram = float(Nombre(*O, TEXT("vitesse_tram"), 6.0));
	for (const auto& E : Liste(*O, TEXT("transversales"))) { const TArray<double> Q = Nombres(E); if (Q.Num() > 1) Transversales.Add(FVector2D(Q[0], Q[1])); }
	PoserDecor(*O);
	PoserTram(*O);
	PoserVie(*O);
	MpcVille = Actif<UMaterialParameterCollection>(TEXT("/Game/Ville/Materiaux/MPC_Ville.MPC_Ville"));
	if (!Zone.bMonde)          // ailleurs, le ciel de la zone ; dans la grande carte, on n'y touche pas
	{
	for (TActorIterator<ADirectionalLight> It(&W); It; ++It) Soleil = Cast<UDirectionalLightComponent>(It->GetLightComponent());
	for (TActorIterator<ASkyLight> It(&W); It; ++It) Ciel = It->GetLightComponent();
	for (TActorIterator<AExponentialHeightFog> It(&W); It; ++It) Brume = It->GetComponent();
	for (TActorIterator<AStaticMeshActor> It(&W); It; ++It) if (const UMaterialInterface* M = It->GetStaticMeshComponent()->GetMaterial(0); M && M->GetName().Contains(TEXT("CielEtoile"))) Etoiles = It->GetStaticMeshComponent();
	}
	Etalon = W.SpawnActor<APostProcessVolume>(SP);
	Etalon->bUnbound = true;
	if (Zone.bMonde) Etalon->BlendWeight = 0.f;
	W.RemovePostProcessVolume(Etalon); Etalon->Priority = 0.7f; W.InsertPostProcessVolume(Etalon);
	// fond sonore
	for (const TCHAR* N : { TEXT("fond_feuillage_0"), TEXT("fond_rues_0") })
		if (UAudioComponent* C = Son(N, FVector::ZeroVector, FCString::Strstr(N, TEXT("rues")) ? 0.22f : 0.4f, 1000.f, 1000.f)) C->bAllowSpatialization = false;
	if (UGameViewportClient* V = W.GetGameViewport())
	{
		SAssignNew(Ecran, SVCGardenEcran, this);
		V->AddViewportWidgetContent(Ecran.ToSharedRef(), 25);
	}
	if (FParse::Value(FCommandLine::Get(), TEXT("VCGardenEssai="), Dossier))
	{
		if (TSharedPtr<FJsonObject> Vj = Json(FPaths::ProjectDir() / TEXT("Data/garden/vues.json")); Vj.IsValid())
			for (const auto& E : Vj->GetArrayField(TEXT("vues")))
			{
				const auto Q = E->AsObject();
				FVue& X = Vues.AddDefaulted_GetRef();
				X.Nom = Texte(*Q, TEXT("nom")); X.P = V3(Q->GetArrayField(TEXT("p"))); X.Action = Texte(*Q, TEXT("action"));
				X.Cap = float(Nombre(*Q, TEXT("cap"))); X.Tangage = float(Nombre(*Q, TEXT("tangage"))); X.Heure = float(Nombre(*Q, TEXT("heure"), 10));
				X.Champ = float(Nombre(*Q, TEXT("champ"), 70)); X.Duree = float(Nombre(*Q, TEXT("duree"), 4)); X.Elan = float(Nombre(*Q, TEXT("tram")));
				X.Pas = float(Nombre(*Q, TEXT("pas"), 1)); X.Images = FMath::Max(1, int32(Nombre(*Q, TEXT("images"), 1)));
			}
		FString Seules;
		if (FParse::Value(FCommandLine::Get(), TEXT("VCGardenVues="), Seules, false))
		{
			TArray<FString> N; Seules.ParseIntoArray(N, TEXT(","));
			Vues.RemoveAll([&](const FVue& X) { return !N.Contains(X.Nom); });
		}
	}
	UE_LOG(LogVCGarden, Display, TEXT("quartier posé %s"), Zone.bMonde ? TEXT("dans la grande carte") : TEXT("sur sa carte"));
	UE_LOG(LogVCGarden, Display, TEXT("quartier posé en %.2f s : %d lots, %d marcheurs, %d lampes, %d portes"), FPlatformTime::Seconds() - D0, Ism.Num(), Marcheurs.Num(), Lampes.Num(), Portes.Num());
}

void UVCGardenSousSysteme::Deinitialize()
{
	if (UWorld* W = GetWorld()) if (UGameViewportClient* V = W->GetGameViewport(); V && Ecran.IsValid()) V->RemoveViewportWidgetContent(Ecran.ToSharedRef());
	Ecran.Reset();
	Super::Deinitialize();
}

void UVCGardenSousSysteme::Tick(float Dt)
{
	Super::Tick(Dt);
	UWorld* W = GetWorld();
	if (!W->HasBegunPlay()) return;
	if (Zone.bMonde)
	{
		const APlayerController* Qui = W->GetFirstPlayerController();
		const APawn* Pion = Qui ? Qui->GetPawn() : nullptr;
		if (!Pion) return;
		const double D = Zone.Distance(Pion->GetActorLocation());
		if (!Porteur && D < Zone.Rayon) Poser();
		else if (Porteur && D > Zone.Rayon + 200.0 && Assis < 0 && IVue < 0 && Dossier.IsEmpty()) Retirer();
	}
	if (!Porteur) return;
	Dt = FMath::Min(Dt, 0.1f);
	Horloge += Dt;
	PC = W->GetFirstPlayerController();
	Perso = PC.IsValid() ? Cast<ACharacter>(PC->GetPawn()) : nullptr;
	if (!PC.IsValid() || !PC->PlayerCameraManager) return;
	TickEssai(Dt);
	TickHeure(Dt);
	TickTram(Dt);
	Actionner();
	TickPortes(Dt);
	TickVie(Dt);
	TickLieux(Dt);
	TickSons(Dt);
}

// ------------------------------------------------------------------ essai automatique
void UVCGardenSousSysteme::TickEssai(float Dt)
{
	if (Dossier.IsEmpty() || Horloge < 14.0 || !Vues.Num() || !Perso.IsValid()) return;
	TVue += Dt;
	TPose += Dt;
	auto Cam = [&](const FVector& P, float Cap, float Tangage, float Champ)
	{
		if (!Camera) Camera = GetWorld()->SpawnActor<ACameraActor>();
		Camera->DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
		Camera->GetCameraComponent()->SetFieldOfView(Champ); Camera->GetCameraComponent()->bConstrainAspectRatio = false;
		Camera->SetActorLocationAndRotation(Monde(P.X, P.Y, P.Z), FRotator(Tangage, Zone.Lacet(-Cap), 0));
		PC->SetViewTarget(Camera);
	};
	auto Pose = [&](int32 k)
	{
		IVue = k; TVue = 0.f; TPose = 0.f; NbPris = 0; NbF = 0; SommeDt = SommeGpu = SommeJeu = SommeRendu = 0.f;
		if (FParse::Param(FCommandLine::Get(), TEXT("VCGardenRemy")))          // Rémy le temps de l'essai, sans toucher au réglage enregistré
			if (IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(TEXT("vc.personnage"))) C->Set(1, ECVF_SetByConsole); NbDt = 0; bPris = false;
		const FVue& X = Vues[k];
		ReglerHeure(X.Heure);
		if (Assis >= 0) Lever();
		if (X.Elan != 0.f && Trams.Num()) { Trams[0].X = X.Elan; Trams[0].V = 0.f; Trams[0].Attente = X.Action == TEXT("tramassis") ? 0.f : 60.f; Trams[0].Sens = 1; Trams[0].Arret = INDEX_NONE; }
		if (X.Action == TEXT("tramF") && Trams.Num())          // à quai, à côté de la voiture : la suite se fait avec la touche F
		{
			PC->SetViewTarget(Perso.Get());
			Perso->TeleportTo(Monde(Trams[0].X + 4.0, Trams[0].Y + 2.3, 0.97), FRotator(0, Zone.Lacet(180), 0), false, true);
			PC->SetControlRotation(FRotator(-6, Zone.Lacet(180), 0));
			return;
		}
		if (X.Action.IsEmpty() || X.Action.StartsWith(TEXT("tramfige")) || X.Action.StartsWith(TEXT("suit"))) { Cam(X.P, X.Cap, X.Tangage, X.Champ); return; }
		PC->SetViewTarget(Perso.Get());
		PC->SetControlRotation(FRotator(X.Tangage ? X.Tangage : -9.f, Zone.Lacet(-X.Cap), 0));
		if (X.Action == TEXT("tramassis")) { Asseoir(0, 9); PC->SetControlRotation(FRotator(X.Tangage, Zone.Lacet(-X.Cap), 0)); return; }
		Perso->TeleportTo(Monde(X.P.X, X.P.Y, X.P.Z + 0.95), FRotator(0, Zone.Lacet(-X.Cap), 0), false, true);
	};
	if (IVue < 0) { Pose(0); return; }
	const FVue& X = Vues[IVue];
	if (X.Action.StartsWith(TEXT("suit")))          // « suitV<n> » un véhicule, « suitC » le premier promeneur de chien : vu de trois quarts
	{
		USceneComponent* Q = nullptr;
		if (X.Action.StartsWith(TEXT("suitV"))) { const int32 k = FCString::Atoi(*X.Action.Mid(5)); if (Vehicules.IsValidIndex(k)) Q = Vehicules[k].Acteur->GetRootComponent(); }
		else if (X.Action.StartsWith(TEXT("suitE"))) { const int32 k = FCString::Atoi(*X.Action.Mid(5)); if (Ecureuils.IsValidIndex(k)) Q = Ecureuils[k].Statique; }
		else if (X.Action.StartsWith(TEXT("suitO"))) { const int32 k = FCString::Atoi(*X.Action.Mid(5)); if (Oiseaux.IsValidIndex(k)) Q = Oiseaux[k]; }
		else if (X.Action.StartsWith(TEXT("suitM"))) { for (const FVCGardenMarcheur& M : Marcheurs) if (M.Corps->GetSkeletalMeshAsset() && M.Corps->GetSkeletalMeshAsset()->GetName().Contains(X.Action.Mid(5))) { Q = M.Corps; break; } }
		else for (const FVCGardenMarcheur& M : Marcheurs) if (M.Chien) { Q = M.Corps; break; }
		if (Q && Camera)
		{
			const FVector O = Q->GetComponentLocation(), C = O + FRotator(0, Q->GetComponentRotation().Yaw, 0).RotateVector(FVector(X.P.X, X.P.Y, X.P.Z) * 100.0);
			Camera->SetActorLocationAndRotation(C, (O + FVector(0, 0, X.Action.StartsWith(TEXT("suitE")) || X.Action.StartsWith(TEXT("suitO")) ? 8 : 90) - C).Rotation());
		}
	}
	if (X.Action == TEXT("tramF") && Trams.Num())
	{
		// F : monter (1,5 s), s'asseoir (3 s), le tramway part (4 s), se lever (9 s)
		const float Quand[] = { 1.5f, 3.f, 9.f };
		if (NbF < 6 && TPose > Quand[NbF / 2] + 0.15f * (NbF % 2))
		{
			PC->InputKey(FInputKeyEventArgs(nullptr, FInputDeviceId::CreateFromInternalId(0), EKeys::F, NbF % 2 ? IE_Released : IE_Pressed, 0));
			if (!(NbF % 2)) UE_LOG(LogVCGarden, Display, TEXT("essai F à %.1f s : invite « %s », à bord %d, siège %d"), TPose, *InviteF, ABord, Assis);
			++NbF;
		}
		if (TPose > 4.f && TPose < 4.2f && Assis >= 0) Trams[0].Attente = 0.f;
	}
	if (X.Action == TEXT("marche"))
	{
		Perso->AddMovementInput(FRotator(0, Zone.Lacet(-X.Cap), 0).Vector(), 1.f);
		if (TPose < 0.1f || int32(TPose * 2.f) != int32((TPose - Dt) * 2.f))          // trace du parcours, avec ce que touche la capsule
		{
			const FVector P = Plan(Perso->GetActorLocation());
			TArray<FOverlapResult> O;
			FCollisionQueryParams Q; Q.AddIgnoredActor(Perso.Get());
			GetWorld()->OverlapMultiByChannel(O, Perso->GetActorLocation(), FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(30.f, 85.f), Q);
			FString Qui;
			for (const FOverlapResult& R : O) if (R.bBlockingHit && R.GetComponent()) { const FVector C = Plan(R.GetComponent()->GetComponentLocation()); Qui += FString::Printf(TEXT(" %s(%.2f %.2f %.2f)"), *R.GetComponent()->GetClass()->GetName(), C.X, C.Y, C.Z); }
			UE_LOG(LogVCGarden, Display, TEXT("essai marche %.1f s : joueur %.2f %.2f %.2f%s"), TPose, P.X, P.Y, P.Z, *Qui);
		}
	}
	if (Assis >= 0 && Camera) Camera->SetActorRotation(PC->GetControlRotation());
	if (TVue > X.Duree * 0.5f) { SommeDt += FApp::GetDeltaTime(); SommeGpu += FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles()); SommeJeu += FPlatformTime::ToMilliseconds(GGameThreadTime); SommeRendu += FPlatformTime::ToMilliseconds(GRenderThreadTime); ++NbDt; }
	if (TVue > X.Duree && !bPris)
	{
		bPris = true;
		FScreenshotRequest::RequestScreenshot(Dossier / (X.Nom + (X.Images > 1 ? FString::Printf(TEXT("_%02d"), NbPris) : FString()) + TEXT(".png")), false, false);
		const FVector P = Plan(Perso->GetActorLocation());
		Mesures += FString::Printf(TEXT("%s\t%.1f ms\tGPU %.1f ms\tjoueur %.2f %.2f %.2f\ttram %.1f %.1f\ta bord %d siege %d\tjeu %.1f ms\trendu %.1f ms\n"), *X.Nom, 1000.f * SommeDt / FMath::Max(1, NbDt), SommeGpu / FMath::Max(1, NbDt), P.X, P.Y, P.Z, Trams.Num() ? Trams[0].X : 0.0, Trams.Num() ? Trams[0].V : 0.f, ABord, Assis, SommeJeu / FMath::Max(1, NbDt), SommeRendu / FMath::Max(1, NbDt));
		FFileHelper::SaveStringToFile(Mesures, *(Dossier / TEXT("mesures.txt")), FFileHelper::EEncodingOptions::ForceUTF8);
		if (++NbPris < X.Images) { bPris = false; TVue = X.Duree - X.Pas + 1e-3f; }
		return;
	}
	if (bPris && TVue > X.Duree + 0.5f)
	{
		if (IVue + 1 < Vues.Num()) { Pose(IVue + 1); return; }
		UE_LOG(LogVCGarden, Display, TEXT("essai fini"));
		FPlatformMisc::RequestExit(false, TEXT("VCGarden"));
	}
}
