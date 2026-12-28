#include "VCOmbresMonde.h"

#include "Camera/PlayerCameraManager.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"

static TAutoConsoleVariable<int32> CVarOmbresMonde(TEXT("vc.OmbresMonde"), 1, TEXT("Grande carte : refait les ombres du soleil gardées en mémoire quand on se déplace (0 non, 1 oui)."));

bool UVCOmbresMondeSousSysteme::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* W = Cast<UWorld>(Outer);
	return Super::ShouldCreateSubsystem(Outer) && W && (W->WorldType == EWorldType::Game || W->WorldType == EWorldType::PIE) && W->GetName().Contains(TEXT("L_Monde"));
}

void UVCOmbresMondeSousSysteme::Deinitialize()
{
	Forcer(false);
	Super::Deinitialize();
}

void UVCOmbresMondeSousSysteme::Forcer(bool bOui)
{
	if (bForce == bOui) return;
	if (IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(TEXT("r.Shadow.Virtual.Cache.ForceInvalidateDirectional"))) V->Set(bOui ? 1 : 0, ECVF_SetByCode);
	bForce = bOui;
}

void UVCOmbresMondeSousSysteme::Tick(float Dt)
{
	Super::Tick(Dt);
	Forcer(false);          // une seule image à la fois
	const APlayerController* J = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
	if (CVarOmbresMonde.GetValueOnGameThread() == 0 || !J || !J->PlayerCameraManager) return;
	const FVector P = J->PlayerCameraManager->GetCameraLocation();
	if (FVector::DistSquared(P, Vu) > FMath::Square(1500.0)) { Vu = P; Reste = 6; }
	if (Reste <= 0 || (Attente -= Dt) > 0.f) return;
	Forcer(true);
	--Reste;
	Attente = Reste > 3 ? 1.f : 2.5f;
}
