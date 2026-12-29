#include "VCHJeu.h"
#include "SVCHEcran.h"

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/GameViewportClient.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Sound/SoundWaveProcedural.h"
#include "UnrealClient.h"
#include "Widgets/SWeakWidget.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCHistoire, Log, All);

namespace
{
	const FName V_Debout(TEXT("debout")), V_Couche(TEXT("couche")), V_Assis(TEXT("assis"));
	const float OEIL = 160.f;                    // yeux d'un homme debout, en cm
	float Oeil(FName Posture) { return Posture == V_Couche ? 72.f : Posture == V_Assis ? 112.f : OEIL; }
	FName Nom(const TCHAR* X) { return FName(X); }
}

UVCHAllure::UVCHAllure()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.TickGroup = TG_PrePhysics;
}

void UVCHAllure::TickComponent(float Dt, ELevelTick Type, FActorComponentTickFunction* F)
{
	Super::TickComponent(Dt, Type, F);
	if (ACharacter* C = Cast<ACharacter>(GetOwner()))
	{
		UCharacterMovementComponent* X = C->GetCharacterMovement();
		X->MaxWalkSpeed = Vitesse;
		X->MaxAcceleration = 900.f;
		X->BrakingDecelerationWalking = FMath::Max(X->BrakingDecelerationWalking, 500.f);
		if (Vitesse <= 0.f) { X->Velocity.X = X->Velocity.Y = 0.f; }
	}
}

// ------------------------------------------------------------------ naissance

bool UVCHistoireJeu::Active(const UWorld* W) { return W && W->GetName().Contains(TEXT("L_P2")); }
bool UVCHistoireJeu::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* W = Cast<UWorld>(Outer);
	return Super::ShouldCreateSubsystem(Outer) && Active(W) && (W->WorldType == EWorldType::Game || W->WorldType == EWorldType::PIE) && !IsRunningCommandlet();
}
FString UVCHistoireJeu::FichierSauvegarde() { return FPaths::ProjectSavedDir() / TEXT("Histoire/partie.json"); }
bool& UVCHistoireJeu::Retenue() { static bool b = false; return b; }
bool UVCHistoireJeu::Sauvegardee() { return FPaths::FileExists(FichierSauvegarde()); }

void UVCHistoireJeu::OnWorldBeginPlay(UWorld& W)
{
	Super::OnWorldBeginPlay(W);
	FString J, E;
	if (!FFileHelper::LoadFileToString(J, *(FPaths::ProjectDir() / TEXT("Data/histoire/partie.json"))) || !P.Lire(J, E))
	{
		UE_LOG(LogVCHistoire, Error, TEXT("Data/histoire/partie.json : %s (lancer python tools/histoire_export.py)"), *E);
		return;
	}
	M = MakeUnique<FVCHMoteur>(P, *this);
	bPret = false;
	if (FParse::Value(FCommandLine::Get(), TEXT("VCHistoireEssai="), Essai))
	{
		Sorties = FPaths::ConvertRelativePathToFull(FPaths::ProjectDir() / TEXT("../../out"));
		Pi = MakeUnique<FVCHPilote>();
		if (!FFileHelper::LoadFileToString(J, *(Sorties / TEXT("scenarios") / Essai + TEXT(".json"))) || !Pi->Lire(J, E))
		{
			UE_LOG(LogVCHistoire, Error, TEXT("essai %s illisible : %s"), *Essai, *E);
			FPlatformMisc::RequestExit(false);
			return;
		}
		FApp::SetUseFixedTimeStep(true);
		FApp::SetFixedDeltaTime(1.0 / 30.0);
		Sorties = Sorties / TEXT("essais_histoire/jeu") / Essai.Replace(TEXT("/"), TEXT("_"));
		IFileManager::Get().DeleteDirectory(*Sorties, false, true);
		IFileManager::Get().MakeDirectory(*Sorties, true);
	}
	for (const TCHAR* C : { TEXT("vc.interaction 0") }) { if (GEngine) { GEngine->Exec(&W, C); } }
}

