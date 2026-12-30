"""Corps d'Abel : base à topologie d'animation du projet (blender/trappeurs), bras ramenés à la pose A des planches, tête sculptée
par visage.py, peau peinte, yeux et cornées séparés."""
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

import t_commun as C
import t_corps
import tetes_mh
import visage

V = Vector
SEMELLE = .030                                   # épaisseur de semelle sous le pied : le pivot reste au sol
BRAS_DEG, AVANT_DEG = 27.0, 9.0                  # écart du buste, avancée de l'avant-bras (planches 01 et 03)
PBR = visage.IMAGES.parent / "travail" / "textures" / "MATERIAUX_PBR"


def moignons(rig, obs):
    """Annulaire et auriculaire gauches : dernière phalange perdue, bout fermé et arrondi."""
    for doigt in ("ring", "pinky"):
        a, b = t_corps.os_pos(rig, f"{doigt}_02_l"), t_corps.os_pos(rig, f"{doigt}_03_l")
        axe = (b - a).normalized()
        b = b - axe * .002
        for ob in obs:
            noms = {g.index: g.name for g in ob.vertex_groups}
            pris = []
            for v in ob.data.vertices:
                w = sum(g.weight for g in v.groups if noms[g.group].startswith((f"{doigt}_03", f"{doigt}_02")))
                s = (v.co - b).dot(axe)
                e = v.co - b - axe * s
                if w > .3 and s > 0 and e.length < .02:
                    pris.append((v, s, e))
            L = max(s for _, s, _ in pris)
            R = sorted(e.length for _, s, e in pris if s < .006)[-3]
            for v, s, e in pris:
                f = min(1, s / (L * .93)) * math.pi / 2
                rad = min(e.length, R)
                v.co = b + axe * (R * .95 * math.sin(f)) + (e.normalized() * rad * math.cos(f) ** .8 if e.length > 1e-6 else V())


def affine(P):
    """Homme sec : tronc et membres resserrés autour des os (mains, pieds, cou et tête intacts)."""
    os_ = {b.name: b.head_local.copy() for b in P["rig"].data.bones}
    lignes = {"thigh": ("calf", .85, .85), "calf": ("foot", .90, .88), "upperarm": ("lowerarm", .92, .92), "lowerarm": ("hand", .97, .97)}
    for ob in (P["corps"], P["gabarit"]):
        noms = {g.index: g.name for g in ob.vertex_groups}
        for v in ob.data.vertices:
            d, tot = V(), 0.0
            for g in v.groups:
                n = noms[g.group]
                z = n.split("_")[0]
                tot += g.weight
                if z in ("pelvis", "spine") or z in lignes:
                    c = "l" if v.co.x > 0 else "r"
                    if z in lignes:
                        a, b = os_[f"{z}_{c}"], os_[f"{lignes[z][0]}_{c}"]
                        t = max(0, min(1, (v.co - a).dot(b - a) / (b - a).length_squared))
                        o = a.lerp(b, t)
                        k = lignes[z][1:]
                        fin = 1 - max(0, (t - .8) / .2) if z in ("calf", "lowerarm") else 1
                    else:
                        o = V((0, os_["spine_03"].y + .02, v.co.z))
                        fin = max(0, min(1, (1.42 - v.co.z) / .12))
                        k = (.86, .84)
                    e = v.co - o
                    d += V((e.x * (k[0] - 1), e.y * (k[1] - 1), 0)) * g.weight * fin
            if tot:
                v.co += d / tot


