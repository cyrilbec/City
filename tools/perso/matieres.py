"""Matières d'un personnage : quelle tuile PBR va sur quelle partie d'une pièce, et cuisson de la BaseColor sur ses UV.

Les règles repèrent les parties par la position des faces dans la boîte de la pièce (0..1 en x, y vers l'arrière, z)."""
import math

import bpy
import numpy as np

import commun as C

def PBR():
    return C.BASE / "sources" / "MATERIAUX_PBR"


def tuile_de(nom):
    """(taille en m, rugosité, métal) d'une matière, lue dans la fiche."""
    return C.CFG["tuiles"][nom]


def argile():
    m = bpy.data.materials.get("M_argile") or bpy.data.materials.new("M_argile")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (.42, .41, .40, 1)
    b.inputs["Roughness"].default_value = .7
    return m


def image(f, lineaire=False):
    im = bpy.data.images.load(str(f), check_existing=True)
    if lineaire:
        im.colorspace_settings.name = "Non-Color"
    return im


def detail_trellis(obj):
    """Texture de couleur sortie de TRELLIS (grise ici) et sa valeur médiane : elle porte coutures, plis et usure."""
    for m in obj.data.materials:
        if m and m.use_nodes:
            for l in m.node_tree.links:
                if l.to_socket.name == "Base Color" and l.from_node.type == "TEX_IMAGE":
                    im = l.from_node.image
                    a = np.array(im.pixels[:], np.float32).reshape(-1, 4)[::17, :3].mean(1)
                    a = a[a > .08]
                    return im, float(np.median(a)) if len(a) else .6
    return None, 1.0


def _cuisson(nom, detail, med, cible, teinte, boite, repere="Object"):
    """Matériau provisoire : tuile projetée en boîte x détail TRELLIS, émis pour être cuit dans `cible`."""
    m = bpy.data.materials.new("cuit_" + nom)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    n, L = nt.nodes.new, nt.links.new
    sortie, emis = n("ShaderNodeOutputMaterial"), n("ShaderNodeEmission")
    L(emis.outputs[0], sortie.inputs[0])
    coord, mapp, tuile = n("ShaderNodeTexCoord"), n("ShaderNodeMapping"), n("ShaderNodeTexImage")
    taille = tuile_de(nom)[0]
    tuile.image = image(PBR() / nom / "BaseColor.png")
    if nom == "17_Iris":                                  # iris : projection de face, centrée
        sep, comb = n("ShaderNodeSeparateXYZ"), n("ShaderNodeCombineXYZ")
        L(coord.outputs["Object"], sep.inputs[0])
        L(sep.outputs["X"], comb.inputs["X"])
        L(sep.outputs["Z"], comb.inputs["Y"])
        mapp.inputs["Scale"].default_value = (1 / taille,) * 3
        mapp.inputs["Location"].default_value = (.5, .5, 0)
        L(comb.outputs[0], mapp.inputs["Vector"])
        tuile.extension = "EXTEND"
    else:
        tuile.projection, tuile.projection_blend = "BOX", .15
        mapp.inputs["Scale"].default_value = (1 / taille,) * 3
        L(coord.outputs[repere], mapp.inputs["Vector"])
    L(mapp.outputs[0], tuile.inputs["Vector"])
    couleur = tuile.outputs["Color"]
    fort = {"15_Cheveux_Blancs": 1.6, "18_Poils_Sombres": 1.4, "12_Peau_Grain": 1.5, "10_Fourrure_SousCouche": 1.7}.get(nom, 1.15)
    if detail:
        d, bw, mul, pw, cl = n("ShaderNodeTexImage"), n("ShaderNodeRGBToBW"), n("ShaderNodeMath"), n("ShaderNodeMath"), n("ShaderNodeClamp")
        d.image = detail
        L(d.outputs["Color"], bw.inputs[0])
        mul.operation = "DIVIDE"
        L(bw.outputs[0], mul.inputs[0])
        med_lin = ((med + .055) / 1.055) ** 2.4          # l'image est sRGB, le nœud la rend linéaire
        mul.inputs[1].default_value = max(med_lin, .02)
        pw.operation = "POWER"
        L(mul.outputs[0], pw.inputs[0])
        pw.inputs[1].default_value = fort * .6
        L(pw.outputs[0], cl.inputs["Value"])
        cl.inputs["Min"].default_value, cl.inputs["Max"].default_value = .35, 1.35
        mix = n("ShaderNodeVectorMath")
        mix.operation = "SCALE"
        L(couleur, mix.inputs[0])
        L(cl.outputs[0], mix.inputs["Scale"])
        couleur = mix.outputs[0]
    if teinte != 1:
        t = n("ShaderNodeVectorMath")
        t.operation = "SCALE"
        L(couleur, t.inputs[0])
        t.inputs["Scale"].default_value = teinte
        couleur = t.outputs[0]
    L(couleur, emis.inputs["Color"])
    c = n("ShaderNodeTexImage")
    c.image = cible
    nt.nodes.active = c
    return m


