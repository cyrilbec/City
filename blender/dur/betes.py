"""« Les bêtes de Monsieur Arceneaux » : la prise de l'alligator, ce qui flotte, le vestiaire.

Repère : avant vers -y (devient +X dans Unreal). Objets flottants : origine à la surface de l'eau (z = 0)."""
import math
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, kdtree

import corps
import details
import lib
import peinture

V = Vector


def chair(graine=0, sombre=False):
    """Chair à vif, mouillée."""
    def f(P):
        C = np.tile((.30, .035, .030), (len(P), 1))
        C = lib.mel(C, (.52, .17, .13), lib.lisse(lib.fbm(P, 55, graine + 1), .52, .70))
        C = lib.mel(C, (.11, .008, .008), lib.lisse(lib.fbm(P, 34, graine + 2), .50, .68))
        C = lib.mel(C, (.66, .55, .40), lib.lisse(lib.fbm(P * (1, 6, 1), 40, graine + 3), .66, .76) * .8)     # graisse, tendons
        return C
    t = lib.texture(f"chair{graine}", 512, f, .25, graine)
    return lib.matiere(f"chair{graine}{'s' if sombre else ''}", t, teinte=(.45, .4, .4) if sombre else (.8, .8, .8), rug=.17, spec=.6)


def os_mat():
    def f(P):
        C = np.tile((.74, .66, .50), (len(P), 1))
        C = lib.mel(C, (.46, .30, .16), lib.lisse(lib.fbm(P, 18, 5), .45, .72))
        C = lib.mel(C, (.26, .05, .03), lib.lisse(lib.fbm(P, 30, 9), .60, .72) * .8)
        C = lib.mel(C, (.30, .26, .20), lib.lisse(np.abs(lib.fbm(P, 60, 11) - .5), .025, .004) * .7)
        return C
    return lib.matiere("os", lib.texture("os", 512, f, .4), rug=.42)


