"""One plain page per ski area and language, for people who search for a piste map: docs/fr/<area>/, docs/en/<area>/, a list of all of them
in docs/fr/ and docs/en/, and ski touring pages where there are enough routes to fill one.

Everything on them comes from the same data as the map. They need no script, link to the map, and hold nothing the map contradicts.
"""
import html, json, math, re, shutil, unicodedata

TOURS = 5  # an area needs this many touring routes for a page about them, so that no page is nearly empty
FOLD = 60  # with more runs than this, each colour is folded away until it is tapped
NEAR = 6  # neighbours linked at the foot of each page
APART_M = 400  # pieces of one name farther apart than this are two pistes
SHORT_M = 60  # a named scrap shorter than this is not listed
LANGS = ("fr", "en")
TOURING = {"fr": "ski-de-rando", "en": "touring"}  # the last part of the address of a touring page
PRIVACY = {"fr": "confidentialite", "en": "privacy"}  # the address of the privacy note, which the template links to as well
RANKING = {"fr": "classements", "en": "rankings"}  # the address of the rankings, which ranks.py writes
TOP = 20  # rows in each of them
LARGE = 50  # km of runs an area needs to be ranked for easy skiing: a tiny one can be all green
JUMP = 2.4  # a run whose steepest 100 m is more than this many times its average was most likely mapped across a cliff
# Each ranking: its address, its name, and what an area is ranked by (None leaves it out). The steepest pistes rank runs, not areas
RANKS = {
    "largest": ({"fr": "plus-grands-domaines-skiables", "en": "largest-ski-areas"}, ("Largest ski areas", "Plus grands domaines skiables"), lambda d: d["total"]),
    "highest": ({"fr": "stations-les-plus-hautes", "en": "highest-ski-areas"}, ("Highest ski areas", "Stations les plus hautes"), lambda d: d["high"]),
    "steepest": ({"fr": "pistes-les-plus-raides", "en": "steepest-ski-runs"}, ("Steepest pistes", "Pistes les plus raides"), None),
    "longest": ({"fr": "plus-longues-descentes", "en": "longest-ski-runs"}, ("Longest descents", "Plus longues descentes"), lambda d: d["stats"]["long"]),
    "vertical": ({"fr": "plus-grands-deniveles", "en": "biggest-vertical-drop"}, ("Biggest vertical drop", "Plus grands dénivelés"), lambda d: d["stats"]["span"]),
    "easy": ({"fr": "meilleures-stations-debutants", "en": "best-ski-areas-for-beginners"}, ("Most easy skiing", "Ski facile et débutants"), lambda d: (d["stats"]["by"][1] + d["stats"]["by"][2]) / d["stats"]["km"] if d["total"] >= LARGE else None)}
CONTACT = "https://github.com/gianniacquisto/la-piste-du-dahu/issues"  # where the privacy note sends questions. The page is public, and the note says so
REVISED = {"fr": "1er janvier 2027", "en": "1 January 2027"}  # of the privacy note: change it with the text
COLOURS = {"en": ["Other runs and snow parks", "Green", "Blue", "Red", "Black"], "fr": ["Autres pistes et snowparks", "Vertes", "Bleues", "Rouges", "Noires"]}
ONE = {"en": ["ungraded", "green", "blue", "red", "black"], "fr": ["non classée", "verte", "bleue", "rouge", "noire"]}
GRADES = {"en": "beginner,easy,intermediate,advanced,expert,freeride,extreme".split(","), "fr": "débutant,facile,intermédiaire,difficile,expert,freeride,extrême".split(",")}
KIND = {"chair lift": "télésiège", "rope tow": "fil neige", "drag lift": "téléski", "platter": "téléski", "magic carpet": "tapis", "gondola": "télécabine",
        "funicular": "funiculaire", "lower": "inférieur", "upper": "supérieur"}
esc = lambda s: html.escape(str(s))


def fold(s):
    return "".join(c for c in unicodedata.normalize("NFD", str(s)) if not unicodedata.combining(c)).lower()


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", fold(name)).strip("-")


def say(l):
    """Text in language l, with its {values} filled in."""
    return lambda en, fr, **v: (fr if l == "fr" else en).format(**v)


def num(v, l, digits=0):
    s = f"{v:,.{digits}f}"
    return s.replace(",", "\u202f").replace(".", ",") if l == "fr" else s


def km(m, l):
    return f"{num(m / 1000, l, 1)}\u00a0km" if m >= 995 else f"{num(round(m, -1), l)}\u00a0m"


def metres(m, l):
    return f"{num(m, l)}\u00a0m"


def percent(v, l):
    return f"{num(v, l)}\u00a0%" if l == "fr" else f"{num(v, l)}%"


def clock(s, l):
    q = round(s / 300) * 5
    h, m = divmod(q, 60)
    if l == "fr":
        return f"{h}\u00a0h\u00a0{m:02d}" if h and m else f"{h}\u00a0h" if h else f"{m}\u00a0min"
    return f"{h}\u00a0h\u00a0{m}\u00a0min" if h and m else f"{h}\u00a0h" if h else f"{m}\u00a0min"


