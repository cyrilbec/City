# « Course de corbillards » : Vieux Carré. Conduite, course, poursuite, et un mort qui cogne.
import sys
sys.path.insert(0, r"C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/h")
from commun import *
from chemin import chemin
H = Histoire()
NORD, SUD, EST, OUEST = -90, 90, 0, 180
P = lambda x, y, z=0: U(x, y, z)
T = lambda pts: [[round(x*100), round(-y*100), 20] for x, y in pts]

aller = chemin([(-235, 104), (-157, 104), (-157, -112), (166, -112), (382, -112), (382, -295)])
retour = chemin([(382, -295), (382, -329), (-49, -329)])

HYA = ("A sixty year old Creole man from New Orleans speaking French with a warm thick Louisiana accent. Gravelly baritone, salesman's cheer over tiredness, rolls his words.", 601)
ONE = ("A forty year old man from New Orleans speaking French with a Louisiana accent. Nasal tenor male voice, fast, mocking, venomous.", 602)
LEM = ("A fifty-five year old man, former surgeon, speaking French with a refined old New Orleans accent. Quiet, precise, cold low male voice, never hurried.", 603)
ELP = ("A thirty-five year old man from New Orleans speaking French with a Louisiana accent. Hoarse, breathless, terrified male voice, whispering from a closed box.", 604)
OFF = ("A fifty year old storyteller, speaking French with a soft New Orleans accent. Low, calm, intimate male voice, close to the microphone, unhurried.", 7)

FOURGON = "/Game/Ville/Modules/SM_car_van"
def corbillard(phares=True):
    p = [{"mesh": FOURGON, "rot": [0, -90, 0]}, {"mesh": FOURGON + "__verre", "rot": [0, -90, 0]}]
    if phares:
        p += [{"genre_piece": "lampe", "p": [290, -60, 85], "candelas": 25, "rayon": 700, "couleur": [1.0, 0.86, 0.62]},
              {"genre_piece": "lampe", "p": [290, 60, 85], "candelas": 25, "rayon": 700, "couleur": [1.0, 0.86, 0.62]}]
    return {"genre": "decor", "pieces": p}

acteurs = {
 "hyacinthe": personne("Male_Adult_08", "M", "Hyacinthe Delacroix", "Croque-mort bonhomme : baryton râpeux, bagou de vendeur.", *HYA),
 "onesime": personne("Male_Adult_10", "M", "Onésime Batiste", "Rival : ténor nasillard, rapide, venimeux.", *ONE),
 "lemaire": personne("Business_Male_02", "M", "Dr Auguste Lemaire", "Chirurgien radié : voix basse, précise, froide.", *LEM),
 "elphege": personne("Male_Adult_11", "M", "Elphège", "Le mort : voix rauque, essoufflée, derrière le couvercle.", *ELP),
 "corbillard": corbillard(), "corbillard_rival": corbillard(),
 "cercueil": {"genre": "decor", "nom": "La boîte", "pieces": [
    {"forme": "Cube", "taille": [198, 62, 34], "p": [0, 0, 36], "couleur": [0.09, 0.05, 0.025]},
    {"forme": "Cube", "taille": [204, 68, 8], "p": [0, 0, 57], "couleur": [0.12, 0.066, 0.032]},
    {"forme": "Cube", "taille": [110, 8, 1], "p": [10, 0, 62], "couleur": [0.45, 0.33, 0.12]},
    {"forme": "Cube", "taille": [8, 34, 1], "p": [38, 0, 62], "couleur": [0.45, 0.33, 0.12]},
    {"forme": "Cube", "taille": [12, 56, 20], "p": [-70, 0, 10], "couleur": [0.02, 0.02, 0.02]},
    {"forme": "Cube", "taille": [12, 56, 20], "p": [70, 0, 10], "couleur": [0.02, 0.02, 0.02]}]},
}

D0 = (-238.0, 104.0)
DEVANT = {"corbillard": {"a": P(*D0), "cap": EST}, "corbillard_rival": {"a": P(-225.5, 104.2), "cap": EST},
          "cercueil": {"a": P(-232.5, 108.4, 16), "cap": EST}}
CAR_NOIR = {"mesh": FOURGON, "teinte": [0.012, 0.012, 0.014]}
CAR_ROUGE = {"mesh": FOURGON, "teinte": [0.22, 0.015, 0.02]}

