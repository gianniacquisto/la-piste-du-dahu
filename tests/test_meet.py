"""Where two people meet soonest, and the last way home: the template's own code run in Node, against networkx."""
import json, random, re, shutil, subprocess
import networkx as nx
import pytest
from skigraph.export import APP, DOCS

SRC = (APP / "template.html").read_text()
GRAPH = SRC[SRC.index("/* Graph */"):SRC.index("/* Questions */")]
AREAS = ["piau", "avoriaz", "zermatt", "glenshee", "kitzbuhel"]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
@pytest.mark.parametrize("area", AREAS)
def test_meeting_and_way_home(area, tmp_path):
    js = tmp_path / "m.js"
    js.write_text(f"""
let S={{lv:4,skip:[],closed:[]}},got;global.skiWinter=(k,d)=>{{got=d}};
{GRAPH}
require({json.dumps(str(DOCS / "winter" / f"{area}.js"))});use(got);
const pairs=JSON.parse(process.argv[2]),before=JSON.stringify(E.map(e=>e.s)),me=n=>({{n,lv:4,as:[0,0,1,[]]}});
const out=pairs.map(([a,b])=>({{meet:midway(me(a),me(b),[]),home:lastWay(a,b,4,[]),slow:midway(me(a),{{n:b,lv:4,as:[1,0,.86,[]]}},[])[0]}}));
console.log(JSON.stringify({{out,same:before===JSON.stringify(E.map(e=>e.s))}}))""")
    d = json.loads(re.match(r"skiWinter\(\"\w+\",(.*)\);?\s*$", (DOCS / "winter" / f"{area}.js").read_text(), re.S)[1])
    N, E, rng = d["nodes"], d["edges"], random.Random(1)
    pairs = [[rng.randrange(len(N)), rng.choice([d["base"], rng.randrange(len(N))])] for _ in range(25)]
    r = json.loads(subprocess.run(["node", str(js), json.dumps(pairs)], capture_output=True, text=True, check=True).stdout)
    assert r["same"]  # the friend's pace is put back

    def graph(lifts):
        G = nx.DiGraph()
        G.add_nodes_from(range(len(N)))
        for e in E:
            if (lifts or e["t"] != "lift") and e["s"] < G.get_edge_data(e["u"], e["v"], {"s": 1e9})["s"]:
                G.add_edge(e["u"], e["v"], s=e["s"])
        return G
    G, foot = graph(True), graph(False)
    leave = nx.ancestors(G, d["base"]) | {d["base"]}
    for (a, b), x in zip(pairs, r["out"]):
        A, B = (nx.single_source_dijkstra_path_length(G, n, weight="s") for n in (a, b))
        ok = [n for n in A if n in B and N[n][4]]
        ok = [n for n in ok if n in leave] or ok
        assert bool(ok) == bool(x["meet"])
        if ok:
            assert max(x["meet"][0]["a"], x["meet"][0]["b"]) == pytest.approx(min(max(A[n], B[n]) for n in ok))
            assert x["slow"]["b"] >= 0
        down = nx.ancestors(foot, b) | {b}
        boards = [0] if a in down else [A[e["u"]] for e in E if e["t"] == "lift" and e["u"] in A and e["v"] in down]
        assert bool(boards) == bool(x["home"])
        if boards:
            h = x["home"]
            assert h["before"] == pytest.approx(min(boards))
            at = a
            for i in h["path"]:
                assert E[i]["u"] == at
                at = E[i]["v"]
            assert at == b
            lifts = [k for k, i in enumerate(h["path"]) if E[i]["t"] == "lift"]
            assert h["before"] == pytest.approx(sum(E[i]["s"] for i in h["path"][:lifts[-1]]) if lifts else 0)
