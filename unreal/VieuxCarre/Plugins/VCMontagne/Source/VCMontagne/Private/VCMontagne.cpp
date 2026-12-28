// Zone montagneuse : voir VCMontagne.h et docs/MONTAGNE.md.
#include "VCMontagne.h"
#include "VCMontagneDepart.h"

#include "Animation/AnimSequence.h"
#if WITH_EDITOR
#include "AssetCompilingManager.h"
#endif
#include "Camera/PlayerCameraManager.h"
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
#include "Engine/GameInstance.h"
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
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Modules/ModuleManager.h"
#include "UnrealClient.h"
#include "VCMenuSousSysteme.h"
#include "VCMeteo.h"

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

using namespace VCOutils;

namespace
{
	// Réglages propres à cette carte, rendus en la quittant (mesurés le 26/12 : ensemble, environ 2 ms par image).
	// Les ombres de nuages sont peintes sur les lointains (ombres de la matière) : la carte d'ombres des nuages ne sert pas ;
	// la brume volumétrique n'éclaire que quelques rayons : une grille deux fois plus large ne se voit pas.
	const TCHAR* const ReglagesCarte[][2] = {
		{ TEXT("r.VolumetricCloud.ShadowMap"), TEXT("0") }, { TEXT("r.VolumetricFog.GridPixelSize"), TEXT("16") }, { TEXT("r.VolumetricFog.GridSizeZ"), TEXT("96") },
		// derrière la caméra, le lancer de rayons s'arrête à 70 m au lieu de 300 (aucune différence visible dans les captures)
		{ TEXT("r.RayTracing.Culling.Radius"), TEXT("7000") } };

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
}

TStatId UVCMontagneSousSysteme::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UVCMontagneSousSysteme, STATGROUP_Tickables); }

// ------------------------------------------------------------------ pose
UVCMontagneSousSysteme::UVCMontagneSousSysteme()
{
	LoinGens = 20000.f; RayonLieux = 28.f; bCompteLieux = false; bLieuxCoupent = true; AttenteEssai = 20.f; bVuesParDebut = true;
}

void UVCMontagneSousSysteme::Initialize(FSubsystemCollectionBase& Systemes)
{
	Super::Initialize(Systemes);
	Systemes.InitializeDependency<UVCMeteoSousSysteme>();          // inscrit avant nous, il avance avant nous : par temps dégagé, nos réglages de brume l'emportent
}

void UVCMontagneSousSysteme::Preparer(const FJsonObject& O)
{
	// le lac et la recherche du sol, dans le plan ; sans ces champs, les valeurs de la carte à part
	Lac = FVCMontLac(); Recherche = FVCMontRecherche();
	const FJsonObject& Propre = Section(O, TEXT("propre"));
	const TSharedPtr<FJsonObject>* Bloc;
	if (Propre.TryGetObjectField(TEXT("lac"), Bloc))
	{
		Lac.X = Nombre(**Bloc, TEXT("x"), Lac.X); Lac.Y = Nombre(**Bloc, TEXT("y"), Lac.Y); Lac.Cap = Nombre(**Bloc, TEXT("cap"), Lac.Cap);
		Lac.A = Nombre(**Bloc, TEXT("a"), Lac.A); Lac.B = Nombre(**Bloc, TEXT("b"), Lac.B); Lac.Z = Nombre(**Bloc, TEXT("z"), Lac.Z);
		for (const auto& V : Liste(**Bloc, TEXT("contour")))
		{
			const TArray<double> Q = Nombres(V);
			if (Q.Num() > 1) Lac.Contour.Add(FVector2D(Q[0], Q[1]));
		}
	}
	if (Propre.TryGetObjectField(TEXT("recherche_sol"), Bloc))
	{
		Recherche.Arrivee = Nombre(**Bloc, TEXT("arrivee"), Recherche.Arrivee);
		Recherche.Haut = Nombre(**Bloc, TEXT("haut"), Recherche.Haut); Recherche.Bas = Nombre(**Bloc, TEXT("bas"), Recherche.Bas);
	}
	const FVals& F = Liste(Section(O, TEXT("effets")), TEXT("feu"));
	Feu = F.Num() == 3 ? V3(F) : FVector(1e9);
	for (const auto& V : Liste(O, TEXT("batiments"))) Maisons.Add(V->AsObject());
	if (!Zone.bMonde)          // les réglages de console ne sont faits que sur sa carte
	{
		for (const auto& R : ReglagesCarte)
			if (IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(R[0])) V->Set(R[1], ECVF_SetByCode);
		bReglages = true;
	}
}

