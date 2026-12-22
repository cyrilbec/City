"""Graphismes et jeu autonome : Blueprints des touches F1 à F4 (qualité), N (jour/nuit), F5 à F7 (déplacements d'essai), lampes de nuit et volume de nuit.

Étape `graphisme` de importer.py (`VC_ETAPES=graphisme`, sans carte graphique, rejouable, une trentaine de secondes) ou directement :
    UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=E:/Cities/CityGame/unreal/scripts/graphisme.py -nullrhi -unattended
Ne refait ni le niveau ni les maillages. Ce que l'étape crée ou met à jour :
  - `/Game/Ville/BP_LampeNuit` (parent PointLight) : lampe qui lit `MPC_Ville.Nuit` deux fois par seconde (Tick à 0,5 s) et s'allume ou s'éteint. Elle marche aussi pour les
    cases du World Partition chargées plus tard (le Blueprint lit l'état global à son démarrage). Remplace les PointLight de `ciel.cree_lampes` (étape `lampes`).
  - `/Game/Ville/BP_PPNuit` (parent PostProcessVolume) et l'acteur `PP_Nuit` du niveau (désactivé, priorité 0,5, toujours chargé) : exposition, ombres et saturation de nuit.
  - `BP_Promeneur` : événements clavier (jeu, .exe compris) F1 Balade, F2 Qualité, F3 Photo, F4 compteur d'images, F8 capture d'écran, N jour/nuit, F5 à F7 et F12 déplacements
    (Bourbon, Jackson, nef, devant le portail), F9/F10 enregistrement des images/s (`StartFPSChart`/`StopFPSChart`, versions Development). Au démarrage : réglage Qualité.
  - MegaLights : les lumières de la nef (36) sont autorisées en MegaLights avec ombres (`ciel.cree_lampes` fait de même pour les lampes de rue).
Le graphe n'est écrit qu'une fois par version (`VERSION`, étiquette de métadonnée `VC_graphisme`) : pour le refaire, changer VERSION ou `VC_FORCE=1`.
Les valeurs du jour et de la nuit viennent de `ciel.py` (mêmes constantes que `ciel.bascule`, qui reste la référence pour les captures de l'éditeur).
"""
import json
import os
import sys
from pathlib import Path

import unreal

ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
RACINE = PROJET.parent.parent
EXPORT = Path(ENV.get("VC_EXPORT") or RACINE / "out" / "vieux_carre" / "unreal")
JEU = "/Game/Ville"
VERSION = "8"                       # graphe de BP_Promeneur
VERSION_LAMPE = "3"                 # graphe de BP_LampeNuit
L = unreal.BlueprintEditorLibrary
EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
V = unreal.Vector2D
MPC = "/Game/Ville/Materiaux/MPC_Ville.MPC_Ville"

# déplacements d'essai (cm Unreal) : lieu, lacet de la caméra ; les cases du World Partition se chargent pendant que le personnage plane
LIEUX = {"F5": ("Bourbon", (-6400.0, 515.95, 190.0), 180.0), "F6": ("Jackson", (518.0, 30000.0, 190.0), -90.0), "F7": ("Nef", (485.0, 19300.0, 260.0), -90.0),
          "F12": ("Portail", (535.0, 21600.0, 190.0), -90.0)}          # 8,5 m devant le portail central, face à la nef

# ------------------------------------------------------------------ réglages de qualité (une commande de console par ligne ; mêmes lignes dans le jeu et ici)
def sg(n):
    return [f"sg.{g}Quality {v}" for g, v in (("GlobalIllumination", n), ("Reflection", n), ("Shadow", n), ("PostProcess", min(n + 1, 4)), ("Effects", min(n + 1, 4)),
                                              ("Foliage", n), ("Shading", min(n + 1, 4)), ("ViewDistance", min(n + 1, 4)), ("Texture", min(n + 1, 4)), ("AntiAliasing", min(n + 1, 4)))]


