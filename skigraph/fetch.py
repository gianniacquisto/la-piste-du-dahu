"""Download OSM ways (Overpass) and terrain tiles (AWS Terrarium), cached in data/."""
import io, json, math, sys, time, urllib.parse, urllib.request
from pathlib import Path
from PIL import Image
from .resorts import RESORTS

DATA = Path(__file__).resolve().parent.parent / "data"
ZOOM, NORTH_ZOOM, NORTH = 13, 12, 58  # tiles cover less ground the further north they are, so from this latitude the next zoom shows as much
AROUND, AROUND_ZOOM = 15, 10  # km of rougher ground shown past each resort, so the map has a horizon
UA = {"User-Agent": "la-piste-du-dahu/0.1"}
OVERPASS = ("https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter")  # tried in turn
COUNTRIES = ("Andorra", "Austria", "Bosnia and Herzegovina", "Bulgaria", "Czechia", "Finland", "France", "Germany", "Italy", "Norway", "Poland",
             "Romania", "Republic of Serbia", "Slovakia", "Slovenia", "Spain", "Sweden", "Switzerland", "United Kingdom",  # every country with an area is shown whole on the map of all areas
             "Albania", "Belgium", "Croatia", "Denmark", "Estonia", "Greece", "Hungary", "Ireland", "Kosovo", "Latvia", "Liechtenstein", "Lithuania", "Luxembourg",
             "Monaco", "Montenegro", "Netherlands", "North Macedonia", "Portugal", "San Marino", "Vatican")  # and those between or beside them, which would be holes
REGION, REGION_ZOOM = (30.5, -26, 73.5, 46), 5  # all the ground that map can show: those countries and what fades out around them
WITHIN = (34.2, -12, 71.6, 33)  # islands outside this are left out: the Canaries, the Azores, Svalbard and overseas France. So is Jan Mayen
TOWN_M = 1000  # how far past the resort places such as toilets, restaurants and shops are looked for
# Ski schools are mapped in many ways, often as nothing but a building or an office with a name, so the name counts too
SCHOOL_NAME = ("s(k|ch)i ?-?schul|schneesport ?-?schul|snowboard ?-?schul|ski ?-?school|snow ?(board|sports?)? ?-?school|[eé]cole (d[eu]|internationale de|suisse de|nationale de) (ski|glisse|sports? de neige)|scuola (di |italiana |nazionale )*(sci|snowboard)( |$)|escuela ([a-zñ]+ )*(de )?(ski|esqu)|escola ([a-z]+ )*(d'|de )?esqu|^es[fi]( |$)|skiskol|skidskol|hiihtokoulu|szko[lł]a narciarsk|ly[zž]a[rř]sk[aá] [sš]kol|ly[zž]iarsk[aá] [sš]kol|smu[cč]arska [sš]ola|ski [sš]kola|ски.{0,3}училище")
SCHOOLS = ('nwr[~"^(amenity|leisure|education|shop|office)$"~"^ski_school$"]',
           f'nwr["name"~"{SCHOOL_NAME}",i][!"highway"][!"public_transport"][!"aerialway"][!"piste:type"][!"railway"][!"route"][!"landuse"][!"place"][!"natural"]["amenity"!~"parking|kindergarten"]["tourism"!~"apartment|hotel|chalet|guest_house|hostel"]')
# Where ski passes are sold: ticket counters and machines, most of which are mapped without saying what for. amenities.py tells them apart
TICKETS = ('nwr["shop"="ticket"]', 'nwr["amenity"="vending_machine"]["vending"~"ski|lift|admission|ticket"]["vending"!~"parking"]',
           'nwr["name"~"ski ?-?pass|lift ?-?pass|forfait|forfet",i][!"highway"][!"public_transport"][!"aerialway"][!"piste:type"][!"railway"][!"route"][!"landuse"][!"place"][!"natural"]["tourism"!~"apartment|hotel|chalet|guest_house|hostel"]["information"!~"map|board"]')
CASH = ('nwr["amenity"="atm"]', 'nwr["amenity"="bank"]["atm"="yes"]')
AMENITIES = ('nwr["amenity"~"^(toilets|restaurant|cafe|fast_food|bar|pub|biergarten|pharmacy|ski_rental)$"]', 'nwr["tourism"="alpine_hut"]',
             'nwr["shop"~"^(ski|ski_rental|rental|sports|outdoor|supermarket|convenience|grocery|general|greengrocer|deli|cheese|butcher|farm|dairy|bakery|pastry|chemist)$"]', *SCHOOLS, *TICKETS, *CASH)
