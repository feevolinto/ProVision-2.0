# DECISIONS LOG

Owner: `project-manager`. Append-only: never edit or delete an old entry. To reverse a decision, add a new one that says `Supersedes D-xxx` and set the old one's status line to `Superseded by D-yyy` (this status line is the only edit allowed).

Entry format:
```
## D-### — <short title>
- Date: YYYY-MM-DD | Status: Accepted | Proposed | Open | Superseded by D-### | Source: user | lead | agent
- Decision: <what>
- Reason: <why>
- Impact: <files / agents / SPEC sections touched>
```

---

## D-001 — Scope: routing and network cost only
- Date: 2026-12-12 | Status: Accepted | Source: user
- Decision: The project covers network design (MST) and order routing (Dijkstra) plus node lookup. No inventory or scheduling.
- Reason: Keeps the project focused on the graded topics.
- Impact: SPEC §1, §10.

## D-002 — MST = contracted corridors; Dijkstra runs on the full graph (Option A)
- Date: 2026-12-12 | Status: Accepted | Source: user
- Decision: The full graph holds every possible corridor. The MST is the set of corridors under long-term contract. Dijkstra finds the cheapest route on the full graph, and the app also shows the cost of the route that uses contracted corridors only.
- Reason: On a tree there is exactly one path, so Dijkstra on the MST alone would be pointless. The comparison shows that a cheapest *network* ≠ cheapest *route*.
- Impact: SPEC §6.2–6.3; INTERFACES §10 `compare_routes`.

## D-003 — Node roles and delivery type
- Date: 2026-12-12 | Status: Accepted | Source: user
- Decision: Hardware **Suppliers** are the sources. Destinations are hardware **Branches** (restock) or **Project sites**, chosen with a delivery-type selector. **Depots** are transit hubs.
- Reason: Gives every node type a role and makes the route feature meaningful.
- Impact: SPEC §3, §6.3; GUI route panel.

## D-004 — Edge weight = fuel-based ₱ per ton, real distances
- Date: 2026-12-12 | Status: Accepted (weight formula refined by D-052: per truck type, adds crew ₱/km and corridor fees; real distances stand) | Source: user
- Decision: weight = distance_km × (diesel ₱/L ÷ km/L + other ₱/km) ÷ payload tons. Distances are real road km (Google Maps).
- Reason: Realistic and explainable; fuel price is a live lever.
- Impact: SPEC §5; `cost_model.py`; `edges.csv` has a `verified` column.

## D-005 — Road-only network, no ports/sea legs
- Date: 2026-12-12 | Status: Accepted | Source: lead (user agreed "settle as suggested")
- Decision: All 15 nodes are on mainland Mindanao; every corridor is a road.
- Reason: One cost formula, simpler data.
- Impact: SPEC §4, §10.

## D-006 — 15 nodes, 22 corridors, invented facility names
- Date: 2026-12-12 | Status: Accepted | Source: user
- Decision: Node and corridor list as in SPEC §3–4. Facility names are invented (e.g. "Davao Main Supply"), not real store chains.
- Reason: Readable map with >20 edges. Stock data is invented, so real business names would be misleading.
- Impact: `data/nodes.csv`, `data/edges.csv`.

## D-007 — Undirected graph
- Date: 2026-12-12 | Status: Accepted | Source: user
- Decision: Corridors are two-way and symmetric.
- Reason: Kruskal requires an undirected graph; roads run both ways.
- Impact: `graph.py`.

## D-008 — Python + Tkinter Canvas, standard library only
- Date: 2026-12-12 | Status: Superseded by D-028 (front-end part only; `src/` stays standard-library only, see D-035) | Source: user
- Decision: Tkinter for the window, controls and hand-drawn Canvas map. No matplotlib, no external packages.
- Reason: Ships with Python, works offline for the live demo, and every drawing line is explainable.
- Impact: All GUI files; `check_restrictions.py`.

## D-009 — Kruskal with own union-find; Dijkstra with own min-heap
- Date: 2026-12-12 | Status: Accepted | Source: user
- Decision: MST via Kruskal + hand-built union-find (path compression, union by rank). Dijkstra uses a hand-built binary min-heap, not `heapq` or `queue`.
- Reason: Course restriction; easiest to explain.
- Impact: `union_find.py`, `kruskal.py`, `min_heap.py`, `dijkstra.py`.

## D-010 — Hash table design
- Date: 2026-12-12 | Status: Accepted | Source: user
- Decision: Own polynomial rolling hash (base 31), prime capacity, separate chaining with own linked list, resize above load factor 0.75. Keys ignore case and extra spaces. Fields: type, city/province, materials, stock capacity. The table also maps name → graph index, so every user-entered name passes through it. No operating-hours field.
- Reason: Course requirement + integration with the other features.
- Impact: `hash_table.py`, `network.py`, GUI lookup.

## D-011 — Map layout by latitude/longitude with type styling
- Date: 2026-12-12 | Status: Superseded by D-029 | Source: user
- Decision: Nodes are placed by projected lat/lon. Colours/shapes by type; MST, route and contracted route have distinct styles (SPEC §8).
- Reason: The map looks like Mindanao, which is clear in a demo.
- Impact: `canvas_view.py`.

## D-012 — Built-in `sorted()` for Kruskal edge ordering
- Date: 2026-12-12 | Status: Superseded by D-023 | Source: lead
- Decision: Use `sorted()` with a key to order edges. Sorting is not one of the restricted categories. **Confirm with instructor**; fallback is a hand-written merge sort in `kruskal.py`.
- Reason: Saves time; low risk.
- Impact: `kruskal.py`.

## D-013 — Data in files
- Date: 2026-12-12 | Status: Accepted | Source: user
- Decision: `data/nodes.csv`, `data/edges.csv`, `data/config.json`, loaded at start-up.
- Reason: Data is easy to fix and show without touching code.
- Impact: `data_loader.py`.

## D-014 — Interactive extras: cheapest-supplier finder, diesel-price recompute
- Date: 2026-12-12 | Status: Accepted | Source: user ("settle as suggested")
- Decision: (a) Cheapest supplier finder for a chosen destination. (b) Diesel price field that recomputes all weights, MST and current route.
- Reason: Strong demo moments; small code cost.
- Impact: `routing.py`, `network.py`, `gui.py`.

## D-015 — Stretch features added in the build plan
- Date: 2026-12-12 | Status: Superseded by D-026 | Source: lead
- Decision: (a) Kruskal step-through (Next/Play). (b) Order quantity (tons) → order total ₱. (c) Hash-table bucket view showing chains. Built in Phase 3 only, after the core passes the gate.
- Reason: Makes the algorithms visible during the defense. Safe to drop.
- Impact: `gui.py`, `canvas_view.py`.

## D-016 — Cost parameter defaults are placeholders
- Date: 2026-12-12 | Status: Superseded by D-042 | Source: lead
- Decision: Defaults: km/L 3.5, other ₱/km 25.0, payload 15 t; diesel price placeholder. All are estimates to verify before the demo.
- Reason: Unblocks development; the user owns the final numbers.
- Impact: `data/config.json`.

## D-017 — Team setup and demo platform
- Date: 2026-12-12 | Status: Superseded by D-028 (demo-platform part) and D-037 (dev-gui → dev-ui); rest of the team setup stands | Source: user
- Decision: Solo student. Built with Claude Code: Lead + project-manager + dev-core + dev-algorithms + dev-gui. Live demo runs offline on the user's laptop (`python main.py`), with a screen recording as backup.
- Reason: Fast prototyping with clear file ownership.
- Impact: `CLAUDE.md`, `.claude/agents/*`.

## D-018 — Keep Tkinter for the course, make the core web-ready
- Date: 2026-12-12 | Status: Accepted | Source: user
- Decision: Build the Tkinter app for the course. Design the core so a Flask/FastAPI web version can reuse it later: (a) diesel-price changes create a new network via `Network.reweighted(config)` instead of mutating shared state; (b) add `src/serializers.py` to turn results into JSON-ready data; (c) only `data_loader.py` reads files; (d) no `tkinter` imports outside the GUI files.
- Reason: Tkinter is the safer bet for the deadline and live demo; these rules make a later web port a front-end rewrite only.
- Impact: INTERFACES §4 (`Graph.copy`), §5 (`reweighted` replaces `recompute_weights`), new §5a; SPEC §5, §7, §11; CLAUDE.md §6; tasks C9, G10.

## D-019 — Git repo and VS Code workflow
- Date: 2026-12-12 | Status: Accepted | Source: user
- Decision: The Lead initialises a git repo, commits the kit, optionally creates a **private** GitHub repo only with the user's yes, and opens the project in VS Code. Work continues in VS Code (Claude Code in its terminal via `claude --continue`, or the Claude Code extension). The Lead commits after every passing gate and tags phase milestones.
- Reason: Rollback safety and a comfortable editor for reviewing and explaining code.
- Impact: CLAUDE.md §5; `.gitignore`; `.vscode/*`; task S3.

