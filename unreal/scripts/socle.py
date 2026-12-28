"""Grande carte : matériaux, maillages et niveau /Game/Monde/L_Monde, d'après out/carte/socle (tools/socle_export.py, socle_maillages.py).

    python tools/socle.py --unreal          (prend les verrous, lance ceci, les rend)

À la main, sous verrou_ue et verrou :
    UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=unreal/scripts/socle.py -AllowCommandletRendering
    VC_SOCLE=materiaux,formes,maillages,niveau,controles (défaut : tout) ; VC_SOCLE_BLOCS=V21,W21 : seulement ces blocs.
Captures aux points fixes de monde/commun/socle.json (fenêtre) : UnrealEditor.exe VieuxCarre.uproject /Game/Monde/L_Monde "-ExecCmds=py .../socle.py" avec VC_SOCLE=captures.

JAMAIS ESSAYÉ DANS UNREAL au 26/12/2026 : écrit d'après importer.py et montagne.py, à essayer d'abord sur quelques blocs.

Essai sans toucher à la grande carte : VC_SOCLE_ESSAI=out/relief/socle32 et VC_SOCLE_BLOCS=... ; maillages, matières et niveau vont dans /Game/MondeEssai
(L_Essai, avec son soleil, sans la ville ni les zones). Les formes sont celles de /Game/Monde ; Data/monde n'est pas touché.

Incrémental : out/carte/socle/ue_etat.json garde l'empreinte de chaque maillage importé et de chaque bloc posé.
Le niveau Vieux Carré n'est pas modifié : il est inséré comme niveau instancié, à l'origine. Ne touche à rien hors de /Game/Monde.
"""
import fnmatch
import hashlib
import json
import math
import os
import shutil
import sys
import time
from pathlib import Path

import unreal

RACINE = Path(__file__).resolve().parents[2]
PROJET = RACINE / "unreal" / "VieuxCarre"
ESSAI = os.environ.get("VC_SOCLE_ESSAI")                      # dossier d'un socle d'essai : tout va alors dans /Game/MondeEssai
SOCLE = RACINE / ESSAI if ESSAI else RACINE / "out" / "carte" / "socle"
sys.path.insert(0, str(RACINE / "tools"))
sys.path.append(str(RACINE / "unreal" / "scripts"))         # append : des noms y sont aussi dans tools/
import import_maillage as IM  # noqa: E402
from commun import catalogue, donnees  # noqa: E402
JEU = "/Game/MondeEssai" if ESSAI else "/Game/Monde"
MAT, SM, NIVEAU = JEU + "/Materiaux", JEU + "/Maillages", JEU + ("/L_Essai" if ESSAI else "/L_Monde")
MODELES = "/Game/Monde/Maillages/Modeles"                     # les formes sont communes : un essai lit celles de la grande carte
EAL, MEL, AT = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.AssetToolsHelpers.get_asset_tools()
ENV = os.environ
T0 = time.time()
ETAPES = [e for e in (ENV.get("VC_SOCLE") or "materiaux,formes,maillages,ville,niveau,controles").split(",") if e]
CASE_CM, PORTEE_CM = 12800.0, 38400.0            # grille de streaming de la ville (le Vieux Carré instancié la garde telle quelle)
HLOD_CASE_CM, HLOD_PORTEE_CM = 51200.0, float(ENV.get("VC_HLOD_PORTEE") or 250000.0)     # vues lointaines : cases et distance
POSE_VERSION = 4            # à augmenter quand la pose d'un bloc change (tous les blocs sont alors reposés). 2 : copies statiques (HLOD), petits objets hors HLOD, eau par genre. 3 : plantes et bâtiments des quartiers. 4 : voie ferrée (maillages_unreal.json)
EXPO_CAMPAGNE = float(ENV.get("VC_EXPO_CAMPAGNE") or 10.2)  # exposition manuelle en rase campagne (la ville : 11,05, réglée pour des rues étroites)
# Part du ciel qui « fuit » dans les ombres en rase campagne (Lumen) : sans elle, sous un pont ou sur un talus de la forêt, le sol est noir.
# Les quartiers ont la leur dans leurs greffons (0,05 à 0,06) ; la ville reste à 0.
FUITE_CIEL = float(ENV.get("VC_FUITE_CIEL") or 0.15)
CHOIX = [b for b in (ENV.get("VC_SOCLE_BLOCS") or "").split(",") if b]
ECHECS = []


def log(*a):
    unreal.log_warning("[socle] " + " ".join(map(str, a)) + f" ({time.time() - T0:.0f} s)")


def lire(f, defaut=None):
    f = Path(f)
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else defaut


MAN = lire(SOCLE / "manifeste.json")
CAT = catalogue.modeles()
CFG = donnees.socle()
if ESSAI:
    CFG = {**CFG, "vieux_carre": {**CFG["vieux_carre"], "actif": False}}
REMPLACE = lire(RACINE / "monde" / "commun" / "maillages_unreal.json", {})            # maillages des quartiers à la place des formes provisoires
PLANTES, BATIS = REMPLACE.get("plantes", {}), REMPLACE.get("batiments", {})
ETAT = lire(SOCLE / "ue_etat.json", {"maillages": {}, "formes": {}, "blocs": {}})
R = MAN["repere"]


def note_etat():
    (SOCLE / "ue_etat.json").write_text(json.dumps(ETAT), encoding="utf-8")


def ue(x, y, z):
    """Coordonnées de la carte (m) -> monde Unreal (cm). L'origine et les axes d'Unreal restent ceux du Vieux Carré."""
    c, s = math.cos(-R["theta"]), math.sin(-R["theta"])
    dx, dy = x - R["c_carte"][0], y - R["c_carte"][1]
    u, v = R["c_ville"][0] + c * dx - s * dy, R["c_ville"][1] + s * dx + c * dy
    return unreal.Vector(100 * u, -100 * v, 100 * z)


def cap_ue(cap):
    return unreal.Rotator(roll=0, pitch=0, yaw=math.degrees(R["theta"] - cap))


# ------------------------------------------------------------------ matériaux simples (aucune texture : aucun téléchargement)
# couleurs des 9 couches du sol, dans l'ordre du manifeste ; les textures viendront par zone (monde/zones/*/ambiance.json)
SOL = [(0.055, 0.095, 0.022), (0.05, 0.038, 0.018), (0.12, 0.082, 0.047), (0.11, 0.10, 0.09), (0.30, 0.235, 0.125), (0.035, 0.035, 0.02),
       (0.70, 0.73, 0.78), (0.20, 0.155, 0.045), (0.09, 0.078, 0.07)]
PROV = {"bois": (0.28, 0.17, 0.08), "brique": (0.32, 0.09, 0.05), "pierre": (0.3, 0.29, 0.27), "metal": (0.16, 0.17, 0.18),
        "tole": (0.05, 0.06, 0.08), "verre": (0.45, 0.6, 0.62), "ceramique": (0.55, 0.3, 0.16), "tissu": (0.55, 0.5, 0.38),
        "vegetal": (0.07, 0.17, 0.04), "caoutchouc": (0.02, 0.02, 0.02), "aucune": (1.0, 0.0, 1.0)}


# photos (assets/, facultatives) des matières provisoires : fichier, taille en m, teinte
PROV_PHOTOS = {"bois": ("montagne/textures/wood_planks_grey", 2.0, (1.0, 0.9, 0.78)), "brique": ("textures/red_brick_03", 1.8, (1, 1, 1)),
               "pierre": ("montagne/textures/rustic_stone_wall", 2.4, (1, 1, 1)), "tole": ("montagne/textures/rusty_corrugated_iron", 2.0, (0.75, 0.75, 0.75)),
               "metal": ("montagne/textures/rusty_corrugated_iron", 2.0, (0.5, 0.5, 0.5)), "tissu": ("montagne/textures/hessian_230", 0.8, (1.2, 1.15, 1.0))}


def photo_prov(nom, dossier, taille, teinte):
    """M_prov_<nom> : la photo projetée sur la face dominante, en mètres du monde. -> faux si la photo n'est pas là."""
    f = RACINE / "assets" / dossier / "diff.jpg"
    if not f.exists():
        return False
    m = maitre("M_prov_" + nom, used_with_nanite=True, used_with_instanced_static_meshes=True)
    if m is None:
        return True
    tex = "T_prov_" + nom
    t = unreal.AssetImportTask()
    for k, v in dict(filename=str(f), destination_path=MAT, destination_name=tex, automated=True, save=False, replace_existing=True).items():
        t.set_editor_property(k, v)
    AT.import_asset_tasks([t])
    EAL.save_loaded_asset(unreal.load_asset(f"{MAT}/{tex}"))
    sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
    from graphe_mat import Graphe, X
    g = Graphe(m)
    uv = g.custom("float3 a=abs(N); return (a.z>.6 ? P.xy : a.x>a.y ? P.yz*float2(1,-1) : P.xz*float2(1,-1))/S;",
                  dict(P=g.poswm(), N=X(g, g.n(unreal.MaterialExpressionVertexNormalWS)), S=g.k_(100.0 * taille)), 2, "projection")
    g.sortie("base", g.tex("Photo", f"{MAT}/{tex}", "color", uv) * teinte)
    g.sortie("rug", .85)
    g.sortie("specular", .25)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return True


