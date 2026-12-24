// Sons du Vieux Carré (chantier S1, docs/SONS.md). Tout naît au lancement du jeu d'après Data/sons.json (tools/sons.py) : rien n'est posé dans le niveau.
//  VCSonsSousSysteme.cpp : lecture de la partition, voix, mixage ; VCSonsAcoustique.cpp : occultation, espaces, réverbération ; VCSonsVivant.cpp : foule, événements, pas.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "VCSonsSousSysteme.generated.h"

class UAudioComponent;
class USoundAttenuation;
class USoundSubmix;
class USoundWave;
class UMaterialParameterCollection;
class USkeletalMeshComponent;
class USceneComponent;
class USubmixEffectDynamicsProcessorPreset;
class USubmixEffectReverbPreset;
class UVCSonsEchoPreset;
struct FStreamableHandle;

/** Une voix en cours : boucle (fond, source placée, voiture, musicien) ou son bref. Son parcours jusqu'à l'oreille est recalculé en jeu. */
USTRUCT()
struct FVCVoix
{
	GENERATED_BODY()
	UPROPERTY() TObjectPtr<UAudioComponent> Son = nullptr;
	FName Nom;
	uint8 Famille = 0;                                // 0 ambiance, 1 musique, 2 voix, 3 pas
	float Volume = 0.f, Cible = 0.f;                  // volume courant (fondu) et voulu
	float Hauteur = 1.f, HauteurCible = 1.f, Doppler = 1.f;
	bool bVoulue = false, bExterieur = true, b2D = false, bMobile = false;
	float Portee = 3000.f;
	double Fin = 0.0;                                 // sons brefs : arrêt au plus tard
	TWeakObjectPtr<USceneComponent> Ancre;
	FVector Decalage = FVector::ZeroVector, Vrai = FVector::ZeroVector, Avant = FVector::ZeroVector, Vitesse = FVector::ZeroVector;
	// parcours du son
	FVector Ecart = FVector::ZeroVector;              // du lieu vrai au lieu entendu (coin de rue, porte)
	int32 Noeud = -1;                                 // coin par où le son arrive
	int32 Ferme = -1;                                 // intérieur où se trouve la source
	double ProchainRayon = 0.0;
	float Obstacle = 0.f;                             // part de rayons arrêtés, lissée
	float PerteDb = 0.f, PerteCible = 0.f, Coupure = 20000.f, CoupureCible = 20000.f;
	// sortie de commerce
	bool bSortie = false;
	FVector2D Normale = FVector2D::ZeroVector;
	float Ouverture = 1.f;
	// dernières valeurs envoyées au composant
	float VolumeMis = -1.f, HauteurMise = -1.f, CoupureMise = -1.f;
	FVector PosMise = FVector::ZeroVector;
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
	/** Volume d'une famille (0 à 1) : general, ambiance, musique, voix ou pas. Pour le menu de réglages. */
	UFUNCTION(BlueprintCallable, Category = "VC|Sons") void ReglerVolume(FName Famille, float Volume);
	UFUNCTION(BlueprintPure, Category = "VC|Sons") float VolumeFamille(FName Famille) const;
	/** État des voix en JSON (contrôle en jeu). */
	UFUNCTION(BlueprintCallable, Category = "VC|Sons") FString Bilan() const;

private:
	struct FCouche { FName Son; float Min = 0.f, Max = 1e6f, Gain = 1.f; };
	struct FSonDef { TArray<FString> Fichiers; float Volume = 1.f, Priorite = 5.f; bool bBoucle = false, bAir = true; uint8 Famille = 0; FVector2D Hauteur = FVector2D(1, 1), VolumeDb = FVector2D::ZeroVector; TArray<FCouche> Couches; };
	struct FFond { FName Son; int32 Forme = 0; TArray<FVector2D> Pts; double Rayon = 0, Fondu = 1; FVector2D H = FVector2D(0, 24); float Volume = 1.f; int32 Variante = 0; bool bInterieur = false; };
	struct FSource { FName Son, Famille, SonRare, SonGoutte; FVector Pos; float Portee = 3000.f, Volume = 1.f, Part = 0.f, Ouverture = 1.f; FVector2D H = FVector2D(0, 24); FVector2D Intervalle = FVector2D::ZeroVector, Normale = FVector2D::ZeroVector; int32 Variante = 0, VoixMax = 1; double Prochain = -1, Envol = -100; bool bBoucle = true, bSortie = false; };
	struct FVehicule { TWeakObjectPtr<AActor> Acteur; TWeakObjectPtr<USceneComponent> Corps; FVector Avant = FVector::ZeroVector; double Vitesse = 0; bool bCaleche = false, bVu = false; };
	struct FMusicien { TWeakObjectPtr<AActor> Acteur; TWeakObjectPtr<USkeletalMeshComponent> Mesh; FString Instrument; FName Son; int32 Variante = 0; bool bFanfare = false; };
	struct FUnCoup { double Quand; FName Son; FVector Pos; float Portee, Volume; int32 Variante; };
	struct FEspace { FName Id, Type; TArray<FVector2D> Pts; FBox2D Boite; double Z0 = 0, Z1 = 100, Aire = 0; float Rt60 = 0.5f, Humide = 0.2f, PasseBas = 20000.f, Ouverture = 0.35f; TArray<FVector> Portes; bool bFerme = false; };
	struct FEvenement { FName Id, Espace; TArray<TPair<FName, float>> Sons; FVector2D Point = FVector2D::ZeroVector; double Rayon = -1; TArray<FVector> Plages; FVector2D Intervalle = FVector2D(30, 90), Distance = FVector2D(5, 30); double Hauteur = 1.5; int32 Meteo = 0; TArray<FVector2D> Trajet; double Vitesse = 0, Prochain = -1; };
	struct FBaie { FVector Centre = FVector::ZeroVector; float P = -1.f; bool bBouge = false; };
	struct FPieds { float Bas[2] = { 1000.f, 1000.f }; bool EnLAir[2] = { false, false }; double Dernier = 0.0, Parcouru = 0.0; };
	struct FMarcheur { TWeakObjectPtr<AActor> Acteur; TWeakObjectPtr<USkeletalMeshComponent> Mesh; FName Os[2]; bool bFemme = false; float Allure = 1.f; FPieds Pieds; FName Sol; double SolQuand = -10.0, Vu = -10.0, Parole = -100.0; FVector Avant = FVector::ZeroVector; };
	/** Boucle demandée pendant un passage de la scène ; les plus utiles l'emportent. */
	struct FDemande { FString Cle; FName Son; int32 Variante = 0; float Volume = 1.f; FVector Pos = FVector::ZeroVector; float Portee = 3000.f; USceneComponent* Ancre = nullptr; bool b2D = false, bExterieur = true, bSortie = false; double Depart = -1.0; float Hauteur = 1.f, Ouverture = 1.f, Score = 0.f; FVector2D Normale = FVector2D::ZeroVector; };

