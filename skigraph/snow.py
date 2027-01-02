"""The snow forecast of every area in one small file, for the map of all areas.

    python -m skigraph.snow out.json     # asks Open-Meteo about the places in docs/tops.json

Open-Meteo is free up to 10,000 calls a day and counts each place as a call, so 50 visitors who each asked for every area would use up the day.
.github/workflows/snow.yml therefore asks four times a day for everybody and puts the file on the branch `snow`, from where the page reads it.
That job fetches only this file and docs/tops.json, so nothing here may need another module of skigraph or an installed package.
"""
import json, math, sys, time, urllib.error, urllib.request
from pathlib import Path

API = "https://api.open-meteo.com/v1/forecast"
TOPS = Path(__file__).resolve().parent.parent / "docs" / "tops.json"
AT_ONCE = 50  # places in one request
PAST, AHEAD = 2, 10  # days: on a Sunday the weekend began two days ago, and from noon the next one ends in seven
WAITS = 30, 90, 240  # seconds before each new try


def top(data):
    """The highest lift station of an area as [lat, lon, height], the same place as heights() in the template."""
    lat, lon = data["at"]
    x, y, z, *_ = max((n for n in data["nodes"] if n[4]), key=lambda n: n[2])
    return [round(lat + y / 111195, 3), round(lon + x / (111195 * math.cos(math.radians(lat))), 3), z]


def address(places):
    at = "&".join(f"{k}={','.join(str(p[i]) for p in places)}" for i, k in enumerate(("latitude", "longitude", "elevation")))
    return f"{API}?{at}&hourly=snowfall&timezone=Europe/Paris&past_days={PAST}&forecast_days={AHEAD}"


def daily(hourly):
    """{day: cm}. Snow given for an hour fell in the hour before it, so a day runs from 01:00 to 00:00, as in forecast() in the template. Days with a gap are left out."""
    days = {}
    for i in range(0, len(hourly["time"]) - 24, 24):
        fell = hourly["snowfall"][i + 1:i + 25]
        if None not in fell:
            days[hourly["time"][i][:10]] = round(sum(fell), 1)
    return days


def table(tops, answers, now):
    """What the page reads: when it was made, in ms, the days, and the cm on each of them by area, null where unknown."""
    by = {k: daily(a["hourly"]) for k, a in zip(tops, answers, strict=True)}
    days = sorted({d for v in by.values() for d in v})
    return dict(t=round(now * 1000), days=days, snow={k: [v.get(d) for d in days] for k, v in by.items()})


def ask(url):
    for wait in (*WAITS, None):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                got = json.load(r)
            return got if isinstance(got, list) else [got]
        except (urllib.error.URLError, TimeoutError, ValueError) as e:
            why = e.read().decode(errors="replace")[:200] if isinstance(e, urllib.error.HTTPError) else ""
            print(type(e).__name__, e, why, file=sys.stderr)
            if wait is None:
                raise
            time.sleep(wait)


if __name__ == "__main__":
    tops = json.loads(TOPS.read_text())
    places = list(tops.values())
    answers = [a for i in range(0, len(places), AT_ONCE) for a in ask(address(places[i:i + AT_ONCE]))]
    out = table(tops, answers, time.time())
    if not out["days"]:
        sys.exit("no forecast in the answer")
    Path(sys.argv[1]).write_text(json.dumps(out, separators=(",", ":")) + "\n")
    print(len(tops), "areas,", len(out["days"]), "days")
