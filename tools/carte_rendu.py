"""Rendu 3D de la carte du monde dans Blender (Cycles) à partir de out/carte/monde.npz et monde.json.

    blender -b --factory-startup -P tools/carte_rendu.py -- --vue relief --largeur 5120 --samples 96
    vues : relief (vue d'oiseau depuis le sud), carte (vue de dessus), fjords, rouges, brume, ville, lac, geants, delta

Écrit out/carte/brut/<vue>.exr (image linéaire, profondeur, position) et <vue>.json (points projetés pour les noms).
Ensuite : python tools/carte_habillage.py <vue>
"""
import json
import math
import random
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import carte_flore as F  # noqa: E402

DOSSIER = RACINE / "out" / "carte"
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def arg(nom, defaut):
    return ARGS[ARGS.index("--" + nom) + 1] if "--" + nom in ARGS else defaut


VUE = arg("vue", "relief")
LARGEUR = int(arg("largeur", "1920"))
SAMPLES = int(arg("samples", "32"))
T0 = time.time()
R = random.Random(5)
NP = np.random.default_rng(5)


def note(s):
    print("[rendu %6.1f s] %s" % (time.time() - T0, s), flush=True)


J = json.loads((DOSSIER / "monde.json").read_text(encoding="utf-8"))
Z = np.load(DOSSIER / "monde.npz")
H, EAU, GENRE = Z["h"], Z["eau"], Z["genre"]
NY, NX = H.shape
X0, Y0 = J["boite"][0], J["boite"][1]
PAS = J["pas"]
LIEUX = J["lieux"]

sys.path.insert(0, str(Path(__file__).resolve().parent))
from carte_vues import VUES  # noqa: E402

V = VUES[VUE]
VZ = V.get("vz", 1.15)
EA = V.get("arbre", 1.0)
PRES = "zone" in V                                       # vue rapprochée d'un haut lieu
F.FIN = PRES
F.NUIT = V.get("nuit", 0.0)


def sol0(x, y):
    i = min(max(int(round((y - Y0) / PAS)), 0), NY - 1)
    j = min(max(int(round((x - X0) / PAS)), 0), NX - 1)
    e = float(EAU[i, j])
    return float(H[i, j]) if math.isnan(e) else max(e, float(H[i, j]))


def cadrage():
    """Œil, cible (mètres réels) et azimut d'une vue rapprochée : sans relief qui masque le sujet."""
    lx, ly = LIEUX[V["lieu"]]["xy"]
    tz = sol0(lx, ly)
    az = V["az"]
    tx, ty = lx + V["vise"][0], ly + V["vise"][1]
    if V["lieu"] == "chute_voile":
        tor = np.array(J["rivieres"][0]["pts"])
        k = int(np.argmin(np.abs(tor[:, 2] - 540)))
        tx, ty, tz = tor[k, 0], tor[k, 1], 540
    if V["lieu"] == "cascade_fjord":
        tz = 40
    fixe = None
    if az == "riviere":
        gz = np.array(J["rivieres"][1]["pts"])
        k = int(np.argmin(np.hypot(gz[:, 0] - lx, gz[:, 1] - ly)))
        az = math.degrees(math.atan2(lx - gz[k, 0], ly - gz[k, 1]))
    elif az == "chenal":
        rv = np.array(J["rivieres"][2]["pts"])
        s_ = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(rv[:, :2], axis=0), axis=1))])
        sm = float(s_[np.argmin(np.hypot(rv[:, 0] - lx, rv[:, 1] - ly))])
        oeil = [np.interp(sm - 150, s_, rv[:, 0]), np.interp(sm - 150, s_, rv[:, 1])]
        vise = [np.interp(sm + 40, s_, rv[:, 0]), np.interp(sm + 40, s_, rv[:, 1])]
        tz = sol0(*vise)
        fixe = (oeil, vise)
    elif az == "allee":
        mx, my, ang = J["ville"]["maison"]
        n = (math.cos(ang), math.sin(ang))
        fixe = ([mx - n[0] * V["dist"], my - n[1] * V["dist"]], [mx, my])
        tz = sol0(mx, my)
    elif az == "rue":
        gd = np.array(J["ville"]["gd"])
        s_ = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(gd, axis=0), axis=1))])
        sm = float(s_[np.argmin(np.hypot(gd[:, 0] - lx, gd[:, 1] - ly))])
        oeil = [np.interp(sm - V["dist"], s_, gd[:, 0]), np.interp(sm - V["dist"], s_, gd[:, 1])]
        fixe = (oeil, [np.interp(sm, s_, gd[:, 0]), np.interp(sm, s_, gd[:, 1])])
    elif az == "ville":
        ang = J["ville"]["cathedrale"][2]
        az = math.degrees(math.atan2(-math.sin(ang), math.cos(ang)))
    if fixe:
        oeil, vise = fixe
        az = math.degrees(math.atan2(vise[0] - oeil[0], vise[1] - oeil[1]))
        cible = Vector((vise[0], vise[1], tz + V["vise"][2]))
        return Vector((oeil[0], oeil[1], sol0(*oeil) + V["haut"])), cible, az
    cible = Vector((tx, ty, tz + V["vise"][2]))
    for plus in (0, 14, 30, 50, 80):
        for dec in (0, 14, -14, 28, -28, 45, -45, 65, -65):
            a_ = math.radians(az + dec)
            x, y = tx - math.sin(a_) * V["dist"], ty - math.cos(a_) * V["dist"]
            z = max(sol0(x, y) + 7, tz + V["haut"]) + plus
            libre = all(sol0(x + (cible.x - x) * t, y + (cible.y - y) * t) < z + (cible.z - z) * t - 3
                        for t in np.linspace(0.03, 0.8, 40))
            if libre:
                return Vector((x, y, z)), cible, az + dec
    print("  ! sujet masqué, vue gardée telle quelle")
    a_ = math.radians(az)
    x, y = tx - math.sin(a_) * V["dist"], ty - math.cos(a_) * V["dist"]
    return Vector((x, y, max(sol0(x, y) + 40, tz + V["haut"] + 80))), cible, az


if PRES:
    OEIL, CIBLE, AZ = cadrage()
else:
    OEIL, CIBLE, AZ = None, None, V["az"]

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
principale = scene.collection
modeles = bpy.data.collections.new("modeles")
scene.collection.children.link(modeles)


def sol(x, y):
    i = min(max(int(round((y - Y0) / PAS)), 0), NY - 1)
    j = min(max(int(round((x - X0) / PAS)), 0), NX - 1)
    return float(H[i, j])


def niveau(x, y):
    i = min(max(int(round((y - Y0) / PAS)), 0), NY - 1)
    j = min(max(int(round((x - X0) / PAS)), 0), NX - 1)
    e = float(EAU[i, j])
    return float(H[i, j]) if math.isnan(e) else max(e, float(H[i, j]))


# ------------------------------------------------------------------ terrain et eau
def image(nom, rvb):
    im = bpy.data.images.new(nom, NX, NY, alpha=True)
    buf = np.ones((NY, NX, 4), np.float32)
    buf[..., :3] = rvb.astype(np.float32) / 255.0
    im.pixels.foreach_set(buf.ravel())
    im.pack()
    return im


def grille(nom, z, garder=None):
    """Maillage d'un champ de hauteurs (ligne 0 au sud). garder : cases (NY-1, NX-1) à conserver."""
    ny, nx = z.shape
    idx = np.arange(ny * nx, dtype=np.int64).reshape(ny, nx)
    q = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], axis=-1).reshape(-1, 4)
    if garder is not None:
        q = q[garder.ravel()]
    utiles, q = np.unique(q, return_inverse=True)
    q = q.reshape(-1, 4)
    iy, ix = np.divmod(utiles, nx)
    co = np.empty((len(utiles), 3), np.float32)
    co[:, 0] = X0 + ix * PAS
    co[:, 1] = Y0 + iy * PAS
    co[:, 2] = z.ravel()[utiles] * VZ
    me = bpy.data.meshes.new(nom)
    me.vertices.add(len(co))
    me.vertices.foreach_set("co", co.ravel())
    n = len(q)
    me.loops.add(n * 4)
    me.loops.foreach_set("vertex_index", q.ravel().astype(np.int32))
    me.polygons.add(n)
    me.polygons.foreach_set("loop_start", np.arange(0, n * 4, 4, dtype=np.int32))
    me.update(calc_edges=True)
    uv = me.uv_layers.new(name="uv")
    u = np.empty((len(utiles), 2), np.float32)
    u[:, 0] = (ix + 0.5) / nx
    u[:, 1] = (iy + 0.5) / ny
    uv.data.foreach_set("uv", u[q.ravel()].ravel())
    me.polygons.foreach_set("use_smooth", np.ones(n, bool))
    o = bpy.data.objects.new(nom, me)
    principale.objects.link(o)
    return o


