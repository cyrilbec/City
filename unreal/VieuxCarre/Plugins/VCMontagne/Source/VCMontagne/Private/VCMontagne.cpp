// Zone montagneuse : voir VCMontagne.h et docs/MONTAGNE.md.
#include "VCMontagne.h"
#include "VCMontagneDepart.h"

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
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SkyAtmosphereComponent.h"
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
#include "HAL/FileManager.h"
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

IMPLEMENT_MODULE(FDefaultModuleImpl, VCMontagne)
DEFINE_LOG_CATEGORY_STATIC(LogVCMontagne, Log, All);

static TAutoConsoleVariable<float> CVarFuite(TEXT("vc.montagne.fuite"), 1.f, TEXT("Montagne, grande carte : part du ciel qui passe entre les feuilles (1 = comme sur sa carte)."));
static TAutoConsoleVariable<float> CVarExpo(TEXT("vc.montagne.expo"), 0.f, TEXT("Montagne : décalage d'exposition (IL)."));
static FAutoConsoleCommandWithWorldAndArgs CmdHeure(TEXT("vc.montagne.heure"), TEXT("Montagne : règle l'heure (0 à 24)."), FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& A, UWorld* W)
{
	if (UVCMontagneSousSysteme* S = W ? W->GetSubsystem<UVCMontagneSousSysteme>() : nullptr; S && A.Num()) S->ReglerHeure(FCString::Atof(*A[0]));
}));

static FAutoConsoleCommandWithWorldAndArgs CmdLot(TEXT("vc.montagne.lot"), TEXT("Montagne : vc.montagne.lot <prefixe> <vis|rt|ombre|vent> <0|1> (comparaisons de fluidité)."), FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& A, UWorld* W)
{
	if (UVCMontagneSousSysteme* S = W ? W->GetSubsystem<UVCMontagneSousSysteme>() : nullptr; S && A.Num() > 2) S->ReglerLot(A[0], A[1], FCString::Atoi(*A[2]) != 0);
}));

namespace
{
	// Réglages propres à cette carte, rendus en la quittant (mesurés le 26/12 : ensemble, environ 2 ms par image).
	// Les ombres de nuages sont peintes sur les lointains (ombres de la matière) : la carte d'ombres des nuages ne sert pas ;
	// la brume volumétrique n'éclaire que quelques rayons : une grille deux fois plus large ne se voit pas.
	const TCHAR* const ReglagesCarte[][2] = {
		{ TEXT("r.VolumetricCloud.ShadowMap"), TEXT("0") }, { TEXT("r.VolumetricFog.GridPixelSize"), TEXT("16") }, { TEXT("r.VolumetricFog.GridSizeZ"), TEXT("96") },
		// derrière la caméra, le lancer de rayons s'arrête à 70 m au lieu de 300 (aucune différence visible dans les captures)
		{ TEXT("r.RayTracing.Culling.Radius"), TEXT("7000") } };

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
	/** « mt_xxx » (la montagne), « xxx » (le bayou) ou chemin complet /Game/... */
	FString Ressource(const FString& Nom)
	{
		if (Nom.StartsWith(TEXT("/Game/"))) return Nom + TEXT(".") + FPaths::GetBaseFilename(Nom);
		return FString::Printf(TEXT("/Game/%s/Maillages/SM_%s.SM_%s"), Nom.StartsWith(TEXT("mt_")) ? TEXT("Montagne") : TEXT("Bayou"), *Nom, *Nom);
	}
	float Regarde(double CapPlan) { return float(-FMath::RadiansToDegrees(CapPlan) - 90.0); }          // un personnage regarde +Y
	float Deg(double CapPlan) { return float(-FMath::RadiansToDegrees(CapPlan)); }
	bool Commence(const FString& N, std::initializer_list<const TCHAR*> P) { for (const TCHAR* Q : P) if (N.StartsWith(Q)) return true; return false; }
	/** Le point du plan est-il au-dessus du lac aux Corbeaux ? Dans le contour s'il y en a un (nombre impair de bords croisés), sinon dans l'ellipse. */
	bool DansLeLac(const FVCMontLac& L, const FVector& P)
	{
		if (L.Contour.Num() > 2)
		{
			bool bDans = false;
			for (int32 i = 0, j = L.Contour.Num() - 1; i < L.Contour.Num(); j = i++)
			{
				const FVector2D& M = L.Contour[i];
				const FVector2D& N = L.Contour[j];
				if ((M.Y > P.Y) != (N.Y > P.Y) && P.X < (N.X - M.X) * (P.Y - M.Y) / (N.Y - M.Y) + M.X) bDans = !bDans;
			}
			return bDans;
		}
		const double C = FMath::Cos(FMath::DegreesToRadians(L.Cap)), S = FMath::Sin(FMath::DegreesToRadians(L.Cap));
		const double X = P.X - L.X, Y = P.Y - L.Y, U = X * C + Y * S, V = -X * S + Y * C;
		return FMath::Square(U / L.A) + FMath::Square(V / L.B) < 1.0;
	}

	class SVCMontEcran : public SLeafWidget
	{
	public:
		SLATE_BEGIN_ARGS(SVCMontEcran) {}
		SLATE_END_ARGS()
		void Construct(const FArguments&, UVCMontagneSousSysteme* S) { Moi = S; SetVisibility(EVisibility::HitTestInvisible); FVCHabillage::Obtenir().Charger(); }
		virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(1920, 1080); }
		virtual bool ComputeVolatility() const override { return true; }
		virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&, FSlateWindowElementList& L, int32 C, const FWidgetStyle&, bool) const override
		{
			const UVCMontagneSousSysteme* S = Moi.Get();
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
			return C + 4;
		}
		TWeakObjectPtr<UVCMontagneSousSysteme> Moi;
	};
}

AVCMontagnePorteur::AVCMontagnePorteur()
{
	PrimaryActorTick.bCanEverTick = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Racine"));
	RootComponent->SetMobility(EComponentMobility::Movable);
}

bool UVCMontagneSousSysteme::ShouldCreateSubsystem(UObject* Outer) const
{
	FVCZone Z;          // sa carte, ou la grande carte si Data/zones.json place la zone « montagne »
	return VCZones::Ici(Cast<UWorld>(Outer), TEXT("montagne"), TEXT("L_Montagne"), Z);
}

TStatId UVCMontagneSousSysteme::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UVCMontagneSousSysteme, STATGROUP_Tickables); }

