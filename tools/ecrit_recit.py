"""Dialogues écrits du jeu (docs/archives/SCENARIO_CHAPITRE1.md) -> unreal/VieuxCarre/Data/recit/chapitre1.json, avec contrôle.

python tools/ecrit_recit.py [--voix]        --voix : liste les répliques à enregistrer (identifiant, personnage, jeu, texte)

Une conversation est une suite de nœuds. n(nom, répliques, choix=[...] ou vers="...") ; ni choix ni vers : la conversation finit là.
Réplique : l(qui, texte, émotion, geste, indication de jeu) ; son identifiant est <conversation>_<nœud>_<rang>. Le texte est toujours affiché en sous-titre ;
le son est /Game/Recit/Voix/<identifiant>, s'il existe.
Choix : c(texte court, vers, si=[], sauf=[], une_fois=True, mini=0). `si`, `sauf` : souvenirs ; `mini` : n'apparaît qu'après ce nombre de sujets abordés ici.
Émotions et gestes : ceux du greffon VCDialogue (VCSuperposition.cpp, VCGesteDepuisId)."""
import json
import sys
from pathlib import Path

SORTIE = Path(__file__).resolve().parent.parent / "unreal" / "VieuxCarre" / "Data" / "recit" / "chapitre1.json"
GESTES = {"", "hoche_la_tete", "secoue_la_tete", "detourne_le_regard", "croise_les_bras", "montre_du_doigt", "soupire", "sourit", "rit", "signe_de_croix",
          "agite_les_clefs", "hausse_les_epaules", "se_retourne", "salut", "reflechit"}
QUI = {"camille": "Camille", "lucien": "Lucien", "celestine": "Célestine", "honore": "Honoré", "wendell": "Wendell", "odile": "Odile", "jo": "Jo", "elias": "Elias",
       "nora": "Nora", "passant": "", "musicien": "Le musicien", "police": "La police"}
CONV = {}


def l(qui, texte, emotion="neutre", geste="", jeu=""):
    return {"id": "", "qui": qui, "texte": texte, "emotion": emotion, "geste": geste, "jeu": jeu}


def c(texte, vers, si=(), sauf=(), une_fois=True, mini=0):
    return {"texte": texte, "vers": vers, **({"si": list(si)} if si else {}), **({"sauf": list(sauf)} if sauf else {}), **({} if une_fois else {"une_fois": False}),
            **({"mini": mini} if mini else {})}


def n(nom, lignes, choix=(), vers=None, retenir=()):
    return nom, {"lignes": list(lignes), **({"choix": list(choix)} if choix else {}), **({"vers": vers} if vers else {}), **({"retenir": list(retenir)} if retenir else {})}


def conv(ident, *noeuds):
    for nom, d in noeuds:
        for k, r in enumerate(d["lignes"], 1):
            r["id"] = f"{ident}_{nom}_{k}"
    CONV[ident] = {"debut": noeuds[0][0], "noeuds": dict(noeuds)}


# ------------------------------------------------------------------ chapitre 1, « Rentrer »
conv("lucien",
     n("debut", [l("lucien", "Praline t'a reconnue avant moi. Huit ans, et elle remue encore l'oreille gauche.", "chaleureux", "sourit", "ému, le cache sous la blague")],
       [c("Elle a grossi.", "grossi"), c("Tu savais que je venais ?", "savais"), c("Ne dis pas que je suis là.", "secret")]),
     n("grossi", [l("camille", "Elle a grossi.", "amuse", "", "tendre"), l("lucien", "Elle n'a pas grossi. Elle a pris de l'importance.", "amuse", "rit", "rire de gorge")],
       [c("Et toi, Lucien ?", "toi"), c("Comment va-t-il ?", "honore")]),
     n("toi", [l("camille", "Et toi, Lucien ?", "neutre", "", "douce"), l("lucien", "Moi, je conduis. Tant qu'il reste des rues où j'ai le droit de tourner.", "neutre", "hausse_les_epaules", "léger, puis moins")], vers="honore"),
     n("savais", [l("camille", "Tu savais que je venais ?", "mefiant", "", "aux aguets"), l("lucien", "Célestine a acheté de quoi nourrir douze personnes. On est six.", "amuse", "", "malin")], vers="honore"),
     n("secret", [l("camille", "Ne dis pas que je suis là. Pas encore.", "inquiet", "", "à voix basse"),
                  l("lucien", "À qui je le dirais ? Je ne parle qu'à Praline. Et Praline, on la paie pour se taire.", "amuse", "detourne_le_regard", "trop vite")], vers="honore", retenir=["lucien_louche"]),
     n("honore", [l("camille", "Comment va-t-il ?", "inquiet", "", "la vraie question"),
                  l("lucien", "Hier, il m'a demandé des nouvelles de mon frère. Mon frère est mort en 94. Je lui ai dit qu'il allait bien.", "triste", "detourne_le_regard", "simple")],
       [c("Tu as bien fait.", "bien"), c("Il faut lui dire la vérité.", "verite"), c("(Se taire)", "elias")]),
     n("bien", [l("camille", "Tu as bien fait.", "triste", "", "doucement"), l("lucien", "J'ai fait le plus facile. Des fois, c'est la même chose.", "neutre", "hoche_la_tete", "pas dupe")], vers="elias", retenir=["mensonge_doux"]),
     n("verite", [l("camille", "Il faut lui dire la vérité.", "neutre", "", "ferme"), l("lucien", "Tous les matins ? Il l'enterrerait tous les matins.", "triste", "secoue_la_tete", "sans reproche")], vers="elias", retenir=["verite_dure"]),
     n("elias", [l("lucien", "Et puis… Elias est rentré. En mars. Il a maigri. Il répare le toit.", "inquiet", "detourne_le_regard", "avec prudence, il l'observe"),
                 l("camille", "Il a demandé après moi ?", "inquiet", "", "trop neutre"),
                 l("lucien", "Le premier jour. Pas après.", "triste", "", "un temps")]))

