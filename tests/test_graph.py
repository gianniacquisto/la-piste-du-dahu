"""Checks on every resort's graph, plus parity between the page's JavaScript and networkx."""
import hashlib, json, math, random, re, shutil, subprocess
import networkx as nx
import numpy as np
import pytest
from skigraph.analyze import *
from skigraph.build import SKI, build
from skigraph.export import APP, DOCS, LEVELS, PICKS, flat, hub, payload, region, skyline, stats
from skigraph.fetch import extent
from skigraph.resorts import RESORTS
from skigraph.terrain import Terrain

LIFTS = {"piau": 9, "saintlary": 26, "peyragudes": 23, "vallouron": 11, "grandtourmalet": 26, "superbagneres": 14,
         "luzardiden": 9, "cauterets": 9, "gavarnie": 8, "avoriaz": 35, "montgenevre": 24, "portesdusoleil": 153, "vialattea": 87,
         "troisvallees": 175, "paradiski": 164, "tignesvaldisere": 78, "grandmassif": 65, "alpedhuez": 81, "serrechevalier": 68,
         "les2alpes": 44, "evasionmontblanc": 83, "sybelles": 72, "espacediamant": 82,
         "brevent": 14, "grandsmontets": 10, "balme": 13, "contamines": 25, "laclusaz": 51, "grandbornand": 24, "larosiere": 48,
         "saintefoy": 6, "valcenis": 32, "valloire": 33, "areches": 15, "aussois": 10, "lanorma": 15, "valfrejus": 10,
         "chamrousse": 19, "septlaux": 23, "villarddelans": 21, "risoulvars": 38, "lesorres": 21, "orcieres": 23,
         "puysaintvincent": 12, "praloup": 39, "devoluy": 21, "isola": 20, "auron": 20, "ax": 23, "grandvalira": 75, "palarinsal": 31,
         "arcalis": 11, "baqueira": 36, "gourette": 12, "pierresaintmartin": 13, "fontromeu": 24, "lesangles": 22, "formigal": 23,
         "astuncandanchu": 42, "cerler": 20, "masellamolina": 34, "puymorens": 9,
         "zermatt": 61, "laax": 35, "arosa": 48, "stmoritz": 32, "gstaad": 16, "grimentz": 21, "engelberg": 20,
         "cortina": 22, "monterosa": 26, "pontedilegno": 29, "hochkonig": 18, "skiwelt": 76, "saalbach": 76,
         "sellaronda": 165, "seiseralm": 28, "aletsch": 35, "courmayeur": 18, "bormio": 11, "kitzbuhel": 46, "trecime": 24,
         "zillertalarena": 53, "snowspace": 70, "damuls": 24, "solden": 37, "campiglio": 62, "first": 11, "verbier": 72,
         "davos": 28, "jakobshorn": 16, "corvatsch": 15, "adelboden": 19, "jungfrau": 24, "murren": 17, "cransmontana": 21,
         "saasfee": 24, "andermatt": 18, "disentis": 15, "kronplatz": 24, "livigno": 23, "mottolino": 9, "civetta": 27,
         "sanpellegrino": 17, "pila": 16, "arlberg": 90, "ischgl": 46, "zellamsee": 27, "mayrhofen": 53, "hochzillertal": 34,
         "hintertux": 23, "gurgl": 27, "serfaus": 48, "stubai": 25, "schladming": 51, "obertauern": 28, "gastein": 25,
         "grossarl": 17, "montafon": 37, "nassfeld": 29,
         "garmisch": 17, "fellhorn": 13, "feldberg": 20, "winterberg": 30, "sudelfeld": 14, "winklmoos": 15,
         "krvavec": 13, "trysil": 38, "hemsedal": 23, "geilo": 10, "hafjell": 18,
         "kvitfjell": 14, "norefjell": 15, "voss": 10, "oppdal": 15, "are": 36, "salen": 56, "tandadalen": 46,
         "vemdalen": 13, "idre": 24, "stoten": 26, "levi": 27, "yllas": 26, "ruka": 24, "bansko": 19, "borovets": 14,
         "pamporovo": 11, "jasna": 26, "lomnica": 10, "spindl": 5, "klinovec": 16, "szczyrk": 16, "zieleniec": 32,
         "bialka": 27, "poiana": 7, "sinaia": 10, "sierranevada": 24, "kopaonik": 27, "jahorina": 22, "villars": 27, "flumserberg": 22, "hasliberg": 16, "scuol": 12, "toggenburg": 9, "savognin":
         12, "obereggen": 20, "paganella": 16, "roccaraso": 29, "abetone": 15, "cimone": 11, "pratonevoso": 27,
         "badkleinkirchheim": 26, "hinterstoder": 19, "katschberg": 18, "dachsteinwest": 24, "lelioran": 18,
         "superbesse": 37, "labresse": 15, "metabief": 12,
         "glencoe": 9, "nevisrange": 10, "glenshee": 22, "cairngorm": 13, "valmorel": 56, "grandserre": 14, "aprica": 15,
         "skijuwel": 21, "obersaxen": 19, "kitzsteinhorn": 23, "glacier3000": 14, "carezza": 15, "pradelys": 20,
         "branas": 33, "klappen": 23, "limone": 18, "nauders": 19, "folgaria": 32, "plose": 8, "sanmartino": 11,
         "madesimo": 10, "sulden": 11, "gerlitzen": 20, "schoeneben": 14, "brandnertal": 11, "gitschberg": 13,
         "kalsmatrei": 15, "schnals": 11, "valberg": 25, "kreischberg": 11, "klausberg": 9, "hovden": 9, "hochzeiger": 9,
         "hochybrig": 9, "tauplitz": 18, "turracher": 15, "pizol": 17, "leukerbad": 8, "kuhtai": 13, "boitaull": 9}
