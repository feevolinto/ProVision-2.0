# SPEC — ProVision 2.0 · Mindanao Construction Supply Network Mapping System

Owner: `project-manager`. Last updated 2026-12-13 from decisions D-001 to D-060 (comment standard §9.1 and docs/CODE_GUIDE.md: D-056; ProVision 2.0 pivot: D-028 to D-039; Tkinter-only text removed by D-038; single-page planner: D-040 to D-044; OpenStreetMap tiles: D-045; Clear route: D-046; search dropdown: D-047; 2D/3D map toggle: D-048; 3D hub models: D-049; rate matrices: D-050 to D-054; intro animation: D-055; D-050 implementation notes and demo script after the RI-gate; animated 3D map: D-057; MapLibre + OpenFreeMap: D-058; light and detailed look: D-059; origin/main merged, hub models on the MapLibre map: D-060).

## 1. Problem statement
A construction company is setting up a materials distribution network across mainland Mindanao. Hardware **suppliers** send materials to company **branches** (restock) and to **project sites**, sometimes through **depots**. The company must:
1. Decide which road corridors to put under long-term contract so every location is connected at the **lowest total network cost** → **Minimum Spanning Tree (Kruskal)**.
2. For a given order, find the **cheapest delivery route** from a chosen supplier to a chosen destination, optionally through one depot (D-041) → **Dijkstra** on the full graph, compared against the route using contracted corridors only, with a trip-based ₱ cost breakdown priced from editable rate tables per truck type (D-050 to D-053).
3. Look up any location instantly by name → **hash table with chaining** (also used for truck types and corridor fees, D-054).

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
### 5.1 Rate tables (D-050, D-054)
Four tables, all placeholders (`verified=false`) until the user checks them:
1. **Trucks** `data/trucks.csv`: per truck type: payload tons, km per liter, maintenance ₱/km, drivers, helpers. Defaults: 6-wheeler 8 t · 5.0 km/L · ₱6/km · 1 driver + 1 helper; 10-wheeler 15 t · 3.5 km/L · ₱9/km · 1 + 2; Trailer 25 t · 2.5 km/L · ₱14/km · 1 + 2.
2. **Crew** `data/crew_rates.csv`: per role: daily rate ₱ and meal allowance ₱/day. Defaults: Driver ₱1,000 + ₱300; Helper ₱700 + ₱300.
3. **Tolls & fees** `data/corridor_fees.csv`: per corridor (all 22) × truck type, ₱ per trip. Defaults (generic road/entry/terminal estimate): 6-wheeler 100, 10-wheeler 150, Trailer 250, note "estimate".
4. **Maintenance**: the ₱/km column of the truck table.

`src/rates.py` `RateTables` holds them in our own `HashTable`s (D-054): truck name → truck, role → crew rate, corridor key `"A|B"` (names sorted, normalized) → fees. Validation: payload, km/L, maintenance, daily rates, speed, hours > 0; meal ≥ 0; drivers whole ≥ 1, helpers whole ≥ 0; fees ≥ 0. Missing fee column for a truck or missing corridor row → `DataError` naming it.

### 5.2 Corridor weight (₱ per ton, per truck type, D-051, D-052; refines D-004)
```
daily_crew_cost = drivers × (driver daily rate + meal) + helpers × (helper daily rate + meal)
crew_php_per_km = daily_crew_cost ÷ (average_speed_kph × driving_hours_per_day)
weight = [km × (diesel ÷ km_per_liter + maintenance_php_per_km + crew_php_per_km) + fee(corridor, truck)] ÷ payload_tons
```
Rounded to 2 decimals. Because fees differ by corridor, the cheapest route is no longer always the shortest. The **contracted network (MST)**, stat strip and Network plan use the fleet's **planning truck** (`config.planning_truck`, default 10-wheeler). **Delivery routes** use the truck the user picks; the contracted-only comparison uses the planning-truck MST corridors priced with the chosen truck.

### 5.3 Order cost breakdown (trip-based, `trip_breakdown`)
```
trips      = ceil(tons ÷ payload_tons)                 trip_days = ceil(route_km ÷ (speed × hours/day))
per trip:  fuel = km ÷ km_per_liter × diesel           maintenance = km × maintenance_php_per_km
           crew = trip_days × daily_crew_cost (split: driver pay, helper pay, meals)
           tolls & fees = Σ corridor fee for the truck over the route
every per-trip amount × trips;  total = fuel + crew + maintenance + tolls & fees;  ₱ per ton = total ÷ tons
```
`leg_breakdowns` gives one breakdown per corridor; crew is split across legs by km share so leg totals add up to the route total. Values are rounded only for display.