// ------------------------------------------------------------------ briques
UStaticMeshComponent* UVCMontagneSousSysteme::Piece(const FString& Nom, USceneComponent* Parent, const FTransform& T)
{
	UStaticMesh* M = Actif<UStaticMesh>(Ressource(Nom));
	if (!M) { UE_LOG(LogVCMontagne, Warning, TEXT("maillage absent : %s"), *Nom); return nullptr; }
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

/** Un lot de copies d'un maillage, réglé d'après la famille de son nom. */
UInstancedStaticMeshComponent* UVCMontagneSousSysteme::Copies(const FString& Nom, const TArray<FTransform>& T, const TArray<float>* Teintes)
{
	UStaticMesh* M = Actif<UStaticMesh>(Ressource(Nom));
	if (!M) { UE_LOG(LogVCMontagne, Warning, TEXT("maillage absent : %s"), *Nom); return nullptr; }
	UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(Porteur, NAME_None, RF_Transient);
	C->SetMobility(EComponentMobility::Movable);
	C->SetStaticMesh(M);
	C->SetGenerateOverlapEvents(false);
	C->SetCanEverAffectNavigation(false);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	const bool bArbre = Commence(Nom, { TEXT("mt_sapin"), TEXT("mt_pin"), TEXT("mt_feuillu"), TEXT("mt_jeune"), TEXT("mt_chandelle") });
	const bool bLoin = Commence(Nom, { TEXT("mt_loin"), TEXT("mt_paroi_loin") });
	const bool bHerbe = Commence(Nom, { TEXT("mt_touffe"), TEXT("mt_herbe"), TEXT("mt_fleurs"), TEXT("mt_jonc"), TEXT("mt_feuilles"), TEXT("mt_litiere") });
	const bool bPlante = Commence(Nom, { TEXT("mt_fougere"), TEXT("mt_arbuste") });
	const bool bCail = Commence(Nom, { TEXT("mt_caillou"), TEXT("mt_galet"), TEXT("mt_branches"), TEXT("mt_racine") });
	const bool bDur = !bArbre && !bLoin && !bHerbe && !bPlante && !bCail;          // rochers, troncs, bâtiments
	if (bHerbe || bCail || bPlante) C->bVisibleInRayTracing = false;
	if (bHerbe || bLoin) { C->bAffectDistanceFieldLighting = false; C->bAffectDynamicIndirectLighting = false; }
	if (bLoin) { C->bVisibleInRayTracing = false; C->SetCastShadow(false); }
	if (bHerbe) { C->SetCastShadow(Nom.StartsWith(TEXT("mt_jonc"))); C->SetCullDistances(9000, 11000); }
	if (bPlante) C->SetCullDistances(20000, 24000);
	if (bCail) C->SetCullDistances(11000, 14000);          // des pierres de quelques décimètres : invisibles au-delà
	if (Nom.StartsWith(TEXT("mt_caillou_c")) || Nom.StartsWith(TEXT("mt_racine"))) { C->SetCullDistances(6000, 7500); C->bAffectDistanceFieldLighting = false; }
	if (Commence(Nom, { TEXT("mt_roc") })) C->SetCullDistances(17000, 21000);          // les blocs du torrent, par milliers
	if (bArbre || bPlante) { C->WorldPositionOffsetDisableDistance = bArbre ? 9000 : 4000; C->ShadowCacheInvalidationBehavior = EShadowCacheInvalidationBehavior::Rigid; }
	if (bHerbe) C->WorldPositionOffsetDisableDistance = 3500;
	const bool bEau = Commence(Nom, { TEXT("mt_flume") });          // l'eau du bief du moulin
	if (bEau) { C->SetCastShadow(false); C->bVisibleInRayTracing = false; C->bAffectDistanceFieldLighting = false; }
	if (bDur && !bEau && !Nom.StartsWith(TEXT("mt_panneau")))
	{
		C->SetCollisionProfileName(TEXT("BlockAll"));
		C->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	}
	C->SetupAttachment(Porteur->GetRootComponent());
	C->NumCustomDataFloats = Teintes ? 1 : 0;
	C->AddInstances(T, false, false);
	if (Teintes && Teintes->Num() == T.Num()) C->PerInstanceSMCustomData = *Teintes;
	C->RegisterComponent();
	NbCopies += T.Num();
	return C;
}

UBoxComponent* UVCMontagneSousSysteme::Boite(const FVector& Centre, const FVector& Demi, const FRotator& R)
{
	UBoxComponent* B = NewObject<UBoxComponent>(Porteur, NAME_None, RF_Transient);
	B->SetMobility(EComponentMobility::Movable);
	B->InitBoxExtent(Demi);
	B->SetCollisionProfileName(TEXT("BlockAll"));
	B->SetGenerateOverlapEvents(false);
	B->SetCanEverAffectNavigation(false);
	B->SetupAttachment(Porteur->GetRootComponent());
	B->SetRelativeLocationAndRotation(Centre, R);
	B->RegisterComponent();
	return B;
}

USkeletalMeshComponent* UVCMontagneSousSysteme::Gens(const FString& Nom, const FVector& P, float Lacet)
{
	USkeletalMesh* M = Actif<USkeletalMesh>(FString::Printf(TEXT("/Game/Passants/Personnages/%s/SKM_%s_v0.SKM_%s_v0"), *Nom, *Nom, *Nom));
	if (!M) { UE_LOG(LogVCMontagne, Warning, TEXT("personnage absent : %s"), *Nom); return nullptr; }
	USkeletalMeshComponent* C = NewObject<USkeletalMeshComponent>(Porteur, NAME_None, RF_Transient);
	C->SetMobility(EComponentMobility::Movable);
	C->SetSkeletalMeshAsset(M);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetGenerateOverlapEvents(false);
	C->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	C->bEnableUpdateRateOptimizations = true;
	C->LDMaxDrawDistance = 20000.f;
	C->SetupAttachment(Porteur->GetRootComponent());
	C->SetRelativeLocationAndRotation(P, FRotator(0, Lacet, 0));
	C->RegisterComponent();
	for (int32 i = 0; i < 9; ++i) C->SetCustomPrimitiveDataFloat(i, 1.f);          // teintes d'origine
	return C;
}

UAudioComponent* UVCMontagneSousSysteme::Son(const FString& Nom, const FVector& P, float Volume, float Rayon, float Portee)
{
	const TCHAR* D = Nom.StartsWith(TEXT("mt_")) ? TEXT("/Game/Montagne/Sons") : TEXT("/Game/Sons");
	USoundBase* S = Actif<USoundBase>(FString::Printf(TEXT("%s/%s.%s"), D, *Nom, *Nom));
	if (!S) { UE_LOG(LogVCMontagne, Warning, TEXT("son absent : %s"), *Nom); return nullptr; }
	if (USoundWave* W = Cast<USoundWave>(S)) W->bLooping = true;          // en mémoire seulement
	UAudioComponent* C = NewObject<UAudioComponent>(Porteur, NAME_None, RF_Transient);
	C->SetSound(S);
	C->SetupAttachment(Porteur->GetRootComponent());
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

void UVCMontagneSousSysteme::Sonner(const FString& Nom, const FVector& P, float Volume, float Portee)
{
	USoundBase* S = Actif<USoundBase>(FString::Printf(TEXT("/Game/Sons/%s.%s"), *Nom, *Nom));
	if (!S) return;
	USoundAttenuation* At = NewObject<USoundAttenuation>(Porteur);
	FSoundAttenuationSettings& R = At->Attenuation;
	R.bAttenuate = R.bSpatialize = true; R.AttenuationShapeExtents = FVector(800.f, 0, 0); R.FalloffDistance = Portee * 100.f;
	UGameplayStatics::PlaySoundAtLocation(this, S, P, Volume, FMath::FRandRange(0.95f, 1.05f), 0.f, At);
}

/** Dessus du sol (ou d'un plancher) sous le point du plan, cherché depuis Haut (m) sur 12 m. */
float UVCMontagneSousSysteme::Sol(double X, double Y, double Haut) const
{
	FHitResult H;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(VCMontSol), true);
	if (Perso.IsValid()) Q.AddIgnoredActor(Perso.Get());
	return GetWorld()->LineTraceSingleByObjectType(H, Monde(X, Y, Haut), Monde(X, Y, Haut - 12.0), FCollisionObjectQueryParams(ECC_WorldStatic), Q) ? float(Plan(H.ImpactPoint).Z) : float(Haut - 1.0);
}

/** Grande carte : les pièces du sol se chargent après la pose, à l'approche. Voiture et marcheurs posés trop tôt (sur le terrain de la
 *  carte, plus bas) sont remis sur le sol du quartier, une fois par seconde, autour du joueur. */
void UVCMontagneSousSysteme::Recaler(float Dt)
{
	if (!Zone.bMonde || !Perso.IsValid() || (TRecale -= Dt) > 0.f) return;
	TRecale = 1.f;
	const FVector Ici = Perso->GetActorLocation();
	auto Cherche = [&](const FVector& P, double& Z)
	{
		return FVector::Dist2D(P, Ici) < 30000.0 && VCZones::SolCharge(GetWorld(), P, TEXT("/Game/Montagne/"), Perso.Get(), Porteur, 5000.0, Z);
	};
	double Z = 0.0;
	if (Auto && !bAutoCalee && Cherche(Auto->Position(), Z))
	{
		bAutoCalee = true;
		const FVector P = Auto->Position();
		if (FMath::Abs(Z - P.Z) > 3.0)
		{
			if (AutoBoite.IsValid()) AutoBoite->SetCollisionEnabled(ECollisionEnabled::NoCollision);          // sinon la voiture se poserait sur sa boîte
			Auto->Placer(FVector(P.X, P.Y, Z), Auto->Cap());
			if (AutoBoite.IsValid())
			{
				AutoBoite->SetWorldLocation(Auto->Position() + FVector(0, 0, 100));
				AutoBoite->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
			}
		}
	}
	for (FVCMontMarcheur& M : Marcheurs)
		if (Cherche(Monde(M.P.X, M.P.Y, M.Z), Z))
			if (const float Zp = float(Plan(FVector(0, 0, Z)).Z); FMath::Abs(Zp - M.Z) > 1.5f) M.Z = Zp;
}

void UVCMontagneSousSysteme::ReglerLot(const FString& Prefixe, const FString& Quoi, bool bOui)
{
	if (!Porteur) return;
	TArray<UInstancedStaticMeshComponent*> Lots;
	Porteur->GetComponents(Lots);
	int32 N = 0;
	for (UInstancedStaticMeshComponent* C : Lots)
	{
		const UStaticMesh* M = C->GetStaticMesh();
		if (!M || !M->GetName().StartsWith(TEXT("SM_") + Prefixe)) continue;
		++N;
		if (Quoi == TEXT("vis")) C->SetVisibility(bOui);
		else if (Quoi == TEXT("rt")) { C->bVisibleInRayTracing = bOui; C->MarkRenderStateDirty(); }
		else if (Quoi == TEXT("ombre")) C->SetCastShadow(bOui);
		else if (Quoi == TEXT("vent")) { C->bEvaluateWorldPositionOffset = bOui; C->MarkRenderStateDirty(); }
	}
	UE_LOG(LogVCMontagne, Display, TEXT("lot %s %s %d : %d composants"), *Prefixe, *Quoi, bOui ? 1 : 0, N);
}

// ------------------------------------------------------------------ la forêt, le couvert, les rochers (Data/montagne/inst/<maillage>.bin)
void UVCMontagneSousSysteme::PoserForet()
{
	const FString D = FPaths::ProjectDir() / TEXT("Data/montagne/inst/"), Dm = FPaths::ProjectDir() / TEXT("Data/montagne/inst_monde/");
	TArray<FString> Fs;
	IFileManager::Get().FindFiles(Fs, *(D + TEXT("*.bin")), true, false);
	Fs.Sort();
	for (const FString& F : Fs)          // grande carte : les arbres de fond sont replantés sur son relief (tools/monts_monde.py)
		Etaler([this, Fichier = (Zone.bMonde && FPaths::FileExists(Dm + F) ? Dm : D) + F, Nom = FPaths::GetBaseFilename(F)] { PoserLot(Fichier, Nom); });
}

void UVCMontagneSousSysteme::PoserLot(const FString& Fichier, const FString& Nom)
{
	TArray<uint8> Octets;
	if (!FFileHelper::LoadFileToArray(Octets, *Fichier)) return;
	const float* V = reinterpret_cast<const float*>(Octets.GetData());          // x, y, z, lacet (degrés), échelle, teinte, inclinaison
	const int32 N = Octets.Num() / (7 * sizeof(float));
	TArray<FTransform> T; T.Reserve(N);
	TArray<float> Teintes; Teintes.Reserve(N);
	const float Tronc = Commence(Nom, { TEXT("mt_sapin"), TEXT("mt_pin") }) ? 0.28f : Commence(Nom, { TEXT("mt_feuillu") }) ? 0.32f : Commence(Nom, { TEXT("mt_chandelle") }) ? 0.24f
		: Zone.bMonde && Commence(Nom, { TEXT("mt_loin") }) ? 0.3f : 0.f;
	for (int32 i = 0; i < N; ++i, V += 7)
	{
		const FVector P = Ue(V[0], V[1], V[2]);
		T.Add(FTransform(FRotator(V[6], -V[3], 0), P, FVector(V[4])));
		Teintes.Add(V[5]);
		if (Tronc > 0.f) Grille.FindOrAdd(FIntPoint(FMath::FloorToInt(P.X / 800.0), FMath::FloorToInt(P.Y / 800.0))).Add({ P, Tronc * V[4] });
	}
	if (!N) return;
	constexpr int32 ParLot = 8000;          // grande carte : un lot lourd est posé en plusieurs fois
	// dans la grande carte on passe à côté des arbres de fond : de près, ce sont les arbres détaillés, aux mêmes places
	const FString Vrai = !Zone.bMonde ? FString() : Nom == TEXT("mt_loin_nu") ? FString(TEXT("mt_feuillu_nu")) : Nom.StartsWith(TEXT("mt_loin_")) ? TEXT("mt_") + Nom.Mid(8) : FString();
	if (!Vrai.IsEmpty())
	{
		for (int32 i = 0, k = 0; i < N; i += ParLot, ++k)
		{
			const int32 Part = FMath::Min(ParLot, N - i);
			AFaire.Insert(TFunction<void()>([this, Nom, Vrai, Poses = TArray<FTransform>(T.GetData() + i, Part), Teint = TArray<float>(Teintes.GetData() + i, Part)]
			{
				if (UInstancedStaticMeshComponent* L = Copies(Nom, Poses, &Teint)) { L->InstanceMinDrawDistance = 24000; L->SetCullDistances(100000000, 100000000); L->MarkRenderStateDirty(); }
				if (UInstancedStaticMeshComponent* P = Copies(Vrai, Poses, &Teint)) { P->SetCullDistances(25000, 25000); P->SetCollisionEnabled(ECollisionEnabled::NoCollision); }
			}), Rang + k);
		}
		return;
	}
	if (!bEtale || N <= ParLot) { Copies(Nom, T, &Teintes); return; }
	for (int32 i = 0, k = 0; i < N; i += ParLot, ++k)
	{
		const int32 Part = FMath::Min(ParLot, N - i);
		// les parts passent juste après cette étape : la forêt reste posée avant le décor et la vie, comme sur sa carte
		AFaire.Insert(TFunction<void()>([this, Nom, Poses = TArray<FTransform>(T.GetData() + i, Part), Teint = TArray<float>(Teintes.GetData() + i, Part)] { Copies(Nom, Poses, &Teint); }), Rang + k);
	}
}

// ------------------------------------------------------------------ bâtiments, ouvrages, lumières, brumes, sons
void UVCMontagneSousSysteme::PoserBoites(const FJsonObject& O)
{
	for (const auto& V : Liste(O, TEXT("boites")))
	{
		const TArray<double> Q = Nombres(V);
		Boite(Ue(Q[0], Q[1], Q[2]), FVector(Q[3], Q[4], Q[5]) * 100.0, FRotator(Q.Num() > 7 ? FMath::RadiansToDegrees(Q[7]) : 0.0, Deg(Q.Num() > 6 ? Q[6] : 0.0), 0));
	}
}

void UVCMontagneSousSysteme::PoserDecor(const FJsonObject& O)
{
	const FJsonObject* Tout = &O;          // Donnees le garde tant que la pose dure
	const TSharedPtr<FJsonObject>* C;
	if (O.TryGetObjectField(TEXT("copies"), C))
		for (const auto& E : (*C)->Values)
			Etaler([this, Nom = FString(*E.Key), Poses = E.Value]
			{
				TArray<FTransform> T;
				for (const auto& V : Poses->AsArray())
				{
					const TArray<double> Q = Nombres(V);          // x, y, z, cap, échelle, allongement
					T.Add(FTransform(FRotator(0, Deg(Q[3]), 0), Ue(Q[0], Q[1], Q[2]), FVector(Q[4] * (Q.Num() > 5 ? Q[5] : 1.0), Q[4], Q[4])));
				}
				UInstancedStaticMeshComponent* M = Copies(Nom, T, nullptr);
				if (M && Nom.Contains(TEXT("barque"))) M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			});
	Etaler([this, Tout]
	{
		const TArray<TSharedPtr<FJsonValue>>& Feu = Liste(*Tout, TEXT("feu"));
		const FVector PF = Feu.Num() == 3 ? V3(Feu) : FVector(1e9);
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
			L->AttenuationRadius = float(Nombre(*Q, TEXT("r"), 10.0)) * 100.f;
			L->SourceRadius = 7.f;
			L->MaxDrawDistance = 30000.f; L->MaxDistanceFadeRange = 2000.f;
			L->bAllowMegaLights = true;
			L->VolumetricScatteringIntensity = 0.f;          // pas de halo orange dans les pièces
			L->RegisterComponent();
			FVCMontLampe M; M.L = L; M.W = float(Nombre(*Q, TEXT("w"), 5)); M.Phase = Lampes.Num() * 3.7f;
			const FString G = Texte(*Q, TEXT("g"));
			M.bToujours = G == TEXT("toujours"); M.bJour = G == TEXT("jour"); M.bFeu = FVector::Dist(P, PF) < 1.5;
			Lampes.Add(M);
		}
		for (const auto& V : Liste(*Tout, TEXT("maisons"))) Maisons.Add(V->AsObject());
	});
	ParElement(O, TEXT("sons"), [this](const TSharedPtr<FJsonValue>& E)
	{
		const auto Q = E->AsObject();
		const FVector P = V3(Q->GetArrayField(TEXT("p")));
		if (UAudioComponent* A = Son(Texte(*Q, TEXT("nom")), Ue(P.X, P.Y, P.Z), float(Nombre(*Q, TEXT("vol"), 1)), float(Nombre(*Q, TEXT("rayon"), 2)), float(Nombre(*Q, TEXT("portee"), 40))))
			Sons.Add({ A, float(Nombre(*Q, TEXT("vol"), 1)), Texte(*Q, TEXT("quand")) });
	});
	ParElement(O, TEXT("brumes"), [this](const TSharedPtr<FJsonValue>& V)
	{
		const TArray<double> Q = Nombres(V);
		ULocalFogVolumeComponent* F = NewObject<ULocalFogVolumeComponent>(Porteur, NAME_None, RF_Transient);
		F->SetupAttachment(Porteur->GetRootComponent());
		F->RegisterComponent();
		F->SetWorldLocation(Monde(Q[0], Q[1], Q[2]));
		F->SetWorldScale3D(FVector(Q[3] * 100.0 / ULocalFogVolumeComponent::GetBaseVolumeSize()));
		F->SetHeightFogFalloff(2200.f);
		F->SetFogPhaseG(0.3f);
		F->SetRadialFogExtinction(0.f);
		F->SetHeightFogExtinction(0.f);
		F->SetVisibility(false);
		Brumes.Add(F); BrumesK.Add(float(Q.Num() > 4 ? Q[4] : 1.0)); BrumesFixes.Add(Q.Num() > 5 && Q[5] > 0.5);
	});
	ParElement(O, TEXT("voitures"), [this](const TSharedPtr<FJsonValue>& V)
	{
		const auto Q = V->AsObject();
		const FVector P = V3(Q->GetArrayField(TEXT("p")));
		Q->SetBoolField(TEXT("phares"), false);
		TSharedPtr<FVCVehicule> A = MakeShared<FVCVehicule>();
		const float Z = Sol(P.X, P.Y, Recherche.Arrivee);
		const float Cap = Deg(Nombre(*Q, TEXT("cap")));          // cap dans la zone
		if (A->Creer(GetWorld(), Q, Texte(*Q, TEXT("mesh")), Monde(P.X, P.Y, Z), Zone.Lacet(Cap), false))
		{
			Auto = A;
			// la boîte est posée dans le repère du porteur
			AutoBoite = Boite(Zone.Local(A->Position()) + FVector(0, 0, 100), FVector(A->DemiLongueur(), A->DemiLargeur(), 90), FRotator(0, Cap, 0));
		}
	});
	Etaler([this, Tout]
	{
		const TSharedPtr<FJsonObject>* R;
		if (Tout->TryGetObjectField(TEXT("roue"), R))
		{
			const FVector P = V3((*R)->GetArrayField(TEXT("p")));
			RoueQ = FRotator(0, Deg(Nombre(**R, TEXT("cap"))), 0).Quaternion();
			Roue = Piece(TEXT("mt_moulin_roue"), Porteur->GetRootComponent(), FTransform(RoueQ, Ue(P.X, P.Y, P.Z)));
		}
		// les embruns au pied de la chute : des disques doux qui montent et retombent (matériau MI_mt_embrun)
		UStaticMesh* Plan_ = Actif<UStaticMesh>(TEXT("/Engine/BasicShapes/Plane.Plane"));
		UMaterialInterface* Mi = Actif<UMaterialInterface>(TEXT("/Game/Montagne/Materiaux/MI_mt_embrun.MI_mt_embrun"));
		if (Plan_ && Mi)
		{
			FRandomStream Hasard(5);
			for (const auto& E : Liste(*Tout, TEXT("embruns")))
			{
				const auto Q = E->AsObject();
				const FVector C_ = V3(Q->GetArrayField(TEXT("p")));
				for (int32 i = 0; i < int32(Nombre(*Q, TEXT("n"), 20)); ++i)
				{
					const float A = Hasard.FRandRange(0.f, 6.283f), D = FMath::Sqrt(Hasard.FRand()) * float(Nombre(*Q, TEXT("r"), 4));
					Embruns.Add({ C_ + FVector(D * FMath::Cos(A), D * FMath::Sin(A), 0), float(D + 1.f), float(Nombre(*Q, TEXT("h"), 5) * Hasard.FRandRange(0.4f, 1.f)), float(Hasard.FRand()) });
				}
			}
			Embrun = NewObject<UInstancedStaticMeshComponent>(Porteur, NAME_None, RF_Transient);
			Embrun->SetMobility(EComponentMobility::Movable);
			Embrun->SetStaticMesh(Plan_);
			Embrun->SetMaterial(0, Mi);
			Embrun->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Embrun->SetCastShadow(false);
			Embrun->bVisibleInRayTracing = false;
			Embrun->SetupAttachment(Porteur->GetRootComponent());
			Embrun->RegisterComponent();
			for (const FVCMontEmbrun& E : Embruns) Embrun->AddInstance(FTransform(Ue(E.C.X, E.C.Y, E.C.Z)), false);
		}
		UMaterialInterface* MiF = Actif<UMaterialInterface>(TEXT("/Game/Montagne/Materiaux/MI_mt_fumee.MI_mt_fumee"));
		if (Plan_ && MiF && Liste(*Tout, TEXT("fumees")).Num())
		{
			Fumee = NewObject<UInstancedStaticMeshComponent>(Porteur, NAME_None, RF_Transient);
			Fumee->SetMobility(EComponentMobility::Movable);
			Fumee->SetStaticMesh(Plan_);
			Fumee->SetMaterial(0, MiF);
			Fumee->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Fumee->SetCastShadow(false);
			Fumee->bVisibleInRayTracing = false;
			Fumee->NumCustomDataFloats = 1;          // l'opacité de chaque bouffée
			Fumee->SetupAttachment(Porteur->GetRootComponent());
			Fumee->RegisterComponent();
			for (const auto& E : Liste(*Tout, TEXT("fumees")))
			{
				const auto Q = E->AsObject();
				const FVector P = V3(Q->GetArrayField(TEXT("p")));
				FVCMontFumee F; F.P = P; F.N = int32(Nombre(*Q, TEXT("n"), 30));
				Fumees.Add(F);
				for (int32 i = 0; i < F.N; ++i) Fumee->AddInstance(FTransform(Ue(P.X, P.Y, P.Z)), false);
			}
		}
		if (UStaticMesh* Mf = Actif<UStaticMesh>(Ressource(TEXT("mt_feuille_vole"))))
		{
			Feuillage = NewObject<UInstancedStaticMeshComponent>(Porteur, NAME_None, RF_Transient);
			Feuillage->SetMobility(EComponentMobility::Movable);
			Feuillage->SetStaticMesh(Mf);
			Feuillage->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Feuillage->SetCastShadow(false);
			Feuillage->bVisibleInRayTracing = false;
			Feuillage->bAffectDistanceFieldLighting = false;
			Feuillage->bAffectDynamicIndirectLighting = false;
			Feuillage->SetupAttachment(Porteur->GetRootComponent());
			Feuillage->RegisterComponent();
			Feuilles.SetNum(170);
			for (int32 i = 0; i < Feuilles.Num(); ++i) Feuillage->AddInstance(FTransform(FRotator::ZeroRotator, FVector(0, 0, -100000), FVector(0.001)), false);
		}
		for (const auto& E : Liste(*Tout, TEXT("lieux")))
		{
			const auto Q = E->AsObject();
			const FVector P = V3(Q->GetArrayField(TEXT("p")));
			const FString Nom = Texte(*Q, TEXT("nom"));
			Lieux.Add({ Nom, Texte(*Q, TEXT("texte")), FVector2D(P.X, P.Y), Decouverts.Contains(Nom) });
		}
		if (!Zone.bMonde)          // dans la grande carte, on va à pied ou en voiture : pas de passages
			for (const auto& E : Liste(*Tout, TEXT("passages")))
			{
				const auto Q = E->AsObject();
				const FVector P = V3(Q->GetArrayField(TEXT("p")));
				Passages.Add({ FVector2D(P.X, P.Y), float(Nombre(*Q, TEXT("rayon"), 6)), Texte(*Q, TEXT("nom")), Texte(*Q, TEXT("carte")) });
			}
	});
}

