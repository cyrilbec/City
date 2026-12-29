"""Assemble un personnage à partir des éléments finis (element.py) et du référentiel.

    blender -b --factory-startup --python-exit-code 1 -P tools/perso/assemble.py -- <personnage> [--passe N]

Chaque pièce arrive centrée, à sa cote. Elle est posée d'après le référentiel, puis ajustée sur les pièces déjà posées
(mains aux manchettes, chapeau sur le crâne, ceinture au tour du manteau, portage contre le dos). Les ajustements se font
par « rôle » (manteau, tete, bottes…) : une fiche peut donner un rôle à une pièce d'un autre nom.
Écrit dans <dossier>/assemblage : <Nom>.blend, <Nom>_complet.glb (et sans texture), <Nom>_corps.glb, montage.json, vues."""
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import commun as C  # noqa: E402
import matieres as Mt  # noqa: E402

V3 = Vector
OUT = REF = A = VISAGE = None                           # fixés par main() d'après la fiche

POSES = {}          # id : [objets] posés
ETAT = {}           # id : ce qui a été fait, pour montage.json


def bb(objets):
    if isinstance(objets, str):
        objets = POSES[objets]
    bpy.context.view_layer.update()                        # sinon la boîte date d'avant le dernier déplacement
    lo, hi = C.boite(objets)
    return lo, hi, (lo + hi) / 2, hi - lo


def transforme(o, m):
    o.data.transform(m)
    if m.determinant() < 0:
        o.data.flip_normals()
    o.data.update()
    o.data.update_tag()


def deplace(o, d):
    transforme(o, Matrix.Translation(V3(d)))


def echelle(o, sx, sy, sz, centre=None):
    c = V3(centre) if centre is not None else bb([o])[2]
    transforme(o, Matrix.Translation(c) @ Matrix.Diagonal((sx, sy, sz, 1)) @ Matrix.Translation(-c))


def tourne(o, deg, axe, centre=None):
    c = V3(centre) if centre is not None else bb([o])[2]
    transforme(o, Matrix.Translation(c) @ Matrix.Rotation(math.radians(deg), 4, axe) @ Matrix.Translation(-c))


def cale(o, x=None, y=None, z=None, ax="c", ay="c", az="c"):
    """Place la boîte : a* = « min », « c » ou « max » de la boîte mis à la valeur donnée."""
    lo, hi, c, _ = bb([o])
    d = V3((0, 0, 0))
    for i, (v, a) in enumerate(((x, ax), (y, ay), (z, az))):
        if v is not None:
            d[i] = v - {"min": lo, "max": hi, "c": c}[a][i]
    deplace(o, d)


def copie(o, nom):
    n = o.copy()
    n.data = o.data.copy()
    n.name = nom
    bpy.context.scene.collection.objects.link(n)
    return n


def miroir(o, nom):
    n = copie(o, nom)
    transforme(n, Matrix.Diagonal((-1, 1, 1, 1)))
    return n


def pts(objets):
    return np.concatenate([C.sommets(o) for o in (POSES[objets] if isinstance(objets, str) else objets)])


def bvh(objets):
    """BVH d'un ensemble d'objets (pour chercher la surface)."""
    V, F, n = [], [], 0
    for o in (POSES[objets] if isinstance(objets, str) else objets):
        v = C.sommets(o)
        V.extend(map(tuple, v))
        F.extend([[i + n for i in p.vertices] for p in o.data.polygons])
        n += len(v)
    return BVHTree.FromPolygons(V, F)


def surface_avant(arbre, x, z, defaut=0.0):
    h = arbre.ray_cast(V3((x, -2, z)), V3((0, 1, 0)))
    return h[0].y if h[0] else defaut


def surface_arriere(arbre, x, z, defaut=0.0):
    h = arbre.ray_cast(V3((x, 2, z)), V3((0, -1, 0)))
    return h[0].y if h[0] else defaut


def point_visage(nom):
    u, v = VISAGE[nom]
    lo, hi, _, d = bb("tete")
    x, z = lo.x + u * d.x, hi.z - v * d.z
    return V3((x, surface_avant(TETE_BVH, x, z, lo.y), z))


