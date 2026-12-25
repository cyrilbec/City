# « Course de corbillards », version longue : 5 actes. Part de la version courte (histoire.py) et l'étend.
import copy
import json
from pathlib import Path

S = Path("C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/vccourse")
h = json.loads((S / "course_corbillards/histoire.json").read_text(encoding="utf-8"))
ancien = copy.deepcopy(h["etapes"])
P = "course_corbillards."
DUR = "/Game/Histoires/Dur/"  # images dures (agent des images) : un maillage absent est invisible


# ------------------------------------------------------------------ outils d'écriture
def D(qui, texte, jeu, tts, duree, t=0.5):
    """réplique dite pendant un plan ou une course"""
    return dict(t=t, qui=qui, dit=texte, duree=duree, jeu=jeu, jeu_tts=tts)


def L(qui, texte, emotion, jeu, tts):
    """ligne de dialogue"""
    return dict(qui=qui, texte=texte, emotion=emotion, jeu=jeu, jeu_tts=tts)


def C(texte, vers):
    return dict(texte=texte, vers=vers)


def N(lignes, choix=None, retenir=None, temps=None, sinon=None):
    n = {"lignes": lignes}
    if choix:
        n["choix"] = choix
    if retenir:
        n["retenir"] = [P + r for r in retenir]
    if temps:
        n["temps"], n["sinon"] = temps, sinon
    return n


def Pl(duree, de, regarde, champ, actions=(), **k):
    return dict(duree=duree, de=de, regarde=regarde, champ=champ, actions=list(actions), **k)


def Cine(nom, presents, plans, suite, **k):
    return dict(type="cinema", nom=nom, cacher_joueur=True, presents=presents, plans=plans, suite=suite, **k)


def son(chemin, a, t, volume=1.0, portee=2500):
    return {"t": t, "son": "/Game/Sons/" + chemin, "a": a, "volume": volume, "portee": portee}


def A(a, cap=0, **k):
    return dict(a=a, cap=cap, **k)


def cube(taille, p, couleur, forme="Cube"):
    return dict(forme=forme, taille=taille, p=p, couleur=couleur)


def dur(nom, lampe, candelas, couleur):
    return {"genre": "decor", "nom": nom, "pieces": [{"mesh": DUR + nom}, {"genre_piece": "lampe", "p": lampe, "candelas": candelas, "rayon": 450, "couleur": couleur}]}


def si(*s):
    return [P + x for x in s]


# ------------------------------------------------------------------ nouveaux personnages et décors
h["duree"] = "30 minutes"
h["resume"] = ("Un mort sans famille appartient au premier qui arrive. Vous conduisez le corbillard d'un homme à qui vous devez deux mois de loyer. "
               "Au deuxième virage, le mort cogne. Cinq actes, aucune bonne réponse, cinq fins.")
h["genres"] = ["roman noir", "course", "filature", "infiltration", "horreur"]
h["actes"] = [
    {"debut": "ouverture", "n": 1, "titre": "Le premier arrivé", "sous_titre": "Un mort sans famille"},
    {"debut": "reveil", "n": 2, "titre": "La veillée d'Elphège", "sous_titre": "Pleurs à la demi-heure"},
    {"debut": "filature", "n": 3, "titre": "L'encre violette", "sous_titre": "Ce que le docteur écrit"},
    {"debut": "cafe", "n": 4, "titre": "Sans famille", "sous_titre": "Le café du propriétaire"},
    {"debut": "quai", "n": 5, "titre": "Un corps avant le jour", "sous_titre": "Choisissez"},
]
h["noms"].update({"toussine": "Mère Toussine", "clothilde": "Clothilde", "solange": "Solange", "aimable": "Aimable"})
act = h["acteurs"]


def personne(corps, sexe, nom, voix, voix_en, graine):
    return dict(genre="personne", corps=corps, sexe=sexe, nom=nom, voix=voix, voix_en=voix_en, graine=graine)


act["toussine"] = personne("Female_Adult_10", "F", "Mère Toussine", "Pleureuse à gages : vieille voix de fumeuse, tendre et sordide.",
                           "A seventy year old Creole woman from New Orleans speaking French. Old smoker's cracked alto, sweet grandmother tone over something hard.", 605)
act["clothilde"] = personne("Female_Adult_09", "F", "Clothilde", "La veuve : voix douce, posée, comptable.",
                            "A thirty year old woman from New Orleans speaking French with a Louisiana accent. Soft, composed, cool female voice, precise diction.", 606)
act["solange"] = personne("Female_Adult_14", "F", "Solange", "La chanteuse : voix pâteuse, droguée.",
                          "A young adult woman speaking French with a Louisiana accent. Weak, slurred, drugged female voice, barely above a whisper.", 607)
act["aimable"] = personne("Construction_Male_01", "M", "Aimable", "L'aide du docteur : lent et doux.",
                          "A forty year old very large man speaking French. Extremely deep, slow, gentle male voice.", 608)

BOIS = [0.09, 0.05, 0.025]
NOIRCI = [0.02, 0.02, 0.02]
OR = [0.35, 0.25, 0.08]
act["bier"] = {"genre": "decor", "nom": "Le cercueil de la veillée", "pieces": [
    cube([190, 12, 60], [0, -55, 30], NOIRCI), cube([198, 64, 34], [0, 0, 78], BOIS), cube([204, 70, 8], [0, 0, 99], [0.12, 0.066, 0.032]),
    cube([12, 56, 62], [-70, 0, 31], NOIRCI), cube([12, 56, 62], [70, 0, 31], NOIRCI),
    {"genre_piece": "lampe", "p": [-125, 0, 125], "candelas": 7, "rayon": 420, "couleur": [1.0, 0.6, 0.25]},
    {"genre_piece": "lampe", "p": [125, 0, 125], "candelas": 7, "rayon": 420, "couleur": [1.0, 0.6, 0.25]}]}
act["elphege_boite"] = dur("SM_elphege_cercueil", [60, -40, 130], 10, [0.85, 0.9, 1.0])
act["couvercle"] = dur("SM_couvercle_griffe", [0, -80, 150], 10, [1.0, 0.8, 0.6])
act["main"] = dur("SM_main_cercueil", [30, -70, 120], 10, [1.0, 0.7, 0.45])
act["table"] = dur("SM_table_drap", [0, 0, 220], 30, [0.8, 0.9, 1.0])
act["bocaux"] = dur("SM_bocaux", [90, 0, 200], 9, [0.75, 0.95, 0.7])
act["chaussures"] = dur("SM_chaussures", [0, -60, 140], 7, [1.0, 0.75, 0.5])
act["table_close"] = {"genre": "decor", "nom": "La table", "pieces": [cube([190, 80, 8], [0, 0, 80], [0.25, 0.27, 0.28]), cube([10, 10, 76], [-80, -30, 38], NOIRCI), cube([10, 10, 76], [80, 30, 38], NOIRCI),
                      cube([180, 70, 28], [0, 0, 98], [0.55, 0.52, 0.45]), {"genre_piece": "lampe", "p": [0, 0, 220], "candelas": 25, "rayon": 450, "couleur": [0.8, 0.9, 1.0]}]}
