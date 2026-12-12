# PIVOT — ProVision 2.0 (Streamlit + Leaflet)

**For the Lead (main Claude Code session).** The Tkinter version is complete (Phases 0–3 done). This file pivots the front end to a Streamlit web dashboard with a real Leaflet map of Mindanao. The core in `src/` (data, hash table, graph, Kruskal, Dijkstra, routing, serializers) stays and is reused; the D-018 web-ready rules were written for exactly this.

Follow the steps in order. Stop where it says **STOP**.

---

## Step V0.1 — Protect the working version (Lead)
1. `git status` must be clean. If not, commit what's there as `chore: final tkinter state`.
2. `git tag tkinter-final`
3. `git switch -c pivot/streamlit` — all pivot work happens on this branch; merge to `main` only after the V2 gate passes.

## Step V0.2 — Log the decisions (project-manager)
Delegate to `project-manager` with this whole section. Log each as its own entry (next free IDs, expected D-020 onward), update SPEC/INTERFACES/TASKS, and return one combined change brief.

```
Decision: Front end is a Streamlit multipage web dashboard. Tkinter is dropped entirely.
  Supersedes the front-end part of D-008 (src/ stays standard-library only) and the demo-platform part of D-017.

Decision: The map is Leaflet via folium + streamlit-folium, with online tiles (CartoDB Positron as default,
  OpenStreetMap as an option). Internet is available at the venue, so no offline fallback. Supersedes D-011.

Decision: Corridors are drawn along real road shapes. Shapes are fetched ONCE by a data-prep tool
  (tools/fetch_road_geometry.py) from the public OSRM demo server and saved to data/corridor_shapes.geojson.
  The shapes are for drawing only: costs still use the verified distances in edges.csv, and the MST and every
  route are still computed by our own Kruskal and Dijkstra. The app never calls a routing service at runtime.
  If the shapes file is missing, the app falls back to straight lines.

Decision: Hosting. The graded demo runs locally (streamlit run streamlit_app.py). The app is also deployed to
  Streamlit Community Cloud from the public GitHub repo for a shareable link. Because the repo is public:
  no secrets, no real business names, invented stock data only.

Decision: Dashboard pages: Overview · Network Map · Contracted Network · Route Planner · Node Lookup · Settings.
  Overview KPIs: number of nodes, number of corridors, cost of all corridors (sum of ₱/ton), contracted network
  cost, savings (₱ and %), average ₱/ton per corridor, contracted network km, current diesel price.

Decision: Clicking a node on the map opens its details through the hash table lookup, with buttons
  "Route from here" (suppliers) and "Route to here" (branches and project sites) that open the Route Planner
  pre-filled.

Decision: Branding. Display name "ProVision 2.0", subtitle "Mindanao Construction Supply Network Mapping System".
  Palette: steel blue #1F4E79 (primary lines, headers), safety orange #F28C28 (accent, routes, buttons),
  light steel #EEF3F8 (panels), text #1B2A3A. Text-only logo. The repo name does not change.

Decision: Restriction rules are split by layer. src/ and main.py: standard library only, as before.
  UI layer (streamlit_app.py, app_pages/, ui/): may also use streamlit, folium, streamlit_folium, branca, pandas;
  may NOT use any graph, hashing, shortest-path, MST or routing library, and may NOT make network calls.
  tools/: data-prep scripts, may use urllib; never imported by the app. Confirm UI libraries with the instructor
  (new "Needs the user" item).

Decision: The Kruskal step-through becomes a slider (plus Play) on the Contracted Network page that redraws the
  map with the corridors accepted so far and the current corridor marked accepted or rejected. Supersedes the
  format in D-015a.

Decision: dev-gui is retired and replaced by dev-ui (Streamlit). Tkinter files are deleted on the pivot branch;
  they remain recoverable from the tkinter-final tag.
```

**Interface changes the PM must write into `docs/INTERFACES.md`** (mark each `# changed in D-###`):

- §1 `data_loader.py` — add:
  ```python
  class CorridorShape:
      from_name: str
      to_name: str
      coordinates: list[tuple[float, float]]   # (lat, lon) points along the road, endpoints included
      source_km: float | None                  # road km reported by OSRM, for comparison only
  def load_corridor_shapes(path: str) -> list[CorridorShape]   # missing file -> [] (app draws straight lines)
  ```
  `edges.csv` gains an optional column `via` = `"lat,lon;lat,lon"` waypoints used only by the fetch tool to force the intended road.
