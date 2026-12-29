"""Référentiel d'assemblage d'un personnage et images d'entrée TRELLIS.2, à partir de son dossier « sources ».

    E:/TRELLIS-Studio/app/TRELLIS-Studio-main/.venv/Scripts/python.exe -I tools/perso/referentiel.py <personnage>

Lit data/personnages/<personnage>.json et sources/Manifest_pieces.json ; écrit <dossier>/referentiel.json et
<dossier>/elements/<id>/entree.png. L'entrée fournie (00_entree_trellis.png) est prise telle quelle, sauf pour les pièces
de « detourage_refait », détourées à nouveau depuis la vue RGB. Le référentiel sert aussi de liste à tools/trellis/file.py.
Repères : mètres, z vers le haut, sol = semelle, personnage face à -y, sa gauche en +x.
Pose : « seul », « miroir » (la pièce fournie est la droite, copiée à gauche), « paire » (deux exemplaires).
Configuration : principale (visible), dessous (sous la tenue), poche (rangé), variante (état interchangeable)."""
import argparse
import json
import shutil
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "trellis"))
from decoupe import ecris, lis, masque  # noqa: E402

RACINE = Path(__file__).resolve().parents[2]
U2NET = Path("E:/TRELLIS-Studio/app/TRELLIS-Studio-main/models/rembg/u2net.onnx")

_U2 = None


def detoure(im):
    """Masque U2-Net (modèle local de TRELLIS Studio) : il ne troue pas les surfaces de la couleur du fond."""
    global _U2
    if _U2 is None:
        import onnxruntime as ort
        _U2 = ort.InferenceSession(str(U2NET), providers=["CPUExecutionProvider"])
    h, w = im.shape[:2]
    x = cv2.resize(cv2.cvtColor(im, cv2.COLOR_BGR2RGB), (320, 320), interpolation=cv2.INTER_LANCZOS4).astype(np.float32) / 255.
    x = (x - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]
    y = _U2.run(None, {_U2.get_inputs()[0].name: x.transpose(2, 0, 1)[None].astype(np.float32)})[0][0, 0]
    y = (y - y.min()) / (y.max() - y.min())
    return (cv2.resize(y, (w, h), interpolation=cv2.INTER_CUBIC) > .5).astype(np.uint8) * 255