DLSS = ["r.NGX.DLSS.Enable 1", "r.NGX.DLSS.Preset 11"]                 # préréglage K : modèle « transformer » de DLSS 4
# Génération d'images (Streamline DLSS-G) : DÉSACTIVÉE. Dans ce moteur (UE 5.9, plugins Streamline 8.9.1, pilote NVIDIA 621.47), le .exe plante dès que Streamline est
# initialisé : à la création de la fenêtre (le fournisseur de chaîne d'échange de DLSS-G, FD3D12Viewport::Init) ou, sans lui, dans UEngine::SetPresentLatencyMarkerStart (Reflex).
# `r.Streamline.InitializePlugin=0` (DefaultEngine.ini, [SystemSettings]) le garde inactif ; DLSS Super Resolution (NGX) marche. Pour réessayer : retirer cette ligne et mettre
# VC_FG=1 (les lignes ci-dessous s'ajoutent alors aux réglages F1 et F2).
FG = ["r.Streamline.DLSSG.FramesToGenerate 1", "r.Streamline.DLSSG.Enable 1"] if ENV.get("VC_FG") == "1" else []
PRESETS = {
    # F1 : fluide. DLSS Performance (50 %), Lumen en lancer de rayons mais éclairage des impacts par le cache de surface, ombres des lampes à 2 échantillons
    "Balade": sg(2) + ["r.Lumen.HardwareRayTracing 1", "r.Lumen.HardwareRayTracing.LightingMode 0", "r.MegaLights.NumSamplesPerPixel 2", "r.Shadow.Virtual.ResolutionLodBiasDirectional 0.5", "r.Nanite.Tessellation 0"]
              + DLSS + ["r.ScreenPercentage 50"] + FG,
    # F2 : qualité (défaut). DLSS Qualité (67 %), Lumen en lancer de rayons, réglages « Épique »
    "Qualite": sg(3) + ["r.Lumen.HardwareRayTracing 1", "r.Lumen.HardwareRayTracing.LightingMode 0", "r.MegaLights.NumSamplesPerPixel 4", "r.Shadow.Virtual.ResolutionLodBiasDirectional -0.5", "r.Nanite.Tessellation 0"]
               + DLSS + ["r.ScreenPercentage 67"] + FG,
    # F3 : photo. DLAA (100 %), scalabilité cinématique, éclairage des impacts de Lumen par les matériaux réels
    "Photo": sg(4) + ["r.Lumen.HardwareRayTracing 1", "r.Lumen.HardwareRayTracing.LightingMode 2", "r.MegaLights.NumSamplesPerPixel 8", "r.Shadow.Virtual.ResolutionLodBiasDirectional -1.5", "r.Nanite.Tessellation 1"]
             + DLSS + ["r.ScreenPercentage 100"],
}
NOM_PRESET_DEMARRAGE = "Qualite"


def log(*a):
    unreal.log_warning("[graphisme] " + " ".join(str(x) for x in a))


def pin(node, nom=None, debut=None):
    for p in L.list_all_pins(node):
        n = str(p.get_pin_name())
        if (nom is not None and n == nom) or (debut is not None and n.startswith(debut)):
            return p
    raise KeyError(f"broche {nom or debut} absente de {L.get_node_reference(node)} : {[str(p.get_pin_name()) for p in L.list_all_pins(node)]}")


def lie(a, b):
    if not a.try_create_connection(b):
        raise RuntimeError(f"connexion impossible : {a.get_pin_name()} -> {b.get_pin_name()}")


def rotator(pitch, yaw, roll=0.0):
    return f"{pitch:.4f},{yaw:.4f},{roll:.4f}"                           # valeur par défaut d'une broche Rotator : « P,Y,R » (le format « (Pitch=..) » est lu comme 0,0,0)


def couleur(r, g, b, a=1.0):
    return f"(R={r:.5f},G={g:.5f},B={b:.5f},A={a:.5f})"


def vecteur(x, y, z):
    return f"{x:.3f},{y:.3f},{z:.3f}"


