"""Turn footpaths into the summer walking graph, and pack it for the page.

Nodes are junctions and landmarks on a path. Edges are stretches of path, walked either way. Difficulty is the
SAC scale in four steps; most paths in OSM have none, and those stay "not graded" rather than being guessed.
"""
import gzip, json, math
from collections import defaultdict
import networkx as nx
import numpy as np
from .build import dist, length, project
from .latin import latin
from .trails_fetch import RAW, source

SAC = {"strolling": 1, "hiking": 1, "mountain_hiking": 2, "demanding_mountain_hiking": 3,
       "alpine_hiking": 4, "demanding_alpine_hiking": 4, "difficult_alpine_hiking": 4}
KIND = {"path": 0, "footway": 0, "steps": 0, "bridleway": 0, "track": 1, "primary": 3, "secondary": 3}  # the rest are quiet roads: 2
ROAD = 2          # and above; main roads are there because paths often stop on one side and go on from the other
STEP_M = 20       # heights are read this often along a path
NOISE_M = 6       # rises and falls smaller than this are the terrain grid, not the path
MARK_M = 60       # a landmark this close to a path is on it, counted from the edge of a lake
VILLAGE_M = 200
POND_M = 15       # smaller water, measured from its middle, is a trough or a fountain
PIECE_M = 3000    # smaller networks cut off from the rest are left out
ROUTE_M = 1000    # waymarked routes need this much on the map to be listed
SIMPLE_M = 5      # drawn lines stay this close to the mapped ones


def climb(h):
    """Metres up and down along heights h, ignoring wiggles below NOISE_M; up - down is always the net change."""
    up = down = 0
    last = h[0]
    for v in h[1:-1]:
        if abs(v - last) >= NOISE_M:
            up, down, last = up + max(v - last, 0), down + max(last - v, 0), v
    return up + max(h[-1] - last, 0), down + max(last - h[-1], 0)


def simplify(p, tol):
    """Douglas-Peucker on points (x, y, height)."""
    if len(p) < 3:
        return p
    a, b, q = np.array(p[0], float), np.array(p[-1], float), np.array(p[1:-1], float)
    ab = b - a
    t = np.clip((q - a) @ ab / max(ab @ ab, 1e-9), 0, 1)
    d = np.linalg.norm(q - (a + t[:, None] * ab), axis=1)
    i = int(d.argmax())
    return [p[0], p[-1]] if d[i] <= tol else simplify(p[:i + 2], tol)[:-1] + simplify(p[i + 1:], tol)


def walkable(t):
    if any(t.get(k) == "yes" for k in ("abandoned", "disused")) or t.get("foot") in ("no", "private"):
        return False
    return t.get("access") not in ("no", "private") or t.get("foot") in ("yes", "designated", "permissive")


def mark_kind(t):
    if t.get("tourism") in ("alpine_hut", "wilderness_hut"):
        return "hut"
    if t.get("natural") == "saddle" or t.get("mountain_pass"):
        return "pass"
    if t.get("water") in ("river", "stream", "canal", "wastewater", "basin", "moat", "lock"):
        return None
    return ("peak" if t.get("natural") == "peak" else "lake" if t.get("natural") == "water" else "fall" if t.get("waterway")
            else "view" if t.get("tourism") else "hamlet" if t.get("place") == "hamlet" else "village" if t.get("place") else None)


def found(key):
    """Whether the footpaths of this area have been downloaded; the page says so when they have not."""
    return (RAW / f"{source(key)}.json.gz").exists()


def load(key, box):
    """Pieces of path inside the box, the waymarked routes, and the landmarks."""
    els = json.loads(gzip.decompress((RAW / f"{source(key)}.json.gz").read_bytes()))
    s, w, n, e = box
    for x in els:
        x["tags"] = latin(x["tags"], w)
    within = lambda p: s < p[0] < n and w < p[1] < e
    routes, on = [], defaultdict(set)
    for x in els:
        if x["type"] == "relation" and "ways" in x:
            t = x["tags"]
            name = t.get("name") or t.get("ref") or (f"{t['from']} – {t['to']}" if t.get("from") and t.get("to") else None)
            if name:
                same = next((r for r in routes if r["name"] == name), None)  # there and back, or stages of one route
                if not same:
                    routes.append(same := dict(name=name, network=t.get("network"), ways=set()))
                same["ways"].update(x["ways"])
    for i, r in enumerate(routes):
        for way in r["ways"]:
            on[way].add(i)
    ways, marks = [], []
    for x in els:
        t = x["tags"]
        if "pts" in x and "highway" in t:
            if not walkable(t):
                continue
            kind = KIND.get(t["highway"], ROAD)
            info = dict(id=x["id"], name=t.get("name"), kind=kind, tunnel=t.get("tunnel") == "yes", routes=frozenset(on.get(x["id"], ())),
                        grade=SAC.get(t.get("sac_scale"), 0 if t["highway"] in ("path", "bridleway") else 1))
            nodes, pts = [], []
            for nid, p in [*zip(x["nodes"], x["pts"]), (None, (0, 999))]:
                if within(p):
                    nodes.append(nid)
                    pts.append(tuple(p))
                elif nodes:
                    if len(nodes) > 1:
                        ways.append(dict(info, nodes=nodes, pts=pts))
                    nodes, pts = [], []
        elif "at" in x and within(x["at"]) and mark_kind(t) and not (mark_kind(t) == "lake" and x["half"] < POND_M):
            marks.append(dict(name=t["name"], kind=mark_kind(t), at=tuple(x["at"]), half=x["half"]))
    seen = {(m["name"], m["kind"], *(round(c, 2) for c in m["at"])): m for m in marks}  # some are mapped twice
    return ways, routes, list(seen.values())


