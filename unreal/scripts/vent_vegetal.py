"""Vent dans la végétation : décalage des sommets (World Position Offset) lu par M_Vegetal (feuillages, herbes) et M_SurfaceVent (écorces des arbres), voir docs/UNREAL.md, « Vent dans la végétation ».

Le vent est celui des tissus : `MPC_Vent` (Force, Direction) et `HLSL_VENT` de `tissus.py` (rafales qui avancent dans l'espace du monde).

Aucune plante ne se penche d'un bloc. Arbres : le tronc et le départ des charpentières sont immobiles ; les branches fléchissent d'autant plus qu'elles sont loin de l'axe
(`HLSL_BRANCHE`, la même fonction pour l'écorce, en M_SurfaceVent, et pour le feuillage, qui suit donc sa branche), avec une phase différente d'un côté à l'autre.
Stipes, faux troncs et autres tiges sont en M_Surface, sans décalage.
Le feuillage ajoute un mouvement local : une onde en espace du monde (longueur `VentMaille`), qui fait aller et venir chaque touffe ou palme avec sa propre phase, traversée
par une houle de rafale, plus le frémissement des feuilles (2 à 3 Hz).
Ce qui doit être tenu l'est par deux poids :
- attache radiale (`VentAttache0` à `VentAttache1`, cm, distance horizontale à l'axe de la copie) : palmes, bananiers et fougères sont immobiles au coeur et souples à la pointe ;
- pied (`VentHauteur`, cm, hauteur au-dessus de l'origine) : herbes, haies, lierre tenus au sol. 0 : pas de poids de hauteur (ce qui pend sous l'origine bouge aussi).

Paramètres de l'instance (tous `Vent*`, groupe « Vent ») : VentSway (cm, mouvement lent d'une touffe ou d'une palme par rafale pleine), VentFlutter (cm, frémissement),
VentBranche (cm), VentMaille (cm), VentVertical (part verticale du mouvement lent), VentAttache0, VentAttache1, VentHauteur, VentAmplitude (0 coupe le vent : mousse, toits).
"""
import unreal
import graphe_mat                               # (importer.py recharge graphe_mat : ne pas garder X en référence, voir noeud_vent)
import tissus                                   # MPC_Vent, HLSL_VENT

SOUS_PLAFOND_CM = 90.0                          # déplacement maximal déclaré aux matériaux des objets pendus (Nanite en a besoin pour la boîte englobante)
FEUILLE_PLAFOND_CM = 45.0                       # de même pour M_Vegetal (flexion de la branche et mouvement local)
BRANCHE_CM = 10.0                               # flexion au bout des rameaux, rafale pleine, force 1 (x 1,75 à force 2,5)

# Flexion des branches : la MÊME fonction de la position (autour du pivot de la copie) pour l'écorce (M_SurfaceVent) et le feuillage (M_Vegetal) d'un arbre : la feuille suit
# sa branche. Nulle au tronc et au départ des charpentières, elle grandit avec l'éloignement de l'axe (les branches y sont plus fines) ; la phase change d'un côté à l'autre du
# houppier. Entrées : rel (cm, depuis le pivot), dir, G (rafale), Fo (force de MPC_Vent), Ph, Tm, Sb (cm au bout des rameaux, rafale pleine). Sortie : br.
HLSL_BRANCHE = """
float3 br = float3(0.0, 0.0, 0.0);
{
    float r = length(rel.xy);
    float e = r + 0.35 * max(rel.z - 500.0, 0.0) * smoothstep(25.0, 100.0, r);
    float w = pow(saturate((e - 50.0) / 450.0), 1.5) * smoothstep(150.0, 350.0, rel.z) * (1.0 - smoothstep(1100.0, 1400.0, r));
    float amp = Sb * w * (0.15 + 0.85 * G) * clamp(0.5 + 0.5 * Fo, 0.0, 1.75);
    float phi = 2.4 * sin(dot(rel, float3(0.0071, 0.0043, 0.0029)) + Ph * 6.0) + 2.0 * sin(dot(rel, float3(-0.0037, 0.0079, 0.0047)));
    float2 tr = float2(-dir.y, dir.x);
    br = float3(dir * (amp * (0.35 + 0.65 * sin(6.2831853 * 0.42 * Tm + phi))) + tr * (amp * 0.45 * sin(6.2831853 * 0.31 * Tm + phi * 1.3 + 1.0)),
                amp * 0.35 * sin(6.2831853 * 0.55 * Tm + phi * 0.7));
}
"""