def lift_name(s, l):
    if l == "en":
        return s
    s = re.sub(r"^Magic carpet", "Tapis roulant", s)
    s = re.sub(r"^Rope tow", "Fil neige", s)
    s = re.sub(r"^Drag lift", "Téléski", s)
    return re.sub(r"\(([a-z ]+)\)", lambda m: f"({KIND.get(m[1], m[1])})", s)


def pieces(data, kind):
    """Edges of one name, put together where they touch or nearly do: [(name, edges)]. A name used in two villages is two rows."""
    E, N, by = data["edges"], data["nodes"], {}
    for e in E:
        if e["t"] == kind and e["n"]:
            by.setdefault(fold(e["n"]), []).append(e)
    out = []
    for es in by.values():
        groups = []
        for e in es:
            at = [N[e["u"]][:2], N[e["v"]][:2]]
            near = [g for g in groups if any(math.dist(a, b) <= APART_M for a in at for b in g[1])]
            new = ([e], at)
            for g in near:
                new = (new[0] + g[0], new[1] + g[1])
                groups.remove(g)
            groups.append(new)
        for g, _ in groups:
            names = {}
            for e in g:
                names[e["n"]] = names.get(e["n"], 0) + e["len"]
            out.append((max(names, key=lambda n: (names[n], n)), g))
    return out


def pistes(data):
    """Named runs as dicts: name, colour (the one most of it has), length with its variants, and height from top to bottom."""
    N, out = data["nodes"], []
    for name, es in pieces(data, "run"):
        rank = {}
        for e in es:
            rank[e["r"]] = rank.get(e["r"], 0) + e["len"]
        z = [N[e[k]][2] for e in es for k in "uv"]
        length = sum(e["len"] for e in es)
        if length >= SHORT_M:
            out.append(dict(name=name, level=max(rank, key=rank.get), len=length, top=max(z), fall=max(z) - min(z)))
    return sorted(out, key=lambda r: (r["level"], fold(r["name"]), -r["len"]))


def lifts(data):
    """Lifts by name: their length and climb, one way."""
    N, out = data["nodes"], []
    for name, es in pieces(data, "lift"):
        up = {frozenset((e["u"], e["v"])): e for e in sorted(es, key=lambda e: -e["drop"])}  # a cable car ridden both ways counts once, uphill
        z = [N[e[k]][2] for e in up.values() for k in "uv"]
        climb = max(z) - min(z)
        staged = sum(abs(e["drop"]) for e in up.values()) <= climb * 1.15  # stages in a row add up to the climb; lifts side by side add up to more
        out.append(dict(name=name, len=(sum if staged else max)(e["len"] for e in up.values()), low=min(z), top=max(z), up=climb))
    return sorted((r for r in out if r["len"]), key=lambda r: (-r["up"], fold(r["name"])))  # a few are mapped as a single point


def page(site, l, paths, title, about, body, picture, crumbs):
    """The frame around every page. paths: its address in each language, from the root of the site."""
    url, up = site + paths[l], "../" * paths[l].count("/")
    trail = {"@context": "https://schema.org", "@type": "BreadcrumbList",
             "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": site + p} for i, (n, p) in enumerate(crumbs)]}
    js = json.dumps(trail, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    alt = "".join(f'<link rel="alternate" hreflang="{x}" href="{site}{paths[x]}">' for x in LANGS) + f'<link rel="alternate" hreflang="x-default" href="{site}{paths["en"]}">'
    o = "en" if l == "fr" else "fr"
    foot = "" if paths[l] == f"{l}/{PRIVACY[l]}/" else f'<p class="note foot"><a href="{up}{l}/{PRIVACY[l]}/">{"Confidentialité" if l == "fr" else "Privacy"}</a></p>\n'
    links = " › ".join(f'<a href="{up}{p}">{esc(n)}</a>' if i < len(crumbs) - 1 else f"<span>{esc(n)}</span>" for i, (n, p) in enumerate(crumbs))
    return f"""<!DOCTYPE html>
<html lang="{l}"><head><meta charset="utf-8">
<title>{esc(title)}</title>
<meta name="description" content="{esc(about)}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="canonical" href="{url}">{alt}
<meta property="og:type" content="website"><meta property="og:site_name" content="{esc(crumbs[0][0])}"><meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(about)}"><meta property="og:url" content="{url}"><meta property="og:image" content="{site}{picture}"><meta property="og:locale" content="{'fr_FR' if l == 'fr' else 'en_GB'}">
<meta name="twitter:card" content="summary_large_image"><meta name="theme-color" content="#ffd200">
<link rel="icon" href="{up}icon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="{up}icon-180.png">
<link rel="stylesheet" href="{up}page.css">
<script>{{let t;try{{t=localStorage.getItem('ski-theme')}}catch{{}}if(t)document.documentElement.dataset.theme=t}}</script>
<script type="application/ld+json">{js}</script></head>
<body><header><a class="name" href="{up}">{esc(crumbs[0][0])}</a><a class="lang" href="{up}{paths[o]}" hreflang="{o}" lang="{o}">{'English' if o == 'en' else 'Français'}</a></header>
<main><nav class="crumbs">{links}</nav>
{body}
{foot}</main></body></html>
"""


def credits(l, camp=False):
    t = ('Données de carte © <a href="https://www.openstreetmap.org/copyright">les contributeurs d’OpenStreetMap</a>. Relief : <a href="https://registry.opendata.aws/terrain-tiles/">Terrain Tiles</a>.' if l == "fr"
         else 'Map data © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>. Terrain: <a href="https://registry.opendata.aws/terrain-tiles/">Terrain Tiles</a>.')
    if camp:
        t += (' Itinéraires liés à Camptocamp : © <a href="https://www.camptocamp.org">ses contributeurs</a>, <a href="https://creativecommons.org/licenses/by-sa/3.0/">CC BY-SA 3.0</a>, simplifiés.' if l == "fr"
              else ' Routes linked to Camptocamp: © <a href="https://www.camptocamp.org">its contributors</a>, <a href="https://creativecommons.org/licenses/by-sa/3.0/">CC BY-SA 3.0</a>, simplified.')
    return f'<p class="note">{t}</p>'


def table(heads, rows, name):
    th = "".join(f'<th scope="col">{h}</th>' for h in heads)
    return f'<div class="wide"><table aria-label="{esc(name)}"><thead><tr>{th}</tr></thead><tbody>' + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</tbody></table></div>"


def facts(rows):
    return "<dl>" + "".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in rows) + "</dl>"


