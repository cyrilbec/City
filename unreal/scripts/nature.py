"""Zones naturelles dans Unreal : matières, maillages et niveau d'essai /Game/Nature/L_<nom> (la zone est un paramètre).

    python tools/nature/pour_unreal.py <secteur.json>                       (copies et sol, Python ordinaire)
    blender -b --factory-startup -P tools/nature/export_ouvrages.py -- <secteur.json>     (piste, fils, mare)
    UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=unreal/scripts/nature.py -AllowCommandletRendering
    VC_NATURE=materiaux,maillages,niveau (défaut) ou monde (grande carte, après socle.py) ; VC_NATURE_ZONE=09 ; VC_FORCER_MAT=1 (ou M_NatPlante,...) : refaire les maîtres.

Sous out/verrous/verrou_ue. Incrémental : un maillage n'est réimporté que si son FBX a changé (<sortie>/ue/importes.json).
N'écrit que dans /Game/Nature (sauf l'étape monde : acteurs nature_* de L_Monde) ; lit /Game/Monde (terrain, eaux, matières du socle) sans le modifier.
Le niveau d'essai est dans les mêmes coordonnées que L_Monde : les mêmes acteurs s'y poseront (docs/NATURE_UNREAL.md)."""
import json
import math
import os
import sys
import time
from array import array
from functools import partial
from pathlib import Path

import unreal

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
import import_maillage as IM  # noqa: E402
import graphe_mat  # noqa: E402
import parois  # noqa: E402
from graphe_mat import ECHECS, Graphe, X, fini  # noqa: E402

ENV = os.environ
ZONE = f"{int(ENV.get('VC_NATURE_ZONE') or 9):02d}"
SORTIE = RACINE / "out" / "zones" / ZONE
UE, POSE = SORTIE / "ue", SORTIE / "ue" / "pose"
FICHE = next((RACINE / "monde" / "zones").glob(ZONE + "_*"))
CARTE = "L_" + FICHE.name.split("_")[1].capitalize()
JEU, MAT, TEX, SM = "/Game/Nature", "/Game/Nature/Materiaux", "/Game/Nature/Textures", "/Game/Nature/Maillages"
ZDIR = f"{JEU}/Z{ZONE}"
MONDE = "/Game/Monde"
EAL, MEL, AT = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.AssetToolsHelpers.get_asset_tools()
SMO = unreal.MaterialShadingModel
T0 = time.time()

# distances de jeu (cm), communes à toutes les zones
OMBRE_COUVERT = 2500            # au-delà, l'herbe et les fleurs ne portent plus d'ombre
RAS, OMBRE_RAS = 25, 1200       # tapis et herbe plus bas que RAS cm : ombre portée tout près seulement
VENT_LOIN = 6000                # au-delà, plus de déplacement de sommets
PLAT = 13                       # cm : plus ras que cela, pas d'ombre portée
GROSSIR_LOIN = 1.7              # fleurs des versions lointaines
DOUBLER_LOIN = 1                # et autant de pieds de plus, à côté (ils coûtent une centaine de triangles)
MODELES = {"nat_couchee_a": dict(ez=.4)}
FIN = 100_000_000               # « toujours affiché » (une distance de fin est nécessaire pour qu'une distance de début agisse)
# arbres et objets qu'on heurte (le reste se traverse)
SOLIDES = ("nat_chene", "nat_peuplier", "nat_piquet", "nat_poteau", "nat_caillou", "nat_butte",
           "nat_sequoia", "nat_cepee", "nat_tronc_creux", "nat_souche", "nat_grume", "nat_roc", "nat_gres", "nat_genevrier", "nat_josue")
ARBRES = ("nat_chene", "nat_peuplier", "nat_aubepine", "nat_sumac", "nat_sequoia", "nat_cepee", "nat_erable",
          "nat_genevrier", "nat_josue")
REPERES = ("nat_gres_arche", "nat_gres_cheminee")      # vus de très loin : toujours chargés, maillage de repli plus fin


def log(*a):
    unreal.log_warning("[nature] " + " ".join(map(str, a)) + f" ({time.time() - T0:.0f} s)")


def lire(f, defaut=None):
    f = Path(f)
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else defaut


def forcer(nom):
    f = ENV.get("VC_FORCER_MAT", "")
    return f == "1" or nom in f.split(",")


# ------------------------------------------------------------------ textures
def importe_image(fichier, dossier, nom, **props):
    ch = f"{dossier}/{nom}"
    f = Path(fichier)
    marque = SORTIE / "ue" / "textures.json"
    vus = lire(marque, {})
    sig = [f.stat().st_size, int(f.stat().st_mtime)]
    if not EAL.does_asset_exist(ch) or vus.get(ch) != sig:
        t = unreal.AssetImportTask()
        for k, v in dict(filename=str(f), destination_path=dossier, destination_name=nom, automated=True, save=False, replace_existing=True).items():
            t.set_editor_property(k, v)
        AT.import_asset_tasks([t])
        tex = unreal.load_asset(ch)
        for k, v in props.items():
            tex.set_editor_property(k, v)
        EAL.save_loaded_asset(tex)
        vus[ch] = sig
        marque.write_text(json.dumps(vus, indent=0), encoding="utf-8")
    return ch


def photos():
    """Les photos de sol, d'écorce et de bois déjà dans assets/ ; sans elles, des textures unies du moteur."""
    TC = unreal.TextureCompressionSettings
    res = {}
    for cle, chemin in dict(herbeC="textures/leafy_grass/diff.jpg", herbeN="textures/leafy_grass/nor.jpg",
                            solC="montagne/textures/aerial_grass_rock/diff.jpg",
                            terreC="montagne/textures/rocky_trail_02/diff.jpg", terreN="montagne/textures/rocky_trail_02/nor_dx.jpg",
                            ecorceC="montagne/textures/bark_brown_02/diff.jpg", ecorceN="montagne/textures/bark_brown_02/nor_dx.jpg",
                            boisC="montagne/textures/wood_planks_grey/diff.jpg", boisN="montagne/textures/wood_planks_grey/nor_dx.jpg",
                            rocheC="montagne/textures/rock_face_03/diff.jpg", rocheN="montagne/textures/rock_face_03/nor_dx.jpg",
                            sableC="bayou/textures/damp_sand/diff.jpg", sableN="bayou/textures/damp_sand/nor_dx.jpg").items():
        f = RACINE / "assets" / chemin
        if not f.exists():
            res[cle] = "/Engine/EngineMaterials/DefaultNormal" if cle.endswith("N") else "/Engine/EngineResources/WhiteSquareTexture"
            continue
        nom = "T_" + f.parent.name + "_" + f.stem
        if cle.endswith("N"):
            res[cle] = importe_image(f, TEX, nom, srgb=False, compression_settings=TC.TC_NORMALMAP, flip_green_channel="nor_dx" not in f.name)
        else:
            res[cle] = importe_image(f, TEX, nom, srgb=True)
    return res


