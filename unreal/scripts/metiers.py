"""Métiers de la rue (chantier M7) : serveurs des terrasses, livreurs au diable, balayeurs de caniveau. Python pur (pas d'`unreal`).

Appelé par `foule.py` (étape `placer`, après les voitures, tirages à part `GRAINE + 61`) : il choisit les lieux et calcule les trajets, contrôlés
contre les objets solides (`obstacles.py`, même dégagement que les marcheurs de M4 : 0,40 m) et les figurants debout déjà posés ; `foule.py` pose
les personnages (BP_Figurant, étiquette `vc_metier=<genre>`) et écrit `Data/metiers.json`, que le greffon VCFoule (VCMetiers.cpp) joue en jeu.

Ce qui est vérifié pour chacun (`controle`, repris par la garde finale de `placer`) :
  - serveur : son corps tout le long des trajets porte -> tables et à sa place de service (0,40 m), le plateau tenu à gauche à hauteur de poitrine
    (0,05 m des objets qui montent jusqu'à lui : murs, poteaux, parasols ; il passe au-dessus des tables et des chaises) ;
  - livreur : son corps (0,40 m) ; le diable poussé devant lui à l'aller (rigide, essieu à 1,26 m) et tiré derrière au retour (il suit la main
    comme une remorque), roues et bavette à 0,12 m des objets ; le diable debout devant la porte et la pile qui y entre ;
  - balayeur : son corps (0,40 m) le long de la boucle du caniveau, le chariot poussé devant lui (0,85 m, 0,42 m de dégagement), la brosse du
    balai (1,15 m devant, 0,6 m de large, objets bas compris).
Les trajets sont tracés par A* sur une grille de 0,2 m (cases libres : dégagement, voie piétonne, loin des figurants debout), simplifiés,
arrondis et revérifiés.
"""
import heapq
import math

import obstacles

PAS = 0.2                     # m : grille de l'A*
DEG = obstacles.DEGAGEMENT    # 0,40 m
FIGE_LIBRE = 0.72             # m entre un métier et un figurant debout (deux corps et un jeu)
# diable (repère : essieu ; voir tools/export_accessoires.py) : poussé, l'essieu est à 1,26 m devant le corps ; tiré, à 1,0 m derrière la main
DIABLE_AVANT = 1.26
DIABLE_TIRE = 0.93
MAIN_DOS = 0.30
CHARIOT_AVANT = 0.85
BROSSE_AVANT = 1.15


def ue(p):
    return [round(100.0 * p[0], 1), round(-100.0 * p[1], 1), round(100.0 * (p[2] if len(p) > 2 else 0.0), 1)]


def lacet_ue(dx, dy):
    return round(-math.degrees(math.atan2(dy, dx)), 2)


