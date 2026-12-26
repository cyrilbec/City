"""Gabarits des bâtiments : bâtiment général (commerces, entrepôts, halles, hangars, usines, écoles, gares...), shotgun, manoir, église.

Mêmes conventions que gabarits.py : mètres, z en haut, façade vers -y, origine au sol au milieu de l'emprise. Les murs sont bâtis
à plat dans leur repère (face au plan y = 0) puis placés ; les intérieurs ne sont pas visibles (fond sombre derrière les baies).
"""
import math

from gabarits import (BOIS, Gabarit, T, assises_brique, choix, clins, entier, escalier, fenetre, garde_corps, morceaux_de, nombre, oui,
                      pan_de_toit, place, porte, texte)

PI = math.pi
MACONNE = {"brique": "mur_brique", "brique_sombre": "mur_brique_sombre", "brique_chaulee": "mur_brique_blanche", "pierre": "mur_pierre"}
MURS = BOIS + list(MACONNE) + ["tole"]
COUVERTURES = ["tole", "bardeau", "ardoise"]


def V(*a):
    from mathutils import Vector
    return Vector(a)


def plan(u=(1, 0, 0), v=(0, 0, 1), o=(0, 0, 0)):
    """UV en mètres sur les axes du repère : l'appareil d'un mur reste continu d'un panneau à l'autre."""
    return (V(*u), V(*v), V(*o))


# ------------------------------------------------------------------ murs
def haut_de(larg, H, pignon):
    """Bord supérieur du mur en x ; pignon : (gauche, milieu, droite) au-dessus de H."""
    g, c, d = pignon

    def f(x):
        t = max(-1.0, min(1.0, x / (larg / 2)))
        return H + (c + (g - c) * -t if t < 0 else c + (d - c) * t)
    return f


def mur(m, larg, z0, H, mat, baies, M, pignon=(0, 0, 0), style="clins", fin=True, volets=None, boiseries="peint_blanc", portes="peint_vert", vitres="verre", collision=True):
    """Mur de larg m, de z0 à H, avec ses baies (genre, x, z du bas, largeur, hauteur), placé par la matrice M.
    fin : détails des petits bâtiments (chanfreins) ; sinon planches plus larges et sans chanfrein."""
    d, nc = m.depuis(), len(m.colliders)
    haut = haut_de(larg, H, pignon)
    pointe = max(pignon)
    macon = MACONNE.get(mat)
    trous = [(x - w / 2, x + w / 2, zb, zb + h) for g, x, zb, w, h in baies]
    a0, a1 = -larg / 2, larg / 2
    coupes = sorted({a0, a1} | {min(a1, max(a0, c)) for t in trous for c in t[:2]})

    def pans(y0, y1, mm, uv=None, **kw):
        for u, w in zip(coupes, coupes[1:]):
            if w - u < 0.01:
                continue
            occupe = sorted((c, e) for a, b, c, e in trous if a < (u + w) / 2 < b)
            z = z0
            for c, e in occupe + [(H, H)]:
                if c - z > 0.02:
                    m.boite(u, w, y0, y1, z, c, mm, uv=uv, fil=[0, 0, 1], **kw)
                z = max(z, e)
        if pointe > 0.05:
            g, c, dr = pignon
            pts = [(a0, H), (a1, H)] + ([(a1, H + dr)] if dr > 0.01 else []) + ([(0, H + c)] if abs(c - (g + dr) / 2) > 0.01 or not (g or dr) else []) + ([(a0, H + g)] if g > 0.01 else [])
            m.prisme(pts, y0, y1, "xz", mm, uv=uv, fil=(0, 0, 1), **kw)

    if macon:
        pans(0.0, 0.26, macon, uv=plan(), var=0.04, biseau=0.0)
        # soubassement de pierre et corniche à deux ressauts
        for u, w in morceaux_de(a0, a1, [(a, b) for a, b, c, e in trous if c < z0 + 0.45]):
            m.boite(u - 0.001, w + 0.001, -0.05, -0.001, z0, z0 + 0.42, "mur_pierre", uv=plan(), var=0.05, biseau=0.0)
        if pointe < 0.05:
            for k, (dz, s) in enumerate(((0.30, 0.05), (0.18, 0.10))):
                m.boite(a0 - s, a1 + s, -s, -0.001, H - dz, H - dz + 0.11, macon if k == 0 else "mur_brique_sombre", uv=plan(), var=0.06, biseau=0.0)
    else:
        pans(0.012, 0.07, "sombre", var=0.0, biseau=0.0)
        bis = 0.0025 if fin else 0.0
        if mat == "tole":
            pas, x = 0.10, a0
            while x < a1 - 0.05:
                xb = min(x + 0.76, a1)
                bords = sorted({x, xb} | {c for t in trous for c in t[:2] if x + 0.03 < c < xb - 0.03})
                for u, w in zip(bords, bords[1:]):
                    for za, zc in morceaux_de(z0, H + pointe, [(c, e) for a, b, c, e in trous if a < (u + w) / 2 < b]):
                        n = max(2, int(round((w - u) / (pas / 5))))
                        secs = []
                        for j in range(n + 1):
                            xx = u + (w - u) * j / n
                            zt = min(zc, haut(xx))
                            if zt < za + 0.03:
                                continue
                            yy = -0.014 - 0.010 * math.cos(2 * PI * (xx - a0) / pas)
                            secs.append([(xx, yy, za), (xx, yy, zt), (xx, yy + 0.0025, zt), (xx, yy + 0.0025, za)])
                        if len(secs) > 1:
                            m.loft(secs, "tole_rouillee" if m.r.random() < 0.28 else "tole_ondulee", lisse=True, biseau=0.0, var=0.15, fil=(0, 0, 1), uv=plan(o=(a0, 0, -m.r.uniform(0, 2))))
                x += 0.763
        elif style == "planches":
            large = 0.21 if fin else 0.30
            x = a0
            while x < a1 - 0.03:
                w = min(large * m.r.uniform(0.85, 1.15), a1 - x)
                if a1 - x - w < 0.06:
                    w = a1 - x
                cx = x + w / 2
                sous = [(x, x + w)]
                for a, b, c, e in trous:                                    # la planche est refendue au bord des baies
                    sous = [q for u, v in sous for q in ([(u, v)] if b <= u or a >= v else morceaux_de(u, v, [(a, b)]) + [(max(u, a), min(v, b))])]
                for u, v in sous:
                    um = (u + v) / 2
                    if v - u < 0.03:
                        continue
                    for za, zc in morceaux_de(z0, haut(um), [(c, e) for a, b, c, e in trous if a < um < b]):
                        m.planche((um, -0.012, za + m.r.uniform(-.008, .008)), (um, -0.012, zc), v - u - 0.008, 0.022, mat, var=0.16, segments=2 if fin else 1, **({} if fin else {"biseau": 0.0}))
                if fin and x > a0 + 0.05:
                    for za, zc in morceaux_de(z0 + 0.01, haut(x) - 0.02, [(c, e) for a, b, c, e in trous if a - 0.03 < x < b + 0.03]):
                        m.planche((x, -0.033, za), (x, -0.033, zc), 0.045, 0.018, mat, segments=1)
                x += w
        else:
            pas = 0.17 if fin else 0.21
            clins(m, a0, a1, z0 - 0.02, H, mat, trous, pas=pas, biseau=bis)
            if pointe > 0.05:
                def largeur(z):
                    xs = [a0 + larg * i / 80 for i in range(81) if haut(a0 + larg * i / 80) >= z]
                    return (min(xs), max(xs)) if xs else (0, 0)
                clins(m, a0, a1, H, H + pointe, mat, trous, largeur=largeur, pas=pas, biseau=bis)

    for genre, x, zb, w, h in baies:
        baie(m, genre, x, zb, w, h, mat, macon, volets, boiseries, portes, vitres)
    if collision:
        ouvertes = [(x - w / 2, x + w / 2) for g, x, zb, w, h in baies if g == "ouverte"]
        for u, w in morceaux_de(a0, a1, ouvertes):
            m.collision(u, w, -0.04, 0.26 if macon else 0.1, z0, H)
    place(m, d, nc, M)


