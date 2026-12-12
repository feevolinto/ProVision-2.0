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
```
File formats:
- `data/nodes.csv` header: `name,node_type,city,province,lat,lon,materials,stock_capacity_tons`
- `data/edges.csv` header: `from_name,to_name,distance_km,verified` plus optional `via`  (`verified` is `true`/`false`; `from_name`/`to_name` must equal a `name` (facility name) in `nodes.csv`, not the city)
- `edges.csv` optional column `via` = `"lat,lon;lat,lon"` waypoints, used **only** by `tools/fetch_road_geometry.py` to force the intended road; empty or absent = none; ignored by the app's costs  # changed in D-030
- `data/corridor_shapes.geojson`: GeoJSON FeatureCollection, one LineString per corridor, properties `from_name`, `to_name`, `source_km`. GeoJSON stores `[lon, lat]`; `load_corridor_shapes` converts to `(lat, lon)`. Written only by `tools/fetch_road_geometry.py`  # changed in D-030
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
ui/map3d.py             build_deck(network, layer, plan, mst, focus) -> pydeck.Deck (3D view)  # changed in D-048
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
# ui/map3d.py  # changed in D-048
def build_deck(network: Network, layer: str, plan: dict | None, mst: MSTResult,  # changed in D-048
               focus: str | None = None) -> pydeck.Deck  # changed in D-048
    # same layer / plan / mst / focus meaning as build_map. Pure builder: no st.* calls (rendered by the caller with  # changed in D-048
    # st.pydeck_chart(deck, on_select="rerun", selection_mode="single-object", height=<same as 2D>)).  # changed in D-048
    # ViewState: pitch ~45, bearing 0, centre (7.6, 124.9) zoom ~6.5; focus -> centre on that hub, zoom ~9.  # changed in D-048
    # Layers: ColumnLayer hubs (id "hubs", colour by type, elevation ∝ stock_capacity_tons, pickable, each row carries  # changed in D-048
    #   the exact node "name" used for click-to-fill); PathLayer corridors along network.shape_of(edge) as [lon, lat];  # changed in D-048
    #   route layer: cheapest path ACCENT raised/thicker, contracted-only path INK; via depot highlighted.  # changed in D-048
    # Tooltip text from network.find(name) (hubs) / edge data (corridors). map_style = CARTO Positron vector style  # changed in D-048
    # "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json" (no API key). Click selection -> picked name ->  # changed in D-048
    # network.find() -> same Plan-panel fill helper as 2D.  # changed in D-048
    # Hubs (D-049): the ColumnLayer is replaced by pydeck ScenegraphLayer(s) (ids start with "hubs"), scenegraph =  # changed in D-049
    #   "app/static/models/<type>.glb" (MODEL_URLS constant in ui/map3d.py, keyed supplier/branch/depot/project_site);  # changed in D-049
    #   get_color = node-type palette colour (tints the model's main body); size_scale/get_scale from  # changed in D-049
    #   stock_capacity_tons, linear within a modest range (min ~0.6x, max ~1.4x base); _lighting="pbr";  # changed in D-049
    #   pickable, each row still carries the exact node "name". Signature of build_deck unchanged.  # changed in D-049
# Hub model-file contract (D-049) — tools/build_hub_models.py -> static/models/{supplier,branch,depot,project_site}.glb  # changed in D-049
#   glTF 2.0 binary (.glb, magic "glTF", version 2), single scene, one embedded buffer, no external URIs/textures;  # changed in D-049
#   Y-up, units = metres, origin at the base centre (model sits on y = 0), footprint ~1 x 1 unit (x and z in [-0.5, 0.5]),  # changed in D-049
#   front faces +Z; main body uses a near-white base colour (so get_color tints it to the palette colour), accents  # changed in D-049
#   (roof, door, windows, bucket) in fixed neutral greys/dark; low-poly (< ~2,000 triangles each); valid accessors  # changed in D-049
#   (POSITION with min/max, NORMAL), indices UNSIGNED_SHORT or UNSIGNED_INT. Script: stdlib only, deterministic output,  # changed in D-049
#   run by hand: python3 tools/build_hub_models.py; never imported by the app.  # changed in D-049
# ui/state.py
def get_base_network() -> Network                 # @st.cache_resource, build_network("data")
def get_network(config: CostConfig) -> Network    # base.reweighted(config), cached per config values
def get_mst(config: CostConfig) -> MSTResult      # kruskal_mst(get_network(config).graph), cached per config values
# plan inputs (source, via|None, delivery type, target, tons, rates, truck), generated plan, selected hub and layer
# live in st.session_state under keys defined as constants in ui/state.py
```

