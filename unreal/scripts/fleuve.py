"""Route du fleuve : matériaux, maillages et niveau /Game/Fleuve/L_RouteFleuve, d'après out/fleuve/ue (tools/fleuve_export.py).

    UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=unreal/scripts/fleuve.py -AllowCommandletRendering
    VC_FLEUVE=materiaux,maillages,niveau (défaut : tout) ; VC_FLEUVE_MAILLES=nom,nom : réimporter ceux-là ; VC_FLEUVE_MAX=n : n maillages au plus ; VC_FORCER_MAT=1 (ou M_FSol,...) : refaire les maîtres (ou ceux-là).

Incrémental : un maillage n'est réimporté que si son FBX a changé (out/fleuve/ue/importes.json), un maître que s'il manque.
Ne touche à rien hors de /Game/Fleuve : les maîtres et les matières du bayou sont lus, jamais refaits.
Le décor, la vie et les collisions ne sont pas dans le niveau : le plugin VCFleuve les pose d'après Data/fleuve/fleuve.json.
Les matières lisent la position « dans le plan du quartier » (repere_zone.py, collection MPC_Fleuve) : le quartier peut être déplacé et tourné.
« matiere_sol » de fleuve.json (facultatif) : crete_z, crete_fondu (crête de digue blanchie, m) eau_z (niveau de l'eau, m, lu par VCFleuve) et courant (+1 : vers +x du plan ; -1 : vers -x)."""
import json
import os
import sys
import time
from pathlib import Path

import unreal

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
from graphe_mat import ECHECS, Graphe, X  # noqa: E402
from repere_zone import Repere  # noqa: E402

UE = RACINE / "out" / "fleuve" / "ue"
DATA = RACINE / "unreal" / "VieuxCarre" / "Data" / "fleuve"
JEU, MAT, TEX, SM = "/Game/Fleuve", "/Game/Fleuve/Materiaux", "/Game/Fleuve/Textures", "/Game/Fleuve/Maillages"
BAYOU = "/Game/Bayou/Materiaux"
EAL, MEL, AT = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.AssetToolsHelpers.get_asset_tools()
SMO = unreal.MaterialShadingModel
ENV = os.environ
FORCER = ENV.get("VC_FORCER_MAT") == "1"
PLUIE = "/Game/Meteo/MPC_Meteo"
MPC = f"{MAT}/MPC_Fleuve"                                   # place du quartier (identité sur sa carte ; VCFleuve l'écrit dans la grande carte)
SOL = dict(crete_z=3.3, crete_fondu=.9, courant=1.)         # valeurs de « matiere_sol » quand fleuve.json n'en dit rien
T0 = time.time()


def log(*a):
    unreal.log_warning("[fleuve] " + " ".join(map(str, a)) + f" ({time.time() - T0:.0f} s)")


# ------------------------------------------------------------------ maîtres
BRUIT = """struct S{ float h(float2 p){p=frac(p*float2(.1031,.1030)); p+=dot(p,p.yx+33.33); return frac((p.x+p.y)*p.y);}
float n(float2 p){float2 i=floor(p),f=frac(p); f=f*f*(3-2*f); return lerp(lerp(h(i),h(i+float2(1,0)),f.x),lerp(h(i+float2(0,1)),h(i+1),f.x),f.y);}
float2 g(float2 p){float e=.08; float a=n(p); return float2(n(p+float2(e,0))-a,n(p+float2(0,e))-a)/e;}}; S s;
"""


def nouveau(nom, **props):
    ch = f"{MAT}/{nom}"
    m = unreal.load_asset(ch) if EAL.does_asset_exist(ch) else AT.create_asset(nom, MAT, unreal.Material, unreal.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    for k, v in props.items():
        m.set_editor_property(k, v)
    return m, Graphe(m)


def fini(m):
    for k in ("used_with_nanite", "used_with_instanced_static_meshes", "used_with_voxels"):
        try:
            m.set_editor_property(k, True)
        except Exception as e:
            log("usage non posé :", k, str(e)[:80])
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)


def pluie(g):
    return g.mpc(PLUIE, "Pluie") if EAL.does_asset_exist(PLUIE) else g.k_(0.)


def importe(f, nom, genre):
    import materiaux_ue as MU
    f = Path(f)
    TC = unreal.TextureCompressionSettings
    ville = f"/Game/Ville/Textures/T_{f.parent.name}_{genre}"
    if f.parent.parent.name == "textures" and f.parent.parent.parent.name == "assets" and EAL.does_asset_exist(ville):
        return ville
    bayou = f"/Game/Bayou/Textures/T_{nom}_{genre}"
    if EAL.does_asset_exist(bayou):
        return bayou
    r = dict(C=dict(srgb=True, compression_settings=TC.TC_DEFAULT), N=dict(srgb=False, compression_settings=TC.TC_NORMALMAP, flip_green_channel="dx" not in f.name),
             R=dict(srgb=False, compression_settings=TC.TC_MASKS))[genre]
    return MU.importe(f, TEX, "T_" + nom + "_" + genre, **r)


