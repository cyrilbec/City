# « La lumière de Zélie » : bayou, de nuit. Frisson puis émotion.
import sys, collections
sys.path.insert(0, r"C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/h")
from commun import *
H = Histoire()
ALC = ("A sixty-five year old Cajun fisherman from the Louisiana bayou, speaking French with a thick Cajun accent. Very deep, gravelly, weathered male voice, "
       "low pitched chest register, slow drawl, long pauses.", 61)
ZEL = ("A very old Creole woman of eighty-five from the Louisiana bayou, speaking French with a soft Cajun accent. Thin, trembling, breathy, high and frail female voice, "
       "slow and gentle, sometimes lost.", 77)
OFF = ("A fifty year old storyteller, speaking French with a soft New Orleans accent. Low, calm, intimate voice, close to the microphone, unhurried.", 7)

acteurs = {
 "alcide": personne("Gardener_Male_01", "M", "Alcide Broussard",
    "Vieux pêcheur cadien : très grave, râpeuse, lente ; dit « mo cher », « mais non », « asteur ».", *ALC),
 "zelie": personne("Female_Adult_11", "F", "Zélie Fontenot",
    "Très vieille femme : mince, chevrotante, douce, absente.", *ZEL),
 "lueur": {"genre": "decor", "balance": 7, "pieces": [
    {"mesh": "/Game/Magie/SM_lanterne_eau", "echelle": 1.1},
    {"genre_piece": "lampe", "p": [0, 0, 30], "candelas": 26, "rayon": 1100, "couleur": [0.55, 0.95, 0.72]}]},
 "pirogue": {"genre": "decor", "balance": 1.5, "pieces": [{"mesh": "/Game/Bayou/Maillages/SM_barque"}]},
 "lanterne": {"genre": "decor", "balance": 1.5, "pieces": [
    {"mesh": "/Game/Bayou/Maillages/SM_lampe_tempete"},
    {"genre_piece": "lampe", "p": [0, 0, 25], "candelas": 14, "rayon": 700, "couleur": [1.0, 0.62, 0.28]}]},
 "yeux": {"genre": "decor", "balance": 1, "pieces": [
    {"mesh": "/Game/Magie/SM_ampoule", "p": [0, -9, 0], "echelle": 0.45}, {"mesh": "/Game/Magie/SM_ampoule", "p": [0, 9, 0], "echelle": 0.45},
    {"genre_piece": "lampe", "p": [8, 0, 4], "candelas": 0.5, "rayon": 90, "couleur": [1.0, 0.25, 0.05]}]},
}
ASSIS = "sit_chair_idle_neutral_01"
PONTON = U(459.5, 145.2, 60)
B_ALC = {"bord": [35, 0, -24], "cap": 180, "anim": ASSIS}
B_ZEL = {"bord": [130, 0, -24], "cap": 180, "anim": ASSIS}
FIN_P = (473.0, 345.0)
Z_PIR = U(*FIN_P, 0); Z_ZEL = U(*FIN_P, -22); Z_LAN = U(473.6, 345.7, 42)
ZCAP = 115
present_z = {"pirogue": {"a": Z_PIR, "cap": 25}, "zelie": {"a": Z_ZEL, "cap": ZCAP, "anim": ASSIS, "flot": True}, "lanterne": {"a": Z_LAN, "cap": 0}}
chenal = [(459, 191), (456, 211), (450, 230), (446, 249), (446, 269), (449, 289), (455, 308)]
route = [U(x, y, 75) for x, y in chenal]

