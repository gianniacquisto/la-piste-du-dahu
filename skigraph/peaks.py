"""Named summits for the map, the ones that stand out first."""
import json, math, re
from .fetch import AROUND_ZOOM, DATA, around, extent
from .latin import latin
from .terrain import Terrain

NEAR, BEYOND = 200, 80  # most summits kept over the ski area itself, and in the mountains around it

SLIP = 450  # metres: a height further than this from the terrain is a typing error in OSM. The coarse terrain cuts sharp needles by up to 440


def title(t):
    """One name where a border summit carries two: 'Pic de Maupas / Pico de Maupás'. French is used there, and the local name everywhere else."""
    both = re.split(r" ?/ ?| - ", t["name"])
    n = (len(both) > 1 and t.get("name:fr") or both[0]).strip()
    return n[:1].upper() + n[1:]


def metres(ele):
    """OSM's height as a whole number, or None where it is missing or not one."""
    m = re.fullmatch(r"(\d{3,4})([.,]\d+)?( ?m)?", (ele or "").strip())
    return round(float(m[1] + (m[2] or "").replace(",", "."))) if m else None


def standing(rows, box):
    """How far each summit is from the next higher one, in metres: what makes it stand out, whatever its height.
    Nothing is known past the box, so its edge counts as higher ground. Summits with a Wikipedia article count double."""
    s, w, n, e = box
    ky, kx = 111195, 111195 * math.cos(math.radians((s + n) / 2))
    out, higher = {}, []
    for r in sorted(rows, key=lambda r: (-r["z"], r["id"])):
        lat, lon = r["at"]
        edge = min((lat - s) * ky, (n - lat) * ky, (lon - w) * kx, (e - lon) * kx)
        d = min([edge] + [math.hypot((lat - a) * ky, (lon - b) * kx) for a, b in higher])
        out[r["id"]] = d * (2 if "wikipedia" in r else 1)
        higher.append(r["at"])
    return out


def payload(key, xy):
    """[x, y, height or 0, name], the ones that stand out most first."""
    box = around(key)
    ground = Terrain([v + d for v, d in zip(box, (-.01, -.01, .01, .01))], AROUND_ZOOM)
    rows = [{**latin(r, r["at"][1]), "ele": metres(r.get("ele"))} for r in json.loads((DATA / "raw" / "peaks" / f"{key}.json").read_text())]
    for r in rows:
        r["z"] = ground(*r["at"])
        if r["ele"] and abs(r["ele"] - r["z"]) > SLIP:
            r["ele"] = None
        r["z"] = r["ele"] or r["z"]
    rank = standing(rows, box)
    s, w, n, e = extent(key)
    kept, names, room = [], {}, {True: NEAR, False: BEYOND}
    for r in sorted(rows, key=lambda r: (-rank[r["id"]], r["id"])):
        x, y = xy(*r["at"])
        near = s <= r["at"][0] <= n and w <= r["at"][1] <= e
        name = title(r)
        if not room[near] or any(math.hypot(x - a, y - b) < 500 for a, b in names.get(name, ())):  # some are mapped twice
            continue
        room[near] -= 1
        names.setdefault(name, []).append((x, y))
        kept.append([x, y, r["ele"] or 0, name])
    return kept
