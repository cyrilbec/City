"""Peau de Camille cachée par la robe : liste des sommets du corps à masquer (`corps_masque.json`, lu par l'étape `corps2` de `unreal/scripts/robe.py`).
Sous la jupe, tout ce qui est au-dessus de 66 cm (19 cm au-dessus du genou) ; sous le corsage, ce que le tissu couvre dans sept directions, trois rangs de sommets en retrait du bord ; rien à l'encolure.

    blender.exe -b --factory-startup -P blender/robe2_masque.py -- [dossier de robe2]"""
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

RACINE = Path(__file__).resolve().parent.parent
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
S = args[0] if args else str(RACINE / "out" / "camille" / "robe2")


def corps():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(RACINE / "out" / "camille" / "corps.fbx"))
    o = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith("LOD0"))
    me = o.data
    me.calc_loop_triangles()
    noms = {k.index: k.name for k in o.vertex_groups}
    P = np.array([o.matrix_world @ v.co for v in me.vertices])
    w = np.array([sum(k.weight for k in v.groups if noms[k.group].startswith(("thigh", "pelvis", "spine"))) for v in me.vertices])
    return P, np.array([t.vertices[:] for t in me.loop_triangles]), w


V, T, jambe = corps()


def fbx(f):
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=f)
    P,F=[],[]
    for o in bpy.data.objects:
        if o.type=='MESH':
            n=len(P); P+=[o.matrix_world@v.co for v in o.data.vertices]; F+=[[n+i for i in p.vertices] for p in o.data.polygons]
    return P,F
P,F=fbx(S+'/haut_peau.fbx' if Path(S+'/haut_peau.fbx').exists() else S+'/haut_rendu.fbx'); P2,F2=fbx(S+'/jupe_rendu.fbx')
n=len(P); B=BVHTree.FromPolygons(P+P2,F+[[n+i for i in f] for f in F2])
N=np.zeros_like(V); fn=np.cross(V[T[:,1]]-V[T[:,0]],V[T[:,2]]-V[T[:,0]])
for k in range(3): np.add.at(N,T[:,k],fn)
N/=np.linalg.norm(N,axis=1,keepdims=True)+1e-12
if (N[:,1]*(V[:,1]-V[:,1].mean())).sum()<0: N=-N
# positions soudées
_,inv=np.unique(np.round(V,5),axis=0,return_inverse=True); inv=inv.ravel()
m=inv.max()+1
cou=np.ones(len(V),bool)
def tangentes(nv):
    a=Vector(nv).orthogonal().normalized(); return a,Vector(nv).cross(a)
for i in range(len(V)):
    z=V[i,2]
    if z<0.58: cou[i]=False; continue
    p=Vector(V[i]); nn=Vector(N[i]); a,b=tangentes(N[i])
    lim=0.07 if z>1.05 else 0.30
    for k in range(-1,6):
        d=nn if k<0 else (nn+0.8*(a*math.cos(k*math.pi/3)+b*math.sin(k*math.pi/3))).normalized()
        if B.ray_cast(p-nn*0.012,d,lim)[0] is None: cou[i]=False; break
c=np.ones(m,bool); np.logical_and.at(c,inv,cou)
E=np.unique(np.sort(np.r_[inv[T[:,[0,1]]],inv[T[:,[1,2]]],inv[T[:,[2,0]]]],1),axis=0)
brut=c.sum()
z=np.zeros(m); z[inv]=V[:,2]
for _ in range(3):   # recule de trois rangs de sommets : bord du masque loin des ouvertures
    x=c.copy(); x[E[:,0]]&=c[E[:,1]]; x[E[:,1]]&=c[E[:,0]]; c=x
h=c[inv]
h|=(V[:,2]>0.66)&(V[:,2]<1.05)&(jambe>0.6)&(abs(V[:,0])<0.27)     # sous la jupe : caché en entier, 19 cm au-dessus du genou
h&=~((V[:,2]>1.24)&(abs(V[:,0])<0.09)&(V[:,1]<V[:,1].mean()))   # encolure (devant seulement, le dos est couvert) : rien d'ôté
h&=V[:,2]>0.66
print('masque',len(V),h.sum(),brut,c.sum(),'z',V[h,2].min(),V[h,2].max(),'x',V[h,0].min(),V[h,0].max())
cur=[(0.58,.7),(.7,.8),(.8,.9),(.9,1.),(1.,1.1),(1.1,1.2),(1.2,1.3),(1.3,1.4)]
print([(a,round(h[(V[:,2]>=a)&(V[:,2]<b)&(abs(V[:,0])<.2)].mean(),2)) for a,b in cur])
Q=np.unique(np.round(V[h]*[100,-100,100],2),axis=0)
json.dump({"caches":Q.tolist()},open(S+'/corps_masque.json','w'))