### 5.4 Parameters (`data/config.json`, placeholders to verify)
- `diesel_price_php_per_liter`: placeholder — **update to current DOE Mindanao price before demo** (stays in config, D-050)
- `average_speed_kph` 40, `driving_hours_per_day` 10 (D-051); `planning_truck` "10-wheeler" (D-052)
- The D-042 keys (`driver_php_per_km`, `tolls_fees_php_per_km`, `maintenance_php_per_km`, `truck_types`, `default_truck`) are removed.

Rates and tables are edited in the Plan panel and applied only on **Generate plan** (D-043): edits live in `st.session_state` and become a new `RateTables` via `with_overrides`; `src/planner.py` reweights a copy with `Network.reweighted(config, rates, truck_name)` (the original is never modified, D-018). The app never writes to `data/`; edited tables can be downloaded as a zip of 3 CSVs.

## 6. Features (one page, D-040)
### 6.0 Page layout (top to bottom)
0. **Intro overlay (D-055, §6.9):** first load per browser session only; plays on top while the page below renders.
1. **Top bar:** `⬢` + **ProVision** + `2.0` (in `PRIMARY`), subtitle in small muted text, hub search dropdown with free text (§6.5, D-047), layer selector *All corridors / Contracted network / My route* (`st.segmented_control`, else horizontal `st.radio`), and beside it a **3D view** toggle (`st.toggle`, default off = 2D, D-048). No sidebar, no page navigation (`initial_sidebar_state="collapsed"`, sidebar and default nav hidden with CSS).
2. **Stat strip** (replaces the Overview KPIs, D-040): `15 hubs · 22 corridors │ Contracted network ₱X/ton (saves Y%) │ Diesel ₱Z/L │ n/22 km verified`, from `compute_kpis`, `network.config` and `network.edges` (`verified`). Numbers must match `main.py --selftest`.
3. **Big map** (§6.1), full width.
4. **Plan a delivery panel** (§6.3) with cost rates and **Generate plan**.
5. **Results** (§6.4), only after Generate (D-043).
6. **Network plan** expander (§6.2) and **Under the hood** expander (§6.5).
7. Footer `CMSC 122 · Feevol Into` (D-039) with a small **Replay intro** link (D-055).
### 6.1 Map and layers (D-040, D-044)
- Full-width map in a card, ~540 px tall (~460 px below 1200 px wide), legend bottom-left inside the map.
- *All corridors*: every corridor grey. *Contracted network*: MST in `PRIMARY`, others dimmed. *My route* (after Generate; Generate switches to it): cheapest route `ACCENT` AntPath, contracted-only route dashed `INK`, via depot ring marker. With no plan (before Generate or after **Clear route**, D-046) *My route* draws no route lines.
- **Popups** are built from the hash lookup (`network.find`): name, type, city/province, materials as pills, capacity, plus a one-line hint ("Set as supplier" etc.).
- **Click-to-fill (D-044, replaces D-033):** clicking a marker (`returned_objects=["last_object_clicked_tooltip"]`) resolves the tooltip with `network.find()` and fills the Plan panel: supplier → ① From, depot → ② Via, branch / project site → ③ To with the delivery type set.
- **3D view (D-048 toggle, D-057 map, D-058 MapLibre, D-059 look, D-060 hub models):** the **3D view** toggle (top bar, default off) swaps the 2D folium map for our own animated 3D map in the same card and height; the 2D map is unchanged and remains the default. The toggle state lives in `st.session_state` (constant in `ui/state.py`) and survives Generate / Clear route. Python (`ui/map3d.py`) builds a plain payload; `ui/map3d.js` only draws it with the vendored MapLibre GL JS (hub models with the vendored deck.gl). It computes no route, MST, hash or cost.
  - **Purpose:** the generated route is the star; the network with its contracted corridors is the resting state.
  - **Scene (D-059):** light and tilted (pitch ~45°, rotatable), matching the page: pale sage land, soft water. Base map: OpenFreeMap vector tiles with a full street network (clear major/minor hierarchy), street and place labels, and soft sage/cream 3D buildings with gentle shading. Basemap roads are always paler than our palest corridor. No satellite, no terrain.
  - **Offline fallback (D-058, required):** if tiles or the internet are unavailable, when the map opens or later, it switches by itself to the stored Mindanao outline (one file, shared with the intro, §6.9) in the same light colours. Hubs, hub labels, corridors, routes, animation, hover cards, clicks and controls never wait for tiles and keep working; only streets, street/place labels and buildings are missing. Missing outline file as well: plain background, everything else still drawn.
  - **Hubs (D-049, D-060):** one low-poly 3D model per hub by type — Supplier = factory (sawtooth roof + chimney), Branch = warehouse/hardware store (gable roof, roll-up door), Depot = depot yard (storage silos + shed), Project site = backhoe. The main body is the node-type colour (§8 table), baked into the model, so the legend still applies. Size follows `stock_capacity_tons` in a modest range (about 0.6× to 1.4× a base size); no model hides its neighbours at island zoom. Models get smaller with the zoom so they never tower over the city view. The models are original, built by `tools/build_hub_models.py` (§7), committed in `static/models/` and served by Streamlit static serving (`enableStaticServing = true`), so they also work without internet.
  - **Model fallback (D-060, required):** a hub whose model cannot load is drawn as a slim column in the type colour, height from `stock_capacity_tons`. A hub is never missing from the map.
  - **Badges and labels (D-059):** each hub has a round icon badge in the type colour above its model, and its short city name always shown ("Davao", "Surigao"); full facility name on hover. While a route is shown, the labels of its hubs are bold and the other hubs fade.
  - **Corridors at rest** (no route shown), along `network.shape_of(edge)`: contracted corridors are `PRIMARY` green layered ribbons (soft wide halo, saturated body, bright core) with a faint slow pulse; the others are plain grey `#A9B5AA` lines in *All corridors*, dimmed in *Contracted network*. Their ₱/ton is for the planning truck, like the MST (D-052).
  - **Route shown** (*My route* with a plan): all corridors muted to grey, no halo, no pulse; the cheapest route is clearly the strongest thing on the map, an `ACCENT` orange layered ribbon with a moving pulse, drawn above all other lines; the contracted-only route is a still, solid `INK` line without halo, drawn only when it differs; via depot ringed. *My route* without a plan looks like *All corridors*. Both routes and their ₱/ton come from the plan's own truck and rates (D-052), not from the planning truck.
  - **City view (D-058):** clicking or searching a hub glides to a closer, more tilted view (about zoom 15) where real OpenStreetMap buildings appear; they exist in the tiles only from zoom 14. Hub positions are city-level and the facilities are invented, so the badge marks the city, not a real building. In the offline fallback the glide stops at a regional zoom.
  - **Generate plan:** switches to *My route*, the camera glides to frame the route, the route draws once over about 2 s, then the pulse starts. A **₱/ton counter** climbs as it draws and ends on exactly `comparison.cheapest.total_cost`. Its small label names the basis of the number: "full <truck>, crew pay by km", e.g. "full 10-wheeler, crew pay by km" (D-060; see §6.4 for the difference from the results tile). The draw runs once per new plan: changing layer, editing inputs, or switching 2D/3D does not replay it. **Clear route** returns to the resting state and the whole-network view.
  - **Idle drift:** slow camera drift at rest; stops on hover, drag or click, resumes after about 8 s untouched; no drift while a route is shown.
  - **Hover cards** (themed): hub = name, type, city/province, stock capacity (from `network.find`); corridor = the two hubs, distance, ₱/ton and the truck that price is for.
  - **Click-to-fill:** the clicked hub's name goes back to Python, is resolved through `network.find()` and fills the Plan panel exactly as in 2D; the map also shows a highlight ring and glides to the city view. The rerun this causes does not move the camera.
  - **Search focus:** a top-bar search hit sets `focus`; the camera glides to that hub's city view and rings it.
  - **Controls on the map:** **Reset view** (frames the route if one is shown, else the whole island), **Pause motion** (toggles drift and pulses), **Replay** (draws the route and counter again; available only while a route is shown).
  - **Efficiency and comfort:** animation pauses when the browser tab is hidden or the map is off screen, runs at 30 fps at most, and honours `prefers-reduced-motion` (no drift, pulse, glide or draw: the finished route and final total appear at once).
