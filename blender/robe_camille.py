"""Robe classique de Camille, ajustée sur son corps MetaHuman (chantier 6 ; voir `unreal/scripts/robe.py`).

Entrée : `out/camille/corps.fbx` (corps entier de Camille, exporté de l'éditeur par `VC_ROBE=exporter`, SANS vêtement du Core Data).
Sortie : `out/camille/robe.fbx` (robe : corsage ajusté, petites manches, jupe évasée mi-mollet, une seule surface à une face),
         `out/camille/chaussures.fbx` (ballerines), `out/camille/robe_*.png` (vues de contrôle).

    "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup -P blender/robe_camille.py -- [--corps f.fbx] [--sortie dossier]

Méthode : le corsage est découpé DANS le maillage du corps (taille, encolure, manches), puis décalé le long des normales (aisance) : il épouse donc le corps ;
la jupe part de la boucle de taille et descend par anneaux, chaque anneau étant au moins aussi large que le corps à cette hauteur (hanches, cuisses) plus un jeu.
Rien n'est tiré au hasard. Mètres, z vers le haut ; devant = -y (convention d'import FBX de Blender pour un export d'Unreal).
"""
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

RACINE = Path(__file__).resolve().parent.parent
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def opt(nom, defaut):
    return args[args.index(nom) + 1] if nom in args else defaut


CORPS = opt("--corps", str(RACINE / "out" / "camille" / "corps.fbx"))
SORTIE = Path(opt("--sortie", str(RACINE / "out" / "camille")))
SORTIE.mkdir(parents=True, exist_ok=True)

# ---- réglages de la robe (mètres)
LONGUEUR_JUPE = 0.70          # de la taille à l'ourlet (mi-mollet pour 1,67 m)
EVASEMENT = 0.34              # tangente de l'angle d'évasement de la jupe (A-line, un peu plus de 14 degrés)
JEU_HANCHES = 0.040           # écart minimal jupe-corps
AISANCE_CORSAGE = 0.006       # décalage du corsage le long des normales
AISANCE_POITRINE = 0.010
FRACTION_MANCHE = 0.42        # fraction du bras (épaule -> coude) couverte par la manche
ANNEAUX = 28
PLIS = 0.012                  # amplitude des plis doux de la jupe (fraction du rayon)
NB_PLIS = 22


def charge():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=CORPS)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    corps = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith("LOD0"))
    os_ = {}
    for b in arm.data.bones:
        os_[b.name] = (arm.matrix_world @ b.head_local, arm.matrix_world @ b.tail_local)
    return arm, corps, os_


