"""Rite de l'îlot des tambours (chantier M24) côté Unreal : matériaux, maillages rite_*, sons, carte d'eau et données. Ne refait rien d'autre du bayou.

    python unreal/scripts/bayou_rituel.py                        # données (Python ordinaire) : plan, semis, grille, rituel.json -> Data/bayou
    UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=unreal/scripts/bayou_rituel.py -AllowCommandletRendering
    VC_RITE=materiaux,maillages,sons,carte (défaut : tout)

Le greffon VCBayou (VCRituel.cpp) pose tout en jeu ; le niveau L_Bayou n'est pas modifié. Le relief de l'îlot vient des tuiles sol_4_5 et sol_5_5
(tools/bayou_export.py --lots terrain --seul sol, puis VC_BAYOU=maillages VC_BAYOU_MAILLES=sol_4_5,sol_5_5 avec bayou.py).
"""
import os
import shutil
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import bayou as BY  # noqa: E402

unreal, X = BY.unreal, BY.X
EAL, MEL, AT, MAT, SM, UE, log = BY.EAL, BY.MEL, BY.AT, BY.MAT, BY.SM, BY.UE, BY.log
RACINE = BY.RACINE
BM, SMO = unreal.BlendMode, unreal.MaterialShadingModel
BRUIT = BY.BRUIT


def mpc_rite():
    ch = f"{MAT}/MPC_Rite"
    c = unreal.load_asset(ch) if EAL.does_asset_exist(ch) else AT.create_asset("MPC_Rite", MAT, unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
    a = {str(p.get_editor_property("parameter_name")) for p in c.get_editor_property("scalar_parameters")}
    L = list(c.get_editor_property("scalar_parameters"))
    for n in ("Feu", "Bougies", "Lanternes"):
        if n not in a:
            p = unreal.CollectionScalarParameter()
            p.set_editor_property("parameter_name", n), p.set_editor_property("default_value", 0.)
            L.append(p)
    if len(L) != len(a):
        c.set_editor_property("scalar_parameters", L)
        EAL.save_loaded_asset(c)
    return c


def fini(m):
    for u in ("used_with_nanite", "used_with_instanced_static_meshes"):
        try:
            m.set_editor_property(u, True)
        except Exception:
            pass
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)


