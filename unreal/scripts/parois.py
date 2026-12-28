"""Falaises et parois du terrain : la roche posée sur tout ce qui est raide dans M_SocleSol (la grande carte) et M_NatSol (les zones naturelles).

La matière du sol est plaquée d'en haut : sur une paroi elle s'étire en rideau. Ici la photo de roche est projetée de côté, à trois échelles, et la
hauteur dessine des bancs presque horizontaux, avec leurs joints creusés, des coulures sombres et des éboulis au pied. La couleur suit celle du sol d'origine :
grès rouge dans les Terres rouges, craie des falaises blanches, gris ailleurs ; la neige reste blanche.
Les normales sortent dans le repère du monde : elles ne dépendent plus des UV (UV0 porte des poids de sol, voir tools/socle_maillages.py)."""
import unreal
from graphe_mat import Graphe, X

MEL = unreal.MaterialEditingLibrary
MARQUE = "ParoiMoyenne"                                     # paramètre dont la présence dit que la matière est déjà habillée

BRUIT = """struct S{ float h(float2 p){p=frac(p*float2(.1031,.1030)); p+=dot(p,p.yx+33.33); return frac((p.x+p.y)*p.y);}
float n(float2 p){float2 i=floor(p),f=frac(p); f=f*f*(3-2*f); return lerp(lerp(h(i),h(i+float2(1,0)),f.x),lerp(h(i+float2(0,1)),h(i+1),f.x),f.y);}
}; S s;
"""
# mètres ; « lit » : hauteur dans la pile de bancs, gauchie pour que les joints ondulent ; « force » : 0 sur le plat, 1 dans la paroi, bord déchiqueté
COMMUN = BRUIT + """float2 q=P.xy*.01; float z=P.z*.01;
float bord=s.n(q*.11)*.6+s.n(q*.43+z*.31)*.4-.5;
float force=smoothstep(.80,.60,N.z+bord*.16);
float lit=z+s.n(q*.017)*11+s.n(q*.071+5.2)*3.2+s.n(q*.23)*.8;
float dist=length(CP-P)*.01;
float pres=1-saturate((dist-40)/160);
float2 w=pow(abs(N.xy)+1e-4,3); w/=w.x+w.y;
"""
COULEUR = COMMUN + """const float3 L=float3(.2126,.7152,.0722);
float loin=(dot(CX,L)*w.x+dot(CY,L)*w.y)/Moy, moyen=(dot(AX,L)*w.x+dot(AY,L)*w.y)/Moy, fin=(dot(BX,L)*w.x+dot(BY,L)*w.y)/Moy;
float lum=dot(Base,L), rouge=smoothstep(1.12,1.50,Teinte.r/max(Teinte.g,.01)), clair=smoothstep(.40,.60,lum);
float3 corps=lerp(float3(.165,.155,.140), float3(.33,.130,.060), rouge);
float3 pale=lerp(float3(.29,.275,.245), float3(.50,.255,.135), rouge);
float3 sombre=lerp(float3(.060,.058,.056), float3(.085,.038,.026), rouge);
float b1=s.n(float2(lit*.085,3.7)), b2=s.n(float2(lit*.42,9.1)), b3=s.n(float2(lit*1.9,1.3));
float3 c=lerp(corps, pale, smoothstep(.56,.80,b1)*.75);
c=lerp(c, corps*float3(.72,.62,.58), smoothstep(.55,.85,b2)*.55);
c*=lerp(.88,1.12,b3);
c=lerp(c, sombre, smoothstep(.27,.15,b2)*.70);                                     // joints creusés
float t=q.x*.8+q.y*.6, u=q.x*.6-q.y*.8;
float coule=s.n(float2(t*.27+s.n(q*.05)*2,z*.014))*.6+s.n(float2(u*.71,z*.022))*.4;
c=lerp(c, sombre, smoothstep(.56,.80,coule)*.50*smoothstep(.62,.35,N.z));           // vernis en coulures, sur les faces franches
c=lerp(c, Base, clair);
c*=lerp(1,clamp(loin,.35,1.8),.70)*lerp(1,clamp(moyen,.3,1.9),.55*lerp(.5,1,pres))*lerp(1,clamp(fin,.3,1.9),.55*pres);
return lerp(Base, c, force);"""
NORMALE = COMMUN + """float3 d=w.x*float3(0,CX.xy)+w.y*float3(CY.x,0,CY.y);
float3 e=w.x*float3(0,AX.xy)+w.y*float3(AY.x,0,AY.y);
float ec=.10, g=(s.n(float2((lit+ec)*.42,9.1))-s.n(float2((lit-ec)*.42,9.1)))*7+(s.n(float2((lit+ec)*1.9,1.3))-s.n(float2((lit-ec)*1.9,1.3)))*1.1*pres;
float3 r=normalize(N+d*1.25+e*lerp(.5,1.0,pres)+float3(0,0,-g*.55));
return normalize(lerp(N0, r, force));"""


def deja(m):
    return MARQUE in [str(n) for n in MEL.get_scalar_parameter_names(m)]


def habille(m, roche_c, roche_n):
    """Ajoute les parois aux sorties couleur et normale de la matière m (normale attendue dans le repère du monde)."""
    P = unreal.MaterialProperty
    g = Graphe(m)
    g.k = 800
    entree = lambda p: X(g, MEL.get_material_property_input_node(m, p), MEL.get_material_property_input_node_output_name(m, p))
    base, n0 = entree(P.MP_BASE_COLOR), entree(P.MP_NORMAL)
    if m.get_editor_property("tangent_space_normal"):         # le relief du sol est une pente en x et y du monde : on l'ajoute à la normale du terrain
        m.set_editor_property("tangent_space_normal", False)
        n0 = g.custom("return normalize(N+float3(Relief.xy/max(Relief.z,.2),0));", dict(Relief=n0, N=X(g, g.n(unreal.MaterialExpressionVertexNormalWS))), 3, "sol_vers_monde")
    WP, N, CP = g.poswm(), X(g, g.n(unreal.MaterialExpressionVertexNormalWS)), X(g, g.n(unreal.MaterialExpressionCameraPositionWS))
    cotes = dict(X=g.app(WP.y, WP.z), Y=g.app(WP.x, WP.z))

    def photos(nom, chemin, genre, tailles):
        r = {}
        for e, metres in tailles:
            for k, uv in cotes.items():
                r[e + k] = g.tex(nom + e, chemin, genre, uv / (metres * 100.0))
                r[e + k].e.set_editor_property("sampler_source", unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
        return r

    commun = dict(P=WP, N=N, CP=CP)
    g.sortie("base", g.custom(COULEUR, dict(photos("RocheC", roche_c, "color", (("C", 31.0), ("A", 8.5), ("B", 2.3))), Base=base, Teinte=g.colsommet(), Moy=g.sp(MARQUE, .158), **commun), 3, "paroi"))
    g.sortie("normal", g.custom(NORMALE, dict(photos("RocheN", roche_n, "normal", (("C", 31.0), ("A", 8.5))), N0=n0, **commun), 3, "paroi_n"))
