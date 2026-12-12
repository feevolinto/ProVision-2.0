# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/serializers.py
# Description: Turns nodes, edges, MST, path and route results, and
#              the delivery plan with its cost breakdown (D-042), into
#              plain JSON-ready dicts/lists (D-018).
# Group members: Feevol Into
# ==============================================================

# This file is NOT a data-structure file, so dicts and lists are allowed.
# It reads algorithm results only through attributes, so it never imports
# src.kruskal / src.dijkstra / src.routing at runtime (INTERFACES §5a).
# Every number is converted with float()/int() so json.dumps always works.

from src.cost_model import cost_breakdown, leg_breakdowns


# --------------------------------------------------------------
# SECTION: Nodes and edges
# --------------------------------------------------------------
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
    return [edge_to_json(graph, edge, network) for edge in edges]


def _config_to_json(config):
    """Every rate, the truck used, and the derived other ₱/km (D-042)."""
    return {
        "diesel_price_php_per_liter": float(config.diesel_price_php_per_liter),
        "truck_name": str(config.truck_name),
        "truck_km_per_liter": float(config.truck_km_per_liter),
        "payload_tons": float(config.payload_tons),
        "driver_php_per_km": float(config.driver_php_per_km),
        "tolls_fees_php_per_km": float(config.tolls_fees_php_per_km),
        "maintenance_php_per_km": float(config.maintenance_php_per_km),
        "other_cost_php_per_km": float(config.other_cost_php_per_km),
    }


# --------------------------------------------------------------
# SECTION: Whole network
# --------------------------------------------------------------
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
    }


# --------------------------------------------------------------
# SECTION: Algorithm results
# --------------------------------------------------------------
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
# SECTION: Delivery plan and cost breakdown (D-042)
# --------------------------------------------------------------
BREAKDOWN_FLOAT_FIELDS = ["distance_km", "tons", "fuel_liters", "fuel_cost",
                          "driver_cost", "tolls_fees_cost", "maintenance_cost",
                          "other_cost", "total_cost", "cost_per_ton"]


def breakdown_to_json(breakdown):
    """CostBreakdown -> dict with every field under the same name.
    Values stay unrounded; the UI rounds for display."""
    data = {"trips": int(breakdown.trips)}
    for name in BREAKDOWN_FLOAT_FIELDS:
        data[name] = float(getattr(breakdown, name))
    return data


def _legs_to_json(graph, path, tons, config):
    """One flat dict per corridor of the path: from/to names plus that
    leg's breakdown, so the UI can write it straight into the plan CSV."""
    legs = []
    breakdowns = leg_breakdowns(path.edges, tons, config)
    # path.edges[i] runs from node_indices[i] to node_indices[i + 1].
    for position, leg in enumerate(breakdowns):
        row = {
            "from": graph.name_of(path.node_indices[position]),
            "to": graph.name_of(path.node_indices[position + 1]),
        }
        row.update(breakdown_to_json(leg))
        legs.append(row)
    return legs


def _path_km(path):
    """Route km summed from the edges (PathResult.total_distance_km is
    rounded to 2 dp), so the route breakdown equals the sum of its legs."""
    return sum(edge.distance_km for edge in path.edges)


def plan_to_json(network, comparison, tons, via=None):
    """The whole delivery plan for export: route, per-leg costs, the order
    breakdown, and the contracted-corridors-only comparison with its own
    breakdown. Uses network.config for every rate."""
    graph = network.graph
    config = network.config
    cheapest = comparison.cheapest
    contracted = comparison.contracted_only
    comparison_data = comparison_to_json(graph, comparison)
    comparison_data["contracted_breakdown"] = breakdown_to_json(
        cost_breakdown(_path_km(contracted), tons, config))
    return {
        "source": graph.name_of(cheapest.node_indices[0]),
        "via": None if via is None else graph.name_of(via),
        "target": graph.name_of(cheapest.node_indices[-1]),
        "tons": float(tons),
        "truck": str(config.truck_name),
        "config": _config_to_json(config),
        "route": path_to_json(graph, cheapest),
        "legs": _legs_to_json(graph, cheapest, tons, config),
        "breakdown": breakdown_to_json(
            cost_breakdown(_path_km(cheapest), tons, config)),
        "comparison": comparison_data,
    }