def photos(prefixes):
    """{préfixe + C/N/R : chemin d'asset} pour des dossiers de assets/textures ou assets/bayou/textures."""
    R = {}
    for p, dossier in prefixes.items():
        d = RACINE / "assets" / "bayou" / "textures" / dossier
        bayou = d.exists()
        if not bayou:
            d = RACINE / "assets" / "textures" / dossier
        for q, f in (("C", "diff.jpg"), ("N", "nor_dx.jpg" if bayou else "nor.jpg"), ("R", "arm.jpg" if bayou else "rough.jpg")):
            R[p + q] = importe(d / f, dossier, q)
    return R


def maitre_sol():
    """Herbe, terre battue, terre de labour et boue, mêlées d'après la couleur de sommet (R champ, G terre, B boue) ; flaques à la pluie."""
    t = photos(dict(H="leafy_grass", D="park_dirt", B="brown_mud_03"))
    m, g = nouveau("M_FSol")
    R = Repere(g, MPC)
    WP, CP = R.position(), R.camera()
    uv = g.app(WP.x, WP.y * -1.0)
    M = g.colsommet()
    n = g.custom(BRUIT + "float2 p=WP.xy; return float4(s.n(p*.0006)*.6+s.n(p*.0043)*.4, s.n(p*.011+7)*.6+s.n(p*.063)*.4, s.n(p*.0021+31)*.65+s.n(p*.019)*.35, s.n(p*.21));", dict(WP=WP), 4, "taches")
    T = lambda q, s, ech: g.tex(q + "tex", t[q], s, uv / ech)
    # la photo de gazon est celle d'une herbe sèche, jaune-brune : on n'en garde que la valeur, puis on la teinte
    gris = lambda c: g.custom("return lerp(dot(C, float3(.3,.59,.11)).xxx, C, .22);", dict(C=c), 3, "gris")
    herbe = gris(T("HC", "color", 210.)) * g.lerp((.24, .37, .17), (.37, .42, .21), g.ss(.30, .72, n.r)) * g.lerp(.84, 1.16, n.g_)          # herbe rase, tondue
    herbe = g.lerp(herbe, herbe * gris(g.tex("Hloin", t["HC"], "color", uv / 1730.)) * 4.3, .40)
    # taches à trois échelles : touffes sombres d'herbes folles, plaques sèches, terre nue
    v = g.custom(BRUIT + """float2 p=WP.xy;
float a=s.n(p*.0031+5)*.55+s.n(p*.0127+2)*.45;
float b=s.n(p*.00095+19)*.6+s.n(p*.0071+4)*.4;
float c=s.n(p*.0057+41)*.6+s.n(p*.031+13)*.4;
return float3(smoothstep(.56,.72,a), smoothstep(.58,.78,b), smoothstep(.70,.82,c));""", dict(WP=WP), 3, "vegetation")
    herbe = g.lerp(herbe, herbe * (.70, .84, .66), v.r)
    herbe = g.lerp(herbe, gris(T("HC", "color", 330.)) * (.50, .52, .20), v.g_ * .30)
    # chemins et accotements : gravier gris-beige semé de coquilles ; en crête de digue, presque blanc (alpha de la couleur de sommet : 1 sur la crête)
    terre = gris(T("DC", "color", 270.)) * g.lerp((1.02, .97, .86), (1.30, 1.25, 1.12), n.b) * g.lerp(.86, 1.12, v.r)
    coq = g.custom(BRUIT + """float2 p=WP.xy; float h=s.h(floor(p/3.1)); float proche=saturate(1-length(CP-WP)/2500.);
return float2(step(.90,h)*proche + .08*(1-proche), saturate((WP.z-Z)/F)*A);""",
                   dict(WP=WP, CP=CP, Z=g.sp("CreteZ", SOL["crete_z"] * 100), F=g.sp("CreteFondu", SOL["crete_fondu"] * 100),
                        A=X(g, g.n("VertexColor"), "A")), 2, "coquilles")
    terre = g.lerp(terre, (.40, .37, .30), coq.r * .65)
    terre = g.lerp(terre, terre * 1.5 + (.09, .085, .07), coq.g_)
    herbe = g.lerp(herbe, terre * .85, v.b * .22)
    terre = g.lerp(terre, herbe, g.sat(v.r * .9 - .25))                       # des herbes reprennent sur la terre battue
    # labour : sillons, chaume pâle en bandes, mauvaises herbes, fonds humides
    s_ = g.custom(BRUIT + """float2 p=WP.xy;
float r=abs(frac((p.y+s.n(p*.004)*40)/185.)-.5)*2;
float loin=saturate(1-length(CP-WP)/45000.);
float paille=smoothstep(.55,.75,s.n(float2(p.x*.0011,p.y*.0093)+7)*.65+s.n(p*.011)*.35);
float herbes=smoothstep(.58,.74,s.n(p*.0019+23)*.6+s.n(p*.013)*.4);
float parcelle=s.h(floor(float2(p.x*.00012+.5,p.y*.000065)));
return float4(lerp(1.0, lerp(.66,1.22,smoothstep(.15,.85,r)), .35+.65*loin), paille, herbes, parcelle);""", dict(WP=WP, CP=CP), 4, "sillons")
    champ = gris(T("BC", "color", 290.)) * g.lerp((.62, .54, .43), (.98, .88, .72), n.r) * g.lerp(.80, 1.20, s_.a)          # limon gris-beige
    champ = g.lerp(champ, gris(T("HC", "color", 250.)) * (.66, .52, .22), s_.g_ * .65)
    champ = g.lerp(champ, herbe * .85, s_.b * .8)
    champ = champ * s_.r
    # de loin, les pièces de terre diffèrent : repousses vertes, fonds mouillés, fossés de drainage enherbés tous les 42 m
    z = g.custom(BRUIT + """float2 p=WP.xy;
float repousse=smoothstep(.48,.70,s.n(p*float2(.00021,.00009)+61)*.7+s.n(p*.0011)*.3);
float mouille=smoothstep(.55,.80,s.n(p*.00016+97)*.65+s.n(p*.0009+3)*.35);
float fosse=1-smoothstep(90,170,abs(frac(p.x/4200+.5)-.5)*4200);
return float3(repousse, mouille, fosse);""", dict(WP=WP), 3, "parcelles")
    champ = g.lerp(champ, herbe * g.lerp(.75, 1.15, n.g_), z.r * .7)
    champ = champ * g.lerp(1.0, .55, z.g_)
    champ = g.lerp(champ, herbe * .9, z.b * .85)
    # au-delà de la carte : un damier de pièces de terre (canne mûre, verte, labour, paille) séparées de fossés
    pc = g.custom(BRUIT + """float2 p=WP.xy;
float col=floor(p.x/14000.); float2 c=float2(p.x/14000., (p.y+s.h(float2(col,3))*19000.)/23000.);
float2 ic=floor(c), fc=frac(c); float h=s.h(ic+17);
float3 t = h<.28 ? float3(.205,.185,.042) : h<.56 ? float3(.070,.130,.026) : h<.80 ? float3(.170,.135,.090) : float3(.290,.225,.105);
t*=.82+.36*s.n(p*.0014)+.10*(s.h(ic+5)-.5);
float rang=abs(frac(p.y/230.)-.5)*2; t*=lerp(1.0, .82+.36*rang, saturate(1-length(CP-WP)/30000.));
float e=min(min(fc.x,1-fc.x)*14000., min(fc.y,1-fc.y)*23000.);
t=lerp(t, float3(.060,.095,.025), 1-smoothstep(550,750,e));
t=lerp(t, float3(.030,.034,.022), 1-smoothstep(180,300,e));
float loin=saturate(smoothstep(57000,59500,p.y)+smoothstep(124500,127000,abs(p.x))*step(-6000,p.y));
return float4(t, loin);""", dict(WP=WP, CP=CP), 4, "damier")
    champ = g.lerp(champ, pc.rgb, g.lerp(0.0, .35, s_.b))
    boue = T("BC", "color", 410.) * (.50, .40, .28)
    kc = g.sat(M.r * 1.15 + (n.g_ - .5) * .5)
    kd = g.ss(.28, .72, M.g_ + (n.g_ - .5) * .75)
    kb = g.ss(.22, .75, M.b + (n.r - .5) * .8)
    c = g.lerp(herbe, champ, kc)
    c = g.lerp(c, terre, kd)
    c = g.lerp(c, boue, kb)
    c = g.lerp(c, pc.rgb, pc.a)
    pl = pluie(g)
    fl = g.ss(.56, .66, n.b) * g.sat(kd + kc + kb) * pl
    g.sortie("base", c * g.lerp(1.0, .55, pl) * g.lerp(1.0, .45, fl))
    rug = g.lerp(g.lerp(.90, g.lerp(.92, .80, n.a), kd), .38, kb)
    g.sortie("rug", g.lerp(g.lerp(rug, rug * .55, pl), .03, fl))
    g.sortie("specular", g.lerp(.05, .35, g.sat(kb + pl)))
    no = g.lerp(T("HN", "normal", 210.), T("DN", "normal", 270.), kd)
    no = g.lerp(no, T("BN", "normal", 290.), g.sat(kc + kb))
    g.sortie("normal", g.custom("return normalize(lerp(float3(N.xy*1.4,N.z), float3(0,0,1), F));", dict(N=no, F=fl), 3, "relief"))
    fini(m)
    return m


