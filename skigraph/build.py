"""Turn raw OSM ways into a directed multigraph.

Nodes are junctions: way endpoints, vertices shared by two ways, and spots where
an endpoint touches the middle of another run. Edges are run segments (downhill),
lifts (uphill) and short links on foot.
"""
import json, math, re
from collections import defaultdict
import networkx as nx
from . import outlines
from .fetch import DATA, extent
from .latin import latin
from .resorts import RESORTS
from .terrain import Terrain

MERGE_M = 15     # junctions closer than this are one place
SNAP_M = 25      # a run ending this close to another run joins it
WALK_M = 90      # a lift station is walkable from junctions this close
VILLAGE_M = 400  # lift bottoms this close, at about the same height, are joined by walking
SHARED_M = 100   # longest stretch two crossing runs are taken to share
START_M = 200    # longest shared start below a lift
REACH_M = 250    # last resort for a station that no run touches
FLAT_M = 150     # unnamed connectors up to this length can be skated both ways
# Average speeds in m/s of an intermediate skier, stops on the piste included. From the GPS tracks of 1,259 skiers at La Plagne
# (Poulhès and Mirial, arXiv 2011.11976, table 3): the mean of each colour over the medium, good and expert skiers, brought to
# the medium level by the blue pistes (3.18 of 3.80), the one colour where the study has every level and each is faster than the last.
# Cell by cell the table is too uneven to use. PACES in the template turns these into the other levels.
SKI = {"novice": 2.3, "easy": 3.2, "intermediate": 3.8, "advanced": 2.4, "expert": 2.4, "extreme": 2.4}
LINK = 3.2       # connectors without a colour
LIFT = {"chair_lift": 2.5, "platter": 3.0, "rope_tow": 1.0, "magic_carpet": .7,
        "gondola": 5.0, "cable_car": 8.0, "t-bar": 3.0, "drag_lift": 3.0, "j-bar": 3.0, "mixed_lift": 5.0, "funicular": 8.0,
        "unmapped": 1.0}  # both stations are in OSM but the line is not
BOARD_S = 90     # queue plus loading, per ride
WALK = .8
DRAG = {"platter", "t-bar", "j-bar", "drag_lift", "rope_tow"}
RANK = {"link": 0, "novice": 1, "easy": 2, "intermediate": 3, "advanced": 4, "expert": 4, "extreme": 4}

TYPO = {"wasy": "easy"}  # difficulties mistyped in OSM. Any other unknown one counts as not given


def dist(a, b):
    k = math.cos(math.radians((a[0] + b[0]) / 2))
    return 111195 * math.hypot(a[0] - b[0], (a[1] - b[1]) * k)


def length(pts):
    return sum(dist(a, b) for a, b in zip(pts, pts[1:]))


def project(p, a, b):
    """Closest point to p on segment ab, with its distance."""
    k = math.cos(math.radians(p[0]))
    ax, ay, bx, by = (a[1] - p[1]) * k, a[0] - p[0], (b[1] - p[1]) * k, b[0] - p[0]
    dx, dy = bx - ax, by - ay
    t = 0 if dx == dy == 0 else max(0, min(1, -(ax * dx + ay * dy) / (dx * dx + dy * dy)))
    q = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
    return dist(p, q), q


def inside(p, poly):
    hit = False
    for (a, b), (c, d) in zip(poly, poly[1:] + poly[:1]):
        if (a > p[0]) != (c > p[0]) and p[1] < (d - b) * (p[0] - a) / (c - a) + b:
            hit = not hit
    return hit


def seconds(text):
    """OSM ride times come as minutes ("4.5"), "8:00" or 4'20"."""
    m = re.fullmatch(r"(\d+(?:\.\d+)?)(?:[:'](\d+)\"?)?", (text or "").strip())
    return float(m[1]) * 60 + int(m[2] or 0) if m else None


