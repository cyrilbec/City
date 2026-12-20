"""Usure de la voirie : réparations d'enrobé, joints de bitume, taches, trottoirs refaits par tronçons."""
import math
import random

from materials import N
from photo import Tex, choisir, flat_when_wet, have, vary, wet_ground

Z0 = .16                                               # dessus du trottoir (dalle de base à 0.156)
# z des couches (en m, au-dessus de la chaussée) : un niveau par type pour éviter les conflits
Z_GUT, Z_OIL, Z_TRK, Z_CRK, Z_RING, Z_PAT, Z_RIM, Z_HOLE = .001, .0014, .0017, .0021, .0024, .0028, .0031, .0034
# trottoirs : type, poids ; teinte de base du béton d'origine = celle de "sidewalk" dans photo.py
KINDS = (("orig", .30), ("clair", .17), ("sombre", .14), ("neuf", .12), ("brique", .09), ("dalle", .09), ("fissure", .09))
BASE = (.27, .255, .23)


def _layer(n, mask):
    """Surface semi-transparente : où le masque est nul, on voit la chaussée dessous."""
    tr, mx = n.new("ShaderNodeBsdfTransparent"), n.new("ShaderNodeMixShader")
    n.set(mx.inputs[0], mask)
    o = next(x for x in n.nt.nodes if x.type == "OUTPUT_MATERIAL")
    n.nt.links.new(tr.outputs[0], mx.inputs[1]); n.nt.links.new(n.b.outputs[0], mx.inputs[2]); n.nt.links.new(mx.outputs[0], o.inputs["Surface"])


def _uv(n):
    uv = n.uv()
    return n.sep(uv, 0), n.sep(uv, 1)


def _fray(n, v, amp=.9, scale=5.):
    """v (0 à 1 en travers de la bande) bougé par un bruit : bord diffus et irrégulier."""
    return n.math("ADD", v, n.math("MULTIPLY", n.math("SUBTRACT", n.noise(n.pos(), scale, 4, .6), .5), amp))


def _patchy(n, scale, lo, hi):
    return n.ramp(n.noise(n.pos(), scale, 3, .6), .3, .7, lo, hi)


