# Aides pour écrire une histoire en Python : « from ecriture import * » (tools/histoires dans sys.path).
import json, collections
def U(x, y, z=20): return [int(round(x*100)), int(round(-y*100)), int(z)]
def L(qui, texte, emotion="neutre", jeu="", geste="", tts=""):
    d = collections.OrderedDict(qui=qui, texte=texte, emotion=emotion, jeu=jeu)
    if geste: d["geste"] = geste
    if tts: d["jeu_tts"] = tts
    return d
def N(lignes, choix=None, vers=None, retenir=None):
    d = {"lignes": lignes}
    if choix: d["choix"] = [dict(texte=t, vers=v) for t, v in choix]
    if vers: d["vers"] = vers
    if retenir: d["retenir"] = retenir
    return d
def Dit(t, texte, duree, qui="narrateur", jeu="", tts="", **k):
    d = dict(t=t, dit=texte, duree=duree, jeu=jeu, **k)
    if qui: d["qui"] = qui
    if tts: d["jeu_tts"] = tts
    return d
def A(t, qui, **k): return dict(t=t, qui=qui, **k)
def personne(corps, sexe, nom, voix, voix_en, graine, **k):
    return dict(genre="personne", corps=corps, sexe=sexe, nom=nom, voix=voix, voix_en=voix_en, graine=graine, **k)
class Histoire:
    def __init__(self):
        self.etapes = collections.OrderedDict(); self.dialogues = collections.OrderedDict()
    def E(self, n, **k): self.etapes[n] = k
    def D(self, n, debut="a", **noeuds): self.dialogues[n] = {"debut": debut, "noeuds": noeuds}
    def ecrit(self, ident, **k):
        h = collections.OrderedDict(k); h["etapes"] = self.etapes; h["dialogues"] = self.dialogues
        import os
        d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "unreal", "VieuxCarre", "Data", "histoires", ident, "")
        os.makedirs(d, exist_ok=True)
        json.dump(h, open(d + "histoire.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(ident, len(self.etapes), "étapes", sum(len(n["lignes"]) for x in self.dialogues.values() for n in x["noeuds"].values()), "répliques de dialogue")