act["registre"] = {"genre": "decor", "nom": "Le registre", "pieces": [cube([34, 26, 6], [0, 0, 3], [0.05, 0.01, 0.07]), cube([30, 22, 1], [0, 0, 7], [0.55, 0.52, 0.45])]}
act["cage"] = {"genre": "decor", "nom": "La cage des serins", "pieces": [cube([34, 34, 3], [0, 0, 120], OR), cube([34, 34, 3], [0, 0, 160], OR), cube([9, 6, 7], [0, 0, 134], [0.8, 0.6, 0.02])]
               + [cube([1.5, 1.5, 40], [x, y, 140], OR) for x in (-15, 0, 15) for y in (-15, 15)]}
act["tasses"] = {"genre": "decor", "nom": "Deux tasses", "pieces": [cube([90, 60, 5], [0, 0, 78], BOIS), cube([8, 8, 76], [0, 0, 38], BOIS),
                 cube([9, 9, 10], [-18, 0, 86], [0.7, 0.68, 0.6], "Cylinder"), cube([9, 9, 10], [18, 0, 86], [0.7, 0.68, 0.6], "Cylinder")]}
act["feu"] = {"genre": "decor", "nom": "Le feu", "balance": 6, "pieces": [
    cube([30 + 7 * (i % 4), 30 + 5 * (i % 3), 60 + 25 * (i % 5)], [-110 + 45 * i, 70 - 35 * (i % 4), 30 + 12 * (i % 5)], [1.0, 0.25 + 0.08 * (i % 3), 0.01], "Cone") for i in range(6)]
    + [{"genre_piece": "lampe", "p": [0, 0, 160], "candelas": 160, "rayon": 1200, "couleur": [1.0, 0.45, 0.1]}]}

# ================================================================= ACTE I : le premier arrivé
E = {k: ancien[k] for k in ("ouverture", "accord", "depart", "course")}
E["course"]["suite"] = [{"issue": "perdu", "vers": "porte_rival"}, {"vers": "porte"}]
for cle in ("titre", "sous_titre", "duree_titre"):  # le carton de l'acte I suffit
    E["ouverture"].pop(cle, None)

DEVANT_LEMAIRE = {"corbillard": A([38200, 29300, 0], 90), "cercueil": A([38660, 29250, 16], 90),
                  "lemaire": A([38690, 29600, 16], -90, anim="idle_neutral_02"), "cage": A([38760, 29640, 16])}
E["porte_rival"] = Cine("porte_rival", dict(DEVANT_LEMAIRE, onesime=A([38600, 29720, 16], -90, anim="gestic_talk_excited_01"), corbillard_rival=A([38200, 30150, 0], 90)), [
    Pl(8, [38050, 28800, 190], ["onesime", 0, 0, 140], 45, [D("onesime", "Arrivé premier ! ... Il cogne, le tien. Le docteur n'achète pas ce qui cause. Garde-le, va.", "triomphant puis dégoûté", "Triumphant boast, then a pause, then disgust and dismissal.", 6.5, 0.8)], lumiere=5)],
    "porte", joueur=[38590, 29000, 16], cap=90)

OUVERTE_LEMAIRE = {k: v for k, v in DEVANT_LEMAIRE.items() if k != "cercueil"}
OUVERTE_LEMAIRE.update(elphege_boite=A([38660, 29250, 16], 90, images="dures"), cercueil=A([38660, 29250, 16], 90, images="sobres"), elphege=A([38560, 29350, -900], -90, anim="idle_neutral_01"))
DEBOUT = dict(DEVANT_LEMAIRE, elphege=A([38560, 29350, 16], -90, anim="idle_neutral_01"))
SORT = [{"t": 0.0, "qui": "elphege", "place": [38560, 29350, 16], "cap": -90}]
E["porte"] = Cine("porte", OUVERTE_LEMAIRE, [
    Pl(9, [38300, 29450, 175], ["lemaire", 0, 0, 148], 34, [
        D("lemaire", "Chut. Vous réveillez mes serins. Ils se couchent tôt, les pauvres, et moi je reçois tard.", "tendre, à mi-voix", "Tender, hushed, courteous old man, completely calm.", 6.5, 1.0)], flou=2.0, lumiere=4),
    Pl(6, [38540, 29150, 200], [38660, 29330, 45], 30, [son("caisses_posees_1", "elphege_boite", 0.5, 1.8), son("caisses_posees_3", "elphege_boite", 1.6, 1.4), son("caisses_posees_1", "elphege_boite", 2.6, 2.0),
                                                      D("narrateur", "Lemaire lui avait cousu la bouche avant de fermer. Il en restait la moitié.", "bas, sans complaisance", "Very low, precise, restrained horror.", 4.5, 1.4)],
       lumiere=6, fondu=True, sobre={"noir": True}),
    Pl(8, ["elphege", 100, 25, 168], ["elphege", 0, 0, 158], 24, [
        D("elphege", "Mes lèvres... il m'a cousu les lèvres ! J'ai tiré le fil avec les dents. Regardez ce qu'il fait. Regardez !", "articulé à peine, puis éclate", "Mumbled through painful lips at first, then breaking into horrified clarity.", 7.0, 0.6)] + SORT, flou=2.6, lumiere=9, fondu=True),
    Pl(7, [38820, 29420, 170], ["lemaire", 0, 0, 148], 30, [
        D("lemaire", "Je ferme toujours la bouche avant. Par politesse. Ceux qui se réveillent disent des choses qu'ils regrettent.", "explicatif, aimable", "Gentle explanatory tone, like a kind family doctor, chilling.", 6.5, 0.4)], flou=2.0, lumiere=4),
], "choix_porte", joueur=[38590, 29040, 16], cap=90)

E["choix_porte"] = {"type": "parler", "objectif": "Décidez. Il n'attendra pas", "qui": "elphege", "dialogue": "porte", "auto": True, "distance": 900, "lumiere": 6,
                    "invite": "F  Lui répondre", "presents": DEBOUT,
                    "suite": [{"si": si("ferry"), "vers": "bac_ferme"}, {"vers": "livraison"}]}

