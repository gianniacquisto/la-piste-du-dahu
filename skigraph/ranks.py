"""Pages that rank the ski areas against each other, for people who search for the largest, the highest or the steepest: docs/en/rankings/, docs/fr/classements/ and so on.

Every figure is measured on the same map in the same way, which is what these lists add to the ones made of official figures.
An area that is part of a linked one is left out, or its runs would count twice.
"""
import math, re
from .pages import JUMP, LANGS, LARGE, ONE, RANKING, RANKS, TOP, credits, esc, km, metres, num, page, percent, picture, say, slug, table

LANDS = [("france", 10), ("austria", 5), ("switzerland", 5), ("italy", 5), ("pyrenees", 5)]  # and for each of these
IN = {"france": ("in France", "en France"), "austria": ("in Austria", "en Autriche"), "switzerland": ("in Switzerland", "en Suisse"), "italy": ("in Italy", "en Italie"), "pyrenees": ("in the Pyrenees", "dans les Pyrénées")}
SPEED = re.compile(r"\bKL\b|kilom[eè]tre lanc|speed", re.I)  # speed skiing tracks, closed to everyone else


def gathered(all_, read):
    """The areas to compare, and their steepest runs, steepest first."""
    A = {k: d for k, d in all_.items() if not d["wider"]}
    runs, ends = [], {}
    for k in A:
        d = read(k)
        E = d["edges"]
        names = [E[i]["n"] for i in d["longest"] if E[i]["n"]]
        ends[k] = (names[0], names[-1]) if names else None
        runs += [dict(r, key=k, nth=i, len=sum(E[j]["len"] for j in r["edges"])) for i, r in enumerate(d["peak"]) if r["most"] <= JUMP * r["percent"] and not SPEED.search(r["run"])]
    return A, sorted(runs, key=lambda r: (-r["most"], -r["percent"], r["key"])), ends


