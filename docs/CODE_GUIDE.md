# CODE GUIDE — ProVision 2.0 · Mindanao Construction Supply Network Mapping System

Owner: `project-manager`. Written for D-056 (2026-12-13). A reader's guide to the code: for the instructor reading it, and for defending it live.
Where this guide and the code disagree, the code wins; tell the PM so the guide is fixed.

---

## 1. The big picture in five lines

1. The data (15 hubs, 22 road corridors, rate tables) lives in `data/` as CSV/JSON files.
2. The **core** (`src/`) loads it, builds our own graph and hash table, and runs our own Kruskal and Dijkstra.
3. Every corridor gets one weight: the ₱ per ton to move a full truck load over it, for one truck type.
4. **Kruskal** picks the cheapest set of corridors that still connects every hub (the contracted network). **Dijkstra** finds the cheapest route for one order, and we compare it with the route that may use contracted corridors only.
5. The **UI** (`streamlit_app.py`, `ui/`) only asks the core for results and draws them on a Leaflet map. It never computes a path, a tree, a hash or a cost.

---

## 2. Layer map: who may import what

| Layer | Files | May import | May NOT import |
|---|---|---|---|
| **Core** | `src/*.py`, `main.py` | Python standard library only (`csv`, `json`, `math`, `os`, `sys`, `dataclasses`, `typing`, `argparse`, `unittest`), other `src.*` modules; `main.py` also the pure `ui/formatters.py` and `ui/logic.py` | `networkx`, `igraph`, `scipy`, `numpy`, `heapq`, `queue`, `graphlib`, `collections`, any UI or network library, `tools` |
| **UI** | `streamlit_app.py`, `ui/*.py` | stdlib + `streamlit`, `folium`, `streamlit_folium`, `branca`, `pandas`, `pydeck`, `src.*`, `ui.*` | any graph / hashing / shortest-path / routing library, any network call (`requests`, `urllib`, `httpx`, ...), `tools` |
| **Tools** | `tools/*.py` | stdlib incl. `urllib` (run by hand to prepare data files) | must never be imported by another layer |
| **Tests** | `tests/*.py` | `unittest`, the module under test, `tests/fake_graph.py`, Streamlit `AppTest` for page tests | — |
| **Scripts** | `scripts/*.py` | stdlib (`ast`, `os`, `sys`) | — (they read code as text; they never import it) |

Extra rule for the hand-built data-structure files (`src/hash_table.py`, `src/graph.py`, `src/union_find.py`, `src/min_heap.py`, `src/kruskal.py`, `src/dijkstra.py`, `src/rates.py`, `src/planner.py`; list `NO_DICT_SET_FILES` in `scripts/check_restrictions.py`): **no Python `dict` or `set`**. They use lists and our own classes instead.

All of this is checked automatically by `scripts/check_restrictions.py`.

---

## 3. File by file

### 3.1 Core (`src/`)

**`src/data_loader.py`** — The only file in the project that opens data files. Reads `nodes.csv`, `edges.csv`, `config.json`, the three rate tables (`trucks.csv`, `crew_rates.csv`, `corridor_fees.csv`), `corridor_shapes.geojson` and `mindanao_outline.json` into simple record classes (`NodeRecord`, `EdgeRecord`, `TruckType`, `CrewRate`, `CorridorFee`, `CostConfig`, `CorridorShape`). Every bad value raises `DataError` naming the file and line. The `validate_*` functions are reused when the user edits the rate tables in the app. Called by `network.py` and `rates.py`.

**`src/hash_table.py`** — Our own hash table with separate chaining (`HashTable`, `ChainNode`). Used for every name lookup: hubs, cities, truck types, crew roles and corridor fees. Called by `network.py` and `rates.py`; shown live in the "Under the hood" panel.

**`src/graph.py`** — Our own undirected weighted graph stored as adjacency lists (`Graph`, `Edge`). Each `Edge` keeps an `edge_id` (its position in the full edge list) so every copy, MST edge or route edge can still find its road shape. `copy()` and `subgraph_from_edges()` make new graphs and never change the original. Called by `network.py`, `kruskal.py`, `dijkstra.py`, `routing.py`.

