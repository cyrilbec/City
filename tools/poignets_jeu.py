"""Angles des poignets en jeu, d'après `os.txt` (écrit par les images d'essai des objets du bayou, -VCObjetsEssai=<dossier>).

    python tools/poignets_jeu.py <dossier ou os.txt> [--json sortie.json] [--images]

Mêmes définitions que `blender/controle_anim.py` (docs/ANIMATIONS_GARDE_FOUS.md) : poignet plié = angle avant-bras / doigts au-delà de celui du repos ;
pronation = torsion de la paume depuis le neutre, zéro pris dans le repère du coude. En plus, pour la peau : « vrille » = torsion de la main par rapport
à l'os de l'avant-bras, et part que les os de vrille en reprennent. Trois squelettes : S le personnage des gestes (Rocketbox), M le mannequin qui
recopie sa pose, C le joueur telle qu'affichée. Essai du système générique (-VCGeneriqueEssai) : S le passant Rocketbox affiché, M la source du geste,
C le joueur ou Rémy affiché.
"""
import json
import math
import sys
from pathlib import Path

NOMS = ("S geste", "M mannequin", "C le joueur")
CLAV, BRAS, AVANT, MAIN, INDEX, MAJEUR, PETIT, VRILLE1, VRILLE2 = range(9)
SANS_PLI = 30.0


