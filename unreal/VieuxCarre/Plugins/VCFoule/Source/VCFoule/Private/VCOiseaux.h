// Pigeons et groupes d'oiseaux en vol (docs/UNREAL.md, « Oiseaux »). Remplace, quand vc.oiseaux vaut 1, la conduite de TickPigeons (ligne droite en 5 s) et
// les cercles du matériau M_OiseauVol : chaque pigeon va d'un lieu libre à un autre par un trajet vérifié hors jeu contre la ville (Data/oiseaux.json,
// vols_oiseaux.py) ; ici, on évite ce qui bouge (Camille, passants, voitures) et on contrôle les trajets proches par des balayages asynchrones.
#pragma once

#include "CoreMinimal.h"
#include "VCVolOiseau.h"
#include "WorldCollision.h"

class UInstancedStaticMeshComponent;
class UPrimitiveComponent;

struct FVCOiseauxAgent
{
	FVector2D Pos = FVector2D::ZeroVector, Vit = FVector2D::ZeroVector;
	double Rayon = 30.0, Haut = 185.0;
	bool bCamille = false, bVoiture = false;
};

class FVCOiseaux
{
public:
	/** vc.oiseaux 1 et données lues. */
	bool Actif();
	bool Connait(const AActor* A) const { return Connus.Contains(A); }
	void Adopte(AActor* A, USceneComponent* Sol, USceneComponent* Vol, const FVector& Origine);
	/** Après un recensement : acteurs déchargés, groupes en vol d'origine à masquer. */
	void Recense(UWorld* W);
	/** vc.oiseaux 0 : rend les pigeons à TickPigeons et montre à nouveau les groupes d'origine. */
	void Rend(UWorld* W);
	void Tick(UWorld* W, double Dt, const FVector& Oeil, const FVector& Regarde, double CosChamp, const TArray<FVCOiseauxAgent>& Agents, FDoubleProperty* PEtat);
	FString Bilan() const;

private:
	struct FLieu { FVector P; double Rayon = 0.0; bool bPerche = false; int32 Qui = INDEX_NONE; TArray<int32> Liens; };
	struct FLien { int32 A = 0, B = 0; double Fleche = 0.0, Haut = 0.0, Rampe = 1.0; uint8 Etat = 0; };        // Etat : 0 pas contrôlé en jeu, 1 en cours, 2 libre, 3 encombré
	struct FPigeonVivant
	{
		TWeakObjectPtr<AActor> A;
		TWeakObjectPtr<USceneComponent> Sol, Vol;
		int32 Lieu = INDEX_NONE, Vers = INDEX_NONE, Lien = INDEX_NONE;
		FVector P = FVector::ZeroVector, Cible = FVector::ZeroVector, Decal = FVector::ZeroVector;
		double Yaw = 0.0, Tangage = 0.0, Roulis = 0.0, V = 0.0, S = 0.0, S0 = 0.0, Fin = 0.0, Depart = 0.0, Attente = 0.0, Butee = 1e12, Envie = 0.0, TPrec = -1.0, Course = 0.0;
		double Refus = 0.0;                                         // pas de nouvelle recherche d'envol avant cette heure (la dernière n'a rien trouvé)
		double Guet = 0.0, Recul = 0.0;                             // prochain examen des gens sur son passage ; vitesse à reculons sur sa courbe
		bool bRecule = false;
		bool bAller = false;                                        // la place d'arrivée est occupée : va à mi-chemin, puis s'y pose si elle se libère, sinon revient
		bool bProche = false;                                       // dans Proches : suivi de près
		double Pas = 0.0, Aile = 0.0, Ampl = 1.0, FinPlane = 0.0, FinBat = 0.0, Graine = 0.0, Picore = 0.0, Marche = 0.0;
		FVector2D Menace = FVector2D::ZeroVector;
		int32 Etat = 0;                                             // 0 posé, 1 marche, 2 vole
		double Code = 0.0;                                          // variable Etat du BP_Pigeon : 0 guette, 0,1 picore, 0,2 marche ; 1 envol, 2 battu, 3 plané, 4 freinage (lu par VCAnimaux)
		int32 Echecs = 0;                                           // refus de suite : le délai avant le prochain essai double
		int32 Montre = -1;
		float Donnees[4] = { -1.f, -1.f, -1.f, -1.f };              // dernières valeurs données au matériau
		TSharedPtr<FVCTrajet> Tr;
	};
	struct FControle { int32 Lien = INDEX_NONE; TArray<FTraceHandle, TInlineAllocator<8>> H; };

