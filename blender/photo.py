"""Matériaux et objets photographiques (assets/, voir tools/assets.py).

Sans le dossier assets/, la ville se construit quand même, avec les matériaux calculés.
"""
import math
import os
from pathlib import Path

import bpy
import numpy as np

from materials import N, painted_wood, weather

ASSETS = Path(__file__).resolve().parent.parent / "assets"
# côté réel de chaque texture, en mètres (valeurs publiées par Poly Haven)
SIZE = {"painted_plaster_wall": 2, "peeling_painted_wall": 1.8, "rough_plaster_brick_04": 2, "red_brick_03": 1, "factory_brick": 1.5,
        "asphalt_02": 3, "aerial_asphalt_01": 30, "concrete_pavement": 1.8, "stone_pavers": 2, "herringbone_brick": 1.8,
        "concrete_floor_worn_001": 3, "roof_slates_03": 3, "white_planks_clean": 1.8, "weathered_planks": 2,
        "jolcham_oak_bark_01": 1, "palm_tree_bark": 1.3, "leafy_grass": 2}
CORE = tuple(SIZE)                      # ce qui rend la ville « photographique » : sans l'une d'elles, matériaux calculés partout
# V8 (20/12) : textures Poly Haven de plus ; chacune est facultative (repli : `choisir`), côté réel en mètres d'après la hauteur des assises de brique (7,5 cm) ou des dalles
SIZE.update({"brick_wall_02": 1.5, "brick_wall_09": 2.2, "large_red_bricks": .9, "worn_plaster_wall": 2.5, "damaged_plaster": 2., "white_stucco": 2.,
             "grey_roof_tiles_02": 2.2, "large_grey_tiles": 1.5, "floor_tiles_02": 1.5, "cobblestone_floor_08": 1.2, "distressed_painted_planks": 1.4,
             "wood_peeling_paint_weathered": .8, "green_metal_rust": 1., "metal_plate_02": 2., "dark_wood": 1., "lacquered_cherry_wood": 1.})


def available():
    return all((ASSETS / "textures" / t / "diff.jpg").exists() for t in CORE)


def have(name):
    """Texture V8 sur le disque (VC_SANS_V8=1 les ignore : rendu « avant » à code égal, et essai du repli)."""
    return name in SIZE and not os.environ.get("VC_SANS_V8") and (ASSETS / "textures" / name / "diff.jpg").exists()


def choisir(name, fallback):
    """La texture V8 si elle est sur le disque, sinon celle d'avant (la ville ne dépend jamais des nouvelles)."""
    return name if have(name) else fallback


class Tex:
    """Une texture posée à l'échelle réelle dans un matériau."""
    mean = {}

    def __init__(self, n, name, uv=None, zoom=1., rot=0., offset=(0, 0, 0)):
        self.n, self.name = n, name
        m = n.new("ShaderNodeMapping")
        n.set(m.inputs["Vector"], uv or n.uv())
        s = 1 / (SIZE[name] * zoom)
        m.inputs["Scale"].default_value = (s, s, s)
        m.inputs["Rotation"].default_value = (0, 0, rot)
        m.inputs["Location"].default_value = offset
        self.v = m.outputs[0]

    def img(self, kind, data=True):
        im = bpy.data.images.load(str(ASSETS / "textures" / self.name / f"{kind}.jpg"), check_existing=True)
        if data:
            im.colorspace_settings.name = "Non-Color"
        t = self.n.new("ShaderNodeTexImage", image=im)
        self.n.set(t.inputs["Vector"], self.v)
        return t.outputs["Color"]

    @property
    def color(self):
        return self.img("diff", False)

    @property
    def rough(self):
        return self.img("rough")

    def normal(self, strength=1.):
        nm = self.n.new("ShaderNodeNormalMap", uv_map="UVMap")
        nm.inputs["Strength"].default_value = strength
        self.n.set(nm.inputs["Color"], self.img("nor"))
        return nm.outputs[0]

    def average(self):
        """Couleur moyenne (linéaire), pour reteinter la photo sans l'assombrir."""
        if self.name not in Tex.mean:
            im = bpy.data.images.load(str(ASSETS / "textures" / self.name / "diff.jpg"), check_existing=True)
            c = im.copy()
            c.scale(64, 64)
            px = np.array(c.pixels[:]).reshape(-1, 4)[:, :3]
            bpy.data.images.remove(c)
            Tex.mean[self.name] = tuple(np.where(px <= .04045, px / 12.92, ((px + .055) / 1.055) ** 2.4).mean(0))
        return Tex.mean[self.name]

    def tinted(self, col, amount=1.):
        """Garde le grain de la photo mais adopte la couleur `col`."""
        n, a = self.n, self.average()
        g = n.new("ShaderNodeMix", data_type="RGBA", blend_type="DIVIDE")
        g.inputs[0].default_value = 1
        n.set(g.inputs[6], self.color)
        n.set(g.inputs[7], a)
        t = n.mul(g.outputs[2], col)
        return t if amount >= 1 else n.mix(amount, self.color, t)