# Runs that end at a bus: Cascades, 10 km of the Grand Massif, down to Sixt; the Vallée Blanche, below Les Agudes at Peyragudes.
# At Formigal two runs end by the road below the lifts. At Pal and La Pierre Saint-Martin a few runs have no mapped lift at one end.
# In Switzerland, Italy and Austria many long runs end in a village with a train or a bus back, most of all below Parsenn at Davos.
# Elsewhere the same goes for the run to the village at Hemsedal and the road down to Bansko, and at Špindlerův Mlýn for Stoh, whose lift is across the valley.
# The ski safari runs of Hoch-Ybrig go down to villages with a bus back.
IN_LOOP = {"grandmassif": .91, "peyragudes": .90, "formigal": .92, "palarinsal": .89, "pierresaintmartin": .91,
           "zermatt": .88, "laax": .85, "arosa": .91, "stmoritz": .87, "grimentz": .92, "engelberg": .92, "cortina": .89,
           "monterosa": .92, "hochkonig": .91, "aletsch": .82, "bormio": .85, "kitzbuhel": .88, "trecime": .83, "first": .86,
           "davos": .70, "corvatsch": .91, "adelboden": .84, "jungfrau": .90, "murren": .90, "cransmontana": .86,
           "disentis": .84, "kronplatz": .90, "ischgl": .92, "hochzillertal": .90,
           "trysil": .92, "hemsedal": .83, "geilo": .85, "are": .87, "stoten": .93, "bansko": .89,
           "spindl": .78, "klinovec": .90, "zieleniec": .91, "villars": .89, "scuol": .85,
           "savognin": .89, "cimone": .85, "metabief": .89,
           "skijuwel": .92, "obersaxen": .86, "sulden": .88, "gerlitzen": .88, "hochybrig": .69, "tauplitz": .88, "glencoe": .92, "nevisrange": .92}
# Runs the terrain data gets wrong: the Glacier run begins at a summit station on a cliff edge,
# L'Oule follows a track cut into the steep shore of its lake, Chavanne starts on a narrow ridge, and the link from the
# Diretta at La Thuile climbs a little before it drops. The next three are tracks cut into a slope, and the last two
# climb a little near a glacier.
BAD_HEIGHT = {("tignesvaldisere", 1589619167), ("saintlary", 114580070), ("brevent", 217807400), ("larosiere", 918215945),
              ("skiwelt", 1390220272), ("jakobshorn", 31065238), ("stubai", 431836697),
              ("glacier3000", 24244690), ("sulden", 220274551)}


@pytest.fixture(scope="module", params=RESORTS)
def built(request):
    return payload(request.param)