- §4 `Edge` — add `edge_id: int` (position in `edge_list()`, preserved by `copy()` and `subgraph_from_edges()`).
- §5 `Network` — add `shape_of(edge: Edge) -> list[tuple[float, float]]` (real shape if loaded, otherwise the two endpoint coordinates). Shapes are stored in a list indexed by `edge_id` (no dict).
- §5a `serializers.edge_to_json` — add `"edge_id"` and `"shape"`.
- New §13 `src/metrics.py` (dev-algorithms):
  ```python
  class NetworkKpis:
      node_count: int
      corridor_count: int
      all_corridors_cost: float      # sum of every corridor's ₱/ton
      contracted_cost: float         # MST total
      savings: float                 # all - contracted
      savings_percent: float
      average_cost_per_ton: float    # mean corridor weight
      contracted_km: float
  def compute_kpis(graph: Graph, mst: MSTResult) -> NetworkKpis
  ```
- §11 GUI — **replace** with the UI section in Appendix B.

## Step V0.3 — Lead setup on the pivot branch
1. **CLAUDE.md:** update §1 (Streamlit + Leaflet, ProVision 2.0), §2 (layered rules from the decision above), §3 team table (remove dev-gui, add dev-ui with the ownership in Appendix A; `tools/` owned by dev-core; `requirements.txt`, `.streamlit/`, `README.md` owned by Lead), §4.4 gate (Step V2), §6 (web-ready rules now live).
2. **Agents:** delete `.claude/agents/dev-gui.md`; create `.claude/agents/dev-ui.md` from Appendix A. In `dev-core.md` add ownership of `tools/fetch_road_geometry.py`, `data/corridor_shapes.geojson`, `tests/test_corridor_shapes.py`. In `dev-algorithms.md` add `src/metrics.py`, `tests/test_metrics.py`.
3. **`scripts/check_restrictions.py`:** split into layers.
   - `src/*.py`, `main.py`: current rules (forbidden imports, no dict/set in the data-structure files, header).
   - UI files (`streamlit_app.py`, `app_pages/*.py`, `ui/*.py`): header required; forbidden imports: `networkx`, `igraph`, `scipy`, `heapq`, `queue`, `graphlib`, `osmnx`, `routingpy`, `openrouteservice`, `polyline`, `requests`, `urllib`, `httpx`, `sklearn`, `tools`.
   - `tools/*.py`: header required; must not be imported by any other layer.
4. **`requirements.txt`:** `streamlit`, `folium`, `streamlit-folium`, `pandas`. Create a venv (`python -m venv .venv`), install, then pin the installed versions with `==`.
5. **`.streamlit/config.toml`:**
   ```toml
   [theme]
   base = "light"
   primaryColor = "#F28C28"
   backgroundColor = "#FFFFFF"
   secondaryBackgroundColor = "#EEF3F8"
   textColor = "#1B2A3A"
   font = "sans serif"
   ```
6. **`.gitignore`:** add `.streamlit/secrets.toml`.
7. **`.vscode/launch.json`:** replace "Run app" and "Run app (fixtures)" with **"Run ProVision (Streamlit)"** (`"module": "streamlit"`, `"args": ["run", "streamlit_app.py"]`). Keep Self-test, All tests, Restriction check.
8. **`main.py`:** becomes CLI only (`--selftest`); no GUI launch. Owned by dev-ui.
9. Commit: `chore(pivot): decisions, agents, rules and config for ProVision 2.0`.

**STOP** — report the change brief summary to the user and wait for "go".

## Step V1 — Parallel build (all three at once, one message)

### dev-core
| ID | Task | Acceptance |
|---|---|---|
| R1 | `tools/fetch_road_geometry.py`: for each row of `edges.csv`, call `https://router.project-osrm.org/route/v1/driving/{lon,lat};[via…;]{lon,lat}?overview=simplified&geometries=geojson`, one request per second, custom User-Agent, save a GeoJSON FeatureCollection (one LineString per corridor with `from_name`, `to_name`, `source_km`) to `data/corridor_shapes.geojson`. Print a review table: corridor, our km, OSRM km, difference %, and **WARN** if the shape passes within 3 km of any other node (it probably goes through another hub) or the km differ by more than 10%. | Runs end to end; file committed; review table pasted into the hand-off report |
| R2 | `load_corridor_shapes`, `CorridorShape`, `Edge.edge_id`, `Network.shape_of`, serializer fields | `tests/test_corridor_shapes.py`: loads file, missing file → `[]`, `shape_of` fallback, shape endpoints match node coordinates within 1 km |

