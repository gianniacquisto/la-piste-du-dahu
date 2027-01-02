"""The questions, each answered with a networkx algorithm. Edges are (u, v, key)."""
from collections import Counter
from heapq import heappop, heappush
import networkx as nx
import numpy as np
from scipy.sparse import csgraph, csr_array

LEVELS = {1: "green", 2: "blue", 3: "red", 4: "black"}


def base_of(G):
    return next(n for n, d in G.nodes(data=True) if G.graph["base"] in d["stations"])


def runs(G):
    return [(u, v, k) for u, v, k, d in G.edges(keys=True, data=True) if d["type"] == "run"]


def km(G, edges):
    return sum(G.edges[e]["length"] for e in edges) / 1000


def loop_runs(G, base):
    """Runs you can ski starting from base and still get back to base."""
    ok = (nx.descendants(G, base) & nx.ancestors(G, base)) | {base}
    return [e for e in runs(G) if e[0] in ok and e[1] in ok]


def by_level(G, base):
    out = {}
    for r, name in LEVELS.items():
        H = G.edge_subgraph([e for e in G.edges(keys=True) if G.edges[e]["rank"] <= r]).copy()
        out[name] = dict(km=round(km(G, loop_runs(H, base)), 1) if base in H else 0)
    return out


def lift_groups(G):
    """One physical lift can be several edges (both directions, mid-stations)."""
    g = {}
    for u, v, k, d in G.edges(keys=True, data=True):
        if d["type"] == "lift":
            g.setdefault(d["label"], []).append((u, v, k))
    return g


def lift_criticality(G, base):
    """The kilometres of home loop lost without each lift. As loop_runs() on a graph without that lift, but without building one for each."""
    out_of, into = {n: [] for n in G}, {n: [] for n in G}
    for u, v, d in G.edges(data=True):
        name = d["label"] if d["type"] == "lift" else None
        out_of[u].append((v, name))
        into[v].append((u, name))
    length = [(u, v, G.edges[u, v, k]["length"]) for u, v, k in runs(G)]

    def reach(ways, shut):
        seen, todo = {base}, [base]
        while todo:
            for n, name in ways[todo.pop()]:
                if n not in seen and (name is None or name != shut):
                    seen.add(n)
                    todo.append(n)
        return seen

    def loop(shut):
        ok = reach(out_of, shut) & reach(into, shut)
        return sum(m for u, v, m in length if u in ok and v in ok) / 1000

    full = loop(None)
    return sorted((dict(lift=name, lost=round(full - loop(name), 1)) for name in lift_groups(G)), key=lambda r: -r["lost"])


def quickest(G):
    """The places of G as numbers, and from each the next places with the seconds of the quickest way there: [[(place, seconds), ...], ...]."""
    at = {n: i for i, n in enumerate(G)}
    return at, [[(at[v], min(d["time"] for d in ks.values())) for v, ks in G.adj[u].items()] for u in G]


def betweenness(G):
    """The share of all fastest routes that use each edge: networkx's edge_betweenness_centrality, several times faster.

    Brandes' algorithm, step by step as there, on plain lists. Edges that are equally quick between the same two places share their routes.
    """
    at, ways = quickest(G)
    n, through = len(at), [dict.fromkeys((v for v, _ in l), 0.0) for l in ways]
    for s in range(n):
        done, seen, before, count, order = [False] * n, [float("inf")] * n, [()] * n, [0.0] * n, []
        seen[s], count[s], nth, todo = 0, 1.0, 0, [(0, 0, s)]
        while todo:
            t, _, v = heappop(todo)
            if done[v]:
                continue
            done[v] = True
            order.append(v)
            if v != s:
                count[v] = sum([count[u] for u in before[v]])
            for w, more in ways[v]:
                far = t + more
                if far < seen[w]:
                    seen[w], before[w], nth = far, [v], nth + 1
                    heappush(todo, (far, nth, w))
                elif far == seen[w] and not done[w]:
                    before[w].append(v)
        onward = [0.0] * n
        for w in reversed(order):
            part = (1 + onward[w]) / count[w]
            for v in before[w]:
                c = count[v] * part
                through[v][w] += c
                onward[v] += c
    out, scale = dict.fromkeys(G.edges, 0.0), 1 / (n * (n - 1)) if n > 1 else 1
    for u in G:
        for v, ks in G.adj[u].items():
            best = min(d["time"] for d in ks.values())
            same = [k for k, d in ks.items() if d["time"] == best]
            for k in same:
                out[u, v, k] = through[at[u]][at[v]] * scale / len(same)
    return out


