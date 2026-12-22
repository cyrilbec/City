"""Véhicules modélisés : berline, SUV, pick-up, camionnette, calèche à mule, vélos. L'avant regarde vers -y."""
import math
import random

import bpy
import numpy as np

import autos
from materials import N
from meshbuf import ID, Frame, MeshBuf, shade

TAU = 2 * math.pi


def curve(pts, x):
    """Courbe monotone douce passant par pts = [(x, y), ...]."""
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    k = max(i for i in range(len(xs)) if xs[i] <= x)
    h = [xs[i + 1] - xs[i] for i in range(len(xs) - 1)]
    d = [(ys[i + 1] - ys[i]) / h[i] for i in range(len(h))]
    m = lambda i: d[0] if i == 0 else d[-1] if i == len(h) else 0 if d[i - 1] * d[i] <= 0 else 2 * d[i - 1] * d[i] / (d[i - 1] + d[i])
    t = (x - xs[k]) / h[k]
    a, e = m(k) * h[k], m(k + 1) * h[k]
    return (2 * t ** 3 - 3 * t ** 2 + 1) * ys[k] + (t ** 3 - 2 * t ** 2 + t) * a + (3 * t ** 2 - 2 * t ** 3) * ys[k + 1] + (t ** 3 - t ** 2) * e


# x : 0 à l'avant, L à l'arrière. top : ligne de toit dans l'axe ; belt : ceinture de caisse ; glass : vitres latérales (début, fin)
# doors : arête avant de la porte avant, montant central, arête arrière de la porte arrière ; fs, rs : sièges avant et arrière (x du milieu de l'assise, rs = None sans banquette)
# roue : "alu" à rayons, "tole" (enjoliveur) ; fume : vitres arrière teintées ; wheel : rayon extérieur du pneu
CARS = {
    "car_sedan": dict(L=4.78, W=1.84, wheel=.335, axles=(.95, 3.74), sill=.2,
                      top=[(0, .74), (.06, .8), (.35, .87), (1.25, .965), (1.45, 1.), (2.05, 1.36), (2.6, 1.45), (3.2, 1.42), (3.95, 1.1), (4.2, 1.05), (4.62, 1.01), (4.78, .93)],
                      belt=[(0, .72), (.3, .8), (.9, .9), (1.5, .94), (3.4, .99), (4.2, .98), (4.78, .93)], shield=(1.42, 2.15), back=(3.12, 4.02), glass=(1.62, 3.72), posts=(2.62, 3.42), roof=.66,
                      doors=(1.56, 2.64, 3.44), fs=2.42, rs=3.3, roue="alu", fume=False, antenne="aileron"),
    "car_suv": dict(L=4.7, W=1.92, wheel=.37, axles=(.95, 3.72), sill=.27,
                    top=[(0, .86), (.06, .93), (.4, 1.02), (1.15, 1.12), (1.3, 1.16), (1.85, 1.58), (2.4, 1.69), (3.6, 1.68), (4.25, 1.6), (4.6, 1.15), (4.7, 1.03)],
                    belt=[(0, .84), (.35, .95), (1.3, 1.06), (3.6, 1.12), (4.7, 1.1)], shield=(1.28, 2.), back=(4.2, 4.62), glass=(1.5, 4.12), posts=(2.5, 3.4), roof=.74,
                    doors=(1.5, 2.52, 3.46), fs=2.5, rs=3.4, roue="alu", fume=True, antenne="fin"),
    "car_pickup": dict(L=5.6, W=1.98, wheel=.4, axles=(1.04, 4.35), sill=.36,
                       top=[(0, .96), (.06, 1.03), (.35, 1.12), (1.25, 1.18), (1.42, 1.22), (1.98, 1.68), (2.4, 1.8), (3.2, 1.79), (3.42, 1.7), (3.58, 1.2), (3.64, 1.16), (5.6, 1.16)],
                       belt=[(0, .95), (.4, 1.04), (1.4, 1.1), (3.5, 1.14), (5.6, 1.14)], shield=(1.4, 2.12), back=(3.36, 3.6), glass=(1.6, 3.4), posts=(2.55,), roof=.76, bed=(3.68, 5.5),
                       doors=(1.52, 2.55, 3.36), fs=2.45, rs=3.18, roue="alu", fume=True, antenne="fouet"),
    "car_van": dict(L=5.3, W=1.98, wheel=.36, axles=(.95, 4.2), sill=.28,
                    top=[(0, .9), (.07, 1.0), (.5, 1.12), (.95, 1.22), (1.5, 1.72), (2.0, 1.97), (2.6, 2.03), (4.9, 2.02), (5.2, 1.95), (5.3, 1.8)],
                    belt=[(0, .88), (.5, 1.), (1., 1.12), (5.3, 1.2)], shield=(.93, 1.75), back=(5.31, 5.4), glass=(1.25, 2.6), posts=(), roof=.84,
                    doors=(1.2, 2.5, None), fs=1.98, rs=None, roue="tole", fume=True, antenne="fouet"),
    "car_compact": dict(L=3.98, W=1.72, wheel=.31, axles=(.8, 2.82), sill=.17,
                        top=[(0, .68), (.06, .74), (.3, .8), (1.05, .88), (1.2, .93), (1.75, 1.3), (2.3, 1.43), (3.1, 1.41), (3.55, 1.28), (3.85, 1.04), (3.98, .92)],
                        belt=[(0, .66), (.3, .74), (.9, .8), (1.3, .83), (3.0, .9), (3.98, .9)], shield=(1.2, 1.82), back=(3.15, 3.8), glass=(1.4, 3.62), posts=(2.3, 3.1), roof=.7,
                        doors=(1.3, 2.3, 3.2), fs=2.0, rs=2.84, roue="tole", fume=False, antenne="fouet"),
    "car_taxi": dict(L=4.95, W=1.86, wheel=.33, axles=(.98, 3.84), sill=.2,
                     top=[(0, .74), (.06, .8), (.35, .88), (1.3, .97), (1.5, 1.01), (2.1, 1.38), (2.7, 1.46), (3.3, 1.43), (4.05, 1.12), (4.3, 1.07), (4.8, 1.03), (4.95, .95)],
                     belt=[(0, .72), (.3, .8), (.9, .9), (1.55, .95), (3.5, 1.), (4.4, .99), (4.95, .95)], shield=(1.5, 2.2), back=(3.2, 4.12), glass=(1.7, 3.85), posts=(2.7, 3.5), roof=.66,
                     doors=(1.64, 2.7, 3.52), fs=2.5, rs=3.4, roue="tole", fume=False, antenne="fouet", taxi=True),
}


def wheel(b, x, y, r, side, lite=False):
    """Roue : pneu bombé, jante à cinq doubles branches. side = +1 à droite."""
    w = .21
    F = Frame((x, y, r))
    P = lambda rr, a, u: (x + side * u, y + rr * math.cos(a), r + rr * math.sin(a))
    n = 14 if lite else 40
    prof = [(.62 * r, -.0), (.66 * r, .012), (.93 * r, .016), (.985 * r, -.012), (r, -.04), (r, -w + .04), (.96 * r, -w)]
    for (r0, u0), (r1, u1) in zip(prof, prof[1:]):
        for k in range(n):
            a, e = TAU * k / n, TAU * (k + 1) / n
            q = [P(r0, a, u0), P(r0, e, u0), P(r1, e, u1), P(r1, a, u1)]
            b.face(q if side > 0 else q[::-1], "rubber", smooth=True)
    b.face([P(.64 * r, TAU * k / n, -.09) for k in range(n)], "rubber")
    if lite:
        b.face([P(.6 * r, TAU * k / n, -.01) for k in range(n)], "alloy")
        return
    for k in range(n):                                            # bord de jante
        a, e = TAU * k / n, TAU * (k + 1) / n
        b.face([P(.64 * r, a, .004), P(.64 * r, e, .004), P(.58 * r, e, -.012), P(.58 * r, a, -.012)], "alloy", smooth=True)
        b.face([P(.58 * r, a, -.012), P(.58 * r, e, -.012), P(.58 * r, e, -.08), P(.58 * r, a, -.08)], "alloy", smooth=True)
    for k in range(5):
        for o in (-.13, .13):
            a = TAU * k / 5 + o
            for s in (-1, 1):
                q = [P(.1 * r, a + s * .5, -.008), P(.59 * r, a + s * .075, -.014), P(.59 * r, a, -.005), P(.1 * r, a, .0)]
                b.face(q, "alloy")
                b.face([P(.1 * r, a + s * .5, -.008), P(.59 * r, a + s * .075, -.014), P(.59 * r, a + s * .08, -.05), P(.1 * r, a + s * .5, -.05)], "alloy")
    b.face([P(.15 * r, TAU * k / 16, .004) for k in range(16)], "alloy")


def blob(b, c, r, mat, col=(1, 1, 1), n=12):
    """Ellipsoïde."""
    P = lambda i, j: tuple(c[k] + r[k] * v for k, v in enumerate((math.cos(TAU * i / n) * math.cos(math.pi * j / 8 - math.pi / 2), math.sin(TAU * i / n) * math.cos(math.pi * j / 8 - math.pi / 2), math.sin(math.pi * j / 8 - math.pi / 2))))
    for i in range(n):
        for j in range(8):
            q = [P(i, j), P(i + 1, j), P(i + 1, j + 1), P(i, j + 1)]
            b.face(q[1:] if j == 0 else q[:3] if j == 7 else q, mat, col, smooth=True)


