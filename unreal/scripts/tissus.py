"""Tissus de la ville qui bougent au vent : drapeaux, fanions de balcon, stores, parasols, nappes, portants (voir docs/UNREAL.md, « Tissus »).

Étape « tissus » de importer.py (VC_ETAPES=tissus) ; peut aussi se lancer seule, sans interface (avec carte graphique pour que les matériaux se compilent) :
    UnrealEditor-Cmd.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject -run=pythonscript
        -script=E:/Cities/CityGame/unreal/scripts/tissus.py -unattended -nosplash -stdout
(verrou_ue ; une trentaine de secondes ; pas de réimport de maillage : seuls les emplacements de matériau de quelques maillages changent).
Puis `python tools/etat_unreal.py marquer tissus`.

Ce que fait l'étape :
    /Game/Ville/Materiaux/MPC_Vent   collection de paramètres du vent, à lire par tout matériau qui bouge au vent : Force (0 à 1, défaut 1), Direction (degrés,
                                     repère du monde d'Unreal : 0 = souffle vers +X, 90 = vers +Y ; défaut 135) ;
    /Game/Ville/Materiaux/M_Tissu    matériau maître : couleur (comme M_Surface : `Col`, `tint`, `tint2`), diffusion de la lumière à travers la toile
                                     (« feuillage double face »), et surtout le décalage des sommets (World Position Offset) calculé dans le repère de la copie ;
    MI_Tissu*                        une instance par emploi (type de tissu x emplacement de matériau), rattachées aux emplacements `clothc`, `cloth` ou `canvas`
                                     des seuls maillages concernés (TISSUS) : les autres maillages gardent MI_clothc, MI_cloth, MI_canvas.
Le rattachement est refait par `applique(mesh)`, appelée par `importer.affecte_materiaux` : un réimport du maillage ou la réaffectation après un changement de
la correspondance des matériaux ne le défait pas. L'étape `materiaux` ne touche pas aux assets MI_Tissu* (elles ne sont pas des matériaux de Blender).

Mouvement (voir HLSL_*). Toutes les copies partagent le même vent, calculé dans l'espace du monde (rafales qui se déplacent avec le vent sur plus de 30 m : des
drapeaux voisins bougent ensemble, des drapeaux éloignés non) ; la phase de chaque copie vient de la position de son origine. Le vent du monde est ramené au
repère du module (les copies ne tournent que d'un lacet) : un drapeau perpendiculaire au vent gonfle, un drapeau dans l'axe du vent ne fait que battre. Le masque
d'attache est calculé dans le repère local du module, d'après sa géométrie (voir blender/modules.py, streetlife.py, commerce.py) ; les points attachés ne
bougent pas. Les normales sont recalculées par différences finies sur le décalage (la lumière suit les plis).

Types : 0 drapeau sur hampe (flag_*), 1 fanion de garde-corps (pennant), 2 store de toile (store), 3 parasol (parasol), 4 nappe de table (table_nappe),
5 portant de vêtements (portant).
Variables : VC_FORCE=1 (refaire le maître même s'il existe), VC_TISSUS (sous-étapes : maitre, affecter ; défaut : les deux).
"""
import os
import sys
import time
import traceback
from pathlib import Path

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import graphe_mat      # (importer.py recharge graphe_mat : Graphe et X sont lus à l'appel, jamais gardés en référence ; voir maitre_tissu)

ENV = os.environ
T0 = time.time()
FORCE = ENV.get("VC_FORCE") == "1"
SOUS = [e for e in (ENV.get("VC_TISSUS") or "maitre,affecter").split(",") if e]
MAT = "/Game/Ville/Materiaux"
MODULES = "/Game/Ville/Modules"
AT = unreal.AssetToolsHelpers.get_asset_tools()
EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary

