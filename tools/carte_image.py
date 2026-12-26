"""Développement des rendus de la carte (out/carte/brut/<vue>.exr) : voile atmosphérique, nappes de brume, embruns,
éclat, courbe des couleurs. Utilisé par tools/carte_habillage.py ; seul : python tools/carte_image.py <vue> [sortie.png]
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import OpenEXR
from PIL import Image
from scipy import ndimage as ndi

sys.path.insert(0, str(Path(__file__).resolve().parent))
from carte_bruit import fbm, lisse  # noqa: E402
from carte_vues import VUES  # noqa: E402

RACINE = Path(__file__).resolve().parent.parent
DOSSIER = RACINE / "out" / "carte"


def lin(c):
    v = np.array(c, np.float32) / 255.0
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4).astype(np.float32)


def lire(vue):
    f = OpenEXR.File(str(DOSSIER / "brut" / (vue + ".exr")))
    c = {}
    for p in f.parts:
        for k, v in p.channels.items():
            if "Noisy" not in k:
                c[k.split(".", 1)[1]] = v.pixels
    rgb = np.asarray(c["Combined"], np.float32)[..., :3]
    z = c["Depth.Z"]
    pos = np.dstack([c["Position.X"], c["Position.Y"], c["Position.Z"]])
    meta = json.loads((DOSSIER / "brut" / (vue + ".json")).read_text(encoding="utf-8"))
    return rgb, z, pos, meta


#        nappes de brume au sol : x, y, rayons (m), altitude du dessus, épaisseur, force, couleur
NAPPES = [(2600, -1600, 2400, 1100, 34, 44, 0.16, (214, 222, 224)),       # bayou
          (900, 2350, 900, 600, 330, 40, 0.55, (228, 226, 232)),          # lac aux Corbeaux
          (-500, 450, 1150, 800, 95, 40, 0.16, (226, 228, 236)),          # grand lac
          (-4500, 3000, 2000, 1400, 190, 130, 0.16, (188, 212, 204)),     # géants
          (3300, 900, 1800, 1200, 90, 60, 0.2, (208, 214, 214)),         # pinèdes
          (5400, 2500, 1900, 1600, 40, 55, 0.50, (196, 214, 232)),        # fjords
          (-1300, 1400, 900, 500, 150, 70, 0.30, (232, 214, 196)),        # gorges
          (-7080, 300, 380, 1300, 190, 100, 0.42, (222, 230, 238)),        # nuages arrêtés par la crête côtière
          (-4700, 100, 1500, 950, 80, 45, 0.11, (236, 188, 138))]          # poussière des terres rouges        # gorges



def directions(meta, W, H):
    """Direction de visée de chaque pixel (monde)."""
    rot = np.array(meta["rot"], np.float32)
    f = meta["focale_px"]
    xx, yy = np.meshgrid(np.arange(W, dtype=np.float32) + 0.5 - W / 2, H / 2 - np.arange(H, dtype=np.float32) - 0.5)
    d = np.stack([xx / f, yy / f, -np.ones_like(xx)], -1) @ rot.T
    return d / np.linalg.norm(d, axis=2, keepdims=True)


def ciel_peint(rgb, ciel, meta, V):
    """Nuages en perspective, soleil et étoiles sur les pixels de ciel."""
    H, W = ciel.shape
    if not ciel.any():
        return rgb
    d = directions(meta, W, H)
    el = d[..., 2]
    sol_ = np.array(meta["soleil"], np.float32)
    cs = np.clip(d @ sol_, -1, 1)
    sun = lin(V["lumiere"][0])
    if V.get("etoiles"):
        g = np.random.default_rng(9).random((H // 2 + 1, W // 2 + 1)).astype(np.float32)
        g = np.repeat(np.repeat(g, 2, 0), 2, 1)[:H, :W]
        g2 = np.random.default_rng(10).random((H, W)).astype(np.float32)
        et = ((g > 0.9975) * g2 * 0.55 + (g2 > 0.9994) * 1.1) * lisse(0.0, 0.1, el) * V["etoiles"]
        rgb = rgb + np.where(ciel, et, 0)[..., None] * np.array([0.8, 0.86, 1.0], np.float32)
    # halo autour du soleil
    halo = (np.clip(cs, 0, 1) ** 40 * 0.3 + np.clip(cs, 0, 1) ** 600 * 0.9) * (0.25 if V.get("etoiles") else 1.0)
    rgb = rgb + np.where(ciel, halo, 0)[..., None] * sun
    if "nuages" in V:
        couv, clair, ombre = V["nuages"]
        t = 1800.0 / np.clip(el + 0.035, 0.012, None)
        x, y = d[..., 0] * t, d[..., 1] * t
        n = fbm(x, y * 1.15, 4200, 7, 0.6, 320) * 0.9 + fbm(x, y, 1300, 5, 0.6, 321) * 0.35
        n2 = fbm(x - sol_[0] * 420, y * 1.15 - sol_[1] * 420, 4200, 7, 0.6, 320) * 0.9 + fbm(x - sol_[0] * 420,
                                                                                            y - sol_[1] * 420, 1300, 5, 0.6, 321) * 0.35
        seuil = 0.34 - couv * 0.62
        a = lisse(seuil, seuil + 0.34, n) * lisse(-0.02, 0.07, el)
        lum = np.clip(0.55 + (n - n2) * 2.6, 0, 1) + np.clip(cs, 0, 1) ** 6 * 0.35
        lum = np.clip(lum, 0, 1.2)[..., None]
        c = lin(ombre) * (1 - lum) + lin(clair) * lum * 1.08
        w = np.where(ciel, a * 0.93, 0)[..., None]
        rgb = rgb * (1 - w) + c * w
    if V.get("soleil_visible"):
        disque = lisse(math.cos(math.radians(0.95)), math.cos(math.radians(0.8)), cs)
        rgb = rgb + np.where(ciel, disque, 0)[..., None] * np.array([9.0, 5.6, 2.6], np.float32)
    return rgb


def rayons(rgb, ciel, meta, V):
    """Rayons de lumière issus des trouées vers le soleil."""
    H, W = ciel.shape
    rot = np.array(meta["rot"], np.float32)
    v = rot.T @ np.array(meta["soleil"], np.float32)
    f = meta["focale_px"]
    if v[2] < -0.05:
        sx, sy = W / 2 + f * v[0] / -v[2], H / 2 - f * v[1] / -v[2]
    else:                                                # soleil derrière : rayons parallèles, venus d'en haut
        cote = v[0]
        sx, sy = W / 2 + np.sign(cote) * W * 0.95, -H * 0.75
    sx, sy = float(np.clip(sx, -W, 2 * W)), float(np.clip(sy, -H, H * 0.5))
    k = 4
    h, w = H // k, W // k
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ang = np.arctan2(yy - sy / k, xx - sx / k)
    r = np.hypot(yy - sy / k, xx - sx / k)
    faisceaux = lisse(0.05, 0.45, fbm(ang * 1000, ang * 137 + r * 0.02, 52, 4, 0.62, 330))
    faisceaux *= np.clip(1.15 - r / (w * 1.5), 0, 1) * lisse(0.0, h * 0.18, yy) * lisse(h * 1.05, h * 0.45, yy)
    faisceaux = ndi.gaussian_filter(faisceaux, 2.0)
    g = np.asarray(Image.fromarray(faisceaux.astype(np.float32), "F").resize((W, H), Image.BICUBIC))
    return rgb + (g * 0.2 * V["rayons"])[..., None] * lin(V["lumiere"][0])


def nappe_sur_eau(rgb, pos, ciel, meta, V, vz):
    """Nappes de brume basse qui flottent au ras de l'eau et des prés."""
    px, py, alt = pos[..., 0], pos[..., 1], pos[..., 2] / vz
    base = float(np.percentile(alt[~ciel][::37], 8))
    n = fbm(px * 0.45, py * 1.6, 260, 5, 0.6, 340) + fbm(px, py, 70, 4, 0.6, 341) * 0.35
    cam = np.array(meta["camera"], np.float32)
    dist = np.linalg.norm(pos - cam[None, None, :], axis=2)
    w = lisse(-0.05, 0.4, n) * lisse(base + 16, base + 1, alt) * lisse(60, 220, dist) * V["brume_eau"] * 0.62
    w = np.where(ciel, 0, w)[..., None]
    return rgb * (1 - w) + lin(V["voile"][2]) * 1.05 * w


