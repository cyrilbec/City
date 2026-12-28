// Route du fleuve : voir VCFleuve.h et docs/FLEUVE.md.
#include "VCFleuve.h"
#include "VCFleuveDepart.h"
#include "VCFleuveEssaiDepart.h"

#include "Animation/AnimSequence.h"
#if WITH_EDITOR
#include "AssetCompilingManager.h"
#endif
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/LocalFogVolumeComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "DynamicRHI.h"
#include "Engine/AssetManager.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/StreamableManager.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "InputCoreTypes.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "RHIStats.h"
#include "RenderTimer.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundWave.h"
#include "UnrealClient.h"
#include "VCHabillage.h"
#include "VCMenuSousSysteme.h"
#include "VCMeteo.h"
#include "Widgets/SLeafWidget.h"

IMPLEMENT_MODULE(FDefaultModuleImpl, VCFleuve)
DEFINE_LOG_CATEGORY_STATIC(LogVCFleuve, Log, All);

static TAutoConsoleVariable<float> CVarExpo(TEXT("vc.fleuve.expo"), 0.f, TEXT("Route du fleuve : décalage d'exposition (IL)."));
static FAutoConsoleCommandWithWorldAndArgs CmdHeure(TEXT("vc.fleuve.heure"), TEXT("Route du fleuve : règle l'heure (0 à 24)."), FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& A, UWorld* W)
{
	if (UVCFleuveSousSysteme* S = W ? W->GetSubsystem<UVCFleuveSousSysteme>() : nullptr; S && A.Num()) S->ReglerHeure(FCString::Atof(*A[0]));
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
	/** 1 sous la voûte de l'allée (point du plan, m), 0 dehors. */
	float SousLAllee(const FVCFleuveAllee& A, const FVector& P)
	{
		return (1.f - FMath::SmoothStep(float(A.Demi), float(A.Bord), float(FMath::Abs(P.X - A.X)))) * float(P.Y > A.Y0 && P.Y < A.Y1 && P.Z < A.Z);
	}
	template <class T> T* Actif(const FString& Chemin) { return LoadObject<T>(nullptr, *Chemin, nullptr, LOAD_NoWarn | LOAD_Quiet); }
	/** « fv_xxx » (la route du fleuve), « xxx » (le bayou) ou chemin complet /Game/... */
	FString Ressource(const FString& Nom)
	{
		if (Nom.StartsWith(TEXT("/Game/"))) return Nom + TEXT(".") + FPaths::GetBaseFilename(Nom);
		return FString::Printf(TEXT("/Game/%s/Maillages/SM_%s.SM_%s"), Nom.StartsWith(TEXT("fv_")) ? TEXT("Fleuve") : TEXT("Bayou"), *Nom, *Nom);
	}
	/** Lacet Unreal d'un personnage (qui regarde +Y) pour un cap du plan (radians, 0 vers l'est). */
	float Regarde(double CapPlan) { return float(-FMath::RadiansToDegrees(CapPlan) - 90.0); }
	float Deg(double CapPlan) { return float(-FMath::RadiansToDegrees(CapPlan)); }
	/** La définition d'une voiture pour FVCVehicule. */
	TSharedPtr<FJsonObject> DefAuto(const FJsonObject& Q)
	{
		TSharedPtr<FJsonObject> D = MakeShared<FJsonObject>();
		D->SetStringField(TEXT("mesh"), Texte(Q, TEXT("mesh")));
		const FVals* T;
		if (Q.TryGetArrayField(TEXT("teinte"), T)) D->SetArrayField(TEXT("teinte"), *T);
		D->SetBoolField(TEXT("phares"), false);
		return D;
	}

	class SVCFleuveEcran : public SLeafWidget
	{
	public:
		SLATE_BEGIN_ARGS(SVCFleuveEcran) {}
		SLATE_END_ARGS()
		void Construct(const FArguments&, UVCFleuveSousSysteme* S) { Moi = S; SetVisibility(EVisibility::HitTestInvisible); FVCHabillage::Obtenir().Charger(); }
		virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(1920, 1080); }
		virtual bool ComputeVolatility() const override { return true; }
		virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&, FSlateWindowElementList& L, int32 C, const FWidgetStyle&, bool) const override
		{
			const UVCFleuveSousSysteme* S = Moi.Get();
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
			if (const FString& I = S->Invite(); !I.IsEmpty())
			{
				FVCToile T(G, L, C, 1.f);
				T.Texte(I, T.Largeur() * 0.5f + 1.5f, 931.5f, 25, FLinearColor(0, 0, 0, 0.85f), 0.5f); T.Suivante();
				T.Texte(I, T.Largeur() * 0.5f, 930, 25, VCCouleur::Creme, 0.5f);
			}
			if (const FString V = S->Compteur(); !V.IsEmpty())
			{
				FVCToile T(G, L, C, 1.f);
				T.Texte(V, T.Largeur() - 118.5f, 971.5f, 34, FLinearColor(0, 0, 0, 0.85f), 0.5f); T.Suivante();
				T.Texte(V, T.Largeur() - 120.f, 970, 34, VCCouleur::Creme, 0.5f);
			}
			return C + 4;
		}
		TWeakObjectPtr<UVCFleuveSousSysteme> Moi;
	};
}

AVCFleuvePorteur::AVCFleuvePorteur()
{
	PrimaryActorTick.bCanEverTick = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Racine"));
	RootComponent->SetMobility(EComponentMobility::Movable);
}

bool UVCFleuveSousSysteme::ShouldCreateSubsystem(UObject* Outer) const
{
	FVCZone Z;          // sa carte, ou la grande carte si Data/zones.json place la zone « fleuve »
	return VCZones::Ici(Cast<UWorld>(Outer), TEXT("fleuve"), TEXT("L_RouteFleuve"), Z);
}

TStatId UVCFleuveSousSysteme::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UVCFleuveSousSysteme, STATGROUP_Tickables); }

