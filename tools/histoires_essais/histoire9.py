# « La bienfaitrice » : Garden District, bal masqué de Noël. Infiltration ; elle vous reconnaît avant la preuve.
import sys, os, collections
sys.path.insert(0, r"C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/h")
from commun import *
H = Histoire()
RDC, ET = 115, 525
NORD, SUD, EST, OUEST = -90, 90, 0, 180
P = lambda x, y, z=20: U(x, y, z)

EUP = ("A fifty year old society woman from New Orleans speaking French with a refined soft Louisiana accent. Silky, warm mezzo female voice, angelic, patient, never a hard consonant.", 701)
SID = ("A twenty-eight year old woman from New Orleans speaking French with a Louisiana accent. Clear higher female voice, angry grief held tight.", 702)
THE = ("A sixty year old butler speaking French with a slow formal New Orleans accent. Deep dry bass, very formal.", 703)
ROS = ("A forty year old party guest speaking French with a Louisiana lilt. Bright throaty female voice, tipsy, laughing.", 704)
FUL = ("A fifty year old man from New Orleans speaking French. Round, loud, hearty baritone, a pompous party guest.", 705)
OFF = ("A fifty year old storyteller, speaking French with a soft New Orleans accent. Low, calm, intimate male voice, close to the microphone, unhurried.", 7)

def masque(qui, couleur):
    return {"genre": "decor", "pieces": [
        {"forme": "Cube", "taille": [4.6, 2.0, 6.4], "p": [0.4, 0, 4.1], "couleur": couleur},
        {"forme": "Cube", "taille": [4.6, 2.0, 6.4], "p": [0.4, 0, -4.1], "couleur": couleur},
        {"forme": "Cube", "taille": [2.0, 1.6, 2.4], "p": [1.6, 0, 0], "couleur": couleur}]}
def sapin():
    p = [{"forme": "Cylinder", "taille": [14, 14, 30], "p": [0, 0, 15], "couleur": [0.05, 0.025, 0.01]}]
    for i, (d, h, z) in enumerate(((110, 80, 70), (88, 70, 115), (64, 60, 155), (40, 50, 192))):
        p.append({"forme": "Cone", "taille": [d, d, h], "p": [0, 0, z], "couleur": [0.008, 0.055, 0.015]})
    import math
    for k in range(18):
        a = k * 2.4; z = 45 + k * 9.2; r = 56 * (1 - k / 21.0)
        col = ([0.8, 0.02, 0.02], [0.9, 0.6, 0.05], [0.05, 0.2, 0.8])[k % 3]
        p.append({"forme": "Sphere", "taille": [6, 6, 6], "p": [round(r * math.cos(a), 1), round(r * math.sin(a), 1), round(z, 1)], "couleur": col})
    p += [{"genre_piece": "lampe", "p": [62, 0, 90], "candelas": 3.5, "rayon": 320, "couleur": [1.0, 0.25, 0.1]},
          {"genre_piece": "lampe", "p": [-55, 30, 150], "candelas": 3.5, "rayon": 320, "couleur": [1.0, 0.75, 0.25]}]
    return {"genre": "decor", "pieces": p}

