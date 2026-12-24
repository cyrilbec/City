"""Circulation sans recouvrement : gabarits des véhicules, tronçons réservés, carrefours (Python pur, sans Unreal).

La même règle est jouée dans le jeu par `Plugins/VCFoule/Source/VCFoule/Private/VCTrafic.cpp` (mêmes noms, mêmes constantes : changer les deux).
Ici elle sert à `foule.py` (départs espacés) et à `tools/simule_trafic.py` (contrôle hors jeu).

Principe. Un véhicule est un ensemble rigide d'une ou deux boîtes (caisse ; caisse et mule) dont la pose ne dépend que de sa distance sur son circuit.
Le circuit est découpé en stations de 50 cm ; le véhicule réserve les stations qu'il occupe et celles qu'il lui faut pour s'arrêter ; une station
n'est accordée que si ses boîtes ne touchent aucune station réservée par un autre, et il ne dépasse jamais la dernière accordée. Les réservations
sont donc toujours disjointes : aucun recouvrement, quels que soient la cadence et le temps écoulé. Suivre une calèche en découle.
Carrefour : tronçon accordé en entier, sortie comprise, ou pas du tout (jamais d'arrêt au milieu ni sur les passages piétons).
Unités : cm, secondes. Repère au choix (celui des points donnés).
"""
import math
from pathlib import Path

PAS = 50.0                  # cm entre deux stations
ECART_AV = 150.0            # cm laissés devant (véhicules arrêtés en file)
JEU = 10.0                  # cm de marge sur les côtés et à l'arrière
MARGE_CROISEMENT = 700.0    # cm avant et après l'axe d'une voie coupée (caisse qui passe, passage piéton compris : son bord est à 6,4 à 7 m)
MARGE_PASSAGE = 180.0       # cm avant et après l'axe d'un chemin de piéton qui traverse la voie
PROLONGE = 900.0            # cm : une voie est prolongée d'autant à ses deux bouts pour chercher les croisements
ARRET_AVANT = 60.0          # cm entre l'avant arrêté et le début du carrefour
FREIN, ACCEL = 180.0, 130.0      # cm/s² : confort
FREIN_FORT = 450.0          # cm/s² : pour un piéton
ACC_LAT = 170.0             # cm/s² en virage
CASE = 950.0                # cm : maille de la grille des réservations
REESSAI = 0.2               # s entre deux demandes refusées
AGE_PRIORITE = 5.0          # s d'attente à la ligne après quoi les plus jeunes laissent passer
TENUE, PAUSE = 20.0, 4.0     # s : durée de cette priorité, puis répit laissé aux autres si elle n'a pas servi (sortie pleine)
FILE_LONGUE, ARRET_FILE = 6.0, 0.7      # s passées au pas dans une file après quoi l'arrêt marqué à la ligne n'est plus que de 0,7 s

# (arrière, avant, demi-largeur) des boîtes et (essieu arrière, point avant) guidés par le chemin, en cm ; mesurés sur les maillages exportés
GABARITS = {
    "car": (((-219, 219, 90),), (-127, 127)), "car_compact": (((-235, 235, 105),), (-136, 136)), "car_pickup": (((-288, 288, 121),), (-167, 167)),
    "car_sedan": (((-242, 242, 103),), (-140, 140)), "car_sedan_b": (((-269, 269, 109),), (-156, 156)), "car_sedan_c": (((-231, 231, 91),), (-134, 134)),
    "car_suv": (((-257, 257, 124),), (-149, 149)), "car_suv_b": (((-252, 252, 111),), (-146, 146)), "car_taxi": (((-269, 269, 109),), (-156, 156)),
    "car_van": (((-272, 272, 124),), (-157, 157)),
}
CALECHE = (((-229, 245, 95), (245, 515, 42)), (-120, 355))       # caisse, puis mule et brancards
for _n in ("bleue", "rouge", "verte", "noire"):
    GABARITS["caleche_" + _n] = CALECHE