def between(k, all_):
    """The other areas, nearest first, without the linked area this one is part of or the resorts inside it."""
    a = all_[k]["at"]
    far = lambda b: math.hypot((b[0] - a[0]) * 111, (b[1] - a[1]) * 111 * math.cos(math.radians(a[0])))
    return sorted((far(d["at"]), x) for x, d in all_.items() if x != k and x != all_[k]["wider"] and d["wider"] != k)[:NEAR]


def neighbours(l, k, all_, end=""):
    fr = l == "fr"
    items = "".join(f'<li><a href="../{slug(all_[x]["name"])}/">{esc(all_[x]["name"])}</a><span>{num(all_[x]["total"], l)}\u00a0km, {num(d, l)}\u00a0km {"à vol d’oiseau" if fr else "away in a straight line"}</span></li>' for d, x in between(k, all_))
    return f'<h2>{"Domaines les plus proches" if fr else "Nearest ski areas"}</h2><ul class="areas">{items}</ul><p><a href="../">{"Tous les plans des pistes" if fr else "All ski maps"}</a></p>{end}'


def ranked(l, k, all_):
    """The rankings this area is in, with its place, or a link to all of them."""
    t, rows = say(l), []
    for at, name, by in RANKS.values():
        if by and not all_[k]["wider"] and by(all_[k]) is not None:
            place = 1 + sum(1 for d in all_.values() if not d["wider"] and (by(d) or 0) > by(all_[k]))
            if place <= TOP:
                rows.append(f'<li><a href="../{RANKING[l]}/{at[l]}/">{t(*name)}</a><span>{t("No. {n} in Europe on this map", "N° {n} en Europe sur cette carte", n=place)}</span></li>')
    every = f'<p><a href="../{RANKING[l]}/">{t("Ski area rankings", "Classements des stations")}</a></p>'
    return f'<h2>{t("In the rankings", "Dans les classements")}</h2><ul class="areas">{"".join(rows)}</ul>{every}' if rows else every


def picture(k, l, name, app):
    fr = l == "fr"
    alt = f"Plan des pistes en 3D : {name}, pistes vertes, bleues, rouges et noires et remontées mécaniques" if fr else f"3D ski map of {name} with its green, blue, red and black runs and its lifts"
    return (f'<a class="map" href="{app}"><img src="../../img/{k}.jpg" width="1200" height="630" alt="{esc(alt)}"></a>'
            f'<p><a class="go" href="{app}">{"Ouvrir la carte 3D interactive" if fr else "Open the interactive 3D map"}</a></p>')


def listed(l, P, L):
    """Every named run by colour, then every lift."""
    t, n, out = lambda en, f: f if l == "fr" else en, len(P), []
    out.append(f"<h2>{t(f'All {n} named runs', f'Les {n} pistes nommées')}</h2>")
    for r in (1, 2, 3, 4, 0):
        rows = [x for x in P if x["level"] == r]
        if rows:
            head = f'<h3><i class="dot c{r}"></i>{COLOURS[l][r]}{t(":", " :")} {len(rows)}</h3>'
            body = table([t("Run", "Piste"), t("Length", "Longueur"), t("Drop", "Dénivelé"), t("Top", "Sommet")],
                         [[esc(x["name"]), km(x["len"], l), metres(x["fall"], l), metres(x["top"], l)] for x in rows], COLOURS[l][r])
            out.append(head + body if n <= FOLD else f"<details><summary>{head}</summary>{body}</details>")
    out.append(f'<p class="note">{t("Lengths include the variants of a run. Links without a name are on the map but not in this list.", "Les longueurs comprennent les variantes d’une piste. Les liaisons sans nom sont sur la carte mais pas dans cette liste.")}</p>')
    out.append(f"<h2>{t('Lifts', 'Remontées mécaniques')}</h2>" + table(
        [t("Lift", "Remontée"), t("Climb", "Dénivelé"), t("Length", "Longueur"), t("Top", "Sommet")],
        [[esc(lift_name(x["name"], l)), metres(x["up"], l), km(x["len"], l), metres(x["top"], l)] for x in L], t("Lifts", "Remontées mécaniques")))
    return out


