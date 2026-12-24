"""Matières des intérieurs (M19) : maîtres légers et instances `MI_i_*` (matières dessinées) et `MI_ph_*` (modèles Poly Haven). Appelé par commerces.py, rejouable.

M_Interieur       opaque : photo ou couleur de sommet `Col`, relief, rugosité, variation par copie (rnd), poussière sur les dessus. Quatre textures au plus, pas de parallaxe ni de météo :
                  moins cher que M_Surface, dont la patine de façade (coulures, pied de mur) tachait les boiseries.
M_InterieurLampe  ce qui éclaire : abat-jour de toile (dégradé), opaline, ampoule, flamme, écran.
M_InterieurCristal verre à boire, bocaux : masque tramé, donc compatible Nanite.
M_InterieurVitre  vitres des devantures et des vitrines : reflets, traces de doigts et coulures de nettoyage, plus visibles à contre-jour.
Textures : assets/interieurs (tools/assets.py --interieurs), assets/textures, et images dessinées par tools/commerces_atlas.py. Ce qui manque est remplacé par la couleur unie."""
import json
from pathlib import Path

import unreal

import materiaux_ue as MU
from graphe_mat import ECHECS, Graphe, X

TEXI = "/Game/Ville/Commerces/Textures"
BLANC, MASQUE, PLATE = f"{MU.TEXD}/T_Blanc", f"{MU.TEXD}/T_Masque", f"{MU.TEXD}/T_NormalePlate"
VERSION = 1                                                     # à augmenter quand un maître ou MATIERES change
DX = dict(srgb=False, compression_settings=MU.TC.TC_NORMALMAP, flip_green_channel=False)

