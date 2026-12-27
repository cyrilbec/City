"""La main tourne autour du manche et le coude pivote, pour que le poignet reste dans ce qu'un corps fait (outils et armes souples).

Une prise sur un manche rond laisse trois libertés que les clés du geste ne fixent pas : le côté d'où les doigts entourent le manche
(`roulis`), l'inclinaison du manche en travers de la paume (`biais`) et la place du coude autour de l'axe épaule-poignet (`pivot`).
Elles sont choisies sur tout le geste d'un coup (programmation dynamique) avec les mesures de `controle_anim.py` : avant-bras vrillé,
poignet cassé, bras à travers le corps, et le moins de changement possible d'une image à l'autre."""
import numpy as np
from mathutils import Matrix, Quaternion, Vector

ARMES = ("pelle", "pioche", "faux", "rame", "fouet", "chaine")
ROULIS = np.arange(-180, 180, 15)
BIAIS = np.array((-30, 0, 30))
PIVOT = np.arange(-105, 106, 15)
PRONATION, POIGNET = 75.0, 52.0     # confort, sous les alertes du garde-fou (90 et 70)
INERTIE = (.05, .12, .05)           # coût d'un pas de 15° (roulis), 30° (biais), 15° (pivot) entre deux images


def concerne(fiche):
    return any(fiche["id"] == a or fiche["id"].startswith(a + "_g") for a in ARMES)


def _perp(v, axe):
    v = v - axe * np.sum(v * axe, axis=-1, keepdims=True)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def repos(rig):
    """Ce que `controle_anim.Squelette` lit au repos, dans le repère du personnage."""
    out = {}
    for c in "dg":
        R = rig.r
        a0 = (rig.P[R[f"avant_{c}"]] - rig.P[R[f"bras_{c}"]]).normalized()
        b0 = (rig.P[R[f"main_{c}"]] - rig.P[R[f"avant_{c}"]]).normalized()
        h0 = a0.cross(b0).normalized() if a0.angle(b0) > .1745 else a0.cross(Vector((1, 0, 0))).normalized()
        d = R[f"doigts_{c}"]
        perp = lambda v, ax: (v - ax * v.dot(ax)).normalized()
        pouce = perp(rig.P[d[1][0]] - rig.P[d[4][0]], b0)
        neutre = perp(h0.cross(b0), b0)
        M0 = Matrix((b0, perp(h0, b0), b0.cross(perp(h0, b0)))).transposed()
        doigts = (rig.P[d[2][0]] - rig.P[R[f"main_{c}"]]).normalized()
        x0 = perp(Vector((1, 0, 0)), a0)                # repère de l'os du bras, dont l'axe X ira à l'opposé du coude
        B0 = Matrix((a0, x0, a0.cross(x0))).transposed()
        out[c] = {"k": np.array(M0.transposed() @ neutre), "porte": np.array(B0.transposed() @ h0), "pouce": pouce, "doigts": doigts,
                  "poignet0": b0.angle(doigts)}
    return out


def applique(rig, c, prise, poignet, q_main, roulis, biais):
    """Tourne la main de `roulis` degrés autour du manche puis de `biais` dans le plan de la paume, autour du point tenu."""
    _, a_r, n_r, _ = rig.main[c]
    r = Quaternion(q_main @ a_r, np.radians(roulis))
    m = Quaternion(r @ (q_main @ n_r), np.radians(biais)) @ r
    return prise + m @ (poignet - prise), m @ q_main


def coude(epaule, poignet, signe):
    """Où va le coude par défaut : la place « bas, en arrière, un peu écarté » d'une main tendue devant, emportée avec le bras.
    Sa seule bascule est pour un bras tendu vers l'arrière et vers l'autre côté, que personne ne fait."""
    devant = Vector((.6, signe * .8, -.1)).normalized()
    ref = Vector((-.3, signe * .5, -.8))
    ref -= devant * ref.dot(devant)
    return devant.rotation_difference((poignet - epaule).normalized()) @ ref.normalized()


def pivote(pole, epaule, poignet, pivot):
    return Quaternion((poignet - epaule).normalized(), np.radians(pivot)) @ pole