def maitre_route():
    """Vieux bitume rapiécé, ligne médiane effacée, accotements de coquilles et de terre. UV : u en travers (0 à 1), v le long (m)."""
    t = photos(dict(A="asphalt_02", L="aerial_asphalt_01", D="park_dirt"))
    m, g = nouveau("M_FRoute")
    WP = Repere(g, MPC).position()
    uv = g.app(WP.x, WP.y * -1.0)
    U = g.uv()
    a = g.tex("Asphalte", t["AC"], "color", uv / 290.)
    l = g.tex("Large", t["LC"], "color", uv / 2300.)
    d = g.tex("Terre", t["DC"], "color", uv / 240.)
    k = g.custom(BRUIT + """float u=U.x, v=U.y; float2 p=WP.xy;
float bord=abs(u-.5)*2 + (s.n(p*.011)-.5)*.26 + (s.n(p*.047)-.5)*.10;
float acc=smoothstep(.76,.86,bord);
float herbe=smoothstep(.97,1.06,bord);
float ligne=(1-smoothstep(.0055,.0085,abs(u-.5+(s.n(float2(v*.11,0))-.5)*.004)))*step(frac(v/9.0),.42)*smoothstep(.30,.75,s.n(p*.031)*.6+s.n(p*.17)*.4);
float roues=max(exp(-pow((u-.29)/.05,2)), exp(-pow((u-.71)/.05,2)));
float2 c=float2(v/3.7, u*3.1); float2 ic=floor(c), fc=frac(c); float h=s.h(ic);
float piece=step(.88,h)*step(.12,fc.x)*step(fc.x,.55+.4*s.h(ic+7))*step(.1,fc.y)*step(fc.y,.9);
float fx=abs(s.n(p*.0071+float2(s.n(p*.031)*.9,0))-.5); float fis=(1-smoothstep(.004,.016,fx))*smoothstep(.45,.7,s.n(p*.0016+3));
float rev=smoothstep(.62,.8,s.n(p*.0013+11)*.7+s.n(p*.009)*.3);
return float4(acc, ligne, roues*(1-acc), saturate(piece*.85+fis)) ;""", dict(U=U, WP=WP), 4, "usure")
    h = g.custom(BRUIT + "float2 p=WP.xy; float bord=abs(U.x-.5)*2+(s.n(p*.011)-.5)*.26+(s.n(p*.047)-.5)*.10; return float3(smoothstep(.97,1.08,bord), smoothstep(.62,.80,s.n(p*.19)*.55+s.n(p*.63)*.45), s.n(p*.0019+5));", dict(U=U, WP=WP), 3, "coquilles")
    bitume = a * g.lerp((.78, .76, .74), (1.35, 1.27, 1.12), h.b) * g.lerp(.62, 1.5, l.g_)
    bitume = g.lerp(bitume, (.085, .075, .062), .22)
    bitume = g.lerp(bitume, bitume * .60, k.b * .7)
    bitume = g.lerp(bitume, (.016, .015, .014), k.a * .8)
    bitume = g.lerp(bitume, (.36, .27, .085), k.g_ * .85)
    acc = g.custom("return lerp(dot(C, float3(.3,.59,.11)).xxx, C, .25);", dict(C=d), 3, "gravier") * (1.75, 1.68, 1.52)
    acc = g.lerp(acc, (.44, .42, .36), h.g_ * .65)
    c = g.lerp(bitume, acc, k.r)
    c = g.lerp(c, d * (.55, .75, .30), h.r)
    pl = pluie(g)
    fl = g.ss(.45, .75, k.b + h.b * .4) * pl
    g.sortie("base", c * g.lerp(1.0, .48, pl))
    rug = g.lerp(g.lerp(.92, .80, k.b), .95, k.r)
    g.sortie("rug", g.lerp(g.lerp(rug, .22, pl), .02, fl))
    g.sortie("specular", g.lerp(.10, .4, pl))
    no = g.lerp(g.tex("AsphalteN", t["AN"], "normal", uv / 290.), g.tex("TerreN", t["DN"], "normal", uv / 240.), k.r)
    g.sortie("normal", g.custom("return normalize(lerp(N, float3(0,0,1), F));", dict(N=no, F=fl), 3, "relief"))
    fini(m)
    return m


