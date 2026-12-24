"""Mule d'attelage d'après un vrai modèle de cheval (OpenGameArt, « Rigged Horse », CC0) : forme, textures, squelette, pas, arrêt et harnais.

blender -b --factory-startup --python-exit-code 1 -P tools/mule_vraie.py -- [--out out/vieux_carre/mule] [--sans-textures]

Écrit dans <out> :
  mule.fbx                    maillage SM_mule (mètres, avant vers -y, sabots à z = 0 ; même origine et même attache que l'ancienne mule de blender/vehicles.py)
  caleche_<livrée>.fbx        les quatre calèches de l'export de la ville, sans leur ancien harnais en tiges (il fait maintenant partie de la mule, donc il bouge avec elle)
  T_mule_couleur.png          robe baie (A : part du pelage à reteindre) ; T_mule_normale.png : relief xy, rugosité, métal ; T_mule_os.exr : poses des os
  mule.json                   mesures et constantes lues par unreal/scripts/mule_vraie.py
Sans le modèle de assets/ : ne fait rien et rend 0 (l'ancienne mule calculée reste en place).

Le maillage reste STATIQUE pour Unreal (instances Nanite, comme avant : ni foule.py ni la conduite native ne changent). Le squelette est joué par le matériau :
chaque sommet porte dans ses UV sa place le long de deux chaînes d'os (le tronc et sa patte), et la texture T_mule_os donne la pose de chaque os à chaque instant
(une ligne par instant : clip du pas, puis clip de l'arrêt). Ces places sont des nombres continus, donc la simplification de Nanite ne les casse pas.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
CHEVAL = ROOT / "assets" / "models" / "cheval_ogarigged" / "riggedHorse.blend"
sys.path.insert(0, str(ROOT / "tools"))

# ------------------------------------------------------------------ forme : du cheval à la mule
# Le cheval est ramené en mètres (1 / 6, avant vers -y). Une déformation lisse du plan (y, z) (plaque mince) envoie des points repérés sur son profil
# vers ceux d'une mule de 1,50 m au garrot ; la largeur est réglée à part. (y, z) du cheval, (y, z) de la mule :
ECH, DEC = 1 / 6., (0., .7, 1.2)
PROFIL = [
    # dessus : nuque, crinière, garrot, dos droit, rein, croupe étroite et ravalée, attache de la queue
    ((-.20, 1.885), (-.845, 1.735)), ((.09, 1.795), (-.585, 1.575)), ((.24, 1.757), (-.44, 1.512)), ((.375, 1.750), (-.32, 1.500)), ((.46, 1.71), (-.22, 1.478)),
    ((.62, 1.66), (-.05, 1.462)), ((.89, 1.70), (.22, 1.478)), ((1.03, 1.735), (.36, 1.500)), ((1.16, 1.745), (.47, 1.500)), ((1.32, 1.685), (.625, 1.455)),
    ((1.44, 1.61), (.755, 1.375)), ((1.53, 1.47), (.86, 1.25)), ((1.48, 1.40), (.825, 1.18)), ((1.45, 1.27), (.80, 1.09)),
    # dessous : gorge, poitrail, passage des sangles, ventre remonté
    ((-.155, 1.46), (-.905, 1.395)), ((-.06, 1.39), (-.81, 1.27)), ((.0, 1.35), (-.755, 1.18)), ((.04, 1.22), (-.725, 1.05)), ((.35, 1.07), (-.44, .875)),
    ((.67, 1.035), (-.02, .838)), ((.79, 1.055), (.12, .862)), ((.91, 1.11), (.25, .918)), ((1.0, 1.17), (.345, .995)),
    # patte avant : bord avant puis bord arrière, de haut en bas
    ((.10, 1.10), (-.685, .93)), ((.22, .92), (-.62, .73)), ((.29, .85), (-.605, .60)), ((.318, .80), (-.602, .50)), ((.325, .745), (-.592, .43)), ((.357, .64), (-.577, .30)), ((.36, .56), (-.575, .215)),
    ((.345, .53), (-.582, .185)), ((.335, .49), (-.590, .130)), ((.302, .44), (-.612, .085)), ((.277, .40), (-.632, .012)),
    ((.39, .92), (-.475, .73)), ((.384, .85), (-.492, .60)), ((.395, .80), (-.497, .50)), ((.415, .745), (-.502, .43)), ((.435, .64), (-.506, .30)), ((.455, .56), (-.500, .215)),
    ((.462, .53), (-.492, .180)), ((.46, .49), (-.512, .130)), ((.478, .44), (-.512, .075)), ((.49, .39), (-.510, .004)),
    # patte arrière
    ((1.055, 1.19), (.405, 1.00)), ((1.09, 1.05), (.50, .86)), ((1.125, .92), (.585, .72)), ((1.14, .84), (.645, .60)), ((1.165, .76), (.683, .50)), ((1.145, .69), (.690, .40)),
    ((1.112, .62), (.688, .29)), ((1.08, .55), (.676, .205)), ((1.02, .50), (.648, .140)), ((.97, .44), (.612, .085)), ((.937, .40), (.590, .012)),
    ((1.39, 1.19), (.768, 1.01)), ((1.375, 1.05), (.755, .86)), ((1.328, .92), (.755, .73)), ((1.322, .85), (.802, .625)), ((1.265, .75), (.782, .50)), ((1.24, .69), (.768, .40)),
    ((1.235, .62), (.763, .29)), ((1.237, .54), (.768, .195)), ((1.183, .50), (.728, .135)), ((1.172, .44), (.718, .078)), ((1.176, .39), (.716, .004)),
]
# tête : similitude (tournée vers l'avant, 7 % plus longue que celle du cheval), donnée à la même plaque par quelques points
TETE_S, TETE_C, TETE_A, TETE_K = (-.42, 1.90), (-1.045, 1.865), math.radians(-19.), 1.06
TETE_PTS = [(-.42, 1.90), (-.57, 1.73), (-.635, 1.60), (-.675, 1.45), (-.655, 1.365), (-.60, 1.338), (-.57, 1.35), (-.50, 1.40), (-.42, 1.48), (-.31, 1.535), (-.275, 1.60),
            (-.25, 1.70), (-.50, 1.72), (-.40, 1.62), (-.35, 1.80)]
# pattes : hauteur du cheval -> centre x du cheval, centre x de la mule, échelle de la largeur (membres secs, sabots étroits)
PATTE_AV = np.array([(.36, .186, .120, .50), (.44, .205, .120, .52), (.50, .212, .120, .60), (.55, .222, .121, .62), (.62, .224, .122, .66), (.70, .222, .123, .64), (.755, .218, .124, .72), (.80, .214, .125, .82), (.86, .213, .127, .80), (.92, .212, .130, .82), (1.05, .185, .135, .86)])
PATTE_AR = np.array([(.36, .168, .130, .48), (.44, .167, .130, .52), (.50, .164, .130, .62), (.55, .165, .130, .62), (.62, .168, .131, .80), (.70, .170, .132, .82), (.82, .170, .135, .82), (.92, .178, .140, .80), (1.05, .172, .140, .84)])
# tronc, encolure, tête : y du cheval -> échelle de la largeur
LARGEUR = np.array([(-.70, .86), (-.60, .90), (-.45, .92), (-.32, .90), (-.20, .80), (-.05, .78), (.10, .80), (.30, .80), (.55, .78), (.85, .80), (1.05, .80), (1.20, .78), (1.35, .80), (1.55, .80)])


def tete_mule(p):
    """Point (y, z) de la tête du cheval -> mule."""
    d = (np.asarray(p, float) - TETE_S) * TETE_K
    c, s = math.cos(TETE_A), math.sin(TETE_A)
    return np.stack([d[..., 0] * c - d[..., 1] * s, d[..., 0] * s + d[..., 1] * c], -1) + TETE_C


def plaque(src, dst, lisse=2e-4):
    """Déformation du plan par plaque mince : rend une fonction (n, 2) -> (n, 2)."""
    src, dst = np.asarray(src, float), np.asarray(dst, float)
    n = len(src)
    r2 = ((src[:, None] - src[None]) ** 2).sum(-1)
    K = np.where(r2 > 0, r2 * np.log(r2 + 1e-12), 0.) * .5
    A = np.zeros((n + 3, n + 3))
    A[:n, :n] = K + lisse * np.eye(n)
    A[:n, n], A[:n, n + 1:] = 1, src
    A[n, :n], A[n + 1:, :n] = 1, src.T
    w = np.linalg.solve(A, np.vstack([dst, np.zeros((3, 2))]))

    def f(p):
        p = np.asarray(p, float)
        q = ((p[:, None] - src[None]) ** 2).sum(-1)
        return (np.where(q > 0, q * np.log(q + 1e-12), 0.) * .5) @ w[:n] + w[n] + p @ w[n + 1:]
    return f


def rampe(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def en_mule(co):
    """Sommets du cheval (m) -> mule, oreilles comprises."""
    f = plaque([a for a, _ in PROFIL] + TETE_PTS, [b for _, b in PROFIL] + [tuple(tete_mule(p)) for p in TETE_PTS])
    x, y, z = co.T
    tete = rampe(-.22, -.34, y) * rampe(1.42, 1.60, z + np.maximum(0, -.35 - y))
    q = f(co[:, 1:])
    q = q * (1 - tete[:, None]) + tete_mule(co[:, 1:]) * tete[:, None]
    sg = np.sign(x)
    corps = np.interp(y, *LARGEUR.T) * np.abs(x)
    ax = corps.copy()
    for tab, y0, y1 in ((PATTE_AV, .0, .62), (PATTE_AR, .9, 1.45)):
        m = (y > y0) & (y < y1) & (z < 1.16)
        cs, ct, k = (np.interp(z, tab[:, 0], tab[:, j]) for j in (1, 2, 3))
        w = rampe(1.13, .98, z) * m
        ax = ax * (1 - w) + (ct + (np.abs(x) - cs) * k) * w
    r = np.stack([sg * ax, q[:, 0], q[:, 1]], 1)
    # sabots : semelle à plat, posée sur le sol
    bas = z < .405
    r[bas, 2] = np.maximum(0., (z[bas] - .394)) * .5
    # oreilles : deux tiers de la tête, larges et creusées ; tirées le long de leur axe
    ear = masque_oreille(co)
    for s in (-1, 1):
        base = np.array([s * .083, -.425, 1.872])
        axe = np.array([s * .062, -.10, .088])
        ln = np.linalg.norm(axe)
        axe /= ln
        k = ear & (np.sign(x) == s)
        d = co[k] - base
        t = d @ axe / ln                                                       # 0 à la base, 1 à la pointe
        lat = d - np.outer(t * ln, axe)
        b2 = np.array([s * .083 * .92, *tete_mule((-.425, 1.872))])
        ax2 = np.array([s * .20, -.16, 1.])                                    # dressées, un peu écartées et tournées vers l'avant
        ax2 /= np.linalg.norm(ax2)
        L = .325
        v = np.cross(axe, ax2); c = float(axe @ ax2)                             # rotation de l'axe du cheval vers celui de la mule
        X = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
        R = np.eye(3) + X + X @ X / (1 + c)
        tp = np.clip(t, 0, 1)
        larg = 1.05 + .75 * np.sin(math.pi * np.clip(tp, 0, 1) ** .8) ** .8 - .25 * tp ** 4
        neuf = b2 + (lat * larg[:, None]) @ R.T + np.outer(np.where(t > 0, L * t, ln * t), ax2)
        w = rampe(-.12, .22, t)[:, None]
        r[k] = r[k] * (1 - w) + neuf * w
    return r


def masque_oreille(co):
    x, y, z = np.abs(co[:, 0]), co[:, 1], co[:, 2]
    t = ((x - .083) * .062 + (y + .425) * -.10 + (z - 1.872) * .088) / (.062 ** 2 + .1 ** 2 + .088 ** 2)
    d = np.stack([x - .083 - t * .062, y + .425 + t * .10, z - 1.872 - t * .088], 1)
    return (t > -.12) & (np.linalg.norm(d, axis=1) < .055) & (x > .045) & (y > -.56) & (y < -.36)


# ------------------------------------------------------------------ Blender
def charge_cheval():
    """Maillage du cheval (sommets en mètres, faces, UV) et images, sans ouvrir le fichier (aucun script exécuté)."""
    import bpy
    with bpy.data.libraries.load(str(CHEVAL), link=False) as (src, dst):
        dst.objects = ["Plane"]
        dst.images = [n for n in src.images if n.startswith("HorseMain4k00")]
    o = dst.objects[0]
    me = o.data
    M = np.array(o.matrix_world)
    v = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", v)
    co = (v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]) * ECH + DEC
    uv = np.empty(len(me.loops) * 2); me.uv_layers[0].data.foreach_get("uv", uv)
    F = [list(p.vertices) for p in me.polygons]
    return co, F, uv.reshape(-1, 2), {i.name: i for i in dst.images}


def maillage(nom, co, F, uv=None):
    import bpy
    me = bpy.data.meshes.new(nom)
    me.from_pydata([tuple(p) for p in co], [], F)
    if uv is not None:
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(uv, float).ravel())
    me.shade_smooth()
    return me


# ------------------------------------------------------------------ yeux et modelé
OEIL_C, OEIL_R = np.array([.0728, -.4958, 1.7204]), .031                         # globe du cheval (m)
FENTE = np.array([(-.033, .004), (-.030, .003), (-.02, -.0015), (-.01, -.005), (0, -.0062), (.008, -.008), (.018, -.0088), (.03, -.0085)])     # fente des paupières presque closes


def ouvre_yeux(co):
    """Le cheval somnole : paupière du haut relevée, celle du bas baissée. Rend (sommets, poids de clignement 0..1)."""
    r = co.copy()
    lid = np.zeros(len(co))
    for s in (-1, 1):
        d = co - OEIL_C * [s, 1, 1]
        u, v = d[:, 1] * .866 + d[:, 2] * .5, -d[:, 1] * .5 + d[:, 2] * .866
        k = (np.linalg.norm(d, axis=1) < .050) & (co[:, 0] * s > 0) & (np.abs(u) < .034)
        vs = np.interp(u, *FENTE.T)
        arc = np.clip(1 - (u / .034) ** 2, 0, 1) ** .7
        haut = k & (v >= vs - 1e-4)
        w = np.where(haut, arc * (1 - rampe(-.004, .022, v)), 0.)
        lid = np.maximum(lid, w)
        bas = k & ~haut
        wb = np.where(bas, arc * rampe(-.019, -.010, v), 0.)
        dv = .0165 * w - .0045 * wb
        r[:, 1] += dv * -.5
        r[:, 2] += dv * .866
        r[:, 0] += s * (-.0015 * w)
    return r, lid


# reliefs ajoutés à la mule (m) : (a, b, rayon, hauteur) le long de la normale ; points (x, y, z), répétés des deux côtés. H(y, z) : point donné sur la tête du cheval
def _reliefs():
    T = lambda x, y, z: (x, *tete_mule((y, z)))
    L = []
    a = lambda p, q, r, h: L.append((np.array(p, float), np.array(q, float), r, h))
    # patte avant : genou carré, os pisiforme, canon et tendons séparés par une gouttière, boulet, châtaigne, coude
    a((.122, -.612, .505), (.122, -.605, .455), .030, .009); a((.156, -.55, .505), (.156, -.55, .465), .026, .009); a((.092, -.55, .505), (.092, -.55, .465), .026, .008)
    a((.122, -.485, .515), (.122, -.488, .490), .020, .010)
    a((.145, -.538, .42), (.145, -.535, .25), .010, -.006); a((.100, -.538, .42), (.100, -.535, .25), .010, -.006)
    a((.120, -.495, .40), (.120, -.492, .25), .013, .004)
    a((.120, -.488, .198), (.120, -.488, .185), .024, .010); a((.146, -.535, .20), (.146, -.535, .195), .024, .008); a((.095, -.535, .20), (.095, -.535, .195), .024, .008)
    a((.165, -.42, .925), (.160, -.40, .905), .035, .012); a((.175, -.56, .82), (.165, -.565, .66), .035, .006); a((.17, -.47, .80), (.155, -.485, .62), .012, -.004)
    # patte arrière : jarret (corde, creux devant la corde), éperon, tendons, boulet, muscles de la jambe
    a((.133, .806, .625), (.133, .798, .600), .020, .012); a((.165, .755, .69), (.158, .765, .62), .022, -.009); a((.108, .755, .69), (.110, .765, .62), .022, -.008)
    a((.133, .655, .585), (.133, .668, .54), .025, .005); a((.165, .71, .57), (.163, .715, .535), .025, .005)
    a((.160, .735, .47), (.158, .728, .26), .010, -.006); a((.108, .735, .47), (.110, .728, .26), .010, -.006)
    a((.131, .775, .44), (.131, .765, .25), .013, .004); a((.131, .762, .205), (.131, .758, .19), .022, .008)
    a((.185, .60, .86), (.170, .66, .72), .035, .006)
    # épaule, bras, flanc, hanche, cuisse
    a((.10, -.34, 1.42), (.235, -.60, 1.13), .030, .009); a((.12, -.27, 1.36), (.23, -.46, 1.10), .035, -.008); a((.16, -.47, 1.40), (.21, -.66, 1.20), .030, -.006)
    a((.225, -.45, 1.04), (.215, -.42, .98), .070, .010); a((.20, -.68, 1.12), (.20, -.67, 1.08), .045, .010)
    a((.21, .30, 1.29), (.21, .33, 1.18), .070, -.014); a((.19, .37, 1.40), (.21, .36, 1.36), .035, .013); a((.17, .52, .985), (.17, .50, .95), .045, .010)
    a((.20, .70, 1.27), (.165, .745, .95), .020, -.008); a((.20, .56, 1.28), (.215, .60, 1.08), .060, .006)
    a((.0, -.30, 1.50), (.0, .50, 1.50), .022, .005); a((.05, -.18, 1.47), (.05, .30, 1.48), .025, -.003)
    for i in range(7):                                                                 # côtes à peine marquées
        y = -.22 + .072 * i
        a((.245, y, 1.25), (.21, y + .06, 1.0), .016, .0028)
    # encolure : gouttière jugulaire, bord du muscle
    a((.075, -.99, 1.55), (.085, -.76, 1.22), .020, -.009); a((.095, -.90, 1.62), (.12, -.62, 1.36), .040, .005)
    a((.05, -.90, 1.70), (.05, -.60, 1.52), .025, -.004)
    # tête : crête de la joue, chanfrein plat, salière, bord de la mâchoire, naseaux, menton
    a(T(.10, -.46, 1.675), T(.078, -.555, 1.58), .010, .006); a(T(.075, -.50, 1.60), T(.055, -.60, 1.48), .022, -.004)
    a(T(.085, -.47, 1.775), T(.085, -.455, 1.79), .020, -.007); a(T(.095, -.525, 1.755), T(.105, -.48, 1.76), .016, .006)
    a(T(.085, -.27, 1.66), T(.075, -.33, 1.56), .030, .006); a(T(.062, -.645, 1.44), T(.066, -.632, 1.40), .013, .005)
    a(T(.0, -.545, 1.365), T(.0, -.53, 1.37), .022, .006)
    return L


def sculpte(co, no):
    d = np.zeros(len(co))
    q = np.abs(co[:, 0])
    p = np.stack([q, co[:, 1], co[:, 2]], 1)
    for a, b, r, h in _reliefs():
        ab = b - a
        t = np.clip((p - a) @ ab / max(ab @ ab, 1e-9), 0, 1)
        e = np.linalg.norm(p - a - t[:, None] * ab, axis=1)
        d += h * np.exp(-(e / r) ** 2)
    s = co + no * d[:, None]
    s[:, 2] = np.where(co[:, 2] < .004, co[:, 2], np.maximum(s[:, 2], 0))
    # bourrelet de la couronne au-dessus du sabot, sabot plus droit
    return s


# ------------------------------------------------------------------ squelette
# chaîne du tronc : place continue s ; -3, -2, -1 queue ; 0 bassin ; 1 reins ; 2 poitrail ; 3, 4 encolure ; 5 tête. Pivot (y, z) de chaque os :
TRONC = {-3: (.92, .95), -2: (.905, 1.15), -1: (.80, 1.34), 0: (.50, 1.25), 1: (.10, 1.30), 2: (-.25, 1.25), 3: (-.60, 1.34), 4: (-.82, 1.55), 5: (-1.02, 1.75)}
# pattes : os 0 omoplate (devant) ou hanche, 1 bras ou cuisse, 2 avant-bras ou jambe, 3 canon, 4 paturon, 5 sabot ; pivot (y, z) de chaque os
AV = np.array([(-.32, 1.40), (-.63, 1.12), (-.46, .92), (-.552, .485), (-.535, .20), (-.565, .075)])
AR = np.array([(.50, 1.25), (.56, 1.21), (.455, .955), (.742, .59), (.725, .20), (.668, .075)])
X_AV, X_AR = .122, .132
PINCE = (-.626, 0.), (.611, 0.)                     # bout de la semelle (y, z), devant et derrière : le talon se lève autour
PATTES = (("AG", 1, AR, X_AR, .00), ("DG", 1, AV, X_AV, .25), ("AD", -1, AR, X_AR, .50), ("DD", -1, AV, X_AV, .75))      # nom, côté (x > 0 : gauche), pivots, x, décalage de phase du poser
OS = [("T", k) for k in range(-3, 6)] + [(p[0], j) for p in PATTES for j in range(6)]                    # colonnes de T_mule_os (2 texels par os)


def _plan(p, J0, J1, J2):
    """Distance signée au plan bissecteur de l'articulation J1 (positive vers le bas de la patte)."""
    a, b = (J1 - J0) / np.linalg.norm(J1 - J0), (J2 - J1) / np.linalg.norm(J2 - J1)
    n = a + b
    n /= np.linalg.norm(n)
    return (p - J1) @ n


