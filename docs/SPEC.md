# SPEC — ProVision 2.0 · Mindanao Construction Supply Network Mapping System

Owner: `project-manager`. Last updated from decisions D-001 to D-051 (ProVision 2.0 pivot: D-028 to D-039; Tkinter-only text removed by D-038; single-page planner: D-040 to D-044; OpenStreetMap tiles: D-045; Clear route: D-046; search dropdown: D-047; 2D/3D map toggle: D-048; animated 3D map: D-049; MapLibre + OpenFreeMap: D-050; light and detailed look: D-051).

## 1. Problem statement
A construction company is setting up a materials distribution network across mainland Mindanao. Hardware **suppliers** send materials to company **branches** (restock) and to **project sites**, sometimes through **depots**. The company must:
1. Decide which road corridors to put under long-term contract so every location is connected at the **lowest total network cost** → **Minimum Spanning Tree (Kruskal)**.
2. For a given order, find the **cheapest delivery route** from a chosen supplier to a chosen destination, optionally through one depot (D-041) → **Dijkstra** on the full graph, compared against the route using contracted corridors only, with a trip-based ₱ cost breakdown (D-042).
3. Look up any location instantly by name → **hash table with chaining**.

The app is **ProVision 2.0** (D-034): a single-page Streamlit planner (D-028, D-040) with a Leaflet map of Mindanao (D-029). All algorithms and data structures in `src/` are hand-built and standard-library only (D-035).

## 2. Course requirement mapping
| Requirement | How it is met |
|---|---|
| Weighted, connected graph, ≥20 edges | 15 nodes, 22 undirected road corridors, weight = ₱/ton; connectivity checked on load |
| Visual representation | Leaflet map (folium + streamlit-folium, D-029), nodes at real lat/lon, corridors drawn along real road shapes (D-030), tooltips show km and ₱/ton |
| Shortest path: user inputs 2 nodes | Plan a delivery panel: supplier + optional depot + destination (filtered by delivery type), or filled by clicking map markers (D-040, D-044) |
| Shortest path: visual + total weight | "My route" layer (animated accent); total ₱/ton, km, trips and ₱ cost breakdown shown after Generate plan (D-042, D-043) |
| Shortest path serves a purpose | Day-to-day order routing; compared with contracted-only route |
| MST via Prim/Kruskal | Kruskal with hand-built union-find; edges ordered with built-in `sorted()` (instructor-approved, D-023) |
| MST visual + purpose | "Contracted network" map layer + "Network plan" expander: totals, savings, Kruskal slider, corridor table (D-044); savings in the top stat strip (D-040) |
| Hash table: name + ≥3 fields | Facility or city name → type, location, materials, stock capacity (+ graph index) |
| Collision handling | Separate chaining with own linked list; "Under the hood" expander shows chain lengths per bucket and the chains (D-044) |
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

## 5. Cost model
### 5.1 Corridor weight (₱ per ton, D-004 — unchanged)
```
other_cost_php_per_km = driver_php_per_km + tolls_fees_php_per_km + maintenance_php_per_km      (D-042)
cost_per_ton = distance_km × (diesel_price_php_per_liter ÷ truck_km_per_liter + other_cost_php_per_km) ÷ payload_tons
```
Rounded to 2 decimals. Used by Kruskal and Dijkstra. All inputs must be strictly positive, each of the three rates included (`ValueError` otherwise; D-042 carries D-025 over, pending U13).

### 5.2 Order cost breakdown (trip-based, D-042)
```
trips        = ceil(tons ÷ payload_tons)
fuel_liters  = trips × km ÷ km_per_liter          fuel_cost = fuel_liters × diesel
driver_cost  = trips × km × driver_php_per_km     tolls_fees_cost = trips × km × tolls_fees_php_per_km
maintenance_cost = trips × km × maintenance_php_per_km
other_cost = driver + tolls_fees + maintenance;   total = fuel + other;   ₱ per ton = total ÷ tons
```
`km` = the route's total distance (`cost_breakdown`) or each leg's distance (`leg_breakdowns`); leg totals add up to the route total. Values are rounded only for display.