h["dialogues"]["porte"] = {"debut": "a", "noeuds": {
    "a": N([L("elphege", "Je ne suis pas mort, et c'est tout le problème : il fallait que je le sois. L'assurance. Ma femme. Le bac de nuit part à deux heures.", "trouble", "essoufflé, en confidence", "Breathless, fast, whispered confession, terrified but cunning."),
            L("lemaire", "J'ai payé pour un corps, peu m'importe son humeur. Vous me le laissez, ou vous me volez.", "neutre", "du seuil, froid", "From the doorway, quiet and icy.")],
           [C("Montez. Je vous vole au docteur.", "ferry"), C("Prenez-le. J'ai des dettes, moi aussi.", "docteur")], temps=14, sinon="rien"),
    "ferry": N([L("elphege", "Dieu vous bénisse. Vous ne le regretterez pas. Enfin... pas tout de suite.", "emu", "soulagement, puis une ombre", "Relief, grateful, then a sly shadow on the last words."),
                L("lemaire", "Alors vous me devez un corps, mon petit. Avant la fin de la semaine. N'importe lequel.", "neutre", "très poli", "Perfectly polite, soft, matter of fact.")], retenir=["ferry", "dette_corps"]),
    "docteur": N([L("elphege", "Non. Regardez-moi. Regardez-moi au moins !", "agace", "cri rauque", "Hoarse desperate scream."),
                  L("lemaire", "Quatre cents. Vous voyez, il est très frais. Merci. Les bruits cessent vite, chez moi.", "neutre", "poli, satisfait", "Polite, faintly pleased, unbothered.")], retenir=["docteur"]),
    "rien": N([L("lemaire", "Qui ne dit mot consent. Aimable, prends la boîte. Et donne ses quatre cents à la jeune personne qui n'a rien vu.", "neutre", "doux, sans hâte", "Soft, unhurried, gently mocking."),
               L("elphege", "Vous n'avez rien dit. Rien. Je vous ai vu{|e}.", "triste", "la voix s'éloigne", "Fading broken voice, quiet accusation.")], retenir=["docteur", "rien_porte"]),
}}

E["bac_ferme"] = Cine("bac_ferme", {"corbillard": A([-4900, 32900, 0], 180), "elphege": A([-5250, 33320, 16], -90, anim="idle_look_around_02")}, [
    Pl(8, [-5600, 32500, 260], ["elphege", 0, 0, 140], 40, [D("elphege", "Deux heures cinq. Le bac est parti. ... Cachez-moi chez vous. Chez votre propriétaire. Il ne montera jamais, lui.", "abattu puis pressant", "Defeated, then urgent and wheedling.", 7.0, 0.8)], lumiere=6),
    Pl(7, [-4700, 33200, 170], [-4900, 32900, 120], 38, [D("narrateur", "Vous l'avez caché sous l'escalier. C'était la première personne que vous sauviez. Retenez bien qui c'était.", "grave", "Low, grave, slow, a warning.", 6.0, 0.6)], fondu=True),
], "reveil")

E["livraison"] = Cine("livraison", DEVANT_LEMAIRE, [
    Pl(8, [38100, 28700, 300], [38660, 29300, 120], 46, [son("caisses_posees_1", "cercueil", 1.0, 1.5, 3000), son("caisses_posees_1", "cercueil", 3.0, 0.6, 3000),
                                                          D("narrateur", "Vous avez compté les billets dans la voiture. Deux fois. Pour ne pas entendre.", "très bas", "Very low, slow, intimate, heavy with shame.", 5.0, 3.0)], vers=[37900, 28300, 520]),
], "reveil", entree=[{"qui": "cercueil", "place": [38690, 29560, 16], "cap": 90}])

# ================================================================= ACTE II : la veillée d'Elphège
CHEZ_HYACINTHE = {"corbillard": A([-23800, -10400, 0]), "hyacinthe": A([-23460, -10860, 16], 0, anim="idle_neutral_01"), "tasses": A([-23330, -10860, 16])}
E["reveil"] = Cine("reveil", CHEZ_HYACINTHE, [
    Pl(9, [-22900, -10500, 300], [-23440, -10860, 120], 40, [D("hyacinthe", "Debout, mon enfant. Café, chicorée, et le loyer effacé. Vois comme je te soigne : on dirait ta mère.", "paternel, chantonnant", "Warm fatherly sing-song, very kind.", 7.5, 1.0)], vers=[-23050, -10650, 210]),
    Pl(8, ["hyacinthe", 120, 40, 165], ["hyacinthe", 0, 0, 155], 30, [D("hyacinthe", "Tu n'as vraiment personne, dis ? Ni frère, ni cousine ? ... Quel malheur. Quel grand malheur.", "compatissant, un peu trop", "Deeply compassionate, then lingering too long, faint satisfaction.", 7.0, 0.6)], flou=2.2, fondu=True, lumiere=3),
], "consigne", joueur=[-23250, -10860, 16], cap=180, moment="aube")

E["consigne"] = {"type": "parler", "objectif": "Hyacinthe a une course pour vous", "qui": "hyacinthe", "dialogue": "consigne", "invite": "F  Parler à Hyacinthe",
                 "presents": CHEZ_HYACINTHE, "suite": "veillee"}
h["dialogues"]["consigne"] = {"debut": "a", "noeuds": {
    "a": N([L("hyacinthe", "On veille Elphège ce soir, sur le trottoir de sa femme. Porte la couronne. Il faut qu'on nous voie pleurer.", "chaleureux", "bonhomme", "Cheerful, businesslike kindness."),
            L("hyacinthe", "Un mort qu'on veille, mon enfant, c'est une assurance qui paie. Et une assurance qui paie, ce sont des amis.", "amuse", "en confidence", "Confidential, pleased, savouring it.")],
           [C("Mais Elphège n'est pas dans la caisse.", "vide"), C("Et ma part ?", "part")]),
    "vide": N([L("hyacinthe", "Une veillée n'a pas besoin d'Elphège. Une veillée a besoin de poids. Va.", "neutre", "sec, soudain", "Suddenly flat and cold.")]),
    "part": N([L("hyacinthe", "Ta part ! Comme tu me ressembles déjà. Vingt dollars, et la soupe.", "amuse", "attendri", "Genuinely touched, affectionate.")], retenir=["part"]),
}}

VEILLEE = {"bier": A([2400, 22330, 16]), "toussine": A([2540, 22360, 16], 180, anim="idle_neutral_02"), "clothilde": A([2290, 22430, 16], -40, anim="idle_waiting_01"),
           "onesime": A([2200, 22420, 16], -20, anim="gestic_listen_neutral_01")}
E["veillee"] = Cine("veillee", VEILLEE, [
    Pl(8, [2050, 21850, 300], [2400, 22360, 110], 42, [D("toussine", "Aïe, mon Dieu ! Aïe, le bel homme ! Si jeune, si propre, si bien couché !", "hurlement de pleureuse, à pleine gorge", "Loud theatrical funeral wailing, keening, completely over the top.", 6.0, 1.0)], vers=[2250, 22050, 200]),
    Pl(7, ["toussine", 110, 30, 160], ["toussine", 0, 0, 148], 28, [D("toussine", "Ça fait trois sanglots, ma fille. Le quatrième est en supplément, et la syncope, c'est dix dollars.", "voix de tous les jours, sans transition", "Instantly dry and businesslike, hoarse smoker, no emotion at all.", 6.5, 0.5)], flou=2.4, fondu=True, lumiere=4),
    Pl(10, ["clothilde", 130, -30, 165], ["clothilde", 0, 0, 152], 30, [
        D("clothilde", "Fais-lui la syncope. Il la mérite. Et surtout que le couvercle reste fermé jusqu'au cimetière.", "douce, comptable", "Soft, composed, precise, faintly amused.", 6.0, 0.5),
        D("onesime", "Il a gigoté, dans la voiture.", "à voix basse, inquiet", "Low and uneasy, muttered.", 2.6, 6.8)], flou=2.4, fondu=True, lumiere=4),
    Pl(9, [2420, 22140, 170], [2400, 22330, 100], 30, [son("caisses_posees_1", "bier", 1.0, 1.2), son("caisses_posees_3", "bier", 2.4, 1.0), son("caisses_posees_1", "bier", 3.4, 1.6),
                                                       D("narrateur", "Elphège dort sous votre escalier, ou sur la table du docteur. Alors qui cogne ?", "glacé", "Cold, very quiet, a creeping realisation.", 4.5, 4.0)], fondu=True, lumiere=3),
], "toussine", joueur=[2400, 22100, 16], cap=90, moment="nuit")