H.E("ouverture", type="cinema", nom="ouverture", titre="La lumière de Zélie", sous_titre="Une histoire du bayou", duree_titre=5.5,
    moment="nuit", cacher_joueur=True, joueur=[45800, -14300, 120], cap=-30,
    presents={"alcide": {"a": PONTON, "cap": -60, "anim": "idle_neutral_02"}, "lueur": {"a": U(461, 184, 80)}},
    plans=[
     {"duree": 9, "de": U(449, 126, 900), "vers": U(455, 138, 420), "regarde": U(462, 165, 200), "regarde_fin": U(461, 190, 60), "champ": 55, "champ_fin": 44,
      "actions": [Dit(2.0, "Au village, quand une lumière marche seule sur l'eau, on ferme les volets. On sait qu'elle cherche quelqu'un à accuser.", 6.0, jeu="voix basse, veillée", tts="Low storyteller voice, a campfire tale, slow, a chill in it."),
                  A(0.5, "lueur", va=[U(456, 188, 80), U(463, 196, 80), U(459, 191, 80)], vitesse=55)]},
     {"duree": 7, "de": ["alcide", -190, 70, 185], "vers": ["alcide", -140, 55, 178], "regarde": ["lueur", 0, 0, 0], "champ": 30, "lumiere": 3, "fondu": True,
      "actions": [A(0.0, "alcide", tourne="lueur"), Dit(1.2, "Trois nuits. Trois nuits qu'elle passe devant chez moi.", 4.6, qui="alcide", jeu="à lui-même, inquiet", tts="Muttering to himself, worried, very low and slow.")]},
     {"duree": 6, "de": ["alcide", 170, -55, 165], "vers": ["alcide", 130, -40, 164], "regarde": ["alcide", 0, 0, 155], "champ": 28, "flou": 2.2, "lumiere": 9,
      "actions": [A(0.2, "alcide", tourne="joueur"), A(0.2, "alcide", regarde="joueur"),
                  Dit(1.0, "Hé, {nom}. Viens là. Parle pas fort.", 3.6, qui="alcide", jeu="chuchoté, pressant", tts="Urgent hoarse whisper to a friend.")]},
    ], suite="alcide")

H.E("alcide", type="parler", base="ouverture", objectif="Parlez à Alcide, sur le ponton", qui="alcide", dialogue="alcide", lumiere=7, suite="embarque")

H.E("embarque", type="barque", objectif="Montez dans la barque avec Alcide", moment="nuit", placer=U(456, 150, 0) + [-90],
    presents={"alcide": B_ALC, "lueur": {"a": U(459, 191, 80)}},
    entree=[Dit(0.6, "Toi tu rames. Moi je regarde. Mes yeux sont vieux, mais ils voient la nuit.", 5.0, qui="alcide", jeu="bourru, pour se rassurer", tts="Gruff, reassuring himself, slow drawl.")],
    suite="suivre")

H.E("suivre", type="suivre", objectif="Suivez la lumière", qui="lueur", chemin=route, vitesse=170, attendre=2800, perdu=9500, arrivee=1500,
    echec_texte="La lumière s'est fondue dans la brume.", echec="suivre",
    presents={"alcide": B_ALC, "lueur": {"a": U(459, 191, 80), "garder": True}},
    pauses=[
     {"i": 1, "duree": 4.5, "actions": [{"t": 0.0, "son": "/Game/Sons/bayou_plouf_1", "a": "lueur", "volume": 1.0, "portee": 5000},
        Dit(0.6, "Chut. Écoute... Les grenouilles se sont tues.", 3.8, qui="alcide", jeu="chuchoté, peur contenue", tts="Frightened whisper, very slow, listening.")]},
     {"i": 3, "duree": 5.0, "actions": [A(0.0, "yeux", place=U(441.5, 255, 4)), {"t": 0.2, "son": "/Game/Sons/bayou_ouaouaron_0", "a": "yeux", "volume": 0.9, "portee": 4000},
        Dit(0.8, "Mets pas ta main dans l'eau. Ces deux braises-là, c'est pas des lucioles.", 4.2, qui="alcide", jeu="grave, ferme", tts="Grave firm warning in a low growl.")]},
     {"i": 5, "duree": 5.0, "actions": [{"t": 0.2, "son": "/Game/Sons/bayou_chouette_1", "a": "lueur", "volume": 0.8, "portee": 5000},
        Dit(0.8, "Thé... o...", 2.6, qui="zelie", voix="appel_theo", jeu="appel lointain, fragile", tts="Calling her son's name from far away, long drawn out, thin and frail."),
        Dit(3.0, "T'as entendu ? Non... Non, ça se peut pas.", 3.4, qui="alcide", jeu="bouleversé, il reconnaît la voix", tts="Shaken, he recognizes the voice, breathless whisper.")]},
    ], suite="approche")
H.etapes["suivre"]["presents"]["yeux"] = {"a": U(441.5, 255, -60)}

H.E("approche", type="barque", objectif="Approchez sans bruit, à petits coups de rame", ou=U(466.5, 332, 0), rayon=480, discret=2600, fanal=0.12,
    chemin=[U(459, 316, 0)], echec="approche", echec_texte="La rame a claqué. La lumière s'est éteinte, puis rallumée plus loin.",
    presents={"alcide": B_ALC, "lueur": {"a": U(455, 308, 80), "garder": True}},
    entree=[Dit(0.3, "Baisse le fanal. Doucement... doucement.", 3.6, qui="alcide", jeu="à voix très basse", tts="Barely audible whisper."),
            A(0.5, "lueur", va=[U(464, 326, 70), U(473.4, 345.4, 55)], vitesse=130)],
    suite="revelation")

