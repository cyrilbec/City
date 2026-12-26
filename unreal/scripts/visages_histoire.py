"""Le visage de chacun (héros et passants) pour chaque réplique d'une histoire : la voix enregistrée -> courbes MetaHuman, sans aucun téléchargement
(« Speech2Face », livré avec le moteur). Écrit Data/histoires/<id>/visages/<prise>.json, lu par VCVisageJoue.cpp.

Commande : bash tools/histoires/visages.sh <id>          (VC_HISTOIRE=<id> ; VC_FORCE=1 pour tout refaire)
Rien n'est gardé dans Content : les objets de travail sont dans /Game/Tmp/Visages et effacés à la fin.
"""
import hashlib
import json
import os
import sys
import unreal

ID = os.environ["VC_HISTOIRE"]
FORCE = os.environ.get("VC_FORCE") == "1"
DOSSIER = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "VieuxCarre", "Data", "histoires", ID))
TMP = "/Game/Tmp/Visages"
SQUELETTE = "/Game/MetaHumans/Common/Face/Face_Archetype_Skeleton.Face_Archetype_Skeleton"
BRUT = os.path.normpath(os.path.join(DOSSIER, "../../../../..", "out", "visages", ID))
sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "histoires")))
import levres  # noqa: E402
lib = unreal.AnimationLibrary
outils = unreal.AssetToolsHelpers.get_asset_tools()


def log(*x):
    unreal.log_warning("[visages] " + " ".join(map(str, x)))


def sha(f):
    with open(f, "rb") as h:
        return hashlib.sha1(h.read()).hexdigest()[:12]


def importer(wav, nom):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = wav, TMP, nom
    t.automated, t.replace_existing, t.save = True, True, False
    outils.import_asset_tasks([t])
    return unreal.load_asset(f"{TMP}/{nom}")


def visage(son, nom):
    p = outils.create_asset(nom + "_perf", TMP, unreal.MetaHumanPerformance, unreal.MetaHumanPerformanceFactoryNew())
    p.set_editor_property("input_type", unreal.DataInputType.AUDIO)
    p.set_editor_property("audio", son)
    s = unreal.AudioDrivenAnimationSolveOverrides()
    s.mood, s.mood_intensity = unreal.AudioDrivenAnimationMood.AUTO_DETECT, 0.7
    p.set_editor_property("audio_driven_animation_solve_overrides", s)
    p.set_editor_property("audio_driven_animation_output_controls", unreal.AudioDrivenAnimationOutputControls.FULL_FACE)
    p.set_editor_property("head_movement_mode", unreal.PerformanceHeadMovementMode.DISABLED)      # la tête suit déjà le regard du jeu
    p.set_blocking_processing(True)
    e = p.start_pipeline()
    if e != unreal.StartPipelineErrorType.NONE:
        raise RuntimeError(f"calcul refusé : {e}")
    r = unreal.MetaHumanPerformanceExportAnimationSettings()
    r.show_export_dialog, r.package_path, r.asset_name = False, TMP, nom + "_anim"
    r.target_skeleton_or_skeletal_mesh = unreal.load_asset(SQUELETTE)
    r.enable_head_movement, r.export_range = False, unreal.PerformanceExportRange.PROCESSING_RANGE
    return unreal.MetaHumanPerformanceExportUtils.export_animation_sequence(p, r)


def courbes(anim, ips=30):
    n = max(2, int(round(anim.get_play_length() * ips)) + 1)
    out = {}
    for c in lib.get_animation_curve_names(anim, unreal.RawCurveTrackTypes.RCT_FLOAT):
        if not str(c).startswith("CTRL_expressions_") or "eyeLook" in str(c):        # le regard reste au jeu
            continue
        t, v = lib.get_float_keys(anim, c)
        if not len(v) or max(v) < .01:
            continue
        i, L = 0, []
        for k in range(n):
            x = k / ips
            while i < len(t) - 2 and t[i + 1] < x:
                i += 1
            if len(t) == 1:
                L.append(v[0])
            else:
                u = min(1.0, max(0.0, (x - t[i]) / max(1e-6, t[i + 1] - t[i])))
                L.append(v[i] + (v[i + 1] - v[i]) * u)
        out[str(c)] = [round(float(a), 3) for a in L]
    return out


prises = json.load(open(os.path.join(DOSSIER, "voix", "prises.json"), encoding="utf-8"))
sortie = os.path.join(DOSSIER, "visages")
os.makedirs(sortie, exist_ok=True)
os.makedirs(BRUT, exist_ok=True)
ACTEURS = json.load(open(os.path.join(DOSSIER, "histoire.json"), encoding="utf-8")).get("acteurs", {})
MH = {"joueur"} | {k for k, a in ACTEURS.items() if a.get("tete")}      # visage MetaHuman : toutes les courbes ; les autres : seize canaux
noms = set()
faits = rates = 0
for nom, d in sorted(prises.items()):
    wav, f = os.path.join(DOSSIER, "voix", nom + ".wav"), os.path.join(sortie, nom + ".json")
    if d.get("qui") in (None, "", "narrateur") or not os.path.exists(wav):
        continue
    e = sha(wav)
    deja = json.load(open(f, encoding="utf-8")) if os.path.exists(f) else {}
    if not FORCE and deja.get("voix") == e and (d["qui"] not in MH or "courbes" in deja):
        continue
    try:
        c = courbes(visage(importer(wav, nom), nom))
        if "CTRL_expressions_jawOpen" not in c:
            raise RuntimeError(f"la mâchoire ne bouge pas ({len(c)} courbes)")
        noms |= set(c)
        o = {"ips": 30, "voix": e, "courbes": c}
        if d["qui"] != "joueur":                                  # un passant n'a pas le visage MetaHuman : ses seize canaux à lui
            with open(os.path.join(BRUT, nom + ".json"), "w", encoding="utf-8") as h:
                json.dump(o, h, separators=(",", ":"))
            o = {"ips": 30, "voix": e, "canaux": levres.canaux(c)}
            if d["qui"] in MH:                                    # tête greffée (VCTete.cpp) ; les canaux servent encore si elle manque
                o["courbes"] = c
        with open(f, "w", encoding="utf-8") as h:
            json.dump(o, h, separators=(",", ":"))
        faits += 1
        log(nom, len(c), "courbes, mâchoire", max(c["CTRL_expressions_jawOpen"]))
    except Exception as x:                                       # une prise ratée n'arrête pas les autres
        rates += 1
        log("ÉCHEC", nom, x)
unreal.EditorAssetLibrary.delete_directory(TMP)
log("courbes employées :", " ".join(sorted(n.replace("CTRL_expressions_", "") for n in noms)))
log("terminé :", faits, "faits,", rates, "ratés")
