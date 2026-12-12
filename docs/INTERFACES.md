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

class TruckType:                                   # changed in D-042
    name: str                                      # e.g. "10-wheeler"  # changed in D-042
    payload_tons: float                            # changed in D-042
    km_per_liter: float                            # changed in D-042

class CostConfig:                                  # frozen/hashable values so the UI can cache per config
    diesel_price_php_per_liter: float
    truck_km_per_liter: float                      # filled from the chosen TruckType  # changed in D-042
    payload_tons: float                            # filled from the chosen TruckType  # changed in D-042
    driver_php_per_km: float                       # driver & helper  # changed in D-042
    tolls_fees_php_per_km: float                   # changed in D-042
    maintenance_php_per_km: float                  # changed in D-042
    truck_name: str                                # name of the TruckType used  # changed in D-042
    @property
    def other_cost_php_per_km(self) -> float       # = driver + tolls_fees + maintenance (read-only; no longer a field)  # changed in D-042

def load_nodes(path: str) -> list[NodeRecord]
def load_edges(path: str) -> list[EdgeRecord]
def load_config(path: str) -> CostConfig           # km/L and payload come from the truck named "default_truck"  # changed in D-042
def load_truck_types(path: str) -> list[TruckType] # from config.json "truck_types", file order; DataError if empty,  # changed in D-042
                                                   # duplicate name, non-positive value, or default_truck not in the list  # changed in D-042
def config_for_truck(config: CostConfig, truck: TruckType) -> CostConfig   # NEW config with that truck's km/L, payload, name  # changed in D-042

class CorridorShape:                                                       # changed in D-030
    from_name: str                                                         # changed in D-030
    to_name: str                                                           # changed in D-030
    coordinates: list[tuple[float, float]]   # (lat, lon) points along the road, endpoints included  # changed in D-030
    source_km: float | None                  # road km reported by OSRM, for comparison only         # changed in D-030
def load_corridor_shapes(path: str) -> list[CorridorShape]   # missing file -> [] (app draws straight lines)  # changed in D-030

def load_land_outline(path: str) -> list[list[list[float]]]   # changed in D-049
    # land rings for the 3D map's offline background (D-050): [ring, ...], ring = [[lat, lon], ...] (same lat, lon order as the rest of src/),
    # closed (first point == last point), at least 4 points. Largest ring (the Mindanao mainland) first.
    # Missing file -> [] (3D map draws no land). Malformed file -> DataError naming the file. Drawing only.
```
File formats:
- `data/nodes.csv` header: `name,node_type,city,province,lat,lon,materials,stock_capacity_tons`
- `data/edges.csv` header: `from_name,to_name,distance_km,verified` plus optional `via`  (`verified` is `true`/`false`; `from_name`/`to_name` must equal a `name` (facility name) in `nodes.csv`, not the city)
- `edges.csv` optional column `via` = `"lat,lon;lat,lon"` waypoints, used **only** by `tools/fetch_road_geometry.py` to force the intended road; empty or absent = none; ignored by the app's costs  # changed in D-030
- `data/corridor_shapes.geojson`: GeoJSON FeatureCollection, one LineString per corridor, properties `from_name`, `to_name`, `source_km`. GeoJSON stores `[lon, lat]`; `load_corridor_shapes` converts to `(lat, lon)`. Written only by `tools/fetch_road_geometry.py`  # changed in D-030
- `data/mindanao_outline.geojson`: GeoJSON FeatureCollection of `Polygon` and/or `MultiPolygon` features, `[lon, lat]` points as GeoJSON requires; `load_land_outline` converts to `[lat, lon]` and keeps outer rings only (holes ignored). Feature properties record `source` ("Natural Earth"), `scale` and `licence` ("public domain"). Not part of `Network`; the UI loads it through `ui/state.py`  # changed in D-049
- `data/config.json` keys: `diesel_price_php_per_liter`, `driver_php_per_km`, `tolls_fees_php_per_km`, `maintenance_php_per_km`, `truck_types` (list of `{"name", "payload_tons", "km_per_liter"}`), `default_truck`, plus optional `"_notes"` (ignored). The old keys `truck_km_per_liter`, `other_cost_php_per_km`, `payload_tons` are removed; a file that still has `other_cost_php_per_km` but not the three rates raises `DataError`  # changed in D-042

## §2 `src/cost_model.py` (dev-core)
```python
def cost_per_ton(distance_km: float, config: CostConfig) -> float   # rounded to 2 dp; raises ValueError on non-positive inputs
    # formula unchanged (D-004); uses config.other_cost_php_per_km (the property); each of the three rates must be > 0  # changed in D-042

