"""Matières de la voie ferrée (rails, viaducs, tunnels, gares : tools/voie_maillages.py), une par emplacement « voie_* » des maillages.

La couleur vient des sommets (patine calculée avec la géométrie) ; une photo d'assets/ y ajoute le grain et le relief, en mètres le long de la pièce
(UV0), et un bruit lent en repère du monde évite que cent mètres de mur aient la même teinte. Sans assets/, il reste la couleur des sommets."""
from pathlib import Path

import unreal
from graphe_mat import Graphe, X

MEL, EAL = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary
VERSION = "3"
PHOTOS = Path(__file__).resolve().parents[2] / "assets" / "montagne" / "textures"
# nom : (photo, mètres par image, grain, relief, rugosité de la partie sombre, de la partie claire, métal)
MATIERES = {
    "ballast": ("gray_rocks", 1.6, .95, 1.6, .95, .80, 0), "bois": ("rough_wood", 1.3, .90, 1.0, .95, .74, 0),
    "metal": ("rusty_corrugated_iron", 2.6, .35, 0.0, .72, .42, .55), "pierre": ("rock_boulder_dry", 1.9, .75, .9, .96, .78, 0),
    "suie": (None, 1, 0, 0, 1, 1, 0), "roche": ("rock_face_03", 6.0, .95, 1.3, .96, .80, 0), "toit": ("wood_planks_grey", 1.8, .80, .9, .94, .75, 0),
    "peinture": ("wood_planks_grey", 1.4, .30, .45, .78, .55, 0), "glace": (None, 1, 0, 0, .16, .10, 0),
    "brique": (None, 1, 0, 0, .95, .60, 0)}                                    # dessinée par le calcul, sans photo : voir BRIQUE
CODE = """struct S{ float h(float2 p){p=frac(p*float2(.1031,.1030)); p+=dot(p,p.yx+33.33); return frac((p.x+p.y)*p.y);}
float n(float2 p){float2 i=floor(p),f=frac(p); f=f*f*(3-2*f); return lerp(lerp(h(i),h(i+float2(1,0)),f.x),lerp(h(i+float2(0,1)),h(i+1),f.x),f.y);}}; S s;
const float3 L=float3(.2126,.7152,.0722); float3 q=P*.01;
float g=clamp(dot(Photo,L)/max(dot(Moyenne,L),.01),.25,2.2);
float lent=s.n(q.xy*.31+q.z*.17)*.6+s.n(q.xy*1.7+q.z*.9+4.1)*.4;
float3 c=Sommet*lerp(1,g,Grain)*lerp(.80,1.18,lent);
c=lerp(c, c*(Photo/max(Moyenne,.01)), .25*Grain);
return float4(max(c,0), saturate(g*.5));"""


