# INTERFACES — module contracts

Owner: `project-manager` (edits only via a logged decision). Providers must implement exactly these names; consumers may rely only on these names.
All imports are absolute from the project root, e.g. `from src.graph import Graph`. Run everything from the project root.

---

## §1 `src/data_loader.py` (dev-core)
```python
class DataError(Exception): ...            # message includes file name and line number

class NodeRecord:                          # plain class (dataclass allowed)
    name: str                              # facility display name, unique
    node_type: str                         # "Supplier" | "Branch" | "Depot" | "Project site"
    city: str
    province: str
    lat: float
    lon: float
    materials: list[str]                   # parsed from ';'-separated column
    stock_capacity_tons: float

class EdgeRecord:
    from_name: str
    to_name: str
    distance_km: float
    verified: bool

class CostConfig:
    diesel_price_php_per_liter: float
    truck_km_per_liter: float
    other_cost_php_per_km: float
    payload_tons: float

def load_nodes(path: str) -> list[NodeRecord]
def load_edges(path: str) -> list[EdgeRecord]
def load_config(path: str) -> CostConfig

class CorridorShape:                                                       # changed in D-030
    from_name: str                                                         # changed in D-030
    to_name: str                                                           # changed in D-030
    coordinates: list[tuple[float, float]]   # (lat, lon) points along the road, endpoints included  # changed in D-030
    source_km: float | None                  # road km reported by OSRM, for comparison only         # changed in D-030
def load_corridor_shapes(path: str) -> list[CorridorShape]   # missing file -> [] (app draws straight lines)  # changed in D-030
```
File formats:
- `data/nodes.csv` header: `name,node_type,city,province,lat,lon,materials,stock_capacity_tons`
- `data/edges.csv` header: `from_name,to_name,distance_km,verified` plus optional `via`  (`verified` is `true`/`false`; `from_name`/`to_name` must equal a `name` (facility name) in `nodes.csv`, not the city)
- `edges.csv` optional column `via` = `"lat,lon;lat,lon"` waypoints, used **only** by `tools/fetch_road_geometry.py` to force the intended road; empty or absent = none; ignored by the app's costs  # changed in D-030
- `data/corridor_shapes.geojson`: GeoJSON FeatureCollection, one LineString per corridor, properties `from_name`, `to_name`, `source_km`. GeoJSON stores `[lon, lat]`; `load_corridor_shapes` converts to `(lat, lon)`. Written only by `tools/fetch_road_geometry.py`  # changed in D-030
- `data/config.json` keys: the four `CostConfig` fields, plus optional `"_notes"` (ignored)

## §2 `src/cost_model.py` (dev-core)
```python
def cost_per_ton(distance_km: float, config: CostConfig) -> float   # rounded to 2 dp; raises ValueError on non-positive inputs
```

## §3 `src/hash_table.py` (dev-core) — NO dict/set inside
```python
class ChainNode:          # singly linked list node: key, value, next
class HashTable:
    def __init__(self, capacity: int = 31)        # capacity is rounded up to a prime, skipping 37 (= base)  # changed in D-022
    @staticmethod
    def normalize_key(name: str) -> str           # strip, collapse inner whitespace, lowercase
    def hash_key(self, key: str) -> int           # polynomial rolling hash (base 37) mod capacity, on normalized key  # changed in D-022
    def put(self, name: str, value) -> None       # insert or overwrite; resizes to next prime ≥ 2×capacity (never 37) when load factor > 0.75  # changed in D-022
    def get(self, name: str)                      # value or None
    def contains(self, name: str) -> bool
    def remove(self, name: str) -> bool
    def size(self) -> int
    def capacity(self) -> int
    def load_factor(self) -> float
    def locate(self, name: str) -> tuple[int, int] | None   # (bucket_index, position_in_chain) for the demo
    def bucket_lengths(self) -> list[int]         # chain length per bucket, for the collision view
    def keys(self) -> list[str]                   # original (non-normalized) names, any order
```

