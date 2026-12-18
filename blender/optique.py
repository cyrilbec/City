"""Optique d'appareil photo : brume selon la distance, halos, vignettage, grain, profondeur de champ.
Pas de distorsion ni d'aberration chromatique : CompositorNodeLensdist rééchantillonne et divise la netteté par deux."""
import math

import bpy
import numpy as np
from mathutils import Vector

import night as nuit

RUE = {"rue", "angle", "nuit", "nuit_place", "artistes", "orleans"}   # vues à hauteur d'homme : profondeur de champ
AOV, DEBUT = "brume", 100.                                            # nom de la passe ; distance où commence la brume (m)
DEFAUT = (6.6, 7.4, 8.4)                                              # horizon du ciel calculé, de jour : valeur de HAZE dans build_city.py

# météo (voir meteo.py) : "soleil" = rendu historique, rien ne change
METEO, EAU = "soleil", None
BRUME = {"soleil": (DEBUT, 6000., 4500.), "couvert": (100., 3200., 3200.),           # début (m), longueur de jour, de nuit
         "pluie": (40., 1100., 1100.), "brume": (20., 520., 520.)}
SATURATION = {"couvert": 1.22, "pluie": 1.12, "brume": .86}                           # compositeur, avant la courbe de rendu


def regler(meteo, city=None):
    """Choisit la météo de l'image ; city sert à repérer le fleuve (la brume y est plus dense)."""
    global METEO, EAU
    METEO = meteo
    w = (city or {}).get("water")
    EAU = (min(p[0] for p in w), min(p[1] for p in w), max(p[0] for p in w), max(p[1] for p in w)) if w else None


_PX = {}


def horizon(night, cam):
    """Couleur du ciel près de l'horizon dans le champ de la caméra, en lumière linéaire de la scène (celle de la brume lointaine)."""
    if night in nuit.SKIES:
        c0, c1 = nuit.SKIES[night][:2]                 # l'horizon est à z = 0 dans le dégradé : mélange du bas et du suivant
        return tuple(.6 * a + .4 * b for a, b in zip(c0, c1))
    W = bpy.context.scene.world
    if W and "horizon_meteo" in W:                     # ciel de météo (meteo.ciel) : couleur vue de la caméra à l'horizon
        return tuple(W["horizon_meteo"])
    nt = W.node_tree if W else None
    env = next((n for n in nt.nodes if n.type == "TEX_ENVIRONMENT" and n.image), None) if nt else None
    if not env:
        return DEFAUT
    im = env.image
    w, h = im.size
    if im.name not in _PX:
        px = np.empty(w * h * 4, np.float32)
        im.pixels.foreach_get(px)
        _PX[im.name] = px.reshape(h, w, 4)[:, :, :3]
    f = cam.matrix_world.to_3x3() @ Vector((0, 0, -1))
    mp = next((n for n in nt.nodes if n.type == "MAPPING"), None)
    az = math.degrees(math.atan2(f.y, f.x)) + 180. + (math.degrees(mp.inputs["Rotation"].default_value[2]) if mp else 0.)
    # +180 : vérifié sur un rendu, le soleil du ciel photographié est bien à l'azimut demandé à photo.sky
    # équirectangulaire de Blender : u = 1 - azimut / 360 ; v = 0,5 + élévation / 180 (rangée 0 en bas)
    cols = (((1 - (az + np.linspace(-30, 30, 61)) / 360) % 1) * w).astype(int) % w
    band = _PX[im.name][int(h * (.5 + .1 / 180)):int(h * (.5 + 1.2 / 180) + 1)][:, cols]
    return tuple(float(x) for x in np.median(band.reshape(-1, 3), axis=0))


def lumineux(nt):
    n = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    e = n and n.inputs["Emission Strength"]
    return bool(e and (e.is_linked or e.default_value > 0)) or any(n.type == "EMISSION" for n in nt.nodes)


