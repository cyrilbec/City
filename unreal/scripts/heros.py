"""Héroïne jouable : Camille Arceneaux, un MetaHuman ORIGINAL qui remplace le mannequin du promeneur (chantier 6 de docs/TODO.md).

ÉCRIT SANS UNREAL (phase 1), JAMAIS LANCÉ : à tester en phase 2, étape par étape, avec les captures de `jeu_heros.py`. Voir docs/UNREAL.md « Héros MetaHuman ».
Ne passe PAS par la commande incrémentale : l'étape demande l'éditeur AVEC interface (connexion Epic, services en ligne) ; à lancer à la main, deux verrous pris :

    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900 -nosplash
        "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/heros.py"

Sous-étapes (variable VC_HEROS, séparées par des virgules ; défaut : toutes, dans cet ordre) :
    lister      journal seul : contenu facultatif installé (Core Data), vêtements, coiffures, plugins ; ne modifie rien (à lancer en premier)
    creer       crée /Game/Camille/MHC_Camille : corps, visage (tirage à graine fixe), peau, yeux
    habiller    coiffure, sourcils, cils, duvet, vêtements (couleurs) du Core Data
    silhouette  (20/12) taille plus fine : tour de taille actuel x VC_HEROS_TAILLE_FINE (0,93), poitrine, hanches, hauteur et épaules gardées ; visage inchangé
    brune       (20/12) cheveux, sourcils et cils bruns (VC_HEROS_MELANINE, VC_HEROS_ROUGEUR) dans le personnage source ; coiffure inchangée ; visible après `assembler`
    cheveux     (23/12) la même teinte écrite dans les matériaux déjà assemblés : ni assemblage, ni connexion, ni fenêtre
                (UnrealEditor-Cmd ... -run=pythonscript -script=unreal/scripts/heros.py -nullrhi, VC_HEROS=cheveux VC_HEROS_MAIN=1). À relancer après tout `assembler`.
    rig         demande les services en ligne (rig du visage, textures 2k) : CONNEXION EPIC par l'utilisateur ; attend la fin
    assembler   construit le MetaHuman (Blueprint BP_Camille dans /Game/MetaHumans) ; attend la fin
    retarget    IK Rig du mannequin et du MetaHuman, retargeter /Game/Camille/RTG_Manny_Camille
    abp         /Game/Camille/ABP_Camille : copie la pose du mannequin invisible (noeud RetargetPoseFromMesh), animation du corps de BP_Camille
    bp          BP_Promeneur : composant « Camille » (acteur enfant), mannequin masqué mais animé
Autres variables : VC_HEROS_QUITTER (1 : quitte l'éditeur à la fin, défaut 1), VC_HEROS_BLOQUANT (0 : demandes non bloquantes, défaut ; 1 : bloquantes),
VC_HEROS_ATTENTE (minutes max d'attente des services et de l'assemblage, 40), VC_HEROS_GRAINE (visage), VC_HEROS_VISAGE (variation aléatoire ajoutée au mélange de préréglages, 0), VC_HEROS_PRESETS (préréglages mélangés, Celeste:0.5,Vivian:0.5),
VC_HEROS_RIG (JOINTS_AND_BLEND_SHAPES par défaut ; JOINTS_ONLY), VC_HEROS_PIPELINE (OPTIMIZED par défaut ; CINEMATIC), VC_HEROS_QUALITE (HIGH), VC_HEROS_LACET (décalage
de cap de l'acteur enfant, degrés, 0), VC_HEROS_CHEVEUX / VC_HEROS_VETEMENT (expressions régulières de choix dans le Core Data), VC_HEROS_RETIRER=1 (rend le mannequin).
Le mannequin reste le repli : sans BP_Camille, rien n'est modifié dans BP_Promeneur.
"""
import json
import os
import random
import re
import time
from pathlib import Path

import unreal

ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
RACINE = PROJET.parent.parent
EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
AR = unreal.AssetRegistryHelpers.get_asset_registry()
L = unreal.BlueprintEditorLibrary
BPT = "BlueprintToolsets.BlueprintDslToolset"
ABT = "AnimBlueprintToolset.AnimBlueprintDslToolset"

DOSSIER = "/Game/Camille"                          # nos assets (personnage source, IK Rigs, retargeter, ABP_Camille)
CIBLE_BUILD = "/Game/MetaHumans"                   # dossier de sortie de l'assemblage (fabriqué par le plugin)
NOM = ENV.get("VC_HEROS_NOM") or "Camille"         # « Remy » : retarget et abp du héros masculin (BP_MHC_Remy, fait par remy.py)
PERSO = f"{DOSSIER}/MHC_{NOM}"
RETARGETER = f"{DOSSIER}/RTG_Manny_{NOM}"
ABP = f"{DOSSIER}/ABP_{NOM}"
MANNY = "/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple"
UEFN = "/Game/Characters/UEFN_Mannequin/Meshes/SKM_UEFN_Mannequin"          # avec le motion matching (`mouvement.py brancher`), le maillage `Mesh` du promeneur est ce mannequin
BP_PROMENEUR = "/Game/Ville/BP_Promeneur"
VERSION = "1"
OPTIONNEL = "/MetaHumanCharacter/Optional"