## §4 `src/graph.py` (dev-core) — NO dict/set inside
```python
class Edge:
    u: int; v: int                     # node indices, u < v
    weight: float                      # ₱/ton
    distance_km: float
    edge_id: int                       # position in edge_list(); preserved by copy() and subgraph_from_edges()  # changed in D-030

class Graph:                           # undirected, weighted, adjacency lists indexed by node index
    def add_node(self, name: str) -> int                         # returns new index (0, 1, 2, ...)
    def add_edge(self, u: int, v: int, weight: float, distance_km: float) -> Edge   # rejects self-loops and duplicates (ValueError)
    def node_count(self) -> int
    def edge_count(self) -> int
    def name_of(self, index: int) -> str
    def neighbors(self, u: int) -> list[tuple[int, Edge]]        # (neighbor_index, edge)
    def edge_list(self) -> list[Edge]                            # each undirected edge once
    def set_weight(self, edge: Edge, new_weight: float) -> None  # only ever called on a fresh copy (D-018)
    def copy(self) -> "Graph"                                    # deep copy: new Edge objects, same indices  # changed in D-018
    def is_connected(self) -> bool                               # own BFS/DFS using lists
    def subgraph_from_edges(self, edges: list[Edge]) -> "Graph"  # same nodes/indices, only these edges
```

## §5 `src/network.py` (dev-core)
```python
class NodeInfo:                        # value stored in the HashTable
    index: int
    record: NodeRecord

class Network:
    graph: Graph
    lookup: HashTable                  # normalized facility name OR city -> NodeInfo (city keys share the  # changed in D-024
                                       # facility's NodeInfo; facility names win; "X City" also as "X")  # changed in D-024
    nodes: list[NodeRecord]            # nodes[i] is graph node i
    edges: list[EdgeRecord]
    config: CostConfig
    shapes: list[list[tuple[float, float]] | None]   # indexed by edge_id; None = no real shape (list, no dict)  # changed in D-030
    def find(self, name: str) -> NodeInfo | None                 # goes through lookup; accepts facility or city name  # changed in D-024
    def indices_of_type(self, node_type: str) -> list[int]
    def reweighted(self, config: CostConfig) -> "Network"         # NEW Network: same nodes/lookup, copied graph with
                                                                 # weights from cost_model; self is unchanged  # changed in D-018
                                                                 # shapes carried over unchanged  # changed in D-030
    def shape_of(self, edge: Edge) -> list[tuple[float, float]]  # (lat, lon) real road shape if loaded, otherwise the  # changed in D-030
                                                                 # two endpoint coordinates (straight-line fallback)  # changed in D-030

def build_network(data_dir: str = "data") -> Network             # raises DataError if unknown node in edges or graph not connected
                                                                 # also loads data/corridor_shapes.geojson via load_corridor_shapes;  # changed in D-030
                                                                 # missing file or unmatched corridor -> straight-line fallback  # changed in D-030
```
Note (D-030): a shape is matched to its edge by `from_name`/`to_name` (either direction); if the stored coordinates run B→A for edge A–B, `shape_of` returns them in the edge's u→v order. Shapes never affect weights.
Note (D-024, no signature change): `lookup.size()`, `keys()` and `bucket_lengths()` count facility **and** city keys (34 on real data). Code that needs the 15 nodes must use `network.nodes` / `graph.node_count()`, never `lookup.keys()`. To show where a typed name lives, call `lookup.locate(query)` with the typed text, not `info.record.name`. `edges.csv` still references facility names only (§1).

## §5a `src/serializers.py` (dev-core) — added in D-018
Converts results to JSON-ready plain data (dicts/lists allowed here; this file is not a data-structure file).
```python
def node_to_json(info: NodeInfo) -> dict          # name, type, city, province, lat, lon, materials, stock_capacity_tons, index
def edge_to_json(graph: Graph, edge: Edge) -> dict  # from, to, weight_php_per_ton, distance_km
                                                    # + "edge_id" (int) and "shape" (list of [lat, lon]; straight line if none)  # changed in D-030
                                                    # "shape" needs the Network: signature becomes  # changed in D-030
                                                    # edge_to_json(graph, edge, network: Network | None = None); network_to_json passes it;  # changed in D-030
                                                    # without a network (Graph has no coordinates), "shape" = []  # changed in D-030
def network_to_json(network: Network) -> dict     # {"nodes": [...], "edges": [...], "config": {...}}
def mst_to_json(graph: Graph, mst: MSTResult) -> dict
def path_to_json(graph: Graph, path: PathResult) -> dict
def comparison_to_json(graph: Graph, comparison: RouteComparison) -> dict
def lookup_to_json(network: Network, name: str) -> dict | None   # includes bucket_index and chain_position
```
Uses only attribute access on algorithm results, so it does not import `src.kruskal`/`src.routing` at module level (type hints under `TYPE_CHECKING`).

