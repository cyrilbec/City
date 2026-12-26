"""Modèles simplifiés (Blender) pour la carte du monde : arbres par espèce, fleurs, rochers, bâtiments, monuments.

Importé par tools/carte_rendu.py. Tailles réelles en mètres ; la carte les grossit à la pose (arbres lisibles de loin).
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

R = random.Random(7)


def lin(c):
    """Couleur sRGB 0..255 -> linéaire."""
    def f(v):
        v /= 255.0
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return (f(c[0]), f(c[1]), f(c[2]), 1.0)


# ------------------------------------------------------------------ matériaux
FIN = False                                              # vues rapprochées : feuillages en petites feuilles, maisons détaillées
NUIT = 0.0                                               # fenêtres allumées
_MATS = {}


def mat(nom, couleur, rug=0.85, var=0.0, teinte_var=0.0, emis=0.0, metal=0.0, spec=0.25, translu=0.0):
    """Matériau simple ; var : variation de clarté d'une copie à l'autre ; teinte_var : de teinte."""
    if nom in _MATS:
        return _MATS[nom]
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    p = nt.nodes.new("ShaderNodeBsdfPrincipled")
    p.inputs["Roughness"].default_value = rug
    p.inputs["Metallic"].default_value = metal
    p.inputs["Specular IOR Level"].default_value = spec
    col = lin(couleur)
    if var or teinte_var:
        info = nt.nodes.new("ShaderNodeObjectInfo")
        hsv = nt.nodes.new("ShaderNodeHueSaturation")
        hsv.inputs["Color"].default_value = col
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["To Min"].default_value = 0.5 - teinte_var
        mr.inputs["To Max"].default_value = 0.5 + teinte_var
        nt.links.new(info.outputs["Random"], mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], hsv.inputs["Hue"])
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = 7.13
        nt.links.new(info.outputs["Random"], mul.inputs[0])
        fr = nt.nodes.new("ShaderNodeMath")
        fr.operation = "FRACT"
        nt.links.new(mul.outputs[0], fr.inputs[0])
        mr2 = nt.nodes.new("ShaderNodeMapRange")
        mr2.inputs["To Min"].default_value = 1.0 - var
        mr2.inputs["To Max"].default_value = 1.0 + var
        nt.links.new(fr.outputs[0], mr2.inputs["Value"])
        nt.links.new(mr2.outputs["Result"], hsv.inputs["Value"])
        nt.links.new(hsv.outputs["Color"], p.inputs["Base Color"])
        if emis:
            nt.links.new(hsv.outputs["Color"], p.inputs["Emission Color"])
    else:
        p.inputs["Base Color"].default_value = col
        if emis:
            p.inputs["Emission Color"].default_value = col
    if emis:
        p.inputs["Emission Strength"].default_value = emis
    nt.links.new(p.outputs["BSDF"], out.inputs["Surface"])
    _MATS[nom] = m
    return m


# ------------------------------------------------------------------ construction
class M:
    """Petit maillage à plusieurs matériaux."""

    def __init__(self, nom):
        self.bm = bmesh.new()
        self.nom = nom
        self.mats = []

    def _m(self, m):
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def faces(self, verts, faces, m, lisse=False):
        k = self._m(m)
        vs = [self.bm.verts.new(v) for v in verts]
        for f in faces:
            try:
                face = self.bm.faces.new([vs[i] for i in f])
            except ValueError:
                continue
            face.material_index = k
            face.smooth = lisse
        return vs

    def cone(self, c, r1, r2, h, n, m, dent=0.0, tourne=0.0, fond=False):
        cx, cy, cz = c
        if FIN and r2 <= 0.01 and m.name.startswith("f_") and h > 2.5:
            return self.branches(c, r1, h, m, tourne)
        v = []
        for i in range(n):
            a = 2 * math.pi * i / n + tourne
            rr = r1 * (1 + (R.uniform(-dent, dent) if dent else 0))
            v.append((cx + rr * math.cos(a), cy + rr * math.sin(a), cz + (R.uniform(-dent, dent) * h * 0.2 if dent else 0)))
        if r2 <= 0.01:
            v.append((cx, cy, cz + h))
            f = [(i, (i + 1) % n, n) for i in range(n)]
        else:
            for i in range(n):
                a = 2 * math.pi * i / n + tourne
                v.append((cx + r2 * math.cos(a), cy + r2 * math.sin(a), cz + h))
            f = [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
            f.append(tuple(range(n, 2 * n)))
        if fond:
            f.append(tuple(range(n - 1, -1, -1)))
        self.faces(v, f, m)

    def branches(self, c, r, h, m, tourne=0.0):
        """Conifère : couronnes de rameaux tombants autour d'un axe."""
        cx, cy, cz = c
        niveaux = max(5, int(h / 0.55))
        for i in range(niveaux):
            u = i / niveaux
            rr = r * (1 - u) ** 0.85 + 0.25
            z = cz + h * u + 0.3
            n = max(5, int(rr * 2.6))
            for k in range(n):
                a = tourne + i * 2.4 + k * 2 * math.pi / n + R.uniform(-.25, .25)
                lg = rr * R.uniform(0.75, 1.15)
                ca, sa = math.cos(a), math.sin(a)
                la = lg * 0.3
                zz = z + R.uniform(-.2, .2)
                self.faces([(cx, cy, zz + lg * 0.16), (cx + ca * lg * .55 - sa * la, cy + sa * lg * .55 + ca * la, zz - lg * .12),
                            (cx + ca * lg, cy + sa * lg, zz - lg * .22),
                            (cx + ca * lg * .55 + sa * la, cy + sa * lg * .55 - ca * la, zz - lg * .12)], [(0, 1, 2, 3)], m)
        self.faces([(cx - .25, cy, cz + h - .8), (cx + .25, cy, cz + h - .8), (cx, cy, cz + h + .7)], [(0, 1, 2)], m)

    def feuilles(self, c, rx, ry, rz, m, taille=0.34):
        """Nuage de petites feuilles sur un ellipsoïde."""
        aire = 4 * math.pi * ((rx * ry) ** 1.6 / 3 + (rx * rz) ** 1.6 / 3 + (ry * rz) ** 1.6 / 3) ** (1 / 1.6)
        t = max(taille, min(rx, rz) * 0.085)
        n = int(min(2600, aire / (t * t) * 1.15))
        for i in range(n):
            d = Vector((R.gauss(0, 1), R.gauss(0, 1), R.gauss(0, 1))).normalized()
            k = R.uniform(0.78, 1.16)
            p = Vector((c[0] + d.x * rx * k, c[1] + d.y * ry * k, c[2] + d.z * rz * k))
            u = d.orthogonal().normalized()
            u.rotate(Matrix.Rotation(R.uniform(0, 6.28), 3, d))
            w = d.cross(u)
            u = u * t * R.uniform(.8, 1.3) + d * R.uniform(-.2, .2)
            w = w * t * .62
            self.faces([tuple(p - u), tuple(p + w), tuple(p + u), tuple(p - w)], [(0, 1, 2, 3)], m)

    def boule(self, c, rx, ry, rz, m, sub=1, bosse=0.22, graine=0, lisse=False):
        if FIN and m.name.startswith("f_") and min(rx, ry) > 0.9:
            self.feuilles(c, rx, ry, rz, m)
            rx, ry, rz = rx * 0.62, ry * 0.62, rz * 0.62
        t = bmesh.new()
        bmesh.ops.create_icosphere(t, subdivisions=sub, radius=1.0)
        t.verts.ensure_lookup_table()
        vs, fs = [], []
        for v in t.verts:
            d = v.co.normalized()
            k = 1 + bosse * noise.noise(d * 1.9 + Vector((graine * 3.1, c[0], c[1]))) * 2.0
            vs.append((c[0] + d.x * rx * k, c[1] + d.y * ry * k, c[2] + d.z * rz * k))
        for f in t.faces:
            fs.append(tuple(v.index for v in f.verts))
        t.free()
        self.faces(vs, fs, m, lisse)

    def boite(self, c, lx, ly, lz, m, ang=0.0):
        cx, cy, cz = c
        ca, sa = math.cos(ang), math.sin(ang)
        v = []
        for dz in (0, lz):
            for dx, dy in ((-lx / 2, -ly / 2), (lx / 2, -ly / 2), (lx / 2, ly / 2), (-lx / 2, ly / 2)):
                v.append((cx + dx * ca - dy * sa, cy + dx * sa + dy * ca, cz + dz))
        self.faces(v, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], m)

    def toit(self, c, lx, ly, h, m, mur=None, ang=0.0):
        """Toit à deux pentes posé à la hauteur c[2], faîte le long de x."""
        cx, cy, cz = c
        ca, sa = math.cos(ang), math.sin(ang)

        def p(x, y, z):
            return (cx + x * ca - y * sa, cy + x * sa + y * ca, cz + z)
        a, b = lx / 2 * 1.04, ly / 2 * 1.12
        v = [p(-a, -b, -0.4), p(a, -b, -0.4), p(a, b, -0.4), p(-a, b, -0.4), p(-a * 0.82, 0, h), p(a * 0.82, 0, h)]
        self.faces(v, [(0, 1, 5, 4), (2, 3, 4, 5)], m)
        self.faces(v, [(1, 2, 5), (3, 0, 4)], mur or m)

    def tige(self, a, b, r, m, n=5, r2=None):
        a, b = Vector(a), Vector(b)
        d = b - a
        rot = Vector((0, 0, 1)).rotation_difference(d.normalized())
        r2 = r if r2 is None else r2
        v = []
        for base, rr in ((a, r), (b, r2)):
            for i in range(n):
                an = 2 * math.pi * i / n
                v.append(tuple(base + rot @ Vector((rr * math.cos(an), rr * math.sin(an), 0))))
        self.faces(v, [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)] + [tuple(range(n, 2 * n))], m)

    def tube(self, pts, rayons, m, n=8, bosse=0.0, graine=0, ferme=True):
        """Tube le long d'une ligne brisée, à rayon variable et écorce bosselée."""
        anneaux = []
        for i, (p, r_) in enumerate(zip(pts, rayons)):
            p = Vector(p)
            a_, b_ = Vector(pts[max(i - 1, 0)]), Vector(pts[min(i + 1, len(pts) - 1)])
            rot = Vector((0, 0, 1)).rotation_difference((b_ - a_).normalized())
            ligne = []
            for k in range(n):
                an = 2 * math.pi * k / n
                rr = r_ * (1 + bosse * noise.noise(Vector((k * 1.7 + graine, i * 0.35, graine))) * 2)
                ligne.append(tuple(p + rot @ Vector((rr * math.cos(an), rr * math.sin(an), 0))))
            anneaux.append(ligne)
        for i in range(len(anneaux) - 1):
            v = anneaux[i] + anneaux[i + 1]
            self.faces(v, [(k, (k + 1) % n, (k + 1) % n + n, k + n) for k in range(n)], m, True)
        if ferme:
            self.faces(anneaux[-1], [tuple(range(n))], m)

    def objet(self, col=None):
        me = bpy.data.meshes.new(self.nom)
        self.bm.normal_update()
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(m)
        o = bpy.data.objects.new(self.nom, me)
        if col is not None:
            col.objects.link(o)
        return o