// ------------------------------------------------------------------ gens et bêtes
void UVCMontagneSousSysteme::PoserVie(const FJsonObject& O)
{
	ParElement(O, TEXT("gens"), [this](const TSharedPtr<FJsonValue>& E)
	{
		const auto Q = E->AsObject();
		const FVector P = V3(Q->GetArrayField(TEXT("p")));
		if (USkeletalMeshComponent* G = Gens(Texte(*Q, TEXT("perso")), Ue(P.X, P.Y, P.Z), Regarde(Nombre(*Q, TEXT("cap")))))
		{
			const FString Nom = FString::Printf(TEXT("A_%s_%s"), *Texte(*Q, TEXT("sexe")), *Texte(*Q, TEXT("clip")));
			if (UAnimSequence* A = Actif<UAnimSequence>(FString::Printf(TEXT("/Game/Passants/Animations/%s/%s.%s"), *Texte(*Q, TEXT("sexe")), *Nom, *Nom))) { G->PlayAnimation(A, true); G->SetPosition(FMath::FRand() * A->GetPlayLength(), false); }
			Fixes.Add({ G, Texte(*Q, TEXT("quand")) });
		}
	});
	ParElement(O, TEXT("marcheurs"), [this](const TSharedPtr<FJsonValue>& E)
	{
		const auto Q = E->AsObject();
		FVCMontMarcheur M;
		for (const auto& V : Q->GetArrayField(TEXT("pts"))) { const TArray<double> P = Nombres(V); M.Pts.Add(FVector2D(P[0], P[1])); }
		if (M.Pts.Num() < 2) return;
		M.P = M.Pts[0]; M.V = float(Nombre(*Q, TEXT("v"), 1.2)); M.Quand = Texte(*Q, TEXT("quand"));
		M.Z = Sol(M.P.X, M.P.Y, Recherche.Haut);
		for (float H = float(Recherche.Haut); M.Z >= H - 1.01f && H > Recherche.Bas; ) { H -= 10.f; M.Z = Sol(M.P.X, M.P.Y, H); }          // le terrain monte et descend beaucoup
		M.Corps = Gens(Texte(*Q, TEXT("perso")), Ue(M.P.X, M.P.Y, M.Z), 0.f);
		const FString Sexe = Texte(*Q, TEXT("sexe")), Nom = FString::Printf(TEXT("A_%s_marche"), *Sexe);
		UAnimSequence* A = Actif<UAnimSequence>(FString::Printf(TEXT("/Game/Passants/Animations/%s/%s.%s"), *Sexe, *Nom, *Nom));
		if (M.Corps.IsValid() && A) M.Corps->PlayAnimation(A, true);
		Marcheurs.Add(M);
	});
	ParElement(O, TEXT("vautours"), [this](const TSharedPtr<FJsonValue>& E)
	{
		const auto Q = E->AsObject();
		const FVector C = V3(Q->GetArrayField(TEXT("c")));
		for (int32 i = 0; i < int32(Nombre(*Q, TEXT("n"), 2)); ++i)
		{
			FVCMontVol V; V.C = C + FVector(0, 0, i * 7.0); V.R = float(Nombre(*Q, TEXT("r"), 60)) * (1.f + 0.2f * i); V.V = float(Nombre(*Q, TEXT("v"), 0.1)); V.Phase = i * 2.1f;
			if (UStaticMeshComponent* M = Piece(TEXT("vautour"), Porteur->GetRootComponent(), FTransform(Ue(C.X, C.Y, C.Z)))) { M->SetCastShadow(false); V.Q = M; Vautours.Add(V); }
		}
	});
	ParElement(O, TEXT("betes"), [this](const TSharedPtr<FJsonValue>& E)
	{
		const auto Q = E->AsObject();
		FVCMontBete B;
		B.M = Texte(*Q, TEXT("m")); B.Quand = Texte(*Q, TEXT("quand"));
		B.P = B.P0 = V3(Q->GetArrayField(TEXT("p")));
		B.Cap = B.Cap0 = float(Nombre(*Q, TEXT("cap"))); B.Fuit = float(Nombre(*Q, TEXT("fuit"), 9)); B.Phase = Betes.Num() * 1.7f;
		bool bEnvol = false; Q->TryGetBoolField(TEXT("envol"), bEnvol); B.bEnvol = bEnvol;
		B.Corps = Piece(B.M, Porteur->GetRootComponent(), FTransform(FRotator(0, Deg(B.Cap), 0), Ue(B.P.X, B.P.Y, B.P.Z)));
		if (B.bEnvol) { B.Vol = Piece(TEXT("aigrette_vol"), Porteur->GetRootComponent(), FTransform(Ue(B.P.X, B.P.Y, B.P.Z))); if (B.Vol.IsValid()) B.Vol->SetVisibility(false); }
		Betes.Add(B);
	});
}

