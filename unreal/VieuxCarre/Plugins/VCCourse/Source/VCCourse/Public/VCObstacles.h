// Ce qui bouge dans la rue et qu'un véhicule conduit ne doit pas traverser : passants, figurants, voitures et calèches de la circulation.
// Chacun est ramené à des disques au sol. La circulation peut aussi être retirée d'un parcours (cachée, puis rendue).
#pragma once

#include "CoreMinimal.h"

class AActor;
class UClass;
class USceneComponent;
class UWorld;
struct FCollisionQueryParams;

struct FVCDisque
{
	FVector2D P = FVector2D::ZeroVector, V = FVector2D::ZeroVector;
	float R = 35.f;
	enum EGenre : uint8 { Pieton, Circulation, Conducteur } Genre = Pieton;
	TWeakObjectPtr<AActor> A;
};

class VCCOURSE_API FVCObstacles
{
public:
	/** Liste des acteurs, refaite toutes les secondes ; les positions, elles, sont lues à chaque appel de Relever. */
	void Recenser(UWorld* W, float Dt);
	/** Disques à moins de Rayon de Autour (ajoutés à Out). */
	void Relever(const FVector& Autour, float Rayon, float Dt, TArray<FVCDisque>& Out);
	/** Passants et circulation hors des balayages contre le décor : ils sont traités par leurs disques. */
	void Ignorer(FCollisionQueryParams& Q) const;
	/** Cache la circulation à moins de Couloir de la ligne. bTout : tout ce qui s'y trouve ; sinon seulement loin du véhicule ou derrière la caméra. */
	void Degager(const TArray<FVector>& Ligne, float Couloir, const FVector& Vehicule, const FVector& Oeil, const FVector& Regard, bool bTout);
	/** Rend à la circulation ce que Degager a caché. */
	void Rendre();
	int32 NbCaches() const { return Caches.Num(); }

private:
	struct FPieton { TWeakObjectPtr<AActor> A; TWeakObjectPtr<USceneComponent> Corps; FVector2D Avant = FVector2D::ZeroVector; bool bVu = false; };
	struct FAutre { TWeakObjectPtr<AActor> A; TWeakObjectPtr<USceneComponent> Corps; float Arriere = -250.f, Devant = 250.f; bool bMule = false; FVector2D Avant = FVector2D::ZeroVector; bool bVu = false; };
	TArray<FPieton> Pietons;
	TArray<FAutre> Autos;
	TArray<TWeakObjectPtr<AActor>> Caches;
	TWeakObjectPtr<UClass> ClassePassant, ClasseFigurant, ClasseVoiture;
	double Attente = 0.0;
};