def test_resort_hangs_together(built):
    G, _ = built
    assert len(lift_groups(G)) == LIFTS[G.graph["key"]]
    base = base_of(G)
    assert km(G, loop_runs(G, base)) > IN_LOOP.get(G.graph["key"], .93) * km(G, runs(G))
    assert all(set(es[0][:2]) & set(home_loop(G, base)) for es in lift_groups(G).values())


def test_unmapped_lifts_keep_their_own_name(built):
    G, _ = built
    assert all(d["label"].startswith(d["name"]) for *_, d in G.edges(data=True) if d["type"] == "lift")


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
    G, data = built
    base, pk = base_of(G), RESORTS[G.graph["key"]].get("picks")
    assert bool(data["picks"]) == bool(pk and PICKS)
    if not pk:
        return
    es, starts = recommended_day(G, base, [s[0] for s in pk["stops"]], pk["level"])
    assert es[0][0] == es[-1][1] == base and starts == sorted(starts)
    assert all(a[1] == b[0] for a, b in zip(es, es[1:]))
    assert all(G.edges[e]["rank"] <= pk["level"] for e in es)
    for (name, *_), i in zip(pk["stops"], starts):
        assert name in (G.edges[es[i]].get("label"), G.edges[es[i]]["name"])


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_page_matches_networkx(built, tmp_path):
    G, data = built
    src = re.search(r"/\* Graph \*/(.*?)/\* Questions \*/", (APP / "template.html").read_text(), re.S)[1]
    names, base, lifts = list(G), base_of(G), list(lift_groups(G))
    rnd = random.Random(1)
    cases, want, reach, times = [], [], [], []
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
        d = nx.single_source_dijkstra_path_length(H, names[a], weight="s")
        most = rnd.choice([600, 1800, 3600, 7200])
        reach.append(sum(x["length"] for u, _, x in H.edges(data=True) if x["type"] == "run" and d.get(u, 1e9) + x["s"] <= most))
        times.append(most)
    js = tmp_path / "t.js"
    js.write_text(f"""let S={{lv:4,closed:[]}};{src}
use({json.dumps(data)});
const plans=[];for(const lv of[1,2,4])for(const h of[1,4]){{const r=plan(lv,[],h*3600),q=r.path.map(i=>E[i]);
  plans.push(r.time<=h*3600+1&&q.every(e=>e.r<=lv)&&q.every((e,i)=>e.v===q[(i+1)%q.length].u)&&(!q.length||q[0].u===D.base))}}
S.skip=[1];for(const lv of[2,4]){{const r=plan(lv,[],4*3600),q=r.path.map(i=>E[i]);
  plans.push(r.time<=4*3600+1&&q.every(e=>e.r<=lv)&&q.every((e,i)=>e.v===q[(i+1)%q.length].u))}}
const greens=(a,b,s)=>{{S.skip=s;const r=route(a,b,4,[]);return r&&r.path.reduce((m,i)=>m+(E[i].t==='run'&&E[i].r===1?E[i].s:0),0)}};
const skip={json.dumps(cases[:40])}.map(([a,b])=>[greens(a,b,[]),greens(a,b,[1])]);S.skip=[];
const waves={json.dumps(cases)}.map(([a,,l,c],i)=>within1(wave(a,l,c),{json.dumps(times)}[i]));
console.log(JSON.stringify({{plans,skip,waves,got:{json.dumps(cases)}.map(([a,b,l,c])=>[route(a,b,l,c)?.time??null,loop(l,c).m/1000])}}))""")
    out = json.loads(subprocess.run(["node", str(js)], capture_output=True, text=True, check=True).stdout)
    assert all(out["plans"])
    s = stats(data)
    for r, m in enumerate(s["by"]):
        assert m / 1000 == pytest.approx(km(G, [e for e in runs(G) if G.edges[e]["rank"] == r]), abs=.2)
    assert s["km"] / 1000 == pytest.approx(data["total"], abs=.3)
    assert s["long"] / 1000 == pytest.approx(km(G, longest_descent(G)), abs=.05)
    assert s["tour"] == pytest.approx(sum(G.edges[e]["time"] for e in grand_tour(G, base)), rel=.001)
    # Turning greens off never adds green skiing, and never makes a place unreachable.
    assert all((a is None) == (b is None) and (a is None or b <= a + .01) for a, b in out["skip"])
    assert out["waves"] == pytest.approx(reach, rel=.001, abs=20)
    assert any(w[0] is None for w in want) and any(w[0] for w in want)
    for g, w in zip(out["got"], want):
        assert g[0] == (None if w[0] is None else pytest.approx(w[0], abs=.01))
        assert g[1] == pytest.approx(w[1], abs=.2)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_records_keep_to_the_chosen_colours(built, tmp_path):
    G, data = built
    src = re.search(r"/\* Graph \*/(.*?)/\* Questions \*/", (APP / "template.html").read_text(), re.S)[1]
    picks = [[1, 2, 3, 4], [2, 3], [1, 2], [3], [4]]
    js = tmp_path / "r.js"
    js.write_text(f"""let S={{lv:4,skip:[],closed:[]}};{src}
use({json.dumps(data)});
console.log(JSON.stringify({json.dumps(picks)}.map(c=>{{const lv=Math.max(...c);S.skip=[1,2,3,4].filter(x=>x<lv&&!c.includes(x));
  return[longest(lv,[]),steepest(lv)]}})))""")
    E = data["edges"]
    out = json.loads(subprocess.run(["node", str(js)], capture_output=True, text=True, check=True).stdout)
    for c, (long, steep) in zip(picks, out):
        H = nx.MultiDiGraph(**G.graph)
        H.add_nodes_from(G.nodes(data=True))
        H.add_edges_from((u, v, k, d) for u, v, k, d in G.edges(keys=True, data=True) if d["type"] != "run" or d["rank"] in (0, *c))
        assert all(E[a]["v"] == E[b]["u"] for a, b in zip(long, long[1:]))
        assert all(E[i]["t"] == "run" and E[i]["r"] in (0, *c) for i in long)
        assert sum(E[i]["len"] for i in long) / 1000 == pytest.approx(km(H, longest_descent(H)), abs=.05)
        assert all(x["level"] in (0, *c) for x in steep)
    # With every colour on, the page finds the same steepest runs as the build.
    top = lambda rows: sorted(x["percent"] for x in rows)
    assert top(out[0][1]) == pytest.approx(top(data["steep"]), abs=1)


