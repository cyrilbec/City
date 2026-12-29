#include "VCAmbiance.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/LightComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/DirectionalLight.h"
#include "Engine/PointLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCAmbiance, Log, All);

static TAutoConsoleVariable<int32> CVarAmbiance(TEXT("vc.ambiance"), 1, TEXT("Ambiance du Vieux Carré (feuilles, poussière, insectes, vapeur, gouttes, ventilateurs, flammes...) ; 0 coupe tout."));
static TAutoConsoleVariable<int32> CVarAmbianceJournal(TEXT("vc.ambiance.journal"), 0, TEXT("VCAmbiance : 1 = bilan dans le journal toutes les 5 s."));

static constexpr double CASE_CM = 1600.0;
static constexpr double RAYON_LAMPES = 3000.0;      // flamme vacillante
static constexpr int32 MAX_LAMPES = 16;

AVCAmbianceActeur::AVCAmbianceActeur()
{
	PrimaryActorTick.bCanEverTick = false;
	USceneComponent* Racine = CreateDefaultSubobject<USceneComponent>(TEXT("Racine"));
	Racine->SetMobility(EComponentMobility::Movable);
	RootComponent = Racine;
}

bool UVCAmbianceSousSysteme::ShouldCreateSubsystem(UObject* Outer) const
{
	return Super::ShouldCreateSubsystem(Outer) && !GetNameSafe(Outer).Contains(TEXT("L_Bayou")) && !GetNameSafe(Outer).Contains(TEXT("L_GardenDistrict")) && !GetNameSafe(Outer).Contains(TEXT("L_RouteFleuve")) && !GetNameSafe(Outer).Contains(TEXT("L_P2"));          // le bayou a sa propre vie (VCBayou)
}

bool UVCAmbianceSousSysteme::DoesSupportWorldType(const EWorldType::Type WorldType) const
{
	return WorldType == EWorldType::Game || WorldType == EWorldType::PIE;
}

TStatId UVCAmbianceSousSysteme::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UVCAmbianceSousSysteme, STATGROUP_Tickables);
}

static FIntPoint CaseDe(const FVector& P)
{
	return FIntPoint(FMath::FloorToInt32(P.X / CASE_CM), FMath::FloorToInt32(P.Y / CASE_CM));
}

