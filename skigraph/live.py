"""What is open today: which lift and piste of LiftRadar is which on our maps.

    python -m skigraph.live     # download the names again, into data/live.json

LiftRadar (https://liftradar.eu/api, CC BY 4.0) publishes the state of every lift and piste of many resorts, read from the
resorts' own reports three times a day. The page asks it directly, so no server is needed. It knows them by its own ids and
the resort's spelling, so the matching is done here, ahead of time, and written to docs/live/. Only names and heights are
kept in data/, never a state: that is only true for the day it was read.
"""
import difflib, json, math, re, sys, time, unicodedata, urllib.request
from collections import defaultdict
from .fetch import DATA

SITE = "https://liftradar.eu/"
CACHE = DATA / "live.json"
NEAR_M = 8000  # how far outside an area's junctions a resort's own point may lie; it is often a village in the valley
HEIGHT_M = 100  # how far the ends of a lift may differ in height and still be the same lift
ALIKE = .86  # how alike two spellings must be when they are not the same
SHARE = .2, .5  # a resort belongs to an area when this share of the lifts of either is found in the other: with its own point inside the area, or beside it
RANKS = {"easy": (1, 2), "intermediate": (2, 3), "difficult": (3, 4)}  # one step of tolerance: countries colour differently
SMALL = set("""telesiege telecabine teleski telepherique telemix funiculaire funitel tapis roulant sessellift sesselbahn seilbahn gondelbahn
 kabinenbahn umlaufbahn schlepplift skilift lift bahn express seggiovia cabinovia funivia sciovia telecombi tsd tsf tk tc tcd tph ts tm de du des la le les
 l d della del di piste pista chairlift gondola cable car platter drag magic carpet 2er 3er 4er 6er 8er 10er""".split())  # words that say what it is, not which one


def words(name):
    s = unicodedata.normalize("NFKD", name.lower().replace("ß", "ss")).encode("ascii", "ignore").decode()
    t = [{"st": "saint", "ste": "sainte"}.get(w, w) for w in re.findall(r"[a-z]+|\d+", s)]
    t[1:] = t[1:-1] + [{"i": "1", "ii": "2", "iii": "3", "iv": "4"}.get(w, w) for w in t[-1:] if len(t) > 1]
    return " ".join([w for w in t if w not in SMALL] or t)


def spellings(name):
    """The ways a name may be written: with or without its number on the map, the note in brackets that tells our lifts apart, and the German word for lift."""
    out = {name, re.sub(r"\s*\((?:upper|lower|middle|chair lift|platter|gondola|cable car|drag lift|t-bar|j-bar|rope tow|magic carpet|mixed lift|funicular)\)$", "", name)}
    bare = lambda s: re.sub(r"^\s*[A-Za-z]{0,2}\d+[A-Za-z]?\s*(?:[.•-]\s*)?(?=\S*[^\W\d_])", "", s)
    out |= {re.sub(r"(?<=\w{3}) [A-Z]\d+$", "", s) for s in out}
    out |= {b for b in map(bare, out) if len(re.findall(r"[^\W\d_]", b)) > 2}
    out = {words(s) for s in out}
    return {w for w in out | {re.sub(r"(?<=\w{4})(bahn|lift)$", "", w) for w in out} if len(w) > 1}


def pair(theirs, ours, same):
    """{index in theirs: names in ours}. same(i, names) tells whether what is known besides the name agrees, given True when the spelling is identical."""
    known = defaultdict(set)
    for o in ours:
        for s in spellings(o):
            known[s].add(o)
    out = {}
    for i, name in enumerate(theirs):
        forms = spellings(name)
        exact = {o for f in forms for o in known.get(f, ())}
        found = same(i, exact, True) if exact else []
        if not found:
            alike = max(((difflib.SequenceMatcher(None, f, k).ratio(), k, f) for f in forms if len(f) > 4 for k in known
                         if re.findall(r"\d+", k) == re.findall(r"\d+", f)), default=(0, "", ""))
            found = same(i, known[alike[1]], False) if alike[0] >= ALIKE else []
        if found:
            out[i] = sorted(found)
    return out


def ends(data, kind):
    """The lowest and highest point of each named lift or run, and its hardest colour."""
    out = {}
    for e in data["edges"]:
        if e["t"] == kind and e["n"]:
            z = data["nodes"][e["u"]][2], data["nodes"][e["v"]][2]
            lo, hi, r = out.get(e["n"], (9999, 0, 0))
            out[e["n"]] = min(lo, *z), max(hi, *z), max(r, e["r"])
    return out


