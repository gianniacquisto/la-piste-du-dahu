"""Checks on the country and mountain range of each area, by which the map of all areas can be narrowed."""
import json
import pytest
from skigraph import places
from skigraph.export import outside, read
from skigraph.fetch import DATA
from skigraph.resorts import RESORTS

NAMES = {"bosnia": "Bosnia and Herzegovina", "scotland": "United Kingdom", "serbia": "Republic of Serbia"}
KM = 1 / 111.195


@pytest.fixture(scope="module")
def borders():
    return json.loads((DATA / "raw" / "countries.json").read_text())


@pytest.mark.parametrize("key", RESORTS)
def test_every_area_is_in_its_country_and_range(key, borders):
    lat, lon = read(key)["at"]
    lands, ranges = places.lands(key), places.ranges(key)
    grid = dict(x=lon - 25 * .02, y=lat - 25 * .02, step=.02, w=51, h=51)  # the borders are rough, hence the margin
    near = [k for k in lands if outside(grid, [[(x, y) for y, x in r] for r in borders[NAMES.get(k, places.COUNTRIES[k][0])]])[25, 25] < 6 * KM]
    assert near, (key, lands)
    alps = 43.9 < lat < 48 and 5.4 < lon < 16 and not (lon < 8.5 and lat > 47.6) and not (lon < 6.5 and lat > 46.6) and not (lon > 8.5 and lat < 44.3)
    assert ("alps" in ranges) == alps
    assert ("pyrenees" in ranges) == (42 < lat < 43.3 and lon < 3)


def test_words_in_the_address_mean_one_thing():
    words = [*places.COUNTRIES, *places.RANGES, *RESORTS, "en", "fr", "map", "list", "lab", "stats", "summer", "winter"]
    assert len(words) == len(set(words)) and not any("-" in w for w in words)
