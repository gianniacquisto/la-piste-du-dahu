"""Ski touring routes around each resort: those in OpenStreetMap, and from Camptocamp where OpenStreetMap has none.

    python -m skigraph.tours [--force]     # download them, cached in data/tours.json and data/tours_camptocamp.json

Camptocamp's routes are under CC BY-SA 3.0: each one keeps its link and its credit, and the two sources stay in separate files. Only routes somebody mapped are shown. None are worked out here: which slope is safe to cross depends on the snow of the day.
"""
import json, math, re, sys, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor
import networkx as nx
import numpy as np
from .fetch import DATA, OVERPASS, get
from .resorts import RESORTS
from .terrain import Terrain
from . import trails
from .trails import ROAD, SIMPLE_M, STEP_M, climb, load, simplify
from .trails_fetch import area, fetch_heights, source
from .build import dist

RAW = DATA / "tours.json"
CAMP, CAMP_RAW = "https://api.camptocamp.org", DATA / "tours_camptocamp.json"
CAMP_AREAS = ["peyragudes", "vallouron", "grandtourmalet", "superbagneres", "luzardiden", "cauterets"]
CAMP_MOST = 30    # routes per area, best documented first
CAMP_RATING = "3.3"  # hardest ski rating shown, out of 5.6; unrated ones are left out
KEEP = {"name", "piste:name", "piste:type", "piste:difficulty", "description", "trailblazed", "oneway", "piste:oneway", "website", "area", "highway"}
GRADES = ["novice", "easy", "intermediate", "advanced", "expert", "freeride", "extreme"]
SHORT_M = 500     # shorter ones are scraps of a route that was never finished
STEEP = 30        # degrees: from here on slopes commonly avalanche
SPAN_M = 25       # steepness is read across twice this distance, about what the terrain data can show
SCRAP_M = 40      # shorter changes between steep and not steep are ignored
MARK_M = 150      # an unnamed route is called after a landmark this close to its top, else after the nearest one
PAD = .001
DRIVE_M = 3000   # how far from the start a road is still worth naming


def fetch(force=False):
    if force or not RAW.exists():
        boxes = [area(k) for k in dict.fromkeys(map(source, RESORTS))]
        q = "".join('nwr["piste:type"~"(^|;)skitour(;|$)"]({:.4f},{:.4f},{:.4f},{:.4f});'.format(*b) for b in boxes)
        d = json.loads(get(*OVERPASS, data=urllib.parse.urlencode({"data": f"[out:json][timeout:170];({q});out body geom;"}).encode(), tries=30, wait=6))
        if d.get("remark") or not d["elements"]:
            raise RuntimeError(f"Overpass returned an incomplete result: {d.get('remark')}")
        line = lambda g: [[round(p["lat"], 5), round(p["lon"], 5)] for p in g if p]
        out = []
        for x in sorted(d["elements"], key=lambda x: (x["type"], x["id"])):
            o = dict(type=x["type"], id=x["id"], tags={k: v for k, v in x["tags"].items() if k in KEEP})
            if x["type"] == "way":
                o["pts"] = line(x["geometry"])
            elif x["type"] == "relation":
                o["ways"] = [[m["ref"], line(m["geometry"])] for m in x["members"] if m["type"] == "way" and m.get("geometry")]
            else:
                continue
            out.append(o)
        RAW.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    fetch_camptocamp(force)
    every = found() + [t for k in CAMP_AREAS for t in camptocamp(k)]
    for t in every:
        P = t["pts"]
        fetch_heights((min(p[0] for p in P) - PAD, min(p[1] for p in P) - PAD, max(p[0] for p in P) + PAD, max(p[1] for p in P) + PAD))
    print(len(every), "touring routes")


