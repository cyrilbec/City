"""Écrit les sources Partdown (langage de 3D Builds) du kit de maison créole à galerie et de ses objets.

Décor de jeu : rien n'est fabriqué. Longueurs en mm, z vers le haut, chaque module regarde vers -y, origine au sol ou au bas de la baie.
Un fichier .part = un module et une matière ; les solides disjoints d'un fichier sont ses morceaux.

    python tools/kit3d/partdown.py <dossier project>
"""
import math
import random
import sys
from pathlib import Path

L = 1800.0                  # largeur d'un module
HM = 2900.0                 # hauteur d'un mur, du plancher à la sablière
PAS = 170.0                 # pureau d'un clin
BAIES = {"plein": None, "fenetre": (1000.0, 800.0, 2300.0), "porte": (1100.0, 0.0, 2350.0)}          # largeur, bas, haut
PENTE, PENTE_G = 40.0, 14.0                                                                          # degrés : toit principal, toit de galerie
PROF = 5400.0               # profondeur de la maison (trois modules)
LONG_PAN = {"avant": PROF / 2 / math.cos(math.radians(PENTE)), "arriere": (PROF / 2 + 350) / math.cos(math.radians(PENTE)), "galerie": 2300 / math.cos(math.radians(PENTE_G))}


def mm(v):
    return f"{round(v, 2):g} mm" if abs(v) > 1e-9 else "0"


def pt(*v):
    return "[" + ", ".join(mm(x) for x in v) + "]"


class Part:
    def __init__(self, nom, titre, matiere="Cypress", densite=510):
        self.nom, self.titre, self.matiere, self.densite = nom, titre, matiere, densite
        self.l, self.n = [], 0

    def nouveau(self, p="f"):
        self.n += 1
        return f"{p}{self.n}"

    def croquis(self, plan, formes):
        """Un croquis ; formes : liste d'expressions, réunies."""
        s = self.nouveau("s")
        self.l.append(f"  sketch {s} on {plan} {{")
        for i, f in enumerate(formes):
            self.l.append(f"    c{i} = {f}")
        self.l.append("  }")
        return s

    def ajoute(self, plan, formes, h, **kw):
        f = self.nouveau()
        o = "".join(f", {k}: {v}" for k, v in kw.items())
        self.l.append(f"  {f} = extrude({self.croquis(plan, formes)}, {mm(h)}{o})")
        return f

    def coupe(self, plan, formes, dehors=False, prof=None):
        f = self.nouveau()
        o = (", outside: true" if dehors else "") + (f", depth: {mm(prof)}" if prof else "")
        self.l.append(f"  {f} = cut({self.croquis(plan, formes)}{o})")
        return f

    def boite(self, x0, x1, y0, y1, z0, z1):
        return self.ajoute(f"xy({mm(z0)})", [f"rect({mm(x1 - x0)}, {mm(y1 - y0)}, center: {pt((x0 + x1) / 2, (y0 + y1) / 2)})"], z1 - z0)

    def boites(self, plan, rects, h):
        """rects : (largeur, hauteur, cx, cy) dans le plan du croquis ; un seul extrude."""
        return self.ajoute(plan, [f"rect({mm(w)}, {mm(hh)}, center: {pt(x, y)})" for w, hh, x, y in rects], h)

    def poly(self, pts, coin=0):
        c = f", corner: {mm(coin)}" if coin else ""
        return "polygon([" + ", ".join(pt(*p) for p in pts) + "]" + c + ")"

    def ligne(self, s):
        self.l.append("  " + s)

    def texte(self):
        t = ["partdown 3", f'part "{self.titre}" {{', f'  material "{self.matiere}" (density: {self.densite} kg/m3)'] + self.l
        t += ["  frame o = place(origin: [0, 0, 0], z: [0, 0, 1], x: [1, 0, 0])", "}", ""]
        return "\n".join(t)


# ------------------------------------------------------------------ murs
def clins(p, baie, rng, demi=L / 2 - 0.5, haut=HM, joints=True):
    """Bardage à clins : profil en coin (saillie au pied), un pureau de PAS ; aucun clin n'en traverse un autre."""
    f = p.ajoute(f"yz({mm(-demi)})", [p.poly([(-28, 0), (-16, 0), (0, 200), (-12, 200)])], 2 * demi)
    n = int(math.ceil(haut / PAS))
    p.ligne(f"rangs = repeat({f}, count: {n}, by: [0, 0, {mm(PAS)}])")
    p.ligne(f"arase = cut(above: xy({mm(haut)}))")
    if joints:                                                        # joints de bout à bout, jamais deux l'un sur l'autre
        r = []
        for i in range(n):
            if rng.random() < 0.75:
                x = rng.uniform(-demi + 180, demi - 180)
                r.append((2.5, PAS - 8, x, i * PAS + PAS / 2 + 8))
        p.coupe("xz", [f"rect({mm(w)}, {mm(h)}, center: {pt(x, z)})" for w, h, x, z in r])
    if baie:
        w, z0, z1 = baie
        p.coupe("xz", [f"rect({mm(w)}, {mm(z1 - z0)}, center: {pt(0, (z0 + z1) / 2)})"])


