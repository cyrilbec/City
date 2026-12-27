"""Le bras selon son anatomie, pour tous les gestes d'un squelette aux noms du mannequin (Manny, MetaHuman).

Trois règles, à la place de la pose du bras empruntée à l'animation de départ :
- le coude est une charnière : l'orientation du bras et de l'avant-bras ne dépend que de l'épaule, du coude et du poignet ;
- le poignet ne vrille pas : c'est tout l'avant-bras qui pivote (pronation et supination). L'os `lowerarm` reste dans sa charnière, la main
  porte la rotation et les os de vrille la répartissent sous la peau ;
- la pronation reste dans ce qu'un corps fait : au-delà du confort le coude se replace, au-delà de la limite la main tourne autour de son appui.

`rig` : `armes_base.Manny` (positions de repos `pos`, repères `repos` et `repos_local`, `paume`). Angles en degrés, depuis la position neutre
(coude plié, pouce en haut), positifs dans le même sens autour de l'axe coude → main."""
import math

from mathutils import Matrix, Quaternion, Vector

import gestes_animer as GA

CONFORT, LIMITE = 65.0, 80.0      # pronation / supination : le coude se replace après l'un, rien ne dépasse l'autre
COUDE = 40.0                      # de combien le coude peut s'écarter de sa place voulue, autour de l'axe épaule-poignet
# côté attendu de chaque main (crosse ou cartouche à droite, fût à gauche) : une prise demandée à près d'un demi-tour est ramenée de ce
# côté-là, au lieu de sauter d'un bord à l'autre d'une image à la suivante
ATTENDU = {"l": -63.0, "r": 3.0}
# Os de vrille : les proportions de l'animation de post-traitement du MetaHuman (`ABP_Body_PostProcess`, relevées dans le moteur, exactes).
# En jeu elle remplace ce que le clip contient ; les poser ici donne en aperçu la même peau qu'en jeu.
VRILLE_AVANT = {"lowerarm_twist_02": .2, "lowerarm_twist_01": .8}       # part de la rotation de la main (du coude vers le poignet)
VRILLE_BRAS = {"upperarm_twist_01": -.8, "upperarm_twist_02": -.2}      # part de la rotation du bras annulée (de l'épaule vers le coude)

def autour(q, axe):
    """Part de la rotation `q` qui tourne autour de `axe` (degrés, -180 à 180)."""
    p = axe * Vector((q.x, q.y, q.z)).dot(axe)
    t = Quaternion((q.w, p.x, p.y, p.z))
    if t.magnitude < 1e-6:
        return 180.0
    t.normalize()
    return (math.degrees(2 * math.atan2(Vector((t.x, t.y, t.z)).dot(axe), t.w)) + 180) % 360 - 180


def _repos(rig, c):
    """Directions du bras et de l'avant-bras au repos, et normale de la charnière du coude."""
    a = (rig.pos(f"lowerarm_{c}") - rig.pos(f"upperarm_{c}")).normalized()
    b = (rig.pos(f"hand_{c}") - rig.pos(f"lowerarm_{c}")).normalized()
    return a, b, a.cross(b).normalized()


def neutre(rig, c):
    """Angle de la paume au repos par rapport au neutre. Au neutre la paume est tournée vers le corps **dans le repère du coude** : sa normale
    suit l'axe de la charnière (et non la gauche ou la droite du corps : bras écartés au repos, les deux diffèrent de 23°)."""
    _, axe, charniere_ = _repos(rig, c)
    paume = rig.repos[f"hand_{c}"].to_quaternion() @ rig.paume[c][1]
    dedans = charniere_ if charniere_.x * rig.pos(f"lowerarm_{c}").x < 0 else -charniere_
    a, b = (x - axe * x.dot(axe) for x in (dedans, paume))
    return math.degrees(a.angle(b)) * (1 if a.cross(b).dot(axe) > 0 else -1)


def _cote(c, t):
    """L'angle `t` compté à moins d'un demi-tour du côté attendu."""
    return (t - ATTENDU[c] + 180) % 360 - 180 + ATTENDU[c]


def charniere(rig, c, epaule, coude, poignet):
    """Orientations (monde) du bras et de l'avant-bras qui passent par ces trois points, le coude plié comme une charnière."""
    a0, b0, n0 = _repos(rig, c)
    a1, b1 = (coude - epaule).normalized(), (poignet - coude).normalized()
    n1 = a1.cross(b1)
    n1 = n1.normalized() if n1.length > 1e-4 else a1.orthogonal().normalized()
    return (GA.vers(a0, n0, a1, n1) @ rig.repos[f"upperarm_{c}"].to_quaternion(),
            GA.vers(b0, n0, b1, n1) @ rig.repos[f"lowerarm_{c}"].to_quaternion())


