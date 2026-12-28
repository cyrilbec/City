"""Zone montagneuse : textures, matériaux, maillages et niveau /Game/Montagne/L_Montagne, d'après out/montagne/ue (tools/montagne_export.py).

    UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=unreal/scripts/montagne.py -AllowCommandletRendering
    VC_MONTAGNE=materiaux,maillages,sons,niveau (défaut : tout) ; VC_MONTAGNE_MAILLES=préfixe,préfixe : réimporter ceux-là ; VC_FORCER_MAT=1 (ou M_MSol,...) : refaire les maîtres.

Incrémental : un maillage n'est réimporté que si son FBX a changé (out/montagne/ue/importes.json). Ne touche à rien hors de /Game/Montagne.
Le décor, la forêt, la vie et les collisions des arbres ne sont pas dans le niveau : le plugin VCMontagne les pose d'après Data/montagne.
Les matières lisent la position « dans le plan du quartier » (repere_zone.py, collection MPC_Montagne) : le quartier peut être déplacé et tourné.
Les lieux et altitudes du sol (seuil du moulin, gorge, lac) viennent de « matiere_sol » de Data/montagne/montagne.json, sinon de SOL."""
import json
import math
import os
import sys
import time
from pathlib import Path

import unreal

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
from graphe_mat import ECHECS, Graphe, X  # noqa: E402
from repere_zone import Repere  # noqa: E402

UE = RACINE / "out" / "montagne" / "ue"
DATA = RACINE / "unreal" / "VieuxCarre" / "Data" / "montagne"
JEU, MAT, TEX, SM = "/Game/Montagne", "/Game/Montagne/Materiaux", "/Game/Montagne/Textures", "/Game/Montagne/Maillages"
EAL, MEL, AT = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.AssetToolsHelpers.get_asset_tools()
SMO = unreal.MaterialShadingModel
ENV = os.environ
PLUIE = "/Game/Meteo/MPC_Meteo"
VILLE = "/Game/Ville/Materiaux/MPC_Ville"
MPC = f"{MAT}/MPC_Montagne"                                 # place du quartier (identité sur sa carte ; VCMontagne l'écrit dans la grande carte)
# lieux et altitudes du plan lus par la matière du sol (m, degrés, sens direct) ; remplacés par « matiere_sol » de montagne.json
SOL = dict(bief=dict(x=-548.0, y=-20.0, cap=0.0, amont=54.3, aval=51.5),                    # le seuil du moulin et ses deux niveaux d'eau
           gorge=dict(x=430.0, y=252.0, cap=0.0, rayon=52.0, coeur=26.0, etirement=(.8, 1.0), z_max=52.0),
           altitudes=dict(lac=0.0, resineux=220.0, denude=140.0))
T0 = time.time()


def log(*a):
    unreal.log_warning("[montagne] " + " ".join(map(str, a)) + f" ({time.time() - T0:.0f} s)")


# ------------------------------------------------------------------ textures
def texture(f, genre):
    import materiaux_ue as MU
    f = Path(f)
    nom = "T_" + (f.parent.name + "_" + f.stem if f.stem in ("diff", "nor", "nor_dx", "arm", "rough", "disp") else f.stem).replace(".", "_")
    ch = f"{TEX}/{nom}"
    if EAL.does_asset_exist(ch):
        return ch
    TC = unreal.TextureCompressionSettings
    r = dict(C=dict(srgb=True, compression_settings=TC.TC_DEFAULT), N=dict(srgb=False, compression_settings=TC.TC_NORMALMAP, flip_green_channel="nor_dx" not in f.name),
             R=dict(srgb=False, compression_settings=TC.TC_MASKS))[genre]
    return MU.importe(f, TEX, nom, **r)


def photos(**dossiers):
    R = {}
    for p, d in dossiers.items():
        for base in (RACINE / "assets" / "montagne" / "textures", RACINE / "assets" / "bayou" / "textures", RACINE / "assets" / "textures"):
            if (base / d).exists():
                break
        dos = base / d
        for q, noms in (("C", ("diff.jpg",)), ("N", ("nor_dx.jpg", "nor.jpg")), ("R", ("arm.jpg", "rough.jpg"))):
            f = next((dos / n for n in noms if (dos / n).exists()), None)
            R[p + q] = texture(f, q)
    return R


# ------------------------------------------------------------------ outils de graphe
def nouveau(nom, **props):
    ch = f"{MAT}/{nom}"
    m = unreal.load_asset(ch) if EAL.does_asset_exist(ch) else AT.create_asset(nom, MAT, unreal.Material, unreal.MaterialFactoryNew())
    # d'abord le modèle par défaut : une eau « Single Layer Water » qu'on refait serait recompilée sans sa sortie et déclarée en échec
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    MEL.delete_all_material_expressions(m)
    for k, v in props.items():
        m.set_editor_property(k, v)
    return m, Graphe(m)


def fini(m, usages=True):
    for k in (("used_with_nanite", "used_with_instanced_static_meshes", "used_with_voxels") if usages is True else ("used_with_instanced_static_meshes",) if usages else ()):
        try:
            m.set_editor_property(k, True)
        except Exception as e:
            log("usage non posé :", k, str(e)[:80])
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def pluie(g):
    return g.mpc(PLUIE, "Pluie") if EAL.does_asset_exist(PLUIE) else g.k_(0.)


def nuit(g):
    return g.mpc(VILLE, "Nuit") if EAL.does_asset_exist(VILLE) else g.k_(0.)


def repere(g):
    return Repere(g, MPC)


def reglages_sol(donne):
    """Les paramètres vectoriels de la matière du sol, d'après « matiere_sol » (ce qui manque vient de SOL)."""
    q = {k: {**v, **donne.get(k, {})} for k, v in SOL.items()}
    b, o, a = q["bief"], q["gorge"], q["altitudes"]
    return dict(BiefLieu=(b["x"], b["y"], b["cap"]), BiefEaux=(b["amont"], b["aval"], 0.), GorgeLieu=(o["x"], o["y"], o["cap"]),
                GorgeForme=(o["rayon"], o["coeur"], o["z_max"]), GorgeEtirement=(*o["etirement"], 0.), Altitudes=(a["lac"], a["resineux"], a["denude"]))


def temps(g):
    return X(g, g.n("Time"))


# bruit et couleurs d'automne, communs au feuillage, aux arbres lointains et au couvert peint sur les crêtes
BRUIT = """struct S{ float h(float2 p){p=frac(p*float2(.1031,.1030)); p+=dot(p,p.yx+33.33); return frac((p.x+p.y)*p.y);}
float2 h2(float2 p){return float2(h(p),h(p+17.7));}
float n(float2 p){float2 i=floor(p),f=frac(p); f=f*f*(3-2*f); return lerp(lerp(h(i),h(i+float2(1,0)),f.x),lerp(h(i+float2(0,1)),h(i+1),f.x),f.y);}
float2 g(float2 p){float e=.1; float a=n(p); return float2(n(p+float2(e,0))-a,n(p+float2(0,e))-a)/e;}
float nuage(float2 p){ float a=n(p*.0000165+float2(3.7,1.9))*.65+n(p*.000047+7.3)*.35; return smoothstep(.47,.66,a); }   // ombres de nuages, en plaques de quelques centaines de mètres
float3 pal(float t){ t=saturate(t);          // fin d'automne : des bruns et des roux sourds entre les taches vives
 float3 c=lerp(float3(.026,.047,.017), float3(.082,.088,.024), smoothstep(.07,.24,t));
 c=lerp(c, float3(.33,.205,.032), smoothstep(.27,.41,t));
 c=lerp(c, float3(.155,.092,.040), smoothstep(.43,.50,t));
 c=lerp(c, float3(.34,.105,.016), smoothstep(.55,.66,t));
 c=lerp(c, float3(.19,.032,.016), smoothstep(.71,.82,t));
 c=lerp(c, float3(.098,.054,.031), smoothstep(.85,.96,t));
 return c; }
}; S s;
"""


# ------------------------------------------------------------------ le sol
ECHANTILLONS = []


