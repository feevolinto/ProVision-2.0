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
| C1 | `data/nodes.csv` — 15 nodes per SPEC §3, invented facility names, approx lat/lon, materials, capacity | Loads; 3/5/3/4 by type | todo |
| C2 | `data/edges.csv` — 22 corridors per SPEC §4, best-estimate km, `verified=false` | Loads; 22 rows; names match nodes | todo |
| C3 | `data/config.json` with D-016 defaults + `_notes` | Loads | todo |
| C4 | `src/data_loader.py` | `tests/test_data_loader.py`: good files, bad number, missing column → `DataError` with line | todo |
| C5 | `src/cost_model.py` | `tests/test_cost_model.py`: hand-computed example matches | todo |
| C6 | `src/hash_table.py` | `tests/test_hash_table.py`: put/get/overwrite/remove, case/space-insensitive, forced collisions (capacity 2), resize keeps all keys, `locate` | todo |
| C7 | `src/graph.py` + `src/network.py` | `tests/test_graph.py`, `tests/test_network.py`: duplicates rejected, connectivity, subgraph, `copy`, build_network on real data = 15/22, `reweighted` changes weights on the copy and leaves the original unchanged | todo |

### dev-algorithms
| ID | Task | Acceptance | Status |
|---|---|---|---|
| A1 | `tests/fake_graph.py` per INTERFACES §12 | Used by A2–A6 tests | todo |
| A2 | `src/union_find.py` | `tests/test_union_find.py` | todo |
| A3 | `src/kruskal.py` | `tests/test_kruskal.py`: known textbook graph total; n−1 edges; steps record rejections; disconnected → ValueError | todo |
| A4 | `src/min_heap.py` | `tests/test_min_heap.py`: ordering vs `sorted()` on random data, duplicates, empty pop | todo |
| A5 | `src/dijkstra.py` | `tests/test_dijkstra.py`: known graph, unreachable, source==target | todo |
| A6 | `src/routing.py` | `tests/test_routing.py`: contracted ≥ cheapest; cheapest_supplier order; order_total | todo |

### dev-gui
| ID | Task | Acceptance | Status |
|---|---|---|---|
| G1 | `src/gui_fixtures.py` fake network (≈6 nodes, 8 edges) | GUI runs without dev-core code | todo |
| G2 | `src/canvas_view.py` projection + draw nodes/edges/labels/legend | Readable map; `node_at` works | todo |
| G3 | `src/gui.py` layout: panels Network · Contracted · Route · Lookup · Settings + results box | All controls present | todo |
| G4 | Route panel wiring (supplier, delivery type radio, filtered destination, tons) | Correct filtering | todo |
| G5 | Lookup panel + click-to-lookup | Uses `network.find` | todo |
| G6 | `main.py` with `--selftest` | Exit 0 with fixtures | todo |

## Phase 2 — Integration
| ID | Owner | Task | Status |
|---|---|---|---|
| G7 | dev-gui | Switch to real `build_network` + kruskal/routing; fixtures only via `--fixtures` flag; wire Contracted (MST) panel, route comparison (D-002) and cheapest-supplier finder (SPEC §6.4, D-014a) | todo |
| A7 | dev-algorithms | Run algorithm tests against real `Graph` as well as FakeGraph | todo |
| C8 | dev-core | Real dataset connected; print weight table for review | todo |
| C9 | dev-core | `src/serializers.py` per INTERFACES §5a + `tests/test_serializers.py` (output passes `json.dumps`) | todo |
| L1 | lead | Full gate + `--selftest` on real data | todo |

## Phase 3 — Demo polish
| ID | Owner | Task | Status |
|---|---|---|---|
| G8 | dev-gui | Kruskal step-through (D-015a) | todo |
| G9 | dev-gui | Hash bucket view (D-015c). (Order quantity/order total is core per SPEC §6.3 — built in G4 + A6 `order_total`) | todo |
| G10 | dev-gui | Diesel price recompute end-to-end via `network.reweighted()` (D-014b, D-018) | todo |
| P1 | project-manager | `docs/DEMO_SCRIPT.md`: 5-min walkthrough + per-file "explain this" notes | todo |
| L2 | lead | Final gate; list `verified=false` edges for the user | todo |

## Needs the user
| ID | Item | Status |
|---|---|---|
| U1 | Provide your name for header comments ("Feevol Into") | done |
| U2 | Verify each corridor distance in Google Maps, set `verified=true` | todo |
| U3 | Set the current diesel price in `data/config.json` | todo |
| U4 | Ask instructor about `sorted()` (D-012) | todo |
