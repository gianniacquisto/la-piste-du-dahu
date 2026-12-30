"""Turn raw OSM ways into a directed multigraph.

Nodes are junctions: way endpoints, vertices shared by two ways, and spots where
an endpoint touches the middle of another run. Edges are run segments (downhill),
lifts (uphill) and short links on foot.
"""
import json, math
from collections import defaultdict
import networkx as nx
from .fetch import DATA
from .resorts import RESORTS
from .terrain import Terrain

MERGE_M = 15     # junctions closer than this are one place
SNAP_M = 25      # a run ending this close to another run joins it
WALK_M = 90      # a lift station is walkable from junctions this close
REACH_M = 250    # last resort for a station that no run touches
FLAT_M = 150     # unnamed connectors up to this length can be skated both ways
# Assumptions, not measurements: average speeds in m/s, stops included.
SKI = {"novice": 3.0, "easy": 5.0, "intermediate": 6.5, "advanced": 6.0, "freeride": 4.0}
LIFT = {"chair_lift": 2.5, "platter": 3.0, "rope_tow": 1.0, "magic_carpet": .7,
        "gondola": 5.0, "cable_car": 8.0, "t-bar": 3.0, "drag_lift": 3.0, "j-bar": 3.0, "mixed_lift": 5.0, "funicular": 8.0,
        "unmapped": 1.0}  # both stations are in OSM but the line is not
BOARD_S = 90     # queue plus loading, per ride
WALK = .8
RANK = {"link": 0, "novice": 1, "easy": 2, "intermediate": 3, "advanced": 4, "expert": 5, "freeride": 5, "extreme": 6}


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


def load(key):
    els = json.loads((DATA / "raw" / f"{key}.json").read_text())["elements"]
    stations = {e["id"]: e["tags"].get("name") for e in els if e["type"] == "node"}
    runs, lifts, skipped = [], [], []
    for e in els:
        if e["type"] != "way":
            continue
        t = e["tags"]
        kind = t.get("aerialway") or t.get("railway")
        w = {"id": e["id"], "nodes": list(e["nodes"]), "pts": [(g["lat"], g["lon"]) for g in e["geometry"]],
             "name": t.get("piste:name") or t.get("name"), "tags": t}
        if any(t.get(k) == "yes" for k in ("abandoned", "disused", "razed")):
            skipped.append((w["name"], kind, "abandoned"))
        elif kind:
            if kind in LIFT:
                lifts.append({**w, "kind": kind})
            elif kind not in ("station", "pylon"):
                skipped.append((w["name"], kind, "not a passenger lift"))
        elif w["nodes"][0] == w["nodes"][-1]:
            skipped.append((w["name"], "area", "mapped as an area, not a line"))
        else:
            runs.append({**w, "kind": t.get("piste:difficulty") or "link"})
    # Two same-named stations that belong to no lift: the line itself is missing from OSM, so infer it.
    on_lift = {n for w in lifts for n in w["nodes"]} | {n for e in els if e["type"] == "way" and e["tags"].get("aerialway") for n in e["nodes"]}
    orphans = defaultdict(list)
    for e in els:
        if e["type"] == "node" and e["id"] not in on_lift:
            orphans[e["tags"].get("name")].append(e)
    for name, pair in orphans.items():
        if name and len(pair) == 2:
            lifts.append({"id": None, "nodes": [n["id"] for n in pair], "pts": [(n["lat"], n["lon"]) for n in pair],
                          "name": name, "kind": "unmapped", "tags": {}})
    return runs, lifts, stations, skipped


def snap(runs):
    """Insert a shared vertex where a run's endpoint touches the middle of another run."""
    n = 0
    for r in runs:
        for end in (0, -1):
            nid, p = r["nodes"][end], r["pts"][end]
            for o in runs:
                if o is r or nid in o["nodes"]:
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
    for w in lifts:
        for end in (0, -1):
            p = w["pts"][end]
            for o in runs:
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


