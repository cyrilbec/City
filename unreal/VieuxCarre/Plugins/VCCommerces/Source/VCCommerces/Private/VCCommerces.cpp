#include "VCCommerces.h"

#include "Animation/AnimSequenceBase.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/StreamableManager.h"
#include "Engine/TextureLightProfile.h"
#include "Engine/AssetManager.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "UObject/UObjectIterator.h"

IMPLEMENT_MODULE(FDefaultModuleImpl, VCCommerces)
DEFINE_LOG_CATEGORY_STATIC(LogVCCommerces, Log, All);

static TAutoConsoleVariable<int32> CVarMax(TEXT("vc.commerces.max"), 2, TEXT("Intérieurs présents à la fois (0 : aucun)"));
static TAutoConsoleVariable<float> CVarRayon(TEXT("vc.commerces.rayon"), 1500.f, TEXT("Distance d'apparition d'un intérieur, en cm ; il part à 1,5 fois cette distance"));

static FAutoConsoleCommandWithWorld CmdEtat(TEXT("vc.commerces.etat"), TEXT("Intérieurs présents"), FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* W)
	{ if (const UVCCommercesSousSysteme* S = W ? W->GetSubsystem<UVCCommercesSousSysteme>() : nullptr) S->Etat(); }));
static FAutoConsoleCommandWithWorld CmdEssai(TEXT("vc.commerces.essai"), TEXT("Une capsule de la taille du joueur franchit-elle les portes des intérieurs présents ?"), FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* W)
	{ if (UVCCommercesSousSysteme* S = W ? W->GetSubsystem<UVCCommercesSousSysteme>() : nullptr) S->Essai(); }));

bool UVCCommercesSousSysteme::ShouldCreateSubsystem(UObject* Outer) const
{
	return Super::ShouldCreateSubsystem(Outer) && !GetNameSafe(Outer).Contains(TEXT("L_Bayou")) && !GetNameSafe(Outer).Contains(TEXT("L_GardenDistrict")) && !GetNameSafe(Outer).Contains(TEXT("L_RouteFleuve")) && !GetNameSafe(Outer).Contains(TEXT("L_P2"));          // le bayou a sa propre vie (VCBayou)
}

bool UVCCommercesSousSysteme::DoesSupportWorldType(const EWorldType::Type T) const { return T == EWorldType::Game || T == EWorldType::PIE; }
TStatId UVCCommercesSousSysteme::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UVCCommercesSousSysteme, STATGROUP_Tickables); }