E["toussine"] = {"type": "parler", "objectif": "Quelque chose gratte dans le cercueil", "qui": "toussine", "dialogue": "toussine", "auto": True, "distance": 700, "lumiere": 4,
                 "invite": "F  Parler à la pleureuse", "presents": VEILLEE,
                 "suite": [{"si": si("ouvert"), "vers": "ouverte"}, {"vers": "cloue"}]}
h["dialogues"]["toussine"] = {"debut": "a", "noeuds": {
    "a": N([L("toussine", "Tu entends, toi aussi ? À mon âge on entend tout, et on a appris à pleurer par-dessus.", "neutre", "bas, complice", "Low, intimate, complicit old woman."),
            L("toussine", "Cinquante dollars et tu n'as rien entendu. Ou tu soulèves, et c'est toi qui réponds de ce qu'il y a dedans.", "mefiant", "tranquille, menaçant", "Calm, sweet, quietly threatening.")],
           [C("Soulever le couvercle.", "ouvre"), C("Prendre les cinquante dollars.", "paye"), C("Aller chercher un policier.", "police")], temps=10, sinon="rien"),
    "ouvre": N([L("toussine", "Voilà. Elle t'a vu{|e}. C'est bien ennuyeux pour elle : maintenant on ne peut plus la laisser se réveiller.", "triste", "désolée, sincère", "Sincerely sorry, gentle, terrible.")], retenir=["ouvert"]),
    "paye": N([L("toussine", "Tiens. Compte-les bien. C'est le prix d'une personne entière, moins ma commission.", "amuse", "chaleureuse", "Warm, motherly, horrifying.")], retenir=["paye"]),
    "police": N([L("toussine", "Le brigadier Toups ? Il prend son café chez le docteur. Il a déjà noté ton adresse, regarde-le, le chéri.", "amuse", "attendrie", "Fondly amused, soft.")], retenir=["police"]),
    "rien": N([L("toussine", "C'est ça. Tu fais comme tout le monde. Passe-moi le marteau.", "neutre", "douce", "Soft and ordinary, as if asking for salt.")], retenir=["rien_veillee"]),
}}

OUVERT = dict(VEILLEE, bier=A([2400, 22330, 16], images="sobres"), main=A([2400, 22330, 16], images="dures"), couvercle=A([2400, 22440, 16], -90, images="dures"))
E["ouverte"] = Cine("ouverte", OUVERT, [
    Pl(7, [2400, 22150, 190], [2400, 22430, 80], 34, [D("narrateur", "L'envers du couvercle est labouré. Des ongles sont restés dans le bois.", "bas, précis, sans complaisance", "Very low, precise, clinical, horrified restraint.", 5.5, 0.8)],
       lumiere=7, sobre={"noir": True}),
    Pl(8, [2440, 22170, 175], [2400, 22330, 70], 26, [
        D("solange", "Je chante au coin de Royal... j'ai personne... pitié, pas le couvercle... pas encore le couvercle...", "droguée, suppliante", "Drugged, slurred, begging in a tiny voice.", 7.0, 0.6)],
       flou=2.0, lumiere=8, fondu=True, sobre={"noir": True}),
    Pl(7, [2050, 21850, 300], [2400, 22330, 100], 40, [son("caisses_posees_2", "main", 0.8, 1.8), son("caisses_posees_2", "main", 2.0, 1.8), son("caisses_posees_2", "main", 3.2, 1.8),
                                                       D("toussine", "Aïe, mon Dieu ! La belle enfant ! Plus fort, les clous, que je ne l'entende pas !", "lamentation hurlée sur les coups", "Wailing loudly over hammer blows, theatrical and frantic.", 5.5, 0.6)], noir=True),
], "filature")

E["cloue"] = Cine("cloue", VEILLEE, [
    Pl(8, [2420, 22140, 170], [2400, 22330, 100], 30, [son("caisses_posees_2", "bier", 1.0, 1.8), son("caisses_posees_2", "bier", 2.4, 1.8), son("caisses_posees_3", "bier", 3.2, 0.8),
                                                       D("solange", "Non... il fait noir... je chante au coin de Royal, demandez, on me connaît...", "étouffé par le bois", "Muffled behind wood, drugged, weakening, pleading.", 5.0, 2.8)], lumiere=4),
    Pl(7, ["toussine", 110, 30, 160], ["toussine", 0, 0, 148], 28, [D("toussine", "Personne ne la connaît, ma fille. C'est pour ça.", "tendre", "Tender, low, final.", 4.0, 1.0)], flou=2.4, fondu=True, lumiere=4),
], "filature")

# ================================================================= ACTE III : l'encre violette
CHEMIN = [[3200, 21890, 16], [4000, 21880, 16], [5200, 21880, 16], [5700, 21400, 16], [5730, 20000, 16], [5730, 16000, 16], [5730, 12100, 16], [5200, 11200, 16], [4200, 11200, 16], [3200, 11250, 16]]
E["filature"] = {"type": "filer", "objectif": "Suivez la pleureuse sans vous faire voir", "qui": "toussine", "chemin": CHEMIN, "vitesse": 135, "trop_pres": 450, "trop_loin": 3200, "portee": 2200,
                 "moment": "nuit", "echec": "filature", "reprise": [2400, 21900, 16, 0], "entree": [{"joueur": [2400, 21900, 16], "cap": 0}], "presents": {"toussine": A([3200, 21890, 16], 0)},
                 "pauses": [{"i": 2, "duree": 4, "regard": True, "actions": [D("toussine", "Il y a quelqu'un ? Si c'est pour pleurer, on paie d'avance.", "méfiante", "Suspicious, calling into the dark, hoarse.", 3.5)]},
                            {"i": 6, "duree": 3, "actions": [D("toussine", "Trois cents pour la petite. Il me doit le reste de l'an dernier, l'ingrat.", "marmonnant ses comptes", "Muttering to herself, counting money, grumbling.", 4.0)]}],
                 "suite": "depot"}

COUR = {"table": A([2660, 11560, 16], images="dures"), "table_close": A([2660, 11560, 16], images="sobres"), "bocaux": A([2500, 11730, 16], -90, images="dures"), "chaussures": A([1300, 11620, 16]), "registre": A([2582, 11440, 98]),
        "aimable": A([3300, 11260, 16], 180)}
