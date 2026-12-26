"""Lit une scène écrite de « Long Live Royal » (docs/royal/scenes/*.md) : la scène reste la seule source du texte.

    from scene_md import lire
    s = lire("docs/royal/scenes/3.3_le_cercueil.md")
    s.repliques["27"]      -> Replique(num="27", qui="JACK", en="Amos Finch.", fr="Amos Finch.")
    s.repliques["V3"]      -> les variantes du tableau « Répliques qui changent »
    s.textes["plaque"]     -> (en, fr) : ce qui est écrit dans le décor ou à l'écran (clé : dernier mot avant les deux-points, « image2 », « image3 »… s'il n'y en a pas, « but » pour le but suivant)
    s.fr()                 -> {anglais: français} de tout ce qui précède, pour la table « fr » d'une histoire.json

    python tools/histoires/scene_md.py docs/royal/scenes/3.3_le_cercueil.md     liste ce qui a été lu

L'anglais est le texte dit : les indications de jeu en italique entre parenthèses, *(Il pèse la plaque.)*, en sont retirées.
Le français garde ses « / », qui coupent les sous-titres.
"""
import collections
import re
import sys
from pathlib import Path

Replique = collections.namedtuple("Replique", "num qui en fr")
REPLIQUE = re.compile(r"`(\d\d|V\d+)` \*\*([^*]+)\*\* — (.*?)(?:<br>|\s*$)")
FR = re.compile(r"`FR` (.*?)(?:\s*\||\s*$)")
IMAGE = re.compile(r"^(?:À l'image|But suivant)[^:]*?(\w+)?\s*:\s*\*\*([^*]+)\*\*\s*$")


def dit(texte):
    """Le texte dit : sans les indications de jeu, espaces remis d'aplomb."""
    t = re.sub(r"\*\([^)]*\)\*", " ", texte)
    return re.sub(r"\s+", " ", t).strip()


class Scene:
    def __init__(self):
        self.repliques = collections.OrderedDict()
        self.textes = collections.OrderedDict()

    def fr(self):
        d = collections.OrderedDict((r.en, r.fr) for r in self.repliques.values())
        d.update((en, fr) for en, fr in self.textes.values())
        return d


def lire(chemin):
    s = Scene()
    lignes = Path(chemin).read_text(encoding="utf-8").split("\n")
    for i, l in enumerate(lignes):
        m = REPLIQUE.search(l)
        if m:
            # le français est sur la même ligne (tableau des variantes) ou sur la suivante
            f = FR.search(l[m.end():]) or (FR.match(lignes[i + 1]) if i + 1 < len(lignes) else None)
            if not f:
                raise ValueError(f"{chemin} ligne {i + 1} : réplique {m[1]} sans ligne `FR`")
            if m[1] in s.repliques:
                raise ValueError(f"{chemin} ligne {i + 1} : réplique {m[1]} en double")
            s.repliques[m[1]] = Replique(m[1], m[2].strip(), dit(m[3]), f[1].strip())
            continue
        m = IMAGE.match(l)
        if m:
            f = FR.match(lignes[i + 1]) if i + 1 < len(lignes) else None
            if not f:
                raise ValueError(f"{chemin} ligne {i + 1} : texte à l'image sans ligne `FR`")
            cle = "but" if l.startswith("But") else (m[1] or f"image{len(s.textes) + 1}")
            s.textes[cle] = (m[2].strip(), f[1].strip())
    return s


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sc = lire(sys.argv[1])
    for r in sc.repliques.values():
        print(f"{r.num:>3} {r.qui:<9} {r.en}\n{'':>13} {r.fr}")
    for k, (en, fr) in sc.textes.items():
        print(f"[{k}] {en}\n{'':>13} {fr}")
    print(len(sc.repliques), "répliques,", len(sc.textes), "textes à l'image")
