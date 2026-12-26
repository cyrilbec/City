#include "VCFleuveDepart.h"

#include "VCFleuveEssaiDepart.h"
#include "VCMenuSousSysteme.h"

#include "Components/BoxComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"
#include "VCHabillage.h"
#include "Widgets/SLeafWidget.h"

#if WITH_EDITOR
#include "AssetCompilingManager.h"
#endif

DEFINE_LOG_CATEGORY_STATIC(LogVCDepart, Log, All);

namespace VCFleuveEssaiDepart
{
	int32 Etape = 0;
	const FString& Dossier()
	{
		static const FString D = [] { FString S; FParse::Value(FCommandLine::Get(), TEXT("VCDepartEssai="), S); return S; }();
		return D;
	}
}

namespace
{
	// lieu « la digue » du menu (VCMenu) : l'entrée ouest de la route, à côté de la camionnette qui attend
	const TCHAR* LIEU_ARRIVEE = TEXT("Route du fleuve : la digue");

	class SVCDepartInvite : public SLeafWidget
	{
	public:
		SLATE_BEGIN_ARGS(SVCDepartInvite) {}
		SLATE_END_ARGS()
		void Construct(const FArguments&, UVCFleuveDepart* S) { Moi = S; SetVisibility(EVisibility::HitTestInvisible); FVCHabillage::Obtenir().Charger(); }
		virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(1920, 1080); }
		virtual bool ComputeVolatility() const override { return true; }
		virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&, FSlateWindowElementList& L, int32 C, const FWidgetStyle&, bool) const override
		{
			const UVCFleuveDepart* S = Moi.Get();
			if (!S || S->Invite().IsEmpty()) return C;
			FVCToile T(G, L, C, 1.f);
			T.Texte(S->Invite(), T.Largeur() * 0.5f + 1.5f, 931.5f, 25, FLinearColor(0, 0, 0, 0.85f), 0.5f); T.Suivante();
			T.Texte(S->Invite(), T.Largeur() * 0.5f, 930, 25, VCCouleur::Creme, 0.5f);
			return C + 4;
		}
		TWeakObjectPtr<UVCFleuveDepart> Moi;
	};

	UVCMenuSousSysteme* Menu(const UWorld* W)
	{
		UGameInstance* G = W ? W->GetGameInstance() : nullptr;
		return G ? G->GetSubsystem<UVCMenuSousSysteme>() : nullptr;
	}
}

bool UVCFleuveDepart::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* W = Cast<UWorld>(Outer);
	return W && (W->WorldType == EWorldType::Game || W->WorldType == EWorldType::PIE) && W->GetName().Contains(TEXT("L_VieuxCarre"));
}

TStatId UVCFleuveDepart::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UVCFleuveDepart, STATGROUP_Tickables); }

void UVCFleuveDepart::Poser()
{
	UWorld* W = GetWorld();
	// on attend que la chaussée soit chargée : la camionnette se pose dessus
	FHitResult H;
	const FVector C = VCFleuveBerge::Camionnette;
	if (!W->LineTraceSingleByChannel(H, C + FVector(0, 0, 250), C - FVector(0, 0, 300), ECC_Visibility)) return;
	const TSharedPtr<FJsonObject> Def = MakeShared<FJsonObject>();
	Def->SetBoolField(TEXT("phares"), false);
	Def->SetArrayField(TEXT("teinte"), { MakeShared<FJsonValueNumber>(.085), MakeShared<FJsonValueNumber>(.16), MakeShared<FJsonValueNumber>(.17) });
	TSharedPtr<FVCVehicule> V = MakeShared<FVCVehicule>();
	// le long de la bordure sud, tournée dans le sens de la circulation
	if (!V->Creer(W, Def, TEXT("/Game/Ville/Modules/SM_car_pickup"), FVector(C.X, C.Y, H.ImpactPoint.Z), 0.f, false))
	{
		UE_LOG(LogVCDepart, Warning, TEXT("camionnette du départ non créée"));
		Auto = V;          // on ne réessaie pas à chaque image
		return;
	}
	Auto = V;
	FActorSpawnParameters SP; SP.ObjectFlags |= RF_Transient;
	Porteur = W->SpawnActor<AActor>(SP);
	UBoxComponent* B = NewObject<UBoxComponent>(Porteur, NAME_None, RF_Transient);
	Porteur->SetRootComponent(B);
	B->SetMobility(EComponentMobility::Movable);
	B->InitBoxExtent(FVector(V->DemiLongueur(), V->DemiLargeur(), 90));
	B->SetCollisionProfileName(TEXT("BlockAll"));
	B->RegisterComponent();
	B->SetWorldLocation(V->Position() + FVector(0, 0, 100));
	if (UGameViewportClient* Vp = W->GetGameViewport())
	{
		SAssignNew(Ecran, SVCDepartInvite, this);
		Vp->AddViewportWidgetContent(Ecran.ToSharedRef(), 25);
	}
	UE_LOG(LogVCDepart, Display, TEXT("camionnette du fleuve posée en %.0f %.0f %.0f"), V->Position().X, V->Position().Y, V->Position().Z);
}

