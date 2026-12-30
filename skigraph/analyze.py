"""The questions, each answered with a networkx algorithm. Edges are (u, v, key)."""
from collections import Counter
import networkx as nx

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
    full = km(G, loop_runs(G, base))
    out = []
    for name, es in lift_groups(G).items():
        H = G.copy()
        H.remove_edges_from(es)
        out.append(dict(lift=name, lost=round(full - km(G, loop_runs(H, base)), 1)))
    return sorted(out, key=lambda r: -r["lost"])


def betweenness(G):
    return nx.edge_betweenness_centrality(G, weight="time")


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
    circuit orders them.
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
    for u, v, k in need:
        T.add_edge(u, v, orig=k)
    for u in flow:
        for v in flow[u]:
            for k, f in flow[u][v].items():
                for _ in range(f):
                    T.add_edge(u, v, orig=k)
    if not nx.is_eulerian(T):
        raise RuntimeError("the tour splits into separate loops")
    return [(u, v, T.edges[u, v, k]["orig"]) for u, v, k in nx.eulerian_circuit(T, source=base, keys=True)]


def laps(G):
    """Fastest way back to the bottom of each lift, as vertical metres skied per hour."""
    out = []
    for name, es in lift_groups(G).items():
        e = min(es, key=lambda e: G.edges[e]["drop"])  # the uphill direction
        d = G.edges[e]
        S = nx.MultiDiGraph((u, v, k, x) for u, v, k, x in G.edges(keys=True, data=True) if x["type"] != "lift")
        try:
            path = nx.shortest_path(S, e[1], e[0], weight="time")
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            continue
        way = [(a, b, min(S[a][b], key=lambda k: S[a][b][k]["time"])) for a, b in zip(path, path[1:])]
        t = d["time"] + sum(G.edges[x]["time"] for x in way)
        out.append(dict(lift=name, edges=[e] + way, minutes=round(t / 60, 1), vertical=-d["drop"], per_hour=round(-d["drop"] / t * 3600)))
    return sorted(out, key=lambda r: -r["per_hour"])
