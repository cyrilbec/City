"""Construit la ville 3D depuis city.json, puis enregistre un .blend et des rendus.

blender -b --factory-startup -P blender/build_city.py -- out/vieux_carre [--shots cathedrale,rue]
        [--samples 128] [--scale 100] [--no-save]
"""
import argparse
import json
import math
import random
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

import alentours  # noqa: E402
import commerce  # noqa: E402
import cours  # noqa: E402
import interieur  # noqa: E402
import landmarks  # noqa: E402
import napoleon  # noqa: E402
import leger  # noqa: E402
import materials  # noqa: E402
import meteo  # noqa: E402
import modules  # noqa: E402
import nature  # noqa: E402
import night as nuit  # noqa: E402
import optique  # noqa: E402
import people  # noqa: E402
import photo  # noqa: E402
import signs  # noqa: E402
import streetlife  # noqa: E402
import toits  # noqa: E402
import usure  # noqa: E402
import vegetal_mur  # noqa: E402
import vehicles  # noqa: E402
from buildings import Z0, Builder  # noqa: E402
from meshbuf import ID, Frame, Instances, MeshBuf  # noqa: E402
from street import street_details  # noqa: E402

T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


def args():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--shots", default="all")
    ap.add_argument("--samples", type=int, default=160)
    ap.add_argument("--scale", type=int, default=100)
    ap.add_argument("--no-save", action="store_true")
    ap.add_argument("--nuit", action="store_true", help="scène à visiter de nuit (ville_nuit.blend)")
    ap.add_argument("--meteo", default="soleil", choices=meteo.CHOIX, help="ambiance de jour : soleil (défaut), couvert, pluie, brume")
    return ap.parse_args(sys.argv[sys.argv.index("--") + 1:])


def prism(b, pts, z0, z1, side, top):
    n = len(pts)
    b.face([(*p, z1) for p in pts], top)
    for i in range(n):
        p, q = pts[i], pts[(i + 1) % n]
        b.face([(*p, z0), (*q, z0), (*q, z1), (*p, z1)], side)


def inset(pts, d):
    sys_poly = __import__("cityforge.geom", fromlist=["Poly"]).Poly(pts)
    return sys_poly.inset(d).pts


