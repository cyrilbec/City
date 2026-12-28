"""Rendus d'essai de la voie dans Blender (scènes de tools/voie_essais.py).

    blender -b --factory-startup --python-exit-code 1 -P tools/voie_rendu.py -- --voie out/voie --passe 1 --scene tunnel_a [--vues oeil,gros]
        [--echantillons 32] [--taille 1280]

Écrit <voie>/passe_<n>/<scene>_<vue>.jpg. Les matières ne sont que des aperçus : dans Unreal, mêmes noms d'emplacements.
"""
import argparse
import math
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "tools"))
import socle_voie as sv  # noqa: E402
import voie_maillages as vm  # noqa: E402
from voie_geom import Maillage  # noqa: E402


def noeud(nt, genre, **props):
    n = nt.nodes.new(genre)
    for k, v in props.items():
        setattr(n, k, v)
    return n


def matiere(nom, rugosite=0.85, metal=0.0, echelle=6.0, relief=0.5, var=0.28, etire=None, voronoi=None, spec=0.3):
    """Couleur « Col » modulée par deux bruits, relief léger."""
    m = bpy.data.materials.get(nom) or bpy.data.materials.new(nom)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    sortie = noeud(nt, "ShaderNodeOutputMaterial")
    b = noeud(nt, "ShaderNodeBsdfPrincipled")
    nt.links.new(b.outputs["BSDF"], sortie.inputs["Surface"])
    b.inputs["Roughness"].default_value = rugosite
    b.inputs["Metallic"].default_value = metal
    b.inputs["Specular IOR Level"].default_value = spec
    col = noeud(nt, "ShaderNodeAttribute", attribute_name="Col")
    geo = noeud(nt, "ShaderNodeNewGeometry")
    pos = geo.outputs["Position"]
    if etire:
        mp = noeud(nt, "ShaderNodeMapping")
        nt.links.new(noeud(nt, "ShaderNodeUVMap", uv_map="UV0").outputs["UV"], mp.inputs["Vector"])
        mp.inputs["Scale"].default_value = (etire[0], etire[1], 1)
        pos = mp.outputs["Vector"]
    n1 = noeud(nt, "ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = echelle
    n1.inputs["Detail"].default_value = 5.0
    n1.inputs["Roughness"].default_value = 0.65
    nt.links.new(pos, n1.inputs["Vector"])
    n2 = noeud(nt, "ShaderNodeTexNoise")
    n2.inputs["Scale"].default_value = 0.45
    n2.inputs["Detail"].default_value = 3.0
    nt.links.new(geo.outputs["Position"], n2.inputs["Vector"])
    somme = noeud(nt, "ShaderNodeMath", operation="ADD")
    nt.links.new(n1.outputs["Fac"], somme.inputs[0])
    nt.links.new(n2.outputs["Fac"], somme.inputs[1])
    plage = noeud(nt, "ShaderNodeMapRange")
    plage.inputs["From Min"].default_value = 0.65
    plage.inputs["From Max"].default_value = 1.35
    plage.inputs["To Min"].default_value = 1 - var
    plage.inputs["To Max"].default_value = 1 + var
    nt.links.new(somme.outputs[0], plage.inputs["Value"])
    mult = noeud(nt, "ShaderNodeVectorMath", operation="SCALE")
    nt.links.new(col.outputs["Color"], mult.inputs[0])
    nt.links.new(plage.outputs["Result"], mult.inputs["Scale"])
    base = mult.outputs["Vector"]
    haut = n1.outputs["Fac"]
    if voronoi:
        v = noeud(nt, "ShaderNodeTexVoronoi", feature="F1")
        v.inputs["Scale"].default_value = voronoi
        nt.links.new(pos, v.inputs["Vector"])
        sep = noeud(nt, "ShaderNodeSeparateColor")
        nt.links.new(v.outputs["Color"], sep.inputs["Color"])
        r = noeud(nt, "ShaderNodeMapRange")
        r.inputs["To Min"].default_value = 0.5
        r.inputs["To Max"].default_value = 1.6
        nt.links.new(sep.outputs["Red"], r.inputs["Value"])
        m2 = noeud(nt, "ShaderNodeVectorMath", operation="SCALE")
        nt.links.new(base, m2.inputs[0])
        nt.links.new(r.outputs["Result"], m2.inputs["Scale"])
        base = m2.outputs["Vector"]
        inv = noeud(nt, "ShaderNodeMath", operation="SUBTRACT")
        inv.inputs[0].default_value = 1.0
        nt.links.new(v.outputs["Distance"], inv.inputs[1])
        haut = inv.outputs[0]
    nt.links.new(base, b.inputs["Base Color"])
    bosse = noeud(nt, "ShaderNodeBump")
    bosse.inputs["Strength"].default_value = relief
    bosse.inputs["Distance"].default_value = 0.035
    nt.links.new(haut, bosse.inputs["Height"])
    nt.links.new(bosse.outputs["Normal"], b.inputs["Normal"])
    return m


def matieres():
    matiere("voie_ballast", 0.95, 0, 9.0, 1.0, 0.3, voronoi=16.0, spec=0.1)
    matiere("voie_bois", 0.85, 0, 1.0, 0.45, 0.4, etire=(2.0, 28.0))
    matiere("voie_metal", 0.5, 0.55, 14.0, 0.2, 0.3, spec=0.4)
    matiere("voie_pierre", 0.9, 0, 7.0, 0.8, 0.3, spec=0.2)
    matiere("voie_suie", 0.95, 0, 9.0, 0.6, 0.35, spec=0.1)
    matiere("voie_roche", 0.95, 0, 2.2, 1.0, 0.55, spec=0.15)
    matiere("voie_toit", 0.85, 0, 8.0, 0.4, 0.3)
    matiere("voie_peinture", 0.7, 0, 5.0, 0.15, 0.15)
    matiere("voie_glace", 0.12, 0, 5.0, 0.25, 0.1, spec=0.6)
    matiere_brique()


def matiere_brique():
    """Aperçu de « voie_brique » (même dessin que unreal/scripts/voie_mat.py) : brique si u >= 0, crépi si u < 0, ardoise si v < 0."""
    if "voie_brique" in bpy.data.materials and bpy.data.materials["voie_brique"].get("faite"):
        return
    m = bpy.data.materials.get("voie_brique") or bpy.data.materials.new("voie_brique")
    m["faite"] = 1
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    L = nt.links.new
    sortie, b = noeud(nt, "ShaderNodeOutputMaterial"), noeud(nt, "ShaderNodeBsdfPrincipled")
    L(b.outputs["BSDF"], sortie.inputs["Surface"])
    b.inputs["Specular IOR Level"].default_value = 0.25
    col = noeud(nt, "ShaderNodeAttribute", attribute_name="Col").outputs["Color"]
    uv = noeud(nt, "ShaderNodeSeparateXYZ")
    L(noeud(nt, "ShaderNodeUVMap", uv_map="UV0").outputs["UV"], uv.inputs[0])
    geo = noeud(nt, "ShaderNodeNewGeometry")
    pos, nz = geo.outputs["Position"], noeud(nt, "ShaderNodeSeparateXYZ")
    L(geo.outputs["Normal"], nz.inputs[0])

    def calc(op, *e):
        n = noeud(nt, "ShaderNodeMath", operation=op)
        for i, v in enumerate(e):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L(v, n.inputs[i])
        return n.outputs[0]

    def plage(v, a, c, x=0.0, y=1.0):
        n = noeud(nt, "ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        for i, w in ((1, a), (2, c), (3, x), (4, y)):
            n.inputs[i].default_value = w
        L(v, n.inputs[0])
        return n.outputs[0]

    def melange(f, a, c, genre="MIX"):
        n = noeud(nt, "ShaderNodeMix", data_type="RGBA", blend_type=genre)
        for s, v in ((n.inputs["Factor"], f), (n.inputs["A"], a), (n.inputs["B"], c)):
            if isinstance(v, (int, float)):
                s.default_value = v
            elif isinstance(v, tuple):
                s.default_value = (*v, 1)
            else:
                L(v, s)
        return n.outputs["Result"]

    def bruit(e, d=5.0, etire=None):
        n = noeud(nt, "ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value = e, d, 0.65
        p = pos
        if etire:
            mp = noeud(nt, "ShaderNodeMapping")
            mp.inputs["Scale"].default_value = etire
            L(pos, mp.inputs["Vector"])
            p = mp.outputs[0]
        L(p, n.inputs["Vector"])
        return n.outputs["Fac"]
    u, v = calc("ABSOLUTE", uv.outputs[0]), calc("ABSOLUTE", uv.outputs[1])
    crepi, ardoise = calc("LESS_THAN", uv.outputs[0], 0.0), calc("LESS_THAN", uv.outputs[1], 0.0)
    plan = noeud(nt, "ShaderNodeCombineXYZ")
    L(u, plan.inputs[0]), L(v, plan.inputs[1])

    def appareil(larg, haut, joint):
        n = noeud(nt, "ShaderNodeTexBrick")
        n.inputs["Color1"].default_value, n.inputs["Color2"].default_value, n.inputs["Mortar"].default_value = (0, 0, 0, 1), (1, 1, 1, 1), (0.5, 0.5, 0.5, 1)
        for c, w in (("Scale", 1.0), ("Mortar Size", joint), ("Mortar Smooth", 0.3), ("Brick Width", larg), ("Row Height", haut)):
            n.inputs[c].default_value = w
        L(plan.outputs[0], n.inputs["Vector"])
        s = noeud(nt, "ShaderNodeSeparateColor")
        L(n.outputs["Color"], s.inputs[0])
        return s.outputs[0], n.outputs["Fac"]
    ton_b, joint_b = appareil(0.22, 0.075, 0.006)
    ton_a, joint_a = appareil(0.22, 0.20, 0.004)
    grain, lent, coule = bruit(14.0), bruit(0.7, 4.0), bruit(1.0, 5.0, (6.0, 6.0, 0.25))

    def fois(c, f):
        n = noeud(nt, "ShaderNodeVectorMath", operation="SCALE")
        L(c, n.inputs[0]), L(f, n.inputs["Scale"])
        return n.outputs["Vector"]
    reprise, _ = appareil(1.54, 0.90, 0.0)                                                                              # pans remontés avec d'autres briques
    nu = melange(plage(reprise, 0.86, 0.87), col, fois(col, calc("ADD", 0.62, 0.0)))
    nu = melange(plage(reprise, 0.12, 0.11), nu, melange(0.35, col, (0.40, 0.21, 0.12)))
    brique = fois(nu, calc("ADD", calc("MULTIPLY", ton_b, 0.85), calc("ADD", 0.28, calc("MULTIPLY", grain, 0.58))))
    brique = melange(joint_b, brique, (0.24, 0.20, 0.155))
    brique = melange(calc("MULTIPLY", plage(lent, 0.54, 0.70), 0.32), brique, (0.42, 0.36, 0.29))                       # salpêtre
    usee = melange(joint_b, fois(noeud(nt, "ShaderNodeRGB").outputs[0], calc("ADD", 0.5, calc("MULTIPLY", ton_b, 0.8))), (0.24, 0.20, 0.155))
    for n in nt.nodes:
        if n.type == "RGB":
            n.outputs[0].default_value = (0.25, 0.09, 0.05, 1)
    enduit = fois(col, calc("ADD", 0.62, calc("MULTIPLY", coule, 0.72)))
    eclat = plage(calc("ADD", lent, calc("MULTIPLY", grain, 0.16)), 0.675, 0.69)                                         # le crépi tombe par plaques
    enduit = melange(eclat, enduit, usee)
    # fissures fines du crépi, coulures sous les gouttières (égouts à 5,3 et 8,6 m : v = hauteur + 2)
    fente = calc("MULTIPLY", plage(calc("ABSOLUTE", calc("SUBTRACT", bruit(0.9, 6.0), 0.5)), 0.0045, 0.0015), plage(lent, 0.46, 0.52))
    enduit = melange(calc("MULTIPLY", fente, 0.8), enduit, (0.10, 0.075, 0.045))
    mur = melange(crepi, brique, enduit)
    droit = calc("LESS_THAN", calc("ABSOLUTE", nz.outputs[2]), 0.6)                                                     # murs seuls : un pavage n'a pas de pied
    sous = calc("ADD", calc("MULTIPLY", calc("SUBTRACT", 1.0, crepi), calc("MULTIPLY", plage(v, 5.6, 7.1), plage(v, 7.6, 7.3))), plage(v, 8.6, 10.5))
    mur = melange(calc("MULTIPLY", calc("MULTIPLY", calc("MULTIPLY", sous, droit), plage(coule, 0.47, 0.62)), 0.62), mur, (0.045, 0.042, 0.034))
    humide = calc("MULTIPLY", plage(calc("ADD", v, calc("MULTIPLY", lent, 1.6)), 2.45, 3.7, 1.0, 0.0), calc("MULTIPLY", droit, 0.72))
    mur = melange(humide, mur, (0.055, 0.050, 0.030))
    tuile = fois(melange(plage(ton_a, 0.78, 0.8), col, fois(col, calc("ADD", 1.28, 0.0))), calc("ADD", 0.48, calc("ADD", calc("MULTIPLY", ton_a, 0.52), calc("MULTIPLY", grain, 0.62))))
    tuile = melange(calc("MULTIPLY", plage(ton_a, 0.13, 0.12), 0.45), tuile, (0.10, 0.062, 0.058))                       # quelques ardoises violettes
    tuile = melange(joint_a, tuile, (0.02, 0.02, 0.022))
    tuile = melange(calc("MULTIPLY", plage(lent, 0.5, 0.7), 0.35), tuile, (0.10, 0.10, 0.045))                          # lichen
    L(melange(ardoise, mur, tuile), b.inputs["Base Color"])
    creux = calc("ADD", calc("MULTIPLY", joint_b, calc("SUBTRACT", 1.0, calc("MULTIPLY", crepi, calc("SUBTRACT", 1.0, eclat)))), 0.0)
    creux = calc("ADD", calc("MULTIPLY", creux, calc("SUBTRACT", 1.0, ardoise)), calc("MULTIPLY", joint_a, ardoise))
    creux = calc("ADD", creux, calc("MULTIPLY", calc("MULTIPLY", eclat, crepi), 0.8))
    bosse = noeud(nt, "ShaderNodeBump")
    bosse.inputs["Strength"].default_value, bosse.inputs["Distance"].default_value = 0.6, 0.012
    L(calc("ADD", calc("SUBTRACT", 1.0, creux), calc("MULTIPLY", grain, 0.35)), bosse.inputs["Height"])
    L(bosse.outputs["Normal"], b.inputs["Normal"])
    L(calc("SUBTRACT", 0.92, calc("MULTIPLY", ardoise, 0.35)), b.inputs["Roughness"])


def matiere_terrain():
    m = bpy.data.materials.new("essai_terrain")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.95
    b.inputs["Specular IOR Level"].default_value = 0.1
    geo = noeud(nt, "ShaderNodeNewGeometry")
    sep = noeud(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["True Normal"], sep.inputs["Vector"])

    def bruit(echelle, detail=5.0):
        n = noeud(nt, "ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = echelle
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = 0.65
        nt.links.new(geo.outputs["Position"], n.inputs["Vector"])
        return n.outputs["Fac"]

    def rampe(entree, arrets):
        r = noeud(nt, "ShaderNodeValToRGB")
        e = r.color_ramp.elements
        e[0].position, e[0].color = arrets[0][0], (*arrets[0][1], 1)
        e[1].position, e[1].color = arrets[1][0], (*arrets[1][1], 1)
        for p, c in arrets[2:]:
            q = e.new(p)
            q.color = (*c, 1)
        nt.links.new(entree, r.inputs["Fac"])
        return r.outputs["Color"]
    herbe = rampe(bruit(0.35, 8.0), [(0.35, (0.055, 0.062, 0.022)), (0.52, (0.105, 0.105, 0.035)), (0.68, (0.19, 0.155, 0.07))])
    roche = rampe(bruit(0.16, 9.0), [(0.3, (0.07, 0.062, 0.055)), (0.55, (0.17, 0.15, 0.125)), (0.75, (0.27, 0.235, 0.19))])
    somme = noeud(nt, "ShaderNodeMath", operation="MULTIPLY_ADD")
    somme.inputs[1].default_value = 0.35
    nt.links.new(bruit(0.09), somme.inputs[0])
    nt.links.new(sep.outputs["Z"], somme.inputs[2])
    pente = noeud(nt, "ShaderNodeMapRange")
    pente.inputs["From Min"].default_value = 0.83
    pente.inputs["From Max"].default_value = 0.98
    nt.links.new(somme.outputs[0], pente.inputs["Value"])
    mix = noeud(nt, "ShaderNodeMix", data_type="RGBA")
    nt.links.new(pente.outputs["Result"], mix.inputs["Factor"])
    nt.links.new(roche, mix.inputs["A"])
    nt.links.new(herbe, mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], b.inputs["Base Color"])
    bosse = noeud(nt, "ShaderNodeBump")
    bosse.inputs["Strength"].default_value = 0.7
    bosse.inputs["Distance"].default_value = 0.4
    nt.links.new(bruit(1.3, 7.0), bosse.inputs["Height"])
    nt.links.new(bosse.outputs["Normal"], b.inputs["Normal"])
    return m


def maillage_simple(nom, V, F, mat):
    me = bpy.data.meshes.new(nom)
    me.from_pydata(V.tolist(), [], F.tolist())
    me.materials.append(mat)
    ob = bpy.data.objects.new(nom, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def terrain(tab, cle, o, mat, mat_eau, trou_central=None):
    x0, y0, pas = tab[cle + "_x"]
    Z = tab[cle + "_z"].astype(float)
    n = Z.shape[0]
    X, Y = np.meshgrid(x0 + np.arange(n) * pas - o[0], y0 + np.arange(n) * pas - o[1])
    base = np.arange(n * n).reshape(n, n)
    F = np.stack([base[:-1, :-1], base[:-1, 1:], base[1:, 1:], base[1:, :-1]], -1).reshape(-1, 4)
    garde = ~tab[cle + "_trou"].ravel()
    if trou_central:
        c, demi = trou_central
        xc, yc = (X[:-1, :-1] + pas / 2).ravel() + o[0] - c[0], (Y[:-1, :-1] + pas / 2).ravel() + o[1] - c[1]
        garde &= ~((np.abs(xc) < demi - pas) & (np.abs(yc) < demi - pas))
        r = np.maximum(np.abs(X + o[0] - c[0]), np.abs(Y + o[1] - c[1]))        # sous le terrain fin, le fond lointain plonge
        Z = Z - np.where(r < demi - 1, 30.0, np.where(r < demi + pas, 1.5, 0.0))
    V = np.column_stack([X.ravel(), Y.ravel(), Z.ravel() - o[2]])
    maillage_simple(cle, V, F[garde], mat)
    eau = tab[cle + "_eau"]
    mouille = ~np.isnan(eau)
    if mouille.any():
        e = np.nan_to_num(eau.astype(float))
        plat = lambda a: (np.maximum(np.maximum(a[:-1, :-1], a[1:, 1:]), np.maximum(a[1:, :-1], a[:-1, 1:]))
                          - np.minimum(np.minimum(a[:-1, :-1], a[1:, 1:]), np.minimum(a[1:, :-1], a[:-1, 1:])))
        sel = garde & ((mouille[:-1, :-1] | mouille[1:, 1:]) & (plat(np.where(mouille, e, float(np.median(e[mouille])))) < 1.5)).ravel()
        niv = float(np.median(e[mouille]))
        W = np.column_stack([X.ravel(), Y.ravel(), np.where(mouille, e, niv).ravel() - o[2]])
        maillage_simple(cle + "_eau", W, F[sel], mat_eau)


def lumiere():
    sc = bpy.context.scene
    w = bpy.data.worlds.new("ciel")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    fond = nt.nodes["Background"]
    tc = noeud(nt, "ShaderNodeTexCoord")
    sep = noeud(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    r = noeud(nt, "ShaderNodeValToRGB")
    e = r.color_ramp.elements
    e[0].position, e[0].color = 0.0, (0.55, 0.62, 0.70, 1)
    e[1].position, e[1].color = 0.45, (0.16, 0.30, 0.58, 1)
    nt.links.new(sep.outputs["Z"], r.inputs["Fac"])
    nt.links.new(r.outputs["Color"], fond.inputs["Color"])
    fond.inputs["Strength"].default_value = 0.85
    s = bpy.data.lights.new("soleil", "SUN")
    s.energy = 3.6
    s.color = (1.0, 0.93, 0.80)
    s.angle = math.radians(0.6)
    os_ = bpy.data.objects.new("soleil", s)
    sc.collection.objects.link(os_)
    os_.rotation_euler = (math.radians(52), 0, math.radians(-38))
    return os_


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--voie", default=str(RACINE / "out" / "voie"))
    a.add_argument("--passe", default="1")
    a.add_argument("--scene", required=True)
    a.add_argument("--vues", default="")
    a.add_argument("--echantillons", type=int, default=32)
    a.add_argument("--taille", type=int, default=1280)
    a.add_argument("--blend", action="store_true")
    o = a.parse_args(sys.argv[sys.argv.index("--") + 1:])
    voie = Path(o.voie)
    t0 = time.time()
    vm.vider()
    sc = bpy.context.scene
    matieres()
    vm.bornes_tunnels(voie)
    mat_t = matiere_terrain()
    mat_e = bpy.data.materials.new("essai_eau")
    mat_e.use_nodes = True
    b = mat_e.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.02, 0.07, 0.09, 1)
    b.inputs["Roughness"].default_value = 0.08
    soleil = lumiere()
    module = None
    for nom_scene in o.scene.split(","):
        meta, tab = sv.lire_npz(voie / "essais" / (nom_scene + ".npz"))
        for ob in list(sc.collection.objects):
            if ob != soleil:
                bpy.data.objects.remove(ob)
        for me in list(bpy.data.meshes):
            if not me.users:
                bpy.data.meshes.remove(me)
        cx, cy = meta["centre"]
        z = tab["fin_z"]
        origine = (cx, cy, float(np.median(z)))
        terrain(tab, "fin", origine, mat_t, mat_e)
        terrain(tab, "loin", origine, mat_t, mat_e, ((cx, cy), meta["demi"]))
        module = vm.objets_complets("module", vm.module_cremaillere())
        module.hide_render = True
        module.hide_viewport = True
        tris = 0
        for ident in meta["blocs"]:
            mt, tb = vm.lire_bloc(voie, ident)
            M, _, gares = vm.bloc_maillage(mt, tb)
            ox, oy = mt["origine"]
            dec = Vector((ox - origine[0], oy - origine[1], -origine[2]))
            for nom, G in [("bloc_" + ident, M)] + [("gare_" + n, g[0]) for n, g in gares.items()]:
                if G.triangles():
                    ob = vm.objets_complets(nom, G)
                    ob.location = dec
                    tris += G.triangles()
            for x, y, zz, lacet, tangage in tb.get("crem", []):
                if abs(x + ox - cx) > meta["demi"] + 60 or abs(y + oy - cy) > meta["demi"] + 60:
                    continue
                inst = bpy.data.objects.new("crem", module.data)
                inst.location = Vector((x, y, zz)) + dec
                inst.rotation_euler = (0, -tangage, lacet)
                sc.collection.objects.link(inst)
        matieres()
        sc.render.engine = "CYCLES"
        prefs = bpy.context.preferences.addons["cycles"].preferences
        try:
            prefs.compute_device_type = "OPTIX"
            prefs.get_devices()
            for d in prefs.devices:
                d.use = d.type != "CPU"
            sc.cycles.device = "GPU"
        except Exception as e:                  # noqa: BLE001
            print("GPU indisponible :", e)
        sc.cycles.samples = o.echantillons
        sc.cycles.use_denoising = True
        sc.cycles.max_bounces = 6
        sc.render.resolution_x, sc.render.resolution_y = o.taille, int(o.taille * 0.62)
        sc.render.image_settings.file_format = "JPEG"
        sc.render.image_settings.quality = 90
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "None"
        camdata = bpy.data.cameras.new("cam")
        camdata.clip_start, camdata.clip_end = 0.05, 6000
        cam = bpy.data.objects.new("cam", camdata)
        sc.collection.objects.link(cam)
        sc.camera = cam
        vues = [v for v in o.vues.split(",") if v]
        for c in meta["cams"]:
            if vues and c["nom"] not in vues:
                continue
            pos = Vector(c["pos"]) - Vector(origine)
            cible = Vector(c["cible"]) - Vector(origine)
            cam.location = pos
            cam.rotation_euler = (cible - pos).to_track_quat("-Z", "Y").to_euler()
            camdata.lens = c["focale"]
            lampe = None
            if c.get("lampe"):
                l = bpy.data.lights.new("lampe", "POINT")
                l.energy = c["lampe"] * 4
                l.color = (1.0, 0.82, 0.58)
                l.shadow_soft_size = 0.2
                lampe = bpy.data.objects.new("lampe", l)
                sc.collection.objects.link(lampe)
                lampe.location = pos + (cible - pos).normalized() * 0.6 + Vector((0, 0, 0.4))
            sc.view_settings.exposure = c.get("expo", 0.0)
            v = cible - pos                                   # soleil de trois quarts dans le dos du spectateur, pour juger les faces vues
            soleil.rotation_euler = (math.radians(50), 0, math.atan2(-v.x, v.y) + math.radians(c.get("soleil", 38)))
            f = voie / ("passe_%s" % o.passe) / ("%s_%s.jpg" % (meta["nom"], c["nom"]))
            sc.render.filepath = str(f)
            bpy.ops.render.render(write_still=True)
            print("rendu %s (%.0f s)" % (f.name, time.time() - t0), flush=True)
            if lampe:
                bpy.data.objects.remove(lampe)
        print("scène %s : %d triangles de voie et gares (%.0f s)" % (nom_scene, tris, time.time() - t0))
        if o.blend:
            bpy.ops.wm.save_as_mainfile(filepath=str(voie / "essais" / (nom_scene + ".blend")))


main()