def moignon(p, axe, rayon, graine=0, os_long=.06, lambeaux=7, tissu=None):
    """Bout arraché : la chair déchiquetée, l'os brisé qui dépasse, des lanières."""
    rng = random.Random(graine)
    p, a = V(p), V(axe).normalized()
    u = a.orthogonal().normalized()
    w = a.cross(u)
    q = a.to_track_quat("Z", "Y").to_euler()
    obs = [lib.patate("plaie", p, (rayon * 1.02, rayon * 1.02, rayon * .55), chair(1), graine, .55, 3.2, 4, rot=q)]
    for i in range(9):
        an, r = rng.uniform(0, math.tau), rayon * rng.uniform(.15, .7)
        c = p + (u * math.cos(an) + w * math.sin(an)) * r + a * rng.uniform(.0, rayon * .5)
        d = rayon * rng.uniform(.16, .28)                                      # des languettes molles, pas des boules : en jeu, des cailloux rouges
        rot = (a + (u * math.cos(an) + w * math.sin(an)) * .5).to_track_quat("X", "Z").to_euler()
        obs.append(lib.patate("charpie", c, (d * 1.7, d * .6, d * .34), chair(i % 2 * 2), graine + i, .45, 1.8, 4, rot=rot))
    # l'os : fût creux, cassé en biseau
    n = 14
    r = rayon * .34
    pts, faces, uvs = [], [], []
    for k, t in enumerate((-.02, os_long * .55, 1.0)):
        for i in range(n):
            an = math.tau * i / n
            long = os_long * (1 + .55 * math.cos(an - 1.0) + rng.uniform(-.28, .28)) if k == 2 else t
            pts.append(p + a * long + (u * math.cos(an) + w * math.sin(an)) * r * (1.0 - .12 * (k == 1)))
            uvs.append((i / n, long * 4))
    for k in range(2):
        for i in range(n):
            j = (i + 1) % n
            faces.append((k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i))
    obs.append(lib.objet("os_casse", pts, faces, os_mat(), uvs, lisser=False))
    obs.append(lib.tube("moelle", [p + a * .0, p + a * os_long * .7], r * .62, chair(2, True), n=10))
    for i in range(lambeaux):
        an = rng.uniform(0, math.tau)
        d = u * math.cos(an) + w * math.sin(an)
        s = p + d * rayon * .85
        l = rng.uniform(.04, .11)
        pts = [s, s + a * l * .35 + d * .008, s + a * l * .6 + d * .004 + V((0, 0, -l * .35)), s + a * l * .75 + V((0, 0, -l * .7))]
        pts = lib.courbe(pts, 12)
        larg = rng.uniform(.004, .012)
        t = a.cross(d).normalized()
        verts, faces, uvs = [], [], []
        for k, q_ in enumerate(pts):
            lw = larg * (1 - (k / 11) ** 2) + .0008
            verts += [q_ - t * lw, q_ + t * lw]
            uvs += [(0, k * .02), (lw * 8, k * .02)]
        faces = [(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(11)]
        m = (tissu if tissu and i % 2 else chair(i % 3))
        obs.append(lib.objet("laniere", verts, faces, m, uvs))
    return obs


# ------------------------------------------------------------------ membres pris aux passants
def habille(who, taches=(), style="mort", graine=1, tete="Walter", nom=None, tenue_seule=True, cheveux="Hair_S_SideSweptFringe"):
    """Un passant dont seule la tenue (mains comprises) est peinte : bien plus rapide quand la tête ne se voit pas."""
    c = corps.Corps(who, tete=tete, cheveux=cheveux, nom=nom or f"m_{who}_{graine}")
    if tenue_seule:
        c._tenue(taches, style, graine)
    else:
        c.peindre(style, graine=graine, taches=taches)
    return c


def rogner(ob, garde):
    """Supprime les sommets pour lesquels garde(co (n, 3)) est faux."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.verts.ensure_lookup_table()
    co = np.array([v.co for v in bm.verts])
    k = garde(co)
    bmesh.ops.delete(bm, geom=[v for v, g in zip(bm.verts, k) if not g], context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()


def trancher(ob, point, normale):
    """Coupe net par un plan : ne garde que le côté de `normale` (bord exactement sur le plan)."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    geo = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.bisect_plane(bm, geom=geo, plane_co=V(point), plane_no=V(normale).normalized(), clear_inner=True, clear_outer=False)
    bm.to_mesh(ob.data)
    bm.free()


def segment_proche(co, a, b, r, t0=0.0, t1=1.0):
    a, b = np.array(a), np.array(b)
    u = b - a
    L = np.linalg.norm(u)
    u /= L
    t = (co - a) @ u
    d = np.linalg.norm(co - a - np.outer(t, u), axis=1)
    return (t >= L * t0) & (t <= L * t1) & (d < r)


def bras_seul(who, cote="R", coupe=.45, graine=1, taches=(), doigts=14, style="mort"):
    """Un bras arraché : de la main à mi-bras, manche comprise. Rend (objet, points, point de coupe, axe vers l'épaule)."""
    c = habille(who, taches, style, graine)
    s = 1 if cote == "L" else -1
    c.poser(None)
    c.doigts(cote, doigts)
    ob = c.figer(au_sol=False, centre=None)
    e, f, h = c.points[f"{cote} UpperArm"], c.points[f"{cote} Forearm"], c.points[f"{cote} Hand"]
    bout = c.points[f"{cote} Finger22"] if f"{cote} Finger22" in c.points else h + (h - f).normalized() * .12
    depart = e.lerp(f, coupe)

    def garde(co):
        return (segment_proche(co, depart, f, .085) | segment_proche(co, f, h, .085, -.1, 1.05)
                | segment_proche(co, h, h + (bout - h) * 1.6, .11, -.15, 1.0))
    rogner(ob, garde)
    trancher(ob, depart, (f - e).normalized())
    return ob, c.points, depart, (e - f).normalized()


def orienter(obs, origine, axe_x, axe_z=(0, 0, 1), vers=(0, 0, 0)):
    """Amène le repère (origine, axe_x, axe_z) sur +x, +z placé en `vers`."""
    x = V(axe_x).normalized()
    z = V(axe_z)
    z = (z - x * z.dot(x)).normalized()
    M = Matrix((x, z.cross(x), z)).to_4x4() @ Matrix.Translation(-V(origine))
    M = Matrix.Translation(V(vers)) @ M
    lib.transformer(obs, M)
    return M


# ------------------------------------------------------------------ l'alligator
def alligator():
    """La bête de tools/bayou_anatomie.py (tête vers +x, ligne d'eau en z = 0), avec ses dents et ses yeux."""
    sys.path.insert(0, str(lib.ROOT / "tools"))
    import bayou_blender                                   # les modules du bayou attendent ses outils dans « __main__ »
    principal = sys.modules["__main__"]
    sys.modules["__main__"] = bayou_blender
    try:
        import bayou_anatomie
        ob = bayou_anatomie.alligator()
        if ob.name not in bpy.context.scene.collection.all_objects:
            for c in list(ob.users_collection):
                c.objects.unlink(ob)
            bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.update()
        return ob
    finally:
        sys.modules["__main__"] = principal


def morsure():
    """La tête hors de l'eau, fermée sur un bras encore dans sa manche."""
    ob = alligator()
    me = ob.data
    co = np.array([v.co for v in me.vertices])
    col = np.empty(len(me.vertices) * 4, np.float32)
    me.attributes["Teinte"].data.foreach_get("color", col)
    col = col.reshape(-1, 4)[:, :3].astype(np.float64)
    # le corps plonge : la tête se lève, l'arrière passe sous la surface
    k = np.clip((.45 - co[:, 0]) / .5, 0, 3)
    co[:, 2] -= .13 * k ** 1.5
    co[:, 1] *= 1 - .0
    me.vertices.foreach_set("co", co.astype(np.float32).ravel())
    me.update()
    rogner(ob, lambda c: c[:, 0] > -.05)
    me = ob.data
    co = np.array([v.co for v in me.vertices])
    col_a = np.empty(len(me.vertices) * 4, np.float32)
    me.attributes["Teinte"].data.foreach_get("color", col_a)
    col = col_a.reshape(-1, 4)[:, :3].astype(np.float64)
    # textures : le corps (première matière) et les dents reçoivent leur teinte de sommet, plus le sang
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=.004)
    bpy.ops.object.mode_set(mode="OBJECT")
    me = ob.data
    me.uv_layers[0].name = "UVMap"
    T = 2048
    idx, Q, N = lib.carte_uv(me, range(len(me.polygons)), T)
    kd = kdtree.KDTree(len(co))
    for i, p in enumerate(co):
        kd.insert(p, i)
    kd.balance()
    near = np.empty((len(Q), 3), np.int64)
    poids = np.empty((len(Q), 3))
    for j, q in enumerate(Q):
        r = kd.find_n(q, 3)
        for m, (_, i, d) in enumerate(r):
            near[j, m], poids[j, m] = i, 1 / (d + .0015)
    poids /= poids.sum(1)[:, None]
    C = (col[near] * poids[..., None]).sum(1)
    C = np.where(C <= .0031308, C * 12.92, 1.055 * np.clip(C, 0, 1) ** (1 / 2.4) - .055)
    dent = lib.lisse(C @ (.3, .55, .15), .5, .65)
    x, y, z = Q[:, 0], Q[:, 1], Q[:, 2]
    # le sang : autour de la gueule, là où le bras passe, et qui coule vers l'eau
    d = np.sqrt(((x - .86) / .27) ** 2 + ((z + .075) / .058) ** 2) + 1.1 * (lib.fbm(Q, 17, 3) - .5)
    coule = lib.lisse(lib.fbm(Q * (1, 1, .12), 75, 5), .5, .62) * (z < -.05) * lib.lisse(np.abs(x - .86), .34, .18)
    S = np.clip(lib.lisse(d, 1.2, .6) + coule * .9, 0, 1)
    eclats = lib.lisse(lib.fbm(Q, 42, 8), .66, .74) * lib.lisse(x, .5, .75)
    S = np.clip(S + eclats * .8, 0, 1)
    C = C * (1 - .25 * (1 - dent))[:, None]
    C = lib.mel(C, np.array((.20, .014, .010)), S * (.9 - .45 * dent))
    C = lib.mel(C, (.08, .004, .004), S * lib.lisse(lib.fbm(Q, 28, 9), .52, .68) * .7)
    img = np.full((T * T, 3), .05)
    img[idx] = np.clip(C, 0, 1)
    f = lib.ecrire(lib.COMMUN / "alli_peau.jpg", img.reshape(T, T, 3), 94)
    rug = np.full((T * T, 3), .3)
    rug[idx] = np.clip(.26 - .16 * S - .1 * dent + .14 * lib.fbm(Q, 45, 12), .05, 1)[:, None]
    fr = lib.ecrire(lib.COMMUN / "alli_peau_r.jpg", rug.reshape(T, T, 3))
    peau = lib.matiere("alli_peau", f, rug=.25, rugosite=fr, spec=.6)
    oeil = lib.matiere("alli_oeil", teinte=(.55, .36, .04), rug=.03, emission=.06, spec=.9)
    mats = [m.name for m in me.materials]
    for i, m in enumerate(mats):
        me.materials[i] = oeil if "oeil" in m else peau
    me.shade_smooth()
    obs = [ob]
    # les pupilles fendues
    noir = lib.matiere("pupille", teinte=(.004, .003, .002), rug=.02)
    for s in (1, -1):
        c = V((.742, s * .083, .034))
        d_ = V((.35, s, .25)).normalized()
        obs.append(lib.patate("pupille", c + d_ * .0168, (.0028, .0028, .0105), noir, 1, .05, 2, 3))
    # le bras, en travers de la gueule : la main dehors d'un côté, l'arrachement de l'autre
    t = [((-.62, -.02, 1.33), .22, (.16, .012, .010), 1.0), ((-.45, -.02, 1.38), .14, (.10, .004, .004), 1.0)]
    bras, pts, depart, axe = bras_seul("Male_Adult_06", "R", .40, 5, t, doigts=6)
    f_, h = pts["R Forearm"], pts["R Hand"]
    milieu = f_.lerp(h, .42)
    cible = V((.87, .0, -.062))
    direction = V((.10, 1.0, -.10))                    # de la coupe vers la main : la main sort à +y
    a = (h - depart).normalized()
    R = a.rotation_difference(direction.normalized()).to_matrix().to_4x4()
    M = Matrix.Translation(cible) @ R @ Matrix.Translation(-milieu)
    lib.transformer([bras], M)
    obs.append(bras)
    d0 = M @ depart
    obs += moignon(d0, M.to_3x3() @ axe, .046, 3, .07)
    # la manche, écrasée entre les dents, et le sang qui file
    for s in (1, -1):
        for i in range(5):
            x = .72 + .085 * i + s * .006
            larg = float(np.interp(x, [.6, .7, .8, .9, 1.0, 1.1], [.146, .159, .136, .110, .103, .09]))
            obs.append(details.coulure((x, s * (larg - .006), -.066), .045 + .03 * ((i * 7 + s) % 3), .0035, i * 3 + s, details.sang(False)))
    main = M @ h
    obs.append(details.coulure(main + V((.0, .02, -.02)), .10, .004, 31, details.sang(False)))
    # la tête bascule un peu sur le côté, comme quand elle secoue
    lib.transformer(obs, Matrix.Rotation(math.radians(13), 4, "X"))
    # +x (museau) -> -y ; origine à la surface, sous la tête
    lib.transformer(obs, Matrix.Rotation(-math.pi / 2, 4, "Z") @ Matrix.Translation((-.72, 0, .015)))
    return obs, {"visage": [list(V((0, -.12, .01))), [.75, -.55, .35]]}