def ski(k, l, d, all_, site, brand):
    from .parts import PARTS  # which itself needs this file
    fr, t = l == "fr", lambda en, f: f if l == "fr" else en
    name, E, S = d["name"], d["edges"], all_[k]["stats"]
    app = lambda q="": f"../../#{'-'.join(x for x in (k, q, l) if x)}"
    P, L = pistes(d), lifts(d)
    n, total = len(P), d["total"]
    by = S["by"]
    places = [p[2] for p in d["places"] if fold(p[2]) not in fold(name)]
    title = t(f"{name} ski map in 3D: {n} pistes, {d['nlifts']} lifts", f"Plan des pistes {name} en 3D : {n} pistes, {d['nlifts']} remontées")
    if len(title) > 65:  # search engines cut long titles
        title = title.rsplit(",", 1)[0]
    about = t(f"Ski map of {name} in 3D, with every piste and lift: {num(total, l)} km of runs, {d['nlifts']} lifts, {num(d['low'], l)} to {num(d['high'], l)} m. Colour, length and drop of each run, the steepest ones, and the way from A to B.",
              f"Plan des pistes {name}, interactif et en 3D : {num(total, l)} km, {d['nlifts']} remontées, de {num(d['low'], l)} à {num(d['high'], l)} m. Chaque piste avec sa couleur, sa longueur et son dénivelé, les plus raides et l’itinéraire de A à B.")
    out = [f"<h1>{t(f'{esc(name)} ski map', f'Plan des pistes {esc(name)}')}</h1>"]
    lead = t(f"The {esc(name)} piste map in 3D: turn it, zoom in on any run or lift, and ask it for directions.", f"{esc(name)} : toutes les pistes et remontées sur une carte 3D à tourner et à zoomer, qui donne aussi l’itinéraire d’un point à un autre.")
    if places:
        lead += t(" On the map: ", " Sur la carte : ") + esc(", ".join(places[:-1]) + (t(" and ", " et ") if len(places) > 1 else "") + places[-1]) + "."
    out.append(f"<p>{lead}</p>")
    if d["wider"]:
        w = all_[d["wider"]]["name"]
        out.append(f'<p>{t("Part of the linked area", "Fait partie du domaine relié")} <a href="../{slug(w)}/">{esc(w)}</a>.</p>')
    for x, o in all_.items():
        if o["wider"] == k:
            out.append(f'<p>{t("One of its resorts also has a map of its own:", "Une de ses stations a aussi son propre plan :")} <a href="../{slug(o["name"])}/">{esc(o["name"])}</a>.</p>')
    if k in PARTS:
        out.append(f'<p>{t("Maps of its resorts:", "Les plans de ses stations :")} ' + ", ".join(f'<a href="../{slug(x)}/">{esc(x)}</a>' for x in PARTS[k]) + ".</p>")
    out.append(picture(k, l, name, app()))
    out.append(facts([(t("of runs", "de pistes"), f"{num(total, l, 1)}\u00a0km"), (t("lifts", "remontées"), d["nlifts"]),
                      (t("highest point", "point culminant"), metres(d["high"], l)), (t("lowest point", "point le plus bas"), metres(d["low"], l))]))
    out.append(f'<p class="note">{t("Measured on OpenStreetMap, where some runs are missing, so these can differ from the official figures. For what is open today, see the resort’s own site.", "Mesuré sur OpenStreetMap, où il manque des pistes : ces chiffres peuvent différer des chiffres officiels. Pour les ouvertures du jour, voyez le site de la station.")}</p>')

    # What sets this area apart, all worked out from its own runs
    long_, names = d["longest"], [E[i]["n"] for i in d["longest"] if E[i]["n"]]
    easy = by[1] + by[2]
    gentle = sum(1 for r in d["easiest"] if r["level"] and r["level"] <= 2)
    peak, lap = d["peak"][0] if d["peak"] else None, d["laps"][0]
    known = [(t("Easy skiing", "Ski facile"),
              t(f"{km(easy, l)} of green and blue runs, {percent(100 * easy / S['km'], l)} of the total. From {gentle} of the {d['nlifts']} lifts you can ski back down without leaving green and blue.",
                f"{km(easy, l)} de pistes vertes et bleues, soit {percent(100 * easy / S['km'], l)} du total. On redescend de {gentle} remontées sur {d['nlifts']} sans quitter les vertes et les bleues."), app())]
    if names:
        way = t(f"from {esc(names[0])} to {esc(names[-1])}", f"de « {esc(names[0])} » à « {esc(names[-1])} »") if fold(names[0]) != fold(names[-1]) else t(f"starting and finishing on {esc(names[0])}", f"au départ et à l’arrivée sur « {esc(names[0])} »")
        known.append((t("Longest descent without a lift", "Plus longue descente sans remontée"),
                      t(f"{km(S['long'], l)} and {metres(S['fall'], l)} of drop, {way}.", f"{km(S['long'], l)} et {metres(S['fall'], l)} de dénivelé, {way}."), app("longest")))
    if peak:
        known.append((t("Steepest piste", "Piste la plus raide"),
                      t(f"{esc(peak['run'])} ({ONE[l][peak['level']]}), with about {percent(peak['most'], l)} over its steepest 100 m.", f"{esc(peak['run'])} ({ONE[l][peak['level']]}), environ {percent(peak['most'], l)} sur ses 100 m les plus raides."), app("steep-peak0")))
    known.append((t("Most vertical", "Le plus de dénivelé"),
                  t(f"The {esc(lift_name(lap['lift'], l))} lift: {metres(lap['vertical'], l)} of climb and about {metres(lap['per_hour'], l)} skied per hour without queues.",
                    f"La remontée {esc(lift_name(lap['lift'], l))} : {metres(lap['vertical'], l)} de montée et environ {metres(lap['per_hour'], l)} skiés par heure sans file d’attente."), app("laps")))
    known.append((t("Skiing every run", "Skier toutes les pistes"),
                  t(f"About {num(S['tour'] / 3600, l)} hours, lifts included.", f"Environ {num(S['tour'] / 3600, l)} heures, remontées comprises."), app("tour")))
    out.append(f"<h2>{t('What the map shows', 'Ce que montre la carte')}</h2><ul class=\"known\">" + "".join(f'<li><a href="{q}">{a}</a><span>{b}</span></li>' for a, b, q in known) + "</ul>")

    if d["picks"]:
        p = d["picks"]
        out.append(f"<h2>{t('Runs that guides recommend', 'Les pistes conseillées par les guides')}</h2><ol>" + "".join(f"<li><strong>{esc(lift_name(s[0], l))}</strong><span>{esc(s[2 if fr else 1])}</span></li>" for s in p["stops"]) + "</ol>"
                   + f"<p>{esc(p['tip'][fr])}</p><p class=\"note\">Sources{t('', ' ')}: " + ", ".join(f'<a href="{esc(u)}">{esc(s)}</a>' for s, u in p["sources"]) + f'. <a href="{app("best")}">{t("See this day on the map", "Voir cette journée sur la carte")}</a>.</p>')

    out += listed(l, P, L)

    more = []
    if len(d["tours"]) >= TOURS:
        more.append(f'<li><a href="{TOURING[l]}/">{t("Ski touring", "Ski de rando")}, {esc(name)}</a><span>{len(d["tours"])} {t("routes with length, climb and time", "itinéraires avec longueur, dénivelé et temps")}</span></li>')
    s = all_[k]["summer"]
    if s:
        more.append(f'<li><a href="{app("summer")}">{t("Hiking map", "Carte de randonnée")}, {esc(name)}</a><span>{num(s["km"], l)}\u00a0km {t("of paths", "de sentiers")}</span></li>')
    if more:
        out.append(f"<h2>{t('Beyond the pistes', 'Au-delà des pistes')}</h2><ul class=\"areas\">{''.join(more)}</ul>")
    if d["note"]:
        out.append(f"<h2>{t('About this map', 'À propos de ce plan')}</h2><p>{esc(d['note'][fr])}</p>")
    out.append(ranked(l, k, all_))
    out.append(neighbours(l, k, all_, credits(l)))
    crumbs = [(brand, ""), (t("Ski maps", "Plans des pistes"), f"{l}/"), (name, f"{l}/{slug(name)}/")]
    return page(site, l, {x: f"{x}/{slug(name)}/" for x in LANGS}, title, about, "\n".join(out), f"img/{k}.jpg", crumbs)


