#include "VCReglagesTouches.h"

#include "Components/InputComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "VCReglagesSousSysteme.h"

AVCReglagesTouches::AVCReglagesTouches()
{
	PrimaryActorTick.bCanEverTick = false;
	SetHidden(true);
	SetCanBeDamaged(false);
}

void AVCReglagesTouches::Brancher(APlayerController* PC)
{
	if (!PC || Controleur.Get() == PC)
	{
		return;
	}
	if (APlayerController* Ancien = Controleur.Get())
	{
		DisableInput(Ancien);
	}
	Controleur = PC;
	EnableInput(PC);
	if (!InputComponent)
	{
		return;
	}
	auto Lier = [this](const FKey& K, void (AVCReglagesTouches::*Fn)())
	{
		FInputKeyBinding& B = InputComponent->BindKey(K, IE_Pressed, this, Fn);
		B.bConsumeInput = false;
		B.bExecuteWhenPaused = true;
	};
	Lier(EKeys::O, &AVCReglagesTouches::SurMenu);
	if (!GIsEditor)
	{
		Lier(EKeys::Escape, &AVCReglagesTouches::SurEchap);   // dans l'éditeur, Échap arrête le jeu
	}
	Lier(EKeys::F1, &AVCReglagesTouches::SurF1);
	Lier(EKeys::F2, &AVCReglagesTouches::SurF2);
	Lier(EKeys::F3, &AVCReglagesTouches::SurF3);
}

UVCReglagesSousSysteme* AVCReglagesTouches::Sys() const
{
	UWorld* W = GetWorld();
	UGameInstance* GI = W ? W->GetGameInstance() : nullptr;
	return GI ? GI->GetSubsystem<UVCReglagesSousSysteme>() : nullptr;
}

void AVCReglagesTouches::SurMenu() { if (UVCReglagesSousSysteme* S = Sys()) { S->Basculer(); } }
void AVCReglagesTouches::SurEchap()
{
	if (UVCReglagesSousSysteme::SurEchap().IsBound()) { UVCReglagesSousSysteme::SurEchap().Execute(); }
	else { SurMenu(); }
}
void AVCReglagesTouches::SurF1() { if (UVCReglagesSousSysteme* S = Sys()) { S->AppliquerPreset(0); } }
void AVCReglagesTouches::SurF2() { if (UVCReglagesSousSysteme* S = Sys()) { S->AppliquerPreset(1); } }
void AVCReglagesTouches::SurF3() { if (UVCReglagesSousSysteme* S = Sys()) { S->AppliquerPreset(2); } }
