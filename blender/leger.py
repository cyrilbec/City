"""Versions légères pour la vue interactive : les modules lourds et très répétés sont simplifiés automatiquement."""
import math

import bmesh
import bpy
from mathutils import Vector

FUSION = 400_000   # au-delà, fondre les copies remplirait la mémoire de la carte graphique
BUDGET = 500_000          # triangles affichés, au plus, pour l'ensemble des copies d'un même module


def count(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def islands(bm):
    """Morceaux sans lien entre eux (feuilles, pétales, objets posés)."""
    seen, out = set(), []
    for f0 in bm.faces:
        if f0.index in seen:
            continue
        seen.add(f0.index)
        stack, part = [f0], []
        while stack:
            f = stack.pop()
            part.append(f)
            for v in f.verts:
                for g in v.link_faces:
                    if g.index not in seen:
                        seen.add(g.index)
                        stack.append(g)
        out.append(part)
    return out


def simplify(ob, target, coll):
    """Feuilles et pétales : moins nombreux mais plus grands. Le reste : réduction de maillage."""
    me = ob.data.copy()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5)
    bm.faces.index_update()
    tri = lambda fs: sum(len(f.verts) - 2 for f in fs)
    small = [p for p in islands(bm) if len(p) <= 12 and max((v.co - p[0].verts[0].co).length for f in p for v in f.verts) < .16]
    k = max(1, math.ceil(tri(bm.faces) / target))
    dead = []
    for i, p in enumerate(small):
        if i % k:
            dead += p
        elif k > 1:
            vs = {v for f in p for v in f.verts}
            c = sum((v.co for v in vs), Vector()) / len(vs)
            for v in vs:
                v.co = c + (v.co - c) * min(3., math.sqrt(k) * .92)
    bmesh.ops.delete(bm, geom=dead, context="FACES")
    left = tri(bm.faces)
    bm.to_mesh(me)
    bm.free()
    low = bpy.data.objects.new(ob.name + "_leger", me)
    coll.objects.link(low)
    if left > target * 1.15:
        m = low.modifiers.new("d", "DECIMATE")
        m.ratio = target / left
        dg = bpy.context.evaluated_depsgraph_get()
        new = bpy.data.meshes.new_from_object(low.evaluated_get(dg))
        low.modifiers.clear()
        low.data = new
    return low


def complete(mods, lite, pts, coll):
    """Ajoute à `lite` les versions qui manquent, là où elles comptent."""
    for name, p in pts.items():
        if name in lite:
            continue
        t = count(mods[name])
        if t > 140 and t * len(p) > BUDGET * .5:
            lite[name] = simplify(mods[name], max(90, min(2500, int(BUDGET / len(p)))), coll)


def fusable(mods, lite, pts):
    """Modules à fondre en un seul maillage dans la vue interactive."""
    out = set()
    for name, p in pts.items():
        ob = lite.get(name) or mods[name]
        if count(ob) * len(p) < FUSION:
            out.add(name)
    return out