def niveler(o):
    """Remet à l'horizontale un anneau ou un bord (ceinture, chapeau) : son plan principal devient z."""
    v = C.sommets(o)
    v = v - v.mean(0)
    _, vec = np.linalg.eigh(np.cov(v[::7].T))
    n = V3(vec[:, 0])
    if n.z < 0:
        n = -n
    if n.angle(V3((0, 0, 1))) < math.radians(35):
        c = bb([o])[2]
        transforme(o, Matrix.Translation(c) @ n.rotation_difference(V3((0, 0, 1))).to_matrix().to_4x4() @ Matrix.Translation(-c))


def aligne_membre(o, haut, bas):
    """Aligne le grand axe d'un bras sur le segment voulu et le pose entre ses deux extrémités."""
    v = C.sommets(o)
    z0, z1 = np.quantile(v[:, 2], (.06, .94))
    a, b = v[v[:, 2] >= z1].mean(0), v[v[:, 2] <= z0].mean(0)
    cur, voulu = V3(a - b), haut - bas
    c = V3((a + b) / 2)
    transforme(o, Matrix.Translation((haut + bas) / 2) @ cur.rotation_difference(voulu).to_matrix().to_4x4() @ Matrix.Translation(-c))


def manchette(cote):
    """Centre de l'ouverture du bas de la manche (cote = +1 gauche, -1 droite)."""
    v = pts("manteau")
    lo, hi, c, d = bb("manteau")
    bras = v[(v[:, 0] - c.x) * cote > d.x * .36]
    z0 = bras[:, 2].min()
    bout = bras[bras[:, 2] < z0 + .035]
    return V3((float(bout[:, 0].mean()), float(bout[:, 1].mean()), float(z0)))


def pose_piece(pid, o, el):
    """Pose de départ : centre et pose du référentiel. Renvoie la liste des objets."""
    m = el["montage"]
    c = V3(m["centre_m"])
    if m["pose"] == "miroir":                              # la pièce de référence est la droite (-x)
        o.name = f"{pid}_d"
        cale(o, -abs(c.x), c.y, c.z)
        g = miroir(o, f"{pid}_g")
        cale(g, abs(c.x), c.y, c.z)
        return [o, g]
    cale(o, c.x, c.y, c.z)
    if m["pose"] == "paire":
        n = miroir(o, f"{pid}_2")
        cale(n, -c.x if abs(c.x) > .2 else c.x - .28, c.y, c.z)
        return [o, n]
    return [o]


