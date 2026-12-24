"""Oiseaux animés (voir docs/UNREAL.md, « Oiseaux »).

Étape « oiseaux » de importer.py (jouée après `foule`) ; peut aussi se lancer seule (sans interface) :
    UnrealEditor-Cmd.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject -run=pythonscript
        -script=E:/Cities/CityGame/unreal/scripts/oiseaux.py -nullrhi -unattended -nosplash -stdout

Sous-étapes (variable VC_OISEAUX, séparées par des virgules, défaut : toutes) :
    assets   /Game/Oiseaux : matériaux maîtres M_OiseauSol (picorage et hochement de tête par décalage des sommets) et M_OiseauVol
             (battement d'ailes ; en option, orbite complète d'un oiseau autour de son point d'instance), leurs instances, et le Blueprint BP_Pigeon ;
             les maillages de vol (vol0, vol1, mouette0, mouette1) passent hors Nanite (390 triangles : le décalage des sommets y est sûr) ;
    placer   dans le niveau : retire les pigeons figés (acteurs M_pigeon<n>__<i>_<j>) et pose à leur place un BP_Pigeon par pigeon ;
             les groupes en vol (M_vol*, M_mouette*) restent en place, mais reçoivent le matériau qui les fait tourner et battre des ailes.
Matériaux et trajets : VCOiseaux.cpp (greffon VCFoule) conduit pigeons et groupes en vol d'après Data/oiseaux.json (vols_oiseaux.py) et donne aux matériaux
la phase et l'ampleur des ailes, les pas et le picorage ; sans lui (vc.oiseaux 0, éditeur), les matériaux gardent leur mouvement d'après l'heure.
Un changement de VERSION refait les matériaux en place, sans VC_FORCE et sans toucher au niveau (VC_OISEAUX=assets suffit).
Réglages : VC_EXPORT (dossier de l'export Blender), VC_FORCE (1 : refaire matériaux et Blueprint), VC_GRAINE (défaut 11).
Tout est rejouable : les acteurs du dossier « Oiseaux » du niveau sont supprimés puis recréés.
"""
import json
import math
import os
import random
import re
import struct
import sys
import time
from array import array
from pathlib import Path

import unreal

ENV = os.environ
T0 = time.time()
PROJET = Path(unreal.Paths.project_dir())
RACINE = PROJET.parent.parent
EXPORT = Path(ENV.get("VC_EXPORT") or RACINE / "out" / "vieux_carre" / "unreal")
SOUS = [e for e in (ENV.get("VC_OISEAUX") or "assets,placer").split(",") if e]
FORCE = ENV.get("VC_FORCE") == "1"
GRAINE = int(ENV.get("VC_GRAINE") or 11)
O = "/Game/Oiseaux"
JEU = "/Game/Ville"
AT = unreal.AssetToolsHelpers.get_asset_tools()
EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
L = unreal.BlueprintEditorLibrary
V2 = unreal.Vector2D
FIGES = re.compile(r"^M_pigeon\d__")
VOLS = re.compile(r"^M_(vol0|vol1|mouette0|mouette1)__")
MESH_VOL = ("vol0", "vol1", "mouette0", "mouette1")
VERSION = "2"                                                       # à augmenter quand un graphe de matériau change
AMP_PIGEON = {"pigeon0": 1.0, "pigeon1": 0.35, "pigeon2": 1.0}      # amplitude du picorage (pigeon1 a déjà la tête basse)
ROUGH = {"plumage": 0.6, "clothc": 0.85, "glossc": 0.32}            # rugosité des trois emplacements des maillages d'oiseaux

# réglages du comportement des pigeons (cm, s)
RAYON_FUITE = 380.0     # le promeneur à moins de 3,8 m : le pigeon s'envole
DUREE_VOL = 5.0         # durée du vol vers l'autre point d'atterrissage
HAUT_VOL = 450.0        # hauteur de l'arc de vol
PAS_SAUT = 22.0         # longueur d'un petit saut
HAUT_SAUT = 6.0         # hauteur d'un petit saut


def log(*a):
    print(f"[oiseaux {time.time() - T0:7.1f}s]", *a, flush=True)
    unreal.log_warning("[oiseaux] " + " ".join(str(x) for x in a))             # (les messages de niveau « log » n'apparaissent pas dans la sortie)