// ------------------------------------------------------------------ briques
UStaticMeshComponent* UVCFleuveSousSysteme::Piece(const FString& Nom, USceneComponent* Parent, const FTransform& T)
{
	UStaticMesh* M = Actif<UStaticMesh>(Ressource(Nom));
	if (!M) { UE_LOG(LogVCFleuve, Warning, TEXT("maillage absent : %s"), *Nom); return nullptr; }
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

UInstancedStaticMeshComponent* UVCFleuveSousSysteme::Copies(const FString& Nom, int32 NbPerso)
{
	UStaticMesh* M = Actif<UStaticMesh>(Ressource(Nom));
	if (!M) { UE_LOG(LogVCFleuve, Warning, TEXT("maillage absent : %s"), *Nom); return nullptr; }
	UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(Porteur, NAME_None, RF_Transient);
	C->SetMobility(EComponentMobility::Movable);
	C->SetStaticMesh(M);
	C->NumCustomDataFloats = NbPerso;
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetGenerateOverlapEvents(false);
	C->SetCanEverAffectNavigation(false);
	C->SetupAttachment(Porteur->GetRootComponent());
	C->RegisterComponent();
	return C;
}

UBoxComponent* UVCFleuveSousSysteme::Boite(const FVector& Centre, const FVector& Demi, const FRotator& R)
{
	UBoxComponent* B = NewObject<UBoxComponent>(Porteur, NAME_None, RF_Transient);
	B->SetMobility(EComponentMobility::Movable);
	B->InitBoxExtent(Demi);
	B->SetCollisionProfileName(TEXT("BlockAll"));
	B->SetGenerateOverlapEvents(false);
	B->SetCanEverAffectNavigation(false);
	B->CanCharacterStepUpOn = ECB_Yes;
	B->SetupAttachment(Porteur->GetRootComponent());
	B->SetRelativeLocationAndRotation(Centre, R);
	B->RegisterComponent();
	return B;
}

USkeletalMeshComponent* UVCFleuveSousSysteme::Gens(const FString& Nom, USceneComponent* Parent, const FVector& P, float Lacet)
{
	USkeletalMesh* M = Actif<USkeletalMesh>(FString::Printf(TEXT("/Game/Passants/Personnages/%s/SKM_%s_v0.SKM_%s_v0"), *Nom, *Nom, *Nom));
	if (!M) { UE_LOG(LogVCFleuve, Warning, TEXT("personnage absent : %s"), *Nom); return nullptr; }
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

USkeletalMeshComponent* UVCFleuveSousSysteme::Animal(const FString& E, const FString& Robe, const FVector& P, float Lacet)
{
	USkeletalMesh* M = Actif<USkeletalMesh>(FString::Printf(TEXT("/Game/Animaux/%s/SK_%s.SK_%s"), *E, *E, *E));
	if (!M) return nullptr;
	USkeletalMeshComponent* C = NewObject<USkeletalMeshComponent>(Porteur, NAME_None, RF_Transient);
	C->SetMobility(EComponentMobility::Movable);
	C->SetSkeletalMeshAsset(M);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	C->LDMaxDrawDistance = 14000.f;
	C->SetupAttachment(Porteur->GetRootComponent());
	C->SetRelativeLocationAndRotation(P, FRotator(0, Lacet, 0));
	C->RegisterComponent();
	const FString N = FString::Printf(TEXT("MI_%s_%s"), *E, *Robe);
	if (UMaterialInterface* Mi = Actif<UMaterialInterface>(FString::Printf(TEXT("/Game/Animaux/Materiaux/%s.%s"), *N, *N))) C->SetMaterial(0, Mi);
	return C;
}

UAudioComponent* UVCFleuveSousSysteme::Son(const FString& Nom, const FVector& P, float Volume, float Rayon, float Portee, USceneComponent* Parent)
{
	USoundBase* S = Actif<USoundBase>(FString::Printf(TEXT("/Game/Sons/%s.%s"), *Nom, *Nom));
	if (!S) { UE_LOG(LogVCFleuve, Warning, TEXT("son absent : %s"), *Nom); return nullptr; }
	if (USoundWave* W = Cast<USoundWave>(S)) W->bLooping = true;          // en mémoire seulement
	USceneComponent* R = Parent ? Parent : Porteur->GetRootComponent();
	UAudioComponent* C = NewObject<UAudioComponent>(R->GetOwner(), NAME_None, RF_Transient);
	C->SetSound(S);
	C->SetupAttachment(R);
	C->SetRelativeLocation(P);
	C->SetVolumeMultiplier(Volume);
	C->bAllowSpatialization = Portee > 0.f;
	if (Portee > 0.f)
	{
		C->bOverrideAttenuation = true;
		FSoundAttenuationSettings& A = C->AttenuationOverrides;
		A.bAttenuate = A.bSpatialize = true; A.AttenuationShapeExtents = FVector(Rayon * 100.f, 0, 0); A.FalloffDistance = Portee * 100.f;
	}
	C->bAutoActivate = false;
	C->RegisterComponent();
	C->Play(FMath::FRand() * 2.f);
	return C;
}

void UVCFleuveSousSysteme::Sonner(const FString& Nom, const FVector& P, float Volume, float Portee, float Grave)
{
	USoundBase* S = Actif<USoundBase>(FString::Printf(TEXT("/Game/Sons/%s.%s"), *Nom, *Nom));
	if (!S) return;
	USoundAttenuation* At = NewObject<USoundAttenuation>(Porteur);
	FSoundAttenuationSettings& R = At->Attenuation;
	R.bAttenuate = R.bSpatialize = true; R.AttenuationShapeExtents = FVector(800.f, 0, 0); R.FalloffDistance = Portee * 100.f;
	UGameplayStatics::PlaySoundAtLocation(this, S, P, Volume, Grave * FMath::FRandRange(0.95f, 1.05f), 0.f, At);
}

/** Dessus du sol (ou d'un plancher) sous le point du plan, cherché depuis Haut (m). */
float UVCFleuveSousSysteme::Sol(double X, double Y, double Haut) const
{
	FHitResult H;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(VCFleuveSol), true);
	if (Perso.IsValid()) Q.AddIgnoredActor(Perso.Get());
	return GetWorld()->LineTraceSingleByObjectType(H, Monde(X, Y, Haut), Monde(X, Y, Haut - 12.0), FCollisionObjectQueryParams(ECC_WorldStatic), Q) ? float(Plan(H.ImpactPoint).Z) : float(Haut - 1.0);
}

// ------------------------------------------------------------------ le décor
void UVCFleuveSousSysteme::PoserBoites(const FJsonObject& O)
{
	for (const auto& V : Liste(O, TEXT("boites")))
	{
		const TArray<double> Q = Nombres(V);
		Boite(Ue(Q[0], Q[1], Q[2]), FVector(Q[3], Q[4], Q[5]) * 100.0, FRotator(Q.Num() > 7 ? FMath::RadiansToDegrees(Q[7]) : 0.0, Deg(Q.Num() > 6 ? Q[6] : 0.0), 0));
	}
}

void UVCFleuveSousSysteme::PoserDecor(const FJsonObject& O)
{
	const FJsonObject* Tout = &O;          // Donnees le garde tant que la pose dure
	const TSharedPtr<FJsonObject>* C;
	if (O.TryGetObjectField(TEXT("copies"), C))
		for (const auto& Paire : (*C)->Values)
			Etaler([this, Tout, Nom = FString(*Paire.Key), Poses = Paire.Value]
			{
				UInstancedStaticMeshComponent* I = Copies(Nom);
				if (!I) return;
				// la règle au plus long préfixe
				const TSharedPtr<FJsonObject>* Regles = nullptr;
				Tout->TryGetObjectField(TEXT("regles"), Regles);
				TSharedPtr<FJsonObject> R;
				int32 Long = 0;
				const FString Court = Nom.StartsWith(TEXT("/Game/")) ? FPaths::GetBaseFilename(Nom) : Nom;
				if (Regles)
					for (const auto& P : (*Regles)->Values)
					{
						const FString K(*P.Key);
						if (K.Len() > Long && (Court.StartsWith(K) || Court.StartsWith(TEXT("fv_") + K))) { Long = K.Len(); R = P.Value->AsObject(); }
					}
				bool bSolide = Court.StartsWith(TEXT("fv_")) || Court == TEXT("ponton_cabane") || Court.StartsWith(TEXT("SM_car"));
				bool bOmbre = true, bLumen = true;
				double Cull = 0.0, Wpo = 0.0;
				if (R)
				{
					R->TryGetBoolField(TEXT("col"), bSolide); R->TryGetBoolField(TEXT("ombre"), bOmbre); R->TryGetBoolField(TEXT("lumen"), bLumen);
					R->TryGetNumberField(TEXT("cull"), Cull); R->TryGetNumberField(TEXT("wpo"), Wpo);
				}
				if (Court.EndsWith(TEXT("__verre"))) bSolide = false;
				I->ShadowCacheInvalidationBehavior = EShadowCacheInvalidationBehavior::Static;
				if (Cull > 0.0) I->SetCullDistances(int32(Cull * 85.0), int32(Cull * 100.0));
				if (Wpo > 0.0) I->WorldPositionOffsetDisableDistance = int32(Wpo * 100.0);
				if (!bOmbre) { I->bCastDynamicShadow = false; I->CastShadow = false; }
				if (!bLumen) { I->bAffectDistanceFieldLighting = false; I->bVisibleInRayTracing = false; I->bAffectDynamicIndirectLighting = false; }
				TArray<FTransform> T;
				for (const auto& V : Poses->AsArray())
				{
					const TArray<double> Q = Nombres(V);
					const double E = Q.Num() > 4 ? Q[4] : 1.0;
					T.Add(FTransform(FRotator(0, Deg(Q[3]), 0), Ue(Q[0], Q[1], Q[2]), FVector(E * (Q.Num() > 5 ? Q[5] : 1.0), E, E)));
				}
				constexpr int32 ParLot = 8000;
				if (bEtale && !bSolide && T.Num() > ParLot)          // grande carte : un champ de canne est posé en plusieurs fois, juste après cette étape
					for (int32 i = 0, k = 0; i < T.Num(); i += ParLot, ++k)
						AFaire.Insert(TFunction<void()>([Cible = TWeakObjectPtr<UInstancedStaticMeshComponent>(I), Part = TArray<FTransform>(T.GetData() + i, FMath::Min(ParLot, T.Num() - i))]
							{ if (Cible.IsValid()) Cible->AddInstances(Part, false, false); }), Rang + k);
				else I->AddInstances(T, false, false);          // repère du porteur
				if (bSolide) I->SetCollisionProfileName(TEXT("BlockAll"));
				I->MarkRenderStateDirty();
				Ism.Add(Nom, I);
			});
	Etaler([this, Tout]
	{
		for (const auto& V : Liste(*Tout, TEXT("lampes")))
		{
			const auto Q = V->AsObject();
			const FVector P = V3(Q->GetArrayField(TEXT("p")));
			UPointLightComponent* L = NewObject<UPointLightComponent>(Porteur, NAME_None, RF_Transient);
			L->SetMobility(EComponentMobility::Movable);
			L->SetupAttachment(Porteur->GetRootComponent());
			L->SetRelativeLocation(Ue(P.X, P.Y, P.Z));
			L->IntensityUnits = ELightUnits::Candelas; L->Intensity = 0.f; L->bUseTemperature = true;
			L->Temperature = float(Nombre(*Q, TEXT("t"), 2200));
			L->AttenuationRadius = float(Nombre(*Q, TEXT("r"), 14.0)) * 100.f;
			L->SourceRadius = 5.f;
			L->MaxDrawDistance = 30000.f; L->MaxDistanceFadeRange = 2000.f;
			L->bAllowMegaLights = true;
			L->RegisterComponent();
			// « jour » : la lumière du dehors renvoyée par les murs et le sol, que les pièces profondes ne reçoivent pas assez ; sans ombre
			const bool bJour = Texte(*Q, TEXT("g")) == TEXT("jour");
			if (bJour) { L->SetCastShadows(false); L->SourceRadius = 60.f; L->SpecularScale = 0.f; }   // pas de lampe fantôme dans les miroirs
			Lampes.Add({ L, float(Nombre(*Q, TEXT("w"), 10.0)), Texte(*Q, TEXT("g")) == TEXT("toujours"), bJour });
		}
		for (const auto& V : Liste(*Tout, TEXT("maisons")))
		{
			const auto Q = V->AsObject();
			Maisons.Add(FBox(V3(Q->GetArrayField(TEXT("min"))), V3(Q->GetArrayField(TEXT("max")))));
		}
		for (const auto& V : Liste(*Tout, TEXT("lieux")))
		{
			const auto Q = V->AsObject();
			const FVector P = V3(Q->GetArrayField(TEXT("p")));
			const FString Nom = Texte(*Q, TEXT("nom"));
			Lieux.Add({ Nom, Texte(*Q, TEXT("texte")), FVector2D(P.X, P.Y), Decouverts.Contains(Nom) });
		}
		for (const auto& V : Liste(*Tout, TEXT("route"))) { const TArray<double> Q = Nombres(V); Route.Add(FVector2D(Q[0], Q[1])); }
		if (!Zone.bMonde)          // dans la grande carte, on va à pied ou en voiture : pas de passages
			for (const auto& V : Liste(*Tout, TEXT("passages")))
			{
				const auto Q = V->AsObject();
				const FVector P = V3(Q->GetArrayField(TEXT("p")));
				Passages.Add({ FVector2D(P.X, P.Y), float(Nombre(*Q, TEXT("rayon"), 8)), Texte(*Q, TEXT("nom")), Texte(*Q, TEXT("carte")), int32(Nombre(*Q, TEXT("lieu"))) });
			}
	});
}

// ------------------------------------------------------------------ la vie
void UVCFleuveSousSysteme::PoserVie(const FJsonObject& O)
{
	const FJsonObject* Tout = &O;
	ParElement(O, TEXT("gens"), [this](const TSharedPtr<FJsonValue>& E)
	{
		USceneComponent* R = Porteur->GetRootComponent();
		const auto Q = E->AsObject();
		const FVector P = V3(Q->GetArrayField(TEXT("p")));
		const float Lacet = Regarde(Nombre(*Q, TEXT("cap")));
		const FString Chaise = Texte(*Q, TEXT("chaise"));
		if (!Chaise.IsEmpty())
			if (UStaticMeshComponent* C = Piece(Chaise, R, FTransform(FRotator(0, Lacet, 0), Ue(P.X, P.Y, P.Z)))) C->LDMaxDrawDistance = 9000.f;
		bool bAssis = false; Q->TryGetBoolField(TEXT("assis"), bAssis);
		if (USkeletalMeshComponent* G = Gens(Texte(*Q, TEXT("perso")), R, Ue(P.X, P.Y, P.Z) + (Chaise.IsEmpty() ? FVector::ZeroVector : FRotator(0, Lacet, 0).RotateVector(FVector(0, -4, 2))), Lacet))
		{
			const FString Nom = FString::Printf(TEXT("A_%s_%s"), *Texte(*Q, TEXT("sexe")), *Texte(*Q, TEXT("clip")));
			if (UAnimSequence* A = Actif<UAnimSequence>(FString::Printf(TEXT("/Game/Passants/Animations/%s/%s.%s"), *Texte(*Q, TEXT("sexe")), *Nom, *Nom))) { G->PlayAnimation(A, true); G->SetPosition(FMath::FRand() * A->GetPlayLength(), false); }
			Fixes.Add({ G, Texte(*Q, TEXT("quand")) });
		}
	});
	ParElement(O, TEXT("marcheurs"), [this](const TSharedPtr<FJsonValue>& E)
	{
		const auto Q = E->AsObject();
		FVCFleuveMarcheur M;
		for (const auto& P : Q->GetArrayField(TEXT("pts"))) { const TArray<double> N = Nombres(P); M.Pts.Add(FVector2D(N[0], N[1])); }
		if (M.Pts.Num() < 2) return;
		M.V = float(Nombre(*Q, TEXT("v"), 1.0));
		M.P = M.Pts[M.Pts.Num() / 2]; M.Vers = M.Pts.Num() / 2 + 1; M.Quand = Texte(*Q, TEXT("quand"));
		M.Z = 7.f;
		M.Corps = Gens(Texte(*Q, TEXT("perso")), Porteur->GetRootComponent(), Ue(M.P.X, M.P.Y, M.Z), 0.f);
		if (!M.Corps.IsValid()) return;
		const FString Sexe = Texte(*Q, TEXT("sexe")), Chien = Texte(*Q, TEXT("chien"));
		const FString Nom = FString::Printf(TEXT("A_%s_%s"), *Sexe, Chien.IsEmpty() ? TEXT("marche") : TEXT("promene_chien"));
		UAnimSequence* A = Actif<UAnimSequence>(FString::Printf(TEXT("/Game/Passants/Animations/%s/%s.%s"), *Sexe, *Nom, *Nom));
		if (A) M.Corps->PlayAnimation(A, true);
		if (!Chien.IsEmpty())
		{
			M.Chien = Animal(Chien, TEXT("sable"), Ue(M.P.X, M.P.Y, M.Z), 0.f);
			if (M.Chien.IsValid()) if (UAnimSequence* Am = Actif<UAnimSequence>(FString::Printf(TEXT("/Game/Animaux/%s/A_%s_marche.A_%s_marche"), *Chien, *Chien, *Chien))) M.Chien->PlayAnimation(Am, true);
		}
		Marcheurs.Add(M);
	});
	ParElement(O, TEXT("chiens"), [this](const TSharedPtr<FJsonValue>& E)
	{
		const auto Q = E->AsObject();
		const FVector P = V3(Q->GetArrayField(TEXT("p")));
		const FString Esp = Texte(*Q, TEXT("espece")), Clip = Texte(*Q, TEXT("clip"));
		if (USkeletalMeshComponent* C = Animal(Esp, Texte(*Q, TEXT("robe")), Ue(P.X, P.Y, P.Z), Regarde(Nombre(*Q, TEXT("cap")))))
			if (UAnimSequence* A = Actif<UAnimSequence>(FString::Printf(TEXT("/Game/Animaux/%s/A_%s_%s.A_%s_%s"), *Esp, *Esp, *Clip, *Esp, *Clip))) C->PlayAnimation(A, true);
	});
	ParElement(O, TEXT("mouettes"), [this](const TSharedPtr<FJsonValue>& E)
	{
		UAnimSequence* Battre = Actif<UAnimSequence>(TEXT("/Game/Animaux/mouette/A_mouette_battement.A_mouette_battement"));
		UAnimSequence* Planer = Actif<UAnimSequence>(TEXT("/Game/Animaux/mouette/A_mouette_plane.A_mouette_plane"));
		const auto Q = E->AsObject();
		FVCFleuveVol V; V.C = V3(Q->GetArrayField(TEXT("c"))); V.R = float(Nombre(*Q, TEXT("r"), 15)); V.V = float(Nombre(*Q, TEXT("v"), 0.25)); V.Phase = FMath::FRand() * 6.28f;
		if (USkeletalMeshComponent* C = Animal(TEXT("mouette"), TEXT("argentee"), Ue(V.C.X, V.C.Y, V.C.Z), 0.f))
		{
			if (UAnimSequence* A = FMath::FRand() < 0.5f ? Battre : Planer) C->PlayAnimation(A, true);
			V.Q = C; Mouettes.Add(V);
		}
	});
	ParElement(O, TEXT("vautours"), [this](const TSharedPtr<FJsonValue>& E)
	{
		const auto Q = E->AsObject();
		const FVector C = V3(Q->GetArrayField(TEXT("c")));
		for (int32 i = 0; i < int32(Nombre(*Q, TEXT("n"), 2)); ++i)
		{
			FVCFleuveVol V; V.C = C + FVector(0, 0, i * 3.0); V.R = float(Nombre(*Q, TEXT("r"), 30)) * (1.f + 0.15f * i); V.V = float(Nombre(*Q, TEXT("v"), 0.12)); V.Phase = i * 2.1f;
			if (UStaticMeshComponent* M = Piece(TEXT("vautour"), Porteur->GetRootComponent(), FTransform(Ue(C.X, C.Y, C.Z)))) { M->bCastDynamicShadow = false; M->CastShadow = false; V.Q = M; Vautours.Add(V); }
		}
	});
	const TSharedRef<FRandomStream> Hasard = MakeShared<FRandomStream>(11);          // le même tirage de bout en bout
	ParElement(O, TEXT("vols"), [this, Hasard](const TSharedPtr<FJsonValue>& E)
	{
		const auto Q = E->AsObject();
		FVCFleuveBande B; B.A = V3(Q->GetArrayField(TEXT("a"))); B.B = V3(Q->GetArrayField(TEXT("b"))); B.V = float(Nombre(*Q, TEXT("v"), 9)); B.T = float(Nombre(*Q, TEXT("t")));
		B.Ism = Copies(TEXT("aigrette_vol"));
		if (!B.Ism.IsValid()) return;
		B.Ism->bCastDynamicShadow = false; B.Ism->CastShadow = false;
		const int32 N = int32(Nombre(*Q, TEXT("n"), 9));
		for (int32 i = 0; i < N; ++i)
		{
			const int32 k = (i + 1) / 2, s = i % 2 ? 1 : -1;          // vol en chevron
			B.Ecarts.Add(FVector(-k * 1.8 + Hasard->FRandRange(-.5f, .5f), s * k * 1.5 + Hasard->FRandRange(-.5f, .5f), Hasard->FRandRange(-.4f, .4f)));
			B.Ism->AddInstance(FTransform(Ue(B.A.X, B.A.Y, B.A.Z)), false);
		}
		Bandes.Add(B);
	});
	ParElement(O, TEXT("betes"), [this, Hasard](const TSharedPtr<FJsonValue>& E)
	{
		USceneComponent* R = Porteur->GetRootComponent();
		const auto Q = E->AsObject();
		FVCFleuveBete B; B.M = Texte(*Q, TEXT("m")); B.P0 = B.P = V3(Q->GetArrayField(TEXT("p")));
		B.Cap0 = B.Cap = float(Nombre(*Q, TEXT("cap"))); B.Fuit = float(Nombre(*Q, TEXT("fuit"), 9)); B.E = float(Nombre(*Q, TEXT("e"), 1)); B.Quand = Texte(*Q, TEXT("quand"));
		Q->TryGetBoolField(TEXT("envol"), B.bEnvol); B.Phase = Hasard->FRandRange(0.f, 30.f);
		B.Corps = Piece(B.M, R, FTransform(FRotator(0, Deg(B.Cap), 0), Ue(B.P.X, B.P.Y, B.P.Z), FVector(B.E)));
		if (!B.Corps.IsValid()) return;
		B.Corps->LDMaxDrawDistance = 16000.f;
		if (B.bEnvol) { B.Vol = Piece(TEXT("aigrette_vol"), R, FTransform(Ue(B.P.X, B.P.Y, B.P.Z))); if (B.Vol.IsValid()) B.Vol->SetVisibility(false); }
		Betes.Add(B);
	});
	// lucioles : des nuées autour de quelques points
	Etaler([this, Tout, Hasard]
	{
		UInstancedStaticMeshComponent* L = Copies(TEXT("luciole"));
		if (!L) return;
		L->bCastDynamicShadow = false; L->CastShadow = false; L->bVisibleInRayTracing = false;
		for (const auto& E : Liste(*Tout, TEXT("lucioles")))
		{
			const TArray<double> Q = Nombres(E);
			for (int32 i = 0; i < int32(Q[4]); ++i)
			{
				const float A = Hasard->FRandRange(0.f, 6.283f), D = FMath::Sqrt(Hasard->FRand()) * float(Q[3]);
				Lucioles.Add({ FVector(Q[0] + D * FMath::Cos(A), Q[1] + D * FMath::Sin(A), Q[2] + Hasard->FRandRange(-0.8f, 1.6f)), float(Hasard->FRandRange(0.f, 100.f)) });
				L->AddInstance(FTransform(Ue(Q[0], Q[1], Q[2])), false);
			}
		}
		L->SetVisibility(false);
		Ism.Add(TEXT("luciole"), L);
	});
	ParElement(O, TEXT("sons"), [this](const TSharedPtr<FJsonValue>& E)
	{
		const auto Q = E->AsObject();
		const FVector P = V3(Q->GetArrayField(TEXT("p")));
		const float Vol = float(Nombre(*Q, TEXT("vol"), 1));
		if (UAudioComponent* C = Son(Texte(*Q, TEXT("nom")), Ue(P.X, P.Y, P.Z), Vol, float(Nombre(*Q, TEXT("rayon"), 4)), float(Nombre(*Q, TEXT("portee"), 20))))
			Sons.Add({ C, Vol, Texte(*Q, TEXT("quand")) });
	});
	// fonds à plat : vent dans la canne, insectes du jour, de la nuit
	Etaler([this]
	{
		for (const TPair<const TCHAR*, const TCHAR*>& F : { TPair<const TCHAR*, const TCHAR*>(TEXT("bayou_feuillage_0"), TEXT("")), { TEXT("bayou_insectes_jour_0"), TEXT("jour") }, { TEXT("bayou_insectes_nuit_0"), TEXT("nuit") } })
			if (UAudioComponent* C = Son(F.Key, FVector::ZeroVector, 0.35f, 0.f, 0.f)) Fonds.Add({ C, 0.35f, F.Value });
		// les nappes de brume du matin sur le fleuve
		Nappes = GetWorld()->SpawnActor<AVCFleuvePorteur>();
	});
	ParElement(O, TEXT("brumes"), [this](const TSharedPtr<FJsonValue>& V)
	{
		const TArray<TSharedPtr<FJsonValue>>& Q = V->AsArray();
		if (!Nappes || Q.Num() < 4) return;
		ULocalFogVolumeComponent* C = NewObject<ULocalFogVolumeComponent>(Nappes, NAME_None, RF_Transient);
		C->SetupAttachment(Nappes->GetRootComponent());
		C->RegisterComponent();
		C->SetWorldLocation(Monde(Q[0]->AsNumber(), Q[1]->AsNumber(), Q[2]->AsNumber()));
		C->SetWorldScale3D(FVector(Q[3]->AsNumber() * 100.0 / ULocalFogVolumeComponent::GetBaseVolumeSize()));
		C->SetHeightFogFalloff(2600.f);
		C->SetFogPhaseG(0.25f);
		C->SetRadialFogExtinction(0.f);
		C->SetHeightFogExtinction(0.f);
		C->SetVisibility(false);
		Brumes.Add(C);
	});
	// le bateau à aubes
	Etaler([this, Tout]
	{
		const TSharedPtr<FJsonObject>* Bt;
		if (!Tout->TryGetObjectField(TEXT("vapeur"), Bt)) return;
		VapeurY = Nombre(**Bt, TEXT("y"), 260); VapeurX0 = Nombre(**Bt, TEXT("x0"), -1500); VapeurX1 = Nombre(**Bt, TEXT("x1"), 1500);
		VapeurV = float(Nombre(**Bt, TEXT("v"), 2.6)); VapeurX = Nombre(**Bt, TEXT("depart"), 0);
		FActorSpawnParameters SP; SP.ObjectFlags |= RF_Transient;
		Vapeur = GetWorld()->SpawnActor<AVCFleuvePorteur>(SP);
		if (Zone.bMonde) Vapeur->SetActorLocationAndRotation(Monde(VapeurX, VapeurY, EauZ), FRotator(0, Zone.Lacet(0.f), 0));
		USceneComponent* Rv = Vapeur->GetRootComponent();
		Piece(TEXT("fv_vapeur"), Rv, FTransform::Identity);
		Roue = Piece(TEXT("fv_vapeur_roue"), Rv, FTransform(FVector(-1990, 0, 150)));
		for (const float X : { -6.f, 4.f })
		{
			UPointLightComponent* Lp = NewObject<UPointLightComponent>(Vapeur, NAME_None, RF_Transient);
			Lp->SetMobility(EComponentMobility::Movable); Lp->SetupAttachment(Rv); Lp->SetRelativeLocation(FVector(X * 100.f, 0, 340));
			Lp->IntensityUnits = ELightUnits::Candelas; Lp->Intensity = 0.f; Lp->bUseTemperature = true; Lp->Temperature = 2300.f; Lp->AttenuationRadius = 2200.f; Lp->CastShadows = false; Lp->MaxDrawDistance = 90000.f;
			Lp->RegisterComponent();
			Lampes.Add({ Lp, 30.f, false });
		}
	});
}

// ------------------------------------------------------------------ les voitures
void UVCFleuveSousSysteme::Garer(FVCFleuveAuto& A, bool bJoueur)
{
	const FVector P = A.V->Position();
	const float Cap = A.V->Cap();
	A.bPhares = NuitEcrite > 0.3f && (bJoueur || &A == &Trafic);
	A.Def->SetBoolField(TEXT("phares"), A.bPhares);
	A.V->Creer(GetWorld(), A.Def, Texte(*A.Def, TEXT("mesh")), P, Cap, bJoueur);
}

void UVCFleuveSousSysteme::PoserAutos(const FJsonObject& O)
{
	const FJsonObject* Tout = &O;
	ParElement(O, TEXT("voitures"), [this](const TSharedPtr<FJsonValue>& E)
	{
		const auto Q = E->AsObject();
		const FVector P = V3(Q->GetArrayField(TEXT("p")));
		FVCFleuveAuto A;
		A.Def = DefAuto(*Q);
		A.V = MakeUnique<FVCVehicule>();
		const float Cap = Deg(Nombre(*Q, TEXT("cap")));          // cap dans la zone
		const FVector Ou = Monde(P.X, P.Y, Sol(P.X, P.Y, 6.0));
		if (!A.V->Creer(GetWorld(), A.Def, Texte(*Q, TEXT("mesh")), Ou, Zone.Lacet(Cap), false)) return;
		// la boîte est posée dans le repère du porteur
		A.Boite = Boite(Zone.Local(A.V->Position()) + FVector(0, 0, 100), FVector(A.V->DemiLongueur(), A.V->DemiLargeur(), 90), FRotator(0, Cap, 0));
		Autos.Add(MoveTemp(A));
	});
	Etaler([this, Tout]
	{
		const TSharedPtr<FJsonObject>* T;
		if (Tout->TryGetObjectField(TEXT("trafic"), T) && Route.Num() > 2)
		{
			TraficVMax = float(Nombre(**T, TEXT("v"), 12));
			Trafic.Def = DefAuto(**T);
			Trafic.V = MakeUnique<FVCVehicule>();
			TraficS = 0.62 * (Route.Num() - 1);
			const FVector2D P = Route[int32(TraficS)];
			if (!Trafic.V->Creer(GetWorld(), Trafic.Def, Texte(**T, TEXT("mesh")), Monde(P.X, P.Y, Sol(P.X, P.Y, 8.0) + 0.2), Zone.Lacet(0.f), false)) Trafic.V.Reset();
		}
	});
}

/** Grande carte : les pièces du sol se chargent après la pose, à l'approche. Ce qui a été posé trop tôt (sur le terrain de la carte, plus
 *  bas) est remis sur le sol du quartier, une fois par seconde, autour du joueur. */
void UVCFleuveSousSysteme::Recaler(float Dt)
{
	if (!Zone.bMonde || !Perso.IsValid() || (TRecale -= Dt) > 0.f) return;
	TRecale = 1.f;
	const FVector Ici = Perso->GetActorLocation();
	auto Cherche = [&](const FVector& P, double& Z)
	{
		return FVector::Dist2D(P, Ici) < 30000.0 && VCZones::SolCharge(GetWorld(), P, TEXT("/Game/Fleuve/"), Perso.Get(), Porteur, 600.0, Z);
	};
	double Z = 0.0;
	for (int32 i = 0; i < Autos.Num(); ++i)
	{
		FVCFleuveAuto& A = Autos[i];
		if (A.bCalee || i == AuVolant || !A.V || !Cherche(A.V->Position(), Z)) continue;
		A.bCalee = true;
		const FVector P = A.V->Position();
		if (FMath::Abs(Z - P.Z) < 3.0) continue;
		if (A.Boite.IsValid()) A.Boite->SetCollisionEnabled(ECollisionEnabled::NoCollision);          // sinon la voiture se poserait sur sa boîte
		A.V->Placer(FVector(P.X, P.Y, Z), A.V->Cap());
		if (A.Boite.IsValid())
		{
			A.Boite->SetWorldLocation(A.V->Position() + FVector(0, 0, 100));
			A.Boite->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
		}
	}
	if (Trafic.V && Cherche(Trafic.V->Position(), Z) && FMath::Abs(Z - Trafic.V->Position().Z) > 60.0)
	{
		const FVector P = Trafic.V->Position();
		Trafic.V->Placer(FVector(P.X, P.Y, Z), Trafic.V->Cap());
	}
	for (FVCFleuveMarcheur& M : Marcheurs)
		if (Cherche(Monde(M.P.X, M.P.Y, M.Z), Z))
			if (const float Zp = float(Plan(FVector(0, 0, Z)).Z); FMath::Abs(Zp - M.Z) > 1.f) M.Z = Zp;
}

void UVCFleuveSousSysteme::TickTrafic(float Dt)
{
	if (!Trafic.V || Dt <= 0.f) return;
	if ((NuitEcrite > 0.3f) != Trafic.bPhares) Garer(Trafic, false);
	const int32 N = Route.Num();
	const int32 i = FMath::Clamp(int32(TraficS), 0, N - 2);
	const FVector2D A = Route[i], B = Route[i + 1];
	const FVector2D D = (B - A).GetSafeNormal() * TraficSens;
	const FVector2D Droite(D.Y, -D.X);
	const FVector2D P = FMath::Lerp(A, B, TraficS - i) + Droite * 1.7;
	// s'arrête derrière le promeneur ou une voiture
	bool bGene = false;
	auto Devant = [&](const FVector& W) { const FVector2D V = FVector2D(Plan(W)) - P; const double S = FVector2D::DotProduct(V, D); return S > 0 && S < 16.0 && FMath::Abs(FVector2D::CrossProduct(V, D)) < 2.4; };
	if (Perso.IsValid() && AuVolant == INDEX_NONE) bGene |= Devant(Perso->GetActorLocation());
	for (const FVCFleuveAuto& Au : Autos) if (Au.V) bGene |= Devant(Au.V->Position());
	TraficV = FMath::FInterpConstantTo(TraficV, bGene ? 0.f : TraficVMax, Dt, bGene ? 7.f : 2.5f);
	const double L = FMath::Max(1.0, FVector2D::Distance(A, B));
	TraficS += TraficSens * TraficV * Dt / L;
	if (TraficS >= N - 1.02 || TraficS <= 0.02) { TraficSens = -TraficSens; TraficS = FMath::Clamp(TraficS, 0.02, N - 1.02); }
	const FVector U = Monde(P.X, P.Y, 0);
	const float Cap = Zone.Lacet(float(FMath::RadiansToDegrees(FMath::Atan2(-D.Y, D.X))));
	Trafic.V->Imposer(Dt, FVector2D(U.X, U.Y), Cap);
	FCollisionQueryParams Q(SCENE_QUERY_STAT(VCFleuveTrafic), false);
	if (Perso.IsValid()) Q.AddIgnoredActor(Perso.Get());
	Trafic.V->Poser(Dt, TraficV > 0.5f ? 0.45f : 0.f, Q);
}

void UVCFleuveSousSysteme::Monter(int32 i)
{
	if (!Autos.IsValidIndex(i) || !Perso.IsValid() || !PC.IsValid()) return;
	AuVolant = i;
	FVCFleuveAuto& A = Autos[i];
	if (A.Boite.IsValid()) A.Boite->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Garer(A, true);
	OeilCap = A.V->Cap(); OeilZ = float(A.V->Position().Z);
	if (!Cam) Cam = GetWorld()->SpawnActor<ACameraActor>();
	Cam->GetCameraComponent()->bConstrainAspectRatio = false;
	Perso->GetCharacterMovement()->DisableMovement();
	Perso->SetActorHiddenInGame(true);
	TArray<AActor*> Enfants; Perso->GetAttachedActors(Enfants, true, true);
	for (AActor* E : Enfants) E->SetActorHiddenInGame(true);
	Perso->SetActorEnableCollision(false);
	Camera(0.f, false);
	PC->SetViewTargetWithBlend(Cam, 0.5f);
	Sonner(TEXT("porte_bois_1"), A.V->Position(), 0.6f, 15.f, 0.7f);
}

void UVCFleuveSousSysteme::Descendre()
{
	if (!Autos.IsValidIndex(AuVolant) || !Perso.IsValid() || !PC.IsValid()) return;
	FVCFleuveAuto& A = Autos[AuVolant];
	const FVector P = A.V->Position();
	const FVector Droite = FRotator(0, A.V->Cap() + 90.f, 0).Vector();
	FCollisionQueryParams Q; Q.AddIgnoredActor(Perso.Get());
	FVector Ou = P - Droite * (A.V->DemiLargeur() + 70.f) + FVector(0, 0, 120);
	if (GetWorld()->OverlapBlockingTestByChannel(Ou, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(34.f, 85.f), Q)) Ou = P + Droite * (A.V->DemiLargeur() + 70.f) + FVector(0, 0, 130);
	AuVolant = INDEX_NONE;
	const float Cap = A.V->Cap();
	Garer(A, false);
	if (A.Boite.IsValid()) { A.Boite->SetWorldLocationAndRotation(A.V->Position() + FVector(0, 0, 100), FRotator(0, Cap, 0)); A.Boite->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics); }
	Perso->SetActorHiddenInGame(false);
	TArray<AActor*> Enfants; Perso->GetAttachedActors(Enfants, true, true);
	for (AActor* E : Enfants) E->SetActorHiddenInGame(false);
	Perso->SetActorEnableCollision(true);
	Perso->TeleportTo(Ou, FRotator(0, Cap, 0), false, true);
	Perso->GetCharacterMovement()->SetMovementMode(MOVE_Falling);
	PC->SetControlRotation(FRotator(-6, Cap, 0));
	PC->SetViewTargetWithBlend(Perso.Get(), 0.35f);
}

