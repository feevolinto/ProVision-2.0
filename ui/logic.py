# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        ui/logic.py
# Description: Pure view helpers for the single page (D-040): turn core
#              results (network, MST, paths, cost breakdowns, hash
#              table) into lists, rows and choices the page shows.
#              Computes no paths, trees, hashes or cost formulas.
#              Standard library only (also used by main.py --selftest).
# Group members: Feevol Into
# ==============================================================

import math

from ui.theme import DRIVER_COLOR, FUEL_COLOR, MAINTENANCE_COLOR, TOLLS_COLOR
from ui.formatters import km, peso, percent


# --------------------------------------------------------------
# SECTION: Node lists, delivery types and click-to-fill (D-044)
# --------------------------------------------------------------
DELIVERY_TYPES = ["Branch", "Project site"]
DIRECT_LABEL = "Direct (no depot)"
LAYERS = [("all", "All corridors"), ("contracted", "Contracted network"), ("route", "My route")]


def layer_label(layer):
    for key, label in LAYERS:
        if key == layer:
            return label
    return layer


def names_of_type(network, node_type):
    """Facility names of one node type, alphabetical (uses network.nodes,
    never lookup.keys(), which also holds city keys)."""
    return sorted(network.nodes[i].name for i in network.indices_of_type(node_type))


def via_choices(network):
    """'Direct (no depot)' first, then every depot."""
    return [DIRECT_LABEL] + names_of_type(network, "Depot")


def via_name(choice):
    """Via selectbox value -> depot name, or None for a direct delivery."""
    if choice is None or choice == DIRECT_LABEL:
        return None
    return choice


def plan_field_for(node_type):
    """Which Plan-panel field a clicked marker fills (D-044):
    'source' (①), 'via' (②), 'target' (③) or None."""
    if node_type == "Supplier":
        return "source"
    if node_type == "Depot":
        return "via"
    if node_type in DELIVERY_TYPES:
        return "target"
    return None


SEARCH_TYPE_ORDER = ["Supplier", "Depot", "Branch", "Project site"]


def hub_types(network):
    """Facility name -> node type (for the search dropdown labels)."""
    return {record.name: record.node_type for record in network.nodes}


def search_options(network):
    """Every facility name for the top-bar dropdown: suppliers, depots,
    branches, project sites, each group alphabetical (SP13)."""
    types = hub_types(network)

    def order(name):
        node_type = types[name]
        rank = (SEARCH_TYPE_ORDER.index(node_type) if node_type in SEARCH_TYPE_ORDER
                else len(SEARCH_TYPE_ORDER))
        return (rank, name)
    return sorted(types, key=order)


def search_label(name, types):
    """'Davao Main Supply · Supplier'; free text (not a hub name) as typed."""
    if name in types:
        return f"{name} · {types[name]}"
    return str(name)


def pick_default(choices, preferred):
    """preferred if it is in choices, else the first choice (None if empty)."""
    if preferred in choices:
        return preferred
    return choices[0] if choices else None


# --------------------------------------------------------------
# SECTION: Edges (matched by edge_id or endpoints, never identity)
# --------------------------------------------------------------
def edge_key(edge):
    """(smaller index, larger index). Contracted-only route edges are new
    Edge objects (subgraph copy), so edges are compared by endpoints."""
    if edge.u < edge.v:
        return (edge.u, edge.v)
    return (edge.v, edge.u)


def edges_not_in(all_edges, chosen_edges):
    """Edges of all_edges whose endpoints are not among chosen_edges."""
    chosen = [edge_key(edge) for edge in chosen_edges]
    return [edge for edge in all_edges if edge_key(edge) not in chosen]


def same_route(path_a, path_b):
    return list(path_a.node_indices) == list(path_b.node_indices)


def oriented_leg_points(shape, from_index, edge):
    """A corridor shape runs u -> v; reverse it when travelling v -> u."""
    points = list(shape)
    if from_index != edge.u:
        points.reverse()
    return points


def verified_counts(edge_records):
    """(corridors with verified km, all corridors) from network.edges."""
    verified = len([record for record in edge_records if record.verified])
    return verified, len(edge_records)