### dev-algorithms
| ID | Task | Acceptance |
|---|---|---|
| R3 | `src/metrics.py` per INTERFACES §13 | `tests/test_metrics.py`: hand-computed example; savings ≥ 0 |
| R4 | Confirm `edge_id` survives `copy()`/`subgraph_from_edges()` in every algorithm result | Existing tests + one new test per result type |

### dev-ui
Tasks U1–U9 in Appendix B. Build against the existing real `build_network()` (core is done); use the straight-line fallback until R1/R2 land.

## Step V2 — Integration and gate (Lead)
```
python -m unittest discover -s tests -t . -v      # includes Streamlit AppTest page tests
python scripts/check_restrictions.py
python main.py --selftest
```
Then `streamlit run streamlit_app.py` must start without errors (check the terminal log for 10 seconds, then stop it). Give the user the manual click-through checklist from dev-ui. If the gate passes: commit, merge `pivot/streamlit` into `main`, tag `provision-2.0-beta`. Push only if the user already agreed to pushing.

**STOP** — report, including every WARN line from R1 so the user can add `via` waypoints or fix distances.

## Step V3 — Deploy and docs
- **Lead:** write `README.md` (what ProVision 2.0 is, screenshots placeholder, run locally, run tests, deploy steps below, course credits).
- **project-manager:** update `docs/DEMO_SCRIPT.md` for the Streamlit flow (Overview → Network Map click a node → Contracted Network slider → Route Planner + comparison → Cheapest supplier → Node Lookup with bucket view → Settings diesel change).
- **The user deploys** (Claude Code cannot sign in for them): share.streamlit.io → sign in with GitHub → *Create app* → this repo, branch `main`, main file `streamlit_app.py` → Deploy. Lead adds the resulting URL to README when the user sends it.
- Reminder for the user: Community Cloud apps go to sleep when idle. Open the link a few minutes before any presentation that uses it.

---

