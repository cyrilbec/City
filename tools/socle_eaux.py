"""Eaux de la grande carte : deux textures couvrant toute la carte, lues par les matières d'eau selon la position (unreal/scripts/socle.py).

    python tools/socle_eaux.py            (lancé par tools/socle.py ; écrit out/carte/socle/eau_couleur.png, eau_ondes.png, eaux_carte.json)

D'après out/carte/monde.npz (genre d'eau, milieu) et monde/commun/eaux.json. Chaque maille d'eau prend l'aspect de son genre, puis les genres voisins sont
fondus sur « fondu_m » : la mer et le fleuve ne se touchent plus par un bord droit. Dans le delta, l'eau est celle du delta, avec un panache au large.
Couleur : racine de la couleur linéaire en RVB (les eaux sombres n'ont que deux niveaux sur 8 bits en linéaire), rugosité en alpha.
Ondes : reflet, houle, clapot, rides.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

RACINE = Path(__file__).resolve().parent.parent
COTE = 1024                                        # pixels : 23 m par pixel en x, 17 m en y ; le fondu fait 90 m
CLES = ("rugosite", "reflet", "houle", "clapot", "rides")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--carte", type=Path, default=RACINE / "out" / "carte")
    ap.add_argument("--sortie", type=Path)                      # défaut : <carte>/socle
    o = ap.parse_args()
    CARTE, sortie = o.carte, o.sortie or o.carte / "socle"
    cfg = json.loads((RACINE / "monde" / "commun" / "eaux.json").read_text(encoding="utf-8"))
    m = json.loads((CARTE / "monde.json").read_text(encoding="utf-8"))
    z = np.load(CARTE / "monde.npz")
    genre, milieu = z["genre"], z["milieu"]
    x0, y0, x1, y1 = m["boite"]
    X, Y = np.meshgrid(x0 + (np.arange(COTE) + 0.5) * (x1 - x0) / COTE, y1 - (np.arange(COTE) + 0.5) * (y1 - y0) / COTE)      # rangée 0 au nord
    i = np.clip(np.round((Y - y0) / m["pas"]).astype(int), 0, genre.shape[0] - 1)
    j = np.clip(np.round((X - x0) / m["pas"]).astype(int), 0, genre.shape[1] - 1)
    G, mil = genre[i, j], milieu[i, j]
    mouille = G > 0
    pix = ((y1 - y0) / COTE, (x1 - x0) / COTE)
    flou = lambda a, mètres: ndi.gaussian_filter(a.astype(np.float32), (mètres / pix[0], mètres / pix[1]))       # noqa: E731
    # la terre prend le genre de l'eau la plus proche : rien ne déteint sur la rive
    proche = ndi.distance_transform_edt(~mouille, sampling=pix, return_distances=False, return_indices=True)
    G = G[tuple(proche)]

    genres = list(cfg["genres"].values())
    # torrents : une rivière de montagne est claire et froide, celle de la plaine est chargée
    haut = np.clip((flou(np.where(mouille, np.nan_to_num(z["eau"])[i, j], z["h"][i, j]), 60.0) - cfg["torrent"]["altitude_m"][0]) / (cfg["torrent"]["altitude_m"][1] - cfg["torrent"]["altitude_m"][0]), 0, 1)
    torrent = haut * flou(G == cfg["genres"]["riviere"]["code"], cfg["fondu_m"])
    W = np.stack([flou((G == g["code"]), cfg["fondu_m"] if g["code"] != 6 else 25.0) for g in genres])
    W /= np.maximum(W.sum(axis=0), 1e-6)
    V = np.array([g["couleur"] + [g[k] for k in CLES] for g in genres], np.float32)          # genre x 8
    P = np.tensordot(W, V, axes=([0], [0]))                                                  # y, x, 8
    P += (np.array(cfg["torrent"]["couleur"] + [cfg["torrent"][c] for c in CLES], np.float32) - P) * torrent[..., None]
    d = cfg["delta"]
    k = m["milieux"].index(d["milieu"])
    part = np.clip(flou((mil == k), d["panache_m"]) * 1.7, 0, 1)                             # le panache déborde du delta, puis s'éteint
    part *= np.where(np.isin(G, (1, 2, 4)), 1.0, 0.0)
    part = flou(part, cfg["fondu_m"])
    P += (np.array(d["couleur"] + [d[c] for c in CLES], np.float32) - P) * part[..., None]

    sortie.mkdir(parents=True, exist_ok=True)
    octets = lambda a: np.clip(np.round(a * 255), 0, 255).astype(np.uint8)                        # noqa: E731
    Image.fromarray(np.dstack([octets(np.sqrt(P[..., :3])), octets(P[..., 3])]), "RGBA").save(sortie / "eau_couleur.png")
    Image.fromarray(octets(P[..., 4:]), "RGBA").save(sortie / "eau_ondes.png")
    (sortie / "eaux_carte.json").write_text(json.dumps({"boite": [x0, y0, x1, y1]}), encoding="utf-8")
    print("eaux : textures de %d pixels, delta sur %.1f %% de la carte" % (COTE, 100 * float((part > 0.5).mean())))


if __name__ == "__main__":
    main()