# emploi -> (instance, type, paramètres de couleur, diffusion, amplitude)
EMPLOIS = {
    "drapeau": dict(mi="MI_TissuDrapeau", type=0, col=1.0, tint=0.0, rug=0.85, translu=0.55, amp=1.0),
    "fanion": dict(mi="MI_TissuFanion", type=1, col=0.0, tint=1.0, rug=0.9, translu=0.4, amp=1.0),
    "store_toile": dict(mi="MI_TissuStoreToile", type=2, col=1.0, tint=0.0, rug=0.85, translu=0.45, amp=1.25),
    "store_canvas": dict(mi="MI_TissuStoreCanvas", type=2, col=0.0, tint=1.0, rug=0.85, translu=0.45, amp=1.25),
    "parasol": dict(mi="MI_TissuParasol", type=3, col=0.0, tint=1.0, rug=0.85, translu=0.6, amp=1.0),
    "nappe": dict(mi="MI_TissuNappe", type=4, col=0.0, tint=1.0, rug=0.9, translu=0.1, amp=1.0),
    "portant": dict(mi="MI_TissuPortant", type=5, col=1.0, tint=0.0, rug=0.85, translu=0.3, amp=1.0),
}
# nom sûr du module -> {emplacement de matériau (nom dans le FBX) : emploi}
TISSUS = {f"flag_{k}": {"clothc": "drapeau"} for k in ("fdl", "fr", "la", "mg", "rainbow", "saints", "us", "vat")}
TISSUS.update({"pennant": {"cloth": "fanion"}, "store": {"clothc": "store_toile", "canvas": "store_canvas"}, "parasol": {"canvas": "parasol"},
               "table_nappe": {"canvas": "nappe"}, "portant": {"clothc": "portant"}})


# modules d'enseignes (blender/signs.py, quotidien.py) : « enseigne_<k> » (potence, panneau en drapeau) et « pendu_<k>_<chaîne> » (panneau pendu à une barre) se balancent d'un bloc.
# Leurs emplacements `iron` et `glossc` reçoivent une instance de M_SurfaceVent (créée par materiaux_ue.py d'après MI_iron et MI_glossc, VentType 1 ou 2) ; le décalage est calculé par
# vent_vegetal.HLSL_PENDULE (la potence et la barre, au-dessus de la charnière, ne bougent pas).
# « lanterne » (V3b) : le module `gas_lamp` (lanterne à gaz de façade, pendue par une chaîne au crochet d'un bras) : `iron` (M_SurfaceVent) et `flame` (M_EmissifVent, copie de M_Emissif
# avec le même décalage), VentType 3 ; platine, bras et crochet ne bougent pas (le calcul ne déplace que ce qui est à moins de 22 cm de l'axe de la lanterne et sous le crochet).
PENDULES = {"enseigne": {"iron": "MI_iron_enseigne", "glossc": "MI_glossc_enseigne"}, "pendu": {"iron": "MI_iron_pendu", "glossc": "MI_glossc_pendu"},
            "lanterne": {"iron": "MI_iron_lanterne", "flame": "MI_flame_lanterne"}}
TYPE_PENDULE = {"enseigne": 1.0, "pendu": 2.0, "lanterne": 3.0}
MODULES_LANTERNE = ("gas_lamp",)


def genre_pendule(nom):
    """« enseigne », « pendu » ou « lanterne » d'après le nom sûr du module, sinon None."""
    if nom in MODULES_LANTERNE:
        return "lanterne"
    g = nom.split("_")[0]
    return g if g in PENDULES and g != "lanterne" and "_" in nom else None


def log(*a):
    print(f"[tissus {time.time() - T0:7.1f}s]", *a, flush=True)
    unreal.log_warning("[tissus] " + " ".join(str(x) for x in a))


def regle(e, **props):
    for k, v in props.items():
        try:
            e.set_editor_property(k, v)
        except Exception as ex:
            log("propriété ignorée", type(e).__name__, k, str(ex)[:80])


# ------------------------------------------------------------------ HLSL
# Le décalage est une macro d'une seule ligne (DISP) : le même calcul sert au décalage des sommets et, par différences finies, à la normale.
# Entrées communes : Ty (type), Tm (temps, s), G (rafale 0..1), Ph (phase de la copie 0..1), Wl (vent dans le repère local), Am (amplitude).
# Repère local : cm, axes de l'importeur (X comme Blender, Y = -Y de Blender : « vers l'extérieur » du mur est +Y).

CORPS = {}

