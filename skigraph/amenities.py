"""Toilets, restaurants, bars and the shops skiers need, by the pistes and in the villages at the foot of the lifts."""
import json, math, re
from .fetch import DATA, SCHOOL_NAME
from .latin import latin

TOILETS, RESTAURANT, CAFE, FAST_FOOD, HUT, BAR, RENTAL, SPORTS, GROCERY, FOOD, BAKERY, PHARMACY, SCHOOL = range(13)  # the template knows them by these numbers
KIND = {"toilets": TOILETS, "restaurant": RESTAURANT, "cafe": CAFE, "fast_food": FAST_FOOD, "bar": BAR, "pub": BAR, "biergarten": BAR, "pharmacy": PHARMACY, "ski_rental": RENTAL, "ski_school": SCHOOL}
SHOP = {"ski_rental": RENTAL, "ski": SPORTS, "sports": SPORTS, "supermarket": GROCERY, "convenience": GROCERY, "grocery": GROCERY, "general": GROCERY, "greengrocer": FOOD, "deli": FOOD,
        "cheese": FOOD, "butcher": FOOD, "farm": FOOD, "dairy": FOOD, "bakery": BAKERY, "pastry": BAKERY}
# Sports shops in resorts mostly rent skis, and few say so on the map. These chains all do
RENTS = re.compile(r"skiset|intersport|sport ?2000|ski ?republic|skimium|netski|pr[eé]cision ski|rent|location|verleih|noleggi|alquiler|lloguer", re.I)
TEACHES = re.compile(SCHOOL_NAME, re.I)
NO_SCHOOL = re.compile(r"^(dae|aed)\b|haltestelle|\bensa\b", re.I)  # a defibrillator, a bus stop and the training centre for guides, by their names
# What a place cooks, as OpenStreetMap writes it. The template has the words for each
CUISINES = set("""regional local french italian swiss austrian german bavarian spanish international mediterranean asian chinese japanese thai indian mexican american turkish greek pizza pasta burger
    sandwich savoyard savoyarde alpine fondue raclette cheese crepe steak_house grill barbecue kebab coffee_shop cake pastry ice_cream tapas seafood fish sushi bistro breakfast friture sausage soup
    salad fine_dining gourmet""".split())
PISTE_M = 120  # this close to a piste or a lift station counts as by the pistes
WALK_M = 1000  # farther than this from any piste or station it is of no use on a ski day
SAME_M = 80  # the same name twice within this distance is one place mapped as a point and as a building
SHUT = {"no", "private", "permit", "employees", "residents"}


def kind_of(t):
    """The number of its kind, or None if it is of no use here."""
    if t.get("tourism") == "alpine_hut":
        return HUT
    if t.get("amenity") in KIND:
        return KIND[t["amenity"]]
    if "ski_school" in (t.get("leisure"), t.get("education"), t.get("shop"), t.get("office")) or TEACHES.search(t.get("name", "")) and not NO_SCHOOL.search(t["name"]):
        return SCHOOL
    said = ";".join(t.get(k, "") for k in ("rental", "ski_rental", "ski:rental", "service:ski:rental"))
    if t.get("shop") in ("ski", "ski_rental", "rental", "sports", "outdoor"):
        skis = re.search(r"\bski", t.get("rental", "")) or any(t.get(k) in ("yes", "only") for k in ("ski_rental", "ski:rental", "service:ski:rental"))
        if skis or "no" not in said.split(";") and t["shop"] in ("ski", "sports") and ("yes" in said.split(";") or RENTS.search(t.get("name", "") + " " + t.get("brand", ""))):
            return RENTAL
    return SHOP.get(t.get("shop"))


def perks(t, kind):
    """What else is worth knowing of a place, by the short names the template has words for."""
    rents = kind == SCHOOL and (t.get("shop") in ("rental", "ski_rental") or any(re.search(r"\bski|yes", t.get(k, "")) for k in ("rental", "ski_rental", "ski:rental")))
    yes, eats = lambda *k: any(t.get(x) in ("yes", "only") for x in k), kind in (RESTAURANT, CAFE, FAST_FOOD, HUT, BAR)
    cards = [t[k] for k in ("payment:cards", "payment:credit_cards") if k in t]
    return [k for k, v in dict(
        fee=kind == TOILETS and yes("fee"), free=kind == TOILETS and t.get("fee") == "no", own=t.get("access") == "customers",
        out=eats and t.get("outdoor_seating", "no") != "no", veg=eats and yes("diet:vegetarian"), vgn=eats and yes("diet:vegan"), gf=eats and yes("diet:gluten_free"), away=eats and yes("takeaway"),
        brew=eats and yes("microbrewery"), live=eats and yes("live_music"), must=eats and t.get("reservation") == "required", book=eats and t.get("reservation") in ("yes", "recommended"),
        hire=rents, fix=kind in (RENTAL, SPORTS) and yes("ski:repair", "service:ski:repair"), loo=kind != TOILETS and yes("toilets"), baby=yes("changing_table"), wc=yes("wheelchair"),
        card="yes" in cards, cash=bool(cards) and set(cards) == {"no"}, wifi=eats and t.get("internet_access") in ("wlan", "yes")).items() if v]


def web(t, *keys):
    u = next((t[k] for k in keys or ("website", "contact:website") if t.get(k)), "").split(";")[0].strip()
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
    m: menu, c: what it cooks, f: what else is worth knowing (perks). runs: the pistes as lists of [x, y]. stops: the lift stations as [x, y, ...]."""
    rows = json.loads((DATA / "raw" / "amenities" / f"{key}.json").read_text())
    lines = [((min(q[0] for q in p), min(q[1] for q in p), max(q[0] for q in p), max(q[1] for q in p)), p) for p in runs if len(p) > 1]
    kept = []
    for t in rows:
        t = latin(t, t["at"][1])
        kind = kind_of(t)
        name = re.sub(r"\s+", " ", t.get("name") or t.get("brand", "")).strip()
        if kind is None or t.get("access") in SHUT or hours(t) in ("off", "closed"):
            continue
        name = "" if kind == TOILETS else name  # theirs only say toilets, in some language
        x, y = xy(*t["at"])
        far = off_piste(x, y, lines, stops)
        if far > WALK_M or any(math.hypot(x - q[0], y - q[1]) < (SAME_M if name else 15) and name == q[3] and (name or kind == q[2]) for q in kept):
            continue
        cooks = [c for c in dict.fromkeys(re.split(r"\s*[;,]\s*", t.get("cuisine", "").lower())) if c in CUISINES][:4]
        more = dict(h=hours(t), p=phone(t), w=web(t), m=web(t, "website:menu"), c=cooks, f=perks(t, kind))
        kept.append([x, y, kind, name, int(far <= PISTE_M), {k: v for k, v in more.items() if v}])
    return sorted(kept, key=lambda r: (-r[4], r[2], r[3], r[0], r[1]))