def places(co):
    """Place de chaque point : (s du tronc, s de la patte, poids de la patte), nombres continus."""
    x, y, z = co.T
    ax = np.abs(x)
    s = rampe(.45, .15, y) + rampe(.05, -.25, y)
    u = np.array([-.42, .43]); u /= np.linalg.norm(u)
    e = (y + .60) * u[0] + (z - 1.34) * u[1]                                     # le long de l'encolure
    s = s + rampe(-.13, .12, e) * rampe(1.02, 1.18, z) + rampe(.17, .41, e)
    t = tete_mule((-.42, 1.90)), tete_mule((-.275, 1.62))
    ax_t = np.array([-(t[1] - t[0])[1], (t[1] - t[0])[0]]); ax_t /= np.linalg.norm(ax_t)
    ax_t = ax_t if ax_t[0] < 0 else -ax_t
    dt = (np.stack([y, z], 1) - t[1]) @ ax_t
    s = np.where(z > 1.2, s + rampe(-.055, .055, dt) * rampe(1.25, 1.4, z), s)
    q = (y > .78) & (ax < .09) & (z < 1.45)                                      # queue
    qs = rampe(1.36, 1.27, z) * rampe(.79, .85, y) * rampe(.085, .05, ax) + rampe(1.22, 1.06, z) + rampe(1.02, .86, z)
    s = np.where(q & (y > .835), -qs, np.where(q & (z > 1.2), -np.minimum(qs, 1.), s))
    avant = y < .02
    sl, wl = np.zeros(len(co)), np.zeros(len(co))
    p2 = np.stack([y, z], 1)
    for J, m, larg in ((AV, avant, (.0, .12, .12, .062, .045, .018)), (AR, ~avant, (.0, .12, .12, .060, .045, .018))):
        v = np.zeros(len(co))
        for j in range(1, 6):
            fin = J[j + 1] if j < 5 else J[5] + (J[5] - J[4]) * [.3, 1]
            v += rampe(-larg[j], larg[j], _plan(p2, J[j - 1], J[j], fin))
        sl = np.where(m, v, sl)
    # au-dessus du coude et du grasset, la peau passe peu à peu de la patte au tronc ; le ventre et le milieu du poitrail restent au tronc
    bas = rampe(1.02, .84, z)
    wa = rampe(1.34, .93, z) * rampe(-.80, -.62, y + .4 * bas) * rampe(-.29, -.41, y)
    wr = rampe(1.36, .97, z) * rampe(.28, .47, y)
    wl = np.where(avant, wa, wr) * rampe(.018, .085, ax + .12 * rampe(.86, .74, z))
    wl = np.where(s < -.02, 0., wl)
    sl = np.where(wl > 0, np.clip(np.minimum(sl, 1 + 4 * rampe(1.06, .82, z)), 0, 5), 0.)
    return s, sl, wl


# ------------------------------------------------------------------ mouvement (plan y z, m et rad ; un angle positif relève l'avant d'un os horizontal)
FOULEE, APPUI = 1.50, .62                            # m par cycle (foule.FOULEE_MULE, VCNatif.cpp) et part du cycle où le sabot est posé
N_PAS, N_ARRET, IPS_ARRET = 64, 288, 12.              # lignes de la texture : un cycle du pas, puis 24 s d'arrêt en boucle


def rot2(a):
    c, s = np.cos(a), np.sin(a)
    return np.stack([np.stack([c, -s], -1), np.stack([s, c], -1)], -2)


def ang(v):
    return np.arctan2(v[..., 1], v[..., 0])


