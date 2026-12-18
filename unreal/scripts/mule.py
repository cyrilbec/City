"""Mule des calèches : poil procédural et pattes qui marchent (voir docs/UNREAL.md, « Mule »).

Sans interface ni carte graphique :
    UnrealEditor-Cmd.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject -run=pythonscript
        -script=E:/Cities/CityGame/unreal/scripts/mule.py -nullrhi -unattended -nosplash -stdout
(environ 40 s ; verrou_ue, voir docs/UNREAL.md). Étape appelée aussi par `foule.py` (sous-étape `mules`) et par `materiaux_ue.py` (M_Mule).

Sous-étapes (VC_MULE, séparées par des virgules, défaut : materiau,bp,placer) :
    materiau   /Game/Ville/Materiaux/M_Mule (maître) et MI_mulecoat (l'instance qu'utilise déjà SM_mule : les mules figées de la ville et le composant
               « Mule » de BP_Voiture) : poil, masques de la robe, relief fin du poil, et animation de la marche par décalage des sommets ;
    bp         BP_Voiture refait seul (VC_AGENTS=BP_Voiture) : variable `Marche` et fin du graphe de Tick (voir `foule.marche_mule`) qui envoie la phase de la
               foulée (Dist x N / L, N entier : sans saut au bouclage de la spline) et l'amplitude (Marche : 1 en marche, 0 à l'arrêt, lissée) au matériau par les données primitives
               personnalisées 0 et 1 ;
    placer     foule.etape_placer : la foule est recréée avec la nouvelle classe (voitures, calèches, mules ; environ 20 s).
VC_FORCE=1 refait le maître (le matériau) ; sinon rien n'est refait s'il existe.

Aucun UV ni couleur de sommet sur le maillage (module `mule` de Blender, remaillé en voxels) : tous les masques viennent de la position dans le
repère du maillage (cm ; X latéral, Y vers l'avant, Z vers le haut ; pattes avant vers Y = +52 à +62, arrière vers Y = -55 à -83 ; tête vers Y = +110 à +155, z 140 à 200 ; oreilles à z > 184).
"""
import os
import sys
import time
from pathlib import Path

import unreal

ENV = os.environ
T0 = time.time()
FORCE = ENV.get("VC_FORCE") == "1"
SOUS = [e for e in (ENV.get("VC_MULE") or "materiau,bp,placer").split(",") if e]
MAT = "/Game/Ville/Materiaux"
AT = unreal.AssetToolsHelpers.get_asset_tools()
EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary

# ------------------------------------------------------------------ HLSL (repère du maillage, cm)
# macros : bruit de valeur lissé (VN) et bruit « poil » (STRAND : cellules allongées le long du poil, couché vers l'arrière sur le tronc, vertical sur les pattes)
MACROS = """
#define VN(P,OUT) { float3 i_=floor(P); float3 f_=frac(P); f_=f_*f_*(3.0-2.0*f_); float a_=frac(sin(dot(i_,float3(127.1,311.7,74.7)))*43758.5453); float b_=frac(sin(dot(i_+float3(1,0,0),float3(127.1,311.7,74.7)))*43758.5453); float c_=frac(sin(dot(i_+float3(0,1,0),float3(127.1,311.7,74.7)))*43758.5453); float d_=frac(sin(dot(i_+float3(1,1,0),float3(127.1,311.7,74.7)))*43758.5453); float e_=frac(sin(dot(i_+float3(0,0,1),float3(127.1,311.7,74.7)))*43758.5453); float g_=frac(sin(dot(i_+float3(1,0,1),float3(127.1,311.7,74.7)))*43758.5453); float h_=frac(sin(dot(i_+float3(0,1,1),float3(127.1,311.7,74.7)))*43758.5453); float k_=frac(sin(dot(i_+float3(1,1,1),float3(127.1,311.7,74.7)))*43758.5453); OUT = lerp(lerp(lerp(a_,b_,f_.x),lerp(c_,d_,f_.x),f_.y), lerp(lerp(e_,g_,f_.x),lerp(h_,k_,f_.x),f_.y), f_.z); }
#define STRAND(P,OUT) { float lg_=smoothstep(104.0,80.0,P.z); float3 qa_=float3(P.x*1.5, lerp(P.y*0.4,P.y*1.5,lg_), lerp(P.z*1.5,P.z*0.45,lg_)); float na_; float nb_; VN(qa_,na_); float3 qb_=qa_*2.9+17.3; VN(qb_,nb_); OUT = na_*0.6+nb_*0.4; }
"""

