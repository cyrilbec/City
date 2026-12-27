"""Données du monde (monde/) : la seule porte d'accès. Pur Python, sert aussi au Python d'Unreal ; aucun effet à l'import.

    from commun import donnees
    donnees.villages(), donnees.points_interet(), donnees.profils(), donnees.places(), donnees.socle(), ...

    monde/zones/<NN_nom>/zone.json       fiche de la zone ; la place de ses secteurs posés (docs/STRUCTURE.md)
    monde/zones/<NN_nom>/ambiance.json   profil de la zone
    monde/zones/<NN_nom>/lieux.json      {"villages": [...], "points": [...]} : ceux dont la position tombe dans la zone
    monde/commun/                        réglages communs, zones ajoutées, îles du large, blocs précisés (blocs/<ID>.json)

lieux.json : « ordre » est le rang dans l'ancienne liste unique (les tirages au hasard et les identifiants en dépendent : ne pas
le changer ; une entrée sans « ordre » passe à la fin). « milieu » est le numéro de zone qui règle le style et l'ambiance ; il
est rendu sous son nom d'avant, « zone ». Sans « milieu », c'est la zone du dossier.
"""
import json
from pathlib import Path

MONDE = Path(__file__).resolve().parents[2] / "monde"
ZONES = MONDE / "zones"
COMMUN = MONDE / "commun"
FICHES = COMMUN / "fiches"              # hameaux ajoutés sans rejouer carte_monde.py (tools/socle_export.py)
FAUNE = COMMUN / "faune.json"           # écrit par tools/socle_vie.py
CLES = ("villages", "points")           # les deux listes de lieux.json


def _lire(f):
    return json.loads(f.read_text(encoding="utf-8"))


def _commun(nom, defaut=...):
    f = COMMUN / (nom + ".json")
    return defaut if defaut is not ... and not f.exists() else _lire(f)


def dossier_zone(numero):
    return next(ZONES.glob("%02d_*" % numero))


# ---------------------------------------------------------------- lieux rangés par zone
def _lieux(cle):
    res = []
    for f in sorted(ZONES.glob("*/lieux.json")):
        numero = int(f.parent.name.split("_")[0])
        for e in _lire(f).get(cle, []):
            d = {("zone" if k == "milieu" else k): v for k, v in e.items() if k != "ordre"}
            d.setdefault("zone", numero)
            res.append((e.get("ordre", float("inf")), d))
    return [d for _, d in sorted(res, key=lambda q: q[0])]


def villages(dossier=None):
    """Bourgs, hameaux et fermes. « dossier » : lire plutôt son villages.json (essai d'une fiche, socle_export.py)."""
    return _lire(Path(dossier) / "villages.json") if dossier else _lieux("villages")


def points_interet(dossier=None):
    return _lire(Path(dossier) / "points_interet.json") if dossier else _lieux("points")


def ecrire_lieux(cle, liste):
    """Range une liste complète (cle : « villages » ou « points ») dans la zone qui contient chaque position."""
    import structure                                        # tardif : structure -> carte_blocs -> ce module
    g = structure.pavage(structure.zones())[0]
    parts = {}
    for n, e in enumerate(liste):
        d = {"ordre": n} | {("milieu" if k == "zone" else k): v for k, v in e.items()}
        parts.setdefault(g[structure.B.case(*e["xy"])], []).append(d)
    for dossier in sorted(ZONES.iterdir()):
        f = dossier / "lieux.json"
        tout = _lire(f) if f.exists() else {}
        tout[cle] = parts.get(int(dossier.name.split("_")[0]), [])
        if any(tout.get(c) for c in CLES):
            blocs = ",\n".join(' "%s": [%s]' % (c, "".join("\n  %s," % json.dumps(e, ensure_ascii=False)
                                                         for e in tout.get(c, []))[:-1] + ("\n " if tout.get(c) else "")) for c in CLES)
            f.write_text("{\n" + blocs + "\n}\n", encoding="utf-8", newline="\n")
        elif f.exists():
            f.unlink()


# ---------------------------------------------------------------- places des secteurs posés à part
def places():
    """{nom: place} des secteurs qui ont leur plan à eux et sont posés dans la grande carte, dans l'ordre des zones. Le nom est
    « cle_unreal » (celui des greffons et de Data/zones.json), « numero » celui de la zone ; le reste vient de « place »."""
    res = {}
    for f in sorted(ZONES.glob("*/zone.json")):
        z = _lire(f)
        for s in z["secteurs"]:
            p = s["place"]
            if s.get("cle_unreal") and isinstance(p, dict):
                res[s["cle_unreal"]] = {"actif": p.get("actif", True), "numero": z["numero"]} | p
    return res


# ---------------------------------------------------------------- ambiances et blocs
def profils():
    """Les profils de zone, dans l'ordre des numéros."""
    return [_lire(f) for f in sorted(ZONES.glob("*/ambiance.json"))]


def fichier_ambiance(numero):
    return dossier_zone(numero) / "ambiance.json"


def blocs():
    """{identifiant: contenu} des blocs précisés à la main."""
    return {f.stem: _lire(f) for f in sorted((COMMUN / "blocs").glob("*.json"))}


# ---------------------------------------------------------------- réglages communs
def socle():
    return _commun("socle")


def recettes():
    return _commun("recettes")


def destruction():
    return _commun("destruction")


def faune():
    return _commun("faune")


def faune_campagne():
    return _commun("faune_campagne")


def modeles_manquants():
    return _commun("modeles_manquants")


def zones_ajoutees():
    return _commun("zones_ajoutees", [])


def iles_large():
    """None sans les îles du large."""
    return _commun("iles_large", None)