/** La même caméra de poursuite que la course (VCObjCourse). */
void UVCFleuveSousSysteme::Camera(float Dt, bool bArriere)
{
	if (!Autos.IsValidIndex(AuVolant) || !Cam) return;
	const FVCVehicule& Moi = *Autos[AuVolant].V;
	const FVector P = Moi.Position();
	const float Va = FMath::Clamp(FMath::Abs(Moi.Allure()) / FVCVehicule::VMax, 0.f, 1.f);
	const float CapCible = Moi.Cap() + (bArriere ? 180.f : 0.f) + Moi.Braquage() * 6.f * Va;
	OeilCap += FMath::FindDeltaAngleDegrees(OeilCap, CapCible) * (Dt > 0.f ? FMath::Min(1.f, Dt * (bArriere ? 14.f : 3.8f)) : 1.f);
	OeilZ = Dt > 0.f ? FMath::FInterpTo(OeilZ, float(P.Z), Dt, 6.f) : float(P.Z);
	const FVector Av = FRotator(0.f, OeilCap, 0.f).Vector();
	const FVector Base(P.X, P.Y, OeilZ);
	const FVector Voulu = Base - Av * (Moi.DemiLongueur() + 390.f + 110.f * Va) + FVector(0, 0, 285.f + 30.f * Va);
	FHitResult H;
	FCollisionQueryParams Q; if (Perso.IsValid()) Q.AddIgnoredActor(Perso.Get());
	FVector Oeil = Voulu;
	if (GetWorld()->SweepSingleByObjectType(H, Base + FVector(0, 0, 235), Voulu, FQuat::Identity, FCollisionObjectQueryParams(ECC_WorldStatic), FCollisionShape::MakeSphere(22.f), Q) && !H.bStartPenetrating)
	{
		Oeil = H.Location;
		if (FVector::Dist2D(Oeil, P) < Moi.DemiLongueur() + 120.f) Oeil = Base - Av * (Moi.DemiLongueur() + 120.f) + FVector(0, 0, 320.f);
	}
	const FVector D = FRotator(0.f, OeilCap + 90.f, 0.f).Vector();
	const float Gronde = FMath::Square(Va) * 1.3f + Moi.Secousse() * 6.f;
	const FVector Sec = D * (FMath::PerlinNoise1D(Horloge * 23.f) * Gronde) + FVector(0, 0, FMath::PerlinNoise1D(Horloge * 31.f + 7.f) * Gronde);
	const FVector But = Base + Av * (320.f + 220.f * Va) + FVector(0, 0, 105);
	Cam->SetActorLocationAndRotation(Oeil + Sec, (But - Oeil).Rotation());
	Cam->GetCameraComponent()->SetFieldOfView(74.f + 16.f * Va);
}