H.E("revelation", type="cinema", nom="revelation", cacher_joueur=True, presents=dict(present_z, lueur={"a": U(473.6, 345.7, 55)}),
    plans=[
     {"duree": 8, "de": ["zelie", 620, -260, 190], "vers": ["zelie", 420, -170, 150], "regarde": ["zelie", 0, 0, 80], "champ": 34, "lumiere": 4,
      "actions": [A(0.0, "lueur", montre=False), Dit(2.0, "Théo ? C'est toi ? Tu rentres tard, avec tes affaires de nuit.", 5.0, qui="zelie", jeu="tendre, absente", tts="Tender and lost, speaking to her grown son, very frail and slow.")]},
     {"duree": 7, "de": ["zelie", 210, 80, 130], "vers": ["zelie", 160, 60, 125], "regarde": ["zelie", 0, 0, 100], "champ": 28, "flou": 2.0, "lumiere": 8, "fondu": True,
      "actions": [A(0.3, "zelie", regarde="joueur"), Dit(1.0, "... Mam Zélie.", 2.4, qui="alcide", jeu="la voix cassée", tts="Voice breaking, two words, barely said."),
                  Dit(3.6, "Ce n'était pas un feu follet. C'était une mère qui cherchait, et il le savait depuis le premier soir.", 3.4, jeu="ému, posé", tts="Moved, quiet, slow.")]},
    ], suite="zelie")

H.E("zelie", type="parler", objectif="Répondez-lui", qui="zelie", dialogue="zelie", auto=True, distance=1200, lumiere=8,
    presents=dict(present_z, lueur={"a": U(473.6, 345.7, 55), "cache": True}),
    suite=[{"si": ["lumiere_de_zelie.adieu"], "vers": "fin_adieu"}, {"vers": "retour"}])

H.E("retour", type="barque", objectif="Ramenez Zélie au village", ou=U(458.5, 154, 0), rayon=750,
    chemin=[U(x, y, 0) for x, y in [(466, 326), (455, 308), (449, 289), (446, 260), (447, 240), (452, 222), (457, 200), (461, 171)]],
    presents={"alcide": {"bord": [30, -18, -24], "cap": 180, "anim": ASSIS}, "zelie": B_ZEL},
    entree=[
     Dit(2.0, "Ma lanterne... tu la tiens droite, hein ? Sinon il ne me verra pas.", 5.0, qui="zelie", jeu="inquiète, douce", tts="Anxious gentle fretting, frail."),
     Dit(16.0, "Elle a la même lanterne depuis l'ouragan. La même.", 4.5, qui="alcide", jeu="à voix basse, pour vous", tts="Low confiding voice, heavy."),
     Dit(34.0, "Dodo, l'enfant do... La lune est dans l'eau...", 6.0, qui="zelie", voix="berceuse", jeu="chantonne, très faible", tts="Humming and half singing a lullaby, very weak and trembling.")],
    suite=[{"si": ["lumiere_de_zelie.theo"], "vers": "fin_theo"}, {"vers": "fin_verite"}])

QUAI = {"alcide": {"a": U(459.2, 145.0, 60), "cap": -90, "anim": "idle_neutral_01"}, "zelie": {"a": U(460.6, 145.4, 60), "cap": -90, "anim": "idle_neutral_02"},
        "lanterne": {"a": U(461.3, 146.0, 60)}, "pirogue": {"a": U(468, 165, -200)}}
def fin_plans(repliques):
    return [
     {"duree": 9, "de": U(470, 160, 260), "vers": U(466, 156, 200), "regarde": ["zelie", 0, 0, 100], "champ": 34, "lumiere": 3, "actions": [repliques[0]]},
     {"duree": 8, "de": ["zelie", 190, -90, 160], "vers": ["zelie", 150, -70, 158], "regarde": ["zelie", 0, 20, 145], "champ": 30, "flou": 2.2, "fondu": True, "lumiere": 6, "actions": [repliques[1]]},
     {"duree": 10, "de": U(452, 136, 500), "vers": U(440, 125, 1100), "regarde": U(462, 156, 100), "regarde_fin": U(470, 230, 100), "champ": 50, "fondu": True, "actions": [repliques[2]]},
    ]
