"""Zone montagneuse : bâtiments et menus ouvrages (cabanes de rondins, moulin et sa roue, chapelle, ponts, ponton, clôtures, garde-corps, panneaux, foyer),
et l'intérieur de la cabane du trappeur. Appelé par tools/montagne_export.py (lot « batis »). Repère local : façade et porte vers -y."""
import math

import bmesh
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
        clin=p("mt_clin", "rough_wood", teinte=(0.92, 0.82, 0.70), echelle=1.7, mousse=0.0),
        bois_gris=p("mt_bois_gris", "rough_wood", teinte=(1.35, 1.3, 1.24), echelle=1.4),
        bois_mouille=p("mt_bois_mouille", "rough_wood", teinte=(0.55, 0.47, 0.37), echelle=1.4, mousse=0.5, rug=0.55),
        moellon=p("mt_moellon", "rock_boulder_dry", teinte=(0.66, 0.62, 0.55), echelle=1.3),
        sac=p("mt_sac", "hessian_230", teinte=(1.0, 0.95, 0.85), echelle=0.45),
        tole=p("mt_tole", "rusty_corrugated_iron", echelle=1.5, rug=0.8),
        blanc=p("mt_blanc", "white_planks_clean", teinte=(1.0, 0.98, 0.93), echelle=1.6),
        toit_sombre=p("mt_toit_sombre", "weathered_brown_planks", teinte=(0.28, 0.27, 0.29), echelle=0.9),
        joint=E.uni("mt_joint", (0.30, 0.25, 0.18), rug=0.95),
        mortier=E.uni("mt_mortier", (0.13, 0.11, 0.085), rug=1.0),
        rouge=E.uni("mt_rouge", (0.16, 0.012, 0.012), rug=0.9),
        vitre=E.matiere("mt_vitre", "vitre"),
        vitre_dedans=E.uni("mt_vitre_dedans", (0.014, 0.018, 0.024), rug=0.05),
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


def moellon(m, mat, c, demi, cap=0.0, col=None, carre=0.38, bosse=0.16):
    """Une pierre brute : ni boîte ni boule ; centre c, demi-dimensions demi (le long, en travers, en hauteur)."""
    V0, F = E.icosphere(1)
    V = np.sign(V0) * np.abs(V0) ** carre
    V = V * (1 + bosse * (rng.random((len(V), 1)) - 0.5) * 2) * np.array(demi, np.float32)
    n = V0[F].mean(1)
    axe = np.argmax(np.abs(n), 1)
    deux = np.array(((1, 2), (0, 2), (0, 1)))[axe]
    UV = np.stack([V[F[:, k]][np.arange(len(F))[:, None], deux] for k in range(3)], 1) + rng.random(2) * 3.0
    V = V @ rz(cap).T + np.array(c, np.float32)
    m.ajoute(V, F, UV, mat, col if col is not None else ton(0.7, 1.15))


def mur_moellons(m, R, a, b, z0, z1, ep=0.22, trous=(), h=(0.17, 0.33), large=(0.24, 0.62)):
    """Mur de pierres sèches garni de mortier, de a à b (plan) ; trous : (s0, s1, z0, z1) le long du mur."""
    a, b = np.array(a, float), np.array(b, float)
    L = float(np.linalg.norm(b - a))
    d = (b - a) / L
    cap = math.atan2(d[1], d[0])
    z = z0
    while z < z1 - 0.04:
        hp = min(rng.uniform(*h), z1 - z)
        u = -rng.uniform(0, 0.12)
        while u < L - 0.04:
            w = rng.uniform(*large)
            w = min(w, L - u + 0.08)
            c = a + d * (u + w / 2)
            if not any(s0 < u + w / 2 < s1 and t0 - 0.06 < z + hp / 2 < t1 for s0, s1, t0, t1 in trous):
                moellon(m, R["moellon"], (c[0], c[1], z + hp / 2 + rng.uniform(-0.015, 0.015)), (w / 2 * 1.02, ep * rng.uniform(0.9, 1.2), hp / 2 * 1.06), cap)
            u += w
        z += hp
    morceaux = [(0.0, L)]
    for s0, s1, t0, t1 in trous:
        m_ = []
        for u, v in morceaux:
            if s0 > u:
                m_.append((u, min(v, s0)))
            if s1 < v:
                m_.append((max(u, s1), v))
        morceaux = m_
    for u, v in morceaux + [(s0, s1) for s0, s1, t0, t1 in trous if t1 < z1 - 0.2]:          # le mortier, en retrait
        c = a + d * (u + v) / 2
        haut = z1 - 0.03
        bas = z0 if (u, v) in morceaux else next(t1 for s0, s1, t0, t1 in trous if s0 == u)
        if v - u > 0.05 and haut > bas:
            m.boite((c[0] - (v - u) / 2, c[1] - ep * 0.62, bas), (c[0] + (v - u) / 2, c[1] + ep * 0.62, haut), R["mortier"], rot=rz(cap))


def clins(m, mat, a, b, z0, z1, trous=(), ep=0.035, pas=0.17, dehors=True, col=(0.85, 1.08), largeur=None):
    """Bardage à clins horizontaux de a à b, la face tournée vers la droite de a->b ; trous (s0, s1, z0, z1) ; largeur(z) : retrait aux deux bouts (pignons)."""
    a, b = np.array(a, float), np.array(b, float)
    L = float(np.linalg.norm(b - a))
    d = (b - a) / L
    cap = math.atan2(d[1], d[0])
    z = z0
    while z < z1 - 0.02:
        hp = min(pas, z1 - z)
        t = ton(*col)
        ret = largeur(z + hp) if largeur else 0.0
        morceaux = [(ret, L - ret)]
        for s0, s1, t0, t1 in trous:
            if t0 < z + hp / 2 < t1:
                m_ = []
                for u, v in morceaux:
                    if s0 > u:
                        m_.append((u, min(v, s0)))
                    if s1 < v:
                        m_.append((max(u, s1), v))
                morceaux = m_
        for u, v in morceaux:
            if v - u < 0.04:
                continue
            c = a + d * (u + v) / 2
            m.boite((c[0] - (v - u) / 2, c[1] - ep / 2, z), (c[0] + (v - u) / 2, c[1] + ep / 2, z + hp + (0.022 if dehors else -0.006)), mat,
                    rot=rz(cap) @ rx(-0.10 if dehors else 0.0), col=t)
        z += hp


def sac(m, R, x, y, z, h=0.62, r=0.24, ang=0.0, penche=0.0):
    """Un sac de grain : panse affaissée, col lié, bords qui bâillent."""
    ns, nt = 22, 18
    t = np.linspace(0, 1, nt)
    profil = np.interp(t, (0, 0.04, 0.16, 0.36, 0.62, 0.76, 0.84, 0.88, 1.0), (0.45, 0.94, 1.10, 1.02, 0.80, 0.52, 0.19, 0.20, 0.44))
    a = np.arange(ns + 1) / ns * 2 * np.pi
    A, T = np.meshgrid(a, t)
    phase = rng.uniform(0, 6.3, 3)
    pli = 1 + 0.06 * np.sin(A * 5 + phase[0] + T * 4) * np.sin(T * 9 + phase[1]) + 0.20 * np.sin(A * 9 + phase[2]) * np.clip((T - 0.72) / 0.28, 0, 1)
    Rr = r * profil[:, None] * pli
    X = Rr * np.cos(A) + penche * h * T ** 2
    Y = Rr * np.sin(A) * 0.74
    Z = T * h + 0.02 * np.sin(A * 3 + phase[0]) * T
    V = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1) @ rz(ang).T + np.array((x, y, z), np.float32)
    idx = np.arange(nt * (ns + 1)).reshape(nt, ns + 1)
    i0, i1, i2, i3 = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()
    F = np.concatenate([np.stack([i0, i1, i2], 1), np.stack([i0, i2, i3], 1)])
    uv = np.stack([(A * r).ravel(), (T * h).ravel()], 1)
    m.ajoute(V, F, uv[F], R["sac"], ton(0.85, 1.05))
    c = np.array((x, y, z), np.float32)
    anneau = [np.array((0.215 * r * math.cos(q) + penche * h * 0.73, 0.165 * r * math.sin(q), h * 0.855)) @ rz(ang).T + c for q in np.linspace(0, 6.2832, 12)]
    m.tube(anneau, 0.012, R["noir"], 5, bout=False)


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
    ang = math.atan2(d[1], d[0])
    rangs = []
    while z < z1:
        rangs.append(z)
        z += r * 2 * 0.95
    for s0, s1, h0, h1 in trous:          # appui et linteau : les rangs coupés laissaient un jour sous et sur la fenêtre
        coupes = [u for u in rangs if h0 - 0.1 < u < h1 + 0.1]
        if not coupes:
            continue
        for bas, haut in ((max(min(coupes) - r, z0), h0), (h1, max(coupes) + r)):
            if haut - bas > 0.015:
                c = a + d * (s0 + s1) / 2
                c = np.array((c[0], c[1], (bas + haut) / 2), np.float32)
                demi = np.array(((s1 - s0) / 2 + 0.01, 0.105, (haut - bas) / 2), np.float32)
                m.boite(tuple(c - demi), tuple(c + demi), R["rondin"], rot=rz(ang), centre=c, col=(0.8, 0.74, 0.66))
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


