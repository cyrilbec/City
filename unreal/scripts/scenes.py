"""Scènes de rue du quartier vivant : galeries habitées, public des musiciens, photos, visite guidée, file du café, gens qui entrent et sortent. Python pur.

Appelé par `foule.py` (étape `placer`, après les métiers, tirages à part) ; il choisit les places et calcule des scènes dont le déroulement entier est connu
d'avance, donc vérifiable hors du jeu ; `foule.py` pose les personnages (BP_Figurant, étiquettes `vc_scene=<genre>`, `vc_scene_id=<n>`) et écrit
`Data/scenes_vie.json`, que le greffon VCFoule (VCScenes.cpp) joue.

Une scène : {id, genre, periode (s, 0 : immobile), musique (indice, -1), membres}. Un membre : {acteur, etapes, voisins...}. Une étape :
  pose    [t0, t1] en (x, y, z), cap, un programme de clips (PROGRAMMES) ;
  marche  [t0, t1] le long de `pts` à vitesse constante ;
  cache   [t0, t1] à l'intérieur d'un commerce : il ne disparaît et ne reparaît que hors de l'image (l'horloge de la scène attend) ;
  penche  [t0, t1] se baisse et tend la main vers `vise` (billet dans l'étui).
L'horloge d'une scène ralentit quand un de ses marcheurs a quelqu'un devant lui.

Heures : chaque acteur porte `vc_seuil` et `vc_profil_h` ; il est là quand profil(heure) > seuil. À l'heure de référence (15 h), toute la foule d'avant est là.

    VC_SCENES=0   aucune scène (la foule d'avant)
"""
import json
import math
import random
import sys
from collections import Counter
from pathlib import Path

import metiers
import obstacles

RACINE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(RACINE))
from cityforge import vie as plan  # noqa: E402

H_REF = 15                       # heure de la foule de jour
CORPS = 0.55                     # m entre deux corps immobiles
LIGNE = 0.75                     # m entre un corps immobile et la ligne d'un marcheur (foule.LIGNE_LIBRE)
GARDE_CORPS = 0.34               # m entre l'axe du corps accoudé et la ligne du garde-corps
MUR = 0.24                       # m entre l'axe du corps adossé et le mur
JARDIN = (-37.7, -314.5, 47.0, -229.7)     # intérieur de la grille du square Jackson : on y reste sur les allées, jamais sur les pelouses ni les massifs
PERIODE_MUSIQUE, APPLAUDIT = 92.0, 8.0     # s : un morceau et les applaudissements qui le finissent

# clips de remplacement, du meilleur au moins bon, quand un clip de clips_vie.json n'est pas importé (la même table sert au greffon)
REPLIS = {"marche_gobelet": ["marche"], "boit_debout": ["drink_idle", "idle_neutral_01"], "selfie": ["telephone", "idle_neutral_01"], "photo_telephone": ["telephone", "idle_neutral_01"],
          "regarde_telephone": ["telephone", "idle_neutral_02"], "eventail": ["idle_waiting_01"], "danse_1": ["idle_neutral_02"], "danse_2": ["idle_neutral_02"],
          "danse_3": ["idle_neutral_02"], "tape_du_pied": ["idle_neutral_02"], "applaudit_debout": ["claphands_01", "idle_neutral_01"], "accoude_balcon_1": ["attente", "idle_waiting_01"],
          "accoude_balcon_2": ["idle_waiting_01"], "salue_balcon": ["wave_01", "idle_neutral_01"], "mange_beignet": ["drink_idle", "idle_neutral_01"],
          "montre_du_doigt": ["gestic_presentation_left_01", "discussion"], "guide_parle": ["gestic_talk_excited_01", "discussion"], "essuie_front": ["idle_neutral_01"],
          "promene_chien": ["marche"], "adosse_mur": ["idle_waiting_01"], "hold_bag_idle_01": ["attente"], "wave_01": ["idle_neutral_01"],
          "gestic_presentation_left_01": ["discussion"], "gestic_presentation_right_01": ["discussion"]}


def _p(*clips, **k):
    return dict({"clips": [dict({"c": c, "p": p, "d": list(d)}, **(x[0] if x else {})) for c, p, d, *x in clips]}, **k)


# programmes de clips : c clip (null : garde le sien), p poids, d durée (s), haut : bras d'un autre clip posés par-dessus (assis), cale : au pas de la musique
# tete : où va le regard (rue, voisins, scene, libre) ; salut : clip joué une fois quand le joueur passe
PROGRAMMES = {
    "accoude": _p(("accoude_balcon_1", 5, (14, 42)), ("accoude_balcon_2", 4, (14, 42)), ("regarde_telephone", .6, (15, 30)), tete="rue", salut="salue_balcon"),
    "accoude_deux": _p(("accoude_balcon_1", 4, (14, 30)), ("accoude_balcon_2", 4, (14, 30)), ("montre_du_doigt", .5, (6, 8)), tete="voisins_rue", salut="salue_balcon"),
    "verre": _p(("boit_debout", 5, (12, 30)), ("gestic_talk_relaxed_02", 1.6, (8, 16)), ("gestic_talk_neutral_02", 1.4, (8, 16)), ("gestic_laugh_low", .6, (4, 7)), ("idle_neutral_02", 1, (6, 12)),
                tete="voisins", salut="salue_balcon"),
    "eventail": _p(("eventail", 5, (10, 30)), ("essuie_front", 1, (8, 8)), ("idle_neutral_01", 1.5, (6, 14)), tete="libre"),
    "front": _p(("essuie_front", 2, (8, 8)), ("idle_waiting_01", 3, (10, 20)), ("idle_look_around_02", 2, (8, 16)), ("idle_neutral_02", 2, (8, 16)), tete="libre"),
    "telephone": _p(("regarde_telephone", 6, (20, 40)), ("idle_look_around_02", 1, (6, 10)), ("photo_telephone", .5, (9, 9))),
    "gobelet": _p(("boit_debout", 5, (12, 36)), ("idle_look_around_02", 1, (6, 10)), tete="libre"),
    "flane": _p(("idle_neutral_01", 3, (8, 20)), ("idle_neutral_02", 2, (8, 20)), ("idle_waiting_01", 2, (10, 24)), ("idle_look_around_02", 2.5, (8, 16)), ("attente", 1.5, (8, 16)), tete="libre"),
    "adosse": _p(("adosse_mur", 6, (14, 42)), ("adosse_mur", 1, (14, 28), {"haut": "regarde_telephone"}), tete="libre"),
    "photographe": _p(("photo_telephone", 6, (9, 18)), ("regarde_telephone", 1, (5, 9)), ("gestic_presentation_left_01", .5, (4, 6)), tete="voisins"),
    "pose_photo": _p(("idle_neutral_01", 2, (6, 12)), ("wave_01", .8, (3, 4)), ("idle_neutral_02", 1.5, (6, 12)), ("gestic_laugh_low", .5, (4, 6)), tete="voisins"),
    "selfie": _p(("selfie", 5, (9, 18)), ("regarde_telephone", 1, (6, 12))),
    "selfie_ami": _p(("idle_neutral_01", 2, (8, 14)), ("gestic_laugh_low", 1, (4, 7)), ("idle_neutral_02", 1, (8, 14)), tete="voisins"),
    "telephone_deux": _p(("regarde_telephone", 6, (20, 40)), ("idle_neutral_02", .5, (5, 8))),
    "penche_tel": _p(("idle_neutral_02", 3, (8, 16)), ("gestic_listen_neutral_01", 2, (6, 12)), ("montre_du_doigt", .8, (6, 8)), tete="voisins"),
    "montre": _p(("montre_du_doigt", 3, (8, 8)), ("gestic_talk_neutral_02", 2, (8, 14)), ("idle_look_around_02", 2, (8, 12)), tete="libre"),
    "portier": _p(("gestic_presentation_left_01", 2, (4, 7)), ("gestic_presentation_right_01", 2, (4, 7)), ("idle_look_around_02", 3, (8, 14)), ("idle_neutral_02", 3, (8, 16)), ("montre_du_doigt", .8, (6, 8)),
                  tete="libre", salut="gestic_presentation_left_01"),
    "guide": _p(("guide_parle", 6, (20, 40)), ("montre_du_doigt", 1, (8, 8)), tete="voisins"),
    "ecoute": _p(("idle_neutral_01", 3, (8, 18)), ("idle_neutral_02", 2, (8, 18)), ("photo_telephone", .8, (9, 9)), ("eventail", .9, (10, 20)), ("gestic_listen_accept_01", 1, (5, 9)),
                 ("essuie_front", .5, (8, 8)), ("boit_debout", .5, (12, 12)), tete="scene"),
    "file": _p(("idle_neutral_01", 3, (6, 14)), ("idle_waiting_01", 2, (8, 16)), ("regarde_telephone", 2.5, (12, 20)), ("idle_look_around_02", 1.5, (6, 12)), ("eventail", .7, (10, 10)), tete="libre"),
    "lit_vitrine": _p(("idle_neutral_02", 2, (6, 12)), ("idle_look_around_02", 1, (6, 12)), ("regarde_telephone", 1, (10, 16)), tete="scene"),
    "public": _p(("tape_du_pied", 5, (11.6, 35), {"cale": 1}), ("idle_neutral_01", 1.5, (8, 16)), ("photo_telephone", .7, (9, 18)), ("boit_debout", .6, (12, 12)), ("gestic_listen_accept_01", .6, (5, 9)),
                 tete="scene", applaudit="applaudit_debout"),
    "danseur": _p(("danse_1", 2, (11.6, 23.2), {"cale": 1}), ("danse_2", 2, (11.6, 23.2), {"cale": 1}), ("danse_3", 1.5, (11.6, 23.2), {"cale": 1}), ("tape_du_pied", 3, (11.6, 23.2), {"cale": 1}),
                  tete="scene", applaudit="applaudit_debout"),
    "assis_banc": _p((None, 3, (15, 40)), (None, 3, (13, 26), {"haut": "mange_beignet"}), (None, 1.5, (12, 24), {"haut": "boit_debout"}), (None, 1, (10, 20), {"haut": "eventail"}),
                     (None, 1.2, (20, 40), {"haut": "regarde_telephone"}), tete="libre"),
    "assis_table": _p((None, 4, (15, 40)), (None, 2, (12, 24), {"haut": "boit_debout"}), (None, 1.4, (13, 26), {"haut": "mange_beignet"}), (None, .8, (10, 20), {"haut": "eventail"}),
                      (None, .8, (20, 40), {"haut": "regarde_telephone"}), tete="libre"),
}


