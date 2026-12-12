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

class TruckType:     truck_type: str; payload_tons: float; km_per_liter: float                 # changed in D-050
                     maintenance_php_per_km: float; drivers: int; helpers: int; verified: bool  # changed in D-050
class CrewRate:      role: str; daily_rate_php: float; meal_allowance_php_per_day: float; verified: bool   # changed in D-050
class CorridorFee:   from_name: str; to_name: str; fees: list[tuple[str, float]]   # (truck_type, ₱ per trip)  # changed in D-050
                     note: str; verified: bool                                                  # changed in D-050

class CostConfig:                                  # frozen/hashable values so the UI can cache per config
    diesel_price_php_per_liter: float
    average_speed_kph: float                       # default 40  # changed in D-051
    driving_hours_per_day: float                   # default 10  # changed in D-051
    planning_truck: str                            # truck used for the MST weights, default "10-wheeler"  # changed in D-052
    # removed: truck_km_per_liter, payload_tons, driver/tolls_fees/maintenance_php_per_km, truck_name,  # changed in D-050
    #          other_cost_php_per_km (all moved to the rate tables, §14)  # changed in D-050

def load_nodes(path: str) -> list[NodeRecord]
def load_edges(path: str) -> list[EdgeRecord]
def load_config(path: str) -> CostConfig           # DataError if a key is missing / non-positive  # changed in D-050
def load_trucks(path) -> list[TruckType]           # file order; DataError: empty, duplicate, non-positive, bad crew count  # changed in D-050
def load_crew_rates(path) -> list[CrewRate]        # must contain roles "Driver" and "Helper"  # changed in D-050
def load_corridor_fees(path, truck_types: list[str], corridors: list[EdgeRecord]) -> list[CorridorFee]  # changed in D-050
    # one fee column per truck: fee_<truck_type> with spaces/hyphens -> "_"; DataError naming the missing truck  # changed in D-050
    # column or the missing corridor row (either direction matches); fees >= 0  # changed in D-050
# removed: load_truck_types, config_for_truck  # changed in D-050
def load_outline(path) -> list[list[tuple[float, float]]]   # rings of (lat, lon); missing file -> []  # changed in D-055
    # the ONE outline for the intro and the 3D map's offline background; drawing only; mainland ring first  # changed in D-060
    # DataError naming the file: invalid JSON, no "rings" list, a ring under 4 points, a point that is not two  # changed in D-060
    # numbers, a ring that is not closed (last point must repeat the first)  # changed in D-060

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
- `data/config.json` keys: `diesel_price_php_per_liter`, `average_speed_kph` (40), `driving_hours_per_day` (10), `planning_truck` ("10-wheeler", must exist in `trucks.csv`), plus optional `"_notes"` (ignored). The D-042 keys `driver_php_per_km`, `tolls_fees_php_per_km`, `maintenance_php_per_km`, `truck_types`, `default_truck` are removed  # changed in D-050
- `data/trucks.csv` header: `truck_type,payload_tons,km_per_liter,maintenance_php_per_km,drivers,helpers,verified`  # changed in D-050
- `data/crew_rates.csv` header: `role,daily_rate_php,meal_allowance_php_per_day,verified` (rows Driver, Helper)  # changed in D-050
- `data/corridor_fees.csv` header: `from_name,to_name,fee_6_wheeler,fee_10_wheeler,fee_trailer,note,verified`; one row per `edges.csv` corridor (22), ₱ per trip; defaults 100 / 150 / 250, note "estimate", verified false  # changed in D-050
- `data/mindanao_outline.json`: `{"source": "Natural Earth 1:10m, public domain", "rings": [[[lat, lon], ...], ...]}`; written only by `tools/build_mindanao_outline.py`. Closed rings, mainland first. The only outline file: used by the intro and by the 3D map's offline background; not part of `Network`  # changed in D-055, D-060

