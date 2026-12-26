"""Zone montagneuse : bâtiments et menus ouvrages (cabanes de rondins, moulin et sa roue, chapelle, ponts, ponton, clôtures, garde-corps, panneaux, foyer),
et l'intérieur de la cabane du trappeur. Appelé par tools/montagne_export.py (lot « batis »). Repère local : façade et porte vers -y."""
import math

import bpy
import numpy as np
from mathutils import Matrix

E = None          # le module montagne_export
rng = np.random.default_rng(31)


def rz(a):
    return np.array(Matrix.Rotation(a, 3, "Z"), np.float32)


def rx(a):
    return np.array(Matrix.Rotation(a, 3, "X"), np.float32)


def ry(a):
    return np.array(Matrix.Rotation(a, 3, "Y"), np.float32)


def ton(a=0.75, b=1.15):
    v = rng.uniform(a, b)
    return (v, v * rng.uniform(0.96, 1.03), v * rng.uniform(0.93, 1.05))


def mats():
    p = E.photo
    R = dict(
        rondin=p("mt_rondin", "pine_bark", teinte=(0.95, 0.85, 0.72), echelle=1.2, mousse=0.0),
        planche=p("mt_planche", "weathered_brown_planks", echelle=1.6),
        planche_grise=p("mt_planche_grise", "wood_planks_grey", echelle=1.6),
        parquet=p("mt_parquet", "weathered_brown_planks", teinte=(0.8, 0.66, 0.5), echelle=1.3, rug=0.55),
        pierre=p("mt_pierre", "rustic_stone_wall", echelle=1.6),
        bardeau=p("mt_bardeau", "weathered_brown_planks", teinte=(0.55, 0.52, 0.5), echelle=0.9),
        tole=p("mt_tole", "rusty_corrugated_iron", echelle=1.5, rug=0.8),
        blanc=p("mt_blanc", "white_planks_clean", teinte=(1.0, 0.98, 0.93), echelle=1.6),
        toit_sombre=p("mt_toit_sombre", "weathered_brown_planks", teinte=(0.28, 0.27, 0.29), echelle=0.9),
        joint=E.uni("mt_joint", (0.30, 0.25, 0.18), rug=0.95),
        vitre=E.matiere("mt_vitre", "vitre"),
        fer=E.uni("mt_fer", (0.025, 0.022, 0.02), rug=0.45, metal=0.7),
        noir=E.uni("mt_noir", (0.006, 0.005, 0.004), rug=1.0),
        toile=E.uni("mt_toile", (0.52, 0.44, 0.30), rug=0.95),
        laine=E.uni("mt_laine", (0.22, 0.035, 0.025), rug=0.95),
        laine2=E.uni("mt_laine2", (0.04, 0.075, 0.11), rug=0.95),
        creme=E.uni("mt_creme", (0.62, 0.52, 0.34), rug=0.7),
        braise=E.uni("mt_braise", (1.0, 0.22, 0.03), rug=0.8, emis=60.0),
        flamme=E.matiere("mt_flamme", "flamme"),
        paille=E.matiere("mt_herbe", "herbe"),
    )
    return R


def rondin(m, p0, p1, r, mat, cotes=9):
    p0, p1 = np.array(p0, float), np.array(p1, float)
    pts = [p0 + (p1 - p0) * t for t in (0, 0.33, 0.66, 1.0)]
    for i in (1, 2):
        pts[i] += (rng.random(3) - 0.5) * r * 0.25
    m.tube(pts, [r * rng.uniform(0.9, 1.08) for _ in range(4)], mat, cotes, 1.2, col=ton(0.7, 1.15), bruit=0.07, rng=rng)


def mur_rondins(m, R, x0, y0, x1, y1, z0, z1, trous=()):
    """Mur de rondins d'un point à l'autre ; trous : (s0, s1, z0, z1) le long du mur (portes, fenêtres)."""
    a, b = np.array((x0, y0)), np.array((x1, y1))
    L = float(np.linalg.norm(b - a))
    d = (b - a) / L
    r = 0.135
    k = 0
    z = z0 + r
    while z < z1:
        decal = 0.0
        morceaux = [(-0.22, L + 0.22)]
        for s0, s1, h0, h1 in trous:
            if h0 - 0.1 < z < h1 + 0.1:
                nv = []
                for u, v in morceaux:
                    if s0 > u:
                        nv.append((u, min(v, s0)))
                    if s1 < v:
                        nv.append((max(u, s1), v))
                morceaux = nv
        for u, v in morceaux:
            if v - u < 0.12:
                continue
            p, q = a + d * u, a + d * v
            rondin(m, (p[0], p[1], z + decal), (q[0], q[1], z + decal), r, R["rondin"])
            p, q = a + d * max(u, 0.05), a + d * min(v, L - 0.05)          # le chinking entre deux rondins
            n = np.array((-d[1], d[0]))
            if v - u > 0.3:
                ang = math.atan2(d[1], d[0])
                c = (p + q) / 2
                half = float(np.linalg.norm(q - p)) / 2
                m.boite((c[0] - half, c[1] - 0.075, z + r * 0.78), (c[0] + half, c[1] + 0.075, z + r * 1.2), R["joint"], rot=rz(ang), col=ton(0.8, 1.1))
        z += r * 2 * 0.95
        k += 1