def noeud(nt, type_, **kw):
    n = nt.nodes.new(type_)
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def mat_terrain(img, img_neige):
    """Couleur peinte + grain ; strates sur les parois ; neige selon l'altitude et la pente (au pixel)."""
    m = bpy.data.materials.new("terrain")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    L = nt.links.new

    def math_(op, a, b=None):
        n = noeud(nt, "ShaderNodeMath", operation=op)
        for k, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[k].default_value = v
            else:
                L(v, n.inputs[k])
        return n.outputs[0]

    def plage(v, a, b, c, d, lisse_=True):
        n = noeud(nt, "ShaderNodeMapRange", interpolation_type="SMOOTHSTEP" if lisse_ else "LINEAR")
        n.inputs["From Min"].default_value = a
        n.inputs["From Max"].default_value = b
        n.inputs["To Min"].default_value = c
        n.inputs["To Max"].default_value = d
        L(v, n.inputs["Value"])
        return n.outputs["Result"]

    def bruit(echelle, detail=5, rug=0.62, vec=None):
        n = noeud(nt, "ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = 1.0
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rug
        mp = noeud(nt, "ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1 / echelle[0], 1 / echelle[1], 1 / echelle[2])
        L(vec or geo.outputs["Position"], mp.inputs["Vector"])
        L(mp.outputs["Vector"], n.inputs["Vector"])
        return n.outputs["Fac"]

    def couleur(a, b, fac, mode="MIX"):
        n = noeud(nt, "ShaderNodeMix", data_type="RGBA", blend_type=mode)
        if isinstance(fac, (int, float)):
            n.inputs["Factor"].default_value = fac
        else:
            L(fac, n.inputs["Factor"])
        for nom_, v in (("A", a), ("B", b)):
            s_ = [x for x in n.inputs if x.name == nom_ and x.type == "RGBA"][0]
            if isinstance(v, tuple):
                s_.default_value = v
            else:
                L(v, s_)
        return [x for x in n.outputs if x.type == "RGBA"][0]

    out = noeud(nt, "ShaderNodeOutputMaterial")
    p = noeud(nt, "ShaderNodeBsdfPrincipled")
    tex = noeud(nt, "ShaderNodeTexImage", image=img, extension="EXTEND")
    tn = noeud(nt, "ShaderNodeTexImage", image=img_neige, extension="EXTEND")
    geo = noeud(nt, "ShaderNodeNewGeometry")
    sp = noeud(nt, "ShaderNodeSeparateXYZ")
    L(geo.outputs["Position"], sp.inputs[0])
    nz_ = noeud(nt, "ShaderNodeSeparateXYZ")
    L(geo.outputs["True Normal"], nz_.inputs[0])
    nz = nz_.outputs["Z"]
    ny = nz_.outputs["Y"]
    alt = math_("MULTIPLY", sp.outputs["Z"], 1.0 / VZ)

    # grain du sol
    grain = plage(bruit((19, 19, 19)), 0.3, 0.7, 0.8, 1.22, False)
    hsv = noeud(nt, "ShaderNodeHueSaturation")
    L(tex.outputs["Color"], hsv.inputs["Color"])
    L(grain, hsv.inputs["Value"])
    hsv.inputs["Saturation"].default_value = 1.06
    base = hsv.outputs["Color"]
    if PRES:
        g2_ = noeud(nt, "ShaderNodeHueSaturation")
        L(base, g2_.inputs["Color"])
        L(math_("MULTIPLY", plage(bruit((3.5, 3.5, 3.5), 4), 0.32, 0.68, 0.72, 1.3, False),
                plage(bruit((0.8, 0.8, 0.8), 2), 0.3, 0.7, 0.8, 1.22, False)), g2_.inputs["Value"])
        base = g2_.outputs["Color"]
    # parois : strates horizontales et coulures
    paroi = plage(nz, 0.78, 0.5, 0.0, 1.0)
    strates = plage(bruit((700, 700, 34), 4, 0.6), 0.36, 0.64, 0.62, 1.42)
    coulures = plage(bruit((45, 45, 420), 3, 0.6), 0.34, 0.66, 0.74, 1.24)
    tein = math_("MULTIPLY", strates, coulures)
    h2 = noeud(nt, "ShaderNodeHueSaturation")
    L(base, h2.inputs["Color"])
    L(tein, h2.inputs["Value"])
    base = couleur(base, h2.outputs["Color"], paroi)
    # bancs de roche des terres rouges et des gorges, suivant l'altitude
    canaux = noeud(nt, "ShaderNodeSeparateColor")
    L(tn.outputs["Color"], canaux.inputs[0])
    for canal, teintes in ((1, ((148, 58, 36), (196, 94, 48), (222, 142, 78), (164, 68, 42), (236, 178, 112), (182, 80, 46),
                                (118, 46, 32), (210, 112, 56))),
                           (2, ((150, 100, 62), (190, 142, 90), (214, 176, 118), (166, 114, 72), (230, 200, 146), (172, 120, 76),
                                (126, 86, 58), (200, 150, 96)))):
        ra = noeud(nt, "ShaderNodeValToRGB")
        ra.color_ramp.interpolation = "CONSTANT"
        e = ra.color_ramp.elements
        e[0].position, e[0].color = 0.0, F.lin(teintes[0])
        e[1].position, e[1].color = 0.125, F.lin(teintes[1])
        for i_ in range(2, 8):
            e.new(i_ / 8).color = F.lin(teintes[i_])
        L(plage(bruit((900, 900, 46), 6, 0.6), 0.3, 0.7, 0.0, 1.0, False), ra.inputs["Fac"])
        hs = noeud(nt, "ShaderNodeHueSaturation")
        L(ra.outputs["Color"], hs.inputs["Color"])
        L(math_("MULTIPLY", coulures, grain), hs.inputs["Value"])
        base = couleur(base, hs.outputs["Color"], math_("MULTIPLY", paroi, math_("MULTIPLY", canaux.outputs[canal], 0.9)))
    # neige : limite d'altitude (texture) et tenue sur la pente
    limite = math_("MULTIPLY", canaux.outputs[0], 4000.0)
    irr = math_("ADD", plage(bruit((420, 420, 420), 6, 0.68), 0.25, 0.75, -250, 250, False),
                plage(bruit((55, 55, 240), 3, 0.6), 0.3, 0.7, -130, 130, False))
    nord = math_("MULTIPLY", ny, 170.0)
    d_alt = math_("ADD", math_("ADD", math_("SUBTRACT", alt, limite), irr), nord)
    par_alt = plage(d_alt, -70, 110, 0.0, 1.0)
    nzb = math_("ADD", nz, plage(bruit((130, 130, 300), 4, 0.65), 0.25, 0.75, -0.22, 0.22, False))
    tenue = plage(nzb, 0.36, 0.56, 0.0, 1.0)
    cime = plage(d_alt, 450, 800, 0.0, 0.55)
    neige = math_("MULTIPLY", par_alt, math_("MINIMUM", math_("ADD", tenue, cime), 1.0))
    blanc = couleur(F.lin((236, 241, 250)), F.lin((250, 250, 250)), bruit((300, 300, 300), 3))
    base = couleur(base, blanc, neige)
    L(base, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.92
    p.inputs["Specular IOR Level"].default_value = 0.12
    bump = noeud(nt, "ShaderNodeBump")
    bump.inputs["Distance"].default_value = 3.5 if PRES else 4.5
    relief = math_("ADD", bruit((42, 42, 42), 4), math_("MULTIPLY", bruit((110, 110, 45), 3), paroi))
    if PRES:
        relief = math_("ADD", math_("MULTIPLY", relief, 0.6), math_("ADD", math_("MULTIPLY", bruit((7, 7, 7), 5), 0.5),
                       math_("MULTIPLY", math_("MULTIPLY", bruit((22, 22, 9), 4), paroi), 1.6)))
    L(relief, bump.inputs["Height"])
    L(plage(neige, 0, 1, 0.6, 0.14, False), bump.inputs["Strength"])
    L(bump.outputs["Normal"], p.inputs["Normal"])
    L(p.outputs["BSDF"], out.inputs["Surface"])
    return m


def mat_eau(img, nom="eau", rug=0.06, houle=0.35):
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = noeud(nt, "ShaderNodeOutputMaterial")
    p = noeud(nt, "ShaderNodeBsdfPrincipled")
    if img is None:
        p.inputs["Base Color"].default_value = F.lin((8, 32, 64))
    else:
        tex = noeud(nt, "ShaderNodeTexImage", image=img, extension="EXTEND")
        nt.links.new(tex.outputs["Color"], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = rug
    p.inputs["IOR"].default_value = 1.33
    p.inputs["Specular IOR Level"].default_value = 0.5
    geo = noeud(nt, "ShaderNodeNewGeometry")
    mp = noeud(nt, "ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / 60.0, 1 / 34.0, 1 / 60.0)
    nt.links.new(geo.outputs["Position"], mp.inputs["Vector"])
    b = noeud(nt, "ShaderNodeTexNoise")
    b.inputs["Scale"].default_value = 1.0
    b.inputs["Detail"].default_value = 3
    nt.links.new(mp.outputs["Vector"], b.inputs["Vector"])
    bump = noeud(nt, "ShaderNodeBump")
    bump.inputs["Strength"].default_value = houle
    bump.inputs["Distance"].default_value = 3.0
    nt.links.new(b.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], p.inputs["Normal"])
    nt.links.new(p.outputs["BSDF"], out.inputs["Surface"])
    return m


note("terrain")
img_sol = image("sol", Z["sol"])
img_neige = image("neige", Z["neige"])  # altitude limite / 4000
img_neige.colorspace_settings.name = "Non-Color"
img_eau = image("ceau", Z["ceau"])
terrain = grille("terrain", H)
terrain.data.materials.append(mat_terrain(img_sol, img_neige))


# eau : le niveau est prolongé d'une case sous les berges
mouille = ~np.isnan(EAU)
niv = np.where(mouille, EAU, 0).astype(np.float32)
for _ in range(2):
    s = np.zeros_like(niv)
    n = np.zeros_like(niv)
    for axe, d in ((0, 1), (0, -1), (1, 1), (1, -1)):
        m_ = np.roll(mouille, d, axe)
        s += np.where(m_, np.roll(niv, d, axe), 0)
        n += m_
    neuf = ~mouille & (n > 0)
    niv = np.where(neuf, s / np.maximum(n, 1), niv)
    mouille = mouille | neuf
garder = mouille[:-1, :-1] | mouille[1:, :-1] | mouille[:-1, 1:] | mouille[1:, 1:]
niv = np.where(mouille, niv, H - 2).astype(np.float32)
eau = grille("eau", niv, garder)
eau.data.materials.append(mat_eau(img_eau, rug=0.025 if PRES else 0.06, houle=V.get("houle", 0.22 if PRES else 0.35)))
# l'océan continue au-delà de la carte
me = bpy.data.meshes.new("ocean")
L = 90000
x1, y1 = X0 + (NX - 1) * PAS, Y0 + (NY - 1) * PAS
me.from_pydata([(-L, -L, -0.6), (L, -L, -0.6), (L, L, -0.6), (-L, L, -0.6), (X0 + 4, Y0 + 4, -0.6), (x1 - 4, Y0 + 4, -0.6),
                (x1 - 4, y1 - 4, -0.6), (X0 + 4, y1 - 4, -0.6)], [],
               [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
o = bpy.data.objects.new("ocean", me)
principale.objects.link(o)
me.materials.append(mat_eau(None, "large"))

# ------------------------------------------------------------------ végétation
note("végétation")
obj_esp = F.especes(modeles)


def instances(nom, objet, pos, rot, ech):
    """Instances d'un objet sur des points (nœuds de géométrie)."""
    n = len(pos)
    me = bpy.data.meshes.new(nom)
    me.vertices.add(n)
    me.vertices.foreach_set("co", np.asarray(pos, np.float32).ravel())
    me.attributes.new("rot", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.asarray(rot, np.float32).ravel())
    me.attributes.new("ech", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.asarray(ech, np.float32).ravel())
    me.update()
    o = bpy.data.objects.new(nom, me)
    principale.objects.link(o)
    ng = bpy.data.node_groups.new("inst_" + nom, "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    gi = ng.nodes.new("NodeGroupInput")
    go = ng.nodes.new("NodeGroupOutput")
    iop = ng.nodes.new("GeometryNodeInstanceOnPoints")
    oi = ng.nodes.new("GeometryNodeObjectInfo")
    oi.inputs["Object"].default_value = objet
    ar = ng.nodes.new("GeometryNodeInputNamedAttribute")
    ar.data_type = "FLOAT_VECTOR"
    ar.inputs["Name"].default_value = "rot"
    ae = ng.nodes.new("GeometryNodeInputNamedAttribute")
    ae.data_type = "FLOAT_VECTOR"
    ae.inputs["Name"].default_value = "ech"
    er = ng.nodes.new("FunctionNodeEulerToRotation")
    ng.links.new(gi.outputs[0], iop.inputs["Points"])
    ng.links.new(oi.outputs["Geometry"], iop.inputs["Instance"])
    ng.links.new(ar.outputs["Attribute"], er.inputs["Euler"])
    ng.links.new(er.outputs["Rotation"], iop.inputs["Rotation"])
    ng.links.new(ae.outputs["Attribute"], iop.inputs["Scale"])
    ng.links.new(iop.outputs["Instances"], go.inputs[0])
    mod = o.modifiers.new("inst", "NODES")
    mod.node_group = ng
    return o


modeles.hide_render = False
for o_ in modeles.objects:
    o_.hide_render = True
    o_.hide_viewport = True

veg = Z["veg"]
ESP = J["especes"]


def dist_seg(x, y, a, b):
    ab = np.array([b[0] - a[0], b[1] - a[1]])
    t = np.clip(((x - a[0]) * ab[0] + (y - a[1]) * ab[1]) / max(ab @ ab, 1e-6), 0, 1)
    return np.hypot(x - a[0] - ab[0] * t, y - a[1] - ab[1] * t), t


if PRES:
    cx, cy = CIBLE.x, CIBLE.y
    R_PRES = max(V["dist"] * 1.7, 420)
    proche = veg[np.hypot(veg[:, 1] - cx, veg[:, 2] - cy) < R_PRES]
    ajout = []
    for k in range(2):
        a_ = proche.copy()
        a_[:, 1:3] += NP.normal(0, 12, (len(a_), 2))
        a_[:, 4] *= NP.uniform(0.45, 0.85, len(a_))
        a_[:, 5] = NP.uniform(0, 6.28, len(a_))
        ii = np.clip(((a_[:, 2] - Y0) / PAS).astype(int), 0, NY - 1)
        jj = np.clip(((a_[:, 1] - X0) / PAS).astype(int), 0, NX - 1)
        sec = np.isnan(EAU[ii, jj])
        a_[:, 3] = np.where(sec, H[ii, jj], a_[:, 3])
        ajout.append(a_[sec])
    # couvert au sol selon le milieu, seulement dans le champ
    MIL = Z["milieu"]
    NOMS_MIL = ["campagne", "alpin", "fjords", "geants", "monts", "gorges", "rouges", "lac", "pins", "prairies", "bayou",
                "delta", "plage", "champs", "ville", "sec", "mouille", "industrie", "faubourgs", "iles"]
    COUVERT = {  # espèce, probabilité, échelle
        "campagne": [("herbe", .6, 1.0)], "alpin": [("herbe_seche", .3, .8), ("caillou", .1, 1.0), ("lupin_alpin", .05, .35)],
        "fjords": [("mousse", .4, 1.2), ("fougere", .2, .34), ("caillou", .08, 1.0)],
        "geants": [("fougere", .42, .5), ("mousse", .35, 1.3)], "monts": [("herbe_seche", .35, 1.0), ("herbe", .25, .9)],
        "gorges": [("herbe_seche", .22, .9), ("caillou", .15, 1.1), ("mousse", .1, 1.0)],
        "rouges": [("herbe_seche", .09, .9), ("caillou", .12, 1.3)], "lac": [("herbe", .55, 1.0), ("iris", .05, 1.0)],
        "pins": [("herbe", .25, .9), ("herbe_seche", .22, .9), ("mousse", .2, 1.0), ("sarracenie", .02, .4)],
        "prairies": [("herbe", .55, 1.1), ("lupin", .05, .42), ("coreopsis", .05, .42), ("rudbeckie", .035, .42),
                     ("marguerite", .03, .4)],
        "bayou": [("herbe", .3, 1.2), ("iris", .14, 1.2), ("mousse", .2, 1.2), ("palmette", .012, .55)],
        "delta": [("oyat", .4, 1.3), ("herbe", .2, 1.0)], "plage": [("oyat", .06, .9), ("caillou", .006, .5)],
        "champs": [("canne", .8, 1.0)], "ville": [],
        "iles": [("oyat", .12, 1.0), ("herbe", .2, .9)],
        "industrie": [("herbe_seche", .1, .7), ("caillou", .08, .8)], "faubourgs": [("herbe", .22, .7)],
        "sec": [("herbe_seche", .5, 1.1), ("sauge", .06, .6), ("caillou", .03, 1.0)],
        "mouille": [("mousse", .3, 1.2), ("fougere", .3, .34), ("herbe", .2, 1.0)]}
    rmax = min(max(V["dist"] * 1.5, 260), 750)
    pas_c = 2.3 if V["dist"] < 140 else 3.2
    n = int((2 * rmax / pas_c) ** 2)
    px = OEIL.x + NP.uniform(-rmax, rmax, n)
    py = OEIL.y + NP.uniform(-rmax, rmax, n)
    av = np.array([math.sin(math.radians(AZ)), math.cos(math.radians(AZ))])
    dx, dy = px - OEIL.x, py - OEIL.y
    prof = dx * av[0] + dy * av[1]
    lat = np.abs(-dx * av[1] + dy * av[0])
    champ = 18.0 / V["focale"] * 1.15
    ok = (prof > 2) & (prof < rmax) & (lat < prof * champ + 25)
    px, py = px[ok], py[ok]
    ii = np.clip(((py - Y0) / PAS).astype(int), 0, NY - 1)
    jj = np.clip(((px - X0) / PAS).astype(int), 0, NX - 1)
    sec = np.isnan(EAU[ii, jj])
    for c in J["routes"] + J["rail"]:
        c = np.array(c)
        c = c[np.hypot(c[:, 0] - OEIL.x, c[:, 1] - OEIL.y) < rmax + 100]
        for p0, p1 in zip(c, c[1:]):
            sec &= dist_seg(px, py, p0, p1)[0] > 8
    if V["lieu"] in ("allee", "voute"):
        axe = [(OEIL.x, OEIL.y), (CIBLE.x + av[0] * 60, CIBLE.y + av[1] * 60)]
        sec &= dist_seg(px, py, *axe)[0] > (7 if V["lieu"] == "allee" else 11)
    if V["lieu"] == "cathedrale":
        sec[:] = False
    px, py, ii, jj = px[sec], py[sec], ii[sec], jj[sec]
    mil = MIL[ii, jj]
    tirage = NP.random(len(px))
    couvert = []
    for k, nom in enumerate(NOMS_MIL):
        sel = mil == k
        bas = 0.0
        for esp_, p_, e_ in COUVERT[nom]:
            m_ = sel & (tirage >= bas) & (tirage < bas + p_)
            bas += p_
            q = int(m_.sum())
            if not q:
                continue
            # échelle divisée par EA : la pose la remultiplie
            couvert.append(np.column_stack([np.full(q, ESP.index(esp_) if esp_ in ESP else 1000 + ["herbe", "herbe_seche", "oyat",
                           "canne", "iris", "mousse", "caillou"].index(esp_)), px[m_], py[m_], H[ii[m_], jj[m_]],
                           NP.uniform(.7, 1.35, q) * e_ / EA, NP.uniform(0, 6.28, q)]))
    veg = np.concatenate([veg] + ajout)
    # rien devant l'objectif
    d_, t_ = dist_seg(veg[:, 1], veg[:, 2], (OEIL.x, OEIL.y), (CIBLE.x, CIBLE.y))
    marge = 9 if V["lieu"] in ("cypres", "allee", "voute", "carnivores") else 30
    bloque = (d_ < marge + t_ * 6) & (t_ < 0.72)
    bloque |= np.hypot(veg[:, 1] - OEIL.x, veg[:, 2] - OEIL.y) < V.get("degage", 14 if marge < 20 else 40)
    veg = veg[~bloque]
    if couvert:
        c_ = np.concatenate(couvert)
        c_ = c_[np.hypot(c_[:, 1] - OEIL.x, c_[:, 2] - OEIL.y) > V.get("degage", 0) * 0.75]
        veg = np.concatenate([veg, c_]).astype(np.float32)
    if V["lieu"] == "carnivores":
        ajout = []
        c_ = np.array([CIBLE.x, CIBLE.y])
        for k in range(130):
            a_ = NP.uniform(0, 6.28)
            r_ = NP.uniform(24, 240)
            x, y = c_[0] + math.cos(a_) * r_, c_[1] + math.sin(a_) * r_
            if dist_seg(x, y, (OEIL.x, OEIL.y), (CIBLE.x, CIBLE.y))[0] < 9:
                continue
            ajout.append((ESP.index("pin_haut"), x, y, sol0(x, y), NP.uniform(.8, 1.3), NP.uniform(0, 6.28)))
        for k in range(2600):
            x, y = NP.normal(c_, 24)
            ajout.append((ESP.index("sarracenie"), x, y, sol0(x, y) - 0.1, NP.uniform(.35, .65), NP.uniform(0, 6.28)))
        veg = np.concatenate([veg, np.array(ajout, np.float32)])
    if V["lieu"] == "arbre_creux":
        # la futaie : des géants tout autour, un couloir reste ouvert vers l'arbre creux
        ajout, pris = [], []
        av_ = np.array([math.sin(math.radians(AZ)), math.cos(math.radians(AZ))])
        for k in range(9000):
            prof, lat = NP.uniform(35, 900), NP.uniform(-1, 1)
            lat *= prof * 0.95 + 60
            x, y = OEIL.x + av_[0] * prof + av_[1] * lat, OEIL.y + av_[1] * prof - av_[0] * lat
            d_, t_ = dist_seg(x, y, (OEIL.x, OEIL.y), (CIBLE.x, CIBLE.y))
            if (t_ < 1 and d_ < 44 + t_ * 30) or math.hypot(x - CIBLE.x, y - CIBLE.y) < 62 or math.hypot(x - OEIL.x, y - OEIL.y) < 80:
                continue
            ii_, jj_ = int((y - Y0) / PAS), int((x - X0) / PAS)
            if not (0 <= ii_ < NY and 0 <= jj_ < NX) or not math.isnan(float(EAU[ii_, jj_])):
                continue
            if any((x - a_) ** 2 + (y - b_) ** 2 < 19 ** 2 for a_, b_ in pris):
                continue
            pris.append((x, y))
            geant = NP.random() < 0.62
            e_ = NP.uniform(1.1, 2.3) if geant else NP.uniform(.8, 1.5)
            ajout.append((ESP.index("sequoia" if geant else "epicea"), x, y, sol0(x, y) - 0.5, e_ / EA, NP.uniform(0, 6.28)))
            if len(pris) >= 900:
                break
        for k in range(9000):
            prof, lat = NP.uniform(12, 240), NP.uniform(-1, 1)
            lat *= prof * 0.8 + 20
            x, y = OEIL.x + av_[0] * prof + av_[1] * lat, OEIL.y + av_[1] * prof - av_[0] * lat
            ajout.append((ESP.index("fougere"), x, y, sol0(x, y) - 0.1, NP.uniform(.35, .75) / EA, NP.uniform(0, 6.28)))
        veg = np.concatenate([veg, np.array(ajout, np.float32)])

esp = veg[:, 0].astype(int)
BASSES = ["herbe", "herbe_seche", "oyat", "canne", "iris", "mousse", "caillou"]
for k, nom in [(i, n_) for i, n_ in enumerate(ESP)] + [(1000 + i, n_) for i, n_ in enumerate(BASSES)]:
    sel = veg[esp == k]
    if not len(sel):
        continue
    pos = sel[:, 1:4].copy()
    pos[:, 2] = pos[:, 2] * VZ - (0.6 if not PRES else 0.25)
    if nom == "rocher":
        pos[:, 2] -= 1.4 * sel[:, 4] * EA
    if nom == "genevrier":
        pos[:, 2] -= 0.7
    rot = np.zeros((len(sel), 3), np.float32)
    rot[:, 2] = sel[:, 5]
    e = sel[:, 4:5] * EA
    if PRES:
        e = e * {"fougere": 0.55, "rocher": 0.7, "lupin": 0.55, "coreopsis": 0.55, "rudbeckie": 0.55, "marguerite": 0.55,
                 "rose": 0.55, "lupin_alpin": 0.55, "roseau": 0.8, "azalee": 0.8}.get(nom, 1.0)
    instances("veg_" + nom, obj_esp[nom], pos, rot, np.repeat(e, 3, axis=1))

# ------------------------------------------------------------------ bâti
note("bâti")
obj_bati = F.batiments(modeles, J["bati_types"])
for o_ in modeles.objects:
    o_.hide_render = True
    o_.hide_viewport = True
BATI = Z["bati"]
types = {v: k for k, v in J["bati_types"].items()}
eb_h, eb_v = (1.0, 1.12) if PRES else (1.06, 1.55)
for g, nom in types.items():
    sel = BATI[BATI[:, 0].astype(int) == g]
    if not len(sel):
        continue
    variantes = obj_bati[nom]
    choix = NP.integers(0, len(variantes), len(sel))
    for k, o_ in enumerate(variantes):
        s = sel[choix == k]
        if not len(s):
            continue
        pos = np.column_stack([s[:, 1], s[:, 2], s[:, 3] * VZ - 0.3])
        rot = np.zeros((len(s), 3))
        rot[:, 2] = s[:, 4]
        ech = np.column_stack([s[:, 5] * eb_h, s[:, 6] * eb_h, s[:, 7] * eb_v])
        instances("bati_%s_%d" % (nom, k), o_, pos, rot, ech)


def poser(objet, x, y, z=None, lacet=0.0, ech=1.0, nom=None):
    o = bpy.data.objects.new(nom or objet.name + "_p", objet.data)
    o.location = (x, y, (sol(x, y) if z is None else z) * VZ)
    o.rotation_euler = (0, 0, lacet)
    o.scale = (ech, ech, ech) if np.isscalar(ech) else ech
    principale.objects.link(o)
    return o


# ------------------------------------------------------------------ hauts lieux et monuments
note("monuments")
GR = 1.0 if PRES else 2.0
FACE = -math.radians(AZ) if PRES else None             # monuments tournés vers l'œil                                # grossissement des monuments vus de loin


def L_(cle):
    v = LIEUX[cle]
    return v["xy"][0], v["xy"][1], v["z"]


cx, cy, ang = J["ville"]["cathedrale"]
poser(F.cathedrale(modeles), cx, cy, lacet=ang, ech=1.0 if PRES else 2.0)
x, y, z = L_("phare")
poser(F.phare(modeles), x, y, lacet=FACE + 0.6 if PRES else 2.6, ech=1.25 if PRES else 2.6)
x, y, z = L_("arche")
poser(F.arche(modeles), x, y, z=z - 4, lacet=FACE + 0.32 if PRES else math.radians(-35), ech=1.2 if PRES else 2.5)
x, y, z = L_("arbre_creux")
poser(F.arbre_creux(modeles), x, y, lacet=FACE if PRES else 0.0, ech=1.1 if PRES else 3.0)
x, y, z = L_("monarques")
poser(F.chene_monarques(modeles), x, y, ech=1.0 if PRES else 3.0)
x, y, z = L_("grotte_glace")
poser(F.grotte_glace(modeles), x, y, lacet=FACE if PRES else math.radians(65), ech=1.0 if PRES else 1.8)
x, y, z = L_("ile_ruines")
poser(F.ruines(modeles, "temple"), x, y, z=niveau(x, y), lacet=0.3, ech=1.0 if PRES else 1.6)
x, y, z = L_("fort")
poser(F.ruines(modeles, "fort", fort=True), x, y, ech=1.0 if PRES else 1.4)
x, y, z = L_("eglise_bayou")
poser(F.eglise(modeles), x, y, ech=1.0 * GR)
x, y, z = L_("mine")
poser(F.mine(modeles), x + 40, y + 30, ech=1.0 * GR)
x, y, z = L_("oiseaux")
poser(F.nids(modeles), x, y, ech=1.0 * GR)
x, y, z = L_("sources")
poser(F.vapeur(modeles), x, y, lacet=FACE if PRES else -0.6, ech=1.0 * GR)
x, y, z = J["ville"]["maison"][0], J["ville"]["maison"][1], 0
for o_ in [F.plantation(modeles) if PRES else obj_bati["manoir"][0]]:
    poser(o_, x, y, lacet=J["ville"]["maison"][2] + math.pi / 2, ech=(58 * GR, 38 * GR, 24 * GR))

# vie : bateaux, train, troupeaux, vols
bateau = F.bateau_aubes(modeles)
FL = J["fleuve"]
for k, f in ((int(len(FL) * 0.3), 1.0), (int(len(FL) * 0.62), 1.0)):
    p, q = np.array(FL[k]), np.array(FL[k + 2])
    poser(bateau, p[0], p[1] + 60 * (1 if f > 0 else -1), z=0, lacet=math.atan2(q[1] - p[1], q[0] - p[0]), ech=1.5 if PRES else 2.3)
voile = F.voilier(modeles)
for x, y, a in ((7700, -900, 1.9), (6800, -3000, 0.7), (-7600, -2200, 2.6), (-6900, 100, -1.2), (7900, 3900, 2.2),
                (-2000, -6100, 0.2), (2600, -6200, 0.5), (-7700, 3900, 1.0), (6300, -200, 1.4)):
    poser(voile, x, y, z=0, lacet=a, ech=1.2 if PRES else 2.0)
barque = F.barque(modeles)
for x, y, a in ((-600, 250, 0.4), (-800, 620, 2.0), (2400, -1500, 3.0), (2900, -1620, 0.1), (-4800, -4700, 1.2),
                (5700, 2500, 0.5), (5600, 420, 2.4), (750, 2300, 1.0), (3550, -1450, 2.7)):
    if not math.isnan(EAU[min(max(int((y - Y0) / PAS), 0), NY - 1), min(max(int((x - X0) / PAS), 0), NX - 1)]):
        poser(barque, x, y, z=niveau(x, y), lacet=a, ech=1.0 * GR)
orque = F.orque(modeles)
for x, y, a in ((7500, 2380, 2.9), (7760, 2180, 3.1), (7350, 2150, 2.7), (6500, 1220, 0.2)):
    poser(orque, x, y, z=0, lacet=a, ech=1.1 if PRES else 1.9)
loco, wagon = F.train(modeles)
rail = np.array(J["rail"][0])
s_ = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(rail[:, :2], axis=0), axis=1))])
gare = np.array(LIEUX["gare"]["xy"])
s0 = float(s_[np.argmin(np.linalg.norm(rail[:, :2] - gare, axis=1))]) + 420
et = 1.0 if PRES else 1.8
for k in range(7):
    s = s0 - k * 29 * et
    p = [np.interp(s, s_, rail[:, i]) for i in range(3)]
    q = [np.interp(s + 10, s_, rail[:, i]) for i in range(3)]
    poser(loco if k == 0 else wagon, p[0], p[1], z=p[2] + 1.0, lacet=math.atan2(q[1] - p[1], q[0] - p[0]), ech=et)

TROUPEAUX = [("bisons", (96, 64, 42), 12, 6.5, 14, (-1750, -650), 90, (60, 46, 36), 1.2, True),
             ("chevaux", (150, 96, 56), 10, 6.2, 9, (-2750, -1150), 70, None, 0.0, True),
             ("mustangs", (86, 58, 44), 10, 6.2, 8, (-4350, -100), 60, None, 0.0, True),
             ("wapitis", (176, 128, 78), 10, 6.8, 7, (-4300, 2800), 55, (232, 214, 180), 0.0, False),
             ("orignaux", (80, 56, 40), 11, 8.0, 4, (700, 800), 60, (206, 184, 148), 0.5, False),
             ("mouflons", (214, 198, 172), 7, 4.6, 9, (-1700, 3950), 50, (140, 116, 90), 0.0, False),
             ("cerfs", (178, 112, 64), 8, 5.4, 6, (3700, 1500), 50, (226, 208, 172), 0.0, False)]
for nom, coul, lg, ht, n, (tx, ty), ray, cornes, bosse, queue in TROUPEAUX:
    o_ = F.bete(modeles, nom, coul, lg, ht, n, ray, cornes, bosse, queue)
    ech = 1.0 if PRES else 2.6
    # chaque bête posée à sa hauteur : le troupeau suit le terrain
    z = sol(tx, ty)
    poser(o_, tx, ty, z=z + 1.5, ech=ech)
for nom, n, ray, coul, x, y, z, t in (("pelicans", 26, 180, (236, 232, 220), -5200, -4700, 110, 10.0),
                                      ("aigrettes", 16, 130, (250, 250, 250), 2100, -1350, 90, 8.0),
                                      ("aigle", 3, 150, (74, 52, 34), -600, 4850, 2500, 26.0),
                                      ("sternes", 20, 160, (246, 246, 246), 6900, -1500, 100, 7.0),
                                      ("vautours", 5, 110, (50, 38, 30), -5400, 500, 430, 13.0),
                                      ("grues", 12, 110, (206, 206, 212), 3300, 1150, 140, 9.0),
                                      ("macareux", 22, 130, (30, 30, 36), 6100, 3100, 260, 6.0)):
    o_ = F.vol(modeles, nom, n, ray, coul, t)
    poser(o_, x, y, z=z / VZ, ech=1.0 if PRES else 1.25)
tortue = F.tortue(modeles)
x, y, z = L_("phare")
poser(tortue, x - 260, y - 90, ech=1.0 * GR)
for o_ in modeles.objects:
    o_.hide_render = True
    o_.hide_viewport = True

# ------------------------------------------------------------------ voie ferrée, ponts, cascades


def ruban(nom, pts, largeur, m, leve=0.0, decalage=0.0, z_brut=False):
    v, f = [], []
    pts = np.asarray(pts, float)
    for i, p in enumerate(pts):
        a, b = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
        t = (b - a)[:2]
        t /= max(np.linalg.norm(t), 1e-6)
        n = np.array([-t[1], t[0]])
        z = p[2] if z_brut else p[2] * VZ
        for s in (-0.5, 0.5):
            q = p[:2] + n * (decalage + s * largeur)
            v.append((q[0], q[1], z + leve))
        if i:
            f.append((2 * i - 2, 2 * i - 1, 2 * i + 1, 2 * i))
    me = bpy.data.meshes.new(nom)
    me.from_pydata(v, [], f)
    me.materials.append(m)
    o = bpy.data.objects.new(nom, me)
    principale.objects.link(o)
    return o


# wagons de la gare de triage et fumées (zone industrielle)
loco_g, wagon_g = loco, wagon
for k, (x, y, a, tete) in enumerate(J.get("wagons", [])):
    poser(loco_g if tete else wagon_g, x, y, z=sol(x, y) + 0.6, lacet=a, ech=0.5 if PRES else 0.8, nom="wagon_gare_%d" % k)
panache = F.fumee(modeles)
panache.hide_render = panache.hide_viewport = True
for k, (x, y, ht) in enumerate(J.get("cheminees", [])):
    o_ = poser(panache, x, y, z=sol(x, y) + ht * eb_v / VZ, ech=1.0 if PRES else 1.5, nom="fumee_%d" % k)
    o_.hide_render = o_.hide_viewport = False
acier = F.mat("rail_acier", (70, 62, 60), rug=0.4, metal=0.6)
traverse = F.mat("traverse", (84, 60, 44))
ballast = F.mat("ballast", (150, 138, 122))
pont_bois = F.mat("pont", (184, 160, 126))
pont_fer = F.mat("pont_fer", (126, 60, 46), rug=0.5, metal=0.3)
for i, c in enumerate(J["rail"] + J.get("gare", [])):
    ruban("ballast%d" % i, c, 11, ballast, 0.8)
    for d_ in (-2.6, 2.6):
        ruban("rail%d_%d" % (i, int(d_)), c, 1.3, acier, 1.6, d_)


def boite_monde(nom, c, lx, ly, lz, m, ang=0.0):
    b = F.M(nom)
    b.boite((0, 0, 0), lx, ly, lz, m, ang)
    o = b.objet()
    o.location = c
    principale.objects.link(o)
    return o


for k, p in enumerate(J["ponts"]):
    pts = np.array(p["pts"])
    lg = {"route": 15, "rail": 11, "sentier": 5}[p["genre"]]
    m = pont_fer if p["genre"] == "rail" else pont_bois
    zs = [(x, y, z * VZ) for x, y, z in pts]
    ruban("pont%d" % k, zs, lg, m, 0.5, 0.0, True)
    for d_ in (-lg / 2, lg / 2):
        ruban("garde%d_%d" % (k, int(d_)), zs, 1.6, m, 4.0, d_, True)
    s_ = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts[:, :2], axis=0), axis=1))])
    for s in np.arange(25, s_[-1], 45):
        x, y = np.interp(s, s_, pts[:, 0]), np.interp(s, s_, pts[:, 1])
        z = np.interp(s, s_, pts[:, 2]) * VZ
        bas = sol(x, y) * VZ - 3
        if z - bas > 1:
            boite_monde("pile%d" % k, (x, y, bas), 5, lg * 0.7, z - bas, m)
