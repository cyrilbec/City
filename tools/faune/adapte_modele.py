"""Adapte un modèle réaliste téléchargé (assets/, hors dépôt) au squelette, aux clips et aux points d'accroche d'une bête de tools/faune.

blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P tools/faune/adapte_modele.py -- <poule|grand_heron|alligator>
        [--passe N] [--note "..."] [--planches modele,anims|non] [--anims a,b] [--sans-export]

Principe : le maillage source est mis dans NOTRE pose de repos (os par os : rotation, étirement le long de l'os, échelle), ses poids sont
reportés sur nos os de même nom, et les animations procédurales s'appliquent sans changement. Sources et budgets : data/faune/modeles_externes.json.
Écrit out/faune/<id>/photo/ : SK_<id>.glb, _LOD1, _LOD2, textures/, fiche.json, passe<N>/*.png. Ne touche pas aux sorties procédurales.
Sans le fichier source, le script le dit et s'arrête sans erreur : la bête procédurale reste le repli.
"""
import json
import math
import sys
import time
from pathlib import Path

ICI = Path(__file__).resolve().parent
RACINE = ICI.parent.parent
sys.path.insert(0, str(ICI))
sys.dont_write_bytecode = True

import bmesh                                 # noqa: E402
import bpy                                   # noqa: E402
import numpy as np                           # noqa: E402
from mathutils import Matrix                 # noqa: E402

import commun as C                           # noqa: E402
import outils_blender as O                   # noqa: E402
import planches as Pl                        # noqa: E402
import familles                              # noqa: E402

T0 = time.time()


def log(*a):
    print(f"[photo {time.time() - T0:6.1f}s]", *a, flush=True)


# ------------------------------------------------------------------ lecture de la source (au repos, repère x avant, y gauche, z haut)
class Source:
    def __init__(self, chemin, avant, haut, filtre=None, reduire=None):
        avant, haut = np.array(avant, float), np.array(haut, float)
        f = C.unite(avant)
        u = C.unite(haut - f * (haut @ f))
        self.R = np.stack([f, np.cross(u, f), u])
        avant_ = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(chemin))
        neufs = [o for o in bpy.data.objects if o not in avant_]
        arms = [o for o in neufs if o.type == "ARMATURE"]
        meshes = [o for o in neufs if o.type == "MESH" and not o.name.startswith("Icosphere")
                  and (not filtre or any(m and m.name.startswith(filtre) for m in o.data.materials))]
        for a in arms:
            a.data.pose_position = "REST"
        if reduire:                                            # modèle très lourd : réduit avant de le déformer
            if len(meshes) > 1:                                # le GLB le coupe en tranches de 65 536 sommets : on le recolle
                reste = [x for x in neufs if x not in meshes]
                O.seul(*meshes)
                bpy.ops.object.join()
                meshes = meshes[:1]
                neufs = reste + meshes
            o = meshes[0]
            bm = bmesh.new()
            bm.from_mesh(o.data)
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1.5e-4 / max(1e-9, max(o.matrix_world.to_scale())))
            bm.to_mesh(o.data)
            bm.free()
            O.seul(o)
            if o.data.has_custom_normals:
                bpy.ops.mesh.customdata_custom_splitnormals_clear()
            total = O.triangles(o)
            log("recollé et soudé", len(o.data.vertices), "sommets", total, "triangles")
            m = o.modifiers.new("d", "DECIMATE")
            m.ratio = min(1., reduire / total)
            m.use_collapse_triangulate = True
            bpy.ops.object.modifier_apply(modifier="d")
            log("source réduite à", O.triangles(o), "triangles,", len(o.data.vertices), "sommets")
        bpy.context.scene.frame_set(0)
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        noms_os = sorted({g.name for o in meshes for g in o.vertex_groups})
        V, faces, uvs, fmat, W, mats, n0 = [], [], [], [], [], [], 0
        for o in meshes:
            e = o.evaluated_get(dg)
            me = e.to_mesh()
            n = len(me.vertices)
            co = np.empty(n * 3)
            me.vertices.foreach_get("co", co)
            M = np.array(e.matrix_world)
            V.append((co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]) @ self.R.T)
            couches = []
            for c in me.uv_layers:
                uvl = np.empty(len(me.loops) * 2)
                c.uv.foreach_get("vector", uvl)
                couches.append((c.name, uvl.reshape(-1, 2)))
            uvs.append(couches)
            for p in me.polygons:
                faces.append([v + n0 for v in p.vertices])
                mat = o.data.materials[p.material_index]
                if mat not in mats:
                    mats.append(mat)
                fmat.append(mats.index(mat))
            e.to_mesh_clear()
            w = np.zeros((n, len(noms_os)), np.float32)
            if o.vertex_groups:
                noms = [g.name for g in o.vertex_groups]
                col = [noms_os.index(x) for x in noms]
                for v in o.data.vertices:
                    for g in v.groups:
                        w[v.index, col[g.group]] = g.weight
            W.append(w)
            n0 += n
        self.V = np.concatenate(V)
        self.faces, self.fmat, self.mats = faces, np.array(fmat), mats
        self.uv = [(c, np.concatenate([u[i][1] for u in uvs])) for i, (c, _) in enumerate(uvs[0])]
        W = np.concatenate(W)
        s = W.sum(1, keepdims=True)
        self.W = np.divide(W, s, out=np.zeros_like(W), where=s > 1e-6)
        self.os = noms_os
        # os de la source : tête au repos, et rotation qu'il a à l'image 0 du clip d'origine
        self.tete, self.rot0 = {}, {}
        for a in arms:
            Mw = a.matrix_world
            for b in a.data.bones:
                self.tete[b.name] = self.R @ np.array(Mw @ b.head_local)
            a.data.pose_position = "POSE"
        bpy.context.scene.frame_set(0)
        bpy.context.view_layer.update()
        for a in arms:
            Mw = a.matrix_world
            for pb in a.pose.bones:
                D = (Mw @ pb.matrix @ pb.bone.matrix_local.inverted() @ Mw.inverted()).to_3x3().normalized()
                self.rot0[pb.name] = self.R @ np.array(D) @ self.R.T
        for o in neufs:
            bpy.data.objects.remove(o)
        for a in list(bpy.data.actions):
            bpy.data.actions.remove(a)
        bpy.context.scene.frame_set(0)
        log("source", len(self.V), "sommets", len(self.faces), "faces", len(mats), "matières", len(noms_os), "os pondérés")

    def nom(self, fin):
        """Os de la source dont le nom contient `fin` (un seul attendu)."""
        c = [n for n in self.tete if fin in n]
        if not c:
            raise KeyError(fin)
        return min(c, key=len)

    def poids(self, *fins):
        r = np.zeros(len(self.V), np.float32)
        for k, n in enumerate(self.os):
            if any(x in n for x in fins):
                r += self.W[:, k]
        return r


# ------------------------------------------------------------------ déformation
def vers(a, b):
    """Plus petite rotation qui porte la direction a sur b."""
    a, b = C.unite(np.asarray(a, float)), C.unite(np.asarray(b, float))
    v, c = np.cross(a, b), float(a @ b)
    if c < -.9999:
        return np.diag([1., -1, -1])
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K / (1 + c)


def segment(V, sa, sb, ta, tb, g):
    """Porte le segment source (sa, sb) sur (ta, tb) : rotation, étirement le long de l'os, échelle g en travers."""
    sa, sb, ta, tb = (np.asarray(x, float) for x in (sa, sb, ta, tb))
    d = C.unite(tb - ta)
    r = np.linalg.norm(tb - ta) / max(1e-9, np.linalg.norm(sb - sa))
    M = (g * np.eye(3) + (r - g) * np.outer(d, d)) @ vers(sb - sa, tb - ta)
    return ta + (V - sa) @ M.T


def rigide(V, sa, ta, g, Q=None):
    Q = np.eye(3) if Q is None else Q
    return np.asarray(ta, float) + g * (V - np.asarray(sa, float)) @ Q.T


def long_chaine(P, fr):
    """Point à la fraction fr (0..1) de la longueur de la ligne brisée P."""
    P = np.asarray(P, float)
    d = np.linalg.norm(np.diff(P, axis=0), axis=1)
    c = np.concatenate([[0], np.cumsum(d)])
    x = fr * c[-1]
    return np.array([np.interp(x, c, P[:, i]) for i in range(3)])


# ------------------------------------------------------------------ objet final
def objet(ident, ao, V, src, poids, faces_gardees=None, soude=1e-5):
    """V : positions dans notre repos ; poids : {nom de notre os : tableau par sommet}."""
    me = bpy.data.meshes.new(f"M_{ident}")
    me.from_pydata(V.tolist(), [], src.faces)
    for nom, uv in src.uv:
        uvl = me.uv_layers.new(name=nom)
        assert len(uv) == len(me.loops)
        uvl.uv.foreach_set("vector", uv.ravel())
    for m in src.mats:
        me.materials.append(m)
    me.polygons.foreach_set("material_index", src.fmat)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    o = O.lie(bpy.data.objects.new(f"M_{ident}", me))
    noms = list(poids)
    W = np.stack([poids[n] for n in noms], 1)
    # quatre os au plus par sommet (Unreal et glTF)
    if W.shape[1] > 4:
        seuil = -np.sort(-W, axis=1)[:, 3:4]
        W = np.where(W >= seuil, W, 0)
    s = W.sum(1, keepdims=True)
    assert (s > 1e-6).all(), f"{int((s <= 1e-6).sum())} sommets sans poids"
    W = np.round(W / s * 100).astype(int)
    for k, n in enumerate(noms):
        g = o.vertex_groups.new(name=n)
        for v in np.unique(W[:, k]):
            if v > 0:
                g.add(np.nonzero(W[:, k] == v)[0].tolist(), v / 100, "REPLACE")
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=soude)
    bm.to_mesh(me)
    bm.free()
    o.parent = ao
    mod = o.modifiers.new("squelette", "ARMATURE")
    mod.object = ao
    return o


