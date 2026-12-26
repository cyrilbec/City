"""Gestes d'un personnage avec une bête, au format de docs/GESTES.md (blender/gestes.py, importé sans être modifié) -> data/faune/gestes.json.

Chaque geste porte en plus « bete » : où se tient la bête par rapport au personnage (position, cap en degrés, 0 = même direction que lui) et le clip
de la bête à lancer au même instant. Les mains libres sont posées (ancre « monde ») sur les points de contact de la bête, relus dans ses fiches.
À la date d'écriture ces gestes n'ont PAS été animés ni vus : gestes_animer.py ne lit que les fiches d'armes.

    python tools/faune/gestes_faune.py        # après referentiel.py
"""
import json
import math
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "blender"))
sys.dont_write_bytecode = True
import gestes as G                                  # noqa: E402

REF = json.loads((RACINE / "data" / "faune" / "referentiel.json").read_text(encoding="utf-8"))["animaux"]


class Bete:
    def __init__(self, ident, clip, pos, cap):
        self.a, self.ident, self.clip, self.pos, self.cap = REF[ident], ident, clip, pos, cap

    def point(self, nom, decal=(0, 0, 0)):
        """Point de contact pendant le clip, dans le repère du personnage."""
        p = self.a["points_par_clip"].get(self.clip, {}).get(nom) or self.a["points_de_contact"][nom]["m"]
        c, s = math.cos(math.radians(self.cap)), math.sin(math.radians(self.cap))
        return [round(self.pos[0] + c * p[0] - s * p[1] + decal[0], 3), round(self.pos[1] + s * p[0] + c * p[1] + decal[1], 3), round(p[2] + decal[2], 3)]

    def duree(self):
        return self.a["animations"][self.clip]["duree_s"]

    def fiche(self):
        return dict(animal=self.ident, clip=self.clip, position_m=[round(v, 3) for v in self.pos], cap_deg=self.cap, depart_s=0.)


def main_(t, pos, forme="ouverte", doigts=(1, 0, -.3), pouce=(0, 1, 0), allure="doux"):
    return G.corps(t, "monde", pos, doigts, pouce, forme, allure)


def genou_g(t):
    return G.corps(t, "cuisse_g", (.10, 0, -.12), (.4, 0, -1), (1, 0, 0), "repos")


def geste(bete, *a, **k):
    g = G.geste(*a, **k)
    g["bete"] = bete.fiche()
    g["duree_bete_s"] = bete.duree()
    return g


def devant(ident, point, x, y=0., cap=180., clip="debout"):
    """Position de la bête pour que son point `point` tombe à (x, y) devant le personnage."""
    b = Bete(ident, clip, (0, 0), cap)
    q = b.point(point)
    b.pos = (round(x - q[0], 3), round(y - q[1], 3))
    return b


