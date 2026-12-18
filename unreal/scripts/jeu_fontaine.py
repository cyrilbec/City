"""Jeu dans l'éditeur (PIE) : captures de la fontaine du square Jackson (voir docs/UNREAL.md, « Fontaine du square Jackson »).

Prendre les deux verrous (projet et carte graphique : voir docs/UNREAL.md), puis :
    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_fontaine.py"
    (sous Git Bash : MSYS_NO_PATHCONV=1 ; l'éditeur doit rester au premier plan)
Variables : VC_EXPORT, VC_SORTIE (défaut <export>/captures), VC_PREMIER (s avant le jeu, défaut 40), VC_ATTENTE (s avant chaque capture, défaut 8),
VC_VUES (défaut p3,p10,square,dessus,p3b,nuit ; autres : eau, jet), VC_ETIQ (suffixe, défaut « fontaine »), VC_BUILD=1 (rejoue fontaine.main() dans l'éditeur avant le jeu),
VC_SONDE=<fichier .py> (exécuté avant tout : sondage de l'API), VC_LENT=0,1 (dilatation du temps pour la paire p3 / p3b),
VC_VARIANTES="a:Eau.Absorption=0.02 0.01 0.01,Nappe1.Opacite=0.3;b:..." (réglages d'instances de matériaux essayés en jeu, sans recompilation : `Eau` = MI_FontaineEau ;
chaque variante est capturée sur les vues de VC_VARVUES, défaut p3 ; fichiers <vue>_<étiquette>_<variante>.png).
Écrit <sortie>/<vue>_<étiquette>.png et <sortie>/fontaine_journal.txt. `p3b` suit `p3` au ralenti : l'écart de temps de jeu est écrit au journal.
"""
import math
import os
import shutil
import sys
import time
from pathlib import Path

import unreal

ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
sys.path.insert(0, str(PROJET.parent / "scripts"))
EXPORT = Path(ENV.get("VC_EXPORT") or PROJET.parent.parent / "out" / "vieux_carre" / "unreal")
SORTIE = Path(ENV.get("VC_SORTIE") or EXPORT / "captures")
PREMIER = float(ENV.get("VC_PREMIER") or 40)
ATTENTE = float(ENV.get("VC_ATTENTE") or 8)
ETIQ = ENV.get("VC_ETIQ") or "fontaine"
LENT = float(ENV.get("VC_LENT") or 0.1)
SORTIE.mkdir(parents=True, exist_ok=True)
SHOTS = PROJET / "Saved" / "Screenshots" / "WindowsEditor"
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
etat = {"phase": "debut", "t": time.time(), "i": 0, "n": 0}

import fontaine                                     # noqa: E402  (centre de la fontaine en cm Unreal)

CX, CY, CZ = fontaine.centre()                      # CZ : dessus du sol du jardin (cm)


def vue(dist, haut, vise, fov, cote=0.0, azimut=0.0):
    """Caméra à `dist` cm du centre (côté fleuve par défaut ; `azimut` en degrés pour tourner autour), à `haut` cm, visant la hauteur `vise` au centre."""
    a = math.radians(90.0 + azimut)                 # côté fleuve = +Y Unreal ; yaw -90 le regarde
    x, y = CX + dist * math.cos(a) + cote, CY + dist * math.sin(a)
    yaw = math.degrees(math.atan2(CY - y, CX - x))
    pitch = math.degrees(math.atan2(vise - haut, math.hypot(CX - x, CY - y)))
    return {"unreal": {"lieu_cm": [x, y, CZ + haut], "rotation_deg": {"pitch": pitch, "yaw": yaw}}, "fov": fov}


VUES_DEF = {
    "p3": vue(565, 160, 200, 68),                    # à 3 m du rebord
    "p3b": vue(565, 160, 200, 68),                   # même vue, au ralenti, pour juger le mouvement
    "p10": vue(1000, 170, 180, 62),
    "dessus": vue(380, 300, 40, 70),
    "eau": vue(420, 130, 40, 70, azimut=35),         # l'eau du bassin de près
    "jet": vue(260, 150, 270, 60, azimut=-30),       # les vasques et le jet de près
    "nuit": vue(800, 160, 200, 62),
    "slw": {"unreal": {"lieu_cm": [CX + 560.0, CY, CZ + 160.0], "rotation_deg": {"pitch": -22.0, "yaw": 0.0}}, "fov": 62},     # essais de matériaux d'eau (VC_PLANS)
}
NOMS = [v for v in (ENV.get("VC_VUES") or "p3,p10,square,dessus,p3b,nuit").split(",") if v]
VARIANTES = {}
for _v in (ENV.get("VC_VARIANTES") or "").split(";"):
    if ":" in _v:
        VARIANTES[_v.split(":", 1)[0]] = [kv for kv in _v.split(":", 1)[1].split(",") if "=" in kv]
