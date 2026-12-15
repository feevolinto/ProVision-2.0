# ProVision 2.0 · Oral defense and source guide

**The distinction to remember**  
Kruskal chooses which corridors to contract so every hub stays connected. Dijkstra chooses a route for one delivery. The cost model then prices that order using the truck's actual trip count and whole crew days.

## A worked example to explain on screen

Start in **Plan a delivery** with Davao Main Supply, no required depot, Branch, Butuan Branch, 20 tons and a 10-wheeler. Leave the original rates in place and press **Generate plan**.

### Why does the map show ₱707.86 per ton while the results show ₱1,144.29 per ton?

The map uses an additive cost for each corridor. It assumes a full payload and spreads daily pay over the available driving distance. The results panel bills complete trips. The second truckload carries only 5 tons, but still incurs a full trip's operating expenses.

| Input or calculation | Default example |
|---|---|
| Available distance in one driving day | 40 km/h × 10 h = 400 km |
| Daily crew cost with meals | 1 × (₱1,000 + ₱300) + 2 × (₱700 + ₱300) = ₱3,300 |
| Allocated crew expense per km | ₱3,300 ÷ 400 = ₱8.25 |
| Full-load edge weight | [km × (₱60 ÷ 3.5 + ₱9 + ₱8.25) + ₱150] ÷ 15 tons |
| Davao → Tagum → Butuan | 55 km + 245 km. The two edge weights add to ₱136.11 + ₱571.75 = ₱707.86/t. |
| Contracted-only alternative | Davao → Valencia → Cagayan de Oro → Butuan, 465 km, ₱1,096.18/t |
| Premium in route weight | (₱1,096.18 − ₱707.86) ÷ ₱707.86 × 100 = 54.86% |
| Required trips | Round 20 ÷ 15 up to 2 trips. Each trip takes 1 driving day. |
| Fuel for both trips | 2 × 300 ÷ 3.5 × ₱60 = ₱10,285.71 |
| Crew for both trips | 2 × 1 day × ₱3,300 = ₱6,600 |
| Maintenance and fees | 2 × 300 × ₱9 = ₱5,400. Two fees on each of two trips add ₱600. |
| Estimated order total | ₱10,285.71 + ₱6,600 + ₱5,400 + ₱600 = **₱22,885.71** |
| Cost per ton for this order | ₱22,885.71 ÷ 20 = **₱1,144.29/t** |

The route algorithm minimizes the sum of rounded edge weights. Whole-day and whole-trip rounding can change the order cost ranking. Avoid claiming a guaranteed minimum final invoice across every possible path.

## Likely instructor questions

**How do you know every hub is reachable?**  
The loader performs a breadth-first traversal. A list acts as the queue, with a moving head index. Each newly discovered neighbor is marked and added to the queue. Visiting all 15 vertices proves connectivity. The loader rejects disconnected inputs, duplicate corridors, unknown endpoints and self-loops.

**Why use an adjacency list?**  
There are only 22 of the 105 possible undirected pairs. Dijkstra can inspect a hub's direct neighbors without scanning an entire row of possible links. Each corridor appears once in the master edge list and the same edge object appears in both endpoint lists. This gives 44 adjacency entries for 22 roads. Graph storage and connectivity checking take O(V + E).

**How does the minimum heap help Dijkstra?**  
Each entry holds cost, insertion order and hub index. The cheapest entry sits at the root. Pushing moves a smaller entry up. Removing the root moves the last entry to the top and then down until the heap order is restored. Insertion order breaks ties. Each push or pop costs O(log n).

**Can the same hub enter the heap twice?**  
Yes. A cheaper path updates its cost and predecessor and pushes another entry. The algorithm skips old entries after the hub is settled or a better cost is known. All edge costs are nonnegative, so the first valid minimum pop fixes that hub's cheapest cost. Following predecessor links backward and reversing them reconstructs the route. This implementation bounds the search by O((V + E) log E).

**How does a depot change the search?**  
The planner runs one shortest path to the depot and one from the depot to the destination, dropping the duplicate join point. The constraint can require revisiting another hub. The same constraint applies to the contracted-only comparison. In the demonstration, Davao → Valencia → Cagayan de Oro → Butuan → Surigao covers 580 km.

**Why does raising a toll produce a longer route?**  
The original Tagum–Butuan fee is ₱150 per 10-wheeler trip. Setting it to ₱100,000 for a what-if experiment changes that corridor's weight. The lower-weight alternative runs through Valencia and Cagayan de Oro. At 465 km it needs two driving days per trip, and the estimated bill rises to ₱38,412.86. The detour avoids the new fee. The original 300 km order at the old fee was cheaper.

**How do supplier and truck recommendations differ?**  
For each truck the planner reprices and routes the order, then ranks order totals with trip count as the tie-breaker. The 25-ton trailer carries the sample order in a single trip. For suppliers, one reverse search from the destination works because the graph is undirected. With a depot, the search starts there because the remaining segment is common. Suppliers are ranked by route weight. The app recalculates the alternative order to display the peso difference.

**Why does Kruskal reject the Davao–General Santos corridor at step 11?**  
An existing chain already links Davao, Kidapawan, Cotabato, Koronadal and General Santos. Another link between its two ends would close a cycle. The running total remains ₱2,461.64/t. The tree reaches 14 accepted links at step 20 and records the final two rejections for playback.