void UVCHistoireJeu::Deinitialize()
{
	if (Ecran.IsValid() && GetWorld() && GetWorld()->GetGameViewport()) { GetWorld()->GetGameViewport()->RemoveViewportWidgetContent(Ecran.ToSharedRef()); }
	Ecran.Reset();
	Pi.Reset();
	M.Reset();
	Super::Deinitialize();
}

bool UVCHistoireJeu::Preparer()
{
	UWorld* W = GetWorld();
	APlayerController* PC = W->GetFirstPlayerController();
	Pion = PC ? Cast<ACharacter>(PC->GetPawn()) : nullptr;
	if (!Pion) { return false; }
	Allure = NewObject<UVCHAllure>(Pion);
	Allure->RegisterComponent();
	Allure->PrimaryComponentTick.AddPrerequisite(Pion, Pion->PrimaryActorTick);
	Pion->GetCharacterMovement()->PrimaryComponentTick.AddPrerequisite(Allure, Allure->PrimaryComponentTick);
	Pion->GetCharacterMovement()->SetWalkableFloorAngle(50.f);
	Appareil = W->SpawnActor<ACameraActor>();
	Appareil->GetCameraComponent()->SetConstraintAspectRatio(false);
	Appareil->GetCameraComponent()->bUsePawnControlRotation = false;
	Gris = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Essais/P2/Materiaux/M_P2_Uni.M_P2_Uni"));
	for (TActorIterator<ADirectionalLight> It(W); It && !Soleil; ++It) { Soleil = *It; }
	for (TActorIterator<APostProcessVolume> It(W); It && !Image; ++It) { if (It->bUnbound) { Image = *It; } }
	CreerObjets();
	for (const FVCHFiche& F : P.Acteurs)
	{
		CreerFigure(Fig.AddDefaulted_GetRef(), F.Id, F.Couleur, F.Corps == Nom(TEXT("chien")), F.Taille, F.bTuque);
	}
	CreerFigure(Doublure, P.Heros, FLinearColor(0.28f, 0.05f, 0.04f), false, 1.f, false);
	if (UGameViewportClient* V = W->GetGameViewport())
	{
		SAssignNew(Ecran, SVCHEcran).Jeu(this);
		V->AddViewportWidgetContent(Ecran.ToSharedRef(), 30);
	}
	Commencer();
	return true;
}

void UVCHistoireJeu::Commencer()
{
	FString J, Depart;
	FParse::Value(FCommandLine::Get(), TEXT("VCHistoire="), Depart);
	if (const TCHAR* O = GetWorld()->URL.GetOption(TEXT("histoire="), nullptr)) { Depart = O; }
	if (Pi)
	{
		if (Pi->Depart.IsNone()) { M->Neuve(); } else if (!M->Depart(Pi->Depart)) { UE_LOG(LogVCHistoire, Error, TEXT("départ inconnu : %s"), *Pi->Depart.ToString()); }
	}
	else if (Depart.StartsWith(TEXT("dp."))) { if (!M->Depart(FName(*Depart))) { UE_LOG(LogVCHistoire, Error, TEXT("étape inconnue : %s"), *Depart); M->Neuve(); } }
	else if (Depart == TEXT("neuve") || !FFileHelper::LoadFileToString(J, *FichierSauvegarde()) || !M->Lire(J)) { M->Neuve(); }
	Lumiere(0.f, true);
	Avant2 = Heros();
	Reel0 = FPlatformTime::Seconds();
}

// ------------------------------------------------------------------ une image