def positions_texels(o, taille, materiau):
    """Position au repos de chaque texel du matériau (taille, taille, 3) et texels couverts."""
    me = o.data
    uvl = np.empty(len(me.loops) * 2)
    me.uv_layers[0].uv.foreach_get("vector", uvl)
    uvl = uvl.reshape(-1, 2)
    uv = [[tuple(uvl[i]) for i in p.loop_indices] for p in me.polygons]
    faces = [p.index for p in me.polygons if p.material_index == materiau]
    r = O.raster(o, uv, faces, taille)
    P = np.full((taille, taille, 3), np.nan, np.float32)
    P[r["j"]] = r["P"]
    fait = r["fait"].copy()
    for _ in range(8):                                          # marge autour des îlots
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            m = np.roll(np.roll(fait, dy, 0), dx, 1) & ~fait
            P[m] = np.roll(np.roll(P, dy, 0), dx, 1)[m]
            fait |= m
    return P


def premiere_uv(o):
    """Unreal ne lit que la première couche d'UV : les cartes de normales qui en visent une autre, identique sur leurs faces, y sont ramenées."""
    me = o.data
    couches = []
    for c in me.uv_layers:
        a = np.empty(len(me.loops) * 2)
        c.uv.foreach_get("vector", a)
        couches.append(a.reshape(-1, 2))
    if len(couches) < 2:
        return
    noms = [c.name for c in me.uv_layers]
    for k, m in enumerate(me.materials):
        t = m.node_tree
        boucles = np.array([i for p in me.polygons if p.material_index == k for i in p.loop_indices])
        for n in [n for n in t.nodes if n.type in ("UVMAP", "NORMAL_MAP") and n.uv_map in noms[1:]]:
            ecart = float(np.abs(couches[noms.index(n.uv_map)][boucles] - couches[0][boucles]).max())
            assert ecart < 1e-3, f"{m.name} : la couche {n.uv_map} diffère de la première ({ecart:.3f})"
            if n.type == "UVMAP":
                t.nodes.remove(n)
            else:
                n.uv_map = ""
    for nom in noms[1:]:
        me.uv_layers.remove(me.uv_layers[nom])


def matieres(ident, o, dossier, taille, teinte=None, rugosite=.65, decoupe=False):
    """Renomme les textures, les limite à `taille`, les enregistre ; découpe alpha franche pour les plumes en cartes."""
    td = dossier / "textures"
    td.mkdir(parents=True, exist_ok=True)
    premiere_uv(o)
    vues = {}
    for k, m in enumerate(o.data.materials):
        m.name = f"MI_{ident}" + (f"_{k}" if k else "")
        t = m.node_tree
        b = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
        for e in b.inputs:                                        # texture de spéculaire de la source : écartée
            if e.name.startswith("Specular"):
                for l in list(e.links):
                    source = l.from_node
                    t.links.remove(l)
                    if source.type == "TEX_IMAGE" and not any(s.links for s in source.outputs):
                        t.nodes.remove(source)
        for n in [n for n in t.nodes if n.type == "TEX_IMAGE" and n.image]:
            im = n.image
            cibles = {l.to_node.type + ":" + l.to_socket.name for s in n.outputs for l in s.links}
            if cibles and all(c.startswith("MATH") for c in cibles):
                continue                                                  # carte d'alpha, débranchée plus bas
            genre = "normale" if any(c.startswith("NORMAL_MAP") for c in cibles) else "couleur" if "BSDF_PRINCIPLED:Base Color" in cibles else "orm"
            if im.name not in vues:
                if max(im.size) > taille:
                    w, h = im.size
                    im.scale(int(w * taille / max(w, h)), int(h * taille / max(w, h)))
                if genre == "couleur" and teinte:
                    w, h = im.size
                    a = np.empty(w * h * 4, np.float32)
                    im.pixels.foreach_get(a)
                    a = a.reshape(h, w, 4)
                    assert w == h, "texture non carrée : la teinte par position suppose un carré"
                    a[..., :3] = np.clip(teinte(a[..., :3], positions_texels(o, w, k)), 0, 1)
                    im.pixels.foreach_set(a.ravel())
                if genre == "orm":                        # une bête n'a rien de métallique (l'alligator source l'était à 65 %)
                    a = np.empty(len(im.pixels), np.float32)
                    im.pixels.foreach_get(a)
                    a[2::4] = 0
                    im.pixels.foreach_set(a)
                nom = f"T_{ident}_{genre}" + (f"_{k}" if k else "")
                chemin = td / f"{nom}.png"
                im.filepath_raw = str(chemin)
                im.file_format = "PNG"
                im.save()
                im.name = nom
                if im.packed_file:
                    im.unpack(method="REMOVE")
                im.source = "FILE"
                im.reload()
                if genre != "couleur":
                    im.colorspace_settings.name = "Non-Color"
                vues[im.name] = im
        for l in list(b.inputs["Alpha"].links):
            t.links.remove(l)
        b.inputs["Alpha"].default_value = 1
        if decoupe:
            tc = next((n for n in t.nodes if n.type == "TEX_IMAGE" and any(l.to_socket.name == "Base Color" for l in n.outputs["Color"].links)), None)
            if tc:
                gt = t.nodes.new("ShaderNodeMath")
                gt.operation = "GREATER_THAN"
                gt.inputs[1].default_value = .4
                t.links.new(tc.outputs["Alpha"], gt.inputs[0])
                t.links.new(gt.outputs[0], b.inputs["Alpha"])
                m.surface_render_method = "DITHERED"
        if not b.inputs["Roughness"].links:
            b.inputs["Roughness"].default_value = rugosite
        for l in list(b.inputs["Metallic"].links):
            t.links.remove(l)
        b.inputs["Metallic"].default_value = 0
        b.inputs["Specular IOR Level"].default_value = .3
        m.use_backface_culling = False


# ------------------------------------------------------------------ la poule (modèle riggé, ailes ouvertes au repos, pliées à l'image 0)
def poule(b, src):
    oi, sq = b.oi, b.sq
    r_bec = 27                                                  # fermeture du bec (degrés)
    tg = lambda n: sq.tete[sq.i[n]]
    s = src.tete
    N = src.nom
    V = src.V
    haut = V[:, 2].max() - V[:, 2].min()
    g = .375 / haut                                             # hauteur crête comprise
    corps = src.poids("Pelvis", "Spine")
    c_src = (V * corps[:, None]).sum(0) / corps.sum()
    ymil = (s[N("L-Thigh")][1] + s[N("R-Thigh")][1]) / 2
    c_src[1] = ymil
    off = oi.Ctr + np.array([.004, 0, .006]) - g * c_src
    res = np.zeros_like(V)
    pds = {}
    total = np.zeros(len(V))

    def ajoute(w, W_cible, cibles):
        nonlocal res, total
        res += w[:, None] * W_cible
        total += w
        for n, part in cibles.items():
            pds[n] = pds.get(n, 0) + w * part

    bouge = lambda v: g * np.asarray(v) + off
    # ---- le squelette garde nos noms et notre hiérarchie ; les articulations des ailes et du bec sont celles du modèle
    def pose_os(nom, p):
        sq.tete[sq.i[nom]] = p
    for c, cs in (("L", "-L-"), ("R", "-R-")):
        pts = [bouge(s[N(cs + k)]) for k in ("UpperArm", "Forearm", "Hand")]
        for os_, cp, p in zip(("aile_bras", "aile_avant", "aile_main"), ("cb", "ca", "cm"), pts):
            pose_os(f"{os_}_{c}", p)
            pose_os(f"{cp}_{c}", p)
    for fins, os_ in ((("Pelvis",), "bassin"), (("Spine",), "poitrine"), (("Clavicle",), "poitrine"), (("_rootJoint",), "bassin")):
        ajoute(src.poids(*fins), bouge(V), {os_: 1})
    ajoute(src.poids("Tail"), bouge(V), {"queue": 1})
    # cou : la chaîne source suit la nôtre (cou1, cou2, tête) à la même fraction de longueur
    ch = [s[N("-Neck_")], s[N("-Neck1")], s[N("-Neck2")], s[N("-Head_")]]
    d = np.linalg.norm(np.diff(ch, axis=0), axis=1)
    fr = np.concatenate([[0], np.cumsum(d)]) / d.sum()
    ligne = [tg("cou1"), tg("cou2"), tg("tete")]
    cib = [long_chaine(ligne, x) for x in fr]
    for k, (cle, parts) in enumerate((("-Neck_", {"cou1": 1}), ("-Neck1", {"cou1": .5, "cou2": .5}), ("-Neck2", {"cou2": 1}))):
        ajoute(src.poids(cle), segment(V, ch[k], ch[k + 1], cib[k], cib[k + 1], g), parts)
    # tête rigide ; l'os « Queue-de-cheval » de la source porte la mandibule et les barbillons : bec refermé (il est ouvert au repos), sur bec_bas
    wm = src.poids("Queue")
    H = s[N("Queue")]
    ang = math.radians(r_bec) * C.lisse(0., .012, V[:, 0] - H[0]) * (V[:, 2] < H[2] - .004)
    Vb = V.copy()
    dx, dz = V[:, 0] - H[0], V[:, 2] - H[2]
    Vb[:, 0] = H[0] + dx * np.cos(ang) - dz * np.sin(ang)
    Vb[:, 2] = H[2] + dx * np.sin(ang) + dz * np.cos(ang)
    loge = lambda v: rigide(v, s[N("-Head_")], tg("tete"), g)
    ajoute(src.poids("-Head_"), loge(V), {"tete": 1})
    ajoute(wm, loge(Vb), {"bec_bas": 1})
    pose_os("bec_bas", loge(H[None, :])[0])
    # ailes : rigides avec le corps (ouvertes au repos dans les deux cas) ; la pose repliée est celle que le modèle tient à l'image 0
    pli = {}
    D0 = src.rot0[N("-Spine_")]
    for c, cs in (("L", "-L-"), ("R", "-R-")):
        for os_, cle in (("aile_bras", "UpperArm"), ("aile_avant", "Forearm"), ("aile_main", "Hand")):
            ajoute(src.poids(cs + cle), bouge(V), {f"{os_}_{c}": 1})
            pli[f"{os_}_{c}"] = D0.T @ src.rot0[N(cs + cle)]
    # pattes : nos hanches, genoux, chevilles ; écartement et hauteur du pied du modèle
    for c, cs in (("L", "-L-"), ("R", "-R-")):
        hip, kn, hk, ft = (s[N(cs + k)] for k in ("Thigh", "Calf", "HorseLink", "Foot"))
        pieds = src.poids(cs + "Foot", cs + "Toe")
        zsol = V[pieds > .5][:, 2].min()
        h, ge, chv, pi = (np.array(x, float) for x in oi.patte_art[c])
        ecart = bouge(ft)[1] * .9 - pi[1]
        for q in (h, ge, chv, pi):
            q[1] += ecart
        pi[2] = g * (ft[2] - zsol)
        oi.patte_art[c] = (h, ge, chv, pi)
        for n, q in (("cuisse", h), ("jambe", ge), ("tarse", chv), ("pied", pi)):
            pose_os(f"{n}_{c}", q)
        for n in ("doigts", "pouce"):
            q = sq.tete[sq.i[f"{n}_{c}"]].copy()
            q[1] += ecart
            q[2] = pi[2]
            pose_os(f"{n}_{c}", q)
        ajoute(src.poids(cs + "Thigh"), segment(V, hip, kn, h, ge, g), {f"cuisse_{c}": 1})
        ajoute(src.poids(cs + "Calf"), segment(V, kn, hk, ge, chv, g), {f"jambe_{c}": 1})
        ajoute(src.poids(cs + "HorseLink"), segment(V, hk, ft, chv, pi, g), {f"tarse_{c}": 1})
        ajoute(src.poids(cs + "Foot"), rigide(V, ft, pi, g), {f"pied_{c}": 1})
        ajoute(src.poids(cs + "Toe1", cs + "Toe2", cs + "Toe3"), rigide(V, ft, pi, g), {f"doigts_{c}": 1})
        ajoute(src.poids(cs + "Toe0"), rigide(V, ft, pi, g), {f"pouce_{c}": 1})
    reste = np.clip(1 - total, 0, 1)
    ajoute(reste * (reste > 1e-3), bouge(V), {"bassin": 1})
    res /= np.maximum(total, 1e-9)[:, None]
    # la source donne tout le bas-ventre aux os des pattes : couchée ou morte, la poule s'ouvrait en corbeille. Les pattes ne gardent que
    # leur manchon (près du bas du tibia) ; le reste du ventre revient au bassin
    for c in "LR":
        bas, genou = sq.tete[sq.i[f"tarse_{c}"]], sq.tete[sq.i[f"jambe_{c}"]]
        ab = (genou - bas) * .5
        t = np.clip((res - bas) @ ab / max(ab @ ab, 1e-9), 0, 1)
        garde = C.lisse(.042, .020, np.linalg.norm(res - bas - t[:, None] * ab, axis=1))
        for n in (f"cuisse_{c}", f"jambe_{c}"):
            if n in pds:
                pds["bassin"] = pds.get("bassin", 0) + pds[n] * (1 - garde)
                pds[n] = pds[n] * garde
    zmin = res[:, 2].min()
    log("points bas du maillage", round(float(zmin), 4))
    oi.pli.update(pli)                                          # ailes repliées : la pose pliée du modèle, pas celle de nos plumes
    # points d'accroche repris sur le modèle
    bec = res[np.argsort(-(res[:, 0] + (pds.get("tete", 0) <= .5) * -9))[:4]].mean(0)
    return res, pds, dict(echelle=g, decalage=off.tolist(), tete=[float(v) for v in tg("tete")], bec=[round(float(v), 4) for v in bec])


