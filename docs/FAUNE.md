# Faune de la grande carte

Demande du 26/12 : « ajoute les animaux locaux à chaque zone ». Époque : 1920-1926. Détail complet (nom latin, effectif, groupe, heures, saison, habitat, comportement, réaction au joueur, sons, chasse ou pêche, danger, modèle) : couche `comportements_faune` de `monde/zones/*/ambiance.json` ; campagne entre les zones : `monde/commun/faune_campagne.json`. Modèles à obtenir : clé `animaux` de `monde/commun/modeles_manquants.json`.

806 entrées, 336 espèces ou groupes d'espèces distincts.

## Ce qu'il faut savoir

- **‡ liberté de jeu** : l'animal n'est pas à sa place ou pas en cette saison ; il est gardé, avec l'espèce locale proposée (liste plus bas). **†** : rare, à traiter en découverte.
- Le nord est un pays de fiction qui mêle Rocheuses (hautes montagnes, terres rouges, gorges), côte du Pacifique (fjords, forêt des géants) et Appalaches (monts de la Brume). Ces bêtes sont justes pour ce paysage, pas pour la Louisiane.
- Effectifs : ordres de grandeur pour le jeu, pas des recensements. En 1926 la chasse avait déjà très réduit cerfs, dindons, castors, loups et aigrettes : le jeu en montre plus que la réalité, sinon on ne verrait rien.
- Écartés comme anachroniques ou éteints : ragondin (vers 1938), héron garde-bœufs (après 1950), coyote en Louisiane (début des années 1950), fourmi de feu rouge (années 1930), gecko des maisons (signalé à La Nouvelle-Orléans en 1945), pigeon voyageur (éteint en 1914), perruche de Caroline (disparue vers 1920), étourneau (arrivé seulement vers la fin des années 1920).
- **Chasse** (plus tard, lot A2) : la mention « bête d'un habitant » signale un délit plutôt qu'un gibier ; « protégé depuis 1918 » renvoie à la loi fédérale sur les oiseaux migrateurs (braconnage possible). Chiens, chats et oiseaux en cage ne rapportent rien : qu'ils puissent ou non être visés reste à décider.
- **Danger** : aucune bête n'attaque le promeneur qui garde ses distances, sauf les piqûres et les oies. Les grandes bêtes et les serpents venimeux portent `si_provoque` pour la chasse. Jusqu'ici le bayou était « décor vivant, aucun danger » : à confirmer.

## Liberté de jeu

