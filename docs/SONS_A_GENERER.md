# Sons à générer : armes et objets

Fichier produit par `python tools/liste_sons.py` (ne pas corriger à la main). Texte complet donné au modèle, en anglais : [SONS_A_GENERER.csv](SONS_A_GENERER.csv).

| Groupe | Sons | Sons de base | Avec description | Avec prise audio |
|---|---|---|---|---|
| Armes | 949 | 430 | 949 | 5 |
| Objets | 39 | 39 | 39 | 0 |

Les « sons de base » ne comptent pas les variantes (neuf, usé, rouillé, canon court, long ou scié).

## Objets

Textes dans `tools/objets_sons.py`.

### Objets du secteur d'essai

| Son | Objets ou matières | Durée | Description |
|---|---|---|---|
| `chaise_tiree` | chaise | 1.5 s | On tire la chaise sur les planches. |
| `bois_pose` | chaise, table | 1.0 s | Un meuble de bois se pose. |
| `paille_craque` | chaise | 1.5 s | La paille du siège craque. |
| `bois_craque` | banc | 1.5 s | Le banc de planches grince sous le poids. |
| `chiffon` | table | 2.0 s | Un chiffon essuie la table. |
| `anse_tinte` | seau, lanterne | 1.0 s | L'anse de fil de fer tinte. |
| `seau_pose` | seau | 1.0 s | Le seau plein se pose, l'eau clapote. |
| `eau_versee` | seau | 3.0 s | On vide le seau. |
| `couvercle_grince` | caisse | 1.5 s | Le couvercle s'ouvre en grinçant. |
| `couvercle_claque` | caisse | 1.0 s | Le couvercle retombe d'un coup. |
| `caisse_posee` | caisse | 1.0 s | La caisse se pose lourdement. |
| `tonneau_bascule` | tonneau | 1.5 s | Le tonneau bascule sur le flanc. |
| `tonneau_roule` | tonneau | 3.0 s, en boucle | Le tonneau roule sur les planches. |
| `tonneau_pose` | tonneau | 1.0 s | On redresse le tonneau. |
| `allumette` | lanterne | 2.0 s | On craque une allumette. |
| `globe_verre` | lanterne | 1.0 s | Le globe de verre redescend. |
| `lanterne_posee` | lanterne | 1.0 s | La lanterne se pose. |
| `grillage_tinte` | nasse | 1.5 s | Le grillage de la nasse tinte. |
| `eau_plouf` | nasse | 1.5 s | La nasse tombe à l'eau. |
| `eau_ruisselle` | nasse | 3.0 s | L'eau ruisselle de la nasse. |
| `coque_cogne` | pirogue | 1.0 s | La coque heurte le ponton. |
| `eau_clapot` | pirogue | 6.0 s, en boucle | L'eau clapote contre la coque. |
| `coque_glisse` | pirogue | 2.5 s | La pirogue glisse à l'eau. |
| `pagaie_plouf` | pagaie | 1.0 s | La pagaie entre dans l'eau. |
| `pagaie_egoutte` | pagaie | 2.0 s | La pagaie s'égoutte. |
| `pagaie_cogne` | pagaie | 1.0 s | La pagaie cogne le bordage. |
| `loquet_bois` | porte | 1.0 s | Le loquet de bois se soulève. |
| `porte_grince` | porte | 2.0 s | La porte s'ouvre en grinçant. |
| `porte_claque` | porte | 1.0 s | La porte claque. |
| `toc_toc` | porte | 0.8 s | Un coup frappé à la porte. |

### Casse des objets (par matière)

| Son | Objets ou matières | Durée | Description |
|---|---|---|---|
| `verre_brise` | verre | 1.5 s | Du verre se brise. |
| `poterie` | ceramique | 1.5 s | Une poterie éclate. |
| `bois_qui_craque` | bois | 1.5 s | Du bois se fend et casse. |
| `choc_metal` | metal | 1.0 s | Un choc sonne sur du fer. |
| `tole_froissee` | tole | 1.5 s | La tôle se froisse. |
| `eclatement_pneu` | caoutchouc | 1.5 s | Un pneu éclate. |
| `dechirure` | tissu | 1.0 s | Du tissu se déchire. |
| `choc_pierre` | brique, pierre | 1.0 s | Un choc sur la brique ou la pierre, des éclats tombent. |
| `feuillage` | vegetal | 1.5 s | Le feuillage froisse et les brindilles cassent. |

## Armes

### Armes de poing

#### Pistolet à percussion ancien

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `amorce_pistolet_percussion` | 1.0 s | Pistolet à percussion : on pose l'amorce. | neuf, rouillé, usé |
| `baguette_pistolet_percussion` | 2.5 s | Pistolet à percussion : la baguette bourre le canon. | neuf, rouillé, usé |
| `cartouches_pistolet_percussion` | 3.0 s | Pistolet à percussion : on verse la poudre puis on engage la balle dans le canon. | neuf, rouillé, usé |
| `chien_arme_pistolet_percussion` | 0.8 s | Pistolet à percussion : le chien s'arme en deux déclics. | neuf, rouillé, usé |
| `tir_lointain_pistolet_percussion` | 5.0 s | Tir de pistolet à percussion entendu de loin, étouffé, avec écho. | canon court, canon long |
| `tir_pistolet_percussion` | 3.0 s | Tir de pistolet à percussion : amorce puis détonation sourde. | canon court, canon long |
| `vide_pistolet_percussion` | 0.8 s | Pistolet à percussion : le chien frappe la cheminée nue. | neuf, rouillé, usé |

#### Revolver de service

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `barillet_ferme_revolver` | 1.5 s | Revolver .38 : le barillet se referme. | neuf, rouillé, usé |
| `barillet_ouvre_revolver` | 1.5 s | Revolver .38 : le barillet bascule. | neuf, rouillé, usé |
| `cartouches_revolver` | 2.5 s | Revolver .38 : on glisse les cartouches. | neuf, rouillé, usé |
| `douilles_sol_revolver` | 2.0 s | Revolver .38 : des douilles de laiton tombent sur le plancher. | neuf, rouillé, usé |
| `tir_lointain_revolver` | 4.5 s | Tir de revolver .38 entendu de loin, étouffé, avec écho. | canon long |
| `tir_revolver` | 2.5 s | Tir de revolver .38 : un coup sec et claquant. | canon long |
| `vide_revolver` | 0.8 s | Revolver .38 : clic à vide. | neuf, rouillé, usé |

#### Revolver à canon court

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `barillet_ferme_revolver_court` (canon court) | 1.5 s | Revolver à canon court : le barillet se referme. |  |
| `barillet_ferme_revolver_court_neuf` (neuf) | 1.5 s | Revolver à canon court : le barillet se referme, mécanique neuve et huilée. | rouillé, usé |
| `barillet_ouvre_revolver_court` (canon court) | 1.5 s | Revolver à canon court : le barillet bascule. |  |
| `barillet_ouvre_revolver_court_neuf` (neuf) | 1.5 s | Revolver à canon court : le barillet bascule, mécanique neuve et huilée. | rouillé, usé |
| `cartouches_revolver_court` (canon court) | 2.5 s | Revolver à canon court : on glisse les cartouches. |  |
| `cartouches_revolver_court_neuf` (neuf) | 2.5 s | Revolver à canon court : on glisse les cartouches, mécanique neuve et huilée. | rouillé, usé |
| `douilles_sol_revolver_court` (canon court) | 2.0 s | Revolver à canon court : des douilles de laiton tombent sur le plancher. |  |
| `douilles_sol_revolver_court_neuf` (neuf) | 2.0 s | Revolver à canon court : des douilles de laiton tombent sur le plancher, mécanique neuve et huilée. | rouillé, usé |
| `vide_revolver_court` (canon court) | 0.8 s | Revolver à canon court : clic à vide. |  |
| `vide_revolver_court_neuf` (neuf) | 0.8 s | Revolver à canon court : clic à vide, mécanique neuve et huilée. | rouillé, usé |

