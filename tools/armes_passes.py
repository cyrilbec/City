"""Planches de contrôle d'une passe sur les armes, faites à partir des GLB livrés : trois vues, deux gros plans et chaque animation en suite
d'images sous deux angles.

    python tools/armes_passes.py --glb out/armes --passe 4 [--seules arc,fouet]

Écrit out/armes/passes/p<N>/<nom>.png et, à côté, ensemble_<k>.png (toutes les armes de la passe, de trois quarts)."""
import argparse
import json
import math
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BLENDER = os.environ.get("BLENDER", "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe")
VUES = (("trois_quarts", -35, 18), ("cote", 180, 0), ("dessus", 0, 75))
IMAGES_ANIM = 6


def rendre(liste, dossier, tuiles):
    """Dans Blender : une tuile PNG par vue et par image d'animation."""
    import bpy
    from mathutils import Matrix, Vector

    for nom in liste:
        t0 = time.time()
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = bpy.context.scene
        sc.render.fps = 30
        bpy.ops.import_scene.gltf(filepath=str(Path(dossier) / f"SK_arme_{nom}.glb"))
        sq = next(o for o in bpy.data.objects if o.type == "ARMATURE")
        ob = next(o for o in bpy.data.objects if o.type == "MESH" and o.find_armature())
        for o in bpy.data.objects:
            if o.type == "MESH" and o is not ob:
                o.hide_render = True
        ad = sq.animation_data
        if ad:
            for p in ad.nla_tracks:
                p.mute = True
            ad.action = None
        for pb in sq.pose.bones:
            pb.matrix_basis.identity()
        cam = bpy.data.cameras.new("c")
        cam.type = "ORTHO"
        c = bpy.data.objects.new("c", cam)
        sc.collection.objects.link(c)
        sc.camera = c
        for n, rot, force in (("cle", (50, -25, 0), 3.0), ("appoint", (75, 40, 0), 1.5), ("contour", (-60, 0, 0), 2.0)):
            l = bpy.data.lights.new(n, "SUN")
            l.energy, l.angle = force, math.radians(25)
            o = bpy.data.objects.new(n, l)
            o.rotation_euler = [math.radians(a) for a in rot]
            sc.collection.objects.link(o)
        w = bpy.data.worlds.new("w")
        sc.world = w
        w.use_nodes = True
        fond = w.node_tree.nodes["Background"]
        fond.inputs["Color"].default_value = (.55, .57, .62, 1)
        fond.inputs["Strength"].default_value = .8
        sc.render.engine = "BLENDER_EEVEE"
        sc.eevee.taa_render_samples = 24
        sc.render.image_settings.color_mode = "RGB"

        def points():
            bpy.context.view_layer.update()
            ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
            m = ev.to_mesh()
            return [ev.matrix_world @ v.co for v in m.vertices]

        repos = points()
        tout = list(repos)
        clips = []
        if ad:
            for p in ad.nla_tracks:
                a = p.strips[0].action
                clips.append((p.name, a, p.strips[0]))
        def activer(strip_action, image):
            ad.action = strip_action
            if strip_action.slots:
                ad.action_slot = strip_action.slots[0]
            sc.frame_set(image)

        def remettre():
            if ad:
                ad.action = None
            for pb in sq.pose.bones:
                pb.matrix_basis.identity()

        for _, a, _s in clips:
            d, f = a.frame_range
            for k in range(IMAGES_ANIM):
                activer(a, round(d + (f - d) * k / (IMAGES_ANIM - 1)))
                tout += points()[::7]
            remettre()

        def cadrer(rot, pts, l, h, marge=1.08):
            qs = [rot @ q for q in pts]
            mini = Vector([min(q[i] for q in qs) for i in range(3)])
            maxi = Vector([max(q[i] for q in qs) for i in range(3)])
            cam.ortho_scale = max(maxi.x - mini.x, (maxi.z - mini.z) * l / h, .02) * marge
            sc.render.resolution_x, sc.render.resolution_y = l, h
            c.location = ((mini.x + maxi.x) / 2, mini.y - 4, (mini.z + maxi.z) / 2)
            c.rotation_euler = (math.pi / 2, 0, 0)

        def image(chemin, rot):
            sq.matrix_world = rot
            sc.render.filepath = str(chemin)
            bpy.ops.render.render(write_still=True)
            sq.matrix_world = Matrix()

        def rotation(lacet, pente):
            return Matrix.Rotation(math.radians(pente), 4, "X") @ Matrix.Rotation(math.radians(lacet), 4, "Z")

        base = sq.matrix_world.copy()
        assert (base - Matrix()).to_quaternion().angle < 4
        for vue, lacet, pente in VUES:
            rot = rotation(lacet, pente)
            cadrer(rot, repos, 640, 360)
            image(Path(tuiles) / f"{nom}__vue_{vue}.png", rot)
        # gros plans : autour de la main (origine) et autour de la bouche ou de la tête
        longueur = max(max(p[i] for p in repos) - min(p[i] for p in repos) for i in range(3))
        bout = sq.data.bones["bouche"].head_local if "bouche" in sq.data.bones else Vector((longueur / 2, 0, 0))
        bout = sq.matrix_world @ bout
        for vue, centre in (("main", Vector((0, 0, 0))), ("bout", bout)):
            rot = rotation(-30 if vue == "main" else 145, 14)
            r = max(.07, longueur * .17)
            pres = [p for p in repos if (p - centre).length < r] or repos
            cadrer(rot, pres, 640, 360, 1.02)
            image(Path(tuiles) / f"{nom}__vue_zz_{vue}.png", rot)
        for clip, a, _s in clips:
            d, f = a.frame_range
            for angle, lacet, pente in (("a", -35, 20), ("b", 0, 70)):
                rot = rotation(lacet, pente)
                for k in range(IMAGES_ANIM):
                    remettre()
                    activer(a, round(d + (f - d) * k / (IMAGES_ANIM - 1)))
                    cadrer(rot, tout, 320, 220)
                    image(Path(tuiles) / f"{nom}__anim_{clip}__{angle}{k}.png", rot)
            remettre()
        print("RENDU", nom, round(time.time() - t0, 1), "s", flush=True)