def maitre_fleuve():
    """Le Mississippi : eau brune chargée, courant vers l'est (du monde), remous, traînées d'écume et de débris, reflets."""
    m, g = nouveau("M_FFleuve", tangent_space_normal=False)
    R = Repere(g, MPC)                                       # le courant suit le plan : il tourne avec le quartier
    WP, CP = R.position(), R.camera()
    T = X(g, g.n("Time"))
    # « Courant » : +1, l'eau va vers +x du plan (carte à part) ; -1, vers -x (plan calé, tourné de 180°). Toute l'eau est alors
    # retournée d'un demi-tour (position, puis normale) : dérive, remous, clapot, écume et zones ventées
    Sens = g.sp("Courant", 1.)
    c = g.custom(BRUIT + """float2 p=WP.xy*.01*Sens; float2 q=p-float2(T*.85,0);
float w=s.n(q*.021)*.6+s.n(q*.057)*.4;
float2 q2=q+float2(s.n(q*.035+3),s.n(q*.035+9))*14;
float a=s.n(q2*float2(.018,.075))*.65+s.n(q2*float2(.05,.21))*.35;
float3 col=lerp(float3(.095,.060,.028), float3(.185,.130,.062), smoothstep(.32,.72,a));
col=lerp(col, float3(.070,.056,.032), smoothstep(.5,.75,w));
float nappe=s.n(q*float2(.0031,.012)+31)*.65+s.n(q*float2(.011,.047))*.35;
col=lerp(col, float3(.215,.165,.090), smoothstep(.56,.78,nappe));
float tr=smoothstep(.71,.79,s.n(q2*float2(.022,.33)))*smoothstep(.55,.75,s.n(q*.011+17));
float gr=smoothstep(.55,.8,s.n(q*2.1)*.6+s.n(q*5.3)*.4);
float e=tr*gr*saturate(1-length(CP-WP)/22000.);
col=lerp(col, float3(.30,.24,.15), e*.8);
return float4(col, e);""", dict(WP=WP, T=T, CP=CP, Sens=Sens), 4, "eau brune")
    n = g.custom(BRUIT + """float2 p=WP.xy*.01*Sens; float d=length(CP-WP);
float2 q=p-float2(T*.85,0);
float2 n=s.g(q*.11+float2(0,T*.04))*.022 + s.g(q*.31+float2(T*.11,-T*.07))*.020*saturate(1-d/30000.)
 + s.g(q*.93+float2(-T*.35,T*.22))*.014*saturate(1-d/9000.) + s.g(q*2.9+float2(T*.8,T*.5))*.007*saturate(1-d/2500.);
float2 t=q*.043; float r=s.n(t+s.n(t*2.3)*1.3); n+=s.g(q*.55)*smoothstep(.55,.85,r)*.02;
n*=(1.0+2.4*P)*(.55+.9*s.n(q*.006+T*.02));
n*=lerp(.35,2.2,smoothstep(.35,.75,s.n(q*float2(.0022,.0093)+11)*.6+s.n(q*float2(.008,.031))*.4));
if(P>.01){ float2 c=floor(p/.3); float2 o=frac(p/.3)-.5; float h=s.h(c); float f=frac(T*1.4+h); float dd=length(o)-f*.5; n+=normalize(o+1e-4)*sin(dd*40)*exp(-abs(dd)*22)*(1-f)*.3*P*saturate(1-d/3000.); }
return normalize(float3(-n*Sens,1));""", dict(WP=WP, T=T, CP=CP, Sens=Sens, P=pluie(g)), 3, "courant")
    g.sortie("base", c.rgb)
    g.sortie("normal", R.vers_monde(n))
    ventee = g.custom(BRUIT + "float2 q=WP.xy*.01*Sens-float2(T*.85,0); return smoothstep(.45,.72,s.n(q*float2(.0022,.0093)+11)*.6+s.n(q*float2(.008,.031))*.4);", dict(WP=WP, T=T, Sens=Sens), 1, "risees")
    g.sortie("rug", g.lerp(g.lerp(g.sp("Rugosite", .10), .34, ventee), .7, c.a))
    g.sortie("specular", g.lerp(.34, .22, ventee))
    g.sortie("metal", 0.)
    fini(m)
    return m


