"""Objets tenus par les passants dans les gestes de la vie du quartier : gobelet à emporter, téléphone, éventail, beignet, parapluie de guide, appareil photo.

blender -b --factory-startup -P tools/objets_tenus.py -- [dossier de sortie] [--images DOSSIER]      (défaut : out/vieux_carre/passants/Accessoires/Vie ; quelques secondes)

Taille réelle, moins de 1 500 triangles, origine au point de prise, z vers le haut de l'objet, sans marque. Couleur de sommet `Col` ; matériaux des accessoires (`acc_mat`, `acc_cuir`,
`acc_laiton`, `clothc`) et `vie_ecran` (écran allumé du téléphone : émissif dans Unreal, voir `unreal/scripts/gestes_vie.py`). La place dans la main est calculée par `pose_vie.py`.
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path += [str(p) for p in (ROOT / "blender", ROOT, ROOT / "tools") if str(p) not in sys.path]

import bpy  # noqa: E402
import numpy as np  # noqa: E402

from meshbuf import MeshBuf  # noqa: E402

TAU = 2 * math.pi
M, C, L, T, E = "acc_mat", "acc_cuir", "acc_laiton", "clothc", "vie_ecran"


def _tour(b, profil, n, mat, cols, cx=0., cy=0.):
    """Surface de révolution d'axe z ; `profil` = [(rayon, z)], normales à droite du sens de parcours (vers l'extérieur en montant) ; `cols` : une couleur ou une par anneau."""
    for i, ((r0, z0), (r1, z1)) in enumerate(zip(profil, profil[1:])):
        c = cols if isinstance(cols, str) else cols[i]
        for j in range(n):
            a, e = TAU * j / n, TAU * (j + 1) / n
            p = lambda r, z, t: (cx + r * math.cos(t), cy + r * math.sin(t), z)
            f = [p(r0, z0, a), p(r0, z0, e), p(r1, z1, e), p(r1, z1, a)]
            b.face(f[1:] if r0 < 1e-6 else f[:3] if r1 < 1e-6 else f, mat, c, smooth=True)


def _plaque(b, l, h, r, y0, y1, bis, mat, col, avant=None, n=5, cx=0., cz=0.):
    """Plaque à coins arrondis (largeur x, hauteur z, épaisseur de y0 à y1), arêtes adoucies de `bis` ; `avant` = (matériau, couleur) de la face y1."""
    def contour(m, y):
        pts = []
        for sx, sz, a0 in ((1, 1, 0), (-1, 1, 1), (-1, -1, 2), (1, -1, 3)):
            for k in range(n + 1):
                a = math.pi / 2 * (a0 + k / n)
                rr = max(r - m, .0001)
                pts.append((cx + sx * (l / 2 - r) + rr * math.cos(a), y, cz + sz * (h / 2 - r) + rr * math.sin(a)))
        return pts
    A = [contour(bis, y0), contour(0, y0 + bis), contour(0, y1 - bis), contour(bis, y1)]
    q = len(A[0])
    for P, Q in zip(A, A[1:]):
        for j in range(q):
            m = (j + 1) % q
            b.face([P[j], Q[j], Q[m], P[m]], mat, col, smooth=True)
    b.face(A[0], mat, col)
    b.face(A[-1][::-1], *(avant or (mat, col)))


def gobelet(boisson="#a5303a"):
    """Gobelet de plastique givré de 47 cl (12,4 cm), la boisson rouge transparaît, glaçons ; origine à 5,6 cm du fond, dans l'axe."""
    b, z0, n = MeshBuf(), -.056, 22
    r = lambda z: .0305 + (.0455 - .0305) * z / .124
    zs = (0, .004, .012, .034, .040, .066, .072, .098, .1015, .119)
    cols = ("#d8b9b6", "#bf6a68", "#b8504f", "#5a2f86", "#b8504f", "#d3a53a", "#b8504f", "#cf8e88", "#e9e4e0")
    prof = [(r(0) - .003, z0)] + [(r(z), z0 + z) for z in zs[1:]]
    _tour(b, prof, n, M, cols)
    _tour(b, [(0, z0 + .003), (r(0) - .003, z0)][::-1], n, M, "#cbb2ae")
    zt = z0 + .124
    _tour(b, [(.0449, zt - .005), (.0472, zt - .0035), (.0472, zt - .001), (.0455, zt), (.0438, zt - .002)], n, M, "#f1efec")          # bord roulé
    _tour(b, [(.0438, zt - .002), (r(.099) - .0012, z0 + .099)], n, M, "#e4dcd9")
    _tour(b, [(r(.099) - .0012, z0 + .099), (0, z0 + .099)], n, M, boisson)
    rng = np.random.default_rng(4)
    for k in range(5):                                             # glaçons qui dépassent
        a, d, s = TAU * k / 5 + .4, .019 + .006 * (k % 2), .010
        cx, cy, t = d * math.cos(a), d * math.sin(a), rng.uniform(0, 1.5)
        P = [(cx + s * math.cos(t + math.pi / 2 * i), cy + s * math.sin(t + math.pi / 2 * i)) for i in range(4)]
        z, h = z0 + .096, .008 + .003 * rng.random()
        dz = [h + .003 * (i % 2) for i in range(4)]
        b.face([(x, y, z + dz[i]) for i, (x, y) in enumerate(P)], M, "#e9c9c6", smooth=True)
        for i in range(4):
            j = (i + 1) % 4
            b.face([(*P[i], z), (*P[j], z), (*P[j], z + dz[j]), (*P[i], z + dz[i])], M, "#d99a96", smooth=True)
    return b