acteurs = {
 "euphemie": personne("Female_Party_01", "F", "Euphémie Landry", "La bienfaitrice : mezzo soyeux, angélique, patient.", *EUP),
 "sidonie": personne("Female_Adult_06", "F", "Sidonie Toussaint", "Nièce d'une victime : voix claire, colère contenue.", *SID),
 "theophile": personne("Business_Male_01", "M", "Théophile", "Majordome : basse sèche, cérémonieuse.", *THE),
 "rosine": personne("Female_Party_02", "F", "Mme Rosine", "Invitée grise : voix de gorge, rit fort.", *ROS),
 "fulbert": personne("Male_Adult_05", "M", "M. Fulbert", "Invité : baryton rond et pompeux.", *FUL),
 "masque_e": masque("euphemie", [0.55, 0.38, 0.06]),
 "masque_t": masque("theophile", [0.01, 0.01, 0.012]),
 "masque_r": masque("rosine", [0.28, 0.01, 0.03]),
 "masque_f": masque("fulbert", [0.02, 0.05, 0.22]),
 "sapin": sapin(),
 "secretaire": {"genre": "decor", "pieces": [
    {"forme": "Cube", "taille": [48, 92, 76], "p": [0, 0, 38], "couleur": [0.075, 0.03, 0.012]},
    {"forme": "Cube", "taille": [20, 88, 26], "p": [-12, 0, 89], "couleur": [0.09, 0.038, 0.015]},
    {"forme": "Cube", "taille": [1, 24, 17], "p": [12, -16, 77], "rot": [0, 8, 0], "couleur": [0.7, 0.64, 0.48]},
    {"genre_piece": "lampe", "p": [30, 25, 120], "candelas": 3, "rayon": 260}]},
 "flacons": {"genre": "decor", "pieces": [
    {"forme": "Cylinder", "taille": [5, 5, 12], "p": [0, -9, 6], "couleur": [0.08, 0.03, 0.008]},
    {"forme": "Cylinder", "taille": [5, 5, 12], "p": [2, 0, 6], "couleur": [0.08, 0.03, 0.008]},
    {"forme": "Cylinder", "taille": [5, 5, 12], "p": [-1, 9, 6], "couleur": [0.08, 0.03, 0.008]},
    {"forme": "Cube", "taille": [20, 34, 2], "p": [0, 0, 0], "couleur": [0.25, 0.18, 0.08]}]},
 "carnet": {"genre": "decor", "pieces": [{"forme": "Cube", "taille": [14, 20, 3], "p": [0, 0, 1.5], "couleur": [0.015, 0.07, 0.035]}]},
 "verres": {"genre": "decor", "pieces": [
    {"forme": "Cylinder", "taille": [6, 6, 11], "p": [0, -10, 5.5], "couleur": [0.55, 0.3, 0.05]},
    {"forme": "Cylinder", "taille": [6, 6, 11], "p": [0, 10, 5.5], "couleur": [0.55, 0.3, 0.05]},
    {"forme": "Cylinder", "taille": [12, 12, 24], "p": [-6, 0, 12], "couleur": [0.2, 0.08, 0.02]}]},
}

# masques tenus par la tête (os Bip01-Head : x vers le haut de l'os, y vers l'avant)
def porte(m, qui):
    return {m: {"main": qui, "os": "Bip01-Head", "decale": [7.2, 10.6, 0], "rot": [0, 90, 0]}}
MASQUES = {}
for m, q in (("masque_e", "euphemie"), ("masque_t", "theophile"), ("masque_r", "rosine"), ("masque_f", "fulbert")):
    MASQUES.update(porte(m, q))

SAPIN = {"sapin": {"a": P(19.2, 13.0, RDC)}}
TABLE_ET = [860, -1530, ET]
BUREAU = {"secretaire": {"a": U(8.3, 15.3, ET), "cap": EST}, "flacons": {"a": U(9.6, 19.0, ET), "cap": EST}, "carnet": {"a": U(8.34, 15.3, ET + 103), "cap": EST}}
bal = dict(SAPIN, **{
 "theophile": {"a": P(13.7, 13.2, RDC), "cap": NORD, "anim": "idle_neutral_02"},
 "rosine": {"a": P(17.9, 13.5, RDC), "cap": EST, "anim": "gestic_talk_relaxed_02"},
 "fulbert": {"a": P(16.6, 10.2, RDC), "cap": OUEST, "anim": "idle_neutral_01"},
})
bal.update(MASQUES)
EUPH_BAL = {"euphemie": {"a": P(15.8, 14.0, RDC), "cap": OUEST, "anim": "idle_neutral_02"}}