# matière -> (dossier de texture, côté en mètres, réglages) ; Teinte 1 : la photo ne donne que le veinage, la couleur vient du maillage
MATIERES = {
    "i_bois": ("dark_wood", 1.1, dict(Contraste=.75, Rugosite=.55, Relief=.7, Poussiere=.5)),
    "i_vernis": ("dark_wood", 1.1, dict(Contraste=.6, Rugosite=.27, Relief=.25, Poussiere=.35)),
    "i_peint": ("painted_plaster_wall", 2.4, dict(Contraste=.25, Rugosite=.56, Relief=.12, Poussiere=.35, Usure=.2)),
    "i_mur": ("painted_plaster_wall", 2.0, dict(Contraste=.2, Rugosite=.85, Relief=.45, Usure=.2)),
    "i_brique": ("brick_wall_02", 1.5, dict(Teinte=.35, Contraste=1., Rugosite=.9, Relief=1.)),
    "i_papier0": ("@papier0", .56, dict(Contraste=.55, Rugosite=.7, Usure=.2)),
    "i_papier1": ("@papier1", .56, dict(Contraste=.7, Rugosite=.75, Usure=.2)),
    "i_velours": ("velour_velvet", .7, dict(Contraste=.8, Rugosite=.9, Relief=.7, Duvet=.5)),
    "i_tissu": ("quatrefoil_jacquard_fabric", .5, dict(Contraste=.35, Rugosite=.9, Relief=.55, Duvet=.2)),
    "i_rideau": ("quatrefoil_jacquard_fabric", .5, dict(Contraste=.45, Rugosite=.85, Relief=.6, Duvet=.3)),
    "i_feutre": ("velour_velvet", .25, dict(Contraste=.35, Rugosite=.95, Relief=.35, Duvet=.45)),
    "i_soie": (None, 1., dict(Rugosite=.38, Duvet=.3)),
    "i_plume": (None, 1., dict(Rugosite=.6, Duvet=.6)),
    "i_paille": ("quatrefoil_jacquard_fabric", .12, dict(Contraste=1.2, Rugosite=.7, Relief=1.)),
    "i_cuir": ("brown_leather", .8, dict(Contraste=.6, Rugosite=.5, Relief=.7)),
    "i_marbre": ("@marbre", 2., dict(Contraste=.8, Rugosite=.16, Poussiere=.2)),
    "i_parquet": ("herringbone_parquet", 2.2, dict(Teinte=0., Couleur=(.72, .9, 1.1), Rugosite=.75, Relief=.8, Usure=.6)),
    "i_plancher": ("wood_floor_worn", 2.4, dict(Teinte=0., Couleur=(.5, .8, 1.35), Rugosite=.85, Relief=.8, Usure=.6)),
    "i_poutre": ("weathered_planks", 2., dict(Teinte=0., Couleur=(.55, .42, .32), Rugosite=.9, Relief=1., Poussiere=.3)),
    "i_terre": ("floor_tiles_02", 3., dict(Contraste=.4, Rugosite=.6, Relief=.3, Poussiere=.3)),
    "i_carton": ("painted_plaster_wall", 1.2, dict(Contraste=.4, Rugosite=.9, Relief=.3)),
    "i_livre": ("@livres", 1., dict(Teinte=0., Rugosite=.5, Poussiere=.0)),
    "i_imprime": ("@imprimes", 1., dict(Teinte=0., Rugosite=.45)),
    "i_tapis": ("@tapis", 1., dict(Teinte=0., Rugosite=.95, Duvet=.25)),
    "i_email": (None, 1., dict(Rugosite=.16, Poussiere=.25)),
    "i_plastique": (None, 1., dict(Rugosite=.36, Poussiere=.4)),
    "i_ivoire": (None, 1., dict(Rugosite=.3)),
    "i_verre": (None, 1., dict(Rugosite=.06, Poussiere=.12)),
    "i_mat": (None, 1., dict(Rugosite=.85)),
    "i_cire": (None, 1., dict(Rugosite=.45, Duvet=.25)),
    "i_petale": (None, 1., dict(Rugosite=.7, Duvet=.45)),
    "i_fruit": (None, 1., dict(Rugosite=.38)),
    "i_laiton": (None, 1., dict(UseCol=0., Couleur=(.72, .47, .16), Metal=1., Rugosite=.27, Ternissure=.5)),
    "i_bronze": (None, 1., dict(UseCol=0., Couleur=(.26, .17, .1), Metal=1., Rugosite=.4, Ternissure=.5)),
    "i_acier": (None, 1., dict(UseCol=0., Couleur=(.62, .62, .61), Metal=1., Rugosite=.24, Ternissure=.3)),
    "i_zinc": (None, 1., dict(UseCol=0., Couleur=(.46, .48, .5), Metal=1., Rugosite=.45, Ternissure=.7)),
    "i_fer": (None, 1., dict(UseCol=0., Couleur=(.03, .03, .032), Metal=.4, Rugosite=.5)),
    "i_miroir": (None, 1., dict(UseCol=0., Couleur=(.86, .87, .86), Metal=1., Rugosite=.035, Ternissure=.12)),
}
# en nits, l'exposition d'intérieur étant réglée pour un blanc éclairé vers 2 : un abat-jour se lit sans brûler
LAMPES = {"i_abat": dict(Force=2.6, Degrade=1.), "i_opale": dict(Force=9.), "i_opale_verte": dict(Force=1.6), "i_ampoule": dict(Force=55.), "i_flamme": dict(Force=38.), "i_ecran": dict(Force=1.8)}


