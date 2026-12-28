#include "VCQuartier.h"

#include "Animation/AnimSequence.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/AudioComponent.h"
#include "Components/BoxComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/GameViewportClient.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/StreamableManager.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstance.h"
#include "Materials/MaterialParameterCollection.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Serialization/JsonSerializer.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundWave.h"
#include "RenderTimer.h"
#include "DynamicRHI.h"
#include "RHIStats.h"
#include "UnrealClient.h"
#include "VCHabillage.h"
#include "VCMeteo.h"
#include "Widgets/SLeafWidget.h"
#if WITH_EDITOR
#include "AssetCompilingManager.h"
#endif

DEFINE_LOG_CATEGORY_STATIC(LogVCQuartier, Log, All);

using namespace VCOutils;

namespace
{
	constexpr int32 ParLot = 8000;          // grande carte : un lot lourd est posé en plusieurs fois

	/** Titre du lieu, invite et compteur, au style du jeu. */
	class SVCQuartierEcran : public SLeafWidget
	{
	public:
		SLATE_BEGIN_ARGS(SVCQuartierEcran) {}
		SLATE_END_ARGS()
		void Construct(const FArguments&, UVCQuartierSousSysteme* S) { Moi = S; SetVisibility(EVisibility::HitTestInvisible); FVCHabillage::Obtenir().Charger(); }
		virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(1920, 1080); }
		virtual bool ComputeVolatility() const override { return true; }
		virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&, FSlateWindowElementList& L, int32 C, const FWidgetStyle&, bool) const override
		{
			const UVCQuartierSousSysteme* S = Moi.Get();
			if (!S || !S->EcranVisible()) return C;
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
				T.Texte(I, T.Largeur() * 0.5f + 1.5f, S->HauteurInvite() + 1.5f, 25, FLinearColor(0, 0, 0, 0.85f), 0.5f); T.Suivante();
				T.Texte(I, T.Largeur() * 0.5f, S->HauteurInvite(), 25, VCCouleur::Creme, 0.5f);
			}
			if (const FString V = S->Compteur(); !V.IsEmpty())
			{
				FVCToile T(G, L, C, 1.f);
				T.Texte(V, T.Largeur() - 118.5f, 971.5f, 34, FLinearColor(0, 0, 0, 0.85f), 0.5f); T.Suivante();
				T.Texte(V, T.Largeur() - 120.f, 970, 34, VCCouleur::Creme, 0.5f);
			}
			return C + 4;
		}
		TWeakObjectPtr<UVCQuartierSousSysteme> Moi;
	};

	/** Les copies d'un fichier binaire (réels de 4 octets, `colonnes` par copie) ajoutées à T, avec leur teinte s'il y en a une. */
	bool LireBinaire(const FString& Fichier, const FJsonObject& Pose, TArray<FTransform>& T, TArray<float>& Teintes)
	{
		enum { X, Y, Z, Angle, AngleDeg, E, Teinte, TangageDeg, Roulis, Tangage, Ignoree };
		static const TMap<FString, int32> NOMS = { { TEXT("x"), X }, { TEXT("y"), Y }, { TEXT("z"), Z }, { TEXT("angle"), Angle }, { TEXT("angle_deg"), AngleDeg }, { TEXT("e"), E },
			{ TEXT("teinte"), Teinte }, { TEXT("tangage_deg"), TangageDeg }, { TEXT("roulis"), Roulis }, { TEXT("tangage"), Tangage } };
		TArray<int32> Col;
		for (const auto& V : Liste(Pose, TEXT("colonnes"))) { const int32* K = NOMS.Find(V->AsString()); Col.Add(K ? *K : int32(Ignoree)); }
		TArray<uint8> Octets;
		if (!Col.Num() || !FFileHelper::LoadFileToArray(Octets, *Fichier)) return false;
		const float* V = reinterpret_cast<const float*>(Octets.GetData());
		const int32 N = Octets.Num() / (Col.Num() * sizeof(float));
		const bool bTeinte = Col.Contains(int32(Teinte));
		T.Reserve(T.Num() + N);
		for (int32 i = 0; i < N; ++i, V += Col.Num())
		{
			float Q[Ignoree + 1] = { 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0 };
			for (int32 k = 0; k < Col.Num(); ++k) Q[Col[k]] = V[k];
			FQuat R = FRotator(Q[TangageDeg], -Q[AngleDeg] - FMath::RadiansToDegrees(Q[Angle]), 0).Quaternion();
			if (Q[Tangage] != 0.f || Q[Roulis] != 0.f) R = R * FQuat(FVector::RightVector, Q[Tangage]) * FQuat(FVector::ForwardVector, -Q[Roulis]);          // symétrie en y, comme les positions
			T.Emplace(R, Ue(Q[X], Q[Y], Q[Z]), FVector(Q[E]));
			if (bTeinte) Teintes.Add(Q[Teinte]);
		}
		return true;
	}
}

AVCQuartierPorteur::AVCQuartierPorteur()
{
	PrimaryActorTick.bCanEverTick = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Racine"));
	RootComponent->SetMobility(EComponentMobility::Movable);
}