def telephone(coque="#23262b"):
    """Téléphone de 147 x 71 x 8 mm dans une coque : écran vers +y (vers celui qui le tient), objectifs vers -y en haut ; origine au centre."""
    b = MeshBuf()
    _plaque(b, .0725, .1485, .011, -.0045, .0035, .0012, C, coque)
    _plaque(b, .0695, .1455, .0098, .003, .0042, .0004, C, "#0b0c0e", ("vie_ecran", "#05070a"))
    z = .0443
    def bloc(x0, x1, z0, z1, c, y=z / 10 - .0001):
        b.face([(x1, y, z0), (x0, y, z0), (x0, y, z1), (x1, y, z1)], E, c)
    bloc(-.0325, .0325, -.0705, .0705, "#dfe6ea")                  # page claire, bandeau et images
    bloc(-.0325, .0325, .060, .0705, "#2f5f86", .00445)
    bloc(-.029, .029, .012, .055, "#c98f52", .00445)
    bloc(-.029, .029, .012, .028, "#4d6b45", .00449)
    for k in range(3):
        bloc(-.029, .029 - .012 * k, .002 - .009 * k, .006 - .009 * k, "#8b959b", .00445)
    bloc(-.029, -.002, -.062, -.026, "#a8484a", .00445)
    bloc(.002, .029, -.062, -.026, "#4f7fa8", .00445)
    _plaque(b, .030, .034, .008, -.0062, -.004, .0006, C, "#1b1d21", cx=-.0175, cz=.050)
    for x, zz in ((-.0245, .0575), (-.0245, .0425), (-.0105, .050)):
        prof = [(.0052, -.0062), (.0055, -.0072), (.0042, -.0074), (0, -.0068)]
        for (r0, y0), (r1, y1) in zip(prof, prof[1:]):
            for j in range(12):
                a, e = TAU * j / 12, TAU * (j + 1) / 12
                p = lambda r, y, t: (x + r * math.cos(t), y, zz + r * math.sin(t))
                f = [p(r0, y0, a), p(r0, y0, e), p(r1, y1, e), p(r1, y1, a)]
                b.face(f[:3] if r1 < 1e-6 else f, L if r0 < .0056 and r1 > .004 else C, "#8d9196" if r1 > .004 else "#0a0a12", smooth=True)
    return b