conv("celestine",
     n("debut", [l("celestine", "Tu as mis quatre jours à répondre à ma lettre. Tu as mis huit ans à écrire la tienne.", "bougon", "croise_les_bras", "sévère, les yeux brillants")],
       [c("Je suis là.", "la"), c("Je ne savais pas quoi écrire.", "ecrire"), c("(La serrer dans ses bras)", "bras")]),
     n("la", [l("camille", "Je suis là, Célestine.", "neutre", "", "simple"), l("celestine", "Oui. C'est bien ce qui me fait peur.", "triste", "", "à mi-voix")], vers="papa"),
     n("ecrire", [l("camille", "Je ne savais pas quoi écrire.", "triste", "", "honnête"), l("celestine", "« Je suis vivante. » Trois mots. Même Wendell y serait arrivé.", "bougon", "secoue_la_tete", "blessée")], vers="papa"),
     n("bras", [l("celestine", "Ne me décoiffe pas. Voilà. Encore un peu.", "chaleureux", "sourit", "cède d'un coup")], vers="papa", retenir=["celestine_tendre"]),
     n("papa", [l("celestine", "Écoute-moi avant d'entrer. S'il t'appelle Rosalie, tu réponds. C'était sa mère.", "inquiet", "", "grave")],
       [c("Et s'il me reconnaît ?", "reconnait"), c("Depuis quand ?", "quand"), c("Les autres savent ?", "autres")]),
     n("reconnait", [l("camille", "Et s'il me reconnaît ?", "inquiet", "", "petite voix"), l("celestine", "Alors profites-en vite, et ne pleure pas devant lui. Il croit toujours que c'est sa faute.", "triste", "", "pratique, pour ne pas craquer")], vers="fin"),
     n("quand", [l("camille", "Depuis quand ?", "neutre", "", "neutre"), l("celestine", "Deux ans que je m'en rends compte. Trois ans qu'il le cache. C'est un voleur, il cache bien.", "triste", "soupire", "presque fière")], vers="fin"),
     n("autres", [l("camille", "Les autres savent ?", "neutre", "", "basse"), l("celestine", "Tout le monde sait. Personne ne le dit. C'est une famille.", "neutre", "hausse_les_epaules", "sèche")], vers="fin"),
     n("fin", [l("celestine", "Et mange. Quoi qu'il se dise à cette table, mange.", "chaleureux", "", "ordre d'amour")]))