# ------------------------------------------------------------------ plantes
def especes(col):
    """Un objet par espèce, dans l'ordre de carte_monde.ESP."""
    tronc = mat("tronc", (92, 66, 46))
    tronc_r = mat("tronc_sequoia", (146, 74, 46), var=0.12)
    tronc_b = mat("tronc_bouleau", (224, 218, 204))
    tronc_g = mat("tronc_gris", (138, 128, 112))
    obj = {}

    # épicéa : étages en dents
    m = M("epicea")
    f = mat("f_epicea", (36, 72, 52), var=0.22, teinte_var=0.02)
    f2 = mat("f_epicea2", (48, 90, 62), var=0.22, teinte_var=0.02)
    m.cone((0, 0, 0), 0.6, 0.3, 6, 5, tronc)
    for i, (z, r, h) in enumerate(((3, 5.0, 7), (7, 4.1, 6.5), (11, 3.1, 6), (15, 2.0, 6))):
        m.cone((0, 0, z), r, 0, h, 8, f if i % 2 == 0 else f2, dent=0.2, tourne=i * 0.7)
    obj["epicea"] = m

    m = M("pin_vent")
    f = mat("f_pinvent", (60, 86, 54), var=0.2, teinte_var=0.02)
    m.tige((0, 0, 0), (1.6, 0.4, 7), 0.6, tronc_g, r2=0.35)
    for i, (x, y, z, r) in enumerate(((2.6, 0.5, 7.6, 3.6), (0.2, -0.6, 5.4, 2.4), (4.2, 1.0, 6.2, 2.2))):
        m.boule((x, y, z), r, r * 0.8, r * 0.42, f, graine=i, bosse=0.3)
    obj["pin_vent"] = m

    # séquoia : fût rouge épais, houppier en colonne irrégulière
    m = M("sequoia")
    f = mat("f_sequoia", (34, 76, 40), var=0.25, teinte_var=0.025)
    f2 = mat("f_sequoia2", (58, 100, 46), var=0.22, teinte_var=0.025)
    m.cone((0, 0, 0), 2.1, 1.1, 24, 7, tronc_r)
    m.cone((0, 0, 24), 1.1, 0.3, 18, 6, tronc_r)
    for i, (z, r) in enumerate(((17, 6.4), (22, 7.4), (27, 6.6), (32, 5.8), (37, 4.6), (41, 3.2))):
        m.cone((R.uniform(-.8, .8), R.uniform(-.8, .8), z - 2), r, 0, r * 1.45, 8, f if i % 2 else f2, dent=0.34, tourne=i)
    obj["sequoia"] = m

    def feuillu(nom, coul, coul2, tvar, var=0.22, r=4.6, hz=8.5, tr=tronc, n=4, aplati=0.9):
        m = M(nom)
        a = mat("f_" + nom, coul, var=var, teinte_var=tvar)
        b = mat("f_" + nom + "2", coul2, var=var, teinte_var=tvar)
        m.cone((0, 0, 0), 0.8, 0.45, hz - 2, 5, tr)
        m.boule((0, 0, hz), r, r, r * aplati, a, graine=1, bosse=0.26)
        for i in range(n):
            an = i * 2 * math.pi / n + 0.6
            m.boule((math.cos(an) * r * 0.66, math.sin(an) * r * 0.66, hz - r * 0.22 + R.uniform(-.6, 1.4)), r * 0.62,
                    r * 0.62, r * 0.55 * aplati, b if i % 2 else a, graine=i + 2, bosse=0.3)
        return m

    obj["erable"] = feuillu("erable", (182, 52, 30), (214, 88, 32), 0.022)
    obj["chene_dore"] = feuillu("chene_dore", (212, 132, 34), (232, 170, 46), 0.022)
    obj["chene"] = feuillu("chene", (72, 112, 44), (96, 132, 50), 0.028)

    m = M("bouleau")
    a = mat("f_bouleau", (224, 182, 50), var=0.2, teinte_var=0.02)
    b = mat("f_bouleau2", (168, 168, 58), var=0.2, teinte_var=0.02)
    m.cone((0, 0, 0), 0.45, 0.25, 11, 5, tronc_b)
    for i, (x, y, z, r) in enumerate(((0, 0, 12, 2.9), (1.4, 0.4, 9.6, 2.2), (-1.3, -0.5, 10.4, 2.0), (0.2, -0.2, 15, 1.8))):
        m.boule((x, y, z), r, r, r * 1.25, a if i % 2 == 0 else b, graine=i, bosse=0.3)
    obj["bouleau"] = m

    # grand pin : fût nu, bouquet en haut
    m = M("pin_haut")
    f = mat("f_pinhaut", (48, 84, 50), var=0.2, teinte_var=0.02)
    f2 = mat("f_pinhaut2", (70, 104, 58), var=0.2, teinte_var=0.02)
    m.cone((0, 0, 0), 0.75, 0.35, 19, 6, mat("tronc_pin", (132, 86, 58), var=0.1))
    for i, (x, y, z, r) in enumerate(((0, 0, 20, 3.5), (1.6, .8, 17, 2.8), (-1.7, -.6, 18, 2.6), (0, 0, 23, 2.0))):
        m.boule((x, y, z), r, r, r * 0.55, f if i % 2 == 0 else f2, graine=i, bosse=0.32)
    obj["pin_haut"] = m

    # cyprès chauve : pied évasé, tête aplatie, voiles de mousse
    m = M("cypres")
    f = mat("f_cypres", (104, 126, 70), var=0.2, teinte_var=0.025)
    f2 = mat("f_cypres2", (132, 122, 62), var=0.2, teinte_var=0.025)
    mousse = mat("mousse_esp", (164, 172, 140), var=0.12)
    bois = mat("tronc_cypres", (112, 92, 74), var=0.1)
    m.cone((0, 0, 0), 2.4, 0.8, 4, 8, bois, dent=0.3)
    m.cone((0, 0, 4), 0.8, 0.4, 13, 6, bois)
    for i, (x, y, z, r) in enumerate(((0, 0, 17, 4.6), (2.6, 1, 14.5, 2.8), (-2.4, -1.2, 15, 2.6), (.4, -.4, 19.5, 2.6))):
        m.boule((x, y, z), r, r, r * 0.46, f if i % 2 == 0 else f2, graine=i, bosse=0.35)
    for i in range(9):
        an, rr = R.uniform(0, 6.28), R.uniform(1.6, 4.4)
        x, y, z = math.cos(an) * rr, math.sin(an) * rr, R.uniform(13, 16)
        m.cone((x, y, z - 4.5), 0.15, 0.7, 4.5, 4, mousse)
    obj["cypres"] = m

    # chêne vert : large dôme bas et branches étalées
    m = M("chene_vert")
    f = mat("f_chenevert", (50, 90, 40), var=0.18, teinte_var=0.02)
    f2 = mat("f_chenevert2", (74, 112, 48), var=0.18, teinte_var=0.02)
    m.cone((0, 0, 0), 1.6, 0.9, 4.5, 6, tronc)
    for i in range(7):
        an = i * 0.9
        rr = 0 if i == 0 else 6.2
        m.boule((math.cos(an) * rr, math.sin(an) * rr, 9 if i == 0 else 7 + R.uniform(-.6, .9)),
                6.0 if i == 0 else 4.4, 6.0 if i == 0 else 4.4, 3.8 if i == 0 else 2.7, f if i % 2 == 0 else f2, graine=i, bosse=0.3)
    obj["chene_vert"] = m

    m = M("saule")
    f = mat("f_saule", (142, 168, 74), var=0.16, teinte_var=0.02)
    f2 = mat("f_saule2", (168, 182, 86), var=0.16, teinte_var=0.02)
    m.cone((0, 0, 0), 1.0, 0.6, 7, 6, tronc)
    m.boule((0, 0, 10), 5.6, 5.6, 3.8, f, graine=3, bosse=0.2)
    for i in range(12):
        an = i * math.pi / 6
        x, y = math.cos(an) * 4.8, math.sin(an) * 4.8
        m.cone((x, y, 2.6 + R.uniform(0, 1.6)), 0.25, 1.4, 7.6, 5, f2 if i % 2 else f)
    obj["saule"] = m

    m = M("genevrier")
    f = mat("f_genevrier", (80, 98, 58), var=0.25, teinte_var=0.02)
    m.tige((0, 0, 0), (.3, .2, 3), 0.5, tronc_g)
    m.boule((0.3, 0.2, 4.0), 2.8, 2.6, 2.9, f, graine=5, bosse=0.42)
    m.boule((-1.2, -.6, 2.6), 1.8, 1.8, 1.6, f, graine=6, bosse=0.4)
    obj["genevrier"] = m

    m = M("sauge")
    f = mat("f_sauge", (144, 156, 124), var=0.22, teinte_var=0.015)
    m.boule((0, 0, .8), 1.5, 1.4, 1.1, f, graine=21, bosse=0.45)
    m.boule((1.0, .5, .6), .9, .9, .8, f, graine=22, bosse=0.45)
    m.boule((-.8, -.7, .55), .8, .8, .7, f, graine=23, bosse=0.45)
    obj["sauge"] = m

    m = M("yucca")
    f = mat("f_yucca", (132, 146, 82), var=0.15)
    fl = mat("fleur_yucca", (250, 240, 208), var=0.05)
    for i in range(14):
        an, el = i * 2.4, 0.35 + (i % 3) * 0.3
        d = Vector((math.cos(an) * math.cos(el), math.sin(an) * math.cos(el), math.sin(el)))
        m.tige((0, 0, 1.2), tuple(Vector((0, 0, 1.2)) + d * 3.6), 0.35, f, n=3, r2=0.02)
    m.tige((0, 0, 1), (0, 0, 7), 0.2, f, n=4)
    for i in range(5):
        m.boule((R.uniform(-.5, .5), R.uniform(-.5, .5), 5.4 + i * 0.55), 0.8, 0.8, 0.7, fl, bosse=0.2)
    obj["yucca"] = m

    m = M("cactus")
    f = mat("f_cactus", (106, 142, 80), var=0.2)
    fr = mat("fruit_cactus", (206, 56, 98))
    for x, y, z, rx, a in ((0, 0, 1.6, 1.6, 0), (1.5, .3, 3.3, 1.2, .5), (-1.3, -.2, 3.0, 1.1, -.6), (.2, 0, 4.4, .9, 1.2)):
        m.boule((x, y, z), rx, rx * 0.35, rx * 1.15, f, bosse=0.06)
        m.boule((x, y, z + rx * 1.15), .35, .35, .4, fr, bosse=0)
    obj["cactus"] = m

    m = M("palmette")
    f = mat("f_palmette", (96, 136, 62), var=0.22, teinte_var=0.02)
    m.cone((0, 0, 0), 0.4, 0.3, 3.0, 5, tronc_g)
    for i in range(9):
        an = i * 2 * math.pi / 9
        c, s = math.cos(an), math.sin(an)
        v = [(0, 0, 3.0), (c * 2.4 - s * .9, s * 2.4 + c * .9, 4.0), (c * 4.6, s * 4.6, 2.9), (c * 2.4 + s * .9, s * 2.4 - c * .9, 4.0)]
        m.faces(v, [(0, 1, 2, 3)], f)
    obj["palmette"] = m

    m = M("roseau")
    f = mat("f_roseau", (206, 178, 84), var=0.25, teinte_var=0.02)
    f2 = mat("f_roseau2", (150, 156, 72), var=0.25, teinte_var=0.02)
    for i in range(16):
        x, y = R.uniform(-3, 3), R.uniform(-3, 3)
        m.tige((x * .7, y * .7, 0), (x, y, R.uniform(2.6, 4.8)), 0.34, f if i % 3 else f2, n=3, r2=0.02)
    obj["roseau"] = m

    m = M("pin_parasol")
    f = mat("f_parasol", (66, 106, 54), var=0.18, teinte_var=0.02)
    bois = mat("tronc_parasol", (150, 92, 60), var=0.1)
    m.tige((0, 0, 0), (1.2, 0, 11), 0.7, bois, r2=0.4)
    for i, (x, y, r) in enumerate(((1.2, 0, 4.8), (4.2, 1.6, 3.0), (-1.8, -1.4, 3.0), (1.0, -3.0, 2.6))):
        m.boule((x, y, 12 + (0.8 if i == 0 else 0)), r, r, r * 0.34, f, graine=i, bosse=0.25)
    obj["pin_parasol"] = m

    def fleurs(nom, coul, epi=False, n=13):
        m = M(nom)
        fl = mat("fl_" + nom, coul, var=0.14, teinte_var=0.012, rug=0.7)
        v = mat("tige_fleur", (88, 128, 50), var=0.2)
        for i in range(n):
            an, rr = i * 2.39996, 3.4 * math.sqrt((i + .5) / n)
            x, y, z = math.cos(an) * rr, math.sin(an) * rr, R.uniform(1.0, 1.9)
            m.cone((x, y, 0), 0.5, 0.1, z, 3, v)
            if epi:
                m.cone((x, y, z - .2), 0.62, 0.05, 1.8, 5, fl)
            else:
                m.boule((x, y, z), 0.72, 0.72, 0.34, fl, sub=1, bosse=0.1)
        return m

    obj["lupin"] = fleurs("lupin", (98, 92, 222), True)
    obj["coreopsis"] = fleurs("coreopsis", (255, 206, 30))
    obj["rudbeckie"] = fleurs("rudbeckie", (244, 122, 26))
    obj["marguerite"] = fleurs("marguerite", (248, 246, 232))
    obj["rose"] = fleurs("rose", (232, 92, 148), True, 10)

    m = M("fougere")
    f = mat("f_fougere", (74, 126, 48), var=0.2, teinte_var=0.02)
    for i in range(11):
        an = i * 2 * math.pi / 11
        c, s = math.cos(an), math.sin(an)
        v = [(0, 0, .4), (c * 2.2 - s * .8, s * 2.2 + c * .8, 2.6), (c * 4.4, s * 4.4, 1.3), (c * 2.2 + s * .8, s * 2.2 - c * .8, 2.6)]
        m.faces(v, [(0, 1, 2, 3)], f)
    obj["fougere"] = m

    m = M("rocher")
    f = mat("rocher", (128, 122, 116), var=0.2)
    m.boule((0, 0, 1.2), 3.6, 3.0, 2.6, f, sub=1, bosse=0.42, graine=9)
    obj["rocher"] = m

    m = M("azalee")
    a = mat("fl_azalee", (228, 78, 140), var=0.2, teinte_var=0.05)
    f = mat("f_azalee", (62, 104, 46), var=0.2)
    m.boule((0, 0, 1.6), 2.4, 2.4, 1.8, f, bosse=0.3)
    for i in range(5):
        an = i * 1.3
        m.boule((math.cos(an) * 1.5, math.sin(an) * 1.5, 2.6), 1.15, 1.15, .9, a, bosse=0.3, graine=i)
    obj["azalee"] = m

    m = M("magnolia")
    f = mat("f_magnolia", (56, 98, 50), var=0.2)
    fl = mat("fl_magnolia", (250, 232, 228), var=0.05)
    m.cone((0, 0, 0), .7, .4, 4, 5, tronc)
    m.boule((0, 0, 7.5), 4.2, 4.2, 4.8, f, graine=4, bosse=0.22)
    for i in range(12):
        an, el = i * 2.4, -0.2 + (i % 5) * 0.28
        m.boule((math.cos(an) * math.cos(el) * 4.3, math.sin(an) * math.cos(el) * 4.3, 7.5 + math.sin(el) * 4.8), .75, .75, .75, fl,
                bosse=0.1)
    obj["magnolia"] = m

    m = M("bananier")
    f = mat("f_bananier", (112, 160, 54), var=0.2)
    m.cone((0, 0, 0), .6, .4, 4, 5, mat("tronc_banane", (146, 150, 84)))
    for i in range(7):
        an = i * 0.9
        c, s = math.cos(an), math.sin(an)
        v = [(0, 0, 4), (c * 3 - s * 1.3, s * 3 + c * 1.3, 6.4), (c * 6, s * 6, 4.4), (c * 3 + s * 1.3, s * 3 - c * 1.3, 6.4)]
        m.faces(v, [(0, 1, 2, 3)], f)
    obj["bananier"] = m

    m = M("arbre_mort")
    f = mat("bois_mort", (168, 156, 138), var=0.15)
    m.cone((0, 0, 0), 1.3, .5, 6, 6, f, dent=0.3)
    m.tige((0, 0, 6), (.5, .2, 13), .5, f, r2=.08)
    m.tige((0, 0, 7), (3.2, .5, 10), .3, f, r2=.05)
    m.tige((0, 0, 8), (-2.5, -1, 11.5), .25, f, r2=.04)
    obj["arbre_mort"] = m

    m = M("sarracenie")
    a = mat("f_sarracenie", (188, 46, 48), var=0.25, teinte_var=0.02)
    b = mat("f_sarracenie2", (194, 180, 62), var=0.2, teinte_var=0.02)
    for i in range(11):
        x, y = R.uniform(-2.6, 2.6), R.uniform(-2.6, 2.6)
        h = R.uniform(1.6, 3.4)
        k = a if i % 4 else b
        m.tige((x * .8, y * .8, 0), (x, y, h), .18, k, n=4, r2=.55)
        m.boule((x, y + .3, h + .35), .7, .5, .25, a, bosse=0)
    obj["sarracenie"] = m

    if FIN:
        m = M("sarracenie")
        bas_ = mat("sarr_bas", (156, 168, 66), var=0.2, teinte_var=0.02, rug=0.45)
        haut_ = mat("sarr_haut", (168, 40, 40), var=0.25, teinte_var=0.02, rug=0.35, spec=0.5)
        creme = mat("sarr_gorge", (228, 204, 120), var=0.15, rug=0.4)
        coton = mat("linaigrette", (246, 242, 232), var=0.08)
        for i in range(17):
            x, y = R.uniform(-2.4, 2.4), R.uniform(-2.4, 2.4)
            h = R.uniform(1.1, 2.9)
            a = R.uniform(0, 6.28)
            px, py = math.cos(a) * .42, math.sin(a) * .42
            p0, p1, p2 = (x * .75, y * .75, 0), (x, y, h * .55), (x + px * .5, y + py * .5, h)
            k = haut_ if i % 5 else creme
            m.tube([p0, p1], [.05, .1], bas_, n=7, ferme=False)
            m.tube([p1, p2], [.1, .25], k, n=9, ferme=False)
            m.tube([p2, (p2[0] + px * .1, p2[1] + py * .1, h + .07)], [.25, .34], creme, n=9, ferme=False)
            capu = (p2[0] + px * .55, p2[1] + py * .55, h + .42)
            m.faces([(p2[0] - py * .5, p2[1] + px * .5, h + .1), capu, (p2[0] + py * .5, p2[1] - px * .5, h + .1),
                     (p2[0] - px * .45, p2[1] - py * .45, h + .5)], [(0, 1, 2, 3)], haut_)
        for i in range(1):
            x, y, h = R.uniform(-2.6, 2.6), R.uniform(-2.6, 2.6), R.uniform(2.0, 3.4)
            m.tube([(x, y, 0), (x + R.uniform(-.3, .3), y, h)], [.03, .025], bas_, n=4)
            m.feuilles((x, y, h + .12), .15, .15, .12, coton, .05)
        obj["sarracenie"] = m

        m = M("pin_haut")
        f = mat("f_pin_clair", (92, 124, 58), var=0.22, teinte_var=0.02)
        f2 = mat("f_pin_clair2", (132, 140, 62), var=0.22, teinte_var=0.02)
        ecorce = mat("tronc_pin", (158, 92, 60), var=0.14)
        m.tube([(0, 0, 0), (.2, 0, 7), (-.1, .2, 14), (.1, 0, 21)], [.65, .48, .34, .1], ecorce, n=8, bosse=0.12)
        for i in range(17):
            z = 10.5 + i * 0.66
            a = i * 2.39996 + R.uniform(-.3, .3)
            L = (4.6 - (z - 10) * 0.29) * R.uniform(.7, 1.3)
            c_, s_ = math.cos(a), math.sin(a)
            bout = (c_ * L, s_ * L, z + R.uniform(.2, 1.3))
            m.tube([(0, 0, z - .5), (c_ * L * .6, s_ * L * .6, z - .1), bout], [.16, .09, .04], ecorce, n=4)
            for t in (1.0, .66):
                m.feuilles((bout[0] * t, bout[1] * t, bout[2] * 1.0 + .2), 1.35, 1.35, .6, f if i % 3 else f2, .2)
        m.feuilles((.1, 0, 21.6), 1.1, 1.1, 1.0, f, .2)
        for i in range(5):                               # moignons de branches basses
            a, z = R.uniform(0, 6.28), R.uniform(5, 10)
            m.tige((0, 0, z), (math.cos(a) * 1.3, math.sin(a) * 1.3, z + .2), .09, ecorce, n=3, r2=.02)
        obj["pin_haut"] = m

        m = M("cypres")
        f = mat("f_cypres", (112, 136, 74), var=0.2, teinte_var=0.025)
        f2 = mat("f_cypres2", (146, 128, 62), var=0.2, teinte_var=0.025)
        mousse = mat("mousse_esp", (170, 178, 146), var=0.14)
        bois = mat("tronc_cypres", (128, 104, 82), var=0.1)
        n = 14
        for k in range(n):                               # contreforts du pied
            a = k * 2 * math.pi / n
            r0 = R.uniform(2.2, 3.4) if k % 2 == 0 else R.uniform(1.0, 1.6)
            m.tube([(math.cos(a) * r0, math.sin(a) * r0, -.5), (math.cos(a) * .7, math.sin(a) * .7, 3.2),
                    (math.cos(a) * .25, math.sin(a) * .25, 6.5)], [.45, .4, .2], bois, n=5)
        m.tube([(0, 0, 0), (.1, 0, 6), (-.1, .1, 13), (0, 0, 21)], [1.1, .75, .5, .1], bois, n=10, bosse=0.12)
        for i in range(17):
            z = 10.5 + i * 0.66
            a = i * 2.39996
            L = (5.6 - (z - 10) * 0.3) * R.uniform(.75, 1.25)
            c_, s_ = math.cos(a), math.sin(a)
            bout = (c_ * L, s_ * L, z + R.uniform(-.3, .9))
            m.tube([(0, 0, z - 1.2), bout], [.2, .05], bois, n=4)
            m.feuilles((bout[0] * .82, bout[1] * .82, bout[2] + .2), 2.1, 2.1, .55, f if i % 3 else f2, .24)
            for j in range(9):                           # mousse espagnole : longs fils pendants
                t = R.uniform(.35, 1.1)
                x, y = bout[0] * t + R.uniform(-.8, .8), bout[1] * t + R.uniform(-.8, .8)
                z0, lg = bout[2] * 1.0 + R.uniform(-.8, .2), R.uniform(1.0, 4.2)
                w = R.uniform(.05, .13)
                xm, ym = x + R.uniform(-.2, .2), y + R.uniform(-.2, .2)
                m.faces([(x - w, y, z0), (x + w, y, z0), (xm + w * 1.4, ym, z0 - lg * .55), (xm - w * 1.4, ym, z0 - lg * .55),
                         (xm + R.uniform(-.15, .15), ym, z0 - lg)], [(0, 1, 2, 3), (3, 2, 4)], mousse)
        m.feuilles((0, 0, 21.4), 1.6, 1.6, 1.3, f, .24)
        for i in range(8):                               # genoux de cyprès
            a, rr = R.uniform(0, 6.28), R.uniform(3.2, 6.0)
            m.cone((math.cos(a) * rr, math.sin(a) * rr, -.6), R.uniform(.2, .45), .08, R.uniform(1.0, 2.2), 6, bois)
        obj["cypres"] = m

    m = M("nenuphar")
    f = mat("f_nenuphar", (82, 140, 62), var=0.2, rug=0.5)
    fl = mat("fl_nenuphar", (244, 214, 226), var=0.08)
    for i in range(7):
        x, y, r = R.uniform(-4, 4), R.uniform(-4, 4), R.uniform(.9, 1.7)
        m.faces([(x + r * math.cos(a_), y + r * math.sin(a_), R.uniform(0, .05)) for a_ in [k * 0.9 for k in range(7)]],
                [tuple(range(7))], f)
        if i % 3 == 0:
            m.boule((x, y, .4), .55, .55, .45, fl, bosse=0.1)
    obj["nenuphar"] = m

    m = fleurs("lupin_alpin", (132, 104, 204), True, 9)
    obj["lupin_alpin"] = m

    def touffe(nom, c1, c2, n, rayon, hmin, hmax, larg=0.09, tvar=0.02):
        m = M(nom)
        a = mat("h_" + nom, c1, var=0.3, teinte_var=tvar)
        b = mat("h_" + nom + "2", c2, var=0.3, teinte_var=tvar)
        for i in range(n):
            x, y = R.gauss(0, rayon * .45), R.gauss(0, rayon * .45)
            h = R.uniform(hmin, hmax)
            an = R.uniform(0, 6.28)
            dx, dy = math.cos(an) * larg, math.sin(an) * larg
            px, py = x + R.uniform(-.5, .5) * h * .7, y + R.uniform(-.5, .5) * h * .7
            m.faces([(x - dx, y - dy, 0), (x + dx, y + dy, 0), (px, py, h)], [(0, 1, 2)], a if i % 3 else b)
        return m

    obj["herbe"] = touffe("herbe", (104, 144, 56), (150, 164, 66), 46, 1.5, .5, 1.3)
    obj["herbe_seche"] = touffe("herbe_seche", (186, 152, 86), (146, 140, 96), 34, 1.3, .4, 1.0)
    obj["oyat"] = touffe("oyat", (188, 176, 104), (140, 150, 90), 50, 1.1, .8, 1.7, .07)
    obj["canne"] = touffe("canne", (126, 166, 52), (178, 176, 74), 40, 1.2, 2.2, 3.6, .16)
    m = touffe("iris", (88, 140, 70), (120, 156, 70), 30, 1.0, .9, 1.8, .12)
    for i in range(7):
        m.boule((R.uniform(-1, 1), R.uniform(-1, 1), R.uniform(1.3, 1.9)), .2, .2, .14, mat("fl_iris", (112, 88, 214), var=.2), bosse=0)
    obj["iris"] = m
    m = touffe("mousse", (84, 112, 44), (130, 128, 52), 30, 1.6, .15, .45, .2)
    obj["mousse"] = m
    m = M("caillou")
    f = mat("caillou", (132, 126, 116), var=0.25)
    for i in range(4):
        m.boule((R.uniform(-1.4, 1.4), R.uniform(-1.4, 1.4), .15), R.uniform(.3, .9), R.uniform(.3, .8), R.uniform(.2, .55), f,
                bosse=0.35, graine=i)
    obj["caillou"] = m

    return {k: v.objet(col) for k, v in obj.items()}