## §2 `src/cost_model.py` (dev-core)
```python
def crew_cost_per_km(truck, rates, config) -> float      # rates.daily_crew_cost(truck) ÷ (average_speed_kph × driving_hours_per_day)  # changed in D-051
def edge_cost_per_ton(distance_km, from_name, to_name, truck_name, rates, config) -> float   # the weight formula  # changed in D-052
    # [km × (diesel ÷ km/L + maintenance ₱/km + crew ₱/km) + rates.fee(from, to, truck)] ÷ payload_tons; rounded to 2 dp;  # changed in D-052
    # ValueError on distance_km <= 0 or a non-positive rate; fee may be 0  # changed in D-052
class CostBreakdown:                                                         # changed in D-050
    truck_type: str; tons: float; trips: int; route_km: float; trip_days: int   # changed in D-050
    fuel_liters: float; fuel_cost: float                                     # changed in D-050
    driver_cost: float; helper_cost: float; meal_cost: float; crew_cost: float   # changed in D-051
    maintenance_cost: float; tolls_fees_cost: float                          # changed in D-050
    total_cost: float; cost_per_ton: float                                   # changed in D-050
def trip_breakdown(path_edges, network, tons, truck_name, rates, config) -> CostBreakdown   # changed in D-050
    # trips = ceil(tons ÷ payload); trip_days = ceil(route_km ÷ (speed × hours)) (0 when route_km = 0);  # changed in D-051
    # per trip: fuel = km ÷ km/L × diesel; maintenance = km × rate; crew = trip_days × daily crew cost (split into  # changed in D-050
    # driver / helper / meal); fees = Σ corridor fee for the truck (names via network.graph.name_of);  # changed in D-050
    # every per-trip amount × trips. Values NOT rounded. ValueError if tons <= 0.  # changed in D-050
def leg_breakdowns(path_edges, network, tons, truck_name, rates, config) -> list[CostBreakdown]   # changed in D-050
    # one per edge, in order; same trips and trip_days on every leg; crew split across legs by km share, so every  # changed in D-050
    # leg field sums to trip_breakdown's (assertAlmostEqual)  # changed in D-050
# removed: cost_per_ton(distance_km, config) and cost_breakdown(distance_km, tons, config) — keep cost_per_ton only  # changed in D-050
#   as a thin wrapper if an existing test still needs it  # changed in D-050
```
Note (D-042): `cost_model.py` must not import `src.graph` at module level for `Edge` (type hint under `TYPE_CHECKING`); it only reads `edge.distance_km`. Same for `Network` / `RateTables` (D-050).  # changed in D-050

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
    rates: RateTables                  # §14; carried over by reweighted() unless replaced  # changed in D-050
    truck_name: str                    # truck the current weights are for (build_network: config.planning_truck)  # changed in D-052
    # removed: truck_types (use rates.truck_names())  # changed in D-050
    shapes: list[list[tuple[float, float]] | None]   # indexed by edge_id; None = no real shape (list, no dict)  # changed in D-030
    def find(self, name: str) -> NodeInfo | None                 # goes through lookup; accepts facility or city name  # changed in D-024
    def indices_of_type(self, node_type: str) -> list[int]
    def reweighted(self, config, rates=None, truck_name=None) -> "Network"   # changed in D-052
                                                                 # NEW Network: same nodes/lookup, copied graph with weights from
                                                                 # cost_model.edge_cost_per_ton; rates/truck_name None -> keep self's;
                                                                 # self is unchanged (D-018); shapes carried over unchanged (D-030)  # changed in D-052
    def shape_of(self, edge: Edge) -> list[tuple[float, float]]  # (lat, lon) real road shape if loaded, otherwise the  # changed in D-030
                                                                 # two endpoint coordinates (straight-line fallback)  # changed in D-030

def build_network(data_dir: str = "data") -> Network             # raises DataError if unknown node in edges or graph not connected
                                                                 # also loads RateTables (build_rate_tables); weights use  # changed in D-052
                                                                 # config.planning_truck  # changed in D-052
                                                                 # also loads data/corridor_shapes.geojson via load_corridor_shapes;  # changed in D-030
                                                                 # missing file or unmatched corridor -> straight-line fallback  # changed in D-030
```
Note (D-030): a shape is matched to its edge by `from_name`/`to_name` (either direction); if the stored coordinates run B→A for edge A–B, `shape_of` returns them in the edge's u→v order. Shapes never affect weights.
Note (D-024, no signature change): `lookup.size()`, `keys()` and `bucket_lengths()` count facility **and** city keys (34 on real data). Code that needs the 15 nodes must use `network.nodes` / `graph.node_count()`, never `lookup.keys()`. To show where a typed name lives, call `lookup.locate(query)` with the typed text, not `info.record.name`. `edges.csv` still references facility names only (§1).

## §5a `src/serializers.py` (dev-core) — added in D-018
Converts results to JSON-ready plain data (dicts/lists allowed here; this file is not a data-structure file).
```python
def node_to_json(info: NodeInfo) -> dict          # name, type, city, province, lat, lon, materials, stock_capacity_tons, index
def edge_to_json(graph: Graph, edge: Edge, network: Network | None = None) -> dict  # changed in D-030, confirmed in D-039
    # from, to, weight_php_per_ton, distance_km
    # + "edge_id" (int) and "shape" (list of [lat, lon] from network.shape_of; straight line if no real shape)  # changed in D-030
    # network_to_json passes the network; without a network (Graph has no coordinates), "shape" = []  # changed in D-030
