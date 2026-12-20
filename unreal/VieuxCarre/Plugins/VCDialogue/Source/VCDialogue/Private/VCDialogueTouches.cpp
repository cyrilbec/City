#include "VCDialogueTouches.h"

#include "Components/InputComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "VCDialogueSousSysteme.h"

AVCDialogueTouches::AVCDialogueTouches()
{
	PrimaryActorTick.bCanEverTick = false;
	SetHidden(true);
	SetCanBeDamaged(false);
	bBlockInput = false;
}

void AVCDialogueTouches::Brancher(APlayerController* PC)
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
	if (InputComponent)
	{
		// Liaison de touche classique : la touche n'est pas consommée (les autres liaisons, Blueprint ou Enhanced Input, la voient encore).
		FInputKeyBinding& B = InputComponent->BindKey(EKeys::E, IE_Pressed, this, &AVCDialogueTouches::SurParler);
		B.bConsumeInput = false;
		B.bExecuteWhenPaused = false;
	}
}

void AVCDialogueTouches::SurParler()
{
	if (UWorld* W = GetWorld())
	{
		if (UGameInstance* GI = W->GetGameInstance())
		{
			if (UVCDialogueSousSysteme* S = GI->GetSubsystem<UVCDialogueSousSysteme>())
			{
				if (!S->EstOuverte())
				{
					S->Parler();
				}
			}
		}
	}
}
