"""L'alligator d'Amérique (3,2 m), repris de la sculpture du bayou (tools/bayou_anatomie.alligator, lu sans le modifier) : mêmes volumes et
mêmes couleurs, avec en plus une mâchoire séparée qui s'ouvre, des dents, des paupières, un squelette et les mouvements.

Repère : x vers le museau, pattes au sol en z = 0 (le bayou modélise la ligne d'eau en z = 0 : on remonte de Z0).
Clips dans l'eau : origine à la surface (la bête s'enfonce sous z = 0).
"""
import math

import bpy
import numpy as np

import commun as C
import maillage as M
from oiseau import C_alea, C_bruit, K_IRIS, K_PAUP, axe_angle

Z0 = .321
TAU, S = 2 * math.pi, math.sin
clef, pics, saccade, lisse = C.clef, C.pics, C.saccade, C.lisse

# silhouette du bayou : (x, z, demi-largeur, demi-hauteur)
X = [(-1.98, -.10, .006, .012), (-1.6, -.10, .016, .055), (-1.2, -.10, .040, .085), (-.85, -.10, .085, .105), (-.55, -.10, .135, .120), (-.25, -.10, .195, .135), (.05, -.10, .215, .140),
     (.30, -.095, .185, .125), (.48, -.075, .125, .095), (.62, -.060, .118, .078)]
# la tête d'un alligator d'Amérique : courte, haute à l'arrière, museau large au bout arrondi en U (pas la tête fine d'un crocodile ou d'un gavial)
TETE = [(.56, -.045, .150, .080), (.68, -.030, .170, .072), (.78, -.034, .146, .062), (.88, -.038, .134, .055), (.96, -.040, .134, .052), (1.01, -.042, .122, .046), (1.04, -.044, .098, .038)]
MACH = [(.54, -.090, .144, .054), (.70, -.092, .154, .050), (.84, -.089, .130, .044), (.96, -.087, .128, .038), (1.015, -.085, .110, .032)]
# le bord des lèvres : (x, demi-largeur, hauteur) ; l'étranglement derrière la narine est celui où loge la grande dent du bas
BOUCHE = [(.56, .168, -.064), (.60, .166, -.064), (.68, .178, -.060), (.75, .154, -.064), (.84, .136, -.060), (.91, .140, -.063), (.98, .138, -.060), (1.035, .116, -.060), (1.067, .078, -.060), (1.082, .030, -.060)]
QUEUE_X = [-.52, -.70, -.87, -1.04, -1.21, -1.37, -1.53, -1.69, -1.84]
OEIL_P, OEIL_R = np.array((.742, .083, .034)), .0178


def zm(x):
    """Hauteur du plan de la bouche (repère du bayou)."""
    return np.interp(x, [q[0] for q in BOUCHE], [q[2] for q in BOUCHE])


def larg(x):
    return np.interp(x, [q[0] for q in X], [q[2] for q in X])


# ------------------------------------------------------------------ bruit cellulaire vectorisé
_G = np.random.default_rng(41).random((64, 64, 64, 3)).astype(np.float32)


def voronoi(P, f, bloc=120000):
    """-> (distance au bord des écailles, tirage par écaille)."""
    d = np.empty(len(P))
    h = np.empty(len(P))
    for a in range(0, len(P), bloc):
        q = (P[a:a + bloc] * f + 50.).astype(np.float32)
        i = np.floor(q).astype(np.int32)
        f1, f2 = np.full(len(q), 9., np.float32), np.full(len(q), 9., np.float32)
        tir = np.zeros(len(q), np.float32)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    j = i + np.array((dx, dy, dz), np.int32)
                    pt = j + _G[j[:, 0] % 64, j[:, 1] % 64, j[:, 2] % 64]
                    v = q - pt
                    r = np.einsum("ij,ij->i", v, v)
                    m = r < f1
                    f2 = np.where(m, f1, np.minimum(f2, r))
                    tir = np.where(m, _G[j[:, 1] % 64, j[:, 2] % 64, j[:, 0] % 64, 0], tir)
                    f1 = np.where(m, r, f1)
        d[a:a + bloc] = np.sqrt(f2) - np.sqrt(f1)
        h[a:a + bloc] = tir
    return d, h


def bruit(P, f, g=0):
    return C_bruit(P, f, g) * .75


rampe = lambda x, a, b: lisse(a, b, x)


def entre(a, b):
    """La rotation qui amene la direction a sur la direction b."""
    a, b = C.unite(np.array(a, float)), C.unite(np.array(b, float))
    n = np.cross(a, b)
    s = float(np.linalg.norm(n))
    if s < 1e-6:
        return np.eye(3)
    return axe_angle(n / s, math.degrees(math.atan2(s, float(a @ b))))


# directions des trois segments d'une patte (cote gauche), dans le repere du tronc
NAGE_ = dict(av=((-.72, .66, -.20), (-.98, .08, -.16), (-1, .02, -.06)), ar=((-.72, .66, -.18), (-.98, .06, -.12), (-1, .06, -.03)))
LACHE = dict(av=((-.15, 1, -.10), (.45, .85, -.28), (.90, .40, -.12)), ar=((-.45, .90, -.10), (-.20, .95, -.28), (-.70, .70, -.10)))


def decime(V, F, cible):
    me = bpy.data.meshes.new("d")
    F = [tuple(int(i) for i in f) for f in F]
    me.from_pydata(V.tolist(), [], F)
    o = bpy.data.objects.new("d", me)
    bpy.context.scene.collection.objects.link(o)
    n = sum(len(p) - 2 for p in F)
    md = o.modifiers.new("d", "DECIMATE")
    md.ratio = min(1., cible / n)
    r = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    V2 = np.empty(len(r.vertices) * 3)
    r.vertices.foreach_get("co", V2)
    F2 = [tuple(p.vertices) for p in r.polygons]
    bpy.data.objects.remove(o)
    return V2.reshape(-1, 3), F2


def aretes(F):
    E = set()
    for f in F:
        for i in range(len(f)):
            a, b = f[i], f[(i + 1) % len(f)]
            E.add((a, b) if a < b else (b, a))
    return np.array(sorted(E))


