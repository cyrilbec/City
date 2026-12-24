"""Intérieurs des quatre maisons du Garden District (chantier M38), appelé par gd_export.py : murs, planchers, escalier, moulures, cheminées, piano,
rideaux, et les meubles d'assets/interieurs (Poly Haven, CC0, déjà sur le disque) posés comme copies. Repère de la maison : façade en y = 0, regard vers -y."""
import json
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

# meubles employés : nom -> True s'il se suspend (origine en haut)
MODELES = {"Chandelier_02": True, "Chandelier_03": True, "lantern_chandelier_01": True, "ceiling_fan": True, "Sofa_01": False, "sofa_03": False, "ArmChair_01": False,
           "CoffeeTable_01": False, "dining_table": False, "dining_chair_02": False, "GothicBed_01": False, "old_bed_frame": False, "ClassicNightstand_01": False,
           "GothicCommode_01": False, "ornate_mirror_01": False, "vintage_grandfather_clock_01": False, "fancy_picture_frame_01": False, "fancy_picture_frame_02": False,
           "wooden_bookshelf_worn": False, "ClassicConsole_01": False, "potted_plant_04": False, "brass_candleholders": False, "mantel_clock_01": False,
           "round_wooden_table_01": False, "WoodenChair_01": False, "painted_wooden_cabinet": False, "Rockingchair_01": False, "marble_bust_01": False}


def _image(d, g, info):
    if not info:
        return ""
    im = g["images"][g["textures"][info["index"]]["source"]]
    p = d / im["uri"]
    return str(p) if p.exists() else ""


def meubles(T):
    """Importe les modèles présents, les recentre (pied ou suspension à l'origine) et les écrit en gd_m_<nom>. Rend {nom: (dx, dy, dz)}."""
    R = {}
    for nom, pendu in MODELES.items():
        d = T.MEUBLES / nom
        f = d / f"{nom}.gltf"
        if not f.exists():
            continue
        g = json.load(open(f, encoding="utf-8"))
        avant = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(f))
        neufs = [o for o in bpy.data.objects if o not in avant]
        obs = [o for o in neufs if o.type == "MESH"]
        for o in obs:
            m = o.matrix_world.copy()
            o.data = o.data.copy()
            o.parent = None
            o.data.transform(m)
            o.matrix_world = Matrix.Identity(4)
        for o in bpy.context.view_layer.objects:
            o.select_set(o in obs)
        bpy.context.view_layer.objects.active = obs[0]
        if len(obs) > 1:
            bpy.ops.object.join()
        ob = bpy.context.view_layer.objects.active
        P = np.array([v.co for v in ob.data.vertices])
        mn, mx = P.min(0), P.max(0)
        ob.data.transform(Matrix.Translation(Vector((-(mn[0] + mx[0]) / 2, -(mn[1] + mx[1]) / 2, -(mx[2] if pendu else mn[2])))))
        for i, mat in enumerate(list(ob.data.materials)):
            src = mat.name.split(".")[0]
            gm = next((q for q in g.get("materials", []) if q["name"] == src), {})
            pbr = gm.get("pbrMetallicRoughness", {})
            C, N, A = _image(d, g, pbr.get("baseColorTexture")), _image(d, g, gm.get("normalTexture")), _image(d, g, pbr.get("metallicRoughnessTexture"))
            cle = "gd_m_" + src
            glace = T.SORTIE / "textures_gd" / "gd_miroir_tex" / "diff.png"
            if src == "ornate_mirror_01" and glace.exists():
                C = str(glace)
            if "glass" in src:
                T.MATIERES[cle] = dict(genre="verre", c=(.5, .55, .55))
            elif "bulb" in src or "lamp" in src or "flame" in src:
                T.MATIERES[cle] = dict(genre="uni", c=(1., .62, .28), rug=.3, metal=0., emis=9.)
            elif C:
                T.MATIERES[cle] = dict(genre="tex", im=dict(C=C, N=N, A=A), teinte=[1, 1, 1], gris=0., zoom=1., rug=-1.)
            else:
                T.MATIERES[cle] = dict(genre="uni", c=pbr.get("baseColorFactor", [.5, .4, .3])[:3], rug=pbr.get("roughnessFactor", .5), metal=pbr.get("metallicFactor", 0.), emis=0.)
            ob.data.materials[i] = bpy.data.materials.get("UE_" + cle) or bpy.data.materials.new("UE_" + cle)
        if ob.data.uv_layers:
            while len(ob.data.uv_layers) > 1:
                ob.data.uv_layers.remove(ob.data.uv_layers[-1])
            ob.data.uv_layers[0].name = "UVMap"
        while ob.data.color_attributes:
            ob.data.color_attributes.remove(ob.data.color_attributes[0])
        ob.data.color_attributes.new("Col", "FLOAT_COLOR", "CORNER").data.foreach_set("color", [.5, .5, .5, 1.] * len(ob.data.loops))
        T.exporte(ob, f"gd_m_{nom}")
        R[nom] = tuple(float(v) for v in mx - mn)
        for o in neufs:
            try:
                bpy.data.objects.remove(o)
            except ReferenceError:
                pass
    return R


# ------------------------------------------------------------------ pièces construites
def fusion(B, Q):
    """Ajoute les faces d'un autre Bois."""
    B.v += Q.v
    B.f += [[i + B.n for i in f] for f in Q.f]
    B.uv += Q.uv
    B.m += Q.m
    B.n += Q.n