// la grille des troncs qui arrêtent le joueur (« tronc » des règles de la pose)
void UVCMontagneSousSysteme::LotPose(const FString& Nom, const FVCRegles& R, const TArray<FTransform>& T)
{
	if (R.Tronc <= 0.0) return;
	for (const FTransform& Q : T)
	{
		const FVector P = Q.GetLocation();
		Grille.FindOrAdd(FIntPoint(FMath::FloorToInt(P.X / 800.0), FMath::FloorToInt(P.Y / 800.0))).Add({ P, float(R.Tronc) * float(Q.GetScale3D().X) });
	}
}

void UVCMontagneSousSysteme::LampePosee(UPointLightComponent* L, const FJsonObject& Q)
{
	FVCMontLampe M; M.L = L; M.W = float(Nombre(Q, TEXT("w"), 5)); M.Phase = Lampes.Num() * 3.7f;
	const FString G = Texte(Q, TEXT("g"));
	M.bToujours = G == TEXT("toujours"); M.bJour = G == TEXT("jour"); M.bFeu = FVector::Dist(V3(Liste(Q, TEXT("p"))), Feu) < 1.5;
	Lampes.Add(M);
}

void UVCMontagneSousSysteme::SonPose(UAudioComponent* C, const FJsonObject& Q) { Sons.Add({ C, float(Nombre(Q, TEXT("vol"), 1)), Texte(Q, TEXT("quand")) }); }

