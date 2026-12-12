# DEMO SCRIPT — ProVision 2.0 · Mindanao Construction Supply Network Mapping System

> Note: Owner `project-manager` (tasks P1, P2). The old Tkinter demo flow and Tkinter file notes were removed by D-038 (recoverable from git tag `tkinter-final`). Still valid below: plain-language notes for the core files, likely instructor questions and a before-demo checklist. All ₱ numbers were worked out from the code and the current data files, **not** from a run of the app. They assume the **placeholder** diesel price ₱60.00/L and the **unverified** km in `data/edges.csv` (D-016). Once U2 (verify km) and U3 (real diesel price) are done, every ₱ and km figure changes. Re-run `python3 main.py --selftest` and copy the new numbers into this file.

---

## 1. Five-minute demo flow

**Streamlit demo flow — to be written in V3 (task P2).**

Planned order (SPEC §6, D-032): Overview → Network Map click → Contracted Network slider → Route Planner + comparison → Cheapest supplier → Node Lookup + hash table view → Settings diesel change.

Reference numbers still valid for the core (placeholder data, ₱60/L):
- Contracted network (Kruskal MST): 14 of 22 corridors, **₱5,071.21/ton**, 1,805.0 km. First rejection is step 11: Davao Main Supply – General Santos Supply Yard (would form a cycle).
- Davao Main Supply → Butuan Branch: cheapest via Tagum **₱842.85/ton, 300.0 km**; contracted only via Valencia and Cagayan de Oro **₱1,306.44/ton** (+₱463.59, +55.0%).
- Cagayan de Oro Supply Hub → Koronadal Branch (self-test route): cheapest **₱1,334.53/ton, 475.0 km**; contracted only **₱1,727.87/ton** (+₱393.34, +29.5%).
- Cheapest supplier for Koronadal Branch: General Santos ₱154.52, Davao ₱575.95, Cagayan de Oro ₱1,334.53 (per ton).
- Lookup: 34 keys (15 facility + 15 city + 4 short forms), capacity 67, load factor 0.51.
- Diesel ₱60 → ₱70: contracted cost ₱5,415.00/ton (1,805 km × ₱3.00); CDO → Koronadal cheapest ₱1,425.00, contracted only ₱1,845.00 (+29.5%). The MST itself does not change.

---

## 2. How to explain each file

Notes for the new Streamlit files (`streamlit_app.py`, `app_pages/*`, `ui/*`, `src/metrics.py`, `tools/fetch_road_geometry.py`) are added in P2.

**main.py**
- Command-line only: `python3 main.py --selftest` runs a check without any user interface.
- The self-test builds the network, checks it is connected, runs Kruskal (checks n−1 edges), one route comparison and the cheapest-supplier ranking, then prints `SELF-TEST PASSED` and exits 0 (1 on any error).
- `use_utf8_output` makes sure the ₱ sign prints on any console.

**src/data_loader.py**
- The only file that opens files. It reads `nodes.csv`, `edges.csv` and `config.json` into simple record objects (`NodeRecord`, `EdgeRecord`, `CostConfig`).
- Every problem (missing column, text where a number should be, unknown node type, non-positive value) raises `DataError` with the file name and line number, so bad data is easy to fix.
- Materials are written `cement;steel bars;...` and split on `;`.

**src/cost_model.py**
- One function, `cost_per_ton`. Diesel ÷ km per litre gives fuel ₱ per km. Adding other ₱ per km gives the truck's cost per km. Dividing by payload tons gives the cost per ton, and multiplying by distance gives the edge weight.
- Rejects zero or negative inputs (D-025) and rounds to 2 decimals.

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
- **Why is the MST not the cheapest route?** The MST minimizes the total cost of connecting everyone, not the cost between one pair. Davao → Butuan via Tagum is ₱842.85/ton, but Tagum–Butuan is not contracted, so the contracted-only route is ₱1,306.44 (+55%).
- **Why does the MST stay the same when diesel changes?** Every weight is km × the same factor, so the order of the edges does not change. Only the ₱ values change.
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
- [ ] Re-run `python3 main.py --selftest` (exit 0), `python3 -m unittest discover -s tests -t . -v` and `python3 scripts/check_restrictions.py`. Update the ₱/km numbers in §1 and §3 of this file from the new output.
- [ ] Check that Davao → Butuan and CDO → Koronadal still show a contracted-only route that differs from the cheapest. If not, choose another pair (the self-test prints one).
- [ ] Write down the real bucket numbers for `davao`, `Davao Main Supply` and one collision chain.
- [ ] Lead: commit and tag `demo-ready`, then push.
- [ ] Record a backup screen video of the full 5-minute flow and keep it on the laptop.
- [ ] Laptop: charged, notifications off, terminal already in the project root, internet checked (OpenStreetMap tiles load online, D-029/D-045).