def ajuste():
    """Ajustements entre pièces, dans l'ordre : corps habillé, tête, accessoires, portage."""
    global TETE_BVH
    P = POSES
    a = ETAT.setdefault
    if "bottes" in P:
        for o in P["bottes"]:
            cale(o, z=0, az="min")
    if "manteau" in P:
        # manches à la carrure de la planche (pose A) sans épaissir le corps
        o = P["manteau"][0]
        _, _, c, d = bb("manteau")
        sx = max(.92, min(1.12, C.CFG.get("carrure_manteau_m", d.x) / d.x))
        echelle(o, sx, 1, 1)
        a("manteau", {})["etire"] = [round(sx, 3), 1, 1]
        for pid, cote in (("main_droite", -1), ("main_gauche", 1)):
            if pid in P:
                m = manchette(cote)
                cale(P[pid][0], m.x, m.y, m.z + .045, az="max")
    if "pantalon" in P and "bottes" in P:                  # le bas du pantalon entre dans les tiges
        haut_botte = bb("bottes")[1].z
        lo, hi, c, d = bb("pantalon")
        taille = A["taille"].z + .035
        sz = (taille - (haut_botte - .035)) / d.z
        echelle(P["pantalon"][0], 1, 1, sz)
        cale(P["pantalon"][0], z=taille, az="max")
        ecart = bb("bottes")[3].x
        a("pantalon", {})["etire"] = [1, 1, round(sz, 3)]
        # les bottes se placent sous les jambes du pantalon
        v = pts("pantalon")
        bas = v[v[:, 2] < bb("pantalon")[0].z + .05]
        for o in P["bottes"]:
            cote = 1 if bb([o])[2].x > 0 else -1
            j = bas[bas[:, 0] * cote > 0]
            if len(j):
                cale(o, x=float(j[:, 0].mean()), y=float(j[:, 1].mean()) - .045)
    if "tete" in P:
        TETE_BVH = bvh("tete")
        lo, hi, c, d = bb("tete")
        for pid, cle, dy in (("globe", "oeil", .014), ("sourcils", "sourcil", .002), ("cils", "oeil", -.001)):
            if pid in P:
                for o, s in zip(P[pid], ("_d", "_g")):
                    p = point_visage(cle + s)
                    if pid == "cils":
                        p.z += .006
                    if pid == "sourcils":
                        cale(o, p.x, p.y + dy, p.z)
                    else:
                        cale(o, p.x, p.y + dy, p.z, ay="min" if pid == "globe" else "c")
        if "barbe" in P:
            o = P["barbe"][0]
            menton, bouche = point_visage("menton"), point_visage("bouche")
            _, _, cb, db = bb("barbe")
            k = (d.x * .80) / db.x                          # la barbe suit la mâchoire, sous les oreilles
            echelle(o, k, k, k)
            cale(o, x=0, y=min(bouche.y, menton.y) - .028, z=menton.z - .030, ay="min", az="min")
        if "cheveux" in P:
            o = P["cheveux"][0]
            _, _, _, dh = bb("cheveux")
            k = (d.x * 1.13) / dh.x
            echelle(o, k, k, k)
            arriere = hi.y
            cale(o, x=0, y=arriere + .022, z=hi.z + .006, ay="max", az="max")
    if "chapeau" in P and "tete" in P:
        o = P["chapeau"][0]
        niveler(o)
        lo, hi, c, d = bb("tete")
        cale(o, x=0, y=c.y + .012, z=hi.z - .082, az="min")
        tourne(o, -4, "X")
        if "cheveux" in P:                                  # cheveux aplatis sous la calotte
            me = P["cheveux"][0].data
            v = C.sommets(P["cheveux"][0])
            zb = bb("chapeau")[0].z + .024
            dessus = v[:, 2] > zb
            f = np.where(dessus, .84, 1.0)
            v[:, 0] *= f
            v[:, 1] = c.y + (v[:, 1] - c.y) * f
            v[:, 2] = np.where(dessus, zb + (v[:, 2] - zb) * .36, v[:, 2])
            me.vertices.foreach_set("co", v.astype(np.float32).ravel())
            me.update()
    if "casquette_rat_musque" in P and "tete" in P:
        _, hi, c, _ = bb("tete")
        cale(P["casquette_rat_musque"][0], 0, c.y + .008, hi.z + .035, az="max")
    if "foulard" in P and "tete" in P:
        o = P["foulard"][0]
        menton = point_visage("menton")
        lo, hi, c, _ = bb("tete")
        cale(o, x=0, y=c.y + .03, z=menton.z - .012, ay="max" if False else "c", az="max")
        if "manteau" in P:                                   # le nœud reste devant le manteau
            m = bvh("manteau")
            z = menton.z - .17
            devant = surface_avant(m, 0.0, z, bb([o])[0].y)
            if bb([o])[0].y > devant - .012:
                deplace(o, (0, devant - .012 - bb([o])[0].y, 0))
    if "manteau" in P:
        arbre = bvh("manteau")
        v = pts("manteau")
        _, _, cm, dm = bb("manteau")
        if "ceinture" in P:
            o = P["ceinture"][0]
            niveler(o)
            z = A["taille"].z
            t = v[(np.abs(v[:, 2] - z) < .025) & (np.abs(v[:, 0]) < dm.x * .24)]
            if len(t):
                lx, ly = t[:, 0].max() - t[:, 0].min(), t[:, 1].max() - t[:, 1].min()
                _, _, _, dc = bb("ceinture")
                echelle(o, (lx + .018) / dc.x, (ly + .018) / dc.y, min(1.0, .06 / dc.z))
                cale(o, float((t[:, 0].max() + t[:, 0].min()) / 2), float((t[:, 1].max() + t[:, 1].min()) / 2), z)
        for pid in ("moufles", "hachette", "etui_couteau", "cordon", "boite_allumettes"):
            for o in P.get(pid, []):
                _, _, c, d = bb([o])
                devant = min(surface_avant(arbre, c.x + dx, c.z + dz, 1.0) for dx in (-.02, 0, .02) for dz in (-.08, 0, .08))
                if devant < .9:
                    marge = .016 if pid != "cordon" else .006
                    cale(o, y=devant - marge, ay="max" if pid != "moufles" else "c")
    # portage : la claie contre le dos, le ballot contre la claie, le reste sur le ballot
    if "claie" in P:
        o = P["claie"][0]
        fond = .17
        if "manteau" in P:
            arbre = bvh("manteau")
            fond = max(surface_arriere(arbre, x, z, 0) for x in (-.08, 0, .08) for z in (1.15, 1.3, 1.45))
        v = C.sommets(o)                                   # les montants au dos, les sangles autour du corps
        deplace(o, (0, fond + .07 - float(np.median(v[:, 1])), 0))
    dos = bb("claie")[1].y if "claie" in P else .30
    if "ballot" in P:
        cale(P["ballot"][0], 0, dos - .07, ay="min")
    if "ballot" in P:
        lo, hi, c, d = bb("ballot")
        if "toile_ciree" in P:
            cale(P["toile_ciree"][0], 0, c.y, hi.z - .015, az="min")
        for o, s in zip(P.get("raquette", []), (1, -1)):
            tourne(o, 90 * s, "Z")
            cale(o, x=s * (d.x / 2 - .012), y=c.y + .01, z=c.z - .17, ax="min" if s > 0 else "max")
        for o, x in zip(P.get("etiquette", []), (.13, -.09)):
            cale(o, x=x, y=hi.y - .008, ay="min")
        if "peau" in P:
            cale(P["peau"][0], 0, c.y, c.z)
        if "livre_peaux" in P:
            cale(P["livre_peaux"][0], 0, dos - .07, lo.z, ay="min", az="min")
    if "collier_front" in P and "claie" in P:
        cale(P["collier_front"][0], 0, bb("claie")[1].y - .04, bb("claie")[1].z + .02, az="max")
    if "carabine_scene" in P:
        o = P["carabine_scene"][0]
        tourne(o, -9, "Y")
        fond = bb("claie")[0].y if "claie" in P else .2
        cale(o, x=next(e for e in REF["elements"].values() if e["role"] == "carabine_scene")["montage"]["centre_m"][0], y=fond + .03)


