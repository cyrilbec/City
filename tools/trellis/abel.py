"""blender -b --factory-startup --python-exit-code 1 -P tools/trellis/abel.py -- PASSE

Abel : la tête TRELLIS.2 (buste) montée sur le corps TRELLIS.2. Recalage par ICP (échelle et translation, puis rotation),
coupe des deux maillages selon un plan incliné (bas devant sous la barbe, haut derrière au-dessus du col).
Entrées dans E:/TRELLIS-Studio/essais (non versionnées), sorties dans out/trappeurs/trellis/abel_1536."""
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).parent))
from gros_plans import rend

ESSAIS = Path("E:/TRELLIS-Studio/essais")
SORTIE = Path(__file__).resolve().parents[2] / "out" / "trappeurs" / "trellis" / "abel_1536"
# plan de coupe dans le repère du buste (0,45 m, base à z = 0) : (y devant, z devant), (y derrière, z derrière)
AVANT, ARRIERE = (-0.10, 0.114), (0.12, 0.182)
GAIN_TETE = 1.30         # réglé à l'œil : la médiane des textures surestimait l'écart d'un facteur 2,4
RECOUVRE = 0.045        # le cou du buste descend un peu sous la coupe du corps
ECHELLE0 = 0.785         # échelle de départ du recalage


def importe(nom):
    avant = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(ESSAIS / nom / "model.glb"), merge_vertices=True)
    neufs = [o for o in bpy.data.objects if o not in avant]
    ob = next(o for o in neufs if o.type == "MESH")
    ob.data.transform(ob.matrix_world)
    ob.parent = None
    ob.matrix_world = Matrix.Identity(4)
    for o in neufs:
        if o != ob:
            bpy.data.objects.remove(o)
    bm = bmesh.new()                                    # coutures du dépliage ressoudées (les UV restent par coin)
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.to_mesh(ob.data)
    bm.free()
    for a in [a for a in ob.data.attributes if a.name == "custom_normal"]:
        ob.data.attributes.remove(a)
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def sommets(ob):
    a = np.empty(len(ob.data.vertices) * 3, np.float32)
    ob.data.vertices.foreach_get("co", a)
    return a.reshape(-1, 3).astype(float)


def z_coupe(y):
    t = np.clip((y - AVANT[0]) / (ARRIERE[0] - AVANT[0]), 0, 1)
    return AVANT[1] + t * (ARRIERE[1] - AVANT[1])


def plastron(c):
    """Devant du foulard, entre les revers : zone du buste (n x 3) reprise à la place de celle du corps."""
    x, y, z = c[:, 0], c[:, 1], c[:, 2]
    return (z > 0.012) & (z <= z_coupe(y) + 0.012) & (y < -0.02) & (np.abs(x + 0.008) < 0.022 + 0.42 * z)


def teinte(ob):
    """Image de couleur du matériau et ses pixels."""
    mat = ob.data.materials[0]
    n = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].links[0].from_node
    while n.type != "TEX_IMAGE":
        n = next(i for i in n.inputs if i.is_linked).links[0].from_node
    img = n.image
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    return img, px


def accorde(buste):
    mi = teinte(buste)
    gain = GAIN_TETE
    px = mi[1].reshape(-1, 4)
    px[..., :3] = np.clip(px[..., :3] * gain, 0, 1)
    mi[0].pixels.foreach_set(px.ravel())
    mi[0].pack()
    print(f"TEINTE gain tete {gain:.3f}")