def allonger(g, d):
    """Distance de vue multipliée par 1 + 1 (près du fleuve) + 0,35 (près du sol) : brume du matin."""
    N, L = g.nodes.new, g.links.new

    def m(op, a, b=None):
        n = N("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            elif v is not None:
                L(v, n.inputs[i])
        return n.outputs[0]

    pos = N("ShaderNodeNewGeometry")
    sep = N("ShaderNodeSeparateXYZ")
    L(pos.outputs["Position"], sep.inputs[0])
    haut = N("ShaderNodeMapRange")                       # 1 sous 3 m, 0 au-dessus de 40 m
    haut.interpolation_type = "SMOOTHSTEP"
    L(sep.outputs[2], haut.inputs[0])
    for i, v in ((1, 3.), (2, 40.), (3, 1.), (4, 0.)):
        haut.inputs[i].default_value = v
    k = m("ADD", 1., m("MULTIPLY", haut.outputs[0], .35))
    if EAU:
        x0, y0, x1, y1 = EAU
        dx = m("MAXIMUM", m("MAXIMUM", m("SUBTRACT", x0, sep.outputs[0]), m("SUBTRACT", sep.outputs[0], x1)), 0.)
        dy = m("MAXIMUM", m("MAXIMUM", m("SUBTRACT", y0, sep.outputs[1]), m("SUBTRACT", sep.outputs[1], y1)), 0.)
        dist = m("SQRT", m("ADD", m("MULTIPLY", dx, dx), m("MULTIPLY", dy, dy)))
        eau = N("ShaderNodeMapRange")                    # 1 au bord de l'eau, 0 à 450 m
        eau.interpolation_type = "SMOOTHSTEP"
        L(dist, eau.inputs[0])
        for i, v in ((1, 0.), (2, 450.), (3, 1.), (4, 0.)):
            eau.inputs[i].default_value = v
        k = m("ADD", k, m("MULTIPLY", eau.outputs[0], 1.))
    return m("MULTIPLY", d, k)


def brume(night):
    """Passe AOV « brume », écrite par chaque matériau : 1 - exp(-(d - DEBUT) / L), puis 1 au-delà de 4 km.

    Les passes Depth et Mist mêlent ciel et bâti sur les contours et y laissent un liseré : ne pas y revenir."""
    vl = bpy.context.scene.view_layers[0]
    if AOV not in vl.aovs:
        v = vl.aovs.add()
        v.name, v.type = AOV, "VALUE"
    g = bpy.data.node_groups.get("brume_part")
    if not g:
        g = bpy.data.node_groups.new("brume_part", "ShaderNodeTree")
        g.interface.new_socket("part", in_out="OUTPUT", socket_type="NodeSocketFloat")
        N, L = g.nodes.new, g.links.new
        cam, far, out = N("ShaderNodeCameraData"), N("ShaderNodeMapRange"), N("NodeGroupOutput")
        far.interpolation_type = "SMOOTHSTEP"
        for i, v in ((1, 1200.), (2, 4000.), (3, 1.), (4, 0.)):
            far.inputs[i].default_value = v
        L(cam.outputs["View Distance"], far.inputs[0])
        x = cam.outputs["View Distance"]
        if METEO == "brume":                             # brume plus dense au ras du sol et côté fleuve : la distance est « allongée »
            x = allonger(g, x)
        for op, v in (("SUBTRACT", BRUME[METEO][0]), ("MAXIMUM", 0.), ("DIVIDE", -6000.), ("EXPONENT", None), ("MULTIPLY", far.outputs[0])):
            m = N("ShaderNodeMath")
            m.operation = op
            if op == "DIVIDE":
                m.name = "longueur"
            L(x, m.inputs[0])
            if isinstance(v, float):
                m.inputs[1].default_value = v
            elif v:
                L(v, m.inputs[1])
            x = m.outputs[0]
        m = N("ShaderNodeMath")
        m.operation, m.inputs[0].default_value = "SUBTRACT", 1.
        L(x, m.inputs[1])
        L(m.outputs[0], out.inputs[0])
    g.nodes["longueur"].inputs[1].default_value = -BRUME[METEO][2 if night else 1]
    for mat in bpy.data.materials:
        nt = mat.node_tree
        if not nt or not nt.nodes or any(n.type == "OUTPUT_AOV" and n.aov_name == AOV for n in nt.nodes):
            continue
        if lumineux(nt):
            if mat.name != "tower":                      # une passe AOV dans une source échantillonnée fait planter Cycles (GPU)
                continue
            mat.cycles.emission_sampling = "NONE"
        p, o = nt.nodes.new("ShaderNodeGroup"), nt.nodes.new("ShaderNodeOutputAOV")
        p.node_tree, o.aov_name = g, AOV
        nt.links.new(p.outputs[0], o.inputs["Value"])


def traits(N, L, math_, co, cols, rows, seuil, ang):
    """Champ de traits obliques (0 à 1) : cellules étroites et hautes, tirées au hasard, tournées de `ang` degrés.
    Les coordonnées sont normalisées : même densité quelle que soit la résolution."""
    xyz = N("ShaderNodeSeparateXYZ")
    L(co.outputs["Normalized"], xyz.inputs[0])
    x = math_("MULTIPLY", xyz.outputs[0], 16 / 9)
    y = xyz.outputs[1]
    a = math.radians(ang)
    xr = math_("ADD", math_("MULTIPLY", x, math.cos(a)), math_("MULTIPLY", y, -math.sin(a)))
    yr = math_("ADD", math_("MULTIPLY", x, math.sin(a)), math_("MULTIPLY", y, math.cos(a)))
    cx = math_("MULTIPLY", xr, cols)
    col = math_("FLOOR", cx)

    def hasard(a_, b_, w):
        c = N("ShaderNodeCombineXYZ")
        L(a_, c.inputs[0])
        L(b_, c.inputs[1])
        c.inputs[2].default_value = w
        n = N("ShaderNodeTexWhiteNoise")
        n.noise_dimensions = "3D"
        L(c.outputs[0], n.inputs["Vector"])
        return n.outputs["Value"]

    dec = hasard(col, col, 3.1)                            # décalage vertical propre à la colonne
    cy = math_("ADD", math_("MULTIPLY", yr, rows), math_("MULTIPLY", dec, 40.))
    row = math_("FLOOR", cy)
    r = hasard(col, row, 7.7)
    present = math_("GREATER_THAN", r, seuil)
    fy = math_("SUBTRACT", cy, row)
    fx = math_("SUBTRACT", cx, col)
    px = math_("POWER", math_("SUBTRACT", 1., math_("MULTIPLY", math_("ABSOLUTE", math_("SUBTRACT", fx, .5)), 2.)), 2.5)   # 1 au centre de la colonne
    py = math_("SINE", math_("MULTIPLY", fy, math.pi))                                                                        # fondu aux deux bouts
    vif = math_("ADD", .4, math_("MULTIPLY", math_("SUBTRACT", r, seuil), .6 / (1 - seuil)))      # intensité variable d'un trait à l'autre
    return math_("MULTIPLY", math_("MULTIPLY", present, px), math_("MULTIPLY", py, vif))


def ajouter(N, L, math_, mix, img, hz, cols, rows, seuil, force, ang):
    co = N("CompositorNodeImageCoordinates")
    L(img, co.inputs["Image"])                             # sans image en entrée le nœud ne connaît pas la taille de l'image : coordonnées constantes
    t = traits(N, L, math_, co, cols, rows, seuil, ang)
    c = N("ShaderNodeCombineXYZ")
    for i in range(3):
        L(math_("MULTIPLY", t, force * hz[i]), c.inputs[i])
    return mix(1., img, c.outputs[0], "ADD")


def groupe(night, cam):
    """Groupe de nœuds de composition : brume, halos, vignettage, grain."""
    sc = bpy.context.scene
    sc.compositing_node_group = None
    if "optique" in bpy.data.node_groups:
        bpy.data.node_groups.remove(bpy.data.node_groups["optique"])
    ng = bpy.data.node_groups.new("optique", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    N, L = ng.nodes.new, ng.links.new

    def math_(op, a, b=None, clamp=False):
        m = N("ShaderNodeMath")
        m.operation, m.use_clamp = op, clamp
        for i, x in enumerate((a, b)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                m.inputs[i].default_value = x
            else:
                L(x, m.inputs[i])
        return m.outputs[0]

    def mix(fac, a, b, blend="MIX"):
        m = N("ShaderNodeMix")
        m.data_type, m.blend_type = "RGBA", blend
        if isinstance(fac, (int, float)):
            m.inputs[0].default_value = fac
        else:
            L(fac, m.inputs[0])
        for i, x in ((6, a), (7, b)):
            if isinstance(x, tuple):
                m.inputs[i].default_value = (*x, 1)
            else:
                L(x, m.inputs[i])
        return m.outputs[2]

    rl, out = N("CompositorNodeRLayers"), N("NodeGroupOutput")
    img = rl.outputs["Image"]
    # brume : part calculée dans les matériaux (voir brume), donc juste aussi sur les contours ; le ciel n'en reçoit pas
    f = math_("ADD", rl.outputs[AOV], 0., True)
    hz = horizon(night, cam)
    img = mix(f, img, hz)
    if METEO in SATURATION and not night:                  # ciel couvert : couleurs plus profondes ; brume : plus pâles
        hs = N("CompositorNodeHueSat")
        hs.inputs["Saturation"].default_value = SATURATION[METEO]
        L(img, hs.inputs["Image"])
        img = hs.outputs["Image"]
    # halos
    if night:
        for kind, thr, power, size in (("Bloom", 2.5, .22, .42), ("Streaks", 14., .07, .3)):
            g = N("CompositorNodeGlare")
            for k, v in (("Type", kind), ("Quality", "High"), ("Threshold", thr), ("Strength", power), ("Size", size), ("Streaks", 8), ("Streaks Angle", math.radians(11)), ("Fade", .86), ("Color Modulation", .05)):
                g.inputs[k].default_value = v
            g.inputs["Clamp"].default_value, g.inputs["Maximum"].default_value = True, 60.
            L(img, g.inputs["Image"])
            img = g.outputs["Image"]
    else:                                                  # léger voile sur les hautes lumières
        g = N("CompositorNodeGlare")
        for k, v in (("Type", "Bloom"), ("Quality", "High"), ("Threshold", 3.), ("Strength", .1), ("Size", .35), ("Smoothness", .5)):
            g.inputs[k].default_value = v
        g.inputs["Clamp"].default_value, g.inputs["Maximum"].default_value = True, 30.
        L(img, g.inputs["Image"])
        img = g.outputs["Image"]
    if METEO == "pluie":                                   # rayures de pluie : couches de traits fins, plus nombreux et plus pâles au loin
        for cols, rows, seuil, force, ang in ((105, 4.5, .955, .11, 7.), (190, 8., .935, .07, 8.5), (330, 15., .92, .045, 9.5)):
            img = ajouter(N, L, math_, mix, img, hz, cols, rows, seuil, force, ang)
    # vignettage : -12 % dans les angles, nul au centre
    co = N("CompositorNodeImageCoordinates")
    L(img, co.inputs["Image"])                             # sans image, coordonnées constantes : ni vignettage ni grain
    xyz = N("ShaderNodeSeparateXYZ")
    L(co.outputs["Normalized"], xyz.inputs[0])
    dx, dy = (math_("MULTIPLY", math_("SUBTRACT", xyz.outputs[i], .5), 2.) for i in (0, 1))
    t = math_("MULTIPLY", math_("ADD", math_("MULTIPLY", dx, dx), math_("MULTIPLY", dy, dy)), .5)
    v = math_("SUBTRACT", 1., math_("MULTIPLY", math_("MULTIPLY", t, t), .12))
    cv = N("ShaderNodeCombineXYZ")
    for i in range(3):
        L(v, cv.inputs[i])
    img = mix(1., img, cv.outputs[0], "MULTIPLY")
    # grain fin
    wn = N("ShaderNodeTexWhiteNoise")
    L(co.outputs["Pixel"], wn.inputs["Vector"])
    gr = math_("ADD", 1., math_("MULTIPLY", math_("SUBTRACT", wn.outputs["Value"], .5), .05))
    cg = N("ShaderNodeCombineXYZ")
    for i in range(3):
        L(gr, cg.inputs[i])
    img = mix(1., img, cg.outputs[0], "MULTIPLY")
    L(img, out.inputs[0])
    sc.compositing_node_group = ng


def apply(name, night, cam):
    """Réglages d'image du point de vue `name`. night : False ou nom du ciel du soir ; cam : objet caméra."""
    brume(night)
    groupe(night, cam)
    dof = cam.data.dof
    dof.use_dof = name in RUE
    if dof.use_dof:                                        # flou discret des premiers plans, rien au-delà de quelques mètres
        dof.focus_distance, dof.aperture_fstop = 9., 8. if cam.data.lens > 30 else 5.6
