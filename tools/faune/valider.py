"""Contrôle les bêtes construites, sans Blender ni Unreal : fiche, squelette, animations et événements demandés, sons, budget de triangles,
relecture des GLB (os, clips, durées, triangles, dimensions, bouclage des clips), automate du référentiel, nombre de passes.

    python tools/faune/valider.py [id,id]      # code 1 s'il reste un défaut ; les passes manquantes sont des défauts
"""
import json
import struct
import sys
from pathlib import Path

import numpy as np

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
sys.dont_write_bytecode = True

from comportements import ESPECES          # noqa: E402

RACINE = ICI.parents[1]
SORTIE = RACINE / "out" / "faune"
DONNEES = RACINE / "data" / "faune"
# le chien, compagnon vu de près et caressé, a droit à un peu plus que les 45 000 prévus d'abord (peau du labrador reprise telle quelle)
BUDGET = dict(chien_catahoula=(50000, 20000, 8000), poule=(62000, 26000, 9000), grand_heron=(62000, 26000, 9000), alligator=(60000, 25000, 9000))
REQUIS = dict(
    chien_catahoula="debout regarde marche trot galop fuite flaire assis debout_assis assis_debout couche debout_couche couche_debout dort manger boire gratte leche_patte ebroue etire "
                    "alerte aboie grogne attaque joie caresse caresse_assis donne_patte renifle saut_montee saut_descente nage nage_sur_place saute_eau sortie_eau touche mort",
    poule="repos regarde marche course fuite vol_court envol atterrissage picorer gratter boire toilette ebroue bain_de_poussiere couche se_coucher se_lever dormir perchoir_dort alerte "
          "caquet cri_alarme chant_de_ponte soumission manger_dans_la_main porte touche mort",
    grand_heron="repos repos_une_patte guet marche marche_guet peche boire toilette ebroue dormir alerte cri parade envol vol_battu vol_plane atterrissage touche mort",
    alligator="repos chauffe_gueule_ouverte dort regarde marche_haute rampe course se_dresse se_couche flotte nage nage_rapide nage_sous_eau plonge remonte au_fond glisse_a_l_eau "
              "sort_de_l_eau alerte souffle_menace mugit mugit_dans_l_eau claque_tete attaque attaque_eau roulade mange boire baille se_gratte touche mort")
# au moins ces événements doivent être datés dans ces clips
EVENEMENTS = dict(
    chien_catahoula=dict(marche="pas", trot="pas", galop="pas", aboie="aboiement", boire="lape", nage="clapot", saute_eau="plouf", mort="chute"),
    poule=dict(marche="pas", picorer="picore", envol="battement", vol_court="battement", cri_alarme="cri_alarme", mort="chute"),
    grand_heron=dict(marche="pas", marche_guet="pas_eau", peche="frappe", envol="battement", vol_battu="battement", cri="cri", mort="chute"),
    alligator=dict(marche_haute="pas_lourd", nage="sillage", mugit="mugissement", attaque="claquement_machoires", glisse_a_l_eau="plouf", mort="impact_sol"))
TYPES = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
TAILLES = dict(SCALAR=1, VEC2=2, VEC3=3, VEC4=4, MAT4=16)