def ground(city, coll, inst):
    b = MeshBuf()
    x0, y0, x1, y1 = city["bounds"]
    far = 14000
    w = city["water"]
    gx0, gy0, gx1, gy1 = x0 - far, y0 - far, x1 + far, y1 + far
    streets = city["streets"]
    edge = max(s["width"] for s in streets.values()) / 2 + 4
    south = w and max(p[1] for p in w) < y0                # fleuve au sud : berge dessinée par alentours.riverfront
    sy = edge
    if south:                                              # la chaussée du bord s'arrête à sa vraie largeur
        rue = next((s["street"] for s in city["centerlines"] if max(p[1] for p in s["pts"]) < y0 + .5), None)
        if rue:
            sy = (streets[rue]["width"] - 2 * streets[rue]["sidewalk"]) / 2
    if w:
        wx, wy = [p[0] for p in w], [p[1] for p in w]
        b.face([(*p, -.0 if south else -3.2) for p in w], "water")
        if max(wy) < y0:
            gy0 = max(wy)
        elif min(wy) > y1:
            gy1 = min(wy)
        elif max(wx) < x0:
            gx0 = max(wx)
        else:
            gx1 = min(wx)
    # chaussée sous la ville, prairie au-delà
    b.flat(ID, x0 - edge, x1 + edge, y0 - sy, y1 + edge, 0, "asphalt")
    b.flat(ID, gx0, gx1, gy0, gy1, -.06, "plain")
    if south:
        alentours.riverfront(city, b, inst, y0 - sy, gx0, gx1)
    for B in city["blocks"]:
        slab = B["slab"]["pts"]
        prism(b, slab, 0, .15, "curb", "curb")
        prism(b, inset(slab, .18), .15, Z0 - .004, "curb", "sidewalk")          # les tronçons de usure.py sont posés à Z0
        if B["kind"] == "park":
            prism(b, B["land"]["pts"], Z0, Z0 + .03, "curb", "grass")
    rng, rv = random.Random(5), random.Random(6)
    for P in city["parcels"]:
        m = "grass" if P["use"] not in ("built", "landmark") else rng.choice(("brickpave", "brickpave", "flagstone"))
        b.face([(*p, Z0 + .012) for p in P["poly"]["pts"]], m)
    # murs de clôture : aucune cour ne reste ouverte sur la rue
    detached = {B["parcel"] for B in city["buildings"] if B["style"] in ("suburban_house", "shotgun_house")}
    for P in city["parcels"]:
        pts, labs = P["poly"]["pts"], P["poly"]["edges"]
        for i, lab in enumerate(labs):
            if lab in streets and P["id"] not in detached and not (P["use"] == "built" and lab == P["front"]) and P["use"] != "landmark":
                p, q = pts[i], pts[(i + 1) % len(pts)]
                L = math.dist(p, q)
                F = Frame((*p, Z0), ((q[0] - p[0]) / L, (q[1] - p[1]) / L))
                b.box(F, .02, L - .02, .22, .44, 0, 2.7, "brick", "#80493a")
                b.box(F, .02, L - .02, .19, .48, 2.7, 2.8, "curb")
                if city["subtropical"]:                              # la verdure des cours déborde sur la rue
                    s = rv.uniform(1, 3)
                    while s < L - 1:
                        if rv.random() < .55:
                            inst.add(rv.choice(("lierre0", "lierre1", "bougainvillier")), F.p(s, .2, 0), F.angle, (1., 1, rv.uniform(.72, .9)))
                        s += rv.uniform(2.2, 5)
    if city.get("outskirts", "none") != "none":
        alentours.surroundings(city, b, inst)
        nuit.skyline(city, b)
        b.build("sol", coll)
        return
    # lisière d'arbres : masque l'horizon vide au bout des rues
    rx, ry = (x1 - x0) / 2 + edge + 30, (y1 - y0) / 2 + edge + 30
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    for ring in range(3):
        n = int(4 * (rx + ry) / 9)
        for k in range(n):
            t = k / n * 4
            s, f = int(t), (t % 1) * 2 - 1
            X, Y = rx + ring * 14, ry + ring * 14
            x, y = ((f * X, -Y), (X, f * Y), (-f * X, Y), (-X, -f * Y))[s]
            x, y = cx + x + rng.uniform(-4, 4), cy + y + rng.uniform(-4, 4)
            if gy0 + 40 < y < gy1 - 5 and gx0 + 5 < x < gx1 - 5:
                inst.add(f"tree{rng.randrange(3)}", (x, y, 0), rng.uniform(0, 6), rng.uniform(1., 1.6))
    nuit.skyline(city, b)
    b.build("sol", coll)


def props(city, inst):
    lamp = "street_lantern" if city["lamp"] == "lantern" else "modern_lamp"
    rng = random.Random(3)
    for p in city["props"]:
        pos, t = (*p["pos"], Z0), p["type"]
        if t == "street_lamp":
            inst.add(lamp, pos, p["rot"])
        elif t == "courtyard_tree":
            continue                                       # plantés par cours.py, qui garde les couronnes hors des toits
        else:
            inst.add(f"tree{rng.randrange(3)}", pos, p["rot"], p["scale"] * (.75 if t == "street_tree" else 1.))


