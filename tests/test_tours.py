"""Checks on the ski touring routes."""
import json, math, re, shutil, subprocess
import numpy as np
import pytest
from skigraph import tours
from skigraph.build import dist
from skigraph.export import APP, payload, summer
from skigraph.resorts import RESORTS


def flat(key):
    return tours.payload(key, lambda lat, lon: [round(lon * 78000), round(lat * 111195)])


@pytest.fixture(scope="module")
def every():
    return {k: flat(k) for k in RESORTS}


def test_lines_join_parts_in_any_order_and_direction():
    a, b, c, d = (45, 6), (45, 6.01), (45, 6.02), (45.002, 6.01)
    main, fork = tours.lines([[c, b], [a, b], [b, d]])
    assert main in ([a, b, c], [c, b, a]) and set(fork) == {b, d}
    ring = tours.lines([[a, b], [b, d], [d, a]])
    assert len(ring) == 1 and ring[0][0] == ring[0][-1] and len(ring[0]) == 4


def test_slope_of_a_known_plane():
    z = lambda lat, lon: (lat - 45) * 111195 * math.tan(math.radians(35))
    assert tours.slope(z, 45.01, 6) == pytest.approx(35, abs=.01)


def test_routes_add_up(every):
    assert sum(map(bool, every.values())) >= 14
    for l in every.values():
        for t in l:
            ends = []
            for steep, f in t["segs"]:
                assert len(f) >= 6 and len(f) % 3 == 0
                ends.append((f[:3], [sum(f[i::3]) for i in range(3)]))
            assert all(a[1] == b[0] for a, b in zip(ends, ends[1:]))  # no gap between stretches
            assert abs(t["up"] - t["down"] - (ends[-1][1][2] - ends[0][0][2])) <= 2
            assert t["len"] >= tours.SHORT_M and 0 <= t["steep"] <= t["len"]
            assert t["name"] and (t["max"] >= tours.STEEP - 1 or not t["steep"])


def test_no_steep_ground_is_left_unmarked():
    for t in map(tours.measure, tours.found()):
        z = [tours.STEEP <= s for s in t["slopes"]]
        red = [i for x, a, b in t["runs"] if x for i in range(a, b + 1)]
        assert all(i in set(red) for i in range(1, len(z) - 1) if z[i] and z[i - 1] and z[i + 1])


def test_a_way_in_a_route_is_not_listed_twice(every):
    names = [t["name"] for t in every["piau"] if not t["fork"]]
    assert len(names) == len(set(names)) and "Soum des Salettes" in names


def test_climbs_point_uphill_unless_mapped_otherwise():
    for t in map(tours.measure, tours.found()):
        assert t["way"] or t["h"][-1] >= t["h"][0]


def test_camptocamp_routes_keep_their_credit_and_stay_moderate(every):
    for k in tours.CAMP_AREAS:
        l = every[k]
        assert l and len(l) <= tours.CAMP_MOST
        for t in l:
            assert t["camp"] and t["web"].startswith("https://www.camptocamp.org/routes/") and "1" <= t["rating"] <= tours.CAMP_RATING
    assert not any(t["camp"] for k, l in every.items() if k not in tours.CAMP_AREAS for t in l)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
