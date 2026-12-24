"""Données de vie d'une ville pour Unreal : `vie.json`, calculé depuis le plan (city.json).

Python pur (pas de Blender). Contenu :
  - un graphe de cheminement piéton : trottoirs, passages piétons, allées de la place Jackson, berge, rues piétonnes ;
  - des voies de circulation (sens uniques, voitures et calèches) et des places de stationnement ;
  - des points d'activité orientés (musiciens, gradins, garde-corps...) ; `blender/vie.py` y ajoute ceux qu'on ne
    connaît que dans la scène (bancs, chaises, chevalets, portes, vitrines) et l'occupation des places ;
  - des densités par rue et par moment de la journée.

Unités et axes : mètres, repère de la ville (x vers l'est du plan, y vers le haut du plan, z vers le haut), comme city.json
et Blender. Un cap est donné en degrés, 0 = +x, croissant vers +y. Conversion Unreal : X = 100 x, Y = -100 y, Z = 100 z,
lacet = -cap. Voir docs/UNREAL.md.
"""
import math
import random

FORMAT = "vie/1"
Z0 = .16                                               # dessus du trottoir (buildings.Z0)
# mêmes constantes que blender/alentours.py (RF, CREST_Z, WHARF_Z) : blender/vie.py vérifie l'accord
RF = {"side": 2.8, "apron": 17., "rail": 23., "gradins": 40., "crest": 49., "slope": 68., "wharf": 77.}
CREST_Z = 4.4
BUSY = {"Bourbon St": 1., "Royal St": 1., "Chartres St": .85, "Decatur St": .9, "Orleans St": .7, "St. Peter St": .7, "St. Ann St": .7, "Canal St": .6}   # blender/street.py
FERMEES = {"Bourbon St"}                               # rues fermées aux voitures par des bornes (street.py)
PROFILS = {                                            # multiplicateur de piétons par heure (0 h .. 23 h)
    "standard": [.03, .02, .02, .02, .03, .08, .2, .4, .6, .8, .95, 1., 1., 1., .95, .9, .9, .85, .8, .6, .4, .25, .12, .06],
    "nocturne": [.7, .55, .35, .2, .1, .05, .05, .08, .12, .2, .3, .4, .5, .55, .6, .65, .7, .8, .9, 1., 1., 1., 1., .9],
    "marche": [.0, .0, .0, .0, .0, .05, .3, .8, 1., 1., 1., .8, .7, .8, 1., 1., .9, .5, .2, .1, .0, .0, .0, .0],
}


def area(pts):
    return sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1])) / 2


def unit(p, q):
    d = math.dist(p, q) or 1.
    return (q[0] - p[0]) / d, (q[1] - p[1]) / d


def cap(dx, dy):
    return round(math.degrees(math.atan2(dy, dx)), 1)


class Net:
    """Graphe de cheminement : noeuds fusionnés à 20 cm près, arêtes bidirectionnelles."""

    def __init__(self):
        self.nodes, self.edges, self.index, self.seen = [], [], {}, set()

    def node(self, x, y, z=Z0):
        k = (round(x * 5), round(y * 5), round(z * 2))
        if k not in self.index:
            self.index[k] = len(self.nodes)
            self.nodes.append([round(x, 2), round(y, 2), round(z, 3)])
        return self.index[k]

    def edge(self, a, b, kind, rue=None, largeur=2., poids=1.):
        if a == b or (min(a, b), max(a, b), kind) in self.seen:
            return
        self.seen.add((min(a, b), max(a, b), kind))
        self.edges.append({"a": a, "b": b, "type": kind, "rue": rue, "largeur": round(largeur, 2), "poids": poids})

    def path(self, pts, kind, rue=None, largeur=2., poids=1., z=Z0):
        ids = [self.node(p[0], p[1], p[2] if len(p) > 2 else z) for p in pts]
        for a, b in zip(ids, ids[1:]):
            self.edge(a, b, kind, rue, largeur, poids)
        return ids

    def attach(self, x, y, z, kind, reach=60., rue=None, largeur=2., only=None):
        """Relie le point à l'arête existante la plus proche (qu'on coupe en deux) ; renvoie le noeud du point."""
        n = self.node(x, y, z)
        best = None
        for i, e in enumerate(self.edges):
            if n in (e["a"], e["b"]) or (only and e["type"] not in only):
                continue
            A, B = self.nodes[e["a"]], self.nodes[e["b"]]
            vx, vy = B[0] - A[0], B[1] - A[1]
            L2 = vx * vx + vy * vy or 1e-9
            t = max(0., min(1., ((x - A[0]) * vx + (y - A[1]) * vy) / L2))
            d = math.hypot(x - A[0] - t * vx, y - A[1] - t * vy)
            if d < reach and (best is None or d < best[0]) and abs(A[2] + (B[2] - A[2]) * t - z) < 1.5:
                best = (d, i, t)
        if best:
            _, i, t = best
            e = self.edges[i]
            A, B = self.nodes[e["a"]], self.nodes[e["b"]]
            if 0.02 < t < .98:
                m = self.node(A[0] + (B[0] - A[0]) * t, A[1] + (B[1] - A[1]) * t, A[2] + (B[2] - A[2]) * t)
                self.edges[i] = {**e, "b": m}
                self.seen.add((min(e["a"], m), max(e["a"], m), e["type"]))
                self.edges.append({**e, "a": m})
                self.seen.add((min(m, e["b"]), max(m, e["b"]), e["type"]))
            else:
                m = e["a"] if t <= .02 else e["b"]
            self.edge(n, m, kind, rue, largeur)
        return n