def network_to_json(network: Network) -> dict     # {"nodes": [...], "edges": [...], "config": {...}}
def mst_to_json(graph: Graph, mst: MSTResult) -> dict
def path_to_json(graph: Graph, path: PathResult) -> dict
def comparison_to_json(graph: Graph, comparison: RouteComparison) -> dict
def lookup_to_json(network: Network, name: str) -> dict | None   # includes bucket_index and chain_position
def breakdown_to_json(breakdown: CostBreakdown) -> dict          # every CostBreakdown field (D-050 fields), same names  # changed in D-050
def plan_to_json(network: Network, comparison: RouteComparison, tons: float, via: int | None = None) -> dict  # changed in D-050
    # {"source", "via" (name or None), "target", "tons", "truck" (network.truck_name),
    #  "config": {diesel, average_speed_kph, driving_hours_per_day, planning_truck},
    #  "route": path_to_json(cheapest), "legs": [{"from", "to", **breakdown_to_json(leg)} per leg_breakdowns],
    #  "breakdown": breakdown_to_json(trip_breakdown(cheapest edges)),
    #  "comparison": comparison_to_json(...) + "contracted_breakdown": breakdown_to_json(trip_breakdown(contracted edges))}
    # uses network.config, network.rates, network.truck_name; "legs" is flat for the plan CSV  # changed in D-050
def rate_tables_to_json(rates: RateTables) -> dict               # {"trucks": [...], "crew": [...], "fees": [...]}; each a  # changed in D-050
    # list of row dicts with exactly the CSV headers of trucks.csv / crew_rates.csv / corridor_fees.csv (for the zip download)  # changed in D-050
```
Uses only attribute access on algorithm results, so it does not import `src.kruskal`/`src.routing` at module level (type hints under `TYPE_CHECKING`).

Note (Phase 2, no signature change): the implemented functions return these extra keys, which consumers may rely on:
- `path_to_json` adds `node_indices` (list of int, same order as the node names).
- `mst_to_json` adds `steps` (the Kruskal step records, for the Kruskal slider, D-036).
- `lookup_to_json` adds `query` (the name as typed), `normalized_key` (output of `HashTable.normalize_key`) and `capacity` (table capacity, for the hash table view).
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
def route_via(graph: Graph, source: int, via: int, target: int) -> PathResult | None   # changed in D-041
    # shortest_path(source, via) + shortest_path(via, target), concatenated: node_indices without repeating via,
    # edges in order, total_cost/total_distance_km = sum of both halves. via == source or via == target -> same as
    # shortest_path(source, target). None if either half is unreachable. The path may revisit a node (allowed).
def compare_routes_via(graph: Graph, mst: MSTResult, source: int, via: int | None, target: int) -> RouteComparison  # changed in D-041
    # via=None -> exactly compare_routes(...). Otherwise cheapest = route_via on graph, contracted_only = route_via on
    # graph.subgraph_from_edges(mst.edges). Unreachable -> same behaviour as compare_routes.
```
Note (D-041): with a depot, the UI's cheaper-supplier tip calls `cheapest_supplier(graph, via, supplier_indices)` (the depot → destination half is the same for every supplier).

## §11 UI — single-page planner (dev-ui)  # changed in D-040 (D-041, D-042, D-043, D-044); multipage version superseded

**Files**  # changed in D-040
```
main.py                 CLI only: python3 main.py --selftest -> headless check, exit code 0/1
streamlit_app.py        the single page: calls the sections in order
ui/theme.py             palette, inject_global_css(), render_top_bar(), section_label(), card helpers
ui/state.py             cached network/MST per rates, plan inputs, generated plan, selected hub, layer
ui/map_view.py          build_map(network, layer, plan, mst, focus) + legend
ui/map3d.py             build_payload(...) (pure) + render_map3d(...) (mounts the 3D component)  # changed in D-057
ui/map3d.js             draws the payload with MapLibre GL JS (hub models with deck.gl, D-060); no routes, MST, lookups or costs;
                        only remote host: OpenFreeMap  # changed in D-058
ui/vendor/              MapLibre GL JS 6.22.0: maplibre-gl.mjs, maplibre-gl-worker.mjs, maplibre-gl.css; deck.gl 9.4.2:
                        deck.gl-9.4.2.min.js (hub models); licences; all unmodified  # changed in D-058, D-060
ui/plan_panel.py        the Plan a delivery panel + cost rates + Generate
ui/results.py           metric tiles, stacked cost bar, callouts, legs table, downloads
ui/network_plan.py      Kruskal expander
ui/under_the_hood.py    hash table + data files expander
ui/formatters.py        peso(), km(), tons(), percent() — pure
ui/intro.py             intro splash overlay (SVG + CSS) + footer "Replay intro" link  # changed in D-055
tests/test_ui_logic.py  unit tests for pure ui/ helpers
tests/test_app_pages.py AppTest: page loads; Generate with defaults gives results; search finds "  davao MAIN supply "; Use it swaps supplier
tests/test_intro.py     unit tests for ui/intro.py + intro AppTest (first run has overlay, second run not)  # changed in D-055
```
Ownership split for the D-050..D-055 build (two dev-ui agents, disjoint files): **dev-ui (intro)** owns `ui/intro.py`, `streamlit_app.py`, `tests/test_intro.py`; **dev-ui (rates)** owns every other `ui/*.py`, `main.py`, `tests/test_app_pages.py`, `tests/test_ui_logic.py`.  # changed in D-055
`app_pages/` and any sidebar module are deleted. Existing `ui/components.py` / `ui/logic.py` are folded into the files above (pure helpers may stay in `ui/logic.py` if `tests/test_ui_logic.py` uses them). Every file keeps its header comment and `# SECTION:` blocks.  # changed in D-040

