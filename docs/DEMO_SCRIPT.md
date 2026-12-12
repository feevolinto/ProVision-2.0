# DEMO SCRIPT — ProVision 2.0 · Mindanao Construction Supply Network Mapping System

> Note: Owner `project-manager` (tasks P1, P2). The old Tkinter demo flow and Tkinter file notes were removed by D-038 (recoverable from git tag `tkinter-final`). Still valid below: plain-language notes for the core files, likely instructor questions and a before-demo checklist. The ₱ numbers in §1 come from the RI-gate build (rate matrices, D-050–D-054). They assume the **placeholder** diesel price, the **unverified** km in `data/edges.csv` and the **placeholder/estimate** rate tables (`trucks.csv`, `crew_rates.csv`, `corridor_fees.csv`). Once U2, U3 and U17–U20 are done, every ₱ and km figure changes. Re-run `python3 main.py --selftest` and copy the new numbers into this file.

---

## 1. Five-minute demo flow

Single-page app (D-040), rate tables (D-050–D-054), intro (D-055). Numbers below are from the RI-gate build (rate matrices, placeholder rates, planning truck 10-wheeler). Run `.venv/bin/streamlit run streamlit_app.py` before you start.

**0:00 — Open fresh: the intro (D-055, ~5.5 s).** Open the app in a new browser tab (or click **Replay intro** in the footer). Mindanao draws itself, the 15 hubs appear, the 22 corridors connect them, the 14 contracted corridors glow, then it fades into the dashboard. Say: "The outline is Natural Earth 1:10m country data (public domain), simplified once by our data-prep tool `tools/build_mindanao_outline.py`; the hubs, corridors and glowing MST come from our own network and Kruskal." Don't wait on it: the dashboard loads underneath.

**0:30 — The network.** Point to the stat strip: 15 hubs · 22 corridors · contracted network **₱4,278.61/ton (saves 50.4%)** for the planning truck (10-wheeler). Click a hub on the map: the popup comes from the hash table and the Plan panel fills (supplier → From, depot → Via, branch/site → To).

**1:00 — Contracted network (Kruskal).** Switch the layer to **Contracted network** (caption "Planned for: 10-wheeler"). Open **Network plan**, drag the Kruskal slider: each step adds the next cheapest corridor or rejects it as "would form a cycle" (union-find). The end state is the full MST.

**1:45 — Route + comparison (Dijkstra).** Default plan: **Davao Main Supply → Tagum Branch → Butuan Branch**, 300 km, 20 t, 10-wheeler. Press **Generate plan**: **2 trips × 1 day**, total **₱22,885.71** (₱1,144.29/ton). Show the 7 tiles, the 4-part stacked bar (fuel · crew · maintenance · tolls & fees) and the legs table (legs add up to the total). The contracted-only route costs **+54.9%**: the MST is the cheapest way to connect everyone, not the cheapest route between two hubs.

**2:30 — Recommend truck (D-053).** Turn on **Recommend truck**: **Trailer ₱15,200** (Recommended) vs 10-wheeler ₱22,885.71 vs 6-wheeler ₱23,700. Say: "Bigger payload means fewer trips, so fewer fees and crew days." Click **Use this truck** to re-plan with the Trailer (it uses the rate tables from the last Generate). Switch back to the 10-wheeler for the next step.

**3:00 — Raise a toll and watch the route change (D-052).** Open the Rate tables, **Tolls & fees** tab, filter "Tagum", set the **Tagum Branch – Butuan Branch** 10-wheeler fee very high (e.g. ₱100,000). Press **Generate plan**: Dijkstra avoids that corridor and the route changes. Say: "The weight is (km × (fuel + maintenance + crew ₱/km) + fee per trip) ÷ payload, so the cheapest route is not always the shortest." Press **Reset tables** to restore the file values (nothing is ever written to `data/`).

**3:45 — Cheapest supplier.** Show the cheaper-supplier tip below the results and click **Use it**: one Dijkstra from the destination ranks every supplier (it re-plans with the rate tables of the last Generate).

