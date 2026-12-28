"""Rendus Cycles d'un secteur naturel construit par tools/nature_zone.py, avec les distances d'affichage du jeu.

    blender -b --factory-startup --python-exit-code 1 -P tools/nature/rendu.py -- <secteur.json> --passe 1 --vues arrivee,haute
        [--echantillons 40] [--echelle 100] [--planche]   (--planche : les modèles seuls, sur une table)

Images dans out/zones/<NN>/passe_N/. Les triangles des modèles sont écrits dans out/zones/<NN>/modeles_tri.json.
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Quaternion, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import modeles as MD  # noqa: E402

RACINE = Path(__file__).resolve().parents[2]
ASSETS = RACINE / "assets"
T0 = time.time()


def log(*a):
    print("[rendu %5.1f s]" % (time.time() - T0), *a, flush=True)


def lien(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


def maillage(nom, V, F, mats, col=None, uv=None, lisse=True):
    me = bpy.data.meshes.new(nom)
    V = np.asarray(V, np.float32)
    F = np.asarray(F, np.int32)
    n, m, k = len(V), len(F), F.shape[1]
    me.vertices.add(n)
    me.vertices.foreach_set("co", V.ravel())
    me.loops.add(m * k)
    me.loops.foreach_set("vertex_index", F.ravel())
    me.polygons.add(m)
    me.polygons.foreach_set("loop_start", np.arange(0, m * k, k, dtype=np.int32))
    me.update(calc_edges=True)
    for x in mats:
        me.materials.append(x)
    if col is not None:
        c = np.ones((n, 4), np.float32)
        c[:, :3] = col
        me.color_attributes.new("Col", "FLOAT_COLOR", "POINT").data.foreach_set("color", c.ravel())
    if uv is not None:
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(uv, np.float32)[F.ravel()].ravel())
    if lisse:
        me.polygons.foreach_set("use_smooth", np.ones(m, bool))
    me.update()
    return lien(bpy.data.objects.new(nom, me))


def grille(nom, x, y, Z, mats, col=None, trou=None):
    X, Y = np.meshgrid(x, y)
    ny, nx = X.shape
    V = np.column_stack([X.ravel(), Y.ravel(), Z.ravel()])
    base = np.arange(ny * nx).reshape(ny, nx)
    F = np.stack([base[:-1, :-1], base[:-1, 1:], base[1:, 1:], base[1:, :-1]], -1).reshape(-1, 4)
    if trou:
        cx, cy = (X[:-1, :-1] + X[1:, 1:]) / 2, (Y[:-1, :-1] + Y[1:, 1:]) / 2
        dedans = (cx > trou[0]) & (cx < trou[2]) & (cy > trou[1]) & (cy < trou[3])
        F = F[~dedans.ravel()]
    return maillage(nom, V, F, mats, None if col is None else col.reshape(-1, 3), V[:, :2])


# ------------------------------------------------------------------ sol
def noeud_bruit(t, vec, ech, detail=3.0):
    n = t.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = ech, detail
    t.links.new(vec, n.inputs["Vector"])
    return n.outputs["Fac"]


def calc(t, op, a, b=0.0):
    n = t.nodes.new("ShaderNodeMath")
    n.operation = op
    for i, v in enumerate((a, b)):
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            t.links.new(v, n.inputs[i])
    return n.outputs[0]


PRAIRIE = {"herbe": ("montagne/textures/aerial_grass_rock", 3.1, 0.16), "nue": ("montagne/textures/rocky_trail_02", 2.4, 0.14),
           "grain": ("textures/leafy_grass", 1.9, (4.3, 5.0, 8.2))}


def mat_sol(fichier, emprise, textures=None):
    """Couleur peinte (image en mètres de la carte) ; le grain vient des photos, herbe ou terre selon la part de terre nue."""
    m, t, b = MD._neuf("sol")
    geo = t.nodes.new("ShaderNodeNewGeometry")
    pos = geo.outputs["Position"]
    mp = t.nodes.new("ShaderNodeMapping")
    mp.vector_type = "POINT"
    sx, sy = 1 / (emprise[2] - emprise[0]), 1 / (emprise[3] - emprise[1])
    mp.inputs["Scale"].default_value = (sx, sy, 1)
    mp.inputs["Location"].default_value = (-emprise[0] * sx, -emprise[1] * sy, 0)
    t.links.new(pos, mp.inputs[0])
    img = t.nodes.new("ShaderNodeTexImage")
    img.image = bpy.data.images.load(str(fichier))
    img.image.alpha_mode = "CHANNEL_PACKED"
    img.extension = "EXTEND"
    t.links.new(mp.outputs[0], img.inputs["Vector"])
    col, terre = img.outputs["Color"], img.outputs["Alpha"]
    lointain = Path(fichier).with_name("sol_loin.png")
    if lointain.exists():                                    # les coulées ne se peignent au sol qu'au loin
        img2 = t.nodes.new("ShaderNodeTexImage")
        img2.image = bpy.data.images.load(str(lointain))
        img2.image.alpha_mode = "CHANNEL_PACKED"
        img2.extension = "EXTEND"
        t.links.new(mp.outputs[0], img2.inputs["Vector"])
        cam0 = t.nodes.new("ShaderNodeCameraData")
        f = t.nodes.new("ShaderNodeMapRange")
        f.inputs["From Min"].default_value, f.inputs["From Max"].default_value = 45.0, 170.0
        t.links.new(cam0.outputs["View Distance"], f.inputs["Value"])
        col = MD._mel(t, f.outputs[0], col, img2.outputs["Color"])

    def detail(dossier, taille, moyenne):
        m2 = t.nodes.new("ShaderNodeMapping")
        m2.inputs["Scale"].default_value = (1 / taille,) * 3
        t.links.new(pos, m2.inputs[0])
        c = MD._image(t, dossier / "diff.jpg", True, m2.outputs[0])
        lum = t.nodes.new("ShaderNodeRGBToBW")
        t.links.new(c, lum.inputs[0])
        h = MD._image(t, dossier / "disp.jpg", False, m2.outputs[0])
        return calc(t, "DIVIDE", lum.outputs[0], moyenne), h

    tx = dict(PRAIRIE, **(textures or {}))              # par secteur : [dossier sous assets/, taille (m), moyenne linéaire]
    herbe, h1 = detail(ASSETS / tx["herbe"][0], tx["herbe"][1], tx["herbe"][2])
    nue, h2 = detail(ASSETS / tx["nue"][0], tx["nue"][1], tx["nue"][2])
    d = MD._mel(t, terre, herbe, nue)

    def photo(dossier, taille, angle):
        m2 = t.nodes.new("ShaderNodeMapping")
        m2.inputs["Scale"].default_value = (1 / taille,) * 3
        m2.inputs["Rotation"].default_value = (0, 0, angle)
        t.links.new(pos, m2.inputs[0])
        return MD._image(t, dossier / "diff.jpg", True, m2.outputs[0])

    lm, taille, inverse = ASSETS / tx["grain"][0], tx["grain"][1], tx["grain"][2]
    grain = MD._mel(t, 0.5, photo(lm, taille, 0.0), photo(lm, taille * 1.95, 1.1))
    grain = MD._mel(t, terre, grain, photo(ASSETS / tx["nue"][0], 1.7, 0.4))
    cam = t.nodes.new("ShaderNodeCameraData")
    loin = t.nodes.new("ShaderNodeMapRange")
    loin.inputs["From Min"].default_value, loin.inputs["From Max"].default_value = 25.0, 140.0
    loin.inputs["To Min"].default_value, loin.inputs["To Max"].default_value = 0.75, 0.12
    t.links.new(cam.outputs["View Distance"], loin.inputs["Value"])
    d = MD._mel(t, loin.outputs[0], (1.0, 1.0, 1.0), d)
    c = MD._mel(t, 1.0, col, d, "MULTIPLY")
    pres = t.nodes.new("ShaderNodeMapRange")                  # aux pieds : la photo elle-même, teintée par la carte
    pres.inputs["From Min"].default_value, pres.inputs["From Max"].default_value = 12.0, 75.0
    pres.inputs["To Min"].default_value, pres.inputs["To Max"].default_value = 0.72, 0.0
    t.links.new(cam.outputs["View Distance"], pres.inputs["Value"])
    teinte = MD._mel(t, 1.0, grain, MD._mel(t, 0.55, (1.0, 1.0, 1.0), MD._mel(t, 1.0, col, tuple(inverse), "MULTIPLY")), "MULTIPLY")
    c = MD._mel(t, pres.outputs[0], c, teinte)
    nuance = t.nodes.new("ShaderNodeMapRange")
    nuance.inputs["From Min"].default_value, nuance.inputs["From Max"].default_value = 0.35, 0.65
    nuance.inputs["To Min"].default_value, nuance.inputs["To Max"].default_value = 0.72, 1.28
    t.links.new(noeud_bruit(t, pos, 0.55, 5.0), nuance.inputs["Value"])
    hsv = t.nodes.new("ShaderNodeHueSaturation")
    t.links.new(c, hsv.inputs["Color"])
    t.links.new(nuance.outputs[0], hsv.inputs["Value"])
    c = hsv.outputs["Color"]
    t.links.new(c, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.95
    b.inputs["Specular IOR Level"].default_value = 0.1
    bosse = t.nodes.new("ShaderNodeBump")
    bosse.inputs["Strength"].default_value, bosse.inputs["Distance"].default_value = 1.0, 0.11
    hh = MD._mel(t, terre, h1, h2)
    t.links.new(hh, bosse.inputs["Height"])
    t.links.new(bosse.outputs[0], b.inputs["Normal"])
    MD.brume(t, b.outputs[0])
    return m


def mat_couleur(nom, rug=0.95, bosse=0.0, ech=8.0):
    m, t, b = MD._neuf(nom)
    geo = t.nodes.new("ShaderNodeNewGeometry")
    n = noeud_bruit(t, geo.outputs["Position"], ech)
    r = t.nodes.new("ShaderNodeMapRange")
    r.inputs["From Min"].default_value, r.inputs["From Max"].default_value = 0.3, 0.7
    r.inputs["To Min"].default_value, r.inputs["To Max"].default_value = 0.7, 1.3
    t.links.new(n, r.inputs["Value"])
    hsv = t.nodes.new("ShaderNodeHueSaturation")
    t.links.new(MD._attr(t), hsv.inputs["Color"])
    t.links.new(r.outputs[0], hsv.inputs["Value"])
    t.links.new(hsv.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rug
    b.inputs["Specular IOR Level"].default_value = 0.15
    if bosse:
        bu = t.nodes.new("ShaderNodeBump")
        bu.inputs["Strength"].default_value, bu.inputs["Distance"].default_value = 0.8, bosse
        t.links.new(noeud_bruit(t, geo.outputs["Position"], ech * 3), bu.inputs["Height"])
        t.links.new(bu.outputs[0], b.inputs["Normal"])
    MD.brume(t, b.outputs[0])
    return m


def mat_eau():
    m, t, b = MD._neuf("eau_mare")
    b.inputs["Base Color"].default_value = (0.075, 0.068, 0.030, 1)
    b.inputs["Roughness"].default_value = 0.035
    b.inputs["IOR"].default_value = 1.33
    b.inputs["Specular IOR Level"].default_value = 0.6
    geo = t.nodes.new("ShaderNodeNewGeometry")
    bu = t.nodes.new("ShaderNodeBump")
    bu.inputs["Strength"].default_value, bu.inputs["Distance"].default_value = 0.12, 0.03
    t.links.new(noeud_bruit(t, geo.outputs["Position"], 1.6, 2.0), bu.inputs["Height"])
    t.links.new(bu.outputs[0], b.inputs["Normal"])
    return m


def piste(p, sol_z, m):
    """Piste à deux ornières et dos d'herbe, drapée sur le terrain ; ses bords meurent au ras du sol, à la couleur de la terre."""
    q = np.array(p["pts"])
    o = p["ornieres"]
    demi = o + 0.75
    prof = [(-demi, -0.015), (-o - 0.45, 0.047), (-o - 0.2, 0.055), (-o - 0.09, 0.029), (-o + 0.09, 0.027), (-o + 0.22, 0.061), (-0.28, 0.085), (0.0, 0.095),
            (0.28, 0.085), (o - 0.22, 0.061), (o - 0.09, 0.027), (o + 0.09, 0.029), (o + 0.2, 0.055), (o + 0.45, 0.047), (demi, -0.015)]
    terre, fond, dos = np.array((0.34, 0.22, 0.095)), np.array((0.19, 0.12, 0.052)), np.array((0.15, 0.14, 0.045))
    teinte = [terre, terre, terre * 0.9, fond, fond, terre * 0.85, dos * 1.25, dos * 0.85, dos * 1.25, terre * 0.85, fond, fond, terre * 0.9, terre, terre]
    T = np.gradient(q[:, :2], axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None] + 1e-9
    N = np.column_stack([-T[:, 1], T[:, 0]])
    rng = np.random.default_rng(5)
    ondule = [np.convolve(rng.normal(0, 0.16, len(q) + 8), np.ones(9) / 9, "valid") for _ in range(3)]
    V, C = [], []
    for i in range(len(q)):
        for k_, ((d, h), c) in enumerate(zip(prof, teinte)):
            bord = k_ in (0, len(prof) - 1)
            dd = d + ondule[0][i] * 0.5 + (ondule[1 if d < 0 else 2][i] * 1.4 if bord else rng.normal(0, 0.02))
            xy = q[i, :2] + N[i] * dd
            V.append((xy[0], xy[1], sol_z(xy[0], xy[1]) + h + rng.normal(0, 0.005)))
            C.append(c * rng.uniform(0.86, 1.14))
    k = len(prof)
    F = [(i * k + j, i * k + j + 1, (i + 1) * k + j + 1, (i + 1) * k + j) for i in range(len(q) - 1) for j in range(k - 1)]
    F = np.array(F)[:, ::-1]
    return maillage("piste", V, F, [m], np.array(C))


