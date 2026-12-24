"""Vraie mule (tools/mule_vraie.py) dans Unreal : textures, matériau M_MuleVraie, maillages SM_mule et SM_caleche_* remplacés en place (voir docs/UNREAL.md, « Mule »).

    UnrealEditor-Cmd.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject -run=pythonscript
        -script=E:/Cities/CityGame/unreal/scripts/mule_vraie.py -AllowCommandletRendering -unattended -nosplash -SCCProvider=None -stdout   (sous verrou_ue ; -nullrhi refuse de compiler le matériau)

VC_MULEVRAIE (défaut : textures,materiau,maillages) ; `retour` seul remet l'ancienne mule et les anciennes calèches (FBX de l'export de la ville).
Rien d'autre ne change : ni BP_Voiture, ni foule.py, ni le niveau. Le composant « Mule » des calèches et les mules à l'arrêt de la ville utilisent SM_mule ; la conduite
native (VCNatif.cpp, VCTrafic.cpp) continue d'écrire la phase de la foulée et l'amplitude dans les données primitives personnalisées 0 et 1.
Un réimport de SM_mule ou d'une calèche par l'étape `meshes` (module changé dans vehicles.py, ou VC_FORCE) ramène l'ancienne version : rejouer ce script après.
"""
import json
import os
import time
from pathlib import Path

import unreal

T0 = time.time()
PROJET = Path(unreal.Paths.project_dir())
RACINE = PROJET.parent.parent
SRC = Path(os.environ.get("VC_MULE_SRC") or RACINE / "out" / "vieux_carre" / "mule")
EXPORT = RACINE / "out" / "vieux_carre" / "unreal" / "modules"
SOUS = [e for e in (os.environ.get("VC_MULEVRAIE") or "textures,materiau,maillages").split(",") if e]
MAT, TEX, MOD = "/Game/Ville/Materiaux", "/Game/Ville/Mule", "/Game/Ville/Modules"
AT = unreal.AssetToolsHelpers.get_asset_tools()
EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
CALECHES = ("caleche_verte", "caleche_noire", "caleche_rouge", "caleche_bleue")