# ------------------------------------------------------------------ bâtiments
def batiments(col, types):
    """Un objet de taille 1 x 1 x 1 (au faîte) par genre et par couleur ; renvoie {genre: [objets]}."""
    out = {}
    murs = [(236, 224, 196), (226, 190, 150), (176, 200, 190), (222, 168, 140), (240, 236, 224), (196, 184, 210),
            (232, 206, 120)]
    toits = [(150, 70, 52), (92, 96, 108), (128, 84, 62), (172, 98, 66), (84, 110, 104), (104, 74, 66)]

    def maison(nom, mur, toit, corps=0.62, galerie=False, cheminee=True, pilotis=False, flottant=False, verriere=False):
        if FIN:
            return maison_fine(nom, mur, toit, corps, galerie, cheminee, pilotis, flottant)
        m = M(nom)
        mm = mat("mur_%d_%d_%d" % mur, mur, rug=0.8, var=0.08)
        tt = mat("toit_%d_%d_%d" % toit, toit, rug=0.65, var=0.14)
        sombre = mat("baies", (60, 62, 70), rug=0.3)
        bois = mat("bois_clair", (150, 118, 86))
        base = 0.0
        if pilotis:
            base = 0.28
            for x in (-.42, 0, .42):
                for y in (-.42, .42):
                    m.boite((x, y, -0.2), .05, .06, base + .2, bois)
            m.boite((0, 0, base - .04), 1.25, 1.35, .04, bois)
        if flottant:
            base = 0.1
            m.boite((0, 0, -.02), 1.3, 1.4, .12, bois)
        m.boite((0, 0, base), 1.0, 1.0, corps, mm)
        m.toit((0, 0, base + corps), 1.0, 1.0, 1.0 - corps + 0.04, tt, mm)
        for x in (-.32, 0, .32):
            for y in (-.505, .505):
                m.boite((x, y, base + corps * .28), .12, .02, corps * .45, sombre)
        if galerie:
            m.boite((0, -.66, base + corps * .48), 1.0, .3, .03, tt)
            for x in (-.47, -.16, .16, .47):
                m.boite((x, -.78, base), .035, .035, corps * .5, bois)
        if cheminee:
            m.boite((.3, .18, base + corps), .09, .12, (1 - corps) + .08, mat("brique_chem", (150, 80, 60)))
        return m.objet(col)

    def maison_fine(nom, mur, toit, corps, galerie, cheminee, pilotis, flottant):
        """Façades à étages, volets, balcons de fer et fougères, lucarnes (vues rapprochées)."""
        m = M(nom)
        mm = mat("mur_%d_%d_%d" % mur, mur, rug=0.8, var=0.08)
        tt = mat("toit_%d_%d_%d" % toit, toit, rug=0.6, var=0.14)
        sombre = mat("baies", (44, 48, 58), rug=0.15, spec=0.6)
        allume = mat("baies_allumees", (255, 190, 104), rug=0.3, emis=NUIT) if NUIT else sombre
        volet = mat("volet_%d" % (len(nom) % 3), [(62, 96, 80), (84, 98, 128), (120, 70, 60)][len(nom) % 3])
        fer = mat("fer_balcon", (34, 34, 38), rug=0.5)
        vert = mat("fougere_balcon", (70, 132, 50), var=0.2)
        bois = mat("bois_clair", (150, 118, 86))
        base = 0.0
        if pilotis:
            base = 0.28
            for x in (-.42, 0, .42):
                for y in (-.42, .42):
                    m.boite((x, y, -0.2), .05, .06, base + .2, bois)
            m.boite((0, 0, base - .04), 1.25, 1.35, .04, bois)
        if flottant:
            base = 0.1
            m.boite((0, 0, -.02), 1.3, 1.4, .12, bois)
        m.boite((0, 0, base), 1.0, 1.0, corps, mm)
        m.toit((0, 0, base + corps), 1.0, 1.0, 1.0 - corps + 0.02, tt, mm)
        etages = 2 if corps < 0.66 else 3
        he = corps / etages
        for e in range(etages):
            z = base + e * he
            for y, sy in ((-.505, -1), (.505, 1)):
                for x in (-.34, -.11, .12, .35):
                    m.boite((x, y, z + he * .18), .1, .012, he * .58, allume if R.random() < 0.55 else sombre)
                    for dx in (-.072, .072):
                        m.boite((x + dx, y + sy * .004, z + he * .18), .036, .014, he * .58, volet)
            for x in (-.505, .505):
                for y in (-.25, .2):
                    m.boite((x, y, z + he * .2), .012, .14, he * .55, allume if R.random() < 0.4 else sombre)
            if galerie and e:
                m.boite((0, -.6, z - .008), 1.04, .2, .016, mat("balcon_sol", (176, 158, 130)))
                m.boite((0, -.695, z + he * .32), 1.04, .008, .012, fer)
                for k in range(27):
                    m.boite((-.52 + k * .04, -.695, z), .007, .007, he * .32, fer)
                for k in range(7):
                    if R.random() < 0.55:
                        m.boule((-.45 + k * .15, -.66, z + he * .46), .045, .05, he * .11, vert, bosse=0.4, graine=k)
        if galerie:
            for x in (-.51, -.17, .17, .51):
                m.boite((x, -.695, base), .016, .016, he * (etages - 1) + he * .32, fer)
        for x in (-.22, .22):
            for y in (-.33, .33):
                m.boite((x, y, base + corps + .04), .13, .2, (1 - corps) * .42, mm)
                m.boite((x, y * 1.32, base + corps + .07), .07, .015, (1 - corps) * .26, allume if R.random() < 0.3 else sombre)
                m.toit((x, y, base + corps + .04 + (1 - corps) * .42), .16, .24, (1 - corps) * .2, tt, mm, ang=math.pi / 2)
        if cheminee:
            for x in (-.4, .4):
                m.boite((x, .1, base + corps), .07, .1, (1 - corps) + .09, mat("brique_chem", (150, 80, 60)))
        return m.objet(col)

    out["maison"] = [maison("maison_%d" % i, murs[i], toits[(i * 5 + 1) % len(toits)], galerie=i % 2 == 0) for i in range(7)]
    out["brique"] = [maison("brique_%d" % i, c, toits[(i + 1) % 3], corps=.74, galerie=True) for i, c in
                     enumerate([(172, 88, 66), (186, 108, 80), (150, 80, 70)])]
    out["commerce"] = [maison("commerce_%d" % i, c, (92, 96, 108), corps=.76, galerie=True) for i, c in
                       enumerate([(230, 214, 176), (208, 172, 138)])]
    out["shotgun"] = [maison("shotgun_%d" % i, c, toits[i % 3], corps=.64, galerie=True) for i, c in
                      enumerate([(208, 222, 214), (238, 206, 168), (222, 186, 190), (236, 232, 208)])]
    out["cabane"] = [maison("cabane_%d" % i, c, t, corps=.52) for i, (c, t) in
                     enumerate([((136, 98, 68), (98, 74, 60)), ((112, 84, 62), (84, 88, 86))])]
    out["grange"] = [maison("grange_%d" % i, c, t, corps=.55, cheminee=False) for i, (c, t) in
                     enumerate([((168, 58, 46), (96, 92, 94)), ((158, 120, 82), (130, 84, 62))])]
    out["entrepot"] = [maison("entrepot_%d" % i, c, t, corps=.7, cheminee=False) for i, (c, t) in
                       enumerate([((166, 104, 80), (102, 104, 112)), ((182, 166, 140), (120, 92, 76))])]
    out["pilotis"] = [maison("pilotis_%d" % i, c, t, corps=.52, galerie=True, pilotis=True) for i, (c, t) in
                      enumerate([((150, 164, 150), (130, 84, 62)), ((176, 140, 108), (98, 96, 100))])]
    out["flottante"] = [maison("flottante_%d" % i, c, t, corps=.55, flottant=True) for i, (c, t) in
                        enumerate([((134, 172, 176), (168, 92, 66)), ((204, 170, 126), (96, 110, 118))])]
    # manoirs blancs à colonnes
    mans = []
    for i, (c, t) in enumerate([((246, 242, 232), (98, 100, 112)), ((236, 222, 190), (120, 82, 68)),
                                ((220, 228, 232), (86, 104, 96)), ((244, 214, 204), (104, 92, 96))]):
        m = M("manoir_%d" % i)
        mm = mat("mur_%d_%d_%d" % c, c, rug=0.7)
        tt = mat("toit_%d_%d_%d" % t, t, rug=0.6, var=0.1)
        blanc = mat("colonne", (250, 248, 240), rug=0.6)
        m.boite((0, .06, 0), .9, .82, .68, mm)
        m.toit((0, .06, .68), 1.02, 1.02, .34, tt, mm)
        for x in (-.46, -.28, -.09, .09, .28, .46):
            m.boite((x, -.52, 0), .04, .04, .66, blanc)
        m.boite((0, -.45, .64), 1.0, .2, .06, blanc)
        m.boite((0, -.45, .32), .98, .18, .025, blanc)
        for x in (-.3, -.1, .1, .3):
            for z in (.08, .42):
                m.boite((x, -.36, z), .08, .02, .18, mat("baies", (60, 62, 70), rug=0.3))
        m.boite((0, .06, .9), .22, .22, .1, blanc)
        m.toit((0, .06, 1.0), .24, .24, .08, tt)
        mans.append(m.objet(col))
    out["manoir"] = mans
    tentes = []
    for i, c in enumerate([(232, 216, 178), (196, 176, 136)]):
        m = M("tente_%d" % i)
        m.toit((0, 0, .03), 1.0, 1.0, .95, mat("toile_%d" % i, c))
        tentes.append(m.objet(col))
    out["tente"] = tentes
    out.update(batiments_1920(col))
    return out


