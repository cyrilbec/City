"""Durée de jeu estimée pour chaque fin d'une histoire, sans Unreal.

    python tools/histoires/duree.py <id>… | --tout [--essai] [--detail]

Voix (prises .wav, sinon longueur du texte), cinématiques (plans, répliques comprises), trajets (à pied, en barque,
en voiture, au pas de celui qu'on suit), choix et lectures. Cible : 25 à 40 min.
Joueur supposé : première partie sans échec, curieux (il pose les questions « une_fois » avant de conclure), qui
cherche un peu son chemin. « --essai » : durée du déroulé scripté (sert à fabrique.py pour le délai maximal).
C'est une estimation : les hésitations, les échecs rejoués et la flânerie ne sont pas comptés.
"""
import math, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chemins import DOSSIER, Sim, charger, liste, toutes, agir, point   # noqa: E402

CIBLE = (25, 40)                       # minutes
# vitesses en cm/s ; « essai » est calé sur le déroulé des bêtes d'Arceneaux (19 min), à 10 % près
JOUEUR = {"marche": 300, "course": 450, "barque": 420, "voiture": 900, "accroupi": 150, "detour": 1.25,
          "reperage": 8.0, "choix": lambda n: 2.5 + 1.5 * n, "lecture": 14.0, "curieux": True, "attente_ronde": 45.0}
ESSAI = {"marche": 450, "course": 480, "barque": 450, "voiture": 1000, "accroupi": 250, "detour": 1.0,
         "reperage": 1.0, "choix": lambda n: 2.3, "lecture": 0.0, "curieux": False, "attente_ronde": 20.0}
POSTES = ("voix", "cinématiques", "trajets", "choix et lectures")


def longueur(points):
    return sum(math.dist(a[:2], b[:2]) for a, b in zip(points, points[1:]))