def _concrete(n, real, night, cracks=False, new=False):
    """Béton de trottoir teinté par Col ; `cracks` ajoute un réseau de fissures sombres."""
    c = n.attr("Col")
    if real:
        a = Tex(n, "concrete_pavement", zoom=1.35)
        col = vary(n, a.tinted(c), .3, .92 if new else .8, 1.06 if new else 1.1)
        col, r, pool = wet_ground(n, col, n.mul(a.rough, (.8,) * 3) if new else a.rough, night, .3 if new else 1. if night else .45)
        nor = a.normal(.7 if new else 1.1)
    else:
        col = vary(n, n.mix(n.ramp(n.noise(n.pos(), 40, 3), .4, .7, 0, .3), c, n.mul(c, (.8, .8, .8))), .3, .85, 1.08)
        r, pool, nor = .88, None, n.bump(n.noise(n.pos(), 50, 3), .15, .008)
    if cracks:
        w = n.new("ShaderNodeVectorMath", operation="ADD")
        nz = n.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 2.5
        n.set(nz.inputs["Vector"], n.pos())
        sc = n.new("ShaderNodeVectorMath", operation="SCALE"); sc.inputs["Scale"].default_value = .35
        n.set(sc.inputs[0], nz.outputs["Color"])
        n.set(w.inputs[0], n.pos()); n.set(w.inputs[1], sc.outputs[0])
        vo = n.new("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
        n.set(vo.inputs["Vector"], w.outputs[0]); vo.inputs["Scale"].default_value = .8
        k = n.math("MULTIPLY", n.ramp(vo.outputs["Distance"], .004, .028, 1, 0), n.ramp(n.noise(n.pos(), 1.3, 3), .3, .55, .25, 1))
        col = n.mix(n.math("MULTIPLY", k, .9), col, (.018, .017, .015))
        bp = n.new("ShaderNodeBump"); bp.inputs["Distance"].default_value = .01
        n.set(bp.inputs["Height"], n.math("MULTIPLY", k, -1.))
        if real:
            n.set(bp.inputs["Normal"], nor)
        nor = bp.outputs[0]
    n.out(col, r, nor)
    if pool is not None:
        flat_when_wet(n, pool)


def materials_for(night, real):
    """Crée les matériaux propres à ce fichier (après ceux de materials.py et photo.py)."""
    # trottoirs refaits par tronçons
    _concrete(N("w_sw_conc"), real, night)
    _concrete(N("w_sw_new"), real, night, new=True)
    _concrete(N("w_sw_crack"), real, night, cracks=True)
    n = N("w_sw_brick")                                 # briques en chevrons ; Col ~ (1, 1, 1) n'est qu'un facteur de nuance
    c = n.attr("Col")
    if real:
        a = Tex(n, "herringbone_brick", zoom=1.)
        col, r, pool = wet_ground(n, vary(n, n.mul(a.color, c), .3), a.rough, night, 1. if night else .45)
        n.out(col, r, a.normal(1.1))
        flat_when_wet(n, pool)
    else:
        bc, bf = n.brick(n.uv(), (.27, .125, .085), (.17, .08, .06), (.06, .055, .045), .2, .1, .007, .5)
        n.out(vary(n, n.mul(bc, c), .3), .85, n.bump(n.math("MULTIPLY", bf, -1.), .5, .008))
    n = N("w_sw_flag")                                  # dalles anciennes, Col = teinte
    c = n.attr("Col")
    if real:
        a = Tex(n, choisir("large_grey_tiles", "stone_pavers"), zoom=1.5 if have("large_grey_tiles") else 1.2)
        base = a.tinted(c) if not have("large_grey_tiles") else n.mix(.4, a.tinted(c), c)      # dalles de schiste : 60 % du contraste de la photo
        col, r, pool = wet_ground(n, vary(n, base, .3), a.rough, night, 1. if night else .45)
        n.out(col, r, a.normal(1.1 if not have("large_grey_tiles") else .6))
        flat_when_wet(n, pool)
    else:
        bc, bf = n.brick(n.uv(), c, n.mul(c, (.72, .72, .72)), (.05, .05, .045), .95, .62, .014, .5)
        n.out(vary(n, bc, .3), .85, n.bump(n.math("MULTIPLY", bf, -1.), .5, .012))
    n = N("w_joint")                                    # joint de dilatation entre deux tronçons
    n.out((.032, .03, .027), .92)
    n = N("granit")                                     # bordures de granit : grain serré, pied noirci par le caniveau ; Col = nuance de chaque pierre
    p = n.pos()
    big = n.noise(p, 2.6, 4, .6)
    col = n.mul(n.attr("Col"), n.mix(n.noise(p, 420, 2, .6), (.68,) * 3, (1.22,) * 3))
    col = n.mix(n.ramp(n.noise(p, 9, 4), .35, .75, 0, .35), col, n.mul(col, (.7, .66, .6)))
    grime = n.math("MULTIPLY", n.ramp(n.sep(p, 2), .13, .0), n.ramp(n.noise(p, 1.6, 5), .25, .65, .45, 1.))
    n.out(n.mix(n.math("MULTIPLY", grime, .85), col, (.03, .028, .025)), n.ramp(big, .3, .7, .5, .78), n.bump(n.noise(p, 130, 4, .6), .3, .003))
    n = N("briquet")                                    # brique isolée d'un trottoir défoncé ; Col = teinte de la brique
    p = n.pos()
    col = n.mul(n.attr("Col"), n.mix(n.noise(p, 55, 3, .6), (.72,) * 3, (1.2,) * 3))
    col = n.mix(n.ramp(n.noise(p, 7, 4), .4, .7, 0, .55), col, (.06, .052, .044))
    n.out(col, n.ramp(n.noise(p, 30, 3), .3, .7, .78, .95), n.bump(n.noise(p, 170, 3, .6), .5, .0025))

    # chaussée : réparations d'enrobé, bitume des joints, nid-de-poule
    n = N("w_patch")
    c = n.attr("Col")
    if real:
        a = Tex(n, "asphalt_02", zoom=.75)
        col, r, pool = wet_ground(n, a.tinted(c), a.rough, night, 1., (.4, .58))
        n.out(col, r, a.normal())
        flat_when_wet(n, pool)
    else:
        n.out(n.mul(c, n.mix(n.noise(n.pos(), 80, 3), (.9, .9, .9), (1.2, 1.2, 1.2))), .9, n.bump(n.noise(n.pos(), 90, 3), .2, .006))
    n = N("w_crack")                                    # bitume de colmatage : noir, un peu brillant
    n.out(n.mul((.011, .011, .012), n.mix(n.noise(n.pos(), 25, 3), (.8,) * 3, (1.3,) * 3)), n.ramp(n.noise(n.pos(), 6, 3), .3, .7, .4, .68), Specular_IOR_Level=.3)
    n = N("w_hole")                                     # nid-de-poule : gravillon sombre
    n.out(n.mul((.014, .013, .012), n.mix(n.noise(n.pos(), 120, 3), (.7,) * 3, (1.5,) * 3)), .85, n.bump(n.noise(n.pos(), 60, 4), .6, .02))

    # couches diffuses : bandes et taches, masque venant des uv (v : 0 au bord clair, 1 au bord franc)
    n = N("w_gut")                                      # caniveau sale
    n.out(n.mul((.03, .027, .023), n.attr("Col")), .88)
    v = _uv(n)[1]
    _layer(n, n.math("MULTIPLY", n.ramp(_fray(n, v), .1, .8), n.math("MULTIPLY", _patchy(n, .35, .55, 1.), .88)))
    n = N("w_track")                                    # traces de roues, enrobé poli
    n.out(n.mul((.016, .015, .014), n.attr("Col")), .5)
    v = _uv(n)[1]
    across = n.ramp(n.math("SUBTRACT", 1., n.math("ABSOLUTE", n.math("SUBTRACT", n.math("MULTIPLY", v, 2.), 1.))), 0, .75)
    _layer(n, n.math("MULTIPLY", across, n.math("MULTIPLY", _patchy(n, .5, .1, .8), .55)))
    n = N("w_oil")                                      # tache d'huile sous une voiture
    n.out(n.mul((.014, .012, .01), n.attr("Col")), .3)
    u, v = _uv(n)
    x, y = n.math("SUBTRACT", u, .5), n.math("SUBTRACT", v, .5)
    edge = n.math("SUBTRACT", 1., n.math("MULTIPLY", n.math("SQRT", n.math("ADD", n.math("MULTIPLY", x, x), n.math("MULTIPLY", y, y))), 2.))
    _layer(n, n.math("MULTIPLY", n.ramp(_fray(n, edge, .8, 4.), .05, .6), .7))
    n = N("w_foot")                                     # pied des murs : poussière et boue
    n.out(n.mul((.06, .05, .04), n.attr("Col")), .95)
    v = _uv(n)[1]
    _layer(n, n.math("MULTIPLY", n.ramp(_fray(n, v, .8, 7.), .1, .95), n.math("MULTIPLY", _patchy(n, .5, .4, 1.), .75)))



# ---------------------------------------------------------------------------------------------- bordures et trottoirs abîmés (vraie géométrie)
HEAVES = []                                            # centres des soulèvements posés (pour placer des vues de contrôle)
BRICKS = ((.30, .12, .075), (.25, .105, .07), (.34, .16, .10), (.21, .09, .062), (.37, .21, .14), (.27, .115, .09))
GRANITES = ((.38, .372, .358), (.43, .415, .395), (.32, .316, .308), (.42, .365, .33), (.35, .36, .37))


def _area(P):
    return sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(P, P[1:] + P[:1]))