bool UVCAmbianceSousSysteme::Charge()
{
	FString Texte;
	const FString F = FPaths::Combine(FPaths::ProjectDir(), TEXT("Data"), TEXT("ambiance.json"));
	TSharedPtr<FJsonObject> Racine;
	if (!FFileHelper::LoadFileToString(Texte, *F) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Texte), Racine) || !Racine.IsValid())
	{
		UE_LOG(LogVCAmbiance, Warning, TEXT("pas de %s lisible : pas d'ambiance"), *F);
		return false;
	}
	const TSharedPtr<FJsonObject>* Liste = nullptr;
	if (!Racine->TryGetObjectField(TEXT("types"), Liste)) return false;
	for (const auto& Paire : (*Liste)->Values)
	{
		const TSharedPtr<FJsonObject> O = Paire.Value->AsObject();
		if (!O.IsValid()) continue;
		FVCAmbianceType T;
		T.Nom = FName(*FString(Paire.Key));
		FString S;
		if (O->TryGetStringField(TEXT("mesh"), S)) T.Maillage = FName(*S);
		if (O->TryGetStringField(TEXT("materiau"), S)) T.Materiau = FName(*S);
		O->TryGetNumberField(TEXT("rayon"), T.Rayon);
		O->TryGetNumberField(TEXT("grille"), T.Grille);
		O->TryGetNumberField(TEXT("max"), T.Max);
		if (O->TryGetStringField(TEXT("quand"), S)) T.Quand = S == TEXT("jour") ? 1 : (S == TEXT("nuit") ? 2 : 0);
		const TArray<TSharedPtr<FJsonValue>>* D = nullptr;
		if (O->TryGetArrayField(TEXT("d"), D))
		{
			for (int32 k = 0; k + 7 < D->Num(); k += 8)
			{
				FVCAmbiancePoint P;
				P.Pos = FVector((*D)[k]->AsNumber(), (*D)[k + 1]->AsNumber(), (*D)[k + 2]->AsNumber());
				P.Lacet = (float)(*D)[k + 3]->AsNumber();
				P.Echelle = (float)(*D)[k + 4]->AsNumber();
				P.C0 = (float)(*D)[k + 5]->AsNumber();
				P.C1 = (float)(*D)[k + 6]->AsNumber();
				P.C2 = (float)(*D)[k + 7]->AsNumber();
				T.Cases.FindOrAdd(CaseDe(P.Pos)).Add(T.Points.Add(P));
			}
		}
		Types.Add(MoveTemp(T));
	}
	const TArray<TSharedPtr<FJsonValue>>* Fl = nullptr;
	if (Racine->TryGetArrayField(TEXT("flammes"), Fl))
	{
		for (int32 k = 0; k + 2 < Fl->Num(); k += 3) Flammes.Add(FVector((*Fl)[k]->AsNumber(), (*Fl)[k + 1]->AsNumber(), (*Fl)[k + 2]->AsNumber()));
	}
	// les composants d'instances, portés par l'acteur
	for (FVCAmbianceType& T : Types)
	{
		const TObjectPtr<UStaticMesh>* M = Acteur->Maillages.Find(T.Maillage);
		if (!M || !*M)
		{
			UE_LOG(LogVCAmbiance, Warning, TEXT("maillage absent pour %s"), *T.Nom.ToString());
			continue;
		}
		UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(Acteur);
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(*M);
		if (const TObjectPtr<UMaterialInterface>* Mat = Acteur->Materiaux.Find(T.Materiau)) C->SetMaterial(0, *Mat);
		C->SetNumCustomDataFloats(3);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetGenerateOverlapEvents(false);
		C->SetCanEverAffectNavigation(false);
		C->SetCastShadow(false);
		C->bAffectDistanceFieldLighting = false;
		C->SetBoundsScale(3.f);
		C->SetupAttachment(Acteur->GetRootComponent());
		C->RegisterComponent();
		T.Copies = C;
	}
	UE_LOG(LogVCAmbiance, Log, TEXT("%d types, %d flammes"), Types.Num(), Flammes.Num());
	return true;
}

void UVCAmbianceSousSysteme::Vide()
{
	for (FVCAmbianceType& T : Types)
	{
		if (T.Copies && T.Montres.Num()) T.Copies->ClearInstances();
		T.Montres.Reset();
	}
}

