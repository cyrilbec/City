"""Journal des scripts longs : une ligne datée depuis le début, écrite tout de suite (Blender met sa sortie en tampon).

    log = journal("fleuve")
    log("terrain :", 12, "faces")        # [fleuve    3.2s] terrain : 12 faces
"""
import time


def journal(etiquette=""):
    t0 = time.time()
    tete = etiquette + " " if etiquette else ""

    def log(*a):
        print(f"[{tete}{time.time() - t0:6.1f}s]", *a, flush=True)
    return log