def garees(export):
    """Véhicules immobiles de la ville (copies de instances.bin) : [(nom, boîtes, (x, y, rayon))], cm, repère de vie.json."""
    import obstacles
    res = []
    for nom, cps in obstacles.lit_instances(Path(export) / "instances.bin", set(GABARITS)).items():
        for c in cps:
            x, y, rz, e = 100.0 * c[0], 100.0 * c[1], c[5], abs(c[7])
            ux, uy = math.sin(rz), -math.cos(rz)                       # les modules regardent vers -y
            b = [(x + ux * e * (r + a) / 2, y + uy * e * (r + a) / 2, ux, uy, e * (a - r) / 2, w * abs(c[6])) for r, a, w in GABARITS[nom][0]]
            res.append((nom, b, (x, y, 560.0 if len(b) > 1 else 330.0)))
    return res


def passages(vie):
    """Chemins de piétons de vie.json qui peuvent traverser une voie : [(x1, y1, x2, y2)] en cm, repère de vie.json."""
    P = vie["pietons"]
    n = {q["id"]: (100.0 * q["x"], 100.0 * q["y"]) for q in P["noeuds"]}
    return [n[e["a"]] + n[e["b"]] for e in P["aretes"] if e["type"] not in ("escalier", "rampe", "berge", "rue_pietonne")]


def ecrit_passages(vie, sortie):
    """Data/trafic.json, lu par VCTrafic.cpp : les seuls segments qui coupent une voie (à 12 m près de ses bouts), en cm, repère d'Unreal (y opposé)."""
    import json
    voies = [tuple(100.0 * c for p in (l["pts"][0], l["pts"][-1]) for c in p[:2]) for l in vie["voies"]["voies"]]
    res = []
    for x1, y1, x2, y2 in passages(vie):
        for ax, ay, bx, by in voies:
            L = math.hypot(bx - ax, by - ay) or 1.0
            ux, uy = (bx - ax) / L, (by - ay) / L
            t1, t2 = (y1 - ay) * ux - (x1 - ax) * uy, (y2 - ay) * ux - (x2 - ax) * uy
            s = ((x1 + x2) / 2 - ax) * ux + ((y1 + y2) / 2 - ay) * uy
            if t1 * t2 < 0 and abs(t1 - t2) > 200.0 and -1200.0 < s < L + 1200.0:
                res.append([round(x1, 1), round(-y1, 1), round(x2, 1), round(-y2, 1)])
                break
    Path(sortie).write_text(json.dumps({"format": "trafic/1", "passages": res}), encoding="utf-8")
    return len(res)


def regle_voies(voies, immobiles, aise=158.0, bord=300.0):
    """Place libre des voies entre les véhicules immobiles : {id: (décalage à gauche en m, demi-largeur libre en cm, barrée)}.
    La voie est décalée le moins possible pour laisser `aise` cm de chaque côté de son axe, sinon au milieu du passage ; elle est barrée quand
    un attelage est arrêté sur son axe (calèches de la scène au milieu d'une rue à sens unique : les voitures passaient au travers)."""
    res = {}
    for l in voies:
        (ax, ay), (bx, by) = [(100.0 * p[0], 100.0 * p[1]) for p in (l["pts"][0], l["pts"][-1])]
        L = math.hypot(bx - ax, by - ay) or 1.0
        ux, uy = (bx - ax) / L, (by - ay) / L
        dr, ga, barree = -1e9, 1e9, False
        for _nom, boites, _c in immobiles:
            for x, y, vx, vy, hl, hw in boites:
                s, t = (x - ax) * ux + (y - ay) * uy, (y - ay) * ux - (x - ax) * uy
                c, d = abs(vx * ux + vy * uy), abs(vx * uy - vy * ux)
                hs, ht = hl * c + hw * d, hl * d + hw * c
                if s + hs < -bord or s - hs > L + bord or abs(t) > 600.0:
                    continue
                if abs(t) < 60.0:
                    barree = True
                elif t > 0:
                    ga = min(ga, t - ht)
                else:
                    dr = max(dr, t + ht)
        if ga - dr < 2 * aise:
            e = 0.5 * (ga + dr)
        else:
            e = min(max(0.0, dr + aise), ga - aise)
        res[l["id"]] = (e / 100.0, min(ga - e, e - dr), barree)
    return res