def couts(rig, ref, c, S, prise, poignet, q_main, pole, capsules, devant, dessus, libre):
    """Coût de chaque réglage (roulis, biais, pivot) à une image."""
    L1, L2 = rig.L[c][0], rig.L[c][1]
    nr, nb = len(ROULIS), len(BIAIS)
    W, F, Po = np.zeros((nr, nb, 3)), np.zeros((nr, nb, 3)), np.zeros((nr, nb, 3))
    for i, t in enumerate(ROULIS):
        for j, p in enumerate(BIAIS):
            w, q = applique(rig, c, prise, poignet, q_main, float(t), float(p))
            W[i, j], F[i, j], Po[i, j] = w, q @ ref["doigts"], q @ ref["pouce"]
    S_ = np.array(S)
    d = W - S_
    dist = np.linalg.norm(d, axis=-1, keepdims=True)
    u = d / np.maximum(dist, 1e-9)
    loin = np.maximum(0.0, dist[..., 0] - (L1 + L2 + .025)) * 100        # tourner la main ne doit pas la mettre hors de portée
    dist = np.clip(dist, abs(L1 - L2) + .02, L1 + L2 - .004)
    a = (L1 * L1 - L2 * L2 + dist * dist) / (2 * dist)
    h = np.sqrt(np.maximum(0.0, L1 * L1 - a * a))
    p0 = _perp(np.broadcast_to(np.array(pole), u.shape), u)
    ang = np.radians(PIVOT)[None, None, :, None]
    u_, p0_ = u[:, :, None, :], p0[:, :, None, :]
    p = p0_ * np.cos(ang) + np.cross(u_, p0_) * np.sin(ang)
    coude = S_ + u_ * a[:, :, None, :] + p * h[:, :, None, :]
    fin = S_ + u_ * dist[:, :, None, :]
    bras = (coude - S_) / L1
    b = fin - coude
    b /= np.maximum(np.linalg.norm(b, axis=-1, keepdims=True), 1e-9)
    bras_, b_ = np.broadcast_to(bras, b.shape), b
    xp = _perp(-np.broadcast_to(p, b.shape), bras_)                       # coude presque tendu : le garde-fou lit la charnière sur l'os du bras
    g = ref["porte"]
    porte = bras_ * g[0] + xp * g[1] + np.cross(bras_, xp) * g[2]
    tendu = np.sum(bras_ * b_, axis=-1, keepdims=True) > .866            # pli sous 30°
    n1 = _perp(np.where(tendu, porte, np.cross(bras_, b)), b)
    k = ref["k"]
    neutre = _perp(b * k[0] + n1 * k[1] + np.cross(b, n1) * k[2], b)
    pouce = _perp(np.broadcast_to(Po[:, :, None, :], b.shape), b)
    pron = np.degrees(np.arccos(np.clip(np.sum(neutre * pouce, axis=-1), -1, 1)))
    f = np.broadcast_to(F[:, :, None, :], b.shape)
    plie = np.maximum(0.0, np.degrees(np.arccos(np.clip(np.sum(b * f, axis=-1), -1, 1)) - ref["poignet0"]))
    cout = (np.maximum(0, pron - PRONATION) / 14) ** 2 + (np.maximum(0, plie - POIGNET) / 9) ** 2
    cout += (np.maximum(0, pron - 86) / 8) ** 2                           # l'alerte du garde-fou (90) pèse vraiment
    cout += .25 * (pron / 180) ** 2 + .25 * (plie / 90) ** 2
    travers = np.abs(np.sum(b * np.broadcast_to(Po[:, :, None, :], b.shape), axis=-1))     # pouce couché le long de l'avant-bras
    cout += (np.maximum(0, travers - .55) / .1) ** 2
    cout += .12 * (ROULIS[:, None, None] / 180) ** 2 + .08 * (BIAIS[None, :, None] / 30) ** 2 + .25 * (PIVOT[None, None, :] / 105) ** 2
    if libre:                                   # une main vide garde sa pose
        cout += (ROULIS[:, None, None] / 40) ** 2 + (BIAIS[None, :, None] / 30) ** 2 + (PIVOT[None, None, :] / 45) ** 2
    cout += ((loin / 1.5) ** 2)[:, :, None]
    # le bras ne passe pas derrière le dos
    derriere = np.degrees(np.arcsin(np.clip(-(bras @ np.array(devant)), 0, 1)))
    cout += np.where(bras @ -np.array(dessus) < .5, (np.maximum(0, derriere - 20) / 5) ** 2, 0)
    # bras et main hors du corps
    doigts = fin + f * rig.main[c][3]
    for p0c, p1c, rayon in capsules:
        A, B = np.array(p0c), np.array(p1c)
        ab = B - A
        for pt, marge in ((coude, 0.0), ((coude + fin) / 2, 0.0), (fin, -.01), (doigts, -.02)):
            t = np.clip(np.sum((pt - A) * ab, axis=-1) / max(float(ab @ ab), 1e-9), 0, 1)
            fond = (rayon + marge - np.linalg.norm(pt - (A + ab * t[..., None]), axis=-1)) * 100
            cout += (np.maximum(0, fond) / (1.0 if pt is coude else 1.6)) ** 2 + (np.maximum(0, fond - 3) / .8) ** 2
    return cout


