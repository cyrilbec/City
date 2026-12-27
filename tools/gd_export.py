"""Quartier du Garden District (chantier M38), niveau /Game/Garden/L_GardenDistrict : quatre maisons inventées avec leurs intérieurs, grilles, jardins,
rues, voie et tramway. Maillages `gd_*` écrits à côté de ceux du bayou (import par unreal/scripts/bayou.py) ; description du quartier (copies, portes,
boîtes de collision, lampes, vie) dans out/bayou/ue/ajouts_garden.json, réunie par unreal/scripts/garden.py ; vie et tramway par le greffon VCGarden.

    blender -b --factory-startup -P tools/gd_export.py

Matières, pièces et maisons : tools/gd_socle.py.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gd_socle as T                  # noqa: E402
import gd_interieur, gd_abords, gd_tram                       # noqa: E402,E401


def main():
    T.gd_tram = gd_tram
    T.maison("gd_maison_fonte", 13.0, 11.0, 2.4, T.CREME, T.VOLET_NOIR, "fonte", 1)
    T.maison("gd_maison_colonnes", 14.5, 11.0, 2.8, T.BLANC, T.VOLET_VERT, "colonnes", 2)
    T.maison("gd_maison_tourelle", 12.0, 10.5, 2.5, T.CLIN_IVOIRE, T.VOLET_VERT, "tourelle", 3)
    T.cottage("gd_cottage")
    T.vantail("gd_porte"), T.vantail("gd_porte_cottage", 1.0, 2.55)
    meubles = gd_interieur.meubles(T)
    interieurs = {n: gd_interieur.interieur(T, n, m, meubles) for n, m in T.MAISONS.items()}
    gd_tram.tramway(T)
    Q = gd_abords.quartier(T, interieurs, meubles)
    for k in ("gd_blanc", "gd_creme", "gd_clin_ivoire", "gd_clin_rose", "gd_boiserie", "gd_brique", "gd_beton", "gd_pave_brique", "gd_ardoise", "gd_ardoise_brune", "gd_pierre"):
        T.MATIERES.get(k, {})["crasse"] = .55               # patine : coulures et taches des façades et des sols
    json.dump(dict(matieres=T.MATIERES, modules=T.FAITS), open(T.SORTIE / "matieres_garden.json", "w"), indent=0)
    json.dump(Q, open(T.SORTIE / "ajouts_garden.json", "w"))
    json.dump(T.GAZONS, open(T.SORTIE / "gazon_garden.json", "w"), separators=(",", ":"))
    print("[gd] herbe :", {k: len(v) for k, v in T.GAZONS.items()}, flush=True)
    print("[gd] fini", sum(T.FAITS.values()), "faces,", len(Q["boites"]), "boîtes", flush=True)


main()
