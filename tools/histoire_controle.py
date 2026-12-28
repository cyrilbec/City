#!/usr/bin/env python3
"""Contrôle de cohérence de l'histoire (monde/histoire/<histoire>/), sans dépendance extérieure et sans lancer Unreal.

    python tools/histoire_controle.py                 # tout ; code 1 s'il y a un défaut, et tous les défauts sont listés
    python tools/histoire_controle.py tableau         # tableau de bord : fiches par sorte, par chapitre et par niveau de détail
    python tools/histoire_controle.py budget          # heures écrites et visées, par chapitre et par zone
    python tools/histoire_controle.py questions       # questions ouvertes pour l'auteur
    python tools/histoire_controle.py demandes        # demandes des lots aux registres
    python tools/histoire_controle.py --histoire <nom> ...

Ce qu'il vérifie et ce qu'il ne peut pas juger : monde/histoire/LISEZMOI.md, « Le contrôle ». Les lettres en tête de ligne
(F format, H hiérarchie, R renvois, O ordre et variables, M morts, S savoirs, P préparations, B ballot, E enfants et limites,
C séquences filmées, X contraintes, D durées, L lots et passes) disent quelle règle a parlé.
"""
import argparse
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commun import donnees, histoire as H   # noqa: E402

INF = (10 ** 6, 0, 0, 0)
DEBUT = (-10, 0, 0, 0)
COND_SEULES = ("vivant", "mort", "fait", "pas_fait", "sait", "tous", "un", "non")
MOTS = [(r"\bviol(s|é|ée|és|ées|er|eur|eurs)?\b", "viol : ni jouable ni montré"), (r"\b(magie|magique|sortil[eè]ge|sorci[eè]re?s?|envo[uû]t\w*|fant[oô]mes?|revenants?|loups?-garous?|vaudou|zombis?)\b", "ni magie ni créatures")]
NIVEAU_ETAT = None


