"""Intérieur du Napoléon (salle de bar de l'angle Chartres / St. Louis) dans Unreal : matériaux, maillages, acteurs, lumières, volume de post-traitement.

Étape `interieur_nap` de importer.py (jouée après `interieur`, rejouable) ; seule :
    VC_ETAPES=interieur_nap  ou  UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=unreal/scripts/interieur_nap.py -nullrhi -unattended
Entrée : out/vieux_carre/unreal_interieur_napoleon/ (blender/export_unreal.py ... --interieur-napoleon-seul : cinq FBX réunis, lampes, images, matériaux).
Sous-étapes VC_NAP=materiaux,meshes,placer (défaut : les trois) ; VC_FORCE=1 réimporte les maillages et refait les textures ; VC_NAP_FORCE=napoleon_decor,...
réimporte seulement ces maillages. Un maillage dont le FBX a changé (empreinte du fichier, étiquette `vc_empreinte` de l'asset) est réimporté seul ; avant le
21/12, seuls les maillages absents l'étaient (les vantaux et le grillage retirés de la structure restaient dans Unreal).
Réglages : VC_NAPOLEON (dossier d'export), VC_LUM_NAP (candelas par watt de Blender, divisés par 4 pi^2), VC_EXPO_NAP (exposition du bar), VC_TEMP_NAP (balance des blancs).

Ce que ça fait (calqué sur interieur.py, l'intérieur de la cathédrale, dont il reprend les fonctions d'import) :
  - matériaux `MI_Nap_<matériau>` (dossier /Game/Ville/Materiaux) : M_Surface (matières calculées sans photo : couleur, rugosité, métal d'après le manifeste ;
    enduit écaillé, carreaux, planches, solives : images cuites par references/napoleon_house/modele/cuire_textures.py ; griffonnages et cadres : images écrites
    par l'export), M_Emissif (ampoules, cour), M_Cierge (flammes), M_Vitrine (verres, grillage) ;
  - maillages `/Game/Ville/InterieurNapoleon/Meshes/SM_napoleon_<groupe>` (structure, tables : collision complexe ; chaises, décor, lustres : aucune), Nanite ;
  - niveau : un acteur par groupe (dossier `NapInterieur`, hors HLOD ; ce nom ne commence pas par `Interieur` : `interieur.py` retire les acteurs de ce dossier-là),
    les lampes du plan (dossier `NapInterieur/Lumieres`), un volume de post-traitement `PP_InterieurNap` borné sur le bar (exposition manuelle plus haute que dehors,
    balance des blancs plus chaude ; son nom commence par `PP_Interieur` : ciel.bascule n'y touche pas).
"""
import hashlib
import json
import math
import os
import sys
import time
from pathlib import Path

import unreal

T0 = time.time()
ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
RACINE = PROJET.parent.parent
sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
import interieur as INT                     # fonctions communes : options d'import FBX, protection du réimport en place, réglages Nanite, acteurs

EXPORT = Path(ENV.get("VC_NAPOLEON") or RACINE / "out" / "vieux_carre" / "unreal_interieur_napoleon")
SOUS = [e for e in (ENV.get("VC_NAP") or "materiaux,meshes,placer").split(",") if e]
FORCE = ENV.get("VC_FORCE") == "1"
MESHES_FORCE = {m for m in (ENV.get("VC_NAP_FORCE") or "").split(",") if m}
JEU = "/Game/Ville"
DOSSIER = f"{JEU}/InterieurNapoleon"
MAT = f"{JEU}/Materiaux"
TEXD = f"{DOSSIER}/Textures"
TEXTURES = RACINE / "references" / "napoleon_house" / "modele" / "textures"      # images cuites (cuire_textures.py), absentes : matières sans photo
LUM_NAP = float(ENV.get("VC_LUM_NAP") or 30.0)
EXPO_NAP = float(ENV.get("VC_EXPO_NAP") or 8.0)         # dehors : 10,6 ; 8 : bar chaud et sombre comme la photo (12 : tout brûlé, 10 : encore trop clair ; mesuré avec VC_VARIANTES de jeu_napoleon_int.py)
TEMP_NAP = float(ENV.get("VC_TEMP_NAP") or 4600)
DOSSIER_NIVEAU = "NapInterieur"
ETIQUETTE = "LumiereNapInterieur"

