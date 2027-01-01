"""Checks on the villages named on the map."""
import math
import pytest
from skigraph.fetch import around, extent
from skigraph.resorts import RESORTS
from skigraph.villages import alike, payload, people, title


def test_population_is_read_or_zero():
    assert [people({"population": v}) for v in ("2152", "2 152", "1.256", "about 90", "")] == [2152, 2152, 1256, 0, 0] and people({}) == 0


def test_one_name_per_village():
    assert [title({"name": n}) for n in ("Prali / Prâl", "Bruneck - Brunico", "Fornex (Liddes)", "Saint-Lary-Soulan")] == ["Prali", "Bruneck", "Fornex", "Saint-Lary-Soulan"]


def test_two_names_for_one_place():
    assert alike("Saint-Lary", "Saint-Lary-Soulan") and alike("Luchon-Superbagnères", "Superbagnères")
    assert not alike("Oz", "Ozein") and not alike("Morillon", "Samoëns")


FEW = {"yllas": 8, "glencoe": 7, "hovden": 5}  # empty country


@pytest.mark.parametrize("key", RESORTS)
def test_every_map_names_its_villages(key):
    s, w, n, e = extent(key)
    lat0, lon0 = (s + n) / 2, (w + e) / 2
    kx = 111195 * math.cos(math.radians(lat0))
    xy = lambda lat, lon: [round((lon - lon0) * kx), round((lat - lat0) * 111195)]
    known = [[*xy(*p), name] for name, p in RESORTS[key].get("places", {}).items()]
    rows, b = payload(key, xy, known), around(key)
    assert len(rows) >= FEW.get(key, 10) and len({tuple(r[:2]) for r in rows}) == len(rows)
    for x, y, name, big in rows:
        assert name and "\ufffd" not in name and big in (0, 1)
        assert b[0] <= lat0 + y / 111195 <= b[2] and b[1] <= lon0 + x / kx <= b[3]
        assert all(math.hypot(x - a, y - c) >= 400 for a, c, _ in known)
