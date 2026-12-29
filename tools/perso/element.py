"""Finition d'un élément sorti de TRELLIS.2 : orientation, cote, version sans et avec texture, vues de contrôle.

    blender -b --factory-startup --python-exit-code 1 -P tools/perso/element.py -- <personnage> [id,id] [--passe N] [--refaire]

Lit <dossier>/referentiel.json ; écrit dans <dossier>/elements/<id>/ : <Nom>_sans_texture.glb, <Nom>.glb (BaseColor cuite
à partir des tuiles de sources/MATERIAUX_PBR et du détail de la texture TRELLIS), mesures.json, vues.png.
Sans id : tous les éléments dont modele_brut.glb existe et qui ne sont pas à jour."""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import commun as C  # noqa: E402
import matieres as Mt  # noqa: E402
import armes_perso  # noqa: E402


def silhouette(P, n=128):
    """Masque d'un nuage (colonnes : horizontale, verticale), cadré sur sa boîte en gardant les proportions."""
    lo, hi = P.min(0), P.max(0)
    k = (n - 3) / max(hi - lo)
    q = ((P - lo) * k + (n - (hi - lo) * k) / 2).astype(int)
    m = np.zeros((n, n), bool)
    m[n - 1 - q[:, 1], q[:, 0]] = True
    for _ in range(1):                                   # bouche les trous du semis
        m[1:] |= m[:-1]
        m[:, 1:] |= m[:, :-1]
    return m


def masque_ref(f, n=128):
    im = bpy.data.images.load(str(f))
    w, h = im.size
    a = np.array(im.pixels[:], np.float32).reshape(h, w, 4)[..., 0] > .5      # ligne 0 en bas
    bpy.data.images.remove(im)
    ys, xs = np.nonzero(a)
    return silhouette(np.stack([xs, ys], 1).astype(np.float64), n)


def iou(a, b):
    return (a & b).sum() / max(1, (a | b).sum())