class Graphe:
    """Écrit un graphe d'événements : chaînes d'exécution (`noeud`) et noeuds de données (`pur`)."""

    def __init__(self, bp):
        self.bp = bp
        self.g = L.find_event_graph(bp)
        self.y = 0
        self.x = 0
        self.cur = None

    def nouveau(self, ref, pos=None, entree=False, **valeurs):
        p = pos or V(self.x, self.y)
        n = (L.create_entry_point if entree else L.create_node_from_reference)(self.g, ref, p)
        if n is None:
            raise RuntimeError("noeud non créé : " + ref)
        for k, v in valeurs.items():
            p = pin(n, k)
            ok = p.set_pin_value(str(v))
            lu = str(p.get_pin_value()).replace(" ", "")
            if ENV.get("VC_DEBUG_PINS") == "1" and ("," in str(v) or "(" in str(v)):
                log("PIN", ref, k, "voulu", v, "lu", lu)
            if not ok or (lu in ("", "0,0,0", "0,0,0,0", "(R=0.000000,G=0.000000,B=0.000000,A=0.000000)") and any(c in str(v) for c in "123456789")):
                log("VALEUR NON PRISE :", ref, k, "voulu", v, "lu", lu)
        self.x += 320
        return n

    def pur(self, ref, **valeurs):
        self.x += 0
        return self.nouveau(ref, V(self.x, self.y + 260), **valeurs)

    def debut(self, ref, y):
        """Nouvelle chaîne à partir d'un événement."""
        self.y, self.x = y, 0
        ev = self.nouveau(ref, entree=True)
        self.cur = L.find_then_pin(ev) if not str(ref).startswith("entry Key") else pin(ev, "Pressed")
        return ev

    def suite(self, ref, **valeurs):
        n = self.nouveau(ref, **valeurs)
        lie(self.cur, L.find_execute_pin(n))
        self.cur = L.find_then_pin(n)
        return n

    def trace(self, texte):
        """Une ligne « VC: ... » dans le journal du jeu (LogBlueprintUserMessages) : repère jusqu'où va une chaîne."""
        self.suite("KismetSystemLibrary.PrintString", InString="VC: " + texte, bPrintToScreen="false")

    def commandes(self, cmds):
        for c in cmds:
            self.suite("KismetSystemLibrary.ExecuteConsoleCommand", Command=c)


def acteur_de_classe(gr, classe):
    n = gr.suite("GameplayStatics.GetActorOfClass", ActorClass=classe)
    return pin(n, "ReturnValue")


def composant(gr, acteur, classe, cast):
    """Composant d'un acteur (GetComponentByClass) puis transtypage : rend la broche du composant typé."""
    c = gr.pur("Actor.GetComponentByClass", ComponentClass=classe)
    lie(acteur, pin(c, "self"))
    k = gr.suite("cast " + cast)
    lie(pin(c, "ReturnValue"), pin(k, "Object"))
    echec = gr.nouveau("KismetSystemLibrary.PrintString", V(gr.x - 320, gr.y + 480), InString="VC: ECHEC transtypage " + cast, bPrintToScreen="false")
    lie(pin(k, "CastFailed"), L.find_execute_pin(echec))
    return pin(k, debut="As")