AT = unreal.AssetToolsHelpers.get_asset_tools()
EAL = unreal.EditorAssetLibrary
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def log(*a):
    print(f"[interieur_nap {time.time() - T0:6.1f}s]", *a, flush=True)
    unreal.log("[interieur_nap] " + " ".join(str(x) for x in a))


# ------------------------------------------------------------------ matériaux
BAIS = {          # matériaux dont le manifeste ne dit pas assez : (genre, paramètres)
    "M_ampoule": ("emissif", dict(Couleur=(0.05, 0.03, 0.01), EmCouleur=(1.0, 0.6, 0.22), EmJour=6.0, EmNuit=6.0, Rugosite=0.3)),
    "M_flamme": ("cierge", dict(Couleur=(1.0, 0.5, 0.15), EmCouleur=(1.0, 0.5, 0.15), EmJour=8.0, EmNuit=8.0, Rugosite=0.3)),
    "M_cour": ("emissif", dict(Couleur=(0.3, 0.35, 0.25), EmCouleur=(0.85, 0.95, 0.70), EmJour=3.0, EmNuit=0.2, Rugosite=0.6)),
    "M_verre_vitrage": ("vitrine", dict(Couleur=(0.05, 0.055, 0.05), Opacite=1.0, OpaciteMin=0.05, Rugosite=0.03)),
    "M_verre_lanterne": ("vitrine", dict(Couleur=(0.55, 0.40, 0.16), Opacite=0.3, OpaciteMin=0.22, Rugosite=0.25)),
    "M_grille": ("vitrine", dict(Couleur=(0.02, 0.02, 0.02), Opacite=0.0, OpaciteMin=0.3, Rugosite=0.45)),         # grillage losange de Blender : voile sombre (pas de masque de transparence dans M_Vitrine)
    "M_verre_bouteille": ("surface", dict(Couleur=(1, 1, 1), UseCol=1.0, Rugosite=0.06, Metal=0.0)),            # teinte du verre dans la couleur de sommet (couleur de l'objet de Blender)
    "M_etiquette": ("surface", dict(Couleur=(1, 1, 1), UseCol=1.0, Rugosite=0.5)),
    "M_bouchon": ("surface", dict(Couleur=(1, 1, 1), UseCol=1.0, Rugosite=0.35, Metal=0.4)),
    "M_cadre": ("surface", dict(Couleur=(1, 1, 1), UseCol=1.0, Rugosite=0.38, Variation=0.35, EchelleVariation=60.0)),
    "M_cadre_dore": ("surface", dict(Couleur=(0.72, 0.48, 0.14), Rugosite=0.35, Metal=0.9, Variation=0.1, EchelleVariation=40.0)),
    "M_defaut_interieur": ("surface", dict(Couleur=(0.6, 0.58, 0.52), Rugosite=0.7)),
}
PHOTOS = {        # matériaux à image cuite : (fichiers, paramètres) ; une répétition = UV_NAP de export_unreal.py (m)
    "M_enduit": (dict(C="enduit_C.png"), dict(Rugosite=0.93, TintMode=0.0, Couleur=(1, 1, 1), Echelle=1.0)),
    "M_carreaux": (dict(C="carreaux_C.png", R="carreaux_R.png", N="carreaux_N.png"), dict(Rugosite=0.5, TintMode=0.0, Couleur=(1, 1, 1), Echelle=1.0)),
    "M_planches": (dict(C="planches_C.png"), dict(Rugosite=0.62, TintMode=0.0, Couleur=(1, 1, 1), Echelle=1.0)),
    "M_solive": (dict(C="solive_C.png"), dict(Rugosite=0.7, TintMode=1.0, Echelle=1.0)),
}
VARIATION = {"M_acajou": 0.12, "M_bois_sombre": 0.15, "M_bois_table": 0.15, "M_bois_cintre": 0.12, "M_comptoir_sombre": 0.1, "M_platre_blanc": 0.06,
             "M_plante": 0.3, "M_volet": 0.2}


def court(nom):
    return nom[4:] if nom.startswith("NAP_") else nom


