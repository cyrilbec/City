"""Objets solides de la ville, vus d'en haut, pour vérifier et corriger les trajets des passants (chantier M4).

Python pur (pas d'`unreal`) : lu par `foule.py` (étape `placer`) et par `tools/verif_trajets_obstacles.py` (hors Unreal).

Ce qui est solide, comme dans Unreal :
  - les copies des modules que `collisions.py` rend solides (`FAMILLES` : tables, chaises, étals, bacs, bornes, poubelles, vélos,
    voitures garées, calèches et mules à l'arrêt, métiers figés, haies, parasols, palmiers, bananiers, poteaux) et ceux qui gardent
    leur collision complexe dans `importer.py` (`AVEC_COLLISION` : poteaux et colonnes des galeries, bornes, bouches d'incendie,
    lanternes, arbres, bancs, grilles, garde-corps), d'après `instances.bin` (position, lacet, échelle) et la boîte de chaque module
    dans `manifest.json` ;
  - les murs des bâtiments (volumes au sol de `city.json`).
Formes : rectangle orienté (la boîte du module), disque (troncs, pieds de parasol, poteaux dont la boîte comprend une traverse ou un
panneau en hauteur), polygone (bâtiments). Un objet compte s'il occupe la tranche de hauteur du corps (de 0,10 à 1,90 m au-dessus du
point de marche) : un garde-corps de balcon ou une lampe d'applique n'est pas un obstacle.

Repère de `city.json` (mètres, x est, y nord). Distances signées : négatives à l'intérieur.
"""
import json
import math
import re
import struct
from array import array
from pathlib import Path

ICI = Path(__file__).resolve().parent
RAYON_CORPS = 0.30            # m : demi-largeur d'un passant (épaules)
MARGE = 0.10                  # m : jeu entre le corps et l'objet
DEGAGEMENT = RAYON_CORPS + MARGE
CASE = 2.0                    # m : grille d'accès
H_BAS, H_HAUT = 0.10, 1.90    # m : tranche du corps au-dessus du point de marche

# troncs (disque au pied du module, rayon en m multiplié par l'échelle) : la boîte de ces modules est celle du feuillage
TRONCS = [(re.compile(r"^oak$"), 0.45), (re.compile(r"^tree_small$"), 0.12), (re.compile(r"^tree\d"), 0.25),
          (re.compile(r"^(poteau_bois|poteau_tr\d)$"), 0.18), (re.compile(r"^stop_sign$"), 0.05)]


def _famille_collisions():
    """`collisions.famille` (lu sans Unreal) et le motif `AVEC_COLLISION` de `importer.py` (relu dans le texte : importer.py s'exécute à l'import)."""
    import sys
    sys.path.insert(0, str(ICI))
    import collisions
    texte = (ICI / "importer.py").read_text(encoding="utf-8")
    m = re.search(r'^AVEC_COLLISION = re\.compile\(r"([^"]+)"\)', texte, re.M)
    avec = re.compile(m.group(1)) if m else re.compile(r"^$")
    return collisions.famille, avec


def lit_instances(chemin, noms):
    """{module: liste de copies (16 flottants : x, y, z, rot_x, rot_y, rot_z, scl_x, scl_y, scl_z, ...)} pour les modules `noms`."""
    res = {}
    with open(chemin, "rb") as f:
        f.read(8)
        (n,) = struct.unpack("<I", f.read(4))
        head = json.loads(f.read(n).decode("utf-8"))
        d0 = f.tell()
        for m in head["modules"]:
            if m["nom"] in noms:
                f.seek(d0 + m["decalage_octets"])
                a = array("f")
                a.frombytes(f.read(m["nombre"] * 64))
                res[m["nom"]] = [a[i * 16:(i + 1) * 16] for i in range(m["nombre"])]
    return res


