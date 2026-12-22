"""Rejoue hors Unreal le placement de la foule (`foule.etape_placer`, mêmes tirages) et compte les trajets qui touchent un objet (chantier M4).

    python tools/verif_trajets_obstacles.py [--sans-garde] [--json <fichier>]

Un faux module `unreal` remplace le moteur : aucun acteur n'est créé, rien n'est enregistré ; seuls les calculs de `foule.py` tournent
(trajets, corrections, vérification finale, `foule_obstacles.json`). `--sans-garde` : la vérification finale ne fait pas échouer
(VC_M4_GARDE=0) ; `VC_M4=0` : ancien placement, sans correction (mesure « avant »). Sort avec le code 1 si la garde échoue.
"""
import os
import sys
import types
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent


class Faux:
    """Objet qui accepte tout : attributs, appels, itération (vide), comparaisons ; quelques valeurs numériques nécessaires aux tirages."""

    def __init__(self, nom="unreal", parent=None):
        self._nom = nom
        self._parent = parent
        self._etiquette = "faux"

    def __getattr__(self, k):
        if k.startswith("__"):
            raise AttributeError(k)
        f = Faux(f"{self._nom}.{k}", self)
        self.__dict__[k] = f
        return f

    def __call__(self, *a, **k):
        n = self._nom.rsplit(".", 1)[-1]
        if n == "get_spline_length":
            return 10000.0
        if n == "project_dir":
            return str(RACINE / "unreal" / "VieuxCarre") + "/"
        if n == "set_actor_label" and self._parent is not None:
            self._parent._etiquette = a[0]
        if n == "get_actor_label":
            return self._parent._etiquette if self._parent is not None else "faux"
        if n == "get_editor_property":
            return 1.0 if a and a[0] == "sequence_length" else []
        return Faux(self._nom + "()", self)

    def __iter__(self):
        return iter(())

    def __bool__(self):
        return True

    def __float__(self):
        return 0.0

    def __index__(self):
        return 0

    def __getitem__(self, k):
        return Faux()


def main():
    args = sys.argv[1:]
    if "--sans-garde" in args:
        os.environ["VC_M4_GARDE"] = "0"
    os.environ.setdefault("VC_HORS_UNREAL", "1")
    sys.modules["unreal"] = Faux()
    sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
    import foule
    foule.composant = lambda a, nom: Faux(f"composant {nom}")     # (les faux acteurs n'ont pas de composants)
    foule.attache = lambda a, nom, **k: Faux(nom)                  # (le décalage d'un objet porté se calcule sur l'os d'une vraie animation)
    try:
        compte = foule.etape_placer()
    except foule.TrajetsFautifs as e:
        print("GARDE :", e)
        sys.exit(1)
    print({k: v for k, v in compte.items() if k != "groupes"})


if __name__ == "__main__":
    main()