def fetch_camptocamp(force=False):
    """Routes with a drawn track and a ski rating, and only the fields the page needs."""
    if CAMP_RAW.exists() and not force:
        return
    R = 6378137
    m = lambda lat, lon: (round(R * math.radians(lon)), round(R * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))))
    ids = set()
    for k in CAMP_AREAS:
        s, w, n, e = area(k)
        at, total = 0, 1
        while at < total:
            d = json.loads(get(f"{CAMP}/routes?act=skitouring&limit=100&offset={at}&bbox=" + ",".join(map(str, m(s, w) + m(n, e)))))
            ids |= {x["document_id"] for x in d["documents"] if x["geometry"].get("has_geom_detail") and x["quality"] not in ("draft", "empty")
                    and (x.get("ski_rating") or "9") <= CAMP_RATING}
            at, total = at + 100, d["total"]
            time.sleep(.5)
    with ThreadPoolExecutor(3) as pool:
        docs = list(pool.map(lambda i: json.loads(get(f"{CAMP}/routes/{i}")), sorted(ids)))
    out = []
    for x in docs:
        g = json.loads(x["geometry"]["geom_detail"])
        parts = [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]
        if x["license"]["id"] != "CC-BY-SA-3.0" or len(parts) != 1 or len(parts[0]) < 20:
            continue
        t = next((l for l in x["locales"] if l["lang"] == "fr"), x["locales"][0])
        pts = [[round(math.degrees(2 * math.atan(math.exp(p[1] / R)) - math.pi / 2), 5), round(math.degrees(p[0] / R), 5)] for p in parts[0]]
        out.append(dict(id=x["document_id"], top=" ".join((t.get("title_prefix") or t["title"]).split()), title=" ".join(t["title"].split()),
                        rating=x["ski_rating"], quality=x["quality"], pts=[p for p, q in zip(pts, [None] + pts) if p != q]))
    CAMP_RAW.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))


def camptocamp(key):
    """Its routes for one area, the best documented and easiest first."""
    s, w, n, e = area(key)
    inside = [x for x in json.loads(CAMP_RAW.read_text()) if sum(s < p[0] < n and w < p[1] < e for p in x["pts"]) * 2 >= len(x["pts"])]
    inside.sort(key=lambda x: (["great", "fine", "medium"].index(x["quality"]), x["rating"], x["id"]))
    return [dict(name=x["top"] if x["title"] == x["top"] else f"{x['top']}, {x['title']}", short=x["top"], grade=0, rating=x["rating"], marked=False,
                 web=f"https://www.camptocamp.org/routes/{x['id']}", fork=0, way=1, pts=x["pts"]) for x in inside[:CAMP_MOST]]


def lines(ways):
    """Join ways into single lines, the longest first. Forks become lines of their own."""
    G = nx.Graph()
    for w in ways:
        for a, b in zip(map(tuple, w), map(tuple, w[1:])):
            if a != b:
                G.add_edge(a, b, m=dist(a, b))
    out = []
    while G.number_of_edges():
        best = None
        for c in list(nx.connected_components(G)):
            ends = [n for n in c if G.degree(n) == 1]
            if ends:
                far = lambda a: max(nx.single_source_dijkstra_path_length(G, a, weight="m").items(), key=lambda x: x[1])
                a = far(ends[0])[0]  # twice to the farthest point gives the longest way through a tree
                b, m = far(a)
                path = nx.dijkstra_path(G, a, b, weight="m")
            else:
                ring = nx.find_cycle(G, min(c, key=lambda n: (G.degree(n), n)))
                path = [ring[0][0]] + [e[1] for e in ring]
                m = sum(G.edges[e[:2]]["m"] for e in ring)
            if not best or m > best[0]:
                best = m, path
        out.append(best[1])
        G.remove_edges_from(list(zip(best[1], best[1][1:])))
        G.remove_nodes_from(list(nx.isolates(G)))
    return out


def label(t):
    s = re.sub(r"^(skitour|freeride|ski de rando(nnée)?)\s*:\s*", "", (t.get("name") or t.get("piste:name") or "").strip(), flags=re.I)
    return s[:1].upper() + s[1:]