### 6.2 Network plan expander — MST (Kruskal, D-044)
- Contracted totals: ₱/ton sum, km, savings vs. all corridors; sortable table of contracted corridors (A, B, km, ₱/ton).
- Caption here and on the *Contracted network* map layer (2D and 3D): "Planned for: 10-wheeler (fleet planning truck)" (truck name from `config.planning_truck`, D-052).
- **Kruskal slider + Play** over `mst.steps` (replaces the D-036 page): compact map (~360 px) with the corridors accepted so far; the current corridor in `ACCENT` (accepted) or dashed terracotta (rejected); caption "Step k: A – B ₱x — added / rejected (would form a cycle)" and the running total. Slider end state equals the full MST.
### 6.3 Plan a delivery panel (D-040, D-041, D-042)
- Cards: **① From** Supplier (Suppliers only) › **② Via (optional)** Depot (default *Direct (no depot)*) › **③ To** delivery type *Branch* / *Project site* + destination filtered by type › **④ Load** tons.
- **Cost rates row (D-050, D-053):** diesel ₱/L; truck type select (shows payload · km/L as muted text) with a **Recommend truck** toggle next to it.
- **Rate tables** (between Cost rates and Generate plan), four pill tabs:
  | Tab | Content |
  |---|---|
  | **Trucks** | `st.data_editor` of the truck table: "Truck capacity (tons)", "Fuel economy (km per liter)", "Maintenance (₱ per km)", drivers, helpers |
  | **Crew pay** | Editor for Driver/Helper "Daily pay (₱)" and "Meal allowance (₱ per day)", plus average speed and driving hours/day; muted line "10-wheeler crew: 1 driver + 2 helpers = ₱X/day ≈ ₱Y/km" (from `daily_crew_cost` / `crew_cost_per_km`) |
  | **Tolls & fees** | Rows = corridors, columns = truck types, "Toll & fees (₱ per trip)", note column, filter box; unverified rows show a small grey "estimate" tag |
  | **Maintenance** | Read-only maintenance ₱/km per truck with a small bar chart; hint "Edit in the Trucks tab" |