def topics(l, A, runs, ends):
    """Each page: its address in both languages, its words, the ranked rows, and how a row is shown."""
    t = say(l)
    easy = lambda k: A[k]["stats"]["by"][1] + A[k]["stats"]["by"][2]
    S = lambda k: A[k]["stats"]
    area = lambda i, k: f'{i}. <a href="../../{slug(A[k]["name"])}/">{esc(A[k]["name"])}</a>'
    runs_, lifts_, top_, low_ = t("Runs", "Pistes"), t("Lifts", "Remontées"), t("Top", "Sommet"), t("Bottom", "Bas")
    key = lambda k: k
    named = lambda q: dict(at=RANKS[q][0], name=t(*RANKS[q][1]))
    order = lambda q: sorted((k for k in A if RANKS[q][2](A[k]) is not None), key=lambda k: (-RANKS[q][2](A[k]), k))

    def descent(i, k):
        a, b = ends[k] or ("", "")
        way = esc(a if a == b else f"{a} → {b}")
        return [f'{area(i, k)}<small><a href="../../../#{k}-longest-{l}">{way}</a></small>', km(S(k)["long"], l), metres(S(k)["fall"], l), percent(100 * S(k)["fall"] / S(k)["long"], l)]

    big, tall, far, deep, soft = (order(q) for q in ("largest", "highest", "longest", "vertical", "easy"))
    r0, n = runs[0], len(A)
    name = lambda k: esc(A[k]["name"])
    return [
        dict(**named("largest"),
             title=t("The 20 largest ski areas in Europe, measured the same way", "Les 20 plus grands domaines skiables d’Europe, mesurés"),
             about=t("The largest ski areas in Europe by kilometres of piste, all measured on the same map: {a} comes first, then {b} and {c}. With lists for France, Austria, Switzerland, Italy and the Pyrenees.",
                     "Les plus grands domaines skiables d’Europe en kilomètres de pistes, tous mesurés sur la même carte : {a} arrive en tête, devant {b} et {c}. Avec la France, la Suisse, l’Autriche, l’Italie et les Pyrénées.", a=A[big[0]]["name"], b=A[big[1]]["name"], c=A[big[2]]["name"]),
             lead=t("{a} is the largest, with {x} of linked pistes. {b} ({y}) and {c} ({z}) follow.", "{a} est le plus grand, avec {x} de pistes reliées. Suivent {b} ({y}) et {c} ({z}).",
                    a=name(big[0]), b=name(big[1]), c=name(big[2]), x=km(S(big[0])["km"], l), y=km(S(big[1])["km"], l), z=km(S(big[2])["km"], l)),
             how=t("We add up the length of every run on OpenStreetMap once, whatever its width. Resorts often publish more: some count wide runs several times or include valleys reached by bus. That is why {a} shows {x} here while it advertises about 600 km.",
                   "Nous additionnons la longueur de chaque piste d’OpenStreetMap, une seule fois, quelle que soit sa largeur. Les stations annoncent souvent plus : certaines comptent plusieurs fois les pistes larges ou ajoutent des secteurs reliés en bus. Ainsi {a} affiche ici {x}, contre environ 600 km annoncés.", a=name("troisvallees"), x=km(S("troisvallees")["km"], l)),
             heads=[t("Ski area", "Domaine"), runs_, lifts_, top_], rows=big, key=key, first=big[0],
             row=lambda i, k: [area(i, k), km(S(k)["km"], l), S(k)["lifts"], metres(A[k]["high"], l)], brief=lambda k: (name(k), km(S(k)["km"], l))),
        dict(**named("highest"),
             title=t("The 20 highest ski areas in Europe, by top and bottom", "Les 20 stations de ski les plus hautes d’Europe"),
             about=t("The highest ski areas in Europe by the height of their top lift or run, with their lowest point too: {a} reaches {x}, ahead of {b} and {c}.", "Les stations de ski les plus hautes d’Europe, selon le point le plus haut des pistes et remontées, avec aussi le point le plus bas : {a} monte à {x}, devant {b} et {c}.",
                     a=A[tall[0]]["name"], b=A[tall[1]]["name"], c=A[tall[2]]["name"], x=metres(A[tall[0]]["high"], l)),
             lead=t("{a} goes up to {x}, higher than any other area on our map. For snow early and late in the season, look at the bottom as well: the highest starting point in this list is {b}, at {y}.", "{a} monte à {x}, plus haut que tous les autres domaines de la carte. Pour la neige en début et en fin de saison, regardez aussi le bas : dans cette liste, c’est {b} qui commence le plus haut, à {y}.",
                    a=name(tall[0]), x=metres(A[tall[0]]["high"], l), b=name(max(tall[:TOP], key=lambda k: A[k]["low"])), y=metres(max(A[k]["low"] for k in tall[:TOP]), l)),
             how=t("Top and bottom are the highest and lowest points that a lift or a run reaches, read from a terrain model. They can differ by a few metres from the sign at the station, and they are not the height of the village.", "Le sommet et le bas sont les points le plus haut et le plus bas desservis par une remontée ou une piste, lus sur un modèle de relief. Ils peuvent différer de quelques mètres du panneau de la gare, et ce n’est pas l’altitude du village."),
             heads=[t("Ski area", "Domaine"), top_, low_, runs_], rows=tall, key=key, first=tall[0],
             row=lambda i, k: [area(i, k), metres(A[k]["high"], l), metres(A[k]["low"], l), km(S(k)["km"], l)], brief=lambda k: (name(k), metres(A[k]["high"], l))),
        dict(**named("steepest"),
             title=t("The 20 steepest pistes in Europe, by their steepest 100 m", "Les 20 pistes les plus raides d’Europe, sur 100 mètres"),
             about=t("The steepest ski runs in Europe, ranked by the gradient of their steepest 100 metres: {a} in {b}, {c} in {d}, and 18 more. Each one opens on a 3D map.", "Les pistes de ski les plus raides d’Europe, classées selon la pente de leurs 100 mètres les plus raides : {a} ({b}), {c} ({d}) et 18 autres. Chacune s’ouvre sur une carte 3D.",
                     a=r0["run"], b=A[r0["key"]]["name"], c=runs[1]["run"], d=A[runs[1]["key"]]["name"]),
             lead=t("{a} in {b} comes first: about {x} over its steepest 100 metres, which is an angle of {y}°. The average over the whole run is {z}: even the steepest pistes are only this steep for a short stretch.", "{a} ({b}) arrive en tête : environ {x} sur ses 100 mètres les plus raides, soit un angle de {y}°. La moyenne de la piste entière est de {z} : même les pistes les plus raides ne le sont autant que sur un court passage.",
                    a=esc(r0["run"]), b=name(r0["key"]), x=percent(r0["most"], l), y=angle(r0["most"]), z=percent(r0["percent"], l)),
             how=t("We slide a 100 metre window down every marked run and keep the steepest. The terrain model has a point about every 30 metres, so a short wall comes out gentler than it is, and a figure can be wrong by about ten points: read this as a list of very steep runs rather than an exact order. Runs that seem to be drawn across a cliff and speed skiing tracks are left out. Many of these are left ungroomed or open only in good snow.",
                   "Nous faisons glisser une fenêtre de 100 mètres le long de chaque piste balisée et gardons la plus raide. Le modèle de relief a un point tous les 30 mètres environ : un mur court y paraît moins raide qu’en vrai, et un chiffre peut se tromper d’une dizaine de points. Lisez donc cette page comme une liste de pistes très raides plutôt que comme un ordre exact. Les pistes qui semblent tracées à travers une falaise et les pistes de kilomètre lancé sont écartées. Beaucoup ne sont pas damées ou n’ouvrent que par bon enneigement."),
             heads=[t("Run", "Piste"), t("Steepest 100 m", "100 m les plus raides"), t("Average", "Moyenne"), t("Length", "Longueur")], rows=runs, key=lambda r: r["key"], first=r0["key"],
             row=lambda i, r: [f'{i}. <i class="dot c{r["level"]}" role="img" aria-label="{t(*ONE[r["level"]])}"></i> <a href="../../../#{r["key"]}-steep-peak{r["nth"]}-{l}">{esc(r["run"])}</a><small><a href="../../{slug(A[r["key"]]["name"])}/">{name(r["key"])}</a></small>', percent(r["most"], l), percent(r["percent"], l), km(r["len"], l)],
             brief=lambda r: (esc(r["run"]), percent(r["most"], l))),
        dict(**named("longest"),
             title=t("The 20 longest ski descents in Europe without a lift", "Les 20 plus longues descentes à ski d’Europe"),
             about=t("The longest descents in Europe that you can ski on piste without taking a lift: {x} in {a}, {y} in {b}. With the drop, the average gradient and the run where each one starts.", "Les plus longues descentes d’Europe à skier sur piste sans reprendre de remontée : {a} ({x}), {b} ({y}). Avec le dénivelé, la pente moyenne et la piste de départ de chacune.",
                     a=A[far[0]]["name"], b=A[far[1]]["name"], x=km(S(far[0])["long"], l), y=km(S(far[1])["long"], l)),
             lead=t("In {a} you can ski {x} in one go, with {y} of drop, and never sit on a lift. It usually takes several runs in a row to make such a descent, so each line gives the first and the last.", "{a} arrive en tête : {x} d’une traite, pour {y} de dénivelé, sans prendre une seule remontée. Une telle descente enchaîne en général plusieurs pistes : chaque ligne indique la première et la dernière.",
                    a=name(far[0]), x=km(S(far[0])["long"], l), y=metres(S(far[0])["fall"], l)),
             how=t("We look for the longest chain of connected runs in each area, without any lift or walk. It is the longest way, not the most direct one, so it can wander along easy paths, and the lower part needs snow down to the valley.", "Nous cherchons dans chaque domaine la plus longue suite de pistes reliées, sans remontée ni marche. C’est le chemin le plus long, pas le plus direct : il peut flâner sur des chemins faciles, et le bas demande de la neige jusqu’en vallée."),
             heads=[t("Ski area", "Domaine"), t("Length", "Longueur"), t("Drop", "Dénivelé"), t("Average", "Moyenne")], rows=far, key=key, first=far[0], row=descent, brief=lambda k: (name(k), km(S(k)["long"], l))),
        dict(**named("vertical"),
             title=t("The 20 ski areas in Europe with the biggest vertical drop", "Les 20 plus grands dénivelés des stations d’Europe"),
             about=t("European ski areas ranked by vertical drop, from the lowest lift to the highest, next to what you can really ski in one descent. {a} comes first with {x}.", "Les domaines skiables d’Europe classés par dénivelé, du point le plus bas au plus haut, avec ce qu’on peut vraiment skier en une seule descente. {a} arrive en tête avec {x}.", a=A[deep[0]]["name"], x=metres(S(deep[0])["span"], l)),
             lead=t("{a} has the biggest difference between its lowest and highest points: {x}. That is not always one descent. In this list, {b} has the most drop along its longest descent without a lift: {y}.", "{a} a le plus grand écart entre son point le plus bas et le plus haut : {x}. Ce n’est pas toujours une seule descente. Dans cette liste, c’est {b} qui offre le plus de dénivelé sur sa plus longue descente sans remontée : {y}.",
                    a=name(deep[0]), x=metres(S(deep[0])["span"], l), b=name(max(deep[:TOP], key=lambda k: S(k)["fall"])), y=metres(max(S(k)["fall"] for k in deep[:TOP]), l)),
             how=t("The drop is the highest point reached by a lift or a run minus the lowest. “One descent” is the drop of the longest way down without a lift, which may not be the one with the most drop.", "Le dénivelé est le point le plus haut atteint par une remontée ou une piste, moins le plus bas. « En une descente » est le dénivelé du plus long chemin sans remontée, qui n’est pas forcément celui qui descend le plus."),
             heads=[t("Ski area", "Domaine"), t("Drop", "Dénivelé"), t("One descent", "En une descente"), top_], rows=deep, key=key, first=deep[0],
             row=lambda i, k: [area(i, k), metres(S(k)["span"], l), metres(S(k)["fall"], l), metres(A[k]["high"], l)], brief=lambda k: (name(k), metres(S(k)["span"], l))),
        dict(**named("easy"),
             title=t("Ski areas for beginners: the 20 in Europe with most easy runs", "Ski débutant : les 20 domaines d’Europe aux pistes les plus faciles"),
             about=t("Which larger ski areas in Europe have the greatest share of green and blue runs? {a} leads with {x}, ahead of {b} and {c}. With the kilometres of each.", "Quels grands domaines d’Europe ont la plus grande part de pistes vertes et bleues ? {a} est en tête avec {x}, devant {b} et {c}. Avec les kilomètres de chacun.",
                     a=A[soft[0]]["name"], b=A[soft[1]]["name"], c=A[soft[2]]["name"], x=percent(100 * easy(soft[0]) / S(soft[0])["km"], l)),
             lead=t("In {a}, {x} of the piste length is green or blue, or {y}. We compare areas with at least {m} km of runs, where a beginner who improves during the week still has somewhere new to go.", "{a} arrive en tête : {x} de la longueur des pistes est verte ou bleue, soit {y}. Nous comparons les domaines d’au moins {m} km, où un débutant qui progresse dans la semaine trouve encore du nouveau.",
                    a=name(soft[0]), x=percent(100 * easy(soft[0]) / S(soft[0])["km"], l), y=km(easy(soft[0]), l), m=LARGE),
             how=t("Each resort chooses its own colours. France, Spain and Scandinavia have green runs for first turns; Austria, Switzerland, Italy and Germany start at blue, so a 0 in the green column does not mean there is nothing for beginners. Colours say nothing about the ski school, the lifts for beginners or the crowds.",
                   "Chaque station choisit ses couleurs. La France, l’Espagne et la Scandinavie ont des vertes pour les premiers virages ; l’Autriche, la Suisse, l’Italie et l’Allemagne commencent au bleu : un 0 dans la colonne des vertes ne veut donc pas dire qu’il n’y a rien pour débuter. Les couleurs ne disent rien de l’école de ski, des tapis ni de l’affluence."),
             heads=[t("Ski area", "Domaine"), t("Easy share", "Part facile"), t("Green + blue", "Vertes + bleues"), t("Green", "Vertes")], rows=soft, key=key, first=soft[0],
             row=lambda i, k: [area(i, k), percent(100 * easy(k) / S(k)["km"], l), km(easy(k), l), km(S(k)["by"][1], l)], brief=lambda k: (name(k), percent(100 * easy(k) / S(k)["km"], l))),
    ]


