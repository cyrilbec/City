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
#include "Dom/JsonObject.h"
#include "Engine/DirectionalLight.h"
#include "Engine/Engine.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/GameViewportClient.h"
#include "Engine/PostProcessVolume.h"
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
#include "RenderTimer.h"
#include "DynamicRHI.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "UnrealClient.h"
#include "VCHabillage.h"
#include "VCInteractionSousSysteme.h"
#include "VCMeteo.h"
#include "Widgets/SLeafWidget.h"

IMPLEMENT_MODULE(FDefaultModuleImpl, VCBayou)
DEFINE_LOG_CATEGORY_STATIC(LogVCBayou, Log, All);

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
	const TCHAR* SM = TEXT("/Game/Bayou/Maillages/SM_");
	float Lisse(float A, float B, float X) { return FMath::SmoothStep(A, B, X); }
	float Tire(uint32 G) { G = (G ^ 61u) ^ (G >> 16); G *= 9u; G ^= G >> 4; G *= 0x27d4eb2du; G ^= G >> 15; return float(G & 0xffffffu) / 16777216.f; }
	/** Courbe sur 24 h : couples (heure, valeur), en boucle. */
	float Courbe(std::initializer_list<FVector2f> K, float H)
	{
		const FVector2f* A = K.end() - 1; float HA = A->X - 24.f;
		for (const FVector2f& B : K)
		{
			if (H <= B.X) return FMath::Lerp(A->Y, B.Y, Lisse(0.f, 1.f, (H - HA) / FMath::Max(0.01f, B.X - HA)));
			A = &B; HA = B.X;
		}
		return FMath::Lerp(A->Y, K.begin()->Y, Lisse(0.f, 1.f, (H - HA) / FMath::Max(0.01f, K.begin()->X + 24.f - HA)));
	}
	TSharedPtr<FJsonObject> Json(const FString& F)
	{
		FString S; TSharedPtr<FJsonObject> O;
		if (FFileHelper::LoadFileToString(S, *F)) FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(S), O);
		return O;
	}
	FVector V3(const TArray<TSharedPtr<FJsonValue>>& A) { return FVector(A[0]->AsNumber(), A[1]->AsNumber(), A.Num() > 2 ? A[2]->AsNumber() : 0.0); }

	class SVCBayouEcran : public SLeafWidget
	{
	public:
		SLATE_BEGIN_ARGS(SVCBayouEcran) {}
		SLATE_END_ARGS()
		void Construct(const FArguments&, UVCBayouSousSysteme* S) { Moi = S; SetVisibility(EVisibility::HitTestInvisible); FVCHabillage::Obtenir().Charger(); }
		virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(1920, 1080); }
		virtual bool ComputeVolatility() const override { return true; }
		virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&, FSlateWindowElementList& L, int32 C, const FWidgetStyle&, bool) const override
		{
			const UVCBayouSousSysteme* S = Moi.Get();
			if (!S) return C;
			// cinématique ou dialogue (la vue n'est plus celle du personnage) : ni titre de lieu ni aide de la barque
			if (!S->VueDuJoueur()) return C;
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
				T.Texte(I, T.Largeur() * 0.5f + 1.5f, 1029.5f, 25, FLinearColor(0, 0, 0, 0.85f), 0.5f); T.Suivante();
				T.Texte(I, T.Largeur() * 0.5f, 1028, 25, VCCouleur::Creme, 0.5f);   // sous les sous-titres
			}
			return C + 4;
		}
		TWeakObjectPtr<UVCBayouSousSysteme> Moi;
	};
}

AVCBayouPorteur::AVCBayouPorteur()
{
	PrimaryActorTick.bCanEverTick = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Racine"));
	RootComponent->SetMobility(EComponentMobility::Movable);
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

UStaticMeshComponent* UVCBayouSousSysteme::Piece(const TCHAR* Nom, USceneComponent* Parent)
{
	UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("%s%s.SM_%s"), SM, Nom, Nom), nullptr, LOAD_NoWarn);
	if (!M) { UE_LOG(LogVCBayou, Warning, TEXT("maillage absent : %s"), Nom); return nullptr; }
	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(Parent->GetOwner(), NAME_None, RF_Transient);
	C->SetMobility(EComponentMobility::Movable);
	C->SetStaticMesh(M);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetupAttachment(Parent);
	C->RegisterComponent();
	return C;
}

UInstancedStaticMeshComponent* UVCBayouSousSysteme::Copies(const FString& Nom, float Loin, bool bOmbre, bool bRayons)
{
	if (TObjectPtr<UInstancedStaticMeshComponent>* D = Ism.Find(Nom)) return D->Get();
	UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("%s%s.SM_%s"), SM, *Nom, *Nom), nullptr, LOAD_NoWarn);
	if (!M) { UE_LOG(LogVCBayou, Warning, TEXT("maillage absent : %s"), *Nom); Ism.Add(Nom, nullptr); return nullptr; }
	UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(Porteur, NAME_None, RF_Transient);
	C->SetMobility(EComponentMobility::Movable);
	C->SetStaticMesh(M);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetGenerateOverlapEvents(false);
	C->SetCanEverAffectNavigation(false);
	C->bCastDynamicShadow = C->CastShadow = bOmbre;
	C->bVisibleInRayTracing = bRayons;
	C->bAffectDistanceFieldLighting = bRayons;
	C->WorldPositionOffsetDisableDistance = Nom.StartsWith(TEXT("cypres7")) || Nom.StartsWith(TEXT("cypres8")) ? 1 : Nom.StartsWith(TEXT("c")) ? 9000 : 4500;          // dortoir : branches fixes sous les oiseaux
	C->ShadowCacheInvalidationBehavior = EShadowCacheInvalidationBehavior::Static;
	if (Loin > 0.f) C->SetCullDistances(int32(Loin * 80.f), int32(Loin * 100.f));
	C->SetupAttachment(Porteur->GetRootComponent());
	C->RegisterComponent();
	Ism.Add(Nom, C);
	return C;
}

