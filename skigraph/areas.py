"""Split a linked domain into the areas that passes are sold for.

Nobody publishes these borders as data, so they follow the snow: a lift belongs to the village you would
ski down to from its bottom station, and a run to the village below its finish. Corrections go in resorts.py.
"""
import networkx as nx
from .build import dist

VILLAGE_M = 500  # stations this close to an area's listed place start in that area


def node_areas(G):
    """Index of the area each junction belongs to."""
    at = lambda n: (G.nodes[n]["lat"], G.nodes[n]["lon"])
    bottoms = [n for n in G if any(s.endswith(" bottom") for s in G.nodes[n]["stations"])]
    start = {}
    for i, places in enumerate(G.graph["areas"].values()):
        for p in places:
            near = [n for n in G if G.nodes[n]["stations"] and dist(at(n), p) < VILLAGE_M]
            for n in near or [min(bottoms, key=lambda n: dist(at(n), p))]:
                start[n] = min(start.get(n, (9e9, 0)), (dist(at(n), p), i))
    ground = nx.MultiDiGraph((u, v, k, d) for u, v, k, d in G.edges(keys=True, data=True) if d["type"] != "lift")
    ground.add_nodes_from(G)
    _, down = nx.multi_source_dijkstra(ground.reverse(copy=False), set(start), weight="length")
    area = {n: start[p[0]][1] for n, p in down.items()}
    # A few spots lead to no village without a lift: they go with their neighbours.
    _, beside = nx.multi_source_dijkstra(ground.to_undirected(as_view=True), set(area), weight="length")
    known = dict(area)
    for n in set(G) - set(area):
        area[n] = known[beside[n][0] if n in beside else min(known, key=lambda m: dist(at(m), at(n)))]
    return area


def finishes(G, v, name):
    """Where the run called name ends when skied on from v, nearest first."""
    seen, todo, ends = {v}, [v], []
    for n in todo:
        on = [w for _, w, d in G.out_edges(n, data=True) if d["type"] == "run" and d["name"] == name]
        if not on:
            ends.append(n)
        todo += [w for w in dict.fromkeys(on) if w not in seen]
        seen.update(on)
    return ends or [v]


def edge_areas(G):
    """Areas of each edge, as a bit mask: a lift needs a pass for all of them, a run for any. Walks have none."""
    names = list(G.graph.get("areas", {}))
    if not names:
        return {e: 0 for e in G.edges(keys=True)}
    fixed = {l: sum(1 << names.index(a) for a in who) for l, who in G.graph.get("area_lifts", {}).items()}
    area = node_areas(G)
    out = {}
    for u, v, k, d in G.edges(keys=True, data=True):
        if d["type"] == "walk":
            out[u, v, k] = 0
        elif d["type"] == "run":
            # Near a ridge a section can be closer to the wrong village than the run it is part of: count both.
            ends = [area[n] for n in finishes(G, v, d["name"])] if d["name"] else [area[v]]
            out[u, v, k] = 1 << area[v] | (0 if area[v] in ends else 1 << ends[0])
        else:
            out[u, v, k] = fixed.get(d["label"], 1 << area[u if d["drop"] < 0 else v])
    return out
