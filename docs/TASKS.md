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
| C6 | `src/hash_table.py` | `tests/test_hash_table.py`: put/get/overwrite/remove, case/space-insensitive, forced collisions (capacity 2), resize keeps all keys, `locate` | done (hash base under review, D-021 Open) |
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
| ID | Owner | Task | Status |
|---|---|---|---|
| G8 | dev-gui | Kruskal step-through (D-015a) | todo |
| G9 | dev-gui | Hash bucket view (D-015c). (Order quantity/order total is core per SPEC §6.3 — built in G4 + A6 `order_total`). Bucket distribution depends on D-021 (Open) | todo |
| G10 | dev-gui | Diesel price recompute end-to-end via `network.reweighted()` (D-014b, D-018). Wiring already in place from G7; verify end-to-end | todo |
| P1 | project-manager | `docs/DEMO_SCRIPT.md`: 5-min walkthrough + per-file "explain this" notes | todo |
| L2 | lead | Final gate; list `verified=false` edges for the user | todo |

## Needs the user
| ID | Item | Status |
|---|---|---|
| U1 | Provide your name for header comments ("Feevol Into") | done |
| U2 | Verify each corridor distance in Google Maps, set `verified=true` | todo |
| U3 | Set the current diesel price in `data/config.json` | todo |
| U4 | Ask instructor about `sorted()` (D-012) | todo |
| U5 | Should city names (e.g. "Davao") also work as lookup keys, or only facility names? | todo |
| U6 | Should `cost_per_ton` allow `other_cost_php_per_km = 0` (currently rejected as non-positive)? | todo |
| U7 | Approve D-021: change hash base from 31 to 37 (capacity stays 31, resize never picks capacity = base)? | todo |