def chaine_etat(gr, nuit, cams, ciel, classe_pp):
    """Les noeuds de `ciel.bascule(nuit)` : soleil, ciel, atmosphère, volume de nuit, MPC_Ville.Nuit (les lampes lisent le MPC elles-mêmes)."""
    ref = "nuit" if nuit else "square"
    c0 = cams.get(ref) or {}
    if nuit:
        pitch, yaw = ciel.direction_soleil(float(ENV.get("VC_ELEV_NUIT") or -3.0), c0.get("soleil_azimut_deg", 160))
    else:
        pitch, yaw = ciel.direction_soleil(c0.get("soleil_elevation_deg", 45.0), c0.get("soleil_azimut_deg", -143.0))
    lin = lambda c: (c.r / 255.0, c.g / 255.0, c.b / 255.0)                      # unreal.Color (sRGB 8 bits) -> triplet ; SetLightColor reconvertit (bSRGB)
    soleil = acteur_de_classe(gr, "/Script/Engine.DirectionalLight")
    mr = gr.pur("KismetMathLibrary.MakeRotator", Pitch=str(round(pitch, 4)), Yaw=str(round(yaw, 4)), Roll="0.0")     # broches nommées : l'ordre des nombres d'un Rotator littéral prête à confusion
    r = gr.suite("Actor.K2_SetActorRotation")
    lie(soleil, pin(r, "self"))
    lie(pin(mr, "ReturnValue"), pin(r, "NewRotation"))
    lc = composant(gr, soleil, "/Script/Engine.DirectionalLightComponent", "LightComponent")
    n = gr.suite("LightComponent.SetIntensity", NewIntensity=ciel.SOLEIL_NUIT if nuit else ciel.SOLEIL_LUX)
    lie(lc, pin(n, "self"))
    n = gr.suite("LightComponent.SetLightColor", NewLightColor=couleur(*lin(ciel.COULEUR_SOLEIL_NUIT if nuit else ciel.COULEUR_SOLEIL_JOUR)), bSRGB="true")
    lie(lc, pin(n, "self"))
    gr.trace("soleil fait" + (" (nuit)" if nuit else " (jour)"))
    ciel_a = acteur_de_classe(gr, "/Script/Engine.SkyLight")
    sc = composant(gr, ciel_a, "/Script/Engine.SkyLightComponent", "SkyLightComponent")
    n = gr.suite("SkyLightComponent.SetIntensity", NewIntensity=ciel.CIEL_NUIT if nuit else ciel.CIEL_JOUR)
    lie(sc, pin(n, "self"))
    n = gr.suite("SkyLightComponent.SetLightColor", NewLightColor=couleur(*lin(ciel.COULEUR_CIEL_NUIT if nuit else ciel.COULEUR_CIEL_JOUR)))
    lie(sc, pin(n, "self"))
    n = gr.suite("SkyLightComponent.RecaptureSky")
    lie(sc, pin(n, "self"))
    gr.trace("ciel fait")
    atm = acteur_de_classe(gr, "/Script/Engine.SkyAtmosphere")
    ac = composant(gr, atm, "/Script/Engine.SkyAtmosphereComponent", "SkyAtmosphereComponent")
    f = ciel.LUMINANCE_NUIT if nuit else ciel.LUMINANCE_JOUR
    n = gr.suite("SkyAtmosphereComponent.SetSkyLuminanceFactor", NewValue=couleur(f[0], f[1], f[2]))
    lie(ac, pin(n, "self"))
    gr.trace("atmosphere faite")
    pp = acteur_de_classe(gr, classe_pp)
    pc = composant(gr, pp, "/Script/Engine.PostProcessComponent", "PostProcessComponent")
    n = gr.suite("set PostProcessComponent.bEnabled", bEnabled="true" if nuit else "false")
    lie(pc, pin(n, "self"))
    gr.suite("KismetMaterialLibrary.SetScalarParameterValue", Collection=MPC, ParameterName="Nuit", ParameterValue="1.0" if nuit else "0.0")
    gr.suite("set self.Nuit", Nuit="true" if nuit else "false")
    gr.trace("MPC et etat faits" + (" (nuit)" if nuit else " (jour)"))