bool UVCCommercesSousSysteme::Lire()
{
	FString Texte;
	TSharedPtr<FJsonObject> R;
	const FString F = FPaths::Combine(FPaths::ProjectDir(), TEXT("Data"), TEXT("commerces.json"));
	if (!FFileHelper::LoadFileToString(Texte, *F) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Texte), R) || !R.IsValid()) return false;
	auto N = [](const TArray<TSharedPtr<FJsonValue>>& A, int32 I) { return A[I]->AsNumber(); };
	for (const TSharedPtr<FJsonValue>& X : R->GetArrayField(TEXT("salles")))
	{
		const TSharedPtr<FJsonObject> O = X->AsObject();
		FVCSalle& S = Salles.AddDefaulted_GetRef();
		S.Id = O->GetIntegerField(TEXT("id"));
		S.Genre = O->GetStringField(TEXT("genre"));
		const TArray<TSharedPtr<FJsonValue>>& Or = O->GetArrayField(TEXT("origine"));
		S.Repere = FTransform(FRotator(0, O->GetNumberField(TEXT("lacet")), 0), FVector(N(Or, 0), N(Or, 1), N(Or, 2)));
		const TArray<TSharedPtr<FJsonValue>>& Po = O->GetArrayField(TEXT("porte"));
		S.Porte = FVector(N(Po, 0), N(Po, 1), N(Po, 2));
		const TArray<TSharedPtr<FJsonValue>>& Ta = O->GetArrayField(TEXT("taille"));
		S.Taille = FVector(N(Ta, 0), N(Ta, 1), N(Ta, 2));
		S.Coque = FSoftObjectPath(O->GetStringField(TEXT("coque")));
		const TArray<TSharedPtr<FJsonValue>>& Ex = O->GetArrayField(TEXT("expo"));
		S.ExpoJour = N(Ex, 0);
		S.ExpoNuit = N(Ex, 1);
		S.Blancs = O->GetNumberField(TEXT("blancs"));
		for (const TSharedPtr<FJsonValue>& Y : O->GetArrayField(TEXT("objets")))
		{
			const TSharedPtr<FJsonObject> P = Y->AsObject();
			FVCObjets& B = S.Objets.AddDefaulted_GetRef();
			B.Maillage = FSoftObjectPath(P->GetStringField(TEXT("maillage")));
			B.bSolide = P->GetBoolField(TEXT("solide"));
			const TArray<TSharedPtr<FJsonValue>>* T = nullptr;
			if (P->TryGetArrayField(TEXT("teinte"), T)) for (const auto& V : *T) B.Teinte.Add(V->AsNumber());
			for (const TSharedPtr<FJsonValue>& C : P->GetArrayField(TEXT("copies")))
			{
				const TArray<TSharedPtr<FJsonValue>>& A = C->AsArray();
				B.Copies.Add(FTransform(FRotator(0, N(A, 3), 0), FVector(N(A, 0), N(A, 1), N(A, 2)), FVector(N(A, 4))));
			}
		}
		for (const TSharedPtr<FJsonValue>& Y : O->GetArrayField(TEXT("lampes")))
		{
			const TArray<TSharedPtr<FJsonValue>>& A = Y->AsArray();
			FVCLampe& P = S.Lampes.Add_GetRef({ FVector(N(A, 0), N(A, 1), N(A, 2)), (float)N(A, 3), (float)N(A, 4), (float)N(A, 5) });
			if (A.Num() > 7) { P.Profil = FSoftObjectPath(A[6]->AsString()); P.Source = N(A, 7); }
		}
		for (const TSharedPtr<FJsonValue>& Y : O->GetArrayField(TEXT("vantaux")))
		{
			const TSharedPtr<FJsonObject> P = Y->AsObject();
			S.Vantaux.Add({ P->GetStringField(TEXT("nom")), FSoftObjectPath(P->GetStringField(TEXT("maillage"))) });
		}
		for (const TSharedPtr<FJsonValue>& Y : O->GetArrayField(TEXT("remplace"))) S.Remplace.Add(FVector2D(N(Y->AsArray(), 0), N(Y->AsArray(), 1)));
		const TArray<TSharedPtr<FJsonValue>>* L = nullptr;
		if (O->TryGetArrayField(TEXT("gens"), L)) for (const TSharedPtr<FJsonValue>& Y : *L)
		{
			const TSharedPtr<FJsonObject> P = Y->AsObject();
			FVCGens& G = S.Gens.AddDefaulted_GetRef();
			G.Maillage = FSoftObjectPath(P->GetStringField(TEXT("maillage")));
			G.Anim = FSoftObjectPath(P->GetStringField(TEXT("anim")));
			const TArray<TSharedPtr<FJsonValue>>& A = P->GetArrayField(TEXT("pose"));
			G.Pose = FTransform(FRotator(0, N(A, 3), 0), FVector(N(A, 0), N(A, 1), N(A, 2)), FVector(P->GetNumberField(TEXT("echelle"))));
			const TArray<TSharedPtr<FJsonValue>>& T = P->GetArrayField(TEXT("teint"));
			G.Teint = FLinearColor(N(T, 0), N(T, 1), N(T, 2));
			G.Debut = P->GetNumberField(TEXT("debut"));
			G.bAssis = P->GetBoolField(TEXT("assis"));
			const TSharedPtr<FJsonObject>* B = nullptr;
			if (P->TryGetObjectField(TEXT("objet"), B))          // tenu dans la main droite (Data/clips_vie.json)
			{
				G.Objet = FSoftObjectPath((*B)->GetStringField(TEXT("maillage")));
				const TArray<TSharedPtr<FJsonValue>>& D = (*B)->GetArrayField(TEXT("decalage"));
				const TArray<TSharedPtr<FJsonValue>>& Q = (*B)->GetArrayField(TEXT("rotation"));
				G.Decalage = FVector(N(D, 0), N(D, 1), N(D, 2));
				G.Rotation = FRotator(N(Q, 1), N(Q, 2), N(Q, 0));
			}
		}
		if (O->TryGetArrayField(TEXT("sieges"), L)) for (const TSharedPtr<FJsonValue>& Y : *L)
		{
			const TArray<TSharedPtr<FJsonValue>>& A = Y->AsArray();
			S.Sieges.Add({ FVector(N(A, 0), N(A, 1), N(A, 2)), FVector2D(N(A, 3), N(A, 4)) });
		}
		if (O->TryGetArrayField(TEXT("interrupteurs"), L)) for (const TSharedPtr<FJsonValue>& Y : *L)
		{
			const TSharedPtr<FJsonObject> P = Y->AsObject();
			FVCInterrupteur& I = S.Interrupteurs.AddDefaulted_GetRef();
			I.Maillage = FSoftObjectPath(P->GetStringField(TEXT("maillage")));
			const TArray<TSharedPtr<FJsonValue>>& A = P->GetArrayField(TEXT("pos"));
			I.Pos = FVector(N(A, 0), N(A, 1), N(A, 2));
			for (const TSharedPtr<FJsonValue>& K : P->GetArrayField(TEXT("lampes"))) I.Lampes.Add((int32)K->AsNumber());
		}
	}
	return Salles.Num() > 0;
}