def world(elev, azim, night, city):
    """azim : direction du soleil dans le plan de la ville, en degrés depuis +x."""
    sc = bpy.context.scene
    W = sc.world or bpy.data.worlds.new("World")
    sc.world = W
    W.use_nodes = True
    nt = W.node_tree
    nt.nodes.clear()
    out, bg, sky = nt.nodes.new("ShaderNodeOutputWorld"), nt.nodes.new("ShaderNodeBackground"), nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_elevation = math.radians(elev)
    sky.sun_rotation = math.radians(90 - azim)
    sky.sun_size = math.radians(.8)
    sky.aerosol_density = 1.6
    # voile nuageux léger, projeté sur un plafond plat
    co, sep, div = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeSeparateXYZ"), nt.nodes.new("ShaderNodeVectorMath")
    mx = nt.nodes.new("ShaderNodeMath"); mx.operation = "MAXIMUM"; mx.inputs[1].default_value = .04
    cmb = nt.nodes.new("ShaderNodeCombineXYZ")
    div.operation = "DIVIDE"
    L = nt.links.new
    L(co.outputs["Generated"], sep.inputs[0]); L(sep.outputs[2], mx.inputs[0])
    for i in range(3):
        L(mx.outputs[0], cmb.inputs[i])
    L(co.outputs["Generated"], div.inputs[0]); L(cmb.outputs[0], div.inputs[1])
    no = nt.nodes.new("ShaderNodeTexNoise")
    L(div.outputs[0], no.inputs["Vector"])
    for k, v in (("Scale", .9), ("Detail", 10), ("Roughness", .58), ("Distortion", .35)):
        no.inputs[k].default_value = v
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.interpolation_type = "SMOOTHSTEP"
    L(no.outputs[0], mr.inputs[0])
    for i, v in ((1, .5), (2, .74), (3, 0), (4, .78)):
        mr.inputs[i].default_value = v
    hz = nt.nodes.new("ShaderNodeMapRange"); L(sep.outputs[2], hz.inputs[0])
    hz.inputs[1].default_value, hz.inputs[2].default_value = .02, .22
    mu = nt.nodes.new("ShaderNodeMath"); mu.operation = "MULTIPLY"
    L(mr.outputs[0], mu.inputs[0]); L(hz.outputs[0], mu.inputs[1])
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"
    L(mu.outputs[0], mix.inputs[0]); L(sky.outputs[0], mix.inputs[6])
    mix.inputs[7].default_value = CLOUD[night]
    # sous l'horizon, on prolonge la brume
    hb = nt.nodes.new("ShaderNodeMapRange"); L(sep.outputs[2], hb.inputs[0])
    for i, v in ((1, -.004), (2, .05), (3, 1.), (4, 0.)):
        hb.inputs[i].default_value = v
    m2 = nt.nodes.new("ShaderNodeMix"); m2.data_type = "RGBA"
    L(hb.outputs[0], m2.inputs[0]); L(mix.outputs[2], m2.inputs[6])
    m2.inputs[7].default_value = HAZE[night]
    L(m2.outputs[2], bg.inputs[0]); L(bg.outputs[0], out.inputs[0])


HDR = 3.7                                        # écart d'exposition entre le ciel calculé et le ciel photographié
SIZE = {"photo": (1080, 1486), "statue": (1500, 1000), "napoleon": (1620, 1080)}      # cadrages des photos de référence
SHIFT = {"photo": .23, "napoleon": .0}                              # décentrement : verticales droites, comme sur la photo
INTERIEUR = {"entree", "orgue"}                     # vues dans la cathédrale : rien à dégager dans la rue
HAZE = {False: (6.6, 7.4, 8.4, 1), True: (.12, .12, .2, 1)}
CLOUD = {False: (9., 9.2, 9.6, 1), True: (.35, .3, .38, 1)}