// ------------------------------------------------------------------ règles d'affichage
void FVCRegles::Lire(const FJsonObject& O)
{
	if (const FVals& C = Liste(O, TEXT("cull")); C.Num() == 2) { CullDebut = C[0]->AsNumber(); CullFin = C[1]->AsNumber(); }
	Des = Nombre(O, TEXT("des")); Vent = Nombre(O, TEXT("vent")); Tronc = Nombre(O, TEXT("tronc")); Cache = Texte(O, TEXT("cache"));
	O.TryGetBoolField(TEXT("ombre"), bOmbre); O.TryGetBoolField(TEXT("rayons"), bRayons); O.TryGetBoolField(TEXT("champ"), bChamp);
	O.TryGetBoolField(TEXT("indirect"), bIndirect); O.TryGetBoolField(TEXT("solide"), bSolide); O.TryGetBoolField(TEXT("seul"), bSeul);
}

void FVCRegles::Appliquer(UInstancedStaticMeshComponent& C) const
{
	if (CullFin > 0.0) C.SetCullDistances(int32(CullDebut * 100.0 + 0.5), int32(CullFin * 100.0 + 0.5));
	if (Des > 0.0) C.InstanceMinDrawDistance = int32(Des * 100.0);
	if (Vent > 0.0) C.WorldPositionOffsetDisableDistance = FMath::Max(1, int32(Vent * 100.0 + 0.5));
	if (!bOmbre) C.CastShadow = C.bCastDynamicShadow = false;
	C.bVisibleInRayTracing = bRayons;
	C.bAffectDistanceFieldLighting = bChamp;
	C.bAffectDynamicIndirectLighting = bIndirect;
	if (Cache == TEXT("statique")) C.ShadowCacheInvalidationBehavior = EShadowCacheInvalidationBehavior::Static;
	else if (Cache == TEXT("rigide")) C.ShadowCacheInvalidationBehavior = EShadowCacheInvalidationBehavior::Rigid;
	if (bSolide) C.SetCollisionProfileName(TEXT("BlockAll"));
	else C.SetCollisionEnabled(ECollisionEnabled::NoCollision);
}