void UVCCommercesSousSysteme::OnWorldBeginPlay(UWorld& W)
{
	Super::OnWorldBeginPlay(W);
	if (!Lire()) return;
	Ville = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Ville/Materiaux/MPC_Ville.MPC_Ville"));
	UE_LOG(LogVCCommerces, Display, TEXT("%d intérieurs connus"), Salles.Num());
}

void UVCCommercesSousSysteme::Deinitialize()
{
	Salles.Empty();
	Super::Deinitialize();
}

double UVCCommercesSousSysteme::Distance(const FVCSalle& S, const FVector& P) const
{
	const FVector L = S.Repere.InverseTransformPosition(P);          // x : 0..largeur, y : 0..-profondeur
	const double Dx = FMath::Max3(-L.X, L.X - S.Taille.X, 0.0), Dy = FMath::Max3(L.Y, -S.Taille.Y - L.Y, 0.0), Dz = FMath::Max(0.0, FMath::Abs(L.Z) - 400.0);
	// vue de derrière ou de côté, une salle ne montre rien : les rues parallèles ne doivent pas prendre la place de celle qu'on longe
	const double Dos = Dy > 0.0 && L.Y < 0.0 ? 2000.0 : (Dx > 0.0 && L.Y < 0.0 ? 400.0 : 0.0);
	return FMath::Sqrt(Dx * Dx + Dy * Dy + Dz * Dz) + Dos;
}

void UVCCommercesSousSysteme::Tick(float Dt)
{
	if (!Salles.Num()) return;
	const APlayerCameraManager* C = UGameplayStatics::GetPlayerCameraManager(this, 0);
	if (!C) return;
	UWorld* W = GetWorld();
	for (FVCSalle& S : Salles)
	{
		if (S.Etat == 1 && S.Poignee.IsValid() && S.Poignee->HasLoadCompleted()) { S.Etat = 2; S.Etape = 0; }
		if (S.Etat == 2 && Poser(S))
		{
			S.Etat = 3;
			UE_LOG(LogVCCommerces, Display, TEXT("intérieur %d (%s) présent en %.2f s, %d baies masquées"), S.Id, *S.Genre, W->GetRealTimeSeconds() - S.Debut, S.Masquees.Num());
		}
	}
	if (W->GetRealTimeSeconds() < Prochain) return;
	Prochain = W->GetRealTimeSeconds() + 0.2;

	if (UMaterialParameterCollectionInstance* I = Ville ? W->GetParameterCollectionInstance(Ville) : nullptr) I->GetScalarParameterValue(TEXT("Nuit"), Nuit);
	const bool bLumiere = !FMath::IsNearlyEqual(Nuit, NuitPosee, 0.01f);
	if (bLumiere) NuitPosee = Nuit;

	const FVector Cam = C->GetCameraLocation();
	const double Rayon = CVarRayon.GetValueOnGameThread();
	const int32 Max = CVarMax.GetValueOnGameThread();
	TArray<TPair<double, int32>> Ordre;
	for (int32 i = 0; i < Salles.Num(); ++i)
	{
		const double D = Distance(Salles[i], Cam);
		// un intérieur déjà là garde sa place face à un voisin à peine plus proche ; dedans, il passe toujours en premier
		if (D < (Salles[i].Etat ? 1.5 * Rayon : Rayon)) Ordre.Add({ D - (Salles[i].Etat ? 300.0 : 0.0), i });
	}
	Ordre.Sort([](const TPair<double, int32>& A, const TPair<double, int32>& B) { return A.Key < B.Key; });
	TSet<int32> Voulus;
	for (int32 k = 0; k < FMath::Min(Max, Ordre.Num()); ++k) Voulus.Add(Ordre[k].Value);
	for (int32 i = 0; i < Salles.Num(); ++i)
	{
		FVCSalle& S = Salles[i];
		if (S.Etat && !Voulus.Contains(i)) Oter(S);
		else if (S.Etat == 3)
		{
			if (bLumiere) Eclairer(S);
			const double T = W->GetRealTimeSeconds();
			if (T >= S.ProchainMasque && (S.BaiesVues < S.Remplace.Num() || S.Masquees.ContainsByPredicate([](const FVCSalle::FMasquee& M) { return !M.C.IsValid(); })))
			{
				const int32 Avant = S.BaiesVues;
				Masquer(S);
				S.ProchainMasque = T + 1.0;
				if (S.BaiesVues != Avant) UE_LOG(LogVCCommerces, Display, TEXT("intérieur %d : devanture masquée après coup, %d baies sur %d"), S.Id, S.BaiesVues, S.Remplace.Num());
			}
		}
	}
	for (int32 i : Voulus) if (!Salles[i].Etat) { Demander(Salles[i]); break; }          // un à la fois
}