def norme_angle(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def pied(u, J, avant, y0):
    """Trajectoire du sabot dans le repère du corps pour la phase u (0 : poser) -> (y, z) de l'articulation du sabot, bascule du sabot (rad, + : talon levé), flexion 0..1."""
    D = APPUI
    pince = np.array(PINCE[0] if avant else PINCE[1])            # bout de la pince au sol, au repos
    c0 = J[5] - pince
    y_sol = y0 - FOULEE * D / 2 + FOULEE * u                                       # le sol recule à la vitesse de la calèche
    ld = .80 * D                                                                   # le talon se lève sur la fin de l'appui, autour de la pince
    b = rampe(ld, D, u) * .62
    # oscillation : raccord de vitesse aux deux bouts (Hermite), sabot retroussé puis remis à plat
    v = np.clip((u - D) / (1 - D), 0, 1)
    h0, h1, m = FOULEE * D / 2, -FOULEE * D / 2, FOULEE * (1 - D)
    yo = (2 * v ** 3 - 3 * v ** 2 + 1) * h0 + (v ** 3 - 2 * v ** 2 + v) * m * .8 + (-2 * v ** 3 + 3 * v ** 2) * h1 + (v ** 3 - v ** 2) * m * .35
    osc = u > D
    b = np.where(osc, .62 + (.85 if avant else .55) * np.sin(math.pi * np.clip(v / .62, 0, 1)) - (.62 + .10) * rampe(.28, .82, v) + .10 * rampe(.80, 1., v), b)
    zl = np.where(osc, (.085 if avant else .06) * np.sin(math.pi * v ** .8) ** 1.15, 0.)
    y = np.where(osc, y0 + yo, y_sol)
    c = (rot2(b) @ c0[:, None])[..., 0]                                            # rotation autour de la pince : talon levé
    P = np.stack([y, zl], -1) + pince - np.array([y0, 0]) * 0 + c
    P[..., 0] += 0
    fl = np.where(osc, np.sin(math.pi * np.clip(v, 0, 1) ** .75) ** 1.3, 0.)
    return P, b, fl


def resout(J, avant, haut, C, bas, fl, charge):
    """Cinématique inverse d'une patte. haut : position (n, 2) de la pointe de l'épaule ou de la hanche ; C, bas : sabot. Rend les 6 angles (n, 6) et les pivots (n, 6, 2)."""
    n = len(C)
    seg = [J[j + 1] - J[j] for j in range(5)]
    L = [np.linalg.norm(v) for v in seg]
    a0 = [float(ang(v)) for v in seg]
    # paturon : suit une partie de la bascule du sabot, s'enfonce sous la charge
    th4 = np.where(True, bas * (.55 if avant else .5), 0) - .22 * charge + .35 * fl * (1 if avant else .8)
    F = C - (rot2(th4) @ seg[4][:, None])[..., 0]
    d = F - haut
    dist = np.linalg.norm(d, axis=-1)
    if avant:
        # genou : droit à l'appui, plié en l'air ; avant-bras et canon forment un seul segment pour cette image
        kn = 1.25 * fl
        a23 = norme_angle(a0[3] - a0[2])
        besoin = np.clip(dist - L[1] + .004, abs(L[2] - L[3]) + 1e-3, L[2] + L[3] - 1e-6)          # le genou ne plie pas plus que ce que la hauteur du pied permet
        km = np.arccos(np.clip((besoin ** 2 - L[2] ** 2 - L[3] ** 2) / (2 * L[2] * L[3]), -1, 1)) - a23
        kn = np.minimum(kn, np.maximum(km, -a23))
        v2 = seg[2] + (rot2(kn) @ seg[3][:, None])[..., 0]                            # (repère de l'avant-bras au repos)
        l1, l2 = L[1], np.linalg.norm(v2, axis=-1)
        dc = np.clip(dist, np.abs(l1 - l2) + 1e-3, l1 + l2 - 1e-4)
        A = np.arccos(np.clip((l1 ** 2 + dc ** 2 - l2 ** 2) / (2 * l1 * dc), -1, 1))
        t1 = ang(d) + A                                                               # le coude reste derrière
        th1 = norme_angle(t1 - a0[1])
        E = haut + (rot2(th1) @ seg[1][:, None])[..., 0]
        th2 = norme_angle(ang(F - E) - ang(v2))
        th3 = th2 + kn
    else:
        # grasset et jarret liés : un seul paramètre q règle la longueur
        lo, hi = np.full(n, -.55), np.full(n, 1.5)
        def ext(q):
            return seg[1] + (rot2(q) @ seg[2][:, None])[..., 0] + (rot2(-.05 * q) @ seg[3][:, None])[..., 0]
        for _ in range(40):
            q = (lo + hi) / 2
            trop = np.linalg.norm(ext(q), axis=-1) > dist
            lo, hi = np.where(trop, q, lo), np.where(trop, hi, q)
        q = (lo + hi) / 2
        th1 = norme_angle(ang(d) - ang(ext(q)))
        th2 = th1 + q
        th3 = th1 - .05 * q
    return np.stack([th1, th2, th3, th4, bas], -1), F, dist


def quat(ax_, a):
    """Quaternion (x, y, z, w) d'une rotation d'angle a (n,) autour de l'axe ax_."""
    s = np.sin(a / 2)
    return np.stack([ax_[0] * s, ax_[1] * s, ax_[2] * s, np.cos(a / 2)], -1)


def qmul(a, b):
    ax_, ay, az, aw = np.moveaxis(a, -1, 0); bx, by, bz, bw = np.moveaxis(b, -1, 0)
    return np.stack([aw * bx + ax_ * bw + ay * bz - az * by, aw * by - ax_ * bz + ay * bw + az * bx, aw * bz + ax_ * by - ay * bx + az * bw, aw * bw - ax_ * bx - ay * by - az * bz], -1)


def qrot(q, v):
    u = q[..., :3]
    t = 2 * np.cross(u, v)
    return v + q[..., 3:] * t + np.cross(u, t)


def clip(n, pas):
    """Pose des os pour n instants : {os: (quaternion (n, 4), translation (n, 3))}, p' = q (p) + t. pas : cycle de marche, sinon boucle d'arrêt."""
    z0 = np.zeros(n)
    X, Y, Z = np.eye(3)
    f = np.arange(n) / n
    res = {}
    if pas:
        w = 2 * math.pi * f
        dz = .010 * np.cos(2 * w + .35) - .014
        dx = .012 * np.sin(w + 2.0)                                                   # balancement vers les pattes d'appui
        tang = {0: .016 * np.sin(2 * w + .6), 1: .008 * np.sin(2 * w), 2: -.012 * np.sin(2 * w + .2)}
        roul = {0: .030 * np.sin(w + .5), 1: .012 * np.sin(w + 1.2), 2: -.022 * np.sin(w + 2.2)}
        lac = {0: .030 * np.sin(w + 1.6), 1: .0 * w, 2: -.018 * np.sin(w + 1.6)}
        cou = .040 * np.sin(2 * w + 2.2)                                               # l'encolure descend quand une patte avant se pose
        tete = -.030 * np.sin(2 * w + 1.7)
        lcou = .020 * np.sin(w + .4)
        queue = .13 * np.sin(w + 1.0)
    else:
        t = f * n / IPS_ARRET                                                         # secondes ; tout est périodique sur la boucle
        T = n / IPS_ARRET
        h = lambda k, p=0.: np.sin(2 * math.pi * (k * f + p))
        repos = rampe(8., 9.6, t) * rampe(20.6, 19., t)                                # postérieur gauche au repos
        dz = .0012 * h(7) - .006 * repos
        dx = -.016 * repos + .008 * h(1, .3) * (1 - repos)
        tang = {0: z0, 1: .0015 * h(7), 2: .003 * h(1, .1)}
        roul = {0: -.055 * repos, 1: -.025 * repos, 2: -.006 * repos}
        lac = {0: .02 * repos, 1: z0, 2: z0}
        cou = -.05 * rampe(2, 4.5, t) * rampe(14, 11.5, t) - .11 * rampe(13.5, 16, t) * rampe(23, 20.5, t) + .012 * h(3, .2)
        tete = -.35 * cou + .02 * h(2, .6) + .10 * np.exp(-((t - 6.3) / .16) ** 2) * np.sin((t - 6.3) * 16)
        lcou = .16 * rampe(3, 4.2, t) * rampe(8, 6.6, t) - .13 * rampe(16.5, 18, t) * rampe(22, 20.8, t)
        coup = lambda c, a, d=.75: a * np.sin(2 * math.pi * np.clip((t - c) / d, 0, 1) * 1.0) * np.sin(math.pi * np.clip((t - c) / d, 0, 1))
        queue = coup(1.6, .75) + coup(2.5, -.6) + coup(10.7, .8, .9) + coup(17.2, -.8) + coup(18.0, .65) + .03 * h(2)
    base = np.stack([dx, z0, dz], -1)

    def pose(q, piv, dp):
        """Rotation q autour du pivot piv, le pivot se déplaçant de dp."""
        piv = np.broadcast_to(np.asarray(piv, float), (n, 3))
        return q, piv + dp - qrot(q, piv)

    def app(P, p):
        return qrot(P[0], np.broadcast_to(np.asarray(p, float), (n, 3))) + P[1]
    p3 = lambda k: np.array([0., *TRONC[k]])
    for k in (0, 1, 2):
        q = qmul(quat(Z, lac[k]), qmul(quat(X, tang[k]), quat(Y, roul[k])))
        res["T", k] = pose(q, [0, TRONC[1][0], TRONC[1][1]], base)                     # le tronc tourne autour du milieu du dos : pas de cassure
    pr = res["T", 2]
    cum = (0., .55, .8, 1.)
    for k in (3, 4, 5):
        q = qmul(quat(Z, lcou * cum[k - 2]), quat(X, -(cou * cum[k - 2] + (tete if k == 5 else 0))))
        ici = app(pr, p3(k))
        pr = pose(q, p3(k), ici - p3(k))
        res["T", k] = pr
    pr = res["T", 0]
    for j, k in enumerate((-1, -2, -3)):
        dec = np.roll(queue, int(n * (.06 if pas else .012) * j))                       # le bout traîne derrière
        q = qmul(quat(Y, dec * (.45 + .45 * j)), quat(X, z0 + (.04 if pas else 0.) * np.sin(4 * math.pi * f + j)))
        ici = app(pr, p3(k))
        pr = pose(q, p3(k), ici - p3(k))
        res["T", k] = pr
    # pattes
    for nom, cote, J, xj, phi in PATTES:
        avant = nom[0] == "D"
        tr = res["T", 2 if avant else 0]
        if pas:
            y0 = .0 if avant else -.045
            P, b, fl = pied((f - phi) % 1., J, avant, y0)
            u = (f - phi) % 1.
            charge = np.sin(math.pi * np.clip(u / APPUI, 0, 1)) ** .8 * (u < APPUI)
            sc = .14 * np.where(u < APPUI, np.cos(math.pi * u / APPUI), -np.cos(math.pi * (u - APPUI) / (1 - APPUI)))         # omoplate : + en avant
        else:
            r = repos if nom == "AG" else z0
            pince = np.array(PINCE[0] if avant else PINCE[1])
            b = .62 * r
            P = pince + (rot2(b) @ (J[5] - pince)[:, None])[..., 0] + np.stack([-.075 * r, .030 * np.sin(math.pi * r) ** 2], -1)
            fl, sc = .10 * r, z0
            charge = .0 * r
        haut3 = app(tr, (cote * xj, *J[1]))
        haut = haut3[:, 1:].copy()
        if avant:                                                                      # la pointe de l'épaule suit l'omoplate
            pv = app(tr, (cote * xj, *J[0]))[:, 1:]
            haut = pv + (rot2(-sc) @ (haut - pv)[..., None])[..., 0]
        th, F, _ = resout(J, avant, haut, P, b, fl, charge)
        # position des pivots en y z, puis petit dévers latéral : le haut suit le corps, le sabot reste où il est
        lat = haut3[:, 0] - cote * xj
        piv, pts = haut, []
        for j in range(1, 6):
            pts.append(piv)
            if j < 5:
                piv = piv + (rot2(th[:, j - 1]) @ (J[j + 1] - J[j])[:, None])[..., 0]
        if avant:
            res[nom, 0] = pose(quat(X, -sc), (cote * xj, *J[0]), app(tr, (cote * xj, *J[0])) - np.array([cote * xj, *J[0]]))
        else:
            res[nom, 0] = tr
        hC = haut[:, 1] - P[:, 1]
        for j in range(1, 6):
            q = quat(X, th[:, j - 1])
            zc = np.clip((pts[j - 1][:, 1] - P[:, 1]) / hC, 0, 1)
            if j < 5:
                q = qmul(quat(Y, lat / hC), q)
            if j == 5:                                                                  # le sabot est exactement où il doit être
                pts[4] = P
            o = np.array([cote * xj, *J[j]])
            ici = np.stack([cote * xj + lat * zc, pts[j - 1][:, 0], pts[j - 1][:, 1]], -1)
            res[nom, j] = pose(q, o, ici - o)
        res[nom, "ecart"] = np.linalg.norm(pts[4] - P, axis=1)                          # sabot demandé et sabot obtenu (m)
    return res


def dual(P):
    """(quaternion, translation) -> (quaternion, partie duale) : le mélange de deux os garde alors leur articulation en place."""
    q, t = P
    return q, .5 * qmul(np.concatenate([t, 0 * t[..., :1]], -1), q)


def table_os(cl):
    """Clip -> tableau (n, 2 x nombre d'os, 4), signes des quaternions continus d'une ligne à l'autre et d'un os à l'autre."""
    n = len(cl["T", 0][0])
    R = np.zeros((n, 2 * len(OS), 4), "f4")
    for k, c in enumerate(OS):
        q, d = dual(cl[c])
        sg = np.where(q[:, 3:] < 0, -1., 1.)                                       # aucune rotation ne dépasse 180 degrés
        R[:, 2 * k], R[:, 2 * k + 1] = q * sg, d * sg
    return R


def peau(co, s, sl, wl, tab, i, racine=None, tab2=None, i2=0., m=None):
    """Sommets déplacés à la ligne i (éventuellement fractionnaire) d'une table d'os : même calcul que le matériau d'Unreal (quaternions duaux).
    tab2, i2, m : deuxième table (l'arrêt) et amplitude 0..1 de la première ; chaque patte passe de l'une à l'autre à son tour, en se levant."""
    def ligne(T, x):
        n = len(T); i0 = int(math.floor(x)) % n; f = x - math.floor(x)
        return T[i0] * (1 - f) + T[(i0 + 1) % n] * f
    A = ligne(tab, i)
    B = ligne(tab2, i2) if tab2 is not None else A
    pat = np.where(co[:, 1] < .02, 1, 0) + np.where(co[:, 0] > 0, 0, 2)              # 0 AG, 1 DG, 2 AD, 3 DD : ordre des posers
    mt = np.full(len(co), 1. if m is None else m)
    ml = mt if m is None else rampe(0, 1, np.clip(mt * 2.2 - .4 * pat, 0, 1))
    ms = mt if m is None else rampe(0, 1, mt)
    Q, D = np.zeros((len(co), 4)), np.zeros((len(co), 4))
    a = np.clip(np.floor(s), -3, 4).astype(int); f = s - a
    al = np.clip(np.floor(sl), 0, 4).astype(int); fl = sl - al
    for ks, w in ((a + 3, (1 - f) * (1 - wl)), (a + 4, f * (1 - wl)), (9 + 6 * pat + al, (1 - fl) * wl), (10 + 6 * pat + al, fl * wl)):
        mm = np.where(ks < 9, ms, ml)[:, None]
        Q += w[:, None] * (A[2 * ks] * mm + B[2 * ks] * (1 - mm))
        D += w[:, None] * (A[2 * ks + 1] * mm + B[2 * ks + 1] * (1 - mm))
    l = np.linalg.norm(Q, axis=1)[:, None]
    Q /= l; D /= l
    r = qrot(Q, co) + 2 * (Q[:, 3:] * D[:, :3] - D[:, 3:] * Q[:, :3] + np.cross(Q[:, :3], D[:, :3]))
    if m is not None:
        r[:, 2] += .055 * 4 * ml * (1 - ml) * wl * rampe(.5, 3., sl)
    return r if racine is None else r * (1 - racine[:, None]) + co * racine[:, None]


# ------------------------------------------------------------------ assemblage : corps, yeux, crins, harnais
TAILLE = 2048                                          # textures
# bandes libres de l'atlas du cheval (coin haut gauche) : nom -> (u0, u1, v0, v1), v vers le haut
CASES = {"cuir": (.010, .290, .960, .990), "laiton": (.010, .140, .925, .950), "acier": (.150, .290, .925, .950), "feutre": (.010, .290, .885, .915),
         "criniere": (.010, .100, .790, .875), "queue": (.105, .190, .790, .875), "oeil": (.010, .080, .710, .780),
         "rouge": (.095, .125, .745, .775), "jaune": (.135, .165, .745, .775), "blanc": (.095, .125, .705, .735), "vert": (.135, .165, .705, .735)}
H_CAL = -3.55                                          # la mule est posée 3,55 m devant la caisse (street.py, foule.pose_mule)


class Lot:
    """Pièces ajoutées au corps : sommets, faces, UV par sommet, places d'os."""
    def __init__(self):
        self.co, self.F, self.uv, self.s, self.sl, self.wl, self.rac, self.no, self.n = [], [], [], [], [], [], [], [], 0

    def ajoute(self, co, F, uv, s, sl=None, wl=None, rac=None, no=None):
        co = np.asarray(co, float)
        m = len(co)
        z = np.zeros(m)
        self.co.append(co)
        self.F += [[i + self.n for i in f] for f in F]
        self.uv.append(np.broadcast_to(uv, (m, 2)))
        self.s.append(np.broadcast_to(s, m) * 1.)
        for l, v in ((self.sl, sl), (self.wl, wl), (self.rac, rac)):
            l.append(z if v is None else np.broadcast_to(v, m) * 1.)
        self.no.append(np.full((m, 3), np.nan) if no is None else np.asarray(no, float))
        self.n += m


def case(nom, a, b):
    u0, u1, v0, v1 = CASES[nom]
    return np.stack(np.broadcast_arrays(u0 + (u1 - u0) * np.asarray(a, float), v0 + (v1 - v0) * np.asarray(b, float)), -1)


def lisse_ligne(P, n):
    """Courbe de Catmull-Rom par les points P, n points à pas régulier."""
    P = np.asarray(P, float)
    Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    C = []
    for k in range(1, len(P)):
        t = np.linspace(0, 1, 24, endpoint=False)[:, None]
        a, b, c, d = Q[k - 1:k + 3]
        C.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    C = np.vstack(C + [P[-1:]])
    l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
    x = np.linspace(0, l[-1], n)
    return np.stack([np.interp(x, l, C[:, j]) for j in range(3)], 1)


def unit(v):
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)


