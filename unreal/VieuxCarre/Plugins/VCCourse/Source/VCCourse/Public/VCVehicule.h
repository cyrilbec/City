// Véhicule conduit, réutilisable : une voiture de la ville (maillage fixe, roues comprises), une conduite « arcade » (modèle bicyclette, adhérence
// latérale, frein à main), l'assiette prise sur le sol, les heurts contre le décor (glissement) et contre les disques mobiles (jamais traversés),
// phares, feux, moteur et roulement.
// Pourquoi pas ChaosVehicles : les voitures de la ville n'ont ni squelette ni roues séparées, et les modèles du gabarit TP_VehicleAdv du moteur
// sont une voiture de sport et un tout-terrain modernes. Le modèle d'ici est aussi le même à chaque essai.
#pragma once

#include "CoreMinimal.h"
#include "Dom/JsonObject.h"
#include "VCObstacles.h"

class AActor;
class UAudioComponent;
class UPointLightComponent;
class UWorld;

struct FVCCommandes
{
	float Gaz = 0.f;          // -1 (frein, puis marche arrière) à 1
	float Volant = 0.f;       // -1 (gauche) à 1
	bool bFrein = false;      // frein à main
};

struct FVCChoc
{
	enum EGenre : uint8 { Decor, Pieton, Vehicule } Genre = Decor;
	float Vitesse = 0.f;      // cm/s de rapprochement perdus
	FVector Ou = FVector::ZeroVector;
};

class VCCOURSE_API FVCVehicule
{
public:
	~FVCVehicule() { Detruire(); }

	/** Def : « mesh », « teinte » [r, g, b], « phares », « lacet » (avant du maillage, -90 : +y). bJoueur : sons à plat, sinon dans l'espace. */
	bool Creer(UWorld* W, const TSharedPtr<FJsonObject>& Def, const FString& MeshDefaut, const FVector& Lieu, float CapDeg, bool bJoueur);
	void Detruire();
	bool Existe() const { return Acteur.IsValid(); }

	/** Conduite d'après les commandes. Ignore : ce que les balayages contre le décor ne doivent pas voir. */
	void Conduire(float Dt, const FVCCommandes& C, const TArray<FVCDisque>& Disques, const FCollisionQueryParams& Ignore, TArray<FVCChoc>& Chocs);
	/** Pose imposée (adversaire qui suit son chemin) ; la vitesse et l'assiette en sont déduites. */
	void Imposer(float Dt, const FVector2D& Ou, float CapDeg);
	/** Replace à l'arrêt. */
	void Placer(const FVector& Lieu, float CapDeg);
	/** Met l'assiette sur le sol, pose l'acteur, règle moteur, roulement et feux. */
	void Poser(float Dt, float Gaz, const FCollisionQueryParams& Ignore);
	/** Les disques qui couvrent la caisse (pour les autres véhicules). */
	void Disques(TArray<FVCDisque>& Out, FVCDisque::EGenre Genre) const;
	/** La caisse, posée là avec ce cap, touche-t-elle le décor ? */
	bool Encombre(const FVector2D& Ou, float CapDeg, const FCollisionQueryParams& Ignore) const;

	FVector Position() const { return P; }                    // au sol, au milieu
	float Cap() const { return Lacet; }
	FVector Avant() const { return FRotator(0.f, Lacet, 0.f).Vector(); }
	FVector2D Vitesse2D() const { return V; }
	float Allure() const { return float(V.X * Avant().X + V.Y * Avant().Y); }        // cm/s, négative en marche arrière
	float DemiLongueur() const { return DemiLong; }
	float DemiLargeur() const { return DemiLarge; }
	float Secousse() const { return Bosse; }                  // 0..1, à-coup de bordure ou de pavé
	float Braquage() const { return Roue; }

	static constexpr float VMax = 2100.f;                     // cm/s (76 km/h : beaucoup dans le Vieux Carré)

private:
	TWeakObjectPtr<UWorld> Monde;
	TWeakObjectPtr<AActor> Acteur;
	TWeakObjectPtr<UAudioComponent> Moteur, Roulement;
	TArray<TWeakObjectPtr<UPointLightComponent>> Feux;
	FVector P = FVector::ZeroVector;
	FVector2D V = FVector2D::ZeroVector, VPrec = FVector2D::ZeroVector;
	float Lacet = 0.f, Roue = 0.f, Tangage = 0.f, Roulis = 0.f, Gite = 0.f, Plonge = 0.f, Bosse = 0.f;
	float DemiLong = 260.f, DemiLarge = 100.f;
	bool bFreine = false;
	TArray<float> Decalages() const;
};