CORPS["drapeau"] = """
float yb_ = -p_.y * 0.01;
float yc_ = clamp(yb_, -1.72, -0.98);
float vv_ = saturate((yc_ + 1.72) / 0.738);
float hg_ = max((1.18 - 0.6951 * (yc_ + 1.72) - p_.z * 0.01) / 0.97, 0.0);
float t_ = saturate(hg_ / 1.35);
float h_ = hg_ * 100.0;
float th_ = clamp(0.85 * Wl.x * pow(G, 1.1) + 0.25 * (0.15 + G) * sin(TAU * (0.31 * Tm + Ph * 5.1)), -0.7, 0.7);
d_.x = h_ * sin(th_);
d_.z = h_ * (1.0 - cos(th_));
float f1_ = TAU * (h_ / 85.0 + (1.0 - vv_) * 0.6 - 1.25 * Tm + Ph * 13.0);
float aw_ = (1.0 + 8.0 * G) * pow(t_, 1.3);
d_.x += aw_ * (sin(f1_) + 0.25 * sin(2.4 * f1_ + 1.9));
d_.y = aw_ * 0.22 * cos(f1_ + 0.7);
d_.z -= aw_ * 0.1 * (0.5 + 0.5 * sin(f1_));
d_.x += G * 1.2 * t_ * t_ * sin(TAU * (h_ / 30.0 + (1.0 - vv_) * 2.3 - 3.3 * Tm + Ph * 5.0));
"""

CORPS["fanion"] = """
d_.y = (5.5 - p_.y) * 0.85;
float h_ = clamp(-p_.z, 0.0, 70.0);
float t_ = saturate(h_ / 66.0);
float tho_ = clamp(0.55 * Wl.y * G + 0.14 * G * sin(TAU * (0.43 * Tm + Ph * 3.7)), 0.0, 0.6);
float thx_ = 0.45 * Wl.x * G + 0.12 * G * sin(TAU * (0.37 * Tm + Ph * 2.3 + 1.0));
d_.y = h_ * sin(tho_);
d_.x = h_ * sin(thx_);
d_.z = h_ * (2.0 - cos(tho_) - cos(thx_));
d_.y += t_ * (0.2 + 0.7 * G) * (0.5 + 0.5 * sin(TAU * (h_ / 19.0 + p_.x / 28.0 - 1.9 * Tm + Ph * 7.0)));
"""

CORPS["store"] = """
float tt_ = saturate(p_.y / 105.0);
float xs_ = p_.x * 0.01;
float mx_ = 0.35 + 0.65 * sin(3.14159 * saturate(xs_));
float m1_ = pow(tt_, 1.4) * mx_;
float fa_ = TAU * (xs_ * 2.2 + tt_ * 0.7 - 0.55 * Tm + Ph * 9.0);
float aw_ = (0.9 + 6.5 * G) * m1_;
float3 nl_ = float3(0.0, 0.508, 0.861);
d_ += nl_ * (aw_ * (sin(fa_) + 0.4 * sin(2.1 * fa_ + 1.0)) + 4.0 * G * G * m1_ * saturate(dot(Wl, nl_) * 0.5 + 0.5));
float vf_ = saturate((-62.0 - p_.z) / 18.0);
float vm_ = vf_ * smoothstep(92.0, 100.0, p_.y);
d_.y += vm_ * ((2.5 + 10.0 * G) * sin(TAU * (xs_ * 3.1 - 0.8 * Tm + Ph * 5.0)) + 14.0 * G * Wl.y);
"""

CORPS["parasol"] = """
float r_ = length(p_.xy);
float an_ = atan2(p_.y, p_.x);
float rim_ = smoothstep(50.0, 136.0, r_);
float rr_ = rim_ * rim_;
float fl_ = smoothstep(209.0, 196.0, p_.z) * step(100.0, r_);
float3 rad_ = float3(p_.x, p_.y, 0.0) / max(r_, 1.0);
float f1_ = 4.0 * an_ + TAU * (-0.85 * Tm + Ph * 3.0);
float f2_ = 3.0 * an_ + TAU * (0.6 * Tm + Ph * 5.0);
d_.z = rr_ * (0.5 + 2.6 * G) * (sin(f1_) + 0.5 * sin(f2_));
d_ += rad_ * (fl_ * (0.6 + 3.0 * G) * sin(f2_ + 1.7) + rr_ * G * 1.2 * sin(f1_ + 0.5));
d_.x += Wl.x * fl_ * G * 3.0;
d_.y += Wl.y * fl_ * G * 3.0;
"""