def build(key):
    runs, lifts, stations, skipped = load(key)
    z = Terrain(RESORTS[key]["bbox"])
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
    near.add_edges_from((a, b) for i, a in enumerate(keys) for b in keys[i + 1:] if dist(pos[a], pos[b]) <= MERGE_M)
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
                     drop=G.nodes[u]["ele"] - G.nodes[v]["ele"], time=L / SKI.get(w["kind"], 4.0), rank=RANK[w["kind"]], pts=pts)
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
            dur = w["tags"].get("aerialway:duration", "")
            ride = float(dur) * 60 * L / length(w["pts"]) if dur.replace(".", "", 1).isdigit() else L / LIFT[w["kind"]]
            d = dict(type="lift", kind=w["kind"], name=w["name"] or w["kind"], osm=w["id"], length=L,
                     drop=G.nodes[u]["ele"] - G.nodes[v]["ele"], time=ride + BOARD_S, rank=0, pts=pts)
            G.add_edge(u, v, **d)
            if w["tags"].get("oneway") == "no" or w["kind"] in ("gondola", "cable_car", "funicular"):
                G.add_edge(v, u, **{**d, "drop": -d["drop"], "pts": pts[::-1]})
            for n, role in ((u, "bottom"), (v, "top")):
                G.nodes[n]["stations"].append(f"{d['name']} {role}")
                stops[n] = 1
    # Short walks between a lift station and nearby junctions that are not already joined to it.
    walks = 0
    for s in stops:
        for n in list(G):
            if n == s or G.has_edge(s, n) and G.has_edge(n, s):
                continue
            a, b = ((G.nodes[k]["lat"], G.nodes[k]["lon"]) for k in (s, n))
            L = dist(a, b)
            if L > WALK_M or abs(G.nodes[s]["ele"] - G.nodes[n]["ele"]) > 12:
                continue
            for u, v, pts in ((s, n, [a, b]), (n, s, [b, a])):
                if not G.has_edge(u, v):
                    G.add_edge(u, v, type="walk", kind="walk", name=None, osm=None, length=L, rank=0,
                               drop=G.nodes[u]["ele"] - G.nodes[v]["ele"], time=L / WALK, pts=pts)
                    walks += 1
    # A station still cut off from the runs gets a walk to its nearest usable junction.
    def near_run(s, incoming):
        ok = [n for n in G if n != s and any(d["type"] == "run" for *_, d in (G.in_edges if incoming else G.out_edges)(n, data=True))]
        xy = lambda n: (G.nodes[n]["lat"], G.nodes[n]["lon"])
        n = min(ok, key=lambda n: dist(xy(s), xy(n)))
        return n, dist(xy(s), xy(n)), xy
    far = []
    for s in stops:
        bottom = any(d["type"] == "lift" for *_, d in G.out_edges(s, data=True))
        stuck = not G.in_degree(s) if bottom else not G.out_degree(s)
        n, L, xy = near_run(s, bottom)
        if stuck and L <= REACH_M:
            for u, v in ((s, n), (n, s)):
                G.add_edge(u, v, type="walk", kind="walk", name=None, osm=None, length=L, rank=0,
                           drop=G.nodes[u]["ele"] - G.nodes[v]["ele"], time=L / WALK, pts=[xy(u), xy(v)])
            far.append((G.nodes[s]["stations"], round(L)))
    dupes = dedupe(G)
    # Runs with no way in or out of the rest of the resort (left over from closed sectors).
    main = max(nx.weakly_connected_components(G), key=len)
    cut_off = sorted({d["name"] or "unnamed" for u, v, d in G.edges(data=True) if u not in main})
    G.remove_nodes_from(set(G) - main)
    G.graph.update(dupes=dupes, far=far, cut_off=cut_off)
    # Labels: tell apart two lifts that share a name, and name junctions after what meets there.
    ids = defaultdict(set)
    for *_, d in G.edges(data=True):
        if d["type"] == "lift":
            ids[d["name"]].add(d["osm"])
    for *_, d in G.edges(data=True):
        if d["type"] == "lift":
            d["label"] = d["name"] + (f" ({d['kind'].replace('_', ' ')})" if len(ids[d["name"]]) > 1 else "")
    for n, nd in G.nodes(data=True):
        nd["stations"] = sorted({f"{d['label']} {r}" for es, r in ((G.out_edges(n, data=True), "bottom"), (G.in_edges(n, data=True), "top"))
                                 for *_, d in es if d["type"] == "lift" and d["drop"] < 0})
        names = sorted({d["name"] for *_, d in [*G.in_edges(n, data=True), *G.out_edges(n, data=True)] if d["type"] == "run" and d["name"]})
        nd["label"] = " / ".join(nd["stations"]) or (" and ".join(names[:3]) + (" junction" if len(names) > 1 else "") if names else "Junction") + f", {nd['ele']} m"
    G.graph.update(key=key, **RESORTS[key], skipped=skipped, reversed=reversed_, snapped=snapped, walks=walks)
    return G