def maitre_sol():
    """Litière de feuilles, mousse, pré, sentier, galets des rives et rocher des pentes, mêlés d'après la couleur de sommet (R sentier, G pré, B humide)
    et la pente. Au loin, le sol prend l'aspect d'un couvert d'arbres (couronnes de toutes les couleurs), pour les crêtes sans arbres posés."""
    t = photos(L="forest_leaves_02", G="aerial_grass_rock", S="rocky_trail_02", P="dry_river_pebbles", R="rock_boulder_dry", K="mossy_rock", W="river_small_rocks", E="forrest_ground_01")
    m, g = nouveau("M_MSol", tangent_space_normal=False)
    brut = g.tex
    def tex_(*a, **k):          # tous les échantillons du sol sont retenus : ils passeront en échantillonneur partagé
        x = brut(*a, **k)
        ECHANTILLONS.append(x.e)
        return x
    g.tex = tex_
    R = repere(g)
    WP, CP = R.position(), R.camera()
    VN = R.vers_plan(X(g, g.n(unreal.MaterialExpressionVertexNormalWS)))
    M = g.colsommet()
    K = {k: g.vp(k, v) for k, v in reglages_sol({}).items()}
    H = WP.b - K["Altitudes"].r * 100.0                     # hauteur au-dessus du lac
    uv = g.app(WP.x, WP.y * -1.0)
    n = g.custom(BRUIT + "float2 p=WP.xy; return float4(s.n(p*.0007)*.6+s.n(p*.0041)*.4, s.n(p*.0119+7)*.6+s.n(p*.057)*.4, s.n(p*.0023+31)*.6+s.n(p*.017)*.4, s.n(p*.19+3));", dict(WP=WP), 4, "taches")
    T = lambda q, s, ech: g.tex(q + "t" + str(ech), t[q], s, uv / float(ech))
    gris = lambda C, k, nom: g.custom("return lerp(dot(C, float3(.3,.59,.11)).xxx, C, K);", dict(C=C, K=g.k_(k)), 3, nom)
    litiere = T("LC", "color", 230) * g.lerp((.72, .60, .50), (1.05, .90, .70), n.r)
    uv_t = g.custom("float2 q=WP.xy; return float2(q.x*.7986-q.y*.6018, -q.x*.6018-q.y*.7986)/367.0 + .37;", dict(WP=WP), 2, "uv_tourne")
    autre = g.tex("LCbis", t["LC"], "color", uv_t) * g.lerp((.72, .60, .50), (1.05, .90, .70), n.r)
    litiere = g.lerp(litiere, autre, g.custom(BRUIT + "float2 p=WP.xy; return smoothstep(.40,.60, s.n(p*.0057+61)*.65+s.n(p*.019+7)*.35);", dict(WP=WP), 1, "plages"))
    litiere2 = litiere * (.74, .66, .60)
    litiere = g.lerp(litiere, litiere2, g.ss(.40, .62, n.b))
    # l'humus : des creux noirs et humides entre les feuilles
    litiere = g.lerp(litiere, litiere * (.45, .42, .40), g.custom(BRUIT + "float2 p=WP.xy; return smoothstep(.54,.74, s.n(p*.0085+41)*.6+s.n(p*.031)*.4)*.85;", dict(WP=WP), 1, "humus"))
    litiere = gris(litiere, .82, "litiere_sourde")
    mousse = T("KC", "color", 170) * (.46, .50, .24)
    litiere = g.lerp(litiere, mousse, g.ss(.62, .80, n.g_) * g.ss(.40, .65, n.r) * .55)
    # le pré : deux échelles croisées (pas de motif répété vu d'en haut), des plages de paille, d'herbe sèche brune et de terre
    pre = T("GC", "color", 420)
    pre = g.lerp(pre, T("EC", "color", 290), g.ss(.42, .70, n.a) * .7)
    pre = gris(pre, .42, "pre_sourd")
    taches = g.custom(BRUIT + """float2 p=WP.xy; float a=s.n(p*.00115)*.6+s.n(p*.0067+3)*.4, b=s.n(p*.0031+9)*.65+s.n(p*.022)*.35;
float3 c=lerp(float3(.72,.76,.46), float3(1.22,1.00,.62), smoothstep(.34,.66,a));
c=lerp(c, float3(.82,.56,.38), smoothstep(.52,.72,b));
return c*(.80+.40*s.n(p*.011+5));""", dict(WP=WP), 3, "taches_pre")
    pre = pre * taches
    pre = pre * .84
    terre = T("SC", "color", 330) * (.42, .34, .27)
    pre = g.lerp(pre, terre, g.custom(BRUIT + "float2 p=WP.xy; return smoothstep(.62,.80, s.n(p*.0042+17)*.6+s.n(p*.019)*.4);", dict(WP=WP), 1, "pelades"))
    # les sentiers : terre brune et humide, pierres affleurantes, feuilles piétinées sur les bords
    sentier = T("SC", "color", 260) * g.lerp((.37, .30, .23), (.54, .45, .35), n.g_)
    sentier = g.lerp(sentier, T("WC", "color", 210) * (.42, .37, .31), g.ss(.48, .72, n.a) * .65)
    sentier = g.lerp(sentier, sentier * (.50, .46, .42), g.ss(.56, .72, n.b) * .8)
    sentier = g.lerp(sentier, litiere * .92, g.custom(BRUIT + "float2 p=WP.xy; return smoothstep(.56,.70, s.n(p*.013+23)*.55+s.n(p*.047)*.45) + (1-smoothstep(.55,.95,M))*.6;", dict(WP=WP, M=M.r), 1, "feuilles_bord"))
    galets = g.lerp(T("WC", "color", 240), T("PC", "color", 190) * (.80, .78, .72), g.ss(.45, .66, n.g_)) * (.56, .47, .36)          # galets ambrés : ce sont eux qu'on voit sous l'eau claire
    galets = g.lerp(galets, mousse * .7, g.ss(.62, .80, n.b) * .45)
    a_roc = g.custom("float pente=sqrt(saturate(1-N.z*N.z))/max(N.z,.05); float3 f=normalize(cross(ddy(WP), ddx(WP))); return max(step(.55,pente), step(.55,sqrt(saturate(1-f.z*f.z))/max(abs(f.z),.05)));", dict(N=VN, WP=WP), 1, "pentu")
    # le rocher, projeté sur les trois plans d'après la face réelle (aucun étirement, même à la lèvre des à-pics)
    gauchi = g.custom(BRUIT + "float2 q=WP.xy+WP.z*.37; return (s.n(q*.0016)-.5)*110.0+(s.n(q*.0071+5)-.5)*55.0;", dict(WP=WP), 1, "gauchi")
    ux, uy = g.app(WP.y, WP.z * -1.0 + gauchi), g.app(WP.x, WP.z * -1.0 + gauchi)
    poids = g.custom("float2 w=pow(abs(N.xy)+.001, 4); return w.x/(w.x+w.y);", dict(N=VN), 1, "poids")
    tri = g.custom("float3 f=normalize(cross(ddy(WP), ddx(WP))); float3 w=pow(abs(f)+.001, 5); return w/(w.x+w.y+w.z);", dict(WP=WP), 3, "faces")
    trois = lambda q, nom, e: (g.tex(nom + "x", t[q], "color", ux / e) * tri.r + g.tex(nom + "y", t[q], "color", uy / e) * tri.g_ + g.tex(nom + "z", t[q], "color", uv / e) * tri.b)
    roc = trois("RC", "R", 620.) * (.52, .50, .46)
    roc = g.lerp(roc, roc * (1.32, 1.38, 1.24), g.custom(BRUIT + "return smoothstep(.40,.66, s.n(WP.xy*.0019+WP.z*.0033)*.65+s.n(WP.xz*.0067+WP.y*.005)*.35);", dict(WP=WP), 1, "lichen"))
    grain = g.custom(BRUIT + "float a=s.n(float2(WP.x+WP.y, WP.z*1.7)*.011), b=s.n(float2(WP.x-WP.y, WP.z)*.037+9); return .62+.78*(a*.6+b*.4);", dict(WP=WP), 1, "grain")
    strates = g.custom(BRUIT + """[branch] if(Roc<.004) return 1.0;
float z=WP.z + (s.n(WP.xy*.0041)-.5)*130.0 + (s.n(WP.xy*.019)-.5)*30.0;
float banc=s.n(float2(z*.021, 3.0))*.6+s.n(float2(z*.067, 9.0))*.4;
// cassures : bords droits de blocs couchés, interrompus par endroits (une ligne de niveau de bruit dessinait des boucles au crayon)
float fis=1;
for(int k=0;k<2;k++){
 float2 q=k==0?float2(WP.x+WP.y, WP.z*2.6)*.0033:float2(WP.x-WP.y*.7, WP.z*2.2)*.0095+31.0;
 q+=(float2(s.n(q*3.1), s.n(q*3.1+7.7))-.5)*.22;
 float2 ic=floor(q), fr=frac(q); float d1=9, d2=9;
 for(int y=-1;y<=1;y++) for(int x=-1;x<=1;x++){ float2 o=float2(x,y); float d=length(o+s.h2(ic+o)-fr); if(d<d1){ d2=d1; d1=d; } else d2=min(d2,d); }
 fis*=lerp(1.0, lerp(k==0?.50:.68, 1.0, smoothstep(.0, k==0?.07:.09, d2-d1)), smoothstep(.38,.62, s.n(q*1.3+k*5.0)));
}
return (.62+.76*banc)*fis;""", dict(WP=WP, Roc=a_roc), 1, "strates")
    # repère du seuil du moulin : q.x vers l'aval, q.y à gauche (cm) ; B = x, y, cap ; E = eaux amont et aval (m)
    bief = g.custom(BRUIT + """float sn, cs; sincos(radians(B.z), sn, cs);
float2 r=float2(WP.x-B.x*100.0, -WP.y-B.y*100.0);
float2 q=float2(r.x*cs+r.y*sn, r.y*cs-r.x*sn);
float z=smoothstep(4200.0, 2800.0, length(q-float2(1300.0, -200.0)));
float niv=q.x<0.0?E.x*100.0:E.y*100.0;
float h=WP.z + (s.n(WP.xy*.011)-.5)*34.0 + (s.n(WP.xy*.047)-.5)*14.0;
float d=-q.y; float l=d<0.0?smoothstep(2200.0, 1500.0, -d):smoothstep(850.0, 550.0, d);
return float3(z, z*smoothstep(niv+52.0, niv+10.0, h), z*l*smoothstep(niv+400.0, niv+310.0, h));""", dict(WP=WP, B=K["BiefLieu"], E=K["BiefEaux"]), 3, "bief")
    strates = g.lerp(strates, 1.0, bief.r)          # pas de fissures de falaise au fond de la retenue ni sur ses berges
    roc = roc * grain * strates * g.lerp((.82, .82, .84), (1.08, 1.03, .95), n.r)
    # (grain et mousse calculés : des lectures de texture en moins, la matière du sol est la plus chère de la carte)
    mouss_r = g.custom(BRUIT + "float2 p=float2(WP.x+WP.y*.6, WP.z+WP.y*.4); return lerp(float3(.030,.040,.014), float3(.085,.070,.024), s.n(p*.0071+3))*(.35+1.3*(s.n(p*.028)*.45+s.n(p*.11)*.35+s.n(p*.41)*.2));", dict(WP=WP), 3, "mousse_roc")
    roc = g.lerp(roc, mouss_r, g.custom(BRUIT + "return smoothstep(.50,.74, s.n(WP.xy*.0023+WP.z*.0041+7)*.65+s.n(WP.xz*.009+WP.y*.007)*.35 + F.z*.16);", dict(WP=WP, F=tri), 1, "taches_roc"))
    masques = g.custom(BRUIT + """float2 p=WP.xy;
float pente=sqrt(saturate(1-N.z*N.z))/max(N.z,.05);
float3 f=normalize(cross(ddy(WP), ddx(WP)));          // à la lèvre d'un à-pic la normale lissée dit « plat » : la face réelle tranche
pente=max(pente, smoothstep(.85,1.7,sqrt(saturate(1-f.z*f.z))/max(abs(f.z),.05))*1.45);
float roc=smoothstep(.82,1.22,pente+(s.n(p*.0031)-.5)*.55+(s.n(p*.017)-.5)*.25);
float sen=smoothstep(.25,.65,M.r+(s.n(p*.021)-.5)*.35);
float pre=smoothstep(.30,.70,M.g+(s.n(p*.008)-.5)*.45);
float hum=smoothstep(.25,.75,M.b+(s.n(p*.013)-.5)*.4);
float sous=smoothstep(30.0,-40.0,WP.z-A.x*100.0);
float galet=max(hum*(1-smoothstep(.42,.70,pente+(s.n(p*.009+2)-.5)*.5)), sous);
return float4(roc, sen, pre, galet);""", dict(WP=WP, N=VN, M=M, A=K["Altitudes"]), 4, "masques")
    c = g.lerp(litiere, pre, masques.b)
    c = g.lerp(c, mousse * .75, g.ss(.2, .6, M.b) * .40)          # les berges en pente : terre noire et mousse
    c = g.lerp(c, galets, masques.a)
    c = g.lerp(c, sentier, masques.g_)
    c = g.lerp(c, roc, masques.r)
    # sous l'eau et au bord, sombre et mouillé ; la gorge de la chute ruisselle
    # la gorge : ellipse autour du pied de la chute ; L = x, y, cap ; F = rayon, cœur, altitude maximale (m) ; E = étirement
    chute = g.custom("""float sn, cs; sincos(radians(L.z), sn, cs);
float2 r=float2(WP.x-L.x*100.0, -WP.y-L.y*100.0);
float d=length(float2(r.x*cs+r.y*sn, r.y*cs-r.x*sn)*E.xy);
return smoothstep(F.x*100.0, F.y*100.0, d)*step(WP.z, F.z*100.0);""", dict(WP=WP, L=K["GorgeLieu"], F=K["GorgeForme"], E=K["GorgeEtirement"]), 1, "gorge")
    gorge_m = g.custom(BRUIT + "float2 p=float2(WP.x+WP.y*.6, WP.z*1.4); return smoothstep(.34,.66, s.n(p*.0031+2)*.6+s.n(p*.017)*.4);", dict(WP=WP), 1, "gorge_mousse")
    c = g.lerp(c, c * (.42, .50, .30), g.sat(chute * masques.r) * .9)
    c = g.lerp(c, mousse * .55, chute * g.lerp(.25, .9, gorge_m) * masques.r * .8)
    mouille = g.sat(g.ss(60., 0., H) * g.ss(.1, .4, M.b) + chute * .85 + g.ss(.35, .8, M.b) * .45)
    # les berges de la rivière du moulin : feuilles noires et mousse, pas l'herbe rase du pré
    c = g.lerp(c, g.lerp(litiere * .9, mousse * .8, g.ss(.45, .68, n.g_)), bief.b * .9)
    # au bord de la rivière du moulin : une bande de vase et de graviers mouillés au ras de l'eau (retenue à 54,3 m, aval à 51,5 m)
    c = g.lerp(c, g.lerp(terre * .50, galets * .55, g.ss(.42, .62, n.g_)), bief.g_ * .85)
    mouille = g.sat(mouille + bief.g_ * .75)
    c = c * g.lerp(1.0, .52, mouille)
    # le couvert au loin : des couronnes en cellules de 9 m, chacune sa couleur et son relief
    loin = g.custom(BRUIT + """float2 p=WP.xy;
float d=length(CP-WP);
float ff=smoothstep(52000.0, 90000.0, d)*(1-R*(1-.85*smoothstep(40000.0,110000.0,d)))*(1-smoothstep(.2,.5,Pre))*step(60.0, WP.z-A.x*100.0);
[branch] if(ff<=0.0) return float4(0,0,0,0);          // de près, rien à calculer
float2 q=p/900.0 + float2(s.n(p*.0019), s.n(p*.0019+9))*.7; float2 ic=floor(q), fc=frac(q);
float best=9; float2 bc=0; float2 bv=0;
for(int y=-1;y<=1;y++) for(int x=-1;x<=1;x++){ float2 o=float2(x,y); float2 c=o+s.h2(ic+o)*.8+.1-fc; float dd=dot(c,c); if(dd<best){best=dd; bc=ic+o; bv=c;} }
float nap=(s.n(p*.000085)-.5)*1.9+(s.n(p*.00023+4)-.5)*1.1;
float h=s.h(bc+5.3);
float resineux=step(.62, s.n(p*.00007+11)*.7+s.n(p*.0003)*.3 + (WP.z-A.y*100.0)/90000.0 + (s.h(bc)-.5)*.3);
float3 col=s.pal(.50+nap*1.15+(h-.5)*.24);
col=lerp(col, float3(.022,.045,.022), resineux);
float creux=smoothstep(.95,.15,best);
col*=lerp(.48,1.05,creux)*(.90+.20*s.h(bc+2.7));
col*=lerp(.66,1.16, s.n(p*.000052+19)*.6+s.n(p*.00018+8)*.4);          // vallons sombres et croupes claires
col=lerp(col, s.pal(.50+nap*.8)*.72, smoothstep(220000.0, 600000.0, d));
float nu=smoothstep(.44,.64, s.n(p*.00019+23)*.6+s.n(p*.0011+2)*.4 + (WP.z-A.z*100.0)/60000.0);          // des versants déjà défeuillés
col=lerp(col, float3(.092,.066,.052)*(.55+.9*s.h(bc+9.1))*lerp(.5,1.1,creux), nu*(1-resineux)*.85);
col*=lerp(1.0, .48, s.nuage(p));
col=max(lerp(dot(col, float3(.3,.59,.11)).xxx, col, 1.14), 0)*.56;
col=lerp(col, float3(.040,.066,.125), smoothstep(60000.0, 420000.0, d)*.66);          // les lointains bleuissent
return float4(col, ff);""", dict(WP=WP, CP=CP, R=masques.r, Pre=masques.b, A=K["Altitudes"]), 4, "couvert")
    c = g.lerp(c, loin.rgb, loin.a)
    c = c * g.custom(BRUIT + "return lerp(1.0, .55, s.nuage(WP.xy)*smoothstep(25000.0, 60000.0, length(CP-WP))*(1-A));", dict(WP=WP, CP=CP, A=loin.a), 1, "nuage_sol")
    pl = pluie(g)
    g.sortie("base", c * g.lerp(1.0, .55, pl * g.lerp(1.0, .4, loin.a)))
    rug = g.lerp(g.lerp(.93, .70, masques.r), .24, g.sat(g.lerp(mouille * .45, mouille, g.ss(60., 0., H)) * g.lerp(1.0, .45, masques.r) + chute * .4 + pl * .7))
    rug = g.lerp(rug, .30, bief.g_ * .6)
    g.sortie("rug", g.lerp(rug, .95, loin.a))
    # le reflet rasant blanchissait les cours et les sentiers près de l'eau : presque pas de reflet sur la terre qui n'est que fraîche
    trempe = g.sat(g.ss(60., 0., H) * g.ss(.1, .4, M.b) + chute * .85)
    g.sortie("specular", g.lerp(g.lerp(.04, .45, g.sat(trempe * g.lerp(1.0, .4, masques.r) + pl)), .05, loin.a))
    # normale monde : celle du terrain, perturbée par les cartes (au sol et sur les côtés) et, au loin, par la bosse des couronnes
    ND = g.tex("Ln", t["LN"], "normal", uv / 230.)
    NG = g.tex("Gn", t["GN"], "normal", uv / 420.)
    NS = g.tex("Sn", t["SN"], "normal", uv / 260.)
    NRx = g.tex("Rnx", t["RN"], "normal", ux / 620.)
    NRy = g.tex("Rny", t["RN"], "normal", uy / 620.)
    nsol = g.lerp(g.lerp(ND, NG, masques.b), NS, masques.g_)
    no = g.custom(BRUIT + """float3 n=N; float2 d=float2(Sol.x, -Sol.y)*.9;
float3 plat=normalize(float3(n.xy+d, n.z));
float3 rx=float3(0, Rx.x, -Rx.y), ry=float3(Ry.x, 0, -Ry.y);
float3 pente=normalize(n + lerp(ry, rx, W)*1.6);
float3 r=normalize(lerp(plat, pente, Roc));
float2 p=WP.xy/900.0; float2 gr=s.g(p*1.0)*.9+s.g(p*2.7)*.35;
float3 couv=normalize(float3(n.x*.8-gr.x, n.y*.8-gr.y, n.z));
return normalize(lerp(r, couv, Loin));""", dict(N=VN, Sol=nsol, Rx=NRx, Ry=NRy, W=poids, Roc=masques.r, WP=WP, Loin=loin.a), 3, "normale")
    g.sortie("normal", R.vers_monde(no))
    partages = 0
    for e in MEL.get_material_expressions(m) if hasattr(MEL, "get_material_expressions") else []:
        if isinstance(e, unreal.MaterialExpressionTextureSample):
            e.set_editor_property("sampler_source", unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
            partages += 1
    for e in ECHANTILLONS:
        e.set_editor_property("sampler_source", unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
    ECHANTILLONS.clear()
    return fini(m)


# ------------------------------------------------------------------ pierre, bois, écorce (textures + mousse)
def maitre_tex():
    t = photos(K="mossy_rock", D="weathered_brown_planks")
    m, g = nouveau("M_MTex", two_sided=True)
    uv = g.uv() * g.sp("Zoom", 1.0)
    WP = repere(g).position()
    VN = X(g, g.n(unreal.MaterialExpressionVertexNormalWS))
    C = g.tex("TexC", t["DC"], "color", uv)
    N = g.tex("TexN", t["DN"], "normal", uv)
    R = X(g, g.n("TextureSampleParameter2D", parameter_name="TexR", texture=unreal.load_asset(t["DR"]), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS), "RGB")
    g.lie(uv, R.e, "UVs")
    vc = g.colsommet()
    base = C * g.vp("Teinte", (1, 1, 1)) * vc
    mo = g.tex("Mousse", t["KC"], "color", g.app(WP.x, WP.y) / 130.) * (.34, .36, .16)
    k = g.custom(BRUIT + """float2 p=WP.xy+WP.z*.7;
return saturate(smoothstep(.45,.85,N.z + (s.n(p*.021)-.5)*.9 + (s.n(p*.09)-.5)*.5) * M * 1.4) * smoothstep(.30,.55,s.n(p*.006+3)+M*.25);""", dict(WP=WP, N=VN, M=g.sp("Mousse", 0.)), 1, "mousse")
    base = g.lerp(base, mo, k)
    pl = pluie(g)
    g.sortie("base", base * g.lerp(1.0, .6, pl * g.sat(VN.z + .4)))
    arm = g.sp("Arm", 1.0)
    rug = g.sat(g.lerp(R.r, R.g_, arm) * g.sp("Rugosite", 1.0))
    g.sortie("rug", g.lerp(g.lerp(rug, .95, k), .15, pl * g.ss(.5, .95, VN.z)))
    g.sortie("ao", g.lerp(1.0, R.r, arm))
    g.sortie("specular", .3)
    g.sortie("normal", g.lerp(N, (0, 0, 1), k * .6))
    return fini(m)


def maitre_uni():
    m, g = nouveau("M_MUni", two_sided=True)
    c = g.vp("Couleur", (.5, .5, .5))
    g.sortie("base", c * g.colsommet())
    g.sortie("rug", g.sp("Rugosite", .8))
    g.sortie("metal", g.sp("Metal", 0.))
    WP = repere(g).position()
    fl = g.custom(BRUIT + "return .55+.9*s.n(WP.xy*.37+T*3.1)*s.n(WP.yz*.21-T*2.3)*2;", dict(WP=WP, T=temps(g)), 1, "braise")
    g.sortie("emis", c * g.sp("Eclat", 0.) * fl)
    return fini(m)


def maitre_flamme():
    m, g = nouveau("M_MFlamme", blend_mode=unreal.BlendMode.BLEND_ADDITIVE, shading_model=SMO.MSM_UNLIT, two_sided=True)
    R = repere(g)
    uv, T, WP = g.uv(), temps(g), R.position()
    a = g.custom(BRUIT + """float v=U.y; float n=s.n(float2(U.x*3+WP.x*.11, v*3-T*5.0+WP.y*.13))*.6+s.n(float2(U.x*8+WP.y*.07, v*7-T*9.0))*.4;
return saturate((n-.32)*2.4)*saturate(1-v*1.05)*saturate(1-abs(U.x-.5)*1.7);""", dict(U=uv, T=T, WP=WP), 1, "forme")
    g.sortie("emis", g.lerp((1.0, .18, .02), (1.0, .62, .15), a) * a * g.sp("Eclat", 22.))
    g.sortie("wpo", R.vers_monde(g.custom(BRUIT + "float k=U.y; return float3((s.n(float2(T*3+WP.x, WP.y*.1))-.5)*7, (s.n(float2(T*3.7, WP.x*.1+WP.y))-.5)*7, (s.n(float2(T*6,WP.x*.3))-.5)*9)*k;",
                                          dict(U=uv, T=T, WP=WP), 3, "danse")))
    return fini(m, "copies")


def maitre_vitre():
    m, g = nouveau("M_MVitre")
    g.sortie("base", (.012, .016, .018))
    g.sortie("rug", .04)
    g.sortie("specular", .6)
    WP = repere(g).position()
    k = g.custom(BRUIT + "return .55+.6*s.n(WP.xz*.03+WP.y*.02);", dict(WP=WP), 1, "rideau")
    g.sortie("emis", g.k_((1.0, .50, .16)) * k * nuit(g) * g.sp("Eclat", 3.))
    return fini(m)


# ------------------------------------------------------------------ végétation
# vu de loin, un arbre de près prend les mêmes plages que les lointains : vallons sombres, ombres des nuages, roux plus sourds
LOIN_COMMUN = """float ld=smoothstep(12000.0, 60000.0, length(CP-WP));
[branch] if(ld>0.0){ float2 pw=WP.xy;
 float3 cl=c*lerp(.48,1.12, smoothstep(.25,.75, s.n(pw*.000052+19)*.6+s.n(pw*.00018+8)*.4))*lerp(1.0,.55, s.nuage(pw));
 cl=lerp(cl, cl*float3(1.0,.80,.82), smoothstep(.45,.7, s.n(pw*.00034+31)));
 c=lerp(c, cl*.84, ld); }
"""
VENT = """float h=saturate(LP.z/H); float k=h*h;
float ph=WP.x*.0021+WP.y*.0017-T*1.1;
float r=.5+.5*sin(ph)*sin(ph*.41+1.3);
float3 o=float3(1,.4,0)*k*(1+9*r*r)*F*(1+1.6*P);
o+=float3(sin(T*2.3+WP.y*.017+WP.z*.011), cos(T*1.9+WP.x*.019), .5*sin(T*3.1+WP.x*.023+WP.z*.031))*h*F*1.6;
return o;"""


def vent(g, R, hauteur, force):
    lp = X(g, g.n(unreal.MaterialExpressionLocalPosition, local_origin=unreal.LocalPositionOrigin.INSTANCE))
    g.sortie("wpo", R.vers_monde(g.custom(VENT, dict(LP=lp, WP=R.position(), T=temps(g), H=g.k_(hauteur), F=g.k_(force), P=pluie(g)), 3, "vent")))


def maitre_feuillage():
    """Feuilles modelées des feuillus : couleur d'automne tirée de la teinte de l'arbre, variée par rameau et par feuille, couronne assombrie en bas."""
    m, g = nouveau("M_MFeuillage", shading_model=SMO.MSM_TWO_SIDED_FOLIAGE, two_sided=True)
    R = repere(g)
    vc = g.colsommet()
    ton = g.inst1(0, .5)
    c = g.custom(BRUIT + """float t=Ton;
float e=Esp;                                  // 0 érable, 1 bouleau, 2 chêne
if(e>1.5) t=lerp(.05, 1.0, smoothstep(.05,.95,Ton));
else if(e>.5) t=Ton*.62;
t += (V.g-.5)*.20 + (V.r-.5)*.14;
float3 c=s.pal(t);
if(e>1.5) c=lerp(c, float3(.17,.075,.022), .30)*.92;
if(e>.5 && e<1.5) c*=float3(1.15,1.15,1.0);
c*= (.72+.56*V.r) * lerp(.50, 1.08, saturate(V.b*1.4));
c*= .74+.48*frac(Ton*9.7);          // des arbres plus sombres que leurs voisins
""" + LOIN_COMMUN + """float n=1-smoothstep(.01,.05,abs(U.x-.5));
return c*(1+.30*n);""", dict(Ton=ton, Esp=g.sp("Espece", 0.), V=vc, U=g.uv(), WP=R.position(), CP=R.camera()), 3, "automne")
    pl = pluie(g)
    g.sortie("base", c * g.lerp(1.0, .75, pl))
    g.sortie("sss", c * g.sp("Travers", 1.5) * (1.0, .92, .45))
    g.sortie("rug", g.lerp(.52, .22, pl))
    g.sortie("specular", .28)
    vent(g, R, 1700., .7)
    return fini(m)


def maitre_aiguille():
    t = photos(D="weathered_brown_planks")
    m, g = nouveau("M_MAiguille", shading_model=SMO.MSM_TWO_SIDED_FOLIAGE, two_sided=True)
    R = repere(g)
    C = g.tex("TexC", t["DC"], "color", g.uv())
    ton = g.inst1(0, .5)
    c = C * g.lerp((.50, .66, .60), (1.02, .92, .58), g.ss(.35, .95, ton)) * g.sp("Clair", 1.0)
    c = g.custom("float l=dot(C, float3(.3,.59,.11)); return lerp(C, l*float3(.95,1.0,.72), .45)*.74;", dict(C=c), 3, "eteint")
    c = g.custom(BRUIT + "float3 c=C;\n" + LOIN_COMMUN + "return c;", dict(C=c, WP=R.position(), CP=R.camera()), 3, "loin_res")
    pl = pluie(g)
    g.sortie("base", c * g.lerp(1.0, .75, pl))
    g.sortie("sss", c * (1.1, 1.1, .55) * g.sp("Travers", .6))
    g.sortie("rug", g.lerp(.62, .25, pl))
    g.sortie("specular", .22)
    vent(g, R, 1700., .55)
    return fini(m)


def maitre_plante():
    """Fougères et buissons photographiés ; couleur de sommet R à 0 : plante roussie par l'automne."""
    t = photos(D="weathered_brown_planks")
    m, g = nouveau("M_MPlante", shading_model=SMO.MSM_TWO_SIDED_FOLIAGE, two_sided=True)
    C = g.tex("TexC", t["DC"], "color", g.uv())
    vc = g.colsommet()
    ton = g.inst1(0, .5)
    vert = C * g.lerp((.66, .70, .46), (1.22, .88, .36), g.ss(.18, .62, ton))          # olive, puis jaunissant
    roux = g.custom("float l=dot(C, float3(.3,.59,.11)); return l*lerp(float3(2.6,1.05,.22), float3(3.0,2.0,.30), smoothstep(.3,.7,T));", dict(C=C, T=ton), 3, "roux")
    vert = g.custom("float l=dot(C, float3(.3,.59,.11)); return lerp(C, l*float3(1.28,1.02,.42), .62);", dict(C=vert), 3, "olive")
    c = g.lerp(roux, vert, vc.r) * g.sp("Clair", 1.0)
    # fin de saison : une plante sur trois est brune et sèche
    c = g.lerp(c, g.custom("float l=dot(C, float3(.3,.59,.11)); return l*float3(1.55,.86,.40);", dict(C=C), 3, "sec"), g.ss(.50, .62, ton))
    pl = pluie(g)
    g.sortie("base", c * g.lerp(1.0, .75, pl))
    g.sortie("sss", c * (1.35, 1.2, .45))
    g.sortie("rug", g.lerp(.6, .25, pl))
    g.sortie("specular", .25)
    vent(g, repere(g), 90., .8)
    return fini(m)


def maitre_herbe():
    m, g = nouveau("M_MHerbe", shading_model=SMO.MSM_TWO_SIDED_FOLIAGE, two_sided=True)
    vc = g.colsommet()
    R = repere(g)
    WP = R.position()
    ton = g.inst1(0, .5)
    k = g.custom(BRUIT + """float2 p=WP.xy;
float3 c=lerp(float3(.82,.76,.52), float3(1.18,.92,.60), smoothstep(.34,.66,s.n(p*.00115)*.6+s.n(p*.0067+3)*.4));
c=lerp(c, float3(.82,.55,.40), smoothstep(.52,.72,s.n(p*.0031+9)*.65+s.n(p*.022)*.35));          // les mêmes plages brunes que le sol
return c*(.72+.55*T)*(.80+.40*s.n(p*.011+5));""", dict(WP=WP, T=ton), 3, "ton")
    c = vc * k
    pl = pluie(g)
    g.sortie("base", c * g.lerp(1.0, .75, pl))
    g.sortie("sss", c * 1.7)
    g.sortie("rug", g.lerp(.75, .3, pl))
    g.sortie("specular", .2)
    vent(g, R, 80., 1.3)
    return fini(m)


def maitre_loin():
    """Arbres lointains (quelques dizaines de triangles) : mêmes couleurs que de près, creux de la couronne par la couleur de sommet."""
    m, g = nouveau("M_MLoin", two_sided=True)
    vc = g.colsommet()
    ton = g.inst1(0, .5)
    R = repere(g)
    WP, CP = R.position(), R.camera()
    c = g.custom(BRUIT + """float t=Ton+(V.r-.5)*.22;
float3 c=lerp(s.pal(t), float3(.022,.042,.026)*(.8+.6*Ton), saturate(Res));
if(Res>1.5) c=float3(.118,.092,.078)*(.7+.6*Ton);
c*=.87+.26*frac(Ton*9.7);
c=max(lerp(dot(c, float3(.3,.59,.11)).xxx, c, 1.14), 0)*.56;
float2 p=WP.xy;
c*=lerp(.66,1.16, s.n(p*.000052+19)*.6+s.n(p*.00018+8)*.4);          // les mêmes plages que le couvert peint
c*=lerp(1.0, .48, s.nuage(p)*smoothstep(25000.0, 60000.0, length(CP-WP)));
c*=lerp(.30, 1.12, saturate(V.g*1.15));
float n=s.n(WP.xy*.012+WP.z*.017)*.6+s.n(WP.xy*.043-WP.z*.037)*.4;
c*=lerp(.76,1.26,n);
c=lerp(c, float3(.035,.028,.022), V.b);
return lerp(c, float3(.040,.066,.125), smoothstep(60000.0, 420000.0, length(CP-WP))*.66);""", dict(Ton=ton, Res=g.sp("Sapin", 0.), V=vc, WP=WP, CP=CP), 3, "loin")
    g.sortie("base", c)
    g.sortie("rug", .95)
    g.sortie("specular", .05)
    return fini(m)


# ------------------------------------------------------------------ les eaux
def eau_slw(g, diffusion, absorption):
    entrees = ((g.vp("Diffusion", diffusion), "Scattering Coefficients"), (g.vp("Absorption", absorption), "Absorption Coefficients"), (g.sp("PhaseG", .3), "Phase G"))
    so = g.n(unreal.MaterialExpressionSingleLayerWaterMaterialOutput)      # après ses entrées : sans elles, toute recompilation échoue
    for x, q in entrees:
        if not any(MEL.connect_material_expressions(x.e, x.o, so, z) for z in (q, q.replace(" ", ""))):
            log("entrée d'eau refusée :", q)


def maitre_lac():
    """Le lac : eau noire et calme qui reflète les crêtes, risées par plaques, ronds de poissons, pluie."""
    m, g = nouveau("M_MLac", tangent_space_normal=False)
    R = repere(g)
    WP, T, CP = R.position(), temps(g), R.camera()
    pl = pluie(g)
    N = g.custom(BRUIT + """float2 p=WP.xy*.01; float d=length(CP-WP);
float risee=smoothstep(.50,.72,s.n(p*.011+float2(T*.011,0))*.65+s.n(p*.037-float2(0,T*.017))*.35);
float2 n=s.g(p*.55+float2(T*.11,T*.07))*.0035 + s.g(p*1.9+float2(-T*.23,T*.19))*.0022*saturate(1-d/6000.0);
n+=(s.g(p*2.6+float2(T*.9,T*.4))*.016+s.g(p*6.1-float2(T*1.1,0))*.009)*risee*saturate(1-d/9000.0);
// ronds : un poisson de temps en temps
{ float2 c=floor(p/14.0); float h=s.h(c+floor(T/5.0)); if(h>.93){ float2 o=p-(c+.3+.4*s.h2(c))*14.0; float f=frac(T/5.0); float r=length(o); float w=r-f*4.0; n+=o/(r+.01)*sin(w*14.0)*exp(-abs(w)*3.0)*(1-f)*.05; } }
if(P>.01){ for(int k=0;k<2;k++){ float2 c=floor(p/.45+k*.5); float2 o=frac(p/.45+k*.5)-.5; float h=s.h(c+k*7); float f=frac(T*1.3+h); float dd=length(o)-f*.5; n+=normalize(o+1e-4)*sin(dd*40)*exp(-abs(dd)*22)*(1-f)*.22*P*saturate(1-d/3500.0); }
 n+=s.g(p*1.3+T*.6)*.02*P; }
return normalize(float3(-n,1));""", dict(WP=WP, T=T, CP=CP, P=pl), 3, "rides")
    g.sortie("base", (.004, .006, .005))
    g.sortie("rug", g.lerp(.012, .06, pl))
    g.sortie("specular", .5)
    g.sortie("metal", 0.)
    g.sortie("normal", R.vers_monde(N))
    g.sortie("opacite", g.k_(0.))
    eau_slw(g, (.00024, .00030, .00030), (.0160, .0105, .0115))
    m.set_editor_property("shading_model", SMO.MSM_SINGLE_LAYER_WATER)
    return fini(m)


# hachage entier, exact : avec le hachage à virgule, deux pixels voisins ne tiraient pas le même nombre pour le même nœud loin le long du courant,
# et la pente du bruit sautait le long de lignes régulières, bien visibles sur l'eau calme
BRUIT_EXACT = BRUIT.replace("float h(float2 p){p=frac(p*float2(.1031,.1030)); p+=dot(p,p.yx+33.33); return frac((p.x+p.y)*p.y);}",
                            "float h(float2 p){uint2 q=uint2(int2(floor(p+.5))); uint m=(q.x*1597334673u)^(q.y*3812015801u); m*=1597334673u; return float(m>>8)*(1.0/16777216.0);}")


def maitre_riviere():
    """Torrent : eau claire qui file sur les galets, remous et écume dans les passages raides et près des bords. UV : travers et long, en m/10."""
    m, g = nouveau("M_MRiviere", tangent_space_normal=False)
    R = repere(g)                                           # les rides tournent avec le quartier
    WP, T, CP, U = R.position(), temps(g), R.camera(), g.uv()
    vc = g.colsommet()
    pl = pluie(g)
    # UV en mètres ; l'import FBX retourne v : la distance le long du courant est 1 - U.y
    r = g.custom(BRUIT_EXACT + """float2 q=float2(U.x, 1.0-U.y);
float pot=V.r;
float v=1.35;          // constante : une vitesse qui suit une couleur de sommet dessine ses courbes de niveau dès que T grandit
float2 def=float2(s.n(q*1.7+float2(0,-T*1.6)), s.n(q*1.7+float2(5.2,-T*1.6)))-.5;          // l'eau tourbillonne
// écume en bouillons : des cellules rondes (distance au plus proche germe), à deux tailles, emportées par le courant
float mo=0;
for(int k=0;k<2;k++){
 float2 p=(q+float2(0,-T*v*(k==0?0.9:1.25))+def*.45)*(k==0?5.5:13.0);
 float2 ic=floor(p), f=frac(p); float d=9;
 for(int y=-1;y<=1;y++) for(int x=-1;x<=1;x++){ float2 o=float2(x,y); float2 c=o+s.h2(ic+o+k*31)-f; d=min(d,dot(c,c)); }
 mo+=(1-smoothstep(.04,.42,d))*(k==0?0.62:0.45);
}
float nappe=s.n((q+float2(0,-T*v))*float2(1.8,1.1)+def)*.6+s.n((q+float2(0,-T*v*1.4))*float2(5.0,3.4))*.4;
// au-delà de 0,42 l'écume ne s'épaissit plus : sous des ressauts serrés, elle couvrait toute l'eau d'une nappe blanche unie
float mousse=smoothstep(.52,1.0, min(pot,.42)*1.15 + (mo-.55)*.75 + (nappe-.55)*.9)*smoothstep(.06,.30,pot);
float e=saturate(mo*.6+nappe*.6);
// rides : longues dans le sens du courant, plus fortes en eau vive ; vagues stationnaires sous les ressauts
float2 n=s.g(float2(q.x*3.4, q.y*1.3-T*v*1.6)+def)*.042*(1+2.2*pot) + s.g(float2(q.x*6.7, q.y*4.1-T*v*4.6)+def*2.0)*.024*(1+2.4*pot)
 + s.g(float2(q.x*15.0, q.y*13.0-T*v*13.0))*.011*saturate(1-length(CP-WP)/3000.0);
n.y+=sin((q.y + (s.n(q*2.3)-.5)*.5)*21.0)*.11*smoothstep(.1,.5,pot)*(1-mousse);
n+=s.g(q*9.0+float2(0,-T*v*9.0))*.09*mousse;          // le relief de l'écume
n+=(s.g(float2(q.x*2.2, q.y*1.6-T*v*1.9)+def)*.065 + s.g(float2(q.x*5.3, q.y*3.7-T*v*3.3)-def)*.03)*V.b;          // devant le moulin : des rides qui accrochent le ciel
return float4(-n, mousse, e);""", dict(WP=WP, T=T, CP=CP, U=U, V=vc), 4, "courant")
    g.sortie("base", g.lerp((.008, .010, .009), (.42, .46, .46), r.b) * g.lerp(1.0, g.lerp(.55, 1.22, r.a), r.b))
    g.sortie("rug", g.lerp(.025, .75, r.b))
    g.sortie("specular", g.lerp(.45, .2, r.b))
    g.sortie("metal", 0.)
    g.sortie("normal", R.vers_monde(g.custom("return normalize(float3(N, 1));", dict(N=r.rg), 3, "normale")))
    g.sortie("opacite", r.b * .96)          # sans cela l'entrée vaut 1 : l'eau reste opaque et le lit ne se voit pas
    # claire, à peine ambrée ; les fosses sont sombres. V.b (devant le moulin) : une eau profonde, vert-brun, qui se voit en plein soleil
    entrees = ((g.lerp(g.vp("Diffusion", (.000035, .000050, .000045)), (.00020, .00024, .00018), vc.b), "Scattering Coefficients"),
               (g.lerp(g.vp("Absorption", (.0058, .0046, .0070)), (.027, .022, .031), vc.b), "Absorption Coefficients"), (g.sp("PhaseG", .3), "Phase G"))
    so = g.n(unreal.MaterialExpressionSingleLayerWaterMaterialOutput)      # après ses entrées, comme dans eau_slw
    for x, q in entrees:
        if not any(MEL.connect_material_expressions(x.e, x.o, so, z) for z in (q, q.replace(" ", ""))):
            log("entrée d'eau refusée :", q)
    m.set_editor_property("shading_model", SMO.MSM_SINGLE_LAYER_WATER)
    return fini(m)


def maitre_chute():
    """La cascade : voiles en filets blancs qui accélèrent en tombant, coulées écumantes sur les bancs.
    UV : en travers et le long depuis le haut du voile (m) ; couleur R : cœur du filet, V : écume, B : coulée à plat."""
    m, g = nouveau("M_MChute", blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, two_sided=True)
    m.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    U, T = g.uv(), temps(g)
    vc = g.colsommet()
    k = g.custom(BRUIT + """float u=U.x, d=max(1.0-U.y, 0.0);
float tombe=sqrt(d*0.55+0.12)*3.0-T*2.3;          // temps de chute : l'eau accélère
float f=lerp(tombe, d*1.3-T*1.6, V.b);
float a=s.n(float2(u*6.5, f*1.7))*.50+s.n(float2(u*17.0, f*4.0))*.32+s.n(float2(u*43.0, f*9.0))*.18;
float b=s.n(float2(u*2.3+11.0, f*0.9-T*.2));
float bord=smoothstep(0.0,.55,V.r);
float al=saturate((a*.85+b*.55-.56)*2.7+.22+V.g*.45)*bord;
al=max(al, V.g*smoothstep(.34,.66,a)*smoothstep(0.0,.3,V.r));
al=lerp(al, al*.72+.14*bord, V.b);
al*=lerp(1.0, smoothstep(.42,.66, s.n(float2(u*11.0, f*1.3))*.7+s.n(float2(u*29.0, f*5.0))*.3), Trous);          // des filets séparés, des gouttes
return float2(saturate(al), saturate(a*1.15+V.g*.3));""", dict(U=U, T=T, V=vc, Trous=g.sp("Trous", 0.)), 2, "filets")
    g.sortie("base", g.lerp((.42, .50, .54), (.94, .96, .97), k.g_))
    g.sortie("opacite", k.r * g.sp("Opacite", .95))
    g.sortie("rug", .4)
    g.sortie("specular", .35)
    g.sortie("emis", g.k_((.55, .65, .75)) * k.r * g.lerp(1.0, .04, nuit(g)) * g.sp("Lueur", .28))
    return fini(m, "copies")


def maitre_mousse():
    """L'eau blanche des ressauts : des bouillons ronds, emportés par le courant, troués, plus denses au cœur."""
    m, g = nouveau("M_MMousse", blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, two_sided=True)
    m.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    U, T, vc, WP = g.uv(), temps(g), g.colsommet(), repere(g).position()
    k = g.custom(BRUIT + """float2 q=float2(U.x, 1.0-U.y);
float2 def=float2(s.n(WP.xy*.043+float2(0,T*1.7)), s.n(WP.xy*.043+float2(5.0,-T*1.3)))-.5;
float mo=0;
for(int i=0;i<2;i++){
 float2 p=(q+float2(0,-T*(.9+.5*i))+def*.22)*(i==0?9.0:21.0);
 float2 ic=floor(p), f=frac(p); float d=9;
 for(int y=-1;y<=1;y++) for(int x=-1;x<=1;x++){ float2 o=float2(x,y); float2 c=o+s.h2(ic+o+i*17)-f; d=min(d,dot(c,c)); }
 mo+=(1-smoothstep(.03,.5,d))*(i==0?.6:.45);
}
float nappe=s.n(WP.xy*.031+def*2.0+float2(T*.7,0));
float al=smoothstep(.55,1.05, mo*.75+nappe*.45+V.r*.55+V.g*.25-.25)*smoothstep(.05,.45,V.r);
return float2(saturate(al), saturate(mo));""", dict(U=U, T=T, V=vc, WP=WP), 2, "bouillons")
    g.sortie("base", g.lerp((.30, .35, .35), (.80, .84, .84), k.g_))
    g.sortie("opacite", k.r * .92)
    g.sortie("rug", .55)
    g.sortie("specular", .3)
    g.sortie("emis", g.k_((.55, .65, .72)) * k.r * g.lerp(1.0, .04, nuit(g)) * .03)
    return fini(m, "copies")


def maitre_embrun():
    """Embruns de la cascade : disques doux (posés et animés par le greffon), face à la caméra."""
    m, g = nouveau("M_MEmbrun", blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, shading_model=SMO.MSM_UNLIT, two_sided=True)
    U = g.uv()
    a = g.custom(BRUIT + "float2 c=U-.5; float d=length(c)*2; return saturate(1-d)*saturate(1-d)*(.5+.8*s.n(U*5+T*.3+R*9));",
                 dict(U=U, T=temps(g), R=X(g, g.n(unreal.MaterialExpressionPerInstanceRandom))), 1, "rond")
    df = g.n(unreal.MaterialExpressionDepthFade, fade_distance_default=120.)
    g.sortie("opacite", a * g.sp("Opacite", .095) * X(g, df))
    g.sortie("emis", g.lerp((.62, .70, .80), (.03, .045, .08), nuit(g)) * g.sp("Lueur", 1.3))
    return fini(m, "copies")


def maitre_morte():
    """Feuilles tombées : couleur par feuille (sommet), taches brunes, nervures, bord sec."""
    m, g = nouveau("M_MMorte", shading_model=SMO.MSM_TWO_SIDED_FOLIAGE, two_sided=True)
    vc, U, WP = g.colsommet(), g.uv(), repere(g).position()
    k = g.custom(BRUIT + """float2 p=WP.xy+WP.z*.3;
float tache=smoothstep(.42,.72, s.n(p*.55)*.6+s.n(p*1.9)*.4);
float2 u=float2(U.x-.5, U.y);
float nerf=1-smoothstep(.004,.022, min(abs(u.x), abs(frac(u.y*5.0-abs(u.x)*4.5)-.5)*.11));
float bord=saturate((abs(u.x)*2.2-.35)+(u.y-.75)*1.5);
return float3(tache, nerf, bord);""", dict(WP=WP, U=U), 3, "feuille")
    c = g.lerp(vc, vc * (.38, .30, .25), k.r * .75)
    c = g.lerp(c, c * (1.55, 1.45, 1.25), k.g_ * .6)
    c = g.lerp(c, c * (.55, .46, .40), k.b * .6) * g.sp("Clair", 1.0)
    pl = pluie(g)
    g.sortie("base", c * g.lerp(1.0, .62, pl))
    g.sortie("sss", c * (1.1, .8, .35))
    g.sortie("rug", g.lerp(g.lerp(.62, .92, k.r), .22, pl))
    g.sortie("specular", .22)
    return fini(m)


def maitre_fumee():
    """Fumée des cheminées : disques doux et grumeleux, face à la caméra ; l'opacité de chaque bouffée vient de la copie."""
    m, g = nouveau("M_MFumee", blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, shading_model=SMO.MSM_UNLIT, two_sided=True)
    U = g.uv()
    R = X(g, g.n(unreal.MaterialExpressionPerInstanceRandom))
    a = g.custom(BRUIT + "float2 c=U-.5; float d=length(c)*2; float n=s.n(U*4+R*19+T*.12)*.6+s.n(U*11+R*7-T*.2)*.4; return saturate((1-d)*1.6-.15)*saturate(n*1.9-.35);",
                 dict(U=U, T=temps(g), R=R), 1, "volute")
    df = g.n(unreal.MaterialExpressionDepthFade, fade_distance_default=60.)
    op = g.n(unreal.MaterialExpressionPerInstanceCustomData, const_default_value=0.0, data_index=0)
    g.sortie("opacite", a * X(g, op) * g.sp("Opacite", .30) * X(g, df))
    g.sortie("emis", g.lerp((.60, .62, .66), (.016, .020, .032), nuit(g)) * g.sp("Lueur", 1.0))
    return fini(m, "copies")


MAITRES = dict(mousse=("M_MMousse", maitre_mousse), morte=("M_MMorte", maitre_morte), fumee=("M_MFumee", maitre_fumee), sol=("M_MSol", maitre_sol), tex=("M_MTex", maitre_tex), uni=("M_MUni", maitre_uni), flamme=("M_MFlamme", maitre_flamme), vitre=("M_MVitre", maitre_vitre),
               feuillage=("M_MFeuillage", maitre_feuillage), aiguille=("M_MAiguille", maitre_aiguille), plante=("M_MPlante", maitre_plante), herbe=("M_MHerbe", maitre_herbe),
               loin=("M_MLoin", maitre_loin), lac=("M_MLac", maitre_lac), riviere=("M_MRiviere", maitre_riviere), chute=("M_MChute", maitre_chute), embrun=("M_MEmbrun", maitre_embrun))
GENRES = dict(fougere="plante", buisson="plante", roche="tex", ecorce="tex")


def materiaux():
    R = {}
    forcer = ENV.get("VC_FORCER_MAT", "")
    for genre, (nom, f) in MAITRES.items():
        ch = f"{MAT}/{nom}"
        R[genre] = f() if forcer == "1" or nom in forcer.split(",") or not EAL.does_asset_exist(ch) else unreal.load_asset(ch)
    if ECHECS:
        log("échecs du graphe :", ECHECS[-20:])
    L = json.load(open(UE / "matieres.json", encoding="utf-8"))["matieres"]
    L["mt_embrun"] = dict(genre="embrun")
    L["mt_fumee"] = dict(genre="fumee")
    f = DATA / "montagne.json"
    sol = reglages_sol(json.load(open(f, encoding="utf-8")).get("matiere_sol", {}) if f.exists() else {})
    for n, d in L.items():
        ch = f"{MAT}/MI_{n}"
        mi = unreal.load_asset(ch) if EAL.does_asset_exist(ch) else AT.create_asset(f"MI_{n}", MAT, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        ge = GENRES.get(d["genre"], d["genre"])
        MEL.set_material_instance_parent(mi, R[ge])
        S = lambda k, v: MEL.set_material_instance_scalar_parameter_value(mi, k, float(v))
        V = lambda k, v: MEL.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*[float(q) for q in v[:3]], 1.))

        def tex(q, f):
            a = texture(f, q)
            a and MEL.set_material_instance_texture_parameter_value(mi, "Tex" + q, unreal.load_asset(a))
        if ge == "tex":
            for q in ("C", "N", "R"):
                f = d["im"].get(q)
                if f and Path(f).exists():
                    tex(q, f)
            V("Teinte", d.get("teinte", (1, 1, 1))), S("Zoom", d.get("zoom", 1)), S("Mousse", d.get("mousse", 0)), S("Rugosite", d.get("rug", 1)), S("Arm", 1 if d.get("arm", True) else 0)
        elif ge == "sol":
            for k, v in sol.items():
                V(k, v)
        elif ge in ("aiguille", "plante"):
            tex("C", d["im"]["C"])
        elif ge == "chute":
            for k, p_ in (("opacite", "Opacite"), ("lueur", "Lueur"), ("trous", "Trous")):
                if k in d:
                    S(p_, d[k])
        elif ge == "morte":
            S("Clair", d.get("clair", 1.0))
        elif ge == "uni":
            V("Couleur", d["c"]), S("Rugosite", d["rug"]), S("Metal", d["metal"]), S("Eclat", d["emis"])
        elif ge == "feuillage":
            S("Espece", dict(erable=0, bouleau=1, chene=2)[d["espece"]])
        elif ge == "loin":
            S("Sapin", dict(feuillu=0, sapin=1, nu=2)[d["espece"]])
        MEL.update_material_instance(mi)
        EAL.save_loaded_asset(mi)
    log(len(L), "instances de matériaux")


# ------------------------------------------------------------------ maillages
ARBRES = ("mt_sapin", "mt_pin", "mt_feuillu", "mt_jeune", "mt_chandelle")
SOLIDES = ("mt_sol_", "mt_cabane", "mt_moulin", "mt_chapelle", "mt_pont", "mt_ponton", "mt_cloture", "mt_garde", "mt_banc", "mt_panneau", "mt_bloc", "mt_paroi_a", "mt_paroi_b",
           "mt_paroi_c", "mt_souche", "mt_tronc", "mt_meule", "mt_foyer", "mt_caillou_b", "mt_roc", "mt_parm", "mt_stele", "mt_palis")
COUVERT = ("mt_touffe", "mt_herbe", "mt_fleurs", "mt_jonc", "mt_feuilles", "mt_fougere", "mt_litiere", "mt_arbuste")


def maillages():
    src = (RACINE / "unreal" / "scripts" / "importer.py").read_text(encoding="utf-8")
    esp = {"unreal": unreal}
    exec(src[src.index("def options_fbx"):src.index("def norm(")], esp)
    if EAL.does_asset_exist(f"{SM}/SM_mt_eau_torrent") and not (UE / "fbx" / "mt_eau_torrent.fbx").exists():          # remplacé par des tronçons
        EAL.delete_asset(f"{SM}/SM_mt_eau_torrent")
    marque = UE / "importes.json"
    vus = json.load(open(marque)) if marque.exists() else {}
    seuls = [q for q in ENV.get("VC_MONTAGNE_MAILLES", "").split(",") if q]
    fs = []
    for f in sorted((UE / "fbx").glob("*.fbx"), key=lambda f: f.stat().st_size):
        sig = [f.stat().st_size, int(f.stat().st_mtime)]
        if f.stem.startswith("mt_eau"):
            sig.append("uv32")          # réglage ajouté : les eaux importées avant sont reprises
        if (f.stem.startswith(tuple(seuls))) if seuls else (vus.get(f.stem) != sig or not EAL.does_asset_exist(f"{SM}/SM_{f.stem}")):
            fs.append((f, sig))
    log(len(fs), "maillages à importer")
    for i in range(0, len(fs), 10):
        L = []
        for f, _ in fs[i:i + 10]:
            if EAL.does_asset_exist(f"{SM}/SM_{f.stem}"):
                if f.stem.startswith(("mt_sol_", "mt_eau")) and f.stem != "mt_eau_torrent":
                    esp["import_fbx_propre"](f"{SM}/SM_{f.stem}")          # dans le niveau : réimportés en place
                else:
                    EAL.delete_asset(f"{SM}/SM_{f.stem}")
            t = unreal.AssetImportTask()
            for k, v in dict(filename=str(f), destination_path=SM, destination_name="SM_" + f.stem, automated=True, save=False, replace_existing=True, replace_existing_settings=True,
                             factory=unreal.FbxFactory(), options=esp["options_fbx"]()).items():
                setattr(t, k, v)
            L.append(t)
        AT.import_asset_tasks(L)
        for f, sig in fs[i:i + 10]:
            if regle_maillage(f.stem):
                vus[f.stem] = sig
        json.dump(vus, open(marque, "w"))
        unreal.SystemLibrary.collect_garbage()
        log("importés :", min(i + 10, len(fs)), "/", len(fs))


def regle_maillage(n):
    m = unreal.load_asset(f"{SM}/SM_{n}")
    if not isinstance(m, unreal.StaticMesh):
        log("maillage absent :", n)
        return False
    muet = unreal.PropertyAccessChangeNotifyMode.NEVER
    neufs = []
    for s in m.get_editor_property("static_materials"):
        k = str(s.get_editor_property("imported_material_slot_name") or s.get_editor_property("material_slot_name"))
        a = unreal.load_asset(f"{MAT}/MI_{k}") if EAL.does_asset_exist(f"{MAT}/MI_{k}") else None
        if a:
            s.set_editor_property("material_interface", a)
        else:
            log("matière absente :", n, k)
        neufs.append(s)
    m.set_editor_property("static_materials", neufs, muet)
    b = m.get_editor_property("body_setup")
    if b:
        b.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE if n.startswith(SOLIDES) else unreal.CollisionTraceFlag.CTF_USE_DEFAULT, muet)
    if n.startswith("mt_eau"):
        # la distance le long du courant atteint des centaines de mètres : en 16 bits elle saute de 50 cm, et l'eau se raie de barres blanches
        sms = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)          # absent d'un commandlet
        bs = sms.get_lod_build_settings(m, 0)
        bs.set_editor_property("use_full_precision_u_vs", True)
        sms.set_lod_build_settings(m, 0, bs)
    ns = m.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", not n.startswith(("mt_eau", "mt_flammes", "mt_flume")))
    if n.startswith(ARBRES + COUVERT):
        try:
            ns.set_editor_property("shape_preservation", unreal.NaniteShapePreservation.VOXELIZE if n.startswith(ARBRES) else unreal.NaniteShapePreservation.PRESERVE_AREA)
        except Exception as e:
            log("forme non gardée", n, str(e)[:60])
    t = m.get_num_triangles(0)
    ns.set_editor_property("fallback_target", unreal.NaniteFallbackTarget.PERCENT_TRIANGLES)
    # le repli sert aux collisions du sol et des murs, et au lancer de rayons (lumière) : entier pour ce qu'on touche, léger pour les arbres
    ns.set_editor_property("fallback_percent_triangles", 1. if n.startswith(SOLIDES) and t < 200000 else min(1., 24000 / max(1, t)) if n.startswith(ARBRES) else min(1., 6000 / max(1, t)))
    m.set_editor_property("nanite_settings", ns)
    EAL.save_loaded_asset(m)
    return True