CORPS["nappe"] = """
float m_ = saturate((72.0 - p_.z) / 52.0);
m_ = m_ * sqrt(m_);
float2 rd_ = normalize(float2(p_.x / 46.0, p_.y / 36.0) + 0.0001);
float f1_ = TAU * ((p_.x + p_.y) / 32.0 - 0.9 * Tm + Ph * 5.0);
d_.xy = rd_ * m_ * (0.4 + 2.2 * G) * sin(f1_) + Wl.xy * m_ * G * 3.0;
"""

CORPS["portant"] = """
float h_ = clamp(142.0 - p_.z, 0.0, 90.0);
float t_ = saturate(h_ / 78.0);
float ph_ = TAU * (0.4 * Tm + Ph + p_.x / 160.0);
float thy_ = clamp(0.1 * G * sin(ph_) + 0.35 * Wl.y * G, -0.35, 0.35);
d_.y = h_ * sin(thy_);
d_.z = h_ * (1.0 - cos(thy_));
d_.x = t_ * t_ * (0.4 + 1.8 * G) * sin(TAU * (h_ / 26.0 + p_.x / 14.0 - 1.1 * Tm + Ph * 5.0));
d_.y += t_ * t_ * (0.5 + 2.2 * G) * sin(TAU * (p_.x / 24.0 + h_ / 31.0 - 1.3 * Tm + Ph * 7.0));
"""


def une_ligne(texte):
    return " ".join(l.strip() for l in texte.strip().splitlines())


def macro_disp():
    """#define DISP(PP, OUT) : décalage local (cm) du point PP selon le type Ty."""
    ordre = ("drapeau", "fanion", "store", "parasol", "nappe", "portant")
    corps = ""
    for i, k in enumerate(ordre):
        corps += ("if" if i == 0 else " else if") + f" (Ty < {i + 0.5}) {{ " + une_ligne(CORPS[k]) + " }"
    return ("#undef TAU\n#define TAU 6.2831853\n#undef DISP\n#define DISP(PP, OUT) { float3 p_ = (PP); float3 d_ = float3(0.0, 0.0, 0.0); " + corps
            + " OUT = d_ * Am; }\n")


# Vent du monde, commun à toute la ville. Entrées : Ow (origine de la copie, cm), Tm (s), Dr (direction, degrés), Fo (force 0..1).
# Ab : ouverture du lieu (0,2 à 1 ; carte d'abri cuite par cuire_abri_vent.py : les rues étroites coupent le vent, les places le laissent passer).
# Sortie : (direction x, direction y, rafale 0..1, phase de la copie).
HLSL_VENT = """
#undef H3
#define H3(P) frac(sin(dot(P, float3(127.1, 311.7, 74.7))) * 43758.5453)
#undef VN
#define VN(P, OUT) { float3 i_ = floor(P); float3 f_ = frac(P); f_ = f_ * f_ * (3.0 - 2.0 * f_); OUT = lerp(lerp(lerp(H3(i_), H3(i_ + float3(1, 0, 0)), f_.x), lerp(H3(i_ + float3(0, 1, 0)), H3(i_ + float3(1, 1, 0)), f_.x), f_.y), lerp(lerp(H3(i_ + float3(0, 0, 1)), H3(i_ + float3(1, 0, 1)), f_.x), lerp(H3(i_ + float3(0, 1, 1)), H3(i_ + float3(1, 1, 1)), f_.x), f_.y), f_.z); }
float n0; float3 q0 = float3(Ow.xy * 0.00025 + 3.7, Tm * 0.02); VN(q0, n0);
float a = radians(Dr) + 0.45 * sin(Tm * 0.031 + 1.3) + 0.25 * sin(Tm * 0.083 + 4.1) + 0.7 * (n0 - 0.5);
float2 dir = float2(cos(a), sin(a));
float2 adv = Ow.xy * 0.00028 - dir * Tm * 0.14;
float n1; float3 q1 = float3(adv, Tm * 0.045); VN(q1, n1);
float n2; float3 q2 = float3(adv * 2.3 + 7.7, Tm * 0.11); VN(q2, n2);
float gr = n1 * 0.65 + n2 * 0.35;
float g = saturate((gr - 0.3) * 2.2);
g = saturate(Fo * (0.12 + 0.88 * g)) * (0.3 + 0.7 * Ab);
float ph = frac(sin(dot(floor(Ow.xy * 0.1), float2(12.9898, 78.233))) * 43758.5453);
return float4(dir, g, ph);
"""

