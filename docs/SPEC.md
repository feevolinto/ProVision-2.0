# SPEC — ProVision 2.0 · Mindanao Construction Supply Network Mapping System

Owner: `project-manager`. Last updated from decisions D-001 to D-037 (ProVision 2.0 pivot: D-028 to D-037).

## 1. Problem statement
A construction company is setting up a materials distribution network across mainland Mindanao. Hardware **suppliers** send materials to company **branches** (restock) and to **project sites**, sometimes through **depots**. The company must:
1. Decide which road corridors to put under long-term contract so every location is connected at the **lowest total network cost** → **Minimum Spanning Tree (Kruskal)**.
2. For a given order, find the **cheapest delivery route** from a chosen supplier to a chosen destination → **Dijkstra** on the full graph, compared against the route using contracted corridors only.
3. Look up any location instantly by name → **hash table with chaining**.

The app is **ProVision 2.0** (D-034): a Streamlit multipage web dashboard (D-028) with a Leaflet map of Mindanao (D-029). All algorithms and data structures in `src/` are hand-built and standard-library only (D-035).

## 2. Course requirement mapping
| Requirement | How it is met |
|---|---|
| Weighted, connected graph, ≥20 edges | 15 nodes, 22 undirected road corridors, weight = ₱/ton; connectivity checked on load |
| Visual representation | Leaflet map (folium + streamlit-folium, D-029), nodes at real lat/lon, corridors drawn along real road shapes (D-030), tooltips show km and ₱/ton |
| Shortest path: user inputs 2 nodes | Route Planner: supplier select + destination select (filtered by delivery type), or "Route from/to here" from a map click (D-033) |
| Shortest path: visual + total weight | Route drawn on map (animated orange); total ₱/ton, total km, order total ₱ shown |
| Shortest path serves a purpose | Day-to-day order routing; compared with contracted-only route |
| MST via Prim/Kruskal | Kruskal with hand-built union-find; edges ordered with built-in `sorted()` (instructor-approved, D-023) |
| MST visual + purpose | Contracted Network page: MST drawn on map, corridor table, totals, Kruskal slider (D-036); savings KPI on Overview (D-032) |
| Hash table: name + ≥3 fields | Facility or city name → type, location, materials, stock capacity (+ graph index) |
| Collision handling | Separate chaining with own linked list; Node Lookup hash table view shows chain lengths per bucket and the chains |
| Header comments, sections, names | Template in §9; checked by `scripts/check_restrictions.py` |
| No built-in graph/hash/SP/MST | Layered rules (§14, D-035), enforced by `scripts/check_restrictions.py`; no dict/set in data-structure files |

## 3. Nodes (15)
| Name | Type | Province |
|---|---|---|
| Davao City | Supplier | Davao del Sur |
| Cagayan de Oro | Supplier | Misamis Oriental |
| General Santos | Supplier | South Cotabato |
| Butuan | Branch | Agusan del Norte |
| Iligan | Branch | Lanao del Norte |
| Zamboanga City | Branch | Zamboanga del Sur |
| Tagum | Branch | Davao del Norte |
| Koronadal | Branch | South Cotabato |
| Valencia | Depot | Bukidnon |
| Cotabato City | Depot | Maguindanao del Norte |
| Pagadian | Depot | Zamboanga del Sur |
| Mati | Project site | Davao Oriental |
| Surigao City | Project site | Surigao del Norte |
| Dipolog | Project site | Zamboanga del Norte |
| Kidapawan | Project site | Cotabato |

Display names in the app use invented facility names (e.g. "Davao Main Supply"), never real store chains (D-006; required for the public repo, D-031). The `name` column in `nodes.csv` holds the facility name; `city` holds the city.

**Meaning of `materials` by type:** Supplier/Branch = materials sold; Depot = materials stocked; Project site = materials needed.
**`stock_capacity_tons`:** Supplier/Branch/Depot = storage capacity; Project site = on-site storage capacity. Stock data is invented (D-031).