VENT = """float h=saturate(LP.z/280.); float k=h*h;
float ph=WP.x*.0042+WP.y*.0023-T*1.45;
float r=.5+.5*sin(ph)*sin(ph*.37+1.7); float r2=.5+.5*sin(WP.x*.0009-T*.41+WP.y*.0014);
float3 o=float3(1,.35,0)*k*(3+30*r*r*(.35+r2))*(1+1.8*P);
o+=float3(sin(T*2.1+WP.y*.031+R*6.3), cos(T*1.73+WP.x*.029+R*4.), 0)*k*3.6;
o+=float3(.35,.45,1)*sin(T*6.1+WP.x*.11+WP.y*.07+WP.z*.13)*sin(T*2.3+WP.y*.05)*2.2*h;
o.z-=dot(o.xy,o.xy)/(2*max(LP.z,60.));
return o*A;"""


def maitre_canne():
    """Canne à sucre : deux verts tirés par pied, base jaunie et assombrie (le champ a de la profondeur), nervure claire, vagues de vent."""
    m, g = nouveau("M_FCanne", shading_model=SMO.MSM_TWO_SIDED_FOLIAGE, two_sided=True)
    R = Repere(g, MPC)
    WP = R.position()
    T = X(g, g.n("Time"))
    r = X(g, g.n(unreal.MaterialExpressionPerInstanceRandom))
    lp = X(g, g.n(unreal.MaterialExpressionLocalPosition, local_origin=unreal.LocalPositionOrigin.INSTANCE))
    ton = g.custom(BRUIT + "return saturate(.55*s.n(WP.xy*.0012)+.30*s.n(WP.xy*.017+WP.z*.011)+.7*(R-.5)+.12);", dict(WP=WP, R=r), 1, "ton")
    c = g.lerp(g.vp("Clair", (.08, .15, .02)), g.vp("Sombre", (.15, .22, .04)), ton)
    c = c * g.custom("float a=abs(UV.x-.5); float n=1-smoothstep(.04,.16,a); return (1+.55*n)*lerp(1.0,.82,smoothstep(.3,.5,a));", dict(UV=g.uv()), 1, "nervure")
    bas = g.ss(20., 170., lp.z)
    c = g.lerp(c * (1.55, 1.02, .55) * .42, c, bas)
    bout = g.ss(.80, 1.0, g.uv().g_) * g.ss(.55, .8, r)
    c = g.lerp(c, (.30, .20, .07), bout * .7)
    pl = pluie(g)
    g.sortie("base", c * g.lerp(1.0, .75, pl))
    g.sortie("sss", g.vp("Lum", (.35, .45, .08)) * c * g.sp("Travers", 1.2) * 2.2)
    g.sortie("rug", g.lerp(g.sp("Rugosite", .45), .2, pl))
    g.sortie("specular", .28)
    g.sortie("wpo", R.vers_monde(g.custom(VENT, dict(LP=lp, WP=WP, T=T, R=r, P=pl, A=g.sp("Balance", 1.0)), 3, "vent")))
    fini(m)
    return m


