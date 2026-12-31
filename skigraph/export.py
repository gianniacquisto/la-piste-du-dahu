"""Build every resort, run the analyses and write docs/index.html, plus one file of pistes per resort in docs/winter/ and one of footpaths in docs/summer/.

    python -m skigraph.export [resort ...]     # with names, only those are built again; the others are read back from docs/
"""
import hashlib, html, json, math, shutil, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt
from .analyze import *
from .build import build
from .fetch import AROUND_ZOOM, DATA, REGION, REGION_ZOOM, around, extent
from .resorts import RESORTS
from .terrain import Terrain
from . import amenities, live, pages, peaks, tours, trails, trails_fetch, villages

NAME = "La Piste du Dahu"
SITE = "https://lapistedudahu.eu/"  # the public address, with a slash at the end. Change it here only, then export

APP = Path(__file__).resolve().parent.parent / "app"
DOCS = APP.parent / "docs"
CELLS = 24000  # terrain samples per map: more looks sharper but turns slower
FAR_CELLS = 9000  # the same for the mountains around it, which only fill the background
REGION_STEP = 6500  # metres between terrain samples on the map of all areas
SUMMER = True  # True puts the summer maps in the page; without them it has no Winter / Summer switch
PICKS = False  # True puts the days that guides recommend (`picks` in resorts.py) in the page and in the pages for search engines
CITIES = {"Toulouse": (43.60, 1.44), "Bordeaux": (44.84, -.58), "Lyon": (45.76, 4.84), "Marseille": (43.30, 5.37),
          "Grenoble": (45.19, 5.72), "Genève": (46.20, 6.14), "Torino": (45.07, 7.69), "Montpellier": (43.61, 3.88),
          "Milano": (45.46, 9.19), "Zürich": (47.37, 8.54), "Bern": (46.95, 7.45), "Innsbruck": (47.27, 11.39), "Salzburg": (47.80, 13.04), "Venezia": (45.44, 12.33),
          "Paris": (48.86, 2.35), "Wien": (48.21, 16.37), "Madrid": (40.42, -3.70), "Barcelona": (41.39, 2.17), "Roma": (41.90, 12.50), "Napoli": (40.85, 14.27)}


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
    pk, picks = cfg.get("picks") if PICKS else None, None
    if pk:
        day, starts = recommended_day(G, base, [s[0] for s in pk["stops"]], pk["level"])
        picks = dict(path=lst(day), stops=[[*s, i] for s, i in zip(pk["stops"], starts)], ordered=pk["ordered"], tip=pk["tip"], sources=pk["sources"])
    ele = [d["ele"] for _, d in G.nodes(data=True)]
    z = Terrain(extent(key))
    steep = [{**r, "at": xy(*r["at"]), "edges": lst(r["edges"])} for r in steepness(G, z)]
    places = [[*xy(*p), n] for n, p in cfg.get("places", {}).items()]
    nodes = [[*xy(d["lat"], d["lon"]), d["ele"], d["label"], int(bool(d["stations"]))] for _, d in G.nodes(data=True)]
    data = dict(
        name=cfg["name"], area=cfg["area"], note=cfg["note"], view=cfg["view"], at=[lat0, lon0], base=ids[base], demo=[station(x) for x in cfg["demo"]],
        low=min(ele), high=max(ele), nlifts=len(lift_groups(G)),
        nodes=nodes,
        edges=edges, terrain=grid(z, box, lat0, lon0, kx, ky, 25), around=far(key, lat0, lon0, kx, ky),
        between=[round(B[x], 4) for x in E], longest=lst(longest_descent(G)), tour=lst(grand_tour(G, base)),
        laps=[{**l, "edges": lst(l["edges"])} for l in laps(G)][:10], critical=lift_criticality(G, base),
        easiest=[{**r, "edges": lst(r["edges"])} for r in easiest_down(G)],
        meet=[{**m, "node": ids[m["node"]]} for m in meeting_points(G, base)], far=lst(farthest_pair(G, base)),
        picks=picks,
        steep=steepest(steep), peak=steepest(steep, "most"),
        wider=cfg.get("wider"), places=places, joined=G.graph["joined"],
        tours=tours.payload(key, xy), peaks=peaks.payload(key, xy), villages=villages.payload(key, xy, places, nodes),
        amenities=amenities.payload(key, xy, [e["p"] for e in edges if e["t"] == "run"], [q for q in nodes if q[4]]),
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


LEVELS = [chr(c) for c in range(35, 127) if chr(c) not in "<\\"]  # 90 levels as one character each, for grids too large to write as numbers. levels() in the template reads them


def outside(t, shapes):
    """Metres from each point of the grid t to the nearest of the shapes, negative inside them."""
    img = Image.new("1", (t["w"], t["h"]))
    for r in shapes:
        ImageDraw.Draw(img).polygon([((x - t["x"]) / t["step"], (y - t["y"]) / t["step"]) for x, y in r], fill=1)
    a = np.asarray(img)
    return (distance_transform_edt(~a) - distance_transform_edt(a)) * t["step"]


def region():
    """The map of all areas: whole countries. Heights are written as half the square of their level, so low ground keeps the finest steps, and level 0 is sea.
    off: how far each point is from the countries, in steps of 2.5 km from 40 km inside."""
    s, w, n, e = REGION
    lat0, lon0 = (s + n) / 2, (w + e) / 2
    kx, ky = 111195 * math.cos(math.radians(lat0)), 111195
    xy = lambda lat, lon: [round((lon - lon0) * kx), round((lat - lat0) * ky)]
    t = grid(Terrain(REGION, REGION_ZOOM), (s + .1, w + .1, n - .1, e - .1), lat0, lon0, kx, ky, REGION_STEP, smooth=.35, cells=1e9)
    shapes = [[xy(*p) for p in r] for c in json.loads((DATA / "raw" / "countries.json").read_text()).values() for r in c]
    off = outside(t, shapes)
    sea = lambda z, d: z <= 1 and d > -t["step"]  # low ground well inside a country, as in the Po delta, is not sea
    every = 4
    X, Y = zip(*(p for r in shapes for p in r))
    return dict(terrain=dict(t, z="".join(LEVELS[0 if sea(z, d) else min(max(round(math.sqrt(2 * z)), 2), 89)] for z, d in zip(t["z"], off.flat))),
                off=dict(x=t["x"], y=t["y"], step=t["step"] * every, w=len(off[0, ::every]), h=len(off[::every]),
                         z="".join(LEVELS[round(min(max(d / 2500 + 16, 0), 89))] for d in off[::every, ::every].flat)),
                frame=[min(X), min(Y), max(X), max(Y)],
                borders=[[xy(*p) for p in l] for l in json.loads((DATA / "raw" / "borders.json").read_text())],
                cities=[[*xy(*p), c] for c, p in CITIES.items()],
                origin=[lat0, lon0, kx, ky])


def share(names):
    """What search engines, link previews and home screens read, all before the map data, as Google only reads the first 2 MB of a page."""
    title = f"{NAME} : plan des pistes, ski de rando et randonnée"  # in French, as most visitors search; docs/en/ is the start in English
    about = f"Le plan des pistes en 3D de {len(names)} domaines des Alpes et des Pyrénées. Itinéraires sur les pistes, journées à votre niveau, ski de rando et randonnée. Also in English."
    app = {"@context": "https://schema.org", "@type": "WebApplication", "name": NAME, "url": SITE, "description": about, "image": SITE + "share.jpg",
           "applicationCategory": "SportsApplication", "operatingSystem": "Any", "inLanguage": ["fr", "en"], "isAccessibleForFree": True}
    og = {"type": "website", "site_name": NAME, "title": title, "description": about, "url": SITE, "image": SITE + "share.jpg",
          "image:width": 1200, "image:height": 630, "image:alt": "Plan des pistes en 3D, avec des pistes vertes, bleues, rouges et noires", "locale": "fr_FR", "locale:alternate": "en_GB"}
    return "\n".join([f'<meta name="description" content="{html.escape(about)}">', f'<link rel="canonical" href="{SITE}">',
                      *(f'<meta property="og:{k}" content="{html.escape(str(v))}">' for k, v in og.items()),
                      '<meta name="twitter:card" content="summary_large_image">',
                      '<link rel="icon" href="icon.svg" type="image/svg+xml">', '<link rel="icon" href="icon-192.png" sizes="192x192">',
                      '<link rel="apple-touch-icon" href="icon-180.png">', '<link rel="manifest" href="site.webmanifest">',
                      f'<meta name="apple-mobile-web-app-title" content="{NAME}">',
                      f'<script type="application/ld+json">{pack(app)}</script>'])


def areas(data):
    """The areas as plain links. The page replaces them once its script runs; until then, and for search engines, they are the page."""
    row = lambda k, d: f'<li><a href="fr/{d["slug"]}/">Plan des pistes {html.escape(d["name"])}</a> (<a href="en/{d["slug"]}/" lang="en">ski map</a>), {html.escape(d["area"][1])} : {d["total"]:.0f} km, {d["stats"]["lifts"]} remontées, de {d["low"]} à {d["high"]} m</li>'
    return ('<div class="a"><p>Le plan des pistes en 3D des domaines skiables des Alpes et des Pyrénées : trouvez votre chemin par les pistes et les remontées, voyez ce que vous pouvez skier à votre niveau, préparez une sortie de ski de rando et tracez vos randonnées en été.</p>'
            '<p lang="en">3D ski maps of areas in the Alps and Pyrenees: find the way by piste and lift, see what you can ski at your level, and plan ski touring and summer hikes.</p>'
            '<ul>' + "".join(row(k, d) for k, d in data.items()) + '</ul>'
            '<p>Données © <a href="https://www.openstreetmap.org/copyright">les contributeurs d’OpenStreetMap</a>. Certains itinéraires de ski de rando © <a href="https://www.camptocamp.org">les contributeurs de Camptocamp</a>, <a href="https://creativecommons.org/licenses/by-sa/3.0/">CC BY-SA 3.0</a>.</p></div>')


def publish(urls):
    """The files beside the page. urls: every address to tell search engines about, from the root of the site. A domain of its own also needs CNAME, which GitHub Pages reads."""
    for f in (APP / "static").iterdir():
        shutil.copyfile(f, DOCS / f.name)
    icon = lambda n, **more: dict(src=f"icon-{n}.png", sizes=f"{n}x{n}", type="image/png", **more)
    (DOCS / "site.webmanifest").write_text(json.dumps(dict(
        name=NAME, short_name="Le Dahu", id="./", start_url="./", scope="./", display="standalone", background_color="#ffffff", theme_color="#ffd200",
        icons=[icon(192), icon(512), icon(512, purpose="maskable")]), indent=1) + "\n")
    (DOCS / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE}sitemap.xml\n")
    (DOCS / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(f"<url><loc>{SITE}{u}</loc></url>\n" for u in urls) + "</urlset>\n")
    host = urlsplit(SITE).hostname
    (DOCS / "CNAME").unlink(missing_ok=True)
    if not host.endswith(".github.io"):
        (DOCS / "CNAME").write_text(host + "\n")


def pack(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def skyline(data):
    """The highest ground in each of 65 columns as the pistes face the viewer, as heights in a 32 px strip."""
    t, a = data["terrain"], math.radians(data["view"])
    c, n = math.cos(a), math.sin(a)
    xs = [x * c - y * n for x, y, *_ in data["nodes"]]
    lo = min(xs)
    w = (max(xs) - lo) / 64
    top = [0] * 65
    for at, z in enumerate(t["z"]):
        j, i = divmod(at, t["w"])
        q = round(((t["x"] + i * t["step"]) * c - (t["y"] + j * t["step"]) * n - lo) / w)
        if 0 <= q < 65:
            top[q] = max(top[q], z)
    for i, v in enumerate(top):
        top[i] = v or (top[i - 1] if i else data["high"])
    z = [(top[max(i - 1, 0)] + 2 * v + top[min(i + 1, 64)]) / 4 for i, v in enumerate(top)]
    span = max(max(z) - min(z), 1)
    return [round(3 + (max(z) - v) * 26 / span, 1) for v in z]


def stats(data):
    """What the page compares areas by. Lengths in metres, times in seconds."""
    E = data["edges"]
    add = lambda path, k: round(sum(E[i][k] for i in path))
    by = [0] * 5
    for e in E:
        if e["t"] == "run":
            by[e["r"]] += e["len"]
    peak, steep, lap = data["peak"][0], data["steep"][0], data["laps"][0]
    return dict(by=by, km=data["total"] * 1000, lifts=data["nlifts"], high=data["high"], span=data["high"] - data["low"],
                long=add(data["longest"], "len"), fall=add(data["longest"], "drop"), most=peak["most"], mostOn=peak["run"],
                mean=steep["percent"], meanOn=steep["run"], lap=lap["per_hour"], lapOn=lap["lift"], tour=add(data["tour"], "s"))


def write(key):
    """Write one resort's own files."""
    data = payload(key)[1]
    if SUMMER and trails.found(key):
        paths = summer(key, data)[1]
        js = f"skiTrails({pack(key)},{pack(paths)})\n"
        (DOCS / "summer" / f"{key}.js").write_text(js)
        data["summer"] = dict(km=paths["km"], routes=len(paths["routes"]), v=version(js))
    (DOCS / "winter" / f"{key}.js").write_text(f"skiWinter({pack(key)},{pack(data)})\n")


def write_live(key):
    """Which lift and piste of LiftRadar is which here. Written for every area each time, from the finished map, so new names need no full export."""
    f, found = DOCS / "live" / f"{key}.js", live.payload(read(key))
    f.unlink(missing_ok=True)
    if found:
        f.write_text(f"skiLive({pack(key)},{pack(found)})\n")


def version(text):
    return hashlib.md5(text.encode()).hexdigest()[:8]


def summary(data, key):
    today = DOCS / "live" / f"{key}.js"
    return dict({k: data[k] for k in ("name", "area", "wider", "at", "low", "high", "total")}, summer=data.get("summer"), slug=pages.slug(data["name"]), ntours=len(data["tours"]), stats=stats(data), crest=skyline(data),
                **(dict(live=version(today.read_text())) if today.exists() else {}),
                size=sum((DOCS / kind / f"{key}.js").stat().st_size for kind in ("winter", "summer")[:1 + bool(data.get("summer"))]),  # bytes, for saving it offline
                v=version((DOCS / "winter" / f"{key}.js").read_text()))


def read(key):
    return json.loads((DOCS / "winter" / f"{key}.js").read_text()[len(f"skiWinter({pack(key)},"):-2])


def read_back(key):
    return summary(read(key), key)


if __name__ == "__main__":
    only = sys.argv[1:] or list(RESORTS)
    for kind in ("winter", "live", *(["summer"] if SUMMER else [])):
        (DOCS / kind).mkdir(parents=True, exist_ok=True)
        for p in (DOCS / kind).glob("*.js"):
            if p.stem not in RESORTS:
                p.unlink()
    with ProcessPoolExecutor() as pool:
        world = pool.submit(region)
        list(pool.map(write, only))
        list(pool.map(write_live, RESORTS))
        world = world.result()
    data = {k: read_back(k) for k in RESORTS}
    lat0, lon0, kx, ky = world.pop("origin")
    world["pins"] = {k: [round((d["at"][1] - lon0) * kx), round((d["at"][0] - lat0) * ky)] for k, d in data.items()
                     if k not in {d["wider"] for d in data.values()}}
    blob = pack(dict(resorts=data, region=world)).replace("</", "<\\/")
    page = (APP / "template.html").read_text().replace("{{NAME}}", NAME).replace("<!--SHARE-->", share(world["pins"])).replace("<!--AREAS-->", areas(data)).replace("/*DATA*/null", blob)
    (DOCS / "index.html").write_text(page)
    publish(pages.write(DOCS, SITE, NAME, data, read))
    print("docs/index.html", len(page) // 1024, "KB")
