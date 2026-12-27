"""Regard de Camille et des passants (chantier M3 de docs/TODO.md ; voir docs/UNREAL.md, « Regard de Camille et des passants »).

Le choix de la cible, les limites d'angle, le lissage et les traces de visibilité sont en C++ dans le greffon `VCFoule` (`VCRegard.cpp`,
sous-système `UVCFouleSousSysteme`, qui a déjà la grille des passants). Ce script ne fait que les données et le plan d'animation :

Sous-étapes (`VC_REGARD=a,b`, défaut `cibles,abp`) :
  cibles    `unreal/VieuxCarre/Data/regard_cibles.json` d'après `out/vieux_carre/vie.json` (activités `regarder` : vitrines, menus, étals, toiles,
            chevalets) : point visé (la vitre, à 1,35 m du sol, 0,9 m devant le point où s'arrête un passant) et normale vers la rue, en cm,
            repère d'Unreal. Python seul : `python unreal/scripts/regard.py cibles` marche aussi hors d'Unreal.
  explorer  ne modifie rien : graphe d'animation de `ABP_Camille` et schéma des noeuds `ModifyBone`, `LocalToComponentSpace`.
  abp       `ABP_Camille` : variables `RegardBuste`, `RegardCou`, `RegardTete` (rotateurs, repère du composant, écrits par le greffon à chaque
            image) et graphe : copie de pose du mannequin (`RetargetPoseFromMesh`, inchangé, celui de heros.py) -> espace du composant ->
            `ModifyBone` additifs sur spine_04, spine_05 (buste, la moitié chacun), neck_01, head -> espace local -> sortie. Variables à zéro :
            pose inchangée. L'évènement de mise à jour (heros.py, posture.py tick) n'est pas touché ; `ABP_Moteur` non plus.
  retirer   remet le graphe de heros.py (copie de pose seule) ; les variables restent (sans effet).
Après `heros.py abp` (qui réécrit le graphe), rejouer `regard.py abp`.

Sans interface (verrou `verrou_ue`, `-DisablePlugins=VCReglages` tant que ce greffon n'est pas compilé ; quelques secondes) :
    UnrealEditor-Cmd.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject -run=pythonscript
        -script=E:/Cities/CityGame/unreal/scripts/regard.py -nullrhi -unattended -nosplash -stdout -DisablePlugins=VCReglages
Contrôle en jeu : `jeu_regard.py`.
"""
import json
import math
import os
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
RACINE = ICI.parent.parent
VIE = RACINE / "out" / "vieux_carre" / "vie.json"
DATA = RACINE / "unreal" / "VieuxCarre" / "Data" / "regard_cibles.json"
GENRES = {"vitrine": 0, "menu": 1, "etal": 2, "toile": 3, "chevalet": 3}
ETAPES = [e for e in (os.environ.get("VC_REGARD") or "cibles,abp").split(",") if e]
VERSION = "1"
OS_BUSTE = ("spine_04", "spine_05")


def log(*a):
    t = "[regard] " + " ".join(str(x) for x in a)
    try:
        import unreal
        unreal.log_warning(t)
    except ImportError:
        print(t)


# ------------------------------------------------------------------ cibles fixes
def cibles():
    vie = json.loads(VIE.read_text(encoding="utf-8"))
    res = []
    for a in vie["activites"]:
        if a.get("type") != "regarder" or a.get("objet") not in GENRES:
            continue
        c = math.radians(a["cap"])
        dx, dy = math.cos(c), math.sin(c)                   # le passant regarde dans la direction du cap (repère de city.json)
        x, y, z = a["x"] + 0.9 * dx, a["y"] + 0.9 * dy, a.get("z", 0.16) + 1.35
        if a["objet"] == "etal":
            z -= 0.35                                       # marchandise à hauteur de table
        # Unreal : X = 100 x, Y = -100 y ; normale vers la rue = -direction du cap
        res.append([round(100 * x, 1), round(-100 * y, 1), round(100 * z, 1), round(-dx, 3), round(dy, 3), GENRES[a["objet"]]])
    DATA.parent.mkdir(parents=True, exist_ok=True)
    texte = json.dumps({"source": "out/vieux_carre/vie.json (activites regarder) ; unreal/scripts/regard.py cibles", "unites": "cm, repère d'Unreal ; [x, y, z, nx, ny, genre]",
                        "genres": {"0": "vitrine", "1": "menu", "2": "etal", "3": "toile ou chevalet"}, "cibles": res}, ensure_ascii=False, separators=(",", ":"))
    with open(DATA, "w", encoding="utf-8", newline="") as f:
        f.write(texte + "\n")
    log(len(res), "cibles fixes écrites dans", DATA)


