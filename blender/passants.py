"""Passants animés : squelette propre (mètres, repère monde), clips Rocketbox recalés, variantes exportables.

Sert à `tools/export_passants.py` (FBX pour Unreal) et à l'aperçu animé de `blender/vie.py`.
Les personnages d'un même sexe partagent exactement le même squelette (mêmes os, mêmes positions de repos) :
un clip recalé sur un personnage convient donc à tous ceux du même sexe.

Repères : mètres, z vers le haut, le personnage regarde vers -y (comme les modules de la ville).
"""
import math
import random
import re

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

import people
import tetes_mh
from people import SRC, Body, drop, dress, jpeg, load, skin, zones

FPS = 30
# clip -> (mouvement Rocketbox sans préfixe, mouvement cyclique ?, translation du bassin retirée ?)
# noms sans accent : ils deviennent des noms d'assets Unreal
CLIPS = {
    "marche": ("walk_neutral_01", True, True),
    "flanerie": ("walk_stroll_01", True, True),
    "marche_lente": ("walk_slow_01", True, True),
    "attente": ("idle_look_around_01", False, False),
    "discussion": ("gestic_talk_neutral_01", False, False),
    "discussion_detendue": ("gestic_talk_relaxed_01", False, False),
    "telephone": ("cell_phone_textmessage", False, False),
    "assis": ("sit_chair_idle_relaxed_01", False, False),
}
LABEL = {"marche": "marche", "flanerie": "flânerie", "marche_lente": "marche lente", "attente": "attente", "discussion": "discussion",
         "discussion_detendue": "discussion détendue", "telephone": "téléphone", "assis": "assis"}
PELVIS = "Bip01 Pelvis"
REF = {}                                               # sexe -> hauteur du bassin dans le mouvement de référence


def gender(who):
    return people.sex(who)                             # F ou M, d'après le squelette


DOSSIERS = ("moves", "gestes")                         # gestes : 109 gestes de conversation (M8), version sur place, mêmes squelettes
GESTES = set()                                         # noms des clips venus de `gestes/`


def all_clips(g):
    """nom du clip -> mouvement Rocketbox, pour tous les mouvements présents pour ce sexe (les huit de CLIPS gardent leur nom français)."""
    alias = {v[0]: k for k, v in CLIPS.items()}
    out = {}
    for dossier in DOSSIERS:
        for f in sorted((SRC / dossier).glob(f"{g.lower()}_*.fbx")):
            stem = f.stem[2:]
            name = alias.get(stem, stem)
            if name in out:                            # même mouvement dans les deux dossiers : celui de `moves` reste
                continue
            if name not in CLIPS:                      # inconnu : cyclique si l'image finale reprend la première (détecté), sur place si c'est une marche
                CLIPS[name] = (stem, True, stem.startswith("walk_") and stem not in ("walk_start", "walk_stop"))
                LABEL[name] = stem.replace("_", " ")
            if dossier == "gestes":
                GESTES.add(name)
            out[name] = stem
    return out


def move_path(g, clip):
    if clip not in CLIPS:
        all_clips(g)
    for dossier in DOSSIERS:
        f = SRC / dossier / f"{g.lower()}_{CLIPS[clip][0]}.fbx"
        if f.exists():
            return f
    return SRC / "moves" / f"{g.lower()}_{CLIPS[clip][0]}.fbx"


def available(g):
    return list(all_clips(g))


def import_char(who):
    """Importe un personnage au repos. Renvoie (dossier, objets importés, armature, maillages fins)."""
    folder = SRC / who
    obs = load(next(folder.glob("*.fbx")))
    arm = next(o for o in obs if o.type == "ARMATURE")
    skins = [o for o in obs if o.type == "MESH"]
    fine = [o for o in skins if "hipoly" in o.name.lower()] or [max(skins, key=lambda o: len(o.data.polygons))]
    arm.animation_data_clear()
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix()
    bpy.context.view_layer.update()
    return folder, obs, arm, fine


