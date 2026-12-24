"""Maison créole du bayou (M21), d'après la photo de l'utilisateur du 23/12/2026 : rez-de-chaussée à grosses colonnes enduites, étage à colonnettes de bois,
galeries sur les quatre côtés, toit d'ardoises à quatre pentes. Avec son jardin, sa berge et les animaux. Appelé par bayou_blender.py.
Repère local : x le long de la façade (0 au milieu), y vers l'arrière (0 au bord de la galerie), z depuis le sol. La façade regarde l'eau (+y du monde).
"""
import math
import random
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

B = sys.modules["__main__"]                 # bayou_blender : Maille, matériaux, copies
RACINE = Path(__file__).resolve().parent.parent
# trois maisons d'après les photos de l'utilisateur ; angle : rotation (degrés) autour du milieu de la galerie avant ; bas : colonnes enduites, caisse de brique chaulée ou piles de brique
MAISONS = [
    dict(nom="planteur", centre=(52., 7.), angle=0, W=17., D=13., G=2.6, Z1=3.55, nx=7, ny=6, bas="colonnes", mur=(.66, .47, .25), haut="enduit", bois=(.50, .50, .44), volet=(.115, .165, .15),
         toit=(.125, .13, .145), lucarnes=(), cheminees=((-3.6, 7.6), (3.6, 7.6)), escalier="droite"),
    dict(nom="blanche", centre=(93., 5.5), angle=-32, W=13.5, D=11.5, G=2.1, Z1=3.25, nx=6, ny=5, bas="caisse", mur=(.78, .74, .66), haut="bardeau", bois=(.74, .72, .65), volet=(.035, .085, .05),
         toit=(.20, .145, .105), lucarnes=(), cheminees=((.6, 5.2),), escalier="gauche"),
    dict(nom="piles", centre=(7., 4.5), angle=14, W=15., D=12.4, G=2.4, Z1=2.95, nx=6, ny=6, bas="piles", mur=(.60, .45, .28), haut="enduit", bois=(.36, .31, .24), volet=(.07, .09, .085),
         toit=(.10, .11, .125), lucarnes=(-3.1, 0., 3.1), cheminees=((-4.2, 7.2), (4.2, 7.2)), escalier="centre")]
H2 = 3.4                                    # du plancher de l'étage à l'égout


def regle(S):
    """Rend S la maison en cours (repère local et cotes)."""
    global CENTRE, ANGLE, W, D, G, Z1, ZE, SPEC
    SPEC, CENTRE, ANGLE = S, S["centre"], math.pi + math.radians(S["angle"])
    W, D, G, Z1 = S["W"], S["D"], S["G"], S["Z1"]
    ZE = Z1 + H2


def vers_monde(p):
    c, s = math.cos(ANGLE), math.sin(ANGLE)
    return Vector((CENTRE[0] + c * p[0] - s * p[1], CENTRE[1] + s * p[0] + c * p[1], B.hauteur(*CENTRE) + p[2]))


def local(S, x, y):
    a = math.pi + math.radians(S["angle"])
    dx, dy = x - S["centre"][0], y - S["centre"][1]
    return math.cos(a) * dx + math.sin(a) * dy, -math.sin(a) * dx + math.cos(a) * dy


def emprise(x, y, marge=.4):
    """Vrai si (x, y) du monde est sous une maison, un escalier ou une allée."""
    for S in MAISONS:
        lx, ly = local(S, x, y)
        w, d, e = S["W"] / 2, S["D"], S["escalier"]
        if abs(lx) < w + marge and -marge < ly < d + marge or abs(lx) < .85 and -11.5 < ly < 0:
            return True
        if e == "centre" and abs(lx) < 1.7 and -5.5 < ly < 0 or e != "centre" and w - .5 < lx * (1 if e == "droite" else -1) < w + 5.3 and -.2 < ly < 2:
            return True
    return False


def plat(x, y):
    """1 sur le terre-plein d'une maison, 0 au loin."""
    v = 0
    for S in MAISONS:
        lx, ly = local(S, x, y)
        v = max(v, 1 - max(abs(lx) - S["W"] / 2 - 1.5, -1 - ly, ly - S["D"] - 1) / 4)
    return min(1, max(0, v))


class Bati(B.Maille):
    def boite(self, x0, x1, y0, y1, z0, z1, mat=0):
        for P, (a, b) in ((((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)), (0, 2)), (((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)), (0, 2)),
                          (((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)), (1, 2)), (((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)), (1, 2)),
                          (((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)), (0, 1)), (((x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)), (0, 1))):
            self.ajoute(P, [(0, 1, 2, 3)], [(p[a], p[b]) for p in P], mat)

    def tourne(self, x, y, profil, mat=0, cotes=24):
        """Pièce tournée : (z, rayon)."""
        z = [p[0] + 1e-4 * i for i, p in enumerate(profil)]
        self.tube([(x, y, q) for q in z], [p[1] for p in profil], cotes, mat, 1.)

    def tourne_repere(self, depuis, rot, dx, dy):
        """Tourne puis déplace les sommets ajoutés depuis l'indice `depuis` (de self.v)."""
        c, s = math.cos(rot), math.sin(rot)
        for i in range(depuis, len(self.v)):
            v = self.v[i].copy()
            self.v[i] = np.stack([c * v[:, 0] - s * v[:, 1] + dx, s * v[:, 0] + c * v[:, 1] + dy, v[:, 2]], 1)


# ------------------------------------------------------------------ matériaux
def ilot(t):
    g = t.nodes.new("ShaderNodeNewGeometry")
    return g.outputs["Random Per Island"]


def mat_ville(nom, tex, teinte, force=.6, zoom=.5, relief=.8, ilots=0., pied=False, rug=None, taches=.45):
    """Matière de assets/textures (celles de la ville : diff, nor OpenGL, rough), teintée ; à défaut, couleur unie."""
    m, t, b = B.noeuds(nom)
    d, c = RACINE / "assets" / "textures" / tex, teinte
    if (d / "diff.jpg").exists():
        u, mp = t.nodes.new("ShaderNodeTexCoord"), t.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (zoom,) * 3
        B.lie(t, u.outputs["UV"], mp.inputs[0])
        img = B.image(t, d / "diff.jpg", True, mp.outputs[0])
        gris = t.nodes.new("ShaderNodeRGBToBW")
        B.lie(t, img, gris.inputs[0])
        k = B.calc(t, "ADD", B.calc(t, "MULTIPLY", gris.outputs[0], 1.5 * force), 1 - .55 * force)
        cc = t.nodes.new("ShaderNodeCombineColor")
        for i in range(3):
            B.lie(t, B.calc(t, "MULTIPLY", k, teinte[i]), cc.inputs[i])
        c = cc.outputs[0]
        n = t.nodes.new("ShaderNodeNormalMap")
        n.inputs["Strength"].default_value = relief
        B.lie(t, B.image(t, d / "nor.jpg", False, mp.outputs[0]), n.inputs["Color"]), B.lie(t, n.outputs[0], b.inputs["Normal"])
        if rug is None:
            B.lie(t, B.image(t, d / "rough.jpg", False, mp.outputs[0]), b.inputs["Roughness"])
    if rug is not None:
        b.inputs["Roughness"].default_value = rug
    if ilots:
        c = B.melange(t, B.calc(t, "MULTIPLY", ilot(t), ilots), c, tuple(q * .35 for q in teinte))
    c = B.melange(t, B.calc(t, "MULTIPLY", B.rampe(t, B.bruit(t, .9, 8.), .48, .72), taches), c, tuple(q * .62 for q in teinte))          # taches et coulures
    if pied:       # humidité et mousse remontant du sol
        z = B.calc(t, "ADD", B.position(t, 2), B.calc(t, "MULTIPLY", B.bruit(t, 1.8, 6.), .9))
        c = B.melange(t, B.calc(t, "MULTIPLY", B.rampe(t, z, 2.25, 1.35), .65), c, (.12, .13, .055))
    if hasattr(c, "links"):
        B.lie(t, c, b.inputs["Base Color"])
    else:
        b.inputs["Base Color"].default_value = (*c, 1)
    return m


