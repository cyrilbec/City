"""Données de l'histoire (monde/histoire/) : la seule porte d'accès. Les références de noms et de données globales sont résolues au chargement. Pur Python, sans dépendance, aucun effet à l'import.

    from commun import histoire
    h = histoire.charger("dernieres_peaux")
    h.fiches["dp.p.2"]            # un fichier, par identifiant
    h.registre("personnages")     # {id: entrée}
    h.brut["dp.p.2"]              # le même, références {abel}, {g:annee} non résolues
    h.noms.texte("{de abel}")     # « d'Abel »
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

import os

# HISTOIRE_RACINE : pour lire une copie hors du dépôt (essai de renommage, export).
RACINE = Path(os.environ.get("HISTOIRE_RACINE") or Path(__file__).resolve().parents[2] / "monde" / "histoire")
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


# ---------------------------------------------------------------------- noms et données globales : les références
# Syntaxe (monde/histoire/LISEZMOI.md, « Noms et données globales ») :
#   {abel}  {abel.complet}  {abel.famille}  {abel.surnom.2}  {abel.age}  {abel.naissance}
#   {lieu:refuge}  {lieu:trappeurs.court}  {objet:carabine}  {g:annee}  {g:annee-20}  {g:absence_ans:lettres}
#   {abel.famille:maj} -> capitales (enseigne)
#   {de abel} -> « d'Abel » ou « de Toby » ; {que abel} ; {à abel} ; {De abel} en tête de phrase
REF = re.compile(r"\{(?:(de|De|à|À|que|Que) )?(?:(g|lieu|objet):)?([A-Za-z0-9_.]+?)([+-]\d+)?(?::(lettres|maj))?\}")
VOYELLES = "aeiouàâäéèêëîïôöûüAEIOUÀÂÄÉÈÊËÎÏÔÖÛÜ"
_UNITES = ["zéro", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf", "dix", "onze", "douze", "treize", "quatorze",
           "quinze", "seize", "dix-sept", "dix-huit", "dix-neuf"]
_DIZAINES = {20: "vingt", 30: "trente", 40: "quarante", 50: "cinquante", 60: "soixante", 80: "quatre-vingt"}


def en_lettres(n):
    """Entier de 0 à 999 en toutes lettres."""
    if n < 0 or n > 999:
        return str(n)
    if n < 20:
        return _UNITES[n]
    if n < 100:
        d, u = (n // 10) * 10, n % 10
        if d in (70, 90):
            d, u = d - 10, u + 10
        if u == 0:
            return _DIZAINES[d] + ("s" if d == 80 else "")
        if u in (1, 11) and d != 80:
            return _DIZAINES[d] + " et " + _UNITES[u]
        return _DIZAINES[d] + "-" + _UNITES[u]
    c, r = n // 100, n % 100
    tete = "cent" if c == 1 else _UNITES[c] + " cent"
    return tete + ("s" if r == 0 and c > 1 else "") + ((" " + en_lettres(r)) if r else "")


def avec_preposition(prep, nom):
    """« de » + nom, avec l'élision que le français demande devant une voyelle."""
    if not prep:
        return nom
    bas = prep.lower()
    if bas == "à":
        return prep + " " + nom
    elide = nom[:1] in VOYELLES
    tete = {"de": ("d'", "de "), "que": ("qu'", "que ")}[bas][0 if elide else 1]
    return (tete.capitalize() if prep[0].isupper() else tete) + nom


