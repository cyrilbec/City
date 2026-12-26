"""Liste fermée des matières des modèles (données pures, sans bpy).

genre : bois, peint (bois peint écaillé), email (tôle peinte), brique, pierre, mortier, metal, onde (tôle ondulée), ceramique, verre, textile, caoutchouc, sombre.
tex : dossier de assets/*/textures (absent : grain calculé). teinte : couleur linéaire moyenne. tuile : côté réel de la texture, en m.
solidite : résistance relative aux chocs (bois de caisse = 1) ; densite en kg/m3 ; biseau : chanfrein des arêtes, en m.
"""


def _m(genre, teinte, casse, densite, solidite, tex=None, tuile=1.0, rugosite=.8, biseau=0.003, **kw):
    return dict(genre=genre, teinte=teinte, genre_casse=casse, densite=densite, solidite=solidite, tex=tex, tuile=tuile, rugosite=rugosite, biseau=biseau, **kw)


BOIS = dict(tex="rough_wood", tuile=1.1, biseau=0.0035)
MATIERES = {
    # bois nus
    "cypres":         _m("bois", (.215, .175, .135), "bois", 510, 1.0, **BOIS),
    "cypres_sombre":  _m("bois", (.095, .070, .050), "bois", 510, 1.0, **BOIS),
    "chene":          _m("bois", (.185, .110, .055), "bois", 720, 1.6, **BOIS),
    "pin":            _m("bois", (.36, .25, .135), "bois", 500, .8, **BOIS),
    "bardeau":        _m("bois", (.150, .128, .108), "bois", 450, .5, tex="rough_wood", tuile=.7, biseau=0.0),
    # bois peint
    "bois_blanchi":   _m("peint", (.20, .175, .14), "bois", 510, 1.0, peinture=(.64, .60, .50), **BOIS),
    "peint_blanc":    _m("peint", (.20, .175, .14), "bois", 510, 1.0, peinture=(.72, .70, .62), **BOIS),
    "peint_creme":    _m("peint", (.20, .175, .14), "bois", 510, 1.0, peinture=(.64, .50, .27), **BOIS),
    "peint_ocre":     _m("peint", (.20, .175, .14), "bois", 510, 1.0, peinture=(.42, .21, .055), **BOIS),
    "peint_vert":     _m("peint", (.18, .15, .12), "bois", 510, 1.0, peinture=(.030, .105, .072), **BOIS),
    "peint_bleu":     _m("peint", (.18, .15, .12), "bois", 510, 1.0, peinture=(.045, .135, .215), **BOIS),
    "peint_rouge":    _m("peint", (.18, .15, .12), "bois", 510, 1.0, peinture=(.23, .030, .018), **BOIS),
    "peint_gris":     _m("peint", (.18, .15, .12), "bois", 510, 1.0, peinture=(.24, .255, .25), **BOIS),
    # maçonnerie
    "brique":         _m("brique", (.25, .085, .045), "brique", 1900, 3.0, tex="rough_plaster_brick_04", tuile=.9, biseau=0.006, boue=.4),
    "brique_chaulee": _m("brique", (.55, .50, .41), "brique", 1900, 3.0, tex="rough_plaster_brick_04", tuile=.9, biseau=0.006),
    "mortier":        _m("mortier", (.30, .26, .19), "brique", 1800, 2.0, tex="rough_plaster_brick_04", tuile=.6, biseau=0.0),
    "pierre":         _m("pierre", (.20, .185, .15), "pierre", 2500, 5.0, tex="rock_boulder_dry", tuile=1.2, biseau=0.012),
    # métal
    "fer":            _m("metal", (.030, .026, .023), "metal", 7800, 8.0, tex="green_metal_rust", tuile=.8, rugosite=.5, biseau=0.0012, metal=.7, boue=.2),
    "fer_rouille":    _m("metal", (.115, .048, .022), "metal", 7800, 7.0, tex="green_metal_rust", tuile=.6, rugosite=.75, biseau=0.0012, metal=.45),
    "laiton":         _m("metal", (.42, .27, .075), "metal", 8500, 7.0, rugosite=.34, biseau=0.001, metal=1.0, boue=.1),
    "tole":           _m("metal", (.20, .165, .145), "metal", 7800, 3.0, tex="rusty_corrugated_iron", tuile=1.4, rugosite=.55, biseau=0.0, metal=.55),
    # tôle peinte des véhicules
    "email_noir":     _m("email", (.010, .010, .010), "metal", 7800, 4.0, peinture=(.011, .012, .013), rugosite=.22, biseau=0.004, boue=.45),
    "email_vert":     _m("email", (.02, .05, .03), "metal", 7800, 4.0, peinture=(.012, .060, .038), rugosite=.24, biseau=0.004, boue=.45),
    "email_rouge":    _m("email", (.1, .01, .01), "metal", 7800, 4.0, peinture=(.16, .012, .010), rugosite=.24, biseau=0.004, boue=.45),
    "email_bleu":     _m("email", (.01, .02, .06), "metal", 7800, 4.0, peinture=(.012, .030, .080), rugosite=.24, biseau=0.004, boue=.45),
    # divers
    "verre":          _m("verre", (.55, .62, .60), "verre", 2500, .2, rugosite=.05, biseau=0.0),
    "toile":          _m("textile", (.33, .26, .155), "tissu", 500, .4, tex="hessian_230", tuile=.45, rugosite=.95, biseau=0.0),
    "toile_rayee":    _m("textile", (.13, .045, .035), "tissu", 500, .4, tex="hessian_230", tuile=.45, rugosite=.95, biseau=0.0),
    "corde":          _m("textile", (.28, .20, .10), "tissu", 700, .6, tex="hessian_230", tuile=.25, rugosite=.95, biseau=0.0),
    "cuir":           _m("cuir", (.075, .032, .014), "tissu", 900, 1.0, rugosite=.46, biseau=0.006),
    "toile_noire":    _m("textile", (.028, .026, .023), "tissu", 500, .4, tex="hessian_230", tuile=.30, rugosite=.82, biseau=0.0),
    "caoutchouc":     _m("caoutchouc", (.014, .014, .014), "caoutchouc", 1100, 2.0, rugosite=.75, biseau=0.0, boue=.45),
    # tôles ondulées des toits et des murs (matière calculée ; « pas » : écart de deux ondes, « rouille » : plus bas = plus rouillé)
    "tole_ondulee":   _m("onde", (.155, .165, .170), "metal", 7800, 3.0, rugosite=.45, biseau=0.0, metal=.65, pas=.10, rouille=.585),
    "tole_rouillee":  _m("onde", (.150, .140, .130), "metal", 7800, 2.5, tex="rusty_corrugated_iron", tuile=1.4, rugosite=.7, biseau=0.0, metal=.3, pas=.10, rouille=.455),
    # murs maçonnés d'un seul tenant (texture appareillée, posée en mètres)
    "mur_brique":         _m("brique", (.235, .092, .050), "brique", 1900, 3.0, tex="factory_brick", tuile=1.15, rugosite=.85, biseau=0.0, boue=.4),
    "mur_brique_sombre":  _m("brique", (.150, .058, .040), "brique", 1900, 3.0, tex="red_brick_03", tuile=1.35, rugosite=.85, biseau=0.0, boue=.4),
    "mur_brique_blanche": _m("brique", (.52, .47, .38), "brique", 1900, 3.0, tex="factory_brick", tuile=1.15, rugosite=.9, biseau=0.0),
    "mur_pierre":         _m("pierre", (.23, .205, .165), "pierre", 2500, 5.0, tex="rustic_stone_wall", tuile=2.0, rugosite=.9, biseau=0.0),
    "goudron":        _m("textile", (.030, .028, .026), "tissu", 1200, 1.0, tex="hessian_230", tuile=1.2, rugosite=.9, biseau=0.0),
    "ardoise":        _m("pierre", (.085, .090, .095), "pierre", 2700, 1.0, tex="rock_boulder_dry", tuile=.7, rugosite=.6, biseau=0.0),
    "zinc":           _m("metal", (.23, .245, .25), "metal", 7100, 3.0, rugosite=.48, biseau=0.001, metal=.75),
    "charbon":        _m("pierre", (.012, .012, .013), "pierre", 1300, 2.0, tex="rock_boulder_dry", tuile=.3, rugosite=.45, biseau=0.0),
    "toile_blanche":  _m("textile", (.55, .53, .47), "tissu", 500, .4, tex="hessian_230", tuile=.30, rugosite=.95, biseau=0.0),
    "toile_bleue":    _m("textile", (.045, .075, .14), "tissu", 500, .4, tex="hessian_230", tuile=.30, rugosite=.95, biseau=0.0),
    "banane":         _m("bois", (.33, .36, .055), "tissu", 900, .3, rugosite=.6, biseau=0.0),
    "gres":           _m("ceramique", (.16, .075, .032), "ceramique", 2300, .5, rugosite=.22, biseau=0.0),
    "terre_cuite":    _m("ceramique", (.33, .12, .055), "ceramique", 2000, .6, rugosite=.8, biseau=0.0),
    "faience":        _m("ceramique", (.66, .63, .54), "ceramique", 2300, .4, rugosite=.14, biseau=0.0),
    "faience_bleue":  _m("ceramique", (.05, .10, .24), "ceramique", 2300, .4, rugosite=.14, biseau=0.0),
    "verre_vert":     _m("verre", (.20, .38, .24), "verre", 2500, .2, rugosite=.05, biseau=0.0, filtre=(.36, .66, .42)),
    "verre_ambre":    _m("verre", (.38, .20, .05), "verre", 2500, .2, rugosite=.05, biseau=0.0, filtre=(.70, .38, .10)),
    "sombre":         _m("sombre", (.006, .005, .004), "bois", 300, 1.0, rugosite=1.0, biseau=0.0),
}
