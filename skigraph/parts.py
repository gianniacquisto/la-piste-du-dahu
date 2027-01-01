"""Pages for well-known resorts inside a linked area, such as Val Thorens in Les 3 Vallées, as people search for the village and not for the area.

Each lists only the pistes that lead down to that village and the lifts that start there, so no two pages of an area hold the same runs.
"""
import heapq, json, math
from .pages import JUMP, LANGS, ONE, RANKING, credits, esc, facts, fold, km, lift_name, lifts, listed, metres, num, page, percent, picture, pistes, say, slug

# In each area: the name of the page, then the villages on the map it covers (`places` in resorts.py). Times to other resorts start at the first
PARTS = {
    "troisvallees": {"Courchevel": ("Courchevel", "La Tania"), "Méribel": ("Méribel", "Mottaret"), "Les Menuires – Saint-Martin": ("Les Menuires", "Saint-Martin"), "Val Thorens": ("Val Thorens", "Orelle")},
    "paradiski": {"La Plagne": ("La Plagne", "Champagny", "Montalbert", "Montchavin"), "Les Arcs – Peisey-Vallandry": ("Arc 1800", "Arc 2000", "Villaroger", "Peisey-Vallandry")},
    "tignesvaldisere": {"Tignes": ("Tignes", "Val Claret", "Les Brévières"), "Val d’Isère": ("Val d'Isère", "La Daille", "Le Fornet")},
    "portesdusoleil": {"Morzine": ("Morzine",), "Les Gets": ("Les Gets",), "Châtel": ("Châtel",), "Champéry – Les Crosets": ("Les Crosets", "Champéry", "Champoussin")},
    "grandmassif": {"Flaine": ("Flaine",), "Les Carroz": ("Les Carroz",), "Samoëns – Morillon": ("Samoëns", "Morillon")},
    "evasionmontblanc": {"Combloux – La Giettaz": ("Combloux", "La Giettaz"), "Saint-Gervais – Saint-Nicolas": ("Saint-Gervais", "Saint-Nicolas")},
    "espacediamant": {"Les Saisies": ("Les Saisies", "Hauteluce"), "Notre-Dame-de-Bellecombe – Flumet": ("Notre-Dame-de-Bellecombe", "Flumet"), "Crest-Voland": ("Crest-Voland",), "Praz-sur-Arly": ("Praz-sur-Arly",)},
    "sybelles": {"La Toussuire": ("La Toussuire", "Les Bottières"), "Le Corbier": ("Le Corbier",), "Saint-Sorlin-d’Arves": ("Saint-Sorlin", "Saint-Jean-d'Arves")},
    "alpedhuez": {"Vaujany – Oz-en-Oisans": ("Oz", "Vaujany"), "Auris-en-Oisans": ("Auris",)},
    "grandtourmalet": {"La Mongie": ("La Mongie",), "Barèges": ("Barèges", "Tournaboup")},
    "grandvalira": {"Pas de la Casa": ("Pas de la Casa",), "Soldeu – El Tarter": ("Soldeu", "el Tarter", "Canillo")},
    "vialattea": {"Sestriere": ("Sestriere",), "Sauze d’Oulx": ("Sauze d'Oulx",)},
    "zermatt": {"Breuil-Cervinia – Valtournenche": ("Breuil-Cervinia", "Valtournenche")},
    "verbier": {"Nendaz – Veysonnaz": ("Haute Nendaz", "Veysonnaz")},
    "sellaronda": {"Val Gardena – Gröden": ("Selva di Val Gardena", "Ortisei"), "Alta Badia": ("Corvara", "St. Kassian"), "Arabba – Marmolada": ("Arabba",), "Canazei – Val di Fassa": ("Canazei",)},
    "arlberg": {"Lech – Zürs": ("Lech", "Zürs"), "Warth – Schröcken": ("Warth", "Schröcken")},
    "saalbach": {"Leogang": ("Leogang",), "Fieberbrunn": ("Fieberbrunn",)},
    "skiwelt": {"Ellmau": ("Ellmau",), "Söll": ("Söll",), "Westendorf": ("Westendorf",)},
}
AROUND = 700  # metres from a village within which a run ends in it
RIDE = 6  # a lift counts this many times its time when looking for the village a run leads to, so that skiing down wins


def homes(d):
    """The village each point of the map leads down to, as its place in d["places"]: the one reached first, mostly on skis."""
    N, back = d["nodes"], [[] for _ in d["nodes"]]
    for e in d["edges"]:
        back[e["v"]].append((e["u"], e["s"] * (RIDE if e["t"] == "lift" else 1)))
    queue, own = [], {}
    for i, p in enumerate(d["places"]):
        far = [math.dist(n[:2], p[:2]) for n in N]
        queue += [(m / 1.2, n, i) for n, m in enumerate(far) if m < AROUND or m == min(far)]
    heapq.heapify(queue)
    while queue:
        cost, n, i = heapq.heappop(queue)
        if n not in own:
            own[n] = i
            for u, s in back[n]:
                if u not in own:
                    heapq.heappush(queue, (cost + s, u, i))
    return own