GARDES = [
 {"qui": "fulbert", "ronde": [P(16.6, 10.2, RDC), P(9.4, 10.2, RDC)], "vitesse": 60, "champ": 90, "portee": 720, "ouie": 0.7,
  "pauses": [{"i": 0, "duree": 6, "cap": EST, "anim": "gestic_talk_relaxed_02"}, {"i": 1, "duree": 6, "cap": OUEST, "anim": "idle_waiting_01", "dit": "Une femme pareille, ça devrait avoir sa statue, je vous le dis !", "jeu_tts": "Pompous, to nobody, a bit drunk."}],
  "doute": "Qui va là ? C'est vous, Pierre ?", "doute_jeu_tts": "Hearty, puzzled.", "pris": "Sans masque et sans carton ! Allons, dehors, mon jeune ami.", "pris_jeu_tts": "Booming, amused."},
 {"qui": "theophile", "ronde": [P(13.7, 13.2, RDC), P(13.7, 20.6, RDC)], "vitesse": 70, "champ": 90, "portee": 800, "ouie": 1.0,
  "pauses": [{"i": 0, "duree": 4, "cap": EST, "anim": "gestic_listen_neutral_01"}, {"i": 1, "duree": 6, "cap": EST, "anim": "range_comptoir", "dit": "Encore des verres. Madame veut que personne ne reste à jeun.", "jeu_tts": "Formal, muttering."}],
  "doute": "Il y a quelqu'un ?", "doute_jeu_tts": "Slow, deep.", "pris": "L'étage est privé. Madame y tient beaucoup.", "pris_jeu_tts": "Cold and ceremonious."},
 {"qui": "rosine", "ronde": [P(18.0, 13.5, RDC), P(16.2, 13.5, RDC)], "vitesse": 45, "champ": 75, "portee": 620, "ouie": 0.5,
  "pauses": [{"i": 0, "duree": 7, "cap": EST, "anim": "gestic_talk_relaxed_02"}, {"i": 1, "duree": 3, "cap": OUEST, "anim": "idle_look_around_02"}],
  "doute": "Oh ! Un masque qui n'en a pas !", "doute_jeu_tts": "Tipsy, delighted.", "pris": "Théophile ! J'ai attrapé un fantôme de Noël !", "pris_jeu_tts": "Laughing loudly."},
]
CACHETTES = [{"a": P(11.85, 12.55, RDC), "rayon": 75}, {"a": P(14.05, 18.3, RDC), "rayon": 80}]
DIVERSIONS = [{"a": P(8.4, 5.2), "invite": "F  Faire tinter la cloche du jardin", "garde": "fulbert", "va": [P(9.4, 10.2, RDC)], "duree": 9,
               "dit": "La cloche ? Le père Noël est en avance !", "jeu_tts": "Laughing, hearty.", "son": "/Game/Sons/porte_clochette_0"}]
MONTEE = [{"a": P(13.0, -0.8), "debout": True}, {"a": P(13.0, 5.0), "debout": True, "attendre": 6}, {"a": P(13.0, 7.8), "guette": True}, {"a": P(13.0, 8.9, 115), "guette": True},
          {"a": P(13.0, 10.6, RDC), "guette": True}, {"a": P(13.0, 12.4, RDC), "guette": True}, {"a": P(11.9, 13.9, RDC), "guette": True},
          {"a": P(11.95, 21.3, ET), "guette": True}, {"a": P(13.4, 21.4, ET)}, {"a": P(13.4, 13.4, ET)}, {"a": P(10.8, 13.3, ET)}]
DESCENTE = [{"a": P(10.8, 13.3, ET), "attendre": 16}, {"a": P(13.4, 13.4, ET)}, {"a": P(13.4, 21.4, ET)}, {"a": P(11.95, 21.3, ET)},
            {"a": P(11.9, 13.9, RDC), "guette": True}, {"a": P(13.0, 12.4, RDC), "guette": True},
            {"a": P(13.0, 10.6, RDC), "guette": True}, {"a": P(13.0, 8.6, 115), "guette": True}, {"a": P(13.0, -0.8), "court": False}]