@pytest.mark.parametrize("key", ["piau", "peyragudes", "grandtourmalet", "evasionmontblanc"])
def test_ways_to_the_start_are_real(key, tmp_path):
    """Every way to a route's start is unbroken, keeps to the colours asked for, and beats going by lifts and pistes alone."""
    data = payload(key)[1]
    paths = summer(key, data)[1]
    src = re.search(r"/\* Graph \*/(.*?)/\* Questions \*/", (APP / "template.html").read_text(), re.S)[1]
    js = tmp_path / "a.js"
    js.write_text(f"""let S={{lv:4,closed:[],skip:[]}};{src}
const w={json.dumps(data)},f=unpack({json.dumps(paths)},{{}});use(w);
// A junction can stand for stations and pistes some metres apart.
const size=Math.max(...E.map(e=>Math.max(gap(e.p[0],N[e.u]),gap(e.p.at(-1),N[e.v]))));
const near=(a,b)=>gap(a,b)<2*size+2,out=[];
for(const t of w.tours){{const s=t.segs[0][1],goal=s.slice(0,3);for(const lv of[2,4])for(const net of[null,f])for(const from of[w.base,w.nodes.length>>1,[w.nodes[w.base][0]+90,w.nodes[w.base][1]+40]]){{
  const r=approach(w,net,from,goal,lv,[]),a=typeof from==='number'?w.nodes[from]:from;if(!r){{out.push(null);continue}}
  let at=a,ok=true;for(const l of r.legs){{ok&&=near(at,l.p[0]);at=l.p.at(-1)}}
  // Never slower than the pistes and lifts to a junction near the start, then the last steps.
  const d=typeof from==='number'?times(from,lv,[]).d:null;let best=1/0;if(d)w.nodes.forEach((n,i)=>{{if(gap(n,goal)<=NEAR_M)best=Math.min(best,d[i]+leg([n,goal],null,-1).s)}});
  out.push({{ok:ok&&near(at,goal)||!r.legs.length&&near(a,goal),lv:r.legs.every(l=>l.i==null||w.edges[l.i].r<=lv),quick:r.time<=best+5,off:r.off<=2*NEAR_M+1}})}}}}
console.log(JSON.stringify(out))""")
    got = [x for x in json.loads(subprocess.run(["node", str(js)], capture_output=True, text=True, check=True).stdout) if x]
    assert len(got) > 5
    for k in ("ok", "lv", "quick", "off"):
        assert all(x[k] for x in got), (k, sum(not x[k] for x in got), len(got))


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
@pytest.mark.parametrize("key", ["piau", "saintlary", "zermatt"])
def test_there_is_a_way_to_every_kind_of_place(key, tmp_path):
    """From anywhere around the resort, along streets and paths where there are some."""
    data = payload(key)[1]
    paths = summer(key, data)[1]
    src = re.search(r"/\* Graph \*/(.*?)/\* Questions \*/", (APP / "template.html").read_text(), re.S)[1]
    js = tmp_path / "a.js"
    js.write_text(f"""let S={{lv:4,closed:[],skip:[]}};{src}
const w={json.dumps(data)},f=unpack({json.dumps(paths)},{{}});use(w);const out=[],lifts=w.nodes.filter(n=>n[4]);
for(let k=0;k<24;k++){{const n=lifts[k%lifts.length],a=k*2.4,d=80+k*25,from=[n[0]+d*Math.cos(a),n[1]+d*Math.sin(a)];
  const t=w.amenities.filter(o=>o[2]===(k%2?0:1)).sort((x,y)=>gap(x,from)-gap(y,from))[0],goal=[t[0],t[1],0];
  const go=c=>{{for(const near of[NEAR_M,1000,3000]){{const r=approach(w,f,from,goal,4,[],near,c);if(r)return r}}}},r=go(KEEP_TO),plain=go(1);
  out.push(r?{{off:r.off,plain:plain.off,ends:gap(r.legs[0].p[0],from)+gap(r.legs.at(-1).p.at(-1),goal)}}:null)}}
console.log(JSON.stringify(out))""")
    got = json.loads(subprocess.run(["node", str(js)], capture_output=True, text=True, check=True).stdout)
    assert len(got) == 24 and all(got)
    assert all(x["ends"] < 5 for x in got)
    assert sum(x["off"] for x in got) < .9 * sum(x["plain"] for x in got)


def test_roadside_is_the_nearest_point():
    road = np.array([(45, 6), (45, 6.01)])
    at, d = tours.roadside([road], np.array((45.001, 6.004)))
    assert at == pytest.approx((45, 6.004), abs=1e-6) and d == pytest.approx(111, abs=1)
    assert tours.roadside([road], np.array((45.03, 6.004))) is None


@pytest.mark.parametrize("key", ["piau", "avoriaz", "superbagneres", "evasionmontblanc"])
def test_every_route_starts_at_the_resort(key):
    G, data = payload(key)
    lines = [np.array(e["p"], float) for e in data["edges"] if e["t"] != "walk"]
    runs = [np.array(e["p"], float) for e in data["edges"] if e["t"] in ("run", "walk") and e["r"] < 4]

    def away(p, lines):
        a, v = np.concatenate([l[:-1] for l in lines]), np.concatenate([np.diff(l, axis=0) for l in lines])
        t = np.clip(((p - a) * v).sum(1) / np.maximum((v * v).sum(1), 1e-9), 0, 1)
        return np.hypot(*(a + t[:, None] * v - p).T).min()

    assert all(away(np.array(t["segs"][0][1][:2]), lines) <= tours.START_M + 5 for t in data["tours"])
    climbs = [t for t in data["tours"] if "beside" in t]
    assert 0 < len(climbs) <= tours.CLIMB_MOST and len({t["name"] for t in climbs}) == len(climbs)
    for t in climbs:
        assert t["color"] < 4 and not t["marked"] and t["up"] >= tours.CLIMB_SMALL * .8 and t["down"] < t["up"] * .2
        for _, f in t["segs"]:  # on pistes all the way, apart from the steps across a junction
            p = np.cumsum(np.array(f).reshape(-1, 3), axis=0)[:, :2]
            assert np.median([away(q, runs) for q in p]) < 12 and max(away(q, runs) for q in p) < 80


def test_no_climbs_where_they_are_forbidden():
    assert tours.beside(None, "livigno") == [] == tours.beside(None, "lelioran")