def baie(m, genre, x, zb, w, h, mat, macon, volets, boiseries, portes, vitres):
    """Une baie et sa menuiserie, dans le repère du mur."""
    r = 0.10 if macon else 0.0                       # en retrait dans la maçonnerie
    fond = 0.22 if macon else 0.11
    if genre not in ("ogive",):
        m.boite(x - w / 2, x + w / 2, fond, fond + 0.02, zb, zb + h, "sombre", var=0.0, biseau=0.0)
    if macon and genre != "ogive":
        if genre in ("fenetre", "haute", "cintree", "vitrine"):
            m.boite(x - w / 2 - 0.1, x + w / 2 + 0.1, -0.075, 0.10, zb - 0.10, zb - 0.005, "mur_pierre", uv=plan(), biseau=0.0)
        if genre == "cintree":                       # arc de briques posées sur chant
            R = w * 0.82
            a = math.asin(min(0.98, w / 2 / R))
            n = max(7, int(2 * a * R / 0.085))
            for i in range(n):
                t = -a + 2 * a * (i + 0.5) / n
                cx, cz = x + R * math.sin(t), zb + h + 0.14 - R * (1 - math.cos(t))
                m.boite(cx - 0.033, cx + 0.033, -0.022, 0.05, cz - 0.14, cz + 0.11, "brique", rot=(0, t, 0), var=0.3, biseau=0.0)
            m.boite(x - w / 2 - 0.02, x + w / 2 + 0.02, -0.004, 0.02, zb + h - 0.10, zb + h + 0.02, macon, uv=plan(), biseau=0.0)
        else:
            m.boite(x - w / 2 - 0.12, x + w / 2 + 0.12, -0.03, 0.08, zb + h + 0.002, zb + h + 0.19, "mur_pierre", uv=plan(), biseau=0.0)
    d = m.depuis()
    if genre == "fenetre":
        fenetre(m, x, zb, w - 0.14 if not macon else w - 0.16, h - 0.1, volets, boiseries, m.r.random() < 0.8)
    elif genre in ("haute", "cintree"):              # grande fenêtre d'atelier à petits carreaux
        e = 0.07
        for u in (x - w / 2, x + w / 2 - e):
            m.boite(u, u + e, -0.02, 0.06, zb, zb + h, boiseries, biseau=0.002)
        for z in (zb, zb + h - e):
            m.boite(x - w / 2 + e, x + w / 2 - e, -0.02, 0.06, z, z + e, boiseries, biseau=0.002)
        nx, nz = max(2, int(round(w / 0.42))), max(2, int(round(h / 0.55)))
        for i in range(1, nx):
            u = x - w / 2 + i * w / nx
            m.boite(u - 0.015, u + 0.015, 0.0, 0.035, zb + e, zb + h - e, boiseries, biseau=0.0)
        for i in range(1, nz):
            z = zb + i * h / nz
            m.boite(x - w / 2 + e, x + w / 2 - e, 0.005, 0.03, z - 0.013, z + 0.013, boiseries, biseau=0.0)
        for i in range(nx):
            for j in range(nz):
                if m.r.random() > 0.06:                              # quelques carreaux manquent
                    m.boite(x - w / 2 + i * w / nx + 0.01, x - w / 2 + (i + 1) * w / nx - 0.01, 0.018, 0.022,
                            zb + j * h / nz + 0.01, zb + (j + 1) * h / nz - 0.01, vitres, var=0.0)
    elif genre == "vitrine":
        e = 0.09
        for u in (x - w / 2, x + w / 2 - e):
            m.boite(u, u + e, -0.07, 0.06, zb - 0.55, zb + h + 0.02, boiseries)
        for z, ep in ((zb - 0.06, 0.09), (zb + h - 0.55, 0.07), (zb + h - 0.06, 0.10)):
            m.boite(x - w / 2 + e, x + w / 2 - e, -0.065, 0.05, z, z + ep, boiseries)
        m.boite(x - w / 2 + e, x + w / 2 - e, -0.02, 0.02, zb - 0.55, zb - 0.061, portes)          # allège à panneaux
        n = max(1, int(w / 0.8))
        for i in range(n):
            u = x - w / 2 + e + i * (w - 2 * e) / n
            m.boite(u + 0.06, u + (w - 2 * e) / n - 0.06, -0.04, -0.021, zb - 0.47, zb - 0.14, portes)
        n = max(1, int(round((w - 2 * e) / 0.95)))
        for i in range(1, n):
            u = x - w / 2 + e + i * (w - 2 * e) / n
            m.boite(u - 0.022, u + 0.022, -0.035, 0.03, zb + 0.03, zb + h - 0.06, boiseries)
        m.boite(x - w / 2 + e, x + w / 2 - e, -0.004, 0.002, zb + 0.03, zb + h - 0.06, vitres, var=0.0)
    elif genre == "porte":
        porte(m, x, zb, w - 0.18, h - 0.1, portes, boiseries)
    elif genre == "double":
        for s in (-1, 1):
            a, b = sorted((x + s * 0.008, x + s * (w / 2 - 0.085)))
            m.boite(a, b, 0.0, 0.045, zb + 0.01, zb + 0.95, portes)
            m.boite(a + 0.09, b - 0.09, -0.012, -0.001, zb + 0.16, zb + 0.82, portes)
            for u, v in ((a, a + 0.09), (b - 0.09, b)):
                m.boite(u, v, 0.0, 0.045, zb + 0.951, zb + h - 0.1, portes)
            m.boite(a + 0.091, b - 0.091, 0.0, 0.045, zb + h - 0.2, zb + h - 0.1, portes)
            m.boite(a + 0.09, b - 0.09, 0.018, 0.022, zb + 0.95, zb + h - 0.19, vitres, var=0.0)
            m.tube([(x + s * 0.09, -0.01, zb + 1.0), (x + s * 0.09, -0.06, zb + 1.0)], 0.022, "laiton", 8)
        for u in (x - w / 2, x + w / 2 - 0.085):
            m.boite(u, u + 0.085, -0.05, 0.07, zb, zb + h, boiseries)
        m.boite(x - w / 2 - 0.02, x + w / 2 + 0.02, -0.065, 0.07, zb + h - 0.09, zb + h + 0.02, boiseries)
    elif genre == "grande":                          # porte coulissante à rail, entrouverte
        lv = w / 2 + 0.06
        ouv = m.r.uniform(0.0, 0.55) * w / 2
        for s in (-1, 1):
            x0 = x + s * lv / 2 + (s * ouv if s > 0 else 0)
            yy = -0.085 if s > 0 else -0.07
            n = max(3, int(lv / 0.22))
            for i in range(n):
                u = x0 - lv / 2 + (i + 0.5) * lv / n
                m.planche((u, yy, zb + 0.03), (u, yy, zb + h - 0.02), lv / n - 0.008, 0.028, portes, segments=1)
            for z in (zb + 0.22, zb + h - 0.22):
                m.boite(x0 - lv / 2 + 0.02, x0 + lv / 2 - 0.02, yy - 0.04, yy - 0.015, z - 0.07, z + 0.07, portes)
            m.prisme([(x0 - lv / 2 + 0.05, zb + 0.3), (x0 - lv / 2 + 0.19, zb + 0.3), (x0 + lv / 2 - 0.05, zb + h - 0.3), (x0 + lv / 2 - 0.19, zb + h - 0.3)],
                     yy - 0.036, yy - 0.015, "xz", portes, fil=(lv, 0, h - 0.6))
            for u in (x0 - lv * 0.3, x0 + lv * 0.3):
                m.boite(u - 0.025, u + 0.025, yy - 0.05, yy - 0.04, zb + h - 0.1, zb + h + 0.09, "fer")
        m.boite(x - w - 0.02, x + w + 0.02, -0.135, -0.10, zb + h + 0.07, zb + h + 0.11, "fer_rouille", fil=[1, 0, 0])
    elif genre == "ouverte":
        for u in (x - w / 2, x + w / 2 - 0.14):
            m.boite(u, u + 0.14, -0.04, 0.12, zb, zb + h, "cypres_sombre")
        m.boite(x - w / 2 - 0.05, x + w / 2 + 0.05, -0.05, 0.12, zb + h, zb + h + 0.2, "cypres_sombre")
    elif genre == "ogive":
        ogive(m, x, zb, w, h, mat, macon, boiseries, vitres)
    elif genre == "lucarne":                         # volet de bois ou évent d'un pignon
        n = max(3, int(h / 0.09))
        for i in range(n):
            z = zb + (i + 0.5) * h / n
            m.boite(x - w / 2 + 0.05, x + w / 2 - 0.05, -0.035, -0.012, z - h / n * 0.36, z + h / n * 0.30, boiseries, rot=(-0.45, 0, 0))
        for u in (x - w / 2, x + w / 2 - 0.05):
            m.boite(u, u + 0.05, -0.05, 0.06, zb, zb + h, boiseries)
        for z in (zb - 0.05, zb + h):
            m.boite(x - w / 2 - 0.03, x + w / 2 + 0.03, -0.055, 0.06, z, z + 0.05, boiseries)
    if r and genre in ("fenetre", "porte", "double", "haute", "cintree", "vitrine"):
        m.transforme(d, T(0, r, 0))


def ogive(m, x, zb, w, h, mat, macon, boiseries, vitres):
    """Fenêtre en arc brisé : les écoinçons comblent la découpe rectangulaire du mur."""
    hn = max(h - w * 0.87, h * 0.45)                 # naissance de l'arc
    ha = h - hn

    def arc(demi, haut, n=8):
        """Arc brisé de (demi, 0) à (-demi, 0), flèche haut."""
        k = (haut * haut - demi * demi) / (2 * demi)
        R = demi + k
        a1 = math.asin(min(1.0, haut / R))
        droit = [(-k + R * math.cos(a1 * i / n), R * math.sin(a1 * i / n)) for i in range(n + 1)]
        return droit + [(-a, b) for a, b in reversed(droit[:-1])]
    a = arc(w / 2, ha - 0.005)
    mm = macon or ("tole_ondulee" if mat == "tole" else mat)
    for s in (-1, 1):
        cote = [(u, v) for u, v in a if u * s >= -1e-6]
        if s < 0:
            cote = cote[::-1]
        pts = [(x + u, zb + hn + v) for u, v in cote] + [(x, zb + h), (x + s * w / 2, zb + h)]
        m.prisme(pts, -0.028 if not macon else 0.0, 0.0 if not macon else 0.26, "xz", mm, uv=plan() if macon else None, biseau=0.0, fil=(0, 0, 1))
    y = 0.09 if macon else -0.02
    m.boite(x - w / 2, x + w / 2, y + 0.13, y + 0.15, zb, zb + h, "sombre", var=0.0, biseau=0.0)
    ext = [(x - w / 2, zb)] + [(x + w / 2, zb)] + [(x + u, zb + hn + v) for u, v in a]
    e = 0.08
    ai = arc(w / 2 - e, ha - e * 1.2)
    inte = [(x - w / 2 + e, zb + e)] + [(x + w / 2 - e, zb + e)] + [(x + u, zb + hn + v) for u, v in ai]
    m.anneau(ext, inte, y - 0.04, y + 0.05, boiseries, var=0.03, biseau=0.0)
    m.prisme(inte, y + 0.012, y + 0.016, "xz", vitres, var=0.0, biseau=0.0, fil=(0, 0, 1))
    m.boite(x - 0.022, x + 0.022, y - 0.02, y + 0.03, zb + e, zb + h - e * 1.6, boiseries, biseau=0.002)
    n = max(2, int(hn / 0.45))
    for i in range(1, n + 1):
        z = zb + i * hn / n
        m.boite(x - w / 2 + e, x + w / 2 - e, y - 0.012, y + 0.025, z - 0.015, z + 0.015, boiseries, biseau=0.0)
    m.boite(x - w / 2 - 0.06, x + w / 2 + 0.06, y - 0.11, y + 0.05, zb - 0.09, zb, "mur_pierre" if macon else boiseries, biseau=0.0)


# ------------------------------------------------------------------ toits
def pan(m, xc, long_x, y0, z0, y1, z1, toit, k=0.0, grand=False):
    if toit == "tole":
        pan_de_toit(m, xc, long_x, y0, z0, y1, z1, "tole", k=k, pts_onde=4 if grand else 6)
    elif toit == "ardoise":
        pan_de_toit(m, xc, long_x, y0, z0, y1, z1, "ardoise", k=k, pas=0.30 if grand else 0.20, large=(0.28, 0.4) if grand else (0.2, 0.28))
    else:
        pan_de_toit(m, xc, long_x, y0, z0, y1, z1, "bardeau", k=k, pas=0.30 if grand else 0.165, large=(0.22, 0.42) if grand else (0.09, 0.2))


def toit_pignon(m, W, D, H, pente, toit, bois, deb=0.32, grand=False, rives_=True):
    """Deux pans, faîte le long de x, sur une boîte W x D centrée ; rend la hauteur du faîte."""
    t = math.tan(math.radians(pente))
    zf = H + D / 2 * t + 0.07
    lx = W + 2 * deb
    for s in (-1, 1):
        pan(m, 0, lx, s * (D / 2 + deb), H + 0.07 - deb * t, 0.0, zf, toit, grand=grand)
        for sx in (-1, 1):
            if rives_:
                m.planche((sx * (lx / 2 + 0.012), s * (D / 2 + deb), H + 0.04 - deb * t), (sx * (lx / 2 + 0.012), 0.0, zf - 0.03), 0.18, 0.028, bois, dehors=(sx, 0, 0))
        m.planche((-lx / 2, s * (D / 2 + deb - 0.012), H - deb * t - 0.03), (lx / 2, s * (D / 2 + deb - 0.012), H - deb * t - 0.03), 0.13, 0.025, bois, dehors=(0, s, 0))
        m.collision_points([(x, y, z + dz) for x in (-lx / 2, lx / 2) for y, z in ((s * (D / 2 + deb), H - deb * t), (0.0, zf)) for dz in (-0.05, 0.12)])
    faitiere(m, -lx / 2 - 0.02, lx / 2 + 0.02, zf + 0.085, t, toit)
    return zf


def faitiere(m, x0, x1, z, t, toit, y=0.0):
    mat = "tole_ondulee" if toit == "tole" else "zinc" if toit == "ardoise" else "cypres_sombre"
    for s in (-1, 1):
        m.planche((x0, y + s * 0.075, z - 0.075 * t), (x1, y + s * 0.075, z - 0.075 * t), 0.18, 0.02, mat, dehors=(0, s * t, 1), segments=2)


