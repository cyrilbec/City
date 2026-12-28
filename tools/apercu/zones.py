"""Des sorties d'un atelier (plan, semis, décor) au « manifeste » que la page lit : des blocs binaires rangés par empreinte dans
out/apercu/blocs, refaits seulement quand leur source change. Repère du plan : mètres, x est, y nord, z haut ; three : (x, z, -y)."""
import ast
import hashlib
import io
import json
import math
import os
import threading
import time
from pathlib import Path

import numpy as np

import modeles

RACINE = Path(__file__).resolve().parents[2]
CACHE = RACINE / "out" / "apercu"
BLOCS = CACHE / "blocs"
M5 = RACINE / "out" / "migration" / "m5_monts"
ATELIERS = RACINE / "out" / "secteurs"                     # résultat des ateliers des quartiers (tools/secteurs.py)
DATA = RACINE / "unreal" / "VieuxCarre" / "Data"           # n'y restent que vues.json et grille.bin

ZONES = {
    "monts": dict(titre="Monts de la Brume — nouveau quartier (grande carte)", plan=M5 / "sortie" / "plan", pose=M5 / "place.json",
                  decor=M5 / "sortie" / "Data" / "montagne.json", vues=M5 / "sortie" / "Data" / "vues.json", inst=M5 / "sortie" / "Data" / "inst"),
    "monts_jeu": dict(titre="Monts de la Brume — quartier du jeu actuel", plan=RACINE / "out" / "montagne" / "plan", pose=None,
                      decor=ATELIERS / "montagne" / "plat.json", vues=DATA / "montagne" / "vues.json", inst=ATELIERS / "montagne" / "inst"),
}
# Les zones plates : des copies (json), des maillages posés tels quels, des boîtes de collision ; sol = grille du plan ou plat.
FLEUVE = RACINE / "out" / "migration" / "m5_fleuve"
BAYOU_UE = RACINE / "out" / "bayou" / "ue"
BORDS = RACINE / "out" / "migration" / "m4" / "bords"
ZONES["fleuve"] = dict(titre="Route du fleuve (quartier calé sur la carte)", genre="plate", copies=FLEUVE / "fleuve.json", terrain=FLEUVE / "terrain.npz",
                       vues=DATA / "fleuve" / "vues.json", fbx=[FLEUVE / "ue" / "fbx", BAYOU_UE / "fbx"],
                       matieres=[BAYOU_UE, FLEUVE / "ue"], fixes=("fv_route_",), eau="fv_eau",
                       sol=dict(bas=-60.0, pre=[0.78, 1.04, 0.66]), lumiere=1.5)
ZONES["garden"] = dict(titre="Garden District et ses bords", genre="plate", copies=ATELIERS / "garden" / "plat.json", vues=DATA / "garden" / "vues.json",
                       fbx=[BAYOU_UE / "fbx"], matieres=[BAYOU_UE], bords=BORDS,
                       sol=dict(bas=-60.0, pre=[0.70, 1.02, 0.62]), lumiere=2.6, plat=dict(z=-0.55, emprise=(-440, -300, 440, 300)))
# Les zones naturelles (tools/nature) : ce que l'import d'Unreal lit, out/zones/<nn>/ue ; sol du socle de la grande carte.
for _n, _t, _s in (("09", "Prairies fleuries", dict(bas=-60.0, pre=[0.80, 0.98, 0.62], frais=0.85)), ("03", "Forêt des géants : la clairière des anciens", None)):
    ZONES[{"09": "prairies", "03": "geants"}[_n]] = dict(titre=_t, genre="nature", ue=RACINE / "out" / "zones" / _n / "ue", sol=_s)
# premiers de la liste des lieux (demande : la cascade et la chapelle)
PRIORITE = ("07_cascade", "12_pre_chapelle", "22_chapelle_dedans", "01_belvedere_matin", "04_lac_reflet")
SOL = (("forest_leaves_02", "litiere"), ("aerial_grass_rock", "pre"), ("rocky_trail_02", "sentier"), ("dry_river_pebbles", "galets"),
       ("rock_boulder_dry", "roche"), ("mossy_rock", "mousse"), ("forrest_ground_01", "terre"), ("river_small_rocks", "cailloux"))


def depot(octets):
    BLOCS.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha1(octets).hexdigest()[:20]
    f = BLOCS / h
    if not f.exists():
        t = BLOCS / (h + ".tmp")
        t.write_bytes(octets)
        t.replace(f)
    else:
        os.utime(f)                                        # encore utile : la purge du serveur regarde la date
    return h


def existe(h):
    return (BLOCS / h).exists()


def disponible(nom):
    d = ZONES[nom]
    if d.get("genre") == "nature":
        return (d["ue"] / "pose" / "pose.bin").exists() and (d["ue"] / "manifeste.json").exists()
    if d.get("genre") == "plate":
        return d["copies"].exists() and all(d[k].exists() for k in ("terrain",) if k in d)
    return (d["plan"] / "terrain.npz").exists() and d["decor"].exists()


def creer(nom):
    return dict(plate=ZonePlate, nature=ZoneNature).get(ZONES[nom].get("genre"), Zone)(nom)


def dossiers_fbx():
    return [RACINE / "out" / "montagne" / "ue" / "fbx"] + sorted(M5.glob("passe_*/sortie/ue/fbx")) + [d for d in (M5 / "sortie" / "ue" / "fbx",) if d.exists()]


def lit_npz(f):
    """Lu d'un coup puis fermé : ne jamais tenir un fichier qu'un atelier voudrait réécrire."""
    z = np.load(io.BytesIO(Path(f).read_bytes()))
    return {k: z[k] for k in z.files}


def lit_json(f):
    return json.loads(Path(f).read_text(encoding="utf-8"))


