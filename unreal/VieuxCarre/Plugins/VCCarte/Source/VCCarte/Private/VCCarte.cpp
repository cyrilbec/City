#include "VCCarteSousSysteme.h"

#include "Camera/CameraActor.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/InputComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformMisc.h"
#include "IImageWrapperModule.h"
#include "ImageCore.h"
#include "InputCoreTypes.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "VCCarteDonnees.h"
#include "VCCarteTouches.h"
#include "VCHabillage.h"
#include "VCPerfSousSysteme.h"
#include "VCReglagesSousSysteme.h"

IMPLEMENT_MODULE(FDefaultModuleImpl, VCCarte)
DEFINE_LOG_CATEGORY_STATIC(LogVCCarte, Log, All);

namespace
{
	TAutoConsoleVariable<int32> CVarBoussole(TEXT("vc.carte.boussole"), 1, TEXT("Boussole en jeu (0 masquée, 1 affichée)."));
	TAutoConsoleVariable<int32> CVarNoms(TEXT("vc.carte.noms"), 1, TEXT("Nom du quartier ou du lieu en y entrant (0 masqué, 1 affiché)."));
	const TCHAR* CLES[3] = { TEXT("ville"), TEXT("bayou"), TEXT("garden") };

	FString Dossier() { return FPaths::ConvertRelativePathToFull(FPaths::ProjectDir() / TEXT("Data/carte")); }
	FString Sauvegarde() { return FPaths::ProjectSavedDir() / TEXT("VCCarte.json"); }
	FString Txt(const FJsonObject& O, const TCHAR* N) { FString S; O.TryGetStringField(N, S); return S; }
	float Num(const FJsonObject& O, const TCHAR* N, float D = 0.f) { double V = D; O.TryGetNumberField(N, V); return float(V); }
	bool Oui(const FJsonObject& O, const TCHAR* N) { bool B = false; O.TryGetBoolField(N, B); return B; }
	FVector2D Paire(const FJsonObject& O, const TCHAR* N, int32 i = 0)
	{
		const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
		return O.TryGetArrayField(N, A) && A->Num() >= i + 2 ? FVector2D((*A)[i]->AsNumber(), (*A)[i + 1]->AsNumber()) : FVector2D::ZeroVector;
	}
	void Liste(const FJsonObject& O, const TCHAR* N, TFunctionRef<void(const FJsonObject&)> F)
	{
		const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
		if (O.TryGetArrayField(N, A))
		{
			for (const TSharedPtr<FJsonValue>& V : *A)
			{
				if (V->Type == EJson::Object) { F(*V->AsObject()); }
			}
		}
	}
	TMap<FString, TSharedPtr<FSlateDynamicImageBrush>> Pictos;

	/** Vrai quand on se promène : ni menu, ni dialogue, ni plan de caméra. À bord du tramway (personnage porté, caméra de bord) on se promène encore. */
	bool EnPromenade(const APlayerController* PC)
	{
		const APawn* J = PC ? PC->GetPawn() : nullptr;
		return J && !PC->bShowMouseCursor && (J->GetAttachParentActor() || (!J->IsHidden() && !Cast<ACameraActor>(PC->GetViewTarget())));
	}

	/** Cap (degrés depuis le nord, sens horaire) d'un lacet d'Unreal, pour un nord donné dans le plan. */
	float CapDe(float Lacet, const FVector2D& Nord)
	{
		const float a = FMath::DegreesToRadians(Lacet);
		const FVector2D D(FMath::Cos(a), -FMath::Sin(a)), Est(Nord.Y, -Nord.X);
		return FMath::Fmod(FMath::RadiansToDegrees(float(FMath::Atan2(FVector2D::DotProduct(D, Est), FVector2D::DotProduct(D, Nord)))) + 360.f, 360.f);
	}
	/** L'inverse : lacet d'Unreal pour un cap. */
	float LacetDe(float Cap, const FVector2D& Nord)
	{
		const float a = FMath::DegreesToRadians(Cap);
		const FVector2D D = Nord * FMath::Cos(a) + FVector2D(Nord.Y, -Nord.X) * FMath::Sin(a);
		return FMath::RadiansToDegrees(float(FMath::Atan2(-D.Y, D.X)));
	}
}