def mat_piste():
    """La couleur des sommets, avec le grain de la photo de terre : la même que le sol autour."""
    m, t, b = MD._neuf("piste")
    geo = t.nodes.new("ShaderNodeNewGeometry")
    mp = t.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / 2.4,) * 3
    t.links.new(geo.outputs["Position"], mp.inputs[0])
    dossier = ASSETS / "montagne" / "textures" / "rocky_trail_02"
    lum = t.nodes.new("ShaderNodeRGBToBW")
    t.links.new(MD._image(t, dossier / "diff.jpg", True, mp.outputs[0]), lum.inputs[0])
    d = MD._mel(t, 0.62, (1.0, 1.0, 1.0), calc(t, "DIVIDE", lum.outputs[0], 0.14))
    grain = t.nodes.new("ShaderNodeMapRange")                  # gravillons clairs et creux sombres
    grain.inputs["From Min"].default_value, grain.inputs["From Max"].default_value = 0.36, 0.64
    grain.inputs["To Min"].default_value, grain.inputs["To Max"].default_value = 0.62, 1.42
    t.links.new(noeud_bruit(t, geo.outputs["Position"], 13.0, 2.0), grain.inputs["Value"])
    d = MD._mel(t, 1.0, d, grain.outputs[0], "MULTIPLY")
    t.links.new(MD._mel(t, 1.0, MD._attr(t), d, "MULTIPLY"), b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.95
    b.inputs["Specular IOR Level"].default_value = 0.1
    bu = t.nodes.new("ShaderNodeBump")
    bu.inputs["Strength"].default_value, bu.inputs["Distance"].default_value = 1.0, 0.09
    t.links.new(MD._image(t, dossier / "disp.jpg", False, mp.outputs[0]), bu.inputs["Height"])
    t.links.new(bu.outputs[0], b.inputs["Normal"])
    MD.brume(t, b.outputs[0])
    return m


# ------------------------------------------------------------------ copies
def groupe_copies(nom, enfant):
    g = bpy.data.node_groups.new(nom, "GeometryNodeTree")
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    n = g.nodes
    e, s, i, o = n.new("NodeGroupInput"), n.new("NodeGroupOutput"), n.new("GeometryNodeInstanceOnPoints"), n.new("GeometryNodeObjectInfo")
    o.inputs["Object"].default_value = enfant

    def attr(nom_, type_):
        a = n.new("GeometryNodeInputNamedAttribute")
        a.data_type = type_
        a.inputs["Name"].default_value = nom_
        return a.outputs["Attribute"]

    r = n.new("FunctionNodeEulerToRotation")
    g.links.new(e.outputs[0], i.inputs["Points"])
    g.links.new(o.outputs["Geometry"], i.inputs["Instance"])
    g.links.new(attr("rot", "FLOAT_VECTOR"), r.inputs["Euler"])
    g.links.new(r.outputs["Rotation"], i.inputs["Rotation"])
    g.links.new(attr("ech", "FLOAT_VECTOR"), i.inputs["Scale"])
    g.links.new(i.outputs["Instances"], s.inputs[0])
    return g


def copies(nom, enfant, P, rot, ech):
    """Une copie de « enfant » par point ; rot : Euler (n, 3) ou angle autour de z (n) ; ech : échelle (n)."""
    n = len(P)
    if not n:
        return None
    me = bpy.data.meshes.new(nom)
    me.vertices.add(n)
    me.vertices.foreach_set("co", np.asarray(P, np.float32).ravel())
    rot = np.asarray(rot, np.float32)
    if rot.ndim == 1:
        rot = np.column_stack([np.zeros(n), np.zeros(n), rot]).astype(np.float32)
    ech = np.asarray(ech, np.float32)
    if ech.ndim == 1:
        ech = np.repeat(ech[:, None], 3, 1)
    me.attributes.new("rot", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", rot.ravel())
    me.attributes.new("ech", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.ascontiguousarray(ech).ravel())
    me.update()
    ob = lien(bpy.data.objects.new(nom, me))
    md = ob.modifiers.new("copies", "NODES")
    md.node_group = GROUPES.setdefault(enfant.name, groupe_copies("g_" + enfant.name, enfant))
    return ob


GROUPES = {}


def lampe_soleil(azimut, hauteur, force, couleur):
    """Soleil d'appoint, plus bas que celui du ciel : les rayons entre les troncs (degrés, azimut depuis l'est)."""
    l = bpy.data.lights.new("soleil", "SUN")
    l.energy, l.angle, l.color = force, math.radians(0.6), couleur
    o = lien(bpy.data.objects.new("soleil", l))
    a, h = math.radians(azimut), math.radians(hauteur)
    o.rotation_euler = Vector((-math.cos(a) * math.cos(h), -math.sin(a) * math.cos(h), -math.sin(h))).to_track_quat("-Z", "Y").to_euler()


def brume_volume(q, O, boite, z0):
    """Brume matinale : un volume sur le secteur, du sol jusqu'à « hauteur_m » ; le soleil y découpe des rayons."""
    m = bpy.data.materials.new("brume_volume")
    m.use_nodes = True
    t = m.node_tree
    t.nodes.remove(t.nodes["Principled BSDF"])
    v = t.nodes.new("ShaderNodeVolumePrincipled")
    v.inputs["Color"].default_value = (*q.get("couleur", (0.92, 0.94, 0.95)), 1)
    v.inputs["Density"].default_value = q["densite"]
    v.inputs["Anisotropy"].default_value = q.get("anisotropie", 0.6)
    t.links.new(v.outputs[0], t.nodes["Material Output"].inputs["Volume"])
    g = q.get("marge_m", 150.0)
    x0, y0, x1, y1 = boite[0] - O[0] - g, boite[1] - O[1] - g, boite[2] - O[0] + g, boite[3] - O[1] + g
    za, zb = z0 - 40.0, z0 + q.get("hauteur_m", 60.0)
    V = [(x0, y0, za), (x1, y0, za), (x1, y1, za), (x0, y1, za), (x0, y0, zb), (x1, y0, zb), (x1, y1, zb), (x0, y1, zb)]
    F = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return maillage("brume", V, F, [m], lisse=False)


# ------------------------------------------------------------------ scène
def ciel(azimut_voulu, force=1.0):
    """Ciel à cumulus (Poly Haven), tourné pour que le soleil soit à l'azimut voulu (degrés depuis l'est, sens direct)."""
    w = bpy.data.worlds.new("ciel")
    bpy.context.scene.world = w
    w.use_nodes = True
    t = w.node_tree
    im = bpy.data.images.load(str(ASSETS / "skies" / "kloofendal_48d_partly_cloudy_puresky.hdr"))
    W, H = im.size
    px = np.empty(W * H * 4, np.float32)
    im.pixels.foreach_get(px)
    lum = px.reshape(H, W, 4)[..., :3].sum(-1)
    fort = np.argwhere(lum > lum.max() * 0.5)
    lig, col = fort.mean(axis=0)
    u = (col + 0.5) / W
    az_image = (0.5 - u) * 360.0                       # direction du soleil dans l'image non tournée
    elev = ((lig + 0.5) / H - 0.5) * 180.0
    tc, mp, env = t.nodes.new("ShaderNodeTexCoord"), t.nodes.new("ShaderNodeMapping"), t.nodes.new("ShaderNodeTexEnvironment")
    env.image = im
    mp.inputs["Rotation"].default_value[2] = math.radians(az_image - azimut_voulu)
    t.links.new(tc.outputs["Generated"], mp.inputs[0])
    t.links.new(mp.outputs[0], env.inputs[0])
    bg = t.nodes["Background"]
    t.links.new(env.outputs[0], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = force
    log("soleil du ciel : hauteur %.0f°" % elev)


def scene_(echantillons, echelle):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    pr = bpy.context.preferences.addons["cycles"].preferences
    for typ in ("OPTIX", "CUDA"):
        try:
            pr.compute_device_type = typ
            pr.get_devices()
            for d in pr.devices:
                d.use = d.type == typ
            sc.cycles.device = "GPU"
            break
        except Exception:
            continue
    sc.cycles.samples = echantillons
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.03
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces, sc.cycles.diffuse_bounces, sc.cycles.glossy_bounces = 6, 2, 3
    sc.cycles.transparent_max_bounces, sc.cycles.transmission_bounces = 8, 4
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1600, 900, echelle
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = 0.15
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 92
    return sc


def fabriquer(catalogue, noms):
    res, tri = {}, {}
    for n in noms:
        ob, loin, pts = MD.build(n, catalogue[n])
        res[n] = (ob, loin, pts)
        tri[n] = [MD.triangles(ob), MD.triangles(loin) if loin else 0]
        if tri[n][0] > 20000:
            log(n, tri[n])
    return res, tri


def papillons():
    """Modèles de papillons : grappes pendantes, plaques posées sur l'écorce, papillon en vol."""
    ms = [MD.mats()["aile"]]
    res = {}
    for i in range(3):
        res["grappe%d" % i] = MD.grappe_monarques("nat_grappe%d" % i, MD.rngd("grappe%d" % i)).objet("nat_grappe_monarques_%d" % i, ms, False)
    res["plaque"] = MD.plaque_monarques("nat_plaque", MD.rngd("plaque")).objet("nat_plaque_monarques", ms, False)
    res["volant"] = MD.volant("nat_volant", MD.rngd("volant")).objet("nat_monarque", ms, False)
    return res


def monarques(chene, pap, pose, nombre_volants):
    """Grappes pendantes sur quelques branches, quelques plaques sur le tronc, peu de papillons en vol."""
    pts = chene[2]
    x, y, z, cap, e = pose
    R = np.array(((math.cos(cap), -math.sin(cap), 0), (math.sin(cap), math.cos(cap), 0), (0, 0, 1)))
    monde = lambda p: np.asarray(p) @ R.T * e + (x, y, z)
    rng = np.random.default_rng(1926)
    g = monde(np.array([p for p, _ in pts["grappes"]]))
    for i in range(3):
        q = g[i::3]
        copies("grappes%d" % i, pap["grappe%d" % i], q, rng.uniform(0, 6.283, len(q)), rng.uniform(0.75, 1.4, len(q)))
    E = pts["ecorce"]
    P = monde(np.array([p for p, _ in E]))
    N = np.array([n for _, n in E]) @ R.T
    # sur l'écorce : seulement du côté ouest et sud-ouest, à l'abri
    az = np.arctan2(N[:, 1], N[:, 0])
    garde = (np.abs((az - 3.6 + math.pi) % (2 * math.pi) - math.pi) < 0.75) & (rng.random(len(P)) < 0.3)
    rot = np.array([Vector(n).to_track_quat("Z", "Y").to_euler() for n in N[garde]])
    copies("plaques", pap["plaque"], P[garde], rot, rng.uniform(0.75, 1.25, int(garde.sum())))
    n = nombre_volants
    a = rng.uniform(0, 6.283, n)
    h = rng.beta(1.4, 1.8, n) * 14 + 0.8
    r = rng.uniform(4, 22, n)
    V = np.column_stack([x + r * np.cos(a), y + r * np.sin(a), z + h])
    rot = np.column_stack([rng.normal(0, 0.4, n), rng.normal(0, 0.35, n), a + 1.57 + rng.normal(0, 0.7, n)])
    copies("volants", pap["volant"], V, rot, rng.uniform(0.85, 1.25, n))


def alignes(q, sol_z):
    """Rotations (Euler) qui couchent les copies sur la pente du sol, puis les tournent autour de leur axe."""
    res = np.zeros((len(q), 3))
    for i, (x, y, cap) in enumerate(q[:, (0, 1, 3)]):
        n = Vector((-(sol_z(x + 0.6, y) - sol_z(x - 0.6, y)) / 1.2, -(sol_z(x, y + 0.6) - sol_z(x, y - 0.6)) / 1.2, 1.0))
        res[i] = (Vector((0, 0, 1)).rotation_difference(n.normalized()) @ Quaternion((0, 0, 1), cap)).to_euler()
    return res


def lire_copies(dossier, s):
    res = {}
    for e in s["poses"]:
        if "fichier" in e:
            a = np.fromfile(dossier / "donnees" / e["fichier"], "<f4").reshape(-1, 5).astype(float)
        else:
            a = np.array(e["poses"], float)[:, :5]
        res[e["asset"]] = a
    # le paysage de fond : posé sur le sol que l'image montre à cet endroit
    sol = np.load(dossier / "rendu" / "sol.npz")

    def lit(Z, x, y, x0, y0, pas):
        j, i = np.clip((x - x0) / pas, 0, Z.shape[1] - 1.001), np.clip((y - y0) / pas, 0, Z.shape[0] - 1.001)
        c, l = j.astype(int), i.astype(int)
        u, v = i - l, j - c
        return (Z[l, c] * (1 - v) + Z[l, c + 1] * v) * (1 - u) + (Z[l + 1, c] * (1 - v) + Z[l + 1, c + 1] * v) * u

    az, al, bz, bl = sol["az"].astype(float), sol["al"], sol["bz"].astype(float), sol["bl"]
    for f in (dossier / "donnees" / "fond.json", dossier / "rendu" / "fond_hors_zone.json"):
        if not f.exists():
            continue
        for nom, a in json.loads(f.read_text(encoding="utf-8"))["poses"].items():
            if not a:
                continue
            a = np.array(a, float)
            x, y = a[:, 0], a[:, 1]
            dedans = (x > al[0] + 8) & (x < al[0] + (az.shape[1] - 2) * al[2]) & (y > al[1] + 8) & (y < al[1] + (az.shape[0] - 2) * al[2])
            a[:, 2] = np.where(dedans, lit(az, x, y, al[0], al[1], al[2]), lit(bz, x, y, bl[0], bl[1], bl[2]) + 0.6) - 0.1
            res[nom] = np.concatenate([res[nom], a]) if nom in res else a
    return res


def voisins_de(cam, a, champ):
    """Indices des copies vues ou proches (pour les ombres) depuis la caméra."""
    d = a[:, :2] - cam[:2]
    r = np.hypot(d[:, 0], d[:, 1])
    return r, d


def planche(catalogue, dossier, echantillons):
    """Tous les modèles côte à côte, pour les juger de près."""
    sc = scene_(echantillons, 100)
    MD.MATS.clear()
    faits, tri = fabriquer(catalogue, [n for n in catalogue if catalogue[n]["fab"] not in ("arbre", "chene_monarques", "buisson")])
    pap = papillons()
    obs = [f[0] for f in faits.values()] + [pap["grappe0"], pap["plaque"], pap["volant"]]
    for i, ob in enumerate(obs):
        lien(ob)
        ob.location = ((i % 8) * 1.15, -(i // 8) * 1.5, 0.3 if ob.name.startswith("nat_grappe") or ob.name == "nat_monarque" else 0)
        if ob.name == "nat_monarque":
            ob.scale = (4, 4, 4)
        if ob.name.startswith("nat_branche"):
            ob.scale = (0.45,) * 3
    ciel(235)
    maillage("table", [(-3, 3, -0.005), (11, 3, -0.005), (11, -9, -0.005), (-3, -9, -0.005)], [(0, 3, 2, 1)], [mat_couleur("table")],
             np.array([(0.16, 0.13, 0.08)] * 4))
    cam = bpy.data.cameras.new("cam")
    cam.lens = 55
    c = lien(bpy.data.objects.new("cam", cam))
    sc.camera = c
    c.location = (4.0, -12.0, 7.2)
    c.rotation_euler = (Vector((4.0, -3.0, 0.2)) - c.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = str(dossier / "planche_modeles.jpg")
    bpy.ops.render.render(write_still=True)
    log("planche", tri)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("secteur")
    a.add_argument("--passe", default="0")
    a.add_argument("--vues", default="arrivee")
    a.add_argument("--echantillons", type=int, default=40)
    a.add_argument("--echelle", type=int, default=100)
    a.add_argument("--planche", action="store_true")
    a.add_argument("--duree", type=float, default=150.0, help="ne plus commencer de vue après ce temps (s)")
    a = a.parse_args(sys.argv[sys.argv.index("--") + 1:])
    secteur = json.loads((RACINE / a.secteur).read_text(encoding="utf-8"))
    catalogue = json.loads((RACINE / secteur["modeles"]).read_text(encoding="utf-8"))["modeles"]
    base = RACINE / secteur["sortie"]
    dossier = base / ("passe_%s" % a.passe)
    dossier.mkdir(parents=True, exist_ok=True)
    if a.planche:
        planche(catalogue, dossier, a.echantillons)
        return
    s = json.loads((base / "donnees" / "secteur.json").read_text(encoding="utf-8"))
    sol = np.load(base / "rendu" / "sol.npz")
    vues = json.loads((base / "rendu" / "vues.json").read_text(encoding="utf-8"))
    cop = lire_copies(base, s)
    sc = scene_(a.echantillons, a.echelle)
    MD.MATS.clear()
    GROUPES.clear()
    # tout est recentré : de petites coordonnées pour le lancer de rayons
    O = np.array(((secteur["boite"][0] + secteur["boite"][2]) / 2, (secteur["boite"][1] + secteur["boite"][3]) / 2, 0.0))
    fine = sol["fine"]
    Z = sol["z"].astype(float)
    xs, ys = np.arange(fine[0], fine[2] + 0.5) - O[0], np.arange(fine[1], fine[3] + 0.5) - O[1]
    reglages = secteur.get("rendu", {})
    ms = mat_sol(base / "rendu" / "sol.png", (fine[0] - O[0], fine[1] - O[1], fine[2] - O[0], fine[3] - O[1]), reglages.get("textures_sol"))
    grille("sol", xs, ys, Z, [ms])
    mc = mat_couleur("alentour", bosse=0.25, ech=0.7)
    az, al, ac = sol["az"], sol["al"], sol["ac"]
    ax = al[0] + np.arange(az.shape[1]) * al[2] - O[0]
    ay = al[1] + np.arange(az.shape[0]) * al[2] - O[1]
    grille("alentour", ax, ay, az, [mc], ac, trou=(fine[0] - O[0] + 8, fine[1] - O[1] + 8, fine[2] - O[0] - 8, fine[3] - O[1] - 8))
    bz, bl, bc = sol["bz"], sol["bl"], sol["bc"]
    bx = bl[0] + np.arange(bz.shape[1]) * bl[2] - O[0]
    by = bl[1] + np.arange(bz.shape[0]) * bl[2] - O[1]
    grille("lointains", bx, by, bz, [mat_couleur("lointains", bosse=2.0, ech=0.08)], bc, trou=(ax[0] + 40, ay[0] + 40, ax[-1] - 40, ay[-1] - 40))

    def sol_z(x, y):                                   # x, y en coordonnées de la carte
        j = min(max(x - fine[0], 0), Z.shape[1] - 1.001)
        i = min(max(y - fine[1], 0), Z.shape[0] - 1.001)
        b, c = int(j), int(i)
        u, v = i - c, j - b
        return (Z[c, b] * (1 - v) + Z[c, b + 1] * v) * (1 - u) + (Z[c + 1, b] * (1 - v) + Z[c + 1, b + 1] * v) * u

    mp = mat_piste()
    for p in s["traces"]["pistes"]:
        o = piste(p, sol_z, mp)
        o.location = (-O[0], -O[1], 0)
    for m in s["propre"]["mares"]:
        V = np.array(m["contour"]) - O
        V[:, 2] = m["niveau"]
        n = len(V)
        V = np.vstack([V, V.mean(axis=0)])
        maillage("mare", V, [(i, (i + 1) % n, n) for i in range(n)], [mat_eau()], lisse=False)
    fer = mat_couleur("fil", rug=0.55)
    for k, f in enumerate(s["traces"]["clotures"]):
        P = np.array(f) - O
        for i in range(len(P) - 1):
            d = P[i + 1] - P[i]
            w = np.cross(d, (0, 0, 1.0))
            w /= np.linalg.norm(w) + 1e-9
            u = np.cross(w, d)
            u /= np.linalg.norm(u) + 1e-9
            mi = (P[i] + P[i + 1]) / 2 - (0, 0, 0.035)
            V = []
            for p in (P[i], mi, P[i + 1]):
                V += [p + w * 0.004, p + u * 0.004, p - w * 0.004, p - u * 0.004]
            F = [(q * 4 + j, q * 4 + (j + 1) % 4, q * 4 + 4 + (j + 1) % 4, q * 4 + 4 + j) for q in range(2) for j in range(4)]
            maillage("fil", V, F, [fer], np.array([(0.075, 0.060, 0.048)] * len(V)), lisse=False)
    log("terrain et ouvrages prêts")

    noms = sorted(set(cop) | {"nat_bordure_a"})
    faits, tri = fabriquer(catalogue, noms)
    pap = papillons()
    tri.update({"nat_grappe_monarques": [MD.triangles(pap["grappe0"]), 0], "nat_plaque_monarques": [MD.triangles(pap["plaque"]), 0],
                "nat_monarque": [MD.triangles(pap["volant"]), 0]})
    (base / "modeles_tri.json").write_text(json.dumps(tri, indent=0), encoding="utf-8")
    log("modèles faits :", sum(t[0] for t in tri.values()), "triangles uniques")
    chene = faits.get("nat_chene_monarques")
    if chene:
        a_ = cop["nat_chene_monarques"][0]
        nb = next((q["nombre"] for q in s["vie"]["animaux"] if q["espece"] == "monarque"), 200)
        monarques(chene, pap, (a_[0] - O[0], a_[1] - O[1], a_[2], a_[3], a_[4]), nb)
    B = sol["bande"].astype(float)
    if len(B):
        copies("bande", faits["nat_bordure_a"][0], B[:, :3] - O, B[:, 3], np.column_stack([B[:, 4], B[:, 4], B[:, 4] * 0.9]))

    ciel(reglages.get("ciel_azimut", 232.0), reglages.get("ciel_force", 1.0))       # prairie : après-midi, soleil au sud-ouest
    if "soleil" in reglages:
        q = reglages["soleil"]
        lampe_soleil(q["azimut"], q["hauteur"], q["force"], q.get("couleur", (1.0, 0.92, 0.80)))
    volume = None
    if "brume" in reglages:
        q = reglages["brume"]
        volume = brume_volume(q, O, secteur["boite"], float(np.median(Z)))
    expo = reglages.get("exposition", 0.15)
    rebonds = (sc.cycles.max_bounces, sc.cycles.diffuse_bounces)
    cam = bpy.data.cameras.new("cam")
    cam.clip_end = 20000
    c = lien(bpy.data.objects.new("cam", cam))
    sc.camera = c
    pire = 0.0
    for nom in a.vues.split(","):
        if time.time() - T0 + pire > a.duree:
            log("reste à rendre :", nom)
            continue
        debut = time.time()
        v = vues[nom]
        bpy.context.scene.view_settings.exposure = expo + v.get("exposition", 0.0)      # l'œil s'adapte sous la ramure
        sc.cycles.max_bounces, sc.cycles.diffuse_bounces = v.get("rebonds", rebonds)
        if volume:                                      # « brume » d'une vue : part de la densité (vue haute, ciel)
            volume.data.materials[0].node_tree.nodes["Principled Volume"].inputs["Density"].default_value = reglages["brume"]["densite"] * v.get("brume", 1.0)
        de, vers = np.array(v["de"]), np.array(v["vers"])
        cam.lens = v["focale"]
        c.location = tuple(de - O)
        c.rotation_euler = Vector(tuple(vers - de)).to_track_quat("-Z", "Y").to_euler()
        champ = math.atan(18.0 / v["focale"])
        axe = math.atan2(vers[1] - de[1], vers[0] - de[0])
        lots, total = [], 0
        for n, arr in cop.items():
            d = arr[:, :2] - de[:2]
            r = np.hypot(d[:, 0], d[:, 1])
            ecart = np.abs((np.arctan2(d[:, 1], d[:, 0]) - axe + math.pi) % (2 * math.pi) - math.pi)
            p, l = catalogue[n]["proche"], catalogue[n]["loin"]
            l = 1e9 if l is None else l
            gros = catalogue[n]["rayon"]
            # « ombre_m » : un grand arbre hors du champ jette encore son ombre dans l'image
            vu = (ecart < champ + 0.08 + np.arctan2(gros * 1.5 + 2.0, r + 1e-3)) | (r < 14 + gros) | (r < catalogue[n].get("ombre_m", 0.0))
            pres = vu & (r < p + (60 if nom in ("haute",) else 0))
            loin = vu & ~pres & (r < max(l, p))
            ob, obl, _ = faits[n]
            if obl is None:
                pres |= loin
                loin = loin & False
            for o_, m_, suf in ((ob, pres, ""), (obl, loin, "_l")):
                if o_ is not None and m_.any():
                    q = arr[m_]
                    lots.append(copies(n + suf, o_, q[:, :3] - O, alignes(q, sol_z) if catalogue[n].get("aligne") else q[:, 3], q[:, 4]))
                    total += len(q)
        log(nom, ":", total, "copies affichées")
        sc.render.filepath = str(dossier / (nom + ".jpg"))
        bpy.ops.render.render(write_still=True)
        log(nom, "rendu")
        pire = max(pire, time.time() - debut)
        for o_ in lots:
            me = o_.data
            bpy.data.objects.remove(o_)
            bpy.data.meshes.remove(me)


if __name__ == "__main__":
    main()
