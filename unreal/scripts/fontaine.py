"""Fontaine du square Jackson : eau, chutes, jet et gouttes (voir docs/UNREAL.md, « Fontaine du square Jackson »).

Étape « fontaine » de importer.py ; peut aussi se lancer seule, sans interface ni carte graphique :
    python unreal/scripts/..  (1) "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup -P unreal/scripts/fontaine_blender.py
    UnrealEditor-Cmd.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject -run=pythonscript -script=E:/Cities/CityGame/unreal/scripts/fontaine.py -nullrhi -unattended -nosplash -stdout
Sous-étapes (VC_FONTAINE, séparées par des virgules, défaut : toutes) :
    blender   écrit les FBX de out/vieux_carre/unreal/fontaine/ (lance fontaine_blender.py) s'ils sont absents ou plus vieux que lui ;
    assets    /Game/Fontaine : maillages (hors Nanite), matériaux maîtres et instances ;
    placer    dans le niveau (dossier « Fontaine », acteurs toujours chargés) : acteurs de l'eau, des chutes, du jet et des gouttes ;
              l'acteur U_jackson_square reçoit deux matériaux de remplacement (surface d'eau d'origine et filets fixes rendus invisibles).
Tout est rejouable : les matériaux sont réécrits dans les mêmes assets, les acteurs du dossier « Fontaine » sont détruits puis recréés ; le niveau n'est pas reconstruit.
Réglages : VC_FORCE=1 (réimporte les maillages), VC_FONT="Param=valeur,..." (paramètres des instances de matériaux, essais).
"""
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

ENV = os.environ
T0 = time.time()
try:
    import unreal
    PROJET = Path(unreal.Paths.project_dir())
    RACINE = PROJET.parent.parent
except ImportError:                                  # appelé hors d'Unreal (jeu_fontaine.py importe centre())
    unreal = None
    RACINE = Path(__file__).resolve().parents[2]
EXPORT = Path(ENV.get("VC_EXPORT") or RACINE / "out" / "vieux_carre" / "unreal")
FBX = EXPORT / "fontaine"
SOUS = [e for e in (ENV.get("VC_FONTAINE") or "blender,assets,placer").split(",") if e]
FORCE = ENV.get("VC_FORCE") == "1"
F = "/Game/Fontaine"
JEU = "/Game/Ville"
DOSSIER = "Fontaine"
K = 0.885
PIECES = ["Eau", "Fond", "Mouille", "Nappes", "Jet", "Ecume", "Goutte"]


def log(*a):
    print(f"[fontaine {time.time() - T0:7.1f}s]", *a, flush=True)
    if unreal:
        unreal.log_warning("[fontaine] " + " ".join(str(x) for x in a))


def centre():
    """(x, y, z) en cm Unreal du centre de la fontaine ; z : dessus du sol du jardin (repère `S` de blender/square.py, 0,16 m).
    `fountain` est posée en FY = 31,5 m de l'origine de la cathédrale... du jardin, à profondeur/2 de l'origine du monument."""
    city = json.loads((RACINE / "out" / "vieux_carre" / "city.json").read_text(encoding="utf-8"))
    lm = next(l for l in city["landmarks"] if l["type"] == "jackson_square")
    ox, oy = lm["origin"][:2]
    ux, uy = math.cos(lm["angle"]), math.sin(lm["angle"])
    d = lm["depth"] / 2 + 31.5
    return 100.0 * (ox - uy * d), -100.0 * (oy + ux * d), 16.0


# cotes de la fontaine en cm au-dessus du jardin (voir fontaine_blender.py)
Z_BASSIN = 0.56 * K * 100
Z_FOND = 0.10 * K * 100
VASQUES = [(7 + 1.86 * K * 100, (.445 - .03) * K * 100), (7 + 2.6 * K * 100, (.285 - .03) * K * 100), (7 + 3.03 * K * 100, (.185 - .03) * K * 100)]
Z_BUSE = 7 + 3.28 * K * 100