ETAPES = [e for e in (ENV.get("VC_HEROS") or "creer,habiller,rig,assembler,retarget,abp,bp").split(",") if e]
GRAINE = ENV.get("VC_HEROS_GRAINE") or "camille-arceneaux"
AMPLITUDE = float(ENV.get("VC_HEROS_VISAGE") or 0.0)
BLOQUANT = ENV.get("VC_HEROS_BLOQUANT") == "1"
ATTENTE_S = 60.0 * float(ENV.get("VC_HEROS_ATTENTE") or 40)
RIG = (ENV.get("VC_HEROS_RIG") or "JOINTS_AND_BLEND_SHAPES").upper()
PIPELINE = (ENV.get("VC_HEROS_PIPELINE") or "OPTIMIZED").upper()
QUALITE = (ENV.get("VC_HEROS_QUALITE") or "HIGH").upper()
LACET = float(ENV.get("VC_HEROS_LACET") or 0)


def log(*a):
    unreal.log_warning("[heros] " + " ".join(str(x) for x in a))


def sous_systeme():
    s = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
    if s is None:
        raise RuntimeError("MetaHumanCharacterEditorSubsystem absent : plugin MetaHumanCharacter non activé dans le .uproject (voir docs/UNREAL.md « Héros MetaHuman »)")
    return s


# ------------------------------------------------------------------ outils DSL (même principe que deplacement.py)
def dsl(toolset, outil, **args):
    r = unreal.ToolsetRegistry.execute_tool(toolset, outil, json.dumps(args), None)
    for _ in range(6000):
        if r.is_complete:
            break
        time.sleep(0.01)
    err = str(r.error or "")
    if err:
        return False, err
    try:
        return True, json.loads(r.value).get("returnValue")
    except Exception:
        return True, str(r.value)


def ecrit(toolset, asset, texte, nom, scope=""):
    ok, v = dsl(toolset, "Write", AssetPath=asset, Dsl=texte, Scope=scope)
    log(("écrit " if ok else "ÉCHEC ") + nom, str(v)[:1500].replace("\n", " "))
    return ok


def lin(r, g, b):
    """Couleur sRGB 0-255 -> LinearColor."""
    def c(x):
        x /= 255.0
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
    return unreal.LinearColor(c(r), c(g), c(b), 1.0)


# ------------------------------------------------------------------ inventaire
def contenu_facultatif():
    d = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.engine_plugins_dir())) / "MetaHuman" / "MetaHumanCharacter" / "Content" / "Optional"
    return d.exists() and (d / "TextureSynthesis").exists() and (d / "BodyTextures").exists()


def items(sous_dossier, recursif=True):
    """Objets d'armoire (MetaHumanWardrobeItem) du Core Data sous /MetaHumanCharacter/Optional/<sous_dossier>."""
    res = []
    for a in AR.get_assets_by_path(f"{OPTIONNEL}/{sous_dossier}", recursive=recursif):
        try:
            if str(a.asset_class_path.asset_name) == "MetaHumanWardrobeItem":
                res.append(a)
        except Exception:
            pass
    return res


def lister():
    log("plugins : sous-système", bool(unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)))
    log("contenu facultatif (Core Data) installé :", contenu_facultatif())
    for slot, sd in (("Hair", "Grooms/Bindings/Hair"), ("Eyebrows", "Grooms/Bindings/Eyebrows"), ("Eyelashes", "Grooms/Bindings/Eyelashes"),
                     ("Peachfuzz", "Grooms/Bindings/Peachfuzz"), ("Outfits", "Clothing")):
        log(slot, [str(a.asset_name) for a in items(sd)])
    for ch in ("/MetaHumanCharacter/Optional", f"{CIBLE_BUILD}", DOSSIER):
        try:
            log("dossier", ch, ":", len(AR.get_assets_by_path(ch, recursive=True)), "assets")
        except Exception:
            pass
    for nom in ("MetaHumanGeneratorSubsystemWrapper", "IKRetargetEvaluationToolset", "ChaosClothComponent", "GroomComponent", "WindDirectionalSource"):
        log("classe Python", nom, ":", hasattr(unreal, nom))
    for ts in (BPT, ABT):
        ok, v = dsl(ts, "Schema")
        log("outil", ts, ": Schema", ok)


def choisit(liste, motifs, defaut_exclure=r"bald|none|empty"):
    """Premier élément dont le nom correspond à un des motifs (dans l'ordre), sinon le premier non vide."""
    noms = [(str(a.asset_name), a) for a in liste]
    for m in motifs:
        if not m:
            continue
        for n, a in noms:
            if re.search(m, n, re.I):
                return a
    for n, a in noms:
        if not re.search(defaut_exclure, n, re.I):
            return a
    return None


# ------------------------------------------------------------------ création : corps, visage, peau, yeux
def cree_perso():
    if not EAL.does_directory_exist(DOSSIER):
        EAL.make_directory(DOSSIER)
    if EAL.does_asset_exist(PERSO):
        log("personnage déjà créé :", PERSO)
        return unreal.load_asset(PERSO)
    f = unreal.new_object(type=unreal.MetaHumanCharacterFactoryNew)
    c = AT.create_asset(f"MHC_{NOM}", DOSSIER, unreal.MetaHumanCharacter, f)
    if c is None:
        raise RuntimeError("création du personnage impossible (plugin MetaHumanCharacter, contenu facultatif ?)")
    return c


