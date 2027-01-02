"""Checks on what is open today: which lift is which, and that nothing is ever called open without a report that says so."""
import json, re, shutil, subprocess
import pytest
from skigraph.export import APP, DOCS, read
from skigraph.live import CACHE, match, payload
from skigraph.resorts import RESORTS

LIFTS = {"Doron (chair lift)": (1500, 1900, 0), "Doron (magic carpet)": (1480, 1500, 0), "Olympe 2 (lower)": (800, 1100, 0),
         "Olympe 2 (upper)": (1100, 1400, 0), "Vallonet": (1800, 2000, 0), "Mont Vallon": (1900, 2900, 0), "Corniche II": (1600, 1900, 0)}
RUNS = {"Marmottes": (1500, 2000, 2), "Lac": (1500, 1600, 1)}


def pairs(*lifts, slopes=()):
    l, p = match(dict(lifts=[[str(i), *x] for i, x in enumerate(lifts)], slopes=[[str(i), *x] for i, x in enumerate(slopes)]), LIFTS, RUNS)
    return {k: v[1:] for k, v in l.items()}, {k: v[1:] for k, v in p.items()}


def test_lifts_are_told_apart_by_height():
    assert pairs(["TSD DORON", 1510, 1890], ["TAPIS DORON", 1482, 1501])[0] == {"0": ["Doron (chair lift)"], "1": ["Doron (magic carpet)"]}
    assert pairs(["Doron", None, None])[0] == {}  # one of two, and nothing says which
    assert pairs(["12 - TC Olympe 2", 805, 1395])[0] == {"0": ["Olympe 2 (lower)", "Olympe 2 (upper)"]}
    assert pairs(["Corniche 2", 1600, 1900])[0] == {"0": ["Corniche II"]}
    assert pairs(["Mont Vallon", 300, 900])[0] == {}  # the same name on another mountain


def test_a_different_spelling_needs_the_heights_to_agree():
    assert pairs(["Vallonets", 1795, 2010])[0] == {"0": ["Vallonet"]}
    assert pairs(["Vallonets", None, None])[0] == {}
    assert pairs(slopes=[["Marmotte", "easy", 1490, 1990]])[1] == {"0": ["Marmottes"]}
    assert pairs(slopes=[["Marmotte", "difficult", 1490, 1990]])[1] == {}


def test_live_files_name_only_what_is_on_the_map():
    page, catalogue = (DOCS / "index.html").read_text(), {r["file"]: r for r in json.loads(CACHE.read_text())}
    assert len(list((DOCS / "live").glob("*.js"))) > 100
    for f in (DOCS / "live").glob("*.js"):
        d, start = read(f.stem), f'skiLive("{f.stem}",'
        text = f.read_text()
        assert text.startswith(start) and f.stem in RESORTS
        names = {t: {e["n"] for e in d["edges"] if e["t"] == t} for t in ("lift", "run")}
        for file, _, lifts, runs in json.loads(text[len(start):-2]):
            assert file in catalogue
            assert {n for v in lifts.values() for n in v[1:]} <= names["lift"] and {n for v in runs.values() for n in v[1:]} <= names["run"]
    assert '"live":"' in page


def test_no_state_is_kept():
    """A state is only true for the day it was read, so none may end up in the repository."""
    assert not re.search(r'"(open|closed|preparation|status)"', CACHE.read_text())