def join_pieces(lifts, runs):
    """Rejoin a lift that OSM splits into consecutive ways.

    A true mid-station has runs beside it. Surface lifts, short stubs and joins far from any run are one lift.
    """
    remote = lambda p: all(project(p, a, b)[0] > WALK_M for r in runs for a, b in zip(r["pts"], r["pts"][1:]))
    i = 0
    while i < len(lifts):
        a = lifts[i]
        b = next((b for b in lifts if b is not a and b["name"] == a["name"] and b["nodes"][0] == a["nodes"][-1] and
                  (a["kind"] in DRAG or min(length(a["pts"]), length(b["pts"])) < 60 or remote(a["pts"][-1]))), None)
        if b:
            long = max(a, b, key=lambda w: length(w["pts"]))
            a.update(nodes=a["nodes"] + b["nodes"][1:], pts=a["pts"] + b["pts"][1:], tags=long["tags"], id=long["id"])
            lifts.remove(b)
            i = 0
        else:
            i += 1


def load(key):
    els = json.loads((DATA / "raw" / f"{key}.json").read_text())["elements"]
    for e in els:
        e["tags"] = latin(e.get("tags", {}), RESORTS[key]["bbox"][1])
    stations = {e["id"]: e["tags"].get("name") for e in els if e["type"] == "node"}
    whole = {m["ref"]: e["tags"]["name"] for e in els if e["type"] == "relation" and e["tags"].get("type") == "route" and "name" in e["tags"] and e["tags"].get("piste:grooming") != "backcountry" for m in e["members"] if m["type"] == "way"}  # runs mapped in parts and named as one
    runs, lifts, skipped, rings = [], [], [], []
    clip = RESORTS[key].get("clip")
    for e in els:
        if e["type"] != "way":
            continue
        t = e["tags"]
        kind = t.get("aerialway") or t.get("railway")
        w = {"id": e["id"], "nodes": list(e["nodes"]), "pts": [(g["lat"], g["lon"]) for g in e["geometry"]],
             "name": t.get("piste:name") or t.get("name") or whole.get(e["id"]) or t.get("piste:ref") or (None if t.get("highway") or t.get("aerialway") else t.get("ref")), "tags": t}  # many runs only have the number on their signs
        if kind and w["name"]:
            w["name"] = re.sub(r"^(?:TMX|TSC?|TCB?|TQ|CT|Telesilla|Telesquí|T(?:CD|SD|SF|KD|KE|K|C) ?\d*) (?:- )?(?:(?:de la|du|des|de) )?", "", w["name"])  # lift type codes, not names
            w["name"] = re.sub(r"\s*\([^)]*=[^)]*$", "", w["name"])  # half a tag typed into the name
        if clip:
            p = w["pts"]
            if not (inside(p[0], clip) and inside(p[-1], clip) if kind else inside(p[len(p) // 2], clip)):
                continue
        if any(t.get(k) == "yes" for k in ("abandoned", "disused", "razed")) or re.search(r"\((fermé|in disuso|abandonné|stillgelegt|dismess[ao]|inoffiziell)\)", w["name"] or ""):
            skipped.append((w["name"], kind, "closed"))
        elif kind and {w["name"], w["id"]} & set(RESORTS[key].get("skip", [])):
            skipped.append((w["name"], kind, "no way back"))
        elif kind:
            if kind in LIFT:
                lifts.append({**w, "kind": kind})
            elif kind not in ("station", "pylon"):
                skipped.append((w["name"], kind, "not a passenger lift"))
        elif w["nodes"][0] == w["nodes"][-1]:
            if RESORTS[key].get("outlines") and t.get("surface") != "plastic" and t.get("piste:type") == "downhill":
                rings.append({**w, "kind": t.get("piste:difficulty") if t.get("piste:difficulty") in RANK else "link"})
            else:
                skipped.append((w["name"], "area", "mapped as an area, not a line"))
        elif t.get("piste:difficulty") == "freeride":
            skipped.append((w["name"], "freeride", "off-piste"))
        else:
            runs.append({**w, "kind": next((x for x in (TYPO.get(t.get("piste:difficulty"), t.get("piste:difficulty")),) if x in RANK), "link")})
    if rings:
        runs = outlines.add(runs, rings, Terrain(extent(key)))
    for name, ids in RESORTS[key].get("join", {}).items():
        parts = [next(w for w in lifts if w["id"] == i) for i in ids]
        line = {**parts[0], "name": name, "nodes": parts[0]["nodes"], "pts": parts[0]["pts"]}
        for w in parts[1:]:
            d = 1 if w["nodes"][0] == line["nodes"][-1] else -1
            assert w["nodes"][::d][0] == line["nodes"][-1], (key, name, w["id"])
            line.update(nodes=line["nodes"] + w["nodes"][::d][1:], pts=line["pts"] + w["pts"][::d][1:])
        lifts = [w for w in lifts if w["id"] not in ids] + [line]
    join_pieces(lifts, runs)
    # Two same-named stations that belong to no lift: the line itself is missing from OSM, so infer it,
    # unless a lift of that name is mapped and only its stations are drawn apart from it.
    named = {w["name"] for w in lifts}
    on_lift = {n for w in lifts for n in w["nodes"]} | {n for e in els if e["type"] == "way" and e["tags"].get("aerialway") for n in e["nodes"]}
    orphans = defaultdict(list)
    for e in els:
        if e["type"] == "node" and e["id"] not in on_lift:
            orphans[e["tags"].get("name")].append(e)
    for name, pair in orphans.items():
        if name and name not in named and len(pair) == 2 and all(not clip or inside((n["lat"], n["lon"]), clip) for n in pair):
            lifts.append({"id": -pair[0]["id"], "nodes": [n["id"] for n in pair], "pts": [(n["lat"], n["lon"]) for n in pair],
                          "name": name, "kind": "unmapped", "tags": {}})
    return runs, lifts, stations, skipped


def box(run, pad):
    """Rough outline of a run, to skip the exact distance for anything clearly too far away."""
    lat, lon = zip(*run["pts"])
    y = pad / 111195
    x = y / math.cos(math.radians(max(lat)))
    return min(lat) - y, max(lat) + y, min(lon) - x, max(lon) + x


def snap(runs):
    """Insert a shared vertex where a run's endpoint touches the middle of another run."""
    n = 0
    boxes = [box(r, 4 * SNAP_M) for r in runs]
    for r in runs:
        for end in (0, -1):
            nid, p = r["nodes"][end], r["pts"][end]
            for o, (s, t, w, e) in zip(runs, boxes):
                if not (s < p[0] < t and w < p[1] < e) or o is r or nid in o["nodes"]:
                    continue
                d, q, i = min((*project(p, a, b), i) for i, (a, b) in enumerate(zip(o["pts"], o["pts"][1:])))
                if d <= SNAP_M and min(dist(q, o["pts"][0]), dist(q, o["pts"][-1])) > MERGE_M:
                    o["nodes"].insert(i + 1, nid)
                    o["pts"].insert(i + 1, p)
                    n += 1
    return n


def snap_stations(runs, lifts, z):
    """Give every run passing within WALK_M of a lift station a junction at its closest point."""
    made = -1
    boxes = [box(r, 2 * WALK_M) for r in runs]
    for w in lifts:
        for end in (0, -1):
            p = w["pts"][end]
            for o, (south, north, west, east) in zip(runs, boxes):
                if not (south < p[0] < north and west < p[1] < east):
                    continue
                d, q, i = min((*project(p, a, b), i) for i, (a, b) in enumerate(zip(o["pts"], o["pts"][1:])))
                if (d <= WALK_M and min(dist(q, o["pts"][0]), dist(q, o["pts"][-1])) > 2 * MERGE_M
                        and abs(z(*p) - z(*q)) <= 12):
                    o["nodes"].insert(i + 1, made)
                    o["pts"].insert(i + 1, q)
                    yield made
                    made -= 1


def dedupe(G):
    """Drop a run drawn twice in OSM (for example once as a piste, once as the track under it)."""
    gone = []
    for u, v in set(G.edges()):
        es = [(k, d) for k, d in G[u][v].items() if d["type"] == "run"]
        es.sort(key=lambda kd: (kd[1]["name"] is None, kd[1]["osm"]))
        keep = []
        for k, d in es:
            mid = d["pts"][len(d["pts"]) // 2]
            if any(abs(d["length"] - o["length"]) < .08 * o["length"] + 3 and
                   min(project(mid, a, b)[0] for a, b in zip(o["pts"], o["pts"][1:])) < 15 for o in keep):
                gone.append((u, v, k))
            else:
                keep.append(d)
    G.remove_edges_from(gone)
    return len(gone)


def ease_shared(G):
    """Where an easier run crosses a harder one, OSM may give the shared metres to the harder run only.

    If the same run arrives at the start of a short section and leaves from its end, use its grade there.
    """
    done = []
    for u, v, d in list(G.edges(data=True)):
        if d["type"] != "run" or d["length"] > SHARED_M:
            continue
        came = {(e["name"], e["rank"], e["kind"]) for *_, e in G.in_edges(u, data=True) if e["type"] == "run" and e["name"]}
        goes = {(e["name"], e["rank"], e["kind"]) for *_, e in G.out_edges(v, data=True) if e["type"] == "run" and e["name"]}
        through = min(came & goes, key=lambda x: x[1], default=None)
        if through and through[1] < d["rank"]:
            done.append((d["name"], through[0], round(d["length"])))
            d.update(rank=through[1], kind=through[2], time=d["length"] / SKI.get(through[2], LINK))
    # Likewise at the top of a lift: if its only way off is a short harder section and an easier run begins
    # where that ends, the easier run really starts at the lift.
    for u in {v for _, v, d in G.edges(data=True) if d["type"] == "lift" and d["drop"] < 0}:
        off = [(v, d) for _, v, d in G.out_edges(u, data=True) if d["type"] != "lift"]
        if len(off) != 1 or off[0][1]["type"] != "run" or off[0][1]["length"] > START_M:
            continue
        v, d = off[0]
        came = {e["name"] for *_, e in G.in_edges(v, data=True) if e["type"] == "run"}
        starts = [e for *_, e in G.out_edges(v, data=True) if e["type"] == "run" and e["name"] and e["name"] not in came]
        first = min(starts, key=lambda e: e["rank"], default=d)
        if first["rank"] < d["rank"]:
            done.append((d["name"], first["name"], round(d["length"])))
            d.update(rank=first["rank"], kind=first["kind"], time=d["length"] / SKI.get(first["kind"], LINK))
    return done


def build(key):
    runs, lifts, stations, skipped = load(key)
    z = Terrain(extent(key))
    snapped = snap(runs)
    uses = defaultdict(int)
    for n in snap_stations(runs, lifts, z):
        uses[n] = 2
    pos = {}
    for w in runs + lifts:
        for i, (n, p) in enumerate(zip(w["nodes"], w["pts"])):
            pos[n] = p
            uses[n] += 2 if i in (0, len(w["nodes"]) - 1) else 1
            if w in lifts and n in stations:
                uses[n] += 2
    keys = [n for n in pos if uses[n] >= 2]
    # Merge junctions that are practically the same place.
    near = nx.Graph()
    near.add_nodes_from(keys)
    gap = 2 * MERGE_M / 111195
    near.add_edges_from((a, b) for i, a in enumerate(keys) for b in keys[i + 1:]
                        if abs(pos[a][0] - pos[b][0]) < gap and dist(pos[a], pos[b]) <= MERGE_M)
    place, G = {}, nx.MultiDiGraph()
    for i, c in enumerate(sorted(nx.connected_components(near), key=min)):
        lat, lon = (sum(pos[n][k] for n in c) / len(c) for k in (0, 1))
        G.add_node(i, lat=lat, lon=lon, ele=round(z(lat, lon)), stations=[])
        place.update({n: i for n in c})

    reversed_ = []
    for w in runs:
        cut = [i for i, n in enumerate(w["nodes"]) if n in place]
        drop = z(*w["pts"][0]) - z(*w["pts"][-1])
        flip = drop < -8 and length(w["pts"]) > 60  # smaller climbs are elevation noise
        flat = not w["name"] and length(w["pts"]) <= FLAT_M and abs(drop) <= 4
        if flip:
            reversed_.append((w["id"], w["name"], round(drop)))
        for a, b in zip(cut, cut[1:]):
            u, v, pts = place[w["nodes"][a]], place[w["nodes"][b]], w["pts"][a:b + 1]
            if u == v:
                continue
            if flip:
                u, v, pts = v, u, pts[::-1]
            L = length(pts)
            d = dict(type="run", kind=w["kind"], name=w["name"], osm=w["id"], length=L,
                     drop=G.nodes[u]["ele"] - G.nodes[v]["ele"], time=L / SKI.get(w["kind"], LINK), rank=RANK[w["kind"]], pts=pts)
            G.add_edge(u, v, **d)
            if flat:
                G.add_edge(v, u, **{**d, "type": "walk", "kind": "walk", "rank": 0, "drop": -d["drop"],
                                    "time": L / WALK, "pts": pts[::-1]})
    stops = {}
    for w in lifts:
        cut = [i for i, n in enumerate(w["nodes"]) if i in (0, len(w["nodes"]) - 1) or n in stations]
        up = z(*w["pts"][-1]) >= z(*w["pts"][0])
        for a, b in zip(cut, cut[1:]):
            u, v, pts = place[w["nodes"][a]], place[w["nodes"][b]], w["pts"][a:b + 1]
            if not up:
                u, v, pts = v, u, pts[::-1]
            L = length(pts)
            dur = seconds(w["tags"].get("aerialway:duration"))
            ride = dur * L / length(w["pts"]) if dur else L / LIFT[w["kind"]]
            d = dict(type="lift", kind=w["kind"], name=w["name"] or w["kind"].replace("_", " ").capitalize(), osm=w["id"], length=L,
                     drop=G.nodes[u]["ele"] - G.nodes[v]["ele"], time=ride + BOARD_S, rank=0, pts=pts)
            G.add_edge(u, v, **d)
            if w["tags"].get("oneway") == "no" or w["kind"] in ("gondola", "cable_car", "funicular") and w["tags"].get("oneway") != "yes":
                G.add_edge(v, u, **{**d, "drop": -d["drop"], "pts": pts[::-1]})
            for n, role in ((u, "bottom"), (v, "top")):
                G.nodes[n]["stations"].append(f"{d['name']} {role}")
                stops[n] = 1
    # Short walks between a lift station and nearby junctions that are not already joined to it.
    walks = 0
    bottoms = {u for u, v, d in G.edges(data=True) if d["type"] == "lift" and d["drop"] < 0}
    for s in stops:
        for n in list(G):
            if n == s or G.has_edge(s, n) and G.has_edge(n, s):
                continue
            a, b = ((G.nodes[k]["lat"], G.nodes[k]["lon"]) for k in (s, n))
            L = dist(a, b)
            climb = abs(G.nodes[s]["ele"] - G.nodes[n]["ele"])
            if not (L <= WALK_M and climb <= 12 or L <= VILLAGE_M and climb <= 20 and s in bottoms and n in bottoms):
                continue
            for u, v, pts in ((s, n, [a, b]), (n, s, [b, a])):
                if not G.has_edge(u, v):
                    G.add_edge(u, v, type="walk", kind="walk", name=None, osm=None, length=L, rank=0,
                               drop=G.nodes[u]["ele"] - G.nodes[v]["ele"], time=L / WALK, pts=pts)
                    walks += 1
    # A station still cut off from the runs gets a walk to its nearest usable junction.
    xy = lambda n: (G.nodes[n]["lat"], G.nodes[n]["lon"])
    def near_run(s, incoming):
        ok = [n for n in G if n != s and any(d["type"] == "run" for *_, d in (G.in_edges if incoming else G.out_edges)(n, data=True))]
        n = min(ok, key=lambda n: dist(xy(s), xy(n)))
        return n, dist(xy(s), xy(n))
    far = []
    for s in stops:
        bottom = any(d["type"] == "lift" for *_, d in G.out_edges(s, data=True))
        stuck = not G.in_degree(s) if bottom else not G.out_degree(s)
        if not stuck:
            continue
        n, L = near_run(s, bottom)
        if L <= REACH_M:
            for u, v in ((s, n), (n, s)):
                G.add_edge(u, v, type="walk", kind="walk", name=None, osm=None, length=L, rank=0,
                           drop=G.nodes[u]["ele"] - G.nodes[v]["ele"], time=L / WALK, pts=[xy(u), xy(v)])
            far.append((G.nodes[s]["stations"], round(L)))
    # Walks that skiers do make but the map does not show, listed by hand in resorts.py.
    for pair in RESORTS[key].get("links", []):
        ends = [[min(G, key=lambda n: dist(name, xy(n)))] if isinstance(name, tuple) else  # a place without a name, as (lat, lon)
                [n for n in stops if name in G.nodes[n]["stations"]] or
                [n for n in G if name in {d["name"] for es in (G.in_edges, G.out_edges) for *_, d in es(n, data=True)}] for name in pair]
        L, s, n = min((dist(xy(s), xy(n)), s, n) for s in ends[0] for n in ends[1])  # names can repeat
        for u, v in ((s, n), (n, s)):
            G.add_edge(u, v, type="walk", kind="walk", name=None, osm=None, length=L, rank=0,
                       drop=G.nodes[u]["ele"] - G.nodes[v]["ele"], time=L / WALK, pts=[xy(u), xy(v)])
    dupes = dedupe(G)
    shared = ease_shared(G)
    # Runs with no way in or out of the rest of the resort (left over from closed sectors).
    main = max(nx.weakly_connected_components(G), key=len)
    cut_off = sorted({d["name"] or "unnamed" for u, v, d in G.edges(data=True) if u not in main})
    G.remove_nodes_from(set(G) - main)
    G.graph.update(shared=shared, dupes=dupes, far=far, cut_off=cut_off)
    # Labels: tell apart two lifts that share a name, and name junctions after what meets there.
    same = defaultdict(dict)
    for w in lifts:
        same[w["name"] or w["kind"].replace("_", " ").capitalize()][w["id"]] = w
    tag = {}
    for name, ws in same.items():
        ws = list(ws.values())
        low, high = (lambda w: min(w["pts"][0], w["pts"][-1], key=lambda p: z(*p))), (lambda w: max(w["pts"][0], w["pts"][-1], key=lambda p: z(*p)))
        if len(ws) == 1:
            tag[ws[0]["id"]] = name
        elif len({w["kind"] for w in ws}) == len(ws):
            tag.update({w["id"]: f"{name} ({w['kind'].replace('_', ' ')})" for w in ws})
        elif len(ws) == 2 and min(dist(high(a), low(b)) for a, b in (ws, ws[::-1])) < 100:
            ws.sort(key=lambda w: z(*low(w)))
            tag.update({ws[0]["id"]: f"{name} (lower)", ws[1]["id"]: f"{name} (upper)"})
        else:
            tag.update({w["id"]: f"{name} {i}" for i, w in enumerate(sorted(ws, key=lambda w: w["id"]), 1)})
    for *_, d in G.edges(data=True):
        if d["type"] == "lift":
            d["label"] = tag[d["osm"]]
    for n, nd in G.nodes(data=True):
        nd["stations"] = sorted({f"{d['label']} {r}" for es, r in ((G.out_edges(n, data=True), "bottom"), (G.in_edges(n, data=True), "top"))
                                 for *_, d in es if d["type"] == "lift" and d["drop"] < 0})
        names = sorted({d["name"] for *_, d in [*G.in_edges(n, data=True), *G.out_edges(n, data=True)] if d["type"] == "run" and d["name"]})
        nd["label"] = " / ".join(nd["stations"]) or (" and ".join(names[:3]) + (" junction" if len(names) > 1 else "") if names else "Junction") + f", {nd['ele']} m"
    G.graph.update(key=key, **RESORTS[key], skipped=skipped, reversed=reversed_, snapped=snapped, walks=walks)
    return G
