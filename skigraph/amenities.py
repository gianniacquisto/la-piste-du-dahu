"""Toilets, restaurants and bars, by the pistes and in the villages at the foot of the lifts."""
import json, math, re
from .fetch import DATA
from .latin import latin

TOILETS, RESTAURANT, CAFE, FAST_FOOD, HUT, BAR = range(6)  # the template knows them by these numbers
KIND = {"toilets": TOILETS, "restaurant": RESTAURANT, "cafe": CAFE, "fast_food": FAST_FOOD, "bar": BAR, "pub": BAR, "biergarten": BAR}
PISTE_M = 120  # this close to a piste or a lift station counts as by the pistes
WALK_M = 1000  # farther than this from any piste or station it is of no use on a ski day
SAME_M = 80  # the same name twice within this distance is one place mapped as a point and as a building
SHUT = {"no", "private", "permit", "employees", "residents"}


def web(t):
    u = (t.get("website") or t.get("contact:website") or "").split(";")[0].strip()
    u = u if re.match(r"https?://", u) else "https://" + u if re.fullmatch(r"[\w.-]+\.[a-z]{2,}(/\S*)?", u) else ""
    return u if not re.search(r"[\s\"'<>]", u) else ""


def phone(t):
    n = re.split(r"[;,/]", t.get("phone") or t.get("contact:phone") or "")[0].strip()
    return n if re.fullmatch(r"\+[\d\s().-]{7,24}", n) else ""  # only complete numbers, which can be dialled from any country


def hours(t):
    h = t.get("opening_hours", "").strip()
    return h if len(h) <= 90 and '"' not in h else ""


def off_piste(x, y, lines, stops):
    """Metres to the nearest piste or lift station."""
    best = min((math.hypot(x - a, y - b) for a, b, *_ in stops), default=math.inf)
    for (x0, y0, x1, y1), p in lines:
        if x < x0 - best or x > x1 + best or y < y0 - best or y > y1 + best:
            continue
        for (a, b), (c, d) in zip(p, p[1:]):
            u, v = c - a, d - b
            s = max(0, min(1, ((x - a) * u + (y - b) * v) / (u * u + v * v or 1)))
            best = min(best, math.hypot(a + s * u - x, b + s * v - y))
    return best


def payload(key, xy, runs, stops):
    """[x, y, kind, name, 1 by the pistes or 0, more], where more holds what the map knows of h: hours, p: phone, w: website,
    wc: step-free, fee: to pay, own: for customers only. runs: the pistes as lists of [x, y]. stops: the lift stations as [x, y, ...]."""
    rows = json.loads((DATA / "raw" / "amenities" / f"{key}.json").read_text())
    lines = [((min(q[0] for q in p), min(q[1] for q in p), max(q[0] for q in p), max(q[1] for q in p)), p) for p in runs if len(p) > 1]
    kept = []
    for t in rows:
        t = latin(t, t["at"][1])
        kind = HUT if t.get("tourism") == "alpine_hut" else KIND.get(t.get("amenity"))
        name = re.sub(r"\s+", " ", t.get("name", "")).strip()
        if kind is None or t.get("access") in SHUT or hours(t) in ("off", "closed"):
            continue
        name = "" if kind == TOILETS else name  # theirs only say toilets, in some language
        x, y = xy(*t["at"])
        far = off_piste(x, y, lines, stops)
        if far > WALK_M or any(math.hypot(x - q[0], y - q[1]) < (SAME_M if name else 15) and name == q[3] and (name or kind == q[2]) for q in kept):
            continue
        more = dict(h=hours(t), p=phone(t), w=web(t), wc=int(t.get("wheelchair") == "yes"), fee=int(kind == TOILETS and t.get("fee") == "yes"), own=int(t.get("access") == "customers"))
        kept.append([x, y, kind, name, int(far <= PISTE_M), {k: v for k, v in more.items() if v}])
    return sorted(kept, key=lambda r: (-r[4], r[2], r[3], r[0], r[1]))