def teinte_poule(b, infos):
    g, off = infos["echelle"], np.array(infos["decalage"])
    tete = np.array(infos["tete"])

    def f(rgb, P):
        v = rgb.max(-1)
        sat = (v - rgb.min(-1)) / np.maximum(v, 1e-4)
        dx, dz = P[..., 0] - tete[0], P[..., 2] - tete[2]           # par rapport à l'articulation de la tête
        x, z = np.nan_to_num(dx, nan=-9) / g, np.nan_to_num(dz, nan=-9) / g        # en unités de la source
        face = C.lisse(-.060, -.028, x) * C.lisse(-.085, -.040, z)        # fondu : un seuil net dessinait un rectangle au poitrail
        bec = (x > .036) & (z > -.035) & (z < .020)
        oeil = np.hypot(x - .017, z - .025) < .0125
        gris = C.lisse(.40, .22, sat) * C.lisse(.25, .40, v)
        r = rgb * (1 - (1 - face[..., None]) * (1 - np.array((1.0, .93, .84))))     # plumage un peu plus roux
        duvet = (C.lisse(.45, .25, sat) * (1 - face) * C.lisse(-.02, -.09, x))[..., None]   # duvet gris moucheté de l'arrière : beige, moins contrasté
        beige = np.array((.66, .50, .33)) * (.55 + .7 * np.clip(v, .25, .8))[..., None]
        r = r * (1 - .72 * duvet) + beige * (.72 * duvet)
        r = r * (1 + (gris * bec)[..., None] * (np.array((1.12, .90, .50)) - 1))       # bec couleur corne
        cerne = oeil & (sat < .45) & (v > .35)                        # cerne blanc de l'oeil -> orangé sombre
        r[cerne] = np.array((.45, .17, .07)) * (.6 + .5 * v[cerne])[:, None]
        return r
    return f


def robes_poule(b, infos):
    """Variantes de robe : la couleur de base reteinte ; tête rouge, bec et pattes gardés."""
    g = infos["echelle"]
    tete = np.array(infos["tete"])
    R = b.oi.sq

    def plumage(rgb, P):
        v = rgb.max(-1)
        sat = (v - rgb.min(-1)) / np.maximum(v, 1e-4)
        x, z = np.nan_to_num(P[..., 0] - tete[0], nan=-9) / g, np.nan_to_num(P[..., 2], nan=9)
        nu = (x > -.02) & (np.nan_to_num(P[..., 2] - tete[2], nan=-9) / g > -.05) & (rgb[..., 0] > rgb[..., 1] * 1.45)      # crête, joues, barbillons
        nu |= (x > .025) & (np.nan_to_num(P[..., 2] - tete[2], nan=-9) / g > -.04)                                          # bec et œil
        nu |= z < .075                                                                                                       # pattes
        lum = rgb @ np.array((.3, .55, .15))
        return nu, lum

    def blanche(rgb, P):
        nu, lum = plumage(rgb, P)
        r = np.clip(.42 + lum[..., None] * .95, 0, .93) * np.array((1.0, .975, .92))
        return np.where(nu[..., None], rgb, r)

    def noire(rgb, P):
        nu, lum = plumage(rgb, P)
        r = (.015 + lum[..., None] * .17) * np.array((.92, 1.02, 1.0))
        return np.where(nu[..., None], rgb, r)

    def barree(rgb, P):
        nu, lum = plumage(rgb, P)
        x, y, zz = (np.nan_to_num(P[..., i]) for i in range(3))
        x, y, zz = x + .002 * np.sin(y * 900 + zz * 500), y, zz + .002 * np.sin(x * 800)          # bords de plume irréguliers
        rang = np.floor(zz * 85)
        cx, cy = np.floor(x * 55 + .5 * rang), np.floor(np.abs(y) * 60 + .37 * rang)
        h = np.abs(np.sin(cx * 12.9898 + cy * 78.233 + rang * 37.719) * 43758.5453) % 1           # une phase par plume
        q = np.sin(x * 760 + 2 * math.pi * h + .8 * np.sin(y * 900)) + .45 * np.sin(x * 2100 + 7 * h) * np.sin(zz * 1700)
        bande = C.lisse(-.55, .75, q)[..., None]
        r = (.12 + lum[..., None] * .70) * (1 - .48 * bande * (.6 + .4 * h[..., None]))
        return np.where(nu[..., None], rgb, r * np.array((1.0, .99, 1.0)))
    return dict(barree=barree, blanche=blanche, noire=noire)


def ecrit_robes(ident, o, dossier, robes):
    """T_<id>_couleur_<robe>.png à côté de la couleur de base (l'import Unreal en fait une instance de matériau chacune)."""
    base = bpy.data.images[f"T_{ident}_couleur"]
    w, h = base.size
    a = np.empty(w * h * 4, np.float32)
    base.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)
    P = positions_texels(o, w, 0)
    for nom, f in robes.items():
        av = a.copy()
        av[..., :3] = np.clip(f(a[..., :3], P), 0, 1)
        im = bpy.data.images.new(f"T_{ident}_couleur_{nom}", w, h, alpha=True)
        im.pixels.foreach_set(av.ravel())
        im.filepath_raw = str(dossier / "textures" / f"T_{ident}_couleur_{nom}.png")
        im.file_format = "PNG"
        im.save()
        bpy.data.images.remove(im)


def corrige_poule(b, p):
    """Aile repliée : la pose du modèle la tient haute et courte, comme un bras sur le poitrail. On la recule, on la descend et on allonge la main
    (les rémiges) le long du flanc jusque sous la queue ; déployée, on l'écarte du corps et on l'agrandit."""
    ech = {}
    referme = {"mort": .97, "touche": .4, "toilette": .92, "bain_de_poussiere": .4}.get(getattr(b, "clip", ""), 0.)
    for c, s in (("L", 1), ("R", -1)):
        if referme:                        # sous l'aile le corps du modèle est creux : à terre, on l'ouvre moins que la bête procédurale
            for n in ("aile_bras", "aile_avant", "aile_main"):
                i = p.sq.i[f"{n}_{c}"]
                cible = p.monde(p.sq.noms[p.sq.parent[i]])[0].T @ p.monde("poitrine")[0] @ b.oi.pli[f"{n}_{c}"]
                p.L[i] = C.slerp(p.L[i], cible, referme)
        o = ouverture(b, p, c)
        w = 1 - o
        k = p.sq.i[f"aile_bras_{c}"]
        p.t[k] = p.t[k] + w * np.array([-.050, -s * .006, -.022]) + o * np.array([0, s * .016, .004])
        for nom, ry, rz, dt in ((f"aile_bras_{c}", -6, 0, None), (f"aile_main_{c}", -4, 6 * s, (-.016, s * .001, 0.))):
            a, z = math.radians(ry * w), math.radians(rz * w)
            R = (np.array([[math.cos(z), -math.sin(z), 0], [math.sin(z), math.cos(z), 0], [0, 0, 1]])
                 @ np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]]))
            Rc = p.monde("poitrine")[0]
            p.oriente(nom, Rc @ R @ Rc.T @ p.monde(nom)[0])
            if dt:
                i = p.sq.i[nom]
                p.t[i] = p.t[i] + w * (p.monde(p.sq.noms[p.sq.parent[i]])[0].T @ Rc @ np.array(dt))
        ech[f"aile_bras_{c}"] = 1 + .38 * C.lisse(.15, .9, o)                    # déployée : envergure d'une poule (~60 cm)
        ech[f"aile_main_{c}"] = 1 + .30 * w
    return ech


