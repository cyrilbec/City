"""Export de l'histoire jouable pour Unreal : monde/histoire (récit) + data/histoire/construction.json (technique) -> un seul fichier résolu.

    python tools/histoire_export.py              # contrôle, puis écrit unreal/VieuxCarre/Data/histoire/{partie,manifeste}.json
    python tools/histoire_export.py --sans-controle   # sans relancer histoire_controle.py
    python tools/histoire_export.py --essai-fautes    # injecte une faute de chaque sorte : chacune doit être refusée

Le greffon VCHistoire ne lit que partie.json : signaux, conditions et effets y sont tous vérifiés ici (code 1 à la première exportation fautive).
Les sortes connues sont celles de docs/histoire/dernieres_peaux/P2_IMPLEMENTATION.md, 2.2 à 2.4 ; en ajouter une demande aussi de l'écrire dans VCHMoteur.cpp.
"""
import copy
import hashlib
import json
import subprocess
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "tools"))
from commun import histoire  # noqa: E402

SORTIE = RACINE / "unreal/VieuxCarre/Data/histoire"
CONSTRUCTION = RACINE / "data/histoire/construction.json"
LIEUX = RACINE / "monde/zones/01_hautes_montagnes/lieux.json"
# repère de out/carte/socle/manifeste.json (docs/UNREAL.md, grande carte)
REPERE = {"c_carte": [2542.5642991814084, -4191.145554907638], "theta": 0.3809497805430694, "c_ville": [4.853, -212.361]}

# sorte -> (champs obligatoires, champs facultatifs)
SIGNAUX = {
    "distance": ({"qui", "op", "m"}, {"cible", "point"}), "arrivee": ({"point", "m"}, set()), "zone": ({"qui", "zone"}, {"inverse"}),
    "arme_levee": ({"qui", "cible", "m"}, {"inverse"}), "tir": ({"qui"}, {"cible"}), "coup": ({"qui", "cible"}, set()), "geste": ({"qui", "geste"}, {"fois"}),
    "choix": ({"choix"}, set()), "replique": ({"replique"}, set()), "etat": ({"qui", "etat"}, set()), "mort": ({"qui"}, {"inverse"}), "attente": ({"s"}, set()),
    "issue": ({"issues"}, set()), "partis": (set(), set()), "drapeau": ({"drapeau"}, {"inverse"}), "regard": ({"qui", "point"}, set()), "fin_de": ({"noeud"}, set()),
    "un": ({"de"}, set()), "tous": ({"de"}, set()), "debut_de_partie": (set(), set()),
    # sortes techniques, seulement dans construction.json
    "chez": ({"objet", "chez"}, set()), "rapproche": ({"qui", "cible", "m"}, set()),
}
CONDITIONS = {"var": {"op", "valeur"}, "vivant": set(), "mort": set(), "fait": set(), "pas_fait": set(), "sait": set(), "tous": set(), "un": set(), "non": set()}
EFFETS = {"ecrit": {"valeur"}, "ajoute": {"de"}, "tue": set(), "apprend": set(), "objet": {"etat", "chez"}}
ACTIONS = {"marcher", "prendre", "poser", "regarder", "frapper", "tirer"}
MODES = {"appui", "maintien", "maintien_relache", "continu"}
AGIT = {"reste", "va", "suit", "mene", "attelage", "riposte", "gaffe", "abri", "repart", "tire_haut", "disparait"}
POSTURES = {"debout", "assis", "couche", "genou", "accroupi", "joue", "joue_genou", "mains", "a_terre"}


