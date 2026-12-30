"""Checks on every resort's graph, plus parity between the page's JavaScript and networkx."""
import json, random, re, shutil, subprocess
from pathlib import Path
import networkx as nx
import pytest
from skigraph.analyze import *
from skigraph.export import APP, payload
from skigraph.resorts import RESORTS

LIFTS = {"piau": 9, "avoriaz": 35, "montgenevre": 24, "portesdusoleil": 153, "vialattea": 87,
         "troisvallees": 175, "paradiski": 163, "tignesvaldisere": 78, "grandmassif": 65, "alpedhuez": 81, "serrechevalier": 68,
         "les2alpes": 44, "evasionmontblanc": 82, "sybelles": 71, "espacediamant": 82}
# Cascades, 10 km of the Grand Massif, goes to Sixt and the way back is a bus.
IN_LOOP = {"grandmassif": .91}
# Runs whose start the terrain data puts too low: the Glacier run begins at a summit station on a cliff edge.
BAD_HEIGHT = {("tignesvaldisere", 1589619167)}


@pytest.fixture(scope="module", params=RESORTS)
def built(request):
    return payload(request.param)


def test_resort_hangs_together(built):
    G, _ = built
    assert len(lift_groups(G)) == LIFTS[G.graph["key"]]
    base = base_of(G)
    assert km(G, loop_runs(G, base)) > IN_LOOP.get(G.graph["key"], .93) * km(G, runs(G))
    assert all(set(es[0][:2]) & set(home_loop(G, base)) for es in lift_groups(G).values())


def test_runs_go_down(built):
    G, _ = built
    # Near ridges the terrain data is off by up to about 20 m, on short or nearly flat sections only.
    for e in runs(G):
        d = G.edges[e]
        assert (d["drop"] >= -12 or d["drop"] >= -22 and (d["length"] < 130 or -d["drop"] < .12 * d["length"])
                or (G.graph["key"], d["osm"]) in BAD_HEIGHT), (d["name"], d["osm"], d["drop"], round(d["length"]))


def test_tour_is_a_closed_walk_covering_every_run(built):
    G, _ = built
    t = grand_tour(G, base_of(G))
    assert all(a[1] == b[0] for a, b in zip(t, t[1:] + t[:1]))
    assert set(loop_runs(G, base_of(G))) <= set(t)


def test_answers_are_real_paths(built):
    G, _ = built
    base = base_of(G)
    for es in [longest_descent(G), farthest_pair(G, base)] + [r["edges"] for r in easiest_down(G)]:
        assert all(a[1] == b[0] for a, b in zip(es, es[1:]))
    for r in easiest_down(G):
        assert all(G.edges[e]["type"] != "lift" and G.edges[e]["rank"] <= r["level"] for e in r["edges"])


