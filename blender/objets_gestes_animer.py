"""Anime le personnage avec les objets du secteur d'essai : le moteur est `gestes_animer.py --catalogue objets`
(`data/modeles/secteur_bayou.json`, `gestes_secteur.json`) ; ce script y ajoute les mesures et le décor propres aux objets.

    blender -b --factory-startup --python-exit-code 1 -P blender/objets_gestes_animer.py -- [--armes secteur_porte] [--film 8]
        [--controle defauts.json] [--planche] [--sans-glb]           # mêmes options que gestes_animer.py (--armes = objets)
    python blender/objets_gestes_animer.py planches <dossier de sortie> <dossier des planches>     # assemble les films

Animations : out/modeles/gestes/A_secteur_<objet>.glb, et avec --fbx --avec-maillage un FBX par geste pour Unreal
(out/modeles/gestes/unreal/, personnage SK_<nom>.fbx à l'os « objet »). Ajouts pour les objets : pénétration mesurée sur des points du maillage
(parties mobiles comprises) et décor dans les images (chaise à table, pirogue sous la pagaie)."""
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
sys.path.insert(0, ICI)


def planches(source, sortie):
    from PIL import Image, ImageDraw
    os.makedirs(sortie, exist_ok=True)
    film = os.path.join(source, "film")
    for objet in sorted(os.listdir(film)):
        lignes = {}
        for f in sorted(os.listdir(os.path.join(film, objet))):
            g, vue, k = f[:-4].split("__")
            lignes.setdefault((g, vue), []).append(os.path.join(film, objet, f))
        n = max(len(v) for v in lignes.values())
        w, h = Image.open(next(iter(lignes.values()))[0]).size
        grand = Image.new("RGB", (w * n, h * len(lignes)), "black")
        d = ImageDraw.Draw(grand)
        for i, ((g, vue), fichiers) in enumerate(sorted(lignes.items())):
            for j, f in enumerate(fichiers):
                grand.paste(Image.open(f).convert("RGB"), (j * w, i * h))
            d.rectangle([0, i * h, 8 + 7 * len(g + vue) + 8, i * h + 14], fill="black")
            d.text((4, i * h + 2), f"{g} ({vue})", fill="white")
        grand.save(os.path.join(sortie, f"{objet}.png"))
        print(os.path.join(sortie, f"{objet}.png"), len(lignes), "lignes")