def split(key, d):
    """The data of each page of an area, holding only its own edges."""
    own, out = homes(d), {}
    at = {p[2]: i for i, p in enumerate(d["places"])}
    for name, towns in PARTS[key].items():
        mine = {at[x] for x in towns}
        keep = {i for i, e in enumerate(d["edges"]) if own.get(e["u"] if e["t"] == "lift" and e["drop"] < 0 else e["v"]) in mine}  # a lift belongs to where it starts
        out[name] = dict(edges=[d["edges"][i] for i in sorted(keep)], nodes=d["nodes"], town=d["places"][at[towns[0]]], towns=towns,
                         peak=[r for r in d["peak"] if r["most"] <= JUMP * r["percent"] and sum(i in keep for i in r["edges"]) * 2 > len(r["edges"])])
    return out


def times(d, a, level):
    """Seconds from a to everywhere on runs up to this colour, and the edge that led there. The same sums as times() in the template."""
    ways = [[] for _ in d["nodes"]]
    for i, e in enumerate(d["edges"]):
        if e["t"] != "run" or e["r"] <= level:
            ways[e["u"]].append(i)
    best, via, queue = {a: 0}, {}, [(0, a)]
    while queue:
        t, n = heapq.heappop(queue)
        if t == best[n]:
            for i in ways[n]:
                v, s = d["edges"][i]["v"], t + d["edges"][i]["s"]
                if s < best.get(v, math.inf):
                    best[v], via[v] = s, i
                    heapq.heappush(queue, (s, v))
    return best, via


def journeys(d, parts):
    """From each page's village to the others: {from: {to: (seconds, lifts taken, easiest colour that gets there)}}."""
    N, E = d["nodes"], d["edges"]
    starts = {e["u"] for e in E if e["t"] == "lift" and e["drop"] < 0}
    at = {name: min((n for n in starts if N[n][4]), key=lambda n: math.dist(N[n][:2], p["town"][:2])) for name, p in parts.items()}
    out = {}
    for a, n in at.items():
        by = {level: times(d, n, level) for level in (1, 2, 3, 4)}
        out[a] = {}
        for b, m in at.items():
            best, via = by[4]
            if b != a and m in best:
                took, x = [], m
                while x != n:
                    took.append(via[x])
                    x = E[via[x]]["u"]
                out[a][b] = (best[m], len({E[i]["n"] for i in took if E[i]["t"] == "lift"}), next(c for c in (1, 2, 3, 4) if m in by[c][0]))
    return out


def minutes(s, l):
    m = round(s / 300) * 5
    return f"{m}\u00a0min" if m < 60 else f"{m // 60}\u00a0h" + (f"\u00a0{m % 60:02d}" if m % 60 else "")