conv("repas",
     n("debut", [l("honore", "Qui a mis une assiette de plus ?", "neutre", "", "patriarche, amusé"), l("wendell", "Regarde qui la tient, Papa.", "chaleureux", "sourit", "retient son souffle"),
                 l("honore", "…Camille. Ma petite. Tu es en retard pour le dîner.", "chaleureux", "sourit", "un éblouissement ; il la reconnaît")],
       [c("De huit ans. Pardon, Papa.", "pardon"), c("Il reste du gombo ?", "gombo"), c("(Embrasser son front)", "front")]),
     n("pardon", [l("camille", "De huit ans. Pardon, Papa.", "triste", "", "gorge serrée"), l("honore", "On ne s'excuse pas à table. On passe le pain.", "chaleureux", "", "royal")], vers="odile", retenir=["pardon_demande"]),
     n("gombo", [l("camille", "Il reste du gombo ?", "amuse", "", "s'accroche à la blague"), l("honore", "Pour qui sait voler la louche à Célestine, toujours.", "amuse", "rit", "complice")], vers="odile"),
     n("front", [l("honore", "Tu sens le train. Et la peur. Assieds-toi, ici on n'a peur que des factures.", "chaleureux", "", "tout bas, lucide")], vers="odile", retenir=["honore_tendre"]),
     n("odile", [l("odile", "Avant que tout le monde pleure dans la soupe : pourquoi maintenant, Camille ?", "mefiant", "croise_les_bras", "calme, tranchante")],
       [c("Célestine m'a écrit.", "lettre"), c("Vous me manquiez.", "manque"), c("Demande ce que tu veux vraiment savoir.", "franche")]),
     n("lettre", [l("camille", "Célestine m'a écrit.", "neutre", "", "simple"), l("odile", "À moi, elle n'a pas dit qu'elle l'avait fait. Intéressant.", "mefiant", "reflechit", "note l'information")], vers="maison"),
     n("manque", [l("camille", "Vous me manquiez.", "triste", "", "nue"), l("odile", "Nous aussi. Certains en ont même gardé ta chaise. D'autres auraient préféré la vendre.", "neutre", "", "honnête")], vers="maison"),
     n("franche", [l("camille", "Demande ce que tu veux vraiment savoir.", "mefiant", "", "tient le regard"), l("odile", "Où étais-tu, le matin où ils ont pris Elias ?", "mefiant", "", "posé comme un couteau")],
       [c("Dans un car. J'ai eu peur.", "peur"), c("Demande à Elias.", "elias"), c("(Se taire)", "silence")], retenir=["odile_soupconne"]),
     n("peur", [l("camille", "Dans un car. J'ai eu peur, et je suis partie.", "triste", "detourne_le_regard", "la moitié de la vérité"), l("odile", "C'est la première phrase vraie de la soirée.", "neutre", "hoche_la_tete", "presque douce")], vers="maison", retenir=["demi_verite"]),
     n("elias", [l("camille", "Demande à Elias.", "agace", "", "attaque pour se défendre"), l("wendell", "Hé. Pas à table. Pas avec lui sur le toit au-dessus de nos têtes.", "inquiet", "", "désamorce")], vers="maison"),
     n("silence", [l("jo", "Elle ne répond pas. Quand moi je ne réponds pas, on dit que j'ai fait une bêtise.", "amuse", "montre_du_doigt", "innocente, terrible")], vers="maison", retenir=["jo_a_vu_silence"]),
     n("maison", [l("honore", "On vend la cour. Enfin, on nous la vend. Augustin a envoyé un papier très poli.", "bougon", "", "brusquement au présent"),
                  l("odile", "Neuf jours. Après, c'est l'huissier. Ou l'ouragan, selon qui arrive le premier.", "neutre", "soupire", "les chiffres")],
       [c("Augustin ? Notre Augustin ?", "augustin"), c("Combien il nous faut ?", "combien"), c("On pourrait partir.", "partir")]),
     n("augustin", [l("camille", "Augustin ? Notre Augustin ?", "surpris", "", "n'y croit pas"), l("honore", "Je lui ai appris à lacer ses chaussures. Il les fait lacer par d'autres, maintenant.", "triste", "", "sans haine")], vers="jo"),
     n("combien", [l("camille", "Combien il nous faut ?", "neutre", "", "déjà dans le coup"), l("odile", "Plus que ce qu'on a volé en dix ans. J'ai fait le compte deux fois.", "neutre", "", "sèche")], vers="jo", retenir=["camille_volontaire"]),
     n("partir", [l("camille", "On pourrait partir.", "neutre", "", "essaie"), l("celestine", "Et l'emmener où ? Il ne sait plus que cette cour.", "triste", "secoue_la_tete", "la phrase tombe")], vers="jo"),
     n("jo", [l("jo", "Moi j'ai une idée. Demain c'est la fanfare. Il y aura mille poches.", "amuse", "", "les yeux qui brillent"),
              l("wendell", "Non.", "bougon", "", "immédiat"), l("honore", "Elle a tes mains, Camille. Montre-lui.", "chaleureux", "", "fier, sans voir le problème")],
       [c("D'accord. Une fois, avec moi.", "oui"), c("Elle a treize ans.", "treize"), c("Je le ferai seule.", "seule")]),
     n("oui", [l("camille", "D'accord. Une fois. Avec moi, et tu fais ce que je dis.", "neutre", "", "regrette déjà"), l("jo", "Je fais toujours ce qu'on dit. Juste pas longtemps.", "amuse", "rit", "ravie")], vers="fin", retenir=["jo_volera"]),
     n("treize", [l("camille", "Elle a treize ans.", "agace", "", "dure"), l("honore", "Tu en avais douze.", "neutre", "", "tendre ; et c'est pire")], vers="fin", retenir=["jo_protegee"]),
     n("seule", [l("camille", "Je le ferai seule.", "neutre", "", "tranche"), l("wendell", "Seule. Huit ans, et elle n'a appris aucun autre mot.", "triste", "detourne_le_regard", "blessé")], vers="fin", retenir=["camille_seule"]),
     n("fin", [l("honore", "Rosalie, ressers la petite. Elle a fait un long voyage.", "chaleureux", "", "le regard s'est vidé ; personne ne bouge")],
       [c("Oui, Honoré.", "rosalie"), c("C'est moi, Papa. Camille.", "camille")]),
     n("rosalie", [l("camille", "Oui, Honoré. Tout de suite.", "triste", "sourit", "joue le jeu, le cœur en miettes")], retenir=["mensonge_doux"]),
     n("camille", [l("camille", "C'est moi, Papa. C'est Camille.", "triste", "", "doucement"), l("honore", "Camille est sur un toit. Il faut que j'y retourne avec la barque.", "inquiet", "", "il se lève, perdu")], retenir=["verite_dure", "barque"]))

conv("wendell",
     n("debut", [l("wendell", "Règle numéro un : quand je monte dans l'aigu, tout le monde lève la tête. C'est là que tu travailles.", "amuse", "montre_du_doigt", "le grand jeu")],
       [c("Et la règle numéro deux ?", "deux"), c("Tu m'en veux ?", "veux"), c("Tu as des ennuis, Wendell ?", "ennuis")]),
     n("deux", [l("camille", "Et la règle numéro deux ?", "amuse", "", "joue avec lui"), l("wendell", "Ne vole jamais quelqu'un qui danse. Ça porte malheur, et ça gâche le morceau.", "amuse", "rit", "rire")],
       [c("Tu m'en veux ?", "veux"), c("Je suis prête.", "pret")]),
     n("veux", [l("camille", "Tu m'en veux ?", "inquiet", "", "au détour d'une phrase"),
                l("wendell", "J'ai joué à ta fenêtre pendant un mois. Tu étais déjà partie. Le voisin, lui, m'en veut encore.", "triste", "sourit", "sourire qui ne tient pas")],
       [c("J'aurais dû te prévenir.", "prevenir"), c("Il ne faut pas m'attendre.", "attendre")]),
     n("prevenir", [l("camille", "J'aurais dû te prévenir.", "triste", "", "sincère"), l("wendell", "Oui. Bon. C'est dit. On n'en fait pas une chanson.", "chaleureux", "hoche_la_tete", "essuie ça d'un geste")], vers="pret", retenir=["wendell_apaise"]),
     n("attendre", [l("camille", "Il ne faut pas m'attendre, Wendell.", "neutre", "detourne_le_regard", "froide par honte"), l("wendell", "Je sais. J'ai arrêté. Enfin, j'arrête demain.", "triste", "hausse_les_epaules", "blague ratée")], vers="pret"),
     n("ennuis", [l("camille", "Tu as des ennuis, Wendell ?", "inquiet", "", "le connaît par cœur"), l("wendell", "Moi ? J'ai des amis à qui je dois de l'argent. Ce n'est pas pareil : eux, ils prennent des nouvelles.", "inquiet", "detourne_le_regard", "léger, sue un peu")],
       [c("Combien ?", "combien"), c("On en parlera après.", "pret")], retenir=["wendell_dettes"]),
     n("combien", [l("camille", "Combien ?", "neutre", "", "directe"), l("wendell", "Assez pour que tu fasses cette tête-là. Allez. On joue.", "amuse", "", "ferme la porte")], vers="pret"),
     n("pret", [l("wendell", "Quand tu entends la note qui dure, tu disparais. Moi, je la tiens tant que je peux.", "chaleureux", "", "plus grave ; il parle d'autre chose aussi")]))

