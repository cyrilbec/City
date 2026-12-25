# « Les bêtes de Monsieur Arceneaux » : bayou, barque et dilemme. Le personnage meurt à la fin (demandé par l'utilisateur).
import sys, collections
sys.path.insert(0, r"C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/h")
from commun import *
H = Histoire()
ALC = ("A sixty-five year old Cajun fisherman from the Louisiana bayou, speaking French with a thick Cajun accent. Very deep, gravelly, weathered male voice, "
       "low pitched chest register, slow drawl, long pauses.", 61)
ARC = ("A sixty year old Louisiana money lender speaking French with a refined, old-fashioned Creole accent. Low, soft, velvety male voice, low pitched, "
       "very polite and unhurried, smiling while he threatens, never raising his voice.", 405)
NAQ = ("A forty year old Louisiana shrimp fisherman speaking French with a Cajun accent. Male voice, medium-low pitch, nervous, talks fast, tries to sound cheerful.", 408)
CEL = ("A forty-five year old woman from the Louisiana bayou speaking French with a Cajun accent. Tired, dignified, medium female voice, quiet and steady.", 409)
OFF = ("A fifty year old storyteller, speaking French with a soft New Orleans accent. Low, calm, intimate male voice, close to the microphone, unhurried.", 7)

acteurs = {
 "arceneaux": personne("Male_Adult_05", "M", "Monsieur Arceneaux", "Prêteur : voix basse, veloutée, d'une politesse ancienne ; sourit en menaçant.", *ARC),
 "alcide": personne("Gardener_Male_01", "M", "Alcide Broussard", "Vieux pêcheur cadien : très grave, râpeuse, lente ; dit « mo cher ».", *ALC),
 "naquin": personne("Male_Adult_07", "M", "Rosaire Naquin", "Crevettier endetté : débit rapide, bonne humeur forcée.", *NAQ),
 "celestine": personne("Female_Adult_09", "F", "Célestine Hébert", "Femme lasse et digne : voix calme, posée.", *CEL),
 "gator1": {"genre": "decor", "balance": 3, "pieces": [{"mesh": "/Game/Bayou/Maillages/SM_alligator"}]},
 "gator2": {"genre": "decor", "balance": 3, "pieces": [{"mesh": "/Game/Bayou/Maillages/SM_alligator", "echelle": 0.8}]},
 "gator3": {"genre": "decor", "balance": 3, "pieces": [{"mesh": "/Game/Bayou/Maillages/SM_alligator", "echelle": 1.15}]},
 "gueule": {"genre": "decor", "balance": 3, "pieces": [{"mesh": "/Game/Histoires/SM_alligator_gueule", "echelle": 1.15}]},
 "yeux": {"genre": "decor", "balance": 1, "pieces": [
    {"mesh": "/Game/Magie/SM_ampoule", "p": [0, -9, 0], "echelle": 0.4}, {"mesh": "/Game/Magie/SM_ampoule", "p": [0, 9, 0], "echelle": 0.4},
    {"genre_piece": "lampe", "p": [8, 0, 4], "candelas": 0.5, "rayon": 90, "couleur": [1.0, 0.35, 0.05]}]},
 "yeux2": {"genre": "decor", "balance": 1, "pieces": [
    {"mesh": "/Game/Magie/SM_ampoule", "p": [0, -8, 0], "echelle": 0.35}, {"mesh": "/Game/Magie/SM_ampoule", "p": [0, 8, 0], "echelle": 0.35}]},
 "ponton": {"genre": "decor", "pieces": [
    {"forme": "Cube", "taille": [520, 240, 10], "p": [0, 0, 0], "couleur": [0.055, 0.032, 0.018]},
    {"forme": "Cube", "taille": [516, 4, 2], "p": [0, -60, 6], "couleur": [0.02, 0.012, 0.007]},
    {"forme": "Cube", "taille": [516, 4, 2], "p": [0, 60, 6], "couleur": [0.02, 0.012, 0.007]},
    {"forme": "Cylinder", "taille": [24, 24, 200], "p": [-250, -110, -60], "couleur": [0.04, 0.025, 0.015]},
    {"forme": "Cylinder", "taille": [24, 24, 200], "p": [250, -110, -60], "couleur": [0.04, 0.025, 0.015]},
    {"forme": "Cylinder", "taille": [24, 24, 200], "p": [-250, 110, -60], "couleur": [0.04, 0.025, 0.015]},
    {"forme": "Cylinder", "taille": [24, 24, 200], "p": [250, 110, -60], "couleur": [0.04, 0.025, 0.015]},
    {"mesh": "/Game/Bayou/Maillages/SM_lampe_tempete", "p": [-230, 90, 8]},
    {"genre_piece": "lampe", "p": [-230, 90, 60], "candelas": 16, "rayon": 900, "couleur": [1.0, 0.55, 0.22]}]},
 "barque2": {"genre": "decor", "balance": 1.5, "pieces": [{"mesh": "/Game/Bayou/Maillages/SM_barque"},
    {"mesh": "/Game/Bayou/Maillages/SM_lampe_tempete", "p": [150, 0, 38]},
    {"genre_piece": "lampe", "p": [150, 0, 75], "candelas": 14, "rayon": 800, "couleur": [1.0, 0.6, 0.26]}]},
 "chapeau": {"genre": "decor", "balance": 2.5, "pieces": [
    {"forme": "Cylinder", "taille": [36, 36, 3], "p": [0, 0, 2], "couleur": [0.19, 0.14, 0.07]},
    {"forme": "Cylinder", "taille": [19, 19, 11], "p": [0, 0, 8], "couleur": [0.19, 0.14, 0.07]}]},
 "bouchon": {"genre": "decor", "balance": 3, "pieces": [
    {"forme": "Cylinder", "taille": [7, 7, 6], "p": [0, 0, 3], "couleur": [0.45, 0.02, 0.01]},
    {"forme": "Cylinder", "taille": [7, 7, 5], "p": [0, 0, 8], "couleur": [0.8, 0.78, 0.7]},
    {"forme": "Cylinder", "taille": [1.6, 1.6, 12], "p": [0, 0, 16], "couleur": [0.05, 0.05, 0.05]},
    {"genre_piece": "lampe", "p": [20, 15, 45], "candelas": 0.6, "rayon": 130, "couleur": [1.0, 0.65, 0.3]}]},
}