def dedans(p, baie, demi=L / 2 - 0.5, haut=HM):
    """Fond de mur et lambris intérieur vertical."""
    p.boite(-demi, demi, 0.5, 80, 0, haut)
    n = int(round(2 * demi / 180))
    w = 2 * demi / n
    p.boites("xz(-100 mm)", [(w - 5, haut, -demi + w * (i + 0.5), haut / 2) for i in range(n)], 20.5)
    if baie:
        bw, z0, z1 = baie
        p.coupe("xz", [f"rect({mm(bw)}, {mm(z1 - z0)}, center: {pt(0, (z0 + z1) / 2)})"])


def cadre(p, baie):
    """Chambranle, tableaux, appui et larmier d'une baie."""
    w, z0, z1 = baie
    e = 95.0
    # chambranle (devant les clins)
    r = [(e, z1 - z0 + (e if z0 else 0), -w / 2 - e / 2 + 8, (z0 + z1) / 2 - (e / 2 if z0 else 0)), (e, z1 - z0 + (e if z0 else 0), w / 2 + e / 2 - 8, (z0 + z1) / 2 - (e / 2 if z0 else 0))]
    for q in r:
        p.boites("xz(30 mm)", [q], 24)
    p.boite(-w / 2 - e - 15, w / 2 + e + 15, -58, -28, z1 - 6, z1 + 110)                  # linteau
    p.ajoute(f"yz({mm(-w / 2 - e - 45)})", [p.poly([(-85, z1 + 112), (-22, z1 + 112), (-22, z1 + 150), (-85, z1 + 128)])], w + 2 * e + 90)     # larmier
    # tableaux à travers le mur
    p.boite(-w / 2, -w / 2 + 22, -30, 104, z0, z1)
    p.boite(w / 2 - 22, w / 2, -30, 104, z0, z1)
    p.boite(-w / 2 + 22.5, w / 2 - 22.5, -30, 104, z1 - 22, z1)
    if z0:
        p.ajoute(f"yz({mm(-w / 2 - e - 20)})", [p.poly([(-90, z0 - 52), (100, z0 - 42), (100, z0), (-90, z0 - 16)])], w + 2 * e + 40)          # appui
        p.boite(-w / 2 - 70, w / 2 + 70, -46, -26, z0 - 128, z0 - 54)                    # allège
    else:
        p.boite(-w / 2 - 20, w / 2 + 20, -75, 104, -32, 0.0)                              # seuil


def pignon_clip(p, demi_marge=0.0):
    h = PROF / 2 * math.tan(math.radians(PENTE))
    p.coupe("xz", [p.poly([(-PROF / 2, 0), (PROF / 2, 0), (0, h)])], dehors=True)


def murs(sortie, rng):
    for nom, baie in BAIES.items():
        p = Part(f"mur_{nom}_bardage", f"Mur {nom}, clins")
        clins(p, baie, rng)
        sortie(p)
        p = Part(f"mur_{nom}_dedans", f"Mur {nom}, intérieur")
        dedans(p, baie)
        sortie(p)
        if baie:
            p = Part(f"mur_{nom}_cadre", f"Mur {nom}, chambranle")
            cadre(p, baie)
            sortie(p)
    h = PROF / 2 * math.tan(math.radians(PENTE))
    p = Part("pignon_bardage", "Pignon, clins")
    f = p.ajoute(f"yz({mm(-PROF / 2)})", [p.poly([(-28, 0), (-16, 0), (0, 200), (-12, 200)])], PROF)
    p.ligne(f"rangs = repeat({f}, count: {int(h // PAS) + 1}, by: [0, 0, {mm(PAS)}])")
    pignon_clip(p)
    p.coupe("xz", [f"rect(560 mm, 600 mm, center: {pt(0, 900)})"])
    sortie(p)
    p = Part("pignon_dedans", "Pignon, fond")
    p.ajoute("xz(-80 mm)", [p.poly([(-PROF / 2 + 20, 0), (PROF / 2 - 20, 0), (0, h - 20)])], 79)
    p.coupe("xz", [f"rect(560 mm, 600 mm, center: {pt(0, 900)})"])
    sortie(p)
    p = Part("pignon_cadre", "Pignon, lucarne à persiennes")
    for x0, x1, z0, z1 in ((-360, -280, 560, 1240), (280, 360, 560, 1240)):
        p.boite(x0, x1, -52, -4, z0, z1)
    p.boite(-390, 390, -62, -4, 1240, 1310)
    p.boite(-400, 400, -90, -4, 540, 590)
    lame = p.ajoute("yz(-279 mm)", [p.poly([(-45, 612), (-32, 600), (25, 668), (12, 680)])], 558)
    p.ligne(f"lames = repeat({lame}, count: 8, by: [0, 0, 74 mm])")
    sortie(p)
    p = Part("cornier", "Planches cornières")                       # origine sur l'arête : mur de face vers -y, mur de gauche vers -x
    p.boite(-48, 62, -48, -26, -40, HM)
    p.boite(-48, -26, -25.5, 62, -40, HM)
    sortie(p)


