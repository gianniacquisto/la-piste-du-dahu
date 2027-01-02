"""The tiles on the first page of skiing, and the ways to sort the list of mountains."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

SRC = (Path(__file__).resolve().parent.parent / "app" / "template.html").read_text()
line = lambda start: re.search(rf"^{re.escape(start)}.*$", SRC, re.M)[0]


def keys(name):
    """The entries of a table of functions such as const NAME={best:()=>…}."""
    return set(re.findall(r"[{,\n ](\w+):\(\)=>", re.search(rf"^const {name}=.*?\}};$", SRC, re.M | re.S)[0]))


def test_every_tile_has_a_name_a_gist_and_an_answer():
    answers = set(re.findall(r"^(\w+):\{t:\(\)=>", SRC, re.M))
    behind = re.findall(r"'(\w+)'", line("const REST="))
    menu = re.findall(r"item\('(\w+)'", re.search(r"^function features\(\)\{.*?^let MENU", SRC, re.M | re.S)[0])
    shown = re.findall(r"'(\w+)'", "".join(re.findall(r"tiles\(([^)]*)\)", SRC)))
    assert len(behind) == len(set(behind)) >= 8 and not set(behind) & {*shown, *menu}
    for k in {*behind, *menu, *shown}:
        assert k in answers and k in keys("NAME") and k in keys("GIST"), k
    assert keys("NAME") - {"best"} == {*behind, *menu}  # every question can be found in the menu


def menu_code():
    """features() and the search of the menu, as they are on the page."""
    return "\n".join([re.search(r"^const menuTab=.*?^function listMenu", SRC, re.M | re.S)[0].removesuffix("function listMenu")])


STAND_INS = """const tr=(en,fr)=>en,icon=i=>i,phone=()=>1,S={},NAME=new Proxy({},{get:(_,k)=>()=>k}),GIST=NAME,CAN=1,REST=['longest'],D={amenities:[1],routes:[1]},groupOf=o=>o;
const GROUP=()=>['Toilets','Restaurants','Bars','Ski rental','Ski schools'],SHELF=()=>[['route','The daily dahu',()=>{},''],['chart','Graph lab',()=>{}]],isLive=()=>S.live,opens=()=>'trail',keep=()=>'',$=()=>({hidden:S.nogps});
"""


def test_the_menu_holds_only_what_is_there(tmp_path):
    names = js(tmp_path, STAND_INS + menu_code() + """
const at=s=>{for(const k in S)delete S[k];Object.assign(S,s);return features().flatMap(x=>x[1]).filter(Boolean).map(x=>[x[1],x[5]||0])};
console.log(JSON.stringify([at({key:'a',live:1}),at({key:'a',nogps:1}),at({key:'a',summer:1}),at({})]))""")
    full, bare, summer, home = map(dict, names)
    assert {"Directions", "Where am I?", "Food and drink", "Open today", "sun", "Use offline", "longest", "Graph lab"} <= set(full)
    assert "Toilets" not in full  # the stand-in area has a restaurant only
    assert not {"Where am I?", "Open today"} & set(bare)
    assert {"trail", "hike", "reach", "Weather"} <= set(summer) and not {"Directions", "sun", "longest"} & set(summer)
    assert set(home) == {"The daily dahu", "Graph lab", "Settings", "Show the hints again"}
    # what is on the page or the map is only found by the search, never on the sheet as well
    assert {k for k, seen in full.items() if seen} == {"Directions", "Where am I?", "Weather", "Open today", "sun", "Use offline"}
    assert {k for k, seen in summer.items() if seen} == {"Where am I?", "Weather", "trail", "Use offline"}


def test_what_is_in_the_menu_is_not_on_a_page_too():
    assert set(re.findall(r"'(\w+)'", "".join(re.findall(r"tiles\(([^)]*)\)", SRC)))) <= {"best"}
    assert SRC.count("keep()") == 1  # saving for offline, in features()


def test_the_menu_finds_words_in_any_alphabet(tmp_path):
    assert js(tmp_path, STAND_INS + menu_code() + """
const has=(t,q)=>hasAll(plain1(t),plain1(q).trim());
console.log(JSON.stringify([has('Food and drink lunch, coffee','LUN'),has('Τουαλέτες','τουαλετ'),has('Тоалетни','тоал'),has('Sun clock','lock'),has('Blue or green way down','green blue')]))""") == [
        True, True, True, False, True]


def test_every_order_of_the_list_is_one_word_of_the_address():
    table = re.search(r"^const MEASURES=\{\n(.*?)\};$", SRC, re.M | re.S)[1]
    orders = re.findall(r"^(\w+):\[", table, re.M)
    assert orders[0] == "high" and {"km", "long", "walk", "signed"} <= set(orders)  # read() looks for 'by' and one of these
    assert all(re.fullmatch("[a-z]+", k) for k in orders)


def js(tmp_path, code):
    node = shutil.which("node")
    if not node:
        pytest.skip("needs node")
    (tmp_path / "a.js").write_text(code)
    return json.loads(subprocess.run([node, tmp_path / "a.js"], check=True, capture_output=True, text=True).stdout)


def test_the_sun_button_goes_back_to_what_was_open(tmp_path):
    handler = re.search(r"^let sunless=null;\n.*?\}\};$", SRC, re.M | re.S)[0]
    assert js(tmp_path, """let S={key:'a',q:'steep',also:[]},snap=0,stowed=0;const B={},$=()=>B,phone=()=>1,asked=()=>S.q==='it'?S.from:S.q,log=[];
const ask=q=>{S.q=q;stowed=0;if(!snap)snap=1;if(q==='touring')S.touring=null},rise=n=>snap=n,stow=v=>stowed=v,pick=(i,also)=>{S[S.q]=i;S.also=also};
""" + handler + """
const tap=()=>{B.onclick();log.push([S.q,snap])};
tap();tap();S.q='touring';S.touring=4;tap();S.from='sun';S.q='it';tap();log.push(S.touring);S.q='sun';S.key='b';tap();console.log(JSON.stringify(log))""") == [
        ["sun", 1], ["steep", 0], ["sun", 1], ["touring", 0], 4, ["level", 0]]


@pytest.mark.parametrize("warm", (False, True))
def test_only_an_area_has_a_season_in_its_address(tmp_path, warm):
    parts = "\n".join(line(s) for s in ("const sifts=", "function read(", "const write="))
    assert js(tmp_path, f"const WARM={str(warm).lower()};" + """const HIKES=true,ALL={resorts:{zermatt:{summer:{}}},region:{lands:{},ranges:{}}},SLOPES={},MEASURES={high:1},Q={level:1,hike:1},phone=()=>1,spoken=x=>x==='en',within=()=>[],dahuToday=()=>'',opens=(k,s)=>s?'hike':'level',asked=()=>'level';
let S={all:0,summer:true,by:'high'},location={hash:''};
""" + parts + """
const at=h=>{location.hash=h;return !!read().summer},out=[at('#map-summer-en'),at('#map-winter-en'),at('#en'),at('#zermatt-summer-en'),at('#zermatt-winter-en')];
write(null,'en',2);out.push(location.hash);write('zermatt','en',0,!WARM,'');out.push(at('#'+location.hash));console.log(JSON.stringify(out))""") == [
        warm, warm, warm, True, False, "map-en", not warm]