	// ---- partition, voix, mixage (VCSonsSousSysteme.cpp)
	bool Charger();
	void Precharger();
	USoundWave* Onde(FName Son, int32 Variante);
	USoundAttenuation* Attenuation(float Portee, bool bAir, bool bLarge);
	int32 NbVariantes(FName Son) const;
	float VolumeDe(FName Son) const;
	/** Gain de la courbe `densite` à l'heure courante. */
	float GainHeure(FName Son) const;
	/** Variante au hasard, jamais deux fois de suite la même. */
	int32 Tirer(FName Son);
	void Veut(FDemande&& D);
	void Resoudre(const FVector& Oreille);
	FVCVoix* Coup(FName Son, int32 Variante, const FVector& Pos, float Portee, float Volume, float Hauteur = 1.f, bool bReserve = false);
	void MajScene(const FVector& Oreille, float Dt);
	void MajCloches(float Avant, float Apres, bool bForce);
	void MajVoix(FVCVoix& V, const FVector& Oreille, float Dt, bool bDebut = false);
	void Coupe();
	double PoidsFond(const FFond& F, const FVector2D& P) const;

	// ---- lieux et parcours du son (VCSonsAcoustique.cpp)
	int32 EspaceEn(const FVector& P, bool bFermesSeuls = false) const;
	void MajEspace(const FVector& Oreille, float Dt);
	void MajEcho(const FVector& Oreille, float Lacet);
	void OuvrirMixage();
	void FermerMixage();
	bool Libre(const FVector& A, const FVector& B, const AActor* Sauf);
	/** Lieu d'où le son sort vraiment : la porte si la source et l'oreille sont de part et d'autre d'un mur d'intérieur. */
	FVector Passage(const FVCVoix& V, const FVector& Oreille, double& Detour, float& Db, float& Hz) const;
	void Sonder(FVCVoix& V, const FVector& Oreille);
	void SonderTour(const FVector& Oreille);