# ------------------------------------------------------------------ ce qui flotte
def nappe_sang():
    """La flaque sur l'eau : un rond de 1 m de rayon, translucide, plus dense au milieu."""
    def f(P):
        x, y = P[:, 0] - .5, P[:, 1] - .5
        r = np.hypot(x, y) * 2
        tourb = np.stack([x + .12 * (lib.fbm(P, 5, 3) - .5) * 3, y + .12 * (lib.fbm(P, 5, 4) - .5) * 3, P[:, 2]], 1)
        n = lib.fbm(tourb * (1, 1.8, 1), 7, 5)
        a = lib.lisse(1.02 - r - .9 * (lib.fbm(tourb, 4, 6) - .5), 0, .5) * (.55 + .9 * lib.lisse(n, .38, .66))
        a = np.clip(a + lib.lisse(1 - r / .32 - (lib.fbm(P, 11, 7) - .5), 0, .5), 0, 1)
        C = np.tile((.16, .006, .004), (len(P), 1))
        C = lib.mel(C, (.34, .028, .016), lib.lisse(n, .48, .70))
        C = lib.mel(C, (.07, .003, .003), lib.lisse(a, .7, 1.0))
        return np.concatenate([C, a[:, None]], 1)
    t = lib.texture("sang_eau", 1024, f, 1.0)
    m = lib.matiere("sang_eau", t, rug=.04, genre="nappe", alpha=.94, spec=.7)
    n = 48
    verts, uvs = [(0, 0, .008)], [(.5, .5)]
    for i in range(n):
        an = math.tau * i / n
        verts.append((math.cos(an), math.sin(an), .008))
        uvs.append((.5 + .5 * math.cos(an), .5 + .5 * math.sin(an)))
    faces = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
    obs = [lib.objet("nappe", verts, faces, m, uvs, lisser=False)]
    rng = random.Random(4)
    for i in range(16):                                             # caillots, débris
        an, r = rng.uniform(0, math.tau), rng.random() ** 1.6 * .5
        s = rng.uniform(.006, .020)                                   # à fleur d'eau, mous et sombres : anguleux, ils font des cailloux
        obs.append(lib.patate("caillot", (math.cos(an) * r, math.sin(an) * r, .003), (s, s * rng.uniform(.6, 1.8), s * .22), chair(i % 3, True), i, .4, 1.8, 4))
    return obs, {}


def bouchon_flotteur(p):
    blanc = lib.matiere("bouchon_blanc", teinte=(.72, .68, .58), rug=.28)
    rouge = lib.matiere("bouchon_rouge", teinte=(.28, .010, .006), rug=.28)
    bas = [(0, -.033), (.010, -.031), (.019, -.022), (.023, -.010), (.0238, 0)]
    haut = [(.0238, 0), (.023, .010), (.019, .022), (.010, .031), (0, .033)]
    obs = [lib.revolution("b0", bas, blanc, 28, p), lib.revolution("b1", haut, rouge, 28, p),
           lib.revolution("tige", [(0, .030), (.0035, .031), (.003, .060), (0, .061)], blanc, 10, p)]
    return obs


def main_bouchon():
    """Ta main. Elle flotte, et elle serre encore le bouchon."""
    bras, pts, depart, axe = bras_seul("Female_Adult_01", "R", .0, 7, doigts=52, style="noye")
    f_, h = pts["R Forearm"], pts["R Hand"]
    coupe = f_.lerp(h, .55)
    u = (h - f_).normalized()
    trancher(bras, coupe, u)
    i1, i4, i2 = pts["R Finger1"], pts["R Finger4"], pts["R Finger2"]
    n_paume = -(i2 - h).normalized().cross((i1 - i4).normalized()).normalized()
    obs = [bras] + moignon(coupe + u * .006, -u, .029, 11, .030, 6)
    centre = h.lerp(i2, .80) + n_paume * .030
    # la paume vers le ciel, les doigts devant : couchée sur l'eau
    M = orienter(obs, h, i2 - h, n_paume, (.02, 0, -.014))
    b = bouchon_flotteur((0, 0, 0))
    lib.placer(b, Matrix.Translation(M @ centre) @ Matrix.Rotation(.5, 4, "Y"))
    lib.transformer(b, Matrix())
    obs += b
    lib.transformer(obs, Matrix.Rotation(-math.pi / 2 + .35, 4, "Z") @ Matrix.Rotation(.12, 4, "Y"))
    return obs, {"vues": [((.32, -.20, .16), (0, -.02, 0), 70, [((-.2, -.3, .3), 3, (1.0, .6, .3), .05), ((.3, .2, .3), 1, (.55, .66, 1.0), .2)], ""),
                          ((.04, -.22, .30), (0, -.03, 0), 70, [((-.2, -.3, .3), 3, (1.0, .6, .3), .05), ((.3, .2, .3), 1, (.55, .66, 1.0), .2)], "_visage")]}


def bois(nom="bois_use", teinte=(.9, .8, .68), rug=.55):
    return lib.tex_matiere(nom, "distressed_painted_planks", teinte, rug)


def bois_sombre():
    return lib.tex_matiere("bois_noir", "dark_wood", (.7, .55, .45), .45)


def echardes(p, axe, rayon, graine, mat, n=14, long=.09):
    rng = random.Random(graine)
    p, a = V(p), V(axe).normalized()
    u = a.orthogonal().normalized()
    w = a.cross(u)
    obs = []
    for i in range(n):
        an, r = rng.uniform(0, math.tau), rayon * rng.uniform(0, .85)
        s = p + (u * math.cos(an) + w * math.sin(an)) * r - a * .01
        l = long * rng.uniform(.25, 1.0)
        obs.append(lib.tube("echarde", [s, s + a * l + V((rng.uniform(-.008, .008), rng.uniform(-.008, .008), rng.uniform(-.008, .008)))], [rayon * .34, .0004], mat, n=5))
    return obs