def angle(p):
    return round(math.degrees(math.atan(p / 100)))


def links(l, T, up, but=None):
    """The other rankings, each with who comes first."""
    t = say(l)
    return '<ul class="areas">' + "".join(f'<li><a href="{up}{x["at"][l]}/">{x["name"]}</a><span>{t("First: {a}, {v}", "En tête : {a}, {v}", a=x["brief"](x["rows"][0])[0], v=x["brief"](x["rows"][0])[1])}</span></li>' for x in T if x is not but) + "</ul>"


def ranking(l, x, T, A, site, brand):
    t = say(l)
    k0 = x["first"]
    app = f"../../../#{k0}-winter-{l}"
    n = len(A)
    out = [f"<h1>{x['title'].split(',')[0]}</h1>", f"<p>{x['lead']}</p>", table(x["heads"], [x["row"](i + 1, r) for i, r in enumerate(x["rows"][:TOP])], x["name"]),
           f'<p class="note">{t("Measured on the {n} ski areas of our map, which has the best known of Europe but not every one.", "Mesuré sur les {n} domaines de notre carte, qui a les plus connus d’Europe mais pas tous.", n=n)}</p>',
           picture(k0, l, A[k0]["name"], app).replace("../../img", "../../../img")]
    single = type(x["rows"][0]) is dict  # of a run in an area that crosses a border, the country is not known
    for land, m in LANDS:
        home = lambda d: d["lands"] + d["ranges"] if len(d["lands"]) == 1 or not single else d["ranges"]
        rows = [r for r in x["rows"] if land in home(A[x["key"](r)])][:m]
        if len(rows) >= 3:
            out.append(f'<h2>{esc(x["name"])} {t(*IN[land])}</h2>' + table(x["heads"], [x["row"](i + 1, r) for i, r in enumerate(rows)], f'{x["name"]} {t(*IN[land])}'))
    out.append(f'<p class="note">{t("Runs of an area that crosses a border are in the first list only.", "Les pistes d’un domaine à cheval sur une frontière ne sont que dans la première liste.") if single else t("An area that crosses a border counts in each of its countries.", "Un domaine à cheval sur une frontière compte dans chacun de ses pays.")}</p>')
    out.append(f'<h2>{t("How this is measured", "Comment c’est mesuré")}</h2><p>{x["how"]}</p>')
    out.append(f'<h2>{t("Other rankings", "Autres classements")}</h2>{links(l, T, "../", x)}<p><a href="../../">{t("All ski maps", "Tous les plans des pistes")}</a></p>{credits(l)}')
    at = lambda q: f"{q}/{RANKING[q]}/{x['at'][q]}/"
    return page(site, l, {q: at(q) for q in LANGS}, x["title"], x["about"], "\n".join(out), f"img/{k0}.jpg",
                [(brand, ""), (t("Ski maps", "Plans des pistes"), f"{l}/"), (t("Rankings", "Classements"), f"{l}/{RANKING[l]}/"), (x["name"], at(l))])