# ------------------------------------------------------------------ le grand héron (modèle immobile, sans squelette, ailes pliées)
def courbe(P, n=40):
    """Courbe lisse (Catmull-Rom) passant par les points P, avec n échantillons par tronçon -> (points, position de chaque point de P)."""
    P = np.asarray(P, float)
    Q = np.concatenate([[2 * P[0] - P[1]], P, [2 * P[-1] - P[-2]]])
    res = []
    for k in range(len(P) - 1):
        a, b_, c, d = Q[k], Q[k + 1], Q[k + 2], Q[k + 3]
        for t in np.linspace(0, 1, n, endpoint=False):
            res.append(.5 * (2 * b_ + (c - a) * t + (2 * a - 5 * b_ + 4 * c - d) * t * t + (3 * b_ - 3 * c + d - a) * t ** 3))
    res.append(P[-1])
    return np.array(res), np.arange(len(P)) * n


def heron(b, src):
    oi, sq = b.oi, b.sq
    tg = lambda n: sq.tete[sq.i[n]]
    V = src.V
    x, y, z = V[:, 0], V[:, 1], V[:, 2]
    n = len(V)
    off = np.array([.133, 0, 0])
    res, total, pds = np.zeros_like(V), np.zeros(n), {}

    def ajoute(w, cible, parts):
        nonlocal res, total
        res += w[:, None] * cible
        total += w
        for k, p in parts.items():
            pds[k] = pds.get(k, 0) + w * p
    # ---- cou : relevé sur le modèle (repère de la source), porté sur notre S, un peu plus long (le grand héron bleu)
    cou_s = [(.040, 0, .615), (.108, 0, .690), (.134, 0, .757), (.098, 0, .825), (.075, 0, .882), (.108, 0, .917)]
    noms = ["cou1", "cou2", "cou3", "cou4", "cou5", "tete"]
    Cs, ks = courbe(cou_s)
    Ct, _ = courbe([tg(k) for k in noms])
    d2 = np.full(n, np.inf)
    ic = np.zeros(n, int)
    for k in range(len(Cs)):
        e = ((V - Cs[k]) ** 2).sum(1)
        m = e < d2
        d2[m], ic[m] = e[m], k
    d = np.sqrt(d2)
    Ts = C.unite(np.gradient(Cs, axis=0))
    Tt = C.unite(np.gradient(Ct, axis=0))
    ang = np.arctan2(Tt[:, 2], Tt[:, 0]) - np.arctan2(Ts[:, 2], Ts[:, 0])
    ang = (ang + math.pi) % (2 * math.pi) - math.pi
    o_ = V - Cs[ic]
    ca, sa = np.cos(ang[ic]), np.sin(ang[ic])
    cou_v = Ct[ic] + np.stack([ca * o_[:, 0] - sa * o_[:, 2], o_[:, 1], sa * o_[:, 0] + ca * o_[:, 2]], 1)
    s = ic / 40.                                                # 0 = cou1 ... 5 = tête
    tete = C.lisse(.848, .868, z) * C.lisse(.085, .105, x)       # crâne et bec en entier
    cou = np.maximum(C.lisse(.085, .055, d) * C.lisse(.10, .75, s) * C.lisse(.600, .665, z), tete)
    tete_v = V - np.array(cou_s[-1]) + tg("tete")
    # mandibule inférieure : sous la fente du bec
    fente = .898 - (x - .235) * .055
    bas = tete * C.lisse(.232, .250, x) * (z < fente)
    ajoute(tete - bas, tete_v, {"tete": 1})
    ajoute(bas, tete_v, {"bec_bas": 1})
    reste_cou = np.clip(cou - tete, 0, 1)
    seg = np.clip(s - .5, 0, 4.999)                             # chaque os tient le milieu de son tronçon, fondu aux articulations
    for k in range(6):
        w = np.clip(1 - np.abs(np.clip(s - .5, -.5, 4.5) - k), 0, 1) if k < 5 else C.lisse(4.0, 5.0, s - .0)
        if k == 0:
            w = np.where(s - .5 < 0, 1., w)
        if k == 4:
            w = np.where(s - .5 > 4, 1 - np.clip(s - 4.5, 0, 1), w)
        if k == 5:
            w = np.clip(s - 4.5, 0, 1)
        ajoute(reste_cou * w, cou_v, {noms[k]: 1})
    # ---- pattes : sous le corps ; chaque os porte son tronçon
    libre = 1 - cou
    for c, sc_ in (("L", 1), ("R", -1)):
        cote = (y * sc_ > 0).astype(float)
        hip = np.array((-.125, sc_ * .045, .465))
        kn = np.array((-.095, sc_ * .050, .395))
        hk = np.array((-.162, sc_ * .074, .248))
        ft = np.array((-.152, sc_ * .148, .016))
        h, ge, chv, pi = (np.array(q, float) for q in oi.patte_art[c])
        pz = np.array((pi[0], pi[1], .016))                     # la semelle du modèle est à z = 0
        # distance au plan (avant, haut) de la patte : le corps et les pointes d'ailes restent au corps
        P = np.stack([x, z], 1)
        dist = np.full(n, np.inf)
        for a, e in ((ft, hk), (hk, kn), (kn, hip)):
            a2, e2 = a[[0, 2]], e[[0, 2]]
            t = np.clip((P - a2) @ (e2 - a2) / ((e2 - a2) @ (e2 - a2)), 0, 1)
            dist = np.minimum(dist, np.linalg.norm(P - a2 - t[:, None] * (e2 - a2), axis=1))
        jambe_ = np.maximum(C.lisse(.215, .19, z), C.lisse(.052, .032, dist) * C.lisse(.455, .405, z) * C.lisse(.012, .03, np.abs(y)))
        jambe_ = jambe_ * cote * libre
        pied_ = jambe_ * C.lisse(.040, .022, z)
        doigts = pied_ * C.lisse(.012, .03, x - ft[0])
        pouce = pied_ * C.lisse(.008, .022, ft[0] - x)
        ajoute(pied_ - doigts - pouce, V - ft + pz, {f"pied_{c}": 1})
        ajoute(doigts, V - ft + pz, {f"doigts_{c}": 1})
        ajoute(pouce, V - ft + pz, {f"pouce_{c}": 1})
        tige = jambe_ - pied_
        u_tarse = C.lisse(.262, .236, z)
        u_cuisse = C.lisse(.375, .43, z)
        ajoute(tige * u_tarse, segment(V, hk, ft, chv, pz, 1.), {f"tarse_{c}": 1})
        ajoute(tige * (1 - u_tarse) * (1 - u_cuisse), segment(V, kn, hk, ge, chv, 1.), {f"jambe_{c}": 1})
        ajoute(tige * (1 - u_tarse) * u_cuisse, segment(V, hip, kn, h, ge, 1.), {f"cuisse_{c}": 1})
    # ---- corps : poitrine devant, bassin derrière, queue et bouts d'ailes
    corps = np.clip(1 - total, 0, 1)
    av = C.lisse(-.17, -.07, x)
    qu = C.lisse(-.27, -.34, x)
    ajoute(corps * av, V + off, {"poitrine": 1})
    ajoute(corps * (1 - av) * (1 - qu), V + off, {"bassin": 1})
    ajoute(corps * (1 - av) * qu, V + off, {"queue": 1})
    res /= np.maximum(total, 1e-9)[:, None]
    res[:, 2] = np.maximum(res[:, 2], 0)
    bec = res[np.argsort(-res[:, 0])[:20]].mean(0)
    return res, pds, dict(echelle=1.0, decalage=off.tolist(), tete=[float(v) for v in tg("tete")], bec=[round(float(v), 4) for v in bec])


def fend_bec(b, o):
    """Le bec de la source est d'un seul tenant : sans coupure, l'ouvrir étire une palmure entre les deux mandibules.
    On fend le maillage le long de la fente, puis on ferme chaque moitié."""
    T, S = b.sq.tete[b.sq.i["tete"]], np.array((.108, 0, .917))        # la tête est portée d'un bloc : retour au repère de la source
    noms = [g.name for g in o.vertex_groups]
    it, ib = noms.index("tete"), noms.index("bec_bas")
    bm = bmesh.new()
    bm.from_mesh(o.data)
    dl = bm.verts.layers.deform.active
    uvs = list(bm.loops.layers.uv.values())
    src = lambda v: np.array(v.co) - T + S
    bec = lambda v: v[dl].get(it, 0) + v[dl].get(ib, 0) > .99 and src(v)[0] > .232

    def dessous(f):
        c = np.mean([src(v) for v in f.verts], axis=0)
        return c[2] < .898 - (c[0] - .235) * .055
    faces = [f for f in bm.faces if all(bec(v) for v in f.verts)]
    bas = {f for f in faces if dessous(f)}
    fente = [e for e in bm.edges if len(e.link_faces) == 2 and all(bec(v) for v in e.verts)
             and (e.link_faces[0] in bas) != (e.link_faces[1] in bas)]
    bmesh.ops.split_edges(bm, edges=fente)
    for v in {v for f in faces for v in f.verts}:
        cotes = {f in bas for f in v.link_faces}
        if len(cotes) > 1:
            continue                                                  # commissure : reste commune
        r = float(C.lisse(.232, .250, src(v)[0])) if True in cotes else 0.
        v[dl][it] = 1 - r
        v[dl][ib] = r
    bords = [e for e in bm.edges if e.is_boundary and all(bec(v) for v in e.verts)]
    bouchons = bmesh.ops.holes_fill(bm, edges=bords, sides=0)["faces"]
    for f in bouchons:                                                # UV et matière prises sur la face voisine
        voisine = next(g for e in f.edges for g in e.link_faces if g is not f)
        f.material_index, f.smooth = voisine.material_index, False
        for l in f.loops:
            autre = next((q for q in l.vert.link_loops if q.face not in bouchons), None)
            if autre:
                for u in uvs:
                    l[u].uv = autre[u].uv
    bmesh.ops.triangulate(bm, faces=bouchons)
    bm.to_mesh(o.data)
    bm.free()
    log("bec fendu :", len(fente), "arêtes,", len(bouchons), "faces de fermeture")


