"""Socle de la grande carte : out/carte/monde.npz + monde.json + fiches -> out/carte/socle/, un dossier par bloc de 500 m.

    python tools/socle_export.py [--a-blanc] [--fiches f.json|dossier ...] [--sortie dossier] [--apercu V21,V22]

Par bloc (nom de tools/carte_blocs.py) : terrain.npz (altitudes en cm tous les 2 m, 10 m pour le décor ; 9 poids de sol ; teinte),
eau.npz (niveau de l'eau tous les 10 m), poses.json (bâti, plantes, ouvrages, objets, véhicules), limites.json, lignes.json.
manifeste.json garde une empreinte par partie : un fichier n'est réécrit que si elle change.

Tout se calcule en coordonnées de la carte à partir de champs continus : deux blocs voisins ont le même bord.
Le terrain est retouché ici d'après les données (replats sous les bâtiments, chaussées, chemins, abords du Vieux Carré).

Ajouter un hameau : une fiche au format des villages de monde/zones/*/lieux.json, dans l'un d'eux ou dans monde/commun/fiches/.
Une fiche absente de monde.json est posée ici (mêmes règles que tools/carte_villages.py, graine propre à la fiche),
sans rejouer tools/carte_monde.py : seuls les blocs touchés changent.
"""
import hashlib
import json
import math
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "tools"))
import carte_blocs  # noqa: E402
import carte_villages  # noqa: E402
import catalogue_modeles as cm  # noqa: E402
import socle_vie  # noqa: E402
import socle_voie  # noqa: E402
from carte_bruit import fbm, lisse  # noqa: E402
import relief_fin  # noqa: E402
from commun import catalogue, donnees  # noqa: E402

CARTE = RACINE / "out" / "carte"
SORTIE = CARTE / "socle"
VERSION = 1
B = carte_blocs.TAILLE
FLOTTANTS = ("nenuphar", "barque")
COUCHES = ["herbe", "litiere", "terre", "roche", "sable", "vase", "neige", "culture", "pave"]
T0 = time.time()


def note(s):
    print("[%6.1f s] %s" % (time.time() - T0, s), flush=True)


def empreinte(*morceaux):
    e = hashlib.sha1(str(VERSION).encode())
    for m in morceaux:
        if isinstance(m, np.ndarray):
            e.update(str((m.shape, m.dtype.str)).encode())
            e.update(np.ascontiguousarray(m).tobytes())
        elif isinstance(m, (bytes, bytearray)):
            e.update(m)
        else:
            e.update(json.dumps(m, sort_keys=True, ensure_ascii=False).encode())
    return e.hexdigest()[:20]


def resserre(p, pas):
    """Ligne (n, 2 ou 3) rééchantillonnée tous les « pas » mètres."""
    p = np.asarray(p, float)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1))])
    if s[-1] <= 0:
        return p
    t = np.append(np.arange(0, s[-1], pas), s[-1])
    return np.column_stack([np.interp(t, s, p[:, k]) for k in range(p.shape[1])])


def rect_masque(X, Y, x, y, ang, lx, ly, fondu):
    """1 dans le rectangle tourné, puis fondu."""
    ca, sa = math.cos(ang), math.sin(ang)
    u = (X - x) * ca + (Y - y) * sa
    v = -(X - x) * sa + (Y - y) * ca
    d = np.hypot(np.maximum(np.abs(u) - lx / 2, 0), np.maximum(np.abs(v) - ly / 2, 0))
    return lisse(fondu, 0.0, d)


