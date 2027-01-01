"""Checks on the summits named on the map."""
import math
import pytest
from skigraph.fetch import around, extent
from skigraph.peaks import metres, payload, standing, title
from skigraph.resorts import RESORTS


def test_one_name_per_summit():
    assert title({"name": "Pic de Maupas / Pico de Maupás"}) == "Pic de Maupas"
    assert title({"name": "Arriouère / Ibonet", "name:fr": "Pic d'Arriouère"}) == "Pic d'Arriouère"
    assert title({"name": "Pico de Aneto", "name:fr": "Pic d'Aneto"}) == "Pico de Aneto"
    assert title({"name": "pic de la Ludette"}) == "Pic de la Ludette"
    assert title({"name": "Roc-Marie-Mary"}) == "Roc-Marie-Mary"


def test_heights_are_read_or_left_out():
    assert [metres(x) for x in ("2877", "2876.6", "2 877", "3143 m", "1\u202f92£8", "", None)] == [2877, 2877, None, 3143, None, None, None]


def test_a_summit_stands_out_by_its_distance_to_higher_ground():
    at = lambda north: [45 + north / 111195, 6]
    rows = [dict(id=1, z=3000, at=at(0)), dict(id=2, z=2900, at=at(500)), dict(id=3, z=2000, at=at(4000), wikipedia="fr:X")]
    rank = standing(rows, (44.9, 5.9, 45.1, 6.1))
    assert rank[1] == pytest.approx(.1 * 111195 * math.cos(math.radians(45)), rel=.01)  # none higher: as far as the edge
    assert rank[2] == pytest.approx(500, abs=1) and rank[3] == pytest.approx(7000, abs=1)


# Fells far apart, and the volcanoes of the Sancy
FEW = {"hemsedal": 39, "geilo": 30, "kvitfjell": 24, "are": 28, "idre": 36, "levi": 16, "ruka": 10, "superbesse": 34, "hovden": 31}


@pytest.mark.parametrize("key", RESORTS)
def test_every_map_names_its_mountains(key):
    s, w, n, e = extent(key)
    lat0, lon0 = (s + n) / 2, (w + e) / 2
    kx = 111195 * math.cos(math.radians(lat0))
    peaks = payload(key, lambda lat, lon: [round((lon - lon0) * kx), round((lat - lat0) * 111195)])
    assert len(peaks) >= FEW.get(key, 40) and len({tuple(p[:2]) for p in peaks}) == len(peaks)
    b = around(key)
    for x, y, z, name in peaks:
        assert name and (z == 0 or 100 < z < 4900)
        assert b[0] <= lat0 + y / 111195 <= b[2] and b[1] <= lon0 + x / kx <= b[3]


def test_a_height_mistyped_in_openstreetmap_is_left_out():
    """Cap de Pène Rouye, 1300 m up, is given as 135 m."""
    assert [p[2] for p in payload("luzardiden", lambda lat, lon: [lat * 1e5, lon * 1e5]) if p[3] == "Cap de Pène Rouye"] in ([], [0])
