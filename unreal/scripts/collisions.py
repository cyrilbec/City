"""Collisions du promeneur : objets de la ville et gens de la foule.

Étape `collisions` de `importer.py` (jouée après `foule` et `oiseaux` ; seule : `VC_ETAPES=collisions`, ou
`UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=unreal/scripts/collisions.py -nullrhi -unattended`, quelques minutes).
Rejouable : tout est modifié EN PLACE (maillages de modules, acteurs du niveau, Blueprints de la foule), rien n'est réimporté ni reconstruit.
Sous-étapes `VC_COLLISIONS=assets,acteurs,foule` (défaut : les trois) ; `VC_COLL_SEULEMENT=<regex>` limite aux modules dont le nom la suit.

Pourquoi : les copies de modules n'ont pas de collision (280 000 corps seraient trop lourds) sauf `AVEC_COLLISION` de `importer.py` (poteaux, colonnes, arbres,
bancs, grilles...). Le promeneur traversait donc les tables, les voitures garées, les palmiers... Ici, une liste (`FAMILLES`) dit quels modules arrêtent le
promeneur et la caméra et par quelle forme : boîte aux dimensions du maillage, capsule de tronc, ou maillage complexe pour les poteaux fins. Les maillages
de modules sont partagés par toutes leurs copies : la forme est écrite sur l'asset `SM_<module>` (corps simple, `CTF_USE_SIMPLE_AS_COMPLEX`), puis la collision est
activée sur les composants des acteurs `M_<module>__<i>_<j>` (profil `BlockAll`, « Can Character Step Up On » = non : on ne monte pas sur un bac à fleurs).
`importer.py` appelle `solide(nom)`, `applique_maillage(mesh, nom)` et `regle_composant(composant)` quand il importe un module ou pose ses copies : un module
réimporté ou une case reposée garde donc sa collision.

Ce qui n'a PAS de collision, exprès : pigeons, feuilles, papiers, déchets plats, flaques, fils, plaques, salissures, enseignes et drapeaux en hauteur,
climatiseurs et pots d'appui de fenêtre, herbe et petites plantes, toits, fenêtres et portes (les façades sont dans les maillages d'îlots, déjà solides).

Foule (Blueprints écrits par `foule.py`, non modifié) : le profil « Pawn » de la capsule des passants et des figurants ignore les autres Pawns, donc le promeneur
(un Pawn) les traversait. On règle sur le Blueprint la réponse au canal Pawn en « bloque » (la caméra les ignore toujours) ; les figurants assis (capsule
désactivée par `foule.py`) reçoivent une capsule basse ; la boîte des voitures passe au type d'objet Pawn (le mouvement du personnage limite alors la vitesse
d'éjection à 1 m/s au lieu de 5 m/s : une voiture ne le projette pas à travers un mur) ; celle des calèches est étendue à la mule. Les agents se déplacent sans
balayage (placement direct le long d'une spline) : ils ne se bloquent ni entre eux ni contre le décor ; seul le promeneur (mouvement du personnage) est arrêté.
"""
import json
import math
import os
import re
import time
from pathlib import Path

try:
    import unreal
except ImportError:                                   # lu par un outil hors Unreal (empreinte de l'étape) : la table ci-dessous reste utilisable
    unreal = None

T0 = time.time()
ENV = os.environ
RACINE = Path(__file__).resolve().parent.parent.parent
EXPORT = Path(ENV.get("VC_EXPORT") or RACINE / "out" / "vieux_carre" / "unreal")
JEU = "/Game/Ville"
FOULE = "/Game/Foule"
SOUS = [e for e in (ENV.get("VC_COLLISIONS") or "assets,acteurs,foule").split(",") if e]
SEULEMENT = ENV.get("VC_COLL_SEULEMENT") or ""