def found():
    """Every route: name, tags and points. A way that is part of a mapped route is not listed again on its own."""
    els = json.loads(RAW.read_text())
    ring = lambda x: x["tags"].get("area") == "yes"  # the outline of a slope, not a line to follow
    ways = {x["id"]: x for x in els if x["type"] == "way" and not ring(x)}
    outlines = {x["id"] for x in els if x["type"] == "way" and ring(x)}
    sets, used = [], set()
    for x in els:
        if x["type"] == "relation":
            part = [(i, p) for i, p in x["ways"] if i not in outlines]
            if part:
                tags = [ways[i]["tags"] for i, _ in part if i in ways]
                sets.append((label(x["tags"]), [x["tags"], *tags], [p for _, p in part], [ways[i]["tags"] for i, _ in part if i in ways]))
                used |= {i for i, _ in part}
    # Ways left over: those that touch and share a name are one route.
    G = nx.Graph()
    G.add_nodes_from(i for i in ways if i not in used)
    at = {}
    for i in G:
        for p in ways[i]["pts"]:
            k = label(ways[i]["tags"]), *p
            G.add_edge(i, at.setdefault(k, i))
    for c in nx.connected_components(G):
        c = sorted(c)
        sets.append((label(ways[c[0]]["tags"]), [ways[i]["tags"] for i in c], [ways[i]["pts"] for i in c], [ways[i]["tags"] for i in c]))
    out = []
    for name, tags, parts, single in sets:
        pick = lambda k: next((t[k] for t in tags if t.get(k)), None)
        grade = max((GRADES.index(t["piste:difficulty"]) + 1 for t in tags if t.get("piste:difficulty") in GRADES), default=0)
        marked = any(re.search(r"balis", t.get("description", ""), re.I) or t.get("trailblazed") == "yes" for t in tags)
        web = pick("website") or ""
        # Which way it is meant to be followed, as votes of its one-way stretches.
        way = {}
        for t, p in zip(single, parts if len(single) == len(parts) else []):
            o = t.get("piste:oneway") or (None if t.get("highway") else t.get("oneway"))  # on a path, oneway is about summer
            if o in ("yes", "-1"):
                q = p if o == "yes" else p[::-1]
                way.update({(tuple(a), tuple(b)): 1 for a, b in zip(q, q[1:])})
        for i, l in enumerate(lines(parts)):
            if sum(dist(a, b) for a, b in zip(l, l[1:])) >= SHORT_M:
                steps = list(zip(l, l[1:]))
                out.append(dict(name=name, grade=grade, marked=marked, web=web if re.match(r"https?://", web) and "google." not in web else "", pts=l, fork=int(i > 0),
                                way=sum(way.get(s, 0) - way.get(s[::-1], 0) for s in steps)))
    return out


def slope(z, lat, lon):
    """Steepness of the ground itself in degrees, whichever way the route crosses it."""
    y = SPAN_M / 111195
    x = y / math.cos(math.radians(lat))
    return math.degrees(math.atan(math.hypot(z(lat, lon + x) - z(lat, lon - x), z(lat + y, lon) - z(lat - y, lon)) / (2 * SPAN_M)))