Note (Phase 2, no signature change): the implemented functions return these extra keys, which consumers may rely on:
- `path_to_json` adds `node_indices` (list of int, same order as the node names).
- `mst_to_json` adds `steps` (the Kruskal step records, for the D-015a step-through).
- `lookup_to_json` adds `query` (the name as typed), `normalized_key` (output of `HashTable.normalize_key`) and `capacity` (table capacity, for the D-015c bucket view).
- D-024: `lookup_to_json` also adds `matched_key_kind`: `"facility"` if the normalized query equals the normalized facility name, else `"city"`. `bucket_index`/`chain_position` are for the typed key.  # changed in D-024

## §6 `src/union_find.py` (dev-algorithms)
```python
class UnionFind:
    def __init__(self, size: int)
    def find(self, x: int) -> int          # with path compression
    def union(self, a: int, b: int) -> bool  # union by rank; False if already same set
```

## §7 `src/kruskal.py` (dev-algorithms)
```python
class KruskalStep:
    edge: Edge
    accepted: bool
    reason: str            # "added" | "would form a cycle"
    running_total: float

class MSTResult:
    edges: list[Edge]
    total_cost: float      # sum of weights (₱/ton)
    total_distance_km: float
    steps: list[KruskalStep]

def kruskal_mst(graph: Graph) -> MSTResult        # raises ValueError if graph not connected
```
Edge ordering: by weight, tie-break by (u, v), using built-in `sorted()` (allowed by the instructor, D-023).  # changed in D-023

## §8 `src/min_heap.py` (dev-algorithms) — NO heapq, NO dict/set
```python
class MinHeap:
    def push(self, priority: float, item) -> None
    def pop(self) -> tuple[float, object]    # IndexError if empty
    def peek(self) -> tuple[float, object]
    def is_empty(self) -> bool
    def __len__(self) -> int
```

## §9 `src/dijkstra.py` (dev-algorithms)
```python
def dijkstra(graph: Graph, source: int) -> tuple[list[float], list[int]]
    # dist[i] (math.inf if unreachable), prev[i] (-1 if none). Lazy-deletion with MinHeap.

class PathResult:
    node_indices: list[int]      # source ... target
    edges: list[Edge]            # in order
    total_cost: float            # ₱/ton
    total_distance_km: float

def reconstruct_path(graph: Graph, prev: list[int], dist: list[float], source: int, target: int) -> PathResult | None
def shortest_path(graph: Graph, source: int, target: int) -> PathResult | None
```

## §10 `src/routing.py` (dev-algorithms)
```python
class RouteComparison:
    cheapest: PathResult              # full graph
    contracted_only: PathResult       # MST subgraph
    extra_cost: float                 # contracted - cheapest (≥ 0)
    extra_percent: float

def compare_routes(graph: Graph, mst: MSTResult, source: int, target: int) -> RouteComparison
def cheapest_supplier(graph: Graph, destination: int, supplier_indices: list[int]) -> list[tuple[int, PathResult]]
    # all suppliers sorted cheapest first (one Dijkstra run from destination; paths reversed to supplier→destination)
def order_total(path: PathResult, tons: float) -> float
```

## §11 UI — Streamlit dashboard (dev-ui)  # changed in D-028 (replaces the Tkinter GUI section; D-029, D-033, D-034, D-036, D-037)
Old Tkinter contracts (`CanvasView`, `run_app`, `build_fake_network`) are removed; see tag `tkinter-final`.  # changed in D-028

**Structure**  # changed in D-028
```
main.py                     CLI only: python3 main.py --selftest -> headless check, exit code 0/1 (no GUI launch)
streamlit_app.py            entry point: st.set_page_config(page_title="ProVision 2.0", layout="wide"),
                            branding header, st.navigation([...st.Page...]).run()
app_pages/overview.py       Overview
app_pages/network_map.py    Network Map
app_pages/contracted.py     Contracted Network (MST)
app_pages/route_planner.py  Route Planner (+ Cheapest supplier tab)
app_pages/node_lookup.py    Node Lookup (+ hash table view)
app_pages/settings.py       Settings
ui/state.py                 cached base network, current network/config, MST, selections
ui/map_view.py              folium map builders
ui/theme.py                 colours, node styles, legend HTML, branding header
ui/formatters.py            peso(), km(), percent(), tons() — pure
tests/test_ui_logic.py      unit tests for pure ui/ helpers
tests/test_app_pages.py     every page runs under streamlit.testing.v1.AppTest with no exception
```

