# DEMO SCRIPT — Mindanao Construction Supply Network Mapping System

> Note: Owner `project-manager` (task P1). This is the 5-minute live-demo flow, plain-language notes on how to explain every code file, likely instructor questions, and a before-demo checklist. All ₱ numbers below were worked out from the code and the current data files, **not** from a run of the app. They assume the **placeholder** diesel price ₱60.00/L and the **unverified** km in `data/edges.csv` (D-016). Once U2 (verify km) and U3 (real diesel price) are done, every ₱ and km figure changes. Re-run `python3 main.py --selftest` and copy the new numbers into this file. Bucket numbers are marked "(read from screen)" because they depend on the hash of each name.

---

## 1. Five-minute demo flow

Start: `python3 main.py` from the project root. The window title ends in `[real data: data/]`.

### 0:00–0:30 Network tab: the problem
- Say: "A construction company in Mindanao has 3 suppliers, 5 branches, 3 depots and 4 project sites. These are 15 locations and 22 possible road corridors."
- Point at the legend: blue square = Supplier, green circle = Branch, orange diamond = Depot, red triangle = Project site. Nodes are placed by latitude/longitude, so the map looks like Mindanao.
- Click **Show summary**: Nodes 15, Corridors 22, Connected yes, Diesel ₱60.00/L.
- Switch **Edge labels show** to *Distance (km)* and back to *Cost (₱/ton)*. Say: "Each corridor's weight is the fuel-based cost to move one ton: km × (diesel ÷ km/L + other ₱/km) ÷ payload. At ₱60 diesel that is about ₱2.81 per ton per km."

### 0:30–1:30 Contracted tab: Kruskal MST
- Click **Compute contracted network**. 14 thick teal corridors; the other 8 are dimmed.
- Results: `CONTRACTED CORRIDORS (Kruskal MST): 14 of 22`, `Total network cost: ₱5,071.21/ton`, `Total length: 1,805.0 km`.
- Say: "These are the corridors we put under long-term contract. They connect all 15 locations at the lowest total cost. A tree with 15 nodes always has 14 edges."
- Click **Reset**, then **Step** two or three times, then **Play** (one step every 1.2 s, 22 steps, about 26 s; click **Pause** to talk).
  - Yellow = the edge being considered now, teal = added, red dashed = rejected.
  - First rejection is step 11: *Davao Main Supply – General Santos Supply Yard* (150 km). Say: "Both ends are already connected through Kidapawan, Cotabato and Koronadal, so adding it would make a cycle. Union-find detects that."
  - End: `Done: 14 corridors added, 8 rejected.` `Total network cost: ₱5,071.21/ton`.

### 1:30–2:45 Route tab: Dijkstra + comparison (D-002)
- Supplier **Davao Main Supply**, Delivery type **Branch restock**, Destination **Butuan Branch**, Order **10** tons, click **Find cheapest route**.
  - Cheapest (magenta arrows): Davao Main Supply → Tagum Branch → Butuan Branch, **₱842.85/ton, 300.0 km**, order **₱8,428.50**.
  - Contracted only (dashed dark teal): Davao → Valencia Depot → Cagayan de Oro Supply Hub → Butuan, **₱1,306.44/ton** (+₱463.59, **+55.0%**), 465.0 km.
  - Say: "The cheapest network is not the cheapest route. Tagum–Butuan is not contracted, so using only contracted corridors costs 55% more for this order."