def car_lite(kind, lite=True):
    """Version simple (vue Blender) : sans habitacle ni détails."""
    c = CARS[kind]
    b = MeshBuf()
    L, W, R = c["L"], c["W"] / 2, c["wheel"]
    nx = 34 if lite else 130
    xs = sorted({round(L * k / nx, 4) for k in range(nx + 1)} | {c["shield"][0], c["shield"][1], c["glass"][0], c["glass"][1], *c.get("bed", ()), *(p + s * .045 for p in c["posts"] for s in (-1, 1))})
    arch = R + .065

    def section(x):
        top, belt = curve(c["top"], x), curve(c["belt"], x)
        top = max(top, belt + .012)
        # arrondi du plan : la caisse se resserre aux deux bouts
        f, g = min(1., x / .62), min(1., (L - x) / .5)
        hw = W * (1 - .24 * (1 - f) ** 2.4) * (1 - .12 * (1 - g) ** 2.4)
        sill = c["sill"] + .1 * (1 - min(1, x / .45)) ** 2 + .12 * (1 - min(1, (L - x) / .5)) ** 2
        cab = max(0., min(1., (top - belt) / (max(p[1] for p in c["top"]) - curve(c["belt"], L / 2))))
        ro = hw * (.93 - (.93 - c["roof"]) * cab)                 # dévers des vitres
        side = [(hw * .9, sill), (hw * .975, sill + .05), (hw * .992, sill + .2), (hw, (sill + belt) / 2 + .05), (hw * .995, belt - .135), (hw * .975, belt - .03), (hw * .945, belt)]
        zr = belt + (top - belt) * .9
        up = [(hw * .925, belt + .008), (hw * .925 + (ro - hw * .925) * .5, belt + (zr - belt) * .5 + .012 * cab), (ro, zr), (ro * .93, zr + (top - zr) * .55), (ro * .6, top - .012), (ro * .3, top - .003), (0, top)]
        for ax in c["axles"]:                                     # passages de roue
            if abs(x - ax) < arch:
                za = R + math.sqrt(arch * arch - (x - ax) ** 2)
                side = [(y, max(z, min(za, belt - .12))) for y, z in side]
        return side + up

    S = [section(x) for x in xs]
    m = len(S[0])
    bed = c.get("bed")
    for i in range(len(xs) - 1):
        xa, xb = xs[i], xs[i + 1]
        xm = (xa + xb) / 2
        for j in range(m - 1):
            mat = "carpaint"
            if j in (7, 8) and c["glass"][0] < xm < c["glass"][1] and not any(abs(xm - p) < .045 for p in c["posts"]):
                mat = "carglass"
            if j >= 9 and (c["shield"][0] < xm < c["shield"][1] or c["back"][0] < xm < c["back"][1]):
                mat = "carglass"
            if j in (9,) and mat == "carglass":
                mat = "carpaint"
            if j == 0:
                mat = "rubber"
            if j == 4 and xm < .4:                                # optiques dans le galbe de l'aile
                mat = "headlight"
            if xm > L - .16 and (j == 4 or (j == 3 and kind != "car_sedan")):
                mat = "taillight"
            if bed and j >= 9 and bed[0] < xm < bed[1]:
                continue
            for s in (1, -1):
                q = [(s * S[i][j][0], xa - L / 2, S[i][j][1]), (s * S[i + 1][j][0], xb - L / 2, S[i + 1][j][1]),
                     (s * S[i + 1][j + 1][0], xb - L / 2, S[i + 1][j + 1][1]), (s * S[i][j + 1][0], xa - L / 2, S[i][j + 1][1])]
                b.face(q if s > 0 else q[::-1], mat, smooth=True)
    for i, e in ((0, 1), (-1, -1)):                               # faces avant et arrière
        y = xs[i] - L / 2
        P = S[i]
        for j in range(m - 1):
            lamp = "headlight" if e > 0 and j == 4 else "taillight" if e < 0 and (j == 4 or (j == 3 and kind != "car_sedan")) else "carpaint"
            for f0, f1, mt in ((-1, -.62, lamp), (-.62, .62, "carpaint"), (.62, 1, lamp)):
                q = [(f0 * P[j][0], y, P[j][1]), (f1 * P[j][0], y, P[j][1]), (f1 * P[j + 1][0], y, P[j + 1][1]), (f0 * P[j + 1][0], y, P[j + 1][1])]
                b.face(q if e > 0 else q[::-1], mt, smooth=False)
    b.box(ID, -W * .86, W * .86, -L / 2 + .25, L / 2 - .25, c["sill"] - .03, c["sill"] + .12, "rubber")
    for ax in c["axles"]:
        for s in (-1, 1):
            b.box(ID, *sorted((s * W * .55, s * (W - .02))), ax - L / 2 - arch - .01, ax - L / 2 + arch + .01, c["sill"], R + arch + .02, "rubber") if lite else None
            if not lite:                                          # fond noir du passage de roue
                n = 18
                for k in range(n):
                    a, e = math.pi * k / n, math.pi * (k + 1) / n
                    p = lambda t, u: (s * u, ax - L / 2 + (arch - .004) * math.cos(t), R + (arch - .004) * math.sin(t))
                    b.face([p(a, W - .03), p(e, W - .03), p(e, W * .55), p(a, W * .55)], "rubber")
                b.box(ID, *sorted((s * W * .5, s * W * .55)), ax - L / 2 - arch, ax - L / 2 + arch, .2, R + arch, "rubber")
            wheel(b, s * (W - .035), ax - L / 2, R, s, lite)
    if bed:
        y0, y1 = bed[0] - L / 2, bed[1] - L / 2
        zt = curve(c["belt"], bed[1])
        b.box(ID, -W * .84, W * .84, y0, y1, .72, .75, "rubber")
        for s in (-1, 1):
            b.box(ID, *sorted((s * W * .84, s * W * .93)), y0, y1, .75, zt + .02, "carpaint")
        b.box(ID, -W * .9, W * .9, y0 - .05, y0, .75, zt + .02, "carpaint")
        b.box(ID, -W * .9, W * .9, y1 - .02, y1 + .06, .75, zt + .02, "carpaint")
    # -- détails : calandre, phares, feux, plaques, rétroviseurs, poignées, vitrage teinté des joints
    yf, yr = -L / 2, L / 2
    zf, hwf = S[0][5][1], S[0][3][0]
    b.box(ID, -hwf * .6, hwf * .6, yf - .012, yf + .02, zf - .135, zf - .02, "rubber")
    for k in range(4):
        z = zf - .122 + .029 * k
        b.box(ID, -hwf * .58, hwf * .58, yf - .02, yf - .01, z, z + .007, "alloy")
    b.box(ID, -hwf * .78, hwf * .78, yf - .012, yf + .05, c["sill"] + .12, c["sill"] + .2, "rubber")
    b.box(ID, -.17, .17, yf - .04, yf - .028, zf - .3, zf - .215, "glossc", "#e9e6dc")
    for s in (-1, 1):
        zm = curve(c["belt"], c["shield"][0] + .35) + .06
        ym = c["shield"][0] + .42 - L / 2
        b.box(ID, *sorted((s * (W * .93), s * (W + .05))), ym + .02, ym + .06, zm - .02, zm + .02, "rubber")
        blob(b, (s * (W + .1), ym + .05, zm + .045), (.105, .075, .075), "carpaint")
        b.box(ID, *sorted((s * (W + .035), s * (W + .165))), ym + .085, ym + .09, zm, zm + .09, "alloy")
        for p in c["posts"][:2] or (2.2,):                        # poignées et joints de porte
            zb = curve(c["belt"], p) - .12
            b.box(ID, *sorted((s * W * .985, s * (W + .012))), p - .22 - L / 2, p - .06 - L / 2, zb, zb + .03, "carpaint")
            b.box(ID, *sorted((s * W * .97, s * (W + .0015))), p - .003 - L / 2, p + .003 - L / 2, c["sill"] + .12, zb + .1, "rubber")
        b.box(ID, *sorted((s * W * .97, s * (W + .0015))), c["axles"][0] + arch + .07 - L / 2, c["axles"][0] + arch + .076 - L / 2, c["sill"] + .12, curve(c["belt"], 1.4) - .03, "rubber")
    b.box(ID, -hwf * .85, hwf * .85, yr - .03, yr + .035, c["sill"] + .16, c["sill"] + .34, "rubber")
    zp = curve(c["belt"], L) - (.2 if kind == "car_sedan" else .3)
    b.box(ID, -.17, .17, yr, yr + .018, zp - .05, zp + .05, "glossc", "#e9e6dc")
    b.box(ID, -.15, .15, yr + .018, yr + .02, zp - .02, zp + .015, "glossc", "#23356b")
    if kind == "car_suv":
        b.box(ID, -W * .62, W * .62, 4.6 - L / 2, 4.66 - L / 2, 1.2, 1.46, "carglass")
        for s in (-1, 1):
            b.tube([(s * .62, y - L / 2, 1.69 + dz) for y, dz in ((1.95, 0), (2.1, .05), (3.8, .05), (3.95, 0))], .016, "alloy", n=6)
    if kind == "car_van":
        b.box(ID, -W * .62, W * .62, yr, yr + .004, 1.25, 1.72, "carglass")
    return b


def materiaux():
    """Matériaux des véhicules : peinture qui ne dépend que de la copie, vitrage mince, granit n'est pas ici."""
    if "carbody" in bpy.data.materials and "vitre" in bpy.data.materials:
        return
    n = N("carbody")                                  # vernis sur métallisé : paillettes, poussière du bas de caisse, intérieur sombre vu de l'envers
    c = n.inst("tint")
    p = n.pos()
    rnd = n.sep(n.inst("rnd"), 0)
    z = n.sep(p, 2)
    dirt = n.math("ADD", n.math("MULTIPLY", rnd, .8), .35)                       # chaque voiture est plus ou moins sale
    dust = n.math("MULTIPLY", n.math("MULTIPLY", n.ramp(z, .85, .16), n.ramp(n.noise(p, 2.2, 6, .7), .3, .75, .12, .8)), dirt)
    film = n.math("MULTIPLY", n.ramp(n.noise(n.scale(p, (1, 1, .12)), 2.4, 5, .7), .45, .8, 0, .5), n.math("MULTIPLY", dirt, n.ramp(z, .6, 1.5, 1., .3)))   # traînées de pluie
    paint = n.mix(n.math("MAXIMUM", dust, n.math("MULTIPLY", film, .35)), c, (.17, .15, .125))
    back = n.new("ShaderNodeNewGeometry").outputs["Backfacing"]
    paint = n.mix(back, paint, (.022, .022, .024))
    rough = n.mix(back, n.mix(dust, (.3,) * 3, (.85,) * 3), (.92,) * 3)
    flake = n.bump(n.noise(p, 900., 1, .5), .05, .0008)
    live = n.math("SUBTRACT", 1., back)
    n.out(paint, rough, flake, Metallic=n.math("MULTIPLY", live, .38), Coat_Weight=live, Coat_Roughness=n.math("ADD", .02, n.math("MULTIPLY", dust, .4)), Specular_IOR_Level=.55)

    def thin_glass(name, tint, gloss, ior=1.45):
        """Vitrage mince : transparent teinté, qui devient miroir en incidence rasante."""
        n = N(name)
        tr, gl, mx, fr = n.new("ShaderNodeBsdfTransparent"), n.new("ShaderNodeBsdfGlossy"), n.new("ShaderNodeMixShader"), n.new("ShaderNodeFresnel")
        n.set(tr.inputs["Color"], tint)
        n.set(gl.inputs["Color"], (.95, 1., 1.))
        gl.inputs["Roughness"].default_value = .02
        fr.inputs["IOR"].default_value = ior
        n.set(mx.inputs[0], n.math("MAXIMUM", fr.outputs[0], gloss))
        o = next(x for x in n.nt.nodes if x.type == "OUTPUT_MATERIAL")
        n.nt.links.new(tr.outputs[0], mx.inputs[1]); n.nt.links.new(gl.outputs[0], mx.inputs[2]); n.nt.links.new(mx.outputs[0], o.inputs["Surface"])
    n = N("reflecteur")                               # fond d'optique : chrome sombre, éteint (les voitures garées ont les feux éteints)
    n.out((.2, .21, .22), n.ramp(n.noise(n.pos(), 40, 3), .3, .7, .08, .25), Metallic=.9)
    n = N("feu_arriere")
    n.out((.1, .006, .006), .15, Coat_Weight=1., Coat_Roughness=.03)
    thin_glass("vitre", (.3, .38, .35), .07)
    thin_glass("vitrefume", (.045, .05, .05), .09)
    thin_glass("verre_phare", (.9, .92, .9), .05, 1.5)
    thin_glass("verre_feu", (1., .08, .06), .06, 1.5)
    thin_glass("verre_orange", (1., .38, .04), .06, 1.5)


