// Menu principal au démarrage, menu de pause (Échap), voile de fin de chargement et changements de lieu. Voir docs/UNREAL.md, « Menu principal et chargement ».
// Inactif en mesure (-VCPerf=), avec -VCSansMenu, dans l'éditeur et pour les scripts (-ExecutePythonScript).
// Essai automatique : -VCMenuEssai=<dossier> joue le menu, enregistre des captures et ferme le jeu.
#pragma once

#include "CoreMinimal.h"
#include "Containers/Ticker.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "VCMenuSousSysteme.generated.h"

class ACameraActor;
class ACharacter;
class APlayerController;
class SVCChargement;
class SVCMenu;

UCLASS()
class VCMENU_API UVCMenuSousSysteme : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	enum class EEtat : uint8 { Attente, Voile, Menu, Depart, Trajet, Jeu, Pause, Ouverture };
	enum EEntree : int32 { Commencer, Histoires, Lieu, Moment, Temps, Reglages, Commandes, Quitter, NombreEntrees };

	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

	/** Posé par le greffon VCHistoires : ouvre le carnet des histoires (une fois en jeu). */
	static TFunction<void(UGameInstance*)>& SurHistoires();

	// ---- lus par le dessin
	bool EnPause() const { return Etat == EEtat::Pause; }
	int32 GetChoix() const { return Choix; }
	bool PageCommandes() const { return bCommandes; }
	FString Titre(int32 Entree) const;
	FString Valeur(int32 Entree) const;
	FString Aide(int32 Entree) const;
	/** Noir du fondu entre deux plans, de 0 à 1. */
	float GetNoir() const { return Noir; }
	float GetOpacite() const { return Opacite; }

	// ---- gestes
	void Choisir(int32 Entree);
	void Changer(int32 Delta);
	void Valider();
	void Retour();
	void Echap();

	/** Une histoire finie sur la mort du personnage : on revient à l'écran du menu principal. */
	/** Depuis le jeu : partir pour le lieu d'indice donné (le même trajet que le menu). Faux si le menu ne peut pas s'en charger. L_RouteFleuve. */
	bool Voyager(int32 IndexDuLieu);
	/** Voyager par le nom du lieu : les indices changent quand la liste s'allonge. */
	bool VoyagerLieu(const FString& Nom);
	/** Comme Voyager, vers un point qui n'est pas dans la liste (carte : 0 la ville, 1 le bayou, 2 le Garden, 3 la route du fleuve, 4 la montagne). */
	bool VoyagerVers(const TCHAR* Nom, int32 IndexCarte, const FVector& P, float Cap);
	/** En jeu, menu fermé et prêt à repartir. */
	bool Jouable() const;
	/** Le menu (principal ou pause) est à l'écran, ou un trajet est en cours. */
	bool AuMenu() const { return Etat != EEtat::Jeu; }
	void RetourMenu();                  // depuis le bayou ou le Garden : on revient d'abord en ville

private:
	bool Tick(float Dt);
	void SurCarte(UWorld* W);
	bool Pret(UWorld* W, float Dt);
	void OuvrirMenu(bool bPause);
	void FermerMenu();
	void Partir();
	void MontrerVoile();
	void OterVoile();
	void Camera(float Dt);
	void Montrer(ACharacter* C, bool bOui) const;
	bool EstNuit() const;
	void BasculerNuit();
	class UVCMeteoSousSysteme* Meteo() const;
	void Essai();
	APlayerController* Controleur() const;

	EEtat Etat = EEtat::Attente;
	int32 Choix = 0;
	int32 IndexLieu = 0;
	bool bLibre = false;                // trajet vers un point de VoyagerVers
	FString NomLibre;
	FVector PLibre = FVector::ZeroVector;
	float CapLibre = 0.f;
	int32 CarteLibre = 0;
	bool bCommandes = false;
	bool bPuisHistoires = false;
	bool bQuitter = false;
	bool bReglagesOuverts = false;
	float Noir = 0.f;
	bool bAutreCarte = false;          // entre la ville et le bayou
	float Opacite = 0.f;
	double Depuis = 0.0;
	double PretDepuis = 0.0;
	double SaccadeA = 0.0;
	double Relacher = 0.0;
	int32 Plan = 0;
	double DebutPlan = 0.0;
	int32 EtapeEssai = 0;
	double ProchainEssai = 0.0;
	FString DossierEssai;
	FTSTicker::FDelegateHandle Ticker;
	FDelegateHandle Carte;
	TWeakObjectPtr<ACameraActor> Vue;
	TSharedPtr<SVCMenu> Menu;
	TSharedPtr<SVCChargement> Voile;
};
