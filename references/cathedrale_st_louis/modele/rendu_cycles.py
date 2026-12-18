"""Rendus Cycles de validation de l'interieur (comparaison avec les photos de reference).

Usage (depuis e:\\Cities\\CityGame) :
  blender -b references/cathedrale_st_louis/modele/phase1_coque.blend -P references/cathedrale_st_louis/modele/rendu_cycles.py \
          -- [--vues 01,03] [--samples 256] [--scale 100] [--cpu]
Images dans modele/verif_cycles/<vue>.png. Ne modifie pas le .blend (aucune sauvegarde).

Eclairage, ajoute ici seulement (objets prefixes RENDU_, collection RENDU_ECLAIRAGE, jamais dans la coque) :
  - jour : ciel (fond du monde) et soleil, qui entrent par les fenetres hautes, les vitraux et les vitraux bleus ;
  - une lampe ponctuelle par lustre (instances 'lustres' et 'lustre_cristal' du JSON), teinte bougie ;
  - plafonniers des bas-cotes (sous les galeries), projecteurs du retable et de la chaire, visibles sur les photos.
Chaque point de vue reprend le cadrage d'une photo de reference (champ 'photo').
"""
import bpy
import json
import math
import os
import sys

from mathutils import Vector

ICI = os.path.dirname(os.path.abspath(__file__))
if ICI not in sys.path:
    sys.path.insert(0, ICI)
SORTIE = os.path.join(ICI, "verif_cycles")
JSON_PLAN = os.path.join(ICI, "..", "plan_modelisation.json")

# Points de vue : position de l'oeil, point vise, focale (capteur 36 mm), resolution, photo imitee
VUES = [
    dict(nom="01_nef_vers_sanctuaire", oeil=(0.0, 2.5, 1.6), cible=(0.0, 60.0, 6.5), focale=22, res=(1600, 1200),
         photo="New_Orleans_St_Louis_Cathedral_central_view.jpg"),
    dict(nom="02_galeries_vers_sanctuaire", oeil=(0.0, 3.0, 1.6), cible=(0.0, 40.0, 15.0), focale=14, res=(1600, 1071),
         photo="St._Louis_Cathedral,_New_Orleans_Sanctuary_and_Galleries.jpg"),
    dict(nom="03_vers_orgue", oeil=(0.3, 30.0, 1.7), cible=(0.0, 0.0, 11.0), focale=17, res=(1600, 1200),
         photo="Saint_Louis_Cathedral,_New_Orleans,_November_2025_-_15.jpg"),
    dict(nom="04_bas_cote_droit", oeil=(4.6, 12.0, 1.5), cible=(11.0, 30.0, 2.6), focale=20, res=(1600, 1200),
         photo="StLouisCath9Jul07AngelShellBowl.jpg"),
    dict(nom="05_chaire", oeil=(0.6, 48.9, 1.5), cible=(5.7, 53.4, 2.7), focale=26, res=(1200, 1600),
         photo="Saint_Louis_Cathedral,_New_Orleans,_November_2025_-_13.jpg"),
    dict(nom="06_retable", oeil=(0.0, 47.5, 1.7), cible=(0.0, 61.0, 5.6), focale=28, res=(1600, 1200),
         photo="Saint_Louis_Cathedral,_New_Orleans,_November_2025_-_14.jpg"),
    dict(nom="08_tribune_orgue", oeil=(0.0, 24.0, 7.5), cible=(0.0, 2.0, 11.0), focale=32, res=(1600, 1067),
         photo="St._Louis_Cathedral_Organ.jpg"),
    dict(nom="07_voute", oeil=(0.0, 16.0, 1.6), cible=(0.0, 40.0, 21.0), focale=15, res=(1200, 1600),
         photo="Cathedral_in_New_Orleans_-_Interior_2011.jpg"),
    # gros plans des statues (verification des formes ; --vues gp)
    dict(nom="gp_ange", oeil=(-0.75, 5.0, 1.75), cible=(-1.55, 6.7, 1.5), focale=35, res=(1200, 1600),
         photo="Angel_atatue-Saint_Louis_Cathedral,_New_Orleans.jpg"),
    dict(nom="gp_ange_profil", oeil=(0.5, 6.0, 1.7), cible=(-1.55, 6.7, 1.5), focale=35, res=(1200, 1600),
         photo="StLouisCath9Jul07AngelShellBowl.jpg"),
    dict(nom="gp_jeanne", oeil=(-2.3, 27.5, 5.3), cible=(-5.6, 29.0, 5.25), focale=30, res=(1200, 1600),
         photo="StLouisCath9Jul07JoanA.jpg"),
    dict(nom="gp_joseph", oeil=(8.6, 46.2, 2.6), cible=(11.6, 48.5, 2.4), focale=40, res=(1200, 1600),
         photo="Saint_Louis_Cathedral,_New_Orleans,_November_2025_-_13.jpg"),
    dict(nom="gp_vierge", oeil=(-6.3, 9.0, 2.0), cible=(-9.6, 11.0, 2.0), focale=35, res=(1200, 1600),
         photo="Saint_Louis_Cathedral,_New_Orleans,_November_2025_-_17.jpg"),
    dict(nom="gp_visage_jeanne", oeil=(-4.55, 28.55, 6.1), cible=(-5.55, 28.85, 5.95), focale=50, res=(1200, 1200),
         photo="StLouisCath9Jul07JoanA.jpg"),
    dict(nom="gp_visage_vierge", oeil=(-8.75, 10.75, 2.95), cible=(-9.6, 11.0, 2.85), focale=50, res=(1200, 1200),
         photo="Saint_Louis_Cathedral,_New_Orleans,_November_2025_-_17.jpg"),
    dict(nom="gp_attique", oeil=(0.0, 53.0, 8.4), cible=(0.0, 60.5, 10.1), focale=24, res=(1600, 1000),
         photo="Saint_Louis_Cathedral,_New_Orleans,_November_2025_-_14.jpg"),
    dict(nom="gp_therese", oeil=(8.4, 8.6, 1.9), cible=(12.1, 11.75, 2.1), focale=26, res=(1600, 1200),
         photo="Shrine_to_Our_Lady,_New_Orleans.jpg"),
    dict(nom="gp_tableau_bvm", oeil=(-7.6, 9.25, 3.0), cible=(-12.1, 9.25, 3.6), focale=40, res=(1200, 1600),
         photo="Saint_Louis_Cathedral,_New_Orleans,_November_2025_-_17.jpg"),
    dict(nom="gp_retable", oeil=(0.0, 54.5, 3.5), cible=(-2.4, 60.0, 3.6), focale=45, res=(1600, 1200),
         photo="Saint_Louis_Cathedral,_New_Orleans,_November_2025_-_14.jpg"),
]