def streets_of(city):
    """Pour chaque rue : longueur, nombre de tronçons, largeur de chaussée."""
    out = {}
    for c in city["centerlines"]:
        o = out.setdefault(c["street"], {"longueur": 0., "troncons": 0})
        o["longueur"] += sum(math.dist(p, q) for p, q in zip(c["pts"], c["pts"][1:]))
        o["troncons"] += 1
    return out


def chaussee(st):
    return st["width"] - 2 * st["sidewalk"]


def fermee(city, lab, p, q):
    """Tronçon p-q sans voitures : rue piétonne, rue fermée, ou l'un des trois côtés dallés de la place Jackson (St. Peter, Chartres, St. Ann ; la rue large qui longe
    le quatrième, Decatur, reste ouverte), comme dans la vraie ville."""
    S = city["streets"]
    if S[lab]["class"] == "pedestrian" or lab in FERMEES:
        return True
    if S[lab]["class"] == "main":
        return False
    x, y = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
    for l in city["landmarks"]:
        if l["type"] == "jackson_square":
            h = l["depth"] / 2
            cx, cy = l["origin"][0] - math.sin(l["angle"]) * h, l["origin"][1] + math.cos(l["angle"]) * h
            if max(abs(x - cx), abs(y - cy)) < max(l["width"], l["depth"]) / 2 + 13.5:      # même zone que `calm` de blender/street.py
                return True
    return False


INVERSES = {"St. Peter St", "St. Ann St"}              # leur bout côté fleuve est fermé : Chartres sort par St. Peter et revient par St. Ann, sans impasse


def sens_unique(city, lab, u):
    """Sens de circulation sur une rue à sens unique, comme street.py : +1 si on roule dans le sens de u."""
    e = 1 if sum(map(ord, lab)) % 2 else -1
    if lab in INVERSES and any(l["type"] == "jackson_square" for l in city["landmarks"]):
        e = -e
    return e if (u[0] + u[1] > 0) else -e


# ------------------------------------------------------------------ piétons
def sidewalks(city, net):
    """Axe de chaque trottoir (au milieu, sans la bordure), relié aux angles des îlots, puis passages piétons."""
    S = city["streets"]
    corners = []                                        # (noeud, cap entrant, cap sortant, bloc, point)
    for B in city["blocks"]:
        pts, labs = B["slab"]["pts"], B["slab"]["edges"]
        n = len(pts)
        sg = 1 if area(pts) > 0 else -1                  # normale vers l'îlot : à gauche si le contour tourne à gauche
        U = [unit(pts[i], pts[(i + 1) % n]) for i in range(n)]
        V = [(-sg * u[1], sg * u[0]) for u in U]
        W = [S[l]["sidewalk"] / 2 if l in S else 0. for l in labs]
        ids = []
        for i in range(n):
            p, h = pts[i], i - 1
            x, y = p[0] + V[h][0] * W[h] + V[i][0] * W[i], p[1] + V[h][1] * W[h] + V[i][1] * W[i]
            ids.append(net.node(x, y))
            corners.append((ids[-1], U[h], U[i], B["id"]))
        for i in range(n):
            if labs[i] in S:
                net.edge(ids[i], ids[(i + 1) % n], "trottoir", labs[i], S[labs[i]]["sidewalk"])
    # passages : depuis un angle, on prolonge le trottoir qu'on vient de suivre (traversée de la rue suivante)
    # ou on revient le long de l'autre (traversée de la rue précédente)
    for n, uin, uout, blk in corners:
        for d in (uin, (-uout[0], -uout[1])):
            best = None
            for m, _, _, blk2 in corners:
                if blk2 == blk or m == n:
                    continue
                dx, dy = net.nodes[m][0] - net.nodes[n][0], net.nodes[m][1] - net.nodes[n][1]
                r = math.hypot(dx, dy)
                if 3. < r < 70. and (dx * d[0] + dy * d[1]) / r > .93 and (best is None or r < best[0]):
                    best = (r, m)
            if best:
                net.edge(n, best[1], "passage", None, 3., 1.4)


