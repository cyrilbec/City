// Héros choisi dans les réglages : 0 Camille, 1 Rémy (console : vc.personnage). Les autres greffons lisent la variable par son nom.
#pragma once

class UWorld;

namespace VCPersonnage
{
	/** Met l'acteur enfant « Camille » du promeneur à la classe du héros choisi (appelé à chaque image par les réglages). */
	void Suivre(UWorld* Monde);
}
