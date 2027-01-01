"""Lines for pistes that OpenStreetMap has only as outlines, for the areas in resorts.py with `outlines`.

Elsewhere such outlines are left out, because the same piste is drawn as a line too. Where it is, but only the outline
has the name, the line takes it. Where there is no line, one is drawn from the top of the outline to its bottom, keeping
to the middle, and carried on to the pistes it touches.
"""
import math
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra

STEP_M = 4      # between the points the middle is looked for on
IN = .6         # a line with this share of its points inside an outline is that piste
TOUCH_M = 25    # outlines this close to the end of a line lead on from it
RISE_M = 5      # as far as a piste may seem to climb on the way to the next one: the terrain is no more exact than that
END_M = 2       # the line starts and ends at the widest place within this height of the highest and the lowest point
SIMPLE_M = 3


def middle(ring, z):
    """The way from the highest to the lowest point of an outline, as (lat, lon), that stays as far from its sides as it can."""
    lat0, lon0 = ring[0]
    ky = 111195
    kx = ky * math.cos(math.radians(lat0))
    xy = [((b - lon0) * kx, (a - lat0) * ky) for a, b in ring]
    x0, y0 = min(x for x, _ in xy) - 2 * STEP_M, min(y for _, y in xy) - 2 * STEP_M
    w, h = (int((max(p[i] for p in xy) - o) / STEP_M) + 3 for i, o in ((0, x0), (1, y0)))
    img = Image.new("1", (w, h))
    ImageDraw.Draw(img).polygon([((x - x0) / STEP_M, (y - y0) / STEP_M) for x, y in xy], fill=1, outline=1)  # the edge counts, so narrow parts stay whole
    room = distance_transform_edt(np.asarray(img))
    js, is_ = np.nonzero(room)
    at = -np.ones((h, w), int)
    at[js, is_] = range(len(js))
    rows, cols, cost = [], [], []
    for dj, di in ((0, 1), (1, 0), (1, 1), (1, -1)):
        a, b = at[:h - dj, max(0, -di):w - max(0, di)], at[dj:, max(0, di):w - max(0, -di)]
        ok = (a >= 0) & (b >= 0)
        a, b = a[ok], b[ok]
        rows.append(a), cols.append(b), cost.append(math.hypot(dj, di) * (1 / room[js[a], is_[a]] + 1 / room[js[b], is_[b]]))
    G = coo_matrix((np.concatenate(cost), (np.concatenate(rows), np.concatenate(cols))), shape=(len(js),) * 2).tocsr()
    place = lambda n: (lat0 + (y0 + js[n] * STEP_M) / ky, lon0 + (x0 + is_[n] * STEP_M) / kx)
    high = np.array([z(*place(n)) for n in range(len(js))])
    space = room[js, is_]
    top = int(np.where(high >= high.max() - END_M, space, 0).argmax())
    far, back = dijkstra(G, directed=False, indices=top, return_predecessors=True)
    low = np.where(np.isfinite(far), high, np.inf)
    n = int(np.where(low <= low.min() + END_M, space, 0).argmax())
    path = [n]
    while path[-1] != top:
        path.append(int(back[path[-1]]))
    return [place(n) for n in path[::-1]]


def add(runs, rings, z):
    """Name the runs (as in build.load) after the outlines around them, and add one for each outline without a run."""
    from .build import dist, inside, project
    from .trails import simplify
    bare = []
    for o in rings:
        has = [r for r in runs if sum(inside(p, o["pts"]) for p in r["pts"]) > IN * len(r["pts"])]
        for r in has:
            r["name"] = r["name"] or o["name"]
        if not has:
            bare.append(o)
    new = []
    for o in bare:
        pts = middle(o["pts"], z)
        k = 111195 * math.cos(math.radians(pts[0][0]))
        line = simplify([(a * 111195, b * k, 0) for a, b in pts], SIMPLE_M)
        new.append({**o, "ring": o["pts"], "pts": [(a / 111195, b / k) for a, b, _ in line]})
    gap = lambda p, ring: 0 if inside(p, ring) else min(project(p, a, b)[0] for a, b in zip(ring, ring[1:]))
    made = -10 ** 12  # ids of our own, apart from those of build.snap_stations
    for r in new:
        r["nodes"] = [made - i for i in range(len(r["pts"]))]
        made -= len(r["pts"])
    for r in new:
        for end in (0, -1):
            p = r["pts"][end]
            best = None
            for o in new:
                if o is r or gap(p, o["ring"]) > TOUCH_M:
                    continue
                d, q, i = min((*project(p, a, b), i) for i, (a, b) in enumerate(zip(o["pts"], o["pts"][1:])))
                rise = z(*p) - z(*q) if end == 0 else z(*q) - z(*p)
                if rise <= RISE_M and (not best or d < best[0]):
                    best = d, q, i, o
            if best and best[0] > 1:
                _, q, i, o = best
                near = next((j for j in (i, i + 1) if dist(q, o["pts"][j]) < 2), None)
                if near is None:
                    near = i + 1
                    o["nodes"].insert(near, made)
                    o["pts"].insert(near, q)
                    made -= 1
                at = 0 if end == 0 else len(r["pts"])
                if o["nodes"][near] not in r["nodes"]:
                    r["nodes"].insert(at, o["nodes"][near])
                    r["pts"].insert(at, o["pts"][near])
    for r in new:
        del r["ring"]
    return runs + new