def maitre_interieur():
    m = MU.nouveau("M_Interieur")
    g = Graphe(m)
    uv = g.uv() * g.sp("Echelle", 1., "Aspect")
    col = g.lerp((1, 1, 1), MU.decode_col(g), g.sp("UseCol", 1., "Couleur")) * g.vp("Couleur", (1, 1, 1), "Couleur")
    t = g.tex("TexC", BLANC, "color", uv=uv)
    veine = g.lerp((1, 1, 1), t / g.vp("Moyenne", (1, 1, 1), "Couleur"), g.sp("Contraste", 1., "Couleur"))
    base = g.lerp(t * col, col * g.mx(veine, 0.05), g.sp("Teinte", 1., "Couleur"))
    arm = g.tex("TexR", MASQUE, "masks", uv=uv)
    p, nz = g.poswm(), X(g, g.n("VertexNormalWS")).b
    u = MU.lit_usure(g, MU.uv_monde(g, p, nz) * 0.45)              # quatre bruits cuits : taches, mains, voile
    rnd = g.inst1(6, 0.5)
    base = base * (1.0 + (rnd - 0.5) * g.sp("Variation", 0.12, "Couleur"))
    us, ter = g.sp("Usure", 0.15, "Vie"), g.sp("Ternissure", 0.0, "Vie")
    base = base * g.lerp((1, 1, 1), (.80, .75, .68), g.ss(.55, .95, u.r) * us)
    base = base * g.lerp((1, 1, 1), (.55, .48, .40), g.ss(.6, .95, u.g_) * ter)
    pous = g.sat(nz) * g.ss(.25, .85, u.b) * g.sp("Poussiere", 0.0, "Vie") * (0.35 + rnd * 0.9)       # jamais la même d'un meuble à l'autre
    base = g.lerp(base, (.36, .33, .29), g.sat(pous * 0.32))
    fr = g.n("Fresnel", exponent=3.0, base_reflect_fraction=0.0)
    base = base * (1.0 + X(g, fr) * g.sp("Duvet", 0.0, "Aspect") * 2.2)                               # tissus, velours : le bord s'éclaircit
    g.sortie("base", g.mn(base, 0.92))
    rug = arm.g_ * g.sp("Rugosite", 0.8, "Aspect") * g.lerp(0.82, 1.22, u.g_) + pous * 0.25 + g.ss(.6, .95, u.r) * ter * 0.2
    g.sortie("rug", g.sat(g.mx(rug, 0.03)))
    g.sortie("metal", g.lerp(g.sp("Metal", 0., "Aspect"), arm.b, g.sp("MetalTex", 0., "Aspect")) * (1.0 - g.sat(pous)))
    g.sortie("ao", g.lerp(1.0, arm.r, g.sp("OcclusionTex", 0., "Aspect")))
    n = g.tex("TexN", PLATE, "normal", uv=uv)
    g.sortie("normal", g.custom("return normalize(float3(N.xy * R, N.z));", {"N": n, "R": g.sp("Relief", 1., "Aspect")}, 3, "relief"))
    MU.fin(m)
    return m


def maitre_lampe():
    m = MU.nouveau("M_InterieurLampe")
    g = Graphe(m)
    nuit = g.mpc(f"{MU.MAT}/MPC_Ville", "Nuit")
    c, v, d = MU.decode_col(g), g.uv().g_, g.sp("Degrade", 0., "Aspect")
    # abat-jour : l'ampoule est à mi-hauteur, la toile s'assombrit vers les cerclages et l'on devine la trame
    halo = g.custom("float h = 1 - abs(frac(V) * 2 - 1); float t = 0.93 + 0.07 * sin(U * 900.0) * sin(V * 420.0); return (0.35 + 0.95 * pow(saturate(h), 0.8)) * t;", {"V": v, "U": g.uv().r}, 1, "toile")
    fr = X(g, g.n("Fresnel", exponent=1.5, base_reflect_fraction=0.0))
    force = g.sp("Force", 5., "Aspect") * g.lerp(1., 1.7, nuit) * g.lerp(1.0, halo, d) * g.lerp(1.15, 0.6, fr)
    g.sortie("emis", c * force * g.sp("Allumee", 1., "Aspect") * g.lerp((1, 1, 1), (1., .80, .55), d))
    g.sortie("base", c * 0.7)
    g.sortie("rug", 0.6)
    g.sortie("metal", 0.0)
    MU.fin(m)
    return m


