"""Checks on the Piau-Engaly graph, plus parity between the page's JavaScript and networkx."""
import json, random, re, shutil, subprocess
from pathlib import Path
import networkx as nx
import pytest
from skigraph.analyze import *
from skigraph.export import APP, payload


@pytest.fixture(scope="module")
def built():
    return payload("piau")


def test_whole_resort_is_one_loop(built):
    G, _ = built
    assert nx.is_strongly_connected(G)
    assert "Hourc" not in lift_groups(G) and len(lift_groups(G)) == 9


def test_runs_go_down(built):
    G, _ = built
    assert all(G.edges[e]["drop"] >= -12 for e in runs(G))


def test_tour_is_a_closed_walk_covering_every_run(built):
    G, _ = built
    t = grand_tour(G, base_of(G))
    assert all(a[1] == b[0] for a, b in zip(t, t[1:] + t[:1]))
    assert set(loop_runs(G, base_of(G))) <= set(t)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_page_matches_networkx(built, tmp_path):
    G, data = built
    src = re.search(r"/\* Graph \*/(.*?)/\* Questions \*/", (APP / "template.html").read_text(), re.S)[1]
    names, base = list(G), base_of(G)
    rnd = random.Random(1)
    cases, want = [], []
    lifts = list(lift_groups(G))
    for _ in range(300):
        a, b = rnd.sample(range(len(names)), 2)
        lv, cl = rnd.randint(1, 4), rnd.sample(lifts, rnd.randint(0, 2))
        H = nx.MultiDiGraph()
        H.add_nodes_from(G)
        H.add_edges_from((u, v, k, {**d, "s": round(d["time"], 1)}) for u, v, k, d in G.edges(keys=True, data=True)
                         if d["rank"] <= lv and d.get("label") not in cl)
        H.graph.update(G.graph)
        try:
            t = nx.shortest_path_length(H, names[a], names[b], weight="s")
        except nx.NetworkXNoPath:
            t = None
        cases.append([a, b, lv, cl])
        want.append([t, km(H, loop_runs(H, base))])
    js = tmp_path / "t.js"
    js.write_text(f"const D={json.dumps(data)},N=D.nodes,E=D.edges;{src}\nconsole.log(JSON.stringify({json.dumps(cases)}.map(([a,b,l,c])=>[route(a,b,l,c)?.time??null,loop(l,c).m/1000])))")
    got = json.loads(subprocess.run(["node", str(js)], capture_output=True, text=True, check=True).stdout)
    assert any(w[0] is None for w in want) and any(w[0] for w in want)
    for g, w in zip(got, want):
        assert g[0] == (None if w[0] is None else pytest.approx(w[0], abs=.01))
        assert g[1] == pytest.approx(w[1], abs=.1)
