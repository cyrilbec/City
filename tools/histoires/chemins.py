"""Chemins d'une histoire, déduits de histoire.json sans lancer Unreal : comment atteindre chaque fin, et où sont
les acteurs et la caméra à chaque plan. Sert à fabrique.py, tri.py et catalogue.py.

    python tools/histoires/chemins.py <id> [--sobre]     une ligne par fin : choix à donner à l'essai, étape de départ possible

Suit les règles du moteur (VCHistoires, VCRecit, VCEssai) : à corriger ici si elles changent.
"""
import heapq, itertools, json, math, sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
DOSSIER = RACINE / "unreal" / "VieuxCarre" / "Data" / "histoires"


def charger(ident):
    return json.loads((DOSSIER / ident / "histoire.json").read_text(encoding="utf-8"))


def toutes():
    return sorted(p.name for p in DOSSIER.iterdir() if (p / "histoire.json").exists() and not p.name.startswith("_"))


def liste(v):
    return [v] if isinstance(v, str) else list(v or [])


def utiles(h):
    """Les souvenirs testés quelque part : les seuls qui changent le cours de l'histoire."""
    r = set()

    def va(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k in ("si", "sauf") and isinstance(v, list):
                    r.update(v)
                else:
                    va(v)
        elif isinstance(x, list):
            for y in x:
                va(y)
    va(h)
    return r


# ce que l'essai ne sait pas provoquer : laisser expirer une étape à temps, abîmer la voiture
INJOUABLES = {"temps", "casse"}


class Sim:
    """L'essai : sauvegarde neuve, personnage féminin, images dures sauf « sobre », pas de pluie."""

    def __init__(self, h, sobre=False):
        self.h, self.sobre = h, sobre
        self.etapes, self.dialogues = h.get("etapes", {}), h.get("dialogues", {})
        self.utiles = utiles(h)

    def vrai(self, x, mem, nuit=False):
        for s in x.get("si", []):
            if s != "joueur.femme" and s not in mem:
                return False
        for s in x.get("sauf", []):
            if s == "joueur.femme" or s in mem:
                return False
        if x.get("images") and (x["images"] == "dures") == self.sobre:
            return False
        if x.get("moment") and (x["moment"] == "soir") != nuit:
            return False
        return not x.get("pluie")

    def presents(self, nom, mem, vus=()):
        e = self.etapes.get(nom, {})
        r = self.presents(e["base"], mem, (*vus, nom)) if e.get("base") in self.etapes and e.get("base") not in vus else {}
        for k, v in e.get("presents", {}).items():
            if isinstance(v, dict) and self.vrai(v, mem):
                r[k] = v
            else:
                r.pop(k, None)
        return r

    def plans(self, e, mem):
        """Plans joués (conditions, version retenue), dans l'ordre des captures « cine_<nom>_planN »."""
        return [{**p, **p["sobre"]} if self.sobre and "sobre" in p else p for p in e.get("plans", []) if self.vrai(p, mem)]

    def retenus(self, e, mem, casse=False):
        """Souvenirs posés par l'étape elle-même (entrée, actions, pauses, objets examinés)."""
        mem = set(mem) | set(liste(e.get("retenir")))
        # les « actions » d'une course ne sont jouées que si la caisse est abîmée (clé « abime »)
        actions = [*e.get("entree", []), *(e.get("actions", []) if casse or e.get("type") != "course" else [])]
        for p in e.get("pauses", []):
            actions += p.get("actions", [])
        if e.get("type") == "cinema":
            for p in self.plans(e, mem):
                actions += p.get("actions", [])
        for a in actions:
            if a.get("retenir") and self.vrai(a, mem):
                mem.add(a["retenir"])
        if e.get("type") in ("examiner", "chercher"):
            objets = [o for o in e.get("objets", []) if self.vrai(o, mem)]
            for o in objets[:int(e.get("nombre", len(objets)))]:
                mem.update(liste(o.get("retenir")))
        return mem

    def dialogue(self, nom, mem):
        """Toutes les façons de mener la conversation : [(souvenirs utiles après, choix donnés)], les plus courtes d'abord."""
        d = self.dialogues.get(nom)
        if not d:
            return [(frozenset(mem), [])]
        noeuds = d["noeuds"]
        maxi = max([c.get("mini", 0) for n in noeuds.values() for c in n.get("choix", [])] or [0])
        sorties, vus = {}, set()
        file = [(d.get("debut", "debut"), frozenset(mem), frozenset(), 0, [])]
        k = 0
        while k < len(file) and k < 20000:
            n, m, uses, pris, choix = file[k]
            k += 1
            x = noeuds.get(n)
            if x is None:
                sorties.setdefault(m, choix)
                continue
            m = m | (set(liste(x.get("retenir"))) & self.utiles)
            etat = (n, m, uses, min(pris, maxi))
            if etat in vus:
                continue
            vus.add(etat)
            c = x.get("choix")
            if not c:
                if x.get("vers"):
                    file.append((x["vers"], m, uses, pris, choix))
                else:
                    sorties.setdefault(m, choix)
                continue
            offerts = [q for q in c if not (q.get("une_fois") and (q.get("texte"), q.get("vers")) in uses)
                       and pris >= q.get("mini", 0) and self.vrai({"si": q.get("si", []), "sauf": q.get("sauf", [])}, m)] or [c[-1]]
            for i, q in enumerate(offerts):
                u = uses | {(q.get("texte"), q.get("vers"))} if q.get("une_fois") else uses
                file.append((q.get("vers", ""), m, u, pris + 1, choix + [i]))
            if x.get("temps") and x.get("sinon"):
                file.append((x["sinon"], m, uses, pris + 1, choix + [9]))
        return [(m, c) for m, c in sorties.items()]

    def issues(self, e):
        """Issues possibles d'une étape : [(issue, drapeau nécessaire à l'essai)]."""
        t = e.get("type")
        r = [("", None)]
        if t == "course":
            r = [("gagne", None), ("perdu", "rate")]
        elif t == "poursuivre":
            r = [("rattrape", None), ("essouffle", None)]
        if e.get("limite"):
            r.append(("temps", "temps"))          # l'essai agit tout de suite : il ne laisse pas expirer une étape
        return r

    def suivante(self, e, mem, issue, nuit):
        s = e.get("suite")
        if isinstance(s, str):
            return s
        for c in s or []:
            if (not c.get("issue") or c["issue"] == issue) and self.vrai(c, mem, nuit):
                return c.get("vers")
        return None

    def pas(self, nom, mem, nuit):
        """Sorties d'une étape : [(étape suivante, souvenirs utiles, choix, issue, drapeau, nuit)]."""
        e = self.etapes[nom]
        if e.get("moment"):
            nuit = e["moment"] == "soir"
        if e.get("type") == "attendre":
            nuit = e.get("moment", "soir") == "soir"
        base = frozenset(self.retenus(e, mem) & self.utiles)
        r = []
        departs = [(base, None)]
        if e.get("type") == "course" and e.get("actions"):
            departs.append((frozenset(self.retenus(e, mem, True) & self.utiles), "casse"))
        for depart, etat in departs:
            for apres, choix in (self.dialogue(e.get("dialogue"), depart) if e.get("type") == "parler" else [(depart, [])]):
                for issue, drapeau in self.issues(e):
                    v = self.suivante(e, apres, issue, nuit)
                    if v in self.etapes:
                        r.append((v, apres, choix, issue, etat or drapeau, nuit))
        if e.get("echec") and e["echec"] != nom and e["echec"] in self.etapes:
            r.append((e["echec"], base, [], "echec", "rate", nuit))
        return r

    def fins(self, depart=None):
        """{étape de fin: chemin}, chemin = [(étape, choix, issue, drapeau, souvenirs à l'entrée)] : le moins exigeant puis le plus court."""
        num = itertools.count()
        file = [((0, 0, 0), next(num), depart or self.h.get("debut"), frozenset(), False, [])]
        vus, r = set(), {}
        while file:
            (nd, n, nc), _, nom, mem, nuit, chemin = heapq.heappop(file)
            if nom not in self.etapes or (nom, mem, nuit) in vus:
                continue
            vus.add((nom, mem, nuit))
            if self.etapes[nom].get("type") == "fin":
                r.setdefault(nom, chemin + [(nom, [], "", None, mem)])
                continue
            for v, apres, choix, issue, drapeau, nu in self.pas(nom, mem, nuit):
                cout = (nd + (10 if drapeau in INJOUABLES else 1 if drapeau else 0), n + 1, nc + len(choix))
                heapq.heappush(file, (cout, next(num), v, apres, nu, chemin + [(nom, choix, issue, drapeau, mem)]))
        return r

    def rejouer(self, depart, choix, rate=False):
        """Ce que fait l'essai depuis « depart » avec ces choix et une sauvegarde neuve : liste des étapes traversées."""
        nom, mem, nuit, i, suite = depart, frozenset(), False, 0, []
        while nom in self.etapes and len(suite) < 400:
            suite.append(nom)
            e = self.etapes[nom]
            if e.get("type") == "fin":
                break
            if e.get("moment"):
                nuit = e["moment"] == "soir"
            mem = frozenset(self.retenus(e, mem) & self.utiles)
            if e.get("type") == "attendre":
                nuit = e.get("moment", "soir") == "soir"
            if e.get("type") == "parler":
                mem, i = self._parler(e.get("dialogue"), mem, choix, i)
            issue = {"course": "perdu" if rate else "gagne", "poursuivre": "rattrape"}.get(e.get("type"), "")
            if rate and e.get("echec") and e["echec"] != nom and e.get("type") in ("filer", "poursuivre", "fuir", "infiltrer", "barque"):
                nom, rate = e["echec"], False
                continue
            nom = self.suivante(e, mem, issue, nuit)
        return suite

    def _parler(self, nom, mem, choix, i):
        d = self.dialogues.get(nom)
        if not d:
            return mem, i
        n, uses, pris, tours = d.get("debut", "debut"), set(), 0, 0
        while n in d["noeuds"] and tours < 200:
            tours += 1
            x = d["noeuds"][n]
            mem = mem | (set(liste(x.get("retenir"))) & self.utiles)
            c = x.get("choix")
            if not c:
                n = x.get("vers", "")
                continue
            offerts = [q for q in c if not (q.get("une_fois") and (q.get("texte"), q.get("vers")) in uses)
                       and pris >= q.get("mini", 0) and self.vrai({"si": q.get("si", []), "sauf": q.get("sauf", [])}, mem)] or [c[-1]]
            k = choix[i] if i < len(choix) else 0
            i += 1
            pris += 1
            if k == 9 and x.get("temps") and x.get("sinon"):
                n = x["sinon"]
                continue
            q = offerts[min(0 if k == 9 else k, len(offerts) - 1)]
            uses.add((q.get("texte"), q.get("vers")))
            n = q.get("vers", "")
        return mem, i

    def essais(self, complet=False):
        """Les essais à lancer : un par fin ; après le premier, départ au dernier acte qui donne la même suite."""
        actes = {a.get("debut") for a in self.h.get("actes", [])}
        r = []
        for fin, chemin in sorted(self.fins().items(), key=lambda x: -len(x[1])):
            drapeaux = {p[3] for p in chemin if p[3]}
            choix = [c for p in chemin for c in p[1]]
            x = {"fin": fin, "nom_fin": self.etapes[fin].get("fin", fin), "choix": choix, "depart": None,
                 "rate": "rate" in drapeaux, "injouable": bool(drapeaux & INJOUABLES), "etapes": [p[0] for p in chemin]}
            if r and not complet and not x["injouable"]:
                for k in range(len(chemin) - 1, 0, -1):
                    if chemin[k][0] not in actes:
                        continue
                    reste = [c for p in chemin[k:] for c in p[1]]
                    if self.rejouer(chemin[k][0], reste, x["rate"]) == x["etapes"][k:]:
                        x.update(depart=chemin[k][0], choix=reste)
                        break
            x["verifie"] = self.rejouer(x["depart"] or self.h.get("debut"), x["choix"], x["rate"])[-1:] == [fin]
            r.append(x)
        return r

    # ------------------------------------------------------------- places et caméra

    def cadrages(self, chemin=None):
        """Plans de cinéma avec positions calculées, le long d'un chemin (ou de tous les chemins de fin).
        Rend des dicts : etape, nom (de la capture), n, cam, cible, champ, acteurs {id: (pos, cap)}, parlent, plan, moment."""
        chemins = [chemin] if chemin else list(self.fins().values())
        vus, r = set(), []
        for ch in chemins:
            scene, joueur, moment = {}, None, self.h.get("moment", "")
            depart = self.h.get("depart", {})
            if depart.get("a"):
                joueur = (tuple(depart["a"][:3]), depart.get("cap", 0))
            for nom, _, _, _, mem in ch:
                e = self.etapes[nom]
                moment = e.get("moment", moment)
                if e.get("reprise"):
                    q = e["reprise"]
                    joueur = (tuple(q[:3]), q[3] if len(q) > 3 else 0)
                la = self.presents(nom, mem)
                for k in list(scene):
                    if k not in la:
                        del scene[k]
                for k, v in la.items():
                    p = point(v.get("a"), scene, joueur)
                    if "bord" in v:
                        scene[k] = None
                    elif p and (not scene.get(k) or (not v.get("garder") and math.dist(p[:2], scene[k][0][:2]) > 350)):
                        cap = v.get("cap", 0)
                        vers = point(v.get("vers"), scene, joueur)
                        if vers:
                            cap = math.degrees(math.atan2(vers[1] - p[1], vers[0] - p[0]))
                        scene[k] = (p, cap)
                    elif k not in scene:
                        scene[k] = None
                for a in e.get("entree", []):
                    joueur = agir(a, scene, joueur)
                if e.get("type") == "cinema":
                    if e.get("joueur"):
                        joueur = (tuple(e["joueur"][:3]), e.get("cap", 0))
                    for n, p in enumerate(self.plans(e, mem), 1):
                        duree = max(p.get("duree", 6), 0.5)
                        actions = sorted([*(e.get("actions", []) if n == 1 else []), *p.get("actions", [])], key=lambda a: a.get("t", 0))
                        actions = [a for a in actions if self.vrai(a, mem)]
                        for a in actions:
                            if a.get("t", 0) <= duree * 0.55:
                                joueur = agir(a, scene, joueur, duree * 0.55 - a.get("t", 0))
                        u = 0.55
                        s = u * 0.35 + u * u * (3 - 2 * u) * 0.65
                        de = point(p.get("de"), scene, joueur)
                        vers = point(p.get("vers"), scene, joueur) or de
                        reg = cible(p, "regarde", scene, joueur)
                        fin = cible(p, "regarde_fin", scene, joueur) or reg
                        cle = (nom, n, str(p.get("de")), str(p.get("regarde")))
                        if de and reg and cle not in vus:
                            vus.add(cle)
                            champ = p.get("champ", 40)
                            r.append({"etape": nom, "nom": e.get("nom", "x"), "n": n, "cam": mele(de, vers, s), "cible": mele(reg, fin, s),
                                      "champ": champ + (p.get("champ_fin", champ) - champ) * s, "acteurs": dict(scene),
                                      "parlent": [a.get("qui", "narrateur") for a in actions if "dit" in a], "plan": p,
                                      "moment": moment, "joueur": None if e.get("cacher_joueur") else joueur,
                                      "assis": {k for k, v in la.items() if assis(v.get("anim"))}})
                        for a in actions:
                            joueur = agir(a, scene, joueur)
                if e.get("type") == "film":                                 # les plans sont posés par les actions, puis par chaque geste
                    if e.get("joueur"):
                        joueur = (tuple(e["joueur"][:3]), e.get("cap", 0))
                    suite = list(e.get("actions", []))
                    for c in e.get("cibles", []):
                        if self.vrai(c, mem):
                            suite += c.get("actions", []) + c.get("chaque", []) + [a for q in c.get("pressions", []) for a in q]
                    n = 0
                    for a in suite:
                        if not self.vrai(a, mem):
                            continue
                        joueur = agir(a, scene, joueur)
                        p = a.get("plan")
                        if not p:
                            continue
                        n += 1
                        de, reg = point(p.get("de"), scene, joueur), cible(p, "regarde", scene, joueur)
                        cle = (nom, n, str(p.get("de")), str(p.get("regarde")))
                        if de and reg and cle not in vus:
                            vus.add(cle)
                            r.append({"etape": nom, "nom": p.get("nom", "?"), "n": n, "film": True, "cam": de, "cible": reg, "champ": p.get("champ", 40),
                                      "acteurs": dict(scene), "parlent": [], "plan": p, "moment": moment,
                                      "joueur": None if p.get("cacher_joueur") else joueur, "assis": {k for k, v in la.items() if assis(v.get("anim"))}})
                for a in e.get("actions", []) if e.get("type") not in ("cinema", "film") else []:
                    joueur = agir(a, scene, joueur)
                if e.get("qui") in scene and e.get("chemin"):
                    q = point(e["chemin"][-1], scene, joueur)
                    if q:
                        scene[e["qui"]] = (q, scene[e["qui"]][1] if scene[e["qui"]] else 0)
                if e.get("type") in ("aller", "infiltrer") and joueur:
                    q = point(e.get("ou") or e.get("but"), scene, joueur)
                    if q:
                        joueur = (q, joueur[1])
        return r


def assis(anim):
    return str(anim).startswith("sit") or anim == "assis"


def mele(a, b, s):
    return tuple(x + (y - x) * s for x, y in zip(a, b))


def point(v, scene, joueur):
    """Lieu du fichier -> (x, y, z) en cm, ou None si on ne peut pas le savoir."""
    if isinstance(v, str):
        q = v.removeprefix("tete:")
        a = joueur if q == "joueur" else scene.get(q)
        return a[0] if a else None
    if not isinstance(v, list) or len(v) < 3:
        return None
    if isinstance(v[0], str):
        a = joueur if v[0] == "joueur" else scene.get(v[0])
        if not a or len(v) < 4:
            return None
        (x, y, z), cap = a
        c, s = math.cos(math.radians(cap)), math.sin(math.radians(cap))
        return (x + v[1] * c - v[2] * s, y + v[1] * s + v[2] * c, z + v[3])
    return tuple(v[:3])


def cible(p, cle, scene, joueur):
    q = point(p.get(cle), scene, joueur)
    if q and isinstance(p.get(cle), str):
        q = (q[0], q[1], q[2] + (160 if p[cle].startswith("tete:") else p.get("hauteur", 140)))
    return q


def agir(a, scene, joueur, ecoule=None):
    """Applique une action aux places. « ecoule » : secondes depuis son début (None : terminée)."""
    q = a.get("qui")
    p = point(a.get("joueur"), scene, joueur)
    if p:
        joueur = (p, a.get("cap", joueur[1] if joueur else 0))
    ancien = scene.get(q) if q else None
    p = point(a.get("place"), scene, joueur)
    if p and q:
        ancien = scene[q] = (p, a.get("cap", ancien[1] if ancien else 0))
    elif ancien and "cap" in a and "dit" not in a:
        ancien = scene[q] = (ancien[0], a["cap"])
    if q and a.get("va") and ancien:
        reste = None if ecoule is None else ecoule * a.get("vitesse", 100)
        ici = ancien[0]
        cap = ancien[1]
        for v in a["va"]:
            but = point(v, scene, joueur)
            if not but:
                break
            d = math.dist(ici, but)
            if d > 1:
                cap = math.degrees(math.atan2(but[1] - ici[1], but[0] - ici[0]))
            if reste is not None and reste < d:
                ici = mele(ici, but, reste / d)
                break
            ici = but
            if reste is not None:
                reste -= d
        scene[q] = (ici, cap)
    return joueur


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    args = [x for x in sys.argv[1:] if not x.startswith("--")]
    if not args:
        sys.exit("usage : chemins.py <id> [--sobre] [--complet]")
    sim = Sim(charger(args[0]), "--sobre" in sys.argv)
    essais = sim.essais("--complet" in sys.argv)
    for x in essais:
        notes = [n for n, c in (("demande -VCHistoireRate", x["rate"]), ("pas jouable par l'essai (étape qui expire, ou caisse abîmée)", x["injouable"]),
                                ("choix à vérifier : le rejeu ne retombe pas sur cette fin", not x["verifie"])) if c]
        print(f"{x['fin']} ({x['nom_fin']}) : depuis {x['depart'] or 'le début'}, {len(x['etapes'])} étapes, "
              f"choix {','.join(map(str, x['choix'])) or '-'}" + (" — " + " ; ".join(notes) if notes else ""))
    perdues = [n for n, e in sim.etapes.items() if e.get("type") == "fin" and n not in {x["fin"] for x in essais}]
    if perdues:
        print("fins qu'aucune suite de choix n'atteint : " + ", ".join(perdues))