# ------------------------------------------------------------------ squelette propre
def clean_rig(arm, name):
    """Copie de l'armature sans transformation d'objet : os en mètres, positions du monde, plus un os `root` à l'origine.

    Les fichiers Rocketbox sont en centimètres : l'armature importée porte une échelle de 0,01 et une rotation,
    ce qui donnerait un personnage décalé et mal mis à l'échelle dans Unreal."""
    W = arm.matrix_world
    ad = bpy.data.armatures.new(name)
    ob = bpy.data.objects.new(name, ad)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    eb = ad.edit_bones
    root = eb.new("root")
    root.head, root.tail = (0, 0, 0), (0, 0, .15)
    for b in arm.data.bones:                           # parents d'abord
        loc, rot, sc = (W @ b.matrix_local).decompose()
        e = eb.new(b.name)
        e.head, e.tail = (0, 0, 0), (0, .1, 0)           # une longueur non nulle est nécessaire pour que `matrix` donne le roulis
        e.matrix = Matrix.LocRotScale(loc, rot, None)
        e.length = max(b.length * sc.y, .012)
        e.parent = eb[b.parent.name] if b.parent else root
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob


def attach(rig, o, name):
    """Copie le maillage `o` (repère monde) et le lie au squelette propre."""
    me = o.data.copy()
    me.transform(o.matrix_world)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = rig
    m = ob.modifiers.new("Armature", "ARMATURE")
    m.object = rig
    return ob


# ------------------------------------------------------------------ recalage d'un clip
def pelvis_ref(g):
    """Hauteur du bassin du mouvement de référence (marche, 1re image), pour mettre les clips à l'échelle."""
    if g not in REF:
        obs = load(move_path(g, "marche"))
        src = next(o for o in obs if o.type == "ARMATURE")
        bpy.context.scene.frame_set(int(src.animation_data.action.frame_range[0]))
        bpy.context.view_layer.update()
        REF[g] = (src.matrix_world @ src.pose.bones[PELVIS].matrix).translation.z
        drop(obs)
    return REF[g]


def bake(rig, g, clip, name=None, window=None):
    """Crée sur `rig` l'action `clip` d'après le mouvement Rocketbox, recalé os par os.

    Les squelettes de personnage et de mouvement n'ont pas la même pose de repos : on recopie l'orientation
    absolue de chaque os et on garde les longueurs du personnage (voir people.take). Le bassin suit le mouvement ;
    pour les marches, la dérive horizontale est retirée (clip sur place : la vitesse est donnée par `info`).
    window = (début, fin) : sous-intervalle d'images du mouvement (les assis durent 37 s).
    Renvoie un dictionnaire : images, durée, cycle, vitesse, décalage du bassin."""
    name = name or clip
    _, loop, inplace = CLIPS[clip]
    sc = bpy.context.scene
    sc.render.fps = FPS
    ref = pelvis_ref(g)
    obs = load(move_path(g, clip))
    src = next(o for o in obs if o.type == "ARMATURE")
    f0, f1 = (int(x) for x in src.animation_data.action.frame_range)
    if window:
        f0, f1 = max(f0, window[0]), min(f1, window[1])
    rest = {pb.name: (pb.bone.matrix_local.copy(), pb.parent.name if pb.parent else None) for pb in rig.pose.bones}
    z_rest = rig.data.bones[PELVIS].head_local.z
    ratio = z_rest / ref
    rig.animation_data_create()
    act = bpy.data.actions.new(name)
    rig.animation_data.action = act
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    frames = list(range(f0, f1 + 1))
    # 1re passe : orientations absolues et trajet du bassin dans le mouvement
    rots, pel = [], []
    for f in frames:
        sc.frame_set(f)
        bpy.context.view_layer.update()
        W = src.matrix_world
        rots.append({q.name: (W @ q.matrix).to_quaternion() for q in src.pose.bones if q.name in rest})
        pel.append((W @ src.pose.bones[PELVIS].matrix).translation.copy())
    pel = np.array([tuple(p) for p in pel])
    drift = pel[-1, :2] - pel[0, :2]
    span = max(1, f1 - f0)
    # cycle : la dernière image reprend la première (marche) ; on la retire pour boucler sans à-coup
    cyc = loop
    if loop:
        d = max(math.degrees(rots[0][k].rotation_difference(rots[-1][k]).angle) for k in rots[0])
        cyc = d < 3.
    keep = frames[:-1] if cyc else frames
    prev, out = {}, []
    for i, f in enumerate(frames):
        if f not in keep:
            continue
        new = {}
        T = Vector(pel[i] * 1.)
        T.z *= ratio
        if inplace:
            T.x -= drift[0] * (f - f0) / span
            T.y -= drift[1] * (f - f0) / span
        for pb in rig.pose.bones:                      # parents d'abord
            Mrest, par = rest[pb.name]
            pp = rest[par][0] if par else None
            M = new[par] @ pp.inverted() @ Mrest if par else Mrest.copy()
            q = rots[i].get(pb.name)
            if q is not None:
                loc = T if pb.name == PELVIS else M.to_translation()
                M = q.to_matrix().to_4x4()
                M.translation = loc
            new[pb.name] = M
            kw = {"parent_matrix": new[par], "parent_matrix_local": pp} if par else {}
            pb.matrix_basis = pb.bone.convert_local_to_pose(M, Mrest, invert=True, **kw)
            r = pb.rotation_quaternion
            if pb.name in prev and r.dot(prev[pb.name]) < 0:
                r.negate()
                pb.rotation_quaternion = r
            prev[pb.name] = r.copy()
            pb.keyframe_insert("rotation_quaternion", frame=f - f0 + 1, group=pb.name)
            if pb.name == PELVIS:
                pb.keyframe_insert("location", frame=f - f0 + 1, group=pb.name)
        out.append(T.copy())
    drop(obs)
    n = len(keep)
    for pb in rig.pose.bones:
        pb.matrix_basis = Matrix()
    act.frame_range = (1, n)
    act.use_frame_range = True
    out = np.array([tuple(p) for p in out])
    info = {"images": n, "fps": FPS, "duree_s": round(n / FPS, 3), "cycle": bool(cyc),
            "vitesse_ms": round(float(np.hypot(*drift)) / ((n if cyc else span) / FPS), 3) if inplace and cyc else 0.0,
            "bassin_xy_m": [round(float(out[:, 0].mean()), 3), round(float(out[:, 1].mean()), 3)],
            "bassin_z_m": [round(float(out[:, 2].min()), 3), round(float(out[:, 2].max()), 3)]}
    return act, info