# ------------------------------------------------------------------ ce qui est solide
# (famille, motif sur le nom Blender du module, forme)
#   "boite"      boîte à la taille du maillage (de 0 au dessus du sol si le maillage commence à moins de 30 cm)
#   ("capsule", cx, cy, rayon, hauteur)   capsule verticale posée au sol, en mètres, repère Blender (comme la boîte du manifeste), cx et cy relatifs à l'origine du module
#   "complexe"   le maillage lui-même (poteaux fins : 12 à 1000 triangles)
FAMILLES = [
    ("terrasses",  r"^(chaise|gueridon|table_nappe|cartes|menu|chalkboard|chevalet\d|etal_(fleurs|fruits)|portant|menu_ardoise\d|journaux\d|livraison\d|chevalet_mouille|seau_essoreur|peintre[012])$", "boite"),
    ("bacs",       r"^(bac_\w+|planter_box|seaux_fleurs|tonneau|pot_a|pot_b|urn|cageot|carton|diable|pot_porte\d)$", "boite"),
    ("proprete",   r"^(trash_can|trash_bag|corbeille|utility_box|borne_fonte)$", "boite"),
    ("velos",      r"^(bike\d?|bike_rack)$", "boite"),
    ("vehicules",  r"^(car(_[a-z]+)*|caleche_\w+|mule)$", "boite"),
    ("metiers",    r"^pro_\w+$", "boite"),
    ("haies",      r"^(hedge[12]?|rosebush|flowerbed)$", "boite"),
    ("parasols",   r"^parasol$", ("capsule", 0.0, 0.0, 0.12, 2.2)),
    ("palmiers",   r"^palm[01]$", ("capsule", 0.0, 0.0, 0.24, 2.2)),
    ("bananiers",  r"^banana0$", ("capsule", 0.25, -0.13, 0.5, 2.0)),
    ("bananiers",  r"^banana1$", ("capsule", 0.17, 0.34, 0.5, 2.0)),
    ("bananiers",  r"^banana2$", ("capsule", 0.05, -0.22, 0.42, 2.0)),
    ("palmiers",   r"^palmclump0$", ("capsule", 0.28, -0.03, 1.2, 2.5)),
    ("palmiers",   r"^palmclump1$", ("capsule", -0.77, 0.62, 1.2, 2.5)),
    ("poteaux",    r"^(stop_post|stop_sign|poteau_bois|poteau_tr\d|gate_leaf)$", "complexe"),
]
FAMILLES = [(f, re.compile(m), forme) for f, m, forme in FAMILLES]


def famille(nom):
    """(famille, forme) du module Blender `nom`, ou None s'il ne bloque pas par cette étape."""
    for f, m, forme in FAMILLES:
        if m.match(nom):
            return f, forme
    return None


def solide(nom):
    """Vrai si `nom` reçoit sa collision de cette étape (l'importeur pose alors le profil `BlockAll` sur ses copies)."""
    return famille(nom) is not None


def log(*a):
    if unreal:
        print(f"[collisions {time.time() - T0:7.1f}s]", *a, flush=True)
        unreal.log("[collisions] " + " ".join(str(x) for x in a))


# ------------------------------------------------------------------ maillages de modules (asset SM_<module>)

def applique_maillage(mesh, nom):
    """Écrit la forme simple de la famille de `nom` dans le corps (`body_setup`) du maillage ; rend True si le maillage a été modifié (à enregistrer)."""
    fam = famille(nom)
    if fam is None:
        return False
    forme = fam[1]
    bs = mesh.get_editor_property("body_setup")
    if bs is None:
        return False
    if forme == "complexe":                            # comme AVEC_COLLISION : le repli Nanite (100 % des triangles) sert de collision
        ns = mesh.get_editor_property("nanite_settings")
        try:
            ns.set_editor_property("fallback_target", unreal.NaniteFallbackTarget.PERCENT_TRIANGLES)
            ns.set_editor_property("fallback_percent_triangles", 1.0)
            mesh.set_editor_property("nanite_settings", ns)
        except Exception as e:
            log("repli Nanite non réglé :", nom, str(e)[:60])
        bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        return True
    bb = mesh.get_bounds()
    o, e = bb.origin, bb.box_extent                    # cm, repère du maillage
    agg = bs.get_editor_property("agg_geom")           # (copie de la structure : on la réécrit entière plus bas)
    agg.set_editor_property("box_elems", [])
    agg.set_editor_property("sphyl_elems", [])
    if forme == "boite":
        zmin, zmax = o.z - e.z, o.z + e.z
        if zmin < 30.0:
            zmin = min(zmin, 0.0)
        k = unreal.KBoxElem()
        k.set_editor_property("center", unreal.Vector(o.x, o.y, (zmin + zmax) / 2))
        k.set_editor_property("x", 2 * e.x)
        k.set_editor_property("y", 2 * e.y)
        k.set_editor_property("z", zmax - zmin)
        agg.set_editor_property("box_elems", [k])
    else:
        _t, cx, cy, r, h = forme
        r, h = 100.0 * r, 100.0 * h
        k = unreal.KSphylElem()
        k.set_editor_property("center", unreal.Vector(100.0 * cx, -100.0 * cy, h / 2))       # Y inversé entre Blender et Unreal
        k.set_editor_property("radius", r)
        k.set_editor_property("length", max(h - 2 * r, 0.0))
        agg.set_editor_property("sphyl_elems", [k])
    bs.set_editor_property("agg_geom", agg)
    bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    try:
        bs.invalidate_physics_data()
    except Exception:
        pass
    return True