GRILLE = P(10.4, -1.5)

H.E("ouverture", type="cinema", nom="ouverture", titre="La bienfaitrice", sous_titre="Une histoire du Garden District, un soir de Noël", duree_titre=5.5,
    moment="nuit", cacher_joueur=True, joueur=P(12.4, -1.8), cap=NORD,
    presents=dict(SAPIN, sidonie={"a": GRILLE, "cap": EST, "anim": "idle_neutral_02"}, euphemie={"a": P(13.0, 10.3, RDC), "cap": SUD, "anim": "idle_neutral_02"},
                  masque_e=MASQUES["masque_e"]),
    plans=[
     {"duree": 9, "de": [-1500, 1500, 900], "vers": [-500, 800, 420], "regarde": [200, 350, 250], "regarde_fin": [1300, -1100, 300], "champ": 58, "champ_fin": 44,
      "actions": [{"t": 0.5, "son": "/Game/Sons/musique_bar_jazz_0", "a": "sapin", "volume": 0.8, "portee": 3500},
                  Dit(1.8, "Euphémie Landry soigne les vieux du quartier. Gratuitement. Quatre sont morts dans leur sommeil depuis l'été ; elle a payé les quatre enterrements.", 7.0, jeu="voix de conteur", tts="Dry storyteller, unhurried.")]},
     {"duree": 8, "de": ["euphemie", 330, -150, 175], "vers": ["euphemie", 210, -95, 168], "regarde": ["euphemie", 0, 0, 152], "champ": 34, "flou": 2.0, "fondu": True, "lumiere": 8,
      "actions": [Dit(1.0, "Entrez, entrez ! Personne ne passe Noël seul chez moi. Personne.", 5.0, qui="euphemie", jeu="angélique", tts="Angelic, warm, welcoming.")]},
     {"duree": 6, "de": ["sidonie", 210, 100, 165], "regarde": ["sidonie", 0, 0, 150], "champ": 32, "flou": 2.4, "fondu": True, "lumiere": 5,
      "actions": [A(0.2, "sidonie", regarde="joueur"), Dit(0.8, "{nom} ! Par ici. Ne vous montrez pas à la porte.", 4.0, qui="sidonie", jeu="à voix basse, pressante", tts="Urgent whisper.")]},
    ], suite="sidonie")

H.E("sidonie", type="parler", base="ouverture", objectif="Parlez à Sidonie, à la grille", qui="sidonie", dialogue="sidonie", lumiere=6,
    presents={"sidonie": {"a": GRILLE, "cap": NORD, "anim": "idle_neutral_02", "regarde": "joueur"}}, suite="monter")

H.E("monter", type="infiltrer", base="sidonie", objectif="Montez au bureau sans vous faire voir", but=P(10.2, 13.6, ET), rayon=130,
    presents=dict(bal, **EUPH_BAL, **BUREAU, sidonie={"a": GRILLE, "cap": NORD, "anim": "idle_neutral_02"}),
    gardes=GARDES, cachettes=CACHETTES, diversions=DIVERSIONS, essai=MONTEE, echec="monter", reprise=P(13.0, -1.4) + [NORD],
    echec_texte="Raccompagné{e|} à la grille avec une part de bûche. Recommencez.", suite="bureau")