def empreinte_main(p, cap, taille=1.0, graine=0, mat=None, glisse=0.0, n=(0, 0, 1)):
    """Une main sanglante à plat, avec la traînée quand elle a glissé : un calque découpé, peint. cap : angle des doigts depuis +y."""
    frais = mat is not None and mat.name == "sang_frais"
    g = round(min(glisse, .4), 2)
    cle = f"empreinte_{graine % 7}_{int(g * 100)}_{int(frais)}"
    x0, x1, y0, y1 = -.09 - g, .15, -.085, .095
    P = peinture.Planche(x0, x1, y0, y1, .0006, "dark_wood", 1.0, (1, 1, 1), .3)
    k = P.main((0, 0), 0.0, 1.0, g, graine)
    epais = lib.lisse(k, .45, 1.0)
    C = np.array((.26, .030, .018)) + (np.array((.10, .004, .003)) - (.26, .030, .018)) * (epais * lib.lisse(P.bruit(60, graine + 9), .35, .65))[..., None]
    if frais:
        C = C * 1.15
    a = lib.lisse(k, .16, .55)
    f = lib.COMMUN / f"{cle}.png"
    lib.ecrire(f, np.dstack([C, a]))
    m = lib.matiere(cle, f, rug=.08 if frais else .24, genre="masque", spec=.6)
    w = taille
    verts = [(x0 * w, y0 * w, .0009), (x1 * w, y0 * w, .0009), (x1 * w, y1 * w, .0009), (x0 * w, y1 * w, .0009)]
    ob = lib.objet("empreinte", verts, [(0, 1, 2, 3)], m, [(0, 0), (1, 0), (1, 1), (0, 1)], lisser=False)
    M = Matrix.Translation(V(p)) @ V((0, 0, 1)).rotation_difference(V(n)).to_matrix().to_4x4() @ Matrix.Rotation(cap + math.pi / 2, 4, "Z")
    lib.placer([ob], M)
    return [ob]


def rame():
    """La rame, cassée net, avec des marques de dents et la trace d'une main."""
    P = peinture.Planche(-.10, .10, -.62, .56, .0007, "distressed_painted_planks", .7, (.82, .74, .62), .5)
    P.sang(P.main((.004, -.20), math.radians(-60), .86, .13, 7), 1, 7)
    P.sang(np.maximum(P.trainee((.0, -.42), (.02, -.56), .03, .02, 8), P.gouttes((0, -.30), .25, 30, .001, .004, 9)), 1, 8)
    for rang, y0 in ((1, .30), (-1, .385)):                       # l'arc des dents
        for i in range(9):
            x = -.066 + .0165 * i
            y = y0 + rang * .045 * (1 - (x / .08) ** 2)
            trou, _t = P.capsule((x, y), (x + .002, y - .012 * rang), .0062, .0024, bord=.3)
            P.C = P.C * (1 - trou[..., None] * .9)
            eclat, _t = P.capsule((x + .001, y - .012 * rang), (x + .004, y - .032 * rang), .0022, .0006)
            P.C = P.C * (1 - eclat[..., None]) + np.array((.62, .46, .28)) * eclat[..., None]
            P.relief -= 2.5 * trou
    P.sang(P.flaque((.02, .34), .05, 11) * .7, 0, 11)
    m = P.matiere("rame_peinte")
    obs = []
    manche = lib.tube("manche", [(0, -.55, .012), (0, -.2, .012), (0, .15, .012)], .019, m, n=16, bouts=False)
    P.uv(manche)
    obs.append(manche)
    obs += echardes((0, -.55, .012), (0, -1, 0), .019, 3, bois("bois_frais_rame", (1.3, 1.05, .75), .7), 12, .10)
    contour = [(.019, .08), (.040, .17), (.072, .30), (.082, .44), (.070, .52), (.035, .555), (0, .56)]
    bord = [(x, y) for x, y in contour] + [(-x, y) for x, y in contour[-2::-1]]
    n = len(bord)
    verts = [(x, y, z) for z in (.004, .020) for x, y in bord]
    faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    pale = lib.objet("pale", verts, faces, m, lisser=False)
    P.uv(pale)
    obs.append(pale)
    nervure = lib.tube("nervure", [(0, .10, .019), (0, .30, .020), (0, .42, .019)], [.015, .008, .002], m, n=10)
    P.uv(nervure)
    obs.append(nervure)
    lib.transformer(obs, Matrix.Rotation(.5, 4, "Z") @ Matrix.Translation((0, 0, -.006)))
    return obs, {"vues": [((.35, -.75, .8), (0, -.05, 0), 55, [((-.6, -.7, .8), 9, (1.0, .6, .3), .1), ((.7, .3, .7), 3, (.55, .66, 1.0), .4)], "")]}


def tissu_tache(nom, fond, graine, sang=1.0):
    def f(P):
        C = np.tile(fond, (len(P), 1)) * (.85 + .3 * lib.fbm(P * (60, 6, 1), 9, graine))[:, None]
        C *= (.9 + .2 * lib.bruit(P, 420, graine + 1))[:, None]
        k = lib.lisse(lib.fbm(P, 7, graine + 2), .40, .60) * sang
        C = lib.mel(C, (.17, .012, .008), k * .92)
        C = lib.mel(C, (.07, .004, .004), lib.lisse(lib.fbm(P, 16, graine + 3), .55, .70) * sang)
        return C
    t = lib.texture(f"tissu_{nom}", 512, f, .5, graine)
    return lib.matiere(f"tissu_{nom}", t, rug=.32, genre="masque" if False else "opaque")


def lambeau():
    """Un pan de chemise, déchiré, qui flotte avec ce qu'il a emporté."""
    mat = tissu_tache("chemise", (.24, .27, .30), 3, 1.0)
    n = 150                                          # assez fin pour que la déchirure ne fasse pas de marches d'escalier
    u, v = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, n))
    P = np.stack([u.ravel(), v.ravel(), np.zeros(n * n)], 1)
    x = u.ravel() * .25 * (1 + .25 * (lib.fbm(P, 1.6, 1) - .5))
    y = v.ravel() * .17 * (1 + .3 * (lib.fbm(P, 1.6, 2) - .5))
    z = .028 * (lib.fbm(P, 2.6, 3) - .42) + .006 * np.sin(u.ravel() * 9 + 3 * lib.fbm(P, 2, 4))
    bord = np.maximum(np.abs(u.ravel()), np.abs(v.ravel())) + 1.1 * (lib.fbm(P, 3.4, 5) - .5) + .28 * (lib.fbm(P, 17.0, 8) - .5)
    trou = lib.fbm(P, 4.2, 6)
    garde = (bord < .86) & (trou < .66)
    idx = -np.ones(n * n, int)
    idx[garde] = np.arange(garde.sum())
    verts = np.stack([x, y, z], 1)[garde]
    uvs = np.stack([x, y], 1)[garde] * 2
    faces = []
    for j in range(n - 1):
        for i in range(n - 1):
            q = [j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i]
            if all(garde[k] for k in q):
                faces.append(tuple(idx[k] for k in q))
    obs = [lib.objet("pan", verts, faces, mat, uvs)]
    bouton = lib.matiere("bouton", teinte=(.55, .50, .40), rug=.25)
    for i in range(3):
        obs.append(lib.revolution("bouton", [(0, 0), (.0075, 0), (.008, .002), (.004, .003), (0, .0025)], bouton, 16, (-.1 + .075 * i, .045, .022)))
    fil = details.fil_noir()
    rng = random.Random(8)
    for i in range(22):
        s = V((rng.uniform(-.2, .2), rng.choice((-1, 1)) * rng.uniform(.09, .13), .0))
        obs.append(lib.tube("effiloche", lib.courbe([s, s * 1.15 + V((rng.uniform(-.02, .02), 0, .004)), s * 1.3 + V((rng.uniform(-.04, .04), 0, 0))], 8), .0009, mat, n=4))
    obs += moignon((.07, -.01, .012), (1, -.2, .1), .042, 17, .022, 5, mat)
    return obs, {"visage": [[.05, 0, 0], [.2, -.55, .8]]}