def regle_composant(c):
    """Collision d'un composant d'instances d'un module solide : bloque le personnage, la caméra et le reste ; on ne monte pas dessus."""
    c.set_collision_profile_name("BlockAll")
    try:
        c.set_editor_property("can_character_step_up_on", unreal.CanBeCharacterBase.ECB_NO)
    except Exception as e:
        log("can_character_step_up_on non réglé :", str(e)[:60])


def etape_assets(man):
    import importlib
    n = 0
    for nom, info in man["modules"].items():
        if not solide(nom) or (SEULEMENT and not re.search(SEULEMENT, nom)):
            continue
        mesh = unreal.load_asset(f"{JEU}/Modules/SM_{info['safe']}")
        if mesh is None:
            log("maillage absent :", nom)
            continue
        if applique_maillage(mesh, nom):
            unreal.EditorAssetLibrary.save_loaded_asset(mesh)
            n += 1
    log("maillages de modules avec forme de collision :", n)


# ------------------------------------------------------------------ acteurs du niveau

def charge_niveau():
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not les.load_level(f"{JEU}/L_VieuxCarre"):
        raise RuntimeError("niveau introuvable")
    return les


def charge_acteurs(test):
    """Charge les acteurs du monde partitionné dont (étiquette, dossier) passent `test` ; rend la liste des acteurs chargés qui passent le test."""
    lb = unreal.WorldPartitionBlueprintLibrary
    guids = [d.guid for d in lb.get_actor_descs() if test(str(d.label), str(d.folder_path))]
    if guids:
        lb.load_actors(guids)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    return [a for a in eas.get_all_level_actors() if test(a.get_actor_label(), str(a.get_folder_path()))]


def marque(obj):
    try:
        obj.modify(True)                               # sans cela l'acteur externe n'est pas enregistré
    except Exception:
        pass


def etape_acteurs(man):
    les = charge_niveau()
    par_safe = {info["safe"]: nom for nom, info in man["modules"].items() if solide(nom) and not (SEULEMENT and not re.search(SEULEMENT, nom))}
    motif = re.compile(r"^M_(.+)__(-?\d+)_(-?\d+)$")

    def test(lab, _dos):
        m = motif.match(lab)
        return bool(m) and m.group(1) in par_safe

    acs = charge_acteurs(test)
    n = nc = 0
    vides = []
    for a in acs:
        c = a.get_component_by_class(unreal.InstancedStaticMeshComponent)
        if c is None:
            continue
        avant = c.get_instance_count()
        if avant == 0:                                 # (ne jamais enregistrer un composant vide : ce serait perdre ses copies)
            vides.append(a.get_actor_label())
            continue
        if c.get_collision_profile_name() == "BlockAll":
            continue                                   # déjà réglé à la pose (importer.pose_module) : ne pas y retoucher
        regle_composant(c)
        # (20/12 : régler après coup le composant d'un acteur BP_Modules peut relancer sa construction et vider ses copies ;
        #  on relit le composant et on n'enregistre rien si des copies ont disparu)
        c2 = a.get_component_by_class(unreal.InstancedStaticMeshComponent)
        apres = c2.get_instance_count() if c2 else 0
        if apres != avant:
            raise RuntimeError(f"collisions : {a.get_actor_label()} est passé de {avant} à {apres} copies ; rien n'est enregistré")
        marque(c2)
        marque(a)
        n += 1
        nc += apres
    les.save_current_level()
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    log(f"acteurs de modules rendus solides : {n} ({nc} copies) sur {len(acs)} acteurs trouvés ; sans copie (laissés tels quels) : {len(vides)}", vides[:5])


# ------------------------------------------------------------------ foule

def sous():
    return unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)


def composants_bp(bp):
    """{nom: modèle de composant} d'un Blueprint."""
    lib = unreal.SubobjectDataBlueprintFunctionLibrary
    res = {}
    for h in sous().k2_gather_subobject_data_for_blueprint(bp):
        o = lib.get_object_for_blueprint(lib.get_data(h), bp)
        if o is not None:
            res[o.get_name().replace("_GEN_VARIABLE", "")] = o
    return res


def regle_bp(nom, reglage):
    bp = unreal.load_asset(f"{FOULE}/{nom}")
    if bp is None:
        log("Blueprint absent :", nom)
        return False
    comps = composants_bp(bp)
    reglage(comps)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    unreal.EditorAssetLibrary.save_loaded_asset(bp)
    log("Blueprint réglé :", nom)
    return True


PAWN = None


