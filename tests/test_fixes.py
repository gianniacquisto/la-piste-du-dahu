"""The lists for mappers at docs/fix/, and the rules behind them."""
import re
from pathlib import Path
from skigraph.fixes import FIXES, bare, missing, uphill
from skigraph.pages import slug
from skigraph.resorts import RESORTS

DOCS = Path(__file__).resolve().parent.parent / "docs"
north = lambda lat, lon: (lat - 45) * 10000  # ground that rises to the north, 0.9 m each metre
run = lambda a, b, **tags: dict(pts=[(a, 6.0), (b, 6.0)], tags=tags)


def test_only_runs_that_clearly_climb_are_listed():
    climbs, both_ways, gentle, fine = run(45, 45.005), run(45, 45.005, oneway="no"), run(45, 45.001), run(45.005, 45)
    assert list(uphill([climbs, both_ways, gentle, fine], north)) == [(climbs, 50)]


def test_an_outline_is_listed_when_no_line_is_drawn_for_it():
    way = lambda i, pts, **tags: dict(id=i, nodes=[0, 1, 0] if pts[0] == pts[-1] else [0, 1], geometry=[dict(lat=a, lon=b) for a, b in pts], tags=tags)
    square = [(45, 6), (45.01, 6), (45.01, 6.01), (45, 6.01), (45, 6)]
    assert [x[:2] for x in bare([way(1, square, name="Aigle")], north)] == [(1, "Aigle")]
    for ways in ([way(1, square)], [way(1, square, name="Stade de slalom")], [way(1, square, name="Aigle"), way(2, [(45.002, 6.005), (45.008, 6.005)])],
                 [way(1, square, name="Aigle"), way(2, [(46, 7), (46.1, 7)], name="Aigle")]):
        assert not list(bare(ways, north))


def test_a_lift_mapped_under_another_name_is_not_missing():
    lift = dict(kind="unmapped", pts=[(45, 6.0), (45.002, 6.0)])
    assert list(missing([lift], [])) == [lift]
    assert not list(missing([lift], [[(45, 6.0001), (45.002, 6.0001)]]))
    assert list(missing([lift], [[(45, 6.0001), (45, 6.01)]])) == [lift]  # another lift that only starts beside it


def test_every_list_is_written_and_kept_from_search_engines():
    start = (DOCS / "fix" / "index.html").read_text()
    sitemap = (DOCS / "sitemap.xml").read_text()
    assert "/fix/" not in sitemap
    for k in FIXES:
        s = slug(RESORTS[k]["name"])
        t = (DOCS / "fix" / s / "index.html").read_text()
        assert f'href="{s}/"' in start and 'content="noindex"' in t
        total = int(re.search(rf'href="{s}/">[^<]+</a>: (\d+)', start)[1])
        assert total == t.count("<li>") > 0
        assert t.count(">leave a note</a>") == total