def recale(buste, corps):
    """Similitude buste -> corps (échelle, rotation, translation)."""
    src = sommets(buste)
    src = src[src[:, 2] > z_coupe(src[:, 1]) + 0.02][::12]          # tête seule, sans le col
    cible = sommets(corps)
    bvh = BVHTree.FromObject(corps, bpy.context.evaluated_depsgraph_get())
    haut = cible[cible[:, 2] > cible[:, 2].max() - 0.22]
    s, R = ECHELLE0, np.eye(3)
    p = src * s
    t = np.array((np.median(haut[:, 0]) - np.median(p[:, 0]), haut[:, 1].min() - p[:, 1].min(),
                  cible[:, 2].max() - p[:, 2].max()))
    for it in range(60):
        p = s * src @ R.T + t
        q = np.array([bvh.find_nearest(Vector(v))[0] for v in p])
        d = np.linalg.norm(q - p, axis=1)
        ok = d < max(np.percentile(d, 75), 0.004)
        a, b = src[ok], q[ok]
        ma, mb = a.mean(0), b.mean(0)
        u, sv, vt = np.linalg.svd((b - mb).T @ (a - ma))
        sg = np.diag((1, 1, np.sign(np.linalg.det(u @ vt))))
        R = u @ sg @ vt
        s = float(np.trace(np.diag(sv) @ sg) / ((a - ma) ** 2).sum())
        t = mb - s * R @ ma
    print(f"RECALAGE echelle {s:.3f} ecart median {np.median(d) * 1000:.1f} mm")
    return s, R, t


def coupe(ob, garde, petit=300):
    """garde(centres n x 3) -> booléens ; puis les petits débris partent."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    faces = list(bm.faces)
    k = garde(np.array([f.calc_center_median() for f in faces]))
    bmesh.ops.delete(bm, geom=[f for f, g in zip(faces, k) if not g], context="FACES")
    vues = set()
    petits = []
    for f0 in bm.faces:
        if f0 in vues:
            continue
        ilot, pile = [], [f0]
        vues.add(f0)
        while pile:
            f = pile.pop()
            ilot.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g not in vues:
                        vues.add(g)
                        pile.append(g)
        if len(ilot) < petit:
            petits += ilot
    bmesh.ops.delete(bm, geom=petits, context="FACES")
    bord = [v for v in bm.verts if v.is_boundary]       # dents de la coupe adoucies le long du bord
    for _ in range(12):
        neuf = {}
        for v in bord:
            vs = [e.other_vert(v).co for e in v.link_edges if e.is_boundary]
            if len(vs) == 2:
                neuf[v] = v.co.lerp((vs[0] + vs[1]) / 2, 0.6)
        for v, co in neuf.items():
            v.co = co
    bm.to_mesh(ob.data)
    bm.free()


def monte(passe):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    corps, buste = importe("abel_corps_1536"), importe("abel_tete_gris_1536")
    corps.name, buste.name = "abel_corps", "abel_tete"
    s, R, t = recale(buste, corps)
    inv = lambda c: (c - t) @ R / s                       # corps -> repère du buste
    axe = t + s * R @ np.array((0, 0.02, 0.17))
    def garde_corps(c):
        b = inv(c)
        h = b[:, 2] - z_coupe(b[:, 1])                 # hauteur au-dessus du plan, repère du buste
        tete = (h > 0.0) & (np.linalg.norm(c[:, :2] - axe[:2], axis=1) < 0.19)
        return ~(tete | plastron(b))

    coupe(corps, garde_corps)
    def garde_buste(c):
        h = c[:, 2] - z_coupe(c[:, 1])
        cou = np.hypot(c[:, 0], c[:, 1] - 0.02) < 0.105   # sous la coupe : le cou seul, pas le col du buste
        col = (np.hypot(c[:, 0], c[:, 1] - 0.02) > 0.115) & (h < 0.045) & (c[:, 1] > -0.08)   # col du buste, hors barbe
        return ((h > 0.012) & ~col) | ((h > -RECOUVRE) & cou) | plastron(c)

    coupe(buste, garde_buste, 2500)
    accorde(buste)
    M = Matrix([[*(s * R[i]), t[i]] for i in range(3)] + [[0, 0, 0, 1]])
    buste.data.transform(M)
    SORTIE.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(SORTIE / "abel.glb"), export_format="GLB")
    for o in (corps, buste):
        o.data.calc_loop_triangles()
        print("TRIANGLES", o.name, len(o.data.loop_triangles))
    rend(SORTIE / f"passe{passe}_haut.png", 1.62, 0.6)
    rend(SORTIE / f"passe{passe}_pied.png", 0.93, 2.0, (0, 45, 90, 180))


if __name__ == "__main__":
    monte(sys.argv[sys.argv.index("--") + 1])
