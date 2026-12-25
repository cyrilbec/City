// Voir VCHistoiresSousSysteme.h et docs/HISTOIRES.md.
#include "VCHistoiresSousSysteme.h"
#include "VCLevres.h"
#include "VCEffets.h"
#include "VCGarden.h"
#include "VCEcran.h"
#include "VCMonde.h"
#include "VCObjectif.h"

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InputComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "ImageUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/SecureHash.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundWaveProcedural.h"
#include "Components/AudioComponent.h"
#include "VCBayou.h"
#include "VCCarteSousSysteme.h"
#include "VCDialogueSousSysteme.h"
#include "VCInteractionSousSysteme.h"
#include "VCMenuSousSysteme.h"
#include "VCMeteo.h"
#include "VCRencontres.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCHistoire, Log, All);

static TAutoConsoleVariable<int32> CVarHistoires(TEXT("vc.histoires"), 1, TEXT("Histoires : 1 actives, 0 coupées."));

namespace
{
	const TCHAR* CARTES_JEU[3] = { TEXT("L_VieuxCarre"), TEXT("L_Bayou"), TEXT("L_GardenDistrict") };
	const TCHAR* CHEMINS_CARTES[3] = { TEXT("/Game/Ville/L_VieuxCarre"), TEXT("/Game/Bayou/L_Bayou"), TEXT("/Game/Garden/L_GardenDistrict") };
	const TCHAR* NIVEAUX[3] = { TEXT("ville"), TEXT("bayou"), TEXT("garden") };

	int32 IndiceNiveau(const FString& N) { for (int32 i = 0; i < 3; ++i) { if (N == NIVEAUX[i]) { return i; } } return 0; }

	bool Vec3(const TArray<TSharedPtr<FJsonValue>>& A, FVector& P)
	{
		if (A.Num() < 3 || A[0]->Type != EJson::Number) { return false; }
		P = FVector(A[0]->AsNumber(), A[1]->AsNumber(), A[2]->AsNumber());
		return true;
	}

	TSharedPtr<FJsonObject> LireJson(const FString& F)
	{
		FString T;
		TSharedPtr<FJsonObject> O;
		if (!FFileHelper::LoadFileToString(T, *F) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(T), O)) { return nullptr; }
		return O;
	}
}

// ------------------------------------------------------------------ touches

AVCHistoireTouches::AVCHistoireTouches()
{
	PrimaryActorTick.bCanEverTick = false;
	bNetLoadOnClient = false;
}

void AVCHistoireTouches::Brancher(APlayerController* PC, UVCHistoiresSousSysteme* S)
{
	Controleur = PC;
	Sous = S;
	EnableInput(PC);
	if (InputComponent)
	{
		auto Lier = [this](const FKey& K, void (AVCHistoireTouches::*F)())
		{
			FInputKeyBinding& B = InputComponent->BindKey(K, IE_Pressed, this, F);
			B.bConsumeInput = false;
		};
		Lier(EKeys::J, &AVCHistoireTouches::SurCarnet);
		Lier(EKeys::Gamepad_DPad_Up, &AVCHistoireTouches::SurCarnet);
		Lier(EKeys::Enter, &AVCHistoireTouches::SurPasser);
		Lier(EKeys::SpaceBar, &AVCHistoireTouches::SurPasser);
		Lier(EKeys::Gamepad_FaceButton_Right, &AVCHistoireTouches::SurPasser);
	}
}

void AVCHistoireTouches::SurCarnet() { if (UVCHistoiresSousSysteme* S = Sous.Get()) { S->BasculerCarnet(); } }
void AVCHistoireTouches::SurPasser() { if (UVCHistoiresSousSysteme* S = Sous.Get()) { S->TouchePasser(); } }

// ------------------------------------------------------------------ données

TSharedPtr<FJsonObject> FVCHistoire::Etape(const FString& E) const
{
	return VCCle::Obj(VCCle::Obj(O, TEXT("etapes")), *E);
}

namespace
{
	TAutoConsoleVariable<int32> CVarImages(TEXT("vc.images.dures"), 1, TEXT("Histoires : 1 les plans les plus éprouvants, 0 leur version retenue."));

	TArray<FString> LireMemoire(const FString& F)
	{
		TArray<FString> L;
		FString T;
		TArray<TSharedPtr<FJsonValue>> V;
		if (FFileHelper::LoadFileToString(T, *F) && FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(T), V))
		{
			for (const auto& X : V) { L.Add(X->AsString()); }
		}
		return L;
	}
	void EcrireMemoire(const FString& F, const TArray<FString>& L)
	{
		TArray<TSharedPtr<FJsonValue>> V;
		for (const FString& X : L) { V.Add(MakeShared<FJsonValueString>(X)); }
		FString S;
		FJsonSerializer::Serialize(V, TJsonWriterFactory<>::Create(&S));
		FFileHelper::SaveStringToFile(S, *F, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
	}
	const TCHAR* Romain(int32 N)
	{
		static const TCHAR* R[] = { TEXT("I"), TEXT("II"), TEXT("III"), TEXT("IV"), TEXT("V"), TEXT("VI"), TEXT("VII"), TEXT("VIII"), TEXT("IX") };
		return R[FMath::Clamp(N - 1, 0, 8)];
	}
}

bool UVCHistoiresSousSysteme::ShouldCreateSubsystem(UObject* Outer) const
{
	FString X;
	if (FParse::Value(FCommandLine::Get(), TEXT("VCPerf="), X) || FParse::Param(FCommandLine::Get(), TEXT("VCSansHistoires"))) { return false; }
	const FString L = FCommandLine::Get();
	return !IsRunningCommandlet() && !IsRunningDedicatedServer() && !L.Contains(TEXT("ExecutePythonScript")) && !L.Contains(TEXT("VCBayouEssai")) && !L.Contains(TEXT("VCGardenEssai"));
}

void UVCHistoiresSousSysteme::Initialize(FSubsystemCollectionBase& Collection)
{
	int32 Dures = 1;
	if (FParse::Value(FCommandLine::Get(), TEXT("-VCImagesDures="), Dures)) { CVarImages->Set(Dures, ECVF_SetByCommandline); }
	Super::Initialize(Collection);
	Collection.InitializeDependency(UVCDialogueSousSysteme::StaticClass());
	M = MakeShared<FVCMonde>();
	FParse::Value(FCommandLine::Get(), TEXT("VCHistoireEssai="), Dossier);
	if (!Dossier.IsEmpty())
	{
		FParse::Value(FCommandLine::Get(), TEXT("VCHistoire="), EssaiId);
		FString C;
		if (FParse::Value(FCommandLine::Get(), TEXT("VCHistoireChoix="), C, false))
		{
			TArray<FString> P;
			C.ParseIntoArray(P, TEXT(","));
			for (const FString& Q : P) { EssaiChoix.Add(FCString::Atoi(*Q)); }
		}
		bEssaiRate = FParse::Param(FCommandLine::Get(), TEXT("VCHistoireRate"));
		IFileManager::Get().DeleteDirectory(*DossierPartie(), false, true);
	}
	Charger();
	Lire();
	Ticker = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateUObject(this, &UVCHistoiresSousSysteme::Tick));
	TWeakObjectPtr<UVCHistoiresSousSysteme> Moi(this);
	UVCInteractionSousSysteme::PriseExterne() = [Moi](UWorld* W) { return Moi.IsValid() && Moi->ToucheAction(W); };
	UVCInteractionSousSysteme::RetientExterne() = [Moi](UWorld* W) { return Moi.IsValid() && Moi->RetientAction(W); };
	UVCMenuSousSysteme::SurHistoires() = [](UGameInstance* GI)
	{
		if (UVCHistoiresSousSysteme* S = GI ? GI->GetSubsystem<UVCHistoiresSousSysteme>() : nullptr) { if (!S->CarnetOuvert()) { S->BasculerCarnet(); } }
	};
}

void UVCHistoiresSousSysteme::Deinitialize()
{
	FTSTicker::GetCoreTicker().RemoveTicker(Ticker);
	UVCInteractionSousSysteme::PriseExterne() = nullptr;
	UVCInteractionSousSysteme::RetientExterne() = nullptr;
	UVCMenuSousSysteme::SurHistoires() = nullptr;
	if (M) { M->Vider(false); }
	Super::Deinitialize();
}

void UVCHistoiresSousSysteme::Charger()
{
	Liste.Reset();
	const FString Racine = FPaths::ProjectDir() / TEXT("Data/histoires");
	TArray<FString> Dossiers;
	IFileManager::Get().FindFiles(Dossiers, *(Racine / TEXT("*")), false, true);
	Dossiers.Sort();
	for (const FString& D : Dossiers)
	{
		if (D.StartsWith(TEXT("_")) && D != EssaiId) { continue; }          // gabarits : seulement en essai
		const FString F = Racine / D / TEXT("histoire.json");
		TSharedPtr<FJsonObject> O = LireJson(F);
		if (!O.IsValid()) { UE_LOG(LogVCHistoire, Error, TEXT("histoire illisible : %s"), *F); continue; }
		FVCHistoire& H = Liste.AddDefaulted_GetRef();
		H.Id = D;
		H.O = O;
		H.Dossier = Racine / D;
		H.Titre = VCCle::S(O, TEXT("titre"), D);
		H.Resume = VCCle::S(O, TEXT("resume"));
		H.Niveau = VCCle::S(O, TEXT("niveau"), TEXT("ville"));
		H.Duree = VCCle::S(O, TEXT("duree"));
		TArray<FString> G;
		O->TryGetStringArrayField(TEXT("genres"), G);
		H.Genres = FString::Join(G, TEXT(", "));
	}
	Liste.StableSort([](const FVCHistoire& A, const FVCHistoire& B) { return VCCle::N(A.O, TEXT("ordre"), 100.f) < VCCle::N(B.O, TEXT("ordre"), 100.f); });
	UE_LOG(LogVCHistoire, Log, TEXT("%d histoires"), Liste.Num());
}

FString UVCHistoiresSousSysteme::DossierPartie() const
{
	return FPaths::ProjectSavedDir() / (Dossier.IsEmpty() ? TEXT("Histoires") : TEXT("Histoires_essai"));
}

void UVCHistoiresSousSysteme::Lire()
{
	Parties.Reset();
	Suivie.Reset();
	const TSharedPtr<FJsonObject> O = LireJson(DossierPartie() / TEXT("sauvegarde.json"));
	if (!O.IsValid()) { return; }
	Suivie = VCCle::S(O, TEXT("suivie"));
	if (const TSharedPtr<FJsonObject> H = VCCle::Obj(O, TEXT("histoires")))
	{
		for (const auto& K : H->Values)
		{
			const TSharedPtr<FJsonObject> P = K.Value->AsObject();
			FVCPartie& X = Parties.Add(FString(K.Key));
			X.Etat = VCCle::S(P, TEXT("etat"));
			X.Etape = VCCle::S(P, TEXT("etape"));
			P->TryGetStringArrayField(TEXT("fins"), X.Fins);
			Vec3(VCCle::A(P, TEXT("joueur")), X.Joueur);
			X.Cap = VCCle::N(P, TEXT("cap"), 0.f);
			X.Acte = FMath::RoundToInt(VCCle::N(P, TEXT("acte"), 0.f));
			X.ActeEtape = VCCle::S(P, TEXT("acte_etape"));
			Vec3(VCCle::A(P, TEXT("acte_joueur")), X.ActeJoueur);
			X.ActeCap = VCCle::N(P, TEXT("acte_cap"), 0.f);
			P->TryGetStringArrayField(TEXT("acte_souvenirs"), X.ActeSouvenirs);
		}
	}
}