TSharedPtr<FSlateDynamicImageBrush> VCImages::Lire(const FString& Nom)
{
	IImageWrapperModule& Lecteur = FModuleManager::LoadModuleChecked<IImageWrapperModule>(TEXT("ImageWrapper"));
	TArray64<uint8> Brut;
	FImage Im;
	const FString Fichier = ::Dossier() / (Nom + TEXT(".png"));
	if (!FFileHelper::LoadFileToArray(Brut, *Fichier) || !Lecteur.DecompressImage(Brut.GetData(), Brut.Num(), Im))
	{
		UE_LOG(LogVCCarte, Warning, TEXT("image absente ou illisible : %s"), *Fichier);
		return nullptr;
	}
	Im.ChangeFormat(ERawImageFormat::BGRA8, EGammaSpace::sRGB);
	const TArray<uint8> Octets(Im.RawData.GetData(), int32(Im.RawData.Num()));
	return FSlateDynamicImageBrush::CreateWithImageData(FName(*(TEXT("VCCarte_") + Nom)), FVector2D(Im.SizeX, Im.SizeY), Octets);
}

const FSlateBrush* VCImages::Picto(const FString& Nom)
{
	if (TSharedPtr<FSlateDynamicImageBrush>* B = Pictos.Find(Nom))
	{
		return B->Get();
	}
	return Pictos.Add(Nom, Lire(Nom)).Get();
}

void VCImages::Liberer() { Pictos.Empty(); }

// ------------------------------------------------------------------ touches
AVCCarteTouches::AVCCarteTouches()
{
	PrimaryActorTick.bCanEverTick = false;
	SetHidden(true);
	SetCanBeDamaged(false);
}

void AVCCarteTouches::Brancher(APlayerController* PC)
{
	if (!PC || Controleur.Get() == PC)
	{
		return;
	}
	Controleur = PC;
	EnableInput(PC);
	if (!InputComponent)
	{
		return;
	}
	for (const FKey& K : { EKeys::M, EKeys::Gamepad_Special_Left })
	{
		FInputKeyBinding& B = InputComponent->BindKey(K, IE_Pressed, this, &AVCCarteTouches::SurCarte);
		B.bConsumeInput = false;
		B.bExecuteWhenPaused = true;
	}
}

void AVCCarteTouches::SurCarte()
{
	UGameInstance* GI = GetWorld() ? GetWorld()->GetGameInstance() : nullptr;
	if (UVCCarteSousSysteme* S = GI ? GI->GetSubsystem<UVCCarteSousSysteme>() : nullptr)
	{
		S->Basculer();
	}
}

// ------------------------------------------------------------------ sous-système
bool UVCCarteSousSysteme::ShouldCreateSubsystem(UObject* Outer) const
{
	// pas pendant les mesures, les scripts ni les essais en images des autres chantiers
	const TCHAR* L = FCommandLine::Get();
	return !IsRunningCommandlet() && !IsRunningDedicatedServer() && !UVCPerfSousSysteme::EnMesure() && !FParse::Param(L, TEXT("VCSansCarte"))
		&& !FCString::Stristr(L, TEXT("-ExecutePythonScript")) && !FCString::Stristr(L, TEXT("jeu_"))
		&& !FCString::Stristr(L, TEXT("-VCBayouEssai=")) && !FCString::Stristr(L, TEXT("-VCGardenEssai="));
}

