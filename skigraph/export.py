"""Build the graph, run the analyses and write docs/, which GitHub Pages serves.

The first resort becomes docs/index.html; any other becomes docs/<resort>.html."""
import json, math, sys
from pathlib import Path
from .analyze import *
from .build import build
from .resorts import RESORTS
from .terrain import Terrain

APP = Path(__file__).resolve().parent.parent / "app"
DOCS = APP.parent / "docs"
STEP = 25  # metres between terrain samples


def payload(key):
    G = build(key)
    base = base_of(G)
    s, w, n, e = G.graph["bbox"]
    lat0, lon0 = G.nodes[base]["lat"], G.nodes[base]["lon"]
    kx, ky = 111195 * math.cos(math.radians(lat0)), 111195
    xy = lambda lat, lon: [round((lon - lon0) * kx), round((lat - lat0) * ky)]
    ids = {n: i for i, n in enumerate(G)}
    E = list(G.edges(keys=True))
    ei = {x: i for i, x in enumerate(E)}
    edges = []
    for x in E:
        d = G.edges[x]
        edges.append(dict(u=ids[x[0]], v=ids[x[1]], t=d["type"], r=d["rank"], k=d["kind"], n=d.get("label") or d["name"],
                          len=round(d["length"]), drop=d["drop"], s=round(d["time"], 1), p=[xy(*p) for p in d["pts"]]))
    pts = [p for d in edges for p in d["p"]]
    lo = [max(a, b) for a, b in zip((min(p[0] for p in pts) - 700, min(p[1] for p in pts) - 900), xy(s, w))]
    hi = [min(a, b) for a, b in zip((max(p[0] for p in pts) + 700, max(p[1] for p in pts) + 500), xy(n, e))]
    nx_, ny_ = (hi[0] - lo[0]) // STEP - 1, (hi[1] - lo[1]) // STEP - 1
    z = Terrain(G.graph["bbox"])
    grid = [round(z(lat0 + (lo[1] + j * STEP) / ky, lon0 + (lo[0] + i * STEP) / kx)) for j in range(ny_) for i in range(nx_)]
    B = betweenness(G)
    longest, tour = longest_descent(G), grand_tour(G, base)
    data = dict(
        name=G.graph["name"], base=ids[base],
        nodes=[[*xy(d["lat"], d["lon"]), d["ele"], d["label"], int(bool(d["stations"]))] for _, d in G.nodes(data=True)],
        edges=edges, terrain=dict(x=lo[0], y=lo[1], step=STEP, w=nx_, h=ny_, z=grid),
        between=[round(B[x], 4) for x in E], longest=[ei[x] for x in longest], tour=[ei[x] for x in tour],
        laps=[{**l, "edges": [ei[x] for x in l["edges"]]} for l in laps(G)], critical=lift_criticality(G, base),
        levels=by_level(G, base), total=round(km(G, runs(G)), 1))
    return G, data


if __name__ == "__main__":
    for key in sys.argv[1:] or RESORTS:
        _, data = payload(key)
        blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        html = (APP / "template.html").read_text().replace("/*DATA*/null", blob).replace("{{NAME}}", data["name"])
        out = DOCS / ("index.html" if key == next(iter(RESORTS)) else f"{key}.html")
        out.parent.mkdir(exist_ok=True)
        out.write_text(html)
        print(out.relative_to(APP.parent), len(html) // 1024, "KB")
