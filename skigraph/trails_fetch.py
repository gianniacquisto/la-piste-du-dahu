"""Download footpaths, waymarked routes and landmarks for the summer map, cached in data/summer/.

    python -m skigraph.trails_fetch [--force] [resort ...]
"""
import gzip, io, json, math, sys, time, urllib.parse
from PIL import Image
from .fetch import DATA, OVERPASS, TILES, extent, get, tile_xy, zoom_at
from .resorts import RESORTS

RAW = DATA / "summer"
SMALL_KM2, SMALL_M, LARGE_M = 200, 4000, 2000  # how far the summer map goes beyond a small resort and a large one
TILE = .13   # degrees: Overpass gives up on larger areas at busy times
WAYS = ('way["highway"~"^(path|footway|track|steps|bridleway|pedestrian|unclassified|residential|living_street|tertiary|secondary|primary)$"]{b};'
        'way["highway"="service"][!"service"]{b};')
MARKS = ('node["natural"~"^(peak|saddle)$"]["name"]{b};node["mountain_pass"="yes"]["name"]{b};'
         'nwr["tourism"~"^(alpine_hut|wilderness_hut|viewpoint)$"]["name"]{b};nwr["natural"="water"]["name"]{b};'
         'nwr["waterway"="waterfall"]["name"]{b};node["place"~"^(town|village|hamlet)$"]["name"]{b};')
KEEP = {"highway", "name", "sac_scale", "access", "foot", "trail_visibility", "natural", "mountain_pass", "tourism", "waterway",
        "place", "route", "ref", "network", "from", "to", "abandoned", "disused", "ele", "tunnel", "surface", "water"}


def source(key):
    """A resort inside a larger linked area reuses that area's download."""
    return RESORTS[key].get("wider") or key


def area(key):
    """The summer map: the winter one and the mountains around it, since good walks start where the lifts end."""
    s, w, n, e = extent(key)
    k = math.cos(math.radians(s))
    m = SMALL_M if (n - s) * (e - w) * k * 111.195 ** 2 < SMALL_KM2 else LARGE_M
    y, x = m / 111195, m / 111195 / k
    box = s - y, w - x, n + y, e + x
    if source(key) != key:  # stay inside the download of the linked area
        S, W, N, E = area(source(key))
        box = max(box[0], S), max(box[1], W), min(box[2], N), min(box[3], E)
    return box


def fetch_heights(box):
    """Terrain tiles the winter map does not have, in whole metres: a third of the size, and plenty for walking."""
    pad, zoom = .002, zoom_at(box)
    (x0, y0), (x1, y1) = tile_xy(box[2] + pad, box[1] - pad, zoom), tile_xy(box[0] - pad, box[3] + pad, zoom)
    for x in range(int(x0), int(x1) + 1):
        for y in range(int(y0), int(y1) + 1):
            p = DATA / "tiles" / f"{zoom}_{x}_{y}.png"
            if not p.exists():
                r, g, b = Image.open(io.BytesIO(get(TILES.format(z=zoom, x=x, y=y)))).convert("RGB").split()
                Image.merge("RGB", (r, g, b.point(lambda v: 128))).save(p, optimize=True)


def slim(e):
    """Only what the build reads, with coordinates to about a metre."""
    o = {"type": e["type"], "id": e["id"], "tags": {k: v for k, v in e.get("tags", {}).items() if k in KEEP}}
    if "geometry" in e:
        o.update(nodes=e["nodes"], pts=[[round(g["lat"], 5), round(g["lon"], 5)] for g in e["geometry"]])
    elif e["type"] == "relation" and e["tags"].get("route"):
        o["ways"] = [m["ref"] for m in e["members"] if m["type"] == "way"]
    else:
        b = e.get("bounds") or dict(minlat=e["lat"], maxlat=e["lat"], minlon=e["lon"], maxlon=e["lon"])
        lat, lon = (b["minlat"] + b["maxlat"]) / 2, (b["minlon"] + b["maxlon"]) / 2
        o["at"] = [round(lat, 5), round(lon, 5)]
        o["half"] = round(111195 * max(b["maxlat"] - lat, (b["maxlon"] - lon) * math.cos(math.radians(lat))))  # metres to its edge
    return o


def fetch(key, force=False, servers=OVERPASS[::-1]):
    fetch_heights(area(key))
    out = RAW / f"{key}.json.gz"
    if out.exists() and not force:
        return
    s, w, n, e = area(key)
    rows, cols = math.ceil((n - s) / TILE), math.ceil((e - w) / TILE)
    found = {}
    for i in range(rows):
        for j in range(cols):
            b = "({:.4f},{:.4f},{:.4f},{:.4f})".format(s + (n - s) * i / rows, w + (e - w) * j / cols,
                                                       s + (n - s) * (i + 1) / rows, w + (e - w) * (j + 1) / cols)
            q = f'[out:json][timeout:80];({WAYS})->.w;.w out body geom;relation["route"~"^(hiking|foot)$"]{{b}};out body;({MARKS});out tags bb;'
            d = json.loads(get(*servers, data=urllib.parse.urlencode({"data": q.replace("{b}", b)}).encode(), tries=60, wait=6))  # a busy server turns most requests away at once
            if d.get("remark"):
                raise RuntimeError(f"Overpass returned an incomplete result: {d['remark']}")
            found.update({(x["type"], x["id"]): slim(x) for x in d["elements"]})
            print(" ", key, i * cols + j + 1, "of", rows * cols, flush=True)
            time.sleep(1)
    RAW.mkdir(parents=True, exist_ok=True)
    text = json.dumps([found[k] for k in sorted(found)], ensure_ascii=False, separators=(",", ":"))
    out.write_bytes(gzip.compress(text.encode(), mtime=0))
    print(key, len(found), "elements", out.stat().st_size // 1024, "KB", flush=True)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--force"]
    for k in dict.fromkeys(source(k) for k in args or RESORTS):
        fetch(k, "--force" in sys.argv)
