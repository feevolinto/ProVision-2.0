# TASKS

Owner: `project-manager`. Status: `todo` · `doing` · `done` · `blocked`. Dev agents report status to the Lead; the PM updates this file.

## Phase 0 — Setup
| ID | Owner | Task | Status |
|---|---|---|---|
| S1 | lead | Create `src/__init__.py` with header; confirm `scripts/check_restrictions.py` runs | done |
| S2 | project-manager | Consistency pass on DECISIONS/SPEC/INTERFACES/TASKS; produce Phase 1 brief | done |
| S3 | lead | Repo + VS Code setup per CLAUDE.md §5.1 (git init, first commit, optional private GitHub, `code .`) — existing repo + remote, see D-020 | done |

## Phase 1 — Parallel build
### dev-core
| ID | Task | Acceptance | Status |
|---|---|---|---|
| C1 | `data/nodes.csv` — 15 nodes per SPEC §3, invented facility names, approx lat/lon, materials, capacity | Loads; 3/5/3/4 by type | done |
| C2 | `data/edges.csv` — 22 corridors per SPEC §4, best-estimate km, `verified=false` | Loads; 22 rows; names match nodes | done |
| C3 | `data/config.json` with D-016 defaults + `_notes` | Loads | done |
| C4 | `src/data_loader.py` | `tests/test_data_loader.py`: good files, bad number, missing column → `DataError` with line | done |
| C5 | `src/cost_model.py` | `tests/test_cost_model.py`: hand-computed example matches | done |
| C6 | `src/hash_table.py` | `tests/test_hash_table.py`: put/get/overwrite/remove, case/space-insensitive, forced collisions (capacity 2), resize keeps all keys, `locate` | done (base change follows in C10, D-022) |
| C7 | `src/graph.py` + `src/network.py` | `tests/test_graph.py`, `tests/test_network.py`: duplicates rejected, connectivity, subgraph, `copy`, build_network on real data = 15/22, `reweighted` changes weights on the copy and leaves the original unchanged | done |

### dev-algorithms
| ID | Task | Acceptance | Status |
|---|---|---|---|
| A1 | `tests/fake_graph.py` per INTERFACES §12 | Used by A2–A6 tests | done |
| A2 | `src/union_find.py` | `tests/test_union_find.py` | done |
| A3 | `src/kruskal.py` | `tests/test_kruskal.py`: known textbook graph total; n−1 edges; steps record rejections; disconnected → ValueError | done |
| A4 | `src/min_heap.py` | `tests/test_min_heap.py`: ordering vs `sorted()` on random data, duplicates, empty pop | done |
| A5 | `src/dijkstra.py` | `tests/test_dijkstra.py`: known graph, unreachable, source==target | done |
| A6 | `src/routing.py` | `tests/test_routing.py`: contracted ≥ cheapest; cheapest_supplier order; order_total | done |

Tkinter front end (dev-gui, G1–G11) retired by D-028/D-037; recoverable from git tag tkinter-final.

## Phase 2 — Integration
Gate passed: 140 tests OK, `check_restrictions` OK, `python3 main.py --selftest` exit 0 on real data.

| ID | Owner | Task | Status |
|---|---|---|---|
| A7 | dev-algorithms | Run algorithm tests against real `Graph` as well as FakeGraph | done |
| C8 | dev-core | Real dataset connected; print weight table for review | done |
| C9 | dev-core | `src/serializers.py` per INTERFACES §5a + `tests/test_serializers.py` (output passes `json.dumps`) | done |
| L1 | lead | Full gate + `--selftest` on real data | done |

## Phase 3 — Demo polish
Code gate passed: 166 tests OK, `check_restrictions` OK, `python3 main.py --selftest` exit 0 on real data.