// ce qui arrête le corps : troncs (rayon à hauteur d'homme mesuré sur chaque modèle, mêmes valeurs que tools/bayou_degage.py)
// et arbres à terre, en quelques disques le long du bois
void UVCBayouSousSysteme::PoserPieds(const FString& Nom, float X, float Y, float Cap, float Echelle)
{
	struct FTronc { const TCHAR* Debut; float Rayon, Ecart; };          // Ecart : disques à -Ecart, 0, +Ecart le long de l'axe du modèle
	static const FTronc T[] = { { TEXT("cypres1"), 0.68f, 0 }, { TEXT("cypres2"), 0.55f, 0 }, { TEXT("cypres3"), 0.82f, 0 }, { TEXT("cypres4"), 0.45f, 0 }, { TEXT("cypres5"), 0.74f, 0 },
		{ TEXT("cypres"), 0.6f, 0 }, { TEXT("chene5"), 0.7f, 0 }, { TEXT("chene6"), 0.65f, 0 }, { TEXT("chene9"), 1.1f, 0 }, { TEXT("fe1"), 0.12f, 0 }, { TEXT("tree_"), 0.6f, 0 },
		{ TEXT("dead_tree_trunk_02"), 0.45f, 1.4f }, { TEXT("root_"), 0.85f, 0.9f } };
	const FTronc* R = Algo::FindByPredicate(T, [&](const FTronc& Q) { return Nom.StartsWith(Q.Debut); });
	if (!R) return;
	for (int32 k = (R->Ecart > 0 ? -1 : 0); k <= (R->Ecart > 0 ? 1 : 0); ++k)
	{
		const float U = X + k * R->Ecart * Echelle * FMath::Cos(Cap), V = Y + k * R->Ecart * Echelle * FMath::Sin(Cap);
		Pieds.Add(int32(V / 10.f) * 1000 + int32(U / 10.f), { FVector2f(U, V), R->Rayon * Echelle });
	}
}

void UVCBayouSousSysteme::Semer()
{
	struct FReg { const TCHAR* Debut; float Loin; bool bOmbre, bRayons; };
	const FReg REGLES[] = { { TEXT("cypres"), 0, true, true }, { TEXT("chene"), 0, true, true }, { TEXT("fe1"), 260, true, true }, { TEXT("genou"), 130, true, false }, { TEXT("palmetto"), 210, true, false },
		{ TEXT("fougere"), 110, true, false }, { TEXT("nenuphar"), 200, false, false }, { TEXT("jacinthes"), 220, true, false }, { TEXT("iris"), 140, true, false }, { TEXT("roseaux"), 260, true, false },
		{ TEXT("dead_"), 260, true, true }, { TEXT("tree_"), 160, true, true }, { TEXT("dry_"), 90, true, false }, { TEXT("root_"), 160, true, true } };
	TArray<FString> F;
	const FString D = FPaths::ProjectDir() / TEXT("Data/bayou/semis");
	IFileManager::Get().FindFiles(F, *(D / TEXT("*.bin")), true, false);
	F.Sort();
	// branches basses des chênes : disques de tools/bayou_branches.py (x, y, rayon, bas, haut dans le repère du modèle), gardés entre les genoux et le front
	const TSharedPtr<FJsonObject> Branches = Json(FPaths::ProjectDir() / TEXT("Data/bayou/branches.json"));
	const auto BranchesBasses = [&](const FString& Modele, float X, float Y, float Z, float Cap, float E)
	{
		const TArray<TSharedPtr<FJsonValue>>* Disques = nullptr;
		if (!Modele.StartsWith(TEXT("chene")) || !Branches.IsValid() || !Branches->TryGetArrayField(Modele, Disques)) return;
		for (const TSharedPtr<FJsonValue>& V : *Disques)
		{
			const TArray<TSharedPtr<FJsonValue>>& D = V->AsArray();
			if (D.Num() < 5) continue;
			const float Co = FMath::Cos(Cap) * E, Si = FMath::Sin(Cap) * E, Mx = D[0]->AsNumber(), My = D[1]->AsNumber();
			const float U = X + Mx * Co - My * Si, Vv = Y + Mx * Si + My * Co, S = Sol(U, Vv);
			if (S < -0.3f || Z + D[4]->AsNumber() * E - S < 0.35f || Z + D[3]->AsNumber() * E - S > 1.75f) continue;
			Pieds.Add(int32(Vv / 10.f) * 1000 + int32(U / 10.f), { FVector2f(U, Vv), float(D[2]->AsNumber()) * E });
		}
	};
	int32 N = 0;
	for (const FString& Fichier : F)
	{
		const FString Nom = FPaths::GetBaseFilename(Fichier);
		const FReg* R = Algo::FindByPredicate(REGLES, [&](const FReg& Q) { return Nom.StartsWith(Q.Debut); });
		TArray<uint8> B;
		if (!R || !FFileHelper::LoadFileToArray(B, *(D / Fichier))) continue;
		const int32 K = B.Num() / 28;
		const float* L = reinterpret_cast<const float*>(B.GetData());
		UInstancedStaticMeshComponent* C = Copies(Nom, R->Loin, R->bOmbre, R->bRayons);
		if (!C) continue;
		TArray<FTransform> Ts; Ts.Reserve(K);
		const bool bTouffe = Nom.StartsWith(TEXT("roseaux")) || Nom.StartsWith(TEXT("fougere")) || Nom.StartsWith(TEXT("palmetto")) || Nom.StartsWith(TEXT("fe1")) || Nom.StartsWith(TEXT("iris"));
		const FBoxSphereBounds Bo = C->GetStaticMesh()->GetBounds();
		const float HautM = float(Bo.Origin.Z + Bo.BoxExtent.Z) / 100.f, RayM = float(FMath::Min(Bo.BoxExtent.X, Bo.BoxExtent.Y)) / 100.f;
		for (int32 i = 0; i < K; ++i, L += 7)
		{
			// grande carte : les arbres « lointains » des semis (hors de l'emprise) doublent ceux de la carte, et son terrain les enfouit
			if (VCBayouRepere::Zone.bMonde && !VCBayouRepere::Zone.Emprise.IsInsideOrOn(FVector2D(L[0], L[1]))) continue;
			// tangage et roulis du plan : symétrie en y, comme les positions
			const FQuat Q = FQuat(FVector::UpVector, -L[3]) * FQuat(FVector::RightVector, L[6]) * FQuat(FVector::ForwardVector, -L[5]);
			Ts.Emplace(Q, Ue(FVector(L[0], L[1], L[2])), FVector(L[4]));
			if (bTouffe && HautM * L[4] > 0.75f) Touffes.FindOrAdd(int32(L[1] * 0.5f) * 1000 + int32(L[0] * 0.5f)).Add({ FVector2f(L[0], L[1]), FMath::Min(RayM * L[4] * 0.8f, 1.6f) });
			if (Nom.StartsWith(TEXT("chene"))) Cimes.Add(FVector3f(L[0], L[1], RayM * L[4] * 0.85f));
			else if (Nom.StartsWith(TEXT("fe1"))) Cimes.Add(FVector3f(L[0], L[1], RayM * L[4]));
			if (Nom.StartsWith(TEXT("cypres7")) || Nom.StartsWith(TEXT("cypres8")))          // arbres du dortoir, absents de la grille : la barque les contourne
				for (int32 a = -2; a <= 2; ++a) for (int32 b = -2; b <= 2; ++b)
					if (const int64 Ob = int64(FMath::RoundToInt(L[1] / Pas) + a) * NX + FMath::RoundToInt(L[0] / Pas) + b; a * a + b * b < 6 && Obst.IsValidIndex(Ob)) Obst[Ob] = 1;
			PoserPieds(Nom, L[0], L[1], L[3], L[4]);
			BranchesBasses(Nom, L[0], L[1], L[2], L[3], L[4]);
		}
		C->AddInstances(Ts, false, true);
		N += Ts.Num();
	}
	// racines au pied des arbres à terre, champignons près des troncs et du bois mort
	TArray<FTransform> Rac[3], Cha[2];
	for (const FString& Fichier : F)
	{
		const bool bChene = Fichier.StartsWith(TEXT("chene")), bCypres = Fichier.StartsWith(TEXT("cypres")), bMort = Fichier.StartsWith(TEXT("dead_")) || Fichier.StartsWith(TEXT("tree_"));
		TArray<uint8> B;
		if (!(bChene || bCypres || bMort) || !FFileHelper::LoadFileToArray(B, *(D / Fichier))) continue;
		const float* L = reinterpret_cast<const float*>(B.GetData());
		for (int32 i = 0; i < B.Num() / 28; ++i, L += 7)
		{
			const uint32 G = uint32(L[0] * 977.f) ^ uint32(L[1] * 613.f);
			const float S = Sol(L[0], L[1]);
			if (S < 0.06f || UVCRituelSousSysteme::SansHerbe(L[0], L[1])) continue;
			if (VCBayouRepere::Zone.bMonde && !VCBayouRepere::Zone.Emprise.IsInsideOrOn(FVector2D(L[0], L[1]))) continue;
			if (bChene || (bCypres && Tire(G) < 0.6f)) Rac[G % 3].Add(FTransform(FRotator(0, Tire(G + 1) * 360.f, 0), Ue(FVector(L[0], L[1], S - 0.03)), FVector((bChene ? 1.25f : 0.9f) * L[4])));
			if (Tire(G + 2) < (bMort ? 0.9f : 0.3f))
			{
				const float A = Tire(G + 3) * TWO_PI, R = bChene ? 1.1f * L[4] : 0.6f * L[4], X = L[0] + R * FMath::Cos(A), Y = L[1] + R * FMath::Sin(A), Z = Sol(X, Y);
				if (Z > 0.04f) Cha[G % 2].Add(FTransform(FRotator(0, Tire(G + 4) * 360.f, 0), Ue(FVector(X, Y, Z)), FVector(0.8f + 0.9f * Tire(G + 5))));
			}
		}
	}
	for (int32 k = 0; k < 3; ++k) if (UInstancedStaticMeshComponent* C = Copies(FString::Printf(TEXT("racine%d"), k), 120.f, true, false)) C->AddInstances(Rac[k], false, true);
	for (int32 k = 0; k < 2; ++k) if (UInstancedStaticMeshComponent* C = Copies(FString::Printf(TEXT("champi%d"), k), 35.f, false, false)) C->AddInstances(Cha[k], false, true);
	UE_LOG(LogVCBayou, Display, TEXT("%d copies de %d modèles, %d troncs"), N, Ism.Num(), Pieds.Num());
}