class Alligator:
    famille = "alligator"
    texture = 2048
    taille = 1.9
    lods = (.38, .12)
    expo = 2.0                                           # planches : la bête est très sombre

    def __init__(self):
        o = [("racine", None, (0, 0, 0)), ("bassin", "racine", (-.36, 0, .22)), ("lombes", "bassin", (-.12, 0, .228)), ("torse", "lombes", (.14, 0, .23)),
             ("cou", "torse", (.40, 0, .236)), ("tete", "cou", (.56, 0, .262)), ("machoire", "tete", (.585, 0, .255))]
        for c, s in (("L", 1), ("R", -1)):
            o += [(f"oeil_{c}", "tete", (OEIL_P[0], s * OEIL_P[1], OEIL_P[2] + Z0))]
        par = "bassin"
        for i, x in enumerate(QUEUE_X):
            o.append((f"queue{i + 1}", par, (x, 0, .221)))
            par = f"queue{i + 1}"
        self.patte = {}
        for c, s in (("L", 1), ("R", -1)):
            av = [np.array(p) for p in ((.33, s * .15, .21), (.27, s * .295, .168), (.375, s * .335, .058), (.445, s * .345, .022))]
            ar = [np.array(p) for p in ((-.36, s * .14, .21), (-.285, s * .315, .168), (-.335, s * .33, .058), (-.25, s * .345, .022))]
            self.patte["av" + c], self.patte["ar" + c] = av, ar
            o += [(f"bras_{c}", "torse", av[0]), (f"avant_{c}", f"bras_{c}", av[1]), (f"main_{c}", f"avant_{c}", av[2]),
                  (f"cuisse_{c}", "bassin", ar[0]), (f"jambe_{c}", f"cuisse_{c}", ar[1]), (f"pied_{c}", f"jambe_{c}", ar[2])]
        self.sq = C.Squelette(o)

    # ------------------------------------------------------------- maillage
    def _yc(self, x):
        return 0 * x

    def maillage(self):
        sq = self.sq
        ma = M.Maillage(sq)
        rng = C.rng("alligator")
        pas = .0085
        S_ = M.Sculpture((-2.02, -.52, -.36), (1.22, .52, .14), pas)
        S_.tube([(x, 0, z, w, h) for x, z, w, h in X], .05, "corps", n=40)
        S_.tube([(x, 0, z, w, h) for x, z, w, h in TETE], .045, "tete", n=26)
        S_.oeuf((.655, 0, .018), (.085, .080, .022), .03, "tete")
        S_.oeuf((.735, .066, .030), (.046, .026, .030), .022, "arcade", True)
        S_.oeuf((.985, .0, -.040), (.102, .124, .046), .022, "tete")                         # le bout du museau, rond
        S_.oeuf((1.042, .028, -.002), (.034, .028, .028), .014, "narine", True)              # la bosse des narines
        S_.oeuf((1.050, .030, .023), (.011, .008, .012), .005, "x", True, creuse=True)
        S_.oeuf((OEIL_P[0], OEIL_P[1] + .007, OEIL_P[2]), (OEIL_R * 1.02,) * 3, .006, "x", True, creuse=True)
        # la mâchoire est sculptée à part : on retire tout ce qui est sous le plan de la bouche
        S_.tube([(x, 0, float(zm(x)) - .13, .24, .13) for x in (.585, .68, .80, .92, 1.04, 1.18)], .004, "x", creuse=True, n=30)
        S_.tube([(x, 0, float(zm(x)) - .002, w, .024) for x, w in ((.63, .085), (.76, .086), (.90, .078), (1.00, .060))], .012, "x", creuse=True, n=20)  # la voûte du palais
        self.doigts = []
        for av in (1, -1):
            for s in (1, -1):
                p = self.patte[("av" if av > 0 else "ar") + ("L" if s > 0 else "R")]
                q = [v - np.array((0, 0, Z0)) for v in p]
                nom = f"jambe{'av' if av > 0 else 'ar'}{'L' if s > 0 else 'R'}"
                S_.tube([(*q[0], .080, .094), (*q[1], .062, .070), (*q[2], .041, .045), (*q[3], .047, .024)], .045, nom, haut=(1, 0, 0))
                for j in range(5 if av > 0 else 4):
                    t = (j - 2) / 2 if av > 0 else (j - 1.5) / 2
                    a = q[3] + np.array((-.02, s * .022 * t, -.001))
                    b = q[3] + np.array((.082 - .03 * t * t, s * (.012 + .062 * t), -.012))
                    S_.tube([(*a, .017, .016), (*b, .0095, .0095)], .013, nom)
                    self.doigts.append((b + np.array((0, 0, Z0)), C.unite(b - a), ("main_" if av > 0 else "pied_") + ("L" if s > 0 else "R")))
        for x in np.arange(-1.93, -.42, .052):                 # crêtes doubles puis simple de la queue
            for sy in ((0,) if x < -1.25 else (1, -1)):
                r = float(np.interp(x, [q[0] for q in X], [q[3] for q in X]))
                w = float(larg(x))
                hh = .042 if x < -.8 else .027
                S_.oeuf((x, sy * w * .42, -.10 + r * (1. if sy == 0 else .93) + hh * .25), (.030, .0085, hh * .8), .008, "crete", axe=(1, 0, .35))
        P = S_.maillage(2, 0)
        V, F = decime(P.V, P.F, 30000)
        noms = np.array(P.noms, dtype=object)
        from mathutils import kdtree
        kd = kdtree.KDTree(len(P.V))
        for i, v in enumerate(P.V):
            kd.insert(v, i)
        kd.balance()
        et = noms[P.q][np.array([kd.find(v)[1] for v in V])]
        V = V + np.array((0, 0, Z0))
        E = aretes(F)
        os_ = lambda n: sq.tete[sq.i[n]]
        chaine = ["bassin", "lombes", "torse", "cou", "tete"]
        tronc = {chaine[i]: (os_(chaine[i]), os_(chaine[i + 1]), .09) for i in range(4)}
        tronc["tete"] = (os_("tete"), os_("tete") + [.6, 0, 0], .09)
        q = [(f"queue{i + 1}", os_(f"queue{i + 1}"), os_(f"queue{i + 2}") if i < 8 else np.array((-2.0, 0, .22))) for i in range(9)]
        for n, a, b in q:
            tronc[n] = (a, b, .07 if n < "queue4" else .045)
        tronc["bassin"] = (os_("queue1"), os_("lombes"), .10)
        regles = {"corps": tronc, "crete": tronc, "tete": {"tete": (os_("tete"), (1.2, 0, .26), .1), "cou": (os_("cou"), os_("tete"), .05)}, "arcade": {"tete": (os_("tete"), (1.2, 0, .29), .1)},
                  "narine": {"tete": (os_("tete"), (1.2, 0, .29), .1)}}
        for k, p in self.patte.items():
            c = k[2]
            av = k[:2] == "av"
            nb = ("bras_", "avant_", "main_") if av else ("cuisse_", "jambe_", "pied_")
            tr = "torse" if av else "bassin"
            regles["jambe" + k] = {tr: ((p[0] * [1, .3, 1]), p[0] * [1, .7, 1], .05), nb[0] + c: (p[0], p[1], .05), nb[1] + c: (p[1], p[2], .04), nb[2] + c: (p[2], p[3] + [.08, 0, 0], .045)}
        W = M.poids_peau(sq, V, E, et, regles, lisse=10, dur=4.)
        ma.ajoute("corps", V, F, W)

        # ---- mâchoire
        J = M.Sculpture((.50, -.21, -.17), (1.16, .21, -.02), .0048)
        J.tube([(x, 0, z, w, h) for x, z, w, h in MACH], .02, "machoire", n=24)
        J.tube([(x, 0, z, w * .97, h) for x, z, w, h in TETE], .03, "machoire", n=24)
        J.oeuf((.975, 0, -.084), (.100, .112, .034), .022, "machoire")                        # le menton, rond lui aussi
        J.tube([(x, 0, float(zm(x)) + .122, .24, .12) for x in (.54, .68, .84, .98, 1.08, 1.18)], .004, "x", creuse=True, n=30)
        J.tube([(x, 0, float(zm(x)) + .006, w, .028) for x, w in ((.62, .095), (.76, .100), (.90, .088), (1.00, .066))], .012, "x", creuse=True, n=20)  # le plancher creusé
        Q = J.maillage(2, 0)
        Vj, Fj = decime(Q.V, Q.F, 6800)
        Vj = Vj + np.array((0, 0, Z0))
        Wj = np.zeros((len(Vj), len(sq)), np.float32)
        t = lisse(.555, .66, Vj[:, 0])
        Wj[:, sq.i["machoire"]] = t
        Wj[:, sq.i["cou"]] = (1 - t) * .6
        Wj[:, sq.i["tete"]] = (1 - t) * .4
        ma.ajoute("machoire", Vj, Fj, Wj)

        # ---- langue (plate, soudée au plancher), bourrelets des gencives, voile qui ferme la gorge
        lg = [np.array((x, 0, float(zm(x)) - .022 + Z0)) for x in (.615, .70, .80, .90, .99)]
        Vl, Fl, _ = M.tube(lg, [.062, .074, .068, .050, .012], [.013, .016, .014, .011, .004], 14, n=16)
        ma.ajoute("langue", Vl, Fl, "machoire")
        Gc = M.courbe(np.array(BOUCHE), 30)[1:, :]
        for haut_, os_n, k_y, dz in ((True, "tete", .83, .009), (False, "machoire", .80, -.008)):
            cote = [np.array((min(x, 1.048), y * k_y, z + dz + Z0)) for x, y, z in Gc if x < 1.075]
            tour = cote + [np.array((1.052, 0, Gc[-1][2] + dz + Z0))] + [c * [1, -1, 1] for c in cote[::-1]]
            Vb, Fb, _ = M.tube(tour, [.0072] * len(tour), [.0058] * len(tour), 8, n=64)
            ma.ajoute("gencive", Vb, Fb, os_n)
        voile = [np.array((.632 + .02 * t * t, .118 * t, float(zm(.62)) - .012 + .030 * t * t + Z0)) for t in np.linspace(-1, 1, 9)]
        Vv, Fv, _ = M.tube(voile, [.017] * 9, [.022] * 9, 10, n=20)
        ma.ajoute("gorge", Vv, Fv, "machoire")

        # ---- dents : celles du haut débordent sur la mâchoire, celles du bas remontent à l'intérieur
        Cc = M.courbe(np.array([(x, y, z) for x, y, z in BOUCHE]), 34)[2:, :]
        for s in (1, -1):
            for k, q_ in enumerate(Cc):
                base = q_ * [1, s, 1] + [0, -s * .006, Z0]
                gros = k in (3, 9, 10, 21, 22)
                l = (.007 + .021 * rng.random() ** 2) * (1.7 if gros else 1)
                haut_ = k % 2 == 0
                sens = -1 if haut_ else 1
                # gueule fermée, un alligator ne montre que les dents du haut : celles du bas se logent à l'intérieur (le crocodile les montre toutes)
                b = base + [0, (s * .003) if haut_ else (-s * .022), -sens * .0015]
                if not haut_:
                    l *= 1.45
                e = 1.35 if gros else .72 + .42 * rng.random()
                b = b + [.0045 * (rng.random() - .5), 0, 0]
                pts = [b, b + [0, s * .0025, sens * l * .6], b + [.0015, s * .001, sens * l]]
                Vd, Fd, _ = M.tube(pts, [.0064 * e, .0044 * e, .0006], None, 7, n=5, bouts=(False, False))
                ma.ajoute("dent", Vd, Fd, "tete" if haut_ else "machoire")
        for bout, e, os_n in self.doigts:                       # griffes
            Vg, Fg, _ = M.tube([bout - e * .006, bout + e * .012 + [0, 0, -.001], bout + e * .024 + [0, 0, -.009]], [.0058, .0040, .0005], None, 6, n=6)
            ma.ajoute("griffe", Vg, Fg, os_n)
        for s, c in ((1, "L"), (-1, "R")):
            oe = OEIL_P * [1, s, 1] + [0, 0, Z0]
            regard = C.unite((.35, s * 1., .30))
            Vo, Fo, uvo = M.globe(oe, OEIL_R, regard, K_IRIS, 16, 12)
            arr = (Vo - oe) @ regard < -1e-6
            u0, v0, u1, v1 = M.case(K_PAUP)
            w_ = C.unite(np.cross(regard, (0, 0, 1)))
            uvo = uvo.copy()
            q_ = Vo - oe
            uvo[arr, 0] = (u0 + u1) / 2 + (q_[arr] @ w_) / OEIL_R * (v1 - v0) / 2
            uvo[arr, 1] = (v0 + v1) / 2 + q_[arr, 2] / OEIL_R * (v1 - v0) / 2
            ma.ajoute("oeil", Vo, Fo, f"oeil_{c}", uvo)
        return ma

    # ------------------------------------------------------------- peinture
    def peintre(self, robe=None):
        return Peintre()

    def variantes_de_robe(self):
        return {}

    # ------------------------------------------------------------- pose
    def pose(self, dz=0., dx=0., tangage=0., roulis=0., lacet=0., onde=0., phase=0., k_onde=1., courbe=0., queue_z=0., queue_lat=0., tete=0., tete_lat=0., machoire=0., paup=0.,
             gorge=0., arque=0., pattes=None, trainee=0., leve_tete=0., etale=0.):
        """Angles en degrés, longueurs en m. onde : amplitude de l'ondulation latérale (queue), phase 0..1 ; courbe : courbure constante ;
        queue_z : relève la queue ; pattes : {"avL": (dx, dy, dz)} déplacement des pieds posés ; trainee 0..1 : pattes plaquées le long du corps (nage)."""
        sq = self.sq
        p = C.Pose(sq)
        ib = sq.i["bassin"]
        p.t[ib] = (dx, 0, dz)
        p.L[ib] = C.rot(lacet, tangage, roulis)
        a = lambda i: onde * (.25 + .75 * min(1., i / 6.)) * S(TAU * (phase - i * .085 * k_onde)) + courbe
        # tronc : contre-ondulation, la tête reste droite
        p.L[sq.i["lombes"]] = C.rot(-.35 * a(0) + .6 * courbe, -arque, 0)
        p.L[sq.i["torse"]] = C.rot(-.40 * a(1) + .5 * courbe, arque * .5 - leve_tete * .25, 0)
        p.L[sq.i["cou"]] = C.rot(.45 * a(1) + tete_lat * .4, -tete * .45 - leve_tete * .45, 0)
        p.L[sq.i["tete"]] = C.rot(.30 * a(2) + tete_lat * .6, -tete * .55 - leve_tete * .45 + arque * .5, 0)
        p.L[sq.i["machoire"]] = C.ry(machoire)
        prec = 0.
        for i in range(9):
            v = a(i + 1) * 1.0
            p.L[sq.i[f"queue{i + 1}"]] = C.rz(-(v - prec) + queue_lat) @ C.ry(queue_z + (arque * .3 if i < 4 else 0))
            prec = v
        if gorge:
            p.t[sq.i["machoire"]] = (0, 0, -.006 * gorge)
        if paup > .5:
            for c, s in (("L", 1), ("R", -1)):
                reg = C.unite((.35, s * 1., .30))
                p.tourne(f"oeil_{c}", axe_angle(C.unite(np.cross(reg, (0, 0, 1))), 180))
        for k, q in self.patte.items():
            c = k[2]
            av = k[:2] == "av"
            s = 1 if c == "L" else -1
            nb = ("bras_", "avant_", "main_") if av else ("cuisse_", "jambe_", "pied_")
            d = np.array((pattes or {}).get(k, (0, 0, 0)), float)
            pole = np.array((-1., s * .7, .9)) if av else np.array((.8, s * .7, 1.))
            if pattes is None and (trainee > 0 or etale > 0):
                pass                                            # dans l'eau : les pattes suivent le corps (pose de repos), sans viser le sol
            else:
                cible = q[2] + d
                C.deux_os(p, nb[0] + c, nb[1] + c, q[2], cible, pole)
                p.oriente(nb[2] + c, C.rot(lacet, max(0., d[2]) * 260, 0))
            for poids, table in ((trainee, NAGE_), (etale, LACHE)):
                if poids <= 0:
                    continue
                R = [entre(q[i + 1] - q[i], np.array(v) * (1, s, 1)) for i, v in enumerate(table["av" if av else "ar"])]
                for i, L in enumerate((R[0], R[0].T @ R[1], R[1].T @ R[2])):
                    k_ = sq.i[nb[i] + c]
                    p.L[k_] = L if poids >= .999 else C.slerp(p.L[k_], L, poids)
        return p

    # ------------------------------------------------------------- mouvements
    def animations(self):
        res = []

        def A(nom, duree, f, boucle=True, vitesse=0., ev=(), eau=None, chasse=None, **tr):
            a = C.Animation(nom, duree, f, boucle=boucle, vitesse=vitesse, evenements=ev, transitions=tr or None)
            a.eau, a.chasse = eau, chasse
            res.append(a)

        P = self.pose
        VENTRE = -.082                       # ventre au sol
        souffle = lambda t, n: .006 * S(TAU * t * n)

        def pattes_plat(z=0.):
            return {k: (0, (.03 if k[2] == "L" else -.03), z) for k in self.patte}

        def au_sol(**k):
            d = dict(dz=VENTRE, pattes=pattes_plat())
            d.update(k)
            return P(**d)

        def repos(t):
            clin = 1 if .62 < t < .66 else 0
            return au_sol(dz=VENTRE + souffle(t, 2), courbe=2.2, tete=-1.5, paup=clin, queue_lat=.8 * S(TAU * t) * pics(t, [.5], .4))
        A("repos", 8.0, repos)

        def beant(t):
            return au_sol(dz=VENTRE + souffle(t, 3), courbe=-2.5, machoire=32 + 1.5 * S(TAU * t * 3), leve_tete=33, paup=1 if t > .3 and t < .7 else 0)
        A("chauffe_gueule_ouverte", 8.0, beant, ev=[(.25, "souffle_calme"), (.75, "souffle_calme")])

        def dormir(t):
            return au_sol(dz=VENTRE + souffle(t, 2) * 1.4, courbe=6, tete=-3, paup=1)
        A("dort", 7.0, dormir, ev=[(.5, "souffle_calme")], entree="repos")

        def regarde(t):
            v = clef(t, [(0, (0, 0)), (.15, (0, 0)), (.35, (22, 8)), (.6, (-18, 5)), (.85, (0, 0)), (1, (0, 0))])
            return au_sol(tete_lat=v[0], leve_tete=v[1], dz=VENTRE + .02 * pics(t, [.45], .4), lacet=v[0] * .08)
        A("regarde", 6.0, regarde)

        def marche(t, pas, leve, dz, onde_, phases, appui):
            pt = {}
            for k in self.patte:
                u = (t - phases[k]) % 1.
                if u < appui:
                    x, z = pas * (.5 - u / appui), 0.
                else:
                    v = (u - appui) / (1 - appui)
                    x, z = pas * (-.5 + float(lisse(0, 1, v))), leve * S(math.pi * v)
                s = 1 if k[2] == "L" else -1
                pt[k] = (x, s * (.012 if z else 0), z - dz * 0)
            w = TAU * t
            return P(dz=dz + .006 * S(2 * w), pattes=pt, onde=onde_, phase=t + .15, k_onde=.9, roulis=2.6 * S(w), lacet=3.5 * S(w + .6), tete=1.5 * S(2 * w), leve_tete=3, queue_z=-.4)

        diag = dict(avR=0., arL=.04, avL=.5, arR=.54)

        def haute(t):
            return marche(t, .24, .07, .045, 9, diag, .72)
        A("marche_haute", 1.6, haute, vitesse=.24 / .72 / 1.6, ev=[(.0, "pas_lourd"), (.5, "pas_lourd")])

        def rampe_(t):
            return marche(t, .17, .035, VENTRE + .012, 12, dict(avR=0., arR=.25, avL=.5, arL=.75), .75)
        A("rampe", 2.2, rampe_, vitesse=.17 / .75 / 2.2, ev=[(.0, "frottement"), (.5, "frottement")])

        def course(t):
            """La charge courte sur terre : quelques mètres, vite."""
            return marche(t, .34, .13, .035, 17, diag, .42)
        A("course", .52, course, vitesse=.34 / .42 / .52, ev=[(.0, "pas_lourd"), (.5, "pas_lourd"), (.25, "frottement")])

        def se_dresse(t):
            k = float(clef(t, [(0, 0), (1, 1)]))
            return P(dz=VENTRE * (1 - k) + .045 * k, pattes=pattes_plat() if k < .5 else None, courbe=2.2 * (1 - k), leve_tete=3 * k, queue_z=-.4 * k)
        A("se_dresse", 1.1, se_dresse, False, ev=[(.5, "frottement")], de="repos", vers="marche_haute")

        def se_couche(t):
            k = float(clef(t, [(0, 1), (.8, -.03), (1, 0)]))
            return P(dz=VENTRE * (1 - k) + .045 * k, pattes=pattes_plat() if k < .5 else None, courbe=2.2 * (1 - k), leve_tete=3 * k, queue_z=-.4 * k)
        A("se_couche", 1.3, se_couche, False, ev=[(.75, "impact_sol")], de="marche_haute", vers="repos")

        # ---------------- eau (origine à la surface)
        NIV = -.350

        def flotte(t):
            return P(dz=NIV + .004 * S(TAU * t * 2), tangage=-1.5, leve_tete=2.5, trainee=.55, queue_z=-2.2, onde=1.5, phase=t, courbe=.6 * S(TAU * t),
                     paup=1 if .71 < t < .74 else 0)
        A("flotte", 9.0, flotte, eau=True, ev=[(.3, "bulles_nez")])

        def nage(t, a, dz, tg=-1., lt=2.):
            return P(dz=dz + .006 * S(TAU * t * 2), tangage=tg, leve_tete=lt, trainee=1, onde=a, phase=t, k_onde=1.0, lacet=a * .16 * S(TAU * t + 1.2), queue_z=-1.3)
        A("nage", 1.5, lambda t: nage(t, 17, NIV + .01), vitesse=1.1, eau=True, ev=[(.1, "sillage"), (.6, "sillage")])
        A("nage_rapide", .75, lambda t: nage(t, 26, NIV + .03, -2, 4), vitesse=3.2, eau=True, ev=[(.05, "eclaboussure"), (.55, "eclaboussure")])
        A("nage_sous_eau", 1.7, lambda t: nage(t, 16, -.75, 0, 1), vitesse=.9, eau=True)

        def plonge(t):
            k = float(clef(t, [(0, 0), (.25, .12), (1, 1)]))
            return P(dz=NIV - .42 * k, tangage=float(clef(t, [(0, -1.5), (.45, 17), (1, 0)])), leve_tete=2 - 6 * k, trainee=float(lisse(0, .5, t)) * .45 + .55,
                     onde=14 * float(pics(t, [.6], .5)), phase=t * 1.5, queue_z=-2 + 1.2 * k, paup=1 if t > .7 else 0)
        A("plonge", 2.4, plonge, False, eau=True, ev=[(.3, "eau_referme"), (.55, "bulles")], de="flotte", vers="nage_sous_eau")

        def remonte(t):
            k = float(clef(t, [(0, 1), (.8, -.03), (1, 0)]))
            return P(dz=NIV - .42 * k, tangage=-12 * float(pics(t, [.35], .35)) - 1.5 * (1 - k), leve_tete=2.5 * (1 - k), trainee=.55 + .3 * k, onde=9 * k, phase=t, queue_z=-2.2)
        A("remonte", 2.6, remonte, False, eau=True, ev=[(.72, "eau_surface")], de="nage_sous_eau", vers="flotte")

        def au_fond(t):
            return P(dz=-1.0, pattes=pattes_plat(-1.0 - VENTRE), courbe=2.5, paup=1 if .5 < t < .9 else 0, onde=.6, phase=t)
        A("au_fond", 8.0, au_fond, eau=True, ev=[(.4, "bulles")])

        def mise_a_l_eau(t):
            """De la berge à l'eau : pousse, glisse sur le ventre, plonge à moitié. Le jeu déplace la bête ; l'origine descend de la berge à la surface."""
            k = float(clef(t, [(0, 0), (.18, 0), (1, 1)]))
            g = float(lisse(.12, .35, t))
            return P(dz=VENTRE * (1 - k) + (NIV) * k, tangage=float(clef(t, [(0, 0), (.3, 8), (.6, 10), (1, -1.5)])), pattes=pattes_plat(), trainee=g, onde=13 * g, phase=t * 1.6,
                     leve_tete=4 * k, queue_z=-1.5 * k)
        A("glisse_a_l_eau", 2.2, mise_a_l_eau, False, ev=[(.12, "frottement"), (.52, "plouf")], eau="sol_puis_eau", de="repos", vers="nage")

        def sortie(t):
            k = float(clef(t, [(0, 1), (.75, .1), (1, 0)]))
            a = float(lisse(.25, .6, t))
            pt = {key: (.10 * S(TAU * (t * 2 - (0 if key in ("avR", "arL") else .5))), 0, .05 * max(0, math.cos(TAU * (t * 2 - (0 if key in ("avR", "arL") else .5))))) for key in self.patte}
            return P(dz=VENTRE * (1 - k) + NIV * k, tangage=-9 * float(pics(t, [.45], .4)), pattes=pt, trainee=1 - a, onde=8 * k + 7 * a * (1 - float(lisse(.8, 1, t))), phase=t * 2, leve_tete=3)
        A("sort_de_l_eau", 3.4, sortie, False, ev=[(.3, "eau_ruisselle"), (.55, "pas_lourd"), (.78, "pas_lourd"), (.92, "impact_sol")], eau="eau_puis_sol", de="nage", vers="repos")

        # ---------------- menace, voix, chasse
        def alerte(t):
            k = float(clef(t, [(0, 0), (.12, 1), (.88, 1), (1, 0)]))
            return au_sol(dz=VENTRE + .045 * k, leve_tete=14 * k, tete_lat=9 * S(TAU * t) * k, courbe=2.2 * (1 - k), queue_lat=1.5 * S(TAU * t * 2) * k)
        A("alerte", 3.5, alerte)

        def siffle(t):
            """Menace : se gonfle, se dresse sur les pattes, gueule grande ouverte, souffle."""
            k = float(clef(t, [(0, 0), (.16, 1), (.86, 1), (1, 0)]))
            fr = S(TAU * t * 26) * k
            return P(dz=VENTRE * (1 - k) + .03 * k, pattes=pattes_plat() if k < .3 else None, machoire=42 * k + .7 * fr, leve_tete=32 * k + .4 * fr, arque=4 * k, courbe=-6 * k,
                     queue_lat=4 * S(TAU * t * 1.5) * k, gorge=k)
        A("souffle_menace", 3.4, siffle, False, ev=[(.18, "sifflement"), (.55, "sifflement")], de="repos ou alerte", vers="attaque ou repos")

        def mugit(t):
            """Mugissement du printemps : tête et queue hautes, gorge gonflée qui vibre."""
            k = float(clef(t, [(0, 0), (.14, 1), (.84, 1), (1, 0)]))
            cri = pics(t, [.30, .50, .70], .085)
            fr = S(TAU * t * 60) * cri
            return P(dz=VENTRE * (1 - k) + .0 * k, pattes=pattes_plat(), leve_tete=38 * k + 4 * cri, machoire=7 * cri + 3 * k, arque=-9 * k, queue_z=5.5 * k, gorge=2.5 * cri + 1.2 * fr, paup=1 if cri > .6 else 0,
                     dx=.002 * fr, roulis=.6 * fr)
        A("mugit", 5.0, mugit, ev=[(.24, "mugissement"), (.44, "mugissement"), (.64, "mugissement")])

        def mugit_eau(t):
            k = float(clef(t, [(0, 0), (.14, 1), (.84, 1), (1, 0)]))
            cri = pics(t, [.30, .50, .70], .085)
            fr = S(TAU * t * 60) * cri
            return P(dz=NIV + .08 * k + .002 * fr, leve_tete=30 * k + 4 * cri, machoire=6 * cri + 2 * k, arque=-7 * k, queue_z=2.0 * k - 2.2 * (1 - k), gorge=2.5 * cri + 1.2 * fr,
                     trainee=.6, roulis=.6 * fr)
        A("mugit_dans_l_eau", 5.0, mugit_eau, eau=True, ev=[(.24, "mugissement"), (.30, "eau_qui_danse"), (.44, "mugissement"), (.64, "mugissement")])

        def claque_tete(t):
            """Parade : le museau se lève puis frappe l'eau."""
            h = float(clef(t, [(0, 0), (.3, 1), (.55, 1), (.62, -.18), (.72, .1), (1, 0)]))
            return P(dz=NIV + .05 * max(0, h), leve_tete=30 * h, machoire=float(clef(t, [(0, 0), (.3, 4), (.5, 26), (.62, 0), (1, 0)])), trainee=.6, queue_z=-2 + 3 * max(0, h),
                     onde=6 * pics(t, [.8], .2), phase=t * 3)
        A("claque_tete", 3.0, claque_tete, False, eau=True, ev=[(.61, "claquement_eau"), (.63, "eclaboussure")], de="flotte", vers="flotte")

        def attaque(t):
            """Fente et morsure sur la berge."""
            av = float(clef(t, [(0, 0), (.30, -.07), (.48, .50), (.66, .50), (1, 0)]))
            ouv = float(clef(t, [(0, 0), (.30, 24), (.44, 46), (.50, 0), (1, 0)]))
            lat = float(clef(t, [(0, 0), (.28, -16), (.48, 14), (.58, -20), (.68, 16), (.82, 0), (1, 0)]))
            k = float(clef(t, [(0, 0), (.3, .3), (.45, 1), (.66, .8), (1, 0)]))
            pt = {key: (-av * (1 if key[:2] == "ar" else .25), 0, 0) for key in self.patte}
            pt["avL"] = (-av * .25 + .0, .03, .09 * pics(t, [.42], .12))
            return P(dx=av, dz=VENTRE * (1 - k) + .025 * k, pattes=pt, machoire=ouv, tete_lat=lat, leve_tete=float(clef(t, [(0, 0), (.3, 6), (.45, 14), (.55, -2), (1, 0)])),
                     onde=10 * k, phase=t * 1.4, courbe=-lat * .12, paup=1 if .47 < t < .6 else 0)
        A("attaque", 1.6, attaque, False, ev=[(.20, "sifflement"), (.50, "claquement_machoires"), (.58, "frottement")], de="souffle_menace", vers="secoue ou repos")

        def attaque_eau(t):
            h = float(clef(t, [(0, 0), (.32, 1), (.5, 1.25), (.72, .3), (1, 0)]))
            ouv = float(clef(t, [(0, 0), (.22, 30), (.40, 48), (.48, 0), (1, 0)]))
            return P(dz=NIV + .26 * h, dx=.35 * float(clef(t, [(0, 0), (.3, .2), (.48, 1), (1, 0)])), tangage=-22 * h, leve_tete=10 * h, machoire=ouv, trainee=1, onde=22 * pics(t, [.3], .3),
                     phase=t * 2.5, queue_z=-3.5 * h - 1, tete_lat=14 * pics(t, [.62], .12) - 14 * pics(t, [.76], .1))
        A("attaque_eau", 1.5, attaque_eau, False, eau=True, ev=[(.18, "eclaboussure"), (.48, "claquement_machoires"), (.74, "plouf")], de="flotte", vers="flotte")

        def roule(t):
            """La roulade, une prise en gueule."""
            r = 720 * float(lisse(0, 1, lisse(.08, .92, t)))
            k = float(clef(t, [(0, 0), (.1, 1), (.9, 1), (1, 0)]))
            return P(dz=NIV - .10 * k, roulis=r, machoire=7 * k, trainee=1, courbe=9 * k * S(TAU * t * 2), onde=8 * k, phase=t * 3, leve_tete=2, paup=1)
        A("roulade", 2.4, roule, False, eau=True, ev=[(.15, "remous"), (.4, "remous"), (.65, "remous"), (.85, "eclaboussure")], de="attaque_eau", vers="flotte")

        def mange(t):
            """Tête haute, il secoue puis avale d'un coup de tête."""
            k = float(clef(t, [(0, 0), (.12, 1), (.90, 1), (1, 0)]))
            jet = pics(t, [.30, .48, .66], .08)
            sec = S(TAU * t * 9) * float(clef(t, [(.10, 0), (.14, 1), (.24, 1), (.30, 0)]))
            return au_sol(dz=VENTRE + .035 * k, leve_tete=26 * k + 16 * jet, machoire=10 * k + 24 * jet - 8 * abs(sec), tete_lat=22 * sec, courbe=-4 * sec, paup=1 if jet > .7 else 0, gorge=2 * pics(t, [.78], .1))
        A("mange", 4.0, mange, False, ev=[(.30, "claquement_machoires"), (.48, "claquement_machoires"), (.66, "claquement_machoires"), (.80, "deglutit")], de="repos", vers="repos")

        def boire(t):
            k = float(clef(t, [(0, 0), (.2, 1), (.55, 1), (.75, -1), (.9, -1), (1, 0)]))
            d = dict(tete=-7 * k, machoire=8 + 3 * S(TAU * t * 8)) if k > 0 else dict(leve_tete=-20 * k, machoire=6, gorge=-k)
            return au_sol(**d)
        A("boire", 5.0, boire, False, ev=[(.3, "eau_bec"), (.45, "eau_bec"), (.82, "deglutit")], de="repos", vers="repos")

        def baille(t):
            k = float(clef(t, [(0, 0), (.25, 1), (.65, 1), (.8, 0), (1, 0)]))
            return au_sol(machoire=36 * k, leve_tete=33 * k, paup=1 if .3 < t < .7 else 0, dz=VENTRE + .02 * k, gorge=k)
        A("baille", 3.6, baille, False, ev=[(.3, "souffle_calme"), (.82, "claquement_doux")], de="repos", vers="repos")

        def gratte(t):
            k = float(clef(t, [(0, 0), (.2, 1), (.8, 1), (1, 0)]))
            fr = S(TAU * t * 8) * k
            pt = pattes_plat()
            pt["arR"] = (.34 * k + .08 * fr, -.05 * k, .17 * k + .035 * fr)
            return au_sol(pattes=pt, courbe=-14 * k, roulis=11 * k, dz=VENTRE + .045 * k + .004 * fr, tete_lat=-10 * k)
        A("se_gratte", 3.0, gratte, False, ev=[(.3, "frottement"), (.45, "frottement"), (.6, "frottement")], de="repos", vers="repos")

        def touche(t):
            k = float(clef(t, [(0, 0), (.14, 1), (.45, .55), (1, 0)]))
            return au_sol(dz=VENTRE + .05 * k, roulis=12 * k, courbe=-11 * k, tete_lat=26 * k, leve_tete=16 * k, machoire=32 * k, queue_lat=9 * k * S(TAU * t * 2), paup=1 if .1 < t < .3 else 0)
        A("touche", .9, touche, False, ev=[(.08, "sifflement_bref")], vers="glisse_a_l_eau ou attaque")

        sol_ = []                                            # points du pourtour, pour poser la bete couchee sur le dos
        for table in (X, TETE):
            for x, z, w, h in table[::1]:
                os_n = "tete" if table is TETE else ("torse" if x > .1 else "lombes" if x > -.15 else "bassin" if x > -.55 else
                                                     f"queue{max(1, min(9, 1 + int(np.searchsorted([-q for q in QUEUE_X], -x)) - 1))}")
                zc = z + Z0
                sol_ += [(os_n, (x, w, zc)), (os_n, (x, -w, zc)), (os_n, (x, 0, zc + h + (.035 if x < .3 else 0))), (os_n, (x, 0, zc - h))]

        def mort(t):
            """Il se debat, se retourne sur le dos et se relache."""
            r = float(clef(t, [(0, 0), (.15, -14), (.34, 24), (.56, 180), (.64, 170), (.76, 176), (1, 176)]))
            lache = float(lisse(.45, .85, t))
            bat = (1 - float(lisse(.45, .9, t)))
            pt = {k: (.10 * S(TAU * t * 3 + i) * bat, 0, .05 * max(0, S(TAU * t * 3 + i * 2)) * bat) for i, k in enumerate(self.patte)}
            p = P(dz=VENTRE, roulis=r, pattes=pt, courbe=float(clef(t, [(0, 0), (.15, -10), (.34, 12), (.6, 4), (1, 6)])), etale=float(lisse(.34, .62, t)),
                  onde=12 * bat * float(lisse(0, .1, t)), phase=t * 3, machoire=float(clef(t, [(0, 0), (.15, 36), (.45, 12), (.8, 15), (1, 16)])), leve_tete=8 * bat, paup=1 if t > .7 else 0,
                  tete_lat=-9 * lache)
            poids = float(lisse(.2, .45, t))
            if poids > 0:
                bas = min(p.point(o, m)[2] for o, m in sol_)
                p.t[sq_.i["bassin"]] = p.t[sq_.i["bassin"]] + np.array((0, 0, -bas * poids + .05 * float(pics(t, [.45], .12))))
            return p
        sq_ = self.sq
        A("mort", 3.2, mort, False, ev=[(.10, "sifflement_bref"), (.34, "frottement"), (.56, "impact_sol")], chasse="a_decider")
        return res

    # ------------------------------------------------------------- contacts et vues
    def points(self):
        r = lambda v: [round(float(x), 4) for x in v]
        return dict(museau=dict(os="tete", m=r((1.07, 0, .30)), usage="morsure (portée), claquement"),
                    bouche=dict(os="machoire", m=r((.87, 0, .24)), usage="prise en gueule d'une proie ou d'un appât (pêche à la ligne, piège)"),
                    crane=dict(os="tete", m=r((.66, 0, .36)), usage="cible de chasse (derrière les yeux)"),
                    yeux=dict(os="tete", m=r((.742, 0, .36)), usage="reflet rouge à la lanterne : un matériau émissif faible sur l'iris, la nuit"),
                    dos=dict(os="lombes", m=r((0, 0, .37)), usage="corps : cible, capsule"),
                    queue=dict(os="queue4", m=r((-1.04, 0, .24)), usage="saisir par la queue (prise morte), balayage"),
                    ventre=dict(os="racine", m=[0, 0, 0], usage="origine : sol ou surface de l'eau"))

    def vues(self, ao):
        c, D = np.array((-.35, 0, .22)), 7.4
        return [("profil", "repos", 0, (0, -1, .08), c, D), ("trois quarts avant", "repos", 0, (.8, -.6, .35), c, D * .92), ("dessus", "repos", 0, (0, -.14, 1), c, D),
                ("trois quarts arriere", "repos", 0, (-.75, -.55, .5), c, D), ("tete", "repos", 0, (.35, -.9, .25), np.array((.82, 0, .22)), 1.8),
                ("gueule ouverte", "chauffe_gueule_ouverte", 0, (.75, -.6, .42), np.array((.82, 0, .28)), 1.9), ("face", "repos", 0, (1, -.08, .18), np.array((.6, 0, .2)), 3.2),
                ("marche haute", "marche_haute", 8, (.6, -.8, .22), c, D * .9), ("flotte", "flotte", 0, (.75, -.65, .30), np.array((.55, 0, 0)), 3.6),
                ("nage dessus", "nage", 5, (0, -.2, 1), np.array((-.1, 0, -.3)), D * .95), ("mort", "mort", 96, (.6, -.7, .45), c, D * .9),
                ("gueule de face", "chauffe_gueule_ouverte", 0, (1, -.22, .34), np.array((.82, 0, .30)), 1.7)]

    def cadre_anim(self):
        def suivre(pose_, c):
            P = pose_.monde("bassin")[1]
            return np.array((c[0] + .5 * (P[0] + .36), 0, c[2] + .8 * (P[2] - .22)))
        return np.array((-.38, 0, .18)), 7.0, suivre


