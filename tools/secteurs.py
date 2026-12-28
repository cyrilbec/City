"""Contenu des quartiers : du résultat de leur atelier à la fiche monde/zones/<NN>/<secteur>.json, puis à sa copie pour le jeu.

    python tools/secteurs.py ecrire garden fleuve montagne    lit out/secteurs/<cle>/plat.json (monts : et inst/, inst_monde/), écrit et publie
    python tools/secteurs.py publier                          recopie toutes les fiches dans unreal/VieuxCarre/Data/secteurs

Le format et les règles sont dans tools/commun/secteur.py. Les ateliers et tools/import_monde.py passent par ecrire(cle).
"""
import importlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commun import secteur                     # noqa: E402

BINAIRES = {"montagne": "monts_binaires", "bayou": "bayou_secteur"}          # qui range les lots binaires du quartier
A_LA_MAIN = {"bayou": {"faune": "vie"}}                                      # clés tenues dans la fiche même : l'atelier ne les refait pas


def resultat(cle):
    """(plat, lots binaires, {fichier relatif: source}) de l'atelier d'un quartier ; les deux derniers valent None sans binaires."""
    d = secteur.atelier(cle)
    if not (d / "plat.json").is_file():
        raise SystemExit("%s : pas de résultat d'atelier dans %s" % (cle, d / "plat.json"))
    plat = json.loads((d / "plat.json").read_text(encoding="utf-8"))
    for k, section in A_LA_MAIN.get(cle, {}).items():
        if secteur.fichier(cle).is_file():
            plat[k] = secteur.lire(cle)[section][k]
    if cle not in BINAIRES:
        return plat, None, None
    lots, sources = importlib.import_module(BINAIRES[cle]).lots(d)
    if not sources:                            # sans lui, ecrire() viderait le dossier binaire du secteur
        raise SystemExit("%s : aucun lot binaire dans %s" % (cle, d))
    return plat, lots, sources


def ecrire(cle):
    return secteur.ecrire(cle, *resultat(cle))


def a_ecrire(cle):
    """La fiche, ses binaires ou la copie du jeu ne sont plus ceux du résultat d'atelier (faux s'il n'y en a pas)."""
    if not (secteur.atelier(cle) / "plat.json").is_file():
        return False
    plat, lots, sources = resultat(cle)
    f, d = secteur.fichier(cle), secteur.dossier(cle)
    if not f.is_file() or f.read_text(encoding="utf-8") != secteur.texte(secteur.compose(cle, plat, lots)):
        return True
    if sources is not None:
        if {b.relative_to(d).as_posix() for b in d.rglob("*.bin")} != set(sources):
            return True
        if any((d / rel).read_bytes() != src.read_bytes() for rel, src in sources.items()):
            return True
    return bool(secteur.en_retard(cle))


def publier():
    """Toutes les fiches existantes et le catalogue des maillages ; rend les quartiers copiés."""
    faits = []
    for cle in secteur.secteurs():
        if not secteur.fichier(cle).is_file():
            continue
        if not secteur.dossier(cle).is_dir() and any("fichier" in p for p in secteur.lire(cle)["poses"]):
            print("%s : binaires absents (%s), copie du jeu laissée telle quelle ; refaire l'atelier" % (cle, secteur.dossier(cle)))
            continue
        secteur.publier(cle)
        faits.append(cle)
    secteur.publier_catalogue()
    return faits


def main(a):
    if a[:1] == ["ecrire"] and len(a) > 1:
        for cle in a[1:]:
            C = ecrire(cle)
            print("%s : %d copies écrites, %d lots binaires -> %s" % (
                cle, sum(len(p.get("poses", ())) for p in C["poses"]), sum("fichier" in p for p in C["poses"]), secteur.fichier(cle)))
    elif a == ["publier"]:
        print("publié : %s" % ", ".join(publier()))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