# Marche. Entrées : PL (position locale au repos), Ph (phase en cycles), Mr (amplitude 0..1), Tm (temps du jeu, s), Rd (hasard de la copie). Sortie : position locale déplacée.
# Repère du maillage : cm, Y vers l'avant (voir « Repères » dans le module de Blender, blender/vehicles.py : mule).
# - oreilles : elles pivotent autour de leur base, de temps en temps (une secousse toutes les 4 à 5 s par oreille, une fois sur deux ou trois, au hasard de la copie) et se balancent
#   lentement, même à l'arrêt ; masque : au-dessus de la nuque (z > 184 cm) et à plus de 3 cm de l'axe (la crête de la crinière n'en fait pas partie) ;
# - queue : léger balancement permanent, plus ample en marche ;
# - pas à quatre temps (arrière gauche, avant gauche, arrière droit, avant droit : décalages 0, 1/4, 1/2, 3/4), appui sur 62 % du cycle (le pied recule à vitesse
#   constante), puis oscillation avec flexion du genou (devant) ou du jarret (derrière). Une patte = cylindre autour de son axe (x, Y selon la hauteur) fondu en
#   hauteur sous l'épaule ou la hanche, pour que le ventre ne suive pas. L'arc que décrit le pied autour de la hanche est compensé en hauteur : le sabot reste
#   posé pendant l'appui, et ne se lève que par la flexion ;
# - hochement de la tête et de l'encolure à chaque foulée autour de la base de l'encolure (réduit : la bride et les rênes de la calèche ne bougent pas) ;
# - le corps monte et descend un peu à chaque pas.
HLSL_MARCHE = """
float TAU = 6.2831853;
float3 q = PL;
float sgn = PL.x >= 0.0 ? 1.0 : -1.0;
// ---- oreilles
{
    float e = sgn > 0.0 ? 0.0 : 1.0;
    float wE = smoothstep(184.0, 192.0, PL.z) * smoothstep(2.5, 4.0, abs(PL.x));
    float tt = Tm + Rd * 53.0 + e * 2.3;
    float per = 4.0 + 1.3 * e;
    float kk = floor(tt / per);
    float uu = tt - kk * per;
    float st = frac(sin(kk * 12.9898 + e * 7.1 + Rd * 91.7) * 43758.5453);
    float flick = step(0.35, st) * exp(-uu * 3.5) * sin(uu * 22.0) * (0.5 + st);
    float a1 = (0.20 * flick + 0.07 * sin(tt * 0.55 + e * 2.0)) * wE;
    float a2 = sgn * (0.14 * flick + 0.06 * sin(tt * 0.37 + e * 4.0)) * wE;
    float2 pe = float2(118.0, 179.5);
    float2 r2 = q.yz - pe;
    float c1 = cos(a1); float s1 = sin(a1);
    q.yz = pe + float2(r2.x * c1 - r2.y * s1, r2.x * s1 + r2.y * c1);
    float2 pe2 = float2(sgn * 4.5, 179.5);
    float2 r3 = q.xz - pe2;
    float c2 = cos(a2); float s2 = sin(a2);
    q.xz = pe2 + float2(r3.x * c2 - r3.y * s2, r3.x * s2 + r3.y * c2);
}
// ---- queue : tronçon nu puis touffe de crins
float wt = (1.0 - smoothstep(6.0, 11.0, abs(PL.x))) * smoothstep(-86.0, -91.0, PL.y) * saturate((136.0 - PL.z) / 80.0) * step(52.0, PL.z);
q.x += wt * (2.5 * sin(Tm * 1.3 + Rd * 20.0) + 8.0 * Mr * sin(TAU * Ph + 1.0));
if (Mr < 0.002) return q;
// ---- pattes : g = 0 avant, g = 1 arrière
float bsin = sin(TAU * 2.0 * Ph + 0.4);
for (int g = 0; g < 2; g++)
{
    float off = g == 0 ? (sgn > 0.0 ? 0.75 : 0.25) : (sgn > 0.0 ? 0.5 : 0.0);
    float u = frac(Ph + off);
    float D = 0.62;
    float amp = (g == 0 ? 0.44 : 0.40) * Mr;
    float th; float sw = 0.0;
    if (u < D)
    {
        float s = u / D;
        th = amp * lerp(1.0 - 2.0 * s, cos(3.14159 * s), 0.2);
    }
    else
    {
        float v = (u - D) / (1.0 - D);
        th = -amp + 2.0 * amp * (v * v * (3.0 - 2.0 * v));
        sw = sin(3.14159 * v);
    }
    float zz = PL.z;
    float yc = g == 0 ? lerp(52.0, 56.0, saturate((105.0 - zz) / 70.0)) + 5.0 * saturate((35.0 - zz) / 30.0)
                      : (zz > 80.0 ? lerp(-55.0, -66.0, saturate((105.0 - zz) / 25.0)) : (zz > 53.0 ? lerp(-66.0, -83.0, (80.0 - zz) / 27.0) : lerp(-83.0, -64.0, saturate((53.0 - zz) / 45.0))));
    float xa = g == 0 ? 11.5 : 14.0;
    float dist = length(float2(abs(PL.x) - xa, PL.y - yc));
    float R = 9.0 + 10.0 * saturate((zz - 60.0) / 45.0);
    float cyl = (1.0 - smoothstep(R, R + 6.0, dist)) * smoothstep(2.0, 8.0, abs(PL.x));
    float2 pivH = g == 0 ? float2(52.0, 105.0) : float2(-55.0, 105.0);
    float2 pivK = g == 0 ? float2(55.5, 55.0) : float2(-83.0, 53.0);
    float phi = g == 0 ? -0.72 * sw * Mr : 0.55 * sw * Mr;
    float wk = (g == 0 ? smoothstep(62.0, 48.0, zz) : smoothstep(60.0, 46.0, zz)) * cyl;
    float wh = smoothstep(106.0, 72.0, zz) * cyl;
    float2 r = q.yz - pivK;
    float cp = cos(phi); float sp = sin(phi);
    float2 f2 = pivK + float2(r.x * cp - r.y * sp, r.x * sp + r.y * cp);
    q.yz = lerp(q.yz, f2, wk);
    r = q.yz - pivH;
    float ct = cos(th); float st2 = sin(th);
    float2 h2 = pivH + float2(r.x * ct - r.y * st2, r.x * st2 + r.y * ct);
    q.yz = lerp(q.yz, h2, wh);
    q.z -= wh * 105.0 * (1.0 - ct);
}
// ---- encolure et tête : hochement à chaque foulée autour de la base de l'encolure
float wn = smoothstep(55.0, 95.0, PL.y) * smoothstep(118.0, 140.0, PL.z);
float nod = 0.03 * Mr * sin(TAU * Ph + 0.3);
float2 rn = q.yz - float2(48.0, 128.0);
float cn = cos(nod); float sn = sin(nod);
q.yz = lerp(q.yz, float2(48.0, 128.0) + float2(rn.x * cn - rn.y * sn, rn.x * sn + rn.y * cn), wn);
// ---- le corps monte et descend un peu à chaque pas
q.z += 0.9 * Mr * bsin * smoothstep(60.0, 120.0, PL.z);
return q;
"""

