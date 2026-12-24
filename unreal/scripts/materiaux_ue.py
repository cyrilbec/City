"""Matériaux maîtres du Vieux Carré pour Unreal : textures de assets/, graphes de matériaux, instances `MI_<matériau>`.

Appelé par `importer.py` (étape `materiaux`) ; rejouable. Remplace les matériaux provisoires (M_Provisoire*).
Les maîtres sont décrits en Python (graphe_mat.py) : rien n'est fait à la main dans l'éditeur.

Maîtres (dossier /Game/Ville/Materiaux) :
    M_Surface   enduits, briques, pierres, toits, sols, bois, métaux, tissus : photo (diff, rugosité, normale) reteintée par `Col`/`tint`,
                patine (taches, coulures, pied de mur), éclats d'enduit laissant voir la brique (comme blender/photo.py et materials.py)
    M_BoisPeint volets et portes : teinte de chaque copie (`tint`, `rnd`), peinture farinée et écaillée (materials.painted_wood)
    M_Plaque    salissures de façade et usure de la chaussée : plaques à masque tramé (sans ombre portée, voir ciel.py)
    M_Vegetal   feuillages, herbes (masque par la luminance de la photo, deux faces) ; le feuillage seul bouge au vent (vent_vegetal.py)
    M_SurfaceVent  M_Surface des écorces d'arbres (flexion des branches, tronc fixe) et des objets pendus (enseignes, lanternes) : même graphe, plus vent_vegetal.py
    M_SurfaceRelief  M_Surface des briques et des pavés : même graphe, plus déplacement Nanite (tessellation) d'après la hauteur cuite par cuire_hauteurs.py
    M_Verre     vitrage `pane` et `boutique` : pièce simulée derrière la vitre + rideaux (materials.room/vitrage)
    M_Vitrine   vitres transparentes (reflets de Fresnel)
    M_Emissif   lampes, flammes, néons, vitrines éclairées : émission de jour ou de nuit (collection MPC_Ville, paramètre Nuit)

Lecture des données de Blender : couleur de sommet `Col` lue telle quelle (essais : l'import FBX ne l'encode pas en sRGB ; `DecodeCol` 1 redresserait l'encodage), données par copie
`tint` (indices 0 à 2), `tint2` (3 à 5), `rnd` (6), UV en mètres (échelle = 1 / côté de la texture, paramètre Echelle).
"""
import json
import math
import os
import re
import struct
import sys
import zlib
from pathlib import Path

import unreal

from graphe_mat import ECHECS, SAMPLEURS, Graphe, X
import meteo
import vent_vegetal

JEU = "/Game/Ville"
MAT = f"{JEU}/Materiaux"
TEXD = f"{JEU}/Textures"
AT = unreal.AssetToolsHelpers.get_asset_tools()
EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
PROJET = Path(unreal.Paths.project_dir())
RACINE = PROJET.parent.parent
ASSETS = RACINE / "assets"
ENV = os.environ

# côté réel de chaque texture, en mètres (photo.py : SIZE)
SIZE = {"painted_plaster_wall": 2, "peeling_painted_wall": 1.8, "rough_plaster_brick_04": 2, "red_brick_03": 1, "factory_brick": 1.5,
        "asphalt_02": 3, "aerial_asphalt_01": 30, "concrete_pavement": 1.8, "stone_pavers": 2, "herringbone_brick": 1.8,
        "concrete_floor_worn_001": 3, "roof_slates_03": 3, "white_planks_clean": 1.8, "weathered_planks": 2,
        "jolcham_oak_bark_01": 1, "palm_tree_bark": 1.3, "leafy_grass": 2}
# V8 (20/12) : textures Poly Haven de plus (photo.py : SIZE) ; seules celles que `table()` ou `maitre_bois_peint` utilisent sont importées, et chacune garde un repli sur l'ancienne
SIZE.update({"brick_wall_02": 1.5, "brick_wall_09": 2.2, "large_red_bricks": .9, "worn_plaster_wall": 2.5, "damaged_plaster": 2., "white_stucco": 2.,
             "grey_roof_tiles_02": 2.2, "large_grey_tiles": 1.5, "floor_tiles_02": 1.5, "cobblestone_floor_08": 1.2, "distressed_painted_planks": 1.4,
             "wood_peeling_paint_weathered": .8, "green_metal_rust": 1., "metal_plate_02": 2., "dark_wood": 1., "lacquered_cherry_wood": 1.})
NOUVELLES_UTILES = ("brick_wall_02", "worn_plaster_wall", "grey_roof_tiles_02", "large_grey_tiles", "floor_tiles_02", "distressed_painted_planks",
                    "wood_peeling_paint_weathered", "green_metal_rust")
CORE = tuple(k for k in SIZE if k not in ("brick_wall_02", "brick_wall_09", "large_red_bricks", "worn_plaster_wall", "damaged_plaster", "white_stucco", "grey_roof_tiles_02",
                                          "large_grey_tiles", "floor_tiles_02", "cobblestone_floor_08", "distressed_painted_planks", "wood_peeling_paint_weathered",
                                          "green_metal_rust", "metal_plate_02", "dark_wood", "lacquered_cherry_wood"))


def ph(nom, repli):
    """La texture V8 si elle est dans assets/textures, sinon l'ancienne (la ville ne dépend jamais des nouvelles)."""
    return nom if (ASSETS / "textures" / nom / "diff.jpg").exists() else repli


CHAUD_FACADE = (0.96, 1.0, 1.17)   # facteur sur la couleur des enduits et des corniches : désature le jaune (mesuré sur la vue angle contre Cycles, ecarts.py)
EM_UNITE = 2.25          # émission de Blender -> Unreal : une surface blanche au soleil (10 lux sous 45 degrés) vaut 2,25 (voir ciel.py)


def log(*a):
    print("[materiaux]", *a, flush=True)
    unreal.log("[materiaux] " + " ".join(str(x) for x in a))