# quais du port
for k, (a, b) in enumerate(J["quais"]):
    a, b = np.array(a), np.array(b)
    ruban("quai%d" % k, [(a[0], a[1], 2.5), ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, 2.5), (b[0], b[1], 2.5)], 12, pont_bois, 0, 0, True)


def mat_chute(nom, graine, densite):
    """Eau qui tombe : filets blancs translucides, étirés dans le sens de la chute."""
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    p = nt.nodes.new("ShaderNodeBsdfPrincipled")
    uvn = nt.nodes.new("ShaderNodeUVMap")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(uvn.outputs[0], sep.inputs[0])

    def bruit(sx, sy):
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (sx, sy, 1)
        mp.inputs["Location"].default_value = (graine * 5.3, graine * 1.7, 0)
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 1.0
        nz.inputs["Detail"].default_value = 5
        nt.links.new(uvn.outputs[0], mp.inputs["Vector"])
        nt.links.new(mp.outputs[0], nz.inputs["Vector"])
        return nz.outputs["Fac"]

    def mapr(v, a, b, c, d):
        r_ = nt.nodes.new("ShaderNodeMapRange")
        r_.interpolation_type = "SMOOTHSTEP"
        r_.inputs["From Min"].default_value = a
        r_.inputs["From Max"].default_value = b
        r_.inputs["To Min"].default_value = c
        r_.inputs["To Max"].default_value = d
        nt.links.new(v, r_.inputs["Value"])
        return r_.outputs["Result"]

    def fois(a, b):
        n_ = nt.nodes.new("ShaderNodeMath")
        n_.operation = "MULTIPLY"
        nt.links.new(a, n_.inputs[0])
        nt.links.new(b, n_.inputs[1])
        return n_.outputs[0]

    filets = mapr(bruit(22, 2.2), 0.5 - densite * 0.16, 0.66 - densite * 0.1, 0.0, 1.0)
    bouillons = mapr(bruit(5, 11), 0.34, 0.6, 0.55, 1.0)
    bords = fois(mapr(sep.outputs["X"], 0.0, 0.3, 0.0, 1.0), mapr(sep.outputs["X"], 0.7, 1.0, 1.0, 0.0))
    haut_ = mapr(sep.outputs["Y"], 0.0, 0.06, 0.0, 1.0)
    alpha = fois(fois(filets, bouillons), fois(bords, haut_))
    nt.links.new(alpha, p.inputs["Alpha"])
    nuit = V.get("aurore", False)
    p.inputs["Base Color"].default_value = F.lin((228, 240, 250))
    p.inputs["Emission Color"].default_value = F.lin((150, 196, 236) if nuit else (236, 244, 252))
    p.inputs["Emission Strength"].default_value = 0.22 if nuit else 0.32
    p.inputs["Roughness"].default_value = 0.35
    nt.links.new(p.outputs["BSDF"], out.inputs["Surface"])
    return m