def bm_monde(obj):
    """Copie bmesh du maillage en coordonnées du monde, avec le groupe dominant de chaque sommet (couche d'entiers)."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.transform(obj.matrix_world)
    noms = {g.index: g.name for g in obj.vertex_groups}
    dom = bm.verts.layers.string.new("dom")
    deform = bm.verts.layers.deform.active
    for v in bm.verts:
        if deform is not None and len(v[deform]):
            g = max(v[deform].items(), key=lambda kv: kv[1])[0]
            v[dom] = noms.get(g, "").encode()
    return bm, dom


def tranche(pts, z, e=0.012, xmax=0.22):
    return [p for p in pts if abs(p.z - z) < e and abs(p.x) < xmax]


def centre(pts, z):
    t = tranche(pts, z)
    if not t:
        return Vector((0, 0, z))
    return Vector((0.0, (min(p.y for p in t) + max(p.y for p in t)) / 2, z))


def construit():
    arm, corps, os_ = charge()
    bm, dom = bm_monde(corps)
    pts = [v.co.copy() for v in bm.verts]
    MOTS_BRAS = ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky", "wrist", "clavicle")
    pts_sil = [v.co.copy() for v in bm.verts if not any(m in bytes(v[dom]).decode(errors="ignore") for m in MOTS_BRAS)]    # silhouette de la jupe : sans les bras
    print("corps :", len(pts), "sommets ; z de", round(min(p.z for p in pts), 3), "à", round(max(p.z for p in pts), 3))

    # ---- taille naturelle : tour de taille minimal entre 0,98 et 1,2 m
    meilleur = None
    for k in range(0, 23):
        z = 0.98 + 0.01 * k
        t = tranche(pts, z, 0.006)
        if len(t) < 8:
            continue
        tour = (max(p.x for p in t) - min(p.x for p in t)) + (max(p.y for p in t) - min(p.y for p in t))
        if meilleur is None or tour < meilleur[0]:
            meilleur = (tour, z)
    zt = meilleur[1] if meilleur else 1.05
    print("taille à z =", round(zt, 3))
    axe = centre(pts, zt)

    # ---- couper sous la taille
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, zt), plane_no=(0, 0, 1), clear_inner=True, clear_outer=False)

    # ---- manches : bras (groupes arm/hand) coupés après FRACTION_MANCHE de l'épaule au coude
    a_supprimer = set()
    for cote in ("l", "r"):
        sh = os_[f"upperarm_{cote}"][0]
        el = os_[f"lowerarm_{cote}"][0]
        axe_bras = (el - sh)
        L = axe_bras.length
        n = axe_bras.normalized()
        p0 = sh + axe_bras * FRACTION_MANCHE
        for v in bm.verts:
            nom = bytes(v[dom]).decode(errors="ignore")
            if not nom.endswith("_" + cote) and not nom.endswith(cote):
                continue
            est_bras = any(s in nom for s in ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky", "wrist", "twist", "bck", "fwd", "correctiveRoot"))
            if not est_bras:
                continue
            if (v.co - p0).dot(n) > 0:
                a_supprimer.add(v)
    # ---- encolure : le corps s'arrête à la base du cou (échancrure ronde large) ; on coupe 1,2 cm plus bas, avec un léger creux devant
    zmax = max(p.z for p in pts)
    cy = centre(pts, zmax - 0.06).y
    for v in bm.verts:
        p = v.co
        creux = 0.05 * max(0.0, 1.0 - (p.x / 0.09) ** 2) if p.y < cy else 0.0
        if p.z > zmax - 0.012 - creux:
            a_supprimer.add(v)
    bmesh.ops.delete(bm, geom=list(a_supprimer), context="VERTS")
    bm.verts.ensure_lookup_table()

    # ---- ne garder que la plus grande pièce connexe
    visites, pieces = set(), []
    for v in bm.verts:
        if v in visites:
            continue
        pile, piece = [v], []
        visites.add(v)
        while pile:
            u = pile.pop()
            piece.append(u)
            for e in u.link_edges:
                w = e.other_vert(u)
                if w not in visites:
                    visites.add(w)
                    pile.append(w)
        pieces.append(piece)
    pieces.sort(key=len, reverse=True)
    for p in pieces[1:]:
        bmesh.ops.delete(bm, geom=[v for v in p if v.is_valid], context="VERTS")
    print("corsage :", len(bm.verts), "sommets,", len(bm.faces), "faces, pièces écartées :", len(pieces) - 1)

    # ---- aisance le long des normales (plus ample sur la poitrine)
    bm.normal_update()
    for v in bm.verts:
        poitrine = max(0.0, 1.0 - abs(v.co.z - (zt + 0.17)) / 0.13)
        v.co += v.normal * (AISANCE_CORSAGE + (AISANCE_POITRINE - AISANCE_CORSAGE) * poitrine)

    # ---- jupe : anneaux depuis la boucle de taille
    boucle = [v for v in bm.verts if abs(v.co.z - zt) < 0.004 or (v.co.z < zt + 0.02 and any(e.is_boundary for e in v.link_edges))]
    boucle = [v for v in boucle if any(e.is_boundary for e in v.link_edges) and v.co.z < zt + 0.03]
    boucle.sort(key=lambda v: math.atan2(v.co.y - axe.y, v.co.x - axe.x))
    print("boucle de taille :", len(boucle), "sommets")
    N = len(boucle)
    theta = [math.atan2(v.co.y - axe.y, v.co.x - axe.x) for v in boucle]
    rayon0 = [math.hypot(v.co.x - axe.x, v.co.y - axe.y) for v in boucle]
    zh = zt - LONGUEUR_JUPE

    def silhouette(z, th, demi=math.radians(7)):
        """Rayon maximal du corps (jambes comprises) dans le secteur d'angle th, à la hauteur z."""
        c = centre(pts, z) if z > 0.8 else axe
        c = Vector((axe.x, c.y, z))
        r = 0.0
        for p in pts_sil:
            if abs(p.z - z) > 0.012:
                continue
            a = math.atan2(p.y - c.y, p.x - c.x)
            d = abs((a - th + math.pi) % (2 * math.pi) - math.pi)
            if d < demi:
                r = max(r, math.hypot(p.x - c.x, p.y - c.y))
        return r

    anneaux = [boucle]
    rayons = []
    zs = []
    for k in range(1, ANNEAUX + 1):
        s = k / ANNEAUX
        z = zt - LONGUEUR_JUPE * s
        zs.append(z)
        ligne = []
        for i in range(N):
            r_ev = rayon0[i] + EVASEMENT * (zt - z) * (0.55 + 0.45 * s)
            r_c = silhouette(z, theta[i]) + JEU_HANCHES * (1.0 if z > 0.55 else 1.4)
            ligne.append(max(r_ev, r_c) * (1 + PLIS * s * math.sin(NB_PLIS * theta[i] + 3 * s)))
        rayons.append(ligne)
    # lissage vertical puis angulaire des rayons
    for _ in range(14):
        for k in range(len(rayons)):
            a = rayons[k - 1] if k > 0 else rayon0                 # la taille (anneau 0, fixe) est le voisin du premier anneau
            b = rayons[min(k + 1, len(rayons) - 1)]
            rayons[k] = [0.25 * a[i] + 0.5 * rayons[k][i] + 0.25 * b[i] for i in range(N)]
    for _ in range(3):
        rayons = [[0.25 * r[(i - 1) % N] + 0.5 * r[i] + 0.25 * r[(i + 1) % N] for i in range(N)] for r in rayons]
    for k in range(ANNEAUX):
        z = zs[k]
        ligne = []
        for i in range(N):
            ligne.append(bm.verts.new((axe.x + rayons[k][i] * math.cos(theta[i]), axe.y + rayons[k][i] * math.sin(theta[i]), z)))
        anneaux.append(ligne)
    for k in range(ANNEAUX):
        a, b = anneaux[k], anneaux[k + 1]
        for i in range(N):
            j = (i + 1) % N
            try:
                bm.faces.new((a[i], b[i], b[j], a[j]))
            except ValueError:
                pass
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    # normales vers l'extérieur
    bm.normal_update()
    s = sum((f.normal.dot(f.calc_center_median() - Vector((axe.x, axe.y, f.calc_center_median().z)))) for f in bm.faces)
    if s < 0:
        bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
    bm.normal_update()

    me = bpy.data.meshes.new("Robe")
    bm.to_mesh(me)
    ob = bpy.data.objects.new("Robe", me)
    bpy.context.scene.collection.objects.link(ob)
    mat = bpy.data.materials.new("M_Robe")
    mat.diffuse_color = (0.07, 0.13, 0.28, 1.0)
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(70), island_margin=0.01)
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm, corps, ob, zt, axe, os_