# ------------------------------------------------------------------ maîtres
nouveau = partial(graphe_mat.nouveau, MAT)

BRUIT = """struct S{ float h(float2 p){p=frac(p*float2(.1031,.1030)); p+=dot(p,p.yx+33.33); return frac((p.x+p.y)*p.y);}
float n(float2 p){float2 i=floor(p),f=frac(p); f=f*f*(3-2*f); return lerp(lerp(h(i),h(i+float2(1,0)),f.x),lerp(h(i+float2(0,1)),h(i+1),f.x),f.y);}
}; S s;
"""

# vent : des rafales qui passent sur la prairie, plus un frémissement ; h = hauteur dans le modèle, nulle au pied
VENT = """float h=saturate(LP.z/H); float k=h*h;
float ph=WP.x*.0031+WP.y*.0019-T*1.3;
float r=.5+.5*sin(ph)*sin(ph*.37+1.7);
float3 o=float3(1,.45,0)*k*F*(.35+2.2*r*r);
o+=float3(sin(T*2.7+WP.y*.031+WP.z*.017), cos(T*2.2+WP.x*.029), .25*sin(T*3.4+WP.x*.041+WP.z*.037))*k*F*.55;
return o*saturate((D-length(CP-WP))/(D*.4));"""


def vent(g):
    lp = X(g, g.n(unreal.MaterialExpressionLocalPosition, local_origin=unreal.LocalPositionOrigin.INSTANCE))
    cp = X(g, g.n(unreal.MaterialExpressionCameraPositionWS))
    g.sortie("wpo", g.custom(VENT, dict(LP=lp, WP=g.poswm(), CP=cp, T=X(g, g.n("Time")), H=g.sp("VentHauteur", 60.0), F=g.sp("VentForce", 3.0), D=g.k_(float(VENT_LOIN))), 3, "vent"))


def maitre_plante():
    """Feuilles, pétales, ailes, brins secs : couleur du sommet, un peu différente d'une copie à l'autre, la lumière traverse."""
    m, g = nouveau("M_NatPlante", shading_model=SMO.MSM_TWO_SIDED_FOLIAGE, two_sided=True, tangent_space_normal=False)
    vc = g.colsommet()
    alea = X(g, g.n(unreal.MaterialExpressionPerInstanceRandom))
    var = g.sp("Variation", .22)
    c = vc * g.lerp(1.0 - var, 1.0 + var, alea)
    c = g.custom("float l=dot(C, float3(.3,.59,.11)); return max(lerp(l.xxx, C, S), 0)*T*K;", dict(C=c, S=g.sp("Saturation", 1.0), T=g.vp("Teinte", (1, 1, 1)), K=g.sp("Clair", 1.0)), 3, "ton")
    g.sortie("base", c)
    g.sortie("sss", c * (1.45, 1.6, 0.8) * g.sp("Travers", .42))
    g.sortie("rug", g.sp("Rugosite", .55))
    g.sortie("specular", g.sp("Specular", .25))
    g.sortie("emis", c * g.sp("Eclat", 0.0))
    # la normale se relève vers le ciel : des brins fins éclairés par leur seule face restent noirs
    vn = X(g, g.n(unreal.MaterialExpressionVertexNormalWS))
    tss = X(g, g.n("TwoSidedSign"))
    g.sortie("normal", g.custom("return normalize(lerp(N, float3(0,0,1), K))*S;", dict(N=vn, K=g.sp("Releve", .35), S=tss), 3, "releve"))
    vent(g)
    m.set_editor_property("max_world_position_offset_displacement", 25.0)
    return fini(m)


def maitre_terre():
    """Terre et pierre : la couleur du sommet, mouchetée."""
    m, g = nouveau("M_NatTerre", two_sided=True)
    WP = g.poswm()
    k = g.custom(BRUIT + "float2 p=P.xy+P.z*.6; float n=s.n(p*.26)*.55+s.n(p*.9)*.45; return .5+1.0*smoothstep(.3,.7,n);", dict(P=WP), 1, "mouchete")
    g.sortie("base", g.colsommet() * k)
    g.sortie("rug", .95)
    g.sortie("specular", .1)
    return fini(m)


PROJETE = """float3 w=pow(abs(N), 4); w/=dot(w, 1);
const float3 L=float3(.2126,.7152,.0722);
float a=dot(float3(dot(AX,L),dot(AY,L),dot(AZ,L)), w)/Moy, b=dot(float3(dot(BX,L),dot(BY,L),dot(BZ,L)), w)/Moy;
float lit=s.n(float2((P.x+P.y*.7)*.004, P.z*.11))*.6+s.n(float2((P.x-P.y)*.006, P.z*.27))*.4;
return C*lerp(1, a, K.x)*lerp(1, b, K.y)*lerp(1, lerp(.70, 1.18, smoothstep(.25,.75,lit)), K.z)*Clair;"""
PROJETE_N = """float3 w=pow(abs(N), 4); w/=dot(w, 1);
float3 d=w.x*float3(0,AX.xy)+w.y*float3(AY.x,0,AY.y)+w.z*float3(AZ.xy,0);
float3 e=w.x*float3(0,BX.xy)+w.y*float3(BY.x,0,BY.y)+w.z*float3(BZ.xy,0);
float h=P.z*.11, c=(P.x+P.y*.7)*.004;                       // lits du grès : le relief suit la même ondulation que la couleur
float g=(s.n(float2(c, h+.12))-s.n(float2(c, h-.12)))*Lits*(1-abs(N.z));
return normalize(N+d*Fa+e*Fb+float3(0,0,-g));"""