**Key signatures**  # changed in D-040
```python
# ui/map_view.py
def build_map(network: Network, layer: str, plan: dict | None, mst: MSTResult,
              focus: str | None = None, height: int = 540) -> folium.Map
    # layer: "all" | "contracted" | "route"; plan = the stored plan (comparison + via) or None; focus = hub name to
    # centre/zoom on with its popup open
    # tiles: folium.Map(tiles="OpenStreetMap") — standard OSM tiles, attribution "© OpenStreetMap contributors"  # changed in D-045
    # kept visible; no CartoDB, no API key; softening is a CSS filter on .leaflet-tile-pane (ui/theme.py), not in Python  # changed in D-045
# ui/map3d.py  # changed in D-057 (build_deck, selected_hub_name and chart_key removed)
def build_payload(network: Network, layer: str, plan: dict | None, mst: MSTResult,  # changed in D-057
                  outline: list, focus: str | None = None) -> dict  # changed in D-057
    # layer / focus as in build_map. network, mst = the PLANNING-TRUCK ones, the same objects the stat strip uses  # changed in D-060
    # plan = state.current_plan() or None. It carries its own truck, network, MST and rates (D-052): the routes are  # changed in D-060
    #   read from plan["network"] and plan["comparison"], never from `network` (use current_plan()'s real key names)  # changed in D-060
    # outline = state.get_land_outline(). Pure: no st.* calls. json.dumps(payload) must work.
MODEL_URLS   # constant, keyed supplier / branch / depot / project_site: "app/static/models/<type>.glb"  # changed in D-049, kept by D-060
def model_scale(capacity, largest_capacity) -> float   # linear in stock_capacity_tons, 0.6 to 1.4 (as in D-049)  # changed in D-060
def render_map3d(payload: dict, height: int = 540, key: str = "main_map_3d") -> str | None  # changed in D-057
    # mounts the component; returns the exact facility name of the hub clicked in this rerun, else None.
    # The caller passes it to state.apply_map_click(), which resolves it with network.find().
def render_library() -> None   # mounts the drawing libraries; the page keeps calling it once 3D was opened  # changed in D-059
# Hub model-file contract (D-049) — tools/build_hub_models.py -> static/models/{supplier,branch,depot,project_site}.glb  # changed in D-049
#   glTF 2.0 binary (.glb, magic "glTF", version 2), single scene, one embedded buffer, no external URIs/textures;  # changed in D-049
#   Y-up, units = metres, origin at the base centre (model sits on y = 0), footprint ~1 x 1 unit (x and z in [-0.5, 0.5]),  # changed in D-049
#   front faces +Z; material 0 "main" has baseColorFactor = the node-type palette colour (baked in), accents  # changed in D-049
#   (roof, door, windows, bucket) in fixed neutral greys/dark; low-poly (< ~2,000 triangles each); valid accessors  # changed in D-049
#   (POSITION with min/max, NORMAL), indices UNSIGNED_SHORT or UNSIGNED_INT. Script: stdlib only, deterministic output,  # changed in D-049
#   run by hand: python3 tools/build_hub_models.py; never imported by the app.  # changed in D-049
# ui/state.py
def get_base_network() -> Network                 # @st.cache_resource, build_network("data") (planning truck, file rates)
def get_network(config: CostConfig) -> Network    # base.reweighted(config) with the planning truck + current rates  # changed in D-052
def get_mst(config: CostConfig) -> MSTResult      # kruskal_mst on the planning-truck network  # changed in D-052
# Rate-table edits (trucks / crew / fees overrides as lists of TruckType / CrewRate / CorridorFee) live in
# st.session_state; Generate applies them with base.rates.with_overrides(...); caching (if any) keys on a hashable
# fingerprint of the overrides (RateTables itself is not hashable). Delivery plans come from src.planner
# (plan_delivery / recommend_truck), never from UI-side cost formulas.  # changed in D-050
# plan inputs (source, via|None, delivery type, target, tons, diesel, truck, recommend on/off), generated plan,
# selected hub and layer live in st.session_state under keys defined as constants in ui/state.py  # changed in D-053
def get_land_outline() -> list                    # cached load_outline("data/mindanao_outline.json")  # changed in D-057, D-060
# "plan_id" (D-057): every newly stored plan gets a new int (1, 2, 3... per session, never reused), also for "Use it"
# and "Use this truck"; current_plan() returns it as plan["plan_id"]. Other reruns keep it.  # changed in D-057, D-060
# Removed with pydeck: the 3D chart remount counter of task RM10 (our component has no selection dimming).  # changed in D-060

# ui/intro.py  (dev-ui (intro))  # changed in D-055
INTRO_SHOWN_KEY = "intro_shown"                                              # session-state flag  # changed in D-055
def project(lat, lon, bbox, width, height, padding) -> tuple[float, float]   # pure; equirectangular, x scaled by cos(mid-lat)  # changed in D-055
def build_intro_svg(network, outline_rings) -> str                          # pure; returns the <svg> string  # changed in D-055
    # viewBox "0 0 1000 800"; hubs from network.nodes; corridors via network.shape_of(edge) simplified to <= 40 points;  # changed in D-055
    # MST glow paths from kruskal_mst(network.graph) (planning-truck network); per-element animation-delay inline;  # changed in D-055
    # outline_rings = [] -> outline step skipped (starts with hubs)  # changed in D-055
def intro_css() -> str                                                      # pure; returns the <style> block (timeline + reduced motion)  # changed in D-055
def render_intro(network) -> None                                           # st.html / st.markdown(unsafe_allow_html=True); no JS  # changed in D-055
def render_replay_link() -> None                                            # footer "Replay intro": sets INTRO_SHOWN_KEY False, reruns  # changed in D-055
# streamlit_app.py: unless st.query_params "intro" == "off" or INTRO_SHOWN_KEY is set: render_intro(network), set flag True;
# then the dashboard renders as before. Outline via load_outline("data/mindanao_outline.json") (only data_loader reads files).  # changed in D-055
```

