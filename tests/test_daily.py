"""The daily dahu: the code of the page picks a good puzzle on every area, and scores it fairly."""
import json, re, shutil, subprocess
import pytest
from skigraph.export import APP, DOCS
from skigraph.resorts import RESORTS

AREAS = [k for k, c in RESORTS.items() if not c.get("wider")]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_daily_dahu(tmp_path):
    src = re.search(r"/\* Graph \*/(.*?)/\* Questions \*/", (APP / "template.html").read_text(), re.S)[1]
    js = tmp_path / "daily.js"
    js.write_text(f"""const fs=require('fs');let S={{lv:4,closed:[],skip:[]}};{src}
const keys={json.dumps(AREAS)},out=[];let got;globalThis.skiWinter=(k,d)=>got=d;
for(const k of keys){{(0,eval)(fs.readFileSync({json.dumps(str(DOCS / "winter"))}+'/'+k+'.js','utf8'));skill=1;use(got);
  for(const no of[1,2,150]){{const g=dahuPair(no,k);if(!g){{out.push([k,no,null]);continue}}
    const{{a,b,d,best}}=g,real=route(a,b,4,[]),picks=best.log.map(c=>c.x.path[0]),again=dahuWay(a,b,d,picks);
    /* the worst choice each time, until b or 40 choices */
    let bad=[],w;while((w=dahuWay(a,b,d,bad)).l&&bad.length<40)bad.push(w.l.reduce((p,q)=>q.loss>p.loss?q:p).path[0]);
    const spent=w.path.reduce((t,i)=>t+plainS(E[i]),0);
    skill=.86;strap();const slow=dahuPair(no,k);skill=1;strap();
    out.push([k,no,{{best:d[a],real:real.time,choices:picks.length,score:dahuScore(d[a],again.log),same:String(again.path)===String(best.path),joined:best.path.every((i,n,l)=>E[i].u===(n?E[l[n-1]].v:a))&&E[best.path.at(-1)].v===b,
      adds:Math.abs(w.log.reduce((t,c)=>t+c.x.loss,0)-(spent+d[w.u]-d[a])),bad:dahuScore(d[a],w.log),steady:slow.a===a&&slow.b===b}}])}}}}
const days=Array.from({{length:400}},(_,i)=>dahuArea(i+1,keys));
console.log(JSON.stringify({{out,days,turned:dahuArea(7,[...keys].reverse())===dahuArea(7,keys),no:[new Date(2027,0,2),new Date(2027,0,3,0,1),new Date(2027,6,2,23,59),new Date(2026,5,1)].map(t=>dahuNo(t))}}))""")
    r = json.loads(subprocess.run(["node", str(js)], capture_output=True, text=True, check=True).stdout)
    assert len(r["out"]) == 3 * len(AREAS)
    for k, no, g in r["out"]:
        assert g, (k, no)
        assert g["best"] == pytest.approx(g["real"], abs=.5) and 900 < g["best"] < 4200, (k, no)
        assert 4 <= g["choices"] <= 8 and g["score"] == 100 and g["same"] and g["joined"], (k, no)
        assert g["adds"] < .5 and g["bad"] < 100 and g["steady"], (k, no)
    # Days follow the calendar of the visitor, summer time or not, and areas take turns.
    assert r["no"] == [1, 2, 182, 1] and r["turned"]
    assert len(set(r["days"])) > 150


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_page_parses(tmp_path):
    """Two branches that each add a function of the same name merge cleanly, and then the page does not start at all."""
    js = tmp_path / "page.js"
    js.write_text(max(re.findall(r"<script>(.*?)</script>", (DOCS / "index.html").read_text(), re.S), key=len))
    done = subprocess.run(["node", "--check", str(js)], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[-500:]