def ailes_heron(b, ao, o, dossier, infos):
    """Ajoute les ailes déployables de la bête procédurale (cachées dans le corps quand elles sont repliées)."""
    fend_bec(b, o)
    ident = "grand_heron"
    ma = b.maillage()
    o2, uv, dep = O.objet("ailes", ma, b.sq, ao)
    part = ma.tableaux()[3]
    alb, nor, orm = O.textures(o2, uv, dep, 1024, part, ma.parts, b.peintre())
    lum = (alb @ np.array((.3, .55, .15), np.float32))[..., None]             # au ton du dos du modèle : ardoise, moins saturé
    alb = np.clip(alb * .35 + lum * np.array((.60, .68, .80), np.float32), 0, 1).astype(np.float32)
    td = dossier / "textures"
    ims = [O.image(f"T_{ident}_couleur_ailes_1", alb, td), O.image(f"T_{ident}_normale_1", nor, td, True), O.image(f"T_{ident}_orm_1", orm, td, True)]
    o2.data.materials.clear()
    o2.data.materials.append(O.matiere(f"MI_{ident}_1", *ims))
    noms = [g.name for g in o2.vertex_groups]
    aile = ("aile_", "cb_", "ca_", "cm_", "p_", "s_", "t_")
    garde = [sum(g.weight for g in v.groups if noms[g.group].startswith(aile)) > .6 for v in o2.data.vertices]
    bm = bmesh.new()
    bm.from_mesh(o2.data)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not garde[v.index]], context="VERTS")
    bm.to_mesh(o2.data)
    bm.free()
    log("ailes procédurales", O.triangles(o2), "triangles")
    for m in list(o2.modifiers):
        o2.modifiers.remove(m)
    o2.data.uv_layers[0].name = o.data.uv_layers[0].name
    O.seul(o, o2)
    bpy.ops.object.join()
    return o


def teinte_heron(b, infos):
    """Le modèle est un héron cendré : on le reteint en grand héron bleu (cou brun rosé, cuisses et épaule rousses, dos ardoise)."""
    tg = lambda n: b.sq.tete[b.sq.i[n]]
    cou = np.array([tg(k) for k in ("cou1", "cou2", "cou3", "cou4", "cou5", "tete")])
    ordre = np.argsort(cou[:, 2])

    def f(rgb, P):
        x, y, z = (np.nan_to_num(P[..., i], nan=-9) for i in range(3))
        v = rgb.max(-1)
        sat = (v - rgb.min(-1)) / np.maximum(v, 1e-4)
        lum = rgb @ np.array((.3, .55, .15))
        r = rgb.copy()

        def vers_(masque, coul, force=1.):
            m = np.clip(masque * force, 0, 1)[..., None]
            return r * (1 - m) + coul * m
        gris = C.lisse(.32, .18, sat)
        corps = gris * C.lisse(.93, .82, v) * C.lisse(.12, .22, v) * C.lisse(.30, .40, z) * C.lisse(.72, .66, z)
        r = vers_(corps, lum[..., None] * np.array((.56, .65, .80)), .92)                     # dos et ailes ardoise bleutée (pâle, il passait pour blanc de loin)
        devant = x - np.interp(z, cou[ordre, 2], cou[ordre, 0])
        cou_ = gris * C.lisse(.30, .45, v) * C.lisse(.62, .69, z) * C.lisse(.905, .880, z) * C.lisse(.05, .10, x) * C.lisse(.028, .004, devant)
        r = vers_(cou_, lum[..., None] * np.array((.64, .52, .47)), .95)                        # côtés et arrière du cou brun rosé
        cuisse = C.lisse(.335, .36, z) * C.lisse(.475, .44, z) * C.lisse(-.095, -.055, x) * C.lisse(.07, .04, x) * C.lisse(.12, .09, np.abs(y))
        r = vers_(cuisse * C.lisse(.10, .2, v), (.22 + lum[..., None] * .80) * np.array((.62, .37, .24)), .9)   # cuisses rousses
        ep = np.sqrt((x - .125) ** 2 + (z - .655) ** 2)
        epaule = C.lisse(.075, .045, ep) * C.lisse(.04, .06, np.abs(y))
        r = vers_(epaule * C.lisse(.45, .25, v) * C.lisse(.63, .68, z), (.10 + lum[..., None]) * np.array((.66, .36, .22)), .85)   # poignet marron
        pattes = C.lisse(.34, .31, z) * C.lisse(.02, .05, sat)
        r = vers_(pattes, r * np.array((.86, .76, .70)), 1.)                                    # pattes brun grisâtre
        return r
    return f


def corrige_heron(b, p):
    ech = {}
    for c, s in (("L", 1), ("R", -1)):
        o = ouverture(b, p, c)
        ech[f"aile_bras_{c}"] = .02 + .98 * float(C.lisse(.14, .45, o))
    k = p.sq.i["bec_bas"]                                           # le bec du modèle est fendu plus loin : le même angle bâillait trop
    p.L[k] = C.slerp(np.eye(3), p.L[k], .5)
    return ech


# ------------------------------------------------------------------ l'alligator (squelette de la source aux noms illisibles, gueule ouverte au repos)
def alligator(b, src):
    sq = b.sq
    tg = lambda n: sq.tete[sq.i[n]].copy()
    V = src.V
    x, y, z = V[:, 0], V[:, 1], V[:, 2]
    n = len(V)
    ymil, sol, g_y, g_z, g_p = -.13, .585, .34, .29, .31
    # longueur : bout de la queue, hanches, épaules, crâne, bout du museau -> les nôtres
    XS, XT = (-4.22, .52, 2.74, 3.41, 4.60), (-1.99, -.36, .33, .56, 1.06)
    ZS = ((-4.22, -2.2, -.6, 1.4, 2.6, 3.4, 4.6), (1.28, 1.38, 1.43, 1.45, 1.42, 1.35, 1.27))          # mi-hauteur de la source
    ZT = ((-1.99, -1.0, -.36, .4, .56, 1.06), (.238, .237, .225, .212, .238, .250))                     # et la nôtre

    def tronc(P):
        xt = np.interp(P[:, 0], XS, XT)
        return np.stack([xt, (P[:, 1] - ymil) * g_y, np.interp(xt, *ZT) + g_z * (P[:, 2] - np.interp(P[:, 0], *ZS))], 1)
    S = {k: v for k, v in src.tete.items()}
    N = src.nom
    res, total, pds = np.zeros_like(V), np.zeros(n), {}

    def ajoute(w, cible, parts):
        nonlocal res, total
        res += w[:, None] * cible
        total += w
        for k, p in parts.items():
            pds[k] = pds.get(k, 0) + w * p
    # ---- pattes : les articulations du modèle (le squelette garde nos noms ; les cibles des pattes suivent)
    pattes = dict(avR=("_086", "_087", "_088"), avL=("_090", "_091", "_092"), arL=("_070", "_071", "_072"), arR=("_074", "_075", "_076"))
    w_pattes = np.zeros(n)
    for k, os_ in pattes.items():
        c, av = k[2], k[:2] == "av"
        hs, ks, as_ = (S[N(o)] for o in os_)
        wp = src.poids(os_[2])
        bout_s = V[wp > .5][np.argsort(-V[wp > .5][:, 0])[:40]].mean(0)          # les doigts, devant
        h = tronc(hs[None])[0]
        ge = np.array((np.interp(ks[0], XS, XT), (ks[1] - ymil) * g_y * 1.25, g_p * (ks[2] - sol)))
        ch = np.array((np.interp(as_[0], XS, XT), (as_[1] - ymil) * g_y * 1.22, g_p * (as_[2] - sol)))
        pi = np.array((np.interp(bout_s[0], XS, XT), (bout_s[1] - ymil) * g_y * 1.22, .022))
        nb = ("bras_", "avant_", "main_") if av else ("cuisse_", "jambe_", "pied_")
        for nom, q in zip(nb, (h, ge, ch)):
            sq.tete[sq.i[nom + c]] = q
        b.patte[k] = [h, ge, ch, pi]
        for o_, nom, seg in ((os_[0], nb[0], (hs, ks, h, ge)), (os_[1], nb[1], (ks, as_, ge, ch))):
            w = src.poids(o_)
            ajoute(w, segment(V, *seg, g_p), {nom + c: 1})
            w_pattes += w
        w = src.poids(os_[2])
        ajoute(w, rigide(V, as_, ch, g_p), {nb[2] + c: 1})
        w_pattes += w
    # ---- tête : gueule refermée (mandibule tournée autour de la charnière), puis tronc et queue répartis le long de l'axe
    bas = np.clip(src.poids("_0103", "_0102") + .5 * src.poids("_096"), 0, 1)
    H = S[N("_0102")]
    a = math.radians(b.ferme) * bas * C.lisse(H[0] - .10, H[0] + .25, x)
    Vf = V.copy()
    dx, dz = x - H[0], z - H[2]
    Vf[:, 0] = H[0] + dx * np.cos(a) - dz * np.sin(a)
    Vf[:, 2] = H[2] + dx * np.sin(a) + dz * np.cos(a)
    T = tronc(Vf)
    reste = np.clip(1 - w_pattes, 0, 1)
    machoire = reste * bas * C.lisse(3.15, 3.5, x)
    sq.tete[sq.i["machoire"]] = tronc(H[None])[0]
    ajoute(machoire, T, {"machoire": 1})
    reste = reste - machoire
    ordre = [f"queue{i}" for i in range(9, 0, -1)] + ["bassin", "lombes", "torse", "cou", "tete"]
    bornes = [-1.84, -1.69, -1.53, -1.37, -1.21, -1.04, -.87, -.70, -.52, -.12, .14, .40, .555]
    xt = T[:, 0]
    marches = [np.ones(n)] + [C.lisse(q - h, q + h, xt) for q, h in zip(bornes, [.07] * 8 + [.08, .11, .11, .10, .06])] + [np.zeros(n)]
    for k, nom in enumerate(ordre):
        ajoute(reste * np.clip(marches[k] - marches[k + 1], 0, 1), T, {nom: 1})
    res /= np.maximum(total, 1e-9)[:, None]
    zmin = float(res[:, 2].min())
    log("points bas du maillage", round(zmin, 4))
    res[:, 2] -= min(0., zmin)
    bec = res[np.argsort(-res[:, 0])[:40]].mean(0)
    return res, pds, dict(echelle=[g_y, g_z], charniere=[float(v) for v in sq.tete[sq.i["machoire"]]], museau=[round(float(v), 4) for v in bec])