- Edits live in `st.session_state` and apply on Generate via `RateTables.with_overrides`. **Reset tables** (back to file values) and **Download rate tables (CSV, zip of 3 files)**. The app never writes to `data/` (Streamlit Cloud does not keep file changes).
- **Validation:** before Generate, every value positive (fees may be 0, helpers may be 0) and crew counts whole numbers; inline errors; Generate disabled until fixed.
- Changing an input does nothing until Generate. Generate calls `plan_delivery(base, config, rates, source, via, target, tons, truck)` (or `recommend_truck(...)` when the toggle is on), stores the plan in `st.session_state` with a new `plan_id` (D-057, so the 3D draw animation runs once per plan; **Use it** and **Use this truck** also count as a new plan), and redraws the map and results. The MST / stat strip are recomputed on the planning truck with the current rates.
- Defaults pre-filled: Davao supplier → Butuan branch, Direct, 20 t, 10-wheeler.
- **Clear route (D-046):** shown next to Generate plan only while a plan exists. It removes the stored plan from `st.session_state`: route lines leave the map, the layer switches to *All corridors*, and Results return to the empty-state card. Plan inputs (supplier, via, destination, delivery type, load, truck, rates) are kept; pressing Generate plan again rebuilds the plan. Only one plan is kept at a time.
- **Via depot (D-041):** route = cheapest supplier → depot + cheapest depot → destination, both by our Dijkstra (`route_via`); the contracted-only comparison also goes through the depot.
### 6.4 Results (after Generate only, D-043)
- 7 metric tiles (D-050): Total ₱ · Fuel ₱ · Crew ₱ · Maintenance ₱ · Tolls & fees ₱ · Trips × days · ₱ per ton (from `trip_breakdown`, §5.3); route km shown in the caption.
- **Two different ₱/ton (D-060):** the tile "₱ per ton" is the order's total ÷ its tons: whole trips, whole crew days. The route weight (§5.2) that Dijkstra minimises, shown by the 3D counter and on the corridors, assumes a full truck and spreads crew pay per km. They are not expected to be equal, so the 3D counter names its basis.
- Cost breakdown: one horizontal stacked bar in HTML/CSS with 4 parts — fuel `PRIMARY`, crew `#5E8C6A`, maintenance `#B5523B`, tolls & fees `#A98A3C` — with amounts in the legend.
- **Recommend truck on (D-053):** small table truck · trips · total ₱ · ₱/ton · route km from `recommend_truck`; the cheapest row has a "Recommended" tag and a **Use this truck** button (sets the truck and regenerates).
- Comparison callout (D-002, `PANEL` fill, `ACCENT` left border): "Contracted corridors only: ₱… (+₱…, +…%)" from `compare_routes_via`.
- Cheaper-supplier tip (D-014): from `cheapest_supplier` (to the destination; to the depot when a depot is chosen, D-041); shown only when another supplier is cheaper; **Use it** swaps the supplier and regenerates.
- Route legs table: # · From → To · km · Fuel ₱ · Crew ₱ · Maintenance ₱ · Fees ₱ · Subtotal ₱ (from `leg_breakdowns`, D-050).
- Downloads: plan CSV (from `plan_to_json` legs) and contracted network CSV (from `mst_to_json`).
- **Empty state** before the first Generate and after **Clear route** (D-046): muted card "Choose a supplier and a destination, then press Generate plan."
### 6.5 Node lookup (hash table, D-044)
- Lookup three ways, all through `network.find()`: **top-bar search** (hit → centre/zoom map on the hub, open its popup, toast "Found in bucket b, position p" from `lookup.locate(query)`; miss → "No hub named …"), **map popups/clicks**, and the **Under the hood** expander.
- Search is case- and space-insensitive (e.g. "  davao MAIN supply " matches).
- **Search dropdown (D-047):** the top-bar search is a type-ahead dropdown listing all 15 hubs by facility name, labelled by type ("Davao Main Supply · Supplier"), ordered by type then name; the list comes from `network.nodes` and is display only. It also accepts free text (preferred: `st.selectbox(..., accept_new_options=True)`; fallback if the installed Streamlit lacks it: a text input plus a hub selectbox). The type label is stripped before lookup; the chosen name or typed text goes to `network.find()` and `lookup.locate()` exactly as above (hit toast with bucket/position, miss "No hub named …"), so city keys ("davao") and messy text still work.
- **Keys (D-024):** facility names *and* city names both work (e.g. "Davao Main Supply", "Davao City", "Davao", "cagayan de oro"). `build_network` puts the 15 facility names first, then each node's city, plus the short form of any city ending in " City" — all into the same `HashTable`, pointing to the same `NodeInfo`. A city key is skipped if the key already exists, so facility names always win and the first node with a city wins. Real data: 34 keys; the table grows from 31 to 67 buckets. City keys are added only **after** all edges are resolved and connectivity is checked (D-027), so `edges.csv` still accepts facility names only.
- Hub details (popup / toast): name, type, city/province, materials, stock capacity, which key matched (facility name or city), **bucket index and chain position of the typed key**.
- **Hash function (D-022):** polynomial rolling hash, base 37, on the normalized key, reduced mod capacity at each step. Capacity is a prime and never equal to the base. If the next prime would be 37, the next prime after it is used (e.g. `HashTable(32)` → 41) (D-027).
- **Under the hood expander:** bar chart of chain length per bucket (collided buckets in `ACCENT`), capacity, keys stored, load factor, a table of the non-empty buckets listing their chains (facility and city keys both appear), and the data files (`nodes.csv`, `edges.csv`, `config.json`, plus `trucks.csv`, `crew_rates.csv`, `corridor_fees.csv`, D-050) as tables.
- **Second use of hashing (D-054):** truck types and corridor fees are looked up through `HashTable`s in `src/rates.py` (truck name; corridor key `"A|B"` with names sorted).
### 6.6 Settings
Removed (D-040): rates are in the Plan panel (§6.3); one fixed tile source, OpenStreetMap (D-045).
### 6.7 Headless self-test
`python3 main.py --selftest` (CLI only) builds the network, prints node/edge counts, connectivity, MST total, one sample route, exits 0. Used by the Lead's verification gate.
### 6.8 Map drawing (D-029, D-030, D-045)
Leaflet via folium + streamlit-folium, online OpenStreetMap standard tiles (D-045; loaded by the browser, no API key; attribution "© OpenStreetMap contributors" always visible), softened by a light CSS filter on the tile pane only. CartoDB Positron is dropped (its tiles now require an API key). No tile choice is exposed (D-040). Every corridor is drawn with `network.shape_of(edge)`: the real road shape if `data/corridor_shapes.geojson` is loaded, otherwise a straight line between the two nodes. The app never calls a routing service at runtime. No offline tile fallback (internet is available at the venue).
**3D (D-057 to D-060):** a custom `st.components.v2` component drawn with MapLibre GL JS 6.22.0 (BSD-3-Clause), vendored in `ui/vendor/` with its licence. Our own light style (written in this project) draws OpenFreeMap vector tiles from `https://tiles.openfreemap.org/`: free, no key, no account. Only the browser loads them, only while the 3D view is open, and only the tiles in view (no prefetching or bulk download). No CDN: the libraries come from the repo. Credit always visible on the map: "OpenFreeMap © OpenMapTiles Data from OpenStreetMap"; in the fallback at least "© OpenStreetMap contributors", because the road shapes come from OpenStreetMap too. OpenFreeMap gives no uptime guarantee, so the map falls back to the stored Mindanao outline (Natural Earth, public domain; one file for the intro and the 3D map, D-060). Hub labels and badge icons are page elements, not map fonts or downloaded images, so they also work offline; street and place labels use OpenFreeMap's map fonts and appear only online. Corridors use the same `network.shape_of(edge)` geometry. The Kruskal compact map (§6.2) stays 2D.
**Hub models (D-049, D-060):** static glTF 2.0 binary files in `static/models/`, fetched by the browser from the app's own `app/static/...` route (no external host, no Python network call). They are drawn by deck.gl 9.4.2 (MIT, vendored): a `ScenegraphLayer` in a `deck.MapLibreOverlay` on the MapLibre map, with the round badges above the models. The pydeck map and the CARTO style of D-048 are gone.