# ------------------------------------------------------------------ menuiseries
def menuiseries(sortie):
    w, hb = 952.0, 1470.0          # dans le tableau de la fenêtre ; origine au bas de la baie
    p = Part("fenetre_bois", "Fenêtre à deux vantaux")
    p.boites("xz(-60 mm)", [(34, hb, -w / 2 + 17, hb / 2), (34, hb, w / 2 - 17, hb / 2)], 50)          # dormant
    p.boites("xz(-60 mm)", [(w - 69, 34, 0, 17), (w - 69, 34, 0, hb - 17)], 50)
    for cote in (-1, 1):
        cx = cote * 221.5
        lv, hv = 438.0, hb - 74
        p.boites("xz(-50 mm)", [(52, hv, cx - lv / 2 + 26, hb / 2), (52, hv, cx + lv / 2 - 26, hb / 2)], 36)
        p.boites("xz(-50 mm)", [(lv - 105, 76, cx, 37 + 38), (lv - 105, 52, cx, 37 + hv - 26)], 36)
        for k in (1, 2):
            p.boite(cx - lv / 2 + 52.5, cx + lv / 2 - 52.5, 22, 40, 37 + 76 + k * (hv - 128) / 3 - 11, 37 + 76 + k * (hv - 128) / 3 + 11)
        p.boite(cx - 11, cx + 11, 20, 44, 37 + 76.5, 37 + hv - 52.5)
    sortie(p)
    for nom, casse in (("fenetre_vitre", False), ("fenetre_vitre_cassee", True)):
        p = Part(nom, "Vitres" + (" brisées" if casse else ""), "Glass", 2500)
        rng = random.Random(7)
        lv, hv = 438.0, hb - 74
        rects = []
        for cote in (-1, 1):
            cx = cote * 221.5
            larg, haut = (lv - 105) / 2 - 12, (hv - 128) / 3 - 22
            for i in (-1, 1):
                for k in range(3):
                    rects.append((larg, haut, cx + i * (larg / 2 + 11.5), 37 + 76 + (k + 0.5) * (hv - 128) / 3))
        p.boites("xz(-34 mm)", [(a, b, x, z) for a, b, x, z in rects], 3)
        if casse:          # trois traits de rupture par carreau, en étoile
            traits = []
            for a, b, x, z in rects:
                px, pz = x + rng.uniform(-a, a) * 0.2, z + rng.uniform(-b, b) * 0.2
                ang = rng.uniform(0, 6.28)
                for k in range(4):
                    q = ang + k * 6.283 / 4 + rng.uniform(-0.45, 0.45)
                    traits.append(f"stroke([{pt(px - 2 * math.cos(q), pz - 2 * math.sin(q))}, {pt(px + (a + b) * 0.55 * math.cos(q), pz + (a + b) * 0.55 * math.sin(q))}], width: 1.2 mm)")
            for k in range(0, len(traits), 4):
                p.coupe("xz", traits[k:k + 4])
        sortie(p)
    # porte à planches et traverses, pivot sur le gond (arête gauche, au seuil)
    w, h = 1048.0, 2318.0
    p = Part("porte_battant", "Porte à planches")
    n = 6
    p.boites("xz(-30 mm)", [(w / n - 5, h - 10, (i + 0.5) * w / n, h / 2 + 3) for i in range(n)], 28)
    for z in (240, 1150, h - 240):
        p.boite(40, w - 40, -24, 1.5, z - 70, z + 70)
    p.ajoute("xz(-1 mm)", [p.poly([(70, 320), (190, 320), (w - 70, 1070), (w - 190, 1070)])], 23.5)
    p.ajoute("xz(-1 mm)", [p.poly([(70, 1230), (190, 1230), (w - 70, h - 320), (w - 190, h - 320)])], 23.5)
    sortie(p)
    p = Part("porte_fer", "Ferrures de porte", "Iron", 7800)
    for z in (240, h - 240):
        p.ajoute("xz(24 mm)", [p.poly([(0, z - 28), (620, z - 11), (660, z), (620, z + 11), (0, z + 28)])], 6)
        p.ajoute(f"xy({mm(z - 40)})", [f"circle(d: 26 mm, center: {pt(-4, -22)})"], 80)
    p.boite(w - 150, w - 70, -30, -24.5, 1060, 1190)
    p.ajoute("xy(1105 mm)", [f"circle(d: 34 mm, center: {pt(w - 110, -50)})"], 34)
    p.boite(w - 120, w - 100, -36, -30.5, 1112, 1132)
    sortie(p)
    # volet : pivot sur le gond ; vantail droit = miroir posé par rotation de 180° autour de z puis face retournée
    for nom, sens in (("volet_g", 1), ("volet_d", -1)):
        w, h = 494.0, 1490.0
        p = Part(nom + "_bois", "Volet à planches")
        n = 4
        p.boites("xz(8 mm)", [(w / n - 4, h - (i % 2) * 6, sens * (i + 0.5) * w / n, h / 2) for i in range(n)], 24)
        for z in (190, h - 190):
            p.boite(*sorted((sens * 18, sens * (w - 18))), -7.5, 12, z - 55, z + 55)
        p.ajoute("xz(-12 mm)", [p.poly([(sens * 30, 260), (sens * 120, 260), (sens * (w - 30), h - 260), (sens * (w - 120), h - 260)])], 19.5)
        sortie(p)
        p = Part(nom + "_fer", "Pentures de volet", "Iron", 7800)
        for z in (190, h - 190):
            p.ajoute("xz(-18 mm)", [p.poly([(0, z - 22), (sens * 370, z - 9), (sens * 400, z), (sens * 370, z + 9), (0, z + 22)])], 5.5)
            p.ajoute(f"xy({mm(z - 34)})", [f"circle(d: 22 mm, center: {pt(-sens * 4, 8)})"], 68)
        sortie(p)