def tube(P, r, n=8, ferme=False):
    P = np.asarray(P, float)
    m = len(P)
    r = np.broadcast_to(r, m)
    d = unit(np.gradient(P, axis=0) if not ferme else np.roll(P, -1, 0) - np.roll(P, 1, 0))
    u = np.zeros_like(P)
    ref = np.array([1., 0, 0]) if abs(d[0, 0]) < .8 else np.array([0, 0, 1.])
    u[0] = unit(np.cross(d[0], ref))
    for i in range(1, m):
        u[i] = unit(u[i - 1] - (u[i - 1] @ d[i]) * d[i])
    w = np.cross(d, u)
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    no = np.cos(a)[None, :, None] * u[:, None] + np.sin(a)[None, :, None] * w[:, None]
    co = P[:, None] + no * r[:, None, None]
    F = [[i * n + j, i * n + (j + 1) % n, (i + 1) % m * n + (j + 1) % n, (i + 1) % m * n + j] for i in range(m if ferme else m - 1) for j in range(n)]
    if not ferme:
        F += [list(range(n))[::-1], list(range((m - 1) * n, m * n))]
    long = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    return co.reshape(-1, 3), F, np.repeat(long, n), np.tile(np.abs(2 * (a / (2 * math.pi)) - 1), m), no.reshape(-1, 3)


def onde(l, p=.55):
    """Avance dans une bande sans raccord visible : aller et retour sur la longueur."""
    return np.abs((np.asarray(l) / p) % 2 - 1)


def ruban(P, N, larg, ep, ferme=False):
    """Sangle plate : axe P, normale sortante N, largeur, épaisseur."""
    P, N = np.asarray(P, float), unit(np.asarray(N, float))
    m = len(P)
    d = unit(np.gradient(P, axis=0) if not ferme else np.roll(P, -1, 0) - np.roll(P, 1, 0))
    L = unit(np.cross(d, N))
    N = unit(np.cross(L, d))
    larg = np.broadcast_to(larg, m)[:, None]
    prof = [(-.5, 0, .02), (-.5, 1, .0), (-.42, 1.25, .10), (0, 1.35, .5), (.42, 1.25, .90), (.5, 1, 1.), (.5, 0, .98)]
    co = np.stack([P + L * larg * a + N * ep * b for a, b, _ in prof], 1)
    k = len(prof)
    F = [[i * k + j, i * k + (j + 1) % k, (i + 1) % m * k + (j + 1) % k, (i + 1) % m * k + j] for i in range(m if ferme else m - 1) for j in range(k)]     # faces vers l'extérieur
    long = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    return co.reshape(-1, 3), F, np.repeat(long, k), np.tile([c for *_, c in prof], m)