AMENITY_TAGS = ("amenity", "tourism", "name", "access", "fee", "wheelchair", "opening_hours", "phone", "contact:phone", "website", "contact:website",
                "website:menu", "cuisine", "outdoor_seating", "reservation", "takeaway", "diet:vegetarian", "diet:vegan", "diet:gluten_free", "payment:cards", "payment:credit_cards",
                "internet_access", "changing_table", "capacity", "toilets", "toilets:access", "description", "description:fr", "description:en", "level", "microbrewery", "live_music",
                "shop", "rental", "ski_rental", "ski:rental", "service:ski:rental", "ski:repair", "service:ski:repair", "sport", "brand", "leisure", "education", "office",
                "vending", "operator", "network", "atm", "information")
NATURAL_EARTH = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_{}.geojson"
TILES = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"


def get(*urls, data=None, tries=4, wait=None):
    """Download the first address that answers, going round them again on failure."""
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(urls[i % len(urls)], data, UA), timeout=90) as r:
                return r.read()
        except Exception as e:
            if i == tries - 1:
                raise
            print("  retry:", e, flush=True)
            time.sleep(wait or 5 * (i + 1))


def zoom_at(bbox):
    return NORTH_ZOOM if bbox[0] > NORTH else ZOOM


def tile_xy(lat, lon, z):
    """Fractional slippy-map tile coordinates."""
    n = 2 ** z
    return (lon + 180) / 360 * n, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n


def extent(key):
    """Area the terrain must cover: whole ways, which can run past the bbox, plus a margin."""
    s, w, n, e = RESORTS[key]["bbox"]
    ways = [x for x in json.loads((DATA / "raw" / f"{key}.json").read_text())["elements"] if x["type"] == "way"]
    lat = [g["lat"] for x in ways for g in x["geometry"]] + [s, n]
    lon = [g["lon"] for x in ways for g in x["geometry"]] + [w, e]
    return min(lat) - .001, min(lon) - .001, max(lat) + .001, max(lon) + .001


def around(key):
    """The mountains past the resort, equally far on every side of its middle."""
    s, w, n, e = extent(key)
    lat, lon = (s + n) / 2, (w + e) / 2
    k = math.cos(math.radians(lat))
    r = max(n - s, (e - w) * k) / 2 + AROUND / 111.2
    return lat - r, lon - r / k, lat + r, lon + r / k


def fetch(key, force=False):
    s, w, n, e = RESORTS[key]["bbox"]
    out = DATA / "raw" / f"{key}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    if force or not out.exists():
        b = f"({s},{w},{n},{e})"
        q = (f'[out:json][timeout:60];(way["piste:type"="downhill"]{b};way["aerialway"]{b};'
             f'way["railway"="funicular"]{b};)->.w;.w out body geom;node(w.w)["aerialway"="station"];out body;'
             'way.w["piste:type"];relation(bw)["piste:type"="downhill"]["name"];out body;')  # some names are on the whole run, not on its parts
        raw = get(*OVERPASS, data=urllib.parse.urlencode({"data": q}).encode())
        d = json.loads(raw)
        if d.get("remark") or not d["elements"]:
            raise RuntimeError(f"Overpass returned an incomplete result: {d.get('remark')}")
        out.write_bytes(raw)
    fetch_tiles(extent(key))
    fetch_tiles([v + d for v, d in zip(around(key), (-.01, -.01, .01, .01))], AROUND_ZOOM)
    fetch_peaks(key, force)
    fetch_villages(key, force)
    fetch_amenities(key, force)
    print(key, len(json.loads(out.read_text())["elements"]), "elements")


def fetch_tiles(bbox, zoom=None):
    s, w, n, e = bbox
    zoom = zoom or zoom_at(bbox)
    x0, y0 = tile_xy(n, w, zoom)
    x1, y1 = tile_xy(s, e, zoom)
    for x in range(int(x0), int(x1) + 1):
        for y in range(int(y0), int(y1) + 1):
            p = DATA / "tiles" / f"{zoom}_{x}_{y}.png"
            if not p.exists():
                p.parent.mkdir(parents=True, exist_ok=True)
                r, g, b = Image.open(io.BytesIO(get(TILES.format(z=zoom, x=x, y=y)))).convert("RGB").split()
                Image.merge("RGB", (r, g, b.point(lambda v: v & 0xC0 | 0x20))).save(p, optimize=True)  # to a quarter of a metre: half the size