ASSIS = "sit_chair_idle_neutral_01"
QUAI = U(459.5, 145.2, 60)
BOUT = lambda x=35: {"bord": [x, 0, -24], "cap": 180, "anim": ASSIS}
# l'enclos : un ponton de planches, les bêtes autour
EP = (474.0, 348.0)
PONTON_E = {"a": U(*EP, 30), "cap": 20}
ARRIVEE = U(469.0, 340.0, 0)
def sur_ponton(dx, dy, cap=-150, anim="idle_neutral_01"):
    return {"a": U(EP[0] + dx, EP[1] + dy, 36), "cap": cap, "anim": anim, "flot": True}
ENCLOS = {"ponton": PONTON_E, "gator1": {"a": U(470.5, 345.0, -6), "cap": 30}, "gator2": {"a": U(466.5, 349.5, -8), "cap": -70},
          "gator3": {"a": U(477.5, 342.5, -10), "cap": 120}, "yeux": {"a": U(465.0, 344.0, 3), "cap": -20}, "yeux2": {"a": U(472.0, 339.5, 3), "cap": 70}}
ALLER = [U(x, y, 0) for x, y in [(456, 170), (459, 191), (456, 211), (450, 230), (446, 249), (446, 269), (449, 289), (455, 308), (466, 326)]]
PLOUF = lambda t, a, v=1.0: {"t": t, "son": "/Game/Sons/bayou_plouf_1", "a": a, "volume": v, "portee": 5000}

H.E("ouverture", type="cinema", nom="ouverture", titre="Les bêtes de Monsieur Arceneaux", sous_titre="Une histoire du bayou", duree_titre=5.5,
    moment="nuit", cacher_joueur=True, joueur=U(458.0, 143.0, 120), cap=-60,
    presents=dict(ENCLOS, arceneaux={"a": U(460.6, 145.6, 60), "cap": 150, "anim": "idle_neutral_02"}),
    plans=[
     {"duree": 9, "de": U(449, 126, 800), "vers": U(455, 138, 380), "regarde": U(462, 165, 150), "regarde_fin": U(461, 190, 40), "champ": 55, "champ_fin": 44,
      "actions": [Dit(2.0, "Au bayou, les banques ne prêtent pas aux pêcheurs. Monsieur Arceneaux, si.", 5.5, jeu="voix basse, veillée", tts="Low storyteller voice, a campfire tale with a chill in it, slow.")]},
     {"duree": 9, "de": U(459, 334, 190), "vers": U(463, 339, 90), "regarde": U(472, 347, 20), "champ": 46, "champ_fin": 36, "fondu": True,
      "actions": [A(0.5, "gator1", va=[U(468.0, 342.5, -6), U(465.5, 344.5, -6)], vitesse=40), A(0.5, "gator2", va=[U(468.0, 347.0, -8)], vitesse=25),
                  Dit(1.2, "Il ne compte pas les intérêts. Il compte les jours. Et là-haut, derrière les cyprès, il élève des alligators.", 6.5, jeu="ironie noire", tts="Dry black irony, unhurried, then lower on the last word.")]},
     {"duree": 8, "de": ["arceneaux", 210, -80, 165], "vers": ["arceneaux", 150, -50, 160], "regarde": ["arceneaux", 0, 0, 150], "champ": 30, "flou": 2.0, "lumiere": 7, "fondu": True,
      "actions": [A(0.2, "arceneaux", regarde="joueur"),
                  Dit(1.0, "Vous ramez bien, {nom}. Quarante dollars le passager. Et votre mère garde sa maison.", 6.0, qui="arceneaux", jeu="affable, glacial dessous", tts="Affable, velvety, with ice underneath.")]},
    ], suite="marche")

H.E("marche", type="parler", base="ouverture", objectif="Parlez à Monsieur Arceneaux, sur le ponton du village", qui="arceneaux", dialogue="marche", lumiere=7,
    presents={"arceneaux": {"a": U(460.6, 145.6, 60), "cap": 150, "anim": "idle_neutral_02", "regarde": "joueur"}}, suite="voyage1")