def touring(k, l, d, all_, site, brand):
    t = lambda en, f: f if l == "fr" else en
    name, T, s = d["name"], d["tours"], slug(d["name"])
    app = f"../../../#{k}-touring-{l}"
    n = len(T)
    ups = [max(x["up"], x["down"]) for x in T]
    title = t(f"{name} ski touring: {n} routes on a 3D map, with GPX", f"Ski de rando {name} : {n} itinéraires sur carte 3D, avec GPX")
    about = t(f"{n} ski touring routes around {name}, with length, climb, time up and the stretches at 30° or more. 3D map, height profile and GPX file for each.",
              f"{n} itinéraires de ski de randonnée autour du domaine {name} : longueur, dénivelé, temps de montée et passages à 30° ou plus. Carte 3D, profil et trace GPX pour chacun.")

    def called(x):
        if x["place"] == 3:
            return t(f"Climb to {x['name']}", f"Montée : {x['name']}")
        return t(f"Route to {x['name']}", f"Itinéraire : {x['name']}") if x["place"] == 1 else t(f"Route near {x['name']}", f"Itinéraire près de : {x['name']}") if x["place"] else x["name"]

    def row(x):
        down = not x["trip"] and x["down"] > x["up"] * 1.2
        sub = [t("beside ", "le long de : ") + ", ".join(x["beside"]) if x.get("beside") else "", t("waymarked", "balisé") if x["marked"] else "", t("side branch", "variante") if x["fork"] else "", t("mapped downhill", "tracé à la descente") if down else "", t("there and back", "aller-retour") if x["trip"] else "",
               t(f"ski rating {x['rating']}", f"cotation ski {x['rating']}") if x["rating"] else "", GRADES[l][x["grade"] - 1] if x["grade"] else ""]
        label = esc(called(x))
        if x["camp"] and x["web"]:
            label = f'<a href="{esc(x["web"])}">{label}</a>'
        else:
            label = f"<strong>{label}</strong>"
        size = [metres(x["down"] if down else x["up"], l) + t(" down" if down else " up", " de descente" if down else " de montée"), km(x["len"], l)]
        if not down:
            size.append(t("about ", "environ ") + clock(x["time"], l) + t(" to climb", " pour monter"))
        if x["steep"]:
            size.append(km(x["steep"], l) + t(" at 30° or more", " à 30° ou plus"))
        sub = ", ".join(v for v in sub if v)
        return f"<li>{label}<span>{', '.join(size)}</span>" + (f"<small>{esc(sub)}</small>" if sub else "") + "</li>"

    out = [f"<h1>{t(f'Ski touring, {esc(name)}', f'Ski de rando {esc(name)}')}</h1>",
           f"<p>{t(f'{n} ski touring routes around the ski area, with climbs or descents of {metres(min(ups), l)} to {metres(max(ups), l)}. Each opens on the 3D map with its height profile, its steep stretches in red and a GPX file.', f'{n} itinéraires de ski de randonnée autour du domaine, de {metres(min(ups), l)} à {metres(max(ups), l)} de dénivelé. Chacun s’ouvre sur la carte 3D avec son profil, ses passages raides en rouge et une trace GPX.')}</p>",
           picture(k, l, name, app).replace("../../img", "../../../img"),
           f'<div class="warn"><strong>{t("This is not a safety check", "Ceci n’évalue pas le danger")}</strong><p>{t("This page does not know today’s snow or avalanche risk, or whether the resort allows climbing on skis. Steepness comes from terrain data that misses short steep pitches, and slopes above a route are not looked at. Climbs beside the pistes are worked out from the piste map: many resorts only allow climbing on marked routes or at set hours, and some forbid it, so ask first. Read the avalanche bulletin first, and carry a transceiver, shovel and probe.", "Cette page ne connaît ni la neige ni le risque d’avalanche du jour, ni les règles de la station pour la montée à ski. La pente vient d’un relief qui ignore les passages raides courts, et les versants au-dessus de l’itinéraire ne sont pas examinés. Les montées le long des pistes sont calculées d’après le plan des pistes : beaucoup de stations n’autorisent la montée que sur des itinéraires balisés ou à certaines heures, et certaines l’interdisent. Renseignez-vous avant. Lisez d’abord le bulletin d’avalanche et emportez DVA, pelle et sonde.")}</p><a href="https://www.avalanches.org/">{t("Find today’s avalanche bulletin", "Trouver le bulletin d’avalanche du jour")}</a></div>',
           f"<h2>{t('The routes', 'Les itinéraires')}</h2>",
           f"<ul>{''.join(row(x) for x in T)}</ul>",
           f'<p class="note">{t("Time up follows Munter’s rule at an ordinary pace, without breaks.", "Le temps de montée suit la règle de Munter, à allure moyenne et sans les pauses.")}</p>',
           f'<p><a href="../">{t(f"{esc(name)} ski map", f"Plan des pistes {esc(name)}")}</a></p>']
    near = [(m, x) for m, x in sorted((math.hypot((o["at"][0] - d["at"][0]) * 111, (o["at"][1] - d["at"][1]) * 111 * math.cos(math.radians(d["at"][0]))), x) for x, o in all_.items() if x != k and o["ntours"] >= TOURS)][:NEAR]
    out.append(f"<h2>{t('Ski touring nearby', 'Ski de rando à proximité')}</h2><ul class=\"areas\">" + "".join(f'<li><a href="../../{slug(all_[x]["name"])}/{TOURING[l]}/">{esc(all_[x]["name"])}</a><span>{all_[x]["ntours"]} {t("routes", "itinéraires")}, {num(m, l)}\u00a0km {t("away in a straight line", "à vol d’oiseau")}</span></li>' for m, x in near) + "</ul>")
    out.append(credits(l, any(x["camp"] for x in T)))
    crumbs = [(brand, ""), (t("Ski maps", "Plans des pistes"), f"{l}/"), (name, f"{l}/{s}/"), (t("Ski touring", "Ski de rando"), f"{l}/{s}/{TOURING[l]}/")]
    return page(site, l, {x: f"{x}/{s}/{TOURING[x]}/" for x in LANGS}, title, about, "\n".join(out), f"img/{k}.jpg", crumbs)