def lit_json(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def ue_vec(x, y, z):
    return unreal.Vector(100.0 * x, -100.0 * y, 100.0 * z)


# ------------------------------------------------------------------ matériaux
HLSL_SOL = """
float guide = step(0.99, C0);                                                             // conduit par VCOiseaux : C0 1 + picorage, C1 marche, C2 pas faits, C3 propre à l'oiseau
float2 g = floor(O.xy / 6.0);
float Ph = guide > 0.5 ? C3 : frac(sin(dot(g, float2(12.9898, 78.233))) * 43758.5453);    // (la position change quand il marche : pas de hachage dans ce cas)
float c1 = T * (0.28 + 0.12 * frac(Ph * 3.7)) + Ph;
float env = smoothstep(0.25, 0.55, sin(6.2832 * c1) * 0.5 + 0.5);                       // picore par séries, puis relève la tête
float walk = guide * C1;
if (guide > 0.5) env = max(0.0, C0 - 1.0) * smoothstep(0.15, 0.45, sin(6.2832 * c1) * 0.5 + 0.5);
float pk = pow(saturate(sin(6.2832 * (T * (2.3 + 0.9 * frac(Ph * 5.1)) + Ph * 9.0)) * 0.5 + 0.5), 2.0);
float th = env * pk * Amp * 0.62;                                                         // angle du cou (rad)
float2 piv = float2(1.0, 13.0);                                                           // épaule : y vers l'avant, z en cm
float2 d = PL.yz - piv;
float cth = cos(th), sth = sin(th);
float2 r = float2(d.x * cth + d.y * sth, d.y * cth - d.x * sth);
float w = smoothstep(1.0, 11.0, d.x);                                                     // seule l'avant du corps (cou, tête) bascule
float3 p = PL;
p.yz = lerp(PL.yz, piv + r, w);
float pas = frac(C2);                                                                     // tête immobile les deux tiers du pas, puis bond en avant
float av = pas < 0.66 ? lerp(1.9, -1.9, pas / 0.66) : lerp(-1.9, 1.9, smoothstep(0.66, 1.0, pas));
float repos = guide > 0.5 ? 0.0 : (1.0 - env) * sin(6.2832 * (T * 1.15 + Ph * 3.0)) * 1.2;
p.y += w * lerp(repos, av, walk);
return p;
"""

HLSL_VOL = """
float r = Rn;
float s = frac(r * 13.7) < 0.5 ? 1.0 : -1.0;
float R = 700.0 + 1100.0 * frac(r * 5.31);
float om = s * (650.0 + 350.0 * frac(r * 3.17)) / R;
float a = om * T + 6.2832 * frac(r * 9.73);
float h0 = atan2(F0.y, F0.x);
float d = (a + s * 1.5708 - h0) * Orb;                                                    // cap : tangent au cercle
float cd = cos(d), sd = sin(d);
float3 p = float3(PL.x * cd - PL.y * sd, PL.x * sd + PL.y * cd, PL.z);
float fq = 2.4 + 0.7 * frac(r * 2.9);
float2 K = I0 > 0.5 ? float2(I0, I1) : float2(C0, C1);                                     // VCOiseaux : 1 + ampleur, phase (copies : I ; pigeon seul : C)
float amp = K.x > 0.5 ? K.x - 1.0 : 1.0;
float ph = 6.2832 * (K.x > 0.5 ? K.y : fq * T + frac(r * 17.3));
float bout = saturate(abs(PL.x) / 45.0);
p.z += amp * sin(ph - 0.7 * bout) * abs(PL.x) * 0.55;                                     // battement : plus ample au bout des ailes, qui suit avec un peu de retard
p.z += amp * ((0.5 + 0.5 * sin(ph)) * abs(PL.x) * 0.12 - 0.04 * PL.y * sin(ph + 1.2));
p.z += (1.0 - amp) * abs(PL.x) * 0.10;                                                    // plané : ailes un peu relevées
return p;
"""

HLSL_ORBITE = """
float r = Rn;
float s = frac(r * 13.7) < 0.5 ? 1.0 : -1.0;
float R = 700.0 + 1100.0 * frac(r * 5.31);
float om = s * (650.0 + 350.0 * frac(r * 3.17)) / R;
float a = om * T + 6.2832 * frac(r * 9.73);
return float3(R * cos(a), R * sin(a), 90.0 * sin(0.45 * T + r * 40.0)) * Orb;
"""


def regle(e, **props):
    for k, v in props.items():
        e.set_editor_property(k, v)


def nouveau_materiau(nom):
    """Matériau vide à remplir, ou None s'il est à jour. Un ancien est vidé et refait en place : ses instances et le niveau gardent leurs références."""
    chemin = f"{O}/{nom}"
    if EAL.does_asset_exist(chemin):
        m = unreal.load_asset(chemin)
        if not FORCE and str(EAL.get_metadata_tag(m, "vc_version")) == VERSION:
            return None
        MEL.delete_all_material_expressions(m)
        log("matériau refait en place :", nom)
        return m
    EAL.make_directory(O)
    return AT.create_asset(nom, O, unreal.Material, unreal.MaterialFactoryNew())


def maitre(nom, vol):
    """M_OiseauSol ou M_OiseauVol : couleur de sommet (Col), double face, décalage des sommets calculé en espace de l'instance."""
    m = nouveau_materiau(nom)
    if m is None:
        return unreal.load_asset(f"{O}/{nom}")

    def n(cls, x, y, **p):
        e = MEL.create_material_expression(m, cls, x, y)
        regle(e, **p)
        return e

    def lie(a, sa, b, eb):
        MEL.connect_material_expressions(a, sa, b, eb)

    def custom(desc, code, entrees, x, y):
        c = n(unreal.MaterialExpressionCustom, x, y, description=desc, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3, code=code)
        liste = []
        for nom_ in entrees:
            ci = unreal.CustomInput()
            ci.set_editor_property("input_name", nom_)
            liste.append(ci)
        c.set_editor_property("inputs", liste)
        return c
    P = unreal.MaterialPositionTransformSource
    regle(m, two_sided=True, used_with_instanced_static_meshes=True, used_with_nanite=True)
    try:
        m.set_editor_property("max_world_position_offset_displacement", 3500.0 if vol else 80.0)
    except Exception as e:
        log("déplacement maximal non réglé :", e)
    vc = n(unreal.MaterialExpressionVertexColor, -900, -200)
    MEL.connect_material_property(vc, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    ru = n(unreal.MaterialExpressionScalarParameter, -900, -100, parameter_name="Rugosite", default_value=0.6)
    MEL.connect_material_property(ru, "", unreal.MaterialProperty.MP_ROUGHNESS)
    def donnee(k):
        """Valeur k posée sur le composant par VCOiseaux (0 si elle ne l'est pas)."""
        return n(unreal.MaterialExpressionScalarParameter, -1300, 200 + 90 * k, parameter_name=f"Oiseau{k}", default_value=0.0, use_custom_primitive_data=True, primitive_data_index=k)
    t = n(unreal.MaterialExpressionTime, -1100, 200)
    wp = n(unreal.MaterialExpressionWorldPosition, -1100, 350)
    pl = n(unreal.MaterialExpressionTransformPosition, -900, 350, transform_source_type=P.TRANSFORMPOSSOURCE_WORLD, transform_type=P.TRANSFORMPOSSOURCE_INSTANCE)
    lie(wp, "", pl, "")
    if vol:
        rn = n(unreal.MaterialExpressionPerInstanceRandom, -1100, 500)
        orb = n(unreal.MaterialExpressionScalarParameter, -1100, 600, parameter_name="Orbite", default_value=1.0)
        v0 = n(unreal.MaterialExpressionConstant3Vector, -1100, 700, constant=unreal.LinearColor(0.0, 1.0, 0.0, 0.0))
        tf = n(unreal.MaterialExpressionTransform, -900, 700, transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE,
               transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
        lie(v0, "", tf, "")
        i0, i1 = (n(unreal.MaterialExpressionPerInstanceCustomData, -1300, 500 + 90 * k, data_index=k, const_default_value=0.0) for k in (0, 1))
        a = custom("Vol", HLSL_VOL, ("T", "PL", "F0", "Rn", "Orb", "I0", "I1", "C0", "C1"), -600, 300)
        for src, nom_ in ((t, "T"), (pl, "PL"), (tf, "F0"), (rn, "Rn"), (orb, "Orb"), (i0, "I0"), (i1, "I1"), (donnee(0), "C0"), (donnee(1), "C1")):
            lie(src, "", a, nom_)
        b = custom("Orbite", HLSL_ORBITE, ("T", "Rn", "Orb"), -600, 650)
        for src, nom_ in ((t, "T"), (rn, "Rn"), (orb, "Orb")):
            lie(src, "", b, nom_)
        nw = n(unreal.MaterialExpressionTransformPosition, -350, 300, transform_source_type=P.TRANSFORMPOSSOURCE_INSTANCE, transform_type=P.TRANSFORMPOSSOURCE_WORLD)
        lie(a, "", nw, "")
        somme = n(unreal.MaterialExpressionAdd, -150, 400)
        lie(nw, "", somme, "A")
        lie(b, "", somme, "B")
        fin = n(unreal.MaterialExpressionSubtract, 50, 400)
        lie(somme, "", fin, "A")
        lie(wp, "", fin, "B")
    else:
        ob = n(unreal.MaterialExpressionObjectPositionWS, -1100, 500)
        amp = n(unreal.MaterialExpressionScalarParameter, -1100, 600, parameter_name="Amp", default_value=1.0)
        a = custom("Picorage", HLSL_SOL, ("T", "PL", "O", "Amp", "C0", "C1", "C2", "C3"), -600, 300)
        for src, nom_ in ((t, "T"), (pl, "PL"), (ob, "O"), (amp, "Amp"), *((donnee(k), f"C{k}") for k in range(4))):
            lie(src, "", a, nom_)
        nw = n(unreal.MaterialExpressionTransformPosition, -350, 300, transform_source_type=P.TRANSFORMPOSSOURCE_INSTANCE, transform_type=P.TRANSFORMPOSSOURCE_WORLD)
        lie(a, "", nw, "")
        fin = n(unreal.MaterialExpressionSubtract, -150, 400)
        lie(nw, "", fin, "A")
        lie(wp, "", fin, "B")
    MEL.connect_material_property(fin, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    try:
        MEL.recompile_material(m)
    except RuntimeError as e:
        log("matériau non compilé (", str(e)[:60], ")")
    EAL.set_metadata_tag(m, "vc_version", VERSION)
    EAL.save_loaded_asset(m)
    return m


def instance(nom, parent, params):
    chemin = f"{O}/{nom}"
    if EAL.does_asset_exist(chemin):
        if not FORCE:
            return unreal.load_asset(chemin)
        EAL.delete_asset(chemin)
    mi = AT.create_asset(nom, O, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, parent)
    for k, v in params.items():
        MEL.set_material_instance_scalar_parameter_value(mi, k, v)
    EAL.save_loaded_asset(mi)
    return mi


def borne_wpo(mis, cm=60.0):
    """Pigeon animé : sans orbite, ses sommets ne bougent que du battement d'ailes. Sans cette borne propre, il hérite des 35 m du maître
    (groupes en orbite) : ses bornes couvrent des centaines de pages d'ombres virtuelles et la file de marquage non Nanite déborde."""
    for mi in mis:
        o = mi.get_editor_property("base_property_overrides")
        o.set_editor_property("override_max_world_position_offset_displacement", True)
        o.set_editor_property("max_world_position_offset_displacement", cm)
        mi.set_editor_property("base_property_overrides", o)
        MEL.update_material_instance(mi)
        EAL.save_loaded_asset(mi)


def materiaux():
    """-> {"sol": {emplacement: MI}, "solbas": idem (picorage réduit), "vol": {...} (orbite), "volpl": {...} (battement seul)}"""
    ms, mv = maitre("M_OiseauSol", False), maitre("M_OiseauVol", True)
    res = {}
    for jeu, par, params in (("sol", ms, {"Amp": 1.0}), ("solbas", ms, {"Amp": AMP_PIGEON["pigeon1"]}), ("vol", mv, {"Orbite": 1.0}), ("volpl", mv, {"Orbite": 0.0})):
        res[jeu] = {s: instance(f"MI_Oiseau_{jeu}_{s}", par, dict(params, Rugosite=ROUGH[s])) for s in ROUGH}
    borne_wpo(res["volpl"].values())
    return res


def affecte(comp, mesh, jeu):
    """Applique à chaque emplacement du maillage la version du jeu de matériaux (par nom d'emplacement)."""
    mats = []
    for sm in mesh.get_editor_property("static_materials"):
        nom = str(sm.get_editor_property("material_slot_name"))
        mats.append(jeu.get(nom) or jeu["plumage"])
    comp.set_editor_property("override_materials", mats)


# ------------------------------------------------------------------ maillages de vol hors Nanite
def maillages_vol():
    for nom in MESH_VOL:
        mesh = unreal.load_asset(f"{JEU}/Modules/SM_{nom}")
        if not mesh:
            log("maillage absent :", nom)
            continue
        ns = mesh.get_editor_property("nanite_settings")
        if ns.get_editor_property("enabled"):
            ns.set_editor_property("enabled", False)
            mesh.set_editor_property("nanite_settings", ns)
            EAL.save_loaded_asset(mesh)
            log("hors Nanite :", nom)


# ------------------------------------------------------------------ Blueprint du pigeon
def est_entree(pin):
    return "INPUT" in str(pin.get_pin_direction()).upper()


class Graphe:
    """Construction du graphe d'événements : noeuds par référence, broches par nom (copie réduite de foule.py)."""

    def __init__(self, bp):
        self.bp = bp
        self.g = L.find_event_graph(bp)
        self.x = 0
        self.dernier = None

    def noeud(self, ref):
        self.x += 120
        pos = V2(self.x, 0)
        nd = L.create_entry_point(self.g, ref, pos) if ref.startswith("entry ") else L.create_node_from_reference(self.g, ref, pos)
        if nd is None:
            raise RuntimeError("noeud non créé : " + ref)
        return nd

    def broche(self, nd, nom, sortie):
        for p in L.list_all_pins(nd):
            if str(p.get_pin_name()) == nom and sortie != est_entree(p):
                return p
        raise KeyError(f"broche {nom} absente de {L.get_node_reference(nd)} : {[str(p.get_pin_name()) for p in L.list_all_pins(nd)]}")

    def f(_g, ref, **entrees):
        """Noeud pur ou d'action : chaque entrée est une constante ou une sortie (noeud, "broche") ; rend (noeud, "ReturnValue")."""
        nd = _g.noeud(ref)
        for k, v in entrees.items():
            if isinstance(v, tuple):
                if not _g.broche(v[0], v[1], True).try_create_connection(_g.broche(nd, k, False)):
                    raise RuntimeError(f"connexion impossible : {L.get_node_reference(v[0])}.{v[1]} -> {ref}.{k}")
            else:
                _g.broche(nd, k, False).set_pin_value(str(v))
        return nd, "ReturnValue"

    def act(_g, ref, **entrees):
        """Noeud d'action : enchaîné après le précédent."""
        nd, _ = _g.f(ref, **entrees)
        if _g.dernier is not None:
            if not _g.broche(_g.dernier, "then", True).try_create_connection(_g.broche(nd, "execute", False)):
                raise RuntimeError("exécution non reliée : " + ref)
        _g.dernier = nd
        return nd

    def var(self, nom):
        nd = self.noeud("self." + nom)
        return nd, nom

    def set(self, nom, valeur):
        return self.act("set self." + nom, **{nom: valeur})


def sous():
    return unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)


def ajoute_composants(bp, defs):
    ss = sous()
    hs = {"racine": ss.k2_gather_subobject_data_for_blueprint(bp)[0]}
    lib = unreal.SubobjectDataBlueprintFunctionLibrary
    res = {}
    for nom, cls, parent, props in defs:
        pr = unreal.AddNewSubobjectParams(parent_handle=hs[parent or "racine"], new_class=cls, blueprint_context=bp)
        h, err = ss.add_new_subobject(pr)
        ss.rename_subobject(h, nom)
        hs[nom] = h
        obj = lib.get_object_for_blueprint(lib.get_data(h), bp)
        for k, v in props.items():
            try:
                if k == "_collision":
                    obj.set_collision_enabled(v)
                else:
                    obj.set_editor_property(k, v)
            except Exception as e:
                log("propriété ignorée", nom, k, str(e)[:80])
        res[nom] = obj
    return res


def variable(bp, nom, genre):
    t = L.get_struct_type(unreal.Vector.static_struct()) if genre == "vector" else L.get_basic_type_by_name(genre)
    if not L.add_member_variable(bp, nom, t):
        log("variable non créée :", nom)
    L.set_blueprint_variable_instance_editable(bp, nom, True)


def graphe_pigeon(bp):
    """Ancienne conduite (vc.natif 0, ou vc.oiseaux 0 : même calcul dans VCNatif.cpp) ; en jeu, VCOiseaux.cpp la remplace. Tick, sans branchement (tout est sélection) : le pigeon reste à `Home`, fait un petit saut à chaque période (aller, puis retour en se
    retournant) ; si le promeneur passe à moins de RAYON_FUITE, il vole pendant DUREE_VOL s vers `Autre` (arc, maillage ailes ouvertes), s'y pose
    et son ancien point devient son prochain `Autre`. Le picorage et le battement d'ailes sont dans les matériaux."""
    G = Graphe(bp)
    tick = G.noeud("entry self.ReceiveTick")
    G.dernier = tick
    K = "KismetMathLibrary."
    t = G.f("GameplayStatics.GetTimeSeconds")
    etat, home, autre, dep, t0 = G.var("Etat"), G.var("Home"), G.var("Autre"), G.var("Dep"), G.var("T0")
    fuite_v, att_v = G.var("Fuite"), G.var("Atterri")

    def op(nom, a, b, genre="DoubleDouble"):
        return G.f(f"{K}{nom}_{genre}", A=a, B=b)

    def sel(genre, a, b, pick):                     # pick vrai -> a
        return G.f(f"{K}Select{genre}", A=a, B=b, bPickA=pick)

    # ---- décisions (d'après l'état d'avant) : Fuite, Atterri
    pion = G.f("GameplayStatics.GetPlayerPawn", PlayerIndex=0)
    ppos = G.f("self.K2_GetActorLocation")
    G.broche(pion[0], "ReturnValue", True).try_create_connection(G.broche(ppos[0], "self", False))
    dist = G.f(K + "Vector_Distance2D", V1=ppos, V2=home)
    proche = G.f(K + "Less_DoubleDouble", A=dist, B=RAYON_FUITE)
    au_sol = G.f(K + "Less_DoubleDouble", A=etat, B=0.5)
    G.set("Fuite", G.f(K + "BooleanAND", A=proche, B=au_sol))
    ecoule = op("Subtract", t, t0)
    fini = G.f(K + "GreaterEqual_DoubleDouble", A=ecoule, B=DUREE_VOL)
    en_vol = G.f(K + "Greater_DoubleDouble", A=etat, B=0.5)
    G.set("Atterri", G.f(K + "BooleanAND", A=fini, B=en_vol))
    # ---- transitions
    G.set("T0", sel("Float", t, t0, fuite_v))
    G.set("Dep", sel("Vector", home, dep, fuite_v))
    G.set("Etat", sel("Float", 1.0, sel("Float", 0.0, etat, att_v), fuite_v))
    G.set("Home", sel("Vector", autre, home, att_v))
    G.set("Autre", sel("Vector", dep, autre, att_v))
    # ---- pose au sol : saut périodique le long de Cap (aller aux périodes paires, retour retourné aux impaires)
    cap, ph, per = G.var("Cap"), G.var("Phase"), G.var("Periode")
    x = op("Divide", op("Add", t, ph), per)
    m2 = G.f(K + "FMod", Dividend=x, Divisor=2.0)
    impair = G.f(K + "GreaterEqual_DoubleDouble", A=(m2[0], "Remainder"), B=1.0)
    fr = G.f(K + "FMod", Dividend=x, Divisor=1.0)
    u = G.f(K + "FClamp", Value=op("Divide", (fr[0], "Remainder"), 0.18), Min=0.0, Max=1.0)
    s = sel("Float", op("Subtract", 1.0, u), u, impair)
    avant = G.f(K + "MakeVector", X=G.f(K + "DegCos", A=cap), Y=G.f(K + "DegSin", A=cap), Z=0.0)
    deplace = G.f(K + "Multiply_VectorFloat", A=avant, B=op("Multiply", s, PAS_SAUT))
    saut = G.f(K + "MakeVector", X=0.0, Y=0.0, Z=op("Multiply", G.f(K + "Sin", A=op("Multiply", u, math.pi)), HAUT_SAUT))
    loc_sol = G.f(K + "Add_VectorVector", A=G.f(K + "Add_VectorVector", A=home, B=deplace), B=saut)
    yaw_sol = op("Add", cap, op("Multiply", G.f(K + "Conv_BoolToDouble", InBool=impair), 180.0))
    # ---- pose en vol : arc de `Dep` vers `Autre`, cap vers `Autre`
    uc = G.f(K + "FClamp", Value=op("Divide", op("Subtract", t, t0), DUREE_VOL), Min=0.0, Max=1.0)
    ligne = G.f(K + "VLerp", A=dep, B=autre, Alpha=uc)
    arc = G.f(K + "MakeVector", X=0.0, Y=0.0, Z=op("Multiply", G.f(K + "Sin", A=op("Multiply", uc, math.pi)), HAUT_VOL))
    loc_vol = G.f(K + "Add_VectorVector", A=ligne, B=arc)
    dirv = G.f(K + "Subtract_VectorVector", A=autre, B=dep)
    rot_x = G.f(K + "MakeRotFromX", X=dirv)
    br = G.f(K + "BreakRotator", InRot=rot_x)
    # ---- choix selon l'état (relu après sa mise à jour)
    vole = G.f(K + "Greater_DoubleDouble", A=etat, B=0.5)
    loc = sel("Vector", loc_vol, loc_sol, vole)
    yaw = sel("Float", (br[0], "Yaw"), yaw_sol, vole)
    rot = G.f(K + "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=yaw)
    for nom, visible in (("Sol", G.f(K + "Not_PreBool", A=vole)), ("Vol", vole)):
        cp = G.f("self." + nom)
        G.act("SceneComponent.SetVisibility", self=(cp[0], nom), bNewVisibility=visible, bPropagateToChildren="false")
    G.act("self.K2_SetActorLocationAndRotation", NewLocation=loc, NewRotation=rot, bSweep="false", bTeleport="true")


def etat(bp):
    try:
        return str(bp.get_editor_property("status"))
    except Exception:
        return "?"


def etape_assets():
    mats = materiaux()
    maillages_vol()
    chemin = f"{O}/BP_Pigeon"
    if EAL.does_asset_exist(chemin):
        if not FORCE:
            log("BP_Pigeon existe (VC_FORCE=1 pour le refaire)")
            return
        EAL.delete_asset(chemin)
    f = unreal.BlueprintFactory()
    f.set_editor_property("parent_class", unreal.Actor)
    bp = AT.create_asset("BP_Pigeon", O, unreal.Blueprint, f)
    MOV = unreal.ComponentMobility.MOVABLE
    non = unreal.CollisionEnabled.NO_COLLISION
    cmd = unreal.Rotator(0, 0, -90)                       # maillage regardant +Y -> avant de l'acteur = +X
    vol0 = unreal.load_asset(f"{JEU}/Modules/SM_vol0")
    sol0 = unreal.load_asset(f"{JEU}/Modules/SM_pigeon0")
    defs = [("Corps", unreal.SceneComponent, None, {"mobility": MOV}),
            ("Sol", unreal.StaticMeshComponent, "Corps", {"mobility": MOV, "relative_rotation": cmd, "static_mesh": sol0, "_collision": non}),
            ("Vol", unreal.StaticMeshComponent, "Corps", {"mobility": MOV, "relative_rotation": cmd, "static_mesh": vol0, "visible": False, "_collision": non})]
    comps = ajoute_composants(bp, defs)
    affecte(comps["Sol"], sol0, mats["sol"])
    affecte(comps["Vol"], vol0, mats["volpl"])
    for v, g in (("Etat", "double"), ("T0", "double"), ("Cap", "double"), ("Phase", "double"), ("Periode", "double"), ("Fuite", "bool"), ("Atterri", "bool"),
                 ("Home", "vector"), ("Autre", "vector"), ("Dep", "vector")):
        variable(bp, v, g)
    graphe_pigeon(bp)
    L.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    log("BP_Pigeon :", etat(bp))


# ------------------------------------------------------------------ niveau
def lit_copies(chemin, noms):
    """-> {module: liste de (x, y, z, rot_z, échelle)} (repère Blender) d'après instances.bin."""
    res = {}
    with open(chemin, "rb") as f:
        f.read(8)
        (n,) = struct.unpack("<I", f.read(4))
        head = json.loads(f.read(n).decode("utf-8"))
        data0 = f.tell()
        for m in head["modules"]:
            if m["nom"] not in noms:
                continue
            f.seek(data0 + m["decalage_octets"])
            a = array("f")
            a.frombytes(f.read(m["nombre"] * 64))
            res[m["nom"]] = [(a[o], a[o + 1], a[o + 2], a[o + 5], a[o + 6]) for o in range(0, len(a), 16)]
    return res


def acteurs():
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def charge_et_trie():
    """Charge dans l'éditeur les acteurs concernés (pigeons figés, groupes en vol, anciens pigeons animés) et rend (figés, vols, anciens)."""
    lb = unreal.WorldPartitionBlueprintLibrary
    guids = []
    for d in lb.get_actor_descs():
        lab, dos = str(d.label), str(d.folder_path)
        if FIGES.match(lab) or VOLS.match(lab) or dos.startswith("Oiseaux"):
            guids.append(d.guid)
    if guids:
        lb.load_actors(guids)
    figes, vols, anciens = [], [], []
    for a in acteurs().get_all_level_actors():
        lab, dos = a.get_actor_label(), str(a.get_folder_path())
        if dos.startswith("Oiseaux"):
            anciens.append(a)
        elif FIGES.match(lab):
            figes.append(a)
        elif VOLS.match(lab):
            vols.append(a)
    return figes, vols, anciens


def etape_placer():
    rng = random.Random(GRAINE)
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not les.load_level(f"{JEU}/L_VieuxCarre"):
        raise RuntimeError("niveau introuvable : lancer d'abord l'étape niveau de importer.py")
    mats = materiaux()
    bp = unreal.load_asset(f"{O}/BP_Pigeon")
    cls = bp.generated_class()
    maillages = {k: unreal.load_asset(f"{JEU}/Modules/SM_{k}") for k in AMP_PIGEON}
    figes, vols, anciens = charge_et_trie()
    for a in figes + anciens:
        acteurs().destroy_actor(a)
    log("acteurs retirés : pigeons figés", len(figes), "; anciens pigeons animés", len(anciens))
    # groupes en vol : même acteurs, matériau qui orbite et bat des ailes
    for a in vols:
        c = a.get_component_by_class(unreal.InstancedStaticMeshComponent)
        mesh = c.get_editor_property("static_mesh")
        affecte(c, mesh, mats["vol"])
        c.set_bounds_scale(30.0)
        c.set_cast_shadow(False)
    log("groupes en vol animés :", len(vols), "acteurs")
    # pigeons : un BP_Pigeon par pigeon figé de l'export
    copies = lit_copies(EXPORT / "instances.bin", set(AMP_PIGEON))
    pts = [(c[0], c[1]) for k in copies for c in copies[k]]
    tous = [(k, c) for k in copies for c in copies[k]]
    n = 0
    for k, (x, y, z, rz, sc) in tous:
        autres = [p for p in pts if 12.0 <= math.dist(p, (x, y)) <= 35.0]
        if not autres:
            autres = [p for p in pts if 6.0 <= math.dist(p, (x, y)) <= 60.0] or [(x + 14.0, y)]
        ax, ay = rng.choice(autres)
        loc = ue_vec(x, y, z)
        a = acteurs().spawn_actor_from_class(cls, loc, unreal.Rotator(0, 0, 0))
        a.set_actor_label(f"Pigeon_{n}")
        a.set_folder_path("Oiseaux")
        cap = -math.degrees(rz) + 90.0
        a.set_editor_property("Home", loc)
        a.set_editor_property("Autre", ue_vec(ax, ay, z))
        a.set_editor_property("Dep", loc)
        a.set_editor_property("Cap", cap)
        a.set_editor_property("Phase", rng.uniform(0.0, 9.0))
        a.set_editor_property("Periode", rng.uniform(4.0, 9.0))
        a.set_actor_rotation(unreal.Rotator(0, 0, cap), False)
        sol = next(c for c in a.get_components_by_class(unreal.StaticMeshComponent) if c.get_name() == "Sol")
        sol.set_static_mesh(maillages[k])
        affecte(sol, maillages[k], mats["solbas" if k == "pigeon1" else "sol"])
        sol.set_relative_scale3d(unreal.Vector(sc, sc, sc))
        n += 1
        if n % 500 == 0:
            log("  pigeons :", n)
    les.save_current_level()
    log("pigeons animés placés :", n)


def main():
    log("étapes :", SOUS)
    trajets = PROJET / "Data" / "oiseaux.json"
    if not trajets.is_file() or trajets.stat().st_mtime < (EXPORT / "instances.bin").stat().st_mtime:
        log("Data/oiseaux.json absent ou plus ancien que l'export : lancer python unreal/scripts/vols_oiseaux.py (sinon trajets faux là où la ville a changé)")
    if "assets" in SOUS:
        etape_assets()
    if "placer" in SOUS:
        etape_placer()
    log("terminé")


if __name__ == "__main__":
    main()