def corps(sub, c):
    """Femme d'environ 35 ans, 1,67 m, mince et sportive (valeurs 0..1 comme l'outil MetaHumanGenerator ; hauteur en cm)."""
    cons = list(sub.get_body_constraints(c, False))
    par_nom = {str(k.name): k for k in cons}
    log("contraintes du corps :", {n: (round(k.min_measurement, 1), round(k.max_measurement, 1)) for n, k in par_nom.items()})
    voulu = {"Masculine/Feminine": 0.85, "Fat": 0.38, "Muscularity": 0.42}
    for n, v in voulu.items():
        k = par_nom.get(n)
        if k is None:
            continue
        k.is_active = True
        k.target_measurement = k.min_measurement + (k.max_measurement - k.min_measurement) * v
    h = par_nom.get("Height")
    if h is not None:
        h.is_active = True
        h.target_measurement = max(h.min_measurement, min(h.max_measurement, 167.0))
    sub.set_body_constraints(c, cons)
    sub.commit_body_state(c)
    w = getattr(unreal, "MetaHumanGeneratorSubsystemWrapper", None)
    if w is not None:
        try:
            w.reset_neck_to_body(c)                      # plugin MetaHumanGenerator (facultatif) : recale le cou sur le corps
        except Exception as e:
            log("cou non recalé :", str(e)[:120])
    else:
        log("plugin MetaHumanGenerator absent : le cou n'est pas recalé après le changement de corps (vérifier le raccord tête-corps)")


def visage(sub, c):
    """Visage joli et classique, original : mélange (moyenne pondérée, donc dans le domaine du modèle) de visages préréglés féminins du Core Data
    (VC_HEROS_PRESETS, « Celeste:0.5,Vivian:0.5 » par défaut), le résultat ne ressemble à aucun des deux ni à une personne réelle.
    VC_HEROS_VISAGE > 0 ajoute en plus une légère variation aléatoire (graine fixe) ; 0 : mélange seul."""
    spec = ENV.get("VC_HEROS_PRESETS") or "Celeste:0.5,Vivian:0.5"
    poids = []
    for part in spec.split(","):
        if part.strip():
            n, _, w = part.partition(":")
            poids.append((n.strip(), float(w or 1.0)))
    total = sum(w for _, w in poids)
    melange = None
    prem = None
    for n, w in poids:
        pre = unreal.load_asset(f"{OPTIONNEL}/Presets/{n}")
        if pre is None:
            log("préréglage introuvable :", n)
            continue
        if not sub.try_add_object_to_edit(pre):
            log("préréglage non ouvrable :", n)
            continue
        try:
            co = list(sub.get_face_model_coefficients(pre))
            if prem is None:
                prem = pre
        finally:
            if pre is not prem:
                sub.remove_object_to_edit(pre)
        log("préréglage", n, ":", len(co), "coefficients, poids", w / total)
        if melange is None:
            melange = [0.0] * len(co)
        for k, v in enumerate(co):
            melange[k] += v * w / total
    if prem is not None:
        try:
            ss = prem.skin_settings                          # peau du premier préréglage (teint clair naturel) ; reprise avant de refermer
            etat_peau = ss
        except Exception as e:
            etat_peau = None
            log("peau du préréglage illisible :", str(e)[:100])
        sub.remove_object_to_edit(prem)
        PRESET_PEAU["s"] = etat_peau
    if not melange:
        log("aucun préréglage : visage laissé tel que le modèle le donne")
        return
    if AMPLITUDE > 0:
        rnd = random.Random(GRAINE)
        for i in range(10, 70):
            sigma = AMPLITUDE / (1.0 + 0.06 * (i - 10))
            melange[i] += max(-2.5 * sigma, min(2.5 * sigma, rnd.gauss(0.0, sigma)))
    sub.set_face_model_coefficients(c, melange)
    sub.commit_face_state(c)


PRESET_PEAU = {"s": None}


def peau_et_yeux(sub, c):
    """Peau claire à moyenne, quelques taches de rousseur légères, yeux noisette ; la synthèse locale des textures se fait à la validation (contenu facultatif)."""
    c.preview_material_type = unreal.MetaHumanCharacterSkinPreviewMaterial.EDITABLE
    s = c.skin_settings
    s.skin.u = 0.22
    s.skin.v = 0.60
    s.skin.roughness = 1.06
    s.skin.face_texture_index = 1
    s.skin.body_texture_index = 3
    ref = PRESET_PEAU["s"]
    if ref is not None:                                   # teint et textures sources du premier préréglage (peau claire naturelle), freckles réduits ensuite
        for champ in ("u", "v", "roughness", "face_texture_index", "body_texture_index"):
            try:
                setattr(s.skin, champ, getattr(ref.skin, champ))
            except Exception as e:
                log("champ de peau non repris :", champ, str(e)[:80])
        log("peau reprise du préréglage : u", s.skin.u, "v", s.skin.v, "visage", s.skin.face_texture_index, "corps", s.skin.body_texture_index)
    try:
        s.freckles.density = 0.25
        s.freckles.strength = 0.12
        s.freckles.mask = unreal.MetaHumanCharacterFrecklesMask.TYPE2
    except Exception as e:
        log("taches de rousseur non réglées :", str(e)[:120])
    try:
        s.desired_texture_sources_resolutions.set_all_resolutions_to(unreal.ERequestTextureResolution.RES2K)     # 2k (téléchargement modeste) ; nom de l'énumération à vérifier
    except Exception as e:
        log("résolution des textures laissée par défaut (2k) :", str(e)[:100])
    sub.commit_skin_settings(c, s)
    e = c.eyes_settings
    for oeil in (e.eye_left, e.eye_right):
        oeil.iris.primary_color_u = oeil.iris.secondary_color_u = 0.62
        oeil.iris.primary_color_v = oeil.iris.secondary_color_v = 0.42
    sub.commit_eyes_settings(c, e)
    try:                                                   # maquillage discret : lèvres naturelles, un peu de fard, regard sobre
        m = c.makeup_settings
        log("maquillage : champs", [k for k in dir(m) if not k.startswith("_") and not callable(getattr(m, k))])
        for sous, cles in (("foundation", {"apply_foundation": False}), ("blush", {"intensity": 0.1}),
                           ("lips", {"intensity": 0.35}), ("eyes", {"type": None})):
            o = getattr(m, sous, None)
            if o is None:
                continue
            log("maquillage", sous, [k for k in dir(o) if not k.startswith("_") and not callable(getattr(o, k))])
            for k, v in cles.items():
                if v is not None and hasattr(o, k):
                    setattr(o, k, v)
        sub.commit_makeup_settings(c, m)
    except Exception as e:
        log("maquillage non réglé :", str(e)[:150])