void UVCMontagneSousSysteme::PoserPropre(const FJsonObject& O)
{
	const FJsonObject* Tout = &O;          // Donnees le garde tant que la pose dure
	const FJsonObject& Effets = Section(O, TEXT("effets"));
	ParElement(Effets, TEXT("brumes"), [this](const TSharedPtr<FJsonValue>& V)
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
	ParElement(Section(O, TEXT("vehicules")), TEXT("voitures"), [this](const TSharedPtr<FJsonValue>& V) { PoserVoiture(V->AsObject()); });
	Etaler([this, Tout] { PoserEffets(*Tout); });
	PoserVie(Section(O, TEXT("vie")));
}

void UVCMontagneSousSysteme::PoserVoiture(const TSharedPtr<FJsonObject>& Q)
{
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
}

// la roue du moulin, les embruns, la fumée et les feuilles qui tombent
void UVCMontagneSousSysteme::PoserEffets(const FJsonObject& O)
{
	const FJsonObject& Effets = Section(O, TEXT("effets"));
	const TSharedPtr<FJsonObject>* R;
	if (Section(O, TEXT("propre")).TryGetObjectField(TEXT("roue"), R))
	{
		const FVector P = V3((*R)->GetArrayField(TEXT("p")));
		RoueQ = FRotator(0, Deg(Nombre(**R, TEXT("cap"))), 0).Quaternion();
		Roue = Piece(TEXT("mt_moulin_roue"), nullptr, FTransform(RoueQ, Ue(P.X, P.Y, P.Z)));
	}
	// les embruns au pied de la chute : des disques doux qui montent et retombent (matériau MI_mt_embrun)
	UStaticMesh* Plan_ = Actif<UStaticMesh>(TEXT("/Engine/BasicShapes/Plane.Plane"));
	UMaterialInterface* Mi = Actif<UMaterialInterface>(TEXT("/Game/Montagne/Materiaux/MI_mt_embrun.MI_mt_embrun"));
	if (Plan_ && Mi)
	{
		FRandomStream Hasard(5);
		for (const auto& E : Liste(Effets, TEXT("embruns")))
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
	if (Plan_ && MiF && Liste(Effets, TEXT("fumees")).Num())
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
		for (const auto& E : Liste(Effets, TEXT("fumees")))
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
			Jouer(G, Clip(Texte(*Q, TEXT("sexe")), Texte(*Q, TEXT("clip"))));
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
		Jouer(M.Corps.Get(), Clip(Texte(*Q, TEXT("sexe")), TEXT("marche")), 0.f);
		Marcheurs.Add(M);
	});
	ParElement(O, TEXT("vautours"), [this](const TSharedPtr<FJsonValue>& E)
	{
		const auto Q = E->AsObject();
		const FVector C = V3(Q->GetArrayField(TEXT("c")));
		for (int32 i = 0; i < int32(Nombre(*Q, TEXT("n"), 2)); ++i)
		{
			FVCMontVol V; V.C = C + FVector(0, 0, i * 7.0); V.R = float(Nombre(*Q, TEXT("r"), 60)) * (1.f + 0.2f * i); V.V = float(Nombre(*Q, TEXT("v"), 0.1)); V.Phase = i * 2.1f;
			if (UStaticMeshComponent* M = Piece(TEXT("vautour"), nullptr, FTransform(Ue(C.X, C.Y, C.Z)))) { M->SetCastShadow(false); V.Q = M; Vautours.Add(V); }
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
		B.Corps = Piece(B.M, nullptr, FTransform(FRotator(0, Deg(B.Cap), 0), Ue(B.P.X, B.P.Y, B.P.Z)));
		if (B.bEnvol) { B.Vol = Piece(TEXT("aigrette_vol"), nullptr, FTransform(Ue(B.P.X, B.P.Y, B.P.Z))); if (B.Vol.IsValid()) B.Vol->SetVisibility(false); }
		Betes.Add(B);
	});
}

// ------------------------------------------------------------------ fin de la pose, préchargement, retrait
void UVCMontagneSousSysteme::Fini()
{
	for (int32 i = 0; i < 48; ++i) Troncs.Add(Boite(FVector(0, 0, -200000), FVector(30, 30, 200), FRotator::ZeroRotator));
	if (Zone.bMonde)
	{
		UWorld& W = *GetWorld();
		FActorSpawnParameters Jetable; Jetable.ObjectFlags |= RF_Transient;
		Ombrage = W.SpawnActor<APostProcessVolume>(Jetable);
		Ombrage->bUnbound = true;
		W.RemovePostProcessVolume(Ombrage); Ombrage->Priority = 0.69f; W.InsertPostProcessVolume(Ombrage);
	}
	else { Annoncer(TEXT("Les monts de la Brume"), TEXT("Les sentiers partent d'ici. T : changer d'heure.")); TTitre = -1.f; }
	UE_LOG(LogVCMontagne, Display, TEXT("montagne : %d bêtes, %d lampes, %d sons"), Betes.Num(), Lampes.Num(), Sons.Num());
}

void UVCMontagneSousSysteme::ACharger(const FJsonObject& O, TFunctionRef<void(const FString&)> Ajoute)
{
	for (const TCHAR* N : { TEXT("aigrette_vol"), TEXT("vautour"), TEXT("mt_moulin_roue"), TEXT("mt_feuille_vole") }) Ajoute(Ressource(N));
	Ajoute(TEXT("/Game/Montagne/Materiaux/MI_mt_embrun.MI_mt_embrun"));
	Ajoute(TEXT("/Game/Montagne/Materiaux/MI_mt_fumee.MI_mt_fumee"));
}

void UVCMontagneSousSysteme::Vide()
{
	for (FVCMontSon& S : Sons) if (S.C.IsValid()) S.C->Stop();
	Auto.Reset(); bAutoCalee = false;
	if (Ombrage) Ombrage->Destroy();
	Ombrage = nullptr; Embrun = nullptr; Feuillage = nullptr; Fumee = nullptr; Roue = nullptr;
	Troncs.Empty(); Lampes.Empty(); Maisons.Empty(); Brumes.Empty(); BrumesK.Empty(); BrumesFixes.Empty(); Fixes.Empty(); Marcheurs.Empty();
	Vautours.Empty(); Betes.Empty(); Embruns.Empty(); Feuilles.Empty(); Fumees.Empty(); Sons.Empty(); Grille.Empty();
	Sur = FVector::ZeroVector; Couvert = 0.f; bAnnonce = false;
}

void UVCMontagneSousSysteme::Deinitialize()
{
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

// ------------------------------------------------------------------ comparaisons de fluidité, sol de la grande carte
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

// ------------------------------------------------------------------ actions
void UVCMontagneSousSysteme::Actionner()
{
	InviteF.Reset();
	if (!Perso.IsValid() || !PC.IsValid()) return;
	if (UGameInstance* G = GetWorld()->GetGameInstance())
		if (const UVCMenuSousSysteme* M = G->GetSubsystem<UVCMenuSousSysteme>(); M && M->AuMenu()) return;
	const bool bE = PC->WasInputKeyJustPressed(EKeys::E) || PC->WasInputKeyJustPressed(EKeys::Gamepad_FaceButton_Right);
	const FVector J = Plan(Perso->GetActorLocation());
	for (const FVCPassage& P : Passages)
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

// ------------------------------------------------------------------ sons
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
		Annoncer(FString::Printf(TEXT("%d h %02d"), int32(Heure), int32(FMath::Frac(Heure) * 60)), TEXT("La lumière tourne sur les crêtes."));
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

// ------------------------------------------------------------------ boucle
void UVCMontagneSousSysteme::Tick(float Dt)
{
	Super::Tick(Dt);
	if (!Suivre(Dt)) return;
	Dt = FMath::Min(Dt, 0.1f);
	TickEssai(Dt);
	TickAller(Dt);
	TickHeure(Dt);
	Actionner();
	TickProche(Dt);
	Recaler(Dt);
	TickVie(Dt);
	TickFeuilles(Dt);
	TickFumees(Dt);
	// grande carte : la zone s'annonce quand on y entre ; un lieu découvert au même moment prend sa place
	if (Zone.bMonde && !bAnnonce && Perso.IsValid() && IVue < 0 && Horloge >= 3.f && Zone.Distance(Perso->GetActorLocation()) <= 0.0)
	{
		bAnnonce = true;
		Annoncer(TEXT("Les monts de la Brume"), TEXT("Les sentiers partent d'ici.")); TTitre = -1.f;
	}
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