def piano(T, F, x, y, z, cap):
    """Piano à queue laqué et sa banquette ; le pianiste regarde vers `cap`."""
    B = T.Bois((x, y, z), cap - math.pi / 2)
    L = [(-.75, -.45), (.75, -.45), (.75, .1), (.62, .42), (.35, .62), (.18, .95), (-.05, 1.2), (-.4, 1.32), (-.68, 1.22), (-.75, .95)]
    for (ax, ay), (bx, by) in zip(L, L[1:] + L[:1]):
        T.pan(B, [(ax, ay, .68), (bx, by, .68), (bx, by, 1.0), (ax, ay, 1.0)], T.LAQUE)
    T.pan(B, [(ax, ay, 1.0) for ax, ay in L], T.LAQUE)
    T.pan(B, [(ax, ay, .68) for ax, ay in L][::-1], T.LAQUE)
    B.boite((-.72, -.62, .70), (.72, -.45, .76), T.LAQUE)
    for k in range(36):
        u = -.66 + k * .0367
        B.boite((u, -.61, .76), (u + .033, -.47, .775), T.IVOIRE)
        if k % 7 not in (2, 6):
            B.boite((u + .024, -.55, .775), (u + .044, -.47, .79), T.LAQUE)
    for u in (-.72, .66):
        B.boite((u, -.62, .76), (u + .06, -.45, .84), T.LAQUE)
    B.boite((-.45, -.44, 1.0), (.45, -.41, 1.24), T.LAQUE)                                             # pupitre
    B.faces([(-.2, -.445, 1.06), (.2, -.445, 1.06), (.2, -.445, 1.3), (-.2, -.445, 1.3)], [(0, 1, 2, 3)], [((0, 0), (1, 0), (1, 1), (0, 1))], T.LINGE)
    a = math.radians(32)                                                                               # couvercle relevé sur sa béquille
    P = [(ax, ay, 1.02 + (ax + .75) * math.tan(a)) for ax, ay in L]
    T.pan(B, P, T.LAQUE), T.pan(B, P[::-1], T.LAQUE)
    B.tube([(.6, .2, 1.0), (.45, .2, 1.02 + 1.2 * math.tan(a))], .012, T.LAQUE, 6)
    for u, v in ((-.62, -.35), (.62, -.35), (-.4, 1.1)):
        B.tourne(u, v, [(0, .03), (.08, .04), (.55, .045), (.68, .075)], T.LAQUE, 8)
    B.boite((-.14, -.33, .0), (.14, -.27, .42), T.LAQUE)
    for u in (-.07, 0, .07):
        B.tube([(u, -.34, .05), (u, -.44, .04)], .012, T.LAITON, 6)
    B.boite((-.45, -1.15, .44), (.45, -.8, .52), T.VELOURS)
    for u in (-.4, .4):
        for v in (-1.1, -.85):
            B.tourne(u, v, [(0, .018), (.3, .03), (.44, .035)], T.LAQUE, 8)
    fusion(F, B)


def cheminee_int(T, F, x, y, z, vers):
    """Manteau de marbre, foyer noir aux braises, adossé au mur, la face vers `vers`."""
    Q = T.Bois((x, y, z), vers + math.pi / 2)
    for s in (-1, 1):
        Q.boite((s * .62 - .13, -.34, 0), (s * .62 + .13, 0, 1.12), T.PIERRE)
        Q.tourne(s * .62, -.36, [(.1, .05), (.2, .075), (.9, .055), (1.0, .08)], T.IVOIRE, 10)
    Q.boite((-.75, -.36, .95), (.75, 0, 1.18), T.PIERRE), Q.boite((-.86, -.44, 1.18), (.86, 0, 1.25), T.IVOIRE)
    Q.boite((-.5, -.05, 0), (.5, -.02, .95), T.NOIR_MAT), Q.boite((-.95, -.72, 0), (.95, 0, .025), T.PIERRE)
    for k in range(7):
        Q.tube([(-.3 + .1 * k, -.2, .1 + .02 * (k % 3)), (-.2 + .08 * k, -.08, .16)], .035, T.VERNIS, 6)
        Q.boite((-.28 + .08 * k, -.17, .06), (-.23 + .08 * k, -.11, .1 + .02 * (k % 2)), T.FEU)
    for k in range(-4, 5):
        Q.tube([(k * .09, -.3, .02), (k * .09, -.3, .22)], .008, T.LAITON, 5)
    Q.tube([(-.4, -.3, .22), (.4, -.3, .22)], .012, T.LAITON, 6)
    fusion(F, Q)


def tapis(T, B, x0, y0, x1, y1, z, mat):
    T.monde(B, (x0, y0, z), (x1, y1, z + .012), mat)
    for e, m in ((.1, T.LAITON), (.2, T.IVOIRE)):
        for a, b in (((x0 + e, y0 + e, z), (x1 - e, y0 + e + .035, z + .016)), ((x0 + e, y1 - e - .035, z), (x1 - e, y1 - e, z + .016)),
                     ((x0 + e, y0 + e, z), (x0 + e + .035, y1 - e, z + .016)), ((x1 - e - .035, y0 + e, z), (x1 - e, y1 - e, z + .016))):
            B.boite(a, b, m)


def rideaux(T, B, x, y, z, h, mat):
    """Deux pans de velours plissé et leur tringle, contre une fenêtre du mur de façade (intérieur, y = mur)."""
    B.tube([(x - .95, y + .12, z + h + .14), (x + .95, y + .12, z + h + .14)], .018, T.LAITON, 8)
    for s in (-1, 1):
        u = np.linspace(.48, .86, 16)
        P = [(x + s * v, y + .12 + .045 * math.sin(i * 2.2)) for i, v in enumerate(u)]
        for (ax, ay), (bx, by) in zip(P, P[1:]):
            q = [(ax, ay, z + .02), (bx, by, z + .02), (bx, by, z + h + .12), (ax, ay, z + h + .12)]
            T.pan(B, q, mat), T.pan(B, q[::-1], mat)