def longest_descent(G):
    """Longest chain of runs with no lift and no walking (longest path in a DAG)."""
    D = nx.DiGraph()
    for u, v, k in runs(G):
        L = G.edges[u, v, k]["length"]
        if not D.has_edge(u, v) or D[u][v]["length"] < L:
            D.add_edge(u, v, length=L, key=k)
    # Elevation noise can close a tiny loop on flat ground: drop its least downhill edge.
    while not nx.is_directed_acyclic_graph(D):
        cyc = nx.find_cycle(D)
        D.remove_edge(*min(((a, b) for a, b in cyc), key=lambda e: G.nodes[e[0]]["ele"] - G.nodes[e[1]]["ele"]))
    p = nx.dag_longest_path(D, weight="length")
    return [(a, b, D[a][b]["key"]) for a, b in zip(p, p[1:])]


def grand_tour(G, base):
    """Ski every run at least once and return to base in the least time.

    Directed Chinese postman: min-cost flow picks the extra rides, then an Eulerian
    circuit orders them. On large areas the flow can leave separate loops; each is then joined
    by its cheapest round trip, so the result can be slightly longer than the best possible.
    """
    need = loop_runs(G, base)
    bal = Counter()
    for u, v, _ in need:
        bal[v] += 1
        bal[u] -= 1
    F = nx.MultiDiGraph()
    for n in G:
        F.add_node(n, demand=-bal[n])
    for u, v, k, d in G.edges(keys=True, data=True):
        F.add_edge(u, v, key=k, weight=round(d["time"]))
    _, flow = nx.network_simplex(F)
    T = nx.MultiDiGraph()
    T.add_node(base)  # a village base may touch lifts only
    for u, v, k in need:
        T.add_edge(u, v, orig=k)
    for u in flow:
        for v in flow[u]:
            for k, f in flow[u][v].items():
                for _ in range(f):
                    T.add_edge(u, v, orig=k)
    G.graph["joined"] = not nx.is_eulerian(T)
    W = nx.MultiDiGraph((u, v, k, d) for u, v, k, d in G.edges(keys=True, data=True))
    while True:
        here = nx.node_connected_component(T.to_undirected(as_view=True), base)
        rest = set(T) - here
        if not rest:
            break
        out, way = nx.multi_source_dijkstra(W, here, weight="time")
        # Round trip from the loop we have to each place in the others, back to where it left.
        trips = []
        for n in sorted(rest, key=out.get)[:40]:
            back, home = nx.single_source_dijkstra(W, n, way[n][0], weight="time")
            trips.append((out[n] + back, way[n] + home[1:]))
        for u, v in nx.utils.pairwise(min(trips)[1]):
            T.add_edge(u, v, orig=min(W[u][v], key=lambda k: W[u][v][k]["time"]))
    return [(u, v, T.edges[u, v, k]["orig"]) for u, v, k in nx.eulerian_circuit(T, source=base, keys=True)]


def laps(G):
    """Fastest way back to the bottom of each lift, as vertical metres skied per hour."""
    out = []
    S = nx.MultiDiGraph((u, v, k, x) for u, v, k, x in G.edges(keys=True, data=True) if x["type"] != "lift")
    for name, es in lift_groups(G).items():
        e = min(es, key=lambda e: G.edges[e]["drop"])  # the uphill direction
        d = G.edges[e]
        try:
            path = nx.shortest_path(S, e[1], e[0], weight="time")
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            continue
        way = [(a, b, min(S[a][b], key=lambda k: S[a][b][k]["time"])) for a, b in zip(path, path[1:])]
        t = d["time"] + sum(G.edges[x]["time"] for x in way)
        out.append(dict(lift=name, edges=[e] + way, minutes=round(t / 60, 1), vertical=-d["drop"], per_hour=round(-d["drop"] / t * 3600)))
    return sorted(out, key=lambda r: -r["per_hour"])