def constantes_plan():
    """La cascade et la pose des groupes, lues dans le texte de montagne_plan.py (sans l'exécuter)."""
    out = {}
    for n in ast.parse((RACINE / "tools" / "montagne_plan.py").read_text(encoding="utf-8")).body:
        if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and n.targets[0].id in ("CHUTE", "CARTE_GROUPES"):
            if n.targets[0].id == "CHUTE":
                out["CHUTE"] = {k.arg: ast.literal_eval(k.value) for k in n.value.keywords}
            else:
                out["CARTE_GROUPES"] = ast.literal_eval(n.value)
    return out


def source_loin(nom):
    """Le vrai arbre dont l'image remplace un modèle « de loin » du plan."""
    if not nom.startswith("mt_loin_"):
        return None
    if "sapin" in nom:
        return "mt_sapin_b" if nom.endswith(("b", "d")) else "mt_sapin_a"
    if "nu" in nom.split("_"):
        return "mt_feuillu_nu"
    return "mt_feuillu_c" if nom.endswith(("b", "d")) else "mt_feuillu_a"


class Zone:
    def __init__(s, nom):
        s.nom, s.def_ = nom, ZONES[nom]
        s.verrou = threading.Lock()
        s.couches = {}          # nom -> (empreinte des sources, valeur)
        s.manifeste = None
        s.precedent = None
        s.version = 0
        s.etat_brut = None          # données lisibles gardées pour compter les changements
        # un cache par zone : les numéros de couche de texture n'ont de sens que dans la liste qui les a donnés
        s.modeles = modeles.Modeles(CACHE / f"modeles_{nom}.json", s.dossiers, depot, existe, s.tables())

    def dossiers(s):
        return dossiers_fbx()

    def tables(s):
        return [d.parent for d in s.dossiers()]

    # ------------------------------------------------------------ sources
    def fichiers(s):
        d = s.def_
        f = [d["plan"] / n for n in ("terrain.npz", "lac.npz", "socle_8.npz")] + [d["decor"], d["vues"]]
        f += sorted(d["inst"].glob("*.bin"))
        if d["pose"]:
            f.append(d["pose"])
        return [p for p in f if p.exists()]

    def disponible(s):
        return disponible(s.nom)

    # ------------------------------------------------------------ conversion
    def terrain(s, T, pose):
        """Grilles d'altitude, de la plus fine à la plus lointaine ; chacune est trouée là où une plus fine la couvre."""
        def grille(H, x0, y0, pas, trou=None, masques=None):
            ny, nx = H.shape
            g = dict(nx=nx, ny=ny, x0=float(x0), y0=float(y0), pas=float(pas), trou=trou, h=depot(np.ascontiguousarray(H, np.float32).tobytes()))
            if masques is not None:
                g["masques"] = depot(masques.tobytes())
            return g

        def rect(g):
            return [g["x0"], g["y0"], g["x0"] + g["pas"] * (g["nx"] - 1), g["y0"] + g["pas"] * (g["ny"] - 1)]

        x0, y0, pas = T["pres_g"]
        zero = np.zeros(T["pres"].shape, np.uint8)
        m = np.stack([T.get(k, zero) for k in ("sentier", "pre", "humide", "roc")], -1).astype(np.uint8)
        G = [grille(T["pres"], x0, y0, pas, masques=m)]
        socle = s.def_["plan"] / "socle_8.npz"
        if pose and socle.exists():
            q = lit_npz(socle)
            boite = json.loads(str(q["cle"]).split("]")[0] + "]")
            ox, oy = pose["origine_carte"]
            G.append(grille(q["h"] - pose["place"]["z"], boite[0] - ox, boite[1] - oy, 8.0, trou=rect(G[0])))
        else:
            x0, y0, pas = T["milieu_g"]
            G.append(grille(T["milieu"], x0, y0, pas, trou=rect(G[0])))
            x0, y0, pas = T["loin_g"]
            G.append(grille(T["loin"][::2, ::2], x0, y0, pas * 2, trou=rect(G[1])))
        return G

    def lac(s, T, D):
        """Les cases d'eau du lac (géométrie en plan : x, y, 0), avec profondeur et proximité du bord."""
        x0, y0, pas = T["pres_g"]
        H = T["pres"].astype(np.float64)
        ny, nx = H.shape
        f = s.def_["plan"] / "lac.npz"
        p = 4.0
        if f.exists():
            L = lit_npz(f)
            gx, gy, lp = L["g"]
            X, Y = np.meshgrid(np.arange(gx, gx + lp * (L["d"].shape[1] - 1) + 0.1, p), np.arange(gy, gy + lp * (L["d"].shape[0] - 1) + 0.1, p))
            d = L["d"][np.clip(np.round((Y - gy) / lp).astype(int), 0, L["d"].shape[0] - 1), np.clip(np.round((X - gx) / lp).astype(int), 0, L["d"].shape[1] - 1)]
        elif "lac" in D:
            C = np.array(D["lac"]["contour"], float)
            X, Y = np.meshgrid(np.arange(C[:, 0].min() - 40, C[:, 0].max() + 40, p), np.arange(C[:, 1].min() - 40, C[:, 1].max() + 40, p))
            dedans = np.zeros(X.shape, bool)
            dmin = np.full(X.shape, 1e9)
            for a, b in zip(C, np.roll(C, -1, 0)):
                if a[1] != b[1]:
                    dedans ^= ((a[1] > Y) != (b[1] > Y)) & (X < a[0] + (Y - a[1]) * (b[0] - a[0]) / (b[1] - a[1]))
                ab = b - a
                t = np.clip(((X - a[0]) * ab[0] + (Y - a[1]) * ab[1]) / max(ab @ ab, 1e-9), 0, 1)
                dmin = np.minimum(dmin, np.hypot(X - a[0] - t * ab[0], Y - a[1] - t * ab[1]))
            d = np.where(dedans, -dmin, dmin)
        else:          # ancien décor sans contour : l'ellipse du plan, élargie (le terrain en dessine les rives)
            X, Y = np.meshgrid(np.arange(-160, 500, p), np.arange(-220, 190, p))
            a_ = math.radians(12)
            u = (X - 170) * math.cos(a_) + (Y + 20) * math.sin(a_)
            v = -(X - 170) * math.sin(a_) + (Y + 20) * math.cos(a_)
            d = (np.hypot(u / 270, v / 150) - 1.12) * 150
        dedans = (X >= x0) & (X <= x0 + pas * (nx - 1)) & (Y >= y0) & (Y <= y0 + pas * (ny - 1))
        h = np.where(dedans, H[np.clip(np.round((Y - y0) / pas).astype(int), 0, ny - 1), np.clip(np.round((X - x0) / pas).astype(int), 0, nx - 1)], np.minimum(-d * 0.2, 0.0))
        eau = (d < 5.0) & (h < 0.6)
        n_, m_ = X.shape
        idx = np.arange(n_ * m_).reshape(n_, m_)
        q = eau[:-1, :-1] | eau[:-1, 1:] | eau[1:, :-1] | eau[1:, 1:]
        a, b, c, e = idx[:-1, :-1][q], idx[:-1, 1:][q], idx[1:, 1:][q], idx[1:, :-1][q]
        F = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, e], 1)])
        u, F = np.unique(F, return_inverse=True)
        V = np.stack([X.ravel()[u], Y.ravel()[u], np.zeros(len(u))], 1).astype(np.float32)
        col = np.stack([np.clip(-h.ravel()[u] / 8.0, 0, 1), np.clip(1 - np.abs(d.ravel()[u]) / 8.0, 0, 1), np.zeros(len(u))], 1).astype(np.float32)
        return dict(h=depot(V.tobytes() + col.tobytes() + F.astype(np.uint32).tobytes()), nv=len(V), ni=F.size)

    @staticmethod
    def maillage(V, UV, C, F):
        V = np.asarray(V, np.float32)
        P = np.stack([V[:, 0], V[:, 2], -V[:, 1]], 1).astype(np.float32)
        return dict(h=depot(P.tobytes() + np.asarray(UV, np.float32).tobytes() + np.asarray(C, np.float32).tobytes() + np.asarray(F, np.uint32).tobytes()),
                    nv=len(P), ni=int(np.asarray(F).size))

    def rivieres(s, T):
        V, UV, C, F, n = [], [], [], [], 0
        for nom in ("torrent", "ruisseau_bas", "ruisseau_haut", "emissaire"):
            R = T.get(nom)
            if R is None or len(R) < 3 or abs(R[0, 0]) > 5e4:
                continue
            ds = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(R[:, :2], axis=0), axis=1))])
            d = np.arange(0, ds[-1], 1.0)
            Q = np.stack([np.interp(d, ds, R[:, k]) for k in range(4)], 1)
            t = np.gradient(Q[:, :2], axis=0)
            t /= np.linalg.norm(t, axis=1)[:, None] + 1e-9
            nn = np.stack([-t[:, 1], t[:, 0]], 1)
            pente = np.clip(-np.gradient(Q[:, 2]) * 5.0, 0, 1)
            k = 7
            u = np.linspace(-1, 1, k)
            XY = Q[:, None, :2] + nn[:, None, :] * (u[None, :] * (Q[:, 3] * 1.15)[:, None])[..., None]
            Z = np.repeat(Q[:, 2:3], k, 1) + 0.02
            V.append(np.concatenate([XY, Z[..., None]], 2).reshape(-1, 3))
            UV.append(np.stack([u[None, :] * Q[:, 3:4] * 1.15, np.repeat(d[:, None], k, 1)], 2).reshape(-1, 2))
            C.append(np.stack([np.repeat(pente[:, None], k, 1), np.repeat(np.abs(u)[None], len(Q), 0), np.zeros((len(Q), k))], 2).reshape(-1, 3))
            idx = np.arange(len(Q) * k).reshape(len(Q), k) + n
            a, b, c_, e = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()
            F.append(np.concatenate([np.stack([a, b, c_], 1), np.stack([a, c_, e], 1)]))
            n += idx.size
        if not V:
            return None
        return s.maillage(np.concatenate(V), np.concatenate(UV), np.concatenate(C), np.concatenate(F))

    def chute(s, T, pose):
        """La cascade d'après le profil de montagne_plan (mêmes voiles que tools/montagne_export.py)."""
        K = constantes_plan()
        ch = K["CHUTE"]
        lx, ly = ch["levre"]
        if pose:
            (ax, ay, az), vers, vz, cap, k_, kv = K["CARTE_GROUPES"]["chute"]
            ox, oy = vers[0] - pose["origine_carte"][0], vers[1] - pose["origine_carte"][1]
            c, sn = math.cos(math.radians(cap)), math.sin(math.radians(cap))
        else:
            ax = ay = az = ox = oy = sn = vz = 0.0
            c = k_ = kv = 1.0

        def pose_(x, y):
            dx, dy = (x - ax) * k_, (y - ay) * k_
            return ox + c * dx - sn * dy, oy + sn * dx + c * dy
        Zp = lambda z: vz + (z - az) * kv
        haut = float(az + (T["ruisseau_haut"][-1, 2] - vz) / kv) + 0.05
        prof = [(dy, haut if z is None else (haut + z if z < 0 else z)) for dy, z in ch["profil"]]
        V, UV, C, F, n = [], [], [], [], 0
        r = len(prof) - 1
        filets = ((0.0, 0.2, 1.7, 2.6, 0.0, range(r)), (-0.5, -1.3, 1.1, 2.0, 0.28, range(r)), (0.9, 1.7, 0.9, 1.7, 0.16, range(r)),
                  (-2.3, -4.2, 0.35, 0.9, -0.1, range(2, r)), (2.6, 4.4, 0.45, 1.0, -0.15, range(1, 4)), (3.4, 5.3, 0.3, 0.8, 0.0, range(4, r)), (0.2, -0.3, 2.4, 3.8, -0.3, range(4, r)))
        for f, (x0, x1, w0, w1, av, qui) in enumerate(filets):
            for q in qui:
                (ya, za), (yb, zb) = prof[q], prof[q + 1]
                plat, h = za - zb < 1.5, za - zb
                nv = max(8, int(max(h, abs(yb - ya)) / 0.4))
                nu = max(7, int((w0 + w1) / 0.35)) | 1
                U, v = np.meshgrid(np.linspace(-1, 1, nu), np.linspace(0, 1, nv))
                g = (q + v) / r
                demi = w0 + (w1 - w0) * g
                xc = x0 + (x1 - x0) * g + 0.22 * np.sin(v * 5 + f * 2.1 + q)
                Xs = lx + xc + U * demi * (1 + 0.14 * np.sin(v * 11 + U * 3 + f))
                if plat:
                    Ys = ly + ya + (yb - ya) * v + 0.22 * np.sin(U * 7 + f) * np.sin(v * np.pi)
                    Zs = za + (zb - za) * v + 0.10 * np.sin(U * 9 + v * 13 + f) * np.sin(v * np.pi) + 0.04
                else:
                    Ys = ly + ya + (yb - ya) * np.sin(np.minimum(v * 1.6, 1) * np.pi / 2) - av * np.sin(v * np.pi / 2) + 0.18 * np.sin(U * 13 + f * 2) * v
                    Zs = za - h * v ** 1.55
                poids = v ** 2 if q % 2 == 0 else (1 - v) ** 2
                Ys = Ys + poids * (0.45 * np.sin(1.9 * Xs) + 0.24 * np.sin(4.3 * Xs + 1.3))
                Zs = Zs + poids * (0.24 * np.sin(2.7 * Xs + 0.7) + 0.11 * np.sin(6.1 * Xs))
                X_, Y_ = pose_(Xs.ravel(), Ys.ravel())
                V.append(np.stack([X_, Y_, Zp(Zs.ravel())], 1))
                long_ = np.hypot(Ys - Ys[0], Zs - Zs[0])
                UV.append(np.stack([(U * demi) + f * 7.3 + q * 3.1, long_], 2).reshape(-1, 2))
                coeur = 1 - np.abs(U) ** 2.2
                ecume = np.full_like(v, 0.8) if plat else np.maximum(np.clip((v - 0.62) / 0.38, 0, 1), np.clip(1 - v / 0.07, 0, 1) * 0.6)
                C.append(np.stack([coeur, ecume, np.full_like(v, 1.0 if plat else 0.0)], 2).reshape(-1, 3))
                idx = np.arange(nu * nv).reshape(nv, nu) + n
                a, b, c_, e = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()
                F.append(np.concatenate([np.stack([a, e, c_], 1), np.stack([a, c_, b], 1)]))
                n += idx.size
        # la vasque au pied
        na, nr = 40, 7
        a_ = np.arange(na) / na * 2 * math.pi
        kk = (np.arange(nr + 1) / nr)[:, None]
        x_ = lx + 15.0 * kk * np.cos(a_)[None]
        y_ = np.minimum(ly - 16 + 19.0 * kk * np.sin(a_)[None], ly - 0.6)
        X_, Y_ = pose_(x_.ravel(), y_.ravel())
        Vq = np.stack([X_, Y_, np.full(x_.size, Zp(13.55))], 1)
        vasque = s.maillage(Vq, np.stack([x_.ravel() - lx, y_.ravel() - ly], 1),
                            np.stack([0.75 * np.maximum(0, 1 - np.hypot(x_ - lx, y_ - (ly - 2)) / 5.5).ravel(), np.zeros(x_.size), np.zeros(x_.size)], 1),
                            [t for i in range(nr) for j in range(na) for a, b in ((i * na + j, i * na + (j + 1) % na),) for t in ((a, a + na, b + na), (a, b + na, b))])
        # la bruine : au pied, et un peu à chaque ressaut
        bruine = []
        for (ya, za), (yb, zb), r_, n_, h_ in ((prof[-1], prof[-1], 5.5, 110, 3.6), (prof[2], prof[2], 2.2, 24, 1.3), (prof[4], prof[4], 2.4, 28, 1.5)):
            X_, Y_ = pose_(lx, ly + ya - 0.8)
            bruine.append(dict(p=[float(X_), float(Y_), float(Zp(za))], r=r_, n=n_, h=h_))
        return dict(voiles=s.maillage(np.concatenate(V), np.concatenate(UV), np.concatenate(C), np.concatenate(F)), vasque=vasque, bruine=bruine)

    def semis(s, D):
        """{espèce: tableau (n, 8) : x, y, z, lacet (rad), échelle, teinte, inclinaison (rad), allongement}."""
        E = {}
        for f in sorted(s.def_["inst"].glob("*.bin")):
            b = f.read_bytes()
            if len(b) % 28:
                raise ValueError(f"{f.name} : écriture en cours")
            q = np.frombuffer(b, np.float32).reshape(-1, 7)
            a = np.ones((len(q), 8), np.float32)
            a[:, :7] = q
            a[:, 3], a[:, 6] = np.radians(q[:, 3]), np.radians(q[:, 6])
            E[f.stem] = a
        copies = {k: v for k, v in D["copies"].items() if not k.startswith("/Game")}
        if D.get("roue"):
            copies["mt_moulin_roue"] = [[*D["roue"]["p"], D["roue"]["cap"], 1.0]]
        for nom, poses in copies.items():
            if poses:
                a = np.array([[p[0], p[1], p[2], p[3], p[4], 0.5, 0.0, p[5] if len(p) > 5 else 1.0] for p in poses], np.float32)
                E["d:" + nom] = a
        return E

    def lit(s):
        """Les sources d'une zone de montagne : terrain (T, pour compter les changements), grilles, eau, copies et le reste du manifeste."""
        d = s.def_
        T = lit_npz(d["plan"] / "terrain.npz")
        D = lit_json(d["decor"])
        V = lit_json(d["vues"])["vues"]
        pose = lit_json(d["pose"]) if d["pose"] else None
        E = s.semis(D)
        G = s.terrain(T, pose)
        eau = dict(lac=s.lac(T, D), rivieres=s.rivieres(T), chute=s.chute(T, pose))
        reste = dict(vues=V, boites=D.get("boites", []), lieux=D.get("lieux", []), depart=D.get("depart"),
                     embruns=D.get("embruns", []) + eau["chute"]["bruine"], lampes=D.get("lampes", []))
        if pose:          # où chaque morceau de l'ancien quartier a été posé : pour comparer au même endroit
            reste["groupes"] = [[*a_, vers[0] - pose["origine_carte"][0], vers[1] - pose["origine_carte"][1], vz, cap, k_, kv]
                                for a_, vers, vz, cap, k_, kv in constantes_plan()["CARTE_GROUPES"].values()]
        return T, G, eau, E, reste

    def publie(s, avec_modeles=True, origine=None):
        """Relit les sources et fabrique un nouveau manifeste ; renvoie (manifeste, modèles restant à convertir)."""
        with s.verrou:
            t0 = time.time()
            T, G, eau, E, reste = s.lit()
            especes, restants = {}, []
            for cle, a in E.items():
                nom = cle[2:] if cle.startswith("d:") else cle
                m = s.modeles.en_cache(nom)
                if m is None and avec_modeles:
                    if s.modeles.cle(nom)[0] is not None:
                        restants.append(nom)
                especes[cle] = dict(n=len(a), inst=depot(a.tobytes()), modele=nom)
            for e in especes.values():          # « arbres de loin » : la page montre l'image d'un vrai arbre à leur place
                src = source_loin(e["modele"])
                if src and s.modeles.cle(src)[0] is not None:
                    e["source"] = src
                    if avec_modeles and s.modeles.en_cache(src) is None and src not in restants:
                        restants.append(src)
            noms = sorted({e[k] for e in especes.values() for k in ("modele", "source") if k in e})
            mods = {n: m for n in noms if (m := s.modeles.en_cache(n))}
            sol = []
            for dossier, _ in SOL:
                base = next((b / dossier for b in (RACINE / "assets" / "montagne" / "textures", RACINE / "assets" / "bayou" / "textures", RACINE / "assets" / "textures")
                             if (b / dossier).exists()), None)
                if base is None:
                    sol.append(None)
                    continue
                nor = next((base / n for n in ("nor_dx.jpg", "nor.jpg") if (base / n).exists()), None)
                sol.append([s.image(base / "diff.jpg", 1024), s.image(nor, 1024) if nor else None])
            vues = sorted(reste.pop("vues"), key=lambda v: (PRIORITE.index(v["nom"]) if v["nom"] in PRIORITE else 99, v["nom"]))
            m = dict(zone=s.nom, titre=s.def_["titre"], terrain=G, eau=eau, especes=especes, modeles=mods, textures=[q[1] for q in s.modeles.textures],
                     normales=[q[2] for q in s.modeles.textures], sol=sol, vues=vues, attente=len(restants), **reste)
            s.maj(m, E, T, origine)
            m["conversion_s"] = round(time.time() - t0, 2)
            return m, restants

    def ajoute_modeles(s, restants):
        """Des modèles de plus sont prêts : même monde (on ne relit pas les sources, un plan est peut-être en cours d'écriture)."""
        with s.verrou:
            m = dict(s.manifeste)
            noms = sorted({e[k] for e in m["especes"].values() for k in ("modele", "source") if k in e})
            avant = m["modeles"]
            m["modeles"] = {n: c for n in noms if (c := s.modeles.en_cache(n))}
            refaits = sum(1 for n, c in m["modeles"].items() if n in avant and avant[n]["h"] != c["h"])
            m["textures"] = [q[1] for q in list(s.modeles.textures)]
            m["normales"] = [q[2] for q in list(s.modeles.textures)]
            m["attente"] = restants
            s.version += 1
            m["version"] = s.version
            if refaits:
                m["maj"] = dict(texte=f"{refaits} modèle{'s' if refaits > 1 else ''}", heure=time.strftime("%H:%M"), version=s.version, ajouts=None, retraits=None, source=None)
            s.manifeste = m
            return m

    def image(s, chemin, cote):
        st = chemin.stat()
        cle = ("image", str(chemin), st.st_mtime_ns, cote)
        if cle not in s.couches:
            s.couches[cle] = depot(modeles.texture_reduite(str(chemin), cote))
        return s.couches[cle]

    def maj(s, m, E, T, origine):
        """Ce qui a changé depuis le manifeste courant : texte pour le bandeau, points ajoutés et retirés pour le surlignage."""
        avant = s.manifeste
        ancien = s.etat_brut
        s.etat_brut = dict(E=E, H=T["pres"])
        s.version += 1
        m["version"] = s.version
        m["heure"] = time.strftime("%H:%M:%S")
        if avant is None:
            s.manifeste = m
            m["maj"] = None
            return
        parts, ajouts, retraits, n_obj = [], [], [], 0
        H0, H1 = ancien["H"], T["pres"]
        x0, y0, pas = T["pres_g"]
        if H0.shape != H1.shape:
            parts.append("terrain (nouvelle emprise)")
        else:
            n = int((np.abs(H1 - H0) > 0.05).sum())
            if n:
                parts.append(f"terrain ({n * pas * pas:,.0f} m²)".replace(",", " "))
        for cle in sorted(set(E) | set(ancien["E"])):
            a, b = ancien["E"].get(cle), E.get(cle)
            vide = np.zeros((0, 8), np.float32)
            a, b = vide if a is None else a, vide if b is None else b
            vue = lambda q: np.ascontiguousarray(np.round(q[:, [0, 1, 2, 3, 4]] * 100).astype(np.int32)).view(np.dtype((np.void, 20))).ravel()
            va, vb = vue(a), vue(b)
            plus, moins = b[~np.isin(vb, va)], a[~np.isin(va, vb)]
            if len(plus) or len(moins):
                n_obj += max(len(plus), len(moins))
                r = m["modeles"].get(cle[2:] if cle.startswith("d:") else cle, {}).get("rayon", 0.5)
                ajouts += [np.column_stack([plus[:, :3], np.full(len(plus), r) * plus[:, 4]])]
                retraits += [np.column_stack([moins[:, :3], np.full(len(moins), r) * moins[:, 4]])]
        if n_obj:
            parts.append(f"{n_obj:,} objet{'s' if n_obj > 1 else ''}".replace(",", " "))
        if json.dumps(avant["eau"]) != json.dumps(m["eau"]):
            parts.append("eau")
        neufs = sum(1 for k, v in m["modeles"].items() if k in avant["modeles"] and avant["modeles"][k]["h"] != v["h"])
        if neufs:
            parts.append(f"{neufs} modèle{'s' if neufs > 1 else ''}")
        for k in ("vues", "lieux", "boites"):
            if json.dumps(avant[k]) != json.dumps(m[k]):
                parts.append(k)
        if not parts:          # seulement des modèles de plus : on garde l'ancien résumé et le même « avant »
            m["maj"] = avant["maj"]
            s.manifeste = m
            return
        P = lambda L: depot(np.concatenate(L).astype(np.float32).tobytes()) if L and sum(len(q) for q in L) else None
        m["maj"] = dict(texte=", ".join(parts), heure=m["heure"][:5], version=s.version, ajouts=P(ajouts), retraits=P(retraits), source=origine)
        s.precedent = {k: v for k, v in avant.items() if k != "maj"}
        s.manifeste = m

    def cohérent(s):
        """Faux tant qu'un calcul de plan semble en route (le terrain est écrit une dizaine de secondes avant le décor)."""
        d = s.def_
        t, j = d["plan"] / "terrain.npz", d["decor"]
        return t.exists() and j.exists() and j.stat().st_mtime >= t.stat().st_mtime - 0.5


