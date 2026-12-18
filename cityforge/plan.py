"""Plan 2D en SVG, pour juger une ville avant de la construire en 3D."""
from html import escape

COL = {"main": "#b5533c", "wing": "#d08a70"}


def svg(c):
    x0, y0, x1, y1 = c["bounds"]
    m = 110 if c["water"] else 40
    x0, y0, x1, y1 = x0 - m, y0 - m, x1 + m, y1 + m
    w, h = x1 - x0, y1 - y0
    P = lambda pts: " ".join(f"{x - x0:.1f},{y1 - y:.1f}" for x, y in pts)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.0f} {h:.0f}" font-family="sans-serif">',
         f'<rect width="{w:.0f}" height="{h:.0f}" fill="#e9e5db"/>']
    if c["water"]:
        o.append(f'<polygon points="{P(c["water"])}" fill="#9dbccb"/>')
    for b in c["blocks"]:
        fill = {"park": "#a9c48f", "landmark": "#d9d2a8"}.get(b["kind"], "#d3ccbd")
        o.append(f'<polygon points="{P(b["slab"]["pts"])}" fill="{fill}"/>')
    for p in c["parcels"]:
        f = "#b9c99f" if p["use"] != "built" else "#ddd6c6"
        o.append(f'<polygon points="{P(p["poly"]["pts"])}" fill="{f}" stroke="#fff" stroke-width=".4"/>')
    hmax = max([sum(v["height"] for v in b["volumes"] if v["role"] == "main") for b in c["buildings"]] or [1])
    for b in c["buildings"]:
        ht = sum(v["height"] for v in b["volumes"] if v["role"] == "main")
        for v in b["volumes"]:
            o.append(f'<polygon points="{P(v["poly"]["pts"])}" fill="{COL[v["role"]]}" '
                     f'fill-opacity="{.45 + .55 * ht / hmax:.2f}" stroke="#5c2a1d" stroke-width=".3"/>')
    for p in c["props"]:
        if p["type"].endswith("_tree"):
            x, y = p["pos"]
            o.append(f'<circle cx="{x - x0:.1f}" cy="{y1 - y:.1f}" r="2" fill="#5f8a4c"/>')
    if c["buildings"] and len(c["streets"]) < 40:
        best = {}
        for s in c["centerlines"]:
            (ax, ay), (bx, by) = s["pts"]
            best.setdefault(s["street"], []).append(((ax + bx) / 2, (ay + by) / 2, abs(bx - ax) < abs(by - ay)))
        for name, ms in best.items():
            x, y, vert = ms[len(ms) // 2]
            px, py = x - x0, y1 - y
            t = f' transform="rotate(-90 {px:.1f} {py:.1f})"' if vert else ""
            o.append(f'<text x="{px:.1f}" y="{py + 2.5:.1f}" font-size="7" text-anchor="middle" fill="#333"{t}>{escape(name)}</text>')
    o.append("</svg>")
    return "\n".join(o)