#### Revolver d'ordonnance .45

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `barillet_ferme_revolver_lourd` | 1.5 s | Gros revolver .45 : le barillet se referme. | neuf, usé |
| `barillet_ouvre_revolver_lourd` | 1.5 s | Gros revolver .45 : le barillet bascule. | neuf, usé |
| `cartouches_revolver_lourd` | 2.5 s | Gros revolver .45 : on glisse les cartouches. | neuf, usé |
| `douilles_sol_revolver_lourd` | 2.0 s | Gros revolver .45 : des douilles de laiton tombent sur le plancher. | neuf, usé |
| `tir_lointain_revolver_lourd` | 5.0 s | Tir de gros revolver .45 entendu de loin, étouffé, avec écho. | canon court, canon long |
| `tir_revolver_lourd` | 3.0 s | Tir de gros revolver .45 : grosse détonation grave. | canon court, canon long |
| `vide_revolver_lourd` | 0.8 s | Gros revolver .45 : clic à vide. | neuf, usé |

#### Revolver à simple action

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `barillet_ferme_revolver_western` | 1.5 s | Vieux revolver .45 : le barillet se referme. | neuf, rouillé, usé |
| `barillet_ouvre_revolver_western` | 1.5 s | Vieux revolver .45 : le barillet bascule. | neuf, rouillé, usé |
| `cartouches_revolver_western` | 2.5 s | Vieux revolver .45 : on glisse les cartouches. | neuf, rouillé, usé |
| `chien_arme_revolver_western` | 0.8 s | Vieux revolver .45 : le chien s'arme en deux déclics. | neuf, rouillé, usé |
| `douilles_sol_revolver_western` | 2.0 s | Vieux revolver .45 : des douilles de laiton tombent sur le plancher. | neuf, rouillé, usé |
| `tir_lointain_revolver_western` | 5.0 s | Tir de vieux revolver .45 entendu de loin, étouffé, avec écho. | canon court, canon long |
| `tir_revolver_western` | 3.0 s | Tir de vieux revolver .45 : détonation grave à l'ancienne. | canon court, canon long |
| `vide_revolver_western` | 0.8 s | Vieux revolver .45 : clic à vide. | neuf, rouillé, usé |

#### Pistolet de poche à deux canons

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `bascule_ferme_derringer` | 1.5 s | Petit pistolet de poche : l'arme se referme d'un coup sec. | neuf, rouillé, usé |
| `bascule_ouvre_derringer` | 1.5 s | Petit pistolet de poche : l'arme se casse en deux. | neuf, rouillé, usé |
| `cartouches_derringer` | 2.5 s | Petit pistolet de poche : on glisse les cartouches. | neuf, rouillé, usé |
| `tir_derringer` | 2.0 s | Tir de petit pistolet de poche : petit claquement mince. | canon court, canon long |
| `tir_lointain_derringer` | 4.0 s | Tir de petit pistolet de poche entendu de loin, étouffé, avec écho. | canon court, canon long |
| `vide_derringer` | 0.8 s | Petit pistolet de poche : clic à vide. | neuf, rouillé, usé |

#### Pistolet lance-fusées

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `bascule_ferme_lance_fusee` | 1.5 s | Pistolet lance-fusées : l'arme se referme d'un coup sec. | neuf, rouillé, usé |
| `bascule_ouvre_lance_fusee` | 1.5 s | Pistolet lance-fusées : l'arme se casse en deux. | neuf, rouillé, usé |
| `cartouches_lance_fusee` | 1.2 s | Pistolet lance-fusées : on glisse la fusée dans le canon. | neuf, rouillé, usé |
| `tir_lance_fusee` | 3.5 s | Tir de pistolet lance-fusées : coup creux puis sifflement de la fusée. |  |
| `tir_lointain_lance_fusee` | 5.5 s | Tir de pistolet lance-fusées entendu de loin, étouffé, avec écho. |  |
| `vide_lance_fusee` | 0.8 s | Pistolet lance-fusées : clic à vide. | neuf, rouillé, usé |

#### Pistolet à crosse-étui

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `cartouches_pistolet_long` (canon long) | 2.5 s | Pistolet long 7,63 : on glisse les cartouches. |  |
| `cartouches_pistolet_long_neuf` (neuf) | 2.5 s | Pistolet long 7,63 : on glisse les cartouches, mécanique neuve et huilée. | rouillé, usé |
| `culasse_pistolet_long` (canon long) | 1.2 s | Pistolet long 7,63 : la culasse claque. |  |
| `culasse_pistolet_long_neuf` (neuf) | 1.2 s | Pistolet long 7,63 : la culasse claque, mécanique neuve et huilée. | rouillé, usé |
| `tir_lointain_pistolet_long` (canon long) | 5.0 s | Tir de pistolet long 7,63 entendu de loin, étouffé, avec écho. |  |
| `tir_pistolet_long` (canon long) | 3.0 s | Tir de pistolet long 7,63 : claquement perçant. |  |
| `vide_pistolet_long` (canon long) | 0.8 s | Pistolet long 7,63 : clic à vide. |  |
| `vide_pistolet_long_neuf` (neuf) | 0.8 s | Pistolet long 7,63 : clic à vide, mécanique neuve et huilée. | rouillé, usé |

#### Pistolet automatique

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `chargeur_entre_pistolet` | 1.2 s | Pistolet .45 : le chargeur entre et se verrouille. | neuf, rouillé, usé |
| `chargeur_sort_pistolet` | 1.2 s | Pistolet .45 : le chargeur se libère et sort. | neuf, rouillé, usé |
| `culasse_pistolet` | 1.2 s | Pistolet .45 : la culasse claque. | neuf, rouillé, usé |
| `douille_sol_pistolet` | 1.5 s | Pistolet .45 : une douille tinte au sol. | neuf, rouillé, usé |
| `tir_lointain_pistolet` | 4.5 s | Tir de pistolet .45 entendu de loin, étouffé, avec écho. |  |
| `tir_pistolet` | 2.5 s | Tir de pistolet .45 : détonation grave et pleine, culasse qui claque. |  |
| `vide_pistolet` | 0.8 s | Pistolet .45 : clic à vide. | neuf, rouillé, usé |

#### Pistolet de gilet

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `chargeur_entre_pistolet_poche` | 1.2 s | Petit pistolet .25 : le chargeur entre et se verrouille. | neuf, rouillé, usé |
| `chargeur_sort_pistolet_poche` | 1.2 s | Petit pistolet .25 : le chargeur se libère et sort. | neuf, rouillé, usé |
| `culasse_pistolet_poche` | 1.2 s | Petit pistolet .25 : la culasse claque. | neuf, rouillé, usé |
| `tir_lointain_pistolet_poche` | 4.0 s | Tir de petit pistolet .25 entendu de loin, étouffé, avec écho. |  |
| `tir_pistolet_poche` | 2.0 s | Tir de petit pistolet .25 : petit claquement sec. |  |
| `vide_pistolet_poche` | 0.8 s | Petit pistolet .25 : clic à vide. | neuf, rouillé, usé |

### Armes d'épaule