def batiments_1920(col):
    """Zone industrielle et faubourgs : mêmes objets unité (1 x 1 x 1 au faîte), x le long de l'axe long."""
    brique = mat("ind_brique", (150, 82, 64), rug=0.85, var=0.1)
    brique2 = mat("ind_brique_sombre", (112, 66, 56), rug=0.85, var=0.1)
    tole = mat("ind_tole", (116, 110, 108), rug=0.45, var=0.12, metal=0.25)
    rouille = mat("ind_rouille", (138, 88, 62), rug=0.6, var=0.18)
    bois = mat("ind_bois", (126, 100, 76), rug=0.9, var=0.12)
    noir = mat("ind_fer", (48, 46, 48), rug=0.45, metal=0.45)
    baie = mat("ind_baies", (50, 56, 66), rug=0.2, spec=0.6)
    allume = mat("ind_baies_allumees", (255, 186, 100), rug=0.3, emis=NUIT) if NUIT else baie
    blanc = mat("eglise_bois_blanc", (238, 234, 222), rug=0.75)
    ardoise = mat("eglise_toit", (92, 92, 104), rug=0.6, var=0.1)
    out = {}
    hangars = []
    for i, (mur, toit) in enumerate(((bois, tole), (tole, rouille), (bois, rouille))):
        m = M("hangar_%d" % i)
        m.boite((0, 0, 0), 1.0, 1.0, .62, mur)
        m.toit((0, 0, .62), 1.0, 1.0, .38, toit, mur)
        for x in (-.34, -.11, .12, .35):
            for y in (-.506, .506):
                m.boite((x, y, 0), .13, .012, .42, noir)
        hangars.append(m.objet(col))
    out["hangar"] = hangars
    usines = []
    for i, mur in enumerate((brique, brique2)):
        m = M("usine_%d" % i)
        m.boite((0, 0, 0), 1.0, 1.0, .84, mur)
        m.boite((0, 0, .84), 1.02, 1.02, .035, noir)
        for e in range(4):
            for k in range(11):
                x = -.45 + k * .09
                for y in (-.503, .503):
                    m.boite((x, y, .07 + e * .19), .04, .008, .11, allume if R.random() < 0.3 else baie)
            for k in range(5):
                for x in (-.503, .503):
                    m.boite((x, -.36 + k * .18, .07 + e * .19), .008, .07, .11, baie)
        for k in range(5):
            m.toit((-.4 + k * .2, 0, .87), .17, .8, .13, tole, mur, ang=0.0)
        usines.append(m.objet(col))
    out["usine"] = usines
    m = M("cheminee")
    m.cone((0, 0, 0), .5, .33, 1.0, 12, brique)
    m.cone((0, 0, .93), .4, .4, .05, 12, brique2)
    m.cone((0, 0, 1.0), .27, .27, .006, 12, noir, fond=True)
    out["cheminee"] = [m.objet(col)]
    m = M("chateau_eau")
    for x in (-.3, .3):
        for y in (-.3, .3):
            m.tige((x * 1.25, y * 1.25, 0), (x, y, .64), .035, noir, n=5)
    for z in (.22, .44):
        for a_, b_ in (((-.34, -.34), (.34, -.34)), ((.34, -.34), (.34, .34)), ((.34, .34), (-.34, .34)), ((-.34, .34), (-.34, -.34))):
            m.tige((a_[0], a_[1], z), (b_[0], b_[1], z), .018, noir, n=4)
    m.cone((0, 0, .62), .47, .47, .25, 14, bois, fond=True)
    for z in (.66, .74, .83):
        m.cone((0, 0, z), .483, .483, .016, 14, noir)
    m.cone((0, 0, .87), .52, .02, .13, 14, rouille)
    out["chateau_eau"] = [m.objet(col)]
    m = M("grue")
    m.boite((0, 0, 0), .8, .8, .08, noir)
    m.tige((0, 0, .08), (0, 0, .72), .07, noir, n=6)
    m.boite((0, .14, .45), .5, .55, .2, rouille)
    m.boite((0, .14, .65), .56, .62, .025, noir)
    m.tige((0, -.1, .5), (0, -1.7, 1.0), .045, noir, n=5, r2=.025)
    m.tige((0, 0, .9), (0, -1.7, 1.0), .012, noir, n=4)
    m.tige((0, 0, .72), (0, 0, .9), .03, noir, n=4)
    m.tige((0, -1.68, 1.0), (0, -1.68, .35), .008, noir, n=4)
    out["grue"] = [m.objet(col)]
    eglises = []
    for i, toit in enumerate((ardoise, rouille)):
        m = M("eglise_bois_%d" % i)
        m.boite((.08, 0, 0), .84, .86, .34, blanc)
        m.toit((.08, 0, .34), .84, .86, .2, toit, blanc)
        for k in range(4):
            for y in (-.433, .433):
                m.boite((-.18 + k * .18, y, .09), .05, .008, .18, baie)
        m.boite((-.4, 0, 0), .2, .42, .66, blanc)
        m.boite((-.4, 0, .52), .21, .44, .09, baie)
        m.boite((-.4, 0, .66), .23, .46, .02, blanc)
        m.cone((-.4, 0, .68), .14, .004, .32, 4, toit, tourne=math.pi / 4)
        eglises.append(m.objet(col))
    out["eglise_bois"] = eglises
    m = M("ecole")
    m.boite((0, 0, 0), 1.0, 1.0, .66, brique)
    m.toit((0, 0, .66), 1.0, 1.0, .2, ardoise, brique)
    for e in range(2):
        for k in range(10):
            for y in (-.505, .505):
                m.boite((-.45 + k * .1, y, .08 + e * .3), .055, .012, .18, baie)
    m.boite((0, -.52, 0), .16, .06, .7, blanc)
    m.boite((0, 0, .78), .1, .24, .13, blanc)
    m.cone((0, 0, .91), .09, .004, .09, 4, ardoise, tourne=math.pi / 4)
    out["ecole"] = [m.objet(col)]
    coques = []
    for i, bordage in enumerate((bois, rouille)):
        m = M("coque_%d" % i)
        profil = [(-.5, .12), (-.3, .42), (0, .5), (.28, .45), (.5, .03)]
        v, f = [], []
        for x, y in profil:
            v += [(x, -y, .8), (x, -y * .55, .25), (x, 0, .12), (x, y * .55, .25), (x, y, .8)]
        for k in range(len(profil) - 1):
            a_ = k * 5
            f += [(a_ + j, a_ + j + 1, a_ + j + 6, a_ + j + 5) for j in range(4)]
        m.faces(v, f, bordage)
        for k in range(9):                                       # ber et étais
            x = -.4 + k * .1
            m.boite((x, 0, 0), .03, .5, .13, noir)
            for y in (-.62, .62):
                m.tige((x, y, 0), (x, y * .72, .5), .012, bois, n=4)
        for k in range(11):                                      # membrures encore nues
            x = -.45 + k * .09
            if i == 0 and x > 0:
                m.tige((x, -.45, .8), (x, -.45, 1.0), .012, bois, n=4)
                m.tige((x, .45, .8), (x, .45, 1.0), .012, bois, n=4)
        coques.append(m.objet(col))
    out["coque"] = coques
    return out


def fumee(col):
    """Panache d'une cheminée : bouffées qui montent en dérivant vers le nord-ouest (vent de sud-est)."""
    m = M("fumee")
    gris = bpy.data.materials.new("fumee_charbon")
    gris.use_nodes = True
    p = gris.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (0.11, 0.10, 0.095, 1)
    p.inputs["Roughness"].default_value = 1.0
    p.inputs["Alpha"].default_value = 0.22
    for k in range(9):
        r = 3.0 + k * 2.1
        m.boule((-k * 9.0, k * 6.0, 3 + k * 5.0 - k * k * 0.22), r, r, r * 0.8, gris, sub=2, bosse=0.45, graine=60 + k)
    return m.objet(col)