bool UVCBayouSousSysteme::LirePlan()
{
	const FString D = FPaths::ProjectDir() / TEXT("Data/bayou");
	TSharedPtr<FJsonObject> P = Json(D / TEXT("plan.json")), A = Json(D / TEXT("ajouts.json"));
	if (!P.IsValid() || !A.IsValid()) return false;
	for (const auto& V : P->GetArrayField(TEXT("lieux")))
	{
		const auto O = V->AsObject();
		Lieux.Add({ O->GetStringField(TEXT("nom")), O->GetStringField(TEXT("texte")), FVector2D(O->GetNumberField(TEXT("x")), O->GetNumberField(TEXT("y"))), float(O->GetNumberField(TEXT("cap"))) });
	}
	for (const auto& V : P->GetArrayField(TEXT("betes")))
	{
		const auto O = V->AsObject();
		FVCBete B;
		B.Esp = Especes.AddUnique(O->GetStringField(TEXT("e")));
		B.Conduite = CONDUITES.FindRef(O->GetStringField(TEXT("c")));
		B.P0 = B.P = V3(O->GetArrayField(TEXT("p")));
		B.Cap0 = B.Cap = O->GetNumberField(TEXT("a"));
		B.Taille = O->GetNumberField(TEXT("t"));
		B.Groupe = int32(O->GetNumberField(TEXT("g")));
		B.Phase = Tire(Betes.Num() * 7919 + 3) * 100.f;
		Betes.Add(B);
	}
	for (FVCBete& B : Betes)
	{
		UInstancedStaticMeshComponent* C = Copies(Especes[B.Esp], B.Conduite == Plane ? 0.f : 340.f, true, false);
		if (!C) { B.Ind = -1; continue; }
		C->WorldPositionOffsetDisableDistance = 0;
		C->ShadowCacheInvalidationBehavior = EShadowCacheInvalidationBehavior::Auto;
		B.Ind = C->AddInstance(FTransform(FQuat(FVector::UpVector, -B.Cap), Ue(B.P), FVector(B.Taille)), true);
		if (B.Conduite == Vol || B.Conduite == Plane) C->SetHasPerInstancePrevTransforms(true);          // elles volent : vecteurs de vitesse justes
	}
	for (const auto& K : A->GetObjectField(TEXT("copies"))->Values)
	{
		UInstancedStaticMeshComponent* C = Copies(FString(K.Key), 220.f, true, false);
		if (!C) continue;
		for (const auto& V : K.Value->AsArray())
		{
			const auto& L = V->AsArray();
			C->AddInstance(FTransform(FQuat(FVector::UpVector, -L[3]->AsNumber()), Ue(V3(L)), FVector(L[4]->AsNumber())), true);
			const FString Ajout(K.Key);
			if (!Ajout.StartsWith(TEXT("fe1"))) { PoserPieds(Ajout, L[0]->AsNumber(), L[1]->AsNumber(), L[3]->AsNumber(), L[4]->AsNumber()); }          // les arbres ajoutés sont solides eux aussi
		}
	}
	const TArray<TSharedPtr<FJsonValue>>* Fum = nullptr;
	if (A->TryGetArrayField(TEXT("fumees"), Fum))
		for (const auto& V : *Fum) Cheminees.Add(V3(V->AsArray()));
	const TArray<TSharedPtr<FJsonValue>>* Piv = nullptr;
	if (A->TryGetArrayField(TEXT("cloche"), Piv))
		if (UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Bayou/Maillages/SM_cloche.SM_cloche"), nullptr, LOAD_NoWarn))
		{
			PivotCloche = V3(*Piv);
			Cloche = NewObject<UStaticMeshComponent>(Porteur, NAME_None, RF_Transient);
			Cloche->SetMobility(EComponentMobility::Movable);
			Cloche->SetStaticMesh(M);
			Cloche->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Cloche->SetupAttachment(Porteur->GetRootComponent());
			Cloche->SetRelativeLocation(Ue(PivotCloche));
			Cloche->RegisterComponent();
		}
	UStaticMesh* Boule = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	UMaterialInterface* MF = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Bayou/Materiaux/M_BFumee.M_BFumee"), nullptr, LOAD_NoWarn);
	if (Boule && MF && Cheminees.Num())
	{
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
	for (const auto& V : A->GetArrayField(TEXT("lampes")))
	{
		const auto O = V->AsObject();
		UPointLightComponent* C = NewObject<UPointLightComponent>(Porteur, NAME_None, RF_Transient);
		C->SetMobility(EComponentMobility::Movable);
		C->SetupAttachment(Porteur->GetRootComponent());
		C->SetRelativeLocation(Ue(V3(O->GetArrayField(TEXT("p")))));
		C->IntensityUnits = ELightUnits::Candelas;
		C->Intensity = 0.f;
		C->bUseTemperature = true; C->Temperature = 2150.f;
		C->SourceRadius = 3.f;
		C->AttenuationRadius = 1400.f;
		C->MaxDrawDistance = 14000.f; C->MaxDistanceFadeRange = 3000.f;
		C->VolumetricScatteringIntensity = 1.6f;
		C->bAllowMegaLights = true;
		C->RegisterComponent();
		Lampes.Add(C); LampesW.Add(O->GetNumberField(TEXT("w")));
	}
	// nappes de brume (volumes de brouillard locaux) couchées sur les chenaux
	int32 K = 0;
	for (const auto& V : P->GetArrayField(TEXT("chenaux")))
	{
		const TArray<TSharedPtr<FJsonValue>>& L = V->AsObject()->GetArrayField(TEXT("p"));
		for (int32 i = 4; i < L.Num(); i += 11, ++K)
		{
			ULocalFogVolumeComponent* C = NewObject<ULocalFogVolumeComponent>(Porteur, NAME_None, RF_Transient);
			C->SetMobility(EComponentMobility::Movable);
			C->SetupAttachment(Porteur->GetRootComponent());
			const FVector Q = V3(L[i]->AsArray());
			C->SetRelativeLocation(Ue(Q + FVector(Tire(K * 13) * 8 - 4, Tire(K * 17) * 8 - 4, 0.2)));
			C->SetRelativeScale3D(FVector(3.2 + 2.0 * Tire(K * 19), 3.2 + 2.0 * Tire(K * 23), 0.45 + 0.35 * Tire(K * 29)));
			C->RadialFogExtinction = 0.f; C->HeightFogExtinction = 0.f; C->HeightFogFalloff = 900.f; C->HeightFogOffset = -0.35f; C->FogPhaseG = 0.45f;
			C->FogAlbedo = FLinearColor(0.93f, 0.95f, 1.f);
			C->RegisterComponent();
			Nappes.Add(C);
		}
	}
	UE_LOG(LogVCBayou, Display, TEXT("%d bêtes, %d lampes, %d nappes, %d lieux"), Betes.Num(), Lampes.Num(), Nappes.Num(), Lieux.Num());
	return true;
}

void UVCBayouSousSysteme::OnWorldBeginPlay(UWorld& W)
{
	Super::OnWorldBeginPlay(W);
	if (VCBayouRepere::Proche(&W)) Installer(W);          // ailleurs : au Tick
}

void UVCBayouSousSysteme::Installer(UWorld& W)
{
	bInstalle = true;
	const double D0 = FPlatformTime::Seconds();
	FActorSpawnParameters SP; SP.ObjectFlags |= RF_Transient;
	Porteur = W.SpawnActor<AVCBayouPorteur>(SP);
	if (!LireGrille()) { UE_LOG(LogVCBayou, Error, TEXT("Data/bayou/grille.bin illisible")); return; }
	Semer();
	LirePlan();
	MpcBayou = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Bayou/Materiaux/MPC_Bayou.MPC_Bayou"));
	MpcVille = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Ville/Materiaux/MPC_Ville.MPC_Ville"));
	if (!VCBayouRepere::Zone.bMonde)          // ailleurs qu'ici, le ciel est celui de la grande carte : on n'y touche pas
	{
		for (TActorIterator<ADirectionalLight> It(&W); It; ++It) Soleil = Cast<UDirectionalLightComponent>(It->GetLightComponent());
		for (TActorIterator<ASkyLight> It(&W); It; ++It) Ciel = It->GetLightComponent();
		for (TActorIterator<ASkyAtmosphere> It(&W); It; ++It) Voute = It->GetComponent();
		for (TActorIterator<AExponentialHeightFog> It(&W); It; ++It) Brume = It->GetComponent();
		for (TActorIterator<AStaticMeshActor> It(&W); It; ++It) if (const UMaterialInterface* M = It->GetStaticMeshComponent()->GetMaterial(0); M && M->GetName().Contains(TEXT("CielEtoile"))) Etoiles = It->GetStaticMeshComponent();
	}
	Etalon = W.SpawnActor<APostProcessVolume>(SP);
	Etalon->bUnbound = true;
	W.RemovePostProcessVolume(Etalon); Etalon->Priority = 0.7f; W.InsertPostProcessVolume(Etalon);          // sous l'étalonnage de la météo (0,8)
	if (VCBayouRepere::Zone.bMonde) Etalon->BlendWeight = 0.f;
	// l'eau lit sa carte des fonds dans le repère du bayou
	if (MpcBayou) if (UMaterialParameterCollectionInstance* I = W.GetParameterCollectionInstance(MpcBayou)) I->SetVectorParameterValue(TEXT("Origine"), FLinearColor(VCBayouRepere::O().X, VCBayouRepere::O().Y, 0, 0));

	// la barque : au plus près du ponton du village où l'eau est assez profonde
	FVector2D C0(456, 150); double Mieux = 1e9;
	for (double X = 430; X < 480; X += 0.5) for (double Y = 146; Y < 166; Y += 0.5)
	{
		const double Q = FVector2D::Distance(FVector2D(X, Y), C0);
		if (Q < Mieux && Libre(X, Y, 0.f)) { Mieux = Q; BP = FVector2D(X, Y); }
	}
	Barque = W.SpawnActor<AVCBayouPorteur>(SP);
	Piece(TEXT("barque"), Barque->GetRootComponent());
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
	// insectes et chauves-souris autour de la caméra : (modèle, nombre, genre) ; genre 0 jour sur l'eau, 1 jour sur terre, 2 luciole, 3 crépuscule
	struct { const TCHAR* M; int32 N, G; } INS[] = { { TEXT("libellule"), 16, 0 }, { TEXT("demoiselle"), 8, 0 }, { TEXT("monarque"), 7, 1 }, { TEXT("papillon_tigre"), 6, 1 }, { TEXT("luciole"), 520, 2 }, { TEXT("chauve_souris"), 9, 3 }, { TEXT("hirondelle"), 8, 4 }, { TEXT("lune"), 3, 2 } };
	for (int32 k = 0; k < UE_ARRAY_COUNT(INS); ++k)
	{
		UInstancedStaticMeshComponent* C = Copies(INS[k].M, 0.f, INS[k].G != 2, false);
		if (!C) continue;
		C->WorldPositionOffsetDisableDistance = 0;
		for (int32 i = 0; i < INS[k].N; ++i)
		{
			FInsecte& I = Insectes.AddDefaulted_GetRef();
			I.Genre = k * 10 + INS[k].G; I.Phase = Tire(k * 1000 + i) * 60.f; I.T = 0.f; I.P = I.Cible = FVector(0, 0, -80); I.V = FVector::ZeroVector;
			I.Ind = C->AddInstance(FTransform(FQuat::Identity, FVector(0, 0, -8000), FVector(0.001)), true);
		}
	}
	for (int32 k = 0; k < 3; ++k) Copies(FString::Printf(TEXT("gazon%d"), k), 38.f, false, false);
	for (int32 k = 0; k < 3; ++k) Copies(FString::Printf(TEXT("litiere%d"), k), 30.f, false, false);
	for (const TCHAR* S : { TEXT("bayou_insectes_jour_0"), TEXT("bayou_insectes_nuit_0"), TEXT("bayou_feuillage_0"), TEXT("bayou_grenouilles_0"), TEXT("bayou_moteur_0"), TEXT("bayou_clapotis_0"), TEXT("bayou_aube_0"), TEXT("bayou_eau_0") })
	{
		USoundBase* B = LoadObject<USoundBase>(nullptr, *FString::Printf(TEXT("/Game/Sons/%s.%s"), S, S), nullptr, LOAD_NoWarn);
		if (!B) { UE_LOG(LogVCBayou, Warning, TEXT("son absent : %s"), S); continue; }
		UAudioComponent* C = NewObject<UAudioComponent>(Porteur, NAME_None, RF_Transient);
		C->SetSound(B); C->bAutoActivate = false; C->bAllowSpatialization = false; C->bIsUISound = false; C->SetVolumeMultiplier(0.001f);
		C->RegisterComponent();
		Boucles.Add(S, C);
	}
	if (UGameViewportClient* V = W.GetGameViewport())
	{
		SAssignNew(Ecran, SVCBayouEcran, this);
		V->AddViewportWidgetContent(Ecran.ToSharedRef(), 25);
	}
	if (FParse::Value(FCommandLine::Get(), TEXT("VCBayouEssai="), Dossier))
	{
		// -VCBayouFichier=<nom> : une autre liste de vues de Data/bayou (vues_assise.json : Camille assise, de près)
		FString Fichier = TEXT("vues.json");
		FParse::Value(FCommandLine::Get(), TEXT("VCBayouFichier="), Fichier);
		if (TSharedPtr<FJsonObject> O = Json(FPaths::ProjectDir() / TEXT("Data/bayou") / Fichier); O.IsValid())
			for (const auto& V : O->GetArrayField(TEXT("vues")))
			{
				const auto Q = V->AsObject();
				FVue& X = Vues.AddDefaulted_GetRef();
				X.Nom = Q->GetStringField(TEXT("nom")); X.P = V3(Q->GetArrayField(TEXT("p")));
				Q->TryGetStringField(TEXT("action"), X.Action);
				Q->TryGetStringField(TEXT("console"), X.Console);          // commandes (séparées par « ; ») passées en arrivant sur la vue
				double D;
				if (Q->TryGetNumberField(TEXT("cap"), D)) X.Cap = D;
				if (Q->TryGetNumberField(TEXT("tangage"), D)) X.Tangage = D;
				if (Q->TryGetNumberField(TEXT("heure"), D)) X.Heure = D;
				if (Q->TryGetNumberField(TEXT("champ"), D)) X.Champ = D;
				if (Q->TryGetNumberField(TEXT("duree"), D)) X.Duree = D;
				if (Q->TryGetNumberField(TEXT("cote"), D)) X.Cote = D;
				if (Q->TryGetNumberField(TEXT("avant"), D)) X.Avant = D;       // mètres devant le personnage (avec « cote »)
				if (Q->TryGetNumberField(TEXT("elan"), D)) X.Elan = D;
				if (Q->TryGetNumberField(TEXT("pas"), D)) X.Pas = D;
				if (Q->TryGetNumberField(TEXT("images"), D)) X.Images = FMath::Max(1, int32(D));
			}
		FString Seules;
		if (FParse::Value(FCommandLine::Get(), TEXT("VCBayouVues="), Seules, false))
		{
			TArray<FString> N; Seules.ParseIntoArray(N, TEXT(","));
			Vues.RemoveAll([&](const FVue& X) { return !N.Contains(X.Nom); });
		}
		CVarVitesse->Set(0.f);
	}
	UE_LOG(LogVCBayou, Display, TEXT("bayou posé en %.2f s ; barque en %.1f, %.1f"), FPlatformTime::Seconds() - D0, BP.X, BP.Y);
}

void UVCBayouSousSysteme::Deinitialize()
{
	if (UWorld* W = GetWorld()) if (UGameViewportClient* V = W->GetGameViewport(); V && Ecran.IsValid()) V->RemoveViewportWidgetContent(Ecran.ToSharedRef());
	Ecran.Reset();
	Super::Deinitialize();
}

// ------------------------------------------------------------------ boucle
void UVCBayouSousSysteme::Tick(float Dt)
{
	Super::Tick(Dt);
	UWorld* W = GetWorld();
	if (!bInstalle) { if (W->HasBegunPlay() && VCBayouRepere::Proche(W)) Installer(*W); return; }
	if (!Porteur || !NX || !W->HasBegunPlay()) return;
	if (!VCBayouRepere::Proche(W, 200.0))          // grande carte, loin : rien ne tourne, les fonds sonores se taisent
	{
		for (const auto& P : Boucles) if (P.Value && P.Value->IsPlaying()) P.Value->Stop();
		return;
	}
	Dt = FMath::Min(Dt, 0.1f);
	Horloge += Dt;
	PC = W->GetFirstPlayerController();
	Perso = PC.IsValid() ? Cast<ACharacter>(PC->GetPawn()) : nullptr;
	if (!PC.IsValid() || !PC->PlayerCameraManager) return;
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
	SommeMs += FVector(T1 - T0, T2 - T1, T3 - T2) * 1000.0;          // coût du bayou, écrit par l'essai
}

bool UVCBayouSousSysteme::SurPlace() const
{
	return !VCBayouRepere::Zone.bMonde || (PC.IsValid() && PC->PlayerCameraManager && VCBayouRepere::Zone.Distance(PC->PlayerCameraManager->GetCameraLocation()) <= 0.0);
}

// ------------------------------------------------------------------ heure du jour
void UVCBayouSousSysteme::TickHeure(float Dt)
{
	UWorld* W = GetWorld();
	const float V = CVarVitesse.GetValueOnGameThread();
	if (V > 1.f) HeureVisee = Heure = FMath::Fmod(Heure + Dt / V, 24.f);
	UMaterialParameterCollectionInstance* IV = MpcVille ? W->GetParameterCollectionInstance(MpcVille) : nullptr;
	// la touche N et l'entrée « Moment » du menu changent le paramètre Nuit : on les suit en changeant d'heure
	float Lue = 0.f;
	if (IV) IV->GetScalarParameterValue(TEXT("Nuit"), Lue);
	if (NuitEcrite >= 0.f && FMath::Abs(Lue - NuitEcrite) > 0.4f && IVue < 0) ReglerHeure(Lue > 0.5f ? 21.6f : 7.6f);
	if (VCBayouRepere::Zone.bMonde && IVue < 0) Heure = HeureVisee = Lue > 0.5f ? 21.6f : 9.5f;
	if (!VCBayouRepere::Zone.bMonde && (PC->WasInputKeyJustPressed(EKeys::T) || PC->WasInputKeyJustPressed(EKeys::Gamepad_DPad_Right)))
	{
		const float PASSAGES[] = { 6.9f, 9.5f, 13.f, 17.6f, 18.7f, 21.6f };
		float Suivante = 6.9f;
		for (float P : PASSAGES) if (P > Heure + 0.2f) { Suivante = P; break; }
		ReglerHeure(Suivante);
		Dire(FString::Printf(TEXT("%d h %02d"), int32(Heure), int32(FMath::Frac(Heure) * 60)), TEXT("Le temps passe sur le bayou."));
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
	if (USkyAtmosphereComponent* S = Voute.Get(); S && !bMeteo)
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
		if (FMath::Abs(Nuit - NuitEcrite) > 0.003f || NuitEcrite < 0.f) { if (!VCBayouRepere::Zone.bMonde) IV->SetScalarParameterValue(TEXT("Nuit"), Nuit); NuitEcrite = Nuit; }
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
		const FVector P = Ue(FVector(BP.X + D * FMath::Cos(A), BP.Y + D * FMath::Sin(A), 0));
		FHitResult Hit;
		if (!W->LineTraceSingleByChannel(Hit, P + FVector(0, 0, 190), P - FVector(0, 0, 160), ECC_Pawn, Q)) continue;
		const double Z = Hit.ImpactPoint.Z - VCBayouRepere::O().Z;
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
	const FVector U = Ue(FVector(BP.X, BP.Y, 0)) + FVector(0, 0, Zb);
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
	const bool bBord = !VCBayouRepere::Zone.bMonde && (P.X < 3 || P.Y < 3 || P.X > (NX - 1) * Pas - 3 || P.Y > (NY - 1) * Pas - 3);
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
		Troncs[k]->SetWorldLocation(Ue(FVector(L[k].P.X, L[k].P.Y, 0.9)));
	}
}

// ------------------------------------------------------------------ bêtes
void UVCBayouSousSysteme::TickBetes(float Dt)
{
	const FVector Cam = Plan(PC->PlayerCameraManager->GetCameraLocation());
	const FVector J = bABord ? FVector(BP.X, BP.Y, 0) : (Perso.IsValid() ? Plan(Perso->GetActorLocation()) : Cam);
	const float Bruit = (bABord ? 1.f + 0.25f * FMath::Abs(BV) : 0.6f + (Perso.IsValid() ? float(Perso->GetVelocity().Size2D()) / 500.f : 0.f));
	TSet<UInstancedStaticMeshComponent*> Touches;
	for (int32 i = 0; i < Betes.Num(); ++i)
	{
		FVCBete& B = Betes[i];
		if (B.Ind < 0) continue;
		UInstancedStaticMeshComponent* C = Ism.FindRef(Especes[B.Esp]);
		if (!C) continue;
		const double DC = FVector::Dist2D(B.P, Cam), DJ = FVector::Dist2D(B.P, J);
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
		const FTransform X(FRotator(B.Tangage, -FMath::RadiansToDegrees(B.Cap), B.Roulis), Ue(B.P), FVector(Ech));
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
			for (FVCBete& V : Betes) if (V.Conduite == Vol && V.Etat == 0) if (const double Q = FVector::Dist2D(V.P, Cam); Q > Max) { Max = Q; D = &V; }
			if (D) { D->P0 = B.P0 + FVector(FMath::Cos(B.Cap), FMath::Sin(B.Cap), 0) * 26.0; D->P0.Z = 6.0; D->P = B.P; }
		}
	}
	for (UInstancedStaticMeshComponent* C : Touches) C->MarkRenderTransformDirty(), C->MarkRenderInstancesDirty();
}

void UVCBayouSousSysteme::TickInsectes(float Dt)
{
	const FVector Cam = Plan(PC->PlayerCameraManager->GetCameraLocation());
	static const TCHAR* NOMS[] = { TEXT("libellule"), TEXT("demoiselle"), TEXT("monarque"), TEXT("papillon_tigre"), TEXT("luciole"), TEXT("chauve_souris"), TEXT("hirondelle"), TEXT("lune") };
	const float Jour = Courbe({ { 6.4f, 0.f }, { 8.f, 1.f }, { 17.2f, 1.f }, { 18.7f, 0.f } }, Heure), Noir = Courbe({ { 5.2f, 1.f }, { 6.2f, 0.f }, { 18.5f, 0.f }, { 19.4f, 1.f } }, Heure);
	const float Soir = Courbe({ { 5.2f, 0.f }, { 6.f, 1.f }, { 7.f, 0.f }, { 18.f, 0.f }, { 18.8f, 1.f }, { 21.f, 0.5f } }, Heure);
	const bool bClairiere = FVector2D::Distance(FVector2D(Cam), FVector2D(694, 548)) < 60.0;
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
		if (FVector::Dist2D(I.P, Cam) > Portee * 1.4)          // trop loin : elle reparaît ailleurs autour de la vue
		{
			const float A = FMath::FRand() * TWO_PI, R = Portee * FMath::Sqrt(FMath::FRandRange(0.08f, 1.f));
			I.P = Cam + FVector(R * FMath::Cos(A), R * FMath::Sin(A), 0);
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
			if (E > 0.001f) E *= FMath::Clamp(float(FVector::Dist2D(I.P, Cam)) / 7.f, 0.2f, 1.f);          // tout près de l'œil, l'éclat grossissait en boule verte
		}
		const float Yaw = I.V.SizeSquared2D() > 0.01 ? -FMath::RadiansToDegrees(FMath::Atan2(I.V.Y, I.V.X)) : I.Phase * 6.f;
		C->UpdateInstanceTransform(I.Ind, FTransform(FRotator(0, Yaw, 0), Ue(I.P), FVector(E)), true, false, false);
		Touches.Add(C);
	}
	for (UInstancedStaticMeshComponent* C : Touches) C->MarkRenderTransformDirty(), C->MarkRenderInstancesDirty();
}