class Glb:
    def __init__(self, p):
        b = p.read_bytes()
        magie, version, total = struct.unpack("<4sII", b[:12])
        assert magie == b"glTF" and version == 2 and total == len(b), "en-tête GLB"
        n = struct.unpack("<I", b[12:16])[0]
        self.j = json.loads(b[20:20 + n])
        self.bin = b[20 + n + 8:]

    def lis(self, i):
        a = self.j["accessors"][i]
        v = self.j["bufferViews"][a["bufferView"]]
        t, k = TYPES[a["componentType"]], TAILLES[a["type"]]
        debut = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        pas = v.get("byteStride", 0)
        if pas and pas != np.dtype(t).itemsize * k:
            return np.stack([np.frombuffer(self.bin, t, k, debut + pas * r) for r in range(a["count"])])
        return np.frombuffer(self.bin, t, a["count"] * k, debut).reshape(a["count"], k)

    def triangles(self):
        return sum(self.j["accessors"][p["indices"]]["count"] // 3 for m in self.j.get("meshes", []) for p in m["primitives"])

    def os(self):
        return [self.j["nodes"][k]["name"] for k in self.j["skins"][0]["joints"]] if self.j.get("skins") else []


def controle(ident):
    defauts, infos = [], []
    d = SORTIE / ident
    fiche = d / "fiche.json"
    if not fiche.exists():
        return ["pas de fiche.json : la bête n'est pas construite"], []
    f = json.loads(fiche.read_text(encoding="utf-8"))
    clips = {a["nom"]: a for a in f["animations"]}
    manquent = [c for c in REQUIS[ident].split() if c not in clips]
    if manquent:
        defauts.append("animations manquantes : " + " ".join(manquent))
    for c, e in EVENEMENTS[ident].items():
        if c in clips and e not in [x["nom"] for x in clips[c]["evenements"]]:
            defauts.append(f"événement « {e} » absent du clip {c}")
    for c, a in clips.items():
        for e in a["evenements"]:
            if not 0 <= e["image"] <= a["images"]:
                defauts.append(f"{c} : événement {e['nom']} hors du clip")
    # sons
    js = DONNEES / "sons.json"
    if js.exists():
        sons = json.loads(js.read_text(encoding="utf-8"))["sons"]
        noms = {e["nom"] for a in clips.values() for e in a["evenements"]}
        sans = sorted(n for n in noms if f"faune_{ident}_{n}" not in sons)
        if sans:
            defauts.append("événements sans son décrit : " + " ".join(sans))
    else:
        defauts.append("data/faune/sons.json absent")
    # automate
    e = ESPECES[ident]
    cites = [c for et in e["automate"].values() for c in et.get("clips", []) + [et.get(k) for k in ("entree", "sortie", "apres", "reveil") if et.get(k) in clips or et.get(k)]
             if c not in e["automate"]]
    cites += [c for h in e["activites"].values() for c in h] + [l["clip"] for k in ("locomotion", "locomotion_eau") for l in e.get(k, [])]
    inconnus = sorted({c for c in cites if c not in clips} - {"trotte", "assis", "joue", "flaire", "picorer", "couve"} - set(clips))
    if inconnus:
        infos.append("noms de l'automate ou des horaires qui ne sont pas des clips : " + " ".join(inconnus))
    # fichiers
    for k, suf in enumerate(("", "_LOD1", "_LOD2")):
        p = d / f"SK_{ident}{suf}.glb"
        if not p.exists():
            defauts.append(f"{p.name} absent")
            continue
        g = Glb(p)
        t = g.triangles()
        if t > BUDGET[ident][k]:
            defauts.append(f"{p.name} : {t} triangles, budget {BUDGET[ident][k]}")
        if set(g.os()) != set(f["squelette"]):
            defauts.append(f"{p.name} : os différents de la fiche ({len(g.os())} contre {len(f['squelette'])})")
        if k:
            continue
        infos.append(f"LOD0 relu : {t} triangles, {len(g.os())} os, {len(g.j.get('animations', []))} clips, {len(g.j.get('images', []))} textures")
        lus = {a["name"]: a for a in g.j.get("animations", [])}
        absents = [c for c in clips if c not in lus]
        if absents:
            defauts.append("clips absents du GLB : " + " ".join(absents))
        for nom, a in clips.items():
            if nom not in lus:
                continue
            an = lus[nom]
            duree = max(g.j["accessors"][s["input"]]["max"][0] for s in an["samplers"]) - min(g.j["accessors"][s["input"]]["min"][0] for s in an["samplers"])
            if abs(duree - a["duree_s"]) > .05:
                defauts.append(f"{nom} : durée {duree:.2f} s dans le GLB, {a['duree_s']} s dans la fiche")
            ecart = 0.
            for ch in an["channels"]:
                v = g.lis(an["samplers"][ch["sampler"]]["output"]).astype(float)
                if not np.isfinite(v).all():
                    defauts.append(f"{nom} : valeurs non finies")
                    break
                if a["boucle"] and len(v) > 1:
                    x, y = v[0], v[-1]
                    if ch["target"]["path"] == "rotation":
                        ecart = max(ecart, float(min(np.abs(x - y).max(), np.abs(x + y).max())))
            if ecart > .06:
                defauts.append(f"{nom} : boucle qui saute (écart de quaternion {ecart:.2f})")
    for p in d.glob("textures/*.png"):
        if p.stat().st_size < 1000:
            defauts.append(f"texture vide : {p.name}")
    jp = d / "passes.json"
    passes = json.loads(jp.read_text(encoding="utf-8")) if jp.exists() else []
    if len(passes) < 4:
        defauts.append(f"{len(passes)} passe(s) sur les 4 exigées")
    for clip in clips:
        n = sum(clip in p["animations"] and "anims" in p["planches"] for p in passes)
        if len(passes) >= 4 and n < 4:
            defauts.append(f"{clip} : vu dans {n} passes seulement")
    return defauts, infos


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ids = sys.argv[1].split(",") if len(sys.argv) > 1 else list(ESPECES)
    total = 0
    for ident in ids:
        defauts, infos = controle(ident)
        print(f"== {ident} : {len(defauts)} défaut(s)")
        for x in infos:
            print("   ", x)
        for x in defauts:
            print("  ! ", x)
        total += len(defauts)
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