void UVCHistoireJeu::Tick(float Dt)
{
	Super::Tick(Dt);
	if (!M || TFinEssai < -1.5) { return; }
	Dt = FMath::Min(Dt, 0.1f);
	T += Dt;
	if (!bPret)
	{
		TPret += Dt;
		if (TPret < 0.5 || !Preparer()) { return; }
		bPret = true;
	}
	if (!IsValid(Pion)) { return; }
	if (Retenue()) { Allure->Vitesse = 0.f; return; }
	// les pas interdits (porte, cour, eau, bord du monde) sont défaits
	const FVector2D H = Heros();
	if (!M->EnFilm() && !H.Equals(Avant2, 0.001))
	{
		if (!M->Permis(Avant2, H))
		{
			const FVector2D U = P.Ue(Avant2);
			Pion->SetActorLocation(FVector(U, Pion->GetActorLocation().Z));
			Pion->GetCharacterMovement()->Velocity = FVector::ZeroVector;
		}
		else { Avant2 = H; }
	}
	FVCHEntree E;
	if (TFinEssai < 0.0 && Voile < 0.6f) { if (Pi) { Pilote(E, Dt); } else { Clavier(E); } }
	bVisee = E.bViseur && M->bArmeLevee;
	M->Avancer(Dt, E);
	Avant2 = Heros();                             // une séquence ou une reprise a pu le déplacer
	Voile = FMath::Max(0.f, Voile - Dt / 2.f);
	if (M->Phrase() != PhraseVue) { PhraseVue = M->Phrase(); TPhrase = T; }
	if (E.bDemande) { TPhrase = T; }
	PhraseA = FMath::FInterpConstantTo(PhraseA, T - TPhrase < 6.0 && !M->EnFilm() ? 1.f : 0.f, Dt, 1.5f);
	if (M->Fini() && DepuisFin < 0.0) { DepuisFin = T; }
	Allure->Vitesse = 100.f * M->VitesseHeros(E.bCourt);
	Vue(Dt);
	Lumiere(Dt, false);
	Figures(Dt);
	Objets(Dt);
	if (Pi)
	{
		for (const FString& X : Pi->Images) { Capturer(X); }
		if (TFinEssai >= 0.0 && T - TFinEssai > 1.0) { FinEssai(); }
	}
}

void UVCHistoireJeu::Clavier(FVCHEntree& E)
{
	APlayerController* PC = Cast<APlayerController>(Pion->GetController());
	if (!PC) { return; }
	auto Tenu = [PC](std::initializer_list<FKey> L) { for (const FKey& K : L) { if (PC->IsInputKeyDown(K)) { return true; } } return false; };
	auto Appui = [PC](std::initializer_list<FKey> L) { for (const FKey& K : L) { if (PC->WasInputKeyJustPressed(K)) { return true; } } return false; };
	E.bAvant = Tenu({ EKeys::Z, EKeys::W, EKeys::Q, EKeys::A, EKeys::S, EKeys::D, EKeys::Up, EKeys::Down, EKeys::Left, EKeys::Right }) || FVector2D(PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftX), PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftY)).Size() > 0.3;
	E.bCourt = Tenu({ EKeys::LeftShift, EKeys::RightShift, EKeys::Gamepad_LeftThumbstick });
	E.bViseur = Tenu({ EKeys::RightMouseButton, EKeys::Gamepad_LeftTrigger });
	const std::initializer_list<FKey> Clic = { EKeys::LeftMouseButton, EKeys::Gamepad_RightTrigger };
	E.bTire = E.bViseur && Appui(Clic);
	E.bRecharge = Appui({ EKeys::C, EKeys::Gamepad_DPad_Up });
	E.bDemande = Appui({ EKeys::T, EKeys::Gamepad_DPad_Down });
	auto Touche = [&](EVCHAction A, std::initializer_list<FKey> L) { E.Appui[int32(A)] = Appui(L); E.Tenu[int32(A)] = Tenu(L); };
	Touche(EVCHAction::Prendre, { EKeys::E, EKeys::Gamepad_FaceButton_Left });
	Touche(EVCHAction::Poser, { EKeys::F, EKeys::Gamepad_FaceButton_Right });
	Touche(EVCHAction::Regarder, { EKeys::R, EKeys::Gamepad_FaceButton_Top });
	if (!E.bViseur) { Touche(EVCHAction::Frapper, Clic); } else { Touche(EVCHAction::Tirer, Clic); }
	if (const int32 N = M->ChoixAffiches.Num())
	{
		ChoixVise = FMath::Clamp(ChoixVise, 0, N - 1);
		if (Appui({ EKeys::MouseScrollDown, EKeys::Gamepad_DPad_Down })) { ChoixVise = (ChoixVise + 1) % N; }
		if (Appui({ EKeys::MouseScrollUp, EKeys::Gamepad_DPad_Up })) { ChoixVise = (ChoixVise + N - 1) % N; }
		if (Appui({ EKeys::Enter, EKeys::Gamepad_FaceButton_Bottom })) { E.Choix = ChoixVise; }
		const std::initializer_list<FKey> Rang[4] = { { EKeys::One, EKeys::NumPadOne, EKeys::Ampersand }, { EKeys::Two, EKeys::NumPadTwo, EKeys::E_AccentAigu }, { EKeys::Three, EKeys::NumPadThree, EKeys::Quote }, { EKeys::Four, EKeys::NumPadFour, EKeys::Apostrophe } };
		for (int32 i = 0; i < FMath::Min(N, 4); ++i) { if (Appui(Rang[i])) { E.Choix = i; } }
	}
	else { ChoixVise = 0; }
}

