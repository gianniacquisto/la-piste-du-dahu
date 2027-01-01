"""Terrain for the areas where the AWS tiles are wrong: in Sweden and Finland they measure from another zero, 17 to 35 m off, and have a bad patch at Åre.

    python -m skigraph.copernicus     # writes over the tiles of those areas in data/tiles/. Needs rasterio, which nothing else does

Copernicus DEM GLO-30, 30 m between heights: © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA; all rights reserved.
"""
import math
import numpy as np
from PIL import Image
from .fetch import AROUND_ZOOM, DATA, around, tile_xy, zoom_at
from .trails_fetch import area

AREAS = ("are", "salen", "klappen", "vemdalen", "levi", "yllas", "ruka")
URL = "/vsicurl/https://copernicus-dem-30m.s3.amazonaws.com/{0}/{0}.tif"
PAD = .01


def degree(lat, lon):
    return f"Copernicus_DSM_COG_10_{'N' if lat >= 0 else 'S'}{abs(lat):02d}_00_{'E' if lon >= 0 else 'W'}{abs(lon):03d}_00_DEM"


def heights(lat, lon, cache={}):
    """Heights at arrays of coordinates, from the files of one square degree each."""
    import rasterio
    out = np.zeros(lat.shape)
    for a, o in {(math.floor(a), math.floor(o)) for a, o in zip(lat.flat, lon.flat)}:
        if (a, o) not in cache:
            with rasterio.open(URL.format(degree(a, o))) as d:
                cache[a, o] = d.read(1), d.transform
        z, t = cache[a, o]
        here = (np.floor(lat) == a) & (np.floor(lon) == o)
        x = np.clip((lon[here] - t.c) / t.a - .5, 0, z.shape[1] - 1.001)
        y = np.clip((lat[here] - t.f) / t.e - .5, 0, z.shape[0] - 1.001)
        i, j = y.astype(int), x.astype(int)
        fy, fx = y - i, x - j
        out[here] = (z[i, j] * (1 - fx) + z[i, j + 1] * fx) * (1 - fy) + (z[i + 1, j] * (1 - fx) + z[i + 1, j + 1] * fx) * fy
    return out


def tile(zoom, x, y):
    n = 2 ** zoom
    px = (np.arange(256) + .5) / 256
    lon = (x + px) / n * 360 - 180
    lat = np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * (y + px) / n))))
    v = np.round((heights(*np.meshgrid(lat, lon, indexing="ij")) + 32768) * 4).astype(int)  # to a quarter of a metre, like the others
    Image.fromarray(np.dstack([v >> 10, v >> 2 & 255, (v & 3) << 6 | 32]).astype("uint8")).save(DATA / "tiles" / f"{zoom}_{x}_{y}.png", optimize=True)


if __name__ == "__main__":
    todo = set()
    for k in AREAS:
        for (s, w, n, e), zoom in ((area(k), zoom_at(area(k))), (around(k), AROUND_ZOOM)):
            (x0, y0), (x1, y1) = tile_xy(n + PAD, w - PAD, zoom), tile_xy(s - PAD, e + PAD, zoom)
            todo |= {(zoom, x, y) for x in range(int(x0), int(x1) + 1) for y in range(int(y0), int(y1) + 1)}
    for i, t in enumerate(sorted(todo), 1):
        tile(*t)
    print(len(todo), "tiles")