| Zone | Dans le jeu | Pourquoi | Espèce locale |
|---|---|---|---|
| 1 Hautes montagnes | marmotte | éveillée en plein hiver (elle hiberne d'octobre à mai) | pika ou lagopède, actifs l'hiver |
| 2 Fjords | loutre de mer | presque disparue en 1926 (1 000 à 2 000 animaux dans tout le Pacifique Nord vers 1911, chasse interdite) | loutre de rivière, qui pêche aussi en mer |
| 2 Fjords | macareux | les colonies sont vides à la fin de l'automne (oiseaux en mer) | guillemot, cormoran pélagique, au large et sur les écueils |
| 7 Grand lac | orignal | très au sud de son aire | cerf de Virginie, qui vient brouter les nénuphars dans l'eau |
| 7 Grand lac | huard | ne niche que dans le Nord : hiverne seulement dans le Sud | grèbe à bec bigarré |
| 9 Prairies fleuries | bison | plus aucun bison libre dans la région en 1926 (quelques réserves seulement) | bœufs de ranch ; comme grande bête sauvage, le cerf de Virginie |
| 9 Prairies fleuries | chien de prairie | bête des Grandes Plaines, absente de Louisiane | gaufre (rat à poches) et lapin à queue blanche |
| 9 Prairies fleuries | monarque | les grands rassemblements sur un arbre sont ceux de l'hiver au Mexique et en Californie ; au printemps les monarques passent dispersés | passage de monarques isolés, porte-queues et abeilles sur les asclépiades |

Le pin parasol signalé aux plages est une plante (méditerranéenne) : son équivalent local est le pin des marais ou le pin à encens ; la flore n'a pas été modifiée ici.

## 1. Hautes montagnes (hiver)

Hiver : reptiles, amphibiens et insectes volants absents.

- **Mammifères** : mouflon, chèvre des neiges, marmotte ‡, renard, lynx du Canada, pika, lièvre d'Amérique, hermine, martre d'Amérique, carcajou, loup gris †, grizzly.
- **Oiseaux** : aigle royal, lagopède, grand corbeau, cassenoix d'Amérique, mésangeai du Canada, mésanges, tétras sombre, cincle d'Amérique.
- **Poissons** : touladi et omble de lac, lotte.
- **Insectes** : puces des neiges.
- **Bêtes domestiques** : mules, chiens de traîneau et de secours.
- **À craindre** : carcajou, loup gris, grizzly.

Spectacles :

- Les chèvres des neiges immobiles sur une paroi, à l'aube rose.
- La meute de loups en file sur la neige du lac, puis ses hurlements la nuit.
- La tanière du grizzly : une haleine qui fume sous le surplomb ; l'approcher est le plus grand risque de la zone.
- Deux béliers mouflons qui se heurtent : le choc s'entend à 500 m.

## 2. Fjords (fin d'automne)

Fin d'automne : reptiles et amphibiens endormis, insectes presque absents.

- **Mammifères** : orque, phoque commun, loutre de mer ‡, loutre de rivière, otarie de Steller, marsouin, baleine à bosse, ours noir, cerf à queue noire, loup côtier, martre d'Amérique, vison, écureuil de Douglas, rat surmulot.
- **Oiseaux** : macareux ‡, pygargue à tête blanche, grand corbeau, guillemot, cormoran, goéland à ailes grises, harles et canard arlequin, grand héron, bernaches du Canada, oies des neiges, martin-pêcheur d'Amérique, geai de Steller, roitelets et troglodytes des forêts.
- **Poissons** : saumon, hareng du Pacifique, flétan et morue du Pacifique, truite fardée et arc-en-ciel.
- **Araignées, crustacés, coquillages** : crabe dormeur, moules, étoiles de mer et anémones, limace banane.
- **Bêtes domestiques** : chiens, chats, poules et coq, chèvres, vaches et veaux.
- **À craindre** : otarie de Steller, ours noir, loup côtier.

Spectacles :

- Le passage des orques à côté de la barque, leurs souffles dans la brume.
- La fin de la montaison : saumons qui sautent, ours noirs, pygargues et corbeaux sur les carcasses.
- Les écueils aux otaries qui rugissent ; une baleine qui sort la queue au large d'un cap.
- Les vols d'oies des neiges et de bernaches très haut, vers le sud.

## 3. Forêt des géants (été)

- **Mammifères** : wapiti, ours noir, grand polatouche, écureuil, cerf à queue noire, puma, martre d'Amérique, pékan, tamia, castor de montagne.
- **Oiseaux** : chouette tachetée, grand pic, guillemot marbré, geai de Steller, roitelets et troglodytes des forêts, grive à collier et grive solitaire, gélinotte huppée.
- **Reptiles** : couleuvres (rayée, verte, roi).
- **Amphibiens** : triton rugueux, salamandres de montagne, grenouille à queue, rainettes.
- **Poissons** : truite fardée et arc-en-ciel, saumon kéta et coho †.
- **Insectes** : fourmis, moustiques, papillons de jour, sauterelles, criquets et grillons.
- **Araignées, crustacés, coquillages** : limace banane, escargots, araignées tisseuses.
- **Bêtes domestiques** : mules, chiens de chasse.
- **À craindre** : wapiti, ours noir, puma.

Spectacles :

- Une harde de wapitis qui traverse une clairière dans la brume du matin.
- Les guillemots marbrés qui filent de la cime des géants vers la mer au petit jour.
- Le polatouche qui plane d'un tronc à l'autre à la lanterne.
- L'ours noir dressé contre un tronc pourri.

## 4. Monts de la Brume (automne)

- **Mammifères** : cerf de Virginie, castor, écureuil gris, ours noir, sanglier échappé de chasse privée, lynx roux, renard gris, renard roux, raton laveur, mouffette rayée, opossum, tamia, marmotte d'Amérique, petit polatouche, lapin à queue blanche.
- **Oiseaux** : dindon sauvage, faucon pèlerin, buse à queue rousse, vautour à tête rouge, héron, gélinotte huppée, colin de Virginie, geai bleu, grand corbeau, corneille d'Amérique, grand-duc d'Amérique, chouette rayée, grand pic, mésanges, bernaches du Canada, canard colvert.
- **Reptiles** : crotale des bois †, serpent à tête cuivrée †, couleuvres (rayée, verte, roi).
- **Amphibiens** : ménopome, salamandres de montagne, crapauds.
- **Poissons** : truite, achigan (black-bass), barbue et poisson-chat.
- **Insectes** : monarque, sauterelles, criquets et grillons, guêpes et frelons, abeilles et bourdons.
- **Araignées, crustacés, coquillages** : écrevisses.
- **Bêtes domestiques** : vaches et veaux, cochons, moutons, poules et coq, mules, chevaux de selle et de trait, chiens, chats.
- **À craindre** : ours noir, sanglier échappé de chasse privée, crotale des bois, serpent à tête cuivrée, guêpes et frelons.

Spectacles :

- Une bande de dindons qui gratte les feuilles rouges.
- Le castor qui claque la queue au crépuscule.
- La ronde des vautours au-dessus de la vallée, les bernaches qui se posent sur le lac.
- Le passage des monarques sur les asters ; le brame discret et les bois des cerfs en rut.

## 5. Gorges (été)

- **Mammifères** : loutre de rivière, chauve-souris, mouflon du désert, castor, bassaris (chat à queue annelée), puma, lynx roux, mouffette tachetée †, raton laveur, écureuil des rochers, tamia, cerf mulet.
- **Oiseaux** : faucon pèlerin, grand héron, aigle royal, urubu à tête rouge, troglodyte des canyons et des cactus, cincle d'Amérique, martinet à gorge blanche, hirondelles, grand-duc d'Amérique.
- **Reptiles** : lézard à collier et lézard des palissades, crotale de l'Ouest, serpent-ratier et taureau †.
- **Amphibiens** : rainette des canyons, crapauds.
- **Poissons** : truite, saumon du Colorado et chevesne bossu.
- **Insectes** : libellules et demoiselles, papillons de jour, moustiques.
- **Araignées, crustacés, coquillages** : scorpion †, tarentule †.
- **Bêtes domestiques** : âne marron des mines, mules.
- **À craindre** : puma, crotale de l'Ouest, scorpion.

Spectacles :

- Le ruban de chauves-souris qui sort de la grotte derrière la cascade au crépuscule.
- Le piqué du faucon pèlerin, son cri renvoyé par les parois.
- Les mouflons du désert qui descendent boire.
- Les loutres qui glissent dans les vasques ; les gros poissons du canyon au bout de la ligne.

## 6. Terres rouges (été)

- **Mammifères** : mustang, coyote, lièvre à queue noire, antilocapre, cerf mulet, lapin du désert, renard nain, blaireau d'Amérique, puma, rat-kangourou, chauve-souris brune et rousse.
- **Oiseaux** : urubu à tête rouge, troglodyte des canyons et des cactus, géocoucou, aigle royal, faucon des prairies, grand corbeau, geai des pinèdes, colin écaillé et de Gambel, chevêche des terriers, engoulevent de Nuttall.
- **Reptiles** : crotale, tortue du désert †, monstre de Gila †, lézards des rochers, lézard cornu, serpent-ratier et taureau †.
- **Amphibiens** : crapaud à couteaux.
- **Insectes** : fourmis moissonneuses, sauterelles, criquets et grillons, cigales, mouches.
- **Araignées, crustacés, coquillages** : tarentule †, scorpion †.
- **Bêtes domestiques** : bœufs de ranch, moutons, chevaux de selle et de trait, mules, âne marron des mines, chiens de berger et de ferme, poules et coq, chèvres.
- **À craindre** : mustang, crotale, scorpion, blaireau d'Amérique, puma, monstre de Gila.

Spectacles :

- Le galop d'une harde de mustangs, l'étalon qui fait front d'abord.
- Les antilocapres lancées à pleine vitesse sur la plaine.
- Après l'orage : des centaines de crapauds à couteaux sortis de terre, un chœur assourdissant.
- Le crotale qui sonne sous une dalle ; les hurlements de coyotes au relais.

## 7. Grand lac (été)

- **Mammifères** : orignal ‡, castor, cerf de Virginie, rat musqué, loutre de rivière, vison, raton laveur, chauve-souris brune et rousse.
- **Oiseaux** : huard ‡, balbuzard, canard colvert, canard carolin, grèbe à bec bigarré, pygargue à tête blanche, grand héron, butor d'Amérique, carouge à épaulettes et quiscale, martin-pêcheur d'Amérique, hirondelles, cormoran, foulque et gallinule, bernaches du Canada, sternes.
- **Reptiles** : tortue d'eau, couleuvres d'eau, tortue serpentine †.
- **Amphibiens** : ouaouaron, grenouilles vertes et léopard.
- **Poissons** : achigan (black-bass), brochet, perchaude et crapets, barbue et poisson-chat, carpe, esturgeon †.
- **Insectes** : libellule, éphémères, moustiques, lucioles, abeilles et bourdons.
- **Araignées, crustacés, coquillages** : écrevisses.
- **Bêtes domestiques** : moutons, chats, chiens.
- **À craindre** : orignal, tortue serpentine.

Spectacles :

- L'éclosion d'éphémères au soir, les poissons qui crèvent l'eau partout.
- Le balbuzard qui plonge ; le pygargue qui lui vole sa prise au-dessus de l'île aux ruines.
- Le grand duo du soir : appel du huard et claquement de queue du castor.
- Un esturgeon qui saute, une fois, très rare.

## 8. Pinèdes et tourbières (été)

- **Mammifères** : lynx roux, cerf de Virginie, porc marron (razorback), ours noir de Louisiane †, renard gris, raton laveur, opossum, tatou à neuf bandes †, écureuil fauve, lapin à queue blanche.
- **Oiseaux** : grue du Canada, pic à face blanche, dindon sauvage, grand pic, colin de Virginie, engoulevent de Caroline, sittelle à tête brune, paruline des pins, grand-duc d'Amérique, corneille d'Amérique, urubu à tête rouge.
- **Reptiles** : tortue gaufrée, crotale diamantin †, serpent indigo †, serpent des pins †, serpent corail †, serpent à tête cuivrée †.
- **Amphibiens** : salamandre-tigre et amphiume, rainettes, grenouilles vertes et léopard, crapauds.
- **Poissons** : brochet, perchaude et crapets.
- **Insectes** : moustiques, taons et simulies, tiques et aoûtats, coccinelles et scarabées, fourmis, lucioles, cigales, papillons de jour, libellules et demoiselles.
- **Bêtes domestiques** : bœufs de trait et de débardage, mules, cochons, chiens de berger et de ferme, poules et coq.
- **À craindre** : crotale diamantin, porc marron (razorback), ours noir de Louisiane, serpent corail, serpent à tête cuivrée.

Spectacles :

- La danse des grues sur la tourbière et leur trompette au lever du jour.
- Les vieux pins à coulées de résine blanche du pic à face blanche.
- La tortue gaufrée devant son terrier et, à côté, le serpent indigo (très rare).
- Les bœufs de la scierie qui tirent les grumes.

## 9. Prairies fleuries (printemps)

Plusieurs bêtes viennent des Grandes Plaines (arrière-pays de fiction).

- **Mammifères** : bison ‡, chien de prairie ‡, cerf de Virginie, lapin à queue blanche, lièvre à queue noire †, gaufre (rat à poches), campagnol, coyote, renard roux, blaireau d'Amérique, mouffette rayée.
- **Oiseaux** : sturnelle, alouette hausse-col, faucon crécerelle, tétras des prairies, colin de Virginie, tourterelle triste, tyran à longue queue, merle-bleu de l'Est, pie-grièche, hirondelles, busard, buse à queue rousse, maubèche des champs, bécassine et bécasse †, corneille d'Amérique, carouge à épaulettes et quiscale, effraie.
- **Reptiles** : tortue-boîte †, couleuvres (rayée, verte, roi), crotale des prairies †.
- **Amphibiens** : grenouilles vertes et léopard, rainettes, crapauds.
- **Poissons** : perchaude et crapets.
- **Insectes** : monarque ‡, abeilles et bourdons, papillons de jour, coccinelles et scarabées, sauterelles, criquets et grillons, lucioles.
- **Bêtes domestiques** : cheval en liberté, bovins du ranch, chevaux de selle et de trait, mules, chiens de berger et de ferme, poules et coq, dindes de ferme, oies, cochons, moutons, chats.
- **À craindre** : bison, blaireau d'Amérique, crotale des prairies.

Spectacles :

- Le troupeau de bisons et ses veaux roux (liberté de jeu).
- L'arène des tétras des prairies à l'aube : danses et sacs orange (une seule, à découvrir).
- Le bourg de chiens de prairie qui plonge d'un coup (liberté de jeu).
- Le champ de lucioles au printemps, les papillons et les abeilles à midi.

## 10. Bayou (été)

Le ragondin encore posé par `tools/bayou_plan.py` est anachronique (arrivé vers 1938) : à remplacer par le rat musqué. Pas de coyote au bayou (arrivé au début des années 1950) : le canidé sauvage est le loup roux.

- **Mammifères** : cerf de Virginie, porc marron (razorback), raton laveur, opossum, tatou à neuf bandes †, écureuil gris, écureuil fauve, rat musqué, lapin des marais, loutre de rivière, vison, mouffette rayée †, lynx roux, renard gris, ours noir de Louisiane, loup roux, puma †.
- **Oiseaux** : grand héron, grande aigrette et aigrette neigeuse, ibis blanc, spatule rosée, chouette rayée, anhinga, canard carolin, canard brun du golfe, balbuzard, pygargue à tête blanche, urubu à tête rouge, urubu noir, milan à queue fourchue, martin-pêcheur d'Amérique, parulines des marais, cardinal rouge, moqueur polyglotte, tourterelle triste, carouge à épaulettes et quiscale, râle et talève, grand pic, pic à bec ivoire, engoulevent de Caroline, colibri à gorge rubis.
- **Reptiles** : alligator, tortue, tortue-alligator †, anole vert, couleuvres d'eau, mocassin d'eau, couleuvre roi et rayée †, tortue serpentine †.
- **Amphibiens** : ouaouaron, rainettes, grenouilles vertes et léopard, crapauds, salamandre-tigre et amphiume.
- **Poissons** : lépisosté alligator, choupique (poisson-castor), barbue et poisson-chat, perchaude et crapets, achigan (black-bass), spatulaire †.
- **Insectes** : libellules et demoiselles, moustiques, lucioles, cigales, sauterelles, criquets et grillons, abeilles et bourdons, fourmis, papillons de nuit, éphémères.
- **Araignées, crustacés, coquillages** : écrevisses, chevrettes (crevettes d'eau douce), araignées tisseuses.
- **Bêtes domestiques** : chiens catahoula, chats, poules et coq, canards de ferme, cochons, vaches et veaux, mules.
- **À craindre** : alligator, tortue-alligator, porc marron (razorback), ours noir de Louisiane, loup roux, puma, mocassin d'eau, tortue serpentine, lépisosté alligator.

Spectacles :

- L'envol de la colonie d'aigrettes (déjà construit).
- Les yeux rouges des alligators à la lanterne.
- La mère alligator qui souffle près de son nid.
- Le double coup sec du pic à bec ivoire et le hurlement d'un loup roux : les deux merveilles rares.

## 11. Delta (été)

- **Mammifères** : grand dauphin, rat musqué, loutre de rivière, vison, raton laveur, porc marron (razorback) †, cerf de Virginie †.
- **Oiseaux** : pélican brun, pélican blanc d'Amérique, ibis blanc, spatule rosée, grande aigrette et aigrette neigeuse, héron tricolore et aigrette bleue, bihoreau, grand héron, grue blanche (grue d'Amérique), râle et talève, foulque et gallinule, canard brun du golfe, sternes, mouette atricille, bec-en-ciseaux, frégate, balbuzard, carouge à épaulettes et quiscale.
- **Reptiles** : alligator, tortue à dos diamanté, couleuvres d'eau.
- **Poissons** : mulet, lépisosté alligator, tambour rouge et truite de mer, barbue de mer et de rivière.
- **Insectes** : moustiques, mouches à chevreuil, libellules et demoiselles.
- **Araignées, crustacés, coquillages** : crabe bleu, crevettes, huîtres et moules, crabe violoniste, écrevisses, araignées tisseuses.
- **Bêtes domestiques** : chiens, chats, poules et coq, vaches et veaux.
- **À craindre** : alligator, porc marron (razorback), lépisosté alligator.

Spectacles :

- L'île aux oiseaux qui se lève tout entière.
- Les dauphins qui accompagnent la barque dans les passes.
- Les grues blanches au loin sur le marais (2 à 6, rarissimes).
- Le bec-en-ciseaux qui laboure l'eau au crépuscule ; les crabes violonistes en nappe.

## 12. Route du fleuve (été)

- **Mammifères** : lapin des marais, raton laveur, opossum, mouffette rayée, renard gris, écureuil fauve, rat surmulot, chauve-souris du Brésil.
- **Oiseaux** : grande aigrette et aigrette neigeuse, cardinal rouge, geai bleu, buse à épaulettes, colin de Virginie, tourterelle triste, moqueur polyglotte, carouge à épaulettes et quiscale, corneille d'Amérique, milan du Mississippi, urubu à tête rouge, urubu noir, effraie, petit-duc maculé, engoulevent de Caroline, héron vert, martin-pêcheur d'Amérique, hirondelle noire (maisons à martinets), colibri à gorge rubis.
- **Reptiles** : serpent-ratier et taureau †, mocassin d'eau †, couleuvre roi et rayée, tortue-boîte †, alligator d'Amérique †.
- **Amphibiens** : crapauds, ouaouaron, rainettes.
- **Poissons** : barbue et poisson-chat, esturgeon †, spatulaire †, lépisosté alligator.
- **Insectes** : lucioles, moustiques, mouches, charançon du coton, cigales, sauterelles, criquets et grillons, guêpes et frelons, papillons de jour.
- **Araignées, crustacés, coquillages** : écrevisses.
- **Bêtes domestiques** : mule, chien de ferme, vaches et veaux, bœufs de trait et de débardage, chevaux de selle et de trait, cochons, poules et coq, dindes de ferme, pintades, chèvres, chats, pigeons de colombier et lapins de clapier.
- **À craindre** : mocassin d'eau, alligator d'Amérique, lépisosté alligator, guêpes et frelons.

Spectacles :

- Les attelages de mules dans la canne.
- Le soir : des milliers de lucioles sur les fossés, les chauves-souris qui sortent de la sucrerie.
- La pêche aux écrevisses dans les fossés ; un poisson-chat géant remonté du fleuve.
- Les hirondelles noires autour des calebasses, les pigeonniers de la plantation.

## 13. Garden District (printemps)

- **Mammifères** : écureuil, chauve-souris du Brésil, chauve-souris brune et rousse, opossum, raton laveur, rat noir.
- **Oiseaux** : colibri, geai bleu, moqueur polyglotte, cardinal rouge, tourterelle triste, merle d'Amérique †, hirondelle noire (maisons à martinets), martinet ramoneur, moineau domestique, pigeon biset.
- **Reptiles** : anole vert, couleuvre verte †.
- **Amphibiens** : crapauds, rainettes.
- **Insectes** : papillon, lucioles, abeilles et bourdons, papillons de nuit, cigales, moustiques, blattes américaines, termites.
- **Araignées, crustacés, coquillages** : escargots.
- **Bêtes domestiques** : chat, chien tenu ou en jardin, oiseaux en cage (serin, perroquet), chevaux de voiture, mules.

Spectacles :

- Les martinets ramoneurs qui tourbillonnent puis s'engouffrent dans une cheminée.
- Les colibris devant les glycines.
- Le moqueur qui chante la nuit et houspille le chat.
- Les réverbères : papillons de nuit, chauves-souris, essaims de termites de printemps.

## 14. Vieux Carré (été)

- **Mammifères** : chauve-souris, rat surmulot, rat noir, souris grise.
- **Oiseaux** : pigeon, moineau, mouette atricille, pélican brun, martinet ramoneur, engoulevent d'Amérique, hirondelle noire (maisons à martinets), moqueur polyglotte, cardinal rouge †.
- **Reptiles** : anole vert.
- **Amphibiens** : crapauds.
- **Poissons** : barbue et poisson-chat.
- **Insectes** : blattes américaines, mouches, moustiques, termites, lucioles, papillons de jour.
- **Araignées, crustacés, coquillages** : araignées tisseuses, crabe bleu, écrevisses.
- **Bêtes domestiques** : mule, chien, chat, poules et coq, oiseaux en cage (serin, perroquet), chevaux de police et d'attelage.

Spectacles :

- L'envol des pigeons sur la place aux cloches de la cathédrale.
- Les engoulevents qui vrombissent au-dessus des toits au soir.
- Le marché : crabes et écrevisses qui grouillent dans les paniers, perroquet qui interpelle.
- La mule qui attend, les moineaux sur le crottin, les chats sur les rebords.

## 15. Plages (été)

- **Mammifères** : grand dauphin, lapin à queue blanche †, raton laveur †.
- **Oiseaux** : sternes, pluviers et bécasseaux, pélican brun, bec-en-ciseaux, mouette atricille, huîtrier d'Amérique, grande aigrette et aigrette neigeuse, balbuzard, frégate, grand héron, hirondelles, quiscale des marais, merle-bleu de l'Est †.
- **Reptiles** : tortue caouanne, tortue de Kemp †, anole vert, couleuvres (rayée, verte, roi) †, tortue à dos diamanté †.
- **Poissons** : tambour rouge et truite de mer, tarpon, pompano et poissons de rouleau, mulet, requin bouledogue, raie pastenague.
- **Insectes** : moustiques, brûlots et taons, sauterelles, criquets et grillons.
- **Araignées, crustacés, coquillages** : crabe fantôme, crabe bleu, crevettes, bernard-l'ermite, donax et limule, méduses et physalie, huîtres et moules.
- **Bêtes domestiques** : vaches et veaux, cochons, chiens, chats, poules et coq.
- **À craindre** : requin bouledogue, raie pastenague, méduses et physalie.

Spectacles :

- La tortue caouanne qui monte pondre sous la lune.
- Les bonds d'argent des tarpons dans la passe.
- Les bécasseaux qui courent avec la vague, les crabes fantômes à la lanterne.
- L'échouage de physalies bleues ; un aileron de requin au-delà des bancs.

## 16. Zone industrielle (été)

- **Mammifères** : rat, chauve-souris, rat noir, souris grise, opossum, raton laveur.
- **Oiseaux** : mouette, pigeon, bihoreau, grand héron, moineau domestique, hirondelles, martinet ramoneur, engoulevent d'Amérique, urubu noir, corneille d'Amérique, pélican brun, carouge à épaulettes et quiscale, moqueur polyglotte.
- **Reptiles** : couleuvres (rayée, verte, roi) †.
- **Amphibiens** : crapauds, rainettes.
- **Poissons** : barbue et poisson-chat, lépisosté alligator, esturgeon †.
- **Insectes** : blattes américaines, mouches, moustiques, papillons de nuit.
- **Araignées, crustacés, coquillages** : chevrettes de rivière, écrevisses, araignées tisseuses.
- **Bêtes domestiques** : chat errant, mule de halage et de camionnage, chien de gardien, chevaux de trait, chien bâtard jaune, poules et coq.
- **À craindre** : lépisosté alligator.

Spectacles :

- Les nuées de mouettes et de pigeons autour des quais et des silos.
- Les rats qui longent les magasins la nuit, les chats qui les guettent.
- Le bihoreau sur son pieu dans la vapeur.
- Les attelages de mules et de chevaux de trait.

## 17. Faubourgs (été)

- **Mammifères** : chauve-souris du Brésil, rat surmulot, souris grise, opossum, raton laveur.
- **Oiseaux** : moqueur polyglotte, geai bleu, moineau domestique, tourterelle triste, cardinal rouge, hirondelle noire (maisons à martinets), martinet ramoneur, engoulevent d'Amérique, pigeon biset.
- **Reptiles** : anole vert, couleuvres (rayée, verte, roi) †.
- **Amphibiens** : ouaouaron, rainettes, crapauds.
- **Insectes** : lucioles, abeilles et bourdons, libellules et demoiselles, papillons de jour, moustiques, mouches, blattes américaines, cigales, sauterelles, criquets et grillons.
- **Araignées, crustacés, coquillages** : écrevisses.
- **Bêtes domestiques** : poule et coq, chèvre, chien, chien bâtard jaune, chat, mule de livraison, cochons, vaches et veaux, canards de ferme, oies, pintades, dindes de ferme, pigeons de colombier et lapins de clapier, chevaux de selle et de trait, oiseaux en cage (serin, perroquet).

Spectacles :

- Les poules et les chèvres dans les rues de terre, le coq à l'aube.
- Les oies qui chargent l'intrus.
- Les enfants qui pêchent l'écrevisse dans les fossés.
- Le soir sur les vérandas : lucioles, rainettes, moqueurs.

## Campagne de liaison

- **Mammifères** : cerf de Virginie, porc marron (razorback), lapin à queue blanche, écureuil fauve, écureuil gris, opossum, raton laveur, mouffette rayée, renard gris, renard roux, lynx roux, loup roux †, rat musqué.
- **Oiseaux** : colin de Virginie, tourterelle triste, corneille d'Amérique, buse à queue rousse, faucon crécerelle, urubu à tête rouge, urubu noir, effraie, petit-duc maculé, grand-duc d'Amérique †, carouge à épaulettes et quiscale, sturnelle, moqueur polyglotte, merle-bleu de l'Est, pie-grièche, cardinal rouge, geai bleu, colibri à gorge rubis, hirondelles, engoulevent de Caroline, bécassine et bécasse †.
- **Reptiles** : couleuvres (rayée, verte, roi), serpent-ratier et taureau †, serpent à tête cuivrée †, tortue-boîte †, tortue serpentine †.
- **Amphibiens** : crapauds, rainettes, grenouilles vertes et léopard.
- **Poissons** : perchaude et crapets, barbue et poisson-chat, achigan (black-bass).
- **Insectes** : abeilles et bourdons, papillons de jour, sauterelles, criquets et grillons, lucioles, moustiques, tiques et aoûtats.
- **Araignées, crustacés, coquillages** : écrevisses.
- **Bêtes domestiques** : vaches et veaux, chevaux de selle et de trait, mules, moutons, cochons, poules et coq, dindes de ferme, pintades, canards de ferme, oies, chiens, chats.
- **À craindre** : porc marron (razorback), loup roux, serpent à tête cuivrée, tortue serpentine.

Spectacles :

- Une compagnie de colins qui s'envole sous les pas.
- La pie-grièche et ses sauterelles empalées sur les barbelés.
- La chouette effraie blanche qui sort d'une grange.

## Sources vérifiées

- [Coyote en Louisiane, début des années 1950 (service de la faune de l'État)](https://www.wlf.louisiana.gov/assets/Resources/Publications/Landowner_Assistance/Living_with_Coyotes_low-res.pdf)
- [Grues blanches de White Lake, 13 oiseaux en 1939](https://www.usgs.gov/publications/whooping-cranes-breeding-white-lake-louisiana-1939-observations-john-j-lynch-us-bureau)
- [Loutre de mer, 1 000 à 2 000 animaux vers 1911](https://fws.gov/story/2022-07/second-chances-southern-sea-otters-return-ecological-relevance)
- [Tétras des prairies d'Attwater, disparu de Louisiane vers 1919](https://tpwd.texas.gov/huntwild/wild/birding/apc/history)
- [Sangliers de Hooper Bald, introduits en 1912](https://dh.wcu.edu/?p=15)
- [Piégeage du rat musqué en Louisiane](https://64parishes.org/catching-rats)
- [Gecko des maisons à La Nouvelle-Orléans, fourmis de feu par Mobile](https://wlf.louisiana.gov/species/detail/red-imported-fire-ant)

Non vérifié : la date d'arrivée du tatou en Louisiane (années 1920, incertaine), les effectifs et distances de fuite, la plupart des aires de répartition (tirées de connaissances générales).
