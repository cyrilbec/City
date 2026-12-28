"""Zone naturelle -> ce que unreal/scripts/nature.py pose sans rien calculer. Python ordinaire (numpy, PIL), une dizaine de secondes.

    python tools/nature/pour_unreal.py monde/zones/09_prairies_fleuries/nature/monarques.json

Lit <sortie>/donnees (tools/nature_zone.py), <sortie>/rendu (sol, points de vue), <sortie>/ue (FBX, manifeste, rameaux,
ouvrages/points.json de tools/nature/export_ouvrages.py). Écrit <sortie>/ue/pose/ :
  pose.json  lots (modèle, bloc, rôle, distances) ; emprise du sol ; points de vue en coordonnées d'Unreal
  pose.bin   float32 par copie : x, y, z (cm d'Unreal), tangage, lacet, roulis (degrés), échelle à plat, échelle en hauteur
  sol.png, sol_loin.png  la couleur du sol en 2048 x 2048 (nord en haut)
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import carte_blocs  # noqa: E402

S = np.diag((1.0, -1.0, 1.0))          # repère de Blender (z en haut, direct) <-> repère d'Unreal (y inversé)


def lire(f):
    return json.loads(Path(f).read_text(encoding="utf-8"))


def rz(a):
    a = np.asarray(a, float)
    m = np.zeros(a.shape + (3, 3))
    m[..., 0, 0] = m[..., 1, 1] = np.cos(a)
    m[..., 1, 0] = np.sin(a)
    m[..., 0, 1] = -np.sin(a)
    m[..., 2, 2] = 1
    return m


def rx(a):
    m = np.zeros(np.shape(a) + (3, 3))
    m[..., 0, 0] = 1
    m[..., 1, 1] = m[..., 2, 2] = np.cos(a)
    m[..., 2, 1] = np.sin(a)
    m[..., 1, 2] = -np.sin(a)
    return m


def ry(a):
    m = np.zeros(np.shape(a) + (3, 3))
    m[..., 1, 1] = 1
    m[..., 0, 0] = m[..., 2, 2] = np.cos(a)
    m[..., 0, 2] = np.sin(a)
    m[..., 2, 0] = -np.sin(a)
    return m


class Repere:
    """Grande carte (m) -> monde d'Unreal (cm), comme ue() de unreal/scripts/socle.py."""

    def __init__(self, r):
        self.r = r
        self.T = rz(np.array(-r["theta"]))          # carte -> ville

    def pos(self, p):
        p = np.asarray(p, float)
        d = p[..., :2] - np.array(self.r["c_carte"])
        uv = d @ self.T[:2, :2].T + np.array(self.r["c_ville"])
        return np.stack([100 * uv[..., 0], -100 * uv[..., 1], 100 * p[..., 2]], -1)

    def rot(self, M):
        """Matrices de rotation (repère de la carte) -> tangage, lacet, roulis d'Unreal (degrés), comme FMatrix::Rotator."""
        U = S @ (self.T @ M) @ S
        X, Y, Z = U[..., :, 0], U[..., :, 1], U[..., :, 2]
        pitch = np.arctan2(X[..., 2], np.hypot(X[..., 0], X[..., 1]))
        yaw = np.arctan2(X[..., 1], X[..., 0])
        SY = np.stack([-np.sin(yaw), np.cos(yaw), np.zeros_like(yaw)], -1)
        roll = np.arctan2((Z * SY).sum(-1), (Y * SY).sum(-1))
        return np.degrees(np.stack([pitch, yaw, roll], -1))


class Sol:
    def __init__(self, d):
        s = np.load(d / "rendu" / "sol.npz")
        self.fine, self.Z = s["fine"], s["z"].astype(float)
        self.bande = s["bande"].astype(float)

    def z(self, x, y):
        f, Z = self.fine, self.Z
        j = np.clip(np.asarray(x) - f[0], 0, Z.shape[1] - 1.001)
        i = np.clip(np.asarray(y) - f[1], 0, Z.shape[0] - 1.001)
        b, c = j.astype(int), i.astype(int)
        u, v = i - c, j - b
        return (Z[c, b] * (1 - v) + Z[c, b + 1] * v) * (1 - u) + (Z[c + 1, b] * (1 - v) + Z[c + 1, b + 1] * v) * u

    def couche(self, x, y, cap):
        """Matrices qui couchent les copies sur la pente du sol puis les tournent autour de leur axe."""
        n = np.stack([-(self.z(x + 0.6, y) - self.z(x - 0.6, y)) / 1.2, -(self.z(x, y + 0.6) - self.z(x, y - 0.6)) / 1.2, np.ones_like(x)], -1)
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        a = np.stack([-n[:, 1], n[:, 0], np.zeros(len(x))], -1)           # axe = z × n
        s = np.linalg.norm(a, axis=-1)
        c = n[:, 2]
        k = np.where(s[:, None] > 1e-9, a / np.maximum(s[:, None], 1e-9), np.array((1.0, 0, 0)))
        K = np.zeros((len(x), 3, 3))
        K[:, 0, 1], K[:, 0, 2], K[:, 1, 0] = -k[:, 2], k[:, 1], k[:, 2]
        K[:, 1, 2], K[:, 2, 0], K[:, 2, 1] = -k[:, 0], -k[:, 1], k[:, 0]
        R = np.eye(3) + s[:, None, None] * K + (1 - c)[:, None, None] * (K @ K)
        return R @ rz(cap)