def graphe_graphismes(bp, cams, classe_pp):
    sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
    import ciel
    L.add_member_variable(bp, "Nuit", L.get_basic_type_by_name("bool"))
    gr = Graphe(bp)
    y = 3000
    # F1 à F3 : réglages de qualité ; F4 : compteur d'images ; F9/F10 : enregistrement des images/s
    for touche, nom in (("F1", "Balade"), ("F2", "Qualite"), ("F3", "Photo")):
        gr.debut("entry Key|" + touche, y)
        gr.commandes(PRESETS[nom])
        y += 600
    gr.debut("entry Key|F4", y)
    gr.commandes(["stat fps"])
    y += 600
    gr.debut("entry Key|F8", y)
    gr.commandes(["HighResShot 1"])                     # capture d'écran (Saved/Screenshots)
    y += 600
    gr.debut("entry Key|F9", y)
    gr.commandes(["StartFPSChart"])
    y += 600
    gr.debut("entry Key|F10", y)
    gr.commandes(["StopFPSChart"])
    y += 600
    # F5 à F7 : déplacement d'essai (le personnage plane 8 s pendant que les cases se chargent, puis retombe)
    for touche, (nom, (x, yy, z), lacet) in LIEUX.items():
        gr.debut("entry Key|" + touche, y)
        n = gr.suite("self.K2_SetActorLocation", NewLocation=vecteur(x, yy, z), bTeleport="true")
        mv = gr.pur("Pawn.GetMovementComponent")
        k = gr.suite("cast CharacterMovementComponent")
        lie(pin(mv, "ReturnValue"), pin(k, "Object"))
        m = gr.suite("CharacterMovementComponent.SetMovementMode", NewMovementMode="MOVE_Flying")
        lie(pin(k, debut="As"), pin(m, "self"))
        ct = gr.pur("Pawn.GetController")
        mr = gr.pur("KismetMathLibrary.MakeRotator", Yaw=str(lacet))
        rc = gr.suite("Controller.SetControlRotation")
        lie(pin(ct, "ReturnValue"), pin(rc, "self"))
        lie(pin(mr, "ReturnValue"), pin(rc, "NewRotation"))
        gr.suite("KismetSystemLibrary.Delay", Duration="8.0")
        m2 = gr.suite("CharacterMovementComponent.SetMovementMode", NewMovementMode="MOVE_Falling")
        lie(pin(k, debut="As"), pin(m2, "self"))
        y += 700
    # N : jour <-> nuit (variable Nuit du Blueprint)
    gr.debut("entry Key|N", y)
    gr.trace("touche N")
    br = gr.suite("|IfThenElse")
    lie(pin(gr.pur("self.Nuit"), "Nuit"), L.find_condition_pin(br))
    gr.cur = L.find_then_pin(br)                       # vrai : il fait nuit -> jour
    chaine_etat(gr, False, cams, ciel, classe_pp)
    gr.cur, gr.x = L.find_else_pin(br), gr.x
    gr.y += 1400
    gr.x = 640
    chaine_etat(gr, True, cams, ciel, classe_pp)
    y += 3200
    # démarrage : Reflex, réglage Qualité
    gr.debut("entry self.ReceiveBeginPlay", y)
    gr.commandes(PRESETS[NOM_PRESET_DEMARRAGE])
    L.compile_blueprint(bp)


# ------------------------------------------------------------------ Blueprints
def sauve(bp):
    """Enregistre un Blueprint (save_loaded_asset refuse parfois un asset tout neuf : on retombe sur le chemin)."""
    if not EAL.save_loaded_asset(bp):
        EAL.save_asset(bp.get_path_name().split(".")[0], only_if_is_dirty=False)


def bp_vide(nom, parent):
    chemin = f"{JEU}/{nom}"
    if EAL.does_asset_exist(chemin):
        return unreal.load_asset(chemin), False
    f = unreal.BlueprintFactory()
    f.set_editor_property("parent_class", parent)
    return AT.create_asset(nom, JEU, unreal.Blueprint, f), True


def bp_lampe():
    """BP_LampeNuit : PointLight dont la visibilité suit MPC_Ville.Nuit (lue deux fois par seconde)."""
    bp, neuf = bp_vide("BP_LampeNuit", unreal.PointLight)
    if neuf or ENV.get("VC_FORCE") == "1" or EAL.get_metadata_tag(bp, "VC_graphisme") != VERSION_LAMPE:
        gr = Graphe(bp)
        if not neuf:
            raise RuntimeError("BP_LampeNuit existe déjà avec une autre version : le supprimer à la main (Content/Ville/BP_LampeNuit.uasset) puis rejouer")
        gr.debut("entry self.ReceiveBeginPlay", 0)
        gr.suite("self.SetActorTickInterval", TickInterval="0.5")
        gr.debut("entry self.ReceiveTick", 400)
        c = gr.pur("Actor.GetComponentByClass", ComponentClass="/Script/Engine.PointLightComponent")
        k = gr.suite("cast PointLightComponent")
        lie(pin(c, "ReturnValue"), pin(k, "Object"))
        lire = gr.suite("KismetMaterialLibrary.GetScalarParameterValue", Collection=MPC, ParameterName="Nuit")
        plus = gr.pur("KismetMathLibrary.Greater_DoubleDouble")
        lie(pin(lire, "ReturnValue"), pin(plus, "A"))
        pin(plus, "B").set_pin_value("0.5")                  # après la liaison : la broche est de type « joker » jusque-là
        v = gr.suite("SceneComponent.SetVisibility", bPropagateToChildren="false")
        lie(pin(k, debut="As"), pin(v, "self"))
        lie(pin(plus, "ReturnValue"), pin(v, "bNewVisibility"))
        L.compile_blueprint(bp)
        EAL.set_metadata_tag(bp, "VC_graphisme", VERSION_LAMPE)
        sauve(bp)
        log("BP_LampeNuit créé")
    return bp