def stain(n, col, name, zoom=1., amount=.5):
    """Grandes taches d'une photo (de moyenne 1, multipliées) : casse la répétition du motif à l'échelle d'une façade."""
    if not have(name):
        return col
    t = Tex(n, name, zoom=zoom)
    g = n.new("ShaderNodeMix", data_type="RGBA", blend_type="DIVIDE")
    g.inputs[0].default_value = 1
    n.set(g.inputs[6], t.color)
    n.set(g.inputs[7], t.average())
    return n.mul(col, n.mix(amount, (1, 1, 1), g.outputs[2]))


def vary(n, col, scale=.25, lo=.78, hi=1.12):
    """Grandes nuances, pour casser la répétition du motif."""
    v = n.ramp(n.noise(n.pos(), scale, 4, .6), .3, .7, lo, hi)
    c = n.new("ShaderNodeCombineXYZ")
    for i in range(3):
        n.set(c.inputs[i], v)
    return n.mul(col, c.outputs[0])


def grime(n, col, amount):
    """La crasse s'accumule dans les angles rentrants et sous les corniches."""
    ao = n.new("ShaderNodeAmbientOcclusion", samples=6)
    ao.inputs["Distance"].default_value = .55
    k = n.ramp(n.math("ADD", ao.outputs["AO"], n.math("MULTIPLY", n.noise(n.pos(), 2.2, 6, .7), .35)), .55, 1.05, amount, 0)
    return n.mix(k, col, n.mul(col, (.5, .46, .39)))


def repaint(n, col):
    """Rectangles repeints d'un ton voisin au bas des murs : graffitis recouverts, enduit repris."""
    uv = n.uv()
    u, v = n.sep(uv, 0), n.sep(uv, 1)
    cell = n.new("ShaderNodeTexWhiteNoise", noise_dimensions="2D")
    cb = n.new("ShaderNodeCombineXYZ")
    n.set(cb.inputs[0], n.math("FLOOR", n.math("DIVIDE", u, 2.3))); n.set(cb.inputs[1], n.math("FLOOR", n.math("MULTIPLY", n.sep(n.pos(), 0), .04)))
    n.set(cell.inputs["Vector"], cb.outputs[0])
    r = cell.outputs["Color"]
    edge = n.math("MULTIPLY", n.math("SUBTRACT", n.noise(n.pos(), 9, 3), .5), .06)
    fu, fv = n.math("ADD", n.math("FRACT", n.math("DIVIDE", u, 2.3)), edge), n.math("ADD", v, edge)
    box = n.math("MULTIPLY", n.math("LESS_THAN", n.math("ABSOLUTE", n.math("SUBTRACT", fu, .5)), n.ramp(n.sep(r, 1), 0, 1, .14, .42)),
                 n.math("LESS_THAN", n.math("ABSOLUTE", n.math("SUBTRACT", fv, n.ramp(n.sep(r, 2), 0, 1, .8, 1.6))), n.ramp(n.sep(r, 0), 0, 1, .25, .7)))
    on = n.math("MULTIPLY", box, n.math("LESS_THAN", cell.outputs["Value"], .2))
    return n.mix(n.math("MULTIPLY", on, .75), col, n.mul(col, (1.22, 1.2, 1.16)))


def soft_edges(n, normal, radius):
    """Arêtes légèrement émoussées, comme un enduit repeint : elles accrochent la lumière."""
    bv = n.new("ShaderNodeBevel", samples=4)
    bv.inputs["Radius"].default_value = radius
    n.set(bv.inputs["Normal"], normal)
    return bv.outputs[0]


