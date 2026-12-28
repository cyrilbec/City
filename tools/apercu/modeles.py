"""Les vrais modèles des ateliers (FBX) ramenés à deux ou trois niveaux de détail pour la page. Une conversion par fichier, puis le cache.

Un modèle = des niveaux, chacun fait d'une partie « solide » (bois, pierre, bâtiment) et d'une partie « cartes » (rameaux découpés par leur
transparence, tirés des vraies feuilles et aiguilles du modèle, dessinés dans un atlas 4x4 propre à l'espèce).
Bloc d'une partie : positions f32x3, uv f32x2, normales i8x4, couleur(racine)+genre u8x4, paramètre+texture u8x4, indices u32.
Genres (partagés avec web/flore.js) : 0 solide, 1 feuillage, 2 aiguilles, 3 plante, 4 herbe, 5 arbre lointain, 6 feuille morte, 7 lumineux, 8 vitre."""
import io
import json
from pathlib import Path

import numpy as np

import fbx

RACINE = Path(__file__).resolve().parents[2]
VERSION = 13
_COULEURS = {}
SANS_TEXTURE = 255

# distances (m) où l'on passe au niveau suivant, puis où l'objet disparaît (None : jamais)
DISTANCES = {
    "arbre": (34.0, 92.0, None), "nu": (34.0, 92.0, None), "arbuste": (24.0, 70.0, 420.0), "fougere": (28.0, 75.0, 130.0),
    "herbe": (20.0, 48.0, 95.0), "paroi": (70.0, 260.0, None), "roc": (45.0, 160.0, 900.0), "caillou": (22.0, 80.0, 160.0),
    "bois": (35.0, 120.0, 420.0), "bati": (130.0, 450.0, None), "loin": (1e9, 1e9, None),
    "geant": (60.0, 170.0, None), "canne": (18.0, 70.0, 520.0), "interieur": (18.0, 40.0, 70.0), "billon": (60.0, 150.0, 320.0), "fixe": (1e9, 1e9, None),
}
FEUILLES = (1, 2, 3, 4)


def classe(nom):
    c = nom[3:] if nom.startswith("mt_") else nom
    if c.startswith("nat_"):          # zones naturelles (tools/nature)
        c = c[4:]
        for debuts, cl in ((("piste", "fils", "mare"), "fixe"), (("sequoia_geant", "sequoia_moyen"), "geant"), (("tronc_creux",), "bati"),
                           (("chene", "peuplier", "sequoia", "cepee", "erable", "aubepine"), "arbre"), (("sumac", "eglantier", "rhodo", "myrtillier"), "arbuste"),
                           (("fougere",), "fougere"), (("souche", "grume", "piquet", "poteau"), "bois"), (("roc", "butte"), "roc"), (("caillou",), "caillou")):
            if c.startswith(debuts):
                return cl
        return "herbe"
    # les maillages étendus posés à l'origine : toujours entiers (leur distance à l'origine n'a pas de sens)
    if c.startswith(("fv_route_", "gd_monde_", "gd_rue")):
        return "fixe"
    if c.startswith(("gd_m_", "gd_int_", "gd_meub_", "lampe_tempete")):
        return "interieur"
    if c.startswith("fv_canne"):
        return "canne"
    if c.startswith("fv_billon"):
        return "billon"
    if c.startswith(("chene", "cypres", "gd_chene", "fv_chene", "fv_saule")):
        return "arbre"
    if c.startswith(("fe1", "buisson")):
        return "arbuste"
    if c.startswith("palmetto"):
        return "fougere"
    if c.startswith(("roseaux", "iris", "gazon", "celandine", "fv_gazon", "fv_herbe", "fv_fleurs", "fv_lentilles", "fv_chaume", "nenuphar", "jacinthes")):
        return "herbe"
    if c.startswith("loin"):
        return "loin"
    if "nu" in c.split("_") or "chandelle" in c:
        return "nu"
    if "arbuste" in c:
        return "arbuste"
    if c.startswith(("sapin", "pin", "feuillu", "jeune")):
        return "arbre"
    if c.startswith(("fougere", "litiere")):
        return "fougere"
    if c.startswith(("herbe", "touffe", "jonc", "fleurs", "feuilles", "branches", "champignon")):
        return "herbe"
    if c.startswith("paroi"):
        return "paroi"
    if c.startswith(("roc", "parm", "bloc")):
        return "roc"
    if c.startswith(("caillou", "galet")):
        return "caillou"
    if c.startswith(("tronc", "souche", "racine")):
        return "bois"
    return "bati"


