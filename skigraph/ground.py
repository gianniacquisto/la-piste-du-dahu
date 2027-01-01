"""Finer ground for the map of all areas, in square tiles around the areas: docs/ground/<i>_<j>.js, each loaded once a visitor zooms in near it.

Without it that map has one height every 8.5 km, which is a blur long before the pistes of an area fill the screen. The tiles lie on the same flat grid as the
map, and towards places without a tile their heights run over into those of the coarse map, so no edge shows.
"""
import numpy as np
from scipy.ndimage import map_coordinates
from .resorts import RESORTS
from .terrain import Terrain

STEP, CELLS = 750, 136  # metres between heights, and squares along a side
SIZE = STEP * CELLS
NEAR, RIM = 45000, 14000  # metres around an area that have fine ground, and over which it runs into the coarse one
ZOOM = 7  # of the terrain it is read from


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


def points(i, j):
    """Where the heights of a tile are, row by row from the south, with one row more on every side to know the slope at the edge."""
    at = np.arange(-1, CELLS + 2) * STEP
    return np.meshgrid(i * SIZE + at, j * SIZE + at)


def box(i, j, unflat):
    """South, west, north and east of a tile, with a little room."""
    x, y = points(i, j)
    edge = [unflat(x[r, c], y[r, c]) for r in range(1, CELLS + 2, 8) for c in range(1, CELLS + 2, 8)]
    lat, lon = zip(*edge)
    return min(lat) - .02, min(lon) - .02, max(lat) + .02, max(lon) + .02


def sample(grid, t, x, y):
    return map_coordinates(grid, [(y - t["y"]) / t["step"], (x - t["x"]) / t["step"]], order=1, mode="nearest")


def tile(i, j, tiles, coarse, off, unflat):
    """Heights in whole metres, -25 for sea. coarse: the heights of the whole map, off: metres outside the countries, both as the page has them."""
    x, y = points(i, j)
    b = box(i, j, unflat)
    ground = Terrain(b, ZOOM)
    lat, lon = (np.reshape(v, x.shape) for v in zip(*(unflat(*p) for p in zip(x.flat, y.flat))))
    n = 256 * 2 ** ZOOM
    px = (lon + 180) / 360 * n - ground.ox * 256 - .5
    py = (1 - np.arcsinh(np.tan(np.radians(lat))) / np.pi) / 2 * n - ground.oy * 256 - .5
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