def pose_a(P):
    """Bras à 27° du buste, avant-bras presque dans l'axe ; la pose devient la pose de repos du squelette et des maillages."""
    rig, obs = P["rig"], (P["corps"], P["gabarit"])
    for o in obs:                                  # un seul modificateur de squelette, sinon la pose compte double
        for m in [m for m in o.modifiers if m.type == "ARMATURE"][1:]:
            o.modifiers.remove(m)
    bpy.context.view_layer.objects.active = rig

    def tourne(os_, bout, cible):
        bpy.context.view_layer.update()
        pb = rig.pose.bones[os_]
        a, b = pb.head.copy(), rig.pose.bones[bout].head.copy()
        q = (b - a).normalized().rotation_difference(cible.normalized())
        pb.matrix = Matrix.Translation(a) @ q.to_matrix().to_4x4() @ Matrix.Translation(-a) @ pb.matrix
        bpy.context.view_layer.update()
    e, f = math.radians(BRAS_DEG), math.radians(AVANT_DEG)
    for c, s in (("l", 1), ("r", -1)):
        tourne("upperarm_" + c, "lowerarm_" + c, V((s * math.sin(e), .02, -math.cos(e))))
        tourne("lowerarm_" + c, "hand_" + c, V((s * math.sin(e), -math.tan(f), -math.cos(e))))
        pb = rig.pose.bones["hand_" + c]           # paume vers la cuisse, main dans l'axe
        m = rig.pose.bones["middle_01_" + c]
        tourne("hand_" + c, "middle_01_" + c, V((s * math.sin(e * .95), -math.tan(f) * .5, -math.cos(e * .95))))
    for o in obs:
        dg = bpy.context.evaluated_depsgraph_get()
        me = o.evaluated_get(dg).data
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", co)
        o.data.vertices.foreach_set("co", co)
        o.data.update()
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.armature_apply(selected=False)
    bpy.ops.object.mode_set(mode="OBJECT")


def grain(d, T):
    """Détail fin (pores) de la peau d'origine : rapport à son flou."""
    a = C.lit_image(d / "T_Face_Basecolor.png")[..., :3].mean(2)
    if a.shape[0] != T:
        k = T // a.shape[0]
        a = np.repeat(np.repeat(a, k, 0), k, 1)
    return a / np.maximum(visage.flou(a, 14), .02)


def matiere_peau(nom, base, normale, rug, force=.8):
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rug
    b.inputs["Subsurface Weight"].default_value = .07
    b.inputs["Subsurface Radius"].default_value = (1.0, .4, .22)
    b.inputs["Subsurface Scale"].default_value = .0035
    t, n, nm = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeNormalMap")
    t.image = bpy.data.images.load(str(base), check_existing=True)
    n.image = bpy.data.images.load(str(normale), check_existing=True)
    n.image.colorspace_settings.name = "Non-Color"
    nm.inputs["Strength"].default_value = force
    nt.links.new(t.outputs[0], b.inputs["Base Color"])
    nt.links.new(n.outputs[0], nm.inputs["Color"])
    nt.links.new(nm.outputs[0], b.inputs["Normal"])
    return m