### 6.9 Intro animation (D-055)
- About 5.5 s, shown **once per browser session** (session flag `intro_shown`); pure SVG + CSS overlay rendered by `ui/intro.py` (no JavaScript, no iframe, no `time.sleep`). The dashboard renders underneath at the same time, so the intro also covers real loading time; on the next rerun the overlay is simply not rendered.
- Off with `?intro=off` (development, AppTest). **Replay intro** link in the footer sets the flag back and reruns. "Skip intro" control bottom-right via the checkbox + label CSS trick (dropped if Streamlit strips `<input>`); overlay is `pointer-events: none` after 4.8 s.
- Sequence: 0–1.6 s Mindanao outline draws (stroke-dash on `pathLength="1"`, faint fill at 1.4 s) → 1.3–2.5 s hubs pop in (suppliers, depots, branches, project sites; 60 ms stagger) → 2.2–3.8 s corridor lines draw outward from the suppliers (delay by distance from the nearest supplier, computed in Python) → 3.4–3.9 s MST corridors glow once → 3.6–4.4 s map dims to 40 % and drifts up, wordmark "⬢ ProVision 2.0" rises in, subtitle 0.25 s later → hold → 4.9–5.5 s overlay fades out (`visibility: hidden; pointer-events: none`, fill-mode forwards). Easing `cubic-bezier(0.22, 1, 0.36, 1)` for drawing/rising, `ease-out` for fades.
- **Reduced motion:** `@media (prefers-reduced-motion: reduce)` shows the final frame still for 1.2 s, then a 0.4 s fade.
- **Data:** hubs from `network.nodes`, corridors from `network.shape_of(edge)` (≤ 40 points each), MST from `kruskal_mst`; outline from `data/mindanao_outline.json` (Natural Earth 1:10m, public domain), built once by `tools/build_mindanao_outline.py` (own Ramer–Douglas–Peucker, ~0.01°, 300–600 points). Missing file → outline step skipped. The 3D map's offline background uses the same file (D-060). It leaves out Bucas Grande, Balut, Sarangani, Talikud and 7 islets; none has a hub. SVG under ~150 KB; no external requests.