H.E("voyage1", type="barque", objectif="Conduisez M. Naquin jusqu'à l'enclos", moment="nuit", placer=U(456, 150, 0) + [-90], ou=ARRIVEE, rayon=650, chemin=ALLER,
    presents=dict(ENCLOS, naquin=BOUT(), arceneaux=sur_ponton(-1.4, 0.2)),
    entree=[
     Dit(1.0, "Il a dit qu'on allongeait la dette. Six mois de plus. Il a été correct, hein ?", 5.0, qui="naquin", jeu="bonne humeur forcée", tts="Forced cheerfulness, a little too fast."),
     Dit(14.0, "Ma femme me croit à Lafayette. Si elle demande, tu m'as pas vu.", 4.5, qui="naquin", jeu="complice, gêné", tts="Lowered confiding voice, embarrassed."),
     Dit(28.0, "Tu parles pas beaucoup, toi. T'es nouv{elle|eau} ?", 3.5, qui="naquin", jeu="essaie de plaisanter", tts="Trying to joke, nervous."),
     Dit(44.0, "C'est quoi, là, dans l'eau ? ... Des souches. C'est des souches.", 4.5, qui="naquin", jeu="la voix se serre", tts="His voice tightens, he reassures himself.")],
    suite="depot1")

H.E("depot1", type="cinema", nom="depot1", cacher_joueur=True,
    presents=dict(ENCLOS, naquin={"a": U(EP[0] - 2.2, EP[1] - 0.6, 36), "cap": 0, "anim": "idle_neutral_02", "flot": True}, arceneaux=sur_ponton(-0.2, 0.2, 180),
                  barque2={"a": U(467.0, 345.0, 0), "cap": -20}),
    plans=[
     {"duree": 8, "de": U(466.5, 341.5, 150), "vers": U(467.5, 342.3, 140), "regarde": U(473, 348, 130), "champ": 44, "lumiere": 3,
      "actions": [A(0.3, "naquin", va=[U(EP[0] - 1.0, EP[1] - 0.1, 36)], vitesse=55),
                  Dit(1.5, "Rosaire ! Venez, venez. Attention à la troisième planche.", 4.5, qui="arceneaux", jeu="hôte attentionné", tts="Warm attentive host, gentle.")]},
     {"duree": 9, "de": U(464.5, 339.5, 220), "vers": U(459.0, 332.0, 330), "regarde": U(473, 348, 80), "champ": 40, "fondu": True,
      "actions": [Dit(0.8, "Vous le regardez monter sur les planches. Vous ne regardez pas après.", 4.5, jeu="posé, sans pitié", tts="Calm, merciless, slow."),
                  PLOUF(5.8, "gator1", 1.4), A(5.8, "gator1", va=[U(473.0, 347.0, -20)], vitesse=500), A(6.0, "gator3", va=[U(474.0, 346.0, -20)], vitesse=450),
                  A(5.6, "naquin", montre=False)]},
    ], suite="paye1")

H.E("paye1", type="parler", objectif="Prenez votre argent", qui="arceneaux", dialogue="paye1", auto=True, distance=2600, lumiere=7,
    presents=dict(ENCLOS, naquin={"a": U(EP[0], EP[1], -400), "cache": True, "flot": True}, arceneaux=sur_ponton(-1.6, -0.2)), suite="nuit2")

H.E("nuit2", type="cinema", nom="nuit2", cacher_joueur=True, joueur=U(458.6, 144.4, 120), cap=30,
    presents=dict(celestine={"a": U(460.6, 145.6, 60), "cap": 150, "anim": "idle_neutral_02"}, arceneaux={"a": U(EP[0], EP[1], -400), "cache": True, "flot": True}),
    plans=[
     {"duree": 8, "de": U(452, 134, 420), "vers": U(455, 139, 300), "regarde": U(461, 160, 60), "champ": 48,
      "actions": [Dit(1.0, "Deux nuits plus tard. Le village n'a pas parlé de Rosaire. Au bayou, on ne demande pas après les hommes qui doivent.", 6.5, jeu="grave, fataliste", tts="Grave and fatalistic, slow.")]},
    ], suite="celestine")

H.E("celestine", type="parler", base="nuit2", objectif="Parlez à Célestine Hébert", qui="celestine", dialogue="celestine", lumiere=7,
    presents={"celestine": {"a": U(460.6, 145.6, 60), "cap": 150, "anim": "idle_neutral_02", "regarde": "joueur"}}, suite="voyage2")

H.E("voyage2", type="barque", objectif="Conduisez Mme Hébert jusqu'à l'enclos", placer=U(456, 150, 0) + [-90], ou=ARRIVEE, rayon=650, chemin=ALLER,
    presents=dict(ENCLOS, celestine=BOUT(), arceneaux=sur_ponton(-1.4, 0.2)),
    entree=[
     Dit(2.0, "Vous savez ce qu'on dit de lui, au village ?", 3.2, qui="celestine", jeu="à voix basse, sans peur", tts="Quiet, steady, testing you."),
     Dit(10.0, "Moi aussi, je fais semblant de ne pas savoir. C'est plus facile pour ramer.", 4.5, qui="celestine", jeu="douce, accusatrice", tts="Gentle but it is an accusation."),
     Dit(36.0, "Sainte Marie, mère de Dieu, priez pour nous, pauvres pécheurs...", 5.0, qui="celestine", voix="priere", jeu="prie tout bas", tts="Praying under her breath, very low and even.")],
    suite="depot2")