class Noms:
    """Résout les références d'après les registres bruts (globales, personnages, lieux, objets)."""

    def __init__(self, brut):
        def entrees(nom):
            f = brut.get("reg." + nom) or {}
            return {e["id"]: e for e in (f.get("contenu") or {}).get("entrees", []) if isinstance(e, dict) and "id" in e}
        self.globales, self.persos, self.lieux, self.objets = entrees("globales"), entrees("personnages"), entrees("lieux"), entrees("objets")
        self.defauts = []             # (fichier, message)
        self.demandes = set()         # identifiants connus seulement par une demande ouverte
        self.ou = "?"
        self._pile = []

    def _erreur(self, quoi):
        self.defauts.append((self.ou, quoi))
        return "⟦" + quoi + "⟧"

    def globale(self, cle):
        """Valeur d'une donnée globale : littérale, ou calculée (« calcul » : clés et entiers liés par + et -)."""
        indice = None
        if cle not in self.globales and "." in cle and cle.rsplit(".", 1)[1].isdigit():
            cle, indice = cle.rsplit(".", 1)[0], int(cle.rsplit(".", 1)[1])
        e = self.globales.get(cle)
        if e is None:
            raise KeyError("donnée globale « %s » inconnue" % cle)
        if "calcul" in e:
            if cle in self._pile:
                raise KeyError("calcul en boucle sur « %s »" % cle)
            self._pile.append(cle)
            try:
                total, signe = 0, 1
                for mot in e["calcul"].replace("-", " - ").replace("+", " + ").split():
                    if mot in "+-":
                        signe = 1 if mot == "+" else -1
                    else:
                        v = int(mot) if mot.isdigit() else self.globale(mot)
                        if isinstance(v, bool) or not isinstance(v, int):
                            raise KeyError("calcul de « %s » : « %s » n'est pas un entier" % (cle, mot))
                        total, signe = total + signe * v, 1
                v = total
            finally:
                self._pile.pop()
        else:
            v = e["valeur"]
        if indice is not None:
            if not isinstance(v, list) or not 1 <= indice <= len(v):
                raise KeyError("« %s » n'a pas d'élément n° %d" % (cle, indice))
            v = v[indice - 1]
        return v

    def _champ(self, table, ident, champ):
        cle = (id(table), ident, champ)
        if cle in self._pile:
            raise KeyError("référence en boucle sur « %s.%s »" % (ident, champ))
        self._pile.append(cle)
        try:
            v = table[ident].get(champ)
            if isinstance(v, list):
                return [self.texte(x) for x in v]
            return self.texte(v) if isinstance(v, str) else v
        finally:
            self._pile.pop()

    def personnage(self, ident, forme):
        if ident not in self.persos:
            raise KeyError("personnage « %s » inconnu" % ident)
        c = lambda champ: self._champ(self.persos, ident, champ)
        if not forme:
            return c("court") or c("prenom") or c("nom")
        if forme == "complet":
            return c("nom")
        if forme in ("prenom", "famille", "court"):
            v = c(forme)
            if not v:
                raise KeyError("%s n'a pas de « %s » au registre" % (ident, forme))
            return v
        if forme == "surnom" or forme.startswith("surnom."):
            n = int(forme[7:]) if forme[7:].isdigit() else 1
            liste = c("surnoms") or []
            if not 1 <= n <= len(liste):
                raise KeyError("%s n'a pas de surnom n° %d" % (ident, n))
            return liste[n - 1]
        if forme in ("age", "naissance"):
            age = c("age")
            if isinstance(age, bool) or not isinstance(age, int):
                raise KeyError("%s n'a pas d'âge au registre" % ident)
            return age if forme == "age" else self.globale("annee") - age
        raise KeyError("forme « %s » inconnue pour un personnage" % forme)

    def valeur(self, m):
        prep, espace, cle, decalage, lettres = m.groups()
        if espace == "g":
            v = self.globale(cle)
        elif espace in ("lieu", "objet"):
            table = self.lieux if espace == "lieu" else self.objets
            ident, _, forme = cle.partition(".")
            if ident not in table:
                raise KeyError("%s « %s » inconnu" % (espace, ident))
            if forme not in ("", "court"):
                raise KeyError("forme « %s » inconnue pour un %s" % (forme, espace))
            v = self._champ(table, ident, forme or "nom")
            if not v:
                raise KeyError("%s « %s » n'a pas de forme « %s »" % (espace, ident, forme))
        else:
            ident, _, forme = cle.partition(".")
            v = self.personnage(ident, forme)
        if decalage:
            if isinstance(v, bool) or not isinstance(v, int):
                raise KeyError("« %s » n'est pas un nombre : pas de %s" % (cle, decalage))
            v += int(decalage)
        if lettres == "maj":
            v = str(v).upper()
        elif lettres:
            if isinstance(v, bool) or not isinstance(v, int):
                raise KeyError("« %s » n'est pas un nombre : pas de forme en lettres" % cle)
            v = en_lettres(v)
        if isinstance(v, list):
            raise KeyError("« %s » est une liste : citer un élément (%s.1)" % (cle, cle))
        return v if not prep else avec_preposition(prep, str(v))

    def texte(self, s):
        """La chaîne, références remplacées. Une chaîne faite d'une seule référence numérique rend un entier."""
        if "{" not in s:
            return s
        seul = REF.fullmatch(s)
        if seul:
            try:
                return self.valeur(seul)
            except KeyError as e:
                return self._erreur(e.args[0])
        def un(m):
            try:
                return str(self.valeur(m))
            except KeyError as e:
                return self._erreur(e.args[0])
        res = REF.sub(un, s)
        if "{" in res or "}" in res:
            self.defauts.append((self.ou, "accolade qui n'est pas une référence : « %s »" % s[:60]))
        return res

    def tout(self, v, ou=None):
        if ou is not None:
            self.ou = ou
        if isinstance(v, str):
            return self.texte(v)
        if isinstance(v, list):
            return [self.tout(x) for x in v]
        if isinstance(v, dict):
            return {k: self.tout(x) for k, x in v.items()}
        return v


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
        # Les fichiers tels qu'écrits (références non résolues) restent dans « brut » ; « fiches » est le texte résolu.
        self.brut, self.demandes_brut = self.fiches, self.demandes
        self.noms = Noms(self.brut)
        # Un personnage, un lieu ou un objet seulement demandé se cite déjà par {x} : son nom est lu dans la demande ouverte.
        for d in self.demandes_brut.values():
            for q in d.get("demandes", []) if isinstance(d, dict) else []:
                e = q.get("entree") if isinstance(q, dict) else None
                table = {"personnages": self.noms.persos, "lieux": self.noms.lieux, "objets": self.noms.objets}.get(q.get("registre")) if isinstance(q, dict) else None
                if table is not None and q.get("etat") == "ouverte" and isinstance(e, dict) and isinstance(e.get("id"), str) and "nom" in e and e["id"] not in table:
                    table[e["id"]] = e
                    self.noms.demandes.add(e["id"])
        self.fiches = {i: self.noms.tout(d, i) for i, d in self.brut.items()}
        self.demandes = {l: self.noms.tout(d, "demandes/" + l) for l, d in self.demandes_brut.items()}

    def registre(self, nom):
        """{id: entrée} du registre ; {} s'il manque."""
        f = self.fiches.get("reg." + nom)
        return {e["id"]: e for e in f["contenu"].get("entrees", []) if isinstance(e, dict) and "id" in e} if f else {}

    def contenu(self, ident):
        return self.fiches[ident]["contenu"]

    def par_sorte(self, *sortes_voulues):
        return [f for f in self.fiches.values() if f.get("sorte") in sortes_voulues]