# ------------------------------------------------------------------ HLSL. Repère du maillage : cm, Y vers l'avant, X > 0 à gauche de la mule.
# Places d'os d'un sommet, dans ses UV : O0 = (place le long du tronc, de -3 queue à 5 tête ; place le long de la patte, 0 à 5), O1 = (poids de la patte ; part tenue par la
# calèche : traits, guides, boucles des brancards), O2 = (oreille ; paupière). Table Os : deux texels par os (quaternion, partie duale), LP lignes du pas puis LA de l'arrêt.
# Vingt-quatre secondes d'arrêt en boucle, décalées selon la copie (Rd). Mr : 1 au pas, 0 à l'arrêt ; entre les deux chaque patte change de pose à son tour en se levant.
COMMUN = """
float pat = (PL.y > -2.0 ? 1.0 : 0.0) + (PL.x > 0.0 ? 0.0 : 2.0);
float ml = smoothstep(0.0, 1.0, saturate(Mr * 2.2 - 0.4 * pat));
float ms = smoothstep(0.0, 1.0, saturate(Mr));
float vA = (frac(Ph) * (@LP@ - 1.0) + 0.5) / @H@;
float vB = (@LP@ + frac(Tm / @TA@ + Rd * 7.31) * (@LA@ - 1.0) + 0.5) / @H@;
float a = clamp(floor(O0.x), -3.0, 4.0); float f = O0.x - a;
float al = clamp(floor(O0.y), 0.0, 4.0); float fl = O0.y - al;
float wl = O1.x;
float ks[4]; ks[0] = a + 3.0; ks[1] = a + 4.0; ks[2] = 9.0 + 6.0 * pat + al; ks[3] = ks[2] + 1.0;
float ws[4]; ws[0] = (1.0 - f) * (1.0 - wl); ws[1] = f * (1.0 - wl); ws[2] = (1.0 - fl) * wl; ws[3] = fl * wl;
"""
HLSL_PEAU = COMMUN + """
float3 p = PL;
float cote = PL.x > 0.0 ? 1.0 : -1.0;
// oreilles : chacune garde une direction quelques secondes puis en change vite ; petite secousse ; léger balancement au pas
if (O2.x > 0.001)
{
    float e = cote > 0.0 ? 0.0 : 1.0;
    float per = 2.9 + 1.1 * e;
    float tt = (Tm + Rd * 53.0) / per + e * 0.37;
    float k = floor(tt); float u = (tt - k) * per;
    float h0 = frac(sin((k - 1.0) * 12.9898 + e * 7.1 + Rd * 91.7) * 43758.5453);
    float h1 = frac(sin(k * 12.9898 + e * 7.1 + Rd * 91.7) * 43758.5453);
    float v = smoothstep(0.0, 0.28, u);
    float hh = lerp(h0, h1, v);
    float sec = step(0.72, h1) * exp(-u * 4.0) * sin(u * 26.0);
    float lac = cote * (lerp(-0.25, 1.05, hh * hh) + 0.25 * sec);
    float cou = -0.42 * smoothstep(0.55, 1.0, hh) * (1.0 - 0.4 * Mr) + 0.10 * sec + 0.05 * Mr * sin(12.566 * Ph + e);
    float3 b = float3(cote * @EX@, @EY@, @EZ@);
    float3 ax = normalize(float3(cote * 0.20, 0.16, 1.0));
    float3 r = p - b;
    float s1 = sin(lac * O2.x); float c1 = cos(lac * O2.x);
    r = r * c1 + cross(ax, r) * s1 + ax * dot(ax, r) * (1.0 - c1);
    float s2 = sin(-cou * O2.x); float c2 = cos(-cou * O2.x);
    r = float3(r.x, r.y * c2 + r.z * s2, r.z * c2 - r.y * s2);
    p = b + r;
}
// clignement : 0,22 s, toutes les 3 à 6 s
{
    float tt = (Tm + Rd * 31.0) / 4.3; float k = floor(tt); float u = (tt - k) * 4.3 - 2.4 * frac(sin(k * 78.233 + Rd * 17.0) * 43758.5453);
    float cl = u > 0.0 ? smoothstep(0.0, 0.07, u) * (1.0 - smoothstep(0.11, 0.24, u)) : 0.0;
    p -= O2.y * cl * float3(-cote * 0.25, @PY@, @PZ@);
}
float4 Q = 0; float4 D = 0;
[unroll] for (int i = 0; i < 4; i++)
{
    float2 uc = float2(2.0 * ks[i] + 0.5, 2.0 * ks[i] + 1.5) / @L@;
    float mm = i < 2 ? ms : ml;
    float4 q1 = Texture2DSampleLevel(Os, OsSampler, float2(uc.x, vA), 0) * mm + Texture2DSampleLevel(Os, OsSampler, float2(uc.x, vB), 0) * (1.0 - mm);
    float4 d1 = Texture2DSampleLevel(Os, OsSampler, float2(uc.y, vA), 0) * mm + Texture2DSampleLevel(Os, OsSampler, float2(uc.y, vB), 0) * (1.0 - mm);
    Q += ws[i] * q1; D += ws[i] * d1;
}
float n = 1.0 / length(Q); Q *= n; D *= n;
float3 r2 = p + 2.0 * cross(Q.xyz, cross(Q.xyz, p) + Q.w * p) + 2.0 * (Q.w * D.xyz - D.w * Q.xyz + cross(Q.xyz, D.xyz));
r2.z += 22.0 * ml * (1.0 - ml) * wl * smoothstep(0.5, 3.0, O0.y);
return lerp(r2, PL, O1.y);
"""
# la normale tourne avec l'os : même mélange, quaternions seulement, au pixel
HLSL_NORMALE = COMMUN + """
float4 Q = 0;
[unroll] for (int i = 0; i < 4; i++)
{
    float uc = (2.0 * ks[i] + 0.5) / @L@;
    float mm = i < 2 ? ms : ml;
    Q += ws[i] * (Texture2DSampleLevel(Os, OsSampler, float2(uc, vA), 0) * mm + Texture2DSampleLevel(Os, OsSampler, float2(uc, vB), 0) * (1.0 - mm));
}
Q = normalize(Q);
float3 r = N + 2.0 * cross(Q.xyz, cross(Q.xyz, N) + Q.w * N);
return normalize(lerp(r, N, O1.y));
"""
HLSL_TS = "float2 xy = T.xy * 2.0 - 1.0; return normalize(float3(xy.x, -xy.y, sqrt(saturate(1.0 - dot(xy, xy)))));"
# robes : baie (la texture), noire pangarée, alezane ; A de la couleur = part à reteindre. Une bête garde la sienne (hasard de la copie).
HLSL_ROBE = """
float h = frac(Rd * 3.77 + 0.13);
float3 t = h < 0.5 ? float3(1, 1, 1) * (0.9 + 0.35 * h) : (h < 0.76 ? float3(0.26, 0.29, 0.36) : float3(2.05, 1.50, 1.05));
return C.rgb * lerp(float3(1, 1, 1), t, C.a);
"""