### 5.3 Parameters (`data/config.json`, placeholders to verify)
- `diesel_price_php_per_liter`: placeholder — **update to current DOE Mindanao price before demo**
- `driver_php_per_km` 12, `tolls_fees_php_per_km` 5, `maintenance_php_per_km` 8 (sum 25 = old other ₱/km)
- `truck_types`: 6-wheeler (8 t, 5.0 km/L), 10-wheeler (15 t, 3.5 km/L), Trailer (25 t, 2.5 km/L); `default_truck` "10-wheeler"
With the defaults every ₱/ton weight and the MST total equal the pre-D-042 values.

Rates are edited in the Plan panel and applied only on **Generate plan** (D-043): the UI builds a new weighted network with `Network.reweighted(config)` (the original is never modified, D-018), then the MST, stat strip and route are recomputed (D-014). Picking a truck type uses `config_for_truck`. The current config lives in Streamlit session state (`ui/state.py`).

## 6. Features (one page, D-040)
### 6.0 Page layout (top to bottom)
1. **Top bar:** `⬢` + **ProVision** + `2.0` (in `PRIMARY`), subtitle in small muted text, hub search dropdown with free text (§6.5, D-047), layer selector *All corridors / Contracted network / My route* (`st.segmented_control`, else horizontal `st.radio`), and beside it a **3D view** toggle (`st.toggle`, default off = 2D, D-048). No sidebar, no page navigation (`initial_sidebar_state="collapsed"`, sidebar and default nav hidden with CSS).
2. **Stat strip** (replaces the Overview KPIs, D-040): `15 hubs · 22 corridors │ Contracted network ₱X/ton (saves Y%) │ Diesel ₱Z/L │ n/22 km verified`, from `compute_kpis`, `network.config` and `network.edges` (`verified`). Numbers must match `main.py --selftest`.
3. **Big map** (§6.1), full width.
4. **Plan a delivery panel** (§6.3) with cost rates and **Generate plan**.
5. **Results** (§6.4), only after Generate (D-043).
6. **Network plan** expander (§6.2) and **Under the hood** expander (§6.5).
7. Footer `CMSC 122 · Feevol Into` (D-039).
### 6.1 Map and layers (D-040, D-044)
- Full-width map in a card, ~540 px tall (~460 px below 1200 px wide), legend bottom-left inside the map.
- *All corridors*: every corridor grey. *Contracted network*: MST in `PRIMARY`, others dimmed. *My route* (after Generate; Generate switches to it): cheapest route `ACCENT` AntPath, contracted-only route dashed `INK`, via depot ring marker. With no plan (before Generate or after **Clear route**, D-046) *My route* draws no route lines.
- **Popups** are built from the hash lookup (`network.find`): name, type, city/province, materials as pills, capacity, plus a one-line hint ("Set as supplier" etc.).
- **Click-to-fill (D-044, replaces D-033):** clicking a marker (`returned_objects=["last_object_clicked_tooltip"]`) resolves the tooltip with `network.find()` and fills the Plan panel: supplier → ① From, depot → ② Via, branch / project site → ③ To with the delivery type set.
- **3D view (D-048 toggle, D-049 map, D-050 MapLibre, D-051 look):** the **3D view** toggle (top bar, default off) swaps the 2D folium map for our own animated 3D map in the same card and height; the 2D map is unchanged and remains the default. The toggle state lives in `st.session_state` (constant in `ui/state.py`) and survives Generate / Clear route. Python (`ui/map3d.py`) builds a plain payload; `ui/map3d.js` only draws it with the vendored MapLibre GL JS. It computes no route, MST, hash or cost.
  - **Purpose:** the generated route is the star; the network with its contracted corridors is the resting state.
  - **Scene (D-051):** light and tilted (pitch ~45°, rotatable), matching the page: pale sage land, soft water. Base map: OpenFreeMap vector tiles with a full street network (clear major/minor hierarchy), street and place labels, and soft sage/cream 3D buildings with gentle shading. Basemap roads are always paler than our palest corridor. No satellite, no terrain.
  - **Offline fallback (D-050, required):** if tiles or the internet are unavailable, when the map opens or later, it switches by itself to the stored land outline (`data/mindanao_outline.geojson`) in the same light colours. Hubs, hub labels, corridors, routes, animation, hover cards, clicks and controls never wait for tiles and keep working; only streets, street/place labels and buildings are missing. Missing outline file as well: plain background, everything else still drawn.
  - **Hubs:** slim columns in the node-type colour (§8 table), height from `stock_capacity_tons` (a minimum height keeps small hubs visible), each with a round icon badge in the same colour. Columns shrink with zoom so they never tower over the city view. Short city name always shown ("Davao", "Surigao"), full facility name on hover. While a route is shown, the labels of its hubs are bold and the others fade.
  - **Corridors at rest** (no route shown), along `network.shape_of(edge)`: contracted corridors are `PRIMARY` green layered ribbons (soft wide halo, saturated body, bright core) with a faint slow pulse; the others are plain grey `#A9B5AA` lines in *All corridors*, dimmed in *Contracted network*.
  - **Route shown** (*My route* with a plan): all corridors muted to grey, no halo, no pulse; the cheapest route is clearly the strongest thing on the map, an `ACCENT` orange layered ribbon with a moving pulse, drawn above all other lines; the contracted-only route is a still, solid `INK` line without halo, drawn only when it differs; via depot ringed. *My route* without a plan looks like *All corridors*.
  - **City view (D-050):** clicking or searching a hub glides to a closer, more tilted view (about zoom 15) where real OpenStreetMap buildings appear; they exist in the tiles only from zoom 14. Hub positions are city-level and the facilities are invented, so the badge marks the city, not a real building. In the offline fallback the glide stops at a regional zoom.
  - **Generate plan:** switches to *My route*, the camera glides to frame the route, the route draws once over about 2 s, then the pulse starts. A **₱/ton counter** (small label "full-truck rate") climbs as it draws and ends on exactly `comparison.cheapest.total_cost`. The draw runs once per new plan: changing layer, editing inputs, or switching 2D/3D does not replay it. **Clear route** returns to the resting state and the whole-network view.
  - **Idle drift:** slow camera drift at rest; stops on hover, drag or click, resumes after about 8 s untouched; no drift while a route is shown.
  - **Hover cards** (themed): hub = name, type, city/province, stock capacity (from `network.find`); corridor = the two hubs, distance, ₱/ton.
  - **Click-to-fill:** the clicked hub's name goes back to Python, is resolved through `network.find()` and fills the Plan panel exactly as in 2D; the map also shows a highlight ring and glides to the city view. The rerun this causes does not move the camera.
  - **Search focus:** a top-bar search hit sets `focus`; the camera glides to that hub's city view and rings it.
  - **Controls on the map:** **Reset view** (frames the route if one is shown, else the whole island), **Pause motion** (toggles drift and pulses), **Replay** (draws the route and counter again; available only while a route is shown).
  - **Efficiency and comfort:** animation pauses when the browser tab is hidden or the map is off screen, runs at 30 fps at most, and honours `prefers-reduced-motion` (no drift, pulse, glide or draw: the finished route and final total appear at once).