def match(resort, lifts, runs):
    """Two dicts, {id: [their name, our names...]}, for the lifts and for the pistes. What cannot be told apart is left out, so it shows as unknown."""
    def lift(i, names, exact):
        lo, hi = resort["lifts"][i][2:]
        if lo is None or hi is None:
            return names if exact and len(names) == 1 else []
        near = lambda a, b: abs(a - lo) <= HEIGHT_M and abs(b - hi) <= HEIGHT_M
        one = [n for n in names if near(*lifts[n][:2])]
        parts = [n for n in names if re.search(r"\((upper|lower|middle)\)$", n)]  # one lift for them, its sections for us
        if len(parts) > 1 and near(min(lifts[n][0] for n in parts), max(lifts[n][1] for n in parts)):
            return parts
        return one if len(one) == 1 else []

    def run(i, names, exact):
        rank, lo, hi = resort["slopes"][i][2:]
        ok = [n for n in names if exact or runs[n][2] in RANKS.get(rank, (1, 2, 3, 4))]
        if lo is not None and hi is not None:
            ok = [n for n in ok if lo - HEIGHT_M <= runs[n][1] and runs[n][0] <= hi + HEIGHT_M]
        elif not exact:
            return []
        return ok if len(ok) == 1 else []

    def ids(kind, ours, same):
        them = resort[kind]
        return {them[i][0]: [them[i][1], *names] for i, names in pair([x[1] for x in them], ours, same).items()}
    return ids("lifts", lifts, lift), ids("slopes", runs, run)


def payload(data, catalogue=None):
    """What the page needs to read today's state of one area: [address, name, lifts, pistes] for each resort in it."""
    catalogue = json.loads(CACHE.read_text()) if catalogue is None else catalogue
    lat0, lon0 = data["at"]
    kx, ky = 111195 * math.cos(math.radians(lat0)), 111195
    xs, ys = zip(*(n[:2] for n in data["nodes"]))
    lifts, runs, out = ends(data, "lift"), ends(data, "run"), []
    for r in catalogue:
        x, y = (r["at"][1] - lon0) * kx, (r["at"][0] - lat0) * ky
        out_by = max(min(xs) - x, x - max(xs), min(ys) - y, y - max(ys))
        if out_by > NEAR_M:
            continue
        l, p = match(r, lifts, runs)
        if len(l) >= 5 or len(l) >= 2 and len(l) >= SHARE[out_by > 0] * min(len(r["lifts"]), len(lifts)):
            out.append([r["file"], r["name"], l, p])
    return out


def get(url):
    with urllib.request.urlopen(urllib.request.Request(SITE + url, headers={"User-Agent": "LaPisteDuDahu/1.0"}), timeout=60) as f:
        return json.load(f)


def catalogue(near, get=get):
    """Every resort for which near(lat, lon) holds and whose source lists its lifts, without their state."""
    out = []
    for r in get("json/index.json")["resorts"]:
        if not r.get("details") or not near(r["location"]["lat"], r["location"]["lon"]):
            continue
        d = get(r["details"])
        if d.get("lifts_from_map") or not d["lifts"]:  # then the state of a single lift is not known
            continue
        out.append(dict(file=r["details"], name=r["name"], at=[r["location"]["lat"], r["location"]["lon"]],
                        lifts=[[x["id"], x["name"], x["map_bottom_m"], x["map_top_m"]] for x in d["lifts"] if x["name"]],
                        slopes=[[x["id"], x["name"], x["difficulty"], x["map_bottom_m"], x["map_top_m"]] for x in d["slopes"] or [] if x["name"]]))
        time.sleep(.1)
    return out


if __name__ == "__main__":
    from .fetch import extent
    from .resorts import RESORTS
    boxes = [extent(k) for k in RESORTS]
    pad = NEAR_M / 111195
    got = catalogue(lambda lat, lon: any(s - pad < lat < n + pad and w - 1.5 * pad < lon < e + 1.5 * pad for s, w, n, e in boxes))
    CACHE.write_text("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in got) + "\n]\n")
    print(len(got), "resorts,", sum(len(r["lifts"]) for r in got), "lifts,", sum(len(r["slopes"]) for r in got), "pistes")