def _meilleur(V):
    """Pour chaque état, le plus petit coût cumulé parmi ses voisins (et lequel)."""
    base = np.arange(V.size).reshape(V.shape)
    best, qui = np.full(V.shape, np.inf), np.zeros(V.shape, dtype=int)
    for dr in (-2, -1, 0, 1, 2):
        for db in (-1, 0, 1):
            for dp in (-2, -1, 0, 1, 2):          # le coude peut devoir pivoter vite quand la main va dans le dos
                W = np.roll(V, dr, axis=0).copy()
                I = np.roll(base, dr, axis=0).copy()
                for axe, d in ((1, db), (2, dp)):
                    if d:
                        W, I = np.roll(W, d, axis=axe), np.roll(I, d, axis=axe)
                        bord = [slice(None)] * 3
                        bord[axe] = slice(0, d) if d > 0 else slice(d, None)        # ce que le décalage a fait boucler
                        W[tuple(bord)] = np.inf
                W = W + INERTIE[0] * dr * dr + INERTIE[1] * db * db + INERTIE[2] * dp * dp
                m = W < best
                best[m], qui[m] = W[m], I[m]
    return best, qui


def chemin(C, boucle):
    """Le réglage à chaque image : liste de (roulis, biais, pivot) en degrés, à partir des coûts `C` image par image.
    Un geste qui ne boucle pas commence et finit au meilleur réglage de sa pose : deux gestes qui partent de la même garde se raccordent."""
    n = len(C)
    ancre = lambda c: int(np.argmin(c + .6 * (ROULIS[:, None, None] / 90) ** 2 + .6 * (BIAIS[None, :, None] / 30) ** 2
                                    + 2.0 * (PIVOT[None, None, :] / 105) ** 2))   # aux bouts : près de la pose neutre à coût presque égal
    suite = C[:-1] * 3 + C[-1:] if boucle and n > 2 else C
    V, dos = suite[0], []
    if not boucle:
        V = np.full(V.shape, np.inf)
        V.flat[ancre(suite[0])] = 0
    for cout in suite[1:]:
        best, qui = _meilleur(V)
        V = best + cout
        dos.append(qui)
    fin = int(np.argmin(V))
    if not boucle and np.isfinite(V.flat[ancre(suite[-1])]):
        fin = ancre(suite[-1])
    etats = [fin]
    for qui in reversed(dos):
        etats.append(int(qui.flat[etats[-1]]))
    etats.reverse()
    idx = np.array([np.unravel_index(e, C[0].shape) for e in etats])
    val = np.stack((ROULIS[idx[:, 0]], BIAIS[idx[:, 1]], PIVOT[idx[:, 2]]), axis=1).astype(float)
    val[:, 0] = np.degrees(np.unwrap(np.radians(val[:, 0])))
    # les pas de 15° adoucis, les bouts gardés ; pas là où la moyenne de deux bons réglages en donne un mauvais (bras dans le dos)
    def cout(k, v):
        return suite[k][int(round((v[0] + 180) / 15)) % len(ROULIS), int(round((v[1] + 30) / 30)), int(round((v[2] + 105) / 15))]
    brut = val.copy()
    for _ in range(2):
        doux = val.copy()
        doux[1:-1] = (val[:-2] + 2 * val[1:-1] + val[2:]) / 4
        for k in range(1, len(val) - 1):
            if cout(k, doux[k]) > cout(k, brut[k]) + 3:
                doux[k] = val[k]
        val = doux
    if boucle and n > 2:
        val = val[n - 1:2 * n - 1]
        tour = val[-1] - val[0]
        tour[0] -= 360 * round(tour[0] / 360)
        val = val - tour[None, :] * np.linspace(-.5, .5, n)[:, None]
    return [tuple(v) for v in val]