# ------------------------------------------------------------------ plan d'animation (Unreal)
def _heros():
    sys.path.insert(0, str(ICI))
    import heros
    return heros


def dsl_graphe(h, pieds=None, m6=None):
    """Graphe de heros.py (copie de pose) suivi des rotations du regard. Si la pose des pieds M5 est posée (`pieds.py`, étiquette `VC_pieds` ;
    pieds=None : lue sur l'asset), ses noeuds vont entre la copie de pose (en espace composant) et le buste : le regard part de la pose aux pieds calés.
    Si les interactions M6 sont posées (`interactions.py abp`, étiquette `VC_m6` ; m6=None : lue sur l'asset) : la copie de pose est mélangée à
    celle du mannequin des interactions avant l'espace composant, et l'accoudoir passe après les pieds, avant le regard."""
    def etiquette(nom):
        try:
            import unreal
            return bool(h.EAL.get_metadata_tag(unreal.load_asset(h.ABP), nom))
        except Exception:
            return False
    if pieds is None:
        pieds = etiquette("VC_pieds")
    if m6 is None:
        m6 = etiquette("VC_m6")
    avant, depart = "", "M3Comp"
    if pieds:
        sys.path.insert(0, str(ICI))
        os.environ["VC_PIEDS_IMPORT"] = "1"            # pieds.py ne joue rien quand on l'importe
        import pieds as m5
        avant, depart = m5.chaine("M3Comp")
    pre, local, acc = "", "Retarget", ""
    if m6:
        sys.path.insert(0, str(ICI))
        os.environ["VC_INTER_IMPORT"] = "1"            # interactions.py ne joue rien quand on l'importe
        import interactions as m6m
        pre, local = m6m.melange("Retarget", f"{h.RETARGETER}.RTG_Manny_{h.NOM}")
        acc, depart = m6m.accoude(depart)
    base = h.dsl_abp()
    fin = "  (bind Root_0 (`Root` :`Result` Retarget)))"
    if fin not in base:
        raise RuntimeError("graphe de heros.dsl_abp() inattendu : " + base)

    # dernier nœud, sur la pose complète : les bras des gestes (greffon VCInteractions, VCBras.h) ; sans consigne du jeu il ne change rien
    bras, dernier = "", "M3Tete"
    if a_noeud_bras():
        bras, dernier = "  (bind VCBrasFin (`VCBras` :`ComponentPose` M3Tete))\n", "VCBrasFin"

    def mb(nom, src, os_, var):
        return (f"  (bind {nom} (`ModifyBone` :`ComponentPose` {src} :`BoneToModify` (struct :`BoneName` {os_}) :`RotationMode` BMM_Additive "
                f":`RotationSpace` BCS_ComponentSpace :`TranslationMode` BMM_Ignore :`ScaleMode` BMM_Ignore :`Rotation` (`self.{var}`)))\n")
    chaine = (pre
              + f"  (bind M3Comp (`LocalToComponentSpace` :`LocalPose` {local}))\n"
              + avant
              + acc
              + mb("M3Buste1", depart, OS_BUSTE[0], "RegardBuste")
              + mb("M3Buste2", "M3Buste1", OS_BUSTE[1], "RegardBuste")
              + mb("M3Cou", "M3Buste2", "neck_01", "RegardCou")
              + mb("M3Tete", "M3Cou", "head", "RegardTete")
              + bras
              + f"  (bind M3Local (`ComponentToLocalSpace` :`ComponentPose` {dernier}))\n"
              + "  (bind Root_0 (`Root` :`Result` M3Local)))")
    return base.replace(fin, chaine)