# ------------------------------------------------------------------ variantes (silhouette, visage, teint, accessoires)
def _copy(src, dst):
    import shutil
    if not dst.exists():
        shutil.copyfile(src, dst)


def plain_materials(ob, folder, outdir, who):
    """Remplace les matériaux calculés par des Principled simples (couleur, relief, découpe des cheveux) lisibles par l'exportateur FBX."""
    outdir.mkdir(parents=True, exist_ok=True)
    for i, m in enumerate(ob.data.materials):
        part = people.part_of(m, folder)
        nm = f"M_{who}_{'hair' if part == 'opacity' else part}"
        new = bpy.data.materials.get(nm)
        if new is None:
            new = bpy.data.materials.new(nm)
            new.use_nodes = True
            nt = new.node_tree
            b = nt.nodes["Principled BSDF"]
            b.inputs["Roughness"].default_value = .72 if part == "body" else .55
            tex = {p.stem.lower(): p for p in folder.glob("*.tga")}
            col = next((p for k, p in tex.items() if k.endswith(part + "_color")), None)
            nor = next((p for k, p in tex.items() if k.endswith(part + "_normal")), None)
            if col:
                if part == "opacity":                    # PNG : garde la transparence
                    dst = outdir / (col.stem + ".png")
                    if not dst.exists():
                        im = bpy.data.images.load(str(col))
                        if max(im.size) > 1024:
                            im.scale(1024, 1024)
                        im.file_format = "PNG"
                        im.save(filepath=str(dst))
                        bpy.data.images.remove(im)
                else:
                    jpeg(col, True)
                    dst = outdir / (col.stem + ".jpg")
                    _copy(people.JPG / (col.stem + ".jpg"), dst)
                t = nt.nodes.new("ShaderNodeTexImage")
                t.image = bpy.data.images.load(str(dst), check_existing=True)
                nt.links.new(t.outputs[0], b.inputs["Base Color"])
                if part == "opacity":
                    nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
                    if hasattr(new, "surface_render_method"):
                        new.surface_render_method = "DITHERED"
            if nor and part != "opacity":
                jpeg(nor, False)
                dst = outdir / (nor.stem + ".jpg")
                _copy(people.JPG / (nor.stem + ".jpg"), dst)
                t, nmn = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeNormalMap")
                t.image = bpy.data.images.load(str(dst), check_existing=True)
                t.image.colorspace_settings.name = "Non-Color"
                nt.links.new(t.outputs[0], nmn.inputs["Color"])
                nt.links.new(nmn.outputs[0], b.inputs["Normal"])
        ob.data.materials[i] = new