def maitre_projete():
    """Roche, sable : la couleur du sommet, modulée par une photo projetée selon les trois axes du monde, à deux échelles (sans UV)."""
    t = photos()
    m, g = nouveau("M_NatProjete", tangent_space_normal=False)
    WP = g.poswm()
    N = X(g, g.n(unreal.MaterialExpressionVertexNormalWS))
    plans = dict(X=g.app(WP.y, WP.z), Y=g.app(WP.x, WP.z), Z=g.app(WP.x, WP.y))
    ta, tb = g.sp("TailleA", 460.0), g.sp("TailleB", 130.0)

    def six(nom, defaut, genre):
        r = {}
        for e, taille in (("A", ta), ("B", tb)):
            for k, uv in plans.items():
                r[e + k] = g.tex(nom, defaut, genre, uv / taille)
                r[e + k].e.set_editor_property("sampler_source", unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
        return r

    lits = g.sp("Lits", 1.0)
    k = g.app(g.app(g.sp("ForceA", .8), g.sp("ForceB", .75)), lits)
    g.sortie("base", g.custom(BRUIT + PROJETE, dict(six("TexC", t["rocheC"], "color"), N=N, P=WP, C=g.colsommet(), Moy=g.sp("Moyenne", .158), K=k, Clair=g.sp("Clair", 1.0)), 3, "projete"))
    g.sortie("rug", g.sp("Rugosite", .92))
    g.sortie("specular", .15)
    g.sortie("normal", g.custom(BRUIT + PROJETE_N, dict(six("TexN", t["rocheN"], "normal"), N=N, P=WP, Lits=lits, Fa=g.sp("ReliefA", 1.0), Fb=g.sp("ReliefB", .9)), 3, "projete_n"))
    return fini(m)


def maitre_bois():
    """Écorce et bois gris photographiés (UV), teintés par la couleur du sommet ; mousse sur le dessus."""
    t = photos()
    m, g = nouveau("M_NatBois", two_sided=True)
    uv = g.uv() * g.sp("Zoom", 1.0)
    C = g.tex("TexC", t["ecorceC"], "color", uv)
    N = g.tex("TexN", t["ecorceN"], "normal", uv)
    WP = g.poswm()
    vn = X(g, g.n(unreal.MaterialExpressionVertexNormalWS))
    mo = g.custom(BRUIT + "float2 p=P.xy+P.z*.7; return saturate(smoothstep(.35,.85,N.z+(s.n(p*.021)-.5)*.9+(s.n(p*.09)-.5)*.5)*M);", dict(P=WP, N=vn, M=g.sp("Mousse", 0.0)), 1, "mousse")
    base = C * g.colsommet() * g.sp("Clair", 1.0)
    base = g.lerp(base, g.custom(BRUIT + "float2 p=P.xy+P.z; return lerp(float3(.018,.030,.008), float3(.060,.075,.018), s.n(p*.11));", dict(P=WP), 3, "vert"), mo)
    g.sortie("base", base)
    g.sortie("rug", .9)
    g.sortie("specular", .2)
    g.sortie("normal", g.custom("return normalize(float3(N.xy*F, N.z));", dict(N=N, F=g.sp("Relief", 1.4)), 3, "relief"))
    return fini(m)


def maitre_piste():
    """Piste à ornières : la couleur du sommet et le grain de la photo de terre, projetée à plat."""
    t = photos()
    m, g = nouveau("M_NatPiste", two_sided=True)
    WP = g.poswm()
    uv = g.app(WP.x, WP.y) / 240.0
    C = g.tex("TexC", t["terreC"], "color", uv)
    N = g.tex("TexN", t["terreN"], "normal", uv)
    d = g.custom(BRUIT + """float l=dot(C, float3(.3,.59,.11))/.14;
float grain=.62+.80*smoothstep(.36,.64, s.n(P.xy*.13)*.6+s.n(P.xy*.37)*.4);
return lerp(1.0, l, .62)*grain;""", dict(C=C, P=WP), 1, "grain")
    g.sortie("base", g.colsommet() * d * g.sp("Clair", 1.0))
    g.sortie("rug", .95)
    g.sortie("specular", .1)
    g.sortie("normal", g.custom("return normalize(float3(N.xy*1.6, N.z));", dict(N=N), 3, "relief"))
    return fini(m)


def maitre_fil():
    m, g = nouveau("M_NatFil", two_sided=True)
    g.sortie("base", g.colsommet())
    g.sortie("rug", .5)
    g.sortie("metal", .6)
    return fini(m)


SOL_UV = """float2 d=float2(P.x,-P.y)*0.01-R.xy;
float sn, cs; sincos(Th, sn, cs);
float2 c=K.xy+float2(cs*d.x-sn*d.y, sn*d.x+cs*d.y);      // ville -> carte
return float4((c.x-E.x)/(E.z-E.x), (E.w-c.y)/(E.w-E.y), c.x, c.y);"""

# la matière de sol de tools/nature/rendu.py : photo près des pieds, coulées peintes au loin seulement
SOL_COULEUR = BRUIT + """float dist=length(CP-P);
float3 col=lerp(A, B, saturate((dist-3000)/8000));          // le tapis d'Unreal cache le sol : les coulées viennent plus tôt
float terre=Terre;
const float3 LUM=float3(.2126,.7152,.0722);
float d=lerp(dot(G,LUM)/.16, dot(T,LUM)/.14, terre);
float3 c=col*lerp(1.0, d, lerp(.75,.12, saturate((dist-2500)/11500)));
float3 grain=lerp((H1+H2)*.5, T2, terre);
float3 teinte=grain*lerp(float3(1,1,1), col*float3(4.3,5.0,8.2), .55);
c=lerp(c, teinte*Grain, .72*(1-saturate((dist-1200)/6300)));
float2 p=P.xy*.01*.55; float bn=s.n(p)*.55+s.n(p*2.1+7.3)*.28+s.n(p*4.3+3.1)*.17;
c*=lerp(.72, 1.28, saturate((bn-.35)/.30));
float pres=1-saturate((dist-600)/2400);
float caillou=smoothstep(.34,.66, s.n(P.xy*.155))*.6+smoothstep(.36,.64, s.n(P.xy*.43+11.7))*.4;
c*=lerp(1.0, .66+.70*caillou, terre*pres);                  // gravillons clairs et creux sombres sur la terre
c=lerp(c, dot(c,LUM).xxx, .12*terre)*lerp(1.0, .88, terre);
float2 bord=min(UV.zw-E.xy, E.zw-UV.zw);
return lerp(Base, c*Clair, saturate(min(bord.x,bord.y)/40)*smoothstep(.62,.80,VN.z));       // sur une paroi, la roche du socle reste"""

SOL_RELIEF = """float2 bord=min(UV.zw-E.xy, E.zw-UV.zw);
float k=saturate(min(bord.x,bord.y)/40)*(1-saturate((length(CP-P)-800)/3200))*smoothstep(.62,.80,VN.z);
float2 n=lerp(NH.xy*.9, NT.xy*1.8, Terre)*k;
return normalize(float3(N.xy+n, N.z));"""


def maitre_sol():
    """Le sol du socle, recouvert dans l'emprise de la zone par sa couleur à elle (herbe sèche, terre, boue, coulées au loin)."""
    ch = f"{MAT}/M_NatSol"
    if EAL.does_asset_exist(ch):
        EAL.delete_asset(ch)
    if not EAL.duplicate_asset(f"{MONDE}/Materiaux/M_SocleSol", ch):
        raise RuntimeError("M_SocleSol introuvable : la grande carte n'est pas importée")
    m = unreal.load_asset(ch)
    t = photos()
    if not parois.deja(m):                                           # grande carte importée avant que ses falaises n'aient leur roche
        parois.habille(m, t["rocheC"], t["rocheN"])
    base = MEL.get_material_property_input_node(m, unreal.MaterialProperty.MP_BASE_COLOR)
    sortie_base = MEL.get_material_property_input_node_output_name(m, unreal.MaterialProperty.MP_BASE_COLOR)
    g = Graphe(m)
    g.k = 1600                                                       # à droite des nœuds d'origine
    VN = X(g, g.n(unreal.MaterialExpressionVertexNormalWS))
    blanc = "/Engine/EngineResources/WhiteSquareTexture"
    WP = g.poswm()
    CP = X(g, g.n(unreal.MaterialExpressionCameraPositionWS))
    E = g.vp4("Emprise", (0, 0, 1, 1))
    uv = g.custom(SOL_UV, dict(P=WP, R=g.vp4("Ville", (0, 0, 0, 0)), K=g.vp4("Carte", (0, 0, 0, 0)), Th=g.sp("Theta", 0.0), E=E), 4, "sol_uv")
    A = g.tex("SolPres", blanc, "color", uv.rg)
    B = g.tex("SolLoin", blanc, "color", uv.rg)
    ta = X(g, A.e, "A")
    ech = lambda nom, ch_, taille: g.tex(nom, ch_, "color", g.app(WP.x, WP.y) / (taille * 100.0))
    c = g.custom(SOL_COULEUR, dict(Base=X(g, base, sortie_base), A=A, B=B, Terre=ta, G=ech("G", t["solC"], 3.1), T=ech("T", t["terreC"], 2.4),
                                   H1=ech("H1", t["herbeC"], 1.9), H2=ech("H2", t["herbeC"], 3.7), T2=ech("T2", t["terreC"], 1.7),
                                   P=WP, CP=CP, UV=uv, E=E, VN=VN, Grain=g.sp("Grain", 1.0), Clair=g.sp("Clair", 1.0)), 3, "sol_zone")
    g.sortie("base", c)
    avant = MEL.get_material_property_input_node(m, unreal.MaterialProperty.MP_NORMAL)
    nom_sortie = MEL.get_material_property_input_node_output_name(m, unreal.MaterialProperty.MP_NORMAL) if avant else ""
    log("sol du socle : normale", "présente" if avant else "absente", "; en espace tangent :", m.get_editor_property("tangent_space_normal"))
    N0 = X(g, avant, nom_sortie) if avant else VN
    ech_n = lambda nom, ch_, taille: g.tex(nom, ch_, "normal", g.app(WP.x, WP.y) / (taille * 100.0))
    g.sortie("normal", g.custom(SOL_RELIEF, dict(P=WP, CP=CP, UV=uv, E=E, VN=VN, N=N0, NH=ech_n("NH", t["herbeN"], 1.9),
                                                 NT=ech_n("NT", t["terreN"], 1.7), Terre=ta), 3, "sol_relief"))
    for e in (A.e, B.e):
        e.set_editor_property("sampler_source", unreal.SamplerSourceMode.SSM_CLAMP_WORLD_GROUP_SETTINGS)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def vp4(g, nom, val):
    """Paramètre vectoriel rendu avec ses quatre composantes."""
    e = g.n("VectorParameter", parameter_name=nom, default_value=unreal.LinearColor(*val))
    return g.app(X(g, e).rgb, X(g, e, "A"))


Graphe.vp4 = vp4

MAITRES = dict(M_NatPlante=maitre_plante, M_NatTerre=maitre_terre, M_NatBois=maitre_bois, M_NatPiste=maitre_piste, M_NatFil=maitre_fil, M_NatProjete=maitre_projete)

# emplacement de matière des FBX -> (maître, scalaires, vecteurs, textures)
INSTANCES = {
    "UE_vegetal": ("M_NatPlante", dict(Travers=.48, Releve=.45, Variation=.22, Rugosite=.62, Specular=.18, Clair=.80, Saturation=.92), dict(Teinte=(.90, 1.0, .92)), {}),
    "UE_feuille_chene": ("M_NatPlante", dict(Travers=.32, Releve=.12, Variation=.20, Rugosite=.66, Specular=.18, Clair=.68, Saturation=.9, VentHauteur=40.0, VentForce=2.2), dict(Teinte=(.9, 1.0, .95)), {}),
    "UE_petale": ("M_NatPlante", dict(Travers=.45, Releve=.6, Variation=.10, Rugosite=.6, Specular=.15, Eclat=.04, Clair=1.15, Saturation=1.12), {}, {}),
    "UE_aile": ("M_NatPlante", dict(Travers=.40, Releve=0.0, Variation=.30, Rugosite=.55, Specular=.2, Eclat=.06, VentForce=0.0, Saturation=1.08, Clair=1.0), dict(Teinte=(1.0, .80, .58)), {}),
    "UE_herbe_seche": ("M_NatPlante", dict(Travers=0.0, Releve=.4, Variation=.15, Rugosite=.85, Specular=.1), {}, {}),
    "UE_terre": ("M_NatTerre", {}, {}, {}),
    "UE_ecorce_chene": ("M_NatBois", dict(Mousse=.8, Relief=1.6), {}, dict(TexC="ecorceC", TexN="ecorceN")),
    "UE_ecorce": ("M_NatBois", dict(Relief=1.6), {}, dict(TexC="ecorceC", TexN="ecorceN")),
    "UE_bois_gris": ("M_NatBois", dict(Relief=1.0), {}, dict(TexC="boisC", TexN="boisN")),
    "UE_roche": ("M_NatProjete", dict(Moyenne=.158, TailleA=460.0, TailleB=130.0, Lits=.6), {}, dict(TexC="rocheC", TexN="rocheN")),
    "UE_sable": ("M_NatProjete", dict(Moyenne=.127, TailleA=160.0, TailleB=55.0, ForceA=.5, ForceB=.4, Lits=0.0, ReliefA=.6, ReliefB=.5), {}, dict(TexC="sableC", TexN="sableN")),
    "UE_piste": ("M_NatPiste", {}, {}, {}),
    "UE_fil": ("M_NatFil", {}, {}, {}),
}


def instance_mat(nom, dossier, parent):
    ch = f"{dossier}/{nom}"
    mi = unreal.load_asset(ch) if EAL.does_asset_exist(ch) else AT.create_asset(nom, dossier, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, parent)
    return mi


def materiaux():
    t = photos()
    R = {}
    for nom, f in MAITRES.items():
        ch = f"{MAT}/{nom}"
        R[nom] = f() if forcer(nom) or not EAL.does_asset_exist(ch) else unreal.load_asset(ch)
    reglages = lire(FICHE / "nature" / "unreal.json", {}).get("matieres", {})          # retouches propres à la zone, facultatives
    for nom, (maitre, sc, vec, tx) in INSTANCES.items():
        mi = instance_mat("MI_" + nom, MAT, R[maitre])
        for k, v in {**sc, **vec, **reglages.get(nom, {})}.items():
            if isinstance(v, (list, tuple)):
                MEL.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(v[0], v[1], v[2], 1.0))
            else:
                MEL.set_material_instance_scalar_parameter_value(mi, k, float(v))
        for k, v in tx.items():
            MEL.set_material_instance_texture_parameter_value(mi, k, unreal.load_asset(t[v]))
        MEL.update_material_instance(mi)
        EAL.save_loaded_asset(mi)
    # le sol de la zone
    sol = f"{MAT}/M_NatSol"
    m = maitre_sol() if forcer("M_NatSol") or not EAL.does_asset_exist(sol) else unreal.load_asset(sol)
    p = lire(POSE / "pose.json")
    mi = instance_mat("MI_NatSol", ZDIR, m)
    TC = unreal.TextureCompressionSettings
    for k, f in (("SolPres", "sol"), ("SolLoin", "sol_loin")):
        ch = importe_image(POSE / (f + ".png"), ZDIR, "T_" + f, srgb=True, compression_settings=TC.TC_BC7,
                           address_x=unreal.TextureAddress.TA_CLAMP, address_y=unreal.TextureAddress.TA_CLAMP)
        MEL.set_material_instance_texture_parameter_value(mi, k, unreal.load_asset(ch))
    # photos du sol propres à la zone : {"H1": "montagne/textures/forest_leaves_04"...}, clés de maitre_sol ; NH et NT prennent la normale
    for k, d in reglages.get("sol_photos", {}).items():
        f = next((q for q in ((RACINE / "assets" / d / n) for n in (("nor_dx.jpg", "nor.jpg") if k in ("NH", "NT") else ("diff.jpg",))) if q.exists()), None)
        if f:
            q = dict(srgb=False, compression_settings=TC.TC_NORMALMAP, flip_green_channel="nor_dx" not in f.name) if k in ("NH", "NT") else dict(srgb=True)
            MEL.set_material_instance_texture_parameter_value(mi, k, unreal.load_asset(importe_image(f, TEX, "T_" + f.parent.name + "_" + f.stem, **q)))
    Rp = p["repere"]
    for k, v in (("Emprise", p["emprise_sol"]), ("Ville", [*Rp["c_ville"], 0, 0]), ("Carte", [*Rp["c_carte"], 0, 0])):
        MEL.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*v))
    for k, v in {"Theta": Rp["theta"], **reglages.get("sol", {})}.items():
        MEL.set_material_instance_scalar_parameter_value(mi, k, float(v))
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi)
    if ECHECS:
        log("échecs du graphe :", ECHECS[-20:])
    log("matières prêtes")


