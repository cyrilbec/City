"""Semis par règles, dépendant de la seule position : une grille ancrée sur la carte, un tirage par case (haché), puis les
masques (taches, pente, humidité, chemins, eau, aires, fondu de bord). Deux secteurs qui se touchent, ou une case recalculée
seule par le jeu, donnent exactement les mêmes copies.
"""
import zlib

import numpy as np

from carte_bruit import fbm
from nature.terrain import lisse


def graine_de(*morceaux):
    return zlib.crc32("|".join(str(m) for m in morceaux).encode())


def hache(i, j, graine, k):
    """Nombre dans [0, 1) propre à la case (i, j), au tirage k : le même partout, sans ordre de calcul."""
    u = lambda v: np.asarray(np.asarray(v, np.int64) & 0xFFFFFFFF, np.uint64)      # entiers non signés : les produits bouclent
    x = (u(i) * np.uint64(374761393) + u(j) * np.uint64(668265263)
         + np.uint64((graine % 100000007) * 2246822519 + k * 3266489917)) & np.uint64(0xFFFFFFFF)
    x = ((x ^ (x >> np.uint64(13))) * np.uint64(1274126177)) & np.uint64(0xFFFFFFFF)
    x = ((x ^ (x >> np.uint64(16))) * np.uint64(2654435761)) & np.uint64(0xFFFFFFFF)
    return (x ^ (x >> np.uint64(15))) / 4294967296.0


def bruit(x, y, echelle, graine, octaves=2):
    """Bruit lissé dans [-1, 1] environ, fonction de la position."""
    x, y = np.asarray(x, np.float32), np.asarray(y, np.float32)
    return fbm(x, y, float(echelle), octaves, 0.55, int(graine % 9973))


def cases(boite, pas, graine, decale=0.92):
    """Points d'une grille en quinconce ancrée en (0, 0), un par case, déplacés au hasard : (x, y, i, j)."""
    x0, y0, x1, y1 = boite
    py = pas * 0.866
    j = np.arange(int(np.floor(y0 / py)), int(np.ceil(y1 / py)) + 1)
    i = np.arange(int(np.floor(x0 / pas)) - 1, int(np.ceil(x1 / pas)) + 1)
    I, J = np.meshgrid(i, j)
    I, J = I.ravel(), J.ravel()
    x = (I + 0.5 * (J & 1)) * pas + (hache(I, J, graine, 1) - 0.5) * pas * decale
    y = J * py + (hache(I, J, graine, 2) - 0.5) * py * decale
    ok = (x >= x0) & (x < x1) & (y >= y0) & (y < y1)
    return x[ok], y[ok], I[ok], J[ok]


def fondu_bord(x, y, boite, dehors, dedans, graine):
    """1 loin dans le secteur, 0 à « dehors » mètres au-delà de son bord ; la limite ondule : aucune ligne droite au sol."""
    x0, y0, x1, y1 = boite
    d = np.minimum(np.minimum(x - x0, x1 - x), np.minimum(y - y0, y1 - y))
    d = d + bruit(x, y, 55.0, graine + 5, 3) * 45.0
    return lisse(-dehors, dedans, d)


def dans_polygone(x, y, P):
    P = np.asarray(P, float)
    dedans = np.zeros(np.shape(x), bool)
    for a, b in zip(P, np.roll(P, -1, axis=0)):
        coupe = (a[1] > y) != (b[1] > y)
        xi = a[0] + (y - a[1]) / np.where(b[1] == a[1], 1e-9, b[1] - a[1]) * (b[0] - a[0])
        dedans ^= coupe & (x < xi)
    return dedans


