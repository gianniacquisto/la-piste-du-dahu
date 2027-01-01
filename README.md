# La Piste du Dahu

Interactive 3D maps for skiing and hiking in the Alps, the Pyrenees and the rest of Europe, from the `la-piste-du-dahu` repository.

Turns ski resorts into directed graphs and answers questions about them with networkx. There are 217 areas in 19 countries so far: the largest of the Alps and of both sides of the Pyrenees, and well-known ones from Trysil, Åre, Levi and Glenshee to Jasná, Bansko and Sierra Nevada. `skigraph/resorts.py` lists them all.

Linked resorts are one graph, so every answer can use the pistes of all of them. Avoriaz and Montgenèvre open on their whole linked area; a switch narrows the map to the resort alone.

**Live app: https://lapistedudahu.eu/**

How the parts fit together: [ARCHITECTURE.md](ARCHITECTURE.md).

    python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
    .venv/bin/python -m skigraph.fetch     # download pistes, lifts, summits, villages, toilets, restaurants, bars, shops and terrain (cached in data/)
    .venv/bin/python -m skigraph.trails_fetch  # download footpaths for the summer map (also cached; slow when Overpass is busy)
    .venv/bin/python -m skigraph.tours     # download ski touring routes (also cached)
    .venv/bin/python -m skigraph.live      # download the names LiftRadar uses for lifts and pistes (also cached)
    .venv/bin/python -m skigraph.export    # write docs/: the page, and the runs and footpaths of each area
    .venv/bin/python -m pytest

- `skigraph/resorts.py`: the resorts, their outlines and the runs recommended for a day.
- `skigraph/build.py`: OSM ways to `nx.MultiDiGraph`. Nodes are junctions, edges are runs, lifts and short walks.
- `skigraph/outlines.py`: lines for pistes that are only mapped as outlines, as at Cairngorm.
- `skigraph/analyze.py`: one function per question.
- `skigraph/trails.py`: footpaths to the summer walking graph.
- `skigraph/peaks.py`: the summits named on the map.
- `skigraph/places.py`: the country and mountain range of each area.
- `skigraph/villages.py`: the towns, villages and hamlets named on the map.
- `skigraph/amenities.py`: the toilets, restaurants, bars and shops.
- `app/template.html`: the page. Routes, levels, closures and day plans are computed live in the browser; the tests check routes and closures against networkx.

| Question | Method |
|---|---|
| Ways from A to B | Dijkstra: the fastest, then again with what it used counting for more, or left out, for up to two others |
| Best place to meet | `closeness_centrality` |
| What can I ski at my level, or with a lift closed | descendants and ancestors of the base |
| Where could I get stuck | reachable from the base, but not an ancestor of it |
| Which pistes are flat on a snowboard | stretches of 200 m or more under 3%, from the terrain |
| Easiest way down from each lift | shortest path on the lowest colour that connects |
| A recommended day (hidden for now, `PICKS` in `export.py`) | runs picked from guides and reviews, linked by shortest paths |
| What can I ski in a few hours | greedy: most new skiing per minute, always leaving time to get back |
| Ski every run | directed Chinese postman: `network_simplex`, then `eulerian_circuit` (close to the best on areas where separate loops have to be joined) |
| Longest run without a lift | `dag_longest_path` |
| Steepest runs | average gradient, and the steepest 100 m in a row along the run (red and black only) |
| The random skier | a Markov chain that picks each way on with equal chance: its stationary distribution, and expected hitting times from the fundamental matrix |
| So near, yet so far | all-pairs `dijkstra`, over places 50 to 200 m apart |
| Graph lab, under *Compare* | how hops grow with the number of junctions, ways per junction, first digits of piste lengths against Benford's law, and the strangest areas. *Most vertical per hour*, from the shortest path back to each lift, and the busiest junction, from `edge_betweenness_centrality`, are rankings there |

