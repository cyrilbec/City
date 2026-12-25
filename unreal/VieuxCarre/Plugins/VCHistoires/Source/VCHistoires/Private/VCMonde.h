// Les acteurs d'une histoire : création d'après leur définition, animation, marche au sol, course (boucle du mannequin reportée), regard.
#pragma once

#include "CoreMinimal.h"
#include "UObject/StrongObjectPtr.h"
#include "VCJeu.h"

class UAnimSequence;

class FVCMonde
{
public:
	void Ouvrir(UWorld* W) { Vider(false); Monde = W; }
	UWorld* GetMonde() const { return Monde.Get(); }
	/** bDetruire : faux quand le monde lui-même s'en va. */
	void Vider(bool bDetruire = true);

	FVCActeur* Trouver(const FString& Id) { TSharedPtr<FVCActeur>* A = Acteurs.Find(Id); return A ? A->Get() : nullptr; }
	FVCActeur* Creer(const FString& Id, const TSharedPtr<FJsonObject>& Def, const FVector& P, float Cap);
	void Detruire(const FString& Id);
	TArray<FString> Ids() const { TArray<FString> L; Acteurs.GetKeys(L); return L; }

	void Sol(FVector& P, const AActor* Sauf = nullptr) const;
	void Placer(FVCActeur& A, const FVector& P, float Cap);
	void Marcher(FVCActeur& A, const TArray<FVector>& Points, float Vitesse);
	void Halte(FVCActeur& A);
	void Animer(FVCActeur& A, const FString& Clip, float Fondu = 0.4f, float Cadence = 1.f);
	void Geste(FVCActeur& A, const FString& Clip, float Duree);
	/** Décor tenu : attaché à un os (Qui nul : détaché). */
	void Tenir(FVCActeur& Objet, USkeletalMeshComponent* Qui, const FName& Os, const FVector& Decale = FVector::ZeroVector, const FRotator& Rot = FRotator::ZeroRotator);
	/** Regards, marches, fondus : à chaque image. Joueur : position des yeux du joueur. */
	void Tick(float Dt, const FVector& Joueur);
	/** Pour une conversation : la personne repasse en animation simple (que VCScene sait mélanger), puis reprend la sienne. */
	void Dialogue(FVCActeur& A, bool bOui);

private:
	UAnimSequence* Clip(const FVCActeur& A, const FString& Nom);
	UObject* Charger(const FString& Chemin);
	void Personne(FVCActeur& A, AActor* Hote);
	void Bete(FVCActeur& A, AActor* Hote);
	void Decor(FVCActeur& A, AActor* Hote);
	void Avancer(FVCActeur& A, float Dt);
	void Regard(FVCActeur& A, float Dt, const FVector& Joueur);
	bool Course(FVCActeur& A, float Dt);

	TWeakObjectPtr<UWorld> Monde;
	TMap<FString, TSharedPtr<FVCActeur>> Acteurs;
	TMap<FString, TStrongObjectPtr<UObject>> Charges;
	struct FVacille { TWeakObjectPtr<class UPointLightComponent> L; float Base = 0.f, Force = 0.f; };
	TArray<FVacille> Vacillantes;
	float Horloge = 0.f;
};
