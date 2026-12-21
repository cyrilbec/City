"""Vantaux ouvrables des bâtiments qui ont un intérieur (chantier M6, « portes ») : portail central de la cathédrale Saint-Louis, porte
d'angle et portes-fenêtres de la rue St. Louis du Napoleon House.

Chaque vantail est un objet à part de la collection `Portes` (enfant de `Monuments`) : origine sur l'axe de la charnière, au bas du vantail ;
repère local X = de la charnière vers le battant (vantail fermé), Y = X tourné de 90 degrés à gauche, Z vers le haut. Le vantail fermé est du
côté extérieur de l'axe ; il s'ouvre vers l'intérieur par une rotation de `sens` x `angle` autour de Z (sens +1 : l'intérieur est vers +Y).
L'objet est posé fermé (`matrix_world` = translation + lacet, sans miroir) et porte ses réglages en propriétés (`vc_porte_*`), que lit
`blender/export_unreal.py` (FBX par vantail dans son repère local, `portes/manifest.json`), puis `unreal/scripts/portes.py` (acteurs mobiles)
et le greffon VCInteractions (touche F, ouverture animée). Les rendus de Blender montrent chaque vantail dans son état par défaut.

Les autres bâtiments gardent leurs portes de façade (modules `door`, vitrines...), fermées et fixes. Sans l'intérieur (dossier references/
absent), la cathédrale garde son portail ouvert modelé (vantaux rabattus fixes) et le Napoléon ses vitrines : ce module ne pose rien.

Proportions :
- cathédrale : baie de 3,2 m sous l'imposte en éventail (naissance à 3,95 m), seuil à 0,5 m (revers de la façade, cathedral.entree) : deux
  vantaux de 1,59 x 3,36 m, 9 cm d'épaisseur, trois panneaux à plate-bande par vantail (proportions de l'ancien portail de details.portal),
  pentures et gonds de fer, poignée à béquille et rosace de bronze des deux côtés ; bois sombre (`beam`, comme l'ancien portail).
- Napoléon : portes-fenêtres de 1,30 m (dormant de 14 cm, plan_salles.json de references/napoleon_house/modele) : deux vantaux de 0,505 m,
  panneau plein en bas (0,95 m du plan x kz), vitrage à petits bois 2 x 5, grillage losange de fer côté rue (celui que le modèle de la salle
  posait devant les portes-fenêtres fermées ; il tourne avec le vantail), bouton de bronze, fiches de fer ; porte d'angle de 1,30 x 2,85 m :
  deux vantaux de 0,645 m du même dessin. Bois peint sombre (`trimc`, couleur du dormant de l'intérieur), verre `shopglass`.
"""
import math

import bpy
from mathutils import Matrix

from meshbuf import ID, MeshBuf

NOM = "Portes"
BRONZE = "#8a6a3a"


def _collection(parent):
    c = bpy.data.collections.get(NOM)
    if c is None:
        c = bpy.data.collections.new(NOM)
        parent.children.link(c)
    return c


def _y(sens, w0, w1):
    """Intervalle de Y local entre deux distances w0, w1 comptées vers l'EXTÉRIEUR depuis l'axe (Y = -sens * w)."""
    return tuple(sorted((-sens * w0, -sens * w1)))


def _cote(sens, e, cote, h0, h1):
    """Intervalle de Y local d'une couche posée sur une face du vantail (épaisseur e), de h0 à h1 au-dessus de la face ('ext' ou 'int')."""
    return _y(sens, e + h0, e + h1) if cote == "ext" else _y(sens, -h1, -h0)


def _vitre(b, sens, e, x0, x1, z0, z1, mat):
    """Verre : deux faces dos à dos, à 2 mm de part et d'autre du milieu de l'épaisseur, chacune tournée vers son côté."""
    for cote, w in (("ext", e / 2 + .002), ("int", e / 2 - .002)):
        y = -sens * w
        q = [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]        # normale -Y
        vers_moins_y = (cote == "ext") == (sens > 0)                    # l'extérieur est vers -sens*Y
        b.face(q if vers_moins_y else q[::-1], mat, (1, 1, 1), [(0, 0), (1, 0), (1, 1), (0, 1)])


def pose(parent, nom, mb, charniere, a, sens, *, batiment, largeur, hauteur, angle=90., ouverte=False, poignee=(0., 0., 0.), poignee_int=None,
         epaisseur=.05):
    """Crée l'objet du vantail. charniere : (x, y, z) monde, bas de l'axe ; a : angle (rad) de X local dans le monde (vantail fermé) ;
    poignee, poignee_int : positions locales de la poignée côté extérieur et côté intérieur."""
    col = _collection(parent)
    ob = mb.build(nom, col)
    for k, v in (("batiment", batiment), ("sens", int(sens)), ("angle", float(angle)), ("ouverte", bool(ouverte)), ("largeur", float(largeur)),
                 ("hauteur", float(hauteur)), ("epaisseur", float(epaisseur)), ("poignee", list(poignee)),
                 ("poignee_int", list(poignee_int or poignee)), ("charniere", list(charniere)), ("lacet", float(a))):
        ob["vc_porte_" + k] = v
    # rendus de Blender : le vantail dans son état par défaut (l'export lit la position fermée dans les propriétés)
    ob.matrix_world = Matrix.Translation(charniere) @ Matrix.Rotation(a + (math.radians(sens * angle) if ouverte else 0.), 4, "Z")
    return ob


