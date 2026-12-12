# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/network.py
# Description: Builds the Network: loads the data, fills the hash
#              table (facility names + city keys), builds the weighted
#              graph (weights for one truck type, D-052), checks
#              connectivity, and attaches the rate tables (D-050) and the
#              road shapes used only for drawing (D-030).
# Group members: Feevol Into
# ==============================================================

import os

from src.cost_model import edge_cost_per_ton
from src.data_loader import (DataError, load_config, load_corridor_shapes,
                             load_edges, load_nodes)
from src.graph import Graph
from src.hash_table import HashTable
from src.rates import build_rate_tables


# --------------------------------------------------------------
# SECTION: Node info stored in the hash table
# --------------------------------------------------------------
class NodeInfo:
    """Value stored under each facility name: graph index + full record."""

    def __init__(self, index, record):
        self.index = index
        self.record = record

    def __repr__(self):
        return f"NodeInfo({self.index}, {self.record.name!r})"


# --------------------------------------------------------------
# SECTION: Network
# --------------------------------------------------------------
class Network:
    def __init__(self, graph, lookup, nodes, edges, config, shapes=None,
                 rates=None, truck_name=None):
        self.graph = graph        # Graph, node i == nodes[i]
        self.lookup = lookup      # HashTable: facility name OR city -> NodeInfo
        self.nodes = nodes        # list[NodeRecord]
        self.edges = edges        # list[EdgeRecord]
        self.config = config      # CostConfig used for the weights
        # shapes[edge_id] = list of (lat, lon) along the road, or None when no
        # real shape is known (D-030). A list indexed by edge_id, not a dict.
        if shapes is None:
            shapes = [None] * graph.edge_count()
        self.shapes = shapes
        # Rate tables (D-050) and the truck the current weights are for (D-052).
        self.rates = rates
        self.truck_name = truck_name if truck_name is not None else config.planning_truck

    def find(self, name):
        """Every user-typed or selected name is resolved here (D-010).
        Accepts a facility name or a city name (D-024)."""
        return self.lookup.get(name)

    def indices_of_type(self, node_type):
        return [index for index, record in enumerate(self.nodes)
                if record.node_type == node_type]

    def reweighted(self, config, rates=None, truck_name=None):
        """Return a NEW Network whose graph is a copy with weights for
        `truck_name` from `config` and `rates` (None = keep self's).
        self is never modified (D-018), so a what-if price or truck cannot
        disturb results already computed from the original."""
        new_rates = self.rates if rates is None else rates
        new_truck = self.truck_name if truck_name is None else truck_name
        new_graph = self.graph.copy()
        set_truck_weights(new_graph, new_truck, new_rates, config)
        # Shapes (drawing only) carry over unchanged.
        return Network(new_graph, self.lookup, self.nodes, self.edges, config,
                       self.shapes, new_rates, new_truck)

    def shape_of(self, edge):
        """(lat, lon) points to draw for `edge`, in the edge's u -> v order.
        Falls back to a straight line between the two nodes when no road
        shape was loaded for this corridor."""
        edge_id = edge.edge_id
        if 0 <= edge_id < len(self.shapes) and self.shapes[edge_id] is not None:
            return list(self.shapes[edge_id])
        start = self.nodes[edge.u]
        end = self.nodes[edge.v]
        return [(start.lat, start.lon), (end.lat, end.lon)]


# --------------------------------------------------------------
# SECTION: Weights for one truck type (D-052)
# --------------------------------------------------------------
def set_truck_weights(graph, truck_name, rates, config):
    """Set every edge weight of `graph` to the ₱/ton for `truck_name`.
    Only ever called on a fresh graph or a fresh copy (D-018)."""
    for edge in graph.edge_list():
        weight = edge_cost_per_ton(edge.distance_km, graph.name_of(edge.u),
                                   graph.name_of(edge.v), truck_name, rates, config)
        graph.set_weight(edge, weight)


# --------------------------------------------------------------
# SECTION: City keys (D-024)
# --------------------------------------------------------------
CITY_SUFFIX = " city"


def city_keys_for(city):
    """The city as written, plus the short form when it ends in " City"
    ("Davao City" -> also "Davao"), so users can type either."""
    keys = [city]
    normalized = HashTable.normalize_key(city)
    if normalized.endswith(CITY_SUFFIX) and len(normalized) > len(CITY_SUFFIX):
        keys.append(" ".join(city.split())[:-len(CITY_SUFFIX)])
    return keys


