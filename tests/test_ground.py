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
