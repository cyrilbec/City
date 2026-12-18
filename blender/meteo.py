"""Météos et ambiances de jour : couvert, pluie, brume du matin. « soleil » = rendu historique, rien ne change.

Choisies par `--meteo` (generate.py, build_city.py). Ce fichier pose le ciel, mouille les matériaux et ouvre les parapluies ;
la brume, la saturation et les rayures de pluie sont dans optique.py (composition de l'image).
"""
import math
import random

import bpy

import photo
import usure
from meshbuf import Frame, MeshBuf

CHOIX = ("soleil", "couvert", "pluie", "brume")
NOM = "soleil"

# Ciels couverts. Lz : luminance du zénith (éclairage) ; a : part restante à l'horizon ; kvis : fraction de cette luminance
# vue par la caméra (l'éclairage garde toute la lumière, le ciel visible reste lisible au lieu d'être blanc) ;
# amp : contraste des nuages ; rgb : teinte. dexpo : écart d'exposition avec la vue de soleil ; wb : balance des blancs.
CIEL = {
    "couvert": dict(Lz=14., a=.62, rgb=(.80, .83, .88), kvis=.40, amp=.30, dexpo=1.1, wb=6500.),
    "pluie": dict(Lz=8., a=.55, rgb=(.58, .62, .68), kvis=.5, amp=.55, dexpo=1.9, wb=6300.),
    "brume": dict(dexpo=1.1, wb=7000.),
}


def regler(nom):
    global NOM
    NOM = nom


# ------------------------------------------------------------------ ciel
def ciel(elev, azim):
    """Pose le ciel de la météo active. Renvoie ses réglages d'image (écart d'exposition, balance des blancs)."""
    sc = bpy.context.scene
    _AZ[0] = azim
    W = sc.world or bpy.data.worlds.new("World")
    sc.world = W
    W.use_nodes = True
    nt = W.node_tree
    nt.nodes.clear()
    out, bg = nt.nodes.new("ShaderNodeOutputWorld"), nt.nodes.new("ShaderNodeBackground")
    L = nt.links.new
    co, sep = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeSeparateXYZ")
    L(co.outputs["Generated"], sep.inputs[0])
    if NOM == "brume":
        hz = _brume(nt, sep, bg)
    else:
        hz = _couvert(nt, co, sep, bg, CIEL[NOM])
    L(bg.outputs[0], out.inputs[0])
    W["horizon_meteo"] = hz                                # lu par optique.horizon : couleur de la brume lointaine
    return CIEL[NOM]


def _math(nt, op, a, b=None, c=None):
    m = nt.nodes.new("ShaderNodeMath")
    m.operation = op
    for i, v in enumerate((a, b, c)):
        if isinstance(v, (int, float)):
            m.inputs[i].default_value = v
        elif v is not None:
            nt.links.new(v, m.inputs[i])
    return m.outputs[0]


