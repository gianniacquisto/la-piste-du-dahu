"""Checks on the lines drawn through pistes that are only mapped as outlines."""
import pytest
from skigraph.analyze import base_of, km, loop_runs, runs
from skigraph.build import build, dist, inside, load, length
from skigraph.outlines import add, middle
from skigraph.resorts import RESORTS

M = 1 / 111195  # a metre in degrees of latitude; near the equator also of longitude
DOWN = lambda lat, lon: 1000 + lat / M  # a slope that falls to the south
box = lambda s, w, n, e: [(s * M, w * M), (s * M, e * M), (n * M, e * M), (n * M, w * M), (s * M, w * M)]


def ring(i, name, *at):
    return dict(id=i, name=name, kind="easy", tags={}, pts=box(*at), nodes=[i * 10 + j for j in range(4)] + [i * 10])


def test_the_line_runs_from_top_to_bottom_in_the_middle():
    line = middle(box(0, 0, 400, 60), DOWN)
    assert line[0][0] > 390 * M and line[-1][0] < 10 * M
    assert all(20 * M < lon < 40 * M for lat, lon in line if 50 * M < lat < 350 * M)


def test_lines_go_on_to_the_outline_they_touch():
    a, b = add([], [ring(1, "Upper", 400, 0, 800, 60), ring(2, "Lower", 0, -300, 400, 100)], DOWN)
    assert a["nodes"][-1] in b["nodes"] and len(a["nodes"]) == len(a["pts"]) and len(b["nodes"]) == len(b["pts"])


def test_an_outline_with_a_line_only_gives_its_name():
    line = dict(id=5, name=None, kind="easy", tags={}, pts=[(390 * M, 30 * M), (10 * M, 30 * M)], nodes=[1, 2])
    named = dict(line, id=6, name="Own name")
    out = add([line, named], [ring(1, "Glas Maol", 0, 0, 400, 60)], DOWN)
    assert [r["name"] for r in out] == ["Glas Maol", "Own name"]


@pytest.mark.parametrize("key", [k for k, r in RESORTS.items() if r.get("outlines")])
def test_every_outline_is_on_the_map(key):
    made, *_ = load(key)
    G = build(key)
    assert km(G, loop_runs(G, base_of(G))) > .95 * sum(length(r["pts"]) for r in made) / 1000 * .95
    assert sum(G.edges[e]["length"] for e in runs(G) if G.edges[e]["name"]) > .5 * 1000 * km(G, runs(G))