**`src/rates.py`** — `RateTables`: the truck, crew and corridor-fee tables, each stored in a `HashTable`. Corridor fees use the composite key `corridor_key(a, b)` = `"a|b"` with the two names normalised and sorted, so both directions give the same key. `with_overrides()` returns a new, re-validated `RateTables` for the user's edits. Built by `build_rate_tables()`; used by `cost_model.py` and `network.py`.

**`src/cost_model.py`** — Turns rates into pesos. `edge_cost_per_ton()` is the corridor weight for one truck: [km × (diesel ÷ km/L + maintenance ₱/km + crew ₱/km) + fee per trip] ÷ payload tons. `crew_cost_per_km()` turns daily crew pay into ₱/km. Worked example, Davao–Tagum (55 km, 10-wheeler, fee ₱150): (60 ÷ 3.5 + 9.00 + 3300 ÷ 400) = 34.39 ₱/km; (55 × 34.39 + 150) ÷ 15 t = **₱136.11/ton**. `trip_breakdown()` prices a whole order (trips, trip days, fuel, crew, maintenance, fees) as a `CostBreakdown`; `leg_breakdowns()` splits it per corridor so the legs add up exactly to the total. Called by `network.py`, `planner.py`, `ui/results.py`.

**`src/network.py`** — Puts it all together. `build_network()` loads the files, adds each hub to the graph and the hash table, resolves each corridor's two names through the hash table, checks the graph is connected, sets the weights for the planning truck, adds city keys ("Davao City" and "Davao"), and matches road shapes to edges. The `Network` object holds `graph`, `lookup`, `nodes`, `config`, `rates`, `truck_name`, `shapes`. `find(name)` is the one place every name is resolved; `reweighted()` returns a new Network for another truck or price; `shape_of(edge)` gives the points to draw.

**`src/union_find.py`** — Disjoint sets (`UnionFind`) for Kruskal: tells whether two hubs are already connected by chosen corridors. Called by `kruskal.py`.

**`src/kruskal.py`** — `kruskal_mst(graph)` returns an `MSTResult` (edges, total ₱/ton, total km) plus a `KruskalStep` for every corridor looked at, which drives the Kruskal slider in the Network plan panel. Called by `planner.py`, `ui/state.py`, `ui/intro.py`, `main.py`.

**`src/min_heap.py`** — Our own binary min-heap (`MinHeap`), the priority queue for Dijkstra. Called by `dijkstra.py`.

**`src/dijkstra.py`** — `dijkstra(graph, source)` gives the cheapest cost to every hub (`dist`) and the previous hub on that path (`prev`). `reconstruct_path()` walks `prev` back into a `PathResult` (hubs, edges, ₱/ton, km). `shortest_path()` does both. Called by `routing.py`.

**`src/routing.py`** — Route services on top of Dijkstra. `compare_routes()` / `compare_routes_via()` return a `RouteComparison`: the cheapest route on the full graph vs. the route on contracted (MST) corridors only, with the extra ₱ and %. `route_via()` runs Dijkstra twice (source → depot → target). `cheapest_supplier()` runs one Dijkstra from the destination and ranks every supplier. `order_total()` = ₱/ton × tons. Called by `planner.py`, `ui/results.py`, `main.py`.

**`src/planner.py`** — The delivery planner. `plan_delivery()` takes the planning-truck MST (the contracted network does not change with the chosen truck), reweights the network for the chosen truck, maps the MST corridors onto that graph by `edge_id` (`map_onto_graph`), compares routes and prices the cheapest one. `recommend_truck()` does this for every truck and sorts by total cost (ties: fewer trips). Returns `TruckOption` objects. Called by `ui/state.py` and `main.py`.

**`src/metrics.py`** — `compute_kpis(graph, mst)` returns a `NetworkKpis` for the stat strip: hubs, corridors, cost of all corridors vs. the contracted network, savings and %. Read-only.

**`src/serializers.py`** — Turns core results into plain JSON-ready dicts/lists (D-018): `network_to_json`, `mst_to_json`, `path_to_json`, `comparison_to_json`, `lookup_to_json` (with bucket and chain position), `breakdown_to_json`, `plan_to_json`, `rate_tables_to_json`. Used for the CSV/JSON downloads and the "Under the hood" tables.

### 3.2 UI (`streamlit_app.py`, `ui/`)