def test_steepest_part(built):
    """The steepest 100 m is never gentler than the whole run, and lies on it."""
    G, data = built
    rows = steepness(G, Terrain(extent(G.graph["key"])))
    assert all(r["most"] >= r["percent"] - 5 for r in rows)
    assert all(r["most"] < 100 for r in data["peak"])
    for r in data["peak"]:
        # On a line between two mapped points: going by way of the marker is hardly longer.
        lines = [data["edges"][i]["p"] for i in r["edges"]]
        assert min(math.dist(a, r["at"]) + math.dist(r["at"], b) - math.dist(a, b) for l in lines for a, b in zip(l, l[1:])) < 5
    most = {r["run"]: r["most"] for r in data["peak"]}
    if G.graph["key"] == "portesdusoleil":  # the tourist office gives 76%
        assert most["Chavanette (Le Mur Suisse)"] == pytest.approx(76, abs=4)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_directions_keep_what_matters(built, tmp_path):
    """The short directions drop small sections, never time, lifts, long pistes or the hardest colour."""
    _, data = built
    src = re.search(r"/\* Graph \*/(.*?)/\* Questions \*/", (APP / "template.html").read_text(), re.S)[1]
    rnd = random.Random(2)
    pairs = [rnd.sample(range(len(data["nodes"])), 2) for _ in range(60)]
    js = tmp_path / "d.js"
    js.write_text(f"""let S={{lv:4,closed:[],skip:[]}};{src}
use({json.dumps(data)});
const routes={json.dumps(pairs)}.map(([a,b])=>route(a,b,4,[])).filter(Boolean).map(r=>({{path:r.path,signs:signs(r.path)}}));
// Someone halfway along a long section of a run is sent on to where it ends, or is already at a junction.
const mid=E.filter(e=>e.t==='run'&&e.len>400).map(e=>{{const[x,y]=e.p[e.p.length>>1],w=where(x,y);return w.d<=40&&!w.run||w.run&&w.n===w.run.v}});
console.log(JSON.stringify({{routes,mid,at:N.every((n,i)=>where(n[0],n[1]).d===0),pistes:pistes()}}))""")
    out = json.loads(subprocess.run(["node", str(js)], capture_output=True, text=True, check=True).stdout)
    E = data["edges"]
    assert out["routes"] and all(out["mid"]) and out["at"]
    for r in out["routes"]:
        path, signs = [E[i] for i in r["path"]], r["signs"]
        shown = [f for x in signs for f in x.get("follow", [])]
        if signs:
            assert sum(x["s"] for x in signs) == pytest.approx(sum(e["s"] for e in path))
        ridden = [e["n"] for e in path if e["t"] == "lift"]
        assert list(dict.fromkeys(x["lift"] for x in signs if "lift" in x)) == list(dict.fromkeys(ridden))
        assert {e["n"] for e in path if e["t"] == "run" and e["n"] and e["len"] >= 60} <= {f["n"] for f in shown}
        if any(f["t"] == "run" for f in shown) and not ridden:
            assert max(f["r"] for f in shown) == max(e["r"] for e in path)
    assert {n for n, _ in out["pistes"]} == {e["n"] for e in E if e["t"] == "run" and e["n"]}
    assert all(any(e["u"] == i and e["n"] == n for e in E) for n, i in out["pistes"])


