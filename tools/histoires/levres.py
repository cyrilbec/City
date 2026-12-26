"""Lèvres des passants d'après la voix : des courbes MetaHuman (« Speech2Face », unreal/scripts/visages_histoire.py) aux seize canaux
du greffon VCVisage (mâchoire, lèvres, coins, joues, sourcils). Règle fine sans Unreal : les courbes brutes restent dans out/visages/<id>/.

    python tools/histoires/levres.py <id>              refait les canaux depuis les courbes brutes
    python tools/histoires/levres.py --controle <id>   la bouche suit-elle la voix ? décalage et ressemblance, prise par prise ; code 1 si non
"""
import json
import sys
import wave
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
P = "CTRL_expressions_"
# ordre de ECanal, VCVisageSousSysteme.h : cm, sauf la mâchoire (degrés) et les deux derniers (0 à 1)
CANAUX = ["Machoire", "BasAvant", "BasHaut", "HautAvant", "HautHaut", "GDehors", "GHaut", "GAvant", "DDehors", "DHaut", "DAvant", "Joue", "Sourcil", "SourcilExt",
          "CClin", "Plisse"]


def lire(f):
    return json.loads(Path(f).read_text(encoding="utf-8"))


def canaux(courbes):
    """[[16 valeurs] par image]"""
    n = max(len(v) for v in courbes.values())

    def v(i, *noms):
        """Moyenne des courbes nommées à l'image i (absente : 0)."""
        s = 0.0
        for x in noms:
            c = courbes.get(P + x)
            s += c[min(i, len(c) - 1)] if c else 0.0
        return s / len(noms)
    quatre = lambda x: [x + c for c in ("UL", "UR", "DL", "DR")]
    out = []
    for i in range(n):
        m = min(14.0, 25.0 * v(i, "jawOpen"))
        rond = min(1.0, max(v(i, *quatre("mouthFunnel")), .9 * v(i, *quatre("mouthLipsPurse"))) * 1.25)          # « o », « ou », « w »
        joint = min(1.0, max(v(i, *quatre("mouthLipsTogether")), v(i, "mouthPressUL", "mouthPressUR", "mouthPressDL", "mouthPressDR")))   # « m », « b », « p »
        dent = min(1.0, v(i, "mouthLowerLipBiteL", "mouthLowerLipBiteR") + .5 * v(i, *quatre("mouthLipsTowardsTeeth")))                # « f », « v »
        bas = -.45 * v(i, "mouthLowerLipDepressL", "mouthLowerLipDepressR") + joint * m * .10 + dent * (.12 + m * .06)
        haut = .50 * v(i, "mouthUpperLipRaiseL", "mouthUpperLipRaiseR") - joint * m * .03 + .10 * rond
        c = [m, .45 * rond - .22 * dent, bas - .05 * rond, .40 * rond, haut]
        for s in "LR":
            tire, etire, tombe = v(i, "mouthCornerPull" + s), v(i, "mouthStretch" + s) + .5 * v(i, "mouthDimple" + s), v(i, "mouthCornerDepress" + s)
            c += [.70 * tire + .45 * etire - .65 * rond, .90 * tire - .50 * tombe - .10 * etire, .55 * rond - .35 * tire]
        c += [.60 * v(i, "eyeCheekRaiseL", "eyeCheekRaiseR"),
              .50 * v(i, "browRaiseInL", "browRaiseInR") - .35 * v(i, "browDownL", "browDownR"),
              .50 * v(i, "browRaiseOuterL", "browRaiseOuterR") - .20 * v(i, "browDownL", "browDownR"),
              0.0, .5 * v(i, "eyeSquintInnerL", "eyeSquintInnerR")]
        out.append([round(x, 3) for x in c])
    return out


def volume(wav, ips=30):
    import numpy as np
    with wave.open(str(wav)) as w:
        s = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float)[::w.getnchannels()] / 32768
        f = w.getframerate() // ips
    return np.array([np.sqrt((s[k:k + f] ** 2).mean()) for k in range(0, len(s) - f, f)])


def suit(wav, bouche):
    """(ressemblance de -1 à 1, décalage en ms : positif = la bouche est en retard)"""
    import numpy as np
    a = np.sqrt(volume(wav))
    b = np.convolve(np.asarray(bouche, float), np.ones(3) / 3, "same")
    a = np.convolve(a, np.ones(3) / 3, "same")
    best = (-1.0, 0)
    for d in range(-8, 9):
        x, y = (a[:len(a) - d], b[d:]) if d >= 0 else (a[-d:], b[:d])
        n = min(len(x), len(y))
        if n > 8 and x[:n].std() > 1e-6 and y[:n].std() > 1e-6:
            best = max(best, (float(np.corrcoef(x[:n], y[:n])[0, 1]), d))
    return best[0], best[1] * 1000 / 30


def controle(ident):
    d = RACINE / "unreal/VieuxCarre/Data/histoires" / ident
    prises = lire(d / "voix/prises.json")
    mal = 0
    for nom, x in sorted(prises.items(), key=lambda k: k[1]["qui"]):
        f, wav = d / "visages" / (nom + ".json"), d / "voix" / (nom + ".wav")
        if x["qui"] == "narrateur" or not wav.exists():
            continue
        if not f.exists():
            print(f"{x['qui']:9} {nom} : lèvres absentes"); mal += 1
            continue
        j = lire(f)
        b = j["courbes"].get(P + "jawOpen", [0]) if "courbes" in j else [c[0] for c in j["canaux"]]
        r, ms = suit(wav, b)
        long_ = len(b) / j["ips"]
        faute = [t for t, c in ((f"ressemblance {r:.2f}", r < .30), (f"décalage {ms:.0f} ms", abs(ms) > 100),
                                (f"dure {long_:.1f} s pour {x['duree']} s de voix", abs(long_ - x["duree"]) > .3)) if c]
        mal += bool(faute)
        print(f"{x['qui']:9} {nom} : ressemblance {r:.2f}, décalage {ms:+.0f} ms, mâchoire au plus {max(b):.2f}" + (" — À REVOIR : " + ", ".join(faute) if faute else ""))
    print(f"{ident} : {mal} prise(s) à revoir")
    return mal


def refaire(ident):
    d = RACINE / "unreal/VieuxCarre/Data/histoires" / ident / "visages"
    n = 0
    for f in sorted((RACINE / "out/visages" / ident).glob("*.json")):
        j = lire(f)
        garde = {"courbes": j["courbes"]} if (d / f.name).exists() and "courbes" in lire(d / f.name) else {}      # tête MetaHuman greffée
        (d / f.name).write_text(json.dumps(dict(ips=j["ips"], voix=j["voix"], canaux=canaux(j["courbes"]), **garde), separators=(",", ":")), encoding="utf-8")
        n += 1
    print(f"{n} prises refaites")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    if not a:
        sys.exit(__doc__)
    if "--controle" in sys.argv:
        sys.exit(1 if controle(a[0]) else 0)
    refaire(a[0])