def resort(key, l, name, p, d, trips, site, brand):
    t, E = say(l), p["edges"]
    P, L, area = pistes(p), lifts(p), d["name"]
    runs = [e for e in E if e["t"] == "run"]
    total = sum(e["len"] for e in runs)
    by = [sum(e["len"] for e in runs if e["r"] == r) for r in range(5)]
    z = [d["nodes"][e[k]][2] for e in E for k in "uv"]
    app = lambda q="winter": f"../../#{'-'.join(x for x in (key, q, l) if x)}"
    n = len(P)
    title = t("{a} ski map in 3D: {n} pistes, {m} lifts", "Plan des pistes {a} en 3D : {n} pistes, {m} remontées", a=name, n=n, m=len(L))
    if len(title) > 65:
        title = title.rsplit(",", 1)[0]
    about = t("3D ski map of {a} in {w}: {x} of runs and {m} lifts on its own slopes, {lo} to {hi}, each piste with its length and drop, and ski times to the neighbouring resorts.",
              "Plan des pistes de la station {a} ({w}) en 3D : {x} de pistes et {m} remontées sur son secteur, de {lo} à {hi}, la longueur et le dénivelé de chaque piste et les temps à ski vers les stations voisines.",
              a=name, w=area, x=km(total, l), m=len(L), lo=metres(min(z), l), hi=metres(max(z), l))
    longest, high = max(P, key=lambda r: r["len"]), max(P, key=lambda r: r["top"])
    parent = f'<a href="../{slug(area)}/">{esc(area)}</a>'
    others = [x for x in p["towns"] if fold(x).removeprefix("haute ") not in fold(name.replace("’", "'"))]
    out = [f'<h1>{t("{a} ski map", "Plan des pistes {a}", a=esc(name))}</h1>',
           f'<p>{t("The pistes and lifts of {a}, which is part of {w}.", "Les pistes et les remontées de {a}, une station du domaine {w}.", a=esc(name), w=parent)}'
           + (" " + t("This page also covers {x}.", "Cette page couvre aussi {x}.", x=esc(", ".join(others))) if others else "") + "</p>",
           picture(f"{key}-{slug(name)}", l, name, app()),
           facts([(t("of runs here", "de pistes ici"), km(total, l)), (t("lifts from here", "remontées d’ici"), len(L)), (t("highest point", "point culminant"), metres(max(z), l)), (t("lowest point", "point le plus bas"), metres(min(z), l))]),
           f'<p class="note">{t("Counted here: the pistes that lead down to this resort first, and the lifts that start there. On a shared ridge, a piste can therefore be on the page of the neighbour. All of {w} has {x} of runs. Measured on OpenStreetMap, so it can differ from the official figures.", "Comptées ici : les pistes qui ramènent d’abord à cette station et les remontées qui en partent. Sur une crête partagée, une piste peut donc figurer sur la page de la voisine. Le domaine {w} entier compte {x} de pistes. Mesuré sur OpenStreetMap : ces chiffres peuvent différer des chiffres officiels.", w=parent, x=km(d["total"] * 1000, l))}</p>']
    known = [(t("Easy skiing", "Ski facile"), t("{x} of green and blue runs, {y} of what is here.", "{x} de pistes vertes et bleues, soit {y} du secteur.", x=km(by[1] + by[2], l), y=percent(100 * (by[1] + by[2]) / total, l))),
             (t("Longest piste", "Plus longue piste"), t("{a} ({c}): {x} with its variants, and {y} of drop.", "{a} ({c}) : {x} avec ses variantes, pour {y} de dénivelé.", a=esc(longest["name"]), c=t(*ONE[longest["level"]]), x=km(longest["len"], l), y=metres(longest["fall"], l))),
             (t("Highest start", "Départ le plus haut"), t("{a} ({c}) starts at {x}.", "{a} ({c}) part à {x}.", a=esc(high["name"]), c=t(*ONE[high["level"]]), x=metres(high["top"], l)))]
    if p["peak"]:
        r = p["peak"][0]
        known.append((t("Steepest piste", "Piste la plus raide"), t("{a} ({c}), with about {x} over its steepest 100 m.", "{a} ({c}), environ {x} sur ses 100 m les plus raides.", a=esc(r["run"]), c=t(*ONE[r["level"]]), x=percent(r["most"], l))))
    out.append(f'<h2>{t("The slopes of {a}", "Le secteur de {a}", a=esc(name))}</h2><ul class="known">' + "".join(f"<li><strong>{a}</strong><span>{b}</span></li>" for a, b in known) + "</ul>")
    if trips:
        cell = lambda q: f'<i class="dot c{q}"></i> {t(*ONE[q])}'
        out.append(f'<h2>{t("On skis to the next resorts", "À ski vers les stations voisines")}</h2><div class="trips">'
                   + "".join(f'<p><a href="../{slug(b)}/"><strong>{esc(b)}</strong></a><br>{t("About {x} with {n} lifts. Easiest way: {c}.", "Environ {x} avec {n} remontées. Chemin le plus facile : {c}.", x=minutes(s, l), n=m, c=cell(c))}</p>' if m != 1 else
                             f'<p><a href="../{slug(b)}/"><strong>{esc(b)}</strong></a><br>{t("About {x} with one lift. Easiest way: {c}.", "Environ {x} avec une remontée. Chemin le plus facile : {c}.", x=minutes(s, l), c=cell(c))}</p>' for b, (s, m, c) in sorted(trips.items(), key=lambda q: q[1]))
                   + f'</div><p class="note">{t("The fastest way without queues or breaks, one way. The easiest way can take longer; its colour is the hardest one on it.", "Le chemin le plus rapide, sans attente ni pause, pour un aller. Le plus facile peut être plus long ; sa couleur est la plus difficile rencontrée.")} <a href="{app("route")}">{t("Plan your own way on the map", "Tracer votre itinéraire sur la carte")}</a>.</p>')
    out += listed(l, P, L)
    out.append(f'<p><a href="../{slug(area)}/">{t("Ski map of all of {w}", "Plan des pistes de tout le domaine {w}", w=esc(area))}</a></p><p><a href="../{RANKING[l]}/">{t("Ski area rankings", "Classements des stations")}</a></p>{credits(l)}')
    at = lambda q: f"{q}/{slug(name)}/"
    return page(site, l, {q: at(q) for q in LANGS}, title, about, "\n".join(out), f"img/{key}-{slug(name)}.jpg",
                [(brand, ""), (t("Ski maps", "Plans des pistes"), f"{l}/"), (area, f"{l}/{slug(area)}/"), (name, at(l))])


def write(docs, site, brand, all_, read):
    """Every such page in every language. Returns their addresses for the sitemap."""
    urls = []
    for key in PARTS:
        d = read(key)
        parts = split(key, d)
        trips = journeys(d, parts)
        for name, p in parts.items():
            for l in LANGS:
                home = docs / l / slug(name)
                home.mkdir(parents=True)
                (home / "index.html").write_text(resort(key, l, name, p, d, trips[name], site, brand))
                urls.append(f"{l}/{slug(name)}/")
    return urls


if __name__ == "__main__":  # where bench/pictures.js should point the camera for each of these pages: {picture: [area, points]}
    from .export import read
    out = {}
    for key in PARTS:
        d = read(key)
        for name, p in split(key, d).items():
            out[f"{key}-{slug(name)}"] = [key, [q for e in p["edges"] if e["t"] == "run" for q in e["p"][::4]]]
    print(json.dumps(out))