**`streamlit_app.py`** — The single page, top to bottom: intro overlay (once per session), top bar with hub search, stat strip, the big map (2D or 3D), the Plan a delivery panel, results, the Network plan and Under the hood expanders, footer. Calls the `render_*` functions of the `ui/` files in order.

**`ui/state.py`** — Everything Streamlit must remember between reruns: the cached base network, cached networks/MSTs/plans per rate settings, plan inputs, edited rate tables, the generated plan, the focused hub, the map layer. `generate_plan()` stores the inputs; `current_plan()` turns them into core results. Every name goes through `network.find()`.

**`ui/plan_panel.py`** — The "Plan a delivery" panel: supplier, optional via depot, destination, load, diesel price, truck, Recommend truck, the four rate-table tabs with validation, Reset and Download, and the Generate button.

**`ui/results.py`** — After Generate: metric tiles, the stacked cost bar, the contracted-only callout, the cheaper-supplier tip, the legs table, the Recommend-truck table and the downloads. All numbers come from `src/`.

**`ui/map_view.py`** — Builds the folium (Leaflet) map: layers All / Contracted / My route, hub markers with popups, corridor lines from `network.shape_of`, the compact Kruskal map, and the legend.

**`ui/map3d.py`** — The same map in 3D with pydeck: low-poly hub models, corridors and the raised route.

**`ui/network_plan.py`** — The "Network plan" expander: MST totals and savings, the Kruskal step slider with Play, and the contracted-corridors table. It replays `mst.steps`; it computes no tree.

**`ui/under_the_hood.py`** — Shows the hash table (bucket chart, chains, where a searched name landed) and the data files as tables.

**`ui/intro.py`** — The "Mindanao draws itself" intro: pure SVG + CSS, built from the network, the MST and the outline file. No JavaScript.

**`ui/logic.py`** — Pure helpers (standard library only) that turn core results into rows, labels and choices, and validate rate-table edits. Testable without Streamlit; also used by `main.py`.

**`ui/formatters.py`** — Pure text formatting: `peso()`, `km()`, `tons()`, `percent()`, tooltips and captions.

**`ui/theme.py`** — Colours, global CSS and small HTML builders (top bar, stat strip, legend, popups, stacked bar, bucket chart).

**`ui/__init__.py`** — Package marker; imports nothing.

**`main.py`** — Command line only. `python main.py --selftest` builds the network, runs Kruskal, one route comparison, one cost breakdown, Recommend truck, a via-depot route and the cheapest-supplier ranking, prints them and exits 0 (1 on any error).

### 3.3 Tools, tests, scripts

**`tools/fetch_road_geometry.py`** — Run by hand once. Asks the public OSRM server for the road shape of each corridor and writes `data/corridor_shapes.geojson`. Shapes are for drawing only; costs use the distances in `edges.csv`. Prints WARN lines when a shape looks wrong.

**`tools/build_hub_models.py`** — Run by hand. Builds the four low-poly 3D hub models (`static/models/*.glb`) with the standard library only.

**`tools/build_mindanao_outline.py`** — Run by hand. Downloads the Natural Earth country outlines, keeps Mindanao, simplifies it with our own Ramer–Douglas–Peucker and writes `data/mindanao_outline.json` for the intro.

**`tests/`** — One `test_<module>.py` per module (unittest). `tests/fake_graph.py` is a tiny stand-in graph so the algorithm tests do not depend on `src/graph.py`. `tests/test_app_pages.py` drives the real page with Streamlit's `AppTest`.

**`scripts/check_restrictions.py`** — Reads every file's imports (with `ast`) and fails on a forbidden import, a missing header, or a `dict`/`set` in a data-structure file.

**`scripts/check_comments.py`** — Read-only comment audit (D-056): header, `# SECTION:` blocks, module docstring, a docstring on every class and function. Must report 0 gaps.

---

## 4. One delivery plan, from click to result

The user picks *From*, *Via* (optional), *To*, tons and a truck, then presses **Generate plan**.