def tissu_faces(mesh, folder):
    """Part de tissu de chaque face du corps (0 = peau nue, 1 = tissu, 0,5 = à cheval : le matériau tranche au pixel), d'après la ressemblance de la texture avec
    la peau des mains. Décidé par face et lissé avec les voisines : un tissu brun ou un noir bruité ne passe plus pour de la peau (mouchetures, 22/12)."""
    me, nf = mesh.data, len(mesh.data.polygons)
    res = np.full(nf, .5, np.float32)
    corps = np.array(["body" == people.part_of(m, folder) if m else False for m in me.materials] or [False])
    mat, start, tot = (np.empty(nf, np.int32) for _ in range(3))
    for k, t in (("material_index", mat), ("loop_start", start), ("loop_total", tot)):
        me.polygons.foreach_get(k, t)
    sel = np.nonzero(corps[mat])[0]
    if not len(sel):
        return res
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers.active.data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    vi = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", vi)
    im = people.jpeg(next(folder.glob("*_body_color.tga")), True)
    w, h = im.size
    px = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)[..., :3] ** 2.2
    os_ = {g.index: g.name for g in mesh.vertex_groups}
    chef = {}
    for v in me.vertices:
        chef[v.index] = os_.get(max(v.groups, key=lambda g: g.weight).group, "") if len(v.groups) else ""
    rng = np.random.default_rng(3)
    P = np.empty((len(sel), 14, 3), np.float32)                            # quatorze points par face
    for i, f in enumerate(sel):
        q = uv[start[f]:start[f] + tot[f]]
        b = rng.dirichlet(np.ones(len(q)), 14)
        p = (b @ q) % 1
        P[i] = px[np.minimum((p[:, 1] * h).astype(int), h - 1), np.minimum((p[:, 0] * w).astype(int), w - 1)]
    noms = [chef[int(vi[start[f]])] for f in sel]
    main = np.array(["Hand" in n or "Finger" in n for n in noms])
    c = np.maximum(P, .002)
    ch = np.stack([np.log(c[..., 0] / c[..., 1]), np.log(c[..., 1] / c[..., 2])], -1)
    lum = c @ np.array((.2126, .7152, .0722), np.float32)
    ref, rl = np.array((.62, .5)), .2
    if main.any():
        m, l = np.median(ch[main].reshape(-1, 2), 0), float(np.median(lum[main]))
        if m[0] > .2 and m[1] > .08:                                       # mains nues (pas de gants)
            ref, rl = m, l
    peau = (np.abs(ch[..., 0] - ref[0]) < .3) & (np.abs(ch[..., 1] - ref[1]) < .34) & (lum > rl * .3) & (lum < rl * 2.6)
    part = peau.mean(1)
    tronc = np.array([any(k in n for k in ("Spine", "Pelvis")) for n in noms])
    part = np.where(tronc, np.clip(part * 1.4 - .4, 0, 1), part)           # le tronc est habillé, sauf décolleté franc
    ar = {}                                                                # faces voisines : arêtes communes (sommets)
    for i, f in enumerate(sel):
        q = vi[start[f]:start[f] + tot[f]]
        for a, b in zip(q, np.roll(q, -1)):
            ar.setdefault((min(a, b), max(a, b)), []).append(i)
    A = np.array([v[:2] for v in ar.values() if len(v) > 1])
    for _ in range(3):
        s, n = part * 2., np.full(len(sel), 2.)
        proche = np.abs(part[A[:, 0]] - part[A[:, 1]]) < .6                # une couture franche (bord de manche) reste franche
        for x, y in ((0, 1), (1, 0)):
            np.add.at(s, A[proche, x], part[A[proche, y]])
            np.add.at(n, A[proche, x], 1.)
        part = s / n
    res[sel] = 1 - ilots_peau(part, A, np.median(ch, 1), np.median(lum, 1),
                              np.array([any(k in n for k in ("Thigh", "Calf", "Foot", "Hand", "Finger")) for n in noms]))
    return res