ecume = F.mat("ecume", (238, 248, 252), rug=0.5, emis=0.3)
embruns = []                                            # (x, y, z, rayon) : brume des chutes, posée à l'habillage
CHUTES = [mat_chute("chute_a", 1.0, 0.9), mat_chute("chute_b", 2.0, 0.55), mat_chute("chute_c", 3.0, 0.35)]


def chute(nom, haut, bas, largeur, n=40):
    """Nappe d'eau qui tombe de haut vers bas (coordonnées monde, z déjà grossi)."""
    haut, bas = Vector(haut), Vector(bas)
    d = bas - haut
    t = Vector((-d.y, d.x, 0))
    t = t.normalized() if t.length > 1e-3 else Vector((1, 0, 0))
    av_ = Vector((d.x, d.y, 0)).normalized()
    for couche, (lg, decal) in enumerate(((largeur * 1.15, 0.0), (largeur * 1.7, 2.5), (largeur * 2.3, 5.0))):
        v, f, uv = [], [], []
        nu = 6
        for i in range(n + 1):
            u = i / n
            p = Vector((haut.x + d.x * u ** 0.55, haut.y + d.y * u ** 0.55, haut.z + d.z * u ** 1.55))
            p += av_ * decal * u + t * math.sin(u * 9 + couche * 2) * largeur * 0.06 * u
            w = lg * (0.42 + 0.7 * u ** 0.8) * (1 + 0.14 * math.sin(i * 0.9 + couche))
            for j in range(nu + 1):
                q = p + t * w * (j / nu - 0.5) + av_ * math.cos((j / nu - 0.5) * 3.14) * w * 0.12
                v.append(tuple(q))
                uv.append((j / nu, u))
            if i:
                for j in range(nu):
                    a0 = (i - 1) * (nu + 1) + j
                    f.append((a0, a0 + 1, a0 + nu + 2, a0 + nu + 1))
        me = bpy.data.meshes.new(nom)
        me.from_pydata(v, [], f)
        c_ = me.uv_layers.new(name="uv")
        for poly in me.polygons:
            for li in poly.loop_indices:
                c_.data[li].uv = uv[me.loops[li].vertex_index]
        me.materials.append(CHUTES[couche])
        o = bpy.data.objects.new(nom, me)
        principale.objects.link(o)
    embruns.append((bas.x, bas.y, bas.z + largeur * 0.3, largeur * 1.7))


