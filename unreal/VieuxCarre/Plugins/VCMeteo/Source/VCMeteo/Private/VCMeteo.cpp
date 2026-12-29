#include "VCMeteo.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/DirectionalLight.h"
#include "Engine/Engine.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCMeteo, Log, All);

static constexpr float DEMI_ABRI = 6000.f;        // cm : demi-côté de la carte des toits
static constexpr float HAUT_ABRI = 9000.f;        // cm : hauteur de la prise de vue (au-dessus des flèches de la cathédrale)
static const TCHAR* CHOIX_ENREGISTRE = TEXT("VCMeteo.txt");

static FAutoConsoleCommandWithWorldAndArgs CmdMeteo(TEXT("vc.meteo"), TEXT("Temps qu'il fait : vc.meteo <nom ou numéro> [immediat]"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& A, UWorld* W)
	{
		UVCMeteoSousSysteme* S = W ? W->GetSubsystem<UVCMeteoSousSysteme>() : nullptr;
		if (!S) return;
		if (!A.Num() || !S->ChoisirNom(A[0], A.Num() > 1))
		{
			for (int32 i = 0; i < S->Nombre(); ++i) UE_LOG(LogVCMeteo, Display, TEXT("%d %s%s"), i, *S->Nom(i), i == S->GetChoix() ? TEXT(" (en cours)") : TEXT(""));
		}
	}));

static FAutoConsoleCommandWithWorldAndArgs CmdMeteoRegle(TEXT("vc.meteo.regle"), TEXT("Essai : vc.meteo.regle <grandeur> <valeur> [...]"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& A, UWorld* W)
	{
		if (UVCMeteoSousSysteme* S = W ? W->GetSubsystem<UVCMeteoSousSysteme>() : nullptr)
		{
			for (int32 i = 0; i + 1 < A.Num(); i += 2) S->Regle(FName(*A[i]), FCString::Atof(*A[i + 1]));
		}
	}));

UVCMeteoSousSysteme* UVCMeteoSousSysteme::Obtenir(const UObject* Contexte)
{
	const UWorld* W = GEngine && Contexte ? GEngine->GetWorldFromContextObject(Contexte, EGetWorldErrorMode::ReturnNull) : nullptr;
	return W ? W->GetSubsystem<UVCMeteoSousSysteme>() : nullptr;
}

bool UVCMeteoSousSysteme::DoesSupportWorldType(const EWorldType::Type T) const { return T == EWorldType::Game || T == EWorldType::PIE; }
TStatId UVCMeteoSousSysteme::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UVCMeteoSousSysteme, STATGROUP_Tickables); }