def toit(m, R, lx, ly, z_mur, pente, deb, mat, bardeaux=True, pignon=None):
    """Toit à deux pans, faîte le long de x ; lx, ly : demi-dimensions des murs ; deb : débord."""
    h = ly * math.tan(pente)
    for cote in (-1, 1):
        L = (ly + deb) / math.cos(pente)
        ang = cote * pente
        # volige
        yc = cote * (ly + deb) / 2
        zc = z_mur + h - math.tan(pente) * (ly + deb) / 2 - 0.02
        m.boite((-lx - deb, yc - L / 2, zc - 0.035), (lx + deb, yc + L / 2, zc + 0.01), R["planche"], rot=rx(-ang), col=ton(0.6, 0.8))
        n_rang = int(L / 0.21) + 1
        for i in range(n_rang):
            s = i * L / n_rang          # du bas vers le faîte
            y = cote * (ly + deb - (s + 0.17) * math.cos(pente))
            z = z_mur + h - math.tan(pente) * abs(y) + 0.035
            x = -lx - deb
            while x < lx + deb - 0.02:
                w = rng.uniform(0.14, 0.30) if bardeaux else 0.9
                w = min(w, lx + deb - x)
                lg = 0.36 if bardeaux else 0.30
                m.boite((x + 0.006, y - lg / 2, z - 0.012), (x + w - 0.006, y + lg / 2, z + 0.012 + rng.uniform(0, 0.012)), mat, rot=rx(-ang + cote * 0.06 + rng.uniform(-0.015, 0.015)), col=ton(0.65, 1.3))
                x += w
    rondin(m, (-lx - deb, 0, z_mur + h + 0.05), (lx + deb, 0, z_mur + h + 0.05), 0.07, R["rondin"])
    # pignons en planches verticales
    for x in (-lx, lx):
        u = -ly
        while u < ly - 0.02:
            w = min(rng.uniform(0.16, 0.26), ly - u)
            haut = z_mur + h - math.tan(pente) * min(abs(u), abs(u + w)) - 0.03
            m.boite((x - 0.04, u + 0.008, z_mur - 0.1), (x + 0.04, u + w - 0.008, haut), pignon or R["planche"], col=ton(0.6, 1.1))
            u += w
    return h


def fenetre(m, R, cx, cy, cz, w, h, ang, lumiere=True, volets=False, cadre=None):
    """Fenêtre à petits carreaux dans un mur dont la face extérieure regarde (sin ang, -cos ang)."""
    Q = rz(ang)
    c = np.array((cx, cy, cz), np.float32)

    def b(a_, b_, mat, col=None):
        m.boite(tuple(c + a_), tuple(c + b_), mat, rot=Q, centre=c, col=col)
    cad = cadre or R["planche_grise"]
    for s in (-1, 1):
        b(np.array((s * w / 2 - 0.05, -0.17, -h / 2 - 0.05)), np.array((s * w / 2 + 0.05, 0.10, h / 2 + 0.05)), cad)
        b(np.array((-w / 2 - 0.09, -0.18, s * h / 2 - 0.05)), np.array((w / 2 + 0.09, 0.12, s * h / 2 + 0.05)), cad)
    b(np.array((-0.018, -0.05, -h / 2)), np.array((0.018, 0.0, h / 2)), cad)
    b(np.array((-w / 2, -0.05, -0.018)), np.array((w / 2, 0.0, 0.018)), cad)
    b(np.array((-w / 2, -0.03, -h / 2)), np.array((w / 2, -0.02, h / 2)), R["vitre"])
    if volets:
        for s in (-1, 1):
            for i in range(3):
                x = s * (w / 2 + 0.09 + i * w / 6)
                b(np.array((min(x, x + s * w / 6) + 0.004, -0.19, -h / 2)), np.array((max(x, x + s * w / 6) - 0.004, -0.16, h / 2)), R["planche"], ton(0.5, 0.9))


def porte(m, R, x, y, z, w, h, ouverte=0.0, mat=None):
    """Porte en planches, gonds à gauche, ouverte vers l'intérieur d'un angle donné."""
    mat = mat or R["planche"]
    Q = rz(ouverte)
    gond = np.array((x - w / 2, y, z), np.float32)
    n = 5
    for i in range(n):
        a = gond + (i * w / n + 0.004, -0.02, 0.02)
        b = gond + ((i + 1) * w / n - 0.004, 0.02, h - 0.02)
        m.boite(tuple(a), tuple(b), mat, rot=Q, centre=gond, col=ton(0.6, 1.0))
    for zz in (0.3, h - 0.3):
        m.boite(tuple(gond + (0.02, -0.05, zz - 0.05)), tuple(gond + (w - 0.04, -0.02, zz + 0.05)), mat, rot=Q, centre=gond, col=ton(0.5, 0.7))
    m.boite(tuple(gond + (w - 0.14, -0.08, 1.0)), tuple(gond + (w - 0.08, -0.04, 1.06)), R["fer"], rot=Q, centre=gond)


FLAMMES = None          # les flammes : un maillage à part (matériau additif, sans Nanite)


def cheminee(m, R, x, y, z0, z1, large=1.5, prof=0.75, foyer=True, sens=1):
    """Cheminée de pierres sur un pignon ; x : face du mur ; sens : +1 si la pièce est du côté +x."""
    # corps extérieur en pierres posées une à une
    z = z0
    while z < z1:
        hp = rng.uniform(0.16, 0.30)
        ray = large / 2 if z < 2.0 else (large / 2 - (z - 2.0) * 0.35 if z < 3.0 else large / 2 - 0.35)
        dp = prof if z < 2.6 else prof * 0.75
        u = -ray
        while u < ray - 0.05:
            w = min(rng.uniform(0.2, 0.48), ray - u)
            sail = rng.uniform(0, 0.05)
            xa, xb = sorted((x - sens * (dp + sail), x))
            m.boite((xa, y + u + 0.01, z + 0.008), (xb, y + u + w - 0.01, z + hp - 0.008), R["pierre"], col=ton(0.7, 1.2))
            u += w
        z += hp
    m.boite((min(x - sens * prof * 0.8, x - sens * 0.05), y - large / 2 + 0.3, z), (max(x - sens * prof * 0.8, x - sens * 0.05), y + large / 2 - 0.3, z + 0.1), R["pierre"], col=ton(0.6, 0.8))
    if not foyer:
        return
    # foyer intérieur : jambages, linteau de poutre, âtre et feu
    xi = x + sens * 0.16

    def bx(a, b, c, d, e, f, mat, col=None):
        xa, xb = sorted((xi + sens * a, xi + sens * b))
        m.boite((xa, y + c, d), (xb, y + e, f), mat, col=col)
    for s in (-1, 1):
        zz = 0.3
        while zz < 1.25:
            hp = rng.uniform(0.14, 0.24)
            bx(-0.05, 0.42 + rng.uniform(0, 0.04), s * 0.55 - 0.16, zz, s * 0.55 + 0.16, min(zz + hp, 1.25) - 0.01, R["pierre"], ton(0.65, 1.2))
            zz += hp
    bx(-0.05, 0.55, -0.85, 1.25, 0.85, 1.45, R["rondin"], (0.55, 0.5, 0.45))
    zz = 1.45
    while zz < 2.9:
        hp = rng.uniform(0.18, 0.3)
        u = -0.62
        while u < 0.6:
            w = min(rng.uniform(0.2, 0.45), 0.62 - u)
            bx(-0.05, 0.30 + rng.uniform(0, 0.04), u + 0.01, zz, u + w - 0.01, zz + hp - 0.012, R["pierre"], ton(0.65, 1.2))
            u += w
        zz += hp
    bx(-0.05, 0.02, -0.42, 0.3, 0.42, 1.25, R["noir"])
    bx(0.0, 0.75, -0.8, 0.28, 0.8, 0.36, R["pierre"], (0.7, 0.68, 0.66))
    for i, (du, dz, a) in enumerate(((-0.15, 0.43, 0.3), (0.12, 0.44, -0.35), (0.0, 0.52, 0.05))):
        rondin(m, (xi + sens * 0.14 - 0.05, y + du - 0.28 * math.sin(a + 1.57), dz), (xi + sens * 0.24, y + du + 0.28 * math.sin(a + 1.57), dz), 0.055, R["rondin"], 7)
    for i in range(26):
        px, py = xi + sens * rng.uniform(0.04, 0.34), y + rng.uniform(-0.26, 0.26)
        s = rng.uniform(0.015, 0.04)
        m.boite((px - s, py - s, 0.36), (px + s, py + s, 0.36 + s), R["braise"])
    for i in range(9):          # les flammes : des lames croisées
        px, py = xi + sens * rng.uniform(0.12, 0.26), y + rng.uniform(-0.2, 0.2)
        hf, wf, a = rng.uniform(0.18, 0.42), rng.uniform(0.05, 0.11), rng.uniform(0, 3.14)
        c, s = math.cos(a) * wf, math.sin(a) * wf
        V = [(px - c, py - s, 0.42), (px + c, py + s, 0.42), (px + rng.uniform(-0.04, 0.04), py + rng.uniform(-0.04, 0.04), 0.42 + hf)]
        FLAMMES.ajoute(V, [(0, 1, 2)], [((0, 1), (1, 1), (0.5, 0))], R["flamme"])


