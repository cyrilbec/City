"""Matières PBR fournies (REFERENCES_TECHNIQUES/Textures Abel PBR.zip), avec l'usure par sommet."""
import shutil

import bpy
import numpy as np

import t_commun as C
from corps import PBR

LISTE = {   # dossier fourni, côté de la tuile en mètres, teinte, velours
    "mackinaw": ("01_Laine_Mackinaw", .088, (.49, .47, .48), .08), "drap": ("03_Drap_Gris", .12, (.84, .78, .71), .2), "flanelle": ("03_Drap_Gris", .07, (.86, .90, .96), .2),
    "laine": ("03_Drap_Gris", .06, (2.1, 1.95, 1.7), .2), "cuir": ("05_Cuir_Graisse", .12, (.95, .92, .90), 0), "semelle": ("05_Cuir_Graisse", .20, (.42, .43, .45), 0),
    "sangle": ("19_Toile_Laniere", .10, (.80, .78, .74), .1), "lacet": ("19_Toile_Laniere", .05, (.55, .45, .36), 0), "fil": ("15_Cheveux_Blancs", .03, (.50, .50, .50), 0),
    "feutre": ("03_Drap_Gris", .22, (1.30, 1.17, 1.10), .10), "foulard": ("03_Drap_Gris", .05, (.95, 1.34, 1.75), .1), "orignal": ("12_Peau_Grain", .09, (.31, .33, .26), .12),
    "corne": ("05_Cuir_Graisse", .05, (.60, .50, .42), 0), "reprise": ("03_Drap_Gris", .05, (.62, .58, .53), .2),
}


def tuile(nom):
    return LISTE[nom][1]


def teinte_image(src, teinte, dst):
    cle = dst.with_suffix(".txt")
    if dst.exists() and cle.exists() and cle.read_text() == str(teinte):
        return
    a = C.lit_image(src)[..., :3]
    if "Feutre" in dst.name:                                    # feutre usé : la trame du drap disparaît sous les taches et le poil ras
        rng = np.random.default_rng(5)
        n = a.shape[0]
        f = np.hypot(*np.meshgrid(np.fft.fftfreq(n) * n, np.fft.fftfreq(n) * n))

        def tache(pente, coupe):                                # bruit raccordable, moyenne 0, écart 1
            s = np.fft.ifft2(np.fft.fft2(rng.normal(size=(n, n))) * (f > coupe) / np.maximum(f, 1) ** pente).real
            return ((s - s.mean()) / s.std())[..., None]
        gros, moyen, fin = tache(1.7, 1), tache(1.2, 6), tache(.35, 60)
        a = np.median(a.reshape(-1, 3)[::97], axis=0) * (1 + .09 * gros + .08 * moyen + .17 * fin)
        a = np.clip(a * (1 + np.clip(moyen + .7 * gros - 1.2, 0, 1.2) * np.array((.20, .10, .03))), .02, 1)
    lin = np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4) * np.array(teinte)
    a = np.where(lin <= .0031308, lin * 12.92, 1.055 * np.maximum(lin, 1e-9) ** (1 / 2.4) - .055)
    C.ecrit_png(dst, np.clip(a, 0, 1).astype(np.float32))
    cle.write_text(str(teinte))


def pbr(nom):
    cle = "M_Abel_" + nom.capitalize()
    m = bpy.data.materials.get(cle)
    if m:
        return m
    dossier, _t, teinte, velours = LISTE[nom]
    m = bpy.data.materials.new(cle)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    im = {}
    d = C.SORTIE / "textures"
    for c in ("BaseColor", "Normal", "Roughness"):
        t = im[c] = nt.nodes.new("ShaderNodeTexImage")
        if c == "BaseColor":                                    # couleur fournie, teinte d'Abel incluse : rien à recalculer dans Unreal
            f = d / f"T_Abel_{nom.capitalize()}_BaseColor.png"
            teinte_image(PBR / dossier / f"{c}.png", teinte, f)
        else:
            f = d / f"T_PBR_{dossier}_{c}.png"
            if not f.exists():
                shutil.copy2(PBR / dossier / f"{c}.png", f)
        t.image = bpy.data.images.load(str(f), check_existing=True)
        if c != "BaseColor":
            t.image.colorspace_settings.name = "Non-Color"
    att, mx = nt.nodes.new("ShaderNodeVertexColor"), nt.nodes.new("ShaderNodeMix")
    att.layer_name = "usure"
    mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
    mx.inputs[0].default_value = 1
    mx.clamp_result = False
    nt.links.new(im["BaseColor"].outputs[0], mx.inputs[6])
    nt.links.new(att.outputs["Color"], mx.inputs[7])
    nt.links.new(mx.outputs[2], b.inputs["Base Color"])
    nt.links.new(im["Roughness"].outputs[0], b.inputs["Roughness"])
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 1.0
    nt.links.new(im["Normal"].outputs[0], nm.inputs["Color"])
    nt.links.new(nm.outputs[0], b.inputs["Normal"])
    if velours:
        b.inputs["Sheen Weight"].default_value = velours
        b.inputs["Sheen Roughness"].default_value = .5
    return m


def metal(nom="M_Abel_Laiton", couleur=(.38, .27, .12), rug=.42):
    return C.matiere_simple(nom, couleur, rug, 1.0)


def objet(nom, verts, faces, uv, mat, usure=None, lisse=True):
    """uv en mètres, par coin de face ; usure : tableau par sommet (1 = neuf) ou None."""
    me = bpy.data.meshes.new(nom)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], [tuple(map(int, f)) for f in faces])
    t = tuile(mat) if isinstance(mat, str) else 1.0
    me.materials.append(pbr(mat) if isinstance(mat, str) else mat)
    couche = me.uv_layers.new(name="UVMap")
    couche.data.foreach_set("uv", (np.array([c for f in uv for c in f], np.float32) / t).ravel())
    a = me.color_attributes.new("usure", "FLOAT_COLOR", "POINT")
    k = np.ones(len(verts)) if usure is None else np.asarray(usure)
    if k.ndim == 1:
        k = np.repeat(k[:, None], 3, 1)
    a.data.foreach_set("color", np.hstack([k, np.ones((len(k), 1))]).astype(np.float32).ravel())
    if lisse:
        me.shade_smooth()
    me.validate()
    ob = bpy.data.objects.new(nom, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def tube(nom, pts, r, mat, n=6, ferme=False, bouts=True, aplati=1.0, ref=None):
    """Tube de t_commun, avec les matières d'Abel."""
    o = C.tube(nom, pts, r, C.matiere_simple("m_vide", (.5, .5, .5)), n=n, ferme=ferme, bouts=bouts, aplati=aplati, normale_ref=ref)
    return change(o, mat)


def change(o, mat):
    if isinstance(mat, str):
        o.data.materials.clear()
        o.data.materials.append(pbr(mat))
        uv = o.data.uv_layers[0].data
        a = np.empty(len(uv) * 2, np.float32)
        uv.foreach_get("uv", a)
        uv.foreach_set("uv", a / tuile(mat))
    else:
        o.data.materials.clear()
        o.data.materials.append(mat)
    for a in list(o.data.color_attributes):
        o.data.color_attributes.remove(a)
    a = o.data.color_attributes.new("usure", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.ones(len(o.data.vertices) * 4, np.float32))
    return o


def fusion(nom, obs):
    obs = [o for o in obs if o]
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    if len(obs) > 1:
        bpy.ops.object.join()
    obs[0].name = obs[0].data.name = nom
    return obs[0]