def couleur_image(chemin):
    """Couleur moyenne (linéaire) d'une image."""
    if chemin not in _COULEURS:
        from PIL import Image
        try:
            im = Image.open(chemin)
            im.draft("RGB", (128, 128))
            a = np.asarray(im.convert("RGB").resize((48, 48)), np.float32) / 255.0
            _COULEURS[chemin] = (a ** 2.2).reshape(-1, 3).mean(0)
        except OSError:
            _COULEURS[chemin] = np.array((0.12, 0.10, 0.07), np.float32)
    return _COULEURS[chemin]


def texture_reduite(chemin, cote):
    """L'image réduite, retournée (rang 0 = v = 0, comme l'attend une texture de données), en JPEG."""
    from PIL import Image
    im = Image.open(chemin)
    im.draft("RGB", (cote, cote))
    im = im.convert("RGB").resize((cote, cote), Image.LANCZOS).transpose(Image.FLIP_TOP_BOTTOM)
    b = io.BytesIO()
    im.save(b, "JPEG", quality=88)
    return b.getvalue()


def matiere(nom, table, couche_):
    """(genre, facteur de couleur, paramètre 0..255, la couleur de sommet compte, couche de texture, échelle des UV)."""
    n = nom.split(".")[0]
    q = table.get(n) or table.get(n[3:] if n.startswith("UE_") else n, {})
    couche = lambda im_: couche_(im_, q.get("im", {}).get("N"))
    g = q.get("genre", "")
    teinte = np.array(q.get("teinte", (1, 1, 1)), np.float32)
    im = q.get("im", {}).get("C")
    im = im if im and Path(im).exists() else None
    base = teinte if im else np.array((0.14, 0.11, 0.07), np.float32)
    if g == "feuillage":
        return 1, np.ones(3), {"erable": 0, "bouleau": 1, "chene": 2}.get(q.get("espece"), 0), True, SANS_TEXTURE, 1.0
    if g == "aiguille":
        return 2, couleur_image(im) * teinte if im else base, 0, False, SANS_TEXTURE, 1.0
    if g in ("fougere", "buisson", "plante"):
        return 3, base, 0, False, couche(im), 1.0
    if g == "herbe":
        return 4, np.ones(3), 0, True, SANS_TEXTURE, 1.0
    if g == "loin":
        return 5, np.ones(3), {"feuillu": 0, "sapin": 1, "nu": 2}.get(q.get("espece"), 0), True, SANS_TEXTURE, 1.0
    if g == "morte":
        return 6, np.ones(3) * q.get("clair", 1.0), 0, True, SANS_TEXTURE, 1.0
    if g == "flamme" or q.get("emis", 0) > 1:
        return 7, np.array(q.get("c", (1.0, 0.45, 0.1)), np.float32), 0, False, SANS_TEXTURE, 1.0
    # ateliers du bayou et du fleuve : feuilles et cannes en deux couleurs (mêlées par triangle, voir triangles())
    if g in ("feuille", "canne"):
        a, b = np.array(q.get("clair", (0.06, 0.1, 0.03)), np.float32), np.array(q.get("sombre", (0.1, 0.13, 0.04)), np.float32)
        return 2, np.stack([a, b]), 1, False, SANS_TEXTURE, 1.0
    if g == "vert":          # zones naturelles : feuilles et aiguilles à la couleur du sommet, sans les teintes d'automne des Monts
        return 2, np.ones(3), 1, True, SANS_TEXTURE, 1.0
    if g == "col":
        return 0, np.ones(3), 0, True, SANS_TEXTURE, 1.0
    if g == "route":
        a = RACINE / "assets" / "textures" / "aerial_asphalt_01"
        if (a / "diff.jpg").exists():          # bitume et coquilles : le grain d'une chaussée
            return 0, np.array((1.7, 1.45, 1.15), np.float32), 0, False, couche_(str(a / "diff.jpg"), str(a / "nor.jpg")), 0.25
        return 0, np.array((0.19, 0.165, 0.13), np.float32), 0, False, SANS_TEXTURE, 1.0
    if g == "verre":
        return 8, np.array((0.03, 0.04, 0.05)), 0, False, SANS_TEXTURE, 1.0
    if g == "vitre":
        return 8, np.array((0.03, 0.04, 0.05)), 0, False, SANS_TEXTURE, 1.0
    if g == "uni":
        return 0, np.array(q.get("c", (0.2, 0.2, 0.2)), np.float32), 0, True, SANS_TEXTURE, 1.0
    return 0, base, int(np.clip(q.get("mousse", 0.0), 0, 1) * 255), True, couche(im), float(q.get("zoom", 1.0))