class Peintre:
    """Les formules du bayou, texel par texel."""
    force_atlas = 1.0
    pas_relief = .0028

    def _zones(self, P):
        x, y, z = P[:, 0], P[:, 1], P[:, 2] - Z0
        te = lisse(.50, .62, x)
        jambe = lisse(.19, .25, np.abs(y)) * lisse(-.06, -.12, z)
        return x, y, z, te, jambe

    def _reliefs(self, P, N):
        """Hauteur (m) des écussons, carènes et écailles, et la part de creux pour la couleur."""
        x, y, z, te, jambe = self._zones(P)
        v = y / np.maximum(larg(x), .02)
        haut = lisse(.15, .55, N[:, 2])
        dos = haut * (1 - jambe) * (x < .52) * (x > -1.3)
        a, b = (x / .058) % 1, (v * 3.6 + .5) % 1
        bord = np.minimum(np.minimum(a, 1 - a) * 2.2, np.minimum(b, 1 - b) * 2)
        carene = np.exp(-((b - .5) / .13) ** 2) * (1 - a) ** .7 * rampe(a, 0, .12)
        d, h_ = voronoi(P * [1, 1, 1.4], 42.)
        f, _ = voronoi(P, 95.)
        flanc = (1 - dos) * (1 - te)
        h = dos * (.0075 * rampe(bord, .02, .30) + .017 * carene) * .7 + flanc * (.0045 * rampe(d, 0, .22) + .0012 * rampe(f, 0, .2)) + te * (.0022 * rampe(d, 0, .15) + .0016 * bruit(P, 55) + .0010 * bruit(P, 130, 3))
        creux = np.minimum(np.where(dos > .5, rampe(bord, 0, .22), rampe(d, 0, .16)), 1)
        return h, creux, dos, h_

    def corps(self, P, N, part, noms):
        nom = np.array(noms, dtype=object)[part]
        x, y, z, te, jambe = self._zones(P)
        h, creux, dos, tirage = self._reliefs(P, N)
        n = len(P)
        c = np.tile((.058, .056, .040), (n, 1))
        c = c * (1 + .55 * bruit(P, 9))[:, None] * (1 + .3 * bruit(P, 60, 4))[:, None] * (.86 + .28 * tirage)[:, None]
        c = C.melange(c, (.135, .115, .068), np.maximum(rampe(np.sin(x * 15 + 1.5 * bruit(P, 4)), .55, .95) * (1 - te) * .75, 0))
        c = C.melange(c, (.40, .37, .25), rampe(-N[:, 2], -.10, .45) * rampe(-z, .055, .13))
        c = C.melange(c, (.38, .34, .21), te * rampe(-z, .062, .085) * .8)
        c = c * (.45 + .55 * creux)[:, None]
        c = C.melange(c, (.11, .17, .035), rampe(bruit(P, 7, 9), .22, .42) * lisse(.15, .55, N[:, 2]) * .4)
        rug = .52 - .14 * rampe(bruit(P, 11, 2), 0, .5) + .2 * (1 - creux)                      # peau mouillée, luisante par plaques
        # l'intérieur de la gueule : palais et plancher pâles
        interieur = ((nom == "machoire") & (N[:, 2] > .25) | (nom == "corps") & (N[:, 2] < -.25) & (x > .60)) & (np.abs(z - zm(x)) < .040) & (x > .58)
        bord_ = lisse(.80, .94, np.abs(y) / np.maximum(np.interp(x, [q[0] for q in BOUCHE], [q[1] for q in BOUCHE]), .02))
        pale = C.melange((.66, .47, .36), (.74, .61, .44), rampe(bruit(P, 11, 5), -.2, .5)) * (1 + .09 * bruit(P, 90, 6))[:, None]
        pale = pale * (1 - .16 * np.exp(-((np.sin(x * 165 + 2 * bruit(P, 30)) - 1) / .35) ** 2) * (np.abs(y) < .06))[:, None]      # les plis du palais
        pale = C.melange(pale, (.45, .27, .23), lisse(.80, .60, x) * .8)        # le fond de gorge, plus sombre
        k = interieur.astype(float) * (1 - bord_)
        sillon = np.exp(-(y / .0045) ** 2) * ((x > .64) & (x < .98))                        # le creux au milieu de la langue et du palais
        pale = pale * (1 - .17 * sillon)[:, None]
        c = C.melange(c, pale, k)
        rug = rug * (1 - k) + .34 * k
        grain = (1 + .14 * bruit(P, 160, 7) + .10 * bruit(P, 45, 8))[:, None]
        fond = lisse(.80, .62, x)[:, None]
        for piece, teinte, r_ in (("langue", (.66, .48, .38), .32), ("gencive", (.45, .34, .27), .36), ("gorge", (.58, .42, .34), .36)):
            q_ = nom == piece
            c[q_] = (C.melange(np.tile(teinte, (n, 1)), (.30, .14, .11), fond[:, 0] * (.7 if piece == "langue" else .3)) * grain)[q_]
            rug[q_] = r_
        c[nom == "langue"] *= (1 - .2 * np.exp(-(y / .006) ** 2))[nom == "langue", None]
        d = nom == "dent"
        base_ = rampe(np.abs(z - zm(x)), .016, .002)[:, None]                                # la dent est plus sombre à sa racine
        c[d] = (C.melange(np.tile((.68, .61, .43), (n, 1)), (.30, .22, .12), base_[:, 0] * .8) * (1 + .34 * bruit(P, 140, 3))[:, None])[d]
        rug[d] = .30
        g = nom == "griffe"
        c[g] = (.09, .07, .045)
        rug[g] = .35
        return np.clip(c, 0, 1), rug

    def relief(self, P, part, noms):
        nom = np.array(noms, dtype=object)[part]
        n = np.zeros_like(P)
        # normale approchée pour le choix dos / flanc : au-dessus de l'axe du corps
        dz = P[:, 2] - Z0 + .10
        n[:, 2] = np.clip(dz / .09, -1, 1)
        h = self._reliefs(P, n)[0]
        h[np.isin(nom, ["dent", "griffe", "oeil", "langue", "gencive", "gorge"])] = 0
        dedans = (np.abs(P[:, 2] - Z0 - zm(P[:, 0])) < .03) & (P[:, 0] > .60) & (np.abs(P[:, 1]) < .82 * np.interp(P[:, 0], [q[0] for q in BOUCHE], [q[1] for q in BOUCHE]))
        h[dedans] *= .12                                        # pas d'écailles en relief dans la gueule
        return h

    def atlas(self, t, a, case):
        n = len(t)
        u0, v0, u1, v1 = M.case(case)
        x = (t - .5) * (u1 - u0) / ((v1 - v0) / 2)
        if case == K_IRIS:
            r = np.hypot(x, a * .92)
            rgb = C.melange(np.tile((.34, .31, .09), (n, 1)), (.12, .10, .035), lisse(.35, .85, r))
            rgb = rgb * (1 + .3 * np.sin(np.arctan2(a, x) * 37) * np.sin(r * 23))[:, None]
            rgb[(np.abs(x) < .09 * np.clip(1 - (a / .62) ** 2, 0, 1)) & (np.abs(a) < .62)] = (.01, .01, .008)
            rgb = C.melange(rgb, (.04, .035, .02), lisse(.80, .95, r))
            return np.clip(rgb, 0, 1), np.full(n, .06), np.zeros(n)
        if case == K_PAUP:
            rgb = np.tile((.115, .105, .070), (n, 1)) * (1 - .6 * lisse(.12, .03, np.abs(a * .92 + .08 * x * x)))[:, None]
            rgb = rgb * (1 + .2 * np.sin(x * 21) * np.sin(a * 19))[:, None]
            return np.clip(rgb, 0, 1), np.full(n, .55), .5 * np.sin(x * 21) * np.sin(a * 19)
        return None
