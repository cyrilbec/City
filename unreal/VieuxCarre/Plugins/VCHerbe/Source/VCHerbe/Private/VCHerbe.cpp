#include "VCHerbe.h"

#include "Async/Async.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/Compression.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

IMPLEMENT_MODULE(FDefaultModuleImpl, VCHerbe)
DEFINE_LOG_CATEGORY_STATIC(LogVCHerbe, Log, All);

static TAutoConsoleVariable<int32> CVarHerbe(TEXT("vc.Herbe"), 1, TEXT("Herbe de la grande carte : 0 sans, 1 avec."));
static TAutoConsoleVariable<float> CVarDensite(TEXT("vc.HerbeDensite"), 1.f, TEXT("Part des pieds d'herbe posés dans la grande carte, de 0 à 1."));

namespace
{
	constexpr double COTE = 50.0;                    // m, côté d'une case
	constexpr double RANG = 0.38;                    // rad, sens des rangs des champs dans le monde (M_SocleSol)

	uint32 Melange(uint32 X) { X ^= X >> 16; X *= 0x7feb352dU; X ^= X >> 15; X *= 0x846ca68bU; return X ^ (X >> 16); }
	float Tire(uint32& G) { G = Melange(G + 0x9e3779b9U); return float(G >> 8) / 16777216.f; }
	float Lisse(float A, float B, float X) { const float T = FMath::Clamp((X - A) / (B - A), 0.f, 1.f); return T * T * (3 - 2 * T); }

	/** Distance (m) d'un point au carré d'une case. */
	double Distance(const FVector2D& P, const FIntPoint& C)
	{
		const double X = FMath::Max3(C.X * COTE - P.X, 0.0, P.X - (C.X + 1) * COTE), Y = FMath::Max3(C.Y * COTE - P.Y, 0.0, P.Y - (C.Y + 1) * COTE);
		return FMath::Sqrt(X * X + Y * Y);
	}

	TSharedPtr<FVCHerbeBloc, ESPMode::ThreadSafe> BlocDe(const FVCHerbePlan& P, double X, double Y)
	{
		const TSharedPtr<FVCHerbeBloc, ESPMode::ThreadSafe>* B = P.Blocs.Find(FIntPoint(FMath::FloorToInt(X / P.Taille), FMath::FloorToInt(Y / P.Taille)));
		return B ? *B : nullptr;
	}

