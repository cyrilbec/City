"""Placement des traces de la vie quotidienne (modules de `objets_vie.py` et `ouvertures.py`).

Quatre accroches, toutes avec une graine à elles (rien de ce qui existait ne bouge) :
  galerie()  fin de `Builder.gallery` : fauteuils, tables, tapis, colliers, stores, suspensions du rez-de-chaussée ;
  facade()   dans `Builder.everyday`  : affiches, plaques, interphones, caméras, pots et paillassons des portes ;
  rue()      fin de `Life.run`        : tables servies, ardoises, livraisons, trottoirs lavés, bacs, journaux, marques au sol, vélos ;
  place()    même moment              : voyantes et peintres de la place Jackson.
Règle du trottoir : `Trottoir.passage` exige 1,3 m libre d'un seul tenant entre le nouvel objet et ce qui lui fait face. Dans les galeries, meubles
côté mur : le bord du garde-corps reste libre pour les passants accoudés.
"""
import math
import os
import random

from meshbuf import Frame

Z0 = .16
ACTIF = not os.environ.get("VC_SANS_DECOR")            # VC_SANS_DECOR=1 : la ville sans ces ajouts, pour comparer
VIVANTES = ("Bourbon St", "Royal St", "Chartres St", "Decatur St", "St. Peter St", "St. Ann St", "Orleans St")
PASSAGE = 1.3
# demi-largeur des objets posés sur un trottoir, pour mesurer le passage
RAYONS = {"column": .12, "post": .1, "street_lantern": .2, "modern_lamp": .2, "trash_can": .3, "trash_bag": .25, "hydrant": .2, "utility_box": .35, "gueridon": .37, "chaise": .28,
          "chalkboard": .35, "poteau_bois": .18, "poteau_tr1": .18, "poteau_tr2": .18, "bench": .4, "tree_small": .2, "pot_a": .25, "pot_b": .25, "bac_oranger": .3, "bac_fleuri": .3, "planter_box": .35,
          "clay_pot": .25, "tonneau": .33, "cartes": .25, "portant": .35, "etal_fruits": .5, "etal_fleurs": .5, "seaux_fleurs": .4, "bac_livres": .35, "bac_disques": .35, "menu": .25, "diable": .35,
          "carton": .3, "cageot": .3, "stop_sign": .05, "stop_post": .05, "corbeille": .3, "bike": .32, "bike1": .32, "bike2": .32, "chevalet0": .35, "chevalet1": .35, "chevalet2": .35,
          **{f"pot_porte{k}": .24 for k in range(4)}, **{f"menu_ardoise{k}": .3 for k in range(6)}, **{f"livraison{k}": .3 for k in range(5)}, "bac_roulant0": .36, "bac_roulant1": .36,
          "seau_essoreur": .35, "chevalet_mouille": .16, **{f"journaux{k}": .2 for k in range(3)}}


def rnd(*k):
    return random.Random("hab|" + "|".join(f"{x:.1f}" if isinstance(x, float) else str(x) for x in k))


# ------------------------------------------------------------------ galeries
def plantation(look, F):
    """Jardinières et suspensions d'une maison : un seul goût par maison (None : les pots de terre d'origine)."""
    if not ACTIF:
        return None, None
    r = rnd("plantes", F.o[0], F.o[1])
    return r.choice((None, 0, 0, 1, 1, 2, 3, 3, 4, 5)), r.choice((None, None, 0, 1, 2, 2))