H.E("bureau", type="chercher", base="monter", objectif="Fouillez le bureau d'Euphémie", nombre=2,
    entree=[Dit(0.5, "La musique monte à travers le plancher. Vous avez quelques minutes.", 4.0, jeu="chuchoté", tts="Whispered, tense.")],
    objets=[
      {"a": "secretaire", "invite": "F  Ouvrir le secrétaire", "distance": 230, "image": "actes.png", "titre": "Les procurations",
       "texte": "Quatre procurations bancaires, quatre signatures tremblées. Toutes au nom d'Euphémie Landry. La plus ancienne date de juin."},
      {"a": "flacons", "invite": "F  Regarder les flacons", "distance": 230, "image": "flacons.png", "titre": "Les flacons",
       "texte": "Trois flacons de somnifère, étiquettes aux noms de trois morts. Vides. Le quatrième manque."}],
    suite="reconnue")

H.E("reconnue", type="cinema", nom="reconnue", cacher_joueur=True, joueur=P(10.9, 15.4, ET), cap=OUEST,
    presents=dict(BUREAU, euphemie={"a": P(13.3, 13.4, ET), "cap": OUEST, "anim": "idle_neutral_02"}, masque_e=MASQUES["masque_e"],
                  verres={"a": TABLE_ET, "cap": 0}),
    plans=[
     {"duree": 8, "de": P(9.0, 14.2, ET + 150), "vers": P(9.4, 14.3, ET + 145), "regarde": ["euphemie", 0, 0, 135], "champ": 46,
      "actions": [{"t": 0.3, "son": "/Game/Sons/porte_bois_0", "a": "euphemie", "volume": 1.0, "portee": 1500},
                  A(0.6, "euphemie", va=[P(11.2, 14.2, ET)], vitesse=65),
                  Dit(3.2, "Je savais que c'était vous, {nom}. Vous marchez comme quelqu'un qui n'a pas été invité{e|}.", 4.8, qui="euphemie", jeu="doux, sans surprise", tts="Soft, unsurprised, smiling.")]},
     {"duree": 7, "de": ["euphemie", 130, -60, 162], "vers": ["euphemie", 100, -45, 160], "regarde": ["euphemie", 0, 0, 153], "champ": 28, "flou": 2.8, "fondu": True, "lumiere": 4,
      "actions": [A(0.2, "euphemie", regarde="joueur"),
                  Dit(1.0, "Il vous manque le carnet. Sans lui, vous n'avez qu'une vieille dame généreuse et trois bouteilles vides.", 5.6, qui="euphemie", jeu="patiente", tts="Patient, silky.")]},
    ], suite="face")

H.E("face", type="parler", base="reconnue", objectif="Répondez à Euphémie", qui="euphemie", dialogue="face", auto=True, distance=800, lumiere=5,
    entree=[A(0.0, "euphemie", regarde="joueur")],
    suite=[{"si": ["bienfaitrice.boire"], "vers": "fin_sommeil"}, {"si": ["bienfaitrice.argent"], "vers": "fin_argent"}, {"vers": "carnet"}])

H.E("carnet", type="examiner", base="reconnue", objectif="Elle vous croit assoupi{e|}. Prenez le carnet, sur le secrétaire",
    entree=[Dit(0.6, "Elle a refermé la porte doucement, comme sur un malade. Vous avez versé le verre dans la fougère.", 6.0, jeu="chuchoté", tts="Whispered.")],
    presents={"euphemie": {"a": P(13.0, 16.0, ET), "cache": True}},
    objets=[{"a": "carnet", "invite": "F  Prendre le carnet vert", "distance": 240, "image": "carnet.png", "titre": "Le carnet",
             "texte": "Des noms, des sommes, et une croix en face de ceux qui dorment. La dernière ligne, sans croix : « Mme Toussaint, jeudi. » La mère de Sidonie."}],
    suite="sortir")

H.E("sortir", type="infiltrer", objectif="Sortez avec le carnet", but=P(13.0, -0.8), rayon=130,
    presents=dict(bal, **EUPH_BAL, **BUREAU, sidonie={"a": GRILLE, "cap": NORD, "anim": "idle_neutral_02"}),
    gardes=GARDES, cachettes=CACHETTES, essai=DESCENTE, echec="sortir", reprise=P(10.4, 13.4, ET) + [EST],
    echec_texte="On vous remonte vous reposer. Recommencez.", suite="fin_preuve")