# ------------------------------------------------------------------ vêtements, coiffure
def ajoute_item(col, slot, a):
    cle = col.try_add_item_from_wardrobe_item(slot, a.get_asset())
    if cle is None:
        log("objet non ajouté :", slot, a.asset_name)
        return None
    col.default_instance.try_add_slot_selection(unreal.MetaHumanPipelineSlotSelection(slot_name=slot, selected_item=cle))
    log("choisi :", slot, a.asset_name)
    return cle


def habille(sub, c):
    """Coiffure attachée ou courte (restauratrice), sourcils, cils, duvet ; chemise de lin crème, pantalon de toile, chaussures de marche."""
    col = sub.get_preview_collection(c)
    choix = [("Hair", "Grooms/Bindings/Hair", [ENV.get("VC_HEROS_CHEVEUX"), r"LowPonytail", r"pony|bun|updo", r"bob"]),
             ("Eyebrows", "Grooms/Bindings/Eyebrows", [r"medium|natural"]),
             ("Eyelashes", "Grooms/Bindings/Eyelashes", [r"medium|natural"]),
             ("Peachfuzz", "Grooms/Bindings/Peachfuzz", [None]),
             ("Outfits", "Clothing", [ENV.get("VC_HEROS_VETEMENT"), r"DefaultGarment"])]
    cles = {}
    for slot, sd, motifs in choix:
        if slot == "Outfits" and (ENV.get("VC_HEROS_VETEMENT") or "").lower() == "aucun":
            log("aucun vêtement du Core Data (robe fabriquée : voir robe.py) : le corps reste entier")
            continue
        liste = items(sd)
        a = choisit(liste, motifs)
        log(slot, "disponibles :", [str(x.asset_name) for x in liste])
        if a is None:
            log("ATTENTION : rien pour", slot)
            continue
        cles[slot] = ajoute_item(col, slot, a)
    sub.on_edit_preview_collection(c)
    sub.assemble_for_preview(character=c)               # rend les paramètres d'instance disponibles
    couleurs = [(r"shirt|top|blouse", lin(222, 212, 188)), (r"trouser|pant|bottom|skirt|short", lin(122, 112, 92)), (r"shoe|boot|foot|sole", lin(86, 62, 44)),
                (r"belt|strap|accent|secondary", lin(70, 52, 38))]
    if cles.get("Outfits") is not None:
        chemin = unreal.MetaHumanPaletteItemPath(item_key=cles["Outfits"])
        for p in col.default_instance.get_instance_parameters(item_path=chemin):
            nom, typ = str(p.name), p.type
            log("paramètre de vêtement :", nom, typ)
            if typ == unreal.MetaHumanCharacterInstanceParameterType.COLOR:
                for motif, couleur in couleurs:
                    if re.search(motif, nom, re.I):
                        p.set_color(value=couleur)
                        break
    if cles.get("Hair") is not None:
        chemin = unreal.MetaHumanPaletteItemPath(item_key=cles["Hair"])
        for p in col.default_instance.get_instance_parameters(item_path=chemin):
            nom = str(p.name)
            log("paramètre de coiffure :", nom, p.type)
            if nom == "Melanin":
                p.set_float(value=MELANINE)                # brune
            elif nom == "Redness":
                p.set_float(value=ROUGEUR)
    sub.on_edit_preview_collection(c)


MELANINE = float(ENV.get("VC_HEROS_MELANINE") or 0.70)        # 0,9 et 0,06 le 20/12 : noir ; 0,62 et 0,26 : châtain-roux en plein soleil (voir `cheveux`)
ROUGEUR = float(ENV.get("VC_HEROS_ROUGEUR") or 0.20)
POILS = {"Hair": (MELANINE, ROUGEUR), "Eyebrows": (min(1.0, MELANINE + 0.15), ROUGEUR * 0.8), "Eyelashes": (min(1.0, MELANINE + 0.30), ROUGEUR * 0.6)}     # sourcils et cils : même brun, un ton puis deux plus foncé


