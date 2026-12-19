"""Ensemble deux pièces de Camille, ajusté sur son corps MetaHuman (chantier 6 ; voir `unreal/scripts/robe.py`).

Modèle : photo fournie par l'utilisateur (`references/camille/robe_modele.webp`, non copiée ailleurs, non utilisée comme texture) : bustier et boléro de dentelle
turquoise, longue jupe de mousseline évasée, sandales à brides. Seule la robe est reprise ; la forme est tirée du corps de Camille, rien n'est copié de la photo.

Entrée : `out/camille/corps.fbx` (corps entier de Camille, exporté de l'éditeur par `VC_ROBE=exporter`, SANS vêtement du Core Data).
Sorties (dans `out/camille/`) :
  `dentelle.fbx`  bustier (decolleté en cœur, fines bretelles, s'arrête à la taille) + boléro ouvert devant (manches 3/4 évasées, s'arrête sous la taille) ; deux matériaux ;
  `jupe.fbx`      jupe de mousseline (matériau 0) évasée jusqu'aux chevilles + doublure plus courte (matériau 1) ;
  `sandales.fbx`  sandales à brides fines ;
  `robe_infos.json` (hauteur de taille), `robe_*.png` (vues de contrôle).

    "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup -P blender/robe_camille.py -- [--corps f.fbx] [--sortie dossier]

Méthode : le haut est découpé DANS le maillage du corps puis décalé le long des normales (il épouse donc le corps) ; la jupe part de la boucle de taille et descend par anneaux,
chaque anneau étant au moins aussi large que le corps à cette hauteur plus un jeu. Rien n'est tiré au hasard. Mètres, z vers le haut ; devant = -y.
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



# ---- réglages (mètres)
HAUT_BUSTIER = 0.215          # du tour de taille au haut du bustier (milieu des bonnets)
LONGUEUR_BOLERO = 0.065       # le boléro descend jusque sous la taille
MANCHE_BOLERO = 0.55          # fraction du coude au poignet couverte (manches 3/4)
AISANCE_BUSTIER = 0.007
AISANCE_BOLERO = 0.016
HAUTEUR_OURLET = 0.16         # ourlet de la jupe : au-dessus des chevilles
EVASEMENT = 0.34              # tangente de l'évasement de la jupe en A
EVASEMENT_DOUBLURE = 0.24
HAUT_DOUBLURE = 0.42          # hauteur de l'ourlet de la doublure (mi-mollet)
JEU_HANCHES = 0.040
ANNEAUX = 38
DOUBLURE = False             # doublure courte sous la mousseline (désactivée : voile opaque, une seule couche ; la doublure traversait le voile à la course)
PLIS = 0.016
NB_PLIS = 26
MOTS_BRAS = ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky", "wrist")
MOTS_BRAS_ETENDU = MOTS_BRAS + ("clavicle",)


def nom_groupe(v, dom):
    return bytes(v[dom]).decode(errors="ignore")


def est_bras(v, dom, mots=MOTS_BRAS):
    n = nom_groupe(v, dom)
    return any(m in n for m in mots) and (n.endswith("_l") or n.endswith("_r") or "_l_" in n or "_r_" in n or n.endswith("l") or n.endswith("r"))


def plus_grande_piece(bm):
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
    return len(pieces) - 1


def decale_normales(bm, f):
    bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * f(v)


def mesure(pts):
    meilleur = None
    for k in range(0, 23):
        z = 0.98 + 0.01 * k
        t = tranche(pts, z, 0.006)
        if len(t) < 8:
            continue
        tour = (max(p.x for p in t) - min(p.x for p in t)) + (max(p.y for p in t) - min(p.y for p in t))
        if meilleur is None or tour < meilleur[0]:
            meilleur = (tour, z)
    return meilleur[1] if meilleur else 1.05


def haut_dentelle(corps, os_, zt, zmax, cy):
    """Bustier + boléro dans un seul maillage : matériau 0 = bustier, 1 = boléro."""
    resultats = []
    for genre in ("bustier", "bolero"):
        bm, dom = bm_monde(corps)
        sup = set()
        if genre == "bustier":
            bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), plane_co=(0, 0, zt), plane_no=(0, 0, 1), clear_inner=True, clear_outer=False)
            for v in bm.verts:
                x, z = abs(v.co.x), v.co.z
                avant = v.co.y < cy
                if est_bras(v, dom, MOTS_BRAS):
                    sup.add(v)
                    continue
                if z > zmax - 0.012:
                    sup.add(v)
                    continue
                # bord haut : lobes en coeur devant, droit derrière, remontée vers les bretelles, creux sous le bras
                bord = zt + HAUT_BUSTIER
                if avant:
                    bord -= 0.040 * max(0.0, 1.0 - x / 0.075) ** 1.4            # creux du coeur entre les bonnets
                    bord += 0.012 * math.sin(min(1.0, x / 0.09) * math.pi)      # sommet arrondi des lobes
                else:
                    bord -= 0.04
                if x > 0.095:
                    bord -= (x - 0.095) * 2.4                                 # côté : le bord redescend sous l'aisselle
                strap = 0.062 < x < 0.080 and z < zmax - 0.012
                if z > bord and not strap:
                    sup.add(v)
        else:
            zb = zt - LONGUEUR_BOLERO
            for v in bm.verts:
                x, z = abs(v.co.x), v.co.z
                arm = est_bras(v, dom, MOTS_BRAS_ETENDU)
                if not arm and z < zb:
                    sup.add(v)
                    continue
                if z > zmax - 0.012 - (0.045 * max(0.0, 1.0 - x / 0.07) if v.co.y < cy else 0.0):
                    sup.add(v)                                                # encolure : un peu plus basse devant
                    continue
                t = min(1.0, max(0.0, (zmax - z) / (zmax - zb)))
                ouverture = 0.062 + 0.030 * t + 0.050 * math.sin(math.pi * t)  # le devant reste ouvert
                if v.co.y < cy - 0.01 and x < ouverture and not arm:
                    sup.add(v)
            for cote in ("l", "r"):                                           # manches 3/4 : coupées entre le coude et le poignet
                el = os_[f"lowerarm_{cote}"][0]
                po = os_[f"hand_{cote}"][0]
                axe_b = po - el
                p0 = el + axe_b * MANCHE_BOLERO
                n = axe_b.normalized()
                for v in bm.verts:
                    if est_bras(v, dom, MOTS_BRAS + ("twist",)) and nom_groupe(v, dom).endswith(cote) and (v.co - p0).dot(n) > 0:
                        sup.add(v)
        bmesh.ops.delete(bm, geom=list(sup), context="VERTS")
        bm.verts.ensure_lookup_table()
        print(genre, ": pièces écartées", plus_grande_piece(bm), "sommets", len(bm.verts))
        if genre == "bustier":
            decale_normales(bm, lambda v: AISANCE_BUSTIER + 0.004 * max(0.0, 1.0 - abs(v.co.z - (zt + 0.17)) / 0.12))
        else:
            els = {c: os_[f"lowerarm_{c}"][0] for c in ("l", "r")}
            pos = {c: os_[f"hand_{c}"][0] for c in ("l", "r")}

            def est_bras_pos(v, c):
                return abs(v.co.x) > 0.17 and v.co.z > zt - 0.35 and (v.co - os_[f"upperarm_{c}"][0]).length < 0.55 and v.co.x * (1 if c == "l" else -1) > 0.17

            def f(v, els=els, pos=pos):
                a = AISANCE_BOLERO + 0.035 * max(0.0, (zt - v.co.z) / LONGUEUR_BOLERO) ** 1.3 * (0.0 if any(est_bras_pos(v, c) for c in ("l", "r")) else 1.0)
                for c in ("l", "r"):                                          # évasement du bas de la manche
                    ax = pos[c] - els[c]
                    u = (v.co - els[c]).dot(ax.normalized()) / ax.length
                    if u > 0 and (v.co - els[c]).length < 0.35:
                        a += 0.014 * min(1.0, u / MANCHE_BOLERO) ** 2.2
                return a
            decale_normales(bm, f)
        resultats.append(bm)
    # fusion : le boléro devient la 2e « pièce » (matériau 1)
    bm = resultats[0]
    for f_ in bm.faces:
        f_.material_index = 0
    dec = len(bm.verts)
    b2 = resultats[1]
    correspondance = {}
    for v in b2.verts:
        correspondance[v] = bm.verts.new(v.co)
    for f_ in b2.faces:
        try:
            nf = bm.faces.new([correspondance[v] for v in f_.verts])
            nf.material_index = 1
        except ValueError:
            pass
    bm.normal_update()
    return bm


def uv_cylindriques(bm, axe, os_):
    """UV en mètres (motif de dentelle de densité uniforme) : cylindre vertical autour du tronc, cylindre le long de chaque bras pour les manches."""
    uv = bm.loops.layers.uv.verify()
    for f_ in bm.faces:
        c = f_.calc_center_median()
        bras = None
        for cote in ("l", "r"):
            sh = os_[f"upperarm_{cote}"][0]
            po = os_[f"hand_{cote}"][0]
            ax = (po - sh)
            u = (c - sh).dot(ax.normalized())
            d = ((c - sh) - ax.normalized() * u).length
            if 0.0 < u < ax.length and d < 0.09 and abs(c.x) > 0.14:
                bras = (sh, ax.normalized())
        angles, vs = [], []
        for lp in f_.loops:
            p = lp.vert.co
            if bras:
                sh, n = bras
                w = p - sh
                a = Vector((1, 0, 0)) if abs(n.x) < 0.9 else Vector((0, 1, 0))
                e1 = (a - n * a.dot(n)).normalized()
                e2 = n.cross(e1)
                ang = math.atan2(w.dot(e2), w.dot(e1))
                vs.append((ang, w.dot(n)))
            else:
                ang = math.atan2(p.y - axe.y, p.x - axe.x)
                vs.append((ang, p.z))
            angles.append(vs[-1][0])
        if max(angles) - min(angles) > math.pi:
            vs = [((a + 2 * math.pi) if a < 0 else a, h) for a, h in vs]
        R = 0.05 if bras else 0.15
        for lp, (a, h) in zip(f_.loops, vs):
            lp[uv].uv = (a * R, h)


def jupe(corps, os_, zt, zmax, axe, pts, pts_sil):
    """Jupe de mousseline (matériau 0) et doublure plus courte (matériau 1), toutes deux accrochées à la boucle de taille."""
    bm, dom = bm_monde(corps)
    sup = [v for v in bm.verts if est_bras(v, dom, MOTS_BRAS_ETENDU)]
    bmesh.ops.delete(bm, geom=sup, context="VERTS")
    bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), plane_co=(0, 0, zt), plane_no=(0, 0, 1), clear_inner=True, clear_outer=False)
    bm.verts.ensure_lookup_table()
    plus_grande_piece(bm)
    boucle = [v for v in bm.verts if any(e.is_boundary for e in v.link_edges) and v.co.z < zt + 0.03]
    boucle.sort(key=lambda v: math.atan2(v.co.y - axe.y, v.co.x - axe.x))
    N = len(boucle)
    theta = [math.atan2(v.co.y - axe.y, v.co.x - axe.x) for v in boucle]
    rayon0 = [math.hypot(v.co.x - axe.x, v.co.y - axe.y) for v in boucle]
    print("boucle de taille :", N, "sommets")

    def silhouette(z, th, demi=math.radians(7)):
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

    def coque(z_ourlet, evase, jeu, plis, matiere):
        L = zt - z_ourlet
        rings, zs = [], []
        for k in range(1, ANNEAUX + 1):
            s = k / ANNEAUX
            z = zt - L * s
            zs.append(z)
            ligne = []
            for i in range(N):
                r_ev = rayon0[i] + evase * (zt - z) ** 0.85
                r_c = silhouette(z, theta[i]) + jeu * (1.0 if z > 0.55 else 1.3)
                # plis creux de devant à la taille (deux plis profonds qui s'ouvrent vers le bas), puis plis doux
                devant = abs((theta[i] + math.pi / 2 + math.pi) % (2 * math.pi) - math.pi)
                creux = 0.0
                if plis:
                    creux = 0.022 * math.exp(-((devant - 0.16) / 0.07) ** 2) * (1 - s) ** 1.2
                ligne.append(max(r_ev, r_c) * (1 + plis * s * math.sin(NB_PLIS * theta[i] + 3 * s)) - creux)
            rings.append(ligne)
        for _ in range(12):
            for k in range(len(rings)):
                a = rings[k - 1] if k > 0 else rayon0
                b = rings[min(k + 1, len(rings) - 1)]
                rings[k] = [0.25 * a[i] + 0.5 * rings[k][i] + 0.25 * b[i] for i in range(N)]
        for _ in range(3):
            rings = [[0.25 * r[(i - 1) % N] + 0.5 * r[i] + 0.25 * r[(i + 1) % N] for i in range(N)] for r in rings]
        verts = [boucle]
        for k in range(ANNEAUX):
            verts.append([bm.verts.new((axe.x + rings[k][i] * math.cos(theta[i]), axe.y + rings[k][i] * math.sin(theta[i]), zs[k])) for i in range(N)])
        fs = []
        for k in range(ANNEAUX):
            a, b = verts[k], verts[k + 1]
            for i in range(N):
                j = (i + 1) % N
                try:
                    f_ = bm.faces.new((a[i], b[i], b[j], a[j]))
                    f_.material_index = matiere
                    fs.append(f_)
                except ValueError:
                    pass
        return fs

    # le haut du corps ne fait pas partie de la jupe : on le supprime après avoir construit les coques
    f1 = coque(HAUTEUR_OURLET, EVASEMENT, JEU_HANCHES, PLIS, 0)
    f2 = coque(HAUT_DOUBLURE, EVASEMENT_DOUBLURE, 0.012, 0.0, 1) if DOUBLURE else []
    gardees = set(f1 + f2)
    bmesh.ops.delete(bm, geom=[f_ for f_ in bm.faces if f_ not in gardees], context="FACES_ONLY")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.normal_update()
    s_ = sum((f_.normal.dot(f_.calc_center_median() - Vector((axe.x, axe.y, f_.calc_center_median().z)))) for f_ in bm.faces)
    if s_ < 0:
        bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
    bm.normal_update()
    return bm


def objet(nom, bm, mats):
    me = bpy.data.meshes.new(nom)
    bm.to_mesh(me)
    ob = bpy.data.objects.new(nom, me)
    bpy.context.scene.collection.objects.link(ob)
    for n, c in mats:
        m = bpy.data.materials.new(n)
        m.diffuse_color = c
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = True
    return ob


def sandales(corps, cotes=(1, -1), nom="Sandales"):
    """Sandales : semelle fine suivant l'empreinte du pied (mesurée sur le corps) et trois brides fines (orteils, cou-de-pied, talon). Orteils et ongles restent visibles."""
    bm0, dom = bm_monde(corps)
    bas = [v.co.copy() for v in bm0.verts if v.co.z < 0.10]
    bm = bmesh.new()
    M, K = 40, 16
    for cote in cotes:
        vs = [p for p in bas if p.x * cote > 0 and p.x * cote < 0.30]
        ymin, ymax = min(p.y for p in vs), max(p.y for p in vs)
        L = ymax - ymin
        st = []
        for j in range(M + 1):
            f = j / M
            y = ymax - (L + 0.012) * f
            near = [p for p in vs if abs(p.y - y) < 0.009]
            if not near:
                near = st[-1][5] if st else vs
            xl, xr = min(p.x for p in near), max(p.x for p in near)
            zt_ = max(p.z for p in near)
            st.append([f, y, (xl + xr) / 2, (xr - xl) / 2 + 0.006, min(zt_, 0.085) + 0.004, near])
        for _ in range(6):
            for idx in (2, 3, 4):
                v = [s_[idx] for s_ in st]
                for j in range(1, M):
                    st[j][idx] = 0.25 * v[j - 1] + 0.5 * v[j] + 0.25 * v[j + 1]
        # semelle : surface plane suivant l'empreinte (contour arrondi aux deux bouts)
        gauche, droite = [], []
        for j, (f, y, xc, w, h, _n) in enumerate(st):
            tw = 1.0
            if f > 0.80:
                u = min(1.0, (f - 0.80) / 0.20)
                tw = math.sqrt(max(0.0, 1 - u * u)) * 0.94 + 0.06 * (1 - u)
            if f < 0.06:
                u = (0.06 - f) / 0.06
                tw = min(tw, math.sqrt(max(0.0, 1 - u * u)) * 0.95 + 0.05)
            gauche.append(bm.verts.new((xc - w * tw, y, 0.0)))
            droite.append(bm.verts.new((xc + w * tw, y, 0.0)))
        for j in range(M):
            try:
                bm.faces.new((gauche[j], droite[j], droite[j + 1], gauche[j + 1]))
            except ValueError:
                pass
        # brides : rubans en arceau au-dessus du pied entre deux sections
        def bride(f0, f1, rehaut, largeur):
            js = [j for j in range(M + 1) if f0 <= st[j][0] <= f1]
            if len(js) < 2:
                return
            arcs = []
            for j in js:
                f, y, xc, w, h, _n = st[j]
                arc = []
                for k in range(K + 1):
                    a = math.pi * k / K
                    arc.append(bm.verts.new((xc + (w * 0.97 + 0.002) * math.cos(a), y, 0.001 + (h * rehaut) * (math.sin(a) ** 0.7))))
                arcs.append(arc)
            for a, b in zip(arcs[:-1], arcs[1:]):
                for k in range(K):
                    try:
                        bm.faces.new((a[k], b[k], b[k + 1], a[k + 1]))
                    except ValueError:
                        pass
        bride(0.70, 0.745, 1.02, 0.01)       # bride des orteils
        bride(0.50, 0.54, 1.04, 0.01)        # bride du cou-de-pied
        bride(0.045, 0.085, 1.45, 0.012)     # bride du talon, remontant derrière la cheville
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    me = bpy.data.meshes.new(nom)
    bm.to_mesh(me)
    ob = bpy.data.objects.new(nom, me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    mt = ob.modifiers.new("epaisseur", "SOLIDIFY")
    mt.thickness = 0.0035
    mt.offset = 0.0
    bpy.ops.object.modifier_apply(modifier="epaisseur")
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.normal_update()
    dessous = [f for f in bm.faces if f.normal.z < -0.7 and f.calc_center_median().z < 0.004]
    r = bmesh.ops.extrude_face_region(bm, geom=dessous)
    for v in [g for g in r["geom"] if isinstance(g, bmesh.types.BMVert)]:
        v.co.z -= 0.005
    bm.to_mesh(ob.data)
    me = ob.data
    m = bpy.data.materials.new("M_Sandales")
    m.diffuse_color = (0.86, 0.74, 0.60, 1.0)
    me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = True
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(70), island_margin=0.01)
    bpy.ops.object.mode_set(mode="OBJECT")
    print("sandales :", len(ob.data.vertices), "sommets")
    return ob