void UVCFleuveSousSysteme::TickConduite(float Dt)
{
	if (!Autos.IsValidIndex(AuVolant) || !PC.IsValid()) return;
	FVCFleuveAuto& A = Autos[AuVolant];
	APlayerController* C = PC.Get();
	if ((NuitEcrite > 0.3f) != A.bPhares && FMath::Abs(A.V->Allure()) < 100.f) Garer(A, true);
	auto K = [C](std::initializer_list<FKey> L) { for (const FKey& X : L) { if (C->IsInputKeyDown(X)) { return 1.f; } } return 0.f; };
	FVCCommandes Cmd;
	Cmd.Gaz = FMath::Max(K({ EKeys::Z, EKeys::W, EKeys::Up }), C->GetInputAnalogKeyState(EKeys::Gamepad_RightTriggerAxis))
		- FMath::Max(K({ EKeys::S, EKeys::Down }), C->GetInputAnalogKeyState(EKeys::Gamepad_LeftTriggerAxis));
	Cmd.Volant = K({ EKeys::D, EKeys::Right }) - K({ EKeys::Q, EKeys::A, EKeys::Left });
	const float Gx = C->GetInputAnalogKeyState(EKeys::Gamepad_LeftX);
	if (FMath::Abs(Gx) > 0.15f) Cmd.Volant = Gx;
	Cmd.bFrein = C->IsInputKeyDown(EKeys::SpaceBar) || C->IsInputKeyDown(EKeys::Gamepad_RightShoulder);
	const bool bArriere = K({ EKeys::C, EKeys::Gamepad_RightThumbstick }) > 0.f;
	if (C->WasInputKeyJustPressed(EKeys::H) || C->WasInputKeyJustPressed(EKeys::Gamepad_LeftThumbstick)) Sonner(TEXT("klaxon_lointain_0"), A.V->Position() + FVector(0, 0, 120), 1.f, 80.f);
	if (IVue >= 0 && Vues[IVue].Action == TEXT("conduit")) Cmd.Gaz = 0.6f;
	TArray<FVCDisque> D;
	for (int32 i = 0; i < Autos.Num(); ++i) if (i != AuVolant && Autos[i].V) Autos[i].V->Disques(D, FVCDisque::Circulation);
	if (Trafic.V) Trafic.V->Disques(D, FVCDisque::Circulation);
	FCollisionQueryParams Q(SCENE_QUERY_STAT(VCFleuveAuto), false);
	if (Perso.IsValid()) Q.AddIgnoredActor(Perso.Get());
	TArray<FVCChoc> Chocs;
	A.V->Conduire(Dt, Cmd, D, Q, Chocs);
	// retourné ou tombé à l'eau : on revient sur la route
	const FVector Pp = Plan(A.V->Position());
	const bool bChezNous = !Zone.bMonde || Zone.Distance(A.V->Position()) <= 0.0;          // parti ailleurs en ville, on n'est pas ramené ici
	if (bChezNous && (C->WasInputKeyJustPressed(EKeys::R) || C->WasInputKeyJustPressed(EKeys::Gamepad_FaceButton_Top) || Pp.Z < EauZ - 0.75))
	{
		double Mieux = 1e12; int32 k = 0;
		for (int32 i = 0; i < Route.Num(); ++i) if (const double Q2 = FVector2D::DistSquared(Route[i], FVector2D(Pp)); Q2 < Mieux) { Mieux = Q2; k = i; }
		A.V->Placer(Monde(Route[k].X, Route[k].Y - 1.6, Sol(Route[k].X, Route[k].Y - 1.6, 8.0) + 0.6), Zone.Lacet(0.f));
	}
	A.V->Poser(Dt, Cmd.Gaz, Q);
	if (Perso.IsValid()) Perso->SetActorLocation(A.V->Position() + FVector(0, 0, 200));
	Camera(Dt, bArriere);
}

FString UVCFleuveSousSysteme::Compteur() const
{
	if (!Autos.IsValidIndex(AuVolant) || IVue >= 0) return FString();
	return FString::Printf(TEXT("%d km/h"), int32(FMath::Abs(Autos[AuVolant].V->Allure()) * 0.036f));
}

void UVCFleuveSousSysteme::Voyager(const FVCFleuvePassage& P)
{
	if (UGameInstance* G = GetWorld()->GetGameInstance())
		if (UVCMenuSousSysteme* M = G->GetSubsystem<UVCMenuSousSysteme>())
		{
			// on rentre à côté de la camionnette de la berge, d'où l'on était parti
			if (P.Carte.Contains(TEXT("L_VieuxCarre")) ? M->VoyagerVers(TEXT("La berge du Mississippi"), 0, VCFleuveBerge::Trottoir, VCFleuveBerge::Regard) : M->Voyager(P.Lieu)) return;
		}
	UGameplayStatics::OpenLevel(GetWorld(), *P.Carte);
}

void UVCFleuveSousSysteme::Actionner()
{
	InviteF.Reset();
	if (!Perso.IsValid() || !PC.IsValid()) return;
	const bool bF = PC->WasInputKeyJustPressed(EKeys::F) || PC->WasInputKeyJustPressed(EKeys::Gamepad_FaceButton_Left);
	const bool bE = PC->WasInputKeyJustPressed(EKeys::E) || PC->WasInputKeyJustPressed(EKeys::Gamepad_FaceButton_Right);
	const FVector J = Plan(AuVolant != INDEX_NONE ? Autos[AuVolant].V->Position() : Perso->GetActorLocation());
	for (const FVCFleuvePassage& P : Passages)
		if (FVector2D::Distance(FVector2D(J), P.P) < P.R)
		{
			InviteF = FString::Printf(TEXT("E  %s"), *P.Nom);
			if (bE) { Voyager(P); return; }
		}
	if (AuVolant != INDEX_NONE)
	{
		if (FMath::Abs(Autos[AuVolant].V->Allure()) < 80.f)
		{
			InviteF += InviteF.IsEmpty() ? TEXT("F  Descendre") : TEXT("     F  Descendre");
			if (bF) Descendre();
		}
		return;
	}
	for (int32 i = 0; i < Autos.Num(); ++i)
		if (FVector::Dist2D(Autos[i].V->Position(), Perso->GetActorLocation()) < 330.f)
		{
			InviteF += InviteF.IsEmpty() ? TEXT("F  Prendre le volant") : TEXT("     F  Prendre le volant");
			if (bF) Monter(i);
			return;
		}
}

