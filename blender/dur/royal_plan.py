"""Plan du tombeau de Jack Royal (scène 3.3, « Le cercueil ») : les mesures communes aux modèles (blender/dur/royal.py et
royal_corps.py) et à l'histoire jouée (tools/histoires/royal_cercueil.py). Python pur : ni bpy ni Unreal.

Repère du tombeau : mètres, z en haut, **façade vers -y**, origine au sol au milieu de la façade. +y entre dans le tombeau.
Quand on regarde le tombeau, +x est à droite. Le mort est couché sur le dos, la tête vers la façade : sa gauche est du côté -x.

Sauf mention d'un pivot, chaque modèle est construit **à sa place de départ dans ce repère** (son origine est celle du tombeau) :
l'histoire les pose tous au même point et ne fait que les déplacer.
"""

# ---- le tombeau : chaux sur brique, deux cases l'une sur l'autre
LARGEUR, PROFONDEUR, HAUTEUR = 1.36, 2.60, 2.30      # corps du tombeau, sans le fronton
MARCHE = dict(x=.90, y0=-.50, y1=0.0, z=.16)         # la marche devant : demi-largeur, avant, arrière, dessus
CASE_X = .43                                         # demi-largeur d'ouverture des deux cases
CASE_BAS = (.24, .98)                                # z du sol et du plafond : Jack y dort (couverture, casserole)
CASE_HAUT = (1.08, 1.84)                             # la case du cercueil
CASE_FOND = 2.42                                     # y du fond des cases

# ---- ce qui ferme la case du haut
PLAQUE = dict(large=.92, haut=.82, epais=.025, bas=1.05)   # marbre vissé sur la façade : dos à y = 0, bas à z = 1,05
PLAQUE_TEXTE = ("JACK ROYAL", "1934–1984", "HE NEVER FIRED A SHOT")
BRIQUES = dict(y0=.10, y1=.20, bandes=4)             # mur de briques en retrait, en quatre bandes égales de bas (1) en haut (4)

# ---- le cercueil (modèle américain, rectangulaire, couvercle en deux moitiés), dans la case du haut
CERCUEIL = dict(x=.33, y0=.26, y1=2.28, z0=1.08, haut=.40)        # demi-largeur, tête, pieds, dessous, hauteur de la caisse
COUVERCLE = dict(y0=.26, y1=1.27, charniere_x=.33, z=1.48, epais=.07)   # moitié de tête, charnière du côté +x ; pivot (charniere_x, y0, z)
SORTIE = 1.15                                        # tiré : cercueil, corps et couvercle reculent de 1,15 m vers -y

# ---- le mort (pivots dans le repère du tombeau, cercueil rentré)
COUDE = (-.25, .97, 1.21)                            # coude gauche : pivot de l'avant-bras qu'on lève (axe : le long du corps, y)
MAINS = (-.015, 1.077, 1.291)                           # les mains croisées sur le ventre, la droite sur la gauche
TETE = (-.006, .448, 1.248)                            # centre du crâne
TROU = (-.079, .491, 1.207)                             # derrière l'oreille gauche ; il regarde vers -x, presque à l'horizontale
GANT_NOIR = (-.106, .900, 1.284)                      # le gant de scène plié autour du revolver, posé sur la veste au creux du bras gauche
LEVE = 38.0                                          # degrés dont on lève l'avant-bras


def monde(p, origine, lacet):
    """Point du repère du tombeau (m) -> [x, y, z] d'Unreal (cm), le tombeau étant posé en `origine` (cm) avec le lacet `lacet` (degrés).
    L'avant du tombeau (-y) est l'axe +X de l'acteur ; sa droite (+Y de l'acteur) est -x d'ici."""
    import math
    lx, ly = -p[1] * 100.0, -p[0] * 100.0
    c, s = math.cos(math.radians(lacet)), math.sin(math.radians(lacet))
    return [round(origine[0] + lx * c - ly * s, 1), round(origine[1] + lx * s + ly * c, 1), round(origine[2] + p[2] * 100.0, 1)]