def etape_materiaux(man):
    gm, mu = INT._outils()
    EAL.make_directory(MAT)
    EAL.make_directory(TEXD)
    del gm.ECHECS[:]
    maitres = {k: unreal.load_asset(f"{MAT}/{k}") for k in ("M_Surface", "M_Emissif", "M_Vitrine", "M_Cierge")}
    if not all(maitres.values()):
        raise RuntimeError("maîtres de matériaux absents (M_Surface, M_Emissif, M_Vitrine, M_Cierge) : lancer d'abord les étapes `materiaux` et `interieur` de importer.py")
    corr, nb = {}, 0
    for nom, d in man["materiaux"].items():
        k = court(nom)
        tex = {}
        nom_mi = "MI_Nap_" + k
        if k in PHOTOS and all((TEXTURES / f).exists() for f in PHOTOS[k][0].values()):
            fich, p = PHOTOS[k]
            maitre = "M_Surface"
            params = {**mu.DEFAUT_SURFACE, "UseTex": 1.0, **p}
            if k == "M_solive":
                params["Couleur"] = tuple(d["approx_color"][:3])
            tex["TexC"] = mu.importe(TEXTURES / fich["C"], TEXD, f"T_Nap_{k}_C", FORCE, **mu.REGL_COULEUR)
            if "R" in fich:
                tex["TexR"] = mu.importe(TEXTURES / fich["R"], TEXD, f"T_Nap_{k}_R", FORCE, **mu.REGL_MASQUE)
            if "N" in fich:
                tex["TexN"] = mu.importe(TEXTURES / fich["N"], TEXD, f"T_Nap_{k}_N", FORCE, **mu.REGL_NORMALE)
            if k == "M_enduit" and (INT.ASSETS_TEX / "damaged_plaster" / "diff.jpg").exists():       # V8 : l'enduit cuit se répète tous les UV_NAP ; de grandes plaques d'enduit abîmé (3,4 m, autre période) cassent le motif
                tex["TexC3"] = mu.importe(INT.ASSETS_TEX / "damaged_plaster" / "diff.jpg", TEXD, "T_Nap_damaged_plaster_C", FORCE, **mu.REGL_COULEUR)
                params.update(Echelle3=1.0 / 3.4, Macro3=0.6)
        elif k in BAIS:
            genre, p = BAIS[k]
            maitre = {"surface": "M_Surface", "emissif": "M_Emissif", "cierge": "M_Cierge", "vitrine": "M_Vitrine"}[genre]
            base = {"surface": mu.DEFAUT_SURFACE, "emissif": mu.DEFAUT_EMISSIF, "cierge": mu.DEFAUT_EMISSIF, "vitrine": mu.DEFAUT_VITRINE}[genre]
            params = {**base, **p}
        else:
            img = next((i for i in d.get("images", []) if i["role"] in ("BaseColor", "?") and (EXPORT / "textures" / (i["image"] + ".png")).exists()), None)
            if img:                                           # images écrites par l'export : cadres, griffonnages (UV du maillage ou projection boîte de l'export)
                maitre = "M_Surface"
                params = {**mu.DEFAUT_SURFACE, "UseTex": 1.0, "TintMode": 0.0, "Couleur": (1, 1, 1), "Echelle": 1.0, "Rugosite": d.get("approx_roughness", 0.6)}
                tex["TexC"] = mu.importe(EXPORT / "textures" / (img["image"] + ".png"), TEXD, "T_Nap_" + img["image"], FORCE, **mu.REGL_COULEUR)
            elif "emission" in d.get("indices", []) or d.get("approx_roughness") is None:
                log("matériau sans réglage (gris par défaut) :", nom)
                maitre, params = "M_Surface", {**mu.DEFAUT_SURFACE, "Couleur": tuple(d["approx_color"][:3]), "Rugosite": 0.6}
            else:                                             # matière sans photo : couleur, rugosité, métal moyens du matériau de Blender
                maitre = "M_Surface"
                params = {**mu.DEFAUT_SURFACE, "Couleur": tuple(d["approx_color"][:3]), "Rugosite": d["approx_roughness"], "Metal": d["approx_metallic"],
                          "Variation": VARIATION.get(k, 0.0), "EchelleVariation": 8.0}
        chemin = mu.instance(nom_mi, maitres[maitre], params, tex)
        corr[nom] = {"asset": chemin + "." + nom_mi, "slot": d["slot"], "maitre": maitre}
        nb += 1
    (PROJET / "Data").mkdir(exist_ok=True)
    (PROJET / "Data" / "correspondance_interieur_napoleon.json").write_text(json.dumps(corr, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    for e in gm.ECHECS:
        log("ATTENTION :", e)
    log("matériaux du Napoléon :", nb, "instances")


# ------------------------------------------------------------------ maillages
def etape_meshes(man):
    corr = INT.lit_json(PROJET / "Data" / "correspondance_interieur_napoleon.json")
    par_slot = {}
    for nom, f in corr.items():
        par_slot[f["slot"]] = f["asset"]
        par_slot[INT.norm(f["slot"])] = f["asset"]
    EAL.make_directory(f"{DOSSIER}/Meshes")
    for nom, info in man["meshes"].items():
        chemin = f"{DOSSIER}/Meshes/SM_{info['safe']}"
        fp = hashlib.blake2b((EXPORT / info["fbx"]).read_bytes(), digest_size=12).hexdigest()
        change = EAL.does_asset_exist(chemin) and EAL.get_metadata_tag(unreal.load_asset(chemin), "vc_empreinte") != fp
        if change:
            log("  FBX changé :", nom)
        if FORCE or change or nom in MESHES_FORCE or not EAL.does_asset_exist(chemin):
            if nom in MESHES_FORCE and EAL.does_asset_exist(chemin):
                log("  suppression de l'ancien", nom, EAL.delete_asset(chemin))
            if EAL.does_asset_exist(chemin) and INT.import_fbx_propre(chemin):          # réimport en place : options mémorisées remises à FBX / Replace (V12)
                log("  options d'import remises à FBX/Replace :", nom)
            t = unreal.AssetImportTask()
            t.filename = str(EXPORT / info["fbx"])
            t.destination_path = f"{DOSSIER}/Meshes"
            t.destination_name = "SM_" + info["safe"]
            t.automated, t.save, t.replace_existing, t.replace_existing_settings = True, False, True, True
            t.factory = unreal.FbxFactory()
            t.options = INT.options_fbx()                                              # une instance par tâche
            t0 = time.time()
            AT.import_asset_tasks([t])
            log("  import", nom, f"{time.time() - t0:.0f} s")
        mesh = unreal.load_asset(chemin)
        if not isinstance(mesh, unreal.StaticMesh):
            log("ÉCHEC d'import :", nom)
            continue
        INT.reglages(mesh, info["collision"], info["repli_nanite"], nom)
        manque = []
        for i, st in enumerate(mesh.get_editor_property("static_materials")):
            slot = str(st.material_slot_name)
            a = par_slot.get(slot) or par_slot.get(INT.norm(slot))
            mi = unreal.load_asset(a) if a else None
            if mi:
                mesh.set_material(i, mi)
            else:
                manque.append(slot)
        EAL.set_metadata_tag(mesh, "vc_empreinte", fp)
        EAL.save_loaded_asset(mesh)
        log(nom, ":", len(mesh.get_editor_property("static_materials")), "emplacements ; sans matériau connu :", manque)
        unreal.SystemLibrary.collect_garbage()


# ------------------------------------------------------------------ niveau
def supprime_ancien():
    lb = unreal.WorldPartitionBlueprintLibrary
    cibles = [d.guid for d in lb.get_actor_descs() if str(d.folder_path).startswith(DOSSIER_NIVEAU)]
    if cibles:
        lb.load_actors(cibles)
    n = 0
    for a in EAS.get_all_level_actors():
        if str(a.get_folder_path()).startswith(DOSSIER_NIVEAU):
            EAS.destroy_actor(a)
            n += 1
    return n


def lampes(man):
    """Lampes du plan : watts de Blender -> candelas P / (4 pi^2) x LUM_NAP. Lanternes, appliques et arcs font des ombres, les remplissages non."""
    n = 0
    for L in man["lumieres"]:
        x, y, z = L["lieu_cm"]
        cd = L["watts"] / (4 * math.pi ** 2) * LUM_NAP
        col = L["couleur"]
        a = INT.spawn(unreal.PointLight, unreal.Vector(x, y, z), unreal.Rotator(0, 0, 90), L["nom"], DOSSIER_NIVEAU + "/Lumieres")
        c = a.get_component_by_class(unreal.PointLightComponent)
        remplissage = "remplissage" in L["nom"] or L["watts"] < 50
        c.set_editor_property("attenuation_radius", 1600.0 if L["watts"] >= 200 else 900.0)
        c.set_editor_property("cast_shadows", not remplissage)
        c.set_editor_property("source_radius", max(L["rayon_cm"], 4.0))
        c.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        c.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
        c.set_editor_property("intensity", cd)
        c.set_editor_property("light_color", INT.rgb(255 * col[0], 255 * col[1], 255 * col[2]))
        c.set_editor_property("use_inverse_squared_falloff", True)
        try:
            c.set_editor_property("allow_mega_lights", True)
        except Exception:
            pass
        a.tags = [unreal.Name(ETIQUETTE)]
        n += 1
    return n


def volume_post(man):
    """Volume borné sur le bar : exposition manuelle plus haute que dehors, balance des blancs plus chaude ; priorité 1, fondu de 2 m (la porte, la rue)."""
    (x0, y0, z0), (x1, y1, z1) = man["boite_m"]
    ya, yb = sorted((-100 * y0, -100 * y1))
    centre = unreal.Vector(100 * (x0 + x1) / 2, (ya + yb) / 2, 100 * (z0 + z1) / 2)
    taille = unreal.Vector(100 * (x1 - x0), yb - ya, 100 * (z1 - z0))
    a = INT.spawn(unreal.PostProcessVolume, centre, None, "PP_InterieurNap", DOSSIER_NIVEAU)
    a.set_actor_scale3d(unreal.Vector(taille.x / 200.0, taille.y / 200.0, taille.z / 200.0))
    a.set_editor_property("unbound", False)
    a.set_editor_property("priority", 1.0)
    a.set_editor_property("blend_radius", 200.0)
    a.set_editor_property("blend_weight", 1.0)
    a.set_editor_property("is_spatially_loaded", False)
    s = a.get_editor_property("settings")
    for k, v in (("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL), ("auto_exposure_bias", EXPO_NAP), ("white_temp", TEMP_NAP)):
        for nom, val in ((f"override_{k}", True), (k, v)):
            s.set_editor_property(nom, val)
    a.set_editor_property("settings", s)
    return a, centre, taille


def etape_placer(man):
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not les.load_level(f"{JEU}/L_VieuxCarre"):
        raise RuntimeError("niveau introuvable : lancer d'abord l'étape niveau de importer.py")
    log("acteurs du Napoléon retirés :", supprime_ancien())
    for nom, info in man["meshes"].items():
        mesh = unreal.load_asset(f"{DOSSIER}/Meshes/SM_{info['safe']}")
        if not mesh:
            log("maillage absent :", nom)
            continue
        a = INT.spawn(unreal.StaticMeshActor, unreal.Vector(0, 0, 0), None, nom, DOSSIER_NIVEAU)      # sommets déjà en coordonnées de la ville
        comp = a.get_component_by_class(unreal.StaticMeshComponent)
        comp.set_static_mesh(mesh)
        comp.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
        comp.set_collision_profile_name("NoCollision" if info["collision"] == "aucune" else "BlockAll")
        try:
            a.set_editor_property("hlod_layer", None)
        except Exception as e:
            log("hlod_layer non réglé :", str(e)[:60])
    log("lampes :", lampes(man))
    pp, c, t = volume_post(man)
    log("volume de post-traitement : centre", c, "taille (cm)", t, "; exposition", EXPO_NAP, "; blancs", TEMP_NAP)
    les.save_current_level()
    log("niveau enregistré")


def main():
    log("export :", EXPORT, "; sous-étapes :", SOUS)
    if not (EXPORT / "manifest.json").exists():
        log("pas d'export de l'intérieur du Napoléon (blender/export_unreal.py ... --interieur-napoleon-seul) : étape sautée")
        return
    man = INT.lit_json(EXPORT / "manifest.json")
    if "materiaux" in SOUS:
        etape_materiaux(man)
    if "meshes" in SOUS:
        etape_meshes(man)
    if "placer" in SOUS:
        etape_placer(man)
    log("terminé")


if __name__ == "__main__":
    main()
