"""Checks on every summer map, plus parity between the page's walking code and networkx."""
import json, math, random, re, shutil, subprocess
import networkx as nx
import pytest
from skigraph.export import APP, summer
from skigraph.resorts import RESORTS
from skigraph.trails import climb, found, simplify


@pytest.fixture(scope="module", params=[k for k in RESORTS if found(k)])
def built(request):
    s, w, n, e = RESORTS[request.param]["bbox"]
    G, d = summer(request.param, {"at": [(s + n) / 2, (w + e) / 2]})
    return request.param, G, d


def test_climb_ignores_wiggles_and_keeps_the_net_change():
    assert climb([100, 103, 99, 102, 100]) == (0, 0)
    assert climb([100, 150, 120, 180]) == (110, 30)
    up, down = climb([0, 4, 8, 3, 9, 14])
    assert up - down == 14


def test_simplify_stays_close():
    p = [(i, 40 * math.sin(i / 60), i / 10) for i in range(0, 900, 7)]
    q = simplify(p, 5)
    assert q[0] == p[0] and q[-1] == p[-1] and len(q) < len(p) / 2
    assert all(min(math.dist(a, x) + math.dist(x, b) - math.dist(a, b) for a, b in zip(q, q[1:])) < 8 for x in p)


def test_paths_hang_together(built):
    key, G, d = built
    t = d["terrain"]
    assert d["km"] > 20 and d["marks"]
    assert sum(m[5] >= 0 for m in d["marks"]) > len(d["marks"]) / 8
    for u, v, grade, kind, length, up, down, name, on, flat in d["edges"]:
        a, b = d["nodes"][u], d["nodes"][v]
        assert abs((up - down) - (b[2] - a[2])) <= 2 and 0 <= grade <= 4
        x, y, z = (sum(flat[i::3]) for i in range(3))
        assert flat[:3] == a and [x, y, z] == b
        assert all(r < len(d["routes"]) for r in on) and name < len(d["names"])
    for x, y, _ in d["nodes"]:
        assert t["x"] - 1 <= x <= t["x"] + t["w"] * t["step"] + 1 and t["y"] - 1 <= y <= t["y"] + t["h"] * t["step"] + 1


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_page_matches_networkx(built, tmp_path):
    key, G, d = built
    src = re.search(r"/\* Graph \*/(.*?)/\* Questions \*/", (APP / "template.html").read_text(), re.S)[1]

    def pace(length, up, down):
        h, v = length / 4000 * 3600, up / 300 * 3600 + down / 500 * 3600
        return max(h, v) + min(h, v) / 2
    H = nx.MultiDiGraph()
    H.add_nodes_from(range(len(d["nodes"])))
    for u, v, grade, kind, length, up, down, *_ in d["edges"]:
        for a, b, s in ((u, v, pace(length, up, down)), (v, u, pace(length, down, up))):
            H.add_edge(a, b, s=s * (4 if kind == 3 else 1), r=grade)  # main roads are avoided
    by = {g: nx.MultiDiGraph([(u, v, e) for u, v, e in H.edges(data=True) if e["r"] <= g]) for g in (1, 2, 4)}
    rnd, cases, want = random.Random(3), [], []
    for _ in range(40):
        a, b = rnd.sample(range(len(d["nodes"])), 2)
        g = rnd.choice([1, 2, 4])
        ok = a in by[g] and b in by[g] and nx.has_path(by[g], a, b)
        cases.append([a, b, g])
        want.append(nx.shortest_path_length(by[g], a, b, weight="s") if ok else None)
    js = tmp_path / "t.js"
    js.write_text(f"""let S={{lv:4,closed:[],skip:[]}};{src}
useTrails(unpack({json.dumps(d)},{{}}));
const ends=([i,f])=>f?[E[i].u,E[i].v]:[E[i].v,E[i].u],joined=p=>p.every((x,k)=>!k||ends(p[k-1])[1]===ends(x)[0]);
const out={json.dumps(cases)}.map(([a,b,g])=>{{const h=[0,1,2].map(k=>hike([a,b],g,k));if(!h[0])return h.some(Boolean)?'uneven':null;
  const steps=follow(h[0].path),c=course(h[0].path);
  return{{time:h[0].time,cost:h[0].path.reduce((t,[i,f])=>t+(f?E[i].s:E[i].b)*(E[i].k===BUSY?4:1),0),joined:h.every(x=>joined(x.path)&&x.path.every(([i])=>E[i].r<=g)),home:h.slice(1).every(x=>ends(x.path.at(-1))[1]===a),level:h.slice(1).every(x=>Math.abs(x.up-x.down)<=2*x.path.length),
    len:h[0].len,steps:steps.reduce((t,x)=>t+x.len,0),stime:steps.reduce((t,x)=>t+x.s,0),end:steps.at(-1).end===b,course:c.at(-1)[3],loop:h[2].shared<=h[0].len+1}}}});
const legs=D.routes.map(()=>[]);E.forEach((e,i)=>{{for(const r of e.on)legs[r].push(i)}});
const near=(a,b)=>Math.abs(a-b)<1,routes=legs.map(on=>{{const[h,back]=tread(on),long=on.reduce((t,i)=>t+E[i].len,0),marks=passed(h.path);
  return h.pieces.every(joined)&&near(h.len-h.again+h.side,long)&&near(h.len,back.len)&&h.up===back.down&&h.from===back.to&&N[h.from][2]<=N[h.to][2]&&h.gaps.length===h.pieces.length-1
    &&marks.every((x,k)=>x[1]<=h.len+1&&(!k||x[1]>=marks[k-1][1]))}});
const[a,b]=firstWalk(),first=hike([a,b],3,1),r=reach(a,3,4*3600),far=r.t.findIndex((t,i)=>i!==a&&t<=4*3600);
console.log(JSON.stringify({{out,first:first&&a!==b?first.time:null,reach:far<0?null:[r.t[far],hike([a,far],3,0).time+hike([far,a],3,0).time],on:r.on.size,routes}}))""")
    got = json.loads(subprocess.run(["node", str(js)], capture_output=True, text=True, check=True).stdout)
    for g, w in zip(got["out"], want):
        assert (g is None) == (w is None)
        if g:
            assert g["cost"] == pytest.approx(w, abs=.01)
            assert g["joined"] and g["home"] and g["level"] and g["end"] and g["loop"]
            assert g["steps"] == pytest.approx(g["len"]) and g["stime"] == pytest.approx(g["time"]) and g["course"] == pytest.approx(g["len"], abs=1)
    assert any(want)
    assert len(got["routes"]) == len(d["routes"]) and all(got["routes"])
    assert got["first"] and got["first"] < 9 * 3600
    assert got["on"] and got["reach"][0] == pytest.approx(got["reach"][1])