# ------------------------------------------------------------------ vantail à panneaux (cathédrale)
def vantail_panneaux(L, H, e, sens, bois="beam", fer="iron"):
    """Vantail plein : âme, cadre de montants et traverses en saillie, trois panneaux à plate-bande (des deux côtés), pentures et gonds côté
    intérieur, béquilles de bronze sur rosace des deux côtés. Rend (MeshBuf, poignée extérieure, poignée intérieure) en coordonnées locales."""
    b = MeshBuf()
    x0 = .006                                                        # jeu à la charnière
    b.box(ID, x0, L, *_y(sens, 0., e), 0., H, bois)
    m, t = .16, .02                                                  # largeur des montants et traverses, saillie du cadre
    bandes = [(.25, .3 * H), (.35 * H, .62 * H), (.67 * H, .94 * H)]
    for cote in ("ext", "int"):
        yc = _cote(sens, e, cote, 0., t)
        for z0, z1 in [(0., bandes[0][0])] + [(bandes[i][1], bandes[i + 1][0]) for i in range(2)] + [(bandes[2][1], H)]:
            b.box(ID, x0 + m, L - m, *yc, z0, z1, bois)              # traverses
        b.box(ID, x0, x0 + m, *yc, 0., H, bois)                      # montants
        b.box(ID, L - m, L, *yc, 0., H, bois)
        for z0, z1 in bandes:                                        # plate-bande en gradins, table au milieu (4 mm sous le cadre)
            for dx, h in ((0., .004), (.035, .010), (.07, .016)):
                b.box(ID, x0 + m + dx, L - m - dx, *_cote(sens, e, cote, 0., h), z0 + dx, z1 - dx, bois)
    # pentures côté intérieur, posées sur le cadre ; gonds sur l'axe
    for z in (.32, H / 2, H - .32):
        b.box(ID, x0, .78 * L, *_cote(sens, e, "int", t, t + .012), z - .03, z + .03, fer)
        b.box(ID, .78 * L - .07, .78 * L, *_cote(sens, e, "int", t, t + .014), z - .05, z + .05, fer)
        b.frustum(ID, 0., 0., .022, .022, z - .09, z + .09, 8, fer)
    # béquilles sur rosaces, à 1,05 m du bas, sur le montant du battant
    zp, xp = 1.05, L - .08
    pts = {}
    for cote in ("ext", "int"):
        b.box(ID, xp - .035, xp + .035, *_cote(sens, e, cote, t, t + .012), zp - .13, zp + .07, "bronze", BRONZE)
        w0 = (e + t + .012) if cote == "ext" else -(t + .012)
        w1 = (e + t + .065) if cote == "ext" else -(t + .065)
        b.tube([(xp, -sens * w0, zp), (xp, -sens * w1, zp), (xp - .14, -sens * w1, zp)], .011, "bronze", BRONZE, n=6)
        pts[cote] = (xp - .07, -sens * w1, zp)
    return b, pts["ext"], pts["int"]


