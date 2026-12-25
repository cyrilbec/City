// Départ de la route du fleuve dans le Vieux Carré : une camionnette garée au bord de la rue Decatur, côté berge, devant la place Jackson ;
// « E » à côté d'elle emmène sur la route (même trajet que le menu, avec l'écran de chargement), et « Rentrer au Vieux Carré » y ramène.
// Posée au démarrage sur la seule carte L_VieuxCarre, sans rien changer au niveau. Voir docs/FLEUVE.md.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCVehicule.h"
#include "VCFleuveDepart.generated.h"

class SWidget;
class UBoxComponent;

/** Les places du départ, en cm d'Unreal (la camionnette est au plan x = -12, y = -334, dans la file de stationnement ; le trottoir est au sud d'elle). */
namespace VCFleuveBerge
{
	inline const FVector Camionnette(-1200.0, 33400.0, 0.0);
	inline const FVector Trottoir(-1200.0, 33660.0, 120.0);
	constexpr float Regard = -90.f;          // vers la camionnette
	inline const TCHAR* Carte = TEXT("/Game/Ville/L_VieuxCarre");
}

UCLASS()
class VCFLEUVE_API UVCFleuveDepart : public UTickableWorldSubsystem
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
	void TickEssai(float Dt);

	UPROPERTY() TObjectPtr<AActor> Porteur;
	TSharedPtr<FVCVehicule> Auto;
	TSharedPtr<SWidget> Ecran;
	FString InviteD;
	float Horloge = 0.f, TEtape = 0.f;
};