def catalogue():
    res = []
    T = lambda b: max(3.0, b.duree())

    for clip, ident, fr, en in (("caresse", "faune_caresser_chien", "Caresser le chien", "Pet the dog"),
                                ("caresse_assis", "faune_caresser_chien_assis", "Caresser le chien assis", "Pet the sitting dog")):
        b = devant("chien_catahoula", "tete", .50, -.10, clip=clip)
        haut = lambda: b.point("tete", (.02, 0, .07))
        nuque = b.point("dos", (-.10, 0, .05))
        nuque = [round((u + v) / 2, 3) for u, v in zip(b.point("tete", (0, 0, .07)), nuque)]
        d = T(b)
        res.append(geste(b, ident, fr, en, "animal", d, posture="debout", droite=[
            G.ballant_d(0), main_(.9, b.point("tete", (-.02, 0, .16))), main_(1.2, haut(), "plate"), main_(1.7, nuque, "plate"), main_(2.0, haut(), "plate"),
            main_(2.5, nuque, "plate"), G.ballant_d(d)], gauche=[G.ballant_g(0), genou_g(1.0), genou_g(d - .8), G.ballant_g(d)],
            tete=[[0, 0, 0, 0], [.7, -6, -30, 0], [d - .6, -6, -30, 0], [d, 0, 0, 0]], postures=[[0, "debout"], [1.0, "accroupi"], [d - .8, "accroupi"], [d, "debout"]],
            evenements=[[1.2, "main_sur_la_bete", None], [2.6, "main_quitte", None]]))

    b = devant("chien_catahoula", "patte_avant_d", .48, -.12, clip="donne_patte")
    d = T(b)
    paume = b.point("patte_avant_d", (0, 0, -.025))
    res.append(geste(b, "faune_donner_la_patte", "Prendre la patte du chien", "Shake the dog's paw", "animal", d, droite=[
        G.ballant_d(0), main_(.8, paume, "ouverte", (1, 0, 0), (0, 0, 1)), main_(1.4, paume, "boule", (1, 0, 0), (0, 0, 1)), main_(d - .9, paume, "boule", (1, 0, 0), (0, 0, 1)),
        G.ballant_d(d)], gauche=[G.ballant_g(0), genou_g(.9), genou_g(d - .8), G.ballant_g(d)], tete=[[0, 0, 0, 0], [.6, -6, -28, 0], [d - .5, -6, -28, 0], [d, 0, 0, 0]],
        postures=[[0, "debout"], [.8, "accroupi"], [d - .7, "accroupi"], [d, "debout"]], evenements=[[1.2, "patte_dans_la_main", None]]))

    b = devant("chien_catahoula", "collier", .42, -.14, cap=-20)
    res.append(geste(b, "faune_tenir_au_collier", "Retenir le chien par le collier", "Hold the dog by the collar", "animal", 3.0, droite=[
        G.ballant_d(0), main_(.8, b.point("collier", (0, 0, .02)), "poignee", (0, 0, -1), (1, 0, 0)), main_(2.4, b.point("collier", (0, 0, .02)), "poignee", (0, 0, -1), (1, 0, 0)),
        G.ballant_d(3.0)], gauche=[G.ballant_g(0), G.ballant_g(3.0)], postures=[[0, "debout"], [.8, "penche"], [2.4, "penche"], [3.0, "debout"]],
        evenements=[[.8, "collier_saisi", None], [2.4, "collier_lache", None]]))

    b = devant("poule", "bec", .42, -.12, clip="manger_dans_la_main")
    d = T(b)
    grain = b.point("bec", (.0, 0, -.015))
    res.append(geste(b, "faune_nourrir_poule", "Donner du grain à la poule dans la main", "Hand-feed the hen", "animal", d, droite=[
        G.ballant_d(0), main_(.9, grain, "ouverte", (1, 0, -.1), (0, -1, 0)), main_(d - .7, grain, "ouverte", (1, 0, -.1), (0, -1, 0)), G.ballant_d(d)],
        gauche=[G.ballant_g(0), genou_g(.9), genou_g(d - .7), G.ballant_g(d)], tete=[[0, 0, 0, 0], [.6, -8, -34, 0], [d - .5, -8, -34, 0], [d, 0, 0, 0]],
        postures=[[0, "debout"], [.9, "accroupi"], [d - .6, "accroupi"], [d, "debout"]], evenements=[[.9, "grain_offert", None]]))

    b = Bete("poule", "repos", (1.6, -.2), 160)
    res.append(geste(b, "faune_jeter_du_grain", "Jeter du grain aux poules", "Scatter grain for the hens", "animal", 2.0, haut_du_corps=True, droite=[
        G.ballant_d(0), G.corps(.35, "hanche_d", (.06, -.02, .0), (.2, 0, -1), (1, 0, 0), "pince"), G.corps(.80, "hanche_d", (-.10, -.08, .08), (-.3, 0, -1), (1, 0, 0), "boule"),
        G.corps(1.10, "poitrine", (.42, -.26, -.28), (1, -.1, -.1), (0, 1, 0), "ouverte", "sec"), G.ballant_d(2.0)],
        buste=[[0, 0, 0, 0], [.8, 2, -12, 0], [1.1, 8, 10, 0], [2.0, 0, 0, 0]], evenements=[[1.08, "grain_lance", None]]))

    b = Bete("poule", "soumission", (.45, -.04), 0)
    d = 3.2
    pd, pg = b.point("prise_d"), b.point("prise_g")
    haut_d, haut_g = [.30, round(pd[1], 3), 1.05], [.30, round(pg[1], 3), 1.05]
    res.append(geste(b, "faune_prendre_poule", "Attraper la poule et la tenir contre soi", "Pick up the hen", "animal", d, droite=[
        G.ballant_d(0), main_(.9, pd, "boule", (1, 0, -.5), (0, 0, 1)), main_(1.3, pd, "boule", (1, 0, -.3), (0, 0, 1)), main_(2.4, haut_d, "boule", (1, 0, 0), (0, 0, 1)),
        main_(d, haut_d, "boule", (1, 0, 0), (0, 0, 1))], gauche=[
        G.ballant_g(0), main_(.9, pg, "boule", (1, 0, -.5), (0, 0, 1)), main_(1.3, pg, "boule", (1, 0, -.3), (0, 0, 1)), main_(2.4, haut_g, "boule", (1, 0, 0), (0, 0, 1)),
        main_(d, haut_g, "boule", (1, 0, 0), (0, 0, 1))], tete=[[0, 0, 0, 0], [.7, 0, -36, 0], [2.4, 0, -12, 0]],
        postures=[[0, "debout"], [.9, "accroupi"], [1.3, "accroupi"], [2.5, "debout"]],
        evenements=[[1.2, "bete_saisie", None], [1.3, "bete_clip_porte", None]]))
    res[-1]["apres"] = dict(clip_bete="porte", attache="racine de la bête entre les deux mains, sous le ventre")

    if "alligator" not in REF:                              # pas encore construit
        return res
    b = Bete("alligator", "mort", (.55, 0), 0)
    queue = b.point("queue", (0, 0, .02))
    b.pos = (round(b.pos[0] + .40 - queue[0], 3), round(b.pos[1] - queue[1], 3))
    b.cap = 0
    queue = b.point("queue", (0, 0, .02))
    res.append(geste(b, "faune_tirer_alligator_par_la_queue", "Tirer un alligator mort par la queue (à reculons)", "Drag a dead alligator by the tail", "animal", 2.0, boucle=True, droite=[
        main_(0, [queue[0], -.09, queue[2]], "poignee", (0, 0, -1), (1, 0, 0)), main_(2.0, [queue[0], -.09, queue[2]], "poignee", (0, 0, -1), (1, 0, 0))], gauche=[
        main_(0, [queue[0], .09, queue[2]], "poignee", (0, 0, -1), (1, 0, 0)), main_(2.0, [queue[0], .09, queue[2]], "poignee", (0, 0, -1), (1, 0, 0))],
        postures=[[0, "penche"], [2.0, "penche"]], evenements=[[.5, "effort", None], [1.5, "effort", None]]))
    return res


def main():
    res = catalogue()
    sortie = RACINE / "data" / "faune" / "gestes.json"
    sortie.write_text(json.dumps(dict(format="docs/GESTES.md + champ « bete »", anime=False, gestes=res), ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(res), "gestes ->", sortie)


if __name__ == "__main__":
    main()