H.E("depot2", type="cinema", nom="depot2", cacher_joueur=True,
    presents=dict(ENCLOS, celestine={"a": U(EP[0] - 2.2, EP[1] - 0.6, 36), "cap": 0, "anim": "idle_neutral_02", "flot": True}, arceneaux=sur_ponton(-0.2, 0.2, 180),
                  barque2={"a": U(467.0, 345.0, 0), "cap": -20}, chapeau={"a": U(469.6, 343.6, 0)}),
    plans=[
     {"duree": 7, "de": ["celestine", 30, 200, 170], "vers": ["celestine", 30, 150, 165], "regarde": ["celestine", 0, 0, 148], "champ": 32, "flou": 2.0, "lumiere": 6,
      "actions": [A(0.5, "celestine", regarde="joueur"), Dit(1.5, "Regardez-moi. Qu'il y ait au moins quelqu'un.", 4.0, qui="celestine", jeu="la voix tient à peine", tts="Voice barely holding, very quiet, looking at you.")]},
     {"duree": 9, "de": U(468.4, 341.6, 130), "vers": U(469.0, 342.6, 45), "regarde": U(469.7, 343.7, 4), "champ": 42, "fondu": True, "lumiere": 2,
      "actions": [PLOUF(0.3, "gator3", 1.3), Dit(2.0, "Sur l'eau, un chapeau de paille tourne lentement. Celui de Rosaire.", 5.0, jeu="constat, froid", tts="Flat cold statement, slow.")]},
     {"duree": 6, "de": U(462, 340, 60), "regarde": ["yeux", 0, 0, 0], "champ": 22,
      "actions": [Dit(0.5, "Cette fois, vous avez regardé. Pas longtemps. Assez.", 4.0, jeu="bas, lourd", tts="Low and heavy, slow.")]},
    ], suite="liste")

H.E("liste", type="parler", objectif="Parlez à Arceneaux", qui="arceneaux", dialogue="liste", auto=True, distance=2600, lumiere=7,
    presents=dict(ENCLOS, celestine={"a": U(EP[0], EP[1], -400), "cache": True, "flot": True}, arceneaux=sur_ponton(-1.6, -0.2),
                  chapeau={"a": U(469.6, 343.6, 0)}), suite="retour_village")

H.E("retour_village", type="cinema", nom="retour_village", cacher_joueur=True, joueur=U(458.6, 144.4, 120), cap=30,
    presents={"alcide": {"a": U(460.8, 145.6, 60), "cap": 20, "anim": "idle_neutral_01"}, "arceneaux": {"a": U(EP[0], EP[1], -400), "cache": True, "flot": True}},
    plans=[
     {"duree": 9, "de": ["alcide", 260, 190, 170], "vers": ["alcide", 200, 140, 165], "regarde": ["alcide", 0, 0, 140], "champ": 34, "flou": 1.8, "lumiere": 5,
      "actions": [Dit(1.0, "Alcide Broussard vous a appris à tenir une rame, à lire l'eau, et à ne jamais pêcher plus que la faim.", 7.0, jeu="tendre et grave", tts="Tender and grave, slow.")]},
    ], suite="alcide")

H.E("alcide", type="parler", base="retour_village", objectif="Allez chercher Alcide", qui="alcide", dialogue="alcide", lumiere=7,
    presents={"alcide": {"a": U(460.8, 145.6, 60), "cap": 150, "anim": "idle_neutral_01", "regarde": "joueur"}},
    suite=[{"si": ["les_betes.prevenu"], "vers": "depart_alcide"}, {"vers": "voyage3"}])

# --- prévenu : Alcide s'en va, et c'est vous qui montez signer
H.E("depart_alcide", type="cinema", nom="depart_alcide", cacher_joueur=True,
    presents={"barque2": {"a": U(456.0, 154.0, 0), "cap": -95}, "alcide": {"a": U(456.0, 153.4, 16), "cap": -95, "anim": ASSIS, "flot": True}},
    plans=[
     {"duree": 11, "de": U(460.5, 146.5, 170), "vers": U(459.0, 147.5, 185), "regarde": ["alcide", 0, 0, 60], "champ": 38, "champ_fin": 30,
      "actions": [A(1.5, "barque2", va=[U(455.0, 166.0, 0), U(458.0, 190.0, 0)], vitesse=170), A(1.5, "alcide", va=[U(454.9, 165.4, 16), U(457.9, 189.4, 16)], vitesse=170, flot=True),
                  Dit(1.0, "Il n'emporte pas grand-chose : sa casquette, sa canne, une boîte à mouches. Il ne se retourne qu'une fois.", 7.0, jeu="doux, serré", tts="Soft, holding something back, slow.")]},
    ], suite="arceneaux_soir")

H.E("arceneaux_soir", type="parler", objectif="Arceneaux vous attend sur le ponton", qui="arceneaux", dialogue="soir", lumiere=7,
    presents={"arceneaux": {"a": U(460.6, 145.6, 60), "cap": 150, "anim": "idle_neutral_02", "regarde": "joueur"}}, suite="voyage_seul")