# ------------------------------------------------------------------ maillages
def fbx():
    """(fichier, chemin du maillage) : les modèles, communs aux zones, et les ouvrages, propres à la zone."""
    for f in sorted((UE / "fbx").glob("*.fbx"), key=lambda f: f.stat().st_size):
        yield f, f"{SM}/SM_{f.stem}"
    for f in sorted((UE / "ouvrages").glob("*.fbx")):
        yield f, f"{ZDIR}/SM_{f.stem}"


def maillages():
    marque = UE / "importes.json"
    vus = lire(marque, {})
    a_faire = []
    for f, ch in fbx():
        sig = [f.stat().st_size, int(f.stat().st_mtime)]
        if vus.get(ch) != sig or not EAL.does_asset_exist(ch):
            a_faire.append((f, ch, sig))
    log(len(a_faire), "maillages à importer")
    for i in range(0, len(a_faire), 6):
        IM.importe([(f, *ch.rsplit("/", 1)) for f, ch, _ in a_faire[i:i + 6]], lambda n: True)
        for f, ch, sig in a_faire[i:i + 6]:
            if regle_maillage(ch):
                vus[ch] = sig
        marque.write_text(json.dumps(vus, indent=0), encoding="utf-8")
        unreal.SystemLibrary.collect_garbage()
        log("importés :", min(i + 6, len(a_faire)), "/", len(a_faire))
    # les réglages (matières, Nanite) sont rejoués sur tout sans réimporter
    if ENV.get("VC_NATURE_REGLER"):
        for _, ch in fbx():
            regle_maillage(ch)