def easiest_down(G):
    """For each lift, the lowest colour that still gets you from its top to its bottom without a lift."""
    out, upto = [], {}
    for r in LEVELS:
        upto[r] = S = nx.MultiDiGraph()
        S.add_nodes_from(G)
        S.add_edges_from((a, b, q, d) for a, b, q, d in G.edges(keys=True, data=True) if d["type"] != "lift" and d["rank"] <= r)
    for name, es in lift_groups(G).items():
        u, v, k = min(es, key=lambda e: G.edges[e]["drop"])
        row = dict(lift=name, level=None, edges=[])
        for r, S in upto.items():
            if nx.has_path(S, v, u):
                p = nx.shortest_path(S, v, u, weight="time")
                row.update(level=r, edges=[(a, b, min(S[a][b], key=lambda q: S[a][b][q]["time"])) for a, b in zip(p, p[1:])])
                break
        out.append(row)
    return sorted(out, key=lambda r: (r["level"] or 9, r["lift"]))


def home_loop(G, base):
    """The part of the resort you can go round and round: everything reachable from base and back."""
    return G.subgraph(next(c for c in nx.strongly_connected_components(G) if base in c))


def meeting_points(G, base):
    """Lift stations ranked by average time to get there from everywhere else (closeness centrality)."""
    H = home_loop(G, base)
    names = sorted(H)
    T = np.sort(fastest(H, names), axis=0)  # sums from the shortest up, as networkx's closeness_centrality does
    C = {n: (len(names) - 1) / sum(T[:, i].tolist()) for i, n in enumerate(names)} if len(names) > 1 else dict.fromkeys(names, 0)
    top = sorted((n for n in H if G.nodes[n]["stations"]), key=C.get, reverse=True)
    return [dict(node=n, minutes=round(1 / C[n] / 60, 1)) for n in top[:8]]


def farthest_pair(G, base):
    """The two places with the longest fastest route between them (weighted diameter)."""
    H = home_loop(G, base)
    names = sorted(H)
    at = {n: i for i, n in enumerate(names)}
    pairs = [(at[u], at[v], min(d["time"] for d in H[u][v].values())) for u, v in set(H.edges())]
    i, j, t = zip(*pairs)
    # scipy's all-pairs Dijkstra gives the same times as networkx, many times faster on the big areas.
    T = csgraph.dijkstra(csr_array((t, (i, j)), shape=(len(names),) * 2))
    a, b = np.argwhere(T >= T.max() - 1e-6)[-1]  # ties: the last pair, so the answer is stable
    p = nx.shortest_path(H, names[a], names[b], weight="time")
    return [(a, b, min(H[a][b], key=lambda k: H[a][b][k]["time"])) for a, b in zip(p, p[1:])]


def steepest_part(G, z, edges, window=100):
    """The steepest `window` metres in a row along a run: (percent, (lat, lon) of its middle), or None if it is too short.

    Heights come from a grid of about 13 m, blurred further by its sources: over less than 100 m, a run drawn
    slightly beside its true line picks up cliffs it does not cross.
    """
    best, step = None, 5
    after = {}
    for e in edges:
        after.setdefault(e[0], []).append(e)

    def lines(e, room):
        """The points of e followed by each way on along the run, until `room` metres past its end."""
        on = [x for x in after.get(e[1], []) if x[1] != e[0]] if room > 0 else []
        here = G.edges[e]["pts"]
        return [here + l for x in on for l in lines(x, room - max(G.edges[x]["length"], 1))] or [here]

    for e in edges:
        for pts in lines(e, window):
            lat, lon = np.array(pts).T
            gaps = 111195 * np.hypot(np.diff(lat), np.diff(lon) * np.cos(np.radians(lat[:-1])))
            at = np.concatenate([[0], np.cumsum(gaps)])
            if at[-1] < window:
                continue
            s = np.arange(0, at[-1] - window + 1e-6, step)
            h = lambda d: np.array([z(*q) for q in zip(np.interp(d, at, lat), np.interp(d, at, lon))])
            fall = (h(s) - h(s + window)) / window
            i = int(fall.argmax())
            if best is None or fall[i] > best[0]:
                mid = s[i] + window / 2
                best = (fall[i], (float(np.interp(mid, at, lat)), float(np.interp(mid, at, lon))))
    return best and (round(100 * float(best[0])), best[1])