void UVCBayouSousSysteme::TickHerbe()
{
	// herbe des levées : tirée case par case autour de la vue, toujours la même au même endroit
	const FVector2D Cam(Plan(PC->PlayerCameraManager->GetCameraLocation()));
	if (FVector2D::Distance(Cam, HerbeA) < 7.0) return;
	HerbeA = Cam;
	TArray<FTransform> L[3];
	const float M = 0.85f; const int32 R = 44;
	const int32 I0 = FMath::FloorToInt(Cam.X / M), J0 = FMath::FloorToInt(Cam.Y / M);
	for (int32 j = -R; j <= R; ++j) for (int32 i = -R; i <= R; ++i)
	{
		if (i * i + j * j > R * R) continue;
		const uint32 G = uint32((I0 + i) * 73856093) ^ uint32((J0 + j) * 19349663);
		const float X = (I0 + i + Tire(G)) * M, Y = (J0 + j + Tire(G + 1)) * M, S = Sol(X, Y);
		const float Tache = FMath::PerlinNoise2D(FVector2D(X * 0.09, Y * 0.09)) + 0.5f * FMath::PerlinNoise2D(FVector2D(X * 0.4 + 9, Y * 0.4));
		if (S < 0.10f || Tache < 0.02f - 0.35f * Lisse(0.1f, 0.5f, S) || Tronc(X, Y) || UVCRituelSousSysteme::SansHerbe(X, Y)) continue;
		L[G % 3].Add(FTransform(FRotator(0, Tire(G + 2) * 360.f, 0), Ue(FVector(X, Y, S - 0.02)), FVector(0.7f + 0.7f * Tire(G + 3))));
	}
	for (int32 k = 0; k < 3; ++k) if (UInstancedStaticMeshComponent* C = Ism.FindRef(FString::Printf(TEXT("gazon%d"), k))) { C->ClearInstances(); C->AddInstances(L[k], false, true); }

	// feuilles mortes : partout au sec, serrées sous les chênes, couchées sur la pente
	for (TArray<FTransform>& T : L) T.Reset();
	const float Mf = 1.25f; const int32 Rf = 22;
	const int32 If = FMath::FloorToInt(Cam.X / Mf), Jf = FMath::FloorToInt(Cam.Y / Mf);
	TArray<FVector3f> Sous;
	for (const FVector3f& C : Cimes) if (FVector2D::Distance(Cam, FVector2D(C.X, C.Y)) < Rf * Mf + C.Z) Sous.Add(C);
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
		L[G % 3].Add(FTransform(Q, Ue(FVector(X, Y, S + 0.004)), FVector(0.75f + 0.55f * Tire(G + 3))));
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
				Fumee->UpdateInstanceTransform(i, FTransform(FQuat::Identity, Ue(P), FVector(R)), true, false, true);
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
					UGameplayStatics::PlaySoundAtLocation(this, B, Ue(PivotCloche), 0.8f * Branle, 1.f, 0.f, PorteeCloche);
				}
		}
	}
}