void UVCCommercesSousSysteme::Demander(FVCSalle& S)
{
	TArray<FSoftObjectPath> L = { S.Coque };
	for (const FVCObjets& B : S.Objets) L.AddUnique(B.Maillage);
	for (const FVCVantailCom& V : S.Vantaux) L.AddUnique(V.Maillage);
	for (const FVCLampe& P : S.Lampes) if (P.Profil.IsValid()) L.AddUnique(P.Profil);
	for (const FVCGens& G : S.Gens) { L.AddUnique(G.Maillage); L.AddUnique(G.Anim); if (G.Objet.IsValid()) L.AddUnique(G.Objet); }
	if (S.Gens.Num()) L.Add(FSoftObjectPath(TEXT("/Game/Foule/BP_Figurant.BP_Figurant_C")));
	S.Etat = 1;
	S.Debut = GetWorld()->GetRealTimeSeconds();
	S.Poignee = UAssetManager::GetStreamableManager().RequestAsyncLoad(L);
	if (!S.Poignee.IsValid()) { S.Etat = 0; UE_LOG(LogVCCommerces, Warning, TEXT("intérieur %d : chargement refusé"), S.Id); }
}

/** Une étape par image ; rend vrai quand tout est posé. La devanture de la ville n'est masquée qu'à la fin, quand la salle est complète. */
bool UVCCommercesSousSysteme::Poser(FVCSalle& S)
{
	UWorld* W = GetWorld();
	const int32 E = S.Etape++;
	FActorSpawnParameters P;
	P.ObjectFlags |= RF_Transient;
	P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	if (E == 0)
	{
		AActor* A = W->SpawnActor<AActor>(AActor::StaticClass(), S.Repere, P);
		USceneComponent* R = NewObject<USceneComponent>(A, TEXT("Racine"));
		A->SetRootComponent(R);
		R->RegisterComponent();
		A->SetActorTransform(S.Repere);
		S.Acteurs.Add(A);
		S.Rang = 0;
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(A, TEXT("Coque"));
		C->SetStaticMesh(Cast<UStaticMesh>(S.Coque.ResolveObject()));
		C->SetCollisionProfileName(TEXT("BlockAll"));
		C->SetupAttachment(R);
		C->SetVisibility(false);
		C->RegisterComponent();
		return false;
	}
	AActor* A = S.Acteurs[0].Get();
	if (!A) { Oter(S); return false; }
	auto Attache = [A](USceneComponent* C) { C->SetupAttachment(A->GetRootComponent()); C->RegisterComponent(); };
	constexpr int32 PAR_IMAGE = 3;
	const int32 Lots = FMath::DivideAndRoundUp(S.Objets.Num(), PAR_IMAGE);
	if (E <= Lots)
	{
		for (int32 k = (E - 1) * PAR_IMAGE; k < FMath::Min(E * PAR_IMAGE, S.Objets.Num()); ++k)
		{
			const FVCObjets& B = S.Objets[k];
			UStaticMesh* M = Cast<UStaticMesh>(B.Maillage.ResolveObject());
			if (!M) { UE_LOG(LogVCCommerces, Warning, TEXT("maillage absent : %s"), *B.Maillage.ToString()); continue; }
			UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(A);
			C->SetStaticMesh(M);
			C->SetNumCustomDataFloats(7);
			C->SetCollisionProfileName(B.bSolide ? TEXT("BlockAll") : TEXT("NoCollision"));
			C->SetCanEverAffectNavigation(false);
			C->SetVisibility(false);
			Attache(C);
			for (int32 j = 0; j < B.Copies.Num(); ++j)
			{
				const int32 I = C->AddInstance(B.Copies[j]);
				TArray<float> D = B.Teinte;
				D.SetNumZeroed(7);
				D[6] = FMath::Frac(0.37f + 0.618034f * S.Rang++ + 0.137f * S.Id);       // chaque tableau d'une salle a son image
				C->SetCustomData(I, D, j == B.Copies.Num() - 1);
			}
		}
		return false;
	}
	if (E == Lots + 1)
	{
		for (const FVCLampe& L : S.Lampes)
		{
			UPointLightComponent* C = NewObject<UPointLightComponent>(A);
			C->SetMobility(EComponentMobility::Movable);
			C->SetRelativeLocation(L.Pos);
			C->IntensityUnits = ELightUnits::Candelas;
			C->SetAttenuationRadius(L.Rayon);
			C->SetSourceRadius(L.Source);
			if (UTextureLightProfile* Ies = Cast<UTextureLightProfile>(L.Profil.ResolveObject())) { C->SetIESTexture(Ies); C->SetRelativeRotation(FRotator(-90, 0, 0)); }      // 0 degré du profil : vers le bas
			C->bUseTemperature = true;
			C->Temperature = L.Kelvin;
			C->SetVisibility(false);
			Attache(C);
			S.LampesPosees.Add(C);
		}
		UBoxComponent* B = NewObject<UBoxComponent>(A);
		B->SetBoxExtent(FVector(S.Taille.X / 2, S.Taille.Y / 2 - 15.0, S.Taille.Z / 2 + 20.0));
		B->SetRelativeLocation(FVector(S.Taille.X / 2, -S.Taille.Y / 2 - 15.0, S.Taille.Z / 2));
		B->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Attache(B);
		UPostProcessComponent* Q = NewObject<UPostProcessComponent>(A);
		Q->bUnbound = false;
		Q->Priority = 2.f;
		Q->BlendRadius = 120.f;
		Q->Settings.bOverride_AutoExposureMethod = Q->Settings.bOverride_AutoExposureBias = Q->Settings.bOverride_WhiteTemp = true;
		Q->Settings.AutoExposureMethod = AEM_Manual;
		Q->Settings.WhiteTemp = S.Blancs;
		Q->SetupAttachment(B);
		Q->RegisterComponent();
		S.Post = Q;
		Eclairer(S);
		return false;
	}
	if (E - Lots - 2 < S.Gens.Num())                                 // une personne par image
	{
		const FVCGens& G = S.Gens[E - Lots - 2];
		if (UClass* K = Cast<UClass>(FSoftObjectPath(TEXT("/Game/Foule/BP_Figurant.BP_Figurant_C")).ResolveObject()))
		{
			UAnimSequenceBase* An = Cast<UAnimSequenceBase>(G.Anim.ResolveObject());
			const FTransform T = G.Pose * S.Repere;
			AActor* V = W->SpawnActorDeferred<AActor>(K, T, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
			V->SetFlags(RF_Transient);
			auto Pose = [K, V](const TCHAR* Nom, double X) { if (const FDoubleProperty* D = FindFProperty<FDoubleProperty>(K, Nom)) D->SetPropertyValue_InContainer(V, X); };
			for (const TCHAR* Nom : { TEXT("HautR"), TEXT("HautG"), TEXT("HautB"), TEXT("BasR"), TEXT("BasG"), TEXT("BasB") }) Pose(Nom, 1.0);
			Pose(TEXT("TeintR"), G.Teint.R);
			Pose(TEXT("TeintG"), G.Teint.G);
			Pose(TEXT("TeintB"), G.Teint.B);
			if (const FObjectProperty* O = FindFProperty<FObjectProperty>(K, TEXT("Anim"))) O->SetObjectPropertyValue_InContainer(V, An);
			if (G.bAssis) V->Tags.Add(TEXT("vc_activite=table"));       // VCInteractions : siège pris
			V->FinishSpawning(T);
			V->SetActorHiddenInGame(true);
			if (USkeletalMeshComponent* M = V->FindComponentByClass<USkeletalMeshComponent>())
			{
				M->SetSkeletalMeshAsset(Cast<USkeletalMesh>(G.Maillage.ResolveObject()));
				if (An) { M->PlayAnimation(An, true); M->SetPosition(G.Debut * An->GetPlayLength(), false); }
				if (UStaticMesh* Ob = Cast<UStaticMesh>(G.Objet.ResolveObject()))
				{
					// l'os porte l'échelle 100 de la racine : décalage (cm vrais) divisé par 100, échelle absolue (comme FVCScenes::Attache)
					UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(V);
					C->SetMobility(EComponentMobility::Movable);
					C->SetStaticMesh(Ob);
					C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
					C->SetUsingAbsoluteScale(true);
					FName Main(TEXT("Bip01 R Hand"));                 // tirets ou soulignés selon le squelette
					for (const TCHAR* Nom : { TEXT("Bip01-R-Hand"), TEXT("Bip01_R_Hand") }) if (M->GetBoneIndex(Main) == INDEX_NONE) Main = Nom;
					C->SetupAttachment(M, Main);
					C->SetRelativeLocationAndRotation(G.Decalage / 100.0, G.Rotation);
					C->SetRelativeScale3D(FVector((Ob->GetBounds().SphereRadius < 0.6f ? 100.0 : 1.0) * G.Pose.GetScale3D().X));
					C->RegisterComponent();
				}
			}
			S.Acteurs.Add(V);
		}
		return false;
	}
	for (int32 k = 0; k < S.Sieges.Num(); ++k)                       // lus par VCInteractions : sièges et lampes utilisables avec F
	{
		const FVector Lieu = S.Repere.TransformPosition(S.Sieges[k].Key);
		A->Tags.Add(FName(*FString::Printf(TEXT("vc_siege=%.1f,%.1f,%.1f,%.1f,%.1f"), Lieu.X, Lieu.Y, Lieu.Z, S.Sieges[k].Value.X + S.Repere.Rotator().Yaw, S.Sieges[k].Value.Y)));
	}
	for (int32 k = 0; k < S.Interrupteurs.Num(); ++k)
	{
		const FVector Lieu = S.Repere.TransformPosition(S.Interrupteurs[k].Pos);
		S.Interrupteurs[k].bEteint = false;
		A->Tags.Add(FName(*FString::Printf(TEXT("vc_lampe=%.1f,%.1f,%.1f,%d"), Lieu.X, Lieu.Y, Lieu.Z, S.Id * 100 + k)));
	}
	// dernière étape : vantaux, puis tout apparaît d'un coup à la place de la fausse devanture
	for (const FVCVantailCom& V : S.Vantaux)
	{
		AStaticMeshActor* D = W->SpawnActorDeferred<AStaticMeshActor>(AStaticMeshActor::StaticClass(), S.Repere, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
		D->SetFlags(RF_Transient);
		D->SetMobility(EComponentMobility::Movable);
		D->GetStaticMeshComponent()->SetStaticMesh(Cast<UStaticMesh>(V.Maillage.ResolveObject()));
		D->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
		D->Tags = { FName(TEXT("VC_porte")), FName(*(TEXT("vc_porte=") + V.Nom)) };       // VCInteractions la trouve, la place et l'ouvre (touche F)
		D->FinishSpawning(S.Repere);
		S.Acteurs.Add(D);
	}
	Masquer(S);
	TInlineComponentArray<USceneComponent*> L(A);
	for (USceneComponent* C : L) C->SetVisibility(true);
	for (const TWeakObjectPtr<AActor>& X : S.Acteurs) if (X.IsValid()) X->SetActorHiddenInGame(false);
	return true;
}

void UVCCommercesSousSysteme::Eclairer(FVCSalle& S)
{
	// le soir, la rue est très éclairée : les lampes montent pour que la salle se voie de dehors, l'exposition de la salle se ferme d'autant ou presque
	const float Expo = FMath::Lerp(S.ExpoJour, S.ExpoNuit, Nuit), K = FMath::Pow(2.f, S.ExpoJour - Expo + 0.6f * Nuit);
	if (S.Post.IsValid()) { S.Post->Settings.AutoExposureBias = Expo; S.Post->MarkRenderStateDirty(); }
	for (int32 i = 0; i < S.LampesPosees.Num(); ++i)
	{
		const bool bEteinte = S.Interrupteurs.ContainsByPredicate([i](const FVCInterrupteur& I) { return I.bEteint && I.Lampes.Contains(i); });
		if (ULightComponent* C = S.LampesPosees[i].Get()) C->SetIntensity(bEteinte ? 0.f : S.Lampes[i].Candelas * K);
	}
}

bool UVCCommercesSousSysteme::BasculerLampe(int32 Cle)
{
	FVCSalle* S = Salles.FindByPredicate([Cle](const FVCSalle& X) { return X.Id == Cle / 100; });
	if (!S || S->Etat != 3 || !S->Interrupteurs.IsValidIndex(Cle % 100) || !S->Acteurs.Num() || !S->Acteurs[0].IsValid()) return false;
	FVCInterrupteur& I = S->Interrupteurs[Cle % 100];
	I.bEteint = !I.bEteint;
	// l'abat-jour s'éteint aussi : le composant des copies les plus proches prend un matériau à lui ; deux lampes de chevet du même modèle vont ensemble
	TInlineComponentArray<UInstancedStaticMeshComponent*> L(S->Acteurs[0].Get());
	for (UInstancedStaticMeshComponent* C : L)
	{
		if (!C->GetStaticMesh() || FSoftObjectPath(C->GetStaticMesh()) != I.Maillage) continue;
		for (int32 m = 0; m < C->GetNumMaterials(); ++m)
		{
			UMaterialInstanceDynamic* D = Cast<UMaterialInstanceDynamic>(C->GetMaterial(m));
			float V;
			if (!D && C->GetMaterial(m) && C->GetMaterial(m)->GetScalarParameterValue(FName(TEXT("Allumee")), V)) D = C->CreateDynamicMaterialInstance(m);
			if (D) D->SetScalarParameterValue(TEXT("Allumee"), I.bEteint ? 0.f : 1.f);
		}
		for (FVCInterrupteur& J : S->Interrupteurs) if (J.Maillage == I.Maillage) J.bEteint = I.bEteint;
	}
	Eclairer(*S);
	UE_LOG(LogVCCommerces, Display, TEXT("lampe %d : %s"), Cle, I.bEteint ? TEXT("éteinte") : TEXT("allumée"));
	return true;
}

void UVCCommercesSousSysteme::Masquer(FVCSalle& S)
{
	// complète ce qui est déjà masqué : rejouable tant que des baies manquent, ou quand leur case a été rechargée
	S.Masquees.RemoveAll([](const FVCSalle::FMasquee& M) { return !M.C.IsValid(); });
	const FVector Seuil = S.Repere.GetLocation();
	const double Portee = FMath::Max(S.Taille.X, S.Taille.Y) + 300.0;
	for (TObjectIterator<UInstancedStaticMeshComponent> It; It; ++It)
	{
		UInstancedStaticMeshComponent* C = *It;
		if (C->GetWorld() != GetWorld() || !C->IsRegistered() || !C->GetStaticMesh()) continue;
		if (C->Bounds.ComputeSquaredDistanceFromBoxToPoint(Seuil) > Portee * Portee) continue;
		const FString N = C->GetStaticMesh()->GetName();
		if (!N.StartsWith(TEXT("SM_shop")) && !N.StartsWith(TEXT("SM_arch_")) && !N.StartsWith(TEXT("SM_door")) && !N.StartsWith(TEXT("SM_win_"))) continue;
		for (int32 i = 0; i < C->GetInstanceCount(); ++i)
		{
			FTransform T;
			C->GetInstanceTransform(i, T, true);
			const FVector P = T.GetLocation();
			if (FMath::Abs(P.Z - S.Repere.GetLocation().Z) > 120.0) continue;
			if (!S.Remplace.ContainsByPredicate([&P](const FVector2D& Q) { return FVector2D::DistSquared(FVector2D(P), Q) < 100.0; })) continue;
			if (T.GetScale3D().GetAbsMax() < 0.01) continue;          // déjà masquée
			S.Masquees.Add({ C, i, T });
			FTransform Z = T;
			Z.SetScale3D(FVector(1e-4));
			C->UpdateInstanceTransform(i, Z, true, true, true);
		}
	}
	S.BaiesVues = 0;
	for (const FVector2D& Q : S.Remplace)
		S.BaiesVues += S.Masquees.ContainsByPredicate([&Q](const FVCSalle::FMasquee& M) { return FVector2D::DistSquared(FVector2D(M.T.GetLocation()), Q) < 100.0; });
}

void UVCCommercesSousSysteme::Oter(FVCSalle& S)
{
	for (const FVCSalle::FMasquee& M : S.Masquees)
		if (UInstancedStaticMeshComponent* C = M.C.Get(); C && C->IsValidInstance(M.I)) C->UpdateInstanceTransform(M.I, M.T, true, C->IsRegistered(), true);      // case déchargée : la copie retrouve sa place sans mise à jour de rendu
	for (const TWeakObjectPtr<AActor>& A : S.Acteurs) if (A.IsValid()) A->Destroy();
	if (S.Poignee.IsValid()) { if (S.Etat == 1) S.Poignee->CancelHandle(); else S.Poignee->ReleaseHandle(); }
	S.Poignee.Reset();
	S.Masquees.Empty();
	S.BaiesVues = 0;
	S.Acteurs.Empty();
	S.LampesPosees.Empty();
	S.Post.Reset();
	S.Etat = S.Etape = 0;
	UE_LOG(LogVCCommerces, Display, TEXT("intérieur %d (%s) ôté"), S.Id, *S.Genre);
}

void UVCCommercesSousSysteme::Etat() const
{
	for (const FVCSalle& S : Salles) UE_LOG(LogVCCommerces, Display, TEXT("%d %s : état %d, %d acteurs, %d copies masquées, baies %d sur %d"), S.Id, *S.Genre, S.Etat, S.Acteurs.Num(), S.Masquees.Num(), S.BaiesVues, S.Remplace.Num());
}

void UVCCommercesSousSysteme::Essai()
{
	const APawn* Pion = UGameplayStatics::GetPlayerPawn(this, 0);
	for (const FVCSalle& S : Salles)
	{
		if (S.Etat != 3) continue;
		const FVector L = S.Repere.InverseTransformPosition(S.Porte);
		auto Va = [&](double Y0, double Y1, const FCollisionShape& F)
		{
			FCollisionQueryParams Q(TEXT("commerces"), false, Pion);
			for (const TWeakObjectPtr<AActor>& V : S.Acteurs) if (V.IsValid() && V->ActorHasTag(TEXT("VC_porte"))) Q.AddIgnoredActor(V.Get());      // une porte fermée s'ouvre (F)
			FHitResult H;
			const FVector A = S.Repere.TransformPosition(FVector(L.X, Y0, 112.0)), B = S.Repere.TransformPosition(FVector(L.X, Y1, 112.0));
			if (!GetWorld()->SweepSingleByChannel(H, A, B, FQuat::Identity, ECC_Pawn, F, Q)) return FString(TEXT("libre"));
			return FString::Printf(TEXT("bloqué à %.0f cm par %s (%s)"), H.Distance, H.GetActor() ? *H.GetActor()->GetName() : TEXT("?"), H.GetComponent() ? *H.GetComponent()->GetName() : TEXT("?"));
		};
		FHitResult Sol;
		const FVector P = S.Repere.TransformPosition(FVector(L.X, -200.0, 100.0));
		const bool bSol = GetWorld()->LineTraceSingleByChannel(Sol, P, P - FVector(0, 0, 300), ECC_Pawn);
		UE_LOG(LogVCCommerces, Display, TEXT("essai %d %s : entrée %s ; sol %s (%.1f cm sous le seuil)"), S.Id, *S.Genre, *Va(100.0, -250.0, FCollisionShape::MakeCapsule(30.f, 86.f)),
			bSol ? TEXT("présent") : TEXT("ABSENT"), bSol ? S.Repere.GetLocation().Z - Sol.ImpactPoint.Z : 0.0);
	}
}