def wheel_fine(b, x, y, r, side, style="alu", caliper="#8c1418"):
    """Roue détaillée : pneu à flanc et sculptures, jante à rayons (ou tôle et enjoliveur), disque et étrier derrière."""
    w = .62 * r
    k = w / .21
    P = lambda rr, a, u: (x + side * u, y + rr * math.cos(a), r + rr * math.sin(a))
    n = 44
    # pneu : (rayon / r, abscisse) du bord de jante extérieur vers l'intérieur
    prof = [(.665, .0), (.69, .014), (.725, .012), (.8, .021), (.93, .017), (.975, .003), (1., -.032), (1., -.068), (.991, -.074), (.991, -.088), (1., -.094), (1., -.112), (.991, -.118), (.991, -.132),
            (1., -.138), (1., -.168), (.975, -.19), (.93, -.21), (.78, -.216), (.68, -.2), (.64, -.18)]
    prof = [(a * r, u * k) for a, u in prof]
    for (r0, u0), (r1, u1) in zip(prof, prof[1:]):
        for i in range(n):
            a, e = TAU * i / n, TAU * (i + 1) / n
            q = [P(r0, a, u0), P(r0, e, u0), P(r1, e, u1), P(r1, a, u1)]
            b.face(q if side > 0 else q[::-1], "rubber", smooth=True)
    rr, rl = .625 * r, .66 * r                       # rayon de la jante : lèvre et fût
    for i in range(n):                                # lèvre de jante, fût intérieur
        a, e = TAU * i / n, TAU * (i + 1) / n
        for q in ([P(rl, a, .008 * k), P(rl, e, .008 * k), P(rr, e, -.004 * k), P(rr, a, -.004 * k)],
                  [P(rr, a, -.004 * k), P(rr, e, -.004 * k), P(rr, e, -.17 * k), P(rr, a, -.17 * k)]):
            b.face(q if side > 0 else q[::-1], "alloy", smooth=True)
    # disque de frein et étrier
    for i in range(n):
        a, e = TAU * i / n, TAU * (i + 1) / n
        q = [P(.56 * r, a, -.085 * k), P(.56 * r, e, -.085 * k), P(.3 * r, e, -.085 * k), P(.3 * r, a, -.085 * k)]
        b.face(q if side > 0 else q[::-1], "cast", smooth=True)
        q = [P(.56 * r, a, -.1 * k), P(.56 * r, e, -.1 * k), P(.56 * r, e, -.085 * k), P(.56 * r, a, -.085 * k)]
        b.face(q if side > 0 else q[::-1], "cast", smooth=True)
    a0 = 1.15                                          # étrier à l'arrière, en haut
    for i in range(8):
        a, e = a0 + .5 * i / 8, a0 + .5 * (i + 1) / 8
        q = [P(.61 * r, a, -.06 * k), P(.61 * r, e, -.06 * k), P(.47 * r, e, -.06 * k), P(.47 * r, a, -.06 * k)]
        b.face(q if side > 0 else q[::-1], "glossc", caliper)
        q = [P(.61 * r, a, -.115 * k), P(.61 * r, e, -.115 * k), P(.61 * r, e, -.06 * k), P(.61 * r, a, -.06 * k)]
        b.face(q if side > 0 else q[::-1], "glossc", caliper)
    if style == "tole":                                # roue en tôle peinte, enjoliveur
        for i in range(n):
            a, e = TAU * i / n, TAU * (i + 1) / n
            for r0, u0, r1, u1, mt, col in ((.625 * r, -.004 * k, .5 * r, -.022 * k, "glossc", "#2a2d31"), (.5 * r, -.022 * k, .4 * r, -.012 * k, "alloy", (1, 1, 1)),
                                            (.4 * r, -.012 * k, .12 * r, .004 * k, "alloy", (1, 1, 1))):
                q = [P(r0, a, u0), P(r0, e, u0), P(r1, e, u1), P(r1, a, u1)]
                b.face(q if side > 0 else q[::-1], mt, col, smooth=True)
        for i in range(10):                            # trous d'aération de l'enjoliveur
            a = TAU * i / 10 + .15
            b.face([P(.36 * r, a - .09, -.014 * k), P(.36 * r, a + .09, -.014 * k), P(.3 * r, a + .07, -.012 * k), P(.3 * r, a - .07, -.012 * k)][::side], "rubber")
        return
    m = 5 if r < .39 else 10
    wd = .075 if m == 10 else .14                      # largeur angulaire des rayons à la jante
    for i in range(m):
        a = TAU * i / m
        t = lambda rr, h, u: (P(rr, a - h, u), P(rr, a + h, u))
        steps = [(.13, wd * .55, -.045), (.3, wd * .6, -.032), (.45, wd * .8, -.018), (.6, wd, -.006)]
        for (r0, h0, u0), (r1, h1, u1) in zip(steps, steps[1:]):
            (A0, B0), (A1, B1) = t(r0 * r, h0, u0 * k), t(r1 * r, h1, u1 * k)
            q = [A0, A1, B1, B0]                           # face avant du rayon
            b.face(q if side > 0 else q[::-1], "alloy", smooth=False)
            for (S0, S1) in ((A0, A1), (B1, B0)):          # flancs
                T0 = (S0[0] - side * .02 * k, S0[1], S0[2]); T1 = (S1[0] - side * .02 * k, S1[1], S1[2])
                q = [S0, S1, T1, T0]
                b.face(q if (side > 0) == (S0 is A0) else q[::-1], "alloy")
    b.face([P(.17 * r, TAU * i / 20, -.04 * k) for i in range(20)][::side], "alloy")      # cache-moyeu
    for i in range(5):                                 # écrous
        a = TAU * i / 5
        b.tube([P(.13 * r, a, -.04 * k), P(.13 * r, a, -.052 * k)], .011, "alloy", n=6)


def slab(b, y0, z0, y1, z1, xc, w, t, mat, col=(1, 1, 1)):
    """Plaque de largeur w (selon x) et d'épaisseur t, du point (y0, z0) au point (y1, z1) dans le plan yz."""
    dy, dz = y1 - y0, z1 - z0
    h = math.hypot(dy, dz) or 1
    ny, nz = -dz / h * t / 2, dy / h * t / 2
    A = [(y0 + ny, z0 + nz), (y1 + ny, z1 + nz), (y1 - ny, z1 - nz), (y0 - ny, z0 - nz)]
    X0, X1 = xc - w / 2, xc + w / 2
    V = lambda xx, p: (xx, p[0], p[1])
    for i in range(4):
        p, q = A[i], A[(i + 1) % 4]
        b.face([V(X0, p), V(X1, p), V(X1, q), V(X0, q)], mat, col)
    b.face([V(X0, A[0]), V(X0, A[3]), V(X0, A[2]), V(X0, A[1])], mat, col)
    b.face([V(X1, A[0]), V(X1, A[1]), V(X1, A[2]), V(X1, A[3])], mat, col)


def interp(xs, ys, v):
    return float(np.interp(v, xs, ys))