def toit_croupe(m, W, D, H, pente, toit, bois, deb=0.45, grand=False):
    """Quatre pans, faîte le long de x (W >= D)."""
    D = min(D, W - 0.3)
    t = math.tan(math.radians(pente))
    c = math.cos(math.radians(pente))
    zf = H + D / 2 * t + 0.07
    ze = H + 0.07 - deb * t
    for s in (-1, 1):
        pan(m, 0, W + 2 * deb, s * (D / 2 + deb), ze, 0.0, zf, toit, k=c, grand=grand)
        d = m.depuis()
        pan(m, 0, D + 2 * deb, -(D / 2 + deb), ze, 0.0, zf, toit, k=c, grand=grand)
        m.transforme(d, T(s * (W / 2 - D / 2), 0, 0, rz=s * PI / 2))
    mat = "tole_ondulee" if toit == "tole" else "zinc" if toit == "ardoise" else "cypres_sombre"
    bx = (W - D) / 2
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.planche((sx * (W / 2 + deb), sy * (D / 2 + deb), ze + 0.075), (sx * bx, 0, zf + 0.085), 0.20, 0.03, mat, dehors=(sx * t, sy * t, 1.4), segments=2)
        m.planche((-(W / 2 + deb), sx * (D / 2 + deb - 0.012), ze - 0.075), (W / 2 + deb, sx * (D / 2 + deb - 0.012), ze - 0.075), 0.14, 0.025, bois, dehors=(0, sx, 0))
        m.planche((sx * (W / 2 + deb - 0.012), -(D / 2 + deb), ze - 0.075), (sx * (W / 2 + deb - 0.012), D / 2 + deb, ze - 0.075), 0.14, 0.025, bois, dehors=(sx, 0, 0))
    if bx > 0.1:
        faitiere(m, -bx - 0.05, bx + 0.05, zf + 0.09, t, toit)
    m.collision_points([(sx * (W / 2 + deb), sy * (D / 2 + deb), ze - 0.05) for sx in (-1, 1) for sy in (-1, 1)] + [(sx * bx, 0, zf + 0.12) for sx in (-1, 1)])
    return zf


def auvent(m, x0, x1, yf, prof, z, toit, bois, poteaux=True, sens=-1, grand=False, pas=3.0, z_sol=0.0):
    """Toit en appentis contre une façade au plan y = yf, qui avance de prof vers -y (sens) ; z : sous la rive."""
    ye = yf + sens * prof
    L, xc = x1 - x0, (x0 + x1) / 2
    zh = z + prof * 0.22
    pan(m, xc, L + 0.2, ye + sens * 0.15, z + 0.06, yf, zh + 0.06, toit, grand=grand)
    m.boite(x0, x1, ye - 0.06, ye + 0.06, z - 0.17, z - 0.02, bois)
    n = max(1, int(round(L / pas)))
    for i in range(n + 1):
        x = x0 + 0.08 + i * (L - 0.16) / n
        m.planche((x, ye + sens * 0.02, z - 0.0), (x, yf, zh - 0.02), 0.07, 0.09, bois, dehors=(0, 0, 1), segments=1)
        if poteaux:
            m.boite(x - 0.065, x + 0.065, ye - 0.065, ye + 0.065, z_sol, z - 0.171, bois)
            m.boite(x - 0.085, x + 0.085, ye - 0.085, ye + 0.085, z_sol, z_sol + 0.14, bois)
            for s in (-1, 1):
                if x0 + 0.1 < x + s * 0.5 < x1 - 0.1:
                    m.planche((x, ye, z - 0.75), (x + s * 0.5, ye, z - 0.2), 0.07, 0.05, bois, segments=1)
            m.collision(x - 0.07, x + 0.07, ye - 0.07, ye + 0.07, z_sol, z)
        else:
            m.planche((x, yf - sens * 0.0, z - 0.85), (x, ye - sens * 0.3, z - 0.1), 0.08, 0.07, bois, dehors=(1, 0, 0), segments=1)
    m.collision_points([(x, y, zz + dz) for x in (x0, x1) for y, zz in ((ye, z), (yf, zh)) for dz in (-0.03, 0.12)])


def plancher(m, x0, x1, y0, y1, z, mat="cypres", pas=0.2, fin=False):
    """Platelage à planches le long de y."""
    n = max(1, int(round((x1 - x0) / pas)))
    for i in range(n):
        x = x0 + (i + 0.5) * (x1 - x0) / n
        m.planche((x, y0, z - 0.02), (x, y1, z - 0.02), (x1 - x0) / n - 0.012, 0.04, mat, dehors=(0, 0, 1), segments=2 if fin else 1, var=0.2, **({} if fin else {"biseau": 0.0}))


def piles(m, W, D, s, mat="brique", pas=3.0, y0=None):
    """Piliers sous un plancher à la hauteur s."""
    if s < 0.12:
        m.boite(-W / 2, W / 2, -D / 2, D / 2, 0, max(0.04, s - 0.03), "cypres_sombre", biseau=0.0)
        return
    nx, ny = max(1, int(round(W / pas))), max(1, int(round(D / pas)))
    for i in range(nx + 1):
        for j in range(ny + 1):
            x, y = -W / 2 + 0.18 + i * (W - 0.36) / nx, -D / 2 + 0.18 + j * (D - 0.36) / ny
            if 0 < i < nx and 0 < j < ny:
                m.boite(x - 0.15, x + 0.15, y - 0.15, y + 0.15, 0, s - 0.12, "mur_brique" if mat == "brique" else mat, uv=plan(), fil=[0, 0, 1], biseau=0.0)
            else:
                assises_brique(m, x - 0.19, x + 0.19, y - 0.19, y + 0.19, 0, s - 0.12, mat) if s < 1.3 and (W * D) < 260 else m.boite(x - 0.19, x + 0.19, y - 0.19, y + 0.19, 0, s - 0.12, "mur_brique", uv=plan(), fil=[0, 0, 1], biseau=0.0)
            m.collision(x - 0.19, x + 0.19, y - 0.19, y + 0.19, 0, s - 0.12)
    for j in range(ny + 1):
        y = -D / 2 + 0.18 + j * (D - 0.36) / ny
        m.boite(-W / 2, W / 2, y - 0.08, y + 0.08, s - 0.12, s - 0.001, "cypres_sombre", biseau=0.0)
    m.collision(-W / 2, W / 2, -D / 2, D / 2, s - 0.12, s)


def enseigne_murale(m, chaine, x, y, z, larg, haut, fond="peint_vert", lettres="peint_creme"):
    n = max(1, int(round(haut / 0.18)))
    for i in range(n):
        zz = z - haut / 2 + (i + 0.5) * haut / n
        m.planche((x - larg / 2, y, zz), (x + larg / 2, y, zz), haut / n - 0.004, 0.028, fond, jeu=0.5, segments=2)
    for sz in (-1, 1):
        m.boite(x - larg / 2 - 0.03, x + larg / 2 + 0.03, y - 0.035, y + 0.012, z + sz * haut / 2 - 0.02, z + sz * haut / 2 + 0.02, lettres)
    m.texte(chaine, (x, y - 0.015, z), haut * 0.5, lettres, larg * 0.9)


def cheminee_de_toit(m, x, y, z0, z1, cote=0.55, mat="brique"):
    assises_brique(m, x - cote / 2, x + cote / 2, y - cote / 2, y + cote / 2, z0, z1, mat)
    assises_brique(m, x - cote / 2 - 0.05, x + cote / 2 + 0.05, y - cote / 2 - 0.05, y + cote / 2 + 0.05, z1, z1 + 0.14, mat)
    for s in (-1, 1):
        m.tour([(0.06, z1 + 0.14), (0.095, z1 + 0.14), (0.085, z1 + 0.42), (0.065, z1 + 0.42)], 10, "terre_cuite", centre=(x + s * cote * 0.2, y, 0), lisse=True)


def clocheton(m, x, y, z, bois, toit="tole"):
    """Petit campanile à quatre poteaux et sa cloche (écoles, halles)."""
    m.boite(x - 0.75, x + 0.75, y - 0.75, y + 0.75, z - 0.5, z + 0.35, bois)
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.boite(x + sx * 0.6 - 0.06, x + sx * 0.6 + 0.06, y + sy * 0.6 - 0.06, y + sy * 0.6 + 0.06, z + 0.35, z + 1.55, bois)
        m.boite(x - 0.66, x + 0.66, y + sx * 0.6 - 0.05, y + sx * 0.6 + 0.05, z + 1.55, z + 1.72, bois)
        m.boite(x + sx * 0.6 - 0.05, x + sx * 0.6 + 0.05, y - 0.55, y + 0.55, z + 1.55, z + 1.72, bois)
    m.tour([(0, 1.45), (0.09, 1.44), (0.16, 1.32), (0.19, 1.08), (0.30, 0.90), (0.27, 0.88), (0.17, 1.04), (0.0, 1.30)], 20, "laiton", centre=(x, y, z), lisse=True)
    for i, (dx, dy) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
        a, b = V(x + dx * 0.9 - dy * 0.9, y + dy * 0.9 + dx * 0.9, z + 1.72), V(x + dx * 0.9 + dy * 0.9, y + dy * 0.9 - dx * 0.9, z + 1.72)
        s = V(x, y, z + 2.55)
        n = (b - a).cross(s - a).normalized() * 0.035
        if n.z < 0:
            n = -n
        m.piece([a, b, s, a + n, b + n, s + n], [[0, 1, 2], [5, 4, 3], [0, 3, 4, 1], [1, 4, 5, 2], [2, 5, 3, 0]], "tole_ondulee" if toit == "tole" else toit, fil=(0, 0, 1), biseau=0.0)
    m.tube([(x, y, z + 2.5), (x, y, z + 2.95)], 0.018, "fer", 6)


def roue_a_aubes(m, x, y, r, large=1.0):
    """Roue de moulin contre un mur latéral (axe le long de x), l'axe à r - 0.35 m."""
    zc = r - 0.02
    for dx in (-large / 2, large / 2):
        m.tour([(r - 0.42, -0.04), (r - 0.28, -0.04), (r - 0.28, 0.04), (r - 0.42, 0.04)], 36, "cypres_sombre", centre=(x + dx, y, zc), axe="x", lisse=True)
        for k in range(8):
            a = 2 * PI * k / 8
            m.tube([(x + dx, y + 0.15 * math.cos(a), zc + 0.15 * math.sin(a)), (x + dx, y + (r - 0.33) * math.cos(a), zc + (r - 0.33) * math.sin(a))], 0.055, "cypres_sombre", 6)
    for k in range(26):
        a = 2 * PI * k / 26
        u, v = math.cos(a), math.sin(a)
        m.planche((x - large / 2 - 0.02, y + (r - 0.16) * u, zc + (r - 0.16) * v), (x + large / 2 + 0.02, y + (r - 0.16) * u, zc + (r - 0.16) * v), 0.32, 0.035, "cypres", dehors=(0, -v, u), segments=1, var=0.3)
    m.tube([(x - large / 2 - 0.6, y, zc), (x + large / 2 + 0.22, y, zc)], 0.11, "cypres_sombre", 12)
    assises_brique(m, x + large / 2 + 0.08, x + large / 2 + 0.42, y - 0.35, y + 0.35, 0, zc - 0.08, "brique")
    m.collision(x - large / 2, x + large / 2 + 0.4, y - r, y + r, 0, 2 * r)


# ------------------------------------------------------------------ bâtiment général
ENTREES = ["porte", "double", "vitrine", "grande", "quai", "ouverte"]
FENETRES = ["carrees", "hautes", "cintrees", "ogives", "aucune"]


def bat_hauteur(v):
    H = v["surelevation"] + v["etages"] * v["hauteur_etage"]
    return H


def bat_dims(v):
    W, D = v["largeur"], v["profondeur"]
    a = v["auvent"]
    av = 2.2 if a in ("auvent", "galerie") else 0.0
    if v["quai_devant"] and not av:
        av = 1.8
    plus = 4.4 if a == "pourtour" else av
    x = W + 0.7 + (4.4 if a == "pourtour" else 0) + (1.5 if v["roue"] else 0)
    return (x, D + 0.7 + plus, None)