**4:15 — Hash table lookup with collision.** In the top-bar search type `  davao MAIN supply ` (messy spacing/case) and then `davao` (city key): both hit, the toast shows bucket and position. Open **Under the hood**: the bar chart shows collided buckets in orange; read one chain aloud (facility and city keys share the table; truck and corridor fees use a second HashTable, keys like `A|B` in sorted order, D-054).

**4:45 — Diesel change.** Change diesel ₱/L in the Cost rates row and press **Generate plan**: every ₱ figure updates; the base network is never edited (`network.reweighted` builds a new one, D-018). Close with the 3D view toggle if time allows.

Reference numbers (placeholder rates, verify before the demo):
- Contracted network (10-wheeler planning truck): **₱4,278.61/ton**, saves **50.4%** vs all 22 corridors.
- Default plan: Davao Main Supply → Tagum Branch → Butuan Branch, 300 km, 20 t, 10-wheeler, 2 trips × 1 day, **₱22,885.71** (₱1,144.29/ton); contracted-only **+54.9%**.
- Recommend truck (default plan): Trailer ₱15,200 · 10-wheeler ₱22,885.71 · 6-wheeler ₱23,700.

---

## 2. How to explain each file

The full, current reader's guide to every file (layers, data flow, data structures with complexity) is `docs/CODE_GUIDE.md` (D-056). The notes below are the short spoken version; where they differ, CODE_GUIDE.md is current.

**main.py**
- Command-line only: `python3 main.py --selftest` runs a check without any user interface.
- The self-test builds the network, checks it is connected, runs Kruskal (checks n−1 edges), one route comparison and the cheapest-supplier ranking, then prints `SELF-TEST PASSED` and exits 0 (1 on any error).
- `use_utf8_output` makes sure the ₱ sign prints on any console.

**src/data_loader.py**
- The only file that opens files. It reads `nodes.csv`, `edges.csv` and `config.json` into simple record objects (`NodeRecord`, `EdgeRecord`, `CostConfig`).
- Every problem (missing column, text where a number should be, unknown node type, non-positive value) raises `DataError` with the file name and line number, so bad data is easy to fix.
- Materials are written `cement;steel bars;...` and split on `;`.

**src/cost_model.py**
- `edge_cost_per_ton` gives each corridor its weight for one truck: [km × (diesel ÷ km/L + maintenance ₱/km + crew ₱/km) + fee per trip] ÷ payload tons (D-052). Crew pay is per day, turned into ₱/km by `crew_cost_per_km` (D-051).
- `trip_breakdown` prices a whole order: trips = ceil(tons ÷ payload), trip days = ceil(km ÷ km per day), then fuel, crew, maintenance and fees × trips. `leg_breakdowns` splits it per corridor so the legs add up to the total.

**src/hash_table.py**
- Our own hash table. A list of buckets, and each bucket is the head of a singly linked list of `ChainNode`s (separate chaining).
- Keys are normalized (trimmed, spaces collapsed, lowercased). `hash_key` is a polynomial rolling hash: for each character, `h = (h × 37 + code) mod capacity`.
- Capacity is always prime and never 37. When keys ÷ buckets > 0.75, it grows to the next prime ≥ 2× and re-inserts every key, because each key's bucket depends on the capacity.
- `locate` returns (bucket, position in chain), and `bucket_lengths`/`keys` feed the hash table view. These exist only so the demo can show the hashing.

**src/graph.py**
- Undirected weighted graph stored as adjacency lists: `_adjacency[i]` is a list of (neighbour, Edge). The same `Edge` object sits in both endpoints' lists.
- Rejects self-loops and duplicate corridors. `is_connected` is a breadth-first search that uses a list plus a moving `head` index as the queue.
- `copy` and `subgraph_from_edges` build new graphs with the same node numbers. The diesel change uses `copy`, and the "contracted only" route uses `subgraph_from_edges`.