class Controle:
    def __init__(self, nom):
        self.h = H.charger(nom)
        self.defauts, self.notes, self.avis = [], [], []
        self.s = H.sortes()
        h = self.h
        self.persos, self.lieux, self.objets = h.registre("personnages"), h.registre("lieux"), h.registre("objets")
        self.variables, self.savoirs, self.contraintes = h.registre("variables"), h.registre("savoirs"), h.registre("contraintes")
        self.production, self.sequences, self.questions = h.registre("production"), h.registre("sequences"), h.registre("questions")
        self.lots = h.registre("lots")
        self.preps = {e["id"]: e for e in h.fiches.get("reg.preparations", {}).get("contenu", {}).get("entrees", []) if "id" in e}
        self.attente = {}                      # registre -> ids proposés par une demande ouverte
        self.renvois = {}                      # id de fichier -> [(définition, valeur, chemin)]

    def defaut(self, lettre, ou, texte):
        self.defauts.append("%s  %-22s %s" % (lettre, ou, texte))

    def note(self, texte):
        self.notes.append(texte)

    # ------------------------------------------------------------------ F : format
    def format(self):
        h, s = self.h, self.s
        for f, raison in h.illisibles:
            self.defaut("F", f.name, "illisible : " + raison)
        for ident, f, autre in h.doublons:
            self.defaut("F", ident, "deux fichiers portent cet identifiant : %s et %s" % (f.name, autre.name))
        for lot, d in h.demandes.items():
            df, rv = H.valider(d, "demande")
            for x in df:
                self.defaut("F", "demandes/" + lot, x)
            if not df:
                self.renvois["demandes/" + lot] = rv
                if d["lot"] != lot:
                    self.defaut("F", "demandes/" + lot, "le fichier doit porter le nom de son lot (%s)" % d["lot"])
                for q in d["demandes"]:
                    if q["etat"] == "ouverte":
                        if "id" in q["entree"]:
                            self.attente.setdefault(q["registre"], set()).add(q["entree"]["id"])
                        self.note("demande ouverte de %s : %s (%s) pour %s" % (lot, q["id"], q["registre"], q["pour"]))
        for ident, d in h.fiches.items():
            df, rv = H.valider(d, "enveloppe")
            if df:
                for x in df:
                    self.defaut("F", ident, x)
                continue
            if h.chemins[ident].name != ident + ".json":
                self.defaut("F", ident, "le fichier doit s'appeler %s.json (il s'appelle %s)" % (ident, h.chemins[ident].name))
            if d["sorte"] not in s["niveaux"][d["niveau"]]:
                self.defaut("F", ident, "la sorte « %s » n'existe pas au niveau « %s »" % (d["sorte"], d["niveau"]))
                continue
            df, rv2 = H.valider(d["contenu"], s["schema"][d["sorte"]], "contenu")
            for x in df:
                self.defaut("F", ident, x)
            self.renvois[ident] = rv + rv2
            prefixe = {"fiche": s["prefixe"].get(d["sorte"]), "registre": "reg"}.get(d["niveau"], "dp")
            if ident.split(".")[0] != prefixe:
                self.defaut("F", ident, "un fichier de sorte « %s » a un identifiant en « %s. »" % (d["sorte"], prefixe))

    # ------------------------------------------------------------------ H : hiérarchie
    def hierarchie(self):
        h = self.h
        attendu = self.s["parent"]
        for ident, d in h.fiches.items():
            if ident not in self.renvois:
                continue
            niveau = d["niveau"]
            if attendu[niveau] is None:
                if d["parent"] is not None or (d["enfants"] and niveau != "histoire"):
                    self.defaut("H", ident, "une fiche ou un registre n'a ni parent ni enfants")
            else:
                p = h.fiches.get(d["parent"])
                if p is None:
                    self.defaut("H", ident, "parent « %s » introuvable" % d["parent"])
                else:
                    if p["niveau"] != attendu[niveau]:
                        self.defaut("H", ident, "le parent d'un « %s » est un « %s », pas un « %s »" % (niveau, attendu[niveau], p["niveau"]))
                    if ident not in p["enfants"]:
                        self.defaut("H", ident, "son parent %s ne le compte pas parmi ses enfants" % d["parent"])
                    if not ident.startswith(d["parent"] + ".") or ident.count(".") != d["parent"].count(".") + 1:
                        self.defaut("H", ident, "l'identifiant d'un enfant est celui du parent plus un segment (%s.…)" % d["parent"])
            if len(set(d["enfants"])) != len(d["enfants"]):
                self.defaut("H", ident, "un enfant est cité deux fois")
            for e in d["enfants"]:
                if e in h.fiches:
                    if h.fiches[e].get("parent") != ident:
                        self.defaut("H", ident, "son enfant %s se dit fils de %s" % (e, h.fiches[e].get("parent")))
                elif e in self.sequences:
                    if self.sequences[e]["chapitre"] != ident:
                        self.defaut("H", ident, "la séquence %s est rangée au registre sous %s" % (e, self.sequences[e]["chapitre"]))
                else:
                    self.defaut("H", ident, "enfant « %s » : ni fichier, ni séquence du registre" % e)
        for q, e in self.sequences.items():
            c = h.fiches.get(e["chapitre"])
            if c is None or q not in c["enfants"]:
                self.defaut("H", q, "séquence du registre absente des enfants de son chapitre %s" % e["chapitre"])
        # remontée : ce qu'un nœud cite, son parent le cite aussi
        for ident, d in h.fiches.items():
            if d.get("niveau") in ("etape", "moment") and d.get("parent") in h.fiches and ident in self.renvois:
                p = h.fiches[d["parent"]]
                for cle in ("personnages", "lieux"):
                    manque = set(d[cle]) - set(p.get(cle, []))
                    if manque:
                        self.defaut("H", ident, "%s absents du parent %s : %s" % (cle, d["parent"], ", ".join(sorted(manque))))
                for cle in ("prepare", "paie"):
                    manque = set(d[cle]) - set(p.get(cle, []))
                    if manque:
                        self.defaut("P", ident, "« %s » %s sans que le parent %s le dise" % (cle, ", ".join(sorted(manque)), d["parent"]))

    # ------------------------------------------------------------------ R : renvois
    def carte(self):
        lus = {"points": {e["id"] for e in donnees.points_interet()}, "villages": {e["id"] for e in donnees.villages()}}
        iles = donnees.iles_large() or {}
        lus["iles"] = {e["id"] for e in iles.get("iles", [])}
        lus["secteurs"] = {s["id"] for f in donnees.ZONES.glob("*/zone.json") for s in H.lire(f)["secteurs"]}
        return lus

    def existe(self, definition, v):
        h = self.h
        table = {"perso": self.persos, "lieu": self.lieux, "prod": self.production, "contrainte": self.contraintes, "savoir": self.savoirs,
                 "objet": self.objets, "question": self.questions, "lot": self.lots, "prep": self.preps}
        nom = {"perso": "personnages", "lieu": "lieux", "prod": "production", "contrainte": "contraintes", "savoir": "savoirs", "objet": "objets",
               "question": "questions", "prep": "preparations"}
        if definition == "perso" and v == "joueur":             # le joueur compte comme quelqu'un dans les savoirs
            return True
        if definition in table:
            return v in table[definition] or v in self.attente.get(nom.get(definition), ())
        if definition in ("noeud", "identifiant"):
            return v in h.fiches or v in self.sequences
        if definition == "variable":
            if v in self.variables or v in self.attente.get("variables", ()):
                return True
            tete, _, reste = v.partition(".")
            if tete == "mort":
                return reste in self.persos
            if tete == "fait":
                return reste in h.fiches or reste in self.sequences
            if tete == "sait":
                qui, _, quoi = reste.partition(".")
                return (qui in self.persos or qui == "joueur") and quoi in self.savoirs
            return False
        return True

    def renvois_existent(self):
        mots = {"perso": "personnage", "lieu": "lieu", "prod": "besoin de production", "contrainte": "contrainte", "savoir": "savoir", "objet": "objet",
                "question": "question", "lot": "lot", "prep": "préparation", "noeud": "nœud", "identifiant": "fichier", "variable": "variable"}
        for ident, rv in self.renvois.items():
            vus = set()
            for definition, v, chemin in rv:
                if definition in mots and (definition, v) not in vus and not self.existe(definition, v):
                    vus.add((definition, v))
                    self.defaut("R", ident, "%s « %s » inconnu (%s)" % (mots[definition], v, chemin))
        carte = self.carte()
        for i, e in self.lieux.items():
            if e["carte"] == "à créer":
                if "a_creer" not in e:
                    self.defaut("R", "reg.lieux", "%s : lieu à créer sans bloc « a_creer »" % i)
            elif i not in carte[e["carte"]]:
                self.defaut("R", "reg.lieux", "%s : absent de monde/ (%s)" % (i, e["carte"]))
            if "dans" in e and e["dans"] not in self.lieux:
                self.defaut("R", "reg.lieux", "%s : « dans » %s inconnu" % (i, e["dans"]))
        for i, e in self.persos.items():
            for cle in ("remplacant",):
                if cle in e and e[cle] not in self.persos:
                    self.defaut("R", "reg.personnages", "%s : remplaçant %s inconnu" % (i, e[cle]))
            if e["enfant"] and e["mortel"]:
                self.defaut("E", "reg.personnages", "%s : un enfant ne peut pas être mortel" % i)
            if e["mortel"] != (e["tuable_des"] is not None):
                self.defaut("M", "reg.personnages", "%s : « mortel » et « tuable_des » se contredisent" % i)
            if not e["mortel"] and not e["enfant"] and e["sorte"] not in ("mort_avant", "bete") and "protege" not in e:
                self.defaut("M", "reg.personnages", "%s : ne peut pas mourir, sans que « protege » dise pourquoi" % i)
        for ident, d in self.h.fiches.items():
            if d.get("niveau") != "fiche" or ident not in self.renvois:
                continue
            cle = ident.split(".", 1)[1]
            table = {"personnage": self.persos, "lieu": self.lieux, "objet": self.objets}.get(d["sorte"])
            if table is not None:
                if cle not in table:
                    self.defaut("R", ident, "fiche d'un %s absent du registre" % d["sorte"])
                elif table[cle].get("fiche") != ident:
                    self.defaut("R", ident, "le registre ne renvoie pas à cette fiche (« fiche » de %s)" % cle)
            if d["sorte"] == "lieu" and cle in self.lieux and d["contenu"]["carte"] != cle:
                self.defaut("R", ident, "« carte » doit redire l'identifiant du lieu")
        for table, nom in ((self.persos, "personnages"), (self.lieux, "lieux"), (self.objets, "objets")):
            for i, e in table.items():
                if "fiche" in e and e["fiche"] not in self.h.fiches:
                    self.defaut("R", "reg." + nom, "%s : fiche %s introuvable" % (i, e["fiche"]))

    # ------------------------------------------------------------------ rang d'un nœud dans l'histoire
    def rangs(self):
        h = self.h
        self.rang = {}
        racine = next((d for d in h.fiches.values() if d.get("niveau") == "histoire"), None)
        if racine is None:
            self.defaut("H", "—", "pas de fichier de niveau « histoire »")
            return
        self.rang[racine["id"]] = (-1, 0, 0, 0)
        chapitres = [c for c in racine["enfants"] if h.fiches.get(c, {}).get("sorte") == "chapitre"]
        ci = {c: n for n, c in enumerate(chapitres)}
        for c, n in ci.items():
            self.rang[c] = (n, 0, 0, 0)
        for q, e in self.sequences.items():
            if e["chapitre"] in ci:
                self.rang[q] = (ci[e["chapitre"]], e["ordre"], 0, 0)
        for z in (c for c in racine["enfants"] if h.fiches.get(c, {}).get("sorte") == "zone_libre"):
            ouverts = [ci[c] for c in h.fiches[z]["contenu"].get("ouverte_pendant", []) if c in ci]
            self.rang[z] = (min(ouverts) if ouverts else 0, 0, 0, 0)
        for _ in range(3):                                   # quêtes hors du fil : juste après ce qu'elles exigent
            for q in h.par_sorte("quete_secondaire", "rencontre"):
                if q["id"] in self.sequences or q.get("parent") not in self.rang:
                    continue
                base = (self.rang[q["parent"]][0], 0.5, 0, 0)
                for n in self.faits_exiges(q.get("conditions", [])):
                    r = self.rang.get(".".join(n.split(".")[:3]))
                    if r and (r[0], r[1] + 0.5, 0, 0) > base:
                        base = (r[0], r[1] + 0.5, 0, 0)
                self.rang[q["id"]] = base
        for d in sorted(h.fiches.values(), key=lambda d: d["id"].count(".")):
            if d.get("niveau") in ("etape", "moment") and d.get("parent") in self.rang and d["parent"] in h.fiches:
                r = list(self.rang[d["parent"]])
                freres = h.fiches[d["parent"]]["enfants"]
                r[2 if d["niveau"] == "etape" else 3] = freres.index(d["id"]) + 1 if d["id"] in freres else 99
                self.rang[d["id"]] = tuple(r)

    def faits_exiges(self, conditions):
        res = []
        for c in conditions:
            if isinstance(c, dict):
                if "fait" in c and len(c) == 1:
                    res.append(c["fait"])
                if "tous" in c:
                    res += self.faits_exiges(c["tous"])
        return res

    def r(self, ident):
        return self.rang.get(ident, INF)

    def quete_de(self, ident):
        return ".".join(ident.split(".")[:3])

    # ------------------------------------------------------------------ O : lectures et écritures
    def parcours(self, v, chemin=()):
        """Rend (genre, objet, chemin) pour chaque condition et chaque effet trouvés dans la valeur."""
        if isinstance(v, list):
            for n, e in enumerate(v):
                yield from self.parcours(e, chemin + (n,))
        elif isinstance(v, dict):
            cles = set(v)
            if {"var", "op", "valeur"} <= cles:
                yield ("lit", v, chemin)
            elif len(cles) == 1 and next(iter(cles)) in COND_SEULES and not isinstance(v.get("sait"), list):
                yield ("lit", v, chemin)
            elif cles & {"ecrit", "ajoute", "tue", "apprend"} and not (cles - {"ecrit", "ajoute", "tue", "apprend", "valeur", "de", "si", "quoi"}):
                yield ("ecrit", v, chemin)
            for k, e in v.items():
                yield from self.parcours(e, chemin + (k,))

    @staticmethod
    def var_lue(c):
        if "var" in c:
            return c["var"]
        if "vivant" in c or "mort" in c:
            return "mort." + (c.get("vivant") or c.get("mort"))
        if "fait" in c:
            return "fait." + c["fait"]
        if "sait" in c:
            return "sait.%s.%s" % (c["sait"]["qui"], c["sait"]["quoi"])
        return None

    @staticmethod
    def var_ecrite(e):
        if "ecrit" in e:
            return e["ecrit"]
        if "ajoute" in e:
            return e["ajoute"]
        if "tue" in e:
            return "mort." + e["tue"]
        return "sait.%s.%s" % (e["apprend"]["qui"], e["apprend"]["quoi"])

    def variables_ordre(self):
        h = self.h
        ecrit = {}                                            # variable -> [(rang, source, certain)]
        def pose(var, rang, source, certain=False):
            ecrit.setdefault(var, []).append((rang, source, certain))
        for v, e in self.variables.items():
            if e.get("initiale"):
                pose(v, DEBUT, "début")
            for n in e.get("ecrite_par", []):
                pose(v, self.r(n), n)
        for q, e in self.sequences.items():
            pose("fait." + q, self.r(q), q, e["obligation"] == "obligé")
            for v in e.get("ecrit", []):
                pose(v, self.r(q), q)
        for p, e in self.persos.items():
            if e["tuable_des"]:
                pose("mort." + p, self.r(e["tuable_des"]), "le joueur, à partir de " + e["tuable_des"])
        for s, e in self.savoirs.items():
            for qui in e["sus_au_depart"]:
                pose("sait.%s.%s" % (qui, s), DEBUT, "début", True)
            for a in e["appris"]:
                certain = "si" not in a and self.sequences.get(self.quete_de(a["noeud"]), {}).get("obligation") == "obligé"
                pose("sait.%s.%s" % (a["qui"], s), self.r(a["noeud"]), a["noeud"], certain)
                if a["qui"] in e.get("jamais", []):
                    self.defaut("S", "reg.savoirs", "%s : %s ne doit jamais le savoir, et l'apprend en %s" % (s, a["qui"], a["noeud"]))
        lus = []
        for ident, d in h.fiches.items():
            if ident not in self.renvois:
                continue
            noeud = d["niveau"] in ("histoire", "chapitre", "quete", "etape", "moment")
            rang = self.r(ident) if noeud else INF
            if noeud:
                pose("fait." + ident, rang, ident, self.certain(ident))
            for genre, o, chemin in self.parcours(d):
                if genre == "lit":
                    v = self.var_lue(o)
                    if v:
                        lus.append((v, ident, rang, o))
                else:
                    v = self.var_ecrite(o)
                    sur = chemin[:1] == ("effets",) and "si" not in o and self.certain(ident)
                    pose(v, rang, ident, sur)
                    self.valeur_permise(ident, o.get("ecrit"), o.get("valeur"))
                    if "tue" in o:
                        p = self.persos.get(o["tue"], {})
                        if p.get("enfant"):
                            self.defaut("E", ident, "un effet tue %s, qui est un enfant" % o["tue"])
                        elif p and not p["mortel"]:
                            self.defaut("M", ident, "un effet tue %s, que le jeu protège" % o["tue"])
                        elif p and self.r(p["tuable_des"]) > rang:
                            self.defaut("M", ident, "%s meurt ici, avant le nœud où le registre le dit tuable (%s)" % (o["tue"], p["tuable_des"]))
                    if "apprend" in o:
                        s = self.savoirs.get(o["apprend"]["quoi"], {})
                        if o["apprend"]["qui"] in s.get("jamais", []):
                            self.defaut("S", ident, "%s ne doit jamais savoir « %s »" % (o["apprend"]["qui"], o["apprend"]["quoi"]))
                        elif s and not any(a["qui"] == o["apprend"]["qui"] and ident.startswith(a["noeud"]) for a in s["appris"]):
                            self.defaut("S", ident, "%s apprend « %s » ici, ce que le registre des savoirs ne prévoit pas" % (o["apprend"]["qui"], o["apprend"]["quoi"]))
        self.ecrit = ecrit
        for v, ident, rang, o in lus:
            if "var" in o:
                self.valeur_permise(ident, v, o["valeur"], o["op"])
            if "pas_fait" in o:
                continue
            if v.startswith("mort.") and v[5:] in self.persos and not self.persos[v[5:]]["mortel"]:
                self.defaut("M", ident, "condition sur la mort de %s, qui ne peut pas mourir" % v[5:])
                continue
            sources = ecrit.get(v, [])
            if not sources:
                self.defaut("O", ident, "la variable « %s » est lue et n'est écrite nulle part" % v)
            elif any(a.get("sorte") == "zone_libre" for a in self.ascendants(ident)):
                continue                                      # hors du fil : jouable à tout moment, l'ordre ne se juge pas
            elif any(str(s[1]).startswith(ident + ".") for s in sources):
                continue                                      # écrite par un enfant du nœud : la lecture est une variante du parent
            elif min(s[0] for s in sources) > rang:
                premier = min(sources)
                self.defaut("O", ident, "la variable « %s » est lue ici avant d'avoir pu être écrite (au plus tôt en %s)" % (v, premier[1]))

    def valeur_permise(self, ident, var, valeur, op="="):
        e = self.variables.get(var)
        if not e:
            return
        permis = e["valeurs"]
        valeurs = valeur if op in ("dans", "hors") and isinstance(valeur, list) else [valeur]
        for x in valeurs:
            if isinstance(permis, list) and x not in permis:
                self.defaut("O", ident, "« %s » ne prend pas la valeur %r (permis : %s)" % (var, x, ", ".join(map(str, permis))))
            elif permis == "booléen" and not isinstance(x, bool):
                self.defaut("O", ident, "« %s » est un booléen, pas %r" % (var, x))
            elif permis == "entier" and (isinstance(x, bool) or not isinstance(x, int)):
                self.defaut("O", ident, "« %s » est un entier, pas %r" % (var, x))

    def certain(self, ident):
        """Vrai si le nœud se joue à coup sûr quand le joueur avance : obligé, sans condition, et ses parents aussi."""
        h = self.h
        while ident in h.fiches:
            d = h.fiches[ident]
            if d["niveau"] in ("histoire", "chapitre"):
                return d["sorte"] != "zone_libre"
            if d.get("conditions"):
                return False
            if d["niveau"] in ("quete", "etape") and d["contenu"].get("obligation") != "obligé":
                return False
            ident = d["parent"]
        return False

    def ascendants(self, ident):
        h = self.h
        while ident in h.fiches:
            yield h.fiches[ident]
            ident = h.fiches[ident].get("parent")

    # ------------------------------------------------------------------ M : un mort n'agit pas
    def morts(self):
        h = self.h
        for ident, d in h.fiches.items():
            if d.get("niveau") not in ("quete", "etape", "moment") or ident not in self.renvois:
                continue
            rang = self.r(ident)
            for p in d["personnages"]:
                e = self.persos.get(p)
                if not e or not e["mortel"] or e["tuable_des"] == ident or ident.startswith(e["tuable_des"] + ".") or self.r(e["tuable_des"]) >= rang:
                    continue
                garde = False
                for a in self.ascendants(ident):
                    if p in a.get("si_mort", {}) or any(c == {"vivant": p} for c in self.aplat(a.get("conditions", []))):
                        garde = True
                if not garde:
                    self.defaut("M", ident, "%s peut être mort ici (tuable depuis %s) : ni condition « vivant », ni « si_mort »" % (p, e["tuable_des"]))
            for p, quoi in d.get("si_mort", {}).items():
                if p not in self.persos:
                    self.defaut("R", ident, "si_mort : personnage « %s » inconnu" % p)
                elif not self.persos[p]["mortel"]:
                    self.defaut("M", ident, "si_mort prévu pour %s, qui ne peut pas mourir" % p)
                if not quoi:
                    self.defaut("M", ident, "si_mort de %s : dire le remplaçant, la variante ou comment la scène tient sans lui" % p)
                if "remplacant" in quoi and quoi["remplacant"] not in d["personnages"]:
                    self.defaut("M", ident, "le remplaçant %s de %s n'est pas parmi les personnages du nœud" % (quoi["remplacant"], p))

    def aplat(self, conditions):
        for c in conditions:
            yield c
            if isinstance(c, dict) and "tous" in c:
                yield from self.aplat(c["tous"])

    # ------------------------------------------------------------------ S : personne ne sait avant d'apprendre
    def savoirs_ordre(self):
        h = self.h
        def suppositions(v, garde):
            if isinstance(v, list):
                for e in v:
                    yield from suppositions(e, garde)
            elif isinstance(v, dict):
                g = garde + ([v["si"]] if isinstance(v.get("si"), dict) else [])
                for s in v.get("suppose", []) if isinstance(v.get("suppose"), list) else []:
                    yield s, g
                for k, e in v.items():
                    if k != "suppose":
                        yield from suppositions(e, g)
        for ident, d in h.fiches.items():
            if d.get("niveau") != "moment" or ident not in self.renvois:
                continue
            rang = self.r(ident)
            gardes_noeud = [c for a in self.ascendants(ident) for c in self.aplat(a.get("conditions", []))]
            for s, garde in suppositions(d["contenu"], []):
                if not isinstance(s, dict) or s.get("quoi") not in self.savoirs:
                    continue
                var = "sait.%s.%s" % (s["qui"], s["quoi"])
                if {"sait": s} in list(self.aplat(garde)) + gardes_noeud:
                    continue
                sources = [x for x in self.ecrit.get(var, []) if x[2] and (x[0] < rang or x[1] == ident and x[0] == rang)]
                if not sources:
                    quand = [x[1] for x in self.ecrit.get(var, [])]
                    self.defaut("S", ident, "%s parle comme s'il savait « %s » : rien ne garantit qu'il l'ait appris avant (%s)" % (
                        s["qui"], s["quoi"], "appris en " + ", ".join(quand) + ", pas à coup sûr" if quand else "il ne l'apprend nulle part"))
        for d in h.par_sorte("personnage"):
            p = d["id"].split(".", 1)[1]
            for s in d["contenu"].get("sait", []):
                e = self.savoirs.get(s["quoi"])
                if not e:
                    continue
                if s["depuis"] == "toujours":
                    if p not in e["sus_au_depart"]:
                        self.defaut("S", d["id"], "dit savoir « %s » depuis toujours ; le registre ne le compte pas parmi ceux qui savent au départ" % s["quoi"])
                elif not any(a["qui"] == p and a["noeud"] == s["depuis"] for a in e["appris"]):
                    self.defaut("S", d["id"], "dit apprendre « %s » en %s ; le registre des savoirs ne le dit pas" % (s["quoi"], s["depuis"]))
            for s, e in self.savoirs.items():
                if (p in e["sus_au_depart"] or any(a["qui"] == p for a in e["appris"])) and not any(x["quoi"] == s for x in d["contenu"].get("sait", [])):
                    self.defaut("S", d["id"], "le registre dit qu'il sait « %s » ; la fiche ne le reprend pas" % s)

    # ------------------------------------------------------------------ P : préparations et paiements
    def preparations(self):
        h = self.h
        reg = h.fiches.get("reg.preparations")
        if not reg:
            return
        ecarts = {(e["prep"], e["sequence"], e["sens"]) for e in reg["contenu"].get("ecarts_connus", [])}
        for e in reg["contenu"].get("ecarts_connus", []):
            self.note("préparation %s, séquence %s (%s) : les deux tableaux de la bible ne disent pas la même chose, question %s" % (e["prep"], e["sequence"], e["sens"], e["question"]))
        for p, e in self.preps.items():
            if min(self.r(n) for n in e["pose"]) >= max(self.r(n) for n in e["paie"]):
                self.defaut("P", p, "aucun paiement ne vient après une pose")
            for n in e["paie"]:
                if not any(self.r(x) < self.r(n) for x in e["pose"]):
                    self.defaut("P", p, "payée en %s avant d'avoir été posée" % n)
        vus = set()
        for sens in ("prepare", "paie"):
            cle = "pose" if sens == "prepare" else "paie"
            dit_registre = {(p, n) for p, e in self.preps.items() for n in e[cle]}
            dit_noeuds = {(p, q) for q, e in self.sequences.items() for p in e[sens]}
            dit_noeuds |= {(p, d["id"]) for d in h.par_sorte("quete_principale", "quete_secondaire", "rencontre") if d["id"] not in self.sequences and d["id"] in self.renvois for p in d[sens]}
            for p, n in sorted(dit_registre ^ dit_noeuds):
                if (p, n, cle) in ecarts:
                    vus.add((p, n, cle))
                elif (p, n) in dit_registre:
                    self.defaut("P", p, "le registre des préparations la dit %s en %s ; la séquence ne le dit pas" % ("posée" if cle == "pose" else "payée", n))
                else:
                    self.defaut("P", p, "%s la dit %s ; le registre des préparations ne le dit pas" % (n, "posée" if cle == "pose" else "payée"))
        for x in sorted(ecarts - vus):
            self.defaut("P", x[0], "écart connu qui n'en est plus un (%s, %s) : l'ôter du registre" % (x[1], x[2]))
        for d in h.par_sorte("quete_principale", "quete_secondaire", "rencontre"):
            if d["id"] in self.renvois and d["enfants"] and all(c in h.fiches for c in d["enfants"]):
                for sens in ("prepare", "paie"):
                    sous = {p for c in d["enfants"] for p in h.fiches[c].get(sens, [])}
                    for p in sorted(set(d[sens]) - sous):
                        self.defaut("P", d["id"], "« %s » %s : aucune de ses étapes ne le fait" % (sens, p))
            for sens in ("prepare", "paie"):
                pass
        for d in h.par_sorte("etape"):
            if d["id"] in self.renvois and d["enfants"] and all(c in h.fiches for c in d["enfants"]):
                for sens in ("prepare", "paie"):
                    sous = {p for c in d["enfants"] for p in h.fiches[c].get(sens, [])}
                    for p in sorted(set(d[sens]) - sous):
                        self.defaut("P", d["id"], "« %s » %s : aucun de ses moments ne le fait" % (sens, p))

    # ------------------------------------------------------------------ registre des séquences contre les fichiers
    def sequences_fichiers(self):
        for q, e in self.sequences.items():
            d = self.h.fiches.get(q)
            if not d or q not in self.renvois:
                continue
            c = d["contenu"]
            for nom, a, b in (("titre", d["titre"], e["titre"]), ("numéro", c.get("numero"), e["numero"]), ("obligation", c.get("obligation"), e["obligation"]),
                              ("lieux", set(d["lieux"]), set(e["lieux"])), ("personnages", set(d["personnages"]), set(e["personnages"])),
                              ("prepare", set(d["prepare"]), set(e["prepare"])), ("paie", set(d["paie"]), set(e["paie"])),
                              ("durée", d.get("duree"), e["duree"]), ("nœud", c.get("noeud"), e.get("noeud"))):
                if a != b:
                    dit = lambda x: ", ".join(sorted(x)) if isinstance(x, set) else x
                    self.defaut("R", q, "%s : le fichier dit « %s », le registre des séquences « %s »" % (nom, dit(a), dit(b)))
            ecrites = {self.var_ecrite(o) for x in self.h.fiches.values() if x["id"].startswith(q) for g, o, _ in self.parcours(x) if g == "ecrit"}
            for v in e.get("ecrit", []):
                if d["etat"] not in ("à écrire", "fiche courte") and v not in ecrites:
                    self.defaut("O", q, "le registre annonce qu'elle écrit « %s » ; aucun de ses fichiers ne le fait" % v)
            for v in sorted(ecrites):
                if v in self.variables and v not in e.get("ecrit", []) and not v.startswith(("mort.", "sait.", "fait.")):
                    self.defaut("O", q, "elle écrit « %s » sans que le registre des séquences l'annonce (« ecrit »)" % v)

    # ------------------------------------------------------------------ B : le compte du ballot
    def ballot(self):
        reg = self.h.fiches.get("reg.economie")
        if not reg or "reg.economie" not in self.renvois:
            return
        c = reg["contenu"]
        mouv = {}
        for m in c["mouvements"]:
            if m["sequence"] not in self.sequences and m["sequence"] not in self.h.fiches:
                continue
            for x in m["mouvements"]:
                if (m["sequence"], x["id"]) in mouv:
                    self.defaut("B", "reg.economie", "mouvement %s déclaré deux fois pour %s" % (x["id"], m["sequence"]))
                mouv[(m["sequence"], x["id"])] = x
        # mouvements seulement demandés (demande « economie » ouverte) : acceptés en attendant l'intégrateur
        dem = {}
        for lot, dd in self.h.demandes.items():
            for q in dd.get("demandes", []) if "demandes/" + lot in self.renvois else []:
                e = q["entree"]
                if q["registre"] == "economie" and q["etat"] == "ouverte" and isinstance(e.get("sequence"), str) and isinstance(e.get("mouvements"), list):
                    for x in e["mouvements"]:
                        if isinstance(x, dict) and isinstance(x.get("id"), str) and isinstance(x.get("courantes"), int) and isinstance(x.get("annees"), int):
                            if (e["sequence"], x["id"]) in mouv:
                                self.defaut("B", "demandes/" + lot, "%s : le mouvement « %s » est déjà au registre pour %s" % (q["id"], x["id"], e["sequence"]))
                            else:
                                dem[(e["sequence"], x["id"])] = dict(x, lot=lot, demande=q["id"])
                        else:
                            self.defaut("B", "demandes/" + lot, "%s : un mouvement demandé porte « id », « quoi », « courantes » et « annees »" % q["id"])
        self.mouv, self.mouv_dem, self.chemins_ref = mouv, dem, c["chemins"]
        annees = {i: e for i, e in self.objets.items() if e["sorte"] == "annee"}
        if len(annees) != c["depart"]["annees"]:
            self.defaut("B", "reg.objets", "%d années au registre des objets, %d au départ du ballot" % (len(annees), c["depart"]["annees"]))
        for ch in c["chemins"]:
            ou = "chemin " + ch["id"]
            courantes, dedans, dehors = c["depart"]["courantes"], set(annees), {}
            attendu = {a["fin_de"]: a for a in ch["attendu"]}
            vus, dernier = set(), DEBUT
            def bilan(chapitre):
                a = attendu.get(chapitre)
                if a and chapitre not in vus:
                    vus.add(chapitre)
                    if (courantes, len(dedans)) != (a["courantes"], a["annees"]):
                        self.defaut("B", ou, "fin de %s : %d courantes et %d années, la bible en annonce %d et %d" % (chapitre, courantes, len(dedans), a["courantes"], a["annees"]))
            chapitre = None
            for pas in ch["pas"]:
                m = mouv.get((pas["sequence"], pas["mouvement"]))
                if m is None:
                    self.defaut("B", ou, "%s : mouvement « %s » non déclaré pour cette séquence" % (pas["sequence"], pas["mouvement"]))
                    continue
                rang = self.r(pas["sequence"])
                if rang < dernier and rang[0] < dernier[0]:
                    self.defaut("B", ou, "%s vient après une séquence d'un chapitre suivant" % pas["sequence"])
                dernier = max(dernier, rang)
                nouveau = ".".join(pas["sequence"].split(".")[:2])
                if chapitre and nouveau != chapitre:
                    bilan(chapitre)
                chapitre = nouveau
                courantes += m["courantes"]
                if "reste_courantes" in m:
                    courantes = min(courantes, m["reste_courantes"])
                if courantes < 0:
                    self.defaut("B", ou, "%s (%s) : il manque %d peaux courantes" % (pas["sequence"], pas["mouvement"], -courantes))
                peaux = pas.get("peaux", [])
                if len(peaux) != abs(m["annees"]):
                    self.defaut("B", ou, "%s (%s) : le mouvement porte sur %d années, le pas en nomme %d" % (pas["sequence"], pas["mouvement"], abs(m["annees"]), len(peaux)))
                for p in peaux:
                    if p not in annees:
                        self.defaut("B", ou, "%s : « %s » n'est pas une année du ballot" % (pas["sequence"], p))
                    elif m["annees"] < 0:
                        if p not in dedans:
                            self.defaut("B", ou, "%s : l'année %s n'est plus dans le ballot (sortie en %s)" % (pas["sequence"], p, dehors.get(p)))
                        elif annees[p].get("depensable") is False:
                            self.defaut("B", ou, "%s : l'année %s ne se dépense jamais" % (pas["sequence"], p))
                        dedans.discard(p)
                        dehors[p] = pas["sequence"]
                    else:
                        if p in dedans:
                            self.defaut("B", ou, "%s : l'année %s revient alors qu'elle n'était pas sortie" % (pas["sequence"], p))
                        dedans.add(p)
            if chapitre:
                bilan(chapitre)
            for a in attendu:
                if a not in vus:
                    self.defaut("B", ou, "aucun pas dans %s, dont la bible donne pourtant le compte" % a)
            k = ch.get("commande")
            if k:
                if k["apportees"] > len(dedans):
                    self.defaut("B", ou, "commande : %d années apportées, il en reste %d" % (k["apportees"], len(dedans)))
                if k["retenues"] > k["apportees"] * 2 // 3:
                    self.defaut("B", ou, "commande : Odile retient au plus les deux tiers (%d sur %d)" % (k["apportees"] * 2 // 3, k["apportees"]))
                if k["commande"] > k["retenues"] or k["commande"] < 1:
                    self.defaut("B", ou, "commande : %d peaux pour %d retenues" % (k["commande"], k["retenues"]))
        # un effet sur le ballot dans un fichier renvoie à un mouvement déclaré
        for ident, d in self.h.fiches.items():
            if d.get("niveau") not in ("quete", "etape", "moment"):
                continue
            for g, o, _ in self.parcours(d):
                if g == "ecrit" and o.get("ajoute") in ("ballot.courantes", "ballot.annees"):
                    m = mouv.get((self.quete_de(ident), o.get("quoi")))
                    if m is None and (self.quete_de(ident), o.get("quoi")) in dem:
                        m = dem[(self.quete_de(ident), o.get("quoi"))]
                        note = "mouvement « %s » de %s : en attente de la demande %s du lot %s" % (o["quoi"], self.quete_de(ident), m["demande"], m["lot"])
                        if note not in self.notes:
                            self.note(note)
                    if m is None:
                        self.defaut("B", ident, "effet sur le ballot dont le mouvement n'est ni au registre de l'économie ni dans une demande « economie » ouverte pour cette quête (« quoi » : %s)" % o.get("quoi"))
                    elif m["courantes" if o["ajoute"].endswith("courantes") else "annees"] != o["de"]:
                        self.defaut("B", ident, "effet sur le ballot (%+d) qui ne vaut pas le mouvement « %s » du registre" % (o["de"], o["quoi"]))

        self.peaux_etats(annees)

    # ------------------------------------------------------------------ B : une année étiquetée ne sort du ballot qu'une fois
    SORTIES = ("donnee", "vendue", "volee", "brulee", "perdue")

    def hors_fil(self, noeud):
        ch = self.h.fiches.get(".".join(noeud.split(".")[:2]))
        return bool(ch) and ch.get("sorte") == "zone_libre"

    def garde_peau(self, v, peau):
        """Vrai si la valeur contient la condition « cette peau est au ballot »."""
        if isinstance(v, dict):
            if v.get("peau") == peau and "est" in v and "devient" not in v:
                est = v["est"] if isinstance(v["est"], list) else [v["est"]]
                return set(est) <= {"au_ballot", "rendue"}
            return any(self.garde_peau(x, peau) for k, x in v.items() if k in ("si", "conditions", "tous"))
        if isinstance(v, list):
            return any(self.garde_peau(x, peau) for x in v)
        return False

    def peaux_etats(self, annees):
        h = self.h
        sorties, usages = {}, []          # peau -> [(quête, où le dire, gardée, en attente, texte)] ; usages : (peau, quête, fichier, gardé)
        suites = {}                       # séquence -> demande « suite » ouverte qui la vise
        for lot, dd in h.demandes.items():
            for q in dd.get("demandes", []) if "demandes/" + lot in self.renvois else []:
                if q["registre"] == "suite" and q["etat"] == "ouverte" and isinstance(q["entree"].get("a"), str):
                    suites.setdefault(q["entree"]["a"], "%s du lot %s" % (q["id"], lot))
        def pose(peau, quete, ou, gardee, texte, attente=None, source="effet"):
            if peau not in annees:
                self.defaut("B", ou, "« %s » n'est pas une année étiquetée du ballot" % peau)
                return
            l = sorties.setdefault(peau, [])
            for k, x in enumerate(l):
                if x[0] == quete:
                    if x[5] == "mouvement" and source == "effet":      # l'effet écrit remplace la simple déclaration du mouvement
                        l[k] = (quete, ou, gardee, attente, texte, source)
                    elif source == x[5]:
                        l[k] = (quete, x[1], x[2] and gardee, x[3] or attente, x[4], source)
                    return
            l.append((quete, ou, gardee, attente, texte, source))
        # 1. les chemins de référence
        for ch in self.chemins_ref:
            for pas in ch["pas"]:
                m = self.mouv.get((pas["sequence"], pas["mouvement"]))
                if m and m["annees"] < 0:
                    for p in pas.get("peaux", []):
                        pose(p, pas["sequence"], "reg.economie", "si_peau_sortie" in m, "mouvement « %s » de %s" % (pas["mouvement"], pas["sequence"]), suites.get(pas["sequence"]), "pas")
        de_reference = {(x[0], p) for p, l in sorties.items() for x in l}
        # 2. les mouvements qui nomment leurs peaux, au registre ou en demande
        for (seq, ident), m in list(self.mouv.items()) + list(self.mouv_dem.items()):
            if m["annees"] < 0 and (seq, None) not in de_reference:
                for p in m.get("peaux", []):
                    if (seq, p) not in de_reference:
                        pose(p, seq, "demandes/" + m["lot"] if "lot" in m else "reg.economie", True, "mouvement « %s » de %s" % (ident, seq), None, "mouvement")
            if m["annees"] < 0 and not m.get("peaux") and self.hors_fil(seq):
                self.avis.append("B  %s, mouvement « %s » : une année sort du ballot sans que « peaux » dise laquelle" % (seq, ident))
        # 3. les effets écrits dans les fichiers
        def va(v, ident, pile):
            if isinstance(v, dict):
                if "peau" in v and "devient" in v:
                    p, quete = v["peau"], self.quete_de(ident)
                    garde = any(self.garde_peau(x, p) for x in pile + [v]) or any(self.garde_peau(a.get("conditions", []), p) for a in self.ascendants(ident))
                    if "mouvement" in v and (quete, v["mouvement"]) not in self.mouv and (quete, v["mouvement"]) not in self.mouv_dem:
                        self.defaut("B", ident, "l'effet sur %s cite le mouvement « %s », qui n'est ni au registre de l'économie ni dans une demande ouverte pour %s" % (p, v["mouvement"], quete))
                    if v["devient"] in self.SORTIES:
                        pose(p, quete, ident, garde, "effet « %s » dans %s" % (v["devient"], ident))
                    elif v["devient"] == "au_ballot":
                        self.defaut("B", ident, "« au_ballot » est l'état de départ : une peau qui revient devient « rendue »")
                elif "peau" in v and "est" in v and v["peau"] not in annees:
                    self.defaut("B", ident, "condition sur « %s », qui n'est pas une année étiquetée du ballot" % v["peau"])
                elif "objet" in v and "etat" in v and v["objet"] in annees:
                    p = v["objet"]
                    garde = any(self.garde_peau(x, p) for x in pile + [v]) or any(self.garde_peau(a.get("conditions", []), p) for a in self.ascendants(ident))
                    usages.append((p, self.quete_de(ident), ident, garde))
                for x in v.values():
                    va(x, ident, pile + [v])
            elif isinstance(v, list):
                for x in v:
                    va(x, ident, pile)
        for ident, d in h.fiches.items():
            if d.get("niveau") in ("quete", "etape", "moment") and ident in self.renvois:
                va(d, ident, [])
        def peut_preceder(a, b):
            """La quête a peut-elle se jouer avant la quête b ?"""
            return a != b and (self.hors_fil(a) or self.hors_fil(b) or self.r(a) < self.r(b))
        for p, l in sorted(sorties.items()):
            for quete, ou, gardee, attente, texte, source in l:
                avant = [x for x in l if peut_preceder(x[0], quete) and not ((x[0], p) in de_reference and (quete, p) in de_reference)]
                if not avant or gardee:
                    continue
                dit = "%s : %s peut déjà être sortie du ballot (%s)" % (texte, p, avant[0][4])
                if attente:
                    self.note(dit + " ; en attente de la demande " + attente)
                elif ou == "reg.economie":
                    self.defaut("B", ou, dit + " : dire ce qui se passe alors (« si_peau_sortie »)")
                else:
                    self.defaut("B", ou, dit + " : garder l'effet par la condition {\"peau\": \"%s\", \"est\": \"au_ballot\"}, ou écrire la variante" % p)
        for p, quete, ident, garde in usages:
            avant = [x for x in sorties.get(p, []) if peut_preceder(x[0], quete)]
            if avant and not garde:
                dit = "%s est montrée ou changée ici alors qu'elle peut être sortie du ballot (%s) : condition « est au_ballot », ou variante" % (p, avant[0][4])
                hors_reference = [x for x in avant if (x[0], p) not in de_reference]
                if hors_reference:
                    self.defaut("B", ident, dit.replace(avant[0][4], hors_reference[0][4]))
                else:
                    self.avis.append("B  %s : %s" % (ident, dit))
        self.sorties_peaux = sorties

    def ballot_tableau(self):
        """Les deux chemins de référence, et la fourchette qu'ouvrent les mouvements facultatifs (hors du fil)."""
        reg = self.h.fiches["reg.economie"]["contenu"]
        for ch in reg["chemins"]:
            print("Chemin %s : départ %d courantes, %d années ; %s" % (ch["id"], reg["depart"]["courantes"], reg["depart"]["annees"],
                  " ; ".join("%s %d / %d" % (a["fin_de"], a["courantes"], a["annees"]) for a in ch["attendu"])))
        sur_chemin = {pas["sequence"] for ch in reg["chemins"] for pas in ch["pas"]}
        lignes, moins, plus, ans = [], 0, 0, 0
        for source, table in (("registre", self.mouv), ("demande", self.mouv_dem)):
            for (seq, ident), m in sorted(table.items()):
                if self.hors_fil(seq) and seq not in sur_chemin:
                    lignes.append("  %-22s %-18s %+3d courantes %+2d années  %-9s %s" % (seq, ident, m["courantes"], m["annees"], source, " ".join(m.get("peaux", []))))
                    moins, plus, ans = moins + min(m["courantes"], 0), plus + max(m["courantes"], 0), ans + min(m["annees"], 0)
        print("Mouvements facultatifs (quêtes hors du fil ; jamais comptés dans les deux chemins) : %d" % len(lignes))
        for l in lignes:
            print(l)
        print("Fourchette hors du fil : de %+d à %+d peaux courantes, jusqu'à %d années sorties, si le joueur prend tout d'un côté ou de l'autre." % (moins, plus, -ans))
        for ch in reg["chemins"]:
            fin = ch["attendu"][-1]
            print("  %s, fin de %s : %d courantes et %d années sans rien de facultatif ; avec tout : de %d à %d courantes, de %d à %d années" % (
                ch["id"], fin["fin_de"], fin["courantes"], fin["annees"], max(fin["courantes"] + moins, 0), fin["courantes"] + plus, max(fin["annees"] + ans, 0), fin["annees"]))
        print("Un coût facultatif ne s'impose jamais : la quête le propose seulement si le ballot le permet (courantes suffisantes, année encore au ballot).")
        for p, l in sorted(self.sorties_peaux.items()):
            if len(l) > 1:
                print("  %s peut sortir en : %s" % (p, " ; ".join(x[0] for x in l)))

    # ------------------------------------------------------------------ E : enfants, limites du jeu
    def limites(self):
        h = self.h
        for ident, d in h.fiches.items():
            if ident not in self.renvois:
                continue
            marques = set(d.get("marques", []))
            violent = marques & {"violence", "violence_possible"}
            if d["niveau"] in ("quete", "etape", "moment"):
                propre = any(g == "ecrit" and "tue" in o for g, o, _ in self.parcours(d)) or self.cle_vraie(d["contenu"], ("violent", "violente"))
                if propre and not violent:
                    self.defaut("E", ident, "un geste violent ou une mort y est possible : le marquer « violence_possible »")
                if violent:
                    for p in d["personnages"]:
                        if self.persos.get(p, {}).get("enfant"):
                            self.defaut("E", ident, "moment violent avec un enfant présent (%s)" % p)
                        if p in self.persos and not self.persos[p]["mortel"] and "protege" in self.persos[p] and p != "abel":
                            self.defaut("E", ident, "moment violent en présence de %s, devant qui le jeu ne propose aucun geste violent" % p)
                    for lieu in d["lieux"]:
                        if self.lieux.get(lieu, {}).get("enfants_y_vivent") and not any(a.get("enfants_ecartes") for a in self.ascendants(ident)):
                            self.defaut("E", ident, "violence possible à %s, où vivent des enfants : dire dans « enfants_ecartes » comment on les a fait partir avant" % lieu)
                    p = h.fiches.get(d.get("parent"), {})
                    if d["niveau"] in ("etape", "moment") and p and not set(p.get("marques", [])) & {"violence", "violence_possible"}:
                        self.defaut("E", ident, "marqué violent sans que son parent %s le soit" % d["parent"])
            if d["sorte"] == "personnage":
                p = d["id"].split(".", 1)[1]
                if self.persos.get(p, {}).get("enfant"):
                    for stade in d["contenu"]["interactions"]:
                        for geste in ("menacer", "frapper", "tuer", "voler"):
                            if stade[geste]["possible"]:
                                self.defaut("E", ident, "un enfant ne peut être ni menacé, ni frappé, ni tué, ni volé (%s)" % geste)
            texte = " ".join(self.textes(d))
            for motif, regle in MOTS:
                m = re.search(motif, texte, re.I)
                if m and ident not in ("reg.contraintes",) and d["niveau"] != "registre":
                    self.defaut("E", ident, "mot « %s » : %s (limites du jeu)" % (m.group(0), regle))

    def cle_vraie(self, v, cles):
        if isinstance(v, list):
            return any(self.cle_vraie(e, cles) for e in v)
        if isinstance(v, dict):
            return any(v.get(c) is True for c in cles) or any(self.cle_vraie(e, cles) for e in v.values())
        return False

    def textes(self, v):
        if isinstance(v, str):
            yield v
        elif isinstance(v, list):
            for e in v:
                yield from self.textes(e)
        elif isinstance(v, dict):
            for e in v.values():
                yield from self.textes(e)

    # ------------------------------------------------------------------ C : séquences filmées et dialogues
    def filme(self):
        h = self.h
        filmes = {}
        for d in h.par_sorte("sequence_filmee"):
            ident = d["id"]
            if ident not in self.renvois:
                continue
            c = d["contenu"]
            if "filme" not in d.get("marques", []):
                self.defaut("C", ident, "une séquence filmée porte la marque « filme »")
            if len(d["personnages"]) > 2:
                self.defaut("C", ident, "%d personnages : seuls les échanges à deux sont filmés" % len(d["personnages"]))
            dia = h.fiches.get(c["dialogue"])
            if not dia or dia["sorte"] != "dialogue" or dia.get("parent") != d["parent"]:
                self.defaut("C", ident, "« dialogue » doit désigner un moment de sorte dialogue de la même étape")
                continue
            filmes[dia["id"]] = ident
            if not dia["contenu"].get("filme"):
                self.defaut("C", ident, "le dialogue %s n'est pas marqué « filme »" % dia["id"])
            if set(dia["personnages"]) - set(d["personnages"]):
                self.defaut("C", ident, "le dialogue fait parler quelqu'un qui n'est pas dans la séquence filmée")
            dites, connues = set(), {r["id"] for r in dia["contenu"]["repliques"]}
            fixe = total = 0
            for p in c["plans"]:
                total += p["duree_s"]
                fixe += 0 if "si" in p else p["duree_s"]
                if set(p["a_l_image"]) - set(d["personnages"]):
                    self.defaut("C", ident, "plan %d : à l'image, quelqu'un qui n'est pas des personnages de la séquence" % p["n"])
                for r in p.get("repliques", []):
                    dites.add(r)
                    if r not in connues:
                        self.defaut("C", ident, "plan %d : réplique « %s » absente du dialogue" % (p["n"], r))
            for r in dia["contenu"]["repliques"]:
                if r["id"] not in dites and not r.get("hors_champ"):
                    self.defaut("C", ident, "la réplique « %s » du dialogue n'est dans aucun plan" % r["id"])
            if not fixe - 1 <= c["duree_s"] <= total + 1:
                self.defaut("C", ident, "durée %d s hors de ce que donnent les plans (de %d à %d s)" % (c["duree_s"], fixe, total))
            if [p["n"] for p in c["plans"]] != list(range(1, len(c["plans"]) + 1)):
                self.defaut("C", ident, "les plans se numérotent de 1 à %d, dans l'ordre" % len(c["plans"]))
        for d in h.par_sorte("dialogue"):
            ident = d["id"]
            if ident not in self.renvois:
                continue
            c = d["contenu"]
            if c["filme"] and ident not in filmes:
                self.defaut("C", ident, "dialogue filmé qu'aucune séquence filmée ne découpe")
            if c["filme"] and len(d["personnages"]) > 2:
                self.defaut("C", ident, "dialogue filmé à %d : seuls les échanges à deux sont filmés" % len(d["personnages"]))
            rep = {}
            for r in c["repliques"]:
                if r["id"] in rep:
                    self.defaut("C", ident, "deux répliques « %s »" % r["id"])
                rep[r["id"]] = r
                if r["qui"] not in d["personnages"]:
                    self.defaut("C", ident, "« %s » : %s parle sans être des personnages du moment" % (r["id"], r["qui"]))
            atteintes, file = set(), [x for x in c["debut"]]
            for x in c["debut"]:
                if x not in rep:
                    self.defaut("C", ident, "début « %s » : réplique inconnue" % x)
            while file:
                x = file.pop()
                if x in atteintes or x not in rep:
                    continue
                atteintes.add(x)
                suites = rep[x].get("vers", []) + [k["vers"] for k in rep[x].get("choix", [])]
                for y in suites:
                    if y not in rep:
                        self.defaut("C", ident, "« %s » mène à « %s », qui n'existe pas" % (x, y))
                file += suites
            for x in sorted(set(rep) - atteintes):
                self.defaut("C", ident, "la réplique « %s » n'est atteinte par aucun chemin" % x)
        for d in h.par_sorte("jeu", "comportement"):
            if d["id"] not in self.renvois:
                continue
            qui = [p["qui"] for p in d["contenu"].get("paroles", [])] + [a["qui"] for a in d["contenu"].get("acteurs", []) + d["contenu"].get("betes", [])]
            for p in sorted(set(qui) - set(d["personnages"])):
                self.defaut("C", d["id"], "%s parle ou agit sans être des personnages du moment" % p)
        for d in h.par_sorte("comportement"):
            if d["id"] not in self.renvois:
                continue
            for a in d["contenu"]["acteurs"] + d["contenu"].get("betes", []):
                etats = {e["id"] for e in a["etats"]}
                for e in a["etats"]:
                    for s in e["passe_a"]:
                        if s["etat"] not in etats:
                            self.defaut("C", d["id"], "%s : l'état « %s » passe à « %s », qui n'existe pas" % (a["qui"], e["id"], s["etat"]))
        for d in h.par_sorte("script"):
            if d["id"] not in self.renvois:
                continue
            c = d["contenu"]
            decl = {x["id"] for x in c["declencheurs"]}
            for regle in c["regles"]:
                if regle["quand"] not in decl:
                    self.defaut("C", d["id"], "règle « %s » : déclencheur « %s » inconnu" % (regle["id"], regle["quand"]))
            lues = {self.var_lue(o) for g, o, _ in self.parcours(c) if g == "lit"} - {None}
            for v in sorted(lues - set(c["lit"])):
                if not v.startswith(("fait.",)):
                    self.defaut("C", d["id"], "le script lit « %s » sans l'annoncer dans « lit »" % v)
        # issues citées
        for d in h.fiches.values():
            if d.get("niveau") != "moment" or d["id"] not in self.renvois:
                continue
            issues = {i["id"] for a in self.ascendants(d["id"]) for i in a["contenu"].get("issues", [])}
            for cite in self.cites(d["contenu"], "issue"):
                if cite not in issues:
                    self.defaut("R", d["id"], "issue « %s » : ni son étape ni sa quête ne la connaissent" % cite)

    def cites(self, v, cle):
        if isinstance(v, list):
            for e in v:
                yield from self.cites(e, cle)
        elif isinstance(v, dict):
            if isinstance(v.get(cle), str):
                yield v[cle]
            for e in v.values():
                yield from self.cites(e, cle)

    # ------------------------------------------------------------------ X : contraintes
    def zone_de(self, d):
        return {self.lieux[x]["zone"] for x in d["lieux"] if x in self.lieux}

    def contraintes_portee(self):
        for ident, d in self.h.fiches.items():
            if ident not in self.renvois or d["niveau"] not in ("histoire", "chapitre", "quete", "etape", "moment"):
                continue                                      # une fiche cite une contrainte pour y renvoyer ; la portée se juge sur les nœuds
            for c in d["contraintes"]:
                p = self.contraintes.get(c, {}).get("portee")
                if p is None:
                    continue
                couvre = p.get("tout") or any(ident == n or ident.startswith(n + ".") for n in p.get("noeuds", [])) \
                    or set(p.get("zones", [])) & self.zone_de(d) or set(p.get("personnages", [])) & set(d["personnages"])
                if not couvre:
                    self.defaut("X", ident, "la contrainte « %s » ne porte pas jusqu'ici (portée : %s)" % (c, p))
        for c, e in self.contraintes.items():
            for n in e["portee"].get("noeuds", []):
                if n not in self.h.fiches and n not in self.sequences:
                    self.defaut("X", "reg.contraintes", "%s : portée sur « %s », qui n'existe pas" % (c, n))
            if not e["portee"]:
                self.defaut("X", "reg.contraintes", "%s : portée vide" % c)

    # ------------------------------------------------------------------ L : lots, passes, livraisons, tests
    def lots_passes(self):
        etats = self.s["etats"]
        for ident, d in self.h.fiches.items():
            if ident not in self.renvois:
                continue
            lot = self.lots.get(d["auteur"])
            if lot and not any(ident == p or ident.startswith(p + ".") for p in lot["possede"]):
                self.defaut("L", ident, "le lot %s ne possède pas ce fichier (il possède : %s)" % (d["auteur"], ", ".join(lot["possede"])))
            if lot:
                autres = [i for i, e in self.lots.items() if i != d["auteur"] and any(ident == p or ident.startswith(p + ".") for p in e["possede"])
                          and not any(len(p) > len(q) for p in lot["possede"] if ident == p or ident.startswith(p + ".") for q in e["possede"] if ident == q or ident.startswith(q + "."))]
                if autres:
                    self.defaut("L", ident, "deux lots peuvent écrire ce fichier : %s et %s" % (d["auteur"], ", ".join(autres)))
            rang = etats.index(d["etat"])
            if d["auteur"] in d["relu_par"]:
                self.defaut("L", ident, "relu par son propre auteur")
            if rang >= etats.index("relue") and not d["relu_par"]:
                self.defaut("L", ident, "état « %s » sans relecteur" % d["etat"])
            if d["etat"] != "validée" and not d["passe_suivante"]:
                self.defaut("L", ident, "« passe_suivante » vide alors que la fiche n'est pas validée")
            portes = [self.h.fiches[x] for x in d.get("enfants", []) if x in self.h.fiches]
            if rang >= etats.index("complète") and d["niveau"] != "registre" and not d.get("a_produire") \
                    and not (d["niveau"] == "etape" and portes and all(x.get("a_produire") for x in portes)):
                self.defaut("L", ident, "état « %s » sans livraisons par métier (« a_produire »)" % d["etat"])
            if rang >= etats.index("détaillée") and (d["niveau"] == "quete" or d["sorte"] in ("script", "systeme")) and not d.get("tests"):
                self.defaut("L", ident, "état « %s » sans cas à tester (« tests »)" % d["etat"])
            if d["niveau"] in ("quete", "etape") and "duree" not in d:
                self.defaut("D", ident, "une quête ou une étape porte sa durée de jeu visée")
            if d["niveau"] in ("quete", "etape", "moment") and rang >= etats.index("détaillée"):
                for p in d.get("a_produire", []):
                    for b in p.get("production", []):
                        if b in self.production and d["id"] not in self.production[b]["pour"] and not any(d["id"].startswith(x + ".") or x.startswith(d["id"] + ".") for x in self.production[b]["pour"]):
                            self.defaut("R", ident, "le besoin de production « %s » ne se dit pas fait pour ce nœud (« pour »)" % b)
        for b, e in self.production.items():
            for n in e["pour"]:
                if n not in self.h.fiches and n not in self.sequences and n != "tout":
                    self.defaut("R", "reg.production", "%s : fait pour « %s », qui n'existe pas" % (b, n))

    # ------------------------------------------------------------------ N, G : noms cités, données globales
    def noms_globales(self):
        h, n = self.h, self.h.noms
        if not n.globales:
            self.defaut("N", "reg.globales", "le registre des données globales manque")
            return
        for ou, quoi in n.defauts:
            self.defaut("N", ou, "référence : " + quoi)
        vus = set()
        for ident, chemin, ecrit, ref in H.en_clair(h):
            if (ident, ecrit) not in vus:
                vus.add((ident, ecrit))
                self.defaut("N", ident, "« %s » est écrit en clair (%s) : citer %s" % (ecrit, chemin.lstrip("."), ref))
        def entiers(v, cle, ident):
            if isinstance(v, dict):
                for k, x in v.items():
                    if k not in H.HORS_NOMS and k not in H.EPOQUE:
                        entiers(x, k, ident)
            elif isinstance(v, list):
                for x in v:
                    entiers(x, cle, ident)
            elif isinstance(v, int) and not isinstance(v, bool) and cle in ("annee", "naissance") and ident != "reg.globales":
                self.defaut("G", ident, "« %s » : %d est écrit en dur, il se calcule depuis les données globales (%s)" % (cle, v, H.annee_en_reference(h, v)))
        for ident, d in h.brut.items():
            entiers(d, None, ident)
            textes = [s for chemin, _, s, _ in H.textes(ident, d) if not chemin.startswith(".tient_au_nom")]
            for t in d.get("tient_au_nom", []):
                m = H.REF.fullmatch("{" + t["ref"] + "}")
                try:
                    if not m:
                        raise KeyError("forme inconnue")
                    n.valeur(m)
                except KeyError as e:
                    self.defaut("N", ident, "tient_au_nom : référence « %s » : %s" % (t["ref"], e.args[0]))
                if not any(t["passage"] in s for s in textes):
                    self.defaut("N", ident, "tient_au_nom : le passage « %s » n'est plus dans le fichier" % t["passage"][:50])
        try:
            annee, absence, montee = n.globale("annee"), n.globale("absence_ans"), n.globale("annee_montee")
        except KeyError as e:
            self.defaut("G", "reg.globales", e.args[0])
            return
        peaux = sorted(e["annee"] for e in self.objets.values() if e.get("sorte") == "annee" and isinstance(e.get("annee"), int))
        if peaux != list(range(montee, annee)):
            self.defaut("G", "reg.objets", "les peaux gardées couvrent %s, les données globales demandent une par année de %d à %d (%d)" % (
                "%d à %d (%d)" % (peaux[0], peaux[-1], len(peaux)) if peaux else "aucune année", montee, annee - 1, absence))
        for ident, d in h.fiches.items():
            if d.get("sorte") == "personnage" and isinstance(d.get("contenu"), dict):
                p = ident[len("perso."):]
                age, dit = self.persos.get(p, {}).get("age"), d["contenu"].get("identite", {}).get("age")
                if age is not None and dit is not None and age != dit:
                    self.defaut("G", ident, "âge de la fiche (%s) différent de celui du registre (%s) : écrire {%s.age}" % (dit, age, p))

    # ------------------------------------------------------------------ A, T : ce que les métiers trouvent dans les fichiers
    def cite_prod(self, v):
        if isinstance(v, str):
            if v in self.production:
                yield v
        elif isinstance(v, list):
            for e in v:
                yield from self.cite_prod(e)
        elif isinstance(v, dict):
            for e in v.values():
                yield from self.cite_prod(e)

    def metiers(self):
        h, etats = self.h, self.s["etats"]
        complet = etats.index("complète")
        for ident, d in h.fiches.items():
            if d.get("niveau") == "registre" or ident not in self.renvois:
                continue
            rang = etats.index(d["etat"])
            if rang >= complet:
                for b in sorted(set(self.cite_prod(d))):
                    if self.production[b]["sorte"] == "animation" and "anim" not in self.production[b]:
                        self.defaut("A", ident, "l'animation « %s » est citée par une fiche complète sans durée, boucle ni nombre de corps au registre de production" % b)
            c = d.get("contenu", {})
            vus = set()
            for pt in c.get("niveau", {}).get("points", []) if isinstance(c.get("niveau"), dict) else []:
                if pt["id"] in vus:
                    self.defaut("A", ident, "deux points portent l'identifiant « %s »" % pt["id"])
                vus.add(pt["id"])
                if "lieu" in pt and pt["lieu"] not in d["lieux"]:
                    self.defaut("A", ident, "le point « %s » est dans le lieu « %s », que le fichier ne cite pas" % (pt["id"], pt["lieu"]))
            if d["sorte"] == "comportement" and rang >= complet:
                for acteur in c["acteurs"] + c.get("betes", []):
                    for e in acteur["etats"]:
                        if not e.get("anim"):
                            self.defaut("A", ident, "%s, état « %s » : aucune animation citée" % (acteur["qui"], e["id"]))
            if d["sorte"] == "script":
                issues = {i["id"] for a in self.ascendants(ident) for i in a["contenu"].get("issues", [])}
                for i in c.get("fin", []):
                    if i not in issues:
                        self.defaut("C", ident, "« fin » cite l'issue « %s », que ni l'étape ni la quête ne déclarent" % i)
            if d["niveau"] == "quete" and rang >= etats.index("détaillée"):
                famille = [x for x in h.fiches.values() if x["id"] == ident or x["id"].startswith(ident + ".")]
                issues = {i["id"] for x in famille for i in x["contenu"].get("issues", [])} if all("contenu" in x for x in famille) else set()
                couvertes = {t.get("issue") for x in famille for t in x.get("tests", [])}
                for i in sorted(issues - couvertes):
                    self.avis.append("T  %s : aucune des épreuves ne couvre l'issue « %s »" % (ident, i))

    # ------------------------------------------------------------------ D : durées et budget (avis, pas défauts)
    def milieu(self, d):
        return (d["min"] + d["max"]) / 2 / 60

    def durees(self, afficher=False):
        h = self.h
        b = h.fiches.get("reg.budget")
        if not b or "reg.budget" not in self.renvois:
            return
        b = b["contenu"]
        lignes = []
        fil = {}
        for q, e in self.sequences.items():
            fil[e["chapitre"]] = fil.get(e["chapitre"], 0) + self.milieu(e["duree"])
        sequences_h = sum(fil.values())
        liaisons = 0
        lignes.append("Fil principal, d'après les durées du registre des séquences :")
        for c in b["par_chapitre"]:
            a = fil.get(c["chapitre"], 0) + c["liaisons_h"]
            liaisons += c["liaisons_h"]
            lignes.append("  %-8s %5.1f h de séquences + %4.1f h de liaisons = %5.1f h, pour %5.1f h visées" % (c["chapitre"], a - c["liaisons_h"], c["liaisons_h"], a, c["fil_principal_h"]))
            if a < c["fil_principal_h"] * 0.9:
                self.avis.append("D  %s : %.1f h de fil principal pour %.1f h visées" % (c["chapitre"], a, c["fil_principal_h"]))
        total_fil = sequences_h + liaisons
        lignes.append("  %-8s %5.1f h de séquences + %4.1f h de liaisons = %5.1f h, pour %5.1f h visées" % ("total", sequences_h, liaisons, total_fil, sum(c["fil_principal_h"] for c in b["par_chapitre"])))
        ecrit = {}
        for d in h.par_sorte("quete_secondaire", "rencontre"):
            if "duree" in d and d["id"] in self.renvois and d["id"] not in self.sequences:
                z = h.fiches.get(d["parent"], {}).get("contenu", {}).get("zone")
                cle = "quetes_secondaires" if d["sorte"] == "quete_secondaire" else "rencontres"
                ecrit.setdefault(z, {}).setdefault(cle, []).append(self.milieu(d["duree"]))
        lignes.append("Hors du fil, par zone (écrit / visé, en heures ; nombre écrit / nombre visé) :")
        vise = {k: 0 for k in ("quetes_secondaires", "rencontres", "decouvertes", "activites_libres")}
        fait = 0
        for z in b["par_zone"]:
            e = ecrit.get(z["zone"], {})
            qs, rc = e.get("quetes_secondaires", []), e.get("rencontres", [])
            for k in vise:
                vise[k] += z["heures"][k]
            fait += sum(qs) + sum(rc)
            lignes.append("  %2d %-24s quêtes %4.1f / %4.1f (%d / %d)   rencontres %4.1f / %4.1f (%d / %d)   découvertes — / %4.1f (— / %d)   libre %4.1f" % (
                z["zone"], z["nom"], sum(qs), z["heures"]["quetes_secondaires"], len(qs), z["nombre"]["quetes_secondaires"],
                sum(rc), z["heures"]["rencontres"], len(rc), z["nombre"]["rencontres"], z["heures"]["decouvertes"], z["nombre"]["decouvertes"], z["heures"]["activites_libres"]))
            hors = sum(z["heures"][k] for k in vise)
            if sum(qs) + sum(rc) < (z["heures"]["quetes_secondaires"] + z["heures"]["rencontres"]) * 0.9:
                self.avis.append("D  zone %d (%s) : %.1f h de quêtes et de rencontres écrites pour %.1f h visées" % (
                    z["zone"], z["nom"], sum(qs) + sum(rc), z["heures"]["quetes_secondaires"] + z["heures"]["rencontres"]))
            if hors < 1.0:
                self.avis.append("D  zone %d (%s) : moins d'une heure de contenu hors du fil au budget" % (z["zone"], z["nom"]))
        prevu = total_fil + sum(vise.values())
        lignes.append("Visé hors du fil : quêtes secondaires %.1f h, rencontres %.1f h, découvertes %.1f h, activités libres %.1f h" % tuple(vise[k] for k in vise))
        lignes.append("Total si tout le budget est écrit : %.1f h (fil estimé %.1f h + hors fil %.1f h), pour %d h demandées" % (prevu, total_fil, sum(vise.values()), b["total_vise_h"]))
        lignes.append("Écrit à ce jour hors du fil : %.1f h" % fait)
        if prevu < b["total_vise_h"]:
            self.avis.append("D  le budget entier ne donne que %.1f h pour %d h demandées" % (prevu, b["total_vise_h"]))
        if total_fil + fait < b["total_vise_h"]:
            self.avis.append("D  total écrit ou estimé à ce jour : %.1f h (fil %.1f h + hors fil écrit %.1f h) pour %d h demandées" % (total_fil + fait, total_fil, fait, b["total_vise_h"]))
        for d in h.par_sorte("quete_principale", "quete_secondaire", "rencontre"):
            if d["id"] in self.renvois and "duree" in d and d["enfants"] and all(c in h.fiches and "duree" in h.fiches[c] for c in d["enfants"]):
                bas = sum(h.fiches[c]["duree"]["min"] for c in d["enfants"] if h.fiches[c]["contenu"].get("obligation") == "obligé" and not h.fiches[c]["conditions"])
                haut = sum(h.fiches[c]["duree"]["max"] for c in d["enfants"])
                if bas > d["duree"]["max"] or haut < d["duree"]["min"]:
                    self.defaut("D", d["id"], "durée de %d à %d min, ses étapes donnent de %d à %d" % (d["duree"]["min"], d["duree"]["max"], bas, haut))
        if afficher:
            print("\n".join(lignes))

    # ------------------------------------------------------------------ tableau de bord
    def tableau(self):
        h = self.h
        etats = self.s["etats"]
        def table(titre, lignes):
            print(titre)
            print("  %-26s" % "" + "".join("%13s" % e for e in etats) + "%8s" % "total")
            for nom in sorted(lignes):
                l = lignes[nom]
                print("  %-26s" % nom + "".join("%13s" % (l.get(e) or "·") for e in etats) + "%8d" % sum(l.values()))
        par_sorte, par_chapitre = {}, {}
        for d in h.fiches.values():
            par_sorte.setdefault(d.get("sorte", "?"), {}).setdefault(d.get("etat", "?"), 0)
            par_sorte[d["sorte"]][d["etat"]] += 1
            if d["id"].startswith("dp."):
                c = ".".join(d["id"].split(".")[:2])
                par_chapitre.setdefault(c, {}).setdefault(d["etat"], 0)
                par_chapitre[c][d["etat"]] += 1
        for q, e in self.sequences.items():
            if q not in h.fiches:
                par_sorte.setdefault("quete_principale", {}).setdefault("à écrire", 0)
                par_sorte["quete_principale"]["à écrire"] += 1
                par_chapitre.setdefault(e["chapitre"], {}).setdefault("à écrire", 0)
                par_chapitre[e["chapitre"]]["à écrire"] += 1
        table("Fichiers par sorte et par niveau de détail (les séquences du registre sans fichier comptent « à écrire ») :", par_sorte)
        table("Nœuds du récit par chapitre ou par zone :", par_chapitre)
        fiches = {"personnages": (self.persos, "perso."), "lieux": (self.lieux, "lieu."), "objets": (self.objets, "objet.")}
        print("Registres : " + ", ".join("%d %s (%d fiches)" % (len(t), n, sum(1 for i in t if p + i in h.fiches)) for n, (t, p) in fiches.items())
              + ", %d variables, %d savoirs, %d contraintes, %d préparations, %d séquences, %d besoins de production, %d questions" % (
                  len(self.variables), len(self.savoirs), len(self.contraintes), len(self.preps), len(self.sequences), len(self.production), len(self.questions)))
        suivantes = [(d["id"], d["passe"], x) for d in h.fiches.values() if d["niveau"] != "registre" for x in d.get("passe_suivante", [])[:1]]
        voix = {}
        def compte(v):
            if isinstance(v, dict):
                if isinstance(v.get("qui"), str) and isinstance(v.get("texte"), str) and v["texte"]:
                    n = voix.setdefault(v["qui"], [0, 0])
                    n[0] += 1
                    n[1] += len(v["texte"].split())
                for e in v.values():
                    compte(e)
            elif isinstance(v, list):
                for e in v:
                    compte(e)
        for d in h.fiches.values():
            if d.get("sorte") in ("jeu", "dialogue"):
                compte(d["contenu"])
        print("Voix écrites (répliques, mots) : " + ", ".join("%s %d, %d" % (q, n[0], n[1]) for q, n in sorted(voix.items(), key=lambda x: -x[1][0])))
        print("Passes : " + ", ".join("%d fichiers à la passe %d" % (n, p) for p, n in sorted({p: sum(1 for d in h.fiches.values() if d.get("passe") == p) for p in {d.get("passe") for d in h.fiches.values()}}.items())))

    def tout(self):
        self.format()
        self.rangs()
        self.hierarchie()
        self.renvois_existent()
        self.variables_ordre()
        self.morts()
        self.savoirs_ordre()
        self.preparations()
        self.sequences_fichiers()
        self.ballot()
        self.limites()
        self.filme()
        self.contraintes_portee()
        self.lots_passes()
        self.noms_globales()
        self.metiers()
        self.durees()


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("commande", nargs="?", default="tout", choices=["tout", "tableau", "budget", "ballot", "questions", "demandes"])
    p.add_argument("--histoire", default="dernieres_peaux")
    p.add_argument("--sans-avis", action="store_true", help="ne pas afficher les avis de budget")
    a = p.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    c = Controle(a.histoire)
    c.tout()
    if a.commande == "tableau":
        c.tableau()
    elif a.commande == "budget":
        c.avis = []
        c.durees(afficher=True)
        for x in c.avis:
            print("avis  " + x)
    elif a.commande == "ballot":
        c.ballot_tableau()
    elif a.commande == "questions":
        for q in c.questions.values():
            if q["etat"] == "ouverte":
                print("%s  %s\n     %s\n     Où : %s" % (q["id"], q["sujet"], q["constat"], ", ".join(q["ou"])))
                for o in q.get("options", []):
                    print("     - " + o)
                if "en_attendant" in q:
                    print("     En attendant : " + q["en_attendant"])
    elif a.commande == "demandes":
        for lot, d in c.h.demandes.items():
            for q in d["demandes"]:
                print("%-10s %-18s %-12s %-9s pour %s : %s" % (lot, q["id"], q["registre"], q["etat"], q["pour"], q["motif"]))
    else:
        for x in c.notes:
            print("note  " + x)
        if not a.sans_avis:
            for x in c.avis:
                print("avis  " + x)
        for x in c.defauts:
            print(x)
        print("%d fichiers, %d séquences au registre : %s" % (len(c.h.fiches), len(c.sequences), "%d défauts" % len(c.defauts) if c.defauts else "tout est bon"))
    return 1 if c.defauts else 0


if __name__ == "__main__":
    sys.exit(main())