def sons():
    fs = sorted((UE / "sons").glob("*.wav"))
    L = []
    for f in fs:
        t = unreal.AssetImportTask()
        for k, v in dict(filename=str(f), destination_path=JEU + "/Sons", destination_name=f.stem, automated=True, save=True, replace_existing=True).items():
            setattr(t, k, v)
        L.append(t)
    AT.import_asset_tasks(L)
    log(len(L), "sons")


# ------------------------------------------------------------------ niveau : le terrain, les eaux, le ciel ; le reste est posé par VCMontagne
def niveau():
    import ciel
    les, eas = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem), unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    ch = f"{JEU}/L_Montagne"
    if EAL.does_asset_exist(ch):
        les.load_level(ch)
        for a in eas.get_all_level_actors():
            if not isinstance(a, (unreal.WorldSettings, unreal.Brush)):
                a.destroy_actor()
    else:
        les.new_level(ch, False)
    ciel.applique_jour({"square": dict(soleil_elevation_deg=32, soleil_azimut_deg=140)})
    for a in eas.get_all_level_actors():
        if isinstance(a, unreal.VolumetricCloud):
            ciel.regle(a.get_component_by_class(unreal.VolumetricCloudComponent), layer_bottom_altitude=2.2, layer_height=3.5)
        if isinstance(a, unreal.ExponentialHeightFog):
            ciel.regle(a.get_component_by_class(unreal.ExponentialHeightFogComponent), fog_density=.0006, fog_height_falloff=.07, start_distance=15000., volumetric_fog=True, enable_volumetric_fog=True,
                       volumetric_fog_distance=16000., volumetric_fog_scattering_distribution=.6)
        if isinstance(a, unreal.SkyAtmosphere):
            c = a.get_component_by_class(unreal.SkyAtmosphereComponent)
            ciel.regle(c, aerial_pespective_view_distance_scale=2.2)
    et = ciel.acteur(unreal.StaticMeshActor, "CielEtoile", (0, 0, 0))
    c = et.get_component_by_class(unreal.StaticMeshComponent)
    c.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Sphere.Sphere"))
    et.set_actor_scale3d(unreal.Vector(40000., 40000., 40000.))
    c.set_material(0, unreal.load_asset("/Game/Ville/Materiaux/M_CielEtoile"))
    ciel.regle(c, cast_shadow=False, mobility=unreal.ComponentMobility.MOVABLE, affect_dynamic_indirect_lighting=False, visible_in_ray_tracing=False, visible_in_real_time_sky_captures=False, generate_overlap_events=False)
    c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    n = 0
    for f in sorted((UE / "fbx").glob("*.fbx")):
        if not f.stem.startswith(("mt_sol_", "mt_eau")):
            continue
        m = unreal.load_asset(f"{SM}/SM_{f.stem}")
        if not m:
            log("absent du niveau :", f.stem)
            continue
        a = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
        a.set_actor_label(f.stem), a.set_folder_path("Montagne")
        c = a.get_component_by_class(unreal.StaticMeshComponent)
        c.set_static_mesh(m)
        ciel.regle(c, mobility=unreal.ComponentMobility.STATIC)
        if f.stem.startswith("mt_eau"):
            c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            ciel.regle(c, cast_shadow=False, affect_distance_field_lighting=False, visible_in_ray_tracing=False)
        elif f.stem.startswith("mt_sol_c"):
            c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        n += 1
    n += alentours(eas)
    q = json.load(open(DATA / "montagne.json", encoding="utf-8"))["depart"]
    ps = eas.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(q["p"][0] * 100, -q["p"][1] * 100, q["p"][2] * 100), unreal.Rotator(0, 0, -q["cap"]))
    ps.set_actor_label("Depart")
    w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    ciel.regle(w.get_world_settings(), kill_z=-8000.)
    les.save_current_level()
    log("niveau enregistré,", n, "maillages")