def bloc_de(x, y):
    c = np.floor((np.asarray(x) - carte_blocs.X0) / carte_blocs.TAILLE).astype(int)
    lig = carte_blocs.LIGS - np.floor((np.asarray(y) - carte_blocs.Y0) / carte_blocs.TAILLE).astype(int)
    return np.array([carte_blocs.nom_bloc(int(i), int(j)) for i, j in zip(c, lig)])


def vers_z(n):
    """Rotation qui porte z sur n, y restant au plus près de la verticale (to_track_quat("Z", "Y") de Blender)."""
    z = n / np.linalg.norm(n, axis=-1, keepdims=True)
    haut = np.array((0.0, 0.0, 1.0))
    y = haut - z * z[:, 2:3]
    bas = np.linalg.norm(y, axis=-1) < 1e-6
    y[bas] = (0.0, 1.0, 0.0)
    y /= np.linalg.norm(y, axis=-1, keepdims=True)
    return np.stack([np.cross(y, z), y, z], -1)


def main():
    secteur = lire(RACINE / sys.argv[1])
    d = RACINE / secteur["sortie"]
    s = lire(d / "donnees" / "secteur.json")
    man = lire(d / "ue" / "manifeste.json")["modeles"]
    socle = lire(RACINE / "out" / "carte" / "socle" / "manifeste.json")
    R = Repere(socle["repere"])
    sol = Sol(d)
    pose = d / "ue" / "pose"
    pose.mkdir(parents=True, exist_ok=True)
    lots, donnees, debut = [], [], 0

    def ajoute(genre, modele, bloc, P, M, ech, proche=None, loin=None, ez=None):
        """P : positions (carte, m), M : rotations (carte), ech : échelles."""
        nonlocal debut
        n = len(P)
        if not n:
            return
        a = np.zeros((n, 8), "<f4")
        a[:, :3] = R.pos(P)
        a[:, 3:6] = R.rot(M)
        a[:, 6] = ech
        a[:, 7] = ech if ez is None else ez
        donnees.append(a)
        lots.append({"genre": genre, "modele": modele, "bloc": str(bloc), "debut": debut, "n": n, "proche": proche, "loin": loin})
        debut += n

    def par_bloc(genre, modele, q, M, ech, proche, loin, ez=None):
        B = bloc_de(q[:, 0], q[:, 1])
        for b in sorted(set(B)):
            k = B == b
            ajoute(genre, modele, b, q[k], M[k], ech[k], proche, loin, None if ez is None else ez[k])

    # ------------------------------------------------ les copies du semis, et les rameaux des arbres
    copies = {}
    for e in s["poses"]:
        a = np.fromfile(d / "donnees" / e["fichier"], "<f4").reshape(-1, 5).astype(float) if "fichier" in e else np.array(e["poses"], float)[:, :5]
        copies[e["asset"]] = a
        m = man[e["asset"]]
        x, y = a[:, 0], a[:, 1]
        M = sol.couche(x, y, a[:, 3]) if m.get("aligne_sur_la_pente") else rz(a[:, 3])
        for b, (i0, n) in sorted(e["blocs"].items()):
            k = slice(i0, i0 + n)
            ajoute("copies", e["asset"], b, a[k, :3], M[k], a[k, 4], m.get("proche_m"), m.get("loin_m"))

    for nom, m in man.items():
        if "rameaux" not in m or nom not in copies:
            continue
        r = lire(d / "ue" / m["rameaux"])
        L = np.array(r["liste"], float)
        Rl = rz(L[:, 5]) @ ry(L[:, 4]) @ rx(L[:, 3])
        arbres = copies[nom]
        P, Ms, E, V = [], [], [], []
        for x, y, z, cap, ech in arbres:
            Ra = rz(np.array(cap))
            P.append((L[:, :3] @ Ra.T) * ech + (x, y, z))
            Ms.append(Ra @ Rl)
            E.append(L[:, 6] * ech)
            V.append(L[:, 7].astype(int))
        P, Ms, E, V = np.concatenate(P), np.concatenate(Ms), np.concatenate(E), np.concatenate(V)
        pied = np.repeat(arbres[:, :2], len(L), 0)                       # tous les rameaux d'un arbre dans son bloc
        B = bloc_de(pied[:, 0], pied[:, 1])
        for v, f in enumerate(r["rameaux"]):
            for b in sorted(set(B)):
                k = (B == b) & (V == v)
                ajoute("rameaux", f["fbx"], b, P[k], Ms[k], E[k], m.get("proche_m"), 0)

    # ------------------------------------------------ l'herbe rase entre les ornières
    if len(sol.bande) and "nat_bordure_a" in man:
        B = sol.bande
        par_bloc("bande", "nat_bordure_a", B[:, :3], rz(B[:, 3]), B[:, 4], man["nat_bordure_a"]["proche_m"], man["nat_bordure_a"]["loin_m"], B[:, 4] * 0.9)

    # ------------------------------------------------ jeu seulement : des touffes sur les plaques de terre des accotements
    fiche = RACINE / sys.argv[1]
    reg = lire(fiche.parent / "unreal.json") if (fiche.parent / "unreal.json").exists() else {}
    acc = {"de": 1.5, "a": 4.6, "pas": 0.55, "terre_min": 0.18, "echelle": [0.55, 1.05],
           "modeles": [["nat_tapis_c", 2], ["nat_bordure_a", 3]], **reg.get("accotement", {})}
    terre = np.asarray(Image.open(d / "rendu" / "sol.png").getchannel("A"), np.float32) / 255.0
    fx0, fy0, fx1, fy1 = (float(v) for v in sol.fine)
    rng = np.random.default_rng(2612)
    Q = []
    for p in s["traces"]["pistes"]:
        if p["genre"] != "route":
            continue
        q = np.array(p["pts"])[:, :2]
        L = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
        t = np.arange(0.0, L[-1], acc["pas"])
        c = np.column_stack([np.interp(t, L, q[:, 0]), np.interp(t, L, q[:, 1])])
        u = np.gradient(c, axis=0)
        u /= np.linalg.norm(u, axis=1)[:, None] + 1e-9
        nv = np.column_stack([-u[:, 1], u[:, 0]])
        for cote in (-1, 1):
            for dist in np.arange(acc["de"], acc["a"], acc["pas"]):
                Q.append(c + nv * (cote * (dist + rng.uniform(-0.25, 0.25, len(c))))[:, None] + u * rng.uniform(-0.25, 0.25, len(c))[:, None])
    if Q:
        Q = np.concatenate(Q)
        H, W = terre.shape
        j = np.clip(((Q[:, 0] - fx0) / (fx1 - fx0) * W).astype(int), 0, W - 1)
        i = np.clip(((fy1 - Q[:, 1]) / (fy1 - fy0) * H).astype(int), 0, H - 1)
        a = terre[i, j]
        Q = Q[(a > acc["terre_min"]) & (rng.random(len(Q)) < np.clip(a * 1.1, 0, 0.85))]
        noms = [n for n, _ in acc["modeles"] if n in man]
        poids = np.array([w for n, w in acc["modeles"] if n in man], float)
        choix = rng.choice(len(noms), len(Q), p=poids / poids.sum())
        cap, ech = rng.uniform(0, 6.283, len(Q)), rng.uniform(*acc["echelle"], len(Q))
        z = sol.z(Q[:, 0], Q[:, 1])
        for v, nom in enumerate(noms):
            k = choix == v
            qq = np.column_stack([Q[k], z[k]])
            M = sol.couche(Q[k, 0], Q[k, 1], cap[k]) if man[nom].get("aligne_sur_la_pente") else rz(cap[k])
            par_bloc("accotement", nom, qq, M, ech[k], man[nom].get("proche_m"), man[nom].get("loin_m"))

    # ------------------------------------------------ les monarques, comme rendu.py:monarques() (mêmes tirages)
    pf = d / "ue" / "ouvrages" / "points.json"
    for nom, pts in (lire(pf).items() if pf.exists() else ()):
        x, y, z, cap, e = copies[nom][0]
        Ra = rz(np.array(cap))
        monde = lambda p: np.asarray(p) @ Ra.T * e + (x, y, z)
        rng = np.random.default_rng(1926)
        g = monde(np.array(pts["grappes"]))
        for i in range(3):
            q = g[i::3]
            par_bloc("monarques", "nat_monarques_grappe%d" % i, q, rz(rng.uniform(0, 6.283, len(q))), rng.uniform(0.75, 1.4, len(q)), man[nom]["proche_m"], 0)
        P = monde(np.array([p for p, _ in pts["ecorce"]]))
        N = np.array([n for _, n in pts["ecorce"]]) @ Ra.T
        az = np.arctan2(N[:, 1], N[:, 0])
        garde = (np.abs((az - 3.6 + math.pi) % (2 * math.pi) - math.pi) < 0.75) & (rng.random(len(P)) < 0.3)
        par_bloc("monarques", "nat_monarques_plaque", P[garde], vers_z(N[garde]), rng.uniform(0.75, 1.25, int(garde.sum())), 120, 0)
        n = next((q["nombre"] for q in s["vie"]["animaux"] if q["espece"] == "monarque"), 200)
        a = rng.uniform(0, 6.283, n)
        h = rng.beta(1.4, 1.8, n) * 14 + 0.8
        r = rng.uniform(4, 22, n)
        V = np.column_stack([x + r * np.cos(a), y + r * np.sin(a), z + h])
        t = np.column_stack([rng.normal(0, 0.4, n), rng.normal(0, 0.35, n), a + 1.57 + rng.normal(0, 0.7, n)])
        par_bloc("monarques", "nat_monarque_vol", V, rz(t[:, 2]) @ ry(t[:, 1]) @ rx(t[:, 0]), rng.uniform(0.85, 1.25, n), 130, 0)

    # ------------------------------------------------ le paysage autour : versions lointaines seules
    for f, genre in ((d / "donnees" / "fond.json", "fond"), (d / "rendu" / "fond_hors_zone.json", "fond_essai")):
        if not f.exists():
            continue
        for nom, l in lire(f)["poses"].items():
            if not l:
                continue
            a = np.array(l, float)
            par_bloc(genre, nom, a[:, :3], rz(a[:, 3]), a[:, 4], None, None)

    np.concatenate(donnees).astype("<f4").tofile(pose / "pose.bin")

    # ------------------------------------------------ sol et points de vue
    for n in ("sol", "sol_loin"):
        im = Image.open(d / "rendu" / (n + ".png")).convert("RGBA")
        # couleur et alpha (part de terre nue) séparément : ensemble, la réduction prémultiplie et noircit la couleur
        c, a = im.convert("RGB").resize((2048, 2048), Image.LANCZOS), im.getchannel("A").resize((2048, 2048), Image.LANCZOS)
        Image.merge("RGBA", (*c.split(), a)).save(pose / (n + ".png"))
    vues = {}
    lv = lire(d / "rendu" / "vues.json")
    zc = lambda x, y: float(sol.z(x, y))
    if "sol" in lv:                                             # gros plan au ras du sol, au bord du même chemin
        de, vers = np.array(lv["sol"]["de"]), np.array(lv["sol"]["vers"])
        u = (vers - de)[:2] / np.linalg.norm((vers - de)[:2])
        a = de[:2] + u * 1.2 + np.array((-u[1], u[0])) * 1.1
        b = a + u * 1.3
        lv["gros_sol"] = {"de": [*a, zc(*a) + 0.75], "vers": [*b, zc(*b) + 0.05], "focale": 35}
    for nom, v in lv.items():
        de, vers = R.pos(v["de"]), R.pos(v["vers"])
        u = vers - de
        vues[nom] = {"lieu_cm": [round(float(t), 1) for t in de], "lacet": round(math.degrees(math.atan2(u[1], u[0])), 2),
                     "tangage": round(math.degrees(math.atan2(u[2], math.hypot(u[0], u[1]))), 2),
                     "champ": round(math.degrees(2 * math.atan(18.0 / v["focale"])), 1),
                     "sol_cm": round(100 * zc(v["de"][0], v["de"][1]), 1), "exposition": v.get("exposition", 0.0)}
    fine = [float(t) for t in sol.fine]
    bx = secteur["boite"]
    (pose / "pose.json").write_text(json.dumps({
        "zone": secteur["zone"], "secteur": secteur["secteur"], "boite": bx, "emprise_sol": fine, "repere": socle["repere"],
        "centre": [(bx[0] + bx[2]) / 2, (bx[1] + bx[3]) / 2], "copies": debut, "vues": vues, "lots": lots}, ensure_ascii=False), encoding="utf-8")
    g = {}
    for l in lots:
        g[l["genre"]] = g.get(l["genre"], 0) + l["n"]
    print("pose :", debut, "copies en", len(lots), "lots ;", g)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