class Export:
    def __init__(self, h, c):
        self.h, self.c, self.defauts = h, c, []
        self.prod = set(h.registre("production"))
        self.persos, self.objets, self.savoirs = set(h.registre("personnages")), h.registre("objets"), set(h.registre("savoirs"))
        self.variables = h.registre("variables")
        self.points, self.contours, self.pieges = {}, {}, []
        self.etats, self.gestes, self.repliques, self.choix, self.drapeaux, self.issues = {}, set(), set(), set(), set(), set()
        self.recit = [i for i in h.fiches if any(i == q or i.startswith(q + ".") for q in c["quetes"])]

    def d(self, ou, quoi):
        self.defauts.append("%s : %s" % (ou, quoi))

    def dans(self, ou, nom, valeur, table):
        if valeur not in table:
            self.d(ou, "%s inconnu : %r" % (nom, valeur))

    # ------------------------------------------------------------ relevé de ce qui existe
    def releve(self):
        for i in self.recit:
            f = self.h.fiches[i]
            k = f.get("contenu", {})
            n = k.get("niveau") or {}
            for p in n.get("points", []) if isinstance(n, dict) else []:
                if p["id"] in self.points and self.points[p["id"]] != p["xy"]:
                    self.d(i, "le point %s a deux places" % p["id"])
                self.points[p["id"]] = p["xy"]
            if isinstance(n, dict):
                self.contours.update({x["id"]: x["xy"] for x in n.get("contours", [])})
                self.pieges += [{x: p[x] for x in ("n", "xy", "etat", "prise", "niche") if x in p} for p in n.get("pieges", [])]
            self.gestes |= {g["id"] for g in k.get("gestes", [])}
            self.repliques |= {r["id"] for r in k.get("repliques", []) + k.get("paroles", [])}
            self.choix |= {x["id"] for r in k.get("repliques", []) for x in r.get("choix", [])}
            self.drapeaux |= {p["pose"] for p in k.get("pas", []) if "pose" in p}
            self.issues |= {x["id"] for x in k.get("issues", [])}
            for a in k.get("acteurs", []) if f["sorte"] == "comportement" else []:
                self.etats.setdefault(a["qui"], set()).update(e["id"] for e in a["etats"])
        self.points.update(self.c["points"])
        self.pieges.sort(key=lambda p: p["n"])
        for p in histoire.lire(LIEUX)["points"]:
            self.points["lieu:" + p["id"]] = p["xy"]

    # ------------------------------------------------------------ vérifications
    def signal(self, s, ou):
        if not isinstance(s, dict) or s.get("sorte") not in SIGNAUX:
            return self.d(ou, "signal inconnu : %r" % (s.get("sorte") if isinstance(s, dict) else s))
        faut, peut = SIGNAUX[s["sorte"]]
        cles = set(s) - {"sorte", "detail"}
        if not faut <= cles or cles - faut - peut:
            self.d(ou, "signal %s : champs %s" % (s["sorte"], sorted(cles)))
            return
        if s["sorte"] == "distance":
            if s["op"] not in "<>" or ("cible" in s) == ("point" in s):
                self.d(ou, "signal distance mal formé")
        for k, table in (("qui", self.persos), ("cible", self.persos), ("point", self.points), ("zone", self.contours), ("geste", self.gestes), ("choix", self.choix),
                         ("replique", self.repliques), ("drapeau", self.drapeaux), ("noeud", self.h.fiches), ("objet", self.objets)):
            if k in s:
                self.dans(ou, k, s[k], table)
        if s["sorte"] == "etat":
            self.dans(ou, "état de %s" % s["qui"], s["etat"], self.etats.get(s["qui"], ()))
        for x in s.get("issues", []):
            self.dans(ou, "issue", x, self.issues)
        for x in s.get("de", []):
            self.signal(x, ou)

    def condition(self, c, ou):
        cle = next((k for k in CONDITIONS if k in c), None) if isinstance(c, dict) else None
        if cle is None or set(c) - {cle} != CONDITIONS[cle]:
            return self.d(ou, "condition inconnue : %s" % json.dumps(c, ensure_ascii=False))
        v = c[cle]
        if cle == "var":
            if v not in self.variables:
                self.d(ou, "variable inconnue : %s" % v)
            if c["op"] not in ("=", "dans"):
                self.d(ou, "opérateur inconnu : %s" % c["op"])
        elif cle in ("vivant", "mort"):
            self.dans(ou, "personnage", v, self.persos)
        elif cle in ("fait", "pas_fait"):
            self.dans(ou, "nœud", v, self.h.fiches)
        elif cle == "sait":
            self.dans(ou, "personnage", v["qui"], self.persos)
            self.dans(ou, "savoir", v["quoi"], self.savoirs)
        elif cle == "non":
            self.condition(v, ou)
        else:
            for x in v:
                self.condition(x, ou)

    def effet(self, e, ou):
        cle = next((k for k in EFFETS if k in e), None)
        if cle is None or set(e) - {cle, "si", "quoi"} != EFFETS[cle]:
            return self.d(ou, "effet inconnu : %s" % json.dumps(e, ensure_ascii=False))
        if "si" in e:
            self.condition(e["si"], ou)
        if cle in ("ecrit", "ajoute"):
            self.dans(ou, "variable", e[cle], self.variables)
        elif cle == "tue":
            self.dans(ou, "personnage", e[cle], self.persos)
        elif cle == "apprend":
            self.dans(ou, "personnage", e[cle]["qui"], self.persos | {"joueur"})
            self.dans(ou, "savoir", e[cle]["quoi"], self.savoirs)
        else:
            self.dans(ou, "objet", e[cle], self.objets)

    def tout_verifier(self, v, ou, cle=""):
        """Passe générale : tout signal, condition, effet, production et animation, où qu'il soit."""
        if isinstance(v, dict):
            for k, x in v.items():
                if k == "signal" or (k == "quand" and isinstance(x, dict)):
                    self.signal(x, ou)
                elif k == "si":
                    self.condition(x, ou)
                elif k == "conditions":
                    for e in x:
                        self.condition(e, ou)
                elif k in ("effets", "alors"):
                    for e in x:
                        self.effet(e, ou)
                elif k == "production" or (k == "anim" and isinstance(x, list)):
                    for b in x if isinstance(x, list) else [x]:
                        self.dans(ou, "besoin de production", b, self.prod)
                elif k in ("lance",) and isinstance(x, str):
                    self.dans(ou, "nœud lancé", x, self.h.fiches)
                elif k not in ("tests", "a_produire", "deroule", "a_transmettre"):
                    self.tout_verifier(x, ou, k)
        elif isinstance(v, list):
            for x in v:
                self.tout_verifier(x, ou, cle)

    # ------------------------------------------------------------ assemblage
    def geste(self, g, moment):
        c, ou = self.c, "%s, geste %s" % (moment, g["id"])
        e = g.get("entree") or {}
        self.dans(ou, "entree.action", e.get("action"), ACTIONS)
        self.dans(ou, "entree.mode", e.get("mode"), MODES)
        if g["id"] in c["sans_mise_en_place"]:
            return None
        nom = c["gestes_par_moment"].get(moment, {}).get(g["id"], g["id"])
        t = c["gestes"].get(nom)
        if t is None:
            self.d(ou, "pas de mise en place dans construction.json")
            return None
        r = {"id": g["id"], "action": e.get("action"), "mode": e.get("mode"), "portee_m": e.get("portee_m", 1.8)}
        for k in ("si", "fois_max", "apres", "montre"):
            if k in g:
                r[k] = g[k]
        s = [x for x in (g.get("signal"), c["signaux"]["gestes"].get(nom)) if x]
        if s:
            r["signal"] = s[0] if len(s) == 1 else {"sorte": "tous", "de": s}
        r["effets"] = g.get("effets", []) + t.get("effets", [])
        r.update({k: v for k, v in t.items() if k != "effets"})
        for k, table in (("point", self.points), ("acteur", self.c["acteurs"]), ("objet", self.objets), ("place", self.points), ("montre", self.objets), ("apres", self.gestes),
                         ("posture", POSTURES)):
            if k in r:
                self.dans(ou, k, r[k], table)
        return r

    def etape(self, i):
        f, c = self.h.fiches[i], self.c
        k, t = f["contenu"], c["etapes"].get(i)
        if t is None:
            self.d(i, "étape absente de construction.json")
            t = {"heure": 9, "vent": 0, "reprise": {}}
        dec = c["signaux"]["etapes"].get(i) or {x: v for x, v in k["declencheur"].items() if x != "detail"}
        if dec.get("sorte") == "arrivee" and "lieu" in dec:
            dec = {"sorte": "arrivee", "point": "lieu:" + dec["lieu"], "m": dec["rayon_m"]}
        self.signal(dec, i + ", déclencheur")
        r = {"id": i, "titre": f["titre"], "objectif": k["objectif_joueur"], "declencheur": dec, "conditions": f["conditions"], "heure": t["heure"], "vent": t["vent"],
             "reprise": t["reprise"], "fin": c["fins"].get(i, "fin"), "lances": c["lances"].get(i, []), "gestes": [], "paroles": [], "faits": [],
             "effets_fin": c["effets_fin"].get(i, []), "issue_defaut": c["issue_defaut"].get(i, ""), "violent": bool(c["issue_defaut"].get(i))}
        for e in r["effets_fin"]:
            self.effet(e, i)
        for x in r["lances"]:
            self.dans(i, "nœud lancé", x, self.h.fiches)
        rep = t["reprise"]
        for x in [rep.get("point")] + list(rep.get("places", {}).values()):
            if x:
                self.dans(i, "point de reprise", x, set(self.points) | {"traineau"})
        for x in rep.get("drapeaux", []):
            self.dans(i, "drapeau de reprise", x, self.drapeaux)
        for q, e in rep.get("etats", {}).items():
            self.dans(i, "état de reprise de " + q, e, self.etats.get(q, ()))
        propres = {}
        for m in f["enfants"]:
            mf = self.h.fiches[m]
            if mf["sorte"] != "jeu":
                continue
            r["faits"].append(m)
            r["gestes"] += [g for g in (self.geste(g, m) for g in mf["contenu"]["gestes"]) if g]
            for p in mf["contenu"].get("paroles", []):
                e = {x: p[x] for x in ("id", "qui", "texte", "si", "une_fois") if x in p}
                if p["id"] in c["signaux"]["paroles"]:
                    e["signal"] = propres[p["id"]] = c["signaux"]["paroles"][p["id"]]
                r["paroles"].append(e)
        r["pas"] = []
        for p in k["pas"]:
            e = {x: p[x] for x in ("id", "quand", "pose", "lance", "joue", "tait") if x in p}
            e["paroles"] = [x for x in p.get("paroles", []) if x not in propres]
            for x in p.get("paroles", []):
                self.dans("%s, pas %s" % (i, p["id"]), "parole", x, self.repliques)
            l = c["lances_pas"].get("%s.%s" % (i, p["id"]))
            if "%s.%s" % (i, p["id"]) in c["postures_pas"]:
                e["posture"] = c["postures_pas"]["%s.%s" % (i, p["id"])]
            e["lances"] = [x for x in (e.pop("lance", None), l) if x]
            r["pas"].append(e)
        self.dans(i, "pas de fin", r["fin"], {p["id"] for p in r["pas"]})
        r["issues"] = [self.issue(x) for x in k["issues"]]
        return r

    def issue(self, x):
        e = {"id": x["id"], "effets": list(x["effets"])}
        if "signal" in x:
            e["signal"] = x["signal"]
        if x.get("violente"):
            regles = {r["id"]: r for r in self.h.contenu("sys.mains")["regles"]}
            e["effets"] += regles["soir"]["effets"] + regles["premiere"]["effets"]
        return e

    def moment(self, i):
        f, c = self.h.fiches[i], self.c
        k, s = f["contenu"], f["sorte"]
        r = {"id": i, "sorte": s, "conditions": f["conditions"]}
        if s == "dialogue":
            r["filme"], r["debut"], r["repliques"] = k.get("filme", False), k["debut"], []
            miens = {x["id"] for x in k["repliques"]}
            for q in k["repliques"]:
                e = {x: q[x] for x in ("id", "qui", "texte", "si", "signal", "vers", "delai_s", "defaut", "duree_s") if x in q}
                e.update(c["signaux"]["delais"].get(q["id"], {}))
                if q["id"] in c["signaux"]["repliques"]:
                    e["garde"] = c["signaux"]["repliques"][q["id"]]
                if q["id"] in c["signaux"]["offres"]:
                    e["offre"] = c["signaux"]["offres"][q["id"]]
                e["choix"] = []
                for x in q.get("choix", []):
                    y = {z: x[z] for z in ("id", "texte", "vers", "signal", "issue") if z in x}
                    if x["id"] in c["signaux"]["choix"]:
                        y["fait"] = c["signaux"]["choix"][x["id"]]
                    self.dans(i, "réplique visée", x["vers"], miens)
                    e["choix"].append(y)
                for x in e.get("vers", []) + ([e["defaut"]] if e.get("defaut") else []):
                    self.dans(i, "réplique visée", x, miens | {y["id"] for y in e["choix"]})
                r["repliques"].append(e)
            for x in r["debut"]:
                self.dans(i, "réplique de début", x, miens)
        elif s == "comportement":
            r["acteurs"] = []
            for a in k["acteurs"]:
                self.dans(i, "acteur", a["qui"], c["acteurs"])
                etats = []
                for e in a["etats"]:
                    g = e.get("agit") or c["agit"].get(i, {}).get(a["qui"], {}).get(e["id"])
                    ou = "%s, %s, état %s" % (i, a["qui"], e["id"])
                    if g is None:
                        self.d(ou, "sans « agit »")
                        continue
                    self.dans(ou, "agit", g["sorte"], AGIT)
                    for x in ("point", "regarde", "ouvre"):
                        if x in g:
                            self.dans(ou, x, g[x], set(self.points) | set(c["acteurs"]) | {c["heros"], "traineau"})
                    if "posture" in g:
                        self.dans(ou, "posture", g["posture"], POSTURES)
                    if "parole" in e:
                        self.dans(ou, "parole", e["parole"], self.repliques)
                    for p in e["passe_a"]:
                        self.dans(ou, "passage", p["etat"], {x["id"] for x in a["etats"]})
                    etats.append({"id": e["id"], "agit": g, "passe_a": [{"etat": p["etat"], "signal": p["signal"]} for p in e["passe_a"]]})
                r["acteurs"].append({"qui": a["qui"], "etats": etats})
        elif s == "script":
            r["declencheurs"] = [{"id": x["id"], "signal": x["signal"]} for x in k["declencheurs"]]
            ids = {x["id"] for x in k["declencheurs"]}
            r["regles"] = []
            for x in k["regles"]:
                self.dans(i, "déclencheur", x["quand"], ids)
                e = {"id": x["id"], "quand": x["quand"], "alors": x["alors"]}
                e.update({z: x[z] for z in ("si", "issue", "lance") if z in x})
                if "issue" in x:
                    self.dans(i, "issue", x["issue"], self.issues)
                if x["id"] in c["signaux"]["regles"]:
                    e["signal"] = c["signaux"]["regles"][x["id"]]
                r["regles"].append(e)
            r["ordre_issues"] = k["reglages"]["ordre_issues"]
        elif s == "sequence_filmee":
            t = c["sequences"].get(i, {})
            self.dans(i, "dialogue", k["dialogue"], self.h.fiches)
            r.update({"dialogue": k["dialogue"], "origine": k["repere"].get("xy") or t.get("origine"), "marques": k["marques"], "caps": t.get("caps", []), "plans": []})
            miens = {x["id"] for x in self.h.contenu(k["dialogue"])["repliques"]} if k["dialogue"] in self.h.fiches else set()
            for p in k["plans"]:
                e = {x: p[x] for x in ("n", "duree_s", "si", "appareil") if x in p}
                e["repliques"] = p.get("repliques", [])
                e["delai_s"] = t.get("delais", {}).get(str(p["n"]), 0.6)
                for x in e["repliques"]:
                    self.dans(i, "réplique du plan", x, miens)
                r["plans"].append(e)
        return r

    def partie(self):
        h, c = self.h, self.c
        self.releve()
        for i in self.recit:
            self.tout_verifier(h.fiches[i], i)
        self.tout_verifier(c["signaux"], "construction.json")
        for groupe in ("etapes", "gestes", "choix", "repliques", "offres", "regles", "paroles"):
            for i, s in c["signaux"][groupe].items():
                self.signal(s, "construction.json, signaux.%s.%s" % (groupe, i))
        for n, x in c["obstacles"][0].items():
            if n == "point":
                self.dans("construction.json", "point", x, self.points)
        for i, a in c["acteurs"].items():
            self.dans("construction.json", "personnage", i, self.persos)
            for x in ("xy", "regarde"):
                if x in a:
                    self.dans("construction.json, " + i, "point", a[x], self.points)
        k = {i: h.contenu(i) for i in ("sys.mains", "sys.piste_pieges", "dp.p.1.e1.m2", "dp.p.2.e5.m1", "dp.p.2.e5.m2", "ihm.phrase", "ihm.choix_parole")}
        mains = k["sys.mains"]["reglages"]
        reglages = {**k["sys.piste_pieges"]["reglages"], **k["dp.p.1.e1.m2"]["reglages"], **k["dp.p.2.e5.m1"]["reglages"], **k["dp.p.2.e5.m2"]["reglages"], **mains["deplacement"],
                    **{"carabine." + x: v for x, v in mains["armes"]["carabine"].items() if x != "dispersion_deg"},
                    **{"carabine.dispersion." + x: v for x, v in mains["armes"]["carabine"]["dispersion_deg"].items()}}
        reglages = {x: float(v) for x, v in reglages.items() if isinstance(v, (int, float))}
        reglages["regard_portee_m"] = c["regard_portee_m"]
        quetes = []
        for q in c["quetes"]:
            f = h.fiches[q]
            quetes.append({"id": q, "titre": f["titre"], "conditions": f["conditions"], "etapes": [self.etape(e) for e in f["enfants"]]})
        moments = [self.moment(i) for i in self.recit if h.fiches[i]["sorte"] in ("dialogue", "comportement", "script", "sequence_filmee")]
        regles = {r["id"]: r for r in k["sys.mains"]["regles"]}
        objets = {}
        for i, o in self.objets.items():
            t = c["objets_depart"].get(i, {})
            objets[i] = {"etat": o.get("etat_initial", ""), "chez": t.get("chez", "")}
            if "point" in t:
                self.dans("construction.json, objets_depart", "point", t["point"], self.points)
                objets[i]["xy"] = self.points.get(t["point"])
            if "texte" in o:
                objets[i]["texte"] = o["texte"]
        for i in c["objets_depart"]:
            self.dans("construction.json, objets_depart", "objet", i, self.objets)
        for x in ("chez",):
            for e in c["morts_hors_script"].values():
                for y in e:
                    self.effet(y, "construction.json, morts_hors_script")
        return {
            "heros": c["heros"], "repere": REPERE, "reglages": reglages,
            "variables": {i: {"defaut": v.get("defaut"), "sauvegardee": bool(v.get("sauvegardee"))} for i, v in self.variables.items()},
            "noms": {i: h.registre("personnages")[i].get("nom", i) for i in [c["heros"]] + list(c["acteurs"])},
            "objets": objets, "points": self.points, "contours": self.contours, "pieges": self.pieges,
            "batiments": c["batiments"], "obstacles": c["obstacles"], "chemins": c["chemins"], "bornes": c["bornes"], "traineau": c["traineau"], "acteurs": c["acteurs"], "presents": c["presents"],
            "muets": c["muets"], "morts_hors_script": c["morts_hors_script"], "violence": regles["soir"]["effets"] + regles["premiere"]["effets"],
            "textes": {t["id"]: t["texte"] for t in k["ihm.phrase"]["textes"] + k["ihm.choix_parole"]["textes"]} | {"geste:" + i: t for i, t in c["verbes"].items()}, "fin_provisoire": c["fin_provisoire"],
            "quetes": quetes, "moments": moments}