def _solid(b, top, z0, mat, col=(1, 1, 1), side="curb", scol=(1, 1, 1), min_side=.007):
    """Prisme : dessus `top` (liste de (x, y, z)), fond plat à z0 ; les flancs ne sont tracés que s'ils dépassent."""
    if _area(top) < 0:
        top = top[::-1]
    b.face(top, mat, col)
    for p, q in zip(top, top[1:] + top[:1]):
        if max(p[2], q[2]) - z0 > min_side:
            b.face([(p[0], p[1], z0), (q[0], q[1], z0), q, p], side, scol)


def curb_stones(b, at, len_, rng):
    """Bordure de granit pierre par pierre : joints, ébréchures aux angles, pierres tassées ou déchaussées."""
    s = .24 + rng.uniform(0, .6)
    d0, d1, zb = -.012, .2, -.025
    tone = rng.choice(GRANITES)
    while s < len_ - .3:
        ln = min(rng.choice((1.2, 1.5, 1.8, 2.1, 2.4)) * rng.uniform(.93, 1.05), len_ - .24 - s)
        if ln < .4:
            break
        if rng.random() < .25:                                   # certains tronçons ont été remplacés : autre carrière
            tone = rng.choice(GRANITES)
        k = rng.uniform(.88, 1.1)
        col = (tone[0] * k, tone[1] * k * rng.uniform(.98, 1.02), tone[2] * k)
        lean = rng.uniform(.008, .026) if rng.random() < .28 else rng.uniform(0, .004)   # déchaussée : le haut part vers la rue
        zc, ds = .165 + rng.gauss(0, .004), rng.gauss(0, .005)
        if rng.random() < .1:
            zc += rng.uniform(.012, .03)                         # soulevée par une racine
        dl = lean * .9
        z4 = [max(.157, v) for v in (zc - ds - dl, zc + ds - dl, zc + ds + dl * .1, zc - ds + dl * .1)]
        sh = -lean * .5
        s1 = s + ln
        T = [(*at(s, d0 + sh), z4[0]), (*at(s1, d0 + sh), z4[1]), (*at(s1, d1 + sh), z4[2]), (*at(s, d1 + sh), z4[3])]
        B = [(*at(s, d0), zb), (*at(s1, d0), zb), (*at(s1, d1), zb), (*at(s, d1), zb)]
        f = lambda *v: b.face(list(v), "granit", col)
        chip = rng.random() < .34
        if not chip:
            f(*T)
            f(B[0], B[1], T[1], T[0])
            f(B[1], B[2], T[2], T[1])
            f(B[3], B[2], T[2], T[3])
            f(B[0], B[3], T[3], T[0])
        else:
            c1 = rng.random() < .5
            ca, cb, h = rng.uniform(.05, .17), rng.uniform(.03, .07), rng.uniform(.025, .06)
            mix = lambda p, q, t: tuple(p[i] + (q[i] - p[i]) * t for i in range(3))
            if not c1:                                           # ébréchure à l'angle avant, côté rue
                A, Bp, Cl = mix(T[0], T[1], ca / ln), mix(T[0], T[3], cb / (d1 - d0)), (T[0][0], T[0][1], T[0][2] - h)
                f(A, T[1], T[2], T[3], Bp)
                f(Bp, Cl, A)
                f(B[0], B[1], T[1], A, Cl)
                f(B[0], B[3], T[3], Bp, Cl)
            else:
                A, Bp, Cl = mix(T[1], T[0], ca / ln), mix(T[1], T[2], cb / (d1 - d0)), (T[1][0], T[1][1], T[1][2] - h)
                f(T[0], A, Bp, T[2], T[3])
                f(A, Cl, Bp)
                f(B[0], B[1], Cl, A, T[0])
                f(B[1], B[2], T[2], Bp, Cl)
            if not c1:
                f(B[1], B[2], T[2], T[1])
            else:
                f(B[0], B[3], T[3], T[0])
            f(B[3], B[2], T[2], T[3])
        s = s1 + rng.uniform(.006, .02)