class CostBreakdown:                   # changed in D-042
    distance_km: float
    tons: float
    trips: int                         # ceil(tons / payload_tons)
    fuel_liters: float                 # trips * distance_km / km_per_liter
    fuel_cost: float                   # fuel_liters * diesel
    driver_cost: float                 # trips * distance_km * driver_php_per_km
    tolls_fees_cost: float             # trips * distance_km * tolls_fees_php_per_km
    maintenance_cost: float            # trips * distance_km * maintenance_php_per_km
    other_cost: float                  # driver + tolls/fees + maintenance
    total_cost: float                  # fuel + other
    cost_per_ton: float                # total_cost / tons
def cost_breakdown(distance_km: float, tons: float, config: CostConfig) -> CostBreakdown   # changed in D-042
    # values NOT rounded (round only for display); ValueError if distance_km < 0, tons <= 0 or a config value <= 0
    # distance_km = 0 is allowed (empty route) and gives all-zero costs with trips still = ceil(tons / payload)
def leg_breakdowns(path_edges: list[Edge], tons: float, config: CostConfig) -> list[CostBreakdown]   # changed in D-042
    # one per edge, in order, using edge.distance_km; same trips on every leg; sums equal cost_breakdown(total km)
```
Note (D-042): `cost_model.py` must not import `src.graph` at module level for `Edge` (type hint under `TYPE_CHECKING`); it only reads `edge.distance_km`.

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
    truck_types: list[TruckType]       # from load_truck_types; carried over by reweighted()  # changed in D-042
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
def edge_to_json(graph: Graph, edge: Edge, network: Network | None = None) -> dict  # changed in D-030, confirmed in D-039
    # from, to, weight_php_per_ton, distance_km
    # + "edge_id" (int) and "shape" (list of [lat, lon] from network.shape_of; straight line if no real shape)  # changed in D-030
    # network_to_json passes the network; without a network (Graph has no coordinates), "shape" = []  # changed in D-030
def network_to_json(network: Network) -> dict     # {"nodes": [...], "edges": [...], "config": {...}}
def mst_to_json(graph: Graph, mst: MSTResult) -> dict
def path_to_json(graph: Graph, path: PathResult) -> dict
def comparison_to_json(graph: Graph, comparison: RouteComparison) -> dict
def lookup_to_json(network: Network, name: str) -> dict | None   # includes bucket_index and chain_position
def breakdown_to_json(breakdown: CostBreakdown) -> dict          # every CostBreakdown field, same names  # changed in D-042
def plan_to_json(network: Network, comparison: RouteComparison, tons: float, via: int | None = None) -> dict  # changed in D-042
    # {"source", "via" (name or None), "target", "tons", "truck", "config": {...all rates + other_cost_php_per_km},
    #  "route": path_to_json(cheapest), "legs": [{"from", "to", **breakdown_to_json(leg)} per leg_breakdowns],
    #  "breakdown": breakdown_to_json(cost_breakdown(cheapest km)),
    #  "comparison": comparison_to_json(...) + "contracted_breakdown": breakdown_to_json(cost_breakdown(contracted km))}
    # uses network.config; "legs" is flat (one dict per leg) so the UI can turn it straight into the plan CSV  # changed in D-042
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
ui/map3d.py             build_payload(...) (pure) + render_map3d(...) (mounts the 3D component)  # changed in D-049
ui/map3d.js             draws the payload with MapLibre GL JS; no routes, MST, lookups or costs; only remote host: OpenFreeMap  # changed in D-050
ui/vendor/              MapLibre GL JS 6.22.0: maplibre-gl.mjs, maplibre-gl-worker.mjs, maplibre-gl.css + licence, unmodified  # changed in D-050
ui/plan_panel.py        the Plan a delivery panel + cost rates + Generate
ui/results.py           metric tiles, stacked cost bar, callouts, legs table, downloads
ui/network_plan.py      Kruskal expander
ui/under_the_hood.py    hash table + data files expander
ui/formatters.py        peso(), km(), tons(), percent() — pure
tests/test_ui_logic.py  unit tests for pure ui/ helpers
tests/test_app_pages.py AppTest: page loads; Generate with defaults gives results; search finds "  davao MAIN supply "; Use it swaps supplier
```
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
# ui/map3d.py  # changed in D-049 (build_deck and selected_hub_name removed)
def build_payload(network: Network, layer: str, plan: dict | None, mst: MSTResult,  # changed in D-049
                  outline: list[list[list[float]]], focus: str | None = None) -> dict  # changed in D-049
    # same layer / plan / mst / focus meaning as build_map; outline = load_land_outline(...). Pure: no st.* calls.
    # Returns the payload below; json.dumps(payload) must work.
