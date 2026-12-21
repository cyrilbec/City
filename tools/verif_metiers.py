"""Contacts des métiers de la rue avec les objets solides, d'après le relevé du jeu (chantier M7 ; jeu_m7_metiers.py, m7m_trace.json).

    python tools/verif_metiers.py [<m7m_trace.json>]

Chaque relevé (deux par seconde, tous les métiers) est rapporté aux objets solides de `obstacles.py` (repère de city.json) :
  corps (tous)     contact si un objet est à moins de 0,30 m de l'axe ;
  plateau          contact si un objet qui monte jusqu'à lui (au-dessus du plateau moins 2 cm) est à moins de 0,18 m de son centre ;
  diable           roues (0,29 m de part et d'autre de l'essieu, en travers du sens corps -> essieu) : contact à moins de 0,06 m ;
  chariot          contact à moins de 0,30 m de son centre ; brosse du balai : contact à moins de 0,04 m.
Écrit <dossier du relevé>/m7m_contacts.json et sort avec le code 1 s'il reste un contact.
"""
import json
import math
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
import obstacles  # noqa: E402

TRACE = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "out" / "vieux_carre" / "unreal" / "captures" / "m7_metiers" / "m7m_trace.json"
VILLE = RACINE / "out" / "vieux_carre"


def m(p):
    return p[0] / 100.0, -p[1] / 100.0, p[2] / 100.0


def main():
    obs = obstacles.Obstacles(VILLE / "unreal", VILLE / "city.json")
    trace = json.loads(TRACE.read_text(encoding="utf-8"))
    contacts, n, dmin = [], 0, {}

    def note(qui, partie, d, ob, t, p):
        k = f"{qui}/{partie}"
        dmin[k] = min(dmin.get(k, 9.0), round(d, 3))
        return {"t": t, "metier": qui, "partie": partie, "distance_m": round(d, 3), "objet": ob.nom, "id": ob.ident, "x": round(p[0], 2), "y": round(p[1], 2)}

    for r in trace:
        for e in r["metiers"]:
            n += 1
            qui = f"{e['genre']}#{e['id']}"
            x, y, z = m(e["pos"])
            d, ob = obs.plus_proche(x, y, z)
            if ob is not None:
                dmin[f"{qui}/corps"] = min(dmin.get(f"{qui}/corps", 9.0), round(d, 3))
                if d < 0.30:
                    contacts.append(note(qui, "corps", d, ob, r["t"], (x, y)))
            objs = e.get("objets") or []
            if e["genre"] == 0 and objs:
                px, py, pz = m(objs[0][:3])
                d, ob = obs.plus_proche(px, py, z, lambda o, pz=pz: o.z1 < pz - 0.02)
                if ob is not None and d < 0.18:
                    contacts.append(note(qui, "plateau", d, ob, r["t"], (px, py)))
            if e["genre"] == 1:
                ax, ay, az = m(e["essieu"])
                ux, uy = ax - x, ay - y
                L = math.hypot(ux, uy) or 1.0
                ux, uy = ux / L, uy / L
                for lat in (-0.29, 0.29):
                    wx, wy = ax - uy * lat, ay + ux * lat
                    d, ob = obs.plus_proche(wx, wy, z)
                    if ob is not None:
                        dmin[f"{qui}/roue"] = min(dmin.get(f"{qui}/roue", 9.0), round(d, 3))
                        if d < 0.06:
                            contacts.append(note(qui, "roue du diable", d, ob, r["t"], (wx, wy)))
            if e["genre"] == 2 and len(objs) >= 2:
                cx, cy, _ = m(objs[0][:3])
                d, ob = obs.plus_proche(cx, cy, z)
                if ob is not None and d < 0.30:
                    contacts.append(note(qui, "chariot", d, ob, r["t"], (cx, cy)))
                bx, by, bz = m(objs[1][:3])
                if bz - z < 0.2:                                   # brosse au sol
                    d, ob = obs.plus_proche(bx, by, z)
                    if ob is not None and d < 0.04:
                        contacts.append(note(qui, "balai", d, ob, r["t"], (bx, by)))
    vus, res = set(), []
    for c in contacts:
        k = (c["metier"], c["partie"], c["id"])
        if k not in vus:
            vus.add(k)
            res.append(c)
    bilan = {"releves": len(trace), "positions": n, "contacts": len(res), "exemples": res[:40], "distances_min_m": dmin}
    (TRACE.parent / "m7m_contacts.json").write_text(json.dumps(bilan, ensure_ascii=False, indent=1), encoding="utf-8")
    print({k: v for k, v in bilan.items() if k not in ("distances_min_m",)})
    sys.exit(1 if res else 0)


if __name__ == "__main__":
    main()