def index(l, all_, site, brand):
    from .parts import PARTS
    fr, t = l == "fr", lambda en, f: f if l == "fr" else en
    n = len(all_)
    title = t(f"Ski maps in 3D: {n} resorts in Europe", f"Plans des pistes en 3D : {n} stations en Europe")
    about = t(f"3D piste maps of {n} ski resorts and areas in the Alps, the Pyrenees and the rest of Europe, with every run and lift: length, drop, colours, steepest pistes and ski touring routes.",
              f"Les plans des pistes en 3D de {n} stations et domaines des Alpes, des Pyrénées et du reste de l’Europe, avec chaque piste et remontée : longueur, dénivelé, couleurs, pistes les plus raides et itinéraires de ski de rando.")
    regions = {}
    for k, d in all_.items():
        regions.setdefault(d["area"][fr], []).append(k)
    out = [f"<h1>{t('Ski maps in 3D', 'Plans des pistes en 3D')}</h1>", f"<p>{about}</p>", f'<p><a class="go" href="../#map-{l}">{t("See them all on one map", "Les voir sur une seule carte")}</a></p>',
           f'<p><a href="{RANKING[l]}/">{t("Rankings: largest, highest, steepest and more", "Classements : les plus grands, les plus hauts, les plus raides")}</a></p>']
    for r, ks in regions.items():
        items = ""
        for k in sorted(ks, key=lambda k: -all_[k]["total"]):
            d, s = all_[k], slug(all_[k]["name"])
            tour = f', <a href="{s}/{TOURING[l]}/">{t("ski touring", "ski de rando")}</a>' if d["ntours"] >= TOURS else ""
            inside = "<span>" + ", ".join(f'<a href="{slug(x)}/">{esc(x)}</a>' for x in PARTS[k]) + "</span>" if k in PARTS else ""
            items += f'<li><a href="{s}/">{esc(d["name"])}</a><span>{num(d["total"], l)}\u00a0km, {d["stats"]["lifts"]} {t("lifts", "remontées")}, {num(d["low"], l)} {t("to", "à")} {metres(d["high"], l)}{tour}</span>{inside}</li>'
        out.append(f'<h2>{esc(r)}</h2><ul class="areas">{items}</ul>')
    out.append(f'<p class="note">{t("Lengths are measured on OpenStreetMap, where some runs are missing, so they can be below the official figures.", "Les longueurs sont mesurées sur OpenStreetMap, où il manque des pistes : elles peuvent être inférieures aux chiffres officiels.")}</p>' + credits(l))
    return page(site, l, {x: f"{x}/" for x in LANGS}, title, about, "\n".join(out), "share.jpg", [(brand, ""), (t("Ski maps", "Plans des pistes"), f"{l}/")])


