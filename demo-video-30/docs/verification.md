# ProVision 2.0 · Demonstration verification

**Course** CMSC 122  
**Reviewed project revision** `f8809a70864be5a877e21dbfeddb1df54770fb22`  
**Viewing aids** [Chapter timestamps](timeline.md) · [Source guide and oral defense](defense.md)

## What the assignment asks for

The supplied instructions call for a recorded how-to demonstration submitted by one designated group member through the final project's Google Classroom submission bin. The creativity criterion concerns what the running program displays. The native opening, interactive facility models, animated delivery route, changing costs and step-by-step network plan are the strongest evidence.

The repository contains a [course requirement mapping](../../docs/SPEC.md#2-course-requirement-mapping), [course rules](../../CLAUDE.md#2-non-negotiable-course-rules) and a comments criterion in [decision D-056](../../docs/DECISIONS.md). I could not locate a separate instructor-issued handout in the project or its local Git file history. The matrix below follows the supplied excerpt and the project's documented interpretation. It cannot certify a grade.

## Requirement and feature matrix

Scene numbers identify where to review each topic. The controls column also lists related actions for a live defense. A control can be visible without an individual narrated click.

| Scene | Requirement or feature | Controls and evidence to check | Implementation |
|---|---|---|---|
| 01, 15 | Visual identity | Mindanao outline, hubs, corridors and highlighted spanning tree. Replay intro is in the footer. | [intro.py](../../ui/intro.py) |
| 02–03 | Purpose and connected weighted graph with at least 20 edges | A restocking order on 15 vertices and 22 two-way links. The top strip shows contracted weight, savings, diesel and the distance verification count. | [graph.py](../../src/graph.py), [network.py](../../src/network.py), [metrics.py](../../src/metrics.py) |
| 03–04 | Graph visualization and facility records | Find a hub by facility or city. Inspect name, type, location, materials and capacity in a 2D popup. Hover a corridor for distance and cost per ton. Selecting a marker fills From, Via or To. | [map_view.py](../../ui/map_view.py), [theme.py](../../ui/theme.py), [state.py](../../ui/state.py) |
| 04–05, 07 | Interactive layers and runtime graphics | All corridors, Contracted network and My route. Toggle 3D, inspect four facility types, drag, zoom, rotate, pause motion, reset view and replay a generated route. | [map3d.py](../../ui/map3d.py), [map3d.js](../../ui/map3d.js) |
| 06, 11 | User-selected endpoints | Supplier, optional depot, Branch or Project site, destination, tonnage, diesel and truck. Generate plan stores these inputs and rates. | [plan_panel.py](../../ui/plan_panel.py), [state.py](../../ui/state.py) |
| 07–08 | Shortest path, visual result and total weight | Follow the generated path. The 3D counter accumulates route weight. The results show the order bill, per-ton bill, trips and days, cost components, comparison and route legs. | [dijkstra.py](../../src/dijkstra.py), [min_heap.py](../../src/min_heap.py), [results.py](../../ui/results.py) |
| 09 | Decision support | Recommend truck and Generate plan rank the three trucks. Use this truck applies a vehicle. Use it applies the supplier tip when available. | [planner.py](../../src/planner.py), [routing.py](../../src/routing.py) |
| 10 | Rate editing, validation and rerouting | Trucks holds payload, fuel efficiency, maintenance and crew counts. Crew pay holds daily pay, meals, speed and driving hours. Filter Tolls & fees by corridor. Maintenance is a read-only chart. Invalid rates disable generation. | [logic.py](../../ui/logic.py), [rates.py](../../src/rates.py), [cost_model.py](../../src/cost_model.py) |
| 10–11 | Reset and constrain the route | Reset tables restores pending file defaults. Generate again to apply them. A mandatory depot joins two paths. | [state.py](../../ui/state.py), [routing.py](../../src/routing.py) |
| 12 | Minimum spanning tree and practical use | Contracted layer, Network plan totals, sortable corridor table, Play, Stop, slider, step map, running sum and cycle rejections. | [network_plan.py](../../ui/network_plan.py), [kruskal.py](../../src/kruskal.py), [union_find.py](../../src/union_find.py) |
| 13 | Hash table and collision resolution | Under the hood → Hash table shows capacity, keys, load factor, collided buckets, longest chain, bar chart, last search and non-empty chains. | [hash_table.py](../../src/hash_table.py), [under_the_hood.py](../../ui/under_the_hood.py) |
| 14 | Input inspection, exports and cleanup | Data files shows original nodes, corridors, configuration and three rate tables. Download plan legs, contracted corridors and zipped rate tables. Clear route preserves inputs and returns to All corridors. | [serializers.py](../../src/serializers.py), [results.py](../../ui/results.py), [logic.py](../../ui/logic.py) |
| 03, 07, 12, 13 | Hand-built structures and code clarity | Brief source excerpts identify the actual implementations. The repository scripts check restricted imports, structure rules and comments. | [restriction checker](../../scripts/check_restrictions.py), [comment checker](../../scripts/check_comments.py) |

## Numerical checks

These are **planner and data checks** against the local data files, independent of screenshot readability. Each expected result was compared with the returned value by [verify.py](verify.py). The model uses a sample diesel price of ₱60/L, 40 km/h and 10 driving hours per day. The default vehicle is a 10-wheeler.

| Case | Expected | Observed |
|---|---|---|
| Network | 15 connected hubs, 22 corridors | 3 suppliers, 5 branches, 3 depots, 4 project sites. Connected. 22 road geometries. |
| Davao to Butuan, 20 t | Via Tagum, 300 km, 2 trips × 1 day | Via Tagum, 300 km, 2 trips × 1 day |
| 10-wheeler bill | ₱22,885.71 | ₱22,885.71, or ₱1,144.29/t |
| Full vs. contracted route weights | ₱707.86/t vs. ₱1,096.18/t | ₱707.86/t vs. ₱1,096.18/t, a 54.86% premium |
| Vehicle recommendation | Trailer first | Trailer ₱15,200, 10-wheeler ₱22,885.71, 6-wheeler ₱23,700 |
| Supplier tip, original 10-wheeler | Cagayan de Oro Supply Hub | Cagayan de Oro Supply Hub, ₱17,095.71 |
| Raise the original truck's Tagum–Butuan fee from ₱150 to ₱100,000 per trip | Detour through Valencia and Cagayan de Oro | 465 km, ₱38,412.86. Original file rate unchanged. |
| Davao to Surigao Project Site via Valencia Depot | 580 km | 580 km |
| Spanning tree | 14 edges, 1,805 km, ₱4,278.61/t | 14 accepted, 8 rejected, 1,805 km, ₱4,278.61/t |
| All edges vs. tree | ₱8,623.32/t and 50.4% lower total weight for the tree | ₱8,623.32/t and 50.4% |
| Hash table | 34 keys, 67 buckets, five collided buckets, maximum chain length 3 | Matched. Bucket 8 contains General Santos Supply Yard followed by Davao Main Supply. |
| Zero truck capacity | Trucks validation error | Trucks error |
| Default export records | Two delivery legs, 14 contracted corridors, three rate files | Matched using the serializers and ZIP contents |

## Reproduce the checks

From the repository root, use the project's virtual environment.

```sh
.venv/bin/python main.py --selftest
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/check_restrictions.py
.venv/bin/python scripts/check_comments.py
.venv/bin/python demo-video/docs/verify.py
.venv/bin/python demo-video/docs/timeline.py
```

The app self-test passed. All 374 tests across 20 test modules passed, including the Streamlit AppTest scenarios. Both code checks passed. The independent demo script checks 27 results without changing the app or data. The timeline script reads the generated narration JSON and subtitles. Pass an MP4 path as its final argument to also check duration, video format, frame rate and the presence of an audio stream with ffprobe. These automated checks cannot assess audio pronunciation or how each map looks on screen.

## Scope and outstanding items

- The supplied network has 22 estimated distances, with **0/22 marked verified**. Road polylines shape the drawing. Route weights use the kilometers in `edges.csv`. Diesel, trucks, crew and tolls are illustrative inputs. The calculations do not include real-time traffic or live fleet positions.
- The planner selects one supplier, up to one required depot and one destination. It displays capacity and materials as facility information. It does not reserve inventory or dispatch vehicles.
- Online basemaps depend on browser connectivity. The 3D renderer can fall back to a local outline when tiles fail and columns when models fail. Browser graphics support affects the result.
- [TASKS.md](../../docs/TASKS.md) item U16 records instructor approval of the JavaScript drawing libraries as outstanding. The repository checkers cannot establish permission. Item U15 records an unresolved interpretation of Clear route. The actual app retains one current plan.
- The original app footer and source headers name Feevol Into. The video credits follow the six names supplied by the group. The project was left unchanged.
