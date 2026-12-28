// L'envol des hérons (docs/BAYOU.md) : le dortoir d'aigrettes de l'île. Elles y dorment la nuit, s'envolent toutes quand le joueur approche, tournent au-dessus du lac
// et reviennent se poser ; le matin elles partent par petits groupes, le soir elles rentrent. Repère du plan : mètres, y vers le nord, eau à z = 0.
#pragma once

#include "CoreMinimal.h"
#include "VCBayouRepere.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCEnvol.generated.h"

class UInstancedStaticMeshComponent;
class USoundAttenuation;

UCLASS()
class VCBAYOU_API UVCEnvolSousSysteme : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& W) override;

	bool bInstalle = false;          // grande carte : rien n'est posé avant qu'on approche (VCBayouRepere)
	void Installer(UWorld& W);
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override;

	/** Fait partir toute la colonie, en vague depuis l'oiseau le plus proche de ce point du plan. */
	void Effrayer(const FVector& De);
	/** Remet tout le monde sur les branches (essais). */
	void Reposer();
	int32 EnVol() const { return NbVol; }

private:
	enum : uint8 { Dort, Guette, Vole, Rentre, Absent };
	struct FOiseau
	{
		FVector Perchoir, P, V;
		uint8 Etat = Dort;
		int32 Bande = 0;             // une dizaine d'oiseaux qui restent ensemble
		float Cap0 = 0.f, Cap = 0.f, Roulis = 0.f, Tangage = 0.f, Ampli = 0.f, Taille = 1.f, Alea = 0.f, T = 0.f, Depart = -1.f;
		FVector Ecart = FVector::ZeroVector;
		bool bSale = true;           // à récrire même s'il ne bouge pas
	};
	struct FPlume { FVector P; float Phase = 0.f, Age = -1.f; };

	UInstancedStaticMeshComponent* Copies(const TCHAR* Nom, int32 N, int32 Donnees);
	void Decoller(FOiseau& O, const FVector& Fuite, bool bPanique);
	void Voler(FOiseau& O, float Dt);
	void Montrer(int32 i);
	void Son(const TCHAR* Nom, const FVector& Ou, float Vol, float Ton);
	FVector Meneur(int32 Bande) const;       // point que suit une bande
	static FVector Ue(const FVector& P) { return VCBayouRepere::Ue(P); }
	static FVector Plan(const FVector& U) { return VCBayouRepere::Plan(U); }

	UPROPERTY(Transient) TObjectPtr<AActor> Porteur;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> IDort;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> IGuet;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> IVol;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> IPlumes;
	UPROPERTY(Transient) TObjectPtr<USoundAttenuation> Portee;

	TArray<FOiseau> Oiseaux;
	TArray<FPlume> Plumes;
	FVector Ile = FVector(780, 604, 0.6), Dernier = FVector::ZeroVector, Peur = FVector::ZeroVector;
	float Horloge = 0.f, TPeur = -1e3f, Calme = 0.f, ProchainCri = 0.f;
	int32 NbVol = 0;
};