bool UVCMeteoSousSysteme::Charger()
{
	FString Texte;
	TSharedPtr<FJsonObject> R;
	const FString F = FPaths::Combine(FPaths::ProjectDir(), TEXT("Data"), TEXT("meteo.json"));
	if (!FFileHelper::LoadFileToString(Texte, *F) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Texte), R) || !R.IsValid())
	{
		UE_LOG(LogVCMeteo, Warning, TEXT("pas de %s lisible : pas de météo"), *F);
		return false;
	}
	for (const TSharedPtr<FJsonValue>& X : R->GetArrayField(TEXT("temps")))
	{
		const TSharedPtr<FJsonObject> O = X->AsObject();
		FVCTemps& T = Temps.AddDefaulted_GetRef();
		for (const auto& K : O->Values)
		{
			const FString Cle(K.Key);
			if (Cle == TEXT("id")) T.Id = K.Value->AsString();
			else if (Cle == TEXT("nom")) T.Nom = K.Value->AsString();
			else if (Cle == TEXT("aide")) T.Aide = K.Value->AsString();
			else if (K.Value->Type == EJson::Array)
			{
				const TArray<TSharedPtr<FJsonValue>>& A = K.Value->AsArray();
				T.V.Add(FName(*Cle), FVector2f(A[0]->AsNumber(), A.Last()->AsNumber()));
			}
			else T.V.Add(FName(*Cle), FVector2f(K.Value->AsNumber(), K.Value->AsNumber()));
		}
	}
	const TSharedPtr<FJsonObject>* Lune = nullptr;
	if (R->TryGetObjectField(TEXT("lune"), Lune))
	{
		(*Lune)->TryGetNumberField(TEXT("cap"), LuneCap);
		(*Lune)->TryGetNumberField(TEXT("hauteur"), LuneSite);
		(*Lune)->TryGetNumberField(TEXT("phase"), LunePhase);
		(*Lune)->TryGetNumberField(TEXT("rayon"), LuneRayon);
	}
	const TArray<TSharedPtr<FJsonValue>>* L = nullptr;
	if (R->TryGetArrayField(TEXT("interieurs"), L))                       // boîtes en cm : pas de brouillard dans la nef ni dans la Napoleon House
	{
		for (const TSharedPtr<FJsonValue>& X : *L)
		{
			const TArray<TSharedPtr<FJsonValue>>& A = X->AsArray();
			if (A.Num() == 6) Interieurs.Add(FBox(FVector(A[0]->AsNumber(), A[1]->AsNumber(), A[2]->AsNumber()), FVector(A[3]->AsNumber(), A[4]->AsNumber(), A[5]->AsNumber())));
		}
	}
	TSharedPtr<FJsonObject> Rc;
	if (FFileHelper::LoadFileToString(Texte, *FPaths::Combine(FPaths::ProjectDir(), TEXT("Data"), TEXT("commerces_portes.json"))) && FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Texte), Rc) && Rc.IsValid() && Rc->TryGetArrayField(TEXT("salles"), L))
	{
		for (const TSharedPtr<FJsonValue>& X : *L)
		{
			const TArray<TSharedPtr<FJsonValue>>& A = X->AsObject()->GetArrayField(TEXT("boite"));
			if (A.Num() == 6) Interieurs.Add(FBox(FVector(A[0]->AsNumber(), A[1]->AsNumber(), A[2]->AsNumber()), FVector(A[3]->AsNumber(), A[4]->AsNumber(), A[5]->AsNumber())));
		}
	}
	return Temps.Num() > 0;
}

void UVCMeteoSousSysteme::OnWorldBeginPlay(UWorld& W)
{
	Super::OnWorldBeginPlay(W);
	if (!Charger()) return;
	bMonde = W.GetName().Contains(TEXT("L_Monde"));
	Cible = Depart = Valeur = Temps[0].V;
	Pret(W);
}

// Dans la grande carte, le soleil et la brume arrivent avec la ville, un peu après le départ : on les cherche jusqu'à les trouver.
void UVCMeteoSousSysteme::Pret(UWorld& W)
{
	Trouver();
	bPret = Brume.IsValid();
	if (!bPret && bMonde) return;
	UE_LOG(LogVCMeteo, Display, TEXT("brume %d, soleil %d, ciel %d, voûte %d, étoiles %d, abri %d"), Brume.IsValid(), LumiereSoleil.IsValid(), LumiereCiel.IsValid(), Voute.IsValid(), Etoiles != nullptr, Toits != nullptr);
	FString Lu0;
	const bool bMesure = FString(FCommandLine::Get()).Contains(TEXT("-VCPerf=")) || FString(FCommandLine::Get()).Contains(TEXT("-ExecutePythonScript"));
	const bool bBayou = W.GetName().Contains(TEXT("L_Bayou")) || W.GetName().Contains(TEXT("L_GardenDistrict")) || W.GetName().Contains(TEXT("L_RouteFleuve")) || W.GetName().Contains(TEXT("L_P2"));          // le bayou a ses ambiances selon l'heure : on y arrive par temps dégagé
	if (bPret && !bMesure && !bBayou && FFileHelper::LoadFileToString(Lu0, *(FPaths::ProjectSavedDir() / CHOIX_ENREGISTRE))) ChoisirNom(Lu0.TrimStartAndEnd(), true);
	if (bPret && Attendu != INDEX_NONE) Choisir(Attendu, true, false);
	Attendu = INDEX_NONE;
}

