"""Tête MetaHuman d'un personnage secondaire (Léontine, puis les autres de « Long Live Royal ») : même fabrication que Rémy (remy.py), sans corps ni
vêtements. Dans le jeu, la tête est posée sur le corps d'un passant (VCTete.cpp ; histoire : « tete » de l'acteur).

Aucun téléchargement : visage mélangé à partir des préréglages inventés d'Epic, peau haute définition déjà reçue (/Game/Passants/MH, 22/12), cheveux en mèches
du Core Data. Seul service en ligne : l'étape « rig » (envoi du visage inventé au service MetaHuman d'Epic, environ une minute). **Demander l'accord de
l'utilisateur avant de la lancer pour un nouveau personnage.**

    bash tools/histoires/personnage_mh.sh <Nom> modele              visage et peau : /Game/<Nom>/MHC_<Nom>
    bash tools/histoires/personnage_mh.sh <Nom> rig,assembler,importer      -> /Game/MetaHumans/MHC_<Nom>/BP_MHC_<Nom>
    bash tools/histoires/personnage_mh.sh <Nom> importer            cheveux seuls (couleur, coupe) : hors ligne

VC_PERSO : le nom dans PERSONNAGES ; VC_PERSO_ETAPES : les étapes.
"""
import os
import sys
from pathlib import Path

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
PERSONNAGES = {
    # base : le préréglage dont on garde la peau ; visage : mélange des formes ; melanine et blanc : couleur des cheveux
    "Leontine": dict(base="Asha", visage="Asha:0.42,Sook-ja:0.38,Grace:0.20", meches=dict(Cheveux=("Hair", "Hair_S_Coil"), Sourcils=("Eyebrows", "Eyebrows_M_Thin"),
                     Cils=("Eyelashes", "Eyelashes_S_Sparse")), melanine=.12, rougeur=0.0, blanc=.62),
}
NOM = os.environ["VC_PERSO"]
P = PERSONNAGES[NOM]
os.environ["VC_REMY_VISAGE"], os.environ["VC_REMY_MELANINE"], os.environ["VC_REMY_ROUGEUR"] = P["visage"], str(P["melanine"]), str(P["rougeur"])
import remy  # noqa: E402

remy.BASE, remy.PERSO = f"/Game/Passants/MH/MHC_{P['base']}", f"/Game/{NOM}/MHC_{NOM}"
remy.MODELE, remy.ASSEMBLE, remy.MH = f"/Game/{NOM}/Modele", f"/Game/{NOM}/Assemble", f"/Game/MetaHumans/MHC_{NOM}"
remy.SORTIE = remy.RACINE / "out" / "vieux_carre" / NOM.lower()
remy.ETAPES = []
EAL, MEL, log = remy.EAL, remy.MEL, remy.log


def modele():
    neuf = not EAL.does_asset_exist(remy.PERSO)
    if neuf and EAL.duplicate_asset(remy.BASE, remy.PERSO) is None:
        raise RuntimeError("copie impossible : " + remy.BASE)
    sub, c = remy.ouvre()
    try:
        if sub.can_build_meta_human(c) and os.environ.get("VC_REFAIRE") != "1" and not neuf:
            raise RuntimeError(f"MHC_{NOM} est riggé : « modele » remélangerait le visage (VC_REFAIRE=1 pour le vouloir)")
        remy.melange(sub, c)
        w = getattr(unreal, "MetaHumanGeneratorSubsystemWrapper", None)
        if w is not None:
            try:
                w.reset_neck_to_body(c)
            except Exception as e:
                log("cou non recalé :", str(e)[:120])
    finally:
        sub.remove_object_to_edit(c)
    EAL.save_loaded_asset(c)
    log("modèle écrit :", remy.PERSO)


def blanchir(grooms):
    """Cheveux gris ou blancs : part de poils blancs (WhiteAmount) ; les sourcils grisonnent moins, les cils restent foncés."""
    for nom, (_, _, mats) in grooms.items():
        part = P["blanc"] * dict(Cheveux=1.0, Sourcils=.55).get(nom, 0.0)
        for _, mi in mats:
            noms = [str(p) for p in MEL.get_scalar_parameter_names(mi)]
            mere = mi.get_editor_property("parent")
            for p in noms:
                if p == "WhiteAmount":
                    MEL.set_material_instance_scalar_parameter_value(mi, p, part)
                elif p.startswith("White"):                          # mélanine des poils blancs : celle d'Epic
                    MEL.set_material_instance_scalar_parameter_value(mi, p, MEL.get_material_instance_scalar_parameter_value(mere, p)
                                                                     if isinstance(mere, unreal.MaterialInstanceConstant) else MEL.get_material_default_scalar_parameter_value(mere, p))
                elif p == "hairMelanin" and nom == "Cils":
                    MEL.set_material_instance_scalar_parameter_value(mi, p, .8)
            log("blanc :", nom, round(part, 2), "WhiteAmount" in noms)
            MEL.update_material_instance(mi)
            EAL.save_loaded_asset(mi)


def importer():
    import remy_import as ri
    ri.MECHES = P["meches"]
    tete, abp = ri.assemblee()
    if tete is None:
        raise RuntimeError("tête non assemblée : étapes rig puis assembler d'abord")
    corps = next((a.get_asset() for a in ri.actifs(remy.ASSEMBLE, "SkeletalMesh") if str(a.asset_name).endswith("BodyMesh")), None)
    if corps is None:
        raise RuntimeError("corps assemblé introuvable")
    m = ri.meches(tete)
    blanchir(m)
    ri.blueprint(corps, tete, m, abp)
    EAL.save_directory(remy.MH, True, True)


def etapes():
    remy.AR.search_all_assets(True)
    for e in [x for x in (os.environ.get("VC_PERSO_ETAPES") or "modele").split(",") if x]:
        log("étape", e, NOM)
        if e == "modele":
            modele()
        elif e == "rig":
            yield from remy.rig()
        elif e == "assembler":
            yield from remy.assembler()
        elif e == "importer":
            importer()
        else:
            raise RuntimeError("étape inconnue : " + e)
        yield


remy.etapes = etapes
remy.main()