# ------------------------------------------------------------------ vantail de porte-fenêtre (Napoléon)
def vantail_croisee(L, H, e, sens, zp, cols=2, rangs=5, bois="trimc", teinte="#2e2219", verre="shopglass", grillage=False):
    """Vantail de porte-fenêtre : montants et traverses de 7 cm, panneau plein du bas (jusqu'à zp) à cadre mouluré des deux côtés, vitrage à
    petits bois (cols x rangs), boutons de bronze et fiches ; grillage : treillis losange de fer devant le vitrage, côté rue (voir grillage).
    Rend (MeshBuf, poignée extérieure, poignée intérieure)."""
    b = MeshBuf()
    x0, m = .004, .07
    yy = _y(sens, 0., e)
    b.box(ID, x0, x0 + m, *yy, 0., H, bois, teinte)                  # montant de la charnière
    b.box(ID, L - m, L, *yy, 0., H, bois, teinte)                    # montant du battant
    b.box(ID, x0 + m, L - m, *yy, H - m, H, bois, teinte)            # traverse haute
    b.box(ID, x0 + m, L - m, *yy, zp - .04, zp + .04, bois, teinte)  # traverse du panneau
    b.box(ID, x0 + m, L - m, *yy, 0., .12, bois, teinte)             # traverse basse
    b.box(ID, x0 + m, L - m, *_y(sens, e / 2 - .012, e / 2 + .012), .12, zp - .04, bois, teinte)     # panneau plein
    for cote in ("ext", "int"):                                      # cadre mouluré du panneau, des deux côtés (sur le panneau, en retrait de la face)
        yc = _y(sens, e / 2 + .012, e / 2 + .022) if cote == "ext" else _y(sens, e / 2 - .022, e / 2 - .012)
        for s0, s1, z0, z1 in ((x0 + m + .03, L - m - .03, .15, .18), (x0 + m + .03, L - m - .03, zp - .1, zp - .07),
                               (x0 + m + .03, x0 + m + .06, .15, zp - .07), (L - m - .06, L - m - .03, .15, zp - .07)):
            b.box(ID, s0, s1, *yc, z0, z1, bois, teinte)
    g0, g1, h0, h1 = x0 + m, L - m, zp + .04, H - m                  # petits bois, verre
    yg = _y(sens, e / 2 - .015, e / 2 + .015)
    for i in range(1, cols):
        u = g0 + (g1 - g0) * i / cols
        b.box(ID, u - .013, u + .013, *yg, h0, h1, bois, teinte)
    for j in range(1, rangs):
        v = h0 + (h1 - h0) * j / rangs
        b.box(ID, g0, g1, *yg, v - .013, v + .013, bois, teinte)
    _vitre(b, sens, e, g0, g1, h0, h1, verre)
    if grillage:
        _grillage(b, sens, e, g0, g1, h0 - .04, h1)
    for z in (.25, H - .25):                                          # fiches
        b.frustum(ID, 0., 0., .009, .009, z - .06, z + .06, 6, "iron")
    pts = {}
    zb, xb = 1.05, L - .035
    for cote in ("ext", "int"):                                       # boutons : tige et olive
        w0, w1, w2 = (e, e + .035, e + .06) if cote == "ext" else (0., -.035, -.06)
        b.tube([(xb, -sens * w0, zb), (xb, -sens * w1, zb)], .006, "bronze", BRONZE, n=6)
        b.box(ID, xb - .018, xb + .018, *_y(sens, w1, w2), zb - .018, zb + .018, "bronze", BRONZE)
        pts[cote] = (xb, -sens * (w1 + w2) / 2, zb)
    return b, pts["ext"], pts["int"]


def _grillage(b, sens, e, x0, x1, z0, z1, maille=.05, fil=.0018, fer="iron", teinte="#262626"):
    """Grillage à mailles losange devant le vitrage, côté extérieur, solidaire du vantail (il tourne avec lui) : celui du modèle de la salle
    (references/napoleon_house/modele, build_salles.py, `grille` de mat_salles.py : maille de 5 cm tournée de 45 degrés, fil noir de 3 à 4 mm,
    cadre de 4 cm), autrefois posé fixe devant les portes-fenêtres fermées. Ici en fils véritables (tubes de fer), pas en texture transparente :
    aucun matériau nouveau dans Unreal. Cadre plat de 2,5 x 1,5 cm sur la face extérieure, fils à 1 cm de la face."""
    t, hc = .025, .015
    yc = _cote(sens, e, "ext", 0., hc)
    b.box(ID, x0, x1, *yc, z0, z0 + t, fer, teinte)                  # cadre
    b.box(ID, x0, x1, *yc, z1 - t, z1, fer, teinte)
    b.box(ID, x0, x0 + t, *yc, z0 + t, z1 - t, fer, teinte)
    b.box(ID, x1 - t, x1, *yc, z0 + t, z1 - t, fer, teinte)
    y = -sens * (e + .01)
    a0, a1, c0, c1 = x0 + t * .5, x1 - t * .5, z0 + t * .5, z1 - t * .5   # fils arrêtés au milieu du cadre
    pas = maille * math.sqrt(2.)                                       # fils à 5 cm l'un de l'autre, à 45 degrés : 7,1 cm le long de x
    for k in (1, -1):                                                  # z = k * x + q : deux familles de diagonales
        qs = (c0 - k * a1, c1 - k * a0) if k > 0 else (c0 + a0, c1 + a1)
        q = qs[0] + (pas / 2 - (qs[0] % pas))
        while q < qs[1]:
            pts = []
            for xa, za in ((a0, k * a0 + q), (a1, k * a1 + q), ((c0 - q) / k, c0), ((c1 - q) / k, c1)):
                if a0 - 1e-6 <= xa <= a1 + 1e-6 and c0 - 1e-6 <= za <= c1 + 1e-6:
                    pts.append((xa, za))
            pts = sorted(set((round(xa, 6), round(za, 6)) for xa, za in pts))
            if len(pts) >= 2 and math.dist(pts[0], pts[-1]) > .01:
                (xa, za), (xb, zb) = pts[0], pts[-1]
                b.tube([(xa, y, za), (xb, y, zb)], fil, fer, teinte, n=4)
            q += pas


