"""Download OSM ways (Overpass) and terrain tiles (AWS Terrarium), cached in data/."""
import json, math, sys, time, urllib.parse, urllib.request
from pathlib import Path
from .resorts import RESORTS

DATA = Path(__file__).resolve().parent.parent / "data"
ZOOM = 13
UA = {"User-Agent": "ski-graph/0.1"}
OVERPASS = "https://overpass-api.de/api/interpreter"
TILES = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"


def get(url, data=None, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data, UA), timeout=90) as r:
                return r.read()
        except Exception as e:
            if i == tries - 1:
                raise
            print("  retry:", e, flush=True)
            time.sleep(5 * (i + 1))


def tile_xy(lat, lon, z=ZOOM):
    """Fractional slippy-map tile coordinates."""
    n = 2 ** z
    return (lon + 180) / 360 * n, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n


def fetch(key, force=False):
    s, w, n, e = RESORTS[key]["bbox"]
    out = DATA / "raw" / f"{key}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    if force or not out.exists():
        b = f"({s},{w},{n},{e})"
        q = (f'[out:json][timeout:60];(way["piste:type"="downhill"]{b};way["aerialway"]{b};'
             f'way["railway"="funicular"]{b};)->.w;.w out body geom;node(w.w)["aerialway"="station"];out body;')
        raw = get(OVERPASS, urllib.parse.urlencode({"data": q}).encode())
        d = json.loads(raw)
        if d.get("remark") or not d["elements"]:
            raise RuntimeError(f"Overpass returned an incomplete result: {d.get('remark')}")
        out.write_bytes(raw)
    x0, y0 = tile_xy(n, w)
    x1, y1 = tile_xy(s, e)
    for x in range(int(x0), int(x1) + 1):
        for y in range(int(y0), int(y1) + 1):
            p = DATA / "tiles" / f"{ZOOM}_{x}_{y}.png"
            if not p.exists():
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(get(TILES.format(z=ZOOM, x=x, y=y)))
    print(key, len(json.loads(out.read_text())["elements"]), "elements")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--force"]
    for k in args or RESORTS:
        fetch(k, "--force" in sys.argv)