def aire(x, y, a, graine):
    """Poids (0 à 1) d'une aire : cercle {xy, rayon, fondu} ou polygone {pts} ; son bord ondule. Ne calcule que près d'elle."""
    x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
    f, ond = a.get("fondu", 4.0), a.get("ondule", 3.0)
    marge = ond * 1.5 + f
    if "pts" in a:
        P = np.asarray(a["pts"], float)
        x0, y0, x1, y1 = *P.min(0), *P.max(0)
    else:
        (cx, cy), r = a["xy"], a["rayon"]
        x0, y0, x1, y1 = cx - r, cy - r, cx + r, cy + r
    res = np.zeros(x.shape)
    q = (x > x0 - marge) & (x < x1 + marge) & (y > y0 - marge) & (y < y1 + marge)
    if not q.any():
        return res
    xs, ys = x[q], y[q]
    xd = xs + bruit(xs, ys, 9.0, graine + 11) * ond
    yd = ys + bruit(xs, ys, 9.0, graine + 12) * ond
    if "pts" in a:
        res[q] = dans_polygone(xd, yd, a["pts"])
    else:
        res[q] = lisse(r + f * 0.5, r - f * 0.5, np.hypot(xd - cx, yd - cy))
    return res


class Contexte:
    """Tout ce que les règles lisent : terrain, taches de fleurs, aires nommées, obstacles (troncs), eau."""

    def __init__(self, terrain, secteur, taches, aires, obstacles, eau):
        self.t, self.s, self.taches, self.aires = terrain, secteur, taches, aires
        self.obstacles = obstacles        # [(x, y, rayon)]
        self.eau = eau                    # fonction (x, y) -> profondeur > 0 sous l'eau