def maitres():
    c = mpc_rite()
    R = {}
    carre = lambda g: (lambda v: v * v)(g.colsommet())

    # mat, satin, verre, or, bois, cire : couleur de sommet ; un peu de lueur propre aux bougies allumées ; grain du bois
    m, g = BY.nouveau("M_RUni")
    WP = g.poswm()
    lp = X(g, g.n(unreal.MaterialExpressionLocalPosition, local_origin=unreal.LocalPositionOrigin.INSTANCE))
    grain = g.custom(BRUIT + "return 1+G*((s.n(float2(P.x+P.y*.7,P.z*.12)*.55)-.5)*.9+(s.n(P.xy*.09+P.z*.05)-.5)*.7);", dict(P=lp, G=g.sp("Grain", 0.)), 1, "grain")
    col = carre(g) * grain * g.sp("Albedo", 1.)
    g.sortie("base", col)
    g.sortie("rug", g.sat(g.custom(BRUIT + "return R+(s.n(P.xy*.13+P.z*.11)-.5)*.2;", dict(P=WP, R=g.sp("Rugosite", .8)), 1, "rug")))
    g.sortie("metal", g.sp("Metal", 0.))
    g.sortie("specular", g.sp("Specular", .4))
    g.sortie("emis", col * g.sp("Lueur", 0.) * g.mpc(c, "Bougies"))
    fini(m)
    R["uni"] = m

    # tissus : deux faces, la lumière du feu les traverse, le vent les remue d'autant plus qu'on est loin de l'attache
    m, g = BY.nouveau("M_RTissu", shading_model=SMO.MSM_TWO_SIDED_FOLIAGE, two_sided=True)
    col, WP, T = carre(g), g.poswm(), BY.temps(g)
    g.sortie("base", col)
    g.sortie("sss", col * g.sp("Travers", .55))
    g.sortie("rug", g.sp("Rugosite", .75))
    g.sortie("specular", g.sp("Specular", .25))
    g.sortie("emis", col * g.sp("Lueur", 0.) * g.mpc(c, "Lanternes"))
    g.sortie("wpo", g.custom("float d=clamp(1.0-UV.y,0.0,1.6); float w=d*K; float ph=WP.x*.021+WP.y*.017; float a=sin(T*1.7+ph+UV.x*2.5)+.45*sin(T*3.3+ph*2.3+WP.z*.04); "
                             "float b=sin(T*1.25+ph*1.6+1.3); return float3(a*w*3.2,b*w*4.2,abs(a)*w*.7);", dict(UV=g.uv(), WP=WP, T=T, K=g.sp("Souple", 1.)), 3, "vent"))
    fini(m)
    R["tissu"] = m

    m, g = BY.nouveau("M_RBraise")
    col, WP, T = carre(g), g.poswm(), BY.temps(g)
    pouls = g.custom(BRUIT + "float a=s.n(P.xy*.16+P.z*.11+float2(T*.7,-T*.45)); float b=s.n(P.xy*.05-float2(T*.25,T*.31)); return saturate(.15+1.7*a*b)*1.4;", dict(P=WP, T=T), 1, "pouls")
    g.sortie("base", col * .08)
    g.sortie("rug", .9)
    g.sortie("emis", col * pouls * g.sp("Eclat", 5.) * g.mpc(c, "Feu"))
    fini(m)
    R["braise"] = m

    for nom, groupe, eclat in (("M_RBougie", "Bougies", 14.), ("M_RLanterne", "Lanternes", 4.), ("M_REtincelle", "Feu", 18.)):
        m, g = BY.nouveau(nom)
        col, T = carre(g), BY.temps(g)
        r = X(g, g.n(unreal.MaterialExpressionPerInstanceRandom))
        vac = g.custom("return .84+.16*sin(T*11+R*40)*sin(T*7.3+R*17)+.05*sin(T*31+R*9);", dict(T=T, R=r), 1, "vacille")
        g.sortie("base", col * (.35 if nom == "M_RLanterne" else 0.))
        g.sortie("rug", .7)
        g.sortie("emis", col * vac * g.sp("Eclat", eclat) * g.mpc(c, groupe))
        if nom == "M_RBougie":
            lp = X(g, g.n(unreal.MaterialExpressionLocalPosition, local_origin=unreal.LocalPositionOrigin.INSTANCE))
            g.sortie("wpo", g.custom("float k=saturate((L.z-16)/7); return float3(sin(T*9+R*50)*.35*k, cos(T*7+R*23)*.35*k, sin(T*13+R*31)*.45*k);", dict(L=lp, T=T, R=r), 3, "tremble"))
        fini(m)
        R[nom[3:].lower()] = m

    # flammes du grand feu : voiles additifs, forme et couleur calculées, qui montent
    m, g = BY.nouveau("M_RFlamme", shading_model=SMO.MSM_UNLIT, blend_mode=BM.BLEND_ADDITIVE, two_sided=True)
    uv, T = g.uv(), BY.temps(g)
    k = g.custom(BRUIT + """float h=1.0-UV.y; float t=T+Seed*17;
float n1=s.n(float2(UV.x*2.6+Seed*31, h*2.4-t*2.1)); float n2=s.n(float2(UV.x*6.5-Seed*11, h*5.5-t*3.9)); float n3=s.n(float2(UV.x*13, h*11-t*6.3));
float x=(UV.x-.5)*2 + ((n1-.5)*1.25+(n2-.5)*.55)*(.25+h);
float w=lerp(.82,.10,pow(h,.7));
float m=saturate(1-abs(x)/w);
m*=smoothstep(0,.10,h)*saturate(1.25-h*1.15-(n2*.75+n3*.35)*h);
m=smoothstep(.02,.62,m);
float temp=m*(1.15-h);
float3 c=lerp(float3(.42,.018,0),float3(1,.20,.008),saturate(temp*2.1));
c=lerp(c,float3(1,.52,.11),saturate(temp*2.2-.85));
c=lerp(c,float3(1,.80,.42),saturate(temp*2.5-1.7));
return c*m*(.75+.5*n3);""", dict(UV=uv, T=T, Seed=g.inst1(0)), 3, "flamme")
    bords = g.custom("return saturate((1-abs(UV.x-.5)*2)*3)*saturate(UV.y*4);", dict(UV=uv), 1, "bords")
    g.sortie("emis", k * bords * g.sp("Eclat", 4.5) * g.inst1(1, 1.) * g.mpc(c, "Feu"))
    fini(m)
    R["flamme"] = m

    # fumée : bouffées translucides, orangées près du feu puis froides ; opacité et teinte par copie
    m, g = BY.nouveau("M_RFumee", shading_model=SMO.MSM_UNLIT, blend_mode=BM.BLEND_TRANSLUCENT, two_sided=True)
    uv, T, WP = g.uv(), BY.temps(g), g.poswm()
    a = g.custom(BRUIT + """float2 p=(UV-.5)*2; float r=length(p);
float n=s.n(UV*3.1+float2(0,-T*.22)+WP.z*.004)*.6+s.n(UV*7.3+float2(T*.11,-T*.4))*.4;
return saturate(1-r*r)*saturate(n*2.1-.55);""", dict(UV=uv, T=T, WP=WP), 1, "bouffee")
    chaud = g.inst1(1)
    g.sortie("emis", g.lerp((.045, .055, .085), (1.0, .28, .045), chaud) * g.sp("Eclat", .5))
    g.sortie("opacite", g.sat(a * g.inst1(0) * g.mpc(c, "Feu")))
    fini(m)
    R["fumee"] = m

    # terre battue : photo de boue x couleur de sommet (cendres, piste des danseurs)
    B = RACINE / "assets" / "bayou" / "textures" / "brown_mud_03"
    im = {q: BY.importe(B / f, "brown_mud_03", q) for q, f in (("C", "diff.jpg"), ("N", "nor_dx.jpg"))}
    m, g = BY.nouveau("M_RSol")
    uv, col = g.uv(), carre(g)
    t = g.tex("TexC", im["C"], "color", uv)
    g.sortie("base", col * g.lerp(.35, 2.4, g.dot(t, (.35, .5, .15)) * 2.2))
    g.sortie("rug", .93)
    g.sortie("specular", .2)
    g.sortie("normal", g.tex("TexN", im["N"], "normal", uv))
    fini(m)
    R["sol"] = m
    return R


