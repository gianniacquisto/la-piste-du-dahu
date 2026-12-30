"""Elevation lookups from cached Terrarium tiles."""
import numpy as np
from PIL import Image
from .fetch import DATA, ZOOM, tile_xy


class Terrain:
    def __init__(self, bbox):
        s, w, n, e = bbox
        (x0, y0), (x1, y1) = tile_xy(n, w), tile_xy(s, e)
        self.ox, self.oy = int(x0), int(y0)
        rows = []
        for y in range(int(y0), int(y1) + 1):
            row = []
            for x in range(int(x0), int(x1) + 1):
                a = np.asarray(Image.open(DATA / "tiles" / f"{ZOOM}_{x}_{y}.png").convert("RGB")).astype(float)
                row.append(a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768)
            rows.append(np.hstack(row))
        self.z = np.vstack(rows)

    def px(self, lat, lon):
        x, y = tile_xy(lat, lon)
        return (x - self.ox) * 256 - .5, (y - self.oy) * 256 - .5

    def __call__(self, lat, lon):
        x, y = self.px(lat, lon)
        i, j = int(y), int(x)
        fy, fx = y - i, x - j
        q = self.z[i:i + 2, j:j + 2]
        return float((q[0, 0] * (1 - fx) + q[0, 1] * fx) * (1 - fy) + (q[1, 0] * (1 - fx) + q[1, 1] * fx) * fy)