def a_noeud_bras():
    """Vrai si le nœud « VCBras » existe (module éditeur VCInteractionsEd compilé) ; VC_BRAS=non le retire du graphe."""
    if (os.environ.get("VC_BRAS") or "") == "non":
        return False
    import unreal
    return unreal.load_class(None, "/Script/VCInteractionsEd.AnimGraphNode_VCBras") is not None


def type_rotateur(L, unreal):
    essais = []
    for f, arg in (("get_struct_type", unreal.Rotator.static_struct()), ("get_basic_type_by_name", "rotator"), ("get_basic_type_by_name", "Rotator"),
                   ("get_basic_type_by_name", "struct:Rotator")):
        fn = getattr(L, f, None)
        if fn is None:
            essais.append(f + " absent")
            continue
        try:
            t = fn(arg)
            if t is not None:
                return t
        except Exception as e:
            essais.append(f"{f}({arg}) : {str(e)[:80]}")
    log("type rotateur introuvable :", essais)
    return None


def lire(h, abp_ref):
    ok, v = h.dsl(h.ABT, "Read", AssetPath=abp_ref, Scope="AnimGraph", bIncludePositions=False)
    return str(v) if ok else "ÉCHEC " + str(v)


def explorer():
    import unreal
    h = _heros()
    ref = f"{h.ABP}.ABP_{h.NOM}"
    log("AnimGraph :", lire(h, ref)[:3000].replace("\n", " "))
    log("variables :", [str(n) for n in h.L.list_member_variable_names(unreal.load_asset(h.ABP))])
    for nd in ("ModifyBone", "LocalToComponentSpace", "ComponentToLocalSpace"):
        ok, v = h.dsl(h.ABT, "Schema", AssetPath=ref, NodeType=nd)
        log("Schema", nd, ":", (str(v) if ok else "ÉCHEC " + str(v))[:2500].replace("\n", " "))
    log("dsl prévu :", dsl_graphe(h).replace("\n", " "))


def abp():
    import unreal
    h = _heros()
    L, EAL = h.L, h.EAL
    a = unreal.load_asset(h.ABP)
    deja = {str(n) for n in L.list_member_variable_names(a)}
    t = type_rotateur(L, unreal)
    for v in ("RegardBuste", "RegardCou", "RegardTete"):
        if v not in deja:
            if t is None or not L.add_member_variable(a, v, t):
                log("ÉCHEC : variable non créée :", v)
                return False
    L.compile_blueprint(a)
    ref = f"{h.ABP}.ABP_{h.NOM}"
    ok = h.ecrit(h.ABT, ref, dsl_graphe(h), "ABP_Camille.AnimGraph (regard M3)", scope="AnimGraph")
    a = unreal.load_asset(h.ABP)
    L.compile_blueprint(a)
    EAL.set_metadata_tag(a, "VC_regard", VERSION if ok else "")
    EAL.save_asset(h.ABP)
    log("relu :", lire(h, ref)[:3000].replace("\n", " "))
    return ok


def retirer():
    import unreal
    h = _heros()
    ref = f"{h.ABP}.ABP_{h.NOM}"
    ok = h.ecrit(h.ABT, ref, h.dsl_abp(), "ABP_Camille.AnimGraph (sans regard)", scope="AnimGraph")
    a = unreal.load_asset(h.ABP)
    h.L.compile_blueprint(a)
    h.EAL.set_metadata_tag(a, "VC_regard", "")
    h.EAL.save_asset(h.ABP)
    log("graphe de heros.py remis :", ok)


def main():
    if "cibles" in ETAPES:
        cibles()
    try:
        import unreal  # noqa: F401
    except ImportError:
        if any(e != "cibles" for e in ETAPES):
            log("hors d'Unreal : seule l'étape cibles est jouée")
        return
    if "explorer" in ETAPES:
        explorer()
    if "retirer" in ETAPES:
        retirer()
    if "abp" in ETAPES:
        abp()
    log("terminé")


if __name__ == "__main__" or "unreal" in sys.modules:
    main()