def touche(a, b):
    """Deux boîtes (x, y, ux, uy, demi-longueur, demi-largeur) se touchent."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    c, s = abs(a[2] * b[2] + a[3] * b[3]), abs(a[2] * b[3] - a[3] * b[2])
    if abs(dx * a[2] + dy * a[3]) > a[4] + b[4] * c + b[5] * s or abs(dy * a[2] - dx * a[3]) > a[5] + b[4] * s + b[5] * c:
        return False
    return not (abs(dx * b[2] + dy * b[3]) > b[4] + a[4] * c + a[5] * s or abs(dy * b[2] - dx * b[3]) > b[5] + a[4] * s + a[5] * c)


class Chemin:
    """Circuit fermé de Circulation.circuit (foule.py) : 11 points par voie (4 pour la zone d'arrêt, 7 pour l'arrondi du carrefour)."""

    def __init__(self, pts, zone):
        self.pts = [(p[0], p[1]) for p in pts]
        n = len(self.pts)
        self.cum = [0.0]
        for i in range(n):
            self.cum.append(self.cum[-1] + math.dist(self.pts[i], self.pts[(i + 1) % n]))
        self.L = self.cum[-1]
        self.n = max(1, math.ceil(self.L / PAS))
        self.pas = self.L / self.n
        z = sorted(zone)
        fins = [i for i in z if i + 1 not in z]                       # dernier point de chaque zone d'arrêt
        self.arcs = [(self.cum[i + 2], self.cum[i + 8]) for i in fins if i + 8 < n]
        self.voies = [(self.pts[(i + 8) % n], self.pts[(j + 2) % n]) for i, j in zip(fins, fins[1:] + fins[:1])]
        self.croise, self.passages = [], []
        self.vues = set()
        self._seg = 0

    def pos(self, s):
        s %= self.L
        c = self.cum
        i, j = 0, len(c) - 1
        while j - i > 1:
            m = (i + j) >> 1
            if c[m] <= s:
                i = m
            else:
                j = m
        a, b = self.pts[i], self.pts[(i + 1) % len(self.pts)]
        d = c[i + 1] - c[i]
        t = (s - c[i]) / d if d > 1e-6 else 0.0
        return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t

    def ajoute_passages(self, segments):
        """Chemins de piétons (x1, y1, x2, y2, en cm) qui traversent le circuit, passages en milieu de rue compris : on ne s'arrête pas dessus."""
        n = len(self.pts)
        for x1, y1, x2, y2 in segments:
            L = math.hypot(x2 - x1, y2 - y1)
            if L < 1.0:
                continue
            ux, uy = (x2 - x1) / L, (y2 - y1) / L
            for i in range(n):
                p, q = self.pts[i], self.pts[(i + 1) % n]
                cp = (p[1] - y1) * ux - (p[0] - x1) * uy
                cq = (q[1] - y1) * ux - (q[0] - x1) * uy
                d = self.cum[i + 1] - self.cum[i]
                if cp * cq > 0.0 or d < 1e-6 or abs(cq - cp) / d < 0.42:
                    continue
                t = cp / (cp - cq)
                al = (p[0] + (q[0] - p[0]) * t - x1) * ux + (p[1] + (q[1] - p[1]) * t - y1) * uy
                if 0.0 <= al <= L:
                    self.passages.append(self.cum[i] + t * d)

    def ajoute_voies(self, voies):
        """Croisements avec les voies (segments droits) pas encore vues : distances le long du circuit."""
        change = False
        for cle, (a, b) in voies.items():
            if cle in self.vues:
                continue
            self.vues.add(cle)
            L = math.dist(a, b)
            if L < 1.0:
                continue
            ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
            n = len(self.pts)
            for i in range(n):
                p, q = self.pts[i], self.pts[(i + 1) % n]
                cp = (p[1] - a[1]) * ux - (p[0] - a[0]) * uy
                cq = (q[1] - a[1]) * ux - (q[0] - a[0]) * uy
                if cp * cq > 0.0 or cp == cq:
                    continue
                d = self.cum[i + 1] - self.cum[i]
                if d < 1e-6 or abs(cq - cp) / d < 0.42:               # moins de 25 degrés : même voie, ou insertion (dans l'arrondi)
                    continue
                t = cp / (cp - cq)
                x, y = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
                al = (x - a[0]) * ux + (y - a[1]) * uy
                if -PROLONGE < al < L + PROLONGE:
                    self.croise.append(self.cum[i] + t * d)
                    change = True
        return change