INSTANCES = {      # emplacement : (maître, réglages)
    "r_mat": ("uni", dict(Rugosite=.86)), "r_sat": ("uni", dict(Rugosite=.44, Specular=.45)), "r_luisant": ("uni", dict(Rugosite=.08, Specular=.8, Lueur=.12)),
    "r_or": ("uni", dict(Rugosite=.3, Metal=1., Lueur=.05)), "r_bois": ("uni", dict(Rugosite=.66, Grain=.9)), "r_peau": ("uni", dict(Rugosite=.62, Grain=.25)),
    "r_farine": ("uni", dict(Rugosite=.95, Lueur=.012)), "r_cire": ("uni", dict(Rugosite=.55, Lueur=.035, Albedo=.45)),
    "r_paillettes": ("tissu", dict(Rugosite=.2, Specular=1., Travers=.2, Souple=.25, Lueur=.10)), "r_tissu": ("tissu", dict(Souple=1.)), "r_nappe": ("tissu", dict(Souple=.12, Travers=.25)),
    "r_jupe": ("tissu", dict(Souple=.9, Travers=.3, Rugosite=.8)), "r_braise": ("braise", {}), "r_flamme_bougie": ("bougie", {}), "r_lanterne": ("lanterne", {}),
    "r_etincelle": ("etincelle", {}), "r_flamme": ("flamme", {}), "r_fumee": ("fumee", {}), "r_sol": ("sol", {}),
}


def materiaux():
    R = maitres()
    for n, (p, q) in INSTANCES.items():
        ch = f"{MAT}/MI_{n}"
        mi = unreal.load_asset(ch) if EAL.does_asset_exist(ch) else AT.create_asset(f"MI_{n}", MAT, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, R[p])
        for k, v in q.items():
            MEL.set_material_instance_scalar_parameter_value(mi, k, float(v))
        MEL.update_material_instance(mi)
        EAL.save_loaded_asset(mi)
    log("matériaux du rite :", len(INSTANCES), "; échecs :", BY.ECHECS[-8:])