def diamond_slates(n):
    """Ardoises posées en losange, coupées de bandes droites, nuancées une à une."""
    uv, c = n.uv(), n.attr("Col")
    m = n.new("ShaderNodeMapping")
    n.set(m.inputs["Vector"], uv)
    m.inputs["Rotation"].default_value = (0, 0, math.pi / 4)
    size = .3
    tone, joint = n.brick(m.outputs[0], (.0, .0, .0), (1., 1., 1.), (.5, .5, .5), size, size, .008, 0.)
    fx, fy = (n.math("FRACT", n.math("DIVIDE", n.sep(m.outputs[0], i), size)) for i in (0, 1))
    lap = n.math("SUBTRACT", 1., n.math("MULTIPLY", n.math("ADD", fx, fy), .5))
    tone2, joint2 = n.brick(uv, (0., 0., 0.), (1., 1., 1.), (.5, .5, .5), .24, .2, .008)
    v = n.sep(uv, 1)
    lap2 = n.math("SUBTRACT", 1., n.math("FRACT", n.math("DIVIDE", v, .2)))
    band = n.math("GREATER_THAN", n.math("FRACT", n.math("DIVIDE", v, 3.2)), .72)
    pick = lambda a, b_: n.mix(band, a, b_)
    t = n.sep(pick(tone, tone2), 0)
    j = n.sep(pick(joint, joint2), 0)
    h = n.math("SUBTRACT", n.sep(pick(lap, lap2), 0), j)
    k = n.ramp(t, 0, 1, .82, 1.18)
    g = n.new("ShaderNodeCombineXYZ")
    for i, w in enumerate((1., .97, 1.03)):
        n.set(g.inputs[i], n.math("MULTIPLY", k, w))
    col = n.mul(c, g.outputs[0])
    col = n.mix(n.ramp(n.noise(n.pos(), .9, 6, .7), .5, .75, 0, .35), col, (.15, .155, .15))
    n.out(n.mix(n.math("MULTIPLY", j, .8), col, (.012, .011, .012)), n.ramp(t, 0, 1, .34, .46), n.bump(h, .7, .015))


def wet_ground(n, col, rough, night, amount=1., pools=(.47, .66)):
    """Humidité après l'averse : taches sombres et quelques flaques."""
    p = n.pos()
    damp = n.ramp(n.noise(p, .13, 6, .62), *((.2, .45, .35, .8) if night else (.46, .62, 0, .55 * amount)))
    if night:
        rough = n.mul(rough, (.5, .5, .5))           # pavé mouillé : reflets étirés des lampes
    pool = n.ramp(n.noise(p, .2, 4, .55), *(pools if night else (.6, .66)), 0, amount * (.85 if night else 1))
    col = n.mix(damp, col, n.mul(col, (.5, .48, .46)))
    return n.mix(n.math("MULTIPLY", pool, .6), col, (.012, .012, .012)), n.mix(pool, rough, (.085,) * 3 if night else (.04,) * 3), n.math("MULTIPLY", pool, .88) if night else pool


