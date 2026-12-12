# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/network.py
# Description: Builds the Network: loads the data, fills the hash
#              table (facility names + city keys), builds the weighted
#              graph, checks connectivity.
# Group members: Feevol Into
# ==============================================================

import os

from src.cost_model import cost_per_ton
from src.data_loader import DataError, load_config, load_edges, load_nodes
from src.graph import Graph
from src.hash_table import HashTable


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
    def __init__(self, graph, lookup, nodes, edges, config):
        self.graph = graph        # Graph, node i == nodes[i]
        self.lookup = lookup      # HashTable: facility name OR city -> NodeInfo
        self.nodes = nodes        # list[NodeRecord]
        self.edges = edges        # list[EdgeRecord]
        self.config = config      # CostConfig used for the weights

    def find(self, name):
        """Every user-typed or selected name is resolved here (D-010).
        Accepts a facility name or a city name (D-024)."""
        return self.lookup.get(name)

    def indices_of_type(self, node_type):
        return [index for index, record in enumerate(self.nodes)
                if record.node_type == node_type]

    def reweighted(self, config):
        """Return a NEW Network whose graph is a copy with weights from
        `config`. self is never modified (D-018), so a what-if diesel price
        cannot disturb results already computed from the original."""
        new_graph = self.graph.copy()
        for edge in new_graph.edge_list():
            new_graph.set_weight(edge, cost_per_ton(edge.distance_km, config))
        return Network(new_graph, self.lookup, self.nodes, self.edges, config)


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
# SECTION: Builder
# --------------------------------------------------------------
def build_network(data_dir="data"):
    """Load data/ files and build the Network.
    Raises DataError for duplicate names, unknown edge endpoints,
    duplicate corridors, or a disconnected graph."""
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
        weight = cost_per_ton(edge_record.distance_km, config)
        try:
            graph.add_edge(start.index, end.index, weight, edge_record.distance_km)
        except ValueError as error:
            raise DataError(f"edges.csv row {row_number}: {error}") from None

    if not graph.is_connected():
        raise DataError("edges.csv: the network is not connected")

    # City keys are added only after the edges are resolved, so edges.csv
    # must still use facility names (a city there is an unknown node).
    add_city_keys(lookup, nodes)

    return Network(graph, lookup, nodes, edges, config)