**src/network.py**
- Puts everything together. `build_network` loads the files, gives each facility a graph index, stores it in the hash table, then resolves every edge's two names **through the hash table** and computes its ₱/ton weight.
- It checks that the graph is connected, and only then adds city keys ("Davao City", "Davao", ...) pointing to the same record. That way `edges.csv` must still use facility names (D-027), and a facility name always beats a city.
- `find(name)` is the single lookup path for everything the user types, picks or clicks. `reweighted(config)` returns a **new** Network for a new diesel price and never edits the old one.

**src/serializers.py**
- Turns results (network, MST with steps, routes, lookup) into plain dicts/lists that `json.dumps` accepts (D-018), so a web front end can use them.
- `lookup_to_json` also says whether the typed key was a facility or a city and where it sits in the table.

**src/union_find.py**
- Disjoint sets for Kruskal. `parent[x]` points up a tree, and the root names the set.
- `find` uses path compression: after finding the root, every node on the way is pointed straight at it. `union` uses union by rank: the shorter tree hangs under the taller one.
- `union` returns False when both nodes are already in the same set. For Kruskal, that means the edge would form a cycle.

**src/kruskal.py**
- Sorts all corridors from cheapest to most expensive (built-in `sorted()`, allowed by the instructor, D-023; ties broken by node numbers).
- Goes through them in order: if `union` succeeds, the corridor is added. Otherwise it is rejected as "would form a cycle". Every decision is saved as a `KruskalStep` with a running total, which drives the Kruskal slider (D-036).
- If it ends with fewer than n−1 edges, the graph was not connected and it raises `ValueError`.

**src/min_heap.py**
- Our own priority queue: a binary min-heap stored in a list. The parent of slot i is (i−1)//2 and its children are 2i+1 and 2i+2.
- `push` adds at the end and sifts up. `pop` takes the root, moves the last item to the top and sifts down.
- Each entry is (priority, counter, item). The counter breaks ties first-in first-out, so items never need to be compared.

**src/dijkstra.py**
- Classic Dijkstra: `dist` = best known cost, `prev` = previous node, `done` = finalized. Start with the source at 0 in the heap.
- Pop the cheapest node. If it is stale (already done, or its cost is higher than `dist`), skip it. That is lazy deletion. Otherwise relax each neighbour and push any improvement.
- `reconstruct_path` follows `prev` back from the target and reverses the list, then adds up ₱/ton and km for the route.

**src/routing.py**
- `compare_routes`: Dijkstra on the full graph (cheapest route), then Dijkstra on a graph that holds only the MST edges (contracted-only route), plus the extra ₱ and %.
- `cheapest_supplier`: one Dijkstra from the destination. The roads are two-way, so this gives every supplier's cost at once. Paths are reversed to read supplier → destination, then sorted cheapest first.
- `order_total`: ₱/ton × tons. Tons must be positive.

---

## 3. Likely instructor questions