static TAutoConsoleVariable<float> CVarLune(TEXT("vc.lune"), 2.6f, TEXT("Clair de lune de la grande carte, hors de la ville (lux) ; 0 : aucun"));

// La nuit de la ville est réglée pour ses lampes ; en campagne il n'y en a pas : la lune y prend le relais, et s'éteint en approchant de la ville.
void UVCMeteoSousSysteme::Lune(const FVector& Cam)
{
	const float Loin = FMath::SmoothStep(60000.f, 110000.f, float(FVector::Dist2D(Cam, FVector(485.0, 21236.0, 0.0))));
	const float K = CVarLune.GetValueOnGameThread() * FMath::SmoothStep(0.4f, 1.f, Nuit) * Loin * (bActif ? FMath::Max(0.15f, Lu(TEXT("soleil"), 1.f)) : 1.f);
	if (K > 1e-4f && !ClairDeLune)
	{
		auto Cree = [this](const FRotator& R, bool bOmbre)
		{
			FActorSpawnParameters P;
			P.ObjectFlags |= RF_Transient;
			ADirectionalLight* L = GetWorld()->SpawnActor<ADirectionalLight>(FVector::ZeroVector, R, P);
			L->SetMobility(EComponentMobility::Movable);
			UDirectionalLightComponent* C = CastChecked<UDirectionalLightComponent>(L->GetLightComponent());
			C->SetAtmosphereSunLight(false);
			C->SetCastShadows(bOmbre);
			C->SetLightColor(FLinearColor(0.62f, 0.76f, 1.f));
			C->SetForwardShadingPriority(bOmbre ? 1 : -1);
			C->SetSpecularScale(bOmbre ? 1.f : 0.f);
			return L;
		};
		ClairDeLune = Cree((-FRotator(FMath::Max(32.0, LuneSite), LuneCap, 0.0).Vector()).Rotation(), true);
		LueurNuit = Cree(FRotator(-75.0, LuneCap + 160.0, 0.0), false);          // ce que rend le ciel dans les ombres
	}
	if (!ClairDeLune) return;
	ClairDeLune->GetLightComponent()->SetIntensity(K);
	ClairDeLune->GetLightComponent()->SetVisibility(K > 1e-4f);
	LueurNuit->GetLightComponent()->SetIntensity(K * 0.38f);
	LueurNuit->GetLightComponent()->SetVisibility(K > 1e-4f);
}

void UVCMeteoSousSysteme::Deinitialize()
{
	if (IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(TEXT("vc.sons.pluie")); C && bActif) C->Set(0.f, ECVF_SetByCode);
	Super::Deinitialize();
}

void UVCMeteoSousSysteme::Trouver()
{
	UWorld* W = GetWorld();
	Ville = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Ville/Materiaux/MPC_Ville.MPC_Ville"));
	Meteo = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Meteo/MPC_Meteo.MPC_Meteo"));
	Toits = LoadObject<UTextureRenderTarget2D>(nullptr, TEXT("/Game/Meteo/RT_Abri.RT_Abri"));
	for (TActorIterator<AExponentialHeightFog> It(W); It && !Brume.IsValid(); ++It)
	{
		UExponentialHeightFogComponent* C = It->GetComponent();
		Brume = C;
		Brume0 = { C->FogDensity, C->FogHeightFalloff, C->StartDistance, C->VolumetricFogDistance, C->VolumetricFogScatteringDistribution, C->SkyAtmosphereAmbientContributionColorScale, C->VolumetricFogEmissive };
	}
	for (TActorIterator<ADirectionalLight> It(W); It && !LumiereSoleil.IsValid(); ++It) LumiereSoleil = It->GetLightComponent();
	for (TActorIterator<ASkyLight> It(W); It && !LumiereCiel.IsValid(); ++It) LumiereCiel = It->GetLightComponent();
	for (TActorIterator<ASkyAtmosphere> It(W); It && !Voute.IsValid(); ++It) Voute = It->GetComponent();
	for (TActorIterator<AStaticMeshActor> It(W); It; ++It)
	{
		UStaticMeshComponent* C = It->GetStaticMeshComponent();
		UMaterialInterface* M = C ? C->GetMaterial(0) : nullptr;
		if (M && M->GetName().Contains(TEXT("CielEtoile")))
		{
			M->GetScalarParameterValue(FHashedMaterialParameterInfo(TEXT("Etoiles")), Etoiles0);
			M->GetScalarParameterValue(FHashedMaterialParameterInfo(TEXT("LuneEclat")), Lune0);
			Etoiles = C->CreateDynamicMaterialInstance(0, M);
			const FVector L = FRotator(LuneSite, LuneCap, 0.0).Vector();          // par tous les temps, météo choisie ou non
			Etoiles->SetVectorParameterValue(TEXT("LuneDir"), FLinearColor(L.X, L.Y, L.Z, 0));
			Etoiles->SetScalarParameterValue(TEXT("LunePhase"), LunePhase);
			Etoiles->SetScalarParameterValue(TEXT("LuneRayon"), LuneRayon);
			break;
		}
	}
}

