"""The weather of an area, worked out in the page from Open-Meteo's hourly series."""
import json, re, shutil, subprocess
from datetime import datetime, timedelta
import pytest
from skigraph.export import APP


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_forecast(tmp_path):
    src = re.search(r"/\* Weather \*/(.*?)/\* Words \*/", (APP / "template.html").read_text(), re.S)[1]
    n, start = 240, datetime(2026, 12, 28)
    hourly = dict(time=[(start + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(n)],
                  temperature_2m=[i % 24 - 10 for i in range(n)], apparent_temperature=[-20] * n, weather_code=[73] * n,
                  snowfall=[1.4] * n, precipitation=[3] * n, wind_gusts_10m=[i % 24 for i in range(n)], freezing_level_height=[None] * n)
    resort = dict(at=[45, 6], base=0, nodes=[[0, 0, 1500, "Base", 1], [0, 111195, 2600, "Top", 1], [0, 0, 2700, "Bend", 0]])
    js = tmp_path / "w.js"
    js.write_text(src + f"""
const h={json.dumps(hourly)},t=Date.parse('2026-12-31T17:56:00Z');
console.log(JSON.stringify({{f:forecast({{hourly:h}},t),late:forecast({{hourly:h}},t+30*864e5),at:heights({json.dumps(resort)}),url:askSky(heights({json.dumps(resort)})),north:forecast({{hourly:h,timezone:'Europe/Helsinki'}},t).hour,ask:askSky(heights({json.dumps(resort)}),'Europe/Helsinki')}}))""")
    got = json.loads(subprocess.run(["node", str(js)], capture_output=True, text=True, check=True).stdout)
    f = got["f"]
    assert f["hour"] == 18 and f["temp"] == 8 and f["zero"] is None  # 17:56 in London is 18:56 in the Alps
    assert f["past"] == pytest.approx(72 * 1.4) and f["day"] == pytest.approx(24 * 1.4) and f["three"] == pytest.approx(72 * 1.4)
    assert [x["hour"] for x in f["next"]] == [18, 21, 0, 3, 6, 9, 12, 15]
    assert f["next"][0]["snow"] == pytest.approx(4.2) and f["next"][0]["rain"] == pytest.approx(3)  # 1.4 cm is 2 of the 3 mm
    assert [d["date"] for d in f["days"]][::6] == ["2026-12-31", "2027-01-06"] and f["days"][0]["gust"] == 17  # by day, not at night
    assert got["late"] is None  # a forecast that no longer covers this hour is not shown
    assert got["at"] == [[46, 6, 2600, "Top"], [45, 6, 1500, "Base"]]
    assert "elevation=2600,1500&" in got["url"] and "timezone=Europe/Paris&" in got["url"]
    assert got["north"] == 19 and "timezone=Europe/Helsinki&" in got["ask"]  # in Finland it is an hour later