def composer(liste, tuiles, sortie):
    from PIL import Image, ImageDraw

    sortie.mkdir(parents=True, exist_ok=True)
    vignettes = []
    for nom in liste:
        vues = sorted(tuiles.glob(f"{nom}__vue_*.png"))
        if not vues:
            continue
        clips = sorted({f.name.split("__")[1][5:] for f in tuiles.glob(f"{nom}__anim_*.png")})
        h = 2 * 360 + len(clips) * (2 * 220 + 20) + 24
        page = Image.new("RGB", (1920, h), (40, 40, 40))
        d = ImageDraw.Draw(page)
        d.text((6, 6), nom, fill=(255, 255, 255))
        for i, f in enumerate(vues):
            page.paste(Image.open(f), ((i % 3) * 640, 24 + (i // 3) * 360))
        y = 24 + 720
        for clip in clips:
            d.text((6, y + 4), f"{nom} : {clip} (haut : trois quarts, bas : dessus ; de gauche à droite dans le temps)", fill=(255, 255, 255))
            y += 20
            for j, angle in enumerate("ab"):
                for k in range(IMAGES_ANIM):
                    page.paste(Image.open(tuiles / f"{nom}__anim_{clip}__{angle}{k}.png"), (k * 320, y + j * 220))
            y += 440
        page.save(sortie / f"{nom}.png")
        vignettes.append((nom, Image.open(vues[[v.name for v in vues].index(f"{nom}__vue_trois_quarts.png")]).resize((384, 216))))
    for k in range(0, len(vignettes), 30):
        lot = vignettes[k:k + 30]
        page = Image.new("RGB", (5 * 384, math.ceil(len(lot) / 5) * 216), (40, 40, 40))
        d = ImageDraw.Draw(page)
        for i, (nom, im) in enumerate(lot):
            page.paste(im, ((i % 5) * 384, (i // 5) * 216))
            d.text(((i % 5) * 384 + 5, (i // 5) * 216 + 4), nom, fill=(0, 0, 0))
        page.save(sortie / f"ensemble_{k // 30 + 1}.png")


def main():
    if "--dans-blender" in sys.argv:
        a = json.loads(sys.argv[-1])
        rendre(a["liste"], a["glb"], a["tuiles"])
        return
    ap = argparse.ArgumentParser()
    ap.add_argument("--glb", default="out/armes")
    ap.add_argument("--passe", type=int, required=True)
    ap.add_argument("--seules", default="")
    o = ap.parse_args()
    dossier = ROOT / o.glb
    liste = [n for n in o.seules.split(",") if n] or sorted(f.stem[len("SK_arme_"):] for f in dossier.glob("SK_arme_*.glb") if "_g" not in f.stem.split("SK_arme_")[1][-5:])
    with tempfile.TemporaryDirectory() as tmp:
        r = subprocess.run([BLENDER, "-b", "--factory-startup", "--python-exit-code", "1", "-P", __file__, "--", "--dans-blender",
                            json.dumps({"liste": liste, "glb": str(dossier), "tuiles": tmp})], capture_output=True, text=True, errors="replace")
        if r.returncode:
            print(r.stdout[-3000:], r.stderr[-2000:])
        composer(liste, Path(tmp), ROOT / "out" / "armes" / "passes" / f"p{o.passe}")
    print(len(liste), "armes,", "passe", o.passe)


if __name__ == "__main__":
    main()