H.E("ouverture", type="cinema", nom="ouverture", titre="Course de corbillards", sous_titre="Une histoire du Vieux Carré", duree_titre=5.5,
    moment="nuit", cacher_joueur=True, joueur=P(-236, 108.6, 16), cap=EST,
    presents=dict(DEVANT, hyacinthe={"a": P(-234.6, 108.6, 16), "cap": EST, "anim": "gestic_talk_relaxed_02"},
                  onesime={"a": P(-230.2, 108.6, 16), "cap": OUEST, "anim": "gestic_talk_excited_01"}),
    plans=[
     {"duree": 9, "de": P(-214, 103, 520), "vers": P(-219, 104, 340), "regarde": P(-234, 106.5, 100), "champ": 50, "champ_fin": 42,
      "actions": [Dit(1.5, "À La Nouvelle-Orléans, un mort sans famille appartient au premier qui arrive. Le docteur Lemaire les paie quatre cents dollars. Sans questions.", 7.0, jeu="voix de conteur, sèche", tts="Dry storyteller.")]},
     {"duree": 6.5, "de": P(-233.4, 105.6, 170), "vers": P(-233.0, 106.0, 165), "regarde": ["onesime", 0, 0, 150], "champ": 34, "flou": 2.2, "fondu": True, "lumiere": 5,
      "actions": [Dit(0.8, "Il est à moi, Delacroix ! J'avais mis le drap dessus avant que tu te gares !", 4.6, qui="onesime", jeu="criard, vindicatif", tts="Shrill and vindictive.")]},
     {"duree": 6.5, "de": P(-231.6, 105.8, 170), "vers": P(-231.9, 106.2, 165), "regarde": ["hyacinthe", 0, 0, 152], "champ": 34, "flou": 2.2, "fondu": True, "lumiere": 5,
      "actions": [Dit(0.6, "Un drap n'est pas un titre de propriété, mon garçon. Le premier chez le docteur l'emporte.", 5.0, qui="hyacinthe", jeu="bonhomme et menaçant", tts="Jovial and threatening.")]},
    ], suite="accord")

H.E("accord", type="parler", base="ouverture", objectif="Parlez à Hyacinthe", qui="hyacinthe", dialogue="accord", auto=True, distance=700, lumiere=6,
    entree=[A(0.0, "hyacinthe", regarde="joueur")], suite="depart")

H.E("depart", type="cinema", nom="depart", cacher_joueur=True,
    presents={"corbillard": {"a": P(*D0), "cap": EST}, "corbillard_rival": {"a": P(-225.5, 104.2), "cap": EST},
              "hyacinthe": {"a": P(-236, 109.0, 16), "cap": SUD, "anim": "idle_neutral_01"}, "onesime": {"a": P(-224, 108.6, 16), "cap": SUD, "anim": "idle_neutral_02"}},
    plans=[{"duree": 5, "de": P(-243, 106.6, 140), "vers": P(-242, 105.8, 190), "regarde": P(-225, 104, 110), "champ": 55,
            "actions": [{"t": 0.3, "son": "/Game/Sons/voiture_moteur_0", "a": "corbillard_rival", "volume": 1.2, "portee": 4000},
                        Dit(0.8, "La boîte est dans ton coffre. Roule, et ne la casse pas : il paie moins pour les abîmés.", 4.2, qui="hyacinthe", jeu="pressé", tts="Urgent.")]}],
    suite="course")

H.E("course", type="conduire", objectif="Arrivez chez le docteur Lemaire avant Onésime", presents={},
    depart=T([D0])[0] + [0], route=T([(-157, 104), (-157, -112), (166, -112), (382, -112), (382, -293)]), pilote=T(aller), rayon=900,
    vehicule=CAR_NOIR,
    rival={"depart": T([(-225.5, 104.2)])[0] + [0], "chemin": T(aller), "vitesse": 1150, "retard": 3.1, "vehicule": CAR_ROUGE},
    passages=[
      {"i": 1, "actions": [{"son": "/Game/Sons/caisses_posees_1", "volume": 1.6, "portee": 3000},
                           {"dit": "Au deuxième virage, derrière vous, quelque chose cogne contre le couvercle.", "duree": 4.0, "jeu_tts": "Low, chilling."}]},
      {"i": 2, "actions": [{"son": "/Game/Sons/caisses_posees_1", "volume": 1.8, "portee": 3000},
                           {"qui": "elphege", "dit": "Hé... Hé ! Il fait noir. Qui conduit ?", "duree": 3.5, "jeu_tts": "Muffled, hoarse, waking up terrified."}]},
      {"i": 3, "actions": [{"qui": "elphege", "dit": "Ne vous arrêtez pas. Surtout pas ici. Et surtout pas chez Lemaire !", "duree": 4.5, "jeu_tts": "Desperate whisper."}]}],
    suite=[{"issue": "perdu", "vers": "perdu"}, {"vers": "cercueil"}])