conv("jo_toit",
     n("debut", [l("jo", "On a semé des vrais policiers ! Tu as vu mon saut ? Dis que tu as vu mon saut.", "amuse", "rit", "essoufflée, ivre de joie")],
       [c("Il était parfait.", "parfait"), c("Tu aurais pu te tuer.", "tuer"), c("Montre ce que tu as pris.", "pris")]),
     n("parfait", [l("camille", "Il était parfait.", "chaleureux", "sourit", "malgré elle"), l("jo", "Je le savais. Demain je saute la rue Royale.", "amuse", "", "elle le pense")], vers="porte", retenir=["jo_encouragee"]),
     n("tuer", [l("camille", "Tu aurais pu te tuer.", "agace", "", "la peur sort en colère"), l("jo", "Toi aussi. Tu as sauté la première.", "bougon", "croise_les_bras", "vexée")], vers="porte", retenir=["jo_grondee"]),
     n("pris", [l("camille", "Montre ce que tu as pris.", "neutre", "", "professionnelle")], vers="porte"),
     n("porte", [l("jo", "Un portefeuille. Quarante dollars, et une photo. Un monsieur avec un bébé.", "neutre", "reflechit", "ralentit en le disant")],
       [c("On garde l'argent, on rend le reste.", "rend"), c("On rend tout.", "tout"), c("La photo, tu la jettes.", "jette")]),
     n("rend", [l("camille", "On garde l'argent. Le reste, on le glisse dans une boîte aux lettres.", "neutre", "", "la règle de la maison"), l("jo", "C'est ce qu'Honoré dit. Ça fait qu'on est gentils ?", "neutre", "", "vraie question")],
       [c("Ça fait qu'on dort.", "dort"), c("Non.", "non")], retenir=["regle_maison"]),
     n("tout", [l("camille", "On rend tout.", "neutre", "", "décide"), l("jo", "Alors on a couru pour rien ?", "surpris", "", "outrée")],
       [c("On a couru ensemble.", "ensemble"), c("Oui. Retiens-le.", "non")], retenir=["portefeuille_rendu"]),
     n("jette", [l("camille", "La photo, tu la jettes. On ne regarde jamais les photos.", "neutre", "detourne_le_regard", "vieille leçon, voix d'Honoré"), l("jo", "Toi, tu les regardes. Je t'ai vue.", "neutre", "", "tranquille")], vers="fin", retenir=["jo_endurcie"]),
     n("dort", [l("camille", "Ça fait qu'on dort.", "triste", "", "pas sûre")], vers="fin"),
     n("non", [l("camille", "Non. Ça ne fait pas ça.", "triste", "secoue_la_tete", "honnête")], vers="fin", retenir=["jo_doute"]),
     n("ensemble", [l("camille", "On a couru ensemble. Ce n'est pas rien.", "chaleureux", "", "tendre")], vers="fin", retenir=["jo_attachee"]),
     n("fin", [l("jo", "Elias dit que quelqu'un l'a vendu. Il dit qu'il saura qui. Tu crois qu'on le reconnaît, quelqu'un comme ça ?", "neutre", "", "regarde les toits, sans malice")],
       [c("Non. C'est ça, le pire.", "pire"), c("Descends, il est tard.", "tard")]),
     n("pire", [l("camille", "Non. C'est ça, le pire.", "triste", "detourne_le_regard", "presque un aveu")], retenir=["presque_avoue_jo"]),
     n("tard", [l("camille", "Descends. Il est tard.", "neutre", "", "coupe court"), l("jo", "Il est cinq heures.", "neutre", "", "la regarde")], retenir=["jo_a_vu_silence"]))

