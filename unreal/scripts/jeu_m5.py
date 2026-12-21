"""Chantier M5 : bordures de trottoir, marches du portail de la cathédrale, pentes ; vérifié EN JEU (jeu dans l'éditeur, deux verrous).

    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen -DisablePlugins=VCReglages "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_m5.py"

1. Profil du sol (rayons vers le bas tous les 4 cm) sur l'axe du portail central, du trottoir du square Jackson au parvis de la cathédrale : on y
   trouve la bordure du square (descente vers la rue de Chartres), celle d'en face (montée) et les marches du portail ; `m5_profil.json`.
   Pentes : grille de rayons (tous les 2 m, 120 m autour du portail) ; inclinaison des surfaces où l'on marche ; `m5_pentes.json`.
2. Mouvements, chacun filmé deux fois (caméra fixe de profil, puis de face un peu de côté, placée là d'où des rayons voient tout le sol de la
   fenêtre ; une image toutes les 0,2 s tant que Camille est à moins de 2 m avant et 1,4 m après) : monter la bordure, la descendre, monter les
   marches, les descendre. Chaque prise est jouée par passe (VC_PASSES), les passes alternées prise par prise (l'éditeur ralentit au fil de la
   session) : `_avant` (pose des pieds et lissage de la caméra coupés par `bM5Coupe`), `_apres` (tout actif), `_pieds`, `_camera` (l'un seul).
   Un repos au début sur le trottoir plat sert d'étalon (hauteur des os `foot` et `ball` au-dessus du sol, pieds posés).
3. Trace à chaque image (`m5_trace<ETIQ>.json`) : capsule, caméra de jeu (`FollowCamera`, même quand la vue est ailleurs : son bras à retard
   tourne toujours), maillages, os des pieds, des genoux et du bassin de Camille, sol sous chaque os (rayons sur le décor statique et dynamique,
   pas sur les passants), variables de `ABP_Camille` (pose des pieds M5, si elles existent).
   Mesures (`m5_mesures<ETIQ>.json`) : par mouvement, pénétration la plus forte d'un pied dans le sol ou la marche, écart au sol d'un pied posé
   (médiane, max), saut de la caméra et de la capsule d'une image à l'autre, vitesse verticale de la caméra, flexion du genou.

Sorties dans VC_SORTIE (défaut out/vieux_carre/unreal/captures/m5_marches) : `m5_<mouvement>_<vue>_<i><ETIQ>.png`. Variables : VC_ETIQ (`_avant`,
`_apres`), VC_PASSES (défaut `_avant,_apres`), VC_PREMIER (60 s de shaders), VC_SEGMENTS (noms à garder), VC_SANS_IMAGES=1, VC_SANS_PENTES=1, VC_X (axe du profil, cm, 535).
L'analyse se relance hors d'Unreal : `python unreal/scripts/jeu_m5.py --analyse <m5_trace_apres.json>` (étalon repris de `m5_trace_avant.json`
s'il est à côté). Planches : `python unreal/scripts/planche_m5.py`.
"""
import json
import math
import os
import shutil
import statistics
import sys
import time
from pathlib import Path

ENV = os.environ
ETIQ = ENV.get("VC_ETIQ") or ""
# passes jouées dans la même session : `_avant` = pose des pieds et lissage de la caméra M5 coupés (variables bM5Coupe de ABP_Camille et de
# BP_Promeneur), `_apres` = actifs ; chaque passe a ses images, sa trace et ses mesures (suffixe = nom de la passe + VC_ETIQ)
PASSES = [x for x in (ENV.get("VC_PASSES") or "_avant,_apres").split(",") if x]
X0 = float(ENV.get("VC_X") or 535.0)              # axe du portail central (cathédrale : x = 485 cm), décalé de 50 cm (lampadaire déplacé, voir docs/UNREAL.md)
Y_SQUARE, Y_PORTAIL = 23000.0, 20300.0             # du trottoir du square (Y grand) au portail (Y petit) ; marcher vers la cathédrale = vers -Y
PAS_PROFIL = 4.0
PAS_IMG = 0.2
MOUVEMENTS = ("bordure_monte", "bordure_descend", "marches_monte", "marches_descend")