// ------------------------------------------------------------------ actions
void UVCMontagneSousSysteme::Actionner()
{
	InviteF.Reset();
	if (!Perso.IsValid() || !PC.IsValid()) return;
	if (UGameInstance* G = GetWorld()->GetGameInstance())
		if (const UVCMenuSousSysteme* M = G->GetSubsystem<UVCMenuSousSysteme>(); M && M->AuMenu()) return;
	const bool bE = PC->WasInputKeyJustPressed(EKeys::E) || PC->WasInputKeyJustPressed(EKeys::Gamepad_FaceButton_Right);
	const FVector J = Plan(Perso->GetActorLocation());
	for (const FVCMontPassage& P : Passages)
		if (FVector2D::Distance(FVector2D(J), P.P) < P.R)
		{
			InviteF = FString::Printf(TEXT("E  %s"), *P.Nom);
			if (bE || VCMontagneAller::Etape == 3)
			{
				if (UGameInstance* G = GetWorld()->GetGameInstance())
					if (UVCMenuSousSysteme* M = G->GetSubsystem<UVCMenuSousSysteme>())
						if (M->VoyagerVers(TEXT("Le Vieux Carré"), 0, VCMontagneVille::Trottoir, VCMontagneVille::Regard)) { VCMontagneAller::Etape = VCMontagneAller::Etape ? 4 : 0; return; }
				UGameplayStatics::OpenLevel(GetWorld(), *P.Carte);
			}
			return;
		}
}