# chute du Voile : suit le torrent entre ses deux paliers
tor = np.array(J["rivieres"][0]["pts"])
sel = tor[(tor[:, 2] < 733) & (tor[:, 2] > 425)]
if len(sel) > 2:
    a, b = sel[0], sel[-1]
    mil = (a + b) / 2
    ruban("voile", [(x, y, z) for x, y, z in sel], 12, ecume, 3.0)
    chute("voile_haut", (a[0], a[1], a[2] * VZ + 8), (mil[0], mil[1], mil[2] * VZ), 46)
    chute("voile_bas", (mil[0], mil[1], mil[2] * VZ + 4), (b[0], b[1], 420 * VZ), 62)
    embruns.append((b[0], b[1], 430 * VZ, 90))
# cascade du fjord : du haut de la paroi à la mer
x, y, z = L_("cascade_fjord")
fj = np.array(J["fjords"][2])
i = int(np.argmin(np.hypot(fj[:, 0] - x, fj[:, 1] - y)))
q = fj[i]
u = np.array([x, y]) - q[:2]
u /= np.linalg.norm(u)
sommet = None
for d_ in range(120, 520, 10):
    p = q[:2] + u * d_
    if sol(*p) > 170:
        sommet = p
        break
sommet = q[:2] + u * 300 if sommet is None else sommet
pied = q[:2] + u * 105
chute("cascade_fjord", (sommet[0], sommet[1], sol(*sommet) * VZ + 3), (pied[0], pied[1], 1.0), 30 if PRES else 48)
# cascade des gorges
x, y, z = L_("sources")
gz = np.array(J["rivieres"][1]["pts"])
i = int(np.argmin(np.hypot(gz[:, 0] - x, gz[:, 1] - y)))
q = gz[i]
u = np.array([x, y]) - q[:2]
u /= np.linalg.norm(u)
top = q[:2] - u * 150
chute("cascade_gorges", (top[0], top[1], sol(*top) * VZ + 2), (q[0] - u[0] * 30, q[1] - u[1] * 30, q[2] * VZ + 1),
      22 if PRES else 34)

