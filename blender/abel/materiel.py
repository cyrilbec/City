"""Matériel amovible d'Abel (chaque pièce porte la propriété « amovible ») et points d'attache nommés SOCKET_*."""
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

import habits as H
import matieres as M
import poils
import t_commun as C
import t_corps

V = Vector
unit, spline, doux = H.unit, H.spline, H.doux


def boite(nom, taille, pos, mat, rot=None, biseau=.004, us=1.0):
    o = C.boite(nom, taille, C.matiere_simple("m_vide", (.5, .5, .5)), pos, biseau, rot)
    M.change(o, mat)
    o.data.color_attributes["usure"].data.foreach_set("color", np.tile((us, us, us, 1), len(o.data.vertices)).astype(np.float32))
    return o


def teinte(o, k):
    k = k if isinstance(k, tuple) else (k, k, k)
    o.data.color_attributes["usure"].data.foreach_set("color", np.tile((*k, 1), len(o.data.vertices)).astype(np.float32))
    return o


def sangle(nom, pts, nors, l, e, mat, ferme=False):
    return M.change(C.ruban(nom, [V(p) for p in pts], [V(n) for n in nors], l, e, C.matiere_simple("m_vide", (.5, .5, .5)), ferme), mat)


def image_bois(nom, clair, fonce, graine, larg=512, haut=1024):
    """Bois brut : fil allongé, veines et nœuds (carte calculée)."""
    f = C.SORTIE / "textures" / f"T_Abel_{nom}_BaseColor.png"
    if not f.exists():
        rng = np.random.default_rng(graine)
        x = np.arange(larg) / larg
        y = np.arange(haut)[:, None] / haut
        d = sum(a * np.sin(2 * math.pi * (k * y + rng.random())) for k, a in ((1, .02), (2, .012), (5, .005)))
        fil = sum(a * np.sin(2 * math.pi * k * (x + d) + rng.uniform(0, 6)) for k, a in ((3, .5), (7, .4), (17, .35), (41, .3), (97, .2)))
        fin = rng.normal(0, 1, (haut // 32, larg)).repeat(32, 0)
        g = np.clip(.5 + .22 * fil + .10 * fin, 0, 1)[..., None]
        C.ecrit_png(f, (np.array(fonce) * (1 - g) + np.array(clair) * g).astype(np.float32))
    m = C.matiere_simple("M_Abel_" + nom, clair, .62, tex=f)
    return m


def image_fourrure():
    """Poil long et mèches : gris-brun, teinté pièce par pièce."""
    f = C.SORTIE / "textures" / "T_Abel_Fourrure_BaseColor.png"
    if not f.exists():
        rng = np.random.default_rng(5)
        n = 1024
        b = np.zeros((n, n), np.float32)
        import visage as Vz
        for ry, rx, a in ((24, 2, 1.0), (60, 6, 1.2), (140, 30, .8)):
            r = rng.normal(0, 1, (n, n)).astype(np.float32)
            for axe, k in ((0, ry), (1, rx)):
                F = np.fft.rfft(r, axis=axe)
                w = np.exp(-2 * (math.pi * np.fft.rfftfreq(n) * k) ** 2)
                r = np.fft.irfft(F * (w[:, None] if axe == 0 else w), n, axis=axe)
            b += a * r / r.std()
        g = np.clip(.5 + .17 * b, 0, 1)[..., None]
        C.ecrit_png(f, (np.array((.16, .12, .095)) * (1 - g) + np.array((.60, .52, .43)) * g).astype(np.float32))
    return f


def mat_fourrure():
    m = bpy.data.materials.get("M_Abel_Fourrure")
    if m:
        return m
    m = M.pbr("reprise").copy()
    m.name = "M_Abel_Fourrure"
    im = [n for n in m.node_tree.nodes if n.type == "TEX_IMAGE"]
    im[0].image = bpy.data.images.load(str(image_fourrure()), check_existing=True)
    for n in m.node_tree.nodes:
        if n.type == "MIX" and not n.inputs[7].is_linked:
            n.inputs[7].default_value = (1, 1, 1, 1)
        if n.type == "NORMAL_MAP":
            n.inputs["Strength"].default_value = .4
    return m


# ------------------------------------------------------------------ chapeau
def chapeau(P):
    """Feutre brun fatigué (planche 07) : bord large et ourlé, calotte pincée devant, lanière de cuir ; porté relevé, le regard dégagé."""
    import poils
    o = np.array((0, poils.CHAPEAU_Y, P["yeux"].z + poils.CHAPEAU_H))
    a = -poils.CHAPEAU_PENTE
    R_ = np.array(((1, 0, 0), (0, math.cos(a), -math.sin(a)), (0, math.sin(a), math.cos(a))))
    n = 64
    th = 2 * math.pi * np.arange(n) / n                              # 0 = devant
    s, c = np.sin(th), np.cos(th)
    tete = C.Surface(P["tete"])                                      # tour de tête mesuré dans le plan du chapeau, plus les cheveux

    def rayon(t, h_):
        d, q = R_ @ np.array((math.sin(t), -math.cos(t), 0)), o + R_ @ np.array((0, 0, h_))
        k = tete.rayon(tuple(q), tuple(d), .3)
        return float(np.linalg.norm(np.array(k[0]) - q)) if k and k[0] is not None else .08
    T_ = np.array([max(rayon(t, h_) for h_ in (.004, .02, .04)) for t in th]) + .0075
    for _ in range(4):
        T_ = np.maximum(T_ * .9995, (np.roll(T_, 1) + T_ + np.roll(T_, -1)) / 3)
    G = []
    for t in np.linspace(0, 1, 10):                                  # bord, de l'extérieur vers la calotte
        k = 1 - t
        e = (.081 + .006 * np.abs(s) - .017 * np.clip(-c, 0, 1) ** 2) * k + .0016 * k * np.sin(3 * th + .6)
        z = np.where(c > 0, -.013, .012) * k ** 1.4 * np.abs(c) - .004 * k ** 1.5 * s ** 2 + .0022 * k * np.sin(3 * th + 1) + .0009 * k * np.sin(5 * th + 2) - .003 * t
        G.append(np.stack([s * (T_ + e), -c * (T_ + e), z], 1))
    for t in np.linspace(.06, 1, 15):                                # calotte
        k = 1 - .09 * t - .035 * t ** 3
        if t > .84:
            k = k * (1 - .24 * ((t - .84) / .16) ** 1.8)
        x, y = s * T_ * k, -c * T_ * k
        pince = np.exp(-((np.abs(th - np.where(th > math.pi, 2 * math.pi, 0)) - .62) / .36) ** 2)       # deux creux de part et d'autre du devant
        m = 1 - .20 * pince * doux(t, .30, .92)
        z = (.100 + .022 * np.clip(-c, 0, 1) ** 1.2) * t ** .92 + .010 * t ** 3 * np.exp(-(th - np.where(th > math.pi, 2 * math.pi, 0)) ** 2 / .12)
        G.append(np.stack([x * m + .0030 * t * np.sin(2 * th + 2), y * (1 - .10 * pince * doux(t, .3, .9)), z + .005 * t * np.sin(th * 2 + .7)], 1))
    haut = G[-1]
    for t in (.80, .58, .36, .14):                                   # creux du dessus, en goutte
        q = haut * 1.0
        cen = np.array((.002, .006))
        q[:, :2] = cen + (haut[:, :2] - cen) * t
        q[:, 2] = haut[:, 2] * t + .102 * (1 - t) - .030 * (1 - t ** 2) * (.80 + .30 * c * t)
        G.append(q)
    G = np.stack(G)
    for _ in range(5):                                               # arête du dessus arrondie
        G[21:-1] = (G[20:-2] + 2 * G[21:-1] + G[22:]) / 4
        G[20:] = (np.roll(G[20:], 1, 1) + 4 * G[20:] + np.roll(G[20:], -1, 1)) / 6
    G[10:] += .0013 * np.sin(G[10:][..., [1, 2, 0]] * 95) + .0007 * np.sin(G[10:][..., [2, 0, 1]] * 210 + 1)   # feutre fatigué
    G = o + G @ R_.T
    nap = H.Nappe(G)
    ep = .0032
    haut_ = np.sign((nap.N[5] * R_[:, 2]).sum())
    dessous = G[:10] - nap.N[:10] * haut_ * ep
    R = np.concatenate([dessous[::-1], G[:1] + (G[:1] - G[1:2]) * .12 - nap.N[:1] * haut_ * ep / 2, G], 0)
    F, U = H.grille(R)
    m = len(R)
    F.append(tuple((m - 1) * n + i for i in range(n)))
    U.append([(R[-1, i, 0], R[-1, i, 1]) for i in range(n)])
    # usure : plaques fauves, poussière claire sur les arêtes, dessous du bord plus sombre
    q = R.reshape(-1, 3)
    u1, u2 = H.usure_bruit(q, .34, 11), H.usure_bruit(q * 2.3, .30, 23)
    rang = np.repeat(np.arange(m), n)
    fauve = np.clip((u2 - u2.mean()) / (u2.std() + 1e-6) - .5, 0, 1.6)[:, None]
    arete = np.where((rang >= 9) & (rang <= 12), .55, 0) + np.where((rang > m - 7) & (rang < m - 3), .28, 0)
    col = u1[:, None] * np.array((1.0, .93, .87)) * (1 + fauve * np.array((.42, .20, .02))) * (1 + arete[:, None] * np.array((1.0, .80, .58)))
    col *= np.where(rang < 9, .72, 1.0)[:, None]
    ob = H.oriente(M.objet("feutre", q, F, U, "feutre", col))
    centre = lambda b: unit((b - o) - ((b - o) @ R_[:, 2])[..., None] * R_[:, 2])
    b = nap.at(np.arange(0, n), np.full(n, 11.0), .0010)
    ruban = teinte(sangle("ruban", b, centre(b), .0118, .0018, "cuir", True), (1.35, 1.12, .92))
    passant = teinte(sangle("passant", b[13:16], centre(b[13:16]), .0165, .0038, "cuir"), (1.15, .92, .72))
    for x in (ruban, passant):
        x.data.shade_smooth()
        x.data.set_sharp_from_angle(angle=.9)
    b2 = nap.at(np.arange(0, n), np.full(n, 0.0), 0.0) + (nap.at(np.arange(0, n), np.full(n, 0.0), 0.0) - nap.at(np.arange(0, n), np.full(n, 1.0), 0.0)) * .10
    ourlet = teinte(M.tube("ourlet", [V(x) for x in b2 - R_[:, 2] * ep / 2], .0030, "feutre", n=5, ferme=True), (2.3, 1.75, 1.3))
    return M.fusion("abel_chapeau", [ob, ruban, passant, ourlet])


# ------------------------------------------------------------------ foulard
def foulard(P):
    peau = C.Surface(P["tete"], P["combinaison"], P["chemise"])
    n, k = 56, 14
    G = np.zeros((n, k, 3))
    for i in range(n):
        a = 2 * math.pi * i / n
        d = V((math.sin(a), -math.cos(a), 0))
        dev = max(0, math.cos(a))
        z = 1.572 - .072 * dev ** 2 + .020 * max(0, -math.cos(a))
        o = V((0, .012, z))
        r = peau.rayon(o, d, .3)
        r = (r[0] - o).length if r else .075
        for j in range(k):
            b = 2 * math.pi * j / k
            pli = .0022 * math.sin(3 * b + 5 * math.sin(a * 2)) + .0016 * math.sin(a * 9 + b * 2)
            G[i, j] = o + d * (r + .0095 + (.0085 + pli) * math.cos(b)) + V((0, 0, (.024 + .5 * pli) * math.sin(b)))
    F, U = H.grille(np.concatenate([G, G[:1]], 0))
    F = [tuple(q % (n * k) for q in f) for f in F]
    tour = H.oriente(M.objet("tour", G.reshape(-1, 3), F, U, "foulard", H.usure_bruit(G.reshape(-1, 3), .14, 3)))
    av = min(range(n * k), key=lambda q: G.reshape(-1, 3)[q, 1] + abs(G.reshape(-1, 3)[q, 0]))
    c = V(G.reshape(-1, 3)[av]) + V((0, .002, -.006))
    obs = [tour]
    nd = []                                                          # nœud : petit fuseau plissé
    for i, (dx, r) in enumerate(((-.021, .006), (-.014, .0125), (0, .0150), (.014, .0125), (.021, .006))):
        nd.append([c + V((dx, -.006 + .8 * r * math.cos(t) * -1, .9 * r * math.sin(t) * (1 + .12 * math.sin(4 * t)))) for t in np.linspace(0, 2 * math.pi, 12, endpoint=False)])
    nd = np.array(nd)
    F, U = H.grille(nd)
    obs.append(H.oriente(M.objet("noeud", nd.reshape(-1, 3), F, U, "foulard")))
    dessus = C.Surface(P["chemise"], P["manteau"], P["tete"])
    for s, long, dev in ((1, .175, .17), (-1, .160, .10)):              # deux pointes
        nv, nu = 14, 13
        Q = np.zeros((nv, nu, 3))
        for j in range(nv):
            t = j / (nv - 1)
            l = (.010 + .026 * math.sin(min(1, t / .62) * math.pi / 2)) * (1 if t < .62 else (1 - t) / .38 * .96 + .04)
            for i in range(nu):
                w = i / (nu - 1) * 2 - 1
                x = c.x + s * (.006 + dev * long * t) + w * l
                z = c.z - .008 - long * t
                h = dessus.bvh.ray_cast(V((x, -.6, z)), V((0, 1, 0)), 1)[0]
                y = min((h.y if h else c.y) - .006, c.y + .012 + .02 * t) if h else c.y
                Q[j, i] = (x, y - .0052 * math.sin(w * 5.5 + s) * (1 - .3 * t) - .003 - .006 * math.sin(3 * t + s), z + .010 * abs(w) * t)
        for _ in range(3):
            Q[1:-1, :, 1] = (Q[:-2, :, 1] + 2 * Q[1:-1, :, 1] + Q[2:, :, 1]) / 4
        for j in range(nv):                                             # jamais derrière le revers
            for i in range(nu):
                h = min((dessus.bvh.ray_cast(V((Q[j, i, 0] + e, -.6, Q[j, i, 2])), V((0, 1, 0)), 1)[0] or V((0, 1, 0))).y for e in (-.006, 0, .006))
                Q[j, i, 1] = min(Q[j, i, 1], h - .0065)
        nq = H.Nappe(Q, ferme=False)
        sg = -np.sign(nq.N[..., 1].mean())
        D = Q - nq.N * sg * .0014
        tr = np.concatenate([Q, D[:, ::-1]], 1)
        F, U = H.grille(tr)
        m = tr.shape[1]
        F.append(tuple((nv - 1) * m + i for i in range(m)))
        U.append([(0, 0)] * m)
        obs.append(H.oriente(M.objet("pointe", tr.reshape(-1, 3), F, U, "foulard", H.usure_bruit(tr.reshape(-1, 3), .14, 5))))
    return M.fusion("abel_foulard", obs)


# ------------------------------------------------------------------ moufles au cordon
def moufles(P):
    man = C.Surface(P["manteau"])
    obs = []
    for s in (1, -1):
        L = .205
        prof = [(0, .038, .018), (.12, .034, .016), (.28, .038, .019), (.50, .045, .023), (.72, .045, .022), (.90, .032, .016), (.98, .014, .008), (1, .004, .003)]
        nv, n = 20, 18
        A = spline([p[0] for p in prof], np.array([p[1:] for p in prof]), np.linspace(0, 1, nv))
        G = np.zeros((nv, n, 3))
        th = 2 * math.pi * np.arange(n) / n
        for j in range(nv):
            t = j / (nv - 1)
            G[j] = np.stack([A[j, 0] * np.sin(th) - .010 * t * t, -A[j, 1] * np.cos(th) + .0020 * np.sin(t * 14 + 2 * th), np.full(n, -L * t)], 1)
        F, U = H.grille(G)
        obs_m = [H.oriente(M.objet("moufle", G.reshape(-1, 3), F, U, "orignal", H.usure_bruit(G.reshape(-1, 3), .22, 4 + s)))]
        nap = H.Nappe(G)
        cu = [V((.024, 0, -.072)), V((.042, -.004, -.080)), V((.053, -.006, -.100)), V((.052, -.004, -.124)), V((.047, -.002, -.137))]
        obs_m.append(teinte(M.tube("pouce", C.courbe(cu, 3), [.010, .012, .0132, .014, .0145, .0145, .014, .0135, .0127, .0115, .0094, .006, .003][:len(C.courbe(cu, 3))], "orignal", n=10), .95))
        obs_m.append(teinte(M.tube("couture", [V(p) for p in nap.at(np.full(18, 4.5), np.linspace(0, 18.5, 18), .0003)], .0012, "orignal", n=4), .5))
        obs_m.append(teinte(M.tube("couture", [V(p) for p in nap.at(np.full(18, 13.5), np.linspace(0, 18.5, 18), .0003)], .0012, "orignal", n=4), .5))
        obs_m.append(teinte(M.tube("bord", [V(p) for p in nap.at(np.arange(n), np.zeros(n), .001)], .0045, "orignal", n=6, ferme=True), .8))
        obs_m.append(teinte(M.tube("coulisse", [V(p) for p in nap.at(np.arange(n), np.full(n, 2.4), .0004)], .0018, "lacet", n=5, ferme=True), .9))
        o = M.fusion("moufle", obs_m)
        x0, z0 = s * .058, 1.292 if s > 0 else 1.275
        h = man.bvh.ray_cast(V((x0, -.6, z0 - .12)), V((0, 1, 0)), 1)[0]
        Mx = Matrix.Translation((x0, h.y - .036, z0)) @ Matrix.Rotation(math.radians(-7 * s), 4, "Y") @ Matrix.Diagonal((s, 1, 1, 1))
        o.data.transform(Mx)
        if s < 0:
            o.data.flip_normals()
        obs.append(o)
        # cordon : de la moufle au cou, posé sur le col
        a = V((x0, h.y - .036, z0 + .004))
        pts = [a]
        for t in np.linspace(.08, 1, 26):
            x = x0 + (s * .108 - x0) * t
            z = z0 + (1.605 - z0) * t
            q = man.bvh.ray_cast(V((x, -.6, z)), V((0, 1, 0)), 1)[0]
            pts.append(V((x, (q.y if q and q.y < .02 else pts[-1].y) - .0055, z)))
        for a_ in np.linspace(.35, 1, 7):                              # derrière la nuque, sur le col
            g = math.pi * a_
            d = V((s * math.sin(g), -math.cos(g), 0))
            q = man.rayon(V((0, .02, 1.615)), d, .4)
            pts.append((q[0] if q else V((0, .02, 1.615)) + d * .13) + d * .003 + V((0, 0, .004)))
        obs.append(teinte(M.tube("cordon", C.courbe(pts, 3), .0021, "lacet", n=5), 1.5))
    return M.fusion("abel_moufles", obs)


# ------------------------------------------------------------------ ceinture, couteau, hachette
def ceinture(P):
    nap = P["manteau_nappe"]
    nv = nap.nv
    zl = nap.P[:, 0, 2]
    v = lambda z: np.interp(-z, -zl, np.arange(nv))
    n = 72
    uu = np.linspace(0, H.NU_B, n, endpoint=False)
    zz = 1.138 + .006 * np.cos(uu / H.NU_B * 2 * math.pi)
    x = nap.at(uu, v(zz))[:, 0]
    dev = np.cos(uu / H.NU_B * 2 * math.pi)
    h = np.where((dev > 0) & (x > -.09) & (x < .10), .0105, .0030)
    h = np.convolve(np.r_[h[-2:], h, h[:2]], (.15, .22, .26, .22, .15), "valid")
    p, no = nap.at(uu, v(zz), h), unit(nap.norm(uu, v(zz)) * (1, 1, 0))
    obs = [teinte(sangle("cuir", p, no, .045, .0040, "cuir", True), .72)]
    lait = M.metal()
    q, d = V(p[1]) + V(no[1]) * .0055, V(no[1])
    t = V((0, 0, 1)).cross(d).normalized()
    cad = [q + t * a + V((0, 0, b)) for a, b in ((-.026, -.029), (.026, -.029), (.026, .029), (-.026, .029))]
    obs += [M.tube("boucle", cad, .0036, lait, n=8, ferme=True), M.tube("ardillon", [q - t * .026 + d * .001, q + t * .028 + d * .004], .0022, lait, n=6)]
    obs.append(teinte(sangle("bout", p[2:11] + no[2:11] * .0046, no[2:11], .042, .0030, "cuir"), .80))
    bois, acier = image_bois("Bois", (.42, .28, .17), (.20, .12, .07), 3), M.metal("M_Abel_Acier", (.085, .082, .080), .55)
    man = C.Surface(P["manteau"])

    def pose(x_, z_, ecart):
        r = man.bvh.ray_cast(V((x_, -.7, z_)), V((0, 1, 0)), 1)[0]
        return V((x_, r.y - ecart, z_))
    # couteau dans son étui, côté droit
    a, b = pose(-.084, 1.125, .016), pose(-.098, .925, .012)
    ax = (b - a).normalized()
    etui = []
    for t_, w in ((-.10, .022), (0, .025), (.35, .026), (.75, .019), (1, .004)):
        c = a.lerp(b, t_)
        etui.append([c + V((w * math.cos(k), .0085 * math.sin(k), 0)) for k in np.linspace(0, 2 * math.pi, 14, endpoint=False)])
    E = np.array(etui)
    F, U = H.grille(E)
    obs.append(teinte(H.oriente(M.objet("etui", E.reshape(-1, 3), F, U, "cuir")), .85))
    for s in (-1, 1):
        for t_ in (.1, .35, .6, .85):
            c = a.lerp(b, t_) + V((s * (.021 - .012 * max(0, t_ - .35)), -.0085, 0))
            obs.append(M.tube("rivet", [c, c + V((0, -.0022, 0))], .0026, lait, n=7))
    obs.append(teinte(sangle("passant", [a + V((0, -.004, -.02)), a + V((0, -.012, .012)), a + V((0, -.010, .040))], [V((0, -1, 0))] * 3, .030, .003, "cuir"), .8))
    m0 = a - ax * .015
    pts = [m0 - ax * d_ for d_ in (0, .012, .05, .09, .108)]
    obs += [M.tube("manche", pts, [.0135, .0125, .0140, .0135, .0145], bois, n=10, aplati=.72, ref=(1, 0, 0)), M.tube("garde", [m0 + ax * .004, m0 - ax * .004], .0165, lait, n=10, aplati=.6, ref=(1, 0, 0))]
    # hachette passée dans la ceinture
    h0, h1 = pose(-.176, 1.150, .026), pose(-.212, .748, .020)
    ax = (h1 - h0).normalized()
    obs.append(M.tube("manche", [h0 - ax * .012, h0 + ax * .06, h0 + ax * .20, h0 + ax * .34, h1], [.0125, .0120, .0125, .0140, .0165], bois, n=10, aplati=.68, ref=(1, 0, 0)))
    pf = [(-.024, .017), (.018, .015), (.048, .026), (.074, .037), (.074, -.037), (.046, -.018), (.018, -.014), (-.024, -.015)]
    lat = V((.93, -.34, .06)).normalized()                               # tranchant vers le couteau, comme sur l'image 10
    lat = (lat - ax * lat.dot(ax)).normalized()
    e_ = lat.cross(ax).normalized()
    vs = []
    for s in (-1, 1):
        for u, w in pf:
            ep = .0125 * (1 if u < .03 else max(.02, 1 - (u - .03) / .048))
            vs.append(h0 + ax * (.012 - w) + lat * u + e_ * s * ep)
    k = len(pf)
    fs = [tuple(range(k)), tuple(range(2 * k - 1, k - 1, -1))] + [(i, (i + 1) % k, k + (i + 1) % k, k + i) for i in range(k)]
    fer = H.oriente(M.objet("fer", vs, fs, [[(0, 0)] * len(f) for f in fs], acier, lisse=False))
    obs.append(fer)
    obs.append(teinte(sangle("passant", [h0 + ax * .045 + V((-.022, .010, 0)), h0 + ax * .045 + V((0, -.016, 0)), h0 + ax * .045 + V((.022, .010, 0))], [V((-.7, -.7, 0)), V((0, -1, 0)), V((.7, -.7, 0))], .026, .003, "cuir"), .7))
    return M.fusion("abel_ceinture", obs)


# ------------------------------------------------------------------ claie
H_C, H_B = .070, .130                                               # claie et ballot remontés : le haut du ballot arrive au chapeau
YC = .198                                                            # plan de la claie


def claie(P):
    bois = image_bois("Bois_Claie", (.47, .36, .25), (.24, .17, .11), 8)
    obs = []
    for s in (-1, 1):
        a, b = V((s * .205, YC, .845 + H_C)), V((s * .175, YC - .004, 1.645 + H_C))
        obs.append(H.oriente(barre("montant", a, b, .038, .026, bois)))
    for z, l in ((.885, .415), (1.12, .400), (1.36, .385), (1.60, .365)):
        z += H_C
        obs.append(H.oriente(barre("traverse", V((-l / 2, YC - .022, z)), V((l / 2, YC - .022, z)), .032, .016, bois)))
        for s in (-1, 1):                                              # ligatures
            c = V((s * (.205 - .030 * (z - H_C - .845) / .8), YC - .010, z))
            for d in (1, -1):
                obs.append(M.tube("ligature", [c + V((d * x, y, w)) for x, y, w in ((-.024, -.018, -.021), (0, -.0235, 0), (.024, -.018, .021), (.022, .024, .022), (0, .026, 0), (-.022, .024, -.022))], .0024, "lacet", n=5, ferme=True))
    # toile tendue contre le dos
    nv, nu = 9, 9
    Q = np.zeros((nv, nu, 3))
    for j in range(nv):
        for i in range(nu):
            z = 1.565 + H_C - .40 * j / (nv - 1)
            x = (i / (nu - 1) * 2 - 1) * (.176 + .012 * j / (nv - 1))
            Q[j, i] = (x, YC - .031 - .004 * math.cos(x * 9), z + .005 * math.sin(i * 1.7))
    F, U = H.grille(np.concatenate([Q, (Q + (0, .003, 0))[:, ::-1]], 1))
    obs.append(H.oriente(M.objet("toile", np.concatenate([Q, (Q + (0, .003, 0))[:, ::-1]], 1).reshape(-1, 3), F, U, "sangle")))
    # bretelles de portage
    man = C.Surface(P["manteau"])
    boucle = M.metal()
    for s in (-1, 1):
        ctl = [(s * .085, YC - .025, 1.600 + H_C)]
        for y in (.13, .07, .01, -.05):
            q = man.bvh.ray_cast(V((s * .150, y, 2.2)), V((0, 0, -1)), 2)[0]
            ctl.append((s * .150, y, (q.z if q else 1.56) + .006))
        for z, x in ((1.50, .148), (1.42, .150), (1.32, .152), (1.22, .154), (1.13, .156)):
            q = man.bvh.ray_cast(V((s * x, -.7, z)), V((0, 1, 0)), 1)[0]
            ctl.append((s * x, q.y - .008, z))
        for g in (1.10, 1.40, 1.75, 2.10, 2.42):                                 # passe sous le bras jusqu'au bas de la claie
            z = 1.13 - (g - .8) * .13
            d = V((s * math.sin(g), -math.cos(g), 0))
            a_, av, ar = (float(np.interp(-z, -H.BUSTE[:, 0], H.BUSTE[:, k_])) for k_ in (1, 2, 3))
            x_, y_ = H.superellipse(np.array([s * g]), a_ + .012, av - .012, ar + .012)
            ctl.append((float(x_[0]), float(y_[0]), z))
        ctl.append((s * .195, YC - .022, .885 + H_C))
        pts = C.courbe(ctl, 4)
        cen = V((0, -.02, 0))
        nors = []
        for i, p in enumerate(pts):
            t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            r = V((p.x * .6, p.y + .02, 0))
            r = r.normalized() if r.length > .01 else V((0, 0, 1))
            if p.z > 1.5:
                r = (r * max(0, (1.58 - p.z) / .08) + V((0, 0, 1))).normalized()
            r = r - t * r.dot(t)
            nors.append(r.normalized())
        nors = [sum((nors[max(0, min(len(nors) - 1, i + k))] for k in (-2, -1, 0, 1, 2)), V()).normalized() for i in range(len(nors))]
        obs.append(sangle("bretelle", pts, nors, .044, .0045, "sangle"))
        i = int(len(pts) * .60)
        t = (pts[i + 1] - pts[i - 1]).normalized()
        x = t.cross(nors[i])
        obs.append(M.tube("boucle", [pts[i] + nors[i] * .006 + x * a + t * b for a, b in ((-.026, -.018), (.026, -.018), (.026, .018), (-.026, .018))], .0028, boucle, n=6, ferme=True))
    # collier de front, au repos sur le haut de la claie
    ctl = [(-.17, YC - .02, 1.60), (-.155, YC - .042, 1.52), (-.10, YC - .046, 1.43), (0, YC - .047, 1.395), (.10, YC - .046, 1.43), (.155, YC - .042, 1.52), (.17, YC - .02, 1.60)]
    ctl = [(x, y, z + H_C) for x, y, z in ctl]
    pts = C.courbe(ctl, 4)
    obs.append(teinte(sangle("collier_de_front", pts, [V((0, -1, 0))] * len(pts), .050, .004, "cuir"), 1.15))
    return M.fusion("abel_claie", obs)


def barre(nom, a, b, l, e, mat):
    """Barre de section rectangulaire arrondie, taillée à la main."""
    t = (b - a).normalized()
    x = t.cross(V((0, 1, 0))).normalized()
    y = x.cross(t)
    L = (b - a).length
    nv = 9
    G = []
    for j in range(nv):
        u = j / (nv - 1)
        k = .90 if j in (0, nv - 1) else 1 + .035 * math.sin(u * 17 + l * 300)
        c = a.lerp(b, u) + x * .0025 * math.sin(u * 9)
        G.append([c + (x * l * p + y * e * q) * k * .5 for p, q in ((-1, -.6), (-.7, -1), (.7, -1), (1, -.6), (1, .6), (.7, 1), (-.7, 1), (-1, .6))])
    G = np.array(G)
    F, U = H.grille(G)
    for j in (0, nv - 1):
        F.append(tuple(j * 8 + i for i in range(8)))
        U.append([(p * l * .5, q * e * .5) for p, q in ((-1, -.6), (-.7, -1), (.7, -1), (1, -.6), (1, .6), (.7, 1), (-.7, 1), (-1, .6))])
    U = [[(p * 4, q / L) for p, q in f] for f in U]
    return M.objet(nom, G.reshape(-1, 3), F, U, mat)


# ------------------------------------------------------------------ ballot de fourrures
def ballot(P):
    rng = np.random.default_rng(21)
    teintes = [(.62, .50, .40), (1.0, .92, .82), (.55, .42, .33), (.78, .70, .62), (1.15, 1.08, .98), (.50, .38, .30), (.85, .70, .55), (.66, .56, .48), (1.05, .95, .84)]
    y0 = YC + .010 + .138
    z = .895
    obs, G_, N_, C_ = [], [], [], []
    fourr = mat_fourrure()
    n = 44
    th = 2 * math.pi * np.arange(n) / n
    ends = []
    for k, tn in enumerate(teintes):
        ep = .100 + rng.uniform(-.014, .014)
        a, b = .232 + rng.uniform(-.014, .012), .148 + rng.uniform(-.010, .006)
        dx, dy = rng.uniform(-.010, .010), rng.uniform(-.006, .006)
        G = []
        for t in np.linspace(0, 1, 9):
            f = math.sin(math.pi * t) ** .32 if 0 < t < 1 else .0
            f = max(f, .86)
            x, y = H.superellipse(th, a * f, -b * f, b * f, 3.4)
            corde = 1 - .055 * np.exp(-((np.abs(x) - .110) / .020) ** 2) - .05 * np.exp(-(x / .02) ** 2) * 0
            pend = .012 * np.sin(3 * th + k) + .008 * np.sin(7 * th + 2 * k)
            G.append(np.stack([x + dx, y0 + y * corde + dy, z + ep * t + pend * (t - .5) * .8 + .004 * np.sin(5 * th + k)], 1))
        G = np.stack(G)
        G += .0035 * np.sin(G[..., [2, 0, 1]] * 60 + k)
        F, U = H.grille(G)
        m = len(G)
        for j in (0, m - 1):
            F.append(tuple(j * n + i for i in range(n)))
            U.append([(G[j, i, 0], G[j, i, 1]) for i in range(n)])
        U = [[(p * .11 + .13 * k, q * .11 + .37 * k) for p, q in f] for f in U]
        us = np.outer(H.usure_bruit(G.reshape(-1, 3), .3, k), tn)
        us *= (.55 + .45 * np.sin(math.pi * np.linspace(0, 1, m)) ** .5)[:, None].repeat(n, 1).reshape(-1, 1)      # creux entre les peaux
        ob = H.oriente(M.objet("peau", G.reshape(-1, 3), F, U, fourr, us))
        obs.append(ob)
        nap = H.Nappe(G)
        q = 1900
        u, v = rng.uniform(0, n, q), rng.beta(1.3, 1.3, q) * (m - 1.2)
        p, no = nap.at(u, v, -.002), nap.norm(u, v)
        d = unit(no * .55 + np.array((0, 0, -.75)) + rng.normal(0, .28, (q, 3)))
        L = rng.uniform(.018, .040, q)[:, None]
        w = np.linspace(0, 1, 5)[None, :, None]
        g = p[:, None] + no[:, None] * L[:, None] * .42 * np.sin(w * 1.6) + d[:, None] * L[:, None] * w ** 1.2 * .8
        G_.append(g)
        N_.append(np.repeat(no[:, None], 5, 1))
        C_.append(np.array(tn) * (.17, .135, .105) * rng.uniform(.5, 1.7, (q, 1)))
        z += ep * .965
        ends.append(z)
    haut = z
    corps = M.fusion("abel_ballot", obs)
    G_, N_, C_ = np.concatenate(G_), np.concatenate(N_), np.concatenate(C_)
    mb = poils.matiere_brins("M_Abel_Brins_Fourrure", .45)
    br = poils.brins("abel_brins_ballot", G_, N_, 12, .0070, .0022, .00008, np.clip(C_, 0, 1), rng, mb, .0016)
    import t_poils
    import tetes_mh
    mc = tetes_mh.matiere("M_Abel_Cartes_Fourrure", t_poils.texture_meches(), alpha=True, teinte=(.30, .225, .17), rug=.7)
    sel = rng.permutation(len(G_))[:1500]
    ca = poils.cartes("abel_cartes_ballot", G_[sel], N_[sel], .020, C_[sel], rng, mc, 4, .02)
    # ficelle en croix, étiquettes de bois
    ext = []
    surf = C.Surface(corps)

    def lien(plan, val, r=.0032):
        pts = []
        cz = (haut + .895) / 2
        for a in np.linspace(0, 2 * math.pi, 60, endpoint=False):
            if plan == "x":                                            # boucle verticale à x fixe
                o, d = V((val, y0, cz)), V((0, math.sin(a) * .36, math.cos(a)))
            else:                                                      # boucle horizontale à z fixe
                o, d = V((0, y0, val)), V((math.sin(a), -math.cos(a) * .66, 0))
            q = surf.rayon(o, d, 1.0)
            pts.append(q[0] + d.normalized() * .0022 if q else o + d * .2)
        for _ in range(3):                                             # corde tendue : pas de creux
            pts = [p if (p - V((p.x if plan == "x" else 0, y0, cz if plan == "x" else val))).length >= (((pts[i - 1] + pts[(i + 1) % 60]) / 2) - V((p.x if plan == "x" else 0, y0, cz if plan == "x" else val))).length else (pts[i - 1] + pts[(i + 1) % 60]) / 2 for i, p in enumerate(pts)]
        ext.append(teinte(M.tube("ficelle", pts, r, "lacet", n=6, ferme=True), 1.35))
        return pts
    for x in (-.110, .110):
        lien("x", x)
    ceints = [lien("z", zz) for zz in (1.16, 1.50)]
    bois = image_bois("Etiquettes", (.70, .57, .40), (.48, .36, .23), 14)
    encre = C.matiere_simple("M_Abel_Encre", (.05, .035, .025), .8)
    for (x, zz, inc) in ((-.165, 1.665, 8), (-.060, 1.61, -5), (.075, 1.43, 6), (.160, 1.69, -8), (-.02, 1.335, 3), (.150, 1.235, -4)):
        q = surf.bvh.ray_cast(V((x, 1.2, zz)), V((0, -1, 0)), 1.5)[0]
        p = q + V((0, .012, 0))
        R = Matrix.Translation(p) @ Matrix.Rotation(math.radians(inc), 4, "Y")
        e = C.boite("etiquette", (.024, .003, .050), C.matiere_simple("m_vide", (.5, .5, .5)), (0, 0, -.034), .0008)
        M.change(e, bois)
        e.data.transform(R)
        ext.append(e)
        for k in range(3):
            t = boite("trait", (.015 - .003 * k, .0006, .0016), (0, .0016, -.026 - .008 * k), encre, None, .0001)
            t.data.transform(R)
            ext.append(t)
        ext.append(teinte(M.tube("fil", [q + V((0, -.004, .030)), p + V((0, .003, .004)), R @ V((0, .002, -.013))], .0011, "lacet", n=4), 1.3))
    liens = M.fusion("abel_ballot_liens", ext)
    # toile cirée du comptoir : variante, hors de l'état de départ
    y = y0
    pts = [V((x, y + .004 * math.sin(x * 20), haut + .062)) for x in np.linspace(-.225, .225, 14)]
    rl = [.064 + .002 * math.sin(i * 1.9) for i in range(14)]
    toile = teinte(M.tube("abel_toile_ciree", pts, rl, "sangle", n=20), (.42, .50, .46))
    toile["variante"] = "acquise au comptoir"
    return corps, liens, toile, br, ca


# ------------------------------------------------------------------ raquettes
def raquettes(P):
    bois = image_bois("Frene", (.60, .42, .24), (.38, .24, .12), 9)
    obs = []
    L, l = .64, .28

    def contour(a):
        """Patte d'ours : ovale plus large vers l'avant."""
        z = math.cos(a)
        return V((l / 2 * math.sin(a) * (1 + .10 * z), 0, L / 2 * z)) * .975

    for k in range(2):
        un = []
        n = 48
        un.append(M.tube("cadre", [contour(2 * math.pi * i / n) for i in range(n)], .0095, bois, n=8, ferme=True, aplati=1.25, ref=(0, 1, 0)))

        def demi(z):
            a = math.acos(max(-1, min(1, z / (L / 2 * .975))))
            return contour(a).x
        for z in (.125, -.105):
            un.append(M.tube("traverse", [V((-demi(z), 0, z)), V((demi(z), 0, z))], .0085, bois, n=7))
        # treillis de lanières en trois directions
        for ang in (60, -60, 0):
            d = V((math.cos(math.radians(ang)), 0, math.sin(math.radians(ang))))
            nrm = V((-d.z, 0, d.x))
            for q in np.arange(-.33, .331, .0265):
                pts = []
                for t in np.linspace(-.36, .36, 145):
                    p = nrm * q + d * t
                    if abs(p.z) < L / 2 * .97 and abs(p.x) < demi(p.z) - .003:
                        pts.append(p)
                if len(pts) > 6:
                    a, b = pts[0], pts[-1]
                    if abs(ang) == 0 and -.125 < a.z < .145:
                        pass
                    e = .0014 * (1 if ang > 0 else -1 if ang < 0 else 0)
                    un.append(teinte(M.tube("laniere", [a, (a + b) / 2 + V((0, e * 2, 0)), b], .0013, "lacet", n=3, bouts=False), 1.6))
        for i in range(0, n, 3):                                          # enroulements du cadre
            p = contour(2 * math.pi * i / n)
            un.append(teinte(M.tube("tour", [p + V((0, -.0005, -.004)), p + V((0, .0005, .004))], .0128, "lacet", n=7, bouts=False), 1.5))
        un.append(teinte(sangle("bride", [V((-.055, -.004, .060)), V((-.03, -.020, .055)), V((.03, -.020, .055)), V((.055, -.004, .060))], [V((-.5, -1, 0)), V((0, -1, 0)), V((0, -1, 0)), V((.5, -1, 0))], .024, .003, "cuir"), .9))
        o = M.fusion("raquette", un)
        # sanglées sur le côté droit du ballot
        o.data.transform(Matrix.Translation((-.262 - .030 * k, YC + .175 + .008 * k, 1.235 + .015 * k)) @ Matrix.Rotation(math.radians(4 - 3 * k), 4, "X") @ Matrix.Rotation(math.radians(90), 4, "Z"))
        obs.append(o)
    for z in (1.13, 1.40):                                                # liens de sangle
        c = V((-.262, YC + .175, z))
        obs.append(teinte(M.tube("lien", [c + V((x, y, 0)) for x, y in ((.030, -.165), (-.052, -.150), (-.058, 0), (-.052, .150), (.030, .165))], .0034, "lacet", n=5), 1.35))
    return M.fusion("abel_raquettes", obs)


def attaches(P):
    """Points d'attache : objets vides sur les os, exportés sous le nom SOCKET_*."""
    rig = P["rig"]
    J = {b.name: b.head_local.copy() for b in rig.data.bones}
    pos = {"SOCKET_Tete_Chapeau": ("head", (0, .012, P["yeux"].z + .050)), "SOCKET_Dos_Claie": ("spine_04", (0, YC, 1.36 + H_C)), "SOCKET_Dos_Ballot": ("spine_04", (0, YC + .17, 1.34 + H_B)),
           "SOCKET_Dos_Raquettes": ("spine_04", (-.262, YC + .175, 1.235 + H_B)), "SOCKET_Cou_Foulard": ("neck_01", (0, -.09, 1.50)), "SOCKET_Cou_Moufles": ("spine_05", (0, -.21, 1.29)),
           "SOCKET_Ceinture_Couteau": ("spine_01", (-.084, -.22, 1.125)), "SOCKET_Ceinture_Hachette": ("spine_01", (-.176, -.20, 1.150)),
           "SOCKET_Main_D": ("hand_r", tuple(J["middle_01_r"] * .8 + J["hand_r"] * .2 + V((.03, 0, 0)))), "SOCKET_Main_G": ("hand_l", tuple(J["middle_01_l"] * .8 + J["hand_l"] * .2 + V((-.03, 0, 0))))}
    res = {}
    for n, (os_, p) in pos.items():
        e = bpy.data.objects.new(n, None)
        e.empty_display_size = .04
        bpy.context.scene.collection.objects.link(e)
        e.parent, e.parent_type, e.parent_bone = rig, "BONE", os_
        bpy.context.view_layer.update()
        e.matrix_world = Matrix.Translation(p)
        res[n] = (os_, [round(float(x), 4) for x in p])
    P["attaches"] = res


def construit(P):
    rig = P["rig"]
    corps = C.Surface(P["gabarit"])
    pieces = {"chapeau": (chapeau(P), "head"), "foulard": (foulard(P), None), "moufles": (moufles(P), "spine_05"), "ceinture": (ceinture(P), "spine_01"), "claie": (claie(P), "spine_04")}
    b, liens, toile, br, ca = ballot(P)
    raq = raquettes(P)
    for o in (b, liens, toile, ca, raq):
        o.data.transform(Matrix.Translation((0, 0, H_B)))
    att = br.data.attributes["position"].data
    co = np.empty(len(att) * 3, np.float32)
    att.foreach_get("vector", co)
    co[2::3] += H_B
    att.foreach_set("vector", co)
    pieces.update({"ballot": (b, "spine_04"), "liens": (liens, "spine_04"), "toile": (toile, "spine_04"), "cartes_ballot": (ca, "spine_04"), "raquettes": (raq, "spine_04")})
    for nom, (o, os_) in pieces.items():
        if os_:
            C.rigide(o, os_, rig)
        else:
            C.suit(o, corps, rig)
        o["amovible"] = True
    k = br.constraints.new("ARMATURE").targets.new()
    k.target, k.subtarget = rig, "spine_04"
    br["amovible"] = True
    P["brins"].append(br) if "brins" in P else None
    P["cartes"].append(ca) if "cartes" in P else None
    P["materiel"] = {n: o for n, (o, _) in pieces.items()}
    attaches(P)
