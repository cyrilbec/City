"""Intérieur de la cathédrale Saint-Louis dans Unreal : matériaux, maillages, acteurs, lumières, volume de post-traitement.

Étape `interieur` de importer.py (jouée après `foule` et `oiseaux`, rejouable) ; seule :
    VC_ETAPES=interieur  ou  UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=unreal/scripts/interieur.py -nullrhi -unattended
Entrée : out/vieux_carre/unreal_interieur/ (blender/export_unreal.py ... --interieur-seul : quatre FBX réunis, lampes, vues, matériaux).
Sous-étapes VC_INT=materiaux,meshes,placer,vitraux (défaut : les quatre ; VC_FORCE=1 réimporte les maillages et refait les textures) ;
`vitraux` seul (matériaux de fonction de lumière + projecteurs du soleil à travers les vitraux, voir vitraux.py) recrée les lumières sans refaire le reste.
VC_INT_FORCE=interieur_structure,... réimporte seulement ces maillages.
Réglages : VC_INTERIEUR (dossier d'export), VC_LUM_INT (intensité des lampes, 6), VC_EXPO_INT (exposition de la nef, 12,5), VC_TEMP_INT (4100 K), VC_VITRAUX (éclat des vitraux, 2,2).

Ce que ça fait :
  - matériaux `MI_Int_<matériau>` (dossier /Game/Ville/Materiaux) : réutilise M_Surface, M_Emissif et M_Vitrine ; `M_Vitrail` (nouveau maître : vitrail
    rétroéclairé, plombs sombres, éclat réduit la nuit par MPC_Ville.Nuit) ; les textures peintes (damier, voûte, fresques, drapeaux, tableau, vitraux)
    viennent de references/cathedrale_st_louis/modele/textures/ ;
  - maillages `/Game/Ville/Interieur/SM_interieur_<groupe>` (structure, bancs, lustres, statues), collision complexe du repli Nanite (100 % pour la
    structure et les bancs, 3 % pour statues et retables, aucune pour les lustres) ;
  - niveau : un acteur par groupe (dossier `Interieur`, chargé avec sa case, sans HLOD), 36 lampes (dossier `Interieur/Lumieres`), un volume de
    post-traitement `PP_Interieur` sur la nef (exposition manuelle plus haute que dehors ; ciel.bascule le gère, voir ciel.py).
"""
import json
import math
import os
import re
import sys
import time
from pathlib import Path

import unreal

T0 = time.time()
ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
RACINE = PROJET.parent.parent
EXPORT = Path(ENV.get("VC_INTERIEUR") or RACINE / "out" / "vieux_carre" / "unreal_interieur")
SOUS = [e for e in (ENV.get("VC_INT") or "materiaux,meshes,placer,vitraux").split(",") if e]
FORCE = ENV.get("VC_FORCE") == "1"
MESHES_FORCE = {m for m in (ENV.get("VC_INT_FORCE") or "").split(",") if m}      # réimporte seulement ces maillages (ex. interieur_structure), sans refaire les statues (2 M de triangles)
JEU = "/Game/Ville"
DOSSIER = f"{JEU}/Interieur"
MAT = f"{JEU}/Materiaux"
TEXD = f"{DOSSIER}/Textures"
TEXTURES = RACINE / "references" / "cathedrale_st_louis" / "modele" / "textures"
ASSETS_TEX = RACINE / "assets" / "textures"             # V8 : photos Poly Haven et marbres Megascans (licence Fab : importés dans le projet Unreal seulement, jamais copiés ailleurs)
ZIARAT = "megascans_ziarat_white_marble"
MARBRE = "megascans_white_marble"
LUM_INT = float(ENV.get("VC_LUM_INT") or 10.0)         # candelas par watt de Blender, multiplié par 1/(4 pi^2) : voir lampes()
EXPO_INT = float(ENV.get("VC_EXPO_INT") or 12.5)       # exposition manuelle de la nef (dehors : 10,6 ; ici plus haut = plus clair ; 10 donnait une nef sombre et orangée, 12,5 : blancs et ors lumineux comme les photos)
TEMP_INT = float(ENV.get("VC_TEMP_INT") or 4100)         # balance des blancs de la nef (dehors 7000 K) ; plus bas = plus bleu (5600 laissait la nef trop orangée ; 5000 : colonne B/R 0,48 contre 0,57 sur la photo ; 4100 : 0,57)
VITRAUX = float(ENV.get("VC_VITRAUX") or 2.2)
ETIQUETTE = "LumiereInterieur"
# Nuit (V4b) : les lampes de la nef n'ont pas de jour/nuit propre ; une fonction de lumière (M_LF_NuitInt, lit MPC_Ville.Nuit : marche aussi dans le .exe, sans Blueprint)
# les ramène la nuit à ces fractions de leur intensité du jour : lustres (bougies seules, sans le plafonnier de rattrapage), plafonniers des galeries (le jour qui entre
# par les fenêtres : presque éteints), projecteurs du retable et de la chaire (accents, gardés).
NUIT_LUSTRE = float(ENV.get("VC_NUIT_LUSTRE") or 0.15)
NUIT_PLAFONNIER = float(ENV.get("VC_NUIT_PLAFONNIER") or 0.02)
NUIT_PROJECTEUR = float(ENV.get("VC_NUIT_PROJECTEUR") or 0.5)
NUIT_SANS = ENV.get("VC_NUIT_SANS") == "1"          # essai : pas de fonction de lumière nocturne