H.E("voyage_seul", type="barque", objectif="Conduisez Arceneaux chez lui", placer=U(456, 150, 0) + [-90], ou=ARRIVEE, rayon=650, chemin=ALLER,
    presents=dict(ENCLOS, arceneaux=BOUT()),
    entree=[
     Dit(3.0, "Vous savez ce que j'aime, dans le bayou ? Rien n'y remonte jamais tout à fait.", 5.0, qui="arceneaux", jeu="rêveur, aimable", tts="Dreamy and pleasant, as if discussing poetry."),
     Dit(20.0, "Votre mère est une femme charmante. Elle garde sa maison. J'ai déchiré le papier ce matin : un marché est un marché.", 6.5, qui="arceneaux", jeu="sincère, atroce", tts="Sincere and kind, which makes it horrible."),
     Dit(40.0, "Doucement, ici. On arrive.", 2.6, qui="arceneaux", jeu="à peine plus bas", tts="Barely lower, calm.")],
    suite="mort")

# --- livré : Alcide monte sur les planches
H.E("voyage3", type="barque", objectif="Conduisez Alcide jusqu'à l'enclos", placer=U(456, 150, 0) + [-90], ou=ARRIVEE, rayon=650, chemin=ALLER,
    presents=dict(ENCLOS, alcide=BOUT(), arceneaux=sur_ponton(-1.4, 0.2)),
    entree=[
     Dit(2.0, "Plus à gauche. Tu vois les bulles ? Là, c'est les poissons-chats qui dorment.", 5.0, qui="alcide", jeu="comme autrefois, calme", tts="Teaching calmly like in the old days, slow drawl."),
     Dit(18.0, "Tu sais pourquoi je t'ai appris à pêcher ? Pour que t'aies jamais besoin d'un homme comme lui.", 6.0, qui="alcide", jeu="sans reproche, c'est pire", tts="No reproach at all, which is worse, very quiet."),
     Dit(38.0, "Le bouchon que je t'ai donné... garde-le. Moi, là où je vais, ça mord pas.", 5.0, qui="alcide", jeu="la voix qui faiblit un instant", tts="His voice falters for one instant, then holds.")],
    suite="depot3")

H.E("depot3", type="cinema", nom="depot3", cacher_joueur=True,
    presents=dict(ENCLOS, alcide={"a": U(EP[0] - 2.2, EP[1] - 0.6, 36), "cap": 0, "anim": "idle_neutral_01", "flot": True}, arceneaux=sur_ponton(-0.2, 0.2, 180),
                  barque2={"a": U(467.0, 345.0, 0), "cap": -20}),
    plans=[
     {"duree": 8, "de": ["alcide", 40, 200, 170], "vers": ["alcide", 40, 140, 165], "regarde": ["alcide", 0, 0, 150], "champ": 30, "flou": 2.2, "lumiere": 6,
      "actions": [A(0.5, "alcide", regarde="joueur"), Dit(1.5, "C'est rien, mo cher. C'est rien. Rentre chez toi.", 4.5, qui="alcide", jeu="il pardonne, la voix ferme", tts="Forgiving you, firm and gentle, very slow.")]},
     {"duree": 8, "de": U(464.5, 339.5, 220), "vers": U(461.0, 335.0, 300), "regarde": U(473, 348, 80), "champ": 40, "fondu": True,
      "actions": [PLOUF(2.0, "gator1", 1.5), A(1.8, "alcide", montre=False), A(1.8, "gator1", va=[U(473.0, 347.0, -20)], vitesse=520), A(2.0, "gator2", va=[U(473.0, 348.0, -20)], vitesse=480),
                  Dit(4.0, "Vous n'êtes pas rentré{e|}. Vous êtes resté{e|} là, la rame dans les mains.", 4.0, jeu="brisé, posé", tts="Broken but quiet, slow.")]},
    ], suite="temoin")

H.E("temoin", type="parler", objectif="Arceneaux vous appelle", qui="arceneaux", dialogue="temoin", auto=True, distance=2600, lumiere=7,
    presents=dict(ENCLOS, alcide={"a": U(EP[0], EP[1], -400), "cache": True, "flot": True}, arceneaux=sur_ponton(-1.6, -0.2)), suite="mort")