void UVCCarteSousSysteme::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	if (FParse::Value(FCommandLine::Get(), TEXT("VCCarteEssai="), Dossier))
	{
		FString T;
		FFileHelper::LoadFileToString(T, *(Dossier / TEXT("scenario.txt")));
		T.ParseIntoArrayLines(Scenario);
	}
	else
	{
		Lire();
	}
	Ticker = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateUObject(this, &UVCCarteSousSysteme::Tick), 0.f);
}

void UVCCarteSousSysteme::Deinitialize()
{
	FTSTicker::GetCoreTicker().RemoveTicker(Ticker);
	if (UGameViewportClient* V = GetGameInstance()->GetGameViewportClient())
	{
		if (Ecran.IsValid()) { V->RemoveViewportWidgetContent(Ecran.ToSharedRef()); }
		if (Boussole.IsValid()) { V->RemoveViewportWidgetContent(Boussole.ToSharedRef()); }
	}
	Ecran.Reset();
	Boussole.Reset();
	for (TSharedPtr<FVCCarte>& C : Cartes) { C.Reset(); }
	VCImages::Liberer();
	Super::Deinitialize();
}

APlayerController* UVCCarteSousSysteme::Controleur() const
{
	UWorld* W = GetGameInstance()->GetWorld();
	return W ? GetGameInstance()->GetFirstLocalPlayerController(W) : nullptr;
}

FVCCarte* UVCCarteSousSysteme::Carte(int32 n)
{
	if (n < 0 || n > 2)
	{
		return nullptr;
	}
	if (Cartes[n].IsValid())
	{
		return Cartes[n].Get();
	}
	TSharedPtr<FVCCarte> C = MakeShared<FVCCarte>();
	Cartes[n] = C;
	C->Cle = CLES[n];
	FString T;
	TSharedPtr<FJsonObject> O;
	if (!FFileHelper::LoadFileToString(T, *(::Dossier() / (C->Cle + TEXT(".json")))) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(T), O) || !O.IsValid())
	{
		UE_LOG(LogVCCarte, Warning, TEXT("carte absente : %s (python tools/carte.py)"), CLES[n]);
		return C.Get();
	}
	C->Titre = Txt(*O, TEXT("titre"));
	C->Quartier = Txt(*O, TEXT("quartier"));
	C->Ailleurs = Txt(*O, TEXT("ailleurs"));
	C->Emprise = FBox2D(Paire(*O, TEXT("emprise"), 0), Paire(*O, TEXT("emprise"), 2));
	C->Nord = Paire(*O, TEXT("nord")).GetSafeNormal();
	Liste(*O, TEXT("lieux"), [&C](const FJsonObject& Q)
	{
		FVCLieu L;
		L.Id = Txt(Q, TEXT("id"));
		L.Nom = Txt(Q, TEXT("nom"));
		L.Texte = Txt(Q, TEXT("texte"));
		L.Icone = Txt(Q, TEXT("icone"));
		L.P = FVector2D(Num(Q, TEXT("x")), Num(Q, TEXT("y")));
		L.R = Num(Q, TEXT("r"));
		L.ZMin = Num(Q, TEXT("zmin"));
		L.Decouvre = Num(Q, TEXT("decouvre"), 40.f);
		L.bSecret = Oui(Q, TEXT("secret"));
		L.bRepere = Oui(Q, TEXT("repere"));
		L.bPetit = Oui(Q, TEXT("petit"));
		L.bBarque = Oui(Q, TEXT("barque"));
		C->Lieux.Add(L);
	});
	Liste(*O, TEXT("noms"), [&C](const FJsonObject& Q)
	{
		FVCNom N;
		N.T = Txt(Q, TEXT("t"));
		N.Genre = Txt(Q, TEXT("genre"));
		N.P = FVector2D(Num(Q, TEXT("x")), Num(Q, TEXT("y")));
		N.Angle = Num(Q, TEXT("a"));
		N.Taille = Num(Q, TEXT("taille"), 14.f);
		N.ZMin = Num(Q, TEXT("zmin"));
		N.ZMax = Num(Q, TEXT("zmax"), 100.f);
		C->Noms.Add(N);
	});
	Liste(*O, TEXT("zones"), [&C](const FJsonObject& Q)
	{
		FVCZone Z;
		Z.Nom = Txt(Q, TEXT("nom"));
		Z.Secret = Txt(Q, TEXT("secret"));
		Z.bLarge = Oui(Q, TEXT("large"));
		Z.bRect = Q.HasField(TEXT("rect"));
		if (Z.bRect)
		{
			Z.A = Paire(Q, TEXT("rect"), 0);
			Z.B = Paire(Q, TEXT("rect"), 2);
		}
		else
		{
			Z.P = FVector2D(Num(Q, TEXT("x")), Num(Q, TEXT("y")));
			Z.R = Num(Q, TEXT("r"));
		}
		C->Zones.Add(Z);
	});
	const TSharedPtr<FJsonObject>* G = nullptr;
	if (O->TryGetObjectField(TEXT("grille"), G))
	{
		C->GrilleO = FVector2D(Num(**G, TEXT("x0")), Num(**G, TEXT("y0")));
		C->Pas = Num(**G, TEXT("pas"));
		C->NX = int32(Num(**G, TEXT("nx")));
		C->NY = int32(Num(**G, TEXT("ny")));
		C->Cases = Txt(**G, TEXT("cases"));
		(*G)->TryGetStringArrayField(TEXT("noms"), C->NomsGrille);
	}
	return C.Get();
}