def silhouette(sub, c):
    """Taille plus fine (demande du 20/12) : seule la contrainte « Waist » change (mesure actuelle x VC_HEROS_TAILLE_FINE) ; les autres mesures du tronc et la hauteur
    sont figées à leur valeur actuelle pour que le reste du corps ne bouge pas ; le cou est ensuite recalé sur le corps (le visage n'est pas touché)."""
    f = float(ENV.get("VC_HEROS_TAILLE_FINE") or 0.93)
    cons = list(sub.get_body_constraints(c, False))
    log("contraintes du corps (avant) :", {str(k.name): (round(k.target_measurement, 1), bool(k.is_active), round(k.min_measurement, 1), round(k.max_measurement, 1)) for k in cons})
    for k in cons:
        n = str(k.name)
        if n.lower() == "waist":
            avant = k.target_measurement
            k.is_active = True
            k.target_measurement = max(k.min_measurement, avant * f)
            log("tour de taille :", round(avant, 1), "->", round(k.target_measurement, 1), "cm")
        elif re.search(r"chest|bust|hip|height|shoulder|thigh|neck to waist|underbust", n, re.I) and not k.is_active:
            k.is_active = True                              # figée à la mesure actuelle
    sub.set_body_constraints(c, cons)
    sub.commit_body_state(c)
    w = getattr(unreal, "MetaHumanGeneratorSubsystemWrapper", None)
    if w is not None:
        try:
            w.reset_neck_to_body(c)
        except Exception as e:
            log("cou non recalé :", str(e)[:120])
    apres = list(sub.get_body_constraints(c, False))
    log("contraintes du corps (après) :", {str(k.name): round(k.target_measurement, 1) for k in apres})


def brune(sub, c):
    """Cheveux, sourcils et cils brun foncé naturel : paramètres Melanin et Redness des grooms déjà choisis (coiffure et visage inchangés)."""
    col = sub.get_preview_collection(c)
    sub.assemble_for_preview(character=c)               # rend les paramètres d'instance disponibles
    inst = col.default_instance
    sels = list(inst.get_slot_selections())
    log("sélections :", [str(x.slot_name) for x in sels])
    for sel in sels:
        slot = str(sel.slot_name)
        if slot not in ("Hair", "Eyebrows", "Eyelashes", "Peachfuzz"):
            continue
        chemin = unreal.MetaHumanPaletteItemPath(item_key=sel.selected_item)
        params = list(inst.get_instance_parameters(item_path=chemin))
        log("paramètres de", slot, ":", [str(p.name) for p in params])
        for p in params:
            nom = str(p.name)
            if nom == "Melanin":
                p.set_float(value=POILS.get(slot, POILS["Hair"])[0])
                log("mélanine", slot, "->", POILS.get(slot, POILS["Hair"])[0])
            elif nom == "Redness":
                p.set_float(value=POILS.get(slot, POILS["Hair"])[1])
                log("rougeur", slot, "->", POILS.get(slot, POILS["Hair"])[1])
    sub.on_edit_preview_collection(c)


def cheveux():
    """Brun naturel dans les matériaux assemblés (cheveux en mèches, en cartes et en coque ; sourcils ; cils, y compris ceux en maillage du visage).
    La couleur d'un cheveu d'Unreal est exponentielle en mélanine : planche du 23/12 au soleil : 0,9 noir, 0,6 brun profond à reflets chauds, 0,5 roux, 0,4 et moins blond."""
    mel = unreal.MaterialEditingLibrary
    base = f"{CIBLE_BUILD}/MHC_{NOM}"
    for chemin in EAL.list_assets(base, True):
        nom = chemin.split("/")[-1].split(".")[0]
        if not nom.startswith("MI_"):
            continue
        slot = "Eyebrows" if "Eyebrows" in nom else "Eyelashes" if "Eyelashes" in nom else "Hair" if "_Hair_S_" in nom or nom.startswith("MI_WI_Hair") else None
        if slot is None:
            continue
        m = unreal.load_asset(chemin)
        noms = {str(k) for k in mel.get_scalar_parameter_names(m)}
        fait = []
        for cles, v in ((("hairMelanin", "HairMelanin"), POILS[slot][0]), (("hairRedness", "HairRedness"), POILS[slot][1])):
            for k in cles:
                if k in noms:
                    mel.set_material_instance_scalar_parameter_value(m, k, v)
                    fait.append((k, round(mel.get_material_instance_scalar_parameter_value(m, k), 3)))
        mel.update_material_instance(m)
        EAL.save_loaded_asset(m, False)
        log("cheveux :", nom, fait)


# ------------------------------------------------------------------ services en ligne et assemblage
def enum_val(typ, nom):
    """Valeur d'énumération par nom, sans tenir compte des soulignés ni de la casse (JOINTS_AND_BLENDSHAPES = JOINTS_AND_BLEND_SHAPES)."""
    cle = nom.replace("_", "").upper()
    for k in dir(typ):
        if not k.startswith("_") and k.replace("_", "").upper() == cle:
            return getattr(typ, k)
    raise AttributeError("%s : pas de valeur %s (valeurs : %s)" % (typ.__name__, nom, [k for k in dir(typ) if k.isupper()]))


