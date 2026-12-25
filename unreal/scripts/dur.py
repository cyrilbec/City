"""Images dures des histoires (blender/dur/build.py -> out/dur) : textures, matériaux et maillages fixes sous /Game/Histoires/Dur.

    UnrealEditor-Cmd.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject -run=pythonscript
        -script=E:/Cities/CityGame/unreal/scripts/dur.py -AllowCommandletRendering -unattended -nosplash -SCCProvider=None -stdout
(sous verrou_ue ; -nullrhi refuse de compiler les matériaux). VC_DUR=SM_a,SM_b : seulement ceux-là. Sans lui : ceux dont le FBX a changé.
VC_DUR_MAT=1 : reconstruire les matériaux maîtres. Ne touche à rien d'autre : ni niveau, ni maillages de la ville.
"""
import hashlib
import json
import os
import time
from pathlib import Path

import unreal

T0 = time.time()
PROJET = Path(unreal.Paths.project_dir())
RACINE = PROJET.parent.parent
SRC = Path(os.environ.get("VC_DUR_SRC") or RACINE / "out" / "dur")
DEST = "/Game/Histoires/Dur"
ETAT = SRC / "_etat_unreal.json"
AT = unreal.AssetToolsHelpers.get_asset_tools()
EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
FORCE_MAT = os.environ.get("VC_DUR_MAT") == "1"


def log(*a):
    unreal.log("[dur] " + " ".join(str(x) for x in a))