def apply_materials(night):
    # façades enduites : deux enduits photographiés, éclats laissant voir la brique
    n = N("stucco")
    c = n.attr("Col")
    a, e, br = Tex(n, "painted_plaster_wall"), Tex(n, "peeling_painted_wall", zoom=1.6), Tex(n, choisir("brick_wall_02", "red_brick_03"))
    pick = n.ramp(n.noise(n.pos(), .09, 2), .49, .53)
    col = stain(n, n.mix(pick, a.tinted(c), e.tinted(c)), "worn_plaster_wall", 1.4, .55)
    chip = n.ramp(n.noise(n.pos(), .37, 9, .68, .4), .685, .695)
    col = n.mix(chip, repaint(n, weather(n, vary(n, col, .3, .85, 1.08), .95)), br.color)
    col = grime(n, col, .6)
    nm = n.new("ShaderNodeMix", data_type="VECTOR")
    n.set(nm.inputs[0], pick); n.set(nm.inputs[4], a.normal(1.2)); n.set(nm.inputs[5], e.normal(.9))
    bp = n.new("ShaderNodeBump")
    n.set(bp.inputs["Height"], n.math("MULTIPLY", chip, -1.)); n.set(bp.inputs["Normal"], nm.outputs[1])
    bp.inputs["Distance"].default_value = .02
    n.out(col, n.mix(pick, a.rough, e.rough), bp.outputs[0])
    n = N("stucco_clean")
    a = Tex(n, "painted_plaster_wall", zoom=1.3)
    col = weather(n, vary(n, a.tinted(n.attr("Col")), .2, .93, 1.03), .22)
    n.out(grime(n, col, .55), a.rough, soft_edges(n, a.normal(.35), .022))
    n = N("trimc")
    a = Tex(n, "painted_plaster_wall")
    n.out(grime(n, weather(n, a.tinted(n.attr("Col")), .7), .5), a.rough, soft_edges(n, a.normal(.8), .012))
    # briques
    n = N("brick")
    c = n.attr("Col")
    a, e = Tex(n, choisir("brick_wall_02", "red_brick_03"), zoom=1. if have("brick_wall_02") else 1.12), Tex(n, choisir("brick_wall_09", "factory_brick"), zoom=1. if have("brick_wall_09") else 1.1)
    pick = n.ramp(n.noise(n.pos(), .05, 1), .495, .505)
    nm = n.new("ShaderNodeMix", data_type="VECTOR")
    n.set(nm.inputs[0], pick); n.set(nm.inputs[4], a.normal(1.2)); n.set(nm.inputs[5], e.normal(1.2))
    n.out(grime(n, weather(n, vary(n, n.mix(pick, a.tinted(c, .55), e.tinted(c, .7)), .35, .7, 1.15), .75), .6), n.mix(pick, a.rough, e.rough), nm.outputs[1])
    # toitures
    n = N("roof")
    a = Tex(n, choisir("grey_roof_tiles_02", "roof_slates_03"))
    col = vary(n, a.tinted(n.attr("Col")), .4, .7, 1.2)
    col = n.mix(n.ramp(n.noise(n.pos(), .5, 7, .7), .6, .78, 0, .4), col, (.1, .1, .06))
    n.out(col, a.rough, a.normal(1.3))
    diamond_slates(N("slate"))
    # bois
    if have("wood_peeling_paint_weathered"):                 # volets et portes : plaques écaillées d'une vraie peinture
        n = N("paint")
        painted_wood(n, Tex(n, "wood_peeling_paint_weathered"))
    n = N("wood")
    a = Tex(n, choisir("distressed_painted_planks", "white_planks_clean"), rot=math.pi / 2)
    n.out(weather(n, a.tinted(n.attr("Col")), .8), a.rough, a.normal(1.3))
    for name, zoom in (("planks", 1.), ("beam", .7)):
        n = N(name)
        a = Tex(n, "weathered_planks", zoom=zoom)
        n.out(vary(n, a.color if name == "planks" else n.mul(a.color, (.55, .42, .34)), .8), a.rough, a.normal())
    # sols
    n = N("asphalt")
    a, big = Tex(n, "asphalt_02", zoom=.75), Tex(n, "aerial_asphalt_01", zoom=.8)
    col = n.mul(a.tinted((.05, .049, .048)), n.mul(big.tinted((1., 1., 1.)), (1.05, 1.03, 1.)))
    col, r, pool = wet_ground(n, col, a.rough, night, 1., (.4, .58))
    n.out(col, r, a.normal())
    flat_when_wet(n, pool)
    for name, tex, zoom, tint in (("sidewalk", "concrete_pavement", 1.35, (.27, .255, .23)), ("flagstone", choisir("large_grey_tiles", "stone_pavers"), 1.5 if have("large_grey_tiles") else 1.2, (.21, .205, .195)),
                                  ("brickpave", "herringbone_brick", 1., None)):
        n = N(name)
        a = Tex(n, tex, zoom=zoom)
        base = a.tinted(tint) if tint else a.color
        if name == "flagstone" and have("large_grey_tiles"):          # dalles de schiste : joints adoucis (60 % du contraste de la photo), sinon le quadrillage se voit de l'avion
            base = n.mix(.4, base, tint)
        col, r, pool = wet_ground(n, vary(n, base, .3), a.rough, night, 1. if night else .45)
        n.out(col, r, a.normal(1.1 if name != "flagstone" or not have("large_grey_tiles") else .6))
        flat_when_wet(n, pool)
    n = N("curb")
    a = Tex(n, "concrete_floor_worn_001")
    n.out(weather(n, vary(n, a.tinted((.26, .25, .235)), 1.1, .6, 1.2), .5), a.rough, a.normal())
    for name, k in (("stone_smooth", .5), ("rock", 1.2)):
        n = N(name)
        a = Tex(n, choisir("floor_tiles_02", "concrete_floor_worn_001") if name == "stone_smooth" else "rough_plaster_brick_04", zoom=.8)
        n.out(weather(n, vary(n, a.tinted(n.attr("Col")), 1.3, .75, 1.15), k), a.rough, a.normal(k))
    n = N("aggregate")                       # béton lavé ocre de Jackson Square
    p = n.pos()
    v = n.new("ShaderNodeTexVoronoi")
    n.set(v.inputs["Vector"], p); v.inputs["Scale"].default_value = 75
    peb = n.mix(n.sep(v.outputs["Color"], 0), (.23, .12, .05), (.56, .34, .165))
    _, joint = n.brick(p, (1, 1, 1), (1, 1, 1), (0, 0, 0), 4.2, 4.2, .02, 0.)
    col = n.mix(joint, vary(n, peb, .35, .75, 1.1), (.3, .27, .22))
    n.out(col, .8, n.bump(n.math("SUBTRACT", n.math("MULTIPLY", v.outputs["Distance"], -.6), joint), .5, .006))
    n = N("grass")
    a = Tex(n, "leafy_grass", zoom=1.2)
    n.out(vary(n, a.tinted((.07, .1, .025)), .4, .7, 1.2), .95, a.normal())
    for name, tex in (("bark", "jolcham_oak_bark_01"), ("palmbark", "palm_tree_bark")):
        n = N(name)
        a = Tex(n, tex)
        n.out(a.color, a.rough, a.normal(1.5))
    if have("green_metal_rust"):                       # fonte des bornes, des avaloirs et de la fontaine : grain et rouille d'une vraie tôle peinte
        n = N("cast")
        a = Tex(n, "green_metal_rust", zoom=.8)
        n.out(vary(n, a.tinted((.075, .055, .03)), 7., .7, 1.2), a.rough, a.normal(.8), Metallic=.4)