### 6.2 Network plan expander — MST (Kruskal, D-044)
- Contracted totals: ₱/ton sum, km, savings vs. all corridors; sortable table of contracted corridors (A, B, km, ₱/ton).
- **Kruskal slider + Play** over `mst.steps` (replaces the D-036 page): compact map (~360 px) with the corridors accepted so far; the current corridor in `ACCENT` (accepted) or dashed terracotta (rejected); caption "Step k: A – B ₱x — added / rejected (would form a cycle)" and the running total. Slider end state equals the full MST.
### 6.3 Plan a delivery panel (D-040, D-041, D-042)
- Cards: **① From** Supplier (Suppliers only) › **② Via (optional)** Depot (default *Direct (no depot)*) › **③ To** delivery type *Branch* / *Project site* + destination filtered by type › **④ Load** tons.
- **Cost rates:** Fuel: diesel ₱/L, truck type (shows payload · km/L as muted text); Other: driver & helper ₱/km, tolls & fees ₱/km, maintenance ₱/km. **Reset rates** (back to file values) and **Generate plan** (large `PRIMARY` button).
- Changing an input does nothing until Generate. Generate builds the config (`config_for_truck`), the reweighted network and MST, runs `compare_routes_via(graph, mst, source, via, target)`, stores the plan in `st.session_state` with a new `plan_id` (D-049, so the 3D draw animation runs once per plan), and redraws the map and results.
- Defaults pre-filled: Davao supplier → Butuan branch, Direct, 20 t, 10-wheeler.
- **Clear route (D-046):** shown next to Generate plan only while a plan exists. It removes the stored plan from `st.session_state`: route lines leave the map, the layer switches to *All corridors*, and Results return to the empty-state card. Plan inputs (supplier, via, destination, delivery type, load, truck, rates) are kept; pressing Generate plan again rebuilds the plan. Only one plan is kept at a time.
- **Via depot (D-041):** route = cheapest supplier → depot + cheapest depot → destination, both by our Dijkstra (`route_via`); the contracted-only comparison also goes through the depot.
### 6.4 Results (after Generate only, D-043)
- 6 metric tiles: Total ₱, Fuel ₱, Other costs ₱, Distance km, Trips, ₱ per ton (from `cost_breakdown`, §5.2).
- Cost breakdown: one horizontal stacked bar in HTML/CSS — fuel `PRIMARY`, driver `#5E8C6A`, tolls `#A98A3C`, maintenance `#B5523B` — with amounts in the legend.
- Comparison callout (D-002, `PANEL` fill, `ACCENT` left border): "Contracted corridors only: ₱… (+₱…, +…%)" from `compare_routes_via`.
- Cheaper-supplier tip (D-014): from `cheapest_supplier` (to the destination; to the depot when a depot is chosen, D-041); shown only when another supplier is cheaper; **Use it** swaps the supplier and regenerates.
- Route legs table: # · From → To · km · Fuel ₱ · Other ₱ · Subtotal ₱ (from `leg_breakdowns`).
- Downloads: plan CSV (from `plan_to_json` legs) and contracted network CSV (from `mst_to_json`).
- **Empty state** before the first Generate and after **Clear route** (D-046): muted card "Choose a supplier and a destination, then press Generate plan."
### 6.5 Node lookup (hash table, D-044)
- Lookup three ways, all through `network.find()`: **top-bar search** (hit → centre/zoom map on the hub, open its popup, toast "Found in bucket b, position p" from `lookup.locate(query)`; miss → "No hub named …"), **map popups/clicks**, and the **Under the hood** expander.
- Search is case- and space-insensitive (e.g. "  davao MAIN supply " matches).
- **Search dropdown (D-047):** the top-bar search is a type-ahead dropdown listing all 15 hubs by facility name, labelled by type ("Davao Main Supply · Supplier"), ordered by type then name; the list comes from `network.nodes` and is display only. It also accepts free text (preferred: `st.selectbox(..., accept_new_options=True)`; fallback if the installed Streamlit lacks it: a text input plus a hub selectbox). The type label is stripped before lookup; the chosen name or typed text goes to `network.find()` and `lookup.locate()` exactly as above (hit toast with bucket/position, miss "No hub named …"), so city keys ("davao") and messy text still work.
- **Keys (D-024):** facility names *and* city names both work (e.g. "Davao Main Supply", "Davao City", "Davao", "cagayan de oro"). `build_network` puts the 15 facility names first, then each node's city, plus the short form of any city ending in " City" — all into the same `HashTable`, pointing to the same `NodeInfo`. A city key is skipped if the key already exists, so facility names always win and the first node with a city wins. Real data: 34 keys; the table grows from 31 to 67 buckets. City keys are added only **after** all edges are resolved and connectivity is checked (D-027), so `edges.csv` still accepts facility names only.
- Hub details (popup / toast): name, type, city/province, materials, stock capacity, which key matched (facility name or city), **bucket index and chain position of the typed key**.
- **Hash function (D-022):** polynomial rolling hash, base 37, on the normalized key, reduced mod capacity at each step. Capacity is a prime and never equal to the base. If the next prime would be 37, the next prime after it is used (e.g. `HashTable(32)` → 41) (D-027).
- **Under the hood expander:** bar chart of chain length per bucket (collided buckets in `ACCENT`), capacity, keys stored, load factor, a table of the non-empty buckets listing their chains (facility and city keys both appear), and the three data files (`nodes.csv`, `edges.csv`, `config.json`) as tables.
### 6.6 Settings
Removed (D-040): rates are in the Plan panel (§6.3); one fixed tile source, OpenStreetMap (D-045).
### 6.7 Headless self-test
`python3 main.py --selftest` (CLI only) builds the network, prints node/edge counts, connectivity, MST total, one sample route, exits 0. Used by the Lead's verification gate.
### 6.8 Map drawing (D-029, D-030, D-045)
Leaflet via folium + streamlit-folium, online OpenStreetMap standard tiles (D-045; loaded by the browser, no API key; attribution "© OpenStreetMap contributors" always visible), softened by a light CSS filter on the tile pane only. CartoDB Positron is dropped (its tiles now require an API key). No tile choice is exposed (D-040). Every corridor is drawn with `network.shape_of(edge)`: the real road shape if `data/corridor_shapes.geojson` is loaded, otherwise a straight line between the two nodes. The app never calls a routing service at runtime. No offline tile fallback (internet is available at the venue).
**3D (D-049, D-050, D-051):** a custom `st.components.v2` component drawn with MapLibre GL JS 6.22.0 (BSD-3-Clause), vendored in `ui/vendor/` with its licence. Our own light style (written in this project) draws OpenFreeMap vector tiles from `https://tiles.openfreemap.org/`: free, no key, no account. Only the browser loads them, only while the 3D view is open, and only the tiles in view (no prefetching or bulk download). No CDN: the library comes from the repo. Credit always visible on the map: "OpenFreeMap © OpenMapTiles Data from OpenStreetMap"; in the fallback at least "© OpenStreetMap contributors", because the road shapes come from OpenStreetMap too. OpenFreeMap gives no uptime guarantee, so the map falls back to `data/mindanao_outline.geojson` (Natural Earth, public domain, read by `load_land_outline`). Hub labels and badge icons are page elements, not map fonts or downloaded images, so they also work offline; street and place labels use OpenFreeMap's map fonts and appear only online. Corridors use the same `network.shape_of(edge)` geometry. The Kruskal compact map (§6.2) stays 2D.