def ruelles_pietonnes(city, net):
    """Rues fermées aux voitures : l'axe de la chaussée est un chemin, relié aux trottoirs tous les 14 m."""
    S = city["streets"]
    for c in city["centerlines"]:
        lab = c["street"]
        p, q = c["pts"][0], c["pts"][-1]
        if not fermee(city, lab, p, q):
            continue
        L = math.dist(p, q)
        u = unit(p, q)
        road = chaussee(S[lab])
        k = max(1, int(L // 14))
        ids = [net.node(p[0] + (q[0] - p[0]) * i / k, p[1] + (q[1] - p[1]) * i / k) for i in range(k + 1)]
        for a, b in zip(ids, ids[1:]):
            net.edge(a, b, "rue_pietonne", lab, road * .8, .8)
        for i in range(1, k):                           # traversée jusqu'aux deux trottoirs
            x, y = net.nodes[ids[i]][:2]
            for sg in (1, -1):
                walk = S[lab]["sidewalk"]
                sx, sy_ = x - u[1] * sg * (road / 2 + walk / 2), y + u[0] * sg * (road / 2 + walk / 2)
                m = net.attach(sx, sy_, Z0, "traversee", 6., lab)
                net.edge(ids[i], m, "traversee", lab, 2.)
        for end in (ids[0], ids[-1]):                   # aux carrefours : rattaché au passage le plus proche
            net.attach(*net.nodes[end], "rue_pietonne", 10., lab, road * .8)


def place_jackson(city, net):
    """Allées de la place Jackson (blender/square.py) : deux anneaux, huit rayons, quatre grilles."""
    out = []
    for l in city["landmarks"]:
        if l["type"] != "jackson_square":
            continue
        ox, oy = l["origin"]
        c, s = math.cos(l["angle"]), math.sin(l["angle"])
        D, w = l["depth"], l["width"] / 2
        q = w - 4.5
        cx, cy = ox - s * D / 2, oy + c * D / 2         # centre du jardin : repère S, d = D/2
        P = lambda x, y: (cx + c * x - s * y, cy + s * x + c * y)
        z = Z0 + .05
        # Obstacles du jardin (blender/square.py) : la fontaine (bassin de 2,7 m de rayon à l'extérieur de la margelle) sur l'axe de la cathédrale, 31,5 m
        # devant le centre, et les bancs de l'anneau intérieur (rayon 12,6 m, profondeur 0,6 m). Les trajets restent à plus de 0,6 m de la margelle
        # (cercle de 4,5 m de rayon d'axe, largeur 2 m : décalage latéral d'un passant de 1 m au plus) et loin des bancs (anneau intérieur à 10,8 m, largeur 1,8 m ; anneau extérieur à 29,4 m : les petits arbres sont à 27,2 m).
        FY, R_FONT = 31.5, 4.5
        rings = []
        for r, larg in ((10.8, 1.8), (29.4, 2.4)):
            m = 24
            ids = [net.node(*P(r * math.cos(2 * math.pi * k / m), r * math.sin(2 * math.pi * k / m)), z) for k in range(m) if not (r > 20 and k == 6)] 
            ids.insert(6, None) if r > 20 else None
            for k in range(m):
                if ids[k] is None or ids[(k + 1) % m] is None:      # nœud de l'anneau extérieur sur l'axe de la cathédrale (à 2,75 m de la margelle) : supprimé
                    continue
                a_, b_ = ids[k], ids[(k + 1) % m]
                if r > 20 and k in (5, 6):                         # arcs de l'anneau extérieur qui passent sur le bassin : remplacés par le contournement
                    continue
                net.edge(a_, b_, "allee", "Jackson Square", larg)
            rings.append(ids)
        circ = [net.node(*P(R_FONT * math.cos(math.radians(th)), FY + R_FONT * math.sin(math.radians(th))), z) for th in range(0, 360, 20)]
        for k in range(len(circ)):                                  # tour du bassin
            net.edge(circ[k], circ[(k + 1) % len(circ)], "allee", "Jackson Square", 2.0)
        net.edge(rings[1][5], circ[17], "allee", "Jackson Square", 2.0)      # anneau extérieur -> bassin, côté sud-est (angle 75 degrés de l'anneau, 340 du bassin)
        net.edge(rings[1][7], circ[10], "allee", "Jackson Square", 2.0)      # côté sud-ouest (105 degrés ; 200 du bassin)
        for k in range(8):                              # rayons : larges sur les axes, étroits sur les diagonales
            i = 3 * k
            if k == 2:                                  # rayon de l'axe de la cathédrale : s'arrête avant le bassin et rejoint l'anneau extérieur de part et d'autre
                h = net.node(*P(0, 25.5), z)
                net.edge(rings[0][i], h, "allee", "Jackson Square", 5.2)
                net.edge(h, rings[1][5], "allee", "Jackson Square", 2.4)
                net.edge(h, rings[1][7], "allee", "Jackson Square", 2.4)
                continue
            net.edge(rings[0][i], rings[1][i], "allee", "Jackson Square", 5.2 if k % 2 == 0 else 3.2)
        for k in range(0, 8, 2):                        # axes jusqu'aux grilles
            a = math.pi / 2 * k / 2
            g = net.node(*P(q * math.cos(a), q * math.sin(a)), z)
            if k == 2:                                  # axe de la cathédrale : la fontaine est dessus, on contourne le bassin par le nord
                net.edge(g, circ[3], "allee", "Jackson Square", 2.0)           # angles 60 et 120 degrés du bassin
                net.edge(g, circ[6], "allee", "Jackson Square", 2.0)
            else:
                net.edge(rings[1][3 * k], g, "allee", "Jackson Square", 5.2)
            x, y = net.nodes[g][:2]
            out.append(g)
            m = net.attach(x + (x - cx) / q * 14, y + (y - cy) / q * 14, Z0, "grille", 40., "Jackson Square", 4., ("trottoir", "passage"))      # trottoir voisin
            net.edge(g, m, "grille", "Jackson Square", 4.)
    return out


def promenade(city):
    """Bande de la promenade en crête de la berge : (x0, x1, y_min, y_max) dans le repère de la ville, ou None sans berge."""
    w = city["water"]
    x0, y0, x1, y1 = city["bounds"]
    if not w or max(p[1] for p in w) >= y0:
        return None
    S = city["streets"]
    rue = next((s["street"] for s in city["centerlines"] if max(p[1] for p in s["pts"]) < y0 + .5), None)
    sy = chaussee(S[rue]) / 2 if rue else max(s["width"] for s in S.values()) / 2 + 4
    ys = y0 - sy
    k = min(1., (ys - max(p[1] for p in w)) / 78.8)
    jack = next((l for l in city["landmarks"] if l["type"] == "jackson_square"), None)
    xc = jack["origin"][0] if jack else (x0 + x1) / 2
    zone = (xc - 330, xc + 330) if jack else (x0, x1)
    return max(zone[0], x0 - 20), min(zone[1], x1 + 20), ys - RF["crest"] * k, ys - RF["gradins"] * k


def berge(city, net):
    """Berge d'une ville au bord de l'eau au sud (blender/alentours.riverfront) : trottoir du quai, terre-plein,
    promenade en crête, escaliers des gradins. Renvoie les paramètres de la berge ou None."""
    w = city["water"]
    x0, y0, x1, y1 = city["bounds"]
    if not w or max(p[1] for p in w) >= y0:
        return None
    S = city["streets"]
    rue = next((s["street"] for s in city["centerlines"] if max(p[1] for p in s["pts"]) < y0 + .5), None)
    sy = chaussee(S[rue]) / 2 if rue else max(s["width"] for s in S.values()) / 2 + 4
    ys, yb = y0 - sy, max(p[1] for p in w)
    k = min(1., (ys - yb) / 78.8)
    D = {n: v * k for n, v in RF.items()}
    jack = next((l for l in city["landmarks"] if l["type"] == "jackson_square"), None)
    xc = jack["origin"][0] if jack else (x0 + x1) / 2
    zone = (xc - 330, xc + 330) if jack else (x0, x1)
    a, b = max(zone[0], x0 - 20), min(zone[1], x1 + 20)
    Y = lambda d: ys - d
    zc, za = CREST_Z, Z0 - .02
    mid = lambda d0, d1: (d0 + d1) / 2
    n = max(2, int((b - a) // 12))
    xs = [a + (b - a) * i / n for i in range(n + 1)]
    lines = (("trottoir", mid(0, D["side"]), Z0, "Quai"), ("berge", mid(D["side"], D["apron"]), za, "Terre-plein"), ("berge", mid(D["gradins"], D["crest"]), zc, "Promenade"))
    for i in range(0, n + 1, 3):                        # quai <-> trottoir de la rue du bord, par un passage (avant de tracer le quai)
        net.attach(xs[i], Y(lines[0][1]), Z0, "passage", 30., rue, 3., ("trottoir", "passage"))
    ids = []
    for kind, d, z, lab in lines:
        ids.append(net.path([(x, Y(d)) for x in xs], kind, lab, 3.5 if kind == "berge" else 2.6, z=z))
    for i in range(0, n + 1, 3):                        # quai <-> terre-plein
        net.edge(ids[0][i], ids[1][i], "passage", "Quai", 3.)

    # escaliers des gradins (au milieu et aux deux tiers) et rampes aux extrémités de la zone
    cols = [0, n // 3, n // 2, 2 * n // 3, n] if jack else [0, n]
    for i in cols:
        x = xs[i]
        zs = Z0 + .12
        d0, d1 = D["apron"], D["gradins"]
        pts = [(x, Y(mid(D["side"], D["apron"])), za)] + [(x, Y(d0 + (d1 + 2 - d0) * t / 8), zs + (zc - zs) * t / 8) for t in range(1, 9)] + [(x, Y(mid(D["gradins"], D["crest"])), zc)]
        net.path(pts, "escalier" if jack and abs(x - xc) < 50 else "rampe", "Berge", 4.)
    return {"xc": xc, "ys": ys, "D": D, "zone": [a, b], "jack": bool(jack), "W": 47.5, "k": k}


# ------------------------------------------------------------------ circulation
def voies(city):
    """Voies de circulation : une par sens, sur l'axe de chaque tronçon (sens unique) ou à droite de l'axe (deux sens)."""
    S = city["streets"]
    lanes, nodes = [], {}

    def nd(p):
        k = (round(p[0] / 2), round(p[1] / 2))
        if k not in nodes:
            nodes[k] = {"id": len(nodes), "x": round(p[0], 2), "y": round(p[1], 2), "entrees": [], "sorties": []}
        return nodes[k]
    for c in city["centerlines"]:
        lab = c["street"]
        st = S[lab]
        p, q = c["pts"][0], c["pts"][-1]
        if fermee(city, lab, p, q):
            continue
        u = unit(p, q)
        road = chaussee(st)
        one = road < 10
        dirs = [sens_unique(city, lab, u)] if one else [1, -1]
        for sg in dirs:
            a, b = (p, q) if sg > 0 else (q, p)
            t = (u[0] * sg, u[1] * sg)
            off = 0. if one else road / 4
            r = (t[1] * off, -t[0] * off)               # à droite du sens de marche
            pts = [[round(a[0] + r[0], 2), round(a[1] + r[1], 2)], [round(b[0] + r[0], 2), round(b[1] + r[1], 2)]]
            na, nb = nd(a), nd(b)
            lane = {"id": len(lanes), "rue": lab, "pts": pts, "cap": cap(*t), "sens_unique": one, "largeur": round(min(3.2, road / (1 if one else 2)), 2),
                    "types": ["voiture", "caleche"], "vitesse_ms": 6.5 if st["class"] == "main" else 4.5, "noeud_debut": na["id"], "noeud_fin": nb["id"]}
            na["sorties"].append(lane["id"])
            nb["entrees"].append(lane["id"])
            lanes.append(lane)
    return lanes, list(nodes.values())


def stationnement(city):
    """Places le long des bordures (voir street.py : 1,18 m de la bordure, une tous les 5,6 à 8,5 m)."""
    S = city["streets"]
    rng = random.Random(city["seed"] * 31 + 5)
    spots = []
    for B in city["blocks"]:
        pts, labs = B["slab"]["pts"], B["slab"]["edges"]
        n = len(pts)
        sg = 1 if area(pts) > 0 else -1
        for i in range(n):
            lab = labs[i]
            p, q = pts[i], pts[(i + 1) % n]
            if lab not in S or fermee(city, lab, p, q) or chaussee(S[lab]) <= 6.5:
                continue
            L = math.dist(p, q)
            u = unit(p, q)
            v = (-sg * u[1], sg * u[0])
            road = chaussee(S[lab])
            t = (-u[0], -u[1]) if road >= 10 else None
            if t is None:
                s0 = sens_unique(city, lab, (u[0], u[1]) if u[0] + u[1] > 0 else (-u[0], -u[1]))
                t = u if (s0 > 0) == (u[0] + u[1] > 0) else (-u[0], -u[1])
            s = rng.uniform(8, 13)
            while s < L - 9:
                x, y = p[0] + u[0] * s - v[0] * 1.18, p[1] + u[1] * s - v[1] * 1.18
                spots.append({"x": round(x, 2), "y": round(y, 2), "cap": cap(*t), "rue": lab, "longueur": 5.2, "largeur": 2.2, "occupe": None})
                s += rng.uniform(5.6, 8.5)
    w = city["water"]
    x0, y0, x1, y1 = city["bounds"]
    if w and max(p[1] for p in w) < y0:                  # côté fleuve : voitures garées le long de la bordure sud (alentours.riverfront)
        rue = next((c["street"] for c in city["centerlines"] if max(p[1] for p in c["pts"]) < y0 + .5), None)
        ys = y0 - (chaussee(S[rue]) / 2 if rue else max(s["width"] for s in S.values()) / 2 + 4)
        jack = next((l for l in city["landmarks"] if l["type"] == "jackson_square"), None)
        x = x0 + rng.uniform(2, 8)
        while x < x1 - 8:
            if not (jack and abs(x - jack["origin"][0]) < 47.5):
                spots.append({"x": round(x, 2), "y": round(ys + 1.2, 2), "cap": 0., "rue": rue, "longueur": 5.2, "largeur": 2.2, "occupe": None})
            x += rng.uniform(5.6, 8.5)
    return spots


# ------------------------------------------------------------------ activités tirées du plan
def activites(city, jb):
    """Points d'activité calculables sans la scène : musiciens de rue, gradins et garde-corps de la berge."""
    S = city["streets"]
    rng = random.Random(city["seed"] * 17 + 3)
    out = []
    for B in city["blocks"]:                            # musiciens : sur les trottoirs des rues très fréquentées, loin des angles
        pts, labs = B["slab"]["pts"], B["slab"]["edges"]
        n = len(pts)
        sg = 1 if area(pts) > 0 else -1
        for i in range(n):
            lab = labs[i]
            if lab not in S or BUSY.get(lab, 0) < .85 or math.dist(pts[i], pts[(i + 1) % n]) < 60:
                continue
            p, q = pts[i], pts[(i + 1) % n]
            L, u = math.dist(p, q), unit(p, q)
            v = (-sg * u[1], sg * u[0])
            if rng.random() < .22:
                s, d = rng.uniform(.3, .7) * L, S[lab]["sidewalk"] * .45
                out.append({"type": "musicien", "x": round(p[0] + u[0] * s + v[0] * d, 2), "y": round(p[1] + u[1] * s + v[1] * d, 2), "z": Z0,
                            "cap": cap(-v[0], -v[1]), "rue": lab, "spectateurs": rng.randint(2, 6), "rayon_public": 3.5,
                            "style": rng.choice(("trompette", "saxophone", "fanfare", "guitare", "tambour", "chanteur"))})
    if jb:
        xc, ys, D, a_b = jb["xc"], jb["ys"], jb["D"], jb["zone"]
        Y = lambda d: ys - d
        if jb["jack"]:
            W, n = jb["W"], 20
            zs = Z0 + .12
            run = (D["gradins"] - D["rail"]) / n
            rows = [{"y": round(Y(D["rail"] + run * (i + .5)), 2), "z": round(zs + (CREST_Z - zs) * (i + 1) / n - .45, 2)} for i in range(3, n - 1)]
            out.append({"type": "gradins", "x0": round(xc - W + 2, 2), "x1": round(xc + W - 2, 2), "rangees": rows, "cap": 90., "espacement": .7, "lieu": "berge"})
            for cx in (xc - 110, xc - 55, xc + 55, xc + 110):
                out.append({"type": "musicien", "x": round(cx, 2), "y": round(Y(D["side"] + 1.5), 2), "z": Z0, "cap": 90., "rue": "Quai", "spectateurs": rng.randint(3, 8), "rayon_public": 4., "style": rng.choice(("trompette", "saxophone", "fanfare"))})
        yR = Y(D["crest"] - 1.2)
        x = a_b[0] + 20
        while x < a_b[1] - 20:                          # garde-corps de la crête : on s'accoude face au fleuve
            out.append({"type": "garde_corps", "x": round(x, 2), "y": round(yR, 2), "z": CREST_Z, "cap": -90., "places": 2, "lieu": "berge"})
            x += rng.uniform(7, 16)
    return out


# ------------------------------------------------------------------ places aux galeries et aux balcons
RAILS = ("rail", "rail_plain")                         # modules de garde-corps (blender/modules.py) : origine sur le plancher, 1 m le long de +x, la rue vers -y
ACCOUDOIR = {"rail": 1.04, "rail_plain": .97}          # dessus de la main courante (m au-dessus du plancher)
GENE_GALERIE = ("joist", "frieze", "garland", "pennant", "console", "bracket", "carreaux", "numero", "plaque", "neon", "guirlande", "salissure")   # rien où se tenir : sous le plancher ou au-dessus des têtes


def galeries(copies, boites, batiments, axes, zmin=2.4, zmax=5.6, longueur=2.2, pas=.5):
    """Places debout le long des garde-corps de galerie ou de balcon côté rue, d'après les objets de la scène.

    copies : {module: [(x, y, z, rot, ex, ey, ez), ...]} (repère de la ville, `rot` en radians) ; boites : {module: ((x0, y0, z0), (x1, y1, z1))} ;
    batiments : polygones au sol [[(x, y), ...], ...] ; axes : [(rue, (x, y), (x, y)), ...]. Les travées de garde-corps qui se suivent forment un bord ; un bord est
    gardé s'il a un mur parallèle derrière lui (à 0,6 à 3,2 m) et rien devant (les retours d'extrémité et les cours sont écartés). Une place est à 0,1 m au moins du
    premier objet (jardinière, plante, vantail de volet, poteau). Rend une activité `galerie` par bord : planches réelles (z du garde-corps), cap vers la rue, places
    [x, y, z] sur la ligne du garde-corps (`fond` : 1 si le plancher est libre derrière sur 1,2 m), profondeur du plancher.
    """
    seg = {}
    for m in RAILS:
        for x, y, z, r, ex, *_ in copies.get(m, ()):
            seg.setdefault((round(math.degrees(r) % 360), round(z * 2)), []).append((x, y, z, r, ex, m))
    grille = {}
    for m, pts in copies.items():                        # objets à hauteur de corps au-dessus des planchers
        if m in RAILS or m.startswith(GENE_GALERIE) or m not in boites:
            continue
        (x0, y0, z0), (x1, y1, z1) = boites[m]
        for x, y, z, r, ex, ey, ez in pts:
            if z + z1 * ez < zmin or z + z0 * ez > zmax + 2 or max(abs(x1 - x0) * ex, abs(y1 - y0) * ey) > 9:
                continue
            c, s = math.cos(r), math.sin(r)
            mx, my, hx, hy = (x0 + x1) / 2 * ex, (y0 + y1) / 2 * ey, abs(x1 - x0) / 2 * ex, abs(y1 - y0) / 2 * ey
            o = (x + c * mx - s * my, y + s * mx + c * my, c, s, hx, hy, z + z0 * ez, z + z1 * ez)
            R = math.hypot(hx, hy) + .6
            for i in range(int((o[0] - R) // 2), int((o[0] + R) // 2) + 1):
                for j in range(int((o[1] - R) // 2), int((o[1] + R) // 2) + 1):
                    grille.setdefault((i, j), []).append(o)
    murs = {}
    for P in batiments:
        for a, b in zip(P, P[1:] + P[:1]):
            n = max(1, int(math.dist(a, b) / 2))
            for k in range(n + 1):
                murs.setdefault((int((a[0] + (b[0] - a[0]) * k / n) // 4), int((a[1] + (b[1] - a[1]) * k / n) // 4)), set()).add((tuple(a), tuple(b)))

    def rayon(x, y, dx, dy, portee, parallele):
        """Distance au premier mur dans la direction (dx, dy), ou None."""
        best = None
        for i in range(int(x // 4) - 1, int(x // 4) + 2):
            for j in range(int(y // 4) - 1, int(y // 4) + 2):
                for a, b in murs.get((i, j), ()):
                    ux, uy = b[0] - a[0], b[1] - a[1]
                    det = dx * uy - dy * ux
                    if abs(det) < 1e-9:
                        continue
                    t = ((a[0] - x) * uy - (a[1] - y) * ux) / det
                    q = ((a[0] - x) * dy - (a[1] - y) * dx) / det
                    if 0 <= q <= 1 and 0 < t < portee and (not parallele or abs(det) / math.hypot(ux, uy) > .97) and (best is None or t < best):
                        best = t
        return best

    def gene(x, y, z, rayon_=.27):
        for cx, cy, c, s, hx, hy, z0, z1 in grille.get((int(x // 2), int(y // 2)), ()):
            if z0 > z + 1.8 or z1 < z + .12:
                continue
            dx, dy = x - cx, y - cy
            ex, ey = abs(dx * c + dy * s) - hx, abs(-dx * s + dy * c) - hy
            if math.hypot(max(ex, 0.), max(ey, 0.)) < rayon_:
                return True
        return False
    out = []
    for L in seg.values():                               # bords : travées bout à bout, même direction
        L.sort()
        debut = {}
        for i, (x, y, *_ ) in enumerate(L):
            debut.setdefault((round(x * 4), round(y * 4)), []).append(i)

        def suite(i):
            x, y, z, r, e, _ = L[i]
            fx, fy = x + math.cos(r) * e, y + math.sin(r) * e
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    for j in debut.get((round(fx * 4) + a, round(fy * 4) + b), ()):
                        if j != i and math.hypot(L[j][0] - fx, L[j][1] - fy) < .12 and abs(L[j][2] - z) < .2:
                            return j
            return None
        suiv = {i: suite(i) for i in range(len(L))}
        tetes = set(range(len(L))) - {j for j in suiv.values() if j is not None}
        for i in sorted(tetes):
            ch, vus = [], set()
            while i is not None and i not in vus:
                vus.add(i)
                ch.append(L[i])
                i = suiv[i]
            total = sum(q[4] for q in ch)
            x, y, z, r, e, mod = ch[len(ch) // 2]
            if total < longueur or not zmin <= z <= zmax:
                continue
            nx, ny = -math.sin(r), math.cos(r)            # vers le mur
            mx, my = x + math.cos(r) * e / 2, y + math.sin(r) * e / 2
            prof = rayon(mx, my, nx, ny, 3.4, True)
            if prof is None or prof < .6 or rayon(mx, my, -nx, -ny, 3., False) is not None:
                continue
            rue, dr = None, 1e9
            for lab, a, b in axes:
                vx, vy = b[0] - a[0], b[1] - a[1]
                t = max(0., min(1., ((mx - a[0]) * vx + (my - a[1]) * vy) / (vx * vx + vy * vy or 1e-9)))
                qx, qy = a[0] + vx * t - mx, a[1] + vy * t - my
                d = math.hypot(qx, qy)
                if d < dr and (qx * -nx + qy * -ny) > .8 * d:
                    rue, dr = lab, d
            if rue is None or dr > 14:
                continue
            places, fond, s0 = [], [], .45
            for x, y, z, r, e, _m in ch:
                while s0 <= e:
                    px, py = x + math.cos(r) * s0, y + math.sin(r) * s0
                    if not any(gene(px + nx * d, py + ny * d, z) for d in (.32, .5)):
                        places.append([round(px, 2), round(py, 2), round(z, 3)])
                        fond.append(int(prof >= 1.7 and not any(gene(px + nx * d, py + ny * d, z) for d in (.75, 1., 1.2))))
                    s0 += pas
                s0 -= e
            if places:
                out.append({"type": "galerie", "x": round(mx, 2), "y": round(my, 2), "z": round(ch[len(ch) // 2][2], 3), "cap": cap(-nx, -ny), "rue": rue, "longueur": round(total, 2),
                            "profondeur": round(prof, 2), "appui": ACCOUDOIR[mod], "places": places, "fond": fond})
    out.sort(key=lambda a: (a["x"], a["y"], a["z"]))
    return out



# ------------------------------------------------------------------ densités
def densites(city):
    S = city["streets"]
    sub = any(b["style"].startswith("creole") for b in city["buildings"][:50])
    crowd = city.get("crowd", 1.)
    info = streets_of(city)
    out = {}
    for lab, st in S.items():
        busy = (BUSY.get(lab, .22) if sub else .75 if st["class"] == "main" else .4) * crowd
        base = 45 * busy ** 1.4
        night = {"Bourbon St": 2.3, "Royal St": .35, "Decatur St": .8, "Canal St": .7}.get(lab, .3 if sub else .25)
        one = chaussee(st) < 10
        cars = 0. if lab in FERMEES else (7. if st["class"] == "main" else 2.5 if one else 4.)
        carr = 1.4 if busy > .6 and st["class"] != "main" and lab not in FERMEES else 0.
        out[lab] = {"longueur": round(info.get(lab, {}).get("longueur", 0.), 1), "profil": "nocturne" if lab == "Bourbon St" else "standard",
                    "pietons_par_100m": {"jour": round(base), "soir": round(base * 1.2), "nuit": round(base * night)},
                    "voitures_par_100m": {"jour": cars, "soir": round(cars * .8, 1), "nuit": round(cars * .45, 1)},
                    "caleches_par_100m": {"jour": carr, "soir": round(carr * .6, 1), "nuit": round(carr * .1, 1)}}
    return out


TYPES_ACTIVITES = {
    "banc": {"mouvements": ["assis", "telephone", "discussion_detendue"], "note": "bassin posé sur le siège, face au cap ; 2 places par banc"},
    "chaise": {"mouvements": ["assis", "sit_chair_idle_neutral_01"], "note": "terrasses de café, autour des tables ; dos à la table = ne pas s'asseoir"},
    "table": {"mouvements": ["drink_drinking"], "note": "guéridon ou table : les passants assis alentour boivent"},
    "regarder": {"mouvements": ["attente", "idle_look_around_01", "telephone"], "note": "s'arrête face à une vitrine, un étal, un menu ou une toile ; `objet` précise lequel"},
    "porte": {"mouvements": ["marche"], "note": "point d'apparition ou de disparition : le passant entre dans le bâtiment ou en sort"},
    "arret_caleche": {"mouvements": ["attente", "discussion"], "note": "groupe qui attend ou monte dans une calèche"},
    "discussion": {"mouvements": ["discussion", "discussion_detendue"], "note": "deux à quatre personnes face à face (groupes relevés dans la scène)"},
    "attente": {"mouvements": ["attente", "idle_waiting_01", "telephone"], "note": "personne debout isolée"},
    "musicien": {"mouvements": ["debout, instrument non fourni"], "note": "public (`spectateurs`) en demi-cercle de rayon `rayon_public`"},
    "gradins": {"mouvements": ["assis", "discussion_detendue"], "note": "rangées de gradins de la berge, une place tous les `espacement` m"},
    "garde_corps": {"mouvements": ["attente", "idle_look_around_01"], "note": "s'accoude à la rambarde de la berge, `places` personnes"},
}

ROLES = {
    "police": {"personnages": ["Police_Male_01"], "mouvements": ["idle_waiting_01", "walk_cool_01", "idle_look_around_01"],
               "ou": "axe de la rue citée (rues), à 6 m au plus", "rues": ["Bourbon St"], "presents": {"jour": 1, "soir": 3, "nuit": 5},
               "note": "par binômes quand ils sont deux ; immobiles surtout, une patrouille lente d'un bout à l'autre de la rue"},
    "livraison": {"personnages": ["Delivery_Male_01"], "mouvements": ["walk_fast_01", "idle_neutral_01"],
                  "ou": "devant les vitrines (activités de type vitrine), trottoir côté façade", "presents": {"jour": 2, "soir": 1, "nuit": 0},
                  "note": "en marche rapide d'une porte à l'autre ; arrêts de 20 à 60 s à une porte"},
    "sport": {"personnages": ["Sports_Female_01", "Sports_Male_01"], "mouvements": ["walk_fast_01", "idle_breathe_01"],
              "ou": "promenade de la crête de la berge (type berge, bande de la crête)", "presents": {"jour": 2, "soir": 2, "nuit": 1},
              "note": "joggeurs : une vitesse de 2,5 à 3,2 m/s (clip de marche rapide accéléré), aller-retour le long du fleuve"},
    "ouvrier": {"personnages": ["Construction_Male_01", "Construction_Male_02", "Gardener_Male_01", "Security_Male_01", "Chef_Female_01"],
                "mouvements": ["idle_neutral_01", "walk_neutral_01"], "ou": "à placer à la main ou par zone (chantier, jardin, entrée de restaurant)",
                "presents": {"jour": 0, "soir": 0, "nuit": 0}, "note": "exportés mais non placés par défaut"},
}


def zones(city, jb):
    z = []
    for l in city["landmarks"]:
        if l["type"] == "jackson_square":
            z.append({"id": "jackson_square", "type": "place", "centre": [round(l["origin"][0] - math.sin(l["angle"]) * l["depth"] / 2, 2), round(l["origin"][1] + math.cos(l["angle"]) * l["depth"] / 2, 2)],
                      "rayon": round(l["width"] / 2 + 12, 1), "pietons_par_100m2": {"jour": 1.4, "soir": 1.0, "nuit": .35}, "profil": "standard",
                      "artistes": "grille nord-ouest, nord-est et sud-est (voir activités)"})
        elif l["type"] == "st_louis_cathedral":
            z.append({"id": "cathedrale", "type": "monument", "centre": [round(l["origin"][0], 2), round(l["origin"][1], 2)], "rayon": 30., "pietons_par_100m2": {"jour": .5, "soir": .2, "nuit": .05}, "profil": "standard"})
    if jb:
        z.append({"id": "berge", "type": "berge", "x0": jb["zone"][0], "x1": jb["zone"][1], "pietons_par_100m": {"jour": 18, "soir": 28, "nuit": 6}, "profil": "standard"})
    return z


# ------------------------------------------------------------------ assemblage
def build(city):
    net = Net()
    sidewalks(city, net)
    ruelles_pietonnes(city, net)
    gates = place_jackson(city, net)
    jb = berge(city, net)
    lanes, vnodes = voies(city)
    return {
        "format": FORMAT,
        "ville": city["name"],
        "graine": city["seed"],
        "unites": {"longueur": "m", "axes": "x est du plan, y haut du plan, z haut (repère de city.json et de Blender)",
                   "cap": "degrés, 0 = +x, croissant vers +y ; le personnage regarde dans la direction du cap",
                   "unreal": "X_ue = 100 x, Y_ue = -100 y, Z_ue = 100 z, lacet_ue = -cap ; rot (radians) d'un module Blender -> cap = rot en degrés - 90"},
        "pietons": {"noeuds": [{"id": i, "x": n[0], "y": n[1], "z": n[2]} for i, n in enumerate(net.nodes)], "aretes": net.edges,
                    "types": {"trottoir": "axe du trottoir", "passage": "passage piéton (attendre au bord si une voiture passe)", "allee": "allées de la place",
                              "grille": "sortie de la place", "rue_pietonne": "chaussée fermée aux voitures", "traversee": "traversée libre d'une rue fermée",
                              "berge": "terre-plein et promenade de la berge", "escalier": "gradins ou escalier", "rampe": "rampe de la digue"}},
        "voies": {"voies": lanes, "noeuds": vnodes,
                  "regles": "sens unique : une seule voie, au milieu de la chaussée ; deux sens : une voie par sens, à droite de l'axe. Les calèches suivent les mêmes voies, à 2,2 m/s."},
        "stationnement": stationnement(city),
        "activites": activites(city, jb),
        "types_activites": TYPES_ACTIVITES,
        "densites": {"rues": densites(city), "zones": zones(city, jb), "profils_horaires": PROFILS,
                     "unite": "personnes ou véhicules présents pour 100 m de rue (les deux côtés) à un instant donné ; jour 10-17 h, soir 17-21 h, nuit 21-4 h",
                     "roles": ROLES},
        "berge": jb,
    }


def check(vie):
    """Défauts : noeud isolé, arête vers un noeud inconnu, composantes piétonnes séparées, voie sans noeud."""
    errs = []
    P = vie["pietons"]
    n = len(P["noeuds"])
    adj = {i: set() for i in range(n)}
    for e in P["aretes"]:
        if not (0 <= e["a"] < n and 0 <= e["b"] < n):
            errs.append(f"arête hors graphe {e}")
            continue
        adj[e["a"]].add(e["b"])
        adj[e["b"]].add(e["a"])
    seen, comps = set(), []
    for i in range(n):
        if i in seen:
            continue
        stack, c = [i], 0
        seen.add(i)
        while stack:
            k = stack.pop()
            c += 1
            for m in adj[k]:
                if m not in seen:
                    seen.add(m)
                    stack.append(m)
        comps.append(c)
    big = max(comps) if comps else 0
    small = [c for c in comps if c < big]
    if small:
        errs.append(f"{len(small)} composantes piétonnes séparées (tailles {sorted(small)[:6]}) sur {n} noeuds")
    return errs