// ------------------------------------------------------------------ lieux, écran, sons
void UVCBayouSousSysteme::Dire(const FString& A, const FString& B) { Titre = A; SousTitre = B; TTitre = 0.f; }
bool UVCBayouSousSysteme::VueDuJoueur() const
{
	const APlayerController* C = PC.Get();
	return !C || IVue >= 0 || (C->GetViewTarget() == C->GetPawn() && !(C->PlayerCameraManager && C->PlayerCameraManager->PendingViewTarget.Target));
}
float UVCBayouSousSysteme::TitreAlpha() const { return Lisse(0.f, 1.f, TTitre) * (1.f - Lisse(5.f, 6.5f, TTitre)); }

FString UVCBayouSousSysteme::Invite() const
{
	if (IVue >= 0) return FString();
	if (const UVCObjetsSousSysteme* O = GetWorld()->GetSubsystem<UVCObjetsSousSysteme>(); O && !O->Invite().IsEmpty() && !bPresBarque && !bABord) return O->Invite();
	if (Refus > 0.f) return bABord ? TEXT("Rien où poser le pied ici : approche d'un ponton ou d'une rive") : TEXT("L'eau est trop profonde : il faut la barque");
	if (bPresBarque) return TEXT("F  Monter dans la barque");
	if (bABord && FMath::Abs(BV) < 0.4f) return TEXT("Z Q S D  Conduire      Maj  Plus vite      F  Descendre");
	return FString();
}