# ------------------------------------------------------------------ analyse (aussi hors d'Unreal)
def _med(v):
    return round(statistics.median(v), 1) if v else None


def _knee(l, c):
    """Angle du genou (degrés, 180 = jambe tendue) : cuisse, genou, cheville."""
    a, b, d = l.get("c_th" + c), l.get("c_ca" + c), l.get("c_f" + c)
    if not (a and b and d):
        return None
    u = [a[i] - b[i] for i in range(3)]
    v = [d[i] - b[i] for i in range(3)]
    nu, nv = math.sqrt(sum(x * x for x in u)), math.sqrt(sum(x * x for x in v))
    if nu < 1e-3 or nv < 1e-3:
        return None
    return math.degrees(math.acos(max(-1.0, min(1.0, sum(u[i] * v[i] for i in range(3)) / (nu * nv)))))


def etalon(tr):
    """Hauteur des os foot et ball au-dessus du sol au repos sur le trottoir plat (médiane des images, gauche et droite)."""
    rep = [l for l in tr if l["seg"] == "repos" and l.get("t_rel", 0) > 1.0]
    res = {}
    for c in ("l", "r"):
        for os_ in ("f", "b"):
            v = [l[f"c_{os_}{c}"][2] - l[f"g_{os_}{c}"] for l in rep if l.get(f"g_{os_}{c}") is not None]
            res[os_ + c] = round(statistics.median(v), 2) if v else (9.0 if os_ == "f" else 3.0)
    return res


def acoups(zs, demi=0.25):
    """Composante brusque d'une hauteur z(t) : écart à sa moyenne glissante sur ±`demi` s (cm). Une montée régulière (une rampe) donne 0 ;
    une capsule qui saute de marche en marche donne environ la moitié de la marche."""
    res = []
    for t, z in zs:
        v = [zz for tt, zz in zs if abs(tt - t) <= demi]
        if len(v) >= 3 and zs[0][0] + demi <= t <= zs[-1][0] - demi:
            res.append(abs(z - sum(v) / len(v)))
    return round(max(res), 1) if res else None


def analyse(tr, ref=None):
    """`ref` : hauteurs des os au repos à reprendre (celles de la passe `_avant`, pose des pieds coupée : la pose des pieds ne doit rien
    changer au repos sur sol plat, et si elle le fait, c'est une erreur qui doit se voir)."""
    res = {"etalon_cm": ref or etalon(tr), "etalon_de_la_passe": etalon(tr), "mouvements": {}}
    h0 = res["etalon_cm"]
    if len(tr) > 2:
        res["images_par_s"] = round((len(tr) - 1) / max(tr[-1]["t"] - tr[0]["t"], 1e-3), 1)
    par_seg = {}
    for l in tr:
        par_seg.setdefault(l["seg"], []).append(l)
    for nom, s in par_seg.items():
        if nom == "repos":
            continue
        w = [l for l in s if l.get("fen")]                 # fenêtre autour de l'arête (là où l'on filme), Camille en marche
        if len(w) < 3:
            continue
        r = {"images": len(w)}
        pen, flot, ecarts_poses = 0.0, [], []

        def ecart(l, c):
            """Écart au sol de la semelle (cm) : le plus bas de la cheville et de la pointe, chacun au-dessus du sol qui est sous lui, moins sa
            hauteur au repos sur sol plat ; < 0 : le pied entre dans le sol ou la marche."""
            v = [l[f"c_{o}{c}"][2] - l[f"g_{o}{c}"] - h0[o + c] for o in ("f", "b") if l.get(f"g_{o}{c}") is not None]
            return min(v) if v else None
        for c in ("l", "r"):
            for a, b in zip(w, w[1:]):
                dt = max(b["t"] - a["t"], 1e-3)
                e = ecart(b, c)
                if e is None:
                    continue
                pen = max(pen, -e)
                vf = math.dist(b[f"c_f{c}"], a[f"c_f{c}"]) / dt
                vb = math.dist(b[f"c_b{c}"], a[f"c_b{c}"]) / dt
                if vf < 20.0 and vb < 20.0:                  # pied posé : cheville et pointe immobiles
                    ecarts_poses.append(e)
                    if e > 0:
                        flot.append(e)
        r["penetration_max_cm"] = round(pen, 1)
        r["pied_pose_ecart_sol_cm"] = {"mediane": _med(ecarts_poses), "min": round(min(ecarts_poses), 1) if ecarts_poses else None,
                                       "max": round(max(ecarts_poses), 1) if ecarts_poses else None, "images": len(ecarts_poses),
                                       "flottement_max": round(max(flot), 1) if flot else 0.0,
                                       "part_a_plus_de_2cm": round(sum(1 for x in ecarts_poses if abs(x) > 2.0) / len(ecarts_poses), 2) if ecarts_poses else None}
        for cle, nomv in (("cam", "camera"), ("z", "capsule"), ("mz", "maillage"), ("c_pel", "bassin")):
            zs = [(l["t"], l[cle][2] if isinstance(l[cle], list) else l[cle]) for l in w if l.get(cle) is not None]
            if len(zs) > 2:
                sauts = [abs(b[1] - a[1]) for a, b in zip(zs, zs[1:])]
                # vitesse verticale sur des intervalles d'au moins 0,1 s (les images prises en rafale autour des captures sont regroupées)
                vit, i = [], 0
                for j in range(1, len(zs)):
                    if zs[j][0] - zs[i][0] >= 0.1:
                        vit.append(abs(zs[j][1] - zs[i][1]) / (zs[j][0] - zs[i][0]))
                        i = j
                r[nomv] = {"saut_max_par_image_cm": round(max(sauts), 1), "a_coup_cm": acoups(zs), "vitesse_verticale_max_cm_s": round(max(vit), 1) if vit else None,
                           "denivele_cm": round(zs[-1][1] - zs[0][1], 1)}
        gen = [180.0 - k for l in w for c in ("l", "r") for k in [_knee(l, c)] if k is not None]
        r["flexion_genou_max_deg"] = round(max(gen), 1) if gen else None
        r["animations"] = sorted({l.get("anim", "") for l in w if l.get("anim")})
        r["vitesse_min_cm_s"] = round(min(math.hypot(l["vx"], l["vy"]) for l in w), 0)
        res["mouvements"][nom] = r
    return res


