// Banc de contrôle de la tenue de Camille : avec -VCRobePlans=<dossier>, des gros plans sous quatre angles à intervalle régulier, pendant n'importe quel essai.
// -VCRobeDebut=<s> (14), -VCRobePeriode=<s> (1), -VCRobeFin=<s> (0 : jamais, sinon quitte à cette heure).
// -VCRobeParcours="x,y,z,cap" : depuis ce point dégagé, joue repos, marche, course, arrêt, demi-tour, sauts et roulade, les photographie, puis quitte.
// Aucun effet sans l'option.
#pragma once
#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCRobePlans.generated.h"

class USceneCaptureComponent2D;
class UTextureRenderTarget2D;
class ACharacter;
class USkeletalMeshComponent;

UCLASS()
class UVCRobePlans : public UTickableWorldSubsystem
{
	GENERATED_BODY()
public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override
	{
		FString D;
		return FParse::Value(FCommandLine::Get(), TEXT("VCRobePlans="), D) && Super::ShouldCreateSubsystem(Outer);
	}
	virtual void Initialize(FSubsystemCollectionBase& C) override
	{
		Super::Initialize(C);
		FParse::Value(FCommandLine::Get(), TEXT("VCRobePlans="), Dossier);
		FParse::Value(FCommandLine::Get(), TEXT("VCRobeDebut="), Debut);
		FParse::Value(FCommandLine::Get(), TEXT("VCRobePeriode="), Periode);
		FParse::Value(FCommandLine::Get(), TEXT("VCRobeFin="), Fin);
		FString P;
		if (FParse::Value(FCommandLine::Get(), TEXT("VCRobeParcours="), P, false))
		{
			TArray<FString> V;
			P.ParseIntoArray(V, TEXT(","));
			if (V.Num() == 4)
			{
				bParcours = true;
				Depart = FVector(FCString::Atof(*V[0]), FCString::Atof(*V[1]), FCString::Atof(*V[2]));
				Cap = FCString::Atof(*V[3]);
			}
		}
		Prochain = Debut;
	}
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UVCRobePlans, STATGROUP_Tickables); }
	virtual bool IsTickableInEditor() const override { return false; }
	virtual void Tick(float Dt) override;

private:
	void Prendre(USkeletalMeshComponent* Corps, const FString& Nom);
	void Parcours(ACharacter* C, USkeletalMeshComponent* Corps, float Dt);

	UPROPERTY() TObjectPtr<USceneCaptureComponent2D> Cam;
	UPROPERTY() TObjectPtr<UTextureRenderTarget2D> Cible;
	FString Dossier;
	FVector Depart = FVector::ZeroVector;
	float Debut = 14.f, Periode = 1.f, Fin = 0.f, Horloge = 0.f, Prochain = 0.f, Cap = 0.f, TSeg = -1.f;
	int32 Indice = 0, Seg = 0, Prise = 0;
	bool bParcours = false, bSaute = false;
};