def shots(city):
    """Points de vue nommés : position, cible (repère de la ville), focale, hauteur du soleil, azimut, nuit, exposition."""
    out = {}
    lm = {l["type"]: l for l in city["landmarks"]}
    if "st_louis_cathedral" in lm:
        c, sq = lm["st_louis_cathedral"], lm["jackson_square"]
        F, S = Frame(c["origin"], (math.cos(c["angle"]), math.sin(c["angle"]))), Frame(sq["origin"], (math.cos(sq["angle"]), math.sin(sq["angle"])))
        D = sq["depth"]
        out["cathedrale"] = (S.p(-2.2, 12, 1.75), F.p(.6, 0, 15.5), 26, 27, -158, False, -3.5)
        out["photo"] = (S.p(0, D / 2 + 24.4, 1.7), F.p(0, 4, 1.7 - .16), 26.4, 45, -143, False, -3.5)
        out["statue"] = (S.p(0, D / 2 - 29.2, 1.6), S.p(.15, D / 2, 6.75), 145, 45, -143, False, -3.5)
        out["square"] = (S.p(.6, D / 2 - 35, 1.7), F.p(0, 0, 12.5), 24, 45, -143, False, -3.5)
        out["facade"] = (F.p(-15.5, -11.5, 1.75), F.p(1.5, 6, 14.5), 15, 27, -158, False, -3.5)
        out["aerien"] = (S.p(-62, -95, 62), F.p(8, 0, 4), 28, 30, -150, False, -3.4)
        out["aerien2"] = (S.p(-60, -60, 170), S.p(5, 70, 0), 28, 30, -150, False, -3.4)                 # plus haut et plus penchée : les cœurs d'îlots
        out["berge"] = (S.p(-40, -4.2, 1.7), S.p(18, -42, 2.6), 24, 45, -143, False, -3.3)               # Decatur, le parc d'artillerie et le fleuve
        out["nuit_berge"] = (S.p(-40, -4.2, 1.7), S.p(18, -42, 3.2), 24, -5., 160, "bleu", .5)         # la berge, de nuit
        w = sq["width"] / 2
        out["artistes"] = (S.p(w + 5.2, 6, 1.65), S.p(w + .6, 60, 3.4), 24, 45, -143, False, -3.3)
        out["chevet"] = (F.p(-24, 92, 22), F.p(2, 48, 12), 26, 40, -35, False, -3.2)         # contrôle de la nef et du toit
        I = lambda x, y, z: F.p(x, 4.5 + y, .81 + z)                # repère du plan de l'intérieur (interieur.py) : seuil de la porte
        out["entree"] = (I(0, -.25, 1.65), I(0, 45, 6), 18, 45, -143, False, -2.4)                 # de la porte vers la nef
        out["orgue"] = (I(0, 40, 1.65), I(0, 2, 11), 24, 45, -143, False, -2.4)                    # la tribune et l'orgue, depuis la nef
        st = {}
        for s in city["centerlines"]:
            st.setdefault(s["street"], []).extend(s["pts"])
        ry = sum(p[1] for p in st["Royal St"]) / len(st["Royal St"])
        xs = sorted({round(p[0]) for p in st["Royal St"]})
        out["rue"] = ((xs[3] + 14, ry - 1.6, 1.7), (xs[4] + 10, ry + 1.2, 4.4), 24, 42, -158, False, -2.2)
        # carrefour de Royal et St. Ann : galerie qui tourne l'angle
        ax = sum(p[0] for p in st["St. Ann St"]) / len(st["St. Ann St"])
        out["angle"] = ((ax - 5.2, ry - 3.4, 1.7), (ax + 9, ry + 7.5, 4.9), 22, 42, -158, False, -2.6)
        by = sum(p[1] for p in st["Bourbon St"]) / len(st["Bourbon St"])
        out["nuit"] = ((xs[6] - 16, by - .9, 1.7), (xs[5] - 10, by + .6, 4.6), 26, -4., 160, "bleu", .6)
        out["nuit_cathedrale"] = (S.p(.4, -34, 7.2), F.p(0, 0, 15.2), 46, -5., 160, "violet", .35)
        out["nuit_place"] = (S.p(w - 27, D + 4.6, 1.7), S.p(w + 13, D + 8.5, 4.3), 25, -5., 160, "orange", .3)
        out["couchant"] = (S.p(-3.2, 15, 1.8), F.p(0, 0, 14.5), 28, 1., 160, "couchant", -.3)
        out["orleans"] = ((sum(p[0] for p in st["Orleans St"]) / len(st["Orleans St"]) - 1., by + 30, 1.7), F.p(0, 50, 17), 38, 40, -35, False, -3.0)
    else:
        x0, y0, x1, y1 = city["bounds"]
        out["aerien"] = ((x0 * .75, y0 * 1.15, max(90, (x1 - x0) * .2)), (0, 0, 5), 30, 32, -140, False, -3.4)
        c = city["centerlines"][len(city["centerlines"]) // 2]["pts"]
        u = Vector((c[1][0] - c[0][0], c[1][1] - c[0][1], 0)).normalized()
        out["rue"] = ((c[0][0] + u.x * 4, c[0][1] + u.y * 4, 1.7), (c[1][0] + u.x * 20, c[1][1] + u.y * 20, 6), 24, 45, -70, False, -2.8)
    if "napoleon_house" in lm:                   # du carrefour, l'angle de la rue St. Louis et de Chartres : cadrage des photos de l'angle
        n = lm["napoleon_house"]
        N, w = Frame(n["origin"], (math.cos(n["angle"]), math.sin(n["angle"]))), n["width"] / 2
        out["napoleon"] = (N.p(-w - 10.9, -11.3, 2.3), N.p(-w + .9, 1.5, 7.4), 24, 44, -72, False, -2.9)
    return out


def main():
    a = args()
    d = Path(a.dir)
    city = json.loads((d / "city.json").read_text(encoding="utf-8"))
    city["subtropical"] = any(b["style"].startswith("creole") for b in city["buildings"][:50])
    sc = bpy.context.scene
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    new = lambda n: (lambda c: (sc.collection.children.link(c), c)[1])(bpy.data.collections.new(n))
    cm, cg, cb, cl, ci = (new(n) for n in ("Modules", "Sol", "Batiments", "Monuments", "Instances"))
    avail = shots(city)
    want = list(avail) if a.shots == "all" else [s for s in a.shots.split(",") if s]
    night = a.nuit or bool(want) and all(avail[s][5] for s in want)
    if night and a.meteo in ("couvert", "brume"):          # de nuit, seule la pluie change quelque chose (sol déjà mouillé + rayures)
        a.meteo = "soleil"
    meteo.regler(a.meteo)
    optique.regler(a.meteo, city)
    materials.make_all(night)
    real = photo.available()
    meteo.mouiller_sol()
    vi = [avail[v][6] for v in INTERIEUR if v in avail]
    if vi:                                       # puissance des lampes de la nef : suit l'exposition des vues intérieures
        interieur.EXPOSITION = vi[0] + (HDR if real else 0.)
    if real:
        photo.apply_materials(night)
    else:
        log("dossier assets/ absent : matériaux calculés (python tools/assets.py --fetch pour les textures)")
    usure.materials_for(night, real)
    meteo.humidifier(real)
    inst = Instances()
    bd = Builder(city, inst)
    lm_f = [(l, Frame(l["origin"], (math.cos(l["angle"]), math.sin(l["angle"])))) for l in city["landmarks"]]
    ground(city, cg, inst)
    props(city, inst)
    cams = [v[0][:2] for k, v in avail.items() if k not in INTERIEUR]
    plants, beds, basins, cars = cours.plan(city, real, cams)
    gc = MeshBuf()
    cours.ground(gc, beds, basins, Z0)
    gc.build("cours", cg)
    cours.plant(inst, Z0, plants, cars)
    log("sol et mobilier,", len(plants), "plantes et", len(cars), "voitures dans les cours")
    by_block = {}
    for B in city["buildings"]:
        by_block.setdefault(city["parcels"][B["parcel"]]["block"], []).append(B)
    for k, bs in by_block.items():
        b = MeshBuf()
        for B in bs:
            bd.building(b, B)
        b.build(f"ilot_{k:03d}", cb)
        vegetal_mur.keep(k, b)                     # couleurs réelles des murs, lues par vegetal_mur.pose
    log(len(city["buildings"]), "bâtiments")
    log("végétation des murs et toits :", vegetal_mur.pose(city, inst, cb, city["subtropical"]))
    for l, F in lm_f:
        b = MeshBuf()
        if l["type"] == "napoleon_house":
            napoleon.build(b, F, l, inst, cl, bd)
        else:
            landmarks.BUILD[l["type"]](b, F, l, inst, cl)
        b.build(l["type"], cl)
    log("monuments")
    folk = people.catalogue() if real and people.ready(log) else {}
    for p in inst.pts.pop("_clim", ()) if real else ():
        inst.pts.setdefault("clim", []).append(p)
    inst.pts.pop("_clim", None)
    alentours.berge_life(city, inst, list(folk), cams, night)
    street_details(city, inst, photo.MODELS if real else (), list(folk), [v[0][:2] for k, v in avail.items() if k not in INTERIEUR], bd.shops, night).build("fils", cb)
    log("vie de rue")
    if meteo.ouvrir_parapluies(inst):
        log("parapluies")
    if not real:                                 # remplaçants calculés
        for k, v in (("oak", "tree0"), ("tree_small", "tree1"), ("fernbed", "fern0")):
            inst.pts.setdefault(v, []).extend(inst.pts.pop(k, []))
            if not inst.pts[v]:
                del inst.pts[v]
    if "_window" in inst.pts:
        inst.pts.setdefault(bd.window_key("french", 1.1, 2.6, "open"), []).extend(inst.pts.pop("_window"))
    mods = {}
    for name, mb in {**modules.simple(), **bd.windows, **signs.modules_for(inst.pts, city["streets"]), **streetlife.modules_for(inst.pts), **commerce.modules_for(inst.pts), **cours.modules_for(inst.pts), **nature.modules_for(inst.pts), **nuit.modules_for(inst.pts), **alentours.modules_for(inst.pts), **toits.modules_for(inst.pts), **meteo.modules_for(inst.pts)}.items():
        if name in inst.pts:
            mods[name] = mb.build(name, cm)
    lite = {n: m.build(n + "_leger", cm) for n, m in {**modules.light(), **bd.windows_light}.items() if n in inst.pts}
    if real:
        fine, low = photo.load_models(cm, set(inst.pts), log)
        mods.update(fine)
        lite.update(low)
    fine, low = vehicles.modules_for(inst.pts, cm)
    mods.update(fine)
    lite.update(low)
    fine, low = nature.birds_for(inst.pts, cm)
    mods.update(fine)
    lite.update(low)
    if folk:
        fine, low = people.load_people(cm, inst.pts, log)
        mods.update(fine)
        lite.update(low)
    leger.complete(mods, lite, inst.pts, cm)
    inst.build(mods, ci, lite, leger.fusable(mods, lite, inst.pts))
    if night:
        nuit.floodlights(city, ci)
        berge = city.get("_berge")
        for x, y, z in (berge["lamps"] if berge and berge["jack"] else ()):          # lampadaires de la berge, devant le parc
            if abs(x - berge["xc"]) < 100:
                nuit.spot(ci, (x, y, z + 3.1), (x, y, z), 260, (1., .78, .5), 110, .1)
    tri = lambda o: sum(len(p.vertices) - 2 for p in o.data.polygons)
    log("triangles affichés : %.0f M (vue interactive), %.0f M (rendu)" % tuple(
        sum(tri(src.get(k) or mods[k]) * len(v) for k, v in inst.pts.items()) / 1e6 for src in (lite, {})))
    top = sorted(((tri(lite.get(k) or mods[k]) * len(v) / 1e6, k, len(v)) for k, v in inst.pts.items()), reverse=True)[:22]
    log("les plus lourds à l'écran :", ", ".join(f"{k} {m:.1f} M ({c})" for m, k, c in top))
    sc.view_layers[0].layer_collection.children["Modules"].exclude = True
    n = sum(len(v) for v in inst.pts.values())
    log(f"{len(mods)} modules, {n} copies")

    sc.render.engine = "CYCLES"
    pr = bpy.context.preferences.addons["cycles"].preferences
    try:
        pr.compute_device_type = "OPTIX"
        pr.refresh_devices()
        for dv in pr.devices:
            dv.use = dv.type == "OPTIX"
        sc.cycles.device = "GPU"
    except TypeError:
        log("pas de carte OptiX : rendu sur le processeur")
    cy = sc.cycles
    cy.samples, cy.use_denoising, cy.use_adaptive_sampling, cy.adaptive_threshold = a.samples, True, True, .02
    cy.max_bounces, cy.sample_clamp_indirect, cy.transparent_max_bounces = 8, 6., 48
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1920, 1080, a.scale
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    if hasattr(sc.view_settings, "use_white_balance"):      # lumière chaude du Sud
        sc.view_settings.use_white_balance, sc.view_settings.white_balance_temperature = not night, 7400
    sfx = "" if a.meteo == "soleil" else "_" + a.meteo        # les rendus d'une autre météo ne recouvrent pas les rendus de soleil
    cams = {}
    for name, (pos, tgt, lens, *_r) in avail.items():
        cd = bpy.data.cameras.new(name)
        cd.shift_y = SHIFT.get(name, 0)
        cd.lens, cd.clip_start, cd.clip_end = lens, .05, 40000
        ob = bpy.data.objects.new("cam_" + name, cd)
        ob.location = pos
        ob.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(ob)
        cams[name] = ob
    first = want[0] if want else next(k for k, v in avail.items() if bool(v[5]) == night)

    def setup(name):
        _p, _t, _l, el, az, ngt, expo = avail[name]
        if a.meteo != "soleil" and not ngt:
            r = meteo.ciel(el, az)
            sc.view_settings.exposure = expo + r["dexpo"]
            sc.view_settings.white_balance_temperature = r["wb"]
        elif real and not ngt:
            photo.sky(az)
            sc.view_settings.exposure = expo + HDR
        elif ngt:
            nuit.sky(ngt)
            sc.view_settings.exposure = expo
        else:
            world(el, az, ngt, city)
            sc.view_settings.exposure = expo
        # dans la nef : contraste de la mise au point de l'intérieur (references/.../modele/eclairage.py)
        sc.view_settings.look = "AgX - High Contrast" if name in INTERIEUR else "AgX - Medium High Contrast"
        optique.apply(name, ngt, cams[name])
        sc.render.resolution_x, sc.render.resolution_y = SIZE.get(name, (1920, 1080))
        sc.camera = cams[name]

    setup(first)
    for scr in bpy.data.screens:                 # la ville s'ouvre prête à être visitée
        for ar in scr.areas:
            if ar.type == "VIEW_3D":
                sp = ar.spaces.active
                sp.shading.type, sp.shading.use_scene_world, sp.shading.use_scene_lights = "RENDERED" if night else "MATERIAL", True, True
                sp.clip_end, sp.lens = 20000, 24
                sp.overlay.show_overlays = False
                sp.region_3d.view_perspective = "CAMERA"
    if not a.no_save:
        cy.preview_samples, cy.use_preview_denoising = 48, True
        f = "ville_nuit.blend" if night else f"ville{sfx}.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str((d / f).resolve()), compress=True)
        log(f, "enregistré")
    for name in want:
        setup(name)
        sc.render.filepath = str((d / f"rendu_{name}{sfx}.png").resolve())
        bpy.ops.render.render(write_still=True)
        log("rendu", name)


main()