def flat_when_wet(n, pool):
    """Une flaque est plane : on y annule le relief de la texture."""
    b = n.b.inputs["Normal"]
    src = b.links[0].from_socket
    geo = n.new("ShaderNodeNewGeometry")
    m = n.new("ShaderNodeMix", data_type="VECTOR")
    n.set(m.inputs[0], pool); n.set(m.inputs[4], src); n.set(m.inputs[5], geo.outputs["Normal"])
    n.set(b, m.outputs[1])


# ------------------------------------------------------------------ objets
# module : (modèle, objets à garder ou None, hauteur voulue ou None, triangles de la version légère)
can = ("metal_trash_can", "metal_trash_can_handle_left", "metal_trash_can_handle_right")
borne = ("fire_hydrant_aged", "fire_hydrant_cap_01_aged", "fire_hydrant_cap_02_aged", "fire_hydrant_cap_03_aged")
MODELS = {
    "oak": ("jacaranda_tree", None, None, 4500), "tree_small": ("tree_small_02", None, None, 4500),
    "trash_can": ("metal_trash_can", can, None, 500), "trash_bag": ("trashbag", None, .62, 250), "hydrant": ("fire_hydrant", borne, .85, 900),
    "manhole": ("water_manhole_cover", None, None, 150), "terrace": ("outdoor_table_chair_set_01", None, None, 1500),
    "chalkboard": ("standing_chalkboard_01", None, 1.1, 300), "utility_box": ("utility_box_01", None, None, 300),
    "car": ("covered_car", None, None, 2500), "pot_a": ("potted_plant_01", None, 1.15, 1500), "pot_b": ("potted_plant_02", None, .85, 900),
    "fernbed": ("fern_02", ("fern_02_b",), .5, None),
    "weed_a": ("weed_plant_02", ("weed_plant_02_a_LOD0",), None, 250), "weed_b": ("weed_plant_02", ("weed_plant_02_d_LOD0",), None, 200),
    "calathea": ("calathea_orbifolia_01", ("calathea_orbifolia_01_a",), None, 900), "anthurium": ("anthurium_botany_01", ("anthurium_botany_01_b",), None, 1200),
    "heliophila": ("flower_heliophila", ("flower_heliophila_small",), None, 1200), "shrub": ("shrub_04", None, None, 1500),
    "clay_pot": ("planter_pot_clay", None, None, 300), "planter_box": ("planter_box_01", None, None, 400), "tonneau": ("wine_barrel_01", None, None, 500),
    "cageot": ("plastic_crate_01", None, None, 600), "carton": ("cardboard_box_01", None, None, 400), "diable": ("hand_truck", None, None, 700),
    "clim": ("exterior_aircon_unit", ("exterior_aircon_unit_rusted",), None, 500),
}
LEAVES = {"oak": .004, "tree_small": .006}           # part des feuilles gardées à l'écran, agrandies d'autant