# porte du docteur : trottoir est d'Ursulines
PORTE = {"corbillard": {"a": P(382, -293), "cap": SUD}, "cercueil": {"a": P(386.6, -292.5, 16), "cap": SUD},
         "lemaire": {"a": P(386.9, -296.0, 16), "cap": NORD, "anim": "idle_neutral_02"}}

H.E("perdu", type="cinema", nom="perdu", cacher_joueur=True, joueur=P(385.9, -290.0, 16), cap=SUD,
    presents=dict(PORTE, corbillard_rival={"a": P(382, -301.5), "cap": SUD}, onesime={"a": P(386.0, -297.2, 16), "cap": NORD, "anim": "gestic_talk_excited_01"}),
    plans=[{"duree": 8, "de": P(380.5, -288, 190), "vers": P(381.5, -289, 180), "regarde": ["onesime", 0, 0, 140], "champ": 45, "lumiere": 5,
            "actions": [Dit(0.8, "Arrivé premier ! ... Il cogne, le tien. Lemaire ne prend pas la marchandise qui cause. Garde-le, va.", 6.5, qui="onesime", jeu="triomphant puis dégoûté", tts="Triumphant, then disgusted.")],
            }], suite="cercueil")

H.E("cercueil", type="parler", objectif="La boîte parle. Répondez-lui", qui="cercueil", dialogue="cercueil", auto=True, distance=800, lumiere=6, moment="nuit",
    invite="F  Se pencher sur la boîte", entree=[{"joueur": P(385.9, -290.4, 16), "cap": SUD}],
    presents=dict(PORTE, lemaire={"a": P(386.9, -298.5, 16), "cap": NORD, "anim": "idle_neutral_02"}),
    suite=[{"si": ["corbillard.ferry"], "vers": "fuite_cine"}, {"vers": "fin_docteur"}])

H.E("fin_docteur", type="cinema", nom="fin_docteur", cacher_joueur=True, presents=dict(PORTE),
    plans=[
     {"duree": 8, "de": P(381, -291, 170), "vers": P(382.5, -293, 165), "regarde": ["lemaire", 0, 0, 148], "champ": 36, "flou": 2.0, "lumiere": 4,
      "actions": [A(0.3, "lemaire", regarde="corbillard"),
                  Dit(1.0, "Quatre cents. Frais, à ce que j'entends. Très frais. Posez-le sur la table, et fermez la porte en sortant.", 6.5, qui="lemaire", jeu="calme, précis, glaçant", tts="Calm, precise, chilling.")]},
     {"duree": 9, "de": P(381, -287, 300), "vers": P(379, -283, 520), "regarde": P(386.6, -293, 120), "champ": 46, "fondu": True,
      "actions": [{"t": 1.0, "son": "/Game/Sons/caisses_posees_1", "a": "cercueil", "volume": 1.5, "portee": 3000},
                  {"t": 3.0, "son": "/Game/Sons/caisses_posees_1", "a": "cercueil", "volume": 0.6, "portee": 3000},
                  Dit(4.0, "Vous avez compté les billets dans la voiture. Deux fois. Pour ne pas entendre.", 4.8, jeu="très bas", tts="Very low and slow.")]},
    ], suite="fini_docteur")