class Duree:
    def __init__(self, ident, profil=JOUEUR):
        self.id, self.p = ident, profil
        self.h = charger(ident)
        self.sim = Sim(self.h)
        self.dossier = DOSSIER / ident / "voix"
        self.estimees = set()                  # répliques sans prise : durée déduite du texte

    # ------------------------------------------------------------- répliques

    def voix(self, nom, texte):
        """Secondes d'une prise ; sans prise, d'après le texte (13,3 caractères par seconde sur 325 prises)."""
        f = self.dossier / f"{nom}.wav"
        if f.exists():
            return max(0.0, (f.stat().st_size - 44) / 48000.0)
        self.estimees.add(nom)
        return 0.9 + len(texte) / 15.9

    def action_dite(self, a):
        import hashlib
        cle = f"{a.get('qui') or 'narrateur'}|{a['dit']}"
        nom = a.get("voix") or "d_" + hashlib.md5(cle.encode("utf-8")).hexdigest()[:10]
        return max(self.voix(nom, a["dit"]) + 0.35, 1.5)

    def scene(self, actions, duree, mem):
        """Actions datées sur « duree » secondes : (longueur réelle, temps parlé). Deux répliques ne se chevauchent pas."""
        libre, parle = 0.0, 0.0
        for a in sorted(actions, key=lambda a: a.get("t", 0)):
            if "dit" in a and self.sim.vrai(a, mem):
                d = self.action_dite(a)
                libre = max(libre, a.get("t", 0)) + d
                parle += d
        return max(duree, libre), parle

    def dialogue(self, nom, mem, choix):
        """(secondes de répliques, secondes de choix) pour les choix donnés, plus les questions annexes d'un curieux."""
        d = self.sim.dialogues.get(nom)
        if not d:
            return 0.0, 0.0
        noeuds, mem = d["noeuds"], set(mem)
        n, uses, vues, pris, i, parle, decide, tours = d.get("debut", "debut"), set(), set(), 0, 0, 0.0, 0.0, 0

        def lignes(n):
            t = 0.0
            for k, l in enumerate(noeuds[n].get("lignes", []), 1):
                if not self.sim.vrai(l, mem):
                    continue
                t += max(self.voix(l.get("id") or f"{nom}_{n}_{k}", l["texte"]), 0.8) + 0.2
            return t

        while n in noeuds and tours < 200:
            tours += 1
            x = noeuds[n]
            parle += lignes(n)
            mem |= set(liste(x.get("retenir")))
            c = x.get("choix")
            if not c:
                n = x.get("vers", "")
                continue
            offerts = [q for q in c if not (q.get("une_fois") and (q.get("texte"), q.get("vers")) in uses)
                       and pris >= q.get("mini", 0) and self.sim.vrai({"si": q.get("si", []), "sauf": q.get("sauf", [])}, mem)] or [c[-1]]
            k = choix[i] if i < len(choix) else 0
            i += 1
            pris += 1
            decide += self.p["choix"](len(offerts))
            if k == 9 and x.get("temps") and x.get("sinon"):
                n = x["sinon"]
                continue
            q = offerts[min(0 if k == 9 else k, len(offerts) - 1)]
            if self.p["curieux"]:
                for autre in offerts:
                    cle = (autre.get("texte"), autre.get("vers"))
                    if autre is q or not autre.get("une_fois") or cle in vues:
                        continue
                    # question annexe : comptée si elle ramène à ce même choix
                    m, t, pas = autre.get("vers"), 0.0, 0
                    while m in noeuds and m != n and not noeuds[m].get("choix") and pas < 30:
                        t, m, pas = t + lignes(m), noeuds[m].get("vers"), pas + 1
                    if m == n:
                        vues.add(cle)
                        parle += t + lignes(n)
                        decide += self.p["choix"](len(offerts))
            uses.add((q.get("texte"), q.get("vers")))
            n = q.get("vers", "")
        return parle, decide

    # ------------------------------------------------------------- un chemin

    def chemin(self, chemin):
        """{poste: secondes} pour un chemin de Sim.fins()."""
        r = dict.fromkeys(POSTES, 0.0)
        p, sim, h = self.p, self.sim, self.h
        dep = h.get("depart", {}).get("a")
        joueur = (tuple(dep[:3]), h["depart"].get("cap", 0)) if dep else None
        scene, barque = {}, None
        actes = {a.get("debut") for a in h.get("actes", [])}

        def aller(q, vitesse="marche", rayon=0.0):
            nonlocal joueur
            if not q:
                return
            if joueur:
                d = max(0.0, math.dist(joueur[0][:2], q[:2]) - rayon)
                if d < 2e5:
                    r["trajets"] += d * p["detour"] / p[vitesse]
            joueur = (tuple(q[:3]), joueur[1] if joueur else 0)

        aller(point(h.get("decouverte", {}).get("a"), scene, joueur))
        for nom, choix, _, _, mem in chemin:
            e = sim.etapes[nom]
            t = e.get("type")
            la = sim.presents(nom, mem)
            for k in list(scene):
                if k not in la:
                    del scene[k]
            for k, v in la.items():
                q = point(v.get("a"), scene, joueur)
                if q and (not v.get("garder") or k not in scene):
                    scene[k] = (q, v.get("cap", 0))
            for a in e.get("entree", []):
                if sim.vrai(a, mem):
                    joueur = agir(a, scene, joueur)
            if nom in actes:
                r["cinématiques"] += 5.0
            if t not in ("cinema", "scene", "fin", "attendre"):
                r["choix et lectures"] += p["reperage"]

            if t == "cinema":
                if e.get("joueur"):
                    joueur = (tuple(e["joueur"][:3]), e.get("cap", 0))
                total, parle = 1.35, 0.0
                for n, plan in enumerate(sim.plans(e, mem)):
                    actions = [*(e.get("actions", []) if n == 0 else []), *plan.get("actions", [])]
                    d, v = self.scene(actions, max(plan.get("duree", 6), 0.5), mem)
                    total, parle = total + d, parle + v
                    for a in sorted(actions, key=lambda a: a.get("t", 0)):
                        if sim.vrai(a, mem):
                            joueur = agir(a, scene, joueur)
                r["voix"] += parle
                r["cinématiques"] += total - parle
            elif t == "scene":
                d, v = self.scene(e.get("actions", []), e.get("duree", 5), mem)
                r["voix"] += v
                r["cinématiques"] += d - v
            elif t == "parler":
                a = scene.get(e.get("qui"))
                if a:
                    aller(a[0], rayon=200)
                parle, decide = self.dialogue(e.get("dialogue"), mem, choix)
                r["voix"] += parle
                r["choix et lectures"] += decide
            elif t in ("examiner", "chercher"):
                objets = [o for o in e.get("objets", []) if sim.vrai(o, mem)]
                for o in objets[:int(e.get("nombre", len(objets)))]:
                    aller(point(o.get("a"), scene, joueur), rayon=150)
                    if p["lecture"]:
                        r["choix et lectures"] += 4.0 + len(o.get("texte", "")) / p["lecture"]
                    else:
                        r["choix et lectures"] += 2.0
            elif t in ("suivre", "filer", "poursuivre"):
                route = [q for q in (point(v, scene, joueur) for v in e.get("chemin", [])) if q]
                a = scene.get(e.get("qui"))
                if a:
                    route.insert(0, a[0])
                vitesse = e.get("vitesse", 110)
                pauses = sum(x.get("duree", 2.5) for x in e.get("pauses", []))
                r["trajets"] += longueur(route) / vitesse + pauses
                if route:
                    joueur = (tuple(route[-1]), 0)
                    scene[e.get("qui")] = (tuple(route[-1]), 0)
            elif t == "barque":
                pl = e.get("placer")
                if pl:
                    aller(pl[:3], rayon=300)
                    barque = tuple(pl[:3])
                elif barque is None and joueur:
                    barque = joueur[0]
                route = ([barque] if barque else []) + [q for q in (point(v, scene, joueur) for v in e.get("chemin", [])) if q]
                but = point(e.get("ou"), scene, joueur)
                if but:
                    route.append(but)
                d = max(0.0, longueur(route) - e.get("rayon", 500))
                r["trajets"] += 3.0 + d * (1 + (p["detour"] - 1) / 2) / p["barque"]
                if route:
                    barque = tuple(route[-1][:3])
                    joueur = (barque, 0)
            elif t == "course":
                route = [e["depart"], *(e.get("pilote") or e.get("route", []))]
                aller(e["depart"][:3], rayon=200)
                r["trajets"] += longueur(route) * (1 + (p["detour"] - 1) / 2) / p["voiture"]
                joueur = (tuple(route[-1][:3]), 0)
            elif t == "fuir":
                aller(point(e.get("vers"), scene, joueur), "course", e.get("rayon", 300))
            elif t == "aller":
                for v in e.get("essai_chemin", []):
                    aller(point(v, scene, joueur), "course")
                aller(point(e.get("ou"), scene, joueur), rayon=e.get("rayon", 250))
            elif t == "infiltrer":
                if e.get("reprise"):
                    joueur = joueur or (tuple(e["reprise"][:3]), 0)
                aller(point(e.get("but"), scene, joueur), "accroupi", e.get("rayon", 150))
                r["trajets"] += p["attente_ronde"]
            elif t == "porter":
                aller(point(e.get("vers"), scene, joueur), rayon=e.get("rayon", 200))
            elif t in ("prendre", "donner"):
                a = scene.get(e.get("objet" if t == "prendre" else "qui"))
                if a:
                    aller(a[0], rayon=150)
                r["choix et lectures"] += 3.0
            elif t == "attendre":
                r["cinématiques"] += 4.0
            elif t == "rencontre":
                aller(point(e.get("ou"), scene, joueur), rayon=200)
                r["voix"] += 30.0
            elif t == "fin":
                r["choix et lectures"] += 5.0 + (len(e.get("texte", "")) / p["lecture"] if p["lecture"] else 0.0)

            if t != "cinema":
                # la scène garde l'état d'arrivée des actions
                for a in e.get("actions", []) if t != "course" else []:
                    if sim.vrai(a, mem):
                        joueur = agir(a, scene, joueur)
        return r

    def fins(self):
        """{étape de fin: {poste: secondes}}"""
        return {fin: self.chemin(c) for fin, c in self.sim.fins().items()}