# Position (décalage des sommets) : PL (position locale au repos, cm), V (sortie de Vent), Tm, Ty, Am, AX et AY (axes locaux dans le monde : lacet de la copie).
HLSL_POS = "{DISP}" + """
float G = V.z; float Ph = V.w;
float3 ax = normalize(AX); float3 ay = normalize(AY);
float3 Wl = float3(dot(float3(V.x, V.y, 0.0), ax), dot(float3(V.x, V.y, 0.0), ay), 0.0);
float3 dd; DISP(PL, dd);
return PL + dd;
"""

# Normale (espace du monde). NW : normale des sommets ; CV : vers la caméra ; PL : position locale au repos.
# Normale du tissu déplacé : n' = n - somme_k n_k grad(D_k) (jacobienne par différences finies sur trois axes), tournée vers l'oeil.
HLSL_NORMALE = "{DISP}" + """
float G = V.z; float Ph = V.w;
float3 ax = normalize(AX); float3 ay = normalize(AY); float3 az = normalize(AZ);
float3 Wl = float3(dot(float3(V.x, V.y, 0.0), ax), dot(float3(V.x, V.y, 0.0), ay), 0.0);
float3 nw = normalize(NW);
float3 nl = float3(dot(nw, ax), dot(nw, ay), dot(nw, az));
float e = 1.2;
float3 d0; DISP(PL, d0);
float3 dx; DISP(PL + float3(e, 0.0, 0.0), dx);
float3 dy; DISP(PL + float3(0.0, e, 0.0), dy);
float3 dz; DISP(PL + float3(0.0, 0.0, e), dz);
float3 jx = (dx - d0) / e; float3 jy = (dy - d0) / e; float3 jz = (dz - d0) / e;
float3 n2 = normalize(nl - float3(dot(nl, jx), dot(nl, jy), dot(nl, jz)));
float3 nm = normalize(ax * n2.x + ay * n2.y + az * n2.z);
return dot(nm, CV) < 0.0 ? -nm : nm;
"""