def toit(m, R, lx, ly, z_mur, pente, deb, mat, bardeaux=True, pignon=None, pignons=True):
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
    for x in (-lx, lx) if pignons else ():
        u = -ly
        while u < ly - 0.02:
            w = min(rng.uniform(0.16, 0.26), ly - u)
            haut = z_mur + h - math.tan(pente) * min(abs(u), abs(u + w)) - 0.03
            m.boite((x - 0.04, u + 0.008, z_mur - 0.1), (x + 0.04, u + w - 0.008, haut), pignon or R["planche"], col=ton(0.6, 1.1))
            u += w
    return h


def fenetre(m, R, cx, cy, cz, w, h, ang, lumiere=True, volets=False, cadre=None, vitre=True, dedans=False):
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
    if vitre:
        b(np.array((-w / 2, -0.03, -h / 2)), np.array((w / 2, -0.02, h / 2)), R["vitre"])
        if dedans:          # la vitre éclairée ne doit pas faire un panneau blanc vu de la pièce
            b(np.array((-w / 2, -0.019, -h / 2)), np.array((w / 2, -0.012, h / 2)), R["vitre_dedans"])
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
            prof_ = xb - xa
            for px_ in ((xa + 0.13, xb - 0.13) if prof_ > 0.4 else ((xa + xb) / 2,)):
                moellon(m, R["moellon"], (px_, y + u + w / 2, z + hp / 2), (min(0.17, prof_ / 2), w / 2 * 1.03, hp / 2 * 1.07))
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
    zz = 0.36
    while zz < 1.22:          # le fond de l'âtre : des pierres couvertes de suie
        hp = rng.uniform(0.13, 0.2)
        u = -0.39
        while u < 0.36:
            w = min(rng.uniform(0.16, 0.3), 0.39 - u)
            bx(0.02, 0.03 + rng.uniform(0, 0.025), u + 0.008, zz, u + w - 0.008, min(zz + hp, 1.25) - 0.012, R["pierre"], ton(0.08, 0.2))
            u += w
        zz += hp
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
            if sel.any() and "glass" not in mm.name.lower():
                used, Fr = np.unique(F[sel], return_inverse=True)
                mat = E.matiere("mt_flamme", "flamme") if "flame" in mm.name.lower() else E.mat_gltf(mm, "mt_m", "tex", teinte=[1, 1, 1], zoom=1.0, mousse=0.0, rug=1.0)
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
            c_ = (cx + u + w / 2, cy, zs / 2 - 0.13) if dx > dy else (cx, cy + u + w / 2, zs / 2 - 0.13)
            moellon(m, R["moellon"], c_, (w / 2 * 1.04, 0.17, zs / 2 + 0.11), 0.0 if dx > dy else math.pi / 2)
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
    fenetre(m, R, -lx + 1.65, -ly, zs + 1.4, 1.0, 0.85, 0.0, volets=True, dedans=interieur)
    fenetre(m, R, lx, -ly + 2.4, zs + 1.4, 0.9, 0.85, math.pi / 2, dedans=interieur)
    fenetre(m, R, lx - 2.1, ly, zs + 1.42, 0.9, 0.8, math.pi, dedans=interieur)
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


AXE = 0.65          # hauteur de l'axe de la roue au-dessus du plancher du moulin : ses aubes trempent dans la rivière


_ROCHERS = []
_POSES = []          # les triangles des rochers posés au seuil : l'eau les épouse


def rochers_scannes():
    """Quelques rochers photogrammétriques (Poly Haven), décimés, couchés sur leur plus petite épaisseur et ramenés à un cube de 1 m.
    Renvoie [(V, F, UV, matériau glTF)]."""
    if _ROCHERS:
        return _ROCHERS
    ph, bay = E.A / "montagne" / "models", E.A / "bayou" / "models"
    for f, noms in ((ph / "boulder_01" / "boulder_01.gltf", ("boulder_01",)),
                    (ph / "rock_moss_set_02" / "rock_moss_set_02.gltf", ("rock_moss_set_02_rock07", "rock_moss_set_02_rock10", "rock_moss_set_02_rock08")),
                    (bay / "rock_moss_set_01" / "rock_moss_set_01.gltf", ("rock_moss_set_01_rock03", "rock_moss_set_01_rock04")),
                    (ph / "rock_07" / "rock_07.gltf", ("rock_07",))):
        R = E.importe_gltf(f)
        for nom in noms:
            V, F, UV, mi, mats_ = R[nom]
            me = bpy.data.meshes.new("caillou")
            me.from_pydata(V.tolist(), [], F.tolist())
            me.uv_layers.new().data.foreach_set("uv", np.asarray(UV, np.float32).ravel())
            ob = bpy.data.objects.new("caillou", me)
            bpy.context.scene.collection.objects.link(ob)
            md = ob.modifiers.new("d", "DECIMATE")
            md.ratio = min(1.0, 1400 / max(len(F), 1))
            bm = bmesh.new()          # les scans sont découpés aux coutures : sans les recoudre, la réduction cale
            bm.from_mesh(me)
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
            bm.to_mesh(me)
            bm.free()
            ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
            m2 = ev.to_mesh()
            m2.calc_loop_triangles()
            nt = len(m2.loop_triangles)
            V2 = np.empty(len(m2.vertices) * 3, np.float32)
            m2.vertices.foreach_get("co", V2)
            F2, lo = np.empty(nt * 3, np.int32), np.empty(nt * 3, np.int32)
            m2.loop_triangles.foreach_get("vertices", F2)
            m2.loop_triangles.foreach_get("loops", lo)
            uv = np.empty(len(m2.loops) * 2, np.float32)
            m2.uv_layers[0].data.foreach_get("uv", uv)
            UV2 = uv.reshape(-1, 2)[lo].reshape(-1, 3, 2).copy()
            ev.to_mesh_clear()
            bpy.data.objects.remove(ob)
            V2 = V2.reshape(-1, 3)
            V2 = V2 - (V2.max(0) + V2.min(0)) / 2
            ordre = np.argsort(np.ptp(V2, axis=0))          # petite, moyenne, grande dimension -> z, x, y
            P = np.stack([V2[:, ordre[1]], V2[:, ordre[2]], V2[:, ordre[0]]], 1)
            M_ = np.zeros((3, 3))
            M_[0, ordre[1]] = M_[1, ordre[2]] = M_[2, ordre[0]] = 1
            if np.linalg.det(M_) < 0:          # une permutation impaire retournerait les faces
                P[:, 0] = -P[:, 0]
            E.log("rocher", nom, len(F), "->", nt)
            _ROCHERS.append((P / np.ptp(P, axis=0), F2.reshape(-1, 3), UV2, mats_[0]))
    return _ROCHERS


def roche_posee(m, c, dims, cap=0.0, tx=0.0, ty=0.0, mouille=True, k=None):
    """Un rocher scanné de dimensions dims (profondeur, largeur, hauteur) centré en c ; plus sombre et luisant s'il est près de l'eau."""
    R = rochers_scannes()
    V, F, UV, mg = R[int(rng.integers(len(R))) if k is None else k]
    V = (V * np.array(dims, np.float32)) @ (rz(cap) @ ry(ty) @ rx(tx)).T + np.array(c, np.float32)
    mat = E.mat_gltf(mg, "mt_sm" if mouille else "mt_ss", "roche", mousse=0.75 if mouille else 0.85, teinte=[0.50, 0.50, 0.47] if mouille else [0.48, 0.47, 0.42],
                     rug=0.42 if mouille else 0.85)
    v = rng.uniform(0.75, 1.15)
    z = V[F][:, :, 2]
    sombre = 0.5 + 0.5 * np.clip((z - 0.1) / 0.5, 0, 1) if mouille else np.ones_like(z)          # la pierre baignée est noire
    _POSES.append((V, F))
    m.ajoute(V, F, UV, mat, (v * sombre)[:, :, None] * np.array((1.0, rng.uniform(0.97, 1.03), rng.uniform(0.92, 1.04)), np.float32))


HAUT = 2.8          # la chute au seuil : amont - aval (BARRAGE dans montagne_plan.py)
# les échancrures de la crête, par où l'eau passe : (position en travers, largeur) ; ailleurs les pierres restent au sec
ECHANCRURES = ((-3.9, 1.0), (-1.3, 1.9), (1.7, 1.1), (4.1, 0.7))


def face(z):
    """L'avant du seuil, en talus : x (vers l'aval) à la hauteur z."""
    return 0.0 + (HAUT - z) * 0.40


