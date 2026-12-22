"""Vraies voitures (assets/voitures, modèles Sketchfab CC BY, voir assets/CREDITS.md) à la place des `car_*` calculées de vehicles.py.

Chaque modèle est importé, tourné (l'avant vers -y), mis à sa longueur réelle, posé au sol, fondu en un seul maillage, et ses matériaux sont remplacés par ceux de la ville
(`carbody` prend la teinte de la copie, `vitre`, `rubber`, `alloy`...) : Unreal les connaît déjà. Les matériaux à photo (feux, calandre du Ram, atlas du XT6 et de la Mustang)
sont gardés. Sans `assets/voitures`, `modele` rend None et vehicles.py garde ses voitures calculées.
Variantes : `variante(module, x, y)` remplace une partie des berlines et des SUV d'après leur place, sans toucher aux tirages (même fiche, même ville).
"""
import bpy
import numpy as np
from pathlib import Path

import photo
from meshbuf import ID, Frame, MeshBuf, lin

RACINE = Path(__file__).resolve().parents[1]
DOSSIER = RACINE / "assets" / "voitures"
CACHE = RACINE / "out" / "_voitures"               # images sorties des .glb (Unreal les lit sur le disque), 2048 au plus
NOIR, GRIS, SOMBRE = "#141517", "#5c5e60", "#26282b"
# matériau du modèle -> (matériau de la ville, couleur Col) ; None : gardé tel quel ; absent de la table : gardé
CROWN = {"Material.044": ("clothc", SOMBRE), "Material.071": ("carbody", None), "Material.088": ("rubber", None), "Material.089": ("alloy", None), "Material.090": ("rubber", None),
         "Material.091": ("vitrefume", None), "Material.092": ("alloy", None), "Material.093": ("glossc", NOIR), "Material.094": ("glossc", "#d9d9d2")}
MODELES = {
    "car_sedan": dict(dossier="camry", long=4.825, mats={
        "CAMRY": ("carbody", None), "CAMRY_int": ("clothc", GRIS), "CAMRY_luz": ("reflecteur", None), "CAMRY_luz2": ("feu_arriere", None), "CAMRY_plast": ("rubber", None),
        "CAMRY_rin": ("alloy", None), "Mold-Tech-8017": ("rubber", None), "bajo": ("rubber", None), "cromo": ("alloy", None), "disk": ("alloy", None), "vidrios": ("vitre", None)}),
    "car_sedan_b": dict(dossier="crownvic", long=5.38, mats=CROWN),
    "car_sedan_c": dict(dossier="mustang65", long=4.613, mats={"surfaceShader11SG": ("vitre", None), "surfaceShader12SG": ("feu_arriere", None)}),
    "car_suv": dict(dossier="tahoe", long=5.13, demi_tour=True, allege={"Rubber": .3, "Chrome": .7}, mats={
        "Bottom": ("rubber", None), "Chrome": ("alloy", None), "Chrome_2": ("glossc", NOIR), "Glass": ("vitre", None), "Interior": ("clothc", GRIS), "Interior_2": ("clothc", "#a59c8a"),
        "Paint": ("carbody", None), "Plastic": ("glossc", SOMBRE), "Red_Light": ("feu_arriere", None), "Rubber": ("rubber", None)}),
    "car_suv_b": dict(dossier="xt6", long=5.04, mats={"Paint_Color": ("carbody", None), "Index_0_2": ("vitrefume", None), "Index_0_2_SS": ("vitrefume", None)}),
    # le vrai fait 6,3 m : réduit à la longueur d'un pick-up à cabine simple, sinon il mord sur ses voisins de stationnement
    "car_pickup": dict(dossier="ram3500", long=5.75, mats={
        "1___Default": ("carbody", None), "1___Default0": ("glossc", SOMBRE), "1___Default1": ("alloy", None), "1___Default2": ("alloy", None), "5___Default": ("vitre", None),
        "8___Default": ("glossc", NOIR)}),
    "car_compact": dict(dossier="tesla", long=4.69, allege={"TireRubber": .35, "GlossyInterior": .35}, mats={
        "BlackSuade": ("clothc", NOIR), "BlackWash": ("glossc", NOIR), "Breaks": ("cast", None), "GlossyInterior": ("clothc", SOMBRE), "LicensePlateRed": ("glossc", "#b01a14"),
        "LicensePlateText": ("glossc", "#1c2c52"), "LicensePlateYellow": ("glossc", "#d8a31a"), "LightGrayInterior": ("clothc", "#8e8e8a"), "Mirror": ("alloy", None),
        "OrangeLights": ("glossc", "#d9701a"), "RedLight": ("feu_arriere", None), "Silver": ("alloy", None), "TireRubber": ("rubber", None), "Tire_Rims": ("alloy", None),
        "White": ("glossc", "#e4e4de"), "Wood": ("clothc", "#4a3420"), "carBrand": ("alloy", None), "carpaint": ("carbody", None), "glass": ("vitre", None),
        "glassDark": ("vitrefume", None), "innerLightMetals": ("reflecteur", None), "innerLights": ("reflecteur", None), "interiorGray": ("clothc", GRIS)}),
    "car_taxi": dict(dossier="crownvic", long=5.38, taxi=True, mats=CROWN),
}
VARIANTES = {"car_sedan": (("car_sedan_b", .36), ("car_sedan_c", .05)), "car_suv": (("car_suv_b", .4),)}


