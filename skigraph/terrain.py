"""Elevation lookups from cached Terrarium tiles."""
import numpy as np
from PIL import Image
from .fetch import DATA, tile_xy, zoom_at


class Terrain:
    def __init__(self, bbox, zoom=None):
        self.zoom = zoom = zoom or zoom_at(bbox)
        s, w, n, e = bbox
        (x0, y0), (x1, y1) = tile_xy(n, w, zoom), tile_xy(s, e, zoom)
        self.ox, self.oy = int(x0), int(y0)
        rows = []
        for y in range(int(y0), int(y1) + 1):
            row = []
            for x in range(int(x0), int(x1) + 1):
                row.append(self.read(zoom, x, y))
            rows.append(np.hstack(row))
        self.z = np.vstack(rows)

    @staticmethod
    def read(zoom, x, y):
        a = np.asarray(Image.open(DATA / "tiles" / f"{zoom}_{x}_{y}.png").convert("RGB")).astype(float)
        return a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768

    def px(self, lat, lon):
        x, y = tile_xy(lat, lon, self.zoom)
        return (x - self.ox) * 256 - .5, (y - self.oy) * 256 - .5

    def __call__(self, lat, lon):
        x, y = self.px(lat, lon)
        i, j = int(y), int(x)
        if i < 0 or j < 0:
            raise IndexError("outside these tiles")
        fy, fx, q = y - i, x - j, self.z.item  # asked for a million times per area: one number at a time is the fastest way
        return (q(i, j) * (1 - fx) + q(i, j + 1) * fx) * (1 - fy) + (q(i + 1, j) * (1 - fx) + q(i + 1, j + 1) * fx) * fy