# --- la mort : inévitable, jamais de gros plan sur les chairs
M0 = (462.0, 352.0)          # la barque de la scène
CAM = lambda x, y, z: U(x, y, z)
H.E("mort", type="cinema", nom="mort", cacher_joueur=True, joueur=U(458.0, 341.0, 120), cap=-60,
    presents=dict(ponton=PONTON_E, barque2={"a": U(*M0, 0), "cap": 0, "garder": False},
                  arceneaux={"a": U(M0[0] - 1.1, M0[1], 14), "cap": 0, "anim": "idle_neutral_02", "flot": True, "regarde": ""},
                  gator1={"a": U(466.8, 347.2, -8), "cap": 140}, gator2={"a": U(467.5, 356.0, -10), "cap": 210}, gator3={"a": U(458.0, 348.0, -30), "cap": 40},
                  yeux={"a": U(467.0, 350.0, 3), "cap": 180}, yeux2={"a": U(465.0, 355.0, 3), "cap": 210},
                  gueule={"a": U(EP[0], EP[1], -500), "cache": True}, bouchon={"a": U(EP[0], EP[1], -500), "cache": True}),
    plans=[
     {"duree": 9, "de": U(456.0, 345.0, 210), "vers": U(457.5, 347.0, 150), "regarde": U(*M0, 90), "champ": 44, "lumiere": 2,
      "actions": [{"t": 0.5, "son": "/Game/Sons/bayou_ouaouaron_0", "a": "yeux", "volume": 0.9, "portee": 6000},
                  Dit(2.0, "Arrêtez-vous là. Là où l'eau est calme.", 3.6, qui="arceneaux", jeu="doux, courtois", tts="Soft and courteous, almost tender.")]},
     {"duree": 9, "de": U(M0[0] + 0.9, M0[1] - 0.25, 100), "vers": U(M0[0] + 0.6, M0[1] - 0.15, 105), "regarde": ["arceneaux", 0, 0, 140], "champ": 46, "flou": 1.6, "lumiere": 5,
      "actions": [Dit(0.8, "Un témoin, voyez-vous, c'est une dette qu'on ne me rembourse jamais. Ne m'en veuillez pas : c'est de l'arithmétique.", 7.0, qui="arceneaux", jeu="navré, poli, implacable", tts="Sincerely sorry, polite, implacable, slow.")]},
     {"duree": 1.6, "de": U(M0[0] + 0.9, M0[1] - 0.25, 100), "vers": U(M0[0] + 1.6, M0[1] - 1.5, 14), "regarde": ["arceneaux", 0, 0, 160], "champ": 56,
      "actions": [A(0.0, "arceneaux", penche=28), PLOUF(1.1, "barque2", 2.0)]},
     {"duree": 7, "de": U(M0[0] + 1.6, M0[1] - 1.5, 16), "vers": U(M0[0] + 1.7, M0[1] - 1.6, 12), "regarde": U(M0[0] + 8.0, M0[1] - 3.0, 10), "champ": 50, "lumiere": 1.5,
      "actions": [A(0.0, "yeux", place=U(M0[0] + 6.5, M0[1] - 2.6, 3), cap=170), A(1.0, "yeux", va=[U(M0[0] + 3.6, M0[1] - 2.0, 3)], vitesse=55),
                  A(0.0, "gator1", place=U(M0[0] + 8.2, M0[1] - 3.2, -12), cap=170), A(1.0, "gator1", va=[U(M0[0] + 5.3, M0[1] - 2.4, -10)], vitesse=55),
                  Dit(0.6, "L'eau est tiède. C'est ça, le pire : elle est tiède.", 4.5, jeu="murmure intérieur", tts="Inner voice, whispering, very slow, disbelief.")]},
     {"duree": 2.6, "de": U(M0[0] + 1.6, M0[1] - 1.5, 30), "regarde": U(M0[0] + 3.2, M0[1] - 1.9, 22), "champ": 52, "lumiere": 4,
      "actions": [A(0.0, "gator1", montre=False), A(0.0, "yeux", montre=False), A(0.0, "gueule", montre=True),
                  A(0.0, "gueule", place=U(M0[0] + 4.3, M0[1] - 2.15, -8), cap=170), A(0.3, "gueule", va=[U(M0[0] + 3.05, M0[1] - 1.85, 4)], vitesse=130),
                  PLOUF(0.2, "gueule", 2.0)]},
     {"duree": 4, "noir": True, "de": U(456.0, 345.0, 210), "regarde": U(*M0, 0),
      "actions": [{"t": 0.0, "son": "/Game/Sons/porte_bois_1", "a": "barque2", "volume": 2.0, "portee": 8000}, PLOUF(0.15, "barque2", 2.0), PLOUF(1.0, "barque2", 1.6), PLOUF(2.1, "barque2", 1.2),
                  A(0.0, "gueule", montre=False), A(0.0, "arceneaux", penche=0)]},
     {"duree": 8, "de": U(M0[0] + 1.6, M0[1] - 7.0, 420), "vers": U(M0[0] + 1.6, M0[1] - 6.2, 380), "regarde": U(M0[0] + 1.8, M0[1] - 1.8, 0), "champ": 40, "fondu": True, "lumiere": 1,
      "actions": [A(0.0, "gator1", montre=True), A(0.0, "gator1", place=U(M0[0] + 2.6, M0[1] - 1.6, -10), cap=40), A(0.0, "gator1", va=[U(M0[0] + 1.2, M0[1] - 2.4, -6), U(M0[0] + 2.2, M0[1] - 2.6, -30), U(M0[0] + 1.8, M0[1] - 1.4, -8), U(M0[0] + 1.3, M0[1] - 1.9, -60)], vitesse=300),
                  A(0.0, "gator3", place=U(M0[0] + 0.6, M0[1] - 1.2, -30), cap=-60), A(0.2, "gator3", va=[U(M0[0] + 2.4, M0[1] - 2.0, -8), U(M0[0] + 1.6, M0[1] - 2.2, -70)], vitesse=240),
                  PLOUF(0.3, "gator1", 1.4), PLOUF(1.6, "gator3", 1.0), PLOUF(3.0, "gator1", 0.6)]},
     {"duree": 14, "de": U(M0[0] + 2.6, M0[1] - 3.4, 75), "vers": U(M0[0] + 2.4, M0[1] - 3.2, 90), "regarde": U(M0[0] + 1.8, M0[1] - 1.8, 8), "regarde_fin": U(M0[0] - 6.0, M0[1] + 3.0, 60), "champ": 42, "flou": 0,
      "actions": [A(0.0, "gator1", montre=False), A(0.0, "gator3", montre=False), A(0.0, "bouchon", montre=True), A(0.0, "bouchon", place=U(M0[0] + 1.8, M0[1] - 1.8, 0)),
                  A(1.5, "barque2", va=[U(M0[0] - 5.0, M0[1] + 2.0, 0), U(M0[0] - 16.0, M0[1] + 9.0, 0)], vitesse=110),
                  A(1.5, "arceneaux", va=[U(M0[0] - 6.1, M0[1] + 2.0, 14), U(M0[0] - 17.1, M0[1] + 9.0, 14)], vitesse=110, flot=True),
                  {"t": 3.0, "son": "/Game/Sons/bayou_chouette_1", "a": "yeux2", "volume": 0.8, "portee": 6000},
                  Dit(4.0, "La lanterne s'éloigne. Sur l'eau qui se referme, il reste un bouchon de pêche, rouge et blanc.", 6.5, jeu="très lent, très doux", tts="Very slow and soft, the end of a dark tale.")]},
    ], suite=[{"si": ["les_betes.prevenu"], "vers": "fini_prevenu"}, {"vers": "fini_livre"}])