def fichier(kind):
    m = MODELES.get(kind)
    f = sorted((DOSSIER / m["dossier"]).glob("*.glb")) if m else []
    return f[0] if f else None


def disponible():
    return photo.available() and all(fichier(k) for k in MODELES)


def variante(kind, x, y):
    """Modèle posé en (x, y) : tirage d'après la place seule."""
    if kind not in VARIANTES or not disponible():
        return kind
    t = (np.sin(x * 12.9898 + y * 78.233) * 43758.5453) % 1.
    for nom, part in VARIANTES[kind]:
        if t < part:
            return nom
        t -= part
    return kind


def texture_seule(m, nom):
    """Matériau à photo gardé : renommé, opaque, ses images écrites sur le disque."""
    m.name = nom
    m.use_backface_culling = False
    nt = m.node_tree
    for l in list(nt.links):
        if l.to_socket.name.startswith(("Alpha", "Transmission")):
            nt.links.remove(l)
    CACHE.mkdir(parents=True, exist_ok=True)
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    for l in list(nt.links):                             # image « ORM » des .glb : seule la rugosité (canal vert) sert, dans une image grise ; pas de métal
        if l.to_node == bsdf and l.to_socket.name == "Metallic":
            nt.links.remove(l)
            bsdf.inputs["Metallic"].default_value = 0.
        elif l.to_node == bsdf and l.to_socket.name == "Roughness":
            src = l.from_node
            while src.type != "TEX_IMAGE" and any(i.is_linked for i in src.inputs):
                src = next(i for i in src.inputs if i.is_linked).links[0].from_node
            nt.links.remove(l)
            if src.type != "TEX_IMAGE" or not src.image:
                continue
            f = CACHE / f"{nom}_rugosite.png"
            if not f.exists():
                im = src.image.copy()
                if max(im.size) > 2048:
                    im.scale(*(max(1, v * 2048 // max(im.size)) for v in im.size))
                px = np.empty(im.size[0] * im.size[1] * 4, np.float32)
                im.pixels.foreach_get(px)
                px = px.reshape(-1, 4)
                px[:, 0] = px[:, 2] = px[:, 1]
                px[:, 3] = 1.
                g = bpy.data.images.new("rugosite", *im.size)
                g.colorspace_settings.name = "Non-Color"
                g.pixels.foreach_set(px.ravel())
                g.file_format = "PNG"
                g.save(filepath=str(f))
                bpy.data.images.remove(g)
                bpy.data.images.remove(im)
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image = bpy.data.images.load(str(f), check_existing=True)
            t.image.colorspace_settings.name = "Non-Color"
            nt.links.new(t.outputs["Color"], bsdf.inputs["Roughness"])
    for n in list(nt.nodes):
        im = n.image if n.type == "TEX_IMAGE" else None
        if im and im.packed_file and not any(o.is_linked for o in n.outputs):
            nt.nodes.remove(n)
        elif im and im.packed_file:
            f = CACHE / f"{nom}_{im.name.split('.')[0]}.png"
            if not f.exists():
                if max(im.size) > 2048:
                    im.scale(*(max(1, v * 2048 // max(im.size)) for v in im.size))
                im.file_format = "PNG"
                im.save(filepath=str(f))
            neuf = bpy.data.images.load(str(f), check_existing=True)
            neuf.colorspace_settings.name = im.colorspace_settings.name
            n.image = neuf


def allege(ob, ratio):
    d = ob.modifiers.new("d", "DECIMATE")
    d.ratio = ratio
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    ob.modifiers.clear()
    ob.data = me


def lumineux(z, y):
    b = MeshBuf()
    from signs import write
    for z0, z1, mat in ((z - .02, z + .02, "rubber"), (z + .02, z + .16, "lampglass"), (z + .16, z + .18, "rubber")):
        b.box(ID, -.34, .34, y - .11, y + .11, z0, z1, mat)
    write(b, Frame((0, y - .111, 0), (1, 0)), "TAXI", "black", 0, z + .05, .08, -.001, "#171717", fit=.5)
    write(b, Frame((0, y + .111, 0), (-1, 0)), "TAXI", "black", 0, z + .05, .08, -.001, "#171717", fit=.5)
    return b


def modele(kind, coll):
    """Objet prêt (origine au sol, au centre), ou None sans les fichiers."""
    f = fichier(kind)
    if not f or not photo.available():
        return None
    fiche = MODELES[kind]
    avant = set(bpy.data.objects)
    mats0, mailles0 = set(bpy.data.materials), set(bpy.data.meshes)
    bpy.ops.import_scene.gltf(filepath=str(f))
    bpy.context.view_layer.update()
    neufs = [o for o in bpy.data.objects if o not in avant]
    obs = [o for o in neufs if o.type == "MESH" and len(o.data.polygons)]
    for o in obs:
        M = o.matrix_world.copy()
        o.parent = None
        if o.data.users > 1:
            o.data = o.data.copy()
        o.data.transform(M)
        if M.determinant() < 0:
            o.data.flip_normals()
        o.matrix_world.identity()
    for o in neufs:
        if o not in obs:
            bpy.data.objects.remove(o)
    bpy.context.view_layer.update()
    co = np.concatenate([np.array([v.co for v in o.data.vertices], np.float64) for o in obs])
    lo, hi = co.min(0), co.max(0)
    k = fiche["long"] / (hi[1] - lo[1])
    r = -1. if fiche.get("demi_tour") else 1.
    cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
    vus = {origine(m.name) for o in obs for m in o.data.materials if m}
    if set(fiche["mats"]) - vus:
        raise RuntimeError(f"{kind} : matériaux absents de {f.name} : {sorted(set(fiche['mats']) - vus)}")
    for o in obs:
        nom = o.data.materials[0].name.split("__dup")[0] if o.data.materials else ""
        if nom in fiche.get("allege", {}):
            allege(o, fiche["allege"][nom])
        me = o.data
        a = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", a)
        a = a.reshape(-1, 3)
        a = np.column_stack(((a[:, 0] - cx) * r * k, (a[:, 1] - cy) * r * k, (a[:, 2] - lo[2]) * k)).astype(np.float32)
        if "custom_normal" in me.attributes:                            # normales du fichier : tournées avec le reste ci-dessous
            n = np.array([c.vector for c in me.corner_normals], np.float32) * (r, r, 1.)
        else:
            n = None
        me.vertices.foreach_set("co", a.ravel())
        me.update()
        if n is not None:
            me.normals_split_custom_set(n)
        # une seule couche d'UV, nommée comme ailleurs ; couleur Col par coin
        while len(me.uv_layers) > 1:
            me.uv_layers.remove(me.uv_layers[-1])
        if me.uv_layers:
            me.uv_layers[0].name = "UVMap"
        else:
            me.uv_layers.new(name="UVMap")
        for at in list(me.color_attributes):
            me.color_attributes.remove(at)
        c = np.ones((len(me.loops), 4), np.float32)
        if len(me.materials):
            idx = np.empty(len(me.polygons), np.int32)
            me.polygons.foreach_get("material_index", idx)
            tot = np.empty(len(me.polygons), np.int32)
            me.polygons.foreach_get("loop_total", tot)
            par_coin = np.repeat(idx, tot)
            for i, m in enumerate(me.materials):
                cible = fiche["mats"].get(origine(m.name))
                if cible:
                    me.materials[i] = bpy.data.materials[cible[0]]
                    if cible[1]:
                        c[par_coin == i, :3] = lin(cible[1])
                else:
                    nom = f"auto_{fiche['dossier']}_{origine(m.name)}".replace(".", "_")
                    if m.name.startswith("auto_"):
                        continue
                    if nom in bpy.data.materials:                    # déjà sorti par un autre modèle du même fichier (taxi)
                        me.materials[i] = bpy.data.materials[nom]
                    else:
                        texture_seule(m, nom)
        me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER").data.foreach_set("color", c.ravel())
    if fiche.get("taxi"):
        haut = max(v.co.z for o in obs for v in o.data.vertices if abs(v.co.y - .25) < .3 and abs(v.co.x) < .3)
        obs.append(lumineux(haut, .25).build(kind + "_lumineux", coll))
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    if len(obs) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = ob.data.name = kind
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    coll.objects.link(ob)
    for m in set(bpy.data.meshes) - mailles0:                    # maillages d'origine : tant qu'ils existent, leurs matériaux gardent leur nom pris
        if not m.users:
            bpy.data.meshes.remove(m)
    for m in set(bpy.data.materials) - mats0:
        if not m.users:
            bpy.data.materials.remove(m)
    return ob


def origine(nom):
    """Nom du matériau dans le fichier : Blender ajoute .001 quand le nom est déjà pris (les noms d'origine en .0xx des tables passent avant)."""
    if any(nom in m["mats"] for m in MODELES.values()):
        return nom
    return nom.rsplit(".", 1)[0] if nom[-4:-3] == "." and nom[-3:].isdigit() else nom