def alentours(eas, rayon=4500.0):
    """Le relief et l'eau de la grande carte autour du quartier, à leur place : au-delà de son sol, c'est eux qui portent la forêt lointaine.
    -> nombre de maillages posés (0 si la grande carte n'est pas là)."""
    import ciel
    man, zones = RACINE / "out/carte/socle/manifeste.json", RACINE / "unreal/VieuxCarre/Data/zones.json"
    if not man.exists() or not zones.exists():
        return 0
    man, z = json.load(open(man, encoding="utf-8")), json.load(open(zones, encoding="utf-8"))["zones"].get("montagne")
    if not z:
        return 0
    R, n = man["repere"], 0
    c, s = math.cos(-R["theta"]), math.sin(-R["theta"])
    place = unreal.Transform(unreal.Vector(100 * z["u"], -100 * z["v"], 100 * z["z"]), unreal.Rotator(roll=0, pitch=0, yaw=-z["cap"]), unreal.Vector(1, 1, 1))
    milieu = (z["emprise"][2] / 2, z["emprise"][3] / 2)
    for ident, b in man["blocs"].items():
        x0, y0, x1, y1 = b["boite"]
        dx, dy = x0 - R["c_carte"][0], y0 - R["c_carte"][1]
        u, v = R["c_ville"][0] + c * dx - s * dy, R["c_ville"][1] + s * dx + c * dy
        ici = place.inverse_transform_location(unreal.Vector(100 * u, -100 * v, 0))
        if math.hypot(ici.x / 100 - milieu[0], -ici.y / 100 - milieu[1]) > rayon:
            continue
        for partie in ("terrain", "eau"):
            ch = f"/Game/Monde/Maillages/Blocs/SM_{partie}_{ident.replace('-', 'm')}"
            m = unreal.load_asset(ch) if partie in b["empreintes"] and EAL.does_asset_exist(ch) else None
            if not m:
                continue
            a = eas.spawn_actor_from_class(unreal.StaticMeshActor, ici, unreal.Rotator(roll=0, pitch=0, yaw=math.degrees(R["theta"]) + z["cap"]))
            a.set_actor_label(f"alentours_{partie}_{ident}"), a.set_folder_path("Alentours")
            comp = a.get_component_by_class(unreal.StaticMeshComponent)
            comp.set_static_mesh(m)
            ciel.regle(comp, mobility=unreal.ComponentMobility.STATIC)
            if partie == "terrain":
                comp.set_material(0, unreal.load_asset("/Game/Monde/Materiaux/M_SocleSol"))
            else:
                comp.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
                for k, nom in enumerate(comp.get_material_slot_names()):
                    mm = unreal.load_asset("/Game/Monde/Materiaux/M_SocleEau_" + str(nom).split(".")[0].replace("socle_eau_", ""))
                    if mm:
                        comp.set_material(k, mm)
            n += 1
    return n


if __name__ == "__main__":
    for q in ENV.get("VC_MONTAGNE", "materiaux,maillages,sons,niveau").split(","):
        globals()[q]()
        log("étape finie :", q)
