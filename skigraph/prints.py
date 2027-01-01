"""The pistes and lifts of every area as a light sketch, for the map of all areas: docs/pistes.js, loaded once a visitor zooms in there.

An area is a list of six: the lines of each piste colour, 0 to 4, then the lifts. A line is [x, y, dx, dy, dx, dy, ...] in steps of STEP metres east and north of the base.
"""
import math

STEP = 30
OFF = 60  # metres a line may stray from the real one: about a pixel at the closest that map goes


def chains(edges):
    """Runs that follow on from each other, joined into fewer and longer lines."""
    out, by = [], {}
    for e in edges:
        by.setdefault(e["u"], []).append(e)
    enters, used = {e["v"] for e in edges}, set()
    for e in sorted(edges, key=lambda e: e["u"] in enters):  # the tops first
        line = []
        while e and id(e) not in used:
            used.add(id(e))
            line += e["p"][1:] if line else e["p"]
            e = next((x for x in by.get(e["v"], []) if id(x) not in used), None)
        if line:
            out.append(line)
    return out


def thin(p, off):
    """The fewest points of the line p that keep it within `off` metres (Ramer, Douglas and Peucker)."""
    keep, todo = {0, len(p) - 1}, [(0, len(p) - 1)]
    while todo:
        a, b = todo.pop()
        (x0, y0), (x1, y1) = p[a], p[b]
        dx, dy = x1 - x0, y1 - y0
        far, at = 0, None
        for i in range(a + 1, b):
            x, y = p[i][0] - x0, p[i][1] - y0
            t = max(0, min(1, (x * dx + y * dy) / ((dx * dx + dy * dy) or 1)))
            d = math.hypot(x - t * dx, y - t * dy)
            if d > far:
                far, at = d, i
        if far > off:
            keep.add(at)
            todo += [(a, at), (at, b)]
    return [p[i] for i in sorted(keep)]


def packed(p):
    q = [(round(x / STEP), round(y / STEP)) for x, y in p]
    return [*q[0], *(v for a, b in zip(q, q[1:]) if a != b for v in (b[0] - a[0], b[1] - a[1]))]


def sketch(data):
    """The lines of one area, from what its own file in docs/winter/ holds."""
    runs, lifts = ([e for e in data["edges"] if e["t"] == t] for t in ("run", "lift"))
    lines = [[packed(thin([q[:2] for q in p], OFF)) for p in chains([e for e in runs if e["r"] == r])] for r in range(5)]
    lines.append([packed([e["p"][0][:2], e["p"][-1][:2]]) for e in lifts])
    return [[l for l in some if len(l) > 2] for some in lines]
