# Ski graph

Turns a ski area into a directed graph and answers questions about it with networkx. First resort: Piau-Engaly.

**Live app: https://gianniacquisto.github.io/ski-graph/**

    python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
    .venv/bin/python -m skigraph.fetch     # download pistes, lifts and terrain (cached in data/)
    .venv/bin/python -m skigraph.export    # write docs/index.html, one self-contained file
    .venv/bin/python -m pytest

- `skigraph/build.py`: OSM ways to `nx.MultiDiGraph`. Nodes are junctions, edges are runs, lifts and short walks.
- `skigraph/analyze.py`: one function per question.
- `app/template.html`: the page. Routes and closures are computed live in the browser; the tests check them against networkx.

| Question | Algorithm |
|---|---|
| Fastest way from A to B | Dijkstra |
| What can I ski at my level, or with a lift closed | descendants and ancestors of the base |
| Ski every run | directed Chinese postman: `network_simplex`, then `eulerian_circuit` |
| Longest run without a lift | `dag_longest_path` |
| Most vertical per hour | shortest path back to each lift |
| Where paths cross | `edge_betweenness_centrality` |

Ski speeds, lift speeds and the 90 second boarding time are assumptions, set at the top of `build.py`.

The page is in English and French: it follows the browser language, and `#en` or `#fr` on the address forces one. Text sits inline in the template as `tr('English','French')`.

To add a resort, add its bounding box and base station to `skigraph/resorts.py`. The tests and a few lines of page text name Piau directly.

GitHub Pages serves `docs/` from `main`, so rebuild and push to update the live app.

## Licence

The code is under the [MIT licence](LICENSE). The map data is not: it is © OpenStreetMap contributors under the [ODbL](https://www.openstreetmap.org/copyright), and terrain comes from [AWS Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) under its sources' own terms. This covers `data/` and the data built into `docs/`.
