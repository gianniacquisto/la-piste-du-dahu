"""Finer ground for the map of all areas: every area has it, tiles meet, and they run into the coarse heights where no tile follows."""
import numpy as np
from skigraph import ground
from skigraph.export import flat, unflat


def plain(z):
    return dict(x=-5e6, y=-5e6, step=1e6, grid=np.full((11, 11), float(z)))


def test_tiles():
    middles = ground.middles(flat)
    tiles = set(ground.cover(middles))
    assert all((int(x // ground.SIZE), int(y // ground.SIZE)) in tiles for x, y in middles)
    a = next((i, j) for i, j in sorted(tiles) if (i + 1, j) in tiles and (i - 1, j) not in tiles)
    left, right = (ground.tile(a[0] + d, a[1], tiles, plain(1234), plain(-4e4), unflat) for d in (0, 1))
    assert left.shape == (ground.CELLS + 3,) * 2
    assert (left[:, -2] == right[:, 1]).all()
    assert (left[:, 1] == 1234).all() and left.std() > 50


def test_small_tiles():
    places = ground.spots(flat)
    small = ground.close(places)
    big = set(ground.cover(ground.middles(flat)))
    assert sum((i // ground.PARTS, j // ground.PARTS) in big for i, j in small) > .98 * len(small)
    x, y = places[0]
    size = ground.SIZE // ground.PARTS
    i, j = int(x // size), int(y // size)
    z = ground.small(i, j, np.full((ground.CELLS + 3,) * 2, 1234.), places, unflat)
    a, b = ground.points(i, j, ground.STEP / ground.PARTS)
    from skigraph.terrain import Terrain
    k = np.unravel_index(np.hypot(a - x, b - y).argmin(), a.shape)
    lat, lon = unflat(a[k], b[k])
    assert abs(z[k] - Terrain((lat, lon, lat + .001, lon + .001), 10)(lat, lon)) < 60  # the real height close to an area
    far = ground.small(i + 400, j, np.full((ground.CELLS + 3,) * 2, 1234.), places[:1], unflat)
    assert (far == 1234).all()  # and that of the large tile further away