void UVCHistoireJeu::Pilote(FVCHEntree& E, float Dt)
{
	const FString Avant = Pi->Action();
	const bool bSuite = Pi->Avancer(*M, Heros(), Dt, E);
	if (Pi->Action() != Avant) { Journal(TEXT("pilote : ") + Pi->Action()); }
	APlayerController* PC = Cast<APlayerController>(Pion->GetController());
	if (!bSuite || !PC)
	{
		TFinEssai = T;
		if (!Pi->Raison.IsEmpty()) { Capturer(TEXT("echec")); }
		return;
	}
	FRotator R = PC->GetControlRotation();
	FVector But = FVector::ZeroVector;
	const FVCHActeur* A = Pi->Cible.IsNone() ? nullptr : M->Acteur(Pi->Cible);
	if (Pi->bRegard || A)
	{
		But = A ? Buste(*A) : Lieu(Pi->RegardXY, 0.8f);
		if (Pi->bACote) { But += FVector::CrossProduct(But - VueP, FVector::UpVector).GetSafeNormal() * 260.0; }
		R = (But - VueP).Rotation();
	}
	else if (Pi->bVers) { R = FRotator(-8.f, FMath::RInterpTo(R, FRotator(0, (FVector(P.Ue(Pi->Vers), 0) - FVector(P.Ue(Heros()), 0)).Rotation().Yaw, 0), Dt, 6.f).Yaw, 0.f); }
	R.Pitch = FMath::Clamp(FRotator::NormalizeAxis(R.Pitch), -70.f, 70.f);
	PC->SetControlRotation(R);
	if (Pi->bVers) { Pion->AddMovementInput(FVector(P.Ue(Pi->Vers) - P.Ue(Heros()), 0).GetSafeNormal(), 1.f, true); }
}

// ------------------------------------------------------------------ appareil

void UVCHistoireJeu::Montrer(bool bOui)
{
	if (bPionVu == bOui) { return; }
	bPionVu = bOui;
	Pion->SetActorHiddenInGame(!bOui);
	TArray<AActor*> L;
	Pion->GetAttachedActors(L, true, true);
	for (AActor* X : L) { X->SetActorHiddenInGame(!bOui); }
}