bool UVCCarteSousSysteme::Joueur(FVector2D& P, float& CapCorps, float& CapVue) const
{
	const APlayerController* PC = Controleur();
	const APawn* J = PC ? PC->GetPawn() : nullptr;
	const FVCCarte* C = Courante >= 0 ? Cartes[Courante].Get() : nullptr;
	if (!J || !C)
	{
		return false;
	}
	const FVector L = J->GetActorLocation();
	P = FVector2D(L.X / 100.0, -L.Y / 100.0);
	CapCorps = CapDe(float(J->GetActorRotation().Yaw), C->Nord);
	CapVue = CapDe(PC->PlayerCameraManager ? float(PC->PlayerCameraManager->GetCameraRotation().Yaw) : float(PC->GetControlRotation().Yaw), C->Nord);
	return true;
}

bool UVCCarteSousSysteme::Repere(int32 n, FVector2D& P) const
{
	const FVector2D* R = Reperes.Find(n);
	if (R) { P = *R; }
	return R != nullptr;
}

void UVCCarteSousSysteme::PoserRepere(int32 n, const FVector2D& P) { Reperes.Add(n, P); Ecrire(); }
void UVCCarteSousSysteme::OterRepere(int32 n) { Reperes.Remove(n); Ecrire(); }

bool UVCCarteSousSysteme::Homme() const
{
	const IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(TEXT("vc.personnage"));
	return V && V->GetInt() == 1;
}

void UVCCarteSousSysteme::Lire()
{
	FString T;
	TSharedPtr<FJsonObject> O;
	if (!FFileHelper::LoadFileToString(T, *Sauvegarde()) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(T), O) || !O.IsValid())
	{
		return;
	}
	TArray<FString> D;
	O->TryGetStringArrayField(TEXT("decouverts"), D);
	Decouverts.Append(D);
	const TSharedPtr<FJsonObject>* R = nullptr;
	if (O->TryGetObjectField(TEXT("reperes"), R))
	{
		for (int32 n = 0; n < 3; ++n)
		{
			if ((*R)->HasField(CLES[n])) { Reperes.Add(n, Paire(**R, CLES[n])); }
		}
	}
}

