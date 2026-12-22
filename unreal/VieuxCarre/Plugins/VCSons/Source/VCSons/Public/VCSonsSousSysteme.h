// Sons du Vieux Carré (chantier S1, docs/SONS.md). Tout naît au lancement du jeu d'après Data/sons.json (tools/sons.py) : rien n'est posé dans le niveau.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCSonsSousSysteme.generated.h"

class UAudioComponent;
class USoundAttenuation;
class USoundWave;
class UReverbEffect;
class UMaterialParameterCollection;
class USkeletalMeshComponent;
class USceneComponent;

/** Une boucle en cours (fond, source placée, voiture, musicien). */
USTRUCT()
struct FVCVoix
{
	GENERATED_BODY()
	UPROPERTY() TObjectPtr<UAudioComponent> Son = nullptr;
	float Volume = 0.f;        // volume courant (fondu)
	float Cible = 0.f;
	float Hauteur = 1.f;
	bool Voulue = false;
	bool bExterieur = true;
};

UCLASS()
class VCSONS_API UVCSonsSousSysteme : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Deinitialize() override;
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UVCSonsSousSysteme, STATGROUP_Tickables); }

	/** Heure du jeu (0..24) pour l'horloge du prototype ; les fonds, les cloches et les sources la suivent. */
	UFUNCTION(BlueprintCallable, Category = "VC|Sons") void ReglerHeure(float Heures);
	UFUNCTION(BlueprintCallable, Category = "VC|Sons") float HeureCourante() const { return Heure; }
	/** Sonne le carillon et l'heure maintenant (essai). */
	UFUNCTION(BlueprintCallable, Category = "VC|Sons") void SonnerCloches();
	/** État des voix en JSON (contrôle en jeu). */
	UFUNCTION(BlueprintCallable, Category = "VC|Sons") FString Bilan() const;

private:
	struct FSonDef { TArray<FString> Fichiers; float Volume = 1.f; };
	struct FFond { FName Son; int32 Forme = 0; TArray<FVector2D> Pts; double Rayon = 0, Fondu = 1; FVector2D H = FVector2D(0, 24); float Volume = 1.f; int32 Variante = 0; bool bInterieur = false; };
	struct FSource { FName Son, Famille, SonRare, SonGoutte; FVector Pos; float Portee = 3000.f, Volume = 1.f, Part = 0.f; FVector2D H = FVector2D(0, 24); FVector2D Intervalle = FVector2D::ZeroVector; int32 Variante = 0, VoixMax = 1; double Prochain = -1, Envol = -100; bool bBoucle = true; };
	struct FVehicule { TWeakObjectPtr<AActor> Acteur; TWeakObjectPtr<USceneComponent> Corps; FVector Avant = FVector::ZeroVector; double Vitesse = 0; bool bCaleche = false, bVu = false; };
	struct FMusicien { TWeakObjectPtr<AActor> Acteur; TWeakObjectPtr<USkeletalMeshComponent> Mesh; FString Instrument; FName Son; int32 Variante = 0; bool bFanfare = false; };
	struct FUnCoup { double Quand; FName Son; FVector Pos; float Portee, Volume; int32 Variante; };

	bool Charger();
	USoundWave* Onde(FName Son, int32 Variante, bool bBoucle);
	USoundAttenuation* Attenuation(float Portee);
	int32 NbVariantes(FName Son) const;
	float VolumeDe(FName Son) const;
	/** Demande une boucle ; la crée au besoin. Ancre : composant suivi (sinon Pos) ; Deux2D : fond non spatialisé. */
	FVCVoix* Veut(const FString& Cle, FName Son, int32 Variante, float Volume, const FVector& Pos, float Portee, USceneComponent* Ancre, bool b2D, double Depart = -1.0);
	void Coup(FName Son, int32 Variante, const FVector& Pos, float Portee, float Volume, float Hauteur = 1.f);
	void Balayer();
	void MajScene(const FVector& Oreille, float Dt);
	void MajCloches(float Avant, float Apres, bool bForce);
	void MajPas(float Dt);
	void MajReverb(const FVector2D& P);
	void Coupe();
	double PoidsFond(const FFond& F, const FVector2D& P) const;

	bool bCharge = false, bEssaye = false, bActif = false;
	float Heure = -1.f, Nuit = -1.f, DepuisScene = 1.f, DepuisBalayage = 10.f, PoidsNef = 0.f;
	double Temps = 0.0;                              // temps de jeu depuis le départ : calage de la musique
	TMap<FName, FSonDef> Catalogue;
	TArray<FFond> Fonds;
	TArray<FSource> Sources;
	TArray<TPair<FName, FFond>> ZonesAcoustiques;
	TArray<TPair<FString, FName>> Sols;              // préfixe de matériau -> jeu de pas, les plus longs d'abord
	TMap<FString, FName> InstrumentSolo, InstrumentFanfare;
	TArray<FUnCoup> Files;
	TArray<FVehicule> Vehicules;
	TArray<FMusicien> Musiciens;
	TArray<TPair<FVector, int32>> Terrasses, Groupes;
	TSet<TWeakObjectPtr<AActor>> Connus;
	TMap<const UClass*, uint8> Genres;               // 1 voiture, 2 figurant, 0 autre
	TArray<TWeakObjectPtr<AActor>> Assis, Causeurs;
	double DernierApplaudissement = 0.0;

	// pas de Camille
	float PiedBas[2] = { 1000.f, 1000.f };
	bool PiedEnLAir[2] = { false, false };
	double DernierPas = 0.0, Parcouru = 0.0;
	FName DernierSol;
	FName ReverbEnCours;

	UPROPERTY() TMap<FString, FVCVoix> Voix;
	UPROPERTY() TMap<FString, TObjectPtr<USoundWave>> Ondes;
	UPROPERTY() TMap<int32, TObjectPtr<USoundAttenuation>> Attenuations;
	UPROPERTY() TMap<FName, TObjectPtr<UReverbEffect>> Reverbs;
	UPROPERTY() TArray<TObjectPtr<UAudioComponent>> Coups;
	UPROPERTY() TObjectPtr<UMaterialParameterCollection> Parametres = nullptr;
};