void UVCHistoireJeu::Vue(float Dt)
{
	APlayerController* PC = Cast<APlayerController>(Pion->GetController());
	if (!PC) { return; }
	const EVue Avant_ = Mode;
	Mode = M->EnFilm() ? EVue::Film : bVisee ? EVue::Visee : M->Posture == V_Couche || M->Posture == V_Assis ? EVue::Dedans : EVue::Jeu;
	if (Mode == EVue::Jeu)
	{
		if (Avant_ != EVue::Jeu) { PC->SetViewTargetWithBlend(Pion, 0.35f, VTBlend_EaseInOut, 2.f); }
		Montrer(true);
		if (PC->PlayerCameraManager) { VueP = PC->PlayerCameraManager->GetCameraLocation(); VueR = PC->PlayerCameraManager->GetCameraRotation(); VueFov = PC->PlayerCameraManager->GetFOVAngle(); }
		OeilZ = OEIL;
		return;
	}
	if (Avant_ != Mode) { FilmDe = VueP; FilmDeR = VueR; if (Avant_ == EVue::Jeu) { PC->SetViewTarget(Appareil); } }
	const FVector2D H = Heros();
	if (Mode == EVue::Film)
	{
		FVector2D O; FVector X, V; float Focale = 35.f, Alpha = 1.f; int32 N = 0;
		if (!M->FilmVue(O, X, V, Focale, Alpha, N)) { return; }
		const FVector S0(P.Ue(O + FVector2D(X.X, X.Y)), Sol(O) + 100.0 * X.Z), S1(P.Ue(O + FVector2D(V.X, V.Y)), Sol(O) + 100.0 * V.Z);
		const float a = FMath::SmoothStep(0.f, 1.f, Alpha);
		VueP = FMath::Lerp(FilmDe, S0, a);
		VueR = FQuat::Slerp(FilmDeR.Quaternion(), (S1 - S0).Rotation().Quaternion(), a).Rotator();
		VueFov = FMath::RadiansToDegrees(2.f * FMath::Atan(18.f / Focale));
		Montrer(M->Posture == V_Debout);
		if (M->Posture == V_Debout) { Pion->SetActorRotation(FRotator(0.f, P.LacetUe(HerosCap), 0.f)); }
	}
	else
	{
		Montrer(false);
		OeilZ = FMath::FInterpTo(OeilZ, Oeil(M->Posture), Dt, 2.5f);
		VueR = PC->GetControlRotation();
		VueP = FVector(P.Ue(H), Sol(H) + OeilZ) + FRotator(0, VueR.Yaw, 0).Vector() * 12.0;
		VueFov = FMath::FInterpTo(VueFov, Mode == EVue::Visee ? 42.f : 78.f, Dt, 10.f);
	}
	Appareil->SetActorLocationAndRotation(VueP, VueR);
	Appareil->GetCameraComponent()->SetFieldOfView(VueFov);
}

void UVCHistoireJeu::Lumiere(float Dt, bool bTout)
{
	const FVCHEtape* X = M->Courante();
	if (!X || !Soleil) { return; }
	if (bTout || Heure < 0.f || M->Fondu > 0.95f) { Heure = X->Heure; }
	Heure = FMath::FInterpConstantTo(Heure, X->Heure, Dt, 0.02f);         // une heure de récit se rattrape en une minute : l'ombre glisse sans sauter
	const double Lat = FMath::DegreesToRadians(36.0), Dec = FMath::DegreesToRadians(-20.0), Ha = FMath::DegreesToRadians((Heure - 12.0) * 15.0);
	const double Haut = FMath::Asin(FMath::Sin(Lat) * FMath::Sin(Dec) + FMath::Cos(Lat) * FMath::Cos(Dec) * FMath::Cos(Ha));
	// direction du soleil : est, nord
	const double Est = -FMath::Cos(Dec) * FMath::Sin(Ha), Nord = FMath::Sin(Dec) * FMath::Cos(Lat) - FMath::Cos(Dec) * FMath::Cos(Ha) * FMath::Sin(Lat);
	const float Cap = FMath::RadiansToDegrees(FMath::Atan2(Nord, Est));
	const float Deg = FMath::RadiansToDegrees(Haut);
	Soleil->SetActorRotation(FRotator(-FMath::Max(Deg, 1.5f), P.LacetUe(Cap) + 180.f, 0.f));
	if (Image)
	{
		static float Base = -1.f;
		if (Base < 0.f) { Base = Image->Settings.AutoExposureBias; }
		const bool bDedans = M->Batiment(P.Carte(FVector2D(VueP))) != nullptr;
		static float Ecart = 0.f;
		const float Vers = (bDedans ? 2.6f : -0.6f) + 2.6f * FMath::Clamp((16.f - Deg) / 16.f, 0.f, 1.f);
		Ecart = bTout ? Vers : FMath::FInterpTo(Ecart, Vers, Dt, 1.6f);
		Image->Settings.bOverride_AutoExposureBias = true;
		Image->Settings.AutoExposureBias = Base + Ecart;
	}
}