def eventail(feuille=("#b8283c", "#8f1c2e"), bois="#7a4a26"):
    """Éventail pliant ouvert à 150 degrés (23 cm) ; plan x-z, face vers +y ; origine sur les brins, à 4 cm du rivet, là où on le pince."""
    b, n, R0, R1, z0 = MeshBuf(), 16, .105, .23, -.04
    ang = [math.radians(90 + 75 - 150 * k / (2 * n)) for k in range(2 * n + 1)]
    pli = lambda k, r: (.0032 if k % 2 else -.0032) * (r / R1)
    P = lambda r, k: (r * math.cos(ang[k]), pli(k, r), z0 + r * math.sin(ang[k]))
    for k in range(2 * n):                                         # feuille plissée, liseré doré, semis de points
        for r0, r1, col in ((R0, R0 + .006, "#d3a648"), (R0 + .006, .165, feuille[k % 2]), (.165, .171, "#e6c27a"), (.171, R1 - .006, feuille[k % 2]), (R1 - .006, R1, "#d3a648")):
            b.face([P(r0, k), P(r0, k + 1), P(r1, k + 1), P(r1, k)], T, col)
    for k in range(0, 2 * n + 1, 2):                               # brins : lames fines, plus étroites au rivet
        a, m = ang[k], k in (0, 2 * n)
        u, v = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        w0, w1, y = (.0055, .008, .0035) if m else (.0045, .0052, .0007)
        r1 = R1 + .002 if m else R0 + .012
        off = (k - n) * .00022
        q = lambda r, s, d: (r * u[0] + s * v[0], off * (1 - r / R1) + d + (pli(k, r) if r > R0 else 0), z0 + r * u[1] + s * v[1])
        for d in (-y, y):
            b.face([q(-.012, -w0, d), q(-.012, w0, d), q(r1, w1, d), q(r1, -w1, d)], M, bois if not m else "#5c3519")
        for s0, s1 in ((-w0, -w1), (w0, w1)):
            b.face([q(-.012, s0, -y), q(-.012, s0, y), q(r1, s1, y), q(r1, s1, -y)], M, "#5c3519")
    for y0, y1 in ((-.0062, -.0045), (.0045, .0062)):              # rivet
        F = [(.004 * math.cos(TAU * j / 8), .004 * math.sin(TAU * j / 8) + z0) for j in range(8)]
        b.face([(x, y1 if y1 > 0 else y0, z) for x, z in F], L, "#c9a54e")
        for j in range(8):
            (x0, a0), (x1, a1) = F[j], F[(j + 1) % 8]
            b.face([(x0, y0, a0), (x1, y0, a1), (x1, y1, a1), (x0, y1, a0)], L, "#c9a54e")
    return b