# ---------------------------------------------------------------------- noms écrits en clair : les trouver, les convertir
HORS_NOMS = {"sources"}                                    # renvois à des documents extérieurs (la bible garde ses noms)
EPOQUE = {"a_verifier", "references_epoque"}                # faits de l'époque réelle : les noms s'y citent, les années y restent en clair
DEFINITIONS = {"reg.globales": {"valeur", "calcul"}, "reg.personnages": {"prenom", "famille", "surnoms", "court"}, "reg.lieux": {"court"}}
ENVELOPPE_FIXE = {"id", "parent", "enfants", "auteur", "format", "niveau", "sorte", "etat", "relu_par"}
ARTICLES = ("Le ", "La ", "Les ", "L'", "Un ", "Une ", "Des ")
ANNEE = re.compile(r"(?<![\w.:{+\-])(1[89]\d\d)(?!\w)")


def nom_de_carte(v, k):
    """Le nom d'un lieu qui vient de la carte (`monde/`) : il ne nous appartient pas, on n'y cherche pas de nom de personnage
    (« Moss Curing Yard » n'est pas le séchoir d'Isaiah Moss)."""
    return k == "nom" and "zone" in v and v.get("carte") not in (None, "à créer")


def nom_propre(nom):
    return isinstance(nom, str) and nom[:1].isupper() and not nom.startswith(ARTICLES)


