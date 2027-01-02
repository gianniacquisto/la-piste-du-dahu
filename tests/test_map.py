"""The zoom limits of the map of all areas and turning the map, with the template's own code run in Node."""
import json, re, shutil, subprocess
from pathlib import Path
import pytest

APP = Path(__file__).resolve().parent.parent / "app"


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
@pytest.mark.parametrize("w,h", [(412, 789), (1440, 900)])
def test_zoom_limits_of_all_areas(w, h, tmp_path):
    """A small pinch must change the scale a little, not jump to a limit far from where the map is."""
    src = (APP / "template.html").read_text()
    line = lambda start: re.search(rf"^{re.escape(start)}.*$", src, re.M)[0]
    fit = re.search(r"^let widek=.*?(?=^/\* Every move)", src, re.M | re.S)[0]
    js = tmp_path / "zoom.js"
    js.write_text(f"""
const W={w},H={h},T={{}},GPS={{}},S={{key:null}},view={{}},ALL={{region:{{frame:[-2e6,-2e6,2e6,2e6]}}}},X0=0,Y0=0,Z0=0,hid=0,POSTER=null;
let EX=17,TILT=.98;
let held,moving,fitk,skylineAt,cam={{az:0,k:.2,x:0,y:0}};
const halt=()=>0,all=()=>0,move=()=>0,lid=()=>60,sifted=()=>false;
{line("let GAIN=")}
{line("function lens(")}
{line("function P(")}
{fit}
{line("const closeUp=")}
const leaveK=()=>0,under=()=>null;
{line("function zoom(")}
fit();const out=[cam.k];zoom(1.1);out.push(cam.k);zoom(1e9);out.push(cam.k);zoom(1e-9);out.push(cam.k);console.log(JSON.stringify(out));
""")
    start, pinched, closest, furthest = json.loads(subprocess.run(["node", str(js)], capture_output=True, text=True, check=True).stdout)
    assert pinched == pytest.approx(start * 1.1)
    assert closest == pytest.approx(.07)  # 70 pixels for a kilometre, on every screen
    assert furthest == pytest.approx(start * .4)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
@pytest.mark.parametrize("key", ["'piau'", "null"])
def test_map_turns_around_the_point_given(key, tmp_path):
    """Zoomed in far from the middle of an area, what is turned around stays where it is on the screen."""
    src = (APP / "template.html").read_text()
    line = lambda start: re.search(rf"^{re.escape(start)}.*$", src, re.M)[0]
    js = tmp_path / "turn.js"
    js.write_text(f"""
const W=412,H=789,S={{key:{key}}},X0=0,Y0=0,Z0=1800;
let EX=1.5,TILT=.68,cam={{az:.4,k:2,x:1500,y:-900}};
const height=(x,y)=>1800+300*Math.sin(x/700)*Math.cos(y/900);
{line("let GAIN=")}
{line("function lens(")}
{line("function P(")}
{line("function pinned(")}
{line("function under(")}
{line("function turn(")}
const o=under(200,420),q=P(...o);turn(.35,200,420);console.log(JSON.stringify([q,P(...o),cam.az]));
""")
    before, after, az = json.loads(subprocess.run(["node", str(js)], capture_output=True, text=True, check=True).stdout)
    assert before == pytest.approx([200, 420], abs=1)  # the point taken is the one under the finger
    assert after == pytest.approx(before)
    assert az == pytest.approx(.75)
