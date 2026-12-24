// Lèvres des passants d'après le son : la mâchoire (os « Bip01 MJaw » des personnages Rocketbox) suit le volume de la prise.
// Sans effet sur un squelette qui n'a pas cet os. Aucun coût hors d'une réplique.
#pragma once

#include "CoreMinimal.h"

class AActor;

struct VCDIALOGUE_API FVCLevres
{
	/** Volume de la prise, 30 valeurs par seconde, 0..1. Pcm : 16 bits. */
	static TArray<float> Enveloppe(const uint8* Pcm, int32 Octets, int32 Frequence, int32 Canaux);
	/** La bouche de cet acteur suit l'enveloppe à partir de maintenant (remplace la précédente). */
	static void Parler(AActor* Qui, const TArray<float>& Env);
	/** Ferme la bouche (réplique coupée). */
	static void Taire(AActor* Qui);
};