def islands(me):
    """Numéro d'îlot connexe de chaque face (une feuille = un îlot)."""
    nf = len(me.polygons)
    start, tot, vi = np.empty(nf, np.int32), np.empty(nf, np.int32), np.empty(len(me.loops), np.int32)
    me.polygons.foreach_get("loop_start", start); me.polygons.foreach_get("loop_total", tot); me.loops.foreach_get("vertex_index", vi)
    lab = np.arange(len(me.vertices))
    for _ in range(60):
        f = np.minimum.reduceat(lab[vi], start)
        new = lab.copy()
        np.minimum.at(new, vi, np.repeat(f, tot))
        if (new == lab).all():
            break
        lab = new
    return lab


def thin_leaves(ob, keep, leaf_slots, grow):
    """Version légère d'un arbre : peu de feuilles, mais plus grandes ; bois simplifié."""
    import bmesh
    me = ob.data
    lab = islands(me)
    mat = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("material_index", mat)
    start = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("loop_start", start)
    vi = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", vi)
    face_lab = lab[vi[start]]
    leaf = np.isin(mat, leaf_slots)
    rng = np.random.default_rng(1)
    chance = rng.random(len(me.vertices))[face_lab]
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    cnt = np.bincount(lab, minlength=len(co)).astype(np.float32)
    cen = np.stack([np.bincount(lab, co[:, i], len(co)) for i in range(3)], 1) / np.maximum(cnt, 1)[:, None]
    leaf_v = np.zeros(len(co), bool)
    tot = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("loop_total", tot)
    leaf_v[vi[np.repeat(leaf, tot)]] = True
    co[leaf_v] = cen[lab][leaf_v] + (co[leaf_v] - cen[lab][leaf_v]) * grow
    me.vertices.foreach_set("co", co.ravel())
    drop = np.nonzero(np.where(leaf, chance > keep, cnt[face_lab] < 400))[0]
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in drop], context="FACES")
    bm.to_mesh(me)
    bm.free()


def tris(me):
    return sum(len(p.vertices) - 2 for p in me.polygons)


def load_models(coll, used, log):
    """Renvoie (modules fins, modules légers). Les objets sont préparés une fois puis gardés dans assets/modeles.blend."""
    cache = ASSETS / "modeles.blend"
    names = [k for k in MODELS if k in used]
    if not cache.exists():
        prepare(cache, log)
    want = names + [k + "_leger" for k in names if MODELS[k][3]]
    with bpy.data.libraries.load(str(cache)) as (src, dst):
        dst.objects = [k for k in want if k in src.objects]
    got = {o.name.split(".")[0]: o for o in dst.objects}
    for o in dst.objects:
        coll.objects.link(o)
        for m in o.data.materials:
            if "lea" in m.name or "fern" in m.name:
                translucent(m)
    return {k: got[k] for k in names}, {k: got[k + "_leger"] for k in names if k + "_leger" in got}


def translucent(m, part=.5, gain=2.5):
    """Feuillage : la lumière doit traverser les feuilles, sinon les arbres paraissent noirs."""
    nt = m.node_tree
    if "translucide" in nt.nodes:
        return
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    o = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    tr, clear, cut, mx, hsv = (nt.nodes.new(t) for t in ("ShaderNodeBsdfTranslucent", "ShaderNodeBsdfTransparent", "ShaderNodeMixShader", "ShaderNodeMixShader", "ShaderNodeHueSaturation"))
    tr.name = "translucide"
    hsv.inputs["Value"].default_value = gain
    L = nt.links.new
    if b.inputs["Base Color"].links:
        L(b.inputs["Base Color"].links[0].from_socket, hsv.inputs["Color"])
        L(hsv.outputs[0], b.inputs["Base Color"])
    L(hsv.outputs[0], tr.inputs["Color"])
    cut.inputs[0].default_value = 1.
    if b.inputs["Alpha"].links:
        L(b.inputs["Alpha"].links[0].from_socket, cut.inputs[0])
    L(clear.outputs[0], cut.inputs[1]); L(tr.outputs[0], cut.inputs[2])
    mx.inputs[0].default_value = part
    L(b.outputs[0], mx.inputs[1]); L(cut.outputs[0], mx.inputs[2]); L(mx.outputs[0], o.inputs["Surface"])