def fautes(h, c):
    """(nom, fonction qui abîme (h, c)) : une faute de chaque sorte."""
    e1 = lambda h: h.fiches["dp.p.2.e1"]["contenu"]
    m1 = lambda h: h.fiches["dp.p.2.e1.m1"]
    s = lambda h: h.fiches["dp.p.2.e5.m1"]["contenu"]
    dlg = lambda h: h.fiches["dp.p.2.e5.m3"]["contenu"]
    return [
        ("sorte de signal", lambda h, c: e1(h)["pas"][1]["quand"].update(sorte="humeur")),
        ("champ de signal", lambda h, c: e1(h)["pas"][1]["quand"].update(couleur=1)),
        ("point", lambda h, c: e1(h)["pas"][2]["quand"].update(point="nulle_part")),
        ("contour", lambda h, c: s(h)["declencheurs"][2]["signal"].update(zone="mer")),
        ("geste", lambda h, c: e1(h)["pas"][1]["quand"].update(geste="danser")),
        ("état", lambda h, c: s(h)["declencheurs"][5]["signal"]["de"][2]["de"][0].update(etat="content")),
        ("réplique", lambda h, c: dlg(h)["repliques"][0].update(vers=["bonjour"])),
        ("choix", lambda h, c: s(h)["declencheurs"][6]["signal"].update(choix="c_rire")),
        ("nœud", lambda h, c: e1(h)["pas"][0]["quand"].update(noeud="dp.p.9")),
        ("condition", lambda h, c: h.fiches["dp.p.2.e6"]["conditions"].append({"aime": "abel"})),
        ("variable", lambda h, c: h.fiches["dp.p.2.e6"]["conditions"][1].update(var="p2_rien")),
        ("effet", lambda h, c: s(h)["regles"][5]["alors"].append({"chante": "abel"})),
        ("savoir", lambda h, c: s(h)["regles"][4]["alors"][0]["apprend"].update(quoi="rien")),
        ("entree.action", lambda h, c: m1(h)["contenu"]["gestes"][0]["entree"].update(action="lécher")),
        ("entree.mode", lambda h, c: m1(h)["contenu"]["gestes"][0]["entree"].update(mode="double")),
        ("animation", lambda h, c: m1(h)["contenu"]["gestes"][0].update(anim=["anim_rien"])),
        ("production", lambda h, c: m1(h)["production"].append("acc_rien")),
        ("geste sans mise en place", lambda h, c: c["gestes"].pop("relever")),
        ("état sans agit", lambda h, c: c["agit"]["dp.p.2.e5.m2"]["virgil_sligh"].pop("fuit")),
        ("étape sans construction", lambda h, c: c["etapes"].pop("dp.p.2.e4")),
        ("texte non résolu", lambda h, c: h.fiches["dp.p.2.e1"].update(titre="⟦abel⟧")),
    ]


