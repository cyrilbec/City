"""Points de vue nommés de la ville (table `shots`) : lus par build_city.py (rendus) et export_unreal.py (cameras.json). Sans effet à l'import."""
import math

from mathutils import Vector

from meshbuf import Frame

HDR = 3.7                                        # écart d'exposition entre le ciel calculé et le ciel photographié
SIZE = {"photo": (1080, 1486), "statue": (1500, 1000), "napoleon": (1620, 1080)}      # cadrages des photos de référence
SHIFT = {"photo": .23, "napoleon": .0}                              # décentrement : verticales droites, comme sur la photo
INTERIEUR = {"entree", "orgue"}                     # vues dans la cathédrale : rien à dégager dans la rue


def shots(city):
    """Points de vue nommés : position, cible (repère de la ville), focale, hauteur du soleil, azimut, nuit, exposition."""
    out = {}
    lm = {l["type"]: l for l in city["landmarks"]}
    if "st_louis_cathedral" in lm:
        c, sq = lm["st_louis_cathedral"], lm["jackson_square"]
        F, S = Frame(c["origin"], (math.cos(c["angle"]), math.sin(c["angle"]))), Frame(sq["origin"], (math.cos(sq["angle"]), math.sin(sq["angle"])))
        D = sq["depth"]
        out["cathedrale"] = (S.p(-2.2, 12, 1.75), F.p(.6, 0, 15.5), 26, 27, -158, False, -3.5)
        out["photo"] = (S.p(0, D / 2 + 24.4, 1.7), F.p(0, 4, 1.7 - .16), 26.4, 45, -143, False, -3.5)
        out["statue"] = (S.p(0, D / 2 - 29.2, 1.6), S.p(.15, D / 2, 6.75), 145, 45, -143, False, -3.5)
        out["square"] = (S.p(.6, D / 2 - 35, 1.7), F.p(0, 0, 12.5), 24, 45, -143, False, -3.5)
        out["facade"] = (F.p(-15.5, -11.5, 1.75), F.p(1.5, 6, 14.5), 15, 27, -158, False, -3.5)
        out["aerien"] = (S.p(-62, -95, 62), F.p(8, 0, 4), 28, 30, -150, False, -3.4)
        out["aerien2"] = (S.p(-60, -60, 170), S.p(5, 70, 0), 28, 30, -150, False, -3.4)                 # plus haut et plus penchée : les cœurs d'îlots
        out["berge"] = (S.p(-40, -4.2, 1.7), S.p(18, -42, 2.6), 24, 45, -143, False, -3.3)               # Decatur, le parc d'artillerie et le fleuve
        out["nuit_berge"] = (S.p(-40, -4.2, 1.7), S.p(18, -42, 3.2), 24, -5., 160, "bleu", .5)         # la berge, de nuit
        w = sq["width"] / 2
        out["artistes"] = (S.p(w + 5.2, 6, 1.65), S.p(w + .6, 60, 3.4), 24, 45, -143, False, -3.3)
        out["chevet"] = (F.p(-24, 92, 22), F.p(2, 48, 12), 26, 40, -35, False, -3.2)         # contrôle de la nef et du toit
        I = lambda x, y, z: F.p(x, 4.5 + y, .81 + z)                # repère du plan de l'intérieur (interieur.py) : seuil de la porte
        out["entree"] = (I(0, -.25, 1.65), I(0, 45, 6), 18, 45, -143, False, -2.4)                 # de la porte vers la nef
        out["orgue"] = (I(0, 40, 1.65), I(0, 2, 11), 24, 45, -143, False, -2.4)                    # la tribune et l'orgue, depuis la nef
        st = {}
        for s in city["centerlines"]:
            st.setdefault(s["street"], []).extend(s["pts"])
        ry = sum(p[1] for p in st["Royal St"]) / len(st["Royal St"])
        xs = sorted({round(p[0]) for p in st["Royal St"]})
        out["rue"] = ((xs[3] + 14, ry - 1.6, 1.7), (xs[4] + 10, ry + 1.2, 4.4), 24, 42, -158, False, -2.2)
        # carrefour de Royal et St. Ann : galerie qui tourne l'angle
        ax = sum(p[0] for p in st["St. Ann St"]) / len(st["St. Ann St"])
        out["angle"] = ((ax - 5.2, ry - 3.4, 1.7), (ax + 9, ry + 7.5, 4.9), 22, 42, -158, False, -2.6)
        by = sum(p[1] for p in st["Bourbon St"]) / len(st["Bourbon St"])
        out["nuit"] = ((xs[6] - 16, by - .9, 1.7), (xs[5] - 10, by + .6, 4.6), 26, -4., 160, "bleu", .6)
        out["nuit_cathedrale"] = (S.p(.4, -34, 7.2), F.p(0, 0, 15.2), 46, -5., 160, "violet", .35)
        out["nuit_place"] = (S.p(w - 27, D + 4.6, 1.7), S.p(w + 13, D + 8.5, 4.3), 25, -5., 160, "orange", .3)
        out["couchant"] = (S.p(-3.2, 15, 1.8), F.p(0, 0, 14.5), 28, 1., 160, "couchant", -.3)
        out["orleans"] = ((sum(p[0] for p in st["Orleans St"]) / len(st["Orleans St"]) - 1., by + 30, 1.7), F.p(0, 50, 17), 38, 40, -35, False, -3.0)
    else:
        x0, y0, x1, y1 = city["bounds"]
        out["aerien"] = ((x0 * .75, y0 * 1.15, max(90, (x1 - x0) * .2)), (0, 0, 5), 30, 32, -140, False, -3.4)
        c = city["centerlines"][len(city["centerlines"]) // 2]["pts"]
        u = Vector((c[1][0] - c[0][0], c[1][1] - c[0][1], 0)).normalized()
        out["rue"] = ((c[0][0] + u.x * 4, c[0][1] + u.y * 4, 1.7), (c[1][0] + u.x * 20, c[1][1] + u.y * 20, 6), 24, 45, -70, False, -2.8)
    if "napoleon_house" in lm:                   # du carrefour, l'angle de la rue St. Louis et de Chartres : cadrage des photos de l'angle
        n = lm["napoleon_house"]
        N, w = Frame(n["origin"], (math.cos(n["angle"]), math.sin(n["angle"]))), n["width"] / 2
        out["napoleon"] = (N.p(-w - 10.9, -11.3, 2.3), N.p(-w + .9, 1.5, 7.4), 24, 44, -72, False, -2.9)
    return out