NANITE = ("rite_sol", "rite_racines", "rite_feu", "rite_poteau", "rite_tambours", "rite_bancs", "rite_ponton", "rite_radeau", "rite_bougie", "rite_asson")


def maillages():
    src = (ICI / "importer.py").read_text(encoding="utf-8")
    esp = {"unreal": unreal}
    exec(src[src.index("def options_fbx"):src.index("def import_fbx_propre")], esp)
    seuls = [q for q in os.environ.get("VC_RITE_MAILLES", "").split(",") if q]
    fs = [f for f in sorted((UE / "fbx").glob("rite_*.fbx")) if not seuls or f.stem in seuls]
    L = []
    for f in fs:
        t = unreal.AssetImportTask()
        for k, v in dict(filename=str(f), destination_path=SM, destination_name="SM_" + f.stem, automated=True, save=False, replace_existing=True, replace_existing_settings=True, factory=unreal.FbxFactory(), options=esp["options_fbx"]()).items():
            setattr(t, k, v)
        L.append(t)
    AT.import_asset_tasks(L)
    for f in fs:
        m = unreal.load_asset(f"{SM}/SM_{f.stem}")
        if not isinstance(m, unreal.StaticMesh):
            log("maillage absent :", f.stem)
            continue
        muet = unreal.PropertyAccessChangeNotifyMode.NEVER
        neufs = []
        for s in m.get_editor_property("static_materials"):
            k = str(s.get_editor_property("imported_material_slot_name") or s.get_editor_property("material_slot_name"))
            a = unreal.load_asset(f"{MAT}/MI_{k[3:] if k.startswith('UE_') else k}")
            if a:
                s.set_editor_property("material_interface", a)
            else:
                log("matière absente :", f.stem, k)
            neufs.append(s)
        m.set_editor_property("static_materials", neufs, muet)
        ns = m.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", f.stem in NANITE)
        ns.set_editor_property("fallback_target", unreal.NaniteFallbackTarget.PERCENT_TRIANGLES)
        ns.set_editor_property("fallback_percent_triangles", 1.)
        m.set_editor_property("nanite_settings", ns)
        EAL.save_loaded_asset(m)
    log(len(fs), "maillages du rite")


def sons():
    for f in sorted((RACINE / "assets" / "sons" / "bayou").glob("rite_*.wav")):
        t = unreal.AssetImportTask()
        for k, v in dict(filename=str(f), destination_path="/Game/Sons", destination_name=f.stem, automated=True, save=False, replace_existing=True).items():
            setattr(t, k, v)
        AT.import_asset_tasks([t])
        a = unreal.load_asset(f"/Game/Sons/{f.stem}")
        a.set_editor_property("looping", True)
        a.set_editor_property("virtualization_mode", unreal.VirtualizationMode.PLAY_WHEN_SILENT)
        EAL.save_loaded_asset(a)
    log("sons du rite importés")


def carte():
    """La profondeur lue par l'eau (bras d'eau, fossé autour de l'îlot)."""
    import materiaux_ue as MU
    MU.importe(UE / "carte.png", BY.TEX, "T_Bayou_Carte", True, srgb=False, compression_settings=unreal.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP, address_x=unreal.TextureAddress.TA_CLAMP, address_y=unreal.TextureAddress.TA_CLAMP)
    log("carte d'eau réimportée")


def donnees():
    BY.donnees()
    shutil.copy2(BY.PLAN / "rituel.json", BY.DATA / "rituel.json")


if __name__ == "__main__":
    try:
        import unreal as _u
        defaut = "materiaux,maillages,sons,carte" if hasattr(_u, "EditorAssetLibrary") and not type(_u).__name__ == "MagicMock" else "donnees"
    except ImportError:
        defaut = "donnees"
    for q in os.environ.get("VC_RITE", defaut).split(","):
        globals()[q]()
        log("rite, étape finie :", q)