# ------------------------------------------------------------------ monuments des hauts lieux
def cathedrale(col):
    m = M("cathedrale")
    mur = mat("cath_mur", (238, 232, 218), rug=0.7)
    toit = mat("cath_toit", (74, 80, 98), rug=0.5)
    sombre = mat("baies", (60, 62, 70), rug=0.3)
    m.boite((0, 22, 0), 30, 70, 24, mur)
    m.toit((0, 22, 24), 70, 30, 13, toit, mur, ang=math.pi / 2)
    m.boite((0, -15, 0), 34, 8, 30, mur)
    for x, h, r in ((0, 44, 6.0), (-15.5, 36, 5.0), (15.5, 36, 5.0)):
        m.boite((x, -15, 0), r * 1.7, r * 1.7, h, mur)
        m.boite((x, -15, h), r * 1.35, r * 1.35, 5, mur)
        m.cone((x, -15, h + 5), r * 1.0, 0, 26 if x == 0 else 21, 8, toit)
        m.boite((x, -15 - r * 0.86, h - 12), r * .5, 1.0, 7, sombre)
    m.boite((0, -19.5, 0), 7, 2, 13, sombre)
    m.tige((0, -15, 75), (0, -15, 82), 0.5, mat("or", (240, 196, 90), metal=1.0, rug=0.3))
    for x in (-44, 44):                                     # Cabildo et Presbytère
        m.boite((x, 2, 0), 46, 26, 17, mat("cabildo", (214, 196, 168)))
        m.toit((x, 2, 17), 46, 26, 9, toit, mat("cabildo", (214, 196, 168)))
        for k in range(-3, 4):
            m.boite((x + k * 6.4, -11.3, 2), 3.4, 1, 6, sombre)
    return m.objet(col)


def phare(col):
    m = M("phare")
    blanc = mat("phare_blanc", (248, 246, 240), rug=0.6)
    rouge = mat("phare_rouge", (190, 48, 38), rug=0.6)
    r, z = 9.0, 0.0
    m.cone((0, 0, -2), 15, 13, 5, 10, mat("pierre", (168, 160, 146)))
    for i in range(6):
        m.cone((0, 0, 3 + i * 11), r - i * 0.75, r - (i + 1) * 0.75, 11, 12, blanc if i % 2 == 0 else rouge)
    z = 69
    m.cone((0, 0, z), 7.0, 7.0, 1.5, 12, blanc)
    m.cone((0, 0, z + 1.5), 3.6, 3.6, 7, 10, mat("lanterne", (255, 214, 130), emis=14.0))
    m.cone((0, 0, z + 8.5), 5.0, 0, 6, 10, rouge)
    m.boite((22, 6, 0), 20, 12, 8, blanc)
    m.toit((22, 6, 8), 20, 12, 5, rouge, blanc)
    return m.objet(col)


def mat_strates(nom, couleurs, pas, rug=0.9):
    """Roche en bancs horizontaux : la couleur suit l'altitude, avec un grain."""
    if nom in _MATS:
        return _MATS[nom]
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    p = nt.nodes.new("ShaderNodeBsdfPrincipled")
    geo = nt.nodes.new("ShaderNodeNewGeometry")

    def bruit(sx, sy, sz, det=4):
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1 / sx, 1 / sy, 1 / sz)
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 1.0
        nz.inputs["Detail"].default_value = det
        nt.links.new(geo.outputs["Position"], mp.inputs["Vector"])
        nt.links.new(mp.outputs[0], nz.inputs["Vector"])
        return nz.outputs["Fac"]

    rampe = nt.nodes.new("ShaderNodeValToRGB")
    e = rampe.color_ramp.elements
    rampe.color_ramp.interpolation = "CONSTANT"
    n = len(couleurs)
    e[0].position, e[0].color = 0.0, lin(couleurs[0])
    e[1].position, e[1].color = 1.0 / n, lin(couleurs[1])
    for i in range(2, n):
        k = e.new(i / n)
        k.color = lin(couleurs[i])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.3
    mr.inputs["From Max"].default_value = 0.7
    nt.links.new(bruit(pas * 14, pas * 14, pas * 2.2, 5), mr.inputs["Value"])
    nt.links.new(mr.outputs[0], rampe.inputs["Fac"])
    hsv = nt.nodes.new("ShaderNodeHueSaturation")
    nt.links.new(rampe.outputs["Color"], hsv.inputs["Color"])
    mr2 = nt.nodes.new("ShaderNodeMapRange")
    mr2.inputs["From Min"].default_value = 0.3
    mr2.inputs["From Max"].default_value = 0.7
    mr2.inputs["To Min"].default_value = 0.7
    mr2.inputs["To Max"].default_value = 1.3
    nt.links.new(bruit(3, 3, 3), mr2.inputs["Value"])
    nt.links.new(mr2.outputs[0], hsv.inputs["Value"])
    nt.links.new(hsv.outputs["Color"], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = rug
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 2.5
    bump.inputs["Strength"].default_value = 0.8
    nt.links.new(bruit(6, 6, 3, 5), bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], p.inputs["Normal"])
    nt.links.new(p.outputs["BSDF"], out.inputs["Surface"])
    _MATS[nom] = m
    return m


def arche_fine(col):
    m = M("arche")
    k_ = mat_strates("arche_strates", [(150, 62, 38), (190, 92, 50), (216, 134, 74), (168, 72, 44), (232, 168, 104),
                                       (176, 80, 46), (124, 50, 34), (204, 108, 58)], 7.0)
    R1, ep, n, sec = 62.0, 17.0, 120, 36
    anneaux = []
    for i in range(n + 1):
        a = -0.08 + (math.pi + 0.16) * i / n
        e = ep * (0.7 + 0.85 * abs(math.cos(a)) ** 2.2)
        ligne = []
        for k in range(sec):
            b = 2 * math.pi * k / sec
            cb, sb = math.cos(b), math.sin(b)
            q = Vector((math.cos(a) * R1 * 0.055, b * 0.9, math.sin(a) * R1 * 0.055))
            bosse = 1 + 0.34 * noise.noise(q) + 0.14 * noise.noise(q * 3.1)
            rr = R1 + math.copysign(abs(cb) ** 0.7, cb) * e * 0.6 * bosse
            z = math.sin(a) * rr * 1.08
            banc = 1 + 0.07 * (1 if noise.noise(Vector((0.3, 0.7, z * 0.22))) > 0 else -1)
            ligne.append((math.cos(a) * rr, math.copysign(abs(sb) ** 0.7, sb) * e * 0.52 * bosse * banc, z))
        anneaux.append(ligne)
    for i in range(n):
        v = anneaux[i] + anneaux[i + 1]
        m.faces(v, [(k, k + sec, (k + 1) % sec + sec, (k + 1) % sec) for k in range(sec)], k_)
    for s_ in (-1, 1):
        for j in range(26):
            x = s_ * (R1 + 2 + R.uniform(-16, 26))
            y = R.uniform(-30, 30)
            r_ = R.uniform(2.5, 11) * (1.4 if j < 4 else 1.0)
            m.boule((x, y, r_ * 0.25), r_, r_ * R.uniform(.7, 1), r_ * .65, k_, sub=2, bosse=0.45, graine=j)
    return m.objet(col)


def arche(col):
    """Grande arche de pierre rouge, en strates."""
    if FIN:
        return arche_fine(col)
    m = M("arche")
    teintes = [mat("arche_%d" % i, c, var=0.0) for i, c in enumerate(((168, 72, 42), (192, 96, 52), (214, 132, 72), (146, 58, 38)))]
    R1, ep = 62.0, 17.0
    n = 30
    sec = 7
    anneaux = []
    for i in range(n + 1):
        a = -0.06 + (math.pi + 0.12) * i / n
        e = ep * (0.72 + 0.7 * abs(math.cos(a)) ** 1.6) * (1 + 0.16 * noise.noise(Vector((i * 0.31, 0.5, 0.2))) * 2)
        ligne = []
        for k in range(sec):
            b = 2 * math.pi * k / sec + 0.4
            rr = R1 + math.cos(b) * e * 0.62 * (1 + 0.3 * noise.noise(Vector((i * 0.7, k * 1.3, 0))) * 2)
            ligne.append((math.cos(a) * rr, math.sin(b) * e * 0.5, math.sin(a) * rr * 1.08))
        anneaux.append(ligne)
    for i in range(n):
        v = anneaux[i] + anneaux[i + 1]
        for k in range(sec):
            zmoy = (v[k][2] + v[(k + 1) % sec][2]) / 2
            m.faces(v, [(k, k + sec, (k + 1) % sec + sec, (k + 1) % sec)], teintes[int(zmoy / 13 + 40) % 4])
    for s in (-1, 1):
        for j in range(5):
            m.boule((s * (R1 + 6 + R.uniform(-8, 14)), R.uniform(-20, 20), 3), 14 - j * 1.6, 12 - j, 10 - j, teintes[j % 4],
                    bosse=0.4, graine=j)
    return m.objet(col)


def arbre_creux_fin(col):
    m = M("arbre_creux")
    bois = mat("ecorce_geante", (164, 84, 50), rug=0.95, var=0.0)
    fonce = mat("ecorce_sombre", (112, 56, 36), rug=0.95)
    dedans = mat("creux_bois", (70, 38, 24), rug=1.0)
    lueur = mat("creux_lueur", (255, 196, 110), emis=2.2)
    f = mat("f_geant", (62, 118, 48), var=0.0)
    f2 = mat("f_geant2", (112, 150, 52), var=0.0)
    # fût cannelé, percé à la base d'un passage
    n, niveaux = 96, 70

    def rayon(z, a):
        base = 20.0 * max(0.0, 1 - z / 30) ** 2
        r_ = 13.5 * (1 - z / 205) + base * (0.55 + 0.45 * max(0, math.cos(a * 7)) ** 2)
        return r_ * (1 + 0.055 * math.sin(a * 29 + z * 0.05) + 0.09 * noise.noise(Vector((a * 4, z * 0.06, 1.3))))

    zs = [-3 + 170 * (i / niveaux) ** 1.55 for i in range(niveaux + 1)]

    def trou(z, a):
        larg = 6.8 * math.sqrt(max(0.0, 1 - max(z - 6, 0) / 17.0))
        return z < 23 and abs(math.cos(a)) * rayon(z, a) < larg * (1 + 0.12 * math.sin(z * 0.9))

    pts = []
    for z in zs:
        for k in range(n):
            a = 2 * math.pi * k / n
            r_ = rayon(z, a)
            pts.append((math.cos(a) * r_, math.sin(a) * r_, z))
    vs = [m.bm.verts.new(p) for p in pts]
    for i in range(niveaux):
        for k in range(n):
            a = 2 * math.pi * (k + 0.5) / n
            zm = (zs[i] + zs[i + 1]) / 2
            if trou(zm, a):
                continue
            fa = m.bm.faces.new([vs[i * n + k], vs[i * n + (k + 1) % n], vs[(i + 1) * n + (k + 1) % n], vs[(i + 1) * n + k]])
            fa.material_index = m._m(fonce if math.sin(a * 29 + zm * 0.05) < -0.45 else bois)
            fa.smooth = False
    # parois du passage
    for x0 in (-6.6, 6.6):
        for i in range(18):
            za, zb = -2 + i * 1.45, -2 + (i + 1) * 1.45
            xa = x0 * math.sqrt(max(0.02, 1 - max(za - 6, 0) / 18.0))
            xb = x0 * math.sqrt(max(0.02, 1 - max(zb - 6, 0) / 18.0))
            y1, y2 = rayon(za, math.pi / 2) * 0.93, rayon(zb, math.pi / 2) * 0.93
            m.faces([(xa, -y1, za), (xa, y1, za), (xb, y2, zb), (xb, -y2, zb)], [(0, 1, 2, 3)], dedans)
    m.faces([(-6.0, 6, -1), (6.0, 6, -1), (4, 6, 15), (-4, 6, 15)], [(0, 1, 2, 3)], lueur)
    # racines
    for k in range(13):
        a = k * 2 * math.pi / 13 + 0.2
        if abs(math.cos(a)) < 0.35:
            continue
        c, sn = math.cos(a), math.sin(a)
        L = R.uniform(34, 52)
        m.tube([(c * 18, sn * 18, 11), (c * 27, sn * 27, 3.5), (c * L, sn * L, -0.5), (c * (L + 9), sn * (L + 9), -4)],
               [5.0, 3.2, 1.6, .5], bois, n=8, bosse=0.25, graine=k)
    # charpentières et bouquets
    for i in range(30):
        z = 66 + i * 3.6 + R.uniform(-3, 3)
        a = i * 2.39996
        L = (36 - i * 0.82) * R.uniform(.75, 1.15)
        c, sn = math.cos(a), math.sin(a)
        r0 = rayon(min(z, 168), a) * 0.6
        bout = (c * L, sn * L, z + 3 + R.uniform(-2, 4))
        m.tube([(c * r0, sn * r0, z - 6), (c * L * 0.55, sn * L * 0.55, z - 1), bout], [2.4, 1.3, .4], bois, n=6, bosse=0.2,
               graine=i)
        for t, e_ in ((1.0, 1.0), (0.68, 0.8)):
            rr = (11.5 - i * 0.2) * e_
            m.feuilles((bout[0] * t, bout[1] * t, bout[2] + (1 - t) * -3), rr, rr, rr * 0.36, f if (i + int(t)) % 2 else f2, 1.15)
    m.feuilles((0, 0, 173), 11, 11, 12, f, 1.1)
    m.feuilles((0, 0, 184), 6, 6, 8, f2, 0.9)
    return m.objet(col)


def arbre_creux(col):
    """Le séquoia géant au tronc percé."""
    if FIN:
        return arbre_creux_fin(col)
    m = M("arbre_creux")
    bois = mat("tronc_sequoia_geant", (158, 80, 48), rug=0.9)
    noir = mat("creux", (26, 16, 12))
    f = mat("f_geant", (44, 94, 44), var=0.0)
    f2 = mat("f_geant2", (86, 124, 46), var=0.0)
    m.cone((0, 0, -3), 24, 14, 26, 12, bois, dent=0.16)
    m.cone((0, 0, 23), 14, 7, 80, 10, bois, dent=0.05)
    m.cone((0, 0, 103), 7, 1.5, 62, 8, bois)
    for dy in (-1, 1):
        m.faces([(x, dy * 21.5 - dy * z * 0.3, z) for x, z in ((-7, -1), (7, -1), (7, 13), (0, 21), (-7, 13))],
                [(0, 1, 2, 3, 4)], noir)
    for i in range(10):
        an = i * 2.4
        z = 70 + i * 9.5
        r = 34 - i * 2.2
        x, y = math.cos(an) * r * 0.5, math.sin(an) * r * 0.5
        m.tige((0, 0, z - 8), (x, y, z), 3.0, bois, r2=1.0)
        m.boule((x, y, z + 2), r * 0.82, r * 0.82, r * 0.34, f if i % 2 else f2, sub=2, bosse=0.3, graine=i)
    m.boule((0, 0, 172), 15, 15, 15, f, sub=2, bosse=0.3, graine=20)
    return m.objet(col)