H.E("fin_preuve", type="cinema", nom="fin_preuve", cacher_joueur=True,
    presents=dict(SAPIN, sidonie={"a": GRILLE, "cap": NORD, "anim": "idle_neutral_02"}, euphemie={"a": P(13.0, 10.3, RDC), "cap": SUD, "anim": "idle_neutral_02"}, masque_e=MASQUES["masque_e"]),
    plans=[
     {"duree": 8, "de": ["sidonie", -130, 90, 170], "vers": ["sidonie", -100, 70, 165], "regarde": ["sidonie", 0, 0, 150], "champ": 34, "flou": 2.2, "lumiere": 6,
      "actions": [Dit(1.0, "Jeudi. Elle devait passer chez maman jeudi, avec une tisane.", 5.0, qui="sidonie", jeu="glacée, la voix tremble", tts="Frozen, voice trembling.")]},
     {"duree": 10, "de": P(13.6, 3.0, 180), "vers": P(13.3, 5.2, 185), "regarde": ["euphemie", 0, 0, 150], "champ": 30, "flou": 2.0, "fondu": True, "lumiere": 4,
      "actions": [{"t": 1.0, "son": "/Game/Sons/cloches_heure_0", "a": "euphemie", "volume": 1.0, "portee": 3000},
                  Dit(1.5, "On l'a arrêtée le vingt-six. La moitié du quartier a signé pour la faire libérer. Vous avez changé de boulangerie.", 8.0, jeu="ironie amère", tts="Bitter, slow.")]},
    ], suite="fini_preuve")

H.E("fin_argent", type="cinema", nom="fin_argent", cacher_joueur=True,
    presents=dict(BUREAU, euphemie={"a": P(11.2, 14.2, ET), "cap": OUEST, "anim": "idle_neutral_02"}, masque_e=MASQUES["masque_e"], verres={"a": TABLE_ET, "cap": 0}),
    plans=[
     {"duree": 8, "de": ["euphemie", 170, 80, 165], "vers": ["euphemie", 130, 60, 160], "regarde": ["euphemie", 0, 0, 150], "champ": 30, "flou": 2.4, "lumiere": 4,
      "actions": [Dit(1.0, "Voilà qui est raisonnable. Vous remercierez Sidonie pour sa mère. Je passe jeudi.", 6.0, qui="euphemie", jeu="tendre", tts="Tender, chilling.")]},
     {"duree": 9, "de": [1100, -100, 520], "vers": [1500, 500, 850], "regarde": [1100, -1200, 300], "champ": 48, "fondu": True,
      "actions": [Dit(1.0, "Vous avez compté l'enveloppe sous le réverbère. Puis vous avez pris l'autre trottoir, pour ne pas passer devant chez les Toussaint.", 7.0, jeu="très bas", tts="Very low.")]},
    ], suite="fini_argent")

H.E("fin_sommeil", type="cinema", nom="fin_sommeil", cacher_joueur=True,
    presents=dict(BUREAU, euphemie={"a": P(11.2, 14.2, ET), "cap": OUEST, "anim": "idle_neutral_02"}, masque_e=MASQUES["masque_e"], verres={"a": TABLE_ET, "cap": 0}),
    plans=[
     {"duree": 7, "de": ["euphemie", 150, -40, 150], "vers": ["euphemie", 90, -25, 130], "regarde": ["euphemie", 0, 0, 155], "champ": 34, "flou": 2.8, "lumiere": 4,
      "actions": [Dit(1.0, "Là... Fermez les yeux. Vous avez l'air si fatigué{e|}.", 4.5, qui="euphemie", jeu="berceuse", tts="Lullaby voice.")]},
     {"duree": 4, "de": P(9.5, 14.5, ET + 60), "regarde": ["euphemie", 0, 0, 190], "champ": 60, "noir": True, "fondu": True,
      "actions": [{"t": 0.5, "son": "/Game/Sons/cloches_heure_0", "a": "euphemie", "volume": 0.8, "portee": 3000}]},
    ], suite="reveil")