## 7. Architecture
```
streamlit_app.py            the single page (D-040): st.set_page_config(page_title="ProVision 2.0", layout="wide",
                            initial_sidebar_state="collapsed"); calls the sections in order
ui/theme.py                 palette, inject_global_css(), render_top_bar(), section_label(), card helpers
ui/state.py                 cached network/MST per rates, plan inputs, generated plan, selected hub, layer
ui/map_view.py              build_map(network, layer, plan, mst, focus) + legend
ui/map3d.py                 3D view (D-057): build_payload(...) (pure) + render_map3d(...) (mounts the component)
ui/map3d.js                 3D view drawing and animation only; draws the payload, computes no results (D-057)
ui/vendor/                  MapLibre GL JS 6.22.0 (D-058) and deck.gl 9.4.2 (hub models, D-060) + licences; third-party, not edited
ui/plan_panel.py            Plan a delivery panel + cost rates + Generate
ui/results.py               metric tiles, stacked cost bar, callouts, legs table, downloads
ui/network_plan.py          Network plan expander (Kruskal slider + compact map)
ui/under_the_hood.py        hash table + data files expander
ui/formatters.py            peso(), km(), tons(), percent() — pure
ui/intro.py                 intro splash overlay, SVG + CSS, footer Replay link (D-055)
main.py                     CLI only: --selftest (prints the planning truck and one breakdown, D-050)
src/data_loader.py          read nodes.csv, edges.csv, config.json, trucks.csv, crew_rates.csv, corridor_fees.csv,
                            corridor_shapes.geojson, mindanao_outline.json
src/rates.py                RateTables on HashTable: trucks, crew, corridor fees (D-050, D-054)
src/cost_model.py           per-truck ₱/ton weight + trip-based cost breakdown (D-051, D-052)
src/planner.py              plan_delivery, recommend_truck (D-052, D-053)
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
tools/build_hub_models.py     one-off data prep, stdlib only: writes original low-poly hub models (D-049)
tools/build_mindanao_outline.py  one-off data prep (urllib): Natural Earth → data/mindanao_outline.json (D-055)
static/models/                supplier.glb, branch.glb, depot.glb, project_site.glb (committed; served at app/static/models/)
data/nodes.csv, data/edges.csv, data/config.json, data/corridor_shapes.geojson,
data/trucks.csv, data/crew_rates.csv, data/corridor_fees.csv, data/mindanao_outline.json
tests/                      unittest suites + fake_graph.py + Streamlit AppTest page tests (tests/test_app_pages.py)
scripts/check_restrictions.py
scripts/check_comments.py   read-only comment audit (D-056, SPEC §9.1)
requirements.txt, .streamlit/config.toml
```
Tkinter front end (dev-gui, G1–G11) retired by D-028/D-037; recoverable from git tag tkinter-final. Multipage Streamlit layout (`app_pages/*`) retired by D-040; recoverable from git tag provision-2.0-beta.

Data flow: files → `data_loader` → `rates.build_rate_tables` + `cost_model` (weights, planning truck) → `network.build_network()` → `Network{graph, lookup, nodes, config, rates, truck_name, shapes}` → algorithms (`kruskal`, `routing`, `metrics`, `planner`) + `cost_model.trip_breakdown`/`leg_breakdowns` → `ui/state.py` (cached per config) → `ui/map_view.py` + `ui/*` sections. **The UI never computes paths, spanning trees, hashes or cost formulas; every user-typed, selected or clicked name is resolved through `network.find()` (the `HashTable`)**, never through a Python dict.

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