## D-020 — Workspace repo, push policy and interpreter
- Date: 2026-12-12 | Status: Accepted | Source: user
- Decision: The workspace is the existing git repo `ProVision 2.0`, which already has GitHub remote `origin` = `feevolinto/ProVision-2.0`; the user said yes to pushing after each passing gate. On this machine the interpreter is `python3` (Python 3.14; `python` is not on PATH), so gate commands run with `python3`. `tests/__init__.py` exists (Lead-created) so unittest discovery with `-t .` works.
- Reason: Records the actual environment so the gate commands and push step are unambiguous. Refines D-019 (no new GitHub repo is created).
- Impact: SPEC §12; TASKS S3; CLAUDE.md §4.4/§5.1 commands (Lead-owned) should read `python3`.

## D-021 — Hash table clustering with base 31 and capacity 31
- Date: 2026-12-12 | Status: Superseded by D-022 | Source: agent
- Decision (proposed, needs the user's yes): Keep default capacity 31 but change the polynomial hash base from 31 to 37 (or another prime base that is not equal to the capacity), and make `HashTable` never pick a capacity equal to the base when it resizes.
- Reason: dev-gui found that with the D-010 / INTERFACES §3 hash (polynomial base 31, reduced mod capacity each step) and default capacity 31, base ≡ 0 (mod capacity), so only the last character of the normalized name decides the bucket. On real data the 15 names fall into only 6 buckets (chain lengths 5, 4, 3, 1, 1, 1). This would show heavy clustering in the bucket-view demo and is hard to defend as a good hash design.
- Impact: INTERFACES §3 (`hash_key` comment), SPEC §6.5, `src/hash_table.py`, `tests/test_hash_table.py`, bucket-view demo (D-015c, task G9). Refines D-010 (base value only) if accepted. No dispatch until the user answers.

## D-022 — Hash base 37; capacity never equal to the base
- Date: 2026-12-12 | Status: Accepted | Source: user ("go as recommended")
- Decision: Supersedes D-021 (accepts its proposal). The polynomial rolling hash in `HashTable.hash_key` uses base **37** (was 31). Default capacity stays 31. Whenever `HashTable` picks a capacity (constructor rounding or resize to the next prime ≥ 2×capacity), if that prime equals the base (37) it takes the next prime instead. Refines D-010 (base value only; everything else in D-010 stands).
- Reason: With base 31 and capacity 31, base ≡ 0 (mod capacity), so only the last character decided the bucket (15 real names → 6 buckets, chains 5/4/3/1/1/1). A base that is not a multiple of the capacity uses every character.
- Impact: INTERFACES §3; SPEC §6.5; `src/hash_table.py`, `tests/test_hash_table.py` (task C10); bucket view G9.

## D-023 — Built-in `sorted()` allowed for Kruskal
- Date: 2026-12-12 | Status: Accepted | Source: user ("yes allowed" — instructor confirmed)
- Decision: Supersedes D-012. Kruskal orders edges with built-in `sorted()` (key = weight, tie-break (u, v)). No hand-written merge sort is needed.
- Reason: The instructor allows it; sorting is not a restricted category.
- Impact: INTERFACES §7 note; `src/kruskal.py` (no change, already uses `sorted()`); task U4 closed.

## D-024 — City names are also lookup keys
- Date: 2026-12-12 | Status: Accepted | Source: user ("yes", to U5)
- Decision: City names (e.g. "Davao", "Cagayan de Oro") also work as lookup keys. In `build_network`, after all 15 facility names are `put` into `Network.lookup`, each node's `city` (as written in `nodes.csv`) is also `put` into the **same** `HashTable`, pointing to the **same** `NodeInfo`. If a city ends in " City" (e.g. "Davao City"), the short form without " City" ("Davao") is also added. A city key is only added if the table does not already contain it (`contains`), so a facility name always wins over a city, and the first node with a given city wins. `network.find` therefore works for both, and `lookup.locate(query)` reports the bucket/position of the key that was actually typed (for a city, the city entry's bucket).
- Reason: Users naturally search by city; reusing the same table keeps one lookup path and gives the bucket view more keys, so collisions are easier to show.
- Impact: INTERFACES §5 (`Network.lookup` comment), §5a note; SPEC §6.5; `src/network.py`, `tests/test_network.py` (task C11); `src/gui.py` lookup result (task G11); `lookup.size()`/`keys()`/`bucket_lengths()` now include city keys (real data: 15 facility + 15 city + 4 short-form = 34 keys, so the table resizes from 31 to 67). Refines D-010 ("maps name → graph index").

## D-025 — Cost parameters stay strictly positive
- Date: 2026-12-12 | Status: Superseded by D-042 (rule now applies to each of the three split rates) | Source: user ("no", to U6)
- Decision: `cost_per_ton` keeps raising `ValueError` on any non-positive input, including `other_cost_php_per_km = 0`. No code change.
- Reason: A real truck always has non-fuel costs; rejecting 0 keeps validation simple and catches typos.
- Impact: none (confirms INTERFACES §2 as is); task U6 closed.

## D-026 — Stretch features D-015 built
- Date: 2026-12-12 | Status: Superseded by D-036 (part (a), step-through format only; (b) and (c) stand) | Source: user ("start phase 3")
- Decision: Supersedes D-015 (accepts it as built). The Phase 3 stretch features are in the app: (a) Kruskal step-through with Step / Play / Reset in the Contracted tab (G8); (b) order quantity (tons) → order total ₱, which was already core per SPEC §6.3 (G4 + A6 `order_total`); (c) hash bucket view via "Show hash buckets" in the Lookup tab (G9). Phase 3 gate passed: 166 tests OK, `check_restrictions` OK, `python3 main.py --selftest` exit 0 on real data and with `--fixtures`.
- Reason: The user started Phase 3 after the core passed the Phase 2 gate, as D-015 required.
- Impact: SPEC §6.2, §6.5; `src/gui.py`, `src/canvas_view.py`; tasks G8, G9 done.

## D-027 — City keys are added after edges are resolved
- Date: 2026-12-12 | Status: Accepted | Source: agent
- Decision: Refines D-024. In `build_network` (`src/network.py`) the city keys are `put` into `Network.lookup` only **after** every edge has been resolved and the connectivity check has passed (`add_city_keys(lookup, nodes)` is the last step before `Network(...)` is returned). So `edges.csv` still accepts facility names only (INTERFACES §1); a city name in `edges.csv` raises `DataError` "unknown node". Also recorded: `pick_capacity` skips 37 by taking the next prime after it, so a requested capacity whose next prime is 37 gets 41 (e.g. `HashTable(32)` → capacity 41).
- Reason: Keeps the data-file contract strict and unambiguous (one name per node in the data), while users can still search by city in the app.
- Impact: SPEC §6.5 (note only); no INTERFACES signature change (§1 already says facility names only); no code change (C11 already implements this order).

## D-028 — Front end is a Streamlit multipage web dashboard (ProVision 2.0 pivot)
- Date: 2026-12-12 | Status: Accepted | Source: user (docs/PIVOT_PROMPT.md, Step V0.2)
- Decision: "Front end is a Streamlit multipage web dashboard. Tkinter is dropped entirely." Supersedes the front-end part of D-008 (`src/` stays standard-library only, D-035) and the demo-platform part of D-017 (see D-031 for hosting). D-014 (cheapest-supplier finder, diesel recompute) and D-018 still hold: `Network.reweighted`, `src/serializers.py` and "only `data_loader.py` reads files" are now live and used by the UI; D-018(d) "no tkinter outside GUI files" becomes moot because Tkinter is removed. Work happens on branch `pivot/streamlit`; the Tkinter version is preserved at tag `tkinter-final`.
- Reason: A web dashboard with a real map is clearer for the demo and shareable by link; the D-018 web-ready core was built for exactly this port.
- Impact: SPEC §1, §2, §6, §7, §8, §10, §11, §12; INTERFACES §11 (replaced); new files `streamlit_app.py`, `app_pages/*.py`, `ui/*.py`; `main.py` becomes CLI-only (`--selftest`); tasks UI1–UI9.

## D-029 — Map is Leaflet via folium + streamlit-folium, online tiles
- Date: 2026-12-12 | Status: Superseded by D-045 (tile provider only; folium/streamlit-folium, online tiles, no offline fallback stand) | Source: user (docs/PIVOT_PROMPT.md, Step V0.2)
- Decision: "The map is Leaflet via folium + streamlit-folium, with online tiles (CartoDB Positron as default, OpenStreetMap as an option). Internet is available at the venue, so no offline fallback." Supersedes D-011. Nodes are still placed by their real lat/lon and styled by type; MST, route and contracted-only route keep distinct styles (SPEC §8).
- Reason: A real basemap of Mindanao is far more readable than a projected canvas.
- Impact: SPEC §2, §6.1, §8; INTERFACES §11 (`ui/map_view.py`); task UI3. Tiles are loaded by the browser, not by Python (no Python network calls, D-035).