def jetons(h):
    """{texte en clair: [(référence, propriétaire)]} : tout ce qui doit être cité et non écrit."""
    n, res = h.noms, {}
    def pose(texte, ref, qui):
        if isinstance(texte, str) and len(texte) >= 3 and "⟦" not in texte:
            res.setdefault(texte, []).append((ref, qui))
    for i, e in n.persos.items():
        if i in n.demandes:
            continue      # nom pas encore au registre : on ne le réclame pas dans les textes
        try:
            prenom, famille = n._champ(n.persos, i, "prenom"), n._champ(n.persos, i, "famille")
            nom, court = n._champ(n.persos, i, "nom"), n._champ(n.persos, i, "court")
            surnoms = n._champ(n.persos, i, "surnoms") or []
        except KeyError:
            continue
        if prenom and famille and nom == "%s %s" % (prenom, famille):
            pose("%s %s" % (prenom, famille), i + ".complet", i)
        if prenom:
            pose(prenom, i, i)
        elif nom_propre(nom):
            pose(nom, i, i)
        if famille:
            pose(famille, i + ".famille", i)
        if court:
            pose(court, i + ".court", i)
        for k, x in enumerate(surnoms):
            pose(x, "%s.surnom.%d" % (i, k + 1) if k else i + ".surnom", i)
    for i, e in n.lieux.items():
        if i in n.demandes:
            continue      # nom pas encore au registre : on ne le réclame pas dans les textes
        try:
            nom, court = n._champ(n.lieux, i, "nom"), n._champ(n.lieux, i, "court")
        except KeyError:
            continue
        if nom_propre(nom):
            pose(nom, "lieu:" + i, i)
        if court:
            pose(court, "lieu:%s.court" % i, i)
    for texte, cands in list(res.items()):
        if len(texte) >= 5 and texte.upper() != texte:
            res.setdefault(texte.upper(), []).extend((ref + ":maj", qui) for ref, qui in cands)
    for i, e in n.globales.items():
        v = e.get("valeur")
        if isinstance(v, str) and v not in res:
            pose(v, "g:" + i, i)
        elif isinstance(v, list):
            for k, x in enumerate(v):
                if x not in res:
                    pose(x, "g:%s.%d" % (i, k + 1), i)
    return res


def _motif(table):
    noms = sorted(table, key=len, reverse=True)
    return re.compile(r"(?<![\w{:.])(?:(d'|D'|de |De |qu'|Qu'|que |Que ))?(" + "|".join(re.escape(x) for x in noms) + r")(?!\w)") if noms else None


def annee_en_reference(h, an):
    n = h.noms
    try:
        annee, montee = n.globale("annee"), n.globale("annee_montee")
    except KeyError:
        return None
    if an == annee:
        return "{g:annee}"
    if an == montee:
        return "{g:annee_montee}"
    for cle, e in n.globales.items():
        if "calcul" in e and n.globale(cle) == an:
            return "{g:%s}" % cle
    return "{g:annee%+d}" % (an - annee)


def convertir_texte(h, s, table, motif, presents=(), sauf=None, annees=True):
    """La chaîne, noms et années en clair remplacés par leur référence. Ce qui est déjà une référence n'est pas touché."""
    def choisir(nom):
        cands = [c for c in table[nom] if c[1] != sauf]
        if not cands:
            return None
        for ref, qui in cands:
            if qui in presents:
                return ref
        return cands[0][0]
    def un(m):
        ref = choisir(m.group(2))
        if ref is None:
            return m.group(0)
        prep = {"d'": "de ", "D'": "De ", "de ": "de ", "De ": "De ", "qu'": "que ", "Qu'": "Que ", "que ": "que ", "Que ": "Que "}.get(m.group(1), "")
        return "{" + prep + ref + "}"
    def an(m):
        return annee_en_reference(h, int(m.group(1))) or m.group(0)
    morceaux, fin = [], 0
    for m in REF.finditer(s):
        morceaux.append((s[fin:m.start()], True))
        morceaux.append((m.group(0), False))
        fin = m.end()
    morceaux.append((s[fin:], True))
    res = ""
    for texte, libre in morceaux:
        if libre and texte:
            if motif:
                texte = motif.sub(un, texte)
            if annees:
                texte = "".join(ANNEE.sub(an, t) if k % 2 == 0 else t for k, t in enumerate(re.split(r"(\{[^}]*\})", texte)))
        res += texte
    return res


