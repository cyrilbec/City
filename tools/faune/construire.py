"""Construit une ou plusieurs bêtes : maillage, textures, squelette, poids, animations, niveaux de détail, GLB, planches de contrôle.

blender -b --factory-startup --python-exit-code 1 -P tools/faune/construire.py -- <id[,id...]|secteur> [--passe N] [--planches modele,anims|non]
        [--anims a,b] [--sans-export] [--note "ce que cette passe corrige"]
Écrit out/faune/<id>/ : SK_<id>.glb (LOD0 et toutes les animations), SK_<id>_LOD1.glb, _LOD2.glb, textures/, fiche.json, passe<N>/*.png
"""
import json
import math
import os
import sys
import time
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
sys.dont_write_bytecode = True

import bpy                                   # noqa: E402
import numpy as np                           # noqa: E402

import commun as C                           # noqa: E402
import outils_blender as O                   # noqa: E402
import planches as Pl                        # noqa: E402
import familles                              # noqa: E402

T0 = time.time()
CLIPS_DE_CONTACT = ("debout", "assis", "caresse", "caresse_assis", "donne_patte", "manger", "repos", "manger_dans_la_main", "soumission", "porte", "couche", "mort", "dort")


def log(*a):
    print(f"[faune {time.time() - T0:6.1f}s]", *a, flush=True)


def options():
    a = sys.argv[sys.argv.index("--") + 1:]
    o = dict(ids=a[0].split(","), passe=None, planches=["modele", "anims"], anims=None, export=True, note="", robe=None)
    i = 1
    while i < len(a):
        if a[i] == "--passe":
            o["passe"] = int(a[i + 1]); i += 1
        elif a[i] == "--planches":
            o["planches"] = [] if a[i + 1] == "non" else a[i + 1].split(","); i += 1
        elif a[i] == "--anims":
            o["anims"] = a[i + 1].split(","); i += 1
        elif a[i] == "--note":
            o["note"] = a[i + 1]; i += 1
        elif a[i] == "--sans-export":
            o["export"] = False
        elif a[i] == "--robe":                                      # planches avec une autre robe (contrôle), sans rien exporter
            o["robe"] = a[i + 1]; o["export"] = False; i += 1
        i += 1
    return o