## 7. Architecture
```
streamlit_app.py            the single page (D-040): st.set_page_config(page_title="ProVision 2.0", layout="wide",
                            initial_sidebar_state="collapsed"); calls the sections in order
ui/theme.py                 palette, inject_global_css(), render_top_bar(), section_label(), card helpers
ui/state.py                 cached network/MST per rates, plan inputs, generated plan, selected hub, layer
ui/map_view.py              build_map(network, layer, plan, mst, focus) + legend
ui/map3d.py                 3D view (D-049): build_payload(...) (pure) + render_map3d(...) (mounts the component)
ui/map3d.js                 3D view drawing and animation only; draws the payload, computes no results (D-049)
ui/vendor/                  MapLibre GL JS 6.22.0 files + BSD-3-Clause licence (third-party, not edited; D-050)
ui/plan_panel.py            Plan a delivery panel + cost rates + Generate
ui/results.py               metric tiles, stacked cost bar, callouts, legs table, downloads
ui/network_plan.py          Network plan expander (Kruskal slider + compact map)
ui/under_the_hood.py        hash table + data files expander
ui/formatters.py            peso(), km(), tons(), percent() — pure
main.py                     CLI only: --selftest
src/data_loader.py          read nodes.csv, edges.csv, config.json (rates + truck types), corridor_shapes.geojson, mindanao_outline.geojson
src/cost_model.py           ₱/ton formula + trip-based cost breakdown (D-042)
src/hash_table.py           HashTable with chaining
src/graph.py                undirected weighted Graph (adjacency lists), Edge.edge_id
src/network.py              build_network(): ties loader + cost + hash + graph + shapes together
src/serializers.py          results → JSON-ready data (D-018, now live)
src/union_find.py           disjoint sets for Kruskal
src/kruskal.py              MST
src/min_heap.py             binary min-heap for Dijkstra
src/dijkstra.py             single-source shortest paths
src/routing.py              route services: cheapest route (optionally via a depot, D-041), contracted-only route, cheapest supplier
src/metrics.py              stat-strip KPIs (compute_kpis)
tools/fetch_road_geometry.py  one-off data prep: OSRM shapes → data/corridor_shapes.geojson (never imported by the app)
data/nodes.csv, data/edges.csv, data/config.json, data/corridor_shapes.geojson, data/mindanao_outline.geojson
tests/                      unittest suites + fake_graph.py + Streamlit AppTest page tests (tests/test_app_pages.py)
scripts/check_restrictions.py
requirements.txt, .streamlit/config.toml
```
Tkinter front end (dev-gui, G1–G11) retired by D-028/D-037; recoverable from git tag tkinter-final. Multipage Streamlit layout (`app_pages/*`) retired by D-040; recoverable from git tag provision-2.0-beta.

