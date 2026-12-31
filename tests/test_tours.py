"""Checks on the ski touring routes."""
import math
import pytest
from skigraph import tours
from skigraph.build import dist
from skigraph.resorts import RESORTS


def flat(key):
    return tours.payload(key, lambda lat, lon: [round(lon * 78000), round(lat * 111195)])


@pytest.fixture(scope="module")
def every():
    return {k: flat(k) for k in RESORTS}


def test_lines_join_parts_in_any_order_and_direction():
    a, b, c, d = (45, 6), (45, 6.01), (45, 6.02), (45.002, 6.01)
    main, fork = tours.lines([[c, b], [a, b], [b, d]])
    assert main in ([a, b, c], [c, b, a]) and set(fork) == {b, d}
    ring = tours.lines([[a, b], [b, d], [d, a]])
    assert len(ring) == 1 and ring[0][0] == ring[0][-1] and len(ring[0]) == 4


def test_slope_of_a_known_plane():
    z = lambda lat, lon: (lat - 45) * 111195 * math.tan(math.radians(35))
    assert tours.slope(z, 45.01, 6) == pytest.approx(35, abs=.01)


def test_routes_add_up(every):
    assert sum(map(bool, every.values())) >= 14
    for l in every.values():
        for t in l:
            ends = []
            for steep, f in t["segs"]:
                assert len(f) >= 6 and len(f) % 3 == 0
                ends.append((f[:3], [sum(f[i::3]) for i in range(3)]))
            assert all(a[1] == b[0] for a, b in zip(ends, ends[1:]))  # no gap between stretches
            assert abs(t["up"] - t["down"] - (ends[-1][1][2] - ends[0][0][2])) <= 2
            assert t["len"] >= tours.SHORT_M and 0 <= t["steep"] <= t["len"]
            assert t["name"] and (t["max"] >= tours.STEEP - 1 or not t["steep"])


def test_no_steep_ground_is_left_unmarked():
    for t in map(tours.measure, tours.found()):
        z = [tours.STEEP <= s for s in t["slopes"]]
        red = [i for x, a, b in t["runs"] if x for i in range(a, b + 1)]
        assert all(i in set(red) for i in range(1, len(z) - 1) if z[i] and z[i - 1] and z[i + 1])


def test_a_way_in_a_route_is_not_listed_twice(every):
    names = [t["name"] for t in every["piau"] if not t["fork"]]
    assert len(names) == len(set(names)) and "Soum des Salettes" in names


def test_climbs_point_uphill_unless_mapped_otherwise():
    for t in map(tours.measure, tours.found()):
        assert t["way"] or t["h"][-1] >= t["h"][0]


def test_camptocamp_routes_keep_their_credit_and_stay_moderate(every):
    for k in tours.CAMP_AREAS:
        l = every[k]
        assert l and len(l) <= tours.CAMP_MOST
        for t in l:
            assert t["camp"] and t["web"].startswith("https://www.camptocamp.org/routes/") and "1" <= t["rating"] <= tours.CAMP_RATING
    assert not any(t["camp"] for k, l in every.items() if k not in tours.CAMP_AREAS for t in l)
