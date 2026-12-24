"""Météo : ressources et shaders de VCMeteo (/Game/Meteo). Appelé par l'étape `materiaux` (materiaux_ue.py) ; seul : UnrealEditor-Cmd <projet> -run=pythonscript -script=.../meteo.py -nullrhi (docs/UNREAL.md, « Météo »).

  MPC_Meteo   Pluie (0 à 1), Murs (façades mouillées, 0 à 1), Abri (centre x, centre y, demi-côté, hauteur de la prise de vue, cm ; 0 : pas de carte)
  RT_Abri     distance vue de dessus : hauteur du premier toit au-dessus de chaque point ; écrite par le greffon
  M_Pluie     traits de pluie, M_Eclat : éclaboussures ; un plan par goutte, tout est placé par le matériau autour de la caméra, rien sous un toit
`mouille_murs` et `ronds` : morceaux de graphe pour M_Surface.
"""
import unreal

DOS = "/Game/Meteo"
EAL = unreal.EditorAssetLibrary
SCALAIRES = {"Pluie": 0.0, "Murs": 0.0}

# hauteur du toit au-dessus du point (cm) ; 1 = exposé à la pluie. La prise de vue regarde vers le bas, haut de l'image vers +x, droite vers +y
TOIT = """
float2 auv = float2((%(p)s.y - Ab.y) / (2.0 * Ab.z) + 0.5, 0.5 - (%(p)s.x - Ab.x) / (2.0 * Ab.z));
bool acarte = Ab.z > 1.0 && all(auv > 0.002) && all(auv < 0.998);
float toit = acarte ? Ab.w - Tex.SampleLevel(TexSampler, auv, 0).r : -100000.0;
"""