def test_recommended_day_visits_every_stop(built):
    G, _ = built
    base, pk = base_of(G), RESORTS[G.graph["key"]]["picks"]
    es, starts = recommended_day(G, base, [s[0] for s in pk["stops"]], pk["level"])
    assert es[0][0] == es[-1][1] == base and starts == sorted(starts)
    assert all(a[1] == b[0] for a, b in zip(es, es[1:]))
    assert all(G.edges[e]["rank"] <= pk["level"] for e in es)
    for (name, *_), (i, _) in zip(pk["stops"], starts):
        assert name in (G.edges[es[i]].get("label"), G.edges[es[i]]["name"])


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_page_matches_networkx(built, tmp_path):
    G, data = built
    src = re.search(r"/\* Graph \*/(.*?)/\* Questions \*/", (APP / "template.html").read_text(), re.S)[1]
    names, base, lifts = list(G), base_of(G), list(lift_groups(G))
    rnd = random.Random(1)
    cases, want = [], []
    for _ in range(150):
        a, b = rnd.sample(range(len(names)), 2)
        lv, cl = rnd.randint(1, 4), rnd.sample(lifts, rnd.randint(0, 2))
        H = nx.MultiDiGraph()
        H.add_nodes_from(G)
        H.add_edges_from((u, v, k, {**d, "s": round(d["time"], 1)}) for u, v, k, d in G.edges(keys=True, data=True)
                         if d["rank"] <= lv and d.get("label") not in cl)
        try:
            t = nx.shortest_path_length(H, names[a], names[b], weight="s")
        except nx.NetworkXNoPath:
            t = None
        cases.append([a, b, lv, cl])
        want.append([t, km(H, loop_runs(H, base))])
    js = tmp_path / "t.js"
    js.write_text(f"""let S={{lv:4,closed:[]}};{src}
use({json.dumps(data)});
const plans=[];for(const lv of[1,2,4])for(const h of[1,4]){{const r=plan(lv,[],h*3600),q=r.path.map(i=>E[i]);
  plans.push(r.time<=h*3600+1&&q.every(e=>e.r<=lv)&&q.every((e,i)=>e.v===q[(i+1)%q.length].u)&&(!q.length||q[0].u===D.base))}}
S.skip=[1];for(const lv of[2,4]){{const r=plan(lv,[],4*3600),q=r.path.map(i=>E[i]);
  plans.push(r.time<=4*3600+1&&q.every(e=>e.r<=lv)&&q.every((e,i)=>e.v===q[(i+1)%q.length].u))}}
const greens=(a,b,s)=>{{S.skip=s;const r=route(a,b,4,[]);return r&&r.path.reduce((m,i)=>m+(E[i].t==='run'&&E[i].r===1?E[i].s:0),0)}};
const skip={json.dumps(cases[:40])}.map(([a,b])=>[greens(a,b,[]),greens(a,b,[1])]);S.skip=[];
console.log(JSON.stringify({{plans,skip,got:{json.dumps(cases)}.map(([a,b,l,c])=>[route(a,b,l,c)?.time??null,loop(l,c).m/1000])}}))""")
    out = json.loads(subprocess.run(["node", str(js)], capture_output=True, text=True, check=True).stdout)
    assert all(out["plans"])
    # Turning greens off never adds green skiing, and never makes a place unreachable.
    assert all((a is None) == (b is None) and (a is None or b <= a + .01) for a, b in out["skip"])
    assert any(w[0] is None for w in want) and any(w[0] for w in want)
    for g, w in zip(out["got"], want):
        assert g[0] == (None if w[0] is None else pytest.approx(w[0], abs=.01))
        assert g[1] == pytest.approx(w[1], abs=.2)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_page_works_out_areas(built, tmp_path):
    """The page redoes every analysis for the areas a skier picks: with all of them it must agree with networkx."""
    _, data = built
    f = tmp_path / "d.json"
    f.write_text(json.dumps(data))
    out = json.loads(subprocess.run(["node", str(Path(__file__).with_name("areas.js")), str(APP / "template.html"), str(f)],
                                    capture_output=True, text=True, check=True).stdout)
    w, E = out["whole"], data["edges"]
    total = lambda es, k: sum(E[i][k] for i in es)
    assert (w["nodes"], w["edges"], w["base"], w["low"], w["high"]) == (len(data["nodes"]), len(E), data["base"], data["low"], data["high"])
    assert w["total"] == pytest.approx(data["total"], abs=.2) and w["loop"] == pytest.approx(data["loop"], abs=.2)
    assert w["tour"] == pytest.approx(total(data["tour"], "s"), rel=1e-3)
    assert w["far"] == pytest.approx(total(data["far"], "s"), abs=.2)
    # Rounded lengths and equally good routes can differ a little.
    assert w["longest"] == pytest.approx(total(data["longest"], "len"), rel=.01)
    assert sum(abs(a - b) for a, b in zip(w["between"], data["between"])) / len(E) < .002
    assert w["meet"] == pytest.approx([m["minutes"] for m in data["meet"]], abs=.11)
    assert [v for _, v in w["laps"]] == pytest.approx([l["per_hour"] for l in data["laps"]], abs=2)
    assert w["critical"] == pytest.approx({c["lift"]: c["lost"] for c in data["critical"]}, abs=.21)
    assert w["easiest"] == {r["lift"]: r["level"] for r in data["easiest"]}
    assert w["steep"] == pytest.approx([r["percent"] for r in data["steep"]], abs=1)
    assert w["stops"] == [s[0] for s in data["picks"]["stops"]]
    for part in out["parts"]:
        assert not part["bad"], part
        if len(part["areas"]) == 1:
            assert part["loop"] > .5 * part["total"] and not part["apart"], part


def test_every_lift_and_run_has_an_area(built):
    G, data = built
    assert all(bool(e["a"]) == (bool(data["areas"]) and e["t"] != "walk") for e in data["edges"])
    names = {e["n"] for e in data["edges"] if e["t"] == "lift"}
    assert set(G.graph.get("area_lifts", {})) <= names


def test_linked_resorts_share_a_start():
    """A resort opens on its linked area, so that area has to start from the same place."""
    for r in RESORTS.values():
        if "wider" in r:
            assert RESORTS[r["wider"]]["base"] == r["base"]