def corps_flottant():
    """Le dos d'un homme, à demi sous l'eau, la tête la première ; la morsure en arc dans la chemise."""
    arc = []
    for i in range(9):                                                   # l'arc de la mâchoire sur le dos et le flanc
        a = math.radians(-70 + 17 * i)
        arc.append((.02 + .16 * math.cos(a), .10, 1.17 + .15 * math.sin(a)))
    t = [(p, .050, (.13, .006, .005), 1.0) for p in arc] + [((.14, .08, 1.16), .15, (.22, .020, .012), 1.0), ((-.05, .10, 1.35), .12, (.16, .010, .008), .8),
                                                              ((-.30, .02, 1.33), .12, (.13, .006, .005), 1.0)]
    c = habille("Male_Adult_03", t, "noye", 9, tete="Walter", nom="noye_dos", tenue_seule=False, cheveux="Hair_S_SideSweptFringe")
    repos_arc = [c.proche(p, "tenue") for p in arc]
    c.poser(None)
    i_arc = []
    cand = c._sommets("tenue")
    for p in arc:
        i_arc.append(cand[int(np.argmin(np.linalg.norm(c.repos[cand] - np.array(p), axis=1)))])
    c.bras("L", (.34, -.12, 1.62), coude_cote=1.0, coude_bas=.2)
    c.bras("R", (-.62, -.02, 1.10), coude_cote=1.0, coude_bas=.3)
    c.tourner("Head", "z", 28)
    ob = c.figer(au_sol=False, centre=None)
    pts = c.points
    epaule = pts["L UpperArm"]
    bm_co = np.array([v.co for v in ob.data.vertices])
    # le bras gauche manque sous le coude
    f_, h = pts["L Forearm"], pts["L Hand"]
    u = (h - f_).normalized()
    coupe = f_.lerp(h, .12)
    arc_pts = [(c.ob.data.vertices[i].co.copy(), c.ob.data.vertices[i].normal.copy()) for i in i_arc]
    rogner(ob, lambda co: ~(((co - np.array(coupe)) @ np.array(u) > 0) & segment_proche(co, coupe, coupe + u * .7, .16)))
    obs = [ob]
    obs += moignon(coupe, u, .040, 21, .075, 8)
    rng = random.Random(3)
    for i, (p, n) in enumerate(arc_pts):
        n = n.normalized()
        t_ = (arc_pts[min(i + 1, 8)][0] - arc_pts[max(i - 1, 0)][0]).normalized()
        rot = Matrix((t_, n.cross(t_).normalized(), n)).transposed().to_euler()
        obs.append(lib.patate("trou", p + n * .001, (.026, .016, .011), chair(1, True), i, .8, 3, 3, rot=rot))
        obs.append(lib.patate("bourrelet", p + n * .004 + n.cross(t_) * .012, (.020, .007, .008), chair(0), i + 4, .9, 3.5, 3, rot=rot))
        if i in (2, 4, 6):
            obs.append(lib.tube("cote", lib.courbe([p - t_ * .035 + n * .004, p + n * .016, p + t_ * .04 + n * .002], 14), [.0055] * 12 + [.003, .001], os_mat(), n=8))
        for k in range(2):
            s = p + t_ * rng.uniform(-.02, .02)
            obs.append(lib.tube("fibre", lib.courbe([s, s + n * .02 + t_ * rng.uniform(-.02, .02), s + n * .008 + n.cross(t_) * rng.uniform(-.05, .05)], 10), [.003 * (1 - j / 12) + .0006 for j in range(10)], chair(2), n=5))
    # à plat ventre : le devant vers le bas, la tête vers l'avant ; le dos émerge à peine
    lib.transformer(obs, Matrix.Rotation(math.pi / 2, 4, "X"))
    centre = Matrix.Rotation(math.pi / 2, 4, "X") @ pts["Spine2"]
    dos = max((Matrix.Rotation(math.pi / 2, 4, "X") @ p).z for p, _ in arc_pts)
    lib.transformer(obs, Matrix.Translation((-centre.x, -centre.y, .035 - dos)))
    return obs, {"visage": [[0, -.05, .03], [.45, -.5, .75]]}


def botte():
    """Une botte de caoutchouc, droite sur l'eau. Elle n'est pas vide."""
    caoutchouc = lib.matiere("caoutchouc", teinte=(.020, .026, .016), rug=.22)
    semelle = lib.matiere("semelle", teinte=(.012, .010, .008), rug=.6)
    z = [-.22, -.16, -.10, -.02, .05, .11, .145, .150]
    r = [.052, .056, .056, .060, .068, .072, .074, .069]
    n = 32
    verts, faces, uvs = [], [], []
    for i, (zz, rr) in enumerate(zip(z, r)):
        for k in range(n + 1):
            a = math.tau * k / n
            pli = 1 + .05 * math.sin(a * 3 + zz * 60) * math.exp(-((zz + .10) / .05) ** 2)
            verts.append((rr * pli * math.cos(a), rr * pli * math.sin(a), zz))
            uvs.append((k / n, zz * 3))
    for i in range(len(z) - 1):
        for k in range(n):
            a = i * (n + 1) + k
            faces.append((a, a + 1, a + n + 2, a + n + 1))
    obs = [lib.objet("tige", verts, faces, caoutchouc, uvs)]
    pied = lib.patate("pied", (0, -.07, -.22), (.058, .14, .045), caoutchouc, 2, .08, 1.5, 4)
    obs.append(pied)
    obs.append(lib.cube("semelle", (.10, .25, .022), (0, -.075, -.262), semelle, biseau=.01))
    obs.append(lib.tube("bord", [(math.cos(a) * .0745, math.sin(a) * .0745, .148) for a in np.linspace(0, math.tau, 33)[:-1]], .0045, caoutchouc, n=8, ferme=True))
    jean = tissu_tache("jean", (.11, .16, .26), 11, .8)
    obs.append(lib.tube("jambe", [(0, 0, -.05), (.002, .004, .10), (.006, .008, .165)], [.052, .056, .058], jean, n=24, bouts=False))
    obs += moignon((.005, .008, .155), (.05, .08, 1), .056, 23, .085, 10, jean)
    for i in range(6):
        a = i * 1.1
        obs.append(details.coulure((math.cos(a) * .0752, math.sin(a) * .0752, .146), .05 + .03 * (i % 3), .0036, i, details.sang(False)))
    lib.transformer(obs, Matrix.Rotation(.07, 4, "Y") @ Matrix.Translation((0, 0, .03)))
    return obs, {"visage": [[0, 0, .15], [.25, -.6, .7]]}