def habille(co, arbre):
    """Harnais, yeux et crins. co : sommets du corps ; arbre : BVH du corps. Rend le Lot."""
    from mathutils import Vector
    rng = np.random.default_rng(7)
    L = Lot()

    def surf(p, ecart=0.):
        """Point de la peau le plus proche, écarté de `ecart`, et sa normale."""
        q, n, *_ = arbre.find_nearest(Vector(p))
        n = np.array(n)
        return np.array(q) + n * ecart, n

    def plaque_sur(P, ecart):
        R = [surf(p, ecart) for p in P]
        return np.array([r[0] for r in R]), np.array([r[1] for r in R])

    def lisse_n(N, k=2):
        for _ in range(k):
            N = np.vstack([N[:1], (N[:-2] + N[1:-1] * 2 + N[2:]) / 4, N[-1:]])
        return N

    def suivre(P):
        """Places d'os de la peau sous chaque point."""
        return places(np.array([surf(p)[0] for p in P]))

    def sangle(pts, larg, n, ep=.005, ecart=.002, fixe=None, colle=True, matiere="cuir", tours=3, ferme=False, rac=None):
        P = lisse_ligne(pts, n)
        if colle:
            P, N = plaque_sur(P, ecart)
            for _ in range(tours):                                                  # tendue : ne descend pas dans les creux
                P[1:-1] = P[1:-1] * .5 + (P[:-2] + P[2:]) * .25
                Q, N = plaque_sur(P, ecart)
                sous = ((P - Q) * N).sum(1) < 0
                P[sous] = Q[sous]
        else:
            N = unit(P - np.array([0, 0, 0]) * 1.); N = np.stack([np.sign(P[:, 0]) + 0., 0 * P[:, 1], 0 * P[:, 1]], 1)
        c, F, l, b = ruban(P, lisse_n(N), larg, ep, ferme)
        k = len(c) // n
        if fixe is None:
            s, sl, wl = (np.repeat(v, k) for v in suivre(P))
        else:
            s, sl, wl = np.full(len(c), float(fixe)), None, None
        L.ajoute(c, F, case(matiere, onde(l), b), s, sl, wl, rac)
        return P, N

    def tuyau(pts, r, n, s, matiere="cuir", m=8, rac=None, courbe=True, sl=None, wl=None):
        P = lisse_ligne(pts, n) if courbe else np.asarray(pts, float)
        c, F, l, b, no = tube(P, r, m)
        g = lambda v: v if v is None or np.ndim(v) == 0 else np.repeat(v, m)
        L.ajoute(c, F, case(matiere, onde(l), b), g(s), g(sl), g(wl), g(rac), no)
        return P

    def anneau(c, r, ep, axe, s, matiere="laiton", n=18):
        axe = unit(np.array(axe, float))
        u = unit(np.cross(axe, [0, 0, 1.] if abs(axe[2]) < .9 else [1., 0, 0])); w = np.cross(axe, u)
        a = np.linspace(0, 2 * math.pi, n, endpoint=False)
        P = np.array(c, float) + r * (np.cos(a)[:, None] * u + np.sin(a)[:, None] * w)
        q, F, l, b, no = tube(P, ep, 6, True)
        L.ajoute(q, F, case(matiere, onde(l), b), s, no=no)

    # ---- yeux
    for sg in (-1, 1):
        c = en_mule(np.array([OEIL_C * [sg, 1, 1], [sg * .2, .5, 1.5]]))[0]
        ax = unit(np.array([sg, -.30, .05]))
        u = unit(np.cross([0, 0, 1.], ax)); v = np.cross(ax, u)
        n, m = 14, 24
        P, UV, F = [ax], [(.5, .5)], []
        for i in range(1, n):
            t = math.pi * .62 * i / (n - 1)
            for j in range(m):
                a = 2 * math.pi * j / m
                P.append(ax * math.cos(t) + (u * math.cos(a) + v * math.sin(a)) * math.sin(t))
                r_ = min(.5, .5 * t / (math.pi * .5))
                UV.append((.5 + r_ * math.cos(a), .5 + r_ * math.sin(a)))
        P = np.array(P)
        F += [[0, 1 + j, 1 + (j + 1) % m] for j in range(m)]
        F += [[1 + i * m + j, 1 + (i + 1) * m + j, 1 + (i + 1) * m + (j + 1) % m, 1 + i * m + (j + 1) % m] for i in range(n - 2) for j in range(m)]
        UV = np.array(UV)
        c = c + np.array([sg * -.0005, 0, 0])
        L.ajoute(c + P * [.0315 * .97, .0325, .0325], F, case("oeil", UV[:, 0], UV[:, 1]), 5., no=P)

    # ---- crinière tondue, toupet
    def brins(B, D, long, larg, seg, nom, s, courbe, N, bas=0.):
        """Brins de crin : racines B, directions D, longueurs, flexion vers `courbe`."""
        n = len(B)
        t = np.linspace(0, 1, seg + 1)
        lat = unit(np.cross(D, unit(rng.normal(size=(n, 3)))))
        P = B[:, None] + D[:, None] * (long[:, None, None] * t[None, :, None]) + courbe[:, None] * (long[:, None, None] * t[None, :, None] ** 2)
        e = larg[:, None] * (1 - .85 * t[None] ** 2.2) * .5
        c = np.stack([P - lat[:, None] * e[..., None], P + lat[:, None] * e[..., None]], 2).reshape(-1, 3)
        k = 2 * (seg + 1)
        F = [[i * k + 2 * j, i * k + 2 * j + 1, i * k + 2 * j + 3, i * k + 2 * j + 2] for i in range(n) for j in range(seg)]
        va = np.repeat(rng.random(n), k)
        uv = case(nom, .04 + .92 * va, np.tile(np.repeat(bas + (1 - bas) * t, 2), n) * .96 + .02)
        L.ajoute(c, F, uv, s(c), no=np.repeat(unit(N + rng.normal(size=N.shape) * .18), k, 0))

    def crete(y):
        q = arbre.ray_cast(Vector((0, y, 2.6)), Vector((0, 0, -1)))
        return np.array(q[0]), np.array(q[1])
    ys = np.linspace(-.50, -1.03, 60)
    C = np.array([crete(y)[0] for y in ys])
    d = unit(np.gradient(C, axis=0)); Nn = unit(np.cross(d, [1., 0, 0])); Nn = np.where(Nn[:, 2:] < 0, -Nn, Nn)
    n = 4200
    k = rng.random(n) * 59
    B = np.stack([np.interp(k, np.arange(60), C[:, j]) for j in range(3)], 1)
    Nb = unit(np.stack([np.interp(k, np.arange(60), Nn[:, j]) for j in range(3)], 1))
    db = unit(np.stack([np.interp(k, np.arange(60), d[:, j]) for j in range(3)], 1))
    lx = rng.normal(0, .007, n).clip(-.016, .016)
    B = B + np.stack([lx, 0 * lx, 0 * lx], 1) - Nb * .008
    lon = (.020 + .040 * rampe(0, 14, k) * rampe(61, 50, k) ** .5) * rng.uniform(.93, 1.05, n)
    D = unit(Nb + db * rng.normal(.10, .05, n)[:, None] + np.stack([lx * 14 + rng.normal(0, .045, n), 0 * lx, 0 * lx], 1))
    sN = lambda c: places(c)[0]
    brins(B, D, lon + .008, rng.uniform(.004, .0065, n), 2, "criniere", sN, db * .05, unit(Nb * .4 + np.stack([np.sign(lx) * .9, 0 * lx, 0 * lx], 1)))
    n = 170                                                                       # toupet
    p0 = crete(-1.045)[0]
    B = p0 + np.stack([rng.normal(0, .016, n).clip(-.035, .035), rng.uniform(-.03, .02, n), 0 * lx[:n] - .006], 1)
    D = unit(np.stack([rng.normal(0, .25, n), rng.uniform(-1.0, -.5, n), rng.uniform(.25, .8, n)], 1))
    brins(B, D, rng.uniform(.04, .085, n), rng.uniform(.003, .005, n), 3, "criniere", lambda c: np.full(len(c), 5.), np.tile([0, -.25, -.7], (n, 1)), D * .3 + [0, -.4, .8])

    # ---- queue : tronçon charnu à poil ras, puis crins peu fournis
    axe = lisse_ligne([(0, .80, 1.335), (0, .868, 1.245), (0, .900, 1.12), (0, .910, 1.00), (0, .912, .93)], 24)
    sq = lambda c: -(rampe(1.36, 1.27, c[:, 2]) + rampe(1.22, 1.06, c[:, 2]) + rampe(1.02, .86, c[:, 2]))
    c, F, l, b, no = tube(axe, np.interp(np.linspace(0, 1, 24), [0, .2, .8, 1], [.024, .023, .013, .006]), 12)
    L.ajoute(c, F, case("queue", .1 + .8 * b, .02 + .12 * onde(l)), sq(c), no=no)
    n = 1500
    k = rng.random(n) ** .8
    ra = np.stack([np.interp(k, np.linspace(0, 1, 24), axe[:, j]) for j in range(3)], 1)
    a = rng.uniform(0, 2 * math.pi, n)
    er = np.stack([np.cos(a), np.sin(a), 0 * a], 1)
    B = ra + er * np.interp(k, [0, 1], [.019, .006])[:, None]
    lon = np.interp(k, [0, .35, .7, 1], [.10, .30, .46, .50]) * rng.uniform(.65, 1.12, n)
    D = unit(er * rng.uniform(.10, .34, n)[:, None] * np.interp(k, [0, .4, 1], [1.1, .8, .9])[:, None] + [0, .06, -1.])
    brins(B, D, lon, rng.uniform(.004, .007, n), 5, "queue", sq, -er * .10, unit(er + [0, .3, .1]))

    # ---- harnais. Collier : bourrelet ovale au bas de l'encolure, attelles de métal, traits
    c0, nc = np.array([0, -.665, 1.27]), unit(np.array([0, -.80, .42]))             # plan du collier : perpendiculaire à l'encolure, un peu couché
    vh = unit(np.cross([1., 0, 0], nc)); vh = vh if vh[2] > 0 else -vh
    a = np.linspace(0, 2 * math.pi, 72, endpoint=False)
    R = []
    for t in a:
        dd = math.sin(t) * vh + math.cos(t) * np.array([1., 0, 0])
        h = arbre.ray_cast(Vector(c0 + dd * .55), Vector(-dd), .55)
        R.append(np.linalg.norm(np.array(h[0]) - c0) if h[0] is not None else .2)
    R = np.array(R)
    for _ in range(6):
        R = np.maximum(R * .0 + (np.roll(R, 1) + R * 2 + np.roll(R, -1)) / 4, R * .98)
    ep = .036 - .012 * np.clip(np.sin(a), 0, 1) ** 2 + .008 * np.clip(-np.sin(a), 0, 1)
    dirs = np.sin(a)[:, None] * vh + np.cos(a)[:, None] * np.array([1., 0, 0])
    P = c0 + dirs * (R + ep * .62)[:, None]
    q, F, l, b, no = tube(P, ep, 14, True)
    q = q + ((q - np.repeat(P, 14, 0)) @ nc)[:, None] * nc * .55                    # plus long que haut : section ovale dans le sens de l'encolure
    L.ajoute(q, F, case("feutre", onde(l), b), 2.12, no=no)
    P2 = c0 - nc * .012 + dirs * (R + ep * 1.55)[:, None]
    q, F, l, b, no = tube(P2, .017, 8, True)
    L.ajoute(q, F, case("cuir", onde(l), b), 2.12, no=no)                          # bourrelet avant de cuir
    for sg in (-1, 1):
        t = np.linspace(-1.12, 1.34, 34)
        t = t if sg > 0 else math.pi - t
        dd = np.sin(t)[:, None] * vh + np.cos(t)[:, None] * np.array([1., 0, 0])
        Ri = np.interp(np.mod(t, 2 * math.pi), a, R + ep * 1.75, period=2 * math.pi)
        H = c0 + nc * .004 + dd * Ri[:, None]
        bout = [H[-1] + vh * .05 + [sg * .012, 0, 0], H[-1] + vh * .10 + [sg * .030, 0, 0]]
        tuyau(np.vstack([H, bout]), np.interp(np.arange(60), [0, 52, 59], [.0095, .0095, .0075]), 60, 2.12, "laiton", 8)
        L.ajoute(*_boule(bout[-1], .016), case("laiton", .5, .5), 2.12)
        j = 15
        anneau(H[24] + dd[24] * .02, .021, .0035, [1, .2, 0], 2.12)                    # passe-guides de l'attelle
        # trait : de l'attelle au palonnier de la calèche, le long du flanc, à travers la dossière
        A = H[11] + dd[11] * .012
        tr = np.array([A, [sg * .285, -.38, 1.085], [sg * .290, -.12, 1.07], [sg * .295, .25, 1.055], [sg * .325, .60, 1.03], [sg * .335, .78, 1.02]])
        P = lisse_ligne(tr, 40)
        P[:, 0] = sg * np.maximum(np.abs(P[:, 0]), .0)
        N = np.tile([sg * 1., 0, 0], (40, 1))
        q, F, l, b = ruban(P, N, .042, .007)
        rc = np.repeat(rampe(-.45, .60, P[:, 1]), 7)
        L.ajoute(q, F, case("cuir", onde(l), b), 2.1, rac=rc)
        L.ajoute(*_boule(A, .015), case("laiton", .5, .5), 2.12)

    # sellette, dossière, sous-ventrière, boucles des brancards
    gy = -.15
    tour = []
    for t in np.linspace(math.pi / 2, math.pi / 2 + 2 * math.pi, 60, endpoint=False):
        dd = np.array([math.cos(t), 0, math.sin(t)])
        o = np.array([0, gy - .02 * math.sin(t), 1.16])
        h = arbre.ray_cast(Vector(o + dd * .6), Vector(-dd), .6)
        tour.append(np.array(h[0]) + dd * .004)
    tour = np.array(tour)
    tp = tour - [0, 0, 1.16]; tp[:, 1] = 0
    q, F, l, b = ruban(tour, tp, .055, .006, True)
    L.ajoute(q, F, case("cuir", onde(l), b), np.repeat(places(tour)[0], 7))
    i = np.r_[52:60, 0:9]
    pad = tour[i] + unit(tp[i]) * .004
    q, F, l, b = ruban(pad, tp[i], np.interp(np.arange(17), [0, 5, 11, 16], [.09, .15, .15, .09]), .020)
    L.ajoute(q, F, case("feutre", onde(l), b), np.repeat(places(tour[i])[0], 7))
    q, F, l, b = ruban(pad + unit(tp[i]) * .022, tp[i], .085, .010)
    L.ajoute(q, F, case("cuir", onde(l), b), np.repeat(places(tour[i])[0], 7))
    sg_s = float(places(tour[:1])[0][0])
    for sg in (-1, 1):
        p, nn = surf((sg * .075, gy, 1.6), .036)
        tuyau([p, p + nn * .035], .006, 4, sg_s, "laiton", 6)
        anneau(p + nn * .052, .020, .004, [0, 1, 0], sg_s)
        # boucle qui porte le brancard : descend de la sellette, tourne autour du bois (x 0,31 ; z 1,06), que la calèche tient
        p1, _ = surf((sg * .25, gy, 1.34), .008)
        q, F, l, b = ruban(lisse_ligne([p1, [sg * .285, gy, 1.22], [sg * .325, gy, 1.115]], 12), np.tile([sg * 1., 0, .2], (12, 1)), .036, .006)
        L.ajoute(q, F, case("cuir", onde(l), b), sg_s, rac=np.repeat(np.linspace(0, 1, 12) ** 1.5, 7))
        t = np.linspace(0, 2 * math.pi, 22, endpoint=False)
        ZB = 1.067
        P = np.stack([sg * .312 + .037 * np.cos(t), np.full(22, gy), ZB + .040 * np.sin(t)], 1)
        q, F, l, b = ruban(P, P - [sg * .312, gy, ZB], .042, .006, True)
        L.ajoute(q, F, case("cuir", onde(l), b), sg_s, rac=1.)
    # courroie du dos et croupière
    dos = [(0, y, 1.62) for y in np.linspace(gy + .03, .62, 9)]
    sangle([surf(p, .003)[0] for p in dos] + [surf((0, .74, 1.45), .003)[0]], .030, 44, ecart=.003)
    for sg in (-1, 1):
        P = lisse_ligne([surf((0, .72, 1.45), .006)[0], (sg * .030, .79, 1.375), (sg * .034, .845, 1.325), (0, .862, 1.300)], 16)
        q, F, l, b, no = tube(P, .008, 8)
        L.ajoute(q, F, case("cuir", onde(l), b), np.repeat(np.linspace(0, -.55, 16), 8), no=no)
    # avaloire : autour des fesses, tenue par deux courroies de croupe, reliée aux brancards
    def coupe(z, y0, y1, n):
        """Contour horizontal des fesses à la hauteur z."""
        P = []
        for t in np.linspace(-1, 1, n):
            an = t * 1.62
            dd = np.array([math.sin(an), math.cos(an), 0])
            o = np.array([0, .47, z])
            h = arbre.ray_cast(Vector(o + dd * .7), Vector(-dd), .7)
            P.append(np.array(h[0]) + dd * .006)
        return np.array(P)
    P = coupe(1.10, 0, 0, 56)
    for _ in range(30):
        Q = P.copy(); Q[1:-1] = P[1:-1] * .5 + (P[:-2] + P[2:]) * .25
        dv = P - [0, .47, 1.10]
        P = np.where((np.linalg.norm(Q - [0, .47, 1.10], axis=1) >= np.linalg.norm(dv, axis=1))[:, None], Q, P)
    s, sl, wl = suivre(P)
    q, F, l, b = ruban(P, P - [0, .47, 1.10], .050, .008)
    L.ajoute(q, F, case("cuir", onde(l), b), *(np.repeat(v, 7) for v in (s, sl, wl * .8)))
    for sg in (-1, 1):
        fin = P[-1] if sg > 0 else P[0]
        w0 = (wl[-1] if sg > 0 else wl[0]) * .8
        q, F, l, b = ruban(lisse_ligne([fin, [sg * .285, .28, 1.09], [sg * .325, .16, 1.075]], 14), np.tile([sg * 1., 0, 0], (14, 1)), .032, .006)
        L.ajoute(q, F, case("cuir", onde(l), b), 0.3, np.zeros(98), np.repeat(np.linspace(w0, 0, 14), 7), np.repeat(np.linspace(0, 1, 14), 7))
        L.ajoute(*_anneau_plat(fin + [sg * .006, 0, 0], .022, .0045), case("laiton", .5, .5), float(s[-1]), wl=w0)
        for y0, y1 in ((.36, .44), (.60, .70)):                                           # courroies de croupe
            a0 = surf((0, y0, 1.6), .004)[0]
            j = int(np.argmin(np.linalg.norm(P - [sg * .5, y1, 1.10], axis=1)))
            sangle([a0, surf((sg * .14, y0 * .6 + y1 * .4, 1.46), .004)[0], surf((sg * .30, y0 * .3 + y1 * .7, 1.28), .004)[0], P[j]], .024, 26, ecart=.003)

    # ---- bride : têtière, frontal, montants, œillères, muserolle, sous-gorge, mors ; tout suit la tête (place 5)
    T = lambda x, y, z: (x, *tete_mule((y, z)))
    for sg in (-1, 1):
        g = lambda P: [tuple(surf(p, .003)[0]) for p in P]
        haut = [T(0, -.375, 1.95), T(sg * .07, -.365, 1.90), T(sg * .13, -.385, 1.83), T(sg * .14, -.435, 1.73)]
        montant = [T(sg * .14, -.435, 1.73), T(sg * .13, -.475, 1.65), T(sg * .11, -.525, 1.55), T(sg * .09, -.558, 1.475)]
        sangle(g(haut + montant[1:]), .022, 40, .004, .002, 5.)
        sangle(g([T(sg * .13, -.385, 1.83), T(sg * .15, -.31, 1.72), T(sg * .08, -.285, 1.61), T(0, -.29, 1.585)]), .017, 26, .004, .003, 5., tours=6)
        sangle(g([T(0, -.505, 1.86), T(sg * .06, -.485, 1.86), T(sg * .11, -.44, 1.835), T(sg * .13, -.40, 1.825)]), .024, 20, .004, .003, 5.)
        # œillère : plaque de cuir bombée, écartée de l'œil
        m = en_mule(np.array([OEIL_C * [sg, 1, 1], [sg * .2, .5, 1.5]]))[0]
        av, hz = unit(np.array([0, *(np.array(tete_mule((-.56, 1.62))) - tete_mule((-.50, 1.78)))])), None
        hz = np.array([0, -av[2], av[1]]); hz = hz if hz[1] < 0 else -hz                       # vers l'avant du chanfrein
        nu, nv = 13, 11
        c, uv = [], []
        for i in range(nu):
            for j in range(nv):
                uu, vv = 2 * i / (nu - 1) - 1, 2 * j / (nv - 1) - 1
                k = 1 / max(1e-6, (abs(uu) ** 3.2 + abs(vv) ** 3.2) ** (1 / 3.2)) * max(abs(uu), abs(vv)) if (uu or vv) else 0
                uu, vv = uu * k, vv * k
                e = .052 + .034 * rampe(-.9, .9, vv) - .006 * uu ** 2                              # ouverte vers l'avant
                c.append(m + np.array([sg * (e - .012), 0, 0]) + av * uu * .058 + hz * (vv * .056 - .018)); uv.append(max(abs(2 * i / (nu - 1) - 1), abs(2 * j / (nv - 1) - 1)))
        c, uv = np.array(c), np.array(uv)
        F = [[i * nv + j, i * nv + j + 1, (i + 1) * nv + j + 1, (i + 1) * nv + j] for i in range(nu - 1) for j in range(nv - 1)]
        for dx, inv in ((0, sg < 0), (-sg * .005, sg > 0)):
            L.ajoute(c + [dx, 0, 0], [f[::-1] if inv else f for f in F], case("cuir", .5 + .4 * (c[:, 1] - m[1]) / .06, .5 + .47 * uv), 5.)
        ar = c[[i * nv for i in range(nu)]]
        # patte qui tient l'œillère au montant
        sangle([ar[6] + [0, 0, 0], ar[6] * .5 + surf(ar[6] + av * .0, .004)[0] * .5, surf(T(sg * .14, -.45, 1.70), .005)[0]], .030, 8, .004, .0, 5., colle=False)
        # mors, anneau, guides jusqu'au cocher (x 0,14, 1,80 m derrière le milieu de la mule, à 1,45 m)
        bm = surf(T(sg * .09, -.566, 1.452), .006)[0]
        anneau(bm + [sg * .004, 0, 0], .034, .0042, [1, 0, 0], 5., "acier", 24)
        tuyau([bm + [-sg * .05, 0, 0], bm + [sg * .012, 0, 0]], .0065, 4, 5., "acier", 8)
        Hg = c0 + nc * .004 + (np.sin(.62) * vh + sg * np.cos(.62) * np.array([1., 0, 0])) * (float(np.interp(.62, a, R + ep * 1.75)) + .02)
        pt, nn = surf((sg * .075, gy, 1.6), .036); pt = pt + nn * .052
        mi = [bm + [sg * .006, .03, .0], bm * .5 + Hg * .5 + [sg * .035, 0, -.03], Hg, Hg * .5 + pt * .5 - [0, 0, .008], pt, [sg * .09, .30, 1.555], [sg * .10, .70, 1.535], [sg * .13, 1.25, 1.475], [sg * .14, 1.80, 1.45]]
        P = lisse_ligne(mi, 90)
        yb, yh = bm[1], Hg[1]
        ss = np.where(P[:, 1] < yh, 2.12 + (5 - 2.12) * np.clip((yh - P[:, 1]) / (yh - yb), 0, 1) ** 1.0, np.interp(P[:, 1], [yh, pt[1]], [2.12, sg_s]))
        q, F, l, b = ruban(P, np.tile([sg * 1., 0, .25], (90, 1)), .020, .0035)
        L.ajoute(q, F, case("cuir", onde(l), b), np.repeat(ss, 7), rac=np.repeat(rampe(gy, .9, P[:, 1]), 7))
    # muserolle
    o = np.array(T(0, -.555, 1.525))
    f1 = unit(np.array(T(0, -.60, 1.44)) - T(0, -.50, 1.62)); hh = np.array([0, -f1[2], f1[1]])
    M = []
    for t in np.linspace(0, 2 * math.pi, 44, endpoint=False):
        dd = math.cos(t) * np.array([1., 0, 0]) + math.sin(t) * hh
        h = arbre.ray_cast(Vector(o + dd * .3), Vector(-dd), .3)
        M.append(np.array(h[0]) + dd * .005)
    M = np.array(M)
    for _ in range(6):
        M = M * .5 + (np.roll(M, 1, 0) + np.roll(M, -1, 0)) * .25 + unit(M - o) * .0006
    q, F, l, b = ruban(M, M - o, .026, .005, True)
    L.ajoute(q, F, case("cuir", onde(l), b), 5.)
    # fleurs de tissu sur le frontal et la têtière, comme sur les mules du Vieux Carré
    for k, (x, y, z, r, coul) in enumerate(((-.070, -.487, 1.870, .026, "rouge"), (-.030, -.505, 1.885, .030, "jaune"), (.014, -.508, 1.880, .028, "rouge"), (.056, -.493, 1.875, .028, "blanc"),
                                             (-.008, -.475, 1.905, .026, "blanc"), (.090, -.462, 1.852, .022, "rouge"), (-.098, -.455, 1.850, .022, "jaune"))):
        p, nn = surf(T(x * 1.0, y, z), .012)
        nn = unit(nn + np.array([0, -.5, .5]))
        c, F = _fleur(p, nn, r, rng)
        L.ajoute(c, F, case(coul, np.linspace(.2, .8, len(c)), .5), 5.)
        c, F = _fleur(p - nn * .008, nn, r * 1.25, rng, 4, .35)
        L.ajoute(c, F, case("vert", np.linspace(.2, .8, len(c)), .5), 5.)
        L.ajoute(*_boule(p + nn * r * .28, r * .22), case("jaune" if coul != "jaune" else "rouge", .5, .5), 5.)
    return L


