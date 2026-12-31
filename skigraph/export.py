"""Build every resort, run the analyses and write docs/index.html, plus one file of footpaths per resort in docs/summer/."""
import hashlib, json, math, shutil
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from .analyze import *
from .build import build
from .fetch import AROUND_ZOOM, DATA, REGION, REGION_ZOOM, around, extent
from .resorts import RESORTS
from .terrain import Terrain
from . import peaks, tours, trails, trails_fetch

APP = Path(__file__).resolve().parent.parent / "app"
DOCS = APP.parent / "docs"
CELLS = 24000  # terrain samples per map: more looks sharper but turns slower
FAR_CELLS = 9000  # the same for the mountains around it, which only fill the background
SUMMER = True  # True puts the summer maps in the page; without them it has no Winter / Summer switch
CITIES = {"Toulouse": (43.60, 1.44), "Bordeaux": (44.84, -.58), "Lyon": (45.76, 4.84), "Marseille": (43.30, 5.37),
          "Grenoble": (45.19, 5.72), "Genève": (46.20, 6.14), "Torino": (45.07, 7.69), "Montpellier": (43.61, 3.88)}


def grid(z, bbox, lat0, lon0, kx, ky, least, smooth=0, cells=CELLS):
    """Heights on a regular metric grid covering bbox, small enough to redraw while turning."""
    s, w, n, e = bbox
    x0, y0, x1, y1 = (w - lon0) * kx, (s - lat0) * ky, (e - lon0) * kx, (n - lat0) * ky
    step = max(least, math.ceil(math.sqrt((x1 - x0) * (y1 - y0) / cells)))
    nx_, ny_ = int((x1 - x0) // step), int((y1 - y0) // step)
    at = lambda i, j: z(lat0 + (y0 + j * step) / ky, lon0 + (x0 + i * step) / kx)
    around = [(a * smooth, b * smooth) for a in (-1, 0, 1) for b in (-1, 0, 1)] if smooth else [(0, 0)]
    cap = lambda v, m: min(max(v, .5), m - 1.5)
    val = lambda i, j: round(max(0, sum(at(cap(i + a, nx_), cap(j + b, ny_)) for a, b in around) / len(around)))
    if not smooth:
        val = lambda i, j: round(at(i, j))
    return dict(x=round(x0), y=round(y0), step=step, w=nx_, h=ny_, z=[val(i, j) for j in range(ny_) for i in range(nx_)])


def far(key, lat0, lon0, kx, ky):
    b = around(key)
    return grid(Terrain([v + d for v, d in zip(b, (-.01, -.01, .01, .01))], AROUND_ZOOM), b, lat0, lon0, kx, ky, 100, smooth=.3, cells=FAR_CELLS)


def payload(key):
    G = build(key)
    cfg = RESORTS[key]
    base = base_of(G)
    lat0, lon0 = G.nodes[base]["lat"], G.nodes[base]["lon"]
    kx, ky = 111195 * math.cos(math.radians(lat0)), 111195
    xy = lambda lat, lon: [round((lon - lon0) * kx), round((lat - lat0) * ky)]
    ids = {n: i for i, n in enumerate(G)}
    E = list(G.edges(keys=True))
    ei = {x: i for i, x in enumerate(E)}
    lst = lambda es: [ei[x] for x in es]
    edges = []
    for x in E:
        d = G.edges[x]
        edges.append(dict(u=ids[x[0]], v=ids[x[1]], t=d["type"], r=d["rank"], n=d.get("label") or d["name"],
                          len=round(d["length"]), drop=d["drop"], s=round(d["time"], 1), p=[xy(*p) for p in d["pts"]]))
    P = [p for x in E for p in G.edges[x]["pts"]]
    s, w, n, e = extent(key)
    box = (max(s, min(p[0] for p in P) - .008), max(w, min(p[1] for p in P) - .009), min(n, max(p[0] for p in P) + .005), min(e, max(p[1] for p in P) + .009))
    B = betweenness(G)
    station = lambda label: next(ids[n] for n, d in G.nodes(data=True) if label in d["stations"])
    pk = cfg["picks"]
    day, starts = recommended_day(G, base, [s[0] for s in pk["stops"]], pk["level"])
    ele = [d["ele"] for _, d in G.nodes(data=True)]
    z = Terrain(extent(key))
    steep = [{**r, "at": xy(*r["at"]), "edges": lst(r["edges"])} for r in steepness(G, z)]
    data = dict(
        name=cfg["name"], area=cfg["area"], note=cfg["note"], view=cfg["view"], at=[lat0, lon0], base=ids[base], demo=[station(x) for x in cfg["demo"]],
        low=min(ele), high=max(ele), nlifts=len(lift_groups(G)),
        nodes=[[*xy(d["lat"], d["lon"]), d["ele"], d["label"], int(bool(d["stations"]))] for _, d in G.nodes(data=True)],
        edges=edges, terrain=grid(z, box, lat0, lon0, kx, ky, 25), around=far(key, lat0, lon0, kx, ky),
        between=[round(B[x], 4) for x in E], longest=lst(longest_descent(G)), tour=lst(grand_tour(G, base)),
        laps=[{**l, "edges": lst(l["edges"])} for l in laps(G)][:10], critical=lift_criticality(G, base),
        easiest=[{**r, "edges": lst(r["edges"])} for r in easiest_down(G)],
        meet=[{**m, "node": ids[m["node"]]} for m in meeting_points(G, base)], far=lst(farthest_pair(G, base)),
        picks=dict(path=lst(day), stops=[[*s, i] for s, i in zip(pk["stops"], starts)], ordered=pk["ordered"], tip=pk["tip"], sources=pk["sources"]),
        steep=steepest(steep), peak=steepest(steep, "most"),
        wider=cfg.get("wider"), places=[[*xy(*p), n] for n, p in cfg.get("places", {}).items()], joined=G.graph["joined"],
        tours=tours.payload(key, xy), peaks=peaks.payload(key, xy),
        total=round(km(G, runs(G)), 1), loop=round(km(G, loop_runs(G, base)), 1))
    return G, data


def summer(key, data):
    """The footpaths, placed on the same coordinates as the winter payload `data`, with wider terrain."""
    lat0, lon0 = data["at"]
    kx, ky, box = 111195 * math.cos(math.radians(lat0)), 111195, trails_fetch.area(key)
    z = Terrain([v + d for v, d in zip(box, (-.001, -.001, .001, .001))])
    t = grid(z, box, lat0, lon0, kx, ky, 25, cells=3 * CELLS)  # wider than the winter map, so more samples. A whole number of steps, so paths are cut where it ends
    box = (lat0 + t["y"] / ky, lon0 + t["x"] / kx, lat0 + (t["y"] + (t["h"] - 1) * t["step"]) / ky, lon0 + (t["x"] + (t["w"] - 1) * t["step"]) / kx)
    G, d = trails.payload(key, box, z, lambda lat, lon: [round((lon - lon0) * kx), round((lat - lat0) * ky)])
    return G, dict(d, terrain=t)


def region():
    s, w, n, e = REGION
    lat0, lon0 = (s + n) / 2, (w + e) / 2
    kx, ky = 111195 * math.cos(math.radians(lat0)), 111195
    xy = lambda lat, lon: [round((lon - lon0) * kx), round((lat - lat0) * ky)]
    inner = (s + .1, w + .1, n - .1, e - .1)
    return dict(terrain=grid(Terrain(REGION, REGION_ZOOM), inner, lat0, lon0, kx, ky, 1000, smooth=.35),
                borders=[[xy(*p) for p in l] for l in json.loads((DATA / "raw" / "borders.json").read_text())],
                cities=[[*xy(*p), c] for c, p in CITIES.items()],
                origin=[lat0, lon0, kx, ky])


def pack(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def only_data(key):
    """The winter data, with a summary of the summer file, which is written next to the page."""
    data = payload(key)[1]
    if not SUMMER:
        return data
    paths = summer(key, data)[1]
    js = f"skiTrails({pack(key)},{pack(paths)})\n"
    (DOCS / "summer" / f"{key}.js").write_text(js)
    data["summer"] = dict(km=paths["km"], routes=len(paths["routes"]), v=hashlib.md5(js.encode()).hexdigest()[:8])
    return data


if __name__ == "__main__":
    shutil.rmtree(DOCS / "summer", ignore_errors=True)
    if SUMMER:
        (DOCS / "summer").mkdir(parents=True)
    with ProcessPoolExecutor() as pool:
        world = pool.submit(region)
        data = dict(zip(RESORTS, pool.map(only_data, RESORTS)))
        world = world.result()
    lat0, lon0, kx, ky = world.pop("origin")
    world["pins"] = {k: [round((d["at"][1] - lon0) * kx), round((d["at"][0] - lat0) * ky)] for k, d in data.items()
                     if k not in {d["wider"] for d in data.values()}}
    blob = pack(dict(resorts=data, region=world)).replace("</", "<\\/")
    html = (APP / "template.html").read_text().replace("/*DATA*/null", blob)
    (DOCS / "index.html").write_text(html)
    print("docs/index.html", len(html) // 1024, "KB")