void UVCCarteSousSysteme::Ecrire() const
{
	if (!Dossier.IsEmpty())
	{
		return;          // un essai ne touche pas à la partie
	}
	const TSharedRef<FJsonObject> O = MakeShared<FJsonObject>(), R = MakeShared<FJsonObject>();
	TArray<TSharedPtr<FJsonValue>> D;
	for (const FString& Id : Decouverts) { D.Add(MakeShared<FJsonValueString>(Id)); }
	for (const auto& P : Reperes)
	{
		R->SetArrayField(CLES[P.Key], { MakeShared<FJsonValueNumber>(P.Value.X), MakeShared<FJsonValueNumber>(P.Value.Y) });
	}
	O->SetArrayField(TEXT("decouverts"), D);
	O->SetObjectField(TEXT("reperes"), R);
	FString T;
	FJsonSerializer::Serialize(O, TJsonWriterFactory<>::Create(&T));
	FFileHelper::SaveStringToFile(T, *Sauvegarde(), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
}

void UVCCarteSousSysteme::Basculer()
{
	if (bOuverte)
	{
		Fermer();
		return;
	}
	APlayerController* PC = Controleur();
	UGameViewportClient* V = GetGameInstance()->GetGameViewportClient();
	// ni par-dessus un menu, un dialogue ou les réglages (curseur), ni pendant un plan de caméra (menu principal)
	if (!V || Courante < 0 || !EnPromenade(PC))
	{
		return;
	}
	FVCHabillage::Obtenir().Charger();
	TSharedRef<SVCCarte> W = SNew(SVCCarte).Systeme(this);
	Ecran = W;
	V->AddViewportWidgetContent(W, 35);
	FInputModeUIOnly M;
	M.SetWidgetToFocus(W);
	M.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
	PC->FlushPressedKeys();
	PC->SetInputMode(M);
	PC->SetShowMouseCursor(true);
	bPause = !PC->IsPaused() && PC->SetPause(true);
	bOuverte = true;
}

void UVCCarteSousSysteme::Fermer()
{
	if (!bOuverte)
	{
		return;
	}
	bOuverte = false;
	if (UGameViewportClient* V = GetGameInstance()->GetGameViewportClient(); V && Ecran.IsValid())
	{
		V->RemoveViewportWidgetContent(Ecran.ToSharedRef());
	}
	Ecran.Reset();
	if (APlayerController* PC = Controleur())
	{
		if (bPause) { PC->SetPause(false); }
		PC->SetInputMode(FInputModeGameOnly());
		PC->SetShowMouseCursor(false);
		PC->FlushPressedKeys();
	}
	bPause = false;
}

void UVCCarteSousSysteme::Installer(UWorld* W)
{
	// nouveau niveau : la carte, les annonces et les touches repartent de zéro
	bOuverte = bPause = false;
	UGameViewportClient* V = GetGameInstance()->GetGameViewportClient();
	if (V && Ecran.IsValid()) { V->RemoveViewportWidgetContent(Ecran.ToSharedRef()); }
	Ecran.Reset();
	Monde = W;
	const FString N = W->GetName();
	Courante = N.Contains(TEXT("L_Bayou")) ? 1 : N.Contains(TEXT("L_GardenDistrict")) ? 2 : N.Contains(TEXT("L_VieuxCarre")) || N.Contains(TEXT("L_Monde")) ? 0 : -1;
	Nom = Sous = Candidat = Present = FString();
	TNom = 100.f;
	Depuis = 0.0;
	ABoussole = 0.f;
	if (V && !Boussole.IsValid())
	{
		TSharedRef<SVCBoussole> B = SNew(SVCBoussole).Systeme(this);
		Boussole = B;
		V->AddViewportWidgetContent(B, 10);
	}
}

void UVCCarteSousSysteme::Annoncer(const FString& A, const FString& B)
{
	Nom = A;
	Sous = B;
	TNom = 0.f;
	Annonces.Add(A, FPlatformTime::Seconds());
}

float UVCCarteSousSysteme::AlphaNom() const
{
	return CVarNoms.GetValueOnGameThread() ? FMath::SmoothStep(0.f, 0.8f, TNom) * (1.f - FMath::SmoothStep(4.6f, 6.f, TNom)) : 0.f;
}

void UVCCarteSousSysteme::SuivreLieu(float Dt)
{
	FVector2D P;
	float a, b;
	FVCCarte* C = Carte(Courante);
	if (!C || !Joueur(P, a, b))
	{
		return;
	}
	// lieux cachés : découverts en s'en approchant
	for (const FVCLieu& L : C->Lieux)
	{
		if (L.bSecret && !Decouverts.Contains(L.Id) && FVector2D::Distance(P, L.P) < L.Decouvre)
		{
			Decouverts.Add(L.Id);
			Ecrire();
			Annoncer(L.Nom, TEXT("Lieu découvert, noté sur la carte"));
			Present = L.Nom;
			bDecouverte = true;
			return;
		}
	}
	const FVCZone* Z = nullptr;
	for (const FVCZone& X : C->Zones)
	{
		if ((X.Secret.IsEmpty() || Decouverts.Contains(X.Secret)) && X.Contient(P)) { Z = &X; break; }
	}
	const FString Ici = Z ? Z->Nom : C->QuartierEn(P);
	if (Ici != Candidat)
	{
		Candidat = Ici;
		TCandidat = 0.f;
	}
	TCandidat += Dt;
	bDecouverte = bDecouverte && TNom < 6.f;
	if (bDecouverte || TCandidat < 0.9f || Candidat == Present)
	{
		return;
	}
	Present = Candidat;
	const double T = FPlatformTime::Seconds();
	const double* Vu = Annonces.Find(Present);
	if (Vu && T - *Vu < 90.0)
	{
		return;
	}
	// au bayou et au Garden District, la première visite d'un lieu a déjà son grand titre (VCBayou, VCGarden) : pas deux fois
	if (Courante > 0 && Z && !Z->bLarge && !Visites.Contains(Present))
	{
		Visites.Add(Present);
		return;
	}
	Annoncer(Present, Present == C->Quartier ? FString() : C->Quartier);
}

bool UVCCarteSousSysteme::Tick(float Dt)
{
	UWorld* W = GetGameInstance()->GetWorld();
	APlayerController* PC = Controleur();
	if (!W || !W->IsGameWorld() || !W->HasBegunPlay() || !PC)
	{
		return true;
	}
	if (Monde.Get() != W)
	{
		Installer(W);
	}
	if (!Touches.IsValid() || Touches->GetWorld() != W)
	{
		FActorSpawnParameters SP;
		SP.ObjectFlags |= RF_Transient;
		Touches = W->SpawnActor<AVCCarteTouches>(SP);
	}
	if (Touches.IsValid()) { Touches->Brancher(PC); }
	const bool bEnJeu = Courante >= 0 && !PC->IsPaused() && EnPromenade(PC);
	const float Pas = FMath::Min(Dt, 0.1f);
	ABoussole = bEnJeu && CVarBoussole.GetValueOnGameThread() ? FMath::Min(1.f, ABoussole + Pas * 1.5f) : FMath::Max(0.f, ABoussole - Pas * 5.f);
	if (bEnJeu)
	{
		FVCHabillage::Obtenir().Charger();
		Depuis += Pas;
		TNom += Pas;
		TSuivi += Pas;
		if (TSuivi >= 0.25f && Depuis > 2.0)          // quatre fois par seconde suffisent
		{
			SuivreLieu(TSuivi);
			TSuivi = 0.f;
		}
	}
	else
	{
		TNom = FMath::Max(TNom, 6.f);
	}
	if (!Scenario.IsEmpty())
	{
		Essai(Dt);
	}
	return true;
}

// ------------------------------------------------------------------ essai : une ligne « commande arguments » par étape
void UVCCarteSousSysteme::Essai(float Dt)
{
	const double T = FPlatformTime::Seconds();
	APlayerController* PC = Controleur();
	UVCReglagesSousSysteme* R = GetGameInstance()->GetSubsystem<UVCReglagesSousSysteme>();
	if (T < Prochain || !PC || !PC->GetPawn() || !R)
	{
		return;
	}
	if (Etape >= Scenario.Num())
	{
		FFileHelper::SaveStringToFile(Journal, *(Dossier / TEXT("journal.txt")), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
		FPlatformMisc::RequestExit(false, TEXT("VCCarteEssai"));
		return;
	}
	TArray<FString> A;
	Scenario[Etape++].ParseIntoArrayWS(A);
	if (A.IsEmpty() || A[0].StartsWith(TEXT("#")))
	{
		return;
	}
	const FVCCarte* C = Carte(Courante);
	const FVector2D Nord = C ? C->Nord : FVector2D(0, 1);
	auto N = [&A](int32 i) { return A.IsValidIndex(i) ? FCString::Atof(*A[i]) : 0.f; };
	ACharacter* J = Cast<ACharacter>(PC->GetPawn());
	if (A[0] == TEXT("attendre")) { Prochain = T + N(1); }
	else if (A[0] == TEXT("tp") && J)          // tp x y z cap : mètres du plan, z en cm ; en vol le temps que le sol soit là
	{
		const float Lacet = LacetDe(N(4), Nord);
		J->GetCharacterMovement()->SetMovementMode(MOVE_Flying);
		J->GetCharacterMovement()->StopMovementImmediately();
		J->TeleportTo(FVector(N(1) * 100.f, -N(2) * 100.f, N(3)), FRotator(0.f, Lacet, 0.f), false, true);
		PC->SetControlRotation(FRotator(-6.f, Lacet, 0.f));
	}
	else if (A[0] == TEXT("marche") && J) { J->GetCharacterMovement()->SetMovementMode(MOVE_Walking); }
	else if (A[0] == TEXT("touche"))
	{
		for (int32 i = 1; i < A.Num(); ++i)
		{
			if (!bOuverte) { R->SimulerTouche(A[i]); continue; }
			// carte ouverte : la touche va à la carte, comme au clavier
			FSlateApplication::Get().SetKeyboardFocus(Ecran, EFocusCause::SetDirectly);
			const FKeyEvent E(FKey(*A[i]), FModifierKeysState(), 0, false, 0, 0);
			FSlateApplication::Get().ProcessKeyDownEvent(E);
			FSlateApplication::Get().ProcessKeyUpEvent(E);
		}
	}
	else if (A[0] == TEXT("console")) { GEngine->Exec(GetGameInstance()->GetWorld(), *FString::Join(TArray<FString>(A.GetData() + 1, A.Num() - 1), TEXT(" "))); }
		else if (A[0] == TEXT("photo"))
	{
		R->CaptureEcran(Dossier / (A[1] + TEXT(".png")));
		FVector2D P = FVector2D::ZeroVector, Rp = FVector2D::ZeroVector;
		float Corps = 0.f, Vue = 0.f;
		Joueur(P, Corps, Vue);
		const bool bR = Repere(Courante, Rp);
		Journal += FString::Printf(TEXT("%s : carte %d, plan (%.1f, %.1f), cap corps %.1f, cap vue %.1f, lieu « %s », ouverte %d, pause %d, boussole %.2f, repère %s (%.1f, %.1f) à %.1f m ; image %.2f ms\n"),
			*A[1], Courante, P.X, P.Y, Corps, Vue, *Present, bOuverte ? 1 : 0, PC->IsPaused() ? 1 : 0, ABoussole, bR ? TEXT("oui") : TEXT("non"), Rp.X, Rp.Y, bR ? FVector2D::Distance(P, Rp) : 0.0, Dt * 1000.f);
		Prochain = T + 0.8;
	}
}