#### Long fusil à poudre noire

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `amorce_fusil_poudre_noire` | 1.0 s | Long fusil à poudre noire : on pose l'amorce. | neuf, rouillé, usé |
| `baguette_fusil_poudre_noire` | 2.5 s | Long fusil à poudre noire : la baguette bourre le canon. | neuf, rouillé, usé |
| `cartouches_fusil_poudre_noire` | 3.0 s | Long fusil à poudre noire : on verse la poudre puis on engage la balle dans le canon. | neuf, rouillé, usé |
| `chien_arme_fusil_poudre_noire` | 0.8 s | Long fusil à poudre noire : le chien s'arme en deux déclics. | neuf, rouillé, usé |
| `tir_fusil_poudre_noire` | 4.0 s | Tir de long fusil à poudre noire : amorce puis grondement profond. |  |
| `tir_lointain_fusil_poudre_noire` | 6.0 s | Tir de long fusil à poudre noire entendu de loin, étouffé, avec écho. |  |
| `vide_fusil_poudre_noire` | 0.8 s | Long fusil à poudre noire : le chien frappe la cheminée nue. | neuf, rouillé, usé |

#### Fusil de chasse à deux coups

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `bascule_ferme_fusil_deux_coups` | 1.5 s | Fusil de chasse calibre 12 : l'arme se referme d'un coup sec. | neuf, rouillé, usé |
| `bascule_ouvre_fusil_deux_coups` | 1.5 s | Fusil de chasse calibre 12 : l'arme se casse en deux. | neuf, rouillé, usé |
| `cartouches_fusil_deux_coups` | 2.5 s | Fusil de chasse calibre 12 : on glisse les cartouches. | neuf, rouillé, usé |
| `tir_fusil_deux_coups` | 3.5 s | Tir de fusil de chasse calibre 12 : énorme détonation grave. | canon court, canon scié |
| `tir_lointain_fusil_deux_coups` | 5.5 s | Tir de fusil de chasse calibre 12 entendu de loin, étouffé, avec écho. | canon court, canon scié |
| `vide_fusil_deux_coups` | 0.8 s | Fusil de chasse calibre 12 : clic à vide. | neuf, rouillé, usé |

#### Fusil à un coup

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `bascule_ferme_fusil_un_coup` | 1.5 s | Fusil à un coup : l'arme se referme d'un coup sec. | neuf, rouillé, usé |
| `bascule_ouvre_fusil_un_coup` | 1.5 s | Fusil à un coup : l'arme se casse en deux. | neuf, rouillé, usé |
| `cartouches_fusil_un_coup` | 2.5 s | Fusil à un coup : on glisse les cartouches. | neuf, rouillé, usé |
| `tir_fusil_un_coup` | 3.5 s | Tir de fusil à un coup : détonation brute. | canon court |
| `tir_lointain_fusil_un_coup` | 5.5 s | Tir de fusil à un coup entendu de loin, étouffé, avec écho. | canon court |
| `vide_fusil_un_coup` | 0.8 s | Fusil à un coup : clic à vide. | neuf, rouillé, usé |

#### Fusil antichar

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `bipied_fusil_antichar` | 1.2 s | Fusil antichar : le bipied se déplie. | neuf, usé |
| `cartouches_fusil_antichar` | 1.5 s | Fusil antichar : on pousse une énorme cartouche dans la chambre. | neuf, usé |
| `douille_sol_fusil_antichar` | 1.5 s | Fusil antichar : une douille tinte au sol. | neuf, usé |
| `tir_fusil_antichar` | 5.0 s | Tir de fusil antichar : détonation énorme, très long écho. |  |
| `tir_lointain_fusil_antichar` | 7.0 s | Tir de fusil antichar entendu de loin, étouffé, avec écho. |  |
| `verrou_ferme_fusil_antichar` | 1.5 s | Fusil antichar : le verrou pousse et se ferme. | neuf, usé |
| `verrou_ouvre_fusil_antichar` | 1.5 s | Fusil antichar : le verrou se lève et recule. | neuf, usé |
| `vide_fusil_antichar` | 0.8 s | Fusil antichar : clic à vide. | neuf, usé |

#### Fusil-mitrailleur

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `bipied_fusil_mitrailleur` | 1.2 s | Fusil-mitrailleur : le bipied se déplie. | neuf, rouillé, usé |
| `chargeur_entre_fusil_mitrailleur` | 1.2 s | Fusil-mitrailleur : le chargeur entre et se verrouille. | neuf, rouillé, usé |
| `chargeur_sort_fusil_mitrailleur` | 1.2 s | Fusil-mitrailleur : le chargeur se libère et sort. | neuf, rouillé, usé |
| `culasse_fusil_mitrailleur` | 1.2 s | Fusil-mitrailleur : la culasse claque. | neuf, rouillé, usé |
| `tir_fusil_mitrailleur` | 3.0 s | Tir de fusil-mitrailleur : courte rafale de fusil. |  |
| `tir_lointain_fusil_mitrailleur` | 5.0 s | Tir de fusil-mitrailleur entendu de loin, étouffé, avec écho. |  |
| `vide_fusil_mitrailleur` | 0.8 s | Fusil-mitrailleur : clic à vide. | neuf, rouillé, usé |

#### Mitrailleuse légère à disque

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `bipied_fusil_mitrailleur_leger` | 1.2 s | Mitrailleuse légère à disque : le bipied se déplie. | neuf, rouillé, usé |
| `chargeur_entre_fusil_mitrailleur_leger` | 1.2 s | Mitrailleuse légère à disque : le chargeur entre et se verrouille. | neuf, rouillé, usé |
| `chargeur_sort_fusil_mitrailleur_leger` | 1.2 s | Mitrailleuse légère à disque : le chargeur se libère et sort. | neuf, rouillé, usé |
| `culasse_fusil_mitrailleur_leger` | 1.2 s | Mitrailleuse légère à disque : la culasse claque. | neuf, rouillé, usé |
| `tir_fusil_mitrailleur_leger` | 4.0 s | Tir de mitrailleuse légère à disque : rafale dense et régulière. |  |
| `tir_lointain_fusil_mitrailleur_leger` | 6.0 s | Tir de mitrailleuse légère à disque entendu de loin, étouffé, avec écho. |  |
| `vide_fusil_mitrailleur_leger` | 0.8 s | Mitrailleuse légère à disque : clic à vide. | neuf, rouillé, usé |

#### Carabine de petite chasse .22

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `cartouches_carabine_22` | 1.0 s | Carabine .22 : on glisse une petite cartouche dans la chambre. | neuf, rouillé, usé |
| `douille_sol_carabine_22` | 1.5 s | Carabine .22 : une douille tinte au sol. | neuf, rouillé, usé |
| `tir_carabine_22` | 2.5 s | Tir de carabine .22 : petit claquement léger. |  |
| `tir_lointain_carabine_22` | 4.5 s | Tir de carabine .22 entendu de loin, étouffé, avec écho. |  |
| `verrou_ferme_carabine_22` | 1.5 s | Carabine .22 : le verrou pousse et se ferme. | neuf, rouillé, usé |
| `verrou_ouvre_carabine_22` | 1.5 s | Carabine .22 : le verrou se lève et recule. | neuf, rouillé, usé |
| `vide_carabine_22` | 0.8 s | Carabine .22 : clic à vide. | neuf, rouillé, usé |

