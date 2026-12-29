#!/usr/bin/env python3
"""Écrit les scénarios d'essai de P1 et P2 dans out/scenarios/{p1,p2,tout}/<cas>.json.

Le même fichier se joue dans le monde factice (tools/histoire_essais/tests.sh) et dans Unreal (tools/histoire_essais/jouer.sh --essai p2/laisse).
Les attendus viennent des « tests » écrits dans monde/histoire/dernieres_peaux/recit/dp.p : le nom du cas est le leur.

Actions : aller {point|acteur|xy|piege, m, par:[chemin, a, b]} (+ jusqu_a ; une séquence filmée qui commence l'arrête), geste (+ fois, rate), choisir, attendre (secondes ou signal), viser, tirer (+ a_cote),
frapper, regarder, presser, controle (attendu vérifié en route), reprendre (enregistrer puis relire), image (capture, dans Unreal seulement).
"""
import json
import os

RACINE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
SORTIE = os.path.join(RACINE, 'out', 'scenarios')


# ---- raccourcis
def va(point=None, m=0.8, **k):
    but = {'m': m}
    but.update({c: k.pop(c) for c in ('xy', 'piege', 'acteur', 'par') if c in k})
    if point:
        but['point'] = point
    return dict(aller=but, **k)


def g(nom, fois=1, **k):
    return dict(geste=nom, fois=fois, **k)


def choix(c, **k):
    return dict(choisir=c, **k)


def attend(x, max_s=300):
    return dict(attendre=x, max_s=max_s)


def fin(noeud, max_s=300):
    return attend({'sorte': 'fin_de', 'noeud': noeud}, max_s)


def etat(qui, e, max_s=300):
    return attend({'sorte': 'etat', 'qui': qui, 'etat': e}, max_s)


def dite(r, max_s=60):
    return attend({'sorte': 'replique', 'replique': r}, max_s)


def dist(a, b, m, op='<'):
    return {'sorte': 'distance', 'qui': a, 'op': op, 'm': m, 'cible': b}


def img(nom, s=0.0):
    return {'image': nom, 's': s}


PARTIS = attend({'sorte': 'partis'}, 900)
V, O, D, T = 'virgil_sligh', 'orrin_sligh', 'dewey_sligh', 'toby_harlan'
LAC = {'sorte': 'zone', 'qui': 'abel', 'zone': 'lac'}

# ---- P1
P1_E1 = [img('p1_plafond', 2), attend(6.5), g('compter', 2), img('p1_mains'), g('s_asseoir'), g('se_lever', 2), g('s_habiller'), img('p1_piece', 1),
         va('seuil'), img('p1_cour', 0.5), va('billot', 1.6), fin('dp.p.1.e1')]
P1_BOIS = []
for i in range(6):
    P1_BOIS += [g('poser_rondin'), g('fendre')] + ([img('p1_hache', 0.5)] if i == 1 else [])
P1_E2 = P1_BOIS + [choix('c_un_air'), fin('dp.p.1.e2.m2'), g('prendre_brassee'), g('poser_brassee'), g('prendre_brassee'), g('poser_brassee'), fin('dp.p.1.e2')]
P1_E3 = [g('s_attabler'), attend(3), img('p1_soupe'), choix('c_dois'), fin('dp.p.1.e3')]
P1_E4 = [g('manger'), g('lire_lettre'), g('ranger_lettre'), dite('k_va'), attend(1), va('poele', 1.0), fin('dp.p.1', 120)]
P1 = P1_E1 + P1_E2 + P1_E3 + P1_E4

# ---- P2
EQUIPE = [g('prendre_carabine'), g('chausser'), img('p2_e1_porte', 0.3)]
P2_E1 = EQUIPE + [va(piege=1, m=0.9, par=['ligne', 0, 2]), g('relever'), img('p2_e1_piege', 0.2), g('retendre'),
                  va(piege=2, m=1.2, par=['ligne', 2, 3]), va(piege=3, m=0.9, par=['ligne', 3, 5]), img('p2_e1_banquette', 0.2), g('relever'), g('retendre'), fin('dp.p.2.e1')]
P2_E2 = [va('creux', 2.0, max_s=200), g('lire_creux'), img('p2_e2_creux', 0.2), g('recouvrir'), fin('dp.p.2.e2')]
P2_E3 = [va('lisiere'), img('p2_e3_pins', 0.2), va('place_toby', 5.95), attend(3), img('p2_e3_film_1'), attend(6), img('p2_e3_film_2'), choix('c_noeud'), attend(8),
         img('p2_e3_film_5'), fin('dp.p.2.e3')]
