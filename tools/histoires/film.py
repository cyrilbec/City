"""Plans de film prêts à l'emploi pour une étape `film` (docs/HISTOIRES.md), avec les réglages appris sur la scène du cercueil.

Il évite les fautes déjà commises : la focale se calcule d'après la distance, le visage visé est la vraie tête, la lampe
tenue n'éblouit pas celui qui la porte. À importer depuis le script de la scène :

    import film
    film.visage("jack", de, "joueur", ou=marque, serre=0.5)      # gros plan : la caméra seule est à choisir
    film.objet("gant", de, point, large=40)                      # un objet de 40 cm remplit l'image
    film.lampe_tenue(mesh, vers=(-45, 0, 42))                    # pièces d'une lampe portée à la main

    python tools/histoires/film.py <distance_cm> [hauteur_cm]    # la focale à donner, en clair
"""
import math
import sys

BANDES = (1080 - 2 * 132) / 1080      # part de la hauteur visible entre les bandes noires (VCEcran.cpp)
TETE = 160                            # hauteur approchée du milieu d'une tête, personnage debout (cm)
CHAMP_MIN, CHAMP_MAX = 14, 60


def champ(distance, hauteur):
    """Focale (degrés, horizontale) pour que `hauteur` cm tiennent entre les bandes noires à `distance` cm."""
    c = 2 * math.degrees(math.atan(hauteur * 16 / 9 / BANDES / 2 / max(distance, 1)))
    return round(min(CHAMP_MAX, max(CHAMP_MIN, c)), 1)


def visible(distance, c):
    """L'inverse : combien de cm de haut on voit."""
    return 2 * distance * math.tan(math.radians(c) / 2) * 9 / 16 * BANDES


def plan(nom, de, regarde, c, apres=0.0, **k):
    """Coupe vers ce plan. `vers`, `regarde_fin`, `champ_fin`, `duree` : le mouvement ; `cacher` : le corps du joueur gênerait."""
    p = dict(nom=nom, de=de, regarde=regarde, champ=c)
    if k.pop("cacher", False):
        p["cacher_joueur"] = True
    p.update(k)
    return dict(apres=apres, plan=p)


def visage(nom, de, qui, ou, serre=0.5, apres=0.0, tete=TETE, **k):
    """Gros plan de `qui`, debout en `ou` (cm). `serre` : 0 = aux épaules (60 cm de haut), 1 = le visage seul (32 cm).
    `serre_fin` : resserre pendant `duree`. Un autre que le joueur : le joueur est caché s'il n'est pas dans le plan (`cacher=False` pour l'éviter)."""
    d = math.dist(de, (ou[0], ou[1], ou[2] + tete))
    if d < 45:
        raise ValueError(f"plan {nom} : caméra à {d:.0f} cm du visage, reculer (45 au moins)")
    h = lambda s: 60 - 28 * max(0.0, min(1.0, s))
    if "serre_fin" in k:
        k["champ_fin"] = champ(d, h(k.pop("serre_fin")))
        k.setdefault("duree", 12)
    if qui != "joueur":
        k.setdefault("cacher", True)
    k.setdefault("flou", 2.0)                                # le fond se défait : on ne voit que lui
    return plan(nom, de, "tete:" + qui, champ(d, h(serre)), apres, **k)


def objet(nom, de, vers, large, apres=0.0, **k):
    """Un objet de `large` cm, avec un peu d'air autour ; le joueur caché."""
    k.setdefault("cacher", True)
    return plan(nom, de, vers, champ(math.dist(de, vers), large * 1.25 * 9 / 16 * BANDES), apres, **k)


def lampe_tenue(mesh, vers=(-45, 0, 42), candelas=15, **k):
    """Une lampe portée : le maillage (sans ombre, sinon il cache sa flamme), la vraie lumière à l'écart de celui qui la tient,
    et une lueur faible à la flamme."""
    if math.hypot(*vers) < 40:
        raise ValueError("lampe_tenue : la vraie lumière à 40 cm au moins de la main, sinon le visage de celui qui la tient est brûlé")
    base = dict(genre_piece="lampe", k=1950, rayon=900)
    base.update(k)
    return [dict(mesh=mesh, p=[0, 0, 0], sans_ombre=True),
            dict(base, p=list(vers), candelas=candelas, ombres=True),
            dict(base, p=[0, 0, -17], candelas=1.2, rayon=160, ombres=False)]


# ---- mouvements (docs/royal/DECOUPAGE.md : quand s'en servir)
def _avec(action, **k):
    action["plan"].update(k)
    return action


def courbe(action, par, vers, duree=10, depart=0.0):
    """La caméra passe par `par` et finit en `vers` : arrivée sur un lieu, grue."""
    return _avec(action, par=par, vers=vers, duree=duree, depart=depart)


def portee(action, force=.4):
    """Caméra à la main : effort, malaise. Rien au moment le plus dur."""
    return _avec(action, epaule=force)


def bascule(action, de, vers, quand=1.5, duree=.8, ouverture=2.0):
    """La netteté passe du point `de` au point `vers` (ou « tete:<acteur> »), `quand` secondes après la coupe."""
    return _avec(action, flou=ouverture, nettete=de, nettete_fin=vers, bascule=[quand, duree])


def creuser(nom, de, vers, cible, ou, c, duree=5, apres=0.0, tete=TETE, **k):
    """Avancer en ouvrant : le visage garde sa taille, le fond s'éloigne. Une fois par scène au plus."""
    p = (ou[0], ou[1], ou[2] + tete)
    large = math.tan(math.radians(c) / 2) * math.dist(de, p)
    fin = 2 * math.degrees(math.atan(large / math.dist(vers, p)))
    if not 10 < fin < 80:
        raise ValueError(f"plan {nom} : focale d'arrivée de {fin:.0f} degrés, avancer ou reculer moins")
    return plan(nom, de, cible, c, apres, vers=vers, champ_fin=round(fin, 1), duree=duree, **k)


def dessus(nom, centre, haut, vers_haut, c, apres=0.0, **k):
    """Vue de dessus. `vers_haut` : [dx, dy] (cm), le côté du sol qui sera en haut de l'image."""
    n = math.hypot(*vers_haut)
    de = [round(centre[0] - vers_haut[0] / n * 8, 1), round(centre[1] - vers_haut[1] / n * 8, 1), centre[2] + haut]
    return plan(nom, de, centre, c, apres, **k)


def pendant(secondes, action):
    """Le même plan, mais la coupe tombe `secondes` après le début de la réplique en cours : on montre celui qui écoute."""
    action.pop("apres", None)
    action["pendant"] = secondes
    return action


def cote(camera, a, b):
    """De quel côté de la ligne entre `a` et `b` est la caméra : +1, -1, ou 0 si elle est presque dessus."""
    x, y = b[0] - a[0], b[1] - a[1]
    d = (x * (camera[1] - a[1]) - y * (camera[0] - a[0])) / max(1e-6, math.hypot(x, y))
    return 0 if abs(d) < 12 else (1 if d > 0 else -1)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    d = float(sys.argv[1])
    if len(sys.argv) > 2:
        print(champ(d, float(sys.argv[2])))
    else:
        for h, n in ((32, "visage seul"), (46, "visage"), (60, "aux épaules"), (100, "à la taille"), (190, "en pied")):
            print(f"{n:12} {h:3} cm : champ {champ(d, h)}")