def hub(l, T, A, site, brand):
    t = say(l)
    title = t("Ski area rankings: largest, highest and steepest in Europe", "Classements des stations de ski d’Europe : taille, altitude, pente")
    about = t("Six rankings of {n} European ski areas, all measured on the same map: size, height, vertical drop, longest descents, steepest pistes and easy skiing.", "Six classements de {n} domaines skiables d’Europe, tous mesurés sur la même carte : taille, altitude, dénivelé, plus longues descentes, pistes les plus raides et ski facile.", n=len(A))
    out = [f'<h1>{t("Ski area rankings", "Classements des stations de ski")}</h1>', f"<p>{about}</p>", links(l, T, ""),
           f'<p>{t("Want another order? The map can sort every area, and lists them by country and range.", "Un autre ordre ? La carte peut trier tous les domaines, et les liste par pays et par massif.")}</p><p><a class="go" href="../../#stats-{l}">{t("Compare all areas", "Comparer tous les domaines")}</a></p>',
           f'<p><a href="../">{t("All ski maps", "Tous les plans des pistes")}</a></p>', credits(l)]
    return page(site, l, {q: f"{q}/{RANKING[q]}/" for q in LANGS}, title, about, "\n".join(out), "share.jpg",
                [(brand, ""), (t("Ski maps", "Plans des pistes"), f"{l}/"), (t("Rankings", "Classements"), f"{l}/{RANKING[l]}/")])


def write(docs, site, brand, all_, read):
    """Every ranking in every language. Returns their addresses for the sitemap."""
    found, urls = gathered(all_, read), []
    for l in LANGS:
        T = topics(l, *found)
        for at, text in [("", hub(l, T, found[0], site, brand)), *((x["at"][l] + "/", ranking(l, x, T, found[0], site, brand)) for x in T)]:
            home = docs / l / RANKING[l] / at
            home.mkdir(parents=True)
            (home / "index.html").write_text(text)
            urls.append(f"{l}/{RANKING[l]}/{at}")
    return urls
