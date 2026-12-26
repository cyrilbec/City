"""Écrit data/faune/referentiel.json (et data/faune/etat.json) à partir des fiches construites (out/faune/<id>/fiche.json, passes.json)
et de comportements.py. Python pur.

    python tools/faune/referentiel.py
"""
import json
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
sys.dont_write_bytecode = True

from comportements import ESPECES, SECTEUR          # noqa: E402

RACINE = ICI.parents[1]
SORTIE = RACINE / "out" / "faune"
DONNEES = RACINE / "data" / "faune"
ROBES = {"chien_catahoula": ["gris (merle bleu)", "rouge", "noir_feu"], "poule": ["rousse", "barree", "blanche", "noire"], "grand_heron": [], "alligator": []}

CONVENTIONS = dict(
    blender="mètres, z en haut ; la bête regarde +x, sa gauche est +y, pieds en z = 0 ; au repos tous les os ont les axes du monde",
    unreal="attendu : cm, (100x, -100y, 100z) à partir des valeurs Blender ; À VÉRIFIER au premier import (jamais essayé)",
    images_par_seconde=30,
    origine_des_clips="racine au sol ; clips d'eau (champ « eau ») : origine à la surface de l'eau",
    deplacement="clips sur place : c'est le jeu qui déplace la capsule, à la vitesse « vitesse_m_s » du clip ; les clips de saut, d'envol et d'atterrissage portent leur trajet depuis l'origine",
    fichiers="SK_<id>.glb (LOD0, squelette, toutes les animations, une piste par clip), SK_<id>_LOD1.glb, _LOD2.glb, textures/ (couleur, normale, ORM et variantes de robe)",
)


def lis(p, defaut=None):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else defaut


def main():
    ref = dict(secteur=SECTEUR, conventions=CONVENTIONS, sons="data/faune/sons.json", gestes="data/faune/gestes.json", animaux={})
    etat = dict(secteur=SECTEUR["id"], animaux={}, reprendre="docs/ANIMAUX.md")
    for ident, e in ESPECES.items():
        d = SORTIE / ident
        fiche = lis(d / "fiche.json")
        passes = lis(d / "passes.json", [])
        etat["animaux"][ident] = dict(
            construit=bool(fiche), passes_faites=[p["passe"] for p in passes], nombre_de_passes=len(passes), regle_4_passes=len(passes) >= 4,
            notes=[dict(passe=p["passe"], note=p["note"], animations=len(p["animations"])) for p in passes],
            animations=len(fiche["animations"]) if fiche else 0, triangles=fiche["triangles"] if fiche else None,
            planches=[str((d / f"passe{p['passe']}").relative_to(RACINE)).replace("\\", "/") for p in passes])
        if not fiche:
            continue
        clips = {a["nom"]: a for a in fiche["animations"]}
        a = dict(e)
        a["variantes_de_robe"] = ROBES[ident]
        for cle in ("locomotion", "locomotion_eau"):
            if cle in a:
                a[cle] = [dict(clip=l["clip"], vitesse_m_s=clips[l["clip"]]["vitesse_m_s"] if l["clip"] in clips else None) for l in a[cle]]
        a["modele"] = dict(famille=fiche["famille"], glb=fiche.get("glb"), dimensions_m=fiche["dimensions_m"], triangles_par_lod=fiche["triangles"], texture_px=fiche["texture_px"])
        a["squelette"] = [dict(os=n, parent=fiche["squelette"][p] if p >= 0 else None, tete_m=fiche["repos"][n]) for n, p in zip(fiche["squelette"], fiche["parents"])]
        a["points_de_contact"] = fiche["points"]
        a["points_par_clip"] = fiche.get("points_par_clip", {})
        a["animations"] = clips
        ref["animaux"][ident] = a
    DONNEES.mkdir(parents=True, exist_ok=True)
    (DONNEES / "referentiel.json").write_text(json.dumps(ref, ensure_ascii=False, indent=1), encoding="utf-8")
    (DONNEES / "etat.json").write_text(json.dumps(etat, ensure_ascii=False, indent=1), encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    for k, v in etat["animaux"].items():
        print(f"{k:18s} passes {v['passes_faites']}  animations {v['animations']}  triangles {v['triangles']}")


if __name__ == "__main__":
    main()