def tete(P, refait=True):
    """Tête sculptée, texture projetée ; remplace celle de la base."""
    T0 = tetes_mh.tete("Lorenzo", lod=1)["head"][0]
    T1 = P["T"]["head"][0]
    s = float((T1[:, 2].max() - T1[:, 2].min()) / (T0[:, 2].max() - T0[:, 2].min()))
    dz = float(T1[:, 2].max() - T0[:, 2].max() * s)
    T = visage.sculpte(tetes_mh.tete("Lorenzo", lod=0))
    oy = float((T["eyeLeft"][0].mean(0)[1] + T["eyeRight"][0].mean(0)[1]) / 2)
    ob = tetes_mh.objet("abel_tete", T["head"][0], T["head"][1], T["head"][2], C.matiere_simple("m_vide", (.5, .3, .25)), "head")
    me = ob.data
    q = np.array([v.co for v in me.vertices])
    N = np.array([v.normal for v in me.vertices])
    d_tex = C.SORTIE / "textures"
    d_tex.mkdir(parents=True, exist_ok=True)
    base, norm = d_tex / "T_Abel_Tete_BaseColor.png", d_tex / "T_Abel_Tete_Normal.png"
    h = visage.relief(q, N, oy)
    if refait or not base.exists():
        src = tetes_mh.MH / "Lorenzo"
        t = 4096
        idx, Pt, Nt = t_corps.rasterise(me, t)
        Nt /= np.linalg.norm(Nt, axis=1, keepdims=True) + 1e-9
        col, u, v, pu, pv, w = visage.couleur(Pt, Nt, oy)
        # chemise de la planche et zones vues de loin en biais : peau du cou
        cou = np.median(col[(v > 780) & (v < 840) & (w > .8) & (np.abs(Pt[:, 0]) < .03)], axis=0)
        np.save(d_tex / "cou.npy", cou)
        col_chemise = np.interp(pu, (400, 450, 600, 700, 780, 850), (930, 930, 775, 735, 705, 690))
        bas = np.maximum(visage_doux(v, 815, 850), visage_doux(pv - col_chemise, -25, 5) * (1 - w) * (pu > 380))[:, None]
        g = grain(src, t).reshape(-1)[idx]
        peau = cou * (.94 + .12 * t_corps.bruit3(Pt, 60, 3))[:, None]
        col = col * (1 - bas) + peau * bas
        sous = (visage_doux(v, 735, 765) * visage_doux(-Nt[:, 2], .25, .6))[:, None]
        col = col * (1 - sous) + peau * .82 * sous
        # l'œil de la photo ne doit pas déborder sur les paupières
        for eu in (415, 613):
            k = 1 - visage_doux(np.hypot((u - eu) / 40, (v - 364) / 13), .75, 1.05)
            k = (k * (w > .2))[:, None]
            col = col * (1 - k) + np.array((.62, .45, .39)) * k
        col = np.clip(col * np.array((.98, .955, .925)) * np.clip(g, .80, 1.18)[:, None], 0, 1)
        px = C.lit_image(src / "T_Face_Basecolor.png")[..., :3]
        if px.shape[0] != t:
            px = np.repeat(np.repeat(px, t // px.shape[0], 0), t // px.shape[0], 1)
        px = px.reshape(-1, 3).copy()
        px[idx] = col
        C.ecrit_png(base, px.reshape(t, t, 3))
        ht = visage.relief(Pt, Nt, oy) * 480
        import os
        f = t_corps.normale_ridee(src / "T_Face_Normal.png", idx, ht.astype(np.float32), t)
        os.replace(f, norm)
    oe = np.ones(len(q))                                       # volume des rides adouci près des paupières (la carte de normales les garde)
    for k in ("eyeLeft", "eyeRight"):
        c = T[k][0].mean(0)
        oe *= .25 + .75 * np.clip((np.hypot((q[:, 0] - c[0]) * .8, q[:, 2] - c[2]) - .013) / .012, 0, 1)
    dep = h * oe
    ar = np.array([e.vertices[:] for e in me.edges])
    nb = np.bincount(ar.ravel(), minlength=len(q))
    for _ in range(1):                                         # sans pincement entre rangées de points
        som = np.bincount(ar[:, 0], dep[ar[:, 1]], len(q)) + np.bincount(ar[:, 1], dep[ar[:, 0]], len(q))
        dep = (dep + som / np.maximum(nb, 1)) / 2
    q = q + N * (dep * 1.15)[:, None]
    me.vertices.foreach_set("co", q.astype(np.float32).ravel())
    M = Matrix.Translation((0, 0, dz)) @ Matrix.Diagonal((s, s, s, 1))
    me.transform(M)
    me.update()
    me.materials[0] = matiere_peau("M_Abel_Peau_Tete", base, norm, .60)
    A = np.array(M)
    for k in list(T):
        T[k] = (np.array(T[k][0]) @ A[:3, :3].T + A[:3, 3], *T[k][1:]) if T[k] and len(T[k][0]) else T[k]
    P["tete_brute"] = np.array(tetes_mh.tete("Lorenzo", lod=0)["head"][0])
    P["T"], P["yeux"] = T, V((T["eyeLeft"][0].mean(0) + T["eyeRight"][0].mean(0)) / 2)
    P["calage"] = (s, dz, oy)
    surf = C.Surface(P["gabarit"])
    zc = P["yeux"].z - .17
    poids = []
    for vtx in me.vertices:
        a = float(tetes_mh.lisse((vtx.co.z - zc) / .06))
        w = {n: x * (1 - a) for n, x in surf.poids_en(vtx.co).items()} if a < 1 else {}
        w["head"] = w.get("head", 0) + a
        poids.append(w)
    C.pese(ob, poids)
    C.arme(ob, P["rig"])
    return ob


def visage_doux(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def texture_oeil(dst, n=1024):
    """Sclère et iris fournis, assemblés dans les UV de l'œil (iris au centre, rayon 0,165)."""
    def carte(nom):
        a = C.lit_image(PBR / nom / "BaseColor.png")[..., :3]
        return a
    y, x = (np.mgrid[0:n, 0:n] + .5) / n - .5
    r, a = np.hypot(x, y), np.arctan2(y, x)
    ir, sc = carte("17_Iris"), carte("16_Sclere")
    R = .165
    m = ir.shape[0]
    i = np.clip(((x / R * .5 + .5) * m).astype(int), 0, m - 1)
    j = np.clip(((y / R * .5 + .5) * m).astype(int), 0, m - 1)
    iris = ir[j, i] ** 1.0
    g = iris.mean(-1, keepdims=True)
    iris = (g + (iris - g) * .09) * np.array((1.03, 1.02, .98)) * (.53 + .32 * visage_doux(-y / R, -.6, .9))[..., None]
    iris *= (1 - .12 * visage_doux(r / R, .78, 1.0))[..., None]
    k = sc.shape[0]
    blanc = sc[(y * n + n / 2).astype(int) * k // n, (x * n + n / 2).astype(int) * k // n] * np.array((.91, .855, .82))
    bord = visage_doux(r, .20, .42)[..., None]
    blanc = blanc * (1 - bord * np.array((.22, .42, .44)))
    veine = np.clip(np.sin(a * 9 + 5 * np.sin(r * 23) + 3 * np.sin(a * 4 + r * 31)) - .97, 0, 1) * 33 * visage_doux(r, .22, .36)
    blanc[..., 1:] -= .16 * veine[..., None]
    w = visage_doux(r, R * .94, R * 1.05)[..., None]
    C.ecrit_png(dst, np.clip(iris * (1 - w) + blanc * w, 0, 1).astype(np.float32))
    return dst


def yeux(P):
    T, rig = P["T"], P["rig"]
    d = C.SORTIE / "textures"
    m = C.matiere_simple("M_Abel_Oeil", (.5, .5, .5), .22, tex=texture_oeil(d / "T_Abel_Oeil_BaseColor.png"))
    cor = bpy.data.materials.new("M_Abel_Cornee")
    cor.use_nodes = True
    b = cor.node_tree.nodes["Principled BSDF"]
    b.inputs["Transmission Weight"].default_value = 1
    b.inputs["Roughness"].default_value = .02
    b.inputs["IOR"].default_value = 1.12
    res = []
    for cle, nom in (("eyeLeft", "G"), ("eyeRight", "D")):
        p, f, uv, *_ = T[cle]
        o = tetes_mh.objet(f"abel_oeil_{nom}", p, f, uv, m, "head")
        C.arme(o, rig)
        c = V(p.mean(0))
        r = float(np.linalg.norm(p - np.array(c), axis=1).max())
        # cornée : calotte bombée sur l'iris
        vs, fs = [], []
        n, k = 24, 7
        for i in range(k + 1):
            a = i / k * .43
            bomb = r * (1.0006 + .020 * (1 - (i / k) ** 2))
            for j in range(n):
                t = 2 * math.pi * j / n
                vs.append(c + V((math.sin(a) * math.cos(t), -math.cos(a), math.sin(a) * math.sin(t))) * bomb)
        for i in range(k):
            for j in range(n):
                l = (j + 1) % n
                fs.append((i * n + j, i * n + l, (i + 1) * n + l, (i + 1) * n + j) if i else (0 * n, n + l, n + j))
        q = C.objet(f"abel_cornee_{nom}", vs, fs, cor)
        q.visible_shadow = False
        C.rigide(q, "head", rig)
        res += [o, q]
    if T.get("denture") and len(T["denture"][0]):
        p, f, uv, *_ = T["denture"]
        o = tetes_mh.objet("abel_dents", p, f, uv, C.matiere_simple("M_Abel_Dents", (.62, .54, .42), .35), "head")
        C.arme(o, rig)
        res.append(o)
    p, f, _, _ = T["eyelashes"]
    mc = tetes_mh.matiere("M_Abel_Cils", tetes_mh.cils(d / "T_Abel_Cils.png"), alpha=True, teinte=(.09, .07, .055), rug=.6)
    o = tetes_mh.objet("abel_cils", p, f, tetes_mh.uv_cils(p, f), mc, "head")
    o.visible_glossy = o.visible_transmission = False              # pas de points blancs de cils dans la cornée
    C.arme(o, rig)
    return res + [o]


def construit(refait=True):
    t_corps.raccourcit_doigts = moignons
    P = t_corps.construit("abel")
    for o in [P["tete"], *P["visage"], P["cheveux"], P["cheveux_courts"], P["barbe"]]:
        bpy.data.objects.remove(o, do_unlink=True)
    affine(P)
    pose_a(P)
    P["tete"] = tete(P, refait)
    P["visage"] = yeux(P)
    leve = Matrix.Translation((0, 0, SEMELLE))
    bpy.context.view_layer.objects.active = P["rig"]
    for o in bpy.data.objects:
        if o.type in ("MESH", "ARMATURE"):
            o.data.transform(leve)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.object.mode_set(mode="OBJECT")
    P["T"] = {k: ((np.array(v[0]) + (0, 0, SEMELLE), *v[1:]) if v and len(v[0]) else v) for k, v in P["T"].items()}
    P["yeux"] = P["yeux"] + V((0, 0, SEMELLE))
    P["rig"].name, P["corps"].name, P["gabarit"].name = "abel_squelette", "abel_corps", "abel_gabarit"
    for n in ("upperarm_l", "lowerarm_l", "hand_l", "middle_01_l", "middle_03_l", "foot_l"):
        print("OS", n, [round(x, 3) for x in P["rig"].data.bones[n].head_local])
    # la main se raccorde au ton du visage
    accorde(P)
    return P


def accorde(P):
    """Texture du corps : même carnation que le visage (moyenne et écart de teinte)."""
    m = P["corps"].data.materials[0]
    tex = next(n for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image.colorspace_settings.name != "Non-Color")
    a = C.lit_image(bpy.path.abspath(tex.image.filepath))[..., :3].copy()
    moy = np.median(a.reshape(-1, 3)[::97], axis=0)
    cible = np.load(C.SORTIE / "textures" / "cou.npy") * (1.04, 1.02, 1.0)
    r = np.clip(a / moy, .3, 1.7)
    r = r.mean(-1, keepdims=True) * .55 + r * .45
    a = np.clip(cible * r, 0, 1)
    f = C.SORTIE / "textures" / "T_Abel_Corps_BaseColor.png"
    C.ecrit_png(f, a.astype(np.float32))
    n = tetes_mh.MH / "Lorenzo" / "T_Body_Body_Normal.png"
    P["corps"].data.materials[0] = matiere_peau("M_Abel_Peau_Corps", f, n, .55, 1.0)