def corniche_int(T, B, x0, x1, y0, y1, zs, zp):
    """Plinthe au sol zs et corniche sous le plafond zp, au pourtour d'une pièce (la plinthe des cloisons seulement là où elles sont pleines : hauteur faible)."""
    for z0, z1, e in ((zp - .18, zp, .09), (zp - .26, zp - .18, .04)):
        for a, b in (((x0, y0, z0), (x1, y0 + e, z1)), ((x0, y1 - e, z0), (x1, y1, z1)), ((x0, y0, z0), (x0 + e, y1, z1)), ((x1 - e, y0, z0), (x1, y1, z1))):
            B.boite(a, b, T.MOULURE)


def rosace(T, B, x, y, z):
    for r, e in ((.55, .012), (.42, .03), (.2, .045)):
        B.tube([(x + r * math.cos(a), y + r * math.sin(a), z - e) for a in np.linspace(0, 2 * math.pi, 29)], .022, T.MOULURE, 6)
    for k in range(12):
        a = k * math.tau / 12
        B.poutre((x + .2 * math.cos(a), y + .2 * math.sin(a), z - .02), (x + .42 * math.cos(a), y + .42 * math.sin(a), z - .015), .07, .02, T.MOULURE)


def encadrement(T, B, axe, fixe, ep, c, w, z, zt):
    """Chambranle d'une ouverture intérieure, des deux côtés du mur."""
    for f in (fixe - .02, fixe + ep + .02):
        for u, v, z0, z1 in ((c - w / 2 - .12, c - w / 2, z, zt + .12), (c + w / 2, c + w / 2 + .12, z, zt + .12), (c - w / 2 - .16, c + w / 2 + .16, zt, zt + .16)):
            B.boite((u, f - .025, z0), (v, f + .025, z1), T.MOULURE) if axe == 0 else B.boite((f - .025, u, z0), (f + .025, v, z1), T.MOULURE)