# de la sortie des pins à l'avancée
P2_E4 = [va(piege=5, m=1.5, par=['toby', 0, 3]), img('p2_e4_toby', 0.2), va(piege=6, m=0.9, par=['toby', 3, 5]), g('relever'), g('retendre'),
         va(piege=7, m=1.5, par=['toby', 5, 7]), va(piege=8, m=1.0, par=['toby', 7, 10]), g('lire_piege_vide'), g('lire_traces'), img('p2_e4_traces', 0.2), dite('les_sligh'),
         va(piege=9, m=2.0, par=['toby', 10, 11]), dite('dix_jours'), va('avancee', 2.0, par=['toby', 11, 12]), img('p2_e5_avancee', 1), fin('dp.p.2.e4')]
P2_AVANT = P2_E1 + P2_E2 + P2_E3 + P2_E4
DESCEND = [va(acteur=V, m=28, jusqu_a={'sorte': 'etat', 'qui': V, 'etat': 'en_joue'}), img('p2_e5_face', 1), dite('mort')]
PRISE = [va(acteur=V, m=1.5), g('prise'), img('p2_e5_prise', 0.2)]
FILM6 = [va('traineau', 4.0, max_s=300), attend(2.5), img('p2_e6_film_1'), attend(6), img('p2_e6_film_2'), fin('dp.p.2.e6.m2')]
FIN = [fin('dp.p.2', 60), img('p2_fin', 1)]

LAISSE = [va('avancee', 3.0), attend(2), img('p2_e5_rive'), choix('c_non'), dite('douze_rive'), PARTIS] + FIN
MOITIE = DESCEND + PRISE + [choix('c_moitie'), dite('ton_fusil'), g('rendre'), PARTIS] + FILM6 + FIN
REPRIS = DESCEND + PRISE + [choix('c_douze', reflexion_s=0.3), dict(frapper=O), attend(0.6), img('p2_e5_coup'), PARTIS] + FILM6 + FIN
TIRE = [attend(1), dict(tirer=V), attend(0.5), img('p2_e5_tir')]
TUES = TIRE + [PARTIS] + FILM6 + FIN

DEFAUT = {'variables': {'p2_sligh': 'laisse', 'p2_peaux_reprises': 0, 'violence.premiere_faite': False, 'camp.soir_de_violence': False, 'pays.morts_connues': 0}}
SANS_VIOLENCE = {'violence.premiere_faite': False, 'camp.soir_de_violence': False, 'pays.morts_connues': 0}
VIOLENCE = {'violence.premiere_faite': True, 'camp.soir_de_violence': True, 'camp.siffle': False}
TROIS = [V, O, D]
E_LAISSE = {'variables': dict(SANS_VIOLENCE, p2_sligh='laisse', p2_peaux_reprises=0, **{'pays.hautes_montagnes': 'a_cede'}), 'vivants': TROIS + [T], 'traineau_parti': True,
            'faits': ['dp.p.2.e5'], 'pas_faits': ['dp.p.2.e6'], 'chutes': 0}
E_MOITIE = {'variables': dict(SANS_VIOLENCE, p2_sligh='moitie', p2_peaux_reprises=6, **{'pays.hautes_montagnes': 'a_tenu_tete'}), 'vivants': TROIS + [T],
            'objets': {'fusil_sligh': V}, 'faits': ['dp.p.2.e6'], 'dites': ['fusil_rendu', 'vide', 'si_tu_veux', 'compte_noeuds'], 'tues': ['douze_reprises'], 'traineau_parti': False, 'chutes': 0}
E_REPRIS = {'variables': dict(VIOLENCE, p2_sligh='repris', p2_peaux_reprises=12, **{'pays.hautes_montagnes': 'a_tenu_tete', 'pays.morts_connues': 0}), 'vivants': TROIS + [T],
            'faits': ['dp.p.2.e6'], 'dites': ['douze_reprises', 'si_tu_veux'], 'tues': ['fusil_rendu'], 'chutes': 0}
E_TUES = {'variables': dict(VIOLENCE, p2_sligh='tues', p2_peaux_reprises=12, **{'pays.hautes_montagnes': 'a_tue', 'pays.morts_connues': 1}), 'morts': [V], 'vivants': [O, D, T],
          'faits': ['dp.p.2.e6'], 'dites': ['ou', 'si_tu_veux'], 'tues': ['fusil_rendu', 'douze_reprises'], 'traineau_parti': False, 'chutes': 0}