#### Carabine à levier

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `cartouches_carabine_levier` | 2.5 s | Carabine à levier .30-30 : les cartouches passent une à une par la portière latérale. | neuf, usé |
| `levier_ferme_carabine_levier` | 1.0 s | Carabine à levier .30-30 : le levier remonte et verrouille. | neuf, usé |
| `levier_ouvre_carabine_levier` | 1.0 s | Carabine à levier .30-30 : le levier descend. | neuf, usé |
| `tir_carabine_levier` | 3.5 s | Tir de carabine à levier .30-30 : claquement puis grondement qui roule. | canon court, canon long |
| `tir_lointain_carabine_levier` | 5.5 s | Tir de carabine à levier .30-30 entendu de loin, étouffé, avec écho. | canon court, canon long |
| `vide_carabine_levier` | 0.8 s | Carabine à levier .30-30 : clic à vide. | neuf, usé |

#### Fusil de guerre enfield

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `cartouches_fusil_enfield` | 2.0 s | Fusil de guerre : la lame-chargeur pousse cinq cartouches d'un coup, puis saute. | neuf, rouillé, usé |
| `douille_sol_fusil_enfield` | 1.5 s | Fusil de guerre : une douille tinte au sol. | neuf, rouillé, usé |
| `tir_fusil_enfield` | 4.0 s | Tir de fusil de guerre : claquement métallique, long écho. |  |
| `tir_lointain_fusil_enfield` | 6.0 s | Tir de fusil de guerre entendu de loin, étouffé, avec écho. |  |
| `verrou_ferme_fusil_enfield` | 1.5 s | Fusil de guerre : le verrou pousse et se ferme. | neuf, rouillé, usé |
| `verrou_ouvre_fusil_enfield` | 1.5 s | Fusil de guerre : le verrou se lève et recule. | neuf, rouillé, usé |
| `vide_fusil_enfield` | 0.8 s | Fusil de guerre : clic à vide. | neuf, rouillé, usé |

#### Fusil à lunette

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `cartouches_fusil_lunette` | 2.5 s | Fusil à lunette : les cartouches s'enfoncent une à une dans le magasin. | neuf, rouillé, usé |
| `douille_sol_fusil_lunette` | 1.5 s | Fusil à lunette : une douille tinte au sol. | neuf, rouillé, usé |
| `tir_fusil_lunette` | 4.5 s | Tir de fusil à lunette : claquement net, très long écho. |  |
| `tir_lointain_fusil_lunette` | 6.5 s | Tir de fusil à lunette entendu de loin, étouffé, avec écho. |  |
| `verrou_ferme_fusil_lunette` | 1.5 s | Fusil à lunette : le verrou pousse et se ferme. | neuf, rouillé, usé |
| `verrou_ouvre_fusil_lunette` | 1.5 s | Fusil à lunette : le verrou se lève et recule. | neuf, rouillé, usé |
| `vide_fusil_lunette` | 0.8 s | Fusil à lunette : clic à vide. | neuf, rouillé, usé |

#### Fusil à pompe

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `cartouches_fusil_pompe` | 2.5 s | Fusil à pompe calibre 12 : les cartouches entrent une à une dans le magasin tubulaire. | neuf, rouillé, usé |
| `pompe_arriere_fusil_pompe` | 1.0 s | Fusil à pompe calibre 12 : la pompe recule. | neuf, rouillé, usé |
| `pompe_avant_fusil_pompe` | 1.0 s | Fusil à pompe calibre 12 : la pompe avance. | neuf, rouillé, usé |
| `tir_fusil_pompe` | 3.0 s | Tir de fusil à pompe calibre 12 : détonation épaisse et brutale. | canon court, canon long, canon scié |
| `tir_lointain_fusil_pompe` | 5.0 s | Tir de fusil à pompe calibre 12 entendu de loin, étouffé, avec écho. | canon court, canon long, canon scié |
| `vide_fusil_pompe` | 0.8 s | Fusil à pompe calibre 12 : clic à vide. | neuf, rouillé, usé |

#### Fusil semi-automatique à dos bossu

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `cartouches_fusil_semi_auto` | 2.5 s | Fusil semi-automatique : on glisse les cartouches. | neuf, rouillé, usé |
| `culasse_fusil_semi_auto` | 1.2 s | Fusil semi-automatique : la culasse claque. | neuf, rouillé, usé |
| `tir_fusil_semi_auto` | 3.0 s | Tir de fusil semi-automatique : détonation puis claquement de la culasse. |  |
| `tir_lointain_fusil_semi_auto` | 5.0 s | Tir de fusil semi-automatique entendu de loin, étouffé, avec écho. |  |
| `vide_fusil_semi_auto` | 0.8 s | Fusil semi-automatique : clic à vide. | neuf, rouillé, usé |

#### Fusil de tranchée à baïonnette

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `cartouches_fusil_tranchee` | 2.5 s | Fusil de tranchée : les cartouches entrent une à une dans le magasin tubulaire. | neuf, rouillé, usé |
| `pompe_arriere_fusil_tranchee` | 1.0 s | Fusil de tranchée : la pompe recule. | neuf, rouillé, usé |
| `pompe_avant_fusil_tranchee` | 1.0 s | Fusil de tranchée : la pompe avance. | neuf, rouillé, usé |
| `tir_fusil_tranchee` | 3.0 s | Tir de fusil de tranchée : détonation épaisse et agressive. |  |
| `tir_lointain_fusil_tranchee` | 5.0 s | Tir de fusil de tranchée entendu de loin, étouffé, avec écho. |  |
| `vide_fusil_tranchee` | 0.8 s | Fusil de tranchée : clic à vide. | neuf, rouillé, usé |

#### Fusil à verrou

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `cartouches_fusil_verrou` | 2.5 s | Fusil à verrou .30-06 : les cartouches s'enfoncent une à une dans le magasin. | neuf, rouillé, usé |
| `douille_sol_fusil_verrou` | 1.5 s | Fusil à verrou .30-06 : une douille tinte au sol. | neuf, rouillé, usé |
| `tir_fusil_verrou` | 4.0 s | Tir de fusil à verrou .30-06 : claquement violent, long écho. | canon court, canon long |
| `tir_lointain_fusil_verrou` | 6.0 s | Tir de fusil à verrou .30-06 entendu de loin, étouffé, avec écho. | canon court, canon long |
| `verrou_ferme_fusil_verrou` | 1.5 s | Fusil à verrou .30-06 : le verrou pousse et se ferme. | neuf, rouillé, usé |
| `verrou_ouvre_fusil_verrou` | 1.5 s | Fusil à verrou .30-06 : le verrou se lève et recule. | neuf, rouillé, usé |
| `vide_fusil_verrou` | 0.8 s | Fusil à verrou .30-06 : clic à vide. | neuf, rouillé, usé |

#### Mousqueton de cavalerie

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `cartouches_mousqueton` | 2.0 s | Mousqueton : la lame-chargeur pousse cinq cartouches d'un coup, puis saute. | neuf, usé |
| `douille_sol_mousqueton` | 1.5 s | Mousqueton : une douille tinte au sol. | neuf, usé |
| `tir_lointain_mousqueton` | 6.0 s | Tir de mousqueton entendu de loin, étouffé, avec écho. |  |
| `tir_mousqueton` | 4.0 s | Tir de mousqueton : claquement très fort, long écho. |  |
| `verrou_ferme_mousqueton` | 1.5 s | Mousqueton : le verrou pousse et se ferme. | neuf, usé |
| `verrou_ouvre_mousqueton` | 1.5 s | Mousqueton : le verrou se lève et recule. | neuf, usé |
| `vide_mousqueton` | 0.8 s | Mousqueton : clic à vide. | neuf, usé |

