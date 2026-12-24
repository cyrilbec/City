// Scènes animées du Garden District (docs/GARDEN.md, « Scènes ») : le second line de l'après-midi, le bal sous les chênes du soir.
// Déclenchées par l'heure. Repère du plan : mètres, y vers le nord.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCScenesGarden.generated.h"

class UAudioComponent;
class UPointLightComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;
class UAnimSequence;

UCLASS()
class VCGARDEN_API UVCScenesGardenSousSysteme : public UTickableWorldSubsystem
{
	GENERATED_BODY()
public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override;

private:
	// un membre du défilé ou un fêtard : les jambes du clip principal, le buste d'un autre
	struct FMembre
	{
		TWeakObjectPtr<USkeletalMeshComponent> Corps;
		TWeakObjectPtr<UStaticMeshComponent> Ombrelle;
		TWeakObjectPtr<UAnimSequence> Buste;
		TArray<int32> Os;              // index dans le squelette des os du buste, INDEX_NONE ailleurs
		float Recul = 0.f, Cote = 0.f, Phase = 0.f;
		int32 Main = INDEX_NONE;
	};
	void Poser();
	void PoserDefile();
	void PoserBal();
	void Finir(int32 Rang);
	void Montrer(int32 Scene, bool b);

	UPROPERTY(Transient) TObjectPtr<AActor> Defile;
	UPROPERTY(Transient) TObjectPtr<AActor> Bal;
	UPROPERTY(Transient) TArray<TObjectPtr<UAudioComponent>> SonsDefile;
	UPROPERTY(Transient) TArray<TObjectPtr<UAudioComponent>> SonsBal;
	UPROPERTY(Transient) TArray<TObjectPtr<UPointLightComponent>> LampesBal;
	TArray<FMembre> Membres;
	struct FDanseur { TWeakObjectPtr<USkeletalMeshComponent> Corps; FVector2D C; float Phase = 0.f, Cote = 1.f; };
	TArray<FDanseur> Danseurs;
	bool bDefile = false, bBal = false, bPose = false, bAnnonceDefile = false, bAnnonceBal = false;
	float Horloge = 0.f, Tete = 0.f, Temps = 0.f;
};