def flats(G, z, least=200, fall=.03, step=10, sure=.3, longest=1000, off=5):
    """Where a snowboarder would lose speed and have to push: {run: [(from, to), ...]}, in metres along it.

    That is any `least` metres in a row that go down less than `fall` on average. Snow slows a board on anything under about
    5%: entering a 3% slope at 30 km/h, it stops within some 200 m. Under a track cut into a
    steep slope, heights are wrong by about as much as the ground changes within `off` metres beside it. So past a side
    slope of `sure` the stretch looked at grows, and that error has to fit under `fall` too: where the heights cannot
    tell, nothing is called flat. The slope is that of the line that fits all its heights best.
    """
    es, line = runs(G), {}
    for e in es:
        pts, L = np.array(G.edges[e]["pts"]), G.edges[e]["length"]
        gaps = 111195 * np.hypot(np.diff(pts[:, 0]), np.diff(pts[:, 1]) * np.cos(np.radians(pts[:-1, 0])))
        at = np.concatenate([[0], np.cumsum(gaps)])
        s = np.linspace(0, at[-1], max(2, round(L / step) + 1))
        lat, lon = np.interp(s, at, pts[:, 0]), np.interp(s, at, pts[:, 1])
        dy = 15 / 111195
        dx = dy / np.cos(np.radians(lat))
        h = [z(*q) for q in zip(lat, lon)]
        side = [np.hypot(z(a + dy, b) - z(a - dy, b), z(a, b + d) - z(a, b - d)) / 30 for a, b, d in zip(lat, lon, dx)]
        line[e] = s, np.array(h), np.array(side)

    def on(e, back):
        """The run that carries on from e: the same one, or the only one there is."""
        d = G.edges[e]
        near = [x for x in (G.in_edges(e[0], keys=True) if back else G.out_edges(e[1], keys=True))
                if x in line and {x[0], x[1]} != {e[0], e[1]}]
        same = [x for x in near if G.edges[x]["osm"] == d["osm"]] or [x for x in near if d["name"] and G.edges[x]["name"] == d["name"]]
        return max(same, key=lambda x: G.edges[x]["length"]) if same else near[0] if len(near) == 1 else None

    out = {}
    for e in es:
        whole, start = [(0, e)], 0
        for back in (1, 0):
            x, far, seen = e, 0, {e}
            while far < longest and (x := on(x, back)) and x not in seen:
                seen.add(x)
                far += line[x][0][-1]
                whole.append((-far, x) if back else (line[e][0][-1] + far - line[x][0][-1], x))
        whole.sort(key=lambda w: w[0])
        s, h, side = (np.concatenate([line[x][k] + (off if k == 0 else 0) for off, x in whole]) for k in range(3))
        end, hit = line[e][0][-1], []
        X, Y, XX, XY, C = (np.concatenate([[0], np.cumsum(v)]).tolist() for v in (s, h, s * s, s * h, side))
        first = np.searchsorted(s, s + least - 1e-6).tolist()
        s = s.tolist()  # plain numbers are read one at a time much faster than those of an array
        for i, a in enumerate(s):
            j = first[i]
            if j >= len(s) or a > end:
                break
            # Grow the stretch until it is long enough for the slopes beside it
            while True:
                n, c = j + 1 - i, C[j + 1] - C[i]
                want = min(longest, least * max(1, c / n / sure) ** 2)
                if s[j] - a >= want - 1e-6:
                    break
                j += 1
                if j >= len(s):
                    break
            if j >= len(s) or s[j] <= 0:
                continue
            x, y, xx, xy = X[j + 1] - X[i], Y[j + 1] - Y[i], XX[j + 1] - XX[i], XY[j + 1] - XY[i]
            if -(n * xy - x * y) / (n * xx - x * x) + off * c / n / (s[j] - a) < fall:
                lo, hi = max(0, a), min(end, s[j])
                if hit and lo <= hit[-1][1]:
                    hit[-1][1] = max(hi, hit[-1][1])
                elif hi > lo:
                    hit.append([lo, hi])
        hit = [(round(a), round(b)) for a, b in hit if b - a >= 1]
        if hit:
            out[e] = hit
    return out