def exporte(h, c):
    x = Export(h, c)
    try:
        p = x.partie()
    except (KeyError, TypeError, IndexError) as e:
        x.d("structure", "%s : %s" % (type(e).__name__, e))
        return None, x.defauts
    t = json.dumps(p, ensure_ascii=False)
    if "⟦" in t:
        x.d("textes", "une référence n'est pas résolue (⟦)")
    return t, x.defauts


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    h, c = histoire.charger("dernieres_peaux"), histoire.lire(CONSTRUCTION)
    if "--essai-fautes" in sys.argv:
        ratees = 0
        for nom, abime in fautes(h, c):
            h2, c2 = copy.copy(h), copy.deepcopy(c)
            h2.fiches = copy.deepcopy(h.fiches)
            abime(h2, c2)
            _, defauts = exporte(h2, c2)
            print(("refusée  " if defauts else "ACCEPTÉE ") + nom + (" : " + defauts[0] if defauts else ""))
            ratees += not defauts
        return 1 if ratees else 0
    if "--sans-controle" not in sys.argv:
        r = subprocess.run([sys.executable, str(RACINE / "tools/histoire_controle.py")], capture_output=True, text=True, encoding="utf-8")
        if r.returncode:
            print(r.stdout[-3000:])
            return 1
    t, defauts = exporte(h, c)
    for f, raison in h.illisibles:
        defauts.append("%s : %s" % (f, raison))
    defauts += ["nom non résolu : %s" % (x,) for x in getattr(h.noms, "defauts", [])]
    if defauts:
        print("\n".join(defauts))
        print("%d défauts : rien n'est écrit" % len(defauts))
        return 1
    SORTIE.mkdir(parents=True, exist_ok=True)
    (SORTIE / "partie.json").write_text(t, encoding="utf-8", newline="\n")
    sources = sorted(str(h.chemins[i].relative_to(RACINE)).replace("\\", "/") for i in h.fiches if i.startswith(tuple(c["quetes"])))
    (SORTIE / "manifeste.json").write_text(json.dumps({"engendre_par": "tools/histoire_export.py", "empreinte": hashlib.sha256(t.encode()).hexdigest()[:16],
                                                       "repere": REPERE, "sources": sources}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print("partie.json : %d Ko, %d fichiers de récit" % (len(t.encode()) // 1024, len(sources)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