FString UVCMeteoSousSysteme::Nom(int32 i) const { return Temps.IsValidIndex(i) ? Temps[i].Nom : FString(TEXT("Changeant")); }
FString UVCMeteoSousSysteme::Aide(int32 i) const { return Temps.IsValidIndex(i) ? Temps[i].Aide : FString(TEXT("Le ciel change tout seul, toutes les quelques minutes.")); }

bool UVCMeteoSousSysteme::ChoisirNom(const FString& N, bool bImmediat)
{
	int32 i = N.IsNumeric() ? FCString::Atoi(*N) : Temps.IndexOfByPredicate([&N](const FVCTemps& T) { return T.Id.Equals(N, ESearchCase::IgnoreCase); });
	if (N.Equals(TEXT("changeant"), ESearchCase::IgnoreCase)) i = Temps.Num();
	if (i < 0 || i >= Nombre()) return false;
	Choisir(i, bImmediat, false);
	return true;
}

void UVCMeteoSousSysteme::Choisir(int32 i, bool bImmediat, bool bEnregistre)
{
	if (i < 0 || i >= Nombre()) return;
	if (!bPret) { if (bMonde) { Attendu = Choix = i; } return; }
	Choix = i;
	Changer = FMath::FRandRange(240.f, 480.f);
	Vise(Temps.IsValidIndex(i) ? i : FMath::RandRange(0, Temps.Num() - 1), bImmediat);
	if (bEnregistre) FFileHelper::SaveStringToFile(Temps.IsValidIndex(i) ? Temps[i].Id : FString(TEXT("changeant")), *(FPaths::ProjectSavedDir() / CHOIX_ENREGISTRE));
}

void UVCMeteoSousSysteme::Vise(int32 i, bool bImmediat)
{
	Courant = i;
	Depart = Valeur;
	Cible = Temps[i].V;
	Fondu = bImmediat ? 1.f : 0.f;
	if (bImmediat) Valeur = Cible;
	bActif = bActif || i != 0;
	UE_LOG(LogVCMeteo, Display, TEXT("temps : %s%s"), *Temps[i].Nom, bImmediat ? TEXT(" (immédiat)") : TEXT(""));
}

float UVCMeteoSousSysteme::Lu(FName N, float Defaut) const
{
	const FVector2f* V = Valeur.Find(N);
	return V ? FMath::Lerp(V->X, V->Y, Nuit) : Defaut;
}

bool UVCMeteoSousSysteme::Dedans(const FVector& P) const
{
	return Interieurs.ContainsByPredicate([&P](const FBox& B) { return B.IsInsideOrOn(P); });
}