def construit(ident, opt):
    O.vide()
    b = familles.bete(ident)                                   # voir familles.py
    dossier = C.SORTIE / ident
    dossier.mkdir(parents=True, exist_ok=True)
    ao = None
    td = dossier / "textures"
    if hasattr(b, "construit_objet"):                          # famille qui fabrique elle-même objet et matières
        ao = O.armature(f"SK_{ident}", b.sq, long=b.taille * .06)
        o = b.construit_objet(ao, dossier)
    else:
        ma = b.maillage()
        log(ident, "maillage", ma.n, "sommets")
        ao = O.armature(f"SK_{ident}", b.sq, long=b.taille * .06)
        o, uv, dep = O.objet(f"M_{ident}", ma, b.sq, ao)
        part = ma.tableaux()[3]
        peintre = b.peintre()
        alb, nor, orm = O.textures(o, uv, dep, b.texture, part, ma.parts, peintre)
        ia = O.image(f"T_{ident}_couleur", alb, td)
        inor = O.image(f"T_{ident}_normale", nor, td, True)
        io_ = O.image(f"T_{ident}_orm", orm, td, True)
        o.data.materials.append(O.matiere(f"MI_{ident}", ia, inor, io_))
        for nom, robe in b.variantes_de_robe().items():
            av, _, _ = O.textures(o, uv, dep, b.texture, part, ma.parts, b.peintre(robe))
            iv = O.image(f"T_{ident}_couleur_{nom}", av, td)
            if opt["robe"] == nom:
                o.data.materials[0] = O.matiere(f"MI_{ident}", iv, inor, io_)
    log(ident, "objet et textures")
    anims = b.animations()
    if opt["anims"]:
        anims = [a for a in anims if a.nom in opt["anims"]]
    for a in anims:
        O.action(ao, a)
    O.repos(ao)
    log(ident, len(anims), "animations", sum(a.images + 1 for a in anims), "images")
    tri = O.triangles(o)
    lods = [O.reduit(o, ao, int(tri * r), f"M_{ident}_LOD{k}") for k, r in enumerate(getattr(b, "lods", (.40, .13)), 1)]
    info = dict(id=ident, famille=b.famille, squelette=b.sq.noms, parents=b.sq.parent,
                repos={n: [round(float(v), 5) for v in b.sq.tete[k]] for k, n in enumerate(b.sq.noms)},
                triangles=[tri] + [O.triangles(x) for x in lods], texture_px=b.texture,
                dimensions_m=[round(float(v), 4) for v in o.dimensions],
                animations=[dict(nom=a.nom, images=a.images, duree_s=round(a.duree, 3), boucle=a.boucle, vitesse_m_s=round(float(a.vitesse), 3),
                                 evenements=[dict(image=i, temps_s=round(i / C.IPS, 3), nom=n) for i, n in a.evenements], transitions=a.transitions,
                                 **({"eau": a.eau} if getattr(a, "eau", None) else {}), **({"chasse": a.chasse} if getattr(a, "chasse", None) else {})) for a in anims],
                points=b.points())
    # où sont les points de contact pendant les clips d'interaction (au milieu du clip), pour placer la main du personnage
    info["points_par_clip"] = {}
    for a in anims:
        if a.nom in CLIPS_DE_CONTACT:
            p = a.f(1. if a.nom == "mort" else .5)
            info["points_par_clip"][a.nom] = {n: [round(float(v), 4) for v in p.point(d["os"], d["m"])] for n, d in info["points"].items()}
    for x in lods:
        x.hide_render = x.hide_viewport = True
    if opt["export"] and not opt["anims"]:
        O.exporte(dossier / f"SK_{ident}.glb", ao, o)
        for k, x in enumerate(lods, 1):
            x.hide_viewport = False
            O.exporte(dossier / f"SK_{ident}_LOD{k}.glb", ao, x, animations=False)
            x.hide_viewport = True
        info["glb"] = [f"out/faune/{ident}/SK_{ident}{s}.glb" for s in ("", "_LOD1", "_LOD2")]
        log(ident, "GLB", round((dossier / f"SK_{ident}.glb").stat().st_size / 1e6, 2), "Mo")
    # ---- journal des passes
    jf = dossier / "passes.json"
    passes = json.loads(jf.read_text(encoding="utf-8")) if jf.exists() else []
    if opt["passe"]:
        passes = [p for p in passes if p["passe"] != opt["passe"]] + [dict(passe=opt["passe"], note=opt["note"], planches=opt["planches"],
                                                                         animations=[a.nom for a in anims])]
        passes.sort(key=lambda p: p["passe"])
        jf.write_text(json.dumps(passes, ensure_ascii=False, indent=1), encoding="utf-8")
    if not opt["anims"]:
        (dossier / "fiche.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    # ---- planches
    pd = dossier / f"passe{opt['passe'] or 0}"
    if opt["planches"]:
        st = Pl.Studio(b.taille)
        st.expo = getattr(b, "expo", .9)
        if "modele" in opt["planches"]:
            vues = b.vues(ao)
            O.repos(ao)
            w, h = 560, 420
            img = np.zeros((h * math.ceil(len(vues) / 3), w * 3, 3), np.float32)
            for k, (leg, anim, image_, d, cible, dist) in enumerate(vues):
                if anim:
                    O.joue(ao, anim, image_)
                else:
                    O.repos(ao)
                st.vise(d, cible, dist)
                y, x = k // 3 * h, k % 3 * w
                img[y:y + h, x:x + w] = st.rend(w, h)
                Pl.ecrit(img, x + 6, y + 6, leg, 3, (0, 0, 0))
            O.repos(ao)
            Pl.enregistre(img, pd / "modele.png")
        if "anims" in opt["planches"]:
            for nom_vue, d in (("cote", (0.02, -1, .10)), ("trois_quarts", (.85, -.55, .42))):
                for k in range(0, len(anims), 7):
                    cible, dist, suivre = b.cadre_anim()
                    Pl.animations(pd / f"anim_{nom_vue}_{k // 7 + 1}.png", st, ao, anims[k:k + 7], d, cible, dist, n=8, suivre=suivre)
        log(ident, "planches", pd)
    return info


if __name__ == "__main__":
    opt = options()
    ids = []
    for i in opt["ids"]:
        ids += familles.groupe(i)
    for i in ids:
        construit(i, opt)
    log("fini", ids)