class ZonePlate(Zone):
    """Fleuve, Garden District : des copies (mêmes cinq nombres que les monts), des maillages posés à l'origine, un sol en grille."""

    def dossiers(s):
        d = list(s.def_["fbx"])
        b = s.bords()
        return d + ([b / "fbx"] if b else [])

    def tables(s):
        return list(s.def_.get("matieres", []))

    def bords(s):
        """La dernière passe des bords (p1, p2… : la plus haute qui a son bords.json et ses maillages)."""
        r = s.def_.get("bords")
        if not r:
            return None
        L = sorted((p for p in r.glob("p*") if (p / "bords.json").exists() and (p / "fbx").is_dir()), key=lambda p: int(p.name[1:]) if p.name[1:].isdigit() else 0)
        return L[-1] if L else None

    def fichiers(s):
        d = s.def_
        f = [d[k] for k in ("copies", "terrain", "vues") if k in d]
        if (b := s.bords()):
            f.append(b / "bords.json")
        return [p for p in f if p.exists()]

    def cohérent(s):
        return True

    def lit(s):
        d = s.def_
        D = lit_json(d["copies"])
        V = lit_json(d["vues"])["vues"] if d["vues"].exists() else []
        copies = {k: list(v) for k, v in D["copies"].items() if not k.startswith("/Game")}
        boites = list(D.get("boites", []))
        fixe = [[0.0, 0.0, 0.0, 0.0, 1.0]]
        if (b := s.bords()):
            B = lit_json(b / "bords.json")
            for k, v in B.get("copies_monde", {}).items():
                copies.setdefault(k, []).extend(v)
            boites += B.get("boites_monde", [])
            for f in sorted((b / "fbx").glob("*.fbx")):
                copies[f.stem] = fixe
        for f in sorted(d["fbx"][0].glob("*.fbx")):
            if f.stem.startswith(d.get("fixes", ("\0",))):
                copies[f.stem] = fixe
        for p in D.get("portes", []):
            copies.setdefault(p["maille"], []).append([*p["p"], 0.0, 1.0])
        if D.get("vapeur"):          # le bateau à aubes, à sa place de départ (dans le jeu il remonte le fleuve)
            v = D["vapeur"]
            copies["fv_vapeur"] = [[v["depart"], v["y"], 0.0, 0.0, 1.0]]
            copies["fv_vapeur_roue"] = [[v["depart"] - 19.9, v["y"], 1.5, 0.0, 1.0]]
        E = {}
        for nom, poses in copies.items():
            if poses:
                E["d:" + nom] = np.array([[p[0], p[1], p[2], p[3], p[4], 0.5, 0.0, p[5] if len(p) > 5 else 1.0] for p in poses], np.float32)
        for a in E.values():          # une teinte différente par copie, toujours la même à la même place
            a[:, 5] = np.mod(np.abs(a[:, 0] * 12.9898 + a[:, 1] * 78.233), 1.0)

        # le sol
        if "terrain" in d:
            T0 = lit_npz(d["terrain"])
            H = T0["z"][::2, ::2].astype(np.float32)
            x0, y0, pas = float(T0["x0"]), float(T0["y0"]), 2.0
            octet = lambda k: (np.clip(T0[k][::2, ::2], 0, 1) * 255).astype(np.uint8)
            terre, boue, champ = octet("terre"), octet("boue"), octet("champ")
            chemin = np.maximum(terre, (champ * 0.55).astype(np.uint8))
            masques = np.stack([chemin, 255 - np.maximum(chemin, boue), boue // 2, np.zeros_like(terre)], -1)
        else:
            x0, y0, x1, y1 = d["plat"]["emprise"]
            pas = 4.0
            H = np.full((int((y1 - y0) / pas) + 1, int((x1 - x0) / pas) + 1), d["plat"]["z"], np.float32)
            masques = np.zeros((*H.shape, 4), np.uint8)
            masques[..., 1] = 255
        H = np.ascontiguousarray(H)
        ny, nx = H.shape
        G = [dict(nx=nx, ny=ny, x0=float(x0), y0=float(y0), pas=pas, trou=None, h=depot(H.tobytes()), masques=depot(np.ascontiguousarray(masques).tobytes()))]
        T = dict(pres=H, pres_g=(x0, y0, pas))
        eau = dict(lac=s.nappe(d["eau"], H, x0, y0, pas) if d.get("eau") else None, rivieres=None, chute=None)
        depart = D.get("depart")
        reste = dict(vues=V, boites=boites, lieux=D.get("lieux", []), depart=depart, embruns=[], lampes=D.get("lampes", []), regles_sol=d["sol"], lumiere=d.get("lumiere", 1.0))
        return T, G, eau, E, reste

    def nappe(s, nom, H, x0, y0, pas):
        """L'eau : les triangles du maillage d'eau, avec profondeur et proximité du bord tirées du terrain (même bloc que le lac)."""
        f = modeles.cherche(nom, s.dossiers())
        if f is None:
            return None
        st = f.stat()
        cle = ("nappe", str(f), st.st_mtime_ns, st.st_size)
        if cle not in s.couches:
            P = modeles.fbx.lit(f)["P"].reshape(-1, 3)
            P = P[np.isfinite(P).all(1).reshape(-1, 3).all(1).repeat(3)]
            u, inv = np.unique(np.round(P * 100).astype(np.int64), axis=0, return_inverse=True)
            V = (u / 100.0).astype(np.float32)
            F = inv.ravel().reshape(-1, 3).astype(np.uint32)
            ny, nx = H.shape
            h = H[np.clip(np.round((V[:, 1] - y0) / pas).astype(int), 0, ny - 1), np.clip(np.round((V[:, 0] - x0) / pas).astype(int), 0, nx - 1)]
            fond = V[:, 2] - h
            col = np.stack([np.clip(fond / 8.0, 0, 1), np.clip(1 - fond / 0.8, 0, 1), np.zeros(len(V))], 1).astype(np.float32)
            s.couches[cle] = dict(h=depot(V.tobytes() + col.tobytes() + F.tobytes()), nv=len(V), ni=F.size)
        return s.couches[cle]


def matieres_nature():
    """Les matières des modèles naturels (unreal/scripts/nature.py) dans la forme que lit modeles.py ; écrites dans le cache."""
    t = RACINE / "assets" / "montagne" / "textures"
    im = lambda n: dict(C=str(t / n / "diff.jpg"), N=str(t / n / "nor_dx.jpg"))
    M = dict(UE_vegetal=dict(genre="vert"), UE_feuille_chene=dict(genre="vert"), UE_petale=dict(genre="vert"),
             UE_aile=dict(genre="vert"), UE_herbe_seche=dict(genre="vert"), UE_terre=dict(genre="col"), UE_fil=dict(genre="col"), UE_or=dict(genre="col"),
             UE_ecorce=dict(im=im("bark_brown_02"), teinte=[1.0, 1.0, 1.0]), UE_ecorce_chene=dict(im=im("bark_brown_02"), teinte=[1.0, 1.0, 1.0], mousse=0.5),
             UE_bois_gris=dict(im=im("wood_planks_grey"), teinte=[1.0, 1.0, 1.0]), UE_piste=dict(im=im("rocky_trail_02"), teinte=[2.2, 2.2, 2.2], zoom=0.4))
    d = CACHE / "matieres_nature"
    d.mkdir(parents=True, exist_ok=True)
    texte = json.dumps(dict(matieres=M))
    f = d / "matieres.json"
    if not f.exists() or f.read_text(encoding="utf-8") != texte:
        f.write_text(texte, encoding="utf-8")
    return d


class ZoneNature(ZonePlate):
    """Prairies, Forêt des géants : les poses calculées pour Unreal, ramenées au repère de la carte autour du centre du secteur."""
    MARGE = 260.0                                              # m de sol autour du secteur

    def dossiers(s):
        return [s.def_["ue"] / "fbx", s.def_["ue"] / "ouvrages"]

    def tables(s):
        return [matieres_nature()]

    def fichiers(s):
        u = s.def_["ue"]
        return [p for p in (u / "pose" / "pose.bin", u / "pose" / "pose.json", u / "manifeste.json") if p.exists()]

    def cohérent(s):
        u = s.def_["ue"] / "pose"
        return (u / "pose.json").stat().st_mtime >= (u / "pose.bin").stat().st_mtime - 5

    def sol(s, x0, y0, x1, y1):
        """Hauteurs et poids du sol (blocs du socle, 2 m) dans la boîte, coordonnées de la carte."""
        socle = RACINE / "out" / "carte" / "socle"
        nx, ny = int((x1 - x0) / 2) + 1, int((y1 - y0) / 2) + 1
        H, P = np.zeros((ny, nx), np.float32), np.zeros((ny, nx, 9), np.float32)
        for k, b in lit_json(socle / "manifeste.json")["blocs"].items():
            a, c, e, g = b["boite"]
            f = socle / "blocs" / k / "terrain.npz"
            if e < x0 or a > x1 or g < y0 or c > y1 or not f.exists():
                continue
            d = lit_npz(f)
            pas, z, w = float(d["pas"]), d["z_cm"] / 100.0, d["poids"].astype(np.float32)
            if d["poids"].dtype == np.uint8:
                w /= 255.0
            r = int(round(pas / 2))
            if r > 1:
                z, w = np.repeat(np.repeat(z, r, 0), r, 1), np.repeat(np.repeat(w, r, 0), r, 1)
            i0, j0 = int(round((c - y0) / 2)), int(round((a - x0) / 2))
            i, j = slice(max(i0, 0), min(i0 + z.shape[0], ny)), slice(max(j0, 0), min(j0 + z.shape[1], nx))
            H[i, j] = z[i.start - i0:i.stop - i0, j.start - j0:j.stop - j0]
            P[i, j] = w[i.start - i0:i.stop - i0, j.start - j0:j.stop - j0]
        return H, P

    def lit(s):
        u = s.def_["ue"]
        p, man = lit_json(u / "pose" / "pose.json"), lit_json(u / "manifeste.json")["modeles"]
        D = np.frombuffer((u / "pose" / "pose.bin").read_bytes(), np.float32).reshape(-1, 8)
        if len(D) < max(l["debut"] + l["n"] for l in p["lots"]):
            raise ValueError("pose.bin : écriture en cours")
        cx, cy = p["centre"]
        x0, y0, x1, y1 = p["emprise_sol"]
        x0, y0, x1, y1 = (round((v + m) / 2) * 2.0 for v, m in zip((x0, y0, x1, y1), (-s.MARGE, -s.MARGE, s.MARGE, s.MARGE)))
        H, P = s.sol(x0, y0, x1, y1)
        z0 = float(H[int((cy - y0) / 2), int((cx - x0) / 2)])
        H = np.ascontiguousarray(H - z0, np.float32)
        R = p["repere"]
        c, sn, deg = math.cos(R["theta"]), math.sin(R["theta"]), math.degrees(R["theta"])

        def carte(X, Y):
            du, dv = X / 100 - R["c_ville"][0], -Y / 100 - R["c_ville"][1]
            return R["c_carte"][0] + c * du - sn * dv - cx, R["c_carte"][1] + sn * du + c * dv - cy

        coupes = {l["modele"].replace("rameau_", "") for l in p["lots"] if l["genre"] == "rameaux"}
        E = {}
        for l in p["lots"]:
            if l["genre"] == "rameaux":                        # un arbre en morceaux dans Unreal : ici son modèle entier (_loin)
                continue
            nom, q = l["modele"], man.get(l["modele"], {})
            entier = bool(coupes) and nom.startswith(("nat_chene", "nat_peuplier"))
            if q.get("fbx_loin") and (entier or l["genre"].startswith("fond")):
                nom = q["fbx_loin"]
            d = D[l["debut"]:l["debut"] + l["n"]]
            a = np.ones((len(d), 8), np.float32)
            a[:, 0], a[:, 1] = carte(d[:, 0].astype(np.float64), d[:, 1].astype(np.float64))
            a[:, 2], a[:, 3], a[:, 4], a[:, 6] = d[:, 2] / 100 - z0, np.radians(deg - d[:, 4]), d[:, 6], 0.0
            a[:, 5], a[:, 7] = np.mod(np.abs(a[:, 0] * 12.9898 + a[:, 1] * 78.233), 1.0), d[:, 7] / np.maximum(d[:, 6], 1e-6)
            dessus = (a[:, 0] + cx > x0) & (a[:, 0] + cx < x1) & (a[:, 1] + cy > y0) & (a[:, 1] + cy < y1)          # pas d'arbre hors du sol dessiné
            if dessus.any():
                E.setdefault("d:" + nom, []).append(a[dessus])
        E = {k: np.concatenate(v) for k, v in E.items()}
        for f in sorted((u / "ouvrages").glob("*.fbx")):
            E["d:" + f.stem] = np.array([[0, 0, -z0, 0, 1, 0.5, 0, 1]], np.float32)
        octet = lambda k, f=1.0: (np.clip(P[..., k] * f, 0, 1) * 255).astype(np.uint8)
        masques = np.ascontiguousarray(np.stack([octet(2), octet(0), octet(5), octet(3)], -1))          # sentier, pré, humide, roche
        ny, nx = H.shape
        G = [dict(nx=nx, ny=ny, x0=x0 - cx, y0=y0 - cy, pas=2.0, trou=None, h=depot(H.tobytes()), masques=depot(masques.tobytes()))]
        vues = []
        for nom, v in p["vues"].items():
            x, y = carte(v["lieu_cm"][0], v["lieu_cm"][1])
            vues.append(dict(nom=nom, p=[x, y, v["lieu_cm"][2] / 100 - z0], cap=deg - v["lacet"], tangage=v.get("tangage", 0), champ=v.get("champ", 75), heure=15.0))
        reste = dict(vues=vues, boites=[], lieux=[], depart=None, embruns=[], lampes=[], lumiere=1.6)
        if s.def_["sol"]:
            reste["regles_sol"] = s.def_["sol"]
        return dict(pres=H, pres_g=(x0 - cx, y0 - cy, 2.0)), G, dict(lac=None, rivieres=None, chute=None), E, reste