if __name__ == "__main__" and "--analyse" in sys.argv:
    f = Path(sys.argv[sys.argv.index("--analyse") + 1])
    if "m5_trace" not in f.name:
        sys.exit("trace attendue : m5_trace<ETIQ>.json")
    ref = None                                         # étalon de la passe `_avant` de la même session, s'il y en a une
    fa = f.with_name(f.name.replace("_apres", "_avant"))
    if fa != f and fa.exists():
        ref = etalon(json.loads(fa.read_text(encoding="utf-8")))
    m = analyse(json.loads(f.read_text(encoding="utf-8")), ref)
    sortie = f.with_name(f.name.replace("m5_trace", "m5_mesures"))
    sortie.write_text(json.dumps(m, indent=1, ensure_ascii=False), encoding="utf-8")
    print(sortie)
    sys.exit(0)

# ------------------------------------------------------------------ jeu (dans Unreal)
import unreal  # noqa: E402

PROJET = Path(unreal.Paths.project_dir())
RACINE = PROJET.parent.parent
SORTIE = Path(ENV.get("VC_SORTIE") or RACINE / "out" / "vieux_carre" / "unreal" / "captures" / "m5_marches")
PREMIER = float(ENV.get("VC_PREMIER") or 60)
IMAGES = ENV.get("VC_SANS_IMAGES") != "1"
SHOTS = PROJET / "Saved" / "Screenshots" / "WindowsEditor"
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
SORTIE.mkdir(parents=True, exist_ok=True)
OBJETS = [unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY1, unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY2]   # WorldStatic, WorldDynamic (pas les passants)

etat = {"phase": "debut", "t": time.time(), "n": 0, "trace": [], "seg": 0, "t_seg": None, "caps": [], "faites": set(), "cam": None, "info": {}, "segments": []}


def log(*a):
    unreal.log_warning("[jeu_m5] " + " ".join(str(x) for x in a))


def monde():
    return UES.get_game_world()


def pion():
    w = monde()
    return unreal.GameplayStatics.get_player_pawn(w, 0) if w else None