def prepare(cache, log):
    made = set()
    for key, (model, parts, height, light) in MODELS.items():
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(ASSETS / "models" / model / f"{model}.gltf"))
        new = [o for o in bpy.data.objects if o not in before]
        bpy.context.view_layer.update()
        keep = [o for o in new if o.type == "MESH" and (parts is None or o.name.split(".")[0] in parts)]
        for o in keep:
            M = o.matrix_world.copy()
            o.parent = None
            o.data.transform(M)
            o.matrix_world.identity()
        bpy.ops.object.select_all(action="DESELECT")
        for o in keep:
            o.select_set(True)
        bpy.context.view_layer.objects.active = keep[0]
        if len(keep) > 1:
            bpy.ops.object.join()
        ob = bpy.context.view_layer.objects.active
        for o in [x for x in bpy.data.objects if x not in before and x != ob]:
            bpy.data.objects.remove(o)
        me = ob.data
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        lo, hi = co.min(0), co.max(0)
        tree = key in LEAVES
        if not tree:
            co -= [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2] if key != "manhole" else 0]
        if height:
            co *= height / (hi[2] - lo[2])
        me.vertices.foreach_set("co", co.ravel())
        me.update()
        ob.name = me.name = key
        made.add(ob)
        if light:
            lt = ob.copy()
            lt.data = me.copy()
            lt.name = key + "_leger"
            bpy.context.collection.objects.link(lt)
            if tree:
                slots = [i for i, m in enumerate(me.materials) if "leaves" in m.name]
                thin_leaves(lt, LEAVES[key], slots, 4.5)
            bpy.context.view_layer.objects.active = lt
            d = lt.modifiers.new("d", "DECIMATE")
            t = tris(lt.data)
            d.ratio = min(1., light / max(1, t))
            bpy.ops.object.select_all(action="DESELECT")
            lt.select_set(True)
            bpy.ops.object.modifier_apply(modifier="d")
            made.add(lt)
            log(f"modèle {key} : {tris(me)} triangles, version légère {tris(lt.data)}")
    bpy.data.libraries.write(str(cache), made, path_remap="ABSOLUTE", compress=True)
    for o in made:
        bpy.data.objects.remove(o)


# -------------------------------------------------------------------- ciel
def sky(azimut, strength=1.):
    """Ciel photographié, tourné pour que son soleil vienne de `azimut` (degrés depuis +x)."""
    W = bpy.context.scene.world
    nt = W.node_tree
    nt.nodes.clear()
    im = bpy.data.images.load(str(next((ASSETS / "skies").glob("*.hdr"))), check_existing=True)
    if "soleil" not in im:
        w, h = im.size
        px = np.empty(w * h * 4, np.float32)
        im.pixels.foreach_get(px)
        lum = px.reshape(h, w, 4)[:, :, :3].sum(2)
        y, x = np.unravel_index(lum.argmax(), lum.shape)
        im["soleil"] = float(180 - (x + .5) / w * 360)           # azimut du soleil dans l'image
        im["hauteur"] = float((y + .5) / h * 180 - 90)
    co, mp, env, bg, out = (nt.nodes.new(t) for t in ("ShaderNodeTexCoord", "ShaderNodeMapping", "ShaderNodeTexEnvironment", "ShaderNodeBackground", "ShaderNodeOutputWorld"))
    env.image = im
    mp.inputs["Rotation"].default_value = (0, 0, math.radians(im["soleil"] - azimut))
    bg.inputs["Strength"].default_value = strength
    L = nt.links.new
    L(co.outputs["Generated"], mp.inputs["Vector"]); L(mp.outputs[0], env.inputs["Vector"]); L(env.outputs[0], bg.inputs[0]); L(bg.outputs[0], out.inputs[0])
    return im["hauteur"]