def measure(t):
    P = t["pts"]
    z = Terrain((min(p[0] for p in P) - PAD, min(p[1] for p in P) - PAD, max(p[0] for p in P) + PAD, max(p[1] for p in P) + PAD))
    # Follow the direction on the map where there is one, else uphill.
    if t["way"] < 0 or t["way"] == 0 and z(*P[0]) > z(*P[-1]):
        P = P[::-1]
    fine = [P[0]]
    for a, b in zip(P, P[1:]):
        k = max(1, math.ceil(dist(a, b) / STEP_M))
        fine += [(a[0] + (b[0] - a[0]) * i / k, a[1] + (b[1] - a[1]) * i / k) for i in range(1, k + 1)]
    h, s = [z(*p) for p in fine], [slope(z, *p) for p in fine]
    d = [dist(a, b) for a, b in zip(fine, fine[1:])]
    runs = []  # stretches [steep?, first step, last step + 1]
    for i in range(len(d)):
        steep = (s[i] + s[i + 1]) / 2 >= STEEP
        if runs and runs[-1][0] == steep:
            runs[-1][2] = i + 1
        else:
            runs.append([steep, i, i + 1])
    kept = []
    for r in runs:
        # A gentle scrap between two steep stretches counts as steep; a steep scrap stays, so nothing steep is hidden.
        if kept and (r[0] == kept[-1][0] or not r[0] and sum(d[r[1]:r[2]]) < SCRAP_M):
            kept[-1][2] = r[2]
        else:
            kept.append(r)
    up, down = climb(h)
    # Munter's rule to the highest point, at an ordinary pace: 1 km or 100 m of climb is a unit, four units an hour.
    top = h.index(max(h)) or len(d)
    up_s = 900 * (sum(d[:top]) / 1000 + climb(h[:top + 1])[0] / 100)
    trip = dist(P[0], P[-1]) < 500 and sum(d) > 1500 and top < len(d) - 5
    return dict(t, time=up_s, trip=int(trip), fine=fine, h=h, slopes=s, runs=kept, up=up, down=down, len=sum(d), steep=sum(sum(d[a:b]) for x, a, b in kept if x), max=max(s))


def roadside(roads, p):
    """The nearest point on a road within DRIVE_M of p, and how far it is."""
    k, best = math.cos(math.radians(p[0])), None
    for q in roads:
        a, b = (q[:-1] - p) * (111195, 111195 * k), (q[1:] - p) * (111195, 111195 * k)
        v = b - a
        t = np.clip(-(a * v).sum(1) / np.maximum((v * v).sum(1), 1e-9), 0, 1)
        d = np.hypot(*(a + t[:, None] * v).T)
        i = int(d.argmin())
        if d[i] <= DRIVE_M and (not best or d[i] < best[1]):
            best = q[i] + t[i] * (q[i + 1] - q[i]), float(d[i])
    return best


def payload(key, xy):
    """Routes that lie mostly on the walking map of this resort, waymarked ones first."""
    s, w, n, e = area(key)
    marks = roads = None
    out = []
    for t in found() + (camptocamp(key) if key in CAMP_AREAS else []):
        if sum(s < p[0] < n and w < p[1] < e for p in t["pts"]) * 2 < len(t["pts"]):
            continue
        t = measure(t)
        name, place = t["name"], 0
        if not name or re.fullmatch(r"itinéraire ski de randonnée", name, re.I):
            if marks is None:
                marks = [m for m in load(key, (s, w, n, e))[2] if m["kind"] != "view"]
            top = t["fine"][max(range(len(t["h"])), key=t["h"].__getitem__)]
            gap = lambda m: max(0, dist(m["at"], top) - m["half"])
            m = min(marks, key=gap)
            name, place = m["name"], 1 if gap(m) <= MARK_M else 2
        if roads is None:
            roads = [np.array(x["pts"]) for x in load(key, (s, w, n, e))[0] if x["kind"] >= ROAD] if trails.found(key) else []
        road = roadside(roads, np.array(t["fine"][0]))
        segs = []
        for steep, a, b in t["runs"]:
            p = simplify([(*xy(*q), round(v)) for q, v in zip(t["fine"][a:b + 1], t["h"][a:b + 1])], SIMPLE_M)
            segs.append([int(steep), [int(c) for c in p[0]] + [int(v - u) for q, r in zip(p, p[1:]) for u, v in zip(q, r)]])
        out.append(dict(name=name, short=t.get("short", name), rating=t.get("rating", ""), camp=int("rating" in t), time=round(t["time"]), trip=t["trip"], place=place, grade=t["grade"], marked=int(t["marked"]), web=t["web"], fork=t["fork"], len=round(t["len"]), up=round(t["up"]),
                        down=round(t["down"]), steep=round(t["steep"]), max=round(t["max"]), road=road and [*xy(*road[0]), round(road[1])], segs=segs))
    return sorted(out, key=lambda t: (-t["marked"], t["rating"], t["place"] > 0, t["fork"], -t["len"]))


if __name__ == "__main__":
    fetch("--force" in sys.argv)