def maitre_cristal():
    m = MU.nouveau("M_InterieurCristal", blend=unreal.BlendMode.BLEND_MASKED)
    g = Graphe(m)
    fr = X(g, g.n("Fresnel", exponent=2.5, base_reflect_fraction=0.06))
    op = g.sat(0.16 + fr * 1.1) * g.sp("Opacite", 1., "Aspect")
    g.sortie("masque", g.custom("float2 q = Parameters.SvPosition.xy + 5.588238 * float(View.StateFrameIndexMod8); return Op - frac(52.9829189 * frac(dot(q, float2(0.06711056, 0.00583715)))) + 0.3333;", {"Op": op}, 1, "trame"))
    g.sortie("base", MU.decode_col(g) * 0.55)
    g.sortie("rug", g.sp("Rugosite", .05, "Aspect"))
    g.sortie("metal", 0.0)
    g.sortie("specular", 0.9)
    MU.fin(m)
    return m


def maitre_vitre():
    """Comme M_Vitrine, avec des traces : voile de nettoyage en arcs, doigts à hauteur de main, un peu de poussière au bas."""
    m = MU.nouveau("M_InterieurVitre", blend=unreal.BlendMode.BLEND_TRANSLUCENT, deux_faces=True)
    g = Graphe(m)
    p, nz = g.poswm(), X(g, g.n("VertexNormalWS")).b
    u = MU.lit_usure(g, MU.uv_monde(g, p, nz) * 0.7)
    fr = X(g, g.n("Fresnel", exponent=5.0, base_reflect_fraction=0.04))
    trace = g.custom("float z = P.z - ObjZ; float main = exp(-pow((z - 125.0) / 38.0, 2)); float a = smoothstep(0.55, 0.95, U.g) * (0.35 + main); float b = smoothstep(0.6, 1.0, U.r) * 0.5;"
                     "float c = saturate(1.0 - z / 55.0) * (0.25 + 0.75 * U.b); return saturate(a * 0.55 + b * 0.4 + c * 0.5);",
                     {"P": p, "U": u, "ObjZ": 16.0}, 1, "traces")
    tr = trace * g.sp("Traces", 1., "Vie")
    g.sortie("opacite", g.sat(fr * 1.7 + 0.045 + tr * 0.075))
    g.sortie("base", g.lerp((.02, .025, .03), (.55, .54, .50), g.sat(tr * 0.8)))
    g.sortie("rug", 0.03 + tr * 0.22)
    g.sortie("metal", 0.0)
    g.sortie("specular", 0.8)
    MU.fin(m)
    return m


def textures(export):
    """Importe les images utiles ; rend {dossier: {C, N, R, arm}}."""
    I, V, A = MU.ASSETS / "interieurs" / "textures", MU.ASSETS / "textures", export / "textures"
    res = {}
    for nom in {t for t, _, _ in MATIERES.values() if t}:
        if nom[0] == "@":
            if (A / f"{nom[1:]}.png").exists():
                res[nom] = {"C": MU.importe(A / f"{nom[1:]}.png", TEXI, f"T_{nom[1:]}", **MU.REGL_COULEUR)}
        elif (I / nom / "diff.jpg").exists():
            d = I / nom
            res[nom] = {"C": MU.importe(d / "diff.jpg", TEXI, f"T_{nom}_C", **MU.REGL_COULEUR), "N": MU.importe(d / "nor_dx.jpg", TEXI, f"T_{nom}_N", **DX), "R": MU.importe(d / "arm.jpg", TEXI, f"T_{nom}_A", **MU.REGL_MASQUE)}
        elif (V / nom / "diff.jpg").exists():
            d = V / nom                                         # la ville en a déjà importé certaines : on les partage
            deja = lambda s, f, r: f"{MU.TEXD}/T_{nom}_{s}" if MU.EAL.does_asset_exist(f"{MU.TEXD}/T_{nom}_{s}") else MU.importe(d / f, TEXI, f"T_{nom}_{s}", **r) if (d / f).exists() else None
            res[nom] = {"C": deja("C", "diff.jpg", MU.REGL_COULEUR), "N": deja("N", "nor.jpg", MU.REGL_NORMALE)}
    return res