## D-030 — Corridors drawn along real road shapes (drawing only)
- Date: 2026-12-12 | Status: Accepted | Source: user (docs/PIVOT_PROMPT.md, Step V0.2)
- Decision: "Corridors are drawn along real road shapes. Shapes are fetched ONCE by a data-prep tool (tools/fetch_road_geometry.py) from the public OSRM demo server and saved to data/corridor_shapes.geojson. The shapes are for drawing only: costs still use the verified distances in edges.csv, and the MST and every route are still computed by our own Kruskal and Dijkstra. The app never calls a routing service at runtime. If the shapes file is missing, the app falls back to straight lines." `edges.csv` gains an optional `via` column (waypoints) used only by the fetch tool.
- Reason: Realistic map lines without giving up the course rule that our own algorithms compute every result.
- Impact: INTERFACES §1 (`CorridorShape`, `load_corridor_shapes`, `via`), §4 (`Edge.edge_id`), §5 (`Network.shape_of`), §5a (`edge_to_json` + `edge_id`, `shape`); SPEC §4, §6.8, §7; `tools/fetch_road_geometry.py`, `data/corridor_shapes.geojson`, `tests/test_corridor_shapes.py` (dev-core); tasks R1, R2, R4.

## D-031 — Hosting: local graded demo + Streamlit Community Cloud
- Date: 2026-12-12 | Status: Accepted | Source: user (docs/PIVOT_PROMPT.md, Step V0.2)
- Decision: "The graded demo runs locally (streamlit run streamlit_app.py). The app is also deployed to Streamlit Community Cloud from the public GitHub repo for a shareable link. Because the repo is public: no secrets, no real business names, invented stock data only." The user deploys (Claude Code cannot sign in). Refines D-019/D-020: the deploy source is a **public** repo (D-019 mentioned a private one).
- Reason: Local run is safest for grading; a public link is useful for sharing.
- Impact: SPEC §10, §12, §13; `.streamlit/config.toml`, `.gitignore` (`.streamlit/secrets.toml`), `requirements.txt` (Lead); README deploy steps (V3); Needs-the-user U10, U11.

## D-032 — Dashboard pages and Overview KPIs
- Date: 2026-12-12 | Status: Superseded by D-040 (pages removed; KPIs kept as the top stat strip) | Source: user (docs/PIVOT_PROMPT.md, Step V0.2)
- Decision: "Dashboard pages: Overview · Network Map · Contracted Network · Route Planner · Node Lookup · Settings. Overview KPIs: number of nodes, number of corridors, cost of all corridors (sum of ₱/ton), contracted network cost, savings (₱ and %), average ₱/ton per corridor, contracted network km, current diesel price." KPIs come from new `src/metrics.py` `compute_kpis` (dev-algorithms); diesel price is read from `network.config`.
- Reason: One page per algorithm/feature keeps the demo flow simple; KPIs give the "why it matters" numbers up front.
- Impact: SPEC §6.0; INTERFACES §13 (new); tasks R3, UI4–UI9.

## D-033 — Click a node → hash lookup → "Route from/to here"
- Date: 2026-12-12 | Status: Superseded by D-044 | Source: user (docs/PIVOT_PROMPT.md, Step V0.2)
- Decision: "Clicking a node on the map opens its details through the hash table lookup, with buttons 'Route from here' (suppliers) and 'Route to here' (branches and project sites) that open the Route Planner pre-filled." The clicked marker's tooltip (exact facility name) is resolved with `network.find()`.
- Reason: Ties the hash table to the map and the router in one gesture.
- Impact: SPEC §6.1, §6.5; INTERFACES §11 (`ui/state.py` `set_selected_node`, `set_route_prefill`); task UI5, UI7.

## D-034 — Branding: ProVision 2.0
- Date: 2026-12-12 | Status: Superseded by D-040 (palette only; name, subtitle and text-only logo stand) | Source: user (docs/PIVOT_PROMPT.md, Step V0.2)
- Decision: "Display name 'ProVision 2.0', subtitle 'Mindanao Construction Supply Network Mapping System'. Palette: steel blue #1F4E79 (primary lines, headers), safety orange #F28C28 (accent, routes, buttons), light steel #EEF3F8 (panels), text #1B2A3A. Text-only logo. The repo name does not change."
- Reason: Consistent, professional look tied to the construction theme.
- Impact: SPEC §8; `ui/theme.py`, `.streamlit/config.toml`; task UI2. The SPEC §9 header template is unchanged.

## D-035 — Restriction rules split by layer
- Date: 2026-12-12 | Status: Accepted | Source: user (docs/PIVOT_PROMPT.md, Step V0.2)
- Decision: "Restriction rules are split by layer. src/ and main.py: standard library only, as before. UI layer (streamlit_app.py, app_pages/, ui/): may also use streamlit, folium, streamlit_folium, branca, pandas; may NOT use any graph, hashing, shortest-path, MST or routing library, and may NOT make network calls. tools/: data-prep scripts, may use urllib; never imported by the app. Confirm UI libraries with the instructor (new 'Needs the user' item)."
- Reason: Keeps the graded core (graph, hash table, union-find, heap, Kruskal, Dijkstra) hand-built while allowing a modern UI.
- Course-rule check: this changes CLAUDE.md §2 rule 1 ("standard library only, no pip install"), which the Lead rewrites in V0.3 by the user's instruction. The course's core restriction (no built-in graph/hash/shortest-path/MST) is unchanged and still enforced. Third-party UI libraries depend on instructor approval (U8); compliant fallback if refused: the stdlib Tkinter version at tag `tkinter-final`.
- Impact: SPEC §2, §14; CLAUDE.md §2 and `scripts/check_restrictions.py` layers (Lead, V0.3); `requirements.txt` (Lead); U8.

## D-036 — Kruskal step-through becomes a slider
- Date: 2026-12-12 | Status: Superseded by D-044 (slider kept, moved into the "Network plan" expander) | Source: user (docs/PIVOT_PROMPT.md, Step V0.2)
- Decision: "The Kruskal step-through becomes a slider (plus Play) on the Contracted Network page that redraws the map with the corridors accepted so far and the current corridor marked accepted or rejected." Supersedes the step-through format of D-015a as built in D-026(a) (Step / Play / Reset buttons). Uses the existing `MSTResult.steps`; no algorithm change.
- Reason: A slider is the natural Streamlit control and lets the presenter jump to any step.
- Impact: SPEC §6.2; INTERFACES §11 (`add_corridors` styles `kruskal_current_ok` / `kruskal_current_rejected`); task UI6.

## D-037 — dev-gui retired, replaced by dev-ui
- Date: 2026-12-12 | Status: Accepted | Source: user (docs/PIVOT_PROMPT.md, Step V0.2)
- Decision: "dev-gui is retired and replaced by dev-ui (Streamlit). Tkinter files are deleted on the pivot branch; they remain recoverable from the tkinter-final tag." dev-ui owns `streamlit_app.py`, `app_pages/*.py`, `ui/*.py`, `main.py`, `tests/test_ui_logic.py`, `tests/test_app_pages.py`. dev-core also owns `tools/fetch_road_geometry.py`, `data/corridor_shapes.geojson`, `tests/test_corridor_shapes.py`; dev-algorithms also owns `src/metrics.py`, `tests/test_metrics.py`. Supersedes the dev-gui part of D-017.
- Reason: The new front end needs a Streamlit-focused agent; deleted files stay recoverable.
- Impact: CLAUDE.md §3, `.claude/agents/dev-ui.md` (new), `dev-gui.md` (deleted), `dev-core.md`, `dev-algorithms.md` (Lead, V0.3); SPEC §15; TASKS (G-tasks retired, UI1–UI9 added). Deleted by UI1: `src/gui.py`, `src/canvas_view.py`, `src/gui_fixtures.py`, `tests/test_gui_logic.py`.

## D-038 — Tkinter documentation removed from the working docs
- Date: 2026-12-12 | Status: Accepted | Source: user ("remove the tkinter documentation")
- Decision: "Remove the tkinter documentation." Tkinter-only sections, rows and text are deleted from `docs/SPEC.md`, `docs/INTERFACES.md`, `docs/TASKS.md` and `docs/DEMO_SCRIPT.md`. TASKS keeps one line: "Tkinter front end (dev-gui, G1–G11) retired by D-028/D-037; recoverable from git tag tkinter-final." Finished core tasks (C*, A*, P*) stay. DEMO_SCRIPT keeps the core file notes, instructor Q&A and checklist; its demo flow becomes a placeholder for P2. This log is **not** edited: D-008, D-011, D-015, D-017, D-026 and the other Tkinter-era entries stay for traceability (append-only rule). `docs/PIVOT_PROMPT.md` is unchanged.
- Reason: Tkinter is dropped (D-028, D-037); old Tkinter text in the working docs would confuse the developers and the demo.
- Impact: SPEC §6.2, §6.7, §7, §12, §14, §15; INTERFACES §5a notes, §11 header; TASKS (G1–G11 rows, Phase 2/3 Tkinter notes, UI1 wording); DEMO_SCRIPT §1, §2 (main.py, serializers, kruskal notes; gui/canvas_view/gui_fixtures notes deleted), §4. No code change.