**Behaviour summary**  # changed in D-040, D-043, D-044
- Top bar: `⬢ ProVision 2.0` + subtitle, search box (→ `network.find()`; hit = focus map + toast "Found in bucket b, position p" from `lookup.locate(query)`; miss = "No hub named …"), layer selector (`st.segmented_control`, else horizontal `st.radio`). Stat strip below: hubs · corridors · contracted ₱/ton (saves %) · diesel ₱/L · km verified (from `compute_kpis` + `network.edges`).
  - Search is a type-ahead dropdown of the 15 hubs ("<name> · <Type>", from `network.nodes`, display only) that also accepts free text; the type label is stripped and the name/text goes to `network.find()` + `lookup.locate()` unchanged.  # changed in D-047
- 3D view toggle beside the layer selector (default off = 2D `build_map`; on = `build_deck` in the same card/height); state key constant in `ui/state.py`; kept across Generate / Clear route; click-to-fill and search focus work in both modes.  # changed in D-048
- Clear route (shown only while a plan exists): deletes the plan key from `st.session_state`, sets layer to All corridors; inputs kept; Results show the empty-state card; My route with no plan draws no route lines.  # changed in D-046
- Map (~540 px; ~460 px under 1200 px wide): layers All / Contracted network / My route (cheapest = `ACCENT` AntPath, contracted-only = dashed `INK`, via depot = ring marker; Generate switches to My route). Popups built from the hash lookup; click (`returned_objects=["last_object_clicked_tooltip"]`) → `network.find()` → fills From (supplier) / Via (depot) / To + delivery type (branch, project site).
- Plan panel: ① From, ② Via (default "Direct (no depot)"), ③ To filtered by delivery type, ④ Load tons; rates: diesel, truck (shows payload · km/L muted), driver, tolls & fees, maintenance; Reset rates; Generate plan. Nothing recomputes until Generate (D-043). Defaults: Davao supplier → Butuan branch, 20 t.
- Results (after Generate only): 6 tiles (Total ₱, Fuel ₱, Other ₱, Distance km, Trips, ₱ per ton) from `cost_breakdown`; stacked HTML bar (fuel `PRIMARY`, driver `#5E8C6A`, tolls `#A98A3C`, maintenance `#B5523B`); comparison callout from `compare_routes_via`; cheaper-supplier tip from `cheapest_supplier` (only if another supplier is cheaper; with a depot, ranked to the depot) with **Use it**; legs table from `leg_breakdowns`; CSV downloads from `plan_to_json` / `mst_to_json`. Empty-state card before the first Generate.
- Network plan expander: contracted totals + savings, Kruskal slider + Play over `mst.steps`, step caption, compact map (~360 px) with the current edge `ACCENT` (accepted) or dashed terracotta (rejected), sortable contracted-corridors table.
- Under the hood expander: bucket chart (collided buckets `ACCENT`), load factor, non-empty buckets with chains, the three data files as tables.

**Map styles**  # changed in D-040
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

**UI rules (D-035):** the UI never computes paths, spanning trees, hashes or cost formulas; it calls `build_network`, `network.find`, `network.reweighted`, `config_for_truck`, `kruskal_mst`, `compare_routes_via`, `cheapest_supplier`, `cost_breakdown`, `leg_breakdowns`, `compute_kpis`, `serializers` and draws the results. Every typed, selected or clicked node name goes through `network.find()`. Allowed imports: streamlit, folium, folium.plugins, streamlit_folium, branca, pandas, pydeck, json, math, src.*, ui.*. No network calls from Python (web fonts, tiles and the 3D map style are loaded by the browser).  # changed in D-040, D-048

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