def expr(m, classe, x, y, **props):
    e = MEL.create_material_expression(m, classe, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def maitre(nom, genre):
    chemin = f"{DEST}/Mat/{nom}"
    existe = EAL.does_asset_exist(chemin)
    if existe and not FORCE_MAT:
        return unreal.load_asset(chemin)
    m = unreal.load_asset(chemin) if existe else AT.create_asset(nom, f"{DEST}/Mat", unreal.Material, unreal.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    blanc = unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture")
    plat = unreal.load_asset("/Engine/EngineMaterials/DefaultNormal")
    masques = f"{DEST}/Mat/T_blanc_lineaire"
    if not EAL.does_asset_exist(masques):
        EAL.duplicate_asset("/Engine/EngineResources/WhiteSquareTexture", masques)
        t = unreal.load_asset(masques)
        t.set_editor_property("srgb", False)
        EAL.save_asset(masques)
    blanc_lin = unreal.load_asset(masques)

    def texture(param, defaut, y, genre_=None):
        e = expr(m, unreal.MaterialExpressionTextureSampleParameter2D, -700, y, parameter_name=param, texture=defaut)
        if genre_:
            e.set_editor_property("sampler_type", genre_)
        return e

    def scalaire(param, v, y):
        return expr(m, unreal.MaterialExpressionScalarParameter, -700, y, parameter_name=param, default_value=v)

    def mul(a, sa, b, sb, x, y):
        e = expr(m, unreal.MaterialExpressionMultiply, x, y)
        MEL.connect_material_expressions(a, sa, e, "A")
        MEL.connect_material_expressions(b, sb, e, "B")
        return e
    MP = unreal.MaterialProperty
    c = texture("Couleur", blanc, -400)
    teinte = expr(m, unreal.MaterialExpressionVectorParameter, -700, -150, parameter_name="Teinte", default_value=unreal.LinearColor(1, 1, 1, 1))
    base = mul(c, "RGB", teinte, "", -350, -300)
    MEL.connect_material_property(base, "", MP.MP_BASE_COLOR)
    n = texture("Normale", plat, 50, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    MEL.connect_material_property(n, "RGB", MP.MP_NORMAL)
    r = texture("Rugosite", blanc_lin, 300, unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    MEL.connect_material_property(mul(r, "R", scalaire("Rug", .6, 500), "", -350, 350), "", MP.MP_ROUGHNESS)
    MEL.connect_material_property(scalaire("Spec", .4, 580), "", MP.MP_SPECULAR)
    MEL.connect_material_property(scalaire("Metal", 0.0, 660), "", MP.MP_METALLIC)
    MEL.connect_material_property(mul(base, "", scalaire("Emission", 0.0, 740), "", -350, 700), "", MP.MP_EMISSIVE_COLOR)

    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    m.set_editor_property("two_sided", genre in ("masque", "verre", "nappe", "souffle"))
    if genre == "masque":
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
        m.set_editor_property("opacity_mask_clip_value", .33)
        m.set_editor_property("dithered_lod_transition", True)
        MEL.connect_material_property(c, "A", MP.MP_OPACITY_MASK)
    if genre in ("verre", "nappe"):
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
        m.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        a = scalaire("Alpha", .35, 860)
        if genre == "nappe":
            a = mul(c, "A", a, "", -350, 860)
        MEL.connect_material_property(a, "", MP.MP_OPACITY)
    if genre == "souffle":
        # poitrine qui se soulève : les sommets peints en rouge montent le long de leur normale, lentement, avec un temps d'arrêt
        vc = expr(m, unreal.MaterialExpressionVertexColor, -900, 950)
        t = expr(m, unreal.MaterialExpressionTime, -900, 1100)
        nrm = expr(m, unreal.MaterialExpressionVertexNormalWS, -900, 1200)
        amp = scalaire("Souffle_cm", 1.4, 1300)
        per = scalaire("Periode_s", 5.2, 1380)
        cu = expr(m, unreal.MaterialExpressionCustom, -450, 1050, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3,
                  code="float u = frac(T / P); float s = u < 0.42 ? sin(u / 0.42 * 1.5708) : (u < 0.75 ? cos((u - 0.42) / 0.33 * 1.5708) : 0.0);\n"
                       "s += 0.06 * sin(T * 31.0) * step(0.30, u) * step(u, 0.42);\nreturn N * (A * s * W);")
        entrees = []
        for nom_ in ("T", "P", "A", "W", "N"):
            ci = unreal.CustomInput()
            ci.set_editor_property("input_name", nom_)
            entrees.append(ci)
        cu.set_editor_property("inputs", entrees)
        for src, sortie, ent in ((t, "", "T"), (per, "", "P"), (amp, "", "A"), (vc, "R", "W"), (nrm, "", "N")):
            MEL.connect_material_expressions(src, sortie, cu, ent)
        MEL.connect_material_property(cu, "", MP.MP_WORLD_POSITION_OFFSET)
    if genre == "grouille":
        # une mouche : immobile, puis un pas brusque, les pattes qui frottent
        t = expr(m, unreal.MaterialExpressionTime, -900, 1100)
        rnd = expr(m, unreal.MaterialExpressionPerInstanceRandom, -900, 1200) if False else expr(m, unreal.MaterialExpressionObjectPositionWS, -900, 1200)
        cu = expr(m, unreal.MaterialExpressionCustom, -450, 1100, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3,
                  code="float g = dot(O, float3(0.013, 0.021, 0.017)); float t = T * 0.85 + g; float k = floor(t); float u = frac(t);\n"
                       "float3 h0 = frac(sin(float3(k, k + 7.3, k + 3.1) * 12.9898) * 43758.5453) - 0.5;\n"
                       "float3 h1 = frac(sin(float3(k + 1.0, k + 8.3, k + 4.1) * 12.9898) * 43758.5453) - 0.5;\n"
                       "float3 p = lerp(h0, h1, smoothstep(0.86, 0.98, u));\n"
                       "p += 0.08 * sin(T * 67.0) * step(0.35, u) * step(u, 0.5);\nreturn float3(p.x, p.y, p.z * 0.12) * 0.75;")
        entrees = []
        for nom_ in ("T", "O"):
            ci = unreal.CustomInput()
            ci.set_editor_property("input_name", nom_)
            entrees.append(ci)
        cu.set_editor_property("inputs", entrees)
        MEL.connect_material_expressions(t, "", cu, "T")
        MEL.connect_material_expressions(rnd, "", cu, "O")
        MEL.connect_material_property(cu, "", MP.MP_WORLD_POSITION_OFFSET)
    MEL.layout_material_expressions(m)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    log("matériau", nom)
    return m


def tache(fichier, dossier, nom, options=None, usine=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = str(fichier), dossier, nom
    t.automated, t.save, t.replace_existing, t.replace_existing_settings = True, False, True, True
    if usine:
        t.factory = usine
    if options:
        t.options = options
    return t


def importer_textures(d, fiche):
    dest = f"{DEST}/Tex/{fiche['nom']}"
    res, taches = {}, []
    for e in fiche["emplacements"]:
        for k in ("couleur", "normale", "rugosite"):
            f = e.get(k)
            if f and f not in res:
                nom = "T_" + Path(f).stem.replace(".", "_")
                res[f] = f"{dest}/{nom}"
                taches.append((tache(d / f, dest, nom, usine=unreal.TextureFactory()), k, e.get("genre")))
    if taches:
        AT.import_asset_tasks([t for t, _, _ in taches])
        for t, k, genre in taches:
            for o in t.get_objects():
                if isinstance(o, unreal.Texture2D):
                    if k == "normale":
                        o.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
                        o.set_editor_property("srgb", False)
                    elif k == "rugosite":
                        o.set_editor_property("srgb", False)
                    EAL.save_loaded_asset(o)
    return res


def instances(fiche, tex, maitres):
    dest = f"{DEST}/Mat/{fiche['nom']}"
    res = []
    for j, e in enumerate(fiche["emplacements"]):
        nom = f"MI_{fiche['nom']}_{j:02d}"
        chemin = f"{dest}/{nom}"
        mi = unreal.load_asset(chemin) if EAL.does_asset_exist(chemin) else AT.create_asset(nom, dest, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, maitres[e.get("genre", "opaque")])
        MEL.clear_all_material_instance_parameters(mi)
        for k, param in (("couleur", "Couleur"), ("normale", "Normale"), ("rugosite", "Rugosite")):
            if e.get(k):
                MEL.set_material_instance_texture_parameter_value(mi, param, unreal.load_asset(tex[e[k]]))
        t = e.get("teinte", [1, 1, 1])
        MEL.set_material_instance_vector_parameter_value(mi, "Teinte", unreal.LinearColor(t[0], t[1], t[2], 1))
        # avec une carte de rugosité, elle fait foi
        scalaires = {"Rug": 1.0 if e.get("rugosite") else e.get("rug", .6), "Spec": e.get("spec", .5) * .8, "Metal": e.get("metal", 0.0), "Emission": e.get("emission", 0.0)}
        if e.get("genre") in ("verre", "nappe"):
            scalaires["Alpha"] = e.get("alpha", .35) if e.get("genre") == "verre" else e.get("alpha", 1.0)
        for k in ("souffle_cm", "periode_s"):
            if k in e:
                scalaires[k[0].upper() + k[1:]] = e[k]
        for k, v in scalaires.items():
            MEL.set_material_instance_scalar_parameter_value(mi, k, float(v))
        MEL.update_material_instance(mi)
        EAL.save_loaded_asset(mi)
        res.append((e["materiau"], mi))
    return res


def options_fixe():
    ui = unreal.FbxImportUI()
    for k, v in (("import_mesh", True), ("import_textures", False), ("import_materials", False), ("import_as_skeletal", False), ("import_animations", False),
                 ("automated_import_should_detect_type", False), ("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH)):
        ui.set_editor_property(k, v)
    d = ui.static_mesh_import_data
    for k, v in (("combine_meshes", True), ("convert_scene", True), ("convert_scene_unit", True), ("import_uniform_scale", 1.0), ("generate_lightmap_u_vs", False),
                 ("auto_generate_collision", False), ("build_nanite", False), ("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE)):
        d.set_editor_property(k, v)
    return ui


def importer(nom, maitres):
    d = SRC / nom
    fiche = json.loads((d / "fiche.json").read_text(encoding="utf-8"))
    tex = importer_textures(d, fiche)
    mats = instances(fiche, tex, maitres)
    if EAL.does_asset_exist(f"{DEST}/{nom}"):                          # un réimport par-dessus a déjà réduit un maillage à 781 triangles, sans erreur
        EAL.delete_asset(f"{DEST}/{nom}")
    t = tache(d / f"{nom}.fbx", DEST, nom, options_fixe(), unreal.FbxFactory())
    AT.import_asset_tasks([t])
    m = unreal.load_asset(f"{DEST}/{nom}")
    if not m:
        raise RuntimeError("maillage non importé : " + nom)
    liste = m.get_editor_property("static_materials")
    par_nom = {n: mi for n, mi in mats}
    for i, s in enumerate(liste):
        cle = str(s.get_editor_property("imported_material_slot_name"))
        mi = par_nom.get(cle) or par_nom.get(str(s.get_editor_property("material_slot_name")))
        if not mi:
            mi = next((x for n, x in mats if cle.startswith(n.replace(".", "_"))), mats[min(i, len(mats) - 1)][1])
            log(nom, "emplacement sans correspondance exacte :", cle, "->", mi.get_name())
        m.set_material(i, mi)
    EAL.save_loaded_asset(m)
    b = m.get_bounds()
    log(nom, "importé :", len(liste), "matières ; demi-étendue", [round(x, 1) for x in (b.box_extent.x, b.box_extent.y, b.box_extent.z)],
        "centre", [round(x, 1) for x in (b.origin.x, b.origin.y, b.origin.z)])


def empreinte(nom):
    h = hashlib.md5()
    for f in sorted((SRC / nom).iterdir()):
        h.update(f.name.encode())
        h.update(f.read_bytes() if f.suffix != ".fbx" else f.read_bytes()[1024:])      # l'en-tête FBX porte la date
    return h.hexdigest()


def main():
    etat = json.loads(ETAT.read_text()) if ETAT.exists() else {}
    voulu = [x for x in (os.environ.get("VC_DUR") or "").split(",") if x]
    tous = sorted(p.parent.name for p in SRC.glob("SM_*/fiche.json"))
    noms = voulu or [n for n in tous if etat.get(n) != empreinte(n) or not EAL.does_asset_exist(f"{DEST}/{n}")]
    log("à importer :", len(noms), "sur", len(tous))
    if not noms:
        return
    maitres = {g: maitre(f"M_Dur_{g}", g) for g in ("opaque", "masque", "verre", "nappe", "souffle", "grouille")}
    mv = maitres["verre"]                                 # sert aussi aux gouttes et aux bulles du jeu, copiées en nombre
    if not mv.get_editor_property("used_with_instanced_static_meshes"):
        mv.set_editor_property("used_with_instanced_static_meshes", True)
        MEL.recompile_material(mv)
        EAL.save_loaded_asset(mv)
    echecs = []
    for n in noms:
        try:
            importer(n, maitres)
            etat[n] = empreinte(n)
            ETAT.write_text(json.dumps(etat, indent=1))
        except Exception as e:
            unreal.log_error(f"[dur] {n} : {e}")
            echecs.append(n)
    log("terminé en", round(time.time() - T0), "s ; échecs :", echecs or "aucun")


main()