def regle_maillage(ch):
    m = unreal.load_asset(ch)
    nom = ch.rsplit("/", 1)[1][3:]
    if not isinstance(m, unreal.StaticMesh):
        log("maillage absent :", ch)
        return False
    muet = unreal.PropertyAccessChangeNotifyMode.NEVER
    neufs = []
    for s in m.get_editor_property("static_materials"):
        k = str(s.get_editor_property("imported_material_slot_name") or s.get_editor_property("material_slot_name")).split(".")[0]
        a = unreal.load_asset(f"{MONDE}/Materiaux/M_SocleEau_bayou" if k == "UE_eau" else f"{MAT}/MI_{k}")
        if a:
            s.set_editor_property("material_interface", a)
        else:
            log("matière absente :", nom, k)
        neufs.append(s)
    m.set_editor_property("static_materials", neufs, muet)
    b = m.get_editor_property("body_setup")
    if b:
        b.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE if nom.startswith(SOLIDES) else unreal.CollisionTraceFlag.CTF_USE_DEFAULT, muet)
    ns = m.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", nom != "nat_mare")
    try:
        ns.set_editor_property("shape_preservation", unreal.NaniteShapePreservation.VOXELIZE if nom.startswith(ARBRES) and nom.endswith("_loin")
                               else unreal.NaniteShapePreservation.PRESERVE_AREA)
    except Exception as e:
        log("forme non gardée", nom, str(e)[:60])
    t = m.get_num_triangles(0)
    ns.set_editor_property("fallback_target", unreal.NaniteFallbackTarget.PERCENT_TRIANGLES)
    ns.set_editor_property("fallback_percent_triangles", min(1.0, (80000 if nom.startswith(REPERES) else 24000 if nom.startswith(SOLIDES) else 3000) / max(1, t)))
    m.set_editor_property("nanite_settings", ns)
    EAL.save_loaded_asset(m)
    return True