void UVCBayouSousSysteme::TickLieux(float Dt)
{
	TTitre += Dt;
	if (IVue >= 0) return;
	const FVector2D J = bABord ? BP : (Perso.IsValid() ? FVector2D(Plan(Perso->GetActorLocation())) : FVector2D(-1e6, 0));
	for (int32 i = 0; i < Lieux.Num(); ++i)
	{
		if (Lieux[i].bVu || i == Dernier || FVector2D::Distance(J, Lieux[i].P) > 32.0 || TTitre < 6.5f) continue;
		Lieux[i].bVu = true; Dernier = i; ++Trouves;
		Dire(Lieux[i].Nom, FString::Printf(TEXT("%s   (%d / %d)"), *Lieux[i].Texte, Trouves, Lieux.Num()));
		break;
	}
}

// volume d'ensemble de l'ambiance du bayou (fonds, cris, pas, rame) : 1 = les fichiers tels quels
static TAutoConsoleVariable<float> CVarVolumeBayou(TEXT("vc.bayou.volume"), 0.45f, TEXT("Volume des sons d'ambiance du bayou (0 à 1)."));

void UVCBayouSousSysteme::TickSons(float Dt)
{
	// les fonds suivent l'heure ; les fichiers sont déjà réglés entre eux (tools/bayou_sons.py), les volumes glissent d'une valeur à l'autre
	const float Jour = Courbe({ { 6.f, 0.f }, { 7.5f, 1.f }, { 17.8f, 1.f }, { 19.f, 0.f } }, Heure);
	const float Pres = VCBayouRepere::Zone.bMonde && PC.IsValid() && PC->PlayerCameraManager
		? 1.f - FMath::Clamp(float(VCBayouRepere::Zone.Distance(PC->PlayerCameraManager->GetCameraLocation()) / 80.0), 0.f, 1.f) : 1.f;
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

// ------------------------------------------------------------------ essai automatique : vues, promenade, conduite ; images et mesures
void UVCBayouSousSysteme::TickEssai(float Dt)
{
	if (Dossier.IsEmpty() || Horloge < 12.0 || !Vues.Num() || !Perso.IsValid()) return;
	TVue += Dt;
	auto Pose = [&](int32 k)
	{
		IVue = k; TVue = 0.f; NbPris = 0; SommeDt = SommeGpu = 0.f; SommeMs = FVector::ZeroVector; NbDt = 0; bPris = false;
		const FVue& X = Vues[k];
		ReglerHeure(X.Heure);
		if (X.Nom.Contains(TEXT("funerailles"))) if (auto* F = GetWorld()->GetSubsystem<UVCFuneraillesSousSysteme>()) F->Placer(X.Elan);
		if (bABord) { bABord = false; if (auto* I = GetWorld()->GetSubsystem<UVCInteractionSousSysteme>()) I->QuitterSiege(); }
		if (X.Nom.Contains(TEXT("envol")) || X.Nom.Contains(TEXT("dortoir"))) if (auto* E = GetWorld()->GetSubsystem<UVCEnvolSousSysteme>()) E->Reposer();
		if (X.Action.IsEmpty() || X.Action == TEXT("envol"))
		{
			if (!Camera.IsValid()) Camera = GetWorld()->SpawnActor<ACameraActor>();
			ACameraActor* C = Cast<ACameraActor>(Camera.Get());
			C->GetCameraComponent()->SetFieldOfView(X.Champ); C->GetCameraComponent()->bConstrainAspectRatio = false;
			C->SetActorLocationAndRotation(Ue(X.P), FRotator(X.Tangage, -X.Cap, 0));
			PC->SetViewTarget(C);
			return;
		}
		TArray<FString> Cmds; X.Console.ParseIntoArray(Cmds, TEXT(";"));
		for (const FString& Cmd : Cmds) PC->ConsoleCommand(Cmd.TrimStartAndEnd());
		PC->SetViewTarget(Perso.Get());
		PC->SetControlRotation(FRotator(-9.f, -X.Cap, 0));
		if (X.Action == TEXT("barque")) { if (X.P.Z > -1.0) { BP = FVector2D(X.P); BLacet = FMath::DegreesToRadians(X.Cap); } BV = 0.f; Embarquer(); }
		else { bSauteVue = false; Perso->TeleportTo(Ue(X.P), FRotator(0, -X.Cap, 0), false, true); DernierBon = FVector::ZeroVector; Perso->LaunchCharacter(FRotator(0, -X.Cap, 0).Vector() * X.Elan, true, false); }
	};
	if (IVue < 0) { Pose(0); return; }
	const FVue& X = Vues[IVue];
	UVCInteractionSousSysteme* In = GetWorld()->GetSubsystem<UVCInteractionSousSysteme>();
	if (In) In->bMarcheEssai = X.Action == TEXT("marche") || X.Action == TEXT("saut");
	if (In && In->bMarcheEssai) Perso->AddMovementInput(FRotator(0, -X.Cap, 0).Vector(), 1.f);
	if (X.Action == TEXT("saut") && !bSauteVue && TVue > X.Duree - 0.1f) { bSauteVue = true; if (In) In->Sauter(); }      // saute juste avant la première image
	// les premières images montrent les oiseaux posés, l'alarme part ensuite (TVue repart à chaque image d'une série)
	if (X.Action == TEXT("envol") && (NbPris >= 1 || TVue > 1.5f)) if (auto* E = GetWorld()->GetSubsystem<UVCEnvolSousSysteme>(); E && !E->EnVol()) E->Effrayer(X.P);
	if (!X.Action.IsEmpty() && X.Cote != 0.f)      // caméra de profil, qui la suit
	{
		if (!Camera.IsValid()) Camera = GetWorld()->SpawnActor<ACameraActor>();
		ACameraActor* C = Cast<ACameraActor>(Camera.Get());
		const FRotator R(0, -X.Cap, 0);
		const FVector Va = Perso->GetActorLocation(), O = Va + FRotationMatrix(R).GetUnitAxis(EAxis::Y) * X.Cote * 100.f + R.Vector() * (X.Avant >= 0.f ? X.Avant * 100.f : FMath::Abs(X.Cote) * 25.f) + FVector(0, 0, 35);
		C->GetCameraComponent()->SetFieldOfView(X.Champ); C->GetCameraComponent()->bConstrainAspectRatio = false;
		C->SetActorLocationAndRotation(O, (Va - O).Rotation());
		PC->SetViewTarget(C);
	}
	if (TVue > X.Duree * 0.5f) { SommeDt += FApp::GetDeltaTime(); SommeGpu += FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles()); ++NbDt; }
	if (TVue > X.Duree && !bPris)
	{
		bPris = true;
		// -VCDiagPerso : où sont les pièces du personnage (cheveux, visage, robe) au moment de l'image
		if (FParse::Param(FCommandLine::Get(), TEXT("VCDiagPerso")))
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
		FScreenshotRequest::RequestScreenshot(Dossier / (X.Nom + (X.Images > 1 ? FString::Printf(TEXT("_%02d"), NbPris) : FString()) + TEXT(".png")), false, false);
		if (++NbPris < X.Images) { bPris = false; TVue = X.Duree - X.Pas + 1e-3f; return; }
		FTextureMemoryStats Mem; RHIGetTextureMemoryStats(Mem);
		const FVector P = Plan(Perso->GetActorLocation());
		Mesures += FString::Printf(TEXT("%s\t%.1f ms\tGPU %.1f ms\tjeu %.1f rendu %.1f rhi %.1f\tbayou (barque %.2f betes %.2f insectes et herbe %.2f)\tjoueur %.1f %.1f %.2f\tbarque %.1f %.1f v %.2f\n"), *X.Nom, 1000.f * SommeDt / FMath::Max(1, NbDt), SommeGpu / FMath::Max(1, NbDt),
			FPlatformTime::ToMilliseconds(GGameThreadTime), FPlatformTime::ToMilliseconds(GRenderThreadTime), FPlatformTime::ToMilliseconds(GRHIThreadTime),
			SommeMs.X / FMath::Max(1, NbDt), SommeMs.Y / FMath::Max(1, NbDt), SommeMs.Z / FMath::Max(1, NbDt), P.X, P.Y, P.Z, BP.X, BP.Y, BV);
		return;
	}
	if (bPris && TVue > X.Duree + 0.5f)
	{
		if (IVue + 1 < Vues.Num()) { Pose(IVue + 1); return; }
		FFileHelper::SaveStringToFile(Mesures, *(Dossier / TEXT("mesures.txt")), FFileHelper::EEncodingOptions::ForceUTF8);
		UE_LOG(LogVCBayou, Display, TEXT("essai fini"));
		FPlatformMisc::RequestExit(false, TEXT("VCBayou"));
	}
}