// ------------------------------------------------------------------ ce qui bouge
void UVCFleuveSousSysteme::TickBetes(float Dt, const FVector& J)
{
	const bool bNuit = NuitEcrite > 0.5f;
	const bool bCrepuscule = Heure < 8.f || Heure > 17.f;
	for (FVCFleuveBete& B : Betes)
	{
		if (!B.Corps.IsValid()) continue;
		const bool bHeure = B.Quand.IsEmpty() || (B.Quand == TEXT("jour") && !bNuit) || (B.Quand == TEXT("nuit") && bNuit) || (B.Quand == TEXT("crepuscule") && bCrepuscule);
		const double DJ = FVector::Dist2D(B.P, J);
		if (!bHeure) { B.Corps->SetVisibility(false); if (B.Vol.IsValid()) B.Vol->SetVisibility(false); continue; }
		if (DJ > 180.0 && B.Etat == 0) { B.Corps->SetVisibility(true); continue; }
		B.T += Dt;
		const FVector Loin = (B.P - J).GetSafeNormal2D();
		const bool bTortue = B.M == TEXT("tortue"), bGrand = B.M == TEXT("biche") || B.M == TEXT("cerf");
		float Z = float(B.P.Z), Tangage = 0.f;
		if (B.Etat == 0)
		{
			B.Cap = B.Cap0 + (B.M == TEXT("alligator") || bTortue || B.M == TEXT("vautour") ? 0.f : 0.9f * FMath::Sin(FMath::FloorToFloat((Horloge + B.Phase) / 9.f) * 2.4f));
			if (B.Fuit > 0.f && DJ < B.Fuit) { B.Etat = 1; B.T = 0.f; B.Cap = FMath::Atan2(Loin.Y, Loin.X); if (B.bEnvol) Sonner(TEXT("bayou_envol_0"), Monde(B.P.X, B.P.Y, B.P.Z), 0.8f, 45.f); else if (bTortue) Sonner(TEXT("bayou_plouf_0"), Monde(B.P.X, B.P.Y, B.P.Z), 0.6f, 20.f); }
		}
		else if (B.Etat == 1)
		{
			if (B.bEnvol && B.Vol.IsValid())          // l'échassier s'envole : la silhouette ailes ouvertes monte et s'éloigne
			{
				const FVector V(FMath::Cos(B.Cap) * 7.0, FMath::Sin(B.Cap) * 7.0, FMath::Max(0.6, 3.2 - B.T * 0.5));
				B.P += V * Dt;
				B.Vol->SetRelativeLocationAndRotation(Ue(B.P.X, B.P.Y, B.P.Z + 0.6), FRotator(12, Deg(B.Cap), 0));
				if (B.T > 14.f) { B.Etat = 2; B.T = 0.f; }
			}
			else if (bTortue)
			{
				B.P += FVector(FMath::Cos(B.Cap), FMath::Sin(B.Cap), 0) * (0.5 * Dt);
				Z = float(B.P0.Z) - 0.4f * B.T * B.T; Tangage = -FMath::Min(35.f, B.T * 40.f);
				if (B.T > 1.5f) { B.Etat = 2; B.T = 0.f; }
			}
			else
			{
				const float V = bGrand ? 7.5f : 3.0f, F = bGrand ? 1.7f : 3.4f, Hs = bGrand ? 0.5f : 0.09f;
				B.P += FVector(FMath::Cos(B.Cap), FMath::Sin(B.Cap), 0) * (V * Dt);
				const float A = FMath::Frac(B.T * F);
				B.P.Z = Sol(B.P.X, B.P.Y, B.P.Z + 3.0);
				Z = float(B.P.Z) + 4.f * Hs * A * (1.f - A); Tangage = (bGrand ? 12.f : 5.f) * (1.f - 2.f * A);
				if (B.T > 5.f) { B.Etat = 2; B.T = 0.f; }
			}
		}
		else if (B.T > 60.f && FVector::Dist2D(B.P0, J) > B.Fuit + 40.0) { B.Etat = 0; B.T = 0.f; B.P = B.P0; Z = float(B.P0.Z); }
		const bool bVole = B.bEnvol && B.Etat == 1;
		B.Corps->SetVisibility(B.Etat == 0 || (B.Etat == 1 && !B.bEnvol));
		if (B.Vol.IsValid()) B.Vol->SetVisibility(bVole);
		if (B.Etat == 0 || (B.Etat == 1 && !B.bEnvol)) B.Corps->SetRelativeLocationAndRotation(Ue(B.P.X, B.P.Y, Z), FRotator(Tangage, Deg(B.Cap), 0));
	}
}

void UVCFleuveSousSysteme::TickVie(float Dt)
{
	const FVector J = Perso.IsValid() ? Plan(Perso->GetActorLocation()) : FVector(1e6, 1e6, 0);
	const bool bNuit = NuitEcrite > 0.5f;
	for (FVCFleuveGens& G : Fixes)
		if (G.Q.IsValid()) G.Q->SetVisibility(G.Quand.IsEmpty() || (G.Quand == TEXT("jour")) != bNuit);
	for (FVCFleuveMarcheur& M : Marcheurs)
	{
		const bool bVu = M.Quand != TEXT("jour") || !bNuit;
		if (M.Corps.IsValid()) M.Corps->SetVisibility(bVu);
		if (M.Chien.IsValid()) M.Chien->SetVisibility(bVu);
		const FVector2D D = M.Pts[M.Vers] - M.P;
		const double L = D.Size(), Pas = M.V * Dt;
		const FVector2D Dir = L > 1e-3 ? D / L : FVector2D(1, 0);
		if (L <= Pas) { if (M.Vers + M.Sens < 0 || M.Vers + M.Sens >= M.Pts.Num()) M.Sens = -M.Sens; M.Vers += M.Sens; }
		else M.P += Dir * Pas;
		M.Cap = float(FMath::FixedTurn(M.Cap, Regarde(FMath::Atan2(Dir.Y, Dir.X)), 200.f * Dt));
		M.Z = FMath::FInterpTo(M.Z, Sol(M.P.X, M.P.Y, M.Z + 1.2), Dt, 10.f);
		if (M.Corps.IsValid()) M.Corps->SetRelativeLocationAndRotation(Ue(M.P.X, M.P.Y, M.Z), FRotator(0, M.Cap, 0));
		if (M.Chien.IsValid()) M.Chien->SetRelativeLocationAndRotation(Ue(M.P.X, M.P.Y, M.Z) + FRotator(0, M.Cap, 0).RotateVector(FVector(-70, 35, 0)), FRotator(0, M.Cap, 0));
	}
	for (FVCFleuveVol& V : Mouettes)
	{
		if (!V.Q.IsValid()) continue;
		V.Q->SetVisibility(!bNuit);
		const float A = Horloge * V.V + V.Phase;
		const FVector P = V.C + FVector(V.R * FMath::Cos(A), 0.7 * V.R * FMath::Sin(A), 1.8 * FMath::Sin(A * 2.3f));
		const float Cap = FMath::Atan2(0.7f * FMath::Cos(A), -FMath::Sin(A));
		V.Q->SetRelativeLocationAndRotation(Ue(P.X, P.Y, P.Z), FRotator(0, Regarde(Cap), 0));
	}
	for (FVCFleuveVol& V : Vautours)
	{
		if (!V.Q.IsValid()) continue;
		V.Q->SetVisibility(!bNuit);
		const float A = Horloge * V.V + V.Phase;
		const FVector P = V.C + FVector(V.R * FMath::Cos(A), V.R * FMath::Sin(A), 3.0 * FMath::Sin(A * 0.7f));
		V.Q->SetRelativeLocationAndRotation(Ue(P.X, P.Y, P.Z), FRotator(0, Deg(A + HALF_PI), 14.f));
	}
	for (FVCFleuveBande& B : Bandes)
	{
		if (!B.Ism.IsValid()) continue;
		B.Ism->SetVisibility(!bNuit);
		B.T += Dt;
		const FVector D = B.B - B.A;
		const double L = D.Size(), S = FMath::Fmod(B.T * B.V, L);
		const FVector Dir = D / L, Cote(-Dir.Y, Dir.X, 0);
		const float Cap = FMath::Atan2(Dir.Y, Dir.X);
		TArray<FTransform> T;
		for (int32 i = 0; i < B.Ecarts.Num(); ++i)
		{
			const FVector E = B.Ecarts[i];
			const FVector P = B.A + Dir * (S + E.X) + Cote * E.Y + FVector(0, 0, E.Z + 0.5 * FMath::Sin(B.T * 1.3 + i));
			T.Add(FTransform(FRotator(0, Deg(Cap), 0), Ue(P.X, P.Y, P.Z)));
		}
		B.Ism->BatchUpdateInstancesTransforms(0, T, false, true, false);
	}
	TickBetes(Dt, J);
	if (UInstancedStaticMeshComponent* L = Ism.FindRef(TEXT("luciole")))
	{
		const bool bVu = NuitEcrite > 0.25f;
		L->SetVisibility(bVu);
		if (bVu && Lucioles.Num())
		{
			TArray<FTransform> T; T.Reserve(Lucioles.Num());
			for (const FVCFleuveLuciole& F : Lucioles)
			{
				const float H = Horloge * 0.6f + F.Phase;
				const FVector P = F.P + FVector(1.1 * FMath::Sin(H * 0.7f) + 0.4 * FMath::Sin(H * 1.9f), 1.1 * FMath::Cos(H * 0.83f), 0.5 * FMath::Sin(H * 1.3f));
				const float Eclat = FMath::Max(0.f, FMath::Sin(H * 2.2f + F.Phase * 3.f));          // elles clignotent
				T.Add(FTransform(FRotator::ZeroRotator, Ue(P.X, P.Y, P.Z), FVector(Eclat > 0.35f ? Eclat : 0.001f)));
			}
			L->BatchUpdateInstancesTransforms(0, T, false, true, false);
		}
	}
}

void UVCFleuveSousSysteme::TickVapeur(float Dt, const FVector& J)
{
	if (!Vapeur) return;
	VapeurX += VapeurV * Dt;
	if (VapeurX > VapeurX1) VapeurX = VapeurX0;
	Vapeur->SetActorLocationAndRotation(Monde(VapeurX, VapeurY, EauZ + 0.04 * FMath::Sin(Horloge * 0.9f)), FRotator(0.25f * FMath::Sin(Horloge * 0.7f), Zone.Lacet(0.f), 0));
	if (Roue.IsValid()) Roue->AddLocalRotation(FRotator(-38.f * Dt, 0, 0));
	if ((Corne -= Dt) < 0.f)
	{
		Corne = FMath::FRandRange(55.f, 140.f);
		Sonner(TEXT("corne_bateau_1"), Monde(VapeurX, VapeurY, EauZ + 12.45), 1.f, 900.f);
	}
}

// ------------------------------------------------------------------ titres, sons
float UVCFleuveSousSysteme::TitreAlpha() const { return FMath::SmoothStep(0.f, 1.f, TTitre) * (1.f - FMath::SmoothStep(5.f, 6.5f, TTitre)); }

void UVCFleuveSousSysteme::TickLieux(float Dt)
{
	TTitre += Dt;
	if (IVue >= 0 || !Perso.IsValid() || TTitre < 6.5f || Horloge < 3.f) return;
	const FVector2D J = FVector2D(Plan(Perso->GetActorLocation()));
	for (FVCFleuveLieu& L : Lieux)
		if (!L.bVu && FVector2D::Distance(J, L.P) < 14.0)
		{
			L.bVu = true; ++Trouves; Decouverts.Add(L.Nom);
			Titre = L.Nom; SousTitre = FString::Printf(TEXT("%s   (%d / %d)"), *L.Texte, Trouves, Lieux.Num()); TTitre = 0.f;
			break;
		}
}

