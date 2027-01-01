"""A row of Compare opens its area on the piste or lift it names, with the template's own code run in Node."""
import json, re, shutil, subprocess
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_compare_opens_on_the_piste_it_names(tmp_path):
    """In every area, with every colour on and with black and red left out."""
    src = (ROOT / "app" / "template.html").read_text()
    line = lambda start: re.search(rf"^{re.escape(start)}.*$", src, re.M)[0]
    graph = src[src.index("/* Graph */"):src.index("/* Questions */")]
    js = tmp_path / "compare.js"
    js.write_text(f"""
const fs=require('fs'),dir={json.dumps(str(ROOT / "docs" / "winter"))};let S;
{graph}
{line("const wants=")}
{re.search(r"^const allOn=.*?^  return recs}", src, re.M | re.S)[0].replace("closed()", "[]")}
{re.search(r"const colours=c=>.*?(?=,myPistes=)", src)[0]};
{re.search(r"^function first[(].*?(?=^[$])", src, re.M | re.S)[0]}
const bad=[];let n=0;
for(const f of fs.readdirSync(dir)){{fs.readFileSync(dir+'/'+f,'utf8').replace(/^skiWinter\\((".*?"),(.*)\\)\\s*$/s,(_,k,d)=>{{use(JSON.parse(d))}});
  for(const c of['1234','12'])D.peak.forEach((p,i)=>{{S={{q:'steep',steep:0,...colours(c)}};first({{q:'steep',peak:1,n:i}});const y=records().peak[S.steep];n++;if(y.run!==p.run||y.most!==p.most)bad.push([f,c,'link',i])}}); /* links from the plain pages */
  for(const c of['1234','12'])for(const[q,peak,name]of[['steep',1,D.peak[0].run],['steep',0,D.steep[0].run],['laps',null,D.laps[0].lift],['longest']]){{
    S={{q,steep:0,laps:0,...colours(c)}};first({{q,peak}});const r=records();n++;
    const got=q==='steep'?(S.peak?r.peak:r.steep)[S.steep].run:q==='laps'?r.laps[0].lift:Math.round(r.longest.reduce((a,e)=>a+(E[e]??e).len,0));
    /* live and ready-made answers can cut a flat loop at another place, a few metres apart */
    const want=name??Math.round(D.longest.reduce((a,i)=>a+E[i].len,0));if(name?got!==want:Math.abs(got-want)>50)bad.push([f,c,q,peak,got,want])}}}}
console.log(JSON.stringify({{n,bad}}));
""")
    out = json.loads(subprocess.run(["node", str(js)], capture_output=True, text=True, check=True).stdout)
    assert out["n"] > 1000 and out["bad"] == []