def minutes(r):
    return sum(r.values()) / 60


def resumer(ident):
    """« 27 à 33 min (sous la cible) » : la fourchette des fins, pour le rapport de la fabrique."""
    m = sorted(minutes(r) for r in Duree(ident).fins().values())
    if not m:
        return "?"
    hors = " (sous la cible)" if m[0] < CIBLE[0] else " (au-dessus de la cible)" if m[-1] > CIBLE[1] else ""
    return (f"{m[0]:.0f} min" if round(m[0]) == round(m[-1]) else f"{m[0]:.0f} à {m[-1]:.0f} min") + hors


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ids = [x for x in sys.argv[1:] if not x.startswith("--")]
    if "--tout" in sys.argv:
        ids = toutes()
    if not ids:
        sys.exit("usage : duree.py <id>… | --tout [--essai] [--detail]")
    profil = ESSAI if "--essai" in sys.argv else JOUEUR
    for ident in ids:
        d = Duree(ident, profil)
        fins = d.fins()
        m = sorted(minutes(r) for r in fins.values())
        sans = f", {len(d.estimees)} répliques sans prise (durée déduite du texte)" if d.estimees else ""
        print(f"{ident} : {m[0]:.0f} à {m[-1]:.0f} min selon la fin, cible {CIBLE[0]} à {CIBLE[1]}{sans}")
        if "--detail" not in sys.argv and len(ids) > 1:
            continue
        for fin, r in sorted(fins.items(), key=lambda x: -minutes(x[1])):
            hors = "" if CIBLE[0] <= minutes(r) <= CIBLE[1] else " — hors cible"
            print(f"  {fin} : {minutes(r):.0f} min (" + ", ".join(f"{k} {v / 60:.0f}" for k, v in r.items()) + f"){hors}")


if __name__ == "__main__":
    main()