# ------------------------------------------------------------------ une maison
class Chantier:
    def __init__(self, T, m, M):
        self.T, self.m, self.M = T, m, M
        self.B, self.F = T.Bois(), T.Bois()                  # structure ; mobilier construit
        self.copies, self.lampes, self.K, self.points = [], [], [], {}
        W, D, G = m["W"], m["D"], m["G"]
        self.x0, self.x1, self.y0, self.y1 = -W / 2 + .18, W / 2 - .18, G + .18, G + D - .18

    def pose(self, n, x, y, z, vers=-math.pi / 2, e=1., boite=True):
        """Copie d'un meuble dont la face (-y du modèle) regarde vers `vers` ; boîte de collision d'après sa taille."""
        if n not in self.M:
            return
        a = vers + math.pi / 2
        self.copies.append([f"gd_m_{n}", x, y, z, a, e])
        dx, dy, dz = self.M[n]
        if boite and not MODELES[n] and dz * e > .35:
            c, s = abs(math.cos(a)), abs(math.sin(a))
            hx, hy = (dx * c + dy * s) / 2 * e * .9, (dx * s + dy * c) / 2 * e * .9
            self.T.coll((x - hx, y - hy, z), (x + hx, y + hy, z + min(1.2, dz * e)), self.K)

    def lustre(self, n, x, y, zp, w):
        self.pose(n, x, y, zp - .02, boite=False)
        rosace(self.T, self.B, x, y, zp)
        self.lampes.append(dict(p=[x, y, zp - (self.M.get(n, (0, 0, .9))[2] + .1)], w=w, n="int"))

    def abatjour(self, x, y, z, w=5.):
        T = self.T
        self.F.tourne(x, y, [(z, .09), (z + .03, .03), (z + .3, .018)], T.LAITON, 10)
        self.F.tourne(x, y, [(z + .26, .15), (z + .46, .08)], T.ABATJOUR, 14)
        self.lampe(x, y, z + .36, w)

    def lampe(self, x, y, z, w):
        self.lampes.append(dict(p=[x, y, z], w=w, n="int"))

    def habille(self, axe, face, sens, a0, a1, z0, z1, mat, trous=(), toiles=False):
        """Lambris d'appui à panneaux, cimaise et moulure haute devant une face de mur (axe 0 : le long de x), sens = côté de la pièce."""
        T, B = self.T, self.B
        bois = T.ACAJOU if mat in (T.MUR_MANGER, T.MUR_BUREAU) else T.MOULURE
        h = 1.2 if mat == T.MUR_BUREAU else .95

        def boite(u0, u1, za, zb, e0, e1, m):
            p, q = sorted((face + sens * e0, face + sens * e1))
            B.boite((u0, p, za), (u1, q, zb), m) if axe == 0 else B.boite((p, u0, za), (q, u1, zb), m)

        for u0, u1, za, zb in T.troue(a0, a1, z0, z0 + h, trous):
            if u1 - u0 < .08 or zb - za < .1:
                continue
            boite(u0, u1, za, zb, 0., .014, bois)
            if za <= z0 + .01:
                boite(u0, u1, z0, z0 + .14, .014, .034, bois)                      # plinthe
            if zb >= z0 + h - .01:
                boite(u0, u1, zb - .03, zb + .035, .014, .045, bois)               # cimaise
            n = int((u1 - u0) / .72)
            v0, v1 = za + .2, zb - .11
            if n and v1 - v0 > .2:
                pas = (u1 - u0) / n
                for k in range(n):
                    g, d = u0 + k * pas + .09, u0 + (k + 1) * pas - .09
                    for x0, x1, y0, y1 in ((g, d, v0, v0 + .025), (g, d, v1 - .025, v1), (g, g + .025, v0, v1), (d - .025, d, v0, v1)):
                        boite(x0, x1, y0, y1, .014, .027, bois)
        if z1 - z0 > 3.:
            for u0, u1, za, zb in T.troue(a0, a1, z0 + 2.78, z0 + 2.83, trous):
                if u1 - u0 > .08 and zb - za > .04:
                    boite(u0, u1, za, zb, 0., .022, T.MOULURE)                    # moulure à tableaux
        if not toiles:
            return
        libres = [(u1 - u0, u0, u1) for u0, u1, za, zb in T.troue(a0, a1, z0 + 1.35, z0 + 2.25, trous) if zb - za > .85]
        if not libres:
            return
        w, u0, u1 = max(libres)
        if w < 1.5:
            return
        for c in ((u0 + .17 * w, u1 - .17 * w) if w > 3.2 else ((u0 + u1) / 2,)):
            lg = min(.85, w * .3 if w > 3.2 else w - .5)
            x0, x1, y0, y1 = c - lg / 2, c + lg / 2, z0 + 1.45, z0 + 1.45 + lg * .75
            for a, b, p, q in ((x0 - .07, x1 + .07, y0 - .07, y0), (x0 - .07, x1 + .07, y1, y1 + .07), (x0 - .07, x0, y0, y1), (x1, x1 + .07, y0, y1)):
                boite(a, b, p, q, 0., .045, T.LAITON)
            f = face + sens * .016
            droit = (sens < 0) == (axe == 0)
            g, d = (x0, x1) if droit else (x1, x0)
            V = [(g, f, y0), (d, f, y0), (d, f, y1), (g, f, y1)] if axe == 0 else [(f, g, y0), (f, d, y0), (f, d, y1), (f, g, y1)]
            self.ntoile = getattr(self, "ntoile", 0) + 1
            B.faces(V, [(0, 1, 2, 3)], [[(0, 0), (1, 0), (1, 1), (0, 1)]], T.TOILES[self.ntoile % 3])

    def piece(self, xa, xb, ya, yb, z0, z1, mat, sol=None):
        """Sol, face intérieure des murs extérieurs touchés (avec leurs baies) et corniche."""
        T, B, m = self.T, self.B, self.m
        T.monde(B, (xa, ya, z0 - .02), (xb, yb, z0 + .004), T.PARQUET if sol is None else sol)
        if ya <= self.y0 + .01:
            T.mur(B, 0, self.y0, .04, xa, xb, z0, z1, mat, m["avant"])
            self.habille(0, self.y0 + .04, 1, xa, xb, z0, z1, mat, m["avant"])
        if yb >= self.y1 - .01:
            T.mur(B, 0, self.y1 - .04, .04, xa, xb, z0, z1, mat, m["arriere"])
            self.habille(0, self.y1 - .04, -1, xa, xb, z0, z1, mat, m["arriere"])
        if xa <= self.x0 + .01:
            T.mur(B, 1, self.x0, .04, ya, yb, z0, z1, mat, m["cote"])
            self.habille(1, self.x0 + .04, 1, ya, yb, z0, z1, mat, m["cote"])
        if xb >= self.x1 - .01:
            T.mur(B, 1, self.x1 - .04, .04, ya, yb, z0, z1, mat, m["cote"])
            self.habille(1, self.x1 - .04, -1, ya, yb, z0, z1, mat, m["cote"])
        corniche_int(T, B, xa + .04, xb - .04, ya + .04, yb - .04, z0, z1)

    def cloison(self, axe, fixe, a0, a1, z0, z1, mat_a, mat_b, portes):
        T, B = self.T, self.B
        trous = [(c, w, z0 - .02, z0 + h) for c, w, h in portes]
        T.mur(B, axe, fixe - .08, .08, a0, a1, z0, z1, mat_a, trous, self.K)
        T.mur(B, axe, fixe, .08, a0, a1, z0, z1, mat_b, trous)
        large = [(c, w + .24, zb, zt) for c, w, zb, zt in trous]             # le lambris s'arrête au chambranle
        self.habille(axe, fixe - .08, -1, a0, a1, z0, z1, mat_a, large, axe == 0)
        self.habille(axe, fixe + .08, 1, a0, a1, z0, z1, mat_b, large, axe == 0)
        for c, w, h in portes:
            encadrement(T, B, axe, fixe - .08, .16, c, w, z0, z0 + h)