def batiment(m, v):
    W, D = v["largeur"], v["profondeur"]
    n_et, he, s = v["etages"], v["hauteur_etage"], v["surelevation"]
    mat, forme, toit = v["murs"], v["forme_toit"], v["toit"]
    bois, portes = v["boiseries"], v["portes"]
    macon = mat in MACONNE
    ouvert = v["ouvert"]
    H = s + n_et * he
    grand = W * D > 170 or W > 16
    fin = (W + D) * (H - s) < 120
    pente = v["pente"]
    t = math.tan(math.radians(pente))
    fen = v["fenetres"]
    volets = None if v["volets"] == "sans" or macon else v["volets"]
    debut, nc = m.depuis(), len(m.colliders)
    piles(m, W, D, max(s, 0.1), "brique", 3.2 if W * D < 200 else 4.5)
    z_sol = max(s, 0.1)

    front_extra = 0.0                                              # ce qui dépasse devant la façade
    faite_long = v["faitage"] == "long"
    pig = (W / 2 * t) if not faite_long else 0.0
    pig_c = (D / 2 * t) if faite_long else 0.0
    fronton = v["fronton"]
    # hauteur du haut de façade
    z_toit_max = H + {"pignon": (D if faite_long else W) / 2 * t, "croupe": min(W, D) / 2 * t, "appentis": D * t, "plat": 0.55, "sheds": 1.8}[forme]

    def travees(L, larg_mini=2.6):
        n = max(1, int(L / larg_mini))
        return [-L / 2 + (i + 0.5) * L / n for i in range(n)], L / n

    def baies_etage(L, k, facade):
        """Baies de l'étage k sur un mur de longueur L."""
        z = z_sol + k * he
        B = []
        xs, pas = travees(L, 3.4 if L > 14 else 2.4)
        hf = min(he - 1.15, 2.6 if fen in ("hautes", "cintrees", "ogives") else 1.55)
        wf = min(pas - 0.6, 1.6 if fen in ("hautes", "cintrees") else 1.1)
        zf = z + (0.85 if hf < he - 1.5 else 0.6)
        genre_f = {"carrees": "fenetre", "hautes": "haute", "cintrees": "cintree", "ogives": "ogive"}.get(fen)
        entree = v["entree"]
        occupe = []
        if facade == "avant" and k == 0:
            hp = min(he - 0.35, 2.7)
            if entree == "vitrine":
                wd = min(1.7, L * 0.28)
                B.append(("double", 0.0, z, wd, min(he - 0.3, 3.0)))
                reste = (L - wd) / 2 - 0.75
                nb = max(1, int(reste / 3.2))
                for sg in (-1, 1):
                    lw = reste / nb
                    for i in range(nb):
                        B.append(("vitrine", sg * (wd / 2 + 0.3 + (i + 0.5) * lw), z + 0.62, lw - 0.25, min(he - 0.95, 2.4)))
                return B
            if entree in ("porte", "double"):
                wd = 1.2 if entree == "porte" else 1.7
                i0 = len(xs) // 2
                B.append((entree, xs[i0], z, wd, hp))
                occupe.append((xs[i0] - wd / 2 - 0.3, xs[i0] + wd / 2 + 0.3))
            elif entree in ("grande", "ouverte"):
                n = 1 if L < 11 else 2 if L < 24 else 3
                wd = min(3.2, L / n * 0.42 if entree == "grande" else L / n * 0.7)
                for i in range(n):
                    x = -L / 2 + (i + 0.5) * L / n
                    B.append((entree, x, z, wd, min(he - 0.4, 3.4)))
                    k_ = 1.0 if entree == "grande" else 0.5
                    occupe.append((x - wd * k_ - 0.2, x + wd * k_ + 0.2))
            else:                                                   # quai : une porte de chargement sur deux travées
                for i, x in enumerate(xs):
                    if i % 2 == 0:
                        wd = min(1.9, pas * 0.6)
                        B.append(("grande" if pas > 3.2 else "double", x, z, wd, min(he - 0.4, 2.9)))
                        occupe.append((x - wd - 0.1, x + wd + 0.1) if pas > 3.2 else (x - wd / 2 - 0.2, x + wd / 2 + 0.2))
        if facade == "arriere" and k == 0:
            i0 = len(xs) // 2
            B.append(("porte", xs[i0], z, 1.15, min(he - 0.35, 2.4)))
            occupe.append((xs[i0] - 0.8, xs[i0] + 0.8))
        if genre_f and hf > 0.4 and wf > 0.45:
            for x in xs:
                if not any(a < x + wf / 2 and x - wf / 2 < b for a, b in occupe):
                    B.append((genre_f, x, zf, wf, hf))
        return B

    def baies(L, facade):
        return [b for k in range(n_et) for b in baies_etage(L, k, facade)]

    opts = dict(style=v["style_bois"], fin=fin, volets=volets, boiseries=bois, portes=portes)

    if ouvert != "tout":
        arriere = baies(W, "arriere")
        if forme == "appentis":
            pg_av, pg_ar, cote_g, cote_d = (D * t,) * 3, (0, 0, 0), None, None
        else:
            pg_av = pg_ar = (0, W / 2 * t, 0) if forme == "pignon" and not faite_long else (0, 0, 0)
        parapet = 0.55 if forme == "plat" else 0.0
        if ouvert != "devant":
            av = baies(W, "avant")
            if fronton:
                xs_f = []
                mur(m, W, z_sol, max(z_toit_max + 0.35, H + 1.0) if forme != "plat" else H + 1.15, mat, av, T(0, -D / 2, 0), **opts)
            else:
                if forme == "appentis":
                    mur(m, W, z_sol, H + D * t, mat, av, T(0, -D / 2, 0), **opts)
                else:
                    mur(m, W, z_sol, H + parapet, mat, av, T(0, -D / 2, 0), pignon=pg_av, **opts)
        mur(m, W, z_sol, H + parapet, mat, arriere, T(0, D / 2, 0, rz=PI), pignon=pg_ar, **opts)
        cote = [b for b in baies(D, "cote")]
        for sg in (-1, 1):
            if forme == "appentis":
                pg = (D * t, D * t / 2, 0) if sg > 0 else (0, D * t / 2, D * t)
                # à droite (+x), le mur tourné d'un quart a son x local vers +y : haut devant (x local -)
            else:
                pg = (0, D / 2 * t, 0) if forme == "pignon" and faite_long else (0, 0, 0)
            bc = cote if not (v["roue"] and sg > 0) else []
            mur(m, D - 0.02, z_sol, H + parapet, mat, bc, T(sg * W / 2, 0, 0, rz=sg * PI / 2), pignon=pg, **opts)
        # cornières de bois
        if not macon and mat != "tole":
            for sx in (-1, 1):
                for sy in (-1, 1):
                    zz = H + (D * t if forme == "appentis" and sy < 0 else 0)
                    m.boite(sx * W / 2 - 0.07, sx * W / 2 + 0.07, sy * D / 2 - 0.07, sy * D / 2 + 0.07, z_sol, zz, bois)
    else:
        nx, ny = max(1, int(round(W / 3.6))), max(1, int(round(D / 4.0)))
        for i in range(nx + 1):
            for j in (0, ny):
                _poteau(m, -W / 2 + 0.1 + i * (W - 0.2) / nx, -D / 2 + 0.1 + j * (D - 0.2) / ny, z_sol, H, bois)
        for j in range(1, ny):
            for i in (0, nx):
                _poteau(m, -W / 2 + 0.1 + i * (W - 0.2) / nx, -D / 2 + 0.1 + j * (D - 0.2) / ny, z_sol, H, bois)
        for sy in (-1, 1):
            m.boite(-W / 2, W / 2, sy * (D / 2 - 0.1) - 0.09, sy * (D / 2 - 0.1) + 0.09, H - 0.22, H, bois)
            m.boite(sy * (W / 2 - 0.1) - 0.09, sy * (W / 2 - 0.1) + 0.09, -D / 2 + 0.19, D / 2 - 0.19, H - 0.22, H, bois)
        for i in range(nx + 1):                                    # entraits
            x = -W / 2 + 0.1 + i * (W - 0.2) / nx
            m.boite(x - 0.06, x + 0.06, -D / 2 + 0.19, D / 2 - 0.19, H - 0.2, H - 0.04, bois)
            if forme == "pignon" and faite_long:
                m.boite(x - 0.05, x + 0.05, -0.05, 0.05, H - 0.04, H + D / 2 * t - 0.05, bois)
                for sy in (-1, 1):
                    m.planche((x, sy * (D / 2 - 0.15), H - 0.05), (x, 0, H + D / 2 * t - 0.12), 0.11, 0.1, bois, dehors=(1, 0, 0), segments=1)
    if ouvert == "devant":
        nx = max(1, int(round(W / 3.6)))
        for i in range(nx + 1):
            _poteau(m, -W / 2 + 0.1 + i * (W - 0.2) / nx, -D / 2 + 0.1, z_sol, H, bois)
        m.boite(-W / 2, W / 2, -D / 2 + 0.01, -D / 2 + 0.19, H - 0.25, H, bois)
    if v["amenagement"] != "rien":
        amenagement(m, v["amenagement"], W, D, z_sol, ouvert)
    plancher_interieur = ouvert != "ferme"
    if plancher_interieur:
        plancher(m, -W / 2 + 0.05, W / 2 - 0.05, -D / 2 + 0.02, D / 2 - 0.02, z_sol + 0.035, "cypres_sombre", 0.3 if grand else 0.2)

    # toit
    if forme == "pignon":
        if faite_long:
            zf = toit_pignon(m, W, D, H, pente, toit, bois, grand=grand)
        else:
            d = m.depuis()
            nc_ = len(m.colliders)
            zf = toit_pignon(m, D, W, H, pente, toit, bois, deb=0.3, grand=grand, rives_=True)
            place(m, d, nc_, T(0, 0, 0, rz=PI / 2))
    elif forme == "croupe":
        if W >= D:
            zf = toit_croupe(m, W, D, H, pente, toit, bois, grand=grand)
        else:
            d, nc_ = m.depuis(), len(m.colliders)
            zf = toit_croupe(m, D, W, H, pente, toit, bois, grand=grand)
            place(m, d, nc_, T(0, 0, 0, rz=PI / 2))
    elif forme == "appentis":
        pan(m, 0, W + 0.6, D / 2 + 0.35, H + 0.06 - 0.35 * t, -D / 2 - 0.2, H + 0.06 + (D + 0.2) * t, toit, grand=grand)
        m.collision_points([(x, y, z + dz) for x in (-W / 2 - 0.3, W / 2 + 0.3) for y, z in ((D / 2 + 0.35, H - 0.35 * t), (-D / 2 - 0.2, H + (D + 0.2) * t)) for dz in (-0.04, 0.12)])
        zf = H + (D + 0.2) * t
    elif forme == "plat":
        m.boite(-W / 2 + 0.02, W / 2 - 0.02, -D / 2 + 0.02, D / 2 - 0.02, H - 0.12, H + 0.02, "goudron", biseau=0.0)
        cm = "mur_pierre" if macon else bois
        zp = H + 0.55
        for sy in (-1, 1):
            if not (fronton and sy < 0):
                m.boite(-W / 2 - 0.09, W / 2 + 0.09, sy * D / 2 - (0.09 if sy < 0 else 0.28), sy * D / 2 + (0.28 if sy < 0 else 0.09), zp, zp + 0.1, cm, biseau=0.01)
        for sx in (-1, 1):
            m.boite(sx * W / 2 - (0.09 if sx < 0 else 0.28), sx * W / 2 + (0.28 if sx < 0 else 0.09), -D / 2 + 0.28, D / 2 - 0.28, zp, zp + 0.1, cm, biseau=0.01)
        for i in range(max(1, int(W / 6))):                          # lanterneaux et évents
            x = -W / 2 + (i + 0.5) * W / max(1, int(W / 6))
            m.boite(x - 0.3, x + 0.3, D * 0.1, D * 0.1 + 0.6, H + 0.02, H + 0.35, "zinc")
            m.tube([(x + 0.9, -D * 0.1, H), (x + 0.9, -D * 0.1, H + 0.55)], 0.11, "zinc", 10)
        m.collision(-W / 2, W / 2, -D / 2, D / 2, H - 0.12, H + 0.02)
        zf = zp + 0.1
    else:                                                           # sheds : dents de scie, vitrage au nord
        n = max(2, int(round(W / 6.5)))
        lt = W / n
        rise = min(2.0, lt * math.tan(math.radians(min(pente, 28))))
        for i in range(n):
            x0 = -W / 2 + i * lt
            d = m.depuis()
            pan(m, 0, D + 0.4, 0.0, 0.0, lt, rise, toit, grand=True)
            m.transforme(d, T(x0, 0, H + 0.06, rz=-PI / 2))
            xv = x0 + lt - 0.04
            for k in range(int(D / 1.1)):
                y = -D / 2 + (k + 0.5) * D / int(D / 1.1)
                m.boite(xv - 0.02, xv + 0.02, y - D / int(D / 1.1) / 2 + 0.04, y + D / int(D / 1.1) / 2 - 0.04, H + 0.18, H + rise - 0.1, "verre", var=0.0)
                m.boite(xv - 0.04, xv + 0.04, y + D / int(D / 1.1) / 2 - 0.04, y + D / int(D / 1.1) / 2 + 0.04, H + 0.05, H + rise, bois)
            m.boite(xv - 0.06, xv + 0.06, -D / 2, D / 2, H + 0.02, H + 0.18, bois)
            m.boite(xv - 0.06, xv + 0.06, -D / 2 - 0.2, D / 2 + 0.2, H + rise - 0.1, H + rise + 0.04, bois)
            for sy in (-1, 1):
                m.prisme([(x0, H), (x0 + lt, H), (x0 + lt, H + rise)], sy * D / 2 - 0.05, sy * D / 2 + 0.05, "xz", MACONNE.get(mat, "tole_ondulee" if mat == "tole" else mat), uv=plan(), fil=(0, 0, 1), biseau=0.0)
            m.collision_points([(x, y, z) for x, z in ((x0, H), (x0 + lt, H), (x0 + lt, H + rise)) for y in (-D / 2, D / 2)])
        zf = H + rise

    if fronton:                                                     # couronnement du fronton et enseigne
        zz = max(z_toit_max + 0.35, H + 1.0) if forme != "plat" else H + 1.15
        m.boite(-W / 2 - 0.14, W / 2 + 0.14, -D / 2 - 0.16, -D / 2 + 0.06, zz, zz + 0.13, bois)
        m.boite(-W / 2 - 0.08, W / 2 + 0.08, -D / 2 - 0.09, -D / 2 + 0.03, zz - 0.14, zz - 0.001, bois)
        for i in range(int(W / 0.55) + 1):                           # modillons
            x = -W / 2 + 0.1 + i * (W - 0.2) / int(W / 0.55)
            m.boite(x - 0.05, x + 0.05, -D / 2 - 0.11, -D / 2 - 0.01, zz - 0.3, zz - 0.141, bois)

    ay = -D / 2
    a = v["auvent"]
    if a != "aucun":
        prof = 2.0
        za = z_sol + min(he - 0.25, 3.1)
        if a == "galerie" and n_et > 1:
            za1 = z_sol + he
            plancher(m, -W / 2, W / 2, ay - prof, ay - 0.04, za1, "cypres", 0.2)
            m.boite(-W / 2, W / 2, ay - prof - 0.04, ay - prof + 0.08, za1 - 0.24, za1 - 0.045, bois)
            n = max(1, int(round(W / 3.0)))
            px = [-W / 2 + 0.08 + i * (W - 0.16) / n for i in range(n + 1)]
            for x in px:
                m.boite(x - 0.065, x + 0.065, ay - prof - 0.02, ay - prof + 0.11, 0, za1 - 0.24, bois)
                m.collision(x - 0.07, x + 0.07, ay - prof - 0.03, ay - prof + 0.12, 0, za1)
            for x0, x1 in zip(px, px[1:]):
                garde_corps(m, x0 + 0.07, ay - prof + 0.04, x1 - 0.07, ay - prof + 0.04, za1, bois)
            for x in (px[0], px[-1]):
                garde_corps(m, x, ay - prof + 0.1, x, ay - 0.1, za1, bois)
            auvent(m, -W / 2, W / 2, ay, prof, za1 + min(he - 0.4, 2.8), toit, bois, z_sol=za1, grand=grand)
            m.collision(-W / 2, W / 2, ay - prof, ay, za1 - 0.12, za1)
        elif a == "pourtour":
            auvent(m, -W / 2 - prof, W / 2 + prof, ay, prof, za, toit, bois, grand=grand, z_sol=0.0)
            d, nc_ = m.depuis(), len(m.colliders)
            auvent(m, -W / 2 - prof, W / 2 + prof, ay, prof, za, toit, bois, grand=grand, z_sol=0.0)
            place(m, d, nc_, T(0, 0, 0, rz=PI))
            for sg in (-1, 1):
                d, nc_ = m.depuis(), len(m.colliders)
                auvent(m, -D / 2, D / 2, -W / 2, prof, za, toit, bois, grand=grand, z_sol=0.0)
                place(m, d, nc_, T(0, 0, 0, rz=sg * PI / 2))
        else:
            if s > 0.3 or v["quai_devant"]:
                plancher(m, -W / 2, W / 2, ay - prof + 0.05, ay - 0.02, z_sol + 0.0, "cypres", 0.25)
                for i in range(int(W / 2.5) + 1):
                    x = -W / 2 + 0.15 + i * (W - 0.3) / int(W / 2.5)
                    if z_sol > 0.15:
                        m.boite(x - 0.09, x + 0.09, ay - prof + 0.02, ay - prof + 0.2, 0, z_sol - 0.04, "cypres_sombre")
                m.collision(-W / 2, W / 2, ay - prof, ay, max(0, z_sol - 0.12), z_sol)
            auvent(m, -W / 2, W / 2, ay, prof, za, toit, bois, z_sol=z_sol if (s > 0.3 or v["quai_devant"]) else 0.0, grand=grand)
        front_extra = prof
    elif v["quai_devant"]:
        prof = 1.7
        plancher(m, -W / 2, W / 2, ay - prof, ay - 0.04, z_sol, "cypres", 0.25)
        m.boite(-W / 2, W / 2, ay - prof - 0.03, ay - prof + 0.09, max(0, z_sol - 0.22), z_sol - 0.045, "cypres_sombre")
        n = max(1, int(round(W / 2.2)))
        for i in range(n + 1):
            x = -W / 2 + 0.1 + i * (W - 0.2) / n
            m.tube([(x, ay - prof + 0.14, 0), (x, ay - prof + 0.14, z_sol - 0.04)], 0.09, "cypres_sombre", 8)
        m.collision(-W / 2, W / 2, ay - prof, ay, 0, z_sol)
        front_extra = prof
    if s > 0.3 and ouvert == "ferme":
        d, nc_ = m.depuis(), len(m.colliders)
        escalier(m, 0.0, ay - front_extra - 0.02, s, min(2.2, W * 0.4), "cypres")
        front_extra += max(0, math.ceil(s / 0.18) - 1) * 0.28

    if v["enseigne"]:
        lw = min(W * 0.72, 1.0 + 0.42 * len(v["enseigne"]))
        if fronton:
            enseigne_murale(m, v["enseigne"], 0, ay - 0.06, H + 0.45 if a != "galerie" else H + 0.5, lw, 0.7)
        elif a != "aucun":
            enseigne_murale(m, v["enseigne"], 0, ay - 2.14 if a != "galerie" else ay - 0.06, (z_sol + min(he - 0.25, 3.1) + 0.12) if a != "galerie" else H - 0.45, lw, 0.45)
        else:
            enseigne_murale(m, v["enseigne"], 0, ay - 0.07, z_sol + min(he - 0.3, 3.0) + 0.3 if n_et > 1 else H - 0.33, lw, 0.45)

    for k in range(v["cheminees"]):
        x = -W / 2 + W * (k + 0.5) / v["cheminees"] + 0.4
        y = D * 0.18
        base = H if forme == "plat" else H + max(0, (min(W, D) / 2 - abs(y)) * t * 0.7)
        cheminee_de_toit(m, x, y, base - 0.2, max(zf + 0.55, base + 1.0))
    if v["lanterneau"] and forme in ("pignon", "croupe") and faite_long:
        lx = W * 0.55
        for sy in (-1, 1):
            mur(m, lx, zf - 0.45, zf + 0.55, "cypres" if macon or mat == "tole" else mat, [("lucarne", x, zf - 0.05, 0.9, 0.45) for x in [-lx / 2 + (i + 0.5) * lx / max(1, int(lx / 2.2)) for i in range(max(1, int(lx / 2.2)))]],
                T(0, sy * 0.7, 0, rz=0 if sy < 0 else PI), style="planches", fin=False, boiseries=bois, collision=False)
        for sx in (-1, 1):
            m.prisme([(-0.72, zf - 0.45), (0.72, zf - 0.45), (0.72, zf + 0.55), (0, zf + 0.55 + 0.72 * t), (-0.72, zf + 0.55)], sx * lx / 2 - 0.03, sx * lx / 2 + 0.03, "yz", "cypres_sombre", fil=(0, 0, 1))
        toit_pignon(m, lx, 1.4, zf + 0.5, pente, toit, bois, deb=0.22, grand=True)
    if v["clocheton"]:
        clocheton(m, 0, -D / 2 + 1.4, zf + 0.15 if forme != "plat" else H + 0.5, bois, toit)
    if v["roue"]:
        roue_a_aubes(m, W / 2 + 0.95, 0.0, min(3.2, max(1.6, (H + 0.6) / 2)), 0.9)
    bx = (1.6 if v["roue"] else 0) / 2
    place(m, debut, nc, T(-bx, front_extra / 2, 0))


