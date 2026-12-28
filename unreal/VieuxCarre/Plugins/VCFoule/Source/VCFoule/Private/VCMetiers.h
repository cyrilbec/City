// Métiers de la rue (chantier M7, voir docs/UNREAL.md, « Quartier vivant (chantier M7) », « Serveurs, livreurs, balayeurs »).
//
// Les personnages sont des BP_Figurant posés par unreal/scripts/foule.py (étiquettes vc_metier=<genre>, vc_metier_id=<n>) ; leurs lieux et
// leurs trajets, déjà contrôlés contre les objets solides (unreal/scripts/metiers.py), sont dans Data/metiers.json. Ici, sans Blueprint ni
// navigation : chacun suit une suite d'étapes (marcher sur un trajet, se tourner, s'arrêter, servir, livrer, balayer), le corps est posé à chaque
// image sur son trajet, le clip (marche, marche lente, repos, parole) change avec un fondu, et la pose finale est retouchée
// (OnBoneTransformsFinalized) : buste penché, bras amenés par une IK à deux os sur les objets tenus (plateau, verre, poignées du diable ou du
// chariot, manche du balai), mains orientées. Les objets (maillages de /Game/Passants/Accessoires, modelés par tools/export_accessoires.py) sont
// des composants de l'acteur placés dans le monde : tenus, ils suivent le corps ; posés (verre sur la table, diable debout, chariot lâché), ils restent.
//  - serveur : de la porte à une table occupée, se tourne vers elle, se penche, pose un verre du plateau sur la table (ou le reprend), se redresse,
//    revient à la porte, attend ; plateau à plat sur la main gauche ;
//  - livreur : pousse son diable chargé (incliné à 45 degrés) du flanc du véhicule à la porte, le redresse, la pile de cartons entre par la porte,
//    bascule le diable, se retourne sous la poignée, le ramène en le tirant (il suit la main comme une remorque), se retourne, recharge ;
//  - balayeur : pousse son chariot le long du caniveau, prend le balai, revient en arrière, balaie vers le chariot par poussées (brosse au sol en
//    avant, relevée au retour) en avançant, range le balai, repousse le chariot.
// Devant le joueur : le serveur s'écarte dans la place libre de son trajet (marges de metiers.py) ; (lot 2) s'il n'y en a pas assez pour
// 110 cm, il prend tout ce qu'il y a si cela laisse 80 cm entre les axes, sinon il recule (marche à l'envers) jusqu'à une place assez large à
// moins de 2,2 m derrière lui et y attend sur le côté ; sinon il s'arrête, et recule d'un pas (60 cm au plus) si elle avance encore sur lui.
// Le livreur et le balayeur s'arrêtent et attendent qu'elle passe. Les autres marcheurs voient les métiers (corps, diable, chariot) dans la sonde de M4.
#pragma once

#include "CoreMinimal.h"
#include "Math/RandomStream.h"
#include "UObject/StrongObjectPtr.h"

class AActor;
class UWorld;
class USkeletalMeshComponent;
class UStaticMeshComponent;
class UStaticMesh;
class UAnimSequenceBase;

struct FVCMetierEntite
{
	FVector2D Pos;
	FVector2D Vit;
	float Rayon;
};