VARVUES = [v for v in (ENV.get("VC_VARVUES") or "p3").split(",") if v]
PRISES = [(v, None) for v in NOMS if v != "nuit"] + [(v, nom) for nom in VARIANTES for v in VARVUES] + [(v, None) for v in NOMS if v == "nuit"]      # (vue, variante) ; la nuit en dernier


def vue_def(nom):
    if nom == "square":
        import json
        c = json.loads((EXPORT / "cameras.json").read_text(encoding="utf-8"))["square"]
        return {"unreal": c["unreal"], "fov": c["fov_horizontal_deg"]}
    return VUES_DEF[nom]


def log(*a):
    ligne = "[jeu_fontaine] " + " ".join(str(x) for x in a)
    unreal.log_warning(ligne)
    with open(SORTIE / "fontaine_journal.txt", "a", encoding="utf-8") as f:
        f.write(time.strftime("%H:%M:%S ") + ligne + "\n")


def monde():
    return UES.get_game_world()


def pion():
    w = monde()
    return unreal.GameplayStatics.get_player_pawn(w, 0) if w else None


def vers(nom):
    u = vue_def(nom)["unreal"]
    x, y, z = u["lieu_cm"]
    p = pion()
    p.set_actor_location_and_rotation(unreal.Vector(x, y, z), unreal.Rotator(0, 0, u["rotation_deg"]["yaw"]), False, True)
    p.set_actor_hidden_in_game(True)
    pc = unreal.GameplayStatics.get_player_controller(monde(), 0)
    cams = unreal.GameplayStatics.get_all_actors_with_tag(monde(), "VCCam_" + nom)
    if cams:
        pc.set_view_target_with_blend(cams[0], 0.0)


def tick(dt):
    try:
        tick_interne()
    except Exception:
        import traceback
        etat["n"] += 1
        log("ERREUR", traceback.format_exc().replace("\n", " | "))
        if etat["n"] >= 3:
            etat["phase"] = "fin"


def suite(phase):
    etat.update(phase=phase, t=time.time())


ORIG = {}


def applique(variante):
    """Règle les instances de matériaux de /Game/Fontaine (`Mat.Param=valeur` ; une valeur = scalaire, trois = couleur) ; sans variante : valeurs d'origine."""
    MEL = unreal.MaterialEditingLibrary
    for (mat, par), (mi, v) in list(ORIG.items()):                      # retour aux valeurs d'origine avant chaque variante
        if isinstance(v, float):
            MEL.set_material_instance_scalar_parameter_value(mi, par, v)
        else:
            MEL.set_material_instance_vector_parameter_value(mi, par, v)
        MEL.update_material_instance(mi)
    ORIG.clear()
    for kv in VARIANTES.get(variante, []):
        cible, val = kv.split("=", 1)
        mat, par = cible.split(".", 1)
        mi = unreal.load_asset(f"/Game/Fontaine/MI_Fontaine{mat}")
        v = [float(x) for x in val.split()]
        if len(v) == 1:
            ORIG[(mat, par)] = (mi, float(MEL.get_material_instance_scalar_parameter_value(mi, par)))
            MEL.set_material_instance_scalar_parameter_value(mi, par, v[0])
        else:
            ORIG[(mat, par)] = (mi, MEL.get_material_instance_vector_parameter_value(mi, par))
            MEL.set_material_instance_vector_parameter_value(mi, par, unreal.LinearColor(*v[:3], 1.0))
        MEL.update_material_instance(mi)
    log("variante", variante, VARIANTES.get(variante))


def capture(nom, variante=None):
    f = SHOTS / f"{nom}_{ETIQ}{'_' + variante if variante else ''}.png"
    if f.exists():
        f.unlink()
    unreal.AutomationLibrary.take_high_res_screenshot(1600, 900, f.name)
    etat.update(fichier=f, nom=f.name)