def _poteau(m, x, y, z0, z1, mat):
    m.boite(x - 0.09, x + 0.09, y - 0.09, y + 0.09, z0, z1 - 0.22, mat)
    m.boite(x - 0.14, x + 0.14, y - 0.14, y + 0.14, 0, z0 + 0.06, "mur_pierre", uv=plan(), biseau=0.01)
    for sx in (-1, 1):
        m.planche((x, y, z1 - 0.9), (x + sx * 0.55, y, z1 - 0.3), 0.08, 0.06, mat, segments=1)
    m.collision(x - 0.1, x + 0.1, y - 0.1, y + 0.1, 0, z1)


def amenagement(m, genre, W, D, z, ouvert):
    """Ce qu'on voit dans un bâtiment ouvert : étals, tables de travail ou claies de séchage."""
    nx = max(1, int((W - 1.6) / 3.2))
    rangs = [-D * 0.2, D * 0.22] if D > 6 else [0.0]
    for y in rangs:
        for i in range(nx):
            x = -(W - 1.6) / 2 + (i + 0.5) * (W - 1.6) / nx
            lx = min(2.4, (W - 1.6) / nx - 0.6)
            if genre == "sechoirs":
                for sx in (-1, 1):
                    m.boite(x + sx * lx / 2 - 0.04, x + sx * lx / 2 + 0.04, y - 0.04, y + 0.04, z, z + 2.0, "cypres")
                for zz in (0.8, 1.35, 1.9):
                    m.tube([(x - lx / 2, y, z + zz), (x + lx / 2, y, z + zz)], 0.022, "pin", 6)
                    for k in range(int(lx / 0.16)):
                        xx = x - lx / 2 + 0.1 + k * 0.16
                        h = m.r.uniform(0.28, 0.42)
                        m.prisme([(y - 0.05, z + zz - 0.02), (y + 0.05, z + zz - 0.02), (y + 0.015, z + zz - h), (y - 0.015, z + zz - h)], xx - 0.012, xx + 0.012, "yz",
                                 "cuir" if genre == "sechoirs" else "toile", fil=(0, 0, 1), var=0.3, biseau=0.002)
            else:
                e = 0.045
                for k in range(4):
                    yy = y - 0.45 + k * 0.3
                    m.planche((x - lx / 2, yy, z + 0.82), (x + lx / 2, yy, z + 0.82), 0.29, e, "cypres", dehors=(0, 0, 1), segments=1)
                for sx in (-1, 1):
                    for sy in (-1, 1):
                        m.boite(x + sx * (lx / 2 - 0.12) - 0.035, x + sx * (lx / 2 - 0.12) + 0.035, y + sy * 0.4 - 0.035, y + sy * 0.4 + 0.035, z, z + 0.8, "cypres_sombre")
                    m.boite(x + sx * (lx / 2 - 0.12) - 0.03, x + sx * (lx / 2 - 0.12) + 0.03, y - 0.36, y + 0.36, z + 0.66, z + 0.78, "cypres_sombre")
                if genre == "etals":
                    for k in range(3):
                        xx = x - lx / 3 + k * lx / 3
                        for a, b in ((-0.2, -0.17), (0.17, 0.2)):
                            m.boite(xx + a, xx + b, y - 0.3, y + 0.3, z + 0.843, z + 0.98, "pin")
                        m.boite(xx - 0.17, xx + 0.17, y - 0.3, y - 0.27, z + 0.843, z + 0.98, "pin")
                        m.boite(xx - 0.17, xx + 0.17, y + 0.27, y + 0.3, z + 0.843, z + 0.98, "pin")
                        produit = m.r.choice(["terre_cuite", "banane", "toile", "gres"])
                        for q in range(14):
                            m.pierre((xx + m.r.uniform(-.12, .12), y + m.r.uniform(-.22, .22), z + 0.9 + m.r.uniform(0, .06)), (0.055, 0.055, 0.05), produit, casse=False)
                else:
                    for q in range(30):                               # coquilles sur la table d'écaillage
                        m.pierre((x + m.r.uniform(-lx / 2 + .1, lx / 2 - .1), y + m.r.uniform(-.4, .4), z + 0.865), (0.05, 0.035, 0.018), "mur_pierre", cap=m.r.uniform(0, 3), casse=False)
            m.collision(x - lx / 2, x + lx / 2, y - 0.5, y + 0.5, z, z + (2.0 if genre == "sechoirs" else 0.9))