def car_fine(kind):
    from signs import write
    c = CARS[kind]
    b = MeshBuf()
    L, W, R = c["L"], c["W"] / 2, c["wheel"]
    Y = lambda x: x - L / 2
    arch = R + .05
    tf, tr_ = c.get("taper", (.1, .075))
    sill0 = c["sill"]
    memo = {}
    taxi = c.get("taxi", False)
    sup = max(p[1] for p in c["top"])

    def section(x):
        x = round(x, 4)
        if x in memo:
            return memo[x]
        top, belt = curve(c["top"], x), curve(c["belt"], x)
        top = max(top, belt + .012)
        f, g = min(1., x / .5), min(1., (L - x) / .45)
        hw = W * (1 - tf * (1 - f) ** 2.2) * (1 - tr_ * (1 - g) ** 2.2)
        sill = sill0 + .1 * (1 - min(1, x / .4)) ** 2 + .1 * (1 - min(1, (L - x) / .45)) ** 2
        cab = max(0., min(1., (top - belt) / (sup - curve(c["belt"], L / 2))))
        ro = hw * (.93 - (.93 - c["roof"]) * cab)                 # dévers des vitres
        side = [(hw * w_, sill + (belt - sill) * f_) for f_, w_ in zip((0, .07, .3, .58, .79, .955, 1.), (.9, .975, .992, 1., .995, .975, .945))]
        zr = belt + (top - belt) * .9
        up = [(hw * .925, belt + .008), (hw * .925 + (ro - hw * .925) * .5, belt + (zr - belt) * .5 + .012 * cab), (ro, zr), (ro * .93, zr + (top - zr) * .55), (ro * .6, top - .012), (ro * .3, top - .003), (0, top)]
        for ax in c["axles"]:                                     # passages de roue
            if abs(x - ax) < arch:
                za = R + math.sqrt(arch * arch - (x - ax) ** 2)
                side = [(y, max(z, min(za, belt - .12))) for y, z in side]
        memo[x] = side + up
        return memo[x]

    def side_y(x, z):
        S = section(x)[:7]
        return interp([p[1] for p in S], [p[0] for p in S], z)

    def up_z(x, y):
        U = section(x)[7:][::-1]
        return interp([p[0] for p in U], [p[1] for p in U], abs(y))

    belt = lambda x: curve(c["belt"], x)
    glass_ok = lambda xm: c["glass"][0] < xm < c["glass"][1]
    nx = 130
    xs = sorted({round(L * k / nx, 4) for k in range(nx + 1)} | {c["shield"][0], c["shield"][1], c["glass"][0], c["glass"][1], *c.get("bed", ()), *(p + s * .045 for p in c["posts"] for s in (-1, 1))})
    S = [section(x) for x in xs]
    m = len(S[0])
    bed = c.get("bed")
    for i in range(len(xs) - 1):
        xa, xb = xs[i], xs[i + 1]
        xm = (xa + xb) / 2
        pil = any(abs(xm - p) < .045 for p in c["posts"])
        rear = c["fume"] and xm > (c["posts"][0] if c["posts"] else 2.6)
        for j in range(m - 1):
            mat = "carbody"
            if j in (7, 8) and glass_ok(xm) and not pil:
                mat = "vitrefume" if rear else "vitre"
            if j >= 10 and (c["shield"][0] < xm < c["shield"][1] or c["back"][0] < xm < c["back"][1]):
                mat = "vitrefume" if (rear and xm > c["back"][0]) else "vitre"
            if j in (7, 8) and glass_ok(xm) and pil:
                mat = "rubber"                                  # montants noircis
            if j == 6 and glass_ok(xm):
                mat = "rubber"                                  # jonc de bas de vitre
            if j <= 1 and (xm < .55 or xm > L - .5):
                mat = "rubber"                                  # bas de pare-chocs en plastique noir
            if j == 0:
                mat = "rubber"
            if bed and j >= 9 and bed[0] < xm < bed[1]:
                continue
            for s in (1, -1):
                q = [(s * S[i][j][0], Y(xa), S[i][j][1]), (s * S[i + 1][j][0], Y(xb), S[i + 1][j][1]),
                     (s * S[i + 1][j + 1][0], Y(xb), S[i + 1][j + 1][1]), (s * S[i][j + 1][0], Y(xa), S[i][j + 1][1])]
                b.face(q if s > 0 else q[::-1], mat, smooth=j != 6)
    for i, e in ((0, 1), (-1, -1)):                               # faces avant et arrière
        y = Y(xs[i])
        P = S[i]
        for j in range(m - 1):
            q = [(-P[j][0], y, P[j][1]), (P[j][0], y, P[j][1]), (P[j + 1][0], y, P[j + 1][1]), (-P[j + 1][0], y, P[j + 1][1])]
            b.face(q if e > 0 else q[::-1], "rubber" if j <= 1 else "carbody")

    # ---------------------------------------------------------------- bandes collées sur la caisse
    def sline(s, x0, x1, z0, z1, mat, col=(1, 1, 1), off=.0025, nx_=4, nz=1):
        """Bande plaquée sur le flanc, de x0 à x1 et de z0 à z1 (z peut être une fonction de x)."""
        X = [x0 + (x1 - x0) * i / nx_ for i in range(nx_ + 1)]
        Q = [[(s * (side_y(x, (z0(x) if callable(z0) else z0) + ((z1(x) if callable(z1) else z1) - (z0(x) if callable(z0) else z0)) * j / nz) + s * off), Y(x),
               (z0(x) if callable(z0) else z0) + ((z1(x) if callable(z1) else z1) - (z0(x) if callable(z0) else z0)) * j / nz) for x in X] for j in range(nz + 1)]
        for j in range(nz):
            for i in range(nx_):
                q = [Q[j][i], Q[j][i + 1], Q[j + 1][i + 1], Q[j + 1][i]]
                b.face(q if s > 0 else q[::-1], mat, col)

    def stube(s, pts, r, mat="rubber", col=(1, 1, 1), off=.002):
        b.tube([(s * (side_y(x, z) + off), Y(x), z) for x, z in pts], r, mat, col, n=3)

    def utube(pts, r, mat="rubber", col=(1, 1, 1), off=.002):
        b.tube([(y, Y(x), up_z(x, y) + off) for x, y in pts], r, mat, col, n=3)

    d0, d1, d2 = c["doors"]
    zb = sill0 + .17
    for s in (1, -1):
        for xl in (d0, d1, d2):                                    # joints de portes
            if xl:
                stube(s, [(xl, zb), (xl - .01, belt(xl) * .5 + zb * .5), (xl, belt(xl) - .03)], .0032)
        for xa, xe in ((d0, d1), (d1, d2)):
            if xe:
                stube(s, [(xa, zb), ((xa + xe) / 2, zb - .004), (xe, zb)], .0032)
        if d2 is None:
            stube(s, [(d1, zb), (d1 + 1.4, zb), ], .0032)
        # poignées
        for xa, xe in ((d0, d1), (d1, d2)):
            if xe:
                zh = belt(xe) - .1
                sline(s, xe - .26, xe - .08, zh, zh + .028, "alloy" if kind in ("car_van", "car_pickup", "car_taxi") else "carbody", off=.012, nx_=2)
                sline(s, xe - .275, xe - .065, zh - .02, zh + .048, "rubber", off=.003, nx_=2)
        # jupes basses, bavolets d'aile
        sline(s, c["axles"][0] + arch + .03, c["axles"][1] - arch - .03, sill0 + .05, sill0 + .17, "rubber", off=.004, nx_=8)
        # liseré de la ceinture de caisse
        if kind != "car_van":
            sline(s, .25, L - .3, lambda x: belt(x) - .075, lambda x: belt(x) - .06, "alloy" if kind == "car_taxi" else "rubber", off=.001, nx_=24)
        # passages de roue : bavolet noir qui suit le bord réel de la tôle (rangée 2 du profil)
        for ax in c["axles"]:
            n = 24
            xk = [ax + math.cos(math.pi * (.02 + .96 * k / n)) * arch * .998 for k in range(n + 1)]
            zc = [section(x)[2][1] for x in xk]
            pts_o = [(s * (section(x)[2][0] + .004), Y(x), z) for x, z in zip(xk, zc)]
            pts_i = [(s * (side_y(x, z + .05) + .004), Y(x), z + .05) for x, z in zip(xk, zc)]
            for k in range(n):
                q = [pts_o[k], pts_o[k + 1], pts_i[k + 1], pts_i[k]]
                b.face(q if s < 0 else q[::-1], "rubber")
        # fond du passage de roue
        for ax in c["axles"]:
            n = 18
            for k in range(n):
                a, e = math.pi * k / n, math.pi * (k + 1) / n
                p = lambda t, u: (s * u, Y(ax) + (arch - .006) * math.cos(t), R + (arch - .006) * math.sin(t))
                q = [p(a, W - .03), p(e, W - .03), p(e, W * .55), p(a, W * .55)]
                b.face(q, "rubber")
            b.box(ID, *sorted((s * W * .5, s * W * .55)), Y(ax) - arch, Y(ax) + arch, .2, R + arch, "rubber")
            wheel_fine(b, s * (W - .035), Y(ax), R, s, c["roue"], "#8c1418" if c["roue"] == "alu" else "#3a3d40")
    b.box(ID, -W * .86, W * .86, Y(.25), Y(L - .25), sill0 - .03, sill0 + .12, "rubber")
    fz = sill0 + .12

    # ---------------------------------------------------------------- avant : calandre, pare-chocs, optiques
    yf, yr = Y(0), Y(L)
    zn = belt(0)
    hw0 = section(0)[3][0]
    bz = sill0 + .1
    b.box(ID, -hw0 * .72, hw0 * .72, yf - .012, yf + .01, bz + .05, bz + .19, "rubber")                       # prise d'air basse
    for k in range(4):
        z = bz + .07 + .03 * k
        b.box(ID, -hw0 * .7, hw0 * .7, yf - .016, yf - .008, z, z + .01, "cast")
    gz0, gz1 = bz + .26, zn - .045                                                                         # calandre haute
    if gz1 - gz0 > .05:
        b.box(ID, -hw0 * .44, hw0 * .44, yf - .02, yf + .01, gz0, gz1, "rubber")
        nb = 4 if kind in ("car_suv", "car_pickup") else 3
        for k in range(nb):
            z = gz0 + (gz1 - gz0) * (k + .5) / nb
            b.box(ID, -hw0 * .43, hw0 * .43, yf - .026, yf - .012, z - .008, z + .008, "alloy")
        b.box(ID, -hw0 * .45, hw0 * .45, yf - .024, yf - .01, gz1, gz1 + .012, "alloy")
        b.box(ID, -hw0 * .45, hw0 * .45, yf - .024, yf - .01, gz0 - .012, gz0, "alloy")
        b.box(ID, -.04, .04, yf - .034, yf - .026, (gz0 + gz1) / 2 - .02, (gz0 + gz1) / 2 + .02, "alloy")   # écusson
    # joint capot : tour du capot
    xh = c["shield"][0] - .01
    for s in (1, -1):
        utube([(.04, s * (section(.04)[7][0] * .93 - .04)), (xh * .5, s * section(xh * .5)[7][0] * .93), (xh, s * section(xh)[7][0] * .93)], .0035)
    utube([(xh, -section(xh)[7][0] * .93), (xh, section(xh)[7][0] * .93)], .0035)
    # optiques avant
    zl1 = zn - .015
    zl0 = zl1 - (.15 if kind != "car_compact" else .13)

    def lamp(front, s, z0, z1, wide, lens, inner, rim=(.04, .045, .06), wrap=.28):
        """Bloc optique enroulé sur l'angle : cadre noir, réflecteur, verre."""
        xo = lambda k: 0 if front else L
        zs = [z0 + (z1 - z0) * j / 3 for j in range(4)]

        def path(z, off, grow=0.):
            hw = side_y(xo(0), z)
            pts = []
            y_in = hw * (1 - wide) - grow
            for k in range(3):                                      # sur la face avant : de l'axe vers l'angle
                pts.append((y_in + (hw - y_in) * k / 3, xo(0) + (-off if front else off), z))
            for k in range(7):                                      # puis sur le flanc
                xx = (wrap * k / 6 + grow * .3) if front else (L - wrap * k / 6 - grow * .3)
                pts.append((side_y(xx, z) + off, xx, z))
            return pts
        for off, mat, col, grow, band in ((.003, "rubber", (1, 1, 1), .007, None), (.005, inner[0], inner[1], 0., 0), (.005, "rubber", (1, 1, 1), 0., 1), (.008, lens, (1, 1, 1), 0., None)):
            rows = [path(z, off, grow) for z in zs]
            for j in range(3):
                if band is not None and (j != 0 if band == 0 else j == 0):
                    continue
                for k in range(len(rows[0]) - 1):
                    q = [rows[j][k], rows[j][k + 1], rows[j + 1][k + 1], rows[j + 1][k]]
                    qq = [(s * p[0], Y(p[1]), p[2]) for p in q]
                    b.face(qq if (s > 0) == front else qq[::-1], mat, col)
    lamp(True, 1, zl0, zl1, .56, "verre_phare", ("reflecteur", (1, 1, 1)))
    lamp(True, -1, zl0, zl1, .56, "verre_phare", ("reflecteur", (1, 1, 1)))
    for s in (1, -1):                                                                                      # antibrouillards
        zf2 = bz + .08
        ring = [(s * (hw0 * .68 + .045 * math.cos(TAU * i / 14)), yf - .016, zf2 + .035 * math.sin(TAU * i / 14)) for i in range(14)]
        b.face(ring if s < 0 else ring[::-1], "alloy")
        ring = [(s * (hw0 * .68 + .032 * math.cos(TAU * i / 14)), yf - .02, zf2 + .024 * math.sin(TAU * i / 14)) for i in range(14)]
        b.face(ring if s < 0 else ring[::-1], "verre_phare")
    # ---------------------------------------------------------------- arrière
    hwr = section(L)[3][0]
    zr1 = belt(L) - (.08 if kind in ("car_sedan", "car_taxi") else .12)
    zr0 = zr1 - (.12 if kind != "car_van" else .4)
    if bed:
        zr0, zr1 = .95, 1.1
    lamp(False, 1, zr0, zr1, .24, "verre_feu", ("feu_arriere", (1, 1, 1)), wrap=.16)
    lamp(False, -1, zr0, zr1, .24, "verre_feu", ("feu_arriere", (1, 1, 1)), wrap=.16)
    b.box(ID, -hwr * .8, hwr * .8, yr - .004, yr + .012, sill0 + .1, sill0 + .17, "alloy") if kind in ("car_pickup", "car_van") else None
    zp = max(curve(c["belt"], L) - (.22 if kind == "car_sedan" else .3), sill0 + .36)
    if bed:
        zp = .66
        b.box(ID, -hwr * .9, hwr * .9, yr, yr + .06, sill0 + .1, sill0 + .24, "alloy")
    b.box(ID, -.2, .2, yr + .003, yr + .017, zp - .075, zp + .075, "glossc", "#cfd2d6")                        # cadre de plaque
    F = Frame((0, yr + .018, 0), (-1, 0))
    b.box(ID, -.19, .19, yr + .017, yr + .0185, zp - .065, zp + .065, "glossc", "#e7e5dc")                     # plaque de Louisiane
    b.box(ID, -.19, .19, yr + .0185, yr + .0192, zp + .035, zp + .065, "glossc", "#2a4a88")
    write(b, F, "LOUISIANA", "sans", 0, zp + .038, .02, -.0018, "#e9e6dc", fit=.2)
    write(b, F, f"{'KLT QDM XRV BNC'.split()[sum(map(ord, kind)) % 4]} {100 + sum(map(ord, kind)) * 7 % 800}", "black", 0, zp - .055, .07, -.0018, "#1a1d24", fit=.32)
    b.tube([(s_ * .5 * hwr, yr - .12, sill0 - .02) for s_ in (1,)] + [(.5 * hwr, yr + .06, sill0 + .0)], .034, "alloy", n=10)          # échappement
    # ---------------------------------------------------------------- rétroviseurs, essuie-glaces, antenne
    zs_ = c["shield"][0]
    for s in (1, -1):
        xm_ = zs_ + .34
        zm = belt(xm_) + .045
        ym = Y(xm_)
        yy = side_y(xm_, belt(xm_) - .05)
        b.tube([(s * (yy - .01), ym + .03, zm - .035), (s * (yy + .08), ym + .06, zm)], .012, "rubber", n=5)
        blob(b, (s * (yy + .17), ym + .08, zm + .045), (.1, .06, .065), "carbody" if kind != "car_van" else "rubber")
        b.face([(s * (yy + .17 + dx), ym + .0, zm + .045 + dz) for dx, dz in ((-.085, -.04), (.085, -.04), (.085, .04), (-.085, .04))][:: s], "alloy")
    ww = (up_z(zs_ + .12, .0))
    for ys_, ln in ((.06, .62), (-.66, .6)):                       # essuie-glaces à l'arrêt, sur le bas du pare-brise
        pts = [(zs_ + .1 + .045 * (k / 6), ys_ + ln * k / 6) for k in range(7)]
        b.tube([(y_, Y(x_), up_z(x_, y_) + .011) for x_, y_ in pts], .0075, "rubber", n=4)
        b.tube([(ys_ + (ln * .22 if ys_ > 0 else ln * .78), Y(zs_ + .03), up_z(zs_ + .03, ys_ + ln * .3) + .006), (ys_ + ln * .5, Y(zs_ + .11), up_z(zs_ + .11, ys_ + ln * .5) + .012)], .0045, "alloy", n=4)
    if c["antenne"] == "fouet":
        xa, ya = L - .62, W * .72
        b.tube([(ya, Y(xa), up_z(xa, ya) - .01 if False else belt(xa) + .01), (ya + .02, Y(xa) - .02, belt(xa) + .5), (ya + .035, Y(xa) - .1, belt(xa) + .78)], .004, "alloy", n=4) if kind == "car_sedan" else None
        x1 = c["back"][0] - .35
        b.tube([(0, Y(x1), curve(c["top"], x1) - .004), (0, Y(x1) + .03, curve(c["top"], x1) + .02)], .018, "rubber", n=8)
        b.tube([(0, Y(x1) + .03, curve(c["top"], x1) + .02), (.006, Y(x1) + .15, curve(c["top"], x1) + .42)], .0035, "alloy", n=4)
    elif c["antenne"] == "fin":
        x1 = c["back"][0] - .5
        blob(b, (0, Y(x1), curve(c["top"], x1) + .02), (.12, .04, .045), "rubber")
    if kind == "car_suv":
        zt = curve(c["top"], 2.2) + 0
        for s in (-1, 1):
            b.tube([(s * .62, Y(y_), curve(c["top"], y_) + .02 + dz) for y_, dz in ((1.95, 0), (2.1, .02), (3.8, .02), (3.95, 0))], .016, "alloy", n=6)
            for y_ in (2.1, 2.9, 3.8):
                b.box(ID, *sorted((s * .6, s * .64)), Y(y_) - .03, Y(y_) + .03, curve(c["top"], y_) - .0, curve(c["top"], y_) + .025, "rubber")
    if kind == "car_van":
        b.box(ID, -hwr * .8, hwr * .8, yr, yr + .004, 1.3, 1.78, "vitrefume")
        for s in (-1, 1):
            b.box(ID, *sorted((s * .9, s * .9 + s * .004)), Y(d1) + .05, Y(d1) + .06, .5, 1.2, "rubber")
    if taxi:                                                       # lumineux de toit
        xr = 2.6
        zt = curve(c["top"], xr)
        for z0, z1, mat, col in ((zt - .005, zt + .02, "rubber", (1, 1, 1)), (zt + .02, zt + .16, "lampglass", (1, 1, 1)), (zt + .16, zt + .18, "rubber", (1, 1, 1))):
            b.box(ID, -.34, .34, Y(xr) - .11, Y(xr) + .11, z0, z1, mat, col)
        Fr = Frame((0, Y(xr) - .111, 0), (1, 0))
        write(b, Fr, "TAXI", "black", 0, zt + .05, .08, -.001, "#171717", fit=.5)
        Fb = Frame((0, Y(xr) + .111, 0), (-1, 0))
        write(b, Fb, "TAXI", "black", 0, zt + .05, .08, -.001, "#171717", fit=.5)
        for s in (1, -1):                                          # damier jaune et noir sur les flancs : simple filet noir
            sline(s, d0 + .1, d2 - .06, belt(2.4) - .24, belt(2.4) - .2, "glossc", "#151515", off=.0015, nx_=6)
    # ---------------------------------------------------------------- habitacle
    cx = c["shield"][1]
    zf = fz
    cab_col = ("#1f2125", "#2b2723", "#3a3a3c", "#4a4136")[sum(map(ord, kind)) % 4]

    def seat(xc, yc, head=True, wd=.5):
        slab(b, Y(xc) - .22, zf + .13, Y(xc) + .22, zf + .15, yc, wd, .13, "clothc", cab_col)          # assise
        slab(b, Y(xc) + .25, zf + .22, Y(xc) + .35, zf + .72, yc, wd, .13, "clothc", cab_col)          # dossier incliné
        if head:
            slab(b, Y(xc) + .355, zf + .72, Y(xc) + .365, zf + .9, yc, .22, .09, "clothc", cab_col)       # appui-tête
            b.tube([(yc - .06, Y(xc) + .35, zf + .66), (yc - .06, Y(xc) + .35, zf + .74)], .007, "alloy", n=4)
            b.tube([(yc + .06, Y(xc) + .35, zf + .66), (yc + .06, Y(xc) + .35, zf + .74)], .007, "alloy", n=4)
    fs, rs = c["fs"], c["rs"]
    for yc in (-.4, .4):
        seat(fs, yc)
    if rs:
        for yc in (-.52, 0, .52):
            seat(rs, yc, head=yc != 0 or kind == "car_suv", wd=.5)
    xd = c["shield"][0] + .03                                       # planche de bord et volant
    zd = belt(xd) - .03
    b.box(ID, -hw0 * .88, hw0 * .88, Y(xd), Y(fs - .42), zd - .24, zd, "clothc", cab_col)
    b.box(ID, -hw0 * .88, hw0 * .88, Y(fs - .45), Y(fs - .28), fz, zd - .2, "clothc", cab_col)              # console et bas de planche
    xw, zw = fs - .6, zd - .02
    pts = [(.4 + .185 * math.cos(TAU * i / 24), Y(xw) - .185 * math.sin(TAU * i / 24) * .42, zw + .185 * math.sin(TAU * i / 24) * .91) for i in range(25)]
    b.tube(pts, .014, "rubber", n=6)                              # volant, côté conducteur (+x)
    b.tube([(.4, Y(xw), zw), (.4, Y(xw) + .2, zw - .12)], .02, "rubber", n=6)
    b.box(ID, -.05, .05, Y(c["shield"][1]) - .22, Y(c["shield"][1]) - .12, curve(c["top"], c["shield"][1] - .15) - .08, curve(c["top"], c["shield"][1] - .15) - .02, "rubber")   # rétroviseur intérieur
    return b