def render_map3d(payload: dict, height: int = 540, key: str = "main_map_3d") -> str | None  # changed in D-049
    # mounts the component; returns the exact facility name of the hub clicked in this rerun, else None.
    # The caller passes it to state.apply_map_click(), which resolves it with network.find().
# ui/state.py
def get_land_outline() -> list                    # cached load_land_outline("data/mindanao_outline.geojson")  # changed in D-049
    # generate_plan() stores a new "plan_id" (int, 1, 2, 3... per session, never reused, also for "Use it");  # changed in D-049
    # current_plan() returns it as plan["plan_id"]  # changed in D-049
def get_base_network() -> Network                 # @st.cache_resource, build_network("data")
def get_network(config: CostConfig) -> Network    # base.reweighted(config), cached per config values
def get_mst(config: CostConfig) -> MSTResult      # kruskal_mst(get_network(config).graph), cached per config values
# plan inputs (source, via|None, delivery type, target, tons, rates, truck), generated plan, selected hub and layer
# live in st.session_state under keys defined as constants in ui/state.py
```

**3D payload, Python → JavaScript** (passed as the component's `data`)  # changed in D-049

Plain dict/list/str/int/float/bool/None only. Every point is `[lon, lat]` (GeoJSON and MapLibre order). Every colour is a hex string. All display text is formatted in Python with `ui/formatters.py`; JavaScript inserts it with `textContent`, never as HTML. A **route is shown** exactly when `cheapest_route` is not None.
```python
{
  "layer": "all" | "contracted" | "route",
  "plan_id": int | None,              # plan["plan_id"] when a route is shown, else None. JS draws the route once per new id
  "hubs": [                           # 15, in network.nodes order; records read through network.find()
    {"name": str,                     # exact facility name; this is what the click event returns
     "label": str,                    # short city name: record.city without a trailing " City"
     "type": str, "color": str,       # node type (also picks the badge icon) and its §8 colour  # changed in D-051
     "position": [lon, lat],
     "elevation": float,              # column height in metres, from stock_capacity_tons, with a minimum
     "on_route": bool,                # on the cheapest route; False for all when no route is shown
     "card": CARD}],
  "corridors": [                      # 22, in edge_id order
    {"edge_id": int,
     "contracted": bool,              # True for the MST corridors (matched by endpoints)
     "path": [[lon, lat], ...],       # network.shape_of(edge)
     "progress": [float, ...],        # same length as path, 0.0 to 1.0 along its length; times the pulse
     "card": CARD}],
  "cheapest_route": None | {          # only when layer == "route" and there is a plan without error
     "path": [[lon, lat], ...],       # whole route in travel order
     "costs": [float, ...],           # same length as path: cumulative ₱/ton at each point. Equals the stop's
                                      # cumulative_cost at each hub, interpolated by length inside a leg. Never decreases
     "stops": [{"name": str, "label": str, "point_index": int, "cumulative_cost": float}, ...],
                                      # one per comparison.cheapest.node_indices entry, in order; first cost 0.0
     "total_cost": float,             # == comparison.cheapest.total_cost == costs[-1] == stops[-1]["cumulative_cost"]
     "total_text": str,               # peso(total_cost) + "/ton"; the counter shows exactly this text when it stops
     "card": CARD},
  "contracted_route": None | {"path": [[lon, lat], ...], "total_cost": float, "card": CARD},
                                      # None when no route is shown or same_route(cheapest, contracted_only)
  "via": str | None,                  # facility name of the via depot; None when direct or no route is shown
  "focus": str | None,                # facility name from the search, resolved with network.find(); None if not found
  "outline": [[[lon, lat], ...], ...],# land rings from load_land_outline, the offline background; [] = draw no land
  "bounds": {"network": [[west, south], [east, north]],
             "route": [[west, south], [east, north]] | None},   # covers both routes when both are shown
  "theme": {"land", "land_edge", "sea", "corridor", "contracted", "route", "route_pulse",
            "contracted_route", "card", "border", "ink", "text", "muted",       # each key -> hex string from ui/theme.py
            "road_major", "road_minor", "building", "map_label",                # new keys, SPEC §8  # changed in D-051
            "contracted_halo", "contracted_core", "route_halo", "route_core"}   # ribbon = halo + body + core  # changed in D-051
}
# CARD = {"title": str, "line1": str, "line2": str}; unused lines are "". Same information as D-048:
#   hub: name / "<type> · <city>, <province>" / "Stock capacity: <n> tons";  corridor: "<A> – <B>" / "<km> km · ₱<cost>/ton" / ""
```
- `costs` and `stops` only add up the weights of the edges Dijkstra returned, in order; the last value is set to `total_cost` itself so the counter ends on the exact Dijkstra total. `costs` can serve directly as the animation clock: the route is drawn up to the point whose cost equals the counter.
- The contracted-only route has no costs list because it is never animated.

**3D event, JavaScript → Python**  # changed in D-049
- One trigger value only: `setTriggerValue("clicked", <hub name>)`, declared with `on_clicked_change`; it is None again on the next rerun. Hover, drag, Reset view, Pause motion and Replay stay in the browser and cause no rerun.

**3D component rules**  # changed in D-049
- `st.components.v2.component(...)` is registered once at module level, not on every rerun. Streamlit 1.68 accepts file paths for `js=` only from installed packages, so `ui/map3d.py` reads `ui/map3d.js` and the vendored files as text and passes strings. These are code assets, not data files, so "only `data_loader.py` reads data files" still holds.
- **Library delivery:** two components (proven with deck.gl): one constant library component, and one small map component that carries `ui/map3d.js` and the data. The library message never changes, so it is not sent again on reruns. MapLibre uses the same pattern (SP21).  # changed in D-051
- **MapLibre files (SP21, first step):** MapLibre 6.22 ships only as ES modules: `maplibre-gl.mjs` (1.1 MB), `maplibre-gl-worker.mjs` (0.5 MB), `maplibre-gl.css` (71 KB). It also needs the URL of its worker file. The method is dev-ui's choice, e.g. `blob:` URLs built in the browser from the vendored text, or Streamlit static file serving (needs the Lead to change `.streamlit/config.toml`; check that `.mjs` is served with a JavaScript content type). Loader code belongs in `ui/map3d.py` beside the library component, not in `ui/map3d.js`. Never a CDN. The chosen method is written here once proven.  # changed in D-050
- **Remote addresses in `ui/map3d.js`:** every `http://` or `https://` must start with `https://tiles.openfreemap.org/`. Still banned: `fetch(`, `XMLHttpRequest`, `WebSocket`, `import(`, `innerHTML`. MapLibre does the loading. Credit links live in the HTML in `ui/map3d.py`.  # changed in D-050
- **Tiles:** requested only while the 3D component is mounted; no prefetching. The style is written in `ui/map3d.js` (no remote style file or icon sheet). Map fonts (glyphs) from the same host are used for street and place labels only. Hub labels and badges are page elements, so they survive offline.  # changed in D-051
- **Fallback:** drawing our own layers never waits for tiles. The outline is drawn first and gives way when tiles arrive; if the tile source fails or nothing arrives in about 5 s, it stays (or comes back) without a reload.  # changed in D-050
- A rerun updates the existing map (new data, same camera and motion state); it does not rebuild it. Unmounting frees the WebGL context, timers and observers.
- The last drawn `plan_id` is kept on `window`, so switching 2D/3D or layer does not replay the draw.

