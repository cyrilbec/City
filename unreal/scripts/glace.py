"""Glace des lacs gelés (M_SocleEau_gele) : glace noire et bleue où l'on voit en profondeur, plaques laiteuses, fissures blanches à trois échelles
(deux d'entre elles sous la surface, décalées selon le regard), bulles prises, et neige poussée par le vent qui laisse des fenêtres de glace nue.
Tout est calculé d'après la position dans le monde : aucune texture."""
import unreal
from graphe_mat import Graphe, X

MEL = unreal.MaterialEditingLibrary
COMMUN = """struct S{
 float2 h2(float2 p){p=frac(p*float2(.1031,.1030)); p+=dot(p,p.yx+33.33); return frac((p.xx+p.yx)*p.yy);}
 float h(float2 p){return h2(p).x;}
 float n(float2 p){float2 i=floor(p),f=frac(p); f=f*f*(3-2*f); return lerp(lerp(h(i),h(i+float2(1,0)),f.x),lerp(h(i+float2(0,1)),h(i+1),f.x),f.y);}
 float f(float2 p){return n(p)*.55+n(p*2.13+7.1)*.28+n(p*4.31+3.7)*.17;}
 // distance à la fissure la plus proche : bord des cellules, gauchi
 float fis(float2 p){p+=float2(f(p*.7),f(p*.7+19.3))*1.1; float2 i=floor(p); float a=9,b=9;
  for(int y=-1;y<=1;y++) for(int x=-1;x<=1;x++){float2 g=i+float2(x,y); float d=length(g+h2(g)-p); if(d<a){b=a;a=d;} else b=min(b,d);} return b-a;}
}; S s;
float2 q=P.xy*.01; float dist=length(CP-P)*.01; float3 v=normalize(CP-P); float2 dec=-v.xy/max(v.z,.12);
float2 w=float2(q.x*.89+q.y*.45, q.y*.89-q.x*.45);                                      // le vent pousse la neige en longues rides
float cong=s.f(w*float2(.012,.045))*.62+s.f(w*float2(.07,.26)+4)*.38;
float ride=s.f(w*float2(.35,1.6)+11);
float neige=smoothstep(.47,.60,cong+(ride-.5)*.16);
"""
COULEUR = COMMUN + """float pres=1-saturate((dist-30)/170);
float lait=smoothstep(.40,.75,s.f(q*.055+31));
float3 c=lerp(float3(.012,.045,.062), float3(.17,.29,.34), lait*.75);
c=lerp(c, float3(.035,.115,.140), s.f(q*.21+dec*.02)*.6);
float g1=s.fis(q*.045+2), g2=s.fis((q+dec*.10)*.19+5), g3=s.fis((q+dec*.35)*.62+9);
float l1=saturate(.6+dist*.012);
float3 blanc=float3(.62,.72,.76);
c=lerp(c, blanc, (1-smoothstep(.0,.010*l1+.004,g1))*.90);
c=lerp(c, blanc*.8, (1-smoothstep(.0,.030*l1,g1))*.28);
c=lerp(c, blanc*.75, (1-smoothstep(.0,.022,g2))*.60*pres);
c=lerp(c, blanc*.50, (1-smoothstep(.0,.030,g3))*.35*pres);
float2 b=(q+dec*.22)*5.5; float2 bi=floor(b); float r=s.h(bi+3); float bul=1-smoothstep(.10+.22*r,.16+.24*r,length(frac(b)-.5));
c=lerp(c, blanc*.8, bul*step(.80,s.h(bi+8.7))*smoothstep(.45,.65,s.f(q*.16+70))*.55*saturate(1-dist/22));
float3 nc=float3(.74,.78,.83)*lerp(.90,1.04,ride);
return float4(lerp(c,nc,neige), lerp(lerp(.07,.24,lait), .82, neige));"""
NORMALE = COMMUN + """float e=.06; float pres=1-saturate((dist-15)/60);
float a=s.f(w*float2(.35,1.6)+11), ax=s.f((w+float2(e,0))*float2(.35,1.6)+11), ay=s.f((w+float2(0,e))*float2(.35,1.6)+11);
float2 pn=float2(a-ax,a-ay)/e*.16*neige;
float o=s.n(q*.8), ox=s.n((q+float2(e,0))*.8), oy=s.n((q+float2(0,e))*.8);
pn+=float2(o-ox,o-oy)/e*.010*(1-neige);
return normalize(float3(pn*lerp(.35,1,pres),1));"""


def construit(m):
    m.set_editor_property("tangent_space_normal", False)
    g = Graphe(m)
    e = dict(P=g.poswm(), CP=X(g, g.n(unreal.MaterialExpressionCameraPositionWS)))
    r = g.custom(COULEUR, e, 4, "glace")
    g.sortie("base", r.rgb)
    g.sortie("rug", r.a)
    g.sortie("specular", .32)
    g.sortie("normal", g.custom(NORMALE, e, 3, "glace_n"))
