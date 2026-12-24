#include "VCRobeTombe.h"
#include "ChaosClothAsset/ClothAssetInteractor.h"
#include "ChaosClothAsset/ClothComponent.h"
#include "Components/ChildActorComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/Character.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"

namespace
{
	TAutoConsoleVariable<int32> CVarTombe(TEXT("vc.robe.tombe"), 1, TEXT("Jupe de Camille relâchée quand elle s'accroupit, s'agenouille ou s'assoit."));
	// ECART et BUTEE de robe.py (debout), puis les mêmes quand le bassin est descendu
	constexpr float ECART = 17.f, BUTEE = 4.f, ECART_BAS = 42.f, BUTEE_BAS = 24.f;
	constexpr float HAUTEUR_DEBOUT = 80.f, HAUTEUR_PLIEE = 62.f;      // hauteur du bassin au-dessus des pieds, cm
}

void UVCRobeTombe::Chercher()
{
	ACharacter* C = Cast<ACharacter>(UGameplayStatics::GetPlayerPawn(GetWorld(), 0));
	if (!C) return;
	TInlineComponentArray<UChildActorComponent*> Enfants(C);
	for (UChildActorComponent* E : Enfants)
	{
		AActor* F = E ? E->GetChildActor() : nullptr;
		if (!F) continue;
		TInlineComponentArray<UChaosClothComponent*> Tissus(F);
		for (UChaosClothComponent* T : Tissus)
			if (T->GetFName() == FName(TEXT("Robe")))
			{
				TInlineComponentArray<USkeletalMeshComponent*> Ms(F);
				for (USkeletalMeshComponent* M : Ms)
					if (M->GetFName() == FName(TEXT("Body"))) { Corps = M; Jupe = T; Ecrite = -1.f; }
			}
	}
}

void UVCRobeTombe::Tick(float Dt)
{
	UWorld* W = GetWorld();
	if (!W || !W->IsGameWorld()) return;
	if (!Jupe.IsValid() || !Corps.IsValid())
	{
		Attente -= Dt;
		if (Attente > 0.f) return;
		Attente = 1.f;
		Chercher();
		if (!Jupe.IsValid() || !Corps.IsValid()) return;
	}
	const float H = Corps->GetSocketTransform(TEXT("pelvis"), RTS_Component).GetLocation().Z;
	const float Voulu = CVarTombe.GetValueOnGameThread() ? float(1.0 - FMath::SmoothStep(HAUTEUR_PLIEE, HAUTEUR_DEBOUT, H)) : 0.f;
	Part = FMath::FInterpConstantTo(Part, Voulu, Dt, 2.f);          // une demi-seconde : le tissu suit sans à-coup
	if (FMath::Abs(Part - Ecrite) < 0.04f && !(Part == Voulu && Ecrite != Part)) return;
	if (Ecrite < 0.f && Part <= 0.f) { Ecrite = 0.f; return; }
	UChaosClothAssetInteractor* I = Jupe->GetClothOutfitInteractor();
	if (!I) return;
	I->SetWeightedFloatPropertyValue(TEXT("MaxDistance"), -1, FVector2D(0.f, FMath::Lerp(ECART, ECART_BAS, Part)));
	I->SetWeightedFloatPropertyValue(TEXT("BackstopDistance"), -1, FVector2D(FMath::Lerp(BUTEE, BUTEE_BAS, Part), FMath::Lerp(BUTEE, BUTEE_BAS, Part)));
	Ecrite = Part;
	UE_LOG(LogTemp, Verbose, TEXT("VCRobeTombe : bassin %.0f cm, part %.2f"), H, Part);
}