def _couvert(nt, co, sep, bg, P):
    """Voûte grise : CIE « overcast » adoucie (plus claire au zénith), nuages en plafond plat, ciel vu plus sombre que celui qui éclaire."""
    L = nt.links.new
    z = _math(nt, "MAXIMUM", sep.outputs[2], 0.)
    prof = _math(nt, "MULTIPLY_ADD", _math(nt, "POWER", z, .6), 1. - P["a"], P["a"])
    # nuages : bruit projeté sur un plafond plat, estompé vers l'horizon
    cmb = nt.nodes.new("ShaderNodeCombineXYZ")
    h = _math(nt, "MAXIMUM", sep.outputs[2], .05)
    for i in range(3):
        L(h, cmb.inputs[i])
    div = nt.nodes.new("ShaderNodeVectorMath")
    div.operation = "DIVIDE"
    L(co.outputs["Generated"], div.inputs[0]); L(cmb.outputs[0], div.inputs[1])
    no = nt.nodes.new("ShaderNodeTexNoise")
    L(div.outputs[0], no.inputs["Vector"])
    for k, v in (("Scale", 1.6), ("Detail", 9), ("Roughness", .6), ("Distortion", .5)):
        no.inputs[k].default_value = v
    lo = nt.nodes.new("ShaderNodeMapRange")
    L(no.outputs[0], lo.inputs[0])
    lo.inputs[1].default_value, lo.inputs[2].default_value = .3, .7
    lo.inputs[3].default_value, lo.inputs[4].default_value = 1., 1. - P["amp"]
    fade = nt.nodes.new("ShaderNodeMapRange")
    L(sep.outputs[2], fade.inputs[0])
    fade.inputs[1].default_value, fade.inputs[2].default_value = .03, .35
    fade.inputs[3].default_value, fade.inputs[4].default_value = 1., 0.
    # 1 - fade * (1 - lo) : nuages visibles surtout haut dans le ciel
    nuage = _math(nt, "SUBTRACT", 1., _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", 1., lo.outputs[0]), _math(nt, "SUBTRACT", 1., fade.outputs[0])))
    lum = _math(nt, "MULTIPLY", prof, nuage)
    rgb = nt.nodes.new("ShaderNodeVectorMath")
    rgb.operation = "SCALE"
    rgb.inputs[0].default_value = P["rgb"]
    L(_math(nt, "MULTIPLY", lum, P["Lz"]), rgb.inputs["Scale"])
    L(rgb.outputs[0], bg.inputs[0])
    lp = nt.nodes.new("ShaderNodeLightPath")
    vis = nt.nodes.new("ShaderNodeMapRange")
    L(lp.outputs["Is Camera Ray"], vis.inputs[0])
    vis.inputs[3].default_value, vis.inputs[4].default_value = 1., P["kvis"]
    L(vis.outputs[0], bg.inputs["Strength"])
    return tuple(c * P["Lz"] * P["a"] * P["kvis"] * (1 - P["amp"] * .1) for c in P["rgb"])


def _brume(nt, sep, bg):
    """Matin moite : soleil bas et voilé dans un ciel laiteux, plus clair et plus chaud vers l'horizon."""
    L = nt.links.new
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_elevation = math.radians(9.)
    sky.sun_rotation = math.radians(90 - _AZ[0])
    sky.sun_size = math.radians(3.)                         # disque étalé : ombres douces
    sky.sun_intensity = .55
    sky.aerosol_density = 7.
    lait = (6.2, 6.3, 6.4, 1.)
    fac = nt.nodes.new("ShaderNodeMapRange")                # laiteux surtout bas : 0,92 à l'horizon, 0,45 au zénith
    L(sep.outputs[2], fac.inputs[0])
    fac.inputs[1].default_value, fac.inputs[2].default_value = 0., .8
    fac.inputs[3].default_value, fac.inputs[4].default_value = .92, .45
    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    L(fac.outputs[0], mx.inputs[0]); L(sky.outputs[0], mx.inputs[6])
    mx.inputs[7].default_value = lait
    L(mx.outputs[2], bg.inputs[0])
    return tuple(.92 * a + .08 * b for a, b in zip(lait[:3], (3., 3., 3.)))


_AZ = [-143.]                                              # azimut du soleil de la vue en cours : celui de la brume vient du même côté


# ------------------------------------------------------------------ sols et murs mouillés
def _mouille(orig):
    def wet_ground(n, col, rough, night, amount=1., pools=(.47, .66)):
        # le sol mouillé « de nuit » (reflets étirés, flaques sombres) sert aussi sous la pluie ; flaques un peu plus étendues
        return orig(n, col, rough, True, 1. if amount > .35 else .7, (pools[0] - .05, pools[1] - .04))
    return wet_ground


def mouiller_sol():
    """À appeler avant photo.apply_materials et usure.materials_for : sous la pluie, le sol photo prend l'aspect mouillé."""
    if NOM == "pluie":
        photo.wet_ground = usure.wet_ground = _mouille(photo.wet_ground)


def _principled(mat):
    return [n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"] if mat.use_nodes and mat.node_tree else []


def _facteur(nt, sock, k, kind):
    """Multiplie l'entrée `sock` (couleur ou valeur) par k, sans en changer la source."""
    if sock.is_linked:
        src = sock.links[0].from_socket
        if kind == "col":
            m = nt.nodes.new("ShaderNodeMix")
            m.data_type, m.blend_type = "RGBA", "MULTIPLY"
            m.inputs[0].default_value = 1.
            m.inputs[7].default_value = (*k, 1.)
            nt.links.new(src, m.inputs[6]); nt.links.new(m.outputs[2], sock)
        else:
            m = nt.nodes.new("ShaderNodeMath")
            m.operation, m.use_clamp = "MULTIPLY", True
            m.inputs[1].default_value = k
            nt.links.new(src, m.inputs[0]); nt.links.new(m.outputs[0], sock)
    elif kind == "col":
        v = sock.default_value
        sock.default_value = (v[0] * k[0], v[1] * k[1], v[2] * k[2], v[3])
    else:
        sock.default_value = min(1., sock.default_value * k)


MURS = ("stucco", "stucco_clean", "brick", "stone", "stone_smooth", "rock", "wood", "planks", "beam", "timber", "trim", "trimc", "paint",
        "roof", "slate", "roof_flat", "curb", "aggregate", "grass", "iron", "ironp", "bark", "palmbark")
SOLS = ("asphalt", "sidewalk", "flagstone", "brickpave", "w_sw_conc", "w_sw_new", "w_sw_crack", "w_sw_brick", "w_sw_flag", "w_patch")


def humidifier(real):
    """Pluie : murs, toits et feuillages plus sombres et plus saturés, légèrement vernis par l'eau. Sans assets, le sol reçoit aussi flaques et reflets."""
    if NOM != "pluie":
        return
    for name in MURS:
        mat = bpy.data.materials.get(name)
        for p in _principled(mat) if mat else ():
            nt = mat.node_tree
            _facteur(nt, p.inputs["Base Color"], (.68, .64, .62) if name != "grass" else (.8, .85, .75), "col")
            _facteur(nt, p.inputs["Roughness"], .72, "val")
            if not p.inputs["Coat Weight"].is_linked and p.inputs["Coat Weight"].default_value < .3 and name not in ("grass", "bark", "palmbark"):
                p.inputs["Coat Weight"].default_value, p.inputs["Coat Roughness"].default_value = .3, .12
    if not real:
        for name in SOLS:
            mat = bpy.data.materials.get(name)
            for p in _principled(mat) if mat else ():
                _flaques(mat.node_tree, p)


def _flaques(nt, p):
    """Version calculée du sol mouillé : plaques sombres et flaques lisses, d'après la position (mêmes bruits pour tous les sols)."""
    N, L = nt.nodes.new, nt.links.new
    pos = N("ShaderNodeNewGeometry")

    def masque(echelle, a, b):
        no = N("ShaderNodeTexNoise")
        no.inputs["Scale"].default_value, no.inputs["Detail"].default_value = echelle, 5.
        L(pos.outputs["Position"], no.inputs["Vector"])
        mr = N("ShaderNodeMapRange")
        L(no.outputs[0], mr.inputs[0])
        mr.inputs[1].default_value, mr.inputs[2].default_value = a, b
        return mr.outputs[0]

    humide, flaque = masque(.13, .42, .6), masque(.2, .5, .62)
    c = p.inputs["Base Color"]
    if c.is_linked:
        src = c.links[0].from_socket
    else:
        src = None
    mx = N("ShaderNodeMix")
    mx.data_type = "RGBA"
    L(humide, mx.inputs[0])
    if src:
        L(src, mx.inputs[6])
        dk = N("ShaderNodeMix")
        dk.data_type, dk.blend_type = "RGBA", "MULTIPLY"
        dk.inputs[0].default_value, dk.inputs[7].default_value = 1., (.45, .43, .42, 1.)
        L(src, dk.inputs[6])
        L(dk.outputs[2], mx.inputs[7])
    else:
        v = c.default_value
        mx.inputs[6].default_value = v
        mx.inputs[7].default_value = (v[0] * .45, v[1] * .43, v[2] * .42, 1.)
    L(mx.outputs[2], c)
    r = p.inputs["Roughness"]
    rm = N("ShaderNodeMix")
    rm.data_type = "FLOAT"
    L(flaque, rm.inputs[0])
    if r.is_linked:
        L(r.links[0].from_socket, rm.inputs[2])
    else:
        rm.inputs[2].default_value = r.default_value
    rm.inputs[3].default_value = .06
    L(rm.outputs[0], r)


# ------------------------------------------------------------------ parapluies
COULEURS = ((.02, .02, .022), (.03, .04, .12), (.02, .07, .04), (.3, .02, .03), (.1, .1, .11), (.5, .08, .05), (.55, .5, .12), (.05, .06, .09))


def parapluie():
    """Dôme à huit pans, manche tenu à 1,15 m ; le centre de la toile est décalé du manche, au-dessus de la tête (origine : le passant)."""
    b = MeshBuf()
    F = Frame((0, 0, 0), (1, 0))
    cx, cy, cs = 0., .05, 8
    pt = lambda r, z, k: F.p(cx + r * math.cos(2 * math.pi * k / cs), cy + r * math.sin(2 * math.pi * k / cs), z)
    for k in range(cs):
        b.face([pt(0, 2.34, 0), pt(.34, 2.25, k), pt(.34, 2.25, k + 1)], "cloth", smooth=False)
        b.face([pt(.34, 2.25, k), pt(.62, 2.04, k), pt(.62, 2.04, k + 1), pt(.34, 2.25, k + 1)], "cloth", smooth=False)
        # bord festonné, ourlet sous la toile
        b.face([pt(.62, 2.04, k + 1), pt(.62, 2.04, k), pt(.6, 2.0, k + .5)], "cloth")
    b.tube([F.p(.22, .1, 1.15), F.p(.22, .1, 2.22)], .009, "iron", n=4)
    b.tube([F.p(.22, .1, 2.22), F.p(cx, cy, 2.34)], .006, "iron", n=3)
    b.tube([F.p(.22, .1, 1.15), F.p(.2, .06, 1.08), F.p(.15, .04, 1.1)], .012, "iron", n=4)       # crochet de la poignée
    return b


def modules_for(pts):
    return {"parapluie": parapluie()} if "parapluie" in pts else {}


def ouvrir_parapluies(inst, part=.5):
    """Sous la pluie, une partie des passants (debout ou en marche) tient un parapluie. Tirage à graine propre."""
    if NOM != "pluie":
        return 0
    rng = random.Random(8841)
    n = 0
    for k in [k for k in inst.pts if k.startswith(("marche", "debout"))]:
        for row in list(inst.pts[k]):
            if rng.random() < part:
                x, y, z, rot, s = row[0], row[1], row[2], row[3], row[4]
                inst.add("parapluie", (x, y, z), rot + rng.choice((0., math.pi)) + rng.uniform(-.3, .3), s, tint=rng.choice(COULEURS))
                n += 1
    return n