def plus(e, **k):
    r = json.loads(json.dumps(e))
    for c, v in k.items():
        r[c] = dict(r.get(c, {}), **v) if isinstance(v, dict) else r.get(c, []) + v if isinstance(v, list) else v
    return r


PINS = {'savoirs': ['abel:toby_releve_lignes', 'abel:sligh_pillent', 'abel:appat_strychnine', 'toby_harlan:abel_debout']}
CAS = {'p1': {}, 'p2': {}, 'tout': {}}


def cas(groupe, nom, actions, attendu, depart=None):
    CAS[groupe][nom] = dict({'nom': nom, 'actions': actions, 'attendu': attendu}, **({'depart': depart} if depart else {}))


# ---------------------------------------------------------------- P1
cas('p1', 'debout', P1_E1 + [{'controle': {'phrase': 'Payer ma soupe.'}}] + P1_E2 + [{'controle': {'phrase': 'Manger.'}}] + P1_E3 + [{'controle': {'phrase': 'Lire.'}}] + P1_E4[:4] + [{'controle': {'dites': ['cinq', 'trois_et_deux', 'tu_tiens_debout', 'une', 'deux', 'trois', 'quatre', 'ca_coule', 'six_au_lieu_de_cinq', 'sept', 'k_bon', 'sent_la_soupe', 'k_dois', 'k_mort', 'k_va']}}] + P1_E4[4:],
    {'faits': ['dp.p.1'], 'phrase': 'Relever ma ligne.', 'etape': 'dp.p.2.e1', 'variables': {'p2_sligh': 'laisse', 'violence.premiere_faite': False, 'p2_peaux_reprises': 0, 'pays.morts_connues': 0},
     'objets': {'lettre_philomene_1926': 'abel', 'boite_tabac': 'abel', 'carabine': 'refuge', 'raquettes': 'refuge'},
     'sans_savoirs': ['joueur:mains_d_en_bas'], 'vivants': ['enoch_kittredge']})
cas('p1', 'hache_ratee', [g('poser_rondin'), g('fendre', 3, rate=True), {'controle': {'gestes': {'fendre': 0, 'poser_rondin': 1}}}, g('fendre')],
    {'gestes': {'fendre': 1, 'poser_rondin': 1}, 'etape': 'dp.p.1.e2'}, 'dp.p.1.e2')
cas('p1', 'hors_de_la_cour', [va(xy=[-960, 3640], jusqu_a={'sorte': 'attente', 's': 60}), {'controle': {'dites': ['pas_sans_raquettes']}}, va('billot', 1.5), g('poser_rondin')],
    {'gestes': {'poser_rondin': 1}, 'etape': 'dp.p.1.e2'}, 'dp.p.1.e2')
cas('p1', 'mains_prises', [va(acteur='enoch_kittredge', m=1.2), {'presser': 'frapper'}, attend(0.5), dict(viser='enoch_kittredge', s=1), dict(tirer='enoch_kittredge'), va('clou', 1.0),
                           {'presser': 'prendre'}, attend(1)], {'vivants': ['enoch_kittredge'], 'objets': {'carabine': 'refuge'}, 'variables': SANS_VIOLENCE}, 'dp.p.1.e2')
cas('p1', 'silences', P1_BOIS + [fin('dp.p.1.e2.m2'), g('prendre_brassee'), g('poser_brassee'), g('prendre_brassee'), g('poser_brassee'), g('s_attabler'), fin('dp.p.1.e3')],
    {'dites': ['k_fin', 'k_rien'], 'tues': ['k_dois', 'k_bon'], 'etape': 'dp.p.1.e4'}, 'dp.p.1.e2')
cas('p1', 'lettre_relue', [g('lire_lettre'), g('lire_lettre'), g('manger', 4), g('ranger_lettre'), dite('k_va'), attend(1), va('poele', 1), fin('dp.p.1', 120)],
    {'gestes': {}, 'faits': ['dp.p.1'], 'objets': {'lettre_philomene_1926': 'abel'}}, 'dp.p.1.e4')