def anime():
    import bpy
    from mathutils import Matrix, Vector

    import objets_gestes as OG                 # ajoute les postures et les prises des objets au vocabulaire
    import gestes_animer as A

    secteur = OG.lit()
    etat = dict(rig=None, decors={})

    class Rig(A.Rig):
        def __init__(self, *a):
            super().__init__(*a)
            etat["rig"] = self

    class Mesures(A.Mesures):
        """Pénétration de l'objet dans le corps, sur des points de son maillage."""

        def __init__(self, sc):
            super().__init__(sc)
            self.axe = []
            with open(os.path.join(RACINE, sc.fiche["dossier"], "points.json"), encoding="utf-8") as f:
                self.points = [(p, Vector(v)) for p, v in json.load(f)]
            self.ou = ""
            self.pose = {}

        def bras(self, t):
            """Posture des bras à cette image : angles du coude et du poignet, bras tiré derrière le dos, bras ou main dans le buste,
            main dans la cuisse (donc dans la jupe). Garde le pire de chaque sur tout le geste."""
            sc, R = self.sc, self.sc.rig.r
            P = sc.dernier[0]
            bas, haut = P[R["colonne"][0]], P[R["colonne"][-1]]
            up = (haut - P[R["bassin"]]).normalized()
            lat = P[R["bras_g"]] - P[R["bras_d"]]
            lat = (lat - up * lat.dot(up)).normalized()
            avant_t = lat.cross(up).normalized()
            angle = lambda a, b: math.degrees(a.angle(b, 0.0))
            for c, dehors in (("d", -lat), ("g", lat)):
                S, E, W = P[R[f"bras_{c}"]], P[R[f"avant_{c}"]], P[R[f"main_{c}"]]
                F = P[R[f"doigts_{c}"][2][0]]
                u = (E - S).normalized()
                valeurs = dict(
                    coude=angle(E - S, W - E),                                             # 0 : bras tendu
                    poignet=angle(W - E, F - W),                                           # cassure du poignet
                    arriere=math.degrees(math.asin(max(-1, min(1, -u.dot(avant_t))))),     # bras derrière le plan du buste
                    ecarte=math.degrees(math.asin(max(-1, min(1, u.dot(dehors))))),        # bras écarté sur le côté
                    buste=100 * max(A.dans_capsule(x, bas, haut, .105) for x in (W, F, (E + W) / 2)),
                    cuisse=100 * max(A.dans_capsule(x, P[R[f"cuisse_{k}"]], P[R[f"jambe_{k}"]], .068) for x in (W, F) for k in "dg"))
                for nom, v in valeurs.items():
                    cle = f"{nom}_{c}"
                    if v > self.pose.get(cle, (-999, 0))[0]:
                        self.pose[cle] = (v, round(t, 2))

        def image(self, t):
            super().image(t)
            self.bras(t)
            sc, R = self.sc, self.sc.rig.r
            P, op, oq = sc.dernier
            assis = sc.g["famille"] in ("assise", "bateau")
            bas = P[R["colonne"][0]] if assis else P[R["bassin"]]        # assis : le bassin repose sur le siège
            capsules = [("tronc", bas, P[R["colonne"][-1]] + Vector((0, 0, .12)), .10),
                        ("tete", P[R["tete"]] + Vector((.01, 0, .05)), P[R["tete"]] + Vector((.01, 0, .09)), .082)]
            for c in "dg":
                capsules.append(("jambe", P[R[f"jambe_{c}"]], P[R[f"pied_{c}"]], .045))
                if not assis:
                    capsules.append(("cuisse", P[R[f"cuisse_{c}"]], P[R[f"jambe_{c}"]], .06))
            anim = sc.g.get("animation_objet")
            for partie, p in self.points:
                if anim and partie in sc.os:
                    p = sc.deplace(p, partie, anim["nom"], t)
                m = op + oq @ p
                for nom, a, b, rayon in capsules:
                    d = A.dans_capsule(m, a, b, rayon)
                    if d > self.dedans:
                        self.dedans, self.ou = d, nom

        def bilan(self):
            return dict(super().bilan(), traverse_ou=self.ou, portee_main=self.sc.pire[1], portee_t=self.sc.pire[2],
                        bras={k: (round(v), t) for k, (v, t) in self.pose.items()})

    class Scene(A.Scene):
        """Un objet posé ne bouge pas : sans l'aide du moteur qui rapproche une arme de l'épaule quand le bras est court
        (réservée aux armes tenues), la main doit atteindre l'objet par la posture ; sinon le défaut de portée le signale."""

        def __init__(self, rig, fiche, g):
            super().__init__(rig, dict(fiche, categorie="arme_de_position"), g)
            self.pire = (0.0, "", 0.0)                    # plus gros défaut de portée : (m, main, instant)

        def a_l_instant(self, t):
            r = super().a_l_instant(t)
            for main, e in r[3].items():
                if e > self.pire[0]:
                    self.pire = (e, main, round(t, 2))
            return r

    anime_arme, cadre, studio = A.anime_arme, A.cadre, A.studio

    def decor(cle, ident):
        rig = etat["rig"]
        for objets in etat["decors"].values():
            for x in objets:
                x.hide_render = True
        for objet, point, pos in OG.DECORS.get((ident, cle), []):
            if (ident, objet) not in etat["decors"]:
                avant = set(bpy.data.objects)
                bpy.ops.import_scene.gltf(filepath=os.path.join(RACINE, secteur[objet]["fichiers"]["glb"]))
                nouveaux = [x for x in bpy.data.objects if x not in avant]
                racine = next((x for x in nouveaux if x.type == "ARMATURE" and x.parent is None), nouveaux[0])
                p = Vector(secteur[objet]["tenue"]["prises"][point]["m"])
                racine.matrix_world = rig.c2m @ Matrix.Translation(Vector(pos) - p)
                for x in nouveaux:
                    x.color = (.22, .16, .10, 1)
                    if x.type == "MESH" and not x.data.materials:
                        x.scale = (0, 0, 0)
                etat["decors"][ident, objet] = nouveaux
            for x in etat["decors"][ident, objet]:
                x.hide_render = False

    def anime_objet(arme, fiche, g, t):
        anime_arme(arme, fiche, g, t)
        for x in arme:
            if x.type == "MESH" and not x.data.materials:            # formes d'affichage des os ajoutées à l'import
                x.scale = (0, 0, 0)
            else:
                x.color = (.36, .23, .11, 1)
        decor(g["id"], fiche["id"])

    def cadre_objet(cam, rig, vue, g):
        cadre(cam, rig, vue, g)
        if os.environ.get("GROS_PLAN"):                                  # contrôle des prises : cadre serré sur les mains
            bpy.context.view_layer.update()
            d, gch = (rig.arm.matrix_world @ rig.arm.pose.bones[rig.r[f"main_{c}"]].head for c in "dg")
            milieu = (d + gch) / 2 if (d - gch).length < .7 else d
            recul = rig.c2m.to_3x3() @ Vector({"droite": (2.4, -2.4, .9), "profil": (0, -3, .3)}[vue])
            cam.data.ortho_scale = max(.62, min(1.0, 1.35 * (d - gch).length))
            cam.location = milieu + recul
            cam.rotation_euler = (-recul).to_track_quat("-Z", "Y").to_euler()
            return
        if g["famille"] == "bateau":
            cam.data.ortho_scale = 2.5
            cam.location -= rig.c2m.to_3x3() @ Vector((0, 0, .2))

    def studio_objets():
        cam = studio()
        bpy.context.scene.render.resolution_x = bpy.context.scene.render.resolution_y = 340
        return cam

    A.Rig, A.Scene, A.Mesures, A.anime_arme, A.cadre, A.studio = Rig, Scene, Mesures, anime_objet, cadre_objet, studio_objets
    sys.argv += (["--"] if "--" not in sys.argv else []) + ["--catalogue", "objets"]
    if "--personnage" not in sys.argv:
        sys.argv += ["--personnage", OG.PERSONNAGE]
    A.main()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "planches":
        planches(sys.argv[2], sys.argv[3])
    else:
        anime()
