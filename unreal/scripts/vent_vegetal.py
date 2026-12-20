"""Vent dans la végétation : décalage des sommets (World Position Offset) lu par M_Vegetal (feuilles) et M_SurfaceVent (troncs, branches), voir docs/UNREAL.md, « Vent dans la végétation ».

Le vent est celui des tissus : `MPC_Vent` (Force, Direction) et `HLSL_VENT` de `tissus.py` (rafales qui avancent dans l'espace du monde ; deux arbres voisins se balancent ensemble,
deux arbres éloignés non). Tout est calculé en espace du monde, sans repère de module : les copies ne tournent que d'un lacet et le vent est le même pour toutes.

Deux mouvements, tous deux plus forts vers les extrémités (d = distance du sommet à l'origine de la copie, au sol) :
- balancement du tronc et de la ramure : déplacement dans la direction du vent, Sway x (d / 10 m)^2 x souffle (la flexion d'une poutre encastrée), avec une oscillation propre
  (0,4 Hz environ, phase propre à la copie), un peu de travers, et un abaissement qui garde la longueur (le houppier ne grandit pas) ;
- frémissement des feuilles : petit déplacement à haute fréquence (2 à 3 Hz), phase d'après la position du sommet, nul au pied et plein à partir de la hauteur Hf (cm),
  plus une inclinaison dans le sens du vent (herbes, fougères).
Les troncs et les feuilles d'un même arbre ont le même Sway : les feuilles ne se détachent pas des branches.

Paramètres de l'instance (tous `Vent*`, groupe « Vent ») : VentSway (cm à 10 m de l'origine, force 1), VentFlutter (cm), VentHauteur (cm), VentAmplitude (0 coupe le vent : mousse, toits).
"""
import unreal
import graphe_mat                               # (importer.py recharge graphe_mat : ne pas garder X en référence, voir noeud_vent)
import tissus                                   # MPC_Vent, HLSL_VENT

SOUS_PLAFOND_CM = 90.0                          # déplacement maximal déclaré aux matériaux (Nanite en a besoin pour la boîte englobante)

HLSL_VEGETAL = """
float3 rel = WP - Ow;
float d = length(rel);
float h = max(rel.z, 0.0);
float2 dir = V.xy;
float G = V.z;
float Ph = V.w;
float k = d * 0.001;
float souffle = (0.22 + 0.78 * G) * (1.0 + 0.28 * sin(6.2831853 * (Tm * 0.42 + Ph)) + 0.12 * sin(6.2831853 * (Tm * 1.1 + Ph * 3.0)));
float sw = Sw * k * k * souffle;
float2 s2 = dir * sw + float2(-dir.y, dir.x) * (Sw * k * k * 0.25 * G * sin(6.2831853 * (Tm * 0.33 + Ph * 2.0)));
float3 o = float3(s2, -dot(s2, s2) / (2.0 * max(d, 60.0)));
float wf = saturate(h / max(Hf, 1.0));
float pp = dot(rel, float3(0.043, 0.057, 0.051)) + Ph * 6.0;
float fq = 0.25 + 0.75 * G;
float3 fr = float3(sin(6.2831853 * (2.3 * Tm + pp)), sin(6.2831853 * (2.9 * Tm + pp * 1.7 + 0.3)), 0.5 * sin(6.2831853 * (3.4 * Tm + pp * 1.3 + 0.6)));
o += Fl * wf * fq * fr;
o.xy += dir * (Fl * wf * wf * (0.3 + 1.4 * G) * (0.65 + 0.35 * sin(6.2831853 * (Tm * 0.7 + pp * 0.5))));
o *= Am;
float L = length(o);
return o * (min(L, Plafond) / max(L, 0.0001));
"""


# Enseignes qui se balancent (rigides, autour de leur charnière), dans le repère local de la copie (cm ; y = -y de Blender, comme les tissus) :
# Ty 1 : « enseigne » (potence horizontale le long de y à z = 50 cm, panneau pendu en dessous : bascule dans x) ;
# Ty 2 : « pendu » (barre horizontale le long de x à z = 0, panneau pendu par deux chaînes : bascule dans y, la barre elle-même ne bouge pas) ;
# Ty 3 : « lanterne » (gas_lamp : lanterne pendue par une chaîne au crochet d'un bras scellé au mur, crochet en (0 ; 30 ; 58) cm ; elle se balance dans les deux sens autour du
#        crochet, avec deux périodes proches (le mouvement tourne, il ne va pas et vient sur une ligne) ; ce qui est à plus de 22 cm de l'axe de la lanterne (platine, bras) ne bouge pas).
# PL : position locale au repos ; V : vent ; AX, AY : axes locaux dans le monde. Rend la position locale décalée.
HLSL_PENDULE = """
float G = V.z; float Ph = V.w;
float3 ax = normalize(AX); float3 ay = normalize(AY);
float wx = dot(float3(V.x, V.y, 0.0), ax);
float wy = dot(float3(V.x, V.y, 0.0), ay);
float3 d = float3(0.0, 0.0, 0.0);
if (Ty < 1.5) {
    float a = max(50.0 - PL.z, 0.0);
    float th = clamp(0.3 * wx * G + (0.05 + 0.2 * G) * sin(6.2831853 * (0.62 * Tm + Ph)) * (0.7 + 0.3 * sin(6.2831853 * (0.17 * Tm + Ph * 3.0))), -0.45, 0.45);
    d.x = a * sin(th);
    d.z = a * (1.0 - cos(th));
} else if (Ty < 2.5) {
    float a = max(-PL.z - 1.6, 0.0);
    float th = clamp(0.3 * wy * G + (0.05 + 0.2 * G) * sin(6.2831853 * (0.47 * Tm + Ph)) * (0.7 + 0.3 * sin(6.2831853 * (0.13 * Tm + Ph * 3.0))), -0.45, 0.45);
    d.y = a * sin(th);
    d.z = a * (1.0 - cos(th));
} else {
    float2 q = PL.xy - float2(0.0, 30.0);
    float a = max(58.0 - PL.z, 0.0) * step(dot(q, q), 484.0);
    float amp = 0.035 + 0.13 * G;
    float env = 0.65 + 0.35 * sin(6.2831853 * (0.11 * Tm + Ph * 3.0));
    float tx = clamp(0.3 * wx * G + amp * env * sin(6.2831853 * (0.86 * Tm + Ph)), -0.32, 0.32);
    float ty = clamp(0.3 * wy * G + amp * env * sin(6.2831853 * (0.74 * Tm + Ph * 1.7 + 0.25)), -0.32, 0.32);
    d.x = a * sin(tx);
    d.y = a * sin(ty);
    d.z = a * (1.0 - cos(sqrt(tx * tx + ty * ty)));
}
return PL + d * Am;
"""