def maitre_couchant():
    """Post-traitement du couchant, dosé par VCFleuve (« Force ») : le ciel et l'eau gardent le rouge orangé ; la terre, les arbres, la digue, le ponton,
    que le soleil et le ciel rougis teignaient en entier, reprennent leur propre couleur, assombrie : des silhouettes. Ce qui brille (lampes, fenêtres) reste."""
    m, g = nouveau("M_FCouchant", material_domain=unreal.MaterialDomain.MD_POST_PROCESS, blendable_location=unreal.BlendableLocation.BL_SCENE_COLOR_AFTER_DOF)

    def scene(quoi):
        return X(g, g.n(unreal.MaterialExpressionSceneTexture, scene_texture_id=quoi), "Color")
    S = scene(unreal.SceneTextureId.PPI_POST_PROCESS_INPUT0)
    code = """float3 c=S.rgb; const float3 Y=float3(.3,.59,.11);
if(Z > 1.5e6) return c;                                         // le ciel
float eau=1-smoothstep(Eau+2.0, Eau+5.0, WP.z);                 // le fleuve et les fossés sont au niveau « Eau » (cm)
float l=dot(c,Y); float3 b=max(Base.rgb, .006); float3 t=b/max(dot(b,Y), .02);
float3 sombre=l*Ombre*lerp(float3(1,1,1), t, Teinte)*float3(.93,.97,1.12) + c*Reste;
float loin=smoothstep(25000.0, 250000.0, Z);                    // au loin, la brume garde un peu de la couleur du ciel
sombre*=lerp(1.0, .62, smoothstep(1500.0, 12000.0, Z));          // en silhouette dès qu'on s'éloigne
sombre=lerp(sombre, c*.45, loin*.6);
sombre=lerp(sombre, c, smoothstep(.9, 2.6, l));                 // lampes, fenêtres éclairées, éclats
return lerp(c, sombre, Force*(1-eau));"""
    g.sortie("emis", g.custom(code, dict(S=S, Base=scene(unreal.SceneTextureId.PPI_BASE_COLOR), Z=scene(unreal.SceneTextureId.PPI_SCENE_DEPTH).r, WP=g.poswm(), Eau=g.sp("NiveauEau", -45.),
                                         Force=g.sp("Force", 0.), Ombre=g.sp("Ombre", .27), Teinte=g.sp("Teinte", .85), Reste=g.sp("Reste", .06)), 3, "couchant"))
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


MAITRES = dict(sol=("M_FSol", maitre_sol), route=("M_FRoute", maitre_route), fleuve=("M_FFleuve", maitre_fleuve), canne=("M_FCanne", maitre_canne),
               couchant=("M_FCouchant", maitre_couchant))


def materiaux():
    R = {}
    for genre, (nom, f) in MAITRES.items():
        ch = f"{MAT}/{nom}"
        R[genre] = f() if FORCER or nom in ENV.get("VC_FORCER_MAT", "").split(",") or not EAL.does_asset_exist(ch) else unreal.load_asset(ch)
    if ECHECS:
        log("échecs du graphe :", ECHECS[-12:])
    R.update(tex=unreal.load_asset(f"{BAYOU}/M_BTexture"), uni=unreal.load_asset(f"{BAYOU}/M_BUni"), feuille=unreal.load_asset(f"{BAYOU}/M_BFeuille"))
    L = json.load(open(UE / "matieres.json", encoding="utf-8"))["matieres"]
    sol = dict(SOL, **json.load(open(DATA / "fleuve.json", encoding="utf-8")).get("matiere_sol", {}))
    for n, d in L.items():
        ch = f"{MAT}/MI_{n}"
        mi = unreal.load_asset(ch) if EAL.does_asset_exist(ch) else AT.create_asset(f"MI_{n}", MAT, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        ge = d["genre"]
        MEL.set_material_instance_parent(mi, R[ge])
        S = lambda k, v: MEL.set_material_instance_scalar_parameter_value(mi, k, float(v))
        V = lambda k, v: MEL.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*[float(q) for q in v[:3]], 1.))
        if ge in ("feuille", "canne"):
            V("Clair", d["clair"]), V("Sombre", d["sombre"]), V("Lum", d["lum"]), S("Rugosite", d["rug"])
            if ge == "canne":
                S("Travers", d["travers"])
            else:
                for k, p in (("balance", "Balance"), ("fremir", "Fremir"), ("specular", "Specular"), ("travers", "Travers")):
                    if k in d:
                        S(p, d[k])
                if n.startswith("f_fleur"):
                    S("Balance", .2), S("Fremir", .1), S("Travers", .5)
        elif ge == "tex":
            im = d["im"]
            for q in ("C", "N", "R"):
                f = Path(im[q])
                if f.exists():
                    a = importe(f, f.parent.name, q)
                    a and MEL.set_material_instance_texture_parameter_value(mi, "Tex" + q, unreal.load_asset(a))
            V("Teinte", d["teinte"]), S("Zoom", d["zoom"]), S("Crasse", d["crasse"]), S("Gris", d["gris"]), S("Rugosite", d["rug"] if d["rug"] > 0 else 1.), V("Canal", (1, 0, 0))
        elif ge == "sol":
            S("CreteZ", sol["crete_z"] * 100), S("CreteFondu", sol["crete_fondu"] * 100)
        elif ge == "fleuve":
            S("Courant", sol["courant"])
        elif ge == "uni":
            V("Couleur", d["c"]), S("Rugosite", d["rug"]), S("Metal", d["metal"]), S("Eclat", d["emis"] * .25)
        MEL.update_material_instance(mi)
        EAL.save_loaded_asset(mi)
    log(len(L), "instances de matériaux")