def _boule(c, r, n=8, m=10):
    P = [(0, 0, 1.)]
    for i in range(1, n):
        for j in range(m):
            t, a = math.pi * i / n, 2 * math.pi * j / m
            P.append((math.sin(t) * math.cos(a), math.sin(t) * math.sin(a), math.cos(t)))
    P.append((0, 0, -1.))
    e = len(P) - 1
    F = [[0, 1 + j, 1 + (j + 1) % m] for j in range(m)]
    F += [[1 + (i - 1) * m + j, 1 + i * m + j, 1 + i * m + (j + 1) % m, 1 + (i - 1) * m + (j + 1) % m] for i in range(1, n - 1) for j in range(m)]
    F += [[e, 1 + (n - 2) * m + (j + 1) % m, 1 + (n - 2) * m + j] for j in range(m)]
    return np.asarray(c, float) + r * np.array(P), F


def _anneau_plat(c, r, ep):
    a = np.linspace(0, 2 * math.pi, 18, endpoint=False)
    q, F, *_ = tube(np.asarray(c, float) + r * np.stack([0 * a, np.cos(a), np.sin(a)], 1), ep, 6, True)
    return q, F


def _fleur(p, n, r, rng, pet=6, creux=.55):
    """Fleur de tissu : deux rangs de pétales ronds."""
    u = unit(np.cross(n, [1., .1, .2])); w = np.cross(n, u)
    P, F = [], []
    for rang, (rr, h) in enumerate(((1., 0.), (.65, .3))):
        for k in range(pet):
            a = 2 * math.pi * (k + rang * .5) / pet + rng.normal(0, .08)
            d, l = u * math.cos(a) + w * math.sin(a), -u * math.sin(a) + w * math.cos(a)
            i0 = len(P)
            for t, e in ((.05, .06), (.35, .30), (.70, .44), (.95, .30)):
                for sg in (-1, 0, 1):
                    P.append(p + r * rr * (d * t + l * e * sg) + n * r * (h + creux * t ** 1.6 * .6 + .10 * abs(sg) * t))
            for i in range(3):
                for j in range(2):
                    q = i0 + i * 3 + j
                    F.append([q, q + 3, q + 4, q + 1])
    return np.array(P), F


def corps(tris=40000):
    """Le corps : cheval transformé, lissé, modelé, simplifié. Rend (objet Blender, co, places, oreille, paupière, images)."""
    import bpy
    co, F, uv, im = charge_cheval()
    oreille_ = masque_oreille(co)
    base = np.array([.083, -.425, 1.872]); axe = np.array([.062, -.10, .088])
    t = ((np.abs(co[:, 0]) - base[0]) * axe[0] + (co[:, 1] - base[1]) * axe[1] + (co[:, 2] - base[2]) * axe[2]) / (axe @ axe)
    pe = np.where(oreille_, rampe(-.02, .22, t), 0.)
    ouv, lid = ouvre_yeux(co)
    me = maillage("mule", en_mule(ouv), F, uv)
    o = bpy.data.objects.new("mule", me)
    bpy.context.scene.collection.objects.link(o)
    for nom, p in (("oreille", pe), ("paupiere", lid)):
        g = o.vertex_groups.new(name=nom)
        for i in np.nonzero(p > 1e-4)[0]:
            g.add([int(i)], float(p[i]), "REPLACE")
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    m = o.modifiers.new("s", "SUBSURF"); m.levels = m.render_levels = 2
    bpy.ops.object.modifier_apply(modifier="s")
    me = o.data
    v = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", v); v = v.reshape(-1, 3)
    no = np.empty_like(v).ravel(); me.vertices.foreach_get("normal", no)
    me.vertices.foreach_set("co", sculpte(v, no.reshape(-1, 3)).ravel())
    m = o.modifiers.new("d", "DECIMATE")
    m.ratio, m.use_symmetry, m.symmetry_axis = tris / sum(len(p.vertices) - 2 for p in me.polygons), True, "X"
    m.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier="d")
    me = o.data
    v = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", v); v = v.reshape(-1, 3)
    gr = {g.index: g.name for g in o.vertex_groups}
    W = {n: np.zeros(len(v)) for n in gr.values()}
    for x in me.vertices:
        for g in x.groups:
            W[gr[g.group]][x.index] = g.weight
    return o, v, W["oreille"], W["paupiere"], im


def assemble(tris=40000):
    """Mule harnachée, un seul maillage. Rend (objet, dictionnaire des places d'os par sommet, images du cheval)."""
    import bpy
    from mathutils.bvhtree import BVHTree
    o, v, pe, lid, im = corps(tris)
    me = o.data
    tri = [list(p.vertices) for p in me.polygons]
    L = habille(v, BVHTree.FromPolygons([tuple(p) for p in v], tri))
    s, sl, wl = places(v)
    uvc = np.empty(len(me.loops) * 2); me.uv_layers[0].data.foreach_get("uv", uvc)
    noc = np.empty(len(v) * 3); me.vertices.foreach_get("normal", noc)
    n0 = len(v)
    co = np.vstack([v] + L.co)
    F = tri + [[i + n0 for i in f] for f in L.F]
    uvl = np.vstack(L.uv)
    uv = np.vstack([uvc.reshape(-1, 2), uvl[[i for f in L.F for i in f]]])
    m2 = maillage("mule_harnachee", co, F, uv)
    nl = np.vstack(L.no)
    auto = np.empty(len(co) * 3); m2.vertices.foreach_get("normal", auto); auto = auto.reshape(-1, 3)
    N = np.vstack([noc.reshape(-1, 3), np.where(np.isnan(nl), auto[n0:], nl)])
    m2.normals_split_custom_set_from_vertices([tuple(x) for x in unit(N)])
    z = np.zeros(L.n)
    P = {"s": np.r_[s, np.concatenate(L.s)], "sl": np.r_[sl, np.concatenate(L.sl)], "wl": np.r_[wl, np.concatenate(L.wl)], "racine": np.r_[0 * s, np.concatenate(L.rac)],
         "oreille": np.r_[pe, z], "paupiere": np.r_[lid, z], "n_corps": n0, "co": co, "no": unit(N)}
    bpy.data.objects.remove(o)
    o2 = bpy.data.objects.new("mule", m2)
    bpy.context.scene.collection.objects.link(o2)
    return o2, P, im


# ------------------------------------------------------------------ textures (calculées ; seule matière extérieure : le relief et les nuances du cheval CC0)
def flou(a, r):
    """Flou de boîte répété (presque gaussien), sans dépendance."""
    r = max(1, int(r))
    a = a.astype("f4")
    for ax in (0, 1):
        for _ in range(2):
            p = np.concatenate([np.take(a, [0] * (r + 1), ax), a, np.take(a, [-1] * r, ax)], ax)
            c = np.cumsum(p, ax, dtype="f8")
            n = a.shape[ax]
            a = ((np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n) , ax) if False else np.take(c, np.arange(n) + 2 * r, ax)) - np.concatenate([np.zeros_like(np.take(c, [0], ax)), np.take(c, np.arange(n - 1), ax)], ax)) / (2 * r)
            a = a.astype("f4")
    return a


def raster(uv, tri, val, n):
    """Interpole val (sommets de face) dans le plan des UV ; rend l'image (n, n, k), ligne 0 en bas, et le masque."""
    R = np.zeros((n, n, val.shape[2]), "f4")
    M = np.zeros((n, n), bool)
    P = uv * n - .5
    for a in range(len(tri)):
        p = P[a]
        x0, y0 = np.floor(p.min(0)).astype(int) - 1
        x1, y1 = np.ceil(p.max(0)).astype(int) + 2
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, n), min(y1, n)
        d = (p[1, 0] - p[0, 0]) * (p[2, 1] - p[0, 1]) - (p[2, 0] - p[0, 0]) * (p[1, 1] - p[0, 1])
        if abs(d) < 1e-9 or x1 <= x0 or y1 <= y0:
            continue
        X, Y = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1))
        w1 = ((X - p[0, 0]) * (p[2, 1] - p[0, 1]) - (p[2, 0] - p[0, 0]) * (Y - p[0, 1])) / d
        w2 = ((p[1, 0] - p[0, 0]) * (Y - p[0, 1]) - (X - p[0, 0]) * (p[1, 1] - p[0, 1])) / d
        w0 = 1 - w1 - w2
        k = (w0 > -.02) & (w1 > -.02) & (w2 > -.02)
        if k.any():
            R[Y[k], X[k]] = w0[k, None] * val[a, 0] + w1[k, None] * val[a, 1] + w2[k, None] * val[a, 2]
            M[Y[k], X[k]] = True
    return R, M


def deborde(R, M, tours=14):
    """Prolonge l'image hors des îlots d'UV (pas de liseré aux coutures)."""
    R, M = R.copy(), M.copy()
    for _ in range(tours):
        S, C = np.zeros_like(R), np.zeros(M.shape, "f4")
        for ax, s in ((0, 1), (0, -1), (1, 1), (1, -1)):
            m = np.roll(M, s, ax)
            S += np.roll(R, s, ax) * m[..., None]; C += m
        k = ~M & (C > 0)
        R[k] = S[k] / C[k][:, None]
        M |= k
    return R


def coule(bruit, U, V, pas):
    """Convolution d'un bruit le long d'un champ de directions (px) : des poils couchés dans le bon sens."""
    n = bruit.shape[0]
    J, I = np.meshgrid(np.arange(n, dtype="f4"), np.arange(n, dtype="f4"))
    S = bruit.copy()
    for sg in (1, -1):
        x, y = J.copy(), I.copy()
        for _ in range(pas):
            i, j = np.clip(y, 0, n - 1).astype("i4"), np.clip(x, 0, n - 1).astype("i4")
            x += sg * U[i, j]; y += sg * V[i, j]
            S += bruit[np.clip(y, 0, n - 1).astype("i4"), np.clip(x, 0, n - 1).astype("i4")]
    return S / (2 * pas + 1)