void UVCMeteoSousSysteme::Tick(float Dt)
{
	if (!bPret && bMonde && Temps.Num() && GetWorld()->GetTimeSeconds() > ProchaineRecherche)
	{
		ProchaineRecherche = GetWorld()->GetTimeSeconds() + 1.0;
		Pret(*GetWorld());
	}
	if (!bPret || (!bActif && !bMonde)) return;          // temps dégagé depuis le départ : rien n'est touché, coût nul
	const APlayerCameraManager* C = UGameplayStatics::GetPlayerCameraManager(this, 0);
	if (!C) return;
	const FVector Cam = C->GetCameraLocation();
	if (bMonde)
	{
		if (UMaterialParameterCollectionInstance* I = Ville ? GetWorld()->GetParameterCollectionInstance(Ville) : nullptr) I->GetScalarParameterValue(TEXT("Nuit"), Nuit);
		Lune(Cam);
		if (!bActif) return;
	}
	if (Choix == Temps.Num() && (Changer -= Dt) <= 0.f)
	{
		Changer = FMath::FRandRange(240.f, 480.f);
		Duree = 45.f;
		Vise((Courant + FMath::RandRange(1, Temps.Num() - 1)) % Temps.Num(), false);
	}
	else if (Choix != Temps.Num()) Duree = 6.f;
	if (Fondu < 1.f)
	{
		Fondu = FMath::Min(1.f, Fondu + FMath::Min(Dt, 0.1f) / Duree);
		const float A = FMath::SmoothStep(0.f, 1.f, Fondu);
		for (const auto& K : Cible)
		{
			const FVector2f* D = Depart.Find(K.Key);
			Valeur.Add(K.Key, D ? FMath::Lerp(*D, K.Value, A) : K.Value);
		}
	}
	if (UMaterialParameterCollectionInstance* I = Ville ? GetWorld()->GetParameterCollectionInstance(Ville) : nullptr) I->GetScalarParameterValue(TEXT("Nuit"), Nuit);
	const float Vi = Dedans(Cam) ? 1.f : 0.f;
	Interieur = FMath::FInterpTo(Interieur, Vi, Dt, 2.5f);
	Applique(Dt, Cam);
	Halos(FMath::Max(1.f, Lu(TEXT("halo"), 1.f)));
	Abri(Cam);
	Precipitations(Cam);
}

