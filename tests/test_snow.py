"""The coming snow: the file the scheduled job makes, and what the page reads in it."""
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
def test_week(tmp_path):
    src = re.search(r"/\* Weather \*/(.*?)/\* Words \*/", TEMPLATE, re.S)[1]
    js = tmp_path / "s.js"
    js.write_text(src + """
const at=(made,now,n=9)=>{const d=Array.from({length:n},(_,i)=>new Date(Date.parse(made)+i*864e5).toISOString().slice(0,10)),l=week(d,Date.parse(now));return l&&[l.length,d[l[0]],d[l[6]]]};
console.log(JSON.stringify({
  day:at('2027-01-02','2027-01-02T10:00Z'),night:at('2027-01-02','2027-01-02T23:30Z'),clocks:at('2027-03-27','2027-03-27T10:00Z'),
  short:at('2027-01-02','2027-01-05T10:00Z'),gone:at('2026-12-01','2027-01-06T10:00Z'),
  cm:fallen({snow:{a:[0,4.2,4.2,1.1],b:[0,1,null,2],c:[9,0,.2,.2]}},[1,2,3]),steps:[0,1,9,10,19,20,40,90].map(snowStep)}))""")
    got = json.loads(subprocess.run(["node", str(js)], capture_output=True, text=True, check=True).stdout)
    assert got["day"] == [7, "2027-01-02", "2027-01-08"]
    assert got["night"] == [7, "2027-01-03", "2027-01-09"]  # 23:30 in London is the next day in the Alps
    assert got["clocks"] == [7, "2027-03-27", "2027-04-02"]  # the clocks change on the 28th
    assert got["short"] is None and got["gone"] is None  # not all seven days are in the file
    assert got["cm"] == dict(a=10, c=0)  # whole cm, and nothing for an area with a day missing
    assert got["steps"] == [0, 1, 1, 2, 2, 3, 4, 4]


def test_colours():
    steps = len(re.search(r"STEPS=\[(.*?)\]", TEMPLATE)[1].split(","))
    assert [len(x.split(",")) for x in re.findall(r"snow:\[('.*?)\]", TEMPLATE)] == [steps + 1] * 2