E["depot"] = {"type": "infiltrer", "objectif": "Entrez dans la cour du docteur sans être vu{|e} d'Aimable", "but": [2460, 11440, 16], "rayon": 150, "moment": "nuit",
              "presents": COUR,
              "gardes": [{"qui": "aimable", "ronde": [[3300, 11260, 16], [1900, 11240, 16]], "vitesse": 70, "champ": 95, "portee": 850, "doute": "Docteur ?", "pris": "Il ne faut pas rester. Vous allez prendre froid.",
                          "pauses": [{"i": 1, "duree": 4, "cap": 90, "anim": "idle_look_around_02", "dit": "Dors. Dors, ma belle."}]}],
              "cachettes": [{"a": [1420, 11620, 16], "rayon": 100}, {"a": [2000, 11190, 16], "rayon": 110}],
              "echec": "depot", "reprise": [900, 11200, 16, 0], "echec_texte": "Aimable vous raccompagne à la grille, très doucement.",
              "entree": [{"joueur": [900, 11200, 16], "cap": 0}], "suite": "fouille"}

E["fouille"] = {"type": "chercher", "objectif": "Voyez ce que le docteur garde", "presents": COUR, "objets": [
    {"a": [1300, 11560, 30], "invite": "F  Les chaussures", "titre": "Trente et une paires", "texte": "Une étiquette à chaque lacet : un prénom, une date, « sans famille ». Des escarpins de bal. Des souliers de travail. Une paire est encore tiède.", "distance": 220},
    {"a": [2500, 11680, 100], "invite": "F  Les bocaux", "titre": "Les bocaux", "texte": "Des choses grises dans un liquide trouble. Sur chaque couvercle, à l'encre violette, un acheteur : une faculté, un notaire, une dame de l'Esplanade.", "distance": 250},
    {"a": [2582, 11440, 100], "invite": "F  Le registre", "titre": "Encre violette", "image": "registre.png", "texte": "« H. Delacroix, fournisseur, trente et un corps. Dernière ligne : locataire de la chambre du haut. {nom}. Sans famille. Livraison vendredi. Loyer offert pour ne pas l'effaroucher. »", "retenir": P + "registre", "distance": 250},
], "suite": "table"}

E["table"] = {"type": "parler", "objectif": "Sous le drap, quelque chose respire", "qui": "solange", "dialogue": "table", "auto": True, "distance": 900, "lumiere": 5,
              "presents": dict(COUR, solange=A([2720, 11560, 16], 180, cache=True)), "suite": "mere"}
h["dialogues"]["table"] = {"debut": "a", "noeuds": {
    "a": N([L("solange", "C'est vous... Il a pris un rein... il dit qu'il reviendra pour le reste après son café...", "trouble", "pâteuse, lente", "Slurred, weak, drugged, long pauses."),
            L("solange", "Je ne peux pas marcher. Ne me laissez pas me réveiller ici. Faites quelque chose.", "triste", "à bout", "Barely audible, pleading, exhausted.")],
           [C("La porter dehors, et donner l'alarme.", "porter"), C("Prendre le registre et la laisser.", "laisser"), C("Doubler l'éther, qu'elle ne sente rien.", "ether")], temps=12, sinon="rien"),
    "porter": N([L("solange", "Aaah ! Les points... les points lâchent ! Reposez-moi ! Reposez-moi !", "agace", "hurlement de douleur", "Screaming in sudden sharp pain, then sobbing.")], retenir=["alarme"]),
    "laisser": N([L("solange", "Vous prenez le livre... Vous prenez le livre, et pas moi.", "triste", "sans colère", "Flat, quiet, disbelieving, very sad.")], retenir=["laissee"]),
    "ether": N([L("solange", "Merci... vous êtes bon{|ne}... chantez-moi quelque chose...", "emu", "s'endort", "Drifting away, faint grateful smile, slower and slower.")], retenir=["ether"]),
    "rien": N([L("solange", "Vous restez là à me regarder. Comme à la vitrine du boucher.", "mefiant", "les yeux grands ouverts", "Suddenly lucid, quiet, cutting.")], retenir=["rien_table"]),
}}

E["mere"] = Cine("mere", dict(COUR, lemaire=A([2860, 11520, 16], 180, anim="idle_neutral_02"), toussine=A([2960, 11470, 16], 180, anim="gestic_talk_relaxed_02"), cage=A([2860, 11640, 16])), [
    Pl(6, [2560, 11380, 230], [2680, 11560, 90], 36, [D("narrateur", "Le drap montait et descendait encore.", "très bas", "Very low, slow.", 3.0, 1.5)], sobre={"noir": True}),
    Pl(14, [2300, 11200, 200], ["lemaire", 0, 0, 140], 34, [D("lemaire", "Maman, tu m'en apportes des abîmées. Celle-là avait le foie d'un marin.", "reproche tendre de fils", "Gentle affectionate reproach, a son to his mother.", 5.5, 0.8),
                                                          D("toussine", "Ne fais pas le difficile, mon bébé. Je les choisis à la veillée, au pouls, comme je t'ai appris à choisir les melons.", "mère gâteuse", "Doting mother, cooing and scolding, hoarse.", 7.0, 6.6)], lumiere=5, flou=1.8, fondu=True),
    Pl(8, ["toussine", 120, 30, 160], ["toussine", 0, 0, 148], 28, [D("toussine", "Et le corps de vendredi, c'est Hyacinthe qui l'héberge. Gentil, propre, personne pour le réclamer.", "contente d'elle", "Smug, contented, matter of fact.", 6.5, 0.6)], fondu=True, lumiere=4, flou=2.4),
], "fuite_depot", joueur=[2350, 11500, 16], cap=180)

E["fuite_depot"] = {"type": "fuir", "objectif": "Aimable vous a vu{|e}. Courez", "qui": "aimable", "vers": [2400, 22200, 16], "vitesse": 330, "rayon": 250, "avance": 700,
                    "presents": {"aimable": A([2900, 11500, 16], 180)}, "echec": "fuite_depot", "reprise": [2350, 11500, 16, 90],
                    "entree": [{"joueur": [2350, 11500, 16], "cap": 90}, D("aimable", "Revenez. Le docteur dit que ça ne fait pas mal.", "grave et lent, gentil", "Very deep, slow, kindly, calling out.", 4.0)],
                    "suite": "cafe"}

# ================================================================= ACTE IV : sans famille
CAFE = dict(CHEZ_HYACINTHE, hyacinthe=A([-23440, -10860, 16], 0, anim="gestic_talk_relaxed_02"))
E["cafe"] = Cine("cafe", CAFE, [
    Pl(9, [-23150, -10600, 180], [-23340, -10860, 90], 32, [D("hyacinthe", "Te voilà en nage ! Assieds-toi. J'ai fait le café comme tu l'aimes. J'ai même sucré.", "tout miel", "Honey sweet, tender, slightly too careful.", 6.5, 1.0)], lumiere=5, flou=1.8),
    Pl(8, [-23330, -10690, 140], [-23330, -10860, 90], 24, [D("narrateur", "Deux tasses. Il a tourné la sienne vers lui. La vôtre, il n'y a pas touché depuis.", "tendu", "Tense, very quiet, observant.", 6.0, 0.8)], lumiere=4, fondu=True, flou=2.0),
], "tasses", joueur=[-23250, -10860, 16], cap=180, moment="nuit")