H.E("fini_prevenu", type="fin", titre="La place du mort", texte="À Houma, un vieil homme pêche au bord d'un canal. Il ne sait pas qui a payé sa nuit.", fin="prevenu", menu=True)
H.E("fini_livre", type="fin", titre="Rien à voir", texte="Avant la fin de la semaine, Monsieur Arceneaux avait trouvé quelqu'un d'autre pour ramer.", fin="livre", menu=True)

H.D("marche",
 a=N([L("arceneaux", "Trois mille deux cents dollars. C'est ce que votre mère me doit. Les médecins coûtent cher, n'est-ce pas ?", "chaleureux", "compatissant, c'est un piège", "hoche_la_tete", "Compassionate and soft, it is a trap."),
      L("arceneaux", "Je ne vous demande pas d'argent. Je vous demande des bras.", "neutre", "aimable", "", "Pleasant and light.")],
      [("Des bras pour quoi faire ?", "quoi"), ("D'accord. Qui est-ce que je conduis ?", "qui")]),
 quoi=N([L("arceneaux", "Pour ramer. Mes débiteurs viennent signer chez moi, la nuit, loin des curieux. Vous les amenez. C'est tout ce que vous aurez à savoir.", "neutre", "patient, chaque mot pesé", "", "Patient, weighing each word, a faint warning.")], vers="qui"),
 qui=N([L("arceneaux", "Rosaire Naquin. Il vous attend dans la barque. Il a l'air d'un homme qui va arranger ses affaires.", "amuse", "gourmand", "sourit", "Savouring it, amused and soft.")]))
H.D("paye1",
 a=N([L("arceneaux", "Quarante dollars. Recomptez, j'y tiens. Je n'aime pas qu'on dise que je triche.", "chaleureux", "satisfait", "", "Satisfied, courteous.")],
      [("Et M. Naquin, il rentre comment ?", "comment"), ("Prendre l'argent sans un mot.", "silence")]),
 comment=N([L("arceneaux", "Il reste quelques jours. Il aime la nature. Vous, en revanche, vous devriez rentrer dormir.", "mefiant", "le sourire reste, les yeux non", "", "The smile stays in the voice but it turns cold.")], retenir=["les_betes.demande"]),
 silence=N([L("arceneaux", "Voilà. Les gens bien élevés ne posent pas de questions. Votre mère vous a réussi{e|}.", "chaleureux", "paternel", "hoche_la_tete", "Fatherly approval, soft.")]))
H.D("celestine",
 a=N([L("celestine", "C'est vous, la barque ? J'ai mis ma robe du dimanche. On ne sait jamais comment on doit s'habiller pour signer.", "triste", "essaie de sourire", "", "Trying to smile, tired."),
      L("celestine", "Si je tarde... cette lettre est pour ma sœur, à Houma. Vous la porterez ?", "emu", "bas, pressant", "", "Low and urgent, a request she cannot repeat.")],
      [("Donnez-la. Je la porterai.", "oui"), ("Vous rentrerez, madame.", "non")]),
 oui=N([L("celestine", "Merci. Ne la lisez pas. Il y a des choses sur moi qu'une sœur seule peut pardonner.", "emu", "soulagée et honteuse", "", "Relieved and ashamed.")], retenir=["les_betes.lettre"]),
 non=N([L("celestine", "Vous n'y croyez pas non plus. Ça s'entend.", "triste", "sans colère", "secoue_la_tete", "No anger, just knowing.")]))