| ID | Owner | Task | Status |
|---|---|---|---|
| C10 | dev-core | D-022: `src/hash_table.py` base 31 → 37 (named constant, e.g. `HASH_BASE = 37`); capacity selection (constructor + resize) skips a prime equal to the base. Update header/section comments. Acceptance in `tests/test_hash_table.py`: (a) `HashTable(37).capacity() != 37`; (b) resizing from 17 (next prime ≥ 34 would be 37) gives a capacity ≠ 37; (c) the 15 real facility names from `data/nodes.csv` put into `HashTable(31)` occupy **more than 6** non-empty buckets and the longest chain is **< 5** (base 31 gave 6 buckets, longest 5) — test reads names via `load_nodes`; (d) all existing C6 tests still pass. Report the new bucket count and longest chain to the Lead | done |
| C11 | dev-core | D-024: in `build_network` (`src/network.py`), after the 15 facility `put`s, add each node's `city`, and the short form of cities ending in " City", via `put` **only if** `not lookup.contains(key)`; value = the same `NodeInfo`. Acceptance in `tests/test_network.py`: `find("Davao City")`, `find("davao")`, `find(" CAGAYAN de oro ")` return the same `NodeInfo` object as the facility; `find("Valencia")` → "Valencia Depot"; `lookup.size() == 34` (update the old `== 15` assertion); a fixture/unit case where a city equals an existing facility name keeps the facility (facility wins) and two nodes sharing a city map to the first; `lookup.locate("Davao City") != lookup.locate("Davao Main Supply")`; `reweighted()` network still finds city keys. Also `src/serializers.py` `lookup_to_json`: add `matched_key_kind` ("facility"/"city"), bucket/position of the typed query; test in `tests/test_serializers.py`. City keys go in after edges + connectivity (D-027) | done |
| P1 | project-manager | `docs/DEMO_SCRIPT.md`: per-file "explain this" notes for core files + instructor Q&A + before-demo checklist (demo flow rewritten in P2; Tkinter parts removed by D-038) | done |
| L2 | lead | Final gate; list `verified=false` edges for the user | todo |

## Pivot — ProVision 2.0 (Streamlit + Leaflet, D-028 to D-037)
Branch `pivot/streamlit`; Tkinter version at tag `tkinter-final`. Source plan: `docs/PIVOT_PROMPT.md`.
**ID note:** the plan's dev-ui tasks U1–U9 are renamed **UI1–UI9** here so they do not clash with the "Needs the user" IDs U1–U12.

### Lead setup
| ID | Owner | Task | Status |
|---|---|---|---|
| V0.1 | lead | Clean status, tag `tkinter-final`, branch `pivot/streamlit` | done |
| V0.2 | project-manager | Log D-028..D-037; update SPEC/INTERFACES/TASKS; change brief | done |
| V0.3 | lead | CLAUDE.md §1/§2/§3/§4.4/§6; agents (delete `dev-gui.md`, create `dev-ui.md`, extend `dev-core.md`/`dev-algorithms.md`); layered `scripts/check_restrictions.py` (SPEC §14); `requirements.txt` (venv, pinned `==`); `.streamlit/config.toml`; `.gitignore` `.streamlit/secrets.toml`; `.vscode/launch.json` "Run ProVision (Streamlit)"; commit `chore(pivot): ...`; STOP for user "go" | done (user said "go") |
| V0.4 | project-manager | D-038/D-039: remove Tkinter-only docs from SPEC/INTERFACES/TASKS/DEMO_SCRIPT; record U8/U11/U12 answers | done |

### V1 — Parallel build (doing)
R1–R4 and UI1–UI9 below are in progress after the user's "go".

