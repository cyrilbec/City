"""blender -b --factory-startup --python-exit-code 1 -P tools/trellis/abel_textures.py -- PASSE

Pose les matières PBR d'Abel (sources/Textures Abel PBR) sur abel.glb (abel_blanc.py). Les zones du corps viennent de
règles de position, celles de la tête de contours tracés sur des vues de face et de profil (1200 px pour 0,36 m, z 1,70).
Sort abel_textures.glb et les rendus texture<PASSE>_*.png dans essai_1024."""
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils.kdtree import KDTree

sys.path.insert(0, str(Path(__file__).parent))
from gros_plans import rend

DOSSIER = Path("E:/Cities/personnages/Abel/essai_1024")
TUILES = Path("E:/Cities/personnages/Abel/sources/Textures Abel PBR/MATERIAUX_PBR")

# nom : (tuile, côté du carreau en m, teinte multipliée)
MATIERES = {
    "manteau": ("01_Laine_Mackinaw", 0.085, (1, 1, 1)),
    "piece_coude": ("03_Drap_Gris", 0.09, (0.8, 0.77, 0.74)),
    "bouton": ("05_Cuir_Graisse", 0.05, (0.55, 0.5, 0.45)),
    "chemise": ("03_Drap_Gris", 0.07, (0.95, 0.93, 0.88)),
    "pantalon": ("03_Drap_Gris", 0.09, (0.8, 0.78, 0.76)),
    "botte": ("05_Cuir_Graisse", 0.12, (0.85, 0.85, 0.85)),
    "lacet": ("19_Toile_Laniere", 0.05, (0.8, 0.75, 0.68)),
    "semelle": ("18_Poils_Sombres", 0.08, (0.35, 0.32, 0.3)),
    "peau": ("12_Peau_Grain", 0.05, (0.96, 0.99, 1.0)),
    "levre": ("12_Peau_Grain", 0.04, (0.93, 0.79, 0.78)),
    "cheveux": ("15_Cheveux_Blancs", 0.06, (0.84, 0.845, 0.86)),
    "sourcil": ("15_Cheveux_Blancs", 0.02, (0.62, 0.6, 0.58)),
    "oeil": ("16_Sclere", 0.03, (0.64, 0.6, 0.57)),
    "iris": ("17_Iris", 0.0118, (0.78, 0.78, 0.78)),
}
NOMS = list(MATIERES)
ID = {n: i for i, n in enumerate(NOMS)}

FACE = {
    "visage": [(410, 430), (480, 385), (560, 325), (650, 310), (720, 340), (775, 400), (815, 470), (848, 560),
               (852, 650), (838, 730), (700, 770), (500, 770), (362, 730), (348, 610), (372, 500)],
    "barbe": [(345, 690), (395, 705), (450, 730), (505, 705), (555, 690), (600, 705), (645, 690), (705, 710),
              (770, 735), (855, 690), (848, 870), (785, 955), (700, 1005), (600, 1022), (500, 1000), (420, 930),
              (348, 850)],
    "levre": [(508, 806), (555, 780), (600, 785), (645, 780), (692, 806), (600, 832)],
    "sourcil_d": [(402, 500), (470, 496), (572, 540), (578, 570), (500, 548), (418, 540)],
    "sourcil_g": [(612, 540), (700, 496), (800, 505), (815, 542), (720, 535), (620, 572)],
    "oeil_d": [(436, 582), (465, 567), (515, 565), (548, 579), (518, 590), (468, 590)],
    "oeil_g": [(650, 580), (690, 566), (740, 568), (768, 582), (730, 591), (680, 593)],
}
IRIS = [(497, 576), (703, 576)]
PROFIL = {
    "visage": [(85, 685), (175, 540), (165, 495), (215, 420), (290, 345), (340, 420), (345, 495), (400, 580),
               (415, 645), (395, 700), (330, 730), (230, 770), (150, 735)],
    "barbe": [(135, 720), (205, 728), (245, 765), (330, 725), (400, 690), (430, 640), (470, 705), (505, 800),
              (512, 885), (430, 935), (340, 975), (240, 1020), (170, 990), (132, 900), (145, 850), (165, 830),
              (158, 800), (138, 765)],
    "oreille": [(492, 700), (515, 625), (575, 585), (640, 598), (668, 640), (660, 695), (605, 752), (540, 778),
                (498, 752)],
    "cou": [(300, 975), (512, 885), (505, 765), (560, 760), (650, 705), (695, 800), (790, 885), (880, 910),
            (760, 1150), (330, 1150)],
}