**3D payload, Python → JavaScript** (passed as the component's `data`)  # changed in D-057

Plain dict/list/str/int/float/bool/None only. Every point is `[lon, lat]` (GeoJSON and MapLibre order). Every colour is a hex string. All display text is formatted in Python with `ui/formatters.py`; JavaScript inserts it with `textContent`, never as HTML. A **route is shown** exactly when `cheapest_route` is not None. "Plan network" = `plan["network"]` (the plan's truck and rates); "planning network" = the `network` argument (planning truck).  # changed in D-060
```python
{
  "layer": "all" | "contracted" | "route",
  "plan_id": int | None,              # plan["plan_id"] when a route is shown, else None. JS draws the route once per new id
  "hubs": [                           # 15, in network.nodes order; records read through network.find()
    {"name": str,                     # exact facility name; this is what the click event returns
     "label": str,                    # short city name: record.city without a trailing " City"
     "type": str, "color": str,       # node type (also picks the badge icon) and its §8 colour  # changed in D-059
     "position": [lon, lat],
     "model": str,                    # MODEL_URLS entry of the node type, from the app's own address  # changed in D-060
     "scale": float,                  # model_scale(stock_capacity_tons, largest), 0.6 to 1.4  # changed in D-060
     "elevation": float,              # height in metres of the FALLBACK column, from stock_capacity_tons  # changed in D-060
     "on_route": bool,                # on the cheapest route; False for all when no route is shown
     "card": CARD}],
  "corridors": [                      # 22, in edge_id order
    {"edge_id": int,
     "contracted": bool,              # True for the planning-truck MST corridors (the `mst` argument; matched by endpoints)  # changed in D-060
     "path": [[lon, lat], ...],       # network.shape_of(edge); the same in every network
     "progress": [float, ...],        # same length as path, 0.0 to 1.0 along its length; times the pulse
     "card": CARD}],                  # ₱/ton: planning network at rest; plan network while a route is shown  # changed in D-060
  "cheapest_route": None | {          # only when layer == "route" and there is a plan without error
     "path": [[lon, lat], ...],       # whole route in travel order
     "costs": [float, ...],           # same length as path: cumulative ₱/ton at each point, from plan-network weights. Equals  # changed in D-060
                                      # the stop's cumulative_cost at each hub, interpolated by length inside a leg. Never decreases
     "stops": [{"name": str, "label": str, "point_index": int, "cumulative_cost": float}, ...],
                                      # one per comparison.cheapest.node_indices entry, in order; first cost 0.0
     "total_cost": float,             # == comparison.cheapest.total_cost == costs[-1] == stops[-1]["cumulative_cost"]
     "total_text": str,               # peso(total_cost) + "/ton"; the counter shows exactly this text when it stops
     "rate_note": str,                # small label of the counter: "full <truck_type>, crew pay by km"  # changed in D-060
     "card": CARD},
  "contracted_route": None | {"path": [[lon, lat], ...], "total_cost": float, "card": CARD},
                                      # comparison.contracted_only: planning-truck MST corridors priced with the plan's truck  # changed in D-060
                                      # (D-052). None when no route is shown or same_route(cheapest, contracted_only)
  "via": str | None,                  # facility name of the via depot; None when direct or no route is shown
  "focus": str | None,                # facility name from the search, resolved with network.find(); None if not found
  "outline": [[[lon, lat], ...], ...],# land rings from get_land_outline(), the offline background; [] = draw no land
  "bounds": {"network": [[west, south], [east, north]],
             "route": [[west, south], [east, north]] | None},   # covers both routes when both are shown
  "theme": {"land", "land_edge", "sea", "corridor", "contracted", "route", "route_pulse",
            "contracted_route", "card", "border", "ink", "text", "muted",       # each key -> hex string from ui/theme.py
            "road_major", "road_minor", "building", "map_label",                # SPEC §8  # changed in D-059
            "contracted_halo", "contracted_core", "route_halo", "route_core"}   # ribbon = halo + body + core  # changed in D-059
}
# CARD = {"title": str, "line1": str, "line2": str}; unused lines are "".
#   hub: name / "<type> · <city>, <province>" / "Stock capacity: <n> tons"
#   corridor: "<A> – <B>" / "<km> km · ₱<cost>/ton" / "Full <truck_type>"  (the truck that price is for)  # changed in D-060
#   cheapest and contracted-only route: title / "₱<total>/ton" / rate_note  # changed in D-060
```
- `costs` and `stops` only add up the weights of the edges Dijkstra returned (`comparison.cheapest.edges`, already priced for the plan's truck), in order; the last value is set to `total_cost` itself so the counter ends on the exact Dijkstra total. `costs` can serve directly as the animation clock: the route is drawn up to the point whose cost equals the counter. A corridor's toll (D-050) is inside its weight, so it is spread evenly along that leg; every hub value is exact.  # changed in D-060
- "full-truck rate" is replaced by `rate_note` (D-060): since D-051 the weight spreads crew pay per km, while the results tile "₱ per ton" is `breakdown.cost_per_ton` (order total ÷ tons; whole trips and crew days). The two may differ even for a full truck. JavaScript shows `rate_note` as given, in the counter and in the screen-reader text.  # changed in D-060
- The contracted-only route has no costs list because it is never animated.

**3D event, JavaScript → Python**  # changed in D-057
- One trigger value only: `setTriggerValue("clicked", <hub name>)`, declared with `on_clicked_change`; it is None again on the next rerun. Hover, drag, Reset view, Pause motion and Replay stay in the browser and cause no rerun. Clicking a hub's model, fallback column, badge or label all count as a click on the hub.  # changed in D-060

**3D component rules**  # changed in D-057
- `st.components.v2.component(...)` is registered once at module level, not on every rerun. Streamlit 1.68 accepts file paths for `js=` only from installed packages, so `ui/map3d.py` reads `ui/map3d.js` and the vendored files as text and passes strings. These are code assets, not data files, so "only `data_loader.py` reads data files" still holds.
- **Library delivery:** two components: one constant library component (`render_library`), and one small map component that carries `ui/map3d.js` and the data. The library message never changes, so it is not sent again on reruns. deck.gl for the hub models belongs in the library component too.  # changed in D-059, D-060
- **MapLibre files (M3D7):** MapLibre 6.22 ships only as ES modules: `maplibre-gl.mjs` (1.1 MB), `maplibre-gl-worker.mjs` (0.5 MB), `maplibre-gl.css` (71 KB), and it needs the URL of its worker file. Method in the code: the vendored text is sent as strings, and the loader in `ui/map3d.py` turns library and worker into `blob:` URLs in the browser (`import()` of the library, then `setWorkerUrl`). Loader code stays in `ui/map3d.py` beside the library component, not in `ui/map3d.js`. Never a CDN.  # changed in D-058, D-060
- **Hub models (M3D13; method proven by dev-ui):** deck.gl 9.4.2 `deck.MapLibreOverlay` added to the MapLibre map, with one `ScenegraphLayer` per model URL. The round badges stay above the models. No tint (the colours are baked in, D-049), models stand upright (glTF is Y-up, deck.gl is Z-up) and get smaller with the zoom like the columns did. The four models load once per page. A model that fails to load, or a missing deck.gl, switches its hubs to the column (`elevation`) without an error on the page. deck.gl contains loader addresses on `unpkg.com` for compressed models; ours are uncompressed, so no request may go there.  # changed in D-060
- **Remote addresses in `ui/map3d.js`:** every `http://` or `https://` must start with `https://tiles.openfreemap.org/`. Still banned: `fetch(`, `XMLHttpRequest`, `WebSocket`, `import(`, `innerHTML`. MapLibre does the tile loading and deck.gl loads the models from the relative addresses in the payload. Credit links live in the HTML in `ui/map3d.py`.  # changed in D-058, D-060
- **Tiles:** requested only while the 3D component is mounted; no prefetching. The style is written in `ui/map3d.js` (no remote style file or icon sheet). Map fonts (glyphs) from the same host are used for street and place labels only. Hub labels and badges are page elements, so they survive offline.  # changed in D-059
- **Fallback:** drawing our own layers never waits for tiles. The outline is drawn first and gives way when tiles arrive; if the tile source fails or nothing arrives in about 5 s, it stays (or comes back) without a reload.  # changed in D-058
- A rerun updates the existing map (new data, same camera and motion state); it does not rebuild it. Unmounting frees the WebGL contexts, timers and observers.
- The last drawn `plan_id` is kept on `window`, so switching 2D/3D or layer does not replay the draw.

**Behaviour summary**  # changed in D-040, D-043, D-044
- Top bar: `⬢ ProVision 2.0` + subtitle, search box (→ `network.find()`; hit = focus map + toast "Found in bucket b, position p" from `lookup.locate(query)`; miss = "No hub named …"), layer selector (`st.segmented_control`, else horizontal `st.radio`). Stat strip below: hubs · corridors · contracted ₱/ton (saves %) · diesel ₱/L · km verified (from `compute_kpis` + `network.edges`).
  - Search is a type-ahead dropdown of the 15 hubs ("<name> · <Type>", from `network.nodes`, display only) that also accepts free text; the type label is stripped and the name/text goes to `network.find()` + `lookup.locate()` unchanged.  # changed in D-047
- 3D view toggle beside the layer selector (default off = 2D `build_map`; on = `build_payload` + `render_map3d` in the same card/height); state key constant in `ui/state.py`; kept across Generate / Clear route; click-to-fill and search focus work in both modes. 3D motion, controls and looks: SPEC §6.1 and §8.  # changed in D-048, D-057, D-058, D-059, D-060
- Clear route (shown only while a plan exists): deletes the plan key from `st.session_state`, sets layer to All corridors; inputs kept; Results show the empty-state card; My route with no plan draws no route lines.  # changed in D-046
- Map (~540 px; ~460 px under 1200 px wide): layers All / Contracted network / My route (cheapest = `ACCENT` AntPath, contracted-only = dashed `INK`, via depot = ring marker; Generate switches to My route). Popups built from the hash lookup; click (`returned_objects=["last_object_clicked_tooltip"]`) → `network.find()` → fills From (supplier) / Via (depot) / To + delivery type (branch, project site).
- Plan panel: ① From, ② Via (default "Direct (no depot)"), ③ To filtered by delivery type, ④ Load tons; **Cost rates** row: diesel ₱/L, truck type select + **Recommend truck** toggle; **Rate tables** (pill tabs Trucks / Crew pay / Tolls & fees / Maintenance, `st.data_editor`, edits in session state, validation disables Generate, **Reset tables**, **Download rate tables** zip of 3 CSVs from `rate_tables_to_json`; the app never writes `data/`); Generate plan. Nothing recomputes until Generate (D-043). Defaults: Davao supplier → Butuan branch, 20 t, 10-wheeler.  # changed in D-050, D-053
- Results (after Generate only): 7 tiles (Total ₱, Fuel ₱, Crew ₱, Maintenance ₱, Tolls & fees ₱, Trips × days, ₱ per ton) from `TruckOption.breakdown`; 4-part stacked HTML bar (fuel, crew, maintenance, tolls & fees); comparison callout; cheaper-supplier tip (on the chosen truck's network) with **Use it**; legs table (km · fuel · crew · maintenance · fees · subtotal) from `leg_breakdowns`; with Recommend truck on: comparison table (truck · trips · total ₱ · ₱/ton · route km) from `recommend_truck`, cheapest tagged "Recommended" with **Use this truck**; CSV downloads from `plan_to_json` / `mst_to_json`. Contracted network layer and Network plan expander show the caption "Planned for: 10-wheeler (fleet planning truck)". Empty-state card before the first Generate.  # changed in D-050, D-052, D-053
- Network plan expander: contracted totals + savings, Kruskal slider + Play over `mst.steps`, step caption, compact map (~360 px) with the current edge `ACCENT` (accepted) or dashed terracotta (rejected), sortable contracted-corridors table.
- Under the hood expander: bucket chart (collided buckets `ACCENT`), load factor, non-empty buckets with chains, the three data files as tables.

**Map styles** (2D; 3D uses the same colours, its extra ones are in SPEC §8)  # changed in D-040, D-059
| Element | Style |
|---|---|
| Supplier | marker `#1F4D36`, Font Awesome `industry` |
| Branch | marker `#5E8C6A`, `store` |
| Depot | marker `#A98A3C`, `warehouse` |
| Project site | marker `#B5523B`, `helmet-safety` (fall back to `flag`) |
| Corridor (all) | `#A9B5AA` |
| Contracted (MST) | `PRIMARY` `#2F5D46`, others dimmed |
| Cheapest route | `ACCENT` `#C8742F`, animated AntPath |
| Contracted-only route | `INK` `#1E3326`, dashed |
| Via depot | ring marker |
Every corridor is drawn with `network.shape_of(edge)` (D-030). Node tooltip = the exact node name (resolved through `network.find`). Corridor tooltip: `"<A> – <B> · <km> km · ₱<cost>/ton"`.

**UI rules (D-035):** the UI never computes paths, spanning trees, hashes or cost formulas; it calls `build_network`, `network.find`, `network.reweighted`, `RateTables.with_overrides`, `kruskal_mst`, `plan_delivery`, `recommend_truck`, `compare_routes_via`, `cheapest_supplier`, `trip_breakdown`, `leg_breakdowns`, `crew_cost_per_km` (Crew pay caption), `compute_kpis`, `load_outline`, `serializers` and draws the results (`config_for_truck` and `cost_breakdown` removed).  # changed in D-050 Every typed, selected or clicked node name goes through `network.find()`. Allowed imports: streamlit, folium, folium.plugins, streamlit_folium, branca, pandas, json, math, os, zipfile, io, src.*, ui.* (`pydeck` removed, D-057). No network calls from Python (web fonts, 2D tiles, 3D tiles and the hub models are loaded by the browser).  # changed in D-040, D-057, D-058, D-060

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

## §14 `src/rates.py` (dev-core) — new; NO dict/set inside; lookups go through `HashTable`  # changed in D-054
```python
def corridor_key(a: str, b: str) -> str                 # "A|B" with names sorted, normalized  # changed in D-054
class RateTables:                                       # changed in D-050
    trucks: HashTable          # truck name -> TruckType  # changed in D-054
    crew: HashTable            # role -> CrewRate  # changed in D-054
    fees: HashTable            # corridor_key -> CorridorFee  # changed in D-054
    def truck(self, name: str) -> TruckType             # DataError if unknown  # changed in D-050
    def truck_names(self) -> list[str]                  # in file order  # changed in D-050
    def daily_crew_cost(self, truck: TruckType) -> float   # drivers×(driver rate+meal) + helpers×(helper rate+meal)  # changed in D-051
    def fee(self, a: str, b: str, truck_name: str) -> float   # either direction; DataError if corridor/truck unknown  # changed in D-050
    def with_overrides(self, trucks=None, crew=None, fees=None) -> "RateTables"   # new object for UI edits; self unchanged  # changed in D-050
def build_rate_tables(data_dir: str = "data") -> RateTables   # load_trucks + load_crew_rates + load_corridor_fees  # changed in D-050
```
`with_overrides` takes full replacement lists (`list[TruckType]`, `list[CrewRate]`, `list[CorridorFee]`) and re-validates them (same rules as the loaders, `DataError`). File order of trucks is kept in a plain list next to the table (lists are allowed; no dict/set).  # changed in D-050

## §15 `src/planner.py` (dev-algorithms) — new  # changed in D-053
```python
class TruckOption: truck_type: str; comparison: RouteComparison; breakdown: CostBreakdown   # changed in D-053
def plan_delivery(base_network, config, rates, source, via, target, tons, truck_name) -> TruckOption   # changed in D-052
    # reweights for the truck, runs compare_routes_via, prices the cheapest route with trip_breakdown
def recommend_truck(base_network, config, rates, source, via, target, tons) -> list[TruckOption]   # changed in D-053
    # every truck type, sorted by breakdown.total_cost (ties: fewer trips first)
```
Contracted-only route (D-052): the contracted corridors are the MST of `base_network.reweighted(config, rates, config.planning_truck)`; for the chosen truck they are mapped onto the truck's graph by `edge_id` (`truck_graph.edge_list()[e.edge_id]`) before `compare_routes_via`, because `subgraph_from_edges` copies the weights of the edges it is given. Standard library only, no dict/set. `source`/`via`/`target` are node indices (`via` may be None).  # changed in D-052
