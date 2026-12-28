// Personnage joué (console : vc.personnage, 1 Rémy par défaut). Les autres greffons lisent la variable par son nom.
#pragma once

class UWorld;

namespace VCPersonnage
{
	/** Met l'acteur enfant « Camille » du promeneur à la classe du personnage joué (appelé à chaque image par les réglages). */
	void Suivre(UWorld* Monde);
}