GAB_BATIMENT = Gabarit("batiment", "Grand bâtiment : commerce à fronton, entrepôt, halle, hangar, usine, école, gare, atelier, banque...",
    dict(largeur=nombre(10.0, 4.0, 46.0, "façade, en m"), profondeur=nombre(8.0, 3.5, 30.0, "en m"), etages=entier(1, 1, 4, "nombre de niveaux"),
         hauteur_etage=nombre(3.4, 2.6, 5.5, "en m"), murs=choix("bois_blanchi", MURS, "bois (nu ou peint), maçonnerie ou tôle ondulée"),
         style_bois=choix("clins", ["clins", "planches"], "murs de bois : clins horizontaux ou planches verticales"),
         forme_toit=choix("pignon", ["pignon", "croupe", "appentis", "plat", "sheds"], "deux pans, quatre pans, une pente, plat à parapet, dents de scie d'usine"),
         faitage=choix("long", ["long", "profond"], "toit à deux pans : long = faîte le long de la façade ; profond = pignon en façade"),
         pente=nombre(30, 12, 48, "pente du toit en degrés"), toit=choix("tole", COUVERTURES, "couverture"),
         surelevation=nombre(0.3, 0.0, 2.5, "hauteur du plancher au-dessus du sol, en m"),
         entree=choix("porte", ENTREES, "rez-de-chaussée : porte simple, double porte, vitrines de magasin, grandes portes coulissantes, portes de quai, baies ouvertes"),
         fenetres=choix("carrees", FENETRES, "carrées à vantaux, hautes à petits carreaux, cintrées en arc de brique, en ogive, aucune"),
         volets=choix("sans", ["sans"] + BOIS, "volets (murs de bois seulement)"), boiseries=choix("peint_blanc", BOIS, "cadres, poteaux, rives"),
         portes=choix("peint_vert", BOIS, "portes et allèges"),
         ouvert=choix("ferme", ["ferme", "devant", "tout"], "tout : halle ou hangar sur poteaux, sans murs ; devant : façade ouverte"),
         amenagement=choix("rien", ["rien", "etals", "tables", "sechoirs"], "visible dans un bâtiment ouvert"),
         fronton=oui(False, "haut fronton plat de magasin qui cache le toit"),
         auvent=choix("aucun", ["aucun", "auvent", "galerie", "pourtour"], "auvent sur poteaux devant ; galerie à l'étage ; pourtour : débord tout autour (gare)"),
         enseigne=texte("", 24, "texte de l'enseigne (anglais, noms inventés), ou vide"), cheminees=entier(0, 0, 3, "souches de brique sur le toit"),
         lanterneau=oui(False, "lanterneau d'aération sur le faîte"), clocheton=oui(False, "petit campanile et sa cloche"),
         quai_devant=oui(False, "quai de chargement en planches devant"), roue=oui(False, "roue de moulin à eau sur le côté droit")),
    240000, False, bat_dims, batiment)


# ------------------------------------------------------------------ shotgun
def shotgun_dims(v):
    W = 7.0 if v["double"] else 4.3
    return (W + 0.7, v["profondeur"] + 0.7 + (v["profondeur_galerie"] if v["galerie"] else 0.6), None)