def car(kind, lite=False):
    return car_lite(kind, True) if lite else car_fine(kind)


def limb(V, T, pts, sides=16, sx=1.):
    """Volume arrondi le long d'une suite (x, y, z, rayon) ; sx aplatit la section dans le sens de x (tête et encolure étroites)."""
    P = np.array(pts, float)
    Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    C = []
    for k in range(1, len(P)):
        for t in np.linspace(0, 1, 6, endpoint=False):
            a, b_, c, d = Q[k - 1:k + 3]
            C.append(.5 * (2 * b_ + (c - a) * t + (2 * a - 5 * b_ + 4 * c - d) * t ** 2 + (3 * b_ - a - 3 * c + d) * t ** 3))
    C = np.array(C + [P[-1]])
    C[:, 3] = np.clip(C[:, 3], P[:, 3].min(), P[:, 3].max())
    d = np.gradient(C[:, :3], axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None] + 1e-9
    ref = np.where(np.abs(d[:, :1]) < .85, [[1., 0, 0]], [[0, 1., 0]])
    u = np.cross(d, ref); u /= np.linalg.norm(u, axis=1)[:, None]
    w = np.cross(d, u)
    a = np.linspace(0, TAU, sides, endpoint=False)
    rows = []
    for e, f in ((-.98, .05), (-.8, .6), (-.4, .92)):
        rows.append((C[0, :3] + d[0] * e * C[0, 3], u[0], w[0], C[0, 3] * f))
    rows += [(c[:3], x, y, c[3]) for c, x, y in zip(C, u, w)]
    for e, f in ((.4, .92), (.8, .6), (.98, .05)):
        rows.append((C[-1, :3] + d[-1] * e * C[-1, 3], u[-1], w[-1], C[-1, 3] * f))
    n0 = sum(map(len, V))
    V.append(np.concatenate([o + r * (np.cos(a)[:, None] * x + np.sin(a)[:, None] * y) * [sx, 1., 1.] for o, x, y, r in rows]))
    i, j = np.meshgrid(np.arange(len(rows) - 1), np.arange(sides), indexing="ij")
    p, q = i * sides + j, i * sides + (j + 1) % sides
    T.append(np.stack([p, q, q + sides, p + sides], -1).reshape(-1, 4) + n0)