// ------------------------------------------------------------------ ce que le moteur demande au monde

float UVCHistoireJeu::Sol(const FVector2D& XY) const
{
	const FVector2D U = P.Ue(XY);
	FCollisionQueryParams Q(NAME_None, false, Pion);
	double Z = 200000.0;
	FHitResult R;
	auto DuSol = [](const FHitResult& X) { const UStaticMeshComponent* C = Cast<UStaticMeshComponent>(X.GetComponent()); return C && C->GetStaticMesh() && C->GetStaticMesh()->GetName().StartsWith(TEXT("SM_p2_")); };
	for (int32 i = 0; i < 12; ++i)
	{
		if (!GetWorld()->LineTraceSingleByObjectType(R, FVector(U, Z), FVector(U, 0.0), FCollisionObjectQueryParams(ECC_WorldStatic), Q)) { break; }
		if (DuSol(R))
		{
			const double S = R.ImpactPoint.Z;
			// un plancher posé dessus
			if (GetWorld()->LineTraceSingleByObjectType(R, FVector(U, S + 40.0), FVector(U, S + 1.0), FCollisionObjectQueryParams(ECC_WorldStatic), Q) && !R.bStartPenetrating) { return R.ImpactPoint.Z; }
			return S;
		}
		Z = R.ImpactPoint.Z - 5.0;
	}
	return Pion ? Pion->GetActorLocation().Z - 90.f : 84000.f;
}

FVector2D UVCHistoireJeu::Heros() const { return Pion ? P.Carte(FVector2D(Pion->GetActorLocation())) : FVector2D::ZeroVector; }

void UVCHistoireJeu::PlacerHeros(const FVector2D& XY, float Cap)
{
	if (!Pion) { return; }
	HerosCap = Cap;
	const float L = P.LacetUe(Cap);
	const FVector X = Lieu(XY) + FVector(0, 0, Pion->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 3.0);
	Pion->SetActorLocationAndRotation(X, FRotator(0, L, 0), false, nullptr, ETeleportType::ResetPhysics);
	Pion->GetCharacterMovement()->Velocity = FVector::ZeroVector;
	if (AController* C = Pion->GetController()) { C->SetControlRotation(FRotator(M && M->Posture == V_Couche ? 35.f : -8.f, L, 0)); }
	OeilZ = M ? Oeil(M->Posture) : OEIL;
	Avant2 = XY;
}

bool UVCHistoireJeu::Libre(const FVector& De, const FVector& A, float Marge) const
{
	FHitResult R;
	FCollisionQueryParams Q(NAME_None, false, Pion);
	return !GetWorld()->LineTraceSingleByObjectType(R, De, A, FCollisionObjectQueryParams(ECC_WorldStatic), Q) || FVector::Dist(R.ImpactPoint, A) < Marge;
}