def _uniques(cles):
    """Indices de regroupement de lignes entières."""
    v = np.ascontiguousarray(cles).view(np.dtype((np.void, cles.dtype.itemsize * cles.shape[1]))).ravel()
    _, premier, inverse = np.unique(v, return_index=True, return_inverse=True)
    return premier, inverse.ravel()


def _part(T, sel):
    return {k: v[sel] for k, v in T.items()}


def grappe(T, pas, uv=False):
    """Décimation par regroupement des sommets sur une grille de `pas` mètres."""
    P = T["P"].reshape(-1, 3)
    id_ = np.repeat(T["g"] * 65536 + T["tex"] * 256 + T["par"], 3)
    # les parties texturées ne se fondent qu'entre sommets voisins aussi sur l'image (sinon le motif se tord en zigzags)
    tx = np.repeat(uv & (T["tex"] != SANS_TEXTURE) & (T["g"] == 0), 3)
    case_uv = np.where(tx[:, None], np.floor(T["U"].reshape(-1, 2) * 8).astype(np.int32), 0)
    cles = np.concatenate([np.floor(P / pas).astype(np.int32), id_[:, None].astype(np.int32), case_uv], 1)
    premier, inv = _uniques(cles)
    nv = len(premier)
    nb = np.bincount(inv, minlength=nv)[:, None]
    moy = lambda x, k: np.stack([np.bincount(inv, x.reshape(-1, k)[:, i], nv) for i in range(k)], 1) / nb
    V, C, N = moy(T["P"], 3), moy(T["C"], 3), moy(T["N"], 3)
    N /= np.linalg.norm(N, axis=1)[:, None] + 1e-9
    U = moy(T["U"], 2)
    U[~tx[premier]] = T["U"].reshape(-1, 2)[premier][~tx[premier]]
    F = inv.reshape(-1, 3)
    bon = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])
    idx = np.flatnonzero(bon)
    if len(idx):
        u, _ = _uniques(np.sort(F[idx], 1).astype(np.int32))
        idx = idx[u]
    F = F[idx]
    return dict(P=V[F].astype(np.float32), N=N[F].astype(np.float32), C=C[F].astype(np.float32), U=U[F].astype(np.float32),
                g=T["g"][idx], par=T["par"][idx], tex=T["tex"][idx])


def decime(T, budget, uv=False):
    if len(T["P"]) <= budget:
        return T
    ext = np.ptp(T["P"].reshape(-1, 3), axis=0).max()
    bas, haut = ext / 3000.0, ext / 3.0
    mieux = None
    for _ in range(10):
        pas = (bas * haut) ** 0.5
        q = grappe(T, pas, uv)
        if len(q["P"]) > budget:
            bas = pas
        else:
            haut, mieux = pas, q
    return mieux if mieux is not None else grappe(T, haut, uv)


