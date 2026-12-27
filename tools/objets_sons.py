"""Descriptions des sons des objets, pour le générateur local MOSS-SoundEffect. Python pur.

    python tools/objets_sons.py          # écrit data/modeles/sons_objets.json
    assets/generateur_sons/venv/Scripts/python.exe tools/armes_sons_ia.py --objets [motif] [--liste]

Les noms viennent de data/modeles/secteur_bayou.json (objets du secteur d'essai) et data/carte/destruction.json (casse par matière) :
le script refuse d'écrire s'il en manque un."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "blender"))
import armes_sons  # noqa: E402  (mêmes consignes au modèle que pour les armes)

# nom : (durée en s, en boucle, anglais, français)
SONS = {
    # chaise, banc, table
    "chaise_tiree": (1.5, False, "A cypress wood chair dragged back on a wooden plank floor, short rough scrape of the legs", "On tire la chaise sur les planches."),
    "bois_pose": (1.0, False, "A piece of wooden furniture set down on a plank floor, one soft dry wooden knock", "Un meuble de bois se pose."),
    "paille_craque": (1.5, False, "A woven straw chair seat crackling and creaking under the weight of someone sitting down", "La paille du siège craque."),
    "bois_craque": (1.5, False, "An old plank bench creaking under the weight of someone sitting down", "Le banc de planches grince sous le poids."),
    "chiffon": (2.0, False, "A cloth rag wiping a rough wooden table top, three soft rubbing strokes", "Un chiffon essuie la table."),
    # seau, caisse, tonneau
    "anse_tinte": (1.0, False, "A thin wire bail handle swinging against a pail, one light metallic clink", "L'anse de fil de fer tinte."),
    "seau_pose": (1.0, False, "A full wooden stave bucket with iron hoops set down on a plank floor, heavy thud and a slosh of water", "Le seau plein se pose, l'eau clapote."),
    "eau_versee": (3.0, False, "Water poured in a steady stream from a wooden bucket into a tub, splashing and gurgling", "On vide le seau."),
    "couvercle_grince": (1.5, False, "The hinged lid of a pine wood crate slowly opened, dry rusty hinge creak", "Le couvercle s'ouvre en grinçant."),
    "couvercle_claque": (1.0, False, "The lid of a pine wood crate falling shut, one flat wooden slam", "Le couvercle retombe d'un coup."),
    "caisse_posee": (1.0, False, "A heavy pine wood crate set down on a plank floor, one deep wooden thump", "La caisse se pose lourdement."),
    "tonneau_bascule": (1.5, False, "A heavy oak barrel tipped over onto its side on a wooden floor, hollow booming thud", "Le tonneau bascule sur le flanc."),
    "tonneau_roule": (3.0, True, "A heavy oak barrel with iron hoops rolling steadily on wooden planks, deep hollow rumble", "Le tonneau roule sur les planches."),
    "tonneau_pose": (1.0, False, "A heavy oak barrel stood back upright on a wooden floor, one hollow heavy knock", "On redresse le tonneau."),
    # lanterne
    "allumette": (2.0, False, "A kitchen match struck on a rough surface, sharp scratch then a small flare and soft flame", "On craque une allumette."),
    "globe_verre": (1.0, False, "The glass globe of a kerosene hurricane lantern lowered back into its iron frame, light glass clink and squeak", "Le globe de verre redescend."),
    "lanterne_posee": (1.0, False, "A rusty iron kerosene lantern set down on wood, small metal knock and a faint glass rattle", "La lanterne se pose."),
    # nasse
    "grillage_tinte": (1.5, False, "A crawfish trap made of wire mesh being shaken, thin metallic rattling and tinkling", "Le grillage de la nasse tinte."),
    "eau_plouf": (1.5, False, "A wire crawfish trap tossed into still swamp water, one medium splash and bubbles", "La nasse tombe à l'eau."),
    "eau_ruisselle": (3.0, False, "A wire trap lifted out of swamp water, water streaming and dripping back down", "L'eau ruisselle de la nasse."),
    # pirogue et pagaie
    "coque_cogne": (1.0, False, "The hull of a small cypress dugout boat bumping against a wooden dock, one hollow knock", "La coque heurte le ponton."),
    "eau_clapot": (6.0, True, "Gentle swamp water lapping against the hull of a small wooden boat", "L'eau clapote contre la coque."),
    "coque_glisse": (2.5, False, "A wooden dugout boat sliding off a muddy bank into calm water, wood scraping then a soft splash", "La pirogue glisse à l'eau."),
    "pagaie_plouf": (1.0, False, "A wooden paddle blade dipping into calm swamp water, one soft splash", "La pagaie entre dans l'eau."),
    "pagaie_egoutte": (2.0, False, "Water dripping from a raised wooden paddle into calm water, separate small drops", "La pagaie s'égoutte."),
    "pagaie_cogne": (1.0, False, "A wooden paddle knocking against the side of a wooden boat, one dull wooden knock", "La pagaie cogne le bordage."),
    # porte
    "loquet_bois": (1.0, False, "A wooden latch lifted on a plank cabin door, small dry wooden clack", "Le loquet de bois se soulève."),
    "porte_grince": (2.0, False, "An old plank cabin door swinging open slowly, long hinge creak", "La porte s'ouvre en grinçant."),
    "porte_claque": (1.0, False, "A plank cabin door slamming shut in its frame, one sharp wooden bang and latch rattle", "La porte claque."),
    "toc_toc": (0.8, False, "One single knock of knuckles on a plank wooden door", "Un coup frappé à la porte."),
    # casse, par matière
    "verre_brise": (1.5, False, "A pane of glass smashing, sharp crash and small shards falling", "Du verre se brise."),
    "poterie": (1.5, False, "A clay pot breaking on a hard floor, dull crack and fragments scattering", "Une poterie éclate."),
    "bois_qui_craque": (1.5, False, "Thick wooden planks splitting and breaking, loud cracks and splinters", "Du bois se fend et casse."),
    "choc_metal": (1.0, False, "A heavy object striking a thick piece of iron, one hard ringing metallic clang", "Un choc sonne sur du fer."),
    "tole_froissee": (1.5, False, "Thin sheet metal being crumpled and dented by a violent impact, crunching and wobbling", "La tôle se froisse."),
    "eclatement_pneu": (1.5, False, "An old car tire bursting, loud pop followed by a fast rush of air", "Un pneu éclate."),
    "dechirure": (1.0, False, "Heavy cotton cloth being torn apart in one quick rip", "Du tissu se déchire."),
    "choc_pierre": (1.0, False, "A heavy object striking brick and stone, one dull crack and gritty debris falling", "Un choc sur la brique ou la pierre, des éclats tombent."),
    "feuillage": (1.5, False, "Leafy branches and bushes being pushed through and shaken, dense leaf rustle and small twigs snapping", "Le feuillage froisse et les brindilles cassent."),
}


def noms_demandes():
    n = {s for o in json.loads((ROOT / "data" / "modeles" / "secteur_bayou.json").read_text(encoding="utf-8"))["objets"].values() for s in o.get("sons", {})}
    return n | {m["son"] for m in json.loads((ROOT / "data" / "carte" / "destruction.json").read_text(encoding="utf-8"))["matieres"].values()}


def main():
    manque, trop = noms_demandes() - set(SONS), set(SONS) - noms_demandes()
    if manque or trop:
        sys.exit(f"sans description : {sorted(manque)} ; plus demandés : {sorted(trop)}")
    sons = {k: {"duree_s": d, "boucle": b, "prompt": en + armes_sons.SUFFIXE, "negatif": armes_sons.NEGATIF, "description_fr": fr}
            for k, (d, b, en, fr) in sorted(SONS.items())}
    (ROOT / "data" / "modeles" / "sons_objets.json").write_text(json.dumps({"modele": "MOSS-SoundEffect v2.0 (tools/armes_sons_ia.py --objets)", "nombre": len(sons),
                                                                            "sons": sons}, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(len(sons), "sons d'objets décrits")


if __name__ == "__main__":
    main()