def ilots_peau(part, A, ch, lum, membre):
    """Les jambes n'ont pas toujours la couleur des mains : des faces de genou ou de bras passaient pour du tissu et gardaient la peau d'origine, en plaques (23/12).
    Une face voisine d'une peau sûre, de couleur presque égale à la sienne, est de la peau aussi ; de proche en proche. `A` : couples de faces voisines."""
    part = part.copy()
    G = np.concatenate([A, A[:, ::-1]])
    ecart = np.abs(ch[G[:, 0]] - ch[G[:, 1]]).max(1) + .35 * np.abs(np.log(np.maximum(lum[G[:, 0]], .01) / np.maximum(lum[G[:, 1]], .01)))
    teinte = (ch[:, 0] > .28) & (ch[:, 0] < 1.25) & (ch[:, 1] > .12) & (ch[:, 1] < 1.3) & (lum > .09) & membre      # une peau, même brune : ni jean, ni cuir, ni noir ; pas le tronc ni les épaules, où une veste rose ou beige y ressemble
    ok = G[(ecart < .2) & teinte[G[:, 1]]]
    for _ in range(60):
        v = ok[(part[ok[:, 0]] > .7) & (part[ok[:, 1]] <= .7), 1]
        if not len(v):
            break
        part[v] = 1.
    return part


def zone_colors(me, tissu=None):
    """Attribut de face `zone` -> couleur de coin `zone` (R haut, G bas, B luminosité du tissu), lisible dans Unreal (couleur de sommet)."""
    z = np.empty(len(me.polygons) * 3, np.float32)
    me.attributes["zone"].data.foreach_get("vector", z)
    lt = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("loop_total", lt)
    per = np.repeat(z.reshape(-1, 3), lt, axis=0)
    c = np.ones((len(per), 4), np.float32)
    c[:, :3] = per
    if tissu is not None:
        c[:, 3] = np.repeat(tissu, lt)
    for k in list(me.color_attributes.keys()):
        me.color_attributes.remove(me.color_attributes[k])
    me.attributes.remove(me.attributes["zone"])
    a = me.color_attributes.new("zone", "FLOAT_COLOR", "CORNER")
    a.data.foreach_set("color", c.ravel())
    me.color_attributes.active_color = a


ACC_BONE = {"casquette": "Bip01 Head", "paille": "Bip01 Head", "feutre": "Bip01 Head", "lunettes": "Bip01 Head", "dos": "Bip01 Spine2"}


def accessory_materials(ob):
    """Une matière simple par couleur de face (la couleur vient de `Col`) : accessoires exportables."""
    me = ob.data
    nf = len(me.polygons)
    col = np.empty(len(me.loops) * 4, np.float32)
    me.color_attributes["Col"].data.foreach_get("color", col)
    col = col.reshape(-1, 4)
    start = np.empty(nf, np.int32)
    me.polygons.foreach_get("loop_start", start)
    mi = np.empty(nf, np.int32)
    me.polygons.foreach_get("material_index", mi)
    old = [m.name if m else "" for m in me.materials]
    me.materials.clear()
    keys, idx = {}, np.zeros(nf, np.int32)
    for p in range(nf):
        c = tuple(round(float(x), 3) for x in col[start[p]][:3])
        k = (old[mi[p]], c)
        if k not in keys:
            keys[k] = len(keys)
            hexa = "%02x%02x%02x" % tuple(int(255 * (x ** (1 / 2.2))) for x in c)
            nm = f"M_acc_{old[mi[p]] or 'x'}_{hexa}"
            m = bpy.data.materials.get(nm)
            if m is None:
                m = bpy.data.materials.new(nm)
                m.use_nodes = True
                b = m.node_tree.nodes["Principled BSDF"]
                b.inputs["Base Color"].default_value = (*c, 1)
                b.inputs["Roughness"].default_value = .15 if "glass" in old[mi[p]] else .6
            me.materials.append(m)
        idx[p] = keys[k]
    me.polygons.foreach_set("material_index", idx)
    me.color_attributes.remove(me.color_attributes["Col"])


def variant_keys(who, count=3):
    """Clés des poses « marche » (q = 0, 1, 2...) : leur silhouette, leur visage, leur teint et leurs accessoires définissent les variantes."""
    al = people.everything()
    ks = [k for k in al if al[k][0] == who and k.startswith("marche_") and not k.endswith("n") and int(k.split("_")[2]) < count]
    return ks or [k for k in al if al[k][0] == who and k.endswith("_1")][:1] or [f"export_{who}"]


