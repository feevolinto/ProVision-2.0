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

### dev-gui
| ID | Task | Acceptance | Status |
|---|---|---|---|
| G1 | `src/gui_fixtures.py` fake network (≈6 nodes, 8 edges) | GUI runs without dev-core code | done |
| G2 | `src/canvas_view.py` projection + draw nodes/edges/labels/legend | Readable map; `node_at` works | done |
| G3 | `src/gui.py` layout: panels Network · Contracted · Route · Lookup · Settings + results box | All controls present | done |
| G4 | Route panel wiring (supplier, delivery type radio, filtered destination, tons) | Correct filtering | done |
| G5 | Lookup panel + click-to-lookup | Uses `network.find` | done |
| G6 | `main.py` with `--selftest` | Exit 0 with fixtures | done |

## Phase 2 — Integration
Gate passed: 140 tests OK, `check_restrictions` OK, `python3 main.py --selftest` exit 0 on real data and with `--fixtures`.

| ID | Owner | Task | Status |
|---|---|---|---|
| G7 | dev-gui | Switch to real `build_network` + kruskal/routing; fixtures only via `--fixtures` flag; wire Contracted (MST) panel, route comparison (D-002) and cheapest-supplier finder (SPEC §6.4, D-014a). Note: the diesel recompute wiring (part of G10) is already in place; G10 stays todo until Phase 3 verifies it end-to-end | done |
| A7 | dev-algorithms | Run algorithm tests against real `Graph` as well as FakeGraph | done |
| C8 | dev-core | Real dataset connected; print weight table for review | done |
| C9 | dev-core | `src/serializers.py` per INTERFACES §5a + `tests/test_serializers.py` (output passes `json.dumps`) | done |
| L1 | lead | Full gate + `--selftest` on real data | done |

## Phase 3 — Demo polish
Code gate passed: 166 tests OK, `check_restrictions` OK, `python3 main.py --selftest` exit 0 on real data and with `--fixtures`. Stretch features D-015 built (D-026).

| ID | Owner | Task | Status |
|---|---|---|---|
| C10 | dev-core | D-022: `src/hash_table.py` base 31 → 37 (named constant, e.g. `HASH_BASE = 37`); capacity selection (constructor + resize) skips a prime equal to the base. Update header/section comments. Acceptance in `tests/test_hash_table.py`: (a) `HashTable(37).capacity() != 37`; (b) resizing from 17 (next prime ≥ 34 would be 37) gives a capacity ≠ 37; (c) the 15 real facility names from `data/nodes.csv` put into `HashTable(31)` occupy **more than 6** non-empty buckets and the longest chain is **< 5** (base 31 gave 6 buckets, longest 5) — test reads names via `load_nodes`; (d) all existing C6 tests still pass. Report the new bucket count and longest chain to the Lead | done |
| C11 | dev-core | D-024: in `build_network` (`src/network.py`), after the 15 facility `put`s, add each node's `city`, and the short form of cities ending in " City", via `put` **only if** `not lookup.contains(key)`; value = the same `NodeInfo`. Acceptance in `tests/test_network.py`: `find("Davao City")`, `find("davao")`, `find(" CAGAYAN de oro ")` return the same `NodeInfo` object as the facility; `find("Valencia")` → "Valencia Depot"; `lookup.size() == 34` (update the old `== 15` assertion); a fixture/unit case where a city equals an existing facility name keeps the facility (facility wins) and two nodes sharing a city map to the first; `lookup.locate("Davao City") != lookup.locate("Davao Main Supply")`; `reweighted()` network still finds city keys. Also `src/serializers.py` `lookup_to_json`: add `matched_key_kind` ("facility"/"city"), bucket/position of the typed query; test in `tests/test_serializers.py`. City keys go in after edges + connectivity (D-027) | done |
| G11 | dev-gui | D-024 lookup tweaks in `src/gui.py`: `on_lookup_clicked` calls `lookup.locate(name)` with the **typed** text (not `info.record.name`); `format_lookup` gets a `matched_key` argument and adds a line like `Matched key: "Davao" (city) -> Davao Main Supply` when the normalized query differs from the normalized facility name, otherwise `Matched key: facility name`. Click-on-node keeps using the facility name. Fixtures mode (`--fixtures`) must still work without city keys. Acceptance: `tests/test_gui_logic.py` cases for a facility query and a city query (bucket/position equal `lookup.locate(query)`); `python3 main.py --selftest` exit 0 | done |
| G8 | dev-gui | Kruskal step-through (D-015a, D-026): Step / Play / Reset | done |
| G9 | dev-gui | Hash bucket view (D-015c). (Order quantity/order total is core per SPEC §6.3 — built in G4 + A6 `order_total`). Start after C10 + C11: view must show capacity 67 and all 34 keys (facility + city) on real data; use `lookup.bucket_lengths()`/`keys()`, never `network.nodes` for the counts | done |
| G10 | dev-gui | Diesel price recompute end-to-end via `network.reweighted()` (D-014b, D-018). Wiring already in place from G7; verify end-to-end | done |
| P1 | project-manager | `docs/DEMO_SCRIPT.md`: 5-min walkthrough + per-file "explain this" notes + instructor Q&A + before-demo checklist | done |
| L2 | lead | Final gate; list `verified=false` edges for the user | todo |

## Needs the user
| ID | Item | Status |
|---|---|---|
| U1 | Provide your name for header comments ("Feevol Into") | done |
| U2 | Verify each corridor distance in Google Maps, set `verified=true` | todo |
| U3 | Set the current diesel price in `data/config.json` | todo |
| U4 | Ask instructor about `sorted()` (D-012) — allowed (D-023) | done |
| U5 | Should city names (e.g. "Davao") also work as lookup keys, or only facility names? — yes (D-024; tasks C11, G11) | done |
| U6 | Should `cost_per_ton` allow `other_cost_php_per_km = 0` (currently rejected as non-positive)? — no, stays rejected (D-025) | done |
| U7 | Approve D-021: change hash base from 31 to 37 (capacity stays 31, resize never picks capacity = base)? — yes (D-022; task C10) | done |
