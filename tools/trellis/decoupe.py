"""Découpe les planches d'un personnage en vues détourées, une par élément et par angle.

    E:/TRELLIS-Studio/app/TRELLIS-Studio-main/.venv/Scripts/python.exe -I tools/trellis/decoupe.py data/trappeurs/abel_decoupe.json [--seuls id,id]

Chaque vue : PNG transparent carré, sujet centré avec marge. Détourage par GrabCut amorcé par l'écart au fond
(les planches ont un fond uni), ou par un polygone quand le sujet touche autre chose."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np


def lis(f):
    return cv2.imdecode(np.fromfile(str(f), np.uint8), cv2.IMREAD_COLOR)


def ecris(f, im):
    Path(f).parent.mkdir(parents=True, exist_ok=True)
    cv2.imencode(".png", im)[1].tofile(str(f))


def masque(im, v):
    h, w = im.shape[:2]
    zone = np.ones((h, w), np.uint8)
    if "poly" in v:
        zone[:] = 0
        cv2.fillPoly(zone, [np.array(v["poly"], np.int32)], 1)
    for p in v.get("exclus", []):
        cv2.fillPoly(zone, [np.array(p, np.int32)], 0)
    if v.get("methode") == "poly":
        m = zone * 255
    elif v.get("methode") == "silhouette":       # sujet presque de la couleur du fond : fond = ce que le bord atteint sans franchir de trait
        g = cv2.GaussianBlur(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (0, 0), v.get("lissage", .8)).astype(np.float32)
        b = max(2, w // 120)
        ref = np.median(np.concatenate([g[:b].ravel(), g[:h // 3, :b].ravel(), g[:h // 3, -b:].ravel()]))
        pente = np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0) / 8, cv2.Sobel(g, cv2.CV_32F, 0, 1) / 8)
        libre = ((np.abs(g - ref) < v.get("seuil", 9)) & (pente < v.get("pente", 1.1))).astype(np.uint8)
        libre[zone == 0] = 1
        libre = cv2.morphologyEx(libre, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        libre[:b] = 1
        _, l2 = cv2.connectedComponents(libre, connectivity=4)
        hb = h if not v.get("coupe_bas") else int(h * .5)
        dehors = np.unique(np.concatenate([l2[0], l2[:hb, 0], l2[:hb, -1]] + ([] if v.get("coupe_bas") else [l2[-1]])))
        fond = np.isin(l2, dehors[dehors > 0]).astype(np.uint8)
        fond = cv2.dilate(fond, np.ones((3, 3), np.uint8))
        m = (1 - fond) * 255
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    else:
        lab = cv2.cvtColor(im, cv2.COLOR_BGR2LAB).astype(np.float32)
        b = max(3, min(h, w) // 60)
        bord = np.zeros((h, w), bool)
        bord[:b] = bord[:, :b] = bord[:, -b:] = True
        if not v.get("coupe_bas"):
            bord[-b:] = True
        bord &= zone > 0                         # pas le voisin, hors du tracé
        # fond : plan de couleur ajusté sur le bord (les planches ont un léger dégradé)
        yy, xx = np.mgrid[:h, :w].astype(np.float32)
        A = np.stack([xx.ravel() / w, yy.ravel() / h, np.ones(h * w, np.float32)], 1)
        k = bord.ravel()
        P = lab.reshape(-1, 3)
        for _ in range(4):
            c = np.linalg.lstsq(A[k], P[k], rcond=None)[0]
            d = np.linalg.norm(P - A @ c, axis=1)
            k = bord.ravel() & (d < 9)
        e = (P - A @ c).reshape(h, w, 3)
        # une ombre portée assombrit sans changer la teinte : la luminosité compte moins
        d = np.sqrt((e[..., 0] * v.get("poids_l", .55)) ** 2 + (1.6 * e[..., 1]) ** 2 + (1.6 * e[..., 2]) ** 2)
        s = v.get("seuil", 7)
        g = np.full((h, w), cv2.GC_PR_BGD, np.uint8)
        g[d > s] = cv2.GC_PR_FGD
        g[d > 3 * s] = cv2.GC_FGD
        g[d < s * .35] = cv2.GC_BGD
        g[zone == 0] = cv2.GC_BGD
        for x0, y0, x1, y1 in v.get("fond", []):
            g[y0:y1, x0:x1] = cv2.GC_BGD
        cv2.grabCut(im, g, None, np.zeros((1, 65)), np.zeros((1, 65)), 4, cv2.GC_INIT_WITH_MASK)
        m = np.where((g == 1) | (g == 3), 255, 0).astype(np.uint8)
    n, lbl, st, _ = cv2.connectedComponentsWithStats(m)
    if n > 1:
        aires = st[1:, 4]
        garde = [i + 1 for i in range(n - 1) if aires[i] >= aires.max() * v.get("ilots", .04)]
        m = np.where(np.isin(lbl, garde), 255, 0).astype(np.uint8)
    if not v.get("trous"):                       # petits trous rebouchés ; les vrais jours sont gardés avec "trous"
        n, lbl, st, _ = cv2.connectedComponentsWithStats(255 - m)
        touche = (st[:, 0] == 0) | (st[:, 1] == 0) | (st[:, 0] + st[:, 2] == w) | (st[:, 1] + st[:, 3] == h)
        bouche = (st[:, 4] < h * w * .002) | (~touche if v.get("plein") else False)
        bouche[0] = False
        m[bouche[lbl]] = 255
    return m


def prepare(im, v):
    """Retouches dans l'image entière : pièces posées sur le sujet effacées."""
    im = im.copy()
    if "efface" in v and "poly" in v:            # le fond du décor ne doit pas baver dans la retouche
        z = np.zeros(im.shape[:2], np.uint8)
        cv2.fillPoly(z, [np.array(v["poly"], np.int32)], 255)
        z = cv2.erode(z, np.ones((3, 3), np.uint8))
        for e in v["efface"]:
            cv2.polylines(z, [np.array(e["pts"], np.int32)], False, 0, e["largeur"])
        _, lb = cv2.distanceTransformWithLabels(255 - z, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
        t = np.zeros((lb.max() + 1, 3), np.uint8)
        t[lb[z > 0]] = im[z > 0]
        im = np.where(z[..., None] > 0, im, t[lb])
    for e in v.get("efface", []):                # cordes : bouchées par ce qui les entoure
        m = np.zeros(im.shape[:2], np.uint8)
        cv2.polylines(m, [np.array(e["pts"], np.int32)], False, 255, e["largeur"])
        im = cv2.inpaint(im, m, 5, cv2.INPAINT_TELEA)
    for e in v.get("peint", []):                 # ouverture laissée par une pièce retirée (main dans la manche)
        m = np.zeros(im.shape[:2], np.uint8)
        cv2.fillPoly(m, [np.array(e["poly"], np.int32)], 255)
        a = cv2.GaussianBlur(m, (0, 0), .7)[..., None] / 255.
        im = np.clip(im * (1 - a) + np.array(e["bvr"], np.float32) * a, 0, 255).astype(np.uint8)
    if "clone" in v:                             # zone couverte reprise ailleurs dans la planche (le dos du manteau)
        c = v["clone"]
        m = np.zeros(im.shape[:2], np.uint8)
        for p in c["polys"]:
            cv2.fillPoly(m, [np.array(p, np.int32)], 255)
        tour = (cv2.dilate(m, np.ones((15, 15), np.uint8)) > 0) & (cv2.dilate(m, np.ones((5, 5), np.uint8)) == 0)
        ty, tx = np.nonzero(tour)
        flou = cv2.GaussianBlur(im, (0, 0), 2).astype(np.float32)
        best = min((float(np.abs(flou[ty + dy, tx + dx] - flou[ty, tx]).mean()), dx, dy)
                   for dx in range(c["decale"][0] - 22, c["decale"][0] + 23) for dy in range(c["decale"][1] - 5, c["decale"][1] + 6))
        _, dx, dy = best
        h, w = m.shape
        src = cv2.warpAffine(im, np.float32([[1, 0, -dx], [0, 1, -dy]]), (w, h)).astype(np.float32)
        gain = im[ty, tx].astype(np.float32).mean(0) / src[ty, tx].mean(0)
        a = cv2.GaussianBlur(cv2.dilate(m, np.ones((3, 3), np.uint8)), (0, 0), 1.2)[..., None] / 255.
        im = np.clip(im * (1 - a) + src * gain * a, 0, 255).astype(np.uint8)
        x, y0, y1 = c["ligne"]                   # bord du croisé, redessiné
        o = np.zeros((h, w), np.float32)
        cv2.line(o, (x, y0), (x, y1), 1.0, 2)
        im = np.clip(im * (1 - .6 * cv2.GaussianBlur(o, (0, 0), 1)[..., None]), 0, 255).astype(np.uint8)
    return im


def vue(im, v, taille):
    im = prepare(im, v)
    x0, y0, x1, y1 = v["cadre"]
    im = im[y0:y1, x0:x1].copy()
    if "poly" in v:
        v = dict(v, poly=[(x - x0, y - y0) for x, y in v["poly"]])
    if "fond" in v:
        v = dict(v, fond=[(a - x0, b - y0, c - x0, d - y0) for a, b, c, d in v["fond"]])
    if "exclus" in v:
        v = dict(v, exclus=[[(x - x0, y - y0) for x, y in p] for p in v["exclus"]])
    m = masque(im, v)
    if "teinte" in v:                            # planche grise : couleur de l'élément multipliée à l'ombrage
        f = im.astype(np.float32)
        L = f.mean(2, keepdims=True)
        L = L / np.percentile(L[m > 0], 92)
        t = v["teinte"].lstrip("#")
        im = np.clip(L ** 1.25 * np.array([int(t[i:i + 2], 16) for i in (4, 2, 0)], np.float32), 0, 255).astype(np.uint8)
    ys, xs = np.nonzero(m)
    im, m = im[ys.min():ys.max() + 1, xs.min():xs.max() + 1], m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    # couleur du sujet étendue sous le bord, puis alpha adouci : pas de liseré du fond
    dur = cv2.erode(m, np.ones((3, 3), np.uint8))
    if dur.any():
        _, lb = cv2.distanceTransformWithLabels(255 - dur, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
        table = np.zeros((lb.max() + 1, 3), np.uint8)
        table[lb[dur > 0]] = im[dur > 0]
        im = np.where(dur[..., None] > 0, im, table[lb])
    h, w = m.shape
    k = taille * .9 / max(h, w)
    W, H = max(1, round(w * k)), max(1, round(h * k))
    inter = cv2.INTER_AREA if k < 1 else cv2.INTER_LANCZOS4
    im = cv2.resize(im, (W, H), interpolation=inter)
    if k > 1.5:                                  # agrandissement : netteté légère
        im = cv2.addWeighted(im, 1.5, cv2.GaussianBlur(im, (0, 0), k * .6), -.5, 0)
    a = cv2.GaussianBlur(cv2.resize(m, (W, H), interpolation=cv2.INTER_LINEAR), (0, 0), max(.6, k * (.5 if k < 6 else .9)))
    out = np.zeros((taille, taille, 4), np.uint8)
    y, x = (taille - H) // 2, (taille - W) // 2
    out[y:y + H, x:x + W, :3], out[y:y + H, x:x + W, 3] = im, a
    out[out[..., 3] == 0] = 0
    return out, round(k, 2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fiche")
    ap.add_argument("--seuls", default="")
    a = ap.parse_args()
    F = json.loads(Path(a.fiche).read_text(encoding="utf-8"))
    base = Path(F["dossier"])
    seuls = {s for s in a.seuls.split(",") if s}
    travaux = []
    for e, vues in F["elements"].items():
        if seuls and e not in seuls:
            continue
        for v in vues:
            travaux.append((e, v))

    def fait(ev):
        e, v = ev
        out, k = vue(images[v["source"]], v, F.get("taille", 1024))
        ecris(base / "elements" / e / f"ref_{v['angle']}.png", out)
        return f"{e:16s} {v['angle']:28s} agrandi x{k}"

    images = {s: lis(base / F["sources"][s]) for s in {v["source"] for _, v in travaux}}
    for t in travaux:                            # pas de fils : GrabCut plante quand on l'appelle en parallèle
        print(fait(t), flush=True)


if __name__ == "__main__":
    main()