def test_skyline_fits_its_strip(built):
    z = skyline(built[1])
    assert len(z) == 65 and min(z) == 3 and max(z) <= 29


def test_page_loads_the_files_it_was_built_with():
    """The page holds a summary of every resort, and its own file holds the rest."""
    page = (DOCS / "index.html").read_text()
    for k in RESORTS:
        text = (DOCS / "winter" / f"{k}.js").read_text()
        assert text.startswith(f'skiWinter("{k}",') and hashlib.md5(text.encode()).hexdigest()[:8] in page


def test_linked_resorts_share_a_start():
    """A resort opens on its linked area, so that area has to start from the same place."""
    for r in RESORTS.values():
        if "wider" in r:
            assert RESORTS[r["wider"]]["base"] == r["base"]


def test_overview_shows_whole_countries():
    """Every area lies in a country that is drawn whole, and the map has faded out before it ends."""
    r = region()
    t = r["off"]
    off = [(LEVELS.index(c) - 16) * 2500 for c in t["z"]]
    for k, v in RESORTS.items():
        s, w, n, e = v["bbox"]
        x, y = flat((s + n) / 2, (w + e) / 2)
        assert off[round((y - t["y"]) / t["step"]) * t["w"] + round((x - t["x"]) / t["step"])] < t["step"], k
    x0, y0, x1, y1 = r["frame"]
    end = r["terrain"]
    assert min(x0 - end["x"], y0 - end["y"], end["x"] + (end["w"] - 1) * end["step"] - x1, end["y"] + (end["h"] - 1) * end["step"] - y1) > 175000
    assert len(end["z"]) == end["w"] * end["h"] and len(t["z"]) == t["w"] * t["h"]


def test_black_runs_are_the_slow_ones():
    G = build("piau")
    piau = [d for *_, d in G.edges(data=True) if d["type"] == "run" and d["name"] == "Piau"]
    assert 150 < sum(d["time"] for d in piau) < 180  # a black of 389 m
    assert SKI["advanced"] < SKI["easy"] < SKI["intermediate"]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_level_changes_every_ski_time(tmp_path):
    """A level scales the runs and nothing else, also on a snowboard, and choosing intermediate again brings back the first times."""
    data = payload("piau")[1]
    src = re.search(r"/\* Graph \*/(.*?)/\* Questions \*/", (APP / "template.html").read_text(), re.S)[1]
    js = tmp_path / "l.js"
    js.write_text(f"""let S={{lv:4,skip:[],closed:[]}};{src}
use({json.dumps(data)});const out=[],go=(p,b)=>{{skill=p;board=b;strap();out.push(E.map(e=>e.s))}};go(1,0);for(const p of PACES)go(p,0);go(PACES[0],1);go(1,0);
console.log(JSON.stringify([PACES,out]))""")
    paces, (first, *levels, board, again) = json.loads(subprocess.run(["node", str(js)], capture_output=True, text=True, check=True).stdout)
    assert paces[0] < paces[1] == 1 < paces[2] and first == again == [e["s"] for e in data["edges"]]
    for p, got in zip(paces, levels):
        assert got == pytest.approx([e["s"] / p if e["t"] == "run" else e["s"] for e in data["edges"]])
    assert all(b >= a for a, b in zip(levels[0], board))