def meuble(m, nom, pos, ang=0.0, ech=1.0, col=(1, 1, 1)):
    """Un meuble de Poly Haven (assets/interieurs), posé au sol en pos."""
    f = E.A / "interieurs" / "models" / nom / f"{nom}.gltf"
    if not f.exists():
        f = next((E.A / "interieurs").rglob(f"{nom}.gltf"), None)
    if not f:
        E.log("meuble absent :", nom)
        return 0.0
    objs = E.importe_gltf(f)
    tout = np.concatenate([o[0] for o in objs.values()])
    centre = np.array(((tout[:, 0].min() + tout[:, 0].max()) / 2, (tout[:, 1].min() + tout[:, 1].max()) / 2, tout[:, 2].min()), np.float32)
    for V, F, UV, mi, mg in objs.values():
        V = (V - centre) * ech @ rz(ang).T + np.array(pos, np.float32)
        for k, mm in enumerate(mg):
            sel = mi == k
            if sel.any():
                used, Fr = np.unique(F[sel], return_inverse=True)
                mat = E.mat_gltf(mm, "mt_m", "tex", teinte=[1, 1, 1], zoom=1.0, mousse=0.0, rug=1.0)
                m.ajoute(V[used], Fr.reshape(-1, 3), UV[sel], mat, col)
    return float(tout[:, 2].max() - tout[:, 2].min()) * ech