def steepness(G, z, least=250):
    """Named runs, ignoring very short ones, with their average gradient and their steepest 100 m."""
    by = {}
    for e in runs(G):
        if G.edges[e]["name"]:
            by.setdefault((G.edges[e]["name"], G.edges[e]["rank"]), []).append(e)
    out = []
    for (name, r), es in by.items():
        L = sum(G.edges[e]["length"] for e in es)
        # Whole metres per section, as the page has them, so both keep the same runs.
        part = steepest_part(G, z, es) if sum(round(G.edges[e]["length"]) for e in es) >= least else None
        if part:
            out.append(dict(run=name, level=r, percent=round(100 * sum(G.edges[e]["drop"] for e in es) / L),
                            most=part[0], at=part[1], edges=es))
    return out


def steepest(rows, by="percent"):
    """The ten steepest runs. By steepest part, only red and black: an easier run that scores high was mapped over a cliff, and so was any run of 100% or more. In a ski tunnel, the ground above is measured."""
    return sorted((r for r in rows if by == "percent" or r["level"] > 2 and r["most"] < 100 and "skitunnel" not in r["run"].lower()), key=lambda r: -r[by])[:10]


def recommended_day(G, base, stops, level):
    """Link recommended runs and lifts, in the order given, by the fastest way and return to base.

    Returns (edges, index in edges where each stop begins).
    """
    H = nx.MultiDiGraph()
    H.add_nodes_from(G)
    H.add_edges_from((u, v, k, d) for u, v, k, d in G.edges(keys=True, data=True) if d["rank"] <= level)
    ele = lambda n: G.nodes[n]["ele"]

    def way(S, a, b, cost):
        p = nx.shortest_path(S, a, b, weight=lambda u, v, ks: min(cost(d) for d in ks.values()))
        return [(u, v, min(S[u][v], key=lambda k: cost(S[u][v][k]))) for u, v in zip(p, p[1:])]

    lifts, path, starts, here = lift_groups(G), [], [], base
    home = nx.ancestors(H, base) | {base}  # never end a stop somewhere this level cannot get back from
    ground = H.edge_subgraph([e for e in H.edges(keys=True) if H.edges[e]["type"] != "lift"])
    for name in stops:
        if name in lifts:
            leg = [min(lifts[name], key=lambda e: G.edges[e]["drop"])]
        else:
            ns = {n for e in H.edges(keys=True) if H.edges[e]["type"] == "run" and H.edges[e]["name"] == name for n in e[:2]}
            # A name can cover several branches: take a long unbroken descent, small gaps
            # allowed, that does not need a detour to start (a minute of travel weighs as 120 m of run).
            cost = lambda d: d["length"] * (.02 if d["name"] == name else 1)
            pairs = [way(ground, a, b, cost) for a in ns for b in ns & home if ele(a) > ele(b) and nx.has_path(ground, a, b)]
            worth = lambda es: sum(G.edges[e]["length"] * (1 if G.edges[e]["name"] == name else -3) for e in es)
            reach = nx.single_source_dijkstra_path_length(H, here, weight="time")
            leg = max((es for es in pairs if es[0][0] in reach), key=lambda es: worth(es) - 2 * reach[es[0][0]])
        path += way(H, here, leg[0][0], lambda d: d["time"])
        starts.append(len(path))
        path += leg
        here = leg[-1][1]
    return path + way(H, here, base, lambda d: d["time"]), starts


# For graph lovers: the "Graph lab" of the page. All of it looks at the home loop, where every place leads to every other.
def fastest(H, names):
    """Seconds by the fastest way between all places of H, as a matrix."""
    at = {n: i for i, n in enumerate(names)}
    i, j, t = zip(*((at[u], at[v], min(d["time"] for d in H[u][v].values())) for u, v in set(H.edges()) if u != v))
    return csgraph.dijkstra(csr_array((t, (i, j)), shape=(len(names),) * 2))