void UVCFleuveDepart::Deinitialize()
{
	if (UWorld* W = GetWorld()) if (UGameViewportClient* V = W->GetGameViewport(); V && Ecran.IsValid()) V->RemoveViewportWidgetContent(Ecran.ToSharedRef());
	Ecran.Reset();
	Auto.Reset();
	Super::Deinitialize();
}

void UVCFleuveDepart::Partir()
{
	if (UVCMenuSousSysteme* M = Menu(GetWorld()); M && M->VoyagerLieu(LIEU_ARRIVEE)) return;
	UGameplayStatics::OpenLevel(GetWorld(), TEXT("/Game/Fleuve/L_RouteFleuve"));
}

void UVCFleuveDepart::Tick(float Dt)
{
	Super::Tick(Dt);
	UWorld* W = GetWorld();
	if (!W->HasBegunPlay()) return;
	Horloge += FMath::Min(Dt, 0.1f);
	if (!Auto.IsValid()) { if (Horloge > 0.5f) Poser(); return; }
	InviteD.Reset();
	APlayerController* PC = W->GetFirstPlayerController();
	const ACharacter* C = PC ? Cast<ACharacter>(PC->GetPawn()) : nullptr;
	const UVCMenuSousSysteme* M = Menu(W);
	// ni pendant le menu, ni pendant une scène où la caméra a quitté le personnage
	if (C && PC->GetViewTarget() == C && (!M || !M->AuMenu()) && FVector::Dist2D(C->GetActorLocation(), Auto->Position()) < 420.f && FMath::Abs(C->GetActorLocation().Z - Auto->Position().Z) < 250.f)
	{
		InviteD = TEXT("E  Prendre la route du fleuve");
		if (PC->WasInputKeyJustPressed(EKeys::E) || PC->WasInputKeyJustPressed(EKeys::Gamepad_FaceButton_Right)) { Partir(); return; }
	}
	TickEssai(Dt);
}

// essai automatique de l'aller-retour (-VCDepartEssai=dossier, avec le menu) : voir docs/FLEUVE.md
void UVCFleuveDepart::TickEssai(float Dt)
{
	using namespace VCFleuveEssaiDepart;
	if (Dossier().IsEmpty()) return;
	int32 Reste = 0;
#if WITH_EDITOR
	Reste = FAssetCompilingManager::Get().GetNumRemainingAssets();
#endif
	UWorld* W = GetWorld();
	UVCMenuSousSysteme* M = Menu(W);
	APlayerController* PC = W->GetFirstPlayerController();
	ACharacter* C = PC ? Cast<ACharacter>(PC->GetPawn()) : nullptr;
	if (!C) return;
	auto Capture = [&](const TCHAR* Nom)
	{
		FScreenshotRequest::RequestScreenshot(Dossier() / Nom, true, false);
		UE_LOG(LogVCDepart, Display, TEXT("essai %s : joueur %.0f %.0f %.0f, camionnette %.0f cm, invite « %s »"), Nom,
			C->GetActorLocation().X, C->GetActorLocation().Y, C->GetActorLocation().Z, FVector::Dist2D(C->GetActorLocation(), Auto->Position()), *InviteD);
	};
	// le menu d'abord : « Commencer » ; la ville finit de se préparer pendant qu'il est à l'écran
	if (Etape == 0 && M && M->AuMenu() && Horloge > 20.f && (Reste == 0 || Horloge > 90.f)) { Etape = 1; return; }
	if (Etape == 1 || Etape == 4)
	{
		if (M && !M->Jouable())
		{
			// « Commencer » au menu principal ; sans effet tant qu'il n'est pas ouvert, d'où le rappel toutes les quelques secondes
			static double Encore = 0.0;
			if (Etape == 1 && FPlatformTime::Seconds() > Encore) { Encore = FPlatformTime::Seconds() + 5.0; M->Valider(); }
			TEtape = 0.f;
			return;
		}
		const float Avant = TEtape;
		TEtape += Dt;
		if (Etape == 1 && Avant < 3.f && TEtape >= 3.f)
		{
			PC->ConsoleCommand(TEXT("DisableAllScreenMessages"));
			C->TeleportTo(VCFleuveBerge::Trottoir, FRotator(0, VCFleuveBerge::Regard, 0), false, true);
			PC->SetControlRotation(FRotator(-12.f, VCFleuveBerge::Regard - 28.f, 0));
		}
		if (Etape == 4 && Avant < 3.f && TEtape >= 3.f) PC->ConsoleCommand(TEXT("DisableAllScreenMessages"));
		if (Avant < 14.f && TEtape >= 14.f) Capture(Etape == 1 ? TEXT("21_depart_berge.png") : TEXT("23_retour_berge.png"));
		if (TEtape >= 16.f)
		{
			TEtape = 0.f;
			if (Etape == 1) { Etape = 2; Partir(); }
			else { Etape = 5; UE_LOG(LogVCDepart, Display, TEXT("essai du départ fini")); FPlatformMisc::RequestExit(false, TEXT("VCDepart")); }
		}
	}
}
