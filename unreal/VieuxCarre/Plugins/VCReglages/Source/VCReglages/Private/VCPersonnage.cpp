// Choix du personnage jouable (docs/UNREAL.md, « Personnage masculin »). BP_Promeneur porte un composant d'acteur enfant « Camille » : on change la classe
// de cet acteur (BP_MHC_Camille ou BP_MHC_Remy). Les deux ont le même squelette et les mêmes composants « Body » et « Face » : marche, regard, saut,
// assises, mains et chutes marchent pour l'un comme pour l'autre, chaque greffon retrouvant le nouveau corps quand l'ancien disparaît.
#include "VCPersonnage.h"

#include "Components/ChildActorComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/PackageName.h"
#include "UObject/StrongObjectPtr.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCPersonnage, Log, All);

static TAutoConsoleVariable<int32> CVarPersonnage(TEXT("vc.personnage"), 0, TEXT("Personnage joué : 0 Camille, 1 Rémy."));

namespace
{
	/** Tête sans rig (Rémy avant remy.py assembler) : sans animation propre, elle reprend la pose du corps ; avec ABP_Face, rien à faire. */
	void SuivreTete(AActor* Fils)
	{
		if (!Fils)
		{
			return;
		}
		USkeletalMeshComponent* Corps = nullptr;
		USkeletalMeshComponent* Tete = nullptr;
		TInlineComponentArray<USkeletalMeshComponent*> Mailles(Fils);
		for (USkeletalMeshComponent* M : Mailles)
		{
			if (M->GetFName() == FName(TEXT("Body"))) { Corps = M; }
			else if (M->GetFName() == FName(TEXT("Face"))) { Tete = M; }
		}
		if (Corps && Tete && !Tete->GetAnimClass() && Tete->LeaderPoseComponent.Get() != Corps)
		{
			Tete->SetLeaderPoseComponent(Corps, true);
		}
	}
}

namespace VCPersonnage
{
	void Suivre(UWorld* Monde)
	{
		APawn* Pion = Monde ? UGameplayStatics::GetPlayerPawn(Monde, 0) : nullptr;
		if (!Pion)
		{
			return;
		}
		static const TCHAR* PAQUET_REMY = TEXT("/Game/MetaHumans/MHC_Remy/BP_MHC_Remy");
		static TStrongObjectPtr<UClass> Camille;
		static TStrongObjectPtr<UClass> Remy;
		static int32 Absent = -1;
		TInlineComponentArray<UChildActorComponent*> Enfants(Pion);
		for (UChildActorComponent* C : Enfants)
		{
			if (!C || C->GetFName() != FName(TEXT("Camille")) || !C->GetChildActorClass())
			{
				continue;
			}
			if (!Camille.IsValid() && !C->GetChildActorClass()->GetName().Contains(TEXT("Remy")))
			{
				Camille.Reset(C->GetChildActorClass().Get());
			}
			UClass* Voulue = Camille.Get();
			if (CVarPersonnage.GetValueOnGameThread() == 1)
			{
				if (!Remy.IsValid() && Absent < 0)
				{
					if (FPackageName::DoesPackageExist(PAQUET_REMY))
					{
						Remy.Reset(LoadClass<AActor>(nullptr, *(FString(PAQUET_REMY) + TEXT(".BP_MHC_Remy_C"))));
					}
					Absent = Remy.IsValid() ? 0 : 1;
					if (Absent)
					{
						UE_LOG(LogVCPersonnage, Warning, TEXT("%s absent : Camille reste (unreal/scripts/heros.py, VC_HEROS_NOM=Remy)"), PAQUET_REMY);
					}
				}
				if (Remy.IsValid())
				{
					Voulue = Remy.Get();
				}
			}
			if (Voulue && C->GetChildActorClass() != Voulue)
			{
				C->SetChildActorClass(Voulue);
				UE_LOG(LogVCPersonnage, Log, TEXT("personnage : %s"), *Voulue->GetName());
			}
			if (Remy.IsValid() && C->GetChildActorClass() == Remy.Get())
			{
				SuivreTete(C->GetChildActor());
			}
		}
	}
}
