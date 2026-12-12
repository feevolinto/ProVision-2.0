# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/serializers.py
# Description: Turns nodes, edges, MST, path and route results into
#              plain JSON-ready dicts/lists for a future web front end (D-018).
# Group members: Feevol Into
# ==============================================================

# This file is NOT a data-structure file, so dicts and lists are allowed.
# It reads algorithm results only through attributes, so it never imports
# src.kruskal / src.dijkstra / src.routing at runtime (INTERFACES §5a).
# Every number is converted with float()/int() so json.dumps always works.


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
    return {
        "diesel_price_php_per_liter": float(config.diesel_price_php_per_liter),
        "truck_km_per_liter": float(config.truck_km_per_liter),
        "other_cost_php_per_km": float(config.other_cost_php_per_km),
        "payload_tons": float(config.payload_tons),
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