def cabane(R, nom, graine, interieur):
    global rng
    rng = np.random.default_rng(graine)
    m = E.M()
    lx, ly, zs, zm = 3.0, 2.4, 0.3, 2.85
    # soubassement de pierres sèches
    for cx, cy, dx, dy in ((0, -ly, lx + 0.15, 0.16), (0, ly, lx + 0.15, 0.16), (-lx, 0, 0.16, ly), (lx, 0, 0.16, ly)):
        u = -max(dx, dy)
        while u < max(dx, dy):
            w = rng.uniform(0.25, 0.55)
            a = (cx + u, cy - dy, -0.25) if dx > dy else (cx - dx, cy + u, -0.25)
            b = (cx + min(u + w - 0.02, dx), cy + dy, zs - 0.02) if dx > dy else (cx + dx, cy + min(u + w - 0.02, dy), zs - 0.02)
            m.boite(a, b, R["pierre"], col=ton(0.6, 1.1))
            u += w
    u = -ly + 0.05          # plancher
    while u < ly - 0.05:
        w = min(0.2, ly - 0.05 - u)
        m.boite((-lx + 0.05, u + 0.004, zs - 0.05), (lx - 0.05, u + w - 0.004, zs), R["parquet"], col=ton(0.7, 1.2))
        u += w
    porte_s = (lx + 0.35, lx + 1.45)          # le long de la façade, depuis le coin gauche
    mur_rondins(m, R, -lx, -ly, lx, -ly, zs, zm, [(porte_s[0], porte_s[1], 0, zs + 2.1), (1.1, 2.2, zs + 0.95, zs + 1.85)])
    mur_rondins(m, R, lx, -ly, lx, ly, zs + 0.13, zm, [(1.9, 2.9, zs + 0.95, zs + 1.85)])
    mur_rondins(m, R, lx, ly, -lx, ly, zs, zm, [(1.6, 2.6, zs + 1.0, zs + 1.85)])
    mur_rondins(m, R, -lx, ly, -lx, -ly, zs + 0.13, zm, [(ly - 0.85 - 0.45, ly - 0.85 + 0.45, 0, 1.3)])
    fenetre(m, R, -lx + 1.65, -ly, zs + 1.4, 1.0, 0.85, 0.0, volets=True)
    fenetre(m, R, lx, -ly + 2.4, zs + 1.4, 0.9, 0.85, math.pi / 2)
    fenetre(m, R, lx - 2.1, ly, zs + 1.42, 0.9, 0.8, math.pi)
    px = (porte_s[0] + porte_s[1]) / 2 - lx
    for s in (-1, 1):
        m.boite((px + s * 0.58 - 0.05, -ly - 0.17, zs), (px + s * 0.58 + 0.05, -ly + 0.17, zs + 2.12), R["planche_grise"])
    m.boite((px - 0.68, -ly - 0.18, zs + 2.1), (px + 0.68, -ly + 0.18, zs + 2.24), R["planche_grise"])
    porte(m, R, px, -ly + 0.14, zs, 1.04, 2.08, 1.75 if interieur else 0.0)
    h = toit(m, R, lx, ly, zm, math.radians(36), 0.45, R["bardeau"])
    for x in (-2.0, 0.0, 2.0):          # entraits apparents
        rondin(m, (x, -ly, zm - 0.02), (x, ly, zm - 0.02), 0.09, R["rondin"])
    cheminee(m, R, -lx, 0.85, -0.25, zm + h + 0.55, foyer=interieur, sens=1)
    # galerie : plancher, poteaux, appentis, rambarde
    u = -ly - 1.75
    while u < -ly - 0.14:
        m.boite((-lx - 0.1, u + 0.008, zs - 0.09), (lx + 0.1, min(u + 0.2, -ly - 0.14) - 0.008, zs - 0.03), R["planche_grise"], col=ton(0.6, 1.1))
        u += 0.2
    for x in (-lx, -1.0, px + 0.85, lx):
        rondin(m, (x, -ly - 1.65, -0.3), (x, -ly - 1.65, 2.35), 0.085, R["rondin"])
    rondin(m, (-lx - 0.3, -ly - 1.65, 2.38), (lx + 0.3, -ly - 1.65, 2.38), 0.085, R["rondin"])
    for i in range(10):
        y = -ly - 1.95 + i * 0.2
        z = 2.45 + i * 0.062
        x = -lx - 0.35
        while x < lx + 0.33:
            w = min(rng.uniform(0.15, 0.3), lx + 0.35 - x)
            m.boite((x + 0.006, y - 0.13, z), (x + w - 0.006, y + 0.13, z + 0.022), R["bardeau"], rot=rx(0.30), col=ton(0.65, 1.3))
            x += w
    for x0, x1 in ((-lx, -1.0), (px + 0.85, lx)):
        rondin(m, (x0, -ly - 1.65, 1.15), (x1, -ly - 1.65, 1.15), 0.05, R["rondin"], 7)
        rondin(m, (x0, -ly - 1.65, 0.7), (x1, -ly - 1.65, 0.7), 0.04, R["rondin"], 6)
    m.boite((px - 0.7, -ly - 2.15, -0.1), (px + 0.7, -ly - 1.75, 0.1), R["pierre"], col=ton(0.6, 0.9))
    # bûcher contre le pignon droit
    for k in range(5):
        for i in range(11 - k):
            y = -1.6 + i * 0.2 + k * 0.1
            rondin(m, (lx + 0.22, y, 0.09 + k * 0.165), (lx + 0.75 + rng.uniform(-0.04, 0.04), y, 0.09 + k * 0.165), 0.092, R["rondin"], 7)
    # tonneau et banc sur la galerie
    m.tube([(-2.4, -ly - 0.6, zs - 0.03), (-2.4, -ly - 0.6, zs + 0.4), (-2.4, -ly - 0.6, zs + 0.8)], [0.27, 0.34, 0.27], R["planche"], 14, 1.0, col=ton(0.5, 0.8))
    for zz in (0.1, 0.68):
        m.tube([(-2.4, -ly - 0.6, zs + zz - 0.03), (-2.4, -ly - 0.6, zs + zz + 0.02)], [0.325, 0.325], R["fer"], 14, bout=False)
    m.boite((-1.55, -ly - 0.55, zs + 0.38), (-0.4, -ly - 0.2, zs + 0.45), R["planche"], col=ton(0.6, 0.9))
    for x in (-1.45, -0.5):
        m.boite((x - 0.04, -ly - 0.5, zs - 0.03), (x + 0.04, -ly - 0.25, zs + 0.38), R["planche"], col=ton(0.5, 0.8))
    if interieur:
        interieur_cabane(m, R, lx, ly, zs, zm)
    E.fait(m, nom, lisse=False)


def chaise(m, R, x, y, z, ang):
    """Chaise paillée de campagne : quatre montants tournés, dossier à trois barreaux ; assise tournée vers +y avant rotation."""
    def q(a, b, h):
        v = rz(ang) @ np.array((a, b, 0))
        return (x + v[0], y + v[1], z + h)
    for sx in (-0.2, 0.2):
        m.tube([q(sx, 0.18, 0), q(sx, 0.18, 0.45)], 0.024, R["rondin"], 8)
        m.tube([q(sx, -0.18, 0), q(sx, -0.19, 0.46), q(sx, -0.24, 0.95)], [0.026, 0.026, 0.02], R["rondin"], 8)
    for h in (0.18,):
        for a, b in (((-0.2, 0.18), (0.2, 0.18)), ((-0.2, -0.18), (-0.2, 0.18)), ((0.2, -0.18), (0.2, 0.18))):
            m.tube([q(*a, h), q(*b, h)], 0.014, R["rondin"], 6)
    for h, d in ((0.62, -0.205), (0.75, -0.22), (0.89, -0.236)):
        m.tube([q(-0.2, d, h), q(0, d - 0.02, h + 0.01), q(0.2, d, h)], 0.018, R["planche"], 6)
    m.boite((x - 0.21, y - 0.2, z + 0.43), (x + 0.21, y + 0.2, z + 0.47), R["toile"], rot=rz(ang))