## Appendix A — `.claude/agents/dev-ui.md`
```markdown
---
name: dev-ui
description: UI developer for ProVision 2.0. Use for the Streamlit multipage dashboard, the Leaflet map (folium + streamlit-folium), page layout, session state, theming, map click handling, the Kruskal slider, and Streamlit AppTest page tests. Also owns main.py (--selftest CLI).
tools: Read, Write, Edit, Bash, Grep, Glob
---

You are **dev-ui**. You build what the instructor and anyone with the link will see: ProVision 2.0, a clean,
fast Streamlit dashboard with a real map of Mindanao that makes every algorithm visible.

## Read first, every time
`CLAUDE.md` (§2 layered rules, §4.5 conflict rules), `docs/SPEC.md` (UI and branding sections),
`docs/INTERFACES.md` §5, §5a, §7, §9–11, §13, and the decisions the Lead names.

## You own (edit only these)
`streamlit_app.py`, `app_pages/*.py`, `ui/*.py`, `main.py`, `tests/test_ui_logic.py`, `tests/test_app_pages.py`.

## Hard rules
- The UI never computes paths, spanning trees or hashes. It calls `build_network`, `network.find`,
  `network.reweighted`, `kruskal_mst`, `compare_routes`, `cheapest_supplier`, `order_total`, `compute_kpis`
  and draws the results.
- Every node name the user types, selects or clicks is resolved with `network.find()` (the hash table).
- Allowed imports: streamlit, folium, folium.plugins, streamlit_folium, branca, pandas, json, math, src.*, ui.*.
  No network calls (map tiles are loaded by the browser, not by Python).
- Header comment (SPEC §9) and `# SECTION:` blocks in every file. Pure helpers (formatting, filtering,
  colours, legend HTML) live in `ui/` as plain functions and are unit-tested in `tests/test_ui_logic.py`.
- You never run git commands; the Lead commits.

## Done means
1. `python -m unittest discover -s tests -t . -v` passes, including `tests/test_app_pages.py`
   (every page runs under `streamlit.testing.v1.AppTest` with no exception).
2. `python scripts/check_restrictions.py` and `python main.py --selftest` pass.
3. You return: files changed, one paragraph per page, and a manual click-through checklist for the user.
```

## Appendix B — UI specification (INTERFACES §11 replacement + dev-ui tasks)

**Structure**
```
streamlit_app.py            entry point: st.set_page_config(page_title="ProVision 2.0", layout="wide"),
                            branding header, st.navigation([...st.Page...]).run()
app_pages/overview.py       Overview
app_pages/network_map.py    Network Map
app_pages/contracted.py     Contracted Network (MST)
app_pages/route_planner.py  Route Planner (+ Cheapest supplier tab)
app_pages/node_lookup.py    Node Lookup (+ hash table view)
app_pages/settings.py       Settings
ui/state.py                 cached base network, current network/config, MST, selections
ui/map_view.py              folium map builders
ui/theme.py                 colours, node styles, legend HTML, branding header
ui/formatters.py            peso(), km(), percent(), tons() — pure
```

**`ui/state.py`**
```python
def get_base_network() -> Network                 # @st.cache_resource, build_network("data")
def get_cost_config() -> CostConfig               # st.session_state, defaults from the base network
def set_cost_config(config: CostConfig) -> None
def get_network() -> Network                      # base.reweighted(current config), cached per config values
def get_mst() -> MSTResult                        # kruskal_mst on get_network().graph, cached per config values
def get_selected_node() -> str | None             # last clicked/searched node name
def set_selected_node(name: str | None) -> None
def set_route_prefill(source: str | None, destination: str | None) -> None
```

**`ui/map_view.py`**
```python
def build_base_map(network, tiles: str = "CartoDB positron") -> folium.Map   # centre ~ (7.6, 124.9), zoom 7, fit bounds
def add_corridors(fmap, network, edges, style: str) -> None   # style: "all" | "dimmed" | "mst" | "kruskal_current_ok" | "kruskal_current_rejected"
def add_nodes(fmap, network, selected: str | None = None) -> None
def add_route(fmap, network, path, style: str) -> None        # "route" = AntPath orange; "contracted" = dashed steel blue
def add_legend(fmap) -> None
```
Every corridor is drawn with `network.shape_of(edge)`. Node tooltip = the exact node name (used to resolve clicks). Corridor tooltip: `"<A> – <B> · <km> km · ₱<cost>/ton"`.

**Map styles**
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

**dev-ui tasks**
| ID | Task | Acceptance |
|---|---|---|
| U1 | Delete `src/gui.py`, `src/canvas_view.py`, `src/gui_fixtures.py`, `tests/test_gui_logic.py`; make `main.py` CLI-only `--selftest` | Self-test passes; no `tkinter` anywhere |
| U2 | `ui/theme.py`, `ui/formatters.py`, branding header ("ProVision 2.0" + subtitle) on every page, footer with course title and the user's name | `test_ui_logic.py` covers formatters/colours |
| U3 | `ui/state.py` + `ui/map_view.py` | Map renders all 15 nodes and 22 corridors |
| U4 | **Overview**: 8 KPI cards (`st.metric`) from `compute_kpis`, small map with contracted network, short "what this app does" text | Numbers match `--selftest` |
| U5 | **Network Map**: full map; filter by node type; click a node (`st_folium(..., returned_objects=["last_object_clicked_tooltip"])`) → details panel via `network.find` + "Route from here"/"Route to here" → `set_route_prefill` + `st.switch_page` | Click opens correct details |
| U6 | **Contracted Network**: map with MST; table of contracted corridors (A, B, km, ₱/ton) sorted by cost; totals; **Kruskal slider** over `mst.steps` (+ Play button stepping with `st.rerun`), caption "Step k: A – B ₱x — added / rejected (would form a cycle)", running total | Slider end state equals full MST |
| U7 | **Route Planner** tab 1: supplier select → delivery-type radio (Branch restock / Project site) → filtered destination select → tons input → "Find cheapest route". Results: metrics (₱/ton, km, order total ₱), hop table, comparison callout "Contracted corridors only: ₱X/ton (+₱Y, +Z%)", map with both routes. Tab 2 **Cheapest supplier**: destination only → ranked supplier table + map of the best route | Prefill from U5 works |
| U8 | **Node Lookup**: free-text search (shows that "  davao MAIN supply " still matches), result card (type, location, materials, capacity, bucket index, chain position); **hash table view**: bar chart of chain length per bucket, load factor, and a table of non-empty buckets listing their chains | Case/space-insensitive match; collisions visible |
| U9 | **Settings**: diesel price, km/L, other ₱/km, payload inputs → "Recompute" → `set_cost_config`; show before/after contracted cost; "Reset to file values"; map tiles choice (CartoDB Positron / OpenStreetMap) | Changing diesel changes Overview KPIs and routes |