E["tasses"] = {"type": "parler", "objectif": "Le café refroidit", "qui": "hyacinthe", "dialogue": "tasses", "auto": True, "distance": 900, "lumiere": 4, "presents": CAFE,
               "suite": [{"si": si("echange"), "vers": "echange"}, {"si": si("refus"), "vers": "refus"}, {"vers": "boite"}]}
h["dialogues"]["tasses"] = {"debut": "a", "noeuds": {
    "a": N([L("hyacinthe", "Bois, mon enfant. Tu trembles. Après, je te monte une couverture, comme à chaque fois.", "chaleureux", "tendre à en pleurer", "Unbearably tender, soft, almost tearful.")],
           [C("Boire. Il m'a toujours bien traité{|e}.", "boire"), C("Échanger les tasses.", "echange"), C("Je sais pour le registre.", "refus")], temps=10, sinon="boire"),
    "boire": N([L("hyacinthe", "Là... là. Je t'aimais bien, tu sais. C'est pour ça que j'ai sucré.", "emu", "sincèrement ému", "Genuinely weeping a little, sincere affection.")], retenir=["bu"]),
    "echange": N([L("hyacinthe", "À ta santé, donc. ... Tiens. Le mien est bien sucré, ce soir. Qu'est-ce que tu as... qu'est-ce que tu as fait...", "trouble", "la langue s'épaissit", "Cheerful, then slurring, confused, afraid, fading.")], retenir=["echange"]),
    "refus": N([L("hyacinthe", "Le registre. Alors tu sais que j'ai pleuré à chaque ligne. Aimable ? Tiens-lui la tête, qu'on ne gâche pas le café.", "triste", "peiné, puis pratique", "Hurt and sorrowful, then suddenly practical and cold.")], retenir=["refus"]),
}}


def noir_marche():
    return Pl(17, [-23250, -10860, 170], [-23250, -10400, 100], 60, [
        D("lemaire", "Trois cents. La pupille répond encore.", "expert, à travers le bois", "Muffled, calm expert appraisal.", 4.0, 1.5),
        D("hyacinthe", "Quatre cents ! Une chambre, deux mois de soupe, jamais un rhume. C'est moi qui l'ai engraissé{|e}.", "marchand indigné", "Muffled, indignant haggling salesman.", 5.5, 6.0),
        D("toussine", "Trois cent cinquante et je pleure gratis.", "arbitrant", "Muffled, settling a market bargain, cackling.", 3.5, 12.0),
        son("caisses_posees_2", "corbillard", 15.0, 2.0), son("caisses_posees_2", "corbillard", 16.0, 2.0)], noir=True)


E["boite"] = Cine("boite", CHEZ_HYACINTHE, [noir_marche()], "rachat")
E["refus"] = Cine("refus", dict(CHEZ_HYACINTHE, aimable=A([-23150, -10860, 16], 180)), [
    Pl(6, ["aimable", 130, 20, 175], ["aimable", 0, 0, 170], 34, [D("aimable", "Pardon. Pardon. Ça pique un peu.", "désolé, très doux", "Very deep, gentle, apologetic.", 4.0, 0.8)], lumiere=4, flou=2.0),
    noir_marche()], "rachat")
E["echange"] = Cine("echange", CHEZ_HYACINTHE, [
    Pl(8, ["hyacinthe", 130, 30, 160], ["hyacinthe", 0, 0, 130], 32, [D("hyacinthe", "Ma petite... ma petite entreprise... ne le laisse pas me coudre...", "s'effondre", "Collapsing, mumbling, terrified, drugged.", 5.5, 0.8),
                                                                  {"t": 3.0, "qui": "hyacinthe", "anim": "sit_chair_idle_neutral_01"}, son("caisses_posees_0", "hyacinthe", 6.0, 1.4)], lumiere=5, flou=2.2),
], "rachat_debout")

RACHAT = {"corbillard": A([38200, 29300, 0], 90), "corbillard_rival": A([38200, 28100, 0], 90), "onesime": A([38600, 29150, 16], 60, anim="idle_neutral_01"),
          "lemaire": A([38690, 29850, 16], -90), "cercueil": A([38660, 29250, 16], 90)}


def paroles_rachat():
    return [D("onesime", "Respire. Doucement. C'est moi, le voleur de morts. Je leur tâte le pouls, à tous. C'est pour ça que je cours.", "bas, pressé, pour la première fois sérieux", "Low, urgent, dead serious, no mockery left.", 7.0, 0.6),
            D("onesime", "Onze que j'ai sortis de là. Vivants. Ils me versent cinquante dollars par mois, à vie, ou je les rapporte au docteur.", "même voix tranquille", "Calm, plain, businesslike, without any shame.", 7.0, 8.2)]


E["rachat"] = Cine("rachat", RACHAT, [
    Pl(3.5, [38560, 29080, 210], [38660, 29250, 45], 34, [son("caisses_posees_3", "cercueil", 1.0, 2.0)], noir=True),
    Pl(16, ["onesime", 110, -20, 120], ["onesime", 0, 0, 160], 36, paroles_rachat(), lumiere=6, flou=2.0),
], "marche", joueur=[38590, 29040, 16], cap=90)
E["rachat_debout"] = Cine("rachat_debout", {"corbillard": A([-23800, -10400, 0]), "corbillard_rival": A([-22550, -10420, 0]), "onesime": A([-23020, -10860, 16], 180)}, [
    Pl(16, ["onesime", 140, -30, 170], ["onesime", 0, 0, 155], 34, paroles_rachat(), lumiere=6, flou=2.0),
], "marche_debout", joueur=[-23250, -10860, 16], cap=0)