def developper(vue, echelle_nappes=1.0):
    rgb, z, pos, meta = lire(vue)
    V = VUES[vue]
    pres = "zone" in V
    H, W = z.shape
    ciel = z > 1e7
    cam = np.array(meta["camera"], np.float32)
    vz = meta["vz"]
    px, py = pos[..., 0], pos[..., 1]
    alt = pos[..., 2] / vz
    dist = np.where(ciel, 0, np.linalg.norm(pos - cam[None, None, :], axis=2)).astype(np.float32)
    terre = ~ciel

    if pres:
        rgb = ciel_peint(rgb, ciel, meta, V)
        if V.get("brume_eau"):
            rgb = nappe_sur_eau(rgb, pos, ciel, meta, V, vz)

    # nappes de brume
    n1 = fbm(px, py, 420, 5, 0.6, 300)
    n2 = fbm(px * 0.6 + py * 0.3, py * 1.7, 900, 4, 0.55, 301)
    for x, y, rx, ry, haut, ep, force, coul in ([] if pres else NAPPES):
        e = np.sqrt(((px - x) / rx) ** 2 + ((py - y) / ry) ** 2)
        w = lisse(1.15, 0.35, e + n2 * 0.5)
        if not w.any():
            continue
        w *= lisse(haut + ep * 0.6, haut - ep * 0.6, alt) * lisse(-0.12, 0.3, n1 + n2 * 0.4) * force * echelle_nappes
        w = np.where(terre, w, 0)[..., None]
        rgb = rgb * (1 - w) + lin(coul) * 0.93 * w

    # mer de nuages tout autour du monde : le bord de la carte se perd dans le ciel
    if vue == "relief":
        dx = np.maximum(np.maximum(-7900 - px, px - 8100), 0)
        dy = np.maximum(np.maximum(-6700 - py, py - 7300), 0)
        hors = np.sqrt(dx ** 2 + dy ** 2)
        hors = np.maximum(hors, np.maximum(py - 7600, 0) * 1.6)
        nu = fbm(px, py * 1.5, 3600, 7, 0.62, 310) + 0.35 * fbm(px, py * 2.2, 1100, 5, 0.6, 311)
        dense = lisse(200, 4200, hors + nu * 3200)
        w = np.where(terre, dense * lisse(-0.3, 0.35, nu), 0)[..., None]
        om = lisse(-0.05, 0.45, fbm(px - 260, py * 1.5 + 260, 3600, 7, 0.62, 310))[..., None]
        blanc = lin((246, 226, 214)) * om + lin((150, 164, 200)) * (1 - om)
        rgb = rgb * (1 - w * 0.92) + blanc * w * 0.92

    # ombres des parois : jamais de noir bouché sur les vues d'ensemble
    if not pres:
        creux_ = np.where(terre, np.clip(1 - rgb.sum(axis=2) / 0.1, 0, 1), 0)[..., None]
        rgb = rgb + creux_ * lin((58, 68, 88)) * (0.55 if vue == "carte" else 0.3)

    # voile d'air : plus dense au loin et dans les creux
    d0, portee, coul, hs, force = V["voile"] or (0, 1, (0, 0, 0), 1, 0.0)
    if force:
        if vue == "relief":                             # le voile part du premier plan de la carte
            d0 = float(np.percentile(dist[terre][::50], 12))
            portee = (float(np.percentile(dist[terre][::50], 99.5)) - d0) * 1.9
        t = np.clip(dist - d0, 0, None) / portee
        a = (1 - np.exp(-t ** 1.25)) * (0.45 + 0.55 * np.exp(-np.clip(alt, 0, None) / hs)) * force
        a = np.where(terre, np.clip(a, 0, 0.93), 0)[..., None]
        if pres:
            c = lin(coul)
        else:
            bleu = lin((132, 164, 214))
            c = bleu + (lin(coul) - bleu) * np.clip(t * 0.9, 0, 1)[..., None]
        rgb = rgb * (1 - a) + c * a
        if pres:                                         # le ciel rejoint le voile à l'horizon
            d = directions(meta, W, H)
            h_ = (lisse(0.09, 0.0, d[..., 2]) * force * 0.55 * ciel)[..., None]
            rgb = rgb * (1 - h_) + lin(coul) * h_
    if pres and V.get("rayons"):
        rgb = rayons(rgb, ciel, meta, V)

    # embruns au pied des chutes
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    for x, y, prof, r, zm in meta["embruns"]:
        rp = r * meta["px_par_m"] if vue == "carte" else r * meta["focale_px"] / max(prof, 1)
        if prof < 0 or (pres and prof > 1600):
            continue
        if not (-rp < x < W + rp and -rp < y < H + rp):
            continue
        x0, x1 = int(max(x - 3 * rp, 0)), int(min(x + 3 * rp + 1, W))
        y0, y1 = int(max(y - 3 * rp, 0)), int(min(y + 3 * rp + 1, H))
        if x1 <= x0 or y1 <= y0:
            continue
        u, v = xx[y0:y1, x0:x1], yy[y0:y1, x0:x1]
        g = np.exp(-(((u - x) / rp) ** 2 + ((v - y + rp * 0.25) / (rp * 0.75)) ** 2))
        g *= np.clip(0.75 + fbm(u, v, max(rp * 0.6, 3), 4, 0.6, 302) * 1.1, 0, 1)
        g *= lisse(3.0, 1.8, np.abs(u - x) / rp) * lisse(3.0, 1.8, np.abs(v - y) / rp)
        g = (g * (0.42 if pres else 0.6))[..., None]
        teinte = lin((96, 136, 176)) if V.get("aurore") else lin((244, 248, 252))
        rgb[y0:y1, x0:x1] = rgb[y0:y1, x0:x1] * (1 - g) + teinte * g

    # éclat autour des zones vives
    lum = rgb @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    vif = rgb * np.clip((lum - 0.9) / 1.2, 0, 1)[..., None]
    s = max(2.0, W / 420)
    petit = np.stack([ndi.gaussian_filter(vif[::2, ::2, k], s / 2) for k in range(3)], -1)
    halo = np.asarray(np.repeat(np.repeat(petit, 2, 0), 2, 1))[:H, :W]
    if halo.shape[:2] != (H, W):
        halo = np.pad(halo, ((0, H - halo.shape[0]), (0, W - halo.shape[1]), (0, 0)), mode="edge")
    rgb = rgb + halo * 0.35

    # courbe filmique, ombres bleutées et hautes lumières chaudes
    x = rgb * V["expo"]
    y = x * (2.35 * x + 0.06) / (x * (2.22 * x + 0.62) + 0.13)
    y = np.clip(y, 0, 1)
    srgb = np.where(y <= 0.0031308, y * 12.92, 1.055 * np.power(np.maximum(y, 1e-8), 1 / 2.4) - 0.055)
    l = (srgb @ np.array([0.3, 0.59, 0.11], np.float32))[..., None]
    srgb = l + (srgb - l) * 1.07
    bleu_ombre = 0.25 if vue == "carte" else (1.6 if pres else 1.0)
    srgb += (1 - l) ** 3 * np.array([-0.008, 0.002, 0.022], np.float32) * bleu_ombre + l ** 2 * np.array([0.012, 0.002, -0.014], np.float32)
    if vue != "carte":
        r2 = ((xx / W - 0.5) ** 2 + (yy / H - 0.5) ** 2) * 2
        srgb *= (1 - 0.17 * r2 ** 1.6)[..., None]
    # netteté
    flou = np.stack([ndi.gaussian_filter(srgb[..., k], 1.1) for k in range(3)], -1)
    srgb = srgb + (srgb - flou) * 0.32
    return Image.fromarray((np.clip(srgb, 0, 1) * 255 + 0.5).astype(np.uint8)), meta


if __name__ == "__main__":
    vue = sys.argv[1]
    im, _ = developper(vue)
    sortie = sys.argv[2] if len(sys.argv) > 2 else str(DOSSIER / "brut" / (vue + "_dev.png"))
    im.save(sortie)
    print(sortie, im.size)
