// Nœud « VCBras » du graphe d'animation (le calcul est dans FAnimNode_VCBras, VCBras.h).
#pragma once

#include "AnimGraphNode_SkeletalControlBase.h"
#include "VCBras.h"
#include "AnimGraphNode_VCBras.generated.h"

UCLASS()
class UAnimGraphNode_VCBras : public UAnimGraphNode_SkeletalControlBase
{
	GENERATED_BODY()

public:
	UPROPERTY(EditAnywhere, Category = Settings)
	FAnimNode_VCBras Node;

	virtual FText GetNodeTitle(ENodeTitleType::Type T) const override { return FText::FromString(TEXT("VC Bras")); }
	virtual FText GetTooltipText() const override { return FText::FromString(TEXT("Bras selon l'anatomie, d'après la consigne du jeu (VCBras.h)")); }

protected:
	virtual FText GetControllerDescription() const override { return FText::FromString(TEXT("VC Bras")); }
	virtual const FAnimNode_SkeletalControlBase* GetNode() const override { return &Node; }
};