void UVCAmbianceSousSysteme::MajCopies(const FVector& Cam, bool bNuitMaintenant)
{
	struct FChoix { double D2; int64 Cle; FTransform Tr; float C0, C1, C2; };
	TArray<FChoix> Choix;
	for (FVCAmbianceType& T : Types)
	{
		if (!T.Copies) continue;
		Choix.Reset();
		const bool bMontre = T.Quand == 0 || (T.Quand == 2) == bNuitMaintenant;
		if (bMontre && T.Grille > 0.0)
		{
			// grille autour de la caméra (poussière) : les cases sont fixes dans le monde
			const int32 N = FMath::CeilToInt32(T.Rayon / T.Grille);
			const int32 I0 = FMath::FloorToInt32(Cam.X / T.Grille), J0 = FMath::FloorToInt32(Cam.Y / T.Grille);
			const double Z = FMath::Max(0.0, FMath::FloorToDouble((Cam.Z - 200.0) / 150.0) * 150.0);
			for (int32 i = I0 - N; i <= I0 + N; ++i)
			{
				for (int32 j = J0 - N; j <= J0 + N; ++j)
				{
					const FVector P((i + 0.5) * T.Grille, (j + 0.5) * T.Grille, Z);
					const double D2 = FVector::DistSquared2D(P, Cam);
					if (D2 > T.Rayon * T.Rayon) continue;
					const uint32 H = HashCombine(GetTypeHash(i), GetTypeHash(j));
					const int64 Cle = ((int64)(i & 0xFFFFF) << 40) | ((int64)(j & 0xFFFFF) << 16) | (int64)(FMath::RoundToInt32(Z / 150.0) & 0xFFFF);
					Choix.Add({ D2, Cle, FTransform(P), (float)((H % 10007) / 10007.0), 0.f, 0.f });
				}
			}
		}
		else if (bMontre)
		{
			const int32 N = FMath::CeilToInt32(T.Rayon / CASE_CM);
			const FIntPoint C = CaseDe(Cam);
			for (int32 i = C.X - N; i <= C.X + N; ++i)
			{
				for (int32 j = C.Y - N; j <= C.Y + N; ++j)
				{
					const TArray<int32>* L = T.Cases.Find(FIntPoint(i, j));
					if (!L) continue;
					for (const int32 k : *L)
					{
						const FVCAmbiancePoint& P = T.Points[k];
						const double D2 = FVector::DistSquared(P.Pos, Cam);
						if (D2 > T.Rayon * T.Rayon) continue;
						Choix.Add({ D2, (int64)k, FTransform(FRotator(0.0, P.Lacet, 0.0), P.Pos, FVector(P.Echelle)), P.C0, P.C1, P.C2 });
					}
				}
			}
		}
		if (Choix.Num() > T.Max)
		{
			Choix.Sort([](const FChoix& A, const FChoix& B) { return A.D2 < B.D2; });
			Choix.SetNum(T.Max);
		}
		Choix.Sort([](const FChoix& A, const FChoix& B) { return A.Cle < B.Cle; });
		bool bPareil = Choix.Num() == T.Montres.Num();
		for (int32 i = 0; bPareil && i < Choix.Num(); ++i) bPareil = Choix[i].Cle == T.Montres[i];
		if (bPareil) continue;
		// le mouvement ne dépend que du temps et de la copie : reposer les instances ne se voit pas
		T.Copies->ClearInstances();
		T.Montres.Reset();
		if (!Choix.Num()) continue;
		TArray<FTransform> Trs;
		Trs.Reserve(Choix.Num());
		for (const FChoix& K : Choix)
		{
			Trs.Add(K.Tr);
			T.Montres.Add(K.Cle);
		}
		T.Copies->AddInstances(Trs, false, true);
		for (int32 i = 0; i < Choix.Num(); ++i)
		{
			const float Donnees[3] = { Choix[i].C0, Choix[i].C1, Choix[i].C2 };
			T.Copies->SetCustomData(i, MakeArrayView(Donnees, 3), i == Choix.Num() - 1);
		}
	}
}

void UVCAmbianceSousSysteme::Eteint()
{
	for (FVCAmbianceLampe& L : Lampes)
	{
		if (ULightComponent* C = L.Lumiere.Get()) C->SetIntensity(L.Base);
	}
	Lampes.Reset();
}

void UVCAmbianceSousSysteme::CherchePresDesFlammes(const FVector& Cam)
{
	TArray<const FVector*> Proches;
	for (const FVector& F : Flammes)
	{
		if (FVector::DistSquared(F, Cam) < RAYON_LAMPES * RAYON_LAMPES) Proches.Add(&F);
	}
	TArray<FVCAmbianceLampe> Nouvelles;
	if (Proches.Num())
	{
		for (TActorIterator<APointLight> It(GetWorld()); It; ++It)
		{
			if (Nouvelles.Num() >= MAX_LAMPES) break;
			const FVector P = It->GetActorLocation();
			if (FVector::DistSquared(P, Cam) > RAYON_LAMPES * RAYON_LAMPES || !It->ActorHasTag(TEXT("LampeNuit"))) continue;
			if (!Proches.ContainsByPredicate([&P](const FVector* F) { return FVector::DistSquared2D(*F, P) < 60.0 * 60.0 && FMath::Abs(F->Z - P.Z) < 80.0; })) continue;
			ULightComponent* C = It->GetLightComponent();
			if (!C) continue;
			FVCAmbianceLampe L;
			L.Lumiere = C;
			const FVCAmbianceLampe* Avant = Lampes.FindByPredicate([C](const FVCAmbianceLampe& A) { return A.Lumiere.Get() == C; });
			L.Base = Avant ? Avant->Base : C->Intensity;
			L.Phase = (float)(FMath::Frac(P.X * 0.013 + P.Y * 0.0071) * 100.0);
			Nouvelles.Add(L);
		}
	}
	// les lampes quittées reprennent leur intensité
	for (FVCAmbianceLampe& A : Lampes)
	{
		ULightComponent* C = A.Lumiere.Get();
		if (C && !Nouvelles.ContainsByPredicate([C](const FVCAmbianceLampe& N) { return N.Lumiere.Get() == C; })) C->SetIntensity(A.Base);
	}
	Lampes = MoveTemp(Nouvelles);
}