	/** Le tirage d'une case : pour chaque tapis, une grille décalée au hasard, retenue selon le poids du sol et des plaques. */
	TSharedPtr<FVCHerbeSemis, ESPMode::ThreadSafe> Semer(const FVCHerbePlan& P, const FIntPoint& C, float Densite)
	{
		TSharedPtr<FVCHerbeSemis, ESPMode::ThreadSafe> R = MakeShared<FVCHerbeSemis, ESPMode::ThreadSafe>();
		R->Case = C;
		const double X0 = C.X * COTE, Y0 = C.Y * COTE;
		const TSharedPtr<FVCHerbeBloc, ESPMode::ThreadSafe> B = BlocDe(P, X0 + 1, Y0 + 1);
		if (!B) return R;
		B->Charger();
		if (B->D.Num() == 0) return R;
		R->Centre = P.Monde(X0 + COTE / 2, Y0 + COTE / 2, B->Z(X0 + COTE / 2, Y0 + COTE / 2));
		const double Cap = P.Theta;

		for (int32 k = 0; k < P.Tapis.Num(); ++k)
		{
			const FVCHerbeTapis& T = P.Tapis[k];
			const double Pas = 1.0 / FMath::Sqrt(FMath::Max(0.001, double(T.Densite) * Densite));
			const int32 Nb = FMath::CeilToInt(COTE / Pas);
			const double Q = COTE / Nb;
			TArray<FVCHerbeLot> Lots;
			Lots.SetNum(T.Pres.Num());
			for (int32 v = 0; v < Lots.Num(); ++v) { Lots[v].Tapis = k; Lots[v].Variante = v; }
			for (int32 j = 0; j < Nb; ++j) for (int32 i = 0; i < Nb; ++i)
			{
				uint32 G = Melange(uint32(C.X * Nb + i) * 73856093U ^ uint32(C.Y * Nb + j) * 19349663U ^ uint32(k + 1) * 83492791U);
				double X = X0 + (i + Tire(G)) * Q, Y = Y0 + (j + Tire(G)) * Q;
				if (T.Rang > 0.f)
				{
					// rangs de M_SocleSol (unreal/scripts/socle.py) : droites du monde, tous les Rang m ; parcelles de 110 x 190 m, un passage de 4 m entre elles
					const FVector W0 = P.Monde(X, Y, 0) / 100.0;
					const double Cr = FMath::Cos(RANG), Sr = FMath::Sin(RANG), A = W0.X * Cr + W0.Y * Sr, B1 = -W0.X * Sr + W0.Y * Cr;
					const double Pa = A / 110.0, Pb = B1 / 190.0;
					if (FMath::Abs(FMath::Frac(Pa) - 0.5) * 110.0 > 53.0 || FMath::Abs(FMath::Frac(Pb) - 0.5) * 190.0 > 93.0) continue;
					uint32 Gp = Melange(uint32(FMath::FloorToInt(Pa)) * 2654435761U ^ uint32(FMath::FloorToInt(Pb)) * 1597334677U);
					const float Part = Tire(Gp);
					if (Part < T.Part0 || Part >= T.Part1) continue;
					const double D = (FMath::RoundToDouble(A / T.Rang) - A / T.Rang) * T.Rang;
					const FVector2D V = P.Carte(FVector((W0.X + D * Cr) * 100.0, (W0.Y + D * Sr) * 100.0, 0));
					X = V.X; Y = V.Y;
				}
				const float W = B->Poids(T.Couche, X, Y);
				if (W < 0.03f) { continue; }
				// le milieu, lu à quelques mètres près : les frontières se mêlent
				const double Mx = FMath::Clamp(X + (Tire(G) - 0.5) * 24, B->X, B->X + P.Taille), My = FMath::Clamp(Y + (Tire(G) - 0.5) * 24, B->Y, B->Y + P.Taille);
				const int32 M = B->Octet(3, FMath::Clamp(FMath::RoundToInt((Mx - B->X) / B->Pas), 0, B->N - 1), FMath::Clamp(FMath::RoundToInt((My - B->Y) / B->Pas), 0, B->N - 1));
				if (!P.Milieux.IsValidIndex(M) || !P.Milieux[M].Contains(k)) continue;
				const float D1 = 17.3f * k;
				const float Bruit = FMath::PerlinNoise2D(FVector2D(X / 23.0 + D1, Y / 23.0)) + 0.6f * FMath::PerlinNoise2D(FVector2D(X / 6.1, Y / 6.1 + D1));
				const float Plaque = FMath::Lerp(1.f, Lisse(0.05f, 0.45f, Bruit), T.Taches);
				if (Tire(G) > W * Plaque) continue;
				const double Zs = B->Z(X, Y), E = 0.8;
				const double Px = (B->Z(FMath::Min(X + E, B->X + P.Taille), Y) - B->Z(FMath::Max(X - E, B->X), Y)) / (2 * E);
				const double Py = (B->Z(X, FMath::Min(Y + E, B->Y + P.Taille)) - B->Z(X, FMath::Max(Y - E, B->Y))) / (2 * E);
				// pente de la carte -> monde (rotation -theta, puis y retourné)
				const double Cs = FMath::Cos(-Cap), Sn = FMath::Sin(-Cap);
				const FVector Nm = FVector(-(Cs * Px - Sn * Py), (Sn * Px + Cs * Py), 1.0).GetSafeNormal();
				const float Couche = T.Couche == 1 && T.Loin.Num() == 0 ? 1.f : 0.6f;          // les feuilles mortes épousent la pente, l'herbe se redresse
				const FQuat Rot = FQuat::FindBetweenNormals(FVector::UpVector, FMath::Lerp(FVector::UpVector, Nm, Couche).GetSafeNormal()) * FQuat(FVector::UpVector, T.Rang > 0.f ? RANG + (Tire(G) > 0.5f ? UE_PI : 0.f) : Tire(G) * TWO_PI);
				const float Ech = FMath::Lerp(T.Emin, T.Emax, Tire(G)) * FMath::Lerp(0.75f, 1.1f, FMath::Clamp(0.5f + 0.8f * Bruit, 0.f, 1.f));
				const int32 V = FMath::Min(int32(Tire(G) * Lots.Num()), Lots.Num() - 1);
				Lots[V].T.Emplace(Rot, P.Monde(X, Y, Zs - 0.02) - R->Centre, FVector(Ech));
			}
			for (FVCHerbeLot& L : Lots) if (L.T.Num()) R->Lots.Add(MoveTemp(L));
		}
		return R;
	}
}

