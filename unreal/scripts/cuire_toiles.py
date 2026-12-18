"""Cuit l'atlas des tableaux des peintres (matériaux « toile » et « toilev » de blender/materials.py) : 4 x 4 toiles de 1024 px = 4096 px.
Le matériau de Blender est entièrement calculé (graine = Col.r + rnd x 0,7316, sujet : bayou, rue créole, jazzman, abstraction) : on le fait
cuire dans Blender (Cycles, couleur diffuse seule) sur un plan aux UV 0..1, une toile par case, avec 16 graines choisies pour que chaque sujet soit représenté
(4 bayous, 5 rues, 3 jazzmen, 4 abstractions) ; la largeur/hauteur est fixée à 1,2 (celle de la plupart des toiles) : une toile plus large ou plus haute est étirée un peu.
    python unreal/scripts/cuire_toiles.py [dossier de sortie]      (défaut : out/vieux_carre/unreal/textures/toiles : diff.png)
Lancé hors Blender, il lance Blender (en arrière-plan, sans interface) sur lui-même, puis assemble les cases (Pillow). Sans carte graphique (Cycles CPU).
Dans Unreal, M_Toile (unreal/scripts/materiaux_ue.py) choisit la case par frac(Col.r + rnd x 0,7316) : case = ligne x 4 + colonne, ligne 0 en haut de l'image.
"""
import os
import random
import subprocess
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
BLENDER_EXE = "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
N = 1024            # pixels par case
NB = 4              # cases par côté
ASPECT = 1.2


def graines():
    """16 graines : quotas par sujet (t = frac(31,7 x graine) < .27 bayou, < .62 rue, < .8 jazzman, sinon abstraction : voir materials.toile)."""
    quotas = {0: 4, 1: 5, 2: 3, 3: 4}
    rng = random.Random(11)
    res = {k: [] for k in quotas}
    while any(len(res[k]) < quotas[k] for k in quotas):
        s = rng.random()
        t = (s * 31.7) % 1.0
        k = 0 if t < .27 else 1 if t < .62 else 2 if t < .8 else 3
        if len(res[k]) < quotas[k]:
            res[k].append(s)
    return [s for k in (0, 1, 2, 3) for s in res[k]]


def dans_blender():
    import bpy
    sys.path[:0] = [str(RACINE / "blender")]
    import materials
    dossier = Path(os.environ["VC_TOILES_TMP"])
    dossier.mkdir(parents=True, exist_ok=True)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    materials.toile(materials.N("toile"), 0.)
    mat = bpy.data.materials["toile"]
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 8
    sc.cycles.bake_type = "DIFFUSE"
    sc.render.bake.use_pass_direct = False
    sc.render.bake.use_pass_indirect = False
    sc.render.bake.use_pass_color = True
    sc.render.bake.margin = 0
    nt = mat.node_tree
    for k, s in enumerate(graines()):
        me = bpy.data.meshes.new(f"toile{k}")
        me.from_pydata([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [], [(0, 1, 2, 3)])
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", [0, 0, 1, 0, 1, 1, 0, 1])
        ca = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        ca.data.foreach_set("color", [s, ASPECT, 0., 1.] * 4)
        me.materials.append(mat)
        ob = bpy.data.objects.new(f"toile{k}", me)
        sc.collection.objects.link(ob)
        bpy.context.view_layer.update()
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        im = bpy.data.images.new(f"cuit{k}", N, N, alpha=False)
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = im
        nt.nodes.active = tn
        bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"}, margin=0)
        im.filepath_raw = str(dossier / f"case{k:02d}.png")
        im.file_format = "PNG"
        im.save()
        nt.nodes.remove(tn)
        ob.select_set(False)
        print("case", k, "graine", round(s, 4))


def assemble(dossier_tmp, sortie):
    from PIL import Image
    atlas = Image.new("RGB", (N * NB, N * NB))
    for k in range(NB * NB):
        c = Image.open(dossier_tmp / f"case{k:02d}.png").convert("RGB")
        atlas.paste(c, ((k % NB) * N, (k // NB) * N))      # le PNG de Blender est à l'endroit ; l'import FBX inverse V, donc la V d'Unreal (0 en haut) se lit directement
    sortie.mkdir(parents=True, exist_ok=True)
    atlas.save(sortie / "diff.png")
    print(sortie / "diff.png")


try:
    import bpy  # noqa: F401
    EN_BLENDER = True
except ImportError:
    EN_BLENDER = False

if EN_BLENDER:
    dans_blender()
elif __name__ == "__main__":
    sortie = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "out" / "vieux_carre" / "unreal" / "textures" / "toiles"
    tmp = sortie / "_cases"
    env = dict(os.environ, VC_TOILES_TMP=str(tmp))
    subprocess.run([BLENDER_EXE, "-b", "--factory-startup", "--python-exit-code", "1", "-P", str(Path(__file__).resolve())], env=env, check=True)
    assemble(tmp, sortie)
