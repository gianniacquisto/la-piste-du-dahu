"""Finer ground for the map of all areas, in square tiles around the areas: docs/ground/<i>_<j>.js, and four times finer close to them docs/ground/n<i>_<j>.js, each loaded once a visitor zooms in near it.

Without it that map has one height every 8.5 km, which is a blur long before the pistes of an area fill the screen. The tiles lie on the same flat grid as the
map, and towards places without a tile their heights run over into those of the coarse map, so no edge shows.
"""
import numpy as np
from scipy.ndimage import map_coordinates
from .fetch import AROUND_ZOOM, DATA
from .resorts import RESORTS
from .terrain import Terrain

STEP, CELLS = 750, 136  # metres between heights, and squares along a side
SIZE = STEP * CELLS
NEAR, RIM = 45000, 14000  # metres around an area that have fine ground, and over which it runs into the coarse one
ZOOM = 7  # of the terrain it is read from
PARTS = 4  # tiles close to the areas are this many times smaller and finer, and lie in one of the others
CLOSE, CLOSE_RIM = 11000, 7000  # the same as NEAR and RIM for them, within the terrain that fetch.py keeps around every area


def cover(spots):
    """The tiles that come within NEAR of any of these places, in metres on the map."""
    out = set()
    for x, y in spots:
        a, b = ([int((v + d) // SIZE) for d in (-NEAR, NEAR)] for v in (x, y))
        out |= {(i, j) for i in range(a[0], a[1] + 1) for j in range(b[0], b[1] + 1)
                if np.hypot(max(i * SIZE - x, 0, x - (i + 1) * SIZE), max(j * SIZE - y, 0, y - (j + 1) * SIZE)) < NEAR}
    return sorted(out)


def middles(flat):
    """The middle of each area on the map."""
    return [flat((s + n) / 2, (w + e) / 2) for s, w, n, e in (v["bbox"] for v in RESORTS.values())]


def spots(flat):
    """Places all over each area, no more than about 1.5 km apart."""
    out = []
    for s, w, n, e in (v["bbox"] for v in RESORTS.values()):
        (x0, y0), (x1, y1) = flat(s, w), flat(n, e)
        m = int(max(abs(x1 - x0), abs(y1 - y0)) // 1500) + 2
        out += [flat(a, b) for a in np.linspace(s, n, m) for b in np.linspace(w, e, m)]
    return out


def close(places):
    """The small tiles within CLOSE of any of these places."""
    size, out = SIZE // PARTS, set()
    for x, y in places:
        a, b = ([int((v + d) // size) for d in (-CLOSE, CLOSE)] for v in (x, y))
        out |= {(i, j) for i in range(a[0], a[1] + 1) for j in range(b[0], b[1] + 1)
                if np.hypot(max(i * size - x, 0, x - (i + 1) * size), max(j * size - y, 0, y - (j + 1) * size)) < CLOSE}
    return sorted(out)


def points(i, j, step=STEP):
    """Where the heights of a tile are, row by row from the south, with one row more on every side to know the slope at the edge."""
    at = np.arange(-1, CELLS + 2) * step
    return np.meshgrid(i * step * CELLS + at, j * step * CELLS + at)


def box(i, j, unflat):
    """South, west, north and east of a tile, with a little room."""
    x, y = points(i, j)
    edge = [unflat(x[r, c], y[r, c]) for r in range(1, CELLS + 2, 8) for c in range(1, CELLS + 2, 8)]
    lat, lon = zip(*edge)
    return min(lat) - .02, min(lon) - .02, max(lat) + .02, max(lon) + .02


def sample(grid, t, x, y):
    return map_coordinates(grid, [(y - t["y"]) / t["step"], (x - t["x"]) / t["step"]], order=1, mode="nearest")


def pixels(x, y, unflat, zoom):
    lat, lon = (np.reshape(v, x.shape) for v in zip(*(unflat(*p) for p in zip(x.flat, y.flat))))
    n = 256 * 2 ** zoom
    return (lon + 180) / 360 * n - .5, (1 - np.arcsinh(np.tan(np.radians(lat))) / np.pi) / 2 * n - .5


def tile(i, j, tiles, coarse, off, unflat):
    """Heights in whole metres, -25 for sea. coarse: the heights of the whole map, off: metres outside the countries, both as the page has them."""
    x, y = points(i, j)
    b = box(i, j, unflat)
    ground = Terrain(b, ZOOM)
    px, py = pixels(x, y, unflat, ZOOM)
    px, py = px - ground.ox * 256, py - ground.oy * 256
    fine = map_coordinates(ground.z, [py, px], order=1, mode="nearest")
    far = np.full(x.shape, float(RIM))  # metres to the nearest place without a tile
    for a in (-1, 0, 1):
        for c in (-1, 0, 1):
            if (i + a, j + c) not in tiles:
                dx = np.maximum(np.maximum((i + a) * SIZE - x, x - (i + a + 1) * SIZE), 0)
                dy = np.maximum(np.maximum((j + c) * SIZE - y, y - (j + c + 1) * SIZE), 0)
                far = np.minimum(far, np.hypot(dx, dy))
    w = far / RIM
    rough, out = (sample(g["grid"], g, x, y) for g in (coarse, off))
    sea = (fine <= 1) & (out > -8500)
    z = np.where(sea, -25, np.maximum(fine, 2)) * w + rough * (1 - w)
    return np.rint(np.clip(z, -25, 5000)).astype(int)


def small(i, j, big, places, unflat):
    """Heights of a tile close to an area. big: those of the tile around it, which it runs into CLOSE from the areas."""
    step = STEP / PARTS
    x, y = points(i, j, step)
    d = np.full(x.shape, np.inf)
    west, east, south, north = x.min() - CLOSE, x.max() + CLOSE, y.min() - CLOSE, y.max() + CLOSE
    for a, b in places:
        if west < a < east and south < b < north:  # the others are too far away to count
            d = np.minimum(d, np.hypot(x - a, y - b))
    w = np.clip((CLOSE - d) / CLOSE_RIM, 0, 1)
    rough = sample(big, dict(x=i // PARTS * SIZE - STEP, y=j // PARTS * SIZE - STEP, step=STEP), x, y)
    px, py = pixels(x, y, unflat, AROUND_ZOOM)
    (ox, oy), (ex, ey) = ([int(f(v)) // 256 for v in (px, py)] for f in (np.min, np.max))
    z = np.full(((ey - oy + 1) * 256, (ex - ox + 1) * 256), np.nan)
    for a in range(ox, ex + 1):
        for b in range(oy, ey + 1):
            if (DATA / "tiles" / f"{AROUND_ZOOM}_{a}_{b}.png").exists():
                z[(b - oy) * 256:(b - oy + 1) * 256, (a - ox) * 256:(a - ox + 1) * 256] = Terrain.read(AROUND_ZOOM, a, b)
    at = lambda u, v: map_coordinates(z, [py - oy * 256 + v, px - ox * 256 + u], order=1, mode="nearest")
    fine = sum(at(u, v) for u in (-.4, .4) for v in (-.4, .4)) / 4
    w = np.where(np.isnan(fine), 0, w)
    fine = np.nan_to_num(fine)
    z = np.where((fine <= 1) & (rough <= 2), -25, np.maximum(fine, 2)) * w + rough * (1 - w)
    return np.rint(np.clip(z, -25, 5000)).astype(int)