void UVCMeteoSousSysteme::Applique(float Dt, const FVector& Cam)
{
	const double T = GetWorld()->GetTimeSeconds();
	const float Dehors = 1.f - Interieur;
	// éclairs : deux battements courts, sur la lumière du ciel et la brume
	const float Orage = Lu(TEXT("orage"));
	float Flash = 0.f;
	if (Orage > 0.5f)
	{
		if (T > ProchainEclair) { if (ProchainEclair > 0.0) Eclair = T; ProchainEclair = T + FMath::FRandRange(9.f, 28.f); }
		const float E = float(T - Eclair);
		if (E < 0.6f) Flash = FMath::Exp(-E * 14.f) + (E > 0.17f ? 0.7f * FMath::Exp(-(E - 0.17f) * 9.f) : 0.f);
	}
	if (ULightComponent* S = LumiereSoleil.Get())
	{
		const float B = Soleil.Suit(S->Intensity);
		Soleil.Ecrite = B * Lu(TEXT("soleil"), 1.f);
		S->SetIntensity(Soleil.Ecrite);
	}
	if (USkyAtmosphereComponent* A = Voute.Get())             // le ciel est calculé d'après le soleil : on lui rend la clarté ôtée au soleil, en plus gris
	{
		if (VouteEcrite.R < 0.f || !A->SkyLuminanceFactor.Equals(VouteEcrite, 1e-3f * FMath::Max(1.f, VouteEcrite.B))) VouteLue = A->SkyLuminanceFactor;
		const float K = Lu(TEXT("voute"), 1.f) / FMath::Max(0.02f, Lu(TEXT("soleil"), 1.f));
		const FLinearColor N(VouteLue.R * K * Lu(TEXT("voute_r"), 1.f), VouteLue.G * K * Lu(TEXT("voute_v"), 1.f), VouteLue.B * K * Lu(TEXT("voute_b"), 1.f));
		if (!N.Equals(A->SkyLuminanceFactor, 1e-4f)) A->SetSkyLuminanceFactor(N);
		VouteEcrite = N;
	}
	if (USkyLightComponent* S = LumiereCiel.Get())
	{
		const float B = Ciel.Suit(S->Intensity);
		Ciel.Ecrite = B * Lu(TEXT("ciel"), 1.f) * (1.f + Flash * FMath::Lerp(1.2f, 9.f, Nuit) * Dehors);
		S->SetIntensity(Ciel.Ecrite);
	}
	if (UExponentialHeightFogComponent* B = Brume.Get())
	{
		const float D = Lu(TEXT("densite"), -1.f), K = D < 0.f ? 0.f : 1.f;
		B->SetFogDensity(K > 0.f ? FMath::Lerp(D, D * 0.06f, Interieur) : Brume0.Densite);
		B->SetFogHeightFalloff(Lu(TEXT("chute"), Brume0.Chute));
		B->SetStartDistance(Lu(TEXT("debut"), Brume0.Debut));
		B->SetVolumetricFogDistance(Lu(TEXT("portee"), Brume0.Distance));
		B->SetVolumetricFogScatteringDistribution(Lu(TEXT("diffusion"), Brume0.Diffusion));
		B->SetSkyAtmosphereAmbientContributionColorScale(FLinearColor(Lu(TEXT("teinte_r"), Brume0.Teinte.R), Lu(TEXT("teinte_v"), Brume0.Teinte.G), Lu(TEXT("teinte_b"), Brume0.Teinte.B)) * (1.f + 3.f * Flash));
		const float L = Lu(TEXT("lueur")) * (1.f + 8.f * Flash) * Dehors;
		const FLinearColor Lum = FLinearColor(Lu(TEXT("lueur_r"), 1.f), Lu(TEXT("lueur_v"), 1.f), Lu(TEXT("lueur_b"), 1.f)) * L;
		B->SetVolumetricFogEmissive(Lum);
		B->SetFogInscatteringColor(Lum);
	}
	if (Etoiles)
	{
		Etoiles->SetScalarParameterValue(TEXT("Etoiles"), Etoiles0 * Lu(TEXT("etoiles"), 1.f));
		Etoiles->SetScalarParameterValue(TEXT("LuneEclat"), Lune0 * Lu(TEXT("lune"), 1.f));
	}
	if (Ville)
	{
		if (UMaterialParameterCollectionInstance* I = GetWorld()->GetParameterCollectionInstance(Ville)) I->SetScalarParameterValue(TEXT("Humide"), Lu(TEXT("humide")));
	}
	if (Meteo)
	{
		if (UMaterialParameterCollectionInstance* I = GetWorld()->GetParameterCollectionInstance(Meteo))
		{
			I->SetScalarParameterValue(TEXT("Pluie"), Lu(TEXT("pluie")));
			I->SetScalarParameterValue(TEXT("Murs"), Lu(TEXT("murs")));
			I->SetVectorParameterValue(TEXT("Abri"), bAbriPret ? FLinearColor(CentreAbri.X, CentreAbri.Y, DEMI_ABRI, HAUT_ABRI) : FLinearColor(0, 0, 0, 0));
		}
	}
	if (!Etalonnage)
	{
		FActorSpawnParameters P;
		P.ObjectFlags |= RF_Transient;
		Etalonnage = GetWorld()->SpawnActor<APostProcessVolume>(P);
		Etalonnage->bUnbound = true;
		GetWorld()->RemovePostProcessVolume(Etalonnage);         // la liste est triée à l'insertion : la priorité doit être posée avant
		Etalonnage->Priority = 0.8f;
		GetWorld()->InsertPostProcessVolume(Etalonnage);
	}
	// ton de l'image : teinte froide et couleurs éteintes du brouillard ; les autres réglages du jour et de la nuit restent en place dessous
	FPostProcessSettings& S = Etalonnage->Settings;
	const float Sat = Lu(TEXT("saturation"), 1.f), F = Lu(TEXT("froid"));
	S.bOverride_ColorSaturationMidtones = S.bOverride_ColorGainMidtones = true;
	S.ColorSaturationMidtones = FVector4(Sat, Sat, Sat, 1.0);
	S.ColorGainMidtones = FVector4(1.0 - 0.16 * F, 1.0, 1.0 + 0.03 * F, 1.0);
	const float Bal = Lu(TEXT("balance"));                            // température de l'image (K) ; 0 : celle du lieu
	S.bOverride_WhiteTemp = Bal > 1000.f;
	S.WhiteTemp = Bal;
	if (Nuit > 0.5f && T > ProchainVolume)                  // PP_Nuit n'est actif qu'une fois le soir venu : relu chaque seconde
	{
		ProchainVolume = T + 1.0;
		const APostProcessVolume* Avant = VolumeNuit.Get();
		VolumeNuit.Reset();
		for (TActorIterator<APostProcessVolume> It(GetWorld()); It; ++It)
		{
			if (*It != Etalonnage && It->bEnabled && It->bUnbound && It->Settings.bOverride_AutoExposureBias && (!VolumeNuit.IsValid() || It->Priority > VolumeNuit->Priority)) VolumeNuit = *It;
		}
		if (VolumeNuit.Get() != Avant) UE_LOG(LogVCMeteo, Display, TEXT("exposition du soir : %s, %.2f"), VolumeNuit.IsValid() ? *VolumeNuit->GetName() : TEXT("absente"), VolumeNuit.IsValid() ? VolumeNuit->Settings.AutoExposureBias : 0.f);
	}
	if (Nuit < 0.5f) { VolumeNuit.Reset(); ProchainVolume = 0.0; }
	const APostProcessVolume* PN = VolumeNuit.Get();
	S.bOverride_AutoExposureBias = PN && Nuit > 0.5f;                  // le jour, l'exposition dépend du lieu (PP_Zone_*) : on n'y touche pas
	if (S.bOverride_AutoExposureBias) S.AutoExposureBias = PN->Settings.AutoExposureBias + Lu(TEXT("expo")) * Dehors;
	static IConsoleVariable* Son = IConsoleManager::Get().FindConsoleVariable(TEXT("vc.sons.pluie"));
	if (Son && !FMath::IsNearlyEqual(Son->GetFloat(), Lu(TEXT("pluie")), 0.005f)) Son->Set(Lu(TEXT("pluie")), ECVF_SetByCode);
}