// ------------------------------------------------------------------ ce qui bouge
void UVCMontagneSousSysteme::TickBetes(float Dt, const FVector& J)
{
	const bool bNuit = NuitEcrite > 0.5f;
	const bool bCrepuscule = Heure < 8.5f || Heure > 16.5f;
	for (FVCMontBete& B : Betes)
	{
		if (!B.Corps.IsValid()) continue;
		const bool bHeure = B.Quand.IsEmpty() || (B.Quand == TEXT("jour") && !bNuit) || (B.Quand == TEXT("nuit") && bNuit) || (B.Quand == TEXT("crepuscule") && bCrepuscule);
		const double DJ = FVector::Dist2D(B.P, J);
		if (!bHeure) { B.Corps->SetVisibility(false); if (B.Vol.IsValid()) B.Vol->SetVisibility(false); continue; }
		if (DJ > 180.0 && B.Etat == 0) { B.Corps->SetVisibility(true); continue; }
		B.T += Dt;
		const FVector Loin = (B.P - J).GetSafeNormal2D();
		const bool bGrand = B.M == TEXT("biche") || B.M == TEXT("cerf");
		float Z = float(B.P.Z), Tangage = 0.f;
		if (B.Etat == 0)
		{
			B.Cap = B.Cap0 + 0.9f * FMath::Sin(FMath::FloorToFloat((Horloge + B.Phase) / 9.f) * 2.4f);
			if (B.Fuit > 0.f && DJ < B.Fuit) { B.Etat = 1; B.T = 0.f; B.Cap = FMath::Atan2(Loin.Y, Loin.X); if (B.bEnvol) Sonner(TEXT("bayou_envol_0"), Monde(B.P.X, B.P.Y, B.P.Z), 0.8f, 45.f); }
		}
		else if (B.Etat == 1)
		{
			if (B.bEnvol && B.Vol.IsValid())
			{
				const FVector V(FMath::Cos(B.Cap) * 7.0, FMath::Sin(B.Cap) * 7.0, FMath::Max(0.6, 3.2 - B.T * 0.5));
				B.P += V * Dt;
				B.Vol->SetRelativeLocationAndRotation(Ue(B.P.X, B.P.Y, B.P.Z + 0.6), FRotator(12, Deg(B.Cap), 0));
				if (B.T > 14.f) { B.Etat = 2; B.T = 0.f; }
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
		B.Corps->SetVisibility(B.Etat == 0 || (B.Etat == 1 && !B.bEnvol));
		if (B.Vol.IsValid()) B.Vol->SetVisibility(B.bEnvol && B.Etat == 1);
		if (B.Etat == 0 || (B.Etat == 1 && !B.bEnvol)) B.Corps->SetRelativeLocationAndRotation(Ue(B.P.X, B.P.Y, Z), FRotator(Tangage, Deg(B.Cap), 0));
	}
}

void UVCMontagneSousSysteme::TickVie(float Dt)
{
	const FVector J = Perso.IsValid() ? Plan(Perso->GetActorLocation()) : FVector(1e6, 1e6, 0);
	const FVector Oeil = PC->PlayerCameraManager->GetCameraLocation();
	const bool bNuit = NuitEcrite > 0.5f;
	for (FVCMontGens& G : Fixes)
		if (G.Q.IsValid()) G.Q->SetVisibility(G.Quand.IsEmpty() || (G.Quand == TEXT("jour")) != bNuit);
	for (FVCMontMarcheur& M : Marcheurs)
	{
		if (!M.Corps.IsValid()) continue;
		M.Corps->SetVisibility(M.Quand != TEXT("jour") || !bNuit);
		const FVector2D D = M.Pts[M.Vers] - M.P;
		const double L = D.Size(), Pas = M.V * Dt;
		const FVector2D Dir = L > 1e-3 ? D / L : FVector2D(1, 0);
		if (L <= Pas) { if (M.Vers + M.Sens < 0 || M.Vers + M.Sens >= M.Pts.Num()) M.Sens = -M.Sens; M.Vers += M.Sens; }
		else M.P += Dir * Pas;
		M.Cap = float(FMath::FixedTurn(M.Cap, Regarde(FMath::Atan2(Dir.Y, Dir.X)), 200.f * Dt));
		M.Z = FMath::FInterpTo(M.Z, Sol(M.P.X, M.P.Y, M.Z + 1.6), Dt, 10.f);
		M.Corps->SetRelativeLocationAndRotation(Ue(M.P.X, M.P.Y, M.Z), FRotator(0, M.Cap, 0));
	}
	for (FVCMontVol& V : Vautours)
	{
		if (!V.Q.IsValid()) continue;
		V.Q->SetVisibility(!bNuit);
		const float A = Horloge * V.V + V.Phase;
		const FVector P = V.C + FVector(V.R * FMath::Cos(A), V.R * FMath::Sin(A), 4.0 * FMath::Sin(A * 0.7f));
		V.Q->SetRelativeLocationAndRotation(Ue(P.X, P.Y, P.Z), FRotator(0, Deg(A + HALF_PI), 14.f));
	}
	TickBetes(Dt, J);
	if (Roue.IsValid())
	{
		RoueA = FMath::Fmod(RoueA + 0.7f * Dt, TWO_PI);
		Roue->SetRelativeRotation(RoueQ * FQuat(FVector(1, 0, 0), RoueA));
	}
	const FVector OeilZone = Zone.Local(Oeil);
	if (Embrun && Embruns.Num() && FVector::DistSquared(OeilZone, Ue(Embruns[0].C.X, Embruns[0].C.Y, Embruns[0].C.Z)) < FMath::Square(60000.0))
	{
		TArray<FTransform> T; T.Reserve(Embruns.Num());
		for (const FVCMontEmbrun& E : Embruns)
		{
			const float U = FMath::Frac(Horloge * 0.22f + E.Phase * 7.f);
			const FVector P = E.C + FVector(E.R * 0.5f * U * FMath::Cos(E.Phase * 40.f), E.R * 0.5f * U * FMath::Sin(E.Phase * 40.f), E.H * FMath::Sin(U * PI * 0.8f));
			const FVector PU = Ue(P.X, P.Y, P.Z);
			const float S = (0.6f + 1.9f * U) * FMath::Max(0.02f, FMath::Sin(U * PI));
			T.Add(FTransform(FRotationMatrix::MakeFromZ(OeilZone - PU).Rotator(), PU, FVector(S)));
		}
		Embrun->BatchUpdateInstancesTransforms(0, T, false, true, false);
	}
}

/** Les troncs ne portent pas de collision (des dizaines de milliers d'arbres) : quelques boîtes suivent le joueur sur les plus proches. */
void UVCMontagneSousSysteme::TickProche(float Dt)
{
	if (!Perso.IsValid()) return;
	const FVector J = Perso->GetActorLocation();
	// personne ne marche au fond du lac
	const FVector P = Plan(J);
	const double Pieds = P.Z - Perso->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() / 100.0;
	if (IVue < 0 && DansLeLac(Lac, P) && Pieds < Lac.Z - 1.1 && !Sur.IsZero()) Perso->TeleportTo(Sur, Perso->GetActorRotation(), false, true);
	else if (Pieds > Lac.Z - 0.4 && Perso->GetCharacterMovement()->IsMovingOnGround()) Sur = J;
	if ((TTronc -= Dt) > 0.f) return;
	TTronc = 0.2f;
	int32 N = 0;
	const FVector JZone = Zone.Local(J);          // les troncs sont rangés dans le repère du porteur
	const FIntPoint C(FMath::FloorToInt(JZone.X / 800.0), FMath::FloorToInt(JZone.Y / 800.0));
	for (int32 dx = -1; dx <= 1; ++dx)
		for (int32 dy = -1; dy <= 1; ++dy)
			if (const TArray<FVCMontTronc>* L = Grille.Find(C + FIntPoint(dx, dy)))
				for (const FVCMontTronc& T : *L)
				{
					if (N >= Troncs.Num() || FVector::Dist2D(T.P, JZone) > 800.0) continue;
					Troncs[N]->SetBoxExtent(FVector(T.R * 100.f, T.R * 100.f, 200.f), false);
					Troncs[N]->SetWorldLocation(Zone.Monde(T.P + FVector(0, 0, 170)));
					++N;
				}
	for (; N < Troncs.Num(); ++N) Troncs[N]->SetWorldLocation(FVector(0, 0, -200000));
}

// ------------------------------------------------------------------ feuilles qui tombent, fumée des cheminées
void UVCMontagneSousSysteme::TickFeuilles(float Dt)
{
	if (!Feuillage || !PC.IsValid() || !PC->PlayerCameraManager) return;
	const FVector Oeil = Zone.Local(PC->PlayerCameraManager->GetCameraLocation());          // tout est compté dans le repère du porteur
	const FVector Devant = Zone.T.InverseTransformVectorNoScale(PC->PlayerCameraManager->GetCameraRotation().Vector().GetSafeNormal2D());
	// les arbres à feuilles des alentours de la caméra (surtout devant)
	TArray<const FVCMontTronc*, TInlineAllocator<256>> Proches;
	const FIntPoint C(FMath::FloorToInt((Oeil.X + Devant.X * 1200.0) / 800.0), FMath::FloorToInt((Oeil.Y + Devant.Y * 1200.0) / 800.0));
	for (int32 dx = -2; dx <= 2; ++dx)
		for (int32 dy = -2; dy <= 2; ++dy)
			if (const TArray<FVCMontTronc>* L = Grille.Find(C + FIntPoint(dx, dy)))
				for (const FVCMontTronc& T : *L)
					if (Proches.Num() < 256 && FMath::Abs(T.P.Z - Oeil.Z) < 2500.0) Proches.Add(&T);
	TArray<FTransform> T; T.Reserve(Feuilles.Num());
	for (FVCMontFeuille& F : Feuilles)
	{
		if (F.bVive && (F.P.Z < F.Sol + 4.f || FVector::DistSquared2D(F.P, Oeil) > FMath::Square(3500.0))) F.bVive = false;
		if (!F.bVive && Proches.Num() && FMath::FRand() < (Horloge < 25.f ? 1.f : Dt * 0.6f))
		{
			const FVCMontTronc& A = *Proches[FMath::RandRange(0, Proches.Num() - 1)];
			const float Ang = FMath::FRand() * TWO_PI, R = FMath::FRandRange(60.f, 420.f);
			F.Sol = A.P.Z; F.P = FVector(A.P.X + R * FMath::Cos(Ang), A.P.Y + R * FMath::Sin(Ang), A.P.Z + FMath::FRandRange(Horloge < 25.f ? 60.f : 500.f, 1100.f));
			F.V = FMath::FRandRange(45.f, 95.f); F.Phase = FMath::FRand() * 100.f; F.Taille = FMath::FRandRange(0.75f, 1.35f); F.Age = 0.f; F.bVive = true;
		}
		if (!F.bVive) { T.Add(FTransform(FRotator::ZeroRotator, FVector(Oeil.X, Oeil.Y, -100000), FVector(0.001))); continue; }
		F.Age += Dt;
		const float H = F.Age * 2.3f + F.Phase;
		F.P += FVector(22.f + 55.f * FMath::Sin(H), 14.f + 55.f * FMath::Cos(H * 0.77f), -F.V * (0.75f + 0.45f * FMath::Abs(FMath::Cos(H)))) * Dt;
		T.Add(FTransform(FRotator(62.f * FMath::Sin(H * 1.3f), F.Phase * 57.f + F.Age * 90.f, 55.f * FMath::Cos(H)), F.P, FVector(F.Taille * FMath::Clamp((FVector::Dist(F.P, Oeil) - 90.0) / 180.0, 0.001, 1.0))));          // pas de feuille géante contre l'objectif
	}
	Feuillage->BatchUpdateInstancesTransforms(0, T, false, true, false);
}

void UVCMontagneSousSysteme::TickFumees(float Dt)
{
	if (!Fumee || !PC.IsValid() || !PC->PlayerCameraManager) return;
	const FVector Oeil = Zone.Local(PC->PlayerCameraManager->GetCameraLocation());
	TArray<FTransform> T;
	int32 k = 0;
	for (const FVCMontFumee& F : Fumees)
	{
		const bool bPres = FVector::DistSquared(Oeil, Ue(F.P.X, F.P.Y, F.P.Z)) < FMath::Square(40000.0);
		for (int32 i = 0; i < F.N; ++i, ++k)
		{
			const float U = FMath::Frac(Horloge * 0.07f + float(i) / F.N), H = i * 2.399f;
			// la fumée monte droit puis le vent la couche, elle s'élargit et se perd
			const FVector P = F.P + FVector(2.6 * U * U + 0.25 * U * FMath::Sin(H + Horloge * 0.6f), 1.1 * U * U + 0.25 * U * FMath::Cos(H * 1.7f + Horloge * 0.5f), 6.5 * U - 1.6 * U * U);
			const FVector PU = Ue(P.X, P.Y, P.Z);
			const float S = bPres ? 0.28f + 2.0f * U : 0.001f;
			T.Add(FTransform(FRotationMatrix::MakeFromZ(Oeil - PU).Rotator(), PU, FVector(S)));
			Fumee->SetCustomDataValue(k, 0, FMath::Min(U * 8.f, 1.f) * FMath::Square(1.f - U), false);
		}
	}
	Fumee->BatchUpdateInstancesTransforms(0, T, false, true, false);
}

// ------------------------------------------------------------------ titres, sons
float UVCMontagneSousSysteme::TitreAlpha() const { return FMath::SmoothStep(0.f, 1.f, TTitre) * (1.f - FMath::SmoothStep(5.f, 6.5f, TTitre)); }

void UVCMontagneSousSysteme::TickLieux(float Dt)
{
	TTitre += Dt;
	if (!Perso.IsValid() || IVue >= 0 || Horloge < 3.f) return;
	const FVector J = Plan(Perso->GetActorLocation());
	if (Zone.bMonde && !bAnnonce && Zone.Distance(Perso->GetActorLocation()) <= 0.0)
	{
		bAnnonce = true;
		Titre = TEXT("Les monts de la Brume"); SousTitre = TEXT("Les sentiers partent d'ici."); TTitre = -1.f;
	}
	for (FVCMontLieu& L : Lieux)
		if (!L.bVu && FVector2D::Distance(FVector2D(J), L.P) < 28.f)
		{
			L.bVu = true; Decouverts.Add(L.Nom); Titre = L.Nom; SousTitre = L.Texte; TTitre = 0.f;
		}
}

void UVCMontagneSousSysteme::TickSons(float Dt)
{
	const bool bNuit = NuitEcrite > 0.5f;
	for (FVCMontSon& S : Sons)
		if (S.C.IsValid() && !S.Quand.IsEmpty()) S.C->SetVolumeMultiplier(S.Vol * FMath::Max(0.001f, (S.Quand == TEXT("nuit")) == bNuit ? 1.f : 0.f));
	if ((ProchainCri -= Dt) > 0.f || !PC.IsValid() || !PC->PlayerCameraManager) return;
	ProchainCri = FMath::FRandRange(2.f, 9.f);
	if (Zone.bMonde && Zone.Distance(PC->PlayerCameraManager->GetCameraLocation()) > 40.0) return;          // les cris d'oiseaux ne suivent pas en ville
	static const TCHAR* JOUR[] = { TEXT("bayou_cardinal_0"), TEXT("bayou_cardinal_1"), TEXT("bayou_pic_0"), TEXT("tourterelle_1"), TEXT("moqueur_0"), TEXT("moqueur_2") };
	static const TCHAR* NUIT[] = { TEXT("bayou_chouette_0"), TEXT("bayou_chouette_1"), TEXT("chien_lointain_0"), TEXT("bayou_plouf_0") };
	const TCHAR* N = bNuit ? NUIT[FMath::RandRange(0, 3)] : JOUR[FMath::RandRange(0, 5)];
	const float A = FMath::FRand() * TWO_PI, D = FMath::FRandRange(1500.f, 5000.f);
	Sonner(N, PC->PlayerCameraManager->GetCameraLocation() + FVector(D * FMath::Cos(A), D * FMath::Sin(A), 500), 0.5f, 70.f);
}

// ------------------------------------------------------------------ ce que l'heure règle, sur les deux cartes
void UVCMontagneSousSysteme::TickNappes(bool bMeteo)
{
	const float Nappe = bMeteo ? 0.f : Courbe({ { 4.f, 0.35f }, { 5.8f, 1.f }, { 8.0f, 0.9f }, { 10.5f, 0.f }, { 17.6f, 0.f }, { 19.f, 0.3f } }, Heure);
	for (int32 i = 0; i < Brumes.Num(); ++i)
		if (ULocalFogVolumeComponent* C = Brumes[i].Get())
		{
			const float K = (BrumesFixes[i] ? 1.f : Nappe) * BrumesK[i];          // au pied de la chute, l'air reste chargé à toute heure
			C->SetVisibility(K > 0.01f);
			C->SetRadialFogExtinction(0.22f * K);
			C->SetHeightFogExtinction(0.55f * K);
			C->SetFogAlbedo(FLinearColor(0.78f, 0.82f, 0.88f));
			C->SetFogEmissive(FLinearColor(0.020f, 0.028f, 0.042f) * K);
		}
}

void UVCMontagneSousSysteme::TickDedans()
{
	const FVector Oeil = PC->PlayerCameraManager ? Plan(PC->PlayerCameraManager->GetCameraLocation()) : FVector::ZeroVector;
	bool bDedans = false;
	for (const TSharedPtr<FJsonObject>& M : Maisons)
	{
		const FVector C = V3(M->GetArrayField(TEXT("c")));
		const FVals& Demi = M->GetArrayField(TEXT("demi"));
		const double Cap = Nombre(*M, TEXT("cap")), X = Oeil.X - C.X, Y = Oeil.Y - C.Y;
		bDedans |= FMath::Abs(X * FMath::Cos(Cap) + Y * FMath::Sin(Cap)) < Demi[0]->AsNumber() && FMath::Abs(-X * FMath::Sin(Cap) + Y * FMath::Cos(Cap)) < Demi[1]->AsNumber()
			&& Oeil.Z > C.Z - 0.5 && Oeil.Z < C.Z + Nombre(*M, TEXT("haut"), 3.0) + 0.5;
	}
	Dedans = IVue >= 0 ? (bDedans ? 1.f : 0.f) : FMath::FInterpTo(Dedans, bDedans ? 1.f : 0.f, FApp::GetDeltaTime(), 1.6f);
}

void UVCMontagneSousSysteme::TickCouvert()
{
	// sous les arbres, l'œil s'ouvre : d'après le nombre de troncs autour de la caméra
	int32 Autour = 0;
	const FVector OeilUe = PC->PlayerCameraManager ? Zone.Local(PC->PlayerCameraManager->GetCameraLocation()) : FVector::ZeroVector;          // repère du porteur
	const FIntPoint CO(FMath::FloorToInt(OeilUe.X / 800.0), FMath::FloorToInt(OeilUe.Y / 800.0));
	for (int32 dx = -2; dx <= 2; ++dx)
		for (int32 dy = -2; dy <= 2; ++dy)
			if (const TArray<FVCMontTronc>* T = Grille.Find(CO + FIntPoint(dx, dy)))
				for (const FVCMontTronc& Q : *T) Autour += FVector::Dist2D(Q.P, OeilUe) < 1600.0 && FMath::Abs(Q.P.Z - OeilUe.Z) < 2000.0;
	const float SousBois = FMath::Clamp((Autour - 2) / 12.f, 0.f, 1.f);
	Couvert = IVue >= 0 ? SousBois : FMath::FInterpTo(Couvert, SousBois, FApp::GetDeltaTime(), 1.0f);
}

void UVCMontagneSousSysteme::TickLampes(float Nuit, float Soir)
{
	for (FVCMontLampe& L : Lampes)
		if (UPointLightComponent* P = L.L.Get())
		{
			float I = L.bJour ? (1.f - Nuit) * L.W * 5.f : L.bToujours ? L.W * FMath::Lerp(2.5f, 5.f, Soir) : Soir * L.W * 5.f;
			if (L.bFeu) I *= 0.45f + 0.3f * FMath::PerlinNoise1D(Horloge * 6.f + L.Phase) + 0.15f * FMath::Sin(Horloge * 17.f);
			P->SetIntensity(I);
		}
}

// Grande carte : le soleil, le ciel, la brume, l'heure et le temps sont ceux de la ville ; la zone suit : nappes, lampes, exposition dans les pièces.
void UVCMontagneSousSysteme::TickHeureMonde(float Nuit)
{
	// le matin le jour, le soir la nuit ; l'heure (nappes, bêtes du crépuscule) n'est reprise que quand la ville change de moment
	if (NuitEcrite < 0.f || (NuitEcrite > 0.5f) != (Nuit > 0.5f)) Heure = Nuit > 0.5f ? 22.f : 10.1f;          // les nappes du matin finissent : avec la brume de la ville, elles noyaient la cascade
	NuitEcrite = Nuit;
	const UVCMeteoSousSysteme* Meteo = UVCMeteoSousSysteme::Obtenir(this);
	const bool bMeteo = Meteo && Meteo->GetChoix() > 0;
	TickNappes(bMeteo);
	TickDedans();
	TickCouvert();
	TickLampes(Nuit, Nuit);
	if (Etalon)
	{
		Etalon->BlendWeight = Dedans;          // dehors, rien n'est pris à la ville
		FPostProcessSettings& S = Etalon->Settings;
		S.bOverride_AutoExposureMethod = S.bOverride_AutoExposureBias = true;
		S.AutoExposureMethod = AEM_Manual;
		S.AutoExposureBias = FMath::Lerp(10.3f, 8.8f, Nuit) - (bMeteo ? 0.3f : 0.f) + CVarExpo.GetValueOnGameThread();
		S.bOverride_WhiteTemp = true; S.WhiteTemp = 3900.f;
	}
	Ombrer(2.1f * Couvert * (1.f - Nuit) * (1.f - Dedans));
}

// Plus clair sous les arbres sans prendre l'exposition du monde : un gain de couleur (en IL), sans effet ailleurs.
void UVCMontagneSousSysteme::Ombrer(float IL)
{
	if (!Ombrage) return;
	FPostProcessSettings& S = Ombrage->Settings;
	S.bOverride_ColorGain = IL > 0.01f;
	const float G = FMath::Pow(2.f, IL);
	S.ColorGain = FVector4(G, G, G, 1.f);
	// un peu du ciel passe entre les feuilles, comme sur la carte du quartier : sans cela, la forêt vue d'une clairière est noire
	const double D = Zone.Distance(PC.IsValid() && PC->PlayerCameraManager ? PC->PlayerCameraManager->GetCameraLocation() : FVector::ZeroVector);
	S.bOverride_LumenSkylightLeaking = true;
	S.LumenSkylightLeaking = CVarFuite.GetValueOnGameThread() * FMath::Lerp(0.10f, 0.22f, Couvert * (1.f - Dedans)) * float(FMath::Clamp(1.0 - D / 80.0, 0.0, 1.0));
}

// ------------------------------------------------------------------ heure du jour
void UVCMontagneSousSysteme::TickHeure(float Dt)
{
	UWorld* W = GetWorld();
	UMaterialParameterCollectionInstance* IV = MpcVille ? W->GetParameterCollectionInstance(MpcVille) : nullptr;
	float Lue = 0.f;
	if (IV) IV->GetScalarParameterValue(TEXT("Nuit"), Lue);
	if (Zone.bMonde) { TickHeureMonde(Lue); return; }
	if (NuitEcrite >= 0.f && FMath::Abs(Lue - NuitEcrite) > 0.4f && IVue < 0) ReglerHeure(Lue > 0.5f ? 22.f : 9.5f);          // touche N, menu « Moment »
	if (PC->WasInputKeyJustPressed(EKeys::T) || PC->WasInputKeyJustPressed(EKeys::Gamepad_DPad_Right))
	{
		const float Moments[] = { 6.6f, 9.3f, 13.f, 16.5f, 18.25f, 19.0f, 22.f };
		float S = 6.6f;
		for (float P : Moments) if (P > Heure + 0.2f) { S = P; break; }
		ReglerHeure(S);
		Titre = FString::Printf(TEXT("%d h %02d"), int32(Heure), int32(FMath::Frac(Heure) * 60)); SousTitre = TEXT("La lumière tourne sur les crêtes."); TTitre = 0.f;
	}
	// le soleil se lève à l'est (+x) et passe par le sud (+y d'Unreal) : depuis le Rocher du Guetteur, les crêtes sont à contre-jour
	const float A = (Heure - 6.25f) / 12.5f * PI;
	const FVector DS = FVector(FMath::Cos(A), 0.70f * FMath::Sin(A), 0.66f * FMath::Sin(A)).GetSafeNormal();
	const float Site = FMath::RadiansToDegrees(FMath::Asin(DS.Z));
	const float HN = Heure < 12.f ? Heure + 24.f : Heure;
	const float B = FMath::Clamp((HN - 18.2f) / 13.f, 0.04f, 0.96f) * PI;
	const FVector DL = FVector(FMath::Cos(B), 0.6f * FMath::Sin(B), 0.62f * FMath::Sin(B) + 0.10f).GetSafeNormal();
	const bool bLune = Site < -4.f;
	const float Nuit = Courbe({ { 5.7f, 1.f }, { 6.5f, 0.f }, { 18.8f, 0.f }, { 19.6f, 1.f } }, Heure);
	const UVCMeteoSousSysteme* Meteo = UVCMeteoSousSysteme::Obtenir(this);
	const bool bMeteo = Meteo && Meteo->GetChoix() > 0;
	const float Rouge = bMeteo ? 0.f : Courbe({ { 17.3f, 0.f }, { 18.0f, 0.6f }, { 18.45f, 1.f }, { 18.8f, 0.8f }, { 19.4f, 0.f } }, Heure);
	const float Matin = bMeteo ? 0.f : Courbe({ { 5.f, 0.f }, { 5.9f, 1.f }, { 7.4f, 0.8f }, { 8.8f, 0.f } }, Heure);
	if (UDirectionalLightComponent* S = Soleil.Get())
	{
		S->SetWorldRotation((-(bLune ? DL : DS)).Rotation());
		S->SetIntensity(bLune ? 0.34f * FMath::SmoothStep(4.f, 9.f, -Site) : FMath::Max(0.02f, 10.f * FMath::SmoothStep(-1.5f, 7.f, Site)));
		S->SetLightColor(bLune ? FLinearColor(0.62f, 0.76f, 1.f)
			: FMath::Lerp(FMath::Lerp(FLinearColor(1.f, 0.955f, 0.90f), FLinearColor(1.f, 0.80f, 0.62f), Matin), FLinearColor(1.f, 0.70f, 0.49f), Rouge));
	}
	if (USkyAtmosphereComponent* S = Atmo.Get())
	{
		S->SetSkyLuminanceFactor(FMath::Lerp(FLinearColor::White, FLinearColor(1.04f, 0.86f, 0.82f), Rouge));
		// l'air entre les crêtes : bleu (diffusion de Rayleigh) et non laiteux (peu de Mie) ; plus chargé le matin et le soir qu'à midi
		S->SetAerialPespectiveViewDistanceScale(Courbe({ { 5.f, 3.0f }, { 8.f, 1.65f }, { 12.f, 0.95f }, { 16.f, 1.35f }, { 18.5f, 2.5f }, { 22.f, 2.0f } }, Heure));
		S->SetMieScatteringScale(Courbe({ { 5.f, 0.0036f }, { 7.f, 0.0028f }, { 10.f, 0.0008f }, { 16.f, 0.0011f }, { 18.5f, 0.0030f }, { 22.f, 0.0020f } }, Heure));
	}
	if (USkyLightComponent* S = Ciel.Get()) S->SetIntensity(FMath::Lerp(1.1f, 1.6f, Nuit));
	if (UExponentialHeightFogComponent* F = Brume.Get(); F && !bMeteo)
	{
		// la brume de hauteur reste légère (elle voile tout depuis les crêtes) : le bleu des lointains vient de l'atmosphère, la brume des vallées des nappes
		F->SetFogDensity(Courbe({ { 4.f, 0.0016f }, { 6.6f, 0.0026f }, { 8.f, 0.0009f }, { 10.f, 0.00012f }, { 13.f, 0.00008f }, { 17.f, 0.00016f }, { 18.6f, 0.0009f }, { 22.f, 0.0008f } }, Heure));
		F->SetFogHeightFalloff(0.07f);
		F->SetStartDistance(Courbe({ { 4.f, 3000.f }, { 7.f, 5000.f }, { 10.f, 15000.f }, { 17.f, 15000.f }, { 19.f, 6000.f } }, Heure));
	}
	TickNappes(bMeteo);
	if (IV && (FMath::Abs(Nuit - NuitEcrite) > 0.003f || NuitEcrite < 0.f)) { IV->SetScalarParameterValue(TEXT("Nuit"), Nuit); NuitEcrite = Nuit; }
	else if (!IV) NuitEcrite = Nuit;
	if (UStaticMeshComponent* E = Etoiles.Get())
	{
		UMaterialInstanceDynamic* M = Cast<UMaterialInstanceDynamic>(E->GetMaterial(0));
		if (!M) M = E->CreateDynamicMaterialInstance(0);
		if (M) M->SetVectorParameterValue(TEXT("LuneDir"), FLinearColor(DL.X, DL.Y, DL.Z, 0));
	}
	TickDedans();
	TickCouvert();
	const float Soir = Courbe({ { 5.9f, 1.f }, { 6.9f, 0.f }, { 17.4f, 0.f }, { 18.5f, 1.f } }, Heure);
	TickLampes(Nuit, Soir);
	if (Etalon)
	{
		FPostProcessSettings& S = Etalon->Settings;
		S.bOverride_AutoExposureMethod = S.bOverride_AutoExposureBias = true;
		S.AutoExposureMethod = AEM_Manual;
		const float Dehors = Courbe({ { 5.2f, 11.0f }, { 6.1f, 11.6f }, { 6.9f, 10.6f }, { 8.f, 10.05f }, { 10.f, 10.3f }, { 12.f, 10.5f }, { 16.5f, 10.55f }, { 17.8f, 11.1f }, { 18.5f, 11.8f }, { 19.2f, 12.0f }, { 20.f, 10.8f }, { 22.f, 10.0f } }, Heure);
		const float Int = Courbe({ { 5.f, 9.4f }, { 9.f, 10.3f }, { 17.f, 10.3f }, { 21.f, 8.8f } }, Heure);
		S.AutoExposureBias = FMath::Lerp(Dehors + 0.35f + 2.1f * Couvert * (1.f - Nuit) - 0.3f * Rouge, Int, Dedans) - (bMeteo ? 0.3f : 0.f) + CVarExpo.GetValueOnGameThread();
		S.bOverride_VignetteIntensity = true; S.VignetteIntensity = 0.25f;
		S.bOverride_LumenSkylightLeaking = true; S.LumenSkylightLeaking = FMath::Lerp(0.03f, 0.22f, Couvert * (1.f - Dedans));          // sous le couvert, un peu du ciel passe entre les feuilles
		S.bOverride_BloomIntensity = true; S.BloomIntensity = FMath::Lerp(0.55f, 0.75f, Nuit);
		// une température de blanc plus basse compense une lumière chaude : couchant et pièces au feu moins orangés
		S.bOverride_WhiteTemp = true; S.WhiteTemp = FMath::Lerp(Courbe({ { 6.f, 5600.f }, { 8.f, 6000.f }, { 12.f, 6300.f }, { 16.5f, 6000.f }, { 18.2f, 5200.f }, { 19.2f, 5600.f }, { 22.f, 5600.f } }, Heure), 3900.f, Dedans);
		S.bOverride_ColorSaturation = S.bOverride_ColorContrast = true;
		S.ColorSaturation = FVector4(0.96, 0.96, 0.96, 1); S.ColorContrast = FVector4(1.05, 1.05, 1.05, 1);
	}
}

// ------------------------------------------------------------------ départ et boucle
void UVCMontagneSousSysteme::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	Collection.InitializeDependency<UVCMeteoSousSysteme>();          // inscrit avant nous, il avance avant nous : par temps dégagé, nos réglages de brume l'emportent
}

void UVCMontagneSousSysteme::OnWorldBeginPlay(UWorld& W)
{
	Super::OnWorldBeginPlay(W);
	if (!VCZones::Ici(&W, TEXT("montagne"), TEXT("L_Montagne"), Zone)) return;
	// tout de suite : le sol et les eaux de la grande carte se voient de loin, avant la pose du décor
	VCZones::Placer(W, TEXT("/Game/Montagne/Materiaux/MPC_Montagne.MPC_Montagne"), Zone);
	float H = 0.f;
	if (FParse::Value(FCommandLine::Get(), TEXT("VCMontagneHeure="), H)) Heure = H;
	FParse::Value(FCommandLine::Get(), TEXT("VCMontagneEssai="), Dossier);
	if (!Zone.bMonde || !Dossier.IsEmpty()) Poser();          // grande carte : à l'approche (Tick)
}

void UVCMontagneSousSysteme::Poser()
{
	UWorld& W = *GetWorld();
	const double D0 = FPlatformTime::Seconds();
	bEtale = Zone.bMonde && Dossier.IsEmpty();
	Donnees = Json(FPaths::ProjectDir() / TEXT("Data/montagne/montagne.json"));
	if (!Donnees.IsValid() && Zone.bMonde)
	{
		bIllisible = true;          // la zone ne se pose pas, sans plus
		UE_LOG(LogVCMontagne, Warning, TEXT("Data/montagne/montagne.json illisible : zone non posée"));
		return;
	}
	FActorSpawnParameters SP; SP.ObjectFlags |= RF_Transient;
	Porteur = W.SpawnActor<AVCMontagnePorteur>(SP);
	Porteur->SetActorTransform(Zone.T);
	if (!Donnees.IsValid()) { UE_LOG(LogVCMontagne, Error, TEXT("Data/montagne/montagne.json illisible")); return; }
	// le lac et la recherche du sol, dans le plan ; sans ces champs, les valeurs de la carte à part
	Lac = FVCMontLac(); Recherche = FVCMontRecherche();
	const TSharedPtr<FJsonObject>* Bloc;
	if (Donnees->TryGetObjectField(TEXT("lac"), Bloc))
	{
		Lac.X = Nombre(**Bloc, TEXT("x"), Lac.X); Lac.Y = Nombre(**Bloc, TEXT("y"), Lac.Y); Lac.Cap = Nombre(**Bloc, TEXT("cap"), Lac.Cap);
		Lac.A = Nombre(**Bloc, TEXT("a"), Lac.A); Lac.B = Nombre(**Bloc, TEXT("b"), Lac.B); Lac.Z = Nombre(**Bloc, TEXT("z"), Lac.Z);
		for (const auto& V : Liste(**Bloc, TEXT("contour")))
		{
			const TArray<double> Q = Nombres(V);
			if (Q.Num() > 1) Lac.Contour.Add(FVector2D(Q[0], Q[1]));
		}
	}
	if (Donnees->TryGetObjectField(TEXT("recherche_sol"), Bloc))
	{
		Recherche.Arrivee = Nombre(**Bloc, TEXT("arrivee"), Recherche.Arrivee);
		Recherche.Haut = Nombre(**Bloc, TEXT("haut"), Recherche.Haut); Recherche.Bas = Nombre(**Bloc, TEXT("bas"), Recherche.Bas);
	}
	if (!Zone.bMonde)          // les réglages de console ne sont faits que sur sa carte
	{
		for (const auto& R : ReglagesCarte)
			if (IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(R[0])) V->Set(R[1], ECVF_SetByCode);
		bReglages = true;
	}
	PoserBoites(*Donnees);          // tout de suite : le menu peut poser le joueur sur un plancher
	if (bEtale) Precharger(*Donnees);
	PoserForet();
	PoserDecor(*Donnees);
	PoserVie(*Donnees);
	Etaler([this, D0]
	{
		UWorld& Carte = *GetWorld();
		for (int32 i = 0; i < 48; ++i) Troncs.Add(Boite(FVector(0, 0, -200000), FVector(30, 30, 200), FRotator::ZeroRotator));
		MpcVille = Actif<UMaterialParameterCollection>(TEXT("/Game/Ville/Materiaux/MPC_Ville.MPC_Ville"));
		if (!Zone.bMonde)          // sur sa carte, le ciel de la zone ; dans la grande carte, on n'y touche pas
		{
			for (TActorIterator<ADirectionalLight> It(&Carte); It; ++It) Soleil = Cast<UDirectionalLightComponent>(It->GetLightComponent());
			for (TActorIterator<ASkyLight> It(&Carte); It; ++It) Ciel = It->GetLightComponent();
			for (TActorIterator<AExponentialHeightFog> It(&Carte); It; ++It) Brume = It->GetComponent();
			for (TActorIterator<ASkyAtmosphere> It(&Carte); It; ++It) Atmo = It->GetComponent();
			for (TActorIterator<AStaticMeshActor> It(&Carte); It; ++It) if (const UMaterialInterface* M = It->GetStaticMeshComponent()->GetMaterial(0); M && M->GetName().Contains(TEXT("CielEtoile"))) Etoiles = It->GetStaticMeshComponent();
		}
		FActorSpawnParameters Jetable; Jetable.ObjectFlags |= RF_Transient;
		Etalon = Carte.SpawnActor<APostProcessVolume>(Jetable);
		Etalon->bUnbound = true;
		if (Zone.bMonde) Etalon->BlendWeight = 0.f;
		Carte.RemovePostProcessVolume(Etalon); Etalon->Priority = 0.7f; Carte.InsertPostProcessVolume(Etalon);
		if (Zone.bMonde)
		{
			Ombrage = Carte.SpawnActor<APostProcessVolume>(Jetable);
			Ombrage->bUnbound = true;
			Carte.RemovePostProcessVolume(Ombrage); Ombrage->Priority = 0.69f; Carte.InsertPostProcessVolume(Ombrage);
		}
		if (UGameViewportClient* V = Carte.GetGameViewport())
		{
			SAssignNew(Ecran, SVCMontEcran, this);
			V->AddViewportWidgetContent(Ecran.ToSharedRef(), 25);
		}
		if (!Dossier.IsEmpty())
		{
			FString Fichier = FPaths::ProjectDir() / TEXT("Data/montagne/vues.json");
			FParse::Value(FCommandLine::Get(), TEXT("VCMontagneVuesFichier="), Fichier);
			if (TSharedPtr<FJsonObject> Vj = Json(Fichier); Vj.IsValid())
				for (const auto& E : Vj->GetArrayField(TEXT("vues")))
				{
					const auto Q = E->AsObject();
					FVue& X = Vues.AddDefaulted_GetRef();
					X.Nom = Texte(*Q, TEXT("nom")); X.Cmd = Texte(*Q, TEXT("cmd")); X.P = V3(Q->GetArrayField(TEXT("p"))); X.Action = Texte(*Q, TEXT("action"));
					X.Cap = float(Nombre(*Q, TEXT("cap"))); X.Tangage = float(Nombre(*Q, TEXT("tangage"))); X.Heure = float(Nombre(*Q, TEXT("heure"), 10));
					X.Champ = float(Nombre(*Q, TEXT("champ"), 75)); X.Duree = float(Nombre(*Q, TEXT("duree"), 5)); X.Pluie = float(Nombre(*Q, TEXT("pluie"), -1));
				}
			FString Seules;
			if (FParse::Value(FCommandLine::Get(), TEXT("VCMontagneVues="), Seules, false))
			{
				TArray<FString> N; Seules.ParseIntoArray(N, TEXT(","));
				Vues.RemoveAll([&](const FVue& X) { return !N.ContainsByPredicate([&](const FString& Q) { return X.Nom.StartsWith(Q); }); });
			}
		}
		if (!Zone.bMonde) { Titre = TEXT("Les monts de la Brume"); SousTitre = TEXT("Les sentiers partent d'ici. T : changer d'heure."); TTitre = -1.f; }
		UE_LOG(LogVCMontagne, Display, TEXT("montagne posée en %.2f s : %d copies, %d bêtes, %d lampes, %d sons"), FPlatformTime::Seconds() - D0, NbCopies, Betes.Num(), Lampes.Num(), Sons.Num());
	});
}

// les maillages, personnages et sons de la zone, chargés en tâche de fond avant la pose (grande carte)
void UVCMontagneSousSysteme::Precharger(const FJsonObject& O)
{
	TArray<FSoftObjectPath> L;
	auto Ajoute = [&L](const FString& Chemin) { L.AddUnique(FSoftObjectPath(Chemin)); };
	auto Personne = [&Ajoute](const FString& N) { if (!N.IsEmpty()) Ajoute(FString::Printf(TEXT("/Game/Passants/Personnages/%s/SKM_%s_v0.SKM_%s_v0"), *N, *N, *N)); };
	const TSharedPtr<FJsonObject>* C;
	if (O.TryGetObjectField(TEXT("copies"), C))
		for (const auto& E : (*C)->Values) Ajoute(Ressource(FString(*E.Key)));
	TArray<FString> Fs;
	IFileManager::Get().FindFiles(Fs, *(FPaths::ProjectDir() / TEXT("Data/montagne/inst/*.bin")), true, false);
	for (const FString& F : Fs) Ajoute(Ressource(FPaths::GetBaseFilename(F)));
	for (const TCHAR* N : { TEXT("aigrette_vol"), TEXT("vautour"), TEXT("mt_moulin_roue"), TEXT("mt_feuille_vole") }) Ajoute(Ressource(N));
	Ajoute(TEXT("/Game/Montagne/Materiaux/MI_mt_embrun.MI_mt_embrun"));
	Ajoute(TEXT("/Game/Montagne/Materiaux/MI_mt_fumee.MI_mt_fumee"));
	for (const auto& E : Liste(O, TEXT("gens"))) Personne(Texte(*E->AsObject(), TEXT("perso")));
	for (const auto& E : Liste(O, TEXT("marcheurs"))) Personne(Texte(*E->AsObject(), TEXT("perso")));
	for (const auto& E : Liste(O, TEXT("betes"))) Ajoute(Ressource(Texte(*E->AsObject(), TEXT("m"))));
	for (const auto& E : Liste(O, TEXT("sons")))
	{
		const FString N = Texte(*E->AsObject(), TEXT("nom"));
		Ajoute(FString::Printf(TEXT("%s/%s.%s"), N.StartsWith(TEXT("mt_")) ? TEXT("/Game/Montagne/Sons") : TEXT("/Game/Sons"), *N, *N));
	}
	Prepare = UAssetManager::GetStreamableManager().RequestAsyncLoad(MoveTemp(L));
}

void UVCMontagneSousSysteme::Etaler(TFunction<void()> F)
{
	if (bEtale) AFaire.Add(MoveTemp(F));
	else F();
}

void UVCMontagneSousSysteme::ParElement(const FJsonObject& O, const TCHAR* Nom, TFunction<void(const TSharedPtr<FJsonValue>&)> F)
{
	for (const TSharedPtr<FJsonValue>& E : Liste(O, Nom)) Etaler([F, E] { F(E); });
}

// les étapes de pose qui tiennent dans le budget de l'image (une au moins)
void UVCMontagneSousSysteme::Avancer(double Budget)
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

// le porteur d'une zone retirée est vidé composant par composant, puis détruit
void UVCMontagneSousSysteme::Vider(double Budget)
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

void UVCMontagneSousSysteme::Retirer()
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
	for (FVCMontSon& S : Sons) if (S.C.IsValid()) S.C->Stop();
	Auto.Reset(); bAutoCalee = false;
	if (Etalon) Etalon->Destroy();
	if (Ombrage) Ombrage->Destroy();
	if (Porteur) ARetirer.Emplace(Porteur.Get());
	Porteur = nullptr; Etalon = nullptr; Ombrage = nullptr; Embrun = nullptr; Feuillage = nullptr; Fumee = nullptr; Roue = nullptr;
	Troncs.Empty(); Lampes.Empty(); Lieux.Empty(); Maisons.Empty(); Brumes.Empty(); BrumesK.Empty(); BrumesFixes.Empty(); Fixes.Empty(); Marcheurs.Empty();
	Vautours.Empty(); Betes.Empty(); Embruns.Empty(); Feuilles.Empty(); Fumees.Empty(); Passages.Empty(); Sons.Empty(); Grille.Empty();
	NbCopies = 0; Sur = FVector::ZeroVector; NuitEcrite = -1.f; Dedans = 0.f; Couvert = 0.f; InviteF.Reset(); bAnnonce = false;
	UE_LOG(LogVCMontagne, Display, TEXT("montagne retirée (le joueur est loin)"));
}