def _axe_local(rig, c, os_):
    """Axe de l'avant-bras (ou du bras) dans le repère de l'os `os_`."""
    de, vers = (("lowerarm", "hand") if os_.startswith(("lowerarm", "hand")) else ("upperarm", "lowerarm"))
    return (rig.repos[f"{os_}_{c}"].to_quaternion().inverted() @ (rig.pos(f"{vers}_{c}") - rig.pos(f"{de}_{c}"))).normalized()


def rotation_main(rig, c, q_avant, q_main):
    """Rotation de la main autour de l'avant-bras, par rapport au repos."""
    delta = (q_avant.inverted() @ q_main) @ rig.repos_local[f"hand_{c}"].to_quaternion().inverted()
    return autour(delta, _axe_local(rig, c, "lowerarm"))


def pronation(rig, c, W):
    """Pronation ou supination (depuis le neutre) que montre la pose W, os de l'avant-bras compris."""
    q_av = W[f"lowerarm_{c}"].to_quaternion()
    charn = charniere(rig, c, W[f"upperarm_{c}"].translation, W[f"lowerarm_{c}"].translation, W[f"hand_{c}"].translation)[1]
    delta = charn.inverted() @ q_av
    return _cote(c, neutre(rig, c) + autour(delta, _axe_local(rig, c, "lowerarm")) + rotation_main(rig, c, q_av, W[f"hand_{c}"].to_quaternion()))


def place_coude(rig, c, epaule, poignet, voulu, q_main):
    """Le coude `voulu`, tourné autour de l'axe épaule-poignet de ce qu'il faut pour ramener la pronation vers le confort."""
    axe = (poignet - epaule).normalized()
    zero = neutre(rig, c)

    def a(angle):
        coude = epaule + Quaternion(axe, math.radians(angle)) @ (voulu - epaule)
        return coude, _cote(c, zero + rotation_main(rig, c, charniere(rig, c, epaule, coude, poignet)[1], q_main))

    coude, t = a(0)
    trop = abs(t) - CONFORT
    if trop <= 0:
        return coude
    pente = ((a(10)[1] - a(-10)[1] + 180) % 360 - 180) / 20           # degrés de pronation par degré de coude
    if abs(pente) < .2:
        return coude
    angle = max(-COUDE, min(COUDE, -math.copysign(trop, t) / pente))
    return a(angle)[0]


def reste(rig, c, W):
    """Ce qu'il faut encore tourner la main (quaternion monde, à appliquer à son orientation) pour rester sous la limite, ou None."""
    t = pronation(rig, c, W)
    if abs(t) <= LIMITE + .5:
        return None
    axe = (W[f"hand_{c}"].translation - W[f"lowerarm_{c}"].translation).normalized()
    return Quaternion(axe, math.radians(math.copysign(LIMITE, t) - t))


def vrilles(rig, c, W):
    """Pose les os de vrille (et ce qu'ils portent) d'après la rotation de la main et celle du bras."""
    zero = neutre(rig, c)
    main = _cote(c, zero + rotation_main(rig, c, W[f"lowerarm_{c}"].to_quaternion(), W[f"hand_{c}"].to_quaternion())) - zero
    # rotation propre du bras : ce qu'il tourne de plus que le plus court chemin depuis sa place au repos sur la clavicule
    repos = W[f"clavicle_{c}"].to_quaternion() @ rig.repos_local[f"upperarm_{c}"].to_quaternion()
    q = W[f"upperarm_{c}"].to_quaternion()
    axe = _axe_local(rig, c, "upperarm")
    court = (repos @ axe).rotation_difference(q @ axe) @ repos
    bras = autour(court.inverted() @ q, axe)
    for parts, angle, parent in ((VRILLE_AVANT, main, "lowerarm"), (VRILLE_BRAS, bras, "upperarm")):
        for nom, part in parts.items():
            os_ = f"{nom}_{c}"
            if os_ not in rig.repos:
                continue
            local = rig.repos_local[os_]
            vrille = Quaternion(Quaternion(local.to_quaternion()) @ _axe_local(rig, c, nom), math.radians(part * angle))
            ancien = W[os_].copy()
            W[os_] = W[f"{parent}_{c}"] @ Matrix.LocRotScale(local.translation, vrille @ local.to_quaternion(), None)
            for n in rig.ordre:                       # muscles et correctifs portés par l'os de vrille : ils le suivent
                if rig.parent[n] == os_:
                    W[n] = W[os_] @ (ancien.inverted() @ W[n])
