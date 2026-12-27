"""Pièces souples d'une arme (lanière de fouet, chaîne) : simulation d'une corde tenue par la poignée, image par image.

La poignée suit la trajectoire du geste ; le reste pend, traîne au sol, s'enroule autour du corps sans le traverser et claque tout seul
quand la main s'arrête net. Le résultat est une rotation par os de l'arme, jouée au rendu et exportée en clips (`A_<arme>_arme.glb`).

Geste concerné : `souple` = {"os": [os de la racine au bout], "bout": point final, "raideur", "pli": [degrés à la base, au bout],
"masses": [base, bout], "rayon", "enroule": [[t, part], ...] (part de la pose lovée), "lover": clip qui la décrit}.
"""
import math

from mathutils import Quaternion, Vector

IPS, PAS, ITERATIONS = 30, 12, 14
AXES = {"x": Vector((1, 0, 0)), "y": Vector((0, 1, 0)), "z": Vector((0, 0, 1))}


def reglage(fiche, g):
    """(points au repos dans le repère de l'arme, noms des os, réglage) : les joints de la chaîne, du premier os au bout."""
    s = g["souple"]
    os_ = {o["nom"]: o for o in fiche["os"]}
    pts = [Vector(os_[n]["pivot"]["m"]) for n in s["os"]] + [Vector(os_[s["bout"]]["pivot"]["m"])]
    return pts, list(s["os"]), s


def _capsules(P, R):
    """Corps à ne pas traverser : (a, b, rayon)."""
    out = [(P[R["bassin"]], P[R["colonne"][-1]] + Vector((0, 0, .12)), .13),
           (P[R["tete"]] + Vector((.01, 0, .04)), P[R["tete"]] + Vector((.01, 0, .11)), .135)]
    for c in "dg":
        out.append((P[R[f"cuisse_{c}"]], P[R[f"jambe_{c}"]], .08))
        out.append((P[R[f"jambe_{c}"]], P[R[f"pied_{c}"]], .06))
    return out


def _entre(a, b, w):
    return a.lerp(b, w)