void UVCMeteoSousSysteme::Halos(float K)
{
	const double T = FPlatformTime::Seconds();
	if (T < ProchainesLampes && FMath::IsNearlyEqual(K, HaloPose, 0.05f)) return;
	if (T >= ProchainesLampes)                           // les lampes des cases chargées en marchant
	{
		ProchainesLampes = T + 3.0;
		Lampes.Reset();
		for (TActorIterator<AActor> It(GetWorld()); It; ++It)
		{
			if (!It->ActorHasTag(TEXT("LampeNuit"))) continue;
			if (ULightComponent* L = It->FindComponentByClass<ULightComponent>()) Lampes.Add(L);
		}
	}
	HaloPose = K;
	for (const TWeakObjectPtr<ULightComponent>& P : Lampes)
	{
		ULightComponent* L = P.Get();
		if (L && !FMath::IsNearlyEqual(L->VolumetricScatteringIntensity, K, 0.02f)) L->SetVolumetricScatteringIntensity(K);
	}
}

void UVCMeteoSousSysteme::Abri(const FVector& Cam)
{
	if (!Toits || (Lu(TEXT("pluie")) < 0.01f && Lu(TEXT("murs")) < 0.01f)) return;
	const double T = FPlatformTime::Seconds();
	const FVector C(FMath::GridSnap(Cam.X, 800.0), FMath::GridSnap(Cam.Y, 800.0), HAUT_ABRI);
	const bool bLoin = FVector::Dist2D(C, CentreAbri) > 1500.0;
	if (!bLoin && T - DernierAbri < 20.0) return;          // de temps en temps aussi sur place : cases chargées entre-temps
	if (bLoin && bAbriPret && T - DernierAbri < 0.5) return;
	if (!Vue)
	{
		FActorSpawnParameters P;
		P.ObjectFlags |= RF_Transient;
		AActor* A = GetWorld()->SpawnActor<AActor>(P);
		Vue = NewObject<USceneCaptureComponent2D>(A);
		Vue->SetMobility(EComponentMobility::Movable);
		A->SetRootComponent(Vue);
		Vue->ProjectionType = ECameraProjectionMode::Orthographic;
		Vue->OrthoWidth = 2.f * DEMI_ABRI;
		Vue->bAutoCalculateOrthoPlanes = false;
		Vue->CaptureSource = SCS_SceneDepth;
		Vue->TextureTarget = Toits;
		Vue->bCaptureEveryFrame = Vue->bCaptureOnMovement = false;
		Vue->bAlwaysPersistRenderingState = false;
		FEngineShowFlags& F = Vue->ShowFlags;
		F.SetSkeletalMeshes(false); F.SetTranslucency(false); F.SetFog(false); F.SetVolumetricFog(false); F.SetAtmosphere(false); F.SetCloud(false); F.SetLighting(false); F.SetDynamicShadows(false);
		F.SetLumenGlobalIllumination(false); F.SetLumenReflections(false); F.SetPostProcessing(false); F.SetAmbientOcclusion(false); F.SetSkyLighting(false); F.SetDecals(false); F.SetMotionBlur(false); F.SetAntiAliasing(false);
		Vue->RegisterComponent();
	}
	Vue->HiddenActors.Reset();                              // Le joueur et sa tenue ne s'abritent pas eux-mêmes
	if (AActor* Pion = UGameplayStatics::GetPlayerPawn(this, 0))
	{
		TArray<AActor*> L;
		Pion->GetAttachedActors(L, true, true);
		Vue->HiddenActors.Add(Pion);
		for (AActor* A : L) Vue->HiddenActors.Add(A);
	}
	CentreAbri = C;
	DernierAbri = T;
	bAbriPret = true;
	Vue->SetWorldLocationAndRotation(C, FRotator(-90.0, 0.0, 0.0));
	Vue->CaptureScene();
}

