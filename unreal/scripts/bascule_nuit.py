"""Bascule jour / nuit dans le jeu (touche N, voir Config/DefaultInput.ini) ou depuis la console de l'éditeur : py E:/Cities/CityGame/unreal/scripts/bascule_nuit.py
Agit sur le monde du jeu en cours (PIE) ; hors jeu, sur le niveau ouvert (sans l'enregistrer)."""
import importlib
import sys

sys.path.insert(0, "E:/Cities/CityGame/unreal/scripts")
import ciel

importlib.reload(ciel)
m = ciel.monde()
ciel.bascule(ciel.lit_nuit(m) < 0.5, m)