def oriente(obj, dossier):
    """Lacet (et bascule si besoin) qui accordent les silhouettes de face et de profil avec les vues de la fiche."""
    V = C.sommets(obj)
    V = V[:: max(1, len(V) // 120000)]
    V = V - V.mean(0)
    face, profil = (masque_ref(dossier / "controle" / f"masque_{n}.png") for n in ("face", "profil"))

    def note(a, t=0.0, q=0.0):
        """q : quart de tour autour de z d'abord, puis bascule t autour de x, puis lacet a."""
        c, s = math.cos(q), math.sin(q)
        x0, y0 = c * V[:, 0] - s * V[:, 1], s * V[:, 0] + c * V[:, 1]
        c, s = math.cos(t), math.sin(t)
        vy, vz = c * y0 - s * V[:, 2], s * y0 + c * V[:, 2]
        c, s = math.cos(a), math.sin(a)
        x, y = c * x0 - s * vy, s * x0 + c * vy
        sf = iou(silhouette(np.stack([x, vz], 1)), face)
        # profil : caméra d'un côté ou de l'autre
        sp = max(iou(silhouette(np.stack([y, vz], 1)), profil), iou(silhouette(np.stack([-y, vz], 1)), profil))
        return sf + .7 * sp - .02 * abs(a) - .03 * abs(t) - .01 * abs(q)

    lacets = [math.radians(d) for d in range(-75, 76, 5)]
    a, t, q = max(lacets, key=note), 0.0, 0.0
    if note(a) / 1.7 < .6:                                 # pièce sortie couchée : bascule et quart de tour
        a, t, q = max(((l, math.radians(d), math.radians(k)) for k in (0, 90, -90, 180)
                       for d in range(-90, 91, 15) for l in lacets), key=lambda p: note(*p))
    a = max((a + math.radians(d) for d in range(-4, 5)), key=lambda l: note(l, t, q))
    return a, t, q, note(a, t, q) / 1.7


def pose(obj, el, lacet, bascule=0.0, quart=0.0):
    obj.data.transform(Matrix.Rotation(lacet, 4, "Z") @ Matrix.Rotation(bascule, 4, "X") @ Matrix.Rotation(quart, 4, "Z"))
    V = C.sommets(obj)
    d = V.max(0) - V.min(0)
    m = el["montage"]
    k = m["dimension_m"] / d["xyz".index(m["axe"])]
    centre = (V.max(0) + V.min(0)) / 2
    obj.data.transform(Matrix.Scale(k, 4) @ Matrix.Translation(-Vector(centre)))
    obj.data.update()
    return [round(float(v), 4) for v in d * k]


def main():
    qui, seuls, opt = C.arguments()
    C.charge(qui)
    passe, refaire = opt["passe"], opt["refaire"]
    ref = json.loads((C.BASE / "referentiel.json").read_text(encoding="utf-8"))
    for did, el in ref["elements"].items():
        if seuls and did not in seuls and el["id"] not in seuls:
            continue
        dossier = C.BASE / "elements" / did
        brut = dossier / "modele_brut.glb"
        sortie = C.BASE / el["sorties"]["avec_texture"]
        arme = el["fabrication"]["methode"] == "blender"
        if not arme and not brut.exists():
            continue
        if not (refaire or seuls) and sortie.exists() and (arme or sortie.stat().st_mtime > brut.stat().st_mtime):
            continue
        C.vide()
        if arme:
            obj = armes_perso.construit(C.CFG["pieces"][el["id"]]["blender"])
            lacet, bascule, quart, note = 0.0, 0.0, 0.0, 1.0
            dims = pose(obj, el, lacet)
        else:
            obj = C.importe(brut)
            C.nettoie(obj, el["role"])
            lacet, bascule, quart, note = oriente(obj, dossier)
            if el["role"] in C.CFG.get("orientation_deg", {}):      # imposée par la fiche : [quart, bascule, lacet]
                quart, bascule, lacet = (math.radians(v) for v in C.CFG["orientation_deg"][el["role"]])
            lacet += math.radians(C.CFG.get("lacet_deg", {}).get(el["id"], 0))
            dims = pose(obj, el, lacet, bascule, quart)
            if el["id"] in C.CFG.get("aplati", {}):      # plaque lisse : le relief inventé sur la face avant (-y) est rabattu
                V = C.sommets(obj)
                avant = V[:, 1].max() - (V[:, 1].max() - V[:, 1].min()) * C.CFG["aplati"][el["id"]]
                V[:, 1] = np.maximum(V[:, 1], avant)
                obj.data.vertices.foreach_set("co", V.astype(np.float32).ravel())
                obj.data.update()
        obj.name = el["id"]
        C.exporte(obj, C.BASE / el["sorties"]["sans_texture"], Mt.argile())
        C.vues([obj], dossier / "controle" / "_sans.png", argile=Mt.argile())
        Mt.habille(obj, el, dossier)
        C.exporte(obj, sortie)
        C.vues([obj], dossier / "controle" / "_avec.png")
        C.planche([dossier / "controle" / "_sans.png", dossier / "controle" / "_avec.png"], dossier / "vues.png")
        if passe:
            C.copie(dossier / "vues.png", dossier / "controle" / f"passe_{passe}.png")
        (dossier / "mesures.json").write_text(json.dumps(dict(
            lacet_deg=round(math.degrees(lacet), 1), bascule_deg=round(math.degrees(bascule), 1), quart_deg=round(math.degrees(quart)), accord_silhouettes=round(float(note), 3), dimensions_m=dims,
            triangles=sum(len(p.vertices) - 2 for p in obj.data.polygons))), encoding="utf-8")
        print(f"ELEMENT {did} lacet {math.degrees(lacet):.0f} bascule {math.degrees(bascule):.0f} quart {math.degrees(quart):.0f} accord {note:.2f} dims {dims}", flush=True)


if __name__ == "__main__":
    main()
