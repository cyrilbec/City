"""Réglages des vues de la carte du monde : cadrage, lumière, ciel, voile. Partagé par carte_rendu.py et carte_image.py.

az : direction du regard (degrés, 0 = nord, 90 = est). soleil : (azimut d'où il vient, hauteur). Couleurs en sRGB 0..255.
ciel : (horizon, bas, milieu, zénith). voile : (distance de départ, portée, couleur, hauteur d'atténuation, force).
nuages : (couverture 0..1, couleur éclairée, couleur à l'ombre).
"""

JOUR = ((206, 220, 236), (168, 198, 232), (112, 156, 218), (74, 116, 194))
AUBE = ((255, 196, 164), (232, 176, 190), (150, 150, 206), (74, 96, 160))
SOIR = ((255, 178, 108), (240, 148, 120), (146, 118, 168), (62, 76, 140))
NUIT = ((28, 62, 88), (16, 38, 68), (8, 20, 46), (4, 8, 26))

VUES = {
    "relief": dict(ratio=1.5, az=0, plongee=40, focale=80, soleil=(262, 17), lumiere=((255, 196, 146), 5.2), ciel=JOUR,
                   force_ciel=0.8, arbre=1.85, vz=1.12, expo=1.04, voile=(None, None, (176, 190, 214), 2600, 1.0)),
    "carte": dict(ratio=None, az=0, soleil=(300, 40), lumiere=((255, 232, 208), 4.0), ciel=((214, 206, 196), (206, 204, 204),
                  (162, 176, 204), (150, 166, 200)), force_ciel=0.95, arbre=1.9, vz=1.0, expo=1.2, voile=None),

    # une vue par zone : le haut lieu, à son plus beau moment
    "z01": dict(zone=1, lieu="grotte_glace", degage=110, az=318, dist=230, haut=42, vise=(0, 0, 34), focale=26, soleil=(105, 7),
                lumiere=((255, 160, 136), 5.0), ciel=AUBE, force_ciel=0.9, nuages=(0.42, (255, 190, 176), (146, 134, 182)),
                voile=(900, 5200, (206, 176, 204), 1600, 0.85), expo=1.05),
    "z02": dict(zone=2, lieu="cascade_fjord", az=4, degage=190, dist=700, haut=30, vise=(0, 0, 230), focale=21, soleil=(160, 34),
                lumiere=((150, 190, 255), 1.15), ciel=NUIT, force_ciel=0.9, etoiles=1.0, aurore=True,
                voile=(700, 4500, (36, 74, 100), 700, 0.8), expo=1.75),
    "z03": dict(zone=3, lieu="arbre_creux", degage=95, az=8, dist=235, haut=100, vise=(0, 0, 52), focale=24, soleil=(128, 24),
                lumiere=((255, 214, 150), 6.0), ciel=((255, 232, 190), (214, 228, 214), (150, 192, 214), (104, 156, 204)),
                force_ciel=0.85, nuages=(0.25, (255, 240, 214), (188, 200, 206)), voile=(230, 1500, (196, 214, 186), 500, 0.9),
                rayons=1.0, expo=1.35),
    "z04": dict(zone=4, lieu="chute_voile", az=330, dist=1150, haut=60, vise=(0, 0, -30), focale=36, soleil=(236, 19),
                lumiere=((255, 190, 120), 6.0), ciel=((250, 214, 176), (196, 206, 226), (126, 164, 214), (84, 122, 192)),
                force_ciel=0.8, nuages=(0.45, (255, 222, 188), (160, 158, 178)), voile=(1100, 6000, (206, 184, 190), 900, 0.85),
                expo=1.05),
    "z05": dict(zone=5, lieu="sources", degage=130, az="riviere", dist=420, haut=135, vise=(0, 0, -5), focale=34, soleil=(172, 58),
                lumiere=((255, 244, 224), 5.0), ciel=JOUR, force_ciel=0.95, nuages=(0.35, (255, 252, 246), (168, 184, 214)),
                voile=(900, 6000, (186, 200, 226), 800, 0.7), expo=1.02),
    "z06": dict(zone=6, lieu="arche", az=18, dist=380, haut=22, vise=(0, 0, 58), focale=30, soleil=(247, 19),
                lumiere=((255, 140, 74), 6.5), ciel=((255, 160, 88), (226, 112, 104), (128, 92, 148), (56, 56, 118)),
                force_ciel=0.8, nuages=(0.45, (255, 154, 96), (120, 78, 126)), voile=(1000, 7000, (222, 146, 140), 700, 0.85),
                expo=1.02),
    "z07": dict(zone=7, lieu="ile_ruines", az=350, dist=430, haut=20, vise=(0, 0, 26), focale=36, soleil=(84, 8),
                lumiere=((255, 184, 148), 5.0), ciel=AUBE, force_ciel=1.0, nuages=(0.36, (255, 206, 190), (170, 156, 190)),
                voile=(600, 4200, (214, 196, 214), 400, 0.9), brume_eau=1.0, houle=0.04, expo=1.08),
    "z08": dict(zone=8, lieu="carnivores", az=352, dist=26, haut=4.6, vise=(0, 4, 2), focale=28, soleil=(112, 14),
                lumiere=((255, 224, 190), 3.6), ciel=((230, 228, 222), (206, 214, 218), (170, 190, 208), (140, 166, 196)),
                force_ciel=1.15, voile=(40, 420, (208, 214, 210), 200, 0.92), rayons=0.5, expo=1.08),
    "z09": dict(zone=9, lieu="monarques", az=350, dist=250, haut=18, vise=(0, 0, 32), focale=30, soleil=(226, 34),
                lumiere=((255, 236, 204), 5.6), ciel=((216, 230, 246), (158, 198, 240), (92, 148, 224), (58, 108, 200)),
                force_ciel=0.95, nuages=(0.56, (255, 252, 244), (164, 178, 214)), voile=(700, 5000, (176, 200, 234), 700, 0.7),
                expo=1.02),
    "z10": dict(zone=10, lieu="cypres", az="chenal", dist=200, haut=7, vise=(0, 0, 9), focale=26, soleil=(272, 4),
                lumiere=((255, 140, 84), 3.6), ciel=((255, 156, 92), (210, 112, 128), (92, 82, 140), (30, 40, 92)),
                force_ciel=1.05, nuages=(0.3, (255, 148, 110), (96, 72, 122)), voile=(60, 700, (104, 116, 140), 120, 0.75),
                lucioles=520, houle=0.03, brume_eau=0.7, expo=1.35),
    "z11": dict(zone=11, lieu="oiseaux", az=318, dist=240, haut=38, vise=(0, 0, 14), focale=30, soleil=(262, 10),
                lumiere=((255, 172, 98), 5.6), ciel=SOIR, force_ciel=0.9, nuages=(0.46, (255, 184, 120), (138, 110, 156)),
                voile=(500, 4500, (236, 168, 140), 300, 0.85), expo=1.05),
    "z12": dict(zone=12, lieu="allee", az="allee", dist=410, haut=13, vise=(0, 0, 10), focale=34, soleil=(252, 10),
                lumiere=((255, 176, 100), 6.0), ciel=SOIR, force_ciel=0.9, nuages=(0.4, (255, 196, 134), (146, 118, 158)),
                voile=(400, 3500, (232, 176, 140), 250, 0.8), expo=1.1),
    "z13": dict(zone=13, lieu="voute", az="rue", dist=95, haut=5.5, vise=(0, 0, 4.5), focale=30, soleil=(150, 30),
                lumiere=((255, 232, 196), 5.0), ciel=JOUR, force_ciel=1.3, nuages=(0.45, (255, 250, 240), (166, 180, 208)),
                voile=(150, 1400, (190, 208, 204), 200, 0.6), rayons=0.45, expo=1.3),
    "z14": dict(zone=14, lieu="cathedrale", az="ville", dist=360, haut=78, vise=(0, 0, 14), focale=38, soleil=(285, 5),
                lumiere=((255, 160, 130), 1.3), ciel=((246, 156, 112), (150, 108, 150), (50, 66, 126), (18, 30, 78)),
                force_ciel=1.0, etoiles=0.5, nuit=5.0, nuages=(0.3, (236, 134, 120), (60, 56, 104)),
                voile=(600, 4200, (92, 90, 140), 300, 0.7), expo=1.45),
    "z15": dict(zone=15, lieu="phare", az=74, dist=330, haut=22, vise=(0, 0, 30), focale=30, soleil=(82, 4.5),
                lumiere=((255, 176, 112), 5.0), ciel=AUBE, force_ciel=1.0, nuages=(0.4, (255, 190, 140), (150, 126, 170)),
                voile=(900, 7000, (244, 190, 160), 400, 0.8), expo=1.08, soleil_visible=True),
    "z16": dict(zone=16, lieu="gare_triage", az=258, dist=380, haut=62, vise=(0, 0, 12), focale=30, soleil=(264, 8),
                lumiere=((255, 166, 92), 4.6), ciel=SOIR, force_ciel=0.9, nuages=(0.4, (255, 184, 120), (130, 104, 150)),
                voile=(300, 3000, (214, 164, 140), 220, 0.8), expo=1.1),
    "z17": dict(zone=17, lieu="faubourg", az=292, dist=170, haut=34, vise=(0, 0, 4), focale=30, soleil=(258, 18),
                lumiere=((255, 204, 140), 5.2), ciel=JOUR, force_ciel=1.0, nuages=(0.35, (255, 236, 210), (160, 170, 204)),
                voile=(250, 2200, (214, 196, 176), 220, 0.6), expo=1.15),
}