## 4. Corridors (22, undirected, road-only)
Davao–Tagum, Davao–General Santos, Davao–Kidapawan, Davao–Valencia, Tagum–Mati, Tagum–Butuan, Mati–Butuan, Butuan–Surigao, Butuan–Cagayan de Oro, Cagayan de Oro–Iligan, Cagayan de Oro–Valencia, Iligan–Pagadian, Iligan–Dipolog, Pagadian–Dipolog, Pagadian–Zamboanga, Dipolog–Zamboanga, Pagadian–Cotabato, Cotabato–Kidapawan, Cotabato–Koronadal, Koronadal–General Santos, Kidapawan–Valencia, General Santos–Kidapawan.

Distances: real road km from Google Maps (D-004). Until the user verifies a row, `dev-core` fills a best estimate and sets `verified=false`.

**Road shapes (D-030):** `data/corridor_shapes.geojson` holds one LineString per corridor, fetched once by `tools/fetch_road_geometry.py` from the public OSRM demo server. Optional `via` column in `edges.csv` (`"lat,lon;lat,lon"`) forces the intended road for the fetch tool only. Shapes are for **drawing only**: costs always use `distance_km` from `edges.csv`; the OSRM km (`source_km`) is shown only in the fetch tool's review table. The fetch tool prints **WARN** when a shape passes within 3 km of another node or its km differs by more than 10%.

## 5. Cost model (₱ per ton)
```
cost_per_ton = distance_km × (diesel_price_php_per_liter ÷ truck_km_per_liter + other_cost_php_per_km) ÷ payload_tons
```
Rounded to 2 decimals. All inputs must be strictly positive (`ValueError` otherwise, including other ₱/km = 0; D-025). Parameters live in `data/config.json`. Defaults are placeholders (D-016):
- `diesel_price_php_per_liter`: placeholder — **update to current DOE Mindanao price before demo**
- `truck_km_per_liter`: 3.5 (10-wheeler, estimate)
- `other_cost_php_per_km`: 25.0 (driver, tolls, wear, estimate)
- `payload_tons`: 15.0 (10-wheeler, estimate)

Changing cost parameters on the Settings page builds a new weighted network with `Network.reweighted(config)` (the original is never modified, D-018), then the MST, KPIs and current route are recomputed (D-014). The current config lives in Streamlit session state (`ui/state.py`).