# ------------------------------------------------------------------ niveau
def acteurs():
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def bp_instances():
    chemin = JEU + "/BP_NatureInstances"
    if EAL.does_asset_exist(chemin):
        return unreal.load_asset(chemin)
    f = unreal.BlueprintFactory()
    f.set_editor_property("parent_class", unreal.Actor)
    bp = AT.create_asset("BP_NatureInstances", JEU, unreal.Blueprint, f)
    sub = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    handles = sub.k2_gather_subobject_data_for_blueprint(bp)
    p = unreal.AddNewSubobjectParams(parent_handle=handles[0], new_class=unreal.HierarchicalInstancedStaticMeshComponent, blueprint_context=bp)
    h, _ = sub.add_new_subobject(p)
    sub.rename_subobject(h, "Instances")
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    return bp


def groupe(etiquette, dossier, mesh, transforms, debut=0, fin=0, ombre=True, couvert=False, solide=False, vent_loin=VENT_LOIN, rayons=True, toujours=False):
    """Un acteur à copies : mesh visible entre debut et fin cm (fin 0 : sans limite). transforms : (x, y, z, rotation, échelle)."""
    n = len(transforms)
    cx, cy, cz = (sum(t[0][k] for t in transforms) / n for k in range(3))
    a = acteurs().spawn_actor_from_class(bp_instances().generated_class(), unreal.Vector(cx, cy, cz))
    classe = unreal.HierarchicalInstancedStaticMeshComponent
    comp = lambda: a.get_component_by_class(classe)
    a.root_component.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    comp().set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    a.set_editor_property("enable_auto_lod_generation", False)
    if toujours:                                 # grande carte : reste chargé au-delà de la portée des blocs (384 m)
        a.set_editor_property("is_spatially_loaded", False)
    comp().set_static_mesh(mesh)
    if solide:
        comp().set_collision_profile_name("BlockAll")
    else:
        comp().set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    reglages = dict(cast_shadow=ombre, instance_min_draw_distance=int(debut), instance_end_cull_distance=int(fin),
                    world_position_offset_disable_distance=int(vent_loin), can_ever_affect_navigation=False, generate_overlap_events=False,
                    # le vent ne fait pas recalculer les ombres à chaque image : elles restent celles du repos
                    shadow_cache_invalidation_behavior=unreal.ShadowCacheInvalidationBehavior.STATIC)
    if not rayons:                               # des centaines de milliers de rameaux : hors de la scène du lancer de rayons
        reglages.update(affect_distance_field_lighting=False, visible_in_ray_tracing=False)
    if couvert:                                  # l'herbe et les fleurs ne coûtent rien à Lumen ni au lancer de rayons
        reglages.update(affect_distance_field_lighting=False, visible_in_ray_tracing=False, affect_dynamic_indirect_lighting=False)
    for k, v in reglages.items():
        try:
            comp().set_editor_property(k, v)
        except Exception as e:
            ECHECS.append(f"{k} : {str(e)[:80]}")
    comp().add_instances([unreal.Transform(location=unreal.Vector(x - cx, y - cy, z - cz), rotation=r, scale=s) for (x, y, z), r, s in transforms], False, False)
    if comp().get_instance_count() != n:
        ECHECS.append(f"{etiquette} : {comp().get_instance_count()} copies au lieu de {n}")
    a.set_actor_label(etiquette)
    a.set_folder_path(dossier)
    return a