def chene_monarques(col):
    m = M("chene_monarques")
    tronc = mat("tronc", (92, 66, 46))
    f = mat("f_monarque", (62, 108, 40))
    f2 = mat("f_monarque2", (102, 134, 46))
    pap = mat("papillon", (255, 132, 10), emis=0.9, var=0.2, teinte_var=0.015)
    m.cone((0, 0, 0), 9, 5, 24, 8, tronc, dent=0.15)
    for i in range(9):
        an = i * 0.78
        rr = 0 if i == 0 else 28
        x, y, z = math.cos(an) * rr, math.sin(an) * rr, 50 if i == 0 else 36 + R.uniform(-3, 7)
        m.tige((0, 0, 18), (x * .8, y * .8, z - 6), 3, tronc, r2=1)
        m.boule((x, y, z), 30 if i == 0 else 20, 30 if i == 0 else 20, 20 if i == 0 else 13, f if i % 2 == 0 else f2, sub=2,
                bosse=0.28, graine=i)
    for i in range(520):
        d = Vector((R.gauss(0, 1), R.gauss(0, 1), abs(R.gauss(0, .7)))).normalized()
        rr = R.uniform(1.0, 1.75)
        p = Vector((d.x * 50 * rr, d.y * 50 * rr, 34 + d.z * 42 * rr + R.uniform(-8, 8)))
        a = R.uniform(0, 6.28)
        u = Vector((math.cos(a), math.sin(a), 0.3)) * 2.6
        w = Vector((-math.sin(a), math.cos(a), 0)) * 2.2
        m.faces([tuple(p), tuple(p + u + w), tuple(p + u * .3), tuple(p + u - w)], [(0, 1, 2), (0, 2, 3)], pap)
    return m.objet(col)


def grotte_fine(col):
    m = M("grotte_glace")
    g = mat("glace_bleue", (84, 182, 236), rug=0.08, spec=1.0, emis=0.22)
    g2 = mat("glace_claire", (196, 234, 252), rug=0.18, spec=0.8, emis=0.08)
    fond = mat("fond_glace", (14, 92, 168), rug=0.1, emis=1.5)
    for voile in range(3):                               # voûtes emboîtées, de plus en plus petites
        rx, rz, y0 = 46 - voile * 9, 36 - voile * 8, voile * 13
        nu, nv = 90, 22
        v = []
        for i in range(nu + 1):
            a = -0.06 + (math.pi + 0.12) * i / nu
            for j in range(nv + 1):
                t = j / nv
                q = Vector((i * 0.13, j * 0.28 + voile * 7, 0.5))
                k = 1 + 0.2 * noise.noise(q) + 0.09 * noise.noise(q * 3.7) - 0.06 * abs(noise.noise(q * 9))
                ep = 1.0 + 0.42 * math.sin(math.pi * t)
                v.append((math.cos(a) * rx * k * ep, y0 - 9 + 18 * t + 3 * noise.noise(q * 2.3), math.sin(a) * rz * k * ep - 2))
        for i in range(nu):
            f_ = []
            for j in range(nv):
                q0 = i * (nv + 1) + j
                f_.append((q0, q0 + nv + 1, q0 + nv + 2, q0 + 1))
            for j, quad in enumerate(f_):
                vals = noise.noise(Vector((i * 0.16, j * 0.35 + voile * 5.0, 2.2)))
                m.faces([v[x] for x in quad], [(0, 1, 2, 3)], g2 if vals > 0.2 else g)
        for i in range(60):                              # stalactites
            a = R.uniform(0.12, math.pi - 0.12)
            x, z = math.cos(a) * rx * 1.02, math.sin(a) * rz * 1.02 - 2
            m.cone((x, y0 - 9 + R.uniform(-2, 4), z), R.uniform(.4, 1.3), 0, -R.uniform(3, 11) * math.sin(a), 6,
                   g2 if i % 2 else g)
    m.boule((0, 40, 4), 26, 6, 20, fond, sub=3, bosse=0.12)
    neige_ = mat("neige_grotte", (236, 240, 252), rug=0.6, var=0.0)
    roc = mat("roche_grotte", (156, 170, 200), rug=0.8, var=0.1)
    for i in range(46):                                  # le glacier et la roche qui coiffent la voûte
        a = R.uniform(-0.05, math.pi + 0.05)
        k = R.uniform(1.12, 1.45)
        x, z = math.cos(a) * 48 * k, math.sin(a) * 36 * k - 2
        y = R.uniform(2, 34)
        rr = R.uniform(8, 17)
        m.boule((x, y, z), rr, rr * R.uniform(.7, 1.1), rr * R.uniform(.55, .85), (roc, neige_, neige_, g2)[i % 4], sub=2,
                bosse=0.42, graine=i * 3)
        if i % 4 < 2 and math.sin(a) > 0.5:
            m.boule((x, y - 2, z + rr * .55), rr * .75, rr * .7, rr * .28, neige_, sub=2, bosse=0.3, graine=i)
    for i in range(46):
        a = R.uniform(0, 6.28)
        x, y = math.cos(a) * R.uniform(40, 82), math.sin(a) * R.uniform(20, 46) - 8
        if abs(x) < 26 and y < 0:
            continue
        h_ = R.uniform(3, 17)
        m.tube([(x, y, -4), (x + R.uniform(-3, 3), y, h_ * .6), (x + R.uniform(-6, 6), y + R.uniform(-3, 3), h_)],
               [R.uniform(2, 5), R.uniform(1, 3), .1], g if i % 3 else g2, n=5, bosse=0.3, graine=i, ferme=False)
    return m.objet(col)


def grotte_glace(col):
    if FIN:
        return grotte_fine(col)
    m = M("grotte_glace")
    g = mat("glace_bleue", (96, 196, 240), rug=0.12, spec=0.8, emis=0.35)
    g2 = mat("glace_claire", (206, 238, 252), rug=0.2, spec=0.7, emis=0.12)
    for i in range(16):
        a = math.pi * i / 15
        x, z = math.cos(a) * 42, math.sin(a) * 34
        m.boule((x, 0, z), 13 + R.uniform(-3, 4), 24, 11 + R.uniform(-2, 4), g if i % 3 else g2, bosse=0.35, graine=i)
    m.boule((0, 22, 8), 40, 12, 30, mat("fond_glace", (18, 76, 128), emis=0.5), sub=2, bosse=0.2)
    for i in range(22):
        x = R.uniform(-60, 60)
        m.cone((x, R.uniform(-30, -12) if abs(x) > 28 else R.uniform(14, 40), -3), R.uniform(3, 8), 0, R.uniform(14, 46), 5,
               g if i % 2 else g2, dent=0.3)
    return m.objet(col)


def plantation(col):
    """Maison de plantation : double galerie à colonnes, grand toit, lucarnes (unité 1 x 1 x 1, façade vers -y)."""
    m = M("plantation")
    mm = mat("plant_mur", (244, 236, 214), rug=0.75)
    tt = mat("plant_toit", (92, 98, 116), rug=0.5, var=0.12)
    blanc = mat("colonne", (250, 248, 240), rug=0.55)
    sombre = mat("baies", (44, 48, 58), rug=0.15, spec=0.6)
    lum = mat("plant_lumiere", (255, 196, 116), emis=2.5)
    volet = mat("plant_volet", (52, 90, 68))
    brique = mat("plant_brique", (164, 92, 70))
    m.boite((0, 0, 0), .98, 1.0, .07, brique)
    m.boite((0, .1, .07), .78, .64, .58, mm)
    for e, z in enumerate((.09, .37)):
        for y in (-.222, .422):
            for x in (-.3, -.18, -.06, .06, .18, .3):
                m.boite((x, y, z), .055, .012, .2, lum if (e + int(x * 17)) % 3 == 0 else sombre)
                for dx in (-.042, .042):
                    m.boite((x + dx, y - .006, z), .022, .012, .2, volet)
    for x in (-.47, -.352, -.235, -.117, 0, .117, .235, .352, .47):
        for y in (-.44, .48):
            m.tige((x, y, .07), (x, y, .65), .013, blanc, n=10)
    for y in (-.23, -.02, .2):
        for x in (-.47, .47):
            m.tige((x, y, .07), (x, y, .65), .013, blanc, n=10)
    for z, ep in ((.345, .02), (.63, .045)):
        m.boite((0, .02, z), .98, .98, ep, blanc)
    for k in range(56):
        x = -.47 + k * .0171
        m.boite((x, -.455, .365), .004, .006, .075, blanc)
    m.boite((0, -.455, .44), .96, .012, .012, blanc)
    m.toit((0, .02, .675), 1.0, 1.04, .27, tt, mm)
    for x in (-.22, 0, .22):
        m.boite((x, -.36, .73), .1, .16, .1, mm)
        m.boite((x, -.445, .745), .05, .01, .065, lum if x == 0 else sombre)
        m.toit((x, -.36, .83), .13, .2, .055, tt, mm, ang=math.pi / 2)
    m.boite((0, .02, .9), .28, .2, .06, blanc)
    m.toit((0, .02, .96), .3, .22, .05, tt, blanc)
    for x in (-.34, .34):
        m.boite((x, .14, .8), .045, .07, .2, brique)
    for k in range(5):                                    # perron
        m.boite((0, -.51 - k * .022, 0), .16 + k * .012, .026, .07 - k * .014, blanc)
    return m.objet(col)


def ruines_fines(col, nom):
    """Temple englouti : colonnes cannelées brisées, arcade, tambours tombés, lierre."""
    m = M(nom)
    p = mat("ruine", (214, 200, 170), rug=0.85, var=0.1)
    p2 = mat("ruine2", (176, 164, 140), rug=0.9, var=0.14)
    lierre = mat("f_lierre", (76, 116, 48), var=0.2)

    def futs(x, y, h, r_):
        n = 20
        an = []
        for z, k in ((0, 1.08), (h * .5, 1.0), (h, .88)):
            an.append([(x + math.cos(i * 2 * math.pi / n) * r_ * k * (1.0 if i % 2 else .87),
                        y + math.sin(i * 2 * math.pi / n) * r_ * k * (1.0 if i % 2 else .87), z) for i in range(n)])
        for a_, b_ in zip(an, an[1:]):
            m.faces(a_ + b_, [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)], p)
        haut_ = [(q[0], q[1], h + R.uniform(-1.4, 1.4)) for q in an[-1]]
        m.faces(an[-1] + haut_, [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)], p2)
        m.faces(haut_, [tuple(range(n))], p2)
        m.boite((x, y, -1), r_ * 2.7, r_ * 2.7, 2.2, p2)

    for i, (lx, ly, z) in enumerate(((150, 80, -7), (136, 68, -4), (122, 56, -1.5))):     # emmarchement
        m.boite((0, 0, z), lx, ly, 3, p2 if i % 2 else p)
    entiers = {(-3, 1), (-2, 1), (-1, 1), (1, -1), (2, -1), (-3, -1)}
    for ix in range(-3, 4):
        for iy in (-1, 1):
            h = 36.0 if (ix, iy) in entiers else R.uniform(7, 27)
            futs(ix * 18, iy * 23, h, 3.4)
            if (ix, iy) in entiers:
                m.boite((ix * 18, iy * 23, h + 1), 8.6, 8.6, 2.2, p)
    for a_, b_, y in ((-3, -1, 23), (1, 2, -23)):          # architraves restées en place
        m.boite(((a_ + b_) * 9, y, 39.4), (b_ - a_) * 18 + 9, 8, 4.4, p)
        m.boite(((a_ + b_) * 9, y, 43.8), (b_ - a_) * 18 + 11, 9.6, 1.4, p2)
        for k in range(int((b_ - a_) * 5)):
            m.boite((a_ * 18 + k * 3.8, y - 4.3, 40.4), 1.6, .8, 2.6, p2)
    for k in range(17):                                    # arche du chevet
        a = math.pi * k / 16
        if k in (11, 12):
            continue
        m.boite((-70, math.cos(a) * 19, 22 + math.sin(a) * 17), 8, 5.2, 4.4, p if k % 2 else p2)
    for y in (-19, 19):
        m.boite((-70, y, -1), 9, 8, 23, p)
    for k in range(20):                                    # tambours tombés
        x, y = R.uniform(-70, 72), R.choice((-1, 1)) * R.uniform(30, 44)
        a = R.uniform(0, 3.14)
        d_ = Vector((math.cos(a), math.sin(a), 0)) * R.uniform(2.5, 7)
        m.tige(Vector((x, y, -2)) - d_, Vector((x, y, -2)) + d_, R.uniform(2.2, 3.2), p if k % 2 else p2, n=10)
    for k in range(26):                                    # lierre et buissons
        ix, iy = R.randint(-3, 3), R.choice((-1, 1))
        m.feuilles((ix * 18 + R.uniform(-2, 2), iy * 23 - 3.2, R.uniform(1, 16)), R.uniform(2, 3.6), 1.2, R.uniform(2, 7),
                   lierre, .7)
    return m.objet(col)