def chaussures(corps):
    """Ballerines : coque lissée construite par sections le long de chaque pied (largeur et hauteur mesurées sur le corps + 4 mm), talon fermé, dessus du pied
    dégagé, bout rond, semelle plate de 6 mm."""
    bm0, dom = bm_monde(corps)
    bas = [v.co.copy() for v in bm0.verts if v.co.z < 0.10]
    bm = bmesh.new()
    M, K = 40, 22
    for cote in (1, -1):                                    # x > 0 : gauche du personnage
        vs = [p for p in bas if p.x * cote > 0 and p.x * cote < 0.30]
        ymin, ymax = min(p.y for p in vs), max(p.y for p in vs)
        L = ymax - ymin
        st = []
        for j in range(M + 1):
            f = j / M
            y = ymax - (L + 0.012) * f
            near = [p for p in vs if abs(p.y - y) < 0.009 + 0.004 * (1 if f < 0.1 else 0)]
            if not near:
                near = st[-1][5] if st else vs
            xl, xr = min(p.x for p in near), max(p.x for p in near)
            zt = max(p.z for p in near)
            st.append([f, y, (xl + xr) / 2, (xr - xl) / 2 + 0.005, min(zt, 0.075) + 0.005, near])
        for _ in range(6):
            for idx in (2, 3, 4):
                v = [s_[idx] for s_ in st]
                for j in range(1, M):
                    st[j][idx] = 0.25 * v[j - 1] + 0.5 * v[j] + 0.25 * v[j + 1]
        grille = []
        for j, (f, y, xc, w, h, _n) in enumerate(st):
            tw = 1.0
            if f > 0.78:
                u = min(1.0, (f - 0.78) / 0.22)
                tw = math.sqrt(max(0.0, 1 - u * u)) * 0.92 + 0.08 * (1 - u)
            if f < 0.07:
                u = (0.07 - f) / 0.07
                tw = min(tw, math.sqrt(max(0.0, 1 - u * u)) * 0.95 + 0.05)
            th = 1.0 if f < 0.85 else max(0.55, 1 - 0.7 * ((f - 0.85) / 0.15) ** 2)
            anneau = []
            for k in range(K + 1):
                a = math.pi * k / K
                anneau.append(bm.verts.new((xc + w * tw * math.cos(a), y, h * th * (math.sin(a) ** 0.7))))
            grille.append(anneau)
        for j in range(M):
            f = st[j][0]
            for k in range(K):
                ouvert = 0.13 <= f < 0.60 and 5 <= k < K - 5
                if not ouvert:
                    try:
                        bm.faces.new((grille[j][k], grille[j + 1][k], grille[j + 1][k + 1], grille[j][k + 1]))
                    except ValueError:
                        pass
            try:
                bm.faces.new((grille[j][0], grille[j][K], grille[j + 1][K], grille[j + 1][0]))   # dessous plat
            except ValueError:
                pass
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.normal_update()
    haut = [f for f in bm.faces if f.calc_center_median().z > 0.02]
    if sum(f.normal.z for f in haut) < 0:
        bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
    me = bpy.data.meshes.new("Chaussures")
    bm.to_mesh(me)
    ob = bpy.data.objects.new("Chaussures", me)
    bpy.context.scene.collection.objects.link(ob)
    mt = ob.modifiers.new("epaisseur", "SOLIDIFY")
    mt.thickness = 0.004
    mt.offset = 1.0
    mat = bpy.data.materials.new("M_Chaussures")
    mat.diffuse_color = (0.78, 0.66, 0.52, 1.0)
    me.materials.append(mat)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.modifier_apply(modifier="epaisseur")
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.normal_update()
    dessous = [f for f in bm.faces if f.normal.z < -0.7 and f.calc_center_median().z < 0.012]
    r = bmesh.ops.extrude_face_region(bm, geom=dessous)
    for v in [g for g in r["geom"] if isinstance(g, bmesh.types.BMVert)]:
        v.co.z -= 0.006
    bm.to_mesh(ob.data)
    for p in ob.data.polygons:
        p.use_smooth = True
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(70), island_margin=0.01)
    bpy.ops.object.mode_set(mode="OBJECT")
    ob.color = (0.95, 0.9, 0.8, 1)
    print("chaussures :", len(ob.data.vertices), "sommets")
    return ob