- **Why Kruskal and not Prim?** We already have a list of all corridors, the graph is sparse (22 edges), and Kruskal is "sort, then add if no cycle", which is easy to show step by step. Prim would need a second priority queue. Both give a minimum spanning tree.
- **How does Kruskal know an edge makes a cycle?** Union-find: if both ends already have the same root, they are already connected, so the edge would close a loop.
- **Why lazy deletion in Dijkstra?** A heap cannot cheaply lower the priority of an item it already holds (decrease-key needs a position map). So we push the new, cheaper entry and skip old ones when they are popped (`done[u] or cost > dist[u]`). It stays correct, and the heap holds at most about E entries.
- **Why a prime capacity and base 37?** A prime capacity has no common factors with the base and with patterns in the keys, so keys spread more evenly. 37 is a prime larger than the alphabet size. The capacity must never equal the base: with base 31 and capacity 31, `31 mod 31 = 0`, so only the last letter mattered and 15 names fell into just 6 buckets, with a chain of 5 (D-021/D-022). That is why the table skips 37 (e.g. `HashTable(32)` gets 41).
- **How are collisions handled?** Separate chaining. Each bucket is a linked list, and a new key is added at the tail. `get` walks the chain and compares normalized keys. When keys ÷ buckets > 0.75 the table grows to the next prime ≥ 2× and rehashes, so chains stay short.
- **Why is the MST not the cheapest route?** The MST minimizes the total cost of connecting everyone, not the cost between one pair. Davao → Butuan via Tagum is ₱1,144.29/ton (10-wheeler, 20 t), but Tagum–Butuan is not contracted, so the contracted-only route costs 54.9% more.
- **Does the MST change when diesel changes?** It can. Since D-052 the weight is (km × ₱/km + fee per trip) ÷ payload, so a diesel change scales the km part but not the fees, and the edge order may shift. If every fee were 0, every weight would be km × the same factor and the MST would never change.
- **Why is the cheapest route not always the shortest?** Corridor fees are per trip and differ by corridor, so a short corridor with a high fee can cost more than a longer one (raise the Tagum–Butuan fee in the demo to show it).
- **Did you use built-in dicts/heapq/networkx?** No. The data-structure files use our own lists and linked lists, `scripts/check_restrictions.py` checks forbidden imports and dict/set use, and `sorted()` is instructor-approved (D-023). The UI libraries (Streamlit, folium) only draw; they never compute paths, trees or hashes (D-035).
- **Time complexity** (V = 15 nodes, E = 22 edges, n = keys):
  - Kruskal: O(E log E) for the sort plus about O(E·α(V)) for union-find, so O(E log E).
  - Union-find `find`/`union`: amortized almost O(1) (inverse Ackermann).
  - Dijkstra with binary heap + lazy deletion: O((V + E) log E) = O(E log V).
  - Route comparison: two Dijkstra runs + building the subgraph, so O(E log V). Cheapest supplier: one Dijkstra + sort of 3 suppliers.
  - Heap push/pop: O(log n).
  - Hash table put/get/remove: O(1) average, O(n) worst case (all keys in one chain). A resize is O(n) but rare, so amortized O(1).
  - Connectivity (BFS): O(V + E).

---

## 4. Before-demo checklist

- [ ] **U2**: verify every corridor km in Google Maps, set `verified=true` in `data/edges.csv` (the Lead lists the `verified=false` rows in L2).
- [ ] **U3**: set the current DOE Mindanao diesel price in `data/config.json`.
- [ ] **Rate sources (U17–U20, RM9):** verify `data/trucks.csv` (payload, km/L, maintenance ₱/km, drivers, helpers), `data/crew_rates.csv` (daily rates, meal allowances), `data/corridor_fees.csv` (replace the 100/150/250 "estimate" fees with known tolls/fees) and speed/hours in `data/config.json`; note where each number came from and set `verified=true`.
- [ ] Re-check the §1 numbers (₱4,278.61, ₱22,885.71, Recommend-truck totals, +54.9%) after any data change, and confirm the Tagum–Butuan fee change still moves the route.
- [ ] Open the app once in a fresh tab to confirm the intro plays (and `?intro=off` is not in the URL).
- [ ] Re-run `python3 main.py --selftest` (exit 0), `python3 -m unittest discover -s tests -t . -v` and `python3 scripts/check_restrictions.py`. Update the ₱/km numbers in §1 and §3 of this file from the new output.
- [ ] Check that Davao → Butuan and CDO → Koronadal still show a contracted-only route that differs from the cheapest. If not, choose another pair (the self-test prints one).
- [ ] Write down the real bucket numbers for `davao`, `Davao Main Supply` and one collision chain.
- [ ] Lead: commit and tag `demo-ready`, then push.
- [ ] Record a backup screen video of the full 5-minute flow and keep it on the laptop.
- [ ] Laptop: charged, notifications off, terminal already in the project root, internet checked (OpenStreetMap tiles load online, D-029/D-045).