AT = unreal.AssetToolsHelpers.get_asset_tools()
EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def log(*a):
    print(f"[interieur {time.time() - T0:6.1f}s]", *a, flush=True)
    unreal.log("[interieur] " + " ".join(str(x) for x in a))


def rgb(r, g, b):
    return unreal.Color(r=int(r), g=int(g), b=int(b), a=255)


def lit_json(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def _outils():
    """materiaux_ue et graphe_mat (importés ici : ils demandent le chemin des scripts)."""
    sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
    import importlib
    import graphe_mat
    import materiaux_ue
    importlib.reload(graphe_mat)
    importlib.reload(materiaux_ue)
    return graphe_mat, materiaux_ue


# ------------------------------------------------------------------ matériaux
def S(rgb_, rug, metal=0.0, var=0.0, ech=1.5, **kw):
    """Matière sans photo : couleur, rugosité, métal, nuances (M_Surface). Couleurs de references/.../build_coque.py."""
    return ("surface", dict(Couleur=tuple(rgb_), Rugosite=rug, Metal=metal, Variation=var, EchelleVariation=ech, **kw))


def table_interieur():
    T = {}
    T["M_mur_creme"] = S((0.70, 0.64, 0.52), 0.85, var=0.10, ech=1.2)       # V4 : mur du chœur et des fonds
    T["M_mur_galerie"] = S((0.44, 0.415, 0.355), 0.85, var=0.08, ech=1.2)  # V4b (20/12) : murs au niveau des galeries (séparés de M_mur_jaune dans build_coque.py) : 1,0 à 1,2 fois la colonne sur les photos, B/R 1,05 fois celui de la colonne ; ils reçoivent plus de lumière que la colonne (plafonniers tout près : 0,62/0,59/0,51 donnait encore 1,23 fois), M_mur_jaune (0,92/0,66/0,24) donnait 1,19 et un jaune soutenu
    T["M_mur_jaune"] = S((0.92, 0.66, 0.24), 0.85, var=0.10, ech=1.2)       # V4 : bas-côtés plus ocre par rapport aux colonnes (photo : mur/colonne 0,94/0,85/0,61)
    T["M_marbre_blanc"] = S((0.64, 0.616, 0.58), 0.35, var=0.14, ech=2.0)    # V4b : colonnes (0,80/0,77/0,68 donnait 1,10 fois la colonne de la photo en luminance sRGB, 1,2 sur le rouge) : albédo x 0,8
    T["M_stuc_voute"] = S((0.86, 0.80, 0.66), 0.7)
    T["M_bois_peint"] = S((0.72, 0.63, 0.49), 0.6)       # V4 : planchers et bandeaux des galeries, plus sombres que les colonnes comme sur la photo (0,85 brûlait)
    T["M_balustre_blanc"] = S((0.85, 0.80, 0.68), 0.5, var=0.05, ech=2.0)       # V4 : liserés, parapets et chambranles : au ton des colonnes (0,90/0,88/0,82 brûlait)
    T["M_tapis_rouge"] = S((0.38, 0.03, 0.04), 0.95, var=0.1, ech=8.0)
    T["M_stuc_dore"] = S((0.95, 0.72, 0.36), 0.28, 1.0, var=0.1, ech=4.0)
    T["M_orgue_facade"] = S((0.88, 0.83, 0.66), 0.6)
    T["M_tuyaux_etain"] = S((0.80, 0.79, 0.76), 0.22, 1.0)
    T["M_plafond_galerie"] = S((0.88, 0.87, 0.84), 0.8)
    T["M_entablement"] = S((0.74, 0.60, 0.44), 0.6, var=0.05, ech=2.0)    # V4 : bandeau des galeries (la grande bande vue de la porte, repérée en peignant les matériaux de couleurs vives) : 1,18/1,30/1,46 de la colonne en jeu, 1,04 à 1,2 sur la photo
    T["M_retable_creme"] = S((0.86, 0.80, 0.64), 0.45)
    T["M_laiton"] = S((0.92, 0.72, 0.42), 0.22, 1.0)
    T["M_laiton_patine"] = S((0.20, 0.15, 0.08), 0.55, 1.0)
    T["M_bougie"] = S((0.93, 0.91, 0.85), 0.4)
    T["M_cire_bleue"] = S((0.01, 0.055, 0.40), 0.32, var=0.05, ech=30.0)     # cierge votif bleu cobalt au fond du godet transparent (photos *Votive_Candles*)
    T["M_bois_banc"] = S((0.029, 0.0115, 0.0033), 0.30, var=0.30, ech=25.0)  # V4b : brun-rouge sombre et verni ; 0,072/0,027/0,008 donnait encore flanc 124,50,21 et dos 110,40,15 en jeu contre 68,35,13 et 49,12,5 sur la photo
    T["M_acajou"] = S((0.15, 0.05, 0.03), 0.25, var=0.25, ech=6.0)
    T["M_lambris_gris"] = S((0.55, 0.58, 0.53), 0.6)
    T["M_marbre_gris"] = S((0.32, 0.33, 0.33), 0.25, var=0.15, ech=3.0)
    T["M_marbre_statue"] = S((0.86, 0.82, 0.74), 0.3, var=0.06, ech=3.0)
    T["M_marbre_autel"] = S((0.84, 0.80, 0.74), 0.15, var=0.08, ech=3.0)
    T["M_nappe_blanche"] = S((0.90, 0.90, 0.88), 0.8)
    T["M_moulure_ocre"] = S((0.70, 0.60, 0.42), 0.6)
    T["M_nuee_gris_bleu"] = S((0.74, 0.76, 0.78), 0.8)
    T["M_velours_creme"] = S((0.82, 0.74, 0.55), 0.9)
    T["M_moquette_bleue"] = S((0.16, 0.22, 0.38), 0.95, var=0.08, ech=8.0)
    T["M_moquette_bordeaux"] = S((0.30, 0.04, 0.06), 0.95, var=0.08, ech=8.0)
    T["M_fond_bleu_niche"] = S((0.55, 0.70, 0.82), 0.7)
    T["M_armure_argent"] = S((0.66, 0.65, 0.62), 0.38, 1.0, var=0.08, ech=6.0)
    T["M_or_statue"] = S((0.80, 0.58, 0.27), 0.36, 1.0, var=0.08, ech=6.0)
    T["M_peint_rouge"] = S((0.50, 0.07, 0.05), 0.75)
    T["M_peint_bleu"] = S((0.10, 0.20, 0.45), 0.75)
    T["M_peint_vert"] = S((0.17, 0.36, 0.24), 0.75)
    T["M_peint_brun"] = S((0.30, 0.19, 0.11), 0.8)
    T["M_peint_rose"] = S((0.58, 0.38, 0.34), 0.75)
    T["M_peint_blanc"] = S((0.84, 0.82, 0.76), 0.75)
    T["M_carnation"] = S((0.68, 0.54, 0.44), 0.65)
    T["M_metal_sombre"] = S((0.05, 0.05, 0.05), 0.4, 1.0)
    T["M_defaut_interieur"] = S((0.6, 0.58, 0.52), 0.7)
    # V8 (20/12) : matières à photo ; chacune garde l'entrée calculée ci-dessus comme repli si le dossier de assets/textures manque. La photo ne fait que moduler la couleur
    # calibrée (TintMode 1 : photo / sa moyenne x Couleur) : l'étalonnage sur les photos de la nef ne bouge pas, on y gagne grain, veines et rugosité.
    def phot(dossier, C, R, N, taille, repli, **p):
        return ("tex", dict(dossier=dossier, C=C, R=R, N=N, taille=taille, repli=repli, **p))
    T["M_bois_banc"] = phot("dark_wood", "diff.jpg", "rough.jpg", "nor.jpg", 1.0, T["M_bois_banc"], Couleur=(0.032, 0.0105, 0.003), Rugosite=0.30, Variation=0.15, EchelleVariation=25.0)
    T["M_acajou"] = phot("lacquered_cherry_wood", "diff.jpg", "rough.jpg", "nor.jpg", 1.0, T["M_acajou"], Couleur=(0.15, 0.05, 0.03), Rugosite=0.25, Variation=0.15, EchelleVariation=6.0)
    T["M_marbre_blanc"] = phot(ZIARAT, "Ziarat_White_Marble_tgzkdehv_8K_BaseColor.jpg", "Ziarat_White_Marble_tgzkdehv_8K_Roughness.jpg", "Ziarat_White_Marble_tgzkdehv_8K_Normal.jpg", 2.0,
                               T["M_marbre_blanc"], Couleur=(0.634, 0.617, 0.593), Rugosite=0.30, Variation=0.04, EchelleVariation=2.0, Relief=0.27, UseTex=0.3)    # 21/12 : crème presque uni : UseTex 0,3 = 30 % du contraste de la photo (alb = 1 + UseTex x (photo/moyenne - 1)) et de sa normale (0,27 x 0,3 = 0,08), même luminance, B/R 0,935 contre 0,906
    T["M_marbre_autel"] = phot(MARBRE, "White_Marble_qkrl1kp0_4K_BaseColor.jpg", "White_Marble_qkrl1kp0_4K_Roughness.jpg", "White_Marble_qkrl1kp0_4K_Normal.jpg", 0.5,
                               T["M_marbre_autel"], Couleur=(0.84, 0.80, 0.74), Rugosite=0.15, Variation=0.04, EchelleVariation=3.0)
    # lumières : toujours allumées (jour comme nuit) ; la fenêtre haute (ciel couvert) s'éteint la nuit
    T["M_ampoule_flamme"] = ("emissif", dict(Couleur=(1.0, 0.78, 0.5), EmCouleur=(1.0, 0.7, 0.4), EmJour=6.0, EmNuit=6.0, Rugosite=0.3))
    T["M_flamme_cierge"] = ("cierge", dict(Couleur=(1.0, 0.62, 0.25), EmCouleur=(1.0, 0.5, 0.15), EmJour=8.0, EmNuit=8.0, Rugosite=0.3))
    T["M_vitre_claire"] = ("emissif", dict(Couleur=(0.05, 0.05, 0.05), EmCouleur=(0.74, 0.80, 0.90), EmJour=1.4, EmNuit=0.04, Rugosite=0.2))
    # verres
    T["M_cristal"] = ("vitrine", dict(Couleur=(0.95, 0.95, 0.95), Opacite=1.0, OpaciteMin=0.3, Rugosite=0.02))
    T["M_verre_godet"] = ("vitrine", dict(Couleur=(0.05, 0.055, 0.06), Opacite=1.0, OpaciteMin=0.05, Rugosite=0.03))     # moulures (21/12) : godets des cierges votifs incolores (correction de l'utilisateur : « les godets sont transparents »), léger reflet de Fresnel, aucune teinte
    T["M_verre_bleu"] = ("vitrine", dict(Couleur=(0.04, 0.14, 0.62), Opacite=1.0, OpaciteMin=0.28, Rugosite=0.05))     # V4b : godets de cierges à parois minces, bleu translucide (OpaciteMin 0,7 faisait des blocs opaques)
    # peintures et vitraux : images de references/.../textures (UV du maillage, une répétition = l'image)
    T["M_sol_damier"] = ("photo", dict(C="damier_couleur.png", R="damier_rugosite.png", N="damier_normale.png"))
    T["M_voute_peinte"] = ("photo", dict(C="voute_peinte.png", Rugosite=0.75))
    T["M_fresque_arc"] = ("photo", dict(C="fresque_arc.png", Rugosite=0.8))
    T["M_fresque_orgue"] = ("photo", dict(C="fresque_orgue.png", Rugosite=0.8))
    T["M_drapeaux"] = ("photo", dict(C="drapeaux_atlas.png", Rugosite=0.85))
    T["M_tableau_bvm"] = ("photo", dict(C="tableau_bvm.png", Rugosite=0.6))
    # vitraux : 5 photos de l'utilisateur redressées (modele/vitraux_photos.py), normales ou en miroir, pour les bas-côtés (`lat`), + verre pâle des galeries et 3 petits vitraux bleus
    for k in ["vitrail_bleu_1", "vitrail_bleu_2", "vitrail_bleu_3"] + ["vitrail_galerie_1", "vitrail_galerie_2"] + [f"vitrail_p{n}{m}_lat" for n in range(1, 6) for m in ("", "m")]:
        T["M_" + k] = ("vitrail", dict(C=k + ".png"))
    return T


def maitre_vitrail(mu, gm, tb):
    """Vitrail rétroéclairé : image à canal alpha (alpha 0 = plomb, sombre), émission = couleur x éclat, réduite la nuit (MPC_Ville.Nuit)."""
    m = mu.nouveau("M_Vitrail")
    g = gm.Graphe(m)
    t = g.tex("TexC", tb, "color", uv=g.uv())
    a = gm.X(g, t.e, "A")
    nuit = g.mpc(f"{MAT}/MPC_Ville", "Nuit")
    force = g.lerp(g.sp("EmJour", 2.2, "Emission"), g.sp("EmNuit", 0.25, "Emission"), nuit)
    g.sortie("emis", t * a * force)
    g.sortie("base", g.lerp((0.01, 0.01, 0.01), t * 0.05, a))
    g.sortie("rug", 0.2)
    g.sortie("metal", 0.0)
    mu.fin(m)
    return m


def maitre_cierge(mu, gm):
    """Flamme de cierge qui scintille : comme M_Emissif (jour/nuit par MPC_Ville.Nuit) mais l'émission est modulée dans le temps
    par trois sinus de fréquences différentes, déphasés d'après la position (chaque flamme a son rythme). Moyenne 1 : l'éclat moyen ne change pas."""
    m = mu.nouveau("M_Cierge")
    g = gm.Graphe(m)
    nuit = g.mpc(f"{MAT}/MPC_Ville", "Nuit")
    force = g.lerp(g.sp("EmJour", 0.0, "Emission"), g.sp("EmNuit", 0.0, "Emission"), nuit) * mu.EM_UNITE
    t = gm.X(g, g.n("Time"))
    ph = g.dot(g.poswm(), (0.45, 0.31, 0.2))
    vac = 1.0 + 0.16 * g.sin(t * 9.1 + ph) + 0.11 * g.sin(t * 15.7 + ph * 2.3) + 0.07 * g.sin(t * 3.3 + ph * 0.7)
    g.sortie("emis", g.vp("EmCouleur", (1, 1, 1), "Emission") * force * vac)
    g.sortie("base", (0.02, 0.02, 0.02))
    g.sortie("rug", g.sp("Rugosite", 0.3, "Aspect"))
    g.sortie("metal", 0.0)
    mu.fin(m)
    return m


def maitre_nuit_lf(mu, gm):
    """Fonction de lumière qui baisse la lampe la nuit : coefficient 1 le jour, `Facteur` quand MPC_Ville.Nuit vaut 1."""
    m = mu.nouveau("M_LF_NuitInt", deux_faces=False, material_domain=unreal.MaterialDomain.MD_LIGHT_FUNCTION, force_compatible_with_light_function_atlas=True)
    g = gm.Graphe(m)
    nuit = g.mpc(f"{MAT}/MPC_Ville", "Nuit")
    k = g.lerp(g.sp("Jour", 1.0, "Nuit"), g.sp("Facteur", 0.4, "Nuit"), nuit)
    g.sortie("emis", g.vp("Un", (1.0, 1.0, 1.0), "Nuit") * k)
    mu.fin(m)
    return m


def etape_materiaux(man):
    gm, mu = _outils()
    EAL.make_directory(MAT)
    EAL.make_directory(TEXD)
    del gm.ECHECS[:]
    tb, tm, tn = mu.textures_defaut()
    maitres = {k: unreal.load_asset(f"{MAT}/{k}") for k in ("M_Surface", "M_Emissif", "M_Vitrine")}
    if not all(maitres.values()):
        raise RuntimeError("maîtres de matériaux absents : lancer d'abord l'étape `materiaux` de importer.py")
    maitres["M_Vitrail"] = maitre_vitrail(mu, gm, tb)
    maitres["M_Cierge"] = maitre_cierge(mu, gm)
    lf = maitre_nuit_lf(mu, gm)
    for nom, f in (("lustre", NUIT_LUSTRE), ("plafonnier", NUIT_PLAFONNIER), ("projecteur", NUIT_PROJECTEUR)):
        mu.instance(f"MI_LF_NuitInt_{nom}", lf, {"Facteur": f}, {})
    for e in gm.ECHECS:
        log("ATTENTION :", e)
    T = table_interieur()
    corr, nb = {}, 0
    for nom, d in man["materiaux"].items():
        if nom not in T:
            log("matériau sans réglage (gris par défaut) :", nom)
        genre, p = T.get(nom) or T["M_defaut_interieur"]
        tex = {}
        nom_mi = "MI_Int_" + d["slot"]
        if genre == "tex" and not (ASSETS_TEX / p["dossier"] / p["C"]).exists():
            genre, p = p["repli"]
        if genre == "tex":
            maitre = "M_Surface"
            params = {**mu.DEFAUT_SURFACE, "UseTex": 1.0, "TintMode": 1.0, "Echelle": 1.0 / p["taille"], **{k: v for k, v in p.items() if k in ("Couleur", "Rugosite", "Variation", "EchelleVariation", "Metal", "Relief", "UseTex")}}
            src = ASSETS_TEX / p["dossier"]
            pref = "T_Int_" + p["dossier"]
            tex["TexC"] = mu.importe(src / p["C"], TEXD, pref + "_C", FORCE, **mu.REGL_COULEUR)
            tex["TexR"] = mu.importe(src / p["R"], TEXD, pref + "_R", FORCE, **mu.REGL_MASQUE)
            tex["TexN"] = mu.importe(src / p["N"], TEXD, pref + "_N", FORCE, **mu.REGL_NORMALE)
        elif genre == "surface":
            maitre, params = "M_Surface", {**mu.DEFAUT_SURFACE, **p}
        elif genre == "emissif":
            maitre, params = "M_Emissif", {**mu.DEFAUT_EMISSIF, **p}
        elif genre == "cierge":
            maitre, params = "M_Cierge", {**mu.DEFAUT_EMISSIF, **p}
        elif genre == "vitrine":
            maitre, params = "M_Vitrine", {**mu.DEFAUT_VITRINE, **p}
        elif genre == "photo":
            maitre = "M_Surface"
            params = {**mu.DEFAUT_SURFACE, "UseTex": 1.0, "TintMode": 0.0, "Couleur": (1, 1, 1), "Echelle": 1.0, "Rugosite": p.get("Rugosite", 0.7)}
            pref = Path(p["C"]).stem
            tex["TexC"] = mu.importe(TEXTURES / p["C"], TEXD, f"T_{pref}_C", FORCE, **mu.REGL_COULEUR)
            if "R" in p:
                tex["TexR"] = mu.importe(TEXTURES / p["R"], TEXD, f"T_{Path(p['R']).stem}_R", FORCE, **mu.REGL_MASQUE)
            if "N" in p:
                tex["TexN"] = mu.importe(TEXTURES / p["N"], TEXD, f"T_{Path(p['N']).stem}_N", FORCE, **mu.REGL_NORMALE)
        else:                                               # vitrail
            maitre, params = "M_Vitrail", {"EmJour": VITRAUX, "EmNuit": 0.06}
            tex["TexC"] = mu.importe(TEXTURES / p["C"], TEXD, f"T_{Path(p['C']).stem}", FORCE, **mu.REGL_COULEUR)
        chemin = mu.instance(nom_mi, maitres[maitre], params, tex)
        corr[nom] = {"asset": chemin + "." + nom_mi, "slot": d["slot"], "maitre": maitre}
        nb += 1
    (PROJET / "Data").mkdir(exist_ok=True)
    (PROJET / "Data" / "correspondance_interieur.json").write_text(json.dumps(corr, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    log("matériaux de l'intérieur :", nb, "instances")
    try:                                                    # fonctions de lumière des projecteurs de vitraux (vitraux.py)
        import importlib
        import vitraux
        importlib.reload(vitraux)
        vitraux.etape_materiaux(mu, gm)
    except Exception as e:
        log("ATTENTION : fonctions de lumière des vitraux :", str(e)[:120])


# ------------------------------------------------------------------ maillages
def options_fbx():
    ui = unreal.FbxImportUI()
    for k, v in (("import_mesh", True), ("import_textures", False), ("import_materials", False), ("import_as_skeletal", False),
                 ("import_animations", False), ("automated_import_should_detect_type", False)):
        ui.set_editor_property(k, v)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH)
    regle_import_statique(ui.static_mesh_import_data)
    return ui


def regle_import_statique(sm):
    """Mêmes réglages que `importer.regle_import_statique` (copie : importer.py lance main() à l'import, on ne peut pas l'importer)."""
    for k, v in (("build_nanite", True), ("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE), ("generate_lightmap_u_vs", False),
                 ("auto_generate_collision", False), ("combine_meshes", True), ("convert_scene", True), ("convert_scene_unit", True),
                 ("force_front_x_axis", False), ("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS),
                 ("remove_degenerates", True), ("build_reversed_index_buffer", False), ("import_uniform_scale", 1.0)):
        sm.set_editor_property(k, v)


def import_fbx_propre(chemin):
    """Avant de réimporter un maillage en place (V12, copie de `importer.import_fbx_propre`) : lui remet des options d'import FBX
    « couleurs de sommet : Replace ». Sur un asset existant, Unreal 5.9 ne lit pas `AssetImportTask.options` mais les options mémorisées dans
    l'asset (`asset_import_data`), qui passent à « couleurs : Ignore » au 2e réimport. Rend vrai si l'asset a été corrigé."""
    mesh = unreal.load_asset(chemin)
    if mesh is None:
        return False
    ai = mesh.get_editor_property("asset_import_data")
    if isinstance(ai, unreal.FbxStaticMeshImportData) and ai.get_editor_property("vertex_color_import_option") == unreal.VertexColorImportOption.REPLACE:
        return False
    neuf = unreal.new_object(unreal.FbxStaticMeshImportData, outer=mesh)
    regle_import_statique(neuf)
    for i, fichier in enumerate(ai.extract_filenames() if ai else []):   # le fichier source : sans lui le réimport attend qu'on lui désigne un fichier
        neuf.scripted_add_filename(fichier, i, "")
    mesh.set_editor_property("asset_import_data", neuf)
    return True


def norm(s):
    return "".join(ch for ch in str(s).lower() if ch.isalnum())


SANS_NANITE = ("lustres",)   # bras en laiton de 2,4 cm : Nanite les efface à distance (19/12 : bougies flottant sans bras)


def reglages(mesh, collision, pct, nom=""):
    ns = mesh.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", not any(k in nom for k in SANS_NANITE))
    ns.set_editor_property("position_precision", 6)           # parois de 1 à 5 cm, vitraux et plaques : voir « Pièges » de docs/UNREAL.md
    if collision != "aucune":
        try:
            ns.set_editor_property("fallback_target", unreal.NaniteFallbackTarget.PERCENT_TRIANGLES)
            ns.set_editor_property("fallback_percent_triangles", pct)
        except Exception as e:
            log("repli Nanite non réglé :", e)
    mesh.set_editor_property("nanite_settings", ns)
    bs = mesh.get_editor_property("body_setup")
    if bs:
        bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE if collision != "aucune" else unreal.CollisionTraceFlag.CTF_USE_DEFAULT)


def etape_meshes(man):
    corr = lit_json(PROJET / "Data" / "correspondance_interieur.json")
    par_slot = {}
    for nom, f in corr.items():
        par_slot[f["slot"]] = f["asset"]
        par_slot[norm(f["slot"])] = f["asset"]
    EAL.make_directory(f"{DOSSIER}/Meshes")
    for nom, info in man["meshes"].items():
        chemin = f"{DOSSIER}/Meshes/SM_{info['safe']}"
        if FORCE or nom in MESHES_FORCE or not EAL.does_asset_exist(chemin):
            if nom in MESHES_FORCE and EAL.does_asset_exist(chemin):       # repartir d'un maillage neuf : sinon les anciens emplacements de matériaux restent
                log("  suppression de l'ancien", nom, EAL.delete_asset(chemin))
            if EAL.does_asset_exist(chemin) and import_fbx_propre(chemin):       # réimport en place : options mémorisées remises à FBX / Replace (V12)
                log("  options d'import remises à FBX/Replace :", nom)
            t = unreal.AssetImportTask()
            t.filename = str(EXPORT / info["fbx"])
            t.destination_path = f"{DOSSIER}/Meshes"
            t.destination_name = "SM_" + info["safe"]
            t.automated, t.save, t.replace_existing, t.replace_existing_settings = True, False, True, True
            t.factory = unreal.FbxFactory()
            t.options = options_fbx()                                          # une instance par tâche : celle d'un asset existant remplace sinon celle du lot
            t0 = time.time()
            AT.import_asset_tasks([t])
            log("  import", nom, f"{time.time() - t0:.0f} s")
        mesh = unreal.load_asset(chemin)
        if not isinstance(mesh, unreal.StaticMesh):
            log("ÉCHEC d'import :", nom)
            continue
        reglages(mesh, info["collision"], info["repli_nanite"], nom)
        manque = []
        for i, st in enumerate(mesh.get_editor_property("static_materials")):
            slot = str(st.material_slot_name)
            a = par_slot.get(slot) or par_slot.get(norm(slot))
            mi = unreal.load_asset(a) if a else None
            if mi:
                mesh.set_material(i, mi)
            else:
                manque.append(slot)
        EAL.save_loaded_asset(mesh)
        log(nom, ":", len(mesh.get_editor_property("static_materials")), "emplacements ; sans matériau connu :", manque)
        unreal.SystemLibrary.collect_garbage()


# ------------------------------------------------------------------ niveau
def supprime_ancien():
    """Retire du niveau les acteurs d'une précédente passe (dossier Interieur)."""
    lb = unreal.WorldPartitionBlueprintLibrary
    cibles = [d.guid for d in lb.get_actor_descs() if str(d.folder_path).startswith("Interieur")]
    if cibles:
        lb.load_actors(cibles)
    n = 0
    for a in EAS.get_all_level_actors():
        if str(a.get_folder_path()).startswith("Interieur"):
            EAS.destroy_actor(a)
            n += 1
    return n


def spawn(cls, loc, rot=None, label=None, dossier="Interieur"):
    a = EAS.spawn_actor_from_class(cls, loc, rot or unreal.Rotator(0, 0, 0))
    if label:
        a.set_actor_label(label)
    a.set_folder_path(dossier)
    return a


def lampes(man):
    """36 lampes du .blend (lustres, plafonniers, projecteurs). Watts de Blender -> candelas : P / (4 pi^2) pour un point, fois `LUM_INT` (l'exposition
    de la nef est plus haute que celle de la place, et Lumen ajoute l'éclairage indirect de Cycles). Lustres et projecteurs font des ombres,
    les plafonniers non (capsules de 3,5 m)."""
    n = 0
    for L in man["lumieres"]:
        x, y, z = L["lieu_cm"]
        cd = L["watts"] / (4 * math.pi ** 2) * LUM_INT
        col = L["couleur"]
        if L["type"] == "SPOT":
            a = spawn(unreal.SpotLight, unreal.Vector(x, y, z), unreal.Rotator(0, L["visee_deg"]["pitch"], L["visee_deg"]["yaw"]), L["nom"], "Interieur/Lumieres")
            c = a.get_component_by_class(unreal.SpotLightComponent)
            c.set_editor_property("outer_cone_angle", L["angle_deg"] / 2)
            c.set_editor_property("inner_cone_angle", L["angle_deg"] / 2 * (1 - L["fondu"]))
            c.set_editor_property("attenuation_radius", 3500.0)
            c.set_editor_property("cast_shadows", True)
        else:
            a = spawn(unreal.PointLight, unreal.Vector(x, y, z), unreal.Rotator(0, 0, 90), L["nom"], "Interieur/Lumieres")
            c = a.get_component_by_class(unreal.PointLightComponent)
            c.set_editor_property("attenuation_radius", 2200.0 if "lustre" in L["nom"] else 1400.0)
            c.set_editor_property("cast_shadows", "lustre" in L["nom"])
            if L["type"] == "AREA":
                c.set_editor_property("source_length", L["taille_cm"][1])
                c.set_editor_property("source_radius", 10.0)
            else:
                c.set_editor_property("source_radius", max(L["rayon_cm"], 20.0))
        c.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        c.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
        c.set_editor_property("intensity", cd)
        c.set_editor_property("light_color", rgb(255 * col[0], 255 * col[1], 255 * col[2]))
        c.set_editor_property("use_inverse_squared_falloff", True)
        genre = "projecteur" if L["type"] == "SPOT" else ("plafonnier" if "plafonnier" in L["nom"] else "lustre")
        lf = None if NUIT_SANS else unreal.load_asset(f"{MAT}/MI_LF_NuitInt_{genre}")
        if lf:
            c.set_editor_property("light_function_material", lf)
            c.set_editor_property("light_function_fade_distance", 100000.0)
        a.tags = [unreal.Name(ETIQUETTE)]
        n += 1
    return n


def volume_post(man):
    """Volume borné sur la nef : exposition manuelle de la nef (`auto_exposure_bias` est une compensation : plus haut = plus clair ; mesuré : 7,9 plus sombre que 8,6). Priorité 1 :
    il l'emporte sur le volume global ; fondu de 2 m autour du volume (porte)."""
    (x0, y0, z0), (x1, y1, z1) = man["boite_m"]
    ya, yb = sorted((-100 * y0, -100 * y1))
    centre = unreal.Vector(100 * (x0 + x1) / 2, (ya + yb) / 2, 100 * (z0 + z1) / 2)
    taille = unreal.Vector(100 * (x1 - x0), yb - ya, 100 * (z1 - z0))
    a = spawn(unreal.PostProcessVolume, centre, None, "PP_Interieur", "Interieur")
    a.set_actor_scale3d(unreal.Vector(taille.x / 200.0, taille.y / 200.0, taille.z / 200.0))
    a.set_editor_property("unbound", False)
    a.set_editor_property("priority", 1.0)
    a.set_editor_property("blend_radius", 200.0)
    a.set_editor_property("blend_weight", 1.0)
    a.set_editor_property("is_spatially_loaded", False)
    s = a.get_editor_property("settings")
    for k, v in (("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL), ("auto_exposure_bias", EXPO_INT), ("white_temp", TEMP_INT)):
        for nom, val in ((f"override_{k}", True), (k, v)):
            s.set_editor_property(nom, val)
    a.set_editor_property("settings", s)
    return a, centre, taille


def etape_placer(man):
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not les.load_level(f"{JEU}/L_VieuxCarre"):
        raise RuntimeError("niveau introuvable : lancer d'abord l'étape niveau de importer.py")
    log("acteurs de l'intérieur retirés :", supprime_ancien())
    for nom, info in man["meshes"].items():
        mesh = unreal.load_asset(f"{DOSSIER}/Meshes/SM_{info['safe']}")
        if not mesh:
            log("maillage absent :", nom)
            continue
        a = spawn(unreal.StaticMeshActor, unreal.Vector(0, 0, 0), None, nom)       # sommets déjà en coordonnées de la ville
        comp = a.get_component_by_class(unreal.StaticMeshComponent)
        comp.set_static_mesh(mesh)
        comp.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
        comp.set_collision_profile_name("NoCollision" if info["collision"] == "aucune" else "BlockAll")
        try:
            a.set_editor_property("hlod_layer", None)          # hors HLOD : invisible de loin, et les HLOD de la ville restent valides
        except Exception as e:
            log("hlod_layer non réglé :", str(e)[:60])
    log("lampes :", lampes(man))
    try:
        import importlib
        if str(RACINE / "unreal" / "scripts") not in sys.path:
            sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
        import vitraux
        importlib.reload(vitraux)
        log("projecteurs de vitraux :", vitraux.lumieres(spawn))
    except Exception as e:
        log("ATTENTION : projecteurs de vitraux :", str(e)[:120])
    pp, c, t = volume_post(man)
    log("volume de post-traitement : centre", c, "taille (cm)", t, "; exposition", EXPO_INT)
    les.save_current_level()
    log("niveau enregistré")


def etape_vitraux(man):
    """Soleil à travers les vitraux : `M_LF_Vitrail` et ses instances, puis un projecteur par vitrail exposé (dossier Interieur/Vitraux ; voir vitraux.py)."""
    gm, mu = _outils()
    import importlib
    import vitraux
    importlib.reload(vitraux)
    vitraux.etape_materiaux(mu, gm)
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not les.load_level(f"{JEU}/L_VieuxCarre"):
        raise RuntimeError("niveau introuvable : lancer d'abord l'étape niveau de importer.py")
    lb = unreal.WorldPartitionBlueprintLibrary
    cibles = [d.guid for d in lb.get_actor_descs() if str(d.folder_path).startswith("Interieur/Vitraux")]
    if cibles:
        lb.load_actors(cibles)
    n = 0
    for a in EAS.get_all_level_actors():
        if str(a.get_folder_path()).startswith("Interieur/Vitraux"):
            EAS.destroy_actor(a)
            n += 1
    log("projecteurs de vitraux retirés :", n)
    log("projecteurs de vitraux :", vitraux.lumieres(spawn))
    les.save_current_level()
    log("niveau enregistré")


def main():
    log("export :", EXPORT, "; sous-étapes :", SOUS)
    if not (EXPORT / "manifest.json").exists():
        log("pas d'export de l'intérieur (blender/export_unreal.py ... --interieur-seul) : étape sautée")
        return
    man = lit_json(EXPORT / "manifest.json")
    if "materiaux" in SOUS:
        etape_materiaux(man)
    if "meshes" in SOUS:
        etape_meshes(man)
    if "placer" in SOUS:
        etape_placer(man)
    elif "vitraux" in SOUS:
        etape_vitraux(man)
    log("terminé")


if __name__ == "__main__":
    main()