def _salon(C, xa, xb, ya, yb, z, zp, cote_ext, fy):
    """Salon : cheminée sur le mur extérieur (cote_ext = -1 à gauche, +1 à droite), canapé en face, fauteuils, piano au fond."""
    T, F = C.T, C.F
    xe = xa if cote_ext < 0 else xb
    s = -cote_ext                                                  # vers l'intérieur de la pièce
    vers = 0. if s > 0 else math.pi
    cheminee_int(T, F, xe + s * .04, fy, z, vers)
    T.coll((min(xe, xe + s * .46), fy - .86, z), (max(xe, xe + s * .46), fy + .86, z + 1.25), C.K)
    C.pose("ornate_mirror_01", xe + s * .09, fy, z + 1.55, vers, 1.7, False)
    C.pose("mantel_clock_01", xe + s * .28, fy, z + 1.25, vers, 1.2, False)
    for d in (-.6, .6):
        C.pose("brass_candleholders", xe + s * .28, fy + d, z + 1.25, vers, .5, False)
    cx = xe + s * 1.75
    tapis(T, C.B, min(xe + s * .8, xe + s * 3.3), fy - 1.6, max(xe + s * .8, xe + s * 3.3), fy + 1.6, z + .006, T.TAPIS_T)
    C.pose("CoffeeTable_01", cx, fy, z, math.pi / 2, .75)
    C.pose("sofa_03", xe + s * 3.05, fy, z, vers + math.pi, .95)
    C.pose("ArmChair_01", cx, fy + 1.5, z, -math.pi / 2)
    C.pose("ArmChair_01", cx, fy - 1.5, z, math.pi / 2)
    if xb - xa > 5.:                                                # piano dans la longueur, contre le mur opposé (place prise ailleurs par les sièges)
        px_, py = (xb - .88) if s > 0 else (xa + .88), yb - 1.45
        piano(T, F, px_, py, z, math.pi / 2)
        T.coll((px_ - .75, py - .5, z), (px_ + .75, py + 1.33, z + 1.05), C.K)
        C.points["piano"] = [px_, py, z + 1.0]
        C.points["piano_banc"] = [px_, py - .97, z]
    for x in C.m["X"]:
        if xa + .5 < x < xb - .5:
            rideaux(T, F, x, ya + .02, z, 2.9 if zp - z > 3.5 else 2.7, T.VELOURS)
    C.lustre("Chandelier_03", (xa + xb) / 2, fy + .2, zp, 13.)


def _manger(C, xa, xb, ya, yb, z, zp):
    T, F, M = C.T, C.F, C.M
    cx, cy = (xa + xb) / 2, (ya + yb) / 2 - .1
    tapis(T, C.B, cx - 1.9, cy - 1.45, cx + 1.9, cy + 1.45, z + .006, T.TAPIS_T)
    C.pose("dining_table", cx, cy, z)
    for dx in (-.65, 0, .65):
        for dy in (-1, 1):
            C.pose("dining_chair_02", cx + dx, cy + dy * .95, z, -dy * math.pi / 2, boite=False)
            F.tourne(cx + dx, cy + dy * .45, [(z + .882, .12), (z + .89, .135), (z + .9, .13)], T.PORCELAINE, 16)
            F.tourne(cx + dx + .2, cy + dy * .4, [(z + .882, .035), (z + .9, .008), (z + .97, .008), (z + .99, .035), (z + 1.04, .04)], T.PORCELAINE, 10)
    for dx in (-.55, .55):
        C.pose("brass_candleholders", cx + dx, cy, z + .88, 0., .7, False)
    C.pose("GothicCommode_01", cx, yb - .5, z)
    C.pose("fancy_picture_frame_01", cx, yb - .07, z + 1.75, -math.pi / 2, 2.0, False)
    C.pose("potted_plant_04", cx - .35, yb - .5, z + M.get("GothicCommode_01", (0, 0, 1.3))[2], 0., 1.4, False)
    C.lustre("Chandelier_02", cx, cy, zp, 12.)