def arrondi_libre(va, vb, courbe, gabarits, immobiles):
    """Nombre de positions (tous les 50 cm) où un des gabarits touche un véhicule immobile (à 6 cm près) dans l'arrondi entre deux voies (m)."""
    a, b = va[0][:2], vb[-1][:2]
    p0, p1 = courbe[0][:2], courbe[-1][:2]
    la, lb = math.dist(a, p0) or 1.0, math.dist(b, p1) or 1.0
    ta, tb = min(1.0, 14.0 / la), min(1.0, 14.0 / lb)
    pts = [(p0[0] + (a[0] - p0[0]) * ta, p0[1] + (a[1] - p0[1]) * ta)] + [p[:2] for p in courbe] + [(p1[0] + (b[0] - p1[0]) * tb, p1[1] + (b[1] - p1[1]) * tb)]
    c = Chemin([(100.0 * x, 100.0 * y) for x, y in pts], [])
    n = 0
    for g in gabarits:
        v = Vehicule(0, c, g, 1.0, 0.0, 0.0)
        for k in range(8, int(c.cum[-2] / PAS) - 7):
            for x, y, ux, uy, hl, hw in v.emprise(k * PAS, False):
                n += any(touche((x, y, ux, uy, hl + 6.0, hw + 2.0), q) for _n, bs, c0 in immobiles if abs(c0[0] - x) < 1000.0 and abs(c0[1] - y) < 1000.0 for q in bs)
    return n


def cle_voie(v):
    return tuple(int(round(c / 20.0)) for p in v for c in p)


class Vehicule:
    def __init__(self, ident, chemin, gabarit, vitesse, arret, d):
        self.id, self.ch, self.vnom, self.arret = ident, chemin, vitesse, arret
        self.boites, (self.ea, self.eb) = gabarit
        self.ar, self.av = -min(b[0] for b in self.boites), max(b[1] for b in self.boites)
        self.D, self.v, self.kB, self.kA = d, 0.0, None, None
        self.att, self.essai, self.t, self.arrete, self.bloqueur = 0.0, 0.0, 0.0, 0.0, None
        self.file = self.repit = 0.0
        self.zones, self.zi, self.cache = [], 0, {}
        self.vieux = None

    def calc_zones(self):
        """Tronçons de carrefour (dernière station avant, première station après), triés et fusionnés."""
        c = self.ch
        iv = [(a, b, 1) for a, b in c.arcs] + [(s - MARGE_CROISEMENT, s + MARGE_CROISEMENT, 1) for s in c.croise]
        iv += [(s - MARGE_PASSAGE, s + MARGE_PASSAGE, 0) for s in c.passages]
        z = sorted((math.floor((a - ARRET_AVANT - self.av) / c.pas), math.ceil((b + 30.0 + self.ar) / c.pas), m) for a, b, m in iv)
        res = []
        for a, b, m in z:
            if res and a <= res[-1][1]:
                res[-1][1] = max(res[-1][1], b)
                res[-1][2] |= m
            else:
                res.append([a, b, m])
        while len(res) > 1 and res[-1][1] - c.n >= res[0][0]:             # fusion par le bouclage
            res[0][0] = min(res[0][0], res[-1][0] - c.n)
            res[0][1] = max(res[0][1], res[-1][1] - c.n)
            res[0][2] |= res[-1][2]
            res.pop()
        self.zones = [tuple(r) for r in res]

    def zone_de(self, k):
        """(kIn, kOut, 1 pour un carrefour, 0 pour un passage seul) du tronçon sans arrêt où se trouve la station k (kIn < k <= kOut), ou None."""
        n = self.ch.n
        m = k % n
        for a, b, m1 in self.zones:
            for d in (0, n, -n):
                if a + d < m <= b + d:
                    return a + d + k - m, b + d + k - m, m1
        return None

    def pose(self, s):
        """Centre et axe : l'essieu arrière et le point avant sont sur le chemin."""
        ax, ay = self.ch.pos(s + self.ea)
        bx, by = self.ch.pos(s + self.eb)
        d = math.hypot(bx - ax, by - ay) or 1.0
        ux, uy = (bx - ax) / d, (by - ay) / d
        m = 0.5 * (self.ea + self.eb)
        return 0.5 * (ax + bx) - ux * m, 0.5 * (ay + by) - uy * m, ux, uy

    def emprise(self, s, marge=True):
        """Boîtes à la distance s : réelles, ou élargies pour la réservation."""
        x, y, ux, uy = self.pose(s)
        res = []
        for i, (r, a, w) in enumerate(self.boites):
            if marge:
                r, w = r - (JEU if i == 0 else 0), w + JEU
                a += ECART_AV if i == len(self.boites) - 1 else 0
            m = 0.5 * (r + a)
            res.append((x + ux * m, y + uy * m, ux, uy, 0.5 * (a - r), w))
        return res

    def station(self, k):
        k %= self.ch.n
        e = self.cache.get(k)
        if e is None:
            b = self.emprise(k * self.ch.pas)
            x, y, ux, uy = self.pose(k * self.ch.pas)
            m, r = 0.5 * (self.av + ECART_AV - self.ar), 0.5 * (self.av + ECART_AV + self.ar) + JEU
            e = self.cache[k] = (x + ux * m, y + uy * m, math.hypot(r, max(q[5] for q in b)), b)
        return e


