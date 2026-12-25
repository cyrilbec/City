// Essai de l'aller-retour entre le Vieux Carré et la route du fleuve (-VCDepartEssai=dossier) : l'étape survit au changement de carte.
#pragma once

#include "CoreMinimal.h"

namespace VCFleuveEssaiDepart
{
	/** 0 menu, 1 devant la camionnette, 2 en route (la carte du fleuve reprend), 3 arrivé, 4 de retour en ville, 5 fini. */
	extern int32 Etape;
	const FString& Dossier();
}