def test_graph_lab(built):
    """The random skier solves the equations of a Markov chain, the sectors share out the places, and the near but far pair is as near and as far as said."""
    G, data = built
    H = home_loop(G, base_of(G))
    names, L = sorted(H), data["lab"]
    share, wait = random_skier(H, names)
    at = {n: i for i, n in enumerate(names)}
    assert sum(share.values()) == pytest.approx(1)
    for n in names[:: max(1, len(names) // 8)]:  # the wait from a place is one step, then the wait from wherever that leads
        ways = [(at[v], d["time"]) for _, v, d in H.out_edges(n, data=True) if v != n]
        goal = np.arange(len(names)) != at[n]
        assert wait[at[n]][goal] == pytest.approx(np.mean([t + np.where(np.arange(len(names)) == v, 0, wait[v]) for v, t in ways], axis=0)[goal], rel=1e-4)
    assert sum(L["stray"]) == pytest.approx(1, abs=.05) and L["lost"] > L["best"] > 0
    assert {i for i in L["of"] if i >= 0} == set(range(len(L["sect"]))) and 0 <= L["q"] <= 1
    way = [data["edges"][i] for i in L["near"]]
    assert all(a["v"] == b["u"] for a, b in zip(way, way[1:])) and 50 <= L["apart"] <= 200
    a, b = (list(G)[i] for i in (way[0]["u"], way[-1]["v"]))
    there, back = (nx.shortest_path_length(H, *x, weight="time") for x in ((a, b), (b, a)))
    assert sum(e["s"] for e in way) == pytest.approx(there, abs=len(way)) and L["back"] == pytest.approx(back, abs=1) and there <= back


def test_shortcuts_match_networkx(built):
    """How busy each run is, and what closing each lift costs, are worked out without networkx to save time. Here they are again with it."""
    G, _ = built
    if len(G) > 200:  # slow on the larger areas
        return
    base = base_of(G)
    want = nx.edge_betweenness_centrality(G, weight="time")
    assert betweenness(G) == pytest.approx(want, abs=1e-12)
    for r in lift_criticality(G, base):
        H = G.copy()
        H.remove_edges_from(lift_groups(G)[r["lift"]])
        assert r["lost"] == pytest.approx(km(G, loop_runs(G, base)) - km(G, loop_runs(H, base)), abs=.051)
    near = nx.closeness_centrality(home_loop(G, base), distance="time")
    for m in meeting_points(G, base):
        assert m["minutes"] == pytest.approx(1 / near[m["node"]] / 60, abs=.051)


def test_busiest_junction(built):
    """The junction that Compare names for an area, and its share of the fastest routes, against networkx."""
    G, data = built
    on, share = hub(data)
    n = len(G)
    assert any(x[3] == on for x in data["nodes"]) and 0 < share <= 1
    if n < 200:  # slow on the larger areas
        through = nx.betweenness_centrality(G, weight="time", normalized=False)
        assert share == pytest.approx(max((through[x] + len(nx.ancestors(G, x))) / (n * (n - 1)) for x in G), abs=.002)


def test_flats(built):
    """Flat stretches lie on their run, and a run that is steep from end to end has none."""
    G, data = built
    for e in data["edges"]:
        for a, b in e.get("f", []):
            assert e["t"] == "run" and 0 <= a < b <= e["len"] + 2
        assert e["t"] == "lift" or "g" not in e
    total = sum(b - a for e in data["edges"] for a, b in e.get("f", []))
    assert total / 1000 < .25 * km(G, runs(G))
    if G.graph["key"] == "tignesvaldisere":  # riders' forums name these two
        named = {e["n"] for e in data["edges"] if "f" in e}
        assert {"Génépy", "Traversée du Laisinant"} <= named


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_snowboard_routes(built, tmp_path):
    """On a snowboard, routes take the best way with pushing counted twice, and everything is as before back on skis.
    Avoiding drag lifts works for skiers too."""
    G, data = built
    src = re.search(r"/\* Graph \*/(.*?)/\* Questions \*/", (APP / "template.html").read_text(), re.S)[1]
    rnd, E = random.Random(2), data["edges"]
    cases = [rnd.sample(range(len(data["nodes"])), 2) for _ in range(40)]
    js = tmp_path / "b.js"
    js.write_text(f"""let S={{lv:4,skip:[],closed:[]}};{src}
use({json.dumps(data)});const go=()=>{json.dumps(cases)}.map(([a,b])=>{{const r=route(a,b,4,[]);return r&&[r.path,r.time]}});
const out=[go()];board=1;strap();out.push(go());shy=1;out.push(go());board=0;strap();out.push(go());shy=0;out.push(go());console.log(JSON.stringify(out))""")
    ski, board, shy, skishy, again = json.loads(subprocess.run(["node", str(js)], capture_output=True, text=True, check=True).stdout)
    assert ski == again
    flat = lambda e: sum(b - a for a, b in e.get("f", []))
    ride = lambda e: e["s"] + max(0, flat(e) / 1.5 - e["s"] * min(1, flat(e) / e["len"])) if flat(e) else e["s"]
    weigh = lambda e, avoid: (ride(e) * (8 if avoid and e.get("g") else 1) + flat(e) / 1.5 + (e["s"] if e["t"] == "lift" and e["drop"] > 20 else 0))
    on_skis = lambda e, avoid: e["s"] * (8 if avoid and e.get("g") else 1)
    for found, avoid, ride, weigh in ((board, 0, ride, weigh), (shy, 1, ride, weigh), (skishy, 1, lambda e: e["s"], on_skis)):
        H = nx.MultiDiGraph()
        H.add_nodes_from(range(len(data["nodes"])))
        H.add_edges_from((e["u"], e["v"], {"w": weigh(e, avoid)}) for e in E)
        for (a, b), got in zip(cases, found):
            if got is None:
                assert not nx.has_path(H, a, b)
                continue
            path, time = got
            assert time == pytest.approx(sum(ride(E[i]) for i in path), abs=.01)
            assert sum(weigh(E[i], avoid) for i in path) == pytest.approx(nx.shortest_path_length(H, a, b, weight="w"), abs=.01)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_routes_to_choose_from(built, tmp_path):
    """The first is the fastest. The others are connected, take about as long, are no harder, differ from each other, and leave out what is to be avoided."""
    _, data = built
    src = re.search(r"/\* Graph \*/(.*?)/\* Questions \*/", (APP / "template.html").read_text(), re.S)[1]
    rnd = random.Random(5)
    cases = [rnd.sample(range(len(data["nodes"])), 2) for _ in range(40)]
    js = tmp_path / "t.js"
    js.write_text(f"""let S={{lv:4,closed:[],skip:[]}};{src}
use({json.dumps(data)});
console.log(JSON.stringify({json.dumps(cases)}.map(([a,b])=>{{const r=route(a,b,4,[]),l=ways(a,b,4,[]),no=r&&[...new Set(r.path.map(i=>E[i]).filter(e=>e.n&&e.t!=='walk').map(e=>e.id))].slice(0,1);
  return{{a,b,best:r&&r.path,l,no,without:no&&ways(a,b,4,[],[...no,'drags'])}}}})))""")
    out = json.loads(subprocess.run(["node", str(js)], capture_output=True, text=True, check=True).stdout)
    E = data["edges"]
    ident = lambda e: f'{e["t"]}|{e["n"]}'
    hardest = lambda p: max((E[i]["r"] for i in p if E[i]["t"] == "run"), default=0)
    for c in out:
        if not c["best"]:
            assert not c["l"]
            continue
        assert len(c["l"]) <= 3 and c["l"][0]["path"] == c["best"]
        assert len({tuple(w["path"]) for w in c["l"]}) == len(c["l"])
        for w in c["l"] + c["without"]:
            p = w["path"]
            assert E[p[0]]["u"] == c["a"] and E[p[-1]]["v"] == c["b"]
            assert all(E[i]["v"] == E[j]["u"] for i, j in zip(p, p[1:]))
        for w in c["l"][1:]:
            assert w["time"] <= c["l"][0]["time"] * 1.35 + 240 and hardest(w["path"]) <= hardest(c["best"])
        assert not any(ident(E[i]) in c["no"] or E[i].get("g") for w in c["without"] for i in w["path"])
