// Essais de lumière en direct (hors version « Shipping ») : vc.essai <acteur> <propriété> <valeur>, puis vc.essai.retour pour tout remettre.
// vc.champ <degrés> : champ de vision imposé (gros plans de perf.py) ; 0 : celui du jeu.
//   <acteur> : étiquette exacte (éditeur) ou morceau du nom de classe ou d'objet ; <propriété> : champ de l'acteur ou d'un de ses composants, « Settings.X » pour un volume de
//   post-traitement (la case bOverride_X est cochée) ; <valeur> : texte d'Unreal sans espace, par ex. 7000 ou (X=1,Y=1,Z=1,W=1). Rien n'est enregistré dans le niveau.
#include "Components/SceneComponent.h"
#include "Engine/World.h"
#include "Camera/PlayerCameraManager.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "UObject/UnrealType.h"

#if !UE_BUILD_SHIPPING
DEFINE_LOG_CATEGORY_STATIC(LogVCEssai, Log, All);

namespace
{
	struct FAvant
	{
		TWeakObjectPtr<UObject> Objet;
		FString Chemin, Valeur;
		bool bCoche = false;
	};
	TArray<FAvant> GAvant;

	bool Pose(UObject* O, const FString& Chemin, const FString& Valeur, bool bMemorise, bool bCoche = true)
	{
		FString Tete = Chemin, Reste;
		Chemin.Split(TEXT("."), &Tete, &Reste);
		void* Base = O;
		const UStruct* Type = O->GetClass();
		if (!Reste.IsEmpty())
		{
			const FStructProperty* S = FindFProperty<FStructProperty>(Type, *Tete);
			if (!S)
			{
				return false;
			}
			Base = S->ContainerPtrToValuePtr<void>(O);
			Type = S->Struct;
			Tete = Reste;
		}
		FProperty* P = FindFProperty<FProperty>(Type, *Tete);
		if (!P)
		{
			return false;
		}
		const FBoolProperty* Case = FindFProperty<FBoolProperty>(Type, *(TEXT("bOverride_") + Tete));
		void* Ici = P->ContainerPtrToValuePtr<void>(Base);
		if (bMemorise)
		{
			FAvant A;
			A.Objet = O;
			A.Chemin = Chemin;
			P->ExportTextItem_Direct(A.Valeur, Ici, nullptr, nullptr, PPF_None);
			A.bCoche = Case && Case->GetPropertyValue_InContainer(Base);
			GAvant.Add(A);
		}
		const bool bOk = P->ImportText_Direct(*Valeur, Ici, O, PPF_None) != nullptr;
		if (Case)
		{
			Case->SetPropertyValue_InContainer(Base, bCoche);
		}
		if (UActorComponent* C = Cast<UActorComponent>(O))
		{
			if (USceneComponent* Sc = Cast<USceneComponent>(C))       // RelativeRotation du soleil
			{
				Sc->UpdateComponentToWorld();
			}
			C->MarkRenderStateDirty();
		}
		return bOk;
	}

	void Essai(const TArray<FString>& Args, UWorld* W)
	{
		if (!W || Args.Num() < 3)
		{
			return;
		}
		int32 N = 0;
		for (TActorIterator<AActor> It(W); It; ++It)
		{
			bool bBon = It->GetClass()->GetName().Contains(Args[0]) || It->GetName().Contains(Args[0]);
#if WITH_EDITOR
			bBon |= It->GetActorLabel(false) == Args[0];
#endif
			if (!bBon)
			{
				continue;
			}
			if (Pose(*It, Args[1], Args[2], true))
			{
				++N;
				continue;
			}
			for (UActorComponent* C : It->GetComponents())
			{
				N += C && Pose(C, Args[1], Args[2], true) ? 1 : 0;
			}
		}
		UE_LOG(LogVCEssai, Display, TEXT("%s %s = %s : %d"), *Args[0], *Args[1], *Args[2], N);
	}

	void Retour()
	{
		for (int32 I = GAvant.Num() - 1; I >= 0; --I)
		{
			if (UObject* O = GAvant[I].Objet.Get())
			{
				Pose(O, GAvant[I].Chemin, GAvant[I].Valeur, false, GAvant[I].bCoche);
			}
		}
		GAvant.Reset();
	}

	FAutoConsoleCommandWithWorldAndArgs GEssai(TEXT("vc.essai"), TEXT("vc.essai <acteur> <propriété> <valeur>"), FConsoleCommandWithWorldAndArgsDelegate::CreateStatic(&Essai));
	void Champ(const TArray<FString>& Args, UWorld* W)
	{
		APlayerController* PC = W ? W->GetFirstPlayerController() : nullptr;
		if (PC && PC->PlayerCameraManager && Args.Num())
		{
			PC->PlayerCameraManager->SetFOV(FCString::Atof(*Args[0]));      // 0 : rend la main à la caméra du jeu
		}
	}

	FAutoConsoleCommandWithWorldAndArgs GChamp(TEXT("vc.champ"), TEXT("vc.champ <degrés>, 0 pour rendre la main"), FConsoleCommandWithWorldAndArgsDelegate::CreateStatic(&Champ));
	FAutoConsoleCommand GRetour(TEXT("vc.essai.retour"), TEXT("annule tous les vc.essai"), FConsoleCommandDelegate::CreateStatic(&Retour));
}
#endif