def privacy(l, site, brand):
    """What the app keeps on the device and which other sites it contacts. It has to match app/template.html: whoever changes either there changes this."""
    t = lambda en, f: f if l == "fr" else en
    a = lambda url, name: f'<a href="{url}">{name}</a>'
    rows = lambda *r: '<ul class="plain">' + "".join(f"<li><strong>{h}</strong><span>{b}</span></li>" for h, b in r) + "</ul>"
    title = t(f"Privacy: what {brand} keeps and who it contacts", f"Confidentialité : ce que {brand} garde et qui il contacte")
    about = t("No account, no cookies, no adverts and no visitor statistics. What the app keeps on your device, how it uses your location and which services it contacts.",
              "Ni compte, ni cookies, ni publicité, ni statistiques de visite. Ce que l’application garde sur votre appareil, l’usage de votre position et les services contactés.")
    out = [f"<h1>{t('Privacy', 'Confidentialité')}</h1>",
           f"<p>{t('There is no account, no cookie, no advert and no visitor statistics here. Your settings stay on your device, and your location never leaves it through this app. We have no server of our own and receive no data about you.', 'Ici, ni compte, ni cookie, ni publicité, ni statistiques de visite. Vos réglages restent sur votre appareil, et cette application n’envoie jamais votre position. Nous n’avons pas de serveur et ne recevons aucune donnée sur vous.')}</p>",
           f"<h2>{t('Kept on your device', 'Gardé sur votre appareil')}</h2>",
           rows((t("Your choices", "Vos choix"), t("Language, light or dark, text size, piste colours, the colours you ski, whether you ski or snowboard and avoid drag lifts, your level, units, your favourite ski areas and routes, whether your location is shown, and that you have been here before.", "Langue, fond clair ou sombre, taille du texte, couleurs des pistes, niveaux que vous skiez, ski ou snowboard, téléskis à éviter ou non, votre niveau, unités, vos domaines et itinéraires favoris, affichage ou non de votre position, et le fait que vous êtes déjà venu.")),
                (t("The last weather forecasts", "Les dernières prévisions météo"), t("For up to six areas you opened, so there is something to read without signal.", "Pour six domaines ouverts au plus, afin d’avoir de quoi lire sans réseau.")),
                (t("Areas you save for offline", "Les domaines enregistrés hors connexion"), t("The maps, the page and its fonts, only if you ask for it. “Remove” in the area deletes them.", "Les cartes, la page et ses polices, seulement si vous le demandez. « Supprimer » dans le domaine les efface."))),
           f"<p>{t('None of this is sent to us or anyone else. Clearing this site’s data in your browser deletes all of it.', 'Rien de tout cela n’est envoyé, ni à nous ni à d’autres. Effacer les données de ce site dans votre navigateur supprime tout.')}</p>",
           f"<h2>{t('Your location', 'Votre position')}</h2>",
           f"<p>{t('It is used only if you ask for it and your browser allows it: to show you on the map, start a route from where you are or find what is closest. The position is worked with on your device and is neither stored nor sent by the app. Your choice is remembered for the next visit; the settings, behind the gear, turn it off.', 'Elle ne sert que si vous le demandez et que votre navigateur l’autorise : vous montrer sur la carte, partir de là où vous êtes ou trouver le plus proche. L’application la traite sur votre appareil, sans la conserver ni l’envoyer. Votre choix est retenu pour la visite suivante ; les réglages, derrière l’engrenage, la désactivent.')}</p>",
           f"<h2>{t('Services the app contacts', 'Les services contactés')}</h2>",
           f"<p>{t('To answer, each of them receives your internet (IP) address, some details of your browser and the address of this site, as with any web page.', 'Pour répondre, chacun reçoit votre adresse internet (IP), quelques détails sur votre navigateur et l’adresse de ce site, comme pour toute page web.')}</p>",
           rows((a("https://docs.github.com/site-policy/privacy-policies/github-general-privacy-statement", "GitHub Pages"), t("Hosts this site, so it receives every request for a page, map or font. GitHub, a company in the United States, says it logs visitors’ IP addresses for security. We cannot see those logs.", "Héberge ce site et reçoit donc chaque demande de page, de carte ou de police. GitHub, société américaine, indique enregistrer l’adresse IP des visiteurs pour des raisons de sécurité. Nous n’avons pas accès à ces journaux.")),
                (a("https://liftradar.eu/privacy", "LiftRadar"), t("Tells which lifts and pistes are open today, asked when you open an area. It can see which area.", "Indique les remontées et pistes ouvertes du jour, à l’ouverture d’un domaine. Il peut voir lequel.")),
                (a("https://open-meteo.com/en/terms", "Open-Meteo"), t("Gives the weather, asked when you open an area. It receives the position of the area, never yours, and says it deletes its logs after 90 days.", "Donne la météo, à l’ouverture d’un domaine. Il reçoit la position du domaine, jamais la vôtre, et indique effacer ses journaux après 90 jours."))),
           f"<p>{t('The welcome film shows Zermatt, so it asks LiftRadar and Open-Meteo about Zermatt. These plain pages contact GitHub Pages only.', 'Le film d’accueil montre Zermatt et interroge donc LiftRadar et Open-Meteo sur Zermatt. Les pages simples comme celle-ci ne contactent que GitHub Pages.')}</p>",
           f"<h2>{t('Links to other sites', 'Les liens vers d’autres sites')}</h2>",
           f"<p>{t('Google Maps, Buy Me a Coffee, restaurants, resorts and others are plain links: nothing is loaded from them until you tap. Their own rules then apply. A Google Maps link holds the place you picked, not where you are.', 'Google Maps, Buy Me a Coffee, restaurants, stations et autres sont de simples liens : rien n’est chargé depuis ces sites avant que vous ne touchiez le lien. Leurs propres règles s’appliquent alors. Un lien Google Maps contient le lieu choisi, pas celui où vous êtes.')}</p>",
           f"<h2>{t('Your rights', 'Vos droits')}</h2>",
           f"<p>{t('The requests above are needed to show you the site and the information you open; the legal basis is our legitimate interest in providing it (Article 6(1)(f) GDPR). As we hold no data about you, we have nothing to show, correct or delete, but you can ask, and you can turn to the services above for what they log. You can also complain to your data protection authority, in France the', 'Les demandes ci-dessus sont nécessaires pour afficher le site et les informations que vous ouvrez ; la base légale est notre intérêt légitime à les fournir (article 6, paragraphe 1, point f du RGPD). Comme nous ne détenons aucune donnée sur vous, nous n’avons rien à montrer, corriger ou effacer, mais vous pouvez nous interroger, et vous adresser à ces services pour ce qu’ils enregistrent. Vous pouvez aussi saisir votre autorité de protection des données, en France la')} {a('https://www.cnil.fr/', 'CNIL')}.</p>",
           f"<h2>Contact</h2>",
           f"<p>{t('This app is made by one person, gianniacquisto on GitHub. Questions are welcome on', 'Cette application est l’œuvre d’une seule personne, gianniacquisto sur GitHub. Posez vos questions sur')} {a(CONTACT, t('its GitHub page', 'sa page GitHub'))}. {t('Messages there are public, so leave out anything private.', 'Les messages y sont publics : n’y mettez rien de privé.')}</p>",
           f'<p class="note">{t("Last changed on", "Dernière modification :")} {REVISED[l]}.</p>']
    crumbs = [(brand, ""), (t("Privacy", "Confidentialité"), f"{l}/{PRIVACY[l]}/")]
    return page(site, l, {x: f"{x}/{PRIVACY[x]}/" for x in LANGS}, title, about, "\n".join(out), "share.jpg", crumbs)


def write(docs, site, brand, summaries, read):
    """Every page, made again from the areas' files. read(key) gives the full data of one. Returns the addresses for the sitemap."""
    for l in LANGS:
        shutil.rmtree(docs / l, ignore_errors=True)
    urls = ["", *(f"{l}/" for l in LANGS)]
    for k in summaries:
        d = read(k)
        s = slug(d["name"])
        for l in LANGS:
            home = docs / l / s
            home.mkdir(parents=True)
            (home / "index.html").write_text(ski(k, l, d, summaries, site, brand))
            urls.append(f"{l}/{s}/")
            if len(d["tours"]) >= TOURS:
                (home / TOURING[l]).mkdir()
                (home / TOURING[l] / "index.html").write_text(touring(k, l, d, summaries, site, brand))
                urls.append(f"{l}/{s}/{TOURING[l]}/")
    for l in LANGS:
        (docs / l / "index.html").write_text(index(l, summaries, site, brand))
        (docs / l / PRIVACY[l]).mkdir()
        (docs / l / PRIVACY[l] / "index.html").write_text(privacy(l, site, brand))
        urls.append(f"{l}/{PRIVACY[l]}/")
    return urls