def pawn_bloque(comps):
    """La capsule des marcheurs et des figurants arrête le promeneur : réponse au canal Pawn = bloque (la caméra et la visibilité les ignorent toujours)."""
    c = comps["Capsule"]
    c.set_collision_response_to_channel(unreal.CollisionChannel.ECC_PAWN, unreal.CollisionResponseType.ECR_BLOCK)
    c.set_collision_response_to_channel(unreal.CollisionChannel.ECC_CAMERA, unreal.CollisionResponseType.ECR_IGNORE)
    c.set_collision_response_to_channel(unreal.CollisionChannel.ECC_VISIBILITY, unreal.CollisionResponseType.ECR_IGNORE)


def voiture_pawn(comps):
    """Boîte des voitures : type d'objet Pawn (éjection limitée du promeneur), bloque le Pawn, ignore la caméra."""
    c = comps["Volume"]
    c.set_collision_object_type(unreal.CollisionChannel.ECC_PAWN)
    c.set_collision_response_to_channel(unreal.CollisionChannel.ECC_PAWN, unreal.CollisionResponseType.ECR_BLOCK)
    c.set_collision_response_to_channel(unreal.CollisionChannel.ECC_CAMERA, unreal.CollisionResponseType.ECR_IGNORE)
    c.set_collision_response_to_channel(unreal.CollisionChannel.ECC_VISIBILITY, unreal.CollisionResponseType.ECR_IGNORE)


def etape_foule():
    regle_bp("BP_Passant", pawn_bloque)
    regle_bp("BP_Figurant", pawn_bloque)
    regle_bp("BP_Voiture", voiture_pawn)
    les = charge_niveau()
    # figurants assis : la capsule debout est désactivée par foule.py (elle traverserait la chaise) ; on met une capsule de personne assise
    # (rayon 28, hauteur 120 : de l'assise à la tête), et on étend la boîte des calèches jusqu'à la mule
    acs = charge_acteurs(lambda lab, dos: bool(re.match(r"^(Fige_\d+|Caleche_\d+)$", lab)))
    na = nca = 0
    for a in acs:
        lab = a.get_actor_label()
        if lab.startswith("Fige_"):
            cap = next(iter(a.get_components_by_class(unreal.CapsuleComponent)), None)
            if cap is None or cap.get_collision_enabled() != unreal.CollisionEnabled.NO_COLLISION:
                continue
            cap.set_editor_property("capsule_half_height", 60.0)
            cap.set_editor_property("capsule_radius", 28.0)
            cap.set_relative_location(unreal.Vector(0, 0, 60.0), False, False)
            cap.set_collision_enabled(unreal.CollisionEnabled.QUERY_ONLY)
            marque(cap)
            marque(a)
            na += 1
        else:
            vol = next((c for c in a.get_components_by_class(unreal.BoxComponent) if c.get_name() == "Volume"), None)
            mule = next((c for c in a.get_components_by_class(unreal.InstancedStaticMeshComponent) if c.get_name() == "Mule"), None)
            if vol is None or mule is None:
                continue
            # l'avant de l'acteur est son +X : la caisse et ses limons occupent de -225 à +512 cm (boîte du module), la mule (355 cm devant) va jusqu'à +526 cm
            vol.set_editor_property("box_extent", unreal.Vector(376.0, 100.0, 125.0))
            vol.set_relative_location(unreal.Vector(150.0, 0.0, 125.0), False, False)
            marque(vol)
            sonde = next((c for c in a.get_components_by_class(unreal.BoxComponent) if c.get_name() == "Sonde"), None)
            if sonde is not None:                          # sonde des autres voitures (foule.py, V9) : devant la mule, de 536 à 976 cm
                sonde.set_relative_location(unreal.Vector(756.0, 0.0, 80.0), False, False)
                marque(sonde)
            marque(a)
            nca += 1
    les.save_current_level()
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    log(f"figurants assis avec capsule : {na} ; calèches avec boîte étendue : {nca}")


# ------------------------------------------------------------------ main

def main():
    log("étapes :", SOUS)
    man = json.loads((EXPORT / "manifest.json").read_text(encoding="utf-8"))
    erreurs = []
    for nom, f in (("assets", lambda: etape_assets(man)), ("acteurs", lambda: etape_acteurs(man)), ("foule", etape_foule)):
        if nom in SOUS:
            try:
                f()
            except Exception:                              # une sous-étape qui échoue n'empêche pas les autres
                import traceback
                erreurs.append(nom)
                log("ERREUR dans la sous-étape", nom, ":", traceback.format_exc().replace("\n", " | "))
    if erreurs:
        raise RuntimeError("collisions : sous-étapes en erreur : " + ", ".join(erreurs))
    log("terminé")


if __name__ == "__main__" and unreal is not None:
    main()