# --------------------------------------------------------------
# SECTION: Kruskal slider (D-036, D-044)
# --------------------------------------------------------------
def kruskal_view(steps, step_count):
    """State of the map after `step_count` steps (0 = nothing yet).
    Returns (accepted edges so far, current step or None)."""
    step_count = max(0, min(step_count, len(steps)))
    accepted = [step.edge for step in steps[:step_count] if step.accepted]
    current = steps[step_count - 1] if step_count > 0 else None
    return accepted, current


# --------------------------------------------------------------
# SECTION: Map view bounds
# --------------------------------------------------------------
def bounds_of(points):
    """[(south, west), (north, east)] around (lat, lon) points, or None."""
    if not points:
        return None
    lats = [float(point[0]) for point in points]
    lons = [float(point[1]) for point in points]
    return [(min(lats), min(lons)), (max(lats), max(lons))]


# --------------------------------------------------------------
# SECTION: 3D map text and timing (D-049; drawing only)
# --------------------------------------------------------------
def short_city(city):
    """'Davao City' -> 'Davao' (label on the 3D map)."""
    return city[:-len(" City")] if city.endswith(" City") else city


def length_shares(points):
    """For each (lat, lon) point, how far along the line it is: 0.0 at the
    start, 1.0 at the end. Used to time the moving lights, not for costs."""
    lengths = [0.0]
    for number in range(1, len(points)):
        lat_a, lon_a = points[number - 1]
        lat_b, lon_b = points[number]
        # A degree of longitude is shorter than a degree of latitude.
        east = (lon_b - lon_a) * math.cos(math.radians((lat_a + lat_b) / 2))
        lengths.append(lengths[-1] + math.hypot(lat_b - lat_a, east))
    total = lengths[-1]
    if total <= 0:
        return [0.0] * (len(points) - 1) + [1.0]
    shares = [round(length / total, 5) for length in lengths]
    shares[-1] = 1.0
    return shares


def costs_along(points, start_cost, end_cost):
    """Cumulative ₱/ton at each point of one leg: start_cost at its first
    hub, end_cost at its last, spread by length in between."""
    costs = [start_cost + share * (end_cost - start_cost) for share in length_shares(points)]
    costs[0], costs[-1] = start_cost, end_cost           # exact at the hubs
    return costs


# --------------------------------------------------------------
# SECTION: Table rows
# --------------------------------------------------------------
def mst_rows(graph, mst):
    """Contracted corridors sorted by cost (cheapest first)."""
    rows = []
    for edge in mst.edges:
        rows.append({"From": graph.name_of(edge.u), "To": graph.name_of(edge.v),
                     "km": round(edge.distance_km, 1), "₱/ton": round(edge.weight, 2)})
    rows.sort(key=lambda row: (row["₱/ton"], row["From"], row["To"]))
    return rows


def leg_rows(graph, path, legs):
    """One row per leg (legs = leg_breakdowns(path.edges, ...)), travel order."""
    rows = []
    indices = path.node_indices
    for number in range(len(legs)):
        leg = legs[number]
        rows.append({"#": number + 1,
                     "From → To": f"{graph.name_of(indices[number])} → "
                                  f"{graph.name_of(indices[number + 1])}",
                     "km": round(leg.distance_km, 1),
                     "Fuel ₱": round(leg.fuel_cost, 2),
                     "Other ₱": round(leg.other_cost, 2),
                     "Subtotal ₱": round(leg.total_cost, 2)})
    return rows


def contracted_csv_rows(mst_json):
    """mst_to_json(...)['edges'] -> flat rows for the contracted-network CSV."""
    rows = []
    for edge in mst_json["edges"]:
        rows.append({"edge_id": edge.get("edge_id"), "from": edge["from"], "to": edge["to"],
                     "distance_km": edge["distance_km"],
                     "weight_php_per_ton": edge["weight_php_per_ton"]})
    return rows


# --------------------------------------------------------------
# SECTION: Results (cost breakdown, supplier tip)
# --------------------------------------------------------------
def breakdown_segments(breakdown):
    """(label, amount text, value, colour) for the stacked cost bar."""
    return [
        ("Fuel", peso(breakdown.fuel_cost), breakdown.fuel_cost, FUEL_COLOR),
        ("Driver & helper", peso(breakdown.driver_cost), breakdown.driver_cost, DRIVER_COLOR),
        ("Tolls & fees", peso(breakdown.tolls_fees_cost), breakdown.tolls_fees_cost, TOLLS_COLOR),
        ("Maintenance", peso(breakdown.maintenance_cost), breakdown.maintenance_cost,
         MAINTENANCE_COLOR),
    ]


