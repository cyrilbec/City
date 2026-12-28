// Personnage joué (docs/UNREAL.md, « Personnage masculin ») : Rémy, en attendant le corps d'Abel. BP_Promeneur porte un composant d'acteur enfant « Camille »
// (nom d'origine, gardé : l'asset le porte) : on met dans cet acteur BP_MHC_Remy. vc.personnage 0 rend la classe posée dans BP_Promeneur. Les deux ont le
// même squelette et les mêmes composants « Body » et « Face », chaque greffon retrouvant le nouveau corps quand l'ancien disparaît.
#include "VCPersonnage.h"

#include "Components/ChildActorComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/PackageName.h"
#include "UObject/StrongObjectPtr.h"
#include "UObject/UnrealType.h"
#include "Engine/SkeletalMesh.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCPersonnage, Log, All);

static TAutoConsoleVariable<int32> CVarPersonnage(TEXT("vc.personnage"), 1, TEXT("Personnage joué : 1 Rémy (défaut) ; 0 le modèle posé dans BP_Promeneur."));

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

	/** Mèches du MetaHuman. Le blueprint leur donne à la fois une liaison à la peau et un os d'accroche (« AttachmentName ») que le moteur
	    ajoute par-dessus (UGroomComponent::TickComponent) : le mouvement de la tête comptait deux fois. Et la liaison elle-même perd la moitié
	    avant de la coiffure quand elle est assise. Résultat : un personnage chauve dans la barque.
	    Sourcils et cils gardent la liaison (ils suivent les expressions) sans l'os ; les cheveux perdent la liaison et sont portés d'un bloc par
	    l'os de la tête. */
	void CoiffureSurLaTete(AActor* Fils)
	{
		if (!Fils)
		{
			return;
		}
		TInlineComponentArray<USceneComponent*> Pieces(Fils);
		for (USceneComponent* S : Pieces)
		{
			USkeletalMeshComponent* Tete = S->GetClass()->GetFName() == FName(TEXT("GroomComponent")) ? Cast<USkeletalMeshComponent>(S->GetAttachParent()) : nullptr;
			const FStrProperty* Accroche = Tete ? FindFProperty<FStrProperty>(S->GetClass(), TEXT("AttachmentName")) : nullptr;
			const FObjectPropertyBase* PLiaison = Tete ? FindFProperty<FObjectPropertyBase>(S->GetClass(), TEXT("BindingAsset")) : nullptr;
			UObject* Liaison = PLiaison ? PLiaison->GetObjectPropertyValue_InContainer(S) : nullptr;
			if (!Accroche || !Liaison || Accroche->GetPropertyValue_InContainer(S).IsEmpty())
			{
				continue;          // sans liaison (ou déjà fait), l'os de la tête est la seule chose qui les fait suivre
			}
			const FName Os(*Accroche->GetPropertyValue_InContainer(S));
			Accroche->SetPropertyValue_InContainer(S, FString());
			// la position d'une mèche portée par l'os : l'inverse de la pose de référence de la tête sur laquelle elle a été coiffée
			USkeletalMesh* Coiffee = nullptr;
			for (const TCHAR* Nom : { TEXT("SourceSkeletalMesh"), TEXT("TargetSkeletalMesh") })
			{
				const FObjectPropertyBase* P = FindFProperty<FObjectPropertyBase>(Liaison->GetClass(), Nom);
				if (!Coiffee && P)
				{
					Coiffee = Cast<USkeletalMesh>(P->GetObjectPropertyValue_InContainer(Liaison));
				}
			}
			const int32 I = Coiffee ? Coiffee->GetRefSkeleton().FindBoneIndex(Os) : INDEX_NONE;
			UFunction* Delier = S->GetFName() == FName(TEXT("Hair")) && I != INDEX_NONE ? S->FindFunction(TEXT("SetBindingAsset")) : nullptr;
			if (Delier)
			{
				struct { UObject* Liaison = nullptr; } Args;
				S->ProcessEvent(Delier, &Args);
				S->AttachToComponent(Tete, FAttachmentTransformRules::KeepRelativeTransform, Os);
				S->SetRelativeTransform(FTransform(Coiffee->GetComposedRefPoseMatrix(I)).Inverse());
			}
			else
			{
				S->AttachToComponent(Tete, FAttachmentTransformRules::KeepRelativeTransform, NAME_None);
				S->SetRelativeTransform(FTransform::Identity);
			}
			S->MarkRenderStateDirty();
			UE_LOG(LogVCPersonnage, Log, TEXT("%s : %s"), *S->GetName(), Delier ? TEXT("portés par la tête") : TEXT("liés à la peau, sans l'os d'accroche"));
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
		static TStrongObjectPtr<UClass> Origine;
		static TStrongObjectPtr<UClass> Remy;
		static int32 Absent = -1;
		TInlineComponentArray<UChildActorComponent*> Enfants(Pion);
		for (UChildActorComponent* C : Enfants)
		{
			if (!C || C->GetFName() != FName(TEXT("Camille")) || !C->GetChildActorClass())
			{
				continue;
			}
			if (!Origine.IsValid() && !C->GetChildActorClass()->GetName().Contains(TEXT("Remy")))
			{
				Origine.Reset(C->GetChildActorClass().Get());
			}
			UClass* Voulue = Origine.Get();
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
						UE_LOG(LogVCPersonnage, Warning, TEXT("%s absent : le modèle de BP_Promeneur reste (unreal/scripts/heros.py, VC_HEROS_NOM=Remy)"), PAQUET_REMY);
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
			CoiffureSurLaTete(C->GetChildActor());
		}
	}
}