def sidewalk_wear(b, at, len_, walk, subtropical, trees, rng):
    """Trottoir de La Nouvelle-Orléans : briques soulevées par les racines des chênes, dalles basculées, trous, rustines, plaques."""
    z0 = Z0
    zb = z0 + .0015                                            # lit de terre sous les briques
    zf = z0 + .006                                             # dessus d'une brique à plat
    d_lo, d_hi = .5, walk - .3
    if d_hi - d_lo < .9:
        return
    x0, y0 = at(0, 0)
    ux, uy = at(1, 0)[0] - x0, at(1, 0)[1] - y0
    vx, vy = at(0, 1)[0] - x0, at(0, 1)[1] - y0

    def soil(cs, cd, a, e, ang, n=18):
        """Lit de terre irrégulier, un peu plus grand que la zone de briques."""
        ca, sa = math.cos(ang), math.sin(ang)
        pts = []
        for i in range(n):
            t, k = 6.2832 * i / n + .1, rng.uniform(.9, 1.06)
            x, y = a / 2 * k * math.cos(t), e / 2 * k * math.sin(t)
            pts.append((*at(cs + x * ca - y * sa, cd + x * sa + y * ca), zb + .0005))
        _solid(b, pts, zb - .01, "soil")

    def heave(cs, cd, ls, wd, amp, ang, root=True):
        """Briques en appareil à joints décalés, soulevées le long d'une crête (orientée `ang` dans le plan s-d), certaines manquantes ou cassées."""
        ca, sa = math.cos(ang), math.sin(ang)

        def lift(s, d):
            dx, dy = s - cs, d - cd
            l, t = dx * ca + dy * sa, -dx * sa + dy * ca
            return amp * math.exp(-(t / (wd * .42)) ** 2) * math.exp(-(l / (ls * .42)) ** 4)
        soil(cs, cd, ls * 1.04, wd * 1.04, ang)
        HEAVES.append((*at(cs, cd), amp))
        if root and amp > .02:                                   # la racine, visible là où il manque des briques
            r, pts = .3 * amp + .006, []
            for i in range(13):
                l = ls * (i / 12 - .5) * .84
                t = .05 * math.sin(l * 2.7 + cs)
                s_, d_ = cs + l * ca - t * sa, cd + l * sa + t * ca
                pts.append((*at(s_, d_), zb + .2 * amp + .004))
            b.tube(pts, r, "bark", n=6, r1=r * .6, smooth=True)
        row = 0
        d = cd - wd / 2 - .3
        while d < cd + wd / 2 + .3:
            s = cs - ls / 2 - .3 + (.1025 if row % 2 else 0) - .2
            while s < cs + ls / 2 + .3:
                bl, bw = rng.choice((.205, .205, .205, .1)), .1
                sc, dc = s + bl / 2, d + bw / 2
                s += bl + .0
                dx, dy = sc - cs, dc - cd
                l, t = dx * ca + dy * sa, -dx * sa + dy * ca
                edge = (l / (ls / 2 * (1 + .25 * math.sin(7 * t + 3)))) ** 2 + (t / (wd / 2 * (1 + .2 * math.sin(5 * l + 1)))) ** 2
                if edge > 1 or not (d_lo - .1 < dc < d_hi + .1):
                    continue
                h = lift(sc, dc)
                hf = h / amp
                if hf > .55 and rng.random() < .15 or rng.random() < .025:
                    continue                                       # brique arrachée : la terre se voit
                gap = .004 + .22 * h
                hs, hd = bl / 2 - gap / 2, bw / 2 - gap / 2
                if rng.random() < .1:
                    hs *= rng.uniform(.45, .8)                     # brique cassée
                a0 = rng.gauss(0, .03 + .05 * hf)
                px, py = rng.gauss(0, .055 * hf + .012), rng.gauss(0, .055 * hf + .012)
                tone = rng.choice(BRICKS)
                k = rng.uniform(.9, 1.1)
                col = (tone[0] * k, tone[1] * k, tone[2] * k)
                top = []
                for cx, cy in ((-hs, -hd), (hs, -hd), (hs, hd), (-hs, hd)):
                    rs_, rd_ = sc + cx * math.cos(a0) - cy * math.sin(a0), dc + cx * math.sin(a0) + cy * math.cos(a0)
                    top.append((*at(rs_, rd_), zf + lift(rs_, rd_) + cx * px + cy * py + rng.uniform(-.0015, .0015)))
                _solid(b, top, zb, "briquet", col, "briquet", (col[0] * .8, col[1] * .8, col[2] * .8), .009)
            d += bw + .004
            row += 1

    def tilted(cs, cd, a, e, lift, ang, n=2):
        """Dalles de béton dont l'une a basculé : bord soulevé, gouttière de terre au pied."""
        ca, sa = math.cos(ang), math.sin(ang)
        soil(cs, cd, a * n * 1.02, e * 1.04, ang)
        for k in range(n):
            u0 = (k - (n - 1) / 2) * a
            lf = lift * rng.choice((.05, .05, 1., .6)) if n > 1 else lift
            axis = rng.random() < .5
            tone = BASE
            kk = rng.uniform(1.1, 1.6) if rng.random() < .55 else rng.uniform(.7, 1.)
            col = tuple(x * kk * (1 + rng.gauss(0, .012)) for x in tone)
            top = []
            for cx, cy in ((-a / 2 + .006, -e / 2 + .006), (a / 2 - .006, -e / 2 + .006), (a / 2 - .006, e / 2 - .006), (-a / 2 + .006, e / 2 - .006)):
                f = (cx / a + .5) if axis else (cy / e + .5)
                x_, y_ = u0 + cx, cy
                rs_, rd_ = cs + x_ * ca - y_ * sa, cd + x_ * sa + y_ * ca
                top.append((*at(rs_, rd_), zf + .002 + lf * f))
            _solid(b, top, zb, "w_sw_flag" if rng.random() < .3 else "w_sw_conc", col, "curb", (.7, .7, .7), .01)

    def rustine(cs, cd, ls, wd):
        """Rapiéçage : enrobé noir ou béton neuf, bords irréguliers, un peu en relief."""
        ang = rng.gauss(0, .06)
        P = [(-ls / 2, -wd / 2), (ls / 2, -wd / 2), (ls / 2, wd / 2), (-ls / 2, wd / 2)]
        poly = []
        for (x1, y1), (x2, y2) in zip(P, P[1:] + P[:1]):
            for i in range(4):
                poly.append((x1 + (x2 - x1) * i / 4 + rng.gauss(0, .012), y1 + (y2 - y1) * i / 4 + rng.gauss(0, .012)))
        ca, sa = math.cos(ang), math.sin(ang)
        zt = z0 + rng.uniform(.006, .012)
        black = rng.random() < .65
        col = tuple(x * rng.uniform(.9, 1.1) for x in ((.035, .034, .033) if black else (.34, .32, .29)))
        pg = [(*at(cs + x * ca - y * sa, cd + x * sa + y * ca), zt) for x, y in poly]
        _solid(b, pg, z0 - .002, "w_patch" if black else "w_sw_new", col, "w_patch" if black else "w_sw_new", col, .004)

    def plaque(cs, cd):
        """Regard de compteur d'eau ou de gaz : cadre de béton, couvercle de fonte."""
        ang = rng.choice((0, 0, .02, -.02))
        for hs, hd, z1, mat, col in ((.2, .29, z0 + .008, "curb", (1, 1, 1)), (.17, .26, z0 + .014, "cast", (1, 1, 1))):
            ca, sa = math.cos(ang), math.sin(ang)
            _solid(b, [(*at(cs + x * ca - y * sa, cd + x * sa + y * ca), z1) for x, y in ((-hs, -hd), (hs, -hd), (hs, hd), (-hs, hd))], z0 - .002, mat, col, mat, col, .004)

    # arbres voisins : une racine traverse le trottoir en face de chaque grand arbre
    done = []
    for tx, ty, reach in trees:
        s_t, d_t = (tx - x0) * ux + (ty - y0) * uy, (tx - x0) * vx + (ty - y0) * vy
        away = d_t - walk
        if not (2 < s_t < len_ - 2) or away < -1 or away > reach or any(abs(s_t - q) < 3 for q in done):
            continue
        done.append(s_t)
        near = 1 - max(0, away) / reach
        wd = d_hi - d_lo
        heave(s_t, (d_lo + d_hi) / 2, rng.uniform(1.2, 2.), wd * rng.uniform(.9, 1.1), .025 + .035 * near * rng.uniform(.7, 1.2), math.pi / 2 + rng.gauss(0, .25))
    dens = 1. if subtropical else .4
    s = rng.uniform(3, 22) / dens
    lo, hi = walk + .8, len_ - walk - .8
    while s < hi:
        if s > lo and all(abs(s - q) > 4 for q in done):
            cd = rng.uniform(d_lo + .5, d_hi - .5)
            kind = rng.choices(("racine", "dalle", "trou", "rustine", "plaque"), (3, 2, 2, 3, 1.5))[0]
            if kind == "racine":
                heave(s, (d_lo + d_hi) / 2 if rng.random() < .5 else cd, rng.uniform(1.4, 2.6), min(d_hi - d_lo, rng.uniform(1.0, 1.8)), rng.uniform(.02, .045), math.pi / 2 + rng.gauss(0, .5) if rng.random() < .6 else rng.gauss(0, .4))
            elif kind == "dalle":
                tilted(s, (d_lo + d_hi) / 2, rng.uniform(.8, 1.1), min(d_hi - d_lo, rng.uniform(.8, 1.2)), rng.uniform(.025, .065), rng.gauss(0, .04))
            elif kind == "trou":
                heave(s, cd, rng.uniform(.7, 1.2), rng.uniform(.5, .9), .012, rng.gauss(0, .4), root=False)
                soil(s, cd, rng.uniform(.3, .55), rng.uniform(.25, .4), rng.uniform(0, 3))
            elif kind == "rustine":
                rustine(s, cd, rng.uniform(.5, 1.6), min(rng.uniform(.35, .9), d_hi - d_lo - .1))
            else:
                plaque(s, rng.uniform(d_lo + .4, d_hi - .4))
            done.append(s)
        s += rng.uniform(12, 55) / dens