# ------------------------------------------------------------------ le vestiaire
def etiquette(p, graine, fil_rouge=True):
    carton = lib.matiere("carton", teinte=(.46, .36, .21), rug=.8)
    encre = lib.matiere("encre", teinte=(.015, .010, .020), rug=.6)
    rng = random.Random(graine)
    p = V(p)
    a = rng.uniform(-.22, .22)
    R = Matrix.Rotation(a, 3, "Y")
    obs = [lib.cube("etiq", (.060, .002, .034), tuple(p), carton, rot=(0, a, 0))]
    for k, z in enumerate((.007, -.001, -.009)):
        x = -.022
        pts = [p + R @ V((x, -.0016, z))]
        while x < .02 - .012 * k:
            x += .0022
            pts.append(p + R @ V((x, -.0016, z + rng.uniform(-.0022, .0022))))
        obs.append(lib.tube("ecrit", pts, .00045, encre, n=4))
    rouge = lib.matiere("fil_rouge", teinte=(.22, .008, .006), rug=.5)
    q = p + R @ V((-.022, 0, .016))
    obs.append(lib.tube("ficelle", lib.courbe([q, q + V((-.006, .004, .03)), q + V((.004, .012, .058))], 12), .0009, rouge if fil_rouge else encre, n=5))
    return obs


def clou(p):
    fer = lib.tex_matiere("fer_rouille", "green_metal_rust", (.45, .25, .16), .5)
    p = V(p)
    return [lib.tube("crochet", lib.courbe([p + V((0, .01, 0)), p + V((0, -.045, -.004)), p + V((0, -.06, .012)), p + V((0, -.052, .030))], 20), [.0058] * 18 + [.004, .0025], fer, n=8),
            lib.patate("platine", p, (.014, .005, .022), fer, 1, .1, 2, 2)]


def chapeau(p, style, graine, penche=0.0):
    paille = lib.tex_matiere("paille", "brown_leather", (2.3, 2.3, 1.55), .8)
    feutre = lib.tex_matiere("feutre", "velour_velvet", (.16, .11, .08), .9)
    ruban = lib.matiere("ruban", teinte=(.07, .008, .006), rug=.6)
    p = V(p)
    if style == "paille":
        mat, prof = paille, [(.175, .000), (.150, -.004), (.095, .002), (.088, .010), (.084, .060), (.068, .082), (.030, .090), (0, .086)]
    elif style == "feutre":
        mat, prof = feutre, [(.140, .004), (.135, -.002), (.092, .000), (.086, .012), (.078, .095), (.060, .108), (.030, .100), (0, .092)]
    else:
        mat, prof = lib.matiere("toile_casquette", teinte=(.030, .068, .155), rug=.92), [(.090, -.002), (.091, .020), (.084, .055), (.060, .078), (.028, .088), (0, .090)]
    obs = [lib.revolution("chapeau", prof, mat, 36)]
    if style != "casquette":
        obs.append(lib.revolution("ruban", [(.0895, .012), (.087, .040)], ruban, 36))
    else:
        angles = np.linspace(math.radians(220), math.radians(320), 13)              # visière arrondie
        v = [(math.cos(a) * .089, math.sin(a) * .089, .004) for a in angles]
        v += [(math.cos(a) * r, math.sin(a) * r, -.010) for k, a in enumerate(angles) for r in (.089 + .058 * math.sin(math.pi * (k + .25) / 12.5) ** .6,)]
        obs.append(lib.objet("visiere", v, [(i, i + 1, i + 14, i + 13) for i in range(12)], mat))
    # pendu au clou : le dessus du chapeau vers nous
    M = Matrix.Translation(p) @ Matrix.Rotation(penche, 4, "Y") @ Matrix.Rotation(math.pi / 2 - .12, 4, "X")
    lib.placer(obs, M)
    return obs


def chaussures(who, p, graine, penche=(.0, .0)):
    """La paire d'un passant, pendue par les lacets, pointe en bas."""
    c = corps.Corps(who, tete="Walter", nom=f"pieds_{who}")
    c.poser(None)
    ob = c.figer(au_sol=True, centre=None)
    zc = c.points["L Foot"].z + .035
    rogner(ob, lambda co: (co[:, 2] < zc) & (np.abs(co[:, 0]) < .45))
    obs = []
    p = V(p)
    lacet = lib.matiere("lacet", teinte=(.045, .032, .02), rug=.8)
    for i, cote in enumerate(("L", "R")):
        o = ob if i else ob.copy()
        if not i:
            o.data = ob.data.copy()
            bpy.context.scene.collection.objects.link(o)
        obs.append(o)
    rng = random.Random(graine)
    res = []
    for i, (o, cote) in enumerate(zip(obs, ("L", "R"))):
        s = 1 if cote == "L" else -1
        rogner(o, lambda co: co[:, 0] * s > 0)
        cheville = c.points[f"{cote} Foot"]
        dest = p + V((s * .045 + rng.uniform(-.012, .012), -.055 - .008 * i, -.23 - .06 * i + rng.uniform(-.03, .03)))
        M = (Matrix.Translation(dest) @ Matrix.Rotation(rng.uniform(-.35, .35), 4, "Y") @ Matrix.Rotation(rng.uniform(-.5, .5), 4, "Z")
             @ Matrix.Rotation(math.radians(74), 4, "X") @ Matrix.Translation(-cheville))
        lib.transformer([o], M)
        res.append(o)
        res.append(lib.tube("lacet", lib.courbe([p, p.lerp(dest, .45) + V((s * .025, -.01, 0)), dest + V((0, -.01, .02))], 16), .0022, lacet, n=5))
        res.append(details.coulure(dest + V((0, -.02, -.19)), .05, .0025, graine + i))
    return res