def _dans_poly(x, y, pts):
    dedans = False
    n = len(pts)
    for i in range(n):
        (x1, y1), (x2, y2) = pts[i], pts[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            dedans = not dedans
    return dedans


def _dist_seg(x, y, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay
    L2 = vx * vx + vy * vy or 1e-12
    t = max(0.0, min(1.0, ((x - ax) * vx + (y - ay) * vy) / L2))
    return math.hypot(x - ax - t * vx, y - ay - t * vy)


class Obstacle:
    """genre : "rect" (cx, cy, ux, uy, hx, hy), "disque" (cx, cy, r), "poly" (points) ; z0, z1 : tranche de hauteur (monde)."""
    __slots__ = ("genre", "nom", "g", "z0", "z1", "boite", "ident")

    def __init__(self, genre, nom, g, z0, z1, boite, ident):
        self.genre, self.nom, self.g, self.z0, self.z1, self.boite, self.ident = genre, nom, g, z0, z1, boite, ident

    def distance(self, x, y):
        g = self.g
        if self.genre == "disque":
            return math.hypot(x - g[0], y - g[1]) - g[2]
        if self.genre == "rect":
            cx, cy, ux, uy, hx, hy = g
            dx, dy = x - cx, y - cy
            lx, ly = abs(dx * ux + dy * uy), abs(-dx * uy + dy * ux)
            ex, ey = lx - hx, ly - hy
            if ex <= 0 and ey <= 0:
                return max(ex, ey)
            return math.hypot(max(ex, 0.0), max(ey, 0.0))
        pts = g
        d = min(_dist_seg(x, y, *pts[i], *pts[(i + 1) % len(pts)]) for i in range(len(pts)))
        return -d if _dans_poly(x, y, pts) else d

    def centre(self):
        g = self.g
        if self.genre in ("disque", "rect"):
            return g[0], g[1]
        b = self.boite
        return (b[0] + b[2]) / 2, (b[1] + b[3]) / 2

    def decrit(self):
        x, y = self.centre()
        return {"objet": self.nom, "id": self.ident, "x": round(x, 2), "y": round(y, 2)}


class Obstacles:
    """Tous les objets solides au sol, rangés dans une grille de CASE m."""

    def __init__(self, export, city=None, avec_batiments=True):
        export = Path(export)
        man = json.loads((export / "manifest.json").read_text(encoding="utf-8"))["modules"]
        famille, avec = _famille_collisions()
        solides = {}
        for nom, m in man.items():
            fam = famille(nom)
            if fam or avec.match(nom):
                solides[nom] = (fam[1] if fam else "complexe", m["boite"])
        self.liste = []
        self.grille = {}
        self.compte = {}
        copies = lit_instances(export / "instances.bin", set(solides))
        for nom, cps in copies.items():
            forme, boite = solides[nom]
            (x0, y0, z0), (x1, y1, z1) = boite
            tronc = next((r for m, r in TRONCS if m.match(nom)), None)
            for i, c in enumerate(cps):
                px, py, pz, rz, sx, sy, sz = c[0], c[1], c[2], c[5], c[6], c[7], c[8]
                zb, zh = pz + min(z0 * sz, z1 * sz), pz + max(z0 * sz, z1 * sz)
                co, si = math.cos(rz), math.sin(rz)
                if tronc is not None:
                    ob = Obstacle("disque", nom, (px, py, tronc * max(abs(sx), abs(sy))), zb, zh, None, f"{nom}#{i}")
                elif isinstance(forme, tuple):              # capsule de collisions.py : (genre, cx, cy, rayon, hauteur), repère du module
                    _t, cx, cy, r, h = forme
                    wx, wy = px + co * cx * sx - si * cy * sy, py + si * cx * sx + co * cy * sy
                    ob = Obstacle("disque", nom, (wx, wy, r * max(abs(sx), abs(sy))), pz, pz + h * abs(sz), None, f"{nom}#{i}")
                else:
                    mx, my = (x0 + x1) / 2 * sx, (y0 + y1) / 2 * sy
                    hx, hy = abs(x1 - x0) / 2 * abs(sx), abs(y1 - y0) / 2 * abs(sy)
                    ob = Obstacle("rect", nom, (px + co * mx - si * my, py + si * mx + co * my, co, si, hx, hy), zb, zh, None, f"{nom}#{i}")
                self._range(ob)
        if avec_batiments and city is not None:
            c = json.loads(Path(city).read_text(encoding="utf-8")) if not isinstance(city, dict) else city
            for b in c.get("buildings", []):
                for k, v in enumerate(b.get("volumes", [])):
                    if v.get("z", 0.0) > 0.5:
                        continue
                    pts = [tuple(p[:2]) for p in v["poly"]["pts"]]
                    self._range(Obstacle("poly", "batiment", pts, v.get("z", 0.0) - 1.0, v.get("z", 0.0) + v.get("height", 10.0), None, f"batiment {b['id']}/{k}"))

    def _range(self, ob):
        if ob.genre == "disque":
            x, y, r = ob.g
            b = (x - r, y - r, x + r, y + r)
        elif ob.genre == "rect":
            cx, cy, ux, uy, hx, hy = ob.g
            ex, ey = abs(ux) * hx + abs(uy) * hy, abs(uy) * hx + abs(ux) * hy
            b = (cx - ex, cy - ey, cx + ex, cy + ey)
        else:
            xs, ys = [p[0] for p in ob.g], [p[1] for p in ob.g]
            b = (min(xs), min(ys), max(xs), max(ys))
        ob.boite = b
        self.liste.append(ob)
        self.compte[ob.nom] = self.compte.get(ob.nom, 0) + 1
        m = 1.0                                       # on range avec une marge : une requête jusqu'à 1 m de dégagement ne lit qu'une case
        for i in range(int(math.floor((b[0] - m) / CASE)), int(math.floor((b[2] + m) / CASE)) + 1):
            for j in range(int(math.floor((b[1] - m) / CASE)), int(math.floor((b[3] + m) / CASE)) + 1):
                self.grille.setdefault((i, j), []).append(ob)

    def pres(self, x, y):
        return self.grille.get((int(math.floor(x / CASE)), int(math.floor(y / CASE))), ())

    def plus_proche(self, x, y, z=None, exclure=None):
        """(distance signée, obstacle) le plus proche de (x, y) parmi ceux de la case (portée d'environ 1 m), ou (inf, None)."""
        best, ob_b = math.inf, None
        for ob in self.pres(x, y):
            if z is not None and (ob.z0 > z + H_HAUT or ob.z1 < z + H_BAS):
                continue
            if exclure and exclure(ob):
                continue
            d = ob.distance(x, y)
            if d < best:
                best, ob_b = d, ob
        return best, ob_b

    def libre(self, x, y, z=None, degagement=DEGAGEMENT, exclure=None):
        return self.plus_proche(x, y, z, exclure)[0] >= degagement


# ------------------------------------------------------------------ trajets (lignes brisées fermées de points (x, y, z))

def echantillons(route, pas=0.2, ferme=True, cote=0.0):
    """Points tous les `pas` m le long de la ligne, décalés de `cote` m à droite de chaque segment (place d'un membre de groupe, comme le
    Tick de BP_Passant) : (x, y, z, indice du segment, abscisse)."""
    n = len(route)
    s0 = 0.0
    for i in range(n if ferme else n - 1):
        a, b = route[i], route[(i + 1) % n]
        lg = math.dist(a[:2], b[:2])
        nx, ny = ((b[1] - a[1]) / lg, -(b[0] - a[0]) / lg) if lg > 1e-9 else (0.0, 0.0)
        za, zb = (a[2] if len(a) > 2 else 0.0), (b[2] if len(b) > 2 else 0.0)
        k = max(1, int(math.ceil(lg / pas)))
        for j in range(k):
            t = j / k
            yield (a[0] + (b[0] - a[0]) * t + nx * cote, a[1] + (b[1] - a[1]) * t + ny * cote, za + (zb - za) * t, i, s0 + lg * t)
        s0 += lg


def fautes(obs, route, degagement=DEGAGEMENT, pas=0.2, ferme=True, cote=0.0, exclure=None):
    """Objets que le corps touche le long du trajet : [(x, y, distance, obstacle)], un par objet (son pire point)."""
    pires = {}
    for x, y, z, _i, _s in echantillons(route, pas, ferme, cote):
        d, ob = obs.plus_proche(x, y, z, exclure)
        if ob is not None and d < degagement:
            k = ob.ident
            if k not in pires or d < pires[k][2]:
                pires[k] = (x, y, d, ob)
    return list(pires.values())


def densifie(route, pas=0.5, ferme=True):
    """Ligne rééchantillonnée tous les `pas` m environ (les sommets d'origine sont gardés)."""
    out = []
    n = len(route)
    for i in range(n if ferme else n - 1):
        a, b = route[i], route[(i + 1) % n]
        lg = math.dist(a[:2], b[:2])
        k = max(1, int(round(lg / pas)))
        for j in range(k):
            t = j / k
            out.append(tuple(a[q] + (b[q] - a[q]) * t for q in range(3)))
    if not ferme:
        out.append(route[-1])
    return out


def normales(pts, ferme=True):
    """Normale à droite du sens de marche en chaque point (moyenne des deux segments voisins)."""
    n = len(pts)
    res = []
    for i in range(n):
        a = pts[i - 1] if (ferme or i > 0) else pts[i]
        b = pts[(i + 1) % n] if (ferme or i < n - 1) else pts[i]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy) or 1.0
        res.append((dy / L, -dx / L))
    return res


def simplifie(pts, tol=0.04, ferme=True):
    """Retire les points alignés (écart < tol) : Douglas-Peucker sur la ligne ouverte (le premier point est gardé)."""
    if len(pts) < 4:
        return pts
    ligne = pts + [pts[0]] if ferme else pts
    garde = [False] * len(ligne)
    garde[0] = garde[-1] = True
    pile = [(0, len(ligne) - 1)]
    while pile:
        i, j = pile.pop()
        a, b = ligne[i], ligne[j]
        pire, k = -1.0, None
        for q in range(i + 1, j):
            d = _dist_seg(ligne[q][0], ligne[q][1], a[0], a[1], b[0], b[1])
            if d > pire:
                pire, k = d, q
        if k is not None and pire > tol:
            garde[k] = True
            pile += [(i, k), (k, j)]
    res = [p for p, g in zip(ligne, garde) if g]
    return res[:-1] if ferme else res


ECHEC = None                  # (motif, point) du dernier échec de corrige


SAUT = 3                      # corrige : variation latérale d'au plus SAUT x de par pas (0,15 m pour 0,2 m : biais franc permis, pénalisé)


def corrige(obs, route, degagement=DEGAGEMENT, permis=None, ferme=True, ecart_max=2.0, lignes=None, pas=0.2, de=0.05, marge=4.0):
    """Écarte latéralement un trajet là où il touche un objet ou sort de la voie. Le trajet est rééchantillonné tous les `pas` m ; autour de
    chaque passage fautif (fenêtre élargie de `marge` m de chaque côté, décalage nul aux deux bouts), le décalage latéral de chaque point
    est choisi par programmation dynamique parmi des écarts de `de` m (au plus `ecart_max`) : chaque point libre (tous les membres du
    groupe, `lignes`, sans objet à moins de `degagement` et sur la voie si `permis` est donné), une variation d'au plus SAUT x `de` par
    point (pénalisée au carré : le passant s'écarte en biais doux quand il le peut), le plus petit écart possible. Les points d'avant et d'après ne bougent pas.
    Rend (trajet corrigé, nombre de passages corrigés), (trajet, 0) s'il n'y avait rien à corriger, ou (None, 0) si c'est impossible."""
    lignes = lignes or (0.0,)
    pts = densifie(route, pas, ferme)
    n = len(pts)
    nrm = normales(pts, ferme)
    seg_n = []
    for i in range(n):
        if ferme or i < n - 1:
            a, b = pts[i], pts[(i + 1) % n]
        else:
            a, b = pts[i - 1], pts[i]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy) or 1.0
        seg_n.append((dy / L, -dx / L))
    memo = {}

    def libre(i, k):
        cle = (i, k)
        if cle not in memo:
            e = k * de
            x, y, z = pts[i]
            r = True
            for c in lignes:
                px, py = x + nrm[i][0] * e + seg_n[i][0] * c, y + nrm[i][1] * e + seg_n[i][1] * c
                if not obs.libre(px, py, z, degagement) or (permis and not permis(px, py)):
                    r = False
                    break
            memo[cle] = r
        return memo[cle]

    global ECHEC
    mauvais = [i for i in range(n) if not libre(i, 0)]
    if not mauvais:
        return route, 0
    if len(mauvais) == n:
        ECHEC = ("tout le trajet", pts[0])
        return None, 0
    # ligne fermée : on la fait commencer au milieu de la plus longue suite de points libres, pour qu'aucune fenêtre ne passe par le bout
    rot = 0
    if ferme:
        bons = [libre(i, 0) for i in range(n)]
        best, cur, fin = 0, 0, 0
        for i in range(2 * n):
            cur = cur + 1 if bons[i % n] else 0
            if cur > best:
                best, fin = min(cur, n), i
        rot = (fin - best // 2) % n
    idx = [(rot + i) % n for i in range(n)]            # ordre de parcours
    mv = sorted(q for q, i in enumerate(idx) if not libre(i, 0))
    m = int(round(marge / pas))
    fen = []
    for q in mv:
        a_, b_ = max(0, q - m), min(n - 1, q + m)
        if fen and a_ <= fen[-1][1]:
            fen[-1][1] = max(fen[-1][1], b_)
        else:
            fen.append([a_, b_])
    K = int(round(ecart_max / de))
    off = [0] * n
    for a_, b_ in fen:
        if not libre(idx[a_], 0) or not libre(idx[b_], 0):
            ECHEC = ("bout bloqué", pts[idx[a_]])
            return None, 0                             # (bout de la ligne ouverte bloqué)
        INF = float("inf")
        cout = {0: 0.0}
        prec = []
        for q in range(a_ + 1, b_ + 1):
            i = idx[q]
            nouv, d_ = {}, {}
            for k0, c0 in cout.items():
                for k in range(k0 - SAUT, k0 + SAUT + 1):
                    if abs(k) > K:
                        continue
                    c = c0 + abs(k) * de * pas + 0.004 * (k - k0) ** 2
                    if c < nouv.get(k, INF) and libre(i, k):
                        nouv[k], d_[k] = c, k0
            if not nouv:
                ECHEC = ("passage trop étroit", pts[i])
                return None, 0
            prec.append(d_)
            cout = nouv
        if 0 not in cout:
            ECHEC = ("retour impossible", pts[idx[b_]])
            return None, 0
        k = 0
        for q in range(b_, a_, -1):
            off[idx[q]] = k
            k = prec[q - a_ - 1][k]
    res = [(p[0] + nrm[i][0] * off[i] * de, p[1] + nrm[i][1] * off[i] * de, p[2]) for i, p in enumerate(pts)]
    return simplifie(res, 0.02, ferme), len(fen)


def corrige_sur(obs, route, degagement=DEGAGEMENT, permis=None, lignes=(0.0,), essais=4, surplus=0.05):
    """`corrige` (avec `surplus` m de dégagement en plus), puis vérification exacte de chaque ligne de membre par `fautes` ; recommence sur
    le trajet corrigé tant qu'il reste un contact (les membres d'un groupe sont posés d'après la direction des segments, qui tourne
    quand le trajet s'écarte). Rend le trajet sûr, ou None."""
    r = route
    for _ in range(essais):
        r2, _n = corrige(obs, r, degagement + surplus, permis, lignes=list(lignes), ecart_max=0.8)
        if r2 is None:                                 # écart de 0,8 m insuffisant : jusqu'à 2 m (plus long à chercher)
            r2, _n = corrige(obs, r, degagement + surplus, permis, lignes=list(lignes))
        if r2 is None:
            return None
        if not any(fautes(obs, r2, degagement, cote=c) for c in lignes):
            return r2
        r = r2
    return None


def marges(obs, pts, degagement=DEGAGEMENT, permis=None, ferme=True, emax=0.8, pas=0.1, lignes=(0.0,)):
    """Place libre de chaque côté (m, à gauche et à droite du sens de marche) en chaque point de `pts`, pour l'écart d'évitement du jeu :
    minimum sur les deux segments voisins (échantillonnés tous les 0,5 m), donc toute valeur interpolée entre deux points est sûre."""
    n = len(pts)
    nrm_seg = []
    for i in range(n if ferme else n - 1):
        a, b = pts[i], pts[(i + 1) % n]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy) or 1.0
        nrm_seg.append((dy / L, -dx / L))

    def place(x, y, z, nx, ny, sgn):
        e = 0.0
        while e + pas <= emax + 1e-9:
            e2 = e + pas
            for c in lignes:
                px, py = x + nx * (c + sgn * e2), y + ny * (c + sgn * e2)
                if not obs.libre(px, py, z, degagement) or (permis and not permis(px, py)):
                    return e
            e = e2
        return e

    seg = []
    for i in range(len(nrm_seg)):
        a, b = pts[i], pts[(i + 1) % n]
        lg = math.dist(a[:2], b[:2])
        k = max(1, int(math.ceil(lg / 0.5)))
        g = d = emax
        for j in range(k + 1):
            t = j / k
            x, y, z = (a[q] + (b[q] - a[q]) * t for q in range(3))
            nx, ny = nrm_seg[i]
            d = min(d, place(x, y, z, nx, ny, 1))
            g = min(g, place(x, y, z, nx, ny, -1))
            if g == 0 and d == 0:
                break
        seg.append((g, d))
    res = []
    for i in range(n):
        voisins = [seg[i]] if i < len(seg) else []
        if ferme or i > 0:
            voisins.append(seg[i - 1])
        res.append((min(v[0] for v in voisins), min(v[1] for v in voisins)))
    return res