def beignet():
    """Beignet carré couvert de sucre, un coin mordu, dans un papier plié en poche ; origine dans la poche, à 3 cm sous le beignet ; épaisseur selon y."""
    b, n = MeshBuf(), 11
    rng = np.random.default_rng(8)
    g = rng.normal(0, 1, (n + 1, n + 1))
    l, zc = .036, .032
    def pt(i, j, cote):
        u, v = i / n * 2 - 1, j / n * 2 - 1
        su, sv = u * math.sqrt(1 - v * v * .16), v * math.sqrt(1 - u * u * .16)      # carré aux coins ronds
        e = max(0., (1 - abs(u) ** 3.2) * (1 - abs(v) ** 3.2)) ** .5
        x, z = su * l, zc + sv * l
        y = cote * .0165 * e + .0007 * g[i, j] * e
        d = math.hypot(x - .030, z - (zc + .034))                   # morsure : un creux rond au coin
        if d < .021:
            k = (.021 - d) / .021
            x, z, y = x - .016 * k, z - .018 * k, y * (1 - .45 * k)
        return (x, y, z), d < .017
    for cote in (-1, 1):
        for i in range(n):
            for j in range(n):
                q = [pt(i, j, cote), pt(i + 1, j, cote), pt(i + 1, j + 1, cote), pt(i, j + 1, cote)]
                f = [p for p, _ in q]
                mordu = sum(m for _, m in q) > 1
                bord = min(i, j, n - 1 - i, n - 1 - j)
                c = {0: ("#b77c38", "#c08a48"), 1: ("#e2c391", "#ecd8b4")}.get(bord, ("#f3ede2", "#f7f3ea", "#efe6d4"))
                col = "#ead9ad" if mordu else c[rng.integers(len(c))]
                b.face(f[::-1] if cote > 0 else f, M, col, smooth=True)
    # papier : poche large en haut, serrée sous les doigts, bord en biais et coin rabattu
    m = 14
    def anneau(z, rx, ry, dz):
        return [(rx * math.copysign(abs(math.cos(TAU * j / m)) ** .7, math.cos(TAU * j / m)), ry * math.copysign(abs(math.sin(TAU * j / m)) ** .7, math.sin(TAU * j / m)),
                 z + dz * math.cos(TAU * j / m) + (.003 * (j % 3 - 1) if dz else 0)) for j in range(m)]
    A = [anneau(-.040, .010, .0035, 0), anneau(-.030, .021, .0065, 0), anneau(-.008, .031, .0115, 0), anneau(.006, .0375, .0165, .001), anneau(.020, .0415, .0195, .007)]
    for i, (p, q) in enumerate(zip(A, A[1:])):
        for j in range(m):
            k = (j + 1) % m
            b.face([p[j], p[k], q[k], q[j]], T, ("#f1ece1", "#f4f0e7", "#efe8da")[(i + j // 2) % 3], smooth=False)
    b.face(A[0][::-1], T, "#e9e2d2")
    return b


def parapluie_guide(toile=("#e8b21c", "#d49c12"), ruban="#5b2180"):
    """Parapluie de guide fermé, 86 cm, tenu levé par sa poignée droite : origine au milieu de la poignée, pointe vers +z ; ruban noué près de la pointe."""
    b = MeshBuf()
    _tour(b, [(0, -.062), (.010, -.062), (.0145, -.056), (.0135, -.02), (.0125, .02), (.0135, .052), (.011, .060), (0, .060)], 12, C, "#1f1a17")
    _tour(b, [(.0055, .058), (.0055, .10)], 8, L, "#9fa3a6")
    n = 16                                                         # toile roulée : huit plis en spirale
    zs = [(.092, .017), (.13, .024), (.20, .029), (.34, .027), (.50, .021), (.62, .0145), (.69, .008)]
    def an(z, r):
        return [(r * (1. if j % 2 else .72) * math.cos(TAU * j / n + z * 2.2), r * (1. if j % 2 else .72) * math.sin(TAU * j / n + z * 2.2), z) for j in range(n)]
    A = [an(z, r) for z, r in zs]
    for p, q in zip(A, A[1:]):
        for j in range(n):
            k = (j + 1) % n
            b.face([p[j], p[k], q[k], q[j]], T, toile[j % 2])
    b.face(A[0][::-1], T, "#a87a0c")
    _tour(b, [(.029, .235), (.0305, .238), (.0300, .252), (.028, .255)], 12, T, toile[1])                # attache
    _tour(b, [(.0085, .682), (.006, .70), (.0042, .72), (.0036, .765), (0, .768)], 8, L, "#8d9195")       # embout
    _tour(b, [(.0135, .600), (.0175, .606), (.0175, .626), (.0125, .632)], 10, T, ruban)                 # ruban et ses deux pans
    for s, c in ((1, ruban), (-1, "#7a3aa5")):
        P = [(.017, 0, .616), (.030, .008 * s, .585), (.026, .016 * s, .54), (.036, .02 * s, .49)]
        for p, q in zip(P, P[1:]):
            w = .011
            b.face([(p[0], p[1] - w * s, p[2]), (p[0], p[1] + w * s, p[2]), (q[0], q[1] + w * s, q[2]), (q[0], q[1] - w * s, q[2])], T, c)
    return b


def appareil_photo():
    """Appareil photo à objectif (13 x 9 cm) : objectif vers -y, écran vers +y ; origine dans la poignée de la main droite (du côté -x), courroie pendante."""
    b, X = MeshBuf(), .048                                          # centre du boîtier, à gauche de la poignée
    noir, gris = "#1d1e20", "#2b2c2f"
    _plaque(b, .128, .072, .012, -.018, .020, .003, C, noir, cx=X, cz=0.)
    _plaque(b, .028, .066, .011, -.040, -.010, .005, C, gris, cx=X - .050, cz=-.002)                       # poignée
    _plaque(b, .046, .026, .006, -.020, .024, .003, C, noir, cx=X + .004, cz=.043)                         # viseur
    _plaque(b, .072, .048, .003, .019, .0225, .0006, C, "#0c0d10", (E, "#10161c"), cx=X + .006, cz=-.006)
    def tube(prof, mat, col, n=18):
        for (r0, y0), (r1, y1) in zip(prof, prof[1:]):
            for j in range(n):
                a, e = TAU * j / n, TAU * (j + 1) / n
                p = lambda r, y, t: (X + .010 + r * math.cos(t), y, -.004 + r * math.sin(t))
                f = [p(r0, y0, a), p(r0, y0, e), p(r1, y1, e), p(r1, y1, a)]
                b.face(f[:3] if r1 < 1e-6 else f, mat, col, smooth=True)
    tube([(.031, -.017), (.031, -.030)], C, noir)
    tube([(.0315, -.030), (.0315, -.052)], C, gris)
    tube([(.0315, -.052), (.0335, -.055), (.0335, -.082), (.031, -.084), (.028, -.083)], C, noir)
    tube([(.028, -.083), (.0265, -.072)], C, "#0d0d0e")
    tube([(.0265, -.072), (.016, -.076), (0, -.078)], L, "#1a2438")
    _tour(b, [(.009, .036), (.009, .043), (0, .043)], 10, C, "#3a3b3e", X - .042, .004)                    # molette et déclencheur
    _tour(b, [(.0055, .030), (.0055, .040), (0, .040)], 8, L, "#a9adb0", X - .051, -.026)
    for s in (-1, 1):                                              # courroie : deux boucles souples qui pendent
        P = [(X + s * .066, 0, .026), (X + s * .083, .004, .010), (X + s * .078, .010, -.055), (X + s * .040, .012, -.115), (X, .012, -.135)]
        for p, q in zip(P, P[1:]):
            b.face([(p[0], p[1] - .008, p[2]), (q[0], q[1] - .008, q[2]), (q[0], q[1] + .008, q[2]), (p[0], p[1] + .008, p[2])], T, "#3b2a1c")
    return b


def chiffon(c="#d9d3c4", raie="#8f2f2f"):
    """Torchon de comptoir plié en deux et froissé, 23 x 17 cm, à liteaux rouges ; origine sous la paume, z vers la main."""
    b, nx, ny = MeshBuf(), 21, 15
    def p(i, j, s):
        u, v = i / nx * 2 - 1, j / ny * 2 - 1
        pli = .0035 * math.sin(5.1 * u + 2.3 * v) + .0028 * math.sin(9.0 * v - 3.0 * u + 1.) + .002 * math.sin(13. * u * v + 2.)
        bord = 1 - max(abs(u), abs(v)) ** 6
        return (.115 * u + .006 * math.sin(4 * v + 1), .085 * v + .007 * math.sin(3.3 * u), (-.012 if s < 0 else -.012 + (.0085 + pli) * (.35 + .65 * bord)))
    for i in range(nx):
        for j in range(ny):
            k = raie if i in (2, 3, 5, 18, 16, 19) and i not in (5, 16) or i in (5, 16) else c
            b.face([p(i, j, 1), p(i + 1, j, 1), p(i + 1, j + 1, 1), p(i, j + 1, 1)], T, k, smooth=True)
            b.face([p(i, j + 1, -1), p(i + 1, j + 1, -1), p(i + 1, j, -1), p(i, j, -1)], T, c)
    for i in range(nx):
        for j, s in ((0, 1), (ny, -1)):
            q = [p(i, j, -1), p(i + 1, j, -1), p(i + 1, j, 1), p(i, j, 1)]
            b.face(q if s > 0 else q[::-1], T, c)
    for j in range(ny):
        for i, s in ((nx, 1), (0, -1)):
            q = [p(i, j, -1), p(i, j + 1, -1), p(i, j + 1, 1), p(i, j, 1)]
            b.face(q if s > 0 else q[::-1], T, c)
    return b


OBJETS = {"chiffon": chiffon, "gobelet": gobelet, "telephone": telephone, "eventail": eventail, "beignet": beignet, "parapluie_guide": parapluie_guide, "appareil_photo": appareil_photo}
MATS = ("clothc", "acc_mat", "acc_laiton", "acc_cuir", "vie_ecran")


def construit(nom, coll=None):
    for m in MATS:
        if m not in bpy.data.materials:
            bpy.data.materials.new(m)
    return OBJETS[nom]().build(nom, coll or bpy.context.scene.collection)


def matieres():
    """Aperçu : couleur de sommet, comme M_Accessoire dans Unreal ; l'écran est émissif."""
    for nom, metal, rug in (("clothc", 0, .85), ("acc_laiton", 1, .25), ("acc_mat", 0, .55), ("acc_cuir", 0, .5), ("vie_ecran", 0, .15)):
        m = bpy.data.materials.get(nom) or bpy.data.materials.new(nom)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = metal, rug
        v = m.node_tree.nodes.new("ShaderNodeVertexColor")
        v.layer_name = "Col"
        m.node_tree.links.new(v.outputs[0], b.inputs[0])
        if nom == "vie_ecran":
            m.node_tree.links.new(v.outputs[0], b.inputs["Emission Color"])
            b.inputs["Emission Strength"].default_value = .6


def exporte(dossier):
    dossier.mkdir(parents=True, exist_ok=True)
    ok = bpy.ops.export_scene.fbx.get_rna_type().properties.keys()
    for nom in OBJETS:
        ob = construit(nom)
        ob.data.calc_loop_triangles()
        t = len(ob.data.loop_triangles)
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        kw = dict(filepath=str(dossier / f"{nom}.fbx"), use_selection=True, object_types={"MESH"}, apply_scale_options="FBX_SCALE_ALL", path_mode="RELATIVE", colors_type="LINEAR",
                  mesh_smooth_type="FACE", add_leaf_bones=False)
        bpy.ops.export_scene.fbx(**{k: v for k, v in kw.items() if k in ok})
        d = [round(100 * x, 1) for x in ob.dimensions]
        print("INFO objet", nom, t, "triangles", d, "cm", [m.name for m in ob.data.materials], "" if t < 1500 else "TROP LOURD")
        bpy.data.objects.remove(ob)


def images(dossier):
    import squelette_vie as S
    dossier.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cam = S.scene()
    bpy.data.objects["sol"].location.z = -.3
    matieres()
    lignes = [[], []]
    for nom in OBJETS:
        ob = construit(nom)
        c = [sum(v[i] for v in ob.bound_box) / 8 for i in range(3)]
        d = max(ob.dimensions) * 3.4
        for k, az in enumerate((-60, 130)):
            S.vise(cam, c, az, d * .35, d, 60)
            lignes[k].append(S.rend(cam, dossier / "_o.png", 320, 380))
        bpy.data.objects.remove(ob)
    S.ecrit_png(np.concatenate([np.concatenate(x, 1) for x in lignes[::-1]], 0), dossier / "objets.png")


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    im = a[a.index("--images") + 1] if "--images" in a else None
    if a and not a[0].startswith("--"):
        exporte(Path(a[0]).resolve())
    else:
        exporte(ROOT / "out" / "vieux_carre" / "passants" / "Accessoires" / "Vie")
    if im:
        images(Path(im))