def vues(corps, objets, nom="robe"):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.resolution_x, sc.render.resolution_y = 700, 1000
    sc.display.shading.light = "STUDIO"
    sc.display.shading.color_type = "MATERIAL"
    corps.color = (0.55, 0.38, 0.3, 1)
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


arm, corps, os_ = charge()
bmc, domc = bm_monde(corps)
pts = [v.co.copy() for v in bmc.verts]
pts_sil = [v.co.copy() for v in bmc.verts if not est_bras(v, domc, MOTS_BRAS_ETENDU)]
zt = mesure(pts)
zmax = max(p.z for p in pts)
axe = centre(pts, zt)
cy = centre(pts, zmax - 0.06).y
print("corps : z", round(min(p.z for p in pts), 3), "à", round(zmax, 3), "; taille z =", round(zt, 3))

bmh = haut_dentelle(corps, os_, zt, zmax, cy)
uv_cylindriques(bmh, axe, os_)
dentelle = objet("Dentelle", bmh, (("M_DentelleCorsage", (0.9, 0.5, 0.1, 1)), ("M_DentelleBolero", (0.9, 0.3, 0.6, 1))))
bmj = jupe(corps, os_, zt, zmax, axe, pts, pts_sil)
jp = objet("Jupe", bmj, (("M_Mousseline", (0.3, 0.72, 0.82, 1)), ("M_Doublure", (0.2, 0.55, 0.68, 1))) if DOUBLURE else (("M_Mousseline", (0.3, 0.72, 0.82, 1)),))
sand_g = sandales(corps, (1,), "SandaleG")
sand_d = sandales(corps, (-1,), "SandaleD")
exporte(dentelle, SORTIE / "dentelle.fbx")
exporte(jp, SORTIE / "jupe.fbx")
exporte(sand_g, SORTIE / "sandale_g.fbx")
exporte(sand_d, SORTIE / "sandale_d.fbx")
import json
(SORTIE / "robe_infos.json").write_text(json.dumps({"taille_z_cm": round(zt * 100, 2)}), encoding="utf-8")
for o in list(bpy.data.objects):
    if o.type == "MESH" and o not in (dentelle, jp, sand_g, sand_d, corps):
        bpy.data.objects.remove(o)
vues(corps, (dentelle, jp, sand_g, sand_d))