def doigt_alliance(p, graine=3):
    """Au troisième crochet : une alliance. Le doigt est encore dedans. Vernis."""
    p = V(p)

    def f(P):
        C = np.tile((.62, .47, .40), (len(P), 1))
        C = lib.mel(C, (.44, .34, .38), lib.lisse(lib.fbm(P, 90, 2), .45, .7) * .8)
        C = lib.mel(C, (.34, .14, .15), lib.lisse(lib.fbm(P, 45, 4), .55, .72) * .6)
        C = lib.mel(C, C * .75, lib.lisse(np.abs(np.sin(P[:, 1] * 900 + 5 * lib.fbm(P, 60, 6))), .2, .02) * .5)
        return C
    peau = lib.matiere("peau_doigt", lib.texture("peau_doigt", 256, f, .1), rug=.42, spec=.4)
    vernis = lib.matiere("vernis", teinte=(.23, .006, .022), rug=.06, spec=.8)
    ongle_nu = lib.matiere("lunule", teinte=(.42, .28, .26), rug=.25)
    or_ = lib.matiere("or", teinte=(.95, .66, .26), rug=.16, metal=1.0)
    pts = [p, p + V((.002, -.006, -.022)), p + V((.004, -.008, -.040)), p + V((.006, -.008, -.058)), p + V((.009, -.005, -.072))]
    obs = [lib.tube("doigt", lib.courbe(pts, 30), [(.0108 - .0032 * i / 29) * (1 + .11 * math.exp(-((i - 13) / 2.4) ** 2) + .08 * math.exp(-((i - 22) / 2.0) ** 2)) for i in range(30)], peau, n=18)]
    obs.append(lib.patate("pulpe", tuple(pts[-1] + V((0, .0005, -.001))), (.0078, .0076, .0085), peau, 4, .06, 2, 3))
    obs.append(lib.patate("ongle", tuple(pts[-1] + V((.0002, -.0062, -.001))), (.0058, .0024, .0100), vernis, 5, .02, 2, 4, rot=(-.12, -.18, 0)))
    obs.append(lib.patate("lunule", tuple(pts[-1] + V((-.001, -.0068, .0078))), (.0040, .0016, .0024), ongle_nu, 6, .02, 2, 3))
    q = p.lerp(pts[2], .62)
    obs.append(lib.tube("alliance", [q + V((math.cos(a) * .0110, math.sin(a) * .0110, 0)) for a in np.linspace(0, math.tau, 41)[:-1]], .0019, or_, n=10, ferme=True))
    obs += moignon(p, (-.1, .3, 1), .0108, graine, .011, 3)
    obs.append(details.coulure(tuple(pts[-1] + V((0, 0, -.006))), .05, .0022, 9))
    return obs


def vestiaire():
    """Le mur aux trophées : ce qui reste des débiteurs, étiqueté, avec un prix."""
    m, ms = bois("bois_mur", (.34, .27, .20), .7), bois_sombre()
    rng = random.Random(12)
    obs = []
    x = -1.0
    while x < .999:
        l = min(rng.uniform(.13, .19), 1.0 - x)
        obs.append(lib.cube("planche", (l - .006, .03, 1.80 + rng.uniform(-.02, 0)), (x + l / 2, .016, .90), m, biseau=.004))
        x += l
    obs.append(lib.cube("traverse", (2.0, .035, .085), (0, -.012, 1.56), ms, biseau=.006))
    obs.append(lib.cube("traverse2", (2.0, .035, .085), (0, -.012, 1.02), ms, biseau=.006))
    obs.append(lib.cube("tablette", (2.0, .17, .035), (0, -.085, .42), ms, biseau=.006))
    hauts = [(-.82, "paille"), (-.50, "casquette"), (-.17, None), (.17, "feutre"), (.50, None), (.82, "paille")]
    for i, (x, st) in enumerate(hauts):
        obs += clou((x, -.032, 1.57))
        if st:
            obs += chapeau((x, -.085, 1.54), st, i, rng.uniform(-.25, .25))
            obs += etiquette((x + .07, -.16, 1.40), 20 + i)
    obs += doigt_alliance((-.17, -.092, 1.578))                       # troisième crochet
    obs += etiquette((-.115, -.075, 1.47), 33)
    for i, (who, x) in enumerate((("Female_Adult_11", .50), ("Male_Adult_07", -.66), ("Female_Adult_15", -.30), ("Male_Adult_14", .20), ("Female_Adult_07", .78))):
        obs += clou((x, -.032, 1.035))
        obs += chaussures(who, (x, -.082, 1.035), 40 + i)
        obs += etiquette((x + .075, -.12, .72 + rng.uniform(-.06, .06)), 50 + i)
    obs += chaussures("Male_Adult_01", (.50, -.085, 1.56), 61)
    obs += etiquette((.58, -.12, 1.27), 62)
    # sur la tablette : les petites choses
    or_ = lib.matiere("or", teinte=(.95, .66, .26), rug=.16, metal=1.0)
    verre = lib.matiere("verre_lunettes", teinte=(.6, .65, .66), rug=.03, genre="verre", alpha=.15)
    fil_ = lib.matiere("monture", teinte=(.45, .36, .18), rug=.25, metal=1.0)
    for cx in (-.50, -.44):
        obs.append(lib.tube("cercle", [(cx + math.cos(a) * .024, -.10 + math.sin(a) * .019, .442) for a in np.linspace(0, math.tau, 29)[:-1]], .0018, fil_, n=6, ferme=True))
    obs.append(lib.tube("pont", [(-.476, -.10, .442), (-.47, -.108, .446), (-.464, -.10, .442)], .0016, fil_, n=6))
    obs.append(lib.patate("verre", (-.50, -.10, .442), (.023, .018, .0016), verre, 1, .02, 2, 3))
    email = lib.matiere("dent", teinte=(.66, .55, .33), rug=.2)
    bocal = lib.matiere("bocal", teinte=(.80, .86, .82), rug=.04, genre="verre", alpha=.16)
    for i in range(46):                                            # un bocal de dents en or et d'alliances
        a, r = rng.uniform(0, math.tau), rng.random() ** .5 * .042
        p = (.62 + math.cos(a) * r, -.09 + math.sin(a) * r, .444 + rng.random() * .040)
        if i % 3:
            obs.append(lib.patate("dent", p, (.0052, .0048, .0085), or_ if i % 3 == 1 else email, i, .35, 2, 2, rot=(rng.uniform(-2, 2), rng.uniform(-2, 2), 0)))
        else:
            rot = Matrix.Rotation(rng.uniform(-1, 1), 3, "X") @ Matrix.Rotation(rng.uniform(-1, 1), 3, "Y")
            obs.append(lib.tube("bague", [V(p) + rot @ V((math.cos(a_) * .010, math.sin(a_) * .010, 0)) for a_ in np.linspace(0, math.tau, 21)[:-1]], .0016, or_, n=6, ferme=True))
    obs.append(lib.revolution("bocal", [(.052, 0), (.056, .012), (.056, .12), (.040, .135), (.040, .15)], bocal, 32, (.62, -.09, .44)))
    for x0, z0 in ((-.17, 1.40), (.35, .98), (-.82, .9)):
        obs.append(details.coulure((x0, -.003, z0), .32, .0045, int(x0 * 10) + 30))
    obs += empreinte_main((.34, -.0005, .66), 0, .9, 71, details.sang(), .22, (0, -1, 0))
    return obs, {"reperes_alliance": lib.ue((-.17, -.10, 1.53)),
                 "vues": [((.9, -2.4, 1.35), (0, 0, 1.0), 45, [((-1.3, -1.5, 2.0), 30, (1.0, .6, .3), .15), ((1.6, -1.2, 1.2), 6, (.55, .66, 1.0), .8)], ""),
                          ((-.02, -.46, 1.55), (-.165, -.08, 1.52), 75, [((-.55, -.5, 1.75), 4, (1.0, .6, .3), .08), ((.4, -.3, 1.4), 1, (.55, .66, 1.0), .2)], "_visage")]}