def collection(nom):
    c = bpy.data.collections.get(nom)
    if not c:
        c = bpy.data.collections.new(nom)
        bpy.context.scene.collection.children.link(c)
    return c


def main():
    global OUT, REF, A, VISAGE
    qui, _, opt = C.arguments()
    C.charge(qui)
    passe, nom_perso = opt["passe"], C.CFG["nom"]
    OUT = C.BASE / "assemblage"
    REF = json.loads((C.BASE / "referentiel.json").read_text(encoding="utf-8"))
    A = {k: V3(v) for k, v in REF["ancres"].items()}
    VISAGE = C.CFG["visage"]
    C.vide()
    OUT.mkdir(exist_ok=True)
    manquants = []
    for did, el in REF["elements"].items():
        f = C.BASE / el["sorties"]["avec_texture"]
        if not f.exists():
            manquants.append(did)
            continue
        o = C.importe(f)
        pid = el["role"]
        o.name = pid
        POSES[pid] = pose_piece(pid, o, el)
    ajuste()
    bpy.context.view_layer.update()
    montage = {}
    for pid, objets in POSES.items():
        el = next(e for e in REF["elements"].values() if e["role"] == pid)
        conf = el["montage"]["configuration"]
        for o in objets:
            col = collection(conf)
            for c in list(o.users_collection):
                c.objects.unlink(o)
            col.objects.link(o)
        montage[pid] = dict(ETAT.get(pid, {}), configuration=conf, objets=[
            dict(nom=o.name, centre_m=[round(float(x), 4) for x in bb([o])[2]], dimensions_m=[round(float(x), 4) for x in bb([o])[3]])
            for o in objets])
    (OUT / "montage.json").write_text(json.dumps({"manquants": manquants, "pieces": montage}, ensure_ascii=False, indent=1), encoding="utf-8")

    def de(*confs):
        return [o for pid, objets in POSES.items() for o in objets
                if next(e for e in REF["elements"].values() if e["role"] == pid)["montage"]["configuration"] in confs]

    visibles = de("principale")
    anat = [o for pid in ("torse", "bras", "jambes", "pied", "tete", "main_droite", "main_gauche") for o in POSES.get(pid, [])]
    for pid, haut, bas in (("bras", "epaule", "poignet"),):
        for o, s in zip(POSES.get(pid, []), (-1, 1)):
            h, b = A[haut + "_g"], A[bas + "_g"]
            aligne_membre(o, V3((h.x * s, h.y, h.z)), V3((b.x * s, b.y, b.z)))
    C.exporte(None, OUT / f"{nom_perso}_complet.glb", objets=visibles)
    C.exporte(None, OUT / f"{nom_perso}_complet_sans_texture.glb", Mt.argile(), objets=visibles)
    if anat:
        C.exporte(None, OUT / f"{nom_perso}_corps.glb", objets=anat)
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.hide_render = o not in visibles
    C.rend(visibles, OUT / "_r0.png", 0, 3, (700, 1100))
    C.rend(visibles, OUT / "_r1.png", 35, 8, (700, 1100))
    C.rend(visibles, OUT / "_r2.png", 90, 3, (700, 1100))
    C.rend(visibles, OUT / "_r3.png", 145, 8, (700, 1100))
    C.rend(visibles, OUT / "_r4.png", 180, 3, (700, 1100))
    C.rend(visibles, OUT / "_r5.png", -40, 8, (700, 1100))
    C.planche([OUT / f"_r{i}.png" for i in range(6)], OUT / "vues_complet.png", colonnes=True)
    anciens = [(o, list(o.data.materials), np.array([p.material_index for p in o.data.polygons], np.int32)) for o in visibles]
    for o, _, _ in anciens:
        o.data.materials.clear()
        o.data.materials.append(Mt.argile())
    for i, az in enumerate((0, 90, 180)):
        C.rend(visibles, OUT / f"_s{i}.png", az, 3, (700, 1100))
    C.planche([OUT / f"_s{i}.png" for i in range(3)], OUT / "vues_complet_sans_texture.png", colonnes=True)
    for o, mats, idx in anciens:
        o.data.materials.clear()
        for m in mats:
            o.data.materials.append(m)
        o.data.polygons.foreach_set("material_index", idx)
    # gros plans : tête et épaules, ceinture, portage
    for i, (vise, z, az) in enumerate((((0, 0, 1.68), 4.2, 15), ((0, 0, 1.05), 3.2, 10), ((0, .35, 1.4), 2.0, 130))):
        C.rend(visibles, OUT / f"_g{i}.png", az, 8, (800, 800), zoom=z, vise=vise)
    C.planche([OUT / f"_g{i}.png" for i in range(3)], OUT / "gros_plans.png", colonnes=True)
    if anat:
        for o in bpy.data.objects:
            if o.type == "MESH":
                o.hide_render = o not in anat
        C.rend(anat, OUT / "_c0.png", 0, 3, (700, 1100))
        C.rend(anat, OUT / "_c1.png", 90, 3, (700, 1100))
        C.planche([OUT / "_c0.png", OUT / "_c1.png"], OUT / "vues_corps.png", colonnes=True)
    for f in OUT.glob("_*.png"):
        f.unlink()
    for nom in ("dessous", "poche", "variante"):
        c = bpy.data.collections.get(nom)
        if c:
            bpy.context.view_layer.layer_collection.children[nom].hide_viewport = True
            c.hide_render = True
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.hide_render = False
    bpy.context.preferences.filepaths.save_version = 0       # pas de .blend1 (plus d'un gigaoctet)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / f"{nom_perso}.blend"), compress=True)
    if passe:
        (OUT / "passes").mkdir(exist_ok=True)
        for n in ("vues_complet", "gros_plans"):
            C.copie(OUT / f"{n}.png", OUT / "passes" / f"{n}_{passe}.png")
    print("ASSEMBLE", len(POSES), "pièces ; manquantes :", manquants, flush=True)


TETE_BVH = None
main()