### dev-core
| ID | Task | Acceptance | Status |
|---|---|---|---|
| R1 | `tools/fetch_road_geometry.py` (D-030): per `edges.csv` row (honour optional `via`), OSRM demo `route/v1/driving/...?overview=simplified&geometries=geojson`, 1 request/s, custom generic User-Agent; write `data/corridor_shapes.geojson` (LineString per corridor, `from_name`, `to_name`, `source_km`). Print review table: corridor, our km, OSRM km, diff %, **WARN** if the shape passes within 3 km of another node or km differ > 10% | Runs end to end; file committed by Lead; review table (all WARN lines) in the hand-off report | doing |
| R2 | `CorridorShape`, `load_corridor_shapes`, optional `via` column in `load_edges`, `Edge.edge_id`, `Network.shapes` + `shape_of`, `build_network` loads shapes, `reweighted` keeps them, `edge_to_json` `edge_id` + `shape` (INTERFACES §1, §4, §5, §5a) | `tests/test_corridor_shapes.py`: loads file; missing file → `[]`; `shape_of` straight-line fallback; shape endpoints within 1 km of node coordinates; existing tests still pass; `edges.csv` without `via` still loads; `edge_to_json(graph, edge, network=None)` signature as in INTERFACES §5a (confirmed D-039) | doing |