## D-039 — User answers: UI libraries allowed, public repo, course title, edge_to_json signature
- Date: 2026-12-12 | Status: Accepted | Source: user ("CMSC 122", "it is allowed", "okay")
- Decision: (a) U8: the instructor allows `streamlit`, `folium`, `streamlit-folium`, `branca`, `pandas` in the UI layer, so D-035 is no longer conditional and the Tkinter fallback is not needed. (b) U11: the repo `feevolinto/ProVision-2.0` is already public and the user is fine with it (confirms D-031 over D-019's "private"). (c) Accepts the D-030 signature `edge_to_json(graph, edge, network: Network | None = None)`. (d) U12: the course title is "CMSC 122"; footer text on every page is `CMSC 122 · Feevol Into`.
- Reason: Closes the open "Needs the user" items U8, U11, U12 so V1 can proceed.
- Impact: SPEC §6.0, §8, §13, §14; INTERFACES §5a (`edge_to_json` line); TASKS U8/U11/U12 done, R2 and UI2 acceptance; task UI2 (dev-ui) footer text.

## D-040 — ProVision 2.0 becomes one page (single-page planner)
- Date: 2026-12-12 | Status: Accepted (tile mention "CartoDB Positron only" superseded by D-045; Plan-panel cost-rates contents superseded by D-050/D-053) | Source: user (docs/UI_SINGLE_PAGE_PROMPT.md, Step 1)
- Decision: "ProVision 2.0 becomes ONE page: a slim top bar, a big map, a 'Plan a delivery' panel under the map (supplier, optional depot stop, destination, load, cost rates), a 'Generate plan' button, and results below. Supersedes the multipage layout, the 5-step tab stepper and the sidebar 'Cost conditions' (sidebar removed). The green 'workspace' visual style stays." Supersedes D-032 (pages; the KPIs become the top stat strip: hubs · corridors · contracted ₱/ton + savings % · diesel · km verified) and the palette part of D-034 (steel blue/orange → green workspace palette of SPEC §8; name "ProVision 2.0", subtitle and text-only brand stay). Footer `CMSC 122 · Feevol Into` (D-039) stays. The Settings page goes away: rates live in the Plan panel; the OpenStreetMap tile option is no longer exposed (CartoDB Positron only; D-029 otherwise stands). No `UI_REDESIGN_PROMPT.md` or `docs/design/ui-reference.png` exists in this project; the style is taken from the prompt's §3.3 text.
- Reason: One screen with the map always visible is simpler to demo and fits a laptop (1366×768).
- Impact: SPEC §1, §2, §6, §7, §8, §11; INTERFACES §11 (replaced); delete `app_pages/*`; new `ui/plan_panel.py`, `ui/results.py`, `ui/network_plan.py`, `ui/under_the_hood.py`; tasks SP4–SP10; UI1–UI9 retired (tag `provision-2.0-beta`). Branch `ui/single-page`.

## D-041 — Optional "Via depot" stop
- Date: 2026-12-12 | Status: Accepted | Source: user (docs/UI_SINGLE_PAGE_PROMPT.md, Step 1)
- Decision: "A delivery may stop at a depot ('Via depot', optional). The route is the cheapest path supplier → depot plus the cheapest path depot → destination, both by our own Dijkstra." New `route_via` / `compare_routes_via` in `src/routing.py`; `via=None` behaves like `compare_routes`. The contracted-only comparison also goes through the depot. The cheaper-supplier tip with a depot ranks suppliers by cost to the depot (`cheapest_supplier(graph, via, ...)`), since the depot → destination half is the same for every supplier.
- Reason: Depots (D-003) get a real role in a delivery.
- Course-rule check: OK — both halves use the hand-built Dijkstra. Refines SPEC §10 "multi-stop routing" (still out of scope beyond one optional depot).
- Impact: INTERFACES §10; SPEC §6.3, §10; task SP3.

## D-042 — Trip-based order cost breakdown; other ₱/km split into three rates; truck types
- Date: 2026-12-12 | Status: Superseded by D-050 (flat driver/tolls/maintenance ₱/km rates, truck_types/default_truck in config.json) and D-051/D-052 (crew per day, per-truck weight); trips = ceil(tons ÷ payload) stands | Source: user (docs/UI_SINGLE_PAGE_PROMPT.md, Step 1)
- Decision: "Order cost is shown as a breakdown, not just ₱/ton. Rates: diesel ₱/L, truck type (sets km/L and payload tons), driver & helper ₱/km, tolls & fees ₱/km, maintenance ₱/km. Order cost is trip-based: trips = ceil(tons ÷ payload); fuel = trips × km ÷ km/L × diesel; each other cost = trips × km × its rate. The corridor weight used by Kruskal and Dijkstra stays ₱/ton (D-004), where other ₱/km = the sum of the three rates." Supersedes D-016 (defaults: `config.json` replaces `other_cost_php_per_km` with `driver_php_per_km` 12, `tolls_fees_php_per_km` 5, `maintenance_php_per_km` 8; adds `truck_types` 6-wheeler 8 t/5.0 km/L, 10-wheeler 15 t/3.5 km/L, Trailer 25 t/2.5 km/L and `default_truck` "10-wheeler"; all placeholders) and D-025 (validation now applies to each of the three rates: each must be > 0 — ask the user, see TASKS U13). D-004 is unchanged: with the defaults, every ₱/ton weight and the MST total are identical to before. D-014(b) still holds, but a diesel/rate change now applies when the user presses Generate plan.
- Reason: A ₱ breakdown per trip is what a dispatcher actually reads; ₱/ton stays the graph weight so Kruskal/Dijkstra do not change.
- Impact: INTERFACES §1, §2, §5, §5a; SPEC §5, §6.3; `data/config.json`, `src/data_loader.py`, `src/cost_model.py`, `src/network.py`, `src/serializers.py` + tests; tasks SP1, SP2.

## D-043 — Results only after "Generate plan"
- Date: 2026-12-12 | Status: Accepted (results contents refined by D-050–D-053) | Source: user (docs/UI_SINGLE_PAGE_PROMPT.md, Step 1)
- Decision: "Results appear only after 'Generate plan': cost summary, cost breakdown, route legs table, comparison with the contracted-corridors-only route, a cheaper-supplier tip, and CSV downloads." Before the first Generate the results area shows an empty-state card; defaults (Davao supplier → Butuan branch, 20 t) are pre-filled so one click gives a result.
- Reason: Rate edits should not redraw everything on each keystroke; one explicit action is easier to demo.
- Impact: SPEC §6.3–6.4; INTERFACES §11; tasks SP6, SP7.

## D-044 — Contracted network as a layer + "Network plan"; hash lookup three ways
- Date: 2026-12-12 | Status: Accepted | Source: user (docs/UI_SINGLE_PAGE_PROMPT.md, Step 1)
- Decision: "The contracted network (MST) is a map layer ('Contracted network') and a 'Network plan' section with the Kruskal slider. Node lookup happens three ways, all through the hash table: the top-bar search, map popups, and the 'Under the hood' section (bucket view)." Supersedes D-036 (the slider + Play moves from the Contracted Network page into the "Network plan" expander, with a compact map) and D-033 (clicking a marker now fills the matching Plan-panel field — supplier → From, depot → Via, branch/project site → To with delivery type — instead of "Route from/to here" buttons; popups are built from the hash lookup).
- Reason: Keeps all three graded structures visible on one page without separate pages.
- Impact: SPEC §6.1, §6.2, §6.5; INTERFACES §11; tasks SP4, SP5, SP8, SP9.

## D-045 — Map tiles: OpenStreetMap, softened with CSS
- Date: 2026-12-13 | Status: Accepted | Source: user
- Decision: "Map tiles: OpenStreetMap (standard tiles, attribution © OpenStreetMap contributors), softened with a light CSS filter. CartoDB Positron dropped because its tiles now require an API key." Supersedes the tile part of D-029 (CartoDB Positron default) and the "CartoDB Positron only" mention in D-040 / `docs/UI_SINGLE_PAGE_PROMPT.md` §3.3. Everything else in D-029 (Leaflet via folium + streamlit-folium, online tiles, no offline fallback) and D-040 stands. The filter is CSS on the tile pane only (markers and corridors keep their palette colours); the attribution must stay visible.
- Reason: The Lead confirmed CartoDB tiles now return an "API KEY REQUIRED" watermark; the project has no secrets (D-031), so a keyless tile source is needed. OSM standard tiles are free with attribution.
- Course-rule check: OK — tiles are still loaded by the browser, no Python network calls, no API key (D-031, D-035).
- Impact: SPEC §7 (map), §8 (visual style); INTERFACES §11 (`build_map` tiles note); task SP11 (dev-ui, `ui/map_view.py`, `ui/theme.py`); DEMO_SCRIPT checklist.

## D-046 — "Clear route" button removes the generated plan
- Date: 2026-12-13 | Status: Accepted | Source: user ("create a feature to remove the first generated path")
- Decision: "Create a feature to remove the first generated path." Interpreted by the Lead as: after Generate plan, a **Clear route** button removes the generated plan. It deletes the stored plan from `st.session_state`, so the route lines leave the map (the layer switches to *All corridors*; *My route* with no plan draws no route lines) and the results section goes back to the D-043 empty-state card. Plan inputs (supplier, via, destination, load, truck, rates) are kept, so the user can adjust and press Generate plan again. The button is shown only while a plan exists. Only one route is kept at a time (no multi-route history). Refines D-043.
- Reason: Lets the user reset the map and results without reloading the page or losing their inputs.
- Course-rule check: OK — UI-only; no algorithm or data structure change.
- Impact: SPEC §6.1, §6.3, §6.4; INTERFACES §11 behaviour summary; task SP12 (dev-ui, `ui/plan_panel.py`, `ui/state.py`, `ui/results.py`, `ui/map_view.py`, `tests/test_app_pages.py`). Open point for the user: confirm the interpretation (vs. e.g. keeping several routes and removing only the first).

## D-047 — Top-bar search becomes a type-ahead hub dropdown
- Date: 2026-12-13 | Status: Accepted | Source: user ("for the search bar, drop a list of possible hubs they can search for")
- Decision: "For the search bar, drop a list of possible hubs they can search for." The top-bar search becomes a type-ahead dropdown listing all 15 hubs by facility name, labelled by type (e.g. "Davao Main Supply · Supplier"), ordered by type then name. It still accepts free text, so case/space-insensitive and city-name lookups ("  davao MAIN supply ", "davao") keep working. Whatever is chosen or typed is resolved through `network.find()` (hash table) and still shows the bucket/position toast from `lookup.locate(query)`; a miss still shows "No hub named …". The type label is display-only and is stripped before lookup (the key passed to `find` is the facility name or the typed text). The option list is built from `network.nodes` (no extra data structure; it is display only, not a lookup). Refines the search part of D-044 (lookup still three ways, all through the hash table).
- Reason: Users do not know the hub names; a list makes search discoverable while keeping the graded hash lookup as the resolver.
- Course-rule check: OK — the dropdown only shows names; every lookup still goes through the hand-built `HashTable` via `network.find()`. No dict/library lookup replaces it.
- Impact: SPEC §6.0, §6.5; INTERFACES §11 behaviour summary; task SP13 (dev-ui, `ui/theme.py` top bar / search helper, `tests/test_app_pages.py`, `tests/test_ui_logic.py`).

## D-048 — 2D/3D map toggle (pydeck 3D view)
- Date: 2026-12-13 | Status: Superseded by D-057 (pydeck / CARTO implementation part only; the 2D/3D toggle and the 2D default stand) | Source: user ("create the map 3d" → chose "2D/3D toggle")
- Decision: "3D map view: a '3D view' toggle beside the layer selector switches the main map between the existing 2D folium/Leaflet map (default, unchanged) and a 3D pydeck (deck.gl) map." 3D: tilted view (pitch ~45°, rotatable); hubs as `ColumnLayer` columns coloured by type (§8 palette) with height proportional to `stock_capacity_tons`; corridors as `PathLayer` along `network.shape_of(edge)` (MST / dimmed per layer, as in 2D); the generated cheapest route as a raised `ACCENT` (orange) path and the contracted-only route as a dark `INK` path; via depot highlighted; hover tooltips built from the hash lookup (`network.find`); clicking a hub fills the Plan panel like 2D (via `st.pydeck_chart(..., on_select="rerun")`, picked name resolved through `network.find()`); top-bar search focuses / flies the view to the hub. Base map: CARTO Positron vector style `https://basemaps.cartocdn.com/gl/positron-gl-style/style.json` (Lead verified it serves without an API key), loaded by the browser. pydeck ships with Streamlit (0.9.4 installed); `requirements.txt` unchanged except pinning `pydeck` if needed. UI-layer allowed imports gain `pydeck` (CLAUDE.md §2 and `scripts/check_restrictions.py` — Lead updates those). Refines D-029 / D-045: the 2D map and its OSM tiles are unchanged; the Kruskal compact map in "Network plan" stays 2D.
- Reason: The user wants a 3D view of the network for the demo while keeping the proven 2D map as the default.
- Course-rule check: OK with one open point — pydeck is a rendering library only (no graph, hashing, shortest-path, MST or routing); all paths/MST/lookups still come from `src/`; no Python network calls (the style JSON and vector tiles are fetched by the browser); no API key (D-031). The instructor approved a fixed UI-library list (U8, D-039) that does not include `pydeck`, so confirmation is requested (U16). The CARTO vector style is a different endpoint from the raster tiles dropped in D-045; if it ever shows a key watermark, fall back to `map_style=None` (plain background) rather than adding a key.
- Impact: SPEC §6.0, §6.1, §6.5, §6.8, §7, §8, §14; INTERFACES §11 (new `ui/map3d.py` `build_deck`); task SP14 (dev-ui, `ui/map3d.py`, `ui/theme.py`, `ui/state.py`, `streamlit_app.py`, `tests/test_ui_logic.py`, `tests/test_app_pages.py`); Lead: CLAUDE.md §2, `scripts/check_restrictions.py`, `requirements.txt`; user: U16.

## D-049 — 3D hubs as low-poly 3D models (factory, warehouse, depot, backhoe)
- Date: 2026-12-13 | Status: Superseded by D-060 (the pydeck renderer only; the four models, `tools/build_hub_models.py`, static serving, the model-file contract and size by stock capacity stand) | Source: user ("for the hubs and such, instead of like cylinder, make it like 3d warehouses, 3d backhoe for project sites, 3d depots and such")
- Decision: "Instead of like cylinder, make it like 3d warehouses, 3d backhoe for project sites, 3d depots and such." In the 3D view, hubs are drawn as small low-poly 3D models instead of columns: Supplier = factory (sawtooth roof + chimney), Branch = warehouse/hardware store (gable roof, roll-up door), Depot = depot yard (storage silos + shed), Project site = backhoe. The models are ORIGINAL, generated by a stdlib-only data-prep script `tools/build_hub_models.py` (dev-core) into `static/models/{supplier,branch,depot,project_site}.glb` (glTF 2.0 binary), committed to the repo; no third-party models (public repo, licensing). They are served by Streamlit static serving (`.streamlit/config.toml` `[server] enableStaticServing = true`, Lead) at `app/static/models/<type>.glb` and drawn with a pydeck `ScenegraphLayer` (dev-ui). Main body colour = the node-type palette colour (§8) so the legend still applies; size scaled by `stock_capacity_tons` within a modest range (replaces column height ∝ capacity). Picking, tooltips (via `network.find`), click-to-fill and search focus are unchanged. Model-file contract: INTERFACES §11. Refines D-048 (hub layer only; corridors, routes, base map, toggle unchanged).
- Reason: The user wants hubs to read as real facilities in the 3D demo instead of abstract cylinders.
- Course-rule check: OK — `tools/build_hub_models.py` uses the standard library only (`struct`, `json`, `math`, `pathlib`; no `urllib` needed, no third-party 3D libraries) and is never imported by any other layer; `ui/map3d.py` only references the model URLs as strings (no `tools` import, no file reading, no Python network call — the browser fetches the .glb from the app's own static route). No graph/hash/routing code involved. Original geometry, so no licensing issue in the public repo (D-031). pydeck itself is still pending instructor confirmation (U16).
- Impact: SPEC §6.1, §6.8, §7, §8, §14, §15; INTERFACES §11 (hub-layer note + model-file contract); tasks SP15 (dev-core: `tools/build_hub_models.py`, `static/models/*.glb`, `tests/test_hub_models.py`), SP16 (dev-ui: `ui/map3d.py`, `tests/test_ui_logic.py`, `tests/test_app_pages.py`); Lead: `.streamlit/config.toml`, `scripts/check_restrictions.py` (scan `tools/build_hub_models.py`), CLAUDE.md ownership (already lists the dev-core files).
- Implementation note (2026-12-13, PM): as built, the models carry their colours baked in (material "main" `baseColorFactor` = node-type colour) and `ui/map3d.py` passes `get_color` = white `[255, 255, 255, 255]`, so pydeck does not tint them. INTERFACES §11 corrected accordingly (no decision change).

## D-050 — Four rate tables (trucks, crew, tolls & fees, maintenance) in data files
- Date: 2026-12-13 | Status: Accepted | Source: user (docs/RATE_MATRICES_PROMPT.md, Step 1)
- Decision: "Delivery costs come from four rate tables (matrices) stored in data files: 1. Truck matrix (data/trucks.csv): per truck type: payload tons, km per liter, maintenance ₱/km, drivers, helpers. 2. Crew matrix (data/crew_rates.csv): per role (Driver, Helper): daily rate ₱ and meal allowance ₱/day. 3. Tolls & fees matrix (data/corridor_fees.csv): per corridor × truck type: ₱ per trip. 4. Maintenance lives in the truck matrix (₱/km per truck type). Supersedes the flat driver/tolls/maintenance ₱/km rates from the single-page decision. Diesel price stays in config.json. All values are placeholders/estimates (verified=false) until the user checks them." Supersedes D-042 (flat ₱/km rates; `truck_types` / `default_truck` move out of `config.json` into `trucks.csv`; `TruckType.name` becomes `truck_type`; `load_truck_types` / `config_for_truck` are removed). `config.json` keeps `diesel_price_php_per_liter`, adds `average_speed_kph` 40, `driving_hours_per_day` 10, `planning_truck` "10-wheeler". Validation (PM interpretation of the prompt's tests and UI rules): payload, km/L, maintenance, daily rates, speed, hours > 0; meal allowance ≥ 0; drivers whole ≥ 1, helpers whole ≥ 0; corridor fees ≥ 0 (a fee of 0 is needed for the "fees 0 → shortest-km route" test). This makes U13 moot (no flat rates left). Edits in the UI live in session state only; the app never writes to `data/` (Streamlit Cloud does not keep file changes).
- Reason: One flat ₱/km per cost type hides real differences between trucks and corridors; tables are what a dispatcher actually maintains.
- Course-rule check: OK — `src/` stays standard library only; files are read only by `data_loader.py` (D-018); the UI never writes files.
- Impact: SPEC §5, §6.3, §6.4, §6.5, §7; INTERFACES §1, §2, §5, §5a, §11, new §14; `data/trucks.csv`, `data/crew_rates.csv`, `data/corridor_fees.csv`, `data/config.json`; tasks RM1–RM8; Needs-the-user U17–U20 (replace U13/U14).
- Implementation notes (2026-12-13, PM, RI-gate; no decision change): (a) the UI Crew pay tab accepts a meal allowance of 0, following this entry and SPEC §5.1 (meal ≥ 0); (b) **Use this truck** (D-053) and the cheaper-supplier **Use it** re-plan with the rate tables of the last Generate, not with unsaved table edits; (c) `ui/logic.py` builds the "Download rate tables" zip with the standard-library `zipfile`/`io` modules (UI layer; not on the forbidden list).

## D-051 — Crew pay is per day; converted to ₱/km for corridor weights
- Date: 2026-12-13 | Status: Accepted | Source: user (docs/RATE_MATRICES_PROMPT.md, Step 1)
- Decision: "Crew pay is per day, not per km. Trip days = ceil(route km ÷ (average speed × driving hours per day)). For corridor weights (Kruskal/Dijkstra need one number per corridor), crew cost is converted to an equivalent ₱/km = daily crew cost ÷ (average speed × driving hours per day). Defaults: 40 km/h, 10 h/day (config.json)." Daily crew cost = drivers × (driver daily rate + meal) + helpers × (helper daily rate + meal). Supersedes the driver ₱/km part of D-042.
- Reason: Drivers and helpers are paid by the day in practice; the graph still needs one number per corridor.
- Course-rule check: OK — arithmetic only.
- Impact: SPEC §5; INTERFACES §2 (`crew_cost_per_km`, `trip_breakdown`), §14 (`daily_crew_cost`); tasks RM2, RM3.

## D-052 — Corridor weight depends on the truck type; MST uses the planning truck
- Date: 2026-12-13 | Status: Accepted | Source: user (docs/RATE_MATRICES_PROMPT.md, Step 1)
- Decision: "Corridor weight (₱/ton) now depends on the truck type: weight = [km × (diesel ÷ km/L + maintenance ₱/km + crew ₱/km) + toll/fee per trip] ÷ payload tons. Because fees differ by corridor, the cheapest route is no longer always the shortest one. The contracted network (MST) uses the fleet's planning truck (config "planning_truck", default 10-wheeler). Delivery routes use the truck the user picks." Refines D-004 (formula only; distances stay real road km). The contracted-only comparison route (D-002) uses the planning-truck MST corridors, priced with the chosen truck's weights (mapped by `edge_id`). The stat strip and Network plan stay on the planning truck.
- Reason: A per-trip fee makes some corridors expensive regardless of distance; one fixed planning truck keeps the contracted network stable while each order uses its own truck.
- Course-rule check: OK — Kruskal and Dijkstra unchanged (still hand-built); only the weights change. All weights stay > 0 (fuel term > 0), so Dijkstra remains valid.
- Impact: SPEC §5, §6.2, §6.3; INTERFACES §2, §5, new §15; tasks RM3, RM4, RM5, RM8.

## D-053 — "Recommend truck" option in the Plan panel
- Date: 2026-12-13 | Status: Accepted | Source: user (docs/RATE_MATRICES_PROMPT.md, Step 1)
- Decision: "The Plan panel gets a 'Recommend truck' option that prices the same delivery with every truck type and suggests the cheapest one." Sorted by total ₱ (ties: fewer trips first); the cheapest row is tagged "Recommended" with a **Use this truck** button. One truck type per order still (mixed fleets stay out of scope, SPEC §10).
- Reason: The best truck depends on load and route (trips × fees), which the user cannot see at a glance.
- Course-rule check: OK — each option runs our own Dijkstra on a reweighted copy.
- Impact: SPEC §6.3, §6.4; INTERFACES §15 (`recommend_truck`, `TruckOption`); tasks RM5, RM7.

## D-054 — Truck types and corridor fees are looked up through our HashTable
- Date: 2026-12-13 | Status: Accepted | Source: user (docs/RATE_MATRICES_PROMPT.md, Step 1)
- Decision: "Truck types and corridor fees are looked up through our own HashTable (keys: truck name, and the corridor key "A|B" with the two names in sorted order). This is a second real use of hashing in the project." Crew roles also go through a `HashTable`. New `src/rates.py` (`RateTables`, `corridor_key`, `build_rate_tables`) is a data-structure file: no dict/set.
- Reason: Shows hashing in a second real use, with a composite key.
- Course-rule check: OK — hand-built `HashTable` (D-010, D-022); `scripts/check_restrictions.py` must add `src/rates.py` to the no-dict/set file list (Lead).
- Impact: SPEC §5, §6.5, §7, §14; INTERFACES new §14; tasks RM2; Lead: `scripts/check_restrictions.py`.

## D-055 — Intro animation "Mindanao draws itself"
- Date: 2026-12-13 | Status: Accepted | Source: user (docs/INTRO_ANIMATION_PROMPT.md, Step 1)
- Decision: "Add an intro animation shown once per browser session: Mindanao outline draws → hubs appear → corridor lines connect them → "ProVision 2.0" + subtitle → fade into the dashboard. It is a pure SVG + CSS overlay (no JavaScript, no iframe, no time.sleep): the dashboard renders underneath while the intro plays, so the intro also covers the real loading time. The Mindanao outline comes from Natural Earth (public domain), prepared once by a data-prep tool and stored in data/. Respects reduced-motion settings; skippable; replayable from the footer." About 5.5 s; `?intro=off` disables it; session flag `intro_shown`.
- Reason: A polished opening for the demo that also hides the first load time.
- Course-rule check: OK — `tools/build_mindanao_outline.py` is a data-prep tool (stdlib + `urllib`, own Ramer–Douglas–Peucker, never imported by the app); `ui/intro.py` is UI layer (no network calls, no JS); hubs/corridors/MST come from `network` and `kruskal_mst`. Natural Earth is public domain, fine for the public repo (D-031).
- Impact: SPEC §6.0, §6.9 (new), §7, §8, §14, §15; INTERFACES §1 (`load_outline`), §11 (`ui/intro.py`); `data/mindanao_outline.json`; tasks IN1–IN5; Lead: `scripts/check_restrictions.py` (tool + UI file lists).

## D-056 — Code documentation: comment-and-cleanliness pass + code guide
- Date: 2026-12-13 | Status: Accepted | Source: user
- Decision: "create documentation for the code", to meet the rubric criterion "Comments and Cleanliness — Comments are well-written and clearly explains what the section of the code is accomplishing and how." A comment-and-cleanliness pass over every `.py` file with **no behaviour change**, to the comment standard in SPEC §9.1 (header + module docstring; `# SECTION:` blocks that open with 1–3 lines on what the section does; a docstring on every class and function with parameters, return, errors, and for data structures/algorithms the steps and time complexity; inline comments that explain why/how; no commented-out code, no stale comments (removed APIs, Tkinter, the old flat ₱/km rates), no unused imports, consistent names; test files: header, module docstring, a docstring per test class, test names that say what they check). Enforced by the Lead's read-only `scripts/check_comments.py` (391 gaps at the start; must reach 0). Plus `docs/CODE_GUIDE.md`: a reader's guide to the code for the instructor and for the live defence.
- Reason: The rubric grades comments and cleanliness; the user must explain every line live.
- Course-rule check: OK — comments and docstrings only; no imports added; `scripts/check_comments.py` is a Lead script (stdlib `ast`, never imported by `src/` or `ui/`). Removing an unused import must not remove a name another module or test imports from that file (re-export).
- Impact: SPEC §7 (scripts list), §9 (new §9.1); INTERFACES none (no signature changes); new `docs/CODE_GUIDE.md`; tasks CC1–CC5, CC-gate; every `.py` file (each owner edits only its own files); Lead: `scripts/check_comments.py`, gate step added.

## D-057 — Animated 3D map: own drawing component with vendored deck.gl
- Renumbered from D-049 when origin/main was merged (2026-12-13).
- Date: 2026-12-13 | Status: Superseded by D-058 / D-059 ("no street tiles" in point 2, point 6, and the raised route in point 10 only) and D-060 (slim columns in point 7, and the "full-truck rate" label in PM reading (c), only); the light look, the colours and everything else stand | Source: user (design interview)
- Decision: "the 3d view doesnt look good so i want to improve that. use this as inspo https://www.mapbox.com/mapbox-gljs ... i dont want a specific 3d real satelite imagery of mindanao but i like the other animated examples here, synthesize it and see what best fits in the app, considering the theme, purpose of the app, and overall ux". Settled with the user point by point:
  1. **Purpose:** the generated delivery route is the star; the whole network with its contracted (MST) corridors is the resting state.
  2. **Look:** a light map matching the theme: pale sage land, soft shadows, solid columns, saturated orange (`ACCENT`) route with a bright moving pulse. No satellite, no terrain, no street tiles in 3D.
  3. **Keyless and open source** (D-031 stands). No Mapbox GL JS; the Mapbox page is inspiration only.
  4. The **2D folium map is unchanged and still the default**; the 2D/3D toggle stays.
  5. The 3D map is a small custom Streamlit component (`st.components.v2`) with **one commented project JavaScript file that only draws results computed in Python**. It computes no routes, MST or lookups. Kruskal, Dijkstra and hashing stay in `src/`.
  6. **Offline:** deck.gl 9.4.2 (MIT) is vendored in the repo and a Mindanao land outline (Natural Earth, public domain) is stored in `data/`. No network calls at runtime for 3D. `pydeck` is no longer used and is removed.
  7. **Hubs:** slim columns, height from `stock_capacity_tons`, coloured by type. Short city names always shown, full name on hover. When a route is active its hubs' labels go bold and the rest fade.
  8. **Idle:** slow camera drift; stops on hover, drag or click, resumes after about 8 s untouched; stays still while a route is shown.
  9. **Pulses:** faint slow pulses on contracted corridors only, at rest; muted to grey when a route is shown, so only the route pulses.
  10. **Comparison:** cheapest route raised, orange, animated; contracted-only route a still dark line on the ground, when the two differ.
  11. **Generate plan in 3D:** auto-switch to "My route", the camera glides to frame it, the route draws once over about 2 s, then the pulse starts. A ₱/ton counter climbs as it draws and ends on the exact total from Dijkstra. Python supplies the cumulative cost at each hub.
  12. **Hover cards** themed, same information as today (hub: name, type, city, stock capacity; corridor: distance, ₱/ton). A hub click fills the Plan panel as today (through `network.find`), plus a highlight ring and a camera glide.
  13. **Controls on the map:** Reset view, Pause motion, Replay. The All / Contracted / My route selector stays.
  14. **Efficiency:** pause when the tab is hidden or the map is off screen, cap at 30 fps, honour `prefers-reduced-motion`.
  15. Built on branch `ui/map-3d-motion`; the user sees screenshots before any merge to `main`.
- Supersedes: the pydeck / CARTO Positron implementation part of D-048 (`build_deck`, `st.pydeck_chart`, CARTO vector style). The toggle, the 2D default, click-to-fill and search focus from D-048 stand.
- Reason: The pydeck view looked flat and generic, and it depends on an online base map. A purpose-built scene puts the Dijkstra result in focus, matches the app's theme and works offline in the demo.
- Course-rule check: OK with one open point. No rule in CLAUDE.md §2 covers JavaScript; deck.gl is a drawing library with no graph, hashing, shortest-path or MST algorithm in use, and the project file only draws the payload. The instructor has not yet approved deck.gl or a JavaScript file (D-039 covers only the Python UI libraries), so U16 is rewritten to ask. Fallback if refused: the 2D folium map, which meets every requirement alone. The student must be able to explain `ui/map3d.js` live, so it stays plain and commented.
- PM readings (change by a new decision if wrong): (a) point 2 was worded "solid green columns" in the interview and point 7 "coloured by type"; point 7 is the more specific, so the §8 type colours stay (two greens, ochre, terracotta). (b) At rest in 3D the contracted corridors are `PRIMARY` green with the faint pulse in both *All corridors* and *Contracted network*; the other corridors are normal grey in *All* and dimmed in *Contracted*. 2D *All corridors* stays all grey. (c) The counter shows `comparison.cheapest.total_cost` (the graph weight, i.e. ₱/ton for a full truck, D-004), which is not the trip-based "₱ per ton" results tile (D-042) unless trucks are full, so the counter is labelled "full-truck rate".
- Impact: SPEC §6.1, §6.3, §6.8, §7, §8, §9, §10, §12, §14, §15; INTERFACES §1 (`load_land_outline`), §11 (`build_payload`, `render_map3d`, payload, click event, `plan_id`); tasks M3D1 (dev-core), M3D2–M3D4 (dev-ui), M3D5–M3D6 (Lead); U16 replaced. Lead-owned: `requirements.txt`, `CLAUDE.md` §2/§3/§6, `scripts/check_restrictions.py`, `.claude/agents/dev-ui.md`, `.claude/agents/dev-core.md`.

## D-058 — 3D map becomes a night map: MapLibre GL JS + OpenFreeMap
- Renumbered from D-050 when origin/main was merged (2026-12-13).
- Date: 2026-12-13 | Status: Superseded by D-059 (the dark look and its colours only) and D-060 (hub columns, and "deck.gl only if needed" in point 2, only); MapLibre, OpenFreeMap, the fallback and the city view stand | Source: user (message with a screenshot from mapbox.com/maps); details marked "Lead" below are the Lead's
- Decision: "i like this one better but i want to use The most direct open-source alternative to Mapbox is MapLibre (MapLibre GL JS ...) ... i js wanna make sure that the project's entirely free". The screenshot shows a tilted night map of Seattle: dark navy land and water, near-black 3D buildings, major roads as glowing orange/gold ribbons with bright cores, muted minor streets, small round icon markers with coloured labels. Amends D-057:
  1. **Look:** dark navy night map in the 3D card only. The rest of the page and the 2D map stay light green/cream.
  2. **Renderer:** MapLibre GL JS 6.22.0 (BSD-3-Clause), vendored in `ui/vendor/`. (Lead) MapLibre alone is preferred: glow = stacked blurred line layers, hubs and buildings = fill-extrusion, pulse = line-gradient or a moving point. deck.gl stays only if dev-ui shows MapLibre's own layers cannot do something needed; otherwise it is removed.
  3. **Map data:** OpenFreeMap vector tiles (OpenStreetMap data): free, no key, no registration, no card. Loaded by the browser only, and only while 3D is open. Attribution shown: OpenFreeMap © OpenMapTiles, data from OpenStreetMap. No prefetching or bulk download.
  4. **Required fallback (Lead, from the user's earlier demo-day safety wish):** if tiles or the internet are unavailable, the map switches by itself to the stored outline (`data/mindanao_outline.geojson`, M3D1) in the same dark style, with hubs, corridors, routes, animation and clicks all still working.
  5. **Roads:** our corridors are the glowing ones. At rest: contracted = soft gold glow with a faint slow pulse; uncontracted = dim. Route shown: the cheapest route is the brightest glowing orange, with the pulse; everything else mutes; the contracted-only route is a still, cooler, clearly different line. Basemap highways stay dim so they are never mistaken for network corridors.
  6. **3D buildings:** real OpenStreetMap buildings exist in the tiles only at street zoom (z14, overzoomed beyond), so none show at whole-Mindanao zoom and hubs stay slim columns there. Clicking or searching a hub glides to a closer tilted city view where buildings appear; Reset view returns to the island.
  7. **Hub markers:** round icon badges coloured by type with short city labels, alongside the capacity columns. Type colours are brightened for navy in 3D, and the 3D legend matches.
- Supersedes: D-057 point 2 (light look, no street tiles in 3D), point 6 (offline, no network calls, deck.gl), the colours in points 9 and 10, and the raised route in point 10. Everything else in D-057 stands: toggle, 2D default, payload from Python with no algorithms in JavaScript, idle drift rules, 2 s draw with the "full-truck rate" counter, hover cards, click fills the Plan panel, three controls, 30 fps cap, pause when hidden, reduced motion, `plan_id`, branch `ui/map-3d-motion` and screenshots before merge. No Mapbox product is used.
- Reason: The user prefers the night look and wants the whole project to be free. MapLibre is free and open source, and OpenFreeMap needs no account, so D-031 (no secrets) still holds.
- Course-rule check: OK with one open point. MapLibre only draws; Kruskal, Dijkstra and hashing stay in `src/`. CLAUDE.md §2 says the UI makes no network calls; as settled for the 2D tiles (D-045), that covers Python code, and here too only the browser loads tiles. It still widens the D-057 rule "no network calls in `ui/map3d.js`", which now allows one host, `https://tiles.openfreemap.org/`. The instructor has not approved MapLibre or a JavaScript file yet (U16). Fallback if refused: the 2D map alone.
- Risks: (a) OpenFreeMap gives no uptime guarantee (no SLA), so point 4 is required, not optional. (b) Its terms (Nov 2026, as read by the Lead) require whoever integrates the public service into an app to be at least 18. The user must confirm (U21, called U17 on our branch before the merge); if not, the 3D map uses the stored outline only (`online_map = False`). (c) MapLibre 6.22 ships only as ES modules and needs a URL for its worker file; how to deliver that through a Streamlit component is unproven, so M3D7 proves it before anything else is built.
- PM readings (change by a new decision if wrong): (a) MapLibre lines lie on the ground, so the cheapest route is no longer physically raised (D-057 point 10); it is drawn above all other lines and is the brightest. This alone is not a reason to keep deck.gl. (b) Reset view keeps its D-057 meaning: the island at rest, the route while one is shown. Clear route always returns to the island. (c) Hover cards, counter, buttons and labels inside the 3D card use a dark version so they match the map; the legend strip under the map stays light but uses the 3D colours. (d) Contracted corridors are gold in 3D and stay `PRIMARY` green in 2D; this replaces D-057 PM reading (b) for 3D only. (e) With the outline fallback there are no buildings, so a hub glide stops at a regional zoom instead of an empty city view. (f) The road shapes themselves come from OpenStreetMap through OSRM (D-030), so the OpenStreetMap credit stays visible in the fallback too.
- Impact: SPEC §6.1, §6.8, §7, §8, §9, §10, §12, §14, §15; INTERFACES §1 (note), §11 (files, payload colours, `online_map`, component rules); tasks M3D2–M3D4 re-scoped, M3D7–M3D8 added (dev-ui), M3D5–M3D6 updated (Lead); U16 rewritten, U21 added. No `src/` change; dev-core and dev-algorithms have no work. Lead-owned: `CLAUDE.md`, `scripts/check_restrictions.py`, `requirements.txt`, `.claude/agents/dev-ui.md`, `.claude/agents/dev-core.md`.

## D-059 — 3D map stays light, with the details of the screenshot
- Renumbered from D-051 when origin/main was merged (2026-12-13).
- Date: 2026-12-13 | Status: Accepted | Source: user (correction to D-058, relayed by the Lead)
- Decision: "i dont want it to be dark mode tho, i just want the details in it." (about the Seattle screenshot). Worked out by the Lead:
  1. **Look:** light, in D-057's palette: pale sage land, soft water, cream/green theme, matching the page and the legend. D-057's light look stands.
  2. **Details taken from the screenshot:** a tilted city view with real 3D buildings (soft light sage/cream blocks with gentle shading); a full street network with a clear major/minor hierarchy; street and place labels; round coloured icon badges with labels for hubs; our corridors as layered ribbons (soft wide halo, saturated body, bright core), which gives the glowing-highway feel on a light ground.
  3. **Corridors:** contracted = green with a faint pulse at rest. Cheapest route = saturated orange with the pulse, clearly the strongest thing on the map. Contracted-only route = a still dark line. Basemap roads stay pale so they are never mistaken for corridors.
  4. **Hub colours:** the existing type colours and legend stay; no brightened versions.
  5. **Fallback** when tiles are unavailable: the stored outline in the same light style.
  6. **OpenFreeMap terms:** the user confirmed the minimum-age requirement, so the online tiles are approved and no user task is open.
- Supersedes: in D-058, point 1 (dark look), the dark style in point 4, the gold and cooler colours in point 5, the brightened colours in point 7, risk (b) with task U21 and its `online_map` switch, and PM readings (c) and (d). MapLibre, OpenFreeMap, free with no key, the required fallback, the city view and everything else in D-058 stand.
- Reason: The user liked the detail of the screenshot, not its night colours. A light map also matches the rest of the app.
- Course-rule check: no change from D-058 (U16 still open).
- PM readings (change by a new decision if wrong): (a) D-057 PM reading (b) applies again: at rest, uncontracted corridors are normal grey in *All corridors* and dimmed in *Contracted network*. (b) Street and place labels need map fonts, which may come from OpenFreeMap (same host). They disappear in the fallback; hub labels and badges are page elements and always stay. (c) Basemap place names for our 15 hub cities are hidden where our own label shows, so no city is named twice.
- Impact: SPEC §6.1, §6.8, §8; INTERFACES §11 (payload colours, component rules; no `online_map`); tasks M3D2–M3D4 closed as the light deck.gl version, M3D7–M3D10 (dev-ui) for the MapLibre port and the leftover tests, M3D5–M3D6 (Lead). U21 is not opened.

## D-060 — origin/main merged; the MapLibre 3D map draws the hubs with the D-049 models
- Date: 2026-12-13 | Status: Accepted | Source: user ("okay proceed with your recommendation 1. follow the 3d hub models"); details marked "PM" are the PM's
- Decision: "follow the 3d hub models". Our animated MapLibre map (D-057 to D-059) is kept, and its slim hub columns are replaced by the low-poly models of D-049.
  1. **Merge:** `origin/main` is merged into `ui/map-3d-motion` (approved by the user). Kept from `origin/main`: the rate tables and truck rules (D-050 to D-054), the intro (D-055), the comment standard (D-056) and the hub models (D-049). Its pydeck map (`build_deck`, `st.pydeck_chart`, CARTO style, chart remount counter) is replaced by our 3D map.
  2. **Hubs in 3D:** Supplier = factory, Branch = warehouse, Depot = depot yard, Project site = backhoe, from `static/models/*.glb` through Streamlit static serving. Size still reflects `stock_capacity_tons` (about 0.6× to 1.4×, as in D-049). The type colours are baked into the models.
  3. **Method (expected, dev-ui must prove it):** a deck.gl 9.4.2 `ScenegraphLayer` in an overlay on the MapLibre map. If it works, deck.gl stays vendored in `ui/vendor/` next to MapLibre.
  4. **Fallback:** a hub whose model cannot load is drawn as the simple column, so the demo is never without hubs.
  5. The round icon badges and short city labels of D-059 stay.
  6. **One Mindanao outline** is kept instead of two. Which file is checked first, in M3D11. The PM recommends `data/mindanao_outline.json` with `load_outline` (D-055).
- Supersedes: D-049's pydeck renderer; the columns in D-057 point 7 and D-058 points 6 and 7 (they remain as the fallback); "deck.gl only if needed" in D-058 point 2; the counter label in D-057 PM reading (c).
- Reason: The models read as real facilities, and the MapLibre map keeps the animation, the light look and the offline fallback. Both teams' work is used.
- Course-rule check: OK with the same open point. deck.gl and MapLibre only draw. The browser gets the models from the app's own address, so `ui/map3d.js` still names one remote host. `src/` is not affected. U16 now names MapLibre, deck.gl and the one project JavaScript file; if refused, the 2D map alone meets every requirement.
- PM readings (change by a new decision if wrong):
  (a) **Whose prices:** since D-052 a plan has its own truck, rates, network and MST. The cheapest route, its cumulative costs and the contracted-only route come from the plan's own network. Resting corridors and the contracted flags come from the planning-truck network. While a route is shown, the corridor hover cards use the plan's network too, so they add up to the counter, and each card names the truck its price is for.
  (b) **Counter label:** "full-truck rate" is no longer accurate. The route weight still assumes a full truck, but crew pay is spread per km (D-051), while the results tile "₱ per ton" (§5.3) pays whole trips and whole crew days. So the two can differ even with a full truck: a 300 km trip in a full 10-wheeler counts ₱2,475 of crew pay in the weight and ₱3,300 in the tile, which is ₱55/ton. The label becomes "full <truck>, crew pay by km", e.g. "full 10-wheeler, crew pay by km". The counter value does not change: it ends on the Dijkstra total.
  (c) **City view:** models get smaller with the zoom exactly as the columns did, so an invented facility is not mistaken for a real building in that city. The badge still marks the city, not an address (D-058).
  (d) The comment standard (D-056, SPEC §9.1) applies to `ui/map3d.js` by review; `scripts/check_comments.py` reads Python files only.
- Impact: SPEC §6.1, §6.3, §6.4, §6.8, §6.9, §7, §8, §9, §9.1, §10, §12, §14, §15; INTERFACES §1 (outline note), §11 (files, signatures, payload, component rules); tasks M3D11–M3D18; M3D5, M3D6 and M3D10 updated; U16 rewritten. Our earlier entries D-049 to D-051 became D-057 to D-059, and our tasks SP15–SP24 became M3D1–M3D10 (same order).
- Implementation notes (2026-12-13, PM; no decision change): (a) point 6, result of M3D11: `data/mindanao_outline.json` with `load_outline` is kept without a rebuild; `data/mindanao_outline.geojson` and `load_land_outline` are removed. Accuracy is similar (furthest road off land 1.78 km against 1.71 km; Dipolog 0.58 km offshore against 1.25 km), the file is 8 KB against 33 KB, and the intro already uses it. It leaves out Bucas Grande, Balut, Sarangani, Talikud and 7 islets; none has a hub. (b) Point 3: dev-ui proved the method with deck.gl's `deck.MapLibreOverlay`, so deck.gl stays vendored.
