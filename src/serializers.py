# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/serializers.py
# Description: Turns nodes, edges, MST, path and route results, the
#              delivery plan with its cost breakdown (D-050) and the rate
#              tables into plain JSON-ready dicts/lists (D-018).
# Group members: Feevol Into
# ==============================================================
"""Turns core objects into plain JSON-ready data for the web side.

Layer: core (`src/`), standard library only.
Called by: the Streamlit UI (tables, map popups, the plan CSV/JSON and the
rate-table download) and `main.py --selftest`.

Key idea: the UI should only see plain dicts, lists, str, float, int and
bool (D-018), so every function here copies the fields it needs and wraps
each number in float()/int(); the output always passes json.dumps.
This file is NOT a data-structure file, so dicts and lists are allowed.
It reads algorithm results only through attributes, so it never imports
src.kruskal / src.dijkstra / src.routing at runtime (INTERFACES §5a).
"""

from src.cost_model import leg_breakdowns, trip_breakdown
from src.data_loader import fee_column_name


# --------------------------------------------------------------
# SECTION: Nodes and edges
# --------------------------------------------------------------
# The two building blocks every other result is made of: one facility and
# one corridor, both shown by name rather than by graph index.
def node_to_json(info):
    """NodeInfo -> dict with the facility record and its graph index."""
    record = info.record
    return {
        "name": record.name,
        "type": record.node_type,
        "city": record.city,
        "province": record.province,
        "lat": float(record.lat),
        "lon": float(record.lon),
        "materials": [str(material) for material in record.materials],
        "stock_capacity_tons": float(record.stock_capacity_tons),
        "index": int(info.index),
    }


def edge_to_json(graph, edge, network=None):
    """Edge -> dict using facility names (the web side never sees indices only).
    "shape" is the road shape as [lat, lon] pairs (straight line if none was
    loaded). A Graph has no coordinates, so without a network "shape" = [] (D-030)."""
    shape = []
    if network is not None:
        shape = [[float(lat), float(lon)] for lat, lon in network.shape_of(edge)]
    return {
        "from": graph.name_of(edge.u),
        "to": graph.name_of(edge.v),
        "weight_php_per_ton": float(edge.weight),
        "distance_km": float(edge.distance_km),
        "edge_id": int(edge.edge_id),
        "shape": shape,
    }


def _edges_to_json(graph, edges, network=None):
    """Apply edge_to_json to every edge in `edges`; returns a list of dicts."""
    return [edge_to_json(graph, edge, network) for edge in edges]


def _config_to_json(config):
    """The global cost numbers (D-050..D-052); truck/crew/fee rates are in
    rate_tables_to_json."""
    return {
        "diesel_price_php_per_liter": float(config.diesel_price_php_per_liter),
        "average_speed_kph": float(config.average_speed_kph),
        "driving_hours_per_day": float(config.driving_hours_per_day),
        "planning_truck": str(config.planning_truck),
    }


# --------------------------------------------------------------
# SECTION: Whole network
# --------------------------------------------------------------
# Everything the map needs to draw the full network in one dict.
def network_to_json(network):
    """Nodes in graph-index order, every corridor once, and the cost config
    that produced the weights."""
    nodes = []
    for index in range(network.graph.node_count()):
        info = network.find(network.graph.name_of(index))
        nodes.append(node_to_json(info))
    return {
        "nodes": nodes,
        "edges": _edges_to_json(network.graph, network.graph.edge_list(), network),
        "config": _config_to_json(network.config),
        "truck": str(network.truck_name),
    }


# --------------------------------------------------------------
# SECTION: Algorithm results
# --------------------------------------------------------------
# Kruskal's MST (with its step trace), one Dijkstra path, and the
# cheapest-vs-contracted route comparison.
def mst_to_json(graph, mst):
    """MSTResult -> dict including the step-by-step Kruskal trace."""
    steps = []
    for step in mst.steps:
        steps.append({
            "edge": edge_to_json(graph, step.edge),
            "accepted": bool(step.accepted),
            "reason": str(step.reason),
            "running_total": float(step.running_total),
        })
    return {
        "edges": _edges_to_json(graph, mst.edges),
        "total_cost": float(mst.total_cost),
        "total_distance_km": float(mst.total_distance_km),
        "steps": steps,
    }


def path_to_json(graph, path):
    """PathResult -> dict with node names in travel order."""
    return {
        "nodes": [graph.name_of(index) for index in path.node_indices],
        "node_indices": [int(index) for index in path.node_indices],
        "edges": _edges_to_json(graph, path.edges),
        "total_cost": float(path.total_cost),
        "total_distance_km": float(path.total_distance_km),
    }


def comparison_to_json(graph, comparison):
    """RouteComparison -> dict with both paths and the extra cost."""
    return {
        "cheapest": path_to_json(graph, comparison.cheapest),
        "contracted_only": path_to_json(graph, comparison.contracted_only),
        "extra_cost": float(comparison.extra_cost),
        "extra_percent": float(comparison.extra_percent),
    }


# --------------------------------------------------------------
# SECTION: Hash table lookup (demo of where a name is stored)
# --------------------------------------------------------------
# Shows the facility found for a typed name plus the bucket and chain
# position it was found at, so the hash table can be explained live.
def lookup_to_json(network, name):
    """Find `name` (facility or city) through the hash table; None if unknown.
    bucket_index / chain_position show where the TYPED key sits, for the demo.
    matched_key_kind is "facility" when the query is the facility name itself,
    otherwise "city" (D-024)."""
    info = network.find(name)
    location = network.lookup.locate(name)
    if info is None or location is None:
        return None
    bucket_index, chain_position = location
    result = node_to_json(info)
    result["query"] = name
    normalized_query = network.lookup.normalize_key(name)
    normalized_facility = network.lookup.normalize_key(info.record.name)
    result["normalized_key"] = normalized_query
    result["matched_key_kind"] = ("facility" if normalized_query == normalized_facility
                                  else "city")
    result["bucket_index"] = int(bucket_index)
    result["chain_position"] = int(chain_position)
    result["capacity"] = int(network.lookup.capacity())
    return result