def teinte_alligator(b, infos):
    """Le modèle est gris bleuté : un alligator d'Amérique est olive très sombre, flancs et mâchoires plus pâles."""
    def f(rgb, P):
        lum = rgb @ np.array((.3, .55, .15))
        z = np.nan_to_num(P[..., 2], nan=.2)
        chair = C.lisse(1.09, 1.19, rgb[..., 0] / np.maximum(rgb[..., 1], .02)) * C.lisse(.54, .60, np.nan_to_num(P[..., 0], nan=0.))
        chair = (chair * C.lisse(.07, .13, lum))[..., None]
        r = rgb * .45 + lum[..., None] * .55
        r = r * np.array((.96, .99, .86)) * (.80 - .14 * C.lisse(.24, .36, z))[..., None]      # olive presque noir, dos le plus sombre
        x = np.nan_to_num(P[..., 0], nan=0.)
        pale = np.maximum(C.lisse(.150, .095, z), C.lisse(.56, .68, x) * C.lisse(.232, .205, z))  # ventre et joues de la mâchoire
        pale = pale * C.lisse(.185, .15, np.abs(np.nan_to_num(P[..., 1], nan=0.)))          # pas les pattes ni les doigts
        pale = (pale * C.lisse(.04, .12, lum))[..., None]
        gris = (r @ np.array((.3, .55, .15)))[..., None]                                  # crème, pas jaune d'œuf
        r = r + pale * (gris * np.array((1.12, 1.08, .90)) * .42 + r * .55 - r)             # ventre crème, pas blanc au soleil
        return r + chair * (np.minimum(lum[..., None] * np.array((2.6, 2.25, 1.85)), .80) - r)     # gueule rose pâle
    return f


def ecailles_alligator(b, ao, o, dossier, infos):
    """La tête de la source est lisse : écailles en relief (normales), sillons et tirage par écaille (couleur), peau plus ou moins luisante
    (rugosité), calculés dans l'espace de la bête. Plaques larges sur le dessus du museau, petites écailles sur les joues, rangs sur la
    mâchoire du bas, crème à barres sombres comme sur les photos ; corps : normales renforcées et écailles des flancs marquées."""
    from alligator import voronoi, bruit
    me = o.data
    noms = ("couleur", "normale", "orm")
    ims = {n: bpy.data.images[f"T_alligator_{n}"] for n in noms}
    w = ims["couleur"].size[0]
    tex = {}
    for n in noms:
        assert tuple(ims[n].size) == (w, w)
        a = np.empty(w * w * 4, np.float32)
        ims[n].pixels.foreach_get(a)
        tex[n] = a.reshape(w, w, 4)
    uvl = np.empty(len(me.loops) * 2)
    me.uv_layers[0].uv.foreach_get("vector", uvl)
    uvl = uvl.reshape(-1, 2)
    uv = [[tuple(uvl[i]) for i in p.loop_indices] for p in me.polygons]
    r = O.raster(o, uv, range(len(me.polygons)), w)
    j, P, N, T, B = r["j"], r["P"], r["N"], r["T"], r["B"]
    ig = o.vertex_groups["machoire"].index
    wm = np.array([sum(g.weight for g in v.groups if g.group == ig) for v in me.vertices])
    bas = wm[r["v"]]                                                     # mâchoire du bas
    rgb = tex["couleur"][j][:, :3].astype(float)
    lum = rgb @ np.array((.3, .55, .15))
    x, y = P[:, 0], P[:, 1]
    tete = C.lisse(.43, .53, x)
    # les yeux de la source : iris jaune, repéré sur la couleur (leur place n'est pas celle de la bête procédurale)
    iris = (x > .5) & (x < .75) & (P[:, 2] > .33) & (rgb[:, 0] > rgb[:, 2] * 1.5) & (rgb[:, 1] > rgb[:, 2] * 1.35) & (lum > .2)
    centre = np.median(np.stack([x, np.abs(y), P[:, 2]], 1)[iris], 0)
    log("yeux : centre", centre.round(3).tolist(), int(iris.sum()), "texels")
    # ni les yeux, ni l'intérieur rose de la gueule, ni les dents
    yeux = np.linalg.norm(np.stack([x, np.abs(y), P[:, 2]], 1) - centre, axis=1)
    chair = C.lisse(1.10, 1.17, rgb[:, 0] / np.maximum(rgb[:, 1], .02)) * C.lisse(.16, .24, lum) * C.lisse(.54, .60, x)
    dents = C.lisse(.46, .56, lum) * C.lisse(.60, .66, x)
    peau = (1 - chair) * (1 - dents) * C.lisse(.022, .036, yeux)
    dessus = C.lisse(.35, .75, N[:, 2]) * (1 - bas)
    joue = (1 - C.lisse(.35, .75, N[:, 2])) * (1 - bas)
    zone = dict(dessus=tete * dessus * peau, joue=tete * joue * peau, bas=tete * bas * peau, corps=(1 - tete) * peau)
    log("écailles :", len(P), "texels,", int((zone["dessus"] > .5).sum()), "dessus de tête,", int((zone["joue"] > .5).sum()), "joues,", int((zone["bas"] > .5).sum()), "mâchoire")

    def relief(Q):
        """-> (hauteur en m, sillons 0..1, tirage par écaille, sommet de l'écaille 0..1)."""
        h, sil, tir, som = (np.zeros(len(Q)) for _ in range(4))
        #        zone     étirement        1/taille  hauteur  largeur du sillon
        for nom, k, f, amp, lg in (("dessus", (1, 1.2, 1), 44., .0027, .20), ("joue", (1, 1, 1.45), 80., .0021, .22), ("bas", (1.1, 1, 2.1), 72., .0022, .22), ("corps", (1, 1, 1.3), 62., .0016, .20)):
            m = zone[nom] > .02
            if not m.any():
                continue
            d, t = voronoi(Q[m] * k, f)
            e = C.lisse(0., lg, d)
            z = zone[nom][m]
            h[m] += z * amp * (.8 * e + .2 * C.lisse(lg, .8, d))
            sil[m] += z * (1 - e)
            tir[m] += z * (t - .5)
            som[m] += z * C.lisse(.3, .75, d)
        # museau et front : bosses irrégulières et petites fosses
        m = (zone["dessus"] + zone["joue"]) > .02
        z = (zone["dessus"] + .5 * zone["joue"])[m]
        h[m] += z * (.0024 * bruit(Q[m], 30) + .0006 * bruit(Q[m], 120, 3))
        d, t = voronoi(Q[m] + 7.3, 125.)
        fosse = C.lisse(.80, .92, t) * C.lisse(.15, .45, d)
        h[m] -= z * .0014 * fosse
        sil[m] = np.maximum(sil[m], z * fosse * .8)
        return h, np.clip(sil, 0, 1), tir, np.clip(som, 0, 1)

    h0, sillon, tirage, sommet = relief(P)
    eps = .0016
    hu, hv = relief(P + T * eps)[0], relief(P + B * eps)[0]
    detail = C.unite(np.stack([-(hu - h0) / eps, -(hv - h0) / eps, np.ones_like(h0)], 1))
    # normales : celles de la source (renforcées), plus les écailles
    n0 = tex["normale"][j][:, :3].astype(float) * 2 - 1
    n0[:, :2] *= (1 + .45 * (1 - chair))[:, None]
    n0 = C.unite(n0)
    n = C.unite(np.stack([n0[:, 0] + detail[:, 0], n0[:, 1] + detail[:, 1], n0[:, 2] * detail[:, 2]], 1))
    # couleur : sillons sombres, teinte par écaille, crêtes à peine éclaircies
    c = rgb * .90 * (1 + .30 * tirage * (1 - .5 * zone["corps"]))[:, None] * (1 - .44 * sillon)[:, None]
    c += (.040 * sommet * (zone["dessus"] + .6 * zone["joue"]))[:, None] * np.array((1., .99, .88))
    grain = bruit(P, 30, 5)
    tache = C.lisse(.05, .45, bruit(P, 22, 2)) * zone["joue"]
    c = c * (1 - .30 * tache)[:, None]
    # mâchoire du bas : crème sur les côtés et dessous, barres sombres sous la lèvre (photos)
    creme = zone["bas"] * C.lisse(.60, .70, x) * C.lisse(.80, .25, N[:, 2])
    barres = C.lisse(.35, .9, np.sin(x * 2 * math.pi / .047 + 2.2 * bruit(P, 25, 4))) * C.lisse(-.30, .20, N[:, 2])
    fond = np.array((.68, .63, .47)) * (1 + .5 * tirage + .25 * grain)[:, None] * (1 - .42 * sillon)[:, None] * (1 - .66 * barres)[:, None]
    c = c + (.82 * creme)[:, None] * (fond - c)
    # gorge et bas du cou : la crème se poursuit sous la mâchoire, comme on la voit de profil sur les photos
    gorge = C.lisse(.28, .44, x) * (1 - C.lisse(.60, .70, x)) * C.lisse(.215, .135, P[:, 2]) * C.lisse(.20, .15, np.abs(y)) * peau
    c = c + (.62 * gorge)[:, None] * (fond * (1 + .3 * barres)[:, None] - c)
    # lèvre du haut : mouchetures pâles
    levre = zone["joue"] * C.lisse(.66, .76, x) * C.lisse(.30, -.15, N[:, 2]) * C.lisse(.05, .35, bruit(P, 48, 6))
    c = c + (.45 * levre)[:, None] * (np.array((.45, .41, .28)) - c)
    orm = tex["orm"][j][:, :3].astype(float)
    rug = orm[:, 1] * .82 * (1 + .1 * chair) - .1 * chair                                   # peau un peu mouillée
    rt = .52 + .26 * sillon + .05 * tirage
    m_tete = np.clip(zone["dessus"] + zone["joue"] + zone["bas"], 0, 1)
    orm[:, 1] = np.clip(rug * (1 - m_tete) + rt * m_tete, .28, .85)
    orm[:, 2] = 0
    tex["couleur"][j[0], j[1], :3] = np.clip(c, 0, 1)
    tex["normale"][j[0], j[1], :3] = n * .5 + .5
    tex["orm"][j[0], j[1], :3] = orm
    for nom in noms:
        a = tex[nom]
        a[..., :3] = O.dilate(a[..., :3], r["fait"], 8)
        ims[nom].pixels.foreach_set(a.ravel())
        ims[nom].save()
    return o