class FVCMetiers
{
public:
	~FVCMetiers();
	/** Acteurs portant vc_metier_id= (recensement du sous-système, toutes les secondes). */
	void Recense(UWorld* W, const TArray<AActor*>& Acteurs);
	/** Personnes à éviter (marcheurs, figurants) : position, vitesse (cm, cm/s). */
	void Tick(UWorld* W, float Dt, const TArray<FVCMetierEntite>& Personnes);
	/** Corps et objets des métiers, pour la sonde des marcheurs. */
	void Entites(TArray<FVCMetierEntite>& Out) const;
	FString Etat() const;
	void RemiseAZero();
	/** Commande d'essai : "etape=<nom>" (saute à l'étape), "table=<k>" (serveur : prochaine table), "pause=<s>". */
	bool Commande(int32 Id, const FString& C);
	bool EstMetier(const AActor* A) const;

private:
	enum class EGenre : uint8 { Serveur, Livreur, Balayeur };
	struct FObjet
	{
		TWeakObjectPtr<UStaticMeshComponent> C;
		FTransform Monde = FTransform::Identity;
		bool bVisible = true;
	};
	struct FTrajet
	{
		TArray<FVector> P;          // cm
		TArray<double> S;           // abscisses cumulées
		TArray<FVector2D> Marges;   // cm (gauche, droite), serveurs
		bool bBoucle = false;
		double Long() const { return S.Num() ? S.Last() : 0.0; }
		void Fin();
		FVector Au(double D, FVector2D* Dir = nullptr, FVector2D* Marge = nullptr) const;
	};
	struct FTable { FTrajet Chemin; FVector Table, Verre; float Lacet = 0.f; int32 VerrePose = -1; };
	struct FOuvrier
	{
		int32 Id = -1;
		EGenre Genre = EGenre::Serveur;
		FString Nom;
		bool bFemme = false;
		float Echelle = 1.f;
		double VMarche = 110.0, VLente = 70.0;      // cm/s des clips (échelle comprise)
		TWeakObjectPtr<AActor> Acteur;
		TWeakObjectPtr<USkeletalMeshComponent> Mesh;
		FDelegateHandle H;
		bool bPret = false;
		// clips
		UAnimSequenceBase* AMarche = nullptr, *ALente = nullptr, *ARepos = nullptr, *AParle = nullptr, *AActuel = nullptr;
		// données
		TArray<FTable> Tables;                      // serveur
		FVector Porte = FVector::ZeroVector;
		float LacetPorte = 0.f;
		FTrajet Chemin;                             // livreur : véhicule -> porte ; balayeur : boucle
		FVector Seuil = FVector::ZeroVector, Chargement = FVector::ZeroVector;
		// état
		FName Etape;
		double T = 0.0, Duree = 0.0;
		int32 Table = 0, Sens = 1;
		double S = 0.0, SCible = 0.0, Vitesse = 0.0;
		double Ecart = 0.0, Retenue = 0.0, Bloque = 0.0;
		// (lot 2) serveur devant le joueur : 1 recule jusqu'à une place assez large (SCede), 2 y attend sur le côté (CedeCote : +1 droite, -1 gauche)
		int32 Cede = 0, CedeCote = 0, Reculs = 0;
		double SCede = 0.0, CedeT = 0.0, ReculPas = 0.0, DistCamPrec = 1e9;
		bool bRecule = false;
		uint8 Cause = 0;                            // 1 le joueur, 2 passant
		FVector Pos = FVector::ZeroVector;
		float Lacet = 0.f, LacetDepart = 0.f, LacetCible = 0.f;
		bool bEnMarche = false;
		int32 Cycle = 0, Verres = 2, Faits = 0;
		// pose (lue par la retouche de la pose finale)
		float Penche = 0.f;                          // degrés vers l'avant
		float PoidsG = 0.f, PoidsD = 0.f;
		FVector CibleG = FVector::ZeroVector, CibleD = FVector::ZeroVector;      // monde
		FVector DoigtsG = FVector::ForwardVector, PaumeG = FVector::UpVector;      // monde
		FVector DoigtsD = FVector::ForwardVector, PaumeD = FVector::UpVector;
		FVector PoleG = FVector::ZeroVector, PoleD = FVector::ZeroVector;          // monde, relatif à l'épaule
		float HauteurEpaule = 140.f, HauteurBassin = 95.f;                        // cm au-dessus des pieds (mesurées sur la pose)
		TArray<FTransform> Brut, Depart;
		float Fondu = 0.f;
		// objets
		TArray<FObjet> Objets;
		TWeakObjectPtr<class UBoxComponent> Boite;  // diable, chariot : arrête le joueur                      // serveur : plateau, verre 0, verre 1 ; livreur : diable, cartons ; balayeur : chariot, balai
		// livreur
		FVector Essieu = FVector::ZeroVector;
		FVector Cap = FVector::ForwardVector;      // sens du diable à la porte
		float Inclinaison = 0.f, LacetDiable = 0.f;
		float Pile = 0.f;                            // 0 sur le diable, 1 entrée par la porte (cachée)
		int32 Mode = 0;                              // livreur : 0 debout, 1 poussé, 2 tiré ; balayeur : balai 0 étui, 1 porté, 2 balaie
		// balayeur
		double SChariot = 0.0, SDebut = 0.0;
		float Coup = 0.f, BalaiT = 0.f;
		int32 Passes = 0;
		FTransform BalaiDe, BalaiVers;
		// mesures
		double DistMinJoueur = 1e9;
		int32 Ecartes = 0, Arrets = 0;
		bool bEcartPrec = false, bArretPrec = false;
	};

	void Charger();
	void Prepare(FOuvrier& O, AActor* A);
	void Lacher(FOuvrier& O);
	void Joue(FOuvrier& O, UAnimSequenceBase* A, float Vitesse = 1.f);
	void Debut(FOuvrier& O, FName E, double Duree = 0.0);
	void TickServeur(FOuvrier& O, float Dt);
	void TickLivreur(FOuvrier& O, float Dt);
	void TickBalayeur(FOuvrier& O, float Dt);
	bool Avance(FOuvrier& O, const FTrajet& Tr, double V, float Dt, bool bEcart, bool bRecul = false);
	void Objets(FOuvrier& O);
	void SurFinalise(int32 Id);
	FVector SolSous(UWorld* W, const FVector& P, const AActor* Ignore) const;
	FTransform Corps(const FOuvrier& O) const;       // repère du corps : X devant, Y droite (Unreal), Z haut ; pieds

	bool bLu = false;
	TArray<FOuvrier> Ouvriers;
	TMap<int32, int32> ParId;
	TArray<FVCMetierEntite> Gens;
	FVector Joueur = FVector::ZeroVector;
	bool bJoueur = false;
	UWorld* Monde = nullptr;
	// meubles et clips chargés par nom : sans référence forte, le ramasse-miettes les libère quand la ville se décharge (grande carte) et le
	// métier qui revient lisait un pointeur mort (plantage dans Prepare)
	TArray<TStrongObjectPtr<UObject>> Gardes;
	void Garde(UObject* O) { if (O) Gardes.AddUnique(TStrongObjectPtr<UObject>(O)); }
	UStaticMesh* SPlateau = nullptr, *SVerre = nullptr, *SDiable = nullptr, *SCartons = nullptr, *SBalai = nullptr, *SChariot = nullptr;
	FRandomStream Hasard{ 6161 };
	double TempsTotal = 0.0, TempsMax = 0.0;
	int64 NbTicks = 0;
	double DistMin = 1e9;
	FString DistMinQui;
};