H.E("fuite_cine", type="cinema", nom="fuite", cacher_joueur=True, presents=dict(PORTE, elphege={"a": P(385.8, -293.4, 16), "cap": NORD, "anim": "idle_look_around_02"},
                                                                                  onesime={"a": P(381.4, -283.0), "cap": SUD, "anim": "gestic_talk_excited_01"},
                                                                                  corbillard_rival={"a": P(382, -281), "cap": SUD}),
    plans=[
     {"duree": 6.5, "de": ["elphege", 130, -110, 160], "vers": ["elphege", 110, -90, 158], "regarde": ["elphege", 0, 0, 150], "champ": 34, "flou": 2.2, "lumiere": 5,
      "actions": [Dit(0.6, "Je dois onze mille dollars à Arceneaux. Mort, je ne dois plus rien. Le bac de nuit, et vous ne m'avez jamais vu.", 5.6, qui="elphege", jeu="haletant, vite", tts="Breathless, fast.")]},
     {"duree": 6.0, "de": P(384.6, -289.6, 175), "vers": P(384.2, -289.0, 170), "regarde": ["onesime", 0, 0, 140], "champ": 40, "fondu": True,
      "actions": [Dit(0.6, "Eh ! Ton mort se promène ! Arceneaux paie mieux que le docteur pour celui-là !", 4.8, qui="onesime", jeu="hurlé de joie mauvaise", tts="Yelling with vicious glee.")]},
    ], suite="fuite")

H.E("fuite", type="conduire", objectif="Semez Onésime jusqu'à l'embarcadère", presents={},
    depart=[38200, 29400, 20, 90], route=T([(382, -329), (170, -329), (-49, -329)]), pilote=T([(382, -294)] + retour[1:]), rayon=1000,
    vehicule=CAR_NOIR,
    rival={"depart": T([(382, -283)])[0] + [90], "chemin": T([(382, -283)] + retour[1:]), "vitesse": 1250, "retard": 3.4, "vehicule": CAR_ROUGE},
    passages=[{"i": 0, "actions": [{"qui": "elphege", "dit": "Il est derrière ! Plus vite, pour l'amour du Ciel !", "duree": 3.0, "jeu_tts": "Panicked."}]}],
    suite=[{"issue": "perdu", "vers": "fin_repris"}, {"vers": "fin_ferry"}])

QUAI = {"corbillard": {"a": P(-49, -329), "cap": OUEST}, "elphege": {"a": P(-52.5, -333.2, 16), "cap": NORD, "anim": "idle_neutral_02"}}

H.E("fin_ferry", type="cinema", nom="fin_ferry", cacher_joueur=True, presents=QUAI,
    plans=[
     {"duree": 8, "de": P(-55.5, -328.6, 175), "vers": P(-55, -329.4, 170), "regarde": ["elphege", 0, 0, 148], "champ": 38, "flou": 2.2, "lumiere": 5,
      "actions": [A(0.2, "elphege", regarde="corbillard"),
                  Dit(0.8, "Tenez. C'est l'alliance de ma femme. Ne lui dites pas que je respire : elle vient de toucher mon assurance.", 6.6, qui="elphege", jeu="honteux, pressé", tts="Ashamed, hurried.")]},
     {"duree": 9, "de": P(-40, -320, 420), "vers": P(-30, -312, 800), "regarde": P(-55, -336, 100), "champ": 50, "fondu": True,
      "actions": [A(0.0, "elphege", va=[P(-60, -340, 16)], vitesse=130),
                  Dit(2.0, "Le bac est parti à deux heures. À l'aube, on a enterré une boîte pleine de sacs de sable. Sa veuve a beaucoup pleuré.", 6.5, jeu="ironie amère", tts="Bitter irony, slow.")]},
    ], suite="fini_ferry")

H.E("fin_repris", type="cinema", nom="fin_repris", cacher_joueur=True,
    presents=dict(QUAI, corbillard_rival={"a": P(-41, -329), "cap": OUEST}, onesime={"a": P(-51.0, -332.4, 16), "cap": OUEST, "anim": "gestic_talk_excited_01"}),
    plans=[
     {"duree": 8, "de": P(-48, -327.4, 180), "vers": P(-48.6, -328.2, 175), "regarde": ["onesime", 0, 0, 145], "champ": 40, "lumiere": 4,
      "actions": [Dit(0.8, "Monte, Elphège. Monsieur Arceneaux t'attend au bayou. Il dit que ses bêtes n'ont pas mangé.", 5.6, qui="onesime", jeu="doux, cruel", tts="Soft and cruel."),
                  Dit(6.6, "Non... non, pas le bayou. Pas le bayou !", 3.0, qui="elphege", jeu="brisé", tts="Broken, pleading.")]},
     {"duree": 8, "de": P(-30, -329, 260), "vers": P(-20, -329, 500), "regarde": P(-55, -330, 100), "champ": 42, "fondu": True,
      "actions": [Dit(1.0, "Cette fois, on n'a même pas acheté de cercueil.", 4.0, jeu="très bas, long silence avant", tts="Very low.")]},
    ], suite="fini_repris")