def interieur_cabane(m, R, lx, ly, zs, zm):
    meuble(m, "Rockingchair_01", (-1.55, -0.25, zs), 2.0)
    meuble(m, "WoodenTable_01", (0.9, -0.55, zs), 0.15, 0.85)
    chaise(m, R, 0.15, -0.5, zs, 1.45)
    chaise(m, R, 1.05, 0.2, zs, -0.15)
    meuble(m, "vintage_oil_lamp", (0.9, -0.55, zs + 0.66), 0.4, 1.0)
    meuble(m, "brass_goblets", (1.2, -0.75, zs + 0.66), 0.8)
    meuble(m, "wooden_candlestick", (0.55, -0.35, zs + 0.66), 0.0)
    meuble(m, "wicker_basket_01", (-2.45, -0.45, zs), 0.7)
    meuble(m, "wooden_stool_01", (-1.95, 1.75, zs), 0.3)
    meuble(m, "treasure_chest", (2.55, -0.1, zs), -math.pi / 2, 0.85)
    meuble(m, "vintage_suitcase", (2.5, -0.9, zs), -1.2)
    meuble(m, "ceramic_vase_01", (-1.0, ly - 0.32, zs + 1.55), 0.0, 0.8)
    meuble(m, "brass_vase_02", (-0.55, ly - 0.3, zs + 1.55), 0.0, 0.8)
    meuble(m, "book_encyclopedia_set_01", (-2.0, ly - 0.3, zs + 1.55), math.pi)
    meuble(m, "mantel_clock_01", (-2.5, 0.85, 1.46), math.pi / 2, 0.8)
    meuble(m, "brass_candleholders", (-2.45, 0.35, 1.46), math.pi / 2, 0.55)
    # étagères au mur du fond, avec bocaux
    for z in (zs + 1.53, zs + 1.95):
        m.boite((-2.55, ly - 0.45, z - 0.025), (-0.2, ly - 0.14, z), R["planche"], col=ton(0.7, 1.0))
        for x in (-2.45, -0.3):
            m.boite((x - 0.02, ly - 0.4, z - 0.2), (x + 0.02, ly - 0.14, z - 0.025), R["planche"], col=ton(0.5, 0.8))
    for i in range(7):
        x = -2.3 + i * 0.3
        hb, rb = rng.uniform(0.14, 0.24), rng.uniform(0.055, 0.085)
        mat = (R["toile"], R["creme"], R["laine2"], R["pierre"])[i % 4]
        m.tube([(x, ly - 0.3, zs + 1.95), (x, ly - 0.3, zs + 1.95 + hb * 0.8), (x, ly - 0.3, zs + 1.95 + hb)], [rb, rb, rb * 0.55], mat, 12, 0.5)
    # le lit : cadre de rondins, paillasse, couverture à plis, oreiller
    x0, x1, y0, y1 = 0.75, 2.75, 1.05, 2.15
    for x in (x0, x1):
        for y in (y0, y1):
            rondin(m, (x, y, zs), (x, y, zs + (0.95 if x == x1 else 0.62)), 0.065, R["rondin"], 8)
    for y in (y0, y1):
        rondin(m, (x0, y, zs + 0.3), (x1, y, zs + 0.3), 0.05, R["rondin"], 7)
    rondin(m, (x1, y0, zs + 0.8), (x1, y1, zs + 0.8), 0.05, R["rondin"], 7)
    m.boite((x0 + 0.05, y0 + 0.05, zs + 0.28), (x1 - 0.05, y1 - 0.05, zs + 0.46), R["toile"])
    nu, nv = 34, 26          # couverture : grille drapée qui retombe sur les côtés
    U, V_ = np.meshgrid(np.linspace(0, 1, nu), np.linspace(0, 1, nv))
    X = x0 + 0.02 + U * (x1 - x0 - 0.52)
    Yy = y0 - 0.14 + V_ * (y1 - y0 + 0.2)
    hors = np.maximum(y0 + 0.02 - Yy, 0) + np.maximum(Yy - (y1 - 0.02), 0)
    Z = zs + 0.49 - hors * 2.2 + 0.012 * np.sin(U * 23 + V_ * 9) + 0.015 * np.sin(V_ * 31 - U * 7) + 0.02 * np.sin(U * 6) * np.sin(V_ * 4)
    Yy = np.where(Yy < y0, y0 - 0.02 - (y0 - Yy) * 0.2, Yy)
    Vv = np.stack([X.ravel(), Yy.ravel(), Z.ravel()], 1)
    idx = np.arange(nu * nv).reshape(nv, nu)
    a, b, c, d = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()
    F = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
    bande = ((np.floor(Vv[F].mean(1)[:, 0] / 0.11) % 5) == 0)
    for mat, sel in ((R["laine"], ~bande), (R["creme"], bande)):
        m.ajoute(Vv, F[sel], None, mat)
    m.boite((x1 - 0.45, y0 + 0.15, zs + 0.45), (x1 - 0.1, y1 - 0.15, zs + 0.58), R["creme"])
    # tapis tressé, marmite, tisonnier, patères et manteau, plantes qui sèchent
    for i in range(14):
        r = 0.06 + i * 0.062
        pts = [(-0.75 + r * 1.3 * math.cos(a), 0.15 + r * math.sin(a), zs + 0.008) for a in np.linspace(0, 6.2832, 40)]
        m.tube(pts, 0.031, (R["laine"], R["toile"], R["laine2"], R["toile"])[i % 4], 6, bout=False)
    m.tube([(-2.35, 0.55, 0.36), (-2.35, 0.55, 0.44), (-2.35, 0.55, 0.6), (-2.35, 0.55, 0.68)], [0.09, 0.16, 0.16, 0.11], R["fer"], 14)
    for i in range(9):
        x = -0.1 + i * 0.13
        for k in range(14):
            a = rng.uniform(0, 6.28)
            p0 = np.array((x, ly - 0.45 + rng.uniform(-0.03, 0.03), zm - 0.12))
            p1 = p0 + (math.cos(a) * 0.07, math.sin(a) * 0.05, -rng.uniform(0.18, 0.36))
            m.tube([p0, p1], [0.004, 0.012], R["paille"], 3, col=(0.30, 0.24, 0.09), bout=False)
    for k, mat in enumerate((R["laine2"], R["toile"])):
        x = -lx + 0.2 + 0 * k
        y = -1.3 - k * 0.55
        m.tube([(-lx + 0.14, y, zs + 1.75), (-lx + 0.26, y, zs + 1.78)], 0.02, R["planche"], 6)
        m.tube([(-lx + 0.24, y, zs + 1.74), (-lx + 0.25, y, zs + 1.45), (-lx + 0.27, y, zs + 0.95)], [0.05, 0.17, 0.2], mat, 9)