def pose_lots(genres, prefixe):
    """Pose les copies de pose.json dont le genre est demandé. -> (acteurs, copies)."""
    p = lire(POSE / "pose.json")
    man = lire(UE / "manifeste.json")["modeles"]
    D = array("f")
    D.frombytes((POSE / "pose.bin").read_bytes())
    meshes = {}

    def mesh(nom):
        if nom not in meshes:
            meshes[nom] = unreal.load_asset(f"{SM}/SM_{nom}")
        return meshes[nom]

    plats = set()
    modeles = {**MODELES, **lire(FICHE / "nature" / "unreal.json", {}).get("modeles", {})}
    na = nc = 0
    for lot in p["lots"]:
        genre, nom, bloc = lot["genre"], lot["modele"], lot["bloc"]
        if genre not in genres:
            continue
        T = []
        for k in range(lot["debut"], lot["debut"] + lot["n"]):
            x, y, z, pitch, yaw, roll, e, ez = D[8 * k:8 * k + 8]
            T.append(((x, y, z), unreal.Rotator(roll=roll, pitch=pitch, yaw=yaw), unreal.Vector(e, e, ez)))
        m = mesh(nom)
        if m is None:
            ECHECS.append("maillage absent : " + nom)
            continue
        fiche = man.get(nom, {})
        loin_mesh = mesh(fiche["fbx_loin"]) if fiche.get("fbx_loin") else None
        proche = None if lot["proche"] is None else 100 * lot["proche"]
        fin = FIN if lot["loin"] is None else 100 * lot["loin"]
        boite = m.get_bounding_box()
        couvert = not nom.startswith(ARBRES) and proche is not None and proche <= 7000 and boite.max.z - boite.min.z < 250
        solide = nom.startswith(SOLIDES) and genre == "copies"
        regl = modeles.get(nom, {})
        if regl.get("ez", 1.0) != 1.0:
            T = [(o, r, unreal.Vector(s.x, s.y, s.z * regl["ez"])) for o, r, s in T]
        fleur = any(s.get_editor_property("material_interface") and s.get_editor_property("material_interface").get_name() == "MI_UE_petale"
                    for s in m.get_editor_property("static_materials"))
        et = f"{prefixe}_{bloc}_{genre}_{nom}"
        dossier = f"{prefixe}/{bloc}"
        L = []
        if genre.startswith("fond"):
            L.append((et, loin_mesh or m, dict(ombre=True, vent_loin=0, toujours=True)))
        elif genre == "rameaux":
            L.append((et, m, dict(fin=proche, couvert=False, rayons=False)))
        elif couvert:
            plat = boite.max.z < PLAT
            if plat:
                plats.add(nom)
            ras = boite.max.z < RAS
            ombre = proche if plat else min(OMBRE_RAS if ras else OMBRE_COUVERT, proche)
            L.append((et, m, dict(fin=ombre, ombre=not plat, couvert=True)))
            if proche > ombre:
                L.append((et + "_sans_ombre", m, dict(debut=ombre, fin=proche, ombre=False, couvert=True)))
        else:
            L.append((et, m, dict(fin=proche, solide=solide, toujours=nom.startswith(REPERES))))
        if not genre.startswith("fond") and genre != "rameaux" and loin_mesh and fin > proche:
            L.append((et + "_loin", loin_mesh, dict(debut=proche, fin=fin, ombre=not couvert, couvert=couvert, vent_loin=0, toujours=nom.startswith(ARBRES))))
        for etq, me, kw in L:
            Te = T
            if etq.endswith("_loin") and couvert and fleur:          # de loin, des corolles d'un pixel disparaissent dans l'herbe
                k = regl.get("grossir_loin", GROSSIR_LOIN)
                Te = [(o, r, unreal.Vector(s.x * k, s.y * k, s.z * 1.1)) for o, r, s in T]
                for j in range(int(regl.get("doubler_loin", DOUBLER_LOIN))):
                    Te += [((o[0] + 90 * math.cos(o[0] * .37 + o[1] * .11 + 2 * j), o[1] + 90 * math.sin(o[0] * .37 + o[1] * .11 + 2 * j), o[2]), r, s)
                           for o, r, s in Te[:len(T)]]
            groupe(etq, dossier, me, Te, **kw)
            na += 1
            nc += len(Te)
    log("sans ombre (ras du sol) :", ", ".join(sorted(plats)))
    return na, nc


def pose_ouvrages(prefixe):
    """Pistes, fils et mare de la zone, à l'origine du secteur (celle de tools/nature/export_ouvrages.py)."""
    p = lire(POSE / "pose.json")
    socle = socle_fonctions(p["repere"])
    O = socle["ue"](p["centre"][0], p["centre"][1], 0)
    for f in sorted((UE / "ouvrages").glob("*.fbx")):
        m = unreal.load_asset(f"{ZDIR}/SM_{f.stem}")
        if m is None:
            ECHECS.append("ouvrage absent : " + f.stem)
            continue
        a = acteurs().spawn_actor_from_class(unreal.StaticMeshActor, O, socle["cap_ue"](0.0))
        c = a.static_mesh_component
        c.set_static_mesh(m)
        c.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
        if f.stem != "nat_piste":
            c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        if f.stem == "nat_mare":
            c.set_editor_property("cast_shadow", False)
        a.set_actor_label(f"{prefixe}_{f.stem}")
        a.set_folder_path(prefixe)


def socle_fonctions(R):
    """ue() et cap_ue() de socle.py, après avoir vérifié que le secteur a été calculé dans le même repère."""
    import socle
    if any(abs(a - b) > 1e-6 for k in ("c_carte", "c_ville") for a, b in zip(socle.R[k], R[k])) or abs(socle.R["theta"] - R["theta"]) > 1e-9:
        raise RuntimeError("le repère de la grande carte a changé : relancer tools/nature/pour_unreal.py")
    return dict(ue=socle.ue, cap_ue=socle.cap_ue)