def sectors(H):
    """Louvain communities of runs and lifts, where a quick link ties two places closer: [(longest lift or run, places)], most runs first, and their modularity.

    The low resolution asks for few, large sectors. Runs and lifts alone decide; the algorithm knows neither valleys nor villages.
    """
    U = nx.Graph()
    U.add_nodes_from(sorted(H))
    for u, v, d in sorted(H.edges(data=True), key=lambda e: e[:2]):
        if u != v:
            U.add_edge(u, v, weight=U.get_edge_data(u, v, {"weight": 0})["weight"] + 1 / max(d["time"], 20))
    parts = nx.community.louvain_communities(U, weight="weight", seed=1, resolution=.05)
    out = []
    for c in parts:
        inside = [d for u, v, d in H.edges(data=True) if u in c and v in c and d.get("label", d["name"])]
        named = [d for d in inside if d["type"] == "lift"] or [d for d in inside if d["type"] == "run"]
        if named:
            best = max(named, key=lambda d: d["length"])
            out.append((best.get("label") or best["name"], c, sum(d["length"] for u, v, d in H.edges(data=True) if u in c and v in c and d["type"] == "run")))
    return [x[:2] for x in sorted(out, key=lambda x: -x[2])], nx.community.modularity(U, parts, weight="weight")


def random_skier(H, names):
    """Someone who picks the next piste, lift or walk by chance at every junction, each as likely: a Markov chain.

    Returns the share of their time spent on each edge, in the long run, and the seconds they need on average between all places, as a matrix.
    """
    at, n = {x: i for i, x in enumerate(names)}, len(names)
    ways = [e for e in H.edges(keys=True) if e[0] != e[1]]
    out = Counter(u for u, _, _ in ways)
    P, step = np.zeros((n, n)), np.zeros(n)
    for u, v, k in ways:
        P[at[u], at[v]] += 1 / out[u]
        step[at[u]] += 1 / out[u] * H.edges[u, v, k]["time"]
    A = np.eye(n) - P.T
    A[0] = 1
    pi = np.linalg.solve(A, np.eye(n)[0])
    Z = np.linalg.inv(np.eye(n) - P + pi)  # the fundamental matrix
    mu, toward = pi @ step, Z @ step
    wait = toward[:, None] - toward[None] + mu * (np.diag(Z)[None] - Z) / pi[None]
    return {e: pi[at[e[0]]] / out[e[0]] * H.edges[e]["time"] / mu for e in ways}, wait


def so_near(G, names, T, near=(50, 200)):
    """The two places at most 200 m apart in a straight line that take longest to ski between, in whichever direction is quicker: (from, to, metres)."""
    lat, lon, ele = (np.array([G.nodes[n][k] for n in names]) for k in ("lat", "lon", "ele"))
    k = 111195
    D = np.sqrt((k * (lat[:, None] - lat[None])) ** 2 + (k * np.cos(np.radians(lat.mean())) * (lon[:, None] - lon[None])) ** 2 + (ele[:, None] - ele[None]) ** 2)
    S = np.where((D >= near[0]) & (D <= near[1]), np.minimum(T, T.T), 0)
    a, b = np.unravel_index(S.argmax(), S.shape)
    return (*((a, b) if T[a, b] <= T[b, a] else (b, a)), float(D[a, b]))


def lab(G, base):
    H = home_loop(G, base)
    names, upper = sorted(H), np.triu_indices(len(H), 1)
    T = fastest(H, names)
    parts, q = sectors(H)
    share, wait = random_skier(H, names)
    a, b, m = so_near(G, names, T)
    p = nx.shortest_path(H, names[a], names[b], weight="time")
    off = ~np.eye(len(H), dtype=bool)
    U = nx.Graph((u, v) for u, v in H.edges() if u != v)
    hops = csgraph.shortest_path(csr_array(nx.to_scipy_sparse_array(H, nodelist=names, weight=None)), unweighted=True)
    return dict(sectors=parts, q=q, walk=share, lost=float(np.median(wait[off])), best=float(np.median(T[off])),
                near=[(u, v, min(H[u][v], key=lambda k: H[u][v][k]["time"])) for u, v in zip(p, p[1:])], apart=m, back=float(T[b, a]),
                oneway=float(np.median((np.maximum(T, T.T) / np.maximum(np.minimum(T, T.T), 1))[upper])), hops=float(hops[off].mean()),
                n=len(H), ways=sorted(Counter(d for _, d in U.degree()).items()))
