"""Rendus Cycles de l'interieur du Napoleon, depuis des points de vue proches des trois photos d'interieur.

Usage (depuis la racine du projet) :
  blender -b --factory-startup -P references/napoleon_house/modele/rendu_salles.py -- [--vues 01,02] [--samples 128] [--scale 100] [--cpu] [--sans-halo] [--figurants] [--ville]
Images dans modele/rendus/<vue>.png (--ville : modele raccorde a la facade de la ville, v3, images <vue>_ville.png ; les vues `v*` sont celles de ce modele). Le modele est construit en memoire par build_salles.construire() (rien n'est sauvegarde).
"""
import bpy
import math
import os
import sys
import time

from mathutils import Vector

ICI = os.path.dirname(os.path.abspath(__file__))
if ICI not in sys.path:
    sys.path.insert(0, ICI)

import build_salles as BS                                # noqa: E402

SORTIE = os.path.join(ICI, "rendus")

# oeil, cible, focale (mm, capteur 36), resolution, photo imitee. Les rendus sont relatifs a l'unite de la photo (3:4 ou 4:3).
VUES = [
    dict(nom="01_bar", oeil=(4.5, 9.0, 1.25), cible=(1.0, 13.4, 2.1), focale=15.0, res=(1400, 1050),
         photo="Napoleon_House_Bar,_New_Orleans,_April_2022.jpg"),
    dict(nom="02_arc", oeil=(4.35, 5.4, 1.30), cible=(3.2, 11.5, 2.3), focale=17.0, res=(1050, 1400),
         photo="New_Orleans_early_June_2023_-_Inside_Napoleon_House.jpg"),
    dict(nom="03_salle", oeil=(2.6, 8.7, 1.30), cible=(3.5, 15.0, 1.95), focale=15.5, res=(1400, 1050),
         photo="New_Orleans_early_June_2023_-_The_Napoleon_House.jpg"),
    # vues de controle de la geometrie
    dict(nom="x1_enfilade", oeil=(3.4, 0.3, 1.6), cible=(3.4, 15.0, 1.8), focale=16.0, res=(1400, 1050), photo=None),
    dict(nom="x2_arriere_bar", oeil=(3.2, 11.6, 1.6), cible=(0.3, 11.6, 2.2), focale=22.0, res=(1400, 1050), photo=None),
    dict(nom="x3_rue", oeil=(0.6, 3.0, 1.5), cible=(6.8, 4.0, 1.8), focale=18.0, res=(1400, 1050), photo=None),
    dict(nom="x4_fond", oeil=(3.4, 9.0, 1.5), cible=(3.4, 16.5, 1.8), focale=20.0, res=(1400, 1050), photo=None),
    dict(nom="x5_arriere_salle", oeil=(3.4, 16.2, 1.5), cible=(3.4, 20.8, 1.8), focale=16.0, res=(1400, 1050), photo=None),
    dict(nom="x7_lanterne", oeil=(2.5, 1.2, 2.45), cible=(3.4, 2.4, 2.85), focale=45.0, res=(1050, 1400), photo=None),
    dict(nom="x8_volets", oeil=(10.5, 4.6, 1.9), cible=(7.35, 3.7, 1.9), focale=22.0, res=(1400, 1050), photo=None),
    dict(nom="x6_pilier", oeil=(4.0, 5.2, 1.5), cible=(5.8, 7.0, 1.6), focale=22.0, res=(1050, 1400), photo=None),
]

# v3 (--ville) : vues du modele raccorde a la facade ; z du modele ecrase (kz 0,89), le plafond est a 4,1 m
VUES_VILLE = [
    dict(nom="v1_bar", oeil=(4.5, 9.4, 1.2), cible=(1.0, 13.4, 1.9), focale=15.0, res=(1400, 1050), photo="Napoleon_House_Bar,_New_Orleans,_April_2022.jpg"),
    dict(nom="v2_arc", oeil=(4.35, 5.7, 1.2), cible=(3.2, 11.5, 2.1), focale=17.0, res=(1050, 1400), photo="New_Orleans_early_June_2023_-_Inside_Napoleon_House.jpg"),
    dict(nom="v3_salle", oeil=(2.6, 9.0, 1.2), cible=(3.5, 15.0, 1.8), focale=15.5, res=(1400, 1050), photo="New_Orleans_early_June_2023_-_The_Napoleon_House.jpg"),
    dict(nom="v4_enfilade", oeil=(6.1, 0.3, 1.55), cible=(3.4, 15.0, 1.6), focale=16.0, res=(1400, 1050), photo=None),
    dict(nom="v5_entree", oeil=(6.15, -2.0, 1.6), cible=(5.0, 4.0, 1.6), focale=20.0, res=(1400, 1050), photo=None),
    dict(nom="v6_arriere", oeil=(3.4, 14.8, 1.5), cible=(1.2, 18.6, 1.6), focale=18.0, res=(1400, 1050), photo=None),
    dict(nom="v7_rue", oeil=(0.6, 5.0, 1.45), cible=(6.9, 6.4, 1.7), focale=17.0, res=(1400, 1050), photo=None),
    dict(nom="v8_dehors", oeil=(8.8, 3.0, 1.55), cible=(6.6, 3.6, 1.6), focale=16.0, res=(1400, 1050), photo=None),
]