H.E("fin_verite", type="cinema", nom="fin_verite", cacher_joueur=True, moment="aube", presents=QUAI,
    plans=fin_plans([
      Dit(2.0, "Tu viendras dimanche, Alcide. Tous les dimanches. Tu me diras où il est, et tu iras le chercher.", 6.0, qui="zelie", jeu="lucide, apaisée", tts="Clear-headed, quiet, hard, giving a sentence."),
      Dit(1.0, "Oui, Mam. Dimanche. Et tous les autres.", 4.0, qui="alcide", jeu="retient ses larmes", tts="Holding back tears, low and slow."),
      Dit(2.0, "Au matin, il était encore sur sa galerie, comme un chien qu'on n'a pas fait entrer.", 5.5, jeu="apaisé", tts="Quiet, grave, slow.")]),
    suite="fini_verite")
H.E("fin_theo", type="cinema", nom="fin_theo", cacher_joueur=True, moment="aube", presents=QUAI,
    plans=fin_plans([
      Dit(2.0, "Tu dormiras, mon Théo ? Demain je te ferai des beignets.", 5.0, qui="zelie", jeu="heureuse", tts="Radiant and happy, frail voice."),
      Dit(1.0, "Va, va. Je la garde. Je lui dirai que tu dors.", 4.5, qui="alcide", jeu="doux, lourd de ce qu'il tait", tts="Gentle and heavy with what he does not say."),
      Dit(2.0, "Elle dormit jusqu'à midi. Alcide resta sur la galerie, avec le sac qu'il n'a jamais su jeter.", 6.0, jeu="doux-amer", tts="Bittersweet, slow.")]),
    suite="fini_theo")
H.E("fin_adieu", type="cinema", nom="fin_adieu", cacher_joueur=True, presents=dict(present_z, lueur={"a": U(473.6, 345.7, 55), "cache": True}),
    plans=[
     {"duree": 9, "de": ["zelie", 230, -100, 140], "vers": ["zelie", 170, -75, 130], "regarde": ["zelie", 0, 0, 100], "champ": 30, "flou": 2.0, "lumiere": 8,
      "actions": [Dit(1.0, "Alors bonne nuit, mon petit. Couvre-toi, il fait frais sur l'eau.", 6.0, qui="zelie", jeu="adieu paisible", tts="Saying goodbye forever, peaceful, very tender and frail.")]},
     {"duree": 10, "de": ["zelie", 500, 200, 220], "vers": ["zelie", 800, 330, 420], "regarde": ["zelie", 0, 0, 70], "champ": 40, "fondu": True,
      "actions": [A(2.0, "lanterne", montre=False), Dit(3.0, "Elle souffla la lanterne. Alcide ne dit rien. Il ramera avec ça jusqu'à la fin.", 6.5, jeu="lent, très doux", tts="Very slow and soft, the end of a tale.")]},
    ], suite="fini_adieu")

H.E("fini_verite", type="fin", titre="Dimanche", texte="Zélie sait comment son fils est mort, et par qui. Elle a décidé qu'Alcide vivrait avec, tout près d'elle.", fin="verite")
H.E("fini_theo", type="fin", titre="Des beignets pour Théo", texte="Zélie a retrouvé son fils pour une nuit. Alcide a gardé son secret, encore.", fin="theo")
H.E("fini_adieu", type="fin", titre="La lanterne soufflée", texte="Zélie a dit au revoir à son fils. Alcide, lui, n'a rien dit du tout.", fin="adieu")

