"""Bayou jouable (chantier M21) : matériaux, maillages et niveau /Game/Bayou/L_Bayou, d'après out/bayou/ue (tools/bayou_export.py) et out/bayou/plan.

    UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=unreal/scripts/bayou.py -AllowCommandletRendering
    VC_BAYOU=donnees,materiaux,maillages,niveau (défaut : tout) ; VC_BAYOU_MAILLES=nom,nom : réimporter ceux-là seulement ; VC_BAYOU_MAT=nom,nom : ces matériaux seulement ; VC_FORCER_MAT=1 : refaire les matériaux.

Les plantes (270 000 copies), les bêtes, les lampes et la barque ne sont pas dans le niveau : le plugin VCBayou les pose au démarrage d'après Data/bayou.
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path

try:
    import unreal
except ImportError:                                       # étape donnees, en Python ordinaire
    from unittest.mock import MagicMock
    unreal = sys.modules["unreal"] = MagicMock()

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
from graphe_mat import ECHECS, Graphe, X  # noqa: E402

UE, PLAN, DATA = RACINE / "out" / "bayou" / "ue", RACINE / "out" / "bayou" / "plan", RACINE / "unreal" / "VieuxCarre" / "Data" / "bayou"
JEU, MAT, TEX, SM = "/Game/Bayou", "/Game/Bayou/Materiaux", "/Game/Bayou/Textures", "/Game/Bayou/Maillages"
EAL, MEL, AT = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.AssetToolsHelpers.get_asset_tools()
BM, SMO = unreal.BlendMode, unreal.MaterialShadingModel
P = unreal.PositionTransformSource if hasattr(unreal, "PositionTransformSource") else unreal.MaterialPositionTransformSource
ENV = os.environ
FORCER = ENV.get("VC_FORCER_MAT") == "1"
MPC_V = "/Game/Ville/Materiaux/MPC_Ville"
T0 = time.time()


def log(*a):
    unreal.log_warning("[bayou] " + " ".join(map(str, a)) + f" ({time.time() - T0:.0f} s)")


def matieres():
    d = {}
    for f in sorted(UE.glob("matieres_*.json")):
        d.update(json.load(open(f, encoding="utf-8"))["matieres"])
    return d


# ------------------------------------------------------------------ données du plugin
def dortoir():
    """Île aux hérons (M30) : arbres presque nus et perchoirs des aigrettes, d'après out/bayou/ue/perchoirs.json (bayou_export.py --lots envol)."""
    import numpy as np
    f = UE / "perchoirs.json"
    if not f.exists():
        return
    P, r = json.load(open(f)), np.random.default_rng(30)
    H = np.load(PLAN / "hauteur.npy")
    ARBRES = [("cypres7", 776, 607, 1.), ("cypres8", 783.5, 603.5, 1.05), ("cypres7", 787, 609, .86), ("cypres7", 781.5, 596.5, 1.1), ("cypres8", 770.5, 601.5, .92), ("cypres7", 767, 610, .8),
              ("cypres8", 778.5, 615, .84), ("cypres7", 791, 599.5, .9), ("cypres7", 772, 593.5, .74)]
    S, Q = {}, []
    for k, (n, x, y, e) in enumerate(ARBRES):
        a, z = float(r.uniform(0, 6.283)), float(H[round(y * 2), round(x * 2)]) - .12
        S.setdefault(n, []).append((x, y, z, a, e, 0., 0.))
        p = np.array(P[n]["p"])
        p = p[r.permutation(len(p))[:52]]
        u = np.stack([x + e * (p[:, 0] * np.cos(a) - p[:, 1] * np.sin(a)), y + e * (p[:, 0] * np.sin(a) + p[:, 1] * np.cos(a)), z + e * p[:, 2]], 1)
        g = np.argsort(np.arctan2(p[:, 1], p[:, 0]))
        for i, j in enumerate(g):
            Q.append([*(round(float(v), 3) for v in u[j]), k * 5 + i // 11])
    for n, L in S.items():
        np.array(L, np.float32).tofile(DATA / "semis" / f"{n}.bin")
    json.dump(dict(perchoirs=Q), open(DATA / "envol.json", "w"))
    log("dortoir :", len(ARBRES), "arbres,", len(Q), "aigrettes")


def donnees():
    import numpy as np                                    # absents du Python d'Unreal : VC_BAYOU=donnees python unreal/scripts/bayou.py
    from PIL import Image
    (DATA / "semis").mkdir(parents=True, exist_ok=True)
    for f in ("grille.bin", "plan.json"):
        shutil.copy2(PLAN / f, DATA / f)
    for f in PLAN.glob("semis/*.bin"):
        shutil.copy2(f, DATA / "semis" / f.name)
    dortoir()
    sys.path.insert(0, str(RACINE / "tools"))
    import bayou_degage
    if bayou_degage.EMPRISES.exists():          # arbres, plantes et bêtes sortis des constructions (tools/verif_collisions_bayou.py)
        log("dégagement :", bayou_degage.degage(DATA))
    v, l = (json.load(open(UE / f"ajouts_{q}.json", encoding="utf-8")) for q in ("village", "lieux"))
    json.dump(dict(lampes=v["lampes"] + l["lampes"], copies=l["copies"], port=l["port"], cloche=l.get("cloche"), fumees=v.get("fumees", [])), open(DATA / "ajouts.json", "w"))
    # carte lue par l'eau et le sol : R profondeur (0 à 2,55 m), V lentilles d'eau, B distance à la rive
    H = np.load(PLAN / "hauteur.npy")
    r = np.random.default_rng(4)
    from scipy import ndimage as nd
    b = sum(nd.zoom(r.normal(size=(H.shape[0] // k + 3, H.shape[1] // k + 3)), k, order=3)[:H.shape[0], :H.shape[1]] * p for k, p in ((90, 1.), (34, .6), (12, .3)))
    eau = H < 0
    d = nd.distance_transform_edt(eau) * .5
    len_ = np.clip((b - .35) * 1.3, 0, 1) * np.clip(1.25 - d / 14, 0, 1) * eau                     # lentilles : anses calmes, près des rives
    im = np.dstack([np.clip(-H * 100, 0, 255), nd.gaussian_filter(len_, 1.2) * 255, np.clip(d * 8, 0, 255)]).astype(np.uint8)
    Image.fromarray(im).resize((2048, 2048), Image.BILINEAR).save(DATA.parent.parent.parent.parent / "out" / "bayou" / "ue" / "carte.png")
    log("données copiées")


# ------------------------------------------------------------------ matériaux
def nouveau(nom, **props):
    ch = f"{MAT}/{nom}"
    m = unreal.load_asset(ch) if EAL.does_asset_exist(ch) else AT.create_asset(nom, MAT, unreal.Material, unreal.MaterialFactoryNew())
    # d'abord le modèle par défaut : une eau « Single Layer Water » qu'on refait serait recompilée sans sa sortie et déclarée en échec
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    MEL.delete_all_material_expressions(m)
    for k, v in props.items():
        m.set_editor_property(k, v)
    for u in ("MATUSAGE_NANITE", "MATUSAGE_INSTANCED_STATIC_MESHES"):
        try:
            MEL.set_material_usage(m, getattr(unreal.MaterialUsage, u))
        except Exception as e:
            log("usage ignoré", u, str(e)[:60])
    return m, Graphe(m)


def fini(m):
    for k in ("used_with_nanite", "used_with_instanced_static_meshes", "used_with_voxels"):          # sans le dernier, les feuillages en voxels passent en damier gris
        try:
            m.set_editor_property(k, True)
        except Exception as e:
            log("usage non posé :", k, str(e)[:80])
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)


TEINTES = dict(
    f_sousbois=dict(clair=(.055, .092, .022), sombre=(.100, .135, .036)), f_cirier=dict(clair=(.040, .070, .024), sombre=(.072, .105, .038)),
    f_palmetto=dict(clair=(.050, .088, .026), sombre=(.092, .130, .044)), f_cypres=dict(clair=(.080, .122, .028), sombre=(.150, .182, .050)),
    f_herbe=dict(clair=(.058, .100, .022), sombre=(.120, .150, .042)), f_cypres_roux=dict(clair=(.24, .100, .028), sombre=(.22, .165, .045)),
    f_chene=dict(clair=(.052, .076, .028), sombre=(.098, .118, .046)), m_chaux_ecaillee=dict(teinte=(.13, .12, .096), zoom=.9), f_erable=dict(clair=(.22, .055, .016), sombre=(.27, .145, .030)), ecorce_cypres=dict(teinte=(.46, .47, .45)), d_rouge=dict(c=(.15, .030, .022), rug=.65), lucioles=dict(emis=6000.), f_lotus=dict(clair=(.030, .070, .034), sombre=(.062, .112, .046), lum=(.18, .30, .07), rug=.62), lanterne=dict(emis=80.))
VENT = """float t=T*F; float2 d=float2(sin(t+WP.x*.011+WP.y*.007),cos(t*.83+WP.y*.013-WP.x*.005));
float r=.55+.45*sin(T*.23+WP.x*.0004); float f=sin(T*5.1+WP.x*.09+WP.z*.13)*cos(T*3.7+WP.y*.11);
return float3(d*A*r, 0)+float3(.35,.3,1)*f*B*r;"""
BRANCHES = """float r=length(LP.xy); float ph=LP.x*.0042+LP.y*.0036+R*6.28; float k=pow(saturate((r-25)/600),1.4)*(1+.0006*r);
float g=.45+.55*sin(T*.19+WP.x*.00035+WP.y*.0002)*sin(T*.071+1.3); g=max(g,.12)*(1+1.4*P);
float h=saturate((LP.z-700)/1900); h*=h;
float3 o=k*g*float3(10*sin(T*.95+ph)+6, 7*sin(T*.81+ph*1.3), 11*sin(T*1.27+ph*1.8)+3*sin(T*2.9+ph*3));
o.xy+=h*g*(9*sin(T*.52+R*6.28)+7)*float2(.86,.5); return o*A;"""          # tronc fixe ; écorce et feuillage lisent la même fonction : la feuille suit sa branche
BRUIT = """struct S{ float h(float2 p){p=frac(p*float2(.1031,.1030)); p+=dot(p,p.yx+33.33); return frac((p.x+p.y)*p.y);}
float n(float2 p){float2 i=floor(p),f=frac(p); f=f*f*(3-2*f); return lerp(lerp(h(i),h(i+float2(1,0)),f.x),lerp(h(i+float2(0,1)),h(i+1),f.x),f.y);}
float2 g(float2 p){float e=.08; float a=n(p); return float2(n(p+float2(e,0))-a,n(p+float2(0,e))-a)/e;}}; S s;"""


def branches(g, r):
    """Flexion des branches et de la cime, en cm du monde (paramètre Arbre : 0 pour ce qui n'est pas un arbre)."""
    lp = X(g, g.n(unreal.MaterialExpressionLocalPosition, local_origin=unreal.LocalPositionOrigin.INSTANCE))
    pl = g.mpc("/Game/Meteo/MPC_Meteo", "Pluie") if EAL.does_asset_exist("/Game/Meteo/MPC_Meteo") else g.k_(0.)
    return g.custom(BRANCHES, dict(LP=lp, WP=g.poswm(), T=temps(g), R=r, P=pl, A=g.sp("Arbre", 0.)), 3, "branches")


# la végétation s'écarte : Corps (position de Camille), Trace (la même, en retard : les tiges se relèvent après le passage), Barque (coque en long)
ECARTE = """float3 o=0; float3 P[2]={C.xyz,Q.xyz}; float2 rr=float2(85,70); float2 ff=float2(1,.65);
for(int i=0;i<2;i++){ float2 d=WP.xy-P[i].xy; float l=length(d)+1; float v=saturate(1-abs(WP.z-P[i].z)/130); float q=saturate(1-l/rr[i]); q=q*q*(3-2*q);
 float3 e=float3(d/l*rr[i]*.62*q, -26*q)*v*ff[i]; if(dot(e,e)>dot(o,o)) o=e; }
float4 M[2]={G,D}; for(int j=0;j<2;j++){ float3 v=WP-M[j].xyz; float q=saturate(1-length(v)/42); q=q*q*(3-2*q)*M[j].w; o.xy+=v.xy/(length(v.xy)+1)*22*q; }
float2 u=float2(cos(B.z),sin(B.z)); float2 d=WP.xy-B.xy; float a=dot(d,u), b=dot(d,float2(-u.y,u.x)); float q=saturate(1.25-length(float2(a/290,b/120))); q=q*q*(3-2*q);
float3 e=float3(float2(-u.y,u.x)*sign(b)*75*q, -22*q)*saturate(1-abs(WP.z-25)/170); if(dot(e,e)>dot(o,o)) o=e;
float w=lerp(saturate(LP.z/38), saturate((length(LP.xy)-14)/45), A); return o*w*K;"""


def mpc_bayou():
    """Positions écrites à chaque image par VCBayou. Ajoute ce qui manque sans refaire l'existant."""
    ch = f"{MAT}/MPC_Bayou"
    c = unreal.load_asset(ch) if EAL.does_asset_exist(ch) else AT.create_asset("MPC_Bayou", MAT, unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
    L = list(c.get_editor_property("vector_parameters"))
    a = {str(p.get_editor_property("parameter_name")) for p in L}
    for n in ("Barque", "Joueur", "Corps", "Trace", "MainG", "MainD"):
        if n not in a:
            p = unreal.CollectionVectorParameter()
            p.set_editor_property("parameter_name", n), p.set_editor_property("default_value", unreal.LinearColor(-1e6, 0, 0, 0))
            L.append(p)
    if "Origine" not in a:                                   # place du bayou dans le monde (0 sur sa carte)
        p = unreal.CollectionVectorParameter()
        p.set_editor_property("parameter_name", "Origine"), p.set_editor_property("default_value", unreal.LinearColor(0, 0, 0, 0))
        L.append(p)
    if len(L) != len(a):
        c.set_editor_property("vector_parameters", L)
        EAL.save_loaded_asset(c)
    return c


def ecarte(g, c):
    lp = X(g, g.n(unreal.MaterialExpressionLocalPosition, local_origin=unreal.LocalPositionOrigin.INSTANCE))
    p = lambda n: X(g, g.n("CollectionParameter", collection=c, parameter_name=n))
    return g.custom(ECARTE, dict(WP=g.poswm(), LP=lp, C=p("Corps"), Q=p("Trace"), B=p("Barque"), G=p("MainG"), D=p("MainD"), A=g.sp("Arbre", 0.), K=g.sp("Souple", 1.)), 3, "ecarte")


def temps(g):
    return X(g, g.n("Time"))


def maitres():
    blanc, masque = "/Game/Ville/Textures/T_Blanc", "/Game/Ville/Textures/T_Masque"
    norm = "/Game/Ville/Textures/T_NormalePlate"
    R = {}
    # feuilles : deux verts tirés par copie et par endroit, lumière à travers, vent
    m, g = nouveau("M_BFeuille", shading_model=SMO.MSM_TWO_SIDED_FOLIAGE, two_sided=True)
    WP = g.poswm()
    r = X(g, g.n(unreal.MaterialExpressionPerInstanceRandom))
    t = g.custom(BRUIT + "return saturate(.55*s.n(WP.xy*.011+WP.z*.017)+.35*s.n(WP.xy*.09+WP.z*.07)+.5*(R-.5)+.05);", dict(WP=WP, R=r), 1, "ton")
    c = g.lerp(g.vp("Clair", (.05, .12, .02)), g.vp("Sombre", (.1, .18, .03)), t) * g.sp("Gain", 1.0)
    ner = g.custom("float a=abs(UV.y-.5)*2; float r=1-smoothstep(.03,.10,a); float s=1-smoothstep(.0,.35,abs(frac(UV.x*7-a*1.3)-.5)*2); return 1+N*(.45*r+.10*s-.12*a);", dict(UV=g.uv(), N=g.sp("Nervure", 0.)), 1, "nervures")
    c = c * ner
    g.sortie("base", c)
    g.sortie("sss", g.vp("Lum", (.45, .62, .08)) * c * g.sp("Travers", 1.1))
    g.sortie("rug", g.sp("Rugosite", .45))
    g.sortie("specular", g.sp("Specular", .35))
    lp = X(g, g.n(unreal.MaterialExpressionLocalPosition, local_origin=unreal.LocalPositionOrigin.INSTANCE))
    remonte = g.custom("float b=300+140*sin(LP.x*.013+LP.y*.009)+90*sin(LP.x*.031-LP.y*.027); return float3(0,0,max(0,b-LP.z)*.88*H);", dict(LP=lp, H=g.sp("Rideau", 0.)), 3, "rideau")      # mousse espagnole : passe au-dessus des têtes
    g.sortie("wpo", g.custom(VENT, dict(WP=WP, T=temps(g), F=g.sp("Vitesse", 1.1), A=g.sp("Balance", 1.6), B=g.sp("Fremir", .5)), 3, "vent") + branches(g, r) + remonte + ecarte(g, mpc_bayou()))
    fini(m)
    R["feuille"] = m
    # photo x teinte, coordonnées en mètres
    m, g = nouveau("M_BTexture")
    uv = g.uv() * g.sp("Zoom", 1.0)
    c = g.tex("TexC", blanc, "color", uv)
    lu = g.dot(c, (.35, .5, .15))
    T = g.vp("Teinte", (1, 1, 1))
    WP = g.poswm()                                              # crasse : coulures verticales, taches, vert au ras de l'eau
    sale = g.custom(BRUIT + "float a=s.n(float2(WP.x+WP.y*.7,WP.z*.06)*.05); float b=s.n(float2(WP.x-WP.y*.6,WP.z)*.011)*.6+s.n(float2(WP.x+WP.y,WP.z*1.1)*.047)*.4; float v=saturate((190-WP.z)/170)*smoothstep(.35,.7,b+.25*a); return float2(saturate(smoothstep(.42,.86,.5*a+.6*b)),v);", dict(WP=WP), 2, "crasse")
    x, kc = g.lerp(c * T, T * g.lerp(.5, 1.45, lu), g.sp("Gris", 0.)), g.sp("Crasse", 0.)
    x = x * g.lerp((1., 1., 1.), (.42, .37, .29), sale.r * kc)
    g.sortie("base", g.lerp(x, (.050, .066, .024), sale.g_ * kc * .75))
    q = g.tex("TexR", masque, "masks", uv)
    g.sortie("rug", g.sat(g.dot(q, g.vp("Canal", (0, 1, 0))) * g.sp("Rugosite", 1.0)))
    g.sortie("normal", g.tex("TexN", norm, "normal", uv))
    g.sortie("metal", 0.0)
    fini(m)
    R["tex"] = m
    # écorce : photo, bande sombre et mousse au pied (laisse de crue)
    m, g = nouveau("M_BEcorce")
    uv, WP = g.uv() * g.sp("Zoom", 1.0), g.poswm()
    c = g.tex("TexC", blanc, "color", uv)
    b = g.custom(BRUIT + "return s.n(WP.xy*.013+WP.z*.004)*.6+s.n(WP.xz*.05+WP.y*.03)*.4;", dict(WP=WP), 1, "taches")
    crue = g.sat((95.0 + b * 50.0 - WP.z) / 28.0) * g.sp("Crue", 1.0)
    mou = g.ss(.42, .75, b) * g.sat((420.0 - WP.z) / 380.0)
    x = c * g.vp("Teinte", (1, 1, 1)) * 1.9
    x = g.lerp(x, x * (.38, .36, .33), crue)
    x = g.lerp(x, (.045, .075, .018), mou * .75)
    lich = g.custom(BRUIT + "return smoothstep(.66,.82,s.n(U*float2(3.1,1.1)))*smoothstep(.40,.75,s.n(U*23))*(.4+.6*s.n(U*61));", dict(U=g.uv()), 1, "lichen")
    g.sortie("base", g.lerp(x, (.21, .235, .17), lich * (1.0 - crue) * .5))
    q = g.tex("TexR", masque, "masks", uv)
    g.sortie("rug", g.sat(q.g_ * (1.0 - crue * .45)))
    g.sortie("normal", g.custom("return normalize(float3(N.xy*2.2,N.z));", dict(N=g.tex("TexN", norm, "normal", uv)), 3, "écorce en relief"))
    g.sortie("wpo", branches(g, X(g, g.n(unreal.MaterialExpressionPerInstanceRandom))) + ecarte(g, mpc_bayou()))
    fini(m)
    R["ecorce"] = m
    # couleur de sommet (racine carrée dans le fichier), battement d'ailes et ondulation des bêtes
    for nom, anim in (("M_BCouleur", 0), ("M_BAiles", 1), ("M_BOndule", 2)):
        m, g = nouveau(nom, two_sided=anim == 1)
        c = g.colsommet()
        g.sortie("base", c * c * g.sp("Gain", 1.0))
        g.sortie("rug", g.sp("Rugosite", .7))
        g.sortie("specular", .35)
        if anim:
            WP = g.poswm()
            t = X(g, g.n(unreal.MaterialExpressionTransformPosition, transform_source_type=P.TRANSFORMPOSSOURCE_WORLD, transform_type=P.TRANSFORMPOSSOURCE_INSTANCE))
            g.lie(WP, t.e, "")
            r = X(g, g.n(unreal.MaterialExpressionPerInstanceRandom))
            if anim == 1:
                d = g.custom("float y=abs(L.y); float k=T*F*(.9+.2*R)*6.2832+R*40; float pl=lerp(1,smoothstep(-.35,.25,sin(T*.45+R*30)),PL); return float3(L.x, L.y*(1-.18*pl*abs(sin(k-y*D))), L.z+y*A*pl*sin(k-y*D));",
                             dict(L=t, T=temps(g), R=r, F=g.sp("Battements", 2.2), A=g.sp("Amplitude", .45), D=g.sp("Retard", .012), PL=g.sp("Plane", 0.6)), 3, "ailes")
            else:
                d = g.custom("float q=saturate((X0-L.x)/LG); return float3(L.x, L.y+q*q*A*sin(T*F-L.x*K+R*30), L.z);",
                             dict(L=t, T=temps(g), R=r, X0=g.sp("Depart", 0.), LG=g.sp("Longueur", 150.), A=g.sp("Amplitude", 14.), F=g.sp("Vitesse", 2.6), K=g.sp("Onde", .022)), 3, "ondule")
            n = X(g, g.n(unreal.MaterialExpressionTransformPosition, transform_source_type=P.TRANSFORMPOSSOURCE_INSTANCE, transform_type=P.TRANSFORMPOSSOURCE_WORLD))
            g.lie(d, n.e, "")
            g.sortie("wpo", n - WP)
        fini(m)
        R[("col", "v", "e")[anim]] = m
    # ailes de l'envol (M30) : bras et main en deux segments, la main en retard ; amplitude donnée par oiseau, cadence fixe pour garder de vrais vecteurs de mouvement
    m, g = nouveau("M_BEnvol", two_sided=True)
    c = g.colsommet()
    g.sortie("base", c * c * g.sp("Gain", 1.0))
    g.sortie("rug", g.sp("Rugosite", .7))
    g.sortie("specular", .35)
    g.sortie("emis", c * c * g.sp("Lueur", .16) * (1.0 - g.mpc(MPC_V, "Nuit")))          # les plumes laissent passer le jour : sans cela les aigrettes passent en noir sur le ciel
    WP = g.poswm()
    t = X(g, g.n(unreal.MaterialExpressionTransformPosition, transform_source_type=P.TRANSFORMPOSSOURCE_WORLD, transform_type=P.TRANSFORMPOSSOURCE_INSTANCE))
    g.lie(WP, t.e, "")
    r = X(g, g.n(unreal.MaterialExpressionPerInstanceRandom))
    a = X(g, g.n(unreal.MaterialExpressionPerInstanceCustomData, data_index=0, const_default_value=.5))
    d = g.custom("""float s=L.y<0?-1:1; float y=abs(L.y)-EP; float k=T*F*(.92+.16*R)*6.2832+R*40; float bat=sin(k);
if(y<=0) return L+float3(0,0,-2.2*A*bat);
float mo=max(cos(k),0);
float a1=.10+A*(.62*bat+.14); float a2=.04+A*(.80*sin(k-1.05)-.05-.55*mo);
float pl=1-.22*A*mo; float b=min(y,PO)*pl, m=max(y-PO,0)*pl;
float2 dir1=float2(cos(a1),sin(a1)), dir2=float2(cos(a1*.55+a2),sin(a1*.55+a2));
float2 q=dir1*b+dir2*m; float tors=A*.35*cos(k)*saturate(y/60);
return float3(L.x+m*.10*A*mo, s*(EP+q.x), L.z+q.y-2.2*A*bat+(L.x-8)*tors);""",
                 dict(L=t, T=temps(g), R=r, A=a, F=g.sp("Battements", 2.3), EP=g.sp("Epaule", 4.), PO=g.sp("Poignet", 34.)), 3, "envol")
    n = X(g, g.n(unreal.MaterialExpressionTransformPosition, transform_source_type=P.TRANSFORMPOSSOURCE_INSTANCE, transform_type=P.TRANSFORMPOSSOURCE_WORLD))
    g.lie(d, n.e, "")
    g.sortie("wpo", n - WP)
    fini(m)
    R["envol"] = m
    # uni et lumineux (les flammes s'éteignent le jour)
    m, g = nouveau("M_BUni")
    c = g.vp("Couleur", (.5, .5, .5))
    g.sortie("base", c), g.sortie("rug", g.sp("Rugosite", .6)), g.sortie("metal", g.sp("Metal", 0.))
    g.sortie("emis", c * g.sp("Eclat", 0.) * g.lerp(g.sp("Jour", .12), 1.0, g.mpc(MPC_V, "Nuit")))
    fini(m)
    R["uni"] = m
    m, g = nouveau("M_BVerre", blend_mode=BM.BLEND_TRANSLUCENT, two_sided=True, translucency_lighting_mode=unreal.TranslucencyLightingMode.TLM_SURFACE)
    g.sortie("base", g.vp("Couleur", (.05, .05, .045))), g.sortie("rug", .08), g.sortie("opacite", g.sp("Opacite", .22))
    fini(m)
    R["verre"] = m
    # bouffées de fumée : sphères aux bords fondus
    m, g = nouveau("M_BFumee", blend_mode=BM.BLEND_TRANSLUCENT)
    g.sortie("base", (.42, .43, .45)), g.sortie("rug", 1.)
    V = X(g, g.n(unreal.MaterialExpressionCameraVectorWS))
    N = X(g, g.n(unreal.MaterialExpressionPixelNormalWS))
    a = X(g, g.n(unreal.MaterialExpressionPerInstanceCustomData, data_index=0, const_default_value=.2))
    g.sortie("opacite", g.custom(BRUIT + "float d=saturate(dot(N,V)); return A*pow(d,2.5)*saturate(.25+1.5*s.n(WP.xy*.035+WP.z*.051-T*.4));", dict(N=N, V=V, A=a, WP=g.poswm(), T=temps(g)), 1, "bouffée"))
    fini(m)
    R["sol"], R["eau"] = sol(), eau()
    if ECHECS:
        log("échecs du graphe :", ECHECS[-12:])
    return R


def importe(f, nom, genre):
    import materiaux_ue as MU
    f = Path(f)
    TC = unreal.TextureCompressionSettings
    gl = genre == "N" and "dx" not in f.name
    ville = f"/Game/Ville/Textures/T_{f.parent.name}_{genre}"
    if f.parent.parent.name == "textures" and f.parent.parent.parent.name == "assets" and EAL.does_asset_exist(ville):
        return ville                                                   # déjà en mémoire pour la ville
    r = dict(C=dict(srgb=True, compression_settings=TC.TC_DEFAULT), N=dict(srgb=False, compression_settings=TC.TC_NORMALMAP, flip_green_channel=gl), R=dict(srgb=False, compression_settings=TC.TC_MASKS))[genre]
    return MU.importe(f, TEX, "T_" + nom + "_" + genre, **r)


def sol():
    """Terre du bayou : feuilles mortes au sec, boue feuillue à la rive, vase sous l'eau ; projetée d'en haut."""
    B = RACINE / "assets" / "bayou" / "textures"
    t = {k + q: importe(B / d / f, d, q) for k, d in (("F", "forest_leaves_03"), ("V", "brown_mud_leaves_01"), ("M", "mud_forest")) for q, f in (("C", "diff.jpg"), ("N", "nor_dx.jpg"), ("R", "arm.jpg"))}
    m, g = nouveau("M_BSol")
    WP = g.poswm()
    uv = g.app(WP.x, WP.y * -1.0)
    b = g.custom(BRUIT + "return s.n(WP.xy*.0017)*.55+s.n(WP.xy*.0091)*.3+s.n(WP.xy*.047)*.15;", dict(WP=WP), 1, "grandes taches")
    k = g.ss(10., 42., WP.z + (b - .5) * 45.)
    lit = lambda q, s: g.lerp(g.tex("V" + q, t["V" + q], s, uv / 230.), g.tex("F" + q, t["F" + q], s, uv / 260.), k)
    c = lit("C", "color") * g.lerp(.62, 1.15, b)
    c = g.lerp(c, c * (.55, .85, .35) + (.004, .010, .001), g.ss(.52, .72, b) * k * .7)                                  # mousses et jeunes herbes
    # boue nue et flaques sur les terres basses, mousse en plaques sur les levées
    a = g.custom(BRUIT + "return s.n(WP.xy*.0041+31)*.62+s.n(WP.xy*.017+5)*.28+s.n(WP.xy*.085+11)*.10;", dict(WP=WP), 1, "humidité")
    bas = 1.0 - g.ss(45., 85., WP.z)
    boue = g.ss(.47, .55, a) * bas
    flaque = g.ss(.585, .615, a) * bas * g.ss(2., 7., WP.z)
    vase = lambda q, s: g.tex("M" + q, t["M" + q], s, uv / 320.)
    c = g.lerp(c, vase("C", "color") * .55, boue)
    mousse = g.custom(BRUIT + "return smoothstep(.56,.70,s.n(WP.xy*.0063+71)*.7+s.n(WP.xy*.031+3)*.3);", dict(WP=WP), 1, "mousse") * k * (1.0 - boue)
    c = g.lerp(c, c * (.45, 1.05, .25) + (.002, .007, .001), mousse * .8)
    eau = g.sat((9.0 - WP.z) / 14.0)
    g.sortie("base", g.lerp(c * g.lerp(1.0, .42, eau), g.lerp(c, c * (.30, .27, .22), .85), flaque))
    g.sortie("rug", g.lerp(g.lerp(g.lerp(lit("R", "masks").g_, .34, boue), .30, eau), .025, flaque))
    n = g.lerp(lit("N", "normal"), vase("N", "normal"), boue)
    g.sortie("normal", g.custom("return normalize(lerp(float3(N.xy*1.35,N.z), float3(0,0,1), F));", dict(N=n, F=flaque), 3, "relief"))
    fini(m)
    return m


EAU_N = BRUIT + """float2 p=WP.xy; float dist=length(CP-WP); float a=saturate(1-dist/9000.);
float2 n=(s.g(p*.006+float2(T*.05,T*.03))-0)*.010+(s.g(p*.021+float2(-T*.09,T*.12)))*.012*a+(s.g(p*.08+float2(T*.2,-T*.16)))*.006*a*a;
n*=lerp(.35,1.4,s.n(p*.0009+T*.01))*ON;
// sillage de la barque : V de Kelvin et remous de l'hélice
float2 q=p-BA.xy; float2 dv=float2(cos(BA.z),sin(BA.z)); float2 cv=float2(-dv.y,dv.x); float x=-dot(q,dv)+190; float y=dot(q,cv); float v=saturate(BA.w/420.);
if(x>0&&x<3200&&v>.02){ float w=x*.34; float e=exp(-pow((abs(y)-w)/(26+x*.035),2)); float am=v*exp(-x/1100.);
 float ph=(x*.8+abs(y))*.055-T*5; n+=(dv*-.5+cv*sign(y)*.86)*cos(ph)*e*am*.22;
 float r=exp(-pow(y/(38+x*.05),2)); n+=s.g(p*.05+T*.8)*r*am*.10; }
if(x>-420&&x<0){ float r=length(q); n+=(q/max(r,1))*cos(r*.06-T*3)*.03*exp(-r/260.)*(.25+v); }
// ronds dans l'eau autour de Camille et gouttes de pluie
float2 j=p-J.xy; float r2=length(j); if(J.z>.01&&r2<420) n+=(j/max(r2,1))*cos(r2*.11-T*7)*.09*J.z*exp(-r2/130.);
if(PL>.01){ float2 c=floor(p/26.); float2 o=frac(p/26.)-.5; float h=s.h(c); float f=frac(T*1.4+h); float d=length(o)-f*.5; n+=normalize(o+1e-4)*sin(d*40)*exp(-abs(d)*22)*(1-f)*.35*PL*a; }
return normalize(float3(-n,1));"""
EAU_C = BRUIT + """float2 p=WP.xy; float P=C.r*255.; float dist=length(CP-WP);
float3 fond=float3(.034,.024,.012)*(.6+.8*s.n(p*.03)); float3 c=lerp(fond,float3(.0050,.0036,.0017),1-exp(-P/13.));
float l=C.g+(s.n(p*.008)*.6+s.n(p*.05)*.4-.5)*.9*saturate(C.g*4); l=smoothstep(.40,.52,l);
float2 q=p-BA.xy; float2 dv=float2(cos(BA.z),sin(BA.z)); float x=-dot(q,dv)+230; float y=dot(q,float2(-dv.y,dv.x)); float ou=(x>0)?exp(-pow(y/(85+x*.02),4))*saturate(1-x/2600.):0; l*=1-ou;
float gr=s.n(p*1.1)*.5+s.n(p*.45)*.5; float cell=lerp(smoothstep(.30,.42,gr),1,saturate(dist/1800.-.2)); l*=cell;
// lentilles : grains serrés, vert mat, plaques plus sombres ou jaunies, trouées d'eau noire de près
float3 v=lerp(float3(.028,.058,.008),float3(.085,.125,.022),s.n(p*.02)*.6+s.n(p*.9)*.4); v=lerp(v,float3(.11,.105,.022),smoothstep(.62,.80,s.n(p*.006+3))*.55);
float grain=s.n(p*.55)*.6+s.n(p*1.7)*.4; v*=lerp(.45+1.05*grain,1,saturate(dist/2500.));
// de près : des folioles rondes, une à une (le bruit seul dessine des carreaux et des trous carrés)
float pres=1-saturate((dist-350.)/650.);
if(pres>0){ float2 r2=float2(p.x*.8-p.y*.6,p.x*.6+p.y*.8)/.85; float2 ic=floor(r2), fc=frac(r2); float dm=9, id=0; float2 cm=ic;
  [unroll] for(int j=-1;j<=1;j++) [unroll] for(int i=-1;i<=1;i++){ float2 cc=ic+float2(i,j); float d2=length(float2(i,j)+.15+.7*float2(s.h(cc),s.h(cc+17.3))-fc); if(d2<dm){dm=d2; cm=cc; id=s.h(cc+5.1);} }
  float2 pc=cm*.85; pc=float2(pc.x*.8+pc.y*.6,-pc.x*.6+pc.y*.8);
  float tap=C.g+(s.n(pc*.008)*.6+s.n(pc*.05)*.4-.5)*.9*saturate(C.g*4); tap=smoothstep(.40,.52,tap)*(1-ou);
  float plein=smoothstep(.20,.34,s.n(pc*.11+7)*.55+s.n(pc*.29+31)*.45)*step(id*.9+.05,tap);
  float fol=smoothstep(.74,.60,dm); float lp=plein*lerp(.55,1,fol)*step(dm,.92);
  float3 vp=v/(.45+1.05*grain)*(.65+.75*id)*lerp(.38,1.0+.25*(1-dm),fol);
  l=lerp(l,lp,pres); v=lerp(v,vp,pres); }
// écume et débris : bords rongés par deux bruits fins (sans eux, à ras d'eau, des polygones plats)
float f=smoothstep(.76,.90,s.n(p*.16)*s.n(p*.031+7)*1.45)*(1-saturate(dist/3500.));
f*=smoothstep(.42,.72,s.n(p*.9+19)*.55+s.n(p*2.7+5)*.45)*.8; c=lerp(c,float3(.062,.040,.016)*(.6+.8*s.n(p*1.3)),saturate(f*1.4)*(1-l));
float ec=ou*saturate(BA.w/300.)*exp(-max(x,0)/420.)*smoothstep(.55,.8,s.n(p*.07+T*.6)); c=lerp(c,float3(.20,.17,.12),ec*.55*(1-l));
return float4(lerp(c,v,l),saturate(l+f*.8+ec*.5));"""


def eau():
    """Eau noire du bayou, opaque : reflets Lumen, fond qui paraît près des rives, lentilles que la barque écarte, sillage, pluie. (Single Layer Water ne s'écrit pas en Python, voir UNREAL.md.)"""
    import materiaux_ue as MU
    carte = MU.importe(UE / "carte.png", TEX, "T_Bayou_Carte", True, srgb=False, compression_settings=unreal.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP, address_x=unreal.TextureAddress.TA_CLAMP, address_y=unreal.TextureAddress.TA_CLAMP)
    c = mpc_bayou()
    m, g = nouveau("M_BEau", tangent_space_normal=False)
    WP, T = g.poswm(), temps(g)
    CP = X(g, g.n(unreal.MaterialExpressionCameraPositionWS))
    e = g.n("TextureSampleParameter2D", parameter_name="Carte", texture=unreal.load_asset(carte), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    g.lie((WP.rg - X(g, g.n("CollectionParameter", collection=c, parameter_name="Origine")).rg) / (100000., -80000.), e, "UVs")
    BA, J = X(g, g.n("CollectionParameter", collection=c, parameter_name="Barque")), X(g, g.n("CollectionParameter", collection=c, parameter_name="Joueur"))
    pl = g.mpc("/Game/Meteo/MPC_Meteo", "Pluie") if EAL.does_asset_exist("/Game/Meteo/MPC_Meteo") else g.k_(0.)
    k = g.custom(EAU_C, dict(WP=WP, CP=CP, T=T, C=X(g, e, "RGB"), BA=BA), 4, "eau noire")
    g.sortie("base", k.rgb)
    g.sortie("rug", g.lerp(g.sp("Rugosite", .035), .55, k.a))
    g.sortie("specular", g.lerp(.25, .3, k.a))
    N = g.custom(EAU_N, dict(WP=WP, CP=CP, T=T, BA=BA, J=J, PL=pl, ON=g.sp("Ondes", 1.0)), 3, "rides")
    g.sortie("normal", g.norm(g.lerp(N, (0, 0, 1), k.a * .6)))
    fini(m)
    if ENV.get("VC_EAU_OPAQUE") != "1":
        return eau_slw(carte, c, pl)
    return m


def eau_slw(carte, c, pl):
    """La même en Single Layer Water : réfraction et extinction par les tanins (le brun-rouge des eaux de cyprière), lentilles et écume en surface opaque."""
    m, g = nouveau("M_BEauSLW", tangent_space_normal=False)
    WP, T = g.poswm(), temps(g)
    CP = X(g, g.n(unreal.MaterialExpressionCameraPositionWS))
    e = g.n("TextureSampleParameter2D", parameter_name="Carte", texture=unreal.load_asset(carte), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    g.lie((WP.rg - X(g, g.n("CollectionParameter", collection=c, parameter_name="Origine")).rg) / (100000., -80000.), e, "UVs")
    BA, J = X(g, g.n("CollectionParameter", collection=c, parameter_name="Barque")), X(g, g.n("CollectionParameter", collection=c, parameter_name="Joueur"))
    pl = g.mpc("/Game/Meteo/MPC_Meteo", "Pluie") if EAL.does_asset_exist("/Game/Meteo/MPC_Meteo") else g.k_(0.)
    k = g.custom(EAU_C, dict(WP=WP, CP=CP, T=T, C=X(g, e, "RGB"), BA=BA), 4, "eau noire")
    g.sortie("base", k.rgb), g.sortie("metal", 0.), g.sortie("specular", .25), g.sortie("opacite", k.a)
    g.sortie("rug", g.lerp(g.sp("Rugosite", .03), .55, k.a))
    N = g.custom(EAU_N, dict(WP=WP, CP=CP, T=T, BA=BA, J=J, PL=pl, ON=g.sp("Ondes", 1.0)), 3, "rides")
    g.sortie("normal", g.norm(g.lerp(N, (0, 0, 1), k.a * .6)))
    entrees = ((g.vp("Diffusion", (.00075, .00072, .00030)), "Scattering Coefficients"), (g.vp("Absorption", (.034, .043, .080)), "Absorption Coefficients"), (g.sp("PhaseG", .3), "Phase G"))
    so = g.n(unreal.MaterialExpressionSingleLayerWaterMaterialOutput)      # après ses entrées : sans elles, toute recompilation échoue
    for x, q in entrees:
        noms = [q, q.replace(" ", "")]
        if not any(MEL.connect_material_expressions(x.e, x.o, so, z) for z in noms):
            log("entrée d'eau refusée :", q, [str(z) for z in MEL.get_material_expression_input_names(so)] if hasattr(MEL, "get_material_expression_input_names") else "")
    m.set_editor_property("shading_model", SMO.MSM_SINGLE_LAYER_WATER)
    fini(m)
    log("eau SLW :", so.get_editor_property("scattering_coefficients") if hasattr(so, "scattering_coefficients") else "", MEL.get_statistics(m))
    return m


def reeau():
    """Seulement l'eau : maîtres et instance MI_eau."""
    m = eau()
    mi = unreal.load_asset(f"{MAT}/MI_eau")
    MEL.set_material_instance_parent(mi, m)
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi)


def materiaux():
    R = maitres()
    log("maîtres écrits")
    L = matieres()
    for k, v in TEINTES.items():                              # couleurs reprises en jeu : celles de la maquette sont trop vives sous la lumière d'Unreal
        if k in L:
            L[k].update(v)
    for k, v in L.items():
        if v["genre"] == "tex" and k.startswith(("m_bois", "m_enduit", "m_barque", "m_volet", "m_brique")):
            v["crasse"] = .85
    L["verre_lampe"] = dict(genre="uni", c=(1., .62, .30), rug=.15, metal=0., emis=36.)
    if ENV.get("VC_BAYOU_MAT"):                              # ceux-là seulement (liste de noms)
        L = {k: v for k, v in L.items() if k in ENV["VC_BAYOU_MAT"].split(",")}
    for n, d in L.items():
        ch = f"{MAT}/MI_{n}"
        mi = unreal.load_asset(ch) if EAL.does_asset_exist(ch) else AT.create_asset(f"MI_{n}", MAT, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        anim = d.get("anim") if d["genre"] == "col" else None
        MEL.set_material_instance_parent(mi, R[anim or d["genre"]])
        S = lambda k, v: MEL.set_material_instance_scalar_parameter_value(mi, k, float(v))
        V = lambda k, v: MEL.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*[float(q) for q in v[:3]], 1.))
        ge = d["genre"]
        if n.startswith(("ecorce_", "f_cypres", "f_chene", "f_cirier", "f_sousbois", "f_erable", "f_mousse")):
            S("Arbre", 1.)
        if ge == "feuille":
            V("Clair", d["clair"]), V("Sombre", d["sombre"]), V("Lum", d["lum"]), S("Rugosite", d["rug"])
            if n in ("f_mousse", "m_rideau"):
                S("Rideau", 1.), S("Balance", 4.5), S("Vitesse", .8), S("Fremir", .15), S("Travers", .9)
            elif n in ("f_sousbois", "f_cirier", "f_erable", "f_chene"):
                S("Nervure", 1.)
            elif n.startswith(("f_lierre", "f_fleur")):
                S("Balance", 0.), S("Fremir", .12), S("Travers", .5)
            elif n.startswith("f_cypres"):
                S("Travers", 1.9)
            elif n.startswith("f_morte"):
                S("Balance", 0.), S("Fremir", 0.), S("Travers", .25), S("Nervure", 1.), S("Specular", .2)
            elif n in ("f_nenuphar", "f_petale", "f_jacinthe"):
                S("Balance", .3), S("Fremir", .1), S("Travers", .7)
        elif ge in ("tex", "ecorce"):
            im = d["im"]
            rr = im.get("A") or im.get("R")
            nom = lambda f: Path(f).parent.name if Path(f).parent.name != "textures" else Path(f).parent.parent.name
            for q, f in (("C", im.get("C")), ("N", im.get("N")), ("R", rr)):
                if f and Path(f).exists():
                    a = importe(f, nom(f), q)
                    a and MEL.set_material_instance_texture_parameter_value(mi, "Tex" + q, unreal.load_asset(a))
            V("Teinte", d.get("teinte", (1, 1, 1))), S("Zoom", d.get("zoom", 1.))
            if ge == "tex":
                S("Crasse", d.get("crasse", 0)), S("Gris", d["gris"]), S("Rugosite", d["rug"] if d["rug"] > 0 else 1.), V("Canal", (0, 1, 0) if im.get("A") else (1, 0, 0))
            else:
                S("Crue", d["crue"])
        elif ge == "col":
            S("Rugosite", d["rug"])
        elif ge == "uni":
            V("Couleur", d["c"]), S("Rugosite", d["rug"]), S("Metal", d.get("metal", 0)), S("Eclat", d.get("emis", 0) * .25)
        elif ge == "verre":
            V("Couleur", d.get("c", (.6, .62, .55))), S("Opacite", .55 if n == "d_gaze" else .22)
        MEL.update_material_instance(mi)
        EAL.save_loaded_asset(mi)
    log(len(L), "instances de matériaux")
    # réglages des ailes et de la nage selon la bête
    for nom, par, q in (("V_aigrette", "envol", dict(Battements=2.3)), ("V_oiseau", "v", dict(Battements=1.9, Amplitude=.42, Retard=.012, Plane=.7)), ("V_petit", "v", dict(Battements=9., Amplitude=.7, Retard=.02, Plane=.2)), ("V_papillon", "v", dict(Battements=5., Amplitude=1.1, Retard=0., Plane=.35)),
                        ("V_libellule", "v", dict(Battements=24., Amplitude=.35, Retard=0., Plane=0.)), ("E_alligator", "e", dict(Longueur=190, Amplitude=20, Vitesse=2.4, Onde=.02)), ("E_petit", "e", dict(Longueur=40, Amplitude=5, Vitesse=6, Onde=.12))):
        ch = f"{MAT}/MI_{nom}"
        mi = unreal.load_asset(ch) if EAL.does_asset_exist(ch) else AT.create_asset(f"MI_{nom}", MAT, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, R[par])
        [MEL.set_material_instance_scalar_parameter_value(mi, k, float(v)) for k, v in q.items()]
        MEL.update_material_instance(mi)
        EAL.save_loaded_asset(mi)


# ------------------------------------------------------------------ maillages
MOUVANTES = {"aigrette_envol": "V_aigrette", "aigrette_vol": "V_oiseau", "hirondelle": "V_petit", "chauve_souris": "V_petit", "monarque": "V_papillon", "papillon_tigre": "V_papillon", "lune": "V_papillon", "libellule": "V_libellule", "alligator": "E_alligator", "loutre": "E_petit", "poisson": "E_petit", "couleuvre": "E_petit"}
COLLISION = ("sol_", "village_bati", "village_decor", "pont", "passerelle", "chapelle", "sucrerie", "epave", "cabane", "tombes")
REPLI = {"sol_": .3, "sol_loin": .1, "village_bati": .7, "village_decor": .2, "passerelle": 1., "chapelle": 1., "sucrerie": 1., "epave": 1., "cabane": 1., "pont": 1., "tombes": .5}
SANS_COLLISION = ("velours", "toile", "flamme", "feu", "leaves", "perle", "chandelier", "plume", "braise")
TAPIS = ("cypres", "chene", "fe1", "palmetto", "roseaux", "iris", "gazon", "nenuphar", "jacinthes", "fougere", "buisson")


def maillages():
    src = (RACINE / "unreal" / "scripts" / "importer.py").read_text(encoding="utf-8")      # importer.py s'exécute à l'import : on n'en prend que les options FBX
    esp = {"unreal": unreal}
    exec(src[src.index("def options_fbx"):src.index("def norm(")], esp)
    seuls = [q for q in ENV.get("VC_BAYOU_MAILLES", "").split(",") if q]
    sans = ENV.get("VC_BAYOU_SANS")                       # préfixe à laisser pour plus tard (chene : 3 min chacun)
    fs = [f for f in sorted((UE / "fbx").glob("*.fbx"), key=lambda f: f.stat().st_size) if (f.stem in seuls if seuls else not EAL.does_asset_exist(f"{SM}/SM_{f.stem}"))]
    fs = [f for f in fs if not (sans and f.stem.startswith(sans))]
    log(len(fs), "maillages à importer")
    for i in range(0, len(fs), 12):
        L = []
        for f in fs[i:i + 12]:
            if EAL.does_asset_exist(f"{SM}/SM_{f.stem}"):
                esp["import_fbx_propre"](f"{SM}/SM_{f.stem}")     # réimport en place : sans cela les couleurs de sommet se perdent
            t = unreal.AssetImportTask()
            for k, v in dict(filename=str(f), destination_path=SM, destination_name="SM_" + f.stem, automated=True, save=False, replace_existing=True, replace_existing_settings=True, factory=unreal.FbxFactory(), options=esp["options_fbx"]()).items():
                setattr(t, k, v)
            L.append(t)
        AT.import_asset_tasks(L)
        for f in fs[i:i + 12]:
            regle_maillage(f.stem)
        unreal.SystemLibrary.collect_garbage()
        log("importés :", min(i + 12, len(fs)), "/", len(fs))


def regle_maillage(n):
    m = unreal.load_asset(f"{SM}/SM_{n}")
    if not isinstance(m, unreal.StaticMesh):
        log("maillage absent :", n)
        return
    muet = unreal.PropertyAccessChangeNotifyMode.NEVER       # sinon chaque réglage relance le calcul Nanite (2 min 30 pour un chêne)
    sm = m.get_editor_property("static_materials")
    neufs = []
    for i, s in enumerate(sm):
        k = str(s.get_editor_property("imported_material_slot_name") or s.get_editor_property("material_slot_name"))
        k = k[3:] if k.startswith("UE_") else k
        if n in MOUVANTES and k.startswith(("v_", "e_")) and "aile" not in k:
            k = MOUVANTES[n]
        if "__verre" not in n and k == "m_verre":
            k = "verre_lampe"                                    # translucide : priverait tout le maillage de Nanite
        a = unreal.load_asset(f"{MAT}/MI_{k}")
        if a:
            s.set_editor_property("material_interface", a)
        else:
            log("matière absente :", n, k)
        neufs.append(s)
    m.set_editor_property("static_materials", neufs, muet)
    ns = m.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", not n.endswith("__verre") and n not in ("eau", "nappe_carte"))   # translucides
    if n.startswith(TAPIS + ("gd_chene",)):
        try:
            ns.set_editor_property("shape_preservation", unreal.NaniteShapePreservation.VOXELIZE if n.startswith(("cypres", "chene", "gd_chene", "fe1", "palmetto", "fougere", "roseaux")) else unreal.NaniteShapePreservation.PRESERVE_AREA)
        except Exception:
            try:
                ns.set_editor_property("preserve_area", True)
            except Exception as e:
                log("aire non gardée", str(e)[:60])
    r = next((v for k, v in sorted(REPLI.items(), key=lambda q: -len(q[0])) if n.startswith(k)), None)
    ns.set_editor_property("fallback_target", unreal.NaniteFallbackTarget.PERCENT_TRIANGLES)
    if r is None:
        t = m.get_num_triangles(0)
        r = min(1., (1500 if n.startswith(("cypres", "chene", "gd_chene")) else 500) / max(1, t))
    ns.set_editor_property("fallback_percent_triangles", r)
    b = m.get_editor_property("body_setup")
    if b:
        b.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE if n.startswith(COLLISION) and "__verre" not in n else unreal.CollisionTraceFlag.CTF_USE_DEFAULT, muet)
    m.set_editor_property("nanite_settings", ns)              # un seul calcul, ici
    if n.startswith("village_decor") and "__verre" not in n:  # meubles solides ; rideaux, toiles, flammes, feuillage et lustres restent traversables
        ssm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
        for i, s in enumerate(neufs):
            k = str(s.get_editor_property("imported_material_slot_name") or s.get_editor_property("material_slot_name"))
            ssm.enable_section_collision(m, not any(q in k for q in SANS_COLLISION), 0, i)
    EAL.save_loaded_asset(m)


# ------------------------------------------------------------------ niveau
def niveau():
    import ciel
    les, eas = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem), unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    ch = f"{JEU}/L_Bayou"
    if EAL.does_asset_exist(ch):
        les.load_level(ch)
        for a in eas.get_all_level_actors():
            if not isinstance(a, (unreal.WorldSettings, unreal.Brush)):
                a.destroy_actor()
    else:
        les.new_level(ch, False)
    ciel.applique_jour({"square": dict(soleil_elevation_deg=35, soleil_azimut_deg=60)})
    for a in eas.get_all_level_actors():
        if isinstance(a, unreal.VolumetricCloud):
            c = a.get_component_by_class(unreal.VolumetricCloudComponent)
            ciel.regle(c, layer_bottom_altitude=2.2, layer_height=4.0)
        if isinstance(a, unreal.ExponentialHeightFog):
            ciel.regle(a.get_component_by_class(unreal.ExponentialHeightFogComponent), fog_density=.02, fog_height_falloff=.12, start_distance=0., volumetric_fog=True, enable_volumetric_fog=True, volumetric_fog_distance=16000., volumetric_fog_scattering_distribution=.55)
    et = ciel.acteur(unreal.StaticMeshActor, "CielEtoile", (50000, -40000, 0))
    c = et.get_component_by_class(unreal.StaticMeshComponent)
    c.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Sphere.Sphere"))
    et.set_actor_scale3d(unreal.Vector(16000., 16000., 16000.))
    c.set_material(0, unreal.load_asset("/Game/Ville/Materiaux/M_CielEtoile"))
    ciel.regle(c, cast_shadow=False, mobility=unreal.ComponentMobility.MOVABLE, affect_dynamic_indirect_lighting=False, visible_in_ray_tracing=False, visible_in_real_time_sky_captures=False, generate_overlap_events=False)
    c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    sauf = ("barque", "gazon", "genou", "litiere", "racine", "champi", "palmetto", "roseaux", "iris", "nenuphar", "jacinthes", "fougere", "polypore", "luciole", "lampe_tempete", "buisson", "celandine", "cypres", "chene", "fe1", "dead_", "tree_", "dry_", "root_")
    n = 0
    for f in sorted((UE / "fbx").glob("*.fbx")):
        if not f.stem.startswith(("sol_", "eau", "village_", "pont", "passerelle", "chapelle", "tombes", "sucrerie", "epave", "cabane")) or f.stem.startswith(sauf):
            continue
        m = unreal.load_asset(f"{SM}/SM_{f.stem}")
        if not m:
            continue
        a = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
        a.set_actor_label(f.stem), a.set_folder_path("Bayou")
        c = a.get_component_by_class(unreal.StaticMeshComponent)
        c.set_static_mesh(m)
        ciel.regle(c, mobility=unreal.ComponentMobility.STATIC)
        if f.stem == "eau":
            c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            ciel.regle(c, cast_shadow=False)
        n += 1
    ps = eas.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(45800, -14400, 400), unreal.Rotator(0, 0, -90))
    ps.set_actor_label("Depart")
    w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    ciel.regle(w.get_world_settings(), kill_z=-3000.)
    les.save_current_level()
    log("niveau enregistré,", n, "maillages")


def sons():
    """Sons de tools/bayou_sons.py ; ceux dont le nom finit par une boucle de fond sont mis en boucle."""
    for f in sorted((RACINE / "assets" / "sons" / "bayou").glob("*.wav")):
        t = unreal.AssetImportTask()
        for k, v in dict(filename=str(f), destination_path="/Game/Sons", destination_name=f.stem, automated=True, save=False, replace_existing=True).items():
            setattr(t, k, v)
        AT.import_asset_tasks([t])
        a = unreal.load_asset(f"/Game/Sons/{f.stem}")
        a.set_editor_property("looping", f.stem.startswith(("bayou_grenouilles", "bayou_insectes", "bayou_feuillage", "bayou_aube", "bayou_eau", "bayou_clapotis", "bayou_moteur", "bayou_lamento")))
        EAL.save_loaded_asset(a)
    log("sons importés")


if __name__ == "__main__":
    for q in ENV.get("VC_BAYOU", "donnees,sons,materiaux,maillages,niveau").split(","):
        globals()[q]()
        log("étape finie :", q)