def textes(ident, d):
    """(chemin, clé, chaîne, entrée de registre) de chaque texte libre d'un fichier brut, hors identifiants de l'enveloppe et définitions."""
    definitions = DEFINITIONS.get(ident, set())
    def va(v, chemin, cle, entree):
        if isinstance(v, str):
            yield chemin, cle, v, entree
        elif isinstance(v, list):
            for k, x in enumerate(v):
                yield from va(x, "%s[%d]" % (chemin, k), cle, entree)
        elif isinstance(v, dict):
            if ident.startswith("reg.") and "id" in v and chemin.count("[") == 1:
                entree = v.get("id")
            for k, x in v.items():
                if k in HORS_NOMS or k in definitions or k == "id" or (chemin == "" and k in ENVELOPPE_FIXE) or nom_de_carte(v, k):
                    continue
                yield from va(x, chemin + "." + k, "a_verifier" if cle in EPOQUE or k in EPOQUE else k, entree)
    yield from va(d, "", None, None)


def convertir(h, ident, d):
    """Copie du fichier brut où les noms et les années en clair sont devenus des références ; nombre de chaînes changées."""
    table = jetons(h)
    motif = _motif(table)
    presents = d.get("personnages", []) if isinstance(d, dict) else []
    definitions = DEFINITIONS.get(ident, set())
    compte = [0]
    def va(v, cle, entree, racine):
        if isinstance(v, str):
            sauf = entree if ident in ("reg.personnages", "reg.lieux") else None
            r = convertir_texte(h, v, table, motif, presents, sauf, cle not in EPOQUE)
            compte[0] += r != v
            return r
        if isinstance(v, list):
            return [va(x, cle, entree, False) for x in v]
        if isinstance(v, dict):
            if ident.startswith("reg.") and "id" in v and not racine:
                entree = v.get("id")
            return {k: (x if k in HORS_NOMS or k in definitions or k == "id" or (racine and k in ENVELOPPE_FIXE) or nom_de_carte(v, k)
                        else va(x, "a_verifier" if cle in EPOQUE or k in EPOQUE else k, entree, False)) for k, x in v.items()}
        if isinstance(v, int) and not isinstance(v, bool) and cle in ("annee", "naissance") and 1800 <= v <= 1999:
            compte[0] += 1
            return annee_en_reference(h, v) or v
        return v
    return va(d, None, None, True), compte[0]


def en_clair(h):
    """(fichier, chemin, ce qui est écrit, référence à mettre) : noms, données globales et années écrits au lieu d'être cités."""
    table = jetons(h)
    motif = _motif(table)
    fichiers = list(h.brut.items()) + [("demandes/" + l, d) for l, d in h.demandes_brut.items()]
    try:
        absence = re.compile(r"(?<!\w)" + en_lettres(h.noms.globale("absence_ans")) + r" (ans|années|hivers|peaux|étiquettes)(?!\w)", re.I)
    except KeyError:
        absence = None
    for ident, d in fichiers:
        for chemin, cle, s, entree in textes(ident, d):
            nu = REF.sub(" ", s)
            if motif:
                for m in motif.finditer(nu):
                    cands = [c for c in table[m.group(2)] if not (ident in ("reg.personnages", "reg.lieux") and c[1] == entree)]
                    if cands:
                        yield ident, chemin, m.group(2), "{" + cands[0][0] + "}"
            for m in ([] if cle in EPOQUE else ANNEE.finditer(nu)):
                yield ident, chemin, m.group(1), annee_en_reference(h, int(m.group(1))) or "{g:annee…}"
            if absence and ident != "reg.globales":
                for m in absence.finditer(nu):
                    yield ident, chemin, m.group(0), "{g:absence_ans:lettres} " + m.group(1)


def charger(nom="dernieres_peaux"):
    return Histoire(nom)


def histoires():
    return sorted(d.name for d in RACINE.iterdir() if d.is_dir() and (d / "registres").is_dir())