AVCHerbePorteur::AVCHerbePorteur()
{
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Racine"));
	RootComponent->SetMobility(EComponentMobility::Movable);
}

void FVCHerbeBloc::Charger()
{
	FScopeLock L(&Verrou);
	if (bLu) return;
	bLu = true;
	TArray<uint8> Z;
	TArray<uint8> Clair;
	Clair.SetNumUninitialized(6 * N * N);
	if (FFileHelper::LoadFileToArray(Z, *Fichier) && FCompression::UncompressMemory(NAME_Zlib, Clair.GetData(), Clair.Num(), Z.GetData(), Z.Num())) D = MoveTemp(Clair);
	else { UE_LOG(LogVCHerbe, Warning, TEXT("illisible : %s"), *Fichier); }
}

double FVCHerbeBloc::Haut(int32 I, int32 J) const
{
	const int32 K = 2 * (J * N + I);
	return (Bas + (int32(D[K]) | (int32(D[K + 1]) << 8))) / 100.0;
}

double FVCHerbeBloc::Z(double PX, double PY) const
{
	const double U = FMath::Clamp((PX - X) / Pas, 0.0, N - 1.0001), V = FMath::Clamp((PY - Y) / Pas, 0.0, N - 1.0001);
	const int32 I = int32(U), J = int32(V);
	const double A = U - I, B = V - J;
	const double H00 = Haut(I, J), H10 = Haut(I + 1, J), H01 = Haut(I, J + 1), H11 = Haut(I + 1, J + 1);
	return A >= B ? H00 + A * (H10 - H00) + B * (H11 - H10) : H00 + A * (H11 - H01) + B * (H01 - H00);
}

float FVCHerbeBloc::Poids(int32 Couche, double PX, double PY) const
{
	const double U = FMath::Clamp((PX - X) / Pas, 0.0, N - 1.0001), V = FMath::Clamp((PY - Y) / Pas, 0.0, N - 1.0001);
	const int32 I = int32(U), J = int32(V);
	return FMath::BiLerp(float(Octet(Couche, I, J)), float(Octet(Couche, I + 1, J)), float(Octet(Couche, I, J + 1)), float(Octet(Couche, I + 1, J + 1)), float(U - I), float(V - J)) / 255.f;
}

FVector FVCHerbePlan::Monde(double X, double Y, double Z) const
{
	const double C = FMath::Cos(-Theta), S = FMath::Sin(-Theta), Dx = X - CarteX, Dy = Y - CarteY;
	return FVector(100.0 * (VilleX + C * Dx - S * Dy), -100.0 * (VilleY + S * Dx + C * Dy), 100.0 * Z);
}

FVector2D FVCHerbePlan::Carte(const FVector& P) const
{
	const double C = FMath::Cos(Theta), S = FMath::Sin(Theta), Du = P.X / 100.0 - VilleX, Dv = -P.Y / 100.0 - VilleY;
	return FVector2D(CarteX + C * Du - S * Dv, CarteY + S * Du + C * Dv);
}

bool UVCHerbeSousSysteme::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* W = Cast<UWorld>(Outer);
	return Super::ShouldCreateSubsystem(Outer) && W && (W->WorldType == EWorldType::Game || W->WorldType == EWorldType::PIE) && W->GetName().Contains(TEXT("L_Monde"));
}

void UVCHerbeSousSysteme::OnWorldBeginPlay(UWorld& W)
{
	Super::OnWorldBeginPlay(W);
	Semis = MakeShared<TQueue<TSharedPtr<FVCHerbeSemis, ESPMode::ThreadSafe>, EQueueMode::Mpsc>, ESPMode::ThreadSafe>();
	if (LirePlan()) { UE_LOG(LogVCHerbe, Display, TEXT("herbe : %d blocs, %d tapis"), Plan->Blocs.Num(), Plan->Tapis.Num()); }
	else { UE_LOG(LogVCHerbe, Warning, TEXT("pas d'herbe : lancer python tools/herbe_monde.py")); }
}