def mat_uni(nom, c, rug=.5, metal=0., emis=0.):
    m, t, b = B.noeuds(nom)
    b.inputs["Base Color"].default_value = (*c, 1)
    b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = rug, metal
    if emis:
        b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (*c, 1), emis
    return m


# ------------------------------------------------------------------ maison
def porte(M, x, y, z, w, h, sens, m, rng, ouverte=True):
    """Porte-fenêtre dans le plan y (sens = -1 : dehors vers -y) : cadre, deux vantaux vitrés, imposte, rideaux, persiennes rabattues ou entrebâillées."""
    BOIS, VERRE, NOIR, VOLET, LUEUR, RIDEAU = m
    y0 = y
    e = lambda a, b: (min(y0 + sens * a, y0 + sens * b), max(y0 + sens * a, y0 + sens * b))
    for a, b, c, d in ((x - w / 2 - .09, x - w / 2, z, z + h + .09), (x + w / 2, x + w / 2 + .09, z, z + h + .09), (x - w / 2 - .14, x + w / 2 + .14, z + h, z + h + .13)):
        M.boite(a, b, *e(-.12, .05), c, d, BOIS)
    M.boite(x - w / 2, x + w / 2, *e(-.2, .06), z - .05, z + .02, BOIS)
    for sg in (-1, 1):
        a, b = (x - w / 2 + .01, x - .01) if sg < 0 else (x + .01, x + w / 2 - .01)
        for c, d in ((a, a + .07), (b - .07, b)):
            M.boite(c, d, *e(-.11, -.065), z + .03, z + h - .02, BOIS)
        for c, d in ((z + .03, z + .17), (z + .62, z + .70), (z + h - .1, z + h - .02)):
            M.boite(a, b, *e(-.105, -.07), c, d, BOIS)
        M.boite(a + .06, b - .06, *e(-.098, -.08), z + .15, z + .64, BOIS)
        for k in range(1, 4):
            zz = z + .7 + (h - .8) * k / 4
            M.boite(a + .06, b - .06, *e(-.103, -.075), zz - .012, zz + .012, BOIS)
        M.boite((a + b) / 2 - .011, (a + b) / 2 + .011, *e(-.103, -.075), z + .7, z + h - .1, BOIS)
        M.boite(a + .06, b - .06, *e(-.092, -.088), z + .7, z + h - .1, VERRE)
        # rideau tiré sur le côté
        xs = np.linspace(a if sg < 0 else b, (a if sg < 0 else b) - sg * w * .24 * rng.uniform(.7, 1.3), 13)
        P = [(q, y0 - sens * (.22 + .03 * math.sin(i * 2.1)), zz) for zz in (z + .05, z + h) for i, q in enumerate(xs)]
        M.ajoute(P, [(i, i + 1, i + 14, i + 13) for i in range(12)], mat=RIDEAU)
        # persienne : cadre et lames inclinées
        dep, wv = len(M.v), w / 2 + .02
        M.boite(0, .06, -.02, .02, z + .02, z + h, VOLET), M.boite(wv - .06, wv, -.02, .02, z + .02, z + h, VOLET)
        for c in (z + .02, z + h * .47, z + h - .09):
            M.boite(.05, wv - .05, -.02, .02, c, c + .09, VOLET)
        n = int((h - .2) / .052)
        for i in range(n):
            zz = z + .13 + i * (h - .24) / n
            M.ajoute([(.05, -.018, zz), (wv - .05, -.018, zz), (wv - .05, .018, zz + .036), (.05, .018, zz + .036)], [(0, 1, 2, 3), (3, 2, 1, 0)], mat=VOLET)
        # charnière au bord de la baie ; rabattue contre le mur (180°) ou à demi ouverte
        ang = rng.choice((172, 172, 172, 130, 168)) if ouverte else 1
        a_ = math.radians(ang)
        if sens < 0:
            rot = (-a_ if sg < 0 else math.pi + a_)
        else:
            rot = (a_ if sg < 0 else math.pi - a_)
        M.tourne_repere(dep, rot, x + sg * (w / 2 + .03), y0 + sens * .075)


def mur(M, a0, a1, z0, z1, baies, mat, y, ep=.32, bardeau=False, dedans=None):
    """Mur dans le plan y (épaisseur vers +y local), percé de baies (centre, largeur, bas, hauteur) ; dedans : matière de la face intérieure."""
    def pan(a, b, c, d):
        if b - a < .005 or d - c < .005:
            return
        M.boite(a, b, y, y + ep, c, d, mat)
        if dedans is not None:
            M.boite(a, b, y + ep, y + ep + .015, c, d, dedans)
        if bardeau:
            n = max(1, round((d - c) / .15))
            for i in range(n):
                u, v = c + (d - c) * i / n, c + (d - c) * (i + 1) / n
                M.ajoute([(a, y - .028, u), (b, y - .028, u), (b, y - .004, v + .01), (a, y - .004, v + .01), (a, y, u), (b, y, u)], [(0, 1, 2, 3), (4, 5, 1, 0)], [(a, u), (b, u), (b, v), (a, v), (a, u), (b, u)], mat)
    x = a0
    for c, w, b, h in sorted(baies):
        pan(x, c - w / 2, z0, z1), pan(c - w / 2, c + w / 2, z0, b), pan(c - w / 2, c + w / 2, b + h, z1)
        x = c + w / 2
    pan(x, a1, z0, z1)


def balustrade(M, p, q, z, mat, rng):
    """Garde-corps de p à q (parallèle à un axe)."""
    L = math.dist(p, q)
    ux, uy = (q[0] - p[0]) / L, (q[1] - p[1]) / L
    r = lambda s0, s1, e, a, b: M.boite(*sorted((p[0] + ux * s0 - abs(uy) * e, p[0] + ux * s1 + abs(uy) * e)), *sorted((p[1] + uy * s0 - abs(ux) * e, p[1] + uy * s1 + abs(ux) * e)), a, b, mat)
    r(0, L, .045, z + .93, z + .985), r(0, L, .028, z + .86, z + .90), r(0, L, .03, z + .1, z + .15)
    n = int(L / .125)
    for i in range(1, n):
        s = i * L / n
        if rng.random() > .006:                        # un barreau manque ici ou là
            r(s - .014, s + .014, .014, z + .15, z + .87)