H.D("alcide",
 a=N([L("alcide", "Tu la vois, là-bas ? Elle marche sur l'eau, mais elle a pas de pieds.", "mefiant", "chuchoté, grave", "montre_du_doigt", "Grave whisper, slow, uneasy.")],
     choix=[("C'est quoi, cette lumière ?", "fifollet"), ("Un pêcheur, sûrement.", "pecheur")]),
 pecheur=N([L("alcide", "Un pêcheur, il pêche. Il promène pas sa lampe en rond jusqu'au matin, mais non.", "bougon", "agacé", "secoue_la_tete", "Grumpy and scornful, gravelly drawl.")], vers="viens"),
 fifollet=N([L("alcide", "Les vieux disent fifollet. Une âme qui trouve pas sa porte. Elle t'appelle, tu suis, et l'eau te prend.", "trouble", "conte de veillée", "", "Telling an old legend, very low, slow, ominous.")], vers="viens"),
 viens=N([L("alcide", "Moi j'y vais. Mais pas tout seul. Tu viens ?", "emu", "il demande, et ça lui coûte", "", "Asking for help, which costs him; quiet.")],
     choix=[("Allons-y.", "monte"), ("Pourquoi pas tout seul ?", "pourquoi")]),
 pourquoi=N([L("alcide", "Parce que la dernière fois que je suis sorti la nuit sur ce bayou, on était deux, et je suis rentré avec le sac.", "triste", "il regarde l'eau", "detourne_le_regard", "Heavy with an old guilt, very slow, voice low and rough.")], vers="monte"),
 monte=N([L("alcide", "Alors prends la rame. Et quoi qu'elle te dise, cette lumière, tu lui réponds pas.", "presse", "ferme", "hoche_la_tete", "Firm, urgent, gravelly.")]))

H.D("zelie",
 a=N([L("zelie", "Te voilà enfin. Approche, que je te voie... C'est toi qui rames, Théo ?", "emu", "espoir fragile", "", "Fragile rising hope, trembling and breathy.")],
     choix=[("Oui, maman. C'est moi.", "theo"), ("Non, madame. Je ne suis pas Théo.", "non"), ("Alcide... dites-lui.", "alcide")]),
 non=N([L("zelie", "Pas Théo ? Alors où il est, mon garçon ? Il est tard.", "trouble", "la peur monte", "", "Rising confusion and fear, frail.")],
     choix=[("Alcide le sait, je crois.", "alcide"), ("Il dort déjà, à la maison. Rentrez.", "theo")]),
 alcide=N([L("alcide", "Mam Zélie... c'est pas la tempête qui l'a pris. On passait de la poudre pour les gens de La Place. La pirogue a tourné.", "emu", "aveu arraché", "", "Forcing out a confession, hoarse, broken, very slow."),
           L("alcide", "Il s'accrochait au bord. Y avait de la place pour lui ou pour les sacs. J'ai choisi les sacs.", "triste", "en larmes", "", "Crying, voice cracking, barely audible."),
           L("zelie", "... Trente ans que tu m'apportes du poisson le vendredi. C'était donc ça. Assieds-toi, Alcide. Rame. Je réfléchis à toi.", "mefiant", "lucide tout à coup, glaciale", "", "Suddenly completely lucid and cold, very slow, frail but implacable.")],
     retenir=["lumiere_de_zelie.verite"]),
 theo=N([L("zelie", "Je savais que tu reviendrais. Tu rentres avec moi, ce soir ?", "chaleureux", "bonheur", "", "Overwhelming quiet joy, trembling.")],
     choix=[("Je rentre avec toi.", "rentre"), ("Je ne peux pas rester, maman. Mais je vais bien. Tu peux dormir.", "adieu")]),
 rentre=N([L("alcide", "... Mens-lui. Mens-lui bien. Moi, ça fait trente ans que j'essaie.", "trouble", "à votre oreille", "", "Whispering in your ear, troubled.")], retenir=["lumiere_de_zelie.theo"]),
 adieu=N([L("zelie", "Tu vas bien... C'est tout ce que je voulais savoir. Tout.", "emu", "soulagement, larmes douces", "", "Huge relief, soft tears, almost a whisper.")], retenir=["lumiere_de_zelie.adieu"]))

H.ecrit("lumiere_de_zelie", titre="La lumière de Zélie", ordre=3,
    resume="Trois nuits qu'une lumière passe devant chez Alcide. Il veut aller voir, et surtout pas seul. Il a une raison.",
    niveau="bayou", duree="9 à 11 minutes", genres=["roman noir", "barque de nuit", "frisson"], debut="ouverture",
    depart={"a": [45600, -14150, 120], "cap": -20},
    decouverte={"a": PONTON, "rayon": 650, "invite": "F  Un vieux pêcheur fixe le noir",
                "presents": {"alcide": {"a": PONTON, "cap": -60, "anim": "idle_neutral_02"}}},
    masquer_rencontres=["peche", "lucioles"],
    noms={"alcide": "Alcide", "zelie": "Zélie", "narrateur": ""},
    voix_off={"voix": "Narrateur : voix basse, posée.", "voix_en": OFF[0], "graine": OFF[1]},
    acteurs=acteurs)