# ------------------------------------------------------------------ assets
def collection_vent():
    """MPC_Vent : Force et Direction du vent (à régler au vol : `unreal.MaterialParameterCollectionInstance` ou depuis un Blueprint)."""
    chemin = f"{MAT}/MPC_Vent"
    if EAL.does_asset_exist(chemin):
        return unreal.load_asset(chemin)
    c = AT.create_asset("MPC_Vent", MAT, unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
    ps = []
    for nom, v in (("Force", 1.0), ("Direction", 135.0)):
        p = unreal.CollectionScalarParameter()
        p.set_editor_property("parameter_name", nom)
        p.set_editor_property("default_value", v)
        ps.append(p)
    c.set_editor_property("scalar_parameters", ps)
    EAL.save_loaded_asset(c)
    log("MPC_Vent créée")
    return c


ABRI = "/Game/Ville/Textures/T_AbriVent"


def noeud_vent_monde(g, ow=None, tm=None):
    """Nœud « vent du monde » (HLSL_VENT) : (direction x, direction y, rafale, phase). Lit MPC_Vent et la carte d'abri T_AbriVent (1 s'il n'y en a pas). Sert aux tissus et à la végétation."""
    X = graphe_mat.X
    tm = tm if tm is not None else X(g, g.n("Time"))
    ow = ow if ow is not None else X(g, g.n("ObjectPositionWS"))
    collection_vent()
    force = g.mpc(f"{MAT}/MPC_Vent", "Force")
    direction = g.mpc(f"{MAT}/MPC_Vent", "Direction")
    if EAL.does_asset_exist(ABRI):
        uv = g.app((ow.x / 100.0 + 800.0) / 1600.0, (400.0 + ow.y / 100.0) / 800.0)          # emprise de cuire_abri_vent.py ; y du monde d'Unreal = -y de Blender
        ab = g.tex("TexAbri", ABRI, "masks", uv=uv, mip=0, groupe="Vent").r
    else:
        ab = g.k_(1.0)
    return g.custom(HLSL_VENT, {"Ow": ow, "Tm": tm, "Dr": direction, "Fo": force, "Ab": ab}, 4, "Vent")


def maitre_tissu(force=False):
    """/Game/Ville/Materiaux/M_Tissu : recréé s'il manque (ou si force), le même asset sinon."""
    Graphe, X = graphe_mat.Graphe, graphe_mat.X
    chemin = f"{MAT}/M_Tissu"
    if EAL.does_asset_exist(chemin):
        if not (force or FORCE):
            return unreal.load_asset(chemin)
        m = unreal.load_asset(chemin)
        MEL.delete_all_material_expressions(m)
    else:
        m = AT.create_asset("M_Tissu", MAT, unreal.Material, unreal.MaterialFactoryNew())
    regle(m, two_sided=True, used_with_instanced_static_meshes=True, used_with_nanite=True, tangent_space_normal=False,
          shading_model=unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE, max_world_position_offset_displacement=160.0)
    collection_vent()
    g = Graphe(m)
    P = unreal.MaterialPositionTransformSource
    # vent, temps, phase
    tm = X(g, g.n("Time"))
    ow = X(g, g.n("ObjectPositionWS"))
    vent = noeud_vent_monde(g, ow, tm)
    ty = g.sp("Type", 0.0, "Tissu")
    am = g.sp("Amplitude", 1.0, "Tissu")
    # axes locaux de la copie, dans le monde (vecteurs : le lacet ; la mise à l'échelle est supprimée par normalize)
    axes = {}
    for nom, v in (("AX", (1, 0, 0)), ("AY", (0, 1, 0)), ("AZ", (0, 0, 1))):
        t = g.n("Transform", transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE,
                transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
        g.lie(g.k_(v), t, "")
        axes[nom] = X(g, t)
    # décalage des sommets : position avec décalage -> locale -> décalée -> monde, moins la position de départ
    wp = X(g, g.n("WorldPosition"))
    pl = X(g, g.n(unreal.MaterialExpressionTransformPosition, transform_source_type=P.TRANSFORMPOSSOURCE_WORLD, transform_type=P.TRANSFORMPOSSOURCE_INSTANCE))
    g.lie(wp, pl.e, "")
    pos = g.custom(HLSL_POS.replace("{DISP}", macro_disp()), {"PL": pl, "V": vent, "Tm": tm, "Ty": ty, "Am": am, "AX": axes["AX"], "AY": axes["AY"]}, 3, "Decalage")
    nw_ = X(g, g.n(unreal.MaterialExpressionTransformPosition, transform_source_type=P.TRANSFORMPOSSOURCE_INSTANCE, transform_type=P.TRANSFORMPOSSOURCE_WORLD))
    g.lie(pos, nw_.e, "")
    g.sortie("wpo", nw_ - wp)
    # normale
    wx = X(g, g.n("WorldPosition", world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS))
    px = X(g, g.n(unreal.MaterialExpressionTransformPosition, transform_source_type=P.TRANSFORMPOSSOURCE_WORLD, transform_type=P.TRANSFORMPOSSOURCE_INSTANCE))
    g.lie(wx, px.e, "")
    nrm = g.custom(HLSL_NORMALE.replace("{DISP}", macro_disp()),
                   {"PL": px, "V": vent, "Tm": tm, "Ty": ty, "Am": am, "AX": axes["AX"], "AY": axes["AY"], "AZ": axes["AZ"],
                    "NW": X(g, g.n("VertexNormalWS")), "CV": X(g, g.n("CameraVectorWS"))}, 3, "NormaleTissu")
    g.sortie("normal", nrm)
    # couleur : Couleur x (Col si UseCol) ou teinte de la copie (tint), comme M_Surface
    use_col = g.sp("UseCol", 0.0, "Couleur")
    a, b = g.sp("UseTint", 0.0, "Couleur"), g.sp("UseTint2", 0.0, "Couleur")
    couleur = g.vp("Couleur", (1.0, 1.0, 1.0), "Couleur")
    colf = g.lerp((1, 1, 1), g.colsommet(), use_col)
    tint, tint2 = g.inst3(0, (0.5, 0.5, 0.5)), g.inst3(3, (0.5, 0.5, 0.5))
    w = g.sat(1.0 - a - b)
    base = couleur * colf * w + tint * a + tint2 * b
    g.sortie("base", base)
    g.sortie("rug", g.sp("Rugosite", 0.85, "Aspect"))
    g.sortie("metal", 0.0)
    g.sortie("sss", base * g.sp("Translu", 0.5, "Aspect"))
    g.sortie("specular", 0.3)
    for e in graphe_mat.ECHECS:
        log("ATTENTION :", e)
    del graphe_mat.ECHECS[:]
    try:
        MEL.recompile_material(m)
    except Exception as ex:
        log("matériau non compilé :", str(ex)[:80])
    EAL.save_loaded_asset(m)
    log("M_Tissu créé")
    return m


def instances(m):
    """Une instance de M_Tissu par emploi (voir EMPLOIS)."""
    res = {}
    for nom, e in EMPLOIS.items():
        chemin = f"{MAT}/{e['mi']}"
        if EAL.does_asset_exist(chemin):
            mi = unreal.load_asset(chemin)
        else:
            mi = AT.create_asset(e["mi"], MAT, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, m)
        for p, v in (("Type", e["type"]), ("Amplitude", e["amp"]), ("UseCol", e["col"]), ("UseTint", e["tint"]), ("Rugosite", e["rug"]), ("Translu", e["translu"])):
            MEL.set_material_instance_scalar_parameter_value(mi, p, float(v))
        mi.modify()
        EAL.save_loaded_asset(mi)
        res[nom] = chemin
    return res


def applique(mesh, nom_module=None):
    """Rattache les instances de tissu aux emplacements concernés du maillage (rien si le maillage n'est pas un tissu ou si M_Tissu manque). Rend le nombre
    d'emplacements changés. Appelée aussi par importer.affecte_materiaux."""
    nom = nom_module or str(mesh.get_name()).replace("SM_", "", 1)
    table = TISSUS.get(nom)
    genre = genre_pendule(nom)
    neon = nom.startswith("neon_")                      # grésillement : MI_AmbNeon, créée par ambiance.py (sinon MI_neon reste)
    if not table and not genre and not neon:
        return 0
    n = 0
    sm = mesh.get_editor_property("static_materials")
    for i, st in enumerate(sm):
        slot = str(st.material_slot_name).split(".")[0]
        if table:
            emploi = table.get(slot)
            mi_nom = EMPLOIS[emploi]["mi"] if emploi else None
        elif genre:
            mi_nom = PENDULES[genre].get(slot)
        else:
            mi_nom = "MI_AmbNeon" if slot == "neon" else None
        if mi_nom == "MI_flame_lanterne" and EAL.does_asset_exist(f"{MAT}/MI_AmbFlamme"):
            mi_nom = "MI_AmbFlamme"                     # flamme vacillante (ambiance.py)
        if not mi_nom:
            continue
        chemin = f"{MAT}/{mi_nom}"
        if not EAL.does_asset_exist(chemin):
            continue
        mi = unreal.load_asset(chemin)
        if mesh.get_material(i) != mi:
            mesh.set_material(i, mi)
            n += 1
    return n


def affecter():
    """Rattache les tissus à tous les maillages concernés (sans réimport)."""
    total = 0
    noms = list(TISSUS) + sorted(str(a).rsplit("/", 1)[-1].split(".")[0][3:] for a in EAL.list_assets(MODULES, recursive=False, include_folder=False)
                                 if genre_pendule(str(a).rsplit("/", 1)[-1].split(".")[0][3:]))
    for nom in noms:
        mesh = unreal.load_asset(f"{MODULES}/SM_{nom}")
        if mesh is None:
            log("maillage absent :", nom)
            continue
        slots = [str(s.material_slot_name) for s in mesh.get_editor_property("static_materials")]
        n = applique(mesh, nom)
        if n:
            EAL.save_loaded_asset(mesh)
        log(f"SM_{nom} : emplacements {slots}, {n} rattachés")
        total += n
    return total


def main():
    log("étapes :", SOUS)
    try:
        if "maitre" in SOUS:
            m = maitre_tissu(force=True)           # l'étape ne se rejoue que si tissus.py (ou ce qu'il lit) a changé : on refait le graphe
            instances(m)
        if "affecter" in SOUS:
            affecter()
    except Exception:
        log("ERREUR", traceback.format_exc().replace("\n", " | "))
        raise
    log("terminé")


if __name__ == "__main__":
    main()