conv("nora",
     n("debut", [l("nora", "Ne te retourne pas. Donne à manger aux pigeons, tu fais ça très bien.", "neutre", "", "voix égale, assise dos à dos"),
                 l("camille", "Notre accord, c'était huit ans. Il est fini.", "agace", "", "glacée"),
                 l("nora", "Notre accord, c'était : personne d'autre ne meurt. Il court toujours.", "neutre", "", "sans hausser le ton")],
       [c("Que voulez-vous ?", "veut"), c("Vous m'aviez promis pour Elias.", "promis"), c("Je me lève et je m'en vais.", "part")]),
     n("promis", [l("camille", "Vous m'aviez promis qu'il ne ferait pas de prison.", "agace", "", "la vieille plaie"),
                  l("nora", "Je l'ai demandé. On m'a dit non. J'ai signé quand même. Tu vois, moi aussi je dors mal.", "triste", "detourne_le_regard", "vraie")], vers="veut", retenir=["nora_humaine"]),
     n("part", [l("nora", "Vas-y. Elias est à vingt mètres, sur le toit d'en face. Il a une vue magnifique.", "neutre", "", "pas fière d'elle")], vers="veut", retenir=["nora_menace"]),
     n("veut", [l("camille", "Que voulez-vous ?", "mefiant", "", "vaincue pour l'instant"),
                l("nora", "Un dernier coup se prépare. Je veux savoir où, avant. Pour que personne n'y reste, cette fois.", "neutre", "", "sincère et menaçante")],
       [c("Je ne vends plus personne.", "refus"), c("Et si je dis oui ?", "oui"), c("Qui était l'homme de 2018 ?", "gardien")]),
     n("gardien", [l("camille", "L'homme de 2018. Comment s'appelait-il, vraiment ?", "triste", "", "n'a jamais osé demander"),
                   l("nora", "Paul. Il faisait des mots croisés la nuit. Sa femme habite toujours rue Dumaine.", "triste", "", "l'ami perdu")],
       [c("Je ne vends plus personne.", "refus"), c("Et si je dis oui ?", "oui")], retenir=["sait_paul", "veuve_paul"]),
     n("refus", [l("camille", "Je ne vends plus personne.", "agace", "", "ferme"), l("nora", "Alors prie pour qu'ils soient prudents. Moi, j'ai essayé la prière : ça ne prend pas les appels.", "neutre", "", "se lève")], retenir=["nora_refusee"]),
     n("oui", [l("camille", "Et si je dis oui ?", "inquiet", "", "se déteste"), l("nora", "Alors ils iront en prison vivants. C'est tout ce que j'ai à offrir. C'est déjà beaucoup.", "neutre", "", "honnête")], retenir=["nora_entrouverte"]))

conv("elias",
     n("debut", [l("elias", "Tu regardes toujours les sorties en premier.", "chaleureux", "", "derrière elle ; doux"), l("camille", "Elias.", "surpris", "se_retourne", "un souffle")],
       [c("Tu as maigri.", "maigri"), c("Je voulais venir te voir.", "voir"), c("(Se taire)", "tait")]),
     n("maigri", [l("camille", "Tu as maigri.", "triste", "", "bête et vrai"), l("elias", "La cuisine de Célestine s'en occupe. Elle a un plan, avec des dates.", "amuse", "sourit", "sourire rare")], vers="prison"),
     n("voir", [l("camille", "Je voulais venir te voir. J'ai pris le billet trois fois.", "triste", "", "vrai"), l("elias", "Je sais. Le bureau des visites notait les annulations. J'aimais bien les lire.", "triste", "", "sans reproche ; c'est pire")], vers="prison", retenir=["elias_annulations"]),
     n("tait", [l("elias", "Ça va. J'ai appris à aimer le silence. Le tien était le mieux.", "chaleureux", "", "tendre")], vers="prison"),
     n("prison", [l("elias", "Sept ans, c'est long. Alors j'ai fait une liste. Six personnes connaissaient l'heure et la porte.", "neutre", "reflechit", "calme ; d'un calme travaillé"),
                  l("elias", "J'ai rayé Honoré. J'ai rayé Célestine. J'ai rayé ton nom en premier.", "chaleureux", "", "un cadeau")],
       [c("C'était moi.", "aveu"), c("Pourquoi le mien en premier ?", "pourquoi"), c("Et Wendell ?", "wendell"), c("Laisse cette liste, Elias.", "laisse")]),
     n("pourquoi", [l("camille", "Pourquoi le mien en premier ?", "triste", "", "il ne faut pas demander"), l("elias", "Parce que sinon, je n'aurais pas tenu.", "triste", "", "nu")],
       [c("C'était moi.", "aveu"), c("(Prendre sa main)", "main"), c("Laisse cette liste, Elias.", "laisse")]),
     n("wendell", [l("camille", "Et Wendell ?", "inquiet", "", "les mots sont sortis tout seuls"),
                   l("elias", "Wendell avait des dettes, déjà. Et il ne me regarde plus dans les yeux. Je n'ai pas rayé Wendell.", "mefiant", "detourne_le_regard", "douloureux")],
       [c("Ce n'est pas lui.", "innocent"), c("C'était moi.", "aveu"), c("(Se taire)", "accuse")]),
     n("innocent", [l("camille", "Ce n'est pas lui.", "agace", "", "trop vite"), l("elias", "Tu as l'air sûre.", "mefiant", "", "la regarde pour la première fois")],
       [c("C'était moi.", "aveu"), c("Je le connais, c'est tout.", "laisse")], retenir=["elias_intrigue"]),
     n("accuse", [l("elias", "Voilà. Toi aussi, tu y as pensé.", "triste", "hoche_la_tete", "soulagé de ne pas être seul ; terrible")], vers="fin", retenir=["wendell_accuse"]),
     n("main", [l("elias", "Tu as les mains froides. Comme avant.", "chaleureux", "sourit", "ferme les yeux")], vers="fin", retenir=["elias_proche"]),
     n("laisse", [l("camille", "Laisse cette liste, Elias.", "triste", "", "supplie sans en avoir l'air"), l("elias", "Donne-moi autre chose à tenir, et je la laisse.", "chaleureux", "", "à peine une blague")], vers="fin", retenir=["elias_liste"]),
     n("aveu", [l("camille", "C'était moi. L'heure, la porte. C'était moi.", "triste", "", "tout sort d'un coup"), l("elias", "…", "surpris", "", "long silence ; la fanfare, au loin"),
                l("elias", "Répète-le. Pas pour me faire mal. Pour que je sois sûr de l'avoir entendu.", "triste", "", "voix blanche")],
       [c("Un homme était mort. J'ai eu peur.", "raison"), c("On m'avait promis que tu n'irais pas.", "promesse"), c("C'était moi.", "nue")], retenir=["elias_sait"]),
     n("raison", [l("camille", "Un homme était mort, Elias. J'ai eu peur qu'il y en ait un autre.", "triste", "", "ne s'excuse pas"), l("elias", "Moi aussi, j'avais peur. Je t'attendais pour en parler.", "triste", "", "brisé")], vers="parti", retenir=["aveu_raison"]),
     n("promesse", [l("camille", "On m'avait promis que tu n'irais pas en prison.", "triste", "", "dérisoire"), l("elias", "Et tu les as crus. Toi. La meilleure menteuse que j'aie connue.", "agace", "secoue_la_tete", "un rire sans joie")], vers="parti", retenir=["aveu_promesse"]),
     n("nue", [l("camille", "C'était moi.", "triste", "", "rien d'autre"), l("elias", "Merci.", "triste", "", "à peine audible")], vers="parti", retenir=["aveu_nu"]),
     n("parti", [l("elias", "Ne me suis pas. Je ne sais pas encore qui je suis, ce soir.", "triste", "se_retourne", "s'éloigne")]),
     n("fin", [l("elias", "Reste jusqu'à la fin du morceau. Tu partais toujours avant.", "chaleureux", "", "s'assoit à côté d'elle")],
       [c("Je reste.", "reste"), c("Je dois rentrer.", "rentre")]),
     n("reste", [l("camille", "Je reste.", "chaleureux", "", "et c'est à la fois vrai et un mensonge")], retenir=["elias_proche", "restee"]),
     n("rentre", [l("camille", "Je dois rentrer.", "triste", "detourne_le_regard", "fuit"), l("elias", "Bien sûr.", "triste", "sourit", "comme avant")], retenir=["partie_avant"]))