def pose_terrain():
    """Le terrain et l'eau des blocs de la grande carte autour du secteur, comme socle.pose_bloc."""
    p = lire(POSE / "pose.json")
    man = lire(RACINE / "out" / "carte" / "socle" / "manifeste.json")
    socle = socle_fonctions(p["repere"])
    cx, cy = p["centre"]
    ex0, ey0, ex1, ey1 = p["emprise_sol"]
    sol = unreal.load_asset(f"{MONDE}/Materiaux/M_SocleSol")
    zone = unreal.load_asset(f"{ZDIR}/MI_NatSol")
    n = 0
    for ident, b in man["blocs"].items():
        x0, y0, x1, y1 = b["boite"]
        mx, my = (x0 + x1) / 2 - cx, (y0 + y1) / 2 - cy
        if math.hypot(mx, my) > 7500:
            continue
        dans = x1 > ex0 and x0 < ex1 and y1 > ey0 and y0 < ey1
        for partie in ("terrain", "eau"):
            ch = f"{MONDE}/Maillages/Blocs/SM_{partie}_{ident.replace('-', 'm')}"
            mesh = unreal.load_asset(ch) if partie in b["empreintes"] and EAL.does_asset_exist(ch) else None
            if not mesh:
                continue
            a = acteurs().spawn_actor_from_class(unreal.StaticMeshActor, socle["ue"](x0, y0, 0), socle["cap_ue"](0.0))
            c = a.static_mesh_component
            c.set_static_mesh(mesh)
            c.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
            if dans and partie == "terrain":            # le joint entre deux blocs porte un trait d'ombre
                c.set_editor_property("cast_shadow", False)
            a.set_actor_label(f"{partie}_{ident}")
            a.set_folder_path("Carte")
            if partie == "terrain":
                c.set_material(0, zone if dans else sol)
            else:
                c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
                for k, nom in enumerate(c.get_material_slot_names()):
                    mm = unreal.load_asset(f"{MONDE}/Materiaux/M_SocleEau_" + str(nom).split(".")[0].replace("socle_eau_", ""))
                    if mm:
                        c.set_material(k, mm)
            n += 1
    log("terrain :", n, "maillages")


def lumiere():
    """Le ciel de ciel.py, au soleil de l'après-midi des images de référence (sud-ouest), avec l'exposition de la rase campagne du socle."""
    import ciel
    p = lire(POSE / "pose.json")
    r = lire(FICHE / "nature" / "unreal.json", {}).get("lumiere", {})
    az = r.get("soleil_azimut_carte", 232.0) - math.degrees(p["repere"]["theta"])
    ciel.applique_jour({"square": dict(soleil_elevation_deg=r.get("soleil_hauteur", 46.0), soleil_azimut_deg=az)})
    for a in acteurs().get_all_level_actors():
        if isinstance(a, unreal.PostProcessVolume):
            st = a.get_editor_property("settings")
            ciel.pp_regle(st, auto_exposure_bias=r.get("exposition", 10.0))
            a.set_editor_property("settings", st)
        if isinstance(a, unreal.ExponentialHeightFog):
            ciel.regle(a.get_component_by_class(unreal.ExponentialHeightFogComponent), fog_density=r.get("brume", .0022), fog_height_falloff=.05,
                       start_distance=20000.0, enable_volumetric_fog=False)
        if isinstance(a, unreal.VolumetricCloud):
            nuages(a.get_component_by_class(unreal.VolumetricCloudComponent), r.get("nuages", {}))


def nuages(comp, reglages):
    """Les nuages du moteur, avec les paramètres de la fiche de la zone (noms du matériau du moteur)."""
    ciel_ = comp.get_editor_property("material")
    base = ciel_.get_editor_property("parent") if isinstance(ciel_, unreal.MaterialInstance) else ciel_
    log("nuages :", base.get_path_name(), "scalaires", [str(n) for n in MEL.get_scalar_parameter_names(base)],
        "vecteurs", [str(n) for n in MEL.get_vector_parameter_names(base)])
    log("nuages, défauts :", {str(n): round(MEL.get_material_default_scalar_parameter_value(base, n), 3) for n in MEL.get_scalar_parameter_names(base)})
    comp.set_editor_property("layer_bottom_altitude", float(reglages.get("base_km", 2.0)))
    comp.set_editor_property("layer_height", float(reglages.get("epaisseur_km", 3.0)))
    sc = reglages.get("parametres", {})
    if sc:
        mi = instance_mat("MI_NatNuages", ZDIR, ciel_)
        for k, v in sc.items():
            MEL.set_material_instance_scalar_parameter_value(mi, k, float(v))
        MEL.update_material_instance(mi)
        EAL.save_loaded_asset(mi)
        comp.set_editor_property("material", mi)


def niveau():
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    ch = f"{JEU}/{CARTE}"
    if EAL.does_asset_exist(ch):
        les.load_level(ch)
        for a in acteurs().get_all_level_actors():
            if not isinstance(a, (unreal.WorldSettings, unreal.Brush)):
                a.destroy_actor()
    else:
        les.new_level(ch, False)
    lumiere()
    pose_terrain()
    pose_ouvrages("nature")
    na, nc = pose_lots(("copies", "rameaux", "bande", "accotement", "monarques", "fond", "fond_essai"), "nature")
    log("copies :", nc, "en", na, "acteurs")
    p = lire(POSE / "pose.json")
    v = p["vues"].get("arrivee") or next(iter(p["vues"].values()))
    ps = acteurs().spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(v["lieu_cm"][0], v["lieu_cm"][1], v["sol_cm"] + 120),
                                          unreal.Rotator(roll=0, pitch=0, yaw=v["lacet"]))
    ps.set_actor_label("Depart")
    w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    w.get_world_settings().set_editor_property("kill_z", -100000.0)
    les.save_current_level()
    log("niveau", CARTE, "enregistré")


def monde():
    """La zone dans la grande carte : ses acteurs (nature_<nn>_*) sont retirés puis reposés. Le sol et le retrait des plantes provisoires
    sont faits par socle.py, qui lit « monde » dans la fiche de la zone : le lancer d'abord (VC_SOCLE=niveau)."""
    import socle
    prefixe = "nature_" + ZONE
    n = socle.supprime_acteurs(socle.NIVEAU, lambda d: not str(d.get_editor_property("label")).startswith(prefixe + "_"))
    log("anciens acteurs retirés :", n)
    pose_ouvrages(prefixe)
    na, nc = pose_lots(("copies", "rameaux", "bande", "accotement", "monarques", "fond"), prefixe)
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    log("grande carte :", nc, "copies en", na, "acteurs")


if __name__ == "__main__":
    for q in ENV.get("VC_NATURE", "materiaux,maillages,niveau").split(","):
        globals()[q]()
        log("étape finie :", q)
    for e in ECHECS[:30]:
        log("ÉCHEC", e)
    log("fini,", len(ECHECS), "échecs")