# ------------------------------------------------------------------ maillages
SOLIDES = ("fv_sol_", "fv_maison", "fv_sucrerie", "fv_magasin", "fv_case", "fv_ponton", "fv_cabanon", "fv_moulin", "fv_chaudieres", "fv_cuves", "fv_cheminee", "fv_caveaux", "fv_stele",
           "fv_garconniere", "fv_pigeonnier", "fv_citerne", "fv_poteau", "fv_cloture", "fv_barbele", "fv_grille", "fv_boite", "fv_panneau", "fv_borne", "fv_tonneau", "fv_caisses",
           "fv_banc", "fv_charrette", "fv_pompe", "fv_chaudron")
VOXELS = ("fv_canne", "fv_saule", "fv_cheminee")
AIRE = ("fv_chene", "fv_gazon", "fv_herbe", "fv_fleurs", "fv_chaume", "fv_barbele", "fv_fil", "fv_grille")


def maillages():
    src = (RACINE / "unreal" / "scripts" / "importer.py").read_text(encoding="utf-8")      # importer.py s'exécute à l'import : on n'en prend que les options FBX
    esp = {"unreal": unreal}
    exec(src[src.index("def options_fbx"):src.index("def norm(")], esp)
    marque = UE / "importes.json"
    vus = json.load(open(marque)) if marque.exists() else {}
    seuls = [q for q in ENV.get("VC_FLEUVE_MAILLES", "").split(",") if q]
    fs = []
    for f in sorted((UE / "fbx").glob("*.fbx"), key=lambda f: f.stat().st_size):
        sig = [f.stat().st_size, int(f.stat().st_mtime)]
        if (f.stem in seuls) if seuls else (vus.get(f.stem) != sig or not EAL.does_asset_exist(f"{SM}/SM_{f.stem}")):
            fs.append((f, sig))
    log(len(fs), "maillages à importer")
    fs = fs[:int(ENV.get("VC_FLEUVE_MAX") or len(fs))]          # par tranches : rendre le verrou d'Unreal entre deux
    for i in range(0, len(fs), 12):
        L = []
        for f, _ in fs[i:i + 12]:
            # la dalle reste dans le niveau : on la réimporte en place (import_fbx_propre : sinon un 2e réimport perd ses couleurs de sommet).
            # Les autres sont posées au lancement par leur nom : on les refait à neuf, un réimport garde les emplacements de matière et les mêle
            if f.stem.startswith(("fv_sol_", "fv_route", "fv_eau")):
                esp["import_fbx_propre"](f"{SM}/SM_{f.stem}")
            elif EAL.does_asset_exist(f"{SM}/SM_{f.stem}"):
                EAL.delete_asset(f"{SM}/SM_{f.stem}")
            t = unreal.AssetImportTask()
            for k, v in dict(filename=str(f), destination_path=SM, destination_name="SM_" + f.stem, automated=True, save=False, replace_existing=True, replace_existing_settings=True,
                             factory=unreal.FbxFactory(), options=esp["options_fbx"]()).items():
                setattr(t, k, v)
            L.append(t)
        AT.import_asset_tasks(L)
        for f, sig in fs[i:i + 12]:
            if regle_maillage(f.stem):
                vus[f.stem] = sig
        json.dump(vus, open(marque, "w"))
        unreal.SystemLibrary.collect_garbage()
        log("importés :", min(i + 12, len(fs)), "/", len(fs))