H.E("reveil", type="cinema", nom="reveil", cacher_joueur=True, moment="aube", presents=dict(SAPIN),
    plans=[
     {"duree": 11, "de": P(17.0, -3.0, 200), "vers": P(18.5, -4.5, 420), "regarde": P(13.0, 11.0, 180), "champ": 46, "fondu": True,
      "actions": [Dit(2.0, "Vous vous êtes réveillé{e|} à l'aube sur un banc, sans vos preuves, avec sa couverture sur les genoux. Jeudi, Mme Toussaint n'a pas ouvert ses volets.", 8.5, jeu="grave", tts="Grave, very slow.")]},
    ], suite="fini_sommeil")

H.E("fini_preuve", type="fin", titre="La part de bûche", texte="Mme Toussaint est vivante. Euphémie attend son procès, et reçoit des fleurs.", fin="preuve")
H.E("fini_argent", type="fin", titre="L'enveloppe", texte="Deux mille dollars. Le quartier dit toujours qu'Euphémie Landry est une sainte, et vous ne le contredisez pas.", fin="argent")
H.E("fini_sommeil", type="fin", titre="La tisane", texte="Elle vous salue dans la rue. Elle vous demande si vous dormez bien.", fin="sommeil")

H.D("sidonie",
 a=N([L("sidonie", "Mon oncle est mort le mois dernier sans un dollar. Il en avait soixante mille au printemps.", "triste", "colère et deuil", "", "Grief and anger held tight."),
      L("sidonie", "Elle garde tout dans son bureau, à l'étage. Ce soir il y a bal masqué : personne ne compte les visages.", "presse", "vite, bas", "", "Fast, low.")],
      [("La police n'a rien fait ?", "police"), ("Je monte.", "oui")]),
 police=N([L("sidonie", "Le capitaine a dansé avec elle tout à l'heure. Allez voir.", "agace", "amère", "hoche_la_tete", "Bitter.")], vers="oui"),
 oui=N([L("sidonie", "Faites attention au majordome. Et si elle vous offre quelque chose à boire... ne buvez pas.", "trouble", "la peur perce", "", "Fear showing through.")]))
H.D("face",
 a=N([L("euphemie", "Ils avaient mal, ils avaient peur, ils étaient seuls. Je leur ai donné des nuits. Une dernière, très longue.", "chaleureux", "sincère, sans remords", "", "Sincere, not a trace of remorse."),
      L("euphemie", "Tenez. C'est Noël. Trinquons, et ensuite vous choisirez ce que vous avez vu.", "chaleureux", "elle tend un verre", "sourit", "Offering a glass, silky.")],
      [("Boire avec elle.", "boire"), ("Faire semblant, et vider le verre.", "feindre"), ("Combien, pour n'avoir rien vu ?", "argent")]),
 boire=N([L("euphemie", "À votre santé.", "chaleureux", "ravie", "", "Delighted, soft.")], retenir=["bienfaitrice.boire"]),
 feindre=N([L("euphemie", "Asseyez-vous un moment. Je redescends voir mes invités.", "chaleureux", "maternelle", "", "Motherly.")], retenir=["bienfaitrice.feindre"]),
 argent=N([L("euphemie", "Deux mille. J'ai toujours une enveloppe prête : on n'imagine pas combien de gens sont raisonnables.", "amuse", "ravie", "sourit", "Delighted.")], retenir=["bienfaitrice.argent"]))