HLSL_VEGETAL = """
float3 rel = WP - Ow;
float2 dir = V.xy;
float2 trav = float2(-dir.y, dir.x);
float G = V.z;
float Ph = V.w;
""" + HLSL_BRANCHE + """
float wa = Attache1 > Attache0 ? smoothstep(Attache0, Attache1, length(rel.xy)) : 1.0;
float wh = Hf > 0.0 ? saturate(rel.z / Hf) : 1.0;
// phases : en espace du monde, continues d'un sommet à l'autre (rien ne se déchire), différentes d'une touffe à la suivante
float3 q = WP * (6.2831853 / max(Ma, 1.0));
float a1 = sin(dot(q, float3(0.62, 0.37, 0.51)) - 6.2831853 * 0.55 * Tm + 2.0 * sin(dot(q, float3(-0.23, 0.31, 0.19))));
float a2 = sin(dot(q, float3(-0.33, 0.69, 0.46)) - 6.2831853 * 0.83 * Tm + 2.1);
float a3 = sin(dot(q, float3(0.48, -0.41, 0.66)) - 6.2831853 * 0.71 * Tm + 4.4);
float houle = 0.7 + 0.3 * sin(dot(WP.xy, dir) * 0.011 - 6.2831853 * 0.4 * Tm + Ph * 2.0);
float amp = Sw * wa * wh * (0.12 + 0.88 * G) * houle;
float3 o = float3(dir * (amp * (0.25 + 0.75 * a1)) + trav * (amp * 0.5 * a2), amp * Ve * a3);
// frémissement des feuilles, et inclinaison sous le vent (pointes des herbes)
float pp = dot(rel, float3(0.043, 0.057, 0.051)) + Ph * 6.0;
float wf = wh * (0.25 + 0.75 * wa);
float fq = 0.25 + 0.75 * G;
float3 fr = float3(sin(6.2831853 * (2.3 * Tm + pp)), sin(6.2831853 * (2.9 * Tm + pp * 1.7 + 0.3)), 0.5 * sin(6.2831853 * (3.4 * Tm + pp * 1.3 + 0.6)));
o += Fl * wf * fq * fr;
o.xy += dir * (Fl * wf * wh * (0.3 + 1.4 * G) * (0.65 + 0.35 * sin(6.2831853 * (Tm * 0.7 + pp * 0.5))));
o = (o + br) * Am;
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


HLSL_BOIS = """
float3 rel = WP - Ow;
float2 dir = V.xy;
float G = V.z;
float Ph = V.w;
""" + HLSL_BRANCHE + """
float3 o = br * Am;
float L = length(o);
return o * (min(L, Plafond) / max(L, 0.0001));
"""


def pivot(g):
    """Origine de la copie dans le monde (cm). Ne pas prendre ObjectPositionWS : sur les copies instanciées il ne rend pas le pied de la plante (tout se déplaçait d'un bloc)."""
    X = graphe_mat.X
    t = X(g, g.n(unreal.MaterialExpressionTransformPosition, transform_source_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_INSTANCE,
                 transform_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD))
    g.lie(g.k_((0.0, 0.0, 0.0)), t.e, "")
    return t


def _force(g):
    return g.mpc(f"{tissus.MAT}/MPC_Vent", "Force")


def noeud_vegetal(g, base="leaf"):
    """Décalage des sommets du feuillage (monde, cm) : à brancher sur la sortie « wpo ». Les réels sont des paramètres de l'instance (défauts : ceux de `base`)."""
    X = graphe_mat.X                                  # la classe du module rechargé, celle que Graphe (materiaux_ue) reconnaît
    tm = X(g, g.n("Time"))
    ow = pivot(g)
    entrees = {"WP": g.poswm(), "Ow": ow, "V": tissus.noeud_vent_monde(g, ow, tm), "Tm": tm, "Fo": _force(g)}
    defauts = params(VENT_FEUILLES, base)
    for entree, nom in (("Sw", "VentSway"), ("Fl", "VentFlutter"), ("Ma", "VentMaille"), ("Ve", "VentVertical"), ("Attache0", "VentAttache0"), ("Attache1", "VentAttache1"),
                        ("Hf", "VentHauteur"), ("Am", "VentAmplitude"), ("Sb", "VentBranche")):
        entrees[entree] = g.sp(nom, defauts[nom], "Vent")
    return g.custom(HLSL_VEGETAL.replace("Plafond", f"{FEUILLE_PLAFOND_CM:.1f}"), entrees, 3, "VentVegetal")


def noeud_pendule(g):
    """M_SurfaceVent et M_EmissifVent (monde, cm). Paramètre VentType : 0 écorce d'un arbre (flexion des branches, VentBranche ; immobile à 0), 1 enseigne, 2 pendu,
    3 lanterne (balancement rigide des objets pendus)."""
    X = graphe_mat.X
    tm = X(g, g.n("Time"))
    vent = tissus.noeud_vent_monde(g, X(g, g.n("ObjectPositionWS")), tm)
    wp = g.poswm()
    am = g.sp("VentAmplitude", 1.0, "Vent")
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
    ow = pivot(g)
    br = g.custom(HLSL_BOIS.replace("Plafond", f"{FEUILLE_PLAFOND_CM:.1f}"),
                  {"WP": wp, "Ow": ow, "V": tissus.noeud_vent_monde(g, ow, tm), "Tm": tm, "Fo": _force(g), "Sb": g.sp("VentBranche", 0.0, "Vent"), "Am": am}, 3, "VentBranches")
    return g.lerp(br, mw - wp, g.step(0.5, vt))


# base du matériau Blender -> (Sway cm, frémissement cm, maille cm, part verticale, attache radiale de/à cm, hauteur du pied tenu cm, amplitude, flexion des branches cm)
VENT_FEUILLES = {"leaf": (3.5, 1.6, 90, 0.45, 0, 0, 40, 1, BRANCHE_CM),   # houppiers, arbustes, haies, pots (aussi les feuillages Poly Haven : défauts de M_Vegetal)
                 "fern": (4, 1.4, 60, 0.6, 4, 45, 0, 1, 0),           # fougères et plantes retombantes : coeur tenu, pointes souples
                 "palmleaf": (11, 2.5, 230, 1.0, 40, 230, 0, 1, 0),   # palmes : le stipe et le coeur sont fixes
                 "banana": (11, 3.0, 180, 1.0, 20, 170, 0, 1, 0),
                 "blade": (0, 2.2, 30, 0.3, 0, 0, 14, 1, 0),          # herbe : pied fixe, pointe mobile
                 "lierre": (0, 1.3, 60, 0.45, 0, 0, 60, 1, 0), "figuier": (0, 1.0, 60, 0.45, 0, 0, 60, 1, 0),
                 "moss": (0, 0, 100, 0, 0, 0, 100, 0, 0), "veg_toit": (0, 0, 100, 0, 0, 0, 100, 0, 0), "veg_toit_c": (0, 0, 100, 0, 0, 0, 100, 0, 0)}
# écorces des arbres (M_SurfaceVent) : elles ne font que la flexion des branches. Les stipes (palmbark) et faux troncs ou gaines (husk) restent en M_Surface, fixes
ECORCES_ARBRES = ("bark", "jacaranda_tree_trunk", "jacaranda_tree_branches", "tree_small_02_trunk", "tree_small_02_branches")


def params(table, base):
    noms = ("VentSway", "VentFlutter", "VentMaille", "VentVertical", "VentAttache0", "VentAttache1", "VentHauteur", "VentAmplitude", "VentBranche")
    return {n: float(v) for n, v in zip(noms, table[base])}


def params_ecorce():
    return {"VentType": 0.0, "VentBranche": BRANCHE_CM, "VentAmplitude": 1.0}