#### Carabine de chasse semi-automatique

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `chargeur_entre_carabine_semi_auto` | 1.2 s | Carabine semi-automatique : le chargeur entre et se verrouille. | neuf, rouillé, usé |
| `chargeur_sort_carabine_semi_auto` | 1.2 s | Carabine semi-automatique : le chargeur se libère et sort. | neuf, rouillé, usé |
| `culasse_carabine_semi_auto` | 1.2 s | Carabine semi-automatique : la culasse claque. | neuf, rouillé, usé |
| `tir_carabine_semi_auto` | 3.5 s | Tir de carabine semi-automatique : claquement et mécanisme. |  |
| `tir_lointain_carabine_semi_auto` | 5.5 s | Tir de carabine semi-automatique entendu de loin, étouffé, avec écho. |  |
| `vide_carabine_semi_auto` | 0.8 s | Carabine semi-automatique : clic à vide. | neuf, rouillé, usé |

#### Mitraillette à tambour

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `chargeur_entre_mitraillette` | 1.2 s | Mitraillette à tambour : le chargeur entre et se verrouille. | neuf, rouillé, usé |
| `chargeur_sort_mitraillette` | 1.2 s | Mitraillette à tambour : le chargeur se libère et sort. | neuf, rouillé, usé |
| `culasse_mitraillette` | 1.2 s | Mitraillette à tambour : la culasse claque. | neuf, rouillé, usé |
| `tir_lointain_mitraillette` | 5.0 s | Tir de mitraillette à tambour entendu de loin, étouffé, avec écho. | canon court, canon long |
| `tir_mitraillette` | 3.0 s | Tir de mitraillette à tambour : courte rafale sourde et rapide. | canon court, canon long |
| `vide_mitraillette` | 0.8 s | Mitraillette à tambour : clic à vide. | neuf, rouillé, usé |

#### Lance-flammes

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `chute_lance_flammes` | 1.2 s | Les réservoirs tombent sur le plancher. |  |
| `ranger_lance_flammes` | 1.0 s | On pose les réservoirs. |  |
| `sortir_lance_flammes` | 1.0 s | On endosse les réservoirs. |  |
| `tir_lance_flammes` | 5.0 s | Tir de lance-flammes : jet qui rugit et s'embrase. |  |
| `tir_lointain_lance_flammes` | 7.0 s | Tir de lance-flammes entendu de loin, étouffé, avec écho. |  |
| `vide_lance_flammes` | 0.8 s | Lance-flammes : la détente claque, un reste de pression siffle. | neuf, rouillé, usé |

### Armes blanches

#### Canif en os

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `clic_lame_canif` | 0.8 s | Canif : la lame claque en place. | neuf, rouillé, usé |
| `coup_dans_le_vide_canif` | 1.0 s | Canif : la lame siffle. | rouillé |
| `impact_bois_canif` | 1.0 s | Canif : la lame entame le bois. | rouillé |
| `impact_corps_canif` | 1.0 s | Canif : choc sourd et retenu. | rouillé |

#### Couteau à cran d'arrêt

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `clic_lame_couteau_cran_arret` | 0.8 s | Couteau à cran d'arrêt : la lame claque en place. | neuf, rouillé, usé |
| `coup_dans_le_vide_couteau_cran_arret` | 1.0 s | Couteau à cran d'arrêt : la lame siffle. | rouillé |
| `impact_bois_couteau_cran_arret` | 1.0 s | Couteau à cran d'arrêt : la lame entame le bois. | rouillé |
| `impact_corps_couteau_cran_arret` | 1.0 s | Couteau à cran d'arrêt : choc sourd et retenu. | rouillé |

#### Rasoir coupe-chou

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `clic_lame_rasoir` | 0.8 s | Rasoir coupe-chou : la lame claque en place. | neuf, rouillé, usé |
| `coup_dans_le_vide_rasoir` | 1.0 s | Rasoir coupe-chou : la lame siffle. | rouillé |
| `impact_bois_rasoir` | 1.0 s | Rasoir coupe-chou : la lame entame le bois. | rouillé |
| `impact_corps_rasoir` | 1.0 s | Rasoir coupe-chou : choc sourd et retenu. | rouillé |

#### Baïonnette-sabre

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_baionnette` | 1.0 s | Baïonnette : la lame siffle. | rouillé |
| `impact_bois_baionnette` | 1.0 s | Baïonnette : la lame entame le bois. | rouillé |
| `impact_corps_baionnette` | 1.0 s | Baïonnette : choc sourd et retenu. | rouillé |

#### Canne-épée

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_canne_epee` | 1.0 s | Canne-épée : la lame siffle. | rouillé |
| `impact_bois_canne_epee` | 1.0 s | Canne-épée : la lame entame le bois. | rouillé |
| `impact_corps_canne_epee` | 1.0 s | Canne-épée : choc sourd et retenu. | rouillé |
| `lame_glisse_canne_epee` | 1.2 s | Canne-épée : la lame glisse hors du fût. | neuf, rouillé, usé |

#### Coupe-coupe à canne

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_coupe_canne` | 1.0 s | Coupe-coupe : la lame siffle. | rouillé |
| `impact_bois_coupe_canne` | 1.0 s | Coupe-coupe : la lame entame le bois. | rouillé |
| `impact_corps_coupe_canne` | 1.0 s | Coupe-coupe : choc sourd et retenu. | rouillé |

#### Couperet

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_couperet` | 1.0 s | Couperet : la lame siffle. | rouillé |
| `impact_bois_couperet` | 1.0 s | Couperet : la lame entame le bois. | rouillé |
| `impact_corps_couperet` | 1.0 s | Couperet : choc sourd et retenu. | rouillé |

#### Couteau de boucher

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_couteau_boucher` | 1.0 s | Couteau de boucher : la lame siffle. | rouillé |
| `impact_bois_couteau_boucher` | 1.0 s | Couteau de boucher : la lame entame le bois. | rouillé |
| `impact_corps_couteau_boucher` | 1.0 s | Couteau de boucher : choc sourd et retenu. | rouillé |

#### Couteau de chasse

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_couteau_chasse` | 1.0 s | Couteau de chasse : la lame siffle. | rouillé |
| `impact_bois_couteau_chasse` | 1.0 s | Couteau de chasse : la lame entame le bois. | rouillé |
| `impact_corps_couteau_chasse` | 1.0 s | Couteau de chasse : choc sourd et retenu. | rouillé |

#### Couteau à dépecer

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_couteau_depecer` | 1.0 s | Couteau à dépecer : la lame siffle. |  |
| `impact_bois_couteau_depecer` | 1.0 s | Couteau à dépecer : la lame entame le bois. |  |
| `impact_corps_couteau_depecer` | 1.0 s | Couteau à dépecer : choc sourd et retenu. |  |

#### Couteau de lancer

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_couteau_lancer` | 1.0 s | Couteau de lancer : la lame siffle. | rouillé |
| `impact_bois_couteau_lancer` | 0.8 s | Couteau de lancer : le couteau se plante. |  |
| `impact_corps_couteau_lancer` | 1.0 s | Couteau de lancer : choc sourd et retenu. | rouillé |
| `sifflement_couteau_lancer` | 1.0 s | Couteau de lancer : le couteau tournoie. |  |

#### Couteau de tranchée

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_couteau_tranchee` | 1.0 s | Couteau de tranchée : la lame siffle. | rouillé |
| `impact_bois_couteau_tranchee` | 1.0 s | Couteau de tranchée : la lame entame le bois. | rouillé |
| `impact_corps_couteau_tranchee` | 1.0 s | Couteau de tranchée : choc sourd et retenu. | rouillé |

#### Machette

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_machette` | 1.0 s | Machette : la lame siffle. | rouillé |
| `impact_bois_machette` | 1.0 s | Machette : la lame entame le bois. | rouillé |
| `impact_corps_machette` | 1.0 s | Machette : choc sourd et retenu. | rouillé |