def snap_marks(ways, marks):
    """Tie each landmark to the closest path vertex near it."""
    P = [(p, w["nodes"][i]) for w in ways for i, p in enumerate(w["pts"])]
    xy = np.array([p for p, _ in P])
    for m in marks:
        k = math.cos(math.radians(m["at"][0]))
        d = 111195 * np.hypot(xy[:, 0] - m["at"][0], (xy[:, 1] - m["at"][1]) * k)
        i = int(d.argmin())
        m["node"] = P[i][1] if d[i] <= (VILLAGE_M if m["kind"] in ("village", "hamlet") else MARK_M + m["half"]) else None


def build(key, box, z):
    ways, routes, marks = load(key, box)
    snap_marks(ways, marks)
    uses, pos = defaultdict(int), {}
    for w in ways:
        for i, (n, p) in enumerate(zip(w["nodes"], w["pts"])):
            pos[n] = p
            uses[n] += 1 + (i in (0, len(w["nodes"]) - 1))
    for w in ways:  # a point edited between two downloads can have two positions
        w["pts"] = [pos[n] for n in w["nodes"]]
    spots = {m["node"] for m in marks} - {None}
    G = nx.MultiGraph()
    for w in ways:
        cut = [i for i, n in enumerate(w["nodes"]) if uses[n] > 1 or n in spots]
        for a, b in zip(cut, cut[1:]):
            u, v, pts = w["nodes"][a], w["nodes"][b], w["pts"][a:b + 1]
            if u != v or length(pts) > 100:
                G.add_edge(u, v, start=u, pts=pts, **{k: w[k] for k in ("name", "kind", "tunnel", "routes", "grade")})
    # Streets and drives that lead nowhere on foot.
    ends = [n for n in G if G.degree(n) == 1]
    while ends:
        n = ends.pop()
        if G.degree(n) != 1 or n in spots:
            continue
        (_, m, d), = G.edges(n, data=True)
        if d["kind"] >= ROAD and not d["routes"]:
            G.remove_node(n)
            ends.append(m)
    # A junction where only one path goes on, unchanged, is not one.
    for n in [n for n in G if n not in spots]:
        es = list(G.edges(n, keys=True, data=True))
        if len(es) != 2 or es[0][1] == n or es[1][1] == n:
            continue
        (_, a, i, d), (_, b, j, e) = es
        if any(d[k] != e[k] for k in ("name", "kind", "tunnel", "routes", "grade")):
            continue
        into = d["pts"] if d["start"] == a and d["pts"][-1] == pos[n] else d["pts"][::-1]
        onto = e["pts"] if e["start"] == n else e["pts"][::-1]
        G.remove_node(n)
        G.add_edge(a, b, **{**d, "start": a, "pts": into + onto[1:]})
    G.remove_nodes_from([n for c in list(nx.connected_components(G))
                         if sum(length(d["pts"]) for *_, d in G.subgraph(c).edges(data=True)) < PIECE_M for n in c])
    for *_, d in G.edges(data=True):
        d["length"] = length(d["pts"])
        d["ele"] = [z(*p) for p in d["pts"]]
        h = [d["ele"][0]]
        for p, q in zip(d["pts"], d["pts"][1:]):
            k = max(1, math.ceil(dist(p, q) / STEP_M))
            h += [z(p[0] + (q[0] - p[0]) * t / k, p[1] + (q[1] - p[1]) * t / k) for t in range(1, k + 1)]
        d["up"], d["down"] = climb([h[0], h[-1]] if d["tunnel"] else h)
        if d["tunnel"]:
            d["ele"] = list(np.linspace(h[0], h[-1], len(d["pts"])))
    for n in G:
        G.nodes[n].update(at=pos[n], ele=z(*pos[n]))
    G.graph.update(routes=routes, marks=marks)
    return G


def payload(key, box, z, xy):
    """The graph as short arrays; the page unpacks them in unpack()."""
    G = build(key, box, z)
    ids = {n: i for i, n in enumerate(G)}
    along = defaultdict(float)
    for *_, d in G.edges(data=True):
        for r in d["routes"]:
            along[r] += d["length"]
    R = G.graph["routes"]
    order = sorted((r for r in along if along[r] >= ROUTE_M), key=lambda r: -along[r])
    rid = {r: i for i, r in enumerate(order)}
    here = {w["id"] for w in load(key, box)[0]}
    names, edges = {}, []
    for u, v, d in G.edges(data=True):
        v = v if d["start"] == u else u
        u = d["start"]
        pts = simplify([(*xy(*p), round(h)) for p, h in zip(d["pts"], d["ele"])], SIMPLE_M)
        flat = [int(c) for c in pts[0]] + [int(b - a) for p, q in zip(pts, pts[1:]) for a, b in zip(p, q)]
        edges.append([ids[u], ids[v], d["grade"], d["kind"], round(d["length"]), round(d["up"]), round(d["down"]),
                      names.setdefault(d["name"], len(names)) if d["name"] else -1, sorted(rid[r] for r in d["routes"] if r in rid), flat])
    trails = [d for *_, d in G.edges(data=True) if d["kind"] < ROAD]
    return G, dict(
        nodes=[[*xy(*d["at"]), round(d["ele"])] for _, d in G.nodes(data=True)], edges=edges, names=list(names),
        # A route is whole when every way in it is on this map.
        routes=[[R[r]["name"], R[r]["network"] or "", int(R[r]["ways"] <= here)] for r in order],
        marks=[[*xy(*m["at"]), round(z(*m["at"])), m["name"], m["kind"], ids.get(m["node"], -1)] for m in G.graph["marks"]],
        km=round(sum(d["length"] for d in trails) / 1000))