def shotgun(m, v):
    double = v["double"]
    W = 7.0 if double else 4.3
    D, H, s = v["profondeur"], v["hauteur_mur"], v["surelevation"]
    g = v["profondeur_galerie"] if v["galerie"] else 0.0
    mat, bois, volets, portes, toit = v["murs"], v["boiseries"], v["volets"], v["portes"], v["toit"]
    vol = None if volets == "sans" else volets
    F = max(s, 0.12)
    pente = v["pente"]
    t = math.tan(math.radians(pente))
    debut, nc = m.depuis(), len(m.colliders)
    piles(m, W, D, F, "brique", 2.4)
    o = dict(style="clins", fin=True, volets=vol, boiseries=bois, portes=portes)
    hb = min(H - 0.55, 2.55)
    if double:
        av = [("fenetre", -2.65, F + 0.55, 1.05, 1.8), ("porte", -0.95, F, 1.15, hb), ("porte", 0.95, F, 1.15, hb), ("fenetre", 2.65, F + 0.55, 1.05, 1.8)]
    else:
        av = [("porte", -0.95, F, 1.15, hb), ("fenetre", 0.85, F + 0.55, 1.2, 1.8)]
    toit_c = v["toit_devant"] == "croupe"
    mur(m, W, F, F + H, mat, av, T(0, -D / 2, 0), pignon=(0, 0, 0) if toit_c else (0, W / 2 * t, 0), **o)
    arr = [("porte", 0.0, F, 1.1, hb)] + ([("fenetre", sx * 2.2, F + 0.85, 1.0, 1.45) for sx in (-1, 1)] if double else [])
    mur(m, W, F, F + H, mat, arr, T(0, D / 2, 0, rz=PI), pignon=(0, 0, 0) if toit_c else (0, W / 2 * t, 0), **o)
    n = max(3, int(D / 3.2))
    for sg in (-1, 1):
        b = [("fenetre", -D / 2 + (i + 0.5) * D / n, F + 0.75, 1.05, 1.6) for i in range(n) if not (sg < 0 and i == n // 2 and not double)]
        mur(m, D - 0.02, F, F + H, mat, b, T(sg * W / 2, 0, 0, rz=sg * PI / 2), **o)
        for sy in (-1, 1):
            m.boite(sg * W / 2 - 0.07, sg * W / 2 + 0.07, sy * D / 2 - 0.07, sy * D / 2 + 0.07, F - 0.05, F + H, bois)
    if not toit_c:                                                       # évent à lames du pignon
        d = m.depuis()
        baie(m, "lucarne", 0.0, F + H + W / 2 * t * 0.3, 0.7, min(0.7, W / 2 * t * 0.4), mat, None, None, bois, portes, "verre")
        m.transforme(d, T(0, -D / 2 - 0.03, 0))
    zf = F + H + W / 2 * t + 0.07
    deb = 0.28
    if toit_c:
        d, nc_ = m.depuis(), len(m.colliders)
        toit_croupe(m, D, W, F + H, pente, toit, bois, deb=deb, grand=False)
        place(m, d, nc_, T(0, 0, 0, rz=PI / 2))
    else:
        d, nc_ = m.depuis(), len(m.colliders)
        toit_pignon(m, D, W, F + H, pente, toit, bois, deb=deb, grand=False)
        place(m, d, nc_, T(0, 0, 0, rz=PI / 2))
    m.planche((-W / 2, -D / 2 - 0.06, F + H - 0.04), (W / 2, -D / 2 - 0.06, F + H - 0.04), 0.24, 0.03, bois)
    front = 0.0
    if g:
        ay = -D / 2
        yp = ay - g + 0.12
        plancher(m, -W / 2, W / 2, ay - g, ay - 0.02, F, "cypres", 0.17)
        m.planche((-W / 2, ay - g - 0.02, F - 0.1), (W / 2, ay - g - 0.02, F - 0.1), 0.18, 0.025, bois)
        for x in (-W / 2 + 0.12, 0.0, W / 2 - 0.12):
            assises_brique(m, x - 0.16, x + 0.16, yp - 0.16, yp + 0.16, 0, F - 0.12, "brique") if F > 0.2 else None
        za = F + min(H - 0.3, 3.0)
        pan(m, 0, W + 0.45, ay - g - 0.2, za + 0.05, ay - 0.06, za + 0.05 + (g + 0.14) * 0.2, toit)
        m.boite(-W / 2, W / 2, yp - 0.06, yp + 0.06, za - 0.2, za - 0.03, bois)
        nb = 4 if double else 2
        px = [-W / 2 + 0.09 + i * (W - 0.18) / nb for i in range(nb + 1)]
        for x in px:
            m.boite(x - 0.062, x + 0.062, yp - 0.062, yp + 0.062, F, za - 0.2, bois)
            m.boite(x - 0.082, x + 0.082, yp - 0.082, yp + 0.082, F, F + 0.12, bois)
            m.boite(x - 0.082, x + 0.082, yp - 0.082, yp + 0.082, za - 0.32, za - 0.26, bois)
            if v["consoles"]:                                           # consoles chantournées sous la sablière
                for sx in (-1, 1):
                    if -W / 2 < x + sx * 0.3 < W / 2:
                        pts = [(x, za - 0.2), (x + sx * 0.46, za - 0.2)] + [(x + sx * (0.06 + 0.40 * (1 - math.sin(PI / 2 * i / 7))), za - 0.2 - 0.06 - 0.44 * (1 - math.cos(PI / 2 * i / 7))) for i in range(8)] + [(x, za - 0.72)]
                        m.prisme(pts, yp - 0.022, yp + 0.022, "xz", bois, fil=(1, 0, 0), biseau=0.003)
                        m.tour([(0.028, -0.026), (0.065, -0.026), (0.065, 0.026), (0.028, 0.026)], 10, bois, centre=(x + sx * 0.14, yp, za - 0.33), axe="y")
            m.collision(x - 0.07, x + 0.07, yp - 0.07, yp + 0.07, F, za)
        if v["garde_corps"]:
            for i in range(nb):
                if not (F > 0.3 and i == (1 if double else 0)):
                    garde_corps(m, px[i] + 0.08, yp, px[i + 1] - 0.08, yp, F, bois)
        m.collision(-W / 2, W / 2, ay - g, ay, max(0, F - 0.12), F)
        front = g
    if F > 0.3:
        x = (-0.95 if double else -0.95) if g else -0.95
        if g:
            nb = 4 if double else 2
            x = -W / 2 + 0.09 + (W - 0.18) / nb * (1.5 if double else 0.5)
        escalier(m, x, -D / 2 - front - 0.04, F, 1.2, "cypres")
        front += max(0, math.ceil(F / 0.18) - 1) * 0.28
    for k in range(v["cheminees"]):
        y = -D / 2 + D * (k + 1) / (v["cheminees"] + 1)
        cheminee_de_toit(m, 0.0, y, zf - 0.35, zf + 0.75, 0.55, "brique")
    place(m, debut, nc, T(0, front / 2, 0))


GAB_SHOTGUN = Gabarit("shotgun", "Maison « shotgun » de La Nouvelle-Orléans et des quais : étroite, très profonde, pignon et galerie sur la rue",
    dict(double=oui(True, "true : double shotgun (7 m, deux portes) ; false : simple (4,3 m)"), profondeur=nombre(14.0, 9.0, 17.0, "en m"),
         hauteur_mur=nombre(3.4, 3.0, 4.0, "du plancher à la sablière, en m"), surelevation=nombre(0.7, 0.1, 1.5, "plancher au-dessus du sol, en m"),
         pente=nombre(34, 24, 45, "pente du toit en degrés"), toit=choix("tole", COUVERTURES, "couverture"),
         toit_devant=choix("pignon", ["pignon", "croupe"], "pignon sur rue, ou toit en croupe"),
         murs=choix("bois_blanchi", BOIS, "clins"), boiseries=choix("peint_blanc", BOIS, "cadres, poteaux, consoles"),
         volets=choix("peint_vert", ["sans"] + BOIS, "volets"), portes=choix("peint_vert", BOIS, "portes"),
         galerie=oui(True, "galerie couverte sur la rue"), profondeur_galerie=nombre(1.8, 1.2, 2.4, "en m"),
         consoles=oui(True, "consoles découpées sous la galerie"), garde_corps=oui(False, "garde-corps"), cheminees=entier(1, 0, 2, "souches de brique sur le faîte")),
    180000, False, shotgun_dims, shotgun, avant_x=True)


# ------------------------------------------------------------------ manoir
def manoir_dims(v):
    g = 2.6
    p = 2 * g if v["galeries"] == "pourtour" else g
    e = max(0, math.ceil(v["surelevation"] / 0.18) - 1) * 0.28 if v["surelevation"] > 0.3 else 0
    return (v["largeur"] + 0.8 + (2 * g if v["galeries"] == "pourtour" else 0), v["profondeur"] + p + e + 0.8, None)


def colonne(m, x, y, z0, z1, genre, mat):
    h = z1 - z0
    if genre == "rondes":
        r = min(0.26, h * 0.045)
        m.boite(x - r * 1.35, x + r * 1.35, y - r * 1.35, y + r * 1.35, z0, z0 + 0.12, mat)
        m.tour([(0, 0.12), (r * 1.18, 0.12), (r * 1.2, 0.18), (r * 1.02, 0.24), (r, h * 0.35), (r * 0.82, h - 0.24), (r * 1.0, h - 0.18), (r * 1.15, h - 0.1), (0, h - 0.1)], 18, mat, centre=(x, y, z0), lisse=True)
        m.boite(x - r * 1.3, x + r * 1.3, y - r * 1.3, y + r * 1.3, z1 - 0.099, z1, mat)
    else:
        r = 0.09
        m.boite(x - r, x + r, y - r, y + r, z0, z0 + 0.8, mat)
        m.tour([(0, 0.8), (0.085, 0.8), (0.1, 0.86), (0.07, 0.92), (0.085, 1.0), (0.055, h - 0.2), (0.085, h - 0.14), (0, h - 0.12)], 12, mat, centre=(x, y, z0), lisse=True)
        m.boite(x - r, x + r, y - r, y + r, z1 - 0.13, z1, mat)
    m.collision(x - 0.2, x + 0.2, y - 0.2, y + 0.2, z0, z1)


def lucarne(m, x, y, z, mat, boiseries, toit, recul=1.6):
    """Lucarne à pignon sur un pan qui monte vers +y ; (x, y) : pied de sa façade."""
    d, nc = m.depuis(), len(m.colliders)
    mur(m, 1.3, 0.0, 1.2, mat, [("fenetre", 0.0, 0.18, 0.85, 1.0)], T(0, 0, 0), pignon=(0, 0.45, 0), boiseries=boiseries, collision=False)
    for sx in (-1, 1):
        m.boite(sx * 0.65 - 0.03, sx * 0.65 + 0.03, 0.0, recul, 0.0, 1.2, mat, fil=[0, 1, 0])
    dd, nn = m.depuis(), len(m.colliders)
    toit_pignon(m, recul + 0.1, 1.3, 1.18, 34, toit, boiseries, deb=0.12)
    place(m, dd, nn, T(0, recul / 2 - 0.05, 0, rz=PI / 2))
    del m.colliders[nc:]
    m.transforme(d, T(x, y, z))


def manoir(m, v):
    W, D, s, n_et = v["largeur"], v["profondeur"], v["surelevation"], v["etages"]
    he = v["hauteur_etage"]
    mat, bois, volets, portes, toit = v["murs"], v["boiseries"], v["volets"], v["portes"], v["toit"]
    macon = mat in MACONNE
    pourtour = v["galeries"] == "pourtour"
    genre = v["colonnes"]
    g = 2.6
    F = max(s, 0.25)
    H = F + n_et * he
    vol = None if volets == "sans" else volets
    debut, nc = m.depuis(), len(m.colliders)
    fin = W * D < 170
    piles(m, W, D, F, "brique", 3.6)
    o = dict(style="clins", fin=fin, volets=vol, boiseries=bois, portes=portes)

    def baies(L, porte_c):
        n = max(3, int(L / 2.9))
        if porte_c and n % 2 == 0:
            n += 1
        B = []
        for k in range(n_et):
            z = F + k * he
            for i in range(n):
                x = -L / 2 + (i + 0.5) * L / n
                if porte_c and i == n // 2:
                    B.append(("double", x, z, 1.8, min(he - 0.45, 3.0)))
                else:
                    B.append(("fenetre", x, z + 0.55, 1.25, min(he - 1.0, 2.3)))
        return B
    mur(m, W, F, H, mat, baies(W, True), T(0, -D / 2, 0), **o)
    mur(m, W, F, H, mat, baies(W, True), T(0, D / 2, 0, rz=PI), **o)
    for sg in (-1, 1):
        mur(m, D - 0.02, F, H, mat, baies(D, False), T(sg * W / 2, 0, 0, rz=sg * PI / 2), **o)

    # galeries : piliers de brique, planchers, colonnes, garde-corps
    x0, x1 = (-W / 2 - g, W / 2 + g) if pourtour else (-W / 2, W / 2)
    y0, y1 = -D / 2 - g, D / 2 + g if pourtour else D / 2
    nx = max(4, int(round((x1 - x0) / 3.1)))
    if nx % 2 == 0:
        nx += 1
    xs = [x0 + 0.25 + i * (x1 - x0 - 0.5) / nx for i in range(nx + 1)]
    ny = max(2, int(round((y1 - y0) / 3.3)))
    ys = [y0 + 0.25 + i * (y1 - y0 - 0.5) / ny for i in range(ny + 1)]
    points = [(x, y0 + 0.25) for x in xs]
    if pourtour:
        points += [(x, y1 - 0.25) for x in xs] + [(x, y) for x in (x0 + 0.25, x1 - 0.25) for y in ys[1:-1]]
    for x, y in points:
        if F > 0.45:
            assises_brique(m, x - 0.24, x + 0.24, y - 0.24, y + 0.24, 0, F - 0.16, "brique")
        base = F
        if genre == "rondes":                                           # colonnes d'un seul jet sur toute la hauteur
            colonne(m, x, y, base, H - 0.16, genre, bois)
        else:
            for k in range(n_et):
                colonne(m, x, y, F + k * he, F + (k + 1) * he - 0.16, genre, bois)
    bandes = [(x0, x1, y0, -D / 2)] + ([(x0, x1, D / 2, y1), (x0, -W / 2, -D / 2, D / 2), (W / 2, x1, -D / 2, D / 2)] if pourtour else [])
    for k in range(n_et):
        z = F + k * he
        for a, b, c, e in bandes:
            plancher(m, a, b, c, e - 0.02, z, "cypres", 0.22)
            m.collision(a, b, c, e, z - 0.12, z)
        aretes = [((x0, y0 + 0.02), (x1, y0 + 0.02))]
        if pourtour:
            aretes += [((x0, y1 - 0.02), (x1, y1 - 0.02)), ((x0 + 0.02, y0), (x0 + 0.02, y1)), ((x1 - 0.02, y0), (x1 - 0.02, y1))]
        for (ax, ay_), (bx, by) in aretes:
            m.planche((ax, ay_, z - 0.14), (bx, by, z - 0.14), 0.24, 0.05, bois, dehors=(0, -1, 0) if ay_ == by else (1, 0, 0), segments=2)
        if k > 0 or F > 0.8:
            paires = list(zip(xs, xs[1:]))
            for i, (a, b) in enumerate(paires):
                if not (k == 0 and i == len(paires) // 2):
                    garde_corps(m, a + 0.2, y0 + 0.25, b - 0.2, y0 + 0.25, z, bois, 0.0, 0.16)
                if pourtour:
                    garde_corps(m, a + 0.2, y1 - 0.25, b - 0.2, y1 - 0.25, z, bois, 0.0, 0.2)
            if pourtour:
                for a, b in zip(ys, ys[1:]):
                    for x in (x0 + 0.25, x1 - 0.25):
                        garde_corps(m, x, a + 0.2, x, b - 0.2, z, bois, 0.0, 0.2)
    # sablière et plafond de la galerie
    for a, b, c, e in bandes:
        m.boite(a, b, c, e, H - 0.05, H, bois, fil=[1, 0, 0], biseau=0.0)
    for (ax, ay_), (bx, by) in [((x0, y0 + 0.25), (x1, y0 + 0.25))] + ([((x0, y1 - 0.25), (x1, y1 - 0.25)), ((x0 + 0.25, y0), (x0 + 0.25, y1)), ((x1 - 0.25, y0), (x1 - 0.25, y1))] if pourtour else []):
        m.planche((ax, ay_, H - 0.03), (bx, by, H - 0.03), 0.34, 0.2, bois, dehors=(0, -1, 0) if ay_ == by else (1, 0, 0), segments=2)
    pente = v["pente"]
    tw, td = x1 - x0, y1 - y0
    d, nc_ = m.depuis(), len(m.colliders)
    zf = toit_croupe(m, tw, td, H, pente, toit, bois, deb=0.35, grand=True)
    place(m, d, nc_, T((x0 + x1) / 2, (y0 + y1) / 2, 0))
    t = math.tan(math.radians(pente))
    yc = (y0 + y1) / 2
    nl = v["lucarnes"]
    for i in range(nl):
        x = -W * 0.3 + (W * 0.6) * (i / (nl - 1) if nl > 1 else 0.5)
        recul = 1.9
        yl = y0 + 1.6
        lucarne(m, x, yl, H + (yl - y0) * t - 0.05, mat if not macon else "bois_blanchi", bois, toit, recul)
    for sg in (-1, 1):
        if v["cheminees"]:
            cheminee_de_toit(m, sg * W * 0.3, yc + 0.8, zf - 2.0, zf + 0.6, 0.75, "brique")
    front = g
    if F > 0.3:
        larg = min(3.0, (xs[len(xs) // 2] - xs[len(xs) // 2 - 1]) - 0.3)
        escalier(m, 0.0, y0 - 0.04, F, larg, "cypres")
        e = max(0, math.ceil(F / 0.18) - 1) * 0.28
        for sx in (-1, 1):
            m.tube([(sx * (larg / 2 + 0.05), y0 - e - 0.05, 0.95), (sx * (larg / 2 + 0.05), y0 - 0.05, F + 0.93)], 0.045, bois, 8)
            for k in range(int(e / 0.18) + 1):
                q = k / max(1, int(e / 0.18))
                x = sx * (larg / 2 + 0.05)
                y = y0 - e - 0.05 + q * e
                m.boite(x - 0.02, x + 0.02, y - 0.02, y + 0.02, max(0, q * F - 0.1), 0.95 + q * (F - 0.02), bois, biseau=0.0)
        front += e
    back = g if pourtour else 0.0
    place(m, debut, nc, T(0, (front - back) / 2, 0))


GAB_MANOIR = Gabarit("manoir", "Manoir de plantation créole ou néoclassique : galeries à colonnes, toit en croupe à lucarnes, sur piliers",
    dict(largeur=nombre(18.0, 11.0, 24.0, "corps de logis sans les galeries, en m"), profondeur=nombre(11.0, 8.0, 15.0, "en m"),
         etages=entier(2, 1, 2, "niveaux sous le toit"), hauteur_etage=nombre(3.7, 3.2, 4.4, "en m"), surelevation=nombre(1.6, 0.3, 3.0, "plancher au-dessus du sol, en m"),
         galeries=choix("devant", ["devant", "pourtour"], "galeries en façade ou tout autour"), colonnes=choix("rondes", ["rondes", "fines"], "grandes colonnes néoclassiques, ou poteaux tournés créoles"),
         murs=choix("bois_blanchi", BOIS + ["brique_chaulee", "brique"], "murs"), boiseries=choix("peint_blanc", BOIS, "colonnes, garde-corps, cadres"),
         volets=choix("peint_vert", ["sans"] + BOIS, "volets"), portes=choix("cypres_sombre", BOIS, "portes"), toit=choix("ardoise", COUVERTURES, "couverture"),
         pente=nombre(30, 22, 40, "pente du toit en degrés"), lucarnes=entier(3, 0, 4, "lucarnes sur le pan de façade"), cheminees=oui(True, "deux souches de brique")),
    280000, False, manoir_dims, manoir)


# ------------------------------------------------------------------ église
def eglise_dims(v):
    plus = 1.6 if v["clocher"] == "tour" else 0.0
    return (v["largeur"] + 0.8, v["longueur"] + plus + 1.6, None)


def fleche(m, x, y, z, demi, haut, toit):
    """Flèche à quatre pans et sa croix."""
    mat = "tole_ondulee" if toit == "tole" else toit if toit == "ardoise" else "bardeau"
    s = V(x, y, z + haut)
    coins = [V(x - demi, y - demi, z), V(x + demi, y - demi, z), V(x + demi, y + demi, z), V(x - demi, y + demi, z)]
    for a, b in zip(coins, coins[1:] + coins[:1]):
        n = (b - a).cross(s - a).normalized() * 0.04
        if n.dot((a + b) / 2 - V(x, y, z)) < 0:
            n = -n
        m.piece([a, b, s, a + n, b + n, s + n * 0.2], [[0, 1, 2], [5, 4, 3], [0, 3, 4, 1], [1, 4, 5, 2], [2, 5, 3, 0]], mat, fil=(0, 0, 1), biseau=0.0, var=0.1,
                uv=((b - a).normalized(), (s - (a + b) / 2).normalized(), a.copy()))
        m.tube([a, s], 0.05, "zinc", 6)
    m.tour([(0, -0.1), (0.13, 0.0), (0.15, 0.1), (0.08, 0.2), (0, 0.24)], 10, "zinc", centre=(x, y, z + haut - 0.05), lisse=True)
    m.boite(x - 0.035, x + 0.035, y - 0.035, y + 0.035, z + haut + 0.15, z + haut + 1.15, "laiton")
    m.boite(x - 0.3, x + 0.3, y - 0.03, y + 0.03, z + haut + 0.72, z + haut + 0.80, "laiton")


def eglise(m, v):
    W, D, H = v["largeur"], v["longueur"], v["hauteur_mur"]
    mat, bois, portes, toit = v["murs"], v["boiseries"], v["portes"], v["toit"]
    macon = mat in MACONNE
    pente = v["pente"]
    t = math.tan(math.radians(pente))
    s = 0.6
    vit = "verre_ambre" if v["vitraux"] else "verre"
    cl = v["clocher"]
    debut, nc = m.depuis(), len(m.colliders)
    fin = (W + D) * H < 110
    piles(m, W, D, s, "brique", 3.0)
    o = dict(style="clins", fin=fin, boiseries=bois, portes=portes, vitres=vit)
    hp = min(H - 0.8, 3.4)
    T_ = min(3.2, max(2.2, W * 0.34))
    devant = [] if cl == "tour" else [("double", 0.0, s, 1.9, hp)]
    for x in (-W * 0.31, W * 0.31):
        devant.append(("ogive", x, s + 1.0, min(1.0, W * 0.13), min(H - 1.8, 2.8)))
    if cl != "tour":
        devant.append(("ogive", 0.0, s + hp + 0.45, 1.1, min(1.7, H - s - hp + 0.8)))
    mur(m, W, s, H + s, mat, devant, T(0, -D / 2, 0), pignon=(0, W / 2 * t, 0), **o)
    mur(m, W, s, H + s, mat, [("ogive", 0.0, s + 1.4, 1.6, H - 1.9)], T(0, D / 2, 0, rz=PI), pignon=(0, W / 2 * t, 0), **o)
    n = max(2, int(D / 3.3))
    for sg in (-1, 1):
        b = [("ogive", -D / 2 + (i + 0.5) * D / n, s + 0.95, 1.05, H - 1.55) for i in range(n)]
        mur(m, D - 0.02, s, H + s, mat, b, T(sg * W / 2, 0, 0, rz=sg * PI / 2), **o)
        for i in range(n + 1):                                          # contreforts ou pilastres
            y = -D / 2 + i * D / n
            if macon:
                for p, z1 in ((0.38, H * 0.45), (0.22, H * 0.82)):
                    a, b_ = sorted((sg * (W / 2), sg * (W / 2 + p)))
                    m.boite(a, b_, y - 0.22, y + 0.22, 0, s + z1, MACONNE[mat], uv=plan(), fil=[0, 0, 1], biseau=0.0)
                    m.boite(a - 0.02, b_ + 0.02, y - 0.25, y + 0.25, s + z1, s + z1 + 0.08, "mur_pierre", biseau=0.0)
            else:
                m.boite(sg * W / 2 - 0.08, sg * W / 2 + 0.08, y - 0.08, y + 0.08, s - 0.05, H + s, bois)
    d, nc_ = m.depuis(), len(m.colliders)
    toit_pignon(m, D, W, H + s, pente, toit, bois, deb=0.3, grand=D > 16)
    place(m, d, nc_, T(0, 0, 0, rz=PI / 2))
    zf = H + s + W / 2 * t
    front = 0.0
    if cl == "tour":
        yt = -D / 2 - 0.55
        hc = v["hauteur_clocher"]
        zb = max(zf + 0.3, hc * 0.55)                                     # plancher des cloches
        demi = T_ / 2
        for k, (dx, dy, rz) in enumerate(((0, -demi, 0), (demi, 0, PI / 2), (0, demi, PI), (-demi, 0, -PI / 2))):
            bas = [("double", 0.0, s, 1.8, hp), ("ogive", 0.0, s + hp + 0.6, 0.9, 1.9)] if k == 0 else []
            mur(m, T_, s if k != 2 else H + s, zb, mat, bas, T(dx, yt + dy, 0, rz=rz), **o)
            mur(m, T_ - 0.3, zb + 0.3, zb + 2.5, mat, [("lucarne", 0.0, zb + 0.55, T_ * 0.45, 1.6)], T(dx * 0.85, yt + dy * 0.85, 0, rz=rz), **o)
        for z, p in ((zb, 0.22), (zb + 2.5, 0.2)):
            m.boite(-demi - p, demi + p, yt - demi - p, yt + demi + p, z - 0.02, z + 0.3 if z == zb else z + 0.22, bois)
        for sx in (-1, 1):
            for sy in (-1, 1):
                m.boite(sx * demi - 0.09, sx * demi + 0.09, yt + sy * demi - 0.09, yt + sy * demi + 0.09, s, zb, bois if not macon else "mur_pierre", biseau=0.01)
        fleche(m, 0, yt, zb + 2.72, demi * 0.95, max(2.5, hc - zb - 3.9), toit)
        piles_h = s - 0.02
        m.boite(-demi, demi, yt - demi, -D / 2, 0, piles_h, "mur_pierre", uv=plan(), biseau=0.0)
        m.collision(-demi, demi, yt - demi, -D / 2, 0, zb + 2.5)
        front = demi + 0.55
    elif cl == "clocheton":
        clocheton(m, 0, -D / 2 + 1.0, zf + 0.25, bois, toit)
    if cl != "tour":
        m.boite(-0.05, 0.05, -D / 2 - 0.33, -D / 2 - 0.25, zf + 0.1, zf + 1.1, bois)
        m.boite(-0.3, 0.3, -D / 2 - 0.33, -D / 2 - 0.25, zf + 0.68, zf + 0.78, bois)
    d, nc_ = m.depuis(), len(m.colliders)
    escalier(m, 0.0, -D / 2 - front - 0.02, s, 2.4, "cypres")
    front += max(0, math.ceil(s / 0.18) - 1) * 0.28
    place(m, debut, nc, T(0, front / 2, 0))


GAB_EGLISE = Gabarit("eglise", "Église ou chapelle de campagne : fenêtres en ogive, clocher-porche à flèche ou campanile",
    dict(largeur=nombre(9.0, 5.5, 14.0, "façade, en m"), longueur=nombre(15.0, 8.0, 26.0, "en m"), hauteur_mur=nombre(5.0, 3.6, 8.0, "en m"),
         pente=nombre(42, 30, 52, "pente du toit en degrés"), clocher=choix("tour", ["tour", "clocheton", "aucun"], "clocher-porche à flèche, petit campanile, ou simple croix"),
         hauteur_clocher=nombre(15.0, 9.0, 18.0, "hauteur totale du clocher-porche, en m"), murs=choix("peint_blanc", BOIS + ["brique", "brique_sombre", "brique_chaulee", "pierre"], "murs"),
         boiseries=choix("peint_blanc", BOIS, "cadres et rives"), portes=choix("cypres_sombre", BOIS, "portes"), toit=choix("tole", COUVERTURES, "couverture"),
         vitraux=oui(False, "vitres de couleur ambrée")),
    220000, False, eglise_dims, eglise, avant_x=True)


FAMILLES = [GAB_BATIMENT, GAB_SHOTGUN, GAB_MANOIR, GAB_EGLISE]
