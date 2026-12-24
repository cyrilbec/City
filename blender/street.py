"""Vie de rue : passants, véhicules, calèches, artistes, terrasses, plaques, marquages, mobilier."""
import math
import random

import autos
import habiter
from buildings import Z0
from meshbuf import Frame, MeshBuf
from nature import LITTER
from streetlife import POLE_WIRES
from usure import street_wear

CELL = 4.
PAINT = ("#1c1e21", "#1c1e21", "#c9ccd0", "#c9ccd0", "#e9e8e4", "#e9e8e4", "#e9e8e4", "#6b7076", "#8c1418", "#23406e", "#4a5a4a", "#7a6a52", "#9fb0bd")
SHADE = ("#b3202a", "#b3202a", "#e4dcc8", "#1f5f3f", "#27508c", "#d98a1f", "#e9e4d6", "#6a2a7a")
# tenues : le blanc pur (1, 1, 1) garde les couleurs d'origine
TOPS = ((1, 1, 1),) * 4 + ("#e9e6df", "#e9e6df", "#1d1e22", "#2b3442", "#7b2430", "#a83a2c", "#c98a2c", "#d9c27a", "#3f5f46", "#6f8f7a", "#2f5f8a", "#8fb0c9", "#5a3a6e", "#c77f93", "#e0a58a", "#6b6d72", "#b7b2a6", "#1f6f78")
PANTS = ((1, 1, 1),) * 5 + ("#1c1d21", "#1c1d21", "#2a3347", "#3f4b5e", "#8a7a5e", "#b3a382", "#5c5f63", "#e4e0d6", "#4a3a2c", "#4c5640")
CLOTH = ("#5b2180", "#8c1f2c", "#1f3f7a", "#1f5f4a", "#20202a", "#c9962b")
# rues où des poteaux de bois portent des fils ; pas sur Royal, Bourbon, Chartres, Decatur, Saint-Pierre, Orléans... qui entourent les vues phares
WIRED = ("Burgundy St", "Dauphine St", "N Rampart St", "Esplanade Ave", "Ursulines Ave", "Governor Nicholls St", "Barracks St", "Dumaine St", "St. Philip St")
COIN = ("napoleon_house",)                # repères d'angle : pas de zone « abords de monument » ni de vols de pigeons
TREES = {"oak": 10., "tree0": 5., "tree1": 5., "tree2": 5., "tree_small": 3.}
BUSY = {"Bourbon St": 1., "Royal St": 1., "Chartres St": .85, "Decatur St": .9, "Orleans St": .7, "St. Peter St": .7, "St. Ann St": .7, "Canal St": .6}