bool UVCHerbeSousSysteme::LirePlan()
{
	const FString Dossier = FPaths::ProjectDir() / TEXT("Data/monde/herbe");
	FString S; TSharedPtr<FJsonObject> O;
	if (!FFileHelper::LoadFileToString(S, *(Dossier / TEXT("herbe.json"))) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(S), O) || !O.IsValid()) return false;
	TSharedPtr<FVCHerbePlan, ESPMode::ThreadSafe> P = MakeShared<FVCHerbePlan, ESPMode::ThreadSafe>();
	const TSharedPtr<FJsonObject> R = O->GetObjectField(TEXT("repere"));
	P->Theta = R->GetNumberField(TEXT("theta"));
	P->CarteX = R->GetArrayField(TEXT("c_carte"))[0]->AsNumber(); P->CarteY = R->GetArrayField(TEXT("c_carte"))[1]->AsNumber();
	P->VilleX = R->GetArrayField(TEXT("c_ville"))[0]->AsNumber(); P->VilleY = R->GetArrayField(TEXT("c_ville"))[1]->AsNumber();
	P->Taille = O->GetNumberField(TEXT("taille"));
	P->Pres = O->GetNumberField(TEXT("pres_m")); P->Loin = O->GetNumberField(TEXT("loin_m")); P->Ombre = O->GetNumberField(TEXT("ombre_m"));
	TMap<FString, int32> Rang;
	for (const auto& E : O->GetObjectField(TEXT("tapis"))->Values)
	{
		const TSharedPtr<FJsonObject> Q = E.Value->AsObject();
		FVCHerbeTapis T;
		for (const TSharedPtr<FJsonValue>& V : Q->GetArrayField(TEXT("pres"))) T.Pres.Add(V->AsString());
		for (const TSharedPtr<FJsonValue>& V : Q->GetArrayField(TEXT("loin"))) T.Loin.Add(V->AsString());
		T.Couche = Q->GetStringField(TEXT("sur")) == TEXT("litiere") ? 1 : Q->GetStringField(TEXT("sur")) == TEXT("culture") ? 2 : 0;
		double Rm = 0.0; const TArray<TSharedPtr<FJsonValue>>* Pc;
		if (Q->TryGetNumberField(TEXT("rang_m"), Rm)) T.Rang = float(Rm);
		if (Q->TryGetArrayField(TEXT("parcelles"), Pc) && Pc->Num() == 2) { T.Part0 = float((*Pc)[0]->AsNumber()); T.Part1 = float((*Pc)[1]->AsNumber()); }
		T.Densite = float(Q->GetNumberField(TEXT("densite"))); T.Taches = float(Q->GetNumberField(TEXT("taches")));
		T.Emin = float(Q->GetArrayField(TEXT("echelle"))[0]->AsNumber()); T.Emax = float(Q->GetArrayField(TEXT("echelle"))[1]->AsNumber());
		const TSharedPtr<FJsonObject>* M;
		if (Q->TryGetObjectField(TEXT("matiere"), M))
		{
			const TArray<TSharedPtr<FJsonValue>>& C = (*M)->GetArrayField(TEXT("teinte"));
			T.bMatiere = true;
			T.Teinte = FLinearColor(float(C[0]->AsNumber()), float(C[1]->AsNumber()), float(C[2]->AsNumber()));
			T.Clair = float((*M)->GetNumberField(TEXT("clair"))); T.Saturation = float((*M)->GetNumberField(TEXT("saturation")));
		}
		Rang.Add(FString(E.Key), P->Tapis.Add(T));
	}
	for (const TSharedPtr<FJsonValue>& L : O->GetArrayField(TEXT("milieux")))
	{
		TArray<int32>& M = P->Milieux.AddDefaulted_GetRef();
		for (const TSharedPtr<FJsonValue>& V : L->AsArray()) if (const int32* K = Rang.Find(V->AsString())) M.Add(*K);
	}
	for (const auto& E : O->GetObjectField(TEXT("blocs"))->Values)
	{
		const TSharedPtr<FJsonObject> Q = E.Value->AsObject();
		TSharedPtr<FVCHerbeBloc, ESPMode::ThreadSafe> B = MakeShared<FVCHerbeBloc, ESPMode::ThreadSafe>();
		B->Fichier = Dossier / (FString(E.Key) + TEXT(".bin"));
		B->X = Q->GetNumberField(TEXT("x")); B->Y = Q->GetNumberField(TEXT("y")); B->Pas = Q->GetNumberField(TEXT("pas"));
		B->Bas = int32(Q->GetNumberField(TEXT("bas"))); B->N = int32(Q->GetNumberField(TEXT("n")));
		P->Blocs.Add(FIntPoint(FMath::FloorToInt((B->X + 1) / P->Taille), FMath::FloorToInt((B->Y + 1) / P->Taille)), B);
	}
	Plan = P;
	return P->Blocs.Num() > 0;
}