Intro (D-055): overlay background radial gradient `#1E3326` → `#13241A`; outline stroke `#A9C4AE` 1.4px (fill `rgba(169,196,174,0.06)`); corridors `#DDE7DA` 0.8px, opacity 0.55, round caps; hubs r=5 with `feGaussianBlur` glow — Supplier `#7FB08F`, Branch `#B9D3BF`, Depot `#D9B46A`, Project site `#E08A6E`; wordmark "⬢ ProVision" white + "2.0" `#9FCBAE`, Inter Tight 700 ~64px, −0.02em; subtitle `#B9D3BF`, Source Sans 3 ~20px, 0.04em; SVG `viewBox="0 0 1000 800"`, max 78vw × 70vh, `xMidYMid meet`; z-index above Streamlit's header.

**3D view (D-057, D-059, D-060):** the same colours as the Map table above for hubs, contracted corridors, the cheapest route and the contracted-only route (solid here, not dashed). Hubs are low-poly 3D models by type (factory / warehouse / depot yard / backhoe) with the main body in the type colour, baked into the model and not tinted again; the fallback column uses the same colour. Land and water keep the light constants already in `ui/theme.py`. The 3D-only colours are named constants in `ui/theme.py`; these starting values may be tuned on screen:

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
Applies to every layer: `src/`, `main.py`, `streamlit_app.py`, `ui/`, `tools/`, `tests/`, `scripts/`. `ui/map3d.js` carries the same header and `SECTION` blocks with `//` comments (D-057); the vendored files in `ui/vendor/` are left as published.

### 9.1 Comment standard (D-056)
Every `.py` file, every layer. No behaviour change is allowed in a comment pass.
1. **Header comment** (above) **+ a module docstring** right after it (before the imports): what the file is for, where it sits in the system (layer, who calls it), the key idea.
2. **`# SECTION:` blocks**, each opening with 1–3 comment lines saying what the section accomplishes.
3. **A docstring on every class and function** (private helpers too): what it does, parameters, return value, errors raised. For data structures and algorithms also **how** (the steps) and the **time complexity**.
4. **Inline comments** on non-obvious steps that explain why/how, not restating the code.
5. **Cleanliness:** no commented-out code; no stale comments (removed APIs, Tkinter/"GUI", the old flat ₱/km rates of D-042); no unused imports (but keep names that other files or tests import from this module); consistent names.
6. **Test files:** header, module docstring, a docstring per test class; test method names say what they check (e.g. `test_fee_is_same_in_both_directions`).
7. **Enforcement:** `scripts/check_comments.py` (Lead, read-only audit: header lines, `# SECTION:`, module docstring, docstrings on classes/functions; test methods and `setUp`/`tearDown` exempt) must print "All comment checks passed." (0 gaps; 391 at the start). Items 4–6 are checked by review. `ui/map3d.js` follows items 1–5 in `//` comments (an opening comment instead of a docstring, a comment above every function) and is also checked by review, because the script reads Python files only (D-060). Reader's guide to the code: `docs/CODE_GUIDE.md`.

## 10. Out of scope
Inventory simulation, truck scheduling, time windows, sea/RoRo legs, multi-stop routing beyond one optional depot (D-041), mixed truck types in one order (Recommend truck picks one type, D-053), writing edited rate tables back to `data/` (download only, D-050), JavaScript in the intro (D-055), user accounts, secrets/credentials, runtime calls to routing services, offline tiles for the 2D map, satellite imagery, terrain in 3D, downloading or self-hosting 3D tiles, any paid, keyed or sign-up map service, Mapbox GL JS (D-057, D-058).

## 11. Web version (live, D-028)
The D-018 web-ready rules are now in use: the Streamlit UI calls `build_network`, `network.find`, `network.reweighted`, `RateTables.with_overrides`, `kruskal_mst`, `plan_delivery`, `recommend_truck`, `compare_routes_via`, `cheapest_supplier`, `trip_breakdown`, `leg_breakdowns`, `crew_cost_per_km`, `compute_kpis`, `load_outline`, and `serializers` (`plan_to_json`, `mst_to_json`) for downloads. No JS/Python graph libraries with built-in algorithms are used (§14). Replacing `data_loader.py` with a database loader would still change nothing else.

## 12. Development environment (D-019, D-020)
Git repo, VS Code with run configs in `.vscode/` ("Run ProVision (Streamlit)", Self-test, All tests, Restriction check), Claude Code run from VS Code's terminal or extension. Lead commits after every passing gate. See `CLAUDE.md §5`.

Workspace (D-020): the existing git repo `ProVision 2.0`, remote `origin` = `feevolinto/ProVision-2.0`; the Lead pushes after every passing gate. On this machine the interpreter is `python3` (Python 3.14; `python` is not on PATH), so every gate and run command uses `python3`. `tests/__init__.py` exists so discovery with `-t .` works.