Data flow: files → `data_loader` → `cost_model` (weights) → `network.build_network()` → `Network{graph, lookup, nodes, config, truck_types, shapes}` → algorithms (`kruskal`, `routing`, `metrics`) + `cost_model.cost_breakdown`/`leg_breakdowns` → `ui/state.py` (cached per config) → `ui/map_view.py` + `ui/*` sections. **The UI never computes paths, spanning trees, hashes or cost formulas; every user-typed, selected or clicked name is resolved through `network.find()` (the `HashTable`)**, never through a Python dict.

## 8. Visual design (D-034 branding, D-040 green workspace style, D-029, D-045)
- **Branding:** display name "ProVision 2.0" (top bar: `⬢` + **ProVision** + `2.0` in `PRIMARY`), subtitle "Mindanao Construction Supply Network Mapping System", text-only logo. Repo name unchanged.
- **Footer (D-039):** `CMSC 122 · Feevol Into` at the bottom of the page.
- **Palette (D-040, replaces D-034's steel blue/orange):**

| Token | Hex | Token | Hex |
|---|---|---|---|
| BG | `#F4F6F1` | INK | `#1E3326` |
| PANEL | `#E3EAE0` | TEXT | `#2B3A30` |
| CARD | `#F7F9F5` | MUTED | `#5F6E63` |
| BORDER | `#D6DDD2` | PRIMARY | `#2F5D46` |
| WHITE | `#FFFFFF` | ACCENT | `#C8742F` |

- **Streamlit theme** (`.streamlit/config.toml`, Lead): `primaryColor = "#2F5D46"`, `backgroundColor = "#F4F6F1"`, `secondaryBackgroundColor = "#EDF1EA"`, `textColor = "#2B3A30"`, `[client] toolbarMode = "minimal"`.
- **Fonts:** Source Sans 3 for body; Inter Tight 700, −0.02em tracking, for headings. Section labels ("PLAN A DELIVERY", "COST RATES", "RESULTS") 13px, weight 700, 0.18em tracking, uppercase. Web fonts are loaded by the browser via CSS (no Python network call).
- **Shapes:** cards/panels 14px radius, 1px `BORDER`, almost no shadow. Inputs white, 10px radius, ~44px tall. "Generate plan" large `PRIMARY` button; secondary buttons white with a border.
- **Laptop fit (1366×768):** below 1200px wide the four plan cards wrap two per row and the map drops to ~460px, so the top of the Plan panel is visible without scrolling. Wireframe: `docs/UI_SINGLE_PAGE_PROMPT.md` §3.1.
- **Map:** card with 14px radius, OpenStreetMap standard tiles (D-045) softened with a light CSS filter on `.leaflet-tile-pane` only (e.g. reduced saturation, slightly raised brightness) so the green palette, markers and corridors stand out; attribution "© OpenStreetMap contributors" stays visible; centre about (7.6, 124.9), zoom 7, fit to node bounds. Node tooltip = exact node name (used to resolve clicks). Corridor tooltip: `"<A> – <B> · <km> km · ₱<cost>/ton"`.

| Element | Style |
|---|---|
| Supplier | marker `#1F4D36`, Font Awesome `industry` |
| Branch | marker `#5E8C6A`, `store` |
| Depot | marker `#A98A3C`, `warehouse` |
| Project site | marker `#B5523B`, `helmet-safety` (fall back to `flag`) |
| Corridor (all) | `#A9B5AA` |
| Contracted (MST) | `PRIMARY` `#2F5D46`, others dimmed |
| Cheapest route | `ACCENT` `#C8742F`, animated AntPath |
| Contracted-only route | `INK` `#1E3326`, dashed |
| Via depot | ring marker |
| Kruskal current edge | `ACCENT` (accepted) / dashed terracotta `#B5523B` (rejected) |
| Selected / searched hub | map centred and zoomed, popup open |

**3D view (D-049, D-051):** the same colours as the table above for hubs, contracted corridors, the cheapest route and the contracted-only route (solid here, not dashed). Land and water keep the light constants already in `ui/theme.py`. The 3D-only colours are named constants in `ui/theme.py`; these starting values may be tuned on screen:

| 3D element | Starting value |
|---|---|
| Buildings | `#E9EBDD`, soft cream/sage with gentle shading |
| Basemap major roads / minor roads | `#FBFAF3` / `#F1F3EA`, major wider than minor |
| Street and place labels | `MUTED` with a pale outline |
| Contracted ribbon | halo `#8DB59C` (soft, wide), body `PRIMARY`, core `#CFE6D6` |
| Cheapest route ribbon | halo `#F2B27A` (soft, wide), body `ACCENT`, core `#FFE3C2` |

Rules whatever the final values: the cheapest route is always the strongest thing on the map; basemap roads are paler than every corridor; hub labels and cards stay readable (contrast at least 4.5:1). Badge icons match the 2D icons in meaning and are simple shapes drawn in the project (no downloaded icon font). Hover cards, counter and map buttons use the card style (white, `BORDER`, 10px radius, `TEXT`). The legend strip under the map stays as it is; in 3D, *All corridors* also lists "Contracted corridor (MST)".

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
Applies to every layer: `src/`, `main.py`, `streamlit_app.py`, `ui/`, `tools/`. `ui/map3d.js` carries the same header and `SECTION` blocks with `//` comments (D-049); the vendored files in `ui/vendor/` are left as published.

## 10. Out of scope
Inventory simulation, truck scheduling, time windows, sea/RoRo legs, multi-stop routing beyond one optional depot (D-041), mixed truck types in one order, user accounts, secrets/credentials, runtime calls to routing services, offline tiles for the 2D map, satellite imagery, terrain in 3D, downloading or self-hosting 3D tiles, any paid, keyed or sign-up map service, Mapbox GL JS (D-049, D-050).

## 11. Web version (live, D-028)
The D-018 web-ready rules are now in use: the Streamlit UI calls `build_network`, `network.find`, `network.reweighted`, `config_for_truck`, `kruskal_mst`, `compare_routes_via`, `cheapest_supplier`, `cost_breakdown`, `leg_breakdowns`, `compute_kpis`, and `serializers` (`plan_to_json`, `mst_to_json`) for downloads. No JS/Python graph libraries with built-in algorithms are used (§14). Replacing `data_loader.py` with a database loader would still change nothing else.

## 12. Development environment (D-019, D-020)
Git repo, VS Code with run configs in `.vscode/` ("Run ProVision (Streamlit)", Self-test, All tests, Restriction check), Claude Code run from VS Code's terminal or extension. Lead commits after every passing gate. See `CLAUDE.md §5`.

Workspace (D-020): the existing git repo `ProVision 2.0`, remote `origin` = `feevolinto/ProVision-2.0`; the Lead pushes after every passing gate. On this machine the interpreter is `python3` (Python 3.14; `python` is not on PATH), so every gate and run command uses `python3`. `tests/__init__.py` exists so discovery with `-t .` works.

Pivot (D-028): work on branch `pivot/streamlit`; merge to `main` only after the V2 gate. UI dependencies are installed in a venv (`.venv`) from `requirements.txt` (pinned `==`). Run: `streamlit run streamlit_app.py`.

Single page (D-040): work on branch `ui/single-page`; merge to `main` only after the SP gate; tag `provision-2.0-single-page`. The multipage version stays at tag `provision-2.0-beta`.

Animated 3D map (D-049, D-050): work on branch `ui/map-3d-motion`; the user sees screenshots and says yes before any merge to `main`.

## 13. Hosting (D-031)
- **Graded demo:** runs locally (`streamlit run streamlit_app.py`).
- **Shareable link:** Streamlit Community Cloud, deployed by the user from the public GitHub repo (branch `main`, main file `streamlit_app.py`). Apps sleep when idle: open the link a few minutes before any presentation.
- The repo `feevolinto/ProVision-2.0` is already public; the user accepts this (U11, D-039).
- Because the repo is public: no secrets (`.streamlit/secrets.toml` is git-ignored), no real business names, invented stock data only.

## 14. Restriction rules by layer (D-035)
| Layer | Allowed | Forbidden |
|---|---|---|
| `src/*.py`, `main.py` | Python standard library only (as before) | `networkx`, `igraph`, `scipy`, `numpy`, `heapq`, `queue`, `graphlib`, `collections`; no dict/set in data-structure files |
| UI: `streamlit_app.py`, `ui/*.py` (`app_pages/` removed, D-040) | stdlib + `streamlit`, `folium` (incl. `folium.plugins`), `streamlit_folium`, `branca`, `pandas`, `src.*`, `ui.*` (`pydeck` removed, D-049) | any graph, hashing, shortest-path, MST or routing library; any network call (`networkx`, `igraph`, `scipy`, `heapq`, `queue`, `graphlib`, `osmnx`, `routingpy`, `openrouteservice`, `polyline`, `requests`, `urllib`, `httpx`, `sklearn`, `tools`) |
| UI drawing: `ui/map3d.js` (the only project JavaScript file, D-049) | plain JavaScript + the vendored MapLibre GL JS in `ui/vendor/`; one remote address, `https://tiles.openfreemap.org/`, given to MapLibre as its tile and map-font source (D-050, D-051) | computing routes, MST, lookups or costs; its own network calls (`fetch`, `XMLHttpRequest`, `WebSocket`), `import(`, any other remote URL; any other JavaScript library (deck.gl only if SP22 proves it is needed) |
| `tools/*.py` | stdlib incl. `urllib` (data prep only) | must never be imported by any other layer |

Header comment required in every layer. The instructor allows the UI libraries `streamlit`, `folium`, `streamlit-folium`, `branca`, `pandas` (U8, D-039). MapLibre GL JS (JavaScript, drawing only) and one project JavaScript file (D-049, D-050) are pending instructor confirmation (U16); if refused, the 3D view is dropped and the 2D map alone meets every requirement.

## 15. Team (D-037)
Lead, `project-manager`, `dev-core` (+ `tools/fetch_road_geometry.py`, `data/corridor_shapes.geojson`, `data/mindanao_outline.geojson` (D-049), `tests/test_corridor_shapes.py`), `dev-algorithms` (+ `src/metrics.py`, `tests/test_metrics.py`), `dev-ui` (`streamlit_app.py`, `ui/*.py`, `ui/map3d.js` and `ui/vendor/` (D-049), `main.py`, `tests/test_ui_logic.py`, `tests/test_app_pages.py`). `requirements.txt`, `.streamlit/`, `README.md` belong to the Lead.
