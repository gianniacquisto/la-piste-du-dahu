"""Towns, villages and hamlets named on the map, beside the few in resorts.py that every view shows."""
import json, math, re
from .fetch import DATA, around, extent
from .latin import latin
from .peaks import standing

NEAR, BEYOND = 100, 50  # most names kept over the ski area itself, and in the valleys around it
SIZE = {"city": 3, "town": 2, "village": 1, "hamlet": 0}
HAMLET = 1 / 3  # a hamlet away from the pistes counts for this much of a village as far from anything larger
SLOPE_M = 400  # a hamlet this close to a piste or lift is one skiers pass, so it counts as a village
SAME_M, ALIKE_M = 400, 2500  # a name this close to one in resorts.py is the same place, further away if one name holds the other: Saint-Lary and Saint-Lary-Soulan


def title(t):
    """The first of several names, as on the road sign, without what OSM adds in brackets: 'Prali / Prâl', 'Fornex (Liddes)'."""
    return re.split(r" ?/ ?| - |;", re.sub(r"\s*\([^)]*\)", "", t["name"]))[0].strip()


def people(t):
    """OSM's population as a number, 0 where it is missing or not one."""
    n = re.sub(r"[\s.,']", "", t.get("population", ""))
    return int(n) if n.isdecimal() else 0


def alike(a, b):
    a, b = (" " + " ".join(re.findall(r"\w+", s.casefold())) + " " for s in (a, b))
    return a in b or b in a


def payload(key, xy, known=(), stops=()):
    """[x, y, name, 0 for a hamlet away from the pistes and 1 for the rest], first those that are far from any larger one.
    known: places already on the map, as [x, y, name]. stops: where pistes and lifts start, meet and end, as [x, y, ...]."""
    rows = [latin(r, r["at"][1]) for r in json.loads((DATA / "raw" / "villages" / f"{key}.json").read_text())]
    order = sorted(rows, key=lambda r: (SIZE[r["place"]], people(r), -r["id"]))
    rank = standing([{**r, "z": i} for i, r in enumerate(order)], around(key))
    big = {r["id"]: SIZE[r["place"]] > 0 or any(math.hypot(x - q[0], y - q[1]) < SLOPE_M for q in stops) for r in rows for x, y in [xy(*r["at"])]}
    s, w, n, e = extent(key)
    kept, room = [], {True: NEAR, False: BEYOND}
    for r in sorted(rows, key=lambda r: (-rank[r["id"]] * (1 if big[r["id"]] else HAMLET), r["id"])):
        x, y = xy(*r["at"])
        near = s <= r["at"][0] <= n and w <= r["at"][1] <= e
        name = title(r)
        if not room[near] or any((d := math.hypot(x - a, y - b)) < SAME_M or d < ALIKE_M and alike(name, m) for a, b, m in known) \
                or any(math.hypot(x - a, y - b) < (500 if m == name else 100) for a, b, m, _ in kept):  # some are mapped twice
            continue
        room[near] -= 1
        kept.append([x, y, name, int(big[r["id"]])])
    return kept