def demande_services(sub, c):
    """Rig du visage (service d'Epic) puis textures sources 2k : demandes non bloquantes (sauf VC_HEROS_BLOQUANT=1). La connexion Epic s'ouvre dans le navigateur
    à la première demande : c'est l'utilisateur qui se connecte."""
    log("DEMANDE DE CONNEXION EPIC possible : une page de connexion peut s'ouvrir dans le navigateur ; l'utilisateur doit s'y connecter (le jeton est ensuite conservé)")
    r = unreal.MetaHumanCharacterAutoRiggingRequestParams()
    r.blocking = BLOQUANT
    r.report_progress = not BLOQUANT
    r.rig_type = enum_val(unreal.MetaHumanRigType, RIG)
    sub.request_auto_rigging(c, r)
    if ENV.get("VC_HEROS_TEXTURES") == "0":   # rig seul (corps modifié) : les textures déjà reçues restent valables
        log("textures sources déjà présentes : pas de nouvelle demande")
        return
    t = unreal.MetaHumanCharacterTextureRequestParams()
    t.blocking = BLOQUANT
    t.report_progress = not BLOQUANT
    sub.request_texture_sources(c, t)


def construit(sub, c):
    p = unreal.MetaHumanCharacterEditorBuildParameters()
    p.pipeline_type = enum_val(unreal.MetaHumanDefaultPipelineType, PIPELINE)
    p.pipeline_quality = enum_val(unreal.MetaHumanQualityLevel, QUALITE)
    p.absolute_build_path = CIBLE_BUILD
    p.common_folder_path = f"{CIBLE_BUILD}/Common"
    p.enable_wardrobe_item_validation = False
    try:
        sub.build_meta_human(character=c, params=p)
    except RuntimeError as e:             # 5.9 : « Cannot break link ... Face_ControlBoard_CtrlRig » levé à la fin ; l'assemblage a réussi (journal), on enregistre ce qui existe
        log("erreur en fin d'assemblage (ignorée, assets enregistrés ensuite) :", str(e)[:300])
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)


def actifs_du_build():
    """Tous les assets sous /Game/MetaHumans dont le chemin contient Camille, plus le dossier commun."""
    res = []
    for a in AR.get_assets_by_path(CIBLE_BUILD, recursive=True):
        res.append(a)
    return res


def trouve_bp():
    for a in actifs_du_build():
        n = str(a.asset_name)
        if str(a.asset_class_path.asset_name) == "Blueprint" and NOM.lower() in n.lower():
            return a.get_asset()
    return None


def trouve_corps():
    """Maillage squelettique du corps de Camille dans le dossier de l'assemblage (nom contenant « body », ni visage ni vêtement)."""
    if ENV.get("VC_HEROS_CORPS"):
        return unreal.load_asset(ENV["VC_HEROS_CORPS"])
    cand = []
    for a in actifs_du_build():
        if str(a.asset_class_path.asset_name) != "SkeletalMesh":
            continue
        n = str(a.asset_name)
        if re.search("body", n, re.I) and not re.search("face|head|outfit|cloth|garment", n, re.I) and NOM.lower() in str(a.package_name).lower():
            cand.append(a)
    log("maillages de corps candidats :", [str(x.package_name) for x in cand])
    if not cand:
        for a in actifs_du_build():
            if str(a.asset_class_path.asset_name) == "SkeletalMesh":
                log("maillage squelettique :", a.package_name)
        return None
    return cand[0].get_asset()


# ------------------------------------------------------------------ retarget
def cree(nom, classe, factory):
    p = f"{DOSSIER}/{nom}"
    if EAL.does_asset_exist(p):
        return unreal.load_asset(p)
    return AT.create_asset(nom, DOSSIER, classe, factory)


def retarget(corps_mh):
    """IK Rig du mannequin et du corps MetaHuman, retargeter généré par le moteur (chaînes de même nom, pose de retarget alignée sur la source, IK éteint)."""
    src = unreal.load_asset(UEFN if EAL.does_asset_exist(UEFN) and EAL.does_asset_exist("/Game/Promeneur/ABP_Moteur") else MANNY)
    if EAL.does_asset_exist(RETARGETER) and EAL.get_metadata_tag(unreal.load_asset(RETARGETER), "VC_heros") == VERSION and ENV.get("VC_FORCE") != "1":
        log("retargeter déjà fait")
        return unreal.load_asset(RETARGETER)
    a = cree("IK_Manny" if NOM == "Camille" else f"IK_Manny_{NOM}", unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())
    b = cree(f"IK_{NOM}", unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())
    r = cree(f"RTG_Manny_{NOM}", unreal.IKRetargeter, unreal.IKRetargetFactory())
    res = unreal.IKRetargetEvaluationToolset.auto_generate_retarget_assets(src, corps_mh, a, b, r)
    log("retargeter généré :", res)
    for x in (a, b, r):
        EAL.save_loaded_asset(x)
    EAL.set_metadata_tag(r, "VC_heros", VERSION)
    return r


# ------------------------------------------------------------------ Blueprint d'animation de Camille
def dsl_abp():
    """Pose = celle du mannequin masqué (composant `Mesh` du personnage qui porte l'acteur enfant), recopiée par le retargeter ; le composant source est rangé dans la
    variable `SourceMesh` à chaque mise à jour (une expression avec conversion dans la broche empêchait l'enregistrement)."""
    return f"""(animgraph `AnimGraph`
  (bind Retarget (`RetargetPoseFromMesh` :`RetargetFrom` CustomSkeletalMeshComponent
    :`SourceMeshComponent` (`self.SourceMesh`)
    :`IKRetargeterAsset` {RETARGETER}.RTG_Manny_{NOM}))
  (bind Root_0 (`Root` :`Result` Retarget)))
"""


def a_pieds():
    """Vrai si ABP_Camille a la fonction `MajPieds` (pose des pieds sur le sol, chantier M5, `pieds.py`)."""
    a = unreal.load_asset(ABP) if EAL.does_asset_exist(ABP) else None
    return bool(a) and "MajPieds" in {str(n) for n in L.list_graph_names(a)}