**What does union-find store?**  
A parent array initially assigns each hub to itself. Find follows parent links to a representative and compresses the path. Union joins different representatives by rank. Equal representatives signal a cycle. Exactly 14 successful merges reduce 15 components to one. Sorting the corridors dominates Kruskal's O(E log E) time. The project records approval of built-in sorting in decision D-023.

**Why do contracted corridors remain stable when I switch trucks?**  
The configured planning truck determines the tree. The planner maps those same corridor IDs to the chosen delivery truck's weights. Editing rates for the planning truck and generating a new plan can change the tree. The displayed 50.4% reduction compares summed corridor weights with all 22 links. It does not promise a 50.4% reduction in delivery bills.

**How do you reproduce the collision?**  
Search the exact facility name **Davao Main Supply** and open **Under the hood → Hash table**. The code collapses whitespace, lowercases the key and repeatedly computes `(37 × hash + character code) mod capacity`. With 67 buckets, General Santos Supply Yard and Davao Main Supply land in bucket 8. Search follows the linked list and checks each normalized key. Davao is second in the chain, at zero-based position 1. The city alias **Davao City** resolves to the same facility through a different bucket.

**Why 34 keys for 15 facilities?**  
Each facility has a name key and a city key. Four cities ending in “City” also have short forms. Each alias points to the same facility record. The load factor is 34 ÷ 67 ≈ 0.51. Five buckets contain collisions and the longest chain holds three keys. Above 0.75 load the implementation rehashes into a larger prime capacity, avoiding 37 because it equals the hash base. Expected search is constant for bounded names and short chains. Worst-case traversal is linear in the number of keys.

**What persists after an edit?**  
Streamlit stores pending rate edits in the session. Generate plan snapshots them. The map and current result continue to use the last applied values until generation. Reset tables restores pending file defaults. Clear route removes the current result while retaining form inputs. The app offers CSV downloads and leaves its source files intact.

**What part of the map is calculated by the team?**  
Python determines the path, weights, tree and lookups. The browser renders those results. The stored road shapes trace geometry. Basemap imagery is separate from the graph. An unavailable shape falls back to a straight line. A field marked unverified should remain described as an estimate.

## Source guide

| Start here | Follow the call or artifact |
|---|---|
| [streamlit_app.py](../../streamlit_app.py) | Single-page entry point, introduction, statistics, map selection, planner, results, expanders and footer. [main.py](../../main.py) provides a separate headless self-test. |
| [data_loader.py](../../src/data_loader.py), [network.py](../../src/network.py), [rates.py](../../src/rates.py) | Read the local records, validate them, assign graph indices, add name and city aliases, attach shapes and build truck, crew and fee lookups. |
| [graph.py](../../src/graph.py), [hash_table.py](../../src/hash_table.py) | Shared undirected edges, breadth-first connectivity, chained key lookup and rehashing. The film excerpts use lines 129–131 and 329–334 respectively. |
| [dijkstra.py](../../src/dijkstra.py), [min_heap.py](../../src/min_heap.py), [routing.py](../../src/routing.py) | Relax neighbors at Dijkstra lines 101–105, maintain priorities, reconstruct paths, join at an optional depot and compare alternatives. |
| [kruskal.py](../../src/kruskal.py), [union_find.py](../../src/union_find.py), [metrics.py](../../src/metrics.py) | Order edges, accept or reject a link at Kruskal lines 131–139, store every step and compute totals. |
| [planner.py](../../src/planner.py), [cost_model.py](../../src/cost_model.py) | Keep one planning-truck tree, reweight a graph copy, price each trip and distribute full-route crew expense across legs by distance. |
| [state.py](../../ui/state.py), [logic.py](../../ui/logic.py), [plan_panel.py](../../ui/plan_panel.py) | Cache by data version, apply session edits, validate inputs, freeze generated plans and populate the form from map clicks. |
| [results.py](../../ui/results.py), [serializers.py](../../src/serializers.py), [formatters.py](../../ui/formatters.py) | Display tiles and comparisons, create ordinary records for exports and format units. The plan CSV contains one row per leg. The network CSV contains the contracted edges. The rate ZIP contains three tables. |
| [network_plan.py](../../ui/network_plan.py), [under_the_hood.py](../../ui/under_the_hood.py) | Replay a logged Kruskal step once per second, view chains and inspect the original file tables. |
| [intro.py](../../ui/intro.py), [theme.py](../../ui/theme.py), [map_view.py](../../ui/map_view.py) | SVG and CSS intro, styling, 2D markers, legend, animated route and Kruskal map. |
| [map3d.py](../../ui/map3d.py), [map3d.js](../../ui/map3d.js) | Serialize hub models, roads, paths and cumulative costs. The browser handles zoom, motion, hover, clicks, camera framing, path replay and model fallback. |
| [tools](../../tools) | Offline preparation scripts generate the four GLB models, simplify the Natural Earth outline and fetch OSRM road geometry. These scripts are separate from runtime route selection. |
| [tests](../../tests) and [scripts](../../scripts) | Unit tests, Streamlit state and page tests, fixtures, code restriction checks and comment checks. AppTest stubs some drawing calls, so inspect real 3D footage separately. |

**Versions checked**  
The installed Python UI packages match [requirements.txt](../../requirements.txt). Streamlit 1.68.0, Folium 1.0.0, streamlit-folium 0.28.1, Branca 0.8.2 and pandas 3.1.2. The repository bundles MapLibre GL JS 6.22.0 and deck.gl 9.4.2. The 2D map uses Leaflet through Folium with OpenStreetMap tiles. The 3D map uses OpenFreeMap tiles when available.