bool UVCHistoireJeu::Regarde(const FVector2D& XY, float Deg, bool bVoit) const
{
	const FVector2D C = P.Ue(XY);
	const FVector2D D = C - FVector2D(VueP);
	const FVector F = FRotator(0, VueR.Yaw, 0).Vector();
	if (D.Size() > 60.0 && FVector2D::DotProduct(D.GetSafeNormal(), FVector2D(F)) < FMath::Cos(FMath::DegreesToRadians(Deg))) { return false; }
	if (!bVoit) { return true; }
	const float S = Sol(XY);
	const double L = D.Size();
	if (Libre(VueP, FVector(C, S + 100.0), 120.f)) { return true; }
	return L > 4000.0 && (Libre(VueP, FVector(C, S + 900.0), 120.f) || Libre(VueP, FVector(C, S + 1900.0), 120.f));          // de loin, une fumée ou une silhouette dépasse
}

FVector UVCHistoireJeu::Buste(const FVCHActeur& A) const
{
	const FName X = A.Posture;
	const float H = A.Fiche->Corps == Nom(TEXT("chien")) ? 0.4f : X == Nom(TEXT("a_terre")) || X == Nom(TEXT("mort")) ? 0.25f : X == Nom(TEXT("genou")) || X == Nom(TEXT("joue_genou")) || X == V_Assis ? 0.85f : X == Nom(TEXT("accroupi")) ? 0.65f : 1.25f;
	return Lieu(A.XY, H * A.Fiche->Taille);
}

bool UVCHistoireJeu::Vise(FName Qui, float Deg) const
{
	const FVCHActeur* A = M->Acteur(Qui);
	FVector2D XY;
	if (!A || !M->Position(Qui, XY)) { return false; }
	const FVector B = Buste(*A);
	const FVector D = B - VueP;
	// le corps entier compte : à bout portant il couvre plus que l'angle demandé
	const double Large = FMath::Max(double(Deg), FMath::RadiansToDegrees(FMath::Atan2(35.0, D.Size())));
	return FVector::DotProduct(D.GetSafeNormal(), VueR.Vector()) >= FMath::Cos(FMath::DegreesToRadians(Large)) && Libre(VueP, B, 60.f);
}

FName UVCHistoireJeu::Tirer(float Disp, float Portee)
{
	static FRandomStream Alea(1926);
	const FVector U = Alea.VRandCone(VueR.Vector(), FMath::DegreesToRadians(Disp));
	FName Touche;
	double Mieux = 100.0 * Portee;
	FHitResult R;
	FCollisionQueryParams Q(NAME_None, false, Pion);
	if (GetWorld()->LineTraceSingleByObjectType(R, VueP, VueP + U * Mieux, FCollisionObjectQueryParams(ECC_WorldStatic), Q)) { Mieux = R.Distance; }
	for (const FVCHActeur& A : M->Acteurs)
	{
		FVector2D XY;
		if (!M->Position(A.Fiche->Id, XY)) { continue; }
		const FVector B = Buste(A), Pied = Lieu(A.XY);
		FVector S0, S1;
		FMath::SegmentDistToSegmentSafe(VueP, VueP + U * Mieux, Pied + FVector(0, 0, 15), B + FVector(0, 0, (B.Z - Pied.Z) * 0.35), S0, S1);
		if (FVector::Dist(S0, S1) < 30.0 && FVector::Dist(VueP, S0) < Mieux) { Mieux = FVector::Dist(VueP, S0); Touche = A.Fiche->Id; }
	}
	return Touche;
}