def semer(ctx, c):
    """Une couche de règles -> (x, y, z, angle, échelle, indice du modèle)."""
    s = ctx.s
    boite = s["boite"]
    dehors = s.get("marge_fond_m", 80.0) if c.get("fond") else 0.0
    elargie = (boite[0] - dehors, boite[1] - dehors, boite[2] + dehors, boite[3] + dehors)
    g = graine_de(s["graine"], c["id"])
    x, y, i, j = cases(elargie, c["pas"], g)
    p = np.full(len(x), float(c.get("proba", 1.0)))
    ech_bord = np.ones(len(x))
    # taches propres à la couche : le bruit troue et regroupe
    if "bruit" in c:
        ech, seuil, doux = c["bruit"][:3]
        gb = graine_de(s["graine"], c["bruit_de"]) if "bruit_de" in c else g          # deux couches sur les mêmes plages
        w = lisse(seuil - doux, seuil + doux, bruit(x, y, ech, gb))
        p *= 1.0 - w if "inverse" in c["bruit"] else w
    # fleurs : la couleur dominante de la coulée ; ailleurs, quelques pieds perdus
    if "fleur" in c:
        nom, force = ctx.taches.lire(x, y)
        k = ctx.taches.noms.index(c["fleur"])
        f = np.where(nom == k, force, 0.0)
        p *= np.maximum(f, c.get("epars", 0.0))
        ech_bord *= 0.82 + 0.18 * np.clip(f, 0, 1)
    elif "sous_fleurs" in c:                     # l'herbe s'éclaircit et se raccourcit sous les coulées : la couleur se voit
        nom, force = ctx.taches.lire(x, y)
        p *= 1.0 - c["sous_fleurs"][0] * force
        ech_bord *= 1.0 - c["sous_fleurs"][1] * force
    # aires nommées : multiplicateurs de densité et de hauteur
    for nom, mult in c.get("aires", {}).items():
        dens, haut = mult if isinstance(mult, list) else (mult, 1.0)
        for a in ctx.aires.get(nom, []):
            w = aire(x, y, a, g)
            p *= 1.0 + (dens - 1.0) * w
            ech_bord *= 1.0 + (haut - 1.0) * w
    for nom in c.get("seulement", []):
        w = np.zeros(len(x))
        for a in ctx.aires.get(nom, []):
            w = np.maximum(w, aire(x, y, a, g))
        p *= w
    p *= fondu_bord(x, y, boite, dehors, s.get("bord_fondu_m", 40.0) if c.get("fond") else 8.0, s["graine"])
    garde = hache(i, j, g, 3) < p
    x, y, i, j, ech_bord = x[garde], y[garde], i[garde], j[garde], ech_bord[garde]

    modeles = [m for m, _ in c["modeles"]]
    cumul = np.cumsum([w for _, w in c["modeles"]], dtype=float)
    # grappes : le modèle change par plages de quelques mètres, pas d'une copie à la suivante
    tirage = np.clip(bruit(x, y, c.get("grappe_m", 4.0), g + 7) * 0.9 + 0.5 + (hache(i, j, g, 4) - 0.5) * 0.75, 0, 0.9999)
    m = np.searchsorted(cumul / cumul[-1], tirage, side="right")
    e0, e1 = c.get("echelle", [0.85, 1.2])
    lent = np.clip(bruit(x, y, c.get("houle_m", 13.0), g + 9) * 0.8 + 0.5, 0, 1)        # hauteurs en houle, pas en bruit de points
    e = (e0 + (e1 - e0) * np.clip(lent * 0.65 + hache(i, j, g, 5) * 0.35, 0, 1)) * ech_bord
    # chemins : rien dessus (le feuillage compris, à son rayon), plus court sur les bords
    r = np.asarray(c.get("rayon", 0.3)) * e
    d = ctx.t.chemin(x, y)
    if c.get("accotement") is not None:          # herbe rase admise sur les accotements de la route, jamais sur la piste
        route = ctx.t.chemin(x, y, "route") + ctx.t.demi["route"]                     # distance à l'axe
        sur = (route >= c["accotement"]) & (route < ctx.t.demi["route"] + 0.4)
        autres = np.full(x.shape, 9.0)
        for genre in ctx.t.chemins:                                                    # un sentier qui débouche reste libre
            if genre != "route":
                autres = np.minimum(autres, ctx.t.chemin(x, y, genre))
        d = np.where(sur, autres, d)
        e = np.where(sur, np.minimum(e * np.clip(0.3 + (route - c["accotement"]) * 0.2, 0.3, 0.75), 0.75), e)
        r = np.asarray(c.get("rayon", 0.3)) * e
    ok = d > r * c.get("part_chemin", 1.0) + c.get("marge_chemin", 0.05)
    if "bandes" in c:                            # bordures : herbe foulée et gravier, à cheval sur le bord des chemins
        ok = np.zeros(len(x), bool)
        for genre, (a, b) in c["bandes"].items():
            if genre in ctx.t.chemins:
                db = ctx.t.chemin(x, y, genre)
                ok |= (db > a) & (db < b)
        d = np.full(len(x), 9.0)
    e = e * (c.get("bas_au_bord", 0.55) + (1 - c.get("bas_au_bord", 0.55)) * lisse(0.3, c.get("bord_m", 2.2), d))
    ok &= ctx.t.pente(x, y) < c.get("pente_max", 0.6)
    if "creux" in c:
        tpi = ctx.t.creux(x, y)
        ok &= (tpi >= c["creux"][0]) & (tpi <= c["creux"][1])
    prof = ctx.eau(x, y)
    if "rive" in c:                               # roseaux et joncs : les pieds dans peu d'eau ou tout au bord
        ok &= (prof > c["rive"][0]) & (prof < c["rive"][1])
    else:
        ok &= prof < -0.03
    for ox, oy, orayon in ctx.obstacles:
        ok &= np.hypot(x - ox, y - oy) > orayon + r * 0.5
    for ligne in s.get("obstacles", []):          # emprises allongées (tronc couché...) : « sauf » nomme les couches admises
        if c["id"] in ligne.get("sauf", []):
            continue
        a, b = np.array(ligne["de"], float), np.array(ligne["vers"], float)
        t_ = np.clip(((x - a[0]) * (b - a)[0] + (y - a[1]) * (b - a)[1]) / ((b - a) @ (b - a)), 0, 1)
        ok &= np.hypot(x - a[0] - t_ * (b - a)[0], y - a[1] - t_ * (b - a)[1]) > ligne["rayon"] + r * 0.5
    x, y, e, m, i, j = x[ok], y[ok], e[ok], m[ok], i[ok], j[ok]
    ang = hache(i, j, g, 6) * 2 * np.pi
    # « assise » : largeur au sol, quand elle diffère du rayon qui écarte des chemins (un tronc sous sa ramure)
    z = ctx.t.z(x, y) - c.get("enfonce", 0.03) - ctx.t.pente(x, y) * np.asarray(c.get("assise", c.get("rayon", 0.3))) * e * 0.35
    return [(modeles[k], np.column_stack([x[m == k], y[m == k], z[m == k], ang[m == k], e[m == k]])) for k in range(len(modeles))]