def regions(obj, pid):
    """Indice de matière par face, selon « matieres » de la fiche (masques sur x, y, z de 0 à 1 dans la boîte)."""
    regle = C.CFG["matieres"].get(pid) or {"fond": next(iter(C.CFG["tuiles"]))}
    parties = regle.get("parties", [])
    me = obj.data
    n = len(me.polygons)
    idx = np.zeros(n, np.int32)
    noms = [regle["fond"]] + [p[0] for p in parties]
    if any(p[1] is None for p in parties):              # parties déjà séparées par le constructeur Blender
        me.polygons.foreach_get("material_index", idx)
        return noms, idx
    c = np.empty(n * 3, np.float32)
    me.polygons.foreach_get("center", c)
    c = c.reshape(-1, 3)
    V = C.sommets(obj)
    lo, hi = V.min(0), V.max(0)
    x, y, z = ((c - lo) / np.maximum(hi - lo, 1e-6)).T
    for i, (_, expr) in enumerate(parties, 1):
        idx[eval(expr, {"__builtins__": {}}, dict(x=x, y=y, z=z, abs=np.abs, hypot=np.hypot))] = i
    return noms, idx


def depliage(obj):
    C.actif(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.003)
    bpy.ops.object.mode_set(mode="OBJECT")


def habille(obj, el, dossier, taille=2048):
    """Cuit la couleur de la pièce et remplace ses matériaux par des matériaux exportables."""
    pid = el["id"]
    detail, med = detail_trellis(obj)
    if not obj.data.uv_layers:
        depliage(obj)
    noms, idx = regions(obj, pid)
    cible = bpy.data.images.new(f"T_{pid}_BaseColor", taille, taille, alpha=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"                              # la carte graphique sert à TRELLIS
    sc.cycles.samples = 1
    obj.data.materials.clear()
    for nom in noms:
        obj.data.materials.append(_cuisson(nom, detail, med, cible, C.CFG.get("teinte", {}).get(pid, 1.0), None))
    obj.data.polygons.foreach_set("material_index", idx)
    C.actif(obj)
    bpy.ops.object.bake(type="EMIT", margin=6, use_clear=True)
    f = dossier / f"T_{pid}_BaseColor.png"
    cible.filepath_raw, cible.file_format = str(f), "PNG"
    cible.save()
    cuit = image(f)
    cuit.reload()
    finals = []
    for nom in noms:
        m = bpy.data.materials.new(f"M_{C.CFG['nom']}_{pid}_{nom[3:]}")
        m.use_nodes = True
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = cuit
        nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
        _, b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = tuile_de(nom)
        finals.append(m)
    for i, m in enumerate(finals):
        obj.data.materials[i] = m
    obj.data.polygons.foreach_set("material_index", idx)