H.ecrit("bienfaitrice",
    titre="La bienfaitrice",
    resume="Toute la ville adore Euphémie Landry. Ses vieux protégés meurent dans leur sommeil, les comptes vides. Ce soir, elle donne un bal masqué de Noël.",
    niveau="garden", duree="12 à 15 minutes", genres=["infiltration", "roman noir", "Noël"], ordre=9, debut="ouverture",
    depart={"a": P(14.5, -1.8), "cap": 180},
    decouverte={"a": GRILLE, "rayon": 480, "invite": "F  Une jeune femme, à l'écart de la fête", "presents": {"sidonie": {"a": GRILLE, "cap": EST, "anim": "idle_neutral_02"}}},
    masquer_rencontres=["cafe"],
    noms={"euphemie": "Euphémie Landry", "sidonie": "Sidonie", "theophile": "Théophile", "rosine": "Mme Rosine", "fulbert": "M. Fulbert"},
    acteurs=acteurs, voix_off={"voix_en": OFF[0], "graine": OFF[1], "voix": "Conteur : grave, lent, près du micro."})

from PIL import Image, ImageDraw, ImageFont
D = "E:/Cities/CityGame/unreal/VieuxCarre/Data/histoires/bienfaitrice/images/"
os.makedirs(D, exist_ok=True)
serif = lambda s, b=False: ImageFont.truetype("C:/Windows/Fonts/georgia%s.ttf" % ("b" if b else ""), s)
main = lambda s: ImageFont.truetype("C:/Windows/Fonts/segoepr.ttf", s)
def fond(w, h, c=(28, 22, 18)):
    im = Image.new("RGB", (w, h), c); return im, ImageDraw.Draw(im)
def papier(d, box, c=(228, 214, 176)):
    d.rectangle(box, fill=c, outline=(80, 60, 40), width=3)
# procurations
im, d = fond(760, 600)
for k, (nom, date) in enumerate((("A. Toussaint", "3 juin"), ("R. Guillory", "20 juillet"), ("Vve Mouton", "8 septembre"), ("E. Batiste", "14 novembre"))):
    x, y = 40 + k * 28, 30 + k * 62
    papier(d, [x, y, x + 600, y + 340], (232 - k * 6, 218 - k * 6, 182 - k * 6))
    d.text((x + 30, y + 16), "PROCURATION BANCAIRE", font=serif(22, True), fill=(60, 30, 20))
    d.text((x + 420, y + 18), date, font=serif(20), fill=(60, 30, 20))
    d.text((x + 30, y + 58), "Je soussigné(e) %s donne tout pouvoir à E. Landry." % nom, font=serif(18), fill=(45, 30, 20))
d.text((300, 530), nom.lower(), font=main(34), fill=(30, 40, 90))
im.save(D + "actes.png")
# flacons
im, d = fond(760, 520)
for k, nom in enumerate(("TOUSSAINT", "GUILLORY", "MOUTON")):
    x = 80 + k * 220
    d.rounded_rectangle([x, 130, x + 160, 430], 30, fill=(110, 56, 14), outline=(180, 110, 40), width=4)
    d.rectangle([x + 40, 80, x + 120, 140], fill=(200, 196, 188))
    d.rectangle([x + 14, 220, x + 146, 350], fill=(236, 230, 208))
    d.text((x + 26, 235), nom, font=serif(19, True), fill=(30, 20, 10))
    d.text((x + 26, 275), "Zolpidem 10 mg\n1 au coucher", font=serif(16), fill=(30, 20, 10))
im.save(D + "flacons.png")
# carnet
im, d = fond(640, 660, (14, 48, 30)); papier(d, [40, 30, 600, 630])
for k, l in enumerate(("Toussaint A. ......... 61 200   †", "Guillory R. .......... 18 750   †", "Mme Mouton .......... 40 100   †", "Batiste E. ............ 9 400   †", "", "Mme Toussaint ...... 33 000", "                     jeudi")):
    d.text((70, 70 + k * 72), l, font=main(27), fill=(30, 40, 90))
im.save(D + "carnet.png")