def barrage(R):
    """Le seuil du moulin : un talus de gros rochers moussus de toutes tailles, des échancrures dans la crête, des blocs au pied, deux culées.
    x vers l'aval, z au-dessus de l'eau d'aval. L'eau qui le franchit est un maillage à part (mt_eau_barrage, en coordonnées du monde)."""
    global rng
    rng = np.random.default_rng(43)
    _POSES.clear()
    m = E.M()
    mur_moellons(m, dict(R, moellon=R["mortier"]), (-0.75, -6.2), (-0.75, 6.2), -1.4, HAUT - 0.45, ep=0.35, h=(0.3, 0.45), large=(0.5, 0.9))          # le noyau, qu'on ne voit pas
    z = -0.7          # le talus : assises irrégulières
    while z < HAUT - 0.55:
        h = float(rng.uniform(0.42, 0.72))
        y = -6.3 + float(rng.uniform(-0.2, 0.2))
        while y < 6.2:
            w = float(rng.uniform(0.45, 1.25))
            hh = h * float(rng.uniform(0.8, 1.35))
            zc = min(z + h / 2 + float(rng.uniform(-0.12, 0.12)), HAUT - 0.25 - hh / 2)
            d = float(rng.uniform(0.7, 1.05))
            roche_posee(m, (face(zc) - d / 2 + float(rng.uniform(-0.1, 0.14)), y + w / 2, zc), (d, w * 1.18, hh * 1.15), float(rng.uniform(-0.5, 0.5)),
                        float(rng.uniform(-0.25, 0.25)), float(rng.uniform(-0.3, 0.2)))
            y += w * 0.92
        z += h * 0.88
    y = -6.3          # la crête : des pierres plus plates ; sous les échancrures, elles restent sous l'eau
    while y < 6.2:
        w = float(rng.uniform(0.45, 0.95))
        yc = y + w / 2
        noyee = any(abs(yc - e) < le / 2 + w * 0.25 for e, le in ECHANCRURES)
        dessus = HAUT - float(rng.uniform(0.1, 0.16)) if noyee else HAUT + float(rng.uniform(0.04, 0.32))
        h = float(rng.uniform(0.4, 0.55))
        roche_posee(m, (-0.3 + float(rng.uniform(-0.12, 0.12)), yc, dessus - h / 2), (float(rng.uniform(0.75, 1.1)), w * 1.15, h), float(rng.uniform(-0.3, 0.3)),
                    float(rng.uniform(-0.12, 0.12)), float(rng.uniform(-0.1, 0.1)))
        y += w * 0.95
    for i in range(26):          # les blocs tombés au pied
        y = float(rng.uniform(-6.4, 6.4))
        d = float(rng.uniform(0.35, 1.1)) if i > 5 else float(rng.uniform(1.0, 1.5))
        if d > 0.7 and any(abs(y - e) < le / 2 for e, le in ECHANCRURES):
            d *= 0.55
        roche_posee(m, (face(0) + float(abs(rng.normal(0.15, 0.55))), y, -d * float(rng.uniform(0.12, 0.3))), (d, d * float(rng.uniform(0.8, 1.3)), d * float(rng.uniform(0.5, 0.75))),
                    float(rng.uniform(0, 6.3)), float(rng.uniform(-0.3, 0.3)), float(rng.uniform(-0.3, 0.3)))
    for s_ in (-1.0, 1.0):          # les culées : de gros blocs entassés, qui montent dans la berge
        for i in range(34):
            t = float(rng.random())
            y = s_ * float(rng.uniform(6.2, 8.4 if s_ > 0 else 7.2))
            z = float(rng.uniform(-0.6, HAUT + 0.55 - 0.45 * max(abs(y) - 6.6, 0)))
            d = float(rng.uniform(0.6, 1.5))
            x = float(rng.uniform(-1.7, face(max(z, 0)) + 0.1))
            roche_posee(m, (x, y, z - d * 0.25), (d, d * float(rng.uniform(0.8, 1.3)), d * float(rng.uniform(0.45, 0.7))), float(rng.uniform(0, 6.3)),
                        float(rng.uniform(-0.25, 0.25)), float(rng.uniform(-0.25, 0.25)), mouille=z < HAUT - 0.4)
    E.fait(m, "mt_barrage", lisse=True)
    eau_du_barrage()


def eau_du_barrage():
    """L'eau qui franchit le seuil : elle glisse dans les échancrures, épouse le talus, se casse sur les ressauts, mousse au pied ; quelques filets ailleurs.
    UV (en travers, le long) ; couleur R : cœur, V : écume, B : à plat."""
    from montagne_plan import BARRAGE as B, CAP, T, Z
    O = np.array((*T("moulin", B["x"], B["y"]), Z("moulin", B["aval"])), np.float32)
    cap_ = CAP("moulin", 0.0)
    tour = np.array(((math.cos(cap_), -math.sin(cap_), 0.0), (math.sin(cap_), math.cos(cap_), 0.0), (0.0, 0.0, 1.0)))

    def monde(V):          # du repère du seuil (x vers l'aval) au plan
        return V + O if cap_ == 0.0 else V @ tour.T + O
    r = np.random.default_rng(37)
    nappe_mat = E.matiere("mt_seuil", "chute", opacite=0.78, lueur=0.03, trous=0.62)
    goutte_mat = E.matiere("mt_seuil_gouttes", "chute", opacite=0.65, lueur=0.03, trous=0.9)
    mousse_mat = E.matiere("mt_bouillon", "mousse")
    m = E.M()

    def grille(P, UV, C, mat):
        nv, nu = P.shape[:2]
        idx = np.arange(nv * nu).reshape(nv, nu)
        a, b, c, d = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()
        F = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
        uv = UV.reshape(-1, 2)
        m.ajoute(monde(P.reshape(-1, 3)), F, uv[F], mat, C.reshape(-1, 3)[F])

    from mathutils.bvhtree import BVHTree
    sommets, faces, n_ = [], [], 0
    for V_, F_ in _POSES:
        sommets += V_.tolist()
        faces += (F_ + n_).tolist()
        n_ += len(V_)
    roc = BVHTree.FromPolygons(sommets, faces)
    impacts = []

    def devant(y, z):          # la surface de la pierre vue de l'aval
        hit = roc.ray_cast((face(0) + 3.0, y, z), (-1.0, 0.0, 0.0))[0]
        return hit.x if hit is not None else face(z) - 0.25

    def dessus(x, y):
        hit = roc.ray_cast((x, y, HAUT + 2.0), (0.0, 0.0, -1.0))[0]
        return hit.z if hit is not None else 0.0

    def filet(yc, demi, avance, mat, force, haut=HAUT, nu=9):
        """Un filet du haut de la crête au pied, posé sur la pierre : il passe la lèvre, suit les bosses, rejaillit sur les ressauts et s'élargit."""
        ph = float(r.uniform(0, 6.3))
        u = np.linspace(-1, 1, nu)
        zs = np.concatenate([np.arange(haut - 0.12, 0.02, -0.075), [-0.03]])
        lx_ = [-0.95, -0.55, -0.15]          # la lèvre : à plat sur la crête
        nv = len(lx_) + len(zs)
        P = np.zeros((nv, nu, 3), np.float32)
        saut = np.zeros((nv, nu))
        for c, q in enumerate(u):
            y0_ = yc + q * demi
            for k, x in enumerate(lx_):
                P[k, c] = (x + avance * 0.3, y0_, max(haut + 0.012, dessus(x, y0_) + 0.025))
            x_av = lx_[-1]
            for k, z in enumerate(zs):
                t = 1.0 - z / haut
                y = yc + q * demi * (0.85 + 0.5 * t ** 1.5) + 0.06 * math.sin(t * 9 + ph * 2) + 0.02 * math.sin(t * 31 + q * 4)
                x = devant(y, max(z, 0.02)) + 0.045 + avance
                libre = x_av - 0.035          # l'eau qui tombe ne revient guère vers le mur
                if x > x_av + 0.13 and k > 2:
                    saut[len(lx_) + k, c] = 1.0
                    if nu > 3 and c % 3 == 0:
                        impacts.append((x, y, z))
                x = max(x, libre)
                P[len(lx_) + k, c] = (x, y, z)
                x_av = x
        P[1:-1, :, 0] = 0.25 * P[:-2, :, 0] + 0.5 * P[1:-1, :, 0] + 0.25 * P[2:, :, 0]
        if nu > 4:
            P[:, 1:-1, 0] = 0.25 * P[:, :-2, 0] + 0.5 * P[:, 1:-1, 0] + 0.25 * P[:, 2:, 0]
        long_ = np.concatenate([np.zeros((1, nu)), np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=2), axis=0)])
        U = np.broadcast_to(u[None, :], (nv, nu))
        UV = np.stack([U * demi + yc, long_], 2)
        T = np.broadcast_to(np.linspace(0, 1, nv)[:, None], (nv, nu))
        plat = (np.arange(nv) < len(lx_))[:, None] * np.ones((nv, nu))
        coeur = (1 - np.abs(U) ** 2.0) * force * np.where(plat > 0, np.clip(T * 6, 0, 1), 0.72 + 0.28 * np.sin(U * 5 + T * 13 + ph))
        eclat = np.maximum(saut, np.roll(saut, 1, 0))
        eclat = np.maximum(eclat, 0.6 * np.roll(saut, 2, 0))
        pied = np.clip((0.5 - P[:, :, 2]) / 0.45, 0, 1)
        ecume = np.where(plat > 0, 0.02, 0.85 * eclat + pied * 0.9 + 0.04)
        C = np.stack([np.clip(coeur, 0, 1), np.clip(ecume, 0, 1) * (1 - np.abs(U) ** 4), plat], 2)
        grille(P, UV, C, mat)

    for e, le in ECHANCRURES:
        filet(e, le * 0.52, 0.0, nappe_mat, 0.8, nu=max(9, int(le * 11)))
        for k in range(int(2 + le * 3)):
            filet(e + float(r.uniform(-0.45, 0.45)) * le, float(r.uniform(0.05, 0.17)), float(r.uniform(0.02, 0.07)), nappe_mat if k % 2 else goutte_mat, 1.0, nu=5)
    for _ in range(14):          # des filets perdus entre les pierres
        filet(float(r.uniform(-5.6, 5.4)), float(r.uniform(0.025, 0.08)), float(r.uniform(0.0, 0.04)), goutte_mat, 0.9, haut=HAUT - 0.05, nu=3)

    # au pied : une nappe d'écume qui s'étire, des bouillons en relief, des gouttes qui sautent
    u, v = np.linspace(-1, 1, 61), np.linspace(0, 1, 12)
    U, V_ = np.meshgrid(u, v)
    y = U * 5.8
    force = np.zeros_like(y)
    for e, le in ECHANCRURES:
        force = np.maximum(force, np.exp(-((y - e) / (le * 0.75)) ** 4) * min(1.0, 0.4 + le * 0.5))
    x = face(0) + 0.0 + V_ * (0.8 + 2.4 * force + 0.25 * np.sin(y * 3.1))
    z = 0.03 + 0.07 * force * np.clip(1 - V_ / 0.35, 0, 1)
    grille(np.stack([x, y, z], 2), np.stack([y, V_ * 3.0], 2), np.stack([0.62 * force * (1 - V_) ** 1.5, force * (1 - V_) ** 0.9, np.ones_like(U)], 2), nappe_mat)
    V0, F0 = E.icosphere(1)
    for x_, y_, z_ in impacts:          # là où l'eau frappe une pierre : quelques éclats
        for _ in range(7):
            c = np.array((x_ + float(abs(r.normal(0.03, 0.07))), y_ + float(r.normal(0, 0.09)), z_ + float(r.normal(0.02, 0.07))))
            s_ = float(r.uniform(0.003, 0.008))
            m.ajoute(monde(c + np.array(((0, -s_, 0), (0, s_, 0), (0, 0, s_ * 4.0)))), ((0, 1, 2),), np.array(((0, 0), (s_, 0), (0, s_)))[None] + r.random(2) * 4, goutte_mat,
                     np.array(((1.0, 0.9, 1.0),) * 3))
    for e, le in ECHANCRURES:
        for _ in range(int(14 * le)):
            d = float(r.uniform(0.05, 0.17))
            c = np.array((face(0) + 0.12 + float(abs(r.normal(0, 0.28))), e + float(r.normal(0, le * 0.33)), float(r.uniform(-0.02, 0.05))))
            V = V0 * np.array((d, d * 1.2, d * float(r.uniform(0.22, 0.4)))) * (1 + 0.25 * (r.random((len(V0), 1)) - 0.5)) + c
            col = np.array((float(r.uniform(0.55, 0.95)), 0.4, 0.0), np.float32)
            m.ajoute(monde(V), F0, (V[:, :2])[F0], mousse_mat, col)
        for _ in range(int(70 * le)):          # les gouttes : de petits éclats
            c = np.array((face(0) + 0.05 + float(abs(r.normal(0, 0.3))), e + float(r.normal(0, le * 0.35)), float(r.random() ** 2.2 * 0.6)))
            s = float(r.uniform(0.003, 0.009))
            V = c + np.array(((0, -s, 0), (0, s, 0), (0, 0, s * 4.5)))
            m.ajoute(monde(V), ((0, 1, 2),), np.array(((0, 0), (s, 0), (0, s)))[None] + r.random(2) * 4, goutte_mat, np.array(((1.0, 0.9, 1.0),) * 3))
    E.fait(m, "mt_eau_barrage", lisse=True)