def repli(clip, sexe, clips):
    """Premier clip de remplacement connu de passants.json."""
    for c in [clip] + REPLIS.get(clip, []):
        if c in clips[sexe]:
            return c
    return "idle_neutral_01"


class PlanS(metiers.Plan):
    """A* des métiers avec un écart réglable aux corps immobiles."""
    rf = 0.6

    def pres_fige(self, x, y, r=None):
        return metiers.Plan.pres_fige(self, x, y, self.rf)


class Monde:
    """Ce qui occupe le sol : objets, lignes des marcheurs, corps posés, voies des voitures."""

    def __init__(self, ctx):
        self.__dict__.update({k: ctx[k] for k in ("vie", "net", "obs", "permis", "interdit", "graine", "clips")})
        self.ctx = ctx
        self.rng = random.Random(ctx["graine"])
        self.lignes, self.corps_g = {}, {}
        for _l, route, cote in ctx["routes"]:
            for q in obstacles.echantillons(route, 0.25, True, cote):
                self.lignes.setdefault((int(q[0] // 1), int(q[1] // 1)), set()).add((round(q[0], 2), round(q[1], 2)))
        for p in ctx["posees"]:
            self.occupe(p["x"], p["y"], p["z"], p["acteur"])
        for m in ctx["metiers"]:                              # serveurs, livreurs, balayeurs : leurs trajets comme des lignes
            for ch in ([t["chemin"] for t in m.get("_tables", ())] + [m[k] for k in ("_chemin", "_boucle") if m.get(k)]):
                for q in metiers.dense(ch, 0.25):
                    self.lignes.setdefault((int(q[0] // 1), int(q[1] // 1)), set()).add((round(q[0], 2), round(q[1], 2)))
        self.voies = {}
        for v in ctx["vie"]["voies"]["voies"]:
            for q in metiers.dense([tuple(p) for p in v["pts"]], 1.0):
                self.voies.setdefault((int(q[0] // 4), int(q[1] // 4)), []).append(q)
        self.nouveaux, self.etiquettes, self.scenes, self.n = [], {}, [], 0
        self.portes = [a for a in self.vie["activites"] if a["type"] == "porte"]
        self.vitrines = [a for a in self.vie["activites"] if a["type"] == "regarder" and a.get("objet") != "chevalet"]
        self.pris = set()

    def occupe(self, x, y, z, qui):
        self.corps_g.setdefault((int(x // 2), int(y // 2)), []).append((x, y, z, qui))

    def libere(self, qui):
        for L in self.corps_g.values():
            L[:] = [c for c in L if c[3] != qui]

    def pres_ligne(self, x, y, r=LIGNE):
        cx, cy = int(x // 1), int(y // 1)
        return any((qx - x) ** 2 + (qy - y) ** 2 < r * r for i in (cx - 1, cx, cx + 1) for j in (cy - 1, cy, cy + 1) for qx, qy in self.lignes.get((i, j), ()))

    def pres_corps(self, x, y, z=0., r=CORPS, sauf=()):
        cx, cy = int(x // 2), int(y // 2)
        return any((qx - x) ** 2 + (qy - y) ** 2 < r * r and abs(qz - z) < 1.8 and q not in sauf
                   for i in (cx - 1, cx, cx + 1) for j in (cy - 1, cy, cy + 1) for qx, qy, qz, q in self.corps_g.get((i, j), ()))

    def pres_voie(self, x, y, r=1.7):
        cx, cy = int(x // 4), int(y // 4)
        return any(math.hypot(q[0] - x, q[1] - y) < r for i in (cx - 1, cx, cx + 1) for j in (cy - 1, cy, cy + 1) for q in self.voies.get((i, j), ()))

    def z(self, x, y):
        return metiers.Plan.z(self, x, y)

    def allee(self, x, y, bord=.2):
        """Hors du square, vrai ; dans le square, sur une allée."""
        if not (JARDIN[0] < x < JARDIN[2] and JARDIN[1] < y < JARDIN[3]):
            return True
        pr = self.net.proche(x, y, 4.0)
        return bool(pr) and pr[2] <= self.net.largeur(pr[0]) / 2 - bord

    def debout(self, x, y, deg=0.32, ligne=LIGNE, corps=CORPS + .07, exclure=None, voie=True):
        z = self.z(x, y)
        return self.allee(x, y) and self.obs.libre(x, y, z, deg, exclure) and not self.interdit(x, y) and not self.pres_corps(x, y, z, corps) and not self.pres_ligne(x, y, ligne) and not (voie and self.pres_voie(x, y))

    def rue(self, x, y):
        pr = self.net.proche(x, y, 7.0)
        return self.net.E[pr[0]].get("rue") if pr else None

    def profil(self, x, y):
        d = self.vie["densites"]["rues"].get(self.rue(x, y) or "")
        return d["profil"] if d else "standard"

    def quelquun(self, x, y, z, cap, clip, activite="attente", sexe=None, sauf=(), acteur=None):
        """Une personne de plus : corps tiré dans le lot, différent de ceux de `sauf`."""
        sexe = sexe or self.rng.choice("FM")
        c = self.rng.choice([q for q in self.ctx["corps"][sexe] if q["personnage"] not in sauf] or self.ctx["corps"][sexe])
        m = {"acteur": acteur or f"Scene_{self.n}", "x": x, "y": y, "z": z, "cap": cap, "sexe": sexe, "clip": clip, "activite": activite, "assis": False, **c}
        self.n += 1
        self.nouveaux.append(m)
        self.occupe(x, y, z, m["acteur"])
        return m

    def scene(self, genre, membres, seuil=None, profil=None, periode=0.0, musique=-1, **k):
        """`membres` : [(personne, programme ou étapes, options)]."""
        i = len(self.scenes)
        x, y = membres[0][0]["x"], membres[0][0]["y"]
        profil = profil or self.profil(x, y)
        s = dict({"id": i, "genre": genre, "periode": round(periode, 2), "musique": musique, "membres": [], "profil": profil, "seuil": seuil}, **k)
        for p, prog, opt in membres:
            et = prog if isinstance(prog, list) else [{"type": "pose", "t0": 0.0, "t1": 1e6, "x": p["x"], "y": p["y"], "z": p["z"], "cap": p["cap"], "prog": prog}]
            s["membres"].append(dict({"acteur": p["acteur"], "sexe": p["sexe"], "assis": bool(p.get("assis")), "echelle": p.get("echelle", 1.0), "etapes": et}, **opt))
            t = [f"vc_scene={genre}", f"vc_scene_id={i}", f"vc_scene_m={len(s['membres']) - 1}"] + (["vc_nouveau"] if p in self.nouveaux else [])
            if seuil is not None:
                t += [f"vc_seuil={seuil:.3f}", f"vc_profil_h={profil}"]
            self.etiquettes.setdefault(p["acteur"], []).extend(t)
            self.pris.add(p["acteur"])
            for e in et:                                      # les trajets de la scène deviennent des lignes : plus personne ne s'y pose ensuite
                for q in metiers.dense(e["pts"], 0.25) if e["type"] == "marche" else ():
                    self.lignes.setdefault((int(q[0] // 1), int(q[1] // 1)), set()).add((round(q[0], 2), round(q[1], 2)))
        self.scenes.append(s)
        return s


def vers(a, b):
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))


# ------------------------------------------------------------------ galeries et balcons
def galeries(M, bilan):
    """Bourbon et Royal d'abord ; par bord retenu, une personne accoudée, un couple, ou un groupe verre en main (à trois : deux au garde-corps, un en retrait)."""
    ctx, rng = M.ctx, M.rng
    ex = Path(ctx["export"])
    man = json.loads((ex / "manifest.json").read_text(encoding="utf-8"))["modules"]
    cp = obstacles.lit_instances(ex / "instances.bin", set(man))
    city = json.loads(Path(ctx["city"]).read_text(encoding="utf-8"))
    bords = plan.galeries({m: [(c[0], c[1], c[2], c[5], c[6], c[7], c[8]) for c in v] for m, v in cp.items()}, {m: v["boite"] for m, v in man.items()},
                          [[tuple(p[:2]) for p in v["poly"]["pts"]] for b in city["buildings"] for v in b["volumes"] if v.get("z", 0) <= .5],
                          [(c["street"], c["pts"][0], c["pts"][-1]) for c in city["centerlines"]])
    bilan["bords_de_galerie"] = len(bords)
    M.bords = bords
    quotas = {"Bourbon St": (30, 11.), "Royal St": (18, 16.), "Chartres St": (9, 22.), "Decatur St": (7, 24.), "St. Peter St": (4, 22.), "St. Ann St": (4, 22.), "Orleans St": (3, 22.), "Toulouse St": (3, 25.),
              "St. Louis St": (3, 25.), "Dumaine St": (2, 25.)}
    coeur = (4.8, -160.0)
    for rue, (nb, ecart) in quotas.items():
        L = [b for b in bords if b["rue"] == rue and len(b["places"]) >= 3]
        # le coeur du quartier d'abord, avec du hasard
        L.sort(key=lambda b: math.hypot(b["x"] - coeur[0], b["y"] - coeur[1]) * rng.uniform(.6, 1.5))
        faits = []
        for b in L:
            if len(faits) >= nb:
                break
            if any(math.hypot(b["x"] - x, b["y"] - y) < ecart for x, y in faits):
                continue
            c = math.radians(b["cap"])
            nx, ny = -math.cos(c), -math.sin(c)
            P, F = b["places"], b["fond"]
            suites = [i for i in range(len(P) - 3) if all(math.dist(P[i + k][:2], P[i + k + 1][:2]) < .56 for k in range(3))]
            groupe = [i for i in suites if F[i + 1] and F[i + 2] and b["profondeur"] >= 1.7]
            fete = rue == "Bourbon St"
            w = {"seul": 2 if fete else 4, "deux": 3 * bool(suites), "verre": (5 if fete else 1.5) * bool(groupe)}
            quoi = rng.choices(list(w), list(w.values()))[0]
            seuil = round(rng.uniform(.12, .97) if fete else rng.uniform(.15, .88), 3)

            def place(q, d, cap):
                x, y = q[0] + nx * d, q[1] + ny * d
                return x, y, q[2], cap
            if quoi == "seul":
                q = rng.choice(P)
                x, y, z, cap = place(q, GARDE_CORPS, b["cap"] + rng.uniform(-14, 14))
                prog = rng.choices(("accoude", "gobelet", "telephone", "eventail"), (6, 1.5, 1, 1.2))[0]
                if prog != "accoude":
                    x, y, z, cap = place(q, .5, cap)
                m = [(M.quelquun(x, y, z, cap, PROGRAMMES[prog]["clips"][0]["c"]), prog, {})]
            elif quoi == "deux":
                i = rng.choice(suites)
                a = M.quelquun(*place(P[i], GARDE_CORPS, b["cap"] + rng.uniform(4, 14)), "accoude_balcon_1")
                q = [P[i][k] + (P[i + 3][k] - P[i][k]) * .5 for k in range(3)]
                d = M.quelquun(*place(q, GARDE_CORPS, b["cap"] - rng.uniform(4, 14)), "accoude_balcon_2", sauf=(a["personnage"],))
                m = [(a, "accoude_deux", {}), (d, "accoude_deux", {})]
            else:
                i = rng.choice(groupe)
                A, B = place(P[i], .45, 0), place(P[i + 3], .45, 0)
                q = [(P[i][k] + P[i + 3][k]) / 2 for k in range(3)]
                C = place(q, 1.22, 0)
                o = ((A[0] + B[0] + C[0]) / 3, (A[1] + B[1] + C[1]) / 3)
                m, deja = [], []
                for T in (A, B, C)[:3 if rng.random() < .75 else 2]:
                    e = M.quelquun(T[0], T[1], T[2], vers(T, o) + rng.uniform(-8, 8), "boit_debout", sauf=deja)
                    deja.append(e["personnage"])
                    m.append((e, "verre", {}))
            if not all(M.obs.libre(e["x"], e["y"], e["z"], .3, lambda ob: ob.nom.startswith("rail")) for e, _g, _o in m):
                for e, _g, _o in m:                        # un poteau trop près : ce bord reste vide
                    M.nouveaux.remove(e)
                    M.libere(e["acteur"])
                continue
            M.scene("galerie", m, seuil, "nocturne" if fete else "standard", rue=rue, quoi=quoi)
            faits.append((b["x"], b["y"]))
            bilan["galerie"] = bilan.get("galerie", 0) + len(m)
        bilan.setdefault("galerie_bords", {})[rue] = len(faits)


# ------------------------------------------------------------------ public des musiciens
def public(M, bilan):
    for k, g in enumerate(M.ctx["musique"]):
        gens = [p for p in M.ctx["posees"] if p["nom"] == "Public" and p["ancre"] and math.dist(p["ancre"], (g["x"], g["y"])) < .01]
        if not gens:
            continue
        moi = [m for m in M.ctx["posees"] if m["activite"] == "musicien" and any(math.dist((m["x"], m["y"]), q[2:4]) < .05 for q in g["membres"])]
        meneur = moi[0]["acteur"] if moi else None
        if meneur:
            M.etiquettes.setdefault(meneur, []).append(f"vc_musique={k}")
        place = lambda p: min([math.dist((p["x"], p["y"]), (q["x"], q["y"])) for q in M.ctx["posees"] if q is not p and abs(q["z"] - p["z"]) < 1.5] + [9.])
        danse = sorted((p for p in gens if place(p) > .95), key=lambda p: -place(p))[:2 if len(g["membres"]) > 1 else 1]
        # un billet dans l'étui : le spectateur le plus proche qui a un trajet libre
        billet = None
        ex, ey = g["etui"]
        for p in sorted(gens, key=lambda p: math.dist((p["x"], p["y"]), (ex, ey))):
            if p in danse:
                continue
            pl = PlanS(M.obs, M.net, M.permis, [(c[0], c[1]) for L in M.corps_g.values() for c in L if c[3] != p["acteur"] and math.dist(c[:2], (ex, ey)) < 12], M.interdit)
            pl.rf = .58
            for a_ in (0, 25, -25, 50, -50, 75, -75):
                an = math.radians(vers((ex, ey), (p["x"], p["y"])) + a_)
                for r in (.62, .75):
                    but = (ex + r * math.cos(an), ey + r * math.sin(an))
                    ch = pl.astar((p["x"], p["y"]), but, deg=.33, voie=False)
                    if ch and len(ch) > 1 and metiers.cumul(ch)[-1] > .5:
                        billet = (p, pl.en3d(ch))
                        break
                if billet:
                    break
            if billet:
                break
        m = [(p, "danseur" if p in danse else "public", {}) for p in gens if not (billet and p is billet[0])]
        if m:
            M.scene("public", m, None, musique=k, vise=[g["x"], g["y"], g["z"] + 1.4])
        bilan["public"] = bilan.get("public", 0) + len(gens)
        bilan["danseurs"] = bilan.get("danseurs", 0) + len(danse)
        if billet:
            p, ch = billet
            v = M.clips[p["sexe"]]["marche"]["vitesse_ms"] * p["echelle"] * .9
            L = metiers.cumul(ch)[-1]
            t1 = M.rng.uniform(38, 60)
            t2, t3 = t1 + L / v, t1 + L / v + 2.8
            t4 = t3 + L / v
            cap = vers(ch[-1], (ex, ey))
            et = [{"type": "pose", "t0": 0., "t1": t1, "x": p["x"], "y": p["y"], "z": p["z"], "cap": p["cap"], "prog": "public"},
                  {"type": "marche", "t0": t1, "t1": t2, "pts": ch, "clip": "marche", "v": v},
                  {"type": "penche", "t0": t2, "t1": t3, "x": ch[-1][0], "y": ch[-1][1], "z": ch[-1][2], "cap": cap, "vise": [ex, ey, g["z"] + .12]},
                  {"type": "marche", "t0": t3, "t1": t4, "pts": ch[::-1], "clip": "marche", "v": v}]
            per = t4 + M.rng.uniform(150, 260)
            et.append({"type": "pose", "t0": t4, "t1": per, "x": p["x"], "y": p["y"], "z": p["z"], "cap": p["cap"], "prog": "public"})
            M.scene("billet", [(p, et, {})], None, periode=per, musique=k, vise=[g["x"], g["y"], g["z"] + 1.4])
            bilan["billets"] = bilan.get("billets", 0) + 1
        M.musiques.append({"id": k, "nom": g["nom"], "x": g["x"], "y": g["y"], "z": g["z"], "meneur": meneur, "decalage": round(M.rng.uniform(0, PERIODE_MUSIQUE), 1)})


# ------------------------------------------------------------------ personnes déjà posées à qui l'on donne une occupation
def occupations(M, bilan):
    rng = M.rng
    for p in M.ctx["posees"]:
        if p["acteur"] in M.pris or p["metier"] or p["profil"]:
            continue
        if p["activite"] == "attente" and p["nom"] == "Fige":
            fete = M.rue(p["x"], p["y"]) == "Bourbon St"
            prog = rng.choices(("eventail", "front", "telephone", "gobelet", "flane"), (1.6, 1.1, 2.0, 5 if fete else 1.0, 3.5))[0]
            M.scene("seul", [(p, prog, {})], p["seuil"], p["profil_h"], quoi=prog)
            bilan.setdefault("occupations", {})[prog] = bilan.setdefault("occupations", {}).get(prog, 0) + 1
        elif p["assis"] and p["activite"] in ("table", "chaise"):
            prog = "assis_table" if p["activite"] == "table" else "assis_banc"
            M.scene("assis", [(p, prog, {})], p["seuil"], p["profil_h"], quoi=prog)
            bilan.setdefault("occupations", {})[prog] = bilan.setdefault("occupations", {}).get(prog, 0) + 1


# ------------------------------------------------------------------ photos, selfies, gens qui montrent
def photos(M, bilan):
    rng = M.rng
    # (nom, ce qu'on photographie, zone x0 y0 x1 y1, photos à deux, selfies, montre, téléphone à deux)
    vues = [("cathédrale", (4.85, -208.), (-38, -227, 47, -209.5), 3, 2, 1, 1), ("statue", (4.65, -272.2), (-26, -300, 36, -244), 1, 1, 1, 1), ("berge", (4.65, -420.), (-60, -385, 80, -366), 1, 2, 2, 1),
            ("Royal", (4.9, -60.), (-150, -118, 160, -106), 0, 1, 2, 3), ("Bourbon", (4.9, -60.), (-160, -10, 160, 2), 1, 3, 1, 2), ("Chartres", (-120., -205.), (-200, -224, -58, -210), 0, 1, 2, 2)]
    for nom, cible, (x0, y0, x1, y1), nph, nse, nmo, nte in vues:
        faits = []
        for genre, nb in (("photo", nph), ("selfie", nse), ("montre", nmo), ("carte_tel", nte)):
            for _ in range(nb):
                for _essai in range(1500):
                    x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
                    if any(math.hypot(x - a, y - b) < 5. for a, b in faits):
                        continue
                    h = vers((x, y), cible) if nom not in ("Royal", "Bourbon", "Chartres") else rng.choice((0., 180.)) + rng.uniform(-20, 20)
                    c = math.radians(h)
                    if genre == "photo":                # l'ami dos au monument, le photographe à 2,6 m
                        A, B = (x, y), (x - 2.6 * math.cos(c), y - 2.6 * math.sin(c))
                        capa, capb = h + 180, h
                        if not all(M.debout(x - r * math.cos(c), y - r * math.sin(c), .2, .4, .5) for r in (.8, 1.3, 1.8)):
                            continue
                    else:
                        ec = .56 if genre == "selfie" else .66
                        A, B = (x, y), (x - ec * math.sin(c), y + ec * math.cos(c))
                        capa, capb = (h + 180, h + 180) if genre == "selfie" else (h - 6, h + 6) if genre == "montre" else (h + 28, h - 28)
                    if not (M.debout(*A) and M.debout(*B)):
                        continue
                    pa, pb = {"photo": ("pose_photo", "photographe"), "selfie": ("selfie", "selfie_ami"), "montre": ("montre", "penche_tel"), "carte_tel": ("telephone_deux", "penche_tel")}[genre]
                    sx = rng.choice("FM")
                    a = M.quelquun(*A, M.z(*A), capa, PROGRAMMES[pa]["clips"][0]["c"], sexe=sx)
                    b = M.quelquun(*B, M.z(*B), capb, PROGRAMMES[pb]["clips"][0]["c"], sexe=("M" if sx == "F" else "F") if rng.random() < .6 else sx, sauf=(a["personnage"],))
                    M.scene(genre, [(a, pa, {}), (b, pb, {})], round(rng.uniform(.1, .85) if nom != "Bourbon" else rng.uniform(.3, .95), 3), lieu=nom, vise=[cible[0], cible[1], 8.0])
                    faits.append((x, y))
                    bilan[genre] = bilan.get(genre, 0) + 1
                    break
                else:
                    bilan.setdefault("sans_place", []).append(f"{genre} {nom}")


# ------------------------------------------------------------------ adossés à un mur ou à un poteau, portiers
def adosses(M, bilan, murs=16, poteaux=8):
    rng = M.rng
    city = json.loads(Path(M.ctx["city"]).read_text(encoding="utf-8"))
    rues = {"Bourbon St": 5, "Royal St": 4, "Chartres St": 3, "Decatur St": 2, "St. Peter St": 1, "St. Ann St": 1, "Orleans St": 1, "Toulouse St": 1}
    cand = []
    for b in city["buildings"]:
        v = b["volumes"][0]
        P, E = v["poly"]["pts"], v["poly"].get("edges") or []
        aire = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(P, P[1:] + P[:1]))
        for i, r in enumerate(E):
            if r in rues:
                cand.append((r, P[i], P[(i + 1) % len(P)], 1 if aire > 0 else -1))
    rng.shuffle(cand)
    fait = {r: 0 for r in rues}
    poly = lambda ob: ob.nom == "batiment"
    ouvert = M.portes + M.vitrines
    lieux = []
    for r, a, b, s in cand:
        L = math.dist(a, b)
        if fait[r] >= rues[r] or L < 3 or sum(fait.values()) >= murs or abs(a[0]) > 420:
            continue
        ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        nx, ny = uy * s, -ux * s
        for t in rng.sample([.8 + .25 * k for k in range(int((L - 1.6) / .25))] or [L / 2], k=min(12, max(1, int((L - 1.6) / .25)))):
            x, y = a[0] + ux * t + nx * MUR, a[1] + uy * t + ny * MUR
            if any(math.hypot(o["x"] - x, o["y"] - y) < 1.5 for o in ouvert if abs(o["x"] - x) < 2) or any(math.hypot(x - i, y - j) < 25 for i, j in lieux):
                continue
            if not M.debout(x, y, .27, .72, .8, exclure=poly) or not M.obs.libre(x + nx * .35, y + ny * .35, .16, .3, None):
                continue
            z = M.z(x, y)
            p = M.quelquun(x, y, z, math.degrees(math.atan2(ny, nx)), "adosse_mur")
            fete = r == "Bourbon St"
            M.scene("adosse", [(p, "adosse", {})], round(rng.uniform(.2, .95) if fete else rng.uniform(.15, .85), 3), contre="mur")
            fait[r] += 1
            lieux.append((x, y))
            break
    bilan["adosses_mur"] = sum(fait.values())
    pots = [o for o in M.obs.liste if o.nom.startswith("column") and M.rue(*o.centre()) in ("Bourbon St", "Royal St", "Chartres St", "Decatur St") and abs(o.centre()[0]) < 400 and o.z0 < .6]
    rng.shuffle(pots)
    n = 0
    for o in pots:
        if n >= poteaux:
            break
        cx, cy = o.centre()
        if any(math.hypot(cx - i, cy - j) < 40 for i, j in lieux):
            continue
        ep = max(o.boite[2] - o.boite[0], o.boite[3] - o.boite[1]) / 2
        if ep > .2:
            continue
        for h in (90, -90, 0, 180):
            an = math.radians(h)
            x, y = cx + (ep + .2) * math.cos(an), cy + (ep + .2) * math.sin(an)
            if M.debout(x, y, .26, .72, .8, exclure=lambda ob, o=o: ob.ident == o.ident) and M.permis(x, y):
                p = M.quelquun(x, y, M.z(x, y), h, "adosse_mur")
                M.scene("adosse", [(p, "adosse", {})], round(rng.uniform(.2, .9), 3), contre="poteau")
                lieux.append((cx, cy))
                n += 1
                break
    bilan["adosses_poteau"] = n
    # portiers de bar, Bourbon : à côté d'une porte, face à la rue
    n = 0
    L = [p for p in M.portes if M.rue(p["x"], p["y"]) == "Bourbon St" and abs(p["x"]) < 330]
    rng.shuffle(L)
    faits = []
    for p in L:
        if n >= 7:
            break
        sx, sy = p["seuil"]
        nx, ny = p["x"] - sx, p["y"] - sy
        k = math.hypot(nx, ny) or 1.
        nx, ny = nx / k, ny / k
        if any(math.hypot(sx - i, sy - j) < 45 for i, j in faits):
            continue
        for c in (1, -1):
            x, y = sx + nx * .5 - ny * c * .85, sy + ny * .5 + nx * c * .85
            if M.debout(x, y, .3, .72):
                q = M.quelquun(x, y, M.z(x, y), math.degrees(math.atan2(ny, nx)) - c * 12, "idle_look_around_02", sexe="M")
                M.scene("portier", [(q, "portier", {})], round(rng.uniform(.35, .75), 3), "nocturne", vise=[sx + nx * 6, sy + ny * 6, 1.6])
                faits.append((sx, sy))
                n += 1
                break
    bilan["portiers"] = n


# ------------------------------------------------------------------ scènes mobiles
def _plan(M, x, y, r=60., sauf=(), rf=.58):
    pl = PlanS(M.obs, M.net, M.permis, [(c[0], c[1]) for L in M.corps_g.values() for c in L if c[2] < 2. and c[3] not in sauf and math.hypot(c[0] - x, c[1] - y) < r], M.interdit)
    pl.rf = rf

    def permis(x_, y_):                                  # le trottoir jusqu'aux façades (les portes, la file), jamais plus de 35 cm au-delà
        pr = M.net.proche(x_, y_, 4.0)
        return bool(pr) and pr[2] <= M.net.largeur(pr[0]) / 2 + .35
    pl.permis = permis
    return pl


def _etapes(M, sexe, ech, points, periode=None, cadence=.95):
    """Suite d'étapes à partir de [("pose", (x, y, z), cap, programme, durée) | ("marche", pts) | ("cache", (x, y, z), cap, durée)]."""
    v = M.clips[sexe]["marche"]["vitesse_ms"] * ech * cadence
    t, et = 0., []
    for q in points:
        if q[0] == "marche":
            d = metiers.cumul(q[1])[-1] / v
            et.append({"type": "marche", "t0": t, "t1": t + d, "pts": q[1], "clip": q[2] if len(q) > 2 else "marche", "v": v})
        elif q[0] == "cache":
            d = q[3]
            et.append({"type": "cache", "t0": t, "t1": t + d, "x": q[1][0], "y": q[1][1], "z": q[1][2], "cap": q[2]})
        else:
            d = q[4]
            et.append({"type": "pose", "t0": t, "t1": t + d, "x": q[1][0], "y": q[1][1], "z": q[1][2], "cap": q[2], "prog": q[3]})
        t += d
    return et, t


def visiteurs(M, bilan, nb=16):
    """Des gens qui sortent d'un commerce, vont voir une vitrine ou s'arrêtent plus loin, et reviennent."""
    rng = M.rng
    poids = {"Royal St": 6, "Bourbon St": 4, "Chartres St": 4, "Decatur St": 3}
    L = [p for p in M.portes if M.rue(p["x"], p["y"]) in poids and abs(p["x"]) < 380 and abs(p["z"] - .16) < .1]
    rng.shuffle(L)
    faits, n, par = [], 0, {}
    for p in L:
        if n >= nb:
            break
        rue = M.rue(p["x"], p["y"])
        if par.get(rue, 0) >= poids[rue] or any(math.hypot(p["x"] - x, p["y"] - y) < 40 for x, y in faits):
            continue
        pl = _plan(M, p["x"], p["y"], 40)
        D = (p["x"], p["y"])
        if not pl.libre(*D, .34, True):
            continue
        buts = [v for v in M.vitrines if 7 < math.hypot(v["x"] - D[0], v["y"] - D[1]) < 22 and M.rue(v["x"], v["y"]) == rue and M.debout(v["x"], v["y"], .34, .6)]
        rng.shuffle(buts)
        for v in buts[:4]:
            ch = pl.astar(D, (v["x"], v["y"]), deg=.34, maxi=9000)
            if not ch:
                continue
            ch = pl.en3d(ch)
            z = M.z(*D)
            sx = rng.choice("FM")
            dehors = p["cap"] + 180
            q = M.quelquun(D[0], D[1], z, dehors, "idle_neutral_01", sexe=sx)
            M.libere(q["acteur"])
            et, per = _etapes(M, sx, q["echelle"], [("cache", (D[0], D[1], z), dehors, rng.uniform(35, 80)), ("pose", (D[0], D[1], z), dehors, "lit_vitrine", rng.uniform(2, 4)), ("marche", ch),
                                                    ("pose", (v["x"], v["y"], z), v["cap"], "lit_vitrine", rng.uniform(16, 34)), ("marche", ch[::-1]),
                                                    ("pose", (D[0], D[1], z), p["cap"], "lit_vitrine", rng.uniform(1.5, 3))])
            c = math.radians(v["cap"])
            M.scene("visiteur", [(q, et, {})], round(rng.uniform(.1, .85), 3), periode=per, vise=[v["x"] + 1.5 * math.cos(c), v["y"] + 1.5 * math.sin(c), 1.4])
            M.occupe(v["x"], v["y"], z, q["acteur"])
            faits.append(D)
            par[rue] = par.get(rue, 0) + 1
            n += 1
            break
    bilan["visiteurs"] = par


def files(M, bilan, nb=2, service=40.0):
    """File devant un café : chacun avance d'une place quand le premier est servi, s'en va boire plus loin, et revient au bout d'un moment."""
    rng = M.rng
    tables = [a for a in M.vie["activites"] if a["type"] == "table" and a.get("genre") == "cafe"]
    P = [p for p in M.portes if abs(p["x"]) < 330 and p["y"] > -345 and M.rue(p["x"], p["y"]) in ("Decatur St", "Royal St", "Chartres St", "Bourbon St", "St. Peter St", "St. Ann St", "Orleans St")]
    P.sort(key=lambda p: (0 if any(math.hypot(t["x"] - p["x"], t["y"] - p["y"]) < 9 for t in tables) else 1, math.hypot(p["x"] - 4.8, p["y"] + 215) * rng.uniform(.8, 1.2)))
    n, faits = 0, []
    N = 5                                                  # places dans la file ; une personne de plus est partie boire
    essais = 0
    for p in P:
        if n >= nb or essais > 60:
            break
        if any(math.hypot(p["x"] - x, p["y"] - y) < 80 for x, y in faits):
            continue
        sx, sy = p["seuil"]
        nx, ny = p["x"] - sx, p["y"] - sy
        k = math.hypot(nx, ny) or 1.
        nx, ny = nx / k, ny / k
        fait = False
        for c in (1, -1):
            for d in (.48, .6):
                ux, uy = -ny * c, nx * c
                S = [(sx + nx * d + ux * (.1 + .82 * i), sy + ny * d + uy * (.1 + .82 * i)) for i in range(N)]
                if not all(M.debout(*q, .35, .7) for q in S):
                    continue
                pl = _plan(M, p["x"], p["y"], 60)
                vus = [v for v in M.vitrines + M.vie["activites"] if v["type"] in ("regarder", "attente") and 6 < math.hypot(v["x"] - p["x"], v["y"] - p["y"]) < 17 and M.debout(v["x"], v["y"], .34, .6)]
                rng.shuffle(vus)
                pl.figes = {k_: list(v_) for k_, v_ in pl.figes.items()}
                for q in S[1:-1]:
                    pl.figes.setdefault((int(q[0] // 2), int(q[1] // 2)), []).append(q)
                pl.rf = .56
                for v in vus[:5]:
                    B = (v["x"], v["y"])
                    essais += 1
                    va = pl.astar(S[0], B, deg=.34, maxi=9000)
                    if va and min(math.dist(q, S[-1]) for q in va) < .5:
                        continue
                    re = pl.astar(B, S[-1], deg=.34, maxi=9000) if va else None
                    if not re:
                        continue
                    face = vers(S[1], S[0])
                    M_ = N + 1
                    per = M_ * service
                    membres, deja = [], []
                    for i in range(M_):
                        sexe = "FM"[i % 2] if rng.random() < .8 else rng.choice("FM")
                        q = M.quelquun(*S[0], M.z(*S[0]), face, "idle_neutral_01", sexe=sexe, sauf=deja)
                        M.libere(q["acteur"])
                        deja.append(q["personnage"])
                        vm = M.clips[sexe]["marche"]["vitesse_ms"] * q["echelle"] * .95
                        # le premier part 4,5 s avant la fin du service, les autres avancent 1,5 s après, celui qui revient prend la queue 3 s plus tard
                        T, et = 0., []
                        for j in range(N - 1, -1, -1):         # de la queue au comptoir
                            a, k_ = S[j], N - 1 - j
                            fin = (k_ + 1) * service - (3. if j else 4.5)
                            if k_:
                                et.append({"type": "marche", "t0": T, "t1": T + .82 / vm, "pts": pl.en3d([S[j + 1], S[j]]), "clip": "marche", "v": vm})
                                T += .82 / vm
                            et.append({"type": "pose", "t0": T, "t1": fin, "x": a[0], "y": a[1], "z": M.z(*a), "cap": face if j else vers(a, (sx, sy)), "prog": "file" if j else "lit_vitrine"})
                            T = fin
                        La, Lr = metiers.cumul(va)[-1], metiers.cumul(re)[-1]
                        reste = per - T - La / vm - Lr / vm
                        if reste < 6:
                            membres = None
                            break
                        et.append({"type": "marche", "t0": T, "t1": T + La / vm, "pts": pl.en3d(va), "clip": "marche_gobelet", "v": vm})
                        et.append({"type": "pose", "t0": T + La / vm, "t1": per - Lr / vm, "x": B[0], "y": B[1], "z": M.z(*B), "cap": v["cap"] + 180, "prog": "gobelet"})
                        et.append({"type": "marche", "t0": per - Lr / vm, "t1": per, "pts": pl.en3d(re), "clip": "marche", "v": vm})
                        membres.append((q, et, {"decale": round(i * service, 2)}))
                    if not membres:
                        continue
                    s = {"membres": [{"acteur": q["acteur"], "etapes": e, **o} for q, e, o in membres], "periode": per}
                    if ecart_min(s)[0] < .5:                       # deux personnes se touchent à un moment : autre place
                        for q, _e, _o in membres:
                            M.nouveaux.remove(q)
                        continue
                    M.scene("file", membres, round(rng.uniform(.3, .5), 3), "standard", periode=per, vise=[sx, sy, 1.5])
                    for i_, q in enumerate(S + [B]):
                        M.occupe(*q, M.z(*q), f"file{n}_{i_}")
                    faits.append((p["x"], p["y"]))
                    n += 1
                    fait = True
                    break
                if fait:
                    break
            if fait:
                break
    bilan["files"] = [[round(x, 1), round(y, 1)] for x, y in faits]


def etat(m, T, periode):
    """Position d'un membre à l'instant T : (x, y, z, étape) (la même règle que VCScenes.cpp)."""
    t = (T + m.get("decale", 0.)) % periode if periode > 0 else 0.
    for e in m["etapes"]:
        if t < e["t1"] or e is m["etapes"][-1]:
            break
    if e["type"] == "marche":
        s_ = e.setdefault("_s", metiers.cumul(e["pts"]))
        (x, y, z), _ = metiers.au(e["pts"], s_, (t - e["t0"]) / max(e["t1"] - e["t0"], 1e-6) * s_[-1])
        return x, y, z, e
    return e["x"], e["y"], e["z"], e


def ecart_min(s, pas=.25):
    """Plus petite distance entre deux membres pendant toute la scène : (m, instant, acteurs)."""
    best = (9., 0., None)
    n = int(s["periode"] / pas) if s["periode"] > 0 else 1
    for i in range(n):
        Q = [(*etat(m, i * pas, s["periode"]), m["acteur"]) for m in s["membres"]]
        Q = [q for q in Q if q[3]["type"] != "cache"]
        for a in range(len(Q)):
            for b in range(a):
                if abs(Q[a][2] - Q[b][2]) < 1.5:
                    d = math.hypot(Q[a][0] - Q[b][0], Q[a][1] - Q[b][1])
                    if d < best[0]:
                        best = (d, i * pas, (Q[a][4], Q[b][4]))
    return best


def visite(M, bilan):
    """Plusieurs essais d'arrêts : le premier où personne ne touche personne."""
    M.lieux_visite, M.echecs = None, Counter()
    for _ in range(30):
        _visite(M, bilan)
        if isinstance(bilan["visite"], dict):
            return
        if M.lieux_visite is not None and len(M.lieux_visite) < 2:
            return


def _visite(M, bilan, n=8, v=.78):
    """Visite guidée : le guide au parapluie et `n` personnes ; trois arrêts, demi-cercle devant le guide, puis la colonne par deux jusqu'à l'arrêt suivant."""
    rng = M.rng
    lieux = [("cathédrale", (4.85, -208.), (2, -228, 46, -212)), ("square", (4.65, -272.2), (-32, -302, 42, -240)), ("Cabildo", (-28., -205.), (-44, -228, -12, -212))]

    def places(x, y, h):
        """Le guide en (x, y) tourné vers h ; deux rangs en arc devant lui."""
        out = []
        for r, nb, pas in ((1.8, 3, 35), (2.75, 5, 24)):
            dem = pas * (nb - 1) / 2
            for i in range(nb):
                a = math.radians(h - dem + 2 * dem * i / (nb - 1))
                out.append((x + r * math.cos(a), y + r * math.sin(a)))
        return out[:n]
    trouves = M.lieux_visite or []
    for nom, cible, (x0, y0, x1, y1) in lieux if not trouves else ():
        opt = []
        for _ in range(3000):
            x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
            if not M.debout(x, y, .34, .6):
                continue
            h = vers((x, y), cible) + 180 + rng.uniform(-70, 70)       # le guide a le monument dans le dos
            S = places(x, y, h)
            if all(M.debout(*q, .34, .5, .6) for q in S):
                opt.append(((x, y), h, S, cible))
                if len(opt) >= 14:
                    break
        if opt:
            trouves.append((nom, opt))
    M.lieux_visite = trouves
    bilan["visite_lieux"] = {nom: len(o) for nom, o in trouves}
    if len(trouves) < 2:
        bilan["visite"] = "pas assez de places"
        return
    ordre = trouves[:3]
    pl = _plan(M, 4.8, -240, 130, rf=.92)
    pl.permis = lambda x, y: M.allee(x, y, .3)
    for _essai in range(40):
        st = [rng.choice(o) for _nom, o in ordre]
        legs = []
        for i in range(len(st)):
            a, b = st[i][0], st[(i + 1) % len(st)][0]
            c = pl.astar(a, b, deg=.75, voie=True, marge=25., maxi=250000) or pl.astar(a, b, deg=.45, voie=True, marge=25., maxi=250000)
            if not c:
                break
            legs.append(c)
        if len(legs) == len(st):
            break
    else:
        bilan["visite"] = "pas de trajet"
        return
    # colonne : le membre k suit le guide avec un retard d'arc, décalé d'un côté ; il rejoint la colonne depuis sa place et la quitte pour la suivante
    gens = [M.quelquun(*st[0][0], M.z(*st[0][0]), st[0][1], "guide_parle", acteur=None)]
    for q in st[0][2]:
        gens.append(M.quelquun(*q, M.z(*q), vers(q, st[0][0]), "idle_neutral_01", sauf=[g["personnage"] for g in gens]))
    for g in gens:
        M.libere(g["acteur"])
    arret = [rng.uniform(48, 70) for _ in st]
    t, debut = 0., []
    for i, c in enumerate(legs):
        debut.append(t)
        t += arret[i] + metiers.cumul(c)[-1] / v + 22.0         # le temps que la queue arrive
    per = t
    membres = []
    rangs = [list(range(n)) for _ in st]
    ecarts = []
    for i, c in enumerate(legs):                                 # ordre de départ : les plus proches du chemin d'abord ; arrivée : les places du fond d'abord
        s_ = metiers.cumul(c)
        av, _ = metiers.au(c, s_, 2.5)
        rangs[i] = sorted(range(n), key=lambda k: math.dist(st[i][2][k], av))
    place_de = {k: k for k in range(n)}                          # personne -> place à l'arrêt courant
    traj = {k: [] for k in range(n)}
    ok = True
    for i, c in enumerate(legs):
        j = (i + 1) % len(st)
        s_ = metiers.cumul(c)
        L = s_[-1]
        lat = .34
        file_ = [k for pos in rangs[i] for k in range(n) if place_de[k] == pos]
        # à l'arrivée, chacun prend une place et un léger retard tels que son corps ne touche jamais ceux qui le précèdent (ni ceux qui attendent encore de partir)
        dernier = j == 0                                         # retour au premier arrêt : chacun retrouve sa place, la scène boucle
        nouv, faits = {}, [(debut[i] + arret[i], debut[i] + arret[i] + L / v, metiers.dense(c, .4), None)]
        t_fin = debut[i + 1] if i + 1 < len(legs) else per
        cache_f = {}

        def ou(q, t):
            t0, t1, pts, s2 = q
            if t <= t0:
                return pts[0]
            if t >= t1:
                return pts[-1]
            s2 = s2 or metiers.cumul(pts)
            return metiers.au(pts, s2, (t - t0) / (t1 - t0) * s2[-1])[0]
        faits[0] = (*faits[0][:3], metiers.cumul(faits[0][2]))
        reste = list(file_)
        if dernier:                                              # places du fond d'abord : les premiers arrivés ne barrent pas la route
            arr = metiers.au(c, s_, L - 3.)[0]
            reste.sort(key=lambda k: -math.dist(st[0][2][k], arr))
        for r in range(n):
            cote = lat if r % 2 else -lat
            retard = 1.15 + .95 * (r // 2) + (.12 if r % 2 else 0.)
            def sur(d, cote=cote, c=c, s_=s_):
                (x, y), (ux, uy) = metiers.au(c, s_, d)
                return (x - uy * cote, y + ux * cote)
            d0 = min(2.2 + .25 * (r % 2), L * .3)
            d1 = max(L - 4.2, L * .6)
            nl = max(1, int((d1 - d0) / .4))
            ligne = [sur(d0 + (d1 - d0) * q / nl) for q in range(nl + 1)]
            mieux, qui = None, None
            for k in list(reste):                              # le premier qui sort du demi-cercle et rejoint sa place suivante sans toucher personne ; sinon, le suivant
                dep = st[i][2][place_de[k]]
                pd = _plan(M, *dep, 14, rf=.5)
                pd.permis = pl.permis
                for q in [st[i][2][place_de[a_]] for a_ in reste if a_ != k]:
                    pd.figes.setdefault((int(q[0] // 2), int(q[1] // 2)), []).append(q)
                e = pd.astar(dep, ligne[0], deg=.33, voie=True, maxi=9000)
                if not e:
                    M.echecs["depart"] += 1
                    continue
                choix = [k] if dernier else sorted((q for q in range(n) if q not in nouv.values()), key=lambda q: -math.dist(st[j][2][q], ligne[-1]))
                for dest in choix:
                    but = st[j][2][dest]
                    pa = _plan(M, *but, 14, rf=.5)
                    pa.permis = pl.permis
                    for q in [st[j][2][q] for q in nouv.values()] + [st[j][0]]:
                        pa.figes.setdefault((int(q[0] // 2), int(q[1] // 2)), []).append(q)
                    f = pa.astar(ligne[-1], but, deg=.33, voie=True, maxi=9000)
                    if not f:
                        M.echecs["arrivee"] += 1
                        continue
                    pts = metiers.dense(e[:-1] + ligne + f[1:], .4)
                    s2 = metiers.cumul(pts)
                    lon = s2[-1]
                    for plus in (0., .4, .8, 1.3, 2., 3., 4.5, 6., 8.):
                        t0 = max(debut[i] + arret[i] + (d0 + retard) / v - metiers.cumul(e)[-1] / v, debut[i] + arret[i] - 6.) + plus
                        if t0 + lon / v > t_fin - 1.:
                            break
                        moi = (t0, t0 + lon / v, pts, s2)
                        ec, t = 9., t0
                        while t < moi[1] + .3 and ec > (mieux[0] if mieux else 0.):
                            x, y = ou(moi, t)[:2]
                            for q in faits:
                                X = ou(q, t)
                                ec = min(ec, math.hypot(X[0] - x, X[1] - y))
                            for a_ in reste:                       # ceux qui n'ont pas encore quitté l'arrêt
                                if a_ != k:
                                    X = st[i][2][place_de[a_]]
                                    ec = min(ec, math.hypot(X[0] - x, X[1] - y))
                            t += .25
                        if mieux is None or ec > mieux[0]:
                            mieux, qui = (ec, dest, moi, but), k
                        if ec >= .54:
                            break
                    if mieux and mieux[0] >= .54:
                        break
                if mieux and mieux[0] >= .54:
                    break
            if mieux is None or mieux[0] < .48:
                M.echecs["touche" if mieux else "rien"] += 1
                ok = False
                break
            k = qui
            reste.remove(k)
            _ec, dest, moi, but = mieux
            nouv[k] = dest
            faits.append(moi)
            traj[k].append((i, moi[0], moi[1], pl.en3d(moi[2]), but, vers(but, st[j][0])))
        if not ok:
            break
        place_de = nouv
    if not ok:
        bilan["visite"] = "places sans accès"
        for g in gens:
            M.nouveaux.remove(g)
        return
    # guide
    et = []
    for i, c in enumerate(legs):
        z = M.z(*st[i][0])
        L = metiers.cumul(c)[-1]
        t0 = debut[i] + arret[i]
        fin = debut[i + 1] if i + 1 < len(legs) else per
        a0 = et[-1]["t1"] if et else 0.
        et.append({"type": "pose", "t0": a0, "t1": t0, "x": st[i][0][0], "y": st[i][0][1], "z": z, "cap": st[i][1], "prog": "guide"})
        et.append({"type": "marche", "t0": t0, "t1": t0 + L / v, "pts": pl.en3d(c), "clip": "marche", "v": v, "objet": "parapluie_guide"})
        del fin
    j0 = st[0]
    et.append({"type": "pose", "t0": et[-1]["t1"], "t1": per, "x": j0[0][0], "y": j0[0][1], "z": M.z(*j0[0]), "cap": j0[1], "prog": "guide"})
    membres.append((gens[0], et, {}))
    for k in range(n):
        et, t = [], 0.
        lieu, cap = st[0][2][k], vers(st[0][2][k], st[0][0])
        for i, t0, t1, pts, but, capn in traj[k]:
            et.append({"type": "pose", "t0": t, "t1": t0, "x": lieu[0], "y": lieu[1], "z": M.z(*lieu), "cap": cap, "prog": "ecoute"})
            et.append({"type": "marche", "t0": t0, "t1": t1, "pts": pts, "clip": "marche", "v": v})
            t, lieu, cap = t1, but, capn
        et.append({"type": "pose", "t0": t, "t1": max(per, t + .5), "x": lieu[0], "y": lieu[1], "z": M.z(*lieu), "cap": cap, "prog": "ecoute"})
        membres.append((gens[k + 1], et, {}))
    if ecart_min({"membres": [{"acteur": q["acteur"], "etapes": e} for q, e, _o in membres], "periode": per})[0] < .47:
        bilan["visite"] = "deux personnes se touchent"
        for g in gens:
            M.nouveaux.remove(g)
        return
    s = M.scene("visite", membres, .35, "standard", periode=per, suit=0)
    e = ecart_min(s)
    bilan["visite"] = {"personnes": n + 1, "arrets": [nom for nom, _o in ordre], "places": [[round(q[0][0], 1), round(q[0][1], 1)] for q in st], "periode_s": round(per), "ecart_min_m": round(e[0], 2), "a": round(e[1], 1)}
    for i, q in enumerate(st):
        for k_, w in enumerate([q[0]] + q[2]):
            M.occupe(*w, M.z(*w), f"visite{i}_{k_}")


# ------------------------------------------------------------------ heures de présence
def seuils(M, bilan):
    """Seuil de présence des gens déjà posés : tous là à H_REF ; même seuil pour un groupe. Musiciens, peintres, métiers et public : toujours là."""
    pr = M.vie["densites"]["profils_horaires"]
    rng = random.Random(M.graine + 5)
    vus = {}
    for lab, gid, x, y in M.ctx["marcheurs"]:
        if gid not in vus:
            f = M.profil(x, y)
            vus[gid] = (round(rng.random() * pr[f][H_REF] * .999, 3), f)
        s, f = vus[gid]
        M.etiquettes.setdefault(lab, []).extend([f"vc_seuil={s:.3f}", f"vc_profil_h={f}"])
        M.heures.append((x, y, s, f))
    grappes = []
    for p in M.ctx["posees"]:
        f = M.profil(p["x"], p["y"])
        g = next((g for g in grappes if p["activite"] == "discussion" and g[0] == "discussion" and math.hypot(g[1] - p["x"], g[2] - p["y"]) < 1.9), None)
        if g is None:
            g = (p["activite"], p["x"], p["y"], round(rng.random() * pr[f][H_REF] * .999, 3), f)
            grappes.append(g)
        p["seuil"], p["profil_h"] = g[3], g[4]
    bilan["heures"] = len(M.heures)


def planifie(ctx):
    M = Monde(ctx)
    M.heures, M.musiques = [], []
    bilan = {}
    seuils(M, bilan)
    public(M, bilan)
    visite(M, bilan)
    files(M, bilan)
    photos(M, bilan)
    visiteurs(M, bilan)
    adosses(M, bilan)
    galeries(M, bilan)
    occupations(M, bilan)
    # dernier filet : une scène de gens ajoutés qui touche encore quelque chose est retirée (elle ferait échouer la garde de foule.py)
    fautifs = {f["acteur"] for f in controle(ctx, {"monde": M, "nouveaux": M.nouveaux, "scenes": M.scenes})}
    neufs = {m["acteur"] for m in M.nouveaux}
    otes = [s for s in M.scenes if any(m["acteur"] in fautifs for m in s["membres"]) and all(m["acteur"] in neufs for m in s["membres"])]
    partis = {m["acteur"] for s in otes for m in s["membres"]}
    M.scenes = [s for s in M.scenes if s not in otes]
    M.nouveaux = [m for m in M.nouveaux if m["acteur"] not in partis]
    for a in partis:
        M.etiquettes.pop(a, None)
        M.libere(a)
    bilan["scenes_retirees"] = [s["genre"] for s in otes]
    for p in ctx["posees"]:                                # le reste (conversations) suit seulement les heures
        if p["acteur"] not in M.pris and not p["metier"] and not p["profil"] and p["activite"] in ("discussion", "attente", "table", "chaise"):
            M.etiquettes.setdefault(p["acteur"], []).extend([f"vc_seuil={p['seuil']:.3f}", f"vc_profil_h={p['profil_h']}"])
            M.heures.append((p["x"], p["y"], p["seuil"], p["profil_h"]))
    for s in M.scenes:
        if s["seuil"] is not None:
            for m in s["membres"]:
                x, y, _z, _e = etat(m, 0., s["periode"])
                M.heures.append((x, y, s["seuil"], s["profil"]))
    bilan["nouveaux"] = len(M.nouveaux)
    bilan["scenes"] = len(M.scenes)
    return {"scenes": M.scenes, "nouveaux": M.nouveaux, "etiquettes": M.etiquettes, "bilan": bilan, "musiques": M.musiques, "heures": M.heures, "profils": ctx["vie"]["densites"]["profils_horaires"], "monde": M}


def controle(ctx, plan_s):
    """Fautes restantes (liste vide attendue) : corps contre objets, contre les corps immobiles des autres, contre les membres de la même scène."""
    M, f = plan_s["monde"], []
    neufs = {m["acteur"] for m in plan_s["nouveaux"]}

    def faute(quoi, a, x, y, d, **k):
        f.append({"acteur": a, "x": round(x, 2), "y": round(y, 2), "distance_m": round(d, 2), "partie": quoi, **k})
    for s in plan_s["scenes"]:
        moi = {m["acteur"] for m in s["membres"]}
        if s["periode"] > 0 or len(moi) > 1:
            d, t, qui = ecart_min(s)
            if d < .46 and moi & neufs:
                x, y, _z, _e = etat(next(m for m in s["membres"] if m["acteur"] == qui[0]), t, s["periode"])
                faute("deux membres", qui[0], x, y, d, avec=qui[1], instant=t, scene=s["genre"])
        for m in s["membres"]:
            if m["acteur"] not in neufs and s["periode"] == 0:
                continue                                    # figurant déjà contrôlé par la garde de foule.py
            for e in m["etapes"]:
                if e["type"] == "cache":
                    continue
                pts = metiers.dense(e["pts"], .2) if e["type"] == "marche" else [(e["x"], e["y"], e["z"])]
                deg = .29 if s["genre"] != "adosse" else .22
                exc = (lambda ob: ob.nom == "batiment" or ob.nom.startswith("column")) if s["genre"] == "adosse" else (lambda ob: ob.nom.startswith("rail")) if s["genre"] == "galerie" else \
                    (lambda ob: ob.nom == "musicien") if s["genre"] == "billet" else None
                for x, y, z in pts:
                    d, ob = M.obs.plus_proche(x, y, z, exc)
                    if ob is not None and d < deg:
                        faute("objet", m["acteur"], x, y, d, objet=ob.nom, scene=s["genre"])
                        break
                    lim = .48 if e["type"] == "pose" else .42      # en marche : épaule contre épaule, sans se toucher
                    if any(c[3] not in moi and not c[3].startswith(s["genre"]) and math.dist(c[:2], (x, y)) < lim and abs(c[2] - z) < 1.5
                           for i in (int((x - .5) // 2), int((x + .5) // 2)) for j in (int((y - .5) // 2), int((y + .5) // 2)) for c in M.corps_g.get((i, j), ())):
                        faute("corps", m["acteur"], x, y, 0., scene=s["genre"], etape=e["type"])
                        break
    return f


def ecrit(plan_s, chemin):
    """Data/scenes_vie.json : repère d'Unreal (cm, degrés)."""
    def et(e):
        r = {k: e[k] for k in ("type", "prog", "clip", "objet") if e.get(k)}
        r["t0"], r["t1"] = round(e["t0"], 3), round(e["t1"], 3)
        if e["type"] == "marche":
            r["pts"] = [c for p in e["pts"] for c in metiers.ue(p)]
            r["v"] = round(100 * e["v"], 1)
        else:
            r["p"] = metiers.ue((e["x"], e["y"], e["z"]))
            r["cap"] = round(-e["cap"], 1)
        if e.get("vise"):
            r["vise"] = metiers.ue(e["vise"])
        return r
    sc = []
    for s in plan_s["scenes"]:
        d = {"id": s["id"], "genre": s["genre"], "periode": s["periode"], "musique": s["musique"], "membres": [
            {"acteur": m["acteur"], "sexe": m["sexe"], "assis": m["assis"], "echelle": round(m["echelle"], 3), "decale": m.get("decale", 0.), "etapes": [et(e) for e in m["etapes"]]} for m in s["membres"]]}
        if s.get("vise"):
            d["vise"] = metiers.ue(s["vise"])
        if "suit" in s:
            d["suit"] = s["suit"]
        sc.append(d)
    mu = [dict({k: v for k, v in m.items() if k not in "xyz"}, p=metiers.ue((m["x"], m["y"], m["z"]))) for m in plan_s["musiques"]]
    Path(chemin).write_text(json.dumps({"format": "scenes/1", "profils": plan_s["profils"], "replis": REPLIS, "programmes": PROGRAMMES, "periode_musique": PERIODE_MUSIQUE, "applaudit": APPLAUDIT,
                                        "musiques": mu, "scenes": sc}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