def bp_pp_nuit():
    """BP_PPNuit : acteur avec un PostProcessComponent « Nuit » (un volume ne peut pas être parent d'un Blueprint)."""
    bp, neuf = bp_vide("BP_PPNuit", unreal.Actor)
    if neuf:
        sub = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
        handles = sub.k2_gather_subobject_data_for_blueprint(bp)
        p = unreal.AddNewSubobjectParams(parent_handle=handles[0], new_class=unreal.PostProcessComponent, blueprint_context=bp)
        h, _ = sub.add_new_subobject(p)
        sub.rename_subobject(h, "Nuit")
        L.compile_blueprint(bp)
        sauve(bp)
    return bp


def volume_nuit(bp_pp, ciel):
    """L'acteur `PP_Nuit` (toujours chargé, composant désactivé) avec les réglages de nuit de `ciel.bascule` ; mis à jour s'il existe."""
    EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    jour = ciel.trouve(unreal.PostProcessVolume, "PostTraitement")
    if jour is None:
        log("PostTraitement absent du niveau : volume de nuit non créé (jouer l'étape lumiere puis graphisme)")
        return
    a = next((x for x in EAS.get_all_level_actors() if x.get_actor_label() == "PP_Nuit"), None)
    if a is None:
        a = EAS.spawn_actor_from_class(bp_pp.generated_class(), unreal.Vector(0, 0, 0))
        a.set_actor_label("PP_Nuit")
        a.set_folder_path("Lumiere")
        try:
            a.set_editor_property("is_spatially_loaded", False)
        except Exception as e:
            log("is_spatially_loaded non réglé :", str(e)[:60])
    c = a.get_component_by_class(unreal.PostProcessComponent)
    ciel.regle(c, unbound=True, priority=0.5, enabled=False)
    s = ciel.reglages_nuit(jour.get_editor_property("settings"))   # copie des réglages du jour, puis ceux de la nuit (exposition, ombres, saturation, halos, grain : voir ciel.py)
    c.set_editor_property("settings", s)
    log("volume PP_Nuit prêt")


def megalights_interieur(ciel):
    """Lumières de la nef (dossier `Interieur`) : MegaLights autorisées, ombres portées."""
    EAS = ciel.EAS
    lb = unreal.WorldPartitionBlueprintLibrary
    guids = [d.guid for d in lb.get_actor_descs() if str(d.folder_path).startswith("Interieur")]
    if guids:
        lb.load_actors(guids)
    n = 0
    for a in EAS.get_all_level_actors():
        if not str(a.get_folder_path()).startswith("Interieur"):
            continue
        for c in a.get_components_by_class(unreal.LocalLightComponent):
            ciel.regle(c, allow_mega_lights=True, cast_shadows=True)
            n += 1
    log("lumières de la nef en MegaLights :", n)


def main():
    sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
    import ciel
    cams = json.loads((EXPORT / "cameras.json").read_text(encoding="utf-8"))
    bp_lampe()
    bp_pp = bp_pp_nuit()
    classe_pp = f"{JEU}/BP_PPNuit.BP_PPNuit_C"
    bp = unreal.load_asset(f"{JEU}/BP_Promeneur")
    if ENV.get("VC_FORCE") == "1" or EAL.get_metadata_tag(bp, "VC_graphisme") != VERSION:
        if EAL.get_metadata_tag(bp, "VC_graphisme"):
            raise RuntimeError("BP_Promeneur a déjà un graphe de graphismes d'une autre version : le retirer (importer.py bp_promeneur refait le Blueprint) puis rejouer")
        graphe_graphismes(bp, cams, classe_pp)
        EAL.set_metadata_tag(bp, "VC_graphisme", VERSION)
        sauve(bp)
        log("graphe de BP_Promeneur écrit")
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level(f"{JEU}/L_VieuxCarre")
    volume_nuit(bp_pp, ciel)
    megalights_interieur(ciel)
    les.save_current_level()
    log("terminé")


if __name__ == "__main__" or os.environ.get("VC_GRAPHISME_MAIN") == "1":
    main()