UStaticMesh* UVCHerbeSousSysteme::Maille(const FString& Chemin)
{
	if (const TObjectPtr<UStaticMesh>* M = Mailles.Find(Chemin)) return *M;
	UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, *Chemin);
	if (!M) UE_LOG(LogVCHerbe, Warning, TEXT("maillage absent : %s"), *Chemin);
	Mailles.Add(Chemin, M);
	return M;
}

UInstancedStaticMeshComponent* UVCHerbeSousSysteme::Copies(const FVCHerbeCase& C, const FVCHerbeLot& L, const TArray<FTransform>& T, bool bLoin, double Debut, double Fin, bool bOmbre)
{
	const FVCHerbeTapis& Ta = Plan->Tapis[L.Tapis];
	UStaticMesh* M = Maille(bLoin ? Ta.Loin[L.Variante % Ta.Loin.Num()] : Ta.Pres[L.Variante]);
	if (!M || T.Num() == 0) return nullptr;
	UInstancedStaticMeshComponent* I = NewObject<UInstancedStaticMeshComponent>(Porteur, NAME_None, RF_Transient);
	I->SetMobility(EComponentMobility::Movable);
	I->SetStaticMesh(M);
	if (Ta.bMatiere)
		for (int32 s = 0; s < M->GetStaticMaterials().Num(); ++s)
		{
			UMaterialInterface* Mi = M->GetMaterial(s);
			if (!Mi || !Mi->GetName().StartsWith(TEXT("MI_UE_vegetal"))) continue;
			TObjectPtr<UMaterialInstanceDynamic>& D = Matieres.FindOrAdd(FString::Printf(TEXT("%d"), L.Tapis));
			if (!D)
			{
				D = UMaterialInstanceDynamic::Create(Mi, this);
				D->SetVectorParameterValue(TEXT("Teinte"), Ta.Teinte);
				D->SetScalarParameterValue(TEXT("Clair"), Ta.Clair);
				D->SetScalarParameterValue(TEXT("Saturation"), Ta.Saturation);
			}
			I->SetMaterial(s, D);
		}
	I->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	I->SetGenerateOverlapEvents(false);
	I->SetCanEverAffectNavigation(false);
	I->SetCastShadow(bOmbre);
	I->bAffectDistanceFieldLighting = false;
	I->bAffectDynamicIndirectLighting = false;
	I->bVisibleInRayTracing = false;
	I->bEvaluateWorldPositionOffset = !bLoin;
	I->WorldPositionOffsetDisableDistance = 4000;
	I->ShadowCacheInvalidationBehavior = EShadowCacheInvalidationBehavior::Static;
	I->InstanceMinDrawDistance = int32(Debut * 100);
	I->SetCullDistances(int32(Fin * 100), int32(Fin * 100));
	I->SetupAttachment(Porteur->GetRootComponent());
	I->SetRelativeLocation(C.Centre);
	I->AddInstances(T, false, false);
	I->RegisterComponent();
	return I;
}

void UVCHerbeSousSysteme::Oter(TArray<TWeakObjectPtr<UInstancedStaticMeshComponent>>& L)
{
	for (const TWeakObjectPtr<UInstancedStaticMeshComponent>& C : L) if (C.IsValid()) C->DestroyComponent();
	L.Reset();
}

void UVCHerbeSousSysteme::Vider()
{
	for (auto& E : Cases) { Oter(E.Value.CPres); Oter(E.Value.CLoin); }
	Cases.Reset();
}

void UVCHerbeSousSysteme::Deinitialize()
{
	Cases.Reset();
	Super::Deinitialize();
}