cas('p1', 'descendu', P1_BOIS + [g('voir_traineau'), choix('c_danse'), fin('dp.p.1.e2.m2'), g('prendre_brassee'), g('poser_brassee'), g('prendre_brassee'), g('poser_brassee'), g('s_attabler'), choix('c_descendu'),
                                fin('dp.p.1.e3')], {'dites': ['k_pas_ici', 'k_descendu']}, 'dp.p.1.e2')
cas('p1', 'reprise', [{'reprendre': 1}, attend(1), {'controle': {'etape': 'dp.p.1.e3', 'phrase': 'Manger.'}}, g('s_attabler'), choix('c_dois'), fin('dp.p.1.e3')],
    {'etape': 'dp.p.1.e4'}, 'dp.p.1.e3')

# ---------------------------------------------------------------- P2, étapes 1 à 4
cas('p2', 'depart_p2', [attend(1)], plus(DEFAUT, objets={'carabine': 'refuge', 'raquettes': 'refuge'}, phrase='Relever ma ligne.', etape='dp.p.2.e1', ceinture=0), 'dp.p.2.e1')
cas('p2', 'sans_carabine', [g('chausser'), va(xy=[-952, 3632], jusqu_a={'sorte': 'attente', 's': 20}), {'controle': {'objets': {'carabine': 'refuge'}}}, g('prendre_carabine'), va('seuil', 1.0, max_s=30)],
    {'objets': {'carabine': 'abel', 'raquettes': 'abel'}}, 'dp.p.2.e1')
cas('p2', 'rate', EQUIPE + [va(piege=1, m=0.9, par=['ligne', 0, 2]), g('relever'), g('retendre', rate=True), {'controle': {'pieges': {'1': 'claque'}, 'ceinture': 1}}, g('retendre')],
    {'pieges': {'1': 'tendu'}, 'ceinture': 1, 'dites': ['pas_mon_noeud', 'compte_une']}, 'dp.p.2.e1')
cas('p2', 's_eloigner', EQUIPE + [va(piege=3, m=0.9, par=['ligne', 0, 5]), g('relever'), va(xy=[-1420, 3700], jusqu_a={'sorte': 'attente', 's': 170})],
    {'pieges': {'3': 'releve', '1': 'pris'}, 'ceinture': 1, 'etape': 'dp.p.2.e2'}, 'dp.p.2.e1')
cas('p2', 'avec_toby', P2_E2 + [va('lisiere'), va('place_toby', 5.95), fin('dp.p.2.e3'), va(piege=5, m=1.5, par=['toby', 0, 3]), {'controle': {'etats': {T: 'devant'}}}],
    dict(PINS, vivants=[T], dites=['t2_rien', 'a5_montre']), 'dp.p.2.e2')
cas('p2', 'toby_tue_avant', [va('place_toby', 12), dict(tirer=T), attend(1), {'controle': {'morts': [T], 'variables': dict(VIOLENCE, **{'pays.morts_connues': 1, 'pays.hautes_montagnes': 'a_tue'})}}]
    + [va(piege=8, m=1.0, par=['toby', 0, 10], max_s=700), g('lire_piege_vide'), g('lire_traces'), va('avancee', 2.0, par=['toby', 10, 12]), attend({'sorte': 'replique', 'replique': 'patin'})] + DESCEND + PRISE
    + [choix('c_moitie'), g('rendre'), PARTIS, va('traineau', 1.2), attend(3)],
    {'morts': [T], 'variables': {'pays.morts_connues': 1, 'pays.hautes_montagnes': 'a_tue', 'p2_sligh': 'moitie', 'p2_peaux_reprises': 6}, 'pas_faits': ['dp.p.2.e6', 'dp.p.2.e3'],
     'tues': ['les_sligh', 'dix_jours', 'd_ici', 'compte_noeuds', 't1'], 'faits': ['dp.p.2.e5', 'dp.p.2']}, 'dp.p.2.e3')
cas('p2', 'toby_tue_apres', [va('place_toby', 5.95), fin('dp.p.2.e3'), attend(2), dict(tirer=T), attend(1)], {'morts': [T], 'variables': dict(VIOLENCE, **{'pays.morts_connues': 1})}, 'dp.p.2.e3')
cas('p2', 'arme_a_l_entree', [va('place_toby', 12), dict(viser=T, s=1), va('place_toby', 5.95), dite('t2_baisse', 120)], {'vivants': [T], 'variables': SANS_VIOLENCE}, 'dp.p.2.e3')
cas('p2', 'droit_au_lac', EQUIPE + [va(xy=[-870, 3672], par=['ligne', 0, 1]), va(xy=[-540, 3700], max_s=400), va(xy=[-330, 3790], max_s=300), {'controle': {'etape': 'dp.p.2.e1', 'pas_faits': ['dp.p.2.e4', 'dp.p.2.e5']}},
                                  attend(5)], {'etape': 'dp.p.2.e1', 'variables': {'p2_sligh': 'laisse'}}, 'dp.p.2.e1')