def noeud_vent(g, sway, flutter, hauteur, amplitude=None, pendule=False):
    """Décalage des sommets (monde, cm) : à brancher sur la sortie « wpo ». Les quatre réels sont des paramètres de l'instance (valeurs par défaut données ici).
    `pendule` : ajoute le balancement rigide des enseignes (paramètre VentType : 0 végétation, 1 enseigne, 2 pendu, 3 lanterne)."""
    X = graphe_mat.X                                  # la classe du module rechargé, celle que Graphe (materiaux_ue) reconnaît
    tm = X(g, g.n("Time"))
    ow = X(g, g.n("ObjectPositionWS"))
    vent = tissus.noeud_vent_monde(g, ow, tm)
    wp = g.poswm()
    am = g.sp("VentAmplitude", 1.0 if amplitude is None else amplitude, "Vent")
    code = HLSL_VEGETAL.replace("Plafond", f"{SOUS_PLAFOND_CM:.1f}")
    veg = g.custom(code, {"WP": wp, "Ow": ow, "V": vent, "Tm": tm, "Sw": g.sp("VentSway", sway, "Vent"), "Fl": g.sp("VentFlutter", flutter, "Vent"),
                          "Hf": g.sp("VentHauteur", hauteur, "Vent"), "Am": am}, 3, "VentVegetal")
    if not pendule:
        return veg
    P = unreal.MaterialPositionTransformSource
    axes = {}
    for nom, v in (("AX", (1, 0, 0)), ("AY", (0, 1, 0))):
        t = g.n("Transform", transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE,
                transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
        g.lie(g.k_(v), t, "")
        axes[nom] = X(g, t)
    pl = X(g, g.n(unreal.MaterialExpressionTransformPosition, transform_source_type=P.TRANSFORMPOSSOURCE_WORLD, transform_type=P.TRANSFORMPOSSOURCE_INSTANCE))
    g.lie(wp, pl.e, "")
    vt = g.sp("VentType", 0.0, "Vent")
    pos = g.custom(HLSL_PENDULE, {"PL": pl, "V": vent, "Tm": tm, "Ty": vt, "Am": am, "AX": axes["AX"], "AY": axes["AY"]}, 3, "Pendule")
    mw = X(g, g.n(unreal.MaterialExpressionTransformPosition, transform_source_type=P.TRANSFORMPOSSOURCE_INSTANCE, transform_type=P.TRANSFORMPOSSOURCE_WORLD))
    g.lie(pos, mw.e, "")
    return g.lerp(veg, mw - wp, g.step(0.5, vt))


# base du matériau Blender -> (Sway cm à 10 m, frémissement cm, hauteur de plein frémissement cm, amplitude)
VENT_FEUILLES = {"leaf": (16, 1.6, 120, 1), "fern": (6, 1.6, 30, 1), "palmleaf": (20, 3.5, 300, 1), "banana": (14, 5.0, 100, 1), "blade": (0, 2.2, 14, 1),
                 "lierre": (0, 1.3, 60, 1), "figuier": (0, 1.0, 60, 1), "moss": (0, 0, 100, 0), "veg_toit": (0, 0, 100, 0), "veg_toit_c": (0, 0, 100, 0)}
# troncs, branches et souches (même Sway que les feuilles du même arbre)
VENT_ECORCES = {"bark": (16, 0, 100, 1), "palmbark": (20, 0, 100, 1), "husk": (14, 0, 100, 1),
                "jacaranda_tree_trunk": (16, 0, 100, 1), "jacaranda_tree_branches": (16, 0, 100, 1),
                "tree_small_02_trunk": (16, 0, 100, 1), "tree_small_02_branches": (16, 0, 100, 1)}


def params(table, base):
    s, f, h, a = table[base]
    return dict(VentSway=float(s), VentFlutter=float(f), VentHauteur=float(h), VentAmplitude=float(a))