def regle(p, nom, v):
    snake = "".join("_" + c.lower() if c.isupper() else c for c in nom).lstrip("_")
    for n in (nom, snake):
        try:
            p.set_editor_property(n, v)
            return True
        except Exception:
            pass
    log("variable non réglée :", nom)
    return False


def sol(x, y, z_haut, z_bas, ignorer=()):
    """Hauteur du sol (cm) sous (x, y) : premier objet statique ou dynamique touché entre z_haut et z_bas ; None sinon."""
    r = unreal.SystemLibrary.line_trace_single_for_objects(monde(), unreal.Vector(x, y, z_haut), unreal.Vector(x, y, z_bas), OBJETS, True, list(ignorer),
                                                           unreal.DrawDebugTrace.NONE, True)
    try:
        touche, hres = (r[0], r[1]) if isinstance(r, tuple) else (r is not None, r)
        if not touche:
            return None
        tu = hres.to_tuple()
        return tu[5].z, tu[7]
    except Exception:
        return None


def corps_camille(p):
    if "body" not in etat["info"]:
        body, acteur = None, None
        for cac in p.get_components_by_class(unreal.ChildActorComponent):
            a = cac.get_editor_property("child_actor")
            if a:
                for c in a.get_components_by_class(unreal.SkeletalMeshComponent):
                    if str(c.get_name()) == "Body":
                        body, acteur = c, a
        etat["info"]["body"] = body
        etat["info"]["acteur"] = acteur
        cams = [c for c in p.get_components_by_class(unreal.CameraComponent)]
        etat["info"]["cam_jeu"] = cams[0] if cams else None
        log("corps de Camille :", body, "caméra :", etat["info"]["cam_jeu"])
    return etat["info"]["body"]


def pt(v):
    return [round(v.x, 2), round(v.y, 2), round(v.z, 2)]


# ------------------------------------------------------------------ profil et pentes
def profil():
    pts = []
    y = Y_SQUARE
    while y >= Y_PORTAIL:
        h = sol(X0, y, 400.0, -200.0)
        pts.append([round(y, 1), None if h is None else round(h[0], 2)])
        y -= PAS_PROFIL
    aretes = []
    for (ya, za), (yb, zb) in zip(pts, pts[1:]):
        if za is not None and zb is not None and abs(zb - za) > 4.0 and abs(zb - za) < 40.0:
            aretes.append({"y": round((ya + yb) / 2, 1), "dz": round(zb - za, 1), "z_avant": za, "z_apres": zb})
    # regroupe les arêtes trop proches (un même ressaut vu sur deux pas)
    grp = []
    for a in aretes:
        if grp and abs(grp[-1]["y"] - a["y"]) < 2.5 * PAS_PROFIL and (grp[-1]["dz"] > 0) == (a["dz"] > 0):
            grp[-1]["dz"] = round(grp[-1]["dz"] + a["dz"], 1)
            grp[-1]["z_apres"] = a["z_apres"]
        else:
            grp.append(dict(a))
    (SORTIE / "m5_profil.json").write_text(json.dumps({"x": X0, "pas_cm": PAS_PROFIL, "aretes": grp, "points": pts}), encoding="utf-8")
    log("arêtes du profil (vers la cathédrale, -Y) :", json.dumps(grp))
    return grp, pts


