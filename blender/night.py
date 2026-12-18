"""Ambiances de nuit : ciels, projecteurs sur les monuments, néons, ampoules, halos, gratte-ciel au loin."""
import math
import random

import bpy
from mathutils import Vector

from meshbuf import ID, Frame, MeshBuf

TAU = 2 * math.pi

# couleurs du ciel : horizon, 12°, 35°, zénith ; nuages bas, nuages hauts ; couverture (début, fin)
SKIES = {
    "bleu": ((.50, .46, .55), (.17, .30, .60), (.05, .15, .42), (.015, .06, .22), (.13, .13, .22), (.05, .07, .15), (.5, .68)),
    "violet": ((.34, .11, .20), (.15, .055, .27), (.05, .025, .18), (.012, .010, .07), (.42, .07, .22), (.16, .03, .16), (.44, .66)),
    "orange": ((.62, .20, .06), (.46, .13, .04), (.27, .075, .03), (.14, .04, .022), (.50, .16, .055), (.22, .065, .03), (.35, .75)),
    "couchant": ((1.7, .85, .16), (1.25, .42, .09), (.55, .20, .14), (.20, .12, .19), (1.1, .26, .07), (.34, .13, .13), (.40, .62)),
}


def sky(kind):
    """Dégradé du crépuscule et nuages étirés."""
    W = bpy.context.scene.world or bpy.data.worlds.new("World")
    bpy.context.scene.world = W
    W.use_nodes = True
    nt = W.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    c0, c1, c2, c3, low, high, cover = SKIES[kind]
    co, sep = N("ShaderNodeTexCoord"), N("ShaderNodeSeparateXYZ")
    L(co.outputs["Generated"], sep.inputs[0])

    def ramp(stops):
        r = N("ShaderNodeValToRGB")
        e = r.color_ramp.elements
        while len(e) < len(stops):
            e.new(.5)
        for q, (p, c) in zip(e, stops):
            q.position, q.color = p, (*c, 1)
        r.color_ramp.interpolation = "EASE"
        L(sep.outputs[2], r.inputs[0])
        return r.outputs[0]
    base = ramp(((0, c0), (.16, c1), (.5, c2), (1, c3)))
    mx = N("ShaderNodeMath"); mx.operation = "MAXIMUM"; mx.inputs[1].default_value = .07; L(sep.outputs[2], mx.inputs[0])
    cmb = N("ShaderNodeCombineXYZ")
    for i in range(3):
        L(mx.outputs[0], cmb.inputs[i])
    div = N("ShaderNodeVectorMath"); div.operation = "DIVIDE"
    L(co.outputs["Generated"], div.inputs[0]); L(cmb.outputs[0], div.inputs[1])
    mp = N("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (.32, .8, 1); mp.inputs["Rotation"].default_value = (0, 0, .25)
    L(div.outputs[0], mp.inputs["Vector"])
    no = N("ShaderNodeTexNoise")
    for k, v in (("Scale", 1.1), ("Detail", 9), ("Roughness", .56), ("Distortion", .5)):
        no.inputs[k].default_value = v
    L(mp.outputs[0], no.inputs["Vector"])
    mr = N("ShaderNodeMapRange"); mr.interpolation_type = "SMOOTHSTEP"
    mr.inputs[1].default_value, mr.inputs[2].default_value, mr.inputs[4].default_value = *cover, .9
    L(no.outputs[0], mr.inputs[0])
    mix = N("ShaderNodeMix"); mix.data_type = "RGBA"
    L(mr.outputs[0], mix.inputs[0]); L(base, mix.inputs[6]); L(ramp(((0, low), (.45, high))), mix.inputs[7])
    bg, out = N("ShaderNodeBackground"), N("ShaderNodeOutputWorld")
    L(mix.outputs[2], bg.inputs[0]); L(bg.outputs[0], out.inputs[0])


def glare(on):
    """Halo doux et légères aigrettes autour des lampes, comme sur une pose longue."""
    sc = bpy.context.scene
    if not on:
        sc.compositing_node_group = None
        return
    ng = bpy.data.node_groups.get("halo")
    if not ng:
        ng = bpy.data.node_groups.new("halo", "CompositorNodeTree")
        ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        rl, out = ng.nodes.new("CompositorNodeRLayers"), ng.nodes.new("NodeGroupOutput")
        src = rl.outputs["Image"]
        for kind, thr, power, size in (("Bloom", 2.5, .22, .42), ("Streaks", 14., .07, .3)):
            g = ng.nodes.new("CompositorNodeGlare")
            for k, v in (("Type", kind), ("Quality", "High"), ("Threshold", thr), ("Strength", power), ("Size", size), ("Streaks", 8), ("Streaks Angle", math.radians(11)), ("Fade", .86), ("Color Modulation", .05)):
                g.inputs[k].default_value = v
            g.inputs["Clamp"].default_value, g.inputs["Maximum"].default_value = True, 60.
            ng.links.new(src, g.inputs["Image"])
            src = g.outputs["Image"]
        ng.links.new(src, out.inputs[0])
    sc.compositing_node_group = ng


def spot(coll, pos, aim, watts, col, angle=70, size=.25):
    L = bpy.data.lights.new("projecteur", "SPOT")
    L.energy, L.color, L.spot_size, L.spot_blend, L.shadow_soft_size = watts, col, math.radians(angle), .7, size
    ob = bpy.data.objects.new("projecteur", L)
    ob.location = pos
    ob.rotation_euler = (Vector(aim) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    coll.objects.link(ob)


def floodlights(city, coll):
    """Éclairage des monuments, relevé sur les photos : cathédrale blanche, Cabildo et Presbytère dorés, statue en contre-jour."""
    lm = {l["type"]: l for l in city["landmarks"]}
    if "st_louis_cathedral" not in lm:
        return
    F, S = (Frame(l["origin"], (math.cos(l["angle"]), math.sin(l["angle"]))) for l in (lm["st_louis_cathedral"], lm["jackson_square"]))
    white, gold = (1., .93, .78), (1., .66, .3)
    for x in (-16, -8, 8, 16):
        spot(coll, F.p(x, -13, 4.2), F.p(x * .62, 4, 13), 3000, white, 80)
    for s in (-1, 1):
        spot(coll, F.p(s * 9, -15, 5), F.p(0, 8, 27), 3600, white, 42)
        spot(coll, F.p(s * 14, -11, 4), F.p(s * 12.5, 5, 21), 1900, white, 45)
        for x in (19, 26, 33, 40):                             # arcades et étage, de bas en haut
            spot(coll, F.p(s * x, -1.6, .4), F.p(s * x, 2.6, 9), 420, gold, 95, .1)
            spot(coll, F.p(s * x, 3.2, 3.9), F.p(s * x, 4.4, 0), 130, gold, 140, .1)
        spot(coll, F.p(s * 29.5, 3.5, 17.5), F.p(s * 29.5, 10, 22), 420, (1., .95, .8), 80, .1)
    D = lm["jackson_square"]["depth"]
    for x, d in ((-3.2, -3.4), (3.2, -3.4), (3.6, 2.6)):
        spot(coll, S.p(x, D / 2 + d, .7), S.p(0, D / 2, 6.6), 170, (1., .86, .62), 60, .08)
    for x in (-13, -8, 8, 13):                                 # bananiers éclairés d'un vert acide près de la grille
        spot(coll, S.p(x, 5.2, .4), S.p(x, 7.6, 2.4), 130, (.72, 1., .45), 110, .08)


# ---------------------------------------------------------------- petites lumières
NEONS = [("JAZZ", "TOUS LES SOIRS", "#ff2348", "#ffc23a"), ("BLUES", "LIVE MUSIC", "#2f74ff", "#ff3a8a"), ("DAIQUIRIS", "TO GO", "#ff3fc4", "#35ffd0"), ("OYSTERS", "HALF SHELL", "#2affb0", "#ff5a2a"),
         ("COCKTAILS", "OPEN LATE", "#ffa51f", "#ff2f6a"), ("VOODOO", "MUSEUM SHOP", "#a83cff", "#46ff6a"), ("GUMBO", "& PO-BOYS", "#ffcf2a", "#ff3524"), ("BAR", "24 HOURS", "#35ff62", "#ff4fd0")]


def neon(k):
    """Enseigne au néon en drapeau, lisible des deux côtés."""
    from signs import write
    name, sub, c1, c2 = NEONS[k]
    b = MeshBuf()
    W, H = .72, .4
    C = Frame((0, -.95, -.05), (0, -1))
    b.box(C, -W, W, -.07, .07, -H, H, "iron")
    b.tube([(0, 0, H + .08), (0, -1.75, H + .08)], .018, "iron", n=6)
    for y in (-.5, -1.4):
        b.tube([(0, y, H + .08), (0, y, H - .06)], .009, "iron")
    for F in (C, C.at(0, 0, 0, math.pi)):
        w, h = W - .04, H - .04
        b.tube([F.p(x, -.09, z) for x, z in ((-w, -h), (w, -h), (w, h), (-w, h), (-w, -h))], .011, "neon", c2, n=6)
        write(b, F, name, "black", 0, -.07, .3, -.088, c1, mat="neon", fit=1.18)
        write(b, F, sub, "sans", 0, -.29, .1, -.088, c2, mat="neon", fit=1.1)
    return b


def bulb():
    """Ampoule sous galerie, dans sa douille ; couleur de la lumière : `tint`."""
    b = MeshBuf()
    b.frustum(ID, 0, 0, .03, .03, -.02, .05, 10, "alloy")
    n = 8
    prof = ((.02, -.02), (.045, -.06), (.04, -.1), (.012, -.12))
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        for k in range(n):
            P = lambda r, z, t: (r * math.cos(t), r * math.sin(t), z)
            a, e = TAU * k / n, TAU * (k + 1) / n
            b.face([P(r1, z1, a), P(r1, z1, e), P(r0, z0, e), P(r0, z0, a)], "bulb", smooth=True)
    return b


def fairy():
    """Un mètre de guirlande lumineuse enroulée sur un garde-corps."""
    b = MeshBuf()
    b.tube([(k / 12, -.035 * math.cos(k * 1.9), .02 + .035 * math.sin(k * 1.9)) for k in range(13)], .004, "rubber", n=3)
    for k in range(14):
        x, t = (k + .5) / 14, (k + .5) * 12 / 14 * 1.9
        F = Frame((x, -.045 * math.cos(t), .02 + .045 * math.sin(t)))
        b.frustum(F, 0, 0, .009, .003, -.008, .014, 5, "fairy")
    return b


def big_bollard():
    """Grosse borne de fonte noire qui ferme Bourbon Street aux voitures."""
    b = MeshBuf()
    for r0, r1, z0, z1 in ((.23, .23, 0, .08), (.2, .15, .08, .2), (.135, .12, .2, .86), (.15, .15, .86, .9), (.12, .12, .9, .94), (.15, .16, .94, 1.0), (.16, .12, 1.0, 1.1), (.12, .02, 1.1, 1.16)):
        b.frustum(ID, 0, 0, r0, r1, z0, z1, 24, "cast", smooth=True)
    return b


def slat_bin():
    """Corbeille de fonte à lattes de Jackson Square."""
    b = MeshBuf()
    b.frustum(ID, 0, 0, .3, .3, 0, .06, 28, "cast")
    b.frustum(ID, 0, 0, .25, .25, .06, .92, 20, "rubber")
    for k in range(34):
        a = TAU * k / 34
        F = Frame((.285 * math.cos(a), .285 * math.sin(a), 0), (-math.sin(a), math.cos(a)))
        b.box(F, -.016, .016, -.006, .006, .05, .95, "cast")
    for z in (.12, .5, .9):
        b.tube([(.29 * math.cos(TAU * k / 28), .29 * math.sin(TAU * k / 28), z) for k in range(29)], .012, "cast")
    b.frustum(ID, 0, 0, .33, .31, .97, 1.03, 28, "cast", smooth=True, cap=False)
    b.frustum(ID, 0, 0, .31, .17, 1.03, 1.07, 28, "cast", smooth=True, cap=False)
    b.frustum(ID, 0, 0, .17, .17, 1.0, 1.002, 20, "rubber")
    return b


BUILD = {"ampoule": bulb, "guirlande_led": fairy, "borne_fonte": big_bollard, "corbeille": slat_bin}


def modules_for(used):
    out = {k: f() for k, f in BUILD.items() if k in used}
    out.update({k: neon(int(k[5:])) for k in used if k.startswith("neon:")})
    return out


# ---------------------------------------------------------------- quartier d'affaires
def skyline(city, b):
    """Gratte-ciel au-delà de la ville, du côté demandé par la fiche (`props.skyline`)."""
    side = city.get("skyline", "none")
    if side == "none":
        return
    x0, y0, x1, y1 = city["bounds"]
    F, L = {"west": (Frame((x0, y1, 0), (0, -1)), y1 - y0), "east": (Frame((x1, y0, 0), (0, 1)), y1 - y0),
            "south": (Frame((x0, y0, 0), (1, 0)), x1 - x0), "north": (Frame((x1, y1, 0), (-1, 0)), x1 - x0)}[side]
    probe = F.p(L / 2, 10, 0)                                         # de quel côté s'éloigne-t-on de la ville ?
    out = 1 if not (x0 <= probe[0] <= x1 and y0 <= probe[1] <= y1) else -1
    rng = random.Random(17)
    cols = ("#b9ab94", "#8f9296", "#a08a74", "#6d7a86", "#c9c2b2", "#7c6a5c", "#59656f")

    def box(s0, s1, d0, d1, z0, z1, mat, col):
        b.box(F, s0, s1, *sorted((out * d0, out * d1)), z0, z1, mat, col)
    for row, (d, n, lo, hi) in enumerate(((95, 11, 22, 58), (190, 9, 60, 130), (330, 8, 90, 205), (520, 8, 70, 180))):
        for k in range(n):
            s = L * (-.15 + 1.3 * (k + rng.uniform(.15, .85)) / n)
            w, e, h, c = rng.uniform(24, 44), rng.uniform(24, 40), rng.uniform(lo, hi), rng.choice(cols)
            box(s - w / 2, s + w / 2, d, d + e, 0, h, "tower", c)
            box(s - w / 2 - .4, s + w / 2 + .4, d - .4, d + e + .4, h, h + 1.4, "curb", (1, 1, 1))
            if h > 70:                                                # retraits au sommet, édicule, mât
                box(s - w * .36, s + w * .36, d + e * .14, d + e * .86, h + 1.4, h + 1.4 + h * .07, "tower", c)
                box(s - w * .2, s + w * .2, d + e * .3, d + e * .7, h * 1.07 + 1.4, h * 1.07 + 7, "crown" if rng.random() < .4 else "curb", (1, 1, 1))