def regle_maillage(n):
    m = unreal.load_asset(f"{SM}/SM_{n}")
    if not isinstance(m, unreal.StaticMesh):
        log("maillage absent :", n)
        return False
    muet = unreal.PropertyAccessChangeNotifyMode.NEVER
    sm = m.get_editor_property("static_materials")
    neufs = []
    for s in sm:
        k = str(s.get_editor_property("imported_material_slot_name") or s.get_editor_property("material_slot_name"))
        k = k[3:] if k.startswith("UE_") else k
        a = unreal.load_asset(f"{MAT}/MI_{k}") if EAL.does_asset_exist(f"{MAT}/MI_{k}") else unreal.load_asset(f"{BAYOU}/MI_{k}")
        if a:
            s.set_editor_property("material_interface", a)
        else:
            log("matière absente :", n, k)
        neufs.append(s)
    m.set_editor_property("static_materials", neufs, muet)
    if n.startswith("fv_sol_"):          # le sol garde les réglages de l'import : les changer le ferait reconstruire (une dizaine de secondes par dalle)
        b = m.get_editor_property("body_setup")
        if b:
            b.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE, muet)
        EAL.save_loaded_asset(m)
        return True
    ns = m.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", n != "fv_eau")
    if n.startswith(VOXELS + AIRE):
        try:
            ns.set_editor_property("shape_preservation", unreal.NaniteShapePreservation.VOXELIZE if n.startswith(VOXELS) else unreal.NaniteShapePreservation.PRESERVE_AREA)
        except Exception as e:
            log("forme non gardée", n, str(e)[:60])
    t = m.get_num_triangles(0)
    ns.set_editor_property("fallback_target", unreal.NaniteFallbackTarget.PERCENT_TRIANGLES)
    # les chênes gardent un repli assez fin : à 900 triangles, leurs ombres tombaient en grands polygones
    ns.set_editor_property("fallback_percent_triangles", 1. if n.startswith(SOLIDES) else .2 if n.startswith("fv_chene") else min(1., 900 / max(1, t)))
    b = m.get_editor_property("body_setup")
    if b:
        b.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE if n.startswith(SOLIDES) else unreal.CollisionTraceFlag.CTF_USE_DEFAULT, muet)
    m.set_editor_property("nanite_settings", ns)
    EAL.save_loaded_asset(m)
    return True


# ------------------------------------------------------------------ niveau : le sol, la route, l'eau, le ciel ; le reste est posé par VCFleuve
def niveau():
    import ciel
    les, eas = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem), unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    ch = f"{JEU}/L_RouteFleuve"
    if EAL.does_asset_exist(ch):
        les.load_level(ch)
        for a in eas.get_all_level_actors():
            if not isinstance(a, (unreal.WorldSettings, unreal.Brush)):
                a.destroy_actor()
    else:
        les.new_level(ch, False)
    ciel.applique_jour({"square": dict(soleil_elevation_deg=38, soleil_azimut_deg=200)})
    for a in eas.get_all_level_actors():
        if isinstance(a, unreal.VolumetricCloud):
            ciel.regle(a.get_component_by_class(unreal.VolumetricCloudComponent), layer_bottom_altitude=2.4, layer_height=4.0)
        if isinstance(a, unreal.ExponentialHeightFog):
            ciel.regle(a.get_component_by_class(unreal.ExponentialHeightFogComponent), fog_density=.012, fog_height_falloff=.16, start_distance=2000., volumetric_fog=True, enable_volumetric_fog=True,
                       volumetric_fog_distance=14000., volumetric_fog_scattering_distribution=.55)
    et = ciel.acteur(unreal.StaticMeshActor, "CielEtoile", (0, 0, 0))
    c = et.get_component_by_class(unreal.StaticMeshComponent)
    c.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Sphere.Sphere"))
    et.set_actor_scale3d(unreal.Vector(40000., 40000., 40000.))
    c.set_material(0, unreal.load_asset("/Game/Ville/Materiaux/M_CielEtoile"))
    ciel.regle(c, cast_shadow=False, mobility=unreal.ComponentMobility.MOVABLE, affect_dynamic_indirect_lighting=False, visible_in_ray_tracing=False, visible_in_real_time_sky_captures=False, generate_overlap_events=False)
    c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    n = 0
    for f in sorted((UE / "fbx").glob("*.fbx")):
        if not f.stem.startswith(("fv_sol_", "fv_route_", "fv_eau")):
            continue
        m = unreal.load_asset(f"{SM}/SM_{f.stem}")
        if not m:
            log("absent du niveau :", f.stem)
            continue
        a = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
        a.set_actor_label(f.stem), a.set_folder_path("Fleuve")
        c = a.get_component_by_class(unreal.StaticMeshComponent)
        c.set_static_mesh(m)
        ciel.regle(c, mobility=unreal.ComponentMobility.STATIC)
        if not f.stem.startswith("fv_sol_"):
            c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            ciel.regle(c, cast_shadow=False)
        n += 1
    q = json.load(open(DATA / "fleuve.json", encoding="utf-8"))["depart"]
    ps = eas.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(q["p"][0] * 100, -q["p"][1] * 100, q["p"][2] * 100), unreal.Rotator(0, 0, -q["cap"]))
    ps.set_actor_label("Depart")
    w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    ciel.regle(w.get_world_settings(), kill_z=-3000.)
    les.save_current_level()
    log("niveau enregistré,", n, "maillages")


if __name__ == "__main__":
    for q in ENV.get("VC_FLEUVE", "materiaux,maillages,niveau").split(","):
        globals()[q]()
        log("étape finie :", q)