# ------------------------------------------------------------------ planchers, galerie, escalier
def galerie(sortie, rng):
    for nom, prof in (("plancher", 1800.0), ("plancher_galerie", 2100.0)):
        p = Part(nom, "Plancher")
        n = 12
        w = L / n
        p.boites("xy(120 mm)", [(w - 5, prof - rng.uniform(0, 8), -L / 2 + w * (i + 0.5), rng.uniform(-3, 3) + 0) for i in range(n)], 30)
        for y in (-prof / 2 + 60, 0, prof / 2 - 60):
            p.boite(-L / 2, L / 2, y - 40, y + 40, 0, 119.5)
        if "galerie" in nom:                                                     # planche de chant le long du bord avant
            p.boite(-L / 2, L / 2, -prof / 2 - 28, -prof / 2 - 6, -30, 118)
        sortie(p)
    p = Part("poteau", "Colonnette tournée de galerie")
    H = 2120.0
    p.boite(-80, 80, -80, 80, 0, 70)
    p.boite(-62, 62, -62, 62, 70, 620)
    prof = [(0, 620), (62, 620), (66, 648), (50, 668), (62, 700), (60, 760), (44, 1900), (58, 1925), (44, 1950), (58, 1975), (0, 1975)]
    s = p.croquis("xz", [p.poly(prof)])
    p.ligne(f"fut = revolve({s}, axis: y)")
    p.boite(-56, 56, -56, 56, 1974, H - 45)
    p.boite(-78, 78, -78, 78, H - 46, H)
    p.ligne("aretes = chamfer(edges(f1, vertical), 8 mm)")
    sortie(p)
    p = Part("garde_corps", "Garde-corps")
    p.boite(-L / 2 + 60, L / 2 - 60, -45, 45, 920, 975)
    p.boite(-L / 2 + 60, L / 2 - 60, -30, 30, 876, 919.5)
    p.boite(-L / 2 + 60, L / 2 - 60, -28, 28, 110, 165)
    n = 11
    pas = (L - 180) / n
    p.boites("xy(165.5 mm)", [(38, 38, -L / 2 + 90 + pas * (i + 0.5), 0) for i in range(n)], 710)
    p.ligne("plat = chamfer(edges(f1.top, f1.sides), 14 mm)")
    sortie(p)
    p = Part("poutre", "Sablière de galerie")
    p.boite(-L / 2, L / 2, -62, 62, 0, 150)
    p.boite(-L / 2, L / 2, -72, -62.5, 118, 150)
    sortie(p)
    # escalier : 5 hauteurs de 150, giron 290, monte vers +y, origine au sol devant la première marche
    p = Part("escalier", "Escalier de galerie")
    R, G, N = 154.4, 290.0, 5
    for x in (-700.0, 660.0):
        pts = [(0, 0), (G * 0.9, 0)] + [(N * G + 40, (N - 1) * R - 40), (N * G + 40, N * R - 40)]
        for i in range(N - 1, 0, -1):
            pts += [(i * G, (i + 1) * R - 42), (i * G, i * R - 42)]
        pts += [(0, R - 42)]
        p.ajoute(f"yz({mm(x)})", [p.poly(pts)], 40)
    for i in range(1, N):
        y0 = (i - 1) * G - 35
        p.boite(-750, 750, y0, y0 + G + 20, i * R - 41.5, i * R)
    for x in (-745.0, 745.0):
        p.boite(x - 45, x + 45, -20, 70, 0, 1020)
        p.boite(x - 55, x + 55, -30, 80, 1020.5, 1060)
        p.ajoute(f"yz({mm(x - 35)})", [p.poly([(70.5, 860), (70.5, 935), (N * G + 20, 1635), (N * G + 20, 1560)])], 70)
        p.boite(x - 20, x + 20, 2 * G - 20, 2 * G + 20, R * 2, 1135)
        p.boite(x - 45, x + 45, (N - 1) * G + 190, (N - 1) * G + 280, 0, 1640)              # poteau de tête : la rampe s'y appuie
        p.boite(x - 55, x + 55, (N - 1) * G + 180, (N - 1) * G + 290, 1640.5, 1680)
    sortie(p)