def moulin(R):
    global rng
    rng = np.random.default_rng(41)
    m = E.M()
    lx, ly, z1, z2 = 3.3, 4.0, 3.0, 5.4
    # rez-de-chaussée en pierres
    for x0, y0, x1, y1 in ((-lx, -ly, lx, -ly), (lx, -ly, lx, ly), (lx, ly, -lx, ly), (-lx, ly, -lx, -ly)):
        a, b = np.array((x0, y0)), np.array((x1, y1))
        L = float(np.linalg.norm(b - a))
        d = (b - a) / L
        z = -1.2
        while z < z1:
            hp = rng.uniform(0.18, 0.34)
            u = 0.0
            while u < L - 0.02:
                w = min(rng.uniform(0.3, 0.7), L - u)
                if not (y0 == y1 == -ly and lx - 0.75 < u + w / 2 < lx + 0.75 and 0 < z < 2.2):
                    c = a + d * (u + w / 2)
                    m.boite((c[0] - w / 2 + 0.01, c[1] - 0.2 - rng.uniform(0, 0.04), z + 0.008), (c[0] + w / 2 - 0.01, c[1] + 0.2, min(z + hp, z1) - 0.008), R["pierre"],
                            rot=rz(math.atan2(d[1], d[0])), col=ton(0.65, 1.2))
                u += w
            z += hp
        u = 0.0          # étage en planches verticales
        while u < L - 0.02:
            w = min(rng.uniform(0.18, 0.3), L - u)
            c = a + d * (u + w / 2)
            m.boite((c[0] - w / 2 + 0.008, c[1] - 0.06, z1), (c[0] + w / 2 - 0.008, c[1] + 0.06, z2), R["planche_grise"], rot=rz(math.atan2(d[1], d[0])), col=ton(0.6, 1.15))
            u += w
    porte(m, R, 0, -ly, 0.0, 1.4, 2.15, 0.0)
    m.boite((-0.95, -ly - 0.25, 2.18), (0.95, -ly + 0.2, 2.42), R["rondin"], col=(0.6, 0.55, 0.5))
    for x, z in ((-1.9, 1.6), (1.9, 1.6), (-1.7, 4.3), (1.7, 4.3), (0, 4.3)):
        fenetre(m, R, x, -ly - 0.08, z, 0.8, 0.9, 0.0)
    for y in (-2.0, 2.0):
        fenetre(m, R, -lx - 0.08, y, 4.3, 0.8, 0.9, -math.pi / 2)
        fenetre(m, R, lx + 0.08, y, 4.3, 0.8, 0.9, math.pi / 2)
    # toit de tôle, faîte le long de y
    avant = (len(m.V),)
    toit(m, R, ly, lx, z2, math.radians(34), 0.5, R["tole"], bardeaux=False, pignon=R["planche_grise"])
    for i in range(avant[0], len(m.V)):
        m.V[i] = m.V[i] @ rz(math.pi / 2).T
    # auvent devant la porte, sacs et meules de pierre
    m.boite((-1.3, -ly - 1.2, 2.55), (1.3, -ly - 0.1, 2.62), R["planche"], rot=rx(0.22), col=ton(0.6, 0.9))
    for i, (x, y) in enumerate(((-2.4, -ly - 0.6), (-2.0, -ly - 0.75), (-2.25, -ly - 0.55))):
        z = 0.0 if i < 2 else 0.5
        m.tube([(x, y, z), (x, y, z + 0.2), (x, y, z + 0.42), (x, y, z + 0.52)], [0.18, 0.24, 0.17, 0.05], R["toile"], 10, bruit=0.15, rng=rng)
    for k, (x, y, a) in enumerate(((2.3, -ly - 0.45, 0.25), (2.9, -ly - 0.35, 0.45))):
        c = np.array((x, y, 0.62))
        d = rx(a) @ np.array((0, 0.2, 0))
        m.tube([c - d / 2, c + d / 2], 0.62, R["pierre"], 24, 1.0, col=(0.75, 0.72, 0.68))
    # l'arbre de la roue
    m.tube([(lx, 0, 1.55), (lx + 2.2, 0, 1.55)], 0.16, R["rondin"], 10)
    m.boite((lx + 1.95, -0.3, -1.6), (lx + 2.25, 0.3, 1.45), R["pierre"], col=ton(0.6, 0.9))
    E.fait(m, "mt_moulin", lisse=False)

    m = E.M()          # la roue, centrée sur son axe (x)
    n, Rr = 22, 1.9
    for x in (-0.5, 0.5):
        for i in range(n):
            a = i / n * 6.2832
            c = np.array((x, Rr * math.cos(a), Rr * math.sin(a)))
            m.boite(tuple(c - (0.06, 0.29, 0.09)), tuple(c + (0.06, 0.29, 0.09)), R["planche"], rot=rx(a + math.pi / 2), col=ton(0.45, 0.75))
        for i in range(8):
            a = i / 8 * 6.2832
            m.tube([(x, 0.12 * math.cos(a), 0.12 * math.sin(a)), (x, Rr * math.cos(a), Rr * math.sin(a))], 0.06, R["planche"], 6, col=ton(0.45, 0.8))
    for i in range(n):
        a = (i + 0.5) / n * 6.2832
        c = np.array((0, (Rr + 0.12) * math.cos(a), (Rr + 0.12) * math.sin(a)))
        m.boite(tuple(c - (0.56, 0.22, 0.025)), tuple(c + (0.56, 0.22, 0.025)), R["planche_grise"], rot=rx(a), col=ton(0.4, 0.8))
    m.tube([(-0.65, 0, 0), (0.65, 0, 0)], 0.22, R["fer"], 12)
    E.fait(m, "mt_moulin_roue", lisse=False)