void UVCFleuveSousSysteme::TickSons(float Dt)
{
	const bool bNuit = NuitEcrite > 0.5f;
	for (TArray<FVCFleuveSon>* L : { &Sons, &Fonds })
		for (FVCFleuveSon& S : *L)
			if (S.C.IsValid() && !S.Quand.IsEmpty()) S.C->SetVolumeMultiplier(S.Vol * FMath::Max(0.001f, (S.Quand == TEXT("nuit")) == bNuit ? 1.f : 0.f));
	if (Zone.bMonde && PC.IsValid() && PC->PlayerCameraManager)
	{
		// les fonds à plat (canne, insectes) ne se spatialisent pas : dans la grande carte ils s'éteignent à 80 m de la zone
		const float K = 1.f - FMath::Clamp(float(Zone.Distance(PC->PlayerCameraManager->GetCameraLocation())) / 80.f, 0.f, 1.f);
		for (FVCFleuveSon& S : Fonds)
			if (S.C.IsValid()) S.C->SetVolumeMultiplier(S.Vol * FMath::Max(0.001f, S.Quand.IsEmpty() || (S.Quand == TEXT("nuit")) == bNuit ? K : 0.f));
	}
	if ((ProchainCri -= Dt) > 0.f || !PC.IsValid() || !PC->PlayerCameraManager) return;
	ProchainCri = FMath::FRandRange(1.5f, 7.f);
	if (Zone.bMonde && Zone.Distance(PC->PlayerCameraManager->GetCameraLocation()) > 40.0) return;          // les cris d'oiseaux ne suivent pas en ville
	static const TCHAR* JOUR[] = { TEXT("moqueur_0"), TEXT("moqueur_2"), TEXT("bayou_cardinal_0"), TEXT("tourterelle_1"), TEXT("cigale_seule_0"), TEXT("cigale_seule_2"), TEXT("bayou_cardinal_1"), TEXT("chien_lointain_1"), TEXT("mouette_1"), TEXT("bayou_pic_0") };
	static const TCHAR* NUIT[] = { TEXT("bayou_ouaouaron_0"), TEXT("bayou_ouaouaron_1"), TEXT("bayou_chouette_0"), TEXT("chien_lointain_0"), TEXT("bayou_plouf_0"), TEXT("bayou_chouette_1") };
	const TCHAR* N = bNuit ? NUIT[FMath::RandRange(0, 5)] : JOUR[FMath::RandRange(0, 9)];
	const float A = FMath::FRand() * TWO_PI, D = FMath::FRandRange(1500.f, 5000.f);
	Sonner(N, PC->PlayerCameraManager->GetCameraLocation() + FVector(D * FMath::Cos(A), D * FMath::Sin(A), 400), 0.6f, 70.f);
}

// ------------------------------------------------------------------ heure du jour
void UVCFleuveSousSysteme::TickHeure(float Dt)
{
	UWorld* W = GetWorld();
	UMaterialParameterCollectionInstance* IV = MpcVille ? W->GetParameterCollectionInstance(MpcVille) : nullptr;
	float Lue = 0.f;
	if (IV) IV->GetScalarParameterValue(TEXT("Nuit"), Lue);
	if (Zone.bMonde) { TickHeureMonde(Lue); return; }
	if (NuitEcrite >= 0.f && FMath::Abs(Lue - NuitEcrite) > 0.4f && IVue < 0) ReglerHeure(Lue > 0.5f ? 21.f : 9.5f);          // touche N, menu « Moment »
	if (PC->WasInputKeyJustPressed(EKeys::T) || PC->WasInputKeyJustPressed(EKeys::Gamepad_DPad_Right))
	{
		const float Passages_[] = { 6.8f, 9.5f, 13.f, 17.6f, 18.55f, 21.f };
		float S = 6.8f;
		for (float P : Passages_) if (P > Heure + 0.2f) { S = P; break; }
		ReglerHeure(S);
		Titre = FString::Printf(TEXT("%d h %02d"), int32(Heure), int32(FMath::Frac(Heure) * 60)); SousTitre = TEXT("Le temps passe sur le fleuve."); TTitre = 0.f;
	}
	// le soleil se lève à l'est (+x) et passe du côté du fleuve : les façades qui le regardent sont éclairées
	const float A = (Heure - 6.25f) / 12.5f * PI;
	const FVector DS = FVector(FMath::Cos(A), -0.55f * FMath::Sin(A), 0.80f * FMath::Sin(A)).GetSafeNormal();
	const float Site = FMath::RadiansToDegrees(FMath::Asin(DS.Z));
	const float HN = Heure < 12.f ? Heure + 24.f : Heure;
	const float B = FMath::Clamp((HN - 18.2f) / 13.f, 0.04f, 0.96f) * PI;
	const FVector DL = FVector(FMath::Cos(B), -0.85f * FMath::Sin(B), 0.62f * FMath::Sin(B) + 0.06f).GetSafeNormal();
	const bool bLune = Site < -4.f;
	const float Nuit = Courbe({ { 5.7f, 1.f }, { 6.6f, 0.f }, { 18.6f, 0.f }, { 19.3f, 1.f } }, Heure);
	const UVCMeteoSousSysteme* Meteo = UVCMeteoSousSysteme::Obtenir(this);
	const bool bMeteo = Meteo && Meteo->GetChoix() > 0;
	const float Rouge = bMeteo ? 0.f : Courbe({ { 17.6f, 0.f }, { 18.1f, 0.55f }, { 18.45f, 1.f }, { 18.75f, 1.f }, { 19.2f, 0.f } }, Heure);
	const float Matin = bMeteo ? 0.f : Courbe({ { 5.f, 0.f }, { 5.8f, 1.f }, { 7.6f, 1.f }, { 8.8f, 0.f } }, Heure);
	if (UDirectionalLightComponent* S = Soleil.Get())
	{
		S->SetWorldRotation((-(bLune ? DL : DS)).Rotation());
		S->SetIntensity(bLune ? 0.34f * FMath::SmoothStep(4.f, 9.f, -Site) : FMath::Max(0.02f, 10.f * FMath::SmoothStep(-1.5f, 7.f, Site)));
		S->SetLightColor(bLune ? FLinearColor(0.62f, 0.76f, 1.f)
			: FMath::Lerp(FMath::Lerp(FLinearColor(1.f, 0.975f, 0.94f), FLinearColor(0.84f, 0.90f, 1.f), Matin), FLinearColor(1.f, 0.47f, 0.21f), Rouge));
	}
	if (USkyAtmosphereComponent* S = Atmo.Get())          // couchant rouge orangé sur le fleuve
		S->SetSkyLuminanceFactor(FMath::Lerp(FLinearColor::White, FLinearColor(1.20f, 0.54f, 0.38f), Rouge));
	if (USkyLightComponent* S = Ciel.Get()) S->SetIntensity(FMath::Lerp(1.15f, 1.5f, Nuit));
	if (UExponentialHeightFogComponent* F = Brume.Get(); F && !bMeteo)
	{
		// brume de fleuve au petit matin, air clair à midi, voile doré le soir
		F->SetFogDensity(Courbe({ { 4.f, 0.014f }, { 6.8f, 0.024f }, { 8.f, 0.008f }, { 9.f, 0.0045f }, { 12.f, 0.0035f }, { 16.f, 0.004f }, { 18.5f, 0.010f }, { 21.f, 0.008f } }, Heure));
		F->SetStartDistance(Courbe({ { 4.f, 900.f }, { 7.f, 2500.f }, { 10.f, 6000.f }, { 17.f, 5000.f }, { 19.f, 2500.f } }, Heure));
	}
	const float Nappe = bMeteo ? 0.f : Courbe({ { 4.f, 0.f }, { 5.5f, 1.f }, { 7.4f, 1.f }, { 9.f, 0.f } }, Heure);
	for (const TWeakObjectPtr<ULocalFogVolumeComponent>& C : Brumes)
		if (C.IsValid())
		{
			C->SetVisibility(Nappe > 0.01f);
			C->SetRadialFogExtinction(1.05f * Nappe);
			C->SetHeightFogExtinction(3.4f * Nappe);
			C->SetFogAlbedo(FLinearColor(0.60f, 0.70f, 0.88f));                     // une brume de fleuve est blanche et froide, pas dorée
			C->SetFogEmissive(FLinearColor(0.050f, 0.070f, 0.105f) * Nappe);
		}
	if (IV && (FMath::Abs(Nuit - NuitEcrite) > 0.003f || NuitEcrite < 0.f)) { IV->SetScalarParameterValue(TEXT("Nuit"), Nuit); NuitEcrite = Nuit; }
	else if (!IV) NuitEcrite = Nuit;
	if (UStaticMeshComponent* E = Etoiles.Get())
	{
		UMaterialInstanceDynamic* M = Cast<UMaterialInstanceDynamic>(E->GetMaterial(0));
		if (!M) M = E->CreateDynamicMaterialInstance(0);
		if (M) M->SetVectorParameterValue(TEXT("LuneDir"), FLinearColor(DL.X, DL.Y, DL.Z, 0));
	}
	const FVector Oeil = PC->PlayerCameraManager ? Plan(PC->PlayerCameraManager->GetCameraLocation()) : FVector::ZeroVector;
	bool bDedans = false;
	for (const FBox& M : Maisons) bDedans |= M.IsInsideOrOn(Oeil);
	Dedans = IVue >= 0 ? (bDedans ? 1.f : 0.f) : FMath::FInterpTo(Dedans, bDedans ? 1.f : 0.f, FApp::GetDeltaTime(), 1.6f);
	const float Soir = Courbe({ { 5.9f, 1.f }, { 6.9f, 0.f }, { 17.7f, 0.f }, { 18.7f, 1.f } }, Heure);
	for (FVCFleuveLampe& L : Lampes)
		if (L.L.IsValid()) L.L->SetIntensity(L.bJour ? (1.f - Nuit) * L.W * 5.f : L.bToujours ? L.W * FMath::Lerp(2.5f, 5.f, Soir) : Soir * L.W * 5.f);
	if (Etalon)
	{
		FPostProcessSettings& S = Etalon->Settings;
		S.bOverride_AutoExposureMethod = S.bOverride_AutoExposureBias = true;
		S.AutoExposureMethod = AEM_Manual;
		const float Dehors = Courbe({ { 5.2f, 11.4f }, { 6.1f, 12.4f }, { 6.9f, 11.2f }, { 8.f, 9.85f }, { 12.f, 10.5f }, { 16.5f, 10.8f }, { 17.8f, 11.7f }, { 18.5f, 12.4f }, { 19.1f, 11.9f }, { 19.8f, 11.1f }, { 21.f, 10.8f } }, Heure);
		const float Int = Courbe({ { 5.f, 11.0f }, { 9.f, 12.25f }, { 17.f, 12.25f }, { 21.f, 10.5f } }, Heure);          // les pièces n'ont que leurs fenêtres
		// sous la voûte de l'allée, l'œil s'ouvre
		const float Sous = SousLAllee(Allee, Oeil) * (1.f - Nuit);
		Voute = IVue >= 0 ? Sous : FMath::FInterpTo(Voute, Sous, FApp::GetDeltaTime(), 1.2f);
		S.AutoExposureBias = FMath::Lerp(Dehors - 0.3f * Rouge, Int, Dedans) + .9f * Voute + CVarExpo.GetValueOnGameThread();
		// dedans, les reflets sont éclairés au point touché : les miroirs montrent la pièce, et non sa maquette grossière
		S.bOverride_LumenRayLightingMode = S.bOverride_LumenMaxReflectionBounces = bDedans;
		S.LumenRayLightingMode = ELumenRayLightingModeOverride::HitLightingForReflections;
		S.LumenMaxReflectionBounces = 2;
		S.bOverride_LumenSkylightLeaking = true; S.LumenSkylightLeaking = 0.05f;
		S.bOverride_BloomIntensity = true; S.BloomIntensity = FMath::Lerp(0.5f, 0.75f, Nuit);
		// au couchant, seuls le ciel et l'eau restent rouges (M_FCouchant) ; dedans, rien ne change
		if (Couchant)
		{
			const float Force = Rouge * (1.f - Dedans);
			Couchant->SetScalarParameterValue(TEXT("Force"), Force);
			S.AddBlendable(Couchant.Get(), Force > 0.002f ? 1.f : 0.f);
		}
		S.bOverride_WhiteTemp = true; S.WhiteTemp = FMath::Lerp(Courbe({ { 6.f, 5600.f }, { 7.3f, 5500.f }, { 8.f, 6400.f }, { 12.f, 6450.f }, { 17.5f, 7400.f }, { 18.5f, 8200.f }, { 19.f, 6600.f }, { 22.f, 5900.f } }, Heure), 6700.f, Dedans);
	}
}