H.D("liste",
 a=N([L("arceneaux", "Vous avez mauvaise mine. C'est le métier qui rentre. Demain, un seul passager, et votre mère ne me devra plus rien.", "chaleureux", "encourageant", "", "Encouraging, like a kind employer."),
      L("arceneaux", "Un vieux qui me doit sa barque. Alcide Broussard.", "neutre", "il sait ce qu'il fait", "", "He says the name slowly, knowing exactly what it does.")],
      [("Pas lui.", "pas"), ("...", "tait")]),
 pas=N([L("arceneaux", "Alors ce sera votre mère. Elle monte bien dans une barque, je suppose ? Choisissez avant demain soir.", "mefiant", "très doux, menace nue", "", "Very soft naked threat.")]),
 tait=N([L("arceneaux", "Voilà. Vous grandissez.", "chaleureux", "ravi", "sourit", "Delighted, quiet.")]))
H.D("alcide",
 a=N([L("alcide", "T'as les yeux de quelqu'un qu'a pas dormi, mo cher. Trois nuits que tu rames vers là-haut.", "mefiant", "il sait", "croise_les_bras", "He knows, slow and heavy."),
      L("alcide", "Tiens. Ton premier bouchon. Je l'ai retrouvé dans ma boîte. Celui de l'année où t'es arrivé{e|} ici.", "emu", "pudique", "", "Shy tenderness, gruff."),
      L("alcide", "Il t'envoie me chercher, hein ? Six cents dollars. Je croyais qu'il me les laissait.", "triste", "las, sans étonnement", "soupire", "Weary, no surprise.")],
      [("Sauve-toi. Cette nuit.", "sauve"), ("Il veut seulement parler. Monte.", "monte")]),
 sauve=N([L("alcide", "Et toi ? Il lui faudra quelqu'un à ta place.", "trouble", "comprend le prix", "", "Understanding the price, very low."),
          L("alcide", "... Viens avec moi. Non ? À cause de ta mère. Alors que le bon Dieu te garde, parce que moi je peux plus.", "emu", "la voix cassée", "", "Voice breaking, a farewell.")], retenir=["les_betes.prevenu"]),
 monte=N([L("alcide", "Mens pas à un homme qui t'a appris à lire l'eau. ... Bon. Je monte. Toi tu rames, moi je regarde.", "triste", "résigné, sans colère", "hoche_la_tete", "Resigned, no anger, slow drawl.")], retenir=["les_betes.livre"]))
H.D("soir",
 a=N([L("arceneaux", "Bonsoir. Je suis passé chez Alcide : la porte battait. Vous n'auriez pas une idée ?", "mefiant", "poli, il a compris", "", "Polite and he already knows.")],
      [("Il est tombé à l'eau. Il est mort.", "mort"), ("Il est parti. C'est moi qui lui ai dit.", "parti")]),
 mort=N([L("arceneaux", "Mort sans moi ? Comme c'est contrariant. Vous mentez mal, mais avec cœur.", "amuse", "amusé, dangereux", "", "Amused and dangerous.")], vers="compte"),
 parti=N([L("arceneaux", "La franchise. C'est si rare. Elle ne change rien, mais je l'apprécie.", "chaleureux", "presque touché", "", "Almost moved, soft.")], vers="compte"),
 compte=N([L("arceneaux", "Une dette ne meurt pas, {nom}. Elle change de nom. Prenez la rame : c'est à vous de venir signer.", "neutre", "sans appel", "montre_du_doigt", "Final, calm, no appeal.")]))
H.D("temoin",
 a=N([L("arceneaux", "Vous avez tout vu, cette fois. Jusqu'au bout.", "neutre", "songeur", "", "Thoughtful, quiet."),
      L("arceneaux", "Restez dans la barque, je monte. Nous allons faire un tour.", "chaleureux", "très aimable", "", "Very kind, which is terrifying.")],
      [("La dette est payée. Vous l'avez dit.", "dette"), ("Laissez-moi rentrer.", "rentrer")]),
 dette=N([L("arceneaux", "La dette, oui. Elle est payée. Ceci est autre chose.", "neutre", "doux et définitif", "", "Gentle and final.")]),
 rentrer=N([L("arceneaux", "Bien sûr. Par le plus court.", "amuse", "le sourire dans la voix", "sourit", "A smile in the voice.")]))

H.ecrit("les_betes",
    titre="Les bêtes de Monsieur Arceneaux",
    resume="Un prêteur du bayou vous paie pour lui amener ses débiteurs en barque, de nuit. Puis le nom sur la liste est celui de l'homme qui vous a appris à pêcher.",
    niveau="bayou", duree="10 à 12 minutes", genres=["barque", "dilemme", "horreur"], ordre=6, debut="ouverture",
    depart={"a": U(458.0, 142.0, 120), "cap": -40},
    decouverte={"a": U(460.6, 145.6, 60), "rayon": 450, "invite": "F  Un homme en costume attend près des barques",
                "presents": {"arceneaux": {"a": U(460.6, 145.6, 60), "cap": 150, "anim": "idle_neutral_02"}}},
    masquer_rencontres=["peche", "lucioles"],
    noms={"arceneaux": "Monsieur Arceneaux", "alcide": "Alcide", "naquin": "Rosaire Naquin", "celestine": "Célestine Hébert"},
    acteurs=acteurs, voix_off={"voix_en": OFF[0], "graine": OFF[1], "voix": "Conteur : grave, lent, près du micro."})