def dans(u, v, poly):
    """Points (u, v) à l'intérieur du polygone."""
    r = np.zeros(len(u), bool)
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        k = (y1 > v) != (y2 > v)
        r[k] ^= u[k] < x1 + (v[k] - y1) * (x2 - x1) / (y2 - y1 + 1e-9)
    return r


def classe_tete(c):
    x, y, z = c.T
    pas = 0.36 / 1200
    v = 600 - (z - 1.70) / pas
    uf, us = 600 + x / pas, 600 + y / pas
    frange = 5 * np.sin(x * 2100 + np.sin(z * 700) * 2) + 3 * np.sin(x * 4700 + z * 900)
    v = v + frange                                          # lisière des poils irrégulière
    us = us + frange
    lab = np.full(len(c), ID["cheveux"])
    cote = (np.abs(x) > 0.05) | (y > -0.045)
    face = ~cote
    for nom, mat in (("visage", "peau"), ("barbe", "cheveux"), ("levre", "levre"), ("sourcil_d", "sourcil"),
                     ("sourcil_g", "sourcil")):
        lab[face & dans(uf, v, FACE[nom])] = ID[mat]
    lab[cote & dans(us, v, PROFIL["visage"]) & (np.abs(x) < 0.085)] = ID["peau"]
    lab[cote & dans(us, v, PROFIL["oreille"]) & (np.abs(x) > 0.05) & (np.abs(x) < 0.098)] = ID["peau"]
    lab[cote & dans(us, v, PROFIL["barbe"])] = ID["cheveux"]
    lab[cote & dans(us, v, PROFIL["cou"]) & (np.abs(x) < 0.075)] = ID["peau"]
    lab[(np.hypot(x, y) < 0.075) & (z < 1.592) & ~(face & dans(uf, v, FACE["barbe"]))] = ID["peau"]
    lab[face & (v > 905) & (y > -0.072) & (z < 1.615)] = ID["peau"]
    devant = y < -0.05
    for nom in ("oeil_d", "oeil_g"):
        lab[devant & dans(uf, v, FACE[nom])] = ID["oeil"]
    for ui, vi in IRIS:
        lab[devant & (lab == ID["oeil"]) & (np.hypot(uf - ui, v - vi) < 20)] = ID["iris"]
    lab[z < 1.492 + 0.85 * np.abs(x - 0.004)] = ID["chemise"]
    return lab


def classe_corps(c):
    x, y, z = c.T
    ax = np.abs(x)
    lab = np.full(len(c), ID["manteau"])
    for sx in (-0.046, 0.05):
        for bz in (1.288, 1.193, 1.097):
            lab[(y < -0.06) & (np.hypot(x - sx, z - bz) < 0.0185)] = ID["bouton"]
    for sx in (-0.362, 0.362):
        lab[(y > -0.035) & (((x - sx) / 0.05) ** 2 + ((z - 1.175) / 0.06) ** 2 < 1)] = ID["piece_coude"]
    lab[(z < 0.708) & (ax < 0.3)] = ID["pantalon"]
    lab[(z < 0.30) & (ax < 0.3)] = ID["botte"]
    front = np.interp(z, (0.128, 0.14, 0.18, 0.22, 0.27), (-0.03, -0.028, -0.016, -0.038, -0.034))
    lab[(z < 0.27) & (z > 0.128) & (np.abs(ax - 0.138) < 0.028) & (y < front)] = ID["lacet"]
    lab[(z < 0.033) & (ax < 0.3)] = ID["semelle"]
    lab[(ax > 0.31) & (z < 0.952 + 0.41 * (ax - 0.36))] = ID["peau"]
    # col ouvert : cou et chemise entre les revers
    v_col = (y < 0.0) & (z > 1.455) & (z < 1.62) & (np.abs(x - 0.004) < 0.066 * np.clip((z - 1.455) / 0.12, 0, 1))
    haut = z > 1.492 + 0.85 * np.abs(x - 0.004)             # au-dessus : la peau ; dessous : la chemise en V
    lab[v_col] = ID["chemise"]
    lab[(v_col | (np.hypot(x, y) < 0.067) & (z > 1.5)) & haut] = ID["peau"]
    return lab