def toit(M, mat, sous, rng):
    hx, hy, cy = W / 2 + .5, D / 2 + .5, D / 2
    H, r = hy * math.tan(math.radians(36)), hx - hy
    A = [(-hx, cy - hy), (hx, cy - hy), (hx, cy + hy), (-hx, cy + hy)]
    S = [(-r, cy), (r, cy)]
    for a, b, sa, sb in ((0, 1, 0, 1), (1, 2, 1, 1), (2, 3, 1, 0), (3, 0, 0, 0)):
        pa, pb, qa, qb = (np.array((*A[a], ZE)), np.array((*A[b], ZE)), np.array((*S[sa], ZE + H)), np.array((*S[sb], ZE + H)))
        M.ajoute([pa, pb, qb, qa], [(0, 1, 2, 3), (3, 2, 1, 0)], mat=sous)
        u = (pb - pa) / np.linalg.norm(pb - pa)
        mi = (qa + qb) / 2 - (pa + pb) / 2
        g = mi - u * (mi @ u)
        L = np.linalg.norm(g)
        g /= L
        n = np.cross(u, g)
        rang, l = .185, .235
        for i in range(int(L / rang)):
            t = i * rang / L
            x0 = (qa - pa) @ u * t
            x1 = (pb - pa) @ u + (qb - pb) @ u * t
            x = x0 - l * (.5 if i % 2 else 0) - rng.uniform(0, .02)
            while x < x1:
                c, d = max(x, x0) + .003, min(x + l, x1) - .003
                x += l
                if d - c < .02 or rng.random() < .003:
                    continue
                s, k = i * rang + rng.gauss(0, .006), .030 + rng.uniform(0, .012)
                tl = rng.gauss(0, .006)
                P = [pa + u * c + g * (s + tl) + n * k, pa + u * d + g * (s - tl) + n * k, pa + u * d + g * (s + rang * 1.7) + n * .012, pa + u * c + g * (s + rang * 1.7) + n * .012,
                     pa + u * c + g * (s + tl) + n * (k - .013), pa + u * d + g * (s - tl) + n * (k - .013)]
                M.ajoute(P, [(0, 1, 2, 3), (4, 5, 1, 0)], [(c, s), (d, s), (d, s + .3), (c, s + .3), (c, s), (d, s)], mat)
        M.tube([pa + n * .03, qa + n * .03], [.055, .055], 8, sous, .5)
    M.tube([(-r - .05, cy, ZE + H + .02), (r + .05, cy, ZE + H + .02)], [.075, .075], 8, sous, .5)
    return H


def escalier(M, larg, mats):
    """Volée de bois : arrivée à l'étage en x = 0, descend vers +x, large de `larg` en y. Rend la longueur au sol."""
    BOI, PLA = mats
    n = round(Z1 / .178)
    p, bas = .265, .265 * n + .1
    for i in range(n):
        z, x = Z1 * (n - i) / (n + 1), p * (i + .3)
        M.boite(x, x + .30, 0, larg, z - .02, z + .02, PLA)
    for y in (-.05, larg):
        M.ajoute([(0, y, Z1 - .32), (0, y, Z1), (bas, y, .32), (bas, y, 0), (0, y + .05, Z1 - .32), (0, y + .05, Z1), (bas, y + .05, .32), (bas, y + .05, 0)],
                 [(0, 1, 2, 3), (7, 6, 5, 4), (1, 5, 6, 2), (0, 3, 7, 4)], mat=BOI)
        M.tube([(0, y + .02, Z1 + .95), (bas, y + .02, 1.05)], [.035, .035], 8, BOI, .5)
        for i in range(2 * n):
            x = p * i / 2 + .12
            if x < bas:
                z = Z1 * (1 - x / bas) + .1
                M.boite(x - .013, x + .013, y + .007, y + .033, z, z + .87, BOI)
        M.boite(bas - .06, bas + .06, y - .04, y + .08, -.1, 1.2, BOI)
    return bas


def lucarne(M, x, mats, pm, rng):
    BOI, ARD, PLA, VER = mats
    pente = math.tan(math.radians(36))
    y, l, h = 1.7, .62, 1.3
    z = ZE + (y + .5) * pente
    for s in (-1, 1):
        M.boite(x + s * l - .05, x + s * l + .05, y, y + 2.5, z - .25, z + h, BOI)
        M.boite(x + s * (l - .13) - .05, x + s * (l - .13) + .05, y - .04, y + .06, z - .05, z + h, BOI)
    M.boite(x - l - .1, x + l + .1, y - .08, y + .06, z - .1, z + .04, BOI), M.boite(x - l - .1, x + l + .1, y - .08, y + .06, z + h - .1, z + h, BOI)
    M.boite(x - l + .1, x + l - .1, y + .01, y + .02, z + .04, z + h - .1, VER)
    for k in range(1, 4):
        M.boite(x - l + .1, x + l - .1, y - .01, y + .03, z + h * k / 4 - .012, z + h * k / 4 + .012, BOI)
    M.boite(x - .013, x + .013, y - .01, y + .03, z, z + h - .1, BOI)
    f = z + h + .5
    M.ajoute([(x - l - .1, y - .02, z + h), (x + l + .1, y - .02, z + h), (x, y - .02, f)], [(0, 1, 2)], mat=BOI)
    for s in (-1, 1):
        for i in range(5):
            u0, u1 = i / 5, (i + 1.3) / 5
            for j in range(16):
                ya, k = y - .16 + j * .2, .02 + rng.uniform(0, .008)
                q = lambda u, yy, e: (x + s * (l + .2) * (1 - u), yy, z + h - .06 + (.6) * u + e)
                P = [q(u0, ya, k), q(u0, ya + .195, k), q(min(1, u1), ya + .195, .006), q(min(1, u1), ya, .006)]
                M.ajoute(P, [(0, 1, 2, 3) if s > 0 else (3, 2, 1, 0)], [(a[1], a[2]) for a in P], ARD)
        M.ajoute([(x + s * (l + .2), y - .16, z + h - .08), (x, y - .16, z + h + .52), (x, y + 3, z + h + .52), (x + s * (l + .2), y + 3, z + h - .08)], [(0, 1, 2, 3), (3, 2, 1, 0)], mat=PLA)


def materiaux(S):
    n = S["nom"]
    enduit = mat_ville("m_enduit_" + n, "red_brick_03" if S["bas"] == "caisse" else "worn_plaster_wall", S["mur"], .75, .55 if S["bas"] == "caisse" else .32, .9, pied=True)
    haut = mat_ville("m_haut_" + n, "white_planks_clean", (.72, .66, .50), .35, .5, .3) if S["haut"] == "bardeau" else enduit
    colonne = mat_ville("m_colonne", "damaged_plaster", (.60, .53, .42), .7, .4, .7, pied=True)
    bois = mat_ville("m_bois_" + n, "white_planks_clean", S["bois"], .5, .5, .5)
    volet = mat_ville("m_volet_" + n, "green_metal_rust", S["volet"], .5, .7, .25, rug=.55)
    ardoise = mat_ville("m_ardoise_" + n, "green_metal_rust", (.34, .17, .085), .8, .5, .8, ilots=.85, rug=.5, taches=.7) if n == "piles" else mat_ville("m_ardoise_" + n, "roof_slates_03", S["toit"], .55, .4, .5, ilots=.75, rug=.5)
    planche = mat_ville("m_planche", "weathered_planks", (.30, .26, .20), .8, .5, 1., ilots=.4)
    bleu = mat_ville("m_plafond", "white_planks_clean", (.36, .52, .53), .4, .8, .5)            # « haint blue », bleu qui éloigne les esprits
    brique = bpy.data.materials.get("m_brique") or mat_ville("m_brique", "red_brick_03", (.36, .17, .11), .8, .55, 1.2)
    fer, lampe = bpy.data.materials.get("m_fer") or mat_uni("m_fer", (.02, .02, .02), .5, .8), bpy.data.materials.get("lanterne") or mat_uni("lanterne", (1., .55, .2), .4, 0, 1.)
    rideau = B.mat_feuille("m_rideau", (.62, .57, .46), (.70, .64, .52), .5, .9)
    dedans = mat_ville("m_dedans_" + n, "painted_plaster_wall", {"planteur": (.55, .60, .50), "blanche": (.70, .64, .50), "piles": (.42, .52, .55)}[n], .4, .4, .5, taches=.08)
    m, t, b = B.noeuds("m_verre")
    tr, mx, f = t.nodes.new("ShaderNodeBsdfTransparent"), t.nodes.new("ShaderNodeMixShader"), t.nodes.new("ShaderNodeFresnel")
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (.02, .02, .02, 1), .04
    B.lie(t, B.calc(t, "ADD", f.outputs[0], .05), mx.inputs[0]), B.lie(t, tr.outputs[0], mx.inputs[1]), B.lie(t, b.outputs[0], mx.inputs[2])
    B.lie(t, mx.outputs[0], t.nodes["Material Output"].inputs["Surface"])
    return [enduit, colonne, bois, volet, ardoise, planche, bleu, brique, fer, haut, dedans, lampe, rideau, m]