## 6. Features (pages, D-032)
### 6.0 Navigation and Overview
- Pages, in order: **Overview · Network Map · Contracted Network · Route Planner · Node Lookup · Settings** (`st.navigation`). Every page shows the branding header ("ProVision 2.0" + subtitle) and a footer with the course title and the user's name.
- **Overview KPIs** (8 `st.metric` cards from `src/metrics.py` `compute_kpis`, plus diesel from `network.config`): number of nodes, number of corridors, cost of all corridors (sum of ₱/ton), contracted network cost, savings (₱ and %), average ₱/ton per corridor, contracted network km, current diesel price. Also a small map of the contracted network and a short "what this app does" text. Numbers must match `main.py --selftest`.
### 6.1 Network Map
Full Leaflet map: all nodes and corridors, styled per §8, legend, filter by node type. **Click a node (D-033)** → its marker tooltip (exact facility name) is resolved with `network.find()` → details panel (type, city/province, materials, capacity) with **"Route from here"** (suppliers) or **"Route to here"** (branches and project sites), which set the Route Planner prefill and switch to that page.
### 6.2 Contracted Network — MST (Kruskal)
- Map with MST corridors highlighted (steel blue) and others dimmed; table of contracted corridors (A, B, km, ₱/ton) sorted by cost; **total network cost (₱/ton sum)** and total km.
- **Kruskal slider (D-036, supersedes the D-026 Step/Play/Reset format):** slider over `mst.steps` plus a Play button (steps with `st.rerun`). The map shows the corridors accepted so far and the current corridor marked *accepted* or *rejected*; caption "Step k: A – B ₱x — added / rejected (would form a cycle)" and the running total. Slider end state equals the full MST.
### 6.3 Route Planner — cheapest delivery route (Dijkstra), tab 1
- Inputs: **Supplier** (select, Suppliers only), **Delivery type** (radio: *Branch restock* / *Project site*), **Destination** (select filtered by type), **Order quantity (tons)** (default 1), button **Find cheapest route**. Inputs may be pre-filled from the Network Map (D-033).
- Output: metrics (₱/ton, km, order total ₱ = ₱/ton × tons), hop table with per-leg ₱/ton, map with the route.
- Comparison callout (D-002): "Contracted corridors only: ₱X/ton (+₱Y, +Z%)". The contracted-only route is also drawn (dashed steel blue) when it differs.
### 6.4 Cheapest supplier finder (D-014), Route Planner tab 2
Pick a destination only → one Dijkstra run from the destination; ranked table of every supplier with its cost; map of the best route.
### 6.5 Node Lookup (hash table)
- Free-text search (case- and space-insensitive; e.g. "  davao MAIN supply " matches). Map clicks also go through the same lookup (D-033).
- **Keys (D-024):** facility names *and* city names both work (e.g. "Davao Main Supply", "Davao City", "Davao", "cagayan de oro"). `build_network` puts the 15 facility names first, then each node's city, plus the short form of any city ending in " City" — all into the same `HashTable`, pointing to the same `NodeInfo`. A city key is skipped if the key already exists, so facility names always win and the first node with a city wins. Real data: 34 keys; the table grows from 31 to 67 buckets. City keys are added only **after** all edges are resolved and connectivity is checked (D-027), so `edges.csv` still accepts facility names only.
- Result card: name, type, city/province, materials, stock capacity, which key matched (facility name or city), **bucket index and chain position of the typed key**.
- **Hash function (D-022):** polynomial rolling hash, base 37, on the normalized key, reduced mod capacity at each step. Capacity is a prime and never equal to the base. If the next prime would be 37, the next prime after it is used (e.g. `HashTable(32)` → 41) (D-027).
- **Hash table view:** bar chart of chain length per bucket, capacity, keys stored, load factor, and a table of the non-empty buckets listing their chains, so collisions are visible (facility and city keys both appear).
### 6.6 Settings
Inputs for diesel price, km/L, other ₱/km, payload → **Recompute** (`set_cost_config`); shows before/after contracted cost; **Reset to file values**; map tiles choice (CartoDB Positron default / OpenStreetMap, D-029). Changing diesel changes the Overview KPIs and routes (D-014).
### 6.7 Headless self-test
`python3 main.py --selftest` (CLI only; `main.py` no longer launches a GUI) builds the network, prints node/edge counts, connectivity, MST total, one sample route, exits 0. Used by the Lead's verification gate.
### 6.8 Map drawing (D-029, D-030)
Leaflet via folium + streamlit-folium, online tiles (CartoDB Positron default, OpenStreetMap option; loaded by the browser). Every corridor is drawn with `network.shape_of(edge)`: the real road shape if `data/corridor_shapes.geojson` is loaded, otherwise a straight line between the two nodes. The app never calls a routing service at runtime. No offline tile fallback (internet is available at the venue).