# Robe. Entrées : PL (position locale au repos), NW (normale des sommets, monde), CV (direction vers la caméra), D (profondeur du pixel, cm).
# Sortie : (couleur de base, rugosité).
HLSL_ROBE = MACROS + """
float x = PL.x; float y = PL.y; float z = PL.z;
float fine = 1.0 - smoothstep(350.0, 1500.0, D);
float strand; STRAND(PL, strand);
strand = 0.5 + (strand - 0.5) * fine;
float3 pm = PL * 0.22; float m1; VN(pm, m1);
float3 pb = PL * 0.045 + 5.0; float m2; VN(pb, m2);
float3 ps = PL * float3(0.5, 0.12, 0.5) + 31.0; float sm; VN(ps, sm);
float tone = (0.68 + 0.64 * strand) * (0.9 + 0.2 * sm) * (0.88 + 0.24 * m1) * (0.88 + 0.24 * m2);
float3 cB = float3(0.052, 0.023, 0.011);          // brun-bai (linéaire)
float3 cL = float3(0.19, 0.13, 0.092);            // ventre, museau, dessous de la gorge : poil clair
float3 cD = float3(0.017, 0.012, 0.010);          // crinière, queue, oreilles, bas des pattes
float3 c = cB * float3(1.0 + 0.16 * (m2 - 0.5), 1.0, 1.0 - 0.25 * (m2 - 0.5));
float belly = smoothstep(0.05, -0.55, NW.z) * smoothstep(118.0, 90.0, z);
float jaw = smoothstep(0.1, -0.5, NW.z) * smoothstep(108.0, 128.0, y) * 0.8;
float muzzle = smoothstep(138.0, 152.0, y);
c = lerp(c, cL, saturate(belly + jaw + muzzle * 0.95));
// bas des pattes sombre, sabots noirs
float lowleg = smoothstep(70.0, 28.0, z) * smoothstep(-6.0, 6.0, abs(y) - 40.0);
c = lerp(c, cD * 1.7, lowleg * 0.8);
float hoof = smoothstep(10.0, 7.0, z);
c = lerp(c, cD * 0.7, hoof);
// crinière : arête du dessus de l'encolure ; oreilles : bouts sombres ; queue
float mane = smoothstep(-2.5, 1.0, z - (136.25 + 0.4415 * y)) * (1.0 - smoothstep(3.5, 6.0, abs(x))) * smoothstep(20.0, 30.0, y) * smoothstep(100.0, 90.0, y);
float ear = smoothstep(190.0, 204.0, z) * smoothstep(2.5, 4.0, abs(x));
float tail = (1.0 - smoothstep(6.0, 11.0, abs(x))) * smoothstep(-86.0, -90.0, y) * smoothstep(128.0, 108.0, z) * step(52.0, z);
float dark = saturate(mane + ear * 0.85 + tail);
c = lerp(c, cD, dark);
c *= lerp(1.0, tone, 1.0 - 0.4 * hoof);
// oeil : petite tache noire luisante de chaque côté de la tête
float3 pe = float3(abs(x) - 7.8, y - 123.6, z - 165.1);
float eye = smoothstep(2.9, 1.8, length(pe));
c = lerp(c, float3(0.004, 0.003, 0.003), eye);
// lisière claire du poil à contre-jour
float rim = pow(1.0 - saturate(dot(NW, CV)), 3.0);
c += float3(0.075, 0.055, 0.04) * rim * (1.0 - dark) * (1.0 - hoof);
float rough = saturate(0.82 + 0.14 * (strand - 0.5));
rough = lerp(rough, 0.45, hoof);
rough = lerp(rough, 0.08, eye);
return float4(c, rough);
"""