	// ---- foule, événements, pas (VCSonsVivant.cpp)
	void Balayer();
	void FinirBalayage();
	void MajEvenements(const FVector& Oreille);
	void MajVivant(const FVector& Oreille, float Dt);
	void MajPortes(const FVector& Oreille);
	void MajPas(float Dt);
	void MajPasPassants(const FVector& Oreille, float Dt);
	bool Pose(FPieds& P, const USkeletalMeshComponent* M, const FName Os[2], double Sol, double Vitesse, float Dt) const;
	FName SolSous(const FVector& P, const AActor* Sauf) const;

	bool bCharge = false, bEssaye = false, bActif = false, bPret = false;
	float Heure = -1.f, Nuit = -1.f, DepuisScene = 1.f, Montee = 0.f, Attenue = 1.f;
	double Temps = 0.0;                              // temps de jeu depuis le départ : calage de la musique
	double CoutMs = 0.0, CoutMax = 0.0;
	int32 NbRayons = 0, NbPortees = 0;
	TMap<FName, FSonDef> Catalogue;
	TMap<FName, TArray<FVector2D>> Densites;
	TMap<FName, int32> Derniere;
	TArray<FFond> Fonds;
	TArray<FSource> Sources;
	TArray<FEspace> Espaces;
	TArray<FEvenement> Evenements;
	TArray<FVector2D> Noeuds;                        // carrefours : le son tourne les coins en passant par eux
	TMap<int32, TPair<double, bool>> NoeudsVus;
	TArray<TPair<FString, FName>> Sols;              // préfixe de matériau -> jeu de pas, les plus longs d'abord
	TMap<FString, FName> InstrumentSolo, InstrumentFanfare;
	TArray<FUnCoup> Files;
	TArray<FDemande> Demandes;
	TArray<FVehicule> Vehicules;
	TArray<FMusicien> Musiciens;
	TArray<FMarcheur> Marcheurs;
	TArray<int32> MarcheursProches;
	TArray<TPair<FVector, int32>> Terrasses, Groupes;
	TSet<TWeakObjectPtr<AActor>> Connus;
	TMap<TWeakObjectPtr<const UClass>, uint8> Genres;     // 1 voiture, 2 figurant, 3 passant, 0 autre
	TArray<TWeakObjectPtr<AActor>> Assis, Causeurs;
	int32 BalaiNiveau = 0, BalaiRang = 0;
	double ProchainBalai = 0.0, DernierApplaudissement = -100.0, DernierChorus = 0.0, DernierEnvol = -100.0;
	bool bNouveauxMusiciens = false;

	// lieu courant
	int32 Lieu = -1, LieuFerme = -1, CoteReverb = 0;
	float Dedans = 0.f, Porte = 0.f, PasseBasDedans = 700.f, HumideCourant = 0.f, Rt60Courant = -1.f;
	float Niveau[2] = { 0.f, 0.f };
	double FacadeM[4] = { -1, -1, -1, -1 };
	int32 RayonFacade = 0;
	double ProchainEcho = 0.0;

	// accroches
	TMap<FString, bool> Parlent;
	TMap<int32, FBaie> Baies;
	double ProchainVisage = 0.0, ProchainAnimaux = 0.0, ProchainePorte = 0.0, DerniereParole = -100.0;
	int32 PigeonsEnVol = 0;
	TMap<int32, int32> EtatsBetes;
	bool bDialogue = false;

	// pas de Camille
	FPieds PiedsCamille;
	FName DernierSol;

	TSharedPtr<FStreamableHandle> Chargement;
	double DebutChargement = 0.0;

	UPROPERTY() TMap<FString, FVCVoix> Voix;
	UPROPERTY() TArray<FVCVoix> Coups;
	UPROPERTY() TMap<FString, TObjectPtr<USoundWave>> Ondes;
	UPROPERTY() TMap<int32, TObjectPtr<USoundAttenuation>> Attenuations;
	UPROPERTY() TObjectPtr<UMaterialParameterCollection> Parametres = nullptr;
	UPROPERTY() TObjectPtr<USoundSubmix> MixReverb[2];
	UPROPERTY() TObjectPtr<USoundSubmix> MixEcho = nullptr;
	UPROPERTY() TObjectPtr<USubmixEffectReverbPreset> Reverb[2];
	UPROPERTY() TObjectPtr<UVCSonsEchoPreset> Echo = nullptr;
	UPROPERTY() TObjectPtr<USubmixEffectDynamicsProcessorPreset> Limiteur = nullptr;
	int32 CasqueCourant = 0;
};