class Trafic:
    def __init__(self):
        self.v, self.grille, self.voies, self.t = {}, {}, {}, 0.0
        self.passages = []
        self.essais = self.tests = self.refus = 0

    # ---- réservations
    def _case(self, e):
        return int(e[0] // CASE), int(e[1] // CASE)

    def _prend(self, ve, k):
        self.grille.setdefault(self._case(ve.station(k)), {})[(ve.id, k % ve.ch.n)] = ve.station(k)

    def _rend(self, ve, k):
        self.grille[self._case(ve.station(k))].pop((ve.id, k % ve.ch.n), None)

    def occupant(self, ve, k):
        """Véhicule qui a réservé une place touchée par la station k de ve ; None si elle est libre."""
        x, y, r, boites = e = ve.station(k)
        cx, cy = self._case(e)
        self.tests += 1
        for i in (cx - 1, cx, cx + 1):
            for j in (cy - 1, cy, cy + 1):
                c = self.grille.get((i, j))
                if not c:
                    continue
                for (qui, _), f in c.items():
                    if qui == ve.id:
                        continue
                    dx, dy, R = f[0] - x, f[1] - y, f[2] + r
                    if dx * dx + dy * dy < R * R and any(touche(a, b) for a in boites for b in f[3]):
                        return qui
        return None

    # ---- entrées et sorties
    def ajoute(self, ve, loin=None):
        """Entre un véhicule à sa distance D, ou à la première place libre après (hors carrefour). False : aucune place sur son circuit."""
        n0 = len(self.voies)
        for v in ve.ch.voies:
            self.voies.setdefault(cle_voie(v), v)
        if len(self.voies) != n0:
            for w in self.v.values():
                if w.ch.ajoute_voies(self.voies):
                    w.calc_zones()
        ve.ch.ajoute_voies(self.voies)
        if not ve.ch.passages:
            ve.ch.ajoute_passages(self.passages)
        ve.calc_zones()
        c = ve.ch
        k0 = int(ve.D / c.pas)
        for i in range(c.n):
            k = (k0 + i) % c.n
            if ve.zone_de(k) or ve.zone_de(k + 1):
                continue
            if loin and i and not loin(*ve.pose(k * c.pas)[:2]):
                continue
            if self.occupant(ve, k) is None and self.occupant(ve, k + 1) is None:
                if i:
                    ve.D = k * c.pas
                ve.kA, ve.kB, ve.v = k, k + 1, 0.0
                self._prend(ve, k)
                self._prend(ve, k + 1)
                self.v[ve.id] = ve
                return True
        return False

    def retire(self, ve):
        for k in range(ve.kA, ve.kB + 1):
            self._rend(ve, k)
        del self.v[ve.id]

    # ---- conduite
    def _etend(self, ve, voulu, dt):
        """Prolonge la réservation jusqu'à la station `voulu` si la place est libre."""
        c = ve.ch
        while ve.kB < voulu and ve.kB - ve.kA < c.n - 2:
            z = ve.zone_de(ve.kB + 1)
            fin = ve.kB + 1
            if z:
                fin = z[1]
                if z[0] == ve.kB and z[2]:                                         # à la ligne : marquer l'arrêt, puis demander tout le carrefour
                    if ve.kB * c.pas - ve.D < 40.0 and ve.v < 25.0:
                        ve.att += dt
                    if ve.att < (min(ve.arret, ARRET_FILE) if ve.file > FILE_LONGUE else ve.arret):
                        return
                if fin - ve.kA > c.n - 2:
                    return
            if self.t < ve.essai:
                return
            self.essais += 1
            for k in range(ve.kB + 1, fin + 1):
                q = self.occupant(ve, k)
                if q is None and z and ve.vieux is None:
                    q = self._ancien(ve, k)
                if q is not None:
                    self.refus += 1
                    ve.bloqueur = q
                    ve.essai = self.t + REESSAI
                    # refusé longtemps : ceux qui attendent depuis moins longtemps le laissent passer
                    if z and ve.vieux is None and ve.att > ve.arret + AGE_PRIORITE and self.t >= ve.repit:
                        ve.vieux = (self.t, z)
                    return
            for k in range(ve.kB + 1, fin + 1):
                self._prend(ve, k)
            ve.kB, ve.bloqueur = fin, None
            if z:
                ve.att, ve.vieux = 0.0, None
                if z[2]:
                    ve.file = 0.0

    def _ancien(self, ve, k):
        """Véhicule prioritaire (il attend depuis longtemps) dont le carrefour demandé touche la station k de ve."""
        e = ve.station(k)
        for w in self.v.values():
            if w.vieux is None or w is ve:
                continue
            if self.t - w.vieux[0] > TENUE:
                w.vieux, w.repit = None, self.t + PAUSE
                continue
            if w.att < ve.att:                                            # ve attend depuis plus longtemps que lui
                continue
            for m in range(w.vieux[1][0] + 1, w.vieux[1][1] + 1, 2):
                f = w.station(m)
                if (f[0] - e[0]) ** 2 + (f[1] - e[1]) ** 2 < (f[2] + e[2]) ** 2 and any(touche(a, b) for a in e[3] for b in f[3]):
                    return w.id
        return None

    def avance(self, ve, dt, libre_pieton=1e9):
        """Un pas : réserve devant, règle la vitesse, avance, rend les stations passées. `libre_pieton` : cm libres avant l'arrêt devant un piéton."""
        c = ve.ch
        vv = min(ve.vnom, ve.v + ACCEL * 0.6)
        self._etend(ve, math.ceil((ve.D + vv * (0.6 + dt) + vv * vv / (2 * FREIN)) / c.pas) + 1, dt)
        reste = max(0.0, ve.kB * c.pas - ve.D)
        vise = min(ve.vnom, math.sqrt(2 * FREIN * reste), math.sqrt(2 * 300.0 * max(0.0, libre_pieton)))
        if vise > 150.0:                                                  # virage
            k = int(ve.D / c.pas) * c.pas
            _, _, ux, uy = ve.pose(k)
            _, _, wx, wy = ve.pose(k + 300.0)
            a = abs(ux * wy - uy * wx)
            if a > 0.05:
                vise = min(vise, max(150.0, math.sqrt(ACC_LAT * 300.0 / a)))
        frein = FREIN_FORT if libre_pieton < 1e8 else 1.5 * FREIN
        ve.v += min(ACCEL * dt, max(-frein * dt, vise - ve.v))
        pas = min(max(ve.v, 0.0) * dt, reste)
        if reste > 0.0 and reste < 6.0 and libre_pieton > 1e8:
            pas = min(reste, max(pas, 15.0 * dt))
        if dt > 0:
            ve.v = min(ve.v, pas / dt) if pas >= reste else ve.v
        ve.D += pas
        ve.file += dt if ve.v < 100.0 else 0.0
        ve.arrete = ve.arrete + dt if ve.v < 5.0 else 0.0
        while ve.kA < int(ve.D / c.pas + 1e-6) and ve.kA < ve.kB:
            self._rend(ve, ve.kA)
            ve.kA += 1
        if ve.D >= c.L:
            ve.D -= c.L
            ve.kA -= c.n
            ve.kB -= c.n
            if ve.vieux:
                ve.vieux = (ve.vieux[0], (ve.vieux[1][0] - c.n, ve.vieux[1][1] - c.n))