from eclairage import LUMIERE, lampes, lampe, viser          # reglages et lampes partages avec la ville (interieur.py)


def lire_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    a = {"vues": None, "samples": 256, "scale": 100, "cpu": False}
    i = 0
    while i < len(argv):
        k = argv[i]
        if k == "--vues":
            a["vues"] = argv[i + 1].split(",")
            i += 1
        elif k in ("--samples", "--scale"):
            a[k[2:]] = int(argv[i + 1])
            i += 1
        elif k == "--cpu":
            a["cpu"] = True
        i += 1
    return a


def regler_cycles(sc, args):
    try:
        sc.render.engine = "CYCLES"
    except TypeError as err:
        print("[cycles] moteur :", err)
        raise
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
        print("[cycles] peripheriques :", [(d.name, d.type) for d in prefs.devices if d.use])
    cy.samples = args["samples"]
    cy.use_adaptive_sampling = True
    cy.use_denoising = True
    try:
        cy.denoiser = "OPENIMAGEDENOISE"
    except TypeError:
        pass
    cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces = 10, 5, 4
    cy.transmission_bounces, cy.transparent_max_bounces = 8, 24
    cy.sample_clamp_indirect = 8.0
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
    sc.view_settings.exposure = LUMIERE["exposition"]
    try:
        sc.view_settings.look = LUMIERE["aspect"]
    except TypeError as err:
        print("[cycles] aspect refuse :", err)
    print("[cycles] aspect :", sc.view_settings.view_transform, "/", sc.view_settings.look)


def collection_eclairage(sc):
    col = bpy.data.collections.get("RENDU_ECLAIRAGE") or bpy.data.collections.new("RENDU_ECLAIRAGE")
    if col.name not in sc.collection.children:
        sc.collection.children.link(col)
    return col


def eclairer(sc):
    with open(JSON_PLAN, encoding="utf-8") as f:
        plan = json.load(f)
    el = {e["id"]: e for e in plan["elements"]}
    L = LUMIERE
    col = collection_eclairage(sc)
    # Monde : ciel uniforme (vu par les fenetres)
    w = bpy.data.worlds.get("RENDU_ciel") or bpy.data.worlds.new("RENDU_ciel")
    w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = (*L["ciel_rgb"], 1.0)
    bg.inputs[1].default_value = L["ciel_force"]
    sc.world = w
    # Soleil
    el_, az = math.radians(L["soleil_elevation_deg"]), math.radians(L["soleil_azimut_deg"])
    vers_soleil = Vector((math.cos(el_) * math.sin(az), math.cos(el_) * math.cos(az), math.sin(el_)))
    so = lampe(col, "RENDU_soleil", "SUN", (0, 30, 40), L["soleil_force"], L["soleil_rgb"])
    so.data.angle = math.radians(0.6)
    so.rotation_euler = (-vers_soleil).to_track_quat("-Z", "Y").to_euler()
    lampes(col, plan)


def rendre(sc, v, args):
    cam_d = bpy.data.cameras.new("RENDU_cam_" + v["nom"])
    cam_d.lens = v["focale"]
    cam_d.sensor_width = 36
    cam_d.sensor_fit = "HORIZONTAL" if v["res"][0] >= v["res"][1] else "VERTICAL"
    cam_d.clip_start, cam_d.clip_end = 0.05, 500
    cam = bpy.data.objects.new(cam_d.name, cam_d)
    sc.collection.objects.link(cam)
    cam.location = v["oeil"]
    viser(cam, v["cible"])
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = v["res"]
    sc.render.resolution_percentage = args["scale"]
    sc.render.filepath = os.path.join(SORTIE, v["nom"] + ".png")
    bpy.ops.render.render(write_still=True)
    print("[cycles]", sc.render.filepath, "(photo :", v["photo"] + ")")


def main():
    args = lire_args()
    os.makedirs(SORTIE, exist_ok=True)
    sc = bpy.context.scene
    regler_cycles(sc, args)
    eclairer(sc)
    for v in VUES:
        if args["vues"] is None or any(v["nom"].startswith(n) for n in args["vues"]):
            rendre(sc, v, args)


main()