# ------------------------------------------------------------------ gens de la rue (E devant n'importe qui) ; « passant » n'est ni homme ni femme : les textes conviennent aux deux
conv("rue_1", n("debut", [l("passant", "Bonjour ! Vous cherchez quelque chose ?", "chaleureux", "sourit")],
                [c("Un bon endroit où manger ?", "manger"), c("C'est à vendre, par ici ?", "vendre"), c("Non, je me promène.", "promene")]),
     n("manger", [l("camille", "Un bon endroit où manger ?"), l("passant", "Suivez votre nez. S'il y a la queue et pas de nappe, c'est là.", "amuse", "rit")], [c("Merci !", "merci"), c("Vous êtes d'ici ?", "ici")]),
     n("vendre", [l("camille", "C'est à vendre, par ici ?"), l("passant", "Tout est à vendre. Un monsieur Delery achète des rues entières. Très poli, paraît-il.", "mefiant", "hausse_les_epaules")], [c("Et ceux qui y vivent ?", "vivent"), c("Merci.", "merci")], retenir=["rumeur_delery"]),
     n("vivent", [l("camille", "Et ceux qui y vivent ?"), l("passant", "Certains pleurent. D'autres signent en courant. Demandez à une maison inondée ce qu'elle vaut.", "neutre", "reflechit")]),
     n("promene", [l("camille", "Non, je me promène."), l("passant", "Alors vous avez tout compris à cette ville.", "chaleureux", "hoche_la_tete")], [c("Vous êtes d'ici ?", "ici"), c("Bonne journée.", "merci")]),
     n("ici", [l("camille", "Vous êtes d'ici ?"), l("passant", "Depuis toujours. L'eau monte, on reste.", "neutre", "hausse_les_epaules")]),
     n("merci", [l("passant", "Bonne promenade !", "chaleureux", "salut")]))
conv("rue_2", n("debut", [l("passant", "Quelle chaleur. On se croirait déjà dans l'orage.", "neutre", "soupire")],
                [c("Un ouragan est annoncé ?", "ouragan"), c("Vous partirez ?", "partir"), c("Courage !", "courage")]),
     n("ouragan", [l("camille", "Un ouragan est annoncé ?", "inquiet"), l("passant", "Il s'appelle Solange. On leur donne des noms de tante, ça ne les rend pas plus aimables.", "amuse", "secoue_la_tete")], [c("Vous partirez ?", "partir"), c("Prenez soin de vous.", "courage")]),
     n("partir", [l("camille", "Vous partirez ?"), l("passant", "En 2005, on a fermé pour trois jours. On a rouvert un an après. Cette fois, je reste.", "triste", "")],
       [c("Où étiez-vous, en 2005 ?", "ou"), c("Bon courage.", "courage")]),
     n("ou", [l("camille", "Où étiez-vous, en 2005 ?"), l("passant", "Sur un pont, avec un chat et une vieille dame que je ne connaissais pas. On s'écrit encore.", "chaleureux", "sourit")], retenir=["souvenir_pont"]),
     n("courage", [l("passant", "Restez à l'ombre !", "chaleureux", "salut")]))