cas('p2', 'toby_accompagne', [va('place_toby', 5.95), fin('dp.p.2.e3'), va(xy=[-1226, 3785], par=['ligne', 7, 5], max_s=200), va(xy=[-952, 3632], par=['ligne', 5, 1], max_s=400), attend(6), va(acteur=T, m=4),
                              dict(viser=T, s=2), {'controle': {'etats': {T: 'vise'}}}, dict(frapper=T), attend(1), {'controle': {'etats': {T: 'a_terre'}}}, attend(6),
                              va(xy=[-540, 3700], par=['ligne', 15, 17], max_s=500), g('lire_traces'), attend(3)],
    {'vivants': [T], 'variables': {'violence.premiere_faite': True, 'pays.morts_connues': 0}, 'dites': ['trace_fraiche'], 'etats': {T: 'derriere'}}, 'dp.p.2.e3')

# ---------------------------------------------------------------- P2, la glace
E5 = 'dp.p.2.e5'
cas('p2', 'laisse', LAISSE, E_LAISSE, E5)
cas('p2', 'rive_six_minutes', [attend(365, 400), PARTIS], E_LAISSE, E5)
cas('p2', 'moitie', MOITIE, E_MOITIE, E5)
cas('p2', 'repris', REPRIS, E_REPRIS, E5)
cas('p2', 'tues_un', TUES, E_TUES, E5)
cas('p2', 'tues_trois', TIRE + [dict(tirer=O), dict(tirer=D), PARTIS] + FILM6, {'morts': TROIS, 'variables': dict(VIOLENCE, p2_sligh='tues', **{'pays.morts_connues': 3, 'pays.hautes_montagnes': 'a_tue'}),
                                                                                           'faits': ['dp.p.2.e6']}, E5)
cas('p2', 'gardez', DESCEND + [choix('c_gardez'), PARTIS], plus(E_LAISSE, dites=['garde']), E5)
cas('p2', 'c_est_ma_ligne', DESCEND + [choix('c_ma_ligne'), dite('reste')] + PRISE + [choix('c_moitie'), g('rendre'), PARTIS], {'variables': {'p2_sligh': 'moitie'}, 'dites': ['reste'], 'chutes': 0}, E5)
cas('p2', 'deuxieme_coup', DESCEND + PRISE + [choix('c_douze', reflexion_s=0.3), dict(frapper=O), attend(1.2), dict(frapper=O), PARTIS],
    {'morts': [O], 'vivants': [V, D], 'variables': {'p2_sligh': 'tues', 'pays.morts_connues': 1}}, E5)
cas('p2', 'coup_virgil', DESCEND + PRISE + [dict(frapper=V), attend(1), {'controle': {'etats': {V: 'assis'}, 'issue': 'repris'}}, PARTIS],
    {'vivants': TROIS, 'variables': {'p2_sligh': 'repris', 'p2_peaux_reprises': 12}}, E5)
cas('p2', 'moitie_puis_tir', DESCEND + PRISE + [choix('c_moitie'), dict(tirer=D), PARTIS], {'morts': [D], 'variables': {'p2_sligh': 'tues', 'p2_peaux_reprises': 12}}, E5)
cas('p2', 'sortie_tardive', DESCEND + PRISE + [choix('c_moitie'), dite('ton_fusil'), g('rendre'), attend(25), {'controle': {'issue': 'moitie', 'pas_faits': [E5], 'variables': {'p2_peaux_reprises': 0}}},
                                               dict(tirer=D), PARTIS], {'morts': [D], 'variables': {'p2_sligh': 'tues', 'p2_peaux_reprises': 12, 'violence.premiere_faite': True}}, E5)
cas('p2', 'riposte', DESCEND + [dict(viser=V, s=2.2), attend(3), {'controle': {'chutes': 1, 'etape': E5}}, attend(2)],
    plus(DEFAUT, chutes=1, etape=E5, objets={'fusil_sligh': V, 'raquettes': 'abel'}, etats={V: 'tire'}), E5)
