// Le départ pour la montagne, dans le Vieux Carré : une seconde camionnette sur Decatur, « E » pour partir.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCVehicule.h"
#include "VCMontagneDepart.generated.h"

namespace VCMontagneVille
{
	// à la suite de la camionnette du fleuve, contre la même bordure
	const FVector Camionnette(-2100, 33400, 0), Trottoir(-2100, 33660, 120);
	constexpr float Regard = -90.f;
}

/** -VCMontagneAller=dossier : aller et retour joués seuls, avec captures. */
namespace VCMontagneAller
{
	extern int32 Etape;
	const FString& Dossier();
}

UCLASS()
class UVCMontagneDepart : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Deinitialize() override;
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override;
	const FString& Invite() const { return InviteD; }

private:
	void Poser();
	void Partir();

	UPROPERTY() TObjectPtr<AActor> Porteur;
	TSharedPtr<FVCVehicule> Auto;
	TSharedPtr<class SWidget> Ecran;
	float Horloge = 0.f, TEssai = 0.f;
	FString InviteD;
};