class Occupied:
    """Ce qui est déjà posé au sol, pour ne rien planter dans un poteau ou devant une porte."""
    SOLID = {"column": .2, "post": .2, "street_lantern": .35, "modern_lamp": .4, "door": 1., "arch_door": 1., "carriageway": 1.8,
             "door_persiennes": 1., "door_panneaux": 1., "door_vitree": 1., "door_ouverte": 1., "arch_door_ouverte": 1., "pot_porte0": .24, "pot_porte1": .24, "pot_porte2": .24, "pot_porte3": .24,
             "gate_post": .8, "bench": 1.}

    def __init__(self, inst):
        self.grid = {}
        for name, r in [*self.SOLID.items(), *((k, 1.) for k in inst.pts if k.startswith("nap_porte"))]:      # nap_porte : portes vitrées du Napoléon
            for p in inst.pts.get(name, ()):
                if p[2] < .6:
                    self.add(p[0], p[1], r)

    def add(self, x, y, r):
        self.grid.setdefault((int(x // CELL), int(y // CELL)), []).append((x, y, r))

    def free(self, x, y, r):
        i, j = int(x // CELL), int(y // CELL)
        return all(math.hypot(x - a, y - e) > r + q for u in (-1, 0, 1) for v in (-1, 0, 1)
                   for a, e, q in self.grid.get((i + u, j + v), ()))


class Life:
    def __init__(self, city, inst, have, folk, clear, shops, night=False):
        self.city, self.inst, self.have, self.rng = city, inst, have, random.Random(11)
        self.occ = Occupied(inst)
        self.b = MeshBuf()                                  # fils et revêtements, en un seul maillage
        self.walkers = [k for k in folk if k.startswith("marche")]
        self.standers = [k for k in folk if k.startswith("debout")]
        self.sitters = [k for k in folk if k.startswith("assis")]
        self.crowd = city.get("crowd", 1.) if folk else 0
        self.us = city.get("signs") == "us"
        self.recent, self.shops, self.poles, self.night = [], shops, {}, night
        self.rw = random.Random(2024)                       # fils, poteaux et façades : tirage à part
        self.cables = []                                    # (départ, arrivée, genre) : traversées de rue et branchements aux façades
        self.parcels = {}                                   # parcelles bâties, pour savoir s'il y a un mur où accrocher un câble
        for P in city["parcels"]:
            if P["use"] == "built":
                xs, ys = [q[0] for q in P["poly"]["pts"]], [q[1] for q in P["poly"]["pts"]]
                for i in range(int(min(xs) // 30), int(max(xs) // 30) + 1):
                    for j in range(int(min(ys) // 30), int(max(ys) // 30) + 1):
                        self.parcels.setdefault((i, j), []).append((min(xs), min(ys), max(xs), max(ys), P["poly"]["pts"]))
        self.posts = {}                                     # poteaux de galerie du rez-de-chaussée : un mur galerie ne reçoit pas de câble
        for p in inst.pts.get("column", ()):
            if p[2] < .6:
                self.posts.setdefault((int(p[0] // 8), int(p[1] // 8)), []).append((p[0], p[1]))
        self.futs = {}                                      # tous les poteaux au sol (« column~… » compris) : rien ne les traverse
        for name, pts in inst.pts.items():
            if name.startswith("column") or name == "post":
                for p in pts:
                    if p[2] < .6:
                        self.futs.setdefault((int(p[0] // 8), int(p[1] // 8)), []).append((p[0], p[1]))
        self.rng2 = random.Random(77)                       # tirages ajoutés après coup (modèles de voiture) : ne décalent pas ceux de la vie de rue
        self.tree_grid = {}                                 # grands arbres, pour les racines qui soulèvent les trottoirs
        for name, reach in TREES.items():
            for p in inst.pts.get(name, ()):
                self.tree_grid.setdefault((int(p[0] // 20), int(p[1] // 20)), []).append((p[0], p[1], reach))
        self.calm = []                                      # abords des monuments : garnis à part
        for l in city["landmarks"]:
            if l["type"] in COIN:
                continue
            c, s, h = math.cos(l["angle"]), math.sin(l["angle"]), l["depth"] / 2
            self.calm.append((l["origin"][0] - s * h, l["origin"][1] + c * h, max(l["width"], l["depth"]) / 2 + (13.5 if l["type"] == "jackson_square" else -1.)))
        self.clear = [tuple(c) for c in clear]
        for x, y in clear:                                  # rien devant l'objectif des points de vue
            self.occ.add(x, y, 6.5)

    def put(self, name, x, y, rot, r, scale=1., z=Z0, tint=(1, 1, 1), anywhere=False, tint2=(1, 1, 1)):
        if name in NEED and name not in self.have:
            return False
        if name in ("trash_can", "trash_bag"):              # pas à travers un poteau de galerie : on les écarte du fût
            cx, cy = int(x // 8), int(y // 8)
            for px, py in (q for i in (cx - 1, cx, cx + 1) for j in (cy - 1, cy, cy + 1) for q in self.futs.get((i, j), ())):
                d = math.hypot(x - px, y - py)
                if d < .42:
                    ux, uy = ((x - px) / d, (y - py) / d) if d > .01 else (1., 0.)
                    x, y = px + ux * .42, py + uy * .42
        if not self.occ.free(x, y, r) or not (anywhere or all(max(abs(x - a), abs(y - e)) > h for a, e, h in self.calm)):
            return False
        self.occ.add(x, y, r)
        self.inst.add(autos.variante(name, x, y), (x, y, z), rot, scale, tint, tint2)
        return True

    # ------------------------------------------------------------ passants
    def person(self, kind, x, y, rot, z=Z0, anywhere=False, r=.3):
        pool = {"marche": self.walkers, "debout": self.standers, "assis": self.sitters}[kind]
        return bool(pool) and self.put(self.pick(pool), x, y, rot, r, self.rng.uniform(.98, 1.03), z, self.rng.choice(TOPS), anywhere, self.rng.choice(PANTS))

    def pick(self, pool):
        """Tire une pose en évitant les personnages placés juste avant : pas de jumeaux côte à côte."""
        k = self.rng.choice([k for k in pool if k.split("_")[1] not in self.recent] or pool)
        self.recent = (self.recent + [k.split("_")[1]])[-9:]
        return k

    def group(self, at, a, s, d, anywhere=False, z=Z0):
        """Un ou deux marcheurs dans le même sens, ou un petit groupe qui bavarde."""
        rng = self.rng
        if rng.random() < .24:
            n = rng.choice((2, 2, 3))
            t0 = rng.uniform(0, 6)
            for k in range(n):
                t = t0 + 2 * math.pi * k / n
                x, y = at(s + .48 * math.cos(t), d + .48 * math.sin(t))
                self.person("debout", x, y, a + t - math.pi / 2, z, anywhere, .2)         # tourné vers le centre
        else:
            rot = a + math.pi / 2 * rng.choice((-1, 1))
            for k in range(rng.choice((1, 1, 2, 2))):
                self.person("marche", *at(s + rng.uniform(-.15, .15), d + .62 * k), rot + rng.gauss(0, .08), z, anywhere)

    def seated(self, x, y, rot, anywhere=True, z=Z0):
        """Assis sur un siège placé en (x, y), tourné comme lui."""
        if self.sitters:
            rng = self.rng
            self.inst.add(self.pick(self.sitters), (x - .12 * math.sin(rot), y + .12 * math.cos(rot), z), rot, 1., rng.choice(TOPS), rng.choice(PANTS))

    # ------------------------------------------------------------ calèche
    def carriage(self, x, y, rot, riders, anywhere=False):
        f = lambda s, d: (x + s * math.cos(rot) + d * math.sin(rot), y + s * math.sin(rot) - d * math.cos(rot))      # d : vers l'avant
        spots = [f(0, d) for d in (-1.2, .8, 3., 4.5)]
        if not all(self.occ.free(*p, 1.) for p in spots):
            return
        if not anywhere and any(max(abs(x - a), abs(y - e)) <= h for a, e, h in self.calm):
            return
        for p in spots:
            self.occ.add(*p, 1.2)
        rng = self.rng
        self.inst.add(rng.choice(("caleche_verte", "caleche_noire", "caleche_rouge", "caleche_bleue")), (x, y, .0), rot)
        self.inst.add("mule", (*f(0, 3.55), 0.), rot)
        seats = [(-.28, 1.35)] + [(s * .32, -y_) for y_ in (-.5, .45, 1.4) for s in (-1, 1) if rng.random() < riders]
        for s, d in seats:
            if self.sitters:
                self.inst.add(self.pick(self.sitters), (*f(s, d), .74), rot, 1., rng.choice(TOPS), rng.choice(PANTS))

    # ------------------------------------------------------------ une rue
    def street(self, p, q, lab, nxt):
        rng, city = self.rng, self.city
        st, len_ = city["streets"][lab], math.dist(p, q)
        u = ((q[0] - p[0]) / len_, (q[1] - p[1]) / len_)
        v = (-u[1], u[0])                                    # vers l'îlot
        a = math.atan2(u[1], u[0])
        walk, road = st["sidewalk"], st["width"] - 2 * st["sidewalk"]
        at = lambda s, d: (p[0] + u[0] * s + v[0] * d, p[1] + u[1] * s + v[1] * d)
        busy = (BUSY.get(lab, .22) if city.get("subtropical") else .75 if st["class"] == "main" else .4) * self.crowd
        # sens unique : toujours le même pour une rue donnée
        e = 1 if sum(map(ord, lab)) % 2 else -1
        way = e if (u[0] + u[1] > 0) else -e                 # +1 : les voitures vont vers q
        oneway = road < 10
        if not oneway:
            way = -1                                         # on roule à droite
        if self.us:                                          # en premier : les poteaux d'angle ont priorité
            self.corner(at, a, len_, walk, lab, nxt, way if oneway else 0)
        self.put("hydrant", *at(rng.uniform(5, 8), .55), a, .35)
        if rng.random() < .35:
            self.put("utility_box", *at(len_ - rng.uniform(7, 11), .55), a, .5)
        for s in (4.2, len_ - 4.2):
            self.inst.add("avaloir", (*at(s, 0), 0.), a)
        s = rng.uniform(6, 12)
        while s < len_ - 6:                                  # bord du trottoir
            if rng.random() < .5:
                if self.put("trash_can", *at(s, .5), rng.uniform(0, 6), .35):
                    if rng.random() < .2 + .4 * busy:
                        self.inst.add("trop_plein", (*at(s, .5), Z0 + .82), rng.uniform(0, 6))
                    self.litter(at, s, .5, rng.randint(1, 2 + int(5 * busy)), .55)
                    self.flock(*at(s + rng.uniform(1, 2), .9), rng.choice((0, 0, 2, 3, 4)), .5)
                    for _ in range(rng.choice((0, 0, 0, 1, 2, 3))):
                        self.put("trash_bag", *at(s + rng.uniform(.45, 1.1) * rng.choice((-1, 1)), rng.uniform(.4, .75)), rng.uniform(0, 6), .12, rng.uniform(.8, 1.15))
            elif rng.random() < .3:                          # vélos attachés au bord du trottoir
                for k in range(rng.choice((1, 1, 2, 3))):
                    self.put("bike", *at(s + .75 * k, .62), a + rng.choice((0, math.pi)) + rng.gauss(0, .1), .33, 1., tint=rng.choice(PAINT + ("#2f8fb8", "#c9502f")))
            s += rng.uniform(13, 26)
        s = rng.uniform(5, 9)
        while s < len_ - 5:                                  # pied des façades
            k, d = rng.random(), walk - .32
            if k < .42:
                self.potted(*at(s, d), a)
            elif k < .56 and walk > 2.2:
                self.put("chalkboard", *at(s, d - .25), a + math.pi / 2 + rng.uniform(-.3, .3), .5)
            elif k < .56 + .2 * busy and walk > 2.2:
                self.bistro(at, a, s, d - .1)
            s += rng.uniform(5, 11)
        if road > 6.5 and st["class"] != "pedestrian":
            full = .1 if lab in ("Bourbon St", "Royal St") else .62
            s = rng.uniform(8, 13)
            while s < len_ - 9:                              # stationnement le long du trottoir
                if rng.random() < full and (not oneway or u[0] + u[1] > 0 or rng.random() < .25):
                    rot = a + math.pi / 2 * way + rng.gauss(0, .012)
                    k = rng.choice(("car_sedan",) * 4 + ("car_suv",) * 4 + ("car_pickup",) * 2 + ("car_van",))
                    c, r = at(s, -1.18), 2.2
                    if rng.random() < .03:
                        self.put("car", *c, rot, r, z=0)
                    else:
                        tint = "#e9e8e4" if k == "car_van" else rng.choice(PAINT)
                        if k == "car_sedan" and self.rng2.random() < .38:        # compactes et taxis : tirage à part
                            k = "car_taxi" if self.rng2.random() < (.45 if busy > .5 else .12) else "car_compact"
                        if k == "car_taxi":
                            tint = self.rng2.choice(("#e8b61a", "#e8b61a", "#e0a914", "#ecc22a"))
                        self.put(k, *c, rot, r, z=0, tint=tint)
                s += rng.uniform(5.6, 8.5)
            if busy > .6 and rng.random() < .3 and oneway:
                self.carriage(*at(len_ * rng.uniform(.3, .7), -road / 2), a + math.pi / 2 * way, .7)
        wired = lab in WIRED or (self.us and not city.get("subtropical") and st["class"] != "main")
        if wired and u[0] + u[1] > 0:
            for k in range(max(2, round(len_ / 36))):
                s = 3.6 + (len_ - 7.2) * k / (max(2, round(len_ / 36)) - 1)
                for off in (0, .8, -.8, 1.6):
                    kind = self.rw.choice(("poteau_bois",) * 5 + ("poteau_tr1",) * 3 + ("poteau_tr2",))
                    if self.put(kind, *at(s + off, .45), a + math.pi / 2, .2):
                        x, y = at(s + off, .45)
                        self.poles.setdefault((lab, round(at(0, 0)[abs(u[0]) > abs(u[1])] / 20)), []).append((x * u[0] + y * u[1], x, y, a))
                        self.service(at, s + off, walk, road, x, y, a)
                        break
        self.ground(at, a, len_, walk, road, lab, busy)
        s = rng.uniform(1, 8)
        while s < len_ - 1 and busy:                         # passants
            if rng.random() < .1:
                self.flock(*at(s + 1.5, walk * .5), rng.randint(2, 6), .55)
            self.group(at, a, s, rng.uniform(.85, max(.9, walk - .95)))
            s += rng.uniform(2.5, 9) / busy ** 1.4
        if lab == "Bourbon St" and u[0] + u[1] > 0:          # bornes qui ferment la rue aux voitures
            for s in (walk + 2.2, len_ - walk - 2.2):
                for d in (-.75, -1.75, -road + 1.75, -road + .75):
                    self.put("borne_fonte", *at(s, d), 0, .2, z=0.)
        if lab == "Bourbon St" and busy:                     # la chaussée est aux piétons
            s = rng.uniform(1, 4)
            while s < len_ - 1:
                self.group(at, a, s, -rng.uniform(.5, road / 2), z=0.)
                s += rng.uniform(2, 8) / busy

    # ------------------------------------------------------------ verdure, étals, déchets, oiseaux
    def potted(self, x, y, a):
        """Plante en pot : espèces et contenants variés."""
        rng = self.rng
        k = rng.random()
        if k < .3 or "calathea" not in self.have:
            self.put(rng.choice(("pot_a", "pot_b", "bac_oranger", "bac_fleuri")), x, y, rng.uniform(0, 6), .33, rng.uniform(.85, 1.15))
        elif k < .5:
            self.put(rng.choice(("bac_oranger", "bac_fleuri")), x, y, rng.uniform(0, 6), .36, rng.uniform(.85, 1.1))
        elif k < .72:
            if self.put("planter_box", x, y, a, .5):
                for s in (-.24, .24):
                    self.inst.add(rng.choice(("heliophila", "shrub", "anthurium")), (x + s * math.cos(a), y + s * math.sin(a), Z0 + .34), rng.uniform(0, 6), rng.uniform(.8, 1.1))
        else:
            k = rng.uniform(1.4, 1.9)
            if self.put("clay_pot", x, y, rng.uniform(0, 6), .28, k):
                self.inst.add(rng.choice(("calathea", "anthurium", "heliophila", "shrub")), (x, y, Z0 + .185 * k), rng.uniform(0, 6), rng.uniform(.9, 1.2))

    def litter(self, at, s, d, n, spread):
        """Déchets autour d'un point ; le vent et le balayage les rassemblent dans le caniveau."""
        rng = self.rng
        for _ in range(n):
            x, e = s + rng.gauss(0, spread), d + rng.gauss(0, spread * .6)
            if rng.random() < .4:
                e = -abs(rng.gauss(.1, .08))
            if -.03 < e < .06:
                e = -.07
            k = rng.choice(LITTER)
            self.inst.add(k, (*at(x, e), Z0 if e > 0 else .004), rng.uniform(0, 6), rng.uniform(.9, 1.1))

    def flock(self, x, y, n, spread, z=Z0):
        """Pigeons : la plupart picorent, tournés un peu au hasard."""
        rng = self.rng
        for _ in range(0 if self.night else n):               # la nuit, les pigeons dorment
            p = (x + rng.gauss(0, spread), y + rng.gauss(0, spread))
            if self.occ.free(*p, .05):
                self.inst.add(rng.choice(("pigeon0", "pigeon1", "pigeon1", "pigeon2")), (*p, z), rng.uniform(0, 6.28), rng.uniform(.92, 1.1))

    def ground(self, at, a, len_, walk, road, lab, busy):
        """Caniveau, joints et pied des murs : feuilles, mégots, herbes folles, taches."""
        seen, trees = set(), []                                  # arbres à moins de 20 m du bord, côté îlot
        for s in range(0, int(len_) + 15, 15):
            x, y = at(min(s, len_), 5)
            for i in (-1, 0, 1):
                for j in (-1, 0, 1):
                    for t in self.tree_grid.get((int(x // 20) + i, int(y // 20) + j), ()):
                        if t not in seen:
                            seen.add(t)
                            trees.append(t)
        street_wear(self.b, at, len_, walk, road, lab, busy, self.city.get("subtropical"), trees)
        rng, add = self.rng, self.inst.add
        s = rng.uniform(0, 2)
        while s < len_:
            k = rng.random()
            if k < .55:
                add(rng.choice(("feuilles0", "feuilles1")), (*at(s, -.13), .002), a + rng.choice((0, math.pi)), (rng.uniform(.7, 1.3), rng.uniform(.8, 1.2), 1))
            elif k < .72:
                add("feuilles2", (*at(s, walk - .2), Z0), a + rng.choice((0, math.pi)), rng.uniform(.7, 1.1))
            if rng.random() < .25 + .4 * busy:
                d = rng.choice((-.14, .25, walk - .4))
                add("megots", (*at(s + 1, d), Z0 if d > 0 else .003), a)
            if rng.random() < .1 + .9 * busy:
                add("gommes", (*at(s, walk * .5), Z0), a + rng.choice((0, math.pi)), (1, walk / 2.2, 1))
            if rng.random() < .12 + .6 * busy:
                self.litter(at, s, rng.choice((-.1, -.1, .3, walk - .3)), rng.choice((1, 1, 2)), .3)
            if "weed_a" in self.have and rng.random() < .55 - .3 * busy:
                add(rng.choice(("weed_a", "weed_b", "weed_b")), (*at(s + .6, rng.choice((-.015, walk - .04, walk - .04))), Z0 - .01), rng.uniform(0, 6), rng.uniform(.45, 1.))
            if lab in ("Bourbon St", "Royal St", "Orleans St", "St. Peter St") and rng.random() < (.6 if lab == "Bourbon St" else .16):
                d = rng.choice((-.16, -.3, .4, walk - .5, -road * rng.uniform(.1, .4)))
                add("perles", (*at(s + .3, d), Z0 + .001 if d > 0 else .003), rng.uniform(0, 6), rng.uniform(.8, 1.1), rng.choice(("#5b2180", "#d9a21b", "#157a3c", "#b9bdc2")))
            s += rng.uniform(1.6, 3.2)

    def storefronts(self):
        """Marchandises, stores et plantes devant chaque commerce."""
        rng = self.rng
        for F, L, kind, bare in self.shops:
            put = lambda n, s, d, r, **kw: self.put(n, *F.p(s, d, 0)[:2], F.angle, r, **kw)
            some = lambda: L * rng.uniform(.12, .88)
            if bare and rng.random() < .7:                       # store de toile
                self.inst.add("store", F.p(.25, 0, 3.45), F.angle, (L - .5, 1, 1), rng.choice(SHADE))
            for n, r, d in {0: (("cartes", .3, -.35),), 1: (("etal_fruits", .85, -.02), ("tonneau", .42, -.48)), 2: ((f"chevalet{rng.randrange(3)}", .4, -.5),), 3: (("portant", .6, -.4), ("cartes", .3, -.35)),
                            5: (("etal_fleurs", .9, -.02), ("seaux_fleurs", .45, -.3), ("seaux_fleurs", .45, -.3)), 6: (("bac_livres", .6, -.04), ("cartes", .3, -.35)), 7: (("menu", .25, -.4),),
                            8: (("bac_disques", .6, -.04),), 9: (("tonneau", .42, -.48),)}.get(kind, ()):
                if rng.random() < .8:
                    for _ in range(4):
                        if put(n, some(), d, r):
                            break
            if rng.random() < .5:
                for s in (.35, L - .35):
                    x, y, _ = F.p(s, -.36, 0)
                    self.potted(x, y, F.angle)
            if "carton" in self.have and rng.random() < .14:      # livraison en cours
                s = some()
                if put("diable", s, -.5, .4):
                    for k in range(3):
                        self.inst.add(rng.choice(("carton", "carton", "cageot")), F.p(s + .7, -.45, .34 * k), F.angle + rng.gauss(0, .12))

    def sky(self):
        """Vols de pigeons au-dessus de la place, mouettes côté fleuve."""
        rng, city = self.rng, self.city
        spots = [(l["origin"][0] - math.sin(l["angle"]) * l["depth"] / 2, l["origin"][1] + math.cos(l["angle"]) * l["depth"] / 2) for l in city["landmarks"] if l["type"] not in COIN] or [(0, 0)]
        for cx, cy in spots:
            for _ in range(3):
                x, y, z, t = cx + rng.uniform(-38, 38), cy + rng.uniform(-38, 30), rng.uniform(9, 24), rng.uniform(0, 6.28)
                for _ in range(0 if self.night else rng.randint(7, 16)):
                    self.inst.add(rng.choice(("vol0", "vol1")), (x + rng.gauss(0, 2.4), y + rng.gauss(0, 2.4), z + rng.gauss(0, .9)), t + rng.gauss(0, .22), rng.uniform(.95, 1.1))
        if city["water"]:
            wx, wy = [p[0] for p in city["water"]], [p[1] for p in city["water"]]
            x0, x1 = max(min(wx), city["bounds"][0]), min(max(wx), city["bounds"][2])
            for _ in range(60):
                self.inst.add(rng.choice(("mouette0", "mouette1", "mouette1")), (rng.uniform(x0, x1), max(wy) + rng.uniform(-40, 45), rng.uniform(6, 22)), rng.uniform(0, 6.28), rng.uniform(.95, 1.2))

    # ------------------------------------------------------------ fils : chaînettes, faisceaux, traversées de rue, branchements
    def built(self, x, y):
        """Y a-t-il une parcelle bâtie en ce point ?"""
        for x0, y0, x1, y1, pts in self.parcels.get((int(x // 30), int(y // 30)), ()):
            if x0 <= x <= x1 and y0 <= y <= y1:
                n, c = len(pts), False
                for i in range(n):
                    (ax, ay), (bx, by) = pts[i], pts[(i + 1) % n]
                    if (ay > y) != (by > y) and x < ax + (y - ay) / (by - ay) * (bx - ax):
                        c = not c
                if c:
                    return True
        return False

    def gallery(self, x, y, r=3.4):
        """Une galerie sur poteaux borde-t-elle ce trottoir ?"""
        i, j = int(x // 8), int(y // 8)
        return any(math.hypot(x - a, y - e) < r for u in (-1, 0, 1) for v in (-1, 0, 1) for a, e in self.posts.get((i + u, j + v), ()))

    def service(self, at, s, walk, road, x, y, a):
        """Câbles qui quittent un poteau : une traversée de la rue en biais, un branchement sur la façade du même côté, là où le mur est nu."""
        r = self.rw
        v = (-math.sin(a), math.cos(a))
        att = [(.3, 8.2, "tors"), (.24, 6.7, "tv"), (.28, 6.28, "fibre")]
        P = lambda ox, z: (x + ox * v[0], y + ox * v[1], Z0 + z)
        if r.random() < .6:
            s2 = s + r.uniform(-9, 9)
            T = at(s2, -(road + walk) - .03)
            if self.built(*at(s2, -(road + walk) - .6)) and not self.gallery(*at(s2, -road - .3), 4.5):
                zt = r.uniform(7.2, 8.8)
                for k, (ox, z, kind) in enumerate(att):
                    if k == 0 or r.random() < .75:
                        B = at(s2 + .35 * (k - 1), -(road + walk) - .03)
                        self.cables.append((P(ox, z), (*B, Z0 + zt - .3 * k), kind))
        if r.random() < .55:
            s2 = s + r.uniform(-2, 2)
            if self.built(*at(s2, walk + .6)) and not self.gallery(*at(s2, .4)):
                ox, z, kind = att[r.choice((0, 1, 1, 2))]
                B = at(s2, walk - .03)
                self.cables.append((P(ox, z), (*B, Z0 + r.uniform(6., 7.4)), "tors" if kind == "tors" else "tv"))

    def cable(self, A, B, sag, r, mat="rubber", n=3, k=16):
        """Fil de A à B suspendu en chaînette : flèche `sag` à mi-portée."""
        L = math.hypot(B[0] - A[0], B[1] - A[1]) or 1.
        a = L * L / (8 * max(sag, 1e-3))                      # paramètre de la chaînette
        for _ in range(30):                                   # affine : sag = a (cosh (L / 2a) - 1)
            f = a * (math.cosh(L / (2 * a)) - 1)
            a *= f / sag if sag > 1e-3 else 1
        den = 1 - math.cosh(L / (2 * a))
        pts = []
        for i in range(k + 1):
            t = i / k
            g = (math.cosh((t - .5) * L / a) - math.cosh(L / (2 * a))) / den if sag > 1e-3 else 0.
            pts.append((A[0] + (B[0] - A[0]) * t, A[1] + (B[1] - A[1]) * t, A[2] + (B[2] - A[2]) * t - sag * g))
        self.b.tube(pts, r, mat, n=n)
        return pts

    def wires(self):
        """Fils entre les poteaux d'une même rue : phases, neutre, torsadé, faisceaux de télécoms avec leur porteur et leurs boîtes d'épissure ; puis les câbles vers les façades."""
        b = self.b
        for (lab, ax), P in self.poles.items():
            P.sort()
            for (s0, x0, y0, a0), (s1, x1, y1, a1) in zip(P, P[1:]):
                n = math.dist((x0, y0), (x1, y1))
                if n > 62 or n < 5:
                    continue
                rr = random.Random(f"{x0:.1f}|{y0:.1f}")
                v = (-math.sin(a0), math.cos(a0))
                for o, z, rad, mat, sg in POLE_WIRES:
                    A, B = (x0 + o * v[0], y0 + o * v[1], Z0 + z), (x1 + o * v[0], y1 + o * v[1], Z0 + z)
                    sag = sg * n * rr.uniform(.85, 1.2) * (1.15 if n > 40 else 1.)
                    pts = self.cable(A, B, sag, rad, mat, n=3 if rad < .02 else 6)
                    if rad > .025:                           # câble TV : porteur d'acier au-dessus, boîte d'épissure suspendue
                        self.cable((A[0], A[1], A[2] + .09), (B[0], B[1], B[2] + .09), sag * .96, .0035, "alloy", n=3)
                        t = rr.uniform(.25, .7)
                        i = int(t * 16)
                        p, q = pts[i], pts[i + 1]
                        d = math.hypot(q[0] - p[0], q[1] - p[1]) or 1
                        F = Frame((p[0], p[1], p[2] - .09), ((q[0] - p[0]) / d, (q[1] - p[1]) / d))
                        b.box(F, -.3, .3, -.06, .06, -.05, .08, "rubber")
                        b.tube([(p[0], p[1], p[2]), (p[0], p[1], p[2] - .04)], .004, "alloy", n=3)
                    if rad > .017 and rr.random() < .35:     # boucle de réserve de câble
                        i = rr.randrange(3, 13)
                        p = pts[i]
                        w = (pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1])
                        d = math.hypot(*w) or 1
                        w = (w[0] / d, w[1] / d)
                        loop = [(p[0] + w[0] * .28 * math.sin(t), p[1] + w[1] * .28 * math.sin(t), p[2] - .22 * (1 - math.cos(t))) for t in (k * 6.2832 / 16 for k in range(17))]
                        b.tube(loop, rad * .8, "rubber", n=4)
        for A, B, kind in self.cables:                       # câbles vers les façades : crochet de scellement et chaînette lâche
            rad = {"tors": .014, "tv": .015, "fibre": .01}[kind]
            L = math.hypot(B[0] - A[0], B[1] - A[1])
            self.cable(A, B, .03 * L + .05, rad, "rubber", n=4, k=10)
            F = Frame(B, (1, 0))
            b.box(F, -.04, .04, -.04, .04, -.06, .02, "alloy")
            b.tube([B, (B[0], B[1], B[2] + .1)], .006, "alloy", n=4)
        return b

    def bistro(self, at, a, s, d):
        """Guéridon, deux chaises, parfois deux clients."""
        rng = self.rng
        if not self.put("gueridon", *at(s, d), 0, .75, tint="#20242a"):
            return
        for k in (-1, 1):
            x, y = at(s + k * .68, d)
            rot = a - k * math.pi / 2
            self.inst.add("chaise", (x, y, Z0), rot + rng.gauss(0, .12), 1., "#20242a")
            if rng.random() < .55 * min(1, self.crowd):
                self.seated(x, y, rot)

    def corner(self, at, a, len_, walk, lab, nxt, way):
        """Lampadaire d'angle portant les plaques, carreaux de faïence, STOP et sens unique."""
        rng = self.rng
        spot = next((c for c in ((.62, .62), (1.5, .5), (.5, 1.5), (2.3, .5), (3.2, .5)) if self.occ.free(*at(len_ - c[0], c[1]), .1)), None)
        lamp = self.city["lamp"] == "lantern"
        if spot and nxt in self.city["streets"]:
            x, y = at(len_ - spot[0], spot[1])
            if self.put("street_lantern" if lamp else "modern_lamp", x, y, a, .2):
                for k, (n, r) in enumerate(((lab, a + math.pi), (nxt, a + math.pi / 2))):
                    self.inst.add(f"plaque:{n}", (x, y, Z0 + (2.42 if lamp else 3.) + .42 * k), r)
                if way:
                    t = a if way > 0 else a + math.pi
                    off = .1
                    self.inst.add("oneway_sign", (x + off * math.sin(t), y - off * math.cos(t), Z0 + 1.95), t)
        if self.city.get("subtropical") and nxt in self.city["streets"]:
            x, y = at(len_ - 1.25 - walk * .4, walk * .5)
            if all(max(abs(x - c), abs(y - e)) > h for c, e, h in self.calm):
                self.inst.add(f"carreaux:{lab}", (x, y, Z0), a)
        if way < 0 or (way == 0 and rng.random() < .5):      # arrivée au carrefour, à droite
            for s in (walk + 1.1, walk + 1.9):
                if self.put("stop_sign", *at(s, .4), a + math.pi / 2, .12):
                    break
        if rng.random() < .6:
            s = len_ * rng.uniform(.3, .7)
            if self.put("stop_post", *at(s, .42), a, .1):
                self.inst.add("parking_sign", (*at(s, .39), Z0 + 2.15), a + rng.choice((0, 1)) * math.pi / 2)

    def crossings(self, p, q, lab, ends):
        """Passages piétons aux deux bouts d'un tronçon."""
        st, len_ = self.city["streets"][lab], math.dist(p, q)
        u = ((q[0] - p[0]) / len_, (q[1] - p[1]) / len_)
        if u[0] + u[1] < 0:                                  # une seule des deux rives trace la bande
            return
        F = Frame((*p, 0.), u)
        road = st["width"] - 2 * st["sidewalk"]
        busy = st["class"] == "main" or BUSY.get(lab, 0) > .6
        for s0, w in ((.15, ends[0]), (len_ - ends[1] - .0, ends[1])):
            c = F.p(s0 + w / 2, -road / 2, 0)
            if any(max(abs(c[0] - x), abs(c[1] - y)) <= h for x, y, h in self.calm):
                continue
            if busy:
                n = max(2, int(road / .98))
                for k in range(n):
                    self.inst.add("zebra", F.p(s0, -road * (k + .5) / n, 0), F.angle, (w, 1, 1))
            else:
                for s in (s0, s0 + w):
                    self.inst.add("zebra", F.p(s, -road, 0), F.angle + math.pi / 2, (road, .45, 1))

    def manhole_ring(self, x, y):
        """Plaque d'égout un peu enfoncée : liseré de bitume tout autour, et la rustine d'enrobé du service des eaux."""
        r, n = self.rw, 24
        k = r.uniform(.96, 1.06)
        patch = r.uniform(.05, .09)
        for r0, r1, z, mat, col in ((.345 * k, .4 * k, .0029, "w_crack", (1, 1, 1)), (.4 * k, .78 * k, .0026, "w_patch", (patch * r.uniform(.95, 1.05), patch, patch * 1.04)), (.76 * k, .8 * k, .0032, "w_crack", (1, 1, 1))):
            jit = [r.uniform(-.018, .018) for _ in range(n)]
            for i in range(n):
                a, e = 6.2832 * i / n, 6.2832 * (i + 1) / n
                A, E = jit[i], jit[(i + 1) % n]
                q = [(x + (r1 + A) * math.cos(a), y + (r1 + A) * math.sin(a), z), (x + (r1 + E) * math.cos(e), y + (r1 + E) * math.sin(e), z),
                     (x + (r0 + E * .3) * math.cos(e), y + (r0 + E * .3) * math.sin(e), z), (x + (r0 + A * .3) * math.cos(a), y + (r0 + A * .3) * math.sin(a), z)]
                self.b.face(q, mat, col, [(p[0], p[1]) for p in q])

    # ------------------------------------------------------------ Jackson Square
    def square(self, l):
        rng, inst = self.rng, self.inst
        S = Frame((*l["origin"], 0.), (math.cos(l["angle"]), math.sin(l["angle"])))
        D, q = l["depth"], l["width"] / 2 - 4.5
        G = S.at(0, D / 2, 0)
        z = Z0 + .01
        for k in (0, 1, 2, 3):
            H = G.at(0, 0, 0, math.pi / 2 * k).at(-q, -q)
            put = lambda n, s, d, t, r, **kw: self.put(n, *H.p(s, d, 0)[:2], H.angle + t, r, anywhere=True, z=z, **kw)
            if k == 2:                                       # bancs dos à dos et corbeilles devant la cathédrale
                for e in (-1, 1):
                    for j in range(3):
                        s = q + e * (14 + 8.5 * j)
                        for dd, t in ((-8.0, 0), (-7.75, math.pi)):
                            x, y, _ = H.p(s, dd, 0)
                            if any(math.dist((x, y), c) < 7 for c in self.clear):
                                continue
                            self.occ.add(x, y, 1.)
                            inst.add("bench", (x, y, z), H.angle + t)
                            if self.sitters and rng.random() < (.12 if self.night else .4):
                                r, sh = H.angle + t, rng.choice((-.4, .4))
                                self.seated(x + sh * math.cos(r) + .22 * math.sin(r), y + sh * math.sin(r) - .22 * math.cos(r), r, z=z)
                        put("corbeille", s + 1.6, -7.9, 0, .4)
            s = rng.uniform(2.5, 4)
            while s < 2 * q - 2.5 and k and not self.night:                     # artistes le long de la grille
                if abs(s - q) > 6.5:
                    kind = rng.random()
                    if kind < .62:
                        inst.add(f"toiles{rng.randrange(4) + 4 * (int(s * 10) % 2)}", H.p(s, -.09, z), H.angle)
                        if rng.random() < .75:
                            put("parasol", s + rng.uniform(-.6, .6), -1.75, rng.uniform(0, 1), .3, tint=rng.choice(SHADE))
                        if put("chaise", s + rng.uniform(.5, 1.1), -1.45, .4, .35, tint="#20242a"):
                            self.seated(*self.last(), z=z)
                        if rng.random() < .45:
                            put(f"chevalet{rng.randrange(3)}", s - 1.1, -1.5, rng.uniform(-.4, .4), .4)
                    elif kind < .85:
                        if put("bench", s, -.75, 0, 1.) and self.sitters and rng.random() < .6:
                            x, y, r = self.last()
                            self.seated(x + .35 * math.cos(r) + .22 * math.sin(r), y + .35 * math.sin(r) - .22 * math.cos(r), r, z=z)
                s += rng.uniform(3.4, 5.2)
            s = rng.uniform(5, 9)
            while s < 2 * q - 4 and k and not self.night:                       # voyantes et conteurs, au milieu de la place
                if abs(s - q) > 7.5:
                    d = -rng.uniform(4.6, 6.2)
                    if put("table_nappe", s, d, 0, .9, tint=rng.choice(CLOTH)):
                        inst.add("parasol", H.p(s + .55, d + .42, z), H.angle, 1., rng.choice(SHADE))
                        for sg in (1, -1):
                            C = H.p(s, d + sg * .72, z)
                            t = H.angle + (0 if sg > 0 else math.pi)
                            inst.add("chaise", C, t, 1., "#20242a")
                            if sg > 0 or rng.random() < .6:
                                self.seated(C[0], C[1], t, z=z)
                s += rng.uniform(7.5, 13)
            at = lambda s, d: H.p(s, d, 0)[:2]
            s = 2.
            while s < 2 * q and self.crowd:                  # promeneurs
                if abs(s - q) > 3.2 or k != 2:
                    self.group(at, H.angle, s, -rng.uniform(2.6, 10 if k else 3.4), True, z)
                s += rng.uniform(1.6, 5) / self.crowd * (4 if self.night else 1)
        for _ in range(int(30 * self.crowd)):                # dans le jardin, hors de l'axe des vues
            t = math.pi / 4 * rng.randrange(8) + rng.gauss(0, .05)
            r = rng.choice((rng.uniform(10, 13), rng.uniform(27.5, 30), rng.uniform(14, 34)))
            x, y = r * math.cos(t), r * math.sin(t)
            if abs(x) > 3.4:
                self.group(lambda s, d: G.p(s, d, 0)[:2], G.angle + rng.choice((0, math.pi / 2)), x, y, True, z + .02)
        for x, y, n in ((-11.5, -3.6, 13), (7.5, -9.5, 9), (4.2, 17.5, 12), (-5., 24, 8), (11.6, 4.4, 7), (-28, -3, 9), (3.9, -29, 9)):      # pigeons
            self.flock(*G.p(x, y, 0)[:2], n, .95, z + .035)
        for _ in range(70):                                  # papiers gras et gobelets près des bancs et des étals
            k = rng.randrange(1, 4)
            H = G.at(0, 0, 0, math.pi / 2 * k).at(-q, -q)
            self.inst.add(rng.choice(LITTER), H.p(rng.uniform(2, 2 * q - 2), -abs(rng.gauss(.4, 1.6)) - .1, z + .002), rng.uniform(0, 6))
        for k in range(1, 4):
            H = G.at(0, 0, 0, math.pi / 2 * k).at(-q, -q)
            for j in range(26):
                s = rng.uniform(1, 2 * q - 1)
                self.inst.add(rng.choice(("feuilles0", "feuilles1", "feuilles2")), H.p(s, -.22, z), H.angle)
                self.inst.add(rng.choice(("gommes", "gommes", "megots")), H.p(rng.uniform(1, 2 * q), -rng.uniform(1, 8), z + .001), rng.uniform(0, 6))
            for j in range(5):
                self.flock(*H.p(rng.uniform(4, 2 * q - 4), -rng.uniform(2, 8), 0)[:2], rng.randint(3, 9), .7, z)
        for k, s in enumerate((-33, -21.5, 18.5, 30)):       # calèches en attente sur Decatur
            x, y, _ = S.p(s, -2.8 - 1.5, 0)
            self.carriage(x, y, S.angle - math.pi / 2, .5 if k % 2 else 0, True)

    def last(self):
        """Position et rotation du dernier objet posé."""
        return self._last

    # ------------------------------------------------------------ toute la ville
    def run(self):
        city, rng = self.city, self.rng
        raw = self.put

        def put(name, x, y, rot, *k, **kw):
            ok = raw(name, x, y, rot, *k, **kw)
            if ok:
                self._last = (x, y, rot)
            return ok
        self.put = put
        for l in city["landmarks"]:
            if l["type"] == "jackson_square":
                self.square(l)
        self.storefronts()
        self.sky()
        bikes = False
        for B in city["blocks"]:
            S = B["slab"]
            n = len(S["pts"])
            for i, (p, lab) in enumerate(zip(S["pts"], S["edges"])):
                q, nxt, prv = S["pts"][(i + 1) % n], S["edges"][(i + 1) % n], S["edges"][i - 1]
                if lab not in city["streets"] or math.dist(p, q) < 20:
                    continue
                if lab == "St. Philip St" and not bikes:     # station de vélos en libre-service
                    F = Frame((*p, 0.), ((q[0] - p[0]) / math.dist(p, q), (q[1] - p[1]) / math.dist(p, q)))
                    for k in range(9):
                        x, y, _ = F.p(14 + .8 * k, -1.1, 0)
                        self.put("bike", x, y, F.angle + math.pi + .25, .3, z=0., tint="#1c86c4")
                        self.inst.add("bike_rack", (*F.p(14.3 + .8 * k, -.6, 0)[:2], 0.), F.angle)
                    bikes = True
                self.street(p, q, lab, nxt)
                if self.us:
                    side = lambda x: city["streets"][x]["sidewalk"] if x in city["streets"] else 2.5
                    self.crossings(p, q, lab, (side(prv), side(nxt)))
        for c in city["centerlines"]:
            for (x0, y0), (x1, y1) in zip(c["pts"], c["pts"][1:]):
                n = math.dist((x0, y0), (x1, y1))
                for k in range(int(n // 28)):
                    t = (k + rng.uniform(.2, .8)) / (n // 28)
                    o = rng.uniform(-1.2, 1.2)
                    if "manhole" in self.have:
                        px, py = x0 + (x1 - x0) * t - (y1 - y0) / n * o, y0 + (y1 - y0) * t + (x1 - x0) / n * o
                        self.inst.add("manhole", (px, py, -.026), rng.uniform(0, 6), 1.1)
                        self.manhole_ring(px, py)
        habiter.rue(self)                                    # traces de la vie quotidienne : en dernier, tirages à part
        habiter.place(self)


# modèles photographiés : absents si assets/ n'a pas été téléchargé
NEED = {"hydrant", "utility_box", "trash_can", "trash_bag", "pot_a", "pot_b", "chalkboard", "terrace", "car", "manhole", "planter_box", "clay_pot", "tonneau", "diable"}


def street_details(city, inst, have, folk=(), clear=(), shops=(), night=False):
    """have : modèles photographiés disponibles ; folk : poses de passants ; clear : positions des caméras à dégager."""
    life = Life(city, inst, have, folk, clear, shops, night)
    life.run()
    return life.wires()