**`ui/state.py`**  # changed in D-028
```python
def get_base_network() -> Network                 # @st.cache_resource, build_network("data")
def get_cost_config() -> CostConfig               # st.session_state, defaults from the base network
def set_cost_config(config: CostConfig) -> None
def get_network() -> Network                      # base.reweighted(current config), cached per config values
def get_mst() -> MSTResult                        # kruskal_mst on get_network().graph, cached per config values
def get_selected_node() -> str | None             # last clicked/searched node name  # changed in D-033
def set_selected_node(name: str | None) -> None   # changed in D-033
def set_route_prefill(source: str | None, destination: str | None) -> None   # changed in D-033
```

**`ui/map_view.py`**  # changed in D-029
```python
def build_base_map(network, tiles: str = "CartoDB positron") -> folium.Map   # centre ~ (7.6, 124.9), zoom 7, fit bounds
def add_corridors(fmap, network, edges, style: str) -> None   # style: "all" | "dimmed" | "mst" | "kruskal_current_ok" | "kruskal_current_rejected"  # changed in D-036
def add_nodes(fmap, network, selected: str | None = None) -> None
def add_route(fmap, network, path, style: str) -> None        # "route" = AntPath orange; "contracted" = dashed steel blue
def add_legend(fmap) -> None
```
Every corridor is drawn with `network.shape_of(edge)` (D-030). Node tooltip = the exact node name (used to resolve clicks through `network.find`, D-033). Corridor tooltip: `"<A> – <B> · <km> km · ₱<cost>/ton"`.

**Map styles**  # changed in D-029, D-034
| Element | Style |
|---|---|
| Supplier | marker, steel blue, Font Awesome `industry` |
| Branch | marker, green, `store` |
| Depot | marker, orange, `warehouse` |
| Project site | marker, red, `helmet-safety` (fall back to `flag` if missing) |
| Corridor (all) | grey #9AA5B1, weight 3 |
| Contracted (MST) | steel blue #1F4E79, weight 6 |
| Cheapest route | safety orange #F28C28, weight 7, animated AntPath |
| Contracted-only route | steel blue, dashed, weight 5 |
| Selected node | larger marker + popup open |

**UI rules (D-035):** the UI never computes paths, spanning trees or hashes; it calls `build_network`, `network.find`, `network.reweighted`, `kruskal_mst`, `compare_routes`, `cheapest_supplier`, `order_total`, `compute_kpis` and draws the results. Every typed, selected or clicked node name goes through `network.find()`. Allowed imports: streamlit, folium, folium.plugins, streamlit_folium, branca, pandas, json, math, src.*, ui.*. No network calls from Python.

## §12 Fake graph for parallel work (dev-algorithms)
`tests/fake_graph.py` provides `FakeGraph` and `FakeEdge` with exactly the `Graph`/`Edge` methods algorithms use: `node_count`, `neighbors`, `edge_list`, `name_of`, `is_connected`, `subgraph_from_edges`. Once `src/graph.py` exists, the same tests also run against the real `Graph`. `FakeEdge` also gets `edge_id` (task R4).  # changed in D-030

## §13 `src/metrics.py` (dev-algorithms) — new  # changed in D-032
```python
class NetworkKpis:                     # changed in D-032
    node_count: int
    corridor_count: int
    all_corridors_cost: float      # sum of every corridor's ₱/ton
    contracted_cost: float         # MST total
    savings: float                 # all - contracted
    savings_percent: float
    average_cost_per_ton: float    # mean corridor weight
    contracted_km: float
def compute_kpis(graph: Graph, mst: MSTResult) -> NetworkKpis   # changed in D-032
```
Standard library only, no dict/set (D-035). The "current diesel price" KPI is read by the UI from `network.config`, not from `NetworkKpis`. `savings_percent` = savings ÷ all_corridors_cost × 100.
