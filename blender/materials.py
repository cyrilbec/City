"""Matériaux procéduraux. Les motifs sont en mètres, donc à la bonne échelle partout."""
import bpy


class N:
    def __init__(self, name):
        old = bpy.data.materials.get(name)
        if old:                        # une version photographiée remplace la version calculée
            bpy.data.materials.remove(old)
        self.m = bpy.data.materials.new(name)
        self.m.use_nodes = True
        self.nt = self.m.node_tree
        self.b = next(n for n in self.nt.nodes if n.type == "BSDF_PRINCIPLED")

    def new(self, t, **k):
        n = self.nt.nodes.new(t)
        for a, v in k.items():
            setattr(n, a, v)
        return n

    def set(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.nt.links.new(v, sock)
        elif isinstance(v, tuple) and len(v) == 3 and sock.type == "RGBA":
            sock.default_value = (*v, 1)
        else:
            sock.default_value = v

    def inst(self, name):
        """Couleur propre à chaque copie, que les copies soient séparées (rendu) ou fusionnées (vue interactive)."""
        a, b = (self.new("ShaderNodeAttribute", attribute_name=name, attribute_type=t).outputs["Vector"] for t in ("INSTANCER", "GEOMETRY"))
        v = self.new("ShaderNodeVectorMath", operation="ADD")
        self.set(v.inputs[0], a); self.set(v.inputs[1], b)
        return v.outputs[0]

    def attr(self, name, kind="GEOMETRY"):
        return self.new("ShaderNodeAttribute", attribute_name=name, attribute_type=kind).outputs["Color"]

    def uv(self):
        return self.new("ShaderNodeTexCoord").outputs["UV"]

    def pos(self):
        return self.new("ShaderNodeNewGeometry").outputs["Position"]

    def scale(self, v, s):
        n = self.new("ShaderNodeMapping")
        self.set(n.inputs["Vector"], v)
        n.inputs["Scale"].default_value = s
        return n.outputs[0]

    def noise(self, v, scale, detail=4, rough=.55, dist=0):
        n = self.new("ShaderNodeTexNoise")
        self.set(n.inputs["Vector"], v)
        for k, x in (("Scale", scale), ("Detail", detail), ("Roughness", rough), ("Distortion", dist)):
            n.inputs[k].default_value = x
        return n.outputs[0]

    def ramp(self, v, a, b, lo=0., hi=1.):
        n = self.new("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        if a > b:                      # smoothstep veut des bornes croissantes
            a, b, lo, hi = b, a, hi, lo
        for s, x in zip(n.inputs[:5], (v, a, b, lo, hi)):
            self.set(s, x)
        return n.outputs[0]

    def math(self, op, a, b=0., c=0.):
        n = self.new("ShaderNodeMath", operation=op)
        for s, x in zip(n.inputs, (a, b, c)):
            self.set(s, x)
        return n.outputs[0]

    def mix(self, f, a, b, blend="MIX"):
        n = self.new("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        self.set(n.inputs[0], f)
        self.set(n.inputs[6], a)
        self.set(n.inputs[7], b)
        return n.outputs[2]

    def mul(self, a, b):
        return self.mix(1., a, b, "MULTIPLY")

    def sep(self, v, i):
        n = self.new("ShaderNodeSeparateXYZ")
        self.set(n.inputs[0], v)
        return n.outputs[i]

    def bump(self, h, strength=.5, dist=.02):
        n = self.new("ShaderNodeBump")
        self.set(n.inputs["Height"], h)
        n.inputs["Strength"].default_value = strength
        n.inputs["Distance"].default_value = dist
        return n.outputs[0]

    def brick(self, v, c1, c2, mortar, w, h, gap, offset=.5):
        n = self.new("ShaderNodeTexBrick", offset=offset)
        for k, x in (("Vector", v), ("Color1", c1), ("Color2", c2), ("Mortar", mortar), ("Scale", 1.),
                     ("Mortar Size", gap), ("Mortar Smooth", .25), ("Bias", 0.), ("Brick Width", w), ("Row Height", h)):
            self.set(n.inputs[k], x)
        return n.outputs[0], n.outputs[1]

    def out(self, color=None, rough=None, normal=None, **kw):
        for k, v in (("Base Color", color), ("Roughness", rough), ("Normal", normal)):
            if v is not None:
                self.set(self.b.inputs[k], v)
        for k, v in kw.items():
            self.set(self.b.inputs[k.replace("_", " ")], v)


def weather(n, col, strength=1.0):
    """Patine commune aux murs : taches, coulures verticales, pied de mur sali."""
    p = n.pos()
    z = n.sep(p, 2)
    blot = n.noise(p, .45, 6, .65)
    col = n.mix(n.ramp(blot, .32, .7, 0, .55 * strength), col, n.mul(col, (.62, .57, .5)))
    streak = n.noise(n.scale(p, (2.6, 2.6, .12)), 1.6, 5, .7)
    col = n.mix(n.ramp(streak, .5, .74, 0, .62 * strength), col, n.mul(col, (.42, .38, .33)))
    foot = n.math("MULTIPLY", n.ramp(z, 1.9, .1), n.ramp(n.noise(p, 1.7, 5), .3, .65))
    return n.mix(n.math("MULTIPLY", foot, .8 * strength), col, (.075, .07, .055))


def painted_wood(n, tex=None):
    """Volets, portes, grilles : la teinte vient de chaque copie (`tint`) ; la peinture vieillit, le bois gris reparaît.
    `tex` (photo.Tex d'une peinture écaillée) : ses plaques mises à nu s'ajoutent aux plaques calculées, son bois et son relief remplacent ceux du calcul."""
    p = n.pos()
    obj = n.new("ShaderNodeTexCoord").outputs["Object"]
    rnd = n.sep(n.inst("rnd"), 0)
    r1 = n.math("FRACT", n.math("MULTIPLY", rnd, 17.31))
    r2 = n.math("FRACT", n.math("MULTIPLY", rnd, 41.77))
    base = n.inst("tint")
    hs = n.new("ShaderNodeHueSaturation")          # chaque volet repeint à sa façon : teinte, saturation et clarté varient un peu
    n.set(hs.inputs["Hue"], n.math("ADD", n.math("MULTIPLY", r1, .04), .48))
    n.set(hs.inputs["Saturation"], n.math("ADD", n.math("MULTIPLY", r2, .3), .85))
    n.set(hs.inputs["Value"], n.math("ADD", n.math("MULTIPLY", n.math("FRACT", n.math("MULTIPLY", rnd, 7.13)), .36), .84))
    n.set(hs.inputs["Color"], base)
    paint = hs.outputs["Color"]
    # farinage : le soleil blanchit la peinture par plaques, surtout en hauteur
    z = n.sep(p, 2)
    chalk = n.math("MULTIPLY", n.ramp(n.noise(n.scale(p, (1, 1, .6)), 1.7, 4), .35, .75, 0, 1.), n.math("ADD", n.math("MULTIPLY", r2, .6), .4))
    chalk = n.math("MULTIPLY", chalk, n.ramp(z, 0., 7., .35, 1.))
    paint = n.mix(n.math("MULTIPLY", chalk, .3), paint, n.mix(.5, paint, (.45, .45, .43)))
    # peinture écaillée : aux arêtes (nœud Bevel), au pied du volet et par plaques
    bv = n.new("ShaderNodeBevel", samples=6)
    bv.inputs["Radius"].default_value = .03
    gn = n.new("ShaderNodeNewGeometry").outputs["Normal"]
    dot = n.new("ShaderNodeVectorMath", operation="DOT_PRODUCT")
    n.nt.links.new(bv.outputs["Normal"], dot.inputs[0]); n.nt.links.new(gn, dot.inputs[1])
    edge = n.ramp(n.math("SUBTRACT", 1., dot.outputs["Value"]), .003, .05)
    foot = n.ramp(n.sep(obj, 2), .5, .02)
    age = n.math("ADD", n.math("MULTIPLY", n.math("FRACT", n.math("MULTIPLY", rnd, 23.9)), .6), .4)
    blot = n.noise(n.scale(p, (1, 1, .8)), 3.1, 5, .6)
    fine = n.noise(p, 38, 5, .65, .5)
    need = n.math("ADD", n.math("ADD", n.math("MULTIPLY", edge, .5), n.math("MULTIPLY", foot, .35)), n.math("MULTIPLY", blot, .4))
    peel = n.math("MULTIPLY", n.ramp(n.math("ADD", need, n.math("MULTIPLY", fine, .4)), .55, .72), age)
    wood = n.mix(n.ramp(n.noise(n.scale(obj, (45, 45, 3)), 7, 4, .6), .3, .7), (.15, .13, .105), (.3, .27, .225))
    nor = None
    if tex is not None:
        col = tex.color
        bare = n.ramp(n.math("SUBTRACT", n.sep(col, 0), n.sep(col, 2)), .04, .16)          # plaques mises à nu de la photo : orange sur peinture sombre
        peel = n.math("MULTIPLY", bare, n.math("MULTIPLY", age, age))      # seules les plaques nues de la photo écaillent (même règle dans Unreal)
        wood = n.mix(.7, wood, n.mul(col, (.9, .9, .9)))
        nor = tex.normal(.7)
    h = n.math("MULTIPLY", peel, -1.)
    bp = n.new("ShaderNodeBump")
    n.set(bp.inputs["Height"], n.math("ADD", h, n.math("MULTIPLY", n.noise(p, 22, 4), .08)))
    bp.inputs["Strength"].default_value = .5
    bp.inputs["Distance"].default_value = .005
    if nor is not None:
        n.set(bp.inputs["Normal"], nor)
    n.out(n.mix(peel, paint, wood), n.math("ADD", n.math("MULTIPLY", n.math("SUBTRACT", 1., peel), n.math("ADD", .48, n.math("MULTIPLY", chalk, .2))), n.math("MULTIPLY", peel, .88)), bp.outputs[0])


def toile(n, glow=0.):
    """Tableau de peintre : une toile à l'huile entièrement calculée.
    Le maillage porte dans `Col` : r = graine du tableau, g = largeur/hauteur. Chaque copie du module y ajoute son `rnd`.
    La graine choisit le sujet (bayou, rue créole, jazzman, abstraction) et ses couleurs ; la distorsion et les touches
    de pinceau (bruits étirés) donnent l'aspect peint."""
    from meshbuf import lin
    col = n.attr("Col")
    asp = n.math("MAXIMUM", n.sep(col, 1), .2)
    seed = n.math("FRACT", n.math("ADD", n.sep(col, 0), n.math("MULTIPLY", n.sep(n.inst("rnd"), 0), .7316)))
    rr = lambda k: n.math("FRACT", n.math("MULTIPLY", n.math("ADD", seed, .0137 * k), 31.7 + 23.9 * k + .31 * k * k))
    uv = n.uv()
    x0, y = n.math("MULTIPLY", n.sep(uv, 0), asp), n.sep(uv, 1)
    cmb = n.new("ShaderNodeCombineXYZ")
    n.set(cmb.inputs[0], x0); n.set(cmb.inputs[1], y)
    P = cmb.outputs[0]

    def vop(op, a, b=None):
        m = n.new("ShaderNodeVectorMath", operation=op)
        n.set(m.inputs[0], a)
        if b is not None:
            n.set(m.inputs[1], b)
        return m.outputs[0]

    def cnoise(vec, scale, detail=3, rough=.55, dist=0.):
        t = n.new("ShaderNodeTexNoise")
        n.set(t.inputs["Vector"], vec)
        for k, v in (("Scale", scale), ("Detail", detail), ("Roughness", rough), ("Distortion", dist)):
            t.inputs[k].default_value = v
        return t.outputs["Color"]

    def warp(vec, scale, amp):
        return vop("ADD", vec, vop("MULTIPLY", vop("SUBTRACT", cnoise(vec, scale, 2, .5), (.5, .5, .5)), (amp, amp, amp)))

    W = warp(P, 3.3, .05)                                   # le trait tremble : bords de formes jamais droits
    X, Y = n.sep(W, 0), n.sep(W, 1)

    def pal(f, hexes, smooth=False):
        r = n.new("ShaderNodeValToRGB")
        r.color_ramp.interpolation = "LINEAR" if smooth else "CONSTANT"
        k, el = len(hexes), r.color_ramp.elements
        el[0].position = 0.
        el[1].position = (k - 1) / k if not smooth else 1.
        for i in range(1, k - 1):
            el.new(i / k if not smooth else i / (k - 1))
        for e, h in zip(el, hexes):
            e.color = (*lin(h), 1)
        n.set(r.inputs[0], f)
        return r.outputs[0]

    ge = lambda a, b: n.math("GREATER_THAN", a, b)
    lt = lambda a, b: n.math("LESS_THAN", a, b)
    mul = lambda a, b: n.math("MULTIPLY", a, b)
    add = lambda a, b: n.math("ADD", a, b)
    sub = lambda a, b: n.math("SUBTRACT", a, b)
    ab = lambda a: n.math("ABSOLUTE", a)
    step = lambda a, lo, hi: n.ramp(a, lo, hi)
    both = lambda a, b: mul(a, b)
    fr = lambda a: n.math("FRACT", a)
    # touches de pinceau : bruits étirés dans le sens du geste
    hor = n.noise(n.scale(W, (3., 30., 1.)), 1., 4, .6)
    ver = n.noise(n.scale(W, (30., 3., 1.)), 1., 4, .6)
    blot = n.noise(n.scale(W, (22., 22., 1.)), 1., 5, .65)

    # --- 1. bayou : cyprès, mousse espagnole, eau lisse -----------------------------------------------------------
    pick = rr(1)
    sky = n.mix(step(Y, .38, 1.05), pal(pick, ["#f1dfae", "#efe6c8", "#f6c98c", "#e4d2b0", "#f2bfa0"]), pal(pick, ["#6f8fa8", "#a7b7a0", "#d98f62", "#8fa0b8", "#7c88a8"]))
    sky = n.mix(mul(hor, .35), sky, n.mul(sky, (1.25, 1.2, 1.1)))
    yh = add(.4, mul(rr(2), .08))
    tree_top = add(add(yh, .1), mul(n.noise(n.scale(W, (6., 0., 0.)), 1., 4, .6), .22))
    trees = n.mix(blot, (.04, .085, .03), (.14, .2, .07))
    isTree = both(ge(Y, yh), lt(Y, tree_top))
    refl = n.mix(step(n.noise(n.scale(W, (2., 40., 1.)), 1., 3, .5), .35, .65), pal(pick, ["#cfc09a", "#bfc4a8", "#d9a878", "#b7b9a8", "#d3a590"]), (.07, .1, .06))
    water = n.mix(step(sub(yh, Y), 0., .35), refl, (.02, .035, .03))
    water = n.mix(mul(step(n.noise(n.scale(W, (3., 70., 1.)), 1., 2, .5), .6, .75), .5), water, (.5, .58, .45))
    pads = both(lt(Y, sub(yh, .06)), step(n.noise(n.scale(W, (22., 70., 1.)), 1., 2, .5), .72, .76))
    water = n.mix(mul(pads, .8), water, (.14, .26, .06))
    img0 = n.mix(isTree, sky, trees)
    img0 = n.mix(lt(Y, yh), img0, water)
    ln = n.noise(n.scale(W, (18., 0., 0.)), 1., 3, .5)
    moss_len = add(.06, mul(ln, .34))
    moss = both(ge(Y, sub(1., moss_len)), step(n.noise(n.scale(W, (14., 24., 1.)), 1., 5, .7), .38, .55))
    img0 = n.mix(mul(moss, .6), img0, n.mix(blot, (.2, .26, .17), (.5, .56, .42)))
    for k in range(3):                                      # troncs de cyprès, évasés au pied
        xk = mul(add(.12, mul(rr(4 + k), .76)), asp)
        wk = mul(add(.022, mul(rr(7 + k), .02)), add(1., mul(sub(1., Y), .9)))
        lean = mul(sub(Y, .5), mul(sub(rr(10 + k), .5), .3))
        trunk = both(lt(ab(sub(sub(X, xk), lean)), wk), ge(Y, sub(yh, .1)))
        refl_t = both(lt(ab(sub(X, xk)), mul(wk, .9)), both(lt(Y, sub(yh, .1)), ge(Y, sub(yh, .45))))
        bark = n.mix(ver, (.03, .022, .016), (.13, .1, .08))
        img0 = n.mix(mul(refl_t, .55), img0, (.025, .03, .025))
        img0 = n.mix(trunk, img0, bark)
    bank = lt(Y, add(.06, mul(n.noise(n.scale(W, (5., 0., 0.)), 1., 3, .5), .08)))
    img0 = n.mix(bank, img0, n.mix(blot, (.01, .016, .01), (.05, .07, .04)))

    # --- 2. rue créole : façades de couleur, volets, balcons -----------------------------------------------------
    xs = add(mul(X, 4.6 / 1.), mul(rr(12), 1.))
    idx = n.math("FLOOR", xs)
    fx = fr(xs)
    hi = lambda k, a: fr(add(mul(rr(k), 7.), mul(idx, a)))      # tirage propre à chaque maison
    hgt = add(.38, mul(hi(13, .618034), .3))
    gable = ge(hi(14, .754878), .55)
    top = add(hgt, mul(gable, mul(.14, sub(1., ab(sub(mul(fx, 2.), 1.))))))
    wallc = pal(hi(15, .381966), ["#e0a15a", "#c8553d", "#e7d08a", "#6fa3a8", "#d98aa0", "#8fae6f", "#e6e0c8", "#5b7fb0", "#ecb54c"])
    ssky = n.mix(step(Y, .45, 1.05), pal(pick, ["#f3e0b4", "#f0e8cc", "#f7cf94", "#e4d6b6", "#f3c4a6"]), pal(pick, ["#5f9ccc", "#8fb8c8", "#e08c5a", "#7aa0cc", "#9a86b0"]))
    ssky = n.mix(mul(hor, .3), ssky, n.mul(ssky, (1.25, 1.2, 1.1)))
    wy = fr(mul(sub(Y, .1), 1. / .19))
    row = n.math("FLOOR", mul(sub(Y, .1), 1. / .19))
    floors = both(ge(Y, .26), lt(Y, sub(hgt, .05)))
    inwin = both(both(both(ge(fx, .22), lt(fx, .42)), both(ge(wy, .18), lt(wy, .78))), floors)
    inwin2 = both(both(both(ge(fx, .58), lt(fx, .78)), both(ge(wy, .18), lt(wy, .78))), floors)
    wins = n.math("MAXIMUM", inwin, inwin2)
    lit = ge(fr(add(mul(hi(16, .37), 1.), mul(row, .61))), .72)
    glass = n.mix(lit, (.018, .02, .03), (.9, .55, .16))
    shut = both(both(both(ge(wy, .18), lt(wy, .78)), floors), n.math("MAXIMUM", both(ge(fx, .12), lt(fx, .22)), both(ge(fx, .78), lt(fx, .88))))
    shutc = pal(hi(17, .5), ["#1d4a36", "#2a4a6a", "#5a1f1b", "#1d4a36", "#b08a35"], False)
    door = both(both(ge(fx, .4), lt(fx, .62)), lt(Y, .26))
    house = n.mix(door, wallc, n.mix(hi(18, .3), (.2, .09, .05), (.03, .1, .07)))
    house = n.mix(shut, house, shutc)
    house = n.mix(wins, house, glass)
    bal = both(both(ge(wy, .02), lt(wy, .075)), both(ge(row, 1.), lt(Y, sub(hgt, .06))))
    rail = both(both(ge(wy, .075), lt(wy, .17)), both(both(ge(row, 1.), lt(Y, sub(hgt, .06))), lt(fr(mul(fx, 9.)), .3)))
    house = n.mix(mul(n.math("MAXIMUM", bal, rail), .92), house, (.015, .015, .018))
    roofc = n.mix(blot, (.1, .035, .03), (.3, .1, .07))
    isroof = both(ge(Y, hgt), lt(Y, top))
    house = n.mix(mul(gable, isroof), house, roofc)
    cornice = both(ge(Y, sub(hgt, .018)), lt(Y, hgt))
    house = n.mix(mul(cornice, sub(1., gable)), house, n.mul(wallc, (1.4, 1.35, 1.3)))
    shadow = mul(ge(fx, .93), .4)
    house = n.mix(shadow, house, n.mul(house, (.55, .5, .55)))
    road = lt(Y, .1)
    street = n.mix(step(n.noise(n.scale(W, (40., 20., 1.)), 1., 3, .5), .45, .6), (.34, .24, .17), (.62, .5, .36))
    street = n.mix(mul(ge(fr(mul(X, 2.)), .9), step(Y, .04, .06)), street, (.12, .1, .08))
    img1 = n.mix(lt(Y, top), ssky, house)
    img1 = n.mix(road, img1, street)

    # --- 3. portrait de jazzman stylisé : taches de couleur -------------------------------------------------------
    cx = mul(add(.5, mul(sub(rr(19), .5), .16)), asp)
    bgc = pal(rr(20), ["#b3282e", "#1e4a7a", "#e0a030", "#2a6f6a", "#6a2a6e", "#d9622b"])
    bg2 = pal(rr(21), ["#f0b73a", "#e0603a", "#2c8fa8", "#8c2a56", "#e7d58a", "#1c2a5a"])
    bg = n.mix(step(n.noise(n.scale(W, (2.2, 1.6, 1.)), 1., 4, .6, .8), .3, .7), bgc, bg2)
    bg = n.mix(mul(ge(blot, .62), .35), bg, n.mul(bg, (1.5, 1.4, 1.2)))
    dx, dy = sub(X, cx), Y
    ell = lambda ex, ey, rx, ry: lt(add(mul(n.math("DIVIDE", sub(X, ex), rx), n.math("DIVIDE", sub(X, ex), rx)), mul(n.math("DIVIDE", sub(Y, ey), ry), n.math("DIVIDE", sub(Y, ey), ry))), 1.)
    skin = pal(rr(22), ["#6b4128", "#8a5a3a", "#b27a52", "#4a2c1c", "#d6a478"])
    suit = pal(rr(23), ["#1c2a4a", "#26262c", "#6a1f28", "#2e4a3a", "#d8d2c0", "#7a5a2a"])
    body = ell(cx, -.04, .36, .5)
    head = ell(cx, .58, .125, .165)
    hatb = ell(cx, .72, .21, .03)
    hatc = ell(cx, .78, .115, .08)
    shirt = both(both(lt(ab(sub(X, cx)), mul(sub(.4, Y), .22)), lt(Y, .4)), ge(Y, .22))
    img2 = bg
    img2 = n.mix(body, img2, suit)
    img2 = n.mix(shirt, img2, (.78, .74, .64))
    face = n.mix(step(sub(X, cx), -.09, .1), skin, n.mul(skin, (.5, .42, .4)))
    img2 = n.mix(head, img2, n.mix(mul(ge(blot, .6), .3), face, n.mul(face, (1.3, 1.2, 1.1))))
    hatcol = n.mix(rr(24), (.012, .012, .014), (.12, .07, .04))
    img2 = n.mix(n.math("MAXIMUM", hatb, hatc), img2, hatcol)
    ang = add(-.45, mul(rr(25), .8))                          # instrument : trompette ou saxophone, du bec vers le pavillon
    ca, sa = n.math("COSINE", ang), n.math("SINE", ang)
    ox, oy = sub(X, add(cx, .1)), sub(Y, .5)
    ux = add(mul(ox, ca), mul(oy, sa))
    vx = sub(mul(oy, ca), mul(ox, sa))
    horn = both(lt(ab(vx), add(.024, mul(n.math("MAXIMUM", sub(ux, .28), 0.), .26))), both(ge(ux, 0.), lt(ux, .4)))
    brass = n.mix(step(n.noise(n.scale(W, (1., 30., 1.)), 1., 2, .5), .4, .7), (.45, .27, .04), (1., .72, .22))
    img2 = n.mix(horn, img2, brass)
    img2 = n.mix(mul(ge(blot, .66), .35), img2, n.mul(img2, (1.35, 1.3, 1.2)))

    # --- 4. abstraction vive ----------------------------------------------------------------------------------------
    W3 = warp(W, 1.5, .5)
    f = n.noise(W3, 2.2, 6, .6, 1.4)
    abs_c = pal(n.ramp(f, .25, .75), ["#111a3a", "#1e4a8a", "#e8c53a", "#d8452c", "#f4ead0"], True)
    ap = mul(rr(26), 3.)
    c2 = pal(n.ramp(f, .25, .75), ["#1c0f2c", "#7a1f5a", "#e8604a", "#f6b83a", "#fdf0c0"], True)
    c3 = pal(n.ramp(f, .25, .75), ["#0f2a2a", "#1c6a5a", "#9ac83a", "#f0e050", "#e8602a"], True)
    img3 = n.mix(ge(ap, 1.), abs_c, c2)
    img3 = n.mix(ge(ap, 2.), img3, c3)
    ang3 = add(.3, mul(rr(31), 1.2))                        # variante : grandes bandes de couleur brossées
    q = add(mul(X, n.math("COSINE", ang3)), mul(Y, n.math("SINE", ang3)))
    q = add(mul(q, 4.5 + 0.), mul(sub(f, .5), 1.6))
    bands = pal(fr(add(mul(n.math("FLOOR", q), .618034), rr(32))), ["#e8c53a", "#d8452c", "#1e4a8a", "#f4ead0", "#111a3a", "#2a8a6a", "#e8602a", "#8a2a6e"])
    bands = n.mix(step(fr(q), .9, 1.), bands, (.02, .02, .03))
    img3 = n.mix(ge(rr(33), .5), img3, n.mul(bands, n.mix(blot, (.8, .8, .8), (1.1, 1.1, 1.1))))
    lines = step(ab(sub(fr(mul(f, 5.)), .5)), .47, .5)
    img3 = n.mix(mul(lines, .55), img3, (.015, .012, .018))
    sunx, suny, sunr = mul(add(.25, mul(rr(27), .5)), asp), add(.25, mul(rr(28), .5)), add(.07, mul(rr(29), .08))
    sun = lt(add(mul(sub(X, sunx), sub(X, sunx)), mul(sub(Y, suny), sub(Y, suny))), mul(sunr, sunr))
    img3 = n.mix(mul(sun, .9), img3, n.mul(pal(rr(30), ["#fff0b0", "#f4f0e0", "#ff8a5a", "#9ad8e0"]), n.mix(blot, (.75, .72, .7), (1., 1., 1.))))

    # --- choix du sujet, touches de pinceau, finition --------------------------------------------------------------
    t = rr(0)
    img = n.mix(ge(t, .27), img0, img1)
    img = n.mix(ge(t, .62), img, img2)
    img = n.mix(ge(t, .8), img, img3)
    img = n.mul(img, n.mix(add(mul(hor, .5), mul(ver, .4)), (.74, .74, .74), (1.2, 1.2, 1.16)))
    ed = n.math("MINIMUM", n.math("MINIMUM", n.sep(uv, 0), sub(1., n.sep(uv, 0))), n.math("MINIMUM", n.sep(uv, 1), sub(1., n.sep(uv, 1))))
    img = n.mul(img, n.mix(step(ed, 0., .09), (.7, .68, .66), (1., 1., 1.)))
    weave = n.noise(P, 260., 1, .5)
    n.out(img, .5, n.bump(add(mul(add(hor, ver), .5), mul(weave, .12)), .35, .004),
          Emission_Color=img, Emission_Strength=glow)


# ---------------------------------------------------------------- pièces derrière les vitres (« interior mapping »)
# Méthode (à transposer telle quelle dans Unreal, voir « Custom » ou graphe de matériau) : la vitre est un simple quadrilatère
# de largeur W et hauteur H, UV de 0 à 1. Derrière lui on suppose une boîte (murs, sol, plafond, 3 à 6 m de profondeur) dans le repère
# du module (x le long du mur, y vers l'intérieur, z vers le haut). Pour chaque pixel : point P sur la vitre, direction de vue d
# (de l'œil vers la vitre, en repère du module : Unreal fournit le vecteur de vue en espace tangent), intersection rayon/plans
# t = (plan - P) / d pour x, y, z, on garde le plus petit : face touchée, coordonnées (a, b) dans cette face, motif de la face.
# Un meuble est une seconde boîte (intersection rayon/boîte par la méthode des dalles) : il donne la parallaxe.
# Tous les hasards (couleur des murs, meuble, rideau, lampe) viennent d'une graine par copie (`rnd`), donc pas de texture.
MURS = ["#d8ccb0", "#c9b48c", "#a9bda4", "#97aabd", "#cf9b78", "#e8e2d4", "#b8707f", "#cfae5a", "#7f9792", "#dcc67e"]
BOUTEILLES = ["#2f5a35", "#7a3d14", "#b98a3a", "#8c1f24", "#d9c79a", "#23332c", "#5a3a1c"]
BOIS = ["#4a2c1a", "#6b4426", "#2e1c12", "#8a5a34", "#3b2a1c"]
TISSUS = ["#8c2f39", "#2f4a6a", "#5a6f4a", "#b08a4a", "#6a3a5a", "#9a9a8f", "#c9b79a", "#3b3b44"]
LIVRES = ["#7a1f24", "#1f3a5a", "#2f5a35", "#b98a3a", "#e6dfcf", "#4a2a5a", "#c96a3a", "#23332c", "#8c8c84", "#a83a4a"]
PRODUITS = ["#b3243c", "#d89a22", "#2b7a4b", "#3a4fa0", "#7a2f8f", "#e6dfcf", "#d4572c", "#1f8c96", "#e2c14a", "#c96a8f"]
RIDEAUX = ["#e0d6c0", "#7a2a30", "#2a3f63", "#4d6b48", "#b9944a", "#d8d4c8", "#8a4a2a", "#5a4a66"]
LAMPES = [(1., .62, .27), (1., .5, .18), (1., .72, .42), (1., .82, .58), (1., .44, .14)]   # lumière chaude, du jaune à l'orange
ECRANS = [(.32, .5, 1.), (.4, .62, 1.), (.55, .45, 1.), (.7, .8, 1.), (.3, .8, .9)]         # lueur d'une télévision
DAY_K, NIGHT_K = .6, 3.2      # éclairement des pièces : de jour (lumière entrant par la fenêtre), de nuit (une lampe)


def _pal(n, f, hexes):
    """Couleur tirée dans une liste, f dans [0, 1[."""
    from meshbuf import lin
    r = n.new("ShaderNodeValToRGB")
    r.color_ramp.interpolation = "CONSTANT"
    k, el = len(hexes), r.color_ramp.elements
    el[0].position = 0.
    el[1].position = (k - 1) / k
    for i in range(1, k - 1):
        el.new(i / k)
    for e, c in zip(el, hexes):
        e.color = (*lin(c), 1)
    n.set(r.inputs[0], f)
    return r.outputs[0]


def room(n, night, shop=False):
    """Pièce virtuelle derrière un quadrilatère UV (0..1). Col du maillage : r = largeur, g = hauteur, b = sol sous la vitre (m)
    (boutique : b = numéro de la couleur du mur, dixièmes). Rend l'éclairement émis par la pièce et de quoi composer les rideaux."""
    from types import SimpleNamespace as NS
    num = lambda x: isinstance(x, (int, float))
    two = lambda name, fn: (lambda a, b: fn(a, b) if num(a) and num(b) else n.math(name, a, b))
    add, sub, mul = two("ADD", lambda a, b: a + b), two("SUBTRACT", lambda a, b: a - b), two("MULTIPLY", lambda a, b: a * b)
    mn, mx = two("MINIMUM", min), two("MAXIMUM", max)
    lt, gt = two("LESS_THAN", lambda a, b: float(a < b)), two("GREATER_THAN", lambda a, b: float(a > b))
    div = lambda a, b: n.math("DIVIDE", a, b)
    ab, fr, fl = (lambda a: n.math("ABSOLUTE", a)), (lambda a: n.math("FRACT", a)), (lambda a: n.math("FLOOR", a))
    neg = lambda a: mul(a, -1.)
    inv = lambda a: sub(1., a)
    lerp = lambda f, a, b: add(mul(f, sub(b, a)), a)
    sq = lambda a: mul(a, a)
    eq = lambda x, k: mul(gt(x, k - .5), lt(x, k + .5))
    rect = lambda a, a0, a1, b, b0, b1: mul(mul(gt(a, a0), lt(a, a1)), mul(gt(b, b0), lt(b, b1)))
    pal = lambda f, hexes: _pal(n, f, hexes)
    cmix = lambda f, a, b: n.mix(f, a, b)
    sep = n.sep

    def cs(c, s):
        v = n.new("ShaderNodeVectorMath", operation="SCALE")
        n.set(v.inputs[0], c)
        n.set(v.inputs[3], s)
        return v.outputs[0]

    def hash2(a, b):
        return fr(mul(n.math("SINE", add(mul(a, 12.9898), mul(b, 78.233))), 43758.5453))

    # --- graine propre à la copie ; hors copies (monuments), elle vient de la position de l'objet
    rnd = sep(n.inst("rnd"), 0)
    loc = n.new("ShaderNodeObjectInfo").outputs["Location"]
    dp = n.new("ShaderNodeVectorMath", operation="DOT_PRODUCT")
    n.set(dp.inputs[0], loc)
    dp.inputs[1].default_value = (12.9898, 78.233, 37.719)
    seed = add(rnd, mul(lt(rnd, 1e-6), hash2(dp.outputs["Value"], 1.)))
    hs = {}

    def h(k):
        if k not in hs:
            hs[k] = fr(mul(add(seed, .0731 * (k + 1)), 17.31 + 29.73 * k + .37 * k * k))
        return hs[k]

    # --- la vitre : taille, sol, plafond, profondeur, murs latéraux
    U, V = sep(n.uv(), 0), sep(n.uv(), 1)
    col = n.attr("Col")
    cW, cH, cF = sep(col, 0), sep(col, 1), sep(col, 2)
    if shop:
        W, H, F, Lm, Rm = cW, cH, 0., 0., 0.
        zf, zc = 0., H
        Dp = add(3.4, mul(h(4), 2.6))
    else:
        d0 = mul(mul(gt(cW, .999), gt(cH, .999)), gt(cF, .999))           # maillage sans mesures : fenêtre moyenne
        W, H, F = lerp(d0, cW, 1.2), lerp(d0, cH, 2.), lerp(d0, cF, .9)
        Lm, Rm = add(.35, mul(h(1), 1.9)), add(.35, mul(h(2), 1.9))
        zf = neg(F)
        zc = mx(add(zf, add(2.65, mul(h(3), .85))), add(H, .25))
        Dp = add(3., mul(h(4), 2.2))
    xmin, xmax = neg(Lm), add(W, Rm)
    wl = sub(xmax, xmin)
    RH = sub(zc, zf)

    # --- rayon : de l'œil vers la pièce, en repère du module
    vt = n.new("ShaderNodeVectorTransform", vector_type="VECTOR", convert_from="WORLD", convert_to="OBJECT")
    n.nt.links.new(n.new("ShaderNodeNewGeometry").outputs["Incoming"], vt.inputs[0])
    vn = n.new("ShaderNodeVectorMath", operation="NORMALIZE")
    n.nt.links.new(vt.outputs[0], vn.inputs[0])
    dx, dy, dz = (neg(sep(vn.outputs[0], i)) for i in range(3))
    Px, Pz = mul(U, W), mul(V, H)

    def slab(dc, pc, lo, hi):
        s = gt(dc, 0.)
        return div(sub(lerp(s, lo, hi), pc), mul(mx(ab(dc), 1e-4), sub(mul(s, 2.), 1.)))
    tx, ty, tz = slab(dx, Px, xmin, xmax), slab(dy, 0., -.4, Dp), slab(dz, Pz, zf, zc)
    t = mn(mn(tx, ty), tz)
    isX = mul(lt(tx, ty), lt(tx, tz))
    isZ = mul(inv(isX), lt(tz, ty))
    isY = sub(sub(1., isX), isZ)
    flo = mul(isZ, lt(dz, 0.))
    ceil = mul(isZ, gt(dz, 0.))
    Hx, Hy, Hz = add(Px, mul(dx, t)), mul(dy, t), add(Pz, mul(dz, t))
    a0 = lerp(isX, sub(Hx, xmin), Hy)                           # position le long du mur (ou x au sol)
    b = lerp(isZ, sub(Hz, zf), Hy)                              # hauteur au-dessus du sol (ou profondeur au sol)
    wlen = lerp(isX, wl, Dp)

    # --- type de pièce, éclairage (nuit)
    if night:
        ruled = gt(fr(mul(rnd, 37.7)), .42)                      # règle de base : fenêtre allumée selon rnd ; monuments toujours allumés
        litm = mx(ruled, lt(rnd, 1e-6)) if not shop else 1.
        u = h(20)
        mtv = mul(gt(u, .7), lt(u, .84)) if not shop else 0.
        mdim = mul(gt(u, .84), lt(u, .93)) if not shop else 0.
        mwhite = gt(u, .94) if not shop else 0.
        warm = pal(h(21), LAMPES)
        lcol = cmix(mwhite, cmix(mtv, warm, pal(h(27), ECRANS)), (.85, .92, 1.))
        kk = sub(add(1., mul(mwhite, .15)), add(mul(mtv, .45), mul(mdim, .72)))
    # --- meuble : une boîte contre le mur du fond (boutique : comptoir)
    ft = fl(mul(h(40), 6.))
    dims = pal(div(add(ft, .5), 6.), [(1.1 / 4, 2.0 / 4, .6 / 4), (1.9 / 4, .85 / 4, .9 / 4), (1.5 / 4, .55 / 4, 2.0 / 4),
                                       (1.4 / 4, .95 / 4, .5 / 4), (0., 0., 0.), (1.3 / 4, 2.1 / 4, .35 / 4)])
    if shop:
        fw, fh, fd = add(1.8, mul(h(42), 1.2)), 1.0, .65
        by0 = mul(Dp, add(.3, mul(h(43), .2)))
        by1 = add(by0, fd)
        flat_ft = 6.                                             # comptoir
    else:
        fw, fh, fd = (mul(sep(dims, i), 4.) for i in range(3))
        by1 = sub(Dp, .05)
        by0 = sub(by1, fd)
        flat_ft = ft
    bxc = add(xmin, mul(wl, add(.2, mul(h(41), .6))))
    bx0, bx1 = mx(xmin, sub(bxc, mul(fw, .5))), mn(xmax, add(bxc, mul(fw, .5)))
    bz1 = add(zf, fh)
    # intersection rayon / boîte
    sdx, sdy, sdz = (mul(mx(ab(c), 1e-4), sub(mul(gt(c, 0.), 2.), 1.)) for c in (dx, dy, dz))
    q = lambda lo, pc, c: div(sub(lo, pc), c)
    a1, a2 = q(bx0, Px, sdx), q(bx1, Px, sdx)
    c1, c2 = q(by0, 0., sdy), q(by1, 0., sdy)
    e1, e2 = q(zf, Pz, sdz), q(bz1, Pz, sdz)
    nx_, ny_, nz_ = mn(a1, a2), mn(c1, c2), mn(e1, e2)
    tN = mx(mx(nx_, ny_), nz_)
    tF = mn(mn(mx(a1, a2), mx(c1, c2)), mx(e1, e2))
    hit = mul(mul(lt(tN, tF), gt(tN, 0.)), mul(lt(tN, t), gt(fh, .01)))
    bX = gt(nx_, sub(tN, 1e-5))
    bZ = mul(inv(bX), gt(nz_, sub(tN, 1e-5)))
    bY = sub(sub(1., bX), bZ)
    tH = lerp(hit, t, tN)
    # point d'impact final
    Fx, Fy, Fz = add(Px, mul(dx, tH)), mul(dy, tH), add(Pz, mul(dz, tH))

    # --- motifs : étagères garnies (livres, produits)
    def shelves(a, bb, b0, rh, hexes, wood):
        r = fl(div(sub(bb, b0), rh))
        y = mul(fr(div(sub(bb, b0), rh)), rh)
        ci = fl(mul(a, 11.))
        fx = fr(mul(a, 11.))
        item = mul(lt(y, add(.15, mul(hash2(add(ci, .5), r), .22))), mul(gt(fx, .08), lt(fx, .92)))
        g = hash2(ci, r)
        c = cmix(item, cs(wood, .45), hexes(g) if callable(hexes) else pal(g, hexes))
        return cmix(lt(y, .035), c, wood)

    wood = pal(h(44), BOIS)
    fabric = pal(h(45), TISSUS)
    # --- murs
    wallc = pal(fr(sep(col, 2)) if shop else h(30), MURS)       # boutique : b = genre + (numéro + .5) / 10, même couleur que les murs modélisés
    wallc = cmix(isX, wallc, cs(wallc, .8))
    lam = mul(gt(h(32), .45), lt(b, .9))
    wallc = cmix(lam, wallc, pal(h(31), ["#e8e2d4", "#4a2c1a", "#2f4a3a", "#3a3f55"]))
    wallc = cmix(mul(gt(b, sub(RH, .22)), 1.), wallc, cs(wallc, 1.18))
    pc = mul(wlen, add(.25, mul(h(33), .5)))
    wallm = add(isX, isY)
    wallm_ = wallm
    gold = (.45, .3, .1)
    if shop:
        kd = fl(sep(col, 2))                                     # genre de boutique, comme dans modules.interior
        book, bot = add(eq(kd, 6.), eq(kd, 8.)), add(eq(kd, 1.), eq(kd, 9.))
        goods = lambda g: cs(cmix(book, cmix(bot, pal(g, PRODUITS), pal(g, BOUTEILLES)), pal(g, LIVRES)), .6)
        # rayonnages sur les côtés, sur une partie plus ou moins large du fond ; galerie : tableaux alignés
        cover = mx(isX, lt(ab(sub(a0, mul(wlen, .5))), mul(wlen, add(.22, mul(h(60), .3)))))
        shelf_zone = mul(mul(gt(b, .3), lt(b, sub(RH, .25))), cover)
        wallc = cmix(mul(shelf_zone, inv(eq(kd, 2.))), wallc, shelves(a0, b, .3, .42, goods, wood))
        cell = fr(div(a0, 1.3))
        art = mul(rect(cell, .12, .88, b, 1.05, 2.0), eq(kd, 2.))
        wallc = cmix(mul(art, wallm_), wallc, cmix(rect(cell, .17, .83, b, 1.1, 1.95), (.4, .3, .1), cs(pal(hash2(fl(div(a0, 1.3)), 3.), ["#3a5a7a", "#7a4a2a", "#6a7a4a", "#a85a3a", "#2a3a4a", "#c9b47a"]), 1.)))
        wallc = cmix(lt(b, .3), wallc, cs(wood, .7))
    else:
        d5 = fl(mul(h(34), 6.))
        # tableau (types 0 et 5), porte (1), deux petits cadres (2), étagère de livres (3), miroir (4)
        paint = cmix(n.ramp(b, 1.3, 1.95), pal(h(35), ["#3a5a7a", "#7a4a2a", "#6a7a4a", "#a85a3a", "#2a3a4a", "#c9b47a"]), pal(h(36), ["#d9c9a0", "#2a3a4a", "#8a5a3a", "#9ab0a0"]))
        fr1 = rect(a0, sub(pc, .5), add(pc, .5), b, 1.25, 2.0)
        pm = rect(a0, sub(pc, .45), add(pc, .45), b, 1.3, 1.95)
        pic = cmix(pm, gold, paint)
        wallc = cmix(mul(isY, mul(fr1, add(eq(d5, 0.), eq(d5, 5.)))), wallc, pic)
        door = rect(a0, sub(pc, .45), add(pc, .45), b, 0., 2.05)
        wallc = cmix(mul(wallm, mul(door, eq(d5, 1.))), wallc, cmix(gt(h(37), .5), wood, (.7, .68, .62)))
        two_ = mx(rect(a0, sub(pc, .8), sub(pc, .3), b, 1.4, 1.9), rect(a0, add(pc, .3), add(pc, .8), b, 1.4, 1.9))
        wallc = cmix(mul(isY, mul(two_, eq(d5, 2.))), wallc, paint)
        bk = rect(a0, sub(pc, .7), add(pc, .7), b, .4, 2.2)
        wallc = cmix(mul(isY, mul(bk, eq(d5, 3.))), wallc, shelves(a0, b, .4, .42, LIVRES, wood))
        mir = rect(a0, sub(pc, .4), add(pc, .4), b, .9, 1.9)
        wallc = cmix(mul(isY, mul(mir, eq(d5, 4.))), wallc, cmix(n.ramp(b, .9, 1.9), (.3, .33, .36), (.55, .58, .6)))
        # côtés : porte ou tableau
        sd = fl(mul(h(38), 4.))
        ps = mul(Dp, add(.3, mul(h(39), .45)))
        wallc = cmix(mul(isX, mul(rect(a0, sub(ps, .45), add(ps, .45), b, 0., 2.05), eq(sd, 0.))), wallc, wood)
        wallc = cmix(mul(isX, mul(rect(a0, sub(ps, .4), add(ps, .4), b, 1.3, 1.9), eq(sd, 1.))), wallc, paint)
    # --- sol : parquet, tapis ; carrelage en boutique
    cb = n.new("ShaderNodeCombineXYZ")
    n.set(cb.inputs[0], Hy)
    n.set(cb.inputs[1], Hx)
    pl1, pl2 = cs(wood, 1.5), cs(wood, .8)
    plank, _ = n.brick(cb.outputs[0], pl1, pl2, (.01, .008, .006), 1.4, .14, .01)
    if shop:
        chk = n.math("MODULO", add(fl(div(Hx, .45)), fl(div(Hy, .45))), 2.)
        plank = cmix(chk, pal(h(46), ["#cfc6b0", "#b5694a", "#3b3b3b"]), pal(h(47), ["#2a2a2a", "#e8e2d4", "#6a2f26"]))
    rug = mul(rect(Hx, add(xmin, mul(wl, .2)), sub(xmax, mul(wl, .2)), Hy, mul(Dp, .25), mul(Dp, .7)), gt(h(48), .45))
    floorc = cmix(mul(rug, 1. if not shop else 0.), plank, cmix(n.ramp(fr(mul(Hx, 3.)), .85, 1.), pal(h(49), TISSUS), cs(pal(h(49), TISSUS), 1.4)))
    # --- plafond : plâtre, rosace ou poutres
    beams = mul(gt(h(50), .5), lt(fr(div(Hy, .6)), .2))
    ceilc = cmix(beams, (.72, .7, .64), cs(wood, .8))
    if shop:
        lamp_rows = mul(lt(ab(sub(Hx, add(xmin, mul(wl, .5)))), .22), lt(ab(sub(fr(div(Hy, 1.5)), .5)), .12))
        ceilc = cmix(lamp_rows, (.78, .77, .72), (3., 2.9, 2.6))
    room_col = cmix(flo, cmix(ceil, wallc, ceilc), floorc)

    # --- meuble : couleur selon la face touchée
    isbook = eq(flat_ft, 5.)
    fa, fb = sub(Fx, bx0), sub(Fz, zf)
    body = cmix(add(eq(flat_ft, 1.), eq(flat_ft, 2.)), wood, fabric)
    if shop:
        body = cmix(lt(ab(sub(fr(mul(fa, 2.5)), .5)), .42), cs(wood, .6), wood)
    front = cmix(isbook, body, shelves(fa, fb, .05, .38, LIVRES, wood))
    front = cmix(mul(eq(flat_ft, 0.), lt(ab(sub(fa, mul(fw, .5))), .012)), front, (.01, .008, .006))
    front = cmix(mul(eq(flat_ft, 1.), gt(fb, .45)), front, cs(fabric, .75))
    furn = cmix(bZ, cmix(bX, front, cs(body, .6)), cs(body, 1.3))
    albedo = cmix(hit, room_col, furn)

    # --- lumière
    ex, ey, ez = mn(sub(Fx, xmin), sub(xmax, Fx)), mn(Fy, sub(Dp, Fy)), mn(sub(Fz, zf), sub(zc, Fz))
    ao = n.ramp(mx(mn(ex, ey), mn(mx(ex, ey), ez)), 0., .8, .5, 1.)           # coins plus sombres : la médiane des trois distances aux parois
    ns = NS(h=h, W=W, H=H, U=U, V=V, hit=hit, Fx=Fx, Fy=Fy, Fz=Fz, rnd=rnd, cs=cs, pal=pal, cmix=cmix, fl=fl, fr=fr, add=add, sub=sub, mul=mul,
            lt=lt, gt=gt, mn=mn, mx=mx, div=div, ab=ab, inv=inv, lerp=lerp, eq=eq, rect=rect, sep=sep, vn=vn, t=t)
    if not night:
        gain = mul(ao, mul(n.ramp(div(Fy, Dp), 0., 1., 1., .3), DAY_K * (1. if not shop else .5)))
        radiance = cs(albedo, gain)
        ns.litm, ns.Lcol = 0., cs((1., .96, .9), DAY_K)
        ns.glow = None
    else:
        tvx = add(xmin, mul(wl, add(.25, mul(h(24), .5))))
        pend = gt(h(52), .45)
        Lx = lerp(mtv, add(xmin, mul(wl, add(.2, mul(h(50), .6)))), tvx) if not shop else add(xmin, mul(wl, .5))
        Ly = lerp(mtv, mul(Dp, add(.3, mul(h(51), .45))), sub(Dp, .9)) if not shop else mul(Dp, .5)
        Lz = lerp(mtv, lerp(pend, add(zf, 1.45), sub(zc, .4)), add(zf, 1.1)) if not shop else sub(zc, .4)
        d2 = add(add(sq(sub(Fx, Lx)), sq(sub(Fy, Ly))), sq(sub(Fz, Lz)))
        fall = add(.22, div(1., add(1., div(d2, 2.2 if not shop else 6.))))
        lit_c = cs(lcol, mul(kk, mul(fall, NIGHT_K * (1. if not shop else .8))))
        dark = (.012, .016, .03)
        radiance = n.mul(albedo, cmix(litm, dark, cs(lit_c, add(.45, mul(ao, .55)))))
        if not shop:
            # abat-jour : la lampe elle-même, si le rayon passe près d'elle avant de toucher une paroi
            vx, vy, vz = sub(Lx, Px), Ly, sub(Lz, Pz)
            tp = add(add(mul(vx, dx), mul(vy, dy)), mul(vz, dz))
            perp = sub(add(add(sq(vx), sq(vy)), sq(vz)), sq(tp))
            shade = mul(mul(lt(perp, .022), gt(tp, 0.)), mul(lt(tp, tH), mul(litm, inv(mtv))))
            shade = mul(shade, add(.55, mul(inv(div(perp, .022)), .45)))
            radiance = cmix(shade, radiance, cs(lcol, 9.))
            # écran de télévision : rectangle vif sur le mur du fond
            ctv = sub(tvx, xmin)
            tvr = mul(mul(mtv, mul(isY, inv(hit))), rect(a0, sub(ctv, .5), add(ctv, .5), b, .8, 1.4))
            radiance = cmix(mul(tvr, litm), radiance, cs(pal(h(28), ECRANS), 4.))
        ns.litm, ns.Lcol, ns.glow = litm, cs(lcol, kk), None
        ns.dark = dark
    ns.radiance = radiance
    ns.zf, ns.zc, ns.Dp = zf, zc, Dp
    return ns


def vitrage(n, night):
    """Matériau « pane » : pièce vue à travers la vitre, voilages et stores devant."""
    R = room(n, night)
    h, U, V, W, H = R.h, R.U, R.V, R.W, R.H
    add, sub, mul, lt, gt, eq, lerp, cs, pal, cmix = R.add, R.sub, R.mul, R.lt, R.gt, R.eq, R.lerp, R.cs, R.pal, R.cmix
    mx, mn, inv, ab, fr, div = R.mx, R.mn, R.inv, R.ab, R.fr, R.div
    cmb = n.new("ShaderNodeCombineXYZ")
    n.set(cmb.inputs[0], mul(U, mul(W, 5.)))
    n.set(cmb.inputs[1], mul(V, .6))
    fold = add(mul(n.noise(cmb.outputs[0], 2.2, 3), .8), .1)
    hc = h(10)
    band = lambda lo, hi: mul(gt(hc, lo), lt(hc, hi))
    t_open, t_sheer, t_closed, t_roll, t_ven, t_cafe, t_combo = band(-1., .30), band(.30, .50), band(.50, .58), band(.58, .70), band(.70, .78), band(.78, .84), band(.84, .92)
    sw = add(.11, mul(h(11), .1))
    sides = gt(ab(sub(U, .5)), sub(.5, sw))
    cov_o = mx(mx(mul(add(t_open, t_combo), sides), t_closed), mul(t_cafe, lt(V, .42)))
    lvl = add(.25, mul(h(12), .72))
    slat = lerp(t_ven, 1., gt(fr(mul(mul(V, H), 24.)), .2))
    cov_b = mul(mul(add(t_roll, t_ven), gt(V, sub(1., lvl))), slat)
    cov_s = mul(add(mul(t_sheer, .72), mul(t_combo, .62)), add(.8, mul(fold, .2)))
    A1 = mx(cov_o, cov_b)
    A = add(A1, mul(inv(A1), cov_s))
    cc = pal(h(13), RIDEAUX)
    bc = pal(h(14), ["#e6dec8", "#d9cfb4", "#c9cdbf", "#e8e4da"])
    colO = cmix(gt(cov_b, .5), cmix(gt(cov_o, .5), bc, cc), bc)
    colO = cmix(gt(cov_o, .5), colO, cs(cc, add(.75, mul(fold, .5))))
    sc = (.82, .8, .74)
    ws = div(mul(inv(A1), cov_s), mx(A, .001))
    Cl = cmix(ws, colO, sc)
    thin = mx(mx(cov_b, mul(ws, 1.)), 0.)
    if not night:
        glow = cs(Cl, .16)
        base = cs(Cl, mul(A, .55))
    else:
        glow = n.mul(Cl, cs(R.Lcol, mul(add(1.1, mul(thin, 1.4)), NIGHT_K * .38)))
        glow = cmix(R.litm, cs(Cl, .02), glow)
        base = cs(Cl, mul(A, .3))
    emis = cmix(A, R.radiance, glow)
    return R, A, base, emis


def make_all(night=False):
    # enduit, avec plaques tombées laissant voir la brique
    n = N("stucco")
    c, p = n.attr("Col"), n.pos()
    bc, _ = n.brick(n.uv(), (.27, .1, .065), (.19, .075, .05), (.4, .36, .3), .215, .072, .009)
    peel = n.ramp(n.noise(p, .33, 9, .68, .4), .675, .69)
    h = n.math("ADD", n.math("MULTIPLY", peel, -1.2), n.math("MULTIPLY", n.noise(p, 14, 6, .7), .16))
    n.out(n.mix(peel, weather(n, c), bc), .88, n.bump(h, .55, .02))
    # enduit soigné des monuments
    n = N("stucco_clean")
    n.out(weather(n, n.attr("Col"), .55), .85, n.bump(n.noise(n.pos(), 12, 6, .7), .2, .01))
    # brique
    n = N("brick")
    c, uv, p = n.attr("Col"), n.uv(), n.pos()
    bc, bf = n.brick(uv, n.mul(c, (1.25, 1.2, 1.15)), n.mul(c, (.62, .58, .58)), (.25, .215, .175), .215, .072, .008)
    tone = n.mix(n.ramp(n.noise(p, .8, 5), .3, .75, 0, .4), bc, n.mul(bc, (.55, .5, .48)))
    h = n.math("ADD", n.math("MULTIPLY", bf, -1.), n.math("MULTIPLY", n.noise(p, 40, 4), .25))
    n.out(weather(n, tone, .7), .9, n.bump(h, .6, .012))
    # pierre de taille
    n = N("stone")
    c = n.attr("Col")
    bc, bf = n.brick(n.uv(), c, n.mul(c, (.88, .87, .85)), n.mul(c, (.55, .52, .48)), .85, .38, .006)
    n.out(weather(n, bc, .8), .82, n.bump(n.math("MULTIPLY", bf, -1.), .5, .012))
    # bardage en bois peint
    n = N("wood")
    fr = n.math("FRACT", n.math("MULTIPLY", n.sep(n.uv(), 1), 1 / .135))
    n.out(n.mix(n.ramp(fr, .9, 1., 0, .6), weather(n, n.attr("Col"), .75), (.03, .028, .025)), .6,
          n.bump(n.math("MULTIPLY", fr, -1.), .8, .018))
    # colombage : l'enduit seul, les pans de bois sont modélisés
    n = N("timber")
    n.out(weather(n, n.attr("Col"), 1.1), .92, n.bump(n.noise(n.pos(), 7, 6, .7), .5, .02))
    n = N("beam")
    p = n.pos()
    n.out(n.mix(n.noise(n.scale(p, (1, 1, .2)), 18, 5), (.035, .022, .014), (.11, .07, .045)), .85)
    # mur-rideau
    n = N("glass")
    c = n.attr("Col")
    bc, bf = n.brick(n.uv(), n.mul(c, (.16, .18, .2)), n.mul(c, (.06, .07, .08)), c, 1.5, 1.9, .05, 0.)
    n.out(bc, n.ramp(bf, 0, 1, .04, .4), Metallic=.35)
    # ardoise ou tuile
    n = N("roof")
    c, uv, p = n.attr("Col"), n.uv(), n.pos()
    bc, bf = n.brick(uv, n.mul(c, (1.3, 1.3, 1.3)), n.mul(c, (.6, .6, .6)), (.02, .02, .02), .24, .17, .007)
    row = n.math("FRACT", n.math("MULTIPLY", n.sep(uv, 1), 1 / .17))
    h = n.math("ADD", n.math("MULTIPLY", row, -1.), n.math("MULTIPLY", bf, -.7))
    n.out(n.mix(n.ramp(n.noise(p, .55, 7, .7), .6, .75, 0, .45), bc, (.1, .1, .06)), .58, n.bump(h, .7, .02))
    n = N("slate")
    c = n.attr("Col")
    bc, bf = n.brick(n.uv(), n.mul(c, (1.3, 1.3, 1.3)), n.mul(c, (.65, .65, .65)), (.02, .02, .02), .22, .16, .006)
    n.out(bc, .45, n.bump(n.math("MULTIPLY", bf, -1.), .6, .015))
    for name in ("stone_smooth", "rock"):
        n = N(name)
        n.out(weather(n, n.attr("Col"), .6), .8, n.bump(n.noise(n.pos(), 18, 6, .7), .35 if name == "rock" else .1, .02))
    n = N("aggregate")
    n.out(n.mix(n.noise(n.pos(), 60, 3), (.2, .12, .06), (.5, .34, .2)), .85)
    n = N("roof_flat")
    n.out(n.mix(n.noise(n.pos(), .4, 6), (.16, .155, .15), (.3, .29, .27)), .9)
    n = N("roofi")
    n.out(n.mul(n.inst("tint2"), (.8, .8, .8)), .6)
    # pièces peintes : la teinte est portée par chaque copie du module
    n = N("trim")
    p, c = n.pos(), n.inst("tint2")
    n.out(n.mix(n.ramp(n.noise(p, 5, 7, .75), .52, .75, 0, .45), c, n.mul(c, (.55, .52, .48))), .5,
          n.bump(n.noise(p, 22, 4), .12, .005))
    painted_wood(N("paint"))
    n = N("trimc")
    n.out(weather(n, n.attr("Col"), .6), .7)
    # vitrage : pièce vue à travers la vitre (voir room), voilages et stores devant ; de nuit, pièces allumées selon `rnd`
    n = N("pane")
    R, A, base, emis = vitrage(n, night)
    n.out(base, n.math("ADD", n.math("MULTIPLY", A, .77), .03), n.bump(n.math("ADD", n.noise(n.pos(), 1.1, 2), n.math("MULTIPLY", n.noise(n.pos(), 5, 2), .12)), .1, .02),      # verre ancien, ondulé
          Specular_IOR_Level=.8, Emission_Color=emis, Emission_Strength=1.)
    n = N("boutique")                            # fond de boutique : pièce plus profonde derrière l'étalage
    n.out((0., 0., 0.), 1., Specular_IOR_Level=0., Emission_Color=room(n, night, True).radiance, Emission_Strength=1.)
    # métaux
    n = N("iron")
    n.out(n.mix(n.ramp(n.noise(n.pos(), 9, 6, .7), .6, .78, 0, .5), (.013, .017, .015), (.09, .045, .022)), .42, Metallic=.3)
    n = N("ironp")                               # fonte peinte : la couleur vient de chaque immeuble
    c = n.new("ShaderNodeVectorMath", operation="ADD")        # copies séparées ou fondues en un seul maillage
    n.set(c.inputs[0], n.inst("tint"))
    n.set(c.inputs[1], n.new("ShaderNodeAttribute", attribute_name="tint", attribute_type="GEOMETRY").outputs["Vector"])
    p = n.pos()
    col = n.mix(n.ramp(n.noise(p, 1.3, 6, .7), .4, .75, 0, .4), c.outputs[0], n.mul(c.outputs[0], (.6, .58, .55)))
    n.out(n.mix(n.ramp(n.noise(p, 9, 6, .7), .64, .78, 0, .5), col, (.1, .048, .024)), .48)
    n = N("alloy")
    n.out((.5, .51, .52), .32, Metallic=1.)
    n = N("bronze")
    n.out(n.mix(n.ramp(n.noise(n.pos(), 2.5, 6), .4, .7), (.05, .036, .026), (.1, .088, .066)), n.ramp(n.noise(n.pos(), 6, 5), .3, .7, .32, .55), n.bump(n.noise(n.pos(), 26, 6, .7), .35, .012), Metallic=.7)
    n = N("gold")
    n.out((.75, .5, .14), .3, Metallic=1.)
    n = N("terracotta")
    n.out(n.mix(n.noise(n.pos(), 4, 5), (.3, .12, .06), (.42, .2, .11)), .85)
    n = N("planks")
    bc, bf = n.brick(n.uv(), (.3, .25, .2), (.2, .165, .13), (.02, .02, .02), 3., .13, .006)
    n.out(bc, .75, n.bump(n.math("MULTIPLY", bf, -1.), .5, .01))
    # chaussée : réparations, fissures, flaques laissées par une averse
    n = N("asphalt")
    p = n.pos()
    grain = n.noise(p, 90, 3, .7)
    base = n.mix(n.noise(p, .35, 7, .65), (.032, .032, .033), (.085, .082, .078))
    base = n.mix(n.ramp(grain, .5, .75, 0, .5), base, (.16, .155, .15))
    wob = n.new("ShaderNodeVectorMath", operation="ADD")
    wn = n.new("ShaderNodeTexNoise")
    n.set(wn.inputs["Vector"], p)
    wn.inputs["Scale"].default_value = .8
    n.set(wob.inputs[0], p)
    n.set(wob.inputs[1], wn.outputs["Color"])
    vor = n.new("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
    n.set(vor.inputs["Vector"], wob.outputs[0])
    vor.inputs["Scale"].default_value = .42
    crack = n.math("MULTIPLY", n.ramp(vor.outputs[0], .012, .002), n.ramp(n.noise(p, .12, 3), .45, .6))
    base = n.mix(n.ramp(n.noise(p, .16, 1, 0), .6, .605, 0, .6), base, (.022, .022, .024))
    base = n.mix(crack, base, (.008, .008, .008))
    wet = n.ramp(n.noise(p, .16, 5, .6), *((.44, .58) if night else (.55, .63)))
    h = n.math("MULTIPLY", n.math("SUBTRACT", grain, n.math("MULTIPLY", crack, 3.)), n.ramp(wet, 0., 1., 1., .03))
    n.out(n.mix(n.math("MULTIPLY", wet, .6), base, (.012, .012, .012)), n.ramp(wet, 0, 1, .82, .05), n.bump(h, .5, .008))
    # sols minéraux
    for name, a, b, w, hh, gap, off in (
            ("sidewalk", (.27, .255, .23), (.18, .172, .158), 1.25, 1.25, .012, 0.),
            ("flagstone", (.2, .198, .19), (.115, .117, .12), .95, .62, .014, .5),
            ("brickpave", (.27, .125, .085), (.17, .08, .06), .2, .1, .007, .5)):
        n = N(name)
        p = n.pos()
        bc, bf = n.brick(p, a, b, (.06, .055, .045), w, hh, gap, off)
        dirt = n.ramp(n.noise(p, .6, 8, .72), .4, .7, 0, .75)
        wet = n.ramp(n.noise(p, .22, 4), .58, .66)
        h = n.math("ADD", n.math("MULTIPLY", bf, -1.), n.math("MULTIPLY", n.noise(p, 30, 5), .3))
        n.out(n.mix(n.math("MULTIPLY", wet, .5), n.mix(dirt, bc, (.08, .075, .06)), (.04, .038, .034)),
              n.ramp(wet, 0, 1, .85, .14), n.bump(h, .5, .012))
    n = N("curb")
    n.out(n.mix(n.noise(n.pos(), 2.2, 7, .7), (.16, .155, .15), (.38, .37, .35)), .8)
    # végétation
    for name, a, b in (("leaf", (.02, .045, .012), (.062, .1, .028)), ("fern", (.032, .075, .014), (.1, .165, .035)),
                       ("palmleaf", (.025, .06, .012), (.08, .12, .025)), ("banana", (.04, .09, .016), (.125, .2, .042))):
        n = N(name)
        rnd = n.new("ShaderNodeNewGeometry").outputs["Random Per Island"]
        n.out(n.mix(rnd, a, b), .45)
        tr, mx = n.new("ShaderNodeBsdfTranslucent"), n.new("ShaderNodeMixShader")
        n.set(tr.inputs[0], n.mix(rnd, (a[0] * 3, a[1] * 3, a[2] * 2), (b[0] * 2.4, b[1] * 2.2, b[2] * 1.6)))
        mx.inputs[0].default_value = .38
        o = next(x for x in n.nt.nodes if x.type == "OUTPUT_MATERIAL")
        n.nt.links.new(n.b.outputs[0], mx.inputs[1])
        n.nt.links.new(tr.outputs[0], mx.inputs[2])
        n.nt.links.new(mx.outputs[0], o.inputs["Surface"])
    for name in ("bark", "palmbark"):
        n = N(name)
        h = n.noise(n.scale(n.pos(), (1, 1, .22)), 16, 6, .7)
        n.out(n.mix(h, (.035, .028, .02), (.2, .17, .135)), .95, n.bump(h, 1., .03))
    n = N("husk")                      # faux troncs des bananiers, gaines sèches
    h = n.noise(n.scale(n.pos(), (1, 1, .12)), 22, 5, .7)
    n.out(n.mix(h, (.1, .05, .015), (.42, .34, .1)), .8, n.bump(h, .7, .02))
    n = N("grass")
    p = n.pos()
    g = n.mix(n.noise(p, .5, 6), (.03, .065, .012), (.085, .13, .03))
    n.out(n.mix(n.ramp(n.noise(p, 55, 3, .8), .35, .7), n.mul(g, (.45, .5, .4)), g), .95, n.bump(n.noise(p, 70, 4, .8), 1., .05))
    # plaine lointaine : la brume est posée par optique.py, la transparence ne sert qu’au bord extrême
    n = N("plain")
    p = n.pos()
    n.out(n.mix(n.noise(p, .012, 8, .65), (.035, .06, .02), (.11, .12, .05)), 1.)
    dist = n.new("ShaderNodeCameraData").outputs["View Distance"]
    mx = n.new("ShaderNodeMixShader")
    n.set(mx.inputs[0], n.ramp(dist, 5000., 11000.))
    o = next(x for x in n.nt.nodes if x.type == "OUTPUT_MATERIAL")
    n.nt.links.new(n.b.outputs[0], mx.inputs[1])
    n.nt.links.new(n.new("ShaderNodeBsdfTransparent").outputs[0], mx.inputs[2])
    n.nt.links.new(mx.outputs[0], o.inputs["Surface"])
    n = N("blade")
    rnd = n.new("ShaderNodeNewGeometry").outputs["Random Per Island"]
    n.out(n.mix(rnd, (.035, .068, .016), (.125, .15, .05)), .6)
    n = N("soil")
    n.out(n.mix(n.noise(n.pos(), 1.5, 6), (.05, .04, .03), (.12, .1, .075)), 1.)
    # fleuve
    n = N("water")
    p = n.pos()
    h = n.math("ADD", n.noise(n.scale(p, (1, 2.2, 1)), .22, 5), n.math("MULTIPLY", n.noise(p, 1.6, 4), .22))
    n.out((.05, .043, .028), .07, n.bump(h, .6, .35))
    n = N("pool")                      # bassin peu profond, clair et verdâtre
    p = n.pos()
    h = n.math("ADD", n.noise(p, 3.2, 3), n.math("MULTIPLY", n.noise(p, 11, 3), .35))
    n.out(n.mix(n.ramp(n.noise(p, 5.5, 2, .5, .8), .48, .62), (.3, .38, .26), (.52, .6, .45)), .03, n.bump(h, .5, .05))
    n = N("spray")
    n.out((.9, .95, 1.), .05, Transmission_Weight=1., IOR=1.33)
    n = N("cast")                      # fonte patinée de la fontaine
    p = n.pos()
    n.out(n.mix(n.ramp(n.noise(p, 7, 6, .7), .5, .72), (.028, .026, .02), (.16, .1, .045)), n.ramp(n.noise(p, 4, 4), .3, .7, .2, .6), n.bump(n.noise(p, 30, 5, .7), .5, .01), Metallic=.4)
    # lumières et petits éléments
    n = N("lampglass")
    n.out((.9, .85, .75), .25, Emission_Color=(1., .6, .27), Emission_Strength=170. if night else .12)
    n = N("flame")
    n.out((1., .6, .2), .5, Emission_Color=(1., .42, .1), Emission_Strength=160. if night else 25.)
    n = N("clock")
    n.out((.82, .8, .74), .4, Emission_Color=(1., .85, .6), Emission_Strength=2. if night else 0.)
    n = N("sign")
    n.out(n.inst("tint"), .5)
    n = N("cloth")
    n.out(n.inst("tint"), .9)
    n = N("clothc")                              # drapeaux et toiles imprimées : la couleur est portée par le maillage
    n.out(n.attr("Col"), .85, n.bump(n.noise(n.pos(), 14, 4), .25, .03), Sheen_Weight=.3)
    n = N("glossc")                              # émail, plastique et tôle peinte
    n.out(n.mul(n.attr("Col"), n.mix(n.noise(n.pos(), 3, 6), (.8, .8, .8), (1.05, 1.05, 1.05))), .32, Coat_Weight=.3)
    n = N("carpaint")                            # peinture métallisée vernie ; poussière au bas de caisse
    c = n.inst("tint")
    p = n.pos()
    dust = n.math("MULTIPLY", n.ramp(n.sep(p, 2), .95, .2), n.ramp(n.noise(p, 2.5, 6, .7), .35, .75, .1, .55))
    n.out(n.mix(dust, c, (.16, .145, .125)), n.mix(dust, (.3, .3, .3), (.8, .8, .8)), Metallic=.25, Coat_Weight=1., Coat_Roughness=.04)
    n = N("carglass")
    n.out((.012, .014, .016), .02, Specular_IOR_Level=.9, Coat_Weight=.5)
    n = N("rubber")
    n.out((.016, .016, .017), .72)
    n = N("headlight")
    n.out((.75, .77, .8), .08, Metallic=.6, Coat_Weight=1., Emission_Color=(1., .9, .72), Emission_Strength=9. if night else 0.)
    n = N("taillight")
    n.out((.32, .012, .012), .12, Coat_Weight=1., Emission_Color=(1., .03, .02), Emission_Strength=3. if night else .05)
    n = N("mulecoat")
    p = n.pos()
    n.out(n.mix(n.ramp(n.noise(p, 1.4, 4), .3, .7), (.085, .042, .02), (.17, .09, .045)), .62, n.bump(n.noise(n.scale(p, (30, 30, 6)), 4, 3), .2, .006), Sheen_Weight=.3)
    n = N("canvas")                              # toile de parasol : teinte de la copie, lumière traversante
    c = n.inst("tint")
    c = n.mix(n.ramp(n.noise(n.pos(), 5, 5), .4, .75, 0, .09), c, (.35, .32, .27))
    n.out(c, .85, n.bump(n.noise(n.pos(), 300, 2), .1, .002))
    tr, mx = n.new("ShaderNodeBsdfTranslucent"), n.new("ShaderNodeMixShader")
    n.set(tr.inputs["Color"], c); n.set(mx.inputs[0], .35)
    o = next(x for x in n.nt.nodes if x.type == "OUTPUT_MATERIAL")
    n.nt.links.new(n.b.outputs[0], mx.inputs[1]); n.nt.links.new(tr.outputs[0], mx.inputs[2]); n.nt.links.new(mx.outputs[0], o.inputs["Surface"])
    n = N("plumage")
    n.out(n.mix(n.ramp(n.noise(n.pos(), 90, 3), .35, .7, 0, .35), n.attr("Col"), (.03, .032, .036)), .6, Sheen_Weight=.4, Coat_Weight=.15)
    for name, gain in (("bulb", 620.), ("fairy", 60.)):
        n = N(name)
        c = n.inst("tint")
        n.out(c if night else n.mix(.18, (.62, .6, .55), c), .12, Emission_Color=c, Emission_Strength=gain if night else .03)
    n = N("neon")
    n.out(n.attr("Col"), .3, Emission_Color=n.attr("Col"), Emission_Strength=13. if night else 1.2)
    n = N("crown")
    n.out((.8, .8, .78), .5, Emission_Color=(.55, .6, 1.), Emission_Strength=2.2 if night else 0.)
    n = N("tower")                               # immeuble de bureaux : trame de fenêtres, une partie allumée
    uv, c = n.uv(), n.attr("Col")
    cell = lambda v, s: n.math("FLOOR", n.math("DIVIDE", v, s))
    inside = lambda v, s, a, e: n.math("MULTIPLY", n.math("GREATER_THAN", n.math("FRACT", n.math("DIVIDE", v, s)), a), n.math("LESS_THAN", n.math("FRACT", n.math("DIVIDE", v, s)), e))
    U, V = n.sep(uv, 0), n.sep(uv, 1)
    win = n.math("MULTIPLY", inside(U, 1.4, .2, .8), inside(V, 3.4, .34, .72))
    wn = n.new("ShaderNodeTexWhiteNoise")
    cb = n.new("ShaderNodeCombineXYZ")
    n.set(cb.inputs[0], cell(U, 1.4)); n.set(cb.inputs[1], cell(V, 3.4)); n.set(wn.inputs["Vector"], cb.outputs[0])
    lit = n.math("MULTIPLY", win, n.math("GREATER_THAN", wn.outputs["Value"], .62))
    n.out(n.mix(win, n.mul(c, (.55, .55, .55)), (.03, .04, .05)), n.mix(win, (.7, .7, .7), (.08, .08, .08)),
          Emission_Color=n.mix(n.ramp(n.sep(wn.outputs["Color"], 0), .6, .9), (1., .58, .24), (.8, .88, 1.)), Emission_Strength=n.math("MULTIPLY", lit, .42 if night else 0.))
    n = N("paintline")                           # marquage au sol usé : l'asphalte reparaît
    n.out((.62, .61, .57), .75)
    tr, mx = n.new("ShaderNodeBsdfTransparent"), n.new("ShaderNodeMixShader")
    n.set(mx.inputs[0], n.ramp(n.math("ADD", n.noise(n.pos(), 3., 8, .75), n.math("MULTIPLY", n.noise(n.pos(), .5, 3), .35)), .5, .66, .12, .92))
    o = next(x for x in n.nt.nodes if x.type == "OUTPUT_MATERIAL")
    n.nt.links.new(tr.outputs[0], mx.inputs[1]); n.nt.links.new(n.b.outputs[0], mx.inputs[2]); n.nt.links.new(mx.outputs[0], o.inputs["Surface"])
    n = N("display")                             # intérieur des vitrines, éclairé
    n.out(n.attr("Col"), .6, Emission_Color=n.attr("Col"), Emission_Strength=2.4 if night else .1)
    toile(N("toile"), 0.)                        # tableaux des peintres de rue
    toile(N("toilev"), 1.6 if night else .08)    # tableaux de vitrine, éclairés
    n = N("shopglass")                           # vitre de magasin : on voit l'étalage et le reflet de la rue
    fr, gl, tr, mx = (n.new(t) for t in ("ShaderNodeFresnel", "ShaderNodeBsdfGlossy", "ShaderNodeBsdfTransparent", "ShaderNodeMixShader"))
    fr.inputs["IOR"].default_value = 1.55
    gl.inputs["Roughness"].default_value = .02
    tr.inputs[0].default_value = (.86, .9, .88, 1)
    n.set(mx.inputs[0], n.math("ADD", n.math("MULTIPLY", fr.outputs[0], 1.7), .05))
    n.nt.links.new(tr.outputs[0], mx.inputs[1])
    n.nt.links.new(gl.outputs[0], mx.inputs[2])
    n.nt.links.new(mx.outputs[0], next(x for x in n.nt.nodes if x.type == "OUTPUT_MATERIAL").inputs["Surface"])
    n.m.surface_render_method = "BLENDED"
    n = N("leaded")                              # verre ancien derrière un vitrage de protection
    n.out(n.mix(n.ramp(n.noise(n.pos(), .8, 4), .35, .7), (.02, .032, .045), (.05, .075, .095)), .1, n.bump(n.noise(n.pos(), 2.2, 3), .12, .02), Specular_IOR_Level=.8,
          Emission_Color=n.mix(n.ramp(n.noise(n.pos(), 1.3, 3), .35, .65), (1., .62, .16), (.75, .85, .3)), Emission_Strength=1.6 if night else 0.)
    n = N("stained")
    vor = n.new("ShaderNodeTexVoronoi")
    n.set(vor.inputs["Vector"], n.uv())
    vor.inputs["Scale"].default_value = 9
    n.out(n.mix(.8, vor.outputs["Color"], (.02, .025, .05), "MULTIPLY"), .08)