cas('p2', 'manque_puis_fuite', DESCEND + [dict(viser=V, s=1), va('reprise', 3, jusqu_a={'sorte': 'partis'}), PARTIS], E_LAISSE, E5)
cas('p2', 'approche_traineau', [va(acteur=V, m=29, jusqu_a={'sorte': 'etat', 'qui': V, 'etat': 'en_joue'}), dite('mort'), {'controle': {'pas_faits': [E5]}}], plus(DEFAUT, etats={V: 'en_joue', T: 'suit'}), E5)
cas('p2', 'tir_rive_touche', [attend(1), dict(tirer=O), PARTIS], {'morts': [O], 'vivants': [V, D], 'variables': {'p2_sligh': 'tues'}, 'traineau_parti': False}, E5)
cas('p2', 'tir_rive_manque', [attend(1), dict(tirer=V, a_cote=True), attend(2), {'controle': {'etats': {V: 'couvert', O: 'abri', D: 'derriere'}}}, va(xy=[-540, 3700], par=['toby', 12, 10], max_s=400), PARTIS],
    {'variables': dict(SANS_VIOLENCE, p2_sligh='laisse', p2_peaux_reprises=0), 'vivants': TROIS, 'traineau_parti': True}, E5)
cas('p2', 'tir_de_la_rive_manque', [attend(1), dict(tirer=V, a_cote=True), attend(1)] + DESCEND + PRISE + [choix('c_moitie'), g('rendre'), PARTIS], {'variables': {'p2_sligh': 'moitie'}, 'chutes': 0}, E5)
cas('p2', 'emporte_fusil', DESCEND + PRISE + [va('reprise', 5, max_s=400), PARTIS], plus(E_LAISSE, objets={'fusil_sligh': ''}), E5)
cas('p2', 'douze_sans_coup', DESCEND + PRISE + [choix('c_douze', reflexion_s=0.3), va('reprise', 5, max_s=400), PARTIS], {'variables': dict(SANS_VIOLENCE, p2_sligh='laisse'), 'vivants': TROIS, 'chutes': 0}, E5)
cas('p2', 'tomber', DESCEND + PRISE + [choix('c_douze', reflexion_s=0.3), attend(6), {'controle': {'chutes': 1}}], plus(DEFAUT, chutes=1, etape=E5, objets={'fusil_sligh': V}), E5)
cas('p2', 'decoupe', [va(xy=[78, 3820], m=2, max_s=600), va('blocs', 0.5, jusqu_a={'sorte': 'attente', 's': 60})], {'vivants': ['toby_harlan'], 'chutes': 0}, E5)
cas('p2', 'recharge', [attend(1), dict(tirer=V, a_cote=True), dict(tirer=V, a_cote=True), {'presser': 'recharge'}, attend(3)], {'variables': SANS_VIOLENCE}, E5)
cas('p2', 'retour_sur_la_glace', [va(xy=[-300, 3790]), attend(2), {'controle': {'objets': {'raquettes': ''}}}, va(xy=[-330, 3762]), g('remettre_raquettes')], {'objets': {'raquettes': 'abel'}}, E5)
cas('p2', 'tentative', [va(xy=[-300, 3790]), attend(2), {'reprendre': 1}, attend(1)], plus(DEFAUT, etape=E5), E5)

# ---------------------------------------------------------------- d'une traite, du réveil à la fin de P2
for nom, suite, e in (('laisse', LAISSE, E_LAISSE), ('moitie', MOITIE, E_MOITIE), ('repris', REPRIS, E_REPRIS), ('tues', TUES, E_TUES)):
    cas('tout', nom, P1 + P2_AVANT + suite, plus(e, faits=['dp.p.1', 'dp.p.2'], savoirs=PINS['savoirs'], ceinture=3, fini=True))

if __name__ == '__main__':
    n = 0
    for groupe, liste in CAS.items():
        dossier = os.path.join(SORTIE, groupe)
        os.makedirs(dossier, exist_ok=True)
        for f in os.listdir(dossier):
            if f.endswith('.json') and f[:-5] not in liste:
                os.remove(os.path.join(dossier, f))
        for nom, c in liste.items():
            with open(os.path.join(dossier, nom + '.json'), 'w', encoding='utf-8', newline='\n') as f:
                json.dump(c, f, ensure_ascii=False, indent=1)
            n += 1
    print(n, 'scénarios dans', SORTIE)