# ------------------------------------------------------------------ détails des vues rapprochées
if PRES:
    note("détails")
    av = Vector((math.sin(math.radians(AZ)), math.cos(math.radians(AZ)), 0))
    cote = Vector((av.y, -av.x, 0))
    if V["lieu"] == "monarques":
        x, y, z = L_("monarques")
        poser(F.papillons(modeles), x, y)
    if V["lieu"] == "voute":
        gd = np.array(J["ville"]["gd"])
        pts = [(x, y, sol(x, y)) for x, y in gd]
        chaussee = F.mat("chaussee_mouillee", (84, 74, 72), rug=0.32, spec=0.5, var=0.12)
        ruban("chaussee", pts, 14, chaussee, 0.25)
        for d_ in (-9.5, 9.5):
            ruban("trottoir%d" % int(d_), pts, 5, F.mat("trottoir", (168, 120, 96), rug=0.6), 0.45, d_)
        for d_ in (-0.8, 0.8):
            ruban("voie_tram%d" % int(d_ * 10), pts, 0.14, acier, 0.34, d_)
        s_ = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(gd, axis=0), axis=1))])
        sm = float(s_[np.argmin(np.hypot(gd[:, 0] - CIBLE.x, gd[:, 1] - CIBLE.y))])
        p_ = [np.interp(sm - 30, s_, gd[:, 0]), np.interp(sm - 30, s_, gd[:, 1])]
        q_ = [np.interp(sm - 20, s_, gd[:, 0]), np.interp(sm - 20, s_, gd[:, 1])]
        poser(F.tramway(modeles), p_[0], p_[1], z=sol(*p_) + 0.35, lacet=math.atan2(p_[1] - q_[1], p_[0] - q_[0]))
        lampe = F.reverbere(modeles)
        for s in np.arange(sm - 120, sm + 160, 28):
            for d_ in (-9, 9):
                a_ = np.array([np.interp(s, s_, gd[:, 0]), np.interp(s, s_, gd[:, 1])])
                t_ = np.array([np.interp(s + 6, s_, gd[:, 0]), np.interp(s + 6, s_, gd[:, 1])]) - a_
                t_ /= max(np.linalg.norm(t_), 1e-6)
                poser(lampe, a_[0] - t_[1] * d_, a_[1] + t_[0] * d_)
    if V["lieu"] == "cathedrale":
        lampe = F.reverbere(modeles)
        cx_, cy_, ang = J["ville"]["cathedrale"]
        u = np.array([math.cos(ang), math.sin(ang)])
        n = np.array([-u[1], u[0]])
        for du in np.arange(-86, 90, 21):
            for dv in (-176, -130, -84, -34):
                q = np.array([cx_, cy_]) + u * du + n * dv
                poser(lampe, q[0], q[1], ech=1.5)
        for du in np.arange(-700, 700, 26):
            q = np.array([cx_, cy_]) + u * du + n * -196
            if not math.isnan(EAU[int((q[1] - Y0) / PAS), int((q[0] - X0) / PAS)]):
                continue
            poser(lampe, q[0], q[1], ech=1.5)
        for du in np.arange(-700, 700, 101.4):
            for dv in np.arange(-70, 480, 34):
                q = np.array([cx_, cy_]) + u * (du + 50) + n * dv
                if abs(du + 50) > 90:
                    poser(lampe, q[0], q[1], ech=1.3)
        poser(bateau, cx_ + u[0] * 190 - n[0] * 290, cy_ + u[1] * 190 - n[1] * 290, z=0, lacet=ang + math.pi)
    if V.get("lucioles"):
        luc = F.luciole(modeles)
        pos = []
        for k in range(V["lucioles"]):
            d_ = NP.uniform(14, V["dist"] * 1.6)
            l_ = NP.normal(0, 8 + d_ * 0.22)
            q = Vector((OEIL.x, OEIL.y, 0)) + av * d_ + cote * l_
            pos.append((q.x, q.y, sol(q.x, q.y) * VZ + NP.uniform(0.6, 7) + (NP.random() ** 3) * 9))
        instances("lucioles", luc, np.array(pos), np.zeros((len(pos), 3)), np.repeat(NP.uniform(.5, 1.2, (len(pos), 1)), 3, axis=1))
    if V["lieu"] == "oiseaux":
        x, y, z = L_("oiseaux")
        v_ = F.vol(modeles, "pelicans_pres", 34, 55, (240, 232, 214), 2.6, 0.08)
        q = Vector((x, y, 0)) + av * 40 - cote * 30
        poser(v_, q.x, q.y, z=52 / VZ)
        v2 = F.vol(modeles, "ibis_pres", 40, 70, (206, 92, 70), 1.4, 0.1)
        q = Vector((x, y, 0)) + av * 120 + cote * 60
        poser(v2, q.x, q.y, z=75 / VZ)
    if V["lieu"] == "phare":
        x, y, z = L_("phare")
        t_ = F.tortue(modeles)
        q = Vector((OEIL.x, OEIL.y, 0)) + av * 108 - cote * 22
        poser(t_, q.x, q.y, z=sol0(q.x, q.y) + 0.25, lacet=-math.radians(AZ) + 0.25, ech=0.55)
    if V["lieu"] == "ile_ruines":
        x, y, z = L_("ile_ruines")
        brq = F.barque(modeles)
        q = Vector((OEIL.x, OEIL.y, 0)) + av * 170 + cote * 34
        poser(brq, q.x, q.y, z=niveau(q.x, q.y), lacet=-math.radians(AZ) + 2.2)
    if V["lieu"] == "grotte_glace":
        x, y, z = L_("grotte_glace")
        o_ = F.bete(modeles, "mouflons_pres", (214, 198, 172), 2.2, 1.5, 6, 14, (140, 116, 90), 0.0, False)
        q = Vector((OEIL.x, OEIL.y, 0)) + av * 140 + cote * 40
        poser(o_, q.x, q.y, z=sol(q.x, q.y) + 0.2, lacet=0.6)
    # faune proche : (devant l'œil, de côté, modèle, taille)
    def devant(d_, l_):
        return Vector((OEIL.x, OEIL.y, 0)) + av * d_ + cote * l_

    def bande(obj, d_, l_, ech=1.0, lacet=0.6, dz=0.15):
        q = devant(d_, l_)
        e_ = J["lieux"][V["lieu"]]["xy"]
        poser(obj, q.x, q.y, z=sol0(q.x, q.y) + dz, lacet=-math.radians(AZ) + lacet, ech=ech)

    lieu = V["lieu"]
    if lieu == "arbre_creux":
        bande(F.bete(modeles, "wapitis_pres", (168, 112, 66), 3.4, 2.5, 4, 8, (214, 196, 160)), 118, -26)
    if lieu == "arche":
        bande(F.bete(modeles, "mustangs_pres", (112, 66, 44), 3.2, 2.4, 7, 14), 165, -48, lacet=0.2)
    if lieu == "monarques":
        bande(F.bete(modeles, "bisons_pres", (86, 56, 40), 4.0, 2.7, 9, 18, (220, 208, 180), 1.0), 135, 44, lacet=2.6)
        bande(F.bete(modeles, "chevaux_pres", (150, 90, 50), 3.0, 2.3, 5, 10), 170, -55, lacet=0.3)
    if lieu == "cypres":
        bande(F.echassiers(modeles, "aigrettes_pres", 3, (248, 248, 240), 3.0, 2.4), 46, -10, lacet=1.2, dz=-0.1)
        bande(F.echassiers(modeles, "spatules_pres", 2, (244, 140, 150), 2.0, 2.0), 70, 13, lacet=2.4, dz=-0.1)
        gator = F.alligator(modeles)
        bande(gator, 30, 5.5, ech=1.1, lacet=2.5, dz=0.02)
    if lieu == "allee":
        bande(F.echassiers(modeles, "aigrettes_allee", 3, (248, 248, 240), 2.5, 2.2), 60, -13, lacet=0.8, dz=0.0)
    if lieu == "carnivores":
        bande(F.echassiers(modeles, "grues_pres", 3, (176, 180, 188), 3.0, 3.0, (90, 80, 70)), 46, -10, lacet=0.4, dz=-0.3)
    if lieu == "ile_ruines":
        bande(F.echassiers(modeles, "herons_lac", 4, (150, 170, 196), 6.0, 3.2), 250, -62, lacet=1.0, dz=0.0)
    if lieu == "chute_voile":
        bande(F.bete(modeles, "cerfs_pres", (170, 108, 62), 4.0, 3.0, 6, 16, (220, 204, 168)), 560, -70, lacet=0.4)
    if lieu == "cascade_fjord":
        o_ = F.orque(modeles)
        q = devant(360, -80)
        poser(o_, q.x, q.y, z=0.0, lacet=-math.radians(AZ) + 0.5, ech=0.85)
    for o_ in modeles.objects:
        o_.hide_render = True
        o_.hide_viewport = True

