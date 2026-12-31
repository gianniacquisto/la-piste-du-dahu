# Ski graph

Turns ski resorts into directed graphs and answers questions about them with networkx. Areas so far, in the Pyrenees: Piau-Engaly, Saint-Lary, Peyragudes, Val Louron, Grand Tourmalet, Luchon-Superbagnères, Luz Ardiden, Cauterets and Gavarnie-Gèdre. In the Alps: Portes du Soleil (from Avoriaz), Via Lattea (from Montgenèvre), Les 3 Vallées, Paradiski, Tignes – Val d'Isère, Grand Massif, Alpe d'Huez, Serre Chevalier, Les 2 Alpes, Megève – Évasion Mont-Blanc, Les Sybelles and Espace Diamant.

Linked resorts are one graph, so every answer can use the pistes of all of them. Avoriaz and Montgenèvre open on their whole linked area; a switch narrows the map to the resort alone.

**Live app: https://gianniacquisto.github.io/ski-graph/**

    python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
    .venv/bin/python -m skigraph.fetch     # download pistes, lifts and terrain (cached in data/)
    .venv/bin/python -m skigraph.export    # write docs/index.html, one self-contained file
    .venv/bin/python -m pytest

- `skigraph/resorts.py`: the resorts, their outlines and the runs recommended for a day.
- `skigraph/build.py`: OSM ways to `nx.MultiDiGraph`. Nodes are junctions, edges are runs, lifts and short walks.
- `skigraph/analyze.py`: one function per question.
- `app/template.html`: the page. Routes, levels, closures and day plans are computed live in the browser; the tests check routes and closures against networkx.

| Question | Method |
|---|---|
| Fastest way from A to B | Dijkstra |
| Best place to meet | `closeness_centrality` |
| Two places farthest apart | weighted diameter, scipy's all-pairs `dijkstra` |
| What can I ski at my level, or with a lift closed | descendants and ancestors of the base |
| Where could I get stuck | reachable from the base, but not an ancestor of it |
| Easiest way down from each lift | shortest path on the lowest colour that connects |
| A recommended day | runs picked from guides and reviews, linked by shortest paths |
| What can I ski in a few hours | greedy: most new skiing per minute, always leaving time to get back |
| Ski every run | directed Chinese postman: `network_simplex`, then `eulerian_circuit` (close to the best on areas where separate loops have to be joined) |
| Longest run without a lift | `dag_longest_path` |
| Steepest runs | average gradient, and the steepest 100 m in a row along the run (red and black only) |
| Most vertical per hour | shortest path back to each lift |
| Where paths cross | `edge_betweenness_centrality` |

Ski speeds, default lift speeds, the 90 second boarding time and walking limits are assumptions, set at the top of `build.py`.

Each colour can be switched on or off. Nothing harder than the hardest one chosen is ever used; an easier colour that is off costs eight times its time, so it only serves as a link.

`#stats` compares all the areas: totals, colours, and a ranking by length, lifts, height, steepness and more. A resort inside a linked area is counted once, with that area.

Directions name the lifts to ride and the pistes to follow, leaving out stretches too short to look for (`SIGN_M` and its neighbours in the template); every section is one tap away. Start and finish are found by searching lift stations and pistes, by tapping the map, or from the phone's location, which stays on the page.

The page is in English and French: it follows the browser language, and addresses like `#avoriaz-fr` open one resort in one language. Text sits inline in the template as `tr('English','French')`.

To add a resort, add an entry to `skigraph/resorts.py` and its lift count to the tests, then check the graph (`wider` ties a resort to its linked area, `links` adds a walk across a village, `skip` leaves out a lift the map shows no way back from, or only off-piste): names, split lifts and missing links differ from place to place.

GitHub Pages serves `docs/` from `main`, so rebuild and push to update the live app.

To check speed, `node bench/bench.js docs/index.html` times dragging, zooming, turning and answering in Chromium (needs [Playwright](https://playwright.dev)); add `--shots dir` to save screenshots and every answer, to compare two builds.

## Licence

The code is under the [MIT licence](LICENSE). The map data is not: it is © OpenStreetMap contributors under the [ODbL](https://www.openstreetmap.org/copyright), terrain comes from [AWS Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) under its sources' own terms, and country borders come from [Natural Earth](https://www.naturalearthdata.com/) (public domain). This covers `data/` and the data built into `docs/`.
