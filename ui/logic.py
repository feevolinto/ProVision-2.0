# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        ui/logic.py
# Description: Pure view helpers: turn core results (network, MST,
#              paths, hash table) into rows and lists the pages show.
#              Computes no paths, trees or hashes. No Streamlit import.
# Group members: Feevol Into
# ==============================================================

from ui.formatters import km, peso, percent


# --------------------------------------------------------------
# SECTION: Node lists and delivery types
# --------------------------------------------------------------
DELIVERY_TYPES = [("Branch restock", "Branch"), ("Project site", "Project site")]


def delivery_labels():
    return [label for label, _node_type in DELIVERY_TYPES]


def destination_type_for(delivery_choice):
    """'Branch restock' -> 'Branch', 'Project site' -> 'Project site'."""
    for label, node_type in DELIVERY_TYPES:
        if label == delivery_choice:
            return node_type
    raise ValueError(f"Unknown delivery type: {delivery_choice}")


def delivery_label_for(node_type):
    """Reverse of destination_type_for; None for Supplier/Depot."""
    for label, known_type in DELIVERY_TYPES:
        if known_type == node_type:
            return label
    return None


def names_of_type(network, node_type):
    """Facility names of one node type, alphabetical (uses network.nodes,
    never lookup.keys(), which also holds city keys)."""
    return sorted(network.nodes[i].name for i in network.indices_of_type(node_type))


def names_of_types(network, node_types):
    names = []
    for node_type in node_types:
        names += names_of_type(network, node_type)
    return names


def route_actions_for(node_type):
    """Which buttons a clicked node gets (D-033)."""
    if node_type == "Supplier":
        return ["from"]
    if node_type in ("Branch", "Project site"):
        return ["to"]
    return []


# --------------------------------------------------------------
# SECTION: Edges (matched by endpoints, never by object identity)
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


def split_edges_by_visibility(network, edges, visible_types):
    """(edges with both ends visible, the rest) for the node-type filter."""
    shown, hidden = [], []
    for edge in edges:
        ends_visible = (network.nodes[edge.u].node_type in visible_types
                        and network.nodes[edge.v].node_type in visible_types)
        (shown if ends_visible else hidden).append(edge)
    return shown, hidden


def same_route(path_a, path_b):
    return list(path_a.node_indices) == list(path_b.node_indices)


def oriented_leg_points(shape, from_index, edge):
    """A corridor shape runs u -> v; reverse it when travelling v -> u."""
    points = list(shape)
    if from_index != edge.u:
        points.reverse()
    return points


# --------------------------------------------------------------
# SECTION: Kruskal slider (D-036)
# --------------------------------------------------------------
def kruskal_view(steps, step_count):
    """State of the map after `step_count` steps (0 = nothing yet).
    Returns (accepted edges so far, current step or None)."""
    step_count = max(0, min(step_count, len(steps)))
    accepted = [step.edge for step in steps[:step_count] if step.accepted]
    current = steps[step_count - 1] if step_count > 0 else None
    return accepted, current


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


def path_leg_rows(graph, path):
    """One row per leg in travel order, with the running total."""
    rows = []
    running = 0.0
    indices = path.node_indices
    for leg in range(len(path.edges)):
        edge = path.edges[leg]
        running += edge.weight
        rows.append({"Leg": leg + 1, "From": graph.name_of(indices[leg]),
                     "To": graph.name_of(indices[leg + 1]),
                     "km": round(edge.distance_km, 1), "₱/ton": round(edge.weight, 2),
                     "Running ₱/ton": round(running, 2)})
    return rows


def supplier_ranking_rows(graph, ranking, order_tons, order_total_fn):
    """Ranked suppliers from cheapest_supplier(); order total via order_total."""
    rows = []
    rank = 1
    for supplier_index, path in ranking:
        rows.append({"Rank": rank, "Supplier": graph.name_of(supplier_index),
                     "₱/ton": round(path.total_cost, 2),
                     "km": round(path.total_distance_km, 1),
                     "Legs": len(path.edges),
                     "Order total ₱": order_total_fn(path, order_tons)})
        rank += 1
    return rows


# --------------------------------------------------------------
# SECTION: Overview KPI cards (D-032)
# --------------------------------------------------------------
def kpi_cards(kpis, diesel_price):
    """(label, value, help) for the 8 Overview cards."""
    return [
        ("Nodes", str(kpis.node_count), "Suppliers, branches, depots and project sites"),
        ("Corridors", str(kpis.corridor_count), "Road corridors between nodes"),
        ("Cost of all corridors", f"{peso(kpis.all_corridors_cost)}/ton",
         "Sum of every corridor's ₱/ton"),
        ("Contracted network cost", f"{peso(kpis.contracted_cost)}/ton",
         "Kruskal MST total"),
        ("Savings", f"{peso(kpis.savings)} ({percent(kpis.savings_percent)})",
         "All corridors minus contracted network"),
        ("Average ₱/ton per corridor", f"{peso(kpis.average_cost_per_ton)}/ton",
         "Mean corridor weight"),
        ("Contracted network length", km(kpis.contracted_km), "Total km of the MST"),
        ("Diesel price", f"{peso(diesel_price)}/L", "Current cost setting"),
    ]


# --------------------------------------------------------------
# SECTION: Hash table view (D-024)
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
                         "Last lookup": "◀" if index == highlight_bucket else ""})
    return rows


def bucket_summary(lookup):
    """Numbers for the hash table view."""
    lengths = lookup.bucket_lengths()
    used = len([length for length in lengths if length > 0])
    return {"capacity": lookup.capacity(), "keys": lookup.size(),
            "load_factor": lookup.load_factor(), "used": used,
            "empty": len(lengths) - used, "longest": max(lengths) if lengths else 0,
            "collisions": len([length for length in lengths if length > 1])}


# --------------------------------------------------------------
# SECTION: Self-test sample (main.py --selftest)
# --------------------------------------------------------------
def pick_sample_route(network, mst, compare_routes):
    """(supplier name, destination name, comparison). Prefers the first pair
    whose contracted-only route differs from the cheapest. Names resolved
    through network.find() like the pages do."""
    first = None
    for supplier_name in names_of_type(network, "Supplier"):
        for _label, node_type in DELIVERY_TYPES:
            for destination_name in names_of_type(network, node_type):
                source = network.find(supplier_name).index
                target = network.find(destination_name).index
                comparison = compare_routes(network.graph, mst, source, target)
                if first is None:
                    first = (supplier_name, destination_name, comparison)
                if not same_route(comparison.cheapest, comparison.contracted_only):
                    return (supplier_name, destination_name, comparison)
    return first