def _grande(C):
    T, B, F, K, m = C.T, C.B, C.F, C.K, C.m
    x0, x1, y0, y1 = C.x0, C.x1, C.y0, C.y1
    Z0, Z1, Z2, px = m["Z0"], m["Z1"], m["Z2"], m["px"]
    ha, hb = px - 1.6, px + 1.6                                                   # les deux murs du hall
    petit = -1 if (ha - x0) <= (x1 - hb) + .1 else 1                              # côté de l'escalier : la petite aile
    ym = y0 + (y1 - y0) * .53
    zc1, zc2 = Z1 - .34, Z2 - .28                                                 # sous-faces des plafonds
    grand = (hb + .08, x1) if petit < 0 else (x0, ha - .08)
    mince = (x0, ha - .08) if petit < 0 else (hb + .08, x1)
    xg = hb if petit < 0 else ha                                                  # mur du hall côté grande aile
    xm = ha if petit < 0 else hb
    cg = -petit                                                                   # mur extérieur de la grande aile
    # escalier : le long du mur de la petite aile
    n, giron, larg = 24, .27, 1.1
    sy0 = y0 + 2.45
    sy1 = sy0 + n * giron
    xs0, xs1 = sorted((xm - petit * .09, xm - petit * (.09 + larg)))              # entre le mur et le vide
    xo = xs1 if petit < 0 else xs0                                                # rive libre de l'escalier
    out = -petit                                                                  # de l'escalier vers le hall
    h = (Z1 - Z0) / n
    for k in range(n):
        T.monde(B, (xs0, sy0 + k * giron, Z0 + k * h), (xs1, sy0 + (k + 1) * giron + .03, Z0 + (k + 1) * h), T.VERNIS)
        T.monde(B, (xs0 + .22, sy0 + k * giron - .006, Z0 + (k + 1) * h), (xs1 - .22, sy0 + (k + 1) * giron - .02, Z0 + (k + 1) * h + .008), T.TAPIS_T)
        T.monde(B, (xs0 + .02, sy0 + (k + 1) * giron, max(Z0, Z0 + (k - 1.6) * h)), (xs1 - .02, sy0 + (k + 2) * giron, Z0 + (k + .9) * h), T.MOULURE)
        for u in (.07, .2):
            B.tourne(xo - out * .06, sy0 + k * giron + u, [(Z0 + (k + 1) * h, .022), (Z0 + (k + 1) * h + .25, .03), (Z0 + (k + 1) * h + .45, .014), (Z0 + (k + 1) * h + .86, .018)], T.MOULURE, 8)
    gx = xo - out * .06
    B.tube([(gx, sy0 + .05, Z0 + h + .9), (gx, sy1, Z1 + .9)], .045, T.VERNIS, 10)
    B.tourne(gx, sy0 - .05, [(Z0, .09), (Z0 + .15, .06), (Z0 + 1.1, .055), (Z0 + 1.16, .09), (Z0 + 1.24, .05), (Z0 + 1.28, .001)], T.VERNIS, 12)
    T.rampe(xs0, xs1, sy0 - .25, sy1, Z0, Z1, K)
    for k in range(6):                                                            # garde-corps de l'escalier, par tronçons
        a, b = sy0 + k * n * giron / 6, sy0 + (k + 1) * n * giron / 6
        T.coll((gx - .04, a, Z0), (gx + .04, b, Z0 + (k + 1) * (Z1 - Z0) / 6 + 1.0), K)
    # dalle de l'étage, trouée au-dessus de l'escalier
    ty0 = sy0 + .9
    for a, b in (((x0, y0, zc1), (xs0 - .02, y1, Z1)), ((xs1 + .02, y0, zc1), (x1, y1, Z1)), ((xs0 - .02, y0, zc1), (xs1 + .02, ty0, Z1)), ((xs0 - .02, sy1, zc1), (xs1 + .02, y1, Z1))):
        T.monde(B, a, (b[0], b[1], b[2] - .022), T.PLATRE)
        T.coll((a[0], a[1], Z1 - .2), b, K)
    T.monde(B, (x0, y0, zc2), (x1, y1, Z2), T.PLATRE)
    T.coll((x0, y0, Z0 - .2), (x1, y1, Z0), K)
    # garde-corps du palier
    B.tube([(gx, ty0, Z1 + .95), (gx, sy1 - .1, Z1 + .95)], .04, T.VERNIS, 10)
    B.tube([(xs0, ty0, Z1 + .95), (xs1, ty0, Z1 + .95)], .04, T.VERNIS, 10)
    for y in np.arange(ty0, sy1 - .15, .14):
        B.tourne(gx, y, [(Z1, .022), (Z1 + .28, .032), (Z1 + .5, .014), (Z1 + .93, .018)], T.MOULURE, 8)
    for x in np.arange(xs0 + .1, xs1, .14):
        B.tourne(x, ty0, [(Z1, .022), (Z1 + .28, .032), (Z1 + .5, .014), (Z1 + .93, .018)], T.MOULURE, 8)
    T.coll((gx - .04, ty0, Z1), (gx + .04, sy1 - .1, Z1 + 1.1), K), T.coll((xs0, ty0 - .04, Z1), (xs1, ty0 + .04, Z1 + 1.1), K)

    # ---------------- rez-de-chaussée
    C.piece(ha + .08, hb - .08, y0, y1, Z0, zc1, T.MUR_HALL, T.CARREAUX)
    C.piece(grand[0], grand[1], y0, ym - .08, Z0, zc1, T.MUR_SALON)
    C.piece(grand[0], grand[1], ym + .08, y1, Z0, zc1, T.MUR_MANGER)
    C.piece(mince[0], mince[1], y0, ym - .08, Z0, zc1, T.MUR_BUREAU)
    C.piece(mince[0], mince[1], ym + .08, y1, Z0, zc1, T.MUR_HALL, T.CARREAUX)

    def cote(axe_x, ya, yb, mat, z0, z1, portes):
        """Mur entre le hall et une pièce : la face côté hall garde la couleur du hall."""
        hall_a = (axe_x < px)                                                      # le hall est du côté +x de ce mur
        C.cloison(1, axe_x, ya, yb, z0, z1, mat if hall_a else T.MUR_HALL, T.MUR_HALL if hall_a else mat, portes)

    cote(xg, y0, ym, T.MUR_SALON, Z0, zc1, [(y0 + 1.6, 1.8, 3.0)])
    cote(xg, ym, y1, T.MUR_MANGER, Z0, zc1, [(y1 - 1.5, 1.3, 2.9)])
    cote(xm, y0, y1, T.MUR_BUREAU, Z0, zc1, [(y0 + 1.35, 1.2, 2.8), (y1 - .85, 1.0, 2.7)])
    C.cloison(0, ym, grand[0], grand[1], Z0, zc1, T.MUR_SALON, T.MUR_MANGER, [((grand[0] + grand[1]) / 2, 2.2, 3.1)])
    C.cloison(0, ym, mince[0], mince[1], Z0, zc1, T.MUR_BUREAU, T.MUR_HALL, [])
    _salon(C, grand[0], grand[1], y0, ym - .08, Z0, zc1, cg, y0 + 3.65)
    _manger(C, grand[0], grand[1], ym + .08, y1, Z0, zc1)
    # hall
    cl = xg + petit * .36                                                          # contre le mur de la grande aile, côté hall
    vh = math.pi if petit < 0 else 0.
    tapis(T, B, px - .5, y0 + .5, px + .5, y1 - .6, Z0 + .006, T.TAPIS_T)
    C.pose("ClassicConsole_01", cl, y0 + 4.6, Z0, vh, .85)
    C.pose("ornate_mirror_01", xg + petit * .11, y0 + 4.6, Z0 + 1.3, vh, 1.8, False)
    C.pose("potted_plant_04", cl, y0 + 4.2, Z0 + .82, 0., 1.6, False)
    C.pose("marble_bust_01", cl, y0 + 5.0, Z0 + .82, vh, .8, False)
    C.pose("vintage_grandfather_clock_01", xg + petit * .3, y1 - 3.4, Z0, vh)
    C.pose("fancy_picture_frame_02", xg + petit * .1, y0 + 6.3, Z0 + 1.8, vh, 1.8, False)
    C.lustre("lantern_chandelier_01", px + out * .5, y0 + 1.7, zc1, 9.)
    C.lampe(px + out * .6, y1 - 1.0, zc1 - .7, 5.)
    # petite aile : bibliothèque devant, office derrière
    mx0, mx1 = mince
    xe = mx0 if petit < 0 else mx1
    s = -petit
    vm = 0. if s > 0 else math.pi
    bx = (mx0 + mx1) / 2
    C.pose("wooden_bookshelf_worn", bx, ym - .4, Z0)
    C.pose("ArmChair_01", xe + s * .75, y0 + 3.4, Z0, vm)
    if mx1 - mx0 > 3.:
        C.pose("wooden_bookshelf_worn", xe + s * .33, ym - 1.6, Z0, vm)
    C.lampe(bx, y0 + 2.5, zc1 - .5, 7.)
    C.pose("round_wooden_table_01", bx, ym + 1.7, Z0, 0., .7)
    C.pose("WoodenChair_01", bx, ym + 2.5, Z0, -math.pi / 2, .48, False)
    C.pose("painted_wooden_cabinet", bx, ym + .5, Z0, math.pi / 2)
    C.lampe(bx, ym + 1.7, zc1 - .6, 6.)

    # ---------------- étage
    C.piece(ha + .08, hb - .08, y0, ty0, Z1, zc2, T.MUR_HALL)
    T.monde(B, (min(xo, xg), ty0, Z1 - .02), (max(xo, xg), y1, Z1 + .004), T.PARQUET)
    T.monde(B, (xs0, sy1, Z1 - .02), (xs1, y1, Z1 + .004), T.PARQUET)
    T.mur(B, 0, y1 - .04, .04, ha + .08, hb - .08, Z1, zc2, T.MUR_HALL, m["arriere"])
    # au fond du hall, un voile tiré devant la fenêtre, à chaque étage : vue de l'intérieur, la vitre nue faisait un trou noir
    for x, w, zb, zt in m["arriere"]:
        if ha < x < hb:
            voile = T.uni("gd_int_voile", (.72, .69, .60), .9) if "gd_int_voile" not in T.NOMS else T.NOMS.index("gd_int_voile")
            n = 14
            for i in range(n):
                u0, u1 = x - w / 2 - .04 + (w + .08) * i / n, x - w / 2 - .04 + (w + .08) * (i + 1) / n
                d0, d1 = (y1 - .075 - .025 * (i % 2)), (y1 - .075 - .025 * ((i + 1) % 2))
                B.faces([(u0, d0, zb - .02), (u1, d1, zb - .02), (u1, d1, zt + .02), (u0, d0, zt + .02)], [(0, 1, 2, 3)], [((0, 0), (.1, 0), (.1, 2), (0, 2))], voile)
            B.poutre((x - w / 2 - .12, y1 - .09, zt + .07), (x + w / 2 + .12, y1 - .09, zt + .07), .025, .025, T.LAITON if hasattr(T, "LAITON") else voile)
    C.piece(grand[0], grand[1], y0, ym - .08, Z1, zc2, T.MUR_CHAMBRE)
    C.piece(grand[0], grand[1], ym + .08, y1, Z1, zc2, T.MUR_SALON)
    C.piece(mince[0], mince[1], y0, y1, Z1, zc2, T.MUR_BUREAU)
    cote(xg, y0, ym, T.MUR_CHAMBRE, Z1, zc2, [(y0 + 1.6, 1.2, 2.7)])
    cote(xg, ym, y1, T.MUR_SALON, Z1, zc2, [(y1 - 1.5, 1.1, 2.7)])
    cote(xm, y0, y1, T.MUR_BUREAU, Z1, zc2, [(y0 + 1.35, 1.0, 2.6)])
    C.cloison(0, ym, grand[0], grand[1], Z1, zc2, T.MUR_CHAMBRE, T.MUR_SALON, [])
    gx0, gx1 = grand
    ge = gx0 if cg < 0 else gx1
    sg = -cg
    cx = (gx0 + gx1) / 2
    face = 0. if sg > 0 else math.pi
    by = y0 + 3.65
    tapis(T, B, cx - 1.6, by - 1.4, cx + 1.6, by + 1.4, Z1 + .006, T.TAPIS_T)
    C.pose("GothicBed_01", ge + sg * 1.15, by, Z1, face)
    for dy in (-1.1, 1.1):
        C.pose("ClassicNightstand_01", ge + sg * .35, by + dy, Z1, face)
        C.abatjour(ge + sg * .35, by + dy, Z1 + .7, 3.5)
    C.pose("GothicCommode_01", cx, ym - .55, Z1)
    C.pose("ornate_mirror_01", cx, ym - .11, Z1 + 1.45, -math.pi / 2, 1.6, False)
    C.pose("ArmChair_01", gx0 + .8 if cg > 0 else gx1 - .8, y0 + .9, Z1, math.pi / 2)
    for x in m["X"]:
        if gx0 + .5 < x < gx1 - .5:
            rideaux(T, F, x, y0 + .02, Z1, 2.75, T.VELOURS_VERT)
    C.lustre("Chandelier_02", cx, by, zc2, 9.)
    C.pose("old_bed_frame", ge + sg * 1.1, y1 - 2.6, Z1, face)
    T.monde(F, (min(ge + sg * .15, ge + sg * 2.0), y1 - 3.0, Z1 + .42), (max(ge + sg * .15, ge + sg * 2.0), y1 - 2.2, Z1 + .66), T.LINGE)
    C.pose("ClassicNightstand_01", ge + sg * .35, y1 - 1.55, Z1, face)
    C.abatjour(ge + sg * .35, y1 - 1.55, Z1 + .7, 4.)
    C.lampe(cx, (ym + y1) / 2, zc2 - .6, 6.)
    # salle de bains : baignoire à pieds, table de toilette
    tx, ty = bx, y1 - 1.7
    A = [(Z1 + .14, .28, .62), (Z1 + .34, .38, .78), (Z1 + .62, .42, .84)]
    for (za, ra, sa), (zb, rb, sb) in zip(A, A[1:]):
        for i in range(20):
            a, b = i * math.tau / 20, (i + 1) * math.tau / 20
            q = [(tx + ra * math.cos(a), ty + sa * math.sin(a), za), (tx + ra * math.cos(b), ty + sa * math.sin(b), za), (tx + rb * math.cos(b), ty + sb * math.sin(b), zb), (tx + rb * math.cos(a), ty + sb * math.sin(a), zb)]
            T.pan(F, q, T.PORCELAINE), T.pan(F, q[::-1], T.PORCELAINE)
    T.pan(F, [(tx + .28 * math.cos(i * math.tau / 20), ty + .62 * math.sin(i * math.tau / 20), Z1 + .14) for i in range(20)], T.PORCELAINE)
    F.tube([(tx + .43 * math.cos(a), ty + .85 * math.sin(a), Z1 + .63) for a in np.linspace(0, 2 * math.pi, 33)], .025, T.PORCELAINE, 8)
    for u in (-.25, .25):
        for v in (-.5, .5):
            F.tube([(tx + u, ty + v, Z1 + .18), (tx + u * 1.2, ty + v * 1.1, Z1)], .025, T.LAITON, 6)
    T.coll((tx - .45, ty - .88, Z1), (tx + .45, ty + .88, Z1 + .65), K)
    C.pose("round_wooden_table_01", bx, y0 + 3.4, Z1, 0., .55)
    C.pose("WoodenChair_01", bx, y0 + 4.1, Z1, -math.pi / 2, .45, False)
    C.lampe(bx, y0 + 4., zc2 - .6, 5.)
    C.lampe(px, y0 + 2.0, zc2 - .6, 6.)
    C.points["haut"] = [px + out * .3, y1 - 1.2, Z1]
    C.points["hall"] = [px + out * .4, y0 + .9, Z0]
    C.points["lit"] = [cx + .3, by + 1.9, Z1]