def vues(corps, robe, nom="robe"):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.resolution_x, sc.render.resolution_y = 700, 1000
    sc.display.shading.light = "STUDIO"
    sc.display.shading.color_type = "OBJECT"
    corps.color = (0.55, 0.38, 0.3, 1)
    robe.color = (0.07, 0.13, 0.28, 1)
    for o in bpy.data.objects:
        if o.name == "Chaussures":
            o.color = (0.95, 0.9, 0.8, 1)
    import mathutils
    cam = bpy.data.cameras.new("c")
    cam.type = "ORTHO"
    cam.ortho_scale = 1.85
    co = bpy.data.objects.new("c", cam)
    sc.collection.objects.link(co)
    sc.camera = co
    for suff, loc, rot in (("face", (0, -5, 0.85), (math.pi / 2, 0, 0)), ("cote", (5, 0, 0.85), (math.pi / 2, 0, math.pi / 2)), ("dos", (0, 5, 0.85), (math.pi / 2, 0, math.pi))):
        co.location, co.rotation_euler = loc, rot
        sc.render.filepath = str(SORTIE / f"{nom}_{suff}.png")
        bpy.ops.render.render(write_still=True)


def exporte(objet, fichier):
    bpy.ops.object.select_all(action="DESELECT")
    objet.select_set(True)
    bpy.context.view_layer.objects.active = objet
    bpy.ops.export_scene.fbx(filepath=str(fichier), use_selection=True, object_types={"MESH"}, add_leaf_bones=False, mesh_smooth_type="FACE", path_mode="COPY", embed_textures=False)
    print("export", fichier)


arm, corps, robe, zt, axe, os_ = construit()
exporte(robe, SORTIE / "robe.fbx")
ch = chaussures(corps)
exporte(ch, SORTIE / "chaussures.fbx")
for o in list(bpy.data.objects):
    if o.type == "MESH" and o is not robe and o is not corps and o is not ch:
        bpy.data.objects.remove(o)
vues(corps, robe)
