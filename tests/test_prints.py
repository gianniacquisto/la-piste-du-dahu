"""The sketches of the pistes on the map of all areas."""
import json
from skigraph.export import DOCS, read
from skigraph.prints import OFF, STEP, sketch, thin
from skigraph.resorts import RESORTS


def test_thin_keeps_the_ends_and_the_corners():
    assert thin([(0, 0), (500, OFF - 1), (1000, 0)], OFF) == [(0, 0), (1000, 0)]
    assert thin([(0, 0), (500, OFF + 1), (1000, 0)], OFF) == [(0, 0), (500, OFF + 1), (1000, 0)]


def test_every_area_is_sketched_where_it_lies():
    """docs/pistes.js is up to date, and the box of each sketch is that of the pistes and lifts."""
    text = (DOCS / "pistes.js").read_text()
    found = json.loads(text[len("skiPistes("):-2])
    assert set(found) == {k for k, v in RESORTS.items() if not v.get("wider")}
    for k, rows in found.items():
        data = read(k)
        assert rows == sketch(data), k
        for i in (0, 1):
            at = [v * STEP for row in rows for l in row for v in (sum(l[i:n + 1:2]) for n in range(i, len(l), 2))]
            real = [p[i] for e in data["edges"] if e["t"] != "walk" for p in e["p"]]
            assert abs(min(at) - min(real)) < 2 * OFF and abs(max(at) - max(real)) < 2 * OFF, k