# Gare de ville (tools/voie_gare_ville.py) : une matière pour la brique, le crépi et l'ardoise. Le signe des UV (mètres) donne le mode :
# u >= 0 et v >= 0 : brique (v = hauteur au-dessus du quai + 2) ; u < 0 : crépi sur brique ; v < 0 : ardoise (-v = distance à l'égout).
# L'import FBX retourne v : on relit 1 - U.y. Même dessin que matiere_brique() de tools/voie_rendu.py ; les deux se règlent ensemble.
BRIQUE_OUTILS = """struct S{
float h(float2 p){p=frac(p*float2(.1031,.1030)); p+=dot(p,p.yx+33.33); return frac((p.x+p.y)*p.y);}
float h3(float3 p){p=frac(p*.1031); p+=dot(p,p.zyx+31.32); return frac((p.x+p.y)*p.z);}
float n(float3 p){float3 i=floor(p),f=frac(p); f=f*f*(3-2*f); float2 e=float2(0,1);
 return lerp(lerp(lerp(h3(i),h3(i+e.yxx),f.x),lerp(h3(i+e.xyx),h3(i+e.yyx),f.x),f.y),lerp(lerp(h3(i+e.xxy),h3(i+e.yxy),f.x),lerp(h3(i+e.xyy),h3(i+1),f.x),f.y),f.z);}
float3 a(float2 p,float2 t){float2 q=p/t; q.x+=.5*fmod(floor(q.y),2); float2 c=floor(q),f=q-c,m=min(f,1-f)*t; return float3(m,h(c+17));}
}; S s;
float2 uv=float2(U.x,1-U.y), w=abs(uv); float crepi=uv.x<0?1:0, ardoise=uv.y<0?1:0; float3 q=P*.01;
float lent=s.n(q*.75)*.66+s.n(q*2.1+7)*.34, fin=s.n(q*17);
float eclat=crepi*(1-ardoise)*smoothstep(.735,.75,lent+fin*.09);
float2 t=ardoise>.5?float2(.22,.20):float2(.22,.075); float3 b=s.a(w,t); float bord=ardoise>.5?.003:.0045;
float pres=saturate(1.6-Dist/2200);
"""
BRIQUE = BRIQUE_OUTILS + """float joint=1-smoothstep(bord,bord+.004,min(b.x,b.y)); joint*=lerp(.35,1,pres); float ton=lerp(.5,b.z,lerp(.45,1,pres));
if(ardoise>.5){ float3 c=Sommet*(b.z>.8?1.25:1)*(.52+ton*.5+fin*.55); if(b.z<.12) c=lerp(c,float3(.10,.062,.058),.45*pres);
 c=lerp(c,float3(.02,.02,.022),joint); c=lerp(c,float3(.10,.10,.045),.3*smoothstep(.55,.8,lent)); return float4(c,.60+.15*fin); }
float r=s.h(floor(w/float2(1.54,.9))+5);
float3 nu=crepi>.5?float3(.25,.09,.05):Sommet*(r>.86?.62:1); if(crepi<.5&&r<.12) nu=lerp(nu,float3(.40,.21,.12),.65);
float3 c=nu*(.30+ton*.82+fin*.56); c=lerp(c,float3(.24,.20,.155),joint); c=lerp(c,float3(.42,.36,.29),.28*smoothstep(.58,.8,lent)*(1-crepi));
float coule=s.n(q*float3(5,5,.25))*.5+s.n(q*float3(17,17,.6)+11)*.5;
if(crepi>.5){ float3 e=Sommet*(.72+coule*.52); float f=abs(s.n(q*1.1+3)*.62+s.n(q*4.3)*.26+fin*.12-.5);
 e=lerp(e,float3(.10,.075,.045),.75*pres*(1-smoothstep(.0025,.007,f))*smoothstep(.45,.58,lent)); c=lerp(e,c,eclat); }
float droit=abs(N.z)<.6?1:0;
float sous=droit*((1-crepi)*smoothstep(5.6,7.1,w.y)*(1-smoothstep(7.3,7.6,w.y))+smoothstep(8.6,10.5,w.y));
c=lerp(c,float3(.045,.042,.034),.60*sous*smoothstep(.5,.74,coule));
c=lerp(c,float3(.055,.050,.030),.72*droit*(1-smoothstep(2.45,3.7,w.y+lent*1.6)));
return float4(max(c,0),.95-.05*fin);"""
# relief des joints et du bord des éclats, en repère tangent (v d'Unreal descend quand la hauteur monte)
BRIQUE_RELIEF = BRIQUE_OUTILS + """float mur=ardoise>.5?1:lerp(1,eclat,crepi); float2 q2=w/t; q2.x+=.5*fmod(floor(q2.y),2); float2 f=frac(q2);
float2 k=(1-smoothstep(bord,bord+.006,b.xy))*(1-2*step(.5,f)); float2 g=k*sign(uv)*mur*pres*.55;
float2 z=(float2(b.z,frac(b.z*7.3))-.5)*.14*mur*pres;
return normalize(float3(-g.x+z.x,g.y+z.y,1));"""


def brique(m):
    g = Graphe(m)
    e = dict(U=g.uv(), P=g.poswm(), Dist=X(g, g.n(unreal.MaterialExpressionPixelDepth)))
    r = g.custom(BRIQUE, dict(e, Sommet=g.colsommet(), N=X(g, g.n("VertexNormalWS"))), 4, "voie_brique")
    g.sortie("base", r.rgb)
    g.sortie("rug", r.a)
    g.sortie("specular", g.k_(.3))
    g.sortie("normal", g.custom(BRIQUE_RELIEF, e, 3, "voie_brique_relief"))


def image(at, ch, dossier, fichier, nom, normale):
    f = PHOTOS / dossier / fichier
    if not f.exists():
        return "/Engine/EngineMaterials/DefaultNormal" if normale else "/Engine/EngineResources/WhiteSquareTexture"
    t = unreal.AssetImportTask()
    if not EAL.does_asset_exist(f"{ch}/{nom}"):
        for k, v in dict(filename=str(f), destination_path=ch, destination_name=nom, automated=True, save=False, replace_existing=True).items():
            t.set_editor_property(k, v)
        at.import_asset_tasks([t])
    tx = unreal.load_asset(f"{ch}/{nom}")
    tx.set_editor_property("srgb", not normale)
    if normale:
        tx.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
    EAL.save_loaded_asset(tx)
    return f"{ch}/{nom}"


def construit(m, nom, at, ch):
    if nom == "brique":
        return brique(m)
    photo, metres, grain, relief, r0, r1, metal = MATIERES[nom]
    g = Graphe(m)
    sommet = g.colsommet()
    if photo is None:
        g.sortie("base", sommet)
        g.sortie("rug", g.k_(float(r1)))
        return
    uv = g.uv() / float(metres)
    c = image(at, ch, photo, "diff.jpg", "T_Voie_" + photo, False)
    t, moy = g.tex("Photo", c, "color", uv), g.tex("PhotoMoyenne", c, "color", uv, mip=11)
    r = g.custom(CODE, dict(Photo=t, Moyenne=moy, Sommet=sommet, P=g.poswm(), Grain=g.sp("Grain", grain)), 4, "voie_" + nom)
    g.sortie("base", r.rgb)
    g.sortie("rug", float(r0) + (float(r1) - float(r0)) * r.a)
    g.sortie("metal", g.k_(float(metal)))
    if relief:
        n = g.tex("Relief", image(at, ch, photo, "nor_dx.jpg", "T_Voie_%s_n" % photo, True), "normal", uv)
        g.sortie("normal", g.un("Normalize", n * (float(relief), float(relief), 1.0), "VectorInput"))