void UVCMeteoSousSysteme::Precipitations(const FVector& Cam)
{
	const float P = Lu(TEXT("pluie"));
	if (P < 0.01f)
	{
		if (Traits && Traits->IsVisible()) { Traits->SetVisibility(false); Eclats->SetVisibility(false); }
		return;
	}
	if (!Traits)
	{
		UStaticMesh* Plan = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"));
		UMaterialInterface* M[2] = { LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Meteo/M_Pluie.M_Pluie")), LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Meteo/M_Eclat.M_Eclat")) };
		if (!Plan || !M[0] || !M[1]) return;
		FActorSpawnParameters Sp;
		Sp.ObjectFlags |= RF_Transient;
		Porteur = GetWorld()->SpawnActor<AActor>(Sp);
		USceneComponent* R = NewObject<USceneComponent>(Porteur);
		R->SetMobility(EComponentMobility::Movable);
		Porteur->SetRootComponent(R);
		R->RegisterComponent();
		const int32 N[2] = { 9000, 2600 };
		FRandomStream Al(20261223);
		for (int32 k = 0; k < 2; ++k)
		{
			UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(Porteur);
			C->SetMobility(EComponentMobility::Movable);
			C->SetStaticMesh(Plan);
			C->SetMaterial(0, M[k]);
			C->SetNumCustomDataFloats(4);
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			C->SetCanEverAffectNavigation(false);
			C->SetCastShadow(false);
			C->bAffectDistanceFieldLighting = false;
			C->bVisibleInRayTracing = false;
			C->SetBoundsScale(40.f);                       // tout est déplacé par le matériau autour de la caméra
			C->SetupAttachment(R);
			C->RegisterComponent();
			TArray<FTransform> X;
			X.Init(FTransform::Identity, N[k]);
			C->AddInstances(X, false);
			for (int32 i = 0; i < N[k]; ++i)
			{
				const float D[4] = { Al.FRand(), Al.FRand(), Al.FRand(), Al.FRand() };
				C->SetCustomData(i, MakeArrayView(D, 4), i == N[k] - 1);
			}
			(k ? Eclats : Traits) = C;
		}
	}
	if (!Traits->IsVisible()) { Traits->SetVisibility(true); Eclats->SetVisibility(true); }
	Porteur->SetActorLocation(Cam);
}