### dev-algorithms
| ID | Task | Acceptance | Status |
|---|---|---|---|
| R3 | `src/metrics.py` per INTERFACES §13 (D-032) | `tests/test_metrics.py`: hand-computed example; savings ≥ 0; real data matches `--selftest` MST total | doing |
| R4 | Confirm `edge_id` survives `copy()`/`subgraph_from_edges()` in every algorithm result (`MSTResult.edges`, `KruskalStep.edge`, `PathResult.edges`, both `RouteComparison` paths); add `edge_id` to `FakeEdge` | Existing tests + one new test per result type | doing (after R2's `Edge.edge_id`) |

### dev-ui (replaces dev-gui, D-037)
UI1–UI9 multipage layout superseded by D-040; recoverable from tag provision-2.0-beta.

### Gate, docs and deploy
| ID | Owner | Task | Status |
|---|---|---|---|
| V2 | lead | Gate: `python3 -m unittest discover -s tests -t . -v` (incl. AppTest), `python3 scripts/check_restrictions.py`, `python3 main.py --selftest`, `streamlit run streamlit_app.py` starts clean (10 s log check); user click-through checklist; merge to `main`, tag `provision-2.0-beta`; report every R1 WARN line | todo |
| V3a | lead | `README.md`: what ProVision 2.0 is, screenshots placeholder, run locally, run tests, deploy steps, course credits; add Cloud URL when the user sends it | todo |
| P2 | project-manager | Rewrite `docs/DEMO_SCRIPT.md` for the **single-page** flow (re-scoped by D-040): stat strip → Contracted network layer + Network plan slider → Generate default plan (breakdown + comparison) → Via depot → cheaper-supplier tip "Use it" → search with collision + Under the hood → diesel/truck change + Generate; per-file notes for `ui/*` and new `src` functions | todo (after SP-gate) |
| V3b | user | Deploy to Streamlit Community Cloud (see U10) | todo |

## Single-page UI (D-040 to D-044)
Branch `ui/single-page`. Source plan: `docs/UI_SINGLE_PAGE_PROMPT.md`. SP1–SP3 and SP4–SP9 run in parallel; dev-ui uses the INTERFACES signatures and wires real calls as SP1–SP3 land.

| ID | Owner | Task | Acceptance | Status |
|---|---|---|---|---|
| SP0 | project-manager | Log D-040..D-044; update SPEC/INTERFACES/TASKS; change brief | Done in this pass | done |
| SP1 | dev-core | `data/config.json` (3 rates 12/5/8, `truck_types`, `default_truck`, `_notes` placeholders); `TruckType`, `CostConfig` new fields + `other_cost_php_per_km` property, `load_config`, `load_truck_types`, `config_for_truck` (INTERFACES §1); `Network.truck_types` + `reweighted` keeps it (§5); `cost_per_ton` validates each rate (§2); update all fixtures/tests that build `CostConfig` | `tests/test_data_loader.py`: loads new keys; default truck sets km/L 3.5 + payload 15; unknown `default_truck`, empty/duplicate truck list, non-positive value, legacy-only `other_cost_php_per_km` → `DataError`; `other_cost_php_per_km == 25.0`; `--selftest` MST total unchanged vs. before | todo |
| SP2 | dev-core | `CostBreakdown`, `cost_breakdown`, `leg_breakdowns` (§2); `breakdown_to_json`, `plan_to_json` (§5a) | `tests/test_cost_model.py`: hand-computed example; 16 t / 15 t payload = 2 trips; 15 t = 1 trip; leg sums == route total (`assertAlmostEqual`); tons ≤ 0 → ValueError. `tests/test_serializers.py`: `plan_to_json` with and without via passes `json.dumps`; legs count == route edges | todo |
| SP3 | dev-algorithms | `route_via`, `compare_routes_via` in `src/routing.py` (§10) | `tests/test_routing.py`: via == source and via == target equal `shortest_path`; unreachable via (FakeGraph) → None; totals == sum of both halves; no duplicated via index; `via=None` equals `compare_routes`; contracted ≥ cheapest with via; also against real `Graph` | todo |
| SP4 | dev-ui | `ui/theme.py` (palette §8, `inject_global_css`, `render_top_bar`, `section_label`, cards, fonts, hidden sidebar/nav, laptop-fit CSS), top-bar search via `network.find` + `lookup.locate` toast, layer selector, stat strip, footer | Search hit/miss messages; footer exactly `CMSC 122 · Feevol Into`; palette constants tested in `tests/test_ui_logic.py` | todo |
| SP5 | dev-ui | `ui/map_view.py` `build_map` with 3 layers, legend, hash-built popups, click-to-fill (`last_object_clicked_tooltip` → `network.find`), via ring marker, focus | 15 nodes + 22 corridors drawn; clicking each node type fills the right Plan field | todo |
| SP6 | dev-ui | `ui/plan_panel.py` + `ui/state.py`: ①–④ cards, Via default Direct, filtered destination, truck muted text, rates, Reset rates, Generate (stores plan; switches layer to My route), empty state, defaults Davao → Butuan, 20 t | Inputs do nothing until Generate; one click with defaults gives a plan | todo (after SP1, SP3) |
| SP7 | dev-ui | `ui/results.py`: 6 tiles, stacked HTML bar, comparison callout, cheaper-supplier tip + Use it (ranked to depot when via set), legs table, 2 CSV downloads | Tile totals == `cost_breakdown`; legs sum == total; Use it swaps supplier and regenerates | todo (after SP2) |
| SP8 | dev-ui | `ui/network_plan.py`: totals + savings, Kruskal slider + Play, caption, compact map, sortable table | Slider end state equals full MST | todo |
| SP9 | dev-ui | `ui/under_the_hood.py`: bucket chart (collisions `ACCENT`), load factor, non-empty buckets with chains, 3 data-file tables | Collisions visible; 34 keys shown | todo |
| SP10 | dev-ui | Delete `app_pages/` and sidebar code; fold `ui/components.py` / `ui/logic.py` into the §11 files; update `tests/test_app_pages.py` (AppTest: page loads, Generate with defaults produces results, search finds "  davao MAIN supply ", Use it swaps supplier) and `tests/test_ui_logic.py` | `check_restrictions` OK; no `app_pages` imports left | todo |
| SP11 | dev-ui | D-045: `ui/map_view.py` `build_map` (and the compact map in `ui/network_plan.py`) use `tiles="OpenStreetMap"` with attribution "© OpenStreetMap contributors"; remove every CartoDB reference; add a light CSS filter on `.leaflet-tile-pane` only (via `ui/theme.py` CSS, injected into the map HTML if the iframe does not inherit page CSS) | No "CartoDB"/"positron" string left in `ui/`; map shows no "API KEY REQUIRED" watermark; OSM attribution visible; markers/corridors keep palette colours (filter not applied to them); `tests/test_ui_logic.py`/AppTest still pass | todo |
| SP12 | dev-ui | D-046 Clear route: in `ui/plan_panel.py` show a **Clear route** button next to Generate plan only while a plan exists; on click remove the plan key (constant in `ui/state.py`) from `st.session_state`, set the layer to All corridors, rerun. `ui/results.py` shows the empty-state card; `ui/map_view.py` *My route* with no plan draws no route lines. Plan inputs untouched | AppTest in `tests/test_app_pages.py`: Generate → results shown → Clear route → empty-state card shown, no plan in session state, layer == All corridors, supplier/via/destination/tons/rates unchanged; Generate again gives the same totals; selecting My route with no plan does not error | todo |
| SP13 | dev-ui | D-047 search dropdown: top-bar search in `ui/theme.py` becomes a type-ahead list of the 15 hubs ("<name> · <Type>", ordered by type then name, built from `network.nodes`) that also accepts free text (`st.selectbox(..., accept_new_options=True)`, else text input + selectbox fallback). Strip the label, then resolve with `network.find()` + `lookup.locate()` as before (toast with bucket/position; miss "No hub named …") | Dropdown lists exactly 15 options; choosing each one focuses that hub and toasts its bucket/position; free text "  davao MAIN supply " and "davao" still hit; "xyz" gives "No hub named …"; option-label helper unit-tested in `tests/test_ui_logic.py`; `scripts/check_restrictions.py` OK (no dict lookup replaces `find`) | todo |
| SP14 | dev-ui | D-048 3D view: new `ui/map3d.py` `build_deck(network, layer, plan, mst, focus=None) -> pydeck.Deck` (INTERFACES §11; header comment + `# SECTION:` blocks): pitch ~45° ViewState, `ColumnLayer` hubs (type colour, height ∝ `stock_capacity_tons`, min height), `PathLayer` corridors via `network.shape_of(edge)` with All/Contracted/My route rules, cheapest route raised `ACCENT`, contracted-only `INK`, via depot highlighted, hash-lookup tooltips, CARTO Positron vector `map_style`, focus centring. **3D view** `st.toggle` beside the layer selector (`ui/theme.py`), state key in `ui/state.py`; `streamlit_app.py` renders `st.pydeck_chart(..., on_select="rerun", selection_mode="single-object")` when on, else the unchanged 2D map; picked hub → `network.find()` → same Plan-panel fill helper as 2D | `tests/test_ui_logic.py`: `build_deck` returns a Deck with pitch ≈ 45, a hub layer of exactly 15 rows and 22 corridor paths; tallest column = hub with max `stock_capacity_tons`; layer "route" with plan adds cheapest + contracted-only paths, with `plan=None` adds none; `focus` changes the view centre to that hub; `map_style` contains no API key. AppTest: toggle off by default (2D map rendered), toggle on renders without error with and without a plan, Generate/Clear route keep the toggle state. 2D tests unchanged and passing; `scripts/check_restrictions.py` OK with `pydeck` allowed (after Lead update); no `requests`/`urllib` in `ui/map3d.py` | todo |
| SP15 | dev-core | D-049 hub models: `tools/build_hub_models.py` (header comment + `# SECTION:` blocks; stdlib only: `struct`, `json`, `math`, `pathlib`) builds original low-poly models and writes `static/models/supplier.glb` (factory: sawtooth roof + chimney), `branch.glb` (warehouse/hardware store: gable roof, roll-up door), `depot.glb` (storage silos + shed), `project_site.glb` (backhoe); follow the INTERFACES §11 model-file contract; commit the 4 files | `tests/test_hub_models.py`: each file exists, header magic `glTF` version 2, length field == file size, JSON chunk parses with 1 scene, ≥ 1 mesh, POSITION accessor min/max within x,z ∈ [-0.5, 0.5] (±0.05), min y ≈ 0, no external `uri`; running the script twice gives byte-identical files; `scripts/check_restrictions.py` OK (no third-party imports in `tools/build_hub_models.py`, not imported by `src/`/`ui/`) | todo |
| SP16 | dev-ui | D-049: in `ui/map3d.py` replace the hub `ColumnLayer` with `ScenegraphLayer`(s) using `MODEL_URLS` (`app/static/models/<type>.glb`), `get_color` = node-type palette colour, scale by `stock_capacity_tons` within ~0.6×–1.4× base, pbr lighting, pickable rows with exact `name`; tooltips, click-to-fill, via highlight and focus unchanged; legend unchanged | `tests/test_ui_logic.py`: `build_deck` hub layers are `ScenegraphLayer`, 15 hub rows total, each row's model URL matches its node type, largest scale = hub with max capacity, all scales within the range; SP14 corridor/route/focus tests still pass. AppTest: toggle on renders with and without a plan. Lead manual check (local and Streamlit Cloud): 4 model types visible, coloured, clickable (fills Plan panel); if `.glb` fails to load (e.g. served as text/plain) report back rather than embedding files | todo (after SP15 + Lead config) |
| SP-gate | lead | Unit tests (incl. AppTest), `scripts/check_restrictions.py`, `python3 main.py --selftest`, `streamlit run streamlit_app.py` starts clean; Playwright screenshots (before/after Generate, 1440×900 and 1366×768) into `docs/design/screens/` if available, else a visual checklist for the user; commit `feat(ui): single-page planner (SP1–SP10)`, merge to `main`, tag `provision-2.0-single-page`, STOP and report | All green; `--selftest` MST total unchanged; screenshot paths or checklist in the report | todo |

## Needs the user
| ID | Item | Status |
|---|---|---|
| U1 | Provide your name for header comments ("Feevol Into") | done |
| U2 | Verify each corridor distance in Google Maps, set `verified=true` | todo |
| U3 | Set the current diesel price in `data/config.json` | todo |
| U4 | Ask instructor about `sorted()` (D-012) — allowed (D-023) | done |
| U5 | Should city names (e.g. "Davao") also work as lookup keys, or only facility names? — yes (D-024; task C11) | done |
| U6 | Should `cost_per_ton` allow `other_cost_php_per_km = 0` (currently rejected as non-positive)? — no, stays rejected (D-025) | done |
| U7 | Approve D-021: change hash base from 31 to 37 (capacity stays 31, resize never picks capacity = base)? — yes (D-022; task C10) | done |
| U8 | Confirm with the instructor that the UI may use `streamlit`, `folium`, `streamlit-folium`, `branca`, `pandas` (D-035) — allowed (D-039) | done |
| U9 | Review the R1 WARN lines (shape passes near another hub, or km differs > 10%); add `via` waypoints in `edges.csv` or fix distances (ties in with U2) | todo (after R1) |
| U15 | D-046: confirm "remove the first generated path" means one Clear route button that removes the current plan (inputs kept), not keeping several routes and removing only the first | todo |
| U16 | D-048: confirm with the instructor that the UI may also use `pydeck` (3D map rendering only; ships with Streamlit; no graph/routing algorithms) | todo |
| U10 | Deploy to Streamlit Community Cloud (share.streamlit.io → GitHub sign-in → Create app → this repo, branch `main`, `streamlit_app.py`) and send the URL to the Lead (D-031) | todo (after V2) |
| U11 | Confirm the GitHub repo `feevolinto/ProVision-2.0` is public (or may be made public) — D-031 assumes a public repo; D-019 originally said private — already public, user is fine with it (D-039) | done |
| U12 | Give the exact course title (code + name) for the UI footer (task UI2) — "CMSC 122" (D-039) | done |
| U13 | D-042: may any of the three split rates (e.g. tolls & fees) be 0, or must each stay > 0 as D-025 required? (Default until answered: each > 0) | todo |
| U14 | D-042: verify the rate split 12/5/8 ₱/km and the truck types (6-wheeler 8 t 5.0 km/L, 10-wheeler 15 t 3.5 km/L, Trailer 25 t 2.5 km/L) — placeholders | todo |