def prepare(man, export):
    """Maîtres, textures et instances ; rend {emplacement: chemin de l'instance}. Rien n'est refait si rien n'a changé."""
    moy = export / "textures" / "moyennes.json"
    moy = json.loads(moy.read_text(encoding="utf-8")) if moy.exists() else {}
    slots = sorted({s for i in man["maillages"].values() for s in i["materiaux"] if s.startswith(("i_", "ph_")) and s != "i_vitre"})
    temoin = MU.PROJET / "Intermediate" / "VC_tex" / "interieur_mat.json"
    fp = MU.zlib.crc32(repr((VERSION, MATIERES, LAMPES, man.get("textures"), slots, sorted(moy.items()), Path(__file__).read_text(encoding="utf-8"))).encode())
    chemins = {s: f"{MU.MAT}/MI_{s}" for s in slots}
    chemins["shopglass"] = chemins["i_vitre"] = f"{MU.MAT}/MI_i_vitre"
    if temoin.exists() and json.loads(temoin.read_text())["fp"] == fp and all(MU.EAL.does_asset_exist(c) for c in chemins.values()):
        return chemins
    ma, ml, mc, mv = maitre_interieur(), maitre_lampe(), maitre_cristal(), maitre_vitre()
    tex = textures(export)
    MU.instance("MI_i_vitre", mv, {}, {})
    for s in slots:
        if s in LAMPES:
            MU.instance(f"MI_{s}", ml, LAMPES[s], {})
        elif s == "i_cristal":
            MU.instance(f"MI_{s}", mc, {}, {})
        elif s in MATIERES:
            nom, cote, r = MATIERES[s]
            t = tex.get(nom, {})
            p = dict(r, Echelle=1. / cote)
            if not t:
                p["Teinte"] = 1.
                if not r.get("Teinte", 1.):                     # sans photo : couleur unie plausible
                    p.setdefault("Couleur", {"i_parquet": (.24, .13, .06), "i_plancher": (.26, .16, .09), "i_poutre": (.12, .08, .05)}.get(s, (.4, .3, .22)))
            else:
                p["Moyenne"] = moy.get(nom, (.5, .5, .5))
                if "R" in t:
                    p["Rugosite"] = r["Rugosite"] / max(.2, moy.get(nom + "/rug", 1.)) if r.get("Teinte", 1.) else r["Rugosite"]
                    p["OcclusionTex"] = 1.
            MU.instance(f"MI_{s}", ma, p, {"TexC": t.get("C"), "TexN": t.get("N"), "TexR": t.get("R")})
        elif s.startswith("ph_"):
            i = man.get("textures", {}).get(s, {})
            f = lambda k, r: MU.importe(i[k], TEXI, "T_" + Path(i[k]).stem, **r) if i.get(k) and Path(i[k]).exists() else None
            if i.get("ampoule"):
                MU.instance(f"MI_{s}", ml, dict(Force=20.), {})
                continue
            c, n, a = f("C", MU.REGL_COULEUR), f("N", MU.REGL_NORMALE), f("ARM", MU.REGL_MASQUE)
            MU.instance(f"MI_{s}", ma, dict(Teinte=0., Couleur=tuple(i.get("couleur", (1, 1, 1))), Rugosite=i.get("rug", 1.), Metal=0. if a else i.get("metal", 0.), MetalTex=1. if a else 0., OcclusionTex=1. if a else 0.,
                                            Variation=.08, Usure=.05, Poussiere=.25), {"TexC": c, "TexN": n, "TexR": a})
        else:
            print("[commerces] matière inconnue :", s, flush=True)
    if ECHECS:
        print("[commerces] graphes :", ECHECS, flush=True)
    temoin.parent.mkdir(parents=True, exist_ok=True)
    temoin.write_text(json.dumps({"fp": fp}))
    return chemins
