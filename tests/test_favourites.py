"""Favourite routes, found again by name in a list that may have changed since."""
import json, re, shutil, subprocess
import pytest
from skigraph.export import APP


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_same_route(tmp_path):
    src = re.search(r"/\* Graph \*/(.*?)/\* Questions \*/", (APP / "template.html").read_text(), re.S)[1]
    js = tmp_path / "f.js"
    js.write_text("{let S={lv:4,skip:[],closed:[]};" + src + """
const l=[{name:'Lac Blanc',at0:[0,0,9],len:900},{name:'Alphubel',at0:[10,0,9],len:4000},{name:'Alphubel',at0:[12,0,9],len:7000},{name:'Alphubel',at0:[900,0,9],len:4000}];
const of=(at,len)=>sameRoute({name:'Alphubel',at,len},l);
console.log(JSON.stringify([of([11,0],4020),of([11,0],6900),of([880,5],4000),sameRoute({name:'Lac Blanc'},l),sameRoute({name:'Gone',at:[0,0],len:900},l)]))}""")
    got = json.loads(subprocess.run(["node", str(js)], capture_output=True, text=True, check=True).stdout)
    assert got == [1, 2, 3, 0, -1]
