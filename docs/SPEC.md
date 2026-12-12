# SPEC — Mindanao Construction Supply Network Mapping System

Owner: `project-manager`. Last updated from decisions D-001 to D-027.

## 1. Problem statement
A construction company is setting up a materials distribution network across mainland Mindanao. Hardware **suppliers** send materials to company **branches** (restock) and to **project sites**, sometimes through **depots**. The company must:
1. Decide which road corridors to put under long-term contract so every location is connected at the **lowest total network cost** → **Minimum Spanning Tree (Kruskal)**.
2. For a given order, find the **cheapest delivery route** from a chosen supplier to a chosen destination → **Dijkstra** on the full graph, compared against the route using contracted corridors only.
3. Look up any location instantly by name → **hash table with chaining**.

## 2. Course requirement mapping
| Requirement | How it is met |
|---|---|
| Weighted, connected graph, ≥20 edges | 15 nodes, 22 undirected road corridors, weight = ₱/ton; connectivity checked on load |
| Visual representation | Tkinter Canvas map, nodes placed by lat/lon, edges labelled with ₱/ton |
| Shortest path: user inputs 2 nodes | Supplier dropdown + destination dropdown (filtered by delivery type) |
| Shortest path: visual + total weight | Route highlighted on map; total ₱/ton, total km, order total ₱ shown |
| Shortest path serves a purpose | Day-to-day order routing; compared with contracted-only route |
| MST via Prim/Kruskal | Kruskal with hand-built union-find; edges ordered with built-in `sorted()` (instructor-approved, D-023) |
| MST visual + purpose | Contracted corridors highlighted; total network cost shown; step-through |
| Hash table: name + ≥3 fields | Facility or city name → type, location, materials, stock capacity (+ graph index) |
| Collision handling | Separate chaining with own linked list; bucket view shows chains |
| Header comments, sections, names | Template in §9; checked by `scripts/check_restrictions.py` |
| No built-in graph/hash/SP/MST | Forbidden-import + no-dict/set checks in `scripts/check_restrictions.py` |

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

Display names in the app use invented facility names (e.g. "Davao Main Supply"), never real store chains (D-006). The `name` column in `nodes.csv` holds the facility name; `city` holds the city.

**Meaning of `materials` by type:** Supplier/Branch = materials sold; Depot = materials stocked; Project site = materials needed.
**`stock_capacity_tons`:** Supplier/Branch/Depot = storage capacity; Project site = on-site storage capacity.

## 4. Corridors (22, undirected, road-only)
Davao–Tagum, Davao–General Santos, Davao–Kidapawan, Davao–Valencia, Tagum–Mati, Tagum–Butuan, Mati–Butuan, Butuan–Surigao, Butuan–Cagayan de Oro, Cagayan de Oro–Iligan, Cagayan de Oro–Valencia, Iligan–Pagadian, Iligan–Dipolog, Pagadian–Dipolog, Pagadian–Zamboanga, Dipolog–Zamboanga, Pagadian–Cotabato, Cotabato–Kidapawan, Cotabato–Koronadal, Koronadal–General Santos, Kidapawan–Valencia, General Santos–Kidapawan.

Distances: real road km from Google Maps (D-004). Until the user verifies a row, `dev-core` fills a best estimate and sets `verified=false`.

## 5. Cost model (₱ per ton)
```
cost_per_ton = distance_km × (diesel_price_php_per_liter ÷ truck_km_per_liter + other_cost_php_per_km) ÷ payload_tons
```
Rounded to 2 decimals. All inputs must be strictly positive (`ValueError` otherwise, including other ₱/km = 0; D-025). Parameters live in `data/config.json`. Defaults are placeholders (D-016):
- `diesel_price_php_per_liter`: placeholder — **update to current DOE Mindanao price before demo**
- `truck_km_per_liter`: 3.5 (10-wheeler, estimate)
- `other_cost_php_per_km`: 25.0 (driver, tolls, wear, estimate)
- `payload_tons`: 15.0 (10-wheeler, estimate)

Changing the diesel price in the GUI builds a new weighted network with `Network.reweighted(config)` (the original is never modified, D-018), then recomputes the MST and the current route (D-014).