H.E("fini_docteur", type="fin", titre="Quatre cents dollars", texte="Hyacinthe dit que tu as le métier dans le sang. Il a déjà un autre client pour jeudi.", fin="docteur")
H.E("fini_ferry", type="fin", titre="Le mort de deux heures", texte="Elphège est vivant quelque part. Sa veuve est riche, Arceneaux se croit volé par la mort, et Hyacinthe te réclame quatre cents dollars.", fin="ferry")
H.E("fini_repris", type="fin", titre="Les bêtes n'avaient pas mangé", texte="Onésime roule en voiture neuve depuis. Tu changes de trottoir quand tu la vois.", fin="repris")

H.D("accord",
 a=N([L("hyacinthe", "{nom} ! Tu me dois deux mois de loyer, et moi je dois un mort au docteur. Voilà qui s'arrange, non ?", "amuse", "bonhomme, piège refermé", "", "Cheerful, the trap closing."),
      L("hyacinthe", "Il est tombé raide devant le bar de la rue Dauphine. Pas un parent, pas un sou. Une bénédiction.", "neutre", "boniment de vendeur", "", "Salesman patter.")],
      [("Et si sa famille le cherche ?", "famille"), ("Combien pour moi ?", "combien")]),
 famille=N([L("hyacinthe", "Alors elle cherchera. On cherche beaucoup, dans cette ville. Prends le volant.", "bougon", "la voix se ferme", "", "The voice closes, hard.")]),
 combien=N([L("hyacinthe", "Ton loyer effacé et cinquante dollars. Si tu arrives devant lui. Sinon tu dois le loyer et la boîte.", "amuse", "ravi d'énoncer les conditions", "sourit", "Delighted to state the terms.")]))
H.D("cercueil",
 a=N([L("elphege", "Ouvrez... merci. Merci. Je m'appelle Elphège. Je ne suis pas mort, c'est tout le problème : il fallait que je le sois.", "trouble", "essoufflé, à voix basse", "", "Breathless whisper."),
      L("lemaire", "Faites-le taire et faites-le entrer. J'ai payé pour un corps, peu m'importe son humeur.", "neutre", "du seuil, froid", "", "From the doorway, icy."),
      L("elphege", "Le bac de nuit part à deux heures. Je vous en supplie. Je vous en supplie !", "triste", "la voix se brise", "", "The voice breaks, begging.")],
      [("Rentrez dans la boîte. Je vous emmène au bac.", "ferry"), ("Désolé{e|}. J'ai des dettes, moi aussi.", "docteur")]),
 ferry=N([L("elphege", "Dieu vous bénisse. ... Attendez. La fourgonnette rouge. C'est lui ?", "trouble", "soulagement puis peur", "", "Relief, then fear.")], retenir=["corbillard.ferry"]),
 docteur=N([L("elphege", "Non. Regardez-moi. Regardez-moi au moins !", "agace", "cri rauque", "", "Hoarse scream."),
            L("lemaire", "Très bien. Merci. Les bruits cessent vite, chez moi.", "neutre", "poli", "", "Polite, unbothered.")], retenir=["corbillard.docteur"]))

H.ecrit("corbillards",
    titre="Course de corbillards",
    resume="Deux croque-morts se disputent les morts sans famille qu'un chirurgien radié leur achète. Vous conduisez. Au deuxième virage, votre mort cogne.",
    niveau="ville", duree="8 à 10 minutes", genres=["course", "poursuite", "humour noir"], ordre=8, debut="ouverture",
    depart={"a": P(-240, 108.6, 16), "cap": EST},
    decouverte={"a": P(-236, 108.6, 16), "rayon": 600, "invite": "F  Deux corbillards et une dispute", "presents": {}},
    noms={"hyacinthe": "Hyacinthe Delacroix", "onesime": "Onésime Batiste", "lemaire": "Dr Lemaire", "elphege": "Elphège", "cercueil": "La boîte"},
    acteurs=acteurs, voix_off={"voix_en": OFF[0], "graine": OFF[1], "voix": "Conteur : grave, lent, près du micro."})