h["dialogues"]["marche"] = {"debut": "a", "noeuds": {
    "a": N([L("onesime", "Et le plus beau : ton Elphège. C'était le rabatteur. Il a endormi douze personnes pour le docteur, avant qu'on lui serve son propre bouillon.", "neutre", "savourant", "Slow relish, dropping a bombshell."),
            L("onesime", "Alors ? Tu signes pour cinquante par mois, ou je te remets où je t'ai pris{|e} ?", "presse", "sec", "Sharp, impatient, hard bargain.")],
           [C("Je paierai. Gardez-moi en vie.", "paie"), C("Plutôt voler votre carnet.", "vole"), C("Faisons affaire à deux.", "associe")], temps=12, sinon="rien"),
    "paie": N([L("onesime", "Sage. Le premier du mois. Et quand tu ne pourras plus, tu me trouveras un remplaçant.", "chaleureux", "bon commerçant", "Friendly, satisfied tradesman.")], retenir=["rente"]),
    "vole": N([L("onesime", "Mon carnet ! Prends-le. Onze adresses. Onze personnes qui ne dormiront plus jamais, maintenant qu'elles sont deux à les connaître.", "amuse", "rire sans joie", "Bitter, dry, humourless amusement.")], retenir=["carnet"]),
    "associe": N([L("onesime", "Associés. Je savais qu'on se ressemblait. Tu conduis, je tâte, et on ne sauve que les solvables.", "amuse", "ravi", "Delighted, conspiratorial.")], retenir=["associe"]),
    "rien": N([L("onesime", "Tu réfléchis ? Pendant que tu réfléchis, Aimable descend. Monte, je déciderai pour toi : ce sera soixante.", "agace", "excédé", "Exasperated, hurried.")], retenir=["rente"]),
}}
E["marche"] = {"type": "parler", "objectif": "Onésime a ses conditions", "qui": "onesime", "dialogue": "marche", "auto": True, "distance": 900, "lumiere": 5, "presents": RACHAT, "suite": "fuite"}
E["marche_debout"] = {"type": "parler", "objectif": "Onésime a ses conditions", "qui": "onesime", "dialogue": "marche", "auto": True, "distance": 900, "lumiere": 5,
                      "presents": {"onesime": A([-23020, -10860, 16], 180)}, "suite": "charge"}
E["charge"] = Cine("charge", {"corbillard": A([38200, 29300, 0], 90), "lemaire": A([38690, 29600, 16], -90)}, [
    Pl(7, [38050, 28800, 190], [38400, 29300, 130], 45, [D("narrateur", "Restait à déposer Hyacinthe quelque part avant qu'il se réveille. Il ronflait à l'arrière. Et Aimable vous avait suivi{|e}.", "sec", "Dry, fast, dark humour.", 6.0, 0.4)], lumiere=5)],
    "fuite", joueur=[38590, 29040, 16], cap=90)

f = copy.deepcopy(ancien["fuite"])
f["objectif"] = "Aimable arrive en corbillard. Gagnez le quai"
f["suite"] = "quai"
f["echec"] = "fuite"
f["passages"] = [{"i": 0, "actions": [D("aimable", "Arrêtez-vous. Vous allez vous faire mal.", "hurlé, mais toujours doux", "Very deep voice shouting from a car window, still gentle.", 3.0)]},
                 {"i": 1, "actions": [{"son": "/Game/Sons/caisses_posees_1", "volume": 2.0}, D("narrateur", "Derrière vous, on cogne de nouveau. Vous avez cessé de vous demander qui.", "las", "Weary, low, resigned.", 4.0)]}]
f["pieton"] = [D("narrateur", "Un passant. Il aurait fait un mort avec famille : aucune valeur.", "pince-sans-rire", "Deadpan black humour.", 3.0)]
f["choc"] = [D("narrateur", "À l'arrière, quelqu'un gémit.", "sec", "Dry, quiet.", 2.0)]
f["devant"] = [D("aimable", "Le docteur vous attend pour le café.", "hurlé, aimable", "Very deep, shouting cheerfully.", 3.0)]
f["derriere"] = [D("aimable", "Ce n'est pas gentil, d'aller si vite.", "hurlé, peiné", "Very deep, shouting, hurt like a child scolding.", 3.0)]
E["fuite"] = f

# ================================================================= ACTE V : un corps avant le jour
QUAI = {"corbillard": A([-4900, 32900, 0], 180), "cercueil": A([-4950, 33250, 16], 0), "lemaire": A([-4650, 33250, 16], 180, anim="idle_neutral_02"), "cage": A([-4580, 33300, 16]),
        "elphege": A([-5250, 33320, 16], -30, anim="idle_look_around_02"), "toussine": A([-4700, 33400, 16], -110, anim="idle_waiting_01"),
        "hyacinthe": A([-5150, 33200, 16], 0, anim="sit_chair_idle_neutral_01"), "onesime": A([-5350, 33150, 16], 20)}
E["quai"] = Cine("quai", QUAI, [
    Pl(10, [-4200, 32300, 420], [-4900, 33200, 120], 45, [D("narrateur", "Le jour se levait sur le fleuve. Ils étaient tous là. On ne quitte pas un métier pareil, on y change de place.", "lent, amer", "Slow, bitter, final.", 8.0, 1.0)], vers=[-4400, 32600, 280]),
    Pl(9, ["lemaire", 130, -30, 165], ["lemaire", 0, 0, 152], 30, [D("lemaire", "J'ai un client à sept heures. Il me faut un corps, un seul, et je ne suis pas regardant. Choisissez-le, ou je choisis.", "courtois, imperturbable", "Courteous, soft, implacable.", 8.0, 0.6)], flou=2.2, fondu=True, lumiere=3),
    Pl(13, ["elphege", 120, 30, 165], ["elphege", 0, 0, 155], 30, [D("elphege", "Pas moi. J'en ai donné douze, je peux vous en donner d'autres. Des bons. J'ai des noms !", "suppliant et abject", "Grovelling, frantic, offering others to save himself.", 6.5, 0.5),
                                                            D("toussine", "Mon bébé ne fera jamais de mal à sa maman. N'est-ce pas, Auguste ?", "sûre d'elle, puis moins", "Sweet and certain, then a flicker of doubt at the end.", 5.0, 7.4)], flou=2.2, fondu=True, lumiere=3),
], "choix_final", joueur=[-4900, 33500, 16], cap=-90, moment="aube")

E["choix_final"] = {"type": "parler", "objectif": "Il faut un corps. Choisissez", "qui": "lemaire", "dialogue": "final", "auto": True, "distance": 1200, "presents": QUAI,
                    "suite": [{"si": si("f_hyacinthe"), "vers": "fin_releve"}, {"si": si("f_elphege"), "vers": "fin_elphege"}, {"si": si("f_mere"), "vers": "fin_mere"},
                              {"si": si("f_cendres"), "vers": "fin_cendres"}, {"vers": "fin_sans_famille"}]}
h["dialogues"]["final"] = {"debut": "a", "noeuds": {
    "a": N([L("lemaire", "Regardez-les bien. Chacun a fait quelque chose. Vous aussi, depuis le début de la semaine. Alors ?", "neutre", "patient", "Patient, gentle, like a teacher.")],
           [C("Hyacinthe. Il m'a vendu{|e}.", "hyacinthe"), C("Elphège. Il en a vendu douze.", "elphege"), C("Votre mère.", "mere"), C("Personne. Je brûle tout.", "cendres")], temps=15, sinon="rien"),
    "hyacinthe": N([L("hyacinthe", "Mon enfant... je t'ai sucré ton café... je t'ai sucré...", "emu", "à demi endormi, en larmes", "Half asleep, weeping, pitiful.")], retenir=["f_hyacinthe"]),
    "elphege": N([L("elphege", "Vous n'avez pas le droit ! On s'était sauvés ! On s'était sauvés tous les deux !", "agace", "hurlement", "Screaming in outrage and terror.")], retenir=["f_elphege"]),
    "mere": N([L("toussine", "Auguste. Auguste, c'est maman.", "trouble", "petite voix", "Small frightened old voice."),
               L("lemaire", "Tu m'as appris à ne pas faire le difficile.", "neutre", "tendrement", "Very tender, quiet, monstrous.")], retenir=["f_mere"]),
    "cendres": N([L("onesime", "Le registre ! Onze rentes ! Espèce de sauvage !", "agace", "catastrophé", "Outraged, horrified at losing money.")], retenir=["f_cendres"]),
    "rien": N([L("lemaire", "Alors je choisis. Quelqu'un de sain, de reposé, que personne ne réclamera. Aimable ?", "neutre", "avec regret", "Softly regretful.")], retenir=["f_rien"]),
}}