def moulin(R):
    """Moulin à farine : rez-de-chaussée en pierres brutes, étage à clins gris, toit de bardeaux, roue par-dessus alimentée par un bief de planches sur des piles
    de rondins. Façade vers -y ; la roue est au pignon +x ; le bief arrive de +y (l'amont)."""
    global rng
    rng = np.random.default_rng(41)
    m = E.M()
    lx, ly, z1, z2 = 3.3, 4.0, 3.0, 5.6
    porte_t = (lx - 0.78, lx + 0.78, -0.2, 2.2)
    mur_moellons(m, R, (-lx, -ly), (lx, -ly), -1.2, z1, trous=[porte_t, (lx - 2.3, lx - 1.45, 1.2, 2.05), (lx + 1.45, lx + 2.3, 1.2, 2.05)])
    mur_moellons(m, R, (lx, -ly), (lx, ly), -1.2, z1)
    mur_moellons(m, R, (lx, ly), (-lx, ly), -1.2, z1)
    mur_moellons(m, R, (-lx, ly), (-lx, -ly), -1.2, z1, trous=[(1.6, 2.5, 1.2, 2.05), (5.5, 6.4, 1.2, 2.05)])
    for x, y in ((-lx, -ly), (lx, -ly), (lx, ly), (-lx, ly)):          # chaînes d'angle
        z = 0.0
        k = 0
        while z < z1 - 0.1:
            hp = rng.uniform(0.24, 0.32)
            moellon(m, R["moellon"], (x, y, z + hp / 2), (0.36, 0.25, hp / 2), (k % 2) * math.pi / 2, carre=0.22, bosse=0.08)
            z += hp
            k += 1
    # sablière, étage à clins, cornières
    coins = ((-lx, -ly), (lx, -ly), (lx, ly), (-lx, ly))
    for i in range(4):
        a, b = np.array(coins[i]), np.array(coins[(i + 1) % 4])
        d = (b - a) / np.linalg.norm(b - a)
        rondin(m, (a[0] - d[0] * 0.2, a[1] - d[1] * 0.2, z1 + 0.06), (b[0] + d[0] * 0.2, b[1] + d[1] * 0.2, z1 + 0.06), 0.11, R["rondin"])
        clins(m, R["clin"], a, b, z1 + 0.12, z2, col=(0.75, 1.15), pas=0.19)
        m.boite((a[0] - 0.1, a[1] - 0.1, z1 + 0.1), (a[0] + 0.1, a[1] + 0.1, z2), R["clin"], col=ton(0.8, 1.0))
    h = lx * math.tan(math.radians(36))
    for y, a_, b_ in ((-ly, (-lx, -ly), (lx, -ly)), (ly, (lx, ly), (-lx, ly))):          # pignons à clins
        clins(m, R["clin"], a_, b_, z2, z2 + h - 0.05, col=(0.75, 1.15), pas=0.19, largeur=lambda z: (z - z2) / math.tan(math.radians(36)))
    avant = len(m.V)
    toit(m, R, ly, lx, z2, math.radians(36), 0.5, R["bardeau"], pignons=False)
    for i in range(avant, len(m.V)):
        m.V[i] = m.V[i] @ rz(math.pi / 2).T
    porte(m, R, 0, -ly, 0.0, 1.44, 2.15, 0.0)
    for s in (-1, 1):
        m.boite((s * 0.86 - 0.08, -ly - 0.24, 0.0), (s * 0.86 + 0.08, -ly + 0.18, 2.2), R["rondin"], col=(0.7, 0.62, 0.55))
    m.boite((-1.1, -ly - 0.3, 2.18), (1.1, -ly + 0.2, 2.44), R["rondin"], col=(0.7, 0.62, 0.55))
    for x, z in ((-1.85, 1.62), (1.85, 1.62)):
        fenetre(m, R, x, -ly - 0.1, z, 0.82, 0.86, 0.0, cadre=R["bois_gris"])
    for x, z in ((-1.8, 4.35), (1.8, 4.35), (0, 4.35), (0, 6.35)):
        fenetre(m, R, x, -ly - 0.05, z, 0.74, 0.96, 0.0, cadre=R["bois_gris"])
    for y in (-2.0, 2.0):
        fenetre(m, R, -lx - 0.05, y, 4.35, 0.74, 0.96, -math.pi / 2, cadre=R["bois_gris"])
        fenetre(m, R, -lx - 0.1, y, 1.62, 0.82, 0.86, -math.pi / 2, cadre=R["bois_gris"])
    fenetre(m, R, lx + 0.05, 2.4, 4.35, 0.74, 0.96, math.pi / 2, cadre=R["bois_gris"])
    fenetre(m, R, lx + 0.05, -2.4, 4.35, 0.74, 0.96, math.pi / 2, cadre=R["bois_gris"])
    # auvent sur consoles, sacs, meules, tonneaux, caisse
    for i in range(9):
        x = -1.35 + i * 0.3
        m.boite((x + 0.008, -ly - 1.25, 2.62), (x + 0.292, -ly - 0.08, 2.65), R["bardeau"], rot=rx(0.24), col=ton(0.7, 1.2))
    for s in (-1.2, 1.2):
        m.tube([(s, -ly - 0.15, 1.95), (s, -ly - 1.05, 2.45)], 0.05, R["rondin"], 7)
    for x, y, z, h_, r_, a, p in ((-2.55, -ly - 0.55, 0.0, 0.68, 0.25, 0.2, 0.02), (-2.08, -ly - 0.62, 0.0, 0.62, 0.24, -0.5, -0.05), (-2.34, -ly - 0.95, 0.0, 0.56, 0.23, 1.1, 0.10),
                                  (-1.58, -ly - 0.48, 0.0, 0.5, 0.22, 2.4, 0.18)):
        sac(m, R, x, y, z, h_, r_, a, p)
    for k, (x, y, a) in enumerate(((2.25, -ly - 0.46, 0.22), (2.95, -ly - 0.36, 0.40))):
        c = np.array((x, y, 0.6 - 0.04 * k))
        d = rx(a) @ np.array((0, 0.17, 0))
        nb = 26
        for i in range(nb):          # la meule : une couronne de secteurs autour de l'œil
            u, v = i / nb * 6.2832, (i + 1) / nb * 6.2832
            pts = [np.array((r_ * math.cos(w), sy * 0.085, r_ * math.sin(w))) for sy in (-1, 1) for r_, w in ((0.12, u), (0.60, u), (0.60, v), (0.12, v))]
            V = np.array(pts, np.float32) @ rx(a).T + c
            F = [(0, 1, 2), (0, 2, 3), (4, 6, 5), (4, 7, 6), (1, 5, 6), (1, 6, 2), (0, 3, 7), (0, 7, 4)]
            UV = [[(pts[j][0] + pts[j][1], pts[j][2]) for j in f] for f in F]
            m.ajoute(V, F, UV, R["moellon"], (0.82, 0.8, 0.76))
    for x, y in ((-3.0, -ly - 0.35), (3.6 - 0.2, -ly + 0.6)):
        m.tube([(x, y, 0.0), (x, y, 0.42), (x, y, 0.86)], [0.28, 0.35, 0.28], R["bois_mouille"], 16, 1.0, col=ton(0.9, 1.2))
        for zz in (0.12, 0.72):
            m.tube([(x, y, zz - 0.03), (x, y, zz + 0.02)], [0.335, 0.335], R["fer"], 16, bout=False)
    for zz in (0.14, 0.3, 0.46):
        m.boite((1.35, -ly - 0.95, zz - 0.075), (2.0, -ly - 0.4, zz + 0.06), R["planche"], col=ton(0.6, 1.0))
    # l'arbre de la roue et son massif
    m.tube([(lx, 0, AXE), (lx + 2.35, 0, AXE)], 0.17, R["rondin"], 12)
    mur_moellons(m, R, (lx + 2.3, -0.45), (lx + 2.3, 0.45), -2.0, AXE - 0.17, ep=0.2)          # le massif, dans la rivière

    # le bief : une auge de planches qui descend de l'amont jusqu'au-dessus de la roue, sur des piles de rondins entrecroisés
    xw, z0f, fin_ = 4.9, 1.29, 12.5          # la prise d'eau est dans la retenue, en amont du seuil
    zf = lambda y: z0f + 0.015 * (y - 1.85)
    y = 1.85
    while y < fin_:
        y2 = min(y + 2.9, fin_)
        ym, zm_ = (y + y2) / 2, zf((y + y2) / 2)
        incl = rx(math.atan(0.015))
        for i in range(4):
            x = xw - 0.45 + i * 0.225
            m.boite((x + 0.005, y + 0.01, zm_ - 0.07), (x + 0.22, y2 - 0.01, zm_ - 0.02), R["bois_mouille"], rot=incl, col=ton(0.7, 1.2))
        for s in (-1, 1):
            for k in range(2):
                m.boite((xw + s * 0.47 - 0.035, y + 0.01, zm_ - 0.07 + k * 0.19), (xw + s * 0.47 + 0.035, y2 - 0.012, zm_ + 0.11 + k * 0.09), R["bois_mouille"], rot=incl, col=ton(0.65, 1.2))
        for yy in (y + 0.25, ym, y2 - 0.25):
            z = zf(yy)
            for s in (-1, 1):
                m.boite((xw + s * 0.56 - 0.04, yy - 0.05, z - 0.14), (xw + s * 0.56 + 0.04, yy + 0.05, z + 0.34), R["rondin"], col=(0.6, 0.55, 0.5))
            rondin(m, (xw - 0.66, yy, z - 0.13), (xw + 0.66, yy, z - 0.13), 0.055, R["rondin"], 7)
        y = y2
    for s in (-1, 1):          # longerons
        rondin(m, (xw + s * 0.34, 2.1, zf(2.1) - 0.22), (xw + s * 0.34, fin_, zf(fin_) - 0.22), 0.12, R["rondin"], 9)
    for yc in (3.2, 7.0, 11.0):
        z, k = -2.0, 0
        while z < zf(yc) - 0.42:
            if k % 2:
                for s in (-1, 1):
                    rondin(m, (xw + s * 0.55, yc - 0.85, z), (xw + s * 0.55, yc + 0.85, z), 0.11, R["rondin"], 9)
            else:
                for s in (-1, 1):
                    rondin(m, (xw - 0.85, yc + s * 0.55, z), (xw + 0.85, yc + s * 0.55, z), 0.11, R["rondin"], 9)
            z += 0.20
            k += 1
        rondin(m, (xw - 0.8, yc, zf(yc) - 0.36), (xw + 0.8, yc, zf(yc) - 0.36), 0.12, R["rondin"], 9)
    for yy in np.arange(2.1, 3.9, 0.55):          # la passerelle de la vanne
        m.boite((lx + 0.02, yy, zf(yy) - 0.12), (xw - 0.55, yy + 0.5, zf(yy) - 0.07), R["planche"], col=ton(0.6, 1.0))
    yv = fin_ - 0.45
    for s_ in (-0.52, 0.52):          # la prise d'eau : deux montants, la vanne levée, sa crémaillère
        m.boite((xw + s_ - 0.07, yv - 0.07, zf(yv) - 0.9), (xw + s_ + 0.07, yv + 0.07, zf(yv) + 1.25), R["rondin"], col=(0.6, 0.55, 0.5))
    m.boite((xw - 0.62, yv - 0.08, zf(yv) + 1.12), (xw + 0.62, yv + 0.08, zf(yv) + 1.27), R["rondin"], col=(0.6, 0.55, 0.5))
    m.boite((xw - 0.46, yv - 0.04, zf(yv) + 0.3), (xw + 0.46, yv + 0.04, zf(yv) + 0.82), R["bois_mouille"])
    m.tube([(xw, yv, zf(yv) + 0.82), (xw, yv, zf(yv) + 1.5)], 0.035, R["fer"], 7)
    E.fait(m, "mt_moulin", lisse=False)

    m = E.M()          # la roue à augets, centrée sur son axe (x)
    n, Rr = 24, 1.9
    for x in (-0.5, 0.5):
        for i in range(n):
            a = i / n * 6.2832
            c = np.array((x, Rr * math.cos(a), Rr * math.sin(a)))
            m.boite(tuple(c - (0.055, 0.27, 0.09)), tuple(c + (0.055, 0.27, 0.09)), R["bois_mouille"], rot=rx(a + math.pi / 2), col=ton(0.75, 1.15))
        for i in range(8):
            a = i / 8 * 6.2832
            m.tube([(x, 0.12 * math.cos(a), 0.12 * math.sin(a)), (x, Rr * math.cos(a), Rr * math.sin(a))], 0.065, R["bois_mouille"], 7, col=ton(0.75, 1.1))
    for i in range(n):
        a = i / n * 6.2832
        for r_, da, ang in ((Rr + 0.13, 0.02, a), (Rr - 0.02, 0.13, a + 0.85)):          # augets : la joue et le fond
            c = np.array((0, r_ * math.cos(a + da), r_ * math.sin(a + da)))
            m.boite(tuple(c - (0.55, 0.19, 0.022)), tuple(c + (0.55, 0.19, 0.022)), R["bois_mouille"], rot=rx(ang), col=ton(0.6, 1.1))
    m.tube([(-0.66, 0, 0), (0.66, 0, 0)], 0.22, R["fer"], 14)
    E.fait(m, "mt_moulin_roue", lisse=False)

    # l'eau du bief, sa chute sur la roue et le bassin de fuite (maillage à part, sans Nanite)
    riv, chu = E.matiere("mt_riviere", "riviere"), E.matiere("mt_chute_roue", "chute", opacite=0.7, lueur=0.05, trous=0.9)
    m = E.M()

    def nappe(pts, demi, mat, coul, nu=7):
        """Ruban le long de pts (x, y, z), large de 2 demi en travers de x."""
        P = np.array(pts, np.float32)
        u = np.linspace(-1, 1, nu)
        V = np.repeat(P[:, None, :], nu, 1)
        V[:, :, 0] += u[None, :] * np.broadcast_to(np.asarray(demi, np.float32), (len(P),))[:, None]
        long_ = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
        uv = np.stack([V[:, :, 0] - P[:, None, 0], np.broadcast_to(long_[:, None], (len(P), nu))], 2).reshape(-1, 2)
        col = np.array([[coul(k / (len(P) - 1), q) for q in u] for k in range(len(P))], np.float32).reshape(-1, 3)
        idx = np.arange(len(P) * nu).reshape(len(P), nu)
        a, b, c, d = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()
        F = np.concatenate([np.stack([a, c, b], 1), np.stack([a, d, c], 1)])
        m.ajoute(V.reshape(-1, 3), F, uv[F], mat, col[F])
    nappe([(xw, y, zf(y) + 0.175) for y in np.linspace(fin_ + 0.3, 1.85, 30)], 0.44, riv, lambda k, q: (0.22 + 0.5 * max(0, k - 0.88) * 8, abs(q), 0))
    fil = E.matiere("mt_bief_fil", "chute", opacite=0.55, lueur=0.03, trous=0.5)          # des filets clairs à la surface : l'eau file
    nappe([(xw, y, zf(y) + 0.18) for y in np.linspace(fin_ - 0.5, 1.85, 40)], 0.40, fil, lambda k, q: (0.13 + 0.3 * k ** 4 + 0.09 * math.sin(k * 40 + q * 9), 0.08 * k ** 2, 1.0), 9)
    gt = E.matiere("mt_seuil_gouttes", "chute", opacite=0.65, lueur=0.03, trous=0.9)
    rg = np.random.default_rng(8)
    for k_, y_ in enumerate((2.35, 3.6, 4.9, 5.3, 7.9, 9.4, 10.2)):          # l'auge fuit : des filets tombent jusqu'à la rivière
        x_ = xw + (0.52 if k_ % 3 else -0.52)
        z_ = zf(y_) + 0.1
        demi = float(rg.uniform(0.012, 0.04))
        nappe([(x_ + 0.02 * math.sin(t * 7 + k_), y_ + 0.015 * math.sin(t * 11), z_ - (z_ + 1.2) * t ** 1.6) for t in np.linspace(0, 1, 16)], demi, gt,
              lambda k, q: (0.9 * (1 - q * q), 0.2 + 0.8 * max(0, k - 0.85) * 6, 0.0), 3)
    for _ in range(420):          # éclaboussures : sous la lèvre du bief et là où la roue entre dans la rivière
        if rg.random() < 0.3:
            c = np.array((xw + rg.normal(0, 0.28), rg.uniform(1.45, 1.95), rg.uniform(0.4, 1.35)))
        else:
            c = np.array((xw + rg.normal(0, 0.42), rg.normal(0.2, 0.95), -1.18 + rg.random() ** 2.2 * 0.65))
        s_ = float(rg.uniform(0.003, 0.009))
        m.ajoute(c + np.array(((0, -s_, 0), (0, s_, 0), (0, 0, s_ * 5.0))), ((0, 1, 2),), np.array(((0, 0), (s_, 0), (0, s_)))[None] + rg.random(2) * 4, gt,
                 np.array(((1.0, 0.8, 1.0),) * 3))
    z_l = zf(1.85) + 0.175          # la lèvre du bief
    nappe([(xw, 1.85 - 0.26 * math.sin(t * 1.57), z_l - 0.5 * t * t) for t in np.linspace(0, 1, 9)], 0.42, chu, lambda k, q: (0.45 * (1 - q * q), 0.1 + 0.25 * k, 0))
    rf = np.random.default_rng(6)
    voile = E.matiere("mt_roue_voile", "chute", opacite=0.72, lueur=0.06, trous=0.7)
    for ray, haut, bas, demi, ph in ((2.085, z_l - 0.2, -1.22, 0.58, 0.0), (1.82, z_l - 0.5, -1.15, 0.46, 2.1)):
        nappe([(xw + 0.03 * math.sin(t * 8 + ph), math.sqrt(max(ray * ray - (haut - (haut - bas) * t - AXE) ** 2, 0.09)) + 0.035 * math.sin(t * 40 + ph),
                haut - (haut - bas) * t) for t in np.linspace(0, 1, 30)], demi, voile,
              lambda k, q: ((0.55 + 0.25 * math.sin(k * 46 + q * 3)) * (1 - q * q) * min(1.0, k * 4), 0.1 + 0.5 * k ** 3, 0.0), 11)
    for j in range(26):          # l'eau emportée par les augets : des filets minces qui suivent la roue jusqu'à la rivière
        dx, ray, demi = rf.uniform(-0.38, 0.38), rf.uniform(1.62, 2.0), rf.uniform(0.03, 0.11)
        haut, bas, ph = rf.uniform(0.55, z_l - 0.3), rf.uniform(-1.22, -0.5), rf.uniform(0, 6.28)
        if j < 3:
            haut, bas = z_l - 0.3, -1.22
        demi *= 1.35 if j < 8 else 0.8
        nappe([(xw + dx + 0.05 * math.sin(t * 9 + ph), math.sqrt(max(ray * ray - (haut - (haut - bas) * t - AXE) ** 2, 0.09)) + 0.03 * math.sin(t * 23 + ph * 3),
                haut - (haut - bas) * t) for t in np.linspace(0, 1, 18)], demi, chu, lambda k, q: (0.36 * (1 - q * q) * min(1.0, k * 4), 0.3 * k ** 2, 0), 3)
    # l'écume au pied de la roue, emportée vers l'aval (-y)
    nappe([(xw, y, -1.21) for y in np.linspace(1.6, -2.8, 16)], np.interp(np.linspace(0, 1, 16), (0, 0.3, 1), (0.55, 0.75, 0.95)), chu,
          lambda k, q: (0.3 * max(0.0, 1 - 1.2 * q * q) * min(1.0, k * 5) * (1 - k), 0.85 * (1 - k), 1.0), 9)
    E.fait(m, "mt_flume_eau", lisse=True)