def result_tiles(breakdown):
    """(label, value) for the six result tiles."""
    return [
        ("Total cost", peso(breakdown.total_cost)),
        ("Fuel", peso(breakdown.fuel_cost)),
        ("Other costs", peso(breakdown.other_cost)),
        ("Distance", km(breakdown.distance_km)),
        ("Trips", str(breakdown.trips)),
        ("₱ per ton", peso(breakdown.cost_per_ton)),
    ]


def supplier_tip(ranking, current_source):
    """From cheapest_supplier(): (best supplier index, its path, current
    supplier's path) when another supplier is strictly cheaper, else None."""
    if not ranking:
        return None
    best_index, best_path = ranking[0]
    current_path = None
    for supplier_index, path in ranking:
        if supplier_index == current_source:
            current_path = path
    if best_index == current_source or current_path is None:
        return None
    if best_path.total_cost >= current_path.total_cost:
        return None
    return best_index, best_path, current_path


def comparison_callout_text(comparison):
    """Callout under the tiles (₱/ton of the contracted-only route)."""
    contracted = comparison.contracted_only
    if same_route(comparison.cheapest, contracted):
        return (f"Contracted corridors only: {peso(contracted.total_cost)}/ton — same route: "
                "every leg is already a contracted corridor.")
    return (f"Contracted corridors only: {peso(contracted.total_cost)}/ton "
            f"(+{peso(comparison.extra_cost)}, +{percent(comparison.extra_percent)}) — "
            "dark line on the map.")


# --------------------------------------------------------------
# SECTION: Hash table view (D-024, D-044)
# --------------------------------------------------------------
def bucket_chains(lookup):
    """chains[b] = keys stored in bucket b, in chain order. Built only
    from the table's own methods (bucket_lengths, keys, locate)."""
    lengths = lookup.bucket_lengths()
    chains = [[None] * length for length in lengths]
    for key in lookup.keys():
        bucket, position = lookup.locate(key)
        chains[bucket][position] = key
    return chains


def non_empty_bucket_rows(lookup, highlight_bucket=None):
    rows = []
    chains = bucket_chains(lookup)
    for index in range(len(chains)):
        chain = chains[index]
        if chain:
            rows.append({"Bucket": index, "Chain length": len(chain),
                         "Keys (chain order)": " → ".join(chain),
                         "Last search": "◀" if index == highlight_bucket else ""})
    return rows


def bucket_summary(lookup):
    """Numbers for the hash table view."""
    lengths = lookup.bucket_lengths()
    used = len([length for length in lengths if length > 0])
    return {"capacity": lookup.capacity(), "keys": lookup.size(),
            "load_factor": lookup.load_factor(), "used": used,
            "empty": len(lengths) - used, "longest": max(lengths) if lengths else 0,
            "collisions": len([length for length in lengths if length > 1])}


def node_table_rows(network):
    return [{"name": r.name, "node_type": r.node_type, "city": r.city, "province": r.province,
             "lat": r.lat, "lon": r.lon, "materials": "; ".join(r.materials),
             "stock_capacity_tons": r.stock_capacity_tons} for r in network.nodes]


def edge_table_rows(network):
    return [{"from_name": r.from_name, "to_name": r.to_name, "distance_km": r.distance_km,
             "verified": r.verified} for r in network.edges]


# --------------------------------------------------------------
# SECTION: Self-test sample (main.py --selftest)
# --------------------------------------------------------------
def pick_sample_route(network, mst, compare_routes):
    """(supplier name, destination name, comparison). Prefers the first pair
    whose contracted-only route differs from the cheapest. Names resolved
    through network.find() like the page does."""
    first = None
    for supplier_name in names_of_type(network, "Supplier"):
        for node_type in DELIVERY_TYPES:
            for destination_name in names_of_type(network, node_type):
                source = network.find(supplier_name).index
                target = network.find(destination_name).index
                comparison = compare_routes(network.graph, mst, source, target)
                if first is None:
                    first = (supplier_name, destination_name, comparison)
                if not same_route(comparison.cheapest, comparison.contracted_only):
                    return (supplier_name, destination_name, comparison)
    return first