class Feuillage:
    """Les feuilles ou aiguilles d'un arbre, groupées en rameaux."""

    def __init__(s, T):
        s.T = T
        P = T["P"]
        n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
        s.aire = 0.5 * np.linalg.norm(n, axis=1) + 1e-9
        s.nf = n / (2 * s.aire[:, None])
        s.c = P.mean(1)
        s.col = T["C"].mean(1)
        s.centre = np.array((0.0, 0.0, float(np.percentile(s.c[:, 2], 45))))

    def groupes(s, K):
        """Environ K cases occupées : numéro de groupe de chaque triangle, côté de la case."""
        bas, haut = 0.05, 6.0
        for _ in range(12):
            pas = (bas * haut) ** 0.5
            _, inv = _uniques(np.floor(s.c / pas).astype(np.int32))
            if inv.max() + 1 > K:
                bas = pas
            else:
                haut = pas
        _, inv = _uniques(np.floor(s.c / haut).astype(np.int32))
        return inv, haut

    def axes(s, inv, pas):
        """Pour chaque groupe : centre, repère propre (du plus étalé au plus mince), demi-tailles."""
        n = inv.max() + 1
        W = np.bincount(inv, s.aire, n)
        C = np.stack([np.bincount(inv, s.c[:, k] * s.aire, n) for k in range(3)], 1) / W[:, None]
        d = s.c - C[inv]
        M = np.zeros((n, 3, 3))
        for i in range(3):
            for j in range(i, 3):
                M[:, i, j] = M[:, j, i] = np.bincount(inv, d[:, i] * d[:, j] * s.aire, n) / W
        val, vec = np.linalg.eigh(M + np.eye(3) * 1e-7)
        E = vec[:, :, ::-1].transpose(0, 2, 1)          # lignes : grand, moyen, mince
        demi = np.clip(1.75 * np.sqrt(np.maximum(val[:, ::-1], 0)), pas * 0.42, pas * 1.05)
        return C, E, demi, W

    def cartes(s, K, rng):
        inv, pas = s.groupes(K)
        C, E, demi, W = s.axes(inv, pas)
        n = len(C)
        col = np.stack([np.bincount(inv, s.col[:, k] * s.aire, n) for k in range(3)], 1) / W[:, None]
        rad = C - s.centre
        rad /= np.linalg.norm(rad, axis=1)[:, None] + 1e-9
        no = rad + (0, 0, 0.45)
        no /= np.linalg.norm(no, axis=1)[:, None]
        g = int(np.bincount(s.T["g"]).argmax())
        par = int(np.bincount(s.T["par"]).argmax())
        P, U = [], []
        coins = np.array(((-1, -1), (1, -1), (1, 1), (-1, 1)), float)
        for k, (a, b) in enumerate(((0, 1), (0, 2))):
            h1 = demi[:, a] * 1.12
            h2 = np.maximum(demi[:, b], demi[:, 1] * 0.8) * 1.12
            V = C[:, None, :] + E[:, None, a, :] * (coins[None, :, 0:1] * h1[:, None, None]) + E[:, None, b, :] * (coins[None, :, 1:2] * h2[:, None, None])
            tuile = rng.integers(0, 16, n)
            uv = (np.stack([tuile % 4, tuile // 4], 1)[:, None, :] + 0.02 + 0.96 * (coins[None] + 1) / 2) / 4.0
            P.append(np.concatenate([V[:, [0, 1, 2]], V[:, [0, 2, 3]]]))
            U.append(np.concatenate([uv[:, [0, 1, 2]], uv[:, [0, 2, 3]]]))
        P, U = np.concatenate(P), np.concatenate(U)
        rep = lambda x: np.tile(x, (4,) + (1,) * (x.ndim - 1))
        m = len(P)
        return dict(P=P.astype(np.float32), U=U.astype(np.float32), N=np.repeat(rep(no)[:, None], 3, 1).astype(np.float32),
                    C=np.repeat(rep(col)[:, None], 3, 1).astype(np.float32), g=np.full(m, g), par=np.full(m, par), tex=np.full(m, SANS_TEXTURE))

    def atlas(s, K, rng):
        """16 rameaux du modèle vus à plat, en 1024x1024 : rouge = modelé de chaque feuille, vert = nuance de la feuille, alpha = découpe."""
        from PIL import Image, ImageDraw
        inv, pas = s.groupes(K)
        C, E, demi, _ = s.axes(inv, pas)
        nb = np.bincount(inv)
        bons = np.flatnonzero(nb >= np.percentile(nb, 55))
        choix = rng.choice(bons, 16, replace=len(bons) < 16)
        cote = 512
        aiguilles = int(np.bincount(s.T["g"]).argmax()) == 2 and int(np.bincount(s.T["par"]).argmax()) == 0
        planche = Image.new("RGBA", (1024, 1024), (158, 128, 128, 0))
        for t, k in enumerate(choix):
            sel = np.flatnonzero(inv == k)
            if len(sel) > 5000:
                sel = rng.choice(sel, 5000, replace=False)
            V = s.T["P"][sel] - C[k]
            x, y, z = V @ E[k, 0], V @ E[k, 1], V @ E[k, 2]
            h1, h2 = demi[k, 0] * 1.12, demi[k, 1] * 1.12
            X = (x / h1 * 0.5 + 0.5) * cote
            Y = (0.5 - y / h2 * 0.5) * cote
            # les bords de la case sont adoucis : on écarte ce qui sortirait d'un ovale, pour que la carte n'ait pas de bord droit
            dans = ((x / h1) ** 2 + (y / h2) ** 2).mean(1) < 1.0 + 0.25 * rng.random(len(sel))
            # une « feuille » : les triangles voisins (grille de 5 cm) partagent leur nuance
            case = np.floor(s.c[sel] / 0.05).astype(np.int64)
            alea = ((case[:, 0] * 73856093) ^ (case[:, 1] * 19349663) ^ (case[:, 2] * 83492791)) % 1000 / 999.0
            alea2 = (alea * 7.31) % 1.0
            vif = np.abs(s.nf[sel] @ E[k, 2])
            gris = np.clip(105 + 55 * vif + 95 * (alea2 - 0.5) + 38 * np.clip(z.mean(1) / (demi[k, 2] + 0.05), -1, 1) + 30, 40, 250)
            ordre = np.argsort(z.mean(1))
            # on éclaircit les rameaux trop pleins : sans jours entre les feuilles, la carte fait une tache
            garde = 1.0
            for essai in range(3):
                im = Image.new("RGB", (cote, cote), (158, 128, 128))
                al = Image.new("L", (cote, cote), 0)
                di, da = ImageDraw.Draw(im), ImageDraw.Draw(al)
                for i in ordre:
                    if not dans[i] or (not aiguilles and alea[i] > garde):
                        continue
                    pts = [(float(X[i, j]), float(Y[i, j])) for j in range(3)]
                    g, n_ = int(gris[i]), int(alea[i] * 255)
                    di.polygon(pts, fill=(g, n_, 128), outline=(int(g * 0.72), n_, 128))
                    da.polygon(pts, fill=255, outline=255 if aiguilles else None)
                plein = np.asarray(al, np.float32).mean() / 255.0
                plafond, vise = (0.74, 0.64) if int(np.bincount(s.T["g"]).argmax()) == 2 else (0.56, 0.46)
                if aiguilles or plein < plafond:
                    break
                garde *= max(0.4, vise / plein)
            im, al = im.resize((256, 256), Image.LANCZOS), al.resize((256, 256), Image.LANCZOS)
            im.putalpha(al)
            planche.paste(im, ((t % 4) * 256, (3 - t // 4) * 256))
        b = io.BytesIO()
        planche.save(b, "PNG", compress_level=4)
        return b.getvalue()


def triangles(chemin, table, couche):
    d = fbx.lit(chemin)
    n = len(d["P"])
    g, par, tex = np.zeros(n, np.int64), np.zeros(n, np.int64), np.full(n, SANS_TEXTURE, np.int64)
    C, U = d["C"].copy(), d["U"].copy()
    for i, nom in enumerate(d["noms"]):
        sel = d["mat"] == i
        if not sel.any():
            continue
        genre, facteur, p, sommet, t, zoom = matiere(nom, table, couche)
        g[sel], par[sel], tex[sel] = genre, p, t
        facteur = np.asarray(facteur, np.float32)
        if facteur.ndim == 2:          # deux couleurs : chaque petit groupe de triangles (10 cm) prend sa nuance entre les deux
            case = np.floor(d["P"][sel].mean(1) / 0.1).astype(np.int64)
            r = (((case[:, 0] * 73856093) ^ (case[:, 1] * 19349663) ^ (case[:, 2] * 83492791)) % 1000 / 999.0).astype(np.float32)
            C[sel] = (facteur[0] + r[:, None] * (facteur[1] - facteur[0]))[:, None, :]
        else:
            C[sel] = (C[sel] if sommet else 1.0) * facteur
        U[sel] *= zoom
        if genre == 3:          # plante : la couleur de sommet R à 0 dit « roussie »
            par[sel] = np.clip(d["C"][sel][:, :, 0].mean(1) * 255, 0, 255).astype(np.int64)
    T = dict(P=d["P"], N=d["N"], C=C, U=U, g=g, par=par, tex=tex)
    bon = np.isfinite(T["P"]).all((1, 2)) & np.isfinite(T["U"]).all((1, 2))          # un sommet « pas un nombre » ferait tout disparaître
    if not bon.all():
        print(f"[modeles] {Path(chemin).name} : {int((~bon).sum())} triangles aux coordonnées invalides écartés", flush=True)
        T = _part(T, bon)
    T["N"] = np.nan_to_num(T["N"])
    return T


def eclaircit(T, budget, rng):
    """Brins, feuilles et pétales ne se décimentent pas : on en garde une partie, entiers, un peu agrandis pour couvrir autant."""
    nt = len(T["P"])
    if nt <= budget:
        return T
    _, v = np.unique(np.round(T["P"].reshape(-1, 3) * 5000).astype(np.int64), axis=0, return_inverse=True)
    v = v.reshape(-1, 3)
    parent = np.arange(v.max() + 1)
    while True:          # pièces d'un seul tenant : la plus petite étiquette gagne de proche en proche
        m = parent[v].min(1)
        avant = parent.copy()
        for k in range(3):
            np.minimum.at(parent, v[:, k], m)
        parent = parent[parent]
        if (parent == avant).all():
            break
    _, piece = np.unique(parent[v[:, 0]], return_inverse=True)
    n = np.bincount(piece)
    aire = np.bincount(piece, np.linalg.norm(np.cross(T["P"][:, 1] - T["P"][:, 0], T["P"][:, 2] - T["P"][:, 0]), axis=1))
    ordre = np.argsort(-np.log(rng.random(len(n)) + 1e-12) / (aire / n + 1e-12))          # au hasard, les grandes pièces peu coûteuses d'abord
    pris = np.zeros(len(n), bool)
    pris[ordre[np.cumsum(n[ordre]) <= budget]] = True
    if not pris.any():
        return decime(T, budget)
    sel = pris[piece]
    q = {k: x[sel].copy() for k, x in T.items()}
    k = min(1.7, (aire.sum() / max(aire[pris].sum(), 1e-9)) ** 0.5)
    p = piece[sel]
    c = np.stack([np.bincount(p, q["P"][..., a].mean(1), len(n)) / np.maximum(np.bincount(p, minlength=len(n)), 1) for a in range(3)], 1)[p][:, None]
    q["P"] = (c + (q["P"] - c) * np.array([k, k, 1.0])).astype(np.float32)
    return q


def touffe(T, n, rng):
    """Au loin, une canne n'est plus qu'une gerbe de lames : n triangles de la hauteur et de la couleur moyennes de la plante."""
    P = T["P"].reshape(-1, 3)
    haut, rayon = float(P[:, 2].max()), float(np.percentile(np.hypot(P[:, 0], P[:, 1]), 80))
    a = rng.random(n) * 6.283
    pied = np.stack([np.cos(a), np.sin(a), np.zeros(n)], 1) * (rayon * 0.35 * rng.random(n))[:, None]
    cote = np.stack([-np.sin(a), np.cos(a), np.zeros(n)], 1) * (0.10 + 0.08 * rng.random(n))[:, None]
    tete = pied + np.stack([np.cos(a) * rayon * 0.5, np.sin(a) * rayon * 0.5, haut * (0.7 + 0.3 * rng.random(n))], 1)
    V = np.stack([pied - cote, pied + cote, tete], 1).astype(np.float32)
    col = T["C"].reshape(-1, 3).mean(0)
    C = np.broadcast_to(col, (n, 3, 3)) * (0.8 + 0.4 * rng.random(n))[:, None, None]
    N = np.broadcast_to(np.stack([np.cos(a), np.sin(a), np.full(n, 1.2)], 1)[:, None], (n, 3, 3)) / 1.56
    return dict(P=V, N=N.astype(np.float32), C=C.astype(np.float32), U=np.zeros((n, 3, 2), np.float32),
                g=np.full(n, 2), par=np.ones(n, np.int64), tex=np.full(n, SANS_TEXTURE))


def emballe(T):
    """Triangles -> (octets, nv, ni). Passe au repère de three (x, z, -y)."""
    P = T["P"].reshape(-1, 3)
    P = np.stack([P[:, 0], P[:, 2], -P[:, 1]], 1).astype(np.float32)
    N = T["N"].reshape(-1, 3)
    N = np.stack([N[:, 0], N[:, 2], -N[:, 1]], 1)
    no = np.zeros((len(P), 4), np.int8)
    no[:, :3] = np.clip(N * 127, -127, 127)
    cg = np.zeros((len(P), 4), np.uint8)
    cg[:, :3] = np.clip(np.sqrt(np.clip(T["C"].reshape(-1, 3), 0, 4) / 4.0) * 255, 0, 255)          # facteurs jusqu'à 4 (teintes)
    cg[:, 3] = np.repeat(T["g"], 3)
    pa = np.zeros((len(P), 4), np.uint8)
    pa[:, 0], pa[:, 1] = np.repeat(T["par"], 3), np.repeat(T["tex"], 3)
    U = T["U"].reshape(-1, 2).astype(np.float32)
    cles = np.concatenate([np.round(P * 2000).astype(np.int32), np.round(U * 2048).astype(np.int32), (no[:, :3] // 8).astype(np.int32),
                           cg.astype(np.int32), pa[:, :2].astype(np.int32)], 1)
    premier, inv = _uniques(cles)
    bloc = P[premier].tobytes() + U[premier].tobytes() + no[premier].tobytes() + cg[premier].tobytes() + pa[premier].tobytes() + inv.astype(np.uint32).tobytes()
    return bloc, len(premier), len(inv)


def cherche(nom, dossiers):
    """Le FBX le plus récent de ce nom (les modèles sont en repère local : n'importe quelle passe convient)."""
    f = [d / f"{nom}.fbx" for d in dossiers]
    f = [p for p in f if p.exists()]
    return max(f, key=lambda p: p.stat().st_mtime_ns) if f else None


def table_matieres(dossiers):
    T = {}
    f = [p for d in dossiers for p in d.glob("matieres*.json")]
    for p in sorted(set(f), key=lambda p: p.stat().st_mtime_ns):
        try:
            T.update(json.loads(p.read_text(encoding="utf-8"))["matieres"])
        except (ValueError, KeyError, OSError):
            pass
    return T


class Modeles:
    """nom -> entrée du manifeste. `depot(octets)` range un bloc et rend son empreinte ; `existe(h)` dit s'il est encore là."""

    def __init__(s, cache, dossiers, depot, existe, tables):
        s.f = Path(cache)
        s.dossiers, s.depot, s.existe, s.tables = dossiers, depot, existe, tables
        try:
            d = json.loads(s.f.read_text(encoding="utf-8"))
            assert d["version"] == VERSION
        except (OSError, ValueError, KeyError, AssertionError):
            d = dict(version=VERSION, modeles={}, textures=[])
        s.cache, s.textures = d["modeles"], d["textures"]          # textures : [[chemin, empreinte]], l'ordre fait la couche
        s.change = False
        s.table = None

    def couche(s, chemin, normale=None):
        """Couche d'une texture (couleur, et sa carte de normales) dans les deux piles de la page."""
        if not chemin:
            return SANS_TEXTURE
        normale = normale if normale and Path(normale).exists() else None
        for i, q in enumerate(s.textures):
            if q[0] == chemin:
                if not s.existe(q[1]):
                    q[1] = s.depot(texture_reduite(chemin, 512))
                return i
        if len(s.textures) >= SANS_TEXTURE:
            return SANS_TEXTURE
        s.textures.append([chemin, s.depot(texture_reduite(chemin, 512)), s.depot(texture_reduite(normale, 512)) if normale else None])
        s.change = True
        return len(s.textures) - 1

    def cle(s, nom):
        f = cherche(nom, s.dossiers())
        if f is None:
            return None, None
        st = f.stat()
        return f, f"{f}:{st.st_mtime_ns}:{st.st_size}"

    def en_cache(s, nom):
        f, cle = s.cle(nom)
        q = s.cache.get(nom)
        if f is None:
            return None
        return q if q and q["cle"] == cle and s.existe(q["h"]) and (not q["atlas"] or s.existe(q["atlas"])) else None

    def donne(s, nom):
        q = s.en_cache(nom)
        if q:
            return q
        f, cle = s.cle(nom)
        if f is None:
            return None
        if s.table is None:
            s.table = table_matieres(s.tables)
        T = triangles(f, s.table, s.couche)
        if not len(T["P"]):
            return None
        cl = classe(nom)
        mince = nom.startswith("nat_") and cl in ("herbe", "arbuste", "fougere")
        rng = np.random.default_rng(7)
        P = T["P"].reshape(-1, 3)
        haut, rayon = float(P[:, 2].max()), float(np.hypot(P[:, 0], P[:, 1]).max())
        atlas = None
        niveaux = []          # (solide, cartes)
        feu = np.isin(T["g"], (1, 2, 3))
        if mince:          # entier de près, puis de moins en moins de brins
            K = {"herbe": (4000, 420, 70), "fougere": (4000, 700, 160), "arbuste": (9000, 1600)}[cl]
            niveaux += [(eclaircit(T, k, rng), None) for k in K]
        elif cl in ("arbre", "arbuste", "geant") and feu.sum() > 2000:
            Tf = _part(T, feu)
            for t_ in np.unique(Tf["tex"]):
                if t_ != SANS_TEXTURE:
                    sel = (Tf["tex"] == t_) & (Tf["g"] == 3)
                    Tf["C"][sel] = Tf["C"][sel] * couleur_image(s.textures[int(t_)][0])
            F, B = Feuillage(Tf), _part(T, ~feu)
            # feuillus des autres ateliers (genre 2 avec leur couleur) : des rameaux ajourés comme des feuilles, pas des aiguilles pleines
            K, bois = ((2300, 260), (3200, 520)) if cl == "arbre" else ((220, 36), (500, 90))
            if cl == "geant":          # des troncs de 5 à 8 m vus de près
                K, bois = (3600, 420), (26000, 3000)
            if cl == "arbre" and len(B["P"]) > 100000:          # chênes verts : les grosses branches font l'arbre
                bois = (16000, 1800)
            atlas = s.depot(F.atlas(K[0], rng))
            for k, b in zip(K, bois):
                niveaux.append((decime(B, b) if len(B["P"]) else None, F.cartes(k, rng)))
        elif cl == "loin":
            niveaux.append((T, None))
        elif cl == "canne":
            # des feuilles minces ne se décimentent pas : entière de près, puis des gerbes de lames
            niveaux += [(decime(T, 11000), None), (touffe(T, 70, rng), None), (touffe(T, 10, rng), None)]
        else:
            budgets = {"interieur": (3000, 700), "billon": (400, 80), "fixe": (500000,), "arbre": (5000, 800), "geant": (26000, 3000), "arbuste": (1500, 300), "nu": (6000, 1000), "fougere": (2600, 420), "herbe": (460, 100), "paroi": (20000, 4000),
                       "roc": (5000, 700), "caillou": (260, 60), "bois": (2400, 400), "bati": (220000, 40000)}[cl]
            if cl == "herbe" and int(np.bincount(T["par"][T["g"] == 2], minlength=2)[1]) > 0:
                budgets = (3000, 320)
            for b in budgets:
                niveaux.append((decime(T, b, cl in ("paroi", "roc")), None))
                T_ = niveaux[-1][0]
        if cl in ("arbre", "nu"):          # au loin : les arbres lointains du jeu, mis à la taille de l'espèce
            loin = cherche("mt_loin_nu" if cl == "nu" else "mt_loin_sapin_a" if ("sapin" in nom or "pin" in nom) else "mt_loin_feuillu_a", s.dossiers())
            if loin:
                L = triangles(loin, s.table, s.couche)
                Q = L["P"].reshape(-1, 3)
                k = np.array((rayon / max(np.hypot(Q[:, 0], Q[:, 1]).max(), 0.1),) * 2 + (haut / max(Q[:, 2].max(), 0.1),))
                L["P"] = (L["P"] * k).astype(np.float32)
                niveaux.append((L, None))
        elif cl in ("paroi", "roc", "bati"):
            niveaux.append((decime(niveaux[-1][0], {"paroi": 700, "roc": 150, "bati": 5000}[cl]), None))
        bloc, desc = b"", []
        for parts in niveaux:
            d = {}
            for cle_, q in zip(("solide", "cartes"), parts):
                if q is None or not len(q["P"]):
                    continue
                b, nv, ni = emballe(q)
                d[cle_] = dict(o=len(bloc), nv=nv, ni=ni)
                bloc += b
            desc.append(d)
        q = dict(cle=cle, h=s.depot(bloc), niveaux=desc, atlas=atlas, classe=cl, dist=list(DISTANCES[cl]), rayon=round(rayon, 3), haut=round(haut, 3))
        s.cache[nom] = q
        s.change = True
        return q

    def enregistre(s):
        if s.change:
            s.f.write_text(json.dumps(dict(version=VERSION, modeles=s.cache, textures=s.textures)), encoding="utf-8")
            s.change = False
