"""Lots binaires des Monts de la Brume (forêt, couvert, rochers) : quel fichier se pose où, sous quel nom et avec quelles règles.

Dans la grande carte on passe à côté des arbres de fond : au-delà de 240 m c'est leur image (« mt_loin_* »), de près les arbres détaillés, aux mêmes
places. Leurs places y viennent de inst_monde/ (tools/monts_monde.py, relief de la grande carte) quand le fichier existe."""
from pathlib import Path

LOIN = {"des": 240, "cull": [1e6, 1e6], "tronc": .3}
PRES = {"cull": [250, 250], "solide": False, "tronc": 0}


def vrai(nom):
    return "mt_feuillu_nu" if nom == "mt_loin_nu" else "mt_" + nom[8:] if nom.startswith("mt_loin_") else None


def lots(data):
    """(liste pour secteur.compose, {fichier relatif: source}) depuis un dossier qui contient inst/ et inst_monde/."""
    L, src = [], {}
    for f in sorted((Path(data) / "inst").glob("*.bin")):
        nom, m = f.stem, Path(data) / "inst_monde" / f.name
        src[f.name] = f
        if not vrai(nom):
            L.append((nom, f.name, None, None))
            continue
        ici = f.name
        if m.exists():
            ici = "monde/" + f.name
            src[ici] = m
        L += [(nom, f.name, "carte", None), (nom, ici, "monde", LOIN), (vrai(nom), ici, "monde", PRES)]
    return L, src