def pentes():
    """Inclinaison du sol (degrés) sur une grille de 2 m, 120 m autour du portail ; seules les surfaces horizontales à moins de 25 degrés comptent (où l'on marche)."""
    res = []
    for i in range(-60, 61):
        for j in range(-60, 61):
            x, y = 485.0 + 200.0 * i, 21200.0 + 200.0 * j
            h = sol(x, y, 1500.0, -300.0)
            if h is None:
                continue
            n = h[1]
            inc = math.degrees(math.acos(max(-1.0, min(1.0, n.z))))
            if inc < 25.0 and h[0] < 150.0:               # pas les toits
                res.append([round(x), round(y), round(h[0], 1), round(inc, 2)])
    incl = sorted(r[3] for r in res)
    hist = {f"<{b}": sum(1 for v in incl if v < b) for b in (0.5, 1, 2, 3, 5, 8, 12, 25)}
    fortes = sorted([r for r in res if r[3] >= 3.0], key=lambda r: -r[3])[:40]
    out = {"points": len(res), "histogramme_cumule": hist, "plus_fortes": fortes, "mediane_deg": incl[len(incl) // 2] if incl else None}
    (SORTIE / "m5_pentes.json").write_text(json.dumps(out), encoding="utf-8")
    log("pentes :", json.dumps({k: out[k] for k in ("points", "histogramme_cumule", "mediane_deg")}), "plus fortes :", json.dumps(fortes[:8]))
    return out


def prepare_segments(grp, pts):
    """Arêtes vers -Y : la première qui descend = bord du square (4 cm seulement : la rue de Chartres est un parvis au niveau de la chaussée devant la
    cathédrale) ; la montée suivante = bordure du trottoir de la cathédrale (montée et descente) ; les montées suivantes, groupées = marches du portail."""
    desc = next((a for a in grp if a["dz"] < 0), None)
    if desc is None:
        raise RuntimeError("bordure du square introuvable : " + json.dumps(grp))
    montees = [a for a in grp if a["dz"] > 0 and a["y"] < desc["y"]]
    if len(montees) < 2:
        raise RuntimeError("montées introuvables : " + json.dumps(grp))
    bord = montees[0]
    marches = [montees[1]]
    for a in montees[2:]:
        if marches[-1]["y"] - a["y"] < 90.0:
            marches.append(a)
    zsol = {round(y, 1): z for y, z in pts}

    def z_a(y):
        return min(((abs(yy - y), z) for yy, z in pts if z is not None))[1]
    haut = marches[-1]["y"] - 30.0
    # longueur du palier en haut des marches (jusqu'au prochain ressaut ou mur)
    fin_palier = next((a["y"] for a in grp if a["y"] < marches[-1]["y"] - 5.0), Y_PORTAIL)
    palier = marches[-1]["y"] - fin_palier
    log("bordure du square y =", desc["y"], "bordure d'en face y =", bord["y"], "marches :", [m["y"] for m in marches], "palier", round(palier), "cm")
    AV, AR = -90.0, 90.0                                 # cap : vers la cathédrale (-Y), vers le square (+Y)
    segs = []
    # (nom, cap, départ y, centre y (arête ou milieu des marches), début de fenêtre y, fin de fenêtre y, durée)
    defs = [
        ("bordure_monte", AV, bord["y"] + 280.0, bord["y"], bord["y"] + 200.0, bord["y"] - 140.0, 5.0),
        # le trottoir de la cathédrale n'a que 2,2 m entre la bordure et la première marche : départ à 40 cm des marches, vers le square
        ("bordure_descend", AR, marches[0]["y"] + 40.0, bord["y"], marches[0]["y"] + 40.0, bord["y"] + 140.0, 4.5),
        ("marches_monte", AV, marches[0]["y"] + 280.0, (marches[0]["y"] + marches[-1]["y"]) / 2, marches[0]["y"] + 200.0, marches[-1]["y"] - 140.0, 7.0),
        ("marches_descend", AR, marches[-1]["y"] - min(160.0, max(60.0, palier - 50.0)), (marches[0]["y"] + marches[-1]["y"]) / 2,
         marches[-1]["y"] - 40.0, marches[0]["y"] + 140.0, 6.0),
    ]
    for nom, cap, y0, yc, ya, yb, duree in defs:
        if ENV.get("VC_SEGMENTS") and nom not in ENV["VC_SEGMENTS"].split(","):
            continue
        zc = max(z_a(yc - 20.0), z_a(yc + 20.0))
        n = max(2, int(abs(yb - ya) / 25.0))
        prof = [[ya + (yb - ya) * i / n, z_a(ya + (yb - ya) * i / n)] for i in range(n + 1)]   # sol de la fenêtre, pour placer la caméra
        for vue in ("profil", "face"):
            segs.append({"nom": f"{nom}_{vue}", "mouv": nom, "vue": vue, "cap": cap, "y0": y0, "z0": z_a(y0), "yc": yc, "zc": zc, "ya": ya, "yb": yb, "duree": duree, "prof": prof})
    etat["info"]["geom"] = {"bordure_square": desc, "bordure_cathedrale": bord, "marches": marches, "palier_cm": palier}
    base = [{"nom": "repos", "mouv": "repos", "vue": None, "cap": AV, "y0": desc["y"] + 300.0, "z0": z_a(desc["y"] + 300.0), "duree": 4.0}] + segs
    # passes alternées segment par segment : l'éditeur ralentit au fil de la session (8,5 images/s au début, 5 au bout de 15 min, vu le
    # 21/12, quel que soit le réglage) ; jouées l'une après l'autre, la seconde passe était mesurée à une cadence plus basse
    return [dict(sg, passe=ps) for sg in base for ps in PASSES]


# ------------------------------------------------------------------ trace
def lit_abp(body):
    out = {}
    ai = body.get_anim_instance() if body else None
    if ai is None:
        return out
    for cle, var in (("pg", "PiedG"), ("pd", "PiedD"), ("pb", "Bassin"), ("ag", "AlphaG"), ("ad", "AlphaD")):
        try:
            out[cle] = round(float(ai.get_editor_property(var)), 2)
        except Exception:
            pass
    tw = body.get_world_transform()
    for cle, var in (("eg", "EffG"), ("ed", "EffD")):                 # buts des pieds (espace composant -> monde)
        try:
            out[cle] = pt(tw.transform_location(ai.get_editor_property(var)))
        except Exception:
            pass
    return out


def enregistre(sg, t_rel, fen):
    p = pion()
    v, loc = p.get_velocity(), p.get_actor_location()
    l = {"t": round(unreal.GameplayStatics.get_time_seconds(monde()), 3), "t_rel": round(t_rel, 3), "seg": sg["nom"], "passe": sg["passe"], "fen": fen,
         "x": round(loc.x, 2), "y": round(loc.y, 2), "z": round(loc.z, 2), "vx": round(v.x, 2), "vy": round(v.y, 2)}
    mesh = p.get_editor_property("mesh")
    l["mz"] = round(mesh.get_world_location().z, 2)
    try:
        l["anim"] = str(mesh.get_anim_instance().get_editor_property("AnimChoisie").get_name())
    except Exception:
        pass
    cj = etat["info"].get("cam_jeu")
    if cj:
        l["cam"] = pt(cj.get_world_location())
    b = corps_camille(p)
    ign = [p] + ([etat["info"]["acteur"]] if etat["info"].get("acteur") else [])
    if b is not None:
        l["bz"] = round(b.get_world_location().z, 2)
        for nom, os_ in (("c_fl", "foot_l"), ("c_fr", "foot_r"), ("c_bl", "ball_l"), ("c_br", "ball_r"), ("c_pel", "pelvis"),
                         ("c_cal", "calf_l"), ("c_car", "calf_r"), ("c_thl", "thigh_l"), ("c_thr", "thigh_r")):
            l[nom] = pt(b.get_socket_location(os_))
        for nom in ("fl", "fr", "bl", "br"):
            q = l["c_" + nom]
            h = sol(q[0], q[1], q[2] + 45.0, q[2] - 80.0, ign)
            l["g_" + nom] = None if h is None else round(h[0], 2)
        l.update(lit_abp(b))
    etat["trace"].append(l)


def libre(a, b):
    """Vrai si rien de solide (décor, pas les passants) ne coupe le segment a-b ; Camille et le promeneur ignorés."""
    p = pion()
    ign = [p] + ([etat["info"]["acteur"]] if etat["info"].get("acteur") else [])
    r = unreal.SystemLibrary.line_trace_single_for_objects(monde(), a, b, OBJETS, True, ign, unreal.DrawDebugTrace.NONE, True)
    touche = r[0] if isinstance(r, tuple) else (r is not None)
    return not touche


def choisit_camera(sg):
    """Place de la caméra fixe : de profil (côté droit puis gauche, de 90 degrés à 30 degrés de l'axe de marche) ou de face (de 10 à 26 degrés de
    côté, puis dans l'axe) ; la première d'où l'on voit, sans obstacle, le centre et les deux bouts de la fenêtre à 10, 50 et 100 cm du sol,
    sinon celle d'où l'on en voit le plus. Les rayons sont tracés dans les deux sens (une caméra enfermée dans un pilier ne voit rien : un rayon
    qui part de l'intérieur d'un maillage ne le touche pas, celui qui y entre si)."""
    d = -1.0 if sg["cap"] < 0 else 1.0
    c = unreal.Vector(X0, sg["yc"], sg["zc"])
    # points serrés (tous les ~25 cm, 5 hauteurs) : les barreaux d'une grille, fins, laissent passer quelques rayons espacés
    cibles = [unreal.Vector(X0, y, z + h) for y, z in sg["prof"] for h in (5.0, 30.0, 60.0, 100.0, 140.0)]
    if sg["vue"] == "profil":
        essais = [(r, s * a) for r in (440.0, 520.0, 360.0, 600.0, 300.0, 240.0, 180.0)
                  for a in (90.0, 75.0, 105.0, 60.0, 120.0, 45.0, 135.0, 30.0, 150.0) for s in (1.0, -1.0)]
        h, hc, fov = 60.0, 50.0, 46.0
    else:
        # un peu de côté (elle passe à côté de la caméra au lieu de marcher droit dessus) et assez loin pour la garder en entier
        essais = [(r, a) for r in (620.0, 540.0, 700.0, 460.0) for a in (18.0, -18.0, 26.0, -26.0, 10.0, -10.0, 0.0)]
        h, hc, fov = 110.0, 50.0, 40.0
    meilleur = None
    for r, a in essais:
        # angle mesuré depuis l'axe de marche (vers l'avant), positif vers la droite de Camille
        th = math.radians(a)
        fx, fy = 0.0, d                                  # avant
        rx, ry = -d, 0.0                                 # droite (cap -90 : +X ; cap +90 : -X)
        pos = c + unreal.Vector((fx * math.cos(th) + rx * math.sin(th)) * r, (fy * math.cos(th) + ry * math.sin(th)) * r, h)
        vus = sum(1 for q in cibles if libre(pos, q) and libre(q, pos))
        if vus == len(cibles):
            return pos, c + unreal.Vector(0.0, 0.0, hc), fov, (r, a)
        if meilleur is None or vus > meilleur[0]:
            meilleur = (vus, pos, r, a)
    log("aucune place entièrement dégagée pour la caméra :", sg["nom"], "points vus :", meilleur[0], "sur", len(cibles))
    return meilleur[1], c + unreal.Vector(0.0, 0.0, hc), fov, (meilleur[2], meilleur[3])


def place_camera(sg):
    cam = etat["cam"]
    if "camera" not in sg:                              # même cadrage pour toutes les passes
        cams = etat["info"].setdefault("cams", {})
        if sg["nom"] not in cams:
            cams[sg["nom"]] = choisit_camera(sg)
            log("caméra", sg["nom"], "rayon, angle :", cams[sg["nom"]][3])
        sg["camera"] = cams[sg["nom"]]
    pos, cible, fov, _ = sg["camera"]
    cam.set_actor_location_and_rotation(pos, unreal.MathLibrary.find_look_at_rotation(pos, cible), False, True)
    cam.get_component_by_class(unreal.CameraComponent).set_editor_property("field_of_view", fov)


def capture(nom, passe):
    n = f"m5_{nom}{passe}{ETIQ}.png"
    f = SHOTS / n
    if f.exists():
        f.unlink()
    unreal.AutomationLibrary.take_high_res_screenshot(1600, 900, n)
    etat["caps"].append(n)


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


def tick_interne():
    e, now = etat, time.time()
    ph = e["phase"]
    if ph == "debut":
        cam = EAS.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(X0, 22300.0, 220.0), unreal.Rotator(0, 0, 0))
        cam.tags = ["VC_m5"]
        LES.editor_set_game_view(True)
        suite("shaders")
    elif ph == "shaders":
        if now - e["t"] > PREMIER:
            LES.editor_request_begin_play()
            suite("jeu")
    elif ph == "jeu":
        if monde() is not None and pion() is not None and now - e["t"] > 20:
            p = pion()
            p.set_actor_location_and_rotation(unreal.Vector(X0, 22600.0, 220.0), unreal.Rotator(0, 0, -90.0), False, True)
            for a in unreal.GameplayStatics.get_all_actors_of_class(monde(), unreal.CameraActor):
                if a.actor_has_tag("VC_m5"):
                    e["cam"] = a
            corps_camille(p)
            suite("chargement")
    elif ph == "chargement":
        if now - e["t"] > 40:
            grp, pts = profil()
            if ENV.get("VC_SANS_PENTES") != "1":
                pentes()
            e["segments"] = prepare_segments(grp, pts)
            e.update(phase="segment", debut_seg=True, t_seg=None)
    elif ph == "segment":
        p = pion()
        sg = e["segments"][e["seg"]]
        pc = unreal.GameplayStatics.get_player_controller(monde(), 0)
        if e.get("debut_seg"):
            e["debut_seg"] = False
            p.set_actor_location_and_rotation(unreal.Vector(X0, sg["y0"], sg["z0"] + 100.0), unreal.Rotator(0, 0, sg["cap"]), False, True)
            pc.set_control_rotation(unreal.Rotator(0, -8, sg["cap"]))
            for k in ("bCourse", "bLent", "bSprint"):
                regle(p, k, False)
            # `_avant` : tout coupé ; `_apres` : tout actif ; `_pieds` : pose des pieds seule ; `_camera` : lissage de la caméra seul
            ps = sg["passe"]
            regle(p, "bM5Coupe", ps in ("_avant", "_pieds"))
            b = corps_camille(p)
            if b is not None and b.get_anim_instance() is not None:
                regle(b.get_anim_instance(), "bM5Coupe", ps in ("_avant", "_camera"))
            if sg["vue"] and IMAGES:
                place_camera(sg)
                pc.set_view_target_with_blend(e["cam"], 0.0)
            else:
                pc.set_view_target_with_blend(p, 0.0)
            log("segment", sg["nom"])
        tj = unreal.GameplayStatics.get_time_seconds(monde())
        if e.get("tj_prec") == tj:
            return
        e["tj_prec"] = tj
        if e["t_seg"] is None:
            e["t_seg"] = tj
        t = tj - e["t_seg"]
        attente = 1.5                                    # chute après la téléportation, caméra recalée
        if sg["mouv"] != "repos" and t >= attente:
            p.add_movement_input(unreal.Vector(0.0, -1.0 if sg["cap"] < 0 else 1.0, 0.0), 1.0, False)
        fen = False
        if sg["mouv"] != "repos" and t >= attente:
            y = p.get_actor_location().y
            fen = (sg["ya"] >= y >= sg["yb"]) if sg["cap"] < 0 else (sg["ya"] <= y <= sg["yb"])
        enregistre(sg, t, fen)
        if fen and sg["vue"] and IMAGES:
            k = int((t - attente) / PAS_IMG)
            if k not in e["faites"]:
                e["faites"].add(k)
                capture(f"{sg['nom']}_{len(e['faites']) - 1:02d}", sg["passe"])
        if t >= sg["duree"] + attente:
            e["seg"] += 1
            if e["seg"] >= len(e["segments"]):
                suite("ecriture")
            else:
                e.update(t_seg=None, faites=set(), debut_seg=True)
    elif ph == "ecriture":
        if now - e["t"] > 6:
            suite("fin")
    elif ph == "fin":
        for n in e["caps"]:
            f = SHOTS / n
            if f.exists():
                shutil.copyfile(f, SORTIE / n)
            else:
                log("capture absente", n)
        ref = None
        for ps in PASSES:
            tr = [l for l in e["trace"] if l["passe"] == ps]
            (SORTIE / f"m5_trace{ps}{ETIQ}.json").write_text(json.dumps(tr), encoding="utf-8")
            try:
                mes = analyse(tr, ref)
                ref = ref or mes["etalon_cm"]
                mes["geometrie"] = e["info"].get("geom")
                mes["cameras"] = {sg["nom"]: sg["camera"][3] for sg in e["segments"] if sg.get("camera") and sg["passe"] == ps}
            except Exception as ex:
                mes = {"erreur_analyse": str(ex)[:300]}
            (SORTIE / f"m5_mesures{ps}{ETIQ}.json").write_text(json.dumps(mes, indent=1, ensure_ascii=False), encoding="utf-8")
            log("mesures", ps, ":", json.dumps(mes)[:2500])
        unreal.unregister_slate_post_tick_callback(handle)
        LES.editor_request_end_play()
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


handle = unreal.register_slate_post_tick_callback(tick)