def pixels(img, n):
    a = np.empty(len(img.pixels), "f4")
    img.pixels.foreach_get(a)
    a = a.reshape(img.size[1], img.size[0], 4)
    return a if a.shape[0] == n else a[np.ix_(np.arange(n) * a.shape[0] // n, np.arange(n) * a.shape[1] // n)]


def ecrit_png(a, f):
    import bpy
    i = bpy.data.images.new(Path(f).stem, a.shape[1], a.shape[0], alpha=True)
    i.colorspace_settings.name = "Non-Color"
    i.alpha_mode = "CHANNEL_PACKED"
    i.pixels.foreach_set(np.clip(a, 0, 1).astype("f4").ravel())
    i.filepath_raw, i.file_format = str(f), "PNG"
    i.save()
    return i


def ecrit_exr(a, f):
    """EXR RGBA 32 bits sans compression ; ligne 0 en haut."""
    import struct
    h, w, _ = a.shape
    att = lambda n, t, d: n.encode() + b"\0" + t.encode() + b"\0" + struct.pack("<i", len(d)) + d
    ch = b"".join(c + b"\0" + struct.pack("<iBBBBii", 2, 0, 0, 0, 0, 1, 1) for c in (b"A", b"B", b"G", b"R")) + b"\0"
    bx = struct.pack("<4i", 0, 0, w - 1, h - 1)
    t = struct.pack("<ii", 20000630, 2) + att("channels", "chlist", ch) + att("compression", "compression", b"\0") + att("dataWindow", "box2i", bx) + att("displayWindow", "box2i", bx) \
        + att("lineOrder", "lineOrder", b"\0") + att("pixelAspectRatio", "float", struct.pack("<f", 1)) + att("screenWindowCenter", "v2f", struct.pack("<2f", 0, 0)) + att("screenWindowWidth", "float", struct.pack("<f", 1)) + b"\0"
    taille = w * 16
    d0 = len(t) + 8 * h
    with open(f, "wb") as o:
        o.write(t + struct.pack(f"<{h}Q", *[d0 + y * (taille + 8) for y in range(h)]))
        for y in range(h):
            o.write(struct.pack("<ii", y, taille) + a[y][:, [3, 2, 1, 0]].T.astype("<f4").tobytes())


def srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)


def textures(ob, P, im, n=TAILLE):
    """Rend (couleur RGBA : robe baie en sRGB, A = part de pelage à reteindre ; normale RGBA : xy, rugosité, métal)."""
    rng = np.random.default_rng(3)
    me = ob.data
    nc = P["n_corps"]
    tri = np.array([p.vertices[:] for p in me.polygons if p.vertices[0] < nc and len(p.vertices) == 3])
    ls = np.array([p.loop_start for p in me.polygons if p.vertices[0] < nc and len(p.vertices) == 3])
    uvl = np.empty(len(me.loops) * 2); me.uv_layers[0].data.foreach_get("uv", uvl); uvl = uvl.reshape(-1, 2)
    uv = uvl[ls[:, None] + np.arange(3)]
    co, no = P["co"][tri], P["no"][tri]
    v = P["co"][:nc]
    # sens du poil (3D), ramené dans les UV
    s, sl, wl = P["s"][:nc], P["sl"][:nc], P["wl"][:nc]
    tr = np.stack([0 * s, 1 + 0 * s, -.45 * rampe(1.45, 1.0, v[:, 2])], 1)
    en = np.tile([0, .66, -.75], (nc, 1))
    axt = tete_mule((-.635, 1.40)) - tete_mule((-.50, 1.80))
    te = np.tile([0, *unit(axt)], (nc, 1))
    pa = np.tile([0, .12, -1.], (nc, 1))
    ore = np.stack([.2 * np.sign(v[:, 0]), 0 * s - .16, 0 * s + 1], 1)
    mel = lambda a, b, t: a * (1 - t[:, None]) + b * t[:, None]
    fd = mel(mel(mel(mel(tr, en, rampe(2.1, 3., s)), te, rampe(4.6, 5., s)), pa, rampe(.35, .9, wl)), ore, P["oreille"][:nc])
    fd = unit(fd - (fd * P["no"][:nc]).sum(1)[:, None] * P["no"][:nc])
    e1, e2 = co[:, 1] - co[:, 0], co[:, 2] - co[:, 0]
    u1, u2 = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
    det = u1[:, 0] * u2[:, 1] - u1[:, 1] * u2[:, 0]
    det = np.where(np.abs(det) < 1e-12, 1e-12, det)
    du = (e1 * u2[:, 1:] - e2 * u1[:, 1:]) / det[:, None]; dv = (e2 * u1[:, :1] - e1 * u2[:, :1]) / det[:, None]
    d3 = fd[tri]
    a, b, c = (du * du).sum(1), (du * dv).sum(1), (dv * dv).sum(1)
    q = np.maximum(a * c - b * b, 1e-12)
    pu, pv = np.einsum("ijk,ik->ij", d3, du), np.einsum("ijk,ik->ij", d3, dv)
    fu, fv = (c[:, None] * pu - b[:, None] * pv) / q[:, None], (a[:, None] * pv - b[:, None] * pu) / q[:, None]
    l = np.hypot(fu, fv) + 1e-9
    val = np.concatenate([co, no, (fu / l)[..., None], (fv / l)[..., None], P["oreille"][tri][..., None], np.repeat(np.sqrt(np.abs(det) / np.maximum(np.linalg.norm(np.cross(e1, e2), axis=1), 1e-12))[:, None], 3, 1)[..., None]], 2)
    R, M = raster(uv, tri, val, n)
    R = deborde(R, M)
    p, N, U, V, eo, ech = R[..., :3], R[..., 3:6], flou(R[..., 6], 5), flou(R[..., 7], 5), R[..., 8], R[..., 9]
    l = np.hypot(U, V) + 1e-6
    U, V = U / l, V / l
    br = rng.random((n, n)).astype("f4")
    fin = coule(br, U, V, 9); fin = np.clip((fin - fin.mean()) / fin.std() * .22 + .5, 0, 1)
    moy = coule(flou(rng.random((n, n)), 2), U, V, 24); moy = np.clip((moy - moy.mean()) / moy.std() * .22 + .5, 0, 1)
    gros = flou(rng.random((n, n)), 28); gros = np.clip((gros - gros.mean()) / gros.std() * .22 + .5, 0, 1)
    tache = flou(rng.random((n, n)), 9); tache = np.clip((tache - tache.mean()) / tache.std() * .22 + .5, 0, 1)
    # photo du cheval : seulement ses nuances fines et son ombre dans les creux ; ses taches blanches sont écartées
    ph = pixels(im["HorseMain4k00.png"], n)[..., :3]
    lum = ph @ np.array([.3, .59, .11], "f4")
    sat = (ph.max(2) - ph.min(2)) / (ph.max(2) + .02)
    blanc = np.clip(flou(((sat < .33) & (lum > .42)).astype("f4"), 6) * 2.2, 0, 1)
    det_ph = np.clip(lum / (flou(lum, 26) + .02), .72, 1.32)
    det_ph = 1 + (det_ph - 1) * (1 - blanc)
    ao = pixels(im["HorseMain4k00AO00.png"], n)[..., 0]
    x, y, z = np.abs(p[..., 0]), p[..., 1], p[..., 2]
    f3 = lambda c: np.array(c, "f4")
    # places dans la tête, en coordonnées du cheval
    c_, s_ = math.cos(-TETE_A), math.sin(-TETE_A)
    dy, dz = (y - TETE_C[0]) / TETE_K, (z - TETE_C[1]) / TETE_K
    hy, hz = dy * c_ - dz * s_ + TETE_S[0], dy * s_ + dz * c_ + TETE_S[1]
    tete = rampe(-.93, -1.03, y - .35 * (z - 1.7)) * (1 - rampe(.05, .3, eo))
    lt = (hy + .42) * -.336 / 1. + (hz - 1.90) * -.942                                # 0 à la nuque, 0,6 au bout du nez
    # robe baie brune
    C = np.zeros((n, n, 3), "f4") + f3((.150, .072, .034))
    C *= (.80 + .40 * gros)[..., None]
    C = C * (1 - .30 * rampe(1.30, 1.50, z) * (1 - tete))[..., None]                     # dessus plus sombre
    clair = f3((.40, .26, .155))
    ventre = rampe(.05, -.65, N[..., 2]) * rampe(1.12, .95, z) * rampe(.78, .84, z) * rampe(-.62, -.42, y)
    flanc = np.exp(-(((y - .36) / .13) ** 2 + ((z - 1.02) / .13) ** 2)) * .8
    aisselle = np.exp(-(((y + .36) / .10) ** 2 + ((z - .90) / .08) ** 2)) * .6
    interne = rampe(.2, .8, -np.sign(p[..., 0]) * N[..., 0]) * rampe(.55, .80, z) * rampe(1.05, .9, z) * .75
    fesse = rampe(.3, .9, N[..., 1]) * rampe(.85, 1.0, z) * rampe(1.25, 1.1, z) * rampe(.55, .7, y) * .35
    m = np.clip(np.maximum.reduce([ventre * .9, flanc, aisselle, interne, fesse]) * (.75 + .5 * tache), 0, 1)
    C = C + (clair - C) * m[..., None]
    # tête : bout du nez clair, tour des yeux clair, chanfrein sombre, lèvres et naseaux de peau grise
    nez = rampe(.40, .49, lt + .03 * (gros - .5)) * tete
    C = C + (f3((.36, .265, .185)) - C) * (nez * .92)[..., None]
    od = np.sqrt((hy - OEIL_C[1]) ** 2 + ((hz - OEIL_C[2]) * 1.15) ** 2)
    oeil = np.exp(-((od - .045) / .017) ** 2) * tete * rampe(.045, .065, x)
    C = C + (f3((.34, .24, .16)) - C) * (oeil * .85)[..., None]
    peau_ = np.maximum(rampe(.030, .014, od) * tete * rampe(.05, .06, x), 0)
    nas = np.sqrt((hy + .652) ** 2 + (hz - 1.421) ** 2 + ((x / .9 - .055) * .6) ** 2)
    peau_ = np.maximum(peau_, rampe(.024, .010, nas) * tete)
    bouche = np.abs(hz - np.interp(hy, [-.60, -.585, -.55, -.52], [1.365, 1.385, 1.435, 1.47])) * rampe(-.50, -.52, hy) + (1 - rampe(-.50, -.52, hy)) * .1
    peau_ = np.maximum(peau_, rampe(.016, .004, bouche) * tete * .9 * rampe(.42, .47, lt))
    peau_ = np.maximum(peau_, rampe(.545, .60, lt) * tete * .55)
    C = C + (f3((.038, .032, .031)) - C) * peau_[..., None]
    # oreilles : intérieur clair, bord et pointe sombres
    base_y, base_z = tete_mule((-.425, 1.872))
    ho = (z - base_z) / .325
    dedans = rampe(-.15, .35, -N[..., 1] + .25 * np.sign(p[..., 0]) * N[..., 0]) * rampe(.3, .8, eo)
    dedans = dedans * rampe(1.0, .8, ho)
    C = C + (f3((.50, .37, .27)) - C) * (dedans * .92)[..., None]
    C = C * (1 - .8 * rampe(.70, .97, ho) * rampe(.2, .5, eo))[..., None]
    # raie de mulet, croix de l'épaule, membres sombres, zébrures légères
    raie = rampe(.024, .010, x + .006 * (moy - .5)) * rampe(1.36, 1.42, z) * rampe(-.55, -.45, y) * .75
    croix = rampe(.030, .012, np.abs(y + .36 + .12 * (1.45 - z)) + .01 * (moy - .5)) * rampe(1.16, 1.34, z) * rampe(-.1, -.2, y) * .45
    bas = np.where(y < .02, rampe(.62, .42, z + .06 * (tache - .5)), rampe(.72, .48, z + .06 * (tache - .5))) * .88
    zeb = rampe(.45, 1., np.sin(z * 95 + 2.2 * np.sin(y * 21) + 7 * (gros - .5) + 2 * (tache - .5))) * rampe(.44, .54, z) * rampe(.86, .72, z) * .16
    C = C * (1 - np.clip(np.maximum.reduce([raie, croix, bas, zeb]), 0, 1) * .80)[..., None] + f3((.016, .012, .010)) * bas[..., None]
    # poils : nuance de chaque mèche, photo, creux
    poil = (.60 + .80 * fin) * (.76 + .48 * moy) * det_ph ** .8
    C = C * poil[..., None] * (.58 + .42 * np.clip(ao * 1.15, 0, 1))[..., None]
    # sueur et poil couché sous le harnais
    sangles = np.maximum.reduce([np.exp(-((y + .15) / .055) ** 2) * rampe(.82, .9, z), np.exp(-(((y + .665) * -.80 + (z - 1.27) * .42 + .02) / .055) ** 2) * rampe(.95, 1.05, z) * rampe(-.35, -.5, y),
                                 np.exp(-((z - 1.09) / .045) ** 2) * rampe(.30, .42, y) * .9, np.exp(-((z - 1.06) / .04) ** 2) * rampe(.17, .21, x) * .5 * rampe(-.6, -.45, y)])
    sueur = np.clip(sangles * (.55 + .9 * tache), 0, 1) * (wl.max() > 0)
    C *= (1 - .42 * sueur)[..., None]
    # poussière du bas des membres, sabots : corne en stries, cernes de pousse, usure
    pous = rampe(.30, .06, z) * (.25 + .5 * tache)
    C = C + (f3((.20, .165, .125)) - C) * (pous * .28)[..., None]
    zc = np.where(y < .02, np.interp(y, [-.63, -.51], [.094, .066]), np.interp(y, [.59, .72], [.094, .064]))      # couronne
    sab = rampe(.006, -.006, z - zc - .010 * (moy - .5))
    an = np.arctan2(p[..., 0] - np.sign(p[..., 0]) * np.where(y < .02, X_AV, X_AR), np.where(y < .02, y + .56, y - .655))
    strie = .5 + .5 * np.sin(an * 46 + 16 * gros + 5 * tache); cerne = .5 + .5 * np.sin((zc - z) * 420 + 1.5 * np.sin(an * 3) + 7 * gros)
    corne = f3((.085, .070, .055)) * (.80 + .12 * strie + .16 * cerne + .7 * (tache - .5))[..., None]
    corne = corne + (f3((.17, .145, .12)) - corne) * (np.clip(rampe(.030, .0, z) * .75 + rampe(.62, .85, tache) * .45, 0, 1))[..., None]
    corne = np.where((z < .0015)[..., None], f3((.035, .03, .026)), corne)
    C = C * (1 - sab[..., None]) + corne * sab[..., None]
    robe = (1 - sab) * (1 - peau_) * (1 - .75 * nez) * (1 - .8 * dedans) * (1 - .45 * pous)
    # rugosité et relief
    rug = .60 + .16 * (1 - fin) + .06 * (tache - .5) - .12 * sueur
    rug = rug * (1 - peau_) + (.38 + .1 * tache) * peau_
    rug = rug * (1 - sab) + (.50 + .2 * tache) * sab
    haut = (fin * .00022 + moy * .00045) * (1 - peau_ * .8) * (1 - sab) + sab * (cerne * .0003 + strie * .00006 + rampe(.003, -.004, z - zc) * -.001) + peau_ * tache * .0006
    te_m = 1 / np.maximum(ech * n, 1e-6)                                                # taille d'un pixel (m), environ
    te_m = np.clip(flou(np.where(M, te_m, .0012), 3), 4e-4, 4e-3)
    gx = (np.roll(haut, -1, 1) - np.roll(haut, 1, 1)) / (2 * te_m); gy = (np.roll(haut, -1, 0) - np.roll(haut, 1, 0)) / (2 * te_m)
    np_ = pixels(im["HorseMain4k00Norm00.p"], n)[..., :3] * 2 - 1
    lp = np.clip(1 - blanc * .5, 0, 1) * .55
    nx, ny = np_[..., 0] * lp * (1 - sab * .5) - gx, np_[..., 1] * lp * (1 - sab * .5) - gy
    met = np.zeros((n, n), "f4")
    # bandes du harnais, des crins, de l'oeil
    J, I = np.meshgrid((np.arange(n) + .5) / n, (np.arange(n) + .5) / n)
    marge = 6 / n
    for nom, (u0, u1, v0, v1) in CASES.items():
        k = (J > u0 - marge) & (J < u1 + marge) & (I > v0 - marge) & (I < v1 + marge)
        a_, b_ = np.clip((J[k] - u0) / (u1 - u0), 0, 1), np.clip((I[k] - v0) / (v1 - v0), 0, 1)
        g1, g2, g3 = br[k], tache[k], gros[k]
        h, rb, mt = 0 * a_, 0., 0.
        if nom == "cuir":
            bord = rampe(.10, .02, b_) + rampe(.90, .98, b_)
            pts = ((np.abs(b_ - .13) < .022) | (np.abs(b_ - .87) < .022)) & ((J[k] * n) % 6 < 4)
            cc = f3((.021, .016, .013)) * (.8 + .4 * g2 + .25 * g1)[:, None] + f3((.055, .034, .022)) * (bord * .5 + .18 * rampe(.62, .8, g2))[:, None]
            cc = np.where(pts[:, None], f3((.070, .052, .034)), cc)
            r_ = .42 + .22 * g2 + .12 * bord; h = .0004 * pts + .00025 * g1
        elif nom in ("laiton", "acier"):
            cc = f3((.62, .40, .13) if nom == "laiton" else (.50, .50, .49)) * (.65 + .5 * g2)[:, None]
            r_ = .26 + .25 * g2; mt = 1.
        elif nom == "feutre":
            tr_ = .5 + .5 * np.sin(J[k] * n * .9) * np.sin(I[k] * n * .9)
            cc = f3((.050, .040, .034)) * (.55 + .5 * tr_ + .5 * g2)[:, None]
            r_ = .88 + 0 * a_; h = .0005 * tr_
        elif nom in ("criniere", "queue"):
            va = rng.random(4096)[(a_ * 4095).astype(int) // 8]
            cc = f3((.017, .011, .008)) * (.55 + .9 * va)[:, None] + f3((.075, .038, .018)) * (rampe(.35, 1., b_) * (.15 + .55 * va ** 2))[:, None]
            r_ = .46 + .14 * va; rb = .5
        elif nom == "oeil":
            dx_, dy_ = (a_ - .5) * 2, (b_ - .5) * 2
            r0 = np.hypot(dx_, dy_)
            pup = rampe(1.12, .88, np.hypot(dx_ / .40, dy_ / .20))
            fib = .75 + .5 * rng.random(720)[((np.arctan2(dy_, dx_) + math.pi) * 114).astype(int) % 720]
            cc = f3((.060, .028, .012)) * (fib * rampe(.78, .35, r0) * .9 + .25)[:, None]
            cc = cc * (1 - pup[:, None]) + f3((.004, .005, .008)) * pup[:, None]
            cc = cc + (f3((.23, .19, .17)) - cc) * (rampe(.80, .92, r0) * .6)[:, None]
            r_ = .04 + 0 * a_
        else:
            cc = f3({"rouge": (.42, .018, .022), "jaune": (.66, .36, .025), "blanc": (.70, .67, .60), "vert": (.035, .095, .022)}[nom]) * (.75 + .5 * a_)[:, None]
            r_ = .75 + 0 * a_
        C[k], rug[k], robe[k], met[k] = cc, r_, rb, mt
        hh = np.zeros((n, n), "f4"); hh[k] = h
        nx[k] = -((np.roll(hh, -1, 1) - np.roll(hh, 1, 1)) / .0024)[k]; ny[k] = -((np.roll(hh, -1, 0) - np.roll(hh, 1, 0)) / .0024)[k]
    z_ = np.sqrt(1 + nx ** 2 + ny ** 2)
    coul = np.concatenate([srgb(C), robe[..., None]], 2)
    return coul, np.stack([nx / z_ * .5 + .5, ny / z_ * .5 + .5, np.clip(rug, .03, 1), met], 2)


# ------------------------------------------------------------------ écriture des FBX (mêmes options que blender/export_unreal.py, qui lance son export à l'import et ne peut pas servir ici)
def ecrit_fbx(o, chemin):
    import bpy
    import bmesh
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3], quad_method="SHORT_EDGE", ngon_method="BEAUTY")
    bm.to_mesh(o.data); bm.free()
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.fbx(filepath=str(chemin), use_selection=True, use_visible=False, use_active_collection=False, global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                             object_types={"MESH"}, use_mesh_modifiers=True, mesh_smooth_type="OFF", use_mesh_edges=False, use_triangles=False, use_tspace=False, colors_type="LINEAR",
                             prioritize_active_color=False, add_leaf_bones=False, bake_anim=False, axis_forward="-Y", axis_up="Z", path_mode="STRIP", embed_textures=False, use_custom_props=False,
                             bake_space_transform=False)
    return len(o.data.polygons)