void UVCMontagneSousSysteme::Deinitialize()
{
	if (UWorld* W = GetWorld()) if (UGameViewportClient* V = W->GetGameViewport(); V && Ecran.IsValid()) V->RemoveViewportWidgetContent(Ecran.ToSharedRef());
	Ecran.Reset();
	AFaire.Empty();
	if (Prepare.IsValid())
	{
		if (Prepare->IsLoadingInProgress()) Prepare->CancelHandle(); else Prepare->ReleaseHandle();
		Prepare.Reset();
	}
	Auto.Reset();
	if (bReglages)
		for (const auto& R : ReglagesCarte)
			if (IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(R[0]))
			{
				const FString Avant = V->GetString();
				V->Unset(ECVF_SetByCode);
				UE_LOG(LogVCMontagne, Display, TEXT("réglage rendu en quittant : %s %s -> %s"), R[0], *Avant, *V->GetString());
			}
	Super::Deinitialize();
}

void UVCMontagneSousSysteme::Tick(float Dt)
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
		const double D = Zone.Distance(Pion->GetActorLocation());
		if (!Porteur && !bIllisible && D < Zone.Rayon) Poser();
		else if (Porteur && D > Zone.Rayon + 200.0 && Dossier.IsEmpty()) Retirer();
		if (AFaire.Num()) { Avancer(D < 150.0 ? 0.03 : 0.004); return; }
	}
	if (!Porteur) return;
	Dt = FMath::Min(Dt, 0.1f);
	Horloge += Dt;
	PC = W->GetFirstPlayerController();
	Perso = PC.IsValid() ? Cast<ACharacter>(PC->GetPawn()) : nullptr;
	if (!PC.IsValid() || !PC->PlayerCameraManager) return;
	TickEssai(Dt);
	TickAller(Dt);
	TickHeure(Dt);
	Actionner();
	TickProche(Dt);
	Recaler(Dt);
	TickVie(Dt);
	TickFeuilles(Dt);
	TickFumees(Dt);
	TickLieux(Dt);
	TickSons(Dt);
}