def entree(SRC, pid, vue, jours, refaits):
    """Entrée TRELLIS : celle du dossier sources, sauf pour les détourages troués, refaits depuis la vue RGB."""
    if pid not in refaits:
        out = cv2.imdecode(np.fromfile(str(SRC / "ELEMENTS" / pid / "00_entree_trellis.png"), np.uint8), cv2.IMREAD_UNCHANGED)
        ys, xs = np.nonzero(out[..., 3] > 127)
        return out, (int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1))
    im = lis(SRC / "ELEMENTS" / pid / f"{vue}.png")
    m = detoure(cv2.resize(im, None, fx=3, fy=3, interpolation=cv2.INTER_LANCZOS4))
    m = (cv2.resize(m, im.shape[1::-1], interpolation=cv2.INTER_AREA) > 127).astype(np.uint8) * 255
    ys, xs = np.nonzero(m)
    im, m = im[ys.min():ys.max() + 1, xs.min():xs.max() + 1], m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = m.shape
    k = 920 / max(h, w)
    W, H = max(1, round(w * k)), max(1, round(h * k))
    im = cv2.resize(im, (W, H), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_LANCZOS4)
    a = cv2.GaussianBlur(cv2.resize(m, (W, H), interpolation=cv2.INTER_LINEAR), (0, 0), max(.6, k * .4))
    out = np.zeros((1024, 1024, 4), np.uint8)
    y, x = (1024 - H) // 2, (1024 - W) // 2
    out[y:y + H, x:x + W, :3], out[y:y + H, x:x + W, 3] = im, a
    out[out[..., 3] == 0] = 0
    return out, (W, H)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("personnage")
    a = ap.parse_args()
    f = Path(a.personnage) if a.personnage.endswith(".json") else RACINE / "data/personnages" / f"{a.personnage}.json"
    cfg = json.loads(f.read_text(encoding="utf-8"))
    BASE = Path(cfg["dossier"])
    SRC = BASE / "sources"
    refaits = set(cfg.get("detourage_refait", []))
    priorite = cfg.get("priorite", [])
    manifeste = json.loads((SRC / "Manifest_pieces.json").read_text(encoding="utf-8-sig"))
    elements, travaux = {}, {}
    for num, p in enumerate(manifeste["pieces"], 1):
        dossier = Path(p["dossier"]).name
        pid = p["id"]
        m = cfg["pieces"].get(pid)
        if m is None:                                     # pièce absente de la fiche : valeurs par défaut, à régler
            print(f"ATTENTION {pid} : absent de la fiche, placé par défaut")
            m = dict(centre_m=[0, 0, 1], dimension_m=(p.get("cote_cm") or 20) / 100, axe=p.get("axe_cote") or "z",
                     pose="seul", configuration="principale")
        res = 0 if "blender" in m else m.get("resolution", cfg["resolution"])
        out, (W, H) = entree(SRC, dossier, p.get("vue_source") or p.get("angle_de_reference", "02_trois_quarts"), m.get("jours", False), refaits)
        cible = BASE / "elements" / dossier / "entree.png"
        if dossier in refaits:
            ecris(cible, out)
        else:                                             # copie octet pour octet du fichier fourni
            cible.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(SRC / "ELEMENTS" / dossier / "00_entree_trellis.png", cible)
        for nom, v in (("face", "01_face"), ("profil", "03_profil")):      # silhouettes de référence pour l'orientation
            im = lis(SRC / "ELEMENTS" / dossier / f"{v}.png")
            if max(im.shape[:2]) < 900:
                im = cv2.resize(im, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
            ecris(BASE / "elements" / dossier / "controle" / f"masque_{nom}.png", detoure(im))
        elements[dossier] = {
            "numero": num, "id": pid, "role": cfg.get("roles", {}).get(pid, pid), "nom": p["label"], "categorie": p["categorie"],
            "source": {"dossier": f"sources/{p['dossier']}", "vue": p.get("vue_source") or p.get("angle_de_reference", "02_trois_quarts"),
                       "entree": "refaite depuis la vue RGB" if dossier in refaits else "00_entree_trellis.png",
                       "cote_fiche_cm": p.get("cote_cm"), "axe_fiche": p.get("axe_cote"),
                       "matieres": p["matieres"], "montage_fiche": p["montage"], "controle_fiche": p["controle"]},
            "fabrication": {"methode": "trellis" if res else "blender", "resolution": res, "graine": m.get("graine", 7)},
            "montage": {"ancre": p["centre"], "centre_m": m["centre_m"], "dimension_m": m["dimension_m"], "axe": m["axe"],
                        "pose": m["pose"], "configuration": m["configuration"]},
            "sorties": {"sans_texture": f"elements/{dossier}/{p['glb'][:-4]}_sans_texture.glb",
                        "avec_texture": f"elements/{dossier}/{p['glb'][:-4]}.glb", "vues": f"elements/{dossier}/vues.png"},
        }
        if res:
            haut = m["dimension_m"] * (H / W if m["axe"] == "x" else 1.0)     # hauteur visible sur l'image, pour TRELLIS
            travaux[dossier] = {"image": f"elements/{dossier}/entree.png", "hauteur_m": round(float(haut), 4),
                                "resolution": res, "triangles": cfg.get("triangles", 200000), "graine": m.get("graine", 7)}
    ordre = sorted(travaux, key=lambda d: priorite.index(elements[d]["id"]) if elements[d]["id"] in priorite else 99)
    ref = {
        "personnage": cfg["nom_complet"], "taille_pieds_nus_m": cfg["taille_pieds_nus_m"], "taille_chausse_m": cfg["taille_chausse_m"],
        "reperes": {"unite": "m", "haut": "Z", "avant": "-Y", "gauche": "+X", "sol": "semelle"},
        "configurations": {"principale": "visible dans le personnage complet", "dessous": "sous la tenue, masqué",
                           "poche": "rangé, masqué", "variante": "état interchangeable, masqué"},
        "ancres": cfg["ancres"],
        "elements": elements,
        "prefixe": cfg["prefixe"], "dossier": BASE.as_posix(), "travaux": {d: travaux[d] for d in ordre},
    }
    (BASE / "referentiel.json").write_text(json.dumps(ref, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(elements), "elements,", len(travaux), "generations TRELLIS")


if __name__ == "__main__":
    main()