# Repères de la mule (m ; module : l'avant vers -y, origine au sol sous le milieu du corps), partagés avec le harnais de la calèche et, en centimètres
# (y vers l'avant), avec le matériau M_Mule (unreal/scripts/mule.py).
COU = ((-.40, 1.25, .28), (-.58, 1.37, .23), (-.78, 1.50, .195), (-.97, 1.62, .163), (-1.08, 1.69, .14))     # axe de l'encolure : y, z, rayon (section aplatie : MULE_SX_COU)
MULE_SX_COU = .6
TETE_P, TETE_M = (-1.12, 1.78), (-1.55, 1.40)                                                              # nuque et bout du museau (y, z)
TETE_PROFIL = ((0., .07, .115), (.2, .082, .132), (.5, .058, .105), (.8, .042, .08), (.93, .036, .073), (1., .032, .07))   # fraction de l'axe, décalage vers la gorge, rayon
DOS = ((-.50, 1.47), (-.1, 1.43), (.35, 1.45), (.7, 1.5))                                                    # ligne du dos (y, z), pour le harnais


def _axe_tete():
    """(origine, axe unitaire, longueur, vers la gorge) de la tête dans le plan yz."""
    p, m = np.array(TETE_P), np.array(TETE_M)
    ln = float(np.linalg.norm(m - p))
    a = (m - p) / ln
    return p, a, ln, np.array([-a[1], a[0]])


def tete_pt(t, d=0.):
    """Point (y, z) de la tête : fraction t de l'axe nuque-museau, décalé de d vers la gorge."""
    p, a, ln, u = _axe_tete()
    q = p + a * ln * t + u * d
    return float(q[0]), float(q[1])


def _profil(t):
    f = np.array(TETE_PROFIL, float)
    return float(np.interp(t, f[:, 0], f[:, 1])), float(np.interp(t, f[:, 0], f[:, 2]))


def tete_anneau(t, a, grow=0.):
    """Point (x, y, z) de la section de la tête à la fraction t de l'axe : a = 0 sur le côté, pi / 2 au-dessus ; grow : écart à la surface (harnais)."""
    d, r = _profil(t)
    y, z = tete_pt(t, d)
    u = _axe_tete()[3]
    k = (r + grow) * math.sin(a)
    return ((r * (.68 if t < .8 else .95) + grow) * math.cos(a), y - u[0] * k, z - u[1] * k)


def oreille(s, base, haut, n=11, m=7):
    """Oreille de mule : coque mince creusée vers l'avant, n sections de m points sur chaque face. base : (x, y, z) ; haut : direction. Rend (sommets, faces)."""
    d = np.array(haut, float)
    d /= np.linalg.norm(d)
    lat = np.cross(d, [0., -1., 0.])
    lat /= np.linalg.norm(lat)
    av0 = np.cross(lat, d)
    k = s * .6                                                                                                    # la coque est tournée vers l'avant et l'extérieur
    lat, av = math.cos(k) * lat + math.sin(k) * av0, math.cos(k) * av0 - math.sin(k) * lat                                                                                       # normale côté ouverture (vers l'avant)
    L, ep = .28, .0035
    P = []
    for k, e in enumerate((-ep, ep)):
        for i in range(n):
            t = -.2 + 1.2 * i / (n - 1)                                                                            # démarre dans la tête
            c = np.array(base, float) + d * L * t + lat * (s * .03 * max(t, 0.) ** 2)                                    # pointe un peu écartée
            tp = max(t, 0.)
            hw = .046 * (.62 + .38 * math.sin(math.pi * min(tp * .85, 1.))) * math.sqrt(max(1e-4, 1 - tp ** 5))
            for j in range(m):
                u = 2 * j / (m - 1) - 1
                P.append(c + lat * hw * u - av * (.5 * hw * (1 - u * u)) + av * e)
    idx = lambda k, i, j: k * n * m + i * m + j
    F = []
    for k in (0, 1):
        for i in range(n - 1):
            for j in range(m - 1):
                q = [idx(k, i, j), idx(k, i, j + 1), idx(k, i + 1, j + 1), idx(k, i + 1, j)]
                F.append(q if k == 1 else q[::-1])
    for i in range(n - 1):
        for j in (0, m - 1):
            q = [idx(0, i, j), idx(0, i + 1, j), idx(1, i + 1, j), idx(1, i, j)]
            F.append(q if j else q[::-1])
    return np.array(P), F


def mule(coll, hat=True):
    """Mule attelée, au repos : volumes fondus par remaillage (corps, encolure, tête, pattes articulées, queue à crins), plus les oreilles, coques minces
    ajoutées sans remaillage. Renvoie un maillage (avant vers -y, sabots à z = 0)."""
    import bmesh
    V, T = [], []
    L = lambda *p, sx=1., sd=16: limb(V, T, p, sd, sx)
    # tronc : poitrine, ventre, reins, croupe ronde ; garrot (les extrémités d'une suite sont des calottes de la taille du rayon)
    L((0, -.40, 1.12, .35), (0, -.02, 1.10, .35), (0, .32, 1.16, .315), (0, .55, 1.2, .31), sx=.74)
    L((0, .5, 1.22, .28), (0, .6, 1.15, .24), sx=.86)                                                               # croupe
    L((0, -.40, 1.44, .06), (0, -.5, 1.46, .06), sx=.7)                                                            # garrot
    # pattes
    for s in (-1, 1):
        xf, xr = s * .115, s * .14
        L((xf, -.45, 1.18, .16), (xf, -.5, .98, .13), sx=.9)                                                          # épaule et bras
        L((xf, -.52, .92, .105), (xf, -.545, .72, .075), (xf, -.555, .55, .06), (xf, -.56, .47, .043), (xf, -.565, .3, .04), (xf, -.565, .19, .05),   # avant-bras, genou, canon, boulet
          (xf, -.585, .13, .043), (xf, -.598, .09, .054), (xf, -.605, .06, .062), (xf, -.608, .02, .064))                                       # paturon, sabot
        L((xr, .5, 1.2, .24), (xr, .57, .98, .19), (xr, .66, .8, .13), (xr, .73, .63, .08), (xr, .78, .53, .062),   # cuisse, jambe, jarret
          (xr, .73, .43, .045), (xr, .7, .29, .04), (xr, .68, .18, .05), (xr, .665, .125, .042), (xr, .652, .09, .054), (xr, .645, .06, .062), (xr, .642, .02, .064))   # canon, boulet, paturon, sabot
    # encolure
    L(*[(0, y, z, r) for y, z, r in COU], sx=MULE_SX_COU)
    # tête : crâne et joues, museau, mâchoire, yeux
    pr = [(tete_pt(t, d), r) for t, d, r in TETE_PROFIL]
    L(*[(0, p[0], p[1], r) for p, r in pr[:4]], sx=.68)
    L(*[(0, p[0], p[1], r) for p, r in pr[3:]], sx=.95)
    for s in (-1, 1):
        y, z = tete_pt(.3, .02)
        L((s * .062, y, z, .022), (s * .066, y - .01, z - .005, .02))
    for sg in (-1, 1):                                                                                          # joues : mâchoire large sous les oreilles
        y, z = tete_pt(.2, .13)
        L((sg * .03, y, z, .06), (sg * .034, y - .06, z - .02, .055), sd=14)
    y, z = tete_pt(.98, .1)
    L((0, y, z, .036), (0, y - .01, z - .004, .034), sx=1.)                                                      # lèvre inférieure
    # queue : tronçon nu puis touffe de crins
    L((0, .8, 1.38, .04), (0, .9, 1.28, .045), (0, .93, 1.1, .04), (0, .93, .9, .06), (0, .91, .7, .05), (0, .9, .54, .014))
    # crinière tondue de mule : crête basse sur le haut de l'encolure, qui s'arrête derrière les oreilles
    cr = []
    for k in range(len(COU) - 1):
        (y0, z0, r0), (y1, z1, r1) = COU[k], COU[k + 1]
        dy, dz = y1 - y0, z1 - z0
        h = math.hypot(dy, dz)
        cr.append((0, y0 + dz / h * r0 * .96, z0 - dy / h * r0 * .96 + .004, .034))
    L(*cr[:-1], (0, cr[-1][1], cr[-1][2], .03))
    me = bpy.data.meshes.new("mule_brut")
    me.from_pydata(np.concatenate(V).tolist(), [], np.concatenate(T).tolist())
    ob = bpy.data.objects.new("mule", me)
    coll.objects.link(ob)
    r = ob.modifiers.new("r", "REMESH")
    r.mode, r.voxel_size, r.use_smooth_shade = "VOXEL", .014, True
    s = ob.modifiers.new("s", "SMOOTH")
    s.factor, s.iterations = .5, 8
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    out = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob)
    bm = bmesh.new()
    bm.from_mesh(out)
    for v in bm.verts:
        if v.co.z < .003:                                                                                         # sabots à plat, posés sur le sol
            v.co.z = .003
    # oreilles : sur la nuque, de part et d'autre, un peu écartées
    yo, zo = tete_pt(.06, -.05)
    for sg in (-1, 1):
        P, F = oreille(sg, (sg * .045, yo, zo), (sg * .2, -.06, 1.))
        vv = [bm.verts.new(p) for p in P]
        for f in F:
            bm.faces.new([vv[i] for i in f])
    bm.to_mesh(out)
    bm.free()
    out.materials.clear()
    out.materials.append(bpy.data.materials["mulecoat"])
    out.shade_smooth()
    out.name = "mule"
    return out


def spoked(b, x, y, r, n, col):
    """Roue de calèche à rayons, dans le plan yz."""
    P = lambda rr, a, u: (x + u, y + rr * math.cos(a), r + rr * math.sin(a))
    m = 40
    for k in range(m):
        a, e = TAU * k / m, TAU * (k + 1) / m
        for r0, u0, r1, u1, mt in ((r, -.025, r, .025, "rubber"), (r, .025, r - .05, .025, "glossc"), (r - .05, .025, r - .05, -.025, "glossc"), (r - .05, -.025, r, -.025, "glossc")):
            b.face([P(r0, a, u0), P(r0, e, u0), P(r1, e, u1), P(r1, a, u1)], mt, col, smooth=True)
    for k in range(n):
        a = TAU * k / n
        b.tube([P(.06, a, 0), P(r - .04, a, 0)], .015, "glossc", col, n=6, r1=.011)
    b.tube([(x - .09, y, r), (x + .09, y, r)], .07, "glossc", col, n=12)


