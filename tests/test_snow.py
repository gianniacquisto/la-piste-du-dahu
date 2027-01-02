"""The weekend's snow: the file the scheduled job makes, and what the page reads in it."""
import json, re, shutil, subprocess
from datetime import datetime, timedelta
import pytest
from skigraph import snow
from skigraph.export import APP, DOCS, read
from skigraph.resorts import RESORTS

AREAS = [k for k in RESORTS if not RESORTS[k].get("wider")]
TEMPLATE = (APP / "template.html").read_text()


def hours(start, days, cm):
    """Open-Meteo's answer for one place, with cm(i) of snow in the hour before hour i."""
    return dict(hourly=dict(time=[(start + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(days * 24)], snowfall=[cm(i) for i in range(days * 24)]))


def test_places():
    tops = json.loads((DOCS / "tops.json").read_text())
    assert list(tops) == AREAS and len(tops) == 217
    assert tops["piau"] == snow.top(read("piau"))
    url = snow.address(list(tops.values())[:2])
    assert url.count(",") == 3 and "hourly=snowfall&" in url


def test_days():
    a = hours(datetime(2027, 1, 1), 3, lambda i: 1 if i in (24, 25) else 0)  # the hour that ends at midnight belongs to the day before
    b = hours(datetime(2027, 1, 1), 3, lambda i: None if i == 30 else .5)
    got = snow.table(["a", "b"], [a, b], 1000)
    assert got == dict(t=1000000, days=["2027-01-01", "2027-01-02"], snow=dict(a=[1, 1], b=[12, None]))
    with pytest.raises(ValueError):
        snow.table(["a", "b"], [a], 0)  # an answer is missing


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_weekend(tmp_path):
    src = re.search(r"/\* Weather \*/(.*?)/\* Words \*/", TEMPLATE, re.S)[1]
    js = tmp_path / "s.js"
    js.write_text(src + """
const from=d=>Array.from({length:12},(_,i)=>new Date(Date.parse(d)+i*864e5).toISOString().slice(0,10));
const at=(made,now)=>{const d=from(made),l=weekend(d,Date.parse(now));return l&&[d[l[0]],d[l[2]]]};
console.log(JSON.stringify({
  wed:at('2027-01-04','2027-01-06T10:00Z'),fri:at('2026-12-30','2027-01-01T10:00Z'),sat:at('2026-12-31','2027-01-02T10:00Z'),
  sun:at('2027-01-01','2027-01-03T10:59Z'),noon:at('2027-01-01','2027-01-03T11:00Z'),summer:at('2027-03-26','2027-03-28T10:00Z'),gone:at('2026-12-01','2027-01-06T10:00Z'),
  cm:fallen({snow:{a:[0,4.2,4.2,1.1],b:[0,1,null,2],c:[9,0,.2,.2]}},[1,2,3]),steps:[0,1,9,10,19,20,40,90].map(snowStep)}))""")
    got = json.loads(subprocess.run(["node", str(js)], capture_output=True, text=True, check=True).stdout)
    first, second = ["2027-01-01", "2027-01-03"], ["2027-01-08", "2027-01-10"]
    assert got["wed"] == second and got["fri"] == got["sat"] == got["sun"] == first
    assert got["noon"] == second  # 11:00 in London is noon in the Alps
    assert got["summer"] == ["2027-04-02", "2027-04-04"]  # 12:00 on the Sunday the clocks change
    assert got["gone"] is None
    assert got["cm"] == dict(a=10, c=0)  # whole cm, and nothing for an area with a day missing
    assert got["steps"] == [0, 1, 1, 2, 2, 3, 4, 4]


def test_colours():
    steps = len(re.search(r"STEPS=\[(.*?)\]", TEMPLATE)[1].split(","))
    assert [len(x.split(",")) for x in re.findall(r"snow:\[('.*?)\]", TEMPLATE)] == [steps + 1] * 2