def _cottage(C):
    T, B, K, m = C.T, C.B, C.K, C.m
    x0, x1, y0, y1 = C.x0, C.x1, C.y0, C.y1
    Z0, zc = m["Z0"], m["Z1"] - .08
    ym = y0 + 4.6
    C.piece(x0, x1, y0, ym - .08, Z0, zc, T.MUR_SALON)
    C.piece(x0, .6, ym + .08, y1, Z0, zc, T.MUR_MANGER)
    C.piece(.76, x1, ym + .08, y1, Z0, zc, T.MUR_CHAMBRE)
    T.monde(B, (x0, y0, zc), (x1, y1, zc + .06), T.PLATRE)
    T.coll((x0, y0, Z0 - .2), (x1, y1, Z0), K)
    C.cloison(0, ym, x0, .68, Z0, zc, T.MUR_SALON, T.MUR_MANGER, [(-2.4, 1.8, 2.75)])
    C.cloison(0, ym, .68, x1, Z0, zc, T.MUR_SALON, T.MUR_CHAMBRE, [(2.2, 1.1, 2.6)])
    C.cloison(1, .68, ym, y1, Z0, zc, T.MUR_MANGER, T.MUR_CHAMBRE, [])
    _salon(C, x0, x1, y0, ym - .08, Z0, zc, 1, y0 + 2.2)
    _manger(C, x0, .6, ym + .08, y1, Z0, zc)
    C.pose("GothicBed_01", x1 - 1.15, ym + 2.2, Z0, math.pi)
    C.pose("ClassicNightstand_01", x1 - .35, ym + 3.35, Z0, math.pi)
    C.abatjour(x1 - .35, ym + 3.35, Z0 + .7, 4.)
    C.pose("GothicCommode_01", 1.4, y1 - .6, Z0)
    C.pose("fancy_picture_frame_01", 3.0, y1 - .07, Z0 + 1.7, -math.pi / 2, 1.8, False)
    C.abatjour(1.4, y1 - .6, Z0 + 1.34, 5.)
    C.pose("vintage_grandfather_clock_01", x1 - .3, ym - .55, Z0, math.pi)
    C.points["hall"] = [m["px"], y0 + .9, Z0]


def interieur(T, nom, m, M):
    court = nom.replace("gd_maison_", "").replace("gd_", "")
    C = Chantier(T, m, M)
    (_cottage if m["style"] == "cottage" else _grande)(C)
    T.ecrit(f"gd_int_{court}", C.B)
    T.ecrit(f"gd_meub_{court}", C.F)
    W = m["W"]
    return dict(copies=C.copies, lampes=C.lampes, boites=C.K, points=C.points, mailles=[f"gd_int_{court}", f"gd_meub_{court}"], boite=[[-W / 2, m["G"], 0], [W / 2, m["G"] + m["D"], m["Z2"]]])