def os_tas():
    """Des os longs, rongés, au bord de la boue."""
    m = os_mat()
    rng = random.Random(9)
    obs = []

    def long(a, b, r, graine):
        a, b = V(a), V(b)
        u = b - a
        pts = [a + u * (i / 11) + V((0, 0, .004 * math.sin(i * .5))) for i in range(12)]
        R = [r * (1.75 if i in (0, 11) else 1.25 if i in (1, 10) else .85) for i in range(12)]
        o = [lib.tube("fut", pts, R, m, n=14)]
        for p, s in ((a, -1), (b, 1)):
            t = u.normalized().orthogonal().normalized()
            for k in (1, -1):
                o.append(lib.patate("condyle", p + t * k * r * .95 + u.normalized() * s * r * .3, (r * 1.15,) * 3, m, graine + k + s, .25, 2.5, 3))
        return o
    obs += long((-.33, .02, .03), (.10, -.06, .028), .0145, 1)
    obs += long((.02, .10, .022), (.37, .02, .02), .0115, 2)
    obs += long((-.20, -.13, .02), (.05, -.18, .018), .0085, 3)
    for i in range(6):                                             # des côtes
        x = -.14 + .052 * i
        pts = [(x, .02, .006), (x - .02, .10, .05 + .004 * i), (x + .01, .19, .045), (x + .05, .235, .008)]
        obs.append(lib.tube("cote", lib.courbe(pts, 22), [.0068] * 16 + [.006, .005, .004, .003, .002, .001], m, n=8))
    for i in range(9):                                             # des vertèbres
        p = V((-.30 + .034 * i + rng.uniform(-.008, .008), .10 + .03 * math.sin(i), .014))
        obs.append(lib.patate("vertebre", p, (.015, .018, .013), m, 30 + i, .35, 3, 3))
        for s in (1, -1):
            obs.append(lib.tube("apophyse", [p, p + V((0, s * .030, .006))], [.0055, .002], m, n=6))
    # une chaîne avec sa médaille, restée dessus
    or_ = lib.matiere("or", teinte=(.95, .66, .26), rug=.16, metal=1.0)
    for i in range(46):
        a = i / 45 * math.pi * 1.6
        p = V((-.05 + .09 * math.cos(a), -.05 + .06 * math.sin(a), .042 - .014 * (i / 45)))
        rot = Matrix.Rotation(a + math.pi / 2, 3, "Z") @ Matrix.Rotation((i % 2) * 1.4, 3, "X")
        obs.append(lib.tube("maillon", [p + rot @ V((math.cos(b) * .0042, math.sin(b) * .0026, 0)) for b in np.linspace(0, math.tau, 9)[:-1]], .0008, or_, n=4, ferme=True))
    obs.append(lib.revolution("medaille", [(0, 0), (.014, 0), (.015, .002), (.012, .003), (0, .0035)], or_, 24, (.04, -.05, .030)))
    for i in range(5):
        obs.append(details.flaque((rng.uniform(-.3, .3), rng.uniform(-.15, .2), 0), rng.uniform(.03, .07), i, .001))
    return obs, {"visage": [[-.05, -.02, .03], [.2, -.6, .65]]}


def planches():
    """Le ponton après : la traînée, les mains qui ont essayé de tenir, les ongles."""
    P = peinture.Planche(-1.25, 1.25, -.62, .62, .00125, "dark_wood", 1.0, (.80, .70, .58), .5)
    P.sang(P.trainee((-.55, .02), (1.18, -.03), .21, .10, 3, 110), 1, 3)
    P.sang(P.trainee((-.40, -.12), (1.22, .10), .09, .06, 4, 190), 1, 4)
    P.sang(P.flaque((-.52, .0), .27, 5), 1, 5)
    P.sang(P.flaque((-.36, .17), .11, 6), 1, 6)
    P.sang(P.gouttes((-.45, 0), .60, 160, .002, .011, 7), 1, 7)
    P.sang(P.main((.22, .30), math.radians(196), 1.0, .30, 5), 1, 9)        # doigts vers l'arrière : on les tire
    P.sang(P.main((.58, -.27), math.radians(163), .96, .38, 6), 1, 10)
    P.sang(P.main((.95, .22), math.radians(178), .92, .20, 8) * .85, 1, 11)
    for k, (a, b) in enumerate((((.34, .36), (.92, .30)), ((.70, -.33), (1.20, -.24)), ((.98, .14), (1.24, .10)))):
        P.griffures(a, b, 4, .019, 20 + k)
        P.sang(np.maximum(P.gouttes(a, .04, 8, .002, .007, 30 + k), P.gouttes(b, .02, 4, .002, .005, 33 + k)), 1, 30 + k)
    m = P.matiere("ponton_peint")
    rng = random.Random(21)
    obs = []
    y = -.60
    while y < .599:
        l = min(rng.uniform(.14, .17), .60 - y)
        o = lib.cube("planche", (2.40 + rng.uniform(-.04, .04), l - .008, .058), (rng.uniform(-.02, .02), y + l / 2, -.029), m, biseau=.005)
        P.uv(o)
        obs.append(o)
        y += l
    ongle = lib.matiere("ongle_arrache", teinte=(.55, .34, .30), rug=.2)
    for x0, y0 in ((.93, .29), (1.19, -.25)):                          # un ongle resté dans le bois
        obs.append(lib.patate("ongle", (x0, y0, .0022), (.0068, .0055, .0012), ongle, 2, .3, 2, 3))
        obs.append(details.flaque((x0 - .006, y0, 0), .009, 3, .0008, details.sang(False), 20, .5))
    obs.append(details.flaque((-.50, .01, 0), .12, 4, .0022, details.sang(False), 60, .6))
    lib.transformer(obs, Matrix.Rotation(-math.pi / 2, 4, "Z"))        # la longueur vers l'avant
    return obs, {"vues": [((1.1, -1.5, 1.35), (0, -.1, 0), 50, [((-1.3, -1.2, 1.3), 30, (1.0, .6, .3), .15), ((1.4, .5, 1.2), 8, (.55, .66, 1.0), .6)], ""),
                          ((.45, -1.0, .55), (.20, -.45, 0), 60, [((-.4, -1.1, .7), 8, (1.0, .6, .3), .08), ((.7, .0, .5), 2, (.55, .66, 1.0), .3)], "_visage")]}


def pose_a_plat(style, graine):
    """Un chapeau du mur aux trophées, redressé : il flotte ou traîne, calotte en haut."""
    obs = chapeau((0, 0, 0), style, graine)
    lib.placer(obs, Matrix.Rotation(math.pi / 2 - .12, 4, "X").inverted())
    return obs, {"vues": [((.35, -.7, .5), (0, 0, .03), 55, [((-.8, -.9, 1.2), 14, (1.0, .7, .45), .15), ((1.0, .4, .5), 5, (.55, .66, 1.0), .5)], "")]}


def chapeau_flot():
    return pose_a_plat("paille", 3)


def casquette_flot():
    return pose_a_plat("casquette", 4)


REGISTRE = {"SM_alli_morsure": morsure, "SM_alli_sang": nappe_sang, "SM_alli_main_bouchon": main_bouchon, "SM_alli_rame": rame,
            "SM_alli_lambeau": lambeau, "SM_alli_corps": corps_flottant, "SM_alli_botte": botte, "SM_alli_vestiaire": vestiaire,
            "SM_alli_os": os_tas, "SM_alli_planches": planches,
            "SM_alli_chapeau": chapeau_flot, "SM_alli_casquette": casquette_flot}
