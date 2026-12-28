// Garden District (docs/GARDEN.md), posé par la base commune VCQuartier d'après Data/secteurs/garden.json, fait rouler le tramway, ouvre les portes, anime les gens et les bêtes.
// Repère du plan : mètres, x vers l'est, y vers le nord. Unreal : cm, y retourné, lacet opposé. Les personnages et la plupart des meubles regardent +Y (lacet 90°).
#pragma once

#include "CoreMinimal.h"
#include "VCQuartier.h"
#include "VCGarden.generated.h"

class UPoseableMeshComponent;

USTRUCT()
struct FVCGardenTram
{
	GENERATED_BODY()
	UPROPERTY(Transient) TObjectPtr<AVCQuartierPorteur> Acteur;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> PercheA;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> PercheB;
	UPROPERTY(Transient) TObjectPtr<UAudioComponent> Roule;
	double X = 0.0, Y = 0.0;          // plan, m
	float V = 0.f, Attente = 0.f, Sonne = 0.f;
	int32 Sens = 1, Arret = INDEX_NONE;
};

USTRUCT()
struct FVCGardenMarcheur
{
	GENERATED_BODY()
	UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> Corps;
	UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> Chien;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Laisse;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> Marche;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> Arret;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> ChienMarche;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> ChienArret;
	TArray<FVector> Pts;               // x, y, attente
	float V = 1.1f, Attente = 0.f, Cap = 0.f, Z = 0.02f;
	int32 Vers = 1, Sens = 1;
	bool bBoucle = true, bArrete = false;
	FVector2D P = FVector2D::ZeroVector;
};

USTRUCT()
struct FVCGardenVehicule
{
	GENERATED_BODY()
	UPROPERTY(Transient) TObjectPtr<AVCQuartierPorteur> Acteur;
	UPROPERTY(Transient) TObjectPtr<UAudioComponent> Son;
	TArray<FVector2D> Pts;
	FVector2D P = FVector2D::ZeroVector;
	float V = 2.f, Z = 0.f, Cap = 0.f;
	int32 Vers = 1;
};

USTRUCT()
struct FVCGardenBete
{
	GENERATED_BODY()
	UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> Corps;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Statique;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> Pose;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> Mouvement;
	TArray<FVector> Pts;
	FVector P = FVector::ZeroVector, P0 = FVector::ZeroVector;
	float T = 0.f, Attente = 0.f;
	int32 Vers = 0;
	bool bFuit = false;
};

UCLASS()
class VCGARDEN_API UVCGardenSousSysteme : public UVCQuartierSousSysteme
{
	GENERATED_BODY()

public:
	UVCGardenSousSysteme();
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override;
	virtual FString Invite() const override { return IVue >= 0 ? FString() : InviteF; }
	/** Scènes animées : la calèche attend pendant une fête ; le bal occupe la chaussée et le trottoir devant les maisons. */
	void Ceder(bool bCaleche, bool bBal);

protected:
	virtual const TCHAR* Cle() const override { return TEXT("garden"); }
	virtual const TCHAR* Carte() const override { return TEXT("L_GardenDistrict"); }
	virtual const TCHAR* Option() const override { return TEXT("VCGarden"); }
	virtual void Preparer(const FJsonObject& O) override;
	virtual void PoserPropre(const FJsonObject& O) override;
	virtual void Fini() override;
	virtual void ACharger(const FJsonObject& O, TFunctionRef<void(const FString&)> Ajoute) override;
	virtual void Vide() override;
	virtual bool PeutSeRetirer(const FVector& Joueur) const override { return Assis < 0; }
	virtual void SeulePosee(const FString& Nom, UStaticMeshComponent* C) override;
	virtual void LampePosee(UPointLightComponent* L, const FJsonObject& Q) override;
	virtual bool PoserVue(const FVCVue& X) override;
	virtual void SuivreVue(const FVCVue& X, float Dt) override;
	virtual FString Notes() const override;

private:
	void PoserPortes(const FJsonObject& O);
	void PoserTram(const FJsonObject& T);
	void PoserVie(const FJsonObject& V);
	void PoserCycliste(AActor* Velo, const FString& Perso);

	void TickHeure(float Dt);
	void TickHeureMonde(float Nuit);
	void TickTram(float Dt);
	void TickPortes(float Dt);
	void TickVie(float Dt);
	void TickSons(float Dt);
	void Actionner();
	void Asseoir(int32 Tram, int32 Siege);
	void Lever();

	UPROPERTY(Transient) TArray<FVCGardenTram> Trams;
	UPROPERTY(Transient) TArray<FVCGardenMarcheur> Marcheurs;
	UPROPERTY(Transient) TArray<FVCGardenVehicule> Vehicules;
	UPROPERTY(Transient) TArray<FVCGardenBete> Ecureuils;
	UPROPERTY(Transient) TArray<FVCGardenBete> Pigeons;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Battants;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Chaises;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Ventilos;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Oiseaux;
	UPROPERTY(Transient) TArray<TObjectPtr<UPointLightComponent>> Lampes;

	struct FLampe { float W = 0.f; bool bInterieur = false; };
	TArray<FLampe> LampesInfo;
	struct FPorte { FVector P; float T = 0.f; bool bOuverte = false; };
	TArray<FPorte> Portes;
	TArray<FBox> Maisons;                                     // plan, m
	TArray<FTransform> ChaisesBase;
	TArray<float> Arrets;
	TArray<FVector> Sieges;                                   // repère de la voiture, m
	double BoutX = 96.0;
	float VitesseTram = 6.f;
	TArray<FVector2D> Transversales;                          // chaussées des rues transversales (x0, x1), m
	int32 ABord = INDEX_NONE, Assis = INDEX_NONE;             // voiture occupée ; siège
	bool bFeteCaleche = false, bFeteBal = false;
	int32 NbF = 0;                                            // essai « tramF » : appuis déjà donnés sur la touche F
};