def maison(S, rng):
    regle(S)
    MATS = materiaux(S)
    END, COL, BOI, VOL, ARD, PLA, BLE, BRI, FER, HAU, DED, LAM, RID, VER = range(14)
    pm = (BOI, VER, None, VOL, None, RID)
    M = Bati()
    xb, y0, y1 = W / 2 - G, G, D - G
    M.boite(-W / 2 - .1, W / 2 + .1, -.1, D + .1, -.6, .10, BRI)
    k = xb / 5.9
    bx, by = tuple(x * k for x in (-4.55, -2.3, 0, 2.3, 4.55)), tuple(y0 + (y1 - y0) * f for f in (.2, .5, .8))
    caisse = S["bas"] == "caisse"
    for etage, (z, zt) in enumerate(((.1, Z1 - .15), (Z1 + .05, ZE + .1))):
        h = min(2.5, zt - z - .35)
        larg = lambda x: 1.5 if x == 0 else 1.12
        ex, ya, yb, mat, bar = (W / 2 - .12, .12, D - .12, END, False) if caisse and not etage else (xb, y0, y1, HAU if etage else END, bool(etage) and S["haut"] == "bardeau")
        baies = bx if not (caisse and not etage) else (-3.1, 3.1)
        ferme = .85 if caisse and not etage else .1
        d = (lambda: rng.random() > ferme)
        mur(M, -ex, ex, z, zt, [(x, larg(x), z, h) for x in baies], mat, ya, bardeau=bar, dedans=DED)
        dep = len(M.v)
        mur(M, -ex, ex, z, zt, [(x, 1.12, z, h) for x in baies], mat, 0, bardeau=bar, dedans=DED)
        for x in baies:
            porte(M, x, 0, z, 1.12, h, -1, pm, rng, d())
        M.tourne_repere(dep, math.pi, 0, yb)
        for x in baies:
            porte(M, x, ya, z, larg(x), h, -1, pm, rng, d())
        cy = [ya + (yb - ya) * f for f in ((.25, .55, .8) if caisse and not etage else (.2, .5, .8))]
        for sg in (-1, 1):
            dep = len(M.v)
            mur(M, ya, yb, z, zt, [(y, 1.05, z, h) for y in cy], mat, 0, bardeau=bar, dedans=DED)
            for y in cy:
                porte(M, y, 0, z, 1.05, h, -1, pm, rng, d())
            M.tourne_repere(dep, *((math.pi / 2, ex, 0) if sg > 0 else (-math.pi / 2, -ex, ya + yb)))
        M.boite(-ex + .3, ex - .3, ya + .3, yb - .3, z - .06, z + .012, PLA)                  # plancher et plafond des pièces
        M.boite(-ex + .3, ex - .3, ya + .3, yb - .3, zt - .02, zt + .01, DED)
        for i in range(int((yb - ya) / .7)):
            M.boite(-ex + .3, ex - .3, ya + .5 + i * .7, ya + .62 + i * .7, zt - .17, zt - .02, PLA)
    # plancher de l'étage, solives, plafonds bleus, corniche
    for k in range(int(W / .14)):
        x = -W / 2 + k * .14
        for a, c in (((-.05, G), (D - G, D + .05)) if abs(x) < xb else ((-.05, D + .05),)):
            M.boite(x + .003, x + .137, a, c, Z1 - .03 + rng.uniform(0, .004), Z1 + .01, PLA)
    for a, b_, c, d in ((-W / 2, W / 2, .0, .2), (-W / 2, W / 2, D - .2, D), (-W / 2, -W / 2 + .2, 0, D), (W / 2 - .2, W / 2, 0, D)):
        M.boite(a, b_, c, d, Z1 - .33, Z1 - .03, BOI), M.boite(a, b_, c, d, ZE - .3, ZE, BOI)
    for k in range(int(W / .62) + 1):
        x = -W / 2 + .1 + k * .62
        for a, c in ((.2, G), (D - G, D - .2)):
            M.boite(x, x + .08, a, c, Z1 - .24, Z1 - .04, BOI)
    M.boite(-W / 2 + .1, W / 2 - .1, .1, D - .1, ZE - .04, ZE - .01, BLE), M.boite(-W / 2 + .1, W / 2 - .1, .1, D - .1, Z1 - .05, Z1 - .035, BLE)
    M.boite(-W / 2 - .5, W / 2 + .5, -.5, D + .5, ZE - .06, ZE - .02, BOI)
    # colonnes ou piles
    X, Y = np.linspace(-W / 2 + .38, W / 2 - .38, S["nx"]), np.linspace(.38, D - .38, S["ny"])
    per = [(x, y) for x in X for y in (Y[0], Y[-1])] + [(x, y) for x in (X[0], X[-1]) for y in Y[1:-1]]
    e = Z1 - 3.55
    for x, y in per:
        if S["bas"] == "colonnes":
            M.boite(x - .44, x + .44, y - .44, y + .44, .0, .26, COL)
            M.tourne(x, y, [(.26, .43), (.31, .45), (.37, .43), (.40, .37), (.44, .355), (1.3, .35), (2.3 + e, .325), (2.72 + e, .30), (2.76 + e, .335), (2.80 + e, .30), (2.90 + e, .30), (2.96 + e, .37), (3.03 + e, .40)], COL, 32)
            M.boite(x - .42, x + .42, y - .42, y + .42, 3.03 + e, Z1 - .33, COL)
        elif S["bas"] == "piles":
            M.boite(x - .36, x + .36, y - .36, y + .36, 0, .3, BRI), M.boite(x - .30, x + .30, y - .30, y + .30, .3, Z1 - .45, BRI), M.boite(x - .35, x + .35, y - .35, y + .35, Z1 - .45, Z1 - .33, BRI)
        s_, c = .085, .075
        M.boite(x - s_, x + s_, y - s_, y + s_, Z1, Z1 + 1.0, BOI)
        M.tourne(x, y, [(Z1 + 1.0, .06), (Z1 + 1.03, .085), (Z1 + 1.07, .06), (Z1 + 1.12, c), (Z1 + 1.6, .078), (Z1 + 2.5, .06), (Z1 + 2.72, .055), (Z1 + 2.75, .08), (Z1 + 2.79, .055)], BOI, 14)
        M.boite(x - .1, x + .1, y - .1, y + .1, Z1 + 2.79, ZE - .29, BOI)
    esc = S["escalier"]
    for P in ([(x, Y[0]) for x in X], [(x, Y[-1]) for x in X], [(X[0], y) for y in Y], [(X[-1], y) for y in Y]):
        for p, q in zip(P, P[1:]):
            if esc == "centre" and p[1] == q[1] == Y[0] and p[0] < 0 < q[0]:
                continue
            if p[1] == Y[0] and q[1] != Y[0] and p[0] == {"droite": X[-1], "gauche": X[0]}.get(esc):
                balustrade(M, (p[0], p[1] + 1.32), q, Z1, BOI, rng)            # passage de l'escalier
            else:
                balustrade(M, (p[0] + .08 * (q[0] > p[0]), p[1] + .08 * (q[1] > p[1])), q, Z1, BOI, rng)
    dep = len(M.v)
    larg = X[len(X) // 2] - X[len(X) // 2 - 1] - .25 if esc == "centre" else 1.1
    escalier(M, larg, (BOI, PLA))
    M.tourne_repere(dep, *{"droite": (0, W / 2 - .15, .52), "gauche": (math.pi, -W / 2 + .15, 1.62), "centre": (-math.pi / 2, -larg / 2, .1)}[esc])
    H = toit(M, ARD, PLA, rng)
    for x in S["lucarnes"]:
        lucarne(M, x, (BOI, ARD, PLA, VER), pm, rng)
    for x, y in S["cheminees"]:
        M.boite(x - .42, x + .42, y - .3, y + .3, ZE + 1., ZE + H + 1.05, BRI), M.boite(x - .5, x + .5, y - .38, y + .38, ZE + H + .85, ZE + H + .97, BRI)
        for q in (-.2, .2):
            M.tourne(x + q, y, [(ZE + H + 1.05, .12), (ZE + H + 1.4, .1)], BRI, 12)
    y = -.56                                              # gouttière et descente
    M.tube([(-W / 2 - .5, y, ZE - .02), (W / 2 + .5, y, ZE - .07)], [.06, .06], 8, FER, .5)
    x = -W / 2 + .1 if esc != "gauche" else W / 2 - .1
    M.tube([(x, y, ZE - .06), (x, -.12, ZE - .45), (x, -.12, .2), (x, -.4, .08)], [.04] * 4, 8, FER, .5)
    # lanternes pendues sous les galeries
    lampes = []
    for z, xs in (((Z1 - .3, (-4.1, 0, 4.1)),) if not caisse else ()) + ((ZE - .1, (-2.73, 2.73)),):
        for x in xs:
            y, zz = G / 2, z - .55
            M.tube([(x, y, z), (x, y, zz + .24)], [.006, .006], 5, FER)
            for k in range(4):
                a = k * math.pi / 2 + math.pi / 4
                M.tube([(x + .10 * math.cos(a), y + .10 * math.sin(a), zz - .12), (x + .12 * math.cos(a), y + .12 * math.sin(a), zz + .13)], [.007, .007], 4, FER)
            M.tourne(x, y, [(zz + .13, .15), (zz + .17, .12), (zz + .24, .02)], FER, 4), M.tourne(x, y, [(zz - .15, .02), (zz - .12, .13)], FER, 4)
            M.tourne(x, y, [(zz - .1, .015), (zz - .06, .028), (zz, .022), (zz + .06, .003)], LAM, 8)
            lampes.append((x, y, zz))
    ob = B.pose(M.objet("maison", MATS, False))
    me = ob.data
    lisses = {COL, BOI, FER, BRI}
    for p in me.polygons:
        p.use_smooth = p.material_index in lisses and p.area < .2
    ob.location, ob.rotation_euler = vers_monde((0, 0, 0)), (0, 0, ANGLE)
    for i, l in enumerate(lampes):
        L = bpy.data.lights.new(f"lampe_{S['nom']}{i}", "POINT")
        L.color, L.shadow_soft_size = (1., .56, .24), .04
        o = B.pose(bpy.data.objects.new(f"lampe_{S['nom']}{i}", L))
        o.location = vers_monde((l[0], l[1], l[2] + .0))


# ------------------------------------------------------------------ plantes et objets
def fougere_boston(mat, rng, n=46, L=.62):
    """Fougère de galerie : longues frondes retombantes."""
    M = B.Maille()
    for _ in range(n):
        a, l, m0 = rng.uniform(0, 6.283), L * rng.uniform(.55, 1.1), rng.uniform(.25, 1.1)
        d, w = np.array([math.cos(a), math.sin(a), 0]), np.array([-math.sin(a), math.cos(a), 0])
        P = [d * l * f * (.95 - .25 * f) + np.array([0, 0, m0 * l * f - (1.05 + m0 * .6) * l * f * f]) for f in np.linspace(0, 1, 18)]
        for i in range(1, 18):
            e, g = P[i] - P[i - 1], .055 * math.sin(math.pi * min(1, .15 + .85 * i / 17)) + .006
            for s in (1, -1):
                q = P[i] + w * s * g + e * .5 + np.array([0, 0, -.012])
                M.ajoute([P[i - 1], q - e * .28, q + e * .1, P[i - 1] + e * .62], [(0, 1, 2, 3)])
    return M.objet("fougere", [mat])


def oreille(mats, rng, n=9, H=1.25):
    """Oreille d'éléphant (Colocasia) : grandes feuilles en coeur pendantes au bout de pétioles arqués."""
    M = B.Maille()
    for k in range(n):
        a, h, r = k * 2.4 + rng.uniform(-.4, .4), H * rng.uniform(.5, 1.1), rng.uniform(.2, .62)
        d, w = np.array([math.cos(a), math.sin(a), 0]), np.array([-math.sin(a), math.cos(a), 0])
        P = [d * r * f ** 1.7 + np.array([0, 0, h * math.sin(f * 1.45)]) for f in (0, .3, .6, .85, 1)]
        M.tube(P, [.018, .015, .012, .01, .008], 6, 0)
        L, o = rng.uniform(.38, .66), P[-1]
        ax = d * .62 + np.array([0, 0, -rng.uniform(.45, .85)])
        ax /= np.linalg.norm(ax)
        nz = np.cross(w, ax)
        n1, n2, V = 11, 6, []
        for i in range(n1):
            u = -.32 + 1.32 * i / (n1 - 1)
            g = L * .40 * max(0, math.sin(math.pi * min(1, ((u + .32) / 1.32) ** .62))) + .002
            for j in range(-n2, n2 + 1):
                s = j / n2
                creux = -.32 * (1 - abs(s)) if u < 0 and abs(s) < .35 else 0
                V.append(o + ax * L * (u if not creux else max(u, -.06)) + w * g * s + nz * L * (-.13 * abs(s) ** 1.5 + .012 * math.cos(j * 2.6 + i) - .10 * u * u))
        c = 2 * n2 + 1
        M.ajoute(V, [(i * c + j, i * c + j + 1, (i + 1) * c + j + 1, (i + 1) * c + j) for i in range(n1 - 1) for j in range(c - 1)], mat=1)
    return M.objet("oreille", mats)


def bananier(mats, rng):
    M = B.Maille()
    M.tube([(0, 0, -.1), (.03, 0, .8), (.05, .02, 1.7), (.05, .02, 2.2)], [.14, .11, .085, .05], 12, 0, .5)
    for k in range(9):
        a, L, m0 = k * 2.4, rng.uniform(1.4, 2.2), rng.uniform(.5, 1.35)
        d, w = np.array([math.cos(a), math.sin(a), 0]), np.array([-math.sin(a), math.cos(a), 0])
        F = np.linspace(0, 1, 26)
        P = [np.array([.05, .02, 2.1]) + d * L * f * (.9 - .15 * m0) + np.array([0, 0, L * (m0 * f - (.75 + .55 * m0) * f * f)]) for f in F]
        M.tube(P, list(.018 * (1 - F) + .003), 5, 0)
        for i in range(3, 25):
            g = .27 * math.sin(math.pi * min(1, .12 + .86 * (i - 3) / 22)) ** .6
            for s in (1, -1):                # limbe déchiré en lanières
                tb = rng.uniform(.05, .35)
                e = P[i + 1] - P[i] if i < 25 else P[i] - P[i - 1]
                b0, b1 = P[i] + w * s * g + np.array([0, 0, -g * tb]), P[i] + e * .93 + w * s * g + np.array([0, 0, -g * (tb + rng.uniform(-.05, .05))])
                M.ajoute([P[i], P[i] + e, b1, b0], [(0, 1, 2, 3)], mat=1)
    return M.objet("bananier", mats)


def jacinthe(mats, rng):
    """Jacinthe d'eau : rosette de feuilles vernies sur flotteurs, épi lavande parfois."""
    M = B.Maille()
    for k in range(12):
        a, h, r = k * 2.4, rng.uniform(.05, .17), rng.uniform(.05, .15)
        d, w = np.array([math.cos(a), math.sin(a), 0]), np.array([-math.sin(a), math.cos(a), 0])
        o = d * r + np.array([0, 0, h])
        M.tube([d * .02, d * r * .55 + np.array([0, 0, h * .35]), o], [.012, .016, .004], 6, 0)
        L, u = rng.uniform(.045, .075), d * .7 + np.array([0, 0, .7])
        V = [o] + [o + u * L * (1 - math.cos(q)) + w * L * .95 * math.sin(q) + np.cross(w, u) * -.012 * abs(math.sin(q)) for q in np.linspace(.5, 2 * math.pi - .5, 11)]
        M.ajoute(V, [(0, i, i + 1) for i in range(1, 11)], mat=0)
    if rng.random() < .6:
        M.tube([(0, 0, 0), (0, 0, .2)], [.006, .004], 5, 0)
        for k in range(14):
            a, z = k * 2.4, .13 + .009 * k
            d, w = np.array([math.cos(a), math.sin(a), .35]), np.array([-math.sin(a), math.cos(a), 0])
            o = np.array([0, 0, z])
            M.ajoute([o, o + d * .022 + w * .014, o + d * .042, o + d * .022 - w * .014], [(0, 1, 2, 3)], mat=1)
    return M.objet("jacinthe", mats)


def drap(mat, L, H, seed):
    M, n, k = B.Maille(), 26, 10
    V = [(-L / 2 + L * i / n, .05 * math.sin(i * .9 + seed) * (.3 + j / k) + .11 * (j / k) ** 1.5 * math.sin(seed + i * .25), -H * j / k) for j in range(k + 1) for i in range(n + 1)]
    M.ajoute(V, [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(k) for i in range(n)])
    return M.objet("drap", [mat])


# ------------------------------------------------------------------ animaux
def echassier(*a, **k):
    import bayou_nature
    return bayou_nature.echassier(*a, **k)


# ------------------------------------------------------------------ mise en place
def amenage(rng, f_herbe):
    regle(MAISONS[0])
    C, modele, copie = B.Maille, B.modele, B.copie
    sol0 = B.hauteur(*CENTRE)
    vert = B.mat_feuille("f_fougere", (.07, .17, .025), (.12, .23, .04), .45, .5)
    pal, ore = B.mat_feuille("f_banane", (.09, .20, .03), (.15, .26, .05), .5, .35), B.mat_feuille("f_oreille", (.045, .13, .025), (.09, .19, .04), .4, .35)
    jac, fle = B.mat_feuille("f_jacinthe", (.07, .19, .025), (.12, .25, .04), .35, .25), B.mat_feuille("f_lavande", (.42, .30, .62), (.55, .42, .72), .4, .6)
    linge = B.mat_feuille("f_linge", (.75, .73, .68), (.70, .72, .74), .35, .9)
    terre, corde = mat_uni("m_terre_cuite", (.34, .14, .07), .85), mat_uni("m_corde", (.25, .19, .11), .95)
    vieux = mat_ville("m_barque", "weathered_planks", (.26, .23, .18), .9, .6, 1.4)
    brique = bpy.data.materials["m_brique"]

    from bayou_decor import dessus, met
    # galeries : fougères en suspension et en pots, fauteuils à bascule, tables, paniers
    fou, petite = fougere_boston(vert, rng), fougere_boston(vert, rng, 34, .45)
    P = B.Maille()
    M = Bati()
    M.tourne(0, 0, [(0, .13), (.02, .15), (.24, .20), (.28, .225), (.33, .22), (.335, .19), (.29, .17)], 0, 18)
    pot = M.objet("pot", [terre])
    X = np.linspace(-W / 2 + .38, W / 2 - .38, 7)
    for i in range(6):
        x = (X[i] + X[i + 1]) / 2
        if i in (0, 2, 3, 5):
            copie(petite.data, vers_monde((x, .5, ZE - .95)), rng.uniform(0, 6), 1.5), copie(pot.data, vers_monde((x, .5, ZE - 1.2)), 0, .75)
            M = B.Maille()
            for k in range(3):
                M.tube([(x + .15 * math.cos(k * 2.09), .5 + .15 * math.sin(k * 2.09), ZE - .95), (x, .5, ZE - .3)], [.004, .004], 4)
            o = B.pose(M.objet("corde", [corde]))
            o.location, o.rotation_euler = vers_monde((0, 0, 0)), (0, 0, math.pi)
        if i != 3 and rng.random() < .85:
            copie(pot.data, vers_monde((X[i] + .75, .55, .1)), 0, 1.35), copie(fou.data, vers_monde((X[i] + .75, .55, .5)), rng.uniform(0, 6), 1.15)
    for x, z, a in ((-6.2, Z1 + .01, .5), (-5.0, Z1 + .01, -.3), (3.3, Z1 + .01, .2), (-3.6, .1, .4), (6.6, .1, -.5)):
        met("Rockingchair_01", (x, 1.35, z), a)
    met("side_table_01", (-5.6, 1.55, Z1 + .01)), met("vintage_oil_lamp", (-5.6, 1.55, Z1 + .01 + dessus("side_table_01")), 0, .7)
    met("wicker_basket_01", (1.4, 2.1, .1), .4), met("wine_barrel_01", (7.3, 2.0, .1)), met("wine_barrel_01", (7.35, 2.9, .1), 1.)
    met("wooden_stool_01", (-2.4, 1.6, .1), .3), met("round_wooden_table_01", (4.3, 1.4, .1)), met("WoodenChair_01", (3.4, 1.5, .1), 1.3), met("WoodenChair_01", (5.2, 1.3, .1), -1.4)
    met("potted_plant_02", (1.05, 2.2, .1)), met("potted_plant_02", (-1.05, 2.2, .1), 1.5)
    # allée de briques jusqu'au débarcadère
    M = Bati()
    for j in range(150):
        for i in range(7):
            if rng.random() < .95:
                xx, yy = -.72 + i * .21 + (.1 if j % 2 else 0), -.15 - j * .074
                w = vers_monde((xx, yy, 0))
                z = B.hauteur(w.x, w.y) - sol0 + rng.uniform(.005, .022)
                M.boite(xx, xx + .2, yy, yy + .068, z - .06, z, 0)
    o = B.pose(M.objet("allee", [brique], False))
    o.location, o.rotation_euler = vers_monde((0, 0, 0)), (0, 0, math.pi)
    # petit débarcadère, lanterne sur un poteau, cannes à pêche, casiers à crabes
    M, yb = Bati(), B.berge(CENTRE[0])
    for k in range(20):
        M.boite(-.8 + rng.uniform(-.03, .03), .8 + rng.uniform(-.03, .03), k * .17, k * .17 + .16, .46, .495, 0)
    for y in (.3, 1.8, 3.2):
        for s in (-1, 1):
            M.tube([(s * .72, y, -1.7), (s * .72, y, .95 if y > 3 else .62)], [.07, .06], 10, 0, .5)
    M.tube([(.72, 3.2, .9), (.72, 3.2, 2.2), (.72, 3.2, 2.35), (.45, 3.2, 2.4)], [.05, .045, .03, .02], 8, 0, .5)
    M.tourne(.45, 3.2, [(2.05, .02), (2.08, .09), (2.28, .10), (2.36, .02)], 1, 6), M.tourne(.45, 3.2, [(2.10, .02), (2.16, .035), (2.24, .005)], 2, 8)
    for k in range(3):
        M.tube([(-.6, 2.9 - .2 * k, .5), (-1.2 - .15 * k, 4.4, 1.75), (-1.7 - .2 * k, 5.6, 2.35)], [.011, .006, .002], 5, 0)
    for k in range(3):
        cx, cy = -.45 + .02 * k, .5 + (.62 if k == 1 else 0)
        z = .5 + (.36 if k == 2 else 0)
        for u in np.linspace(-.27, .27, 8):
            for a, b in (((cx + u, cy - .27), (cx + u, cy + .27)), ((cx - .27, cy + u), (cx + .27, cy + u))):
                for h in (0, .34):
                    M.tube([(*a, z + h), (*b, z + h)], [.004, .004], 3, 1)
            for a in ((cx + u, cy - .27), (cx + u, cy + .27), (cx - .27, cy + u), (cx + .27, cy + u)):
                M.tube([(*a, z), (*a, z + .34)], [.004, .004], 3, 1)
    o = B.pose(M.objet("debarcadere", [vieux, bpy.data.materials["m_fer"], bpy.data.materials["lanterne"]], False))
    o.location = (CENTRE[0], yb - .7, 0)
    L = bpy.data.lights.new("lampe_q", "POINT")
    L.color, L.shadow_soft_size = (1., .56, .24), .04
    B.pose(bpy.data.objects.new("lampe_q", L)).location = (CENTRE[0] + .45, yb - .7 + 3.2, 2.0)
    # vieille barque échouée dans les roseaux, à droite vu de l'eau, et pirogue amarrée
    b = B.pose(B.pirogue([vieux, vieux]))
    b.location, b.rotation_euler, b.scale = (43.5, B.berge(43.5) + .35, .02), (.10, -.03, .10), (1.05, 1.5, 1.35)
    b = B.pose(B.pirogue([vieux, vieux]))
    b.location, b.rotation_euler = (54.1, yb + 1.7, -.09), (0, .01, 1.5)
    # linge sur une corde, derrière à droite ; potager ; bois
    a_, b_ = vers_monde((11, 5.4, 0)), vers_monde((16.5, 7.5, 0))
    M = B.Maille()
    for q in (a_, b_):
        M.tube([(q.x, q.y, B.hauteur(q.x, q.y) - .3), (q.x, q.y, B.hauteur(q.x, q.y) + 2.3)], [.05, .045], 8)
    za = B.hauteur(a_.x, a_.y) + 2.25
    M.tube([(a_.x + (b_.x - a_.x) * f, a_.y + (b_.y - a_.y) * f, za - .22 * math.sin(math.pi * f)) for f in np.linspace(0, 1, 12)], [.005] * 12, 4)
    B.pose(M.objet("etendoir", [vieux]))
    for f, l, h in ((.17, 1.4, 1.25), (.43, 1.1, .9), (.64, .6, .75), (.84, 1.2, 1.3)):
        o = B.pose(drap(linge, l, h, f * 20))
        o.location, o.rotation_euler = (a_.x + (b_.x - a_.x) * f, a_.y + (b_.y - a_.y) * f, za - .22 * math.sin(math.pi * f)), (0, 0, math.atan2(b_.y - a_.y, b_.x - a_.x))
    # massifs : oreilles d'éléphant et bananiers sur la berge, fougères au pied des colonnes
    ors, ban = [oreille([ore, ore], rng, n, h) for n, h in ((8, 1.1), (11, 1.5), (9, 1.3))], [bananier([pal, pal], rng) for _ in range(2)]
    for cx, cy, n, r in ((40.2, B.berge(40) - .8, 16, 1.7), (37.6, B.berge(37.6) - .7, 9, 1.2), (61.5, B.berge(61.5) - .5, 7, 1.1), (41.6, 5.5, 8, 1.3), (62.6, 4.5, 6, 1.1)):
        for _ in range(n):
            x, y = cx + rng.gauss(0, r * .6), cy + rng.gauss(0, r * .4)
            if B.hauteur(x, y) > -.05 and not emprise(x, y):
                copie(rng.choice(ors).data, (x, y, B.hauteur(x, y) - .04), rng.uniform(0, 6), rng.uniform(.5, .9))
    for x, y in ((39.5, 6.5), (38.4, 5.2), (40.3, 4.2), (63.4, 1.5), (64.4, .2), (38.5, 14.2)):
        copie(rng.choice(ban).data, (x, y, B.hauteur(x, y)), rng.uniform(0, 6), rng.uniform(.9, 1.4))
    for _ in range(46):
        lx, ly = rng.uniform(-W / 2, W / 2), rng.uniform(-.8, -.3)
        if abs(lx) > 1.1:
            w = vers_monde((lx, ly, 0))
            copie((petite if rng.random() < .6 else fou).data, (w.x, w.y, B.hauteur(w.x, w.y) + .02), rng.uniform(0, 6), rng.uniform(.6, 1.05))
    # jacinthes d'eau en radeaux
    J = [jacinthe([jac, fle], rng) for _ in range(5)]
    poses = [[] for _ in J]
    for cx, cy, a, b_, n in ((61.5, 24.6, 2.0, .4, 170), (50.5, 23.6, 1.6, .3, 90), (64.5, 22., 2.2, .5, 170), (46.5, 26.6, 1.7, .4, 110), (55.6, 27.6, 1.1, .25, 60), (39, 22.8, 2., .5, 130), (22, 24, 2.4, .6, 170), (8, 21.5, 2.6, .6, 200)):
        for _ in range(n):
            x, y = cx + rng.gauss(0, a * .5), cy + rng.gauss(0, b_ * .6) + .25 * math.sin(cx + rng.random())
            if B.hauteur(x, y) < -.1:
                poses[rng.randrange(5)].append(((x, y, -.01), (math.cos(x * 7), math.sin(x * 7), 0), (rng.gauss(0, .1), rng.gauss(0, .1), 1), rng.uniform(.5, .95)))
    for k, p in enumerate(poses):
        B.essaim(f"jacinthes{k}", J[k], p)


def abords(rng):
    """Galeries, massifs et chemins des deux autres maisons."""
    coq = mat_uni("m_coquillage", (.42, .37, .29), .9)
    t, b = coq.node_tree, coq.node_tree.nodes["Principled BSDF"]
    vo, bp, g = t.nodes.new("ShaderNodeTexVoronoi"), t.nodes.new("ShaderNodeBump"), t.nodes.new("ShaderNodeSeparateColor")
    vo.inputs["Scale"].default_value, bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = 42., .9, .012
    B.lie(t, t.nodes.new("ShaderNodeNewGeometry").outputs["Position"], vo.inputs["Vector"]), B.lie(t, vo.outputs["Distance"], bp.inputs["Height"]), B.lie(t, bp.outputs[0], b.inputs["Normal"])
    B.lie(t, vo.outputs["Color"], g.inputs[0]), B.lie(t, B.melange(t, g.outputs[0], (.24, .20, .15), (.56, .51, .42)), b.inputs["Base Color"])
    aza = B.mat_feuille("f_azalee", (.62, .05, .10), (.72, .20, .28), .4, .6)
    petites, grandes = [o for o in bpy.data.meshes if o.name.startswith("fougere")][:2], [o for o in bpy.data.meshes if o.name.startswith("oreille")]
    pot = bpy.data.meshes["pot"]
    M = B.Maille()
    for k in range(70):                       # touffe d'azalée : corolles
        a, q = rng.uniform(0, 6.283), rng.random()
        o = np.array([.42 * math.sqrt(q) * math.cos(a), .42 * math.sqrt(q) * math.sin(a), .5 - .4 * q + rng.uniform(-.05, .05)])
        for i in range(5):
            c = i * 1.257 + a
            d, w = np.array([math.cos(c), math.sin(c), .5]) * .035, np.array([-math.sin(c), math.cos(c), 0]) * .014
            M.ajoute([o, o + d * .6 + w, o + d, o + d * .6 - w], [(0, 1, 2, 3)])
    fleur = M.objet("azalee", [aza]).data
    for S in MAISONS[1:]:
        regle(S)
        pas = (W - .76) / (S["nx"] - 1)
        for i in range(S["nx"] - 1):
            x = -W / 2 + .38 + (i + .5) * pas
            if S["escalier"] == "centre" and abs(x) < pas * .4:
                continue
            if i % 2 == 0:
                B.copie(petites[1], vers_monde((x, .5, ZE - .95)), rng.uniform(0, 6), 1.5), B.copie(pot, vers_monde((x, .5, ZE - 1.2)), 0, .75)
            else:
                B.copie(pot, vers_monde((x, .5, Z1 + .01)), 0, 1.1), B.copie(petites[0], vers_monde((x, .5, Z1 + .33)), rng.uniform(0, 6), .9)
        import bayou_decor as DE
        for x, a in ((-4.4, .4), (-3.2, -.3), (4., .2)):
            DE.met("Rockingchair_01", (x, 1.3, Z1 + .01), a)
        DE.met("side_table_01", (-3.8, 1.55, Z1 + .01)), DE.met("wine_barrel_01", (W / 2 - 1., 1.3, .1 if S["bas"] == "piles" else Z1 + .01))
        for _ in range(95):                   # massifs au pied : azalées, fougères, oreilles d'éléphant
            c = rng.randrange(4)
            lx, ly = (rng.uniform(-W / 2, W / 2), rng.uniform(-1.5, -.5)) if c < 2 else ((-1) ** c * rng.uniform(W / 2 + .5, W / 2 + 1.5), rng.uniform(2, D))
            w = vers_monde((lx, ly, 0))
            if emprise(w.x, w.y, .35) and not c >= 2:
                continue
            z = B.hauteur(w.x, w.y)
            q = rng.random()
            if q < .35:
                e = rng.uniform(.9, 1.5)
                B.copie(petites[0], (w.x, w.y, z + .12), rng.uniform(0, 6), e), B.copie(fleur, (w.x, w.y, z - .02), rng.uniform(0, 6), e)
            elif q < .8:
                B.copie(rng.choice(petites), (w.x, w.y, z + .03), rng.uniform(0, 6), rng.uniform(.7, 1.3))
            else:
                B.copie(rng.choice(grandes), (w.x, w.y, z), rng.uniform(0, 6), rng.uniform(.5, .85))
        # chemin de coquillages concassés jusqu'à la berge
        depart = vers_monde((0, -5.4 if S["escalier"] == "centre" else -.2, 0))
        fin = Vector((S["centre"][0] + (-7 if S["angle"] > 0 else 5), B.berge(S["centre"][0]) - 1.3, 0))
        M, n = B.Maille(), 40
        P = [depart.lerp(fin, f) + Vector((1.6 * math.sin(f * 3.1), 0, 0)) for f in np.linspace(0, 1, n)]
        V = []
        for i, q in enumerate(P):
            d = (P[min(n - 1, i + 1)] - P[max(0, i - 1)]).normalized()
            for s in np.linspace(-1, 1, 9):
                v = q + Vector((-d.y, d.x, 0)) * s * (1.05 + .15 * math.sin(i * .7 + s))
                V.append((v.x, v.y, B.hauteur(v.x, v.y) + .035 * (1 - s ** 4) - .02 * abs(s) ** 6))
        M.ajoute(V, [(i * 9 + j, i * 9 + j + 1, (i + 1) * 9 + j + 1, (i + 1) * 9 + j) for i in range(n - 1) for j in range(8)])
        B.pose(M.objet("chemin", [coq]))


def animaux(rng):
    blanc, jaune, noir = B.mat_feuille("f_plume", (.80, .80, .77), (.86, .85, .82), .15, .7), mat_uni("a_bec", (.75, .38, .03), .4), mat_uni("a_patte", (.02, .02, .018), .5)
    gris, brun = B.mat_feuille("f_heron", (.17, .21, .27), (.23, .27, .33), .08, .7), mat_uni("a_tortue", (.045, .05, .03), .35)
    raye, peau = mat_uni("a_tortue2", (.10, .11, .03), .4), mat_ville("a_alligator", "damaged_plaster", (.035, .038, .026), .6, 1.5, 1.2, rug=.28)
    oeil = mat_uni("a_oeil", (.45, .33, .04), .1)
    import bayou_nature as NA_
    G, P = echassier([blanc, jaune, noir], "guet"), echassier([blanc, jaune, noir], "peche")
    H = echassier([gris, jaune, noir], "guet", 1.25)
    z = lambda x, y: max(-.28, B.hauteur(x, y))
    for ob, x, y, r in ((G, 57.6, B.berge(57.6) + .7, 1.9), (P, 60.3, B.berge(60.3) + .9, .9), (G, 38.2, B.berge(38.2) + .8, 2.3), (H, 47.6, B.berge(47.6) + .75, 2.6), (P, 14, B.berge(14) + .6, 1.2), (H, 24.2, B.berge(24.2) + .7, .7), (G, 20, 33., -1.)):
        B.copie(ob.data, (x, y, z(x, y)), r)
    V = [NA_.AN.aigrette_vol(a) for a in (.75, .1, -.45)]
    for i in range(9):
        B.copie(V[i % 3].data, (66 - i * 2.1 + rng.uniform(-.8, .8), 22 - 2 * abs(i - 4) + rng.uniform(-.6, .6), 7.2 + .4 * abs(i - 4) + rng.uniform(-.4, .4)), 2.9 + rng.uniform(-.1, .1), 1.25, (rng.uniform(-.1, .1), -.05))
    # tortues au soleil sur un tronc couché
    t = B.modele("dead_tree_trunk")[0]
    tx, ty = 49.2, 24.6
    B.copie(t[1], (tx, ty, -.10), .25, 1.15)
    T = NA_.AN.tortue()
    for k, d in enumerate((-1.15, -.75, -.2, .35, .62, 1.2)):
        B.copie(T.data, (tx + d * math.cos(.25), ty + d * math.sin(.25), .215), rng.choice((.3, 1.7, -1.3, 3.)), rng.uniform(.75, 1.25), (0, -.12))
    A = NA_.AN.alligator()
    B.copie(A.data, (34.5, 26.2, .03), 2.5, 1.05), B.copie(A.data, (66.4, 26.4, .02), 3.5, .8)
    # lucioles : allumées la nuit seulement
    m = mat_uni("lucioles", (.75, 1., .18), .5, 0, 1.)
    M = B.Maille()
    M.tube([(0, 0, -.010), (0, 0, 0), (0, 0, .010)], [.002, .011, .002], 6)
    l = M.objet("luciole", [m])
    B.essaim("lucioles", l, [((rng.uniform(5, 70), rng.uniform(4, 34), .25 + abs(rng.gauss(0, 1.1))), (1, 0, 0), (0, 0, 1), rng.uniform(.45, .9)) for _ in range(650)])


def eclaire(force):
    """force : 0 le jour, 1 la nuit."""
    bpy.data.materials["lanterne"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 60 * force + .3
    bpy.data.materials["lucioles"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 26 * max(0, force - .4)
    for o in bpy.data.objects:
        if o.name.startswith("lampe_"):
            o.data.energy = o.get("watts", 9.) * force
        if o.name.startswith("piece_"):
            o.data.energy = o["watts"] * (.55 + .45 * force)
        if o.type == "MESH" and o.data.name.startswith(("vol", "hirondelle", "papillon", "urubu_vol", "balbuzard", "pygargue")) or o.name.startswith(("papillons", "libellules", "hirondelles", "abeilles")):
            o.hide_render = force > .9                 # les bêtes de jour dorment
        if o.name.startswith("nocturne"):
            o.hide_render = not 0 < force
        if o.name.startswith("luciole"):
            o.hide_render = force < .5