## 6. Features
### 6.1 Network view
All nodes and corridors drawn. Node colour/shape by type; legend. Edge labels show ₱/ton (toggle to km).
### 6.2 MST — "Contracted corridors" (Kruskal)
- Button **Compute contracted network** → MST edges highlighted, others dimmed; panel lists chosen corridors and **total network cost (₱/ton sum)** and total km.
- **Step-through** (built, D-015/D-026): Step / Play / Reset buttons show Kruskal considering edges in ascending order, marking each *accepted* or *rejected (would form a cycle)*.
### 6.3 Cheapest delivery route (Dijkstra)
- Inputs: **Supplier** (dropdown, Suppliers only), **Delivery type** (radio: *Branch restock* / *Project site*), **Destination** (dropdown filtered by type), **Order quantity (tons)** (optional, default 1).
- Output: path highlighted; hop list with per-leg ₱/ton; **total ₱/ton**, total km, **order total = ₱/ton × tons**.
- Comparison line (D-002): "Using contracted corridors only: ₱X/ton (+₱Y, +Z%)". The contracted route is also drawn (dashed) when it differs.
### 6.4 Cheapest supplier finder (D-014)
Pick a destination only → runs Dijkstra from the destination, lists every supplier with its cost, highlights the cheapest route.
### 6.5 Node lookup (hash table)
- Search box (case- and space-insensitive) and click-on-node both trigger lookup.
- **Keys (D-024):** facility names *and* city names both work (e.g. "Davao Main Supply", "Davao City", "Davao", "cagayan de oro"). `build_network` puts the 15 facility names first, then each node's city, plus the short form of any city ending in " City" — all into the same `HashTable`, pointing to the same `NodeInfo`. A city key is skipped if the key already exists, so facility names always win and the first node with a city wins. Real data: 34 keys; the table grows from 31 to 67 buckets. City keys are added only **after** all edges are resolved and connectivity is checked (D-027), so `edges.csv` still accepts facility names only.
- Shows: name, type, city/province, materials, stock capacity, which key matched (facility name or city), **bucket index and chain position of the typed key** (to demonstrate hashing).
- **Hash function (D-022):** polynomial rolling hash, base 37, on the normalized key, reduced mod capacity at each step. Capacity is a prime and never equal to the base (with base 31 and capacity 31 only the last character mattered). If the next prime would be 37, the next prime after it is used (e.g. `HashTable(32)` → 41) (D-027).
- **Hash table view** (built, D-026): "Show hash buckets" button lists every bucket with its chain and chain length (bucket of the last lookup marked `>>`), so collisions are visible; also capacity, keys stored, load factor, longest chain so collisions are visible (facility and city keys both appear).
### 6.6 Cost settings
Diesel price field + **Recompute** button (D-014).
### 6.7 Headless self-test
`python main.py --selftest` builds the network, prints node/edge counts, connectivity, MST total, one sample route, exits 0. Used by the Lead's verification gate.

## 7. Architecture
```
main.py                 entry point (GUI or --selftest)
src/data_loader.py      read nodes.csv, edges.csv, config.json
src/cost_model.py       ₱/ton formula
src/hash_table.py       HashTable with chaining
src/graph.py            undirected weighted Graph (adjacency lists)
src/network.py          build_network(): ties loader + cost + hash + graph together
src/serializers.py      results → JSON-ready data (web-ready core, D-018)
src/union_find.py       disjoint sets for Kruskal
src/kruskal.py          MST
src/min_heap.py         binary min-heap for Dijkstra
src/dijkstra.py         single-source shortest paths
src/routing.py          route services: cheapest route, contracted-only route, cheapest supplier
src/canvas_view.py      drawing on Tkinter Canvas (projection, nodes, edges, highlights)
src/gui.py              window, panels, event handlers
src/gui_fixtures.py     fake network for GUI work before integration
data/nodes.csv, data/edges.csv, data/config.json
tests/                  unittest suites + fake_graph.py
scripts/check_restrictions.py
```
Data flow: files → `data_loader` → `cost_model` (weights) → `network.build_network()` → `Network{graph, lookup, nodes, config}` → algorithms → GUI. **The GUI resolves every user-typed or selected name through `HashTable`**, never through a Python dict.

## 8. Visual design
- Canvas about 900×700; project lon→x, lat→y (y inverted) with padding; Mindanao shape emerges from coordinates.
- Node styles: Supplier = blue square, Branch = green circle, Depot = orange diamond, Project site = red triangle. Labels under nodes.
- Edges: light grey, ₱/ton label at midpoint. MST: thick teal. Dijkstra route: thick magenta with arrowheads. Contracted-only route: dashed teal-dark.
- Left control panel (tabs or stacked frames): Network · Contracted (MST) · Route · Lookup · Settings. Results text box under the controls.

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

## 10. Out of scope
Inventory simulation, truck scheduling, time windows, sea/RoRo legs, multi-stop routing, user accounts, web deployment.

## 11. Future web version (not built now, D-018)
The course build is Tkinter. A later web version reuses everything in `src/` except `gui.py`, `canvas_view.py` and `gui_fixtures.py`:
- Backend: Flask or FastAPI endpoints that call `build_network`, `kruskal_mst`, `compare_routes`, `cheapest_supplier`, `network.find`, and return `serializers` output.
- Frontend: HTML canvas/SVG or Leaflet for the map. Do **not** use JS graph libraries with built-in algorithms (e.g. Cytoscape.js), to stay within course rules.
- Data: replace `data_loader.py` with a database loader; nothing else changes.

## 12. Development environment (D-019)
Git repo (local, optional private GitHub remote with user approval), VS Code with run configs in `.vscode/`, Claude Code run from VS Code's terminal or extension. Lead commits after every passing gate. See `CLAUDE.md §5`.

Workspace (D-020): the existing git repo `ProVision 2.0`, remote `origin` = `feevolinto/ProVision-2.0`; the Lead pushes after every passing gate. On this machine the interpreter is `python3` (Python 3.14; `python` is not on PATH), so every gate and run command uses `python3` (e.g. `python3 -m unittest discover -s tests -t . -v`, `python3 main.py --selftest`). `tests/__init__.py` exists so discovery with `-t .` works.