class Socle:
    RIVE_M = 9.0                                                                # largeur de la berge en pente, de chaque côté de l'eau

    def __init__(s, fiches=(), carte=CARTE):
        s.cfg = donnees.socle()
        s.monde = json.loads((Path(carte) / "monde.json").read_text(encoding="utf-8"))
        z = np.load(Path(carte) / "monde.npz")
        s.h, s.eau, s.genre = z["h"], z["eau"], z["genre"]
        s.genre_pres = s.genre[tuple(ndi.distance_transform_edt(s.genre == 0, return_distances=False, return_indices=True))]
        s.sol_rgb, s.milieu, s.neige = z["sol"], z["milieu"], z["neige"]
        s.fin = z["fin"].astype(np.float32) / 255 if "fin" in z.files else None
        s.veg, s.bati = z["veg"].astype(np.float64), z["bati"].astype(np.float64)
        s.X0, s.Y0 = s.monde["boite"][:2]
        s.PAS = s.monde["pas"]
        s.NY, s.NX = s.h.shape
        s.types = {v: k for k, v in s.monde["bati_types"].items()}
        iles = donnees.iles_large()                                           # seulement la marge de la limite : les îles sont dans la carte
        s.bord = iles.get("cadre", {}).get("marge_limite", 100) if iles else 100
        s.villages = donnees.villages()
        s.pois = donnees.points_interet()
        s.catalogue = catalogue.modeles()
        s.voie = socle_voie.charger(carte) if s.monde.get("trains") else None      # la voie détaillée ; une carte d'avant le train garde ses rubans
        s.blocs_voie = s.voie.blocs() if s.voie else {}
        s.formes_voie = b"".join((RACINE / f).read_bytes() for f in ("tools/voie_maillages.py", "tools/voie_geom.py", "tools/voie_gares.py", "tools/voie_gare_ville.py", "monde/commun/voie.json") if (RACINE / f).exists()) if s.voie else b""   # le dessin change : tout est refait
        s._champs()
        s._ville()
        s._zones()
        s._ville_eau()
        s._fiches(fiches)
        s._raccords()
        s._lignes()
        s._bati()
        s._rive_lac()
        s._limites()
        s._objets()
        s.vie = socle_vie.Vie(s)
        note("données prêtes : %d habitants (dont %d enfants, invulnérables), %d groupes de bêtes de ferme" % (
             len(s.vie.gens), sum(g["age"] == "enfant" for g in s.vie.gens), len(s.vie.betes)))

    # ------------------------------------------------------------- champs globaux (grille de 6,4 m)
    def gi(s, x, y):
        return (np.asarray(y) - s.Y0) / s.PAS, (np.asarray(x) - s.X0) / s.PAS

    def _lit(s, champ, x, y, ordre):
        """Valeur d'un champ de la grille aux points (x, y), nombres ou tableaux."""
        i, j = s.gi(x, y)
        i, j = np.broadcast_arrays(i, j)
        v = ndi.map_coordinates(champ, [np.ravel(i), np.ravel(j)], order=ordre, mode="nearest", prefilter=False)
        return v.reshape(i.shape)

    def lin(s, champ, x, y):
        return s._lit(champ, x, y, 1)

    def brut(s, x, y):
        """Terrain de la carte, lissé entre ses points (courbe cubique) : continu partout. Au bord de l'eau, où le relief tombe d'un coup, la
        courbe dépassait (fossé et bourrelet) et finissait en mur : droites entre les points, et berge en pente jusqu'au niveau de l'eau."""
        h, r = s._lit(s.spline, x, y, 3), np.abs(s.lin(s.rive, x, y))
        droit = np.clip((26.0 - r) / 10.0, 0, 1)
        h = h + (s.lin(s.h, x, y) - h) * droit
        if s.fin is not None:                                  # bosses et bancs de roche (tools/relief_fin.py), nuls près de l'eau et des ouvrages
            h = h + relief_fin.ajout(x, y, h, s.lin(s.fin, x, y), s.lin(s.pente, x, y))
        niv, k = s.lin(s.niveau, x, y), np.clip(r / s.RIVE_M, 0, 1)
        return niv + (h - niv) * np.where(r < s.RIVE_M, k * k * (3 - 2 * k), 1.0)

    def _champs_eau(s):
        mouille = ~np.isnan(s.eau)
        s.mouille = mouille.astype(np.float32)
        d, (ni, nj) = ndi.distance_transform_edt(~mouille, return_indices=True)
        s.niveau = np.nan_to_num(s.eau)[ni, nj].astype(np.float32)          # niveau de l'eau la plus proche
        s.d_eau = (d * s.PAS).astype(np.float32)
        s.d_terre = (ndi.distance_transform_edt(mouille) * s.PAS).astype(np.float32)
        s.rive = np.where(s.mouille > 0.5, s.PAS / 2 - s.d_terre, s.d_eau - s.PAS / 2).astype(np.float32)          # distance à la rive, négative dans l'eau

    def _champs(s):
        s._champs_eau()
        s.spline = ndi.spline_filter(s.h.astype(np.float64), order=3, mode="nearest").astype(np.float32)
        gy, gx = np.gradient(s.h, s.PAS)
        s.pente = np.hypot(gx, gy).astype(np.float32)
        noms = s.monde["milieux"]

        def m(*n):
            return np.isin(s.milieu, [noms.index(k) for k in n]).astype(np.float32)

        rouges = s.neige[:, :, 1].astype(np.float32) / 255.0
        flou = lambda a, k=4: ndi.gaussian_filter(a.astype(np.float32), k)
        s.W = {
            "litiere": flou(m("geants", "monts") * 0.85 + m("fjords", "pins", "mouille") * 0.7 + m("lac") * 0.35),
            "terre": flou(m("ville", "faubourgs") * 0.55 + m("industrie") * 0.8 + m("sec") * 0.55 + m("gorges") * 0.4),
            "roche": flou(m("alpin") * 0.45 + m("gorges") * 0.3 + rouges * 0.35),
            "sable": flou(np.maximum(m("plage"), rouges * 0.65)),
            "vase": flou(np.maximum(m("bayou") * 0.45 + m("delta") * 0.35, lisse(14, 2, s.d_eau) * 0.75)),
            "culture": flou(m("champs"), 1.5),
        }
        s.lim_neige = flou(s.neige[:, :, 0].astype(np.float32) / 255.0 * 4000.0, 2)
        s.teinte = s.sol_rgb.astype(np.float32)

    # ------------------------------------------------------------- Vieux Carré : la carte se plie à la ville
    def _ville(s):
        v = s.cfg["vieux_carre"]
        cx, cy, ang = s.monde["ville"]["cathedrale"]
        s.vc_theta = ang - v["cap_cathedrale_ville_rad"]
        s.vc_c_carte, s.vc_c_ville = np.array((cx, cy)), np.array(v["cathedrale_ville"])

    # ------------------------------------------------------------- zones faites à part (monde/zones/*/zone.json) : la carte se plie à elles
    def _zones(s):
        s.zones = [dict(v, id=k) for k, v in donnees.places().items() if v["actif"]]
        for Z in s.zones:
            if Z.get("sol"):                                    # grille des hauteurs de la zone (cm, pas en cm)
                b = (RACINE / "unreal" / "VieuxCarre" / Z["sol"]).read_bytes()
                nx, ny, pas = np.frombuffer(b, "<i4", 3)
                Z["grille"] = (np.frombuffer(b, "<i2", int(nx) * int(ny), 12).reshape(int(ny), int(nx)).astype(np.float32) / 100.0 * Z.get("sol_echelle", 1), float(pas) / 100.0)
                g, pas = Z["grille"]                            # le plus bas à 2 m à la ronde : le terrain de la carte (2 m) ne perce pas les fosses
                Z["grille_bas"] = (ndi.minimum_filter(g, size=2 * int(round(2.0 / pas)) + 1, mode="nearest"), pas)
        s._zones_eau()

    def local_zone(s, Z, x, y):
        """Points de la carte -> repère du plan de la zone."""
        u, w = s.vers_ville(np.asarray(x, float), np.asarray(y, float))
        c, sn = math.cos(math.radians(Z["cap"])), math.sin(math.radians(Z["cap"]))
        du, dw = u - Z["u"], w - Z["v"]
        return du * c + dw * sn, -du * sn + dw * c

    def sol_zone(s, Z, x, y, grille="grille"):
        """Sol de la zone sous (x, y) ; hors de l'emprise, celui du bord le plus proche."""
        if "grille" not in Z:
            return np.full(np.shape(x), float(Z["z"]))
        a, b = s.local_zone(Z, x, y)
        x0, y0, x1, y1 = Z["emprise"]
        g, pas = Z[grille]
        a, b = np.broadcast_arrays(np.clip(a, x0, x1), np.clip(b, y0, y1))
        h = ndi.map_coordinates(g, [np.ravel(b - y0) / pas, np.ravel(a - x0) / pas], order=1, mode="nearest").reshape(a.shape)   # la grille part du coin de l'emprise
        return Z["z"] + h

    def dessous_zone(s, Z, x, y):
        """Altitude du terrain de la carte sous la zone : un creux sous son sol ; loin du bord, sous le plus bas des environs."""
        h = s.sol_zone(Z, x, y) - s.creux_zone(Z, x, y)
        if "grille" not in Z:
            return h
        a, b = s.local_zone(Z, x, y)
        x0, y0, x1, y1 = Z["emprise"]
        loin = np.minimum(np.minimum(a - x0, x1 - a), np.minimum(b - y0, y1 - b)) > 2.0
        return np.where(loin, s.sol_zone(Z, x, y, "grille_bas") - s.creux_zone(Z, x, y), h)

    def creux_zone(s, Z, x, y):
        """De combien le terrain de la carte passe sous la zone. Zone à relief propre : presque rien au bord (on y passe à pied
        sans marche), le plein creux à 6 m à l'intérieur."""
        if "grille" not in Z:
            return Z["creux"]
        a, b = s.local_zone(Z, x, y)
        x0, y0, x1, y1 = Z["emprise"]
        dedans = np.clip(np.minimum(np.minimum(a - x0, x1 - a), np.minimum(b - y0, y1 - b)) / 6.0, 0, 1)
        return 0.05 + (Z["creux"] - 0.05) * dedans

    def _zones_eau(s):
        """Autour d'une zone qui a ses eaux, celles de la carte rejoignent son niveau, et une bande d'eau prolonge ses bords noyés."""
        change = False
        for Z in s.zones:
            if "grille" not in Z or not Z.get("eau"):
                continue
            X = s.X0 + np.arange(s.NX) * s.PAS
            Y = s.Y0 + np.arange(s.NY) * s.PAS
            X, Y = np.meshgrid(X, Y)
            d = s.dist_zone(Z, X, Y)
            f = d <= Z["fondu"]
            bord = s.sol_zone(Z, X[f], Y[f]) - Z["z"]
            e, df = s.eau[f].copy(), d[f]
            k = np.clip(1.0 - df / Z["fondu"], 0, 1)
            mouille = ~np.isnan(e)
            e[mouille] = e[mouille] * (1 - k[mouille]) + Z["z"] * k[mouille]
            e[~mouille & (bord < -0.05) & (df < 40)] = Z["z"]
            if "grille" in Z:                          # dedans, 2 cm sous la nappe de la zone : les deux ne se disputent pas l'image
                e[(df <= 0) & ~np.isnan(e)] = Z["z"] - 0.02
            s.eau = s.eau.copy()
            s.eau[f] = e
            change = True
        if change:
            s._champs_eau()

    def _ville_eau(s):
        """Tout contre le sol de la ville (niveau 0), l'eau de la carte passe 5 cm dessous : les deux nappes ne se disputent pas l'image."""
        v = s.cfg["vieux_carre"]
        if not v["actif"] or "raccord_sol_m" not in v:
            return
        X, Y = np.meshgrid(s.X0 + np.arange(s.NX) * s.PAS, s.Y0 + np.arange(s.NY) * s.PAS)
        pres = (s.dans_ville(X, Y, marge=2 * s.PAS) | s.dans_ville(X, Y, "emprise_eau")) & ~np.isnan(s.eau)
        if pres.any():
            s.eau = s.eau.copy()
            s.eau[pres] = np.minimum(s.eau[pres], v["raccord_sol_m"])
            s._champs_eau()

    def dist_zone(s, Z, x, y):
        """Distance (m) de points de la carte à l'emprise d'une zone ; 0 dedans."""
        a, b = s.local_zone(Z, x, y)
        x0, y0, x1, y1 = Z["emprise"]
        return np.hypot(np.maximum(np.maximum(x0 - a, a - x1), 0), np.maximum(np.maximum(y0 - b, b - y1), 0))

    def point_zone(s, Z, a, b):
        """Point du plan d'une zone -> coordonnées de la carte."""
        c, sn = math.cos(math.radians(Z["cap"])), math.sin(math.radians(Z["cap"]))
        u, w = Z["u"] + a * c - b * sn, Z["v"] + a * sn + b * c
        ca, sa = math.cos(s.vc_theta), math.sin(s.vc_theta)
        du, dw = u - s.vc_c_ville[0], w - s.vc_c_ville[1]
        return np.array((s.vc_c_carte[0] + ca * du - sa * dw, s.vc_c_carte[1] + sa * du + ca * dw))

    def dans_zones(s, x, y, eau=False, marge=0.0):
        m = np.zeros(np.shape(x), bool)
        for Z in s.zones:
            if not eau or Z.get("eau"):
                m = m | (s.dist_zone(Z, x, y) <= marge)
        return m

    def _raccords(s):
        """Chemins de terre des sorties de chaque zone vers le réseau de la carte."""
        for Z in s.zones:
            for a, b in Z.get("raccords", []):
                s._relier({"xy": s.point_zone(Z, a, b).tolist(), "zone": Z.get("numero", 0)})

    def vers_ville(s, x, y):
        """Coordonnées de la carte -> repère de la ville (et d'Unreal, au signe de y près)."""
        ca, sa = math.cos(-s.vc_theta), math.sin(-s.vc_theta)
        dx, dy = x - s.vc_c_carte[0], y - s.vc_c_carte[1]
        return s.vc_c_ville[0] + ca * dx - sa * dy, s.vc_c_ville[1] + sa * dx + ca * dy

    def dans_ville(s, x, y, cle="emprise_terre", marge=0.0, sol=True):
        """Dans l'emprise de la ville seule. « sol » : à terre, le sol réel (« emprise_sol ») plutôt que l'emprise des façades."""
        u, w = s.vers_ville(np.asarray(x, float), np.asarray(y, float))
        v = s.cfg["vieux_carre"]
        x0, y0, x1, y1 = v.get("emprise_sol", v[cle]) if sol and cle == "emprise_terre" else v[cle]
        return (u > x0 - marge) & (u < x1 + marge) & (w > y0 - marge) & (w < y1 + marge)

    def dans_emprise(s, x, y, cle="emprise_terre", marge=0.0):
        """Dans l'emprise de la ville, ou d'une zone posée (rien de la carte n'y est construit)."""
        zones = s.dans_zones(x, y, cle == "emprise_eau", marge)
        if not s.cfg["vieux_carre"]["actif"]:
            return zones
        ville = s.dans_ville(x, y, cle, marge)
        v = s.cfg["vieux_carre"]
        if cle == "emprise_terre" and "emprise_sol" in v:      # devant le quai, la rive de la carte est noyée : rien n'y est planté
            u, w = s.vers_ville(np.asarray(x, float), np.asarray(y, float))
            x0, y0, x1, y1 = v["emprise_sol"]
            ville = ville | (s.dans_ville(x, y, "emprise_eau") & (np.hypot(np.maximum(np.maximum(x0 - u, u - x1), 0), np.maximum(y0 - w, 0)) < 50.0))
        return ville | zones

    def sol_pose(s, z, x, y):
        """Hauteur où poser un objet : le terrain de la carte, avec les remblais, tranchées et replats de la voie, puis le raccord aux quartiers."""
        if s.voie:
            x_, y_ = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(y, float))
            z_ = np.array(np.broadcast_to(np.asarray(z, float), x_.shape))
            s.pres_voie(0, 0, 0)                               # l'arbre des voies
            k = np.flatnonzero(s.arbre_voie.query(np.column_stack([x_, y_]), distance_upper_bound=90.0)[0] < 90.0)
            if len(k):
                z_[k] = s.voie.modeler(x_[k], y_[k], z_[k])
                z = z_ if np.ndim(x) else float(z_[0])
        return s.abaisse(z, x, y)

    def abaisse(s, z, x, y):
        """Autour du Vieux Carré (au niveau du fleuve, derrière sa levée), tout descend en pente douce vers le sol de la ville."""
        v = s.cfg["vieux_carre"]
        if not v["actif"]:
            return s.abaisse_zones(z, x, y)
        u, w = s.vers_ville(np.asarray(x, float), np.asarray(y, float))
        x0, y0, x1, y1 = v.get("emprise_sol", v["emprise_terre"])
        d = np.hypot(np.maximum(np.maximum(x0 - u, u - x1), 0), np.maximum(np.maximum(y0 - w, w - y1), 0))
        k = lisse(v["fondu_m"], 0.0, d)
        bord = v.get("raccord_sol_m", v["altitude_sol_m"])          # au bord, à fleur du trottoir : on entre en ville à pied
        return s.abaisse_zones(z + (bord - z) * k, x, y)

    def abaisse_zones(s, z, x, y):
        """Autour de chaque zone posée, le terrain de la carte rejoint son sol (un peu dessous, pour passer sous ses maillages)."""
        for Z in s.zones:
            k = lisse(Z["fondu"], 0.0, s.dist_zone(Z, x, y))
            z = z + (s.sol_zone(Z, x, y) - s.creux_zone(Z, x, y) - z) * k
        return z

    # ------------------------------------------------------------- fiches pas encore dans la carte
    def _fiches(s, chemins):
        FORMES = ("cour", "eau", "gare", "rive", "anse", "bayou", "greve", "amphitheatre", "lacet", "etages", "place", "peigne",
                  "carrefour", "rangees", "compagnie", "longs_lots", "cercle", "couronne", "bergerie")      # tools/carte_villages.py
        connus = set(s.monde["villages"])
        neuves = {v["id"]: v for v in s.villages if v["id"] not in connus}
        dossier = donnees.FICHES
        fichiers = sorted(dossier.glob("*.json")) if dossier.exists() else []
        for c in chemins:
            c = Path(c)
            fichiers += sorted(c.glob("*.json")) if c.is_dir() else [c]
        for f in fichiers:
            d = json.loads(f.read_text(encoding="utf-8"))
            for v in d if isinstance(d, list) else [d]:
                if v["id"] not in connus:
                    neuves[v["id"]] = v
        # les villages des îles sont posés par la carte elle-même (tools/carte_iles.py), jamais ici
        s.neuves = [v for v in neuves.values() if not v.get("ile") and v.get("zone") != 18
                    and s.X0 < v["xy"][0] < s.X0 + (s.NX - 1) * s.PAS and s.Y0 < v["xy"][1] < s.Y0 + (s.NY - 1) * s.PAS]
        neuves = {v["id"]: v for v in s.neuves}
        s.plans = {k: dict(p) for k, p in s.monde["villages"].items()}
        s.fiches = {v["id"]: v for v in s.villages}
        s.fiches.update(neuves)
        s.chemins_neufs, s.arbres_neufs, s.bati_neuf = [], [], []
        if not neuves:
            return
        anciens_bati = s.bati.copy()
        for v in s.neuves:
            inconnus = [g for g in v.get("bati", []) if g not in carte_villages.TAILLES]
            if inconnus or not v.get("bati"):
                raise SystemExit("fiche « %s » : « bati » doit lister des types de maisons (%s), pas %s" % (
                    v["id"], ", ".join(carte_villages.TAILLES), ", ".join(inconnus) or "une liste vide"))
        for v in sorted(s.neuves, key=lambda v: v["id"]):              # une par une : chacune ne dépend que de la carte et des précédentes
            with tempfile.TemporaryDirectory() as tmp:
                Path(tmp, "villages.json").write_text(json.dumps([v]), encoding="utf-8")
                Path(tmp, "points_interet.json").write_text(json.dumps(s.pois), encoding="utf-8")
                avant, carte_villages.DONNEES = carte_villages.DONNEES, Path(tmp)
                try:
                    c = type("C", (), {})()
                    c.X0, c.Y0, c.PAS, c.h, c.eau = s.X0, s.Y0, s.PAS, s.h, s.eau
                    c.routes = [np.asarray(l, float)[:, :2] for l in s.monde["routes"]]
                    c.rail = [np.asarray(l, float)[:, :2] for l in s.monde["rail"]]
                    c.rues = [np.asarray(l, float)[:, :2] for l in s.monde["rues"] + s.monde["chemins"] + s.monde["rues_villages"]]
                    c.bati = [tuple(b) for b in anciens_bati]
                    V = carte_villages.Villages(c, s.monde["bati_types"])
                finally:
                    carte_villages.DONNEES = avant
            plan = V.export().get(v["id"])
            if v["forme"] not in FORMES:
                note("fiche « %s » : forme « %s » inconnue, pas de maisons (formes : %s)" % (v["id"], v["forme"], ", ".join(FORMES)))
            if plan is None:
                note("fiche « %s » : rien posé (règles de tools/carte_villages.py)" % v["id"])
                s.neuves = [w for w in s.neuves if w["id"] != v["id"]]
                continue
            s.plans[v["id"]] = plan
            neuf = [b for b in plan["maisons"]] + [p[1:] for p in plan["publics"]]
            if neuf:
                anciens_bati = np.vstack([anciens_bati, np.array(neuf, float)])
                s.bati_neuf += neuf
            s.arbres_neufs += V.arbres
            s._relier(v)
            note("fiche « %s » : %d maisons, %d bâtiments publics, %d champs%s" % (v["id"], len(plan["maisons"]), len(plan["publics"]),
                 len(plan["parcelles"]), ", %d maisons manquent de place" % plan["manque"] if plan.get("manque") else ""))

    def _relier(s, v):
        """Chemin de terre du centre du hameau au réseau le plus proche, par le terrain le plus facile."""
        reseau = [np.asarray(t["pts"], float)[:, :2] for t in s.monde["reseau"]] + [np.asarray(l, float)[:, :2] for l in s.monde["routes"]]
        pts = np.concatenate([resserre(l, 8.0) for l in reseau if len(l) > 1])
        pts = pts[~s.dans_zones(pts[:, 0], pts[:, 1], marge=8.0)]          # pas un tronçon enfoui sous une zone
        c = np.array(v["xy"], float)
        d, k = cKDTree(pts).query(c)
        if d < 45:
            return
        but = pts[k]
        marge, P = 160.0, 8.0
        x0, y0 = np.minimum(c, but) - marge
        x1, y1 = np.maximum(c, but) + marge
        xs, ys = np.arange(x0, x1, P), np.arange(y0, y1, P)
        X, Y = np.meshgrid(xs, ys)
        h = s.brut(X, Y)
        mouille = s.lin(s.mouille, X, Y) > 0.5
        ny, nx = h.shape
        base = np.arange(ny * nx).reshape(ny, nx)
        I, J, W = [], [], []
        for di, dj in ((0, 1), (1, 0), (1, 1), (1, -1), (0, -1), (-1, 0), (-1, -1), (-1, 1)):
            a = base[max(0, -di):ny - max(0, di), max(0, -dj):nx - max(0, dj)].ravel()
            b = base[max(0, di):ny + min(0, di), max(0, dj):nx + min(0, dj)].ravel()
            L = P * math.hypot(di, dj)
            p = np.abs(h.ravel()[b] - h.ravel()[a]) / L
            I.append(a), J.append(b), W.append(L * (1 + (p / 0.12) ** 2) * np.where(mouille.ravel()[b], 60.0, 1.0))
        G = csr_matrix((np.concatenate(W), (np.concatenate(I), np.concatenate(J))), shape=(ny * nx,) * 2)
        noeud = lambda p: int(np.clip(round((p[1] - y0) / P), 0, ny - 1)) * nx + int(np.clip(round((p[0] - x0) / P), 0, nx - 1))
        a, b = noeud(c), noeud(but)
        _, pred = dijkstra(G, indices=a, return_predecessors=True)
        tr = [b]
        while tr[-1] != a and pred[tr[-1]] >= 0:
            tr.append(pred[tr[-1]])
        l = np.array([(xs[q % nx], ys[q // nx]) for q in tr[::-1]], float)
        if len(l) > 4:
            l[1:-1] = ndi.uniform_filter1d(l, 3, axis=0)[1:-1]
        l[-1] = but
        s.chemins_neufs.append({"rang": "chemin", "zone": v.get("zone", 0), "pts": np.column_stack([l, s.brut(l[:, 0], l[:, 1])]).round(2).tolist()})

    def pres_voie(s, x, y, rayon):
        """La voie ou une gare passe-t-elle à moins de « rayon » (plus 70 m) de ce point ?"""
        if not hasattr(s, "arbre_voie"):
            s.arbre_voie = cKDTree(np.vstack([l.p[::4, :2] for l in s.voie.lignes]))
        return s.arbre_voie.query((x, y))[0] < rayon + 70

    def _rails(s):
        """Les voies à l'air libre. Au-dessus d'un tunnel la forêt continue, sous un viaduc le sol n'est pas aplani (tools/socle_voie.py)."""
        if not s.voie:
            return [np.asarray(l, float) for l in s.monde["rail"]]
        return [np.asarray(t["pts"], float) for t in s.voie.troncons() if t["type"] != "tunnel" and len(t["pts"]) > 1]

    # ------------------------------------------------------------- lignes : routes, rail, chemins, rues
    def _lignes(s):
        t, m = s.cfg["terrain"], s.monde
        L = []                                        # (genre, demi-largeur, aplanir, points n x 3)
        z3 = lambda l: np.column_stack([np.asarray(l, float)[:, :2], s.brut(np.asarray(l, float)[:, 0], np.asarray(l, float)[:, 1])])
        for l in m["routes"]:
            L.append(("route", t["route_demi_largeur_m"], True, np.asarray(l, float)))
        for l in s._rails():
            L.append(("rail", t["rail_demi_largeur_m"], True, l))
        for l in m["sentiers"]:
            L.append(("sentier", t["chemin_demi_largeur_m"]["sentier"], False, np.asarray(l, float)))
        for c in m["reseau"] + s.chemins_neufs:
            L.append((c["rang"], t["chemin_demi_largeur_m"][c["rang"]], False, np.asarray(c["pts"], float)))
        for l in m["rues"] + m["chemins"] + m["rues_villages"]:
            L.append(("rue", 2.6, False, z3(l)))
        for k in [p["id"] for p in s.neuves]:
            for l in s.plans[k]["rues"]:
                if len(l) > 1:
                    L.append(("rue", 2.6, False, z3(l)))
        s.lignes = [(g, d, a, p) for g, d, a, p in L if len(p) > 1]
        s.arbres_l = {}
        for nom, choix in (("dur", lambda g, a: a), ("plat", lambda g, a: a and not (s.voie and g == "rail")), ("terre", lambda g, a: not a)):
            pts, dz, demi, genre = [], [], [], []
            for g, d, a, p in s.lignes:
                if not choix(g, a):
                    continue
                q = resserre(p, 1.0)
                pts.append(q[:, :2]), dz.append(q[:, 2]), demi.append(np.full(len(q), d)), genre.append(np.full(len(q), g == "rail"))
            arbre, dz = cKDTree(np.concatenate(pts)), np.concatenate(dz)
            s.arbres_l[nom] = (arbre, s._accorde(arbre, dz) if nom in ("dur", "plat") else dz, np.concatenate(demi), np.concatenate(genre))
        s.tous_chemins = cKDTree(np.concatenate([resserre(p, 2.0)[:, :2] for g, d, a, p in s.lignes]))
        # chemins de terre : un arbre par largeur. Avec un seul, deux chemins à égale distance étaient départagés au gré
        # de l'arbre : ajouter un hameau changeait le sol de blocs à l'autre bout de la carte
        larg = {}
        for g, d, a, p in s.lignes:
            if not a:
                larg.setdefault(d, []).append(resserre(p, 1.0)[:, :2])
        s.arbres_terre = [(d, cKDTree(np.concatenate(l))) for d, l in sorted(larg.items())]
        s._routes_zones()

    def _accorde(s, arbre, z):
        """Deux routes qui se touchent à des hauteurs différentes : la même hauteur là où elles se couvrent, chacune la sienne à 14 m
        l'une de l'autre. Sans cela, chaque point du sol suit la plus proche des deux : un damier de marches de plusieurs mètres."""
        P, neuf, n = arbre.data, z.copy(), 0
        for i, v in enumerate(arbre.query_ball_point(P, 14.0)):
            d = np.hypot(*(P[v] - P[i]).T)
            if np.any(np.abs(z[v] - z[i]) > 0.6 + 0.35 * d):
                w = np.exp(-(d / 5.0) ** 2 / 2)
                neuf[i], n = (w * z[v]).sum() / w.sum(), n + 1
        print("  routes superposées à des hauteurs différentes : %d m accordés" % n)
        return neuf

    # ------------------------------------------------------------- routes déclarées par la place d'une zone (clé « routes »)
    def _routes_zones(s):
        """Traitées comme les routes de la carte (largeur, couleur, mise à plat), mais à part : ni les arbres des lignes de la
        carte ni « tous_chemins » ne les voient, donc aucun tirage au hasard ne bouge ; ce qu'elles couvrent est retiré après coup."""
        demi = s.cfg["terrain"]["route_demi_largeur_m"]
        pts, hauts = [], []
        for Z in s.zones:
            for ligne in Z.get("routes", []):
                q = resserre(np.asarray(ligne, float)[:, :2], 1.0)
                if len(q) < 2:
                    continue
                absc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
                z = ndi.gaussian_filter1d(s.brut(q[:, 0], q[:, 1]).astype(float), 90.0, mode="nearest")     # profil adouci de la carte
                ecart = []
                for bout in (0, -1):                             # aux deux bouts, à la hauteur de ce qu'on rejoint : sol d'une zone ou route de la carte
                    x, y = q[bout]
                    chez = [W for W in s.zones if "grille" in W and float(s.dist_zone(W, x, y)) < 2.0]
                    d, i = s.arbres_l["dur"][0].query((x, y), distance_upper_bound=12.0)
                    but = float(s.sol_zone(chez[0], x, y)) if chez else float(s.arbres_l["dur"][1][i]) if np.isfinite(d) else float(s.brut(x, y))
                    ecart.append(but - z[bout])
                z += ecart[0] + (ecart[1] - ecart[0]) * absc / absc[-1]
                k = min(10, len(z) - 1)
                pente = float(np.max(np.abs(z[k:] - z[:-k]) / (absc[k:] - absc[:-k])))
                eau = int((s.lin(s.mouille, q[:, 0], q[:, 1]) > 0.5).sum())
                note("route de la zone « %s » : %.0f m, pente au plus %.1f %%%s" % (Z["id"], absc[-1], 100 * pente, ", %d m dans l'eau (pas de pont)" % eau if eau else ""))
                pts.append(q), hauts.append(z)
                s.lignes.append(("route", demi, True, np.column_stack([q, z])))
        s.route_demi, s.arbre_routes, s.z_routes = demi, None, None
        if pts:
            s.arbre_routes, s.z_routes = cKDTree(np.concatenate(pts)), np.concatenate(hauts)

    def pres_route(s, x, y, rayon):
        """Vrai pour les points à moins de « rayon » m d'une route déclarée par une zone."""
        p = np.column_stack([np.ravel(x), np.ravel(y)])
        if s.arbre_routes is None:
            return np.zeros(len(p), bool)
        return np.isfinite(s.arbre_routes.query(p, distance_upper_bound=rayon)[0])

    def _ecarter(s, P):
        """Ce que les routes déclarées recouvrent : maisons touchées (et leur replat), arbres et plantes à 16 m comme au bord
        des routes de la carte, objets sur la chaussée. Les ouvrages (ponts, bacs, pontons) restent."""
        s.ecartes, s.bati_ote = {}, set()
        if s.arbre_routes is None:
            return
        demi, R = s.route_demi, s.arbre_routes.data

        def touche(x, y, cap, lx, ly):
            c, sn = math.cos(cap), math.sin(cap)
            for i in s.arbre_routes.query_ball_point((x, y), math.hypot(lx, ly) / 2 + demi * 2 + 1):
                du, dv = R[i][0] - x, R[i][1] - y
                if abs(du * c + dv * sn) < lx / 2 + demi + 1 and abs(dv * c - du * sn) < ly / 2 + demi + 1:
                    return True
            return False

        for k, b in enumerate(s.B):
            if b[1] not in ("grue", "cheminee", "coque") and not b[10] and touche(b[2], b[3], b[6], b[7], b[8]):
                s.bati_ote.add(k)
        plantes = set(s.monde["especes"])
        for bloc in P.values():
            for modele in list(bloc):
                cat = s.catalogue[modele]["categorie"]
                if cat == "ouvrage" or modele in ("bac", "ponton", "wagon"):
                    continue
                l = bloc[modele]
                if cat in ("bati", "public"):
                    ote = [touche(p[0], p[1], p[3], p[4], p[5]) for p in l]
                    genre = "maisons"
                else:
                    plante = modele in plantes or cat == "vegetation"
                    ote = s.pres_route([p[0] for p in l], [p[1] for p in l], 16.0 if plante else demi + 1.0)
                    genre = "arbres et plantes" if plante else "objets"
                n = int(np.sum(ote))
                if n:
                    s.ecartes[genre] = s.ecartes.get(genre, 0) + n
                    bloc[modele] = [p for p, o in zip(l, ote) if not o]
                    if not bloc[modele]:
                        del bloc[modele]
        if s.ecartes:
            note("routes des zones, écarté : %s" % ", ".join("%d %s" % (n, g) for g, n in sorted(s.ecartes.items())))

    # ------------------------------------------------------------- bâti, parcelles, replats
    def _hors_chemin(s, tous, garde):
        """Une maison posée sur une route, un chemin ou une rue est poussée de côté (12 m au plus) ; sans place libre, elle est ôtée.
        Modifie « tous » et les plans des villages (habitants, portes et enseignes suivent) -> buts gardés."""
        L = [(resserre(p, 1.5)[:, :2], d) for g, d, _, p in s.lignes if g in ("route", "chemin", "rue") and len(p) > 1]
        Q, D = np.concatenate([q for q, _ in L]), np.concatenate([np.full(len(q), float(d)) for q, d in L])
        voies, centres = cKDTree(Q), cKDTree(tous[:, 1:3])
        fixe = np.isin(tous[:, 0], [k for k, n in s.types.items() if n in ("grue", "cheminee", "coque", "flottante")])

        def gene(b, x, y):
            """Combien il manque (m) entre les murs et la chaussée la plus gênante ; négatif : libre."""
            k = voies.query_ball_point((x, y), math.hypot(b[5], b[6]) / 2 + 7.0)
            if not k:
                return -9.0
            dx, dy, c, si = Q[k, 0] - x, Q[k, 1] - y, math.cos(b[4]), math.sin(b[4])
            u, v = np.abs(dx * c + dy * si) - b[5] / 2, np.abs(dy * c - dx * si) - b[6] / 2
            dehors = np.hypot(np.maximum(u, 0), np.maximum(v, 0)) + np.minimum(np.maximum(u, v), 0)
            return float(np.max(D[k] + 0.4 - dehors))

        def place(i, x, y):
            for j in centres.query_ball_point((x, y), 45.0):
                if j != i and garde[j] and math.hypot(tous[j, 1] - x, tous[j, 2] - y) < (min(tous[i, 5], tous[i, 6]) + min(tous[j, 5], tous[j, 6])) / 2 + 1.0:
                    return False
            return (float(s.lin(s.mouille, x, y)) > 0.5) == (float(s.lin(s.mouille, tous[i, 1], tous[i, 2])) > 0.5)

        deplace, poussees, otees = {}, 0, 0
        for i in np.flatnonzero(garde & ~fixe):
            b = tous[i]
            if gene(b, b[1], b[2]) <= 0:
                continue
            for r in np.arange(1.0, 12.5, 1.0):
                essais = [(gene(b, b[1] + r * math.cos(a), b[2] + r * math.sin(a)), a) for a in b[4] + np.arange(8) * math.pi / 4]
                bons = [a for g, a in sorted(essais) if g <= 0 and place(i, b[1] + r * math.cos(a), b[2] + r * math.sin(a))]
                if bons:
                    x, y = b[1] + r * math.cos(bons[0]), b[2] + r * math.sin(bons[0])
                    deplace[(round(float(b[1]), 1), round(float(b[2]), 1))] = (float(x), float(y))
                    tous[i, 1:3] = x, y
                    poussees += 1
                    break
            else:
                garde[i] = False
                otees += 1
        for plan in s.plans.values():
            for liste, k in ((plan["maisons"], 1), (plan["publics"], 2)):
                for n, b in enumerate(liste):
                    xy = deplace.get((round(float(b[k]), 1), round(float(b[k + 1]), 1)))
                    if xy:
                        liste[n] = type(b)([*b[:k], *xy, *b[k + 2:]])
        note("bâtiments sur un chemin : %d poussés de côté, %d ôtés" % (poussees, otees))

    def _bati(s):
        noms, zones = {}, {}
        tous = np.vstack([s.bati, np.array(s.bati_neuf, float)]) if s.bati_neuf else s.bati
        garde = ~s.dans_emprise(tous[:, 1], tous[:, 2])
        if s.cfg["vieux_carre"]["actif"]:                       # une maison de la carte ne déborde pas non plus sur la rue de ceinture
            garde &= ~s.dans_ville(tous[:, 1], tous[:, 2], marge=8.0)
        if s.voie:                                              # ni sous le remblai de la voie, ni dans une gare : le centre et les quatre coins
            for sx, sy in ((0, 0), (-1, -1), (1, -1), (1, 1), (-1, 1)):
                c, si, lx, ly = np.cos(tous[:, 4]), np.sin(tous[:, 4]), sx * (tous[:, 5] / 2 + 1), sy * (tous[:, 6] / 2 + 1)
                garde &= s.voie.degage(tous[:, 1] + c * lx - si * ly, tous[:, 2] + si * lx + c * ly)
            for sx, sy in ((0, 0), (-1, -1), (1, -1), (1, 1), (-1, 1)):          # ni au bord d'un remblai ou d'une tranchée qui l'enterrerait
                c, si, lx, ly = np.cos(tous[:, 4]), np.sin(tous[:, 4]), sx * tous[:, 5] / 2, sy * tous[:, 6] / 2
                X, Y = tous[:, 1] + c * lx - si * ly, tous[:, 2] + si * lx + c * ly
                h = s.brut(X, Y)
                garde &= np.abs(s.voie.modeler(X, Y, h) - h) < 1.2
            note("bâtiments : %d gardés sur %d (quartiers, voie, gares)" % (garde.sum(), len(garde)))
        s._hors_chemin(tous, garde)
        for ident, plan in s.plans.items():
            v = s.fiches.get(ident, {})
            for p in plan["publics"]:
                noms[(round(p[2], 1), round(p[3], 1))] = cm.nom_public(p[0])[0]
            for b in plan["maisons"] + [p[1:] for p in plan["publics"]]:
                zones[(round(b[1], 1), round(b[2], 1))] = (v.get("zone", 0), ident)
        liste = []
        for b in tous[garde]:
            genre = s.types[int(b[0])]
            cle = (round(float(b[1]), 1), round(float(b[2]), 1))
            modele = noms.get(cle, genre)
            if modele not in s.catalogue:
                modele = genre
            x, y, ang, lx, ly, ht = float(b[1]), float(b[2]), float(b[4]), float(b[5]), float(b[6]), float(b[7])
            sur_eau = float(s.lin(s.mouille, x, y)) > 0.5 or genre in ("pilotis", "flottante")
            zb = float(s.lin(s.niveau, x, y)) if sur_eau else float(s.brut(x, y))
            z = float(s.sol_pose(zb, x, y)) if not sur_eau else zb
            liste.append((modele, genre, x, y, zb, z, ang, lx, ly, ht, sur_eau, zones.get(cle, (0, ""))[0]))
        s.B = liste
        s.arbre_bati = cKDTree(np.array([(b[2], b[3]) for b in liste]))
        s.parcelles = [(k, c, np.array(q, float)) for k, p in s.plans.items() for c, q in p["parcelles"]]
        s.maisons = [(b[1], b[2]) for p in s.plans.values() for b in p["maisons"]]
        s.arbre_maisons = cKDTree(np.array(s.maisons))

    # ------------------------------------------------------------- berges des lacs
    def _rive_lac(s):
        """s.k_rive : où la paroi du lac est retaillée (0 à 1) : près d'un lac, à portée d'une maison ou d'un sentier, hors des zones au sol propre."""
        R = s.cfg["terrain"]["rive_lac"]
        lieux = [np.array([(b[2], b[3]) for b in s.B], float)] + [resserre(np.asarray(l, float)[:, :2], 10.0) for l in s.monde["sentiers"]]
        arbre = cKDTree(np.concatenate(lieux))
        i, j = np.nonzero((s.genre_pres == 3) & (s.d_eau < R["portee_m"] + 10))
        x, y = s.X0 + j * s.PAS, s.Y0 + i * s.PAS
        d = arbre.query(np.column_stack([x, y]), distance_upper_bound=R["autour_m"] * 1.5)[0]
        v = lisse(R["autour_m"] * 1.5, R["autour_m"], np.minimum(d, 1e6))
        for Z in s.zones:
            if "grille" in Z:
                v = v * np.clip(s.dist_zone(Z, x, y) / 40.0, 0, 1)
        k = np.zeros(s.h.shape, np.float32)
        k[i, j] = v
        s.k_rive = ndi.gaussian_filter(k, 1.0)
        for n, b in enumerate(s.B):                      # une maison prise dans la berge descend avec elle
            x, y, zb, sur_eau = b[2], b[3], b[4], b[10]
            if not sur_eau and float(s.lin(s.k_rive, x, y)) > 0.5:
                ang, lx, ly = b[6], b[7], b[8]                      # assise à mi-pente : creusée côté talus, remblayée côté eau
                c, sn = math.cos(ang), math.sin(ang)
                bas = min(float(s.plafond_rive(x + c * i * lx / 2 - sn * j * ly / 2, y + sn * i * lx / 2 + c * j * ly / 2)) for i in (-1, 1) for j in (-1, 1))
                h = min(zb, (float(s.plafond_rive(x, y)) + bas) / 2 + 0.3)
                if h < zb:
                    s.B[n] = b[:4] + (h, float(s.sol_pose(h, x, y))) + b[6:]

    def plafond_rive(s, x, y):
        """Hauteur à laquelle la berge retaillée s'arrête, d'après la distance à l'eau : grève sur 4 m, puis talus qui se redresse et rejoint le flanc."""
        R = s.cfg["terrain"]["rive_lac"]
        d = np.maximum(s.lin(s.rive, x, y), 0)
        return s.lin(s.niveau, x, y) + 0.15 + R["greve"] * np.minimum(d, 4.0) + R["pente"] * np.maximum(d - 4.0, 0) + R["courbe"] * np.maximum(d - R["courbe_des_m"], 0) ** 2

    # ------------------------------------------------------------- limites invisibles
    def _limites(s):
        c = s.cfg["eau"]
        prof = np.where(np.isnan(s.eau), 0, np.nan_to_num(s.eau) - s.h)
        fond = (~np.isnan(s.eau)) & (prof > c["profondeur_limite_m"]) & (s.genre != 6)         # la glace porte
        mur = s.h > c["muraille_altitude_m"]
        interdit = fond | mur
        segs = []
        for axe in (0, 1):                                   # arêtes entre une case interdite et une case permise
            a = interdit if axe == 0 else interdit.T
            bord = a[:, 1:] != a[:, :-1]
            lab, n = ndi.label(bord, structure=np.array([[0, 1, 0], [0, 1, 0], [0, 1, 0]]))
            for k, tr in enumerate(ndi.find_objects(lab), 1):
                i0, i1, j = tr[0].start, tr[0].stop, tr[1].start
                for d in range(i0, i1, 8):                    # des murs de 51 m au plus
                    e = min(d + 8, i1)
                    mil, lon = (d + e - 1) / 2.0, (e - d) * s.PAS
                    if axe == 0:
                        x, y, ang = s.X0 + (j + 0.5) * s.PAS, s.Y0 + mil * s.PAS, math.pi / 2
                    else:
                        x, y, ang = s.X0 + mil * s.PAS, s.Y0 + (j + 0.5) * s.PAS, 0.0
                    segs.append((x, y, ang, lon))
        segs = np.array(segs)
        # couper aux ponts, pontons, passerelles, gués et quais : on passe. D'un bac, seuls les deux pontons de 6 m s'avancent dans l'eau (pas toute la ligne de traversée).
        passages = [np.asarray(p["pts"], float)[:, :2] for p in s.monde["ponts"]]
        pontons = []                                        # (pied sur la rive, direction vers l'eau)
        for o in s.monde["ouvrages"]:
            if o["type"] == "bac" and o.get("bouts"):
                a, b = np.asarray(o["bouts"][0], float)[:2], np.asarray(o["bouts"][1], float)[:2]
                u = (b - a) / max(np.linalg.norm(b - a), 1e-6)
                pontons += [(a, u, o["xy"]), (b, -u, o["xy"])]
                passages += [np.array([a, a + u * 6]), np.array([b, b - u * 6])]
            else:
                passages.append(np.asarray(o.get("bouts") or [o["xy"], o["xy"]], float))
        passages += [np.asarray(q, float) for q in s.monde["quais"]]
        libre = cKDTree(np.concatenate([resserre(p, 2.0) for p in passages if len(p) > 1]))
        u = np.column_stack([np.cos(segs[:, 2]), np.sin(segs[:, 2])])
        coupe = np.zeros(len(segs), bool)
        for t in np.linspace(-0.5, 0.5, 9):
            coupe |= libre.query(segs[:, :2] + u * (t * segs[:, 3])[:, None])[0] < c["passage_libre_m"]
        segs = segs[~coupe & ~s.dans_emprise(segs[:, 0], segs[:, 1], "emprise_eau", 5) & ~s.dans_emprise(segs[:, 0], segs[:, 1])]
        x, y = segs[:, 0], segs[:, 1]
        niv = s.lin(s.niveau, x, y)
        sol = s.brut(x, y)
        haut = np.where(sol > c["muraille_altitude_m"] - 60, sol + 40, niv + c["hauteur_limite_au_dessus_m"])
        bas = np.where(sol > c["muraille_altitude_m"] - 60, sol - 30, np.minimum(sol, niv) - 6)
        s.lim = np.column_stack([segs, bas, haut])
        # au bout et sur les côtés de chaque ponton de bac, un mur (piétons seuls) : sans lui on entrait dans le fleuve au droit du passage
        garde = []
        for q, u, xy in pontons:
            if s.dans_emprise(*q):
                continue
            niv_q = float(s.lin(s.niveau, *xy))
            ang, v_ = math.atan2(u[1], u[0]), np.array([-u[1], u[0]])
            haut_q = niv_q + c["hauteur_limite_au_dessus_m"]
            garde.append((*(q + u * 6.15), ang + math.pi / 2, 3.6, niv_q - 6, haut_q))
            garde += [(*(q + u * 2.85 + v_ * k * 1.7), ang, 6.7, niv_q - 6, haut_q) for k in (-1, 1)]
        if garde:
            s.lim = np.vstack([s.lim, np.array(garde)])
        # à l'est et à l'ouest, la rue de ceinture de la ville donne sur le fleuve de la carte sans rive entre les deux : un mur (piétons
        # seuls) là où l'eau est profonde ; au droit de la berge, au pied de son talus
        v = s.cfg["vieux_carre"]
        if v["actif"] and "emprise_sol" in v:
            x0, y0, x1, y1 = v["emprise_sol"]
            ca, sa = math.cos(s.vc_theta), math.sin(s.vc_theta)
            quais = []
            for cote, x_bord in ((-1, x0), (1, x1)):
                for a, b, recul in [(y0, -335.0, 11.0)] + [(w, min(w + 24.0, y1), 1.0) for w in np.arange(-335.0, y1, 24.0)]:
                    du, dw = x_bord + cote * recul - s.vc_c_ville[0], (a + b) / 2 - s.vc_c_ville[1]
                    x, y = s.vc_c_carte[0] + ca * du - sa * dw, s.vc_c_carte[1] + sa * du + ca * dw
                    if float(s.lin(s.mouille, x, y)) > 0.5 and float(s.lin(s.niveau, x, y) - s.brut(x, y)) > c["profondeur_limite_m"]:
                        quais.append((x, y, s.vc_theta + math.pi / 2, b - a, -25.0, 6.0))
            if quais:
                s.lim = np.vstack([s.lim, np.array(quais)])

    # ------------------------------------------------------------- tout ce qui se pose
    def _objets(s):
        P = {}                                      # bloc -> modèle -> [x, y, z, cap, a, b, c]
        cat = s.catalogue

        def pose(modele, x, y, z, cap, a=1.0, b=1.0, c=1.0):
            col, lig = carte_blocs.case(x, y)
            if carte_blocs.COL_MIN <= col < carte_blocs.COL_MAX and 1 <= lig <= carte_blocs.LIG_MAX:
                P.setdefault(carte_blocs.nom_bloc(col, lig), {}).setdefault(modele, []).append(
                    [round(float(x), 2), round(float(y), 2), round(float(z), 2), round(float(cap), 4),
                     round(float(a), 3), round(float(b), 3), round(float(c), 3)])

        for modele, genre, x, y, zb, z, ang, lx, ly, ht, sur_eau, zone in s.B:
            pose(modele, x, y, z, ang, lx, ly, ht)

        # plantes et rochers
        veg = s.veg
        x, y = veg[:, 1], veg[:, 2]
        garde = ~s.dans_emprise(x, y)
        if s.neuves:
            garde &= s._degage(x, y, veg)
        if s.voie:                                             # ni plante ni rocher sur la voie, devant les tunnels, dans les gares
            garde &= s.voie.degage(x, y)
        esp = s.monde["especes"]
        if "rocher" in esp:                                    # un bloc ne tient pas sur une paroi
            garde &= (veg[:, 0].astype(int) != esp.index("rocher")) | (s.lin(s.pente, x, y) < 1.1)
        gi, gj = s.gi(x, y)                                    # rien ne pousse à travers la glace d'un lac gelé
        gele = ndi.map_coordinates(s.genre_pres, [gi, gj], order=0, mode="nearest") == 6
        garde &= ~(gele & (s.lin(s.mouille, x, y) > 0.05))
        z = veg[:, 3].copy()
        mouille = s.lin(s.mouille, x, y) > 0.5
        sec = ~mouille
        z[sec] = s.sol_pose(s.brut(x[sec], y[sec]), x[sec], y[sec])
        for k in np.flatnonzero(garde):
            pose(esp[int(veg[k, 0])], x[k], y[k], z[k], veg[k, 5], veg[k, 4], veg[k, 4], veg[k, 4])
        E = {n: i for i, n in enumerate(esp)}
        for espece, ax, ay, ech in s.arbres_neufs:
            pose(espece, ax, ay, s.sol_pose(float(s.brut(ax, ay)), ax, ay), 0.0, ech, ech, ech)
        for ident in [p["id"] for p in s.neuves]:                      # quelques arbres d'ombre autour des maisons neuves
            rng = np.random.default_rng(carte_villages.graine("ombre " + ident))
            for b in s.plans[ident]["maisons"][::2]:
                a, r = rng.uniform(0, 6.283), rng.uniform(12, 17)
                q = (b[1] + math.cos(a) * r, b[2] + math.sin(a) * r)
                if float(s.lin(s.mouille, *q)) < 0.5 and s.tous_chemins.query(q)[0] > 5 and s.arbre_bati.query(q)[0] > 9:
                    pose("chene" if "chene" in E else esp[0], q[0], q[1], float(s.brut(*q)), rng.uniform(0, 6.283), 0.5, 0.5, 0.5)

        def rubans(modele, ligne, pas, largeur, epaisseur, zf):
            q = resserre(ligne, pas)
            for a, b in zip(q[:-1], q[1:]):
                mil = (a[:2] + b[:2]) / 2
                if s.dans_emprise(*mil):
                    continue
                d = b[:2] - a[:2]
                pose(modele, mil[0], mil[1], zf(a, b) - epaisseur, math.atan2(d[1], d[0]), np.linalg.norm(d), largeur, epaisseur)

        for p in s.monde["ponts"]:
            if s.voie and p["genre"] == "rail":                    # le pont fait partie de la voie détaillée
                continue
            genre = {"route": "pont_route", "rail": "pont_rail"}.get(p["genre"], "pont_sentier")
            d = cat[genre]["dim"]
            ligne, pas_r = np.asarray(p["pts"], float), 8.0
            q = resserre(ligne, 2.0)
            k_q = s.lin(s.k_rive, q[:, 0], q[:, 1])
            if genre == "pont_sentier" and k_q.max() > 0.3:        # sur la berge retaillée : une passerelle au ras de l'eau et du talus, pas un pont en l'air
                but = np.maximum(s.lin(s.niveau, q[:, 0], q[:, 1]) + 0.7, s.plafond_rive(q[:, 0], q[:, 1]) + 0.1)
                z_q = q[:, 2] - (q[:, 2] - np.minimum(q[:, 2], but)) * np.clip(k_q * 1.5, 0, 1)
                for i in range(1, len(z_q)):                       # pas plus de 35 cm de marche d'un tronçon à l'autre
                    z_q[i] = min(z_q[i], z_q[i - 1] + 0.35)
                for i in range(len(z_q) - 2, -1, -1):
                    z_q[i] = min(z_q[i], z_q[i + 1] + 0.35)
                ligne, pas_r = np.column_stack([q[:, :2], z_q]), 2.0
            rubans(genre, ligne, pas_r, d[1], d[2], lambda a, b: (a[2] + b[2]) / 2)
        for o in s.monde["ouvrages"]:
            if o["type"] in ("passerelle", "bac") and o.get("bouts"):
                a, b = np.array(o["bouts"][0], float), np.array(o["bouts"][1], float)
                niv = float(s.lin(s.niveau, *o["xy"]))
                if o["type"] == "passerelle":
                    rubans("passerelle", np.array([a, b]), 8.0, 1.4, 0.2, lambda *_: niv + 0.6)
                else:
                    ang = math.atan2(*(b - a)[::-1])
                    pose("bac", o["xy"][0], o["xy"][1], niv - 0.6, ang, 14, 6, 2.5)
                    for q, sens in ((a, 1), (b, -1)):
                        u = (b - a) / max(np.linalg.norm(b - a), 1e-6) * sens
                        # 4 m sur la rive et 6 m sur l'eau : parti du bord seul, on butait sur sa tranche et on glissait dans le fleuve
                        pose("ponton", q[0] + u[0], q[1] + u[1], niv - 0.4, ang, 10, 3, 0.8)
        for q in s.monde["quais"]:
            rubans("quai", np.array(q, float), 8.0, 6.0, 1.0, lambda a, b: float(s.lin(s.niveau, *a[:2])) + 1.0)
        for l in ([] if s.voie else s.monde["rail"]) + s.monde["gare"]:
            l3 = np.asarray(l, float)
            if l3.ndim == 2 and l3.shape[1] >= 3:
                rubans("voie_ferree", l3, 12.0, 2.4, 0.25, lambda a, b: float(s.sol_pose((a[2] + b[2]) / 2, *a[:2])) + 0.25)
        for w in s.monde["wagons"]:
            if not s.dans_emprise(w[0], w[1]):
                pose("wagon", w[0], w[1], s.sol_pose(float(s.brut(w[0], w[1])), w[0], w[1]), w[2], 1, 1, 1)
        s._kits(pose)
        s._ecarter(P)
        s.P = P

    def _degage(s, x, y, veg):
        """Fiches neuves : rien sur les maisons, les champs, les rues et le chemin ; la forêt s'éclaircit autour."""
        garde = np.ones(len(x), bool)
        p = np.column_stack([x, y])
        neuf = [b for b in s.bati_neuf]
        aqua = np.isin(veg[:, 0].astype(int), [s.monde["especes"].index(k) for k in ("nenuphar", "roseau")])
        if neuf:
            garde &= cKDTree(np.array([(b[1], b[2]) for b in neuf])).query(p)[0] > 11
        lignes = [np.asarray(c["pts"], float)[:, :2] for c in s.chemins_neufs]
        for v in s.neuves:
            plan = s.plans[v["id"]]
            lignes += [np.asarray(l, float) for l in plan["rues"] if len(l) > 1]
            for _, q in plan["parcelles"]:
                c = np.array(q, float)
                u, n = c[1] - c[0], c[3] - c[0]
                lu, ln = np.linalg.norm(u), np.linalg.norm(n)
                r = p - c[0]
                a, b = r @ (u / lu), r @ (n / ln)
                garde &= ~((a > -2) & (a < lu + 2) & (b > -2) & (b < ln + 2))
            if v["rang"] != "ferme" and v["forme"] != "eau":
                pres = np.flatnonzero(np.hypot(x - v["xy"][0], y - v["xy"][1]) <= v["emprise"] * 0.8)
                rng = np.random.default_rng(carte_villages.graine("plantes " + v["id"]))
                garde[pres[rng.random(len(pres)) >= 0.4]] = False
        if lignes:
            garde &= cKDTree(np.concatenate([resserre(l, 2.0) for l in lignes])).query(p)[0] > 5
        return garde | aqua

    def _kits(s, pose):
        """Les objets nommés dans le texte de chaque point d'intérêt, posés autour de lui (graine propre au point)."""
        for p in s.pois:
            texte = p.get("contenu", "") + " " + p.get("vie", "")
            objets = cm.objets_du_texte(texte)
            structures = cm.structures_du_texte(texte)
            c = np.array(p["xy"], float)
            if not (objets or structures) or s.dans_emprise(*c):
                continue
            rng = np.random.default_rng(carte_villages.graine("objets " + p["id"]))
            rayon = min(max(p.get("rayon", 20), 8), 30)
            pris = []
            if s.arbre_bati.query(c)[0] > rayon + 15:            # rien de construit ici par la carte : on assemble le lieu
                for nom in structures:
                    lx, ly, ht = s.catalogue[nom]["dim"]
                    for essai in range(80):
                        a, r = rng.uniform(0, 6.283), rng.uniform(0, rayon * (0.6 + essai / 80))
                        q = c + r * np.array((math.cos(a), math.sin(a)))
                        eau = float(s.lin(s.mouille, *q)) > 0.5
                        if eau != (nom == "ponton") and not (nom == "ponton" and essai > 60):
                            continue
                        if s.tous_chemins.query(q)[0] < max(lx, ly) / 2 + 1.5 or float(s.lin(s.pente, *q)) > 0.5:
                            continue
                        if any(np.hypot(*(q - w)) < (max(lx, ly) + t) * 0.6 for w, t in pris):
                            continue
                        z = float(s.lin(s.niveau, *q)) if eau else float(s.sol_pose(float(s.brut(*q)), *q))
                        pose(nom, q[0], q[1], z, rng.uniform(0, 6.283), lx, ly, ht)
                        pris.append((q, max(lx, ly)))
                        break
            for nom in sorted(objets):
                e = s.catalogue[nom]
                flotte = nom == "barque"
                taille = max(e["dim"][0], e["dim"][1])
                cap0 = rng.uniform(0, 6.283)
                for i in range(objets[nom]):
                    choisi = None
                    for essai in range(80):
                        a, r = rng.uniform(0, 6.283), rayon * math.sqrt(rng.uniform(0.04, 1.0)) * (1 + essai / 60)
                        q = c + r * np.array((math.cos(a), math.sin(a)))
                        eau = float(s.lin(s.mouille, *q)) > 0.5
                        if flotte and not eau and essai < 60:
                            continue
                        if not flotte and eau:
                            continue
                        if s.dans_emprise(*q) or any(np.hypot(*(q - w)) < (taille + t) * 0.6 for w, t in pris):
                            continue
                        d, k = s.arbre_bati.query(q)
                        if d < max(s.B[k][7], s.B[k][8]) * 0.55 + taille * 0.5 or s.tous_chemins.query(q)[0] < 1.5 + taille * 0.5:
                            continue
                        choisi = (q, eau)
                        break
                    if choisi is None:
                        continue
                    q, eau = choisi
                    pris.append((q, taille))
                    z = float(s.lin(s.niveau, *q)) - 0.25 if eau else s.sol_pose(float(s.brut(*q)), *q)
                    cap = cap0 + i * 0.0 if nom == "cloture_planches" else rng.uniform(0, 6.283)
                    if nom == "cloture_planches" and i:
                        q = pris[-1 - i][0] + np.array((math.cos(cap0), math.sin(cap0))) * 2.4 * i
                        if float(s.lin(s.mouille, *q)) > 0.5:
                            continue
                        z = s.sol_pose(float(s.brut(*q)), *q)
                    pose(nom, q[0], q[1], z, cap, 1, 1, 1)

    # ------------------------------------------------------------- un bloc
    def grille(s, boite, pas):
        x0, y0, x1, y1 = boite
        n = int(round((x1 - x0) / pas)) + 1
        return np.meshgrid(x0 + np.arange(n) * pas, y0 + np.arange(n) * pas)          # ligne 0 = sud

    def pose_au_sol(s, z_cm, pas, boite, x, y, z, demi=None, flotte=False):
        """Altitude posée sur le terrain exporté du bloc (le même que celui d'Unreal). Ce qui flotte reste sur l'eau."""
        h = z_cm / 100.0
        n = h.shape[0]

        def lit(px, py):
            i = np.clip((py - boite[1]) / pas, 0, n - 1.001)
            j = np.clip((px - boite[0]) / pas, 0, n - 1.001)
            a, b = i.astype(int), j.astype(int)
            u, v = i - a, j - b
            return (h[a, b] * (1 - v) + h[a, b + 1] * v) * (1 - u) + (h[a + 1, b] * (1 - v) + h[a + 1, b + 1] * v) * u

        sol = lit(x, y)
        if demi is not None:                                       # bâtiment : le coin le plus bas, rien ne flotte
            lx, ly, cap = demi
            c, si = np.cos(cap), np.sin(cap)
            for du, dv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                sol = np.minimum(sol, lit(x + c * du * lx / 2 - si * dv * ly / 2, y + si * du * lx / 2 + c * dv * ly / 2))
        return np.where(s.lin(s.mouille, x, y) > 0.5, z, sol) if flotte else sol

    def terrain(s, boite, pas, grossiers=()):
        t = s.cfg["terrain"]
        M = 4                                                                  # marge : pentes justes au bord
        x0, y0, x1, y1 = boite
        X, Y = s.grille((x0 - M * pas, y0 - M * pas, x1 + M * pas, y1 + M * pas), pas)
        h = s.brut(X, Y).astype(np.float64)
        mouille = s.lin(s.mouille, X, Y) > 0.5
        pente = s.lin(s.pente, X, Y)
        # détail fin : bruit lié à la position, plus fort dans la pente
        a = t["detail_amplitude_m"]
        h += (~mouille) * fbm(X.astype(np.float32), Y.astype(np.float32), 17.0, 3, 0.55, 901) * (a["plat"] + (a["pente"] - a["plat"]) * lisse(0.3, 1.1, pente))
        # chaussées (et voies d'une carte sans train) : à plat à leur altitude
        arbre, zl, demi, _ = s.arbres_l["plat"]
        pts = np.column_stack([X.ravel(), Y.ravel()])
        d, i = arbre.query(pts, distance_upper_bound=14.0)
        ok = np.isfinite(d)
        w = np.zeros(len(pts))
        w[ok] = lisse(demi[i[ok]] + 4.0, demi[i[ok]], d[ok])
        cible = np.zeros(len(pts))
        cible[ok] = zl[i[ok]]
        w = w.reshape(X.shape) * ~mouille
        h += (cible.reshape(X.shape) - h) * w
        route = None                                                           # routes déclarées par les zones : même mise à plat
        if s.arbre_routes is not None:
            d, i = s.arbre_routes.query(pts, distance_upper_bound=16.0)
            if np.isfinite(d).any():
                route = d.reshape(X.shape)
                k = lisse(s.route_demi + 8.0, s.route_demi, d).reshape(X.shape) * ~mouille
                h += (s.z_routes[np.minimum(i, len(s.z_routes) - 1)].reshape(X.shape) - h) * k
        # berges des lacs : la paroi de la carte retaillée en grève et talus, bosselés (avant les replats : une maison garde son assise)
        krive = s.lin(s.k_rive, X, Y)
        if krive.max() > 0.01:
            R = t["rive_lac"]
            de = np.maximum(s.lin(s.rive, X, Y), 0)
            plafond = s.plafond_rive(X, Y) + fbm(X.astype(np.float32), Y.astype(np.float32), 11.0, 3, 0.55, 905) * np.clip(de * 0.1, 0.05, R["bosses_m"])
            poids_r = krive * lisse(R["portee_m"], R["portee_m"] * R["fondu_des"],
                                     de + 30 * fbm(X.astype(np.float32), Y.astype(np.float32), 55.0, 2, 0.5, 906))                    * ~mouille    # raccord irrégulier : pas un ruban
            h = np.where(h > plafond, h - (h - plafond) * poids_r, h)
        # replats sous les bâtiments
        fondu = t["replat_fondu_m"]
        A = t["replat_adouci"]
        autour = np.linspace(0, 2 * math.pi, 12, endpoint=False)
        somme, poids, fort = np.zeros_like(h), np.zeros_like(h), np.zeros_like(h)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        for k in sorted(s.arbre_bati.query_ball_point((cx, cy), (x1 - x0) * 0.75 + 80)):
            modele, genre, bx, by, zb, z, ang, lx, ly, ht, sur_eau, zone = s.B[k]
            if sur_eau or genre in ("grue", "cheminee", "coque") or k in s.bati_ote:
                continue
            # sur une pente, un replat au talus court fait un socle de terre à pic : le fondu s'élargit avec la hauteur à rattraper
            ra = max(lx, ly) / 2 + fondu
            ax, ay = bx + ra * np.cos(autour), by + ra * np.sin(autour)
            sol = s.brut(ax, ay)
            sol = np.where(s.lin(s.k_rive, ax, ay) > 0.5, np.minimum(sol, s.plafond_rive(ax, ay)), sol)
            ecart = float(np.max(np.abs(zb - sol)))
            large = min(max(ecart * A["par_metre"], fondu), A["fondu_max_m"]) if ecart > A["seuil_m"] else fondu
            r = math.hypot(lx, ly) / 2 + large + 2
            j0, j1 = np.searchsorted(X[0], (bx - r, bx + r))
            i0, i1 = np.searchsorted(Y[:, 0], (by - r, by + r))
            if j0 >= j1 or i0 >= i1:
                continue
            f = np.s_[i0:i1, j0:j1]
            m = rect_masque(X[f], Y[f], bx, by, ang, lx + 1.0, ly + 1.0, large)
            if large > fondu:                                  # le long talus ne bossèle pas la chaussée voisine et ne remblaie pas le bord de l'eau
                loin_eau = (1 - w[f]) * np.clip(s.lin(s.rive, X[f], Y[f]) / 30.0, 0, 1)
                court = rect_masque(X[f], Y[f], bx, by, ang, lx + 1.0, ly + 1.0, fondu)
                m = np.where(m < 1, np.maximum(court, m * loin_eau), m)
            p = m ** 4                                                      # au coeur, le bâtiment l'emporte sur ses voisins
            if large > fondu:                                               # un long talus cède devant l'assise et les abords des autres maisons
                p = np.where(m >= 0.999, p, 0.001 * p)
            somme[f] += p * zb
            poids[f] += p
            fort[f] = np.maximum(fort[f], m)
        ou = poids > 1e-9
        h[ou] += (somme[ou] / poids[ou] - h[ou]) * (fort * ~mouille)[ou]
        if s.voie:                                                             # plate-forme, tranchées, bouches de tunnel, replats des gares
            pres = s.pres_voie((x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) * 0.71)
            if pres:
                h = np.where(mouille, h, s.voie.modeler(X, Y, h))
        # Vieux Carré : la carte descend jusqu'à la ville, et passe sous ses maillages
        h = np.where(mouille, h, s.abaisse(h, X, Y))
        niv = s.lin(s.niveau, X, Y)
        d_eau = s.lin(s.d_eau, X, Y)
        h = np.where(mouille, np.minimum(h, niv - 0.25), h)
        h = np.where(~mouille & (d_eau < 12), np.maximum(h, niv + 0.12), h)
        for Z in s.zones:                                                      # sous une zone : son sol, eau comprise
            d = s.dist_zone(Z, X, Y)
            if "grille" in Z and Z.get("eau"):     # autour aussi, eau de la carte comprise : ni falaise ni fosse au pourtour
                k = np.where(d > 0, lisse(Z["fondu"], 0.0, d), 0.0)
                h = h + (s.sol_zone(Z, X, Y) - s.creux_zone(Z, X, Y) - h) * k
            h = np.where(d <= 0, s.dessous_zone(Z, X, Y), h)
        v = s.cfg["vieux_carre"]
        if v["actif"]:
            # la ville : le terrain passe sous ses maillages ; il remonte à fleur de son sol sur les 6 derniers mètres
            u, w = s.vers_ville(X, Y)
            x0, y0, x1, y1 = v.get("emprise_sol", v["emprise_terre"])
            dedans = np.clip(np.minimum(np.minimum(u - x0, x1 - u), np.minimum(w - y0, y1 - w)) / 6.0, 0, 1)
            bord = v.get("raccord_sol_m", v["altitude_sol_m"])
            h = np.where(s.dans_ville(X, Y), bord + (v["altitude_sol_m"] - bord) * dedans, h)
            # sous l'eau de la ville, la rive de la carte reste noyée le long du quai, puis remonte (l'autre rive) de 20 à 60 m
            d = np.hypot(np.maximum(np.maximum(x0 - u, u - x1), 0), np.maximum(np.maximum(y0 - w, w - y1), 0))
            loin = v["altitude_sol_m"] + (h - v["altitude_sol_m"]) * np.clip((d - 20.0) / 40.0, 0, 1)
            h = np.where(s.dans_ville(X, Y, "emprise_eau") & ~s.dans_ville(X, Y), np.minimum(h, loin), h)
        hz = h
        gy, gx = np.gradient(hz, pas)
        f = np.s_[M:-M, M:-M]
        X, Y, hz, mouille = X[f], Y[f], hz[f], mouille[f]
        s.trou = s.voie.trou(X, Y, hz) if s.voie and pres else None
        pente2 = np.hypot(gx, gy)[f]
        # ------------------------------------------- poids du sol
        W = {k: s.lin(v, X, Y) for k, v in s.W.items()}
        P = np.zeros((len(COUCHES),) + X.shape, np.float32)
        k = {n: i for i, n in enumerate(COUCHES)}
        reste = np.ones(X.shape, np.float32)

        def couche(nom, m):
            nonlocal reste, P
            m = np.clip(m, 0, 1).astype(np.float32)
            P *= (1 - m)
            P[k[nom]] += m
            reste = reste * (1 - m)

        bruit = fbm(X.astype(np.float32), Y.astype(np.float32), 31.0, 3, 0.6, 902)
        for nom in ("litiere", "terre", "culture", "roche", "sable", "vase"):
            couche(nom, W[nom] * np.clip(1 + bruit * 1.6, 0, 1.6))
        # champs des villages
        for ident, culture, coins in s.parcelles:
            if coins[:, 0].max() < X[0, 0] or coins[:, 0].min() > X[0, -1] or coins[:, 1].max() < Y[0, 0] or coins[:, 1].min() > Y[-1, 0]:
                continue
            im = Image.new("L", (X.shape[1], X.shape[0]), 0)
            ImageDraw.Draw(im).polygon([((q[0] - X[0, 0]) / pas, (q[1] - Y[0, 0]) / pas) for q in coins], fill=255)
            couche("culture", np.asarray(im, np.float32) / 255.0 * (~mouille))
        pts = np.column_stack([X.ravel(), Y.ravel()])
        d = s.arbre_maisons.query(pts, distance_upper_bound=12.0)[0].reshape(X.shape)
        couche("terre", lisse(11.0, 6.0, d) * 0.85 * ~mouille)
        v = s.cfg["vieux_carre"]
        if v["actif"] and "raccord_sol_m" in v:                # accotement de terre battue : la rue de ceinture ne finit pas net dans l'herbe
            u, w = s.vers_ville(X, Y)
            x0, y0, x1, y1 = v.get("emprise_sol", v["emprise_terre"])
            d_v = np.hypot(np.maximum(np.maximum(x0 - u, u - x1), 0), np.maximum(np.maximum(y0 - w, w - y1), 0))
            couche("terre", lisse(7.0, 2.5, d_v + bruit * 2.0) * 0.92 * ~mouille)
        couche("roche", lisse(0.75, 1.15, pente2 + bruit * 0.25))
        alt = hz + bruit * 40
        couche("neige", lisse(-60, 90, alt - s.lin(s.lim_neige, X, Y)) * lisse(2.4, 1.2, pente2))
        m = np.zeros(len(pts))
        for demi_t, arbre in s.arbres_terre:
            d = arbre.query(pts, distance_upper_bound=12.0)[0]
            m = np.maximum(m, np.where(np.isfinite(d), lisse(demi_t + max(pas * 0.6, 0.9), demi_t * 0.6, np.minimum(d, 99.0)), 0.0))
        couche("terre", m.reshape(X.shape) * 0.95 * ~mouille)
        arbre, zl, demi, rail = s.arbres_l["dur"]
        d, i = arbre.query(pts, distance_upper_bound=12.0)
        ok = np.isfinite(d)
        m = np.zeros(len(pts))
        m[ok] = lisse(demi[i[ok]] + max(pas * 0.6, 0.9), demi[i[ok]] * 0.6, d[ok])
        couche("terre", m.reshape(X.shape) * ~mouille)
        if route is not None:
            route = route[f]
            couche("terre", lisse(s.route_demi + max(pas * 0.6, 0.9), s.route_demi * 0.6, route) * ~mouille)
        ville = s.lin((s.milieu == s.monde["milieux"].index("industrie")).astype(np.float32), X, Y)
        arbre, zl, demi, rail = s.arbres_l["terre"]
        d = arbre.query(pts, distance_upper_bound=12.0)[0].reshape(X.shape)
        couche("pave", lisse(4.0, 2.4, d) * ville)
        # voisin moins détaillé : le bord suit sa ligne (un point tous les 10 m), sans fente
        g = int(round(s.cfg["terrain"]["pas_decor_m"] / pas))
        for bord in grossiers:
            f2 = {"ouest": np.s_[:, 0], "est": np.s_[:, -1], "sud": np.s_[0, :], "nord": np.s_[-1, :]}[bord]
            ligne = hz[f2]
            k2 = np.arange(len(ligne))
            hz[f2] = np.interp(k2, k2[::g], ligne[::g])
        P[k["herbe"]] += reste
        P /= np.maximum(P.sum(axis=0), 1e-6)
        poids = np.round(P * 255).astype(np.uint8)
        teinte = np.dstack([s.lin(s.teinte[:, :, c], X, Y) for c in range(3)])
        if route is not None:                                                  # la couleur que carte_monde peint sous ses routes
            teinte += (np.array((222, 196, 148), np.float32) - teinte) * (lisse(14.5, 5.5, route) * ~mouille)[..., None]
        return (np.round(hz * 100).astype(np.int32), np.moveaxis(poids, 0, 2), np.round(np.clip(teinte, 0, 255)).astype(np.uint8))

    def eaux(s, boite):
        pas = s.cfg["eau"]["pas_m"]
        X, Y = s.grille(boite, pas)
        m = s.lin(s.mouille, X, Y)
        Xc, Yc = (X[:-1, :-1] + X[1:, 1:]) / 2, (Y[:-1, :-1] + Y[1:, 1:]) / 2
        cases = np.maximum(np.maximum(m[:-1, :-1], m[1:, 1:]), np.maximum(m[1:, :-1], m[:-1, 1:])) > 0.02
        cases |= s.lin(s.mouille, Xc, Yc) > 0.02
        # au bord, la nappe passe sous la berge jusqu'à ce que le terrain ressorte : c'est le terrain qui dessine la rive, pas les cases de 10 m.
        # Recherche tous les 2,5 m, de proche en proche depuis l'eau : par cases de 10 m, la nappe franchissait une crête étroite et
        # ressortait en l'air de l'autre côté (lac gelé, 30 m au-dessus du versant)
        niv = s.lin(s.niveau, X, Y)
        coins = np.stack([niv[:-1, :-1], niv[1:, 1:], niv[1:, :-1], niv[:-1, 1:]])
        pentu = np.ptp(coins, axis=0) > 0.5                     # pas le long d'un torrent : son niveau, pris plus haut, noierait la berge et la voie
        q = 4
        marge = 3 * q
        Xf, Yf = s.grille([boite[0] - 3 * pas, boite[1] - 3 * pas, boite[2] + 3 * pas, boite[3] + 3 * pas], pas / q)
        eau_f = s.lin(s.mouille, Xf, Yf) > 0.5
        bas = s.brut(Xf, Yf) < s.lin(s.niveau, Xf, Yf) + 0.1
        noye = (ndi.binary_propagation(eau_f, mask=bas | eau_f) & ndi.binary_dilation(eau_f, np.ones((3, 3), bool), iterations=marge))[marge:-marge, marge:-marge]
        dans = np.zeros_like(cases)
        for a in range(q + 1):
            for b in range(q + 1):
                dans |= noye[a:a + noye.shape[0] - q:q, b:b + noye.shape[1] - q:q]
        cases |= dans & ~pentu
        if s.cfg["vieux_carre"]["actif"]:                                       # la ville a son eau et sa berge
            # façades et non sol : sous la rue de ceinture, l'eau reste (5 cm dessous), sinon une bande à sec borde la ville
            # (même raison au bord du rectangle d'eau de la ville : seules les cases entièrement dedans sont ôtées)
            fleuve = s.dans_ville(X, Y, "emprise_eau")
            hors = s.dans_ville(Xc, Yc, sol=False) | s.dans_zones(Xc, Yc) | s.dans_zones(Xc, Yc, True)
            hors |= fleuve[:-1, :-1] & fleuve[1:, 1:] & fleuve[1:, :-1] & fleuve[:-1, 1:]
            for Z in s.zones:                                   # zone à relief et eaux : n'ôter que les cases entièrement dedans, sinon
                if "grille" in Z and Z.get("eau"):                       # des dents de scie à sec (cases de 10 m le long d'un bord en biais)
                    d = s.dist_zone(Z, X, Y) <= 0
                    hors &= ~((s.dist_zone(Z, Xc, Yc) <= 0) & ~(d[:-1, :-1] & d[1:, 1:] & d[1:, :-1] & d[:-1, 1:]))
            cases &= ~hors
        if not cases.any():
            return None
        i, j = s.gi(Xc, Yc)
        # le genre de l'eau la plus proche : là où un quartier a élargi l'eau, la carte n'en donne pas (0), et l'on prenait celui des lacs
        genre = ndi.map_coordinates(s.genre_pres, [i, j], order=0, mode="nearest").astype(np.uint8)
        return np.round(s.lin(s.niveau, X, Y) * 100).astype(np.int32), np.where(cases, genre, 0).astype(np.uint8)

    def categories(s):
        """Tous les blocs de la grille de carte_blocs (îles comprises) : jouable, décor ou mer."""
        blocs = carte_blocs.mesurer(s.monde, {"h": s.h, "eau": s.eau, "genre": s.genre, "milieu": s.milieu, "bati": s.bati}, s.pois)
        k_iles = s.monde["milieux"].index("iles") if "iles" in s.monde["milieux"] else -1
        res = {}
        for lig in range(1, carte_blocs.LIG_MAX + 1):
            for c in range(carte_blocs.COL_MIN, carte_blocs.COL_MAX):
                ident = carte_blocs.nom_bloc(c, lig)
                boite = list(carte_blocs.boite(c, lig))
                b = blocs.get(ident)
                X, Y = np.meshgrid(np.linspace(boite[0], boite[2], 26), np.linspace(boite[1], boite[3], 26))
                terre = s.lin(s.mouille, X, Y) < 0.5
                i, j = s.gi(X[terre], Y[terre])
                sur_ile = k_iles >= 0 and bool((s.milieu[np.clip(np.round(i).astype(int), 0, s.NY - 1), np.clip(np.round(j).astype(int), 0, s.NX - 1)] == k_iles).any())
                if b:
                    categorie, zones = {"jouable": "jouable", "décor": "decor"}[b["categorie"]], list(b["zones"])
                else:
                    dans_grille = 0 <= c < carte_blocs.COLS and lig <= carte_blocs.LIGS
                    if not (dans_grille or terre.any() or ident in s.P):
                        continue                                        # pleine mer au large : le plan d'eau général suffit
                    categorie, zones = ("jouable" if terre.any() else "mer"), []
                if sur_ile:
                    categorie, zones = "jouable", [18]
                res[ident] = {"boite": boite, "categorie": categorie, "zones": zones}
        return res

    def bloc(s, ident, info, voisins=()):
        """Toutes les parties d'un bloc : {nom: (empreinte, fichier, écrivain)}."""
        boite, cat = info["boite"], info["categorie"]
        parties, comptes = {}, {}
        sol = None
        if cat == "mer" and ident in s.P:
            cat = "decor"
        if cat != "mer":
            pas = s.cfg["terrain"]["pas_jouable_m" if cat == "jouable" else "pas_decor_m"]
            z, poids, teinte = s.terrain(boite, pas, voisins if cat == "jouable" else ())
            sol = (z, pas)
            trou = {"trou": s.trou} if s.trou is not None and s.trou.any() else {}
            parties["terrain"] = (empreinte(z, poids, teinte, pas, cat, "4 UV", *trou.values()), "terrain.npz",
                                  lambda f, z=z, p=poids, t=teinte, q=pas, o=trou: np.savez_compressed(f, z_cm=z, poids=p, teinte=t, pas=q, **o))
            comptes["triangles_terrain"] = int(2 * (z.shape[0] - 1) * (z.shape[1] - 1) + 8 * (z.shape[0] - 1))
            comptes["altitude"] = [int(z.min() // 100), int(z.max() // 100)]
        eau = s.eaux(boite)
        if eau is not None:
            parties["eau"] = (empreinte(*eau), "eau.npz", lambda f, e=eau: np.savez_compressed(f, z_cm=e[0], genre=e[1]))
            comptes["triangles_eau"] = int(2 * (eau[1] > 0).sum())
        if ident in s.blocs_voie and cat != "mer":
            meta, tab = s.blocs_voie[ident]
            parties["voie"] = (empreinte(meta, *(q for k in sorted(tab) for q in (k, np.asarray(tab[k]))), s.formes_voie), "voie.npz",
                               lambda f, m=meta, q=tab: socle_voie.ecrire_npz(f, m, q))
        poses = s.P.get(ident)
        if poses:
            data = {}
            for modele in sorted(poses):
                l = sorted(poses[modele])
                e = s.catalogue[modele]
                if sol is not None and e["categorie"] != "ouvrage" and modele not in ("pilotis", "flottante", "coque", "bac"):
                    a = np.array(l, float)
                    demi = (a[:, 4], a[:, 5], a[:, 3]) if e["categorie"] in ("bati", "public") else None
                    a[:, 2] = np.round(s.pose_au_sol(sol[0], sol[1], boite, a[:, 0], a[:, 1], a[:, 2], demi, modele in FLOTTANTS), 2)
                    l = a.tolist()
                d = {"mode": "dim" if e["categorie"] in ("bati", "public", "ouvrage") or modele == "bac" else "echelle", "poses": l}
                if e["cassable"]:
                    d["ids"] = [hashlib.sha1(("%s|%.1f|%.1f" % (modele, q[0], q[1])).encode()).hexdigest()[:12] for q in l]
                data[modele] = d
            texte = json.dumps(data, separators=(",", ":"))
            parties["poses"] = (empreinte(data), "poses.json", lambda f, t=texte: f.write_text(t, encoding="utf-8"))
            comptes["instances"] = sum(len(d["poses"]) for d in data.values())
            comptes["instances_solides"] = sum(len(d["poses"]) for m, d in data.items() if s.catalogue[m]["collision"])
            comptes["cassables"] = sum(len(d["poses"]) for m, d in data.items() if s.catalogue[m]["classe_destruction"] not in (None, "vehicule"))
            comptes["vehicules"] = sum(len(d["poses"]) for m, d in data.items() if s.catalogue[m]["classe_destruction"] == "vehicule")
        x0, y0, x1, y1 = boite
        lim = s.lim[(s.lim[:, 0] >= x0) & (s.lim[:, 0] < x1) & (s.lim[:, 1] >= y0) & (s.lim[:, 1] < y1)]
        if len(lim):
            l = np.round(lim, 2).tolist()
            parties["limites"] = (empreinte(l), "limites.json", lambda f, l=l: f.write_text(json.dumps(l, separators=(",", ":")), encoding="utf-8"))
            comptes["limites"] = len(l)
        lignes = []
        for g, demi, dur, p in s.lignes:
            if p[:, 0].max() < x0 or p[:, 0].min() > x1 or p[:, 1].max() < y0 or p[:, 1].min() > y1:
                continue
            q = resserre(p, 4.0)
            dedans = (q[:, 0] >= x0) & (q[:, 0] <= x1) & (q[:, 1] >= y0) & (q[:, 1] <= y1)
            lab, n = ndi.label(dedans)
            for k in range(1, n + 1):
                morceau = q[lab == k]
                if len(morceau) > 1:
                    lignes.append({"genre": g, "pts": np.round(morceau, 1).tolist()})
        if lignes:
            parties["lignes"] = (empreinte(lignes), "lignes.json",
                                 lambda f, l=lignes: f.write_text(json.dumps(l, separators=(",", ":")), encoding="utf-8"))
        # ------------------------------------------- peuplement
        def partie(nom, data, vide):
            if vide:
                return
            texte = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
            parties[nom] = (empreinte(data), nom + ".json", lambda f, t=texte: f.write_text(t, encoding="utf-8"))

        if cat != "mer":
            veg = s.vie.vegetation(ident, boite)
            if s.arbre_routes is not None:                 # après les tirages : les plantes restantes ne bougent pas
                for k in list(veg):
                    ote = s.pres_route([p[0] for p in veg[k]], [p[1] for p in veg[k]], s.route_demi + 1.0)
                    veg[k] = [p for p, o in zip(veg[k], ote) if not o]
                    if not veg[k]:
                        del veg[k]
            if sol is not None:
                for k, l in veg.items():
                    a = np.array(l, float)
                    a[:, 2] = np.round(s.pose_au_sol(sol[0], sol[1], boite, a[:, 0], a[:, 1], a[:, 2], flotte=k in FLOTTANTS), 2)
                    veg[k] = a.tolist()
            partie("vegetation", veg, not veg)
            comptes["sous_etage"] = sum(len(v) for v in veg.values())
        habitants = s.vie.dans(s.vie.gens, boite, "chez")
        vivant = {"faune": s.vie.faune(ident, boite, info["zones"]) if cat != "mer" else [],
                  "betes": s.vie.dans(s.vie.betes, boite), "habitants": habitants, "passants": s.vie.passants(ident, boite, lignes)}
        partie("vie", vivant, not any(vivant.values()))
        comptes["habitants"] = len(habitants)
        comptes["animaux"] = sum(g["nombre"] for g in vivant["faune"] + vivant["betes"])
        plat = {m: d["poses"] for m, d in data.items()} if poses else {}
        if cat != "mer":
            sons = s.vie.sons(ident, boite, plat)
            partie("sons", sons, not (sons["fond"] or sons["sources"]))
            lum = s.vie.lumieres(ident, boite, plat)
            partie("lumieres", lum, not lum)
            comptes["lumieres"] = len(lum)
        return cat, parties, comptes


def fichier_de(nom):
    return nom + (".npz" if nom in ("terrain", "eau", "voie") else ".json")


def exporter(sortie=SORTIE, fiches=(), a_blanc=False, carte=CARTE):
    s = Socle(fiches, carte)
    cats = s.categories()
    sortie = Path(sortie)
    fm = sortie / "manifeste.json"
    avant = json.loads(fm.read_text(encoding="utf-8"))["blocs"] if fm.exists() else {}
    apres, change = {}, {}
    gros = {(round(i["boite"][0]), round(i["boite"][1])) for k, i in cats.items() if i["categorie"] == "decor" or (i["categorie"] == "mer" and k in s.P)}
    for n, (ident, info) in enumerate(cats.items(), 1):
        x, y = round(info["boite"][0]), round(info["boite"][1])
        voisins = [nom for nom, q in (("ouest", (x - B, y)), ("est", (x + B, y)), ("sud", (x, y - B)), ("nord", (x, y + B))) if q in gros]
        cat, parties, comptes = s.bloc(ident, info, voisins)
        if not parties:
            continue
        d = sortie / "blocs" / ident
        anciens = avant.get(ident, {}).get("empreintes", {})
        for nom, (e, fichier, ecrire) in parties.items():
            if anciens.get(nom) != e or not (d / fichier).exists():
                change.setdefault(ident, []).append(nom)
                if not a_blanc:
                    d.mkdir(parents=True, exist_ok=True)
                    ecrire(d / fichier)
        for nom in set(anciens) - set(parties):
            change.setdefault(ident, []).append("-" + nom)
            if not a_blanc:
                (d / fichier_de(nom)).unlink(missing_ok=True)
        apres[ident] = {"boite": info["boite"], "categorie": cat, "zones": info["zones"],
                        "empreintes": {k: v[0] for k, v in parties.items()}, "comptes": comptes}
        if n % 200 == 0:
            note("blocs : %d / %d" % (n, len(cats)))
    for ident in set(avant) - set(apres):
        change[ident] = ["-" + k for k in avant[ident]["empreintes"]]
        if not a_blanc:
            for f in (sortie / "blocs" / ident).glob("*"):
                f.unlink()
    v = s.cfg["vieux_carre"]
    man = {"version": VERSION, "taille_bloc_m": B, "couches": COUCHES,
           "repere": {"note": "coordonnées de la carte, mètres ; vers Unreal : retirer c_carte, tourner de -theta, ajouter c_ville, puis X=100u, Y=-100v",
                      "theta": s.vc_theta, "c_carte": s.vc_c_carte.tolist(), "c_ville": s.vc_c_ville.tolist()},
           "vieux_carre": {"actif": v["actif"], "niveau": v["niveau"]}, "jupe_m": s.cfg["terrain"]["jupe_m"],
           "fiches_posees_ici": [p["id"] for p in s.neuves],
           "limites": {"note": "les murs par bloc sont des murs de profondeur : ils arrêtent le marcheur, pas les bateaux ; le bord du monde arrête tout",
                       "bord_du_monde": [round(s.X0 + s.bord), round(s.Y0 + s.bord), round(s.X0 + (s.NX - 1) * s.PAS - s.bord), round(s.Y0 + (s.NY - 1) * s.PAS - s.bord)]},
           "emprise_carte": [s.X0, s.Y0, s.X0 + (s.NX - 1) * s.PAS, s.Y0 + (s.NY - 1) * s.PAS],
           "meteo": s.vie.R["meteo"], "blocs": apres}
    if not a_blanc:
        sortie.mkdir(parents=True, exist_ok=True)
        (sortie / "dernier_changement.json").write_text(json.dumps(change, indent=1), encoding="utf-8")
        texte = json.dumps(man, ensure_ascii=False, separators=(",", ":"))
        if not fm.exists() or fm.read_text(encoding="utf-8") != texte:
            fm.write_text(texte, encoding="utf-8")
    note("export%s : %d blocs, %d changés" % (" à blanc" if a_blanc else "", len(apres), len(change)))
    return man, change, s


def apercu(sortie, ids, fichier):
    """Vue de dessus de quelques blocs exportés (ombrage, sol, eau, bâti, objets) : pour regarder sans Unreal."""
    sortie = Path(sortie)
    man = json.loads((sortie / "manifeste.json").read_text(encoding="utf-8"))["blocs"]
    cat = catalogue.modeles()
    coul = np.array([(116, 146, 70), (104, 90, 52), (168, 138, 100), (128, 122, 116), (222, 204, 150), (92, 96, 66), (240, 244, 250), (196, 176, 80), (120, 110, 104)], float)
    boites = [man[i]["boite"] for i in ids]
    X0, Y0 = min(b[0] for b in boites), min(b[1] for b in boites)
    X1, Y1 = max(b[2] for b in boites), max(b[3] for b in boites)
    E = 1.0                                                                  # pixel par mètre
    im = Image.new("RGB", (int((X1 - X0) * E), int((Y1 - Y0) * E)), (20, 40, 70))
    px = lambda x, y: ((x - X0) * E, (Y1 - y) * E)
    for i in ids:
        x0, y0, x1, y1 = man[i]["boite"]
        d = sortie / "blocs" / i
        if (d / "terrain.npz").exists():
            t = np.load(d / "terrain.npz")
            z, p, pas = t["z_cm"] / 100.0, t["poids"] / 255.0, float(t["pas"])
            gy, gx = np.gradient(z, pas)
            om = np.clip((0.6 * gx - 0.45 * gy + 0.66) / np.sqrt(gx ** 2 + gy ** 2 + 1), 0, 1)
            rgb = (p @ coul) * (0.35 + 0.95 * om)[..., None]
            if (d / "eau.npz").exists():
                e = np.load(d / "eau.npz")
                niv = ndi.zoom(e["z_cm"] / 100.0, z.shape[0] / e["z_cm"].shape[0], order=1)[:z.shape[0], :z.shape[1]]
                g = ndi.zoom(np.pad(e["genre"], ((0, 1), (0, 1)), mode="edge"), z.shape[0] / (e["genre"].shape[0] + 1), order=0)[:z.shape[0], :z.shape[1]]
                eau = (g > 0) & (z < niv - 0.02)
                rgb[eau] = (60, 110, 130)
            a = Image.fromarray(np.clip(rgb[::-1], 0, 255).astype(np.uint8)).resize((int(B * E), int(B * E)), Image.BILINEAR)
            im.paste(a, tuple(int(v) for v in px(x0, y1)))
    dr = ImageDraw.Draw(im)
    for i in ids:
        f = sortie / "blocs" / i / "poses.json"
        if not f.exists():
            continue
        for modele, d in json.loads(f.read_text()).items():
            e = cat[modele]
            for x, y, z, cap, a, b, c in d["poses"]:
                q = px(x, y)
                if d["mode"] == "dim":
                    ca, sa = math.cos(cap), math.sin(cap)
                    coins = [px(x + ca * u * a / 2 - sa * v * b / 2, y + sa * u * a / 2 + ca * v * b / 2) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                    dr.polygon(coins, fill=(150, 70, 50) if e["categorie"] != "ouvrage" else (180, 160, 130), outline=(40, 20, 10))
                elif e["categorie"] == "vegetation":
                    r = e["dim"][0] * a / 2 * E * 0.7
                    dr.ellipse([q[0] - r, q[1] - r, q[0] + r, q[1] + r], outline=(40, 78, 34))
                else:
                    dr.rectangle([q[0] - 1, q[1] - 1, q[0] + 1, q[1] + 1], fill=(255, 60, 200) if e["cassable"] else (255, 230, 60))
    for i in ids:
        x0, y0, x1, y1 = man[i]["boite"]
        dr.rectangle([*px(x0, y1), *px(x1, y0)], outline=(255, 255, 255))
        q = px(x0, y1)
        dr.text((q[0] + 4, q[1] + 4), i, fill=(255, 255, 255))
    im.save(fichier)
    note("aperçu : %s" % fichier)


if __name__ == "__main__":
    import argparse
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--a-blanc", action="store_true")
    a.add_argument("--fiches", nargs="*", default=[])
    a.add_argument("--sortie", default=str(SORTIE))
    a.add_argument("--carte", default=str(CARTE), help="dossier de monde.npz et monde.json (essais)")
    a.add_argument("--apercu", help="blocs à dessiner, séparés par des virgules (après export)")
    o = a.parse_args()
    man, change, _ = exporter(o.sortie, o.fiches, o.a_blanc, o.carte)
    if o.apercu:
        apercu(o.sortie, o.apercu.split(","), Path(o.sortie) / "apercu.png")