# ------------------------------------------------------------------ calèches sans l'ancien harnais
def caleches(out):
    """Les calèches de vehicles.py sans leurs sangles en tiges : faces de cuir et de métal devant la caisse (y < -1,72 ; la roue avant s'arrête à -1,71)."""
    import bpy
    sys.path[:0] = [str(ROOT / "blender"), str(ROOT)]
    import meshbuf
    import vehicles
    noms = []
    for k, f in vehicles.KINDS.items():
        if not k.startswith("caleche_"):
            continue
        b = f()
        for m in ("rubber", "glossc", "alloy", "iron", "clothc"):
            if m not in bpy.data.materials:
                bpy.data.materials.new(m)
        o = b.build(k, bpy.context.scene.collection)
        me = o.data
        import bmesh
        bm = bmesh.new(); bm.from_mesh(me)
        vieux = [i for i, m in enumerate(me.materials) if m.name in ("rubber", "alloy", "iron")]
        jeter = [q for q in bm.faces if q.material_index in vieux and max(v.co.y for v in q.verts) < -1.72]
        n0 = len(bm.faces)
        bmesh.ops.delete(bm, geom=jeter, context="FACES")
        bm.to_mesh(me); bm.free()
        ecrit_fbx(o, out / f"{k}.fbx")
        noms.append({"nom": k, "faces": n0, "retirees": len(jeter)})
        bpy.data.objects.remove(o)
    return noms


# ------------------------------------------------------------------ contrôle du glissement
def glissement(P, tab, sous=4):
    """Glissement des sabots au sol pendant l'appui (mm) : le corps avance de FOULEE par cycle ; on suit la semelle de chaque sabot, y compris entre deux lignes de la table."""
    co = P["co"][:P["n_corps"]]
    res = {}
    sem = co[:, 2] < .003
    for nom, cote, J, xj, phi in PATTES:
        m = sem & ((co[:, 0] > 0) == (cote > 0)) & ((co[:, 1] < .02) == (nom[0] == "D"))
        c, s, sl, wl = (v[m] for v in (co, P["s"][:len(co)], P["sl"][:len(co)], P["wl"][:len(co)]))
        pince = np.argmin(c[:, 1])
        tr, haut = [], []
        n = N_PAS * sous
        for i in range(n):
            u = (i / n - phi) % 1.
            r = peau(c, s, sl, wl, tab, i / sous)
            r[:, 1] -= FOULEE * u                                            # repère du sol, depuis le poser
            if u < APPUI - 1.5 / N_PAS:
                tr.append((u, r)); haut.append(r[:, 2].min())
        tr.sort(key=lambda t: t[0])
        plat = [r for u, r in tr if u < .78 * APPUI]
        D = np.array(plat)
        res[nom] = {"semelle_mm": round(float(np.linalg.norm(D[:, :, :2] - D[:1, :, :2], axis=2).max() * 1000), 2),
                    "pince_appui_entier_mm": round(float(max(np.linalg.norm(r[pince, :2] - tr[0][1][pince, :2]) for _, r in tr) * 1000), 2),
                    "sol_min_mm": round(float(min(haut) * 1000), 2), "sol_max_mm": round(float(max(haut) * 1000), 2)}
    return res


def table_unreal(tab):
    """Table d'os dans le repère d'Unreal (cm, Y inversé) ; la première ligne est répétée à la fin (boucle)."""
    R = tab.copy()
    q, d = tab[:, 0::2].astype(float), tab[:, 1::2].astype(float)
    t = 2 * qmul(d, q * [-1, -1, -1, 1])[..., :3]
    q2 = q * [-1, 1, -1, 1]
    t2 = t * [100, -100, 100]
    R[:, 0::2], R[:, 1::2] = q2, .5 * qmul(np.concatenate([t2, 0 * t2[..., :1]], -1), q2)
    return np.vstack([R, R[:1]])


def main():
    import bpy
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = Path(a[a.index("--out") + 1] if "--out" in a else ROOT / "out" / "vieux_carre" / "mule").resolve()
    if not CHEVAL.exists():
        print("modèle du cheval absent (assets/) : l'ancienne mule calculée reste en place")
        return
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    o, P, im = assemble()
    me = o.data
    pas, arret = table_os(clip(N_PAS, True)), table_os(clip(N_ARRET, False))
    g = glissement(P, pas)
    print("glissement :", json.dumps(g))
    if "--sans-textures" not in a:
        c, n = textures(o, P, im)
        ecrit_png(c, out / "T_mule_couleur.png"); ecrit_png(n, out / "T_mule_normale.png")
    ecrit_exr(np.vstack([table_unreal(pas), table_unreal(arret)]), out / "T_mule_os.exr")
    # places d'os dans les UV (Unreal lit V = 1 - v)
    ls = np.empty(len(me.loops), "i4"); me.loops.foreach_get("vertex_index", ls)
    for k, (x, y) in enumerate((("s", "sl"), ("wl", "racine"), ("oreille", "paupiere"))):
        me.uv_layers.new(name=f"os{k}").data.foreach_set("uv", np.stack([P[x][ls], 1 - P[y][ls]], 1).ravel().astype("f4"))
    me.uv_layers.active_index = 0
    me.materials.append(bpy.data.materials.new("mule_vraie"))

    tris = ecrit_fbx(o, out / "mule.fbx")
    cal = caleches(out)
    vd = np.array([math.sin(TETE_A) * -.866 + math.cos(TETE_A) * -.5, math.sin(TETE_A) * -.5 + math.cos(TETE_A) * .866])        # sens d'ouverture de la paupière
    by, bz = tete_mule((-.425, 1.872))
    co = P["co"]
    info = {"triangles": tris, "triangles_corps": int(sum(1 for p in me.polygons if p.vertices[0] < P["n_corps"])), "sommets_corps": int(P["n_corps"]),
            "boite_m": [co.min(0).round(3).tolist(), co.max(0).round(3).tolist()], "nez_m": float(co[:P["n_corps"], 1].min().round(3)),
            "garrot_m": 1.50, "lignes": [N_PAS + 1, N_ARRET + 1], "colonnes": 2 * len(OS), "ips_arret": IPS_ARRET, "foulee_m": FOULEE, "appui": APPUI, "glissement": g, "caleches": cal,
            "oreille_base_cm": [round(.083 * .92 * 100, 3), round(-by * 100, 3), round(bz * 100, 3)], "paupiere_cm": [round(-vd[0] * 1.65 * TETE_K, 4), round(vd[1] * 1.65 * TETE_K, 4)]}
    (out / "mule.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    print("mule écrite :", out, {k: v for k, v in info.items() if k not in ("glissement",)})


if __name__ == "__main__":
    main()