// arrivé depuis la ville (VCMontagneDepart) : on capture, on va à la camionnette, on capture et on rentre
void UVCMontagneSousSysteme::TickAller(float Dt)
{
	static double Trace = 0.0;
	if (!VCMontagneAller::Dossier().IsEmpty() && FPlatformTime::Seconds() > Trace)          // suivi de l'essai dans le journal
	{
		Trace = FPlatformTime::Seconds() + 20.0;
		int32 Reste = 0;
#if WITH_EDITOR
		Reste = FAssetCompilingManager::Get().GetNumRemainingAssets();
#endif
		UE_LOG(LogVCMontagne, Display, TEXT("essai aller : étape %d, horloge %.0f, personnage %d, passages %d, éléments en préparation %d"), VCMontagneAller::Etape, Horloge, Perso.IsValid() ? 1 : 0, Passages.Num(), Reste);
	}
	if (VCMontagneAller::Dossier().IsEmpty() || VCMontagneAller::Etape == 0 || VCMontagneAller::Etape > 3 || Horloge < 30.f || !Perso.IsValid() || !Passages.Num()) return;
#if WITH_EDITOR
	if (Horloge < 600.f && FAssetCompilingManager::Get().GetNumRemainingAssets() > 0) return;
#endif
	const float Avant = TAller;
	TAller += Dt;
	if (Avant == 0.f) PC->ConsoleCommand(TEXT("DisableAllScreenMessages"));
	if (Avant < 6.f && TAller >= 6.f)
	{
		FScreenshotRequest::RequestScreenshot(VCMontagneAller::Dossier() / TEXT("aller_2_montagne.png"), true, false);
		const FVector P = Plan(Perso->GetActorLocation());
		UE_LOG(LogVCMontagne, Display, TEXT("essai aller : arrivé en %.1f %.1f %.1f"), P.X, P.Y, P.Z);
	}
	if (Avant < 8.f && TAller >= 8.f)
	{
		const FVector2D P = Passages[0].P + FVector2D(2.5, -2.5);
		Perso->TeleportTo(Ue(P.X, P.Y, Sol(P.X, P.Y, Recherche.Arrivee) + 1.0), FRotator(0, 135, 0), false, true);
		PC->SetControlRotation(FRotator(-10, 135, 0));
		VCMontagneAller::Etape = 2;
	}
	if (Avant < 12.f && TAller >= 12.f) FScreenshotRequest::RequestScreenshot(VCMontagneAller::Dossier() / TEXT("aller_3_passage.png"), true, false);
	if (Avant < 14.f && TAller >= 14.f) VCMontagneAller::Etape = 3;          // Actionner fait le retour, comme avec E
}

