"""Données de l'histoire (monde/histoire/) : la seule porte d'accès. Pur Python, sans dépendance, aucun effet à l'import.

    from commun import histoire
    h = histoire.charger("dernieres_peaux")
    h.fiches["dp.p.2"]            # un fichier, par identifiant
    h.registre("personnages")     # {id: entrée}
    histoire.valider(valeur, "enveloppe")   # -> (défauts, renvois)

    monde/histoire/LISEZMOI.md                 où va chaque chose, règles du travail à plusieurs
    monde/histoire/formats/*.schema.json       enveloppe commune, un schéma de contenu par sorte (sortes.json)
    monde/histoire/<histoire>/registres/       ce que tout le monde cite et que seul l'intégrateur écrit
    monde/histoire/<histoire>/recit/           histoire, chapitres, quêtes, étapes, moments : un fichier par nœud, <id>.json
    monde/histoire/<histoire>/fiches/          personnages, lieux, objets, direction artistique, son, systèmes, interface
    monde/histoire/<histoire>/demandes/        <lot>.json : ce qu'un lot demande aux registres

Le validateur lit le sous-ensemble de JSON Schema (draft-07) dont les formats se servent : type, const, enum, pattern, minLength,
minimum, maximum, minItems, maxItems, items, properties, required, additionalProperties, anyOf, oneOf, $ref. Chaque valeur
validée par un $ref vers enveloppe.schema.json#/definitions/<nom> est rendue comme renvoi (nom, valeur, chemin) : c'est ainsi
que le contrôle sait qu'une chaîne est un personnage, un lieu, un nœud ou une variable, sans deviner d'après le nom de la clé.
"""
import json
import re
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2] / "monde" / "histoire"
FORMATS = RACINE / "formats"
_SCHEMAS = {}
TYPES = {"string": str, "integer": int, "number": (int, float), "boolean": bool, "object": dict, "array": list, "null": type(None)}


def lire(f):
    return json.loads(Path(f).read_text(encoding="utf-8"))


def schema(nom):
    if nom not in _SCHEMAS:
        _SCHEMAS[nom] = lire(FORMATS / (nom + ".schema.json"))
    return _SCHEMAS[nom]


def sortes():
    return lire(FORMATS / "sortes.json")


def _resoudre(ref, courant):
    fichier, _, chemin = ref.partition("#")
    nom = fichier[:-len(".schema.json")] if fichier else courant
    s = schema(nom)
    for cle in [c for c in chemin.split("/") if c]:
        s = s[cle]
    return s, nom, (chemin.split("/")[-1] if "/definitions/" in chemin else None)


def _type(v, t):
    if isinstance(v, bool):
        return t == "boolean"
    return isinstance(v, TYPES[t])


def _valide(v, s, nom, chemin, defauts, renvois):
    if "$ref" in s:
        cible, nom2, definition = _resoudre(s["$ref"], nom)
        n = len(defauts)
        _valide(v, cible, nom2, chemin, defauts, renvois)
        if definition and len(defauts) == n and isinstance(v, str):
            renvois.append((definition, v, chemin))
        return
    for cle in ("anyOf", "oneOf"):
        if cle in s:
            bons = []
            for sous in s[cle]:
                d, r = [], []
                _valide(v, sous, nom, chemin, d, r)
                if not d:
                    bons.append(r)
            if not bons or (cle == "oneOf" and len(bons) > 1):
                vu = sorted(v) if isinstance(v, dict) else v
                defauts.append("%s : %s (%r)" % (chemin, "aucune forme permise ne convient" if not bons else "plusieurs formes conviennent", vu))
            else:
                renvois.extend(bons[0])
    if "const" in s and v != s["const"]:
        defauts.append("%s : attendu %r" % (chemin, s["const"]))
    if "enum" in s and v not in s["enum"]:
        defauts.append("%s : %r n'est pas dans %s" % (chemin, v, s["enum"]))
    if "type" in s:
        types = s["type"] if isinstance(s["type"], list) else [s["type"]]
        if not any(_type(v, t) for t in types):
            defauts.append("%s : type attendu %s" % (chemin, " ou ".join(types)))
            return
    if isinstance(v, str):
        if "pattern" in s and not re.search(s["pattern"], v):
            defauts.append("%s : %r ne suit pas %s" % (chemin, v, s["pattern"]))
        if len(v.strip()) < s.get("minLength", 0):
            defauts.append("%s : texte vide" % chemin)
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        if "minimum" in s and v < s["minimum"] or "maximum" in s and v > s["maximum"]:
            defauts.append("%s : %r hors bornes" % (chemin, v))
    if isinstance(v, list):
        if len(v) < s.get("minItems", 0) or len(v) > s.get("maxItems", 10 ** 9):
            defauts.append("%s : %d éléments, hors des bornes permises" % (chemin, len(v)))
        if "items" in s:
            for n, e in enumerate(v):
                _valide(e, s["items"], nom, "%s[%d]" % (chemin, n), defauts, renvois)
    if isinstance(v, dict):
        props = s.get("properties", {})
        for cle in s.get("required", []):
            if cle not in v:
                defauts.append("%s : clé « %s » absente" % (chemin, cle))
        plus = s.get("additionalProperties", True)
        for cle, e in v.items():
            if cle in props:
                _valide(e, props[cle], nom, "%s.%s" % (chemin, cle), defauts, renvois)
            elif plus is False:
                defauts.append("%s : clé « %s » inconnue" % (chemin, cle))
            elif isinstance(plus, dict):
                _valide(e, plus, nom, "%s.%s" % (chemin, cle), defauts, renvois)


def valider(valeur, nom, chemin=""):
    """(défauts, renvois) de la valeur contre formats/<nom>.schema.json."""
    defauts, renvois = [], []
    _valide(valeur, schema(nom), nom, chemin, defauts, renvois)
    return defauts, renvois


class Histoire:
    def __init__(self, nom):
        self.nom = nom
        self.dossier = RACINE / nom
        self.fiches = {}          # id -> contenu du fichier
        self.chemins = {}         # id -> chemin
        self.illisibles = []      # (chemin, raison)
        self.doublons = []
        self.demandes = {}        # lot -> fichier de demandes
        for f in sorted(self.dossier.rglob("*.json")):
            try:
                d = lire(f)
            except (ValueError, OSError) as e:
                self.illisibles.append((f, str(e)))
                continue
            if f.parent.name == "demandes":
                self.demandes[f.stem] = d
                continue
            ident = d.get("id") if isinstance(d, dict) else None
            if not isinstance(ident, str):
                self.illisibles.append((f, "pas d'identifiant"))
            elif ident in self.fiches:
                self.doublons.append((ident, f, self.chemins[ident]))
            else:
                self.fiches[ident] = d
                self.chemins[ident] = f

    def registre(self, nom):
        """{id: entrée} du registre ; {} s'il manque."""
        f = self.fiches.get("reg." + nom)
        return {e["id"]: e for e in f["contenu"].get("entrees", []) if isinstance(e, dict) and "id" in e} if f else {}

    def contenu(self, ident):
        return self.fiches[ident]["contenu"]

    def par_sorte(self, *sortes_voulues):
        return [f for f in self.fiches.values() if f.get("sorte") in sortes_voulues]


def charger(nom="dernieres_peaux"):
    return Histoire(nom)


def histoires():
    return sorted(d.name for d in RACINE.iterdir() if d.is_dir() and (d / "registres").is_dir())
