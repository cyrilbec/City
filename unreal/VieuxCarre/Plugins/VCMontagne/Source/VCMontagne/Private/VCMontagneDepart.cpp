#include "VCMontagneDepart.h"

#include "VCMenuSousSysteme.h"

#include "Components/BoxComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"
#include "VCHabillage.h"
#include "Widgets/SLeafWidget.h"
#if WITH_EDITOR
#include "AssetCompilingManager.h"
#endif

DEFINE_LOG_CATEGORY_STATIC(LogVCMontDepart, Log, All);

namespace VCMontagneAller
{
	int32 Etape = 0;
	const FString& Dossier()
	{
		static const FString D = [] { FString S; FParse::Value(FCommandLine::Get(), TEXT("VCMontagneAller="), S); return S; }();
		return D;
	}
}

namespace
{
	class SVCMontInvite : public SLeafWidget
	{
	public:
		SLATE_BEGIN_ARGS(SVCMontInvite) {}
		SLATE_END_ARGS()
		void Construct(const FArguments&, UVCMontagneDepart* S) { Moi = S; SetVisibility(EVisibility::HitTestInvisible); FVCHabillage::Obtenir().Charger(); }
		virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(1920, 1080); }
		virtual bool ComputeVolatility() const override { return true; }
		virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&, FSlateWindowElementList& L, int32 C, const FWidgetStyle&, bool) const override
		{
			const UVCMontagneDepart* S = Moi.Get();
			if (!S || S->Invite().IsEmpty()) return C;
			FVCToile T(G, L, C, 1.f);
			T.Texte(S->Invite(), T.Largeur() * 0.5f + 1.5f, 931.5f, 25, FLinearColor(0, 0, 0, 0.85f), 0.5f); T.Suivante();
			T.Texte(S->Invite(), T.Largeur() * 0.5f, 930, 25, VCCouleur::Creme, 0.5f);
			return C + 4;
		}
		TWeakObjectPtr<UVCMontagneDepart> Moi;
	};

	UVCMenuSousSysteme* Menu(const UWorld* W)
	{
		UGameInstance* G = W ? W->GetGameInstance() : nullptr;
		return G ? G->GetSubsystem<UVCMenuSousSysteme>() : nullptr;
	}
}

bool UVCMontagneDepart::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* W = Cast<UWorld>(Outer);
	return W && (W->WorldType == EWorldType::Game || W->WorldType == EWorldType::PIE) && W->GetName().Contains(TEXT("L_VieuxCarre"));
}

TStatId UVCMontagneDepart::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UVCMontagneDepart, STATGROUP_Tickables); }

void UVCMontagneDepart::Poser()
{
	UWorld* W = GetWorld();
	FHitResult H;
	const FVector C = VCMontagneVille::Camionnette;
	if (!W->LineTraceSingleByChannel(H, C + FVector(0, 0, 250), C - FVector(0, 0, 300), ECC_Visibility)) return;          // chaussée pas encore chargée
	const TSharedPtr<FJsonObject> Def = MakeShared<FJsonObject>();
	Def->SetBoolField(TEXT("phares"), false);
	Def->SetArrayField(TEXT("teinte"), { MakeShared<FJsonValueNumber>(.16), MakeShared<FJsonValueNumber>(.045), MakeShared<FJsonValueNumber>(.03) });
	TSharedPtr<FVCVehicule> V = MakeShared<FVCVehicule>();
	const bool bOk = V->Creer(W, Def, TEXT("/Game/Ville/Modules/SM_car_pickup"), FVector(C.X, C.Y, H.ImpactPoint.Z), 0.f, false);
	Auto = V;          // on ne réessaie pas à chaque image
	if (!bOk) { UE_LOG(LogVCMontDepart, Warning, TEXT("camionnette du départ non créée")); return; }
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
		SAssignNew(Ecran, SVCMontInvite, this);
		Vp->AddViewportWidgetContent(Ecran.ToSharedRef(), 25);
	}
	UE_LOG(LogVCMontDepart, Display, TEXT("camionnette de la montagne posée en %.0f %.0f %.0f"), V->Position().X, V->Position().Y, V->Position().Z);
}

void UVCMontagneDepart::Deinitialize()
{
	if (UWorld* W = GetWorld()) if (UGameViewportClient* V = W->GetGameViewport(); V && Ecran.IsValid()) V->RemoveViewportWidgetContent(Ecran.ToSharedRef());
	Ecran.Reset();
	Auto.Reset();
	Super::Deinitialize();
}

void UVCMontagneDepart::Partir()
{
	if (UVCMenuSousSysteme* M = Menu(GetWorld()); M && M->VoyagerLieu(TEXT("Monts de la Brume : le départ"))) return;
	UGameplayStatics::OpenLevel(GetWorld(), TEXT("/Game/Montagne/L_Montagne"));
}

void UVCMontagneDepart::Tick(float Dt)
{
	Super::Tick(Dt);
	UWorld* W = GetWorld();
	if (!W->HasBegunPlay()) return;
	Horloge += FMath::Min(Dt, 0.1f);
	if (!Auto.IsValid()) { if (Horloge > 0.5f) Poser(); return; }
	InviteD.Reset();
	APlayerController* PC = W->GetFirstPlayerController();
	ACharacter* C = PC ? Cast<ACharacter>(PC->GetPawn()) : nullptr;
	const UVCMenuSousSysteme* M = Menu(W);
	if (!C) return;
	// essai : on se met devant la camionnette, capture, on part ; au retour, capture et fin
	if (!VCMontagneAller::Dossier().IsEmpty())
	{
		if (Horloge < 20.f) return;
#if WITH_EDITOR
		if (Horloge < 600.f && FAssetCompilingManager::Get().GetNumRemainingAssets() > 0) return;
#endif
		if (VCMontagneAller::Etape == 0 && M && !M->Jouable())          // « Commencer » au menu principal, rappelé tant qu'il n'est pas ouvert
		{
			static double Encore = 0.0;
			if (FPlatformTime::Seconds() > Encore) { Encore = FPlatformTime::Seconds() + 5.0; Menu(W)->Valider(); }
			return;
		}
		const float Avant = TEssai;
		TEssai += Dt;
		if (Avant == 0.f)
		{
			PC->ConsoleCommand(TEXT("DisableAllScreenMessages"));
			C->TeleportTo(VCMontagneVille::Trottoir, FRotator(0, VCMontagneVille::Regard, 0), false, true);
			PC->SetControlRotation(FRotator(-12, VCMontagneVille::Regard, 0));
		}
		if (Avant < 8.f && TEssai >= 8.f) FScreenshotRequest::RequestScreenshot(VCMontagneAller::Dossier() / (VCMontagneAller::Etape == 0 ? TEXT("aller_1_ville.png") : TEXT("aller_4_retour.png")), true, false);
		if (Avant < 10.f && TEssai >= 10.f)
		{
			if (VCMontagneAller::Etape == 0) { VCMontagneAller::Etape = 1; Partir(); }
			else { UE_LOG(LogVCMontDepart, Display, TEXT("essai fini")); FPlatformMisc::RequestExit(false, TEXT("VCMontagne")); }
		}
	}
	if (M && M->AuMenu()) return;
	if (FVector::Dist2D(C->GetActorLocation(), Auto->Position()) < 420.f)
	{
		InviteD = TEXT("E  Partir pour les montagnes");
		if (PC->WasInputKeyJustPressed(EKeys::E) || PC->WasInputKeyJustPressed(EKeys::Gamepad_FaceButton_Right)) Partir();
	}
}