conv("rue_3", n("debut", [l("passant", "Oui ? Je suis un peu en retard…", "neutre", "")],
                [c("Une seule question.", "question"), c("Je ne vous retiens pas.", "file")]),
     n("question", [l("camille", "Une seule question, promis."), l("passant", "Allez-y, mais vite.", "amuse", "hoche_la_tete")], [c("À quelle heure joue la fanfare ?", "fanfare"), c("La fête aura lieu, dimanche ?", "fete")]),
     n("fanfare", [l("camille", "À quelle heure joue la fanfare ?"), l("passant", "Quand elle est réveillée. Et surveillez votre sac : on m'a pris le mien pendant un solo.", "amuse", "montre_du_doigt")]),
     n("fete", [l("camille", "La fête aura lieu, dimanche ?"), l("passant", "On a dansé après chaque enterrement, ici. Ce n'est pas un peu de vent qui va nous arrêter.", "chaleureux", "sourit")]),
     n("file", [l("passant", "C'est gentil. Bonne journée !", "chaleureux", "salut")]))
conv("rue_revu", n("debut", [l("passant", "Tiens, encore vous ! Vous vous plaisez ici ?", "chaleureux", "sourit")],
                   [c("Je suis née ici.", "oui"), c("Je ne sais pas encore.", "bof"), c("À bientôt !", "fin")]),
     n("oui", [l("camille", "Je suis née ici."), l("passant", "Alors vous rentrez. Ce n'est jamais simple, de rentrer.", "chaleureux", "hoche_la_tete")]),
     n("bof", [l("camille", "Je ne sais pas encore."), l("passant", "La ville non plus ne sait pas encore, pour vous.", "neutre", "hoche_la_tete")]),
     n("fin", [l("passant", "À bientôt !", "chaleureux", "salut")]))
conv("rue_musicien", n("debut", [l("musicien", "Une demande spéciale ? Je joue tout, sauf les airs tristes. Enfin… pas avant la nuit.", "amuse", "")],
                       [c("Un air triste, alors.", "triste"), c("Quelque chose de gai !", "gai"), c("Vous connaissez Wendell ?", "wendell")]),
     n("triste", [l("camille", "Un air triste, alors."), l("musicien", "Il y en a un que je tiens de ma mère. On ne le joue qu'à quelqu'un qui revient.", "triste", "")]),
     n("gai", [l("camille", "Quelque chose de gai !", "amuse"), l("musicien", "Ça, c'est mon métier.", "chaleureux", "sourit")]),
     n("wendell", [l("camille", "Vous connaissez Wendell ?"), l("musicien", "Tout le monde connaît Wendell. Surtout les gens à qui il doit de l'argent.", "amuse", "")], [c("À qui, par exemple ?", "dettes"), c("Jouez quelque chose de gai.", "gai")], retenir=["wendell_dettes"]),
     n("dettes", [l("camille", "À qui, par exemple ?", "inquiet"), l("musicien", "Je joue de la musique, moi. Je ne donne pas les noms.", "mefiant", "")]))
conv("rue_police", n("debut", [l("police", "Bonjour, madame. Tout va bien ?", "neutre", "")],
                     [c("Tout va bien, merci.", "bien"), c("Le quartier est-il sûr, la nuit ?", "nuit"), c("Vous cherchez quelqu'un ?", "cherche")]),
     n("bien", [l("camille", "Tout va bien, merci.", "neutre", "", "un peu trop aimable"), l("police", "Gardez votre sac devant vous. Bonne journée.", "neutre", "hoche_la_tete")]),
     n("nuit", [l("camille", "Le quartier est-il sûr, la nuit ?"), l("police", "Là où il y a de la musique, oui. Quand elle s'arrête, rentrez.", "neutre", "")]),
     n("cherche", [l("camille", "Vous cherchez quelqu'un ?"), l("police", "Une gamine qui court vite. Vous n'auriez rien vu ?", "mefiant", "reflechit")], [c("Non, désolée.", "menti"), c("Elle est partie vers le fleuve.", "fleuve")]),
     n("menti", [l("camille", "Non, désolée."), l("police", "C'est ce que tout le monde répond, dans cette rue.", "neutre", "soupire")], retenir=["couvre_jo"]),
     n("fleuve", [l("camille", "Elle est partie vers le fleuve.", "neutre", "", "ment sans ciller"), l("police", "Merci. Ça me change.", "chaleureux", "salut")], retenir=["couvre_jo", "police_egaree"]))

# Qui dit quoi dans la rue : première règle qui convient ; « revu » : on lui a déjà parlé.
RUE = [{"personnage": "Police", "conv": ["rue_police"]}, {"objet": ["saxophone", "trompette", "trombone", "soubassophone", "grosse_caisse", "caisse_claire", "banjo", "guitare", "violon", "accordeon",
                                                                    "clarinette", "washboard", "contrebasse"], "conv": ["rue_musicien"]},
       {"conv": ["rue_1", "rue_2", "rue_3"], "revu": ["rue_revu"]}]