void UVCHistoiresSousSysteme::Ecrire() const
{
	TSharedRef<FJsonObject> O = MakeShared<FJsonObject>();
	O->SetStringField(TEXT("suivie"), Suivie);
	TSharedRef<FJsonObject> H = MakeShared<FJsonObject>();
	for (const auto& K : Parties)
	{
		TSharedRef<FJsonObject> P = MakeShared<FJsonObject>();
		P->SetStringField(TEXT("etat"), K.Value.Etat);
		P->SetStringField(TEXT("etape"), K.Value.Etape);
		TArray<TSharedPtr<FJsonValue>> F, J;
		for (const FString& X : K.Value.Fins) { F.Add(MakeShared<FJsonValueString>(X)); }
		for (const double V : { K.Value.Joueur.X, K.Value.Joueur.Y, K.Value.Joueur.Z }) { J.Add(MakeShared<FJsonValueNumber>(FMath::RoundToDouble(V))); }
		P->SetArrayField(TEXT("fins"), F);
		P->SetArrayField(TEXT("joueur"), J);
		P->SetNumberField(TEXT("cap"), FMath::RoundToFloat(K.Value.Cap));
		if (K.Value.Acte > 0)
		{
			TArray<TSharedPtr<FJsonValue>> Aj, Am;
			for (const double V : { K.Value.ActeJoueur.X, K.Value.ActeJoueur.Y, K.Value.ActeJoueur.Z }) { Aj.Add(MakeShared<FJsonValueNumber>(FMath::RoundToDouble(V))); }
			for (const FString& X : K.Value.ActeSouvenirs) { Am.Add(MakeShared<FJsonValueString>(X)); }
			P->SetNumberField(TEXT("acte"), K.Value.Acte);
			P->SetStringField(TEXT("acte_etape"), K.Value.ActeEtape);
			P->SetArrayField(TEXT("acte_joueur"), Aj);
			P->SetNumberField(TEXT("acte_cap"), FMath::RoundToFloat(K.Value.ActeCap));
			P->SetArrayField(TEXT("acte_souvenirs"), Am);
		}
		H->SetObjectField(K.Key, P);
	}
	O->SetObjectField(TEXT("histoires"), H);
	FString T;
	FJsonSerializer::Serialize(O, TJsonWriterFactory<>::Create(&T));
	FFileHelper::SaveStringToFile(T, *(DossierPartie() / TEXT("sauvegarde.json")), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
}

FString UVCHistoiresSousSysteme::EtatDe(const FVCHistoire& H) const
{
	const FVCPartie* P = Parties.Find(H.Id);
	return !P ? TEXT("à faire") : (P->Etat == TEXT("finie") ? TEXT("terminée") : TEXT("en cours"));
}

bool UVCHistoiresSousSysteme::EstSuivie(const FVCHistoire& H) const { return Liste.IsValidIndex(Active) && Liste[Active].Id == H.Id; }

FString UVCHistoiresSousSysteme::NomNiveau(const FString& N)
{
	return N == TEXT("bayou") ? TEXT("le bayou") : (N == TEXT("garden") ? TEXT("le Garden District") : TEXT("le Vieux Carré"));
}

FString UVCHistoiresSousSysteme::NiveauCourant() const
{
	const UWorld* W = Monde();
	if (!W) { return FString(); }
	const FString Nom = W->GetMapName();
	for (int32 i = 0; i < 3; ++i) { if (Nom.Contains(CARTES_JEU[i])) { return NIVEAUX[i]; } }
	return FString();
}

// ------------------------------------------------------------------ joueur, acteurs (FVCJeu)

UWorld* UVCHistoiresSousSysteme::Monde() const { return GetGameInstance() ? GetGameInstance()->GetWorld() : nullptr; }
APlayerController* UVCHistoiresSousSysteme::Controleur() const { UWorld* W = Monde(); return W ? GetGameInstance()->GetFirstLocalPlayerController(W) : nullptr; }
ACharacter* UVCHistoiresSousSysteme::Joueur() const { APlayerController* PC = Controleur(); return PC ? Cast<ACharacter>(PC->GetPawn()) : nullptr; }

FVector UVCHistoiresSousSysteme::PosJoueur() const
{
	const ACharacter* C = Joueur();
	return C ? C->GetActorLocation() - FVector(0, 0, C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()) : FVector::ZeroVector;
}

static UVCBayouSousSysteme* Bayou(const UWorld* W) { return W ? W->GetSubsystem<UVCBayouSousSysteme>() : nullptr; }
bool UVCHistoiresSousSysteme::ABord() const { const UVCBayouSousSysteme* X = Bayou(Monde()); return X && X->ABord(); }
bool UVCHistoiresSousSysteme::Barque(FVector& P, float& Lacet) const { const UVCBayouSousSysteme* X = Bayou(Monde()); return X && X->BarqueOu(P, Lacet); }
void UVCHistoiresSousSysteme::Monter() { if (UVCBayouSousSysteme* X = Bayou(Monde())) { X->MonterBarque(); } }
void UVCHistoiresSousSysteme::PlacerBarque(const FVector& P, float Lacet) { if (UVCBayouSousSysteme* X = Bayou(Monde())) { X->PlacerBarque(P, Lacet); } }
void UVCHistoiresSousSysteme::Fanal(float K) { if (UVCBayouSousSysteme* X = Bayou(Monde())) { X->Fanal_Regler(K); } }

/** Les passagers suivent la barque. */
void UVCHistoiresSousSysteme::TickBord()
{
	FVector P;
	float Lacet = 0.f;
	if (!Barque(P, Lacet)) { return; }
	const FRotator R(0, Lacet, 0);
	for (const FString& Id : M->Ids())
	{
		FVCActeur* A = M->Trouver(Id);
		if (!A || !A->bBord) { continue; }
		A->P = P + R.RotateVector(A->Bord);
		A->Cap = A->CapVoulu = Lacet + A->BordCap;
		if (AActor* X = A->A.Get()) { X->SetActorLocationAndRotation(A->P, FRotator(0, A->Cap, 0)); }
	}
}

bool UVCHistoiresSousSysteme::Homme() const
{
	const IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(TEXT("vc.personnage"));
	return V && V->GetInt() == 1;
}

FVCActeur* UVCHistoiresSousSysteme::Acteur(const FString& Id) { return M->Trouver(Id); }

bool UVCHistoiresSousSysteme::Point(const TSharedPtr<FJsonValue>& V, FVector& P)
{
	if (!V.IsValid()) { return false; }
	if (V->Type == EJson::String)
	{
		const FString Id = V->AsString();
		if (Id == TEXT("joueur")) { P = PosJoueur(); return true; }
		if (const FVCActeur* A = M->Trouver(Id)) { P = A->P; return true; }
		return false;
	}
	if (V->Type != EJson::Array) { return false; }
	const TArray<TSharedPtr<FJsonValue>>& T = V->AsArray();
	if (Vec3(T, P)) { return true; }
	// ["acteur", devant, à droite, en haut]
	if (T.Num() >= 4 && T[0]->Type == EJson::String)
	{
		FVector O;
		float Cap = 0.f;
		const FString Id = T[0]->AsString();
		if (Id == TEXT("joueur")) { O = PosJoueur(); Cap = Joueur() ? Joueur()->GetActorRotation().Yaw : 0.f; }
		else if (const FVCActeur* A = M->Trouver(Id)) { O = A->P; Cap = A->Cap; }
		else { return false; }
		P = O + FRotator(0, Cap, 0).RotateVector(FVector(T[1]->AsNumber(), T[2]->AsNumber(), 0)) + FVector(0, 0, T[3]->AsNumber());
		return true;
	}
	return false;
}

TArray<FVector> UVCHistoiresSousSysteme::Chemin(const TSharedPtr<FJsonObject>& O, const TCHAR* Cle)
{
	TArray<FVector> L;
	for (const TSharedPtr<FJsonValue>& V : VCCle::A(O, Cle))
	{
		FVector P;
		if (Point(V, P)) { L.Add(P); }
	}
	return L;
}

void UVCHistoiresSousSysteme::Sol(FVector& P) const { M->Sol(P); }
void UVCHistoiresSousSysteme::Marcher(const FString& Id, const TArray<FVector>& Points, float V) { if (FVCActeur* A = M->Trouver(Id)) { M->Marcher(*A, Points, V); } }
void UVCHistoiresSousSysteme::Halte(const FString& Id) { if (FVCActeur* A = M->Trouver(Id)) { M->Halte(*A); } }
void UVCHistoiresSousSysteme::Placer(const FString& Id, const FVector& P, float Cap) { if (FVCActeur* A = M->Trouver(Id)) { M->Placer(*A, P, Cap); } }
void UVCHistoiresSousSysteme::Animer(const FString& Id, const FString& Clip, float Fondu) { if (FVCActeur* A = M->Trouver(Id)) { A->Repos = Clip; M->Animer(*A, Clip, Fondu); } }
void UVCHistoiresSousSysteme::Geste(const FString& Id, const FString& Clip, float Duree) { if (FVCActeur* A = M->Trouver(Id)) { M->Geste(*A, Clip, Duree); } }
void UVCHistoiresSousSysteme::Regarder(const FString& Id, const FString& Cible) { if (FVCActeur* A = M->Trouver(Id)) { A->Regarde = Cible; } }

void UVCHistoiresSousSysteme::Tourner(const FString& Id, const FString& Cible)
{
	FVCActeur* A = M->Trouver(Id);
	FVector P;
	if (A && Point(MakeShared<FJsonValueString>(Cible), P)) { A->CapVoulu = (P - A->P).Rotation().Yaw; }
}

void UVCHistoiresSousSysteme::Montrer(const FString& Id, bool bOui)
{
	FVCActeur* A = M->Trouver(Id);
	if (A && A->A.IsValid()) { A->A->SetActorHiddenInGame(!bOui); }
}

bool UVCHistoiresSousSysteme::Voit(const FVector& De, const FVector& Vers) const
{
	UWorld* W = Monde();
	if (!W) { return false; }
	FCollisionQueryParams Q(SCENE_QUERY_STAT(VCHistoireVue), true);
	if (const ACharacter* C = Joueur()) { Q.AddIgnoredActor(C); }
	for (const FString& Id : M->Ids()) { if (const FVCActeur* A = M->Trouver(Id); A && A->A.IsValid() && !A->bBloque) { Q.AddIgnoredActor(A->A.Get()); } }
	FHitResult H;
	return !W->LineTraceSingleByChannel(H, De, Vers, ECC_Visibility, Q);
}

TSharedPtr<FJsonObject> UVCHistoiresSousSysteme::DefActeur(const FString& Id) const
{
	return Liste.IsValidIndex(Active) ? VCCle::Obj(VCCle::Obj(Liste[Active].O, TEXT("acteurs")), *Id) : nullptr;
}

FVCActeur* UVCHistoiresSousSysteme::Poser(const FString& Id, const TSharedPtr<FJsonObject>& Place, bool bForcer)
{
	const TSharedPtr<FJsonObject> Def = DefActeur(Id);
	if (!Def.IsValid() || !Place.IsValid()) { return nullptr; }
	FVCActeur* A = M->Trouver(Id);
	const FString Tenant = VCCle::S(Place, TEXT("main"));
	FVector P = A ? A->P : FVector::ZeroVector;
	const bool bPoint = PointDe(TEXT("a"), Place, P);
	float Cap = VCCle::N(Place, TEXT("cap"), A ? A->Cap : 0.f);
	FVector V;
	if (PointDe(TEXT("vers"), Place, V)) { Cap = (V - P).Rotation().Yaw; }
	// « flot » : debout ou assis sur un décor (pirogue, ponton de planches), on ne le repose pas sur le sol ou le fond
	const bool bDecor = VCCle::S(Def, TEXT("genre"), TEXT("personne")) == TEXT("decor") || VCCle::B(Place, TEXT("flot"));
	bool bNeuf = false;
	if (!A)
	{
		if (bPoint && !bDecor) { Sol(P); }
		A = M->Creer(Id, Def, P, Cap);
		if (!A) { return nullptr; }
		bNeuf = true;
	}
	const bool bGarder = VCCle::B(Place, TEXT("garder"));
	if (!bNeuf && bPoint && !bGarder && (bForcer || bDecor || FVector::Dist2D(P, A->P) > 350.f))
	{
		if (!bDecor) { Sol(P); }
		M->Placer(*A, P, Cap);
	}
	else if (!bNeuf && !bGarder && A->bArrive && Place->HasField(TEXT("cap"))) { A->CapVoulu = Cap; }
	else if (!bNeuf && !bGarder && A->bArrive && Place->HasField(TEXT("vers"))) { A->CapVoulu = Cap; }
	if (A->A.IsValid()) { A->A->SetActorHiddenInGame(VCCle::B(Place, TEXT("cache"))); }
	{
		FVector Bd;
		if (Vec3(VCCle::A(Place, TEXT("bord")), Bd)) { M->Halte(*A); A->bBord = true; A->Bord = Bd; A->BordCap = VCCle::N(Place, TEXT("cap"), 0.f); }
		else if (Place->HasField(TEXT("a")) && !bGarder) { A->bBord = false; }
	}
	const FString Anim = VCCle::S(Place, TEXT("anim"));
	if (!Anim.IsEmpty()) { A->Repos = Anim; }
	else if (bNeuf) { A->Repos = A->Genre == FVCActeur::EGenre::Bete ? TEXT("debout") : TEXT("idle_neutral_01"); }
	if (A->Genre != FVCActeur::EGenre::Decor && A->bArrive) { M->Animer(*A, A->Repos, bNeuf ? 0.f : 0.5f); }
	A->Regarde = VCCle::S(Place, TEXT("regarde"));
	A->Descente = VCCle::N(Place, TEXT("descente"), 0.f);
	A->Penche = VCCle::N(Place, TEXT("penche"), 0.f);
	if (!Tenant.IsEmpty())
	{
		FVector Dec = FVector::ZeroVector, R = FVector::ZeroVector;
		Vec3(VCCle::A(Place, TEXT("decale")), Dec);
		Vec3(VCCle::A(Place, TEXT("rot")), R);
		const FName Os(*VCCle::S(Place, TEXT("os"), TEXT("Bip01-R-Hand")));
		if (Tenant == TEXT("joueur"))
		{
			UVCInteractionSousSysteme* In = Interactions();
			M->Tenir(*A, In ? In->CorpsCamille() : nullptr, TEXT("hand_r"), Dec, FRotator(R.X, R.Y, R.Z));
		}
		else if (FVCActeur* Q = M->Trouver(Tenant)) { M->Tenir(*A, Q->C.Get(), Os, Dec, FRotator(R.X, R.Y, R.Z)); }
		A->Porteur = Tenant;
	}
	else if (!A->Porteur.IsEmpty())
	{
		M->Tenir(*A, nullptr, NAME_None);
		if (bPoint) { M->Placer(*A, P, Cap); }
	}
	return A;
}

TSharedPtr<FJsonObject> UVCHistoiresSousSysteme::Presents(const FString& Etape, int32 Profondeur) const
{
	TSharedPtr<FJsonObject> R = MakeShared<FJsonObject>();
	if (!Liste.IsValidIndex(Active) || Profondeur > 24) { return R; }
	const TSharedPtr<FJsonObject> E_ = Liste[Active].Etape(Etape);
	const FString Base = VCCle::S(E_, TEXT("base"));
	if (!Base.IsEmpty()) { R = Presents(Base, Profondeur + 1); }
	if (const TSharedPtr<FJsonObject> P = VCCle::Obj(E_, TEXT("presents")))
	{
		for (const auto& K : P->Values)
		{
			// « si », « sauf », « images » : présent seulement à ces conditions
			if (K.Value->Type == EJson::Object && Condition(K.Value->AsObject())) { R->SetField(FString(K.Key), K.Value); }
			else { R->RemoveField(FString(K.Key)); }
		}
	}
	return R;
}

void UVCHistoiresSousSysteme::Synchroniser(const TSharedPtr<FJsonObject>& P, bool bForcer)
{
	for (const FString& Id : M->Ids()) { if (!P->HasField(Id)) { M->Detruire(Id); } }
	// d'abord les porteurs, ensuite ce qu'ils tiennent
	for (int32 Passe = 0; Passe < 2; ++Passe)
	{
		for (const auto& K : P->Values)
		{
			const TSharedPtr<FJsonObject> Q = K.Value->AsObject();
			if (Q.IsValid() && Q->HasField(TEXT("main")) == (Passe == 1)) { Poser(FString(K.Key), Q, bForcer); }
		}
	}
}

// ------------------------------------------------------------------ actions écrites

void UVCHistoiresSousSysteme::Action(const TSharedPtr<FJsonObject>& A, bool bFin)
{
	if (!A.IsValid() || !Condition(A)) { return; }
	const FString Qui = VCCle::S(A, TEXT("qui"));
	FVCActeur* X = Qui.IsEmpty() ? nullptr : M->Trouver(Qui);
	const FString Dit = VCCle::S(A, TEXT("dit"));
	if (!Dit.IsEmpty())
	{
		if (!bFin)
		{
			Dire(Qui, Dit, VCCle::N(A, TEXT("duree"), 0.f), VCCle::S(A, TEXT("voix")));
			const FString G = VCCle::S(A, TEXT("geste"));
			if (X && !G.IsEmpty()) { M->Geste(*X, G, VCCle::N(A, TEXT("duree"), 3.f)); }
		}
		return;
	}
	if (X)
	{
		FVector P;
		if (Vec3(VCCle::A(A, TEXT("bord")), P)) { M->Halte(*X); X->bBord = true; X->Bord = P; X->BordCap = VCCle::N(A, TEXT("cap"), 0.f); }
		else if (A->HasField(TEXT("place")) || A->HasField(TEXT("va"))) { X->bBord = false; }
		if (PointDe(TEXT("place"), A, P))
		{
			if (X->Genre != FVCActeur::EGenre::Decor && !VCCle::B(A, TEXT("flot"))) { Sol(P); }
			M->Placer(*X, P, VCCle::N(A, TEXT("cap"), X->Cap));
		}
		const TArray<FVector> Ch = Chemin(A, TEXT("va"));
		if (Ch.Num())
		{
			if (bFin)
			{
				FVector Q = Ch.Last();
				if (X->Genre != FVCActeur::EGenre::Decor) { Sol(Q); }
				const FVector Avant = Ch.Num() > 1 ? Ch[Ch.Num() - 2] : X->P;
				M->Placer(*X, Q, (Ch.Last() - Avant).Rotation().Yaw);
			}
			else { M->Marcher(*X, Ch, VCCle::N(A, TEXT("vitesse"), 110.f)); X->Secousse = VCCle::N(A, TEXT("secoue"), 0.f); }
		}
		const FString An = VCCle::S(A, TEXT("anim"));
		if (!An.IsEmpty())
		{
			if (A->HasField(TEXT("duree"))) { if (!bFin) { M->Geste(*X, An, VCCle::N(A, TEXT("duree"), 3.f)); } }
			else { X->Repos = An; if (X->bArrive) { M->Animer(*X, An, bFin ? 0.f : 0.5f); } }
		}
		if (A->HasField(TEXT("regarde"))) { X->Regarde = VCCle::S(A, TEXT("regarde")); }
		if (A->HasField(TEXT("tourne"))) { Tourner(Qui, VCCle::S(A, TEXT("tourne"))); }
		if (A->HasField(TEXT("montre"))) { Montrer(Qui, VCCle::B(A, TEXT("montre"), true)); }
		if (A->HasField(TEXT("descente"))) { X->Descente = VCCle::N(A, TEXT("descente"), 0.f); }
		if (A->HasField(TEXT("penche"))) { X->Penche = VCCle::N(A, TEXT("penche"), 0.f); }
		if (A->HasField(TEXT("main")))
		{
			const FString T = VCCle::S(A, TEXT("main"));
			if (FVCActeur* Q = M->Trouver(T)) { M->Tenir(*X, Q->C.Get(), FName(*VCCle::S(A, TEXT("os"), TEXT("Bip01-R-Hand")))); X->Porteur = T; }
			else { M->Tenir(*X, nullptr, NAME_None); }
		}
	}
	FVector J;
	if (PointDe(TEXT("joueur"), A, J)) { Teleporter(J, VCCle::N(A, TEXT("cap"), 0.f)); }
	const FString Son = VCCle::S(A, TEXT("son"));
	if (!Son.IsEmpty() && !bFin) { SonA(Son, VCCle::S(A, TEXT("a")), VCCle::N(A, TEXT("volume"), 1.f), VCCle::N(A, TEXT("portee"), 2500.f)); }
	// effets : « eau » {a, force, duree, rayon} et « chute » {de, vers, cap, bascule, duree} (le personnage joueur tombe)
	const TSharedPtr<FJsonObject> Ea = VCCle::Obj(A, TEXT("eau")), Ch = VCCle::Obj(A, TEXT("chute"));
	if ((Ea || Ch) && !bFin)
	{
		if (!Effets) { Effets = MakeShared<FVCEffets>(); }
		FVector Pa, Pb;
		if (Ea && PointDe(TEXT("a"), Ea, Pa)) { Effets->Eau(Monde(), Pa, VCCle::N(Ea, TEXT("force"), 1.f), VCCle::N(Ea, TEXT("duree"), 3.f), VCCle::N(Ea, TEXT("rayon"), 80.f), VCCle::B(Ea, TEXT("sang"))); }
		if (Ch && PointDe(TEXT("de"), Ch, Pa) && PointDe(TEXT("vers"), Ch, Pb)) { Effets->Chute(Joueur(), Pa, Pb, VCCle::N(Ch, TEXT("cap"), 0.f), VCCle::N(Ch, TEXT("bascule"), 95.f), VCCle::N(Ch, TEXT("duree"), 1.2f)); }
	}
	const FString Ret = VCCle::S(A, TEXT("retenir"));
	if (!Ret.IsEmpty()) { Retenir(Ret); }
	if (A->HasField(TEXT("porter"))) { Porter(VCCle::S(A, TEXT("porter"))); }
	const FString Not = VCCle::S(A, TEXT("notifier"));
	if (!Not.IsEmpty() && !bFin) { Notifier(Not); }
}

void UVCHistoiresSousSysteme::TickActions(float Dt)
{
	TActions += Dt;
	for (int32 i = 0; i < Actions.Num(); )
	{
		if (Actions[i].T <= TActions)
		{
			const TSharedPtr<FJsonObject> A = Actions[i].A;
			Actions.RemoveAt(i);
			Action(A, false);
		}
		else { ++i; }
	}
}

// ------------------------------------------------------------------ paroles, caméra, sons

FString UVCHistoiresSousSysteme::Accorder(const FString& T) const { return UVCDialogueSousSysteme::RecitAccorder(T); }

void UVCHistoiresSousSysteme::Dire(const FString& Qui, const FString& Texte, float Duree, const FString& Voix)
{
	FString Nom = Qui;
	if (Qui == TEXT("narrateur") || Qui.IsEmpty()) { Nom.Reset(); }
	else if (Qui == TEXT("joueur") || Qui == TEXT("camille")) { Nom = Accorder(TEXT("{nom}")); }
	else if (const TSharedPtr<FJsonObject> D = DefActeur(Qui)) { Nom = VCCle::S(D, TEXT("nom"), Qui); }
	E.Qui = Nom;
	E.Replique = Accorder(Texte);
	E.RepliqueT = 0.f;
	E.RepliqueDuree = Duree > 0.f ? Duree : FMath::Clamp(1.2f + E.Replique.Len() / 14.f, 2.f, 12.f);
	if (Liste.IsValidIndex(Active))
	{
		// prise de la réplique : « voix » si elle est nommée, sinon l'empreinte de « qui|texte » (tools/generer_voix.py fait de même)
		FString Nom_ = Voix;
		if (Nom_.IsEmpty())
		{
			const FString Cle = (Qui.IsEmpty() ? FString(TEXT("narrateur")) : Qui) + TEXT("|") + Texte;
			const FTCHARToUTF8 U(*Cle);
			FMD5 Md5;
			Md5.Update(reinterpret_cast<const uint8*>(U.Get()), U.Length());
			uint8 D[16];
			Md5.Final(D);
			Nom_ = TEXT("d_") + BytesToHex(D, 5).ToLower();
		}
		const FString DossierV = Liste[Active].Dossier / TEXT("voix");
		FString F = DossierV / (Nom_ + TEXT("_h.wav"));
		if (!Homme() || !FPaths::FileExists(F)) { F = DossierV / (Nom_ + TEXT(".wav")); }
		if (FPaths::FileExists(F))
		{
			Taire();
			SonA(F, FString(), 1.f, 0.f);
			VoixDite = DernierSon;
			TArray<uint8> Octets;
			if (const FVCActeur* A = M->Trouver(Qui); A && A->A.IsValid() && FFileHelper::LoadFileToArray(Octets, *F) && Octets.Num() > 44)
			{
				FVCLevres::Parler(A->A.Get(), FVCLevres::Enveloppe(Octets.GetData() + 44, Octets.Num() - 44, 24000, 1));
				Bouche = A->A;
			}
			Journal(TEXT("voix : ") + FPaths::GetCleanFilename(F));
			const float Secondes = FMath::Max(0.f, float(IFileManager::Get().FileSize(*F) - 44) / 48000.f);   // 24 kHz, 16 bits, mono
			E.RepliqueDuree = FMath::Max(Secondes + 0.35f, 1.5f);
		}
	}
	Journal(FString::Printf(TEXT("%s : %s"), *Nom, *E.Replique));
}

void UVCHistoiresSousSysteme::Notifier(const FString& T) { E.Toast = Accorder(T); E.ToastT = 0.f; }

void UVCHistoiresSousSysteme::Fiche(const FString& Image_, const FString& Titre, const FString& Texte)
{
	E.bFiche = true;
	E.FicheImage = Image_.IsEmpty() || !Liste.IsValidIndex(Active) ? FString() : Liste[Active].Dossier / TEXT("images") / Image_;
	E.FicheTitre = Accorder(Titre);
	E.FicheTexte = Accorder(Texte);
}

FSlateBrush* UVCHistoiresSousSysteme::Image(const FString& Fichier)
{
	if (const TSharedPtr<FSlateDynamicImageBrush>* B = Images.Find(Fichier)) { return B->Get(); }
	TSharedPtr<FSlateDynamicImageBrush> Br;
	TArray<uint8> Octets;
	FImage Img;
	if (FFileHelper::LoadFileToArray(Octets, *Fichier) && FImageUtils::DecompressImage(Octets.GetData(), Octets.Num(), Img))
	{
		Img.ChangeFormat(ERawImageFormat::BGRA8, EGammaSpace::sRGB);
		const FName Nom(*(TEXT("VCHistoire_") + Fichier));
		TArray<uint8> Pix(Img.RawData.GetData(), Img.RawData.Num());
		if (FSlateApplication::Get().GetRenderer()->GenerateDynamicImageResource(Nom, Img.SizeX, Img.SizeY, Pix))
		{
			Br = MakeShared<FSlateDynamicImageBrush>(Nom, FVector2D(Img.SizeX, Img.SizeY));
		}
	}
	Images.Add(Fichier, Br);
	return Br.Get();
}

void UVCHistoiresSousSysteme::Camera(const FVector& Position, const FVector& Cible_, float Champ, float Ouverture)
{
	APlayerController* PC = Controleur();
	UWorld* W = Monde();
	if (!PC || !W) { return; }
	if (!Vue.IsValid())
	{
		Vue = W->SpawnActor<ACameraActor>(Position, (Cible_ - Position).Rotation());
		if (!Vue.IsValid()) { return; }
		Vue->GetCameraComponent()->bConstrainAspectRatio = false;
	}
	Vue->SetActorLocationAndRotation(Position, (Cible_ - Position).Rotation());
	UCameraComponent* C = Vue->GetCameraComponent();
	C->SetFieldOfView(Champ);
	C->PostProcessSettings.bOverride_DepthOfFieldFstop = Ouverture > 0.f;
	C->PostProcessSettings.DepthOfFieldFstop = Ouverture;
	C->PostProcessSettings.bOverride_DepthOfFieldFocalDistance = Ouverture > 0.f;
	C->PostProcessSettings.DepthOfFieldFocalDistance = FVector::Dist(Position, Cible_);
	// l'exposition est manuelle : ouvrir le diaphragme pour le flou brûlait l'image. La vitesse compense (f/4 à 1/60 : celle de la vue du jeu).
	C->PostProcessSettings.bOverride_CameraShutterSpeed = Ouverture > 0.f;
	C->PostProcessSettings.CameraShutterSpeed = Ouverture > 0.f ? 960.f / (Ouverture * Ouverture) : 60.f;
	if (PC->GetViewTarget() != Vue.Get()) { PC->SetViewTarget(Vue.Get()); }
}

void UVCHistoiresSousSysteme::CameraRendre(float Fondu)
{
	APlayerController* PC = Controleur();
	if (PC && Vue.IsValid() && PC->GetViewTarget() == Vue.Get())
	{
		if (Fondu > 0.f) { PC->SetViewTargetWithBlend(PC->GetPawn(), Fondu, VTBlend_EaseInOut, 2.f); }
		else { PC->SetViewTarget(PC->GetPawn()); }
	}
	if (Vue.IsValid()) { Vue->SetLifeSpan(FMath::Max(Fondu, 0.1f) + 0.5f); Vue.Reset(); }
}

void UVCHistoiresSousSysteme::Expo(float EV)
{
	APlayerController* PC = Controleur();
	AActor* V = PC ? PC->GetViewTarget() : nullptr;
	if (!V || V == PC->GetPawn()) { return; }
	UCameraComponent* C = V->FindComponentByClass<UCameraComponent>();
	if (!C) { return; }
	// le gain de couleur : ne remplace pas le biais d'exposition réglé par le niveau, et adoucit aussi les halos
	const float G = FMath::Pow(2.f, EV);
	if (EV != 0.f && !C->PostProcessSettings.bOverride_ColorGain) { UE_LOG(LogVCHistoire, Log, TEXT("expo %.2f sur %s (%s)"), EV, *V->GetName(), *C->GetName()); }
	C->PostProcessSettings.bOverride_ColorGain = EV != 0.f;
	C->PostProcessSettings.ColorGain = FVector4(G, G, G, 1.f);
}

void UVCHistoiresSousSysteme::Lumiere(const FVector& Position, float Candelas)
{
	UWorld* W = Monde();
	if (!Appoint.IsValid())
	{
		if (Candelas <= 0.f || !W) { return; }
		AActor* A = W->SpawnActor<AActor>();
		if (!A) { return; }
		UPointLightComponent* L = NewObject<UPointLightComponent>(A);
		L->SetMobility(EComponentMobility::Movable);
		A->SetRootComponent(L);
		L->RegisterComponent();
		L->SetCastShadows(false);
		L->SetIntensityUnits(ELightUnits::Candelas);
		L->SetAttenuationRadius(650.f);
		L->SetSourceRadius(25.f);
		L->SetLightColor(FLinearColor(1.f, 0.72f, 0.45f));
		Appoint = L;
	}
	Appoint->SetWorldLocation(Position);
	Appoint->SetIntensity(Candelas);
	Appoint->SetVisibility(Candelas > 0.f);
}

void UVCHistoiresSousSysteme::Carton(const FString& Titre, const FString& Texte, float Duree)
{
	E.CartonTitre = Accorder(Titre);
	E.CartonTexte = Accorder(Texte);
	E.CartonT = 0.f;
	E.CartonDuree = Duree;
}

void UVCHistoiresSousSysteme::Figer(bool bOui)
{
	APlayerController* PC = Controleur();
	if (!PC || bOui == bFige) { return; }
	bFige = bOui;
	PC->SetIgnoreMoveInput(bOui);
	PC->SetIgnoreLookInput(bOui);
	if (bOui) { if (ACharacter* C = Joueur()) { C->GetCharacterMovement()->StopMovementImmediately(); } }
}

void UVCHistoiresSousSysteme::SonA(const FString& Son, const FString& Id, float Volume, float Portee)
{
	UWorld* W = Monde();
	if (!W) { return; }
	USoundBase* B = nullptr;
	if (Son.EndsWith(TEXT(".wav")))
	{
		FString F = Son;
		if (!FPaths::FileExists(F) && Liste.IsValidIndex(Active)) { F = Liste[Active].Dossier / TEXT("sons") / Son; }
		if (!FPaths::FileExists(F)) { F = FPaths::ProjectDir() / TEXT("Data/rencontres") / Son; }
		TArray<uint8> D;
		if (!FFileHelper::LoadFileToArray(D, *F) || D.Num() < 44) { return; }
		int32 I = 12, Frequence = 0, Canaux = 1, Debut = 0, Long = 0;
		while (I + 8 <= D.Num())
		{
			const uint32 T = *reinterpret_cast<const uint32*>(&D[I]), N = *reinterpret_cast<const uint32*>(&D[I + 4]);
			if (T == 0x20746d66u) { Canaux = *reinterpret_cast<const uint16*>(&D[I + 10]); Frequence = *reinterpret_cast<const int32*>(&D[I + 12]); }
			if (T == 0x61746164u) { Debut = I + 8; Long = FMath::Min<int32>(N, D.Num() - I - 8); break; }
			I += 8 + N + (N & 1);
		}
		if (!Frequence || !Long) { return; }
		USoundWaveProcedural* O = NewObject<USoundWaveProcedural>(this, NAME_None, RF_Transient);
		O->SetSampleRate(Frequence);
		O->NumChannels = Canaux;
		O->Duration = float(Long) / (2 * Canaux * Frequence);
		O->QueueAudio(D.GetData() + Debut, Long);
		B = O;
	}
	else
	{
		const FString Chemin = Son.Contains(TEXT(".")) ? Son : Son + TEXT(".") + FPaths::GetBaseFilename(Son);
		B = LoadObject<USoundBase>(nullptr, *Chemin);
	}
	if (!B) { return; }
	FVCActeur* A = Id.IsEmpty() ? nullptr : M->Trouver(Id);
	UAudioComponent* C = nullptr;
	if (A && A->A.IsValid() && Portee > 0.f)
	{
		USoundAttenuation* At = NewObject<USoundAttenuation>(this);
		At->Attenuation.bAttenuate = true;
		At->Attenuation.bSpatialize = true;
		At->Attenuation.AttenuationShapeExtents = FVector(200.f);
		At->Attenuation.FalloffDistance = Portee;
		C = UGameplayStatics::SpawnSoundAttached(B, A->A->GetRootComponent(), NAME_None, FVector(0, 0, 140), EAttachLocation::KeepRelativeOffset, true, Volume, 1.f, 0.f, At);
		A->Son = C;
	}
	else { C = UGameplayStatics::SpawnSound2D(W, B, Volume); }
	if (C && B->IsA<USoundWaveProcedural>()) { C->StopDelayed(B->Duration + 0.2f); }
	DernierSon = C;
}

void UVCHistoiresSousSysteme::Taire()
{
	if (Bouche.IsValid()) { FVCLevres::Taire(Bouche.Get()); }
	Bouche.Reset();
	if (UAudioComponent* V = VoixDite.Get()) { V->FadeOut(0.15f, 0.f); }
	VoixDite.Reset();
}

bool UVCHistoiresSousSysteme::ToucheAppuyee(const FName& Touche) const
{
	const APlayerController* PC = Controleur();
	return PC && PC->IsInputKeyDown(FKey(Touche));
}

// ------------------------------------------------------------------ souvenirs, dialogues, temps

void UVCHistoiresSousSysteme::Retenir(const FString& X)
{
	if (UVCDialogueSousSysteme* D = UVCDialogueSousSysteme::Obtenir(Monde())) { D->RecitRetenir(X); }
	Journal(TEXT("retenu : ") + X);
}

bool UVCHistoiresSousSysteme::Souvenir(const FString& X) const
{
	// le personnage peut changer en cours d'histoire
	if (X == TEXT("joueur.homme")) { return Homme(); }
	if (X == TEXT("joueur.femme")) { return !Homme(); }
	const UVCDialogueSousSysteme* D = UVCDialogueSousSysteme::Obtenir(Monde());
	return D && D->RecitSouvenir(X);
}

bool UVCHistoiresSousSysteme::Condition(const TSharedPtr<FJsonObject>& C) const
{
	if (!C.IsValid()) { return true; }
	TArray<FString> Si, Sauf;
	C->TryGetStringArrayField(TEXT("si"), Si);
	C->TryGetStringArrayField(TEXT("sauf"), Sauf);
	for (const FString& X : Si) { if (!Souvenir(X)) { return false; } }
	for (const FString& X : Sauf) { if (Souvenir(X)) { return false; } }
	const FString Mo = VCCle::S(C, TEXT("moment"));
	if (!Mo.IsEmpty() && (Mo == TEXT("soir")) != Nuit()) { return false; }
	const FString Im = VCCle::S(C, TEXT("images"));
	if (!Im.IsEmpty() && (Im == TEXT("dures")) != (CVarImages.GetValueOnGameThread() != 0)) { return false; }
	if (C->HasField(TEXT("pluie")))
	{
		const UVCMeteoSousSysteme* X = UVCMeteoSousSysteme::Obtenir(Monde());
		if (VCCle::B(C, TEXT("pluie")) != (X && X->GetPluie() > 0.05f)) { return false; }
	}
	return true;
}

bool UVCHistoiresSousSysteme::Nuit() const
{
	UWorld* W = Monde();
	if (!W) { return false; }
	const FString Niveau = NiveauCourant();
	if (Niveau != TEXT("ville"))
	{
		float H = 12.f;
		if (const UVCBayouSousSysteme* Ba = W->GetSubsystem<UVCBayouSousSysteme>(); Ba && Niveau == TEXT("bayou")) { H = Ba->LireHeure(); }
		else if (const UVCGardenSousSysteme* Ga = W->GetSubsystem<UVCGardenSousSysteme>()) { H = Ga->LireHeure(); }
		return H > 19.5f || H < 6.f;
	}
	UMaterialParameterCollection* C = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Ville/Materiaux/MPC_Ville.MPC_Ville"));
	UMaterialParameterCollectionInstance* I = C ? W->GetParameterCollectionInstance(C) : nullptr;
	float V = 0.f;
	return I && I->GetScalarParameterValue(TEXT("Nuit"), V) && V > 0.5f;
}

void UVCHistoiresSousSysteme::Moment(const FString& Mo, const FString& Temps)
{
	UWorld* W = Monde();
	if (!W) { return; }
	if (!Mo.IsEmpty())
	{
		const bool bVeut = Mo == TEXT("soir") || Mo == TEXT("nuit");
		const FString Niveau = NiveauCourant();
		if (Niveau == TEXT("ville"))
		{
			APlayerController* PC = Controleur();
			APawn* P = PC ? PC->GetPawn() : nullptr;
			if (P && Nuit() != bVeut)
			{
				for (TFieldIterator<UFunction> It(P->GetClass()); It; ++It)
				{
					if (It->GetName().StartsWith(TEXT("InpActEvt_N_")))
					{
						uint8* Param = static_cast<uint8*>(FMemory_Alloca(FMath::Max<int32>(It->ParmsSize, 1)));
						FMemory::Memzero(Param, It->ParmsSize);
						P->ProcessEvent(*It, Param);
						break;
					}
				}
			}
		}
		else
		{
			// bayou et Garden : l'heure se règle sur leur sous-système ; celle d'avant l'histoire est gardée
			const float H = Mo.IsNumeric() ? FCString::Atof(*Mo) : Mo == TEXT("nuit") ? 22.5f : bVeut ? 20.3f : Mo == TEXT("aube") ? 6.3f : 10.f;
			if (UVCBayouSousSysteme* Ba = W->GetSubsystem<UVCBayouSousSysteme>(); Ba && Niveau == TEXT("bayou"))
			{
				if (IConsoleVariable* Vit = IConsoleManager::Get().FindConsoleVariable(TEXT("vc.bayou.heure.vitesse")))
				{
					if (VitesseHeure < 0.f) { VitesseHeure = Vit->GetFloat(); }
					Vit->Set(0.f, ECVF_SetByCode);
				}
				if (HeureAvant < 0.f) { HeureAvant = Ba->LireHeure(); }
				Ba->ReglerHeure(H);
			}
			else if (UVCGardenSousSysteme* Ga = W->GetSubsystem<UVCGardenSousSysteme>(); Ga && Niveau == TEXT("garden"))
			{
				if (HeureAvant < 0.f) { HeureAvant = Ga->LireHeure(); }
				Ga->ReglerHeure(H);
			}
		}
	}
	if (!Temps.IsEmpty())
	{
		if (UVCMeteoSousSysteme* X = UVCMeteoSousSysteme::Obtenir(W))
		{
			for (int32 i = 0; i < X->Nombre(); ++i)
			{
				if (X->Nom(i).Equals(Temps, ESearchCase::IgnoreCase)) { X->Choisir(i, false, false); break; }
			}
		}
	}
}

UVCInteractionSousSysteme* UVCHistoiresSousSysteme::Interactions() const
{
	UWorld* W = Monde();
	return W ? W->GetSubsystem<UVCInteractionSousSysteme>() : nullptr;
}

void UVCHistoiresSousSysteme::Porter(const FString& Id)
{
	if (!Porte_.IsEmpty() && Porte_ != Id) { M->Detruire(Porte_); }
	Porte_ = Id;
	if (FVCActeur* A = M->Trouver(Id))
	{
		UVCInteractionSousSysteme* In = Interactions();
		M->Tenir(*A, In ? In->CorpsCamille() : nullptr, TEXT("hand_r"));
		A->Porteur = TEXT("joueur");
	}
}

bool UVCHistoiresSousSysteme::Parler(const FString& Qui, const FString& Dialogue)
{
	UVCDialogueSousSysteme* D = UVCDialogueSousSysteme::Obtenir(Monde());
	FVCActeur* A = M->Trouver(Qui);
	if (!D || !A || !A->A.IsValid() || !Liste.IsValidIndex(Active) || bDialogueOuvert) { return false; }
	const FString Id = Liste[Active].Id + TEXT(":") + Dialogue;
	// les autres membres du groupe écoutent et peuvent prendre la parole (étiquettes vc_qui)
	TArray<FString> Groupe;
	if (const TSharedPtr<FJsonObject> C = VCCle::Obj(VCCle::Obj(Liste[Active].O, TEXT("dialogues")), *Dialogue)) { C->TryGetStringArrayField(TEXT("groupe"), Groupe); }
	Groupe.AddUnique(Qui);
	for (const FString& G : Groupe)
	{
		if (FVCActeur* B = M->Trouver(G); B && B->A.IsValid())
		{
			M->Dialogue(*B, true);
			B->A->Tags.AddUnique(TEXT("VC_Dialogue"));
			if (Groupe.Num() > 1) { B->A->Tags.AddUnique(FName(*(TEXT("vc_groupe=h_") + Liste[Active].Id))); }
		}
	}
	TerminesAvant = D->RecitTermines();
	if (!D->OuvrirRecit(A->A.Get(), Id))
	{
		for (const FString& G : Groupe) { if (FVCActeur* B = M->Trouver(G)) { M->Dialogue(*B, false); } }
		return false;
	}
	DialogueEnCours = Dialogue;
	DialogueQui = FString::Join(Groupe, TEXT(","));
	bDialogueOuvert = true;
	E.Replique.Reset();
	Journal(TEXT("conversation : ") + Dialogue);
	return true;
}

bool UVCHistoiresSousSysteme::EnDialogue() const
{
	const UVCDialogueSousSysteme* D = UVCDialogueSousSysteme::Obtenir(Monde());
	return bDialogueOuvert || (D && D->EstOuverte());
}

void UVCHistoiresSousSysteme::TickDialogue(float Dt)
{
	if (!bDialogueOuvert) { return; }
	UVCDialogueSousSysteme* D = UVCDialogueSousSysteme::Obtenir(Monde());
	if (D && D->EstOuverte()) { return; }
	bDialogueOuvert = false;
	if (D && Liste.IsValidIndex(Active) && D->RecitTermines() > TerminesAvant && D->RecitDernier() == Liste[Active].Id + TEXT(":") + DialogueEnCours)
	{
		Finis.Add(DialogueEnCours);
	}
	TArray<FString> G;
	DialogueQui.ParseIntoArray(G, TEXT(","));
	for (const FString& X : G) { if (FVCActeur* B = M->Trouver(X)) { M->Dialogue(*B, false); } }
}

// ------------------------------------------------------------------ déroulement

void UVCHistoiresSousSysteme::Teleporter(const FVector& P, float Cap)
{
	ACharacter* C = Joueur();
	APlayerController* PC = Controleur();
	if (!C || !PC) { return; }
	// encore dans la barque : on la quitte, sinon elle garde le passager tant qu'il reste à moins de 9 m
	if (UWorld* W = Monde()) { if (UVCBayouSousSysteme* Ba = W->GetSubsystem<UVCBayouSousSysteme>(); Ba && Ba->ABord()) { Ba->Lacher(); } }
	C->GetCharacterMovement()->StopMovementImmediately();
	C->TeleportTo(P + FVector(0, 0, C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 4.f), FRotator(0, Cap, 0), false, true);
	PC->SetControlRotation(FRotator(-8.f, Cap, 0.f));
}

void UVCHistoiresSousSysteme::Demarrer(int32 i, bool bDuDebut, bool bRejoindre)
{
	if (!Liste.IsValidIndex(i)) { return; }
	FVCHistoire& H = Liste[i];
	Quitter(true);
	Active = i;
	Suivie = H.Id;
	FVCPartie& P = Parties.FindOrAdd(H.Id);
	const bool bNeuve = bDuDebut || P.Etat != TEXT("en_cours") || !H.Etape(P.Etape).IsValid();
	if (UVCDialogueSousSysteme* D = UVCDialogueSousSysteme::Obtenir(Monde()))
	{
		D->RecitFichierSouvenirs(DossierPartie() / TEXT("souvenirs.json"));
		D->RecitCharger(H.Dossier / TEXT("histoire.json"), H.Id + TEXT(":"));
		bSouvenirsHistoire = true;
	}
	if (bNeuve)
	{
		P.Etat = TEXT("en_cours");
		P.Etape = VCCle::S(H.O, TEXT("debut"));
		P.Acte = 0;
		P.ActeEtape.Reset();
		P.ActeSouvenirs.Reset();
		// recommencer une histoire oublie ce qu'on y avait choisi (les souvenirs « <id>.… »)
		const FString F = DossierPartie() / TEXT("souvenirs.json");
		FString T;
		TArray<TSharedPtr<FJsonValue>> V, G;
		if (FFileHelper::LoadFileToString(T, *F) && FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(T), V))
		{
			for (const auto& X : V) { if (!X->AsString().StartsWith(H.Id + TEXT("."))) { G.Add(X); } }
			FString S;
			FJsonSerializer::Serialize(G, TJsonWriterFactory<>::Create(&S));
			FFileHelper::SaveStringToFile(S, *F, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
			if (UVCDialogueSousSysteme* D = UVCDialogueSousSysteme::Obtenir(Monde())) { D->RecitFichierSouvenirs(F); }
		}
		const TSharedPtr<FJsonObject> Dep = VCCle::Obj(H.O, TEXT("depart"));
		if (!Vec3(VCCle::A(Dep, TEXT("a")), P.Joueur)) { P.Joueur = PosJoueur(); }
		P.Cap = VCCle::N(Dep, TEXT("cap"), 0.f);
	}
	// voyager ou se replacer
	const TSharedPtr<FJsonObject> Et = H.Etape(P.Etape);
	const FString Niveau = VCCle::S(Et, TEXT("niveau"), H.Niveau);
	if (bRejoindre)
	{
		FVector J = P.Joueur;
		float Cap = P.Cap;
		if (Vec3(VCCle::A(Et, TEXT("reprise")), J)) { const TArray<TSharedPtr<FJsonValue>> R = VCCle::A(Et, TEXT("reprise")); Cap = R.IsValidIndex(3) ? float(R[3]->AsNumber()) : Cap; }
		if (Niveau != NiveauCourant())
		{
			bARejoindre = true;
			RejoindreP = J;
			RejoindreCap = Cap;
			const int32 N = IndiceNiveau(Niveau);
			Ecrire();
			Quitter(true);
			Suivie = H.Id;
			Ecrire();
			UGameplayStatics::OpenLevel(Monde(), CHEMINS_CARTES[N]);
			return;
		}
		Teleporter(J, Cap);
	}
	const FString Etape = P.Etape;
	if (bNeuve) { Notifier(TEXT("Nouvelle histoire : ") + H.Titre); }
	E.TitreT = 0.f;
	Entrer(Etape);
	// reprendre un acte qui commence en barque : on est assis dedans, pas à côté dans l'eau
	if (bRejoindre && VCCle::S(Et, TEXT("type")) == TEXT("barque")) { Monter(); }
}

void UVCHistoiresSousSysteme::Entrer(const FString& Nom, bool bRejouee)
{
	if (!Liste.IsValidIndex(Active)) { return; }
	FVCHistoire& H = Liste[Active];
	if (Obj) { Obj->Sortir(*this); Obj.Reset(); }
	if (Effets) { Effets->Arreter(Joueur()); }
	Actions.Reset();
	TActions = 0.f;
	TEtape = 0.f;
	TLimite = 0.f;
	if (ActeT >= 0.f) { ActeT = -1.f; E.Voile = 0.f; if (bFigeActe) { Figer(false); } }
	bReussi = bEchec = false;
	IssueReussite.Reset();
	Jauge(-1.f, FString());
	FermerFiche();
	Lumiere(FVector::ZeroVector, 0.f);
	const TSharedPtr<FJsonObject> Et = H.Etape(Nom);
	if (!Et.IsValid()) { UE_LOG(LogVCHistoire, Error, TEXT("%s : étape inconnue « %s »"), *H.Id, *Nom); Quitter(true); return; }
	IdEtape = Nom;
	Journal(FString::Printf(TEXT("== étape %s (%s)"), *Nom, *VCCle::S(Et, TEXT("type"))));
	FVCPartie& P = Parties.FindOrAdd(H.Id);
	P.Etape = Nom;
	if (!bRejouee && VCCle::S(Et, TEXT("niveau"), H.Niveau) == NiveauCourant())
	{
		P.Joueur = PosJoueur();
		P.Cap = Joueur() ? Joueur()->GetActorRotation().Yaw : 0.f;
	}
	// début d'un acte : on garde de quoi le reprendre
	const TArray<TSharedPtr<FJsonValue>> Actes = VCCle::A(H.O, TEXT("actes"));
	TSharedPtr<FJsonObject> Acte;
	int32 NumeroActe = 0;
	for (int32 k = 0; k < Actes.Num(); ++k)
	{
		const TSharedPtr<FJsonObject> X = Actes[k]->AsObject();
		if (VCCle::S(X, TEXT("debut")) == Nom) { Acte = X; NumeroActe = FMath::RoundToInt(VCCle::N(X, TEXT("n"), k + 1.f)); break; }
	}
	if (Acte && !bRejouee && VCCle::S(Et, TEXT("niveau"), H.Niveau) == NiveauCourant())
	{
		P.Acte = NumeroActe;
		P.ActeEtape = Nom;
		P.ActeJoueur = P.Joueur;
		P.ActeCap = P.Cap;
		P.ActeSouvenirs = LireMemoire(DossierPartie() / TEXT("souvenirs.json")).FilterByPredicate([&H](const FString& X) { return X.StartsWith(H.Id + TEXT(".")); });
	}
	Ecrire();
	E.Objectif = Accorder(VCCle::S(Et, TEXT("objectif")));
	E.Titre = H.Titre;
	if (VCCle::S(Et, TEXT("niveau"), H.Niveau) != NiveauCourant())
	{
		E.Objectif = FString::Printf(TEXT("Rejoignez %s (J, puis Entrée)"), *NomNiveau(VCCle::S(Et, TEXT("niveau"), H.Niveau)));
		M->Vider();
		return;
	}
	const bool bCine = VCCle::S(Et, TEXT("type")) == TEXT("cinema");
	bRejouee_ = bRejouee;
	if (!bCine) { Installation(); }
	if (UVCRencontres* R = Monde()->GetSubsystem<UVCRencontres>())
	{
		TArray<FString> Masquer;
		H.O->TryGetStringArrayField(TEXT("masquer_rencontres"), Masquer);
		R->Masquer(TSet<FString>(Masquer));
	}
	for (const TSharedPtr<FJsonValue>& V : VCCle::A(Et, TEXT("entree")))
	{
		const TSharedPtr<FJsonObject> A = V->AsObject();
		Actions.Add({ VCCle::N(A, TEXT("t"), 0.f), A });
	}
	TArray<FString> Ret;
	Et->TryGetStringArrayField(TEXT("retenir"), Ret);
	for (const FString& X : Ret) { Retenir(X); }
	Obj = VCCreerObjectif(FName(*VCCle::S(Et, TEXT("type"))));
	if (!Obj) { UE_LOG(LogVCHistoire, Error, TEXT("%s/%s : type d'objectif inconnu « %s »"), *H.Id, *Nom, *VCCle::S(Et, TEXT("type"))); return; }
	Obj->Cfg = Et;
	if (Acte && !bRejouee) { E.Voile = 1.f; VitesseVoile = 0.f; }      // le noir avant que l'étape ne s'installe
	Obj->Entrer(*this);
	if (Acte && !bRejouee)
	{
		// carton sur noir : l'étape attend qu'on l'ait lu
		const FString Sous = VCCle::S(Acte, TEXT("sous_titre"));
		Carton(FString::Printf(TEXT("Acte %s"), Romain(NumeroActe)), VCCle::S(Acte, TEXT("titre")) + (Sous.IsEmpty() ? FString() : TEXT(" — ") + Sous), 3.8f);
		ActeT = 3.8f;
		bActePhoto = false;
		E.Voile = 1.f;
		VitesseVoile = 0.f;
		bFigeActe = !bFige;
		Figer(true);
	}
}

void UVCHistoiresSousSysteme::Installation()
{
	if (!Liste.IsValidIndex(Active)) { return; }
	const TSharedPtr<FJsonObject> Et = Liste[Active].Etape(IdEtape);
	Moment(VCCle::S(Et, TEXT("moment")), VCCle::S(Et, TEXT("meteo")));
	Synchroniser(Presents(IdEtape), bRejouee_);
}

void UVCHistoiresSousSysteme::SuiteEtape()
{
	if (!Liste.IsValidIndex(Active)) { return; }
	const TSharedPtr<FJsonObject> Et = Liste[Active].Etape(IdEtape);
	FString Vers;
	const TSharedPtr<FJsonValue> V = Et->TryGetField(TEXT("suite"));
	if (V.IsValid() && V->Type == EJson::String) { Vers = V->AsString(); }
	else if (V.IsValid() && V->Type == EJson::Array)
	{
		for (const TSharedPtr<FJsonValue>& C : V->AsArray())
		{
			const TSharedPtr<FJsonObject> O = C->AsObject();
			const FString Issue = VCCle::S(O, TEXT("issue"));
			if ((Issue.IsEmpty() || Issue == IssueReussite) && Condition(O)) { Vers = VCCle::S(O, TEXT("vers")); break; }
		}
	}
	for (auto& A : Actions) { Action(A.A, true); }
	Actions.Reset();
	if (Vers.IsEmpty()) { UE_LOG(LogVCHistoire, Error, TEXT("%s/%s : aucune suite"), *Liste[Active].Id, *IdEtape); Quitter(true); return; }
	Entrer(Vers);
}

void UVCHistoiresSousSysteme::Finir(const FString& Titre, const FString& Texte, const FString& Fin)
{
	if (!Liste.IsValidIndex(Active)) { return; }
	FVCPartie& P = Parties.FindOrAdd(Liste[Active].Id);
	P.Etat = TEXT("finie");
	if (!Fin.IsEmpty()) { P.Fins.AddUnique(Fin); }
	// « menu » sur l'étape de fin : après le carton, retour au menu principal (la mort d'un personnage)
	const bool bVersMenu = Obj && VCCle::B(Obj->Cfg, TEXT("menu"));
	const TSharedPtr<FJsonObject> Dep = VCCle::Obj(Liste[Active].O, TEXT("depart"));
	const TArray<TSharedPtr<FJsonValue>> Ad = VCCle::A(Dep, TEXT("a"));
	Carton(Titre, Texte, 9.f);
	Notifier(TEXT("Histoire terminée : ") + Liste[Active].Titre);
	Journal(TEXT("FIN ") + Fin);
	{
		// « fini.<id>.… » : copie des choix, gardée quand on rejoue, remplacée à la fin suivante
		const FString Id = Liste[Active].Id, F = DossierPartie() / TEXT("souvenirs.json"), Pf = TEXT("fini.") + Id;
		TArray<FString> Mem = LireMemoire(F);
		Mem.RemoveAll([&Pf](const FString& X) { return X == Pf || X.StartsWith(Pf + TEXT(".")); });
		const TArray<FString> Ici = Mem.FilterByPredicate([&Id](const FString& X) { return X.StartsWith(Id + TEXT(".")); });
		Mem.Add(Pf);
		if (!Fin.IsEmpty()) { Mem.AddUnique(Pf + TEXT(".fin.") + Fin); }
		for (const FString& X : Ici) { Mem.AddUnique(TEXT("fini.") + X); }
		EcrireMemoire(F, Mem);
		if (UVCDialogueSousSysteme* D = UVCDialogueSousSysteme::Obtenir(Monde())) { D->RecitFichierSouvenirs(F); }
	}
	Suivie.Reset();
	Ecrire();
	Quitter(true);
	if (bVersMenu)
	{
		// le mort ne reparaît pas derrière le carton : noir complet, personnage caché et immobile jusqu'au menu
		MenuDans = 10.f;
		bMort = true;
		ACharacter* C = Joueur();
		MortRetour = Ad.Num() >= 3 ? FVector(Ad[0]->AsNumber(), Ad[1]->AsNumber(), Ad[2]->AsNumber()) : (C ? C->GetActorLocation() : FVector::ZeroVector);
		MortCap = VCCle::N(Dep, TEXT("cap"), 0.f);
		E.Voile = 1.f;
		VitesseVoile = 0.f;
		FVCEffets::Montrer(C, false);
		Figer(true);
	}
}

void UVCHistoiresSousSysteme::Quitter(bool bRetirerActeurs)
{
	if (Obj) { Obj->Sortir(*this); Obj.Reset(); }
	Actions.Reset();
	if (Effets) { Effets->Arreter(Joueur()); }
	if (bMort) { bMort = false; MenuDans = -1.f; FVCEffets::Montrer(Joueur(), true); }
	if (bDialogueOuvert)
	{
		if (UVCDialogueSousSysteme* D = UVCDialogueSousSysteme::Obtenir(Monde())) { D->Fermer(); }
		bDialogueOuvert = false;
	}
	CameraRendre(0.f);
	Figer(false);
	Lumiere(FVector::ZeroVector, 0.f);
	Fanal(1.f);
	if (VitesseHeure >= 0.f)
	{
		if (IConsoleVariable* Vit = IConsoleManager::Get().FindConsoleVariable(TEXT("vc.bayou.heure.vitesse"))) { Vit->Set(VitesseHeure, ECVF_SetByCode); }
		VitesseHeure = -1.f;
	}
	if (HeureAvant >= 0.f)
	{
		if (UWorld* Wh = Monde())
		{
			if (UVCBayouSousSysteme* Ba = Wh->GetSubsystem<UVCBayouSousSysteme>(); Ba && NiveauCourant() == TEXT("bayou")) { Ba->ReglerHeure(HeureAvant); }
			else if (UVCGardenSousSysteme* Ga = Wh->GetSubsystem<UVCGardenSousSysteme>(); Ga && NiveauCourant() == TEXT("garden")) { Ga->ReglerHeure(HeureAvant); }
		}
		HeureAvant = -1.f;
	}
	E.bBandes = E.bCinema = E.bPasser = false;
	E.Voile = 0.f;
	E.Jauge = -1.f;
	E.bFiche = false;
	E.Titre.Reset();
	E.Objectif.Reset();
	E.Replique.Reset();
	TEchec = -1.f;
	Porte_.Reset();
	Finis.Reset();
	if (bRetirerActeurs) { M->Vider(); }
	if (bSouvenirsHistoire)
	{
		if (UVCDialogueSousSysteme* D = UVCDialogueSousSysteme::Obtenir(Monde())) { D->RecitFichierSouvenirs(FString()); }
		bSouvenirsHistoire = false;
	}
	if (UWorld* W = Monde())
	{
		if (UVCRencontres* R = W->GetSubsystem<UVCRencontres>()) { R->Masquer(TSet<FString>()); }
	}
	Active = INDEX_NONE;
	IdEtape.Reset();
}

void UVCHistoiresSousSysteme::Echec(float Dt)
{
	if (bEchec && TEchec < 0.f)
	{
		bEchec = false;
		TEchec = 0.f;
		Notifier(RaisonEchec);
		Journal(TEXT("ECHEC : ") + RaisonEchec);
		Figer(true);
		if (Obj) { Obj->Sortir(*this); Obj.Reset(); }
		EssaiPhoto(TEXT("echec"));
	}
	if (TEchec < 0.f) { return; }
	const float Avant = TEchec;
	TEchec += Dt;
	E.Voile = FMath::Clamp((TEchec - 1.2f) / 0.6f, 0.f, 1.f) - FMath::Clamp((TEchec - 2.8f) / 0.7f, 0.f, 1.f);
	if (Avant < 2.2f && TEchec >= 2.2f && Liste.IsValidIndex(Active))
	{
		// reprise au point de contrôle : le joueur et les personnages reviennent comme au début de l'étape
		const TSharedPtr<FJsonObject> Et = Liste[Active].Etape(IdEtape);
		const FString Ou = VCCle::S(Et, TEXT("echec"), IdEtape);
		const TSharedPtr<FJsonObject> Cible_ = Liste[Active].Etape(Ou);
		const FVCPartie& P = Parties.FindOrAdd(Liste[Active].Id);
		FVector J = P.Joueur;
		float Cap = P.Cap;
		if (Vec3(VCCle::A(Cible_, TEXT("reprise")), J)) { const TArray<TSharedPtr<FJsonValue>> R = VCCle::A(Cible_, TEXT("reprise")); Cap = R.IsValidIndex(3) ? float(R[3]->AsNumber()) : Cap; }
		CameraRendre(0.f);
		if (!ABord()) { Teleporter(J, Cap); }          // en barque, c'est l'étape qui replace la barque
		M->Vider();
		Figer(false);
		Entrer(Ou, true);
	}
	if (TEchec > 3.5f) { TEchec = -1.f; E.Voile = 0.f; }
}

// ------------------------------------------------------------------ découverte, touches, carte

void UVCHistoiresSousSysteme::Decouverte()
{
	const FString Niveau = NiveauCourant();
	ProposeeDecouverte = INDEX_NONE;
	const FVector J = PosJoueur();
	for (int32 i = 0; i < Liste.Num(); ++i)
	{
		const FVCHistoire& H = Liste[i];
		const TSharedPtr<FJsonObject> D = VCCle::Obj(H.O, TEXT("decouverte"));
		const FVCPartie* P = Parties.Find(H.Id);
		FVector Pos;
		const bool bIci = D.IsValid() && !P && H.Niveau == Niveau && Vec3(VCCle::A(D, TEXT("a")), Pos);
		const float Dist = bIci ? FVector::Dist2D(J, Pos) : 1e9f;
		const bool bLa = Decouvertes.Contains(i);
		if (bIci && !bLa && Dist < 5000.f)
		{
			Active = i;              // les définitions d'acteurs de cette histoire
			if (const TSharedPtr<FJsonObject> Pr = VCCle::Obj(D, TEXT("presents")))
			{
				TArray<FString> Ids;
				for (const auto& K : Pr->Values) { Poser(FString(K.Key), K.Value->AsObject(), true); Ids.Add(FString(K.Key)); }
				Decouvertes.Add(i, FString::Join(Ids, TEXT(",")));
			}
			Active = INDEX_NONE;
		}
		else if (bLa && (!bIci || Dist > 6500.f))
		{
			TArray<FString> Ids;
			Decouvertes[i].ParseIntoArray(Ids, TEXT(","));
			for (const FString& Id : Ids) { M->Detruire(Id); }
			Decouvertes.Remove(i);
		}
		if (bIci && Dist < VCCle::N(D, TEXT("rayon"), 350.f)) { ProposeeDecouverte = i; }
	}
	E.Invite = ProposeeDecouverte == INDEX_NONE ? FString()
		: Accorder(VCCle::S(VCCle::Obj(Liste[ProposeeDecouverte].O, TEXT("decouverte")), TEXT("invite"), TEXT("F  Découvrir")));
}

bool UVCHistoiresSousSysteme::ToucheAction(UWorld* W)
{
	if (W != Monde() || CVarHistoires.GetValueOnGameThread() == 0) { return false; }
	if (bMort) { return true; }
	if (E.bFiche) { FermerFiche(); return true; }
	if (Liste.IsValidIndex(Active))
	{
		if (Obj && TEchec < 0.f)
		{
			if (E.bCinema) { Obj->Passer(*this); return true; }
			return Obj->Touche(*this);
		}
		return false;
	}
	if (Liste.IsValidIndex(ProposeeDecouverte))
	{
		const int32 i = ProposeeDecouverte;
		ProposeeDecouverte = INDEX_NONE;
		Decouvertes.Reset();
		E.Invite.Reset();
		Demarrer(i, true, false);
		return true;
	}
	return false;
}

bool UVCHistoiresSousSysteme::RetientAction(UWorld* W) const
{
	return W == Monde() && (E.bFiche || E.bCinema || !E.Invite.IsEmpty());
}

void UVCHistoiresSousSysteme::TouchePasser()
{
	if (E.bFiche) { FermerFiche(); return; }
	if (Obj && E.bCinema) { Obj->Passer(*this); }
}

void UVCHistoiresSousSysteme::TickCarte()
{
	UVCCarteSousSysteme* C = GetGameInstance()->GetSubsystem<UVCCarteSousSysteme>();
	if (!C) { return; }
	const int32 N = C->CarteCourante();
	FVector P;
	if (Obj && Liste.IsValidIndex(Active) && Obj->Cible(*this, P)) { C->Objectif(N, FVector2D(P.X / 100.0, -P.Y / 100.0), Liste[Active].Titre); }
	else { C->SansObjectif(); }
	TArray<FVector2D> Mq;
	const FString Niveau = NiveauCourant();
	for (const FVCHistoire& H : Liste)
	{
		if (!Parties.Contains(H.Id) && H.Niveau == Niveau && Vec3(VCCle::A(VCCle::Obj(H.O, TEXT("decouverte")), TEXT("a")), P)) { Mq.Add(FVector2D(P.X / 100.0, -P.Y / 100.0)); }
	}
	C->Marqueurs(Mq, N);
}

// ------------------------------------------------------------------ carnet

bool UVCHistoiresSousSysteme::CarnetOuvert() const { return Carnet.IsValid(); }

void UVCHistoiresSousSysteme::BasculerCarnet()
{
	if (Carnet.IsValid()) { FermerCarnet(); return; }
	UWorld* W = Monde();
	APlayerController* PC = Controleur();
	UGameViewportClient* V = GetGameInstance()->GetGameViewportClient();
	if (bMort || !W || !PC || !V || EnDialogue() || E.bCinema || (PC->bShowMouseCursor) || UGameplayStatics::IsGamePaused(W)) { return; }
	Carnet = VCCreerCarnet(this);
	V->AddViewportWidgetContent(Carnet.ToSharedRef(), 60);
	UGameplayStatics::SetGamePaused(W, true);
	FInputModeUIOnly Mode;
	Mode.SetWidgetToFocus(Carnet);
	PC->SetInputMode(Mode);
	PC->SetShowMouseCursor(true);
	FSlateApplication::Get().SetAllUserFocus(Carnet);
}

void UVCHistoiresSousSysteme::FermerCarnet()
{
	if (!Carnet.IsValid()) { return; }
	UGameViewportClient* V = GetGameInstance()->GetGameViewportClient();
	if (V) { V->RemoveViewportWidgetContent(Carnet.ToSharedRef()); }
	Carnet.Reset();
	if (UWorld* W = Monde()) { UGameplayStatics::SetGamePaused(W, false); }
	if (APlayerController* PC = Controleur())
	{
		PC->SetInputMode(FInputModeGameOnly());
		PC->SetShowMouseCursor(false);
		PC->FlushPressedKeys();
		FSlateApplication::Get().SetAllUserFocusToGameViewport();
	}
}

void UVCHistoiresSousSysteme::Choisir(int32 i)
{
	if (!Liste.IsValidIndex(i)) { return; }
	const FVCHistoire& H = Liste[i];
	const FVCPartie* P = Parties.Find(H.Id);
	FermerCarnet();
	Decouvertes.Reset();
	if (Active == INDEX_NONE) { M->Vider(); }
	const bool bDeja = Active == i;
	if (bDeja && VCCle::S(H.Etape(IdEtape), TEXT("niveau"), H.Niveau) == NiveauCourant()) { return; }
	Demarrer(i, !P || P->Etat == TEXT("finie"), true);
}

FString UVCHistoiresSousSysteme::ActeDe(const FVCHistoire& H) const
{
	const FVCPartie* P = Parties.Find(H.Id);
	if (!P || P->Acte <= 0) { return FString(); }
	int32 Total = 0;
	FString Titre;
	const TArray<TSharedPtr<FJsonValue>> Actes = VCCle::A(H.O, TEXT("actes"));
	for (int32 k = 0; k < Actes.Num(); ++k)
	{
		const TSharedPtr<FJsonObject> X = Actes[k]->AsObject();
		Total = FMath::Max(Total, FMath::RoundToInt(VCCle::N(X, TEXT("n"), k + 1.f)));
		if (VCCle::S(X, TEXT("debut")) == P->ActeEtape) { Titre = VCCle::S(X, TEXT("titre")); }
	}
	return Total ? FString::Printf(TEXT("Acte %d sur %d — %s"), P->Acte, Total, *Titre) : FString();
}

void UVCHistoiresSousSysteme::ReprendreActe(int32 i)
{
	if (!Liste.IsValidIndex(i)) { return; }
	const FString Id = Liste[i].Id;
	const FVCPartie* P0 = Parties.Find(Id);
	if (!P0 || P0->ActeEtape.IsEmpty() || !Liste[i].Etape(P0->ActeEtape).IsValid()) { return; }
	FermerCarnet();
	Decouvertes.Reset();
	Quitter(true);
	M->Vider();
	FVCPartie& P = Parties.FindOrAdd(Id);
	// les choix faits après le début de l'acte sont oubliés
	const FString F = DossierPartie() / TEXT("souvenirs.json");
	TArray<FString> Mem = LireMemoire(F);
	Mem.RemoveAll([&Id](const FString& X) { return X.StartsWith(Id + TEXT(".")); });
	Mem.Append(P.ActeSouvenirs);
	EcrireMemoire(F, Mem);
	P.Etat = TEXT("en_cours");
	P.Etape = P.ActeEtape;
	P.Joueur = P.ActeJoueur;
	P.Cap = P.ActeCap;
	Demarrer(i, false, true);
}

void UVCHistoiresSousSysteme::Abandonner(int32 i)
{
	if (!Liste.IsValidIndex(i)) { return; }
	const FString Id = Liste[i].Id;
	if (Active == i) { Quitter(true); }
	Parties.Remove(Id);
	if (Suivie == Id) { Suivie.Reset(); }
	Ecrire();
	Notifier(TEXT("Histoire abandonnée : ") + Liste[i].Titre);
}

// ------------------------------------------------------------------ monde et image

void UVCHistoiresSousSysteme::NouveauMonde(UWorld* W)
{
	// les acteurs de l'ancien monde sont partis avec lui
	Obj.Reset();
	Actions.Reset();
	Active = INDEX_NONE;
	IdEtape.Reset();
	Decouvertes.Reset();
	ProposeeDecouverte = INDEX_NONE;
	M->Vider(false);
	M->Ouvrir(W);
	Ecran.Reset();
	Carnet.Reset();
	Touches.Reset();
	Vue.Reset();
	bFige = bDialogueOuvert = bSouvenirsHistoire = false;
	bMort = false;
	MenuDans = -1.f;
	ActeT = -1.f;
	Effets.Reset();
	E = FVCEcranDonnees();
	DepuisMonde = Horloge;
	MondeConnu = W;
}

void UVCHistoiresSousSysteme::Installer(UWorld* W)
{
	APlayerController* PC = Controleur();
	UGameViewportClient* V = GetGameInstance()->GetGameViewportClient();
	if (!PC || !V) { return; }
	if (!Ecran.IsValid())
	{
		Ecran = VCCreerEcran(this);
		V->AddViewportWidgetContent(Ecran.ToSharedRef(), 33);
	}
	if (!Touches.IsValid() || Touches->Controleur.Get() != PC)
	{
		FActorSpawnParameters P;
		P.ObjectFlags |= RF_Transient;
		Touches = W->SpawnActor<AVCHistoireTouches>(P);
		if (Touches.IsValid()) { Touches->Brancher(PC, this); }
	}
}

bool UVCHistoiresSousSysteme::Tick(float Dt)
{
	UWorld* W = Monde();
	if (!W || !W->IsGameWorld() || CVarHistoires.GetValueOnGameThread() == 0) { return true; }
	Dt = FMath::Clamp(Dt, 0.f, 0.1f);
	Horloge += Dt;
	if (MondeConnu.Get() != W) { NouveauMonde(W); }
	const FString Niveau = NiveauCourant();
	if (Niveau.IsEmpty() || !Joueur() || !W->HasBegunPlay()) { return true; }
	Installer(W);
	if (!Ecran.IsValid()) { return true; }
	if (!Dossier.IsEmpty()) { TickEssai(Dt); }
	if (UVCDialogueSousSysteme* D = UVCDialogueSousSysteme::Obtenir(W)) { D->MasquerInvite(Active != INDEX_NONE); }
	if (MenuDans >= 0.f && (MenuDans -= Dt) < 0.f)
	{
		Journal(TEXT("retour au menu"));
		if (bMort)
		{
			// au menu : le personnage attend au point de départ de l'histoire, et les autres histoires restent ouvertes
			bMort = false;
			Teleporter(MortRetour, MortCap);
			FVCEffets::Montrer(Joueur(), true);
			Figer(false);
			E.Voile = 0.f;
		}
		FermerCarnet();
		if (UVCMenuSousSysteme* Mn = W->GetGameInstance()->GetSubsystem<UVCMenuSousSysteme>()) { Mn->RetourMenu(); }
		if (!Dossier.IsEmpty()) { EssaiT = 0.f; }
	}
	if (W->IsPaused()) { return true; }
	if (Effets) { Effets->Tick(W, Joueur(), Dt); }
	if (bMort) { return true; }                // écran de mort : ni invite, ni action
	const APlayerController* PC = Controleur();
	// menu, réglages : on ne joue pas et on ne montre rien
	const bool bMenu = PC && PC->bShowMouseCursor && !bDialogueOuvert;
	E.bCache = bMenu;
	if (bMenu) { return true; }
	E.RepliqueT += Dt;
	if (E.RepliqueT > E.RepliqueDuree) { E.Replique.Reset(); }
	E.ToastT += Dt;
	E.CartonT += Dt;
	E.TitreT += Dt;
	if (VitesseVoile > 0.f)
	{
		E.Voile = FMath::Max(0.f, E.Voile - Dt * VitesseVoile);
		if (E.Voile <= 0.f) { VitesseVoile = 0.f; }
	}
	E.Bandes = FMath::FInterpConstantTo(E.Bandes, E.bBandes ? 1.f : 0.f, Dt, 1.6f);
	const double Age = Horloge - DepuisMonde;
	if (bARejoindre && Age > 2.0)
	{
		bARejoindre = false;
		Teleporter(RejoindreP, RejoindreCap);
		DepuisMonde = Horloge - 2.0;
		return true;
	}
	// reprise d'une histoire en cours au retour dans son niveau
	if (Active == INDEX_NONE && !Suivie.IsEmpty() && Age > 4.0 && Dossier.IsEmpty())
	{
		const int32 i = Liste.IndexOfByPredicate([this](const FVCHistoire& H) { return H.Id == Suivie; });
		const FVCPartie* P = Parties.Find(Suivie);
		if (i != INDEX_NONE && P && P->Etat == TEXT("en_cours") && VCCle::S(Liste[i].Etape(P->Etape), TEXT("niveau"), Liste[i].Niveau) == Niveau)
		{
			M->Vider();
			Decouvertes.Reset();
			Demarrer(i, false, true);      // replacer là où la partie s'est arrêtée
		}
	}
	const ACharacter* C = Joueur();
	M->Tick(Dt, C ? C->GetActorLocation() + FVector(0, 0, 65) : FVector::ZeroVector);
	TickBord();
	TickDialogue(Dt);
	if (Active == INDEX_NONE)
	{
		if (Age > 3.0) { Decouverte(); }
		TickCarte();
		return true;
	}
	E.Invite.Reset();
	E.Detail.Reset();
	Echec(Dt);
	if (ActeT >= 0.f)
	{
		E.Voile = 1.f;
		ActeT -= Dt;
		if (ActeT < 0.f)
		{
			ActeT = -1.f;
			Devoiler(1.2f);
			if (bFigeActe) { Figer(false); }
		}
	}
	else if (TEchec < 0.f && Obj)
	{
		TEtape += Dt;
		TickActions(Dt);
		if (bDialogueOuvert) { Obj->EnConversation(*this); }
		else
		{
			Obj->Tick(*this, Dt);
			// « limite » : ne rien faire mène ailleurs (issue « temps »)
			if (const float Lim = Obj ? VCCle::N(Obj->Cfg, TEXT("limite"), 0.f) : 0.f; Lim > 0.f && !bReussi)
			{
				TLimite += Dt;
				const FString Nom = VCCle::S(Obj->Cfg, TEXT("limite_nom"));
				if (!Nom.IsEmpty()) { Jauge(FMath::Clamp(1.f - TLimite / Lim, 0.f, 1.f), Accorder(Nom)); }
				if (TLimite >= Lim) { Jauge(-1.f, FString()); bReussi = true; IssueReussite = TEXT("temps"); }
			}
			if (bReussi && Obj) { bReussi = false; SuiteEtape(); }
		}
		if (Obj && !bDialogueOuvert)
		{
			E.Invite = E.bCinema || E.bFiche || EnDialogue() ? FString() : Obj->Invite(*this);
			E.Detail = Obj->Detail(*this);
		}
	}
	TickCarte();
	return true;
}

void UVCHistoiresSousSysteme::Journal(const FString& L)
{
	UE_LOG(LogVCHistoire, Log, TEXT("%s"), *L);
	if (!Dossier.IsEmpty()) { JournalTexte += FString::Printf(TEXT("%7.1f  %s\n"), Horloge, *L); }
}