// ------------------------------------------------------------------ heure du jour dans la grande carte
// Le soleil, le ciel, la brume, l'heure et le temps sont ceux de la ville ; la zone suit : lampes le soir, exposition dans les pièces.
void UVCFleuveSousSysteme::TickHeureMonde(float Nuit)
{
	// le matin le jour, le soir la nuit ; l'heure (les bêtes du crépuscule) n'est reprise que quand la ville change de moment
	if (NuitEcrite < 0.f || (NuitEcrite > 0.5f) != (Nuit > 0.5f)) Heure = Nuit > 0.5f ? 21.f : 9.5f;
	NuitEcrite = Nuit;
	const FVector Oeil = PC->PlayerCameraManager ? Plan(PC->PlayerCameraManager->GetCameraLocation()) : FVector::ZeroVector;
	bool bDedans = false;
	for (const FBox& M : Maisons) bDedans |= M.IsInsideOrOn(Oeil);
	Dedans = IVue >= 0 ? (bDedans ? 1.f : 0.f) : FMath::FInterpTo(Dedans, bDedans ? 1.f : 0.f, FApp::GetDeltaTime(), 1.6f);
	for (FVCFleuveLampe& L : Lampes)
		if (L.L.IsValid()) L.L->SetIntensity(L.bJour ? (1.f - Nuit) * L.W * 5.f : L.bToujours ? L.W * FMath::Lerp(2.5f, 5.f, Nuit) : Nuit * L.W * 5.f);
	if (Etalon)
	{
		Etalon->BlendWeight = Dedans;          // dehors, rien n'est pris à la ville
		FPostProcessSettings& S = Etalon->Settings;
		S.bOverride_AutoExposureMethod = S.bOverride_AutoExposureBias = true;
		S.AutoExposureMethod = AEM_Manual;
		S.AutoExposureBias = FMath::Lerp(12.25f, 10.5f, Nuit) + CVarExpo.GetValueOnGameThread();
		S.bOverride_LumenRayLightingMode = S.bOverride_LumenMaxReflectionBounces = bDedans;
		S.LumenRayLightingMode = ELumenRayLightingModeOverride::HitLightingForReflections;
		S.LumenMaxReflectionBounces = 2;
		S.bOverride_WhiteTemp = true; S.WhiteTemp = 6700.f;
	}
	// sous la voûte de l'allée, l'œil s'ouvre
	const float Sous = SousLAllee(Allee, Oeil) * (1.f - Nuit);
	Voute = IVue >= 0 ? Sous : FMath::FInterpTo(Voute, Sous, FApp::GetDeltaTime(), 1.2f);
	Ombrer(0.9f * Voute * (1.f - Dedans));
}

// Plus clair sous les arbres sans prendre l'exposition du monde : un gain de couleur (en IL), sans effet ailleurs.
void UVCFleuveSousSysteme::Ombrer(float IL)
{
	if (!Ombrage) return;
	FPostProcessSettings& S = Ombrage->Settings;
	S.bOverride_ColorGain = IL > 0.01f;
	const float G = FMath::Pow(2.f, IL);
	S.ColorGain = FVector4(G, G, G, 1.f);
}

// ------------------------------------------------------------------ départ et boucle
void UVCFleuveSousSysteme::OnWorldBeginPlay(UWorld& W)
{
	Super::OnWorldBeginPlay(W);
	if (!VCZones::Ici(&W, TEXT("fleuve"), TEXT("L_RouteFleuve"), Zone)) return;
	// tout de suite : le sol et l'eau de la grande carte se voient de loin, avant la pose du décor
	VCZones::Placer(W, TEXT("/Game/Fleuve/Materiaux/MPC_Fleuve.MPC_Fleuve"), Zone);
	float H = 0.f;
	if (FParse::Value(FCommandLine::Get(), TEXT("VCFleuveHeure="), H)) Heure = H;
	FParse::Value(FCommandLine::Get(), TEXT("VCFleuveEssai="), Dossier);
	if (!Zone.bMonde || !Dossier.IsEmpty()) Poser();          // grande carte : à l'approche (Tick)
}

void UVCFleuveSousSysteme::Poser()
{
	UWorld& W = *GetWorld();
	const double D0 = FPlatformTime::Seconds();
	bEtale = Zone.bMonde && Dossier.IsEmpty();
	Donnees = Json(FPaths::ProjectDir() / TEXT("Data/fleuve/fleuve.json"));
	if (!Donnees.IsValid() && Zone.bMonde)
	{
		bIllisible = true;          // la zone ne se pose pas, sans plus
		UE_LOG(LogVCFleuve, Warning, TEXT("Data/fleuve/fleuve.json illisible : zone non posée"));
		return;
	}
	FActorSpawnParameters SP; SP.ObjectFlags |= RF_Transient;
	Porteur = W.SpawnActor<AVCFleuvePorteur>(SP);
	Porteur->SetActorTransform(Zone.T);
	if (!Donnees.IsValid()) { UE_LOG(LogVCFleuve, Error, TEXT("Data/fleuve/fleuve.json illisible")); return; }
	// niveau du fleuve et voûte de l'allée, dans le plan ; sans ces champs, les valeurs de la carte à part
	EauZ = -0.45; Allee = FVCFleuveAllee();
	const TSharedPtr<FJsonObject>* Bloc;
	if (Donnees->TryGetObjectField(TEXT("matiere_sol"), Bloc)) EauZ = Nombre(**Bloc, TEXT("eau_z"), EauZ);
	if (Donnees->TryGetObjectField(TEXT("voute"), Bloc))
	{
		Allee.X = Nombre(**Bloc, TEXT("x"), Allee.X); Allee.Y0 = Nombre(**Bloc, TEXT("y0"), Allee.Y0); Allee.Y1 = Nombre(**Bloc, TEXT("y1"), Allee.Y1);
		Allee.Demi = Nombre(**Bloc, TEXT("demi"), Allee.Demi); Allee.Bord = Nombre(**Bloc, TEXT("bord"), Allee.Bord); Allee.Z = Nombre(**Bloc, TEXT("z"), Allee.Z);
	}
	PoserBoites(*Donnees);          // tout de suite : le menu peut poser le joueur sur un ponton ou un plancher
	if (bEtale) Precharger(*Donnees);
	PoserDecor(*Donnees);
	PoserVie(*Donnees);
	PoserAutos(*Donnees);
	Etaler([this, D0]
	{
		UWorld& Carte = *GetWorld();
		FActorSpawnParameters Jetable; Jetable.ObjectFlags |= RF_Transient;
		MpcVille = Actif<UMaterialParameterCollection>(TEXT("/Game/Ville/Materiaux/MPC_Ville.MPC_Ville"));
		if (!Zone.bMonde)          // sur sa carte, le ciel de la zone ; dans la grande carte, on n'y touche pas
		{
			for (TActorIterator<ADirectionalLight> It(&Carte); It; ++It) Soleil = Cast<UDirectionalLightComponent>(It->GetLightComponent());
			for (TActorIterator<ASkyLight> It(&Carte); It; ++It) Ciel = It->GetLightComponent();
			for (TActorIterator<AExponentialHeightFog> It(&Carte); It; ++It) Brume = It->GetComponent();
			for (TActorIterator<ASkyAtmosphere> It(&Carte); It; ++It) Atmo = It->GetComponent();
			for (TActorIterator<AStaticMeshActor> It(&Carte); It; ++It) if (const UMaterialInterface* M = It->GetStaticMeshComponent()->GetMaterial(0); M && M->GetName().Contains(TEXT("CielEtoile"))) Etoiles = It->GetStaticMeshComponent();
		}
		Etalon = Carte.SpawnActor<APostProcessVolume>(Jetable);
		Etalon->bUnbound = true;
		if (Zone.bMonde) Etalon->BlendWeight = 0.f;
		if (!Zone.bMonde)
			if (UMaterialInterface* M = Actif<UMaterialInterface>(TEXT("/Game/Fleuve/Materiaux/M_FCouchant.M_FCouchant"))) Couchant = UMaterialInstanceDynamic::Create(M, this);
		// le niveau de l'eau que le couchant laisse rouge
		if (Couchant) Couchant->SetScalarParameterValue(TEXT("NiveauEau"), float(EauZ * 100.0));
		Carte.RemovePostProcessVolume(Etalon); Etalon->Priority = 0.7f; Carte.InsertPostProcessVolume(Etalon);
		if (Zone.bMonde)
		{
			Ombrage = Carte.SpawnActor<APostProcessVolume>(Jetable);
			Ombrage->bUnbound = true;
			Carte.RemovePostProcessVolume(Ombrage); Ombrage->Priority = 0.69f; Carte.InsertPostProcessVolume(Ombrage);
		}
		if (UGameViewportClient* V = Carte.GetGameViewport())
		{
			SAssignNew(Ecran, SVCFleuveEcran, this);
			V->AddViewportWidgetContent(Ecran.ToSharedRef(), 25);
		}
		if (!Dossier.IsEmpty())
		{
			if (TSharedPtr<FJsonObject> Vj = Json(FPaths::ProjectDir() / TEXT("Data/fleuve/vues.json")); Vj.IsValid())
				for (const auto& E : Vj->GetArrayField(TEXT("vues")))
				{
					const auto Q = E->AsObject();
					FVue& X = Vues.AddDefaulted_GetRef();
					X.Nom = Texte(*Q, TEXT("nom")); X.P = V3(Q->GetArrayField(TEXT("p"))); X.Action = Texte(*Q, TEXT("action"));
					X.Cap = float(Nombre(*Q, TEXT("cap"))); X.Tangage = float(Nombre(*Q, TEXT("tangage"))); X.Heure = float(Nombre(*Q, TEXT("heure"), 10));
					X.Champ = float(Nombre(*Q, TEXT("champ"), 75)); X.Duree = float(Nombre(*Q, TEXT("duree"), 5)); X.Pluie = float(Nombre(*Q, TEXT("pluie"), -1)); X.Bateau = Nombre(*Q, TEXT("bateau"), -1e9);
				}
			FString Seules;
			if (FParse::Value(FCommandLine::Get(), TEXT("VCFleuveVues="), Seules, false))
			{
				TArray<FString> N; Seules.ParseIntoArray(N, TEXT(","));
				Vues.RemoveAll([&](const FVue& X) { return !N.Contains(X.Nom); });
			}
		}
		int32 NbCopies = 0;
		for (const auto& P : Ism) NbCopies += P.Value->GetInstanceCount();
		UE_LOG(LogVCFleuve, Display, TEXT("route du fleuve posée en %.2f s : %d lots, %d copies, %d bêtes, %d lampes, %d voitures"), FPlatformTime::Seconds() - D0, Ism.Num(), NbCopies, Betes.Num(), Lampes.Num(), Autos.Num());
	});
}

// les maillages, personnages et sons de la zone, chargés en tâche de fond avant la pose (grande carte)
void UVCFleuveSousSysteme::Precharger(const FJsonObject& O)
{
	TArray<FSoftObjectPath> L;
	auto Ajoute = [&L](const FString& Chemin) { L.AddUnique(FSoftObjectPath(Chemin)); };
	auto Personne = [&Ajoute](const FString& N) { if (!N.IsEmpty()) Ajoute(FString::Printf(TEXT("/Game/Passants/Personnages/%s/SKM_%s_v0.SKM_%s_v0"), *N, *N, *N)); };
	auto Bete = [&Ajoute](const FString& E) { if (!E.IsEmpty()) Ajoute(FString::Printf(TEXT("/Game/Animaux/%s/SK_%s.SK_%s"), *E, *E, *E)); };
	const TSharedPtr<FJsonObject>* C;
	if (O.TryGetObjectField(TEXT("copies"), C))
		for (const auto& Paire : (*C)->Values) Ajoute(Ressource(FString(*Paire.Key)));
	for (const TCHAR* N : { TEXT("aigrette_vol"), TEXT("luciole"), TEXT("vautour"), TEXT("fv_vapeur"), TEXT("fv_vapeur_roue") }) Ajoute(Ressource(N));
	for (const auto& E : Liste(O, TEXT("gens")))
	{
		const auto Q = E->AsObject();
		Personne(Texte(*Q, TEXT("perso")));
		if (const FString Chaise = Texte(*Q, TEXT("chaise")); !Chaise.IsEmpty()) Ajoute(Ressource(Chaise));
	}
	for (const auto& E : Liste(O, TEXT("marcheurs"))) { const auto Q = E->AsObject(); Personne(Texte(*Q, TEXT("perso"))); Bete(Texte(*Q, TEXT("chien"))); }
	for (const auto& E : Liste(O, TEXT("chiens"))) Bete(Texte(*E->AsObject(), TEXT("espece")));
	Bete(TEXT("mouette"));
	for (const auto& E : Liste(O, TEXT("betes"))) Ajoute(Ressource(Texte(*E->AsObject(), TEXT("m"))));
	for (const auto& E : Liste(O, TEXT("sons")))
	{
		const FString N = Texte(*E->AsObject(), TEXT("nom"));
		Ajoute(FString::Printf(TEXT("/Game/Sons/%s.%s"), *N, *N));
	}
	Prepare = UAssetManager::GetStreamableManager().RequestAsyncLoad(MoveTemp(L));
}

void UVCFleuveSousSysteme::Etaler(TFunction<void()> F)
{
	if (bEtale) AFaire.Add(MoveTemp(F));
	else F();
}

void UVCFleuveSousSysteme::ParElement(const FJsonObject& O, const TCHAR* Nom, TFunction<void(const TSharedPtr<FJsonValue>&)> F)
{
	for (const TSharedPtr<FJsonValue>& E : Liste(O, Nom)) Etaler([F, E] { F(E); });
}

// les étapes de pose qui tiennent dans le budget de l'image (une au moins)
void UVCFleuveSousSysteme::Avancer(double Budget)
{
	if (Prepare.IsValid() && Prepare->IsLoadingInProgress()) return;
	const double Fin = FPlatformTime::Seconds() + Budget;
	do
	{
		const TFunction<void()> F = MoveTemp(AFaire[Rang++]);
		F();
	}
	while (Rang < AFaire.Num() && FPlatformTime::Seconds() < Fin);
	if (Rang >= AFaire.Num()) { AFaire.Empty(); Rang = 0; }
}