// ------------------------------------------------------------------ briques
UStaticMeshComponent* UVCQuartierSousSysteme::Piece(const FString& Nom, USceneComponent* Parent, const FTransform& T)
{
	UStaticMesh* M = Actif<UStaticMesh>(Ressource(Nom));
	if (!M) { UE_LOG(LogVCQuartier, Warning, TEXT("%s : maillage absent, %s"), Cle(), *Nom); return nullptr; }
	if (!Parent) Parent = Porteur->GetRootComponent();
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

UInstancedStaticMeshComponent* UVCQuartierSousSysteme::Copies(const FString& Nom, int32 NbPerso)
{
	UStaticMesh* M = Actif<UStaticMesh>(Ressource(Nom));
	if (!M) { UE_LOG(LogVCQuartier, Warning, TEXT("%s : maillage absent, %s"), Cle(), *Nom); return nullptr; }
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

UBoxComponent* UVCQuartierSousSysteme::Boite(const FVector& Centre, const FVector& Demi, const FRotator& R, AActor* A)
{
	if (!A) A = Porteur;
	UBoxComponent* B = NewObject<UBoxComponent>(A, NAME_None, RF_Transient);
	B->SetMobility(EComponentMobility::Movable);
	B->InitBoxExtent(Demi);
	B->SetCollisionProfileName(TEXT("BlockAll"));
	B->SetGenerateOverlapEvents(false);
	B->SetCanEverAffectNavigation(false);
	B->CanCharacterStepUpOn = ECB_Yes;
	B->SetupAttachment(A->GetRootComponent());
	B->SetRelativeLocationAndRotation(Centre, R);
	B->RegisterComponent();
	return B;
}

UBoxComponent* UVCQuartierSousSysteme::Boite(const TArray<double>& Q, AActor* A)
{
	return Boite(Ue(Q[0], Q[1], Q[2]), FVector(Q[3], Q[4], Q[5]) * 100.0, FRotator(Q.Num() > 7 ? FMath::RadiansToDegrees(Q[7]) : 0.0, Q.Num() > 6 ? -FMath::RadiansToDegrees(Q[6]) : 0.0, 0), A);
}

USkeletalMeshComponent* UVCQuartierSousSysteme::Gens(const FString& Nom, const FVector& P, float Lacet, USceneComponent* Parent)
{
	USkeletalMesh* M = Actif<USkeletalMesh>(CheminPersonne(Nom));
	if (!M) { UE_LOG(LogVCQuartier, Warning, TEXT("%s : personnage absent, %s"), Cle(), *Nom); return nullptr; }
	if (!Parent) Parent = Porteur->GetRootComponent();
	USkeletalMeshComponent* C = NewObject<USkeletalMeshComponent>(Parent->GetOwner(), NAME_None, RF_Transient);
	C->SetMobility(EComponentMobility::Movable);
	C->SetSkeletalMeshAsset(M);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetGenerateOverlapEvents(false);
	C->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	C->bEnableUpdateRateOptimizations = true;
	C->LDMaxDrawDistance = LoinGens;
	C->SetupAttachment(Parent);
	C->SetRelativeLocationAndRotation(P, FRotator(0, Lacet, 0));
	C->RegisterComponent();
	for (int32 i = 0; i < 9; ++i) C->SetCustomPrimitiveDataFloat(i, 1.f);          // teintes d'origine
	return C;
}

USkeletalMeshComponent* UVCQuartierSousSysteme::Animal(const FString& Espece, const FString& Robe, const FVector& P, float Lacet)
{
	USkeletalMesh* M = Actif<USkeletalMesh>(CheminAnimal(Espece));
	if (!M) { UE_LOG(LogVCQuartier, Warning, TEXT("%s : animal absent, %s"), Cle(), *Espece); return nullptr; }
	USkeletalMeshComponent* C = NewObject<USkeletalMeshComponent>(Porteur, NAME_None, RF_Transient);
	C->SetMobility(EComponentMobility::Movable);
	C->SetSkeletalMeshAsset(M);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	C->LDMaxDrawDistance = LoinAnimaux;
	C->SetupAttachment(Porteur->GetRootComponent());
	C->SetRelativeLocationAndRotation(P, FRotator(0, Lacet, 0));
	C->RegisterComponent();
	const FString N = FString::Printf(TEXT("MI_%s_%s"), *Espece, *Robe);
	if (UMaterialInterface* Mi = Actif<UMaterialInterface>(FString::Printf(TEXT("/Game/Animaux/Materiaux/%s.%s"), *N, *N))) C->SetMaterial(0, Mi);
	return C;
}

UAnimSequence* UVCQuartierSousSysteme::Clip(const FString& Sexe, const FString& Nom) const
{
	const FString N = FString::Printf(TEXT("A_%s_%s"), *Sexe, *Nom);
	return Actif<UAnimSequence>(FString::Printf(TEXT("/Game/Passants/Animations/%s/%s.%s"), *Sexe, *N, *N));
}

void UVCQuartierSousSysteme::Jouer(USkeletalMeshComponent* C, UAnimSequence* A, float Depart) const
{
	if (!C || !A) return;
	C->PlayAnimation(A, true);
	C->SetPosition(Depart >= 0.f ? Depart : FMath::FRand() * A->GetPlayLength(), false);
}

UAudioComponent* UVCQuartierSousSysteme::Son(const FString& Nom, const FVector& P, float Volume, float Rayon, float Portee, USceneComponent* Parent)
{
	USoundBase* S = Actif<USoundBase>(CheminSon(Nom));
	if (!S) { UE_LOG(LogVCQuartier, Warning, TEXT("%s : son absent, %s"), Cle(), *Nom); return nullptr; }
	if (USoundWave* W = Cast<USoundWave>(S)) W->bLooping = true;          // en mémoire seulement
	if (!Parent) Parent = Porteur->GetRootComponent();
	UAudioComponent* C = NewObject<UAudioComponent>(Parent->GetOwner(), NAME_None, RF_Transient);
	C->SetSound(S);
	C->SetupAttachment(Parent);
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

void UVCQuartierSousSysteme::Sonner(const FString& Nom, const FVector& P, float Volume, float Portee, float Grave)
{
	USoundBase* S = Actif<USoundBase>(CheminSon(Nom));
	if (!S) return;
	USoundAttenuation* At = NewObject<USoundAttenuation>(Porteur);
	FSoundAttenuationSettings& R = At->Attenuation;
	R.bAttenuate = R.bSpatialize = true; R.AttenuationShapeExtents = FVector(RayonCris, 0, 0); R.FalloffDistance = Portee * 100.f;
	UGameplayStatics::PlaySoundAtLocation(this, S, P, Volume, Grave * FMath::FRandRange(0.95f, 1.05f), 0.f, At);
}

/** p (m), t (K), r (portée, m), source (cm), loin et fondu (m), ombre ; la puissance w et le genre g sont lus par le quartier. */
UPointLightComponent* UVCQuartierSousSysteme::Lampe(const FJsonObject& Q)
{
	const FVector P = V3(Liste(Q, TEXT("p")));
	UPointLightComponent* L = NewObject<UPointLightComponent>(Porteur, NAME_None, RF_Transient);
	L->SetMobility(EComponentMobility::Movable);
	L->SetupAttachment(Porteur->GetRootComponent());
	L->SetRelativeLocation(Ue(P.X, P.Y, P.Z));
	L->IntensityUnits = ELightUnits::Candelas; L->Intensity = 0.f; L->bUseTemperature = true;
	L->Temperature = float(Nombre(Q, TEXT("t"), 2200.0));
	L->AttenuationRadius = float(Nombre(Q, TEXT("r"), 12.0) * 100.0);
	L->SourceRadius = float(Nombre(Q, TEXT("source"), 6.0));
	L->MaxDrawDistance = float(Nombre(Q, TEXT("loin"), 300.0) * 100.0); L->MaxDistanceFadeRange = float(Nombre(Q, TEXT("fondu"), 20.0) * 100.0);
	L->SpecularScale = float(Nombre(Q, TEXT("reflet"), 1.0));
	L->VolumetricScatteringIntensity = float(Nombre(Q, TEXT("halo"), 1.0));
	bool bOmbre = true; Q.TryGetBoolField(TEXT("ombre"), bOmbre);
	L->CastShadows = bOmbre;
	L->bAllowMegaLights = true;
	L->RegisterComponent();
	return L;
}

float UVCQuartierSousSysteme::Sol(double X, double Y, double Haut) const
{
	FHitResult H;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(VCQuartierSol), true);
	if (Perso.IsValid()) Q.AddIgnoredActor(Perso.Get());
	return GetWorld()->LineTraceSingleByObjectType(H, Monde(X, Y, Haut), Monde(X, Y, Haut - 12.0), FCollisionObjectQueryParams(ECC_WorldStatic), Q) ? float(Plan(H.ImpactPoint).Z) : float(Haut - 1.0);
}

// ------------------------------------------------------------------ étalement
void UVCQuartierSousSysteme::Etaler(TFunction<void()> F)
{
	if (bEtale) AFaire.Add(MoveTemp(F));
	else F();
}

void UVCQuartierSousSysteme::ParElement(const FJsonObject& O, const TCHAR* Nom, TFunction<void(const TSharedPtr<FJsonValue>&)> F)
{
	for (const TSharedPtr<FJsonValue>& E : Liste(O, Nom)) Etaler([F, E] { F(E); });
}

/** Les étapes de pose qui tiennent dans le budget de l'image (une au moins). */
void UVCQuartierSousSysteme::Avancer(double Budget)
{
	if (Prepare.IsValid() && Prepare->IsLoadingInProgress()) return;
	const double Fin_ = FPlatformTime::Seconds() + Budget;
	do
	{
		const TFunction<void()> F = MoveTemp(AFaire[Rang++]);
		F();
	}
	while (Rang < AFaire.Num() && FPlatformTime::Seconds() < Fin_);
	if (Rang >= AFaire.Num()) { AFaire.Empty(); Rang = 0; }
}

/** Les porteurs d'un quartier retiré sont vidés composant par composant, puis détruits. */
void UVCQuartierSousSysteme::Vider(double Budget)
{
	const double Fin_ = FPlatformTime::Seconds() + Budget;
	while (ARetirer.Num() && FPlatformTime::Seconds() < Fin_)
	{
		if (AActor* A = ARetirer.Last().Get())
		{
			TArray<UActorComponent*> Morceaux;
			A->GetComponents(Morceaux);
			for (UActorComponent* C : Morceaux)
				if (C != A->GetRootComponent())
				{
					C->DestroyComponent();
					if (FPlatformTime::Seconds() >= Fin_) return;
				}
			A->Destroy();
		}
		ARetirer.Pop();
	}
}

// ------------------------------------------------------------------ cycle de vie
bool UVCQuartierSousSysteme::ShouldCreateSubsystem(UObject* Outer) const
{
	FVCZone Z;          // sa carte, ou la grande carte si Data/zones.json place le quartier
	return VCZones::Ici(Cast<UWorld>(Outer), Cle(), Carte(), Z);
}

void UVCQuartierSousSysteme::OnWorldBeginPlay(UWorld& W)
{
	Super::OnWorldBeginPlay(W);
	if (!VCZones::Ici(&W, Cle(), Carte(), Zone)) return;
	// tout de suite : le sol et les eaux de la grande carte se voient de loin, avant la pose du décor
	if (const FString C = Collection(); !C.IsEmpty()) VCZones::Placer(W, *C, Zone);
	FParse::Value(FCommandLine::Get(), *FString::Printf(TEXT("%sHeure="), Option()), Heure);
	FParse::Value(FCommandLine::Get(), *FString::Printf(TEXT("%sEssai="), Option()), Dossier);
	if (!Zone.bMonde || Force()) Poser();          // grande carte : à l'approche (Suivre)
}

void UVCQuartierSousSysteme::Poser()
{
	UWorld& W = *GetWorld();
	const double Debut = FPlatformTime::Seconds();
	bEtale = Zone.bMonde && !Force();
	NbCopies = NbLots = 0;
	const FString F = FPaths::ProjectDir() / TEXT("Data/secteurs") / Cle() + TEXT(".json");
	Donnees = Json(F);
	if (!Donnees.IsValid()) { bIllisible = true; UE_LOG(LogVCQuartier, Error, TEXT("%s illisible : quartier non posé"), *F); return; }
	FActorSpawnParameters SP; SP.ObjectFlags |= RF_Transient;
	Porteur = W.SpawnActor<AVCQuartierPorteur>(SP);
	Porteur->SetActorTransform(Zone.T);
	const FJsonObject& O = *Donnees;
	Preparer(O);
	// les collisions tout de suite : le menu peut poser le joueur sur un ponton ou un plancher
	for (const TCHAR* N : { TEXT("collisions"), Zone.bMonde ? TEXT("collisions_monde") : TEXT("collisions_carte") })
		for (const auto& V : Liste(O, N)) Boite(Nombres(V));
	if (bEtale) Precharger(O);
	PoserCopies(O);
	PoserCommun(O);
	PoserPropre(O);
	Etaler([this, Debut] { Terminer(Debut); });
}

void UVCQuartierSousSysteme::PoserCopies(const FJsonObject& O)
{
	// un lot par maillage et par jeu de règles, dans l'ordre de la fiche
	struct FLot { FString Nom; FVCRegles R; TArray<TSharedPtr<FJsonObject>> Parts; };
	TArray<TSharedRef<FLot>> Lots;
	TMap<FString, int32> Rangs;
	for (const auto& V : Liste(O, TEXT("poses")))
	{
		const TSharedPtr<FJsonObject> Q = V->AsObject();
		if (const FString Ou = Texte(*Q, TEXT("ou")); !Ou.IsEmpty() && (Ou == TEXT("monde")) != Zone.bMonde) continue;
		FString Marque;
		const TSharedPtr<FJsonObject>* R = nullptr;          // reste nul si la pose n'a pas de règles
		if (Q->TryGetObjectField(TEXT("regles"), R)) FJsonSerializer::Serialize(R->ToSharedRef(), TJsonWriterFactory<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>::Create(&Marque));
		const FString Nom = Texte(*Q, TEXT("asset"));
		// les copies à teinte ont leur lot à elles : mêlées à des copies sans teinte, elles la perdraient
		if (Liste(*Q, TEXT("colonnes")).ContainsByPredicate([](const TSharedPtr<FJsonValue>& C) { return C->AsString() == TEXT("teinte"); })) Marque += TEXT("+teinte");
		const int32* i = Rangs.Find(Nom + Marque);
		if (!i)
		{
			TSharedRef<FLot> L = MakeShared<FLot>();
			L->Nom = Nom;
			if (R) L->R.Lire(**R);
			i = &Rangs.Add(Nom + Marque, Lots.Add(L));
		}
		Lots[*i]->Parts.Add(Q);
	}
	for (const TSharedRef<FLot>& L : Lots)
		Etaler([this, L]
		{
			TArray<FTransform> T;
			TArray<float> Teintes;
			for (const TSharedPtr<FJsonObject>& Q : L->Parts)
			{
				if (const FString F = Texte(*Q, TEXT("fichier")); !F.IsEmpty())
				{
					if (!LireBinaire(FPaths::ProjectDir() / TEXT("Data/secteurs") / Cle() / F, *Q, T, Teintes)) UE_LOG(LogVCQuartier, Warning, TEXT("%s : copies illisibles, %s"), Cle(), *F);
					continue;
				}
				for (const auto& V : Liste(*Q, TEXT("poses")))
				{
					const TArray<double> C = Nombres(V);          // x, y, z, angle, puis une échelle ou trois
					const double E = C.Num() > 4 ? C[4] : 1.0;
					T.Emplace(FRotator(0, Deg(C[3]), 0), Ue(C[0], C[1], C[2]), C.Num() > 6 ? FVector(E, C[5], C[6]) : FVector(E));
				}
			}
			if (!T.Num()) return;
			if (L->R.bSeul)
			{
				for (const FTransform& P : T)
					if (UStaticMeshComponent* C = Piece(L->Nom, nullptr, P))
					{
						if (L->R.CullFin > 0.0) { C->LDMaxDrawDistance = float(L->R.CullFin * 100.0); C->MarkRenderStateDirty(); }
						SeulePosee(L->Nom, C);
					}
				return;
			}
			UStaticMesh* M = Actif<UStaticMesh>(Ressource(L->Nom));
			if (!M) { UE_LOG(LogVCQuartier, Warning, TEXT("%s : maillage absent, %s"), Cle(), *L->Nom); return; }
			auto Part = [this, L, M](const TArray<FTransform>& P, const TArray<float>& Tt)
			{
				UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(Porteur, NAME_None, RF_Transient);
				C->SetMobility(EComponentMobility::Movable);
				C->SetStaticMesh(M);
				C->SetGenerateOverlapEvents(false);
				C->SetCanEverAffectNavigation(false);
				L->R.Appliquer(*C);
				C->SetupAttachment(Porteur->GetRootComponent());
				C->NumCustomDataFloats = Tt.Num() == P.Num() ? 1 : 0;
				C->AddInstances(P, false, false);          // repère du porteur
				if (C->NumCustomDataFloats) C->PerInstanceSMCustomData = Tt;
				C->RegisterComponent();
				NbCopies += P.Num(); ++NbLots;
			};
			LotPose(L->Nom, L->R, T);
			if (!bEtale || T.Num() <= ParLot) { Part(T, Teintes); return; }
			// les parts passent juste après cette étape : l'ordre de la fiche est gardé
			for (int32 i = 0, k = 0; i < T.Num(); i += ParLot, ++k)
			{
				const int32 N = FMath::Min(ParLot, T.Num() - i);
				AFaire.Insert(TFunction<void()>([Part, P = TArray<FTransform>(T.GetData() + i, N), Tt = Teintes.Num() ? TArray<float>(Teintes.GetData() + i, N) : TArray<float>()] { Part(P, Tt); }), Rang + k);
			}
		});
}

void UVCQuartierSousSysteme::PoserCommun(const FJsonObject& O)
{
	const FJsonObject* Tout = &O;          // Donnees le garde tant que la pose dure
	Etaler([this, Tout]
	{
		for (const auto& V : Liste(*Tout, TEXT("lampes")))
			if (UPointLightComponent* L = Lampe(*V->AsObject())) LampePosee(L, *V->AsObject());
		for (const auto& V : Liste(*Tout, TEXT("sons")))
		{
			const FJsonObject& Q = *V->AsObject();
			const FVector P = V3(Liste(Q, TEXT("p")));
			if (Nombre(Q, TEXT("vol"), 0.5) <= 0.0) continue;          // coupé dans la fiche
			if (UAudioComponent* C = Son(Texte(Q, TEXT("nom")), Ue(P.X, P.Y, P.Z), float(Nombre(Q, TEXT("vol"), 0.5)), float(Nombre(Q, TEXT("rayon"), 3.0)), float(Nombre(Q, TEXT("portee"), 15.0)))) SonPose(C, Q);
		}
		for (const auto& V : Liste(*Tout, TEXT("lieux")))
		{
			const auto Q = V->AsObject();
			const FString Nom = Texte(*Q, TEXT("nom"));
			Lieux.Add({ Nom, Texte(*Q, TEXT("texte")), FVector2D(V3(Liste(*Q, TEXT("p")))), Decouverts.Contains(Nom) });
		}
		if (!Zone.bMonde)          // dans la grande carte, on va à pied ou en voiture : pas de passages
			for (const auto& V : Liste(*Tout, TEXT("passages")))
			{
				const auto Q = V->AsObject();
				Passages.Add({ FVector2D(V3(Liste(*Q, TEXT("p")))), float(Nombre(*Q, TEXT("rayon"), 8)), Texte(*Q, TEXT("nom")), Texte(*Q, TEXT("carte")), int32(Nombre(*Q, TEXT("lieu"))) });
			}
	});
}

void UVCQuartierSousSysteme::Terminer(double Debut)
{
	UWorld& W = *GetWorld();
	MpcVille = Actif<UMaterialParameterCollection>(TEXT("/Game/Ville/Materiaux/MPC_Ville.MPC_Ville"));
	if (!Zone.bMonde)          // sur sa carte, le ciel du quartier ; dans la grande carte, on n'y touche pas
	{
		for (TActorIterator<ADirectionalLight> It(&W); It; ++It) Soleil = Cast<UDirectionalLightComponent>(It->GetLightComponent());
		for (TActorIterator<ASkyLight> It(&W); It; ++It) Ciel = It->GetLightComponent();
		for (TActorIterator<AExponentialHeightFog> It(&W); It; ++It) Brume = It->GetComponent();
		for (TActorIterator<ASkyAtmosphere> It(&W); It; ++It) Atmo = It->GetComponent();
		for (TActorIterator<AStaticMeshActor> It(&W); It; ++It) if (const UMaterialInterface* M = It->GetStaticMeshComponent()->GetMaterial(0); M && M->GetName().Contains(TEXT("CielEtoile"))) Etoiles = It->GetStaticMeshComponent();
	}
	FActorSpawnParameters SP; SP.ObjectFlags |= RF_Transient;
	Etalon = W.SpawnActor<APostProcessVolume>(SP);
	Etalon->bUnbound = true;
	if (Zone.bMonde) Etalon->BlendWeight = 0.f;
	W.RemovePostProcessVolume(Etalon); Etalon->Priority = 0.7f; W.InsertPostProcessVolume(Etalon);
	if (UGameViewportClient* V = W.GetGameViewport())
	{
		SAssignNew(Ecran, SVCQuartierEcran, this);
		V->AddViewportWidgetContent(Ecran.ToSharedRef(), 25);
	}
	if (EnEssai())
	{
		FString Fichier = FPaths::ProjectDir() / TEXT("Data") / Cle() / TEXT("vues.json"), Seules;
		FParse::Value(FCommandLine::Get(), *FString::Printf(TEXT("%sVuesFichier="), Option()), Fichier);
		if (const TSharedPtr<FJsonObject> Vj = Json(Fichier))
			for (const auto& E : Liste(*Vj, TEXT("vues")))
			{
				const FJsonObject& Q = *E->AsObject();
				FVCVue& X = Vues.Add_GetRef(VueType);
				X.Nom = Texte(Q, TEXT("nom")); X.Action = Texte(Q, TEXT("action")); X.Cmd = Texte(Q, TEXT("cmd")); X.P = V3(Liste(Q, TEXT("p")));
				X.Cap = float(Nombre(Q, TEXT("cap"))); X.Tangage = float(Nombre(Q, TEXT("tangage"))); X.Heure = float(Nombre(Q, TEXT("heure"), X.Heure));
				X.Champ = float(Nombre(Q, TEXT("champ"), X.Champ)); X.Duree = float(Nombre(Q, TEXT("duree"), X.Duree)); X.Pluie = float(Nombre(Q, TEXT("pluie"), -1));
				X.Bateau = Nombre(Q, TEXT("bateau"), -1e9); X.Elan = float(Nombre(Q, TEXT("tram"), Nombre(Q, TEXT("elan")))); X.Cote = float(Nombre(Q, TEXT("cote"))); X.Avant = float(Nombre(Q, TEXT("avant"), -1)); X.Pas = float(Nombre(Q, TEXT("pas"), X.Pas)); X.Images = FMath::Max(1, int32(Nombre(Q, TEXT("images"), 1)));
			}
		if (FParse::Value(FCommandLine::Get(), *FString::Printf(TEXT("%sVues="), Option()), Seules, false))
		{
			TArray<FString> N; Seules.ParseIntoArray(N, TEXT(","));
			Vues.RemoveAll([&](const FVCVue& X) { return !N.ContainsByPredicate([&](const FString& Q) { return bVuesParDebut ? X.Nom.StartsWith(Q) : X.Nom == Q; }); });
		}
	}
	Fini();
	UE_LOG(LogVCQuartier, Display, TEXT("%s posé en %.2f s : %d copies en %d lots, %d lieux"), Cle(), FPlatformTime::Seconds() - Debut, NbCopies, NbLots, Lieux.Num());
}

/** Maillages, personnages et sons du quartier, chargés en tâche de fond avant la pose. */
void UVCQuartierSousSysteme::Precharger(const FJsonObject& O)
{
	TArray<FSoftObjectPath> L;
	auto Ajoute = [&L](const FString& Chemin) { if (!Chemin.IsEmpty()) L.AddUnique(FSoftObjectPath(Chemin)); };
	for (const auto& V : Liste(O, TEXT("poses")))
		if (const FString Ou = Texte(*V->AsObject(), TEXT("ou")); Ou.IsEmpty() || Ou == TEXT("monde")) Ajoute(Ressource(Texte(*V->AsObject(), TEXT("asset"))));
	const FJsonObject& Vie = Section(O, TEXT("vie"));
	for (const TCHAR* N : { TEXT("gens"), TEXT("marcheurs") })
		for (const auto& E : Liste(Vie, N)) if (const FString P = Texte(*E->AsObject(), TEXT("perso")); !P.IsEmpty()) Ajoute(CheminPersonne(P));
	for (const auto& E : Liste(Vie, TEXT("betes"))) if (const FString M = Texte(*E->AsObject(), TEXT("m")); !M.IsEmpty()) Ajoute(Ressource(M));
	for (const auto& E : Liste(O, TEXT("sons"))) Ajoute(CheminSon(Texte(*E->AsObject(), TEXT("nom"))));
	ACharger(O, Ajoute);
	Prepare = UAssetManager::GetStreamableManager().RequestAsyncLoad(MoveTemp(L));
}

void UVCQuartierSousSysteme::Lacher()
{
	if (UWorld* W = GetWorld()) if (UGameViewportClient* V = W->GetGameViewport(); V && Ecran.IsValid()) V->RemoveViewportWidgetContent(Ecran.ToSharedRef());
	Ecran.Reset();
	AFaire.Empty(); Rang = 0;
	if (Prepare.IsValid())
	{
		if (Prepare->IsLoadingInProgress()) Prepare->CancelHandle(); else Prepare->ReleaseHandle();
		Prepare.Reset();
	}
}

void UVCQuartierSousSysteme::Retirer()
{
	Lacher();
	Vide();
	if (Etalon) Etalon->Destroy();
	if (Porteur) ARetirer.Emplace(Porteur.Get());
	Porteur = nullptr; Etalon = nullptr;
	Lieux.Empty(); Passages.Empty(); Donnees.Reset();
	NuitEcrite = -1.f; Dedans = 0.f; InviteF.Reset();
	UE_LOG(LogVCQuartier, Display, TEXT("%s retiré (le joueur est loin)"), Cle());
}

void UVCQuartierSousSysteme::Deinitialize()
{
	Lacher();
	Super::Deinitialize();
}

bool UVCQuartierSousSysteme::Suivre(float Dt)
{
	UWorld* W = GetWorld();
	if (!W->HasBegunPlay()) return false;
	if (Zone.bMonde)          // posé à l'approche, retiré au loin, le tout sur plusieurs images
	{
		Vider(0.002);
		const APlayerController* Qui = W->GetFirstPlayerController();
		const APawn* Pion = Qui ? Qui->GetPawn() : nullptr;
		if (!Pion) return false;
		const FVector Ou = Pion->GetActorLocation();
		const double D = Zone.Distance(Ou);
		if (!Porteur && !bIllisible && D < Zone.Rayon) Poser();
		else if (Porteur && D > Zone.Rayon + 200.0 && !Force() && IVue < 0 && PeutSeRetirer(Ou)) Retirer();
		if (AFaire.Num()) { Avancer(D < 150.0 ? 0.03 : 0.004); return false; }
	}
	if (!Porteur) return false;
	Horloge += FMath::Min(Dt, 0.1f);
	PC = W->GetFirstPlayerController();
	Perso = PC.IsValid() ? Cast<ACharacter>(PC->GetPawn()) : nullptr;
	return PC.IsValid() && PC->PlayerCameraManager;
}

// ------------------------------------------------------------------ lieux
void UVCQuartierSousSysteme::TickLieux(float Dt)
{
	TTitre += Dt;
	if (IVue >= 0 || !Perso.IsValid() || (!bLieuxCoupent && TTitre < 6.5f) || Horloge < 3.f) return;
	const FVector2D J(Plan(Perso->GetActorLocation()));
	for (FVCLieu& L : Lieux)
		if (!L.bVu && FVector2D::Distance(J, L.P) < RayonLieux)
		{
			L.bVu = true; ++Trouves; Decouverts.Add(L.Nom);
			Annoncer(L.Nom, bCompteLieux ? FString::Printf(TEXT("%s   (%d / %d)"), *L.Texte, Trouves, Lieux.Num()) : L.Texte);
			break;
		}
}

// ------------------------------------------------------------------ essai automatique : -<Nom>Essai=dossier, vues de Data/<cle>/vues.json
FVector UVCQuartierSousSysteme::PositionEssai() const { return Perso->GetActorLocation(); }

void UVCQuartierSousSysteme::MontrerJoueur(bool b)
{
	Perso->SetActorHiddenInGame(!b);
	TArray<AActor*> Enfants; Perso->GetAttachedActors(Enfants, true, true);
	for (AActor* E : Enfants) E->SetActorHiddenInGame(!b);
	Perso->SetActorEnableCollision(b);
	if (b) Perso->GetCharacterMovement()->SetMovementMode(MOVE_Walking); else Perso->GetCharacterMovement()->DisableMovement();
}

/** Caméra libre ; le promeneur, caché, attend derrière pour que l'ombre et le chargement suivent. */
void UVCQuartierSousSysteme::VueLibre(const FVCVue& X)
{
	if (!Cam) Cam = GetWorld()->SpawnActor<ACameraActor>();
	Cam->DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
	Cam->GetCameraComponent()->SetFieldOfView(X.Champ); Cam->GetCameraComponent()->bConstrainAspectRatio = false;
	const FRotator R(X.Tangage, Zone.Lacet(-X.Cap), 0);
	Cam->SetActorLocationAndRotation(Monde(X.P.X, X.P.Y, X.P.Z), R);
	MontrerJoueur(false);
	Perso->SetActorLocation(Monde(X.P.X, X.P.Y, X.P.Z) - FRotator(0, R.Yaw, 0).Vector() * 300.0);
	PC->SetViewTarget(Cam);
}

void UVCQuartierSousSysteme::VueJoueur(const FVCVue& X)
{
	const float Lacet = Zone.Lacet(-X.Cap);
	MontrerJoueur(true);
	PC->SetViewTarget(Perso.Get());
	PC->SetControlRotation(FRotator(X.Tangage ? X.Tangage : -9.f, Lacet, 0));
	Perso->TeleportTo(Monde(X.P.X, X.P.Y, X.P.Z + 0.95), FRotator(0, Lacet, 0), false, true);
}

void UVCQuartierSousSysteme::ChangerVue(int32 k)
{
	IVue = k; TVue = TPose = SommeDt = SommeGpu = SommeJeu = SommeRendu = 0.f; NbDt = NbPris = 0; bPris = bSuite = false;
	const FVCVue& X = Vues[k];
	ReglerHeure(X.Heure);
	TArray<FString> Commandes; X.Cmd.ParseIntoArray(Commandes, TEXT(";"));          // essais de réglages (vues de mise au point)
	for (const FString& Q : Commandes) PC->ConsoleCommand(Q);
	// temps de la vue (indice dans Data/meteo.json), dégagé sinon : les captures ne dépendent pas du choix enregistré du joueur
	if (UVCMeteoSousSysteme* M = UVCMeteoSousSysteme::Obtenir(this)) M->Choisir(X.Pluie >= 0.f ? int32(X.Pluie) : 0, true, false);
	if (PoserVue(X)) return;
	if (X.Action == TEXT("marche")) VueJoueur(X); else VueLibre(X);
}

void UVCQuartierSousSysteme::TickEssai(float Dt)
{
	if (!EnEssai() || Horloge < AttenteEssai || !Vues.Num() || !Perso.IsValid()) return;
#if WITH_EDITOR
	// en « -game » sur le contenu non cuit : pas de capture tant que des matières ou des maillages se préparent (10 minutes au plus)
	if (IVue < 0 && Horloge < 600.f && FAssetCompilingManager::Get().GetNumRemainingAssets() > 0) return;
#endif
	TVue += Dt;
	TPose += Dt;
	if (IVue < 0) { PC->ConsoleCommand(TEXT("DisableAllScreenMessages")); TTitre = 100.f; ChangerVue(0); return; }
	const FVCVue& X = Vues[IVue];
	SuivreVue(X, Dt);
	if (X.Action == TEXT("marche"))
	{
		Perso->AddMovementInput(FRotator(0, Zone.Lacet(-X.Cap), 0).Vector(), 1.f);
		if (int32(TPose) != int32(TPose - Dt))
		{
			const FVector P = Plan(Perso->GetActorLocation());
			UE_LOG(LogVCQuartier, Display, TEXT("%s : essai %s %.0f s : joueur %.2f %.2f %.2f"), Cle(), *X.Nom, TPose, P.X, P.Y, P.Z);
		}
	}
	if (TVue > X.Duree * 0.5f && !bPris)
	{
		SommeDt += FApp::GetDeltaTime(); SommeGpu += FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles());
		SommeJeu += FPlatformTime::ToMilliseconds(GGameThreadTime); SommeRendu += FPlatformTime::ToMilliseconds(GRenderThreadTime); ++NbDt;
	}
	if (TVue > X.Duree && !bPris)
	{
		bPris = true;
		FScreenshotRequest::RequestScreenshot(Dossier / (X.Nom + (X.Images > 1 ? FString::Printf(TEXT("_%02d"), NbPris) : FString()) + TEXT(".png")), true, false);
		const FVector P = Plan(PositionEssai());
		const float N = float(FMath::Max(1, NbDt));
		Mesures += FString::Printf(TEXT("%s\t%.1f ms\tGPU %.1f ms\tjoueur %.2f %.2f %.2f\tjeu %.1f ms\trendu %.1f ms%s\n"), *X.Nom, 1000.f * SommeDt / N, SommeGpu / N, P.X, P.Y, P.Z, SommeJeu / N, SommeRendu / N, *Notes());
		FFileHelper::SaveStringToFile(Mesures, *(Dossier / TEXT("mesures.txt")), FFileHelper::EEncodingOptions::ForceUTF8);
		if (++NbPris < X.Images) { bPris = false; TVue = X.Duree - X.Pas + 1e-3f; }
		return;
	}
	if (bPris && !bSuite && X.Action == TEXT("bouge") && TVue > X.Duree + 0.12f)          // une deuxième image juste après, pour voir ce qui remue
	{
		bSuite = true;
		FScreenshotRequest::RequestScreenshot(Dossier / (X.Nom + TEXT("_b.png")), true, false);
		return;
	}
	if (bPris && TVue > X.Duree + 1.f)
	{
		if (IVue + 1 < Vues.Num()) { ChangerVue(IVue + 1); return; }
		UE_LOG(LogVCQuartier, Display, TEXT("%s : essai fini"), Cle());
		FPlatformMisc::RequestExit(false, TEXT("VCQuartier"));
	}
}
