"""Place d'un quartier dans le monde, pour ses matières : positions, directions et normales « dans le plan du quartier ».

    from repere_zone import Repere
    R = Repere(g, f"{MAT}/MPC_Fleuve")        # g : graphe_mat.Graphe
    P = R.position()                          # à la place de g.poswm() : position du point dans le plan (cm d'Unreal)
    CP = R.camera()                           # la caméra dans le même repère (les distances ne changent pas)
    n = R.vers_plan(vn)                       # vecteur du monde -> plan (normale du sommet)
    g.sortie("normal", R.vers_monde(m))       # vecteur du plan -> monde (normales en repère monde, vent : wpo)

La collection porte « Origine » (x, y, z du plan dans le monde, cm) et « Axe » (cos, sin du lacet). Par défaut : l'identité, la carte à part du
quartier ne change pas ; dans la grande carte, le greffon les écrit au chargement (VCZones::Placer). L'origine est retranchée en grande précision
(WorldPosition est en double) avant tout calcul : les bruits travaillent sur les mêmes petites coordonnées que sur la carte à part.

Des nœuds simples, pas de Custom : les dérivées (mip des textures, Nanite) restent calculées comme avant. Une matière n'admet que deux
collections (ici : celle-ci, plus MPC_Meteo ou MPC_Ville)."""
import unreal

from graphe_mat import X

DEFAUTS = (("Origine", (0.0, 0.0, 0.0, 0.0)), ("Axe", (1.0, 0.0, 0.0, 0.0)))


def collection(chemin):
    """La collection de la place d'un quartier ; ajoute ce qui manque sans refaire l'existant (MPC_Bayou a déjà « Origine »)."""
    EAL = unreal.EditorAssetLibrary
    dossier, nom = chemin.rsplit("/", 1)
    c = unreal.load_asset(chemin) if EAL.does_asset_exist(chemin) else unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        nom, dossier, unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
    L = list(c.get_editor_property("vector_parameters"))
    a = {str(p.get_editor_property("parameter_name")) for p in L}
    for n, v in DEFAUTS:
        if n not in a:
            p = unreal.CollectionVectorParameter()
            p.set_editor_property("parameter_name", n)
            p.set_editor_property("default_value", unreal.LinearColor(*v))
            L.append(p)
    if len(L) != len(a):
        c.set_editor_property("vector_parameters", L)
        EAL.save_loaded_asset(c)
    return c


class Repere:
    def __init__(s, g, chemin):
        s.g = g
        s.mpc = collection(chemin)
        s._position = s._camera = s._axe = s._origine = None

    def _param(s, nom):
        return X(s.g, s.g.n("CollectionParameter", collection=s.mpc, parameter_name=nom))

    def _cos_sin(s):
        if s._axe is None:
            a = s._param("Axe")
            s._axe = a.r, a.g_
        return s._axe

    def _relatif(s, p):
        """Point du monde -> point du plan : origine retranchée (en double), ramené en simple précision, puis tourné."""
        if s._origine is None:
            s._origine = s._param("Origine").rgb
        d = p - s._origine
        tronque = getattr(unreal, "MaterialExpressionTruncateLWC", None)
        if tronque:
            e = s.g.n(tronque)
            s.g.lie(d, e, "")
            d = X(s.g, e)
        return s.vers_plan(d)

    def position(s):
        if s._position is None:
            s._position = s._relatif(s.g.poswm())
        return s._position

    def camera(s):
        if s._camera is None:
            s._camera = s._relatif(X(s.g, s.g.n(unreal.MaterialExpressionCameraPositionWS)))
        return s._camera

    def vers_plan(s, v):
        c, n = s._cos_sin()
        x, y = v.r, v.g_
        return s.g.app(s.g.app(x * c + y * n, y * c - x * n), v.b)

    def vers_monde(s, v):
        c, n = s._cos_sin()
        x, y = v.r, v.g_
        return s.g.app(s.g.app(x * c - y * n, x * n + y * c), v.b)