def dsl_abp_update(pieds=None):
    """Range le maillage source et, une fois, fait passer le tick du corps après celui du mannequin (chantier M1) : sans cela le corps copiait
    tantôt la pose de l'image courante, tantôt celle de l'image précédente (pieds décalés de vitesse x durée d'image, 15 à 30 cm aux captures).
    Si la pose des pieds M5 existe (`pieds.py`), l'appelle ensuite (pieds=None : regarde si la fonction est dans ABP_Camille)."""
    if pieds is None:
        pieds = a_pieds()
    appel = "\n  (`self.MajPieds`)" if pieds else ""
    return """(event `self.BlueprintUpdateAnimation`
  (params (DeltaTimeX :type "Float (single-precision)"))
  (bind p (cast `Character` (`Actor.GetAttachParentActor` (`self.GetOwningActor`))))
  (if (`KismetSystemLibrary.IsValid` p)
    (set `self.SourceMesh` (`Character.Mesh` p))
    (if (not (`self.bTickApresSource`))
      (`ActorComponent.AddTickPrerequisiteComponent` (`self.GetOwningComponent`) (`Character.Mesh` p))
      (set `self.bTickApresSource` true)))""" + appel + """)
"""


def fait_abp(corps_mh):
    if not EAL.does_asset_exist(ABP):
        f = unreal.AnimBlueprintFactory()
        f.set_editor_property("target_skeleton", corps_mh.get_editor_property("skeleton"))
        f.set_editor_property("parent_class", unreal.AnimInstance)
        abp = AT.create_asset(f"ABP_{NOM}", DOSSIER, unreal.AnimBlueprint, f)
    else:
        abp = unreal.load_asset(ABP)
    if "SourceMesh" not in {str(n) for n in L.list_member_variable_names(abp)}:
        L.add_member_variable(abp, "SourceMesh", L.get_object_reference_type(unreal.SkeletalMeshComponent))
        L.compile_blueprint(abp)
    if "bTickApresSource" not in {str(n) for n in L.list_member_variable_names(abp)}:
        L.add_member_variable(abp, "bTickApresSource", L.get_basic_type_by_name("bool"))
        L.compile_blueprint(abp)
    ok = ecrit(BPT, f"{ABP}.ABP_{NOM}", dsl_abp_update(), "ABP_Camille.update")
    ok = ok and ecrit(ABT, f"{ABP}.ABP_{NOM}", dsl_abp(), "ABP_Camille.AnimGraph", scope="AnimGraph")
    abp = unreal.load_asset(ABP)                                  # l'écriture du graphe remplace l'objet : le recharger avant de compiler
    L.compile_blueprint(abp)
    EAL.save_asset(ABP)
    abp = unreal.load_asset(ABP)
    if not ok:
        log("ABP_Camille : graphe non écrit (lire le Schema du noeud RetargetPoseFromMesh avec l'outil Schema, voir docs/UNREAL.md)")
    return abp


def composants(bp):
    ss = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    lib = unreal.SubobjectDataBlueprintFunctionLibrary
    res = {}
    for h in ss.k2_gather_subobject_data_for_blueprint(bp):
        d = lib.get_data(h)
        res[str(lib.get_variable_name(d))] = (h, lib.get_object_for_blueprint(d, bp))
    return res, ss, lib


def anime_corps_de_bp_camille(bp_camille, abp):
    """Corps de BP_Camille : joue ABP_Camille (animation par Blueprint), ne bloque ni la capsule ni la caméra, anime même hors champ (le visage et les vêtements suivent)."""
    comp, _, _ = composants(bp_camille)
    for nom in ("Body", "Face"):
        if nom not in comp:
            log("composant absent de BP_Camille :", nom, "(trouvés :", sorted(comp), ")")
            continue
        o = comp[nom][1]
        try:
            o.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            o.set_editor_property("visibility_based_anim_tick_option", unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
        except Exception as e:
            log("réglage de", nom, ":", str(e)[:150])
    if "Body" in comp:
        o = comp["Body"][1]
        o.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_BLUEPRINT)
        o.set_editor_property("anim_class", abp.generated_class())
        log("corps de BP_Camille : ABP_Camille")
    L.compile_blueprint(bp_camille)
    EAL.save_loaded_asset(bp_camille)