def log(*a):
    print(f"VC [mule_vraie {time.time() - T0:6.1f}s]", *a, flush=True)
    unreal.log_warning("VC [mule_vraie] " + " ".join(str(x) for x in a))


def regle(e, **props):
    for k, v in props.items():
        try:
            e.set_editor_property(k, v)
        except Exception as ex:
            log("propriété ignorée", type(e).__name__, k, str(ex)[:100])


def etape_textures():
    TC = unreal.TextureCompressionSettings
    for nom, ext, srgb, comp in (("T_mule_couleur", "png", True, TC.TC_BC7), ("T_mule_normale", "png", False, TC.TC_BC7), ("T_mule_os", "exr", False, TC.TC_HDR_F32)):
        t = unreal.AssetImportTask()
        regle(t, filename=str(SRC / f"{nom}.{ext}"), destination_path=TEX, destination_name=nom, automated=True, save=False, replace_existing=True, replace_existing_settings=True)
        AT.import_asset_tasks([t])
        tx = unreal.load_asset(f"{TEX}/{nom}")
        if tx is None:
            raise RuntimeError(f"texture non importée : {nom}")
        regle(tx, srgb=srgb, compression_settings=comp)
        if ext == "exr":
            regle(tx, mip_gen_settings=unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS, never_stream=True, filter=unreal.TextureFilter.TF_BILINEAR, address_x=unreal.TextureAddress.TA_CLAMP,
                  address_y=unreal.TextureAddress.TA_CLAMP, power_of_two_mode=unreal.TexturePowerOfTwoSetting.NONE)
        EAL.save_loaded_asset(tx)
        log(nom, tx.blueprint_get_size_x(), "x", tx.blueprint_get_size_y())