void UVCAmbianceSousSysteme::Vacille(double T)
{
	for (FVCAmbianceLampe& L : Lampes)
	{
		if (ULightComponent* C = L.Lumiere.Get())
		{
			const float U = (float)T * 8.f + L.Phase;
			C->SetIntensity(L.Base * (1.f + 0.11f * FMath::PerlinNoise1D(U) + 0.04f * FMath::PerlinNoise1D(U * 2.7f + 13.f)));
		}
	}
}

void UVCAmbianceSousSysteme::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	UWorld* W = GetWorld();
	if (!W || bEchec) return;
	const double T = W->GetTimeSeconds();
	++Image;
	if (!Acteur)
	{
		if (T < ProchaineRecherche) return;
		ProchaineRecherche = T + 1.0;
		TActorIterator<AVCAmbianceActeur> It(W);
		if (!It) return;
		Acteur = *It;
	}
	if (!bLu)
	{
		bLu = true;
		if (!Charge()) { bEchec = true; return; }
	}
	UMaterialParameterCollectionInstance* Mpc = Acteur->Collection ? W->GetParameterCollectionInstance(Acteur->Collection) : nullptr;
	if (CVarAmbiance.GetValueOnGameThread() == 0)
	{
		if (!bEteint)
		{
			Vide();
			Eteint();
			if (Mpc) Mpc->SetScalarParameterValue(TEXT("Actif"), 0.f);
			bEteint = true;
		}
		return;
	}
	const APlayerCameraManager* PCM = UGameplayStatics::GetPlayerCameraManager(W, 0);
	if (!PCM) return;
	if (bEteint)
	{
		bEteint = false;
		ProchaineMaj = 0.0;
		ProchainesLampes = 0.0;
	}
	const double Debut = FPlatformTime::Seconds();
	const FVector Cam = PCM->GetCameraLocation();
	if (T >= ProchaineMaj)
	{
		ProchaineMaj = T + 0.3;
		float Nuit = 0.f;
		if (Acteur->CollectionVille)
		{
			if (UMaterialParameterCollectionInstance* V = W->GetParameterCollectionInstance(Acteur->CollectionVille)) V->GetScalarParameterValue(TEXT("Nuit"), Nuit);
		}
		bNuit = Nuit > 0.5f;
		if (Mpc)
		{
			// vapeur : forte le matin et le soir (soleil bas), présente la nuit, à peine visible en plein jour
			float Vapeur = 0.75f;
			if (!bNuit)
			{
				for (TActorIterator<ADirectionalLight> It(W); It; ++It)
				{
					const float Hauteur = FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp((float)-It->GetActorForwardVector().Z, -1.f, 1.f)));
					Vapeur = FMath::GetMappedRangeValueClamped(FVector2f(20.f, 40.f), FVector2f(1.f, 0.2f), Hauteur);
					break;
				}
			}
			Mpc->SetScalarParameterValue(TEXT("Vapeur"), Vapeur);
			Mpc->SetScalarParameterValue(TEXT("Actif"), 1.f);
		}
		MajCopies(Cam, bNuit);
	}
	if (bNuit)
	{
		if (T >= ProchainesLampes)
		{
			ProchainesLampes = T + 1.0;
			CherchePresDesFlammes(Cam);
		}
		if (Image % 2 == 0) Vacille(T);
	}
	else if (Lampes.Num())
	{
		Eteint();
	}
	CoutMs = FMath::Lerp(CoutMs, (FPlatformTime::Seconds() - Debut) * 1000.0, 0.02);
	if (CVarAmbianceJournal.GetValueOnGameThread() && T >= ProchainJournal)
	{
		ProchainJournal = T + 5.0;
		FString Bilan;
		for (const FVCAmbianceType& Ty : Types) Bilan += FString::Printf(TEXT(" %s %d"), *Ty.Nom.ToString(), Ty.Montres.Num());
		UE_LOG(LogVCAmbiance, Log, TEXT("copies :%s ; lampes vacillantes %d ; %.3f ms par image en moyenne ; nuit %d"), *Bilan, Lampes.Num(), CoutMs, bNuit ? 1 : 0);
	}
}