def galerie(bd, F, L, D, levels, look, decks, cordes, dzs, sag, roofed, posts, street=""):
    if not ACTIF or not bd.city.get("subtropical") or look["_iron"] == "#c9c3b4" and D < 1.4:
        return
    I, r = bd.inst, rnd("galerie", F.o[0], F.o[1], L)
    floors = len(levels) - 1
    teinte = r.choice(("#1d2320", "#23382f", "#e4e0d4", "#4a5a66", "#7a2f28", look["_iron"]))
    habitee = r.random() < .72
    fete = look["_party"] or street in ("Bourbon St", "Royal St")
    if posts and levels[1] >= 3.75 and look["_green"] and r.random() < .45:           # verdure pendue au-dessus du trottoir : jamais sous 2,3 m
        k = r.choice((1, 2, 2))
        for G, span, i in cordes:
            if (i + k) % 2 == 0 and r.random() < .8:
                I.add(f"suspension{k}", G.p(span / 2, .3, levels[1] - .34), r.uniform(0, 6), r.uniform(.85, 1.))
    for f in decks:
        z, haut = levels[f], None
        if f + 1 in decks:
            haut = levels[f + 1] - .06
        elif f == floors - 1 and roofed:
            haut = levels[floors] - .5
        lisse = lambda i, G, u: G.p(u, 0, z + .975 + dzs(i, u, f))
        for i, (G, span, _k) in enumerate(cordes):                                     # sur la lisse : un objet au plus par travée
            t = r.random()
            u = span * r.uniform(.35, .65)
            if span < 1.3 or look["_party"] and f == 1 and t > .5:
                continue
            if t < .035:
                I.add(f"tapis_rail{r.randrange(3)}", lisse(i, G, u), G.angle)
            elif t < .035 + (.16 if fete else .03):
                I.add(f"colliers_rail{r.randrange(2)}", lisse(i, G, u), G.angle)
        if f == 1 and r.random() < .06 and L > 4:
            G, span, _k = cordes[len(cordes) // 3]
            if span > 1.6:
                I.add(f"panneau_rail{r.randrange(3)}", lisse(len(cordes) // 3, G, span / 2), G.angle)
        if posts and haut and haut - z > 2.75 and D > 1.4:
            deco = r.random()
            for i, (G, span, _k) in enumerate(cordes[:-1]):
                if deco < .09 and r.random() < .6 and span > 2.1:
                    I.add("store_bambou", G.p(span / 2, .16, haut - .16), G.angle, (min(1.25, (span - .3) / 1.8), 1, 1))
                elif .09 < deco < .14:
                    I.add("rideau_galerie", G.p(.1, .12, haut - .16), G.angle, (1, 1, (haut - .2 - z) / 2.69))
            if r.random() < .12:
                G, span, _k = cordes[-1]
                I.add("carillon", G.p(span * .7, .5, haut - .14), r.uniform(0, 6))
        if not (habitee and posts and D > 1.5):
            continue
        baies = sorted(o[0] for o in bd._fops.get(f, (0, ()))[1])                      # meubles entre deux portes-fenêtres, contre le mur
        libres = [((a + e) / 2, e - a) for a, e in zip(baies, baies[1:])] if len(baies) > 1 else [(L * .28, 1.6)]
        genre = r.randrange(4)
        for s, large in libres:
            if r.random() > .42:
                continue
            pose = lambda n, ds, d, rot=0., te=teinte, F=F: I.add(n, F.p(s + ds, -d, z + sag(s + ds, f) * d / D), F.angle + rot + r.gauss(0, .1), 1., te)
            d = .62
            if genre == 0:
                n = f"gal_berceuse{r.randrange(2)}"
                pose(n, -.42, d + .06)
                if large > 2.2 and r.random() < .7:
                    pose(n, .5, d + .1, .15)
                    pose(f"gal_table{r.randrange(2)}", .04, d + .1)
            elif genre == 1:
                pose("gal_table0", 0, d + .05)
                pose("gal_chaise", -.55, d, .55)
                if r.random() < .75:
                    pose("gal_chaise", .55, d, -.55)
            elif genre == 2:
                pose(f"pot_porte{r.randrange(4)}", -.3, .42)
                pose("gal_chaise", .3, d, .1)
            else:
                pose(f"pot_porte{r.choice((0, 1, 1, 2, 3))}", 0, .42)
                if r.random() < .4:
                    pose(f"pot_porte{r.randrange(4)}", .45, .36)


# ------------------------------------------------------------------ façades
def facade(bd, B, F, L, look, i, lamp_s, vine_s):
    if not ACTIF or not bd.city.get("subtropical") or look["wall"] == "glass":
        return
    I, r = bd.inst, rnd("facade", B["seed"], i)
    ops = sorted(bd._g_ops, key=lambda o: o[0])
    if not ops:
        return
    vive = B["street"] in VIVANTES
    large = lambda o: o[1] / 2 + (o[1] * .5 + .05 if "open" in o[4] and o[4].startswith("win_") else .16)       # volets rabattus compris
    pris = [(o[0] - large(o), o[0] + large(o)) for o in ops]
    pris += [(s - .3, s + .3) for s in (lamp_s,) if s is not None] + [(s - 1.3, s + 1.3) for s in (vine_s,) if s is not None] + [(-1, .45), (L - .32, L + 1)]
    pris.sort()
    vides, x = [], 0.
    for a, e in pris:
        if a - x > .3:
            vides.append((x, a))
        x = max(x, e)

    def mur(nom, w, z, d=-.004):
        """Pose un objet mural de largeur w dans un vide du mur."""
        c = [(a, e) for a, e in vides if e - a > w + .08]
        if not c:
            return False
        a, e = c[r.randrange(len(c))]
        s = r.uniform(a + w / 2 + .04, e - w / 2 - .04)
        I.add(nom, F.p(s, d, z), F.angle)
        vides.remove((a, e))
        vides.extend(v for v in ((a, s - w / 2), (s + w / 2, e)) if v[1] - v[0] > .3)
        return True
    if r.random() < (.1 if vive else .06):
        mur(f"plaque_histo{r.randrange(3)}", .5, 1.62)
    if r.random() < (.16 if B["street"] in ("Bourbon St", "Decatur St", "St. Peter St") else .05):
        mur(f"affiches_mur{r.randrange(4)}", 1.3, 1.5)
    if r.random() < .3:
        mur(f"plaquette{r.randrange(5)}", .32, 1.62)
    if r.random() < .16:
        mur("interphone", .14, 1.38)
    if r.random() < (.16 if vive else .06):
        mur(f"autocollants{r.randrange(3)}", .32, 1.3)
    if r.random() < .13:
        mur("compteur_gaz", .5, 0., 0.)
    if r.random() < (.1 if vive else .04):
        I.add("camera_mur", F.p(r.choice((.5, L - .5)), 0, 2.85), F.angle)
    commerce = look["shop"] or look["_arched"]
    for o in ops:
        if o[4] not in ("door", "arch_door"):
            continue
        if not commerce and r.random() < .32:
            I.add(f"paillasson{r.randrange(3)}", F.p(o[0], -.58, 0), F.angle + r.gauss(0, .03))
        if r.random() < (.2 if commerce else .3):                                      # deux pots pareils, ou un seul
            k, deux = r.randrange(4), r.random() < .5
            for sg in ((-1, 1) if deux else (r.choice((-1, 1)),)):
                s = o[0] + sg * (o[1] / 2 + .34)
                if .3 < s < L - .3:
                    I.add(f"pot_porte{k}", F.p(s, -.29, 0), r.uniform(0, 6), r.uniform(.85, 1.05))


# ------------------------------------------------------------------ trottoirs
class Trottoir:
    """Bords d'îlot : retrouve le trottoir qui longe un point et mesure le passage libre en travers."""

    def __init__(self, life):
        self.life, self.bords, self.grille = life, [], {}
        city = life.city
        for B in city["blocks"]:
            S = B["slab"]
            n = len(S["pts"])
            for i, (p, lab) in enumerate(zip(S["pts"], S["edges"])):
                q = S["pts"][(i + 1) % n]
                L = math.dist(p, q)
                if lab in city["streets"] and L > 8:
                    self.bords.append((Frame((*p, 0.), ((q[0] - p[0]) / L, (q[1] - p[1]) / L)), L, lab, city["streets"][lab]["sidewalk"]))
        for nom, rows in life.inst.pts.items():
            if nom in RAYONS:
                for p in rows:
                    if -.1 < p[2] < .6:
                        self.ajoute(p[0], p[1], RAYONS[nom])

    def ajoute(self, x, y, r):
        self.grille.setdefault((int(x // 4), int(y // 4)), []).append((x, y, r))

    def bord(self, x, y):
        """(repère du bord, s, d, largeur du trottoir, rue) pour un point du trottoir, sinon None."""
        for F, L, lab, walk in self.bords:
            dx, dy = x - F.o[0], y - F.o[1]
            s, d = dx * F.u[0] + dy * F.u[1], dx * F.v[0] + dy * F.v[1]
            if 0 < s < L and -.2 < d < walk + .6:
                return F, s, d, walk, lab
        return None

    def passage(self, x, y, r, demi=None):
        """Reste-t-il PASSAGE entre les objets, à la hauteur de celui-ci ? r : demi-encombrement en travers, demi : le long du trottoir."""
        b = self.bord(x, y)
        if not b:
            return False
        F, s, d, walk, _lab = b
        demi = demi or r
        occ = [(d - r, d + r)]
        i, j = int(x // 4), int(y // 4)
        for u in (-1, 0, 1):
            for v in (-1, 0, 1):
                for a, e, q in self.grille.get((i + u, j + v), ()):
                    dx, dy = a - F.o[0], e - F.o[1]
                    s2, d2 = dx * F.u[0] + dy * F.u[1], dx * F.v[0] + dy * F.v[1]
                    if math.hypot(s2 - s, d2 - d) < q + min(r, demi) + .02:
                        return False                                                  # deux objets se toucheraient
                    if abs(s2 - s) < demi + q + .65 and -.2 < d2 < walk + .3:
                        occ.append((d2 - q, d2 + q))
        occ.sort()
        x0, mieux = .0, 0.
        for a, e in occ:
            mieux = max(mieux, a - x0)
            x0 = max(x0, e)
        return max(mieux, walk - x0) >= PASSAGE

    def pose(self, nom, x, y, rot, r, demi=None, scale=1., tint=(1, 1, 1), porte=False):
        """Pose au sol si rien ne gêne. `occ` (portes, passants, vues) est consulté avec un petit rayon, sauf `porte` (objet propre à une devanture)."""
        L = self.life
        if any(math.hypot(x - a, y - e) < 6.5 for a, e in L.clear) or any(max(abs(x - a), abs(y - e)) <= h for a, e, h in L.calm):
            return False
        if not self.passage(x, y, r, demi) or not (porte or L.occ.free(x, y, .12)):
            return False
        L.occ.add(x, y, r)
        L.inst.add(nom, (x, y, Z0), rot, scale, tint)
        self.ajoute(x, y, r)
        return True


def tables(I):
    """Couverts sur chaque guéridon, dans toutes les villes : tournés comme les chaises qui les entourent."""
    chaises = {}
    for p in I.pts.get("chaise", ()):
        chaises.setdefault((int(p[0] // 2), int(p[1] // 2)), []).append(p)
    for p in list(I.pts.get("gueridon", ())):
        i, j = int(p[0] // 2), int(p[1] // 2)
        pres = [q for u in (-1, 0, 1) for v in (-1, 0, 1) for q in chaises.get((i + u, j + v), ()) if .3 < math.hypot(q[0] - p[0], q[1] - p[1]) < 1.]
        a = math.atan2(pres[0][1] - p[1], pres[0][0] - p[0]) if pres else 0.
        t = rnd("table", float(p[0]), float(p[1])).random()
        if t < .93:
            I.add(f"couvert{int(t / .93 * 6)}", (p[0], p[1], p[2] + .7355), a)


def rue(life):
    city, I = life.city, life.inst
    if not ACTIF:
        return
    tables(I)
    if not city.get("subtropical"):
        return
    pots = [(k, p) for k in [f"pot_porte{k}" for k in range(4)] for p in I.pts.get(k, ()) if p[2] < .6]
    for k in {k for k, _ in pots}:                                 # pots de seuil posés par facade(), avant le mobilier : ne gardent leur place que s'ils laissent passer
        I.pts[k] = [p for p in I.pts[k] if p[2] >= .6]
    libres = _velos(life)
    T = Trottoir(life)
    for p in libres:
        _attache(T, p)
    for k, p in pots:
        if T.passage(p[0], p[1], .24):
            I.pts[k].append(p)
            T.ajoute(p[0], p[1], .24)
    for k in {k for k, _ in pots}:
        if not I.pts[k]:
            del I.pts[k]
    # devant les commerces
    lavages = 0
    for n, (F, L, kind, _bare) in enumerate(life.shops):
        at = lambda s, d: F.p(s, d, 0)[:2]
        bas = life.night
        q = rnd("commerce", F.o[0], F.o[1])
        essai = lambda nom, d, rr, demi, k=5, rot=0., **kw: any(T.pose(nom, *at(L * q.uniform(.08, .92), d), F.angle + rot, rr, demi, **kw) for _ in range(k))
        if q.random() < .5:                                       # ardoise en travers du trottoir, côté mur, lisible en marchant
            m = {0: 5, 1: q.choice((0, 1)), 3: 4, 5: 4, 6: 4, 7: 2, 8: 3, 9: 0}.get(kind, 4)
            essai(f"menu_ardoise{m}", -.36, .32, .32, rot=math.pi / 2 + q.gauss(0, .12))
        if q.random() < (.2 if kind in (1, 7, 9) else .09) and not bas:
            k = {1: (0, 1, 2, 3), 7: (1, 3, 4), 9: (0, 2, 4)}.get(kind, (1, 4))
            essai(f"livraison{q.choice(k)}", -.26, .24, .5)
        if lavages < 9 and not bas and q.random() < .1 and L > 5:   # trottoir qu'on lave
            for s in (1.2, L * .4, L * .55):
                if T.pose("seau_essoreur", *at(s, -.06), F.angle, .3, .4, porte=True):
                    lavages += 1
                    I.add("tuyau_lavage", F.p(s + .7, -.03, 0), F.angle)
                    I.add(f"trottoir_mouille{lavages % 2}", F.p(s + 1.7, -.0, 0), F.angle)
                    T.pose("chevalet_mouille", *at(s + 2.9, -.55), F.angle + math.pi / 2 + .2, .16, .16)
                    break
    # le long de chaque bord d'îlot
    for F, L, lab, walk in T.bords:
        q = rnd("bord", F.o[0], F.o[1], lab)
        vive, W = lab in VIVANTES, F.angle
        if not vive or q.random() < .3:                            # bacs roulants contre les murs, par un ou deux
            s = q.uniform(8, 20)
            while s < L - 8:
                if q.random() < .5 and T.pose("bac_roulant0", *F.p(s, walk - .42, 0)[:2], W + q.gauss(0, .07), .36, .32) and q.random() < .55:
                    T.pose("bac_roulant1", *F.p(s + .72, walk - .42, 0)[:2], W + q.gauss(0, .07), .36, .32)
                s += q.uniform(16, 34)
        if q.random() < (.6 if vive else .15):                     # distributeurs de journaux près des angles, dos à la chaussée
            s = q.choice((7.5, L - 7.5)) + q.uniform(-1.5, 1.5)
            for k in range(q.choice((1, 2, 3))):
                T.pose(f"journaux{(k + int(s)) % 3}", *F.p(s + .5 * k, .42, 0)[:2], W + math.pi, .2, .22)
        if F.u[0] + F.u[1] > 0 and q.random() < .45:               # repérage des réseaux à la bombe
            s, k = q.uniform(9, max(10, L - 9)), q.randrange(3)
            if s < L - 6:
                I.add(f"marque_sol{k}", F.p(s, -q.uniform(2.6, 3.4), .003), W + q.choice((0, math.pi, .3)))
    for nom in ("poteau_bois", "poteau_tr1", "poteau_tr2"):         # affichettes agrafées à hauteur des yeux
        for p in list(I.pts.get(nom, ())):
            t = rnd("affiche", float(p[0]), float(p[1])).random()
            if t < .55:
                I.add(f"affiches_poteau{int(t / .55 * 3)}", (p[0], p[1], p[2] + 1.5), t * 60)


def _velos(life):
    """Retire les vélos semés en travers du trottoir par `street` et les rend ; ceux de la station (sur la chaussée) restent."""
    pts = life.inst.pts
    rows = pts.pop("bike", [])
    station = [p for p in rows if p[2] < .1]
    if station:
        pts["bike"] = station
    return [p for p in rows if p[2] >= .1]


def _attache(T, p):
    """Vélo rangé le long de la bordure, contre un poteau s'il y en a un à portée ; trois modèles tirés selon la position. Sans place, il disparaît."""
    b = T.bord(p[0], p[1])
    if not b:
        return
    F, s, _d, _walk, _lab = b
    r = rnd("velo", float(p[0]), float(p[1]))
    for ds in (0, .5, -.5, 1.2, -1.2, 2., -2., 2.8):
        for d in (.62, .74):
            x, y, _ = F.p(s + ds, d, 0)
            if T.passage(x, y, .27, .92):
                rot = F.angle + math.pi / 2 * r.choice((-1, 1)) + r.gauss(0, .05)
                T.life.inst.pts.setdefault(r.choice(("bike", "bike1", "bike1", "bike2")), []).append((x, y, p[2], rot, *p[4:]))
                for e in (-.62, 0, .62):
                    T.ajoute(*F.p(s + ds + e, d, 0)[:2], .3)
                return


# ------------------------------------------------------------------ place Jackson
def place(life):
    I = life.inst
    if not ACTIF or not any(l["type"] == "jackson_square" for l in life.city["landmarks"]):
        return
    for p in list(I.pts.get("table_nappe", ())):
        I.add(f"voyante{int(rnd('voyante', float(p[0]), float(p[1])).random() * 3)}", p[:3], p[3])
    for nom in [f"toiles{k}" for k in range(8)]:
        for p in list(I.pts.get(nom, ())):
            r = rnd("peintre", float(p[0]), float(p[1]))
            if r.random() > .62:
                continue
            F = Frame(p[:3], (math.cos(p[3]), math.sin(p[3])))
            for _ in range(6):                                     # à portée de main du peintre, contre ses toiles
                x, y, z = F.p(r.uniform(-1.3, 1.3), -r.uniform(.75, 1.2), 0)
                if life.occ.free(x, y, .3) and all(math.hypot(x - a, y - e) > 6.5 for a, e in life.clear):
                    life.occ.add(x, y, .42)
                    I.add(f"peintre{r.randrange(3)}", (x, y, z), F.angle + r.gauss(0, .15))
                    break
