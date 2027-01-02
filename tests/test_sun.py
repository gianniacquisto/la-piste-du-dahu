"""The sun clock, the dahu's stretches and the choice between light and dark, as the page works them out."""
import json, math, re, shutil, subprocess
import pytest
from skigraph.export import APP, DOCS

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")
SRC = (APP / "template.html").read_text()
NIGHT = "globalThis.self=globalThis;globalThis.document={documentElement:{dataset:{}}};" + (APP / "static" / "night.js").read_text()
SUN = re.search(r"/\* Sun \*/(.*?)/\* Words \*/", SRC, re.S)[1]


def run(tmp_path, code, **env):
    js = tmp_path / "s.js"
    js.write_text(NIGHT + SUN + "\nconsole.log(JSON.stringify(" + code + "))")
    return json.loads(subprocess.run(["node", str(js)], capture_output=True, text=True, check=True, env={"PATH": __import__("os").environ["PATH"], **env}).stdout)


def test_the_sun_stands_where_almanacs_say(tmp_path):
    at = lambda when, lat, lon: run(tmp_path, f"sunOver(Date.parse('{when}'),{lat},{lon})")
    s = at("2027-06-21T11:03:00Z", 48.0, 15.0)  # the longest day, at solar noon
    assert math.degrees(s["h"]) == pytest.approx(90 - 48 + 23.44, abs=.1) and s["n"] < -.99
    s = at("2027-03-20T20:25:00Z", 0, 0)  # the equinox: straight down in the west at 18:07, so well under by now
    assert s["h"] < 0 and s["e"] < -.99
    d = run(tmp_path, "sunDayAt(Date.parse('2027-01-02T09:00:00Z'),[48.8566,2.3522],'Europe/Paris')")
    assert d["start"] == 1798844400000  # midnight in Paris is 23:00 in London
    assert d["rise"] == pytest.approx(8 * 60 + 44 + 6, abs=6) and d["set"] == pytest.approx(17 * 60 + 5 - 6, abs=6)  # almanacs add six minutes, for the air and the sun's own size
    assert run(tmp_path, "sunDayAt(Date.parse('2026-12-21T09:00:00Z'),[67.8,24.8],'Europe/Helsinki')")["rise"] is None


@pytest.mark.parametrize("day", ["2027-03-28T12:00:00Z", "2027-10-31T12:00:00Z"])
def test_the_day_the_clocks_change(tmp_path, day):
    d = run(tmp_path, f"sunDayAt(Date.parse('{day}'),[46,7.7],'Europe/Paris')")
    assert d["rise"] == pytest.approx(7 * 60 + 15, abs=25) and 17 * 60 < d["set"] < 20 * 60 + 10


@pytest.mark.parametrize("turn", [0, 35, 90, 140, 200, 270, 315])
def test_a_ridge_throws_a_shadow_of_the_right_length(tmp_path, turn):
    """A wall 400 m high across the sun's way, on flat ground: with the sun at 20 degrees its shade is 1,099 m long."""
    a = math.radians(turn)
    got = run(tmp_path, f"""(()=>{{const w=161,h=141,step=25,e={math.sin(a)},n={math.cos(a)},z=new Float32Array(w*h),far=(i,j)=>((i-80)*e+(j-70)*n)*step;
      for(let j=0;j<h;j++)for(let i=0;i<w;i++)z[j*w+i]=far(i,j)>=600&&far(i,j)<=700?400:0;
      const H=shadow({{x:0,y:0,w,h,step,z}},{{h:20*Math.PI/180,e,n}});let shade=[],sun=[];
      for(let j=40;j<100;j++)for(let i=50;i<110;i++){{const d=600-far(i,j);if(d<30)continue;(H[j*w+i]>z[j*w+i]?shade:sun).push(d)}}
      return{{longest:Math.max(...shade),first:Math.min(...sun)}}}})()""")
    assert got["longest"] == pytest.approx(1099, abs=40) and got["first"] == pytest.approx(1099, abs=40)


def test_shade_comes_in_from_outside_the_grid_and_night_covers_all(tmp_path):
    g = "{x:0,y:0,w:20,h:20,step:10,z:new Float32Array(400)}"
    assert run(tmp_path, f"Math.min(...shadow({g},{{h:.3,e:1,n:0}},()=>500))") > 400
    assert run(tmp_path, f"Math.max(...shadow({g},{{h:.3,e:1,n:0}}))") < 0
    assert run(tmp_path, f"Math.min(...shadow({g},{{h:-.1,e:1,n:0}}))") > 9000


def test_stretches(tmp_path):
    side = [1, 1, 0, 1, 0, 0, 1, 1]
    assert run(tmp_path, f"stretches(Array(8).fill(50),k=>{side}[k],75)") == [[0, 3, 200], [6, 7, 100]]
    assert run(tmp_path, f"stretches(Array(8).fill(50),k=>{side}[k])") == [[0, 1, 100], [3, 3, 50], [6, 7, 100]]


@pytest.mark.parametrize("zone, when, dark", [
    ("Europe/Paris", "2027-01-02T12:00:00Z", False), ("Europe/Paris", "2027-01-02T20:00:00Z", True),
    ("Europe/Paris", "2027-06-21T19:30:00Z", False), ("Europe/Lisbon", "2027-01-02T17:45:00Z", False),
    ("Europe/Warsaw", "2027-01-02T17:45:00Z", True), ("America/New_York", "2027-01-02T17:45:00Z", False),
    ("Asia/Tokyo", "2027-01-02T17:45:00Z", True), ("Australia/Sydney", "2027-01-02T09:00:00Z", False)])
def test_dark_at_night_where_the_visitor_is(tmp_path, zone, when, dark):
    assert run(tmp_path, f"isNight(Date.parse('{when}'))", TZ=zone) is dark


def test_nothing_else_decides_between_light_and_dark():
    for text in (SRC, (APP / "static" / "page.css").read_text()):
        assert "prefers-color-scheme" not in text
    assert "ski-theme" not in SRC and "data-look=\"theme" not in SRC
    assert (APP / "static" / "night.js").read_text() in (DOCS / "index.html").read_text()
    page = (DOCS / "en" / "zermatt-cervinia" / "index.html").read_text()
    assert '<script src="../../night.js"></script>' in page and (DOCS / "night.js").exists()