BETES = {"alligator": dict(fn=alligator, avant=(0, .535, -.845), haut=(0, .845, .535), filtre="defaultMat", reduire=46000, rugosite=.5, teinte=teinte_alligator, apres=ecailles_alligator),
         "grand_heron": dict(fn=heron, avant=(-1, 0, 0), haut=(0, 0, 1), rugosite=.7, reduire=42000, teinte=teinte_heron, apres=ailes_heron, corrige=corrige_heron),
         "poule": dict(fn=poule, avant=(0, -1, 0), haut=(1, 0, 0), decoupe=True, rugosite=.75, teinte=teinte_poule, corrige=corrige_poule, robes=robes_poule)}


# ------------------------------------------------------------------ corrections des clips
def ouverture(b, p, c):
    """0 aile repliée .. 1 aile déployée : distance de l'humérus à sa pose repliée (un battement ne la referme pas)."""
    k = p.sq.i[f"aile_bras_{c}"]
    ang = lambda R: math.acos(float(np.clip((np.trace(R) - 1) / 2, -1, 1)))
    pli = b.oi.pli[f"aile_bras_{c}"]
    return float(np.clip(ang(p.L[k].T @ pli) / max(ang(pli), 1e-3), 0, 1))


def releveur(o, sq, pattes=("cuisse", "jambe", "tarse", "pied", "doigts", "pouce", "aile_", "cb_", "ca_", "cm_", "p_", "s_", "t_"), n=2500):
    """Fonction qui relève le bassin quand le CORPS (ni les pattes ni les ailes) passe sous le sol : le modèle est plus ventru que la bête procédurale."""
    me = o.data
    noms = [g.name for g in o.vertex_groups]
    W = np.zeros((len(me.vertices), len(sq)))
    for v in me.vertices:
        for g in v.groups:
            W[v.index, sq.i[noms[g.group]]] = g.weight
    V = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", V)
    V = V.reshape(-1, 3)
    corps = W[:, [sq.i[x] for x in sq.noms if x.startswith(pattes)]].sum(1) < .3
    i = np.nonzero(corps)[0]
    i = i[::max(1, len(i) // n)]
    V, W = V[i], W[i]
    os_ = np.nonzero(W.sum(0))[0]

    def relever(pose, marge=-.004, poids=1.):
        R, P = pose.tous()
        z = sum(W[:, k] * (P[k, 2] + (V - sq.tete[k]) @ R[k][2]) for k in os_)
        bas = float(z.min())
        if bas < marge:
            pose.t[sq.i["bassin"]][2] += poids * (marge - bas)
    return relever


def poids_par_os(o, sq):
    noms = [g.name for g in o.vertex_groups]
    W = np.zeros((len(o.data.vertices), len(sq)))
    for v in o.data.vertices:
        for g in v.groups:
            W[v.index, sq.i[noms[g.group]]] = g.weight
    V = np.empty(len(o.data.vertices) * 3)
    o.data.vertices.foreach_get("co", V)
    return V.reshape(-1, 3), W


class TeteHorsDuCorps:
    """Le modèle est plus rond que la bête procédurale : la tête qui lissait le poitrail ou le dos y entrait. On relève à chaque image de combien
    elle pénètre dans le plumage et on écarte d'autant sa cible (tx, ty, tz de anim_oiseau.pose), lissé d'une image à l'autre."""

    def __init__(self, b, o, module, corrige):
        from mathutils.bvhtree import BVHTree
        self.sq, self.module, self.pose, self.L = b.sq, module, module.pose, b.fiche.L
        self.ecart = np.zeros(3)
        module.pose = lambda oi, **k: self.pose(oi, **self._ecarte(k))
        sq = b.sq
        V, W = poids_par_os(o, sq)
        os_tete = [sq.i[n] for n in ("tete", "bec_bas", "huppe", "oeil_L", "oeil_R") if n in sq.i]
        tete = W[:, os_tete].sum(1)
        autre = W[:, [sq.i[n] for n in sq.noms if n.startswith(("cou", "cuisse", "jambe", "tarse", "pied", "doigts", "pouce"))]].sum(1)
        # la boule de la tête, sans le bout du bec (il doit toucher les plumes)
        pts = V[tete > .8]
        pts = pts[pts[:, 0] < np.quantile(pts[:, 0], .72)]
        self.pts = pts[::max(1, len(pts) // 160)]
        # le corps et les ailes repliées, au repos debout, dans le repère de la poitrine
        p = self.pose(b.oi)
        b.clip = ""
        ech = corrige(b, p)                                       # l'aile telle qu'elle est posée en jeu, pas celle de la bête procédurale
        R, P = p.tous()
        Q = np.zeros_like(V)
        for k in np.nonzero(W.sum(0))[0]:
            Q += W[:, k, None] * (P[k] + ech.get(sq.noms[k], 1.) * (V - sq.tete[k]) @ R[k].T)
        R0, P0 = p.monde("poitrine")
        Q = (Q - P0) @ R0
        garde = (tete + autre) < .25
        faces = [list(f.vertices) for f in o.data.polygons if all(garde[i] for i in f.vertices)]
        self.arbre = BVHTree.FromPolygons(Q.tolist(), faces)

    clip = ""

    def _ecarte(self, k):
        k = dict(k)
        if self.clip == "toilette":
            # le poitrail et le dos du modèle sont bien plus pleins : au geste entier la tête disparaissait dedans (jusqu'à 92 % de ses points)
            for n, f in (("t_tangage", .45), ("t_lacet", .80), ("t_roulis", .8)):
                k[n] = k.get(n, 0.) * f
            if "formes" in k:
                k["formes"] = {n: v * {"bas": .35, "dos": .55}.get(n, 1.) for n, v in k["formes"].items()}
        for i, n in enumerate(("tx", "ty", "tz")):
            k[n] = k.get(n, 0.) + self.ecart[i] / self.L
        return k

    def enfonce(self, p, marge):
        """Vecteur (m, repère de la poitrine) qui sortirait la tête du corps."""
        R, P = p.monde("tete")
        R0, P0 = p.monde("poitrine")
        Q = (P + (self.pts - self.sq.tete[self.sq.i["tete"]]) @ R.T - P0) @ R0
        somme, poids, pire = np.zeros(3), 0., 0.
        for q in Q:
            loc, n, _, _ = self.arbre.find_nearest(q.tolist(), .09)
            if loc is None:
                continue
            d = -float((q - np.array(loc)) @ np.array(n)) - marge
            if d > 0:
                somme += d * np.array(n)
                poids += d
                pire = max(pire, d)
        return somme / max(np.linalg.norm(somme), 1e-9) * pire if pire else somme

    def ecarts(self, a, marge):
        """Écart à appliquer à chaque image du clip."""
        res = []
        for i in range(a.images + 1):
            self.ecart = np.zeros(3)
            for _ in range(7):
                v = self.enfonce(a.f(i / a.images), marge)
                if np.linalg.norm(v) < .002:
                    break
                self.ecart = self.ecart + v
            res.append(self.ecart)
        res = np.array(res)
        for _ in range(3):                                        # à-coups effacés
            av = np.concatenate([res[-2:-1] if a.boucle else res[:1], res[:-1]])
            ap = np.concatenate([res[1:], res[1:2] if a.boucle else res[-1:]])
            res = .5 * res + .25 * (av + ap)
        self.ecart = np.zeros(3)
        return res


def ailes_au_dessus_du_sol(o, sq):
    """À terre (mort, touché), l'aile de dessous passait à travers le sol : on la resserre contre le corps d'autant qu'il faut."""
    V, W = poids_par_os(o, sq)
    cotes = []
    for c in "LR":
        chaine = {sq.i[f"aile_bras_{c}"]}
        for k in range(len(sq)):
            if sq.parent[k] in chaine:
                chaine.add(k)
        i = np.nonzero(W[:, list(chaine)].sum(1) > .5)[0]
        i = i[::max(1, len(i) // 900)]
        cotes.append((f"aile_bras_{c}", sq.i[f"aile_bras_{c}"], V[i], W[i] / W[i].sum(1, keepdims=True)))

    def serrer(p, ech, marge=-.008):
        R, P = p.tous()
        for nom, b0, Vi, Wi in cotes:
            d = sum(Wi[:, k] * (P[k, 2] - P[b0, 2] + (Vi - sq.tete[k]) @ R[k][2]) for k in np.nonzero(Wi.sum(0))[0])
            e = ech.get(nom, 1.)
            bas = float((P[b0, 2] + e * d).min())
            if bas < marge and float((e * d).min()) < 0:
                ech[nom] = max(.02, float(np.min((P[b0, 2] - marge) / np.maximum(-d[d < 0], 1e-6))))
    return serrer


def action_corrigee(b, ao, a, corrige, relever=None, ecarts=None, serrer=None):
    """O.action, avec corrige(b, pose) -> {os: échelle} appliqué à chaque image et écrit en clés d'échelle.
    ecarts : (TeteHorsDuCorps, écart de chaque image) ; serrer : ailes au-dessus du sol."""
    f, ech = a.f, []

    def g(t):
        if ecarts:
            ecarts[0].ecart = ecarts[1][int(round(t * a.images))]
        p = f(t)
        e = corrige(b, p)
        ech.append(e)
        if relever:
            # dans l'eau il n'y a pas de sol : relever le corps faisait flotter l'alligator en l'air, pattes pendantes
            eau = getattr(a, "eau", None)
            poids = 0. if eau is True else 1 - C.lisse(.18, .65, t) if eau == "sol_puis_eau" else C.lisse(.45, .9, t) if eau == "eau_puis_sol" else 1.
            if poids > 0:
                relever(p, poids=float(poids))
        if serrer:
            serrer(p, e)
        return p
    a.f = g
    act = O.action(ao, a)
    a.f = f
    if ecarts:
        ecarts[0].ecart = np.zeros(3)
    sac = act.layers[0].strips[0].channelbags[0]
    n = len(ech)
    for nom in sorted({n for e in ech for n in e}):
        for c in range(3):
            fc = sac.fcurves.new(f'pose.bones["{nom}"].scale', index=c)
            fc.keyframe_points.add(n)
            fc.keyframe_points.foreach_set("co", [x for i, e in enumerate(ech) for x in (float(i), float(e.get(nom, 1.)))])
            fc.keyframe_points.foreach_set("interpolation", [1] * n)
            fc.update()


def repos(ao):
    O.repos(ao)
    for pb in ao.pose.bones:
        pb.scale = (1, 1, 1)
    bpy.context.view_layer.update()


def points_bas(ao, o, anims, pas=8):
    """Hauteur du sommet le plus bas de chaque clip (contrôle des traversées du sol)."""
    noms = [g.name for g in o.vertex_groups]
    pattes = ("cuisse", "jambe", "tarse", "pied", "doigts", "pouce", "bras", "avant_", "main_")
    corps = np.array([sum(g.weight for g in v.groups if noms[g.group].startswith(pattes)) < .3 for v in o.data.vertices])
    res = {}
    for a in anims:
        z, zc = [], []
        for i in np.linspace(0, a.images, pas).astype(int):
            O.joue(ao, a.nom, int(i))
            e = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
            me = e.to_mesh()
            co = np.empty(len(me.vertices) * 3)
            me.vertices.foreach_get("co", co)
            e.to_mesh_clear()
            z.append(float(co[2::3].min()))
            zc.append(float(co[2::3][corps].min()))
        res[a.nom] = (min(z), min(zc))
    repos(ao)
    return res


# ------------------------------------------------------------------ construction
def construit(ident, opt):
    cfg = json.loads((RACINE / "data" / "faune" / "modeles_externes.json").read_text(encoding="utf-8"))[ident]
    chemin = RACINE / cfg["fichier"]
    if not chemin.exists():
        log(ident, "modèle externe absent (", chemin, ") : la bête procédurale reste le repli")
        return None
    r = BETES[ident]
    O.vide()
    b = familles.bete(ident)
    b.ferme = 23.4                                                  # fermeture de la gueule de l'alligator source (degrés)
    dossier = C.SORTIE / ident / "photo"
    dossier.mkdir(parents=True, exist_ok=True)
    src = Source(chemin, r["avant"], r["haut"], r.get("filtre"), r.get("reduire"))
    V, pds, infos = r["fn"](b, src)
    ao = O.armature(f"SK_{ident}", b.sq, long=b.taille * .06)
    o = objet(ident, ao, V, src, pds, soude=r.get("soude", 1e-5))
    log(ident, "objet", O.triangles(o), "triangles", [round(float(v), 3) for v in o.dimensions], "z min", round(float(V[:, 2].min()), 4))
    budget = cfg["triangles"]
    if O.triangles(o) > budget[0]:
        haute = o
        o = O.reduit(haute, ao, budget[0], f"M_{ident}_r")
        bpy.data.objects.remove(haute)
        o.name = f"M_{ident}"
        log(ident, "décimé à", O.triangles(o))
    matieres(ident, o, dossier, cfg["texture_px"], r["teinte"](b, infos) if "teinte" in r else None, r.get("rugosite", .65), r.get("decoupe", False))
    if "apres" in r:
        o = r["apres"](b, ao, o, dossier, infos)
    if "robes" in r:
        ecrit_robes(ident, o, dossier, r["robes"](b, infos))
    anims = b.animations()
    if opt["anims"]:
        anims = [a for a in anims if a.nom in opt["anims"]]
    relever = releveur(o, b.sq)
    hors = serrer = None
    if ident == "poule":
        import basse_cour
        hors = TeteHorsDuCorps(b, o, basse_cour, r["corrige"])
    if ident in ("poule", "grand_heron"):
        serrer = ailes_au_dessus_du_sol(o, b.sq)
    for a in anims:
        en_vol = a.nom.startswith(("vol", "envol", "atterrissage", "parade_vol"))
        ecarts = None
        if hors:
            hors.clip = a.nom
        if hors and not en_vol:
            e = hors.ecarts(a, {"dormir": .030, "toilette": .024}.get(a.nom, .012))
            if np.abs(e).max() > .002:
                ecarts = (hors, e)
                log(a.nom, ": tête écartée du corps de", round(float(np.linalg.norm(e, axis=1).max()) * 100, 1), "cm au plus")
        b.clip = a.nom
        action_corrigee(b, ao, a, r.get("corrige", lambda b, p: {}), None if en_vol else relever, ecarts, serrer if a.nom in ("mort", "touche") else None)
    repos(ao)
    log(ident, len(anims), "animations")
    if opt["sol"]:
        bas = points_bas(ao, o, anims)
        log(ident, "point le plus bas par clip (cm)", {n: (round(v * 100, 1), round(c * 100, 1)) for n, (v, c) in bas.items() if v < -.008})
    tri = O.triangles(o)
    lods = [O.reduit(o, ao, min(int(tri * .75 ** k), budget[k]), f"M_{ident}_LOD{k}") for k in (1, 2)]
    for x in lods:
        x.hide_render = x.hide_viewport = True
    points = b.points()
    if "bec" in infos and "bec" in points:
        points["bec"]["m"] = infos["bec"]
    info = dict(id=ident, famille=b.famille, squelette=b.sq.noms, parents=b.sq.parent,
                repos={n: [round(float(v), 5) for v in b.sq.tete[k]] for k, n in enumerate(b.sq.noms)},
                triangles=[tri] + [O.triangles(x) for x in lods], texture_px=cfg["texture_px"],
                dimensions_m=[round(float(v), 4) for v in o.dimensions], points=points,
                animations=[a.nom for a in anims],
                modele_externe=dict(**{k: cfg[k] for k in ("fichier", "auteur", "licence", "url")}, **infos))
    if opt["export"] and not opt["anims"]:
        repos(ao)
        O.exporte(dossier / f"SK_{ident}.glb", ao, o)
        for k, x in enumerate(lods, 1):
            x.hide_viewport = False
            O.exporte(dossier / f"SK_{ident}_LOD{k}.glb", ao, x, animations=False)
            x.hide_viewport = True
        repos(ao)
        log(ident, "GLB", round((dossier / f"SK_{ident}.glb").stat().st_size / 1e6, 2), "Mo")
        (dossier / "fiche.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    if opt["passe"]:
        jf = dossier / "passes.json"
        passes = json.loads(jf.read_text(encoding="utf-8")) if jf.exists() else []
        passes = [p for p in passes if p["passe"] != opt["passe"]] + [dict(passe=opt["passe"], note=opt["note"], planches=opt["planches"])]
        passes.sort(key=lambda p: p["passe"])
        jf.write_text(json.dumps(passes, ensure_ascii=False, indent=1), encoding="utf-8")
    pd = dossier / f"passe{opt['passe'] or 0}"
    if opt["planches"]:
        st = Pl.Studio(b.taille)
        st.expo = getattr(b, "expo", .9)
        noms = {a.nom for a in anims}
        if "modele" in opt["planches"]:
            vues = b.vues(ao)
            w, h = 560, 420
            img = np.zeros((h * math.ceil(len(vues) / 3), w * 3, 3), np.float32)
            for k, (leg, anim, image_, d, cible, dist) in enumerate(vues):
                if anim and anim.startswith("vol") and anim not in noms and "vol_court" in noms:
                    anim, image_ = "vol_court", 6
                if anim and anim in noms:
                    O.joue(ao, anim, image_)
                else:
                    repos(ao)
                st.vise(d, cible, dist)
                y, x = k // 3 * h, k % 3 * w
                img[y:y + h, x:x + w] = st.rend(w, h)
                Pl.ecrit(img, x + 6, y + 6, leg, 3, (0, 0, 0))
            repos(ao)
            Pl.enregistre(img, pd / "modele.png")
            if "robes" in r and "repos" in noms:
                tex = next(n for n in o.data.materials[0].node_tree.nodes if n.type == "TEX_IMAGE" and n.image.name == f"T_{ident}_couleur")
                base, noms_robes = tex.image, list(r["robes"](b, infos))
                img2 = np.zeros((h, w * len(noms_robes), 3), np.float32)
                for k, nom in enumerate(noms_robes):
                    tex.image = bpy.data.images.load(str(dossier / "textures" / f"T_{ident}_couleur_{nom}.png"))
                    O.joue(ao, "repos", 0)
                    st.vise(vues[1][3], vues[1][4], vues[1][5] * .8)
                    img2[:, k * w:(k + 1) * w] = st.rend(w, h)
                    Pl.ecrit(img2, k * w + 6, 6, nom, 3, (0, 0, 0))
                tex.image = base
                repos(ao)
                Pl.enregistre(img2, pd / "robes.png")
        if opt["gros"]:
            w, h = 840, 600
            cible, dist, suivre = b.cadre_anim()
            img = np.zeros((h * math.ceil(len(opt["gros"]) / 2), w * 2, 3), np.float32)
            for k, (nom, i) in enumerate(opt["gros"]):
                O.joue(ao, nom, i)
                anim = next(a for a in anims if a.nom == nom)
                c = suivre(anim.f(i / anim.images), cible)
                st.vise((.75, -.65, .28), c + np.array((.08 * b.taille, 0, 0)), dist * .9)
                y, x = k // 2 * h, k % 2 * w
                img[y:y + h, x:x + w] = st.rend(w, h)
                Pl.ecrit(img, x + 6, y + 6, f"{nom} {i}", 3, (0, 0, 0))
            repos(ao)
            Pl.enregistre(img, pd / "gros.png")
        if "anims" in opt["planches"]:
            for nom_vue, d in (("cote", (0.02, -1, .10)), ("trois_quarts", (.85, -.55, .42))):
                for k in range(0, len(anims), 7):
                    cible, dist, suivre = b.cadre_anim()
                    Pl.animations(pd / f"anim_{nom_vue}_{k // 7 + 1}.png", st, ao, anims[k:k + 7], d, cible, dist, n=8, suivre=suivre)
        log(ident, "planches", pd)
    return info


def options():
    a = sys.argv[sys.argv.index("--") + 1:]
    o = dict(ids=a[0].split(","), passe=None, planches=["modele"], anims=None, export=True, note="", sol=False, gros=None)
    i = 1
    while i < len(a):
        if a[i] == "--passe":
            o["passe"] = int(a[i + 1]); i += 1
        elif a[i] == "--planches":
            o["planches"] = [] if a[i + 1] == "non" else a[i + 1].split(","); i += 1
        elif a[i] == "--anims":
            o["anims"] = a[i + 1].split(","); i += 1
        elif a[i] == "--note":
            o["note"] = a[i + 1]; i += 1
        elif a[i] == "--sans-export":
            o["export"] = False
        elif a[i] == "--sol":
            o["sol"] = True
        elif a[i] == "--gros":                                     # gros plans : clip:image,clip:image (gros.png)
            o["gros"] = [(x.split(":")[0], int(x.split(":")[1])) for x in a[i + 1].split(",")]; i += 1
        i += 1
    return o


if __name__ == "__main__":
    opt = options()
    for i in opt["ids"]:
        construit(i, opt)
    log("fini", opt["ids"])