**Behaviour summary**  # changed in D-040, D-043, D-044
- Top bar: `⬢ ProVision 2.0` + subtitle, search box (→ `network.find()`; hit = focus map + toast "Found in bucket b, position p" from `lookup.locate(query)`; miss = "No hub named …"), layer selector (`st.segmented_control`, else horizontal `st.radio`). Stat strip below: hubs · corridors · contracted ₱/ton (saves %) · diesel ₱/L · km verified (from `compute_kpis` + `network.edges`).
  - Search is a type-ahead dropdown of the 15 hubs ("<name> · <Type>", from `network.nodes`, display only) that also accepts free text; the type label is stripped and the name/text goes to `network.find()` + `lookup.locate()` unchanged.  # changed in D-047
- 3D view toggle beside the layer selector (default off = 2D `build_map`; on = `build_payload` + `render_map3d` in the same card/height); state key constant in `ui/state.py`; kept across Generate / Clear route; click-to-fill and search focus work in both modes. 3D motion, controls and looks: SPEC §6.1 and §8.  # changed in D-048, D-049, D-050, D-051
- Clear route (shown only while a plan exists): deletes the plan key from `st.session_state`, sets layer to All corridors; inputs kept; Results show the empty-state card; My route with no plan draws no route lines.  # changed in D-046
- Map (~540 px; ~460 px under 1200 px wide): layers All / Contracted network / My route (cheapest = `ACCENT` AntPath, contracted-only = dashed `INK`, via depot = ring marker; Generate switches to My route). Popups built from the hash lookup; click (`returned_objects=["last_object_clicked_tooltip"]`) → `network.find()` → fills From (supplier) / Via (depot) / To + delivery type (branch, project site).
- Plan panel: ① From, ② Via (default "Direct (no depot)"), ③ To filtered by delivery type, ④ Load tons; rates: diesel, truck (shows payload · km/L muted), driver, tolls & fees, maintenance; Reset rates; Generate plan. Nothing recomputes until Generate (D-043). Defaults: Davao supplier → Butuan branch, 20 t.
- Results (after Generate only): 6 tiles (Total ₱, Fuel ₱, Other ₱, Distance km, Trips, ₱ per ton) from `cost_breakdown`; stacked HTML bar (fuel `PRIMARY`, driver `#5E8C6A`, tolls `#A98A3C`, maintenance `#B5523B`); comparison callout from `compare_routes_via`; cheaper-supplier tip from `cheapest_supplier` (only if another supplier is cheaper; with a depot, ranked to the depot) with **Use it**; legs table from `leg_breakdowns`; CSV downloads from `plan_to_json` / `mst_to_json`. Empty-state card before the first Generate.
- Network plan expander: contracted totals + savings, Kruskal slider + Play over `mst.steps`, step caption, compact map (~360 px) with the current edge `ACCENT` (accepted) or dashed terracotta (rejected), sortable contracted-corridors table.
- Under the hood expander: bucket chart (collided buckets `ACCENT`), load factor, non-empty buckets with chains, the three data files as tables.

**Map styles** (2D; 3D uses the same colours, its extra ones are in SPEC §8)  # changed in D-040, D-051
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

**UI rules (D-035):** the UI never computes paths, spanning trees, hashes or cost formulas; it calls `build_network`, `network.find`, `network.reweighted`, `config_for_truck`, `kruskal_mst`, `compare_routes_via`, `cheapest_supplier`, `cost_breakdown`, `leg_breakdowns`, `compute_kpis`, `load_land_outline`, `serializers` and draws the results. Every typed, selected or clicked node name goes through `network.find()`. Allowed imports: streamlit, folium, folium.plugins, streamlit_folium, branca, pandas, json, math, os, src.*, ui.*. No network calls from Python (web fonts, 2D tiles and 3D tiles are loaded by the browser).  # changed in D-040, D-049, D-050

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
