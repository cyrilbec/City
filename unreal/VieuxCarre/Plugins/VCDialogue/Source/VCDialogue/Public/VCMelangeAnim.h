// Animation « fondu enchaîné » pour les passants en conversation (voir docs/UNREAL.md, « Mise en scène des conversations »).
// Un passant de la foule joue un seul clip à la fois (nœud d'animation simple) : changer de clip fait sauter la pose.
// Cette instance native ne contient aucun graphe : elle échantillonne directement deux clips de séquence et les mélange,
// ce qui permet d'enchaîner attente, écoute, parole et petits pas de rotation sans à-coup.
#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "VCMelangeAnim.generated.h"

UCLASS(Transient)
class VCDIALOGUE_API UVCMelangeAnim : public UAnimInstance
{
	GENERATED_BODY()

public:
	/** Joue Clip avec un fondu depuis le clip actuel (Fondu = 0 : coupe franche). Debut : position de départ en secondes ; négatif : au hasard. */
	void Jouer(UAnimSequenceBase* NouveauClip, float Fondu, float Cadence = 1.f, bool bBoucle = true, float Debut = -1.f);
	/** Change seulement la cadence du clip actuel. */
	void FixerCadence(float Cadence);

	UAnimSequenceBase* GetClip() const { return Clip; }
	float GetPosition() const { return PositionClip; }
	/** Dernière demande reçue par l'instance (jeu), pour les essais. */
	int32 GetNumeroDemande() const { return NumeroDemande; }

	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;

	// état lu par le proxy (fil du jeu uniquement)
	struct FDemande
	{
		UAnimSequenceBase* Clip = nullptr;
		float Fondu = 0.3f;
		float Cadence = 1.f;
		bool bBoucle = true;
		float Debut = -1.f;
		int32 Numero = 0;
		float CadenceSeule = 1.f;
		int32 NumeroCadence = 0;
	};
	FDemande Demande;
	// recopié du proxy après chaque mise à jour (pour GetPosition)
	float PositionClip = 0.f;

private:
	UPROPERTY(Transient) TObjectPtr<UAnimSequenceBase> Clip;
	UPROPERTY(Transient) TArray<TObjectPtr<UAnimSequenceBase>> Anciens;
	int32 NumeroDemande = 0;
	int32 NumeroCadenceDemande = 0;
};