#### Pic à glace

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_pic_a_glace` | 1.0 s | Pic à glace : la lame siffle. | rouillé |
| `impact_bois_pic_a_glace` | 1.0 s | Pic à glace : la lame entame le bois. | rouillé |
| `impact_corps_pic_a_glace` | 1.0 s | Pic à glace : choc sourd et retenu. | rouillé |

#### Sabre de cavalerie

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_sabre_cavalerie` | 1.0 s | Sabre de cavalerie : la lame siffle. | rouillé |
| `impact_bois_sabre_cavalerie` | 1.0 s | Sabre de cavalerie : la lame entame le bois. | rouillé |
| `impact_corps_sabre_cavalerie` | 1.0 s | Sabre de cavalerie : choc sourd et retenu. | rouillé |

#### Serpe

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_serpe` | 1.0 s | Serpe : la lame siffle. | rouillé |
| `impact_bois_serpe` | 1.0 s | Serpe : la lame entame le bois. | rouillé |
| `impact_corps_serpe` | 1.0 s | Serpe : choc sourd et retenu. | rouillé |

#### Tomahawk de chasse

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_tomahawk` | 1.0 s | Tomahawk : la lame siffle. |  |
| `impact_bois_tomahawk` | 1.0 s | Tomahawk : la lame entame le bois. |  |
| `impact_corps_tomahawk` | 1.0 s | Tomahawk : choc sourd et retenu. |  |
| `sifflement_tomahawk` | 1.0 s | Tomahawk : la hachette tournoie. |  |

### Armes contondantes

#### Bouteille cassée

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `brise_bouteille_cassee` | 1.5 s | Bouteille cassée : la bouteille se brise. |  |
| `chute_bouteille_cassee` | 1.2 s | Le tesson tombe et s'ébrèche. |  |
| `coup_dans_le_vide_bouteille_cassee` | 1.0 s | Bouteille cassée : l'arme fend l'air. |  |
| `impact_bois_bouteille_cassee` | 1.0 s | Bouteille cassée : le verre crisse. |  |
| `impact_corps_bouteille_cassee` | 1.0 s | Bouteille cassée : choc mat et retenu. |  |
| `ranger_bouteille_cassee` | 1.0 s | On repose le tesson. |  |
| `sortir_bouteille_cassee` | 1.0 s | On empoigne le tesson. |  |

#### Chaîne lourde

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `chaine_balance_chaine` | 2.0 s | Chaîne : la chaîne tournoie et tinte. | neuf, rouillé, usé |
| `chute_chaine` | 1.2 s | La chaîne s'écroule sur le plancher. |  |
| `coup_dans_le_vide_chaine` | 1.2 s | Chaîne : la chaîne fend l'air. |  |
| `impact_bois_chaine` | 1.2 s | Chaîne : la chaîne claque sur le bois. |  |
| `impact_corps_chaine` | 1.0 s | Chaîne : choc mat et retenu. |  |
| `ranger_chaine` | 1.0 s | On enroule la chaîne. |  |
| `sortir_chaine` | 1.0 s | On déroule la chaîne. |  |

#### Assommoir en cuir plombé

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `chute_assommoir` | 1.2 s | L'assommoir tombe sur le plancher. |  |
| `coup_dans_le_vide_assommoir` | 1.0 s | Assommoir : l'arme fend l'air. |  |
| `impact_bois_assommoir` | 1.0 s | Assommoir : le bois résonne et craque. |  |
| `impact_corps_assommoir` | 1.0 s | Assommoir : choc mat et retenu. |  |
| `ranger_assommoir` | 1.0 s | On range l'assommoir. |  |
| `sortir_assommoir` | 1.0 s | On sort l'assommoir. |  |

#### Fouet de charretier

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `chute_fouet` | 1.2 s | Le fouet tombe sur le plancher. |  |
| `claquement_fouet_fouet` | 1.5 s | Fouet : le fouet claque. | neuf, usé |
| `coup_dans_le_vide_fouet` | 1.0 s | La lanière siffle. |  |
| `impact_bois_fouet` | 1.0 s | La lanière cingle le bois. |  |
| `impact_corps_fouet` | 1.0 s | Fouet : choc mat et retenu. |  |
| `ranger_fouet` | 1.0 s | On enroule le fouet. |  |
| `sortir_fouet` | 1.0 s | On déroule le fouet. |  |

#### Poêle en fonte

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `chute_poele` | 1.2 s | La poêle tombe sur le plancher. |  |
| `coup_dans_le_vide_poele` | 1.0 s | Poêle en fonte : l'arme fend l'air. |  |
| `impact_bois_poele` | 1.5 s | Poêle en fonte : la poêle sonne. |  |
| `impact_corps_poele` | 1.0 s | Poêle en fonte : choc mat et retenu. |  |
| `impact_metal_poele` | 1.5 s | Poêle en fonte : gros coup de gong. |  |
| `ranger_poele` | 1.0 s | On raccroche la poêle. |  |
| `sortir_poele` | 1.0 s | On décroche la poêle. |  |

#### Coup-de-poing américain

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `chute_poing_americain` | 1.2 s | Le coup-de-poing tombe sur le plancher. |  |
| `coup_dans_le_vide_poing_americain` | 1.0 s | Coup-de-poing américain : l'arme fend l'air. |  |
| `impact_bois_poing_americain` | 1.0 s | Coup-de-poing américain : le bois résonne et craque. |  |
| `impact_corps_poing_americain` | 1.0 s | Coup-de-poing américain : choc mat et retenu. |  |
| `ranger_poing_americain` | 1.0 s | On remet le coup-de-poing en poche. |  |
| `sortir_poing_americain` | 1.0 s | On enfile le coup-de-poing. |  |

#### Batte de baseball

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_batte_baseball` | 1.0 s | Batte de baseball : l'arme fend l'air. |  |
| `impact_bois_batte_baseball` | 1.0 s | Batte de baseball : le bois résonne et craque. |  |
| `impact_corps_batte_baseball` | 1.0 s | Batte de baseball : choc mat et retenu. |  |

#### Canne de marche

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_canne` | 1.0 s | Canne : l'arme fend l'air. |  |
| `impact_bois_canne` | 1.0 s | Canne : le bois résonne et craque. |  |
| `impact_corps_canne` | 1.0 s | Canne : choc mat et retenu. |  |

#### Clé à molette

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_cle_a_molette` | 1.0 s | Clé à molette : l'arme fend l'air. |  |
| `impact_bois_cle_a_molette` | 1.0 s | Clé à molette : le bois résonne et craque. |  |
| `impact_corps_cle_a_molette` | 1.0 s | Clé à molette : choc mat et retenu. |  |

#### Hachette

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_hachette` | 1.0 s | Hachette : l'arme fend l'air. |  |
| `impact_bois_hachette` | 1.0 s | Hachette : le bois résonne et craque. |  |
| `impact_corps_hachette` | 1.0 s | Hachette : choc mat et retenu. |  |

#### Marteau de charpentier

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_marteau` | 1.0 s | Marteau : l'arme fend l'air. |  |
| `impact_bois_marteau` | 1.0 s | Marteau : le bois résonne et craque. |  |
| `impact_corps_marteau` | 1.0 s | Marteau : choc mat et retenu. |  |

#### Masse de tranchée

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_masse_tranchee` | 1.0 s | Masse de tranchée : l'arme fend l'air. |  |
| `impact_bois_masse_tranchee` | 1.0 s | Masse de tranchée : le bois résonne et craque. |  |
| `impact_corps_masse_tranchee` | 1.0 s | Masse de tranchée : choc mat et retenu. |  |