def chapelle(R):
    global rng
    rng = np.random.default_rng(51)
    m = E.M()
    lx, ly, zm = 2.9, 4.4, 3.9
    for x in (-1, 1):          # soubassement
        m.boite((x * lx - 0.2, -ly - 0.1, -0.5), (x * lx + 0.2, ly + 0.1, 0.4), R["pierre"])
    m.boite((-lx, -ly - 0.2, -0.5), (lx, -ly + 0.2, 0.4), R["pierre"])
    m.boite((-lx, ly - 0.2, -0.5), (lx, ly + 0.2, 0.4), R["pierre"])
    z = 0.4
    while z < zm:          # clins à recouvrement
        hp = 0.17
        t = ton(0.9, 1.05)
        for y in (-ly, ly):
            m.boite((-lx - 0.02, y - 0.07, z), (lx + 0.02, y + 0.07, min(z + hp + 0.02, zm)), R["blanc"], rot=rx(0.09 if y > 0 else -0.09), col=t)
        for x in (-lx, lx):
            m.boite((x - 0.07, -ly - 0.02, z), (x + 0.07, ly + 0.02, min(z + hp + 0.02, zm)), R["blanc"], rot=ry(-0.09 if x > 0 else 0.09), col=t)
        z += hp
    for x in (-lx, lx):
        for y in (-ly, ly):
            m.boite((x - 0.12, y - 0.12, 0.4), (x + 0.12, y + 0.12, zm), R["blanc"])
    for x in (-lx - 0.08, lx + 0.08):
        for y in (-2.4, 0.0, 2.4):
            fenetre(m, R, x, y, 2.2, 0.85, 1.8, math.copysign(math.pi / 2, x), cadre=R["blanc"])
    avant = len(m.V)
    toit(m, R, ly, lx, zm, math.radians(45), 0.4, R["toit_sombre"], pignon=R["blanc"])
    for i in range(avant, len(m.V)):
        m.V[i] = m.V[i] @ rz(math.pi / 2).T
    # clocher sur l'entrée
    y = -ly + 0.2
    for i, (d, z0, z1) in enumerate(((1.25, 0.4, 6.9), (1.0, 6.9, 8.6))):
        zz = z0
        while zz < z1:
            m.boite((-d, y - d - 0.35 * (i == 0), zz), (d, y + d - 0.35 * (i == 0), min(zz + 0.19, z1)), R["blanc"], col=ton(0.9, 1.05))
            zz += 0.17
    for d, zz in ((1.4, 6.85), (1.15, 8.55)):
        m.boite((-d, y - d - 0.1, zz), (d, y + d - 0.1, zz + 0.14), R["blanc"])
    for x, yy, a in ((0, y - 1.02, 0.0), (1.02, y, math.pi / 2), (-1.02, y, -math.pi / 2)):
        m.boite((x - 0.3, yy - 0.03, 7.4), (x + 0.3, yy + 0.03, 8.2), R["noir"], rot=rz(a))
    base = np.array((0, y, 8.68))
    coins = [(-1.05, -1.05), (1.05, -1.05), (1.05, 1.05), (-1.05, 1.05)]
    for i in range(4):
        a, b = coins[i], coins[(i + 1) % 4]
        V = [base + (a[0], a[1], 0), base + (b[0], b[1], 0), base + (0, 0, 3.4)]
        m.ajoute(V, [(0, 1, 2)], [((0, 0), (2, 0), (1, 3))], R["toit_sombre"], (0.8, 0.8, 0.8))
    m.boite((-0.04, y - 0.04, 12.0), (0.04, y + 0.04, 12.9), R["fer"])
    m.boite((-0.28, y - 0.03, 12.55), (0.28, y + 0.03, 12.63), R["fer"])
    porte(m, R, -0.55, -ly - 0.6, 0.4, 1.08, 2.4, 0.0)
    porte(m, R, 0.55, -ly - 0.6, 0.4, 1.08, 2.4, 0.0)
    m.boite((-1.3, -ly - 0.75, 2.8), (1.3, -ly - 0.55, 2.98), R["blanc"])
    fenetre(m, R, 0, -ly - 0.7, 5.0, 0.8, 1.1, 0.0, cadre=R["blanc"])
    for i in range(3):
        m.boite((-1.5 + i * 0.1, -ly - 1.9 + i * 0.35, -0.3), (1.5 - i * 0.1, -ly - 0.55, 0.14 + i * 0.13), R["pierre"], col=ton(0.7, 1.0))
    E.fait(m, "mt_chapelle", lisse=False)