# ------------------------------------------------------------------ outils
def _png_uni(chemin, rgb, taille=4):
    """PNG uni (texture par défaut des paramètres) sans bibliothèque externe."""
    ligne = b"\x00" + bytes(rgb) * taille
    brut = ligne * taille

    def bloc(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    png = b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", taille, taille, 8, 2, 0, 0, 0)) + bloc(b"IDAT", zlib.compress(brut)) + bloc(b"IEND", b"")
    Path(chemin).parent.mkdir(parents=True, exist_ok=True)
    Path(chemin).write_bytes(png)


def puissance_de_deux(tex):
    """Une image dont les côtés ne sont pas des puissances de deux n'a ni niveaux réduits ni chargement progressif : elle reste entière en mémoire vidéo. On l'étire."""
    x, y = tex.blueprint_get_size_x(), tex.blueprint_get_size_y()
    if x & (x - 1) or y & (y - 1):
        tex.set_editor_property("power_of_two_mode", unreal.TexturePowerOfTwoSetting.STRETCH_TO_POWER_OF_TWO)
        tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
        tex.set_editor_property("never_stream", False)


def importe(fichier, dossier, nom, force=False, **reglages):
    """Importe une image (si absente ou `force`) et règle la texture. Rend le chemin d'asset."""
    chemin = f"{dossier}/{nom}"
    if force or not EAL.does_asset_exist(chemin):
        t = unreal.AssetImportTask()
        t.filename = str(fichier)
        t.destination_path = dossier
        t.destination_name = nom
        t.automated = True
        t.save = False
        t.replace_existing = True
        AT.import_asset_tasks([t])
    tex = unreal.load_asset(chemin)
    if tex is None:
        log("texture non importée :", fichier)
        return None
    for k, v in reglages.items():
        try:
            tex.set_editor_property(k, v)
        except Exception as e:
            log("réglage de texture ignoré :", nom, k, str(e)[:60])
    puissance_de_deux(tex)
    EAL.save_loaded_asset(tex)
    return chemin


TC = unreal.TextureCompressionSettings
REGL_COULEUR = dict(srgb=True, compression_settings=TC.TC_DEFAULT)
REGL_MASQUE = dict(srgb=False, compression_settings=TC.TC_MASKS)
REGL_MASQUE_PIECES = dict(srgb=False, compression_settings=TC.TC_MASKS, mip_gen_settings=unreal.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP, filter=unreal.TextureFilter.TF_DEFAULT)
REGL_RELIEF = dict(srgb=False, compression_settings=TC.TC_GRAYSCALE)                # cartes de déplacement : 8 bits non compressés (pas de blocs BC1 qui feraient des marches)
REGL_NORMALE = dict(srgb=False, compression_settings=TC.TC_NORMALMAP, flip_green_channel=True)       # Poly Haven : normales OpenGL


CUITES = PROJET.parent.parent / "out" / "vieux_carre" / "unreal" / "textures"
RELIEF_NANITE = ENV.get("VC_RELIEF_NANITE") == "1"        # déplacement Nanite (V13) : remplacé par la parallaxe du lot 2, qui se voit et ne coûte pas 8 ms


def textures_defaut():
    """T_Blanc (couleur), T_Masque (rugosité) et T_NormalePlate : valeurs des paramètres de texture quand il n'y a pas de photo."""
    tmp = PROJET / "Intermediate" / "VC_tex"
    for nom, rgb, regl in (("T_Blanc", (255, 255, 255), REGL_COULEUR), ("T_Masque", (255, 255, 255), REGL_MASQUE),
                           ("T_NormalePlate", (128, 128, 255), REGL_NORMALE), ("T_Gris", (128, 128, 128), REGL_RELIEF),
                           ("T_Usure", (128, 128, 128), dict(srgb=False, compression_settings=TC.TC_BC7))):      # remplacée par textures/usure/usure.png si elle est cuite
        f = tmp / (nom + ".png")
        if not f.exists():
            _png_uni(f, rgb)
        importe(f, TEXD, nom, **regl)
    return f"{TEXD}/T_Blanc", f"{TEXD}/T_Masque", f"{TEXD}/T_NormalePlate"


def textures_de_ville():
    """Les dossiers de assets/textures (photo.SIZE) : T_<nom>_C, _R, _N."""
    res = {}
    for nom in SIZE:
        if nom not in CORE and nom not in NOUVELLES_UTILES:
            continue
        d = ASSETS / "textures" / nom
        if not (d / "diff.jpg").exists():
            continue
        res[nom] = {"C": importe(d / "diff.jpg", TEXD, f"T_{nom}_C", **REGL_COULEUR),
                    "R": importe(d / "rough.jpg", TEXD, f"T_{nom}_R", **REGL_MASQUE),
                    "N": importe(d / "nor.jpg", TEXD, f"T_{nom}_N", **REGL_NORMALE)}
        paquet = CUITES / "paquet" / f"{nom}.png"             # lot 2 (22/12) : creux, rugosité et hauteur en une image (cuire_usure.py), même mémoire que la rugosité seule
        if paquet.exists():
            res[nom]["R"] = importe(paquet, TEXD, f"T_{nom}_P", **REGL_MASQUE)
            res[nom]["P"] = True
        d_ = d / "disp.jpg"                                   # V13 : vraie carte de déplacement de Poly Haven (blanc = haut), pour M_SurfaceRelief
        if RELIEF_NANITE and nom in RELIEF_TEX and d_.exists():
            res[nom]["H"] = importe(d_, TEXD, f"T_{nom}_D", **REGL_RELIEF)
    cuit = PROJET.parent.parent / "out" / "vieux_carre" / "unreal" / "textures" / "aggregate"       # unreal/scripts/cuire_gravillon.py : béton lavé de Jackson Square
    if (cuit / "diff.png").exists():
        res["gravillon"] = {"C": importe(cuit / "diff.png", TEXD, "T_gravillon_C", force=True, **REGL_COULEUR),
                            "R": importe(cuit / "rough.png", TEXD, "T_gravillon_R", **REGL_MASQUE),
                            "N": importe(cuit / "nor.png", TEXD, "T_gravillon_N", **REGL_NORMALE)}
    if (CUITES / "usure" / "usure.png").exists():
        importe(CUITES / "usure" / "usure.png", TEXD, "T_Usure", force=True, srgb=False, compression_settings=TC.TC_BC7)
    abri = PROJET.parent.parent / "out" / "vieux_carre" / "unreal" / "textures" / "abri" / "abri_vent.png"       # unreal/scripts/cuire_abri_vent.py : où les bâtiments coupent le vent
    if abri.exists():
        res["abri"] = {"M": importe(abri, TEXD, "T_AbriVent", force=True, **REGL_MASQUE, address_x=unreal.TextureAddress.TA_CLAMP, address_y=unreal.TextureAddress.TA_CLAMP)}
    pieces = PROJET.parent.parent / "out" / "vieux_carre" / "unreal" / "textures" / "pieces" / "atlas.png"        # unreal/scripts/cuire_pieces.py : murs, sols et plafonds des pièces derrière les vitres
    if pieces.exists():
        res["pieces"] = {"C": importe(pieces, TEXD, "T_pieces", force=True, **REGL_MASQUE_PIECES)}
    atlas = PROJET.parent.parent / "out" / "vieux_carre" / "unreal" / "textures" / "toiles" / "diff.png"        # unreal/scripts/cuire_toiles.py : 4 x 4 tableaux des peintres
    if atlas.exists():
        res["toiles"] = {"C": importe(atlas, TEXD, "T_toiles_C", **REGL_COULEUR)}
    return res


def nouveau(nom, deux_faces=True, blend=None, **props):
    """Matériau maître : recréé à chaque passage, mais le même asset (les instances et les maillages qui y renvoient restent valides)."""
    chemin = f"{MAT}/{nom}"
    if EAL.does_asset_exist(chemin):
        m = unreal.load_asset(chemin)
        MEL.delete_all_material_expressions(m)
    else:
        m = AT.create_asset(nom, MAT, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("two_sided", deux_faces)
    m.set_editor_property("blend_mode", blend or unreal.BlendMode.BLEND_OPAQUE)
    for prop in ("used_with_instanced_static_meshes", "used_with_nanite"):
        try:
            m.set_editor_property(prop, True)
        except Exception as e:
            log("propriété du matériau ignorée :", prop, e)
    for k, v in props.items():
        try:
            m.set_editor_property(k, v)
        except Exception as e:
            log("propriété du matériau ignorée :", k, str(e)[:60])
    return m


def fin(m):
    try:
        MEL.recompile_material(m)
    except Exception as e:
        log("matériau non compilé :", m.get_name(), str(e)[:80])
    EAL.save_loaded_asset(m)


def collection():
    """MPC_Ville : paramètres globaux (Nuit : 0 de jour, 1 de nuit)."""
    chemin = f"{MAT}/MPC_Ville"
    existe = EAL.does_asset_exist(chemin)
    c = unreal.load_asset(chemin) if existe else AT.create_asset("MPC_Ville", MAT, unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
    try:                                                         # Nuit (0 de jour, 1 de nuit) ; Humide (0 sec, 1 sol détrempé : flaques, de jour comme de nuit)
        ps = list(c.get_editor_property("scalar_parameters"))
        noms = [str(q.get_editor_property("parameter_name")) for q in ps]
        for nom in ("Nuit", "Humide"):
            if nom not in noms:
                p = unreal.CollectionScalarParameter()
                p.set_editor_property("parameter_name", nom)
                p.set_editor_property("default_value", 0.0)
                ps.append(p)
        if len(ps) != len(noms):
            c.set_editor_property("scalar_parameters", ps)
            EAL.save_loaded_asset(c)
    except Exception as e:
        log("MPC_Ville : paramètres non écrits :", e)
    return c


# ------------------------------------------------------------------ communs
def decode_col(g):
    """Couleur de sommet : valeur brute (`DecodeCol` 0, mesuré : l'import garde les valeurs linéaires de l'FBX) ou décodée de l'sRGB (`DecodeCol` 1)."""
    vc = g.colsommet()
    mode = g.sp("DecodeCol", 0.0, "Sommets")
    return g.custom("return lerp(C, lerp(pow(max((C + 0.055) / 1.055, 0.0), 2.4), C / 12.92, step(C, 0.04045)), M);", {"C": vc, "M": mode}, 3, "decode_Col")


def couleur_de_base(g, defaut=(0.5, 0.5, 0.5)):
    """Couleur des paramètres : Couleur x (Col si UseCol), ou teinte de la copie (`tint`, `tint2`)."""
    use_col = g.sp("UseCol", 0.0, "Couleur")
    a, b = g.sp("UseTint", 0.0, "Couleur"), g.sp("UseTint2", 0.0, "Couleur")
    couleur = g.vp("Couleur", defaut, "Couleur")
    colf = g.lerp((1, 1, 1), decode_col(g), use_col)
    tint, tint2 = g.inst3(0, (0.5, 0.5, 0.5)), g.inst3(3, (0.5, 0.5, 0.5))
    w = g.sat(1.0 - a - b)
    return couleur * colf * w + tint * a + tint2 * b


def patine(g, c, p, force):
    """Taches, coulures, pied de mur (materials.weather) ; p : position dans le monde (cm), force 0 à 1 (paramètre)."""
    blot = g.bruit(p, 0.45 / 100, 5)
    c = g.lerp(c, c * (0.62, 0.57, 0.5), g.ramp(blot, 0.32, 0.7, 0.0, 0.55) * force)
    streak = g.bruit(p * (2.6, 2.6, 0.12), 1.6 / 100, 5)
    c = g.lerp(c, c * (0.42, 0.38, 0.33), g.ramp(streak, 0.5, 0.74, 0.0, 0.62) * force)
    zm = p.z / 100.0
    foot = g.ramp(zm, 1.9, 0.1) * g.ramp(g.bruit(p, 1.7 / 100, 5), 0.3, 0.65)
    return g.lerp(c, (0.075, 0.07, 0.055), foot * 0.8 * force)



NUIT_FLAQUES = 0.85              # part de l'humidité du sol la nuit (MPC_Ville.Nuit) : flaques et caniveau mouillés (Humide = 1 : tout)


def mouille(g, p, nz=None):
    """Humidité du sol (paramètre Mouille de l'instance x max(MPC_Ville.Nuit, MPC_Ville.Humide)) : (wf, fq).
    wf, 0..1 : chaussée et trottoirs s'assombrissent et deviennent brillants (Lumen les fait refléter lampes et néons), plus fort par endroits.
    fq, 0..1 : flaques (plaques nettes de 1 à 3 m sur les surfaces horizontales, miroir sombre, creux de la photo aplani) ; leur étendue croît avec l'humidité
    (de nuit NUIT_FLAQUES, 0,85 depuis V3b, 0,6 avant : MPC_Ville.Humide = 1 les agrandit encore et les fait apparaître de jour)."""
    nuit = g.mpc(f"{MAT}/MPC_Ville", "Nuit")
    hum = g.mpc(f"{MAT}/MPC_Ville", "Humide")
    moui = g.sp("Mouille", 0.0, "Aspect")
    fl = g.ramp(g.bruit(p, 0.45 / 100, 4), 0.3, 0.62)
    wf = moui * g.mx(nuit, hum) * (0.7 + 0.3 * fl)
    quant = moui * g.mx(hum, nuit * NUIT_FLAQUES)
    g.quant = quant                                       # lu par M_Plaque (ruban d'eau du caniveau)
    if nz is None:
        return wf, 0.0
    pm = g.bruit(p, 0.3 / 100, 3) * 0.7 + g.bruit(p * (1.7, 1.7, 1.7), 0.6 / 100, 2) * 0.3
    plat = g.ramp(nz, 0.9, 0.98)
    fq = g.ss(0.66 - 0.16 * quant, 0.70 - 0.16 * quant, pm) * plat * g.ss(0.02, 0.1, quant)
    creux = g.sp("Creux", 0.0, "Aspect")                  # 1 : creux de la chaussée (nid-de-poule) : l'eau s'y rassemble toujours, avant les flaques de bruit
    return wf, g.mx(fq, creux * plat * g.ss(0.02, 0.1, quant))


# ------------------------------------------------------------------ parallaxe et usure (lot graphique 2, 22/12)
# Parallaxe : à moins de 9 m, la photo est décalée selon l'oeil d'après la hauteur (canal B de T_<nom>_P), en 8 pas : les joints se creusent sans géométrie. V : direction vers l'oeil dans le
# repère de la face ; Prof : profondeur en unités d'UV ; niveau de mip calculé d'après la distance (pas de dérivée dans la boucle).
CODE_PARALLAXE = """
float fondu = saturate((900.0 - Dist) / 400.0);
float prof = Prof * fondu;
if (prof < 0.00002) return UV;
float3 v = normalize(V);
float2 pas = -v.xy / max(abs(v.z), 0.28) * prof / 8.0;
float lod = clamp(log2(max(Dist * Ech * 0.018, 1.0)), 0.0, 6.0);
float2 u = UV;
float niv = 1.0, h = 1.0, hp = 1.0;
[loop] for (int i = 0; i < 9; i++)
{
  float2 q = Rot > 0.5 ? u.yx : u;
  hp = h;
  h = Tex.SampleLevel(TexSampler, q, lod).b;
  if (h >= niv) break;
  u += pas; niv -= 0.125;
}
float ecart = h - niv, avant = (niv + 0.125) - hp;
return u - pas * saturate(ecart / max(ecart + avant, 0.0001)) * (niv < 0.999 ? 1.0 : 0.0);
"""

# Usure en couches, d'après trois lectures de T_Usure (S1 : 9 m, S2 : 2,3 m, S3 : 41 m). Murs (F) : teinte qui varie d'un bâtiment à l'autre, taches, reprises d'enduit, coulures, pied de mur
# humide et sa ligne de sel, enduit tombé (liseré de chaux, puis brique B2, ombre du bord). Sols (Sol) : grandes nuances, poussière, points noirs. La brillance suit chaque couche.
CODE_USURE = """
float ver = 1.0 - smoothstep(0.5, 0.8, abs(Nz));
float hz = P.z * 0.01;
float3 c = C; float r = Rg;
if (F > 0.001)
{
  float3 teinte = lerp(float3(0.94, 0.98, 1.05), float3(1.06, 1.0, 0.91), smoothstep(0.15, 0.85, S3.r));
  c *= lerp(1.0, teinte * lerp(0.88, 1.08, S3.g), F * 0.8);
  c *= lerp(1.0, float3(0.66, 0.61, 0.54), smoothstep(0.55, 0.95, S1.r * 0.6 + S2.g * 0.4) * 0.6 * F);
  float reprise = smoothstep(0.86, 0.872, S1.a + (S2.g - 0.5) * 0.02) * ver;
  c = lerp(c, c * 1.14 + 0.01, reprise * 0.7 * F); r = lerp(r, 0.8, reprise * 0.5 * F);
  float coule = smoothstep(0.64, 0.92, S2.b * 0.45 + S1.b * 0.55) * ver;
  c *= lerp(1.0, float3(0.5, 0.46, 0.4), coule * (0.12 + 0.5 * smoothstep(0.35, 0.8, S1.r * 0.5 + S3.g * 0.5)) * F);
  float hh = hz - 0.16 + (S1.g - 0.5) * 1.1 + (S2.g - 0.5) * 0.35;
  float pied = (1.0 - smoothstep(0.05, 1.15, hh)) * ver;
  c = lerp(c, c * float3(0.36, 0.36, 0.27) + float3(0.008, 0.01, 0.004), pied * (0.25 + 0.45 * smoothstep(0.3, 0.75, S3.g)) * F);
  float sel = exp(-pow((hh - 1.2) / 0.1, 2.0)) * smoothstep(0.4, 0.8, S2.r) * ver;
  c = lerp(c, 0.55, sel * 0.2 * F);
  r = saturate(lerp(r, 0.6, pied * 0.5 * F) + (S2.g - 0.5) * 0.2 * F);
}
if (Ecl > 0.001)
{
  float n = S1.a * 0.42 + S1.g * 0.25 + S2.r * 0.2 + S2.g * 0.13 + (1.0 - saturate(hz / 5.0)) * 0.05 + (S3.r - 0.55) * 0.22;
  float chute = smoothstep(Seuil, Seuil + 0.005, n) * Ecl;
  float chaux = smoothstep(Seuil - 0.02, Seuil - 0.014, n) * Ecl * (1.0 - chute);
  c = lerp(c, float3(0.52, 0.49, 0.43) * (0.8 + 0.4 * S2.g), chaux * 0.8);
  c = lerp(c, B2 * (1.0 - 0.6 * (1.0 - smoothstep(Seuil + 0.004, Seuil + 0.022, n))), chute);
  r = lerp(r, 0.92, max(chute, chaux));
}
if (Sol > 0.001)
{
  c *= lerp(1.0, lerp(0.7, 1.2, S1.r) * lerp(0.86, 1.1, S3.r), Sol);
  c = lerp(c, float3(0.2, 0.18, 0.15), smoothstep(0.62, 0.95, S2.r * 0.5 + S1.g * 0.5) * 0.3 * Sol);
  c *= lerp(1.0, 0.55, smoothstep(0.975, 0.985, S2.g) * Sol * 0.7);
  r = saturate(r + (S1.g - 0.55) * 0.3 * Sol);
}
return float4(c, r);
"""


def lit_usure(g, uv):
    """Les quatre canaux de T_Usure (0 à 1, répartis uniformément)."""
    e = g.tex("TexUsure", f"{TEXD}/T_Usure", "lin", uv=uv, groupe="Usure")
    return X(g, e.e, "RGBA")


def uv_monde(g, p, nz):
    """Mètres du monde à plat sur la face : (x + y, -z) sur un mur, (x, y) sur un sol (les rues du quartier suivent les axes)."""
    return g.custom("float3 m = P * 0.01; return abs(Nz) > 0.7 ? m.xy : float2(m.x + m.y, -m.z);", {"P": p, "Nz": nz}, 2, "uv_monde")


def mouille_cuite(g, s1, s3, nz):
    """Comme `mouille`, d'après T_Usure : le jour (`Humide` seul) les flaques restent mais la chaussée sèche presque ; la nuit tout luit."""
    nuit, hum = g.mpc(f"{MAT}/MPC_Ville", "Nuit"), g.mpc(f"{MAT}/MPC_Ville", "Humide")
    moui, creux = g.sp("Mouille", 0.0, "Aspect"), g.sp("Creux", 0.0, "Aspect")
    return g.custom("float q = M * max(Hum, Nuit * %.3f); float plat = smoothstep(0.9, 0.98, Nz);\n"
                    "float wf = M * max(Nuit, Hum * Hum) * (0.7 + 0.3 * smoothstep(0.2, 0.8, S1.g));\n"
                    "float n = S1.r * 0.7 + S3.r * 0.3, bas = 0.93 - 0.16 * q;\n"
                    "float fq = max(smoothstep(bas, bas + 0.035, n), Creux) * plat * smoothstep(0.02, 0.1, q);\n"
                    "float bord = smoothstep(bas - 0.12, bas, n) * plat * smoothstep(0.02, 0.1, q);\n"
                    "return float3(max(wf, bord * 0.75), fq, q);" % NUIT_FLAQUES, {"Nuit": nuit, "Hum": hum, "M": moui, "Creux": creux, "S1": s1, "S3": s3, "Nz": nz}, 3, "mouille")


# ------------------------------------------------------------------ M_Surface
FONDU_DEBUT, FONDU_FIN = 4.0, 1.0   # pixels : amplitude maximale du déplacement à l'écran au début et à la fin du fondu
MAG_RELIEF = 3.0                  # cm : déplacement Nanite maximal déclaré aux matériaux de relief (la profondeur de chaque instance est un paramètre, en cm)


def regle_tessellation(m, magnitude):
    """Déplacement Nanite (V13) : `enable_tessellation` n'est pas dans dir() (propriété sans BlueprintReadWrite) mais set_editor_property la trouve ;
    sans elle la broche Displacement est ignorée (c'était la cause du « pas d'effet visible » de V3). Centre 1 : le dessus des briques, dalles et tuiles reste
    à la surface du maillage (le déplacement ne va que vers l'intérieur : rien ne crève les objets posés, collisions inchangées). Fondu : le déplacement
    s'éteint quand son amplitude maximale passe de FONDU_DEBUT à FONDU_FIN pixels à l'écran (de loin, la façade ne change pas)."""
    for k, v in (("enable_tessellation", True), ("enable_displacement_fade", True)):
        try:
            m.set_editor_property(k, v)
        except Exception as e:
            log("  ", k, "refusée :", str(e)[:80])
    try:
        ds = m.get_editor_property("displacement_scaling")
        ds.set_editor_property("magnitude", float(magnitude))
        ds.set_editor_property("center", 1.0)
        m.set_editor_property("displacement_scaling", ds)
        fr = m.get_editor_property("displacement_fade_range")
        fr.set_editor_property("start_size_pixels", FONDU_DEBUT)
        fr.set_editor_property("end_size_pixels", FONDU_FIN)
        m.set_editor_property("displacement_fade_range", fr)
    except Exception as e:
        log("   displacement_scaling refusée :", str(e)[:80])
    log("relief", m.get_name(), ": tessellation", m.get_editor_property("enable_tessellation"), "centre", m.get_editor_property("displacement_scaling").get_editor_property("center"))


def maitre_surface(tb, tm, tn, nom="M_Surface", vent=False, relief=False):
    if vent:
        m = nouveau(nom, max_world_position_offset_displacement=vent_vegetal.SOUS_PLAFOND_CM + 10.0)
    else:
        m = nouveau(nom)
    relief = relief and RELIEF_NANITE
    if relief:
        regle_tessellation(m, MAG_RELIEF)
    elif nom == "M_SurfaceRelief":
        m.set_editor_property("enable_tessellation", False)
    relief_nanite = relief
    g = Graphe(m)
    echelle = g.sp("Echelle", 0.5, "Photo")
    rot = g.sp("Rot90", 0.0, "Photo")
    use_tex = g.sp("UseTex", 0.0, "Photo")
    tint_mode = g.sp("TintMode", 1.0, "Photo")
    ech2 = g.sp("Echelle2", 1.0, "Photo2")
    eclats = g.sp("Eclats", 0.0, "Photo2")
    macro = g.sp("Macro", 0.0, "Photo2")
    ech3 = g.sp("Echelle3", 0.2, "Photo3")
    macro3 = g.sp("Macro3", 0.0, "Photo3")
    seuil_eclats = g.sp("SeuilEclats", 0.69, "Photo2")
    relief = g.sp("Relief", 1.0, "Photo")
    pat = g.sp("Patine", 0.0, "Aspect")
    var = g.sp("Variation", 0.0, "Aspect")
    var_ech = g.sp("EchelleVariation", 0.3, "Aspect")
    rug = g.sp("Rugosite", 0.6, "Aspect")
    metal = g.sp("Metal", 0.0, "Aspect")
    emis = g.vp("Emission", (0, 0, 0), "Aspect")
    pw = g.poswm()                                       # WorldUV = 1 : la photo est posée sur le monde (x, y en mètres) : sols plats dont les UV ne sont pas en mètres (allées de Jackson Square)
    uv0 = g.lerp(g.uv(), g.app(pw.r, pw.g_) / 100.0, g.sp("WorldUV", 0.0, "Photo"))
    uvs = uv0 * echelle
    p = g.poswm()
    nz = X(g, g.n("VertexNormalWS")).z
    tv = g.n("Transform", transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD, transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    g.lie(X(g, g.n("CameraVectorWS")), tv, "")
    carte = X(g, g.n("TextureObjectParameter", parameter_name="TexR", texture=unreal.load_asset(tm), sampler_type=SAMPLEURS["masks"], group="Textures"))
    uvs = g.custom(CODE_PARALLAXE, {"UV": uvs, "V": X(g, tv), "Dist": X(g, g.n(unreal.MaterialExpressionPixelDepth)), "Ech": echelle, "Rot": rot,
                                    "Prof": g.sp("Parallaxe", 0.0, "Photo") * 0.01 * echelle, "Tex": carte}, 2, "parallaxe")
    uvr = g.lerp(uvs, g.app(uvs.g_, uvs.r), rot)
    tc = g.tex("TexC", tb, "color", uv=uvr)
    tcm = g.tex("TexC", tb, "color", uv=(0.5, 0.5), mip=11)
    tr = g.tex("TexR", tm, "masks", uv=uvr)
    tn_ = g.tex("TexN", tn, "normal", uv=uvr)
    uv2 = uv0 * ech2
    tc2 = g.tex("TexC2", tb, "color", uv=uv2, groupe="Photo2")
    tc2m = g.tex("TexC2", tb, "color", uv=(0.5, 0.5), mip=11, groupe="Photo2")
    alb = g.lerp(tc, tc / g.mx(tcm, 0.02), tint_mode)
    cavite = g.lerp(1.0, tr.r, g.sp("Cavite", 0.0, "Photo") * use_tex)
    alb = alb * cavite
    alb = g.lerp((1, 1, 1), alb, g.sp("Contraste", 1.0, "Photo"))             # brique : joints et briques brûlées moins tranchés
    alb = g.lerp((1, 1, 1), alb, use_tex)
    alb = alb * g.lerp((1, 1, 1), tc2 / g.mx(tc2m, 0.02), macro)
    tc3 = g.tex("TexC3", tb, "color", uv=uv0 * ech3, groupe="Photo3")            # V8 : grandes taches d'une photo (de moyenne 1) à l'échelle de la façade, contre la répétition du motif
    tc3m = g.tex("TexC3", tb, "color", uv=(0.5, 0.5), mip=11, groupe="Photo3")
    alb = alb * g.lerp((1, 1, 1), tc3 / g.mx(tc3m, 0.02), macro3)
    c = alb * couleur_de_base(g)
    um = uv_monde(g, p, nz)
    s1, s2, s3 = lit_usure(g, um / 9.0), lit_usure(g, um / 2.3 + (0.37, 0.61)), lit_usure(g, um / 41.0)
    sv = g.tex("TexUsure", f"{TEXD}/T_Usure", "lin", uv=um * var_ech * 0.25, groupe="Usure")
    c = c * (1.0 + var * (sv.r - 0.5))
    rug0 = g.lerp(rug, tr.g_, use_tex)
    us = g.custom(CODE_USURE, {"C": c, "Rg": rug0, "P": p, "Nz": nz, "F": pat, "Ecl": eclats, "Seuil": seuil_eclats, "Sol": g.sp("Sol", 0.0, "Aspect"), "B2": tc2,
                               "S1": s1, "S2": s2, "S3": s3}, 4, "usure")
    c = us.rgb * g.vp("Chaud", (1.0, 1.0, 1.0), "Couleur")             # correction de teinte des façades (ocres un peu verts dans Unreal : le ciel bleu éclaire l'ombre)
    eau = mouille_cuite(g, s1, s3, nz)
    wf, fq = eau.r, eau.g_
    wm = film = 0.0
    rides = None
    if not vent:                                                       # météo (meteo.py) : M_SurfaceVent lit déjà deux collections de paramètres, le maximum
        dist = X(g, g.n(unreal.MaterialExpressionPixelDepth))
        me = meteo.mouille(g, p, X(g, g.n("VertexNormalWS")), f"{TEXD}/T_Usure", dist)
        wm, film = me.r, me.g_
        wf, fq = g.mx(wf * me.b, me.a * 0.85), fq * me.b               # sec sous les galeries, toits et marches mouillés
        rides = meteo.ronds(g, p, nz, g.mx(fq, wf * 0.35), dist)
    g.sortie("base", c * g.lerp(1.0, 0.45, wf) * g.lerp(1.0, 0.42, fq) * g.lerp(1.0, 0.48, wm))
    g.sortie("rug", g.lerp(g.lerp(g.lerp(g.lerp(g.sat(us.a), 0.07, wf), 0.025, fq), 0.3, g.k_(wm) * 0.75), 0.06, film))
    g.sortie("specular", 0.5 * cavite)
    g.sortie("metal", metal)
    g.sortie("emis", emis)
    nrm = g.norm(g.lerp(g.lerp((0, 0, 1), tn_, relief * use_tex), (0, 0, 1), fq * 0.92))
    if rides is not None:
        nrm = g.norm(nrm + g.app(rides, 0.0))
    g.sortie("normal", nrm)
    if vent:
        g.sortie("wpo", vent_vegetal.noeud_pendule(g))
    if relief_nanite:
        th = g.tex("TexH", f"{TEXD}/T_Gris", "gris", uv=uvr)               # vraie carte de déplacement (disp.jpg de Poly Haven, V13)
        haut, bas = g.sp("DispHaut", 0.9, "Relief"), g.sp("DispBas", 0.5, "Relief")
        creux = g.sat((haut - th.r) / g.mx(haut - bas, 0.05))              # 0 : dessus de la brique, de la dalle ou de la tuile ; 1 : le fond du joint
        g.sortie("disp", 1.0 - creux * (g.sp("Profondeur", 1.5, "Relief") / MAG_RELIEF))      # centre 1 : jamais au-dessus de la surface du maillage ; Profondeur en cm
    fin(m)
    return m


# ------------------------------------------------------------------ M_BoisPeint
def maitre_bois_peint(tb, tm, tn):
    m = nouveau("M_BoisPeint")
    g = Graphe(m)
    p = g.poswm()
    use_tex = g.sp("UseTex", 0.0, "Photo")                       # V8 : peinture écaillée photographiée (wood_peeling_paint_weathered), UV planaires en mètres comme blender/photo.py
    uvp = g.uv() * g.sp("Echelle", 1.25, "Photo")
    tcp = g.tex("TexC", tb, "color", uv=uvp)
    trp = g.tex("TexR", tm, "masks", uv=uvp)
    tnp = g.tex("TexN", tn, "normal", uv=uvp)
    rnd = g.inst1(6, 0.5)
    base = g.inst3(0, (0.3, 0.45, 0.35))
    r2 = g.frac(rnd * 41.77)
    age = g.frac(rnd * 23.9) * 0.6 + 0.4
    peint = base * (g.frac(rnd * 7.13) * 0.36 + 0.84)
    chalk = g.ramp(g.bruit(p * (1, 1, 0.6), 1.7 / 100, 4), 0.35, 0.75) * (r2 * 0.6 + 0.4) * g.ramp(p.z / 100.0, 0.0, 7.0, 0.35, 1.0)
    peint = g.lerp(peint, peint * 0.55 + (0.2, 0.2, 0.19), chalk * 0.3)
    op = g.n("ObjectPositionWS")
    zloc = (p.z - X(g, op).z) / 100.0
    pied = g.ramp(zloc, 0.5, 0.02)
    besoin = pied * 0.35 + g.bruit(p * (1, 1, 0.8), 3.1 / 100, 5) * 0.4
    peel = g.ramp(besoin + g.bruit(p, 38 / 100, 4) * 0.4, 0.55, 0.72) * age
    bois = g.lerp((0.15, 0.13, 0.105), (0.3, 0.27, 0.225), g.ramp(g.bruit(p * (45, 45, 3), 7 / 100, 4), 0.3, 0.7))
    nu = tcp.r - tcp.b                                           # plaques mises à nu de la photo : orange sur peinture sombre
    nu = g.ramp(nu, 0.04, 0.16) * g.ramp(g.bruit(p, 1.6 / 100, 4) + pied * 0.35, 0.5, 0.68)      # écaillée par endroits (surtout en bas), pas sur toute la porte
    peel = g.lerp(peel, nu * age * age, use_tex)                 # avec la photo, seules ses plaques nues écaillent (le calcul par bruit ne sert plus : il ternissait toute la persienne)
    bois = g.lerp(bois, g.lerp(bois, tcp * 0.9, 0.7), use_tex)
    g.sortie("base", g.lerp(peint, bois, peel))
    rug0 = (1.0 - peel) * (chalk * 0.2 + 0.48) + peel * 0.88
    g.sortie("rug", g.lerp(rug0, g.lerp(rug0, trp.g_, 0.3), use_tex))
    g.sortie("metal", 0.0)
    # pas de sortie « normal » : les UV des persiennes n'ont pas de repère de tangentes fiable (la photo les éclaircissait comme une toile) ; le relief reste un effet de rugosité
    fin(m)
    return m


# ------------------------------------------------------------------ M_Plaque
def rr_c(g, u, v):
    """Distance au centre d'un disque UV de rayon 1 (u, v bruts de Blender, de -1 à 1)."""
    return g.sqrt(u * u + v * v)


def maitre_plaque():
    m = nouveau("M_Plaque", blend=unreal.BlendMode.BLEND_MASKED)
    g = Graphe(m)
    p = g.poswm()
    uv = g.uv()
    u, v = uv.r, 1.0 - uv.g_                              # V de Blender (l'import FBX inverse V)
    W = {k: g.sp("W" + k, 0.0, "Masque") for k in ("Coul", "Pied", "Sel", "Gout", "Trace", "Huile", "Base", "Trait", "Toit", "ToitC")}
    amax = g.sp("Amax", 1.0, "Masque")
    chute = g.sp("Chute", 0.6, "Masque")

    def b(pos_k, scale, niv=3):
        return g.bruit(p * pos_k, scale / 100, niv)

    # coulure (sal_coul, sal_rouille)
    e = 1.0 - g.abs(u * 2.0 - 1.0)
    e = e + (b((14, 14, 1.2), 1.0) - 0.5) * 0.75
    across = g.ramp(e, 0.16, 0.6)
    fil = g.ramp(b((5.5, 5.5, 0.22), 1.8), 0.28, 0.72, 0.72, 1.0)
    t = 1.0 - v
    tt = t + (b((3, 3, 1.4), 1.0) - 0.5) * 0.4
    # ramp(tt, 0.02, chute) avec chute variable : smoothstep(0.02, chute, tt)
    along = g.ss(0.02, chute, tt) * g.ramp(t, 0.0, 0.14)
    along = along * (t * 0.7 + 0.3)
    gust = g.ramp(g.bruit(p, 0.7 / 100, 2), 0.2, 0.8, 0.8, 1.0)
    a_coul = across * fil * along * gust * amax
    # humidité du pied (sal_pied)
    wave, fine = b((3.2, 3.2, 2.0), 1.0, 4), b((16, 16, 9), 1.0)
    x = v - ((wave - 0.5) * 0.5 + (fine - 0.5) * 0.22)
    top = g.ramp(x, 0.5, 0.82, 1.0, 0.0)
    patch = g.ramp(b((1.1, 1.1, 1.0), 1.0), 0.22, 0.7, 0.4, 1.0)
    a_pied = top * patch * ((1.0 - v) * 0.28 + 0.72) * amax
    # efflorescence (sal_sel)
    band = g.ramp(v, 0.0, 0.18) * g.ramp(v, 0.3, 1.0, 1.0, 0.0)
    grain = g.ramp(b((70, 70, 45), 1.0), 0.46, 0.68, 0.3, 1.0)
    a_sel = band * grain * g.ramp(b((2.2, 2.2, 1.6), 1.0), 0.42, 0.64) * amax

    def fray(val, amp, echelle):
        return val + (g.bruit(p, echelle / 100, 4) - 0.5) * amp

    def patchy(echelle, lo, hi):
        return g.ramp(g.bruit(p, echelle / 100, 3), 0.3, 0.7, lo, hi)
    a_gout = g.ramp(fray(v, 0.9, 5.0), 0.1, 0.8) * (patchy(0.35, 0.55, 1.0) * 0.88)
    a_trace = g.ramp(1.0 - g.abs(v * 2.0 - 1.0), 0.0, 0.75) * (patchy(0.5, 0.1, 0.8) * 0.55)
    rr = g.sqrt((u - 0.5) * (u - 0.5) + (v - 0.5) * (v - 0.5))
    a_huile = g.ramp(fray(1.0 - rr * 2.0, 0.8, 4.0), 0.05, 0.6) * 0.7
    a_base = g.ramp(fray(v, 0.8, 7.0), 0.1, 0.95) * (patchy(0.5, 0.4, 1.0) * 0.75)
    a_trait = g.ramp(g.bruit(p, 3.0 / 100, 6) + g.bruit(p, 0.5 / 100, 3) * 0.35, 0.5, 0.66, 0.12, 0.92)
    # mousse des pans (veg_toit : u = intensité de la plaque, v = distance à l'égout) et voile autour d'une cheminée (veg_toit_c : disque de rayon 1)
    edge = g.ramp(v, 3.2, 0.1)
    low, fine, big = b((1.2, 1.2, 1.2), 1.0, 5), b((16, 16, 16), 1.0), b((0.35, 0.35, 0.35), 1.0)
    x_t = (edge * (0.24 + u * 0.5) + (low - 0.5) * 1.1) + ((fine - 0.5) * 0.25 + (big - 0.5) * 0.9)
    a_toit = g.ramp(x_t, 0.26, 0.5) * 0.9
    x_c = (1.0 - rr_c(g, u, v)) + ((b((1.4, 1.4, 1.4), 1.0, 5) - 0.5) * 0.7 + (fine - 0.5) * 0.2)
    a_toitc = g.ramp(x_c, 0.3, 0.62) * 0.9
    # caniveau mouillé (w_gut) : un ruban d'eau le long de la bordure (v = 1 à la bordure, 0 à 35 cm), de 8 à 33 cm de large d'après un bruit lent, qui s'élargit avec l'humidité
    wf, _fq = mouille(g, p)
    q = g.quant * W["Gout"]
    larg = 0.22 + 0.72 * g.ss(0.3, 0.7, g.bruit(p, 1.1 / 100, 3))
    prof = (1.0 - v) + (g.bruit(p, 0.12 / 100, 3) - 0.5) * 0.3                 # distance à la bordure (0 à 1), bord irrégulier
    ruban = g.ss(0.0, 0.1, larg * g.ss(0.02, 0.35, q) - prof) * g.ss(0.02, 0.1, q)
    a = (W["Toit"] * a_toit + W["ToitC"] * a_toitc + W["Coul"] * a_coul + W["Pied"] * a_pied + W["Sel"] * a_sel + W["Gout"] * a_gout + W["Trace"] * a_trace
         + W["Huile"] * a_huile + W["Base"] * a_base + W["Trait"] * a_trait)
    a = g.mx(g.sat(a), ruban)
    dur = g.sp("Dur", 0.0, "Masque")                     # 1 : bord franc (peinture au sol), sinon tramage des taches
    masque = g.custom("return H > 0.5 ? (A > 0.5 ? 1.0 : 0.0) : (A > frac(sin(dot(floor(Parameters.SvPosition.xy) + 7.31 * ResolvedView.StateFrameIndexMod8, float2(12.9898, 78.233))) * 43758.5453) ? 1.0 : 0.0);",
                      {"A": a, "H": dur}, 1, "tramage")
    g.sortie("masque", masque)
    base = couleur_de_base(g, (1, 1, 1))
    mousse = g.sp("Mousse", 0.0, "Aspect")
    # mousse verte, lichen gris-vert, rosettes de lichen orangé (blender/vegetal_mur.py::_moss_color), teintés par Col
    patch = b((1.6, 1.6, 1.6), 1.0)
    moss = g.lerp((0.010, 0.021, 0.006), (0.036, 0.054, 0.016), b((9, 9, 9), 1.0, 4))
    lich = g.lerp(moss, (0.13, 0.14, 0.1), g.ramp(b((3.3, 3.3, 3.3), 1.0), 0.45, 0.7, 0.0, 0.7))
    dots = g.ramp(b((38, 38, 38), 1.0, 2), 0.62, 0.7)
    orange = g.lerp(lich, (0.42, 0.25, 0.05), dots * g.ramp(b((2.2, 2.2, 2.2), 1.0, 2), 0.5, 0.65))
    col_m = g.lerp(orange, moss * (0.7, 0.85, 0.6), g.ramp(patch, 0.45, 0.6))
    g.sortie("base", g.lerp(base, col_m * g.lerp((1, 1, 1), decode_col(g), g.sp("UseCol", 0.0, "Couleur")), mousse) * g.lerp(1.0, 0.5, wf) * g.lerp(1.0, 0.6, ruban))
    g.sortie("rug", g.lerp(g.lerp(g.sp("Rugosite", 0.92, "Aspect"), 0.1, wf), 0.025, ruban))
    g.sortie("metal", 0.0)
    fin(m)
    return m


# ------------------------------------------------------------------ M_Vegetal
def maitre_vegetal(tb, tm):
    m = nouveau("M_Vegetal", blend=unreal.BlendMode.BLEND_MASKED, max_world_position_offset_displacement=vent_vegetal.FEUILLE_PLAFOND_CM + 5.0,
                shading_model=unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    g = Graphe(m)
    p = g.poswm()
    c1, c2 = g.vp("Couleur", (0.04, 0.09, 0.02), "Couleur"), g.vp("Couleur2", (0.1, 0.15, 0.04), "Couleur")
    # « hasard par îlot » de Blender : une teinte par feuille, d'après la position
    alea = g.bruit(p, 4.0 / 100, 2)
    base = g.lerp(c1, c2, alea)
    use_tex = g.sp("UseTex", 0.0, "Photo")
    use_masque = g.sp("UseMasque", 0.0, "Photo")
    echelle = g.sp("Echelle", 1.0, "Photo")
    uv = g.uv() * echelle
    # mip 0 imposé : la couleur et le masque d'une feuille Poly Haven sont une seule image à fond noir ; aux mips lointains la moyenne (feuilles + noir) passe sous le seuil
    # du masque et le houppier entier disparaît (chênes de la place Jackson vus de loin : troncs nus)
    tc = g.tex("TexC", tb, "color", uv=uv, mip=0)
    tcol = g.vp("Teinte", (1, 1, 1), "Photo")
    base = g.lerp(base, tc * tcol, use_tex)
    use_col = g.sp("UseCol", 0.0, "Couleur")
    base = base * g.lerp((1, 1, 1), decode_col(g), use_col)
    lum = g.mx(g.mx(tc.r, tc.g_), tc.b)
    g.sortie("masque", g.lerp(1.0, g.step(0.04, lum), use_masque))
    g.sortie("base", base)
    g.sortie("rug", g.sp("Rugosite", 0.45, "Aspect"))
    g.sortie("metal", 0.0)
    # transmission de la lumière par les feuilles (Blender : mélange translucide) : modèle « Two Sided Foliage », éclairé par le soleil et les lampes. L'ancienne version ajoutait une
    # émission fixe, qui faisait luire d'un vert acide les plantes à l'ombre des galeries (22/12).
    g.sortie("sss", base * g.sp("Translucence", 0.3, "Aspect") * (3.2, 2.9, 1.3))
    g.sortie("wpo", vent_vegetal.noeud_vegetal(g))                        # vent : feuillage seul (mouvement local et frémissement), voir vent_vegetal.py
    fin(m)
    return m


# ------------------------------------------------------------------ M_Emissif
def maitre_emissif(nom="M_Emissif", vent=False):
    """`vent` : M_EmissifVent, copie qui porte le décalage des sommets des enseignes et lanternes pendues (vent_vegetal.noeud_vent, VentType)."""
    m = nouveau(nom, max_world_position_offset_displacement=vent_vegetal.SOUS_PLAFOND_CM + 10.0) if vent else nouveau(nom)
    g = Graphe(m)
    nuit = g.mpc(f"{MAT}/MPC_Ville", "Nuit")
    ej, en = g.sp("EmJour", 0.0, "Emission"), g.sp("EmNuit", 0.0, "Emission")
    ecol = g.vp("EmCouleur", (1, 1, 1), "Emission")
    src_col, src_tint = g.sp("EmDeCol", 0.0, "Emission"), g.sp("EmDeTint", 0.0, "Emission")
    col = g.lerp(ecol, decode_col(g), src_col)
    col = g.lerp(col, g.inst3(0, (1, 1, 1)), src_tint)
    force = g.lerp(ej, en, nuit) * EM_UNITE
    g.sortie("emis", col * force)
    g.sortie("base", couleur_de_base(g, (0.5, 0.5, 0.5)))
    g.sortie("rug", g.sp("Rugosite", 0.3, "Aspect"))
    g.sortie("metal", g.sp("Metal", 0.0, "Aspect"))
    if vent:
        g.sortie("wpo", vent_vegetal.noeud_pendule(g))
    fin(m)
    return m


# ------------------------------------------------------------------ M_Vitrine (translucide)
def maitre_vitrine():
    m = nouveau("M_Vitrine", blend=unreal.BlendMode.BLEND_TRANSLUCENT, deux_faces=True)
    g = Graphe(m)
    fr = g.n("Fresnel", exponent=5.0, base_reflect_fraction=0.04)
    op = g.sat(X(g, fr) * 1.7 + 0.05) * g.sp("Opacite", 1.0, "Aspect") + g.sp("OpaciteMin", 0.0, "Aspect")
    g.sortie("opacite", g.sat(op))
    g.sortie("base", g.vp("Couleur", (0.02, 0.025, 0.03), "Couleur"))
    g.sortie("rug", g.sp("Rugosite", 0.03, "Aspect"))
    g.sortie("metal", 0.0)
    g.sortie("specular", 0.8)
    fin(m)
    return m




# ------------------------------------------------------------------ M_Carrosserie : peinture de voiture sous vernis
# Teinte de la copie, sous une couche de vernis lisse qui reflète la rue ; poussière au bas de caisse et sur les surfaces couchées, plus ou moins selon la voiture (rnd).
# Hauteur prise dans le monde : toutes les voitures sont posées à z = 0.
CODE_CARROSSERIE = ("float sale = 0.25 + 0.75 * frac(R * 7.31);\n"
                    "float bas = saturate(1.0 - P.z / 75.0);\n"
                    "return saturate(sale * (0.75 * bas * bas + 0.10 * saturate(Nz) * saturate(Nz)));\n")


def maitre_carrosserie():
    m = nouveau("M_Carrosserie", shading_model=unreal.MaterialShadingModel.MSM_CLEAR_COAT)
    g = Graphe(m)
    nz = X(g, g.n("VertexNormalWS")).z
    s = g.custom(CODE_CARROSSERIE, {"P": g.poswm(), "Nz": nz, "R": g.inst1(6, 0.5)}, 1, "poussiere") * g.sp("Poussiere", 1.0, "Aspect")
    g.sortie("base", g.lerp(couleur_de_base(g), (0.15, 0.13, 0.105), s))
    g.sortie("rug", g.lerp(g.sp("Rugosite", 0.42, "Aspect"), 0.9, s))
    g.sortie("metal", g.sp("Metal", 0.25, "Aspect") * (1.0 - s))
    g.sortie("specular", 0.5)
    g.sortie("vernis", 1.0 - s * 0.9)
    g.sortie("vernis_rug", g.lerp(g.sp("RugositeVernis", 0.04, "Aspect"), 0.5, s))
    fin(m)
    return m


# ------------------------------------------------------------------ M_Toile : tableaux des peintres
# Atlas 4 x 4 cuit dans Blender (cuire_toiles.py) à partir du matériau « toile ». Case = floor(16 x frac(Col.r + rnd x 0,7316)), comme la graine de Blender ;
# ligne 0 en haut. EmJour / EmNuit : « toilev » (tableaux de vitrine, éclairés) est un peu émissif, comme dans Blender.
CODE_TOILE = ("float s = frac(S + R * 0.7316);\nfloat c = min(floor(s * 16.0), 15.0);\nfloat iy = floor(c / 4.0);\nfloat ix = c - 4.0 * iy;\n"
              "float2 u = 0.012 + saturate(UV) * 0.976;\nreturn float2((ix + u.x) / 4.0, (iy + u.y) / 4.0);\n")


def maitre_toile(tb):
    m = nouveau("M_Toile")
    g = Graphe(m)
    uv = g.custom(CODE_TOILE, {"S": g.colsommet().r, "R": g.inst1(6, 0.5), "UV": g.uv()}, 2, "case_toile")
    tc = g.tex("Atlas", tb, "color", uv=uv)
    nuit = g.mpc(f"{MAT}/MPC_Ville", "Nuit")
    g.sortie("base", tc)
    g.sortie("emis", tc * (g.lerp(g.sp("EmJour", 0.0, "Emission"), g.sp("EmNuit", 0.0, "Emission"), nuit) * EM_UNITE))
    g.sortie("rug", g.sp("Rugosite", 0.5, "Aspect"))
    g.sortie("metal", 0.0)
    fin(m)
    return m


# ------------------------------------------------------------------ M_Verre : la pièce derrière la vitre
# Transposition de blender/materials.py (room, vitrage) : une boîte (murs, sol, plafond, 3 à 6 m de profondeur) derrière le quadrilatère UV 0..1 ;
# on lance un rayon de l'oeil vers la vitre, en repère du module (axes de Blender), et on garde la face touchée ; un meuble (seconde boîte) donne
# la parallaxe ; rideaux, stores et voilages devant. Tous les hasards viennent de la graine `rnd` de la copie. `Col` : largeur, hauteur, sol sous la
# vitre en mètres, divisés par 10 à l'export (les couleurs de sommet d'Unreal sont sur 8 bits, entre 0 et 1) ; `Boutique` = 1 pour le matériau `boutique`.
def _hex(h):
    r, g_, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
    f = lambda c: ((c + .055) / 1.055) ** 2.4 if c > .04045 else c / 12.92
    return f(r), f(g_), f(b)


def _arr(nom, hexes):
    return f"const float3 {nom}[{len(hexes)}] = {{" + ", ".join("float3(%.4f, %.4f, %.4f)" % _hex(h) for h in hexes) + "};\n"


MURS = ["#d8ccb0", "#c9b48c", "#a9bda4", "#97aabd", "#cf9b78", "#e8e2d4", "#b8707f", "#cfae5a", "#7f9792", "#dcc67e"]
BOIS = ["#4a2c1a", "#6b4426", "#2e1c12", "#8a5a34", "#3b2a1c"]
TISSUS = ["#8c2f39", "#2f4a6a", "#5a6f4a", "#b08a4a", "#6a3a5a", "#9a9a8f", "#c9b79a", "#3b3b44"]
LIVRES = ["#7a1f24", "#1f3a5a", "#2f5a35", "#b98a3a", "#e6dfcf", "#4a2a5a", "#c96a3a", "#23332c", "#8c8c84", "#a83a4a"]
TABLEAUX = ["#3a5a7a", "#7a4a2a", "#6a7a4a", "#a85a3a", "#2a3a4a", "#c9b47a"]
ACCENTS = ["#3b5a42", "#6b2a30", "#2e3f5f", "#5a3a22", "#b08a3a", "#b57a80", "#8a9a78", "#d8c58a"]
RIDEAUX = ["#e0d6c0", "#7a2a30", "#2a3f63", "#4d6b48", "#b9944a", "#d8d4c8", "#8a4a2a", "#5a4a66"]
STORES = ["#e6dec8", "#d9cfb4", "#c9cdbf", "#e8e4da"]
CLES = [53, 54, 55, 56, 57, 58, 59, 1, 2, 3, 4, 10, 11, 12, 13, 14, 20, 21, 24, 27, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 44, 45, 48, 49, 50, 51, 52]


def _h(k):
    """Hasard h(k) de materials.room, d'après la graine S."""
    return "frac((S + %.5f) * %.4f)" % (0.0731 * (k + 1), 17.31 + 29.73 * k + 0.37 * k * k)


PRELUDE = ("float S = Seed > 0.000001 ? Seed : frac(sin(dot(floor(WP.xyz / 80.0), float3(12.9898, 78.233, 37.719))) * 43758.5453);\n"
           "bool shop = Shop > 0.5;\n"
           "float W = CWi.x * 10.0, Hh = CWi.y * 10.0, F = CWi.z * 10.0;\n"
           "bool d0 = (W > 9.0 || (W < 1.03 && Hh < 1.03 && F < 1.03)) && !shop;\n"
           "W = d0 ? 1.2 : W; Hh = d0 ? 2.0 : Hh; F = d0 ? 0.9 : F;\n"
           "float U = UVb.x, V = UVb.y;\n" + "".join(f"float h{k} = {_h(k)};\n" for k in CLES))

BLOC_RIDEAUX = (_arr("RID", RIDEAUX) + _arr("STO", STORES) + """
float hc = h10;
float t_open = hc < 0.30 ? 1.0 : 0.0;
float t_sheer = (hc >= 0.30 && hc < 0.50) ? 1.0 : 0.0;
float t_closed = (hc >= 0.50 && hc < 0.58) ? 1.0 : 0.0;
float t_roll = (hc >= 0.58 && hc < 0.70) ? 1.0 : 0.0;
float t_ven = (hc >= 0.70 && hc < 0.78) ? 1.0 : 0.0;
float t_cafe = (hc >= 0.78 && hc < 0.84) ? 1.0 : 0.0;
float t_combo = (hc >= 0.84 && hc < 0.92) ? 1.0 : 0.0;
float sw = 0.11 + h11 * 0.1;
float sides = abs(U - 0.5) > (0.5 - sw) ? 1.0 : 0.0;
float cov_o = max(max((t_open + t_combo) * sides, t_closed), t_cafe * (V < 0.42 ? 1.0 : 0.0));
float lvl = 0.25 + h12 * 0.72;
float slat = lerp(t_ven, 1.0, frac(V * Hh * 24.0) > 0.2 ? 1.0 : 0.0);
float cov_b = (t_roll + t_ven) * (V > 1.0 - lvl ? 1.0 : 0.0) * slat;
float fold = (sin(U * W * 24.0 + h13 * 6.0 + sin(V * 5.0 + h14 * 9.0) * 0.6) * 0.5 + 0.5) * (0.78 + 0.22 * sin(U * W * 57.0 + V * 3.0)) * 0.75 + 0.2;
float cov_s = (t_sheer * 0.72 + t_combo * 0.62) * (0.8 + fold * 0.2);
float A1 = max(cov_o, cov_b);
float A = A1 + (1.0 - A1) * cov_s;
float3 cc = RID[min(7, (int)(h13 * 8.0))];
cc = lerp(cc, dot(cc, float3(0.3, 0.59, 0.11)).xxx, 0.3);
float3 bc = STO[min(3, (int)(h14 * 4.0))];
float3 colO = cov_b > 0.5 ? bc : (cov_o > 0.5 ? cc : bc);
colO = cov_o > 0.5 ? cc * (0.42 + fold * 0.95) * (1.12 - V * 0.3) : colO;
float3 sc = float3(0.82, 0.8, 0.74);
float ws = (1.0 - A1) * cov_s / max(A, 0.001);
float3 Cl = lerp(colO, sc, ws);
""")

CODE_RIDEAUX = PRELUDE + BLOC_RIDEAUX + "return float4(Cl * A, A);\n"

BLOC_PIECE = (_arr("ACC", ACCENTS) + _arr("MUR", MURS) + _arr("BOI", BOIS) + _arr("TIS", TISSUS) + _arr("LIV", LIVRES) + _arr("TAB", TABLEAUX) + """
const float3 LAM[5] = {float3(1.0, 0.62, 0.27), float3(1.0, 0.5, 0.18), float3(1.0, 0.72, 0.42), float3(1.0, 0.82, 0.58), float3(1.0, 0.44, 0.14)};
const float3 ECR[5] = {float3(0.8, 0.6, 0.9), float3(1.0, 0.75, 0.55), float3(0.75, 0.55, 1.0), float3(1.0, 0.88, 0.7), float3(0.85, 0.85, 0.7)};     // écrans : tons chauds et violets (le bleu-cyan éclairait les murs voisins par Lumen)
const float3 LAMB[4] = {float3(0.78, 0.76, 0.69), float3(0.07, 0.025, 0.01), float3(0.028, 0.07, 0.04), float3(0.04, 0.05, 0.09)};
float3 wood = BOI[min(4, (int)(h44 * 5.0))];
float3 fabric = TIS[min(7, (int)(h45 * 8.0))];
float Lm = shop ? 0.0 : 0.35 + h1 * 1.9;
float Rm = shop ? 0.0 : 0.35 + h2 * 1.9;
float xmin = -Lm, xmax = W + Rm;
float zf = shop ? 0.0 : -F;
float zc = shop ? Hh : max(zf + 2.65 + h3 * 0.85, Hh + 0.25);
float Dp = shop ? 3.4 + h4 * 2.6 : 3.0 + h4 * 2.2;
float wl = xmax - xmin, RH = zc - zf;
float3 d = normalize(D);
float dx = d.x, dy = d.y, dz = d.z;
float Px = U * W, Pz = V * Hh;
float sdx = max(abs(dx), 0.0001) * (dx > 0.0 ? 1.0 : -1.0);
float sdy = max(abs(dy), 0.0001) * (dy > 0.0 ? 1.0 : -1.0);
float sdz = max(abs(dz), 0.0001) * (dz > 0.0 ? 1.0 : -1.0);
float tx = ((dx > 0.0 ? xmax : xmin) - Px) / sdx;
float ty = (dy > 0.0 ? Dp : -0.4) / sdy;
float tz = ((dz > 0.0 ? zc : zf) - Pz) / sdz;
float t = min(tx, min(ty, tz));
float isX = (tx < ty && tx < tz) ? 1.0 : 0.0;
float isZ = (isX < 0.5 && tz < ty) ? 1.0 : 0.0;
float isY = 1.0 - isX - isZ;
float flo = (isZ > 0.5 && dz < 0.0) ? 1.0 : 0.0;
float cei = (isZ > 0.5 && dz > 0.0) ? 1.0 : 0.0;
float Hx = Px + dx * t, Hy = dy * t, Hz = Pz + dz * t;
float a0 = isX > 0.5 ? Hy : Hx - xmin;
float b = isZ > 0.5 ? Hy : Hz - zf;
float wlen = isX > 0.5 ? Dp : wl;
float ft = floor(h40 * 6.0);
float3 dm = ft < 0.5 ? float3(1.1, 2.0, 0.6) : (ft < 1.5 ? float3(1.9, 0.85, 0.9) : (ft < 2.5 ? float3(1.5, 0.55, 2.0) : (ft < 3.5 ? float3(1.4, 0.95, 0.5) : (ft < 4.5 ? float3(0.0, 0.0, 0.0) : float3(1.3, 2.1, 0.35)))));
float fw = dm.x, fh = dm.y, fd = dm.z;
float by1 = Dp - 0.05, by0 = by1 - fd;
float bxc = xmin + wl * (0.2 + h41 * 0.6);
float bx0 = max(xmin, bxc - fw * 0.5), bx1 = min(xmax, bxc + fw * 0.5);
float bz1 = zf + fh;
float a1 = (bx0 - Px) / sdx, a2 = (bx1 - Px) / sdx, c1 = by0 / sdy, c2 = by1 / sdy, e1 = (zf - Pz) / sdz, e2 = (bz1 - Pz) / sdz;
float nx_ = min(a1, a2), ny_ = min(c1, c2), nz_ = min(e1, e2);
float tN = max(nx_, max(ny_, nz_));
float tF = min(max(a1, a2), min(max(c1, c2), max(e1, e2)));
bool hit = tN < tF && tN > 0.0 && tN < t && fh > 0.01 && !shop;
float bX = nx_ > tN - 0.00001 ? 1.0 : 0.0;
float bZ = (bX < 0.5 && nz_ > tN - 0.00001) ? 1.0 : 0.0;
float tH = hit ? tN : t;
float Fx = Px + dx * tH, Fy = dy * tH, Fz = Pz + dz * tH;
float3 wallc = MUR[min(9, (int)(h30 * 10.0))];
wallc = isX > 0.5 ? wallc * 0.8 : wallc;
float wst = shop ? (h53 < 0.34 ? 0.0 : (h53 < 0.67 ? 5.0 : 4.0)) : min(7.0, floor(h53 * 8.0));
float fst = shop ? 2.0 : min(3.0, floor(h54 * 4.0));
float cst = shop ? 2.0 : min(3.0, floor(h55 * 4.0));
bool surfP = (flo > 0.5 || cei > 0.5);
float cellv = flo > 0.5 ? 8.0 + fst : (cei > 0.5 ? 12.0 + cst : wst);
float2 cu = surfP ? float2(Hx, Hy) * 0.5 : float2(a0 * 0.25, 1.0 - b / max(RH, 0.5));
float2 cf = surfP ? frac(cu) : float2(frac(cu.x), saturate(cu.y));
cf = clamp(cf, 0.004, 0.996);
float2 auv = (float2(fmod(cellv, 4.0), floor(cellv * 0.25)) + cf) * 0.25;
float lodv = clamp(log2(max(1.0, (Dpx * 0.01 + t) * 0.0018 * (surfP ? 256.0 : 128.0))), 0.0, 3.5);
float3 ts = Atl.SampleLevel(AtlSampler, auv, lodv).rgb;
float3 acw = ACC[min(7, (int)(h57 * 8.0))];
float3 accc = wst > 3.5 && wst < 4.5 ? float3(0.34, 0.11, 0.065) : (wst > 5.5 && wst < 6.5 ? float3(0.3, 0.12, 0.07) : ((wst > 1.5 && wst < 3.5) ? lerp(wallc, acw, 0.5) : acw));
float3 wt = lerp(wallc, accc, ts.g);
wt = lerp(wt, float3(0.74, 0.72, 0.66), ts.b);
wallc = wt * ts.r * 1.18;
bool lam = wst < 0.5 && h32 > 0.45 && b < 0.9;
wallc = lam ? LAMB[min(3, (int)(h31 * 4.0))] * ts.r : wallc;
float pc = wlen * (0.25 + h33 * 0.5);
float d5 = floor(h34 * 6.0);
float inA = abs(a0 - pc);
float3 paint = lerp(TAB[min(5, (int)(h35 * 6.0))], TAB[min(5, (int)(h36 * 6.0))], saturate((b - 1.3) / 0.65));
if (isY > 0.5 && !shop) {
  if ((d5 < 0.5 || d5 > 4.5) && inA < 0.5 && b > 1.25 && b < 2.0) wallc = (inA < 0.45 && b > 1.3 && b < 1.95) ? paint : float3(0.45, 0.3, 0.1);
  else if (d5 > 0.5 && d5 < 1.5 && inA < 0.45 && b < 2.05) wallc = h37 > 0.5 ? wood : float3(0.7, 0.68, 0.62);
  else if (d5 > 1.5 && d5 < 2.5 && b > 1.4 && b < 1.9 && ((a0 > pc - 0.8 && a0 < pc - 0.3) || (a0 > pc + 0.3 && a0 < pc + 0.8))) wallc = paint;
  else if (d5 > 2.5 && d5 < 3.5 && inA < 0.7 && b > 0.4 && b < 2.2) {
    float ci = floor(a0 * 11.0), rw = floor((b - 0.4) / 0.42);
    float yy = frac((b - 0.4) / 0.42) * 0.42;
    float hb = frac(sin(dot(float2(ci + 0.5, rw), float2(12.9898, 78.233))) * 43758.5453);
    wallc = (yy < 0.035 || yy > 0.15 + hb * 0.22 || frac(a0 * 11.0) < 0.08) ? wood * 0.45 : LIV[min(9, (int)(hb * 10.0))] * 0.6;
  }
  else if (d5 > 3.5 && d5 < 4.5 && inA < 0.4 && b > 0.9 && b < 1.9) wallc = lerp(float3(0.3, 0.33, 0.36), float3(0.55, 0.58, 0.6), saturate(b - 0.9));
}
if (isX > 0.5 && !shop) {
  float sd = floor(h38 * 4.0);
  float ps = Dp * (0.3 + h39 * 0.45);
  if (sd < 0.5 && abs(a0 - ps) < 0.45 && b < 2.05) wallc = wood;
  else if (sd > 0.5 && sd < 1.5 && abs(a0 - ps) < 0.4 && b > 1.3 && b < 1.9) wallc = paint;
}
if (shop) wallc = lerp(wallc, wood, b < 0.3 ? 0.7 : 0.0);
float3 plank = wood * ts.r * 1.7;
if (fst > 1.5 && fst < 2.5) plank = lerp(float3(0.62, 0.6, 0.52), float3(0.07, 0.07, 0.08), ts.g) * ts.r;
if (fst > 2.5) plank = float3(0.3, 0.11, 0.06) * ts.r * 1.1;
bool rug = !shop && h48 > 0.45 && Hx > xmin + wl * 0.2 && Hx < xmax - wl * 0.2 && Hy > Dp * 0.25 && Hy < Dp * 0.7;
float3 floorc = rug ? lerp(fabric, fabric * 1.4, smoothstep(0.85, 1.0, frac(Hx * 3.0))) : plank;
bool beams = h50 > 0.5 && frac(Hy / 0.6) < 0.2;
float3 ceilc = beams ? wood * 0.8 : lerp(float3(0.72, 0.7, 0.64), float3(0.74, 0.72, 0.66), ts.b) * ts.r * 1.15;
if (shop) ceilc = (abs(Hx - (xmin + wl * 0.5)) < 0.22 && abs(frac(Hy / 1.5) - 0.5) < 0.12) ? float3(3.0, 2.9, 2.6) : float3(0.78, 0.77, 0.72);
float3 roomc = flo > 0.5 ? floorc : (cei > 0.5 ? ceilc : wallc);
float3 body = (ft > 0.5 && ft < 2.5) ? wood : fabric;
float3 furn = bX > 0.5 ? body * 0.6 : (bZ > 0.5 ? body * 1.3 : body);
float3 albedo = hit ? furn : roomc;
float ex = min(Fx - xmin, xmax - Fx), ey = min(Fy, Dp - Fy), ez = min(Fz - zf, zc - Fz);
float ao = lerp(0.5, 1.0, smoothstep(0.0, 0.8, max(min(ex, ey), min(max(ex, ey), ez))));
float gainj = ao * lerp(1.0, 0.3, saturate(Fy / Dp)) * 0.6 * (shop ? 0.5 : 1.0);
float sunp = 0.0;
if (!shop && h56 > 0.55 && flo > 0.5 && !hit) {
  float sl = (h58 - 0.5) * 1.4;
  float xs = Hx - sl * Hy;
  float ry = smoothstep(0.3, 0.55, Hy) * (1.0 - smoothstep(Hh * 0.8 + 0.3, Hh * 0.8 + 0.7, Hy));
  float rx = smoothstep(W * 0.08, W * 0.14, xs) * (1.0 - smoothstep(W * 0.86, W * 0.92, xs));
  float mull = 1.0 - (smoothstep(0.44, 0.48, frac(xs / max(W * 0.5, 0.4))) * (1.0 - smoothstep(0.52, 0.56, frac(xs / max(W * 0.5, 0.4))))) * 0.8;
  sunp = ry * rx * mull * saturate(0.5 + h59);
}
float3 jour = albedo * gainj * 0.07 * (1.0 + sunp * 3.2 * float3(1.0, 0.86, 0.62));
float litm = (frac(S * 37.7) > 0.42 || Seed < 0.000001) ? 1.0 : 0.0;
// (22/12) le soir, une fenêtre sur six s'allume ou s'éteint toutes les 35 à 165 s
float per = 35.0 + 130.0 * frac(S * 91.3);
float tcl = Tm / per + frac(S * 53.1);
float hz = frac(sin((floor(tcl) + S * 977.0) * 12.9898) * 43758.5453);
if (Actif > 0.5 && Nuit > 0.5 && !shop && frac(S * 17.9) < 0.18) litm = hz < 0.5 ? 0.0 : 1.0;
float u20 = h20;
float mtv = (u20 > 0.7 && u20 < 0.84) ? 1.0 : 0.0;
float mdim = (u20 >= 0.84 && u20 < 0.93) ? 1.0 : 0.0;
float mwhite = u20 > 0.94 ? 1.0 : 0.0;
if (shop) { litm = 1.0; mtv = 0.0; mdim = 0.0; mwhite = 0.0; }
float3 warm = LAM[min(4, (int)(h21 * 5.0))];
float3 lcol = mwhite > 0.5 ? float3(1.0, 0.86, 0.66) : (mtv > 0.5 ? ECR[min(4, (int)(h27 * 5.0))] : warm);
float kk = 1.0 + mwhite * 0.15 - (mtv * 0.45 + mdim * 0.72);
float tvx = xmin + wl * (0.25 + h24 * 0.5);
float Lx = mtv > 0.5 ? tvx : xmin + wl * (0.2 + h50 * 0.6);
float Ly = mtv > 0.5 ? Dp - 0.9 : Dp * (0.3 + h51 * 0.45);
float Lz = mtv > 0.5 ? zf + 1.1 : (h52 > 0.45 ? zc - 0.4 : zf + 1.45);
float d2 = (Fx - Lx) * (Fx - Lx) + (Fy - Ly) * (Fy - Ly) + (Fz - Lz) * (Fz - Lz);
float fall = 0.22 + 1.0 / (1.0 + d2 / (shop ? 6.0 : 2.2));
float3 litc = lcol * kk * fall * 3.2 * (shop ? 0.8 : 1.0);
float3 nuitc = albedo * lerp(float3(0.012, 0.016, 0.03), litc * (0.45 + ao * 0.55), litm);
float3 radiance = lerp(jour, nuitc, Nuit);
float thin = max(cov_b, ws);
float3 glownuit = litm > 0.5 ? Cl * lcol * kk * (1.1 + thin * 1.4) * 3.2 * 0.38 : Cl * 0.02;
// (22/12) quelqu'un passe parfois derrière la vitre éclairée
float xsil = frac(Tm / (23.0 + 20.0 * frac(S * 7.3)) + S);
if (litm > 0.5 && !shop && Actif > 0.5 && frac(S * 61.7) < 0.07 && xsil < 0.35) {
  float dus = (U - lerp(-0.2, 1.2, xsil / 0.35)) * W;
  float hfs = V * Hh + F;
  float tetes = length(float2(dus, hfs - 1.6)) - 0.12;
  float buste = max(abs(dus) - 0.22, hfs - 1.45);
  glownuit *= 1.0 - 0.6 * smoothstep(0.03, -0.03, min(tetes, buste));
}
float3 glow = lerp(Cl * (0.05 + ws * 0.06), glownuit, Nuit);
return float4(lerp(radiance, glow, A), A);
""")
CODE_PIECE = PRELUDE + BLOC_RIDEAUX + BLOC_PIECE


def maitre_verre():
    m = nouveau("M_Verre", deux_faces=True)
    g = Graphe(m)
    nuit = g.mpc(f"{MAT}/MPC_Ville", "Nuit")
    shop = g.sp("Boutique", 0.0, "Piece")
    uv = g.uv()
    uvb = g.app(uv.r, 1.0 - uv.g_)                    # V de Blender (l'import FBX inverse V)
    cw = decode_col(g)
    seed = g.inst1(6, 0.0)
    wp = g.poswm()
    cam = g.n("CameraVectorWS")
    tr = g.n("Transform", transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD,
             transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_LOCAL)
    g.lie(X(g, cam), tr, "")
    loc = X(g, tr)                                    # de la vitre vers l'oeil, repère local d'Unreal (y opposé à celui de Blender)
    d = g.app(g.app(-loc.r, loc.g_), -loc.b)           # de l'oeil vers la vitre, axes de Blender
    ent = {"UVb": uvb, "CWi": cw, "Seed": seed, "WP": wp, "Shop": shop}
    rid = g.custom(CODE_RIDEAUX, ent, 4, "rideaux")
    ent2 = dict(ent)
    ent2["D"] = d
    ent2["Nuit"] = nuit
    import ambiance                                    # MPC_Ambiance : `vc.ambiance 0` fige aussi les fenêtres
    ambiance.mpc_ambiance()
    ent2["Tm"] = X(g, g.n("Time"))
    ent2["Actif"] = g.mpc(f"{MAT}/MPC_Ambiance", "Actif")
    ent2["Dpx"] = g.n(unreal.MaterialExpressionPixelDepth)                     # cm : niveau de mip de l'atlas
    ent2["Dpx"] = X(g, ent2["Dpx"])
    atl = g.n("TextureObjectParameter", parameter_name="Pieces", texture=unreal.load_asset(f"{TEXD}/T_Masque"), sampler_type=SAMPLEURS["masks"], group="Pieces")
    ent2["Atl"] = X(g, atl)
    piece = g.custom(CODE_PIECE, ent2, 4, "piece")
    # reflets (Fresnel) : le ciel et la rue se reflètent par-dessus la pièce, surtout en rasant et de loin ; Lumen fait le reflet, le métal (F0 = base) le renforce
    nov = g.sat(g.dot(X(g, g.n("PixelNormalWS")), X(g, cam)))
    prof = g.ss(1500.0, 9000.0, ent2["Dpx"])
    fres = g.sat(g.pw(1.0 - nov, 4.0) * 0.8 + 0.06 + prof * 0.22)
    refl = fres * g.sp("Reflets", 1.0, "Piece") * g.lerp(1.0, 0.45, nuit) * (1.0 - piece.a * 0.85)
    g.sortie("emis", piece.rgb * EM_UNITE * (1.0 - refl * 0.8))
    g.sortie("base", g.lerp((0.2, 0.22, 0.25), rid.rgb * g.lerp(0.55, 0.3, nuit), piece.a))     # peu de diffus : une vitre claire n'est pas un mur blanc
    g.sortie("rug", piece.a * 0.77 + 0.03)
    g.sortie("metal", refl * 0.6)
    g.sortie("specular", 1.0)
    fin(m)
    return m


# ------------------------------------------------------------------ correspondance Blender -> Unreal
def tex_de(nom, zoom=1.0, **kw):
    """Paramètres d'une photo de assets/textures (échelle = 1 / (côté x zoom) par mètre)."""
    d = {"tex": nom, "Echelle": 1.0 / (SIZE[nom] * zoom), "UseTex": 1.0}
    d.update(kw)
    return d


def table():
    """Nom du matériau Blender -> (maître, paramètres). Les valeurs viennent de blender/photo.py (apply_materials) et materials.py (make_all)."""
    S, C, T = {}, {}, {}
    # photo teintée par Col (TintMode 1) ou par une couleur constante
    eclats = ph("brick_wall_02", "red_brick_03")                       # V8 : brique ancienne à joints de chaux sous l'enduit tombé
    S["stucco"] = tex_de("painted_plaster_wall", Chaud=CHAUD_FACADE, UseCol=1, Patine=0.95, Variation=0.28, Eclats=1.0, tex2=eclats, Echelle2=1.0 / SIZE[eclats], SeuilEclats=0.825, Rugosite=0.88)
    if ph("worn_plaster_wall", None):                                  # V8 : taches de grande échelle (3,5 m), casse la répétition de l'enduit tous les 2 m
        S["stucco"].update(tex3="worn_plaster_wall", Echelle3=1.0 / (SIZE["worn_plaster_wall"] * 1.4), Macro3=0.55)
    S["stucco_clean"] = tex_de("painted_plaster_wall", 1.3, Chaud=CHAUD_FACADE, UseCol=1, Patine=0.22, Variation=0.05)
    S["trimc"] = tex_de("painted_plaster_wall", Chaud=CHAUD_FACADE, UseCol=1, Patine=0.7)
    brique = ph("brick_wall_02", "red_brick_03")                       # V8 : brique ancienne, rouille et brûlée, joints de chaux
    S["brick"] = tex_de(brique, 1.0 if brique != "red_brick_03" else 1.12, UseCol=1, TintMode=0.55, Patine=0.75, Variation=0.45, Contraste=0.72, Chaud=(1.0, 1.16, 1.2))
    if ph("worn_plaster_wall", None):                                  # taches de façade : le motif de 1,5 m ne se voit plus revenir
        S["brick"].update(tex3="worn_plaster_wall", Echelle3=1.0 / (SIZE["worn_plaster_wall"] * 1.7), Macro3=0.5)
    S["roof"] = tex_de(ph("grey_roof_tiles_02", "roof_slates_03"), UseCol=1, Variation=0.3)
    S["slate"] = tex_de("roof_slates_03", UseCol=1)
    S["wood"] = tex_de(ph("distressed_painted_planks", "white_planks_clean"), UseCol=1, Patine=0.8, Rot90=1)
    S["planks"] = tex_de("weathered_planks", TintMode=0.0, Couleur=(1, 1, 1), Variation=0.15)
    S["beam"] = tex_de("weathered_planks", 0.7, TintMode=0.0, Couleur=(0.55, 0.42, 0.34))
    S["asphalt"] = tex_de("asphalt_02", 0.75, Couleur=(0.05, 0.049, 0.048), tex2="aerial_asphalt_01", Echelle2=1.0 / (30 * 0.8), Macro=1.0, Variation=0.15)
    S["sidewalk"] = tex_de("concrete_pavement", 1.35, Couleur=(0.27, 0.255, 0.23), Variation=0.2)
    dalle = ph("large_grey_tiles", "stone_pavers")                     # V8 : dalles de schiste (banquettes du Vieux Carré)
    S["flagstone"] = tex_de(dalle, 1.5 if dalle != "stone_pavers" else 1.2, Couleur=(0.21, 0.205, 0.195), Variation=0.2)
    if dalle != "stone_pavers":
        S["flagstone"]["UseTex"] = 0.6                                 # 60 % du contraste, du relief et de la rugosité de la photo : sinon le quadrillage des dalles se voit de l'avion
    S["brickpave"] = tex_de("herringbone_brick", TintMode=0.0, Couleur=(1, 1, 1), Variation=0.2)
    S["curb"] = tex_de("concrete_floor_worn_001", Couleur=(0.26, 0.25, 0.235), Variation=0.3, EchelleVariation=1.1, Patine=0.5)
    S["stone_smooth"] = tex_de(ph("floor_tiles_02", "concrete_floor_worn_001"), 0.8, UseCol=1, Patine=0.5, Variation=0.2, EchelleVariation=1.3)
    S["bronze_statue"] = dict(Couleur=(0.1, 0.099, 0.078), Rugosite=0.55, Metal=0.35, Variation=0.35, EchelleVariation=3.0)
    S["M_or_statue"] = dict(Couleur=(0.7, 0.48, 0.14), Rugosite=0.35, Metal=1.0)
    S["M_marbre_statue"] = dict(Couleur=(0.78, 0.75, 0.68), Rugosite=0.4, Variation=0.15, EchelleVariation=2.0)
    S["rock"] = tex_de("rough_plaster_brick_04", 0.8, UseCol=1, Patine=0.8, Variation=0.2, EchelleVariation=1.3)
    S["grass"] = tex_de("leafy_grass", 1.2, Couleur=(0.07, 0.1, 0.025), Variation=0.3, Rugosite=0.95)
    S["bark"] = tex_de("jolcham_oak_bark_01", TintMode=0.0, Couleur=(1, 1, 1))
    S["palmbark"] = tex_de("palm_tree_bark", TintMode=0.0, Couleur=(1, 1, 1))
    S["w_patch"] = tex_de("asphalt_02", 0.75, UseCol=1)
    S["w_sw_conc"] = tex_de("concrete_pavement", 1.35, UseCol=1, Variation=0.15)
    S["w_sw_new"] = tex_de("concrete_pavement", 1.35, UseCol=1, Variation=0.08)
    S["w_sw_crack"] = tex_de("concrete_pavement", 1.35, UseCol=1, Variation=0.15)
    S["w_sw_brick"] = tex_de("herringbone_brick", TintMode=0.0, UseCol=1, Variation=0.15)
    S["w_sw_flag"] = tex_de(dalle, 1.5 if dalle != "stone_pavers" else 1.2, UseCol=1, Variation=0.15)
    if dalle != "stone_pavers":
        S["w_sw_flag"]["UseTex"] = 0.6
    # sans photo : couleur de Blender, nuances calculées
    S["granit"] = dict(UseCol=1, Rugosite=0.6, Variation=0.2, EchelleVariation=2.6)
    S["briquet"] = dict(UseCol=1, Rugosite=0.85, Variation=0.25, EchelleVariation=40)
    S["w_crack"] = dict(Couleur=(0.011, 0.011, 0.012), Rugosite=0.55)
    S["w_hole"] = dict(Couleur=(0.014, 0.013, 0.012), Rugosite=0.85)
    S["w_joint"] = dict(Couleur=(0.032, 0.03, 0.027), Rugosite=0.92)
    S["aggregate"] = dict(tex="gravillon", Echelle=1.0 / 4.2, UseTex=1.0, TintMode=0.0, Couleur=(1, 1, 1), WorldUV=1.0, Relief=0.8, Rugosite=0.8, Variation=0.2, EchelleVariation=2.0)
    S["roof_flat"] = dict(Couleur=(0.23, 0.22, 0.21), Rugosite=0.9, Variation=0.3, EchelleVariation=0.4, Patine=0.3)
    S["roofi"] = dict(UseTint2=1, Rugosite=0.6)
    S["trim"] = dict(Chaud=CHAUD_FACADE, UseTint2=1, Rugosite=0.5, Variation=0.2, EchelleVariation=5.0, Patine=0.3)
    S["iron"] = dict(Couleur=(0.05, 0.03, 0.02), Rugosite=0.42, Metal=0.3, Variation=0.6, EchelleVariation=9)
    S["ironp"] = dict(UseTint=1, Rugosite=0.48, Variation=0.25, EchelleVariation=1.3)
    S["alloy"] = dict(Couleur=(0.5, 0.51, 0.52), Rugosite=0.32, Metal=1.0)
    S["bronze"] = dict(Couleur=(0.075, 0.062, 0.046), Rugosite=0.42, Metal=0.7, Variation=0.4, EchelleVariation=2.5)
    S["gold"] = dict(Couleur=(0.75, 0.5, 0.14), Rugosite=0.3, Metal=1.0)
    S["cast"] = dict(Couleur=(0.09, 0.06, 0.03), Rugosite=0.4, Metal=0.4, Variation=0.5, EchelleVariation=7)
    if ph("green_metal_rust", None):                                   # V8 : grain et rouille d'une tôle peinte (bornes, avaloirs, fontaine)
        S["cast"] = tex_de("green_metal_rust", 0.8, Couleur=(0.075, 0.055, 0.03), Metal=0.4, Variation=0.4, EchelleVariation=7)
    S["terracotta"] = dict(Couleur=(0.36, 0.16, 0.09), Rugosite=0.85, Variation=0.2, EchelleVariation=4)
    S["soil"] = dict(Couleur=(0.09, 0.07, 0.05), Rugosite=1.0, Variation=0.4, EchelleVariation=1.5)
    S["husk"] = dict(Couleur=(0.26, 0.2, 0.06), Rugosite=0.8, Variation=0.5, EchelleVariation=22)
    S["glossc"] = dict(UseCol=1, Couleur=(0.93, 0.93, 0.93), Rugosite=0.32)
    S["clothc"] = dict(UseCol=1, Rugosite=0.85, Couleur=(1, 1, 1))
    S["clothc.001"] = dict(UseCol=1, Rugosite=0.85, Couleur=(1, 1, 1))
    S["cloth"] = dict(UseTint=1, Rugosite=0.9)
    S["sign"] = dict(UseTint=1, Rugosite=0.5)
    S["canvas"] = dict(UseTint=1, Rugosite=0.85)
    S["carpaint"] = dict(UseTint=1, Rugosite=0.3, Metal=0.25)
    S["reflecteur"] = dict(Couleur=(0.62, 0.63, 0.65), Rugosite=0.16, Metal=1.0)
    S["rubber"] = dict(Couleur=(0.016, 0.016, 0.017), Rugosite=0.72)
    S["rubber.001"] = dict(Couleur=(0.016, 0.016, 0.017), Rugosite=0.72)
    S["mulecoat"] = dict(Couleur=(0.13, 0.07, 0.03), Rugosite=0.62, Variation=0.3, EchelleVariation=1.4)
    S["plumage"] = dict(UseCol=1, Couleur=(1, 1, 1), Rugosite=0.6)
    S["carglass"] = dict(Couleur=(0.012, 0.014, 0.016), Rugosite=0.02)
    S["carglass.001"] = dict(Couleur=(0.012, 0.014, 0.016), Rugosite=0.02)
    S["leaded"] = dict(Couleur=(0.03, 0.045, 0.06), Rugosite=0.1)
    S["stained"] = dict(Couleur=(0.04, 0.045, 0.07), Rugosite=0.08)
    S["tower"] = dict(UseCol=1, Couleur=(0.55, 0.55, 0.55), Rugosite=0.4)
    S["toile"] = dict(Couleur=(0.38, 0.18, 0.07), Rugosite=0.5)
    S["toilev"] = dict(Couleur=(0.38, 0.18, 0.07), Rugosite=0.5)
    S["water"] = dict(Couleur=(0.05, 0.043, 0.028), Rugosite=0.4)
    S["pool"] = dict(Couleur=(0.41, 0.49, 0.35), Rugosite=0.05, Variation=0.2, EchelleVariation=5)
    S["plain"] = dict(Couleur=(0.07, 0.09, 0.04), Rugosite=1.0, Variation=0.5, EchelleVariation=0.012)
    S["spray"] = dict(Couleur=(0.9, 0.95, 1.0), Rugosite=0.05)
    S["clock"] = dict(Couleur=(0.82, 0.8, 0.74), Rugosite=0.4)
    S["crown"] = dict(Couleur=(0.8, 0.8, 0.78), Rugosite=0.5)
    S["slate"].update({})
    # salissures et usure : masques tramés
    P = {"sal_coul": dict(WCoul=1, Amax=2.4, Chute=0.6, UseCol=1, Rugosite=0.92), "sal_rouille": dict(WCoul=1, Amax=1.1, Chute=0.45, UseCol=1, Rugosite=0.92),
         "sal_pied": dict(WPied=1, Amax=0.9, UseCol=1, Rugosite=0.92), "sal_sel": dict(WSel=1, Amax=0.5, UseCol=1, Rugosite=0.92),
         "w_gut": dict(WGout=1, Couleur=(0.03, 0.027, 0.023), UseCol=1, Rugosite=0.88),
         "w_track": dict(WTrace=1, Couleur=(0.016, 0.015, 0.014), UseCol=1, Rugosite=0.5),
         "w_oil": dict(WHuile=1, Couleur=(0.014, 0.012, 0.01), UseCol=1, Rugosite=0.3),
         "w_foot": dict(WBase=1, Couleur=(0.06, 0.05, 0.04), UseCol=1, Rugosite=0.95),
         "veg_toit": dict(WToit=1, Mousse=1, UseCol=1, Rugosite=0.96), "veg_toit_c": dict(WToitC=1, Mousse=1, UseCol=1, Rugosite=0.96),
         "paintline": dict(Dur=1.0, WTrait=1, Couleur=(0.62, 0.61, 0.57), Rugosite=0.75)}
    # lumières
    E = {"lampglass": dict(Couleur=(0.9, 0.85, 0.75), Rugosite=0.25, EmCouleur=(1.0, 0.6, 0.27), EmJour=0.12, EmNuit=170.0),
         "flame": dict(Couleur=(1.0, 0.6, 0.2), EmCouleur=(1.0, 0.42, 0.1), EmJour=25.0, EmNuit=160.0),
         "bulb": dict(UseTint=1, EmDeTint=1, Rugosite=0.12, EmJour=0.03, EmNuit=620.0),
         "fairy": dict(UseTint=1, EmDeTint=1, Rugosite=0.12, EmJour=0.03, EmNuit=60.0),
         "neon": dict(UseCol=1, Couleur=(1, 1, 1), EmDeCol=1, Rugosite=0.3, EmJour=1.2, EmNuit=13.0),
         "display": dict(UseCol=1, Couleur=(1, 1, 1), EmDeCol=1, Rugosite=0.6, EmJour=0.1, EmNuit=2.4),
         "headlight": dict(Couleur=(0.75, 0.77, 0.8), Rugosite=0.08, Metal=0.6, EmCouleur=(1.0, 0.9, 0.72), EmJour=0.0, EmNuit=9.0),
         "taillight": dict(Couleur=(0.32, 0.012, 0.012), Rugosite=0.12, EmCouleur=(1.0, 0.03, 0.02), EmJour=0.05, EmNuit=3.0),
         "feu_arriere": dict(Couleur=(0.1, 0.01, 0.01), Rugosite=0.15, EmCouleur=(1.0, 0.03, 0.02), EmJour=0.05, EmNuit=3.0),
         "M_flamme_cierge": dict(Couleur=(1.0, 0.62, 0.25), EmCouleur=(1.0, 0.5, 0.15), EmJour=25.0, EmNuit=160.0),
         "M_ampoule_flamme": dict(Couleur=(1.0, 0.78, 0.5), EmCouleur=(1.0, 0.7, 0.4), EmJour=8.0, EmNuit=60.0)}
    # vitres transparentes
    V = {k: dict(Couleur=(0.02, 0.025, 0.03), Opacite=1.0) for k in ("shopglass", "vitre", "verre_feu", "verre_phare", "vitrefume", "M_vitre_claire")}
    V["vitrefume"]["Couleur"] = (0.005, 0.006, 0.007)
    V["vitrefume"]["OpaciteMin"] = 0.5
    V["vitre"]["OpaciteMin"] = 0.62     # vitres des voitures : presque transparentes et sans reflet (translucide éclairé par volume), les pare-brise se voyaient comme des trous (24/12)
    V["verre_feu"]["Couleur"] = (0.2, 0.01, 0.01)
    V["verre_feu"]["OpaciteMin"] = 0.35
    for k in ("asphalt", "sidewalk", "flagstone", "brickpave", "curb", "w_patch", "granit", "briquet", "aggregate"):     # chaussée et trottoirs : humides la nuit
        if k in S:
            S[k]["Mouille"] = 1.0
    for k in S:
        if k.startswith("w_"):                                      # plaques de chaussée et de trottoir (w_sw_*, w_crack...)
            S[k]["Mouille"] = 1.0
    if "w_hole" in S:
        S["w_hole"]["Creux"] = 1.0                                  # nid-de-poule : l'eau s'y rassemble toujours (V3b)
    for k, v in SOLS.items():
        if k in S:
            S[k]["Sol"] = v
    for k in P:
        if k.startswith("w_") or k == "paintline":
            P[k]["Mouille"] = 1.0
    return S, P, E, V


# feuillages : (couleur a, couleur b) de blender/materials.py
# matériau Blender -> profondeur du relief (cm) entre le dessus et le fond des joints (V13), pour M_SurfaceRelief ; DispHaut et DispBas : niveaux de disp.jpg pour 0,5 % et 99 % de ses pixels
RELIEF = {"brick": 1.5, "flagstone": 0.5, "w_sw_flag": 0.3, "brickpave": 0.5, "w_sw_brick": 0.3, "roof": 2.0}      # trottoirs : la face est à 4 mm au-dessus de la dalle de base (0,156), un joint plus profond la laisse voir
CAVITE = {"painted_plaster_wall": 0.4, "brick_wall_02": 0.55, "concrete_pavement": 0.6, "stone_pavers": 0.7}      # ailleurs 0,85 ; l'enduit à 0,85 se couvrait de points noirs
PARALLAXE = {"brick": 1.3, "flagstone": 0.9, "w_sw_flag": 0.9, "brickpave": 0.8, "w_sw_brick": 0.8, "roof": 2.2, "slate": 1.0, "sidewalk": 0.4, "w_sw_conc": 0.4, "asphalt": 0.5,
             "planks": 0.5, "stone_smooth": 0.4}                      # cm, du dessus au fond du joint (lot 2) : sans géométrie, donc sans limite de profondeur ni fissure
SOLS = {"asphalt": 0.9, "sidewalk": 1.0, "flagstone": 0.8, "brickpave": 0.7, "curb": 0.6, "w_patch": 0.8, "w_sw_conc": 1.0, "w_sw_new": 0.6, "w_sw_crack": 1.0, "w_sw_brick": 0.7,
        "w_sw_flag": 0.8, "aggregate": 0.45}                          # force des nuances, de la poussière et des points noirs au sol
RELIEF_TEX = {"brick_wall_02": (0.84, 0.54), "large_grey_tiles": (0.96, 0.40), "grey_roof_tiles_02": (0.87, 0.27), "herringbone_brick": (0.67, 0.38)}
FEUILLES = {"leaf": ((.02, .045, .012), (.062, .1, .028)), "fern": ((.032, .075, .014), (.1, .165, .035)), "palmleaf": ((.025, .06, .012), (.08, .12, .025)),
            "banana": ((.04, .09, .016), (.125, .2, .042)), "blade": ((.035, .068, .016), (.125, .15, .05)), "lierre": ((.03, .07, .02), (.09, .16, .05)),
            "figuier": ((.07, .14, .02), (.12, .2, .04)), "moss": ((.07, .11, .03), (.14, .2, .06)), "veg_toit": ((.13, .1, .03), (.2, .17, .06)),
            "veg_toit_c": ((.13, .1, .03), (.2, .17, .06))}

DEFAUT_SURFACE = dict(Contraste=1.0, Echelle=0.5, Rot90=0.0, UseTex=0.0, TintMode=1.0, Echelle2=1.0, Eclats=0.0, Macro=0.0, Echelle3=0.2, Macro3=0.0, SeuilEclats=0.825, Cavite=0.0, Parallaxe=0.0, Sol=0.0, Relief=1.0, Patine=0.0,
                      Variation=0.0, EchelleVariation=0.3, Rugosite=0.6, Metal=0.0, UseCol=0.0, UseTint=0.0, UseTint2=0.0, DecodeCol=0.0,
                      Couleur=(0.5, 0.5, 0.5), Emission=(0, 0, 0), Mouille=0.0, WorldUV=0.0)
DEFAUT_PLAQUE = dict(Dur=0.0, WCoul=0.0, WPied=0.0, WSel=0.0, WGout=0.0, WTrace=0.0, WHuile=0.0, WBase=0.0, WTrait=0.0, WToit=0.0, WToitC=0.0, Mousse=0.0, Amax=1.0, Chute=0.6, UseCol=0.0,
                     UseTint=0.0, UseTint2=0.0, DecodeCol=0.0, Couleur=(1, 1, 1), Rugosite=0.92, Mouille=0.0)
DEFAUT_EMISSIF = dict(UseCol=0.0, UseTint=0.0, UseTint2=0.0, DecodeCol=0.0, Couleur=(0.5, 0.5, 0.5), EmCouleur=(1, 1, 1), EmDeCol=0.0, EmDeTint=0.0,
                      EmJour=0.0, EmNuit=0.0, Rugosite=0.3, Metal=0.0)
DEFAUT_VEGETAL = dict(UseTex=0.0, UseMasque=0.0, Echelle=1.0, UseCol=0.0, DecodeCol=0.0, Rugosite=0.45, Translucence=0.3, Teinte=(1, 1, 1))
DEFAUT_VITRINE = dict(Couleur=(0.02, 0.025, 0.03), Opacite=1.0, OpaciteMin=0.0, Rugosite=0.03)


def regle_mi(mi, params, tex):
    for k, v in params.items():
        if isinstance(v, str):
            continue
        if isinstance(v, (tuple, list)):
            MEL.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(v[0], v[1], v[2], 1.0))
        else:
            MEL.set_material_instance_scalar_parameter_value(mi, k, float(v))
    for k, chemin in tex.items():
        a = unreal.load_asset(chemin) if chemin else None
        if a:
            MEL.set_material_instance_texture_parameter_value(mi, k, a)


def instance(nom_mi, maitre, params, tex):
    chemin = f"{MAT}/{nom_mi}"
    if EAL.does_asset_exist(chemin):
        mi = unreal.load_asset(chemin)
    else:
        mi = AT.create_asset(nom_mi, MAT, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    try:
        MEL.clear_all_material_instance_parameters(mi)
    except Exception:
        pass
    MEL.set_material_instance_parent(mi, maitre)
    regle_mi(mi, params, tex)
    EAL.save_loaded_asset(mi)
    return chemin


MOTIF_PERSONNAGE = re.compile(r"^[fm]\d{3}_(body|head|opacity)$|^m220_")


def etape_materiaux(man, corr_path, force=False):
    """Textures, maîtres, instances ; écrit la correspondance (corr_path)."""
    EAL.make_directory(MAT)
    EAL.make_directory(TEXD)
    del ECHECS[:]
    tb, tm, tn = textures_defaut()
    tex = textures_de_ville()
    log("textures :", len(tex), "dossiers de assets/textures")
    collection()
    meteo.assets()                                              # MPC_Meteo et RT_Abri, lus par M_Surface
    vent_vegetal.tissus.collection_vent()                       # MPC_Vent doit exister avant les matériaux qui la lisent
    maitres = {"M_Surface": maitre_surface(tb, tm, tn), "M_SurfaceVent": maitre_surface(tb, tm, tn, "M_SurfaceVent", True),
               "M_SurfaceRelief": maitre_surface(tb, tm, tn, "M_SurfaceRelief", relief=True), "M_BoisPeint": maitre_bois_peint(tb, tm, tn), "M_Plaque": maitre_plaque(),
               "M_Vegetal": maitre_vegetal(tb, tm), "M_Emissif": maitre_emissif(), "M_EmissifVent": maitre_emissif("M_EmissifVent", True), "M_Vitrine": maitre_vitrine(), "M_Verre": maitre_verre(), "M_Carrosserie": maitre_carrosserie(), "M_Toile": maitre_toile(tb)}
    try:                                                         # poil et marche de la mule (mule.py) : MI_mulecoat reste une instance de M_Mule
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import mule
        maitres["M_Mule"] = mule.maitre_mule()
    except Exception as e:
        ECHECS.append(f"M_Mule : {e}")
    for e in ECHECS:
        log("ATTENTION :", e)
    meteo.matieres()
    S, P, E, V = table()
    corr = json.loads(Path(corr_path).read_text(encoding="utf-8")) if Path(corr_path).exists() else {}
    nb = 0
    for nom, d in man["materiaux"].items():
        if not d.get("utilise_par") and not force and nom not in corr:
            continue
        fiche = corr.get(nom, {})
        if fiche.get("source") == "manuel" and EAL.does_asset_exist(fiche.get("asset", "").split(".")[0]):
            continue
        base = nom.split(".")[0]
        nom_mi = d["instance"]
        lit = d.get("lit", {})
        textures = {}
        if nom in ("pane", "boutique"):
            maitre, params = "M_Verre", {"Boutique": 1.0 if nom == "boutique" else 0.0, "DecodeCol": 0.0}
            if "pieces" in tex:
                textures["Pieces"] = tex["pieces"]["C"]
        elif nom == "paint":
            maitre, params = "M_BoisPeint", {}
            if "wood_peeling_paint_weathered" in tex:
                t = tex["wood_peeling_paint_weathered"]
                textures.update(TexC=t["C"], TexR=t["R"], TexN=t["N"])
                params.update(UseTex=1.0, Echelle=1.0 / SIZE["wood_peeling_paint_weathered"])
        elif nom == "carbody":
            maitre, params = "M_Carrosserie", {"UseTint": 1.0, "Couleur": (1.0, 1.0, 1.0)}
        elif nom == "mulecoat" and "M_Mule" in maitres:
            maitre, params = "M_Mule", {}
        elif nom in ("toile", "toilev") and "toiles" in tex:
            maitre, params = "M_Toile", {"Rugosite": 0.5, "EmJour": 0.0 if nom == "toile" else 0.08, "EmNuit": 0.0 if nom == "toile" else 1.6}
            textures["Atlas"] = tex["toiles"]["C"]
        elif nom in P:
            maitre, params = "M_Plaque", {**DEFAUT_PLAQUE, **P[nom]}
        elif nom in E or base in E:
            maitre, params = "M_Emissif", {**DEFAUT_EMISSIF, **(E.get(nom) or E[base])}
        elif nom in V or base in V:
            maitre, params = "M_Vitrine", {**DEFAUT_VITRINE, **(V.get(nom) or V[base])}
        elif base in FEUILLES:
            a, b = FEUILLES[base]
            maitre, params = "M_Vegetal", {**DEFAUT_VEGETAL, "Couleur": a, "Couleur2": b, **vent_vegetal.params(vent_vegetal.VENT_FEUILLES, base)}
        elif nom in S or base in S:
            spec = dict(S.get(nom) or S[base])
            maitre = "M_SurfaceVent" if base in vent_vegetal.ECORCES_ARBRES else "M_Surface"      # stipes et faux troncs : M_Surface, fixes
            t = spec.pop("tex", None)
            t2 = spec.pop("tex2", None)
            t3 = spec.pop("tex3", None)
            params = {**DEFAUT_SURFACE, **spec}
            if maitre == "M_SurfaceVent":
                params.update(vent_vegetal.params_ecorce())
            if (spec.get("UseCol") or spec.get("UseTint") or spec.get("UseTint2")) and "Couleur" not in spec:
                params["Couleur"] = (1.0, 1.0, 1.0)           # la couleur vient alors des sommets ou de la copie : pas de facteur
            if t and t in tex:
                textures.update(TexC=tex[t]["C"], TexR=tex[t]["R"], TexN=tex[t]["N"])
                if tex[t].get("P"):                                                # creux et hauteur cuits : joints ombrés, parallaxe de près
                    params["Cavite"] = CAVITE.get(t, 0.85)
                    params["Parallaxe"] = PARALLAXE.get(base, 0.0)
                if base in RELIEF and "H" in tex[t] and tex[t]["H"]:             # briques et pavés : déplacement Nanite
                    maitre = "M_SurfaceRelief"
                    textures["TexH"] = tex[t]["H"]
                    params["Profondeur"] = RELIEF[base]
                    params["DispHaut"], params["DispBas"] = RELIEF_TEX.get(t, (0.9, 0.5))
            elif t:
                params["UseTex"] = 0.0
            if t2 and t2 in tex:
                textures["TexC2"] = tex[t2]["C"]
            if t3 and t3 in tex:
                textures["TexC3"] = tex[t3]["C"]
        elif MOTIF_PERSONNAGE.match(nom):
            maitre, params = "M_Surface", {**DEFAUT_SURFACE, "Couleur": tuple(d.get("approx_color", (.5, .5, .5))), "Rugosite": d.get("approx_roughness", .6)}
        else:
            # inconnu (objets Poly Haven, intérieur de la cathédrale...) : couleur, rugosité et métal estimés par l'export ; photo si elle est sur le disque
            c = d.get("approx_color", [.5, .5, .5])
            params = {**DEFAUT_SURFACE, "Couleur": tuple(c), "Rugosite": d.get("approx_roughness", .6), "Metal": d.get("approx_metallic", 0.0),
                      "UseCol": 1.0 if ("Col" in lit or d.get("color_depend_de_Col")) else 0.0, "UseTint": 1.0 if "tint" in lit else 0.0,
                      "UseTint2": 1.0 if "tint2" in lit else 0.0}
            e = d.get("approx_emission", [0, 0, 0])
            if max(e) > 0.01:
                maitre, params = "M_Emissif", {**DEFAUT_EMISSIF, "Couleur": tuple(c), "EmCouleur": tuple(e), "EmJour": 1.0, "EmNuit": 1.0, "Rugosite": params["Rugosite"]}
            elif d.get("approx_alpha", 1) < 0.95 and not d.get("images"):
                maitre, params = "M_Vitrine", {**DEFAUT_VITRINE, "Couleur": tuple(c), "Opacite": 1.0}
            else:
                maitre = "M_Surface"
                imgs = {i["role"]: i for i in d.get("images", ())}
                dossier = f"{TEXD}/Poly"
                # feuillages Poly Haven (houppiers des chênes et arbres) : la couleur et l'alpha sont une seule image (rôle « Alpha », fond noir = transparent)
                coul = imgs.get("BaseColor") or imgs.get("Alpha")
                if coul and Path(coul["fichier"]).exists():
                    EAL.make_directory(dossier)
                    textures["TexC"] = importe(coul["fichier"], dossier, f"T_{nom_mi[3:]}_C", **REGL_COULEUR)
                    params.update(UseTex=1.0, TintMode=0.0, Couleur=(1, 1, 1), Echelle=1.0)
                    if "Normal" in imgs and Path(imgs["Normal"]["fichier"]).exists():
                        textures["TexN"] = importe(imgs["Normal"]["fichier"], dossier, f"T_{nom_mi[3:]}_N", **REGL_NORMALE)
                    if "Roughness" in imgs and Path(imgs["Roughness"]["fichier"]).exists():
                        textures["TexR"] = importe(imgs["Roughness"]["fichier"], dossier, f"T_{nom_mi[3:]}_R", **REGL_MASQUE)
                    if d.get("approx_alpha", 1) < 0.95 or "transparent" in d.get("indices", ()) or "Alpha" in imgs:
                        maitre = "M_Vegetal"
                        params = {**DEFAUT_VEGETAL, "UseTex": 1.0, "UseMasque": 1.0, "Teinte": (1, 1, 1)}
        if maitre == "M_Surface" and base in vent_vegetal.ECORCES_ARBRES:        # troncs et branches Poly Haven
            maitre = "M_SurfaceVent"
            params.update(vent_vegetal.params_ecorce())
        chemin = instance(nom_mi, maitres[maitre], params, textures)
        corr[nom] = {"asset": chemin + "." + nom_mi, "source": "ue_v2", "maitre": maitre, "slot": d["slot"], "lit": sorted(lit), "indices": d.get("indices", [])}
        nb += 1
    for genre, slots in vent_vegetal.tissus.PENDULES.items():                  # enseignes qui se balancent (tissus.py) : fer et panneau peint, comme MI_iron et MI_glossc
        for slot, nom_mi in slots.items():
            vent = {"VentAmplitude": 1.0, "VentType": vent_vegetal.tissus.TYPE_PENDULE[genre]}
            if slot in E:                                                       # flamme de la lanterne pendue : émissif
                instance(nom_mi, maitres["M_EmissifVent"], {**DEFAUT_EMISSIF, **E[slot], **vent}, {})
                continue
            spec = dict(S[slot])
            params = {**DEFAUT_SURFACE, **spec, **vent}
            if (spec.get("UseCol") or spec.get("UseTint") or spec.get("UseTint2")) and "Couleur" not in spec:
                params["Couleur"] = (1.0, 1.0, 1.0)
            instance(nom_mi, maitres["M_SurfaceVent"], params, {})
    Path(corr_path).parent.mkdir(parents=True, exist_ok=True)
    Path(corr_path).write_text(json.dumps(corr, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    log("matériaux :", nb, "instances ;", len(corr), "entrées dans", Path(corr_path).name)
