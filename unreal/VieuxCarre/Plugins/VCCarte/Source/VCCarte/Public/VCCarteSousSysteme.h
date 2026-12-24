// Carte du joueur (chantier M41, docs/UNREAL.md « Carte et boussole ») :
//  - touche M (ou « Vue » à la manette) : carte ancienne plein écran, jeu en pause ; M ou Échap la referme ;
//  - en jeu : boussole discrète (points cardinaux, lieux proches, repère et distance) et nom du quartier ou du lieu en y entrant ;
//  - données et dessins : Data/carte/ (tools/carte.py) ; découvertes et repères : Saved/VCCarte.json ;
//  - variables : vc.carte.boussole, vc.carte.noms (menu de réglages, rubrique Jeu) ;
//  - essai automatique : -VCCarteEssai=<dossier> (lit <dossier>/scenario.txt, écrit les captures et journal.txt, puis quitte).
#pragma once

#include "CoreMinimal.h"
#include "Containers/Ticker.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "VCCarteSousSysteme.generated.h"

class APlayerController;
class SWidget;
class AVCCarteTouches;
struct FVCCarte;

UCLASS()
class VCCARTE_API UVCCarteSousSysteme : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

	/** Ouvre ou ferme la carte. */
	void Basculer();
	void Fermer();
	bool EstOuverte() const { return bOuverte; }

	// ---- lus par le dessin
	/** Carte du niveau où l'on est (0 ville, 1 bayou, 2 Garden District ; -1 ailleurs). */
	int32 CarteCourante() const { return Courante; }
	/** Charge au besoin la carte n (données et images). */
	FVCCarte* Carte(int32 n);
	/** Position (mètres du plan) et caps (degrés depuis le nord, sens horaire) du joueur et de la caméra. */
	bool Joueur(FVector2D& P, float& CapCorps, float& CapVue) const;
	bool Connu(const FString& Id) const { return Decouverts.Contains(Id); }
	bool Repere(int32 n, FVector2D& P) const;
	void PoserRepere(int32 n, const FVector2D& P);
	void OterRepere(int32 n);
	bool Homme() const;
	/** Objectif de l'histoire (greffon VCHistoire) : montré sur la boussole et sur la carte du niveau Carte ; non enregistré. */
	void Objectif(int32 Carte_, const FVector2D& P, const FString& Nom_) { CarteObjectif = Carte_; PObjectif = P; NomObjectif = Nom_; }
	void SansObjectif() { CarteObjectif = -1; }
	/** Histoires qui attendent d'être découvertes : petits losanges sur la carte de leur niveau. */
	void Marqueurs(const TArray<FVector2D>& P, int32 Carte_) { PMarqueurs = P; CarteMarqueurs = Carte_; }
	const TArray<FVector2D>& MarqueursDe(int32 n) const { static const TArray<FVector2D> Vide; return n == CarteMarqueurs ? PMarqueurs : Vide; }
	bool ObjectifSur(int32 n, FVector2D& P, FString& Nom_) const { P = PObjectif; Nom_ = NomObjectif; return CarteObjectif == n; }
	/** 0 à 1 : affichage de la boussole et du nom du lieu. */
	float AlphaBoussole() const { return ABoussole; }
	float AlphaNom() const;
	const FString& NomLieu() const { return Nom; }
	const FString& SousNom() const { return Sous; }

private:
	bool Tick(float Dt);
	void Installer(class UWorld* W);
	void SuivreLieu(float Dt);
	void Annoncer(const FString& A, const FString& B);
	void Lire();
	void Ecrire() const;
	void Essai(float Dt);
	APlayerController* Controleur() const;

	TSharedPtr<FVCCarte> Cartes[3];
	TSharedPtr<SWidget> Ecran;
	TSharedPtr<SWidget> Boussole;
	TWeakObjectPtr<AVCCarteTouches> Touches;
	TWeakObjectPtr<UWorld> Monde;
	FTSTicker::FDelegateHandle Ticker;
	TSet<FString> Decouverts;
	TMap<int32, FVector2D> Reperes;
	int32 Courante = -1;
	int32 CarteObjectif = -1;
	FVector2D PObjectif = FVector2D::ZeroVector;
	FString NomObjectif;
	TArray<FVector2D> PMarqueurs;
	int32 CarteMarqueurs = -1;
	bool bOuverte = false;
	bool bPause = false;
	float ABoussole = 0.f;
	double Depuis = 0.0;

	// nom du lieu affiché en y entrant
	FString Nom, Sous, Candidat, Present;
	TMap<FString, double> Annonces;
	TSet<FString> Visites;
	float TNom = 100.f, TCandidat = 0.f, TSuivi = 0.f;
	bool bDecouverte = false;          // l'annonce d'un lieu découvert reste à l'écran jusqu'au bout

	// essai
	FString Dossier;
	TArray<FString> Scenario;
	FString Journal;
	int32 Etape = 0;
	double Prochain = 0.0;
};