def ouvrages(R):
    global rng
    rng = np.random.default_rng(61)
    m = E.M()          # pont : 10 m le long de x, tablier à z = 0
    for y in (-0.85, 0.85):
        rondin(m, (-5, y, -0.22), (5, y, -0.22), 0.17, R["rondin"], 12)
    x = -5.0
    while x < 4.95:
        w = rng.uniform(0.2, 0.3)
        m.boite((x + 0.012, -1.15 - rng.uniform(0, 0.08), -0.07), (min(x + w, 5.0) - 0.012, 1.15 + rng.uniform(0, 0.08), 0.0), R["planche_grise"], col=ton(0.6, 1.2))
        x += w
    for y in (-1.05, 1.05):
        for x in (-4.8, -2.4, 0.0, 2.4, 4.8):
            rondin(m, (x, y, -0.35), (x, y, 1.02), 0.065, R["rondin"], 8)
        rondin(m, (-4.9, y, 0.98), (4.9, y, 0.98), 0.06, R["rondin"], 8)
        rondin(m, (-4.9, y, 0.55), (4.9, y, 0.55), 0.045, R["rondin"], 6)
    E.fait(m, "mt_pont", lisse=False)

    m = E.M()          # ponton : de la rive (x = 0) vers le lac (+x)
    x = -1.5
    while x < 9.0:
        w = rng.uniform(0.18, 0.26)
        demi = 1.6 if x > 6.4 else 0.85
        m.boite((x + 0.012, -demi - rng.uniform(0, 0.05), -0.06), (x + w - 0.012, demi + rng.uniform(0, 0.05), 0.0), R["planche_grise"], col=ton(0.55, 1.2))
        x += w
    for y in (-0.7, 0.7):
        rondin(m, (-1.5, y, -0.14), (9.0, y, -0.14), 0.09, R["rondin"])
    for x, y in ((0.5, 0.75), (0.5, -0.75), (3.2, 0.75), (3.2, -0.75), (6.0, 0.75), (6.0, -0.75), (6.6, 1.5), (6.6, -1.5), (8.9, 1.5), (8.9, -1.5)):
        rondin(m, (x, y, -3.0), (x, y, 0.12 if x < 6.5 else 0.5), 0.11, R["rondin"])
    E.fait(m, "mt_ponton", lisse=False)

    m = E.M()          # clôture à lisses fendues, 3 m
    for x in (-1.5, 1.5):
        rondin(m, (x, 0.0, -0.3), (x + rng.uniform(-0.05, 0.05), rng.uniform(-0.04, 0.04), 1.2), 0.075, R["rondin"], 7)
    for z in (0.45, 0.78, 1.08):
        rondin(m, (-1.6, 0.08, z + rng.uniform(-0.05, 0.05)), (1.6, -0.08, z + rng.uniform(-0.07, 0.07)), 0.055, R["rondin"], 6)
    E.fait(m, "mt_cloture", lisse=False)

    m = E.M()          # garde-corps du belvédère, 2,4 m
    for x in (-1.2, 1.2):
        rondin(m, (x, 0, -0.5), (x, 0, 1.08), 0.09, R["rondin"], 10)
    rondin(m, (-1.3, 0, 1.02), (1.3, 0, 1.02), 0.075, R["rondin"], 10)
    rondin(m, (-1.2, 0, 0.55), (1.2, 0, 0.55), 0.055, R["rondin"], 8)
    E.fait(m, "mt_garde", lisse=False)

    m = E.M()          # banc de demi-tronc
    m.boite((-0.9, -0.22, 0.42), (0.9, 0.22, 0.5), R["planche"], col=ton(0.7, 1.0))
    for x in (-0.7, 0.7):
        rondin(m, (x, 0, -0.1), (x, 0, 0.43), 0.14, R["rondin"])
    rondin(m, (-0.9, 0.27, 0.85), (0.9, 0.27, 0.85), 0.07, R["rondin"])
    for x in (-0.7, 0.7):
        rondin(m, (x, 0.2, 0.4), (x, 0.3, 0.9), 0.045, R["rondin"], 7)
    E.fait(m, "mt_banc", lisse=False)

    for nom, lignes in (("mt_panneau_depart", ("SENTIERS DES CORBEAUX", "Moulin 0,4 km   Lac 0,9 km", "Rocher du Guetteur 1,7 km")), ("mt_panneau_moulin", ("MOULIN VARENNE", "Belvédère  à gauche", "Lac  à droite")),
                        ("mt_panneau_cascade", ("LA CHUTE DU VOILE", "Roches glissantes")), ("mt_panneau_guetteur", ("ROCHER DU GUETTEUR", "Ne pas franchir la barrière"))):
        m = E.M()
        rondin(m, (-0.7, 0, -0.4), (-0.7, 0, 1.75), 0.07, R["rondin"], 8)
        rondin(m, (0.7, 0, -0.4), (0.7, 0, 1.75), 0.07, R["rondin"], 8)
        for i in range(3):
            m.boite((-0.85, -0.05, 0.98 + i * 0.22), (0.85, 0.0, 1.18 + i * 0.22), R["planche"], col=ton(0.45, 0.6))
        for i, t in enumerate(lignes):
            cu = bpy.data.curves.new("t", "FONT")
            cu.body, cu.align_x, cu.align_y = t, "CENTER", "CENTER"
            cu.size = 0.115 if i == 0 else 0.085
            cu.extrude = 0.003
            cu.resolution_u = 3
            ob = bpy.data.objects.new("t", cu)
            bpy.context.collection.objects.link(ob)
            me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            me.calc_loop_triangles()
            V = np.array([v.co for v in me.vertices], np.float32) @ rx(math.pi / 2).T + (0, -0.058, 1.52 - i * 0.2)
            F = np.array([t_.vertices for t_ in me.loop_triangles], np.int32)
            m.ajoute(V, F, None, R["creme"])
            bpy.data.objects.remove(ob)
        E.fait(m, nom, lisse=False)

    m = E.M()          # meule de foin
    for i in range(2600):
        t = rng.random() ** 0.8
        a = rng.uniform(0, 6.283)
        r = 1.25 * math.sqrt(max(0.02, 1 - t ** 1.7)) * rng.uniform(0.85, 1.05)
        p = np.array((r * math.cos(a), r * math.sin(a), t * 2.2))
        d = np.array((math.cos(a) * 0.22, math.sin(a) * 0.22, -0.34)) + rng.uniform(-0.1, 0.1, 3)
        cote = np.array((-math.sin(a), math.cos(a), 0)) * 0.012
        V = [p - cote, p + cote, p + d]
        v = rng.uniform(0.7, 1.2)
        m.ajoute(V, [(0, 1, 2)], None, R["paille"], (0.50 * v, 0.34 * v, 0.10 * v))
    rondin(m, (0, 0, 0), (0, 0, 2.6), 0.05, R["rondin"], 6)
    E.fait(m, "mt_meule", lisse=False)

    m = E.M()          # foyer de camp
    for i in range(13):
        a = i / 13 * 6.283
        c = np.array((0.55 * math.cos(a), 0.55 * math.sin(a), 0.07))
        m.boite(tuple(c - (0.11, 0.09, 0.09)), tuple(c + (0.11, 0.09, 0.08)), R["pierre"], rot=rz(a + rng.uniform(-0.3, 0.3)), col=ton(0.6, 1.0))
    for a in (0.2, 1.4, 2.6, 4.1, 5.2):
        rondin(m, (0.42 * math.cos(a), 0.42 * math.sin(a), 0.05), (0, 0, 0.26), 0.05, R["rondin"], 7)
    for i in range(30):
        x, y = rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25)
        m.boite((x - 0.025, y - 0.025, 0.0), (x + 0.025, y + 0.025, 0.035), R["braise"] if i % 3 == 0 else R["noir"])
    for a, L in ((0.9, 1.6), (3.6, 1.4)):
        c = np.array((1.5 * math.cos(a), 1.5 * math.sin(a), 0.16))
        d = np.array((-math.sin(a), math.cos(a), 0)) * L / 2
        rondin(m, c - d, c + d, 0.19, R["rondin"], 12)
    E.fait(m, "mt_foyer", lisse=False)

    m = E.M()          # billot et bûches au départ
    rondin(m, (0, 0, -0.1), (0, 0, 0.5), 0.3, R["rondin"], 14)
    rondin(m, (0.6, -1.1, 0.2), (0.9, 1.2, 0.2), 0.22, R["rondin"], 12)
    E.fait(m, "mt_souche_banc", lisse=False)


def tout(export):
    global E
    E = export
    global FLAMMES
    FLAMMES = E.M()
    R = mats()
    cabane(R, "mt_cabane", 21, True)
    cabane(R, "mt_cabane_b", 22, False)
    cabane(R, "mt_cabane_c", 23, False)
    E.fait(FLAMMES, "mt_flammes", lisse=False)
    moulin(R)
    chapelle(R)
    ouvrages(R)