## 7. Architecture
```
streamlit_app.py            entry point: st.set_page_config(page_title="ProVision 2.0", layout="wide"),
                            branding header, st.navigation([...st.Page...]).run()
app_pages/overview.py       Overview
app_pages/network_map.py    Network Map
app_pages/contracted.py     Contracted Network (MST + Kruskal slider)
app_pages/route_planner.py  Route Planner (+ Cheapest supplier tab)
app_pages/node_lookup.py    Node Lookup (+ hash table view)
app_pages/settings.py       Settings
ui/state.py                 cached base network, current network/config, MST, selections
ui/map_view.py              folium map builders
ui/theme.py                 colours, node styles, legend HTML, branding header
ui/formatters.py            peso(), km(), percent(), tons() — pure
main.py                     CLI only: --selftest
src/data_loader.py          read nodes.csv, edges.csv, config.json, corridor_shapes.geojson
src/cost_model.py           ₱/ton formula
src/hash_table.py           HashTable with chaining
src/graph.py                undirected weighted Graph (adjacency lists), Edge.edge_id
src/network.py              build_network(): ties loader + cost + hash + graph + shapes together
src/serializers.py          results → JSON-ready data (D-018, now live)
src/union_find.py           disjoint sets for Kruskal
src/kruskal.py              MST
src/min_heap.py             binary min-heap for Dijkstra
src/dijkstra.py             single-source shortest paths
src/routing.py              route services: cheapest route, contracted-only route, cheapest supplier
src/metrics.py              Overview KPIs (compute_kpis)
tools/fetch_road_geometry.py  one-off data prep: OSRM shapes → data/corridor_shapes.geojson (never imported by the app)
data/nodes.csv, data/edges.csv, data/config.json, data/corridor_shapes.geojson
tests/                      unittest suites + fake_graph.py + Streamlit AppTest page tests (tests/test_app_pages.py)
scripts/check_restrictions.py
requirements.txt, .streamlit/config.toml
```
Removed (D-037, recoverable from tag `tkinter-final`): `src/gui.py`, `src/canvas_view.py`, `src/gui_fixtures.py`, `tests/test_gui_logic.py`.

Data flow: files → `data_loader` → `cost_model` (weights) → `network.build_network()` → `Network{graph, lookup, nodes, config, shapes}` → algorithms (`kruskal`, `routing`, `metrics`) → `ui/state.py` (cached per config) → `ui/map_view.py` + `app_pages/*`. **The UI never computes paths, spanning trees or hashes; every user-typed, selected or clicked name is resolved through `network.find()` (the `HashTable`)**, never through a Python dict.

## 8. Visual design (D-034, D-029)
- **Branding:** display name "ProVision 2.0", subtitle "Mindanao Construction Supply Network Mapping System", text-only logo. Repo name unchanged.
- **Palette:** steel blue `#1F4E79` (primary lines, headers), safety orange `#F28C28` (accent, routes, buttons), light steel `#EEF3F8` (panels), text `#1B2A3A`. Streamlit theme in `.streamlit/config.toml` (light base, primaryColor `#F28C28`, secondaryBackgroundColor `#EEF3F8`, textColor `#1B2A3A`).
- **Layout:** wide page; branding header on every page; metrics cards and tables beside or under the map.
- **Map:** centre about (7.6, 124.9), zoom 7, fit to node bounds. Node tooltip = exact node name (used to resolve clicks). Corridor tooltip: `"<A> – <B> · <km> km · ₱<cost>/ton"`.

| Element | Style |
|---|---|
| Supplier | marker, steel blue, Font Awesome `industry` |
| Branch | marker, green, `store` |
| Depot | marker, orange, `warehouse` |
| Project site | marker, red, `helmet-safety` (fall back to `flag` if missing) |
| Corridor (all) | grey #9AA5B1, weight 3 |
| Contracted (MST) | steel blue #1F4E79, weight 6 |
| Cheapest route | safety orange #F28C28, weight 7, animated AntPath |
| Contracted-only route | steel blue, dashed, weight 5 |
| Selected node | larger marker + popup open |

## 9. Header comment template (every .py file)
```python
# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        <file name>
# Description: <one or two lines>
# Group members: Feevol Into
# ==============================================================
```
Inside files, separate sections like:
```python
# --------------------------------------------------------------
# SECTION: Hash function
# --------------------------------------------------------------
```
Applies to every layer: `src/`, `main.py`, `streamlit_app.py`, `app_pages/`, `ui/`, `tools/`.