def fetch_named(key, kind, query, keep, force=False):
    """Named points out to where the mountains around the resort end, cached in data/raw/<kind>/."""
    out = DATA / "raw" / kind / f"{key}.json"
    if out.exists() and not force:
        return
    q = "[out:json][timeout:60];node{}[\"name\"]({:.4f},{:.4f},{:.4f},{:.4f});out body;".format(query, *around(key))
    d = json.loads(get(*OVERPASS, data=urllib.parse.urlencode({"data": q}).encode(), tries=30, wait=6).decode(errors="replace"))  # OSM cuts some long tags in the middle of a letter
    if d.get("remark") or not d["elements"]:
        raise RuntimeError(f"Overpass returned an incomplete result: {d.get('remark')}")
    rows = [dict(id=e["id"], at=[round(e["lat"], 5), round(e["lon"], 5)], **{k: e["tags"][k] for k in ("name", "name:fr", *keep) if k in e["tags"]})
            for e in sorted(d["elements"], key=lambda e: e["id"])]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("[" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "]\n")
    print(key, len(rows), kind, flush=True)


def fetch_peaks(key, force=False):
    fetch_named(key, "peaks", '["natural"="peak"]', ("ele", "wikipedia"), force)


def fetch_villages(key, force=False):
    fetch_named(key, "villages", '["place"~"^(city|town|village|hamlet)$"]', ("place", "population", "wikipedia"), force)


def nearby(key):
    """Where places such as toilets, restaurants and shops are looked for: the resort and the villages at its foot."""
    s, w, n, e = extent(key)
    k = math.cos(math.radians((s + n) / 2))
    return s - TOWN_M / 111195, w - TOWN_M / 111195 / k, n + TOWN_M / 111195, e + TOWN_M / 111195 / k


def amenity_rows(elements, box):
    """What the build reads of the toilets, restaurants, bars and shops inside box. A building counts as its middle."""
    rows = []
    for e in sorted(elements, key=lambda e: (e["type"], e["id"])):
        c, t = e.get("center", e), e["tags"]
        if box[0] <= c["lat"] <= box[2] and box[1] <= c["lon"] <= box[3]:
            rows.append(dict(id=e["type"][0] + str(e["id"]), at=[round(c["lat"], 5), round(c["lon"], 5)], **{k: t[k] for k in AMENITY_TAGS if k in t}))
    return rows


def fetch_amenities(key, force=False):
    out = DATA / "raw" / "amenities" / f"{key}.json"
    if out.exists() and not force:
        return
    q = "[out:json][timeout:60];({});out center;".format("".join(f + "({:.4f},{:.4f},{:.4f},{:.4f});".format(*nearby(key)) for f in AMENITIES))
    d = json.loads(get(*OVERPASS, data=urllib.parse.urlencode({"data": q}).encode(), tries=30, wait=6).decode(errors="replace"))
    if d.get("remark"):  # none at all is a possible answer, unlike for summits
        raise RuntimeError(f"Overpass returned an incomplete result: {d['remark']}")
    write_amenities(key, amenity_rows(d["elements"], nearby(key)))


def write_amenities(key, rows):
    out = DATA / "raw" / "amenities" / f"{key}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("[" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "]\n")
    print(key, len(rows), "amenities", flush=True)


def fetch_region():
    """Coarse terrain, the outlines of the countries and their borders for the map that lists the resorts."""
    fetch_tiles(REGION, REGION_ZOOM)
    p = DATA / "raw" / "countries.json"
    if not p.exists():
        out = {}
        for f in json.loads(get(NATURAL_EARTH.format("countries")))["features"]:
            if f["properties"]["ADMIN"] in COUNTRIES:
                g = f["geometry"]
                rings = [q[0] for q in ([g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"])]
                out[f["properties"]["ADMIN"]] = [[[round(lat, 3), round(lon, 3)] for lon, lat in r] for r in rings
                                                 if all(WITHIN[0] < lat < WITHIN[2] and WITHIN[1] < lon < WITHIN[3] and (lat < 70 or lon > 10) for lon, lat in r)]
        p.write_text(json.dumps(out))
    p = DATA / "raw" / "borders.json"
    if not p.exists():
        ours = {tuple(q) for rings in json.loads((DATA / "raw" / "countries.json").read_text()).values() for r in rings for q in r}  # the borders share their points with the countries
        lines = []
        for f in json.loads(get(NATURAL_EARTH.format("boundary_lines_land")))["features"]:
            g = f["geometry"]
            for l in [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]:
                part = []
                for lon, lat in l + [(999, 999)]:
                    if (round(lat, 3), round(lon, 3)) in ours:
                        part.append([round(lat, 3), round(lon, 3)])
                    else:
                        if len(part) > 1:
                            lines.append(part)
                        part = []
        p.write_text(json.dumps(lines))


def fetch_ground():
    """Terrain between the two, for the tiles of finer ground around every area on that map (ground.py)."""
    from . import ground
    from .export import flat, unflat
    for t in ground.cover(ground.middles(flat)):
        fetch_tiles(ground.box(*t, unflat), ground.ZOOM)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--force"]
    fetch_region()
    for k in args or RESORTS:
        fetch(k, "--force" in sys.argv)
    fetch_ground()