# --------------------------------------------------------------
# SECTION: Delivery plan and cost breakdown (D-050)
# --------------------------------------------------------------
# The exportable plan for one order: route, per-leg pesos and totals.
# The field lists say which CostBreakdown attributes become str/int/float.
BREAKDOWN_TEXT_FIELDS = ["truck_type"]
BREAKDOWN_INT_FIELDS = ["trips", "trip_days"]
BREAKDOWN_FLOAT_FIELDS = ["tons", "route_km", "fuel_liters", "fuel_cost",
                          "driver_cost", "helper_cost", "meal_cost", "crew_cost",
                          "maintenance_cost", "tolls_fees_cost",
                          "total_cost", "cost_per_ton"]


def breakdown_to_json(breakdown):
    """CostBreakdown -> dict with every field under the same name.
    Values stay unrounded; the UI rounds for display."""
    data = {}
    for name in BREAKDOWN_TEXT_FIELDS:
        data[name] = str(getattr(breakdown, name))
    for name in BREAKDOWN_INT_FIELDS:
        data[name] = int(getattr(breakdown, name))
    for name in BREAKDOWN_FLOAT_FIELDS:
        data[name] = float(getattr(breakdown, name))
    return data


def _legs_to_json(network, path, tons):
    """One flat dict per corridor of the path: from/to names plus that
    leg's breakdown, so the UI can write it straight into the plan CSV."""
    graph = network.graph
    legs = []
    breakdowns = leg_breakdowns(path.edges, network, tons, network.truck_name,
                                network.rates, network.config)
    # path.edges[i] runs from node_indices[i] to node_indices[i + 1].
    for position, leg in enumerate(breakdowns):
        row = {
            "from": graph.name_of(path.node_indices[position]),
            "to": graph.name_of(path.node_indices[position + 1]),
        }
        row.update(breakdown_to_json(leg))
        legs.append(row)
    return legs


def _route_breakdown(network, path, tons):
    """Return the CostBreakdown for moving `tons` along `path` with the
    network's own truck, rates and config."""
    return trip_breakdown(path.edges, network, tons, network.truck_name,
                          network.rates, network.config)


def plan_to_json(network, comparison, tons, via=None):
    """The whole delivery plan for export: route, per-leg costs, the order
    breakdown, and the contracted-corridors-only comparison with its own
    breakdown. Uses network.config, network.rates and network.truck_name,
    so pass the network reweighted for the chosen truck."""
    graph = network.graph
    cheapest = comparison.cheapest
    contracted = comparison.contracted_only
    comparison_data = comparison_to_json(graph, comparison)
    comparison_data["contracted_breakdown"] = breakdown_to_json(
        _route_breakdown(network, contracted, tons))
    return {
        "source": graph.name_of(cheapest.node_indices[0]),
        "via": None if via is None else graph.name_of(via),
        "target": graph.name_of(cheapest.node_indices[-1]),
        "tons": float(tons),
        "truck": str(network.truck_name),
        "config": _config_to_json(network.config),
        "route": path_to_json(graph, cheapest),
        "legs": _legs_to_json(network, cheapest, tons),
        "breakdown": breakdown_to_json(_route_breakdown(network, cheapest, tons)),
        "comparison": comparison_data,
    }


# --------------------------------------------------------------
# SECTION: Rate tables (D-050) - rows with the exact CSV headers
# --------------------------------------------------------------
# Rows shaped exactly like the data files, so a download can be read back
# by our own loaders without changes.
def _verified_text(flag):
    """'true' / 'false' exactly as written in the data files, so a row
    can go straight back into a CSV that our loaders read."""
    return "true" if flag else "false"


def rate_tables_to_json(rates):
    """{"trucks": [...], "crew": [...], "fees": [...]}: row dicts whose keys
    are exactly the headers of trucks.csv, crew_rates.csv and
    corridor_fees.csv (fee columns fee_<truck>, in truck order), for the
    'Download rate tables' zip. verified is the text 'true'/'false'."""
    trucks = []
    for truck in rates.truck_rows():
        trucks.append({
            "truck_type": str(truck.truck_type),
            "payload_tons": float(truck.payload_tons),
            "km_per_liter": float(truck.km_per_liter),
            "maintenance_php_per_km": float(truck.maintenance_php_per_km),
            "drivers": int(truck.drivers),
            "helpers": int(truck.helpers),
            "verified": _verified_text(truck.verified),
        })
    crew = []
    for rate in rates.crew_rows():
        crew.append({
            "role": str(rate.role),
            "daily_rate_php": float(rate.daily_rate_php),
            "meal_allowance_php_per_day": float(rate.meal_allowance_php_per_day),
            "verified": _verified_text(rate.verified),
        })
    fees = []
    for row in rates.fee_rows():
        data = {"from_name": str(row.from_name), "to_name": str(row.to_name)}
        for truck_name in rates.truck_names():
            data[fee_column_name(truck_name)] = float(rates.fee(row.from_name, row.to_name,
                                                                truck_name))
        data["note"] = str(row.note)
        data["verified"] = _verified_text(row.verified)
        fees.append(data)
    return {"trucks": trucks, "crew": crew, "fees": fees}