# ------------------------------------------------------------------ lumière et ciel
note("lumière")
az, el = V["soleil"]
soleil = bpy.data.lights.new("soleil", "SUN")
soleil.energy = V["lumiere"][1]
soleil.color = F.lin(V["lumiere"][0])[:3]
soleil.angle = math.radians(0.6)
os_ = bpy.data.objects.new("soleil", soleil)
dirn = Vector((math.sin(math.radians(az)) * math.cos(math.radians(el)),
               math.cos(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el))))
os_.rotation_euler = dirn.to_track_quat("Z", "Y").to_euler()
principale.objects.link(os_)
monde = bpy.data.worlds.new("ciel")
scene.world = monde
monde.use_nodes = True
nt = monde.node_tree
nt.nodes.clear()
out = nt.nodes.new("ShaderNodeOutputWorld")
bg = nt.nodes.new("ShaderNodeBackground")
tc = nt.nodes.new("ShaderNodeTexCoord")
sep = nt.nodes.new("ShaderNodeSeparateXYZ")
nt.links.new(tc.outputs["Generated"], sep.inputs[0])
rampe = nt.nodes.new("ShaderNodeValToRGB")
e = rampe.color_ramp.elements
horizon, bas_, milieu_, zenith = V["ciel"]
e[0].position, e[0].color = 0.0, F.lin(horizon)
e[1].position, e[1].color = 0.07, F.lin(bas_)
for pos, c in ((0.24, milieu_), (0.8, zenith)):
    k = e.new(pos)
    k.color = F.lin(c)
nt.links.new(sep.outputs["Z"], rampe.inputs["Fac"])
nt.links.new(rampe.outputs["Color"], bg.inputs["Color"])
bg.inputs["Strength"].default_value = V["force_ciel"]
nt.links.new(bg.outputs[0], out.inputs["Surface"])