def peau_corps(folder):
    """Pixels linéaires de la texture du corps d'origine (la peau y est la zone orangée, voir people.skin_level)."""
    im = people.jpeg(next(folder.glob("*_body_color.tga")), True)
    w, h = im.size
    px = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)[::4, ::4, :3] ** 2.2
    r, g, b = px[..., 0], px[..., 1], px[..., 2]
    m = (r > g * 1.25) & (g > b * 1.1) & (r > .04) & (r < g * 3.2)
    return px[m][:, None] if m.sum() > 200 else np.full((4, 1, 3), people.skin_level(folder.name), np.float32) * np.array((1.5, .9, .65), np.float32)


def peau_mains(mesh, folder):
    """Couleur linéaire de la peau du corps, lue sur les faces des mains et des avant-bras ; None si elles sont couvertes (gants).
    Mesurée sur toute la texture (peau_corps), une robe ou une veste brune comptait comme de la peau : mains et jambes 2 à 2,6 fois trop claires (23/12)."""
    me = mesh.data
    corps = {i for i, m in enumerate(me.materials) if m and people.part_of(m, folder) == "body"}
    os_ = {g.index for g in mesh.vertex_groups if "Hand" in g.name or "Finger" in g.name}
    main = {v.index for v in me.vertices if sum(g.weight for g in v.groups if g.group in os_) > .6}
    im = people.jpeg(next(folder.glob("*_body_color.tga")), True)
    w, h = im.size
    px = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)[..., :3] ** 2.2
    uv, c = me.uv_layers.active.data, []
    for f in me.polygons:
        if f.material_index in corps and all(i in main for i in f.vertices):
            q = np.array([uv[k].uv for k in f.loop_indices])
            for b in (np.eye(len(q)) * .7 + .3 / len(q)):                  # un point par coin, rentré vers le centre
                u = (b @ q) % 1
                c.append(px[min(int(u[1] * h), h - 1), min(int(u[0] * w), w - 1)])
    if len(c) < 60:
        return None
    c = np.median(np.array(c), 0)
    return c if c[0] > c[1] * 1.2 and c[1] > c[2] * 1.05 and c[0] > .05 else None


def teint_mh(nom, peau):
    """Multiplicateur de M_Passant qui ramène la peau du corps `peau` à celle du visage MetaHuman `nom` (le matériau désature de 22 % : compensé d'avance)."""
    vise = np.array(tetes_mh.peau_mh(nom))
    vise = vise + (vise - vise @ (.2126, .7152, .0722)) * (.22 / .78)
    return tuple(round(float(np.clip(a / max(b, .01), .03, 2.5)), 3) for a, b in zip(vise, peau))


def tete_mh(who, mesh, folder):
    """Vrai si ce personnage peut recevoir une tête MetaHuman : export présent, et cou dégagé (un voile ou un foulard garde la tête d'origine)."""
    if not tetes_mh.disponible():
        return False
    noms = [people.part_of(m, folder) for m in mesh.data.materials]
    L = tetes_mh.bords(mesh.data, {i for i, n in enumerate(noms) if n in ("head", "opacity")})
    z = [mesh.data.vertices[i].co.z for i in L]
    return bool(z) and max(z) - min(z) < .2


COUVERTS = ("Female_Adult_10", "Male_Adult_18", "Male_Adult_21")          # voile, foulard ou chapeau déjà dans le modèle