# ------------------------------------------------------------------ vecteurs et quaternions (x, y, z, w), comme FQuat
def moins(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def scal(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def croix(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def norme(a):
    d = math.sqrt(scal(a, a)) or 1.0
    return (a[0] / d, a[1] / d, a[2] / d)


def angle(a, b):
    return math.degrees(math.acos(max(-1.0, min(1.0, scal(norme(a), norme(b))))))


def perp(v, axe):
    d = scal(v, axe)
    return norme((v[0] - axe[0] * d, v[1] - axe[1] * d, v[2] - axe[2] * d))


def qm(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)


def qi(q):
    return (-q[0], -q[1], -q[2], q[3])


def tourne(q, v):
    return qm(qm(q, (v[0], v[1], v[2], 0.0)), qi(q))[:3]


def vrille(q, axe):
    """Part de la rotation `q` autour de `axe`, degrés dans ]-180, 180]."""
    p = scal(q[:3], axe)
    t = (axe[0] * p, axe[1] * p, axe[2] * p, q[3])
    n = math.sqrt(sum(x * x for x in t))
    if n < 1e-6:
        return 180.0
    a = math.degrees(2 * math.atan2(scal((t[0] / n, t[1] / n, t[2] / n), axe), t[3] / n))
    return (a + 180) % 360 - 180


def base(a, n):
    n = perp(n, a)
    return (a, n, croix(a, n))


def change(de, vers, v):
    """Envoie v par la rotation qui porte le repère `de` sur le repère `vers`."""
    c = [scal(v, e) for e in de]
    return tuple(sum(c[i] * vers[i][k] for i in range(3)) for k in range(3))


# ------------------------------------------------------------------ lecture
def lire(chemin):
    repos, images = {}, []
    for ligne in Path(chemin).read_text(encoding="utf-8-sig").splitlines():
        m = ligne.split("\t")
        if m[0] == "I":
            images.append({"vue": m[1], "etat": int(m[2]), "geste": m[3], "t": float(m[4]), "h": float(m[5]), "os": {}})
        elif m[0] in ("O", "R"):
            s, c, k = int(m[1]), int(m[2]), int(m[3])
            v = [float(x) for x in m[4].split()]
            cible = repos if m[0] == "R" else images[-1]["os"]
            cible[s, c, k] = (tuple(v[:3]), tuple(v[3:7]))
    return repos, images


def reference(repos, s, c):
    P = {k: repos[s, c, k][0] for k in range(7)}
    a0 = norme(moins(P[AVANT], P[BRAS]))
    b0 = norme(moins(P[MAIN], P[AVANT]))
    h0 = norme(croix(a0, b0))
    return {"h0": h0, "b0": b0, "neutre": perp(croix(h0, b0), b0), "pouce": perp(moins(P[INDEX], P[PETIT]), b0),
            "poignet0": angle(b0, moins(P[MAJEUR], P[MAIN]))}


def mesure(repos, ref, os_, s, c):
    W = {k: os_[s, c, k] for k in range(9) if (s, c, k) in os_}
    P = {k: v[0] for k, v in W.items()}
    D = {k: qm(W[k][1], qi(repos[s, c, k][1])) for k in W}
    a = norme(moins(P[AVANT], P[BRAS]))
    b = norme(moins(P[MAIN], P[AVANT]))
    pli = angle(a, b)
    porte = perp(tourne(D[BRAS], ref["h0"]), a)
    n1 = norme(croix(a, b)) if pli > SANS_PLI else porte
    de, vers = base(ref["b0"], ref["h0"]), base(b, n1)
    r = {"pli": max(0.0, angle(b, moins(P[MAJEUR], P[MAIN])) - ref["poignet0"]),
         "pron": angle(perp(change(de, vers, ref["neutre"]), b), perp(tourne(D[MAIN], ref["pouce"]), b)),
         "coude": pli}
    # vrille de la main par rapport à l'os de l'avant-bras (ce que la peau du poignet doit absorber), et ce que les os de vrille en prennent
    local = lambda k, W_: qm(qi(W_[AVANT][1]), W_[k][1])
    R0 = {k: repos[s, c, k] for k in W}
    axe = norme(tourne(qi(R0[AVANT][1]), ref["b0"]))
    for k, nom in ((MAIN, "vrille"), (VRILLE1, "os1"), (VRILLE2, "os2")):
        if k in W:
            r[nom] = vrille(qm(local(k, W), qi(local(k, R0))), axe)
    return r


def analyse(chemin):
    chemin = Path(chemin)
    if chemin.is_dir():
        chemin = chemin / "os.txt"
    repos, images = lire(chemin)
    refs = {(s, c): reference(repos, s, c) for s in range(3) for c in range(2) if (s, c, AVANT) in repos}
    suite = []
    for im in images:
        m = {}
        for s in range(3):
            if (s, 0, AVANT) in im["os"]:
                m[s] = [mesure(repos, refs[s, c], im["os"], s, c) for c in range(2)]
        suite.append({**{k: im[k] for k in ("vue", "etat", "geste", "t", "h")}, "m": m})
    return suite


def resume(suite, apres_s=0.0):
    """Pire valeur par vue et par geste, squelette et main. Les images du fondu d'entrée (t < apres_s) sont laissées."""
    r = {}
    for im in suite:
        if im["etat"] == 2 and im["t"] < apres_s:
            continue
        cle = (im["vue"], "porter" if im["etat"] == 4 else im["geste"])
        for s, deux in im["m"].items():
            for c, m in enumerate(deux):
                d = r.setdefault(cle, {}).setdefault(s, [dict(), dict()])[c]
                for k, v in m.items():
                    if k not in d or abs(v) > abs(d[k]):
                        d[k] = v
    return r


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    suite = analyse(args[0])
    r = resume(suite, 0.4)
    print("%-30s %-18s %-12s %13s %13s %13s %13s" % ("vue", "geste", "squelette", "plié g/d", "pronation g/d", "vrille g/d", "os vrille g/d"))
    for cle, sk in sorted(r.items()):
        for s, (g, d) in sorted(sk.items()):
            print("%-30s %-18s %-12s %6.0f %6.0f %6.0f %6.0f %6.0f %6.0f %6.0f %6.0f" % (cle[0], cle[1], NOMS[s], g["pli"], d["pli"], g["pron"], d["pron"],
                  g.get("vrille", 0), d.get("vrille", 0), g.get("os1", 0), d.get("os1", 0)))
    if "--json" in sys.argv:
        sortie = sys.argv[sys.argv.index("--json") + 1]
        json.dump({"resume": [{"vue": k[0], "geste": k[1], "squelettes": v} for k, v in sorted(r.items())],
                   "images": suite if "--images" in sys.argv else None}, open(sortie, "w", encoding="utf-8"), ensure_ascii=False)


if __name__ == "__main__":
    main()