// les porteurs d'une zone retirée sont vidés composant par composant, puis détruits
void UVCFleuveSousSysteme::Vider(double Budget)
{
	const double Fin = FPlatformTime::Seconds() + Budget;
	while (ARetirer.Num() && FPlatformTime::Seconds() < Fin)
	{
		if (AActor* A = ARetirer.Last().Get())
		{
			TArray<UActorComponent*> Morceaux;
			A->GetComponents(Morceaux);
			for (UActorComponent* C : Morceaux)
				if (C != A->GetRootComponent())
				{
					C->DestroyComponent();
					if (FPlatformTime::Seconds() >= Fin) return;
				}
			A->Destroy();
		}
		ARetirer.Pop();
	}
}

void UVCFleuveSousSysteme::Retirer()
{
	UWorld* W = GetWorld();
	if (UGameViewportClient* V = W->GetGameViewport(); V && Ecran.IsValid()) V->RemoveViewportWidgetContent(Ecran.ToSharedRef());
	Ecran.Reset();
	if (Prepare.IsValid())
	{
		if (Prepare->IsLoadingInProgress()) Prepare->CancelHandle(); else Prepare->ReleaseHandle();
		Prepare.Reset();
	}
	AFaire.Empty(); Rang = 0; Donnees.Reset();
	for (TArray<FVCFleuveSon>* L : { &Sons, &Fonds })
		for (FVCFleuveSon& S : *L)
			if (S.C.IsValid()) S.C->Stop();
	for (FVCFleuveAuto& A : Autos) A.V.Reset();
	Trafic.V.Reset();
	if (Etalon) Etalon->Destroy();
	if (Ombrage) Ombrage->Destroy();
	if (Porteur) ARetirer.Emplace(Porteur.Get());
	if (Vapeur) ARetirer.Emplace(Vapeur.Get());
	if (Nappes) ARetirer.Emplace(Nappes.Get());
	Porteur = nullptr; Vapeur = nullptr; Nappes = nullptr; Etalon = nullptr; Ombrage = nullptr;
	Ism.Empty(); Lampes.Empty(); Lieux.Empty(); Maisons.Empty(); Brumes.Empty(); Fixes.Empty(); Marcheurs.Empty(); Mouettes.Empty(); Vautours.Empty();
	Bandes.Empty(); Betes.Empty(); Lucioles.Empty(); Autos.Empty(); Passages.Empty(); Sons.Empty(); Fonds.Empty(); Route.Empty();
	Trafic = FVCFleuveAuto(); TraficS = 0.0; TraficSens = 1; TraficV = 0.f;
	NuitEcrite = -1.f; Dedans = 0.f; Voute = 0.f; InviteF.Reset();
	UE_LOG(LogVCFleuve, Display, TEXT("route du fleuve retirée (le joueur est loin)"));
}

void UVCFleuveSousSysteme::Deinitialize()
{
	if (UWorld* W = GetWorld()) if (UGameViewportClient* V = W->GetGameViewport(); V && Ecran.IsValid()) V->RemoveViewportWidgetContent(Ecran.ToSharedRef());
	Ecran.Reset();
	AFaire.Empty();
	if (Prepare.IsValid())
	{
		if (Prepare->IsLoadingInProgress()) Prepare->CancelHandle(); else Prepare->ReleaseHandle();
		Prepare.Reset();
	}
	for (FVCFleuveAuto& A : Autos) A.V.Reset();
	Trafic.V.Reset();
	Super::Deinitialize();
}

void UVCFleuveSousSysteme::Tick(float Dt)
{
	Super::Tick(Dt);
	UWorld* W = GetWorld();
	if (!W->HasBegunPlay()) return;
	if (Zone.bMonde)          // posée à l'approche, retirée au loin, le tout sur plusieurs images
	{
		Vider(0.002);
		const APlayerController* Qui = W->GetFirstPlayerController();
		const APawn* Pion = Qui ? Qui->GetPawn() : nullptr;
		if (!Pion) return;
		const FVector Ou = Pion->GetActorLocation();
		const double D = Zone.Distance(Ou);
		if (!Porteur && !bIllisible && D < Zone.Rayon) Poser();
		// une voiture d'ici emmenée ailleurs reste tant qu'on est auprès d'elle
		else if (Porteur && D > Zone.Rayon + 200.0 && AuVolant == INDEX_NONE && Dossier.IsEmpty()
			&& !Autos.ContainsByPredicate([&Ou](const FVCFleuveAuto& A) { return A.V && FVector::Dist2D(A.V->Position(), Ou) < 30000.0; })) Retirer();
		if (AFaire.Num()) { Avancer(D < 150.0 ? 0.03 : 0.004); return; }
	}
	if (!Porteur) return;
	Dt = FMath::Min(Dt, 0.1f);
	Horloge += Dt;
	PC = W->GetFirstPlayerController();
	Perso = PC.IsValid() ? Cast<ACharacter>(PC->GetPawn()) : nullptr;
	if (!PC.IsValid() || !PC->PlayerCameraManager) return;
	TickEssai(Dt);
	TickEssaiDepart(Dt);
	TickHeure(Dt);
	Actionner();
	TickConduite(Dt);
	Recaler(Dt);
	TickTrafic(Dt);
	TickVie(Dt);
	TickVapeur(Dt, Perso.IsValid() ? Plan(Perso->GetActorLocation()) : FVector::ZeroVector);
	TickLieux(Dt);
	TickSons(Dt);
}

// essai de l'aller-retour depuis la ville (VCFleuveDepart) : arrivé, on capture, on va au bout ouest et on rentre
void UVCFleuveSousSysteme::TickEssaiDepart(float Dt)
{
	using namespace VCFleuveEssaiDepart;
	if (VCFleuveEssaiDepart::Dossier().IsEmpty() || (Etape != 2 && Etape != 3) || !Perso.IsValid() || Passages.IsEmpty()) return;
#if WITH_EDITOR
	if (Horloge < 300.f && FAssetCompilingManager::Get().GetNumRemainingAssets() > 0) return;
#endif
	UVCMenuSousSysteme* M = GetWorld()->GetGameInstance()->GetSubsystem<UVCMenuSousSysteme>();
	if (M && !M->Jouable()) { TDepart = 0.f; return; }
	const float Avant = TDepart;
	TDepart += Dt;
	if (Etape == 2 && Avant < 3.f && TDepart >= 3.f) PC->ConsoleCommand(TEXT("DisableAllScreenMessages"));
	if (Etape == 2 && Avant < 10.f && TDepart >= 10.f)
	{
		FScreenshotRequest::RequestScreenshot(VCFleuveEssaiDepart::Dossier() / TEXT("22_arrivee_route.png"), true, false);
		const FVector P = Plan(Perso->GetActorLocation());
		UE_LOG(LogVCFleuve, Display, TEXT("essai du départ : arrivé en %.0f %.0f %.1f"), P.X, P.Y, P.Z);
	}
	if (Etape == 2 && TDepart >= 12.f)
	{
		Etape = 3; TDepart = 0.f;
		const FVCFleuvePassage& P = Passages[0];
		Perso->TeleportTo(Ue(P.P.X, P.P.Y, Sol(P.P.X, P.P.Y, 8.0) + 1.1), FRotator(0, 180, 0), false, true);
		PC->SetControlRotation(FRotator(-8.f, 180, 0));
	}
	else if (Etape == 3 && Avant < 4.f && TDepart >= 4.f)
	{
		UE_LOG(LogVCFleuve, Display, TEXT("essai du départ : au bout ouest, invite « %s »"), *InviteF);
		FScreenshotRequest::RequestScreenshot(VCFleuveEssaiDepart::Dossier() / TEXT("22b_bout_ouest.png"), true, false);
	}
	else if (Etape == 3 && TDepart >= 6.f) { Etape = 4; Voyager(Passages[0]); }
}

// ------------------------------------------------------------------ essai automatique : captures et mesures
void UVCFleuveSousSysteme::TickEssai(float Dt)
{
	if (Dossier.IsEmpty() || Horloge < 16.0 || !Vues.Num() || !Perso.IsValid()) return;
#if WITH_EDITOR
	// en « -game » sur le contenu non cuit : pas de capture tant que des matières ou des maillages se préparent (5 minutes au plus)
	if (IVue < 0 && Horloge < 300.f && FAssetCompilingManager::Get().GetNumRemainingAssets() > 0) return;
#endif
	TVue += Dt;
	TPose += Dt;
	auto Pose = [&](int32 k)
	{
		if (AuVolant != INDEX_NONE) Descendre();
		IVue = k; TVue = 0.f; TPose = 0.f; SommeDt = SommeGpu = 0.f; NbDt = 0; bPris = false;
		const FVue& X = Vues[k];
		if (X.Bateau > -1e8) VapeurX = X.Bateau;
		ReglerHeure(X.Heure);
		if (X.Pluie >= 0.f)          // indice dans Data/meteo.json ; pas enregistré comme choix du joueur
			if (UVCMeteoSousSysteme* M = UVCMeteoSousSysteme::Obtenir(this)) M->Choisir(int32(X.Pluie), true, false);
		if (X.Action.IsEmpty())          // caméra libre ; le promeneur, caché, attend derrière pour que l'ombre et le chargement suivent
		{
			if (!Cam) Cam = GetWorld()->SpawnActor<ACameraActor>();
			Cam->GetCameraComponent()->SetFieldOfView(X.Champ); Cam->GetCameraComponent()->bConstrainAspectRatio = false;
			Cam->SetActorLocationAndRotation(Monde(X.P.X, X.P.Y, X.P.Z), FRotator(X.Tangage, Zone.Lacet(-X.Cap), 0));
			Perso->SetActorHiddenInGame(true);
			TArray<AActor*> Enfants; Perso->GetAttachedActors(Enfants, true, true);
			for (AActor* E : Enfants) E->SetActorHiddenInGame(true);
			Perso->GetCharacterMovement()->DisableMovement();
			Perso->SetActorEnableCollision(false);
			Perso->SetActorLocation(Monde(X.P.X, X.P.Y, X.P.Z) - FRotator(0, Zone.Lacet(-X.Cap), 0).Vector() * 300.0);
			PC->SetViewTarget(Cam);
			return;
		}
		Perso->SetActorHiddenInGame(false);
		TArray<AActor*> Enfants; Perso->GetAttachedActors(Enfants, true, true);
		for (AActor* E : Enfants) E->SetActorHiddenInGame(false);
		Perso->SetActorEnableCollision(true);
		Perso->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
		PC->SetViewTarget(Perso.Get());
		PC->SetControlRotation(FRotator(X.Tangage ? X.Tangage : -9.f, Zone.Lacet(-X.Cap), 0));
		Perso->TeleportTo(Monde(X.P.X, X.P.Y, X.P.Z + 0.95), FRotator(0, Zone.Lacet(-X.Cap), 0), false, true);
		if (X.Action == TEXT("conduit"))
		{
			double Mieux = 1e12; int32 q = INDEX_NONE;
			for (int32 i = 0; i < Autos.Num(); ++i) if (const double D = FVector::Dist2D(Autos[i].V->Position(), Monde(X.P.X, X.P.Y, 0)); D < Mieux) { Mieux = D; q = i; }
			if (q != INDEX_NONE) Monter(q);
		}
	};
	if (IVue < 0) { PC->ConsoleCommand(TEXT("DisableAllScreenMessages")); Pose(0); return; }
	const FVue& X = Vues[IVue];
	if (X.Action == TEXT("marche"))
	{
		Perso->AddMovementInput(FRotator(0, Zone.Lacet(-X.Cap), 0).Vector(), 1.f);
		if (int32(TPose) != int32(TPose - Dt))
		{
			const FVector P = Plan(Perso->GetActorLocation());
			UE_LOG(LogVCFleuve, Display, TEXT("essai %s %.0f s : joueur %.2f %.2f %.2f"), *X.Nom, TPose, P.X, P.Y, P.Z);
		}
	}
	if (TVue > X.Duree * 0.5f && !bPris) { SommeDt += FApp::GetDeltaTime(); SommeGpu += FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles()); ++NbDt; }
	if (TVue > X.Duree && !bPris)
	{
		bPris = true;
		FScreenshotRequest::RequestScreenshot(Dossier / (X.Nom + TEXT(".png")), true, false);
		const FVector P = Plan(AuVolant != INDEX_NONE ? Autos[AuVolant].V->Position() : Perso->GetActorLocation());
		Mesures += FString::Printf(TEXT("%s\t%.1f ms\tGPU %.1f ms\tjoueur %.2f %.2f %.2f\n"), *X.Nom, 1000.f * SommeDt / FMath::Max(1, NbDt), SommeGpu / FMath::Max(1, NbDt), P.X, P.Y, P.Z);
		FFileHelper::SaveStringToFile(Mesures, *(Dossier / TEXT("mesures.txt")), FFileHelper::EEncodingOptions::ForceUTF8);
		return;
	}
	if (bPris && TVue > X.Duree + 0.6f)
	{
		if (IVue + 1 < Vues.Num()) { Pose(IVue + 1); return; }
		UE_LOG(LogVCFleuve, Display, TEXT("essai fini"));
		FPlatformMisc::RequestExit(false, TEXT("VCFleuve"));
	}
}