# ------------------------------------------------------------------ étape blender
def etape_blender():
    src = Path(__file__).with_name("fontaine_blender.py")
    manque = [p for p in PIECES if not (FBX / f"SM_Fontaine_{p}.fbx").exists()]
    vieux = [p for p in PIECES if (FBX / f"SM_Fontaine_{p}.fbx").exists() and (FBX / f"SM_Fontaine_{p}.fbx").stat().st_mtime < src.stat().st_mtime]
    if not manque and not vieux:
        log("FBX à jour")
        return
    exe = Path(ENV.get("VC_BLENDER") or "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe")
    log("Blender :", manque or vieux)
    r = subprocess.run([str(exe), "-b", "--factory-startup", "--python-exit-code", "1", "-P", str(src), "--", str(FBX)], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("Blender : " + r.stdout[-600:] + r.stderr[-600:])


if unreal:
    sys.path.insert(0, str(Path(__file__).parent))
    from graphe_mat import Graphe, X                  # noqa: E402
    import graphe_mat                                 # noqa: E402

    ENV_ = os.environ
    EAL = unreal.EditorAssetLibrary
    MEL = unreal.MaterialEditingLibrary
    AT = unreal.AssetToolsHelpers.get_asset_tools()
    BM = unreal.BlendMode
    CX, CY, CZ = centre()

    # -------------------------------------------------------------- HLSL
    # Normale de l'eau (repère du monde) : ondes concentriques parties de l'anneau où la chute touche l'eau, anneaux de gouttes qui s'étalent, houle fine.
    HLSL_ONDES = """
float3 q0 = (WP - C) * 0.01;
float dz = q0.z;
float tier = dz > 2.6 ? 3.0 : (dz > 2.0 ? 2.0 : (dz > 1.2 ? 1.0 : 0.0));
float rs  = tier > 2.5 ? 0.075 : (tier > 1.5 ? 0.17 : (tier > 0.5 ? 0.30 : 0.55));
float sc  = tier > 2.5 ? 0.30 : (tier > 1.5 ? 0.42 : (tier > 0.5 ? 0.62 : 1.0));
float amp = tier > 2.5 ? 0.45 : (tier > 1.5 ? 0.6 : (tier > 0.5 ? 0.8 : 1.0));
float hh[3];
float2 off[3];
off[0] = float2(0.0, 0.0); off[1] = float2(0.002, 0.0); off[2] = float2(0.0, 0.002);
for (int s = 0; s < 3; s++)
{
  float2 q = q0.xy + off[s];
  float d = length(q);
  float ax = abs(d - rs);
  float env = exp(-ax * 2.2 / sc);
  float h = amp * Ond * env * (0.0016 * sin(ax * 62.0 / sc - T * 5.6) + 0.0010 * sin(ax * 108.0 / sc - T * 8.3 + 1.3) + 0.0005 * sin(ax * 171.0 / sc - T * 11.0 + 2.1));
  h += Houle * (0.0011 * sin(dot(q, float2(17.0, 9.0)) + T * 1.3) + 0.0008 * sin(dot(q, float2(-19.0, 23.0)) - T * 1.7 + 2.0) + 0.0005 * sin(dot(q, float2(43.0, -11.0)) + T * 2.3 + 4.0) + 0.0003 * sin(dot(q, float2(-31.0, -47.0)) - T * 3.1));
  float cs = 0.17 * (0.5 + 0.5 * sc);
  float2 gi = floor(q / cs);
  for (int i = -1; i <= 1; i++)
  {
    for (int j = -1; j <= 1; j++)
    {
      float2 id = gi + float2(i, j);
      float h3 = frac(sin(dot(id, float2(419.2, 371.9))) * 43758.5453);
      float P = 0.8 + 1.5 * h3;
      float u = T / P + h3 * 7.0;
      float cyc = floor(u);
      float age = frac(u);
      float2 idc = id + cyc * 0.37;
      float h1 = frac(sin(dot(idc, float2(127.1, 311.7))) * 43758.5453);
      float h2 = frac(sin(dot(idc, float2(269.5, 183.3))) * 43758.5453);
      float h4 = frac(sin(dot(idc, float2(53.7, 91.1))) * 43758.5453);
      float2 c = (id + float2(h1, h2)) * cs;
      float dc = length(c);
      float w = 0.10 + 0.9 * exp(-pow((dc - rs) / (0.22 * sc + 0.05), 2.0));
      float act = h4 < w ? 1.0 : 0.0;
      float rho = age * 0.15 * sc;
      float e = length(q - c) - rho;
      h += Gout * act * (1.0 - age) * (1.0 - age) * 0.0007 * amp * cos(e * 300.0 / sc) * exp(-e * e / (2.0 * 0.0075 * 0.0075 * sc * sc));
    }
  }
  hh[s] = h;
}
return normalize(float3(-(hh[1] - hh[0]) / 0.002, -(hh[2] - hh[0]) / 0.002, 1.0));
"""

    # Réseau lumineux des caustiques (0..1), deux couches de cellules qui bougent ; coordonnées du monde, légèrement obliques pour que la paroi n'étire pas le motif.
    HLSL_CAUSTIQUES = """
float2 p = (WP.xy + WP.z * float2(0.35, 0.5)) / Taille;
float t = T * Vit;
float c = 0.0;
for (int L = 0; L < 2; L++)
{
  float2 pp = p * (L == 0 ? 1.0 : 1.73) + float2(L * 3.1, L * 7.3) + float2(sin(t * 0.3 + L), cos(t * 0.27 + L * 2.0));
  float2 ip = floor(pp);
  float2 fp = frac(pp);
  float f1 = 9.0, f2 = 9.0;
  for (int i = -1; i <= 1; i++)
  {
    for (int j = -1; j <= 1; j++)
    {
      float2 id = ip + float2(i, j);
      float2 r = float2(frac(sin(dot(id, float2(127.1, 311.7))) * 43758.5453), frac(sin(dot(id, float2(269.5, 183.3))) * 43758.5453));
      r = 0.5 + 0.5 * sin(t * (0.8 + r.yx * 0.9) + 6.2831 * r);
      float d = length(float2(i, j) + r - fp);
      if (d < f1) { f2 = f1; f1 = d; } else if (d < f2) { f2 = d; }
    }
  }
  c += pow(saturate(1.0 - (f2 - f1) * 3.4), 4.0);
}
return saturate(c * 0.55);
"""

    # Rideau d'eau : opacité (brins d'eau qui glissent, plus fournis à la lèvre, qui s'amincissent et s'effilochent vers le bas).
    HLSL_REFLET = """
float3 V = normalize(CP - WP);
float3 n = normalize(N);
float cosv = saturate(dot(V, n));
float fr = 0.02 + 0.98 * pow(1.0 - cosv, 5.0);
float3 R = reflect(-V, n);
float up = saturate(R.z);
float3 ciel = lerp(Horizon, Ciel, pow(up, 0.55));
float sol = pow(saturate(dot(R, normalize(S))), 600.0) * Soleil;
float3 col = (ciel * fr * 1.6 + sol * float3(1.0, 0.95, 0.82) * saturate(0.3 + fr));
return float4(col, saturate(fr * 1.4));
"""
    HLSL_NAPPE_OP = """
float v = UV.y;
float uu = UV.x + 0.0022 * sin(v * 17.0 + UV.x * 211.0) + 0.0015 * sin(v * 41.0 + UV.x * 97.0);
float id = floor(uu * Brins);
float fu = frac(uu * Brins);
float hs = frac(sin(id * 12.9898 + 7.13) * 43758.5453);
float hs2 = frac(sin(id * 78.233 + 3.7) * 12543.1);
float s = v * v * Chute;
float flow = frac(s * (1.1 + hs2 * 1.9) - T * (1.1 + hs * 1.1) + hs * 5.0);
float pack = smoothstep(0.0, 0.3, flow) * (1.0 - smoothstep(0.55, 1.0, flow));
float w0 = 0.10 + 0.22 * hs2;
float side = smoothstep(0.0, w0, fu) * (1.0 - smoothstep(1.0 - w0, 1.0, fu));
float streak = lerp(0.25, 1.0, side) * lerp(0.45, 1.0, pack) * lerp(0.65, 1.0, hs);
float lf = 0.75 + 0.25 * sin(UV.x * 6.2832 * 5.0 + 1.3 + v * 4.0);
float lip = 1.0 - smoothstep(0.0, 0.06, v);
float tail = 1.0 - smoothstep(0.80, 1.0, v);
float thin = lerp(1.0, 0.5, v);
float body = saturate(Opac * streak * lf * thin * tail + lip * 0.25 * Opac);
float holes = smoothstep(0.15, 0.45, frac(sin(id * 4.1 + floor(v * 9.0 + hs * 3.0) * 1.7) * 91.7) + 0.35 - v * 0.3);
return saturate(body * lerp(1.0, holes, v * 0.8));
"""
    # festons de la nappe : le rideau ondule d'un demi-centimètre, vers l'extérieur
    HLSL_NAPPE_WPO = """
float2 r = WP.xy - C.xy;
float2 dr = normalize(r + 0.001);
float a = atan2(r.y, r.x);
float v = UV.y;
float w = (0.35 * sin(a * Brins * 0.5 + T * 3.1 + v * 7.0) + 0.25 * sin(a * floor(Brins * 0.23 + 0.5) - T * 2.3 + v * 11.0)) * v * (1.0 - v * 0.4);
return float3(dr * w, 0.0);
"""

    # Jet et arcs : paquets d'eau qui montent (colonne) ou suivent l'arc, éclatant en gouttes vers le sommet.
    HLSL_JET_OP = """
float u = UV.x;
float v = UV.y;
float side = pow(saturate(1.0 - abs(2.0 * u - 1.0)), 0.7);
float h = frac(sin(floor(u * 3.0 + 7.0) * 31.7) * 4375.5);
float dash = smoothstep(0.1, 0.4, frac(v * 7.0 * (0.8 + h * 0.5) - T * (1.6 + h * 0.8) + h * 9.0));
float body = lerp(0.9, dash, smoothstep(0.1, 0.8, v));
return saturate(Opac * side * body * (1.0 - smoothstep(0.85, 1.0, v)));
"""

    # Gouttes : position calculée dans le matériau (tir balistique), carré tourné vers la caméra ; chaque cycle de chaque copie tire de nouvelles valeurs.
    HLSL_GOUTTES = """
float h0 = frac(Rn * 437.58 + 0.123);
float life = Vie * (0.7 + 0.6 * h0);
float u = T / life + frac(Rn * 91.17);
float cyc = floor(u);
float age = frac(u) * life;
float k = Rn + cyc * 0.6180339;
float s1 = frac(sin(k * 127.1) * 43758.5453);
float s2 = frac(sin(k * 269.5) * 43758.5453);
float s3 = frac(sin(k * 419.2) * 43758.5453);
float s4 = frac(sin(k * 183.3) * 43758.5453);
float a = s1 * 6.2831853;
float r = R0 + (s2 - 0.5) * Rw;
float3 dir = float3(cos(a), sin(a), 0.0);
float3 tg = float3(-sin(a), cos(a), 0.0);
float3 v0 = dir * Vh * (s3 * 1.6 - 0.5) + tg * Vh * 0.5 * (s4 - 0.5) + float3(0.0, 0.0, Vz * (0.3 + 0.7 * s4));
float3 pos = C + float3(dir.xy * r, Z0) + v0 * age + float3(0.0, 0.0, -0.5 * 980.0 * age * age);
float vis = (pos.z > C.z + Zs && age > 0.02) ? 1.0 : 0.0;
float sz = Taille * (0.55 + 0.9 * s3) * vis * saturate(1.0 - age / life + 0.15);
float3 cvv = normalize(CP - pos);
float3 rt = normalize(cross(float3(0.0, 0.0, 1.0), cvv));
float3 up = cross(cvv, rt);
float2 cn = (UV - 0.5) * 2.0;
return (pos + (rt * cn.x + up * cn.y) * sz) - WP;
"""

    # -------------------------------------------------------------- matériaux
    def nouveau(nom, blend=BM.BLEND_OPAQUE, deux_faces=False, **props):
        chemin = f"{F}/{nom}"
        if EAL.does_asset_exist(chemin):
            m = unreal.load_asset(chemin)
            MEL.delete_all_material_expressions(m)
        else:
            EAL.make_directory(F)
            m = AT.create_asset(nom, F, unreal.Material, unreal.MaterialFactoryNew())
        m.set_editor_property("two_sided", deux_faces)
        m.set_editor_property("blend_mode", blend)
        for k, v in (("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT), ("tangent_space_normal", True)):     # un matériau réutilisé garde l'ancien modèle (SLW) : on le remet
            try:
                m.set_editor_property(k, v)
            except Exception:
                pass
        for k, v in props.items():
            try:
                m.set_editor_property(k, v)
            except Exception as e:
                log("propriété du matériau ignorée :", nom, k, str(e)[:70])
        return m

    def fin(m):
        try:
            MEL.recompile_material(m)
        except Exception as e:
            log("matériau non compilé :", m.get_name(), str(e)[:80])
        EAL.save_loaded_asset(m)

    def temps(g):
        return X(g, g.n("Time"))

    def maitre_eau():
        """Surface de l'eau : Single Layer Water (réfraction du fond, absorption, reflets du ciel par Lumen), normales calculées."""
        m = nouveau("M_FontaineEau", BM.BLEND_OPAQUE, False, shading_model=unreal.MaterialShadingModel.MSM_SINGLE_LAYER_WATER, tangent_space_normal=False)
        g = Graphe(m)
        T, WP = temps(g), g.poswm()
        C = g.vp("Centre", (CX, CY, CZ), "Position")
        N = g.custom(HLSL_ONDES, {"WP": WP, "C": C, "T": T, "Ond": g.sp("Ondes", 1.0, "Ondes"), "Houle": g.sp("Houle", 1.0, "Ondes"), "Gout": g.sp("Gouttes", 1.0, "Ondes")}, 3, "ondes")
        g.sortie("normal", N)
        g.sortie("base", g.vp("Teinte", (0.0, 0.0, 0.0), "Eau"))
        g.sortie("rug", g.sp("Rugosite", 0.035, "Eau"))
        g.sortie("metal", 0.0)
        g.sortie("specular", g.sp("Specular", 0.5, "Eau"))
        MEL.connect_material_property(g.sp("IOR", 1.33, "Eau").e, "", unreal.MaterialProperty.MP_REFRACTION)
        so = g.n(unreal.MaterialExpressionSingleLayerWaterMaterialOutput)
        g.lie(g.vp("Diffusion", (0.0006, 0.0016, 0.0020), "Eau"), so, "ScatteringCoefficients")
        g.lie(g.vp("Absorption", (0.0100, 0.0030, 0.0040), "Eau"), so, "AbsorptionCoefficients")
        g.lie(g.sp("PhaseG", 0.3, "Eau"), so, "PhaseG")
        fin(m)
        return m

    def maitre_eau_translucide():
        """Surface de l'eau (Single Layer Water refuse de compiler ici, voir docs/UNREAL.md) : translucide réfractive, normales calculées,
        reflet du ciel et du soleil en émissif (Fresnel), opacité selon la profondeur, extinction le soir."""
        m = nouveau("M_FontaineEau", BM.BLEND_TRANSLUCENT, False, translucency_lighting_mode=unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING,
                    refraction_method=unreal.RefractionMode.RM_PIXEL_NORMAL_OFFSET, tangent_space_normal=False)
        g = Graphe(m)
        T, WP = temps(g), g.poswm()
        C = g.vp("Centre", (CX, CY, CZ), "Position")
        nuit = g.mpc(f"{JEU}/Materiaux/MPC_Ville", "Nuit")
        N = g.custom(HLSL_ONDES, {"WP": WP, "C": C, "T": T, "Ond": g.sp("Ondes", 1.0, "Ondes"), "Houle": g.sp("Houle", 1.0, "Ondes"), "Gout": g.sp("Gouttes", 1.0, "Ondes")}, 3, "ondes")
        sd = X(g, g.n(unreal.MaterialExpressionSceneDepth))
        pd = X(g, g.n(unreal.MaterialExpressionPixelDepth))
        prof = g.ss(0.0, g.sp("Profondeur", 70.0, "Eau"), g.mx(sd - pd, 0.0))
        cp = X(g, g.n(unreal.MaterialExpressionCameraPositionWS))
        try:
            soleil = X(g, g.n(unreal.MaterialExpressionSkyAtmosphereLightDirection))
        except Exception:
            soleil = g.vp("DirSoleil", (0.35, 0.45, 0.82), "Eau")
        refl = g.custom(HLSL_REFLET, {"WP": WP, "CP": cp, "N": N, "S": soleil, "Ciel": g.vp("Ciel", (0.20, 0.40, 0.80), "Eau"), "Horizon": g.vp("Horizon", (0.62, 0.74, 0.88), "Eau"),
                                      "Soleil": g.sp("Eclat", 40.0, "Eau")}, 4, "reflet")
        fres = refl.a
        jour = g.lerp(1.0, 0.05, nuit)
        g.sortie("normal", N)
        g.sortie("opacite", g.sat(g.sp("OpaciteMin", 0.22, "Eau") + prof * 0.45 + fres * 0.65))
        g.sortie("base", g.vp("Teinte", (0.012, 0.040, 0.036), "Eau"))
        g.sortie("emis", refl.rgb * jour * g.sp("Reflet", 1.0, "Eau") * EM)
        g.sortie("rug", g.sp("Rugosite", 0.03, "Eau"))
        g.sortie("metal", 0.0)
        g.sortie("specular", 1.0)
        MEL.connect_material_property(g.sp("IOR", 1.33, "Eau").e, "", unreal.MaterialProperty.MP_REFRACTION)
        fin(m)
        return m

    def maitre_fond():
        """Fond et paroi du bassin sous l'eau : calcaire patiné, algues, caustiques éclairées le jour."""
        m = nouveau("M_FontaineFond")
        g = Graphe(m)
        T, WP = temps(g), g.poswm()
        nuit = g.mpc(f"{JEU}/Materiaux/MPC_Ville", "Nuit")
        n1 = g.bruit(WP * 0.035, 1.0, 3)
        n2 = g.bruit(WP * 0.09 + 17.0, 1.0, 2)
        pierre = g.lerp(g.vp("Pierre", (0.52, 0.47, 0.38), "Fond"), g.vp("Algues", (0.17, 0.22, 0.10), "Fond"), g.ss(0.45, 0.75, n1))
        pierre = pierre * g.lerp(0.8, 1.15, n2)
        caus = g.custom(HLSL_CAUSTIQUES, {"WP": WP, "T": T, "Taille": g.sp("TailleCaust", 26.0, "Caustiques"), "Vit": g.sp("VitCaust", 0.7, "Caustiques")}, 1, "caustiques")
        g.sortie("base", pierre)
        g.sortie("rug", g.lerp(0.55, 0.3, n2))
        g.sortie("metal", 0.0)
        g.sortie("emis", pierre * caus * (g.un1(nuit) * g.sp("Caustiques", 1.6, "Caustiques")))
        fin(m)
        return m

    def maitre_mouille():
        """Bande mouillée du rebord, juste au-dessus de l'eau : assombrit la pierre et s'efface vers le haut (ligne irrégulière)."""
        m = nouveau("M_FontaineMouille", BM.BLEND_TRANSLUCENT, True)
        g = Graphe(m)
        WP = g.poswm()
        dz = WP.z - (CZ + Z_BASSIN)
        n = g.bruit(WP * 0.12, 1.0, 3)
        op = g.ramp(dz + (n - 0.5) * 3.0, 0.0, 6.5, 1.0, 0.0) * g.sp("Opacite", 0.55, "Aspect")
        g.sortie("base", (0.02, 0.015, 0.01))
        g.sortie("rug", 0.12)
        g.sortie("metal", 0.0)
        g.sortie("specular", 0.5)
        g.sortie("opacite", g.sat(op))
        fin(m)
        return m

    def maitre_nappe():
        m = nouveau("M_FontaineNappe", BM.BLEND_TRANSLUCENT, True, translucency_lighting_mode=unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        g = Graphe(m)
        T, WP, uv = temps(g), g.poswm(), g.uv()
        C = g.vp("Centre", (CX, CY, CZ), "Position")
        brins, chute = g.sp("Brins", 60.0, "Nappe"), g.sp("Chute", 1.2, "Nappe")
        op = g.custom(HLSL_NAPPE_OP, {"UV": uv, "T": T, "Brins": brins, "Chute": chute, "Opac": g.sp("Opacite", 0.30, "Nappe")}, 1, "nappe_opacite")
        g.sortie("opacite", op)
        g.sortie("base", g.vp("Couleur", (0.80, 0.90, 0.97), "Nappe"))
        g.sortie("rug", g.sp("Rugosite", 0.06, "Nappe"))
        g.sortie("metal", 0.0)
        g.sortie("specular", 0.7)
        g.sortie("emis", g.vp("Emission", (0.10, 0.14, 0.17), "Nappe") * EM)
        g.sortie("wpo", g.custom(HLSL_NAPPE_WPO, {"WP": WP, "C": C, "T": T, "UV": uv, "Brins": brins}, 3, "nappe_festons"))
        fin(m)
        return m

    def maitre_jet():
        m = nouveau("M_FontaineJet", BM.BLEND_TRANSLUCENT, True, translucency_lighting_mode=unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        g = Graphe(m)
        T, uv = temps(g), g.uv()
        g.sortie("opacite", g.custom(HLSL_JET_OP, {"UV": uv, "T": T, "Opac": g.sp("Opacite", 0.8, "Jet")}, 1, "jet_opacite"))
        g.sortie("base", g.vp("Couleur", (0.85, 0.93, 1.0), "Jet"))
        g.sortie("rug", 0.05)
        g.sortie("metal", 0.0)
        g.sortie("specular", 0.7)
        g.sortie("emis", g.vp("Emission", (0.12, 0.16, 0.2), "Jet") * EM)
        fin(m)
        return m

    def maitre_ecume():
        m = nouveau("M_FontaineEcume", BM.BLEND_TRANSLUCENT, True, translucency_lighting_mode=unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        g = Graphe(m)
        T, WP, uv = temps(g), g.poswm(), g.uv()
        n1 = g.bruit(WP * 0.25 + g.app(g.app(T * 5.0, T * -3.0), 0.0), 1.0, 3)
        n2 = g.bruit(WP * 0.7 + g.app(g.app(T * -7.0, T * 6.0), 0.0), 1.0, 2)
        mousse = g.ss(0.42, 0.62, n1 * 0.7 + n2 * 0.5)
        bord = g.ss(0.0, 0.3, uv.y) * (g.un1(g.ss(0.55, 1.0, uv.y)))
        g.sortie("opacite", g.sat(mousse * bord * g.sp("Opacite", 0.75, "Ecume") * 1.4))
        g.sortie("base", (0.92, 0.95, 0.97))
        g.sortie("rug", 0.5)
        g.sortie("metal", 0.0)
        g.sortie("specular", 0.4)
        fin(m)
        return m

    def maitre_gouttes():
        m = nouveau("M_FontaineGouttes", BM.BLEND_TRANSLUCENT, True, translucency_lighting_mode=unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING,
                    max_world_position_offset_displacement=1000.0, used_with_instanced_static_meshes=True)
        g = Graphe(m)
        T, WP, uv = temps(g), g.poswm(), g.uv()
        C = g.vp("Centre", (CX, CY, CZ), "Position")
        rn = X(g, g.n(unreal.MaterialExpressionPerInstanceRandom))
        cp = X(g, g.n(unreal.MaterialExpressionCameraPositionWS))
        ent = {"WP": WP, "C": C, "T": T, "Rn": rn, "CP": cp, "UV": uv}
        for nom, d in (("R0", 0.0), ("Rw", 10.0), ("Z0", 0.0), ("Zs", 0.0), ("Vh", 40.0), ("Vz", 120.0), ("Vie", 0.6), ("Taille", 0.8)):
            ent[nom] = g.sp(nom, d, "Emetteur")
        g.sortie("wpo", g.custom(HLSL_GOUTTES, ent, 3, "gouttes"))
        r = g.sqrt((uv.x - 0.5) * (uv.x - 0.5) + (uv.y - 0.5) * (uv.y - 0.5)) * 2.0
        g.sortie("opacite", g.sat(g.un1(g.ss(0.35, 1.0, r))) * g.sp("Opacite", 0.9, "Aspect"))
        g.sortie("base", (0.9, 0.95, 1.0))
        g.sortie("rug", 0.1)
        g.sortie("metal", 0.0)
        g.sortie("specular", 0.5)
        g.sortie("emis", g.vp("Emission", (0.5, 0.6, 0.7), "Aspect") * EM)
        fin(m)
        return m

    def maitre_invisible():
        m = nouveau("M_FontaineInvisible", BM.BLEND_MASKED, False)
        g = Graphe(m)
        g.sortie("base", (0.0, 0.0, 0.0))
        g.sortie("masque", 0.0)
        fin(m)
        return m

    EM = 2.25                                         # unité d'émission (voir materiaux_ue.EM_UNITE)

    def instance(nom, parent, scal=None, vec=None):
        chemin = f"{F}/{nom}"
        if EAL.does_asset_exist(chemin):
            mi = unreal.load_asset(chemin)
        else:
            mi = AT.create_asset(nom, F, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, parent)
        for k, v in (scal or {}).items():
            MEL.set_material_instance_scalar_parameter_value(mi, k, v)
        for k, v in (vec or {}).items():
            MEL.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*v, 1.0))
        for kv in (ENV.get("VC_FONT") or "").split(","):                   # essais : VC_FONT="Absorption=0.01 0.003 0.004,Opacite=0.5"
            if "=" in kv:
                k, v = kv.split("=", 1)
                vals = [float(x) for x in v.split()]
                try:
                    if len(vals) == 1:
                        MEL.set_material_instance_scalar_parameter_value(mi, k, vals[0])
                    else:
                        MEL.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*vals[:3], 1.0))
                except Exception:
                    pass
        EAL.save_loaded_asset(mi)
        return mi

    # émetteurs de gouttes : (nom, nombre de copies, paramètres) ; centimètres au-dessus du jardin, cm/s
    EMETTEURS = [
        ("Eclaboussures_bassin", 320, dict(R0=57.0, Rw=16.0, Z0=Z_BASSIN, Zs=Z_BASSIN, Vh=42.0, Vz=135.0, Vie=0.55, Taille=0.8)),
        ("Eclaboussures_vasque1", 120, dict(R0=33.5, Rw=7.0, Z0=VASQUES[0][0], Zs=VASQUES[0][0], Vh=28.0, Vz=80.0, Vie=0.42, Taille=0.6)),
        ("Eclaboussures_vasque2", 70, dict(R0=19.5, Rw=4.0, Z0=VASQUES[1][0], Zs=VASQUES[1][0], Vh=20.0, Vz=60.0, Vie=0.36, Taille=0.5)),
        ("Jet", 170, dict(R0=0.0, Rw=0.5, Z0=Z_BUSE, Zs=VASQUES[2][0], Vh=24.0, Vz=300.0, Vie=0.95, Taille=0.55)),
    ]

    def etape_assets():
        EAL.make_directory(F)
        # maillages hors Nanite (matériaux translucides, aucune collision)
        ui = unreal.FbxImportUI()
        for k, v in (("import_mesh", True), ("import_textures", False), ("import_materials", False), ("import_as_skeletal", False), ("import_animations", False),
                     ("automated_import_should_detect_type", False), ("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH)):
            ui.set_editor_property(k, v)
        sm = ui.static_mesh_import_data
        for k, v in (("build_nanite", False), ("vertex_color_import_option", unreal.VertexColorImportOption.IGNORE), ("generate_lightmap_u_vs", False),
                     ("auto_generate_collision", False), ("combine_meshes", True), ("convert_scene", True), ("convert_scene_unit", True), ("force_front_x_axis", False),
                     ("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS), ("remove_degenerates", True), ("import_uniform_scale", 1.0)):
            sm.set_editor_property(k, v)
        a_faire = [p for p in PIECES if FORCE or not EAL.does_asset_exist(f"{F}/SM_Fontaine_{p}") or
                   (FBX / f"SM_Fontaine_{p}.fbx").stat().st_mtime > (PROJET / "Content" / "Fontaine" / f"SM_Fontaine_{p}.uasset").stat().st_mtime]
        tasks = []
        for p in a_faire:
            t = unreal.AssetImportTask()
            t.filename = str(FBX / f"SM_Fontaine_{p}.fbx")
            t.destination_path = F
            t.destination_name = f"SM_Fontaine_{p}"
            t.automated, t.save, t.replace_existing, t.replace_existing_settings = True, False, True, True
            t.factory = unreal.FbxFactory()
            t.options = ui
            tasks.append(t)
        if tasks:
            AT.import_asset_tasks(tasks)
        for t, p in zip(tasks, a_faire):
            objs = [o for o in t.get_objects() if isinstance(o, unreal.StaticMesh)]
            if not objs:
                raise RuntimeError("maillage non importé : " + p)
            EAL.save_loaded_asset(objs[0])
        log("maillages importés :", a_faire)
        # matériaux et instances
        mats = {"eau": maitre_eau() if (ENV.get("VC_EAU") or "slw") == "slw" else maitre_eau_translucide(), "fond": maitre_fond(), "mouille": maitre_mouille(), "nappe": maitre_nappe(), "jet": maitre_jet(), "ecume": maitre_ecume(),
                "goutte": maitre_gouttes(), "inv": maitre_invisible()}
        mi = {"eau": instance("MI_FontaineEau", mats["eau"]), "fond": instance("MI_FontaineFond", mats["fond"]),
              "mouille": instance("MI_FontaineMouille", mats["mouille"]), "jet": instance("MI_FontaineJet", mats["jet"]),
              "ecume": instance("MI_FontaineEcume", mats["ecume"]), "inv": instance("MI_FontaineInvisible", mats["inv"])}
        for k, brins, chute in ((1, 70.0, 1.23), (2, 48.0, 0.66), (3, 34.0, 0.39)):
            mi[f"nappe{k}"] = instance(f"MI_FontaineNappe{k}", mats["nappe"], {"Brins": brins, "Chute": chute})
        for nom, n, p in EMETTEURS:
            mi["g_" + nom] = instance("MI_Fontaine_" + nom, mats["goutte"], {k: float(v) for k, v in p.items()})
        for echec in graphe_mat.ECHECS:
            log("graphe :", echec)
        graphe_mat.ECHECS.clear()
        # emplacements des maillages
        for p, slots in (("Eau", {"eau": "eau"}), ("Fond", {"fond": "fond"}), ("Mouille", {"mouille": "mouille"}), ("Jet", {"jet": "jet"}), ("Ecume", {"ecume": "ecume"}),
                         ("Nappes", {"nappe1": "nappe1", "nappe2": "nappe2", "nappe3": "nappe3"})):
            mesh = unreal.load_asset(f"{F}/SM_Fontaine_{p}")
            for i, st in enumerate(mesh.get_editor_property("static_materials")):
                nom = str(st.get_editor_property("material_slot_name"))
                if nom in slots:
                    mesh.set_material(i, mi[slots[nom]])
                else:
                    log("emplacement inconnu :", p, nom)
            EAL.save_loaded_asset(mesh)
        return mi

    # -------------------------------------------------------------- niveau
    def etape_placer(mi=None):
        les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
        ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
        eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        if "L_VieuxCarre" not in str(ues.get_editor_world().get_name()):
            if not les.load_level(f"{JEU}/L_VieuxCarre"):
                raise RuntimeError("niveau introuvable")
        if mi is None:
            mi = {k: unreal.load_asset(f"{F}/MI_Fontaine{k}") for k in ("Eau", "Fond", "Mouille", "Jet", "Ecume", "Invisible")}
        lb = unreal.WorldPartitionBlueprintLibrary
        guids = [d.guid for d in lb.get_actor_descs() if str(d.label) == "U_jackson_square" or str(d.folder_path).startswith(DOSSIER)]
        if guids:
            lb.load_actors(guids)
        for a in list(eas.get_all_level_actors()):
            if str(a.get_folder_path()).startswith(DOSSIER):
                eas.destroy_actor(a)
        centre_ = unreal.Vector(CX, CY, CZ)

        def pose(cls, label, mesh=None):
            a = eas.spawn_actor_from_class(cls, centre_, unreal.Rotator(0, 0, 0))
            a.set_actor_label(label)
            a.set_folder_path(DOSSIER)
            try:
                a.set_editor_property("is_spatially_loaded", False)
            except Exception as e:
                log("is_spatially_loaded non réglé :", str(e)[:60])
            return a
        for p, ombre in (("Eau", False), ("Fond", False), ("Mouille", False), ("Nappes", False), ("Jet", False), ("Ecume", False)):
            a = pose(unreal.StaticMeshActor, "Fontaine_" + p)
            c = a.get_component_by_class(unreal.StaticMeshComponent)
            c.set_static_mesh(unreal.load_asset(f"{F}/SM_Fontaine_{p}"))
            c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            c.set_cast_shadow(False)
        bp = unreal.load_asset(f"{JEU}/BP_Modules")
        quad = unreal.load_asset(f"{F}/SM_Fontaine_Goutte")
        for nom, n, p in EMETTEURS:
            a = pose(bp.generated_class(), "Fontaine_" + nom)
            c = a.get_component_by_class(unreal.InstancedStaticMeshComponent)
            c.set_static_mesh(quad)
            m = unreal.load_asset(f"{F}/MI_Fontaine_{nom}")
            for i in range(len(quad.get_editor_property("static_materials"))):
                c.set_material(i, m)
            c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            c.set_cast_shadow(False)
            c.add_instances([unreal.Transform(unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0), unreal.Vector(1, 1, 1)) for _ in range(n)], False, False)
        # eau et filets d'origine du monument : remplacés (la surface `pool` et les filets fixes `spray` de blender/square.py deviennent invisibles)
        masque = unreal.load_asset(f"{F}/MI_FontaineInvisible")
        n = 0
        for a in eas.get_all_level_actors():
            if a.get_actor_label() == "U_jackson_square":
                c = a.get_component_by_class(unreal.StaticMeshComponent)
                for i, st in enumerate(c.get_editor_property("static_mesh").get_editor_property("static_materials")):
                    if str(st.get_editor_property("material_slot_name")) in ("pool", "spray"):
                        c.set_material(i, masque)
                        n += 1
        les.save_current_level()
        log("fontaine placée en", (round(CX), round(CY), round(CZ)), "; emplacements d'origine masqués :", n)

    def main():
        log("sous-étapes :", SOUS)
        if "blender" in SOUS:
            etape_blender()
        mi = None
        if "assets" in SOUS:
            mi = etape_assets()
        if "placer" in SOUS:
            etape_placer()
        log("terminé")


if __name__ == "__main__" and unreal:
    main()