void UVCHerbeSousSysteme::Tick(float Dt)
{
	Super::Tick(Dt);
	UWorld* W = GetWorld();
	if (!W || !Plan || !Semis) return;

	// semis finis ; ceux dont la case n'est plus attendue sont oubliés
	TSharedPtr<FVCHerbeSemis, ESPMode::ThreadSafe> S;
	while (Semis->Dequeue(S))
	{
		--EnCours;
		if (FVCHerbeCase* C = Cases.Find(S->Case)) if (!C->bPrete) { C->bPrete = true; C->Centre = S->Centre; C->Lots = MoveTemp(S->Lots); }
	}

	const float D = FMath::Clamp(CVarDensite.GetValueOnGameThread(), 0.05f, 2.f);
	const APlayerController* J = W->GetFirstPlayerController();
	if (CVarHerbe.GetValueOnGameThread() == 0 || !J || !J->PlayerCameraManager) { if (Cases.Num()) Vider(); return; }
	if (!FMath::IsNearlyEqual(D, Densite)) { if (EnCours > 0) return; Densite = D; Vider(); }
	if (!Porteur)
	{
		FActorSpawnParameters A; A.ObjectFlags |= RF_Transient;
		Porteur = W->SpawnActor<AVCHerbePorteur>(A);
		if (!Porteur) return;
	}

	const FVector Oeil = J->PlayerCameraManager->GetCameraLocation();
	const FVector2D P = Plan->Carte(Oeil);
	const double Portee = Plan->Loin + 15;
	const TSharedPtr<FVCHerbeBloc, ESPMode::ThreadSafe> Ici = BlocDe(*Plan, P.X, P.Y);
	const bool bHaut = Ici && Ici->bLu && Ici->D.Num() && Oeil.Z / 100.0 - Ici->Z(P.X, P.Y) > Plan->Loin;          // en survol, rien à voir

	for (auto It = Cases.CreateIterator(); It; ++It)
		if (bHaut || Distance(P, It.Key()) > Portee + 40) { Oter(It.Value().CPres); Oter(It.Value().CLoin); It.RemoveCurrent(); }
	if (bHaut) return;

	// cases manquantes, la plus proche d'abord
	const int32 R = FMath::CeilToInt(Portee / COTE), Ci = FMath::FloorToInt(P.X / COTE), Cj = FMath::FloorToInt(P.Y / COTE);
	TArray<TPair<double, FIntPoint>> Manque;
	for (int32 j = -R; j <= R; ++j) for (int32 i = -R; i <= R; ++i)
	{
		const FIntPoint C(Ci + i, Cj + j);
		const double Dc = Distance(P, C);
		if (Dc <= Portee && !Cases.Contains(C) && BlocDe(*Plan, C.X * COTE + 1, C.Y * COTE + 1)) Manque.Emplace(Dc, C);
	}
	Manque.Sort([](const TPair<double, FIntPoint>& A, const TPair<double, FIntPoint>& B) { return A.Key < B.Key; });
	for (const TPair<double, FIntPoint>& M : Manque)
	{
		if (EnCours >= 6) break;
		Cases.Add(M.Value);
		++EnCours;
		Async(EAsyncExecution::ThreadPool, [Pl = Plan, F = Semis, C = M.Value, De = Densite]() { F->Enqueue(Semer(*Pl, C, De)); });
	}

	// pose : quelques composants par image
	int32 Reste = Manque.Num() > 12 ? 24 : 8;
	for (auto& E : Cases)
	{
		FVCHerbeCase& C = E.Value;
		if (!C.bPrete) continue;
		const double Dc = Distance(P, E.Key);
		if (C.CLoin.Num() == 0 && C.Lots.Num() && Reste > 0)
		{
			for (const FVCHerbeLot& L : C.Lots)
			{
				if (Plan->Tapis[L.Tapis].Loin.Num() == 0) continue;
				TArray<FTransform> A, B;          // la moitié des pieds s'arrête plus tôt : le tapis s'éclaircit au lieu de finir net
				for (int32 k = 0; k < L.T.Num(); ++k) (k % 2 ? A : B).Add(L.T[k]);
				C.CLoin.Add(Copies(C, L, A, true, Plan->Pres, Plan->Loin * 0.62, false));
				C.CLoin.Add(Copies(C, L, B, true, Plan->Pres, Plan->Loin, false));
				Reste -= 2;
			}
			if (C.CLoin.Num() == 0) C.CLoin.Add(nullptr);
		}
		if (!C.bPres && Dc < Plan->Pres + 12 && Reste > 0)
		{
			C.bPres = true;
			for (const FVCHerbeLot& L : C.Lots)
			{
				C.CPres.Add(Copies(C, L, L.T, false, 0, Plan->Ombre, true));
				C.CPres.Add(Copies(C, L, L.T, false, Plan->Ombre, Plan->Pres, false));
				Reste -= 2;
			}
		}
		else if (C.bPres && Dc > Plan->Pres + 30) { Oter(C.CPres); C.bPres = false; }
	}
}