@pytest.mark.parametrize("key", ["piau", "troisvallees", "saintlary"])
def test_live_files_are_up_to_date(key):
    text = (DOCS / "live" / f"{key}.js").read_text()
    assert json.loads(text[len(f'skiLive("{key}",'):-2]) == json.loads(json.dumps(payload(read(key))))


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_only_a_report_from_today_counts(tmp_path):
    src = re.search(r"/\* Graph \*/(.*?)/\* Questions \*/", (APP / "template.html").read_text(), re.S)[1]
    js = tmp_path / "live.js"
    js.write_text("let S={key:'x',lv:4,skip:[],closed:[],reopened:[]};" + src + """
const from=[['a','A',{1:['One','L1'],2:['Two','L2'],3:['Three','L3'],4:['Four','L4']},{9:['Nine','R9']}],['b','B',{1:['One b','L1']},{}]],now=Date.parse('2026-12-31T15:00:00+01:00');
const file=(o={},s={})=>({fetched_at:'2026-12-31T13:42:00+01:00',updated_at:null,source:'https://x.y/',lifts:[['1','One',s[1]||'open'],['2','Two',s[2]||'closed'],['3','Three','unknown'],['4','Renamed','open'],['5','Not ours','open']].map(([id,name,status])=>({id,name,status})),slopes:[{id:'9',name:'Nine',status:'preparation'}],...o});
const see=(files,t=now)=>{const r=today(from,files,t);return r&&{...r,state:Object.fromEntries(r.state)}};
const other=s=>({...file(),lifts:[{id:'1',name:'One b',status:s}],slopes:[]});
const out={ok:see([file(),null]),none:see([null,null]),yesterday:see([file({fetched_at:'2026-12-30T13:42:00+01:00'}),null]),oldReport:see([file({updated_at:'2026-12-28T09:00:00+01:00'}),null]),future:see([file({fetched_at:'2026-12-31T18:00:00+01:00'}),null]),
 midnight:see([file(),null],Date.parse('2027-01-01T00:01:00+01:00')),early:see([file({fetched_at:'2026-12-31T08:24:00+01:00'}),null]),shut:see([file({},{1:'closed'}),null]),evening:see([file(),null],Date.parse('2026-12-31T17:00:00+01:00')),beforeFive:see([file(),null],Date.parse('2026-12-31T16:59:00+01:00')),mixed:see([file(),other('closed')]),agree:see([file(),other('open')]),broken:see([{},{fetched_at:'x'}])};
// Routes: a loop of two lifts, where the quick one is closed
const n=[[0,0,0],[1,0,9]],edge=(t,n,u,v,s)=>({t,n,u,v,s,r:t==='run'?1:0,len:1,p:[]});
use({nodes:n,base:0,edges:[edge('lift','L2',0,1,1),edge('lift','L1',0,1,5),edge('run','R9',1,0,1),edge('run','R1',1,0,5)]});
const time=()=>[route(0,1,4,closed())?.time,route(1,0,4,closed())?.time];
out.before=time();const real=Date.now;Date.now=()=>now;LIVE.x={from,files:[file(),null]};out.avoid=time();out.rest=[usable(E[0]),usable(E[0],4,closed()),loop(4,S.closed).on.size,loop(4,closed()).on.size];
S.reopened=['lift|L2'];out.reopened=time();S.reopened=[];S.closed=['L1'];out.both=time();S.closed=[];heed=0;out.ignored=time();heed=1;S.summer=1;out.summer=time();S.summer=0;
Date.now=()=>now+2*36e5;out.evening2=time();S.closed=['L1'];out.eveningByHand=time();S.closed=[];
Date.now=()=>now+864e5;out.nextDay=time();LIVE.x={files:[]};out.offline=time();console.log(JSON.stringify(out))""")
    out = json.loads(subprocess.run(["node", str(js)], capture_output=True, text=True, check=True).stdout)
    assert out["ok"]["state"] == {"lift|L1": "open", "lift|L2": "closed", "run|R9": "closed"}  # no L3, no L4
    assert out["ok"]["steer"]
    for k in ("none", "yesterday", "oldReport", "future", "midnight", "broken"):
        assert out[k] is None, k
    assert not out["early"]["steer"] and not out["shut"]["steer"]
    assert out["beforeFive"]["steer"] and not out["evening"]["steer"] and out["evening"]["state"] == out["ok"]["state"]
    assert out["evening2"] == [1, 1] and out["eveningByHand"] == [1, 1]
    assert out["mixed"]["state"]["lift|L1"] == "mixed" and out["agree"]["state"]["lift|L1"] == "open"
    assert out["before"] == out["ignored"] == out["summer"] == out["nextDay"] == out["offline"] == [1, 1]
    assert out["rest"] == [True, False, 4, 2]  # only directions leave out what is reported closed
    assert out["avoid"] == [5, 5] and out["reopened"] == [1, 5] and out["both"] == [None, 5]