def ruines(col, nom, colonnes=True, fort=False):
    if FIN and not fort:
        return ruines_fines(col, nom)
    m = M(nom)
    p = mat("ruine", (206, 192, 164), var=0.0)
    p2 = mat("ruine2", (166, 154, 132))
    lierre = mat("lierre", (62, 100, 46))
    if fort:
        pts = []
        for i in range(10):
            a = i * math.pi / 5 + .2
            r = 92 if i % 2 == 0 else 60
            pts.append((math.cos(a) * r, math.sin(a) * r))
        for i in range(10):
            (x1, y1), (x2, y2) = pts[i], pts[(i + 1) % 10]
            L = math.hypot(x2 - x1, y2 - y1)
            n = int(L / 11)
            for k in range(n):
                t = (k + .5) / n
                h = 17 + R.uniform(-9, 3) if i not in (3, 7) else R.uniform(1, 10)
                m.boite((x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, -3), L / n * 1.04, 8, h + 3, p if k % 2 else p2,
                        ang=math.atan2(y2 - y1, x2 - x1))
                if R.random() < 0.18:
                    m.boule((x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, h), 7, 7, 5, lierre, bosse=0.4, graine=k)
        m.boite((0, 0, -2), 34, 30, 32, p2)
        for x, y in ((-15, -13), (15, -13), (15, 13), (-15, 13)):
            m.boite((x, y, 30), 7, 7, 8 + R.uniform(-6, 8), p)
    else:
        for x in range(-3, 4):
            for y in (-1, 1):
                h = R.uniform(14, 34)
                m.cone((x * 17, y * 22, 0), 4.0, 3.2, h, 10, p)
                m.boite((x * 17, y * 22, h), 9, 9, 3, p2)
                if h > 28 and x < 3:
                    m.boite((x * 17 + 8.5, y * 22, h + 3), 22, 7, 5, p)
        m.boite((0, 0, -4), 132, 62, 6, p2)
        m.boite((-62, 0, 0), 8, 48, 24, p)
        m.boite((-62, 0, 24), 9, 30, 10, p2)
        for i in range(14):
            m.boule((R.uniform(-70, 70), R.uniform(-34, 34), 2), 6, 5, 4, p2 if i % 2 else lierre, bosse=0.45, graine=i)
    return m.objet(col)


def eglise(col):
    m = M("eglise")
    blanc = mat("eglise_blanc", (246, 242, 232))
    toit = mat("eglise_toit", (120, 72, 62))
    m.boite((0, 0, 0), 18, 34, 14, blanc)
    m.toit((0, 0, 14), 34, 18, 9, toit, blanc, ang=math.pi / 2)
    m.boite((0, -19, 0), 9, 9, 30, blanc)
    m.cone((0, -19, 30), 6.4, 0, 24, 4, toit, tourne=math.pi / 4)
    for k in range(-3, 4):
        m.boite((k * 6, 8, -4), 2, 2, 5, mat("bois_clair", (150, 118, 86)))
    return m.objet(col)


def mine(col):
    m = M("chevalement")
    bois = mat("bois_mine", (122, 86, 58))
    for x in (-9, 9):
        for y in (-7, 7):
            m.tige((x, y, 0), (x * .35, y * .35, 38), 1.4, bois)
    for z in (12, 25, 37):
        k = 1 - z / 58
        m.boite((0, 0, z), 18 * k + 3, 14 * k + 3, 1.6, bois)
    m.boite((0, 0, 39), 12, 8, 2, bois)
    m.boite((26, 4, 0), 22, 14, 12, mat("tole", (150, 104, 82), rug=0.5))
    m.toit((26, 4, 12), 22, 14, 6, mat("toit_mine", (96, 80, 76)))
    m.boule((-20, -10, 0), 14, 12, 9, mat("deblais", (188, 122, 80)), bosse=0.3)
    return m.objet(col)


def nids(col):
    m = M("nids")
    if FIN:
        paille = mat("nid", (156, 122, 72), var=0.25)
        blanc = mat("oiseau_blanc", (246, 244, 236), var=0.0)
        brun = mat("oiseau_brun", (120, 102, 86), var=0.1)
        rose = mat("oiseau_rose", (240, 138, 148), var=0.0)
        bec = mat("oiseau_bec", (236, 170, 52))
        aile = mat("oiseau_aile", (46, 42, 44))
        for i in range(150):
            a, rr = i * 2.39996, 90 * math.sqrt(i / 150)
            x, y = math.cos(a) * rr + R.uniform(-3, 3), math.sin(a) * rr + R.uniform(-3, 3)
            for k in range(14):                          # brindilles
                b = k * .449 + R.uniform(-.2, .2)
                m.tige((x + math.cos(b) * 2.4, y + math.sin(b) * 2.4, .5), (x + math.cos(b + 1.5) * 2.4,
                       y + math.sin(b + 1.5) * 2.4, R.uniform(.6, 1.3)), .22, paille, n=3)
            plume = (blanc, blanc, brun, blanc, rose)[i % 5]
            o_ = R.uniform(0, 6.28)
            ca, sa = math.cos(o_), math.sin(o_)

            def q(d_, z_, l_=0.0):
                return (x + d_ * ca - l_ * sa, y + d_ * sa + l_ * ca, z_)
            debout = i % 3 == 0
            z0 = 3.4 if debout else 1.3
            if debout:
                for l_ in (-.5, .5):
                    m.tige(q(0, .6, l_), q(0, z0, l_), .18, bec, n=3)
            m.boule(q(0, z0), 1.7, 1.1, 1.0, plume, sub=2, bosse=0.05, graine=i)
            m.faces([q(-1.2, z0 + .2), q(-3.3, z0 - .2), q(-1.2, z0 - .5)], [(0, 1, 2)], aile)
            cou = [q(1.1, z0 + .3), q(1.9, z0 + 1.4), q(1.6, z0 + 2.4)]
            m.tige(cou[0], cou[1], .36, plume, n=5)
            m.tige(cou[1], cou[2], .28, plume, n=5)
            m.boule(cou[2], .55, .48, .45, plume, bosse=0)
            m.tige(cou[2], q(3.5, z0 + 1.7), .17, bec, n=4)
        return m.objet(col)
    nid = mat("nid", (150, 118, 74))
    blanc = mat("oiseau_blanc", (250, 248, 242), emis=0.15)
    brun = mat("oiseau_brun", (112, 96, 82))
    for i in range(90):
        a, r = i * 2.39996, 88 * math.sqrt(i / 90)
        x, y = math.cos(a) * r, math.sin(a) * r
        m.cone((x, y, 0), 4.6, 3.6, 2.6, 7, nid, dent=0.2)
        m.boule((x, y, 4.4), 3.0, 2.0, 1.8, blanc if i % 4 else brun, bosse=0.05)
        m.boule((x + 2.4, y, 6.4), 1.1, 1.0, 1.0, blanc, bosse=0)
    return m.objet(col)


def vol(col, nom, n, rayon, couleur, taille=5.0, emis=0.2):
    """Un vol d'oiseaux (ailes en V)."""
    m = M(nom)
    k = mat(nom, couleur, emis=emis)
    for i in range(n):
        p = Vector((R.gauss(0, rayon), R.gauss(0, rayon * .6), R.gauss(0, rayon * .18)))
        s = taille * R.uniform(.7, 1.2)
        m.faces([(p.x, p.y, p.z), (p.x - s, p.y - s * .5, p.z + s * .35), (p.x - s * .25, p.y - s * .1, p.z),
                 (p.x + s, p.y - s * .5, p.z + s * .35), (p.x + s * .25, p.y - s * .1, p.z)],
                [(0, 1, 2), (0, 4, 3)], k)
        m.boite((p.x, p.y, p.z - s * .08), s * .16, s * .55, s * .14, k)
    return m.objet(col)


def vapeur_fine(col):
    """Vasques de travertin en escalier, bords festonnés, stalactites de calcaire."""
    m = M("sources")
    calc = mat("travertin", (240, 212, 170), rug=0.45, var=0.1)
    calc2 = mat("travertin2", (214, 150, 96), rug=0.6, var=0.12)
    eau = mat("eau_chaude", (30, 196, 190), rug=0.06, spec=0.8, emis=0.18)
    rng = random.Random(41)
    vasques = []
    for rang in range(5):
        for k in range(2 + rang):
            r_ = rng.uniform(7, 13) * (1.15 - rang * 0.05)
            x = (k - (1 + rang) / 2) * 19 + rng.uniform(-4, 4)
            y = 14 - rang * 17 + rng.uniform(-4, 4)
            vasques.append((x, y, 17 - rang * 4.2 + rng.uniform(-1, 1), r_))
    n = 36
    for i, (x, y, z, r_) in enumerate(vasques):
        bord = []
        for j in range(n):
            a = 2 * math.pi * j / n
            k = 1 + 0.24 * noise.noise(Vector((math.cos(a) * 2 + i, math.sin(a) * 2, i * 0.7)))
            bord.append((x + math.cos(a) * r_ * k, y + math.sin(a) * r_ * k * 0.8))
        haut = [(px, py, z) for px, py in bord]
        milieu_ = [(x + (px - x) * 1.1, y + (py - y) * 1.1, z - 1.6) for px, py in bord]
        bas = [(x + (px - x) * 1.02, y + (py - y) * 1.02, z - 9) for px, py in bord]
        faces = [(j, (j + 1) % n, (j + 1) % n + n, j + n) for j in range(n)]
        m.faces(haut + milieu_, faces, calc)
        m.faces(milieu_ + bas, faces, calc if i % 3 else calc2)
        m.faces([(x + (px - x) * .88, y + (py - y) * .88, z - .25) for px, py in bord], [tuple(range(n))], eau)
        m.faces(haut + [(x + (px - x) * .88, y + (py - y) * .88, z - .25) for px, py in bord], faces, calc)
        for j in range(0, n, 2):                           # franges de calcaire
            px, py = bord[j]
            if py < y:
                m.cone((x + (px - x) * 1.08, y + (py - y) * 1.08, z - 1.4), rng.uniform(.3, .8), 0, -rng.uniform(1.5, 5), 5, calc)
    for i in range(34):
        x, y = rng.uniform(-62, 62), rng.uniform(-68, 26)
        if abs(x) < 46 and -58 < y < 20:
            continue
        m.boule((x, y, 1), rng.uniform(2, 5), rng.uniform(2, 4), rng.uniform(1.5, 3), calc2, sub=2, bosse=0.35, graine=i)
    return m.objet(col)


def vapeur(col):
    """Sources chaudes : vasques turquoise en terrasses."""
    if FIN:
        return vapeur_fine(col)
    m = M("sources")
    calc = mat("travertin", (244, 214, 168), rug=0.5)
    eau = mat("eau_chaude", (38, 208, 196), rug=0.08, spec=0.7, emis=0.25)
    for i, (x, y, z, r) in enumerate(((0, 0, 12, 24), (30, -14, 7, 18), (-28, -18, 6, 20), (8, -40, 2, 22),
                                      (48, -40, 0, 14), (-34, -52, 0, 15))):
        m.cone((x, y, z - 14), r * 1.35, r * 1.1, 14, 11, calc, dent=0.14)
        m.cone((x, y, z), r * 0.93, r * 0.93, 0.6, 11, eau, dent=0.1)
    return m.objet(col)


def bateau_aubes(col):
    m = M("vapeur_fleuve")
    blanc = mat("bateau_blanc", (246, 242, 230))
    rouge = mat("bateau_rouge", (178, 50, 40))
    noir = mat("bateau_noir", (40, 36, 34))
    m.faces([(-42, -9, 0), (26, -9, 0), (44, 0, 0), (26, 9, 0), (-42, 9, 0),
             (-42, -10, 5), (28, -10, 5), (48, 0, 5), (28, 10, 5), (-42, 10, 5)],
            [(0, 1, 6, 5), (1, 2, 7, 6), (2, 3, 8, 7), (3, 4, 9, 8), (4, 0, 5, 9), (5, 6, 7, 8, 9)], blanc)
    m.boite((-4, 0, 5), 60, 16, 7, blanc)
    m.boite((-6, 0, 12), 66, 18, 1, rouge)
    m.boite((-6, 0, 13), 46, 13, 6, blanc)
    m.boite((-6, 0, 19), 52, 15, 1, rouge)
    m.boite((6, 0, 20), 14, 9, 6, blanc)
    for y in (-5, 5):
        m.cone((18, y, 20), 2.2, 2.2, 18, 8, noir)
        m.cone((18, y, 37), 3.0, 3.0, 2, 8, noir)
    for k in range(14):
        a = k * math.pi / 7
        m.boite((-49 + math.cos(a) * 9, 0, 6 + math.sin(a) * 9 - 1.2), 2.4, 17, 2.4, rouge)
    for x in range(-30, 26, 8):
        for y in (-8.1, 8.1):
            m.boite((x, y, 7), 4, .5, 3.6, noir)
    return m.objet(col)


def train(col):
    """Locomotive et wagons, à poser le long de la voie : renvoie [loco, wagon]."""
    noir = mat("loco", (34, 34, 38), rug=0.45, metal=0.4)
    rouge = mat("loco_rouge", (166, 44, 34))
    bois = mat("wagon", (128, 62, 44))
    toit = mat("wagon_toit", (70, 62, 62))
    m = M("locomotive")
    m.boite((0, 0, 3), 32, 8, 2, rouge)
    m.tige((-4, 0, 9), (14, 0, 9), 4.2, noir, n=10)
    m.boite((-10, 0, 5), 10, 9.4, 11, noir)
    m.boite((-10, 0, 16), 12, 10.4, 1.4, rouge)
    m.cone((9, 0, 12), 1.6, 3.0, 8, 8, noir)
    for x in (-11, -2, 7):
        for y in (-4.4, 4.4):
            m.tige((x, y - .8, 3), (x, y + .8, 3), 3.2, noir, n=8)
    loco = m.objet(col)
    m = M("wagon")
    m.boite((0, 0, 3), 26, 8, 1.6, noir)
    m.boite((0, 0, 4.6), 25, 8.4, 8, bois)
    m.boite((0, 0, 12.6), 26, 9.2, 1.4, toit)
    for x in range(-9, 10, 6):
        m.boite((x, -4.3, 7), 3, .4, 3.4, mat("vitre_train", (250, 214, 140), emis=1.2))
    for x in (-9, 9):
        for y in (-4.2, 4.2):
            m.tige((x, y - .7, 2.4), (x, y + .7, 2.4), 2.4, noir, n=8)
    wagon = m.objet(col)
    return loco, wagon


def barque(col):
    m = M("barque")
    b = mat("barque", (132, 92, 62))
    m.faces([(-10, 0, 3), (-5, -3.4, 3), (6, -3.4, 3), (11, 0, 3.4), (6, 3.4, 3), (-5, 3.4, 3), (-7, 0, -.5), (8, 0, -.5)],
            [(0, 1, 6), (1, 2, 7, 6), (2, 3, 7), (3, 4, 7), (4, 5, 6, 7), (5, 0, 6), (0, 5, 4, 3, 2, 1)], b)
    return m.objet(col)