- Second example (this is also the self-test's sample route): Supplier **Cagayan de Oro Supply Hub**, Destination **Koronadal Branch**, **Find cheapest route**.
  - Cheapest: CDO → Valencia → Davao → General Santos → Koronadal, **₱1,334.53/ton, 475.0 km**.
  - Contracted only: CDO → Valencia → Davao → Kidapawan → Cotabato → Koronadal, **₱1,727.87/ton** (+₱393.34, **+29.5%**), 615.0 km.
  - Leave this route selected. The diesel step at the end re-runs it.

### 2:45–3:15 Cheapest supplier (D-014a)
- Keep Destination **Koronadal Branch** and click **Find cheapest supplier for this destination**.
  - 1. **General Santos Supply Yard**: ₱154.52/ton, 55.0 km (₱1,545.20 for 10 t)
  - 2. Davao Main Supply: ₱575.95/ton, 205.0 km (₱5,759.50)
  - 3. Cagayan de Oro Supply Hub: ₱1,334.53/ton, 475.0 km (₱13,345.30)
- Say: "One Dijkstra run *from the destination* gives the cost from every supplier at once, because roads are two-way." The supplier dropdown switches to the winner.

### 3:15–4:15 Lookup tab: hash table (D-010, D-022, D-024)
- Type `davao` and press Enter. Result: `Matched key: "davao" (city) → Davao Main Supply`, then type, location, materials, capacity 5,000 tons, `Bucket __, position __ in its chain` (read from screen).
- Type `Davao Main Supply`. Result: `Matched key: "Davao Main Supply" (facility name) → ...`, with a **different** bucket (read from screen). Say: "Both keys are stored in the same table and point to the same record, but they hash to different buckets."
- Type `  CAGAYAN   de oro ` to show that case and extra spaces are ignored.
- Click any node on the map. It jumps to Lookup using the facility name.
- Click **Show hash buckets**: `Capacity: 67 buckets`, `Keys stored: 34` (15 facility + 15 city + 4 short forms such as "Davao"), `Load factor: 0.51`, used/empty buckets and longest chain (read from screen). The bucket of the last lookup is marked `>>` and highlighted.
- Point at a line with `(2)` or more, e.g. `[nn] (2) A → B`. Say: "That is a collision. Both keys hashed to the same bucket, so they are chained in a linked list. The table started at 31 buckets and resized to 67, the next prime ≥ 62, when the load factor went over 0.75."

### 4:15–5:00 Settings tab: diesel change (D-014b, D-018)
- Change Diesel price from `60.00` to `70`, click **Recompute**.
  - `Diesel price set to ₱70.00/L. Weights recomputed.`
  - `New contracted network cost: ₱5,415.00/ton` (at ₱70 every corridor costs exactly ₱3.00/ton/km, so 1,805 km × 3).
  - The last route (CDO → Koronadal) is re-run: cheapest **₱1,425.00/ton**, contracted only **₱1,845.00/ton** (+₱420.00, +29.5%).
- Say: "Recompute builds a **new** network with new weights. The old one is never changed. Then the MST and the last route are computed again."
- If asked why the MST did not change: every weight is km × the same factor, so a diesel change scales all weights equally and their order stays the same. Only the ₱ values change. The tree would change only if corridors had different cost factors, e.g. tolls on some roads.
- Close: "MST for long-term contracts, Dijkstra for daily orders, hash table for instant lookup, all built by hand."

---

## 2. How to explain each file

**main.py**
- Program entry point. `python3 main.py` opens the window. `--fixtures` uses a small fake network. `--selftest` runs without a window.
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
- `locate` returns (bucket, position in chain), and `bucket_lengths`/`keys` feed the bucket view. These exist only so the demo can show the hashing.

**src/graph.py**
- Undirected weighted graph stored as adjacency lists: `_adjacency[i]` is a list of (neighbour, Edge). The same `Edge` object sits in both endpoints' lists.
- Rejects self-loops and duplicate corridors. `is_connected` is a breadth-first search that uses a list plus a moving `head` index as the queue.
- `copy` and `subgraph_from_edges` build new graphs with the same node numbers. The diesel change uses `copy`, and the "contracted only" route uses `subgraph_from_edges`.

**src/network.py**
- Puts everything together. `build_network` loads the files, gives each facility a graph index, stores it in the hash table, then resolves every edge's two names **through the hash table** and computes its ₱/ton weight.
- It checks that the graph is connected, and only then adds city keys ("Davao City", "Davao", ...) pointing to the same record. That way `edges.csv` must still use facility names (D-027), and a facility name always beats a city.
- `find(name)` is the single lookup path for everything the user types or picks. `reweighted(config)` returns a **new** Network for a new diesel price and never edits the old one.

**src/serializers.py**
- Not used by the Tkinter app. It turns results (network, MST with steps, routes, lookup) into plain dicts/lists that `json.dumps` accepts, ready for a future web version (D-018).
- `lookup_to_json` also says whether the typed key was a facility or a city and where it sits in the table.

**src/union_find.py**
- Disjoint sets for Kruskal. `parent[x]` points up a tree, and the root names the set.
- `find` uses path compression: after finding the root, every node on the way is pointed straight at it. `union` uses union by rank: the shorter tree hangs under the taller one.
- `union` returns False when both nodes are already in the same set. For Kruskal, that means the edge would form a cycle.

**src/kruskal.py**
- Sorts all corridors from cheapest to most expensive (built-in `sorted()`, allowed by the instructor, D-023; ties broken by node numbers).
- Goes through them in order: if `union` succeeds, the corridor is added. Otherwise it is rejected as "would form a cycle". Every decision is saved as a `KruskalStep` with a running total for the step-through.
- If it ends with fewer than n−1 edges, the graph was not connected and it raises `ValueError`.
- (The section comment still mentions the old D-012 merge-sort fallback, which is no longer needed.)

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

**src/canvas_view.py**
- Draws the map on the Tkinter Canvas. `project_point` turns lat/lon into x/y with one scale for both axes so Mindanao keeps its shape. y is flipped because screen y grows downwards.
- Redraws everything from the current state (MST edges, Kruskal step, routes, selected node). That is simple and fast for 15 nodes.
- Edges are matched by (smaller index, larger index), so highlights still work on copied graphs after a diesel change. `node_at` finds the clicked node within 14 pixels.

**src/gui.py**
- The top half is pure logic with no Tkinter: dropdown filtering, input parsing, all result text (`format_*`), the bucket view and `AppSession`, which holds the current network, MST and last route. This half is unit-tested.
- The bottom half, `SupplyNetworkApp`, builds the five tabs (Network, Contracted, Route, Lookup, Settings) and the results box, and connects every button to an `on_..._clicked` handler.
- Every selected or typed name goes through `network.find` (the hash table). Play uses `root.after` to show one Kruskal step every 1.2 s.
- Errors (bad tons, bad diesel price) are shown in the results box instead of crashing the app.

**src/gui_fixtures.py**
- A small fake network (7 nodes, 9 edges) with stand-in "algorithms" so the GUI could be built before the real core existed. It is only used with `--fixtures`.
- It is not graded code. The real Kruskal, Dijkstra and hash table are in their own files.

---

## 3. Likely instructor questions

- **Why Kruskal and not Prim?** We already have a list of all corridors, the graph is sparse (22 edges), and Kruskal is "sort, then add if no cycle", which is easy to show step by step. Prim would need a second priority queue. Both give a minimum spanning tree.
- **How does Kruskal know an edge makes a cycle?** Union-find: if both ends already have the same root, they are already connected, so the edge would close a loop.
- **Why lazy deletion in Dijkstra?** A heap cannot cheaply lower the priority of an item it already holds (decrease-key needs a position map). So we push the new, cheaper entry and skip old ones when they are popped (`done[u] or cost > dist[u]`). It stays correct, and the heap holds at most about E entries.
- **Why a prime capacity and base 37?** A prime capacity has no common factors with the base and with patterns in the keys, so keys spread more evenly. 37 is a prime larger than the alphabet size. The capacity must never equal the base: with base 31 and capacity 31, `31 mod 31 = 0`, so only the last letter mattered and 15 names fell into just 6 buckets, with a chain of 5 (D-021/D-022). That is why the table skips 37 (e.g. `HashTable(32)` gets 41).
- **How are collisions handled?** Separate chaining. Each bucket is a linked list, and a new key is added at the tail. `get` walks the chain and compares normalized keys. When keys ÷ buckets > 0.75 the table grows to the next prime ≥ 2× and rehashes, so chains stay short.
- **Why is the MST not the cheapest route?** The MST minimizes the total cost of connecting everyone, not the cost between one pair. Davao → Butuan via Tagum is ₱842.85/ton, but Tagum–Butuan is not contracted, so the contracted-only route is ₱1,306.44 (+55%).
- **Why does the MST stay the same when diesel changes?** Every weight is km × the same factor, so the order of the edges does not change. Only the ₱ values change.
- **Did you use built-in dicts/heapq/networkx?** No. The data-structure files use our own lists and linked lists, `scripts/check_restrictions.py` checks forbidden imports and dict/set use, and `sorted()` is instructor-approved (D-023).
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
- [ ] Re-run `python3 main.py --selftest` (exit 0), `python3 -m unittest discover -s tests -t . -v` and `python3 scripts/check_restrictions.py`. Update the ₱/km numbers in §1 and §3 of this file from the new output, and pick a new diesel test value for the 4:15 step.
- [ ] Check that Davao → Butuan and CDO → Koronadal still show a contracted-only route that differs from the cheapest. If not, choose another pair (the self-test prints one).
- [ ] Do a full click-through at the real projector/laptop resolution (window is 1340×680, made for 1366×768). Check that labels, the legend and the results box are readable.
- [ ] Write down the real bucket numbers for `davao`, `Davao Main Supply` and one collision chain.
- [ ] Lead: commit and tag `demo-ready`, then push.
- [ ] Record a backup screen video of the full 5-minute flow and keep it offline on the laptop.
- [ ] Laptop: charged, notifications off, terminal already in the project root, app tested offline.