void UVCHistoireJeu::Enregistrer(const FString& Json)
{
	if (Pi) { return; }                            // un essai ne touche pas à la partie du joueur
	const FString F = FichierSauvegarde();
	FFileHelper::SaveStringToFile(Json, *(F + TEXT(".tmp")), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
	IFileManager::Get().Move(*F, *(F + TEXT(".tmp")), true, true);
}

void UVCHistoireJeu::Journal(const FString& L)
{
	UE_LOG(LogVCHistoire, Display, TEXT("%7.1f  %s"), M ? M->T : 0.0, *L);
	if (Pi) { Note += FString::Printf(TEXT("%7.1f  %s\n"), M ? M->T : 0.0, *L); }
}

/** Bruits de synthèse, provisoires : un souffle filtré qui s'éteint, un choc grave. */
void UVCHistoireJeu::Son(FName Id, const FVector2D& XY)
{
	struct FBruit { const TCHAR* Id; float Duree, Chute, Filtre, Grave, Force; };
	static const FBruit L[] = {
		{ TEXT("coup_de_feu"), 1.6f, 5.f, 0.35f, 62.f, 1.0f }, { TEXT("coup_crosse"), 0.25f, 28.f, 0.12f, 95.f, 0.8f }, { TEXT("claquement"), 0.08f, 90.f, 0.8f, 900.f, 0.5f },
		{ TEXT("cartouche"), 0.12f, 60.f, 0.7f, 1300.f, 0.35f }, { TEXT("vide"), 0.06f, 110.f, 0.9f, 1500.f, 0.35f }, { TEXT("rate"), 0.18f, 35.f, 0.2f, 160.f, 0.35f },
	};
	const FBruit* B = Algo::FindByPredicate(L, [Id](const FBruit& X) { return Id == FName(X.Id); });
	if (!B || !GetWorld()->GetAudioDeviceRaw()) { return; }
	const int32 Hz = 22050, N = int32(B->Duree * Hz);
	TArray<int16> Pcm;
	Pcm.SetNumUninitialized(N);
	FRandomStream A(int32(GetTypeHash(Id)));
	float F = 0.f;
	for (int32 i = 0; i < N; ++i)
	{
		const float t = float(i) / Hz;
		F += (A.FRandRange(-1.f, 1.f) - F) * B->Filtre;
		Pcm[i] = int16(30000.f * B->Force * FMath::Clamp((F * 1.4f + 0.6f * FMath::Sin(2.f * PI * B->Grave * t)) * FMath::Exp(-B->Chute * t), -1.f, 1.f));
	}
	USoundWaveProcedural* O = NewObject<USoundWaveProcedural>(this);
	O->SetSampleRate(Hz);
	O->NumChannels = 1;
	O->Duration = B->Duree;
	O->SoundGroup = SOUNDGROUP_Default;
	O->QueueAudio(reinterpret_cast<const uint8*>(Pcm.GetData()), N * 2);
	const float D = FVector::Dist(VueP, FVector(P.Ue(XY), VueP.Z)) / 100.f;
	UGameplayStatics::PlaySound2D(this, O, FMath::Clamp(25.f / FMath::Max(D, 1.f), 0.08f, 1.f));
}

// ------------------------------------------------------------------ essais

void UVCHistoireJeu::Capturer(const FString& Nom_)
{
	++Images;
	const FVector2D H = Heros();
	Journal(FString::Printf(TEXT("image %s à (%.1f, %.1f), sol %.2f m, heure %.2f"), *Nom_, H.X, H.Y, Sol(H) / 100.f, Heure));
	if (FApp::CanEverRender()) { FScreenshotRequest::RequestScreenshot(Sorties / FString::Printf(TEXT("%02d_%s.png"), Images, *Nom_), true, false); }
}

void UVCHistoireJeu::FinEssai()
{
	TFinEssai = -2.0;
	const TArray<FString> R = Pi->Verifier(*M);
	for (const FString& X : R) { Journal(TEXT("ÉCART ") + X); }
	Journal(FString::Printf(TEXT("%s : %.0f s de jeu, %.0f s réelles, %d écart(s)"), *Essai, M->T, FPlatformTime::Seconds() - Reel0, R.Num()));
	FFileHelper::SaveStringToFile(Note, *(Sorties / TEXT("journal.txt")), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
	FFileHelper::SaveStringToFile(FString::Printf(TEXT("{\"essai\":\"%s\",\"ecarts\":%d,\"duree_s\":%.1f}"), *Essai, R.Num(), M->T), *(Sorties / TEXT("resultat.json")), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
	FPlatformMisc::RequestExit(false, TEXT("VCHistoireEssai"));
}