# ------------------------------------------------------------------ bâtiments
def cathedrale(F, parent, ouverte=True):
    """Portail central de la cathédrale (repère F de cathedral.centre : s le long de la façade, d vers la nef, z au-dessus du parvis + 0,15).
    Baie de 3,2 m (s = -1,6 .. 1,6), seuil à z = 0,5, revers de la façade à d = 0,5 : charnières sur l'arête intérieure des tableaux."""
    L, H, e, z0 = 1.594, 3.355, .09, .505
    obs = []
    for k in (-1, 1):
        a = F.angle + (0. if k < 0 else math.pi)                      # X local vers le milieu de la baie
        # Y local = X tourné de +90 degrés : vers la nef (+d de F) pour le vantail de gauche (k = -1), vers le parvis pour l'autre
        sens = 1 if k < 0 else -1
        mb, p_ext, p_int = vantail_panneaux(L, H, e, sens)
        x, y, z = F.p(k * 1.6, .5, z0)
        obs.append(pose(parent, f"porte_cathedrale_{'g' if k < 0 else 'd'}", mb, (x, y, z), a, sens, batiment="cathedrale", largeur=L,
                        hauteur=H, angle=95., ouverte=ouverte, poignee=p_ext, poignee_int=p_int, epaisseur=e))
    return obs


def napoleon(C, notch, plan, parent, R=.17):
    """Napoleon House (repère C de napoleon.Napoleon : s le long de Chartres depuis l'angle, d vers l'intérieur depuis Chartres ; la façade de
    St. Louis est le plan s = 0, l'intérieur vers +s ; z au-dessus du trottoir). plan : plan_salles.json (portes-fenêtres de la rue, raccord)."""
    pfr, V = plan["portes_fenetres_rue"], plan["ville"]
    kz, sol = V["kz"], V["sol_z"]
    larg, ch = pfr["largeur"], pfr["chambranle"]
    H = sol + kz * pfr["vitrage"][1] - (sol + .005)                     # du sol de la salle à la traverse de l'imposte
    zp = kz * pfr["panneau_bas"]
    e = .05
    s_ax = V["x_s"] - (6.8 + .19) + e / 2                              # plan du vitrage (milieu du mur de rue) + demi-épaisseur : arête intérieure
    ouvertes = pfr.get("portes_ouvertes", [])
    obs = []
    L = (larg - 2 * ch) / 2 - .003
    for c in pfr["centres_y"]:
        d_c = V["y0_d"] + c
        ouverte = any(abs(c - o) < .01 for o in ouvertes)
        for k in (-1, 1):                                              # k = -1 : charnière du côté de Chartres (petit d)
            d_h = d_c + k * (larg / 2 - ch)
            # X local vers le milieu de la baie : -k le long de d ; d de C = v de C
            a = math.atan2(C.v[1], C.v[0]) + (0. if k < 0 else math.pi)
            # intérieur = +s de C ; Y local = X tourné de +90 degrés : pour X = +v, Y = -u (vers -s) : sens -1 ; pour X = -v, Y = +u : sens +1
            sens = -1 if k < 0 else 1
            mb, p_ext, p_int = vantail_croisee(L, H, e, sens, zp, grillage=True)
            obs.append(pose(parent, f"porte_napoleon_{c:.2f}_{'a' if k < 0 else 'b'}".replace(".", "_"), mb, C.p(s_ax, d_h, sol + .005), a, sens,
                            batiment="napoleon", largeur=L, hauteur=H, angle=90., ouverte=ouverte, poignee=p_ext, poignee_int=p_int,
                            epaisseur=e))
    # porte d'angle : mur du retrait en d = notch, baie de s = 0,55 à 1,85 et de 0 à 2,85 m ; intérieur vers +d, charnières à l'arête intérieure
    # de l'ébrasement (d = notch + R)
    Lc, Hc = .647, 2.85 - .065
    for k in (-1, 1):
        s_h = 1.2 + k * .65
        a = C.angle + (0. if k < 0 else math.pi)                       # X local : +u pour la charnière côté St. Louis (s = 0,55)
        sens = 1 if k < 0 else -1                                      # X = +u : Y = +v (vers l'intérieur) ; X = -u : Y = -v
        mb, p_ext, p_int = vantail_croisee(Lc, Hc, e, sens, .9)
        obs.append(pose(parent, f"porte_napoleon_angle_{'a' if k < 0 else 'b'}", mb, C.p(s_h, notch + R, .065), a, sens, batiment="napoleon",
                        largeur=Lc, hauteur=Hc, angle=90., ouverte=True, poignee=p_ext, poignee_int=p_int, epaisseur=e))
    return obs