# ------------------------------------------------------------------ toits
def pan(p_bois, p_bard, long, demi, rng):
    """Un pan à plat : x le long de l'égout, y vers le faîte, z vers le dehors."""
    n = int(long // 185)
    w = long / n
    p_bois.boites("xy(-22 mm)", [(2 * demi - 1, w - 6, 0, w * (i + 0.5)) for i in range(n)], 21.5)
    for x in ([-600.0, 0.0, 600.0] if demi > 500 else [0.0]):
        p_bois.boite(x - 32, x + 32, 5, long - 5, -125, -22.5)
    e, l = 160.0, 205.0
    nr = int(math.ceil((long - l) / e)) + 1
    f = p_bard.ajoute(f"yz({mm(-demi + 0.5)})", [p_bard.poly([(-10, 8), (l - 10, 0), (l - 10, 4), (-10, 20)])], 2 * demi - 1)
    p_bard.ligne(f"rangs = repeat({f}, count: {nr}, by: [0, {mm(e)}, 0])")
    p_bard.ligne(f"arase = cut(below: xz({mm(-(long + 10))}))")          # « below » d'un plan xz : du côté +y
    fentes = []
    for i in range(nr):
        x = -demi + rng.uniform(60, 200)
        while x < demi - 50:
            fentes.append((rng.uniform(3, 7), e, x, i * e - 10 + e / 2))
            x += rng.uniform(100, 210)
    for k in range(0, len(fentes), 40):
        p_bard.coupe("xy", [f"rect({mm(a)}, {mm(b)}, center: {pt(x, y)})" for a, b, x, y in fentes[k:k + 40]])


def toits(sortie, rng):
    for nom, long in LONG_PAN.items():
        for suf, demi in (("", L / 2), ("_rive", 125.0)):
            a = Part(f"toit_{nom}{suf}_bois", f"Toit {nom}, voliges et chevrons")
            b = Part(f"toit_{nom}{suf}_bardeau", f"Toit {nom}, bardeaux de cyprès")
            pan(a, b, long, demi, rng)
            sortie(a)
            sortie(b)
    p = Part("faitage", "Faîtage")          # deux planches en chapeau, origine sur la ligne du faîte
    t = math.tan(math.radians(PENTE))
    for s in (-1, 1):
        p.ajoute("yz(-900 mm)", [p.poly([(s * 4, 40), (s * 170, 40 - 166 * t), (s * 170, 62 - 166 * t), (s * 4, 62)])], L)
    p.boite(-900, 900, -28, 28, 52, 92)
    sortie(p)
    p = Part("rampant", "Planche de rive")          # à plat : y le long de la pente
    p.boite(-16, 16, 0, 1000, -130, 34)
    sortie(p)


# ------------------------------------------------------------------ brique
def rang_droit(x0, x1, y0, y1, decale, ep=100.0, lg=215.0, j=10.0):
    """Briques d'un rang sur le pourtour d'un rectangle ; rects (w, h, cx, cy)."""
    r = []

    def ligne(a, b, fixe, horizontal):
        u = a - (lg / 2 if decale else 0)
        while u < b - 1:
            s, t = max(u, a), min(u + lg, b)
            if t - s > 35:
                r.append((t - s, ep, (s + t) / 2, fixe) if horizontal else (ep, t - s, fixe, (s + t) / 2))
            u += lg + j
    if decale:
        ligne(x0, x1, y0 + ep / 2, True), ligne(x0, x1, y1 - ep / 2, True)
        ligne(y0 + ep + j, y1 - ep - j, x0 + ep / 2, False), ligne(y0 + ep + j, y1 - ep - j, x1 - ep / 2, False)
    else:
        ligne(y0, y1, x0 + ep / 2, False), ligne(y0, y1, x1 - ep / 2, False)
        ligne(x0 + ep + j, x1 - ep - j, y0 + ep / 2, True), ligne(x0 + ep + j, x1 - ep - j, y1 - ep / 2, True)
    return r


def assises(p, x0, x1, y0, y1, k0, n, H=70.0):
    """n assises à partir de l'assise k0, en appareil alterné."""
    for d in (0, 1):
        ks = [k for k in range(k0, k0 + n) if k % 2 == d]
        if not ks:
            continue
        f = p.boites(f"xy({mm(ks[0] * H)})", rang_droit(x0, x1, y0, y1, d), H - 10)
        if len(ks) > 1:
            p.ligne(f"{p.nouveau()} = repeat({f}, count: {len(ks)}, by: [0, 0, {mm(2 * H)}])")


def briques(sortie):
    p = Part("pilier_brique", "Pilier de brique", "Brick", 1900)
    assises(p, -170, 170, -170, 170, 0, 9)
    sortie(p)
    p = Part("pilier_mortier", "Mortier du pilier", "Mortar", 1800)
    p.boite(-161, 161, -161, 161, 0, 622)
    sortie(p)
    # cheminée de bout : fond large, épaulement, souche ; origine au sol, contre le mur, sort vers -y
    sections = [(1300, 560, 0, 26), (1140, 510, 26, 3), (980, 480, 29, 3), (820, 450, 32, 3), (660, 440, 35, 58), (760, 540, 93, 1), (840, 620, 94, 1), (700, 480, 95, 1)]
    b = Part("cheminee_brique", "Cheminée de brique", "Brick", 1900)
    m = Part("cheminee_mortier", "Mortier de cheminée", "Mortar", 1800)
    for w, d, k0, n in sections:
        assises(b, -w / 2, w / 2, -d, 0, k0, n)
        m.boite(-w / 2 + 9, w / 2 - 9, -d + 9, -9, k0 * 70, (k0 + n) * 70)
    m.coupe("xy", [f"rect(300 mm, 220 mm, center: {pt(0, -220)})"])
    sortie(b)
    sortie(m)


# ------------------------------------------------------------------ objets
def tonneau(sortie, rng):
    def rayon(z, H=880.0):          # bouge
        t = z / H * 2 - 1
        return 262 + 62 * (1 - t * t)
    n = 18
    p = Part("tonneau_douves", "Douves", "Oak", 700)
    zs = [0, 110, 250, 440, 630, 770, 880]
    pts = [(rayon(z), z) for z in zs] + [(rayon(z) - 24, z) for z in reversed(zs)]
    s = p.croquis("xz", [p.poly(pts)])
    p.ligne(f"douve = revolve({s}, axis: y, angle: {360 / n - 0.55:.2f} deg)")
    p.ligne(f"autres = spin(douve, count: {n}, about: z)")
    sortie(p)
    p = Part("tonneau_fonds", "Fonds", "Oak", 700)
    for z in (45.0, 800.0):
        r = rayon(z) - 25.5
        for i in range(5):
            a, b = -r + i * 2 * r / 5 + 1.5, -r + (i + 1) * 2 * r / 5 - 1.5
            pts = [(a, -math.sqrt(max(0, r * r - a * a))), (b, -math.sqrt(max(0, r * r - b * b)))]
            haut = [(b, math.sqrt(max(0, r * r - b * b))), (a, math.sqrt(max(0, r * r - a * a)))]
            milieu = (a + b) / 2
            poly = [pts[0], (milieu, -math.sqrt(r * r - milieu ** 2)), pts[1], haut[0], (milieu, math.sqrt(r * r - milieu ** 2)), haut[1]]
            poly = [q for j, q in enumerate(poly) if j == 0 or math.dist(q, poly[j - 1]) > 2]
            if math.dist(poly[0], poly[-1]) <= 2:
                poly.pop()
            p.ajoute(f"xy({mm(z)})", [p.poly(poly)], 22)
    sortie(p)
    p = Part("tonneau_cercles", "Cercles de fer", "Iron", 7800)
    for z in (22.0, 190.0, 650.0, 818.0):
        a, b = rayon(z), rayon(z + 42)
        s = p.croquis("xz", [p.poly([(a + 0.6, z), (b + 0.6, z + 42), (b + 5, z + 42), (a + 5, z)])])
        p.ligne(f"{p.nouveau()} = revolve({s}, axis: y)")
    sortie(p)


def caisse(sortie, rng):
    lx, ly, h = 700.0, 460.0, 440.0
    p = Part("caisse_planches", "Caisse de planches", "Cypress", 510)
    for k in range(3):          # flancs
        z0, z1 = 3 + k * (h - 6) / 3, 3 + (k + 1) * (h - 6) / 3 - 6
        p.boite(-lx / 2, lx / 2, -ly / 2, -ly / 2 + 17, z0, z1)
        p.boite(-lx / 2, lx / 2, ly / 2 - 17, ly / 2, z0, z1)
        p.boite(-lx / 2, -lx / 2 + 17, -ly / 2 + 17.6, ly / 2 - 17.6, z0, z1)
        p.boite(lx / 2 - 17, lx / 2, -ly / 2 + 17.6, ly / 2 - 17.6, z0, z1)
    for i in range(4):          # couvercle et fond
        y0 = -ly / 2 + i * ly / 4 + 2.5
        p.boite(-lx / 2 - 6, lx / 2 + 6, y0, y0 + ly / 4 - 5, h - 2.5, h + 16)
        p.boite(-lx / 2 + 17.6, lx / 2 - 17.6, y0 + 0.5, y0 + ly / 4 - 6, 3, 20)
    for sx in (-1, 1):          # tasseaux d'angle, à l'extérieur
        for sy in (-1, 1):
            x0, x1 = sorted((sx * (lx / 2 - 55), sx * (lx / 2 + 2)))
            y0, y1 = sorted((sy * (ly / 2 + 0.6), sy * (ly / 2 + 17)))
            p.boite(x0, x1, y0, y1, 0, h - 3)
    for sx in (-1, 1):
        x0, x1 = sorted((sx * (lx / 2 - 58), sx * (lx / 2 + 6)))
        p.boite(x0, x1, -ly / 2 - 6, ly / 2 + 6, h + 16.6, h + 30)
    sortie(p)
    p = Part("caisse_clous", "Clous", "Iron", 7800)
    pts = []
    for sx in (-1, 1):
        for z in (40, 110, 185, 255, 330, 400):
            pts.append((sx * (lx / 2 - 27) + rng.uniform(-5, 5), z + rng.uniform(-6, 6)))
    for sy in (-1, 1):
        p.ajoute(f"xz({mm(ly / 2 + 17 if sy < 0 else -(ly / 2 + 19.5))})", [f"circle(d: 9 mm, center: {pt(x, z)})" for x, z in pts], 2.5)
    sortie(p)


def cloture(sortie, rng):
    p = Part("cloture_bois", "Clôture de pieux de cyprès")          # module de 1,8 m, poteau à gauche
    p.ajoute("xy(0)", [f"rect(110 mm, 110 mm, center: {pt(-L / 2, 0)})"], 1180)
    p.ajoute("xz(-58 mm)", [p.poly([(-L / 2 - 55, 1180.5), (-L / 2 + 55, 1180.5), (-L / 2, 1250)])], 116)
    for z in (260, 800):
        p.ajoute("xz(-18 mm)", [p.poly([(-L / 2 + 55.5, z), (L / 2 - 55.5, z + rng.uniform(-8, 8)), (L / 2 - 55.5, z + 85), (-L / 2 + 55.5, z + 85)])], 36)
    x = -L / 2 + 105
    while x < L / 2 - 60:
        w = rng.uniform(78, 108)
        w = min(w, L / 2 - 57 - x)
        h = rng.uniform(990, 1085)
        dz, pench = rng.uniform(25, 60), rng.uniform(-9, 9)
        pointe = rng.uniform(55, 90)
        p.ajoute("xz(18.5 mm)", [p.poly([(x, dz), (x + w, dz + rng.uniform(-8, 8)), (x + w + pench, h - pointe), (x + w / 2 + pench + rng.uniform(-12, 12), h), (x + pench, h - pointe + rng.uniform(-14, 14))])], 21)
        x += w + rng.uniform(18, 42)
    sortie(p)


def puits(sortie, rng):
    R = 640.0
    n = 18
    pas = 2 * math.pi / n
    p = Part("puits_brique", "Puits, margelle de brique", "Brick", 1900)

    def brique(k_decale):
        a = pas / 2 if k_decale else 0.0
        h1, h0 = pas / 2 - 6 / R, pas / 2 - 6 / (R - 110)
        pts = [(R * math.cos(a - h1), R * math.sin(a - h1)), (R * math.cos(a), R * math.sin(a)), (R * math.cos(a + h1), R * math.sin(a + h1)),
               ((R - 110) * math.cos(a + h0), (R - 110) * math.sin(a + h0)), ((R - 110) * math.cos(a - h0), (R - 110) * math.sin(a - h0))]
        return p.poly(pts)
    for d in (0, 1):                                  # le rang entier dans le croquis : une copie de fonction par assise, pas par brique
        f = p.ajoute(f"xy({mm(d * 75)})", [f"spin({brique(d)}, count: {n})"], 65)
        p.ligne(f"{p.nouveau()} = repeat({f}, count: 5, by: [0, 0, 150 mm])")
    sortie(p)
    p = Part("puits_mortier", "Puits, mortier", "Mortar", 1800)
    s = p.croquis("xz", [p.poly([(R - 102, 0), (R - 9, 0), (R - 9, 745), (R - 102, 745)])])
    p.ligne(f"fut = revolve({s}, axis: y)")
    sortie(p)
    p = Part("puits_margelle", "Puits, pierres de couronnement", "Stone", 2400)
    s = p.croquis("xz", [p.poly([(R - 150, 746), (R + 45, 746), (R + 55, 762), (R + 55, 835), (R + 30, 850), (R - 140, 850), (R - 155, 835)])])
    p.ligne(f"bloc = revolve({s}, axis: y, angle: 44.4 deg)")
    p.ligne("blocs = spin(bloc, count: 8, about: z)")
    sortie(p)
    p = Part("puits_bois", "Puits, charpente et couvercle")
    for x in (-R - 130, R + 40):
        p.boite(x, x + 90, -45, 45, 0, 2150)
    p.boite(-R - 260, R + 260, -55, 55, 2150.5, 2250)
    p.boite(-R - 39.5, R + 39.5, -80, 80, 1620, 1780)          # treuil (carré chanfreiné)
    p.ligne("treuil = chamfer(edges(f3, straight), 30 mm)")
    for s, x0 in ((-1, -R - 40), (1, R - 90)):
        p.ajoute(f"yz({mm(x0)})", [p.poly([(s * 46, 1900), (s * 46, 1975), (s * 4, 2149), (s * 4, 2100)])], 50)
    sortie(p)
    p = Part("puits_fer", "Puits, manivelle", "Iron", 7800)
    y, z = 0.0, 1700.0
    p.ligne(f"manivelle = tube(along: [{pt(R + 131, y, z)}, {pt(R + 230, y, z)}, {pt(R + 230, y, z - 260)}, {pt(R + 380, y, z - 260)}], d: 26 mm, bend: 30 mm)")
    sortie(p)
    p = Part("puits_corde", "Puits, corde", "Hemp", 1400)
    p.ajoute("xy(1140 mm)", [f"circle(d: 22 mm, center: {pt(-60, -92)})"], 560)
    p.ligne(f"spires = tube(along: helix(d: 190 mm, pitch: 27 mm, turns: 7, about: place(origin: {pt(-150, 0, 1700)}, z: [1, 0, 0], x: [0, -1, 0])), d: 22 mm)")
    sortie(p)
    p = Part("puits_seau_bois", "Seau", "Oak", 700)
    s = p.croquis("xz", [p.poly([(115, 0), (150, 300), (132, 300), (99, 0)])])
    p.ligne(f"douve = revolve({s}, axis: y, angle: 28.9 deg)")
    p.ligne("douves = spin(douve, count: 12, about: z)")
    p.ajoute("xy(14 mm)", ["circle(d: 198 mm)"], 18)
    sortie(p)
    p = Part("puits_seau_fer", "Cercles et anse du seau", "Iron", 7800)
    for z in (30, 250):
        a, b = 115 + 35 * z / 300, 115 + 35 * (z + 22) / 300
        s = p.croquis("xz", [p.poly([(a + 0.5, z), (b + 0.5, z + 22), (b + 3.5, z + 22), (a + 3.5, z)])])
        p.ligne(f"{p.nouveau()} = revolve({s}, axis: y)")
    p.ligne("anse = tube(along: spline([[-150 mm, 0, 275 mm], [-105 mm, 0, 400 mm], [0, 0, 445 mm], [105 mm, 0, 400 mm], [150 mm, 0, 275 mm]]), d: 9 mm)")
    sortie(p)
    for nom, long, demi in (("puits_toit", 640.0, 960.0),):
        a, b = Part(f"{nom}_bois", "Toit du puits, voliges"), Part(f"{nom}_bardeau", "Toit du puits, bardeaux")
        pan(a, b, long, demi, rng)
        sortie(a)
        sortie(b)


def ecrit(dossier):
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    parts = []

    def sortie(p):
        parts.append(p)
        (dossier / f"{p.nom}.part.txt").write_text(p.texte(), encoding="utf-8")
    murs(sortie, random.Random(11))
    menuiseries(sortie)
    galerie(sortie, random.Random(12))
    toits(sortie, random.Random(13))
    briques(sortie)
    r = random.Random(14)
    tonneau(sortie, r), caisse(sortie, r), cloture(sortie, r), puits(sortie, r)
    # planche de présentation : les modules rangés sur une grille, chacun à son pivot
    t = ["partdown 3", 'assembly "Kit de maison créole à galerie" {']
    groupes = {}
    for p in parts:
        cle = p.nom
        for suf in ("_bardage", "_dedans", "_cadre", "_bois", "_vitre_cassee", "_vitre", "_fer", "_bardeau", "_brique", "_mortier", "_douves", "_fonds", "_cercles", "_planches", "_clous"):
            if cle.endswith(suf):
                cle = cle[:-len(suf)]
                break
        if cle.startswith("puits"):
            cle = "puits"
        groupes.setdefault(cle, []).append(p.nom)
    places = {}
    for i, (g, noms) in enumerate(groupes.items()):
        x, y = (i % 7) * 6500.0, (i // 7) * 6500.0
        for n in noms:
            places[n] = (x, y)
    for p in parts:
        t.append(f'  use {p.nom} = part("{p.nom}.part")')
    for i, p in enumerate(parts):
        if i:
            x, y = places[p.nom]
            x0, y0 = places[parts[0].nom]
            t.append(f"  frame p{i} = place(origin: {pt(x - x0, y - y0, 0)}, z: [0, 0, 1], x: [1, 0, 0])")
            t.append(f"  joint j{i} = fixed(p{i}, {p.nom}.o, same_way: true)")
    t += ["}", ""]
    (dossier / "main.asm.txt").write_text("\n".join(t), encoding="utf-8")
    d = dossier / "design.json"
    if not d.exists():
        d.write_text('{"v":1,"createdOnFiles":{"v":1,"at":"2026-12-26T12:00:00Z"},"title":"Kit de maison créole à galerie","units":"metric","couldInjure":false,"hideNote":false,"risks":[]}\n', encoding="utf-8")
    return [p.nom for p in parts]


if __name__ == "__main__":
    noms = ecrit(sys.argv[1])
    print(len(noms), "fichiers .part")