1. **Startup (once, cached):** `ui/state.py` calls `build_network("data")`. Files → `data_loader` → `build_rate_tables` → `Graph` + `HashTable` → weights for the planning truck (`set_truck_weights` → `edge_cost_per_ton`) → `Network`.
2. **Click Generate:** `state.generate_plan()` resolves the three names with `network.find(name)` → `HashTable.get` (normalise key → `hash_key` → walk that bucket's chain). It stores the inputs and a snapshot of the rate tables in session state.
3. **Rerun:** `state.current_plan()` rebuilds the rate tables if they were edited (`RateTables.with_overrides`, re-validated) and calls `planner.plan_delivery(...)` (or `recommend_truck` for every truck).
4. **Contracted network:** `planning_mst()` → `network.reweighted(config, rates, planning_truck)` (a new graph copy; the cached one is never changed) → `kruskal_mst()` → sort corridors, then `UnionFind.union` for each.
5. **Chosen truck:** `reweighted(..., truck_name)` gives a new graph with this truck's weights; `map_onto_graph()` swaps the MST edges for this graph's edges by `edge_id`.
6. **Routes:** `compare_routes_via()` → `route_via()` / `shortest_path()` → `dijkstra()` (with `MinHeap`) + `reconstruct_path()`, once on the full graph and once on `subgraph_from_edges(mst.edges)`. Result: `RouteComparison` (cheapest, contracted-only, extra ₱ and %).
7. **Pesos:** `cost_model.trip_breakdown()` prices the cheapest route for the real load → `CostBreakdown`; `ui/results.py` also calls `leg_breakdowns()` for the legs table and `cheapest_supplier()` for the tip.
8. **Downloads:** `serializers.plan_to_json()` and `mst_to_json()` → plain dicts → CSV/JSON files.
9. **Drawing:** `ui/map_view.build_map()` (or `ui/map3d.build_deck()`) draws the route edges with `network.shape_of(edge)`; `ui/results.py` shows tiles, bar and tables formatted by `ui/formatters.py`.

---

## 5. The hand-built data structures and algorithms

Every claim below was checked against the source in `src/`. V = hubs (15), E = corridors (22).

### 5.1 Hash table with chaining — `src/hash_table.py`
- **Layout:** a list of buckets; each bucket is the head of a singly linked list of `ChainNode`s (key, original name, value, next).
- **Key:** `normalize_key` trims, collapses inner spaces and lowercases, so "  Davao   MAIN " and "davao main" are the same key.
- **Hash:** polynomial rolling hash, **base 37**: for each character `h = (h × 37 + ord(c)) mod capacity`. Taking the mod at every step keeps the number small. Worked example at capacity 31: `"ab"` → `97 mod 31 = 4`, then `(4 × 37 + 98) mod 31 = 246 mod 31 = 29`, so "ab" goes in bucket 29.
- **Capacity:** starts at 31, always prime, and **never 37**: if capacity equalled the base, every character except the last would be multiplied away (D-022).
- **put:** walk the chain; overwrite if the key is there, else append at the tail. If size ÷ capacity > **0.75**, resize to the next prime ≥ 2 × capacity and re-insert every entry (the bucket depends on the capacity).
- **Complexity:** `hash_key` O(length of the key). `put` / `get` / `contains` / `remove` average O(1) because the load factor stays ≤ 0.75; worst case O(n) if every key lands in one bucket. A resize is O(n), rare, so `put` is O(1) amortised.
- **Demo helpers:** `locate(name)` → (bucket, position in chain); `bucket_lengths()` for the bucket chart.

### 5.2 Graph as adjacency lists — `src/graph.py`
- `_adjacency[i]` is a list of (neighbour, Edge); the same `Edge` object is in both endpoints' lists. `_edges` holds every edge once.
- `Edge` stores u < v, weight (₱/ton), distance_km and edge_id.
- **Complexity:** `add_node` O(1); `add_edge` O(deg(u)) because it checks for a duplicate corridor; `neighbors(u)` O(deg(u)) (returns a copy); `edge_list()` O(E); `is_connected()` breadth-first search O(V + E) (a list with a moving `head` index is the queue, no deque); `copy()` / `subgraph_from_edges()` about O(V + E·deg); `set_weight` O(E) (it checks the edge belongs to this graph), so reweighting all corridors is O(E²) — fine for 22 corridors.

### 5.3 Union-find — `src/union_find.py`
- `parent[x]` points up a tree; a root (`parent[x] == x`) names the set. `rank[x]` is an upper bound on the tree height.
- **find:** pass 1 walks up to the root; pass 2 (**path compression**) points every node on that path straight at the root.
- **union:** finds both roots; returns False if they are equal (for Kruskal: the edge would form a cycle). Otherwise **union by rank** hangs the shorter tree under the taller one (equal ranks: rank goes up by 1).
- **Complexity:** with both tricks, each operation is O(α(n)) amortised — practically constant. Building it is O(n).

### 5.4 Binary min-heap — `src/min_heap.py`
- A list where the entry at i is ≤ its children at 2i+1 and 2i+2; the parent of i is (i−1)//2.
- Each entry is (priority, counter, item). The counter is the push order, so equal priorities come out first-in first-out and items are never compared.
- **push:** append, then sift up (swap with the parent while smaller). **pop:** take the root, move the last entry to the top, sift down (swap with the smaller child while bigger).
- **Complexity:** `push` / `pop` O(log n); `peek`, `is_empty`, `len` O(1).

### 5.5 Kruskal — `src/kruskal.py`
1. Sort all corridors by (weight, u, v) with built-in `sorted()` (allowed by the instructor, D-023).
2. Start a `UnionFind` with one set per hub.
3. For each corridor in order: if `union(u, v)` succeeds, add it to the MST; otherwise reject it ("would form a cycle"). Record a `KruskalStep` either way.
4. It goes through **all** E corridors with no early stop at V − 1 accepted edges, so the step log (the Kruskal slider) also shows every rejected corridor, including the ones after the tree is complete.
5. If the result does not have exactly V − 1 corridors, the graph was not connected → `ValueError`.
- **Complexity:** O(E log E) for the sort + O(E · α(V)) for the unions = **O(E log E)**.

### 5.6 Dijkstra — `src/dijkstra.py`
1. `dist` = ∞ everywhere except the source (0); `prev` = −1; `done` = False. Push (0, source) into the `MinHeap`.
2. Pop the cheapest entry. **Lazy deletion** (there is no decrease-key): an improved cost is simply pushed again, so a hub can sit in the heap more than once. If the popped hub is already done or its cost is higher than `dist`, the entry is stale — skip it.
3. Mark it done; for each neighbour, if `dist[u] + weight < dist[v]`, update `dist[v]`, `prev[v]` and push the new cost.
4. `reconstruct_path` walks `prev` back from the target, reverses the list, and adds up ₱/ton and km (picking the cheapest edge between each pair).
- **Valid because** every weight is > 0 (the fuel term is always positive, D-052).
- **Complexity:** each hub is finalised once and each edge relaxed at most twice (undirected), so at most O(E) heap entries: **O((V + E) log E)**, as the docstring says, which is the same as O((V + E) log V) because log E ≤ 2 log V. Path rebuild O(path length × degree).

---

## 6. How to run

From the project root, with the virtual environment in `.venv/`:

| What | Command |
|---|---|
| The app | `.venv/bin/streamlit run streamlit_app.py` (then open the local URL; add `?intro=off` to skip the intro) |
| Headless self-test | `.venv/bin/python main.py --selftest` (prints the MST, one route, one cost breakdown; exit 0 = pass) |
| All tests | `.venv/bin/python -m unittest discover -s tests -t . -v` |
| Course-rule check | `.venv/bin/python scripts/check_restrictions.py` |
| Comment audit | `.venv/bin/python scripts/check_comments.py` (must print "All comment checks passed.") |

The same commands are run configs in VS Code (`.vscode/launch.json`): "Run ProVision (Streamlit)", "Self-test (headless)", "All tests", "Restriction check" and "Comment check" (runs `scripts/check_comments.py`).

---

## 7. Where the rules live

- **Comment standard:** `docs/SPEC.md` §9 (header template) and §9.1 (comment standard, D-056).
- **Import and dict/set rules:** `CLAUDE.md` §2 and `docs/SPEC.md` §14.
- **Module contracts (function signatures):** `docs/INTERFACES.md`.
- **Why things are the way they are:** `docs/DECISIONS.md` (the D-numbers quoted in the code).
- **Short spoken notes per file and likely questions:** `docs/DEMO_SCRIPT.md` §2–§3.