class Plan:
    """Outils communs : liberté d'un point, A*, contrôle d'un trajet."""

    def __init__(self, obs, net, permis, figes, interdit):
        self.obs, self.net, self.permis, self.interdit = obs, net, permis, interdit
        self.figes = {}
        for x, y in figes:
            self.figes.setdefault((int(x // 2), int(y // 2)), []).append((x, y))
        self.cache = {}

    def z(self, x, y):
        pr = self.net.proche(x, y, 6.0)
        if not pr:
            return 0.16
        e = self.net.E[pr[0]]
        a, b = self.net.pt(e["a"]), self.net.pt(e["b"])
        return a[2] + (b[2] - a[2]) * pr[1]

    def pres_fige(self, x, y, r=FIGE_LIBRE):
        cx, cy = int(x // 2), int(y // 2)
        return any((fx - x) ** 2 + (fy - y) ** 2 < r * r for i in (cx - 1, cx, cx + 1) for j in (cy - 1, cy, cy + 1) for fx, fy in self.figes.get((i, j), ()))

    def libre(self, x, y, deg=DEG, voie=True):
        k = (round(x / 0.05), round(y / 0.05), deg, voie)
        r = self.cache.get(k)
        if r is None:
            z = self.z(x, y)
            r = self.obs.libre(x, y, z, deg) and not self.pres_fige(x, y) and not self.interdit(x, y) and (not voie or self.permis(x, y))
            self.cache[k] = r
        return r

    def vue(self, a, b, deg=DEG, voie=True):
        n = max(1, int(math.dist(a, b) / 0.1))
        return all(self.libre(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n, deg, voie) for i in range(n + 1))

    def astar(self, a, b, deg=DEG, voie=True, marge=6.0, maxi=60000):
        """Trajet libre de a à b (points (x, y)), ou None."""
        if not (self.libre(*a, deg, voie) and self.libre(*b, deg, voie)):
            return None
        x0, y0 = min(a[0], b[0]) - marge, min(a[1], b[1]) - marge
        nx, ny = int((abs(a[0] - b[0]) + 2 * marge) / PAS) + 1, int((abs(a[1] - b[1]) + 2 * marge) / PAS) + 1
        cel = lambda p: (int(round((p[0] - x0) / PAS)), int(round((p[1] - y0) / PAS)))
        pt = lambda c: (x0 + c[0] * PAS, y0 + c[1] * PAS)
        ca, cb = cel(a), cel(b)
        h = lambda c: math.hypot(c[0] - cb[0], c[1] - cb[1])
        ouvert = [(h(ca), 0.0, ca)]
        g = {ca: 0.0}
        pere = {ca: None}
        n = 0
        while ouvert:
            _, gc, c = heapq.heappop(ouvert)
            if c == cb:
                break
            if gc > g.get(c, 1e18) + 1e-9:
                continue
            n += 1
            if n > maxi:
                return None
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    if not dx and not dy:
                        continue
                    d = (c[0] + dx, c[1] + dy)
                    if not (0 <= d[0] < nx and 0 <= d[1] < ny):
                        continue
                    if d != cb and not self.libre(*pt(d), deg, voie):
                        continue
                    gd = gc + math.hypot(dx, dy)
                    if gd < g.get(d, 1e18) - 1e-9:
                        g[d] = gd
                        pere[d] = c
                        heapq.heappush(ouvert, (gd + h(d), gd, d))
        if cb not in pere:
            return None
        ch = []
        c = cb
        while c is not None:
            ch.append(pt(c))
            c = pere[c]
        ch.reverse()
        ch[0], ch[-1] = tuple(a), tuple(b)
        # corde : on saute les points tant que la vue est libre, puis on arrondit les angles et on revérifie
        res = [ch[0]]
        i = 0
        while i < len(ch) - 1:
            j = len(ch) - 1
            while j > i + 1 and not self.vue(ch[i], ch[j], deg, voie):
                j -= 1
            res.append(ch[j])
            i = j
        return self.arrondi(res, deg, voie)

    def arrondi(self, pts, deg=DEG, voie=True, rayon=0.7):
        out = [pts[0]]
        for i in range(1, len(pts) - 1):
            p, a, b = pts[i], pts[i - 1], pts[i + 1]
            l1, l2 = math.dist(p, a), math.dist(p, b)
            r1, r2 = min(rayon, 0.45 * l1), min(rayon, 0.45 * l2)
            q1 = (p[0] + (a[0] - p[0]) * r1 / l1, p[1] + (a[1] - p[1]) * r1 / l1)
            q2 = (p[0] + (b[0] - p[0]) * r2 / l2, p[1] + (b[1] - p[1]) * r2 / l2)
            arc = [((1 - t) ** 2 * q1[0] + 2 * (1 - t) * t * p[0] + t * t * q2[0], (1 - t) ** 2 * q1[1] + 2 * (1 - t) * t * p[1] + t * t * q2[1]) for t in (0, .25, .5, .75, 1)]
            if all(self.vue(u, v, deg, voie) for u, v in zip([out[-1]] + arc, arc)):
                out += arc
            else:
                out.append(p)
        out.append(pts[-1])
        return dense(out, 0.25)

    def en3d(self, pts):
        return [(x, y, self.z(x, y)) for x, y in pts]


def dense(pts, pas):
    out = []
    for a, b in zip(pts, pts[1:]):
        k = max(1, int(math.ceil(math.dist(a[:2], b[:2]) / pas)))
        out += [tuple(a[q] + (b[q] - a[q]) * j / k for q in range(len(a))) for j in range(k)]
    out.append(pts[-1])
    return [p for i, p in enumerate(out) if i == 0 or math.dist(p[:2], out[i - 1][:2]) > 1e-4]


def cumul(pts):
    s = [0.0]
    for a, b in zip(pts, pts[1:]):
        s.append(s[-1] + math.dist(a[:2], b[:2]))
    return s


def au(pts, s_, d, ferme=False):
    """Point et direction à l'abscisse d (bornée, ou modulo la longueur si ferme)."""
    L = s_[-1]
    if ferme:
        d %= L
    d = max(0.0, min(L, d))
    lo, hi = 0, len(s_) - 1
    while hi - lo > 1:
        m = (lo + hi) // 2
        if s_[m] <= d:
            lo = m
        else:
            hi = m
    a, b = pts[lo], pts[hi]
    t = (d - s_[lo]) / max(s_[hi] - s_[lo], 1e-9)
    p = tuple(a[q] + (b[q] - a[q]) * t for q in range(len(a)))
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy) or 1.0
    return p, (dx / n, dy / n)


# ------------------------------------------------------------------ contrôles (repris par la garde finale de foule.py)
def _faute(obs, x, y, z, deg, nom, quoi, exclure=None):
    d, ob = obs.plus_proche(x, y, z, exclure)
    if ob is not None and d < deg:
        return {"x": round(x, 2), "y": round(y, 2), "distance_m": round(d, 2), "objet": ob.nom, "id": ob.ident, "partie": quoi, "acteur": nom}
    return None


def controle(obs, m):
    """Contacts restants d'un métier planifié (liste vide attendue)."""
    f = []
    nom = m["acteur"]
    haut = lambda z0: (lambda ob: ob.z1 < z0 + 1.0)            # objets plus bas que le plateau (tables, chaises) : il passe au-dessus

    def ajoute(r):
        if r:
            f.append(r)
    if m["genre"] == "serveur":
        for t in m["_tables"]:
            ch = t["chemin"]
            s_ = cumul(ch)
            d = 0.0
            while d <= s_[-1] + 1e-6:
                (x, y, z), (ux, uy) = au(ch, s_, d)
                ajoute(_faute(obs, x, y, z, DEG, nom, "corps"))
                px, py = x + ux * 0.30 - uy * 0.25, y + uy * 0.30 + ux * 0.25          # plateau : devant, à gauche
                ajoute(_faute(obs, px, py, z, 0.05 + 0.18, nom, "plateau", haut(z)))
                d += 0.2
    elif m["genre"] == "livreur":
        # le trajet est celui de l'essieu ; le corps marche sur la même trace (jusqu'à 0,47 m de la porte : diable redressé devant lui)
        ch = m["_chemin"]
        s_ = cumul(ch)
        L = s_[-1]
        d = 0.0
        while d <= L - 0.47 + 1e-6:
            (x, y, z), _u = au(ch, s_, d)
            ajoute(_faute(obs, x, y, z, DEG, nom, "corps"))
            d += 0.2
        d = DIABLE_AVANT                                                         # aller : diable poussé (essieu sur la trace, corps 1,26 m derrière)
        while d <= L + 1e-6:
            (x, y, z), _u = au(ch, s_, d)
            (bx, by, _bz), _v = au(ch, s_, d - DIABLE_AVANT)
            ux, uy = x - bx, y - by
            n = math.hypot(ux, uy) or 1.0
            ux, uy = ux / n, uy / n
            for av, lat, dg in ((0.0, -0.3, 0.12), (0.0, 0.3, 0.12), (0.2, 0.0, 0.12), (-0.55, 0.0, 0.15)):
                ajoute(_faute(obs, x + ux * av - uy * lat, y + uy * av + ux * lat, z, dg, nom, "diable poussé"))
            d += 0.2
        # retour : le corps part à 1,19 m de la porte et marche jusqu'au départ, le diable suit la main (0,30 m derrière le corps, essieu à 0,93 m)
        (ax, ay, _z), _u = au(ch, s_, L)
        d = L - 1.19
        while d >= 0.0:
            (x, y, z), _u = au(ch, s_, d)
            (px, py, _pz), _v = au(ch, s_, d - 0.1)
            ux, uy = px - x, py - y
            n = math.hypot(ux, uy) or 1.0
            ux, uy = ux / n, uy / n
            gx, gy = x - ux * MAIN_DOS, y - uy * MAIN_DOS
            vx, vy = ax - gx, ay - gy
            n = math.hypot(vx, vy) or 1.0
            ax, ay = gx + vx / n * DIABLE_TIRE, gy + vy / n * DIABLE_TIRE
            for lat in (-0.3, 0.3):
                ajoute(_faute(obs, ax - vy / n * lat, ay + vx / n * lat, z, 0.12, nom, "diable tiré"))
            d -= 0.1
    elif m["genre"] == "balayeur":
        ch = m["_boucle"]
        s_ = cumul(ch)
        d = 0.0
        while d < s_[-1]:
            (x, y, z), (ux, uy) = au(ch, s_, d, True)
            ajoute(_faute(obs, x, y, z, DEG, nom, "corps"))
            (cx, cy, _), _u = au(ch, s_, d + CHARIOT_AVANT, True)
            ajoute(_faute(obs, cx, cy, z, 0.42, nom, "chariot"))
            (bx, by, _), (vx, vy) = au(ch, s_, d + BROSSE_AVANT, True)
            for lat in (-0.3, 0.0, 0.3):
                ajoute(_faute(obs, bx - vy * lat, by + vx * lat, z, 0.06, nom, "balai"))
            d += 0.2
    # un seul exemple par objet
    vu, res = set(), []
    for r in f:
        if (r["id"], r["partie"]) not in vu:
            vu.add((r["id"], r["partie"]))
            res.append(r)
    return res


# ------------------------------------------------------------------ serveurs
def serveurs(pl, vie, tables_occupees, rng, compte, nb_max=24):
    """Terrasses (tables de café à moins de 4 m les unes des autres) dont au moins une table est occupée : une sur deux environ, les plus
    garnies d'abord, `nb_max` serveurs en tout (deux pour les grandes terrasses), entre la porte la plus proche et les tables occupées."""
    obs = pl.obs
    tables = [a for a in vie["activites"] if a["type"] == "table" and a.get("genre") == "cafe"]
    portes = [a for a in vie["activites"] if a["type"] == "porte"]
    grappes = []
    for t in tables:
        for g in grappes:
            if any(math.hypot(t["x"] - u["x"], t["y"] - u["y"]) < 4.0 for u in g):
                g.append(t)
                break
        else:
            grappes.append([t])
    occ = lambda t: any(math.hypot(t["x"] - x, t["y"] - y) < 1.3 for x, y in tables_occupees)
    res = []
    ordre = []
    for g in grappes:
        oc = [t for t in g if occ(t)]
        compte["terrasses"] += 1
        if oc:
            compte["terrasses_occupees"] += 1
            ordre.append((-len(oc), rng.random(), g, oc))
    ordre.sort(key=lambda o: o[:2])
    for _n, tirage, g, oc in ordre:
        if len(res) >= nb_max:
            break
        nb = 2 if len(oc) >= 8 else 1
        if tirage > (0.8 if nb == 2 else 0.5):
            continue
        cx, cy = sum(t["x"] for t in g) / len(g), sum(t["y"] for t in g) / len(g)
        cand = sorted(portes, key=lambda p: math.hypot(p["x"] - cx, p["y"] - cy))[:4]
        for k in range(nb):
            mes = oc[k::nb][:4]
            fait = None
            for p in cand:
                if math.hypot(p["x"] - cx, p["y"] - cy) > 12.0:
                    break
                D = (p["x"], p["y"])
                if not pl.libre(*D):
                    sx, sy = p["seuil"]
                    nx, ny = (p["x"] - sx), (p["y"] - sy)
                    n = math.hypot(nx, ny) or 1.0
                    D = next(((p["x"] + nx / n * e, p["y"] + ny / n * e) for e in (0.1, 0.2, 0.3, 0.4) if pl.libre(p["x"] + nx / n * e, p["y"] + ny / n * e)), None)
                    if D is None:
                        continue
                ts = []
                for t in mes:
                    tz = pl.z(t["x"], t["y"])
                    d0, ob_t = obs.plus_proche(t["x"], t["y"], tz, lambda ob: not ob.nom.startswith(("gueridon", "table")))
                    haut_t = (ob_t.z1 if ob_t is not None and d0 < 0.3 else tz + 0.74)
                    ct = ob_t.centre() if ob_t is not None and d0 < 0.3 else (t["x"], t["y"])
                    best = None
                    for r in (0.75, 0.85, 0.95):
                        for i in range(24):
                            an = 2 * math.pi * i / 24
                            sx_, sy_ = ct[0] + r * math.cos(an), ct[1] + r * math.sin(an)
                            if not pl.libre(sx_, sy_):
                                continue
                            # plateau à gauche quand il fait face à la table : loin des têtes des clients assis
                            fx, fy = (ct[0] - sx_) / r, (ct[1] - sy_) / r
                            px, py = sx_ + fx * 0.30 - fy * 0.25, sy_ + fy * 0.30 + fx * 0.25
                            if any(math.hypot(px - x, py - y) < 0.5 for x, y in tables_occupees):
                                continue
                            dd = math.dist((sx_, sy_), D)
                            if best is None or dd < best[0]:
                                best = (dd, (sx_, sy_))
                        if best:
                            break
                    if not best:
                        continue
                    S = best[1]
                    ch = pl.astar(D, S)
                    if not ch or cumul(ch)[-1] > 30.0:
                        continue
                    ch3 = pl.en3d(ch)
                    fx, fy = ct[0] - S[0], ct[1] - S[1]
                    n = math.hypot(fx, fy)
                    vx, vy = ct[0] - fx / n * 0.12 + fy / n * rng.uniform(-.08, .08), ct[1] - fy / n * 0.12 - fx / n * rng.uniform(-.08, .08)
                    t_ = {"chemin": ch3, "table": (ct[0], ct[1], haut_t), "verre": (vx, vy, haut_t), "lacet": (fx, fy)}
                    if controle(obs, {"genre": "serveur", "acteur": "?", "_tables": [t_]}):
                        continue                                           # le plateau frôle un objet haut en chemin
                    ts.append(t_)
                if ts:
                    sx, sy = p["seuil"]
                    fait = {"genre": "serveur", "porte": pl.en3d([D])[0], "vers_porte": (sx - D[0], sy - D[1]), "_tables": ts}
                    break
            if fait:
                res.append(fait)
    return res


# ------------------------------------------------------------------ livreurs
def livreurs(pl, vie, rng, nb=6):
    """Boutiques (porte avec une vitrine à moins de 5 m) près d'une camionnette ou d'une voiture garée (une camionnette d'abord) : le livreur
    charge son diable debout contre le flanc du véhicule, le bascule, le pousse jusqu'à la porte, l'y redresse et vide la pile, se retourne et le
    ramène en le tirant. Le trajet est celui de l'essieu du diable (le corps suit à 1,26 m derrière sur la même trace à l'aller ; il marche devant
    au retour, le diable suit la main comme une remorque)."""
    portes = [a for a in vie["activites"] if a["type"] == "porte"]
    vitr = [a for a in vie["activites"] if a["type"] == "regarder" and a.get("objet") == "vitrine"]
    garees = [s for s in vie["stationnement"] if s.get("occupe")]
    rangs = {"car_van": 0, "car_pickup": 1, "car_suv": 2}
    cand = []
    for p in portes:
        if not any(math.hypot(v["x"] - p["x"], v["y"] - p["y"]) < 5.0 for v in vitr):
            continue
        for s in garees:
            d = math.hypot(s["x"] - p["x"], s["y"] - p["y"])
            if 4.0 < d < 14.0:
                cand.append((rangs.get(s.get("vehicule"), 3), rng.random(), p, s))
    cand.sort(key=lambda c: (c[0], c[1]))
    res, pris = [], []
    for _r, _h, p, s in cand:
        if len(res) >= nb:
            break
        if any(math.hypot(p["x"] - q[0], p["y"] - q[1]) < 60.0 for q in pris):
            continue
        sx, sy = p["seuil"]
        nx, ny = p["x"] - sx, p["y"] - sy
        n = math.hypot(nx, ny) or 1.0
        nx, ny = nx / n, ny / n                                         # normale sortante de la façade
        Dd = (p["x"] + nx * 0.13, p["y"] + ny * 0.13)                  # l'essieu devant la porte
        Dq = (p["x"] + nx * 1.0, p["y"] + ny * 1.0)
        if not (pl.libre(*Dq, DEG + 0.02) and pl.libre(p["x"] + nx * 0.6, p["y"] + ny * 0.6)):
            continue
        c = math.radians(s["cap"])
        tx, ty = math.cos(c), math.sin(c)                               # sens de la place
        ok = None
        for cote in (1, -1):
            ox, oy = -ty * cote, tx * cote
            V = (s["x"] + ox * (s["largeur"] / 2 + 0.55), s["y"] + oy * (s["largeur"] / 2 + 0.55))      # l'essieu au chargement
            if not (pl.permis(*V) and pl.libre(*V, 0.32)):
                continue
            for sg in (1, -1):
                L0 = (V[0] - tx * sg * DIABLE_AVANT, V[1] - ty * sg * DIABLE_AVANT)                       # le corps au départ
                Lq = (V[0] + tx * sg * 1.5, V[1] + ty * sg * 1.5)
                if not (pl.vue(L0, Lq, DEG + 0.02) and pl.vue(Dq, Dd, 0.32, False)):
                    continue
                ch = pl.astar(Lq, Dq, DEG + 0.02, maxi=120000)
                if not ch or cumul(ch)[-1] > 40.0:
                    continue
                ch = dense([L0, V, Lq] + ch[1:] + [Dd], 0.25)
                ok = {"genre": "livreur", "_chemin": pl.en3d(ch), "porte": pl.en3d([(p["x"], p["y"])])[0], "seuil": pl.en3d([(sx, sy)])[0],
                      "chargement": pl.en3d([(s["x"] + ox * s["largeur"] / 2, s["y"] + oy * s["largeur"] / 2)])[0], "vehicule": s.get("vehicule"),
                      "normale": (nx, ny)}
                if controle(pl.obs, {**ok, "acteur": "?"}):
                    ok = None
                    continue
                break
            if ok:
                break
        if ok:
            res.append(ok)
            pris.append((p["x"], p["y"]))
    return res


# ------------------------------------------------------------------ balayeurs
def balayeurs(pl, vie, nb=2, pres=(-64.0, -5.2)):
    """Boucle du caniveau d'un pâté de la rue Bourbon (fermée aux voitures) : le long d'un bord de la chaussée, traversée au bout du pâté, retour
    le long de l'autre bord. Les pâtés les plus proches de `pres` dont toute la boucle est libre ; à défaut (un seul figurant suffit à barrer
    un pâté entier), la plus longue partie libre d'un pâté, de 24 m au moins."""
    net = pl.net
    ar = [e for e in net.E if e.get("rue") == "Bourbon St" and e["type"] == "rue_pietonne"]
    if not ar:
        return []
    larg = ar[0]["largeur"]
    # axe : les nœuds de la rue piétonne (sans ceux qui la relient aux trottoirs)
    pts = sorted({(net.N[e[k]][0], net.N[e[k]][1]) for e in ar for k in ("a", "b")})
    ymed = sorted(p[1] for p in pts)[len(pts) // 2]
    pts = [p for p in pts if abs(p[1] - ymed) < 1.5]
    yax = lambda x: min(pts, key=lambda p: abs(p[0] - x))[1]
    # bouts des pâtés : les rues qui coupent Bourbon (voies des voitures nord-sud qui passent par son axe)
    bouts = sorted({round(w["pts"][0][0], 1) for w in vie["voies"]["voies"] if abs(w["pts"][-1][0] - w["pts"][0][0]) < 3.0
                    and min(w["pts"][0][1], w["pts"][-1][1]) < ymed < max(w["pts"][0][1], w["pts"][-1][1])})
    bouts = [x for i, x in enumerate(bouts) if i == 0 or x - bouts[i - 1] > 30.0]
    pates = [(a, b) for a, b in zip(bouts, bouts[1:]) if b - a > 40.0]
    pates.sort(key=lambda ab: abs((ab[0] + ab[1]) / 2 - pres[0]))
    res = []
    e = larg / 2 - 0.45

    def essaie(x0, x1):
        """Boucle fermée (sens trigonométrique) entre x0 et x1 : bord sud vers l'est, demi-cercle de rayon e en travers de la chaussée, bord nord
        vers l'ouest, demi-cercle de retour. None si elle n'est pas libre."""
        y0 = yax((x0 + x1) / 2)
        boucle = [(x0, y0 - e), (x1, y0 - e)] + [(x1 + e * math.cos(-math.pi / 2 + math.pi * t / 12), y0 + e * math.sin(-math.pi / 2 + math.pi * t / 12)) for t in range(1, 12)] + \
                 [(x1, y0 + e), (x0, y0 + e)] + [(x0 + e * math.cos(math.pi / 2 + math.pi * t / 12), y0 + e * math.sin(math.pi / 2 + math.pi * t / 12)) for t in range(1, 12)]
        boucle = dense(boucle + [boucle[0]], 0.25)[:-1]
        if any(pl.pres_fige(x, y, 1.2) for x, y in boucle[::4]):
            return None
        b3 = [(x, y, 0.0) for x, y in boucle]
        return None if controle(pl.obs, {"genre": "balayeur", "_boucle": b3, "acteur": "?"}) else b3

    for a, b in pates:                                            # pâtés entiers
        if len(res) >= nb:
            return res
        for retrait in (9.0, 12.0, 15.0, 18.0):
            b3 = essaie(a + retrait, b - retrait)
            if b3:
                res.append({"genre": "balayeur", "_boucle": b3, "pate": (a, b)})
                break
    pris = {m["pate"] for m in res}
    for a, b in pates:                                            # à défaut : une partie de pâté, la plus longue d'abord
        if len(res) >= nb:
            break
        if (a, b) in pris:
            continue
        fen = [(x0, x0 + long_) for long_ in range(int(b - a - 18.0), 23, -4) for x0 in [a + 9.0 + 2.0 * i for i in range(int((b - a - 18.0 - long_) / 2.0) + 1)]]
        b3 = next((q for q in (essaie(*f) for f in fen) if q), None)
        if b3:
            res.append({"genre": "balayeur", "_boucle": b3, "pate": (a, b)})
    return res


def balayeurs_trottoir(pl, vie, nb=1, pres=(20.0, -223.4), exclus=("Bourbon St",), long_=10.0):
    """(Lot 3) Balayeur d'un trottoir d'une autre rue que Bourbon : boucle étroite sur le trottoir (deux lignes à 0,45 m de part et d'autre de
    son axe, demi-tours aux bouts), longue de `long_` m, à 5 m au moins des carrefours. Les fenêtres les plus proches de `pres` d'abord (par
    défaut : rue de Chartres, côté du square Jackson) ; il faut que toute la boucle soit libre (corps, chariot, brosse ; voie piétonne ;
    aucun figurant debout à moins de 1,2 m). Même balayage composé que celui de Bourbon (VCMetiers.cpp), aucun clip."""
    net = pl.net
    fen = []
    for e in net.E:
        if e["type"] != "trottoir" or e.get("rue") in exclus or e.get("largeur", 0) < 2.4:
            continue
        a, b = net.N[e["a"]], net.N[e["b"]]
        L = math.dist(a[:2], b[:2])
        if L < long_ + 10.0:
            continue
        ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        s = 5.0
        while s + long_ <= L - 5.0 + 1e-6:
            cx, cy = a[0] + ux * (s + long_ / 2), a[1] + uy * (s + long_ / 2)
            fen.append((math.hypot(cx - pres[0], cy - pres[1]), e.get("rue"), (a[0] + ux * s, a[1] + uy * s), (ux, uy), min(0.45, e["largeur"] / 2 - 0.8)))
            s += 2.0
    fen.sort(key=lambda f: f[0])
    res = []
    for _d, rue, (x0, y0), (ux, uy), e in fen[:400]:
        if len(res) >= nb:
            break
        nx, ny = -uy, ux
        x1, y1 = x0 + ux * long_, y0 + uy * long_
        # boucle fermée : ligne de droite (-n) vers l'avant, demi-cercle, ligne de gauche (+n) vers l'arrière, demi-cercle
        a0 = math.atan2(-ny, -nx)
        boucle = [(x0 - nx * e, y0 - ny * e), (x1 - nx * e, y1 - ny * e)]
        boucle += [(x1 + e * math.cos(a0 + math.pi * t / 12), y1 + e * math.sin(a0 + math.pi * t / 12)) for t in range(1, 12)]
        boucle += [(x1 + nx * e, y1 + ny * e), (x0 + nx * e, y0 + ny * e)]
        boucle += [(x0 + e * math.cos(a0 + math.pi + math.pi * t / 12), y0 + e * math.sin(a0 + math.pi + math.pi * t / 12)) for t in range(1, 12)]
        # sens : le demi-cercle doit aller de la ligne -n à la ligne +n en passant par l'avant (sinon il croiserait la boucle)
        if math.dist(boucle[2], (x1 + ux * e, y1 + uy * e)) > math.dist(boucle[2], (x1 - ux * e, y1 - uy * e)):
            continue
        boucle = dense(boucle + [boucle[0]], 0.25)[:-1]
        if not all(pl.libre(x, y, DEG) for x, y in boucle[::2]) or any(pl.pres_fige(x, y, 1.2) for x, y in boucle[::4]):
            continue
        b3 = pl.en3d(boucle)
        m = {"genre": "balayeur", "_boucle": b3, "acteur": "?"}
        if not controle(pl.obs, m):
            res.append({"genre": "balayeur", "_boucle": b3, "rue": rue})
    return res


def planifie(vie, net, obs, permis, figes, tables_occupees, interdit, rng):
    """Tous les métiers : liste de dictionnaires (mètres, repère de city.json ; les clés `_...` sont les trajets) et un bilan.
    Balayeurs : un dans le caniveau de Bourbon, et (lot 3) un sur un trottoir d'une autre rue (VC_BALAYEUR2=0 : Bourbon seul, comme M7)."""
    import os
    pl = Plan(obs, net, permis, figes, interdit)
    compte = {"terrasses": 0, "terrasses_occupees": 0}
    if os.environ.get("VC_BALAYEUR2") == "0":
        bal = balayeurs(pl, vie)
    else:
        bal = balayeurs(pl, vie, nb=1) + balayeurs_trottoir(pl, vie)
    ms = serveurs(pl, vie, tables_occupees, rng, compte) + livreurs(pl, vie, rng) + bal
    return ms, compte


def vers_ue(m):
    """Données de jeu d'un métier (centimètres et lacets d'Unreal) pour Data/metiers.json."""
    r = {k: v for k, v in m.items() if not k.startswith("_") and k not in ("porte", "seuil", "chargement", "vers_porte", "normale")}
    if m["genre"] == "serveur":
        r["porte"] = ue(m["porte"])
        r["lacet_porte"] = lacet_ue(*m["vers_porte"])
        r["tables"] = [{"chemin": [ue(p) for p in t["chemin"]], "marges": [[round(100 * g, 1), round(100 * d, 1)] for g, d in t["marges"]],
                        "table": ue(t["table"]), "verre": ue(t["verre"]), "lacet": lacet_ue(*t["lacet"])} for t in m["_tables"]]
    elif m["genre"] == "livreur":
        r["chemin"] = [ue(p) for p in m["_chemin"]]
        r["porte"], r["seuil"], r["chargement"] = ue(m["porte"]), ue(m["seuil"]), ue(m["chargement"])
        r["lacet_porte"] = lacet_ue(-m["normale"][0], -m["normale"][1])
    else:
        r["boucle"] = [ue(p) for p in m["_boucle"]]
    return r


def marges_serveurs(obs, permis, ms):
    """Place libre latérale (m) le long des trajets des serveurs : l'écart devant le joueur (VCMetiers.cpp) ne sort jamais de la place libre."""
    for m in ms:
        if m["genre"] == "serveur":
            for t in m["_tables"]:
                t["marges"] = obstacles.marges(obs, t["chemin"], DEG + 0.05, permis, ferme=False, emax=1.0)