def lisse(me, lab, tours):
    """Chaque face prend la matière majoritaire autour d'elle : bords moins dentelés."""
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    voisins = np.full((len(bm.faces), 3), -1)
    for f in bm.faces:
        k = 0
        for e in f.edges:
            for g in e.link_faces:
                if g != f and k < 3:
                    voisins[f.index, k] = g.index
                    k += 1
    bm.free()
    fixe = np.isin(lab, (ID["iris"], ID["oeil"]))
    for _ in range(tours):
        n = np.where(voisins >= 0, lab[voisins], lab[:, None])
        maj = np.where(n[:, 0] == n[:, 1], n[:, 0], np.where(n[:, 1] == n[:, 2], n[:, 1], lab))
        lab = np.where(fixe, lab, maj)
    return lab


def peau_claire(source):
    """La tuile de peau fournie, un peu plus claire et moins rouge (dérivée, l'original reste intact)."""
    sortie = DOSSIER / "peau_claire.png"
    if not sortie.exists():
        img = bpy.data.images.load(str(source))
        px = np.empty(len(img.pixels), np.float32)
        img.pixels.foreach_get(px)
        px = px.reshape(-1, 4)
        gris = px[:, :3] @ np.array((0.3, 0.59, 0.11), np.float32)
        px[:, :3] = np.clip((px[:, :3] * 0.82 + gris[:, None] * 0.18) * np.array((1.1, 1.13, 1.13), np.float32), 0, 1)
        img.pixels.foreach_set(px.ravel())
        img.filepath_raw, img.file_format = str(sortie), "PNG"
        img.save()
        bpy.data.images.remove(img)
    return sortie