## 10. Out of scope
Inventory simulation, truck scheduling, time windows, sea/RoRo legs, multi-stop routing, user accounts, secrets/credentials, runtime calls to routing services, offline map tiles.

## 11. Web version (live, D-028)
The D-018 web-ready rules are now in use: the Streamlit UI calls `build_network`, `network.find`, `network.reweighted`, `kruskal_mst`, `compare_routes`, `cheapest_supplier`, `order_total`, `compute_kpis`, and may use `serializers` output. No JS/Python graph libraries with built-in algorithms are used (§14). Replacing `data_loader.py` with a database loader would still change nothing else.

## 12. Development environment (D-019, D-020)
Git repo, VS Code with run configs in `.vscode/` ("Run ProVision (Streamlit)", Self-test, All tests, Restriction check), Claude Code run from VS Code's terminal or extension. Lead commits after every passing gate. See `CLAUDE.md §5`.

Workspace (D-020): the existing git repo `ProVision 2.0`, remote `origin` = `feevolinto/ProVision-2.0`; the Lead pushes after every passing gate. On this machine the interpreter is `python3` (Python 3.14; `python` is not on PATH), so every gate and run command uses `python3`. `tests/__init__.py` exists so discovery with `-t .` works.

Pivot (D-028): work on branch `pivot/streamlit`; merge to `main` only after the V2 gate; Tkinter version at tag `tkinter-final`. UI dependencies are installed in a venv (`.venv`) from `requirements.txt` (pinned `==`). Run: `streamlit run streamlit_app.py`.

## 13. Hosting (D-031)
- **Graded demo:** runs locally (`streamlit run streamlit_app.py`).
- **Shareable link:** Streamlit Community Cloud, deployed by the user from the public GitHub repo (branch `main`, main file `streamlit_app.py`). Apps sleep when idle: open the link a few minutes before any presentation.
- Because the repo is public: no secrets (`.streamlit/secrets.toml` is git-ignored), no real business names, invented stock data only.

## 14. Restriction rules by layer (D-035)
| Layer | Allowed | Forbidden |
|---|---|---|
| `src/*.py`, `main.py` | Python standard library only (as before) | `networkx`, `igraph`, `scipy`, `numpy`, `heapq`, `queue`, `graphlib`, `collections`; no dict/set in data-structure files |
| UI: `streamlit_app.py`, `app_pages/*.py`, `ui/*.py` | stdlib + `streamlit`, `folium` (incl. `folium.plugins`), `streamlit_folium`, `branca`, `pandas`, `src.*`, `ui.*` | any graph, hashing, shortest-path, MST or routing library; any network call (`networkx`, `igraph`, `scipy`, `heapq`, `queue`, `graphlib`, `osmnx`, `routingpy`, `openrouteservice`, `polyline`, `requests`, `urllib`, `httpx`, `sklearn`, `tools`) |
| `tools/*.py` | stdlib incl. `urllib` (data prep only) | must never be imported by any other layer |

Header comment required in every layer. UI libraries must be confirmed with the instructor (Needs the user U8); if refused, the stdlib Tkinter version at tag `tkinter-final` is the fallback.

## 15. Team (D-037)
Lead, `project-manager`, `dev-core` (+ `tools/fetch_road_geometry.py`, `data/corridor_shapes.geojson`, `tests/test_corridor_shapes.py`), `dev-algorithms` (+ `src/metrics.py`, `tests/test_metrics.py`), `dev-ui` (replaces `dev-gui`: `streamlit_app.py`, `app_pages/*.py`, `ui/*.py`, `main.py`, `tests/test_ui_logic.py`, `tests/test_app_pages.py`). `requirements.txt`, `.streamlit/`, `README.md` belong to the Lead.