def simule(fiche, g, images):
    """images : [(position de l'arme, rotation, os du corps)] à 30 images par seconde.
    Renvoie, par image, les joints dans le repère de l'arme (le premier est celui de la poignée)."""
    repos, noms, s = reglage(fiche, g)
    L = [(repos[i + 1] - repos[i]).length for i in range(len(noms))]
    n = len(L)
    m0, m1 = s.get("masses", (1.0, .3))
    masse = [m0 + (m1 - m0) * i / n for i in range(n + 1)]
    masse[-1] = s.get("bout_masse", masse[-1])
    inv = [0.0] + [1.0 / m for m in masse[1:]]
    pli0, pli1 = s.get("pli", (30, 75))
    pli = [math.radians(pli0 + (pli1 - pli0) * i / n) for i in range(n)]
    raideur, rayon = s.get("raideur", .12), s.get("rayon", .012)
    amorti = s.get("amorti", .996)
    ancre, sens = repos[0], Vector((1, 0, 0))

    def poignee(k):
        i = int(k)
        j = min(i + 1, len(images) - 1)
        w = k - i
        p = _entre(images[i][0], images[j][0], w)
        q = images[i][1].slerp(images[j][1], w)
        return p + q @ ancre, q @ sens, images[i][2]

    p0, d0, _ = poignee(0)
    pos = [p0]
    for i in range(n):
        v = pos[-1] + d0 * L[i]
        if v.z < rayon:                                                      # trop long pour la hauteur : le reste part sur le sol
            h = Vector((d0.x, d0.y, 0))
            h = h.normalized() if h.length > 1e-3 else Vector((1, 0, 0))
            v = pos[-1] + h * L[i]
            v.z = rayon
        pos.append(v)
    avant = [p.copy() for p in pos]
    dt = 1.0 / (IPS * PAS)
    g_ = Vector((0, 0, -9.81)) * dt * dt

    def pas(k, frein):
        nonlocal pos, avant
        p0, d0, capsules = poignee(k)
        neuf = [p0]
        for i in range(1, n + 1):
            v = (pos[i] - avant[i]) * frein
            neuf.append(pos[i] + v + g_)
        avant, pos = pos, neuf
        for it in range(ITERATIONS):
            if raideur:                                                      # la lanière sort de la poignée dans son axe
                pos[1] += (p0 + d0 * L[0] - pos[1]) * (raideur / ITERATIONS)
            for i in range(n):
                a, b = pos[i], pos[i + 1]
                d = b - a
                long = d.length
                if long < 1e-9:
                    continue
                c = d * ((long - L[i]) / long / (inv[i] + inv[i + 1]))
                if inv[i]:
                    pos[i] = a + c * inv[i]
                pos[i + 1] = b - c * inv[i + 1]
            for i in range(1, n):                                            # pli limité : le cuir ne fait pas d'angle vif
                a, b = pos[i - 1], pos[i + 1]
                d = b - a
                mini = math.sqrt(max(L[i - 1] ** 2 + L[i] ** 2 + 2 * L[i - 1] * L[i] * math.cos(pli[i]), 0.0))
                long = d.length
                if long < mini and long > 1e-6:
                    c = d * ((long - mini) / long / (inv[i - 1] + inv[i + 1])) * .6
                    if inv[i - 1]:
                        pos[i - 1] = a + c * inv[i - 1]
                    pos[i + 1] = b - c * inv[i + 1]
            if it % 3 == 2 or it == ITERATIONS - 1:
                for i in range(1, n + 1):
                    for a, b, r in capsules:
                        ab = b - a
                        u = min(max((pos[i] - a).dot(ab) / max(ab.length_squared, 1e-9), 0), 1)
                        e = pos[i] - (a + ab * u)
                        long = e.length
                        if long < r + rayon:
                            e = e / long if long > 1e-6 else Vector((1, 0, 0))
                            pos[i] = a + ab * u + e * (r + rayon)
                    if pos[i].z < rayon:
                        pos[i].z = rayon
        for i in range(1, n + 1):                                            # le sol freine ce qui traîne
            if pos[i].z <= rayon * 1.2:
                avant[i] = avant[i].lerp(pos[i], .06)

    def cycle():
        out = []
        for f in range(len(images)):
            for sous in range(PAS):
                if f:
                    pas(f - 1 + (sous + 1) / PAS, amorti)
            out.append([p.copy() for p in pos])
        return out

    for _ in range(int(1.6 * IPS * PAS)):                                    # la corde se pose avant le début du geste
        pas(0, .985)
    avant = [p.copy() for p in pos]
    if g.get("boucle"):
        for _ in range(2):
            cycle()
    suite = cycle()
    if g.get("boucle") and len(suite) > 8:                                   # raccord : la fin revient sur le début
        queue = max(6, len(suite) // 4)
        for i in range(queue):
            f = len(suite) - queue + i
            w = (i + 1) / queue
            suite[f] = [a.lerp(b, w * w * (3 - 2 * w)) for a, b in zip(suite[f], suite[0])]
    locales = []
    for f, joints in enumerate(suite):
        p, q = images[f][0], images[f][1]
        qi = q.inverted()
        locales.append([qi @ (j - p) for j in joints])
    return locales


def _part(cles, t):
    if not cles:
        return 0.0
    if t <= cles[0][0]:
        return cles[0][1]
    for (t0, a), (t1, b) in zip(cles, cles[1:]):
        if t <= t1:
            w = (t - t0) / max(t1 - t0, 1e-6)
            return a + (b - a) * w * w * (3 - 2 * w)
    return cles[-1][1]


def _lovee(fiche, s):
    """Rotations de la pose lovée (la dernière image du clip de l'arme qui la décrit), par os."""
    clip = fiche["animations"].get(s.get("lover", ""))
    out = {}
    for p in (clip or {}).get("pistes", []):
        if p["type"] == "rotation":
            r = Quaternion(AXES[p["axe"]], math.radians(p["cles"][-1][1]))
            out[p["os"]] = r @ out.get(p["os"], Quaternion())
    return out


def rotations(fiche, g, joints, t):
    """{os: rotation par rapport au parent, dans les axes de l'arme} pour les joints d'une image (voir `simule`)."""
    repos, noms, s = reglage(fiche, g)
    part = _part(s.get("enroule"), t)
    lovee = _lovee(fiche, s) if part else {}
    out, q = {}, Quaternion()
    for i, nom in enumerate(noms):
        d = q @ (repos[i + 1] - repos[i])
        neuf = d.rotation_difference(joints[i + 1] - joints[i]) @ q
        rel = q.inverted() @ neuf
        if part:
            rel = rel.slerp(lovee.get(nom, Quaternion()), part)
        out[nom] = rel
        q = neuf
    return out


def pose(squelette, rot):
    """Applique les rotations aux os de l'armature de l'arme (ses axes sont ceux du monde au repos)."""
    for nom, rel in rot.items():
        pb = squelette.pose.bones.get(nom)
        if pb:
            r = pb.bone.matrix_local.to_quaternion()
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = r.inverted() @ rel @ r