Default lift speeds, the 90 second boarding time and walking limits are assumptions, set at the top of `build.py`. Ski speeds come from the [GPS tracks of 1,259 skiers at La Plagne](https://arxiv.org/abs/2011.11976), stops on the piste included: one for each colour, where black is slower than blue and red. "Your level" in the settings (beginner, intermediate or advanced) makes every ski time longer or shorter.

Each colour can be switched on or off. Nothing harder than the hardest one chosen is ever used; an easier colour that is off costs eight times its time, so it only serves as a link. The longest run and the steepest runs are stricter: they use the chosen colours alone, and say how much of the way has no colour on the map.

**On a snowboard.** The settings switch between ski and snowboard. On a snowboard the flat stretches are dotted on the map, listed by piste and named in directions, and their length is counted at 1.5 m/s, pushing on one foot. That time counts double when looking for a route, so it goes around a flat where that costs less. Skiers and snowboarders can avoid drag lifts too, with the button on a route: it is remembered, applies to day plans as well, and drag lifts are then used only where nothing else leads there. `flats()` in `analyze.py` finds the stretches. They are estimates: where a track crosses a steep slope the terrain data is too rough to tell, and nothing is marked. The reference answers worked out ahead of time (where to meet, farthest places, every run) stay those of a skier, and say so.

`#stats` compares all the areas: totals, colours, and a ranking by length, lifts, height, steepness and more. A resort inside a linked area is counted once, with that area.

Directions name the lifts to ride and the pistes to follow, leaving out stretches too short to look for (`SIGN_M` and its neighbours in the template); every section is one tap away. **Start** shows one step at a time in large type, with a sketch of it. Every way has it: from A to B, to a toilet, restaurant or shop, to the start of a touring route, a mapped hike, a waymarked route (a step to each landmark) and the day plan. Start and finish are found by searching lift stations and pistes, by tapping the map, or from the phone's location.

**Where am I?** on the map marks the visitor's position, names the nearest piste or lift and follows them until the map is dragged. It asks for permission once, stays on for later visits until the button is tapped again and is used on the page only, never sent anywhere. Inside the resort, up to 2 km from a junction, routes start from there unless another start is picked. `track()` and `mine()` in the template are the only way to the position; a position less certain than `VAGUE` metres is not used.

## Open today

The page asks [LiftRadar](https://liftradar.eu/api) (CC BY 4.0) which lifts and pistes the resorts report open, and routes, day plans and distances avoid what is closed. The browser asks it directly, when an area opens and at most once an hour after that, so there is no server and no scheduled job. LiftRadar reads the resorts at about 08:20, 09:40 and 13:40, so a lift that closes later still shows as open; the page always gives the time of the report.

- **Never open by mistake.** A lift or piste is open or closed only when a report read today says so, by an id and name known here. A report from another day, one the resort itself dated earlier, two that disagree or none at all make it unknown. Unknown ones stay in routes and are listed under them (`today` in the template).
- Nothing is avoided when the report was read before 09:30 (`EARLY`), as lifts that have not started yet read as closed, from 17:00 (`LATE`), as visitors are then planning another day, or when no lift at all is open. When closures leave no way from A to B, the usual route shows with what is closed on it. One tap includes what is closed.
- `skigraph/live.py` works out ahead of time which of LiftRadar's lifts is which of ours, by name, then by the height of both ends or, for pistes, height and colour. What cannot be told apart is left out. It writes `docs/live/<area>.js`; areas without one say that openings are not known.
- Run `python -m skigraph.live` and then the export at the start of a season, or when many lifts of an area show as unknown. `data/live.json` holds names, ids and heights only, never a state. The heights come from OpenSkiData (© OpenStreetMap contributors, ODbL).
- The files read are marked experimental by LiftRadar and may change without notice; everything then shows as unknown.

## Weather

Each area opens with a line of weather: the temperature at its highest lift, and the snow, wind or sky to expect. It leads to `#piau-weather`: now, the next 24 hours and seven days, at the top or the base, with new snow, gusts and the freezing level.

The browser asks [Open-Meteo](https://open-meteo.com/) directly, with no key and no server. It is free for non-commercial use only, up to 10,000 calls a day, under CC BY 4.0, so the credit under the forecast has to stay. Its terms count voluntary donations as non-commercial, which covers the Buy Me a Coffee button. Check them again before adding adverts or anything paid. A forecast is asked for again after half an hour (`FRESH`). The last six areas are kept in the browser for a day (`KEPT`), so there is something to read without signal; the page then says how old it is. These are model estimates, not the resort's own measurements, and snow depth is left out on purpose because models are poor at it in mountains. The welcome film shows Zermatt's weather beside its lifts.

## Navigate: directions, toilets, restaurants, bars and shops

**Navigate** is a button on the winter map, apart from the tabs (`NAV` in the template). It opens `#avoriaz-go`: a search box that leads to the way from A to B, and each kind of place once, with the closest one and the time to it. The kinds are toilets, restaurants, bars, places to buy a ski pass, ski rental, ski schools, groceries, bakeries, pharmacies and cash machines (`GROUP`).

Picking a kind (`#avoriaz-eat`) shows those on the map and lists them by the time to get there from a lift, a piste, a village or the phone's location, on the colours the visitor skis. **Closest toilet** (or restaurant, and so on) takes the phone's location and opens the first of the list. A place shows what OpenStreetMap knows of it (food, terrace, hours, phone, website, menu), the piste and lift beside it, how long it takes, the way there (`approach()`, as for ski touring, but keeping to streets and paths where there are some, and searching up to 3 km around when none is near) and the other places around it. The map then shows every kind around it, the chosen kind filled in. **Photos and reviews** opens a Google Maps search for its name and village. Outside Navigate, toilets, restaurants and bars by the pistes show once the map is zoomed in.

`skigraph/amenities.py` keeps what lies within 1 km of a piste or lift station and leaves out private toilets. "By the pistes" means within 120 m (`PISTE_M`). Cafés, fast food and staffed mountain huts count as restaurants, pubs as bars. A sports shop counts as ski rental if the map says so or its name is that of a rental chain (`RENTS`); the others are listed with a line that says to ask first. Ski schools are found by tag or by name (`SCHOOL_NAME`), as many are mapped as a plain building or office. Most ticket counters do not say on the map what they sell: one counts as selling ski passes by its name or the lift company, or, when it has no telling name, within 150 m of a lift (`sells_passes()`). Opening hours are shown as mapped and are not used to hide anything, since few places have them.

## Ski touring

Where OpenStreetMap has ski touring routes (`piste:type=skitour`) around a resort, a **Touring** tab draws those that start within 500 m of a lift or piste (`START_M` in `tours.py`), to pick there or from a list, with length, climb, time up, a height profile and a GPX file. Six Pyrenean areas have none there and use [Camptocamp](https://www.camptocamp.org) instead: up to 30 routes each with a drawn track and a ski rating of at most 3.3, best documented first (`CAMP_*` in `tours.py`).

- `skigraph/tours.py` downloads them (`python -m skigraph.tours`, cached in `data/tours*.json`), joins their pieces and measures them. They stay out of the graph, so no route, day plan or total uses them. Away from the pistes the app never makes one up.
- **Beside the pistes** (`beside()`): up to eight climbs per area, from the base or a lift near a village to the top of a lift, along the easiest pistes and never a black one. They are worked out from the piste map, and the page says so and asks visitors to check with the resort. Areas in Italy, where climbing on pistes is forbidden unless the resort allows it, and areas in `NO_CLIMB_AREAS` have none.
- Stretches on ground of 30° or more are red. That is the steepness of the ground itself, read across 50 m of terrain data, so short steep pitches are missed and slopes above the route are not looked at. The page says that it knows nothing about snow or avalanche risk.
- Time up is Munter's rule at 4 units an hour, a unit being 1 km or 100 m of climb.
- **Getting to the start** (`approach()` in the template) finds the quickest way from a lift, a piste, a village or the phone's location. It joins the winter graph to the roads, tracks and paths graded easy in `docs/summer/`, loaded only when lifts and pistes do not lead there. Other summer paths are never used, since they can cross avalanche slopes in winter, and at most 300 m at either end is off the map. Beyond 6 km on foot it only offers directions by car, a Google Maps link that carries the start and nothing about the user.
- Unnamed routes are called after the landmark at their top, or the nearest one.

## Summer

A Winter / Summer switch swaps the pistes for footpaths. `#piau-summer` opens one directly. From May to October the app opens on summer, and the rest of the year on winter, by the device's date (`WARM`). An address that names a season (`#piau-winter`) or a question about pistes opens that one whatever the date.

- **Map a hike**: up to eight stops, one way, there and back, or as a loop that avoids the way out (paths already used cost three times their time). It gives distance, climb, time, difficulty, a height profile, directions and a GPX file.
- **Waymarked routes**: the signed walking routes in OpenStreetMap that cross the map, drawn in the colour of their difficulty and picked there or from a list. Where several share a path, a tap opens the shortest and lists the others. The open route shows its length, climb, descent, walking time, difficulty, height profile, kinds of path, the landmarks along it with the time to each, a link to drive to its start and a GPX file, and can be turned round. OpenStreetMap gives its paths in no order, so `tread()` works out how to walk them: branches and variants stay on the map but out of the figures, and gaps are named.
- **Where can I walk in a few hours**: huts, lakes, passes and peaks that can be reached and returned from in time.

Times follow DIN 33466: 4 km/h on the flat, 300 m/h up, 500 m/h down, the smaller part counting half. Difficulty is OSM's `sac_scale` in four steps; paths without one are shown as not graded and are always allowed, with a warning. Lifts are only landmarks, because OSM rarely says which run in summer. The map reaches 2 to 4 km beyond the ski area.

Footpaths load from `docs/summer/<resort>.js` when a summer map is first opened.

## The page

`docs/index.html` holds the page, the map of all areas and a few figures for each one. The runs, lifts, relief and answers of an area load from `docs/winter/<resort>.js` when it is opened, so adding areas barely slows the first visit.

The app is in English, French and 22 more European languages: it follows the browser language, the settings have a list, and addresses like `#avoriaz-fr` open one resort in one language. English and French sit inline in the template as `tr('English','French')`. The others are in `app/lang/<language>.json`, by English text; `skigraph/langs.py` explains how values and plurals are written. After adding or changing a text, run `python -m skigraph.langs`, which lists what each language lacks, and translate it. Until then it shows in English. The texts of the plain pages for search engines are in `app/lang/pages/`, in the same way. The notes on single resorts and the privacy note are in English and French only.

It opens light or dark to match the device and changes with it. The half-filled circle picks the other look, which is kept in the browser until the device's own look is picked again. Colours used by the page are the CSS variables at the top of the template; colours drawn on the map are in `THEMES`.

The tabs of a resort are activities: skiing, ski touring where there are routes, and hiking where there is a summer map (`ACTS`). Skiing opens on the four colours and a tile for each question (`NAME`, `GIST`). Each question has its own address, such as `#avoriaz-steep-en`, so the browser's back button returns to the tiles. The map of a resort turns slowly once it is opened, until the map is touched or something is picked; it stays still with reduced motion set on the device. Tapping a piste or lift on the map shows its details, except while choosing a start and finish. On phones the panel slides over the map and rests at one of three heights (`SNAP`). It can also be put away altogether, with the arrow at its top or by dragging it down past the lowest height, and a **Show panel** button brings it back. On wide screens a tab on the edge of the side column does the same (`stow()`). The top bar is 60 px high there (`BAR`), the seasons are icons on the home page, and the gear opens the settings: text size, light, dark or automatic, piste colours that stay apart with red-green colour blindness (`APART`), language, and a button to add the app to the home screen. Where the browser has an install window the button opens it; on iPhone and iPad, which have none, it says where to tap (`toScreen()`). It is hidden once the app is installed. Text size starts from the phone's or browser's own setting where the browser shares it (`phoneSize`) and zooms everything but the map (`--z`). Buttons are at least 44 px high. Each area opens with the colours picked last. **Units**: everything stays metric inside, and `ht()`, `kms()`, `dist()`, `deg()`, `cm()` and `kmh()` turn it into feet, miles and °F where it is written out, so new text should use them and never add " m" or " km" itself. The settings also list the saved maps (`stored()`) and hold the links under About (`about()`).

A first visitor at the bare address gets the **welcome page**: a film of about a minute that plays by itself. The camera goes once around one real area while the app answers its own questions there: a route, colours, a closed lift, a day, the nearest toilet, saving the resort for offline use (shown, not done), touring and summer. It skips like stories: tap the right side for the next stop and the left third for the one before, hold to pause, or use the arrow keys. The other controls are pause, language and the way into the app; with reduced motion set on the device, it cuts between still views. It ends on the map of all areas with a search box. Links to an area, anyone who has used the app on that device, saved areas and the installed app skip it. `#welcome` or "Watch the tour of the app" at the end of the home page opens it again. The area, route and touring route are `GUIDE` in the template; to show a new feature, add an entry to `stops`.

**Ways from A to B** (`ways()`): up to three to choose from. The others take at most 35% and four minutes longer than the fastest, are no harder, and differ by their lifts and pistes for at least 30% of the time on them. Drag lifts, or any lift or piste of the route shown, can be left out for that area until it is closed.

On a phone the home page opens on the map of all areas, with two more tabs: the list of areas, highest first (`#list`), and the comparison (`#stats`). Zoom in on that map to see the pistes, and further to open an area; zoom out of an area to come back. The land goes on around an open area once its map is moved, with the areas next to it: move the map across to one, or tap its name, to open it. In **How do I get from A to B?**, Start shows the directions one step at a time in large type.

**Favourites** are kept in the browser, on that device only. The star in the top bar saves the open area; the star beside the name of a waymarked or ski touring route saves that route. They are listed at the top of the home page, above the areas saved offline, and a route opens straight on its map.

**Save for offline** keeps an area on the device, so its map and routes open without signal; saved areas come first on the home page. Links and areas that were not saved still need a connection.

The relief is shaded per pixel with WebGL 2, with a coarser ring of mountains around each resort (`AROUND` in `fetch.py`) for the skyline. Without WebGL 2 the map is drawn with flat shades and no ring.

Summits are named with their height, which phones show once zoomed in. OpenStreetMap has several hundred around each resort, so those farthest from any higher summit come first, and a Wikipedia article counts double. Names hidden behind higher ground are left out.

Villages are picked the same way, by their distance to a larger one, and more of them show once zoomed in, as do hamlets away from the pistes. The `places` of a resort in `resorts.py` are always named and in larger type; the rest come from OpenStreetMap (`villages.py`), leaving out those that repeat one of `places`.

The map of all areas shows every country with an area whole (`COUNTRIES` in `fetch.py`) and fades out over the 175 km around them, so it has no visible edge. For an area in a new country, add the country there, widen `REGION` to some 200 km around it, delete `data/raw/countries.json` and `borders.json`, and run the download again; a test checks that every area lies in one of the countries.

Two menus narrow that map to a country, a mountain range or both, and move it there; on wide screens the list beside it follows. The choice is in the address, as in `#map-france-alps`. An area on a border counts in both countries. `skigraph/places.py` reads both from the label of the area (`area` in `resorts.py`), so a label in a new country or range needs a line there; the tests check it against the borders.

To add a resort, add an entry to `skigraph/resorts.py` and its lift count to the tests, run both downloads, then check the graph (`wider` ties a resort to its linked area, `links` adds a walk across a village or between two runs, `picks` are the runs recommended for a day, left out where no guide to them was found, `skip` leaves out a lift the map shows no way back from, or only off-piste, `join` puts together a lift mapped in pieces, `outlines` draws the pistes, or takes their names, from outlines): names, split lifts and missing links differ from place to place.

The home page is one address in all languages. What search engines and link previews read there (`share`, `areas`) is in French, with "plan des pistes" beside the name, since that is what most people type; in English they search for "ski map". Avoid "carte des pistes", which mostly brings up cycle paths.

GitHub Pages serves `docs/` from `main`, so rebuild and push to update the live app. `python -m skigraph.export <resort> ...` rebuilds only the areas named, and the page.

The name is `NAME` and the public address `SITE` in `skigraph/export.py`. They feed the page, the link preview, the sitemap and, for a domain of its own, `docs/CNAME`; set up the domain's DNS before merging a change to it. The icons and the preview picture are in `app/static/`. Browsers without scripts read the plain list of areas that the page starts with (`areas`), which links to the pages below.

To check speed, `node bench/bench.js docs/index.html` times dragging, zooming, turning and answering in Chromium (needs [Playwright](https://playwright.dev)); add `--shots dir` to save screenshots and every answer, to compare two builds.

## Pages for search engines

The map is one address, so search engines see one page. `skigraph/pages.py` therefore writes a plain page per area in each of the 24 languages, from the same data: `docs/fr/cauterets/`, `docs/en/cauterets/`, `docs/de/cauterets/` and so on, with the picture, figures, every named run and lift, and links into the map. Areas with at least `TOURS` touring routes also get a page about them, and the start of each language, such as `docs/fr/`, lists everything. The export makes them all again each time and puts them in the sitemap; addresses come from the area's name, so renaming an area moves its page.

The privacy note is two more of these pages, `docs/en/privacy/` and `docs/fr/confidentialite/`, linked from every page and from the foot of the app. Other languages link to the English one.

Two more kinds of page are made the same way, and a test checks both:

- **Rankings** (`skigraph/ranks.py`, at `docs/fr/classements/`, `docs/en/rankings/` and the same in the other languages): the largest and highest areas, the biggest drops, the longest descents, the steepest pistes and the most easy skiing, each for Europe and a few countries. All are measured on our own data, and each page says how. Runs mapped across a cliff are left out (`JUMP` in `pages.py`).
- **Resorts inside a linked area** (`skigraph/parts.py`), such as Val Thorens in Les 3 Vallées. `PARTS` lists them with the villages each covers. A page holds only the pistes that lead down to that resort first and the lifts that start there, so no two repeat each other, plus ski times to its neighbours.

They share `app/static/page.css`. Their pictures, also used as link previews, are taken from the built map: run `node bench/pictures.js <area>` for a new area, or without names after a change to how the map looks. An area's resorts get theirs in the same run. It starts Python for them: set `PYTHON` if yours is not `python`.

## Licence

Routes from Camptocamp (`data/tours_camptocamp.json`, and those built into `docs/`) are © its contributors under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/), simplified; each one links to its page.

The typeface is [Barlow](https://github.com/jpt/barlow), © The Barlow Project Authors, under the SIL Open Font License (`app/static/fonts/OFL.txt`).

The code is © 2026 Gianni Acquisto, under the [GNU Affero General Public License, version 3 only](LICENSE) (AGPL-3.0-only): anyone may use and change it, but whoever runs a changed version as a website must offer its visitors that version's source under the same licence. Versions published before this change were under the MIT licence. The rest of the map data is not under the AGPL: it is © OpenStreetMap contributors under the [ODbL](https://www.openstreetmap.org/copyright), terrain comes from [AWS Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) under its sources' own terms, except in seven areas in Sweden and Finland, where it is Copernicus DEM GLO-30 (© DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA; all rights reserved), and country borders come from [Natural Earth](https://www.naturalearthdata.com/) (public domain). This covers `data/` and the data built into `docs/`.