# Héros masculin (réglage « Personnage » du menu, vc.personnage = 1) : même histoire, « Rémy » ; le prénom est remplacé partout, les accords par cette table
# (texte écrit pour Camille -> texte pour Rémy). Le résultat va dans le champ « texte_h », seulement quand il diffère.
HOMME = "Rémy"
ACCORDS = {
    "« Je suis vivante. » Trois mots. Même Wendell y serait arrivé.": "« Je suis vivant. » Trois mots. Même Wendell y serait arrivé.",
    "…Camille. Ma petite. Tu es en retard pour le dîner.": "…Rémy. Mon grand. Tu es en retard pour le dîner.",
    "Dans un car. J'ai eu peur, et je suis partie.": "Dans un car. J'ai eu peur, et je suis parti.",
    "Elle ne répond pas. Quand moi je ne réponds pas, on dit que j'ai fait une bêtise.": "Il ne répond pas. Quand moi je ne réponds pas, on dit que j'ai fait une bêtise.",
    "Je le ferai seule.": "Je le ferai seul.",
    "Seule. Huit ans, et elle n'a appris aucun autre mot.": "Seul. Huit ans, et il n'a appris aucun autre mot.",
    "Rosalie, ressers la petite. Elle a fait un long voyage.": "Rosalie, ressers le petit. Il a fait un long voyage.",
    "J'ai joué à ta fenêtre pendant un mois. Tu étais déjà partie. Le voisin, lui, m'en veut encore.": "J'ai joué à ta fenêtre pendant un mois. Tu étais déjà parti. Le voisin, lui, m'en veut encore.",
    "Je suis prête.": "Je suis prêt.",
    "Toi aussi. Tu as sauté la première.": "Toi aussi. Tu as sauté le premier.",
    "Toi, tu les regardes. Je t'ai vue.": "Toi, tu les regardes. Je t'ai vu.",
    "Et tu les as crus. Toi. La meilleure menteuse que j'aie connue.": "Et tu les as crus. Toi. Le meilleur menteur que j'aie connu.",
    "Je suis née ici.": "Je suis né ici.",
    "Bonjour, madame. Tout va bien ?": "Bonjour, monsieur. Tout va bien ?",
    "Non, désolée.": "Non, désolé.",
}


def pour_homme():
    """Ajoute « texte_h » aux répliques et aux choix qui changent ; rend les accords de la table restés sans emploi."""
    pris = set()
    for v in CONV.values():
        for d in v["noeuds"].values():
            for x in list(d["lignes"]) + list(d.get("choix", [])):
                pris.add(x["texte"])
                h = ACCORDS.get(x["texte"], x["texte"]).replace("Camille", HOMME)
                if h != x["texte"]:
                    x["texte_h"] = h
    return [t for t in ACCORDS if t not in pris]


def controle():
    """Impasses, cibles inconnues, nœuds inaccessibles, identifiants en double, souvenirs attendus que rien n'écrit."""
    maux, vus, ecrits, attendus = [], {}, set(), set()
    for k, v in CONV.items():
        N = v["noeuds"]
        atteints, pile, fin = set(), [v["debut"]], False
        while pile:
            x = pile.pop()
            if x in atteints:
                continue
            if x not in N:
                maux.append(f"{k} : nœud inconnu {x}")
                continue
            atteints.add(x)
            d = N[x]
            ecrits |= set(d.get("retenir", ()))
            ch = d.get("choix", [])
            fin |= not ch and "vers" not in d
            if ch and "vers" in d:
                maux.append(f"{k}/{x} : choix et suite à la fois")
            if ch:
                surs = [y for y in ch if not y.get("si") and not y.get("sauf")]
                if len(surs) < 2:
                    maux.append(f"{k}/{x} : moins de deux choix toujours offerts")
                if len(ch) > 5:
                    maux.append(f"{k}/{x} : plus de cinq choix")
                if x == "sujets" and not any(y.get("une_fois") is False for y in ch):
                    maux.append(f"{k}/{x} : aucun choix permanent, impasse possible")
            for y in ch:
                attendus |= set(y.get("si", ())) | set(y.get("sauf", ()))
                if len(y["texte"]) > 52:
                    maux.append(f"{k}/{x} : choix trop long « {y['texte']} »")
            pile += [y["vers"] for y in ch] + ([d["vers"]] if "vers" in d else [])
        maux += [f"{k} : nœud jamais atteint {x}" for x in N if x not in atteints]
        if not fin:
            maux.append(f"{k} : ne finit jamais")
        if not any(d.get("choix") for d in N.values()):
            maux.append(f"{k} : aucun choix")
        for x, d in N.items():
            for r in d["lignes"]:
                if r["id"] in vus:
                    maux.append(f"identifiant en double {r['id']}")
                vus[r["id"]] = r
                if r["qui"] not in QUI or r["geste"] not in GESTES:
                    maux.append(f"{r['id']} : personnage ou geste inconnu")
                if len(r["texte"]) > 150:
                    maux.append(f"{r['id']} : sous-titre trop long ({len(r['texte'])} signes)")
    maux += [f"souvenir attendu que rien n'écrit : {x}" for x in attendus - ecrits]
    for r in RUE:
        maux += [f"rue : conversation inconnue {x}" for x in r["conv"] + r.get("revu", []) if x not in CONV]
    return maux, vus


if __name__ == "__main__":
    maux, vus = controle()
    maux += [f"accord sans réplique : {t}" for t in pour_homme()]
    if "--voix" in sys.argv:
        for r in vus.values():
            print(r["id"], r["qui"], r["jeu"], r["texte"], sep="\t")
    print(f"{len(CONV)} conversations, {len(vus)} répliques, {sum(len(r['texte'].split()) for r in vus.values())} mots, "
          f"{sum(len(d.get('choix', [])) for v in CONV.values() for d in v['noeuds'].values())} choix")
    for m in maux:
        print("DÉFAUT", m)
    if maux:
        sys.exit(1)
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    SORTIE.write_text(json.dumps({"_note": "Écrit par tools/ecrit_recit.py : ne pas corriger à la main.", "noms": QUI, "nom_h": HOMME, "rue": RUE, "conversations": CONV}, ensure_ascii=False, indent=1), encoding="utf-8")