def build_variant(who, key, mode="export", outdir=None):
    """Personne de la pose `key` (people.everything) : silhouette, visage, teint, accessoires, sur un squelette propre.

    mode « export » : matériaux simples (textures jointes), couleurs de sommet `zone` ; « apercu » : matériaux de people.py (tenue et teint réglables
    par les propriétés d'objet `tint`, `tint2`). Les coiffes, lunettes et sacs à dos sont des parties du maillage liées à la tête ou à la colonne.
    Renvoie un dictionnaire : rig, mesh, echelle (à appliquer à l'objet), teint, accessoires."""
    _, _mv, _t, acc, _up, _look = people.everything().get(key) or (who, "", 0, (), None, (0, 0))
    if who in COUVERTS:
        acc = tuple(a for a in acc if a not in people.HAT_DROP)              # pas de casquette par-dessus un voile
    base = key[:-1] if key.endswith("n") else key
    folder, obs, arm, fine = import_char(who)
    if mode == "apercu":
        for m in {m for o in fine for m in o.data.materials if m}:
            skin(m, folder)
    for o in fine:
        zones(o, folder)
    body = Body(arm, fine)
    rng = random.Random(base + who)
    size = body.shape(rng, people.sex(who) == "F")
    tone = rng.choice(people.tones_for(who))
    rig = clean_rig(arm, f"Armature_{who}")
    mesh = attach(rig, fine[0], f"{who}_{base}")
    fiche = None
    if mode == "export" and tete_mh(who, mesh, folder):                    # vraie tête MetaHuman à la place de la tête d'origine
        fem = people.sex(who) == "F"
        r2 = random.Random("mh" + key + who)
        peau = tetes_mh.clarte(peau_corps(folder))
        fiche = tetes_mh.choix(who, key, fem, peau, r2)
        chapeau = next((a for a in acc if a in people.HAT_DROP), None)
        casque = {people.part_of(m, folder) for m in mesh.data.materials} & {"helmet"}
        neufs, _pose = tetes_mh.greffe(mesh, rig, folder, fiche["nom"], people.part_of, fiche["autre"], fiche["melange"], None if casque else fiche["cheveux"], fiche["teinte"],
                                       fiche["iris"], fiche["graine"], fiche["epais"], chapeau and people.HAT_DROP[chapeau] - .012, fem)
        dos = dress(base, tuple(a for a in acc if a == "dos"), arm, fine, Vector((0, 0, 0)), [Vector((0, 0, .8))] * 2)        # le sac se règle sur le dos
        acc_tete = tuple(a for a in acc if a not in ("sac", "dos"))
        for o in fine:                                                     # les accessoires se règlent sur la nouvelle tête
            o.data = neufs[0].data.copy()          # les groupes de sommets viennent avec le maillage
            o.matrix_world = Matrix()
            tete = next((g for g in o.vertex_groups if g.name.endswith("Head")), None)
            cou = {g.index for g in o.vertex_groups if any(k in g.name for k in ("Neck", "Spine", "Clavicle", "UpperArm"))}
            if tete:                                                       # lunettes et chapeaux se règlent sur les sommets de la tête : le visage pesé sur ses os en fait partie
                tete.add([v.index for v in o.data.vertices if sum(g.weight for g in v.groups if g.group in cou) < .1], 1., "REPLACE")
        bpy.context.view_layer.update()
        fiche["matieres"] = {m.name: tetes_mh.fiche_matiere(m) for o in neufs for m in o.data.materials}
        nue = peau_mains(mesh, folder)                                     # le choix du visage garde l'ancienne mesure (même fiche, mêmes gens)
        tone = teint_mh(fiche["nom"], peau if nue is None else nue)
    accs = dress(base, acc_tete if fiche else tuple(a for a in acc if a != "sac"), arm, fine, Vector((0, 0, 0)), [Vector((0, 0, .8))] * 2)
    if fiche:
        accs += dos
    drop(obs)
    if mode == "export":
        plain_materials(mesh, folder, outdir / "textures", who)
        zone_colors(mesh.data, tissu_faces(mesh, folder))
    else:
        mesh.data.attributes.new("teint", "FLOAT_VECTOR", "FACE").data.foreach_set("vector", np.tile(np.array(tone, np.float32), len(mesh.data.polygons)))
    for ob in accs:
        kind = re.sub(r"\.\d+$", "", ob.name)
        if mode == "export":
            accessory_materials(ob)
        else:
            ob.data.attributes.new("teint", "FLOAT_VECTOR", "FACE").data.foreach_set("vector", np.tile(np.array((1, 1, 1), np.float32), len(ob.data.polygons)))
        g = ob.vertex_groups.new(name=ACC_BONE[kind])
        g.add(list(range(len(ob.data.vertices))), 1.0, "REPLACE")
    if fiche:
        accs += neufs
    if accs:                                          # un seul maillage : le corps, puis les accessoires
        bpy.ops.object.select_all(action="DESELECT")
        for ob in accs + [mesh]:
            ob.select_set(True)
        bpy.context.view_layer.objects.active = mesh
        bpy.ops.object.join()
    me = mesh.data
    me.shade_smooth()
    return {"rig": rig, "mesh": mesh, "echelle": size, "teint": tone, "accessoires": [a for a in acc if a != "sac"], "triangles": sum(len(p.vertices) - 2 for p in me.polygons), "mh": fiche}