def assets():
    EAL.make_directory(DOS)
    at = unreal.AssetToolsHelpers.get_asset_tools()
    c = unreal.load_asset(f"{DOS}/MPC_Meteo") if EAL.does_asset_exist(f"{DOS}/MPC_Meteo") else None
    if c is None:
        c = at.create_asset("MPC_Meteo", DOS, unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
        ps = []
        for nom, v in SCALAIRES.items():
            p = unreal.CollectionScalarParameter()
            p.set_editor_property("parameter_name", nom)
            p.set_editor_property("default_value", v)
            ps.append(p)
        c.set_editor_property("scalar_parameters", ps)
        q = unreal.CollectionVectorParameter()
        q.set_editor_property("parameter_name", "Abri")
        q.set_editor_property("default_value", unreal.LinearColor(0, 0, 0, 0))
        c.set_editor_property("vector_parameters", [q])
        EAL.save_loaded_asset(c)
    if not EAL.does_asset_exist(f"{DOS}/RT_Abri"):
        r = at.create_asset("RT_Abri", DOS, unreal.TextureRenderTarget2D, unreal.TextureRenderTargetFactoryNew())
        r.set_editor_property("render_target_format", unreal.TextureRenderTargetFormat.RTF_R32F)
        r.set_editor_property("size_x", 1024)
        r.set_editor_property("size_y", 1024)
        r.set_editor_property("clear_color", unreal.LinearColor(0, 0, 0, 0))
        EAL.save_loaded_asset(r)


def _carte(g):
    from graphe_mat import X
    return X(g, g.n("TextureObjectParameter", parameter_name="TexAbri", texture=unreal.load_asset(f"{DOS}/RT_Abri"), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, group="Meteo"))


def _abri4(g):
    """Les quatre composantes du vecteur Abri (la sortie par défaut d'un paramètre de collection en a quatre)."""
    return g.mpc(f"{DOS}/MPC_Meteo", "Abri")


# Mouillé selon la pluie : x = mur mouillé, y = film brillant, z = part exposée (sols), w = mouillé des sols et des toits que la nuit ne mouillait pas
MOUILLE = """
if (Murs < 0.005 && Pl < 0.005) return float4(0.0, 0.0, 1.0, 0.0);
float mur = 1.0 - smoothstep(0.35, 0.8, abs(N.z)), haut = smoothstep(0.35, 0.8, N.z);
float3 Q = P + float3(N.xy, 0.0) * 45.0 * mur;
""" + TOIT % {"p": "Q"} + """
float expo = 1.0 - smoothstep(25.0, 70.0, toit - P.z);
float3 Q2 = P + float3(N.xy, 0.0) * 110.0 * mur;
float2 buv = float2((Q2.y - Ab.y) / (2.0 * Ab.z) + 0.5, 0.5 - (Q2.x - Ab.x) / (2.0 * Ab.z));
float toit2 = acarte ? Ab.w - Tex.SampleLevel(TexSampler, saturate(buv), 0).r : -100000.0;
float expo2 = 1.0 - smoothstep(25.0, 70.0, toit2 - P.z);
float lod = clamp(log2(max(Dist * 0.004, 1.0)), 0.0, 8.0);
float2 m = float2(P.x + P.y, -P.z) * 0.01;
float a = Us.SampleLevel(UsSampler, float2(m.x / 2.6, m.y / 21.0), lod).r, b = Us.SampleLevel(UsSampler, float2(m.x / 0.9 + 0.31, m.y / 9.0), lod).g;
float large = Us.SampleLevel(UsSampler, m / 11.0, lod).b;
// coulures sombres qui descendent des corniches, embruns au pied, humidité diffuse
float coule = smoothstep(0.62 - 0.45 * Murs, 0.95 - 0.35 * Murs, a * 0.65 + b * 0.35);
float pied = smoothstep(95.0, 5.0, P.z + 35.0 * large) * max(expo2, 0.25 * expo);
float wm = mur * Murs * saturate(max(max(coule, 0.5 * Murs * large + 0.3) * lerp(0.3, 1.0, expo), pied));
// filets d'eau qui glissent, par temps de pluie seulement
float film = 0.0;
if (Pl > 0.01 && mur > 0.1 && Dist < 2500.0)
{
  float f = Us.SampleLevel(UsSampler, float2(m.x / 0.55, m.y / 6.0 - T * 0.05), lod).g * Us.SampleLevel(UsSampler, float2(m.x / 0.31 + 0.5, m.y / 3.5 - T * 0.11), lod).r;
  film = smoothstep(0.42, 0.7, f) * wm * expo * Pl * saturate((2500.0 - Dist) / 800.0);
}
return float4(wm, film, lerp(1.0, expo, saturate(Pl * 3.0)), haut * saturate(Pl * 2.0) * expo);
"""

# ronds de pluie sur l'eau : pente (x, y) ; trois couches de cases décalées
RONDS = """
if (Pl < 0.01 || Dist > 1800.0 || Nz < 0.8 || Eau < 0.05) return float2(0.0, 0.0);
float2 s = 0.0;
for (int k = 0; k < 3; k++)
{
  float2 q = P.xy / (24.0 + 9.0 * k) + k * float2(3.7, 8.1);
  float2 c = floor(q);
  float3 h = frac(sin(float3(dot(c, float2(127.1, 311.7)), dot(c, float2(269.5, 183.3)), dot(c, float2(419.2, 371.9)))) * 43758.5453);
  float t = T * (1.1 + 0.5 * h.z) + h.x * 7.0;
  float n = floor(t), f = t - n;
  float2 o = 0.3 + 0.4 * frac(h.xy * (n + 1.37) * 7.31);
  if (frac(h.z * (n + 2.1) * 5.17) > 0.25 + 0.75 * Pl) continue;
  float2 d = frac(q) - o;
  float r = length(d), x = (r - f * 0.42) * 38.0;
  s += d / max(r, 0.001) * sin(x) * exp(-x * x * 0.12) * (1.0 - f) * (1.0 - f);
}
return s * 0.35 * Eau * saturate((1800.0 - Dist) / 900.0);
"""


def mouille(g, p, normale, usure, dist):
    from graphe_mat import SAMPLEURS, X
    us = X(g, g.n("TextureObjectParameter", parameter_name="TexUsureObj", texture=unreal.load_asset(usure), sampler_type=SAMPLEURS["lin"], group="Usure"))
    return g.custom(MOUILLE, {"P": p, "N": normale, "T": X(g, g.n("Time")), "Dist": dist, "Murs": g.mpc(f"{DOS}/MPC_Meteo", "Murs"), "Pl": g.mpc(f"{DOS}/MPC_Meteo", "Pluie"),
                              "Ab": _abri4(g), "Tex": _carte(g), "Us": us}, 4, "meteo_mouille")


def ronds(g, p, nz, eau, dist):
    from graphe_mat import X
    return g.custom(RONDS, {"P": p, "Nz": nz, "T": X(g, g.n("Time")), "Dist": dist, "Pl": g.mpc(f"{DOS}/MPC_Meteo", "Pluie"), "Eau": eau}, 2, "meteo_ronds")


# ------------------------------------------------------------------ gouttes
CHUTE = """
float3 B = float3(2400.0, 2400.0, 1600.0);
float3 V = float3(90.0 + 60.0 * sin(T * 0.37), 60.0 * sin(T * 0.23), -900.0 - 250.0 * R.w);      // le vent tourne lentement ; D : son intégrale
float3 D = float3(90.0 * T - 162.0 * cos(T * 0.37), -261.0 * cos(T * 0.23), V.z * T);
float3 q = R.xyz * B + frac(D / B) * B;
float3 C = (frac((q - Cam) / B) - 0.5) * B + Cam;
""" + TOIT % {"p": "C"} + """
float d = length(C - Cam);
float vu = step(R.w, Pl) * step(toit, C.z) * step(70.0, d);
float3 ax = normalize(V), co = normalize(cross(ax, C - Cam) + 0.0001);
float l = lerp(28.0, 60.0, R.x), w = max(0.16, d * 0.00042);
return C + (ax * (UV.y - 0.5) * l + co * (UV.x - 0.5) * w * 2.0) * vu - (1.0 - vu) * float3(0.0, 0.0, 100000.0) - P;
"""
ECLAT = """
float per = T * (3.2 + R.w) + R.z * 9.0, n = floor(per), f = per - n;
float2 h = frac(sin(float2(dot(R.xy + n * 0.013, float2(127.1, 311.7)), dot(R.yx + n * 0.017, float2(269.5, 183.3)))) * 43758.5453);
float2 B = float2(1500.0, 1500.0);
float2 c = (frac((h * B - Cam.xy) / B) - 0.5) * B + Cam.xy;
float3 C = float3(c, 0.0);
""" + TOIT % {"p": "C"} + """
C.z = toit;
float d = length(C - Cam);
float vu = step(R.w, Pl) * step(-5000.0, toit) * step(toit, Cam.z + 300.0) * step(60.0, d);
float3 co = normalize(float3(-(C - Cam).y, (C - Cam).x, 0.0) + 0.0001);
float t = lerp(1.6, 4.0, R.z) * (0.4 + f);
return C + (co * (UV.x - 0.5) * t * 1.6 + float3(0.0, 0.0, 1.0) * (1.0 - UV.y) * t) * vu - (1.0 - vu) * float3(0.0, 0.0, 100000.0) - P;
"""


def _goutte(nom, code, opacite):
    import ambiance
    import graphe_mat
    from graphe_mat import Graphe, X
    if not EAL.does_asset_exist(f"{DOS}/{nom}"):
        unreal.AssetToolsHelpers.get_asset_tools().create_asset(nom, DOS, unreal.Material, unreal.MaterialFactoryNew())
    m = unreal.load_asset(f"{DOS}/{nom}")
    unreal.MaterialEditingLibrary.delete_all_material_expressions(m)
    ambiance.regle(m, two_sided=True, used_with_instanced_static_meshes=True, blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, shading_model=unreal.MaterialShadingModel.MSM_UNLIT)
    g = Graphe(m)
    r = [g.inst1(i, 0.5) for i in range(4)]
    R = g.app(g.app(g.app(r[0], r[1]), r[2]), r[3])
    uv, T = g.uv(), X(g, g.n("Time"))
    g.sortie("wpo", g.custom(code, {"P": g.poswm(), "UV": uv, "R": R, "T": T, "Cam": X(g, g.n(unreal.MaterialExpressionCameraPositionWS)), "Pl": g.mpc(f"{DOS}/MPC_Meteo", "Pluie"),
                                    "Ab": _abri4(g), "Tex": _carte(g)}, 3, nom))
    nuit = g.mpc("/Game/Ville/Materiaux/MPC_Ville", "Nuit")
    ton = g.lerp(g.k_((0.62, 0.66, 0.7)), g.k_((0.34, 0.34, 0.32)), nuit) * g.sp("Eclat", 1.0, "Aspect")
    adapt = X(g, g.n(unreal.MaterialExpressionEyeAdaptationInverse))
    g.sortie("emis", g.custom("return C * A;", {"C": ton, "A": adapt}, 3, "clarte"))
    g.sortie("opacite", g.custom(opacite, {"UV": uv, "R": R, "T": T, "Op": g.sp("Opacite", 0.22, "Aspect")}, 1, "opacite"))
    for e in graphe_mat.ECHECS:
        unreal.log_warning(f"[meteo] {nom} : {e}")
    del graphe_mat.ECHECS[:]
    try:
        unreal.MaterialEditingLibrary.recompile_material(m)
    except RuntimeError as e:                                       # sans carte graphique (-nullrhi) : compilé à la première ouverture
        unreal.log(f"[meteo] {nom} non compilé ici : {str(e)[:60]}")
    EAL.save_loaded_asset(m)


def matieres():
    _goutte("M_Pluie", CHUTE, "float x = abs(UV.x * 2.0 - 1.0); return Op * (1.0 - x * x) * smoothstep(0.0, 0.35, UV.y) * smoothstep(1.0, 0.8, UV.y) * (0.5 + 0.5 * R.y);")
    _goutte("M_Eclat", ECLAT, "float f = frac(T * (3.2 + R.w) + R.z * 9.0); float x = abs(UV.x * 2.0 - 1.0), y = 1.0 - UV.y;\n"
            "float couronne = exp(-x * x * 3.5 - y * 2.2) * smoothstep(1.0, 0.7, x) * smoothstep(1.0, 0.6, y);\nreturn Op * 1.3 * couronne * (1.0 - f) * (1.0 - f);")
    unreal.log("[meteo] M_Pluie et M_Eclat écrits")


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(unreal.Paths.project_dir()) + "../scripts")
    assets()
    matieres()