def tick_interne():
    e, now = etat, time.time()
    ph = e["phase"]
    if ph == "debut":
        if ENV.get("VC_SONDE"):
            exec(compile(Path(ENV["VC_SONDE"]).read_text(encoding="utf-8"), ENV["VC_SONDE"], "exec"), {"__name__": "sonde"})
        if ENV.get("VC_BUILD") == "1":
            import importlib
            importlib.reload(fontaine)
            fontaine.main()
        import builtins
        if getattr(builtins, "VC_NIAGARA_TEST", False):                 # essai : le gabarit de fontaine de Niagara, posé à la buse (acteur temporaire)
            sysn = unreal.load_asset("/Niagara/DefaultAssets/Templates/Systems/FountainLightweight")
            na = EAS.spawn_actor_from_class(unreal.NiagaraActor, unreal.Vector(CX + 150.0, CY, CZ + fontaine.Z_BUSE))
            na.set_actor_label("VCNiagara")
            nc = na.get_component_by_class(unreal.NiagaraComponent)
            nc.set_asset(sysn)
            nc.set_world_scale3d(unreal.Vector(0.25, 0.25, 0.25))
            nc.activate(True)
            log("Niagara : gabarit posé", sysn, "; paramètres exposés :", [str(x) for x in dir(nc) if "user" in x.lower()][:10])
        for i, (nom, chemin) in enumerate(getattr(builtins, "VC_PLANS", [])):          # essai : plans d'eau de matériaux différents, à côté de la fontaine (acteurs temporaires)
            pa = EAS.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(CX + 900.0, CY + (i - 1) * 230.0, CZ + 12.0))
            pa.set_actor_label("VCPlan_" + nom)
            pa.set_actor_scale3d(unreal.Vector(2.0, 2.0, 1.0))
            pc = pa.get_component_by_class(unreal.StaticMeshComponent)
            pc.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Plane"))
            pc.set_material(0, unreal.load_asset(chemin))
        for nom in sorted({v for v, _ in PRISES}):
            d = vue_def(nom)
            u = d["unreal"]
            a = EAS.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(*u["lieu_cm"]), unreal.Rotator(0, u["rotation_deg"]["pitch"], u["rotation_deg"]["yaw"]))
            a.set_actor_label("VCCam_" + nom)
            a.set_editor_property("tags", [unreal.Name("VCCam_" + nom)])
            c = a.get_component_by_class(unreal.CameraComponent)
            c.set_editor_property("field_of_view", d["fov"])
            c.set_editor_property("aspect_ratio", 16.0 / 9.0)
            c.set_editor_property("constrain_aspect_ratio", True)
        LES.editor_set_game_view(True)
        log("centre", (CX, CY, CZ), "; vues", NOMS)
        suite("shaders")
    elif ph == "shaders":
        if now - e["t"] > PREMIER:
            LES.editor_request_begin_play()
            suite("jeu")
    elif ph == "jeu":
        if monde() is not None and pion() is not None and now - e["t"] > 20:
            log("jeu démarré")
            vers(PRISES[0][0])
            e["delai"] = ATTENTE * 2
            suite("calme")
    elif ph == "calme":
        nom, variante = PRISES[e["i"]]
        vers(nom)
        if variante != e.get("variante", None):
            applique(variante)
            e["variante"] = variante
            e["t"] = now
        if nom == "nuit" and not e.get("nuit"):
            import ciel
            ciel.bascule(True, monde())
            e["nuit"] = True
            e["t"] = now                              # laisser la nuit s'installer
            return
        if nom in ("p3", "p3b") and "p3b" in NOMS and variante is None and not e.get("lent"):
            unreal.GameplayStatics.set_global_time_dilation(monde(), LENT)
            e["lent"] = True
        if now - e["t"] > e["delai"]:
            e["temps"] = unreal.GameplayStatics.get_time_seconds(monde())
            capture(nom, variante)
            suite("ecriture")
    elif ph == "ecriture":
        f = e["fichier"]
        if (f.exists() and f.stat().st_size > 0 and now - e["t"] > 3) or now - e["t"] > 90:
            if f.exists():
                shutil.copyfile(f, SORTIE / e["nom"])
            log("capture", "ok" if f.exists() else "ABSENTE", e["nom"], "temps de jeu", round(e["temps"], 2))
            if PRISES[e["i"]][0] == "p3" and "p3b" in NOMS and PRISES[e["i"]][1] is None:
                unreal.GameplayStatics.set_global_time_dilation(monde(), LENT)      # p3b suit p3 : 0,3 s de jeu d'écart environ
                e["lent"] = True
                e["delai"] = 0.5
            elif PRISES[e["i"]][0] == "p3b":
                unreal.GameplayStatics.set_global_time_dilation(monde(), 1.0)
                e["lent"] = False
                e["delai"] = ATTENTE
            else:
                e["delai"] = ATTENTE
            e["i"] += 1
            suite("calme" if e["i"] < len(PRISES) else "fin")
    elif ph == "fin":
        unreal.unregister_slate_post_tick_callback(handle)
        LES.editor_request_end_play()
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")
        log("terminé")


handle = unreal.register_slate_post_tick_callback(tick)