# Relief du poil : gradient (repère du maillage) du bruit de poil par différences finies, remis en espace tangent par deux transformations de vecteur.
HLSL_GRAIN = MACROS + """
float fine = 1.0 - smoothstep(150.0, 900.0, D);
float e = 0.35;
float h0; float hx; float hy; float hz;
STRAND(PL, h0);
float3 pa = PL + float3(e, 0, 0); STRAND(pa, hx);
float3 pb2 = PL + float3(0, e, 0); STRAND(pb2, hy);
float3 pc = PL + float3(0, 0, e); STRAND(pc, hz);
return float3(hx - h0, hy - h0, hz - h0) / e * 0.28 * fine;
"""

HLSL_NORMALE = """
return normalize(float3(-G.x, -G.y, 1.0));
"""


def log(*a):
    print(f"[mule {time.time() - T0:7.1f}s]", *a, flush=True)
    unreal.log_warning("[mule] " + " ".join(str(x) for x in a))


def regle(e, **props):
    for k, v in props.items():
        try:
            e.set_editor_property(k, v)
        except Exception as ex:
            log("propriété ignorée", type(e).__name__, k, str(ex)[:80])


def maitre_mule(force=False):
    """/Game/Ville/Materiaux/M_Mule ; rend le matériau (existant si force est faux)."""
    chemin = f"{MAT}/M_Mule"
    if EAL.does_asset_exist(chemin):
        if not (force or FORCE):
            return unreal.load_asset(chemin)
        EAL.delete_asset(chemin)
    EAL.make_directory(MAT)
    m = AT.create_asset("M_Mule", MAT, unreal.Material, unreal.MaterialFactoryNew())

    def n(cls, x, y, **p):
        e = MEL.create_material_expression(m, cls, x, y)
        regle(e, **p)
        return e

    def lie(a, sa, b, eb):
        MEL.connect_material_expressions(a, sa, b, eb)

    def custom(desc, code, entrees, x, y, sortie=unreal.CustomMaterialOutputType.CMOT_FLOAT3):
        c = n(unreal.MaterialExpressionCustom, x, y, description=desc, output_type=sortie, code=code)
        liste = []
        for nom in entrees:
            ci = unreal.CustomInput()
            ci.set_editor_property("input_name", nom)
            liste.append(ci)
        c.set_editor_property("inputs", liste)
        return c

    P = unreal.MaterialPositionTransformSource
    regle(m, two_sided=True, used_with_instanced_static_meshes=True, used_with_nanite=True)
    regle(m, max_world_position_offset_displacement=90.0)
    # positions : avec décalage (pour le calcul du décalage), sans (le poil reste collé à la surface qui bouge)
    wp = n(unreal.MaterialExpressionWorldPosition, -1500, 0)
    wx = n(unreal.MaterialExpressionWorldPosition, -1500, 400, world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    pl = n(unreal.MaterialExpressionTransformPosition, -1300, 0, transform_source_type=P.TRANSFORMPOSSOURCE_WORLD, transform_type=P.TRANSFORMPOSSOURCE_INSTANCE)
    lie(wp, "", pl, "")
    px = n(unreal.MaterialExpressionTransformPosition, -1300, 400, transform_source_type=P.TRANSFORMPOSSOURCE_WORLD, transform_type=P.TRANSFORMPOSSOURCE_INSTANCE)
    lie(wx, "", px, "")
    # données primitives personnalisées : 0 phase de la foulée (cycles), 1 amplitude
    ph = n(unreal.MaterialExpressionScalarParameter, -1300, -200, parameter_name="Phase", default_value=0.0, use_custom_primitive_data=True, primitive_data_index=0)
    mr = n(unreal.MaterialExpressionScalarParameter, -1300, -100, parameter_name="Marche", default_value=0.0, use_custom_primitive_data=True, primitive_data_index=1)
    tm = n(unreal.MaterialExpressionTime, -1300, -350)
    rd = n(unreal.MaterialExpressionPerInstanceRandom, -1300, -450)
    mar = custom("Marche", HLSL_MARCHE, ("PL", "Ph", "Mr", "Tm", "Rd"), -1000, -100)
    for src, nom in ((pl, "PL"), (ph, "Ph"), (mr, "Mr"), (tm, "Tm"), (rd, "Rd")):
        lie(src, "", mar, nom)
    nw = n(unreal.MaterialExpressionTransformPosition, -750, -100, transform_source_type=P.TRANSFORMPOSSOURCE_INSTANCE, transform_type=P.TRANSFORMPOSSOURCE_WORLD)
    lie(mar, "", nw, "")
    dec = n(unreal.MaterialExpressionSubtract, -550, -100)
    lie(nw, "", dec, "A")
    lie(wp, "", dec, "B")
    MEL.connect_material_property(dec, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    # robe
    vn = n(unreal.MaterialExpressionVertexNormalWS, -1300, 600)
    cv = n(unreal.MaterialExpressionCameraVectorWS, -1300, 700)
    pd = n(unreal.MaterialExpressionPixelDepth, -1300, 800)
    robe = custom("Robe", HLSL_ROBE, ("PL", "NW", "CV", "D"), -1000, 500, unreal.CustomMaterialOutputType.CMOT_FLOAT4)
    for src, nom in ((px, "PL"), (vn, "NW"), (cv, "CV"), (pd, "D")):
        lie(src, "", robe, nom)
    rgb = n(unreal.MaterialExpressionComponentMask, -750, 450, r=True, g=True, b=True, a=False)
    lie(robe, "", rgb, "")
    MEL.connect_material_property(rgb, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rug = n(unreal.MaterialExpressionComponentMask, -750, 600, r=False, g=False, b=False, a=True)
    lie(robe, "", rug, "")
    MEL.connect_material_property(rug, "", unreal.MaterialProperty.MP_ROUGHNESS)
    spec = n(unreal.MaterialExpressionConstant, -750, 750, r=0.3)
    MEL.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    # relief du poil
    gr = custom("Poil", HLSL_GRAIN, ("PL", "D"), -1000, 900)
    lie(px, "", gr, "PL")
    lie(pd, "", gr, "D")
    tw = n(unreal.MaterialExpressionTransform, -750, 900, transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE,
           transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    lie(gr, "", tw, "")
    tt = n(unreal.MaterialExpressionTransform, -550, 900, transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD,
           transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    lie(tw, "", tt, "")
    no = custom("Normale", HLSL_NORMALE, ("G",), -350, 900)
    lie(tt, "", no, "G")
    MEL.connect_material_property(no, "", unreal.MaterialProperty.MP_NORMAL)
    try:
        MEL.recompile_material(m)
    except RuntimeError as ex:
        log("matériau non compilé (", str(ex)[:60], ")")
    EAL.save_loaded_asset(m)
    log("M_Mule créé")
    return m


def instance_mule(m):
    """MI_mulecoat (créée par l'étape matériaux de la ville, utilisée par SM_mule) devient une instance de M_Mule."""
    chemin = f"{MAT}/MI_mulecoat"
    if EAL.does_asset_exist(chemin):
        mi = unreal.load_asset(chemin)
    else:
        mi = AT.create_asset("MI_mulecoat", MAT, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    try:
        MEL.clear_all_material_instance_parameters(mi)
    except Exception:
        pass
    MEL.set_material_instance_parent(mi, m)
    mi.modify()
    EAL.save_asset(f"{chemin}", only_if_is_dirty=False)
    log("MI_mulecoat : parent", mi.get_editor_property("parent").get_name())
    return mi


def etat(bp):
    try:
        return str(bp.get_editor_property("status"))
    except Exception:
        return "?"


def etape_bp():
    """Refait BP_Voiture seul (foule.etape_agents avec VC_AGENTS=BP_Voiture, graphe de Tick complété par `foule.marche_mule`) : le graphe d'un Blueprint existant
    ne peut pas se prolonger depuis Python (les noeuds ne sont pas lisibles). Il faut ensuite refaire le placement (sous-étape `placer`)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import foule
    foule.FORCE = True
    foule.AGENTS = ["BP_Voiture"]
    foule.etape_agents()


def etape_placer():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import foule
    foule.etape_placer()


def main():
    log("étapes :", SOUS)
    if "materiau" in SOUS:
        instance_mule(maitre_mule())
    if "bp" in SOUS:
        etape_bp()
    if "placer" in SOUS:
        etape_placer()
    log("terminé")


if __name__ == "__main__":
    main()