def voilier(col):
    m = M("voilier")
    b = mat("coque", (228, 222, 206))
    voile = mat("voile", (250, 244, 228), emis=0.08)
    m.faces([(-16, -5, 3), (10, -5.6, 3), (20, 0, 4), (10, 5.6, 3), (-16, 5, 3), (-13, 0, -1), (13, 0, -1)],
            [(0, 1, 6, 5), (1, 2, 6), (2, 3, 6), (3, 4, 5, 6), (4, 0, 5), (0, 4, 3, 2, 1)], b)
    m.tige((0, 0, 3), (0, 0, 44), .7, mat("barque", (132, 92, 62)))
    m.faces([(1, 0, 8), (19, 0, 8), (1, 0, 42)], [(0, 1, 2)], voile)
    m.faces([(-1, 0, 9), (-14, 0, 9), (-1, 0, 36)], [(0, 1, 2)], voile)
    return m.objet(col)


def orque(col):
    """Orque qui sonde, avec son souffle."""
    m = M("orque")
    noir = mat("orque_noir", (16, 20, 26), rug=0.25, spec=0.6)
    blanc = mat("orque_blanc", (236, 240, 240), rug=0.4)
    m.boule((0, 0, -2), 24, 8, 9, noir, sub=2, bosse=0.04)
    m.boule((10, -5.6, -1), 6, 3.2, 3.4, blanc, sub=2, bosse=0.0)
    m.faces([(-4, 0, 5), (7, 0, 5), (-6, 0, 22)], [(0, 1, 2)], noir)
    m.faces([(-22, 0, -1), (-36, -10, 6), (-31, 0, 3), (-36, 10, 6)], [(0, 1, 2), (0, 2, 3)], noir)
    for i in range(9):
        m.boule((16 + R.uniform(-3, 3) + i * .5, R.uniform(-3, 3), 9 + i * 2.4), 1.4 + i * .42, 1.4 + i * .42, 1.8,
                mat("souffle", (244, 250, 252), emis=0.5), bosse=0.3, graine=i)
    return m.objet(col)


def tortue(col):
    m = M("tortues")
    if FIN:
        dos = mat("carapace", (120, 92, 52), rug=0.35, spec=0.6, var=0.25)
        ecaille = mat("carapace_ecaille", (86, 66, 40), rug=0.4)
        peau = mat("tortue_peau", (108, 118, 84), var=0.15)
        trace = mat("trace_sable", (168, 138, 100), rug=1.0)
        for i in range(11):
            x, y, a = R.uniform(-55, 55), R.uniform(-30, 30), R.uniform(-.35, .35) - 1.57
            ca, sa = math.cos(a), math.sin(a)

            def q(d_, l_, z_):
                return (x + d_ * ca - l_ * sa, y + d_ * sa + l_ * ca, z_)
            m.boule(q(0, 0, 1.5), 4.6, 4.6, 2.3, dos, sub=3, bosse=0.03)
            for d_, l_ in ((0, 0), (2.4, 0), (-2.4, 0), (1.2, 2.2), (1.2, -2.2), (-1.4, 2.2), (-1.4, -2.2)):
                h_ = 1.5 + 2.3 * math.sqrt(max(0, 1 - (d_ * d_ + l_ * l_) / 21.0))
                m.boule(q(d_, l_, h_ - .12), 1.0, 1.0, .18, ecaille, bosse=0)
            m.boule(q(5.4, 0, 1.5), 1.5, 1.2, 1.1, peau, sub=2, bosse=0)
            for s_ in (-1, 1):
                m.faces([q(2.4, s_ * 3.6, .8), q(5.6, s_ * 8.4, .25), q(3.6, s_ * 8.8, .2), q(.4, s_ * 4.2, .7)], [(0, 1, 2, 3)], peau)
                m.faces([q(-3.2, s_ * 2.8, .6), q(-6.2, s_ * 5.2, .2), q(-4.2, s_ * 5.4, .2)], [(0, 1, 2)], peau)
            for k in range(1, 16):                       # la trace laissée dans le sable
                for s_ in (-1, 1):
                    d_ = -5 - k * 2.2
                    m.faces([q(d_, s_ * 3.4, .08), q(d_ - .9, s_ * 6.2, .08), q(d_ - 1.5, s_ * 5.8, .08), q(d_ - .7, s_ * 3.2, .08)],
                            [(0, 1, 2, 3)], trace)
        return m.objet(col)
    c = mat("carapace", (96, 110, 66))
    for i in range(14):
        x, y, a = R.uniform(-60, 60), R.uniform(-25, 25), R.uniform(-.4, .4) - 1.57
        ca, sa = math.cos(a), math.sin(a)
        m.boule((x, y, 1.6), 5.4, 4.2, 2.2, c, bosse=0.05)
        m.boule((x + ca * 6.4, y + sa * 6.4, 1.6), 2, 1.7, 1.4, c, bosse=0)
        for s in (-1, 1):
            m.boule((x + ca * 3 - sa * 5 * s, y + sa * 3 + ca * 5 * s, .6), 3, 1.4, .6, c, bosse=0)
    return m.objet(col)


def bete(col, nom, couleur, long_, haut, n, rayon, cornes=None, bosse_dos=0.0, queue=True):
    """Troupeau de quadrupèdes vus de loin (bisons, chevaux, wapitis, mouflons, orignaux)."""
    m = M(nom)
    c = mat(nom, couleur, var=0.0)
    s = mat(nom + "_sombre", tuple(int(v * .55) for v in couleur))
    pris = []
    essais = 0
    while len(pris) < n and essais < 500:
        essais += 1
        x, y = R.gauss(0, rayon), R.gauss(0, rayon * .6)
        if any(math.hypot(x - a, y - b) < long_ * 1.25 for a, b in pris):
            continue
        pris.append((x, y))
        an = R.uniform(-.6, .6)
        ca, sa = math.cos(an), math.sin(an)

        def p(dx, dy, dz):
            return (x + dx * ca - dy * sa, y + dx * sa + dy * ca, dz)
        m.boule(p(0, 0, haut * .66), long_ * .46, long_ * .2, haut * .24, c, bosse=0.08)
        if bosse_dos:
            m.boule(p(long_ * .2, 0, haut * .8), long_ * .24, long_ * .2, haut * .28 * bosse_dos, s, bosse=0.1)
        for dx in (-.3, .3):
            for dy in (-.12, .12):
                m.tige(p(long_ * dx, long_ * dy, 0), p(long_ * dx, long_ * dy, haut * .6), long_ * .045, s, n=4)
        m.tige(p(long_ * .34, 0, haut * .72), p(long_ * .56, 0, haut * .98), long_ * .09, c, n=5)
        m.boule(p(long_ * .62, 0, haut * .98), long_ * .15, long_ * .09, haut * .1, s, bosse=0.0)
        if queue:
            m.tige(p(-long_ * .45, 0, haut * .74), p(-long_ * .62, 0, haut * .42), long_ * .045, s, n=4)
        if cornes:
            k = mat("cornes", cornes)
            for dy in (-1, 1):
                m.tige(p(long_ * .58, dy * long_ * .06, haut * 1.04), p(long_ * .48, dy * long_ * .3, haut * 1.34),
                       long_ * .035, k, n=4)
                m.tige(p(long_ * .48, dy * long_ * .3, haut * 1.34), p(long_ * .66, dy * long_ * .34, haut * 1.46),
                       long_ * .028, k, n=4)
    return m.objet(col)


# ------------------------------------------------------------------ détails des vues rapprochées
def tramway(col):
    m = M("tramway")
    vert = mat("tram_vert", (44, 92, 68), rug=0.4)
    rouge = mat("tram_rouge", (168, 44, 40), rug=0.4)
    creme = mat("tram_creme", (240, 226, 190))
    vitre = mat("tram_vitre", (255, 200, 120), emis=1.6)
    noir = mat("loco", (34, 34, 38), rug=0.45, metal=0.4)
    m.boite((0, 0, 1.0), 14.5, 2.7, 1.3, rouge)
    m.boite((0, 0, 2.3), 13.8, 2.6, 1.2, vitre)
    for x in range(-6, 8, 2):
        for y in (-1.32, 1.32):
            m.boite((x - .5, y, 2.3), .35, .1, 1.2, vert)
    m.boite((0, 0, 3.5), 14.2, 2.8, .35, vert)
    m.boite((0, 0, 3.85), 12.0, 2.0, .3, creme)
    m.boite((0, 0, .5), 13.0, 2.2, .5, noir)
    for x in (-5, -3.2, 3.2, 5):
        for y in (-1.0, 1.0):
            m.tige((x, y - .15, .45), (x, y + .15, .45), .45, noir, n=10)
    m.tige((-2, 0, 4.1), (-6, 0, 5.6), .08, noir)
    m.boule((7.3, 0, 1.8), .3, .3, .3, mat("phare_tram", (255, 236, 180), emis=12), bosse=0)
    return m.objet(col)


def reverbere(col):
    m = M("reverbere")
    fer = mat("fer_balcon", (34, 34, 38), rug=0.5)
    m.cone((0, 0, 0), .28, .14, .9, 6, fer)
    m.tige((0, 0, .9), (0, 0, 4.2), .09, fer)
    m.boite((0, 0, 4.2), .5, .5, .65, mat("lanterne_rue", (255, 184, 90), emis=22.0))
    m.cone((0, 0, 4.85), .46, 0, .35, 4, fer, tourne=math.pi / 4)
    return m.objet(col)


def luciole(col):
    m = M("luciole")
    m.boule((0, 0, 0), .065, .065, .065, mat("luciole", (198, 255, 120), emis=40.0), bosse=0)
    return m.objet(col)


def papillons(col, n=900, rayon=60.0, haut=48.0):
    m = M("monarques_vol")
    pap = mat("papillon_pres", (255, 130, 8), emis=0.6, var=0.0)
    noir = mat("papillon_noir", (30, 18, 10))
    for i in range(n):
        d = Vector((R.gauss(0, 1), R.gauss(0, 1), R.gauss(0, .8))).normalized()
        k = R.uniform(0.75, 1.9)
        p = Vector((d.x * rayon * k, d.y * rayon * k, haut * .8 + d.z * haut * .75 * k))
        if p.z < 1:
            p.z = R.uniform(1, 12)
        a = R.uniform(0, 6.28)
        s = R.uniform(.55, 1.0)
        u = Vector((math.cos(a), math.sin(a), R.uniform(-.3, .3))) * s
        w = Vector((-math.sin(a), math.cos(a), R.uniform(.2, .8))) * s
        m.faces([tuple(p), tuple(p + u * .8 + w), tuple(p - u * .1 + w * .6)], [(0, 1, 2)], pap)
        w2 = Vector((-w.x, -w.y, w.z))
        m.faces([tuple(p), tuple(p + u * .8 + w2), tuple(p - u * .1 + w2 * .6)], [(0, 1, 2)], pap)
        m.faces([tuple(p - u * .2), tuple(p + u * .7), tuple(p + Vector((0, 0, .12)))], [(0, 1, 2)], noir)
    return m.objet(col)


def echassiers(col, nom, n, couleur, rayon, haut=2.2, bec=(232, 176, 60)):
    """Hérons, aigrettes, grues ou spatules debout, les pattes dans l'eau ou l'herbe."""
    m = M(nom)
    c = mat(nom, couleur, emis=0.08, var=0.0)
    patte = mat(nom + "_patte", (60, 52, 44))
    b = mat(nom + "_bec", bec)
    for i in range(n):
        x, y = R.gauss(0, rayon), R.gauss(0, rayon * .6)
        a = R.uniform(-3.14, 3.14)
        s = haut * R.uniform(.8, 1.15)
        ca, sa = math.cos(a), math.sin(a)

        def p(dx, dz, dy=0.0):
            return (x + (dx * ca - dy * sa) * s, y + (dx * sa + dy * ca) * s, dz * s)
        for dy in (-.06, .06):
            m.tige(p(0, -.1, dy), p(.02, .46, dy), .018 * s, patte, n=4)
        m.boule(p(0, .56), .24 * s, .12 * s, .13 * s, c, bosse=0.06, graine=i)
        m.faces([p(-.12, .6), p(-.46, .46), p(-.14, .5)], [(0, 1, 2)], c)
        baisse = i % 3 == 0                              # un oiseau sur trois pêche
        cou = [p(.18, .6), p(.34, .72 if not baisse else .5), p(.27, .9 if not baisse else .38), p(.36, 1.02 if not baisse else .24)]
        for q, r_ in zip(zip(cou, cou[1:]), (.05, .04, .035)):
            m.tige(q[0], q[1], r_ * s, c, n=5)
        tete = cou[-1]
        m.boule(tete, .065 * s, .055 * s, .055 * s, c, bosse=0)
        bout = p(.6, .98 if not baisse else .06)
        m.tige(tete, bout, .016 * s, b, n=4)
    return m.objet(col)


def alligator(col):
    """Un alligator à fleur d'eau : dos écailleux, yeux et narines."""
    m = M("alligator")
    c = mat("alligator_peau", (64, 74, 44), rug=0.35, spec=0.6)
    oeil = mat("alligator_oeil", (255, 190, 40), emis=1.2)
    m.tube([(-3.4, 0.7, -.15), (-2.2, .15, 0), (-.8, -.1, .08), (.7, 0, .1), (1.5, 0, .06), (2.5, 0, .02)],
           [.04, .22, .45, .42, .28, .14], c, n=9, bosse=0.12)
    for i in range(34):
        x = -2.6 + i * 0.125
        for dy in (-.13, .13):
            m.cone((x, dy, .26 if -1.2 < x < 1.1 else .14), .06, 0, .13, 4, c)
    for dy in (-.14, .14):
        m.boule((1.45, dy, .3), .1, .08, .09, c, bosse=0)
        m.boule((1.52, dy * 1.05, .33), .04, .035, .04, oeil, bosse=0)
    m.boule((2.45, 0, .14), .13, .14, .08, c, bosse=0)
    return m.objet(col)