#### Matraque

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_matraque` | 1.0 s | Matraque : l'arme fend l'air. |  |
| `impact_bois_matraque` | 1.0 s | Matraque : le bois résonne et craque. |  |
| `impact_corps_matraque` | 1.0 s | Matraque : choc mat et retenu. |  |

#### Pelle-bêche de tranchée

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_pelle_tranchee` | 1.0 s | Pelle-bêche : l'arme fend l'air. |  |
| `impact_bois_pelle_tranchee` | 1.0 s | Pelle-bêche : le bois résonne et craque. |  |
| `impact_corps_pelle_tranchee` | 1.0 s | Pelle-bêche : choc mat et retenu. |  |

#### Pied-de-biche

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_pied_de_biche` | 1.0 s | Pied-de-biche : l'arme fend l'air. |  |
| `impact_bois_pied_de_biche` | 1.0 s | Pied-de-biche : le bois résonne et craque. |  |
| `impact_corps_pied_de_biche` | 1.0 s | Pied-de-biche : choc mat et retenu. |  |

### Armes d'hast et outils longs

#### Hache d'abattage

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `abattre_hache_abattage` | 1.5 s | Hache d'abattage : la hache entame le tronc. |  |
| `coup_dans_le_vide_hache_abattage` | 1.0 s | Hache d'abattage : la lame siffle. | rouillé |
| `impact_bois_hache_abattage` | 1.0 s | Hache d'abattage : la lame entame le bois. | rouillé |
| `impact_corps_hache_abattage` | 1.0 s | Hache d'abattage : choc sourd et retenu. | rouillé |

#### Faux

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_faux` | 1.0 s | Faux : la lame siffle. |  |
| `faucher_faux` | 1.5 s | Faux : la faux couche l'herbe. |  |
| `impact_bois_faux` | 1.0 s | Faux : la lame entame le bois. |  |
| `impact_corps_faux` | 1.0 s | Faux : choc sourd et retenu. |  |

#### Foëne à grenouilles

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_foene` | 1.0 s | Foëne : la lame siffle. | rouillé |
| `impact_bois_foene` | 1.0 s | Foëne : la lame entame le bois. | rouillé |
| `impact_corps_foene` | 1.0 s | Foëne : choc sourd et retenu. | rouillé |
| `impact_eau_foene` | 1.0 s | Foëne : petit plouf vif. |  |

#### Fourche à foin

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_fourche` | 1.0 s | Fourche : la lame siffle. |  |
| `impact_bois_fourche` | 1.0 s | Fourche : la lame entame le bois. |  |
| `impact_corps_fourche` | 1.0 s | Fourche : choc sourd et retenu. |  |

#### Gaffe de batelier

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_gaffe` | 1.0 s | Gaffe : la lame siffle. | rouillé |
| `impact_bois_gaffe` | 1.0 s | Gaffe : la lame entame le bois. | rouillé |
| `impact_corps_gaffe` | 1.0 s | Gaffe : choc sourd et retenu. | rouillé |

#### Harpon à alligator

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_harpon` | 1.0 s | Harpon : la lame siffle. | rouillé |
| `impact_bois_harpon` | 1.0 s | Harpon : la lame entame le bois. | rouillé |
| `impact_corps_harpon` | 1.0 s | Harpon : choc sourd et retenu. | rouillé |
| `impact_eau_harpon` | 1.5 s | Harpon : le harpon plonge, la ligne file. |  |

#### Épieu de chasse

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_lance` | 1.0 s | Épieu : la lame siffle. | rouillé |
| `impact_bois_lance` | 1.0 s | Épieu : la lame entame le bois. | rouillé |
| `impact_corps_lance` | 1.0 s | Épieu : choc sourd et retenu. | rouillé |

#### Masse

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_masse` | 1.0 s | Masse : l'arme fend l'air. |  |
| `impact_bois_masse` | 1.0 s | Masse : le bois résonne et craque. |  |
| `impact_corps_masse` | 1.0 s | Masse : choc mat et retenu. |  |

#### Pelle

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_pelle` | 1.0 s | Pelle : l'arme fend l'air. |  |
| `creuser_pelle` | 2.0 s | Pelle : la pelle mord la terre. |  |
| `impact_bois_pelle` | 1.0 s | Pelle : le bois résonne et craque. |  |
| `impact_corps_pelle` | 1.0 s | Pelle : choc mat et retenu. |  |
| `impact_metal_pelle` | 1.5 s | Pelle : la lame sonne sur la pierre. |  |

#### Pioche

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_pioche` | 1.0 s | Pioche : l'arme fend l'air. |  |
| `creuser_pioche` | 2.0 s | Pioche : la pioche attaque la terre dure. |  |
| `impact_bois_pioche` | 1.0 s | Pioche : le bois résonne et craque. |  |
| `impact_corps_pioche` | 1.0 s | Pioche : choc mat et retenu. |  |

#### Rame de pirogue

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `coup_dans_le_vide_rame` | 1.0 s | Rame : l'arme fend l'air. |  |
| `impact_bois_rame` | 1.0 s | Rame : le bois résonne et craque. |  |
| `impact_corps_rame` | 1.0 s | Rame : choc mat et retenu. |  |
| `pagayer_rame` | 2.0 s | Rame : la rame fend l'eau. |  |

### Armes de trait

#### Arbalète artisanale

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `chute_arbalete` | 1.2 s | L'arbalète tombe sur le plancher. |  |
| `corde_arbalete_arbalete` | 2.0 s | Arbalète : la corde s'accroche. | neuf, rouillé, usé |
| `ranger_arbalete` | 1.0 s | On range l'arbalète. |  |
| `sortir_arbalete` | 1.0 s | On sort l'arbalète. |  |
| `tir_arbalete` | 1.5 s | Tir de arbalète : claquement lourd de la corde. |  |

#### Arc de chasse en if

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `chute_arc` | 1.2 s | L'arc tombe sur le plancher. |  |
| `corde_tendue_arc` | 1.5 s | Arc : le bois grince, la corde se tend. | neuf, rouillé, usé |
| `ranger_arc` | 1.0 s | On passe l'arc dans le dos. |  |
| `sortir_arc` | 1.0 s | On décroche l'arc de son dos. |  |
| `tir_arc` | 1.5 s | Tir de arc : la corde claque, la flèche siffle. |  |

#### Flèche de chasse

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `chute_fleche` | 1.2 s | La flèche tombe sur le plancher. |  |
| `coup_dans_le_vide_fleche` | 1.0 s | Flèche : la lame siffle. | rouillé |
| `impact_bois_fleche` | 0.8 s | Flèche : la flèche se plante et vibre. |  |
| `impact_corps_fleche` | 1.0 s | Flèche : choc sourd et retenu. | rouillé |
| `ranger_fleche` | 1.0 s | On remet la flèche au carquois. |  |
| `sifflement_fleche` | 1.0 s | Flèche : la flèche siffle. |  |
| `sortir_fleche` | 1.0 s | On tire une flèche du carquois. |  |

#### Lance-pierre

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `chute_lance_pierre` | 1.2 s | Le lance-pierre tombe sur le plancher. |  |
| `elastique_tendu_lance_pierre` | 1.0 s | Lance-pierre : l'élastique s'étire. | neuf, rouillé, usé |
| `ranger_lance_pierre` | 1.0 s | On remet le lance-pierre dans sa poche. |  |
| `sortir_lance_pierre` | 1.0 s | On sort le lance-pierre de sa poche. |  |
| `tir_lance_pierre` | 1.0 s | Tir de lance-pierre : claquement d'élastique. |  |