REGLAGES = {"exposition": 0.9, "look": "AgX - Medium High Contrast"}


def lire_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    a = {"vues": None, "samples": 128, "scale": 100, "cpu": False, "expo": None, "sans_halo": False, "figurants": False, "look": None, "ville": False}
    i = 0
    while i < len(argv):
        k = argv[i]
        if k == "--vues":
            a["vues"] = argv[i + 1].split(",")
            i += 1
        elif k in ("--samples", "--scale"):
            a[k[2:]] = int(argv[i + 1])
            i += 1
        elif k == "--expo":
            a["expo"] = float(argv[i + 1])
            i += 1
        elif k == "--look":
            a["look"] = argv[i + 1]
            i += 1
        elif k == "--figurants":
            a["figurants"] = True
        elif k == "--ville":
            a["ville"] = True
        elif k == "--sans-halo":
            a["sans_halo"] = True
        elif k == "--cpu":
            a["cpu"] = True
        i += 1
    return a


def regler_cycles(sc, args):
    sc.render.engine = "CYCLES"
    cy = sc.cycles
    if not args["cpu"]:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        choisi = None
        for typ in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):
            try:
                prefs.compute_device_type = typ
                prefs.get_devices()
                if any(d.type == typ for d in prefs.devices):
                    choisi = typ
                    break
            except TypeError:
                continue
        for d in prefs.devices:
            d.use = d.type == choisi
        cy.device = "GPU"
        print("[rendu] peripheriques :", [(d.name, d.type) for d in prefs.devices if d.use])
    cy.samples = args["samples"]
    cy.use_adaptive_sampling = True
    cy.use_denoising = True
    try:
        cy.denoiser = "OPENIMAGEDENOISE"
    except TypeError:
        pass
    cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces = 10, 5, 4
    cy.transmission_bounces, cy.transparent_max_bounces = 8, 24
    cy.sample_clamp_indirect = 6.0
    cy.caustics_reflective = cy.caustics_refractive = False
    cy.blur_glossy = 1.0
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = "PNG"
    for vt in ("AgX", "Filmic", "Standard"):
        try:
            sc.view_settings.view_transform = vt
            break
        except TypeError:
            continue
    sc.view_settings.exposure = args["expo"] if args["expo"] is not None else REGLAGES["exposition"]
    try:
        sc.view_settings.look = args["look"] or REGLAGES["look"]
    except TypeError:
        pass


def halo(chemin, seuil=0.86, force=0.4, rayon=14):
    """Halo doux autour des sources (lanternes, vitrages) : eblouissement de l'objectif des photos. Compose dans l'espace de
    l'image (comme blender/optique.py du projet) ; ne change rien a la scene."""
    import numpy as np
    import textures_salles as T
    im = bpy.data.images.load(chemin)
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)
    lum = a[..., :3].max(axis=2, keepdims=True)
    clair = np.clip(a[..., :3] * np.clip((lum - seuil) / (1 - seuil), 0, 1), 0, 1)
    g = T.flou(clair, rayon, 3)
    a[..., :3] = np.clip(a[..., :3] + force * g, 0, 1)
    im.pixels.foreach_set(a.ravel())
    im.filepath_raw = chemin
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


def viser(ob, cible):
    ob.rotation_euler = (Vector(cible) - ob.location).to_track_quat("-Z", "Y").to_euler()


def rendre(sc, v, args):
    cam_d = bpy.data.cameras.new("NAP_cam_" + v["nom"])
    cam_d.lens = v["focale"]
    cam_d.sensor_width = 36
    cam_d.sensor_fit = "HORIZONTAL" if v["res"][0] >= v["res"][1] else "VERTICAL"
    cam_d.clip_start, cam_d.clip_end = 0.05, 200
    cam = bpy.data.objects.new(cam_d.name, cam_d)
    sc.collection.objects.link(cam)
    cam.location = v["oeil"]
    viser(cam, v["cible"])
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = v["res"]
    sc.render.resolution_percentage = args["scale"]
    sc.render.filepath = os.path.join(SORTIE, v["nom"] + ("_ville" if args["ville"] else "") + ("_figurants" if args["figurants"] else "") + ".png")
    t = time.time()
    bpy.ops.render.render(write_still=True)
    if not args["sans_halo"]:
        halo(sc.render.filepath)
    print(f"[rendu] {sc.render.filepath} en {time.time() - t:.1f} s (photo : {v['photo']})")


def main():
    args = lire_args()
    os.makedirs(SORTIE, exist_ok=True)
    sc = bpy.context.scene
    BS.EVITER = [v["oeil"][:2] for v in VUES]
    BS.construire(args["figurants"], args["ville"])
    regler_cycles(sc, args)
    for v in (VUES_VILLE if args["ville"] else VUES):
        if args["vues"] is None or any(v["nom"].startswith(n) for n in args["vues"]):
            rendre(sc, v, args)


main()