def dais(b, col, toit, trim):
    """Dais de toile : bombé en travers, creusé entre les arceaux, lambrequin festonné qui ondule, galon et franges fines."""
    rng, nx, ny, y0, y1, w = random.Random(12), 14, 28, -1.9, 2.25, .86
    arceaux = (-1.6, -.4, .8, 2.)

    def h(t, y):
        """Hauteur de la toile à t (-1 à 1 en travers), y."""
        creux = 0.
        for a, e in zip(arceaux, arceaux[1:]):
            if a < y < e:
                creux = math.sin(math.pi * (y - a) / (e - a)) ** 2
        libre = max(0., (arceaux[0] - y) / .3, (y - arceaux[-1]) / .25)                       # porte-à-faux : la toile retombe
        return 2.51 - .17 * t * t - .032 * creux * (1 - .4 * t * t) - .03 * min(1., libre) ** 2
    P = lambda i, j, dz=0.: (w * (-1 + 2 * i / nx), y0 + (y1 - y0) * j / ny, h(-1 + 2 * i / nx, y0 + (y1 - y0) * j / ny) + dz)
    for i in range(nx):
        for j in range(ny):
            c = shade(toit, .94 + .06 * ((i // 2) % 2))
            b.face([P(i, j), P(i + 1, j), P(i + 1, j + 1), P(i, j + 1)], "clothc", c, smooth=True)
            b.face([P(i, j + 1, -.012), P(i + 1, j + 1, -.012), P(i + 1, j, -.012), P(i, j, -.012)], "clothc", shade(toit, .7), smooth=True)
    for y in arceaux:                                                                          # arceaux de bois
        b.tube([(w * t * .97, y, h(t, y) - .035) for t in (-1, -.66, -.33, 0, .33, .66, 1)], .016, "clothc", "#6b4a2e", n=6, smooth=True)
    for s in (-1, 1):
        b.tube([(s * w * .98, y, h(1, y) - .03) for y in (y0 + (y1 - y0) * k / ny for k in range(ny + 1))], .014, "clothc", "#6b4a2e", n=6, smooth=True)
    bords = [(lambda t, s=s: (s * w, y0 + (y1 - y0) * t, h(1, y0 + (y1 - y0) * t)), (s, 0), 17) for s in (-1, 1)]
    bords += [(lambda t, y=y: (w * (-1 + 2 * t), y, h(-1 + 2 * t, y)), (0, d), 7) for y, d in ((y0, -1), (y1, 1))]
    for f, (ox, oy), m in bords:                                                               # m festons par bord, 8 pas par feston
        n, ph = m * 8, rng.uniform(0, 6)

        def bas(k):
            x, y, z = f(k / n)
            o = .008 + .014 * math.sin(k * .55 + ph) + .008 * math.sin(k * 1.7)                 # la toile flotte un peu
            return x + ox * (.004 + o), y + oy * (.004 + o), z - .085 - .05 * math.sin(math.pi * (k % 8) / 8 if k % 8 else 0) ** .7
        for k in range(n):
            x0, a0, z0 = f(k / n)
            x1, a1, z1 = f((k + 1) / n)
            A, B = bas(k), bas(k + 1)
            q = [A, B, (x1 + ox * .004, a1 + oy * .004, z1 + .004), (x0 + ox * .004, a0 + oy * .004, z0 + .004)]
            for face in (q, [(p[0] - ox * .003, p[1] - oy * .003, p[2]) for p in q[::-1]]):
                b.face(face, "clothc", col, smooth=True)
            G = [(p[0] + ox * .003, p[1] + oy * .003, p[2] + dz) for p, dz in ((A, 0), (B, 0), (B, .013), (A, .013))]
            b.face(G, "clothc", trim if trim != toit else shade(trim, .92))                    # galon
            for e in range(3):                                                                 # franges : brins d'un demi-centimètre
                t = (e + .5) / 3
                p, g = [A[i] + (B[i] - A[i]) * t for i in range(3)], .055 * rng.uniform(.85, 1.1)
                dx, dy = (B[0] - A[0]) * .11, (B[1] - A[1]) * .11
                j = rng.gauss(0, .004)
                b.face([(p[0] - dx + j, p[1] - dy + j, p[2] - g), (p[0] + dx + j, p[1] + dy + j, p[2] - g), (p[0] + dx, p[1] + dy, p[2]), (p[0] - dx, p[1] - dy, p[2])], "clothc", trim if e % 3 else shade(col, 1.15))


def carriage(col="#2f7a4a", trim="#f0eee6", caisse=None, toit=None, roue=None):
    """Calèche de promenade : quatre banquettes, dais à lambrequin festonné et franges. L'avant (attelage) vers -y.
    Livrée : col banquettes et lambrequin, trim filets et lisses, caisse, toit et roue (trim si absents)."""
    caisse, toit, roue = caisse or trim, toit or trim, roue or trim
    b = MeshBuf()
    for s in (-1, 1):
        spoked(b, s * .82, -1.25, .46, 12, roue)
        spoked(b, s * .86, 1.35, .6, 14, roue)
        b.box(ID, *sorted((s * .66, s * .7)), -1.75, 2.05, .78, 1.02, "glossc", caisse)
        for z in (.8, .985):                                                                                      # filets peints sur la caisse
            b.box(ID, *sorted((s * .7, s * .704)), -1.7, 2., z, z + .014, "glossc", trim)
        b.tube([(s * .55, -1.8, .8), (s * .42, -2.6, .95), (s * .34, -3.4, 1.03), (s * .31, -4.05, 1.07)], .028, "glossc", roue, n=8)       # brancards
        for y in (-1.6, -.4, .8, 2.):
            b.tube([(s * .7, y, .9), (s * .7, y, 2.32)], .016, "alloy", n=6)
    for y in (-1.25, 1.35):
        b.tube([(-.84, y, .46 if y < 0 else .6), (.84, y, .46 if y < 0 else .6)], .03, "iron", n=6)
    b.box(ID, -.7, .7, -1.8, 2.1, .74, .8, "glossc", caisse)
    for k, y in enumerate((-1.45, -.5, .45, 1.4)):                                                              # banquettes
        b.box(ID, -.64, .64, y, y + .42, 1.08, 1.2, "glossc", col)
        b.box(ID, -.64, .64, y + .02, y + .4, .8, 1.08, "glossc", caisse)
        n = 10
        for q in range(n):                                                                                      # dossiers en volute
            a, e = -.1 + 1.5 * q / n, -.1 + 1.5 * (q + 1) / n
            f = lambda t: (y + .42 + .16 * math.sin(t) ** 2, 1.18 + .5 * t / 1.4)
            (ya, za), (ye, ze) = f(a), f(e)
            b.face([(-.64, ya, za), (.64, ya, za), (.64, ye, ze), (-.64, ye, ze)], "glossc", col)
            b.face([(-.66, ye + .03, ze), (.66, ye + .03, ze), (.66, ya + .03, za), (-.66, ya + .03, za)], "glossc", caisse)
        for q in range(9):                                                                                      # capitonnage : bourrelets de l'assise et du dossier
            x = -.62 + 1.24 * (q + .5) / 9
            b.tube([(x, y + .02, 1.195), (x, y + .2, 1.215), (x, y + .4, 1.2), (x, y + .45, 1.3), (x, y + .54, 1.5), (x, y + .57, 1.64)], .062, "glossc", shade(col, .92 + .05 * (q % 2)), n=6, smooth=True)
        b.tube([(-.67, y + .585, 1.69), (.67, y + .585, 1.69)], .026, "glossc", trim, n=8, smooth=True)          # lisse du dossier
    # arrière : panneaux moulurés, caisse galbée, feux, triangle des véhicules lents, plaque, marchepieds et garde-boue
    for x0, x1, z0, z1 in ((-.66, .66, 1.14, 1.2), (-.66, .66, 1.58, 1.64), (-.66, -.6, 1.2, 1.58), (.6, .66, 1.2, 1.58), (-.03, .03, 1.2, 1.58)):
        b.box(ID, x0, x1, 2.0, 2.045, z0, z1, "glossc", trim)
    b.box(ID, -.6, .6, 1.98, 2.02, 1.2, 1.58, "glossc", col)
    b.box(ID, -.66, .66, 1.84, 2.04, .8, 1.14, "glossc", caisse)
    for z in (.86, 1.06):
        b.box(ID, -.62, .62, 2.04, 2.055, z, z + .018, "glossc", trim)
    b.face([(.17, 2.06, .885), (-.17, 2.06, .885), (0, 2.06, 1.13)], "glossc", "#b3201c")
    b.face([(.115, 2.064, .908), (-.115, 2.064, .908), (0, 2.064, 1.075)], "glossc", "#ff6a1a")
    b.box(ID, .26, .52, 2.05, 2.06, .9, 1.03, "glossc", "#e8e4d6")
    for s in (-1, 1):
        b.box(ID, s * .56 - .05, s * .56 + .05, 2.04, 2.13, 1.3, 1.47, "iron")                                  # lanternes de caisse
        b.box(ID, s * .56 - .038, s * .56 + .038, 2.12, 2.137, 1.32, 1.45, "glossc", "#c4231d")
        b.frustum(Frame((s * .56, 2.085, 1.47)), 0, 0, .06, .015, 0, .07, 8, "iron")
        for yc, r in ((-1.25, .52), (1.35, .66)):                                                               # garde-boue cintrés
            zc = .46 if yc < 0 else .6
            P = [(yc + r * math.cos(t), zc + r * math.sin(t)) for t in (math.radians(25 + 130 * k / 12) for k in range(13))]
            for (y0, z0), (y1, z1) in zip(P, P[1:]):
                x0, x1 = sorted((s * .72, s * .92))
                b.face([(x0, y0, z0), (x1, y0, z0), (x1, y1, z1), (x0, y1, z1)], "glossc", col, smooth=True)
                b.face([(x0, y1, z1 - .012), (x1, y1, z1 - .012), (x1, y0, z0 - .012), (x0, y0, z0 - .012)], "glossc", shade(col, .6), smooth=True)
        for y in (-.05, .72):
            b.box(ID, *sorted((s * .7, s * .92)), y - .13, y + .13, .47, .49, "iron")                           # marchepieds
            for e in (-.11, .11):
                b.tube([(s * .71, y + e, .8), (s * .8, y + e, .48)], .01, "iron", n=5)
    dais(b, col, toit, trim)
    # harnais et rênes : tout est calé sur le modèle de la mule (repères COU, TETE_*, DOS, voir plus haut)
    H = -3.55                                                                                                    # milieu de la mule
    cy_, cz_, cr_ = ((a + b) / 2 for a, b in zip(COU[0], COU[1]))                                                # collier : bas de l'encolure, plan perpendiculaire à son axe
    dy_, dz_ = COU[2][0] - COU[0][0], COU[2][1] - COU[0][1]
    hh_ = math.hypot(dy_, dz_)
    ny_, nz_ = dz_ / hh_, -dy_ / hh_                                                                             # vers le dessus de l'encolure (en arrière)
    rx_, ry_ = cr_ * MULE_SX_COU + .045, cr_ + .045

    def collier(a):
        return (rx_ * math.cos(a), H + cy_ + ry_ * math.sin(a) * ny_, cz_ + ry_ * math.sin(a) * nz_)
    b.tube([collier(TAU * k / 28) for k in range(29)], .046, "rubber", n=10, smooth=True)                       # collier rembourré
    b.tube([collier(TAU * k / 28 + .0) for k in range(29)], .016, "iron", n=6, r1=.016)                           # attelles de métal sur le collier
    for s in (-1, 1):                                                                                            # attelles : tiges le long des côtés du collier, anneau de trait
        b.tube([collier(math.pi / 2 - s * (math.pi / 2 - .35)), collier(math.pi / 2 - s * (math.pi / 2 - .05))], .02, "alloy", n=6)
    b.tube([(.1 * math.cos(TAU * k / 14), H + cy_ + ry_ * .98 * ny_ + .02, cz_ + ry_ * .98 * nz_ + .04 + .1 * math.sin(TAU * k / 14)) for k in range(15)], .011, "alloy", n=6)    # anneau des rênes sur les attelles
    zt_ = lambda y: float(np.interp(y, [p[0] for p in DOS], [p[1] for p in DOS])) + .028                          # dessus du dos
    gy = -.02
    b.tube([((.26 + .04) * math.cos(TAU * k / 24), H + gy + .03 * math.sin(TAU * k / 24), 1.10 + (.35 + .03) * math.sin(TAU * k / 24)) for k in range(25)], .028, "rubber", n=8, smooth=True)   # sangle
    b.tube([(0, H + y_, zt_(y_)) for y_ in (-.4, -.2, 0., .2, .4, .55)] + [(0, H + .8, 1.5), (0, H + .87, 1.42)], .016, "rubber", n=6, smooth=True)      # porte-brancards : sangle du dos et croupière
    b.box(ID, -.17, .17, H + gy - .16, H + gy + .12, zt_(gy) - .02, zt_(gy) + .025, "rubber")                    # sellette
    b.tube([(.09 * math.cos(TAU * k / 14), H + gy, zt_(gy) + .035 + .09 * math.sin(TAU * k / 14)) for k in range(15)], .011, "alloy", n=6)       # anneau de rênes de la sellette
    for s in (-1, 1):
        # traits : du collier aux brancards, le long du flanc
        a0 = math.pi / 2 - s * (math.pi / 2 - .2)
        p0 = collier(a0)
        b.tube([p0, (s * .27, H + cy_ + .1, p0[2] - .1), (s * .31, H + .2, 1.12), (s * .31, H + .4, 1.07)], .016, "rubber", n=6, smooth=True)
        b.tube([(s * .31, H + .4, 1.07), (s * .34, -2.8, 1.02)], .012, "rubber", n=6)
        b.tube([(s * .27, H + gy, 1.28), (s * .32, H + gy, 1.06)], .013, "rubber", n=6)                          # support de brancard sur la sangle
        # bride : joues, mors, anneau
        pts = []
        for t in (.1, .3, .55, .8, .93):
            x_, y_, z_ = tete_anneau(t, 0., .013)
            pts.append((s * x_, H + y_, z_))
        b.tube(pts, .0085, "rubber", n=6, smooth=True)
        x_, y_, z_ = tete_anneau(.94, 0., -.01)
        b.tube([(s * x_, H + y_, z_), (s * (x_ + .03), H + y_ - .01, z_ - .01)], .012, "alloy", n=6)
        bit = (s * (x_ + .035), H + y_ - .01, z_ - .01)
        b.tube([bit, (s * .2, H - 1.02, 1.56), (s * .16, H - .5, 1.64), (s * .09, H + gy, zt_(gy) + .12), (s * .14, -1.75, 1.45)], .008, "rubber", n=6, smooth=True)   # rênes
    for t, k0, k1, g, r_ in ((.18, 0, 16, .013, .009), (.78, 0, 20, .012, .011)):                               # frontal (demi-tour) et muserolle (tour complet)
        P = [tete_anneau(t, (math.pi if k1 == 16 else TAU) * k / k1 - (0 if k1 == 16 else 0), g) for k in range(k0, k1 + 1)]
        b.tube([(x_, H + y_, z_) for x_, y_, z_ in P], r_, "rubber", n=6, smooth=True)
    return b


def bicycle(col=None):
    """Vélo de ville ; couleur donnée par `tint` si col vaut None."""
    b = MeshBuf()
    mt, c = ("carpaint", (1, 1, 1)) if col is None else ("glossc", col)
    r = .335
    for y in (-.53, .52):
        P = lambda rr, a, u=0.: (u, y + rr * math.cos(a), r + rr * math.sin(a))
        b.tube([P(r - .018, TAU * k / 32) for k in range(33)], .019, "rubber", n=8, smooth=True)
        b.tube([P(r - .045, TAU * k / 32) for k in range(33)], .009, "alloy", n=6)
        for k in range(18):
            b.tube([P(.02, TAU * k / 18 + .3, .03 * (-1) ** k), P(r - .045, TAU * k / 18)], .0016, "alloy", n=3)
        b.tube([(-.05, y, r), (.05, y, r)], .02, "alloy", n=8)
        for k in range(8):                                                                                       # garde-boue
            a, e = .3 + 2.3 * k / 8, .3 + 2.3 * (k + 1) / 8
            b.face([P(r + .02, a, -.028), P(r + .02, a, .028), P(r + .02, e, .028), P(r + .02, e, -.028)], mt, c, smooth=True)
    t = lambda p, q, rr=.016: b.tube([p, q], rr, mt, c, n=8)
    crank, seat, head = (0, .06, .3), (0, .24, .82), (0, -.4, .84)
    t(crank, seat); t(crank, (0, -.42, .68), .022); t((0, .19, .66), (0, -.41, .78)); t((0, .52, r), (0, .2, .7), .01); t((0, .52, r), crank, .011)
    t((0, -.53, r), (0, -.38, .95), .014)
    b.tube([seat, (0, .28, .95)], .013, "alloy", n=8)
    b.box(ID, -.08, .08, .18, .42, .94, .99, "rubber")
    b.box(ID, -.03, .03, .08, .2, .95, .985, "rubber")
    b.tube([(-.3, -.2, 1.06), (-.22, -.36, 1.08), (0, -.4, 1.02), (.22, -.36, 1.08), (.3, -.2, 1.06)], .012, "alloy", n=6)
    for s in (-1, 1):
        b.tube([(s * .31, -.19, 1.06), (s * .29, -.27, 1.07)], .018, "rubber", n=8)
        b.tube([(s * .05, crank[1], crank[2]), (s * .06, crank[1] + s * .12, crank[2] - s * .1)], .009, "alloy", n=4)
        b.box(ID, *sorted((s * .06, s * .15)), crank[1] + s * .12 - .035, crank[1] + s * .12 + .035, crank[2] - s * .1 - .01, crank[2] - s * .1 + .01, "rubber")
    b.tube([(.05, .06 + .09 * math.cos(TAU * k / 18), .3 + .09 * math.sin(TAU * k / 18)) for k in range(19)], .005, "alloy")
    for x, z0, z1 in ((-.17, .78, .98),):                                                                         # panier
        for k in range(7):
            u = k / 6
            b.box(ID, -.17, .17, -.8, -.5, z0 + .2 * u, z0 + .2 * u + .006, "iron") if k in (0,) else None
            for y in (-.8, -.5):
                b.box(ID, -.17, .17, y - .003, y + .003, z0 + .2 * u, z0 + .2 * u + .006, "iron")
            for s in (-1, 1):
                b.box(ID, s * .17 - .003, s * .17 + .003, -.8, -.5, z0 + .2 * u, z0 + .2 * u + .006, "iron")
        for k in range(7):
            q = -.17 + .34 * k / 6
            for y in (-.8, -.5):
                b.box(ID, q - .003, q + .003, y - .003, y + .003, z0, z1, "iron")
    b.tube([(0, .1, .3), (.14, .16, .02)], .008, "alloy")
    return b


def bike_rack():
    b = MeshBuf()
    b.tube([(0, -.35, 0), (0, -.35, .72), (0, -.2, .85), (0, .2, .85), (0, .35, .72), (0, .35, 0)], .024, "alloy", n=10, smooth=True)
    return b


KINDS = {"bike": bicycle, "bike_rack": bike_rack, "caleche_verte": lambda: carriage("#2f6a45", "#e9dfc2", "#1c4030", "#e6dcc2", "#c9a24a"),                 # une livrée par cocher
         "caleche_rouge": lambda: carriage("#8c2226", "#d8b45a", "#17171a", "#e4d9c0", "#8c2226"),
         "caleche_bleue": lambda: carriage("#27508c", "#f0eee6"),
         "caleche_noire": lambda: carriage("#5a3a26", "#c9a24a", "#141416", "#1d1f22", "#141416")}


def modules_for(used, coll):
    """(fins, légers) pour les véhicules présents dans la scène."""
    fine, low = {}, {}
    materiaux()
    for k in CARS:
        if k in used:                                  # vraie voiture (autos.py) si ses fichiers sont là, sinon voiture calculée
            fine[k], low[k] = autos.modele(k, coll) or car(k).build(k, coll), car(k, True).build(k + "_leger", coll)
    for k, suite in autos.VARIANTES.items():
        for v, _ in suite:
            if v in used:
                fine[v], low[v] = autos.modele(v, coll), car(k, True).build(v + "_leger", coll)
    for k, f in KINDS.items():
        if k in used:
            fine[k] = f().build(k, coll)
    if "mule" in used:
        fine["mule"] = bpy.data.objects.new("mule", mule(coll))
        coll.objects.link(fine["mule"])
        ob = bpy.data.objects.new("mule_brute", fine["mule"].data.copy())
        coll.objects.link(ob)
        ob.modifiers.new("d", "DECIMATE").ratio = .04
        low["mule"] = bpy.data.objects.new("mule_leger", bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get())))
        bpy.data.objects.remove(ob)
        coll.objects.link(low["mule"])
    return fine, low