def street_wear(b, at, len_, walk, road, lab, busy, subtropical, trees=()):
    """Un côté de rue. at(s, d) donne (x, y) : d = 0 à la bordure, d > 0 vers la façade, d < 0 sur la chaussée."""
    x0, y0 = at(0, 0)
    rng = random.Random(f"{lab}|{x0:.2f}|{y0:.2f}")
    U = rng.uniform
    half = road / 2

    def put(pts, z, mat, col=(1, 1, 1), uv=None):
        """Face à plat vue de dessus dans le sens trigonométrique, quel que soit le sens de at()."""
        P = [at(s, d) for s, d in pts]
        uv = list(uv) if uv else list(P)
        if sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(P, P[1:] + P[:1])) < 0:
            P.reverse(); uv.reverse()
        b.face([(x, y, z) for x, y in P], mat, col, uv)

    def quad(s0, s1, d0, d1, z, mat, col=(1, 1, 1), uv=None):
        put([(s0, d0), (s1, d0), (s1, d1), (s0, d1)], z, mat, col, uv or [(0, 0), (1, 0), (1, 1), (0, 1)])

    def rect(s0, s1, d0, d1, jit):
        """Rectangle aux bords irréguliers, sens trigonométrique dans (s, d)."""
        ns, nd = max(1, int((s1 - s0) / .3)), max(1, int((d1 - d0) / .3))
        j = lambda: U(-jit, jit)
        return ([(s0 + (s1 - s0) * i / ns + j(), d0 + j()) for i in range(ns)] + [(s1 + j(), d0 + (d1 - d0) * i / nd + j()) for i in range(nd)]
                + [(s1 - (s1 - s0) * i / ns + j(), d1 + j()) for i in range(ns)] + [(s0 + j(), d1 - (d1 - d0) * i / nd + j()) for i in range(nd)])

    # --- trottoirs par tronçons
    lo, hi = walk, len_ - walk
    if hi - lo > 4:
        kinds = [k for k, _ in KINDS if k != "orig"]
        wts = [w for k, w in KINDS if k != "orig"]
        s, last = lo, None
        while s < hi - .5:
            e = s + U(5, 16)
            e = hi if hi - e < 5 else e
            k = "orig" if rng.random() < (KINDS[0][1] if subtropical else .8) else rng.choices(kinds, wts)[0]
            if k == last and k != "orig":
                k = "orig"
            last = k
            g = lambda *c: tuple(x * (1 + rng.gauss(0, .012)) for x in c)
            nuance = lambda t, c: g(*(x * t for x in c))         # un seul facteur pour les trois canaux : le gris reste gris
            if k == "clair":
                m, col = "w_sw_conc", nuance(U(1.3, 1.55), BASE)
            elif k == "sombre":
                m, col = "w_sw_conc", nuance(U(.55, .75), BASE)
            elif k == "neuf":
                m, col = "w_sw_new", nuance(U(1.5, 1.75), BASE)
            elif k == "fissure":
                m, col = "w_sw_crack", nuance(U(.8, 1.05), BASE)
            elif k == "brique":
                m, col = "w_sw_brick", nuance(U(.85, 1.1), (1, 1, 1))
            elif k == "dalle":
                m, col = "w_sw_flag", nuance(U(.85, 1.3), (.21, .205, .195))
            if k != "orig":
                put([(s, .2), (e, .2), (e, walk), (s, walk)], Z0, m, col, [(s, .2), (e, .2), (e, walk), (s, walk)])
            if e < hi:                                  # joint sombre fin entre deux tronçons
                quad(e - .008, e + .008, .2, walk, Z0 + .0005, "w_joint")
            s = e

    # --- pied des murs
    quad(0, len_, walk - .25, walk, Z0 + .001, "w_foot", (U(.9, 1.1),) * 3)

    # --- bordure de granit et trottoir abîmé : de la vraie géométrie, tirage à part (le plan et les réparations d'enrobé ne changent pas)
    g = random.Random(f"bord|{lab}|{x0:.2f}|{y0:.2f}")
    curb_stones(b, at, len_, g)
    sidewalk_wear(b, at, len_, walk, subtropical, trees, g)

    # --- chaussée
    if half < 1.2:
        return
    sk = 1. if subtropical else .6                       # densité des réparations
    quad(1, len_ - 1, -.35, 0, Z_GUT, "w_gut", (U(.9, 1.1),) * 3)
    lanes = [-half + .75] if road < 10 else [-(2.2 + (half - 2.2) / 2) + o for o in (-.75, .75)]
    pieces = max(1, int(len_ // 14))
    for c in lanes:                                      # traces de roues, par morceaux
        if c < -half + .2 or c > -.8:
            continue
        for i in range(pieces):
            a, e = len_ * i / pieces, len_ * (i + 1) / pieces
            quad(a, e, c - .17, c + .17, Z_TRK, "w_track", (U(.85, 1.15),) * 3)
    sl, sh = walk + .8, len_ - walk - .8
    if sh - sl < 3:
        return
    # taches d'huile sous les places de stationnement (une toutes les 5,5 m environ)
    s = sl
    while s < sh:
        if rng.random() < .35 + .35 * busy and half > 2:
            a = U(-.3, .3)
            cs, cd, hs, hd = s + U(0, 1.5), U(-1.45, -.95), U(.25, .6), U(.2, .4)
            ca, sa = math.cos(a), math.sin(a)
            put([(cs + ca * x - sa * y, cd + sa * x + ca * y) for x, y in ((-hs, -hd), (hs, -hd), (hs, hd), (-hs, hd))], Z_OIL, "w_oil", (U(.8, 1.2),) * 3, [(0, 0), (1, 0), (1, 1), (0, 1)])
        s += U(4.5, 6.5)
    # joint longitudinal le long du caniveau, par morceaux
    def strip(s, d, ang, L, w, bend, pull=0., step=.3):
        """Bande de bitume serpentant de 3 à 6 cm ; reste dans la chaussée utile."""
        pts, run, ang0 = [(s, d, w * U(.8, 1.2))], 0., ang
        while run < L:
            ang += rng.gauss(0, bend) - pull * (ang - ang0)
            s, d, run = s + step * math.cos(ang), d + step * math.sin(ang), run + step
            if not (sl < s < sh and -half + .1 < d < -.38):
                break
            pts.append((s, d, w * U(.8, 1.2)))
        for i in range(len(pts) - 1):
            L_, R_ = [], []
            for j in (i, i + 1):
                p, q = pts[max(j - 1, 0)], pts[min(j + 1, len(pts) - 1)]
                t = math.hypot(q[0] - p[0], q[1] - p[1]) or 1
                nx, ny = -(q[1] - p[1]) / t, (q[0] - p[0]) / t
                L_.append((pts[j][0] + nx * pts[j][2] / 2, pts[j][1] + ny * pts[j][2] / 2)); R_.append((pts[j][0] - nx * pts[j][2] / 2, pts[j][1] - ny * pts[j][2] / 2))
            put([R_[0], R_[1], L_[1], L_[0]], Z_CRK, "w_crack", uv=[(0, 0)] * 4)
        return pts
    s = sl + U(0, 8)
    while s < sh:
        L = U(8, 30)
        if rng.random() < .7:
            strip(s, -.42 + U(-.04, .04), U(-.03, .03), L, U(.03, .045), .03, .3)
        s += L + U(0, 10)
    # réparations d'enrobé : rectangles aux bords irréguliers, tranchées
    occ = []
    free = lambda s0, s1, d0, d1: all(s1 + .4 < a or s0 - .4 > b_ or d1 + .4 < c or d0 - .4 > e for a, b_, c, e in occ)
    for _ in range(int((sh - sl) / 9 * sk * U(.7, 1.3)) + 1):
        for _try in range(6):
            r = rng.random()
            if r < .55:
                ls, wd = U(1.5, 6), U(1., min(3.3, half - .9))
                s0, d1 = U(sl, sh - ls), -U(.5, half - wd - .1) if half - wd - .1 > .5 else -.5
                box = (s0, s0 + ls, d1 - wd, d1)
            elif r < .72:
                ls, wd = U(4, 14), U(.45, .7)
                s0, d1 = U(sl, max(sl, sh - ls)), -U(.5, max(.5, half - wd - .1))
                box = (s0, min(sh, s0 + ls), d1 - wd, d1)
            else:
                ls, wd = U(.5, .9), half - .6
                s0 = U(sl, sh - ls)
                box = (s0, s0 + ls, -half + .1, -.45)
            if box[1] > box[0] + .3 and box[2] < box[3] - .3 and box[2] > -half and free(*box):
                break
        else:
            continue
        occ.append(box)
        shade = rng.random()
        tone = U(.022, .034) if shade < .45 else U(.075, .1) if shade < .8 else U(.05, .06)
        col = (tone * U(.95, 1.05), tone * U(.95, 1.05), tone * U(.97, 1.08))
        jit = rng.choice((.006, .02, .045)) if box[1] - box[0] < 8 else .02
        if rng.random() < .65:                           # bourrelet de bitume autour de la réparation
            g = .06
            put(rect(box[0] - g, box[1] + g, box[2] - g, box[3] + g, .008), Z_RING, "w_crack", uv=None)
        put(rect(*box, jit), Z_PAT, "w_patch", col)
    # fissures colmatées : sur toute la chaussée, avec parfois des branches
    for _ in range(int((sh - sl) / 7 * sk * U(.7, 1.3)) + 1):
        r = rng.random()
        ang = U(-.5, .5) if r < .45 else math.copysign(math.pi / 2, rng.random() - .5) + U(-.5, .5) if r < .7 else U(0, 6.28)
        pts = strip(U(sl, sh), -U(.5, half - .2), ang, U(1.5, 6), U(.03, .06), .12)
        if rng.random() < .25 and len(pts) > 4:
            for _ in range(2):
                p = rng.choice(pts[1:-1])
                strip(p[0], p[1], ang + rng.choice((-1, 1)) * U(.6, 1.2), U(.6, 2.2), U(.03, .045), .15)
    # nid-de-poule, rare
    if rng.random() < (sh - sl) / 80 * sk:
        for _try in range(8):
            r0, cs, cd = U(.2, .45), U(sl + 1, sh - 1), -U(1.2, max(1.3, half - .6))
            if free(cs - r0 * 1.5, cs + r0 * 1.5, cd - r0 * 1.5, cd + r0 * 1.5):
                rad = [1 + U(-.25, .25) for _ in range(14)]
                for k, z, m, col in ((1.4, Z_RIM, "w_patch", (.11, .105, .1)), (1., Z_HOLE, "w_hole", (1, 1, 1))):
                    put([(cs + r0 * k * q * math.cos(6.2832 * i / 14), cd + r0 * k * q * math.sin(6.2832 * i / 14) * .8) for i, q in enumerate(rad)], z, m, col)
                break