# ------------------------------------------------------------------ les cinq fins
E["fin_releve"] = Cine("fin_releve", CHEZ_HYACINTHE, [
    Pl(8, [-23150, -10600, 180], [-23340, -10860, 90], 32, [D("narrateur", "La boutique est à vous. Les corbillards aussi. La chambre du haut s'est louée en deux jours.", "paisible, terrible", "Peaceful, pleasant, chilling.", 6.0, 0.6)], lumiere=5, flou=1.8),
    Pl(9, [-23330, -10690, 140], [-23330, -10860, 90], 24, [D("narrateur", "« Vous n'avez vraiment personne ? » Vous vous êtes entendu{|e} le dire. Puis vous avez sucré le café.", "très bas", "Very low, slow, horrified calm.", 7.0, 0.8)], lumiere=4, fondu=True, flou=2.0),
], "t_releve", moment="soir")
E["fin_elphege"] = Cine("fin_elphege", {k: v for k, v in OUVERTE_LEMAIRE.items() if k != "elphege"}, [
    Pl(7, [38540, 29150, 200], [38660, 29330, 45], 30, [son("caisses_posees_1", "elphege_boite", 0.8, 2.0), son("caisses_posees_3", "elphege_boite", 2.0, 1.6),
                                                      D("narrateur", "Le docteur avait repris sa couture là où il l'avait laissée.", "bas", "Very low, restrained horror.", 4.0, 2.5)], lumiere=6, sobre={"noir": True}),
    Pl(9, [38100, 28700, 300], [38660, 29300, 120], 46, [D("narrateur", "Vous avez appelé cela justice. Depuis, toutes les caisses que vous portez cognent.", "las", "Weary, haunted, quiet.", 6.0, 1.0)], vers=[37900, 28300, 520], fondu=True),
], "t_elphege")
E["fin_mere"] = Cine("fin_mere", dict(COUR, lemaire=A([2860, 11520, 16], 180)), [
    Pl(9, [2560, 11380, 230], [2680, 11560, 90], 34, [D("toussine", "Aïe, mon Dieu... aïe, la pauvre vieille... si propre... si bien couchée...", "se pleure elle-même, faiblissant", "Wailing her own funeral lament, fading, drugged, sobbing for real this time.", 7.5, 0.8)],
       lumiere=7, sobre={"noir": True}),
    Pl(7, ["lemaire", 120, -30, 165], ["lemaire", 0, 0, 152], 28, [D("lemaire", "C'est la première fois que je l'entends pleurer pour de bon. Merci. Vraiment.", "ému, sincère", "Moved, tearful, sincere gratitude.", 6.0, 0.6)], flou=2.4, fondu=True, lumiere=4),
], "t_mere", moment="nuit")
E["fin_cendres"] = Cine("fin_cendres", dict(COUR, feu=A([2520, 11640, 16])), [
    Pl(8, [1900, 11150, 260], [2600, 11560, 130], 42, [D("narrateur", "Le registre a brûlé, et les bocaux, et les preuves. Onze rentes se sont éteintes avec eux.", "neutre", "Calm, flat, reporting.", 6.0, 0.8)], vers=[2150, 11250, 200], lumiere=10),
    Pl(9, [2600, 11250, 170], [2660, 11560, 100], 30, [son("caisses_posees_1", "table", 1.0, 1.6), son("caisses_posees_3", "table", 2.6, 1.2),
                                                     D("solange", "Il fait chaud... il y a quelqu'un ?... il fait tellement chaud...", "dans la fumée, faible", "Weak, coughing, confused, rising panic.", 6.0, 2.0)], lumiere=12, fondu=True,
       sobre={"noir": True}),
], "t_cendres", moment="nuit")
E["fin_sans_famille"] = Cine("fin_sans_famille", dict(QUAI, aimable=A([-4850, 33420, 16], -90)), [
    Pl(6, ["aimable", 130, 20, 175], ["aimable", 0, 0, 170], 34, [D("aimable", "Fermez les yeux. Ça sera moins long.", "très doux", "Very deep, gentle, tender.", 4.0, 0.8)], lumiere=4, flou=2.0),
    Pl(12, [-4900, 33300, 170], [-4900, 32900, 100], 40, [son("caisses_posees_2", "cercueil", 0.5, 2.0), son("caisses_posees_2", "cercueil", 1.6, 2.0),
                                                        D("lemaire", "Sept heures. Parfait. Ne bougez pas la bouche, je commence toujours par là.", "tout près, à travers le noir", "Very close to the microphone, soft, intimate, calm.", 6.5, 3.5)], noir=True),
], "t_sans_famille")


def Fin(titre, texte, nom, **k):
    return dict(type="fin", titre=titre, texte=texte, fin=nom, **k)


E["t_releve"] = Fin("La relève", "Hyacinthe a tenu jusqu'à midi. Le docteur dit que vous avez meilleure main que lui.", "releve")
E["t_elphege"] = Fin("Treize", "Le registre porte une ligne de plus, à l'encre violette. Fournisseur : {nom}.", "elphege")
E["t_mere"] = Fin("Les melons", "Plus personne ne choisit aux veillées. Le docteur vous demande si vous savez prendre un pouls.", "mere")
E["t_cendres"] = Fin("Cendres", "Aucune preuve, aucun coupable. Une chanteuse de Royal Street a disparu. Personne ne l'a réclamée.", "cendres")
E["t_sans_famille"] = Fin("Sans famille", "{nom}. Chambre du haut. Livré{|e} vendredi.", "sans_famille", menu=True)

h["etapes"] = E
h["dialogues"].pop("cercueil", None)
(S / "course_corbillards/histoire_longue.json").write_text(json.dumps(h, ensure_ascii=False, indent=1), encoding="utf-8")

uniques = set()


def repliques(x):
    if isinstance(x, dict):
        if "qui" in x and ("dit" in x or "texte" in x):
            uniques.add((x["qui"], x.get("dit") or x.get("texte")))
        for v in x.values():
            repliques(v)
    elif isinstance(x, list):
        for v in x:
            repliques(v)


repliques(h)
plans = [p for e in E.values() for p in e.get("plans", [])]
print(len(E), "étapes,", len(uniques), "répliques,", len(plans), "plans,", sum(p["duree"] for p in plans), "s de scènes")
