// Effets joués par les actions des histoires : gerbes et bouillonnement de l'eau (« eau »), chute du personnage (« chute »).
#pragma once

#include "CoreMinimal.h"
#include "Dom/JsonObject.h"

class ACharacter;
class UInstancedStaticMeshComponent;
class UWorld;

class FVCEffets
{
public:
	/** « eau » : {a, force, duree, rayon, sang} ; P : le point sur la surface ; sang : l'eau et l'écume sont rouges. */
	void Eau(UWorld* W, const FVector& P, float Force, float Duree, float Rayon, bool bSang = false);
	/** « chute » : {de, vers, cap, bascule, duree} : le personnage joueur apparaît en « de » (les pieds), bascule et s'enfonce jusqu'en « vers », puis disparaît. */
	void Chute(ACharacter* C, const FVector& De, const FVector& Vers, float Cap, float Bascule, float Duree);
	void Tick(UWorld* W, ACharacter* C, float Dt);
	/** Tout enlever et rendre le personnage (abandon, étape suivante). */
	void Arreter(ACharacter* C);
	/** Montrer ou cacher un personnage avec ce qui lui est attaché (corps, robe). */
	static void Montrer(AActor* A, bool bOui);

private:
	struct FGerbe
	{
		TWeakObjectPtr<AActor> A;
		TWeakObjectPtr<UInstancedStaticMeshComponent> Gouttes, Ecume;
		FVector P = FVector::ZeroVector;
		float T = 0.f, Duree = 3.f, Force = 1.f, Rayon = 80.f;
		TArray<FVector> D, V;          // goutte : départ (relatif) et vitesse
		TArray<float> N;               // instant de naissance
		TArray<FVector> E;             // écume : direction et rayon de départ
		FRandomStream Alea;
	};
	TArray<FGerbe> Gerbes;
	bool bChute = false, bEclabousse = false;
	float ChuteT = 0.f, ChuteD = 1.f, ChuteCap = 0.f, ChuteBascule = 90.f;
	FVector ChuteDe = FVector::ZeroVector, ChuteVers = FVector::ZeroVector;
	UWorld* Monde_ = nullptr;
	void Fin(ACharacter* C);
};