def expr(m, classe, x, y, **props):
    e = MEL.create_material_expression(m, classe, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def maitre(nom, **props):
    ch = f"{MAT}/{nom}"
    force = ENV.get("VC_FORCER_MAT", "")                  # « 1 » : toutes ; sinon des noms séparés par des virgules (« M_SocleEau*,M_SocleSol »)
    if EAL.does_asset_exist(ch) and not (force == "1" or any(fnmatch.fnmatchcase(nom, f) for f in force.split(",") if f)):
        return None
    m = unreal.load_asset(ch) if EAL.does_asset_exist(ch) else AT.create_asset(nom, MAT, unreal.Material, unreal.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    for k, v in props.items():
        m.set_editor_property(k, v)
    return m


def uni(nom, couleur, rugosite=0.8):
    m = maitre(nom, used_with_nanite=True, used_with_instanced_static_meshes=True)
    if m is None:
        return
    c = expr(m, unreal.MaterialExpressionConstant3Vector, -400, 0, constant=unreal.LinearColor(*couleur, 1))
    r = expr(m, unreal.MaterialExpressionConstant, -400, 200, r=rugosite)
    MEL.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)


# bruit de valeur à une échelle donnée (mètres), éteint quand il devient plus fin que le pixel ; rend une valeur entre -1 et 1.
# Hachage en entiers (le sinus donnait des motifs répétés à des kilomètres de l'origine) et grille tournée d'un angle propre à l'échelle (pas de quadrillage).
BRUIT = ("float2 ax=float2(cos((E)*7.13+0.6),sin((E)*7.13+0.6)); float2 u=float2(dot(q,ax),dot(q,float2(-ax.y,ax.x)))/(E); float2 g=floor(u), f=frac(u); f=f*f*(3-2*f);\n"
         " uint2 i0=uint2(int2(g)); float h[4]; for(int k=0;k<4;k++){ uint2 cc=i0+uint2(k&1,k>>1); uint x=(cc.x*1597334673u)^(cc.y*3812015801u); x=(x^(x>>15))*2246822519u; h[k]=(x>>8)/16777216.0; }\n"
         " float att=saturate(1-length(fwidth(u))*1.2);\n"
         " float n=att*(lerp(lerp(h[0],h[1],f.x),lerp(h[2],h[3],f.x),f.y)-0.5)*2;")


def bruit(nom, echelle):
    return "float %s; { %s %s=n; }\n" % (nom, BRUIT.replace("(E)", "%.3f" % echelle), nom)


# Eau : une seule matière pour tous les genres. Couleur, rugosité, reflet et vaguelettes viennent de deux textures couvrant la carte (tools/socle_eaux.py,
# monde/commun/eaux.json), lues selon la position : les genres voisins (mer, fleuve, delta...) se fondent au lieu de se toucher par un bord droit.
GENRES_EAU = ("mer", "fleuve", "lac", "riviere", "bayou", "gele")
# trains d'ondes : longueur (m), hauteur (m), vitesse (m/s), voie de la texture « ondes » qui les dose
ONDES = ((11.0, 0.22, 1.6, "o.g"), (4.8, 0.10, 1.0, "o.b"), (1.3, 0.035, 0.75, "o.a"))


def textures_eau():
    t = []
    for nom in ("eau_couleur", "eau_ondes"):
        f = SOCLE / (nom + ".png")
        if not f.exists():
            raise RuntimeError("texture absente : python tools/socle_eaux.py d'abord (" + str(f) + ")")
        tache = unreal.AssetImportTask()
        for k, v in dict(filename=str(f), destination_path=MAT, destination_name="T_Socle_" + nom, automated=True, save=False, replace_existing=True).items():
            tache.set_editor_property(k, v)
        AT.import_asset_tasks([tache])
        tx = unreal.load_asset(f"{MAT}/T_Socle_{nom}")
        for k, v in (("srgb", False), ("compression_settings", unreal.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP),
                     ("address_x", unreal.TextureAddress.TA_CLAMP), ("address_y", unreal.TextureAddress.TA_CLAMP),
                     ("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)):
            tx.set_editor_property(k, v)
        EAL.save_loaded_asset(tx)
        t.append(tx)
    return t


def eau(nom, textures):
    """Surface d'eau opaque : trois trains d'ondes de bruit qui défilent (éteints quand ils passent sous le pixel), grandes plaques de teinte."""
    m = maitre(nom, used_with_nanite=True)
    if m is None:
        return
    if nom.endswith("_gele"):                                  # un lac gelé n'est pas une eau : fissures, bulles, neige soufflée
        import glace
        glace.construit(m)
        MEL.recompile_material(m)
        EAL.save_loaded_asset(m)
        return

    def noeud(code, sortie, x, y, entrees):
        n = expr(m, unreal.MaterialExpressionCustom, x, y, code=code, output_type=sortie)
        l = []
        for k, _, _ in entrees:
            e = unreal.CustomInput()
            e.set_editor_property("input_name", k)
            l.append(e)
        n.set_editor_property("inputs", l)
        for k, src, voie in entrees:
            MEL.connect_material_expressions(src, voie, n, k)
        return n

    wp = expr(m, unreal.MaterialExpressionWorldPosition, -1800, 200)
    tps = expr(m, unreal.MaterialExpressionTime, -1800, 500)
    # monde Unreal -> point (x, y) de la carte, l'inverse de ue()
    x0, y0, x1, y1 = lire(SOCLE / "eaux_carte.json")["boite"]
    c, s = math.cos(-R["theta"]), math.sin(-R["theta"])
    uv = ("float du=pos.x*0.01-(%.4f), dv=-pos.y*0.01-(%.4f);\n" % tuple(R["c_ville"]) +
          "float x=%.4f+(%.7f)*du+(%.7f)*dv, y=%.4f-(%.7f)*du+(%.7f)*dv;\n" % (R["c_carte"][0], c, s, R["c_carte"][1], s, c) +
          "return float2((x-(%.2f))/%.2f, (%.2f-y)/%.2f);" % (x0, x1 - x0, y1, y1 - y0))
    nuv = noeud(uv, unreal.CustomMaterialOutputType.CMOT_FLOAT2, -1500, 0, (("pos", wp, ""),))
    lus = []
    for k, tx in enumerate(textures):
        e = expr(m, unreal.MaterialExpressionTextureSample, -1150, 260 * k - 260, texture=tx, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        MEL.connect_material_expressions(nuv, "", e, "UVs")
        lus.append(e)
    coul, ondes = lus
    code = "float2 q0=pos.xy*0.01; float2 pente=0; float4 o=float4(r, g, b, a);\n"
    for lon, haut, vit, dose in ONDES:
        for sens, dx, dy in ((1, 0.87, 0.5), (-1, 0.34, -0.94)):            # deux directions croisées : pas de motif qui glisse d'un bloc
            code += ("if (%s>0.01) { float c[3]; float2 dec[3]={float2(0,0),float2(%.4f,0),float2(0,%.4f)};\n for(int i=0;i<3;i++){ float2 q=q0+dec[i]+float2(%.3f,%.3f)*t*%.3f; "
                     % (dose, lon / 8, lon / 8, dx, dy, vit * (1.0 if sens > 0 else 0.73))) + BRUIT.replace("(E)", "%.3f" % (lon * (1.0 if sens > 0 else 0.61))) + \
                    " c[i]=n; }\n pente+=float2(c[1]-c[0],c[2]-c[0])*%.5f*%s; }\n" % (0.5 * haut / (lon / 8), dose)
    code += "return normalize(float3(-pente.x,-pente.y,1));"
    nn = noeud(code, unreal.CustomMaterialOutputType.CMOT_FLOAT3, -600, 450,
               (("pos", wp, ""), ("t", tps, ""), ("r", ondes, "R"), ("g", ondes, "G"), ("b", ondes, "B"), ("a", ondes, "A")))
    code = "float2 q=pos.xy*0.01;\n" + bruit("g1", 180.0) + bruit("g2", 45.0) + "return col*col*(1+0.3*g1+0.2*g2);"        # la texture porte la racine
    nc = noeud(code, unreal.CustomMaterialOutputType.CMOT_FLOAT3, -600, 0, (("pos", wp, ""), ("col", coul, "RGB")))
    MEL.connect_material_property(nc, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(nn, "", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(coul, "A", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(ondes, "R", unreal.MaterialProperty.MP_SPECULAR)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)


def parois(m):
    """La roche des falaises (unreal/scripts/parois.py), d'après une photo d'assets/ ; sans elle, une texture unie : les bancs restent."""
    sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
    import parois as PA
    ch = []
    for fichier, nom, defaut, props in (("diff.jpg", "T_Socle_roche", "/Engine/EngineResources/WhiteSquareTexture", dict(srgb=True)),
                                        ("nor_dx.jpg", "T_Socle_roche_n", "/Engine/EngineMaterials/DefaultNormal", dict(srgb=False, compression_settings=unreal.TextureCompressionSettings.TC_NORMALMAP))):
        f = RACINE / "assets" / "montagne" / "textures" / "rock_face_03" / fichier
        if not f.exists():
            ch.append(defaut)
            continue
        tache = unreal.AssetImportTask()
        for k, v in dict(filename=str(f), destination_path=MAT, destination_name=nom, automated=True, save=False, replace_existing=True).items():
            tache.set_editor_property(k, v)
        AT.import_asset_tasks([tache])
        tx = unreal.load_asset(f"{MAT}/{nom}")
        for k, v in props.items():
            tx.set_editor_property(k, v)
        EAL.save_loaded_asset(tx)
        ch.append(f"{MAT}/{nom}")
    PA.habille(m, *ch)


def materiaux():
    m = maitre("M_SocleSol", used_with_nanite=True)
    if m is not None:
        uvs = [expr(m, unreal.MaterialExpressionTextureCoordinate, -1800, 200 * k, coordinate_index=k) for k in range(4)]
        code = "float w[9]; w[1]=a.x; w[2]=a.y; w[3]=b.x; w[4]=b.y; w[5]=c.x; w[6]=c.y; w[7]=d.x; w[8]=d.y;\n"
        code += "w[0]=saturate(1-(w[1]+w[2]+w[3]+w[4]+w[5]+w[6]+w[7]+w[8]));\n"
        code += "float3 k[9]={" + ",".join("float3(%.3f,%.3f,%.3f)" % c for c in SOL) + "};\n"
        code += "float2 q=pos.xy*0.01;\n"                   # mètres
        code += "".join(bruit(n, e) for n, e in (("n200", 210.0), ("n40", 40.0), ("n8", 7.0), ("n2", 1.7), ("n05", 0.45), ("n01", 0.11), ("n003", 0.035)))
        # bords de couches déchiquetés (pas de fondu lisse entre herbe, terre et sable), roche là où la pente est forte
        code += "float t=w[2]*saturate((n2*0.6+n8*0.6+n05*0.4)*2.0)*0.75; w[2]-=t; w[0]+=t;\n"
        # neige : retenue par les replats et les couloirs, percée de roche ; sans cela elle fait des pâtés et des plaques unies
        code += "float haut=w[6], couloir; { float2 q0r=q; float2 q=float2(q0r.x*0.8+q0r.y*0.6, pos.z*0.0012); " + BRUIT.replace("(E)", "26.0") + " couloir=n; }\n"
        code += "float tient=smoothstep(0.32,0.62, haut*1.25-(1-nz)*1.3+0.26*couloir+0.20*n40+0.12*n8-0.30*saturate(n200*1.6));\n"
        code += "w[6]=haut*tient; w[3]+=haut-w[6];\n"
        code += "float raide=saturate((1-nz-0.22+0.08*n2+0.05*n05)*5.0)*(1-w[6]*0.7)*(1-w[8]);\n"
        code += "for(int i=0;i<9;i++) w[i]*=1-raide; w[3]+=raide;\n"
        code += "float3 r=0; for(int i=0;i<9;i++) r+=w[i]*k[i];\n"
        # herbe : plaques vert sombre, vert jaune et paille ; brins (grain de 3 cm) visibles de près
        code += "float3 herbe=lerp(k[0]*0.72, float3(0.105,0.125,0.028), saturate(n8*1.4+n2*0.5));\n"
        code += "herbe=lerp(herbe, float3(0.165,0.125,0.048), saturate(n40*1.6+n8*0.6-0.25));\n"
        code += "herbe=lerp(herbe, herbe*float3(0.55,0.68,0.50), saturate((n05*0.9+n2*0.5-0.1)*2.2));\n"          # touffes
        code += "herbe=lerp(herbe, float3(0.19,0.17,0.07), saturate((n003+n01*0.6-0.62)*2.5)*0.4);\n"            # pointes sèches
        code += "herbe*=1+0.35*n003+0.25*n01;\n"
        code += "r+=w[0]*(herbe-k[0]);\n"
        code += "float rang=dot(q, float2(cos(0.38),sin(0.38)))/1.8+n2*0.12;\n"
        code += "float net=saturate(1.6-fwidth(rang)*4.0); float pousse=smoothstep(0.35,0.95,0.5+0.5*cos(rang*6.28318)+0.45*n05)*net+0.45*(1-net);\n"
        code += "float3 champ=lerp(float3(0.085,0.055,0.028), float3(0.115,0.150,0.030), pousse); champ=lerp(champ, float3(0.21,0.16,0.055), saturate(n200*2.0+n40));\n"
        code += "r+=w[7]*(champ-k[7]);\n"
        # terre, sable, chemins : cailloux clairs et creux sombres
        # cailloux ronds (un tirage par maille de 6 cm), en plaques, sur la terre, le sable, les chemins et un peu sur la roche
        code += "float cail=0; { float2 u=q/0.06; float2 g=floor(u); float att=saturate(1-length(fwidth(u))*1.2);\n"
        code += " for(int k=0;k<9;k++){ float2 o=float2(k%3-1,k/3-1); uint2 cc=uint2(int2(g+o)); uint x=(cc.x*1597334673u)^(cc.y*3812015801u); x=(x^(x>>15))*2246822519u;\n"
        code += "  float4 h=float4((x>>24)&255, (x>>16)&255, (x>>8)&255, (x>>4)&255)/255.0; float d=length(u-(g+o+h.xy));\n"
        code += "  if(h.z>0.62) cail=max(cail, saturate((0.10+0.26*h.w-d)*6.0)*(0.5+0.5*h.w)); }\n"
        code += " cail*=att*saturate(n2*1.4+n05*0.8+0.35); }\n"
        code += "r=lerp(r, r*1.38+0.012, cail*saturate(w[2]+w[4]+w[8]+0.6*w[3]));\n"
        # roche : strates et fissures
        # bancs de roche horizontaux (épaisseurs inégales, ondulés) et coulées verticales
        code += "float banc, coulee; { float2 q0r=q; float2 q=float2(pos.z*0.01+n8*0.9+n2*0.25, 3.3); " + BRUIT.replace("(E)", "0.900") + " banc=n; }\n"
        code += "{ float2 q0r=q; float2 q=float2((q0r.x*0.8+q0r.y*0.6)*4.0, pos.z*0.0035); " + BRUIT.replace("(E)", "3.100") + " coulee=n; }\n"
        code += "banc*=saturate(0.65+1.1*n8+0.5*n2);\n"
        code += "r*=1+w[3]*(0.34*banc+0.28*coulee+0.24*n8+0.14*n2+0.12*n05);\n"
        code += "r=lerp(r, r*float3(1.10,1.01,0.91), w[3]*saturate(banc*2));\n"
        # sous 600 m, la roche raide n'est pas une dalle : touffes et buissons accrochés aux ressauts, fissures sombres
        code += "float basse=saturate((60000-pos.z)/8000);\n"
        code += "float accroche=saturate((n8*0.8+n40*0.9+n2*0.4-0.2)*2.2)*saturate((nz-0.30)*4)*saturate(w[3])*basse;\n"
        code += "float fis=saturate(1-abs(n2*1.5+n05*0.6)*6);\n"
        code += "r*=1-0.32*fis*saturate(w[3])*basse;\n"
        code += "r=lerp(r, float3(0.050,0.068,0.020)*(1+0.55*n05+0.35*n2+0.3*n01), accroche*0.85);\n"
        code += "r*=1-0.55*w[3]*saturate(haut*3);\n"                                                  # roche d'altitude, sombre entre les névés
        code += "r-=w[6]*float3(0.20,0.15,0.09)*saturate(0.45+0.6*n40+0.5*n200+0.3*couloir);\n"       # creux bleutés de la neige
        code += "r=lerp(r, r*saturate(teinte*2.2), 0.3*(1-w[6]));\n"
        code += "float v=0.16*n200+0.18*n40+0.14*n8+0.14*n2+0.14*n05+0.16*n01;\n"
        code += "r=lerp(r, r*float3(1.14,1.02,0.80), saturate(n200*1.5)*(1-w[6]-w[8]));\n"
        code += "r*=1+v*(1-0.85*w[6]);\n"
        # au ras de la mer et du fleuve (cote 0) : vase mouillée, à bord déchiqueté ; la berge se lit, au lieu d'un sable ou d'une herbe jusque dans l'eau
        code += "float vase=saturate((0.62+0.20*n8+0.14*n2+0.08*n05-pos.z*0.01)/0.24);\n"
        code += "r=lerp(r, float3(0.066,0.046,0.027)*(1+0.45*n05+0.30*n01+0.35*n2), vase*0.93);\n"
        code += "return max(r,0);"
        noms = ("a", "b", "c", "d", "teinte", "pos", "nz")

        def noeud(code, y, entrees):
            n = expr(m, unreal.MaterialExpressionCustom, -900, y, code=code, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3)
            l = []
            for nom in entrees:
                e = unreal.CustomInput()
                e.set_editor_property("input_name", nom)
                l.append(e)
            n.set_editor_property("inputs", l)
            return n

        n = noeud(code, 0, noms)
        vc = expr(m, unreal.MaterialExpressionVertexColor, -1800, 900)
        for k, nom in enumerate(("a", "b", "c", "d")):
            MEL.connect_material_expressions(uvs[k], "", n, nom)
        MEL.connect_material_expressions(vc, "", n, "teinte")
        wp = expr(m, unreal.MaterialExpressionWorldPosition, -1800, 1100)
        MEL.connect_material_expressions(wp, "", n, "pos")
        nv = expr(m, unreal.MaterialExpressionVertexNormalWS, -1800, 1300)
        pente_z = expr(m, unreal.MaterialExpressionComponentMask, -1500, 1300, r=False, g=False, b=True, a=False)
        MEL.connect_material_expressions(nv, "", pente_z, "")
        MEL.connect_material_expressions(pente_z, "", n, "nz")
        # relief du grain (mottes, cailloux) : normale tirée de la pente du même bruit à 1,7 m, 45 cm et 11 cm
        relief = "float2 q0=pos.xy*0.01; float2 pente=0;\n"
        for ech, haut in ((1.7, 0.05), (0.45, 0.03), (0.16, 0.022), (0.11, 0.008), (0.035, 0.005)):
            relief += ("{ float c[3]; float2 dec[3]={float2(0,0),float2(%.3f,0),float2(0,%.3f)};\n for(int i=0;i<3;i++){ float2 q=q0+dec[i]; "
                       % (ech / 8, ech / 8)) + BRUIT.replace("(E)", "%.3f" % ech) + " c[i]=n; }\n" + \
                      " pente+=float2(c[1]-c[0],c[2]-c[0])*%.4f; }\n" % (haut / (ech / 8))
        # parois : ressauts de quelques mètres, que le maillage (2 m, 10 m au loin) ne porte pas
        relief += "float paroi=saturate((1-nz-0.15)*4);\n"
        for ech, haut in ((34.0, 5.0), (11.0, 1.6)):
            relief += ("{ float c[3]; float2 dec[3]={float2(0,0),float2(%.3f,0),float2(0,%.3f)};\n for(int i=0;i<3;i++){ float2 q=q0+dec[i]; "
                       % (ech / 8, ech / 8)) + BRUIT.replace("(E)", "%.3f" % ech) + " c[i]=n; }\n" + \
                      " pente+=paroi*float2(c[1]-c[0],c[2]-c[0])*%.4f; }\n" % (haut / (ech / 8))
        relief += "return normalize(float3(-pente.x,-pente.y,1));"
        nn = noeud(relief, 500, ("pos", "nz"))
        MEL.connect_material_expressions(wp, "", nn, "pos")
        MEL.connect_material_expressions(pente_z, "", nn, "nz")
        r = noeud("return lerp(0.95, 0.38, saturate((0.30-pos.z*0.01)/0.20));", 900, ("pos",))      # la vase luit au bord de l'eau
        r.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
        MEL.connect_material_expressions(wp, "", r, "pos")
        sp = expr(m, unreal.MaterialExpressionConstant, -400, 420, r=0.15)     # le sol nu ne brille pas
        MEL.connect_material_property(n, "", unreal.MaterialProperty.MP_BASE_COLOR)
        MEL.connect_material_property(nn, "", unreal.MaterialProperty.MP_NORMAL)
        MEL.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
        MEL.connect_material_property(sp, "", unreal.MaterialProperty.MP_SPECULAR)
        parois(m)
        MEL.recompile_material(m)
        EAL.save_loaded_asset(m)
    noms = ["M_SocleEau"] + ["M_SocleEau_" + g for g in GENRES_EAU]        # M_SocleEau : la matière d'un maillage d'eau avant sa pose
    force = ENV.get("VC_FORCER_MAT", "")
    a_batir = [n for n in noms if not EAL.does_asset_exist(f"{MAT}/{n}") or force == "1" or any(fnmatch.fnmatchcase(n, f) for f in force.split(",") if f)]
    if a_batir:
        textures = textures_eau()
        for nom in a_batir:
            eau(nom, textures)
    for nom, c in PROV.items():
        if nom not in PROV_PHOTOS or not photo_prov(nom, *PROV_PHOTOS[nom]):
            uni("M_prov_" + nom, c)
    import voie_mat
    for nom in voie_mat.MATIERES if VOIE else ():
        m = maitre("M_Socle_voie_" + nom, used_with_nanite=True, used_with_instanced_static_meshes=True)
        if m is not None:
            voie_mat.construit(m, nom, AT, MAT)
            MEL.recompile_material(m)
            EAL.save_loaded_asset(m)
    log("matériaux prêts")


def materiau_de(emplacement):
    if emplacement.startswith("socle_sol"):
        return unreal.load_asset(MAT + "/M_SocleSol")
    if emplacement.startswith("socle_eau"):
        return unreal.load_asset(MAT + "/M_SocleEau")
    if emplacement.startswith("voie_"):
        return unreal.load_asset(MAT + "/M_Socle_" + emplacement.split(".")[0])
    if emplacement.startswith("prov_"):
        return unreal.load_asset(MAT + "/M_" + emplacement.split(".")[0])
    return None


# ------------------------------------------------------------------ import
def importe(fichier, dossier, nom, nanite=True, sol=False):
    """sol : se heurte par ses triangles (terrain, et ouvrages : sans cela un tablier de pont n'a aucune collision, les UCX ne sont pas repris)."""
    IM.import_fbx_propre(f"{dossier}/{nom}")
    t = unreal.AssetImportTask()
    ui = IM.options_fbx()
    ui.static_mesh_import_data.set_editor_property("build_nanite", nanite)
    for k, v in (("filename", str(fichier)), ("destination_path", dossier), ("destination_name", nom), ("automated", True),
                 ("replace_existing", True), ("save", False), ("options", ui)):
        t.set_editor_property(k, v)
    AT.import_asset_tasks([t])
    mesh = unreal.load_asset(f"{dossier}/{nom}")
    if mesh is None:
        ECHECS.append("import " + nom)
        return False
    # aucun réglage qui reconstruise le maillage (une reconstruction de tuile de sol prend autant que son import) :
    # la collision de repli par défaut suit le relief à 1 cm près (essai sur 225 points : médiane 0,2 cm, au plus 6 cm)
    muet = unreal.PropertyAccessChangeNotifyMode.NEVER
    emplacements = mesh.get_editor_property("static_materials")
    for k, sm in enumerate(emplacements):                  # parcourir rend des copies : remettre chaque case (sinon la grille grise du moteur)
        m = materiau_de(str(sm.get_editor_property("imported_material_slot_name")))
        if m:
            sm.set_editor_property("material_interface", m)
            emplacements[k] = sm
    mesh.set_editor_property("static_materials", emplacements, muet)
    corps = mesh.get_editor_property("body_setup")
    if corps and sol:                                      # le terrain et les ouvrages se heurtent par leurs triangles
        corps.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE, muet)
    nan = mesh.get_editor_property("nanite_settings")
    if nan.get_editor_property("enabled") != nanite:       # normalement déjà réglé par les options d'import
        nan.set_editor_property("enabled", nanite)
        mesh.set_editor_property("nanite_settings", nan)
    EAL.save_loaded_asset(mesh)
    return True


def formes():
    memo = lire(SOCLE / "formes.json", {})
    n = 0
    for nom, e in CAT.items():
        if e["categorie"] == "a_classer":
            continue
        if e.get("fichier"):
            f = RACINE / e["fichier"]
            cle = "modele:%s:%d" % (e["fichier"], f.stat().st_mtime_ns if f.exists() else 0)
        else:
            f = SOCLE / "formes" / f"SM_prov_{nom}.fbx"
            cle = memo.get(nom, "")
        if not f.exists():
            ECHECS.append("forme absente : " + nom)
            continue
        heurte = e["categorie"] == "ouvrage"
        cle += ":triangles" if heurte else ""
        if ETAT["formes"].get(nom) == cle and EAL.does_asset_exist(f"{SM}/Modeles/SM_{nom}"):
            continue
        if importe(f, SM + "/Modeles", "SM_" + nom, nanite=e["categorie"] != "vegetation" or bool(e.get("fichier")), sol=heurte):
            ETAT["formes"][nom] = cle
            n += 1
    note_etat()
    log("modèles importés :", n)


def priorite(ident):
    """Les blocs proches de la ville et des points de vue d'abord."""
    b = MAN["blocs"].get(ident)
    if not b:
        return 1e9
    x, y = (b["boite"][0] + b["boite"][2]) / 2, (b["boite"][1] + b["boite"][3]) / 2
    return min(math.hypot(x - px, y - py) for px, py in [R["c_carte"]] + [v["xy"] for v in CFG["vues"]])


MEMO_M = lire(SOCLE / "maillages.json", {})
VOIE = lire(SOCLE / "maillages_voie.json", {})                                       # rails, viaducs, tunnels, gares (tools/voie_maillages.py)
COL_VOIE = ("SM_voiecol_", "SM_garecol_")                                            # maillages de collision, invisibles


def maillages_prets(ident):
    if ident in VOIE and ETAT["maillages"].get(ident + "/voie") != VOIE[ident]["empreinte"]:
        return False
    return all(ETAT["maillages"].get(f"{ident}/{p}") == MEMO_M[f"{ident}/{p}"]["empreinte"]
               for p in ("terrain", "eau", "glace") if f"{ident}/{p}" in MEMO_M)


def maillages():
    memo = lire(SOCLE / "maillages.json", {})
    n = 0
    limite = time.time() + 60.0 * float(ENV.get("VC_SOCLE_MINUTES") or 1e6)     # durée limite : on reprend au lancement suivant
    for cle, info in sorted(memo.items(), key=lambda c: (priorite(c[0].split("/")[0]), c[0])):
        ident, partie = cle.split("/")
        if CHOIX and ident not in CHOIX:
            continue
        if time.time() > limite:
            log("durée limite atteinte : relancer la même commande pour continuer")
            break
        nom = "SM_%s_%s" % (partie, ident.replace("-", "m"))
        if ETAT["maillages"].get(cle) == info["empreinte"] and EAL.does_asset_exist(f"{SM}/Blocs/{nom}"):
            continue
        if importe(SOCLE / "fbx" / f"{nom}.fbx", SM + "/Blocs", nom, nanite=partie == "terrain", sol=partie != "eau"):
            ETAT["maillages"][cle] = info["empreinte"]
            n += 1
        if n and n % 40 == 0:
            note_etat()
            unreal.SystemLibrary.collect_garbage()
            log("maillages importés :", n)
    n += voie_maillages(limite)
    note_etat()
    log("maillages importés :", n)


def voie_maillages(limite):
    n = 0
    module = SOCLE / "fbx" / "SM_voie_cremaillere.fbx"
    cle = str(module.stat().st_size) if module.exists() else None
    if cle and (ETAT["maillages"].get("cremaillere") != cle or not EAL.does_asset_exist(SM + "/Voie/SM_voie_cremaillere")):
        if importe(module, SM + "/Voie", "SM_voie_cremaillere"):
            ETAT["maillages"]["cremaillere"] = cle
    for ident, info in sorted(VOIE.items(), key=lambda c: (priorite(c[0]), c[0])):
        if (CHOIX and ident not in CHOIX) or ETAT["maillages"].get(ident + "/voie") == info["empreinte"]:
            continue
        if time.time() > limite:
            break
        faits = [importe(SOCLE / "fbx" / f, SM + "/Voie", f[:-4], nanite=not f.startswith(COL_VOIE), sol=f.startswith(COL_VOIE)) for f in info["fichiers"]]
        if all(faits):
            ETAT["maillages"][ident + "/voie"] = info["empreinte"]
            n += 1
    return n


def voie_posee(ident, x0, y0):
    """Voie d'un bloc : maillages visibles sans collision, maillages de collision invisibles, crémaillère en copies de 1,2 m."""
    V, n = VOIE.get(ident), 0
    for f in V["fichiers"] if V else ():
        mesh = unreal.load_asset(f"{SM}/Voie/{f[:-4]}")
        if mesh is None:
            ECHECS.append(f"{ident} : pas de maillage {f}")
            continue
        a = objet(mesh, ue(x0, y0, 0), cap_ue(0.0))
        comp = a.static_mesh_component
        if f.startswith(COL_VOIE):
            a.set_actor_hidden_in_game(True)
            comp.set_visibility(False)
            a.set_editor_property("enable_auto_lod_generation", False)
        else:
            sans_collision(comp)
        etiquette(a, ident, f[3:-4])
        n += 1
    if V and V["crem"]:
        T = [(ue(x0 + x, y0 + y, z), unreal.Rotator(roll=0, pitch=math.degrees(t), yaw=math.degrees(R["theta"] - c)), unreal.Vector(1, 1, 1)) for x, y, z, c, t in V["crem"]]
        instances(ident, "cremaillere", unreal.load_asset(SM + "/Voie/SM_voie_cremaillere"), T, collision=False, loin_cm=30000)
        n += 1
    return n


# ------------------------------------------------------------------ le Vieux Carré sans son décor lointain
VILLE_COPIE = JEU + "/L_VieuxCarre_Monde"
RACCORDS = RACINE / "out" / "raccords" / "raccords.json"


def empreinte_ville(source):
    d = PROJET / "Content" / "__ExternalActors__" / source.replace("/Game/", "")
    l = sorted((str(f.relative_to(d)), f.stat().st_size) for f in d.rglob("*.uasset"))
    return hashlib.sha1(json.dumps(l).encode()).hexdigest()[:16]


def ville():
    """Copie de L_VieuxCarre sans ses lointains (sol à 14 km, faubourgs, arbres) qui recouvriraient la grande carte.
    Le niveau d'origine n'est pas enregistré ; aucun maillage n'est réimporté. Refaite quand la ville a changé."""
    v = CFG["vieux_carre"]
    if not v["actif"]:
        return
    cle = empreinte_ville(v["niveau"])
    # plaques de bord reposées coupées net (tools/raccords_fbx.py) : les originales sont retirées de la copie
    remplaces = {"U_" + p["modele"] for p in lire(RACCORDS, {}).get("ceinture", [])}
    if remplaces:
        cle += "-" + hashlib.sha1(json.dumps(sorted(remplaces)).encode()).hexdigest()[:8]
    if ETAT.get("ville") == cle and EAL.does_asset_exist(VILLE_COPIE):
        log("Vieux Carré : copie à jour")
        berge()
        return
    x0, y0, x1, y1 = v["emprise_terre"]
    E = (100 * x0, -100 * y1, 100 * x1, -100 * v["emprise_eau"][1])          # cm Unreal (y vers le sud)

    def garde(d):
        nom = str(d.get_editor_property("label"))
        if nom.startswith("M_loin") or "HLODLayer" in nom or nom in remplaces:
            return False
        b = d.get_editor_property("bounds")
        cx, cy = (b.min.x + b.max.x) / 2, (b.min.y + b.max.y) / 2
        dehors = not (E[0] <= cx <= E[2] and E[1] <= cy <= E[3])
        if nom.startswith("U_sol"):                    # les grandes plaques du sol et du fleuve (plus de 5 km) restent chez la ville
            return max(b.max.x - b.min.x, b.max.y - b.min.y) <= 500000 and not dehors
        if nom.startswith("M_"):
            return not dehors
        return True

    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if ETAT.get("ville_source") != cle or not EAL.does_asset_exist(VILLE_COPIE):
        if EAL.does_asset_exist(VILLE_COPIE):
            EAL.delete_asset(VILLE_COPIE)
        for d in ("__ExternalActors__", "__ExternalObjects__"):
            shutil.rmtree(PROJET / "Content" / d / VILLE_COPIE.replace("/Game/", ""), ignore_errors=True)
        les.load_level(v["niveau"])                      # « enregistrer sous » : l'original n'est ni modifié ni enregistré
        monde = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        if not unreal.EditorLoadingAndSavingUtils.save_map(monde, VILLE_COPIE):
            ECHECS.append("copie du Vieux Carré non enregistrée")
            return
        ETAT["ville_source"] = cle
        note_etat()
        log("Vieux Carré copié")
    n = supprime_acteurs(VILLE_COPIE, garde)
    log("Vieux Carré (copie) : acteurs retirés", n, "; restent", len(descs_du_niveau()))
    ETAT["ville"] = cle
    note_etat()
    berge()


def berge():
    """Les bords de la ville dans la grande carte (tools/raccords_fbx.py) : la bande du fleuve (levée, promenade, quai, voie ferrée), partie
    avec les plaques de plus de 5 km, et les plaques de ceinture coupées net. Reposées dans la copie de la ville, avec les matières des
    plaques d'origine. Refaites quand leurs FBX changent."""
    R = lire(RACCORDS, {})
    pieces = [p for p in R.get("berge", []) + R.get("ceinture", []) if "fbx" in p]
    if not R.get("berge"):
        ECHECS.append("berge absente : lancer Blender sur tools/raccords_fbx.py")
        return
    cle = hashlib.sha1(json.dumps([(p["nom"], (RACINE / p["fbx"]).stat().st_mtime_ns) for p in pieces]).encode()).hexdigest()[:16]
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level(VILLE_COPIE)
    present = {str(d.get_editor_property("label")) for d in descs_du_niveau()}
    neuf = ETAT.get("berge") != cle
    if not neuf and all("U_" + p["nom"] in present for p in pieces):
        return
    for p in pieces:
        chemin = f"{JEU}/Raccords/SM_{p['nom']}"
        if (neuf or not EAL.does_asset_exist(chemin)) and not importe(RACINE / p["fbx"], JEU + "/Raccords", "SM_" + p["nom"], nanite=False, sol=True):
            continue
        maillage, origine = unreal.load_asset(chemin), unreal.load_asset("/Game/Ville/Meshes/SM_" + p["modele"])
        matieres = {str(m.get_editor_property("imported_material_slot_name")): m.get_editor_property("material_interface")
                    for m in origine.get_editor_property("static_materials")} if origine else {}
        cases = maillage.get_editor_property("static_materials")
        for k, m in enumerate(cases):
            nom = str(m.get_editor_property("imported_material_slot_name"))
            if matieres.get(nom):
                m.set_editor_property("material_interface", matieres[nom])
                cases[k] = m
            else:
                ECHECS.append(f"berge {p['nom']} : matière {nom} absente")
        maillage.set_editor_property("static_materials", cases, unreal.PropertyAccessChangeNotifyMode.NEVER)
        EAL.save_loaded_asset(maillage)
        if "U_" + p["nom"] not in present:
            a = acteurs().spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0))
            a.set_actor_label("U_" + p["nom"])
            c = a.get_component_by_class(unreal.StaticMeshComponent)
            c.set_static_mesh(maillage)
            c.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    les.save_current_level()
    ETAT["berge"] = cle
    note_etat()
    log("Vieux Carré : berge et ceinture posées,", len(pieces), "pièces")


def descs_du_niveau():
    d = unreal.WorldPartitionBlueprintLibrary.get_actor_descs()
    return d[-1] if isinstance(d, tuple) else d


# ------------------------------------------------------------------ niveau
def acteurs():
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def bp_instances():
    chemin = JEU + "/BP_SocleInstances"
    if EAL.does_asset_exist(chemin):
        return unreal.load_asset(chemin)
    f = unreal.BlueprintFactory()
    f.set_editor_property("parent_class", unreal.Actor)
    bp = AT.create_asset("BP_SocleInstances", JEU, unreal.Blueprint, f)
    sub = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    handles = sub.k2_gather_subobject_data_for_blueprint(bp)
    p = unreal.AddNewSubobjectParams(parent_handle=handles[0], new_class=unreal.HierarchicalInstancedStaticMeshComponent, blueprint_context=bp)
    h, _ = sub.add_new_subobject(p)
    sub.rename_subobject(h, "Instances")
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    return bp


def objet(mesh, lieu, rotation):
    """Acteur maillage (spawn_actor_from_object ne fait rien en commandlet)."""
    a = acteurs().spawn_actor_from_class(unreal.StaticMeshActor, lieu, rotation)
    a.static_mesh_component.set_static_mesh(mesh)
    return a


def toujours_charge(a):
    a.set_editor_property("is_spatially_loaded", False)


def etiquette(a, ident, nom):
    a.set_actor_label(f"socle_{ident}_{nom}")
    a.set_folder_path(f"Socle/{ident}")


def instances(ident, nom, mesh, transforms, collision=True, visible=True, pietons_seuls=False, lointain=False, donnees=None, loin_cm=0, matieres=None):
    """transforms : liste de (position Unreal, rotation, échelle). lointain : entre dans les vues lointaines (HLOD).
    donnees : une valeur par copie (donnée n° 0) ; loin_cm : non affiché au-delà ; matieres : {rang de l'emplacement: matière}."""
    cx = sum(t[0].x for t in transforms) / len(transforms)
    cy = sum(t[0].y for t in transforms) / len(transforms)
    cz = sum(t[0].z for t in transforms) / len(transforms)
    origine = unreal.Vector(cx, cy, cz)
    a = acteurs().spawn_actor_from_class(bp_instances().generated_class(), origine)
    classe = unreal.HierarchicalInstancedStaticMeshComponent
    # copies « statiques » : un composant mobile n'entre jamais dans les HLOD (changer la mobilité recrée le composant : relire ensuite)
    a.root_component.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    a.get_component_by_class(classe).set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    if not lointain:                                  # rochers, herbes, petits objets : rien au-delà de la distance de chargement
        a.set_editor_property("enable_auto_lod_generation", False)
    c = a.get_component_by_class(classe)
    c.set_static_mesh(mesh)
    # changer la collision recrée le composant : relire la référence après chaque réglage, sinon les copies partent dans l'ancien
    c = a.get_component_by_class(classe)
    if not collision:
        c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    elif pietons_seuls:                                # seul le canal Pawn est arrêté : les bateaux (canal Vehicle) passent
        c.set_collision_profile_name("BlockAll")
        c.set_collision_response_to_all_channels(unreal.CollisionResponseType.ECR_IGNORE)
        c.set_collision_response_to_channel(unreal.CollisionChannel.ECC_PAWN, unreal.CollisionResponseType.ECR_BLOCK)
    else:
        c.set_collision_profile_name("BlockAll")
    c = a.get_component_by_class(classe)
    if not visible:
        c.set_visibility(False)
        c.set_hidden_in_game(True)
    if loin_cm:
        a.get_component_by_class(classe).set_editor_property("instance_end_cull_distance", int(loin_cm))
        a.get_component_by_class(classe).set_editor_property("world_position_offset_disable_distance", 6000)
    if donnees:
        a.get_component_by_class(classe).set_editor_property("num_custom_data_floats", 1)
    for k, mat in (matieres or {}).items():
        a.get_component_by_class(classe).set_material(k, mat)
    c = a.get_component_by_class(classe)
    c.add_instances([unreal.Transform(location=unreal.Vector(p.x - cx, p.y - cy, p.z - cz), rotation=r, scale=s) for p, r, s in transforms], False, False)
    for k, v in enumerate(donnees or []):
        c.set_custom_data_value(k, 0, v, False)
    relu = a.get_component_by_class(classe).get_instance_count()
    if relu != len(transforms):
        ECHECS.append(f"{ident} {nom} : {relu} copies au lieu de {len(transforms)}")
    etiquette(a, ident, nom)
    return a


def supprime_acteurs(niveau, garder):
    """Retire d'un niveau World Partition les acteurs refusés par `garder(desc)` en supprimant leurs fichiers, le niveau déchargé
    (destroy_actor suivi d'un enregistrement ne supprime rien en commandlet). -> nombre d'acteurs retirés ; le niveau est rouvert."""
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level(niveau)
    paquets = [str(d.get_editor_property("actor_package")) for d in descs_du_niveau() if not garder(d)]
    if paquets:
        les.load_level("/Engine/Maps/Entry")
        unreal.SystemLibrary.collect_garbage()
        for p in paquets:
            if not p.startswith(JEU.replace("/Game/", "/Game/__ExternalActors__/") + "/"):
                raise RuntimeError("suppression refusée hors de la grande carte : " + p)
            (PROJET / "Content" / (p.replace("/Game/", "") + ".uasset")).unlink(missing_ok=True)
        unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous([JEU.replace("/Game/", "/Game/__ExternalActors__/")], True)
        les.load_level(niveau)
    return len(paquets)


def efface_blocs(ids, zones=()):
    """Retire les acteurs des blocs à refaire et les maillages des zones qui ont changé de place."""
    voulus = tuple(f"socle_{i}_" for i in ids) + tuple(f"socle_fixe_zone_{z}_" for z in zones)
    return supprime_acteurs(NIVEAU, lambda d: not str(d.get_editor_property("label")).startswith(voulus))


def zones_naturelles():
    """Zones naturelles posées par nature.py : ce que chacune remplace dans le socle (« monde » de monde/zones/<nn>_*/nature/unreal.json).
    -> [dict(zone, boite, emprise, modeles, sol)] ; boîtes en mètres de la carte."""
    if ZONES_NAT:
        return ZONES_NAT[0]
    L = []
    for f in sorted((RACINE / "monde" / "zones").glob("*/nature/unreal.json")):
        m, num = lire(f).get("monde", {}), f.parent.parent.name[:2]
        pose = lire(RACINE / "out" / "zones" / num / "ue" / "pose" / "pose.json")
        sol = f"/Game/Nature/Z{num}/MI_NatSol"
        if m.get("actif") and pose and EAL.does_asset_exist(sol):
            L.append(dict(zone=num, boite=pose["boite"], emprise=pose["emprise_sol"], modeles=sorted(m.get("remplace", [])), sol=sol))
    ZONES_NAT.append(L)
    return L


ZONES_NAT = []


def nature_du_bloc(ident):
    """Zones naturelles qui touchent ce bloc."""
    x0, y0, x1, y1 = MAN["blocs"][ident]["boite"]
    return [z for z in zones_naturelles() if x1 > z["emprise"][0] and x0 < z["emprise"][2] and y1 > z["emprise"][1] and y0 < z["emprise"][3]]


def remplace(zones, modele, x, y):
    return any(modele in z["modeles"] and z["boite"][0] <= x <= z["boite"][2] and z["boite"][1] <= y <= z["boite"][3] for z in zones)


def hasard(x, y, k):
    """Nombre de 0 à 1 fixé par la position (même carte, mêmes arbres)."""
    v = math.sin(round(x, 2) * 12.9898 + round(y, 2) * 78.233 + k * 37.719) * 43758.5453
    return v - math.floor(v)


def plantes(ident, nom, modele, e, grp, nature, collision, loin, troncs):
    """Les copies d'une plante ou d'un rocher provisoire, avec les maillages des quartiers. -> nombre d'acteurs, ou None si un maillage manque."""
    P = PLANTES[modele]
    M = [unreal.load_asset(c) for c in P["mailles"]]
    if any(m is None for m in M):
        return None
    H = [max(0.05, m.get_bounding_box().max.z / 100.0) for m in M]
    bas, haut = P["echelle"]
    nt, rayon = P.get("touffe", (1, 0.0))
    lots = {k: ([], []) for k in range(len(M))}
    for x, y, z, cap, a_, b_, c_ in grp["poses"]:
        if remplace(nature, modele, x, y):
            continue
        voulue = c_ if grp["mode"] == "dim" else a_ * e["dim"][2]
        for j in range(nt):
            r, t = rayon * math.sqrt(hasard(x, y, 9 + 7 * j)), 2 * math.pi * hasard(x, y, 10 + 7 * j)
            k = int(hasard(x, y, 1 + 7 * j) * len(M)) % len(M)
            if P.get("taille") == "echelle":
                ech = bas + (haut - bas) * hasard(x, y, 2 + 7 * j)
            else:
                ech = min(haut, max(bas, voulue / H[k] * (0.88 + 0.24 * hasard(x, y, 2 + 7 * j))))
            lots[k][0].append((ue(x + r * math.cos(t), y + r * math.sin(t), z - P.get("enfonce", 0.0) * H[k] * ech), cap_ue(cap + 360.0 * hasard(x, y, 3 + 7 * j)),
                               unreal.Vector(ech, ech, ech)))
            if "teinte" in P:
                lots[k][1].append(P["teinte"][0] + (P["teinte"][1] - P["teinte"][0]) * hasard(x, y, 4 + 7 * j))
            if collision and "tronc" in P and j == 0:       # cylindre du moteur : 1 m de haut et de diamètre
                h = min(4.0, 0.9 * H[k] * ech)
                troncs.append((ue(x, y, z + h / 2 - 0.3), cap_ue(0.0), unreal.Vector(2 * P["tronc"] * ech, 2 * P["tronc"] * ech, h)))
    n = 0
    for k, (T, D) in lots.items():
        if T:
            instances(ident, f"{nom}_v{k}", M[k], T, collision=False, lointain=loin, donnees=D, loin_cm=0 if loin else 100 * P.get("loin_m", 0))
            n += 1
    return n


RUES = {}


def rue_proche(x, y):
    """Direction (radians, carte) de la rue ou du chemin le plus proche à moins de 60 m, sinon None."""
    if not RUES:
        m = lire(RACINE / "out" / "carte" / "monde.json")
        for cle in ("routes", "rues", "chemins", "reseau", "rues_villages", "sentiers"):
            for ligne in m.get(cle, []):
                pts = ligne.get("pts", []) if isinstance(ligne, dict) else ligne
                for a, b in zip(pts[:-1], pts[1:]):
                    n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / 4))
                    for k in range(n):
                        px, py = a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n
                        RUES.setdefault((int(px // 30), int(py // 30)), []).append((px, py))
    i, j = int(x // 30), int(y // 30)
    pres = [p for u in range(i - 2, i + 3) for v in range(j - 2, j + 3) for p in RUES.get((u, v), ())]
    if not pres:
        return None
    px, py = min(pres, key=lambda p: (p[0] - x) ** 2 + (p[1] - y) ** 2)
    return math.atan2(py - y, px - x)


TEINTES = {}


def teintes(mesh, k):
    """Matières à mettre pour la paire de façade k : {rang: matière}, vide si le maillage n'a ni mur ni volet à teinter."""
    if (mesh, k) not in TEINTES:
        F, d = REMPLACE.get("facades", {}), {}
        for rang, sm in enumerate(mesh.get_editor_property("static_materials")):
            mi = sm.get_editor_property("material_interface")
            for n in F["paires"][k] if F and mi else ():
                if mi.get_name().startswith("MI_gd_" + n.split("_")[0] + "_"):
                    d[rang] = unreal.load_asset(F["dossier"] + n)
        TEINTES[mesh, k] = {r: m for r, m in d.items() if m}
    return TEINTES[mesh, k]


def batiments(ident, nom, modele, grp, loin):
    """Les bâtiments provisoires d'un modèle, remplacés par ceux des quartiers, la façade vers la rue. -> nombre d'acteurs, ou None s'il manque un maillage."""
    B, lots, murs = BATIS[modele], {}, []
    fiches = [(q, [unreal.load_asset(c) for c in q["parties"]]) for q in B["variantes"]]
    nord = [(q, [unreal.load_asset(c) for c in q["parties"]]) for q in B.get("nord", [])] or fiches
    if any(m is None for _, ms in fiches + nord for m in ms):
        return None
    for x, y, z, cap, a_, b_, c_ in grp["poses"]:
        choix = nord if y > REMPLACE.get("nord_y", 1e9) else fiches
        t, k = hasard(x, y, 1) * sum(q.get("poids", 1) for q, _ in choix), 0
        while k < len(choix) - 1 and t >= choix[k][0].get("poids", 1):
            t -= choix[k][0].get("poids", 1)
            k += 1
        q, ms = choix[k]
        ech = q["echelle"]
        boite = ms[0].get_bounding_box()
        large, creux = (boite.max.x - boite.min.x) / 100 * ech, (boite.max.y - boite.min.y) / 100 * ech
        if B.get("libre"):
            c = cap
        else:
            rue = rue_proche(x, y)
            rue = cap - math.pi / 2 if rue is None else rue
            # façades possibles : dans l'axe du terrain provisoire, sans le mettre en travers
            angles = (0, 2) if large < 0.8 * creux and a_ > 1.2 * b_ else (1, 3) if large > 1.25 * creux and a_ > 1.2 * b_ else (0, 1, 2, 3)
            c = max((cap + i * math.pi / 2 for i in angles), key=lambda f: math.cos(f - rue)) + math.pi / 2
        mir = -1.0 if q.get("miroir") and hasard(x, y, 5) < 0.5 else 1.0
        # le milieu de l'emprise va sur le milieu du modèle provisoire (y du maillage = -y de la carte)
        mx, my = mir * ech * (boite.max.x + boite.min.x) / 200, -ech * (boite.max.y + boite.min.y) / 200
        px, py = x - (mx * math.cos(c) - my * math.sin(c)), y - (mx * math.sin(c) + my * math.cos(c))
        T = (ue(px, py, z + q.get("hausse", 0.0)), cap_ue(c), unreal.Vector(mir * ech, ech, ech))
        paires = REMPLACE.get("facades", {}).get("paires", [])
        t = min(int(hasard(x, y, 7) * len(paires)), len(paires) - 1) if paires else -1
        for m in ms:
            lots.setdefault((m, t if t >= 0 and teintes(m, t) else -1), []).append(T)
        haut = boite.max.z / 100 * ech
        murs.append((ue(x, y, z + haut / 2), cap_ue(c), unreal.Vector(0.94 * large, 0.94 * creux, haut)))
    for (m, t), T in lots.items():
        instances(ident, f"{nom}_{m.get_name()[3:]}" + (f"_f{t}" if t >= 0 else ""), m, T, collision=False, matieres=teintes(m, t) if t >= 0 else None,
                  lointain=loin and not any(q in m.get_name() for q in ("__verre", "_int", "vegetation")))        # de loin : les murs et les toits seulement
    if murs:
        instances(ident, nom + "_murs", unreal.load_asset("/Engine/BasicShapes/Cube"), murs, visible=False)
    return len(lots) + bool(murs)


def sans_collision(comp):
    """Une eau ne se heurte pas. Sans « use_default_collision » à faux, le réglage est perdu à l'enregistrement (la collision du maillage revient) et les
    pieds de la marcheuse, posés par un tir sur les triangles, se tenaient sur la nappe."""
    comp.set_editor_property("use_default_collision", False)
    comp.set_collision_profile_name("NoCollision")


def pose_bloc(ident):
    b = MAN["blocs"][ident]
    nature = nature_du_bloc(ident)
    d = SOCLE / "blocs" / ident
    x0, y0, x1, y1 = b["boite"]
    n = 0
    for partie in ("terrain", "eau", "glace"):
        if (f"{ident}/glace" not in MEMO_M) if partie == "glace" else partie not in b["empreintes"]:
            continue
        mesh = unreal.load_asset(f"{SM}/Blocs/SM_{partie}_{ident.replace('-', 'm')}")
        if mesh is None:
            continue
        a = objet(mesh, ue(x0, y0, 0), cap_ue(0.0))
        toujours_charge(a)                             # le relief et l'eau se voient de loin ; Nanite en fait les niveaux de détail
        if partie == "terrain":
            a.static_mesh_component.set_material(0, unreal.load_asset(nature[0]["sol"] if nature else MAT + "/M_SocleSol"))
        if partie == "glace":                          # le sol du lac gelé : invisible, seulement pour marcher dessus
            a.set_actor_hidden_in_game(True)
            a.static_mesh_component.set_visibility(False)
            a.set_editor_property("enable_auto_lod_generation", False)
        if partie == "eau":
            comp = a.static_mesh_component
            sans_collision(comp)
            for k, nom_slot in enumerate(comp.get_material_slot_names()):   # une matière par genre d'eau, sur l'acteur (le maillage n'est pas réimporté)
                mm = unreal.load_asset(MAT + "/M_SocleEau_" + str(nom_slot).split(".")[0].replace("socle_eau_", ""))
                if mm:
                    comp.set_material(k, mm)
        etiquette(a, ident, partie)
        n += 1
    n += voie_posee(ident, x0, y0)
    poses = lire(d / "poses.json", {})
    for modele, l in lire(d / "vegetation.json", {}).items():
        poses["sous_etage_" + modele] = {"mode": "echelle", "modele": modele, "poses": [[x, y, z, cap, e, e, e] for x, y, z, cap, e in l]}
    troncs = []
    for nom, grp in poses.items():
        modele = grp.get("modele", nom)
        e = CAT.get(modele)
        # vues lointaines : bâtiments, ouvrages et arbres d'au moins 6 m ; le reste disparaît à la distance de chargement
        loin = bool(e) and (e["categorie"] in ("bati", "ouvrage", "public") and e["dim"][2] >= 2.0 or e["categorie"] == "vegetation" and e["dim"][2] >= 6.0)
        if e and modele in PLANTES:
            faits = plantes(ident, nom, modele, e, grp, nature, e["collision"] and not nom.startswith("sous_etage"), loin, troncs)
            if faits is not None:
                n += faits
                continue
        if e and modele in BATIS:
            faits = batiments(ident, nom, modele, grp, loin)
            if faits is not None:
                n += faits
                continue
        mesh = unreal.load_asset(f"{MODELES}/SM_{modele}")
        if e is None or mesh is None:
            ECHECS.append(f"{ident} : pas de maillage pour {modele}")
            continue
        T = []
        for x, y, z, cap, a_, b_, c_ in grp["poses"]:
            if remplace(nature, modele, x, y):
                continue
            if grp["mode"] == "dim":
                ech = unreal.Vector(a_ / e["dim"][0], b_ / e["dim"][1], c_ / e["dim"][2])
            else:
                ech = unreal.Vector(a_, a_, a_)
            T.append((ue(x, y, z), cap_ue(cap), ech))
        if not T:
            continue
        instances(ident, nom, mesh, T, collision=e["collision"] and not nom.startswith("sous_etage"), lointain=loin)
        n += 1
    if troncs:                     # les arbres se heurtent par leur tronc, pas par leur feuillage
        instances(ident, "troncs", unreal.load_asset("/Engine/BasicShapes/Cylinder"), troncs, visible=False)
        n += 1
    lim = lire(d / "limites.json", [])
    if lim:                        # murs invisibles de profondeur : arrêtent le marcheur, laissent passer les bateaux
        cube = unreal.load_asset("/Engine/BasicShapes/Cube")
        T = [(ue(x, y, (bas + haut) / 2), cap_ue(ang), unreal.Vector(lon, 0.5, haut - bas)) for x, y, ang, lon, bas, haut in lim]
        instances(ident, "limites", cube, T, visible=False, pietons_seuls=True)
        n += 1
    return n


def empreintes_de(ident):
    e = dict(MAN["blocs"][ident]["empreintes"])
    for k in ("vie", "sons", "lumieres", "lignes"):                 # données seules : pas d'acteur à refaire
        e.pop(k, None)
    nature = nature_du_bloc(ident)
    if nature:                                                      # la zone change ce qu'elle remplace : le bloc est reposé
        e["nature"] = json.dumps(nature, sort_keys=True)
    return e


def copie_donnees():
    """Vie, sons, lumières et objets cassables de chaque bloc, pour le jeu : Data/monde/."""
    d = PROJET / "Data" / "monde"
    d.mkdir(parents=True, exist_ok=True)
    for ident, b in MAN["blocs"].items():
        src = SOCLE / "blocs" / ident
        casse = {m: {"ids": g["ids"], "poses": g["poses"]} for m, g in lire(src / "poses.json", {}).items() if "ids" in g}
        data = {"vie": lire(src / "vie.json"), "sons": lire(src / "sons.json"), "lumieres": lire(src / "lumieres.json"), "cassables": casse}
        texte = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        f = d / f"{ident}.json"
        if not f.exists() or f.read_text(encoding="utf-8") != texte:
            f.write_text(texte, encoding="utf-8")
    for f in d.glob("*.json"):
        if f.stem not in MAN["blocs"] and f.stem != "monde":
            f.unlink()
    (d / "monde.json").write_text(json.dumps({"repere": R, "meteo": MAN.get("meteo"), "limites": MAN.get("limites"),
                                              "destruction": donnees.destruction()}, ensure_ascii=False), encoding="utf-8")


def fixes():
    """Ce qui ne dépend pas des blocs : Vieux Carré instancié, mer lointaine, bord du monde, départ, lumière."""
    # tout ce que le niveau contient, chargé ou non : un acteur spatial déjà posé ne doit pas être posé deux fois
    present = {str(d.get_editor_property("label")) for d in descs_du_niveau()}
    v = CFG["vieux_carre"]
    if v["actif"] and "socle_fixe_vieux_carre" not in present:
        try:
            a = acteurs().spawn_actor_from_class(unreal.LevelInstance, unreal.Vector(0, 0, 0))
            a.set_editor_property("world_asset", unreal.load_asset(VILLE_COPIE if EAL.does_asset_exist(VILLE_COPIE) else v["niveau"]))
            a.set_actor_label("socle_fixe_vieux_carre")    # laisser « spatially loaded » : sinon toute la ville resterait chargée partout
        except Exception as e:
            ECHECS.append("Vieux Carré non instancié : " + str(e)[:150])
    if "socle_fixe_depart" not in present:       # au bord de la grande carte, près de la ville
        q = CFG["vues"][0]
        a = acteurs().spawn_actor_from_class(unreal.PlayerStart, ue(q["xy"][0], q["xy"][1], 12.0), cap_ue(0))
        a.set_editor_property("is_spatially_loaded", False)
        a.set_actor_label("socle_fixe_depart")
    x0, y0, x1, y1 = MAN["limites"]["bord_du_monde"]
    cube = unreal.load_asset("/Engine/BasicShapes/Cube")
    if "socle_fixe_bord_0" not in present:
        for i, (x, y, lon, ang) in enumerate((((x0 + x1) / 2, y0, x1 - x0, 0.0), ((x0 + x1) / 2, y1, x1 - x0, 0.0),
                                              (x0, (y0 + y1) / 2, y1 - y0, math.pi / 2), (x1, (y0 + y1) / 2, y1 - y0, math.pi / 2))):
            a = objet(cube, ue(x, y, 400), cap_ue(ang))
            a.set_actor_scale3d(unreal.Vector(lon, 2, 1000))
            a.static_mesh_component.set_collision_profile_name("BlockAll")
            a.set_actor_hidden_in_game(True)
            a.static_mesh_component.set_visibility(False)
            toujours_charge(a)
            a.set_actor_label(f"socle_fixe_bord_{i}")
    if "socle_fixe_mer" not in present:          # la mer lointaine, sous les maillages d'eau des blocs ; à comparer au décor de la ville
        plan = unreal.load_asset("/Engine/BasicShapes/Plane")
        a = objet(plan, ue((x0 + x1) / 2, (y0 + y1) / 2, -1.5), cap_ue(0.0))
        a.set_actor_scale3d(unreal.Vector((x1 - x0) * 1.5, (y1 - y0) * 1.5, 1))
        a.static_mesh_component.set_material(0, unreal.load_asset(MAT + "/M_SocleEau_mer"))
        # elle garde sa collision : à -1,5 m sous la surface, c'est le plancher de secours là où le fond de la carte plonge
        a.set_editor_property("is_spatially_loaded", False)
        a.set_actor_label("socle_fixe_mer")
    if v["actif"]:
        # La ville règle une exposition manuelle pour ses rues étroites (volume global, priorité 0) : trop claire en campagne. Un volume sans limite
        # (0,1) l'abaisse partout, un volume borné sur la ville (0,15) la lui rend, avec 120 m de fondu ; les volumes PP_Zone_* et PP_Nuit passent au-dessus.
        x0v, y0v, x1v, y1v = v["emprise_terre"]
        boite = (100 * x0v, -100 * y1v, -2000.0, 100 * x1v, -100 * v["emprise_eau"][1], 3500.0)
        for nom, biais, borne, priorite_pp in (("socle_fixe_expo_campagne", EXPO_CAMPAGNE, False, 0.1), ("socle_fixe_expo_ville", 11.05, True, 0.15)):
            if nom in present:
                continue
            centre = unreal.Vector((boite[0] + boite[3]) / 2, (boite[1] + boite[4]) / 2, (boite[2] + boite[5]) / 2)
            a = acteurs().spawn_actor_from_class(unreal.PostProcessVolume, centre)
            a.set_actor_label(nom)
            if borne:                                   # le volume neuf est un cube de 2 m
                a.set_actor_scale3d(unreal.Vector((boite[3] - boite[0]) / 200.0, (boite[4] - boite[1]) / 200.0, (boite[5] - boite[2]) / 200.0))
            for k, val in (("unbound", not borne), ("priority", priorite_pp), ("blend_radius", 12000.0), ("blend_weight", 1.0), ("is_spatially_loaded", False)):
                a.set_editor_property(k, val)
            st = a.get_editor_property("settings")
            for k, val in (("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL), ("auto_exposure_bias", biais)):
                st.set_editor_property("override_" + k, True)
                st.set_editor_property(k, val)
            a.set_editor_property("settings", st)
    if not v["actif"] and "socle_fixe_soleil" not in present:
        s = acteurs().spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 50000), unreal.Rotator(roll=0, pitch=-42, yaw=35))
        s.set_actor_label("socle_fixe_soleil")
        for classe, nom in ((unreal.SkyAtmosphere, "ciel"), (unreal.SkyLight, "ambiance")):
            acteurs().spawn_actor_from_class(classe, unreal.Vector(0, 0, 0)).set_actor_label("socle_fixe_" + nom)


def places_des_zones():
    """{zone: ce qui décide de la pose de ses maillages}, à comparer au dernier état posé."""
    return {i: json.dumps([z.get(k) for k in ("u", "v", "z", "cap", "maillages")], sort_keys=True)
            for i, z in lire(PROJET / "Data" / "zones.json", {"zones": {}})["zones"].items() if z.get("actif") and z.get("maillages")}


def zones_posees():
    """Maillages des zones faites à part (Data/zones.json), posés à leur place ; le reste d'une zone est posé en jeu par son greffon.
    Les points (u, v) sont dans le repère de la ville, cap en degrés, sens direct."""
    present = {str(d.get_editor_property("label")) for d in descs_du_niveau()}
    for ident, z in lire(PROJET / "Data" / "zones.json", {"zones": {}})["zones"].items():
        m = z.get("maillages")
        if not z.get("actif") or not m:
            continue
        n = 0
        for chemin in EAL.list_assets(m["dossier"], recursive=False):
            nom = chemin.rsplit("/", 1)[-1].split(".")[0]
            court = nom[3:] if nom.startswith("SM_") else nom
            label = f"socle_fixe_zone_{ident}_{court}"
            if not court.startswith(tuple(m["debuts"])) or court in m.get("sauf", []) or label in present:
                continue
            actif = unreal.load_asset(chemin)
            if not isinstance(actif, unreal.StaticMesh):
                continue
            a = acteurs().spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(100 * z["u"], -100 * z["v"], 100 * z["z"]),
                                                unreal.Rotator(roll=0, pitch=0, yaw=-z["cap"]))
            a.set_actor_label(label)
            a.set_folder_path("Zones/" + ident)
            c = a.get_component_by_class(unreal.StaticMeshComponent)
            c.set_static_mesh(actif)
            c.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
            if court.startswith(tuple(m.get("sans_collision", []))):   # des débuts de noms (« mt_eau_ »), comme « debuts »
                sans_collision(c)
                c.set_editor_property("cast_shadow", False)
            n += 1
        log("zone", ident, ":", n, "maillages posés")
    ETAT["zones"] = places_des_zones()


def regle_lointains():
    """Vues lointaines (HLOD) : couche instanciée, cases de 512 m ; la couche « fusionnée » (parente) n'est pas construite."""
    for o in unreal.ObjectIterator(unreal.WorldPartitionRuntimeHashSet):
        if "{0}.{0}".format(NIVEAU.rsplit("/", 1)[-1]) not in o.get_path_name():
            continue
        partition = o.get_editor_property("runtime_partitions")[0]
        for st in partition.get_editor_property("hlod_setups"):
            nom = str(st.get_editor_property("name"))
            couches = [c for c in st.get_editor_property("hlod_layers") if c]
            pl = st.get_editor_property("partition_layer")
            genre = pl.get_class().get_name() if pl else None
            log("HLOD :", nom, genre, [c.get_name() for c in couches])
            if genre != "RuntimePartitionLHGrid":       # la couche « fusionnée », toujours chargée : rien à régler
                continue
            pl.set_editor_property("cell_size", int(HLOD_CASE_CM))
            pl.set_editor_property("loading_range", int(HLOD_PORTEE_CM))
            log("HLOD", nom, ": cases de %d m, chargées jusqu'à %d m" % (HLOD_CASE_CM / 100, HLOD_PORTEE_CM / 100))
            for c in couches:
                try:
                    if c.get_editor_property("parent_layer"):
                        c.set_editor_property("parent_layer", None)
                        EAL.save_loaded_asset(c)
                except Exception as e:
                    log("HLOD : couche parente non retirée :", str(e)[:120])


def eaux_inertes():
    """Reprise, une fois, des eaux posées avant que « sans collision » ne soit enregistré."""
    if ETAT.get("eaux_inertes"):
        return
    W = unreal.WorldPartitionBlueprintLibrary
    zones = [(i, tuple(z["maillages"].get("sans_collision", []))) for i, z in lire(PROJET / "Data" / "zones.json", {"zones": {}})["zones"].items()
             if z.get("maillages")]

    def est_eau(label):
        if label.startswith("socle_fixe_zone_"):
            return any(label.startswith(f"socle_fixe_zone_{i}_{d}") for i, debuts in zones for d in debuts)
        return label.startswith("socle_") and not label.startswith("socle_fixe") and label.endswith("_eau")

    voulus = {str(d.get_editor_property("label")): d.get_editor_property("guid") for d in descs_du_niveau()}
    voulus = {n: g for n, g in voulus.items() if est_eau(n)}
    W.load_actors(list(voulus.values()))
    n = 0
    for a in acteurs().get_all_level_actors():
        if a.get_actor_label() in voulus and isinstance(a, unreal.StaticMeshActor):
            c = a.static_mesh_component
            if c.get_collision_enabled() != unreal.CollisionEnabled.NO_COLLISION:
                a.modify()
                sans_collision(c)
                n += 1
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    ETAT["eaux_inertes"] = True
    note_etat()
    log("eaux rendues sans collision :", n, "sur", len(voulus))


def fuite_ciel():
    """Règle la fuite de ciel des deux volumes d'exposition, y compris déjà posés (VC_FUITE_CIEL pour essayer une autre valeur)."""
    voulu = {"socle_fixe_expo_campagne": FUITE_CIEL, "socle_fixe_expo_ville": 0.0}
    W = unreal.WorldPartitionBlueprintLibrary
    guids = [d.get_editor_property("guid") for d in descs_du_niveau() if str(d.get_editor_property("label")) in voulu]
    W.load_actors(guids)
    n = 0
    for a in acteurs().get_all_level_actors():
        if a.get_actor_label() not in voulu or not isinstance(a, unreal.PostProcessVolume):
            continue
        v, st = voulu[a.get_actor_label()], a.get_editor_property("settings")
        if st.get_editor_property("override_lumen_skylight_leaking") and abs(st.get_editor_property("lumen_skylight_leaking") - v) < 1e-4:
            continue
        a.modify()
        st.set_editor_property("override_lumen_skylight_leaking", True)
        st.set_editor_property("lumen_skylight_leaking", v)
        a.set_editor_property("settings", st)
        n += 1
    if n:
        unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    log("fuite de ciel en campagne :", FUITE_CIEL, "-", n, "volume(s) réglé(s)")


def niveau():
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if EAL.does_asset_exist(NIVEAU) and not ETAT.get("niveau_commence"):      # reste d'un essai interrompu avant tout réglage
        (PROJET / "Content" / (NIVEAU.replace("/Game/", "") + ".umap")).unlink(missing_ok=True)
        for d in ("__ExternalActors__", "__ExternalObjects__"):
            shutil.rmtree(PROJET / "Content" / d / NIVEAU.replace("/Game/", ""), ignore_errors=True)
        unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous([JEU], True)
    neuf = not EAL.does_asset_exist(NIVEAU)
    if neuf:
        les.new_level(NIVEAU, True)
        ETAT["blocs"] = {}
        for o in unreal.ObjectIterator(unreal.WorldPartitionRuntimeHashSet):
            if "{0}.{0}".format(NIVEAU.rsplit("/", 1)[-1]) not in o.get_path_name():
                continue
            g = o.get_editor_property("runtime_partitions")[0].get_editor_property("main_layer")
            g.set_editor_property("cell_size", int(CASE_CM))
            g.set_editor_property("loading_range", int(PORTEE_CM))
            log("streaming : cases de %d m, chargées jusqu'à %d m" % (CASE_CM / 100, PORTEE_CM / 100))
        les.save_current_level()
        ETAT["niveau_commence"] = True
        note_etat()
    version = [POSE_VERSION, hashlib.sha1(json.dumps(REMPLACE, sort_keys=True).encode()).hexdigest()[:12]]
    if ETAT.get("pose_version") != version and ETAT["blocs"]:
        anciens = list(ETAT["blocs"])
        log("pose changée : blocs à reposer :", len(anciens))
        ETAT["blocs"] = {i: None for i in anciens}
    ETAT["pose_version"] = version
    a_faire = [i for i in sorted(MAN["blocs"], key=priorite) if (not CHOIX or i in CHOIX) and ETAT["blocs"].get(i) != empreintes_de(i)]
    attente = [i for i in a_faire if not maillages_prets(i)]
    if attente:
        log("blocs qui attendent leurs maillages :", len(attente))
    a_faire = [i for i in a_faire if i not in set(attente)]
    partis = [i for i in ETAT["blocs"] if i not in MAN["blocs"]]
    refaits = [] if neuf else partis + a_faire          # y compris les restes d'une pose interrompue
    places, avant = places_des_zones(), ETAT.get("zones", {})
    changees = [] if neuf else [i for i in sorted(set(places) | set(avant)) if places.get(i) != avant.get(i)]
    if refaits or changees:                            # une zone déplacée ou retirée : ses anciens maillages partent aussi
        log("acteurs retirés :", efface_blocs(refaits, changees), "; zones à reposer :", changees)
    elif not neuf:
        les.load_level(NIVEAU)
    for i in partis:
        del ETAT["blocs"][i]
    log("blocs à poser :", len(a_faire), "sur", len(MAN["blocs"]))
    regle_lointains()
    fixes()
    if not ESSAI:
        zones_posees()
        eaux_inertes()
    fuite_ciel()
    for k, ident in enumerate(a_faire, 1):
        pose_bloc(ident)
        ETAT["blocs"][ident] = empreintes_de(ident)
        if k % 25 == 0 or k == len(a_faire):
            les.save_current_level()
            unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
            note_etat()
            unreal.SystemLibrary.collect_garbage()
            log("blocs posés :", k)
    les.save_current_level()
    note_etat()
    if not ESSAI:
        copie_donnees()


# ------------------------------------------------------------------ contrôles dans le moteur
def controles():
    """Sol présent sous les points de vue, objets posés au-dessus du vide, acteurs par bloc, lumières en double."""
    monde = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    res = {"sol_sous_les_vues": {}, "soleils": 0, "echecs": ECHECS}
    descs = unreal.WorldPartitionBlueprintLibrary.get_actor_descs()
    descs = descs[-1] if isinstance(descs, tuple) else descs
    res["acteurs"] = len(descs)
    for v in CFG["vues"]:
        p = ue(v["xy"][0], v["xy"][1], 0)
        ident = next((i for i, b in MAN["blocs"].items() if b["boite"][0] <= v["xy"][0] < b["boite"][2] and b["boite"][1] <= v["xy"][1] < b["boite"][3]), None)
        if ident:
            guids = [d.get_editor_property("guid") for d in descs if str(d.get_editor_property("label")).startswith(f"socle_{ident}_terrain")]
            if guids:
                unreal.WorldPartitionBlueprintLibrary.load_actors(guids)
        hit = unreal.SystemLibrary.line_trace_single(monde, unreal.Vector(p.x, p.y, 200000), unreal.Vector(p.x, p.y, -50000),
                                                     unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], unreal.DrawDebugTrace.NONE, True)
        res["sol_sous_les_vues"][v["id"]] = round(hit.to_tuple()[4].z / 100.0, 2) if hit else None
    res["soleils"] = sum(isinstance(a, unreal.DirectionalLight) for a in acteurs().get_all_level_actors())
    (SOCLE / "controles_ue.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    log("contrôles :", json.dumps(res, ensure_ascii=False)[:600])


# ------------------------------------------------------------------ captures (éditeur avec fenêtre)
def captures():
    sortie = SOCLE / "captures"
    sortie.mkdir(parents=True, exist_ok=True)
    vues = list(CFG["vues"])
    sub = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    etat = {"i": 0, "t": 0}

    def tic(dt):
        etat["t"] += 1
        i, t = etat["i"], etat["t"]
        if i >= len(vues):
            unreal.unregister_slate_post_tick_callback(poignee)
            unreal.SystemLibrary.quit_editor()
            return
        v = vues[i]
        monde = sub.get_editor_world()
        p = ue(v["xy"][0], v["xy"][1], 0)
        if t == 2:
            unreal.WorldPartitionBlueprintLibrary.load_actors([d.get_editor_property("guid") for d in descs
                                                               if str(d.get_editor_property("label")).startswith(proches(v["xy"]))])
        elif t == 120:
            hit = unreal.SystemLibrary.line_trace_single(monde, unreal.Vector(p.x, p.y, 200000), unreal.Vector(p.x, p.y, -50000),
                                                         unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], unreal.DrawDebugTrace.NONE, True)
            z = (hit.to_tuple()[4].z if hit else 0) + v["hauteur"] * 100
            sub.set_level_viewport_camera_info(unreal.Vector(p.x, p.y, z), unreal.Rotator(roll=0, pitch=-20 if v["hauteur"] > 50 else 0,
                                                                                          yaw=math.degrees(R["theta"]) - v["cap"]))
        elif t == 400:
            unreal.AutomationLibrary.take_high_res_screenshot(1600, 900, str(sortie / (v["id"] + ".png")))
        elif t == 520:
            etat["i"], etat["t"] = i + 1, 0

    def proches(xy):
        return tuple(f"socle_{i}_" for i, b in MAN["blocs"].items()
                     if abs((b["boite"][0] + 250) - xy[0]) < 1300 and abs((b["boite"][1] + 250) - xy[1]) < 1300)

    descs = unreal.WorldPartitionBlueprintLibrary.get_actor_descs()
    descs = descs[-1] if isinstance(descs, tuple) else descs
    poignee = unreal.register_slate_post_tick_callback(tic)


def main():
    if MAN is None:
        raise RuntimeError("pas de manifeste : lancer python tools/socle.py d'abord")
    if ESSAI and (not CHOIX or "formes" in ETAPES or "ville" in ETAPES):
        raise RuntimeError("essai : donner VC_SOCLE_BLOCS et VC_SOCLE=materiaux,maillages,niveau (les formes et la ville sont celles de la grande carte)")
    for nom, f in (("materiaux", materiaux), ("formes", formes), ("maillages", maillages), ("ville", ville), ("niveau", niveau), ("controles", controles),
                   ("captures", captures)):
        if nom in ETAPES:
            f()
    for e in ECHECS[:30]:
        log("ÉCHEC", e)
    log("fini,", len(ECHECS), "échecs")


if __name__ == "__main__":
    main()