Pivot (D-028): work on branch `pivot/streamlit`; merge to `main` only after the V2 gate. UI dependencies are installed in a venv (`.venv`) from `requirements.txt` (pinned `==`). Run: `streamlit run streamlit_app.py`.

Single page (D-040): work on branch `ui/single-page`; merge to `main` only after the SP gate; tag `provision-2.0-single-page`. The multipage version stays at tag `provision-2.0-beta`.

Animated 3D map (D-057 to D-060): work on branch `ui/map-3d-motion`, into which `origin/main` is merged (D-060); the user sees screenshots and says yes before any merge to `main`.

## 13. Hosting (D-031)
- **Graded demo:** runs locally (`streamlit run streamlit_app.py`).
- **Shareable link:** Streamlit Community Cloud, deployed by the user from the public GitHub repo (branch `main`, main file `streamlit_app.py`). Apps sleep when idle: open the link a few minutes before any presentation.
- The repo `feevolinto/ProVision-2.0` is already public; the user accepts this (U11, D-039).
- Because the repo is public: no secrets (`.streamlit/secrets.toml` is git-ignored), no real business names, invented stock data only.

## 14. Restriction rules by layer (D-035)
| Layer | Allowed | Forbidden |
|---|---|---|
| `src/*.py`, `main.py` | Python standard library only (as before) | `networkx`, `igraph`, `scipy`, `numpy`, `heapq`, `queue`, `graphlib`, `collections`; no dict/set in data-structure files (incl. `src/rates.py` and `src/planner.py`, D-054) |
| UI: `streamlit_app.py`, `ui/*.py` (`app_pages/` removed, D-040) | stdlib + `streamlit`, `folium` (incl. `folium.plugins`), `streamlit_folium`, `branca`, `pandas`, `src.*`, `ui.*` (`pydeck` removed, D-057) | any graph, hashing, shortest-path, MST or routing library; any network call (`networkx`, `igraph`, `scipy`, `heapq`, `queue`, `graphlib`, `osmnx`, `routingpy`, `openrouteservice`, `polyline`, `requests`, `urllib`, `httpx`, `sklearn`, `tools`); `pydeck` |
| UI drawing: `ui/map3d.js` (the only project JavaScript file, D-057) | plain JavaScript + the vendored MapLibre GL JS and deck.gl in `ui/vendor/` (deck.gl for the hub models only, D-060); one remote address, `https://tiles.openfreemap.org/`, given to MapLibre as its tile and map-font source (D-058, D-059); the hub model addresses (`app/static/models/...`) come from Python in the payload | computing routes, MST, lookups or costs; its own network calls (`fetch`, `XMLHttpRequest`, `WebSocket`), `import(`, any other remote URL; any other JavaScript library |
| `tools/*.py` | stdlib incl. `urllib` (data prep only); `tools/build_hub_models.py` stdlib only, no third-party 3D/mesh libraries (D-049); `tools/build_mindanao_outline.py` stdlib + `urllib`, own RDP simplification (D-055) | must never be imported by any other layer |

Header comment required in every layer. The instructor allows the UI libraries `streamlit`, `folium`, `streamlit-folium`, `branca`, `pandas` (U8, D-039). MapLibre GL JS and deck.gl (JavaScript, drawing only) and one project JavaScript file (D-057, D-058, D-060) are pending instructor confirmation (U16); if refused, the 3D view is dropped and the 2D map alone meets every requirement.

## 15. Team (D-037)
Lead, `project-manager`, `dev-core` (+ `tools/fetch_road_geometry.py`, `data/corridor_shapes.geojson`, `tests/test_corridor_shapes.py`, `tools/build_hub_models.py`, `static/models/*.glb`, `tests/test_hub_models.py` — D-049; + `src/rates.py`, `data/trucks.csv`, `data/crew_rates.csv`, `data/corridor_fees.csv`, `tools/build_mindanao_outline.py`, `data/mindanao_outline.json` and their tests — D-050, D-055), `dev-algorithms` (+ `src/metrics.py`, `tests/test_metrics.py`, `src/planner.py`, `tests/test_planner.py` — D-053), `dev-ui` (`streamlit_app.py`, `ui/*.py`, `ui/map3d.js` and `ui/vendor/` (D-057), `main.py`, `tests/test_ui_logic.py`, `tests/test_app_pages.py`, `tests/test_intro.py`; for the D-050..D-055 build split into dev-ui (intro): `ui/intro.py`, `streamlit_app.py`, `tests/test_intro.py` and dev-ui (rates): all other `ui/*.py`, `main.py`, `tests/test_app_pages.py`, `tests/test_ui_logic.py`). `requirements.txt`, `.streamlit/`, `README.md` belong to the Lead.