	bool Charge();
	int32 Prend(const FVector& Origine) const;
	void Sol(FPigeonVivant& D, int32 i, double Dt, const TArray<FVCOiseauxAgent>& Pres);
	void Vole(FPigeonVivant& D, int32 i, double Dt, const TArray<FVCOiseauxAgent>& Pres);
	void Guette(FPigeonVivant& D, const TArray<FVCOiseauxAgent>& Pres);
	void DemiTour(FPigeonVivant& D, int32 i);
	bool Envole(FPigeonVivant& D, int32 i, const FVector2D& Menace, bool bMenace, const TArray<FVCOiseauxAgent>& Pres);
	bool Suit(FPigeonVivant& D, int32 i, const FVector2D& Oeil, const FVector2D& Reg, double CosChamp, const TArray<FVCOiseauxAgent>& Agents, FDoubleProperty* PEtat);
	void Reloge(const FVector2D& Oeil, const FVector2D& Reg, double CosChamp);
	void Range(const TArray<FVCOiseauxAgent>& Agents, const FVector2D& Oeil);
	int32 Issues(int32 Lieu) const;
	void Ecarte(FPigeonVivant& D, const FVector2D& Menace);
	void Pose(FPigeonVivant& D, FDoubleProperty* PEtat);
	void Controle(UWorld* W, const FVector& Camille);
	void Groupes(UWorld* W, double Dt, const FVector2D& Oeil, const FVector2D& Reg, double CosChamp);
	void CreeGroupes(UWorld* W);

	bool bLu = false, bBon = false;
	FVCReglesVol Rp, Rm;
	TArray<FLieu> Lieux;
	TArray<FLien> Liens;
	TArray<FVCBoucle> Boucles;
	TArray<double> AbsBoucle;
	struct FRepere { FVector P, T; double Pente = 0.0, Lacet = 0.0, Roulis = 0.0; };
	TArray<TArray<FRepere>> Reperes;                                // chaque boucle, calculée une fois pour toutes
	struct FAile { double Phase = 0.0, Ampl = 0.0, Horloge = 0.0; };
	TArray<TArray<FAile>> Ailes;
	double DtGroupes[2] = { 0.0, 0.0 };
	TMap<FIntPoint, TArray<int32>> Origines;                        // case de 2 m -> indices de Depuis
	struct FOrigine { FVector2D P; int32 Lieu; };
	TArray<FOrigine> Depuis;
	TArray<FPigeonVivant> Oiseaux;
	TArray<int32> Vides;                                            // places du tableau Oiseaux à reprendre (acteurs déchargés)
	TSet<TWeakObjectPtr<const AActor>> Connus;
	TArray<FVCOiseauxAgent> Pres;
	TArray<int32> Proches;                                          // ceux qu'on suit de près ; les autres sont passés en revue par seizièmes
	static constexpr int32 COTE = 14;                               // les gens autour de la caméra, rangés par cases de 8 m
	TArray<int32> Debuts, Ranges;
	FVector2D Coin = FVector2D::ZeroVector;
	FVector2D OeilPrec = FVector2D::ZeroVector;
	int32 Curseur = 0, CurseurReloge = 0, Essais = 0;
	TArray<FControle> Controles;
	TWeakObjectPtr<AActor> Hote;
	TWeakObjectPtr<UInstancedStaticMeshComponent> Copies[4];
	TArray<TWeakObjectPtr<UInstancedStaticMeshComponent>> Masques;
	TArray<FTransform> Poses[4];
	double T = 0.0;
	uint64 Image = 0;
	int32 EnVol = 0;
	FRandomStream Hasard{ 1911 };
	// mesures
	double VMax = 0.0, AMax = 0.0, MsMoy = 0.0, MsMax = 0.0, MsGroupes = 0.0, SepMin = 1e9;
	int64 NbVols = 0, NbAttentes = 0, NbDemiTours = 0, NbEcarts = 0, NbSansIssue = 0, NbContacts = 0, NbLiensLibres = 0, NbLiensEncombres = 0;
	int64 NbPrises = 0, NbGenes = 0, NbAllers = 0, NbReloges = 0, NbSousPieds = 0, NbContactsEnvol = 0, NbContactsArret = 0, NbPics = 0;
};