### Explosifs

#### Bouteille incendiaire

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `chute_bouteille` | 1.2 s | La bouteille tombe sans casser. |  |
| `explosion_bouteille_incendiaire` | 4.0 s | Bouteille incendiaire : le verre casse, tout s'enflamme. |  |
| `meche_bouteille_incendiaire` | 3.0 s | Bouteille incendiaire : le chiffon brûle. |  |
| `ranger_bouteille` | 1.0 s | On range la bouteille. |  |
| `sortir_bouteille` | 1.0 s | On sort la bouteille de la sacoche. |  |

#### Grenade

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `chute_explosif` | 1.2 s | Un objet de fonte dans une sacoche tombe sur le plancher. |  |
| `cuillere_grenade` | 1.0 s | Grenade : la cuillère saute. | neuf, rouillé, usé |
| `explosion_grenade` | 4.0 s | Explosion de grenade, terre qui retombe. |  |
| `goupille_grenade` | 1.0 s | Grenade : la goupille sort. | neuf, rouillé, usé |
| `ranger_explosif` | 1.0 s | On range un objet de fonte dans une sacoche. |  |
| `rebond_grenade` | 1.0 s | La grenade rebondit et roule. |  |
| `sortir_explosif` | 1.0 s | On sort un objet de fonte dans une sacoche. |  |

#### Bâton de dynamite

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `explosion_dynamite` | 5.0 s | Bâton de dynamite : forte explosion, pierres qui retombent. |  |
| `meche_dynamite` | 5.0 s | Bâton de dynamite : la mèche grésille. | neuf, rouillé, usé |

#### Paquet de dynamite

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `explosion_paquet_dynamite` | 7.0 s | Paquet de dynamite : explosion énorme. |  |
| `meche_paquet_dynamite` | 5.0 s | Paquet de dynamite : la mèche grésille. | neuf, rouillé, usé |

### Armes de position

#### Canardière de chasse au marché

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `cartouches_canardiere` | 1.5 s | Canardière : on pousse un obus de chasse dans la culasse. | neuf, rouillé, usé |
| `tir_canardiere` | 5.0 s | Tir de canardière : coup de canon sur l'eau, les oiseaux s'envolent. |  |
| `tir_lointain_canardiere` | 7.0 s | Tir de canardière entendu de loin, étouffé, avec écho. |  |
| `verrou_ferme_canardiere` | 1.5 s | Canardière : le verrou pousse et se ferme. | neuf, rouillé, usé |
| `verrou_ouvre_canardiere` | 1.5 s | Canardière : le verrou se lève et recule. | neuf, rouillé, usé |

#### Canon de campagne de 75 mm

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `culasse_canon_ferme_canon_campagne` | 2.0 s | Canon de 75 : la culasse du canon claque. | neuf, rouillé, usé |
| `culasse_canon_ouvre_canon_campagne` | 2.0 s | Canon de 75 : la culasse du canon s'ouvre. | neuf, rouillé, usé |
| `explosion_canon_campagne` | 6.0 s | Obus qui éclate au loin. |  |
| `obus_entre_canon_campagne` | 1.5 s | Canon de 75 : l'obus lourd entre dans la chambre. | neuf, rouillé, usé |
| `sifflement_canon_campagne` | 2.5 s | Sifflement de l'obus qui tombe. |  |
| `tir_canon_campagne` | 6.0 s | Tir de canon de 75 : énorme coup de canon qui fait trembler le sol. |  |
| `tir_lointain_canon_campagne` | 8.0 s | Tir de canon de 75 entendu de loin, étouffé, avec écho. |  |

#### Mitrailleuse sur trépied

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `culasse_mitrailleuse` | 1.2 s | Mitrailleuse sur trépied : la culasse claque. | neuf, rouillé, usé |
| `tir_lointain_mitrailleuse` | 7.0 s | Tir de mitrailleuse sur trépied entendu de loin, étouffé, avec écho. |  |
| `tir_mitrailleuse` | 5.0 s | Tir de mitrailleuse sur trépied : longue rafale régulière et martelée. |  |

#### Mortier de tranchée

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `explosion_mortier` | 6.0 s | Obus qui éclate au loin. |  |
| `obus_tube_mortier` | 1.5 s | Mortier de tranchée : l'obus glisse dans le tube. | neuf, usé |
| `sifflement_mortier` | 2.5 s | Sifflement de l'obus qui tombe. |  |
| `tir_lointain_mortier` | 5.0 s | Tir de mortier de tranchée entendu de loin, étouffé, avec écho. |  |
| `tir_mortier` | 3.0 s | Tir de mortier de tranchée : coup sourd et creux sortant du tube. |  |

### Communs à plusieurs armes

#### Commun

| Son | Durée | Description | Variantes |
|---|---|---|---|
| `chute_arme_blanche` | 1.2 s | Une lame et son fourreau tombe sur le plancher. |  |
| `chute_arme_contondante` | 1.2 s | Un outil à manche de bois tombe sur le plancher. |  |
| `chute_arme_d_epaule` | 1.2 s | Une arme longue tombe sur le plancher. |  |
| `chute_arme_de_poing` | 1.2 s | Une arme de poing tombe sur le plancher. |  |
| `chute_arme_de_position` | 1.2 s | Un matériel d'acier très lourd tombe sur le plancher. |  |
| `chute_dynamite` | 1.2 s | La dynamite tombe sur le plancher. |  |
| `chute_outil_fer` | 1.2 s | L'outil de fer tombe sur le plancher. |  |
| `chute_outil_long` (canon long) | 1.2 s | Un outil à long manche tombe sur le plancher. |  |
| `ranger_arme_blanche` | 1.0 s | On range une lame et son fourreau. |  |
| `ranger_arme_contondante` | 1.0 s | On range un outil à manche de bois. |  |
| `ranger_arme_d_epaule` | 1.0 s | On range une arme longue. |  |
| `ranger_arme_d_epaule_bretelle` | 1.0 s | On range une arme longue. |  |
| `ranger_arme_de_poing` | 1.0 s | On range une arme de poing. |  |
| `ranger_dynamite` | 1.0 s | On range la dynamite. |  |
| `ranger_outil_fer` | 1.0 s | On range l'outil de fer. |  |
| `ranger_outil_long` (canon long) | 1.0 s | On range un outil à long manche. |  |
| `ranger_piece_lourde` | 1.0 s | On replie la pièce. |  |
| `rebond_dynamite` | 1.0 s | La dynamite retombe et roule. |  |
| `sortir_arme_blanche` | 1.0 s | On sort une lame et son fourreau. |  |
| `sortir_arme_contondante` | 1.0 s | On sort un outil à manche de bois. |  |
| `sortir_arme_d_epaule` | 1.0 s | On sort une arme longue. |  |
| `sortir_arme_d_epaule_bretelle` | 1.0 s | On sort une arme longue. |  |
| `sortir_arme_de_poing` | 1.0 s | On sort une arme de poing. |  |
| `sortir_dynamite` | 1.0 s | On sort la dynamite de la sacoche. |  |
| `sortir_outil_fer` | 1.0 s | On sort l'outil de fer. |  |
| `sortir_outil_long` (canon long) | 1.0 s | On sort un outil à long manche. |  |
| `sortir_piece_lourde` | 1.0 s | On met la pièce en place. |  |
| `tir_lointain_revolver_court` (canon court) | 4.5 s | Tir de revolver à canon court entendu de loin, étouffé, avec écho. |  |
| `tir_revolver_court` (canon court) | 2.5 s | Tir de revolver à canon court : claquement sec et agressif. |  |