def affine_corps(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    for tour in range(2):
        def pres(c):                                        # au ras des limites de zone seulement
            ax = abs(c.x)
            poignet = ax > 0.31 and abs(c.z - 0.952 - 0.41 * (ax - 0.36)) < 0.012
            coude = 0.75 < ((ax - 0.362) / 0.05) ** 2 + ((c.z - 1.175) / 0.06) ** 2 < 1.3 and c.y > -0.045
            return poignet or coude
        aretes = {e for f in bm.faces if pres(f.calc_center_median()) for e in f.edges
                  if e.calc_length() > (0.004 if tour == 0 else 0.0025)}
        bmesh.ops.subdivide_edges(bm, edges=list(aretes), cuts=1, use_grid_fill=False)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    bm.to_mesh(me)
    bm.free()


def affine(me):
    """Triangles du visage et du cou recoupés deux fois, pour des bords de zone nets."""
    bm = bmesh.new()
    bm.from_mesh(me)
    for tour in range(2):
        aretes = {e for f in bm.faces for c in (f.calc_center_median(),)
                  if 1.585 < c.z < 1.78 and c.y < -0.02 and abs(c.x) < 0.085 for e in f.edges
                  if e.calc_length() > (0.0016 if tour == 0 else 0.0011)}
        bmesh.ops.subdivide_edges(bm, edges=list(aretes), cuts=1, use_grid_fill=False)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    bm.to_mesh(me)
    bm.free()


def enroule(p, face, nf, lab, uv):
    """Manteau, pantalon et chemise : motif enroulé autour du torse, des bras et des jambes (pas de dents de scie)."""
    n = np.bincount(face, minlength=nf)
    c = np.stack([np.bincount(face, p[:, i], nf) / n for i in range(3)], 1)
    for nom in ("manteau", "pantalon", "chemise"):
        tuile = MATIERES[nom][1]
        ici = lab == ID[nom]
        if nom == "manteau":
            groupes = []
            reste = ici.copy()
            for sx in (-1, 1):
                a, b = np.array((sx * 0.19, 0.012, 1.50)), np.array((sx * 0.40, -0.01, 0.93))
                t = np.clip((c - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
                bras = ici & (np.linalg.norm(c - a - t[:, None] * (b - a), axis=1) < 0.088) & (np.abs(c[:, 0]) > 0.205)
                groupes.append((bras, a, b, 0.06))
                reste &= ~bras
            groupes.append((reste, np.array((0, 0.015, 0.7)), np.array((0, 0.015, 1.6)), 0.17))
        elif nom == "pantalon":
            groupes = [(ici & (c[:, 0] * sx >= 0), np.array((sx * 0.115, 0.015, 0.29)),
                        np.array((sx * 0.085, 0.015, 0.72)), 0.09) for sx in (-1, 1)]
        else:
            groupes = [(ici, np.array((0, 0.0, 1.3)), np.array((0, 0.0, 1.7)), 0.07)]
        for faces, a, b, rayon in groupes:
            k = faces[face]
            if not k.any():
                continue
            axe = (b - a) / np.linalg.norm(b - a)
            e1 = np.cross(axe, (1.0, 0, 0))
            e1 /= np.linalg.norm(e1)
            e2 = np.cross(axe, e1)
            d = p[k] - a
            ang = np.arctan2(d @ e2, d @ e1) / (2 * np.pi)
            f = face[k]
            premier = np.zeros(nf)
            premier[f[::-1]] = ang[::-1]
            ang = ang - np.round(ang - premier[f])              # une face à cheval sur la couture reste entière
            tours = max(1, round(2 * np.pi * rayon / tuile))
            uv[k] = np.stack((ang * tours, d @ axe / tuile), 1)


def matiere(nom):
    tuile, _, teinte = MATIERES[nom]
    m = bpy.data.materials.new(f"abel_{nom}")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]

    def image(carte, couleur):
        n = nt.nodes.new("ShaderNodeTexImage")
        chemin = TUILES / tuile / f"{carte}.png"
        if tuile == "12_Peau_Grain" and carte == "BaseColor":
            chemin = peau_claire(chemin)
        n.image = bpy.data.images.load(str(chemin), check_existing=True)
        n.image.colorspace_settings.name = "sRGB" if couleur else "Non-Color"
        if nom == "iris":
            n.extension = "EXTEND"
        return n

    col = nt.nodes.new("ShaderNodeVertexColor")
    col.layer_name = "teinte"
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
    mix.inputs[0].default_value = 1.0
    nt.links.new(image("BaseColor", True).outputs["Color"], mix.inputs[6])
    nt.links.new(col.outputs["Color"], mix.inputs[7])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    nt.links.new(image("Roughness", False).outputs["Color"], bsdf.inputs["Roughness"])
    nt.links.new(image("Metallic", False).outputs["Color"], bsdf.inputs["Metallic"])
    rel = nt.nodes.new("ShaderNodeNormalMap")
    rel.inputs["Strength"].default_value = 0.6
    nt.links.new(image("Normal", False).outputs["Color"], rel.inputs["Color"])
    nt.links.new(rel.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def creux(me):
    """Par sommet : > 0 dans un pli, < 0 sur une arête ; lissé sur les voisins."""
    n = len(me.vertices)
    co, no = np.empty(n * 3), np.empty(n * 3)
    me.vertices.foreach_get("co", co)
    me.vertices.foreach_get("normal", no)
    co, no = co.reshape(-1, 3), no.reshape(-1, 3)
    e = np.empty(len(me.edges) * 2, int)
    me.edges.foreach_get("vertices", e)
    e = e.reshape(-1, 2)
    a = np.concatenate((e[:, 0], e[:, 1]))
    b = np.concatenate((e[:, 1], e[:, 0]))
    d = co[b] - co[a]
    val = np.einsum("ij,ij->i", d, no[a]) / (np.linalg.norm(d, axis=1) + 1e-9)
    deg = np.maximum(np.bincount(a, minlength=n), 1)
    h = np.bincount(a, val, n) / deg
    for _ in range(6):
        h = 0.5 * h + 0.5 * np.bincount(a, h[b], n) / deg
    return h, co


def habille(ob, lab):
    me = ob.data
    nf = len(me.polygons)
    centres, normales = np.empty(nf * 3), np.empty(nf * 3)
    me.polygons.foreach_get("center", centres)
    me.polygons.foreach_get("normal", normales)
    normales = normales.reshape(-1, 3)
    me.materials.clear()
    for nom in NOMS:
        me.materials.append(MATS[nom])
    me.polygons.foreach_set("material_index", lab.astype(np.int32))

    # UV : projection selon l'axe dominant de la face, au côté réel du carreau
    boucles = np.empty(len(me.loops), int)
    me.loops.foreach_get("vertex_index", boucles)
    total = np.empty(nf, int)
    me.polygons.foreach_get("loop_total", total)
    face = np.repeat(np.arange(nf), total)
    h, co = creux(me)
    p = co[boucles]
    axe = np.abs(normales).argmax(1)[face]
    u = np.where(axe == 0, p[:, 1], p[:, 0])
    v = np.where(axe == 2, p[:, 1], p[:, 2])
    taille = np.array([MATIERES[n][1] for n in NOMS])[lab][face]
    uv = np.stack((u / taille, v / taille), 1)
    pas = 0.36 / 1200
    iris = lab[face] == ID["iris"]
    for ui, vi in IRIS:
        cx, cz = (ui - 600) * pas, 1.70 + (600 - vi) * pas
        k = iris & (np.abs(p[:, 0] - cx) < 0.012)
        uv[k] = np.stack(((p[k, 0] - cx) / 0.0118 + 0.5, (p[k, 2] - cz) / 0.0118 + 0.5), 1)
    enroule(p, face, nf, lab, uv)
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    couche = me.uv_layers.new(name="UVMap")
    couche.data.foreach_set("uv", uv.astype(np.float32).ravel())

    # teinte par coin : matière, plis assombris, rougeurs du visage
    base = np.array([MATIERES[n][2] for n in NOMS])[lab][face]
    fort = np.full(len(NOMS), 0.35)
    plancher = np.full(len(NOMS), 0.8)
    plancher[[ID["cheveux"], ID["sourcil"]]] = 0.45
    plancher[ID["peau"]] = 0.65
    for nom, f in (("cheveux", 2.4), ("sourcil", 2.0), ("peau", 1.0), ("oeil", 0.3), ("iris", 0.0), ("botte", 0.8)):
        fort[ID[nom]] = f
    ombre = np.clip(1 - h[boucles] * fort[lab][face], plancher[lab][face], 1.08)
    rgb = base * ombre[:, None]
    peau = lab[face] == ID["peau"]
    x, y, z = p.T
    pas_f = 0.36 / 1200
    for ui, vi, r, force in ((600, 665, 40, 1.0), (455, 650, 55, 0.7), (745, 650, 55, 0.7), (200, 690, 90, 0.0)):
        cx, cz = (ui - 600) * pas_f, 1.70 + (600 - vi) * pas_f
        d = np.hypot(x - cx, z - cz) / (r * pas_f)
        poids = np.clip(1 - d, 0, 1) * force * (peau & (y < -0.04))
        rgb *= 1 - poids[:, None] * np.array((0.0, 0.14, 0.14))
    x, y, z = p.T
    poil = lab[face] == ID["cheveux"]
    bruit = np.sin(x * 1500 + np.sin(z * 60) * 3 + y * 700) * np.sin(y * 1100 - x * 400 + z * 90)
    meche = np.clip(1 + 0.14 * bruit, 0.86, 1.1)
    tempes = 1 - 0.16 * np.clip((np.abs(x) - 0.045) / 0.03, 0, 1) * np.clip((1.74 - z) / 0.05, 0, 1)
    rgb[poil] *= (meche * tempes)[poil, None] * np.array((1.0, 0.99, 0.975))
    sourcil = lab[face] == ID["sourcil"]
    fil = np.sin((x * 0.6 + np.sign(x) * z) * 2900 + np.sin(x * 900) * 2) * np.sin(z * 2300 + x * 800)
    rgb[sourcil] *= np.clip(1 + 0.45 * fil, 0.65, 1.35)[sourcil, None]
    if "tete" in ob.name:
        c = centres.reshape(-1, 3)
        barbe = c[(lab == ID["cheveux"]) & (c[:, 2] < 1.70) & (c[:, 1] < -0.04)]
        arbre = KDTree(len(barbe))
        for i, q in enumerate(barbe):
            arbre.insert(q, i)
        arbre.balance()
        joue = np.nonzero((lab[face] == ID["peau"]) & (z < 1.70) & (z > 1.60) & (y < -0.04))[0]
        dist = np.array([arbre.find(p[i])[2] for i in joue])
        ombre_b = np.clip(1 - dist / 0.012, 0, 1) ** 0.8
        rgb[joue] *= 1 - ombre_b[:, None] * np.array((0.14, 0.04, 0.0))
    rgba = np.ones((len(boucles), 4), np.float32)
    rgba[:, :3] = np.clip(rgb, 0, 1)
    for a in [a.name for a in me.color_attributes]:
        me.color_attributes.remove(me.color_attributes[a])
    attr = me.color_attributes.new("teinte", "BYTE_COLOR", "CORNER")
    attr.data.foreach_set("color_srgb", rgba.ravel())
    me.color_attributes.render_color_index = 0


passe = sys.argv[sys.argv.index("--") + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(DOSSIER / "abel.glb"), merge_vertices=True)
MATS = {n: matiere(n) for n in NOMS}
for ob in [o for o in bpy.context.scene.objects if o.type == "MESH"]:
    ob.data.transform(ob.matrix_world)
    ob.parent = None
    ob.matrix_world.identity()
    c = np.empty(len(ob.data.polygons) * 3)
    ob.data.polygons.foreach_get("center", c)
    (affine if "tete" in ob.name else affine_corps)(ob.data)
    c = np.empty(len(ob.data.polygons) * 3)
    ob.data.polygons.foreach_get("center", c)
    lab = (classe_tete if "tete" in ob.name else classe_corps)(c.reshape(-1, 3))
    lab = lisse(ob.data, lab, 22)
    habille(ob, lab)
    print("ZONES", ob.name, {n: int((lab == i).sum()) for i, n in enumerate(NOMS) if (lab == i).any()})
bpy.ops.export_scene.gltf(filepath=str(DOSSIER / "abel_textures.glb"), export_format="GLB")
rend(DOSSIER / f"texture{passe}_yeux.png", 1.708, 0.14, (0, 25), 800)
rend(DOSSIER / f"texture{passe}_tete.png", 1.69, 0.40, (0, 40, 90, 180))
rend(DOSSIER / f"texture{passe}_pied.png", 0.93, 2.05, (0, 45, 90, 180))
rend(DOSSIER / f"texture{passe}_buste.png", 1.30, 0.80, (0, 45, -90, 180))