def rideau(nom, rayon, az0, az1, bas, haut, graine, coul_bas, coul_haut, force):
    """Voile d'aurore boréale : ruban lumineux qui se reflète dans l'eau."""
    n = 220
    v, f, uv = [], [], []
    for i in range(n + 1):
        t = i / n
        a = math.radians(az0 + (az1 - az0) * t)
        rr = rayon * (1 + 0.12 * math.sin(t * 17 + graine) + 0.06 * math.sin(t * 41 + graine * 3))
        zb = bas * (1 + 0.45 * math.sin(t * 7 + graine * 2) + 0.2 * math.sin(t * 23 + graine))
        x, y = OEIL.x + math.sin(a) * rr, OEIL.y + math.cos(a) * rr
        v += [(x, y, zb), (x, y, zb + haut)]
        uv += [(t, 0.0), (t, 1.0)]
        if i:
            f.append((2 * i - 2, 2 * i, 2 * i + 1, 2 * i - 1))
    me = bpy.data.meshes.new(nom)
    me.from_pydata(v, [], f)
    couche = me.uv_layers.new(name="uv")
    for p_ in me.polygons:
        for li in p_.loop_indices:
            couche.data[li].uv = uv[me.loops[li].vertex_index]
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    t_ = m.node_tree
    t_.nodes.clear()
    o_ = t_.nodes.new("ShaderNodeOutputMaterial")
    tcn = t_.nodes.new("ShaderNodeUVMap")
    s2 = t_.nodes.new("ShaderNodeSeparateXYZ")
    t_.links.new(tcn.outputs[0], s2.inputs[0])

    def bruit(sx, sy):
        mp = t_.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (sx, sy, 1)
        mp.inputs["Location"].default_value = (graine * 3.1, graine, 0)
        nz_ = t_.nodes.new("ShaderNodeTexNoise")
        nz_.inputs["Scale"].default_value = 1.0
        nz_.inputs["Detail"].default_value = 3
        t_.links.new(tcn.outputs[0], mp.inputs["Vector"])
        t_.links.new(mp.outputs[0], nz_.inputs["Vector"])
        return nz_.outputs["Fac"]

    def mapr(sortie, a, b, c, d):
        r_ = t_.nodes.new("ShaderNodeMapRange")
        r_.interpolation_type = "SMOOTHSTEP"
        r_.inputs["From Min"].default_value = a
        r_.inputs["From Max"].default_value = b
        r_.inputs["To Min"].default_value = c
        r_.inputs["To Max"].default_value = d
        t_.links.new(sortie, r_.inputs["Value"])
        return r_.outputs["Result"]

    def fois(a, b):
        n_ = t_.nodes.new("ShaderNodeMath")
        n_.operation = "MULTIPLY"
        t_.links.new(a, n_.inputs[0])
        if isinstance(b, (int, float)):
            n_.inputs[1].default_value = b
        else:
            t_.links.new(b, n_.inputs[1])
        return n_.outputs[0]

    stries = mapr(bruit(90, 0.7), 0.35, 0.72, 0.05, 1.0)
    plaques = mapr(bruit(7, 0.5), 0.38, 0.66, 0.0, 1.0)
    pied = mapr(s2.outputs["Y"], 0.0, 0.09, 0.0, 1.0)
    cime = mapr(s2.outputs["Y"], 0.12, 1.0, 1.0, 0.0)
    bords = mapr(s2.outputs["X"], 0.0, 0.12, 0.0, 1.0)
    bords2 = mapr(s2.outputs["X"], 0.88, 1.0, 1.0, 0.0)
    inten = fois(fois(fois(fois(stries, plaques), pied), fois(cime, cime)), fois(bords, bords2))
    ramp = t_.nodes.new("ShaderNodeValToRGB")
    ee = ramp.color_ramp.elements
    ee[0].position, ee[0].color = 0.1, F.lin(coul_bas)
    ee[1].position, ee[1].color = 0.75, F.lin(coul_haut)
    t_.links.new(s2.outputs["Y"], ramp.inputs["Fac"])
    em = t_.nodes.new("ShaderNodeEmission")
    t_.links.new(ramp.outputs["Color"], em.inputs["Color"])
    t_.links.new(fois(inten, force), em.inputs["Strength"])
    tr = t_.nodes.new("ShaderNodeBsdfTransparent")
    add = t_.nodes.new("ShaderNodeAddShader")
    t_.links.new(em.outputs[0], add.inputs[0])
    t_.links.new(tr.outputs[0], add.inputs[1])
    t_.links.new(add.outputs[0], o_.inputs["Surface"])
    me.materials.append(m)
    o2 = bpy.data.objects.new(nom, me)
    principale.objects.link(o2)
    o2.visible_shadow = False
    o2.visible_diffuse = False


if V.get("aurore"):
    rideau("aurore1", 15000, AZ - 75, AZ + 60, 2300, 4300, 1.0, (60, 255, 150), (120, 90, 220), 2.6)
    rideau("aurore2", 19000, AZ - 40, AZ + 85, 3900, 4200, 2.7, (80, 240, 200), (170, 80, 200), 1.6)
    rideau("aurore3", 23000, AZ - 90, AZ + 20, 5200, 3800, 4.4, (50, 220, 140), (110, 80, 210), 1.1)

# ------------------------------------------------------------------ caméra
note("caméra")
cam = bpy.data.cameras.new("cam")
oc = bpy.data.objects.new("cam", cam)
principale.objects.link(oc)
scene.camera = oc
cam.clip_end = 400000
cam.clip_start = 20

terre_i, terre_j = np.nonzero(np.isnan(EAU[::24, ::24]))
pts_terre = [Vector((X0 + j * 24 * PAS, Y0 + i * 24 * PAS, float(H[i * 24, j * 24]) * VZ)) for i, j in zip(terre_i, terre_j)]

if PRES:
    W_, H_ = LARGEUR, int(round(LARGEUR / float(arg("ratio", "1.6"))))
    cam.lens = V["focale"]
    cam.sensor_width = 36
    cam.clip_start = 1
    o3 = Vector((OEIL.x, OEIL.y, OEIL.z * VZ))
    c3 = Vector((CIBLE.x, CIBLE.y, CIBLE.z * VZ))
    oc.location = o3
    oc.rotation_euler = (c3 - o3).to_track_quat("-Z", "Y").to_euler()
elif VUE == "carte":
    marge = 120
    xs_ = [p.x for p in pts_terre]
    ys_ = [p.y for p in pts_terre]
    bx0, bx1 = X0 - 350, X0 + (NX - 1) * PAS + 50
    by0, by1 = min(ys_) - 520, max(ys_) + 330
    cam.type = "ORTHO"
    W_, H_ = LARGEUR, int(LARGEUR * (by1 - by0) / (bx1 - bx0))
    cam.ortho_scale = max(bx1 - bx0, by1 - by0)
    oc.location = ((bx0 + bx1) / 2, (by0 + by1) / 2, 30000)
    oc.rotation_euler = (0, 0, 0)
else:
    W_, H_ = LARGEUR, int(round(LARGEUR / V["ratio"]))
    cam.lens = V["focale"]
    cam.sensor_width = 36
    a, p = math.radians(V["az"]), math.radians(V["plongee"])
    avant = Vector((math.sin(a) * math.cos(p), math.cos(a) * math.cos(p), -math.sin(p)))
    cible = Vector((0, 0, 0))
    oc.rotation_euler = avant.to_track_quat("-Z", "Y").to_euler()
    scene.render.resolution_x, scene.render.resolution_y = W_, H_
    if True:
        dist = 26000.0
        sx, sy = 0.0, 0.0
        for it in range(12):
            oc.location = cible - avant * dist
            cam.shift_x, cam.shift_y = sx, sy
            bpy.context.view_layer.update()
            pr = np.array([world_to_camera_view(scene, oc, q)[:2] for q in pts_terre])
            u0, v0 = pr.min(0)
            u1, v1 = pr.max(0)
            sx += (u0 + u1) / 2 - 0.5
            sy += ((v0 + v1) / 2 - 0.492) / V["ratio"]
            echelle = max((u1 - u0) / 0.955, (v1 - v0) / 0.93)
            dist *= echelle ** 0.9
scene.render.resolution_x, scene.render.resolution_y = W_, H_
bpy.context.view_layer.update()

# ------------------------------------------------------------------ points à nommer, projetés


def proj(x, y, z):
    c = world_to_camera_view(scene, oc, Vector((x, y, z * VZ)))
    return [round(c.x * W_, 1), round((1 - c.y) * H_, 1), round(c.z, 1)]


sortie = {"taille": [W_, H_], "camera": list(oc.location), "vz": VZ,
          "zones": [dict(z, px=proj(*z["xy"], z["z"])) for z in J["zones"]],
          "lieux": {k: dict(v, px=proj(*v["xy"], v["z"])) for k, v in LIEUX.items()},
          "transitions": [dict(t, px=proj(*t["xy"], t["z"])) for t in J["transitions"]],
          "sommets": [dict(t, px=proj(*t["xy"], t["z"])) for t in J["sommets"]],
          "fleuve": [proj(x, y, 0) for x, y in J["fleuve"]],
          "arete": [proj(x, y, sol(x, y)) for x, y in J["arete"]],
          "routes": [[proj(*p) for p in c] for c in J["routes"]],
          "rail": [[proj(*p) for p in c] for c in J["rail"]],
          "sentiers": [[proj(*p) for p in c] for c in J["sentiers"]],
          "reseau": [dict(rang=c["rang"], pts=[proj(*p) for p in c["pts"]]) for c in J.get("reseau", [])],
          "embruns": [proj(x, y, z / VZ) + [r, z] for x, y, z, r in embruns],
          "focale_px": 0 if VUE == "carte" else cam.lens / cam.sensor_width * W_,
          "rot": [list(r_) for r_ in oc.matrix_world.to_3x3()],
          "soleil": list(dirn),
          "px_par_m": (W_ / cam.ortho_scale if W_ >= H_ else H_ / cam.ortho_scale) if VUE == "carte" else 0}
brut = DOSSIER / "brut"
brut.mkdir(exist_ok=True)
(brut / (VUE + ".json")).write_text(json.dumps(sortie, ensure_ascii=False), encoding="utf-8")

# ------------------------------------------------------------------ rendu
note("rendu %d x %d, %d échantillons" % (W_, H_, SAMPLES))
scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
gpu = False
for t in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = t
        prefs.get_devices()
        ds = [d for d in prefs.devices if d.type == t]
        if ds:
            for d in prefs.devices:
                d.use = d.type == t
            gpu = True
            break
    except TypeError:
        pass
scene.cycles.device = "GPU" if gpu else "CPU"
note("périphérique : %s" % (prefs.compute_device_type if gpu else "CPU"))
scene.cycles.samples = SAMPLES
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.015
scene.cycles.use_denoising = True
scene.cycles.denoiser = "OPENIMAGEDENOISE"
scene.cycles.denoising_use_gpu = gpu
scene.cycles.max_bounces = 5
scene.cycles.diffuse_bounces = 2
scene.cycles.glossy_bounces = 3
scene.cycles.transparent_max_bounces = 16
scene.cycles.sample_clamp_indirect = 8
scene.render.filter_size = 1.3
vl = scene.view_layers[0]
vl.use_pass_z = True
vl.use_pass_position = True
ims = scene.render.image_settings
if hasattr(ims, "media_type"):
    ims.media_type = "MULTI_LAYER_IMAGE"
ims.file_format = "OPEN_EXR_MULTILAYER"
ims.color_depth = "16"
ims.exr_codec = "ZIP"
scene.render.filepath = str(brut / (VUE + ".exr"))
bpy.ops.render.render(write_still=True)
note("fini : " + scene.render.filepath)