def chapelle(R):
    """La chapelle des Prés : clins blancs, double porte ouverte, hautes fenêtres claires, clocheton sur le faîte ; dedans six bancs, la chaire, un poêle."""
    global rng
    rng = np.random.default_rng(51)
    m = E.M()
    lx, ly, zm, zp = 2.9, 4.4, 3.9, 0.4
    pente = math.radians(45)
    int_ = E.photo("mt_blanc_int", "white_planks_clean", teinte=(0.92, 0.86, 0.74), echelle=1.6)
    for a, b in (((-lx, -ly), (lx, -ly)), ((lx, -ly), (lx, ly)), ((lx, ly), (-lx, ly)), ((-lx, ly), (-lx, -ly))):
        mur_moellons(m, R, a, b, -0.5, zp - 0.02, ep=0.2, h=(0.18, 0.3))
    u = -lx + 0.05          # plancher
    while u < lx - 0.05:
        w = min(0.19, lx - 0.05 - u)
        m.boite((u + 0.003, -ly + 0.05, zp - 0.05), (u + w - 0.003, ly - 0.05, zp), R["parquet"], col=ton(0.8, 1.25))
        u += w
    porte_t = (lx - 1.08, lx + 1.08, 0.0, zp + 2.45)
    fen_c = [(ly + y - 0.46, ly + y + 0.46, 1.22, 3.08) for y in (-2.4, 0.0, 2.4)]          # sur les côtés
    murs = (((-lx, -ly), (lx, -ly), [porte_t]), ((lx, -ly), (lx, ly), fen_c), ((lx, ly), (-lx, ly), []), ((-lx, ly), (-lx, -ly), fen_c))
    for a, b, trous in murs:
        a, b = np.array(a, float), np.array(b, float)
        d = (b - a) / np.linalg.norm(b - a)
        dehors = np.array((d[1], -d[0]))
        L = float(np.linalg.norm(b - a))
        clins(m, R["blanc"], a + dehors * 0.05, b + dehors * 0.05, zp, zm, trous, col=(0.95, 1.06))
        clins(m, int_, a - dehors * 0.05 + d * 0.05, b - dehors * 0.05 - d * 0.05, zp, zm, [(s0 - 0.05, s1 - 0.05, t0, t1) for s0, s1, t0, t1 in trous], ep=0.025, pas=0.21, dehors=False)
        for s0, s1, t0, t1 in trous:          # chambranles, dedans et dehors
            for q in (s0 - 0.04, s1 + 0.04):
                c = a + d * q
                m.boite((c[0] - 0.055, c[1] - 0.055, max(t0, zp)), (c[0] + 0.055, c[1] + 0.055, t1 + 0.04), R["blanc"])
            c = a + d * (s0 + s1) / 2
            for z in (t1 + 0.07,) + ((t0 - 0.04,) if t0 > zp else ()):
                m.boite((c[0] - (s1 - s0) / 2 - 0.14, c[1] - 0.11, z - 0.05), (c[0] + (s1 - s0) / 2 + 0.14, c[1] + 0.11, z + 0.05), R["blanc"], rot=rz(math.atan2(d[1], d[0])))
    for x in (-lx, lx):
        for y in (-ly, ly):
            m.boite((x - 0.11, y - 0.11, zp - 0.02), (x + 0.11, y + 0.11, zm), R["blanc"])
    for x in (-lx, lx):
        for y in (-2.4, 0.0, 2.4):
            fenetre(m, R, x, y, 2.15, 0.9, 1.84, math.copysign(math.pi / 2, x), cadre=R["blanc"], vitre=False)
    h = lx * math.tan(pente)
    retrait = lambda z: (z - zm) / math.tan(pente)
    for a, b in (((-lx, -ly - 0.05), (lx, -ly - 0.05)), ((lx, ly + 0.05), (-lx, ly + 0.05))):
        clins(m, R["blanc"], a, b, zm, zm + h - 0.04, col=(0.95, 1.06), largeur=retrait)
    avant = len(m.V)
    toit(m, R, ly, lx, zm, pente, 0.42, R["toit_sombre"], pignons=False)
    for i in range(avant, len(m.V)):
        m.V[i] = m.V[i] @ rz(math.pi / 2).T
    for y in (-ly - 0.4, ly + 0.4):          # rives et planches de corniche
        for s in (-1, 1):
            m.boite((s * (lx + 0.42) / 2 - (lx + 0.42) * 0.71, y - 0.035, zm + (h - 0.42) / 2 - 0.06), (s * (lx + 0.42) / 2 + (lx + 0.42) * 0.71, y + 0.035, zm + (h - 0.42) / 2 + 0.10), R["blanc"],
                    rot=ry(s * pente))
    fenetre(m, R, 0, -ly - 0.1, 5.0, 0.7, 0.95, 0.0, cadre=R["blanc"])
    # clocheton sur le faîte : souche, abat-son et cloche, flèche de bardeaux, croix
    yc, d = -ly + 1.0, 0.82
    z0 = zm + h - 0.95
    for a, b in (((-d, yc - d), (d, yc - d)), ((d, yc - d), (d, yc + d)), ((d, yc + d), (-d, yc + d)), ((-d, yc + d), (-d, yc - d))):
        clins(m, R["blanc"], a, b, z0, z0 + 1.55, col=(0.95, 1.05), pas=0.15)
    z1 = z0 + 1.55
    for x in (-d, d):
        for y in (yc - d, yc + d):
            m.boite((x - 0.085, y - 0.085, z0), (x + 0.085, y + 0.085, z1 + 1.25), R["blanc"])
    for z in (z1, z1 + 1.25):
        m.boite((-d - 0.16, yc - d - 0.16, z - 0.06), (d + 0.16, yc + d + 0.16, z + 0.07), R["blanc"])
    for k in range(3):
        z = z1 + 0.14 + k * 0.13
        for s in (-1, 1):
            m.boite((-d, yc + s * d - 0.015, z - 0.06), (d, yc + s * d + 0.015, z + 0.06), R["blanc"], rot=rx(s * 0.7))
            m.boite((s * d - 0.015, yc - d, z - 0.06), (s * d + 0.015, yc + d, z + 0.06), R["blanc"], rot=ry(-s * 0.7))
    cz = z1 + 0.62
    m.tube([(0, yc, cz + 0.48), (0, yc, cz + 0.42), (0, yc, cz + 0.12), (0, yc, cz - 0.04), (0, yc, cz - 0.1)], [0.06, 0.17, 0.22, 0.33, 0.34], R["fer"], 16, bout=False)
    m.boite((-d, yc - 0.04, cz + 0.48), (d, yc + 0.04, cz + 0.58), R["rondin"])
    base = np.array((0, yc, z1 + 1.32))
    coins = [(-d - 0.2, -d - 0.2), (d + 0.2, -d - 0.2), (d + 0.2, d + 0.2), (-d - 0.2, d + 0.2)]
    for i in range(4):
        a, b = np.array((*coins[i], 0)), np.array((*coins[(i + 1) % 4], 0))
        for k in range(15):
            t0, t1 = k / 15, (k + 1.35) / 15
            t1 = min(t1, 1.0)
            V = [base + a * (1 - t0) + (0, 0, 2.7 * t0), base + b * (1 - t0) + (0, 0, 2.7 * t0), base + b * (1 - t1) + (0, 0, 2.7 * t1 - 0.02), base + a * (1 - t1) + (0, 0, 2.7 * t1 - 0.02)]
            V = [v + (v - base - (0, 0, v[2] - base[2])) * 0.035 if j < 2 else v for j, v in enumerate(V)]
            L = float(np.linalg.norm(b - a)) * (1 - t0)
            m.ajoute(V, [(0, 1, 2), (0, 2, 3)], [((0, 0), (L, 0), (L, 0.3)), ((0, 0), (L, 0.3), (0, 0.3))], R["toit_sombre"], ton(0.8, 1.2))
    m.boite((-0.035, yc - 0.035, base[2] + 2.55), (0.035, yc + 0.035, base[2] + 3.45), R["fer"])
    m.boite((-0.27, yc - 0.028, base[2] + 3.08), (0.27, yc + 0.028, base[2] + 3.15), R["fer"])
    # la double porte ouverte vers l'intérieur, le perron
    porte(m, R, -0.53, -ly + 0.06, zp, 1.04, 2.42, 1.95, R["blanc"])
    avant = len(m.V)
    porte(m, R, -0.53, -ly + 0.06, zp, 1.04, 2.42, 1.95, R["blanc"])
    for i in range(avant, len(m.V)):
        m.V[i] = m.V[i] * np.array((-1, 1, 1), np.float32)
        m.F[i] = m.F[i][:, ::-1]
        m.UV[i] = m.UV[i][:, ::-1]
    for i in range(3):
        m.boite((-1.6 + i * 0.1, -ly - 1.35 + i * 0.38, -0.3), (1.6 - i * 0.1, -ly - 0.1, 0.13 * (i + 1)), R["moellon"], col=ton(0.75, 1.0))

    # dedans : six bancs, le tapis, l'estrade et la chaire, la croix, le tableau des cantiques, le poêle, les entraits
    for k, y in enumerate((-2.2, -0.75, 0.7)):
        for s in (-1, 1):
            x0, x1 = sorted((s * 0.52, s * 2.45))
            m.boite((x0, y - 0.02, zp + 0.42), (x1, y + 0.34, zp + 0.47), R["planche"], col=ton(0.8, 1.15))
            m.boite((x0, y - 0.075, zp + 0.55), (x1, y - 0.04, zp + 0.95), R["planche"], rot=rx(0.11), col=ton(0.7, 1.05))
            for x in (x0 + 0.03, x1 - 0.03):
                m.boite((x - 0.03, y - 0.1, zp), (x + 0.03, y + 0.36, zp + 0.62), R["planche"], col=ton(0.6, 0.9))
                m.boite((x - 0.03, y - 0.12, zp + 0.62), (x + 0.03, y - 0.02, zp + 1.0), R["planche"], col=ton(0.6, 0.9))
    # le chemin de l'allée : une lirette, tissée de chiffons en travers (des bandes en long et des tirets faisaient un marquage routier)
    y_ = -ly + 0.2
    while y_ < 2.0:
        l_ = min(float(rng.uniform(0.012, 0.05)), 2.0 - y_)
        mat_ = (R["rouge"], R["rouge"], R["laine"], R["toile"], R["laine2"], R["creme"])[int(rng.integers(0, 6))]
        m.boite((-0.4 - float(rng.uniform(0, 0.012)), y_, zp + 0.002), (0.4 + float(rng.uniform(0, 0.012)), y_ + l_, zp + 0.01 + float(rng.uniform(0, 0.003))), mat_, col=ton(0.6, 0.95))
        y_ += l_
    for x in np.arange(-0.4, 0.42, 0.035):
        m.boite((x, 2.0, zp + 0.003), (x + 0.012, 2.09 + rng.uniform(-0.02, 0.02), zp + 0.008), R["creme"])
    # lambris de planches brunes à hauteur d'appui, et sa cimaise
    for a, b, trous in murs:
        a, b = np.array(a, float), np.array(b, float)
        d_ = (b - a) / np.linalg.norm(b - a)
        dehors = np.array((d_[1], -d_[0]))
        L = float(np.linalg.norm(b - a))
        cap_ = rz(math.atan2(d_[1], d_[0]))
        sm = 0.1
        while sm < L - 0.1:
            w_ = min(rng.uniform(0.11, 0.17), L - 0.1 - sm)
            sc = sm + w_ / 2
            if not any(s0 - 0.08 < sc < s1 + 0.08 and t0 < zp + 1.0 for s0, s1, t0, t1 in trous):
                c = a + d_ * sc - dehors * 0.085
                m.boite((c[0] - w_ / 2 + 0.003, c[1] - 0.012, zp), (c[0] + w_ / 2 - 0.003, c[1] + 0.012, zp + 0.98), R["planche"], rot=cap_, col=ton(0.55, 1.0))
                c = a + d_ * sc - dehors * 0.1
                m.boite((c[0] - w_ / 2 - 0.002, c[1] - 0.026, zp + 0.98), (c[0] + w_ / 2 + 0.002, c[1] + 0.026, zp + 1.04), R["planche"], rot=cap_, col=(0.62, 0.55, 0.48))
            sm += w_
    # lampes à pétrole aux murs, entre les fenêtres
    for x in (-lx + 0.2, lx - 0.2):
        for y in (-1.2, 1.2):
            sx_ = math.copysign(1, x)
            m.boite((x + sx_ * 0.05, y - 0.05, zp + 1.68), (x + sx_ * 0.09, y + 0.05, zp + 1.92), R["fer"])
            m.tube([(x + sx_ * 0.05, y, zp + 1.76), (x - sx_ * 0.08, y, zp + 1.72)], 0.008, R["fer"], 6)
            m.tube([(x - sx_ * 0.08, y, zp + 1.72), (x - sx_ * 0.08, y, zp + 1.8), (x - sx_ * 0.08, y, zp + 1.82)], [0.055, 0.065, 0.02], R["fer"], 12)
            m.tube([(x - sx_ * 0.08, y, zp + 1.82), (x - sx_ * 0.08, y, zp + 1.9), (x - sx_ * 0.08, y, zp + 1.99)], [0.028, 0.042, 0.018], R["creme"], 12, bout=False)          # verre dépoli : le verre à vitre faisait une silhouette noire
            m.tube([(x - sx_ * 0.08, y, zp + 1.83), (x - sx_ * 0.08, y, zp + 1.9)], [0.008, 0.001], R["flamme"], 6)
    # livres de cantiques oubliés sur les bancs
    for y in (-2.2, -0.75, 0.7):
        for _ in range(int(rng.integers(2, 5))):
            x = float(rng.choice((-1, 1))) * rng.uniform(0.65, 2.3)
            cap_ = rz(rng.uniform(-0.5, 0.5))
            coul = (R["rouge"], R["laine2"], R["noir"])[int(rng.integers(3))]
            m.boite((x - 0.065, y + 0.07, zp + 0.47), (x + 0.065, y + 0.25, zp + 0.505), coul, rot=cap_)
            m.boite((x - 0.058, y + 0.077, zp + 0.475), (x + 0.066, y + 0.243, zp + 0.5), R["creme"], rot=cap_)
    # deux bouquets d'herbes sèches dans des cruches au pied de l'estrade
    for x in (-1.75, 1.75):
        m.tube([(x, 2.62, zp + 0.18), (x, 2.62, zp + 0.24), (x, 2.62, zp + 0.42), (x, 2.62, zp + 0.5)], [0.07, 0.12, 0.085, 0.06], R["creme"], 14)
        for _ in range(46):
            a_, r_ = rng.uniform(0, 6.28), rng.uniform(0.04, 0.3)
            fin = (x + r_ * math.cos(a_), 2.62 + r_ * math.sin(a_) * 0.6, zp + 0.5 + rng.uniform(0.18, 0.55))
            m.tube([(x, 2.62, zp + 0.46), ((x + fin[0]) / 2, (2.62 + fin[1]) / 2, zp + 0.5 + (fin[2] - zp - 0.5) * 0.65), fin], 0.0035, R["toile"], 4, bout=False)
            m.boite((fin[0] - 0.012, fin[1] - 0.012, fin[2] - 0.02), (fin[0] + 0.012, fin[1] + 0.012, fin[2] + 0.035), (R["toile"], R["laine"], R["creme"])[int(rng.integers(3))])
    # la corde de la cloche, près de la porte
    m.tube([(0.75, -ly + 1.0, zm + 0.6), (0.78, -ly + 0.9, zp + 2.2), (0.77, -ly + 0.92, zp + 1.25)], 0.014, R["toile"], 6, bout=False)
    m.tube([(0.77, -ly + 0.92, zp + 1.25), (0.77, -ly + 0.92, zp + 1.05)], [0.02, 0.045], R["laine"], 10)
    m.boite((-lx + 0.08, 2.35, zp), (lx - 0.08, ly - 0.08, zp + 0.18), R["parquet"], col=(0.8, 0.72, 0.66))
    for x in np.arange(-0.62, 0.62, 0.155):          # la chaire
        m.boite((x, 2.78, zp + 0.18), (x + 0.148, 2.84, zp + 1.18), R["planche"], col=ton(0.6, 1.0))
    for s in (-1, 1):
        m.boite((s * 0.64 - 0.035, 2.78, zp + 0.18), (s * 0.64 + 0.035, 3.3, zp + 1.18), R["planche"], col=ton(0.6, 0.9))
    m.boite((-0.72, 2.7, zp + 1.18), (0.72, 3.12, zp + 1.23), R["planche"], rot=rx(0.14), col=(0.9, 0.82, 0.72))
    m.boite((-0.18, 2.78, zp + 1.25), (0.0, 3.02, zp + 1.29), R["creme"], rot=rx(0.14) @ ry(0.08))
    m.boite((0.0, 2.78, zp + 1.25), (0.18, 3.02, zp + 1.29), R["creme"], rot=rx(0.14) @ ry(-0.08))
    m.boite((-0.07, ly - 0.16, zp + 1.45), (0.07, ly - 0.09, zp + 2.9), R["rondin"], col=(0.8, 0.7, 0.6))
    m.boite((-0.45, ly - 0.16, zp + 2.36), (0.45, ly - 0.09, zp + 2.5), R["rondin"], col=(0.8, 0.7, 0.6))
    m.boite((1.45, ly - 0.14, zp + 1.7), (2.2, ly - 0.1, zp + 2.35), R["planche"], col=(0.45, 0.4, 0.36))
    for k in range(3):
        m.boite((1.55, ly - 0.155, zp + 1.82 + k * 0.17), (2.1, ly - 0.14, zp + 1.93 + k * 0.17), R["creme"])
    for x in (-1.15, 1.15):
        m.tube([(x, 3.55, zp + 0.18), (x, 3.55, zp + 1.05)], [0.03, 0.022], R["fer"], 8)
        m.tube([(x, 3.55, zp + 1.05), (x, 3.55, zp + 1.07)], [0.09, 0.09], R["fer"], 12)
        m.tube([(x, 3.55, zp + 1.07), (x, 3.55, zp + 1.27)], 0.025, R["creme"], 8)
    sx, sy = -2.05, 1.65          # le poêle et son tuyau
    for dx in (-0.2, 0.2):
        for dy in (-0.14, 0.14):
            m.tube([(sx + dx * 1.15, sy + dy * 1.15, zp), (sx + dx, sy + dy, zp + 0.2)], 0.02, R["fer"], 6)
    m.tube([(sx - 0.33, sy, zp + 0.45), (sx - 0.3, sy, zp + 0.45), (sx + 0.3, sy, zp + 0.45), (sx + 0.33, sy, zp + 0.45)], [0.12, 0.25, 0.25, 0.12], R["fer"], 18)
    m.tube([(sx, sy, zp + 0.68), (sx, sy, zm + 0.5), (sx + 0.25, sy, zm + 1.1)], 0.07, R["fer"], 10, bout=False)
    m.boite((sx - 0.5, sy - 0.4, zp + 0.001), (sx + 0.5, sy + 0.4, zp + 0.02), R["moellon"], col=(0.6, 0.58, 0.55))
    for y in (-2.9, -0.7, 1.5, 3.4):
        rondin(m, (-lx + 0.05, y, zm - 0.06), (lx - 0.05, y, zm - 0.06), 0.085, R["rondin"])
    meuble(m, "Chandelier_02", (0.0, -0.4, zm - 0.95), 0.0, 0.8)
    m.tube([(0, -0.4, zm - 0.1), (0, -0.4, zm - 0.45)], 0.006, R["fer"], 5)
    E.fait(m, "mt_chapelle", lisse=False)

    # stèles et palissade du petit cimetière (posées par tools/montagne_vie.py, chacune à la hauteur du sol)
    for q, (w, hs, rond) in enumerate(((0.52, 0.85, 1.0), (0.42, 0.62, 0.45), (0.6, 0.7, 0.12))):
        m = E.M()
        pts = [(-w / 2, -0.25)] + [(-w / 2 * math.cos(a), hs - w / 2 * rond + w / 2 * rond * math.sin(a)) for a in np.linspace(0, math.pi, 9)] + [(w / 2, -0.25)]
        n = len(pts)
        V = [(x, -0.045, z) for x, z in pts] + [(x, 0.045, z) for x, z in pts]
        F, UV = [], []
        for i in range(1, n - 1):
            F += [(0, i + 1, i), (n, n + i, n + i + 1)]
        for i in range(n):
            j = (i + 1) % n
            F += [(i, j, n + j), (i, n + j, n + i)]
        UV = [[(V[k][0] + V[k][1] + q, V[k][2]) for k in f] for f in F]
        m.ajoute(V, F, UV, R["moellon"], (0.95, 0.95, 0.93))
        moellon(m, R["moellon"], (0, 0, 0.02), (w / 2 + 0.07, 0.11, 0.09), 0.0, (0.55, 0.57, 0.5))
        E.fait(m, f"mt_stele_{'abc'[q]}", lisse=False)
    m = E.M()
    for x in (-1.5, 0.0, 1.5):
        m.boite((x - 0.045, -0.02, -0.25), (x + 0.045, 0.07, 0.86), R["bois_gris"], col=ton(0.8, 1.1))
    for z in (0.22, 0.66):
        m.boite((-1.5, 0.02, z - 0.035), (1.5, 0.06, z + 0.035), R["bois_gris"], col=ton(0.8, 1.1))
    for i in range(19):
        x = -1.44 + i * 0.16
        hp = 0.8 + rng.uniform(-0.04, 0.04)
        m.boite((x - 0.03, -0.02, 0.06), (x + 0.03, 0.015, hp), R["blanc"], rot=ry(rng.uniform(-0.04, 0.04)), col=ton(0.75, 1.05))
    E.fait(m, "mt_palis", lisse=False)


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
    moulin(dict(R, bardeau=E.photo("mt_bardeau_moulin", "rough_wood", teinte=(1.95, 1.82, 1.62), echelle=1.1),          # bardeaux de fente grisés par les ans
                moellon=E.photo("mt_moellon_moulin", "rock_boulder_dry", teinte=(0.42, 0.39, 0.34), echelle=1.3, mousse=0.42, rug=0.9)))
    barrage(R)
    chapelle(R)
    ouvrages(R)