def add_city_keys(lookup, nodes):
    """Put each node's city into the SAME hash table, pointing to the SAME
    NodeInfo as its facility. A key already present is skipped, so a facility
    name always wins over a city and the first node with a city wins."""
    for record in nodes:
        info = lookup.get(record.name)
        for key in city_keys_for(record.city):
            if key.strip() and not lookup.contains(key):
                lookup.put(key, info)


# --------------------------------------------------------------
# SECTION: Road shapes (D-030, drawing only)
# --------------------------------------------------------------
def match_shapes_to_edges(graph, lookup, corridor_shapes):
    """Return a list indexed by edge_id holding each edge's road shape in
    u -> v order, or None if the shapes file has no matching corridor.
    A shape matches by from_name/to_name in either direction; names go
    through the hash table like every other name. Unknown names are skipped
    (the corridor just falls back to a straight line)."""
    shapes = [None] * graph.edge_count()
    edges = graph.edge_list()
    for corridor in corridor_shapes:
        start = lookup.get(corridor.from_name)
        end = lookup.get(corridor.to_name)
        if start is None or end is None:
            continue
        for edge in edges:
            if edge.u == start.index and edge.v == end.index:
                shapes[edge.edge_id] = list(corridor.coordinates)
            elif edge.u == end.index and edge.v == start.index:
                # Stored B -> A for edge A-B: reverse so it runs u -> v.
                shapes[edge.edge_id] = list(reversed(corridor.coordinates))
    return shapes


# --------------------------------------------------------------
# SECTION: Builder
# --------------------------------------------------------------
def build_network(data_dir="data"):
    """Load data/ files and build the Network, weighted for the planning truck.
    Raises DataError for duplicate names, unknown edge endpoints,
    duplicate corridors, a disconnected graph, bad rate tables, or a
    planning_truck that is not in trucks.csv."""
    nodes = load_nodes(os.path.join(data_dir, "nodes.csv"))
    edges = load_edges(os.path.join(data_dir, "edges.csv"))
    config = load_config(os.path.join(data_dir, "config.json"))

    graph = Graph()
    lookup = HashTable()

    # Nodes: graph index i matches nodes[i]; each one goes in the hash table.
    for record in nodes:
        if lookup.contains(record.name):
            raise DataError(f"nodes.csv: duplicate facility name '{record.name}'")
        index = graph.add_node(record.name)
        lookup.put(record.name, NodeInfo(index, record))

    # Edges: endpoint names are resolved through the hash table.
    for row_number, edge_record in enumerate(edges, start=2):
        start = lookup.get(edge_record.from_name)
        end = lookup.get(edge_record.to_name)
        for name, info in ((edge_record.from_name, start), (edge_record.to_name, end)):
            if info is None:
                raise DataError(f"edges.csv row {row_number}: unknown node '{name}'")
        try:
            # Placeholder weight; set_truck_weights fills in the real ₱/ton below.
            graph.add_edge(start.index, end.index, 1.0, edge_record.distance_km)
        except ValueError as error:
            raise DataError(f"edges.csv row {row_number}: {error}") from None

    if not graph.is_connected():
        raise DataError("edges.csv: the network is not connected")

    # Rate tables are loaded after the graph checks, so a bad edges.csv is
    # reported as such (not as a missing corridor in corridor_fees.csv).
    rates = build_rate_tables(data_dir)
    if not rates.trucks.contains(config.planning_truck):
        raise DataError(f"config.json: 'planning_truck' {config.planning_truck!r} is "
                        f"not in trucks.csv (known: {', '.join(rates.truck_names())})")
    # Use the name as written in trucks.csv, whatever case config.json used.
    planning_truck = rates.truck(config.planning_truck).truck_type

    # The contracted network (MST) is planned for the fleet's planning truck.
    set_truck_weights(graph, planning_truck, rates, config)

    # City keys are added only after the edges are resolved, so edges.csv
    # must still use facility names (a city there is an unknown node).
    add_city_keys(lookup, nodes)

    # Road shapes are optional: a missing file gives [] -> straight lines.
    corridor_shapes = load_corridor_shapes(os.path.join(data_dir, "corridor_shapes.geojson"))
    shapes = match_shapes_to_edges(graph, lookup, corridor_shapes)

    return Network(graph, lookup, nodes, edges, config, shapes, rates, planning_truck)