def etape_materiau():
    info = json.loads((SRC / "mule.json").read_text(encoding="utf-8"))
    lp, la = info["lignes"]
    ox, oy, oz = info["oreille_base_cm"]
    sub = {"LP": lp, "LA": la, "H": lp + la, "L": info["colonnes"], "TA": (la - 1) / info["ips_arret"], "EX": ox, "EY": oy, "EZ": oz, "PY": info["paupiere_cm"][0], "PZ": info["paupiere_cm"][1]}

    def met(code):
        for k, v in sub.items():
            code = code.replace(f"@{k}@", f"{float(v):.4f}")
        return code
    ch = f"{MAT}/M_MuleVraie"
    if EAL.does_asset_exist(ch):                                  # vidé puis refait en place : les maillages gardent leur référence
        m = unreal.load_asset(ch)
        MEL.delete_all_material_expressions(m)
    else:
        m = AT.create_asset("M_MuleVraie", MAT, unreal.Material, unreal.MaterialFactoryNew())

    def n(cls, x, y, **p):
        e = MEL.create_material_expression(m, cls, x, y)
        regle(e, **p)
        return e

    def custom(desc, code, entrees, x, y, sortie=unreal.CustomMaterialOutputType.CMOT_FLOAT3):
        c = n(unreal.MaterialExpressionCustom, x, y, description=desc, output_type=sortie, code=met(code))
        liste = []
        for nom in entrees:
            ci = unreal.CustomInput()
            ci.set_editor_property("input_name", nom)
            liste.append(ci)
        c.set_editor_property("inputs", liste)
        for nom, (src, sor) in entrees.items():
            if not MEL.connect_material_expressions(src, sor, c, nom):
                raise RuntimeError(f"{desc} : entrée {nom} non reliée")
        return c

    def sort(e, prop, s=""):
        if not MEL.connect_material_property(e, s, prop):
            raise RuntimeError(f"sortie non reliée : {prop}")
    P, V, VT = unreal.MaterialPositionTransformSource, unreal.MaterialVectorCoordTransformSource, unreal.MaterialVectorCoordTransform
    regle(m, two_sided=True, used_with_instanced_static_meshes=True, used_with_nanite=True, tangent_space_normal=False, max_world_position_offset_displacement=130.0)
    wp = n(unreal.MaterialExpressionWorldPosition, -1700, 0)
    wx = n(unreal.MaterialExpressionWorldPosition, -1700, 300, world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    pl = n(unreal.MaterialExpressionTransformPosition, -1500, 0, transform_source_type=P.TRANSFORMPOSSOURCE_WORLD, transform_type=P.TRANSFORMPOSSOURCE_INSTANCE)
    MEL.connect_material_expressions(wp, "", pl, "")
    px = n(unreal.MaterialExpressionTransformPosition, -1500, 300, transform_source_type=P.TRANSFORMPOSSOURCE_WORLD, transform_type=P.TRANSFORMPOSSOURCE_INSTANCE)
    MEL.connect_material_expressions(wx, "", px, "")
    ph = n(unreal.MaterialExpressionScalarParameter, -1500, -500, parameter_name="Phase", default_value=0.0, use_custom_primitive_data=True, primitive_data_index=0)
    mr = n(unreal.MaterialExpressionScalarParameter, -1500, -400, parameter_name="Marche", default_value=0.0, use_custom_primitive_data=True, primitive_data_index=1)
    tm = n(unreal.MaterialExpressionTime, -1500, -300)
    rd = n(unreal.MaterialExpressionPerInstanceRandom, -1500, -200)
    uv = [n(unreal.MaterialExpressionTextureCoordinate, -1500, 500 + 90 * i, coordinate_index=i) for i in range(4)]
    os_ = n(unreal.MaterialExpressionTextureObject, -1500, 900, texture=unreal.load_asset(f"{TEX}/T_mule_os"), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    com = {"Os": (os_, ""), "Ph": (ph, ""), "Mr": (mr, ""), "Tm": (tm, ""), "Rd": (rd, ""), "O0": (uv[1], ""), "O1": (uv[2], "")}
    peau = custom("Peau", HLSL_PEAU, {"PL": (pl, ""), **com, "O2": (uv[3], "")}, -1100, -200)
    nw = n(unreal.MaterialExpressionTransformPosition, -850, -200, transform_source_type=P.TRANSFORMPOSSOURCE_INSTANCE, transform_type=P.TRANSFORMPOSSOURCE_WORLD)
    MEL.connect_material_expressions(peau, "", nw, "")
    dec = n(unreal.MaterialExpressionSubtract, -650, -200)
    MEL.connect_material_expressions(nw, "", dec, "A")
    MEL.connect_material_expressions(wp, "", dec, "B")
    sort(dec, unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    tc = n(unreal.MaterialExpressionTextureSample, -1100, 300, texture=unreal.load_asset(f"{TEX}/T_mule_couleur"), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    tn = n(unreal.MaterialExpressionTextureSample, -1100, 600, texture=unreal.load_asset(f"{TEX}/T_mule_normale"), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    robe = custom("Robe", HLSL_ROBE, {"C": (tc, "RGBA"), "Rd": (rd, "")}, -700, 300)
    sort(robe, unreal.MaterialProperty.MP_BASE_COLOR)
    sort(tn, unreal.MaterialProperty.MP_ROUGHNESS, "B")
    sort(tn, unreal.MaterialProperty.MP_METALLIC, "A")
    sort(n(unreal.MaterialExpressionConstant, -700, 500, r=0.38), unreal.MaterialProperty.MP_SPECULAR)
    ts = custom("Relief", HLSL_TS, {"T": (tn, "RGB")}, -900, 700)
    loc = n(unreal.MaterialExpressionTransform, -700, 700, transform_source_type=V.TRANSFORMSOURCE_TANGENT, transform_type=VT.TRANSFORM_WORLD)
    MEL.connect_material_expressions(ts, "", loc, "")
    lo2 = n(unreal.MaterialExpressionTransform, -600, 800, transform_source_type=V.TRANSFORMSOURCE_WORLD, transform_type=VT.TRANSFORM_INSTANCE)
    MEL.connect_material_expressions(loc, "", lo2, "")
    nor = custom("Normale", HLSL_NORMALE, {"PL": (px, ""), "N": (lo2, ""), **com}, -400, 700)
    mo = n(unreal.MaterialExpressionTransform, -200, 700, transform_source_type=V.TRANSFORMSOURCE_INSTANCE, transform_type=VT.TRANSFORM_WORLD)
    MEL.connect_material_expressions(nor, "", mo, "")
    # le moteur retourne la normale des faces vues de dos ; les brins ont déjà la leur, vers l'extérieur : on annule ce retournement
    cote = n(unreal.MaterialExpressionTwoSidedSign, -200, 850)
    nf = n(unreal.MaterialExpressionMultiply, -50, 700)
    MEL.connect_material_expressions(mo, "", nf, "A")
    MEL.connect_material_expressions(cote, "", nf, "B")
    sort(nf, unreal.MaterialProperty.MP_NORMAL)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    log("M_MuleVraie :", MEL.get_num_material_expressions(m), "noeuds")
    return m


def options():
    ui = unreal.FbxImportUI()
    regle(ui, import_mesh=True, import_textures=False, import_materials=False, import_as_skeletal=False, import_animations=False, automated_import_should_detect_type=False,
          mesh_type_to_import=unreal.FBXImportType.FBXIT_STATIC_MESH)
    regle_statique(ui.static_mesh_import_data)
    return ui


def regle_statique(sm):
    """Mêmes réglages que importer.regle_import_statique (importer.py lance son travail à l'import : il ne peut pas servir ici)."""
    regle(sm, build_nanite=True, vertex_color_import_option=unreal.VertexColorImportOption.REPLACE, generate_lightmap_u_vs=False, auto_generate_collision=False, combine_meshes=True, convert_scene=True,
          convert_scene_unit=True, force_front_x_axis=False, normal_import_method=unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS, remove_degenerates=True, build_reversed_index_buffer=False,
          import_uniform_scale=1.0)


def importe(nom, fbx):
    """Remplace SM_<nom> en place, avec des options d'import FBX neuves (piège V12 de docs/UNREAL.md)."""
    ch = f"{MOD}/SM_{nom}"
    vieux = unreal.load_asset(ch)
    if vieux is None:
        raise RuntimeError(f"{ch} absent : importer la ville d'abord")
    neuf = unreal.new_object(unreal.FbxStaticMeshImportData, outer=vieux)
    regle_statique(neuf)
    neuf.scripted_add_filename(str(fbx), 0, "")
    vieux.set_editor_property("asset_import_data", neuf)
    t = unreal.AssetImportTask()
    regle(t, filename=str(fbx), destination_path=MOD, destination_name=f"SM_{nom}", automated=True, save=False, replace_existing=True, replace_existing_settings=True, factory=unreal.FbxFactory(),
          options=options())
    AT.import_asset_tasks([t])
    return unreal.load_asset(ch)


def libere(mesh, S):
    """Les emplacements de matériau sans triangle reçoivent celui du premier emplacement utile."""
    utiles = {S.get_lod_material_slot(mesh, 0, k) for k in range(mesh.get_num_sections(0))}
    for i in range(len(mesh.get_editor_property("static_materials"))):
        if i not in utiles:
            mesh.set_material(i, mesh.get_material(min(utiles)))


def etape_maillages(ancien=False):
    S = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.get_default_object(unreal.StaticMeshEditorSubsystem)
    corr = json.loads((PROJET / "Data" / "correspondance_materiaux.json").read_text(encoding="utf-8"))
    for nom in ("mule",) + CALECHES:
        fbx = (EXPORT if ancien else SRC) / f"{nom}.fbx"
        if not fbx.exists() or not EAL.does_asset_exist(f"{MOD}/SM_{nom}"):
            log("absent, laissé tel quel :", nom)
            continue
        mesh = importe(nom, fbx)
        for i, st in enumerate(mesh.get_editor_property("static_materials")):
            slot = str(st.get_editor_property("imported_material_slot_name"))
            slot = slot if slot in corr or slot.startswith("mule") else str(st.material_slot_name)
            if nom == "mule":
                mi = unreal.load_asset(f"{MAT}/MI_mulecoat" if ancien else f"{MAT}/M_MuleVraie")
            else:
                mi = unreal.load_asset(corr[slot]["asset"]) if slot in corr else None
            if mi:
                mesh.set_material(i, mi)
            else:
                log("emplacement inconnu :", nom, slot)
        libere(mesh, S)
        if nom == "mule":
            bs = S.get_lod_build_settings(mesh, 0)
            regle(bs, use_full_precision_u_vs=not ancien, generate_lightmap_u_vs=False, recompute_normals=False, recompute_tangents=True, use_mikk_t_space=True)
            S.set_lod_build_settings(mesh, 0, bs)
        ns = mesh.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", True)
        if nom == "mule":
            try:                                                      # crins : garder leur surface quand Nanite simplifie
                ns.set_editor_property("shape_preservation", unreal.NaniteShapePreservation.NONE if ancien else unreal.NaniteShapePreservation.PRESERVE_AREA)
            except Exception as e:
                log("surface des crins non préservée :", str(e)[:80])
        ns.set_editor_property("target_minimum_residency_in_kb", 0 if ancien else 4096)       # toujours en mémoire : vue de près juste après un chargement, la tête était en gros éclats
        mesh.set_editor_property("nanite_settings", ns)
        EAL.save_loaded_asset(mesh)
        b = mesh.get_bounding_box()
        log(f"SM_{nom} :", mesh.get_num_triangles(0), "triangles,", S.get_num_uv_channels(mesh, 0), "UV, Y", round(b.min.y), "à", round(b.max.y), "; matières",
            [mesh.get_material(i).get_name() for i in range(len(mesh.get_editor_property("static_materials")))])


def main():
    if "retour" in SOUS:
        etape_maillages(True)
        return log("ancienne mule remise")
    if not (SRC / "mule.fbx").exists():
        return log("pas de modèle (assets/ absent ?) : l'ancienne mule reste en place")
    if "textures" in SOUS:
        etape_textures()
    if "materiau" in SOUS:
        etape_materiau()
    if "maillages" in SOUS:
        etape_maillages()
    log("terminé")


main()