void UVCMontagneSousSysteme::TickEssai(float Dt)
{
	if (Dossier.IsEmpty() || Horloge < 20.0 || !Vues.Num() || !Perso.IsValid()) return;
#if WITH_EDITOR
	// en « -game » sur le contenu non cuit : pas de capture tant que des matières ou des maillages se préparent (10 minutes au plus)
	if (IVue < 0 && Horloge < 600.f && FAssetCompilingManager::Get().GetNumRemainingAssets() > 0) return;
#endif
	TVue += Dt;
	static bool bSuite = false;          // « bouge » : une deuxième image juste après la première, pour voir ce qui remue
	auto Pose = [&](int32 k)
	{
		bSuite = false;
		IVue = k; TVue = 0.f; SommeDt = SommeGpu = 0.f; NbDt = 0; bPris = false;
		const FVue& X = Vues[k];
		ReglerHeure(X.Heure);
		TArray<FString> Commandes; X.Cmd.ParseIntoArray(Commandes, TEXT(";"));          // essais de réglages (vues de mise au point)
		for (const FString& Q : Commandes) PC->ConsoleCommand(Q);
		// temps de la vue (indice dans Data/meteo.json), dégagé sinon : les captures ne dépendent pas du choix enregistré du joueur
		if (UVCMeteoSousSysteme* M = UVCMeteoSousSysteme::Obtenir(this)) M->Choisir(X.Pluie >= 0.f ? int32(X.Pluie) : 0, true, false);
		if (X.Action != TEXT("marche"))          // caméra libre ; le promeneur, caché, attend derrière pour que l'ombre et le chargement suivent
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
		Perso->SetActorEnableCollision(true);
		Perso->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
		PC->SetViewTarget(Perso.Get());
		PC->SetControlRotation(FRotator(X.Tangage ? X.Tangage : -9.f, Zone.Lacet(-X.Cap), 0));
		Perso->TeleportTo(Monde(X.P.X, X.P.Y, X.P.Z + 0.95), FRotator(0, Zone.Lacet(-X.Cap), 0), false, true);
	};
	if (IVue < 0) { PC->ConsoleCommand(TEXT("DisableAllScreenMessages")); TTitre = 100.f; Pose(0); return; }
	const FVue& X = Vues[IVue];
	TTitre = 100.f;
	if (X.Action == TEXT("marche"))
	{
		Perso->AddMovementInput(FRotator(0, Zone.Lacet(-X.Cap), 0).Vector(), 1.f);
		if (int32(TVue) != int32(TVue - Dt))
		{
			const FVector P = Plan(Perso->GetActorLocation());
			UE_LOG(LogVCMontagne, Display, TEXT("essai %s %.0f s : joueur %.2f %.2f %.2f"), *X.Nom, TVue, P.X, P.Y, P.Z);
		}
	}
	if (TVue > X.Duree * 0.5f && !bPris) { SommeDt += FApp::GetDeltaTime(); SommeGpu += FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles()); ++NbDt; }
	if (TVue > X.Duree && !bPris)
	{
		bPris = true;
		FScreenshotRequest::RequestScreenshot(Dossier / (X.Nom + TEXT(".png")), true, false);
		const FVector P = Plan(Perso->GetActorLocation());
		Mesures += FString::Printf(TEXT("%s\t%.1f ms\tGPU %.1f ms\tjoueur %.2f %.2f %.2f\n"), *X.Nom, 1000.f * SommeDt / FMath::Max(1, NbDt), SommeGpu / FMath::Max(1, NbDt), P.X, P.Y, P.Z);
		FFileHelper::SaveStringToFile(Mesures, *(Dossier / TEXT("mesures.txt")), FFileHelper::EEncodingOptions::ForceUTF8);
		return;
	}
	if (bPris && !bSuite && X.Action == TEXT("bouge") && TVue > X.Duree + 0.12f)
	{
		bSuite = true;
		FScreenshotRequest::RequestScreenshot(Dossier / (X.Nom + TEXT("_b.png")), true, false);
		return;
	}
	if (bPris && TVue > X.Duree + 1.0f)
	{
		if (IVue + 1 < Vues.Num()) { Pose(IVue + 1); return; }
		UE_LOG(LogVCMontagne, Display, TEXT("essai fini"));
		FPlatformMisc::RequestExit(false, TEXT("VCMontagne"));
	}
}