def branche_promeneur(bp_camille):
    """BP_Promeneur : composant enfant « Camille » (ChildActorComponent) attaché au maillage du mannequin ; le mannequin est masqué mais animé (ABP_Promeneur inchangé)."""
    bp = unreal.load_asset(BP_PROMENEUR)
    comp, ss, lib = composants(bp)
    mesh = comp["Mesh"][1]
    if NOM not in comp:
        params = unreal.AddNewSubobjectParams(parent_handle=comp["Mesh"][0], new_class=unreal.ChildActorComponent, blueprint_context=bp)
        h, raison = ss.add_new_subobject(params)
        ss.rename_subobject(h, NOM)
        comp, ss, lib = composants(bp)
    cac = comp[NOM][1]
    cac.set_editor_property("child_actor_class", bp_camille.generated_class())
    cac.set_editor_property("relative_location", unreal.Vector(0, 0, 0))
    cac.set_editor_property("relative_rotation", unreal.Rotator(0, 0, LACET))         # même repère que le mannequin (qui regarde +Y dans son composant) : à ajuster sur les captures
    mesh.set_editor_property("hidden_in_game", True)
    mesh.set_editor_property("cast_shadow", False)
    if "Corps" in comp:                                    # motion matching branché (mouvement.py) : le mannequin visible est le composant « Corps »
        comp["Corps"][1].set_editor_property("hidden_in_game", True)
        comp["Corps"][1].set_editor_property("cast_shadow", False)
    mesh.set_editor_property("visibility_based_anim_tick_option", unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    L.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    log("BP_Promeneur : Camille branchée, mannequin masqué")


def retire_camille():
    """Repli : rend le mannequin."""
    bp = unreal.load_asset(BP_PROMENEUR)
    comp, _, _ = composants(bp)
    if NOM in comp:
        comp[NOM][1].set_editor_property("child_actor_class", None)
    visible = comp["Corps"][1] if "Corps" in comp else comp["Mesh"][1]
    visible.set_editor_property("hidden_in_game", False)
    visible.set_editor_property("cast_shadow", True)
    L.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    log("mannequin rendu")


# ------------------------------------------------------------------ déroulement (générateur : chaque yield attend une image de l'éditeur)
def flux():
    if ENV.get("VC_HEROS_RETIRER") == "1":
        retire_camille()
        return
    if "lister" in ETAPES:
        lister()
        return
    if not contenu_facultatif() and any(e in ETAPES for e in ("creer", "habiller", "silhouette", "brune", "rig", "assembler")):
        raise RuntimeError("contenu facultatif « MetaHuman Creator Core Data » absent (lanceur Epic > bibliothèque > UE 5.9 > options) : voir docs/UNREAL.md « Héros MetaHuman »")
    sub = sous_systeme()
    c = cree_perso() if "creer" in ETAPES or any(e in ETAPES for e in ("habiller", "silhouette", "brune", "rig", "assembler")) else None
    ouvert = False
    try:
        if c is not None:
            if not sub.try_add_object_to_edit(c):
                raise RuntimeError("personnage déjà ouvert en édition")
            ouvert = True
        if "creer" in ETAPES:
            corps(sub, c)
            visage(sub, c)
            peau_et_yeux(sub, c)
            EAL.save_loaded_asset(c)
        if "habiller" in ETAPES:
            habille(sub, c)
            EAL.save_loaded_asset(c)
        if "silhouette" in ETAPES:
            silhouette(sub, c)
            EAL.save_loaded_asset(c)
        if "brune" in ETAPES:
            brune(sub, c)
            EAL.save_loaded_asset(c)
        if any(e in ETAPES for e in ("silhouette", "brune")):
            log("assemblage possible :", sub.can_build_meta_human(c))
        if "rig" in ETAPES:
            demande_services(sub, c)
            t0 = time.time()
            while not BLOQUANT and not sub.can_build_meta_human(c):
                if time.time() - t0 > ATTENTE_S:
                    raise TimeoutError("rig et textures non terminés (connexion Epic faite ? voir le journal)")
                if int(time.time() - t0) % 30 == 0:
                    log("attente des services en ligne...", int(time.time() - t0), "s")
                yield
            EAL.save_loaded_asset(c)
        if "assembler" in ETAPES:
            if not sub.can_build_meta_human(c):
                raise RuntimeError("assemblage impossible : rig ou textures manquants (étape rig)")
            construit(sub, c)
            t0 = time.time()
            vu = None
            while True:                                      # l'assemblage peut finir en différé : attendre un Blueprint stable
                bp = trouve_bp()
                n = len(actifs_du_build())
                if bp is not None and n == vu and time.time() - t0 > 20:
                    break
                vu = n if bp is not None else None
                if time.time() - t0 > ATTENTE_S:
                    raise TimeoutError("assemblage non terminé")
                yield
            log("assemblage terminé :", bp.get_path_name(), n, "assets")
    finally:
        if ouvert and sub.is_object_added_for_editing(c):
            sub.remove_object_to_edit(c)
    if any(e in ETAPES for e in ("retarget", "abp", "bp")):
        bp_c = trouve_bp()
        if bp_c is None:
            log("BP_Camille introuvable : mannequin conservé (rien d'autre à faire)")
            return
        corps_mh = trouve_corps()
        if corps_mh is None:
            raise RuntimeError("corps de Camille introuvable : lire le journal et donner le chemin avec VC_HEROS_CORPS")
        if "retarget" in ETAPES:
            retarget(corps_mh)
        if "abp" in ETAPES:
            abp = fait_abp(corps_mh)
            anime_corps_de_bp_camille(bp_c, abp)
        if "bp" in ETAPES:
            branche_promeneur(bp_c)
    log("terminé")


def main():
    gen = flux()
    etat = {"h": None}

    def tick(dt):
        try:
            next(gen)
            return
        except StopIteration:
            pass
        except Exception:
            import traceback
            log("ERREUR", traceback.format_exc().replace("\n", " | "))
        unreal.unregister_slate_post_tick_callback(etat["h"])
        if ENV.get("VC_HEROS_QUITTER", "1") == "1":
            unreal.SystemLibrary.execute_console_command(unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(), "QUIT_EDITOR")

    etat["h"] = unreal.register_slate_post_tick_callback(tick)


if ETAPES == ["cheveux"]:
    cheveux()
elif __name__ == "__main__" or ENV.get("VC_HEROS_MAIN") == "1":
    main()
