# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/gui_fixtures.py
# Description: Small hard-coded fake network and fake algorithm
#              results so the GUI can be built and tested before the
#              real core (dev-core, dev-algorithms) is integrated.
#              GUI development only: NOT used by the real app.
# Group members: Feevol Into
# ==============================================================
#
# Every class here copies the attribute and method names of the real
# classes in docs/INTERFACES.md (§1, §3, §4, §5, §7, §9, §10), so the
# GUI code cannot tell the difference. The "algorithms" here are
# deliberately simple stand-ins (exhaustive path search, a hard-coded
# MST); the graded implementations live in src/kruskal.py,
# src/dijkstra.py and src/routing.py.

# --------------------------------------------------------------
# SECTION: Fake data records (copies of data_loader classes)
# --------------------------------------------------------------
class FakeNodeRecord:
    def __init__(self, name, node_type, city, province, lat, lon,
                 materials, stock_capacity_tons):
        self.name = name
        self.node_type = node_type
        self.city = city
        self.province = province
        self.lat = lat
        self.lon = lon
        self.materials = materials
        self.stock_capacity_tons = stock_capacity_tons


class FakeEdgeRecord:
    def __init__(self, from_name, to_name, distance_km, verified=False):
        self.from_name = from_name
        self.to_name = to_name
        self.distance_km = distance_km
        self.verified = verified


class FakeCostConfig:
    def __init__(self, diesel_price_php_per_liter, truck_km_per_liter,
                 other_cost_php_per_km, payload_tons):
        self.diesel_price_php_per_liter = diesel_price_php_per_liter
        self.truck_km_per_liter = truck_km_per_liter
        self.other_cost_php_per_km = other_cost_php_per_km
        self.payload_tons = payload_tons


def fake_cost_per_ton(distance_km, config):
    """Same formula as SPEC §5, rounded to 2 decimals."""
    per_km = (config.diesel_price_php_per_liter / config.truck_km_per_liter
              + config.other_cost_php_per_km)
    return round(distance_km * per_km / config.payload_tons, 2)


# --------------------------------------------------------------
# SECTION: Fake hash table (chaining with plain lists)
# --------------------------------------------------------------
class FakeHashTable:
    def __init__(self, capacity=11):
        self._capacity = capacity
        self._buckets = [[] for _ in range(capacity)]   # each: [original_name, value]
        self._size = 0

    @staticmethod
    def normalize_key(name):
        return " ".join(name.strip().split()).lower()

    def hash_key(self, key):
        total = 0
        for character in self.normalize_key(key):
            total = (total * 31 + ord(character)) % self._capacity
        return total

    def put(self, name, value):
        bucket = self._buckets[self.hash_key(name)]
        key = self.normalize_key(name)
        for pair in bucket:
            if self.normalize_key(pair[0]) == key:
                pair[1] = value
                return
        bucket.append([name, value])
        self._size += 1

    def get(self, name):
        located = self.locate(name)
        if located is None:
            return None
        return self._buckets[located[0]][located[1]][1]

    def contains(self, name):
        return self.locate(name) is not None

    def size(self):
        return self._size

    def capacity(self):
        return self._capacity

    def load_factor(self):
        return self._size / self._capacity

    def locate(self, name):
        bucket_index = self.hash_key(name)
        key = self.normalize_key(name)
        position = 0
        for pair in self._buckets[bucket_index]:
            if self.normalize_key(pair[0]) == key:
                return (bucket_index, position)
            position += 1
        return None

    def bucket_lengths(self):
        return [len(bucket) for bucket in self._buckets]

    def keys(self):
        return [pair[0] for bucket in self._buckets for pair in bucket]


# --------------------------------------------------------------
# SECTION: Fake graph (adjacency lists)
# --------------------------------------------------------------
class FakeEdge:
    def __init__(self, u, v, weight, distance_km):
        if u > v:
            u, v = v, u
        self.u = u
        self.v = v
        self.weight = weight
        self.distance_km = distance_km


class FakeGraph:
    def __init__(self):
        self._names = []
        self._adjacency = []
        self._edges = []

    def add_node(self, name):
        self._names.append(name)
        self._adjacency.append([])
        return len(self._names) - 1

    def add_edge(self, u, v, weight, distance_km):
        edge = FakeEdge(u, v, weight, distance_km)
        self._edges.append(edge)
        self._adjacency[u].append((v, edge))
        self._adjacency[v].append((u, edge))
        return edge

    def node_count(self):
        return len(self._names)

    def edge_count(self):
        return len(self._edges)

    def name_of(self, index):
        return self._names[index]

    def neighbors(self, u):
        return list(self._adjacency[u])

    def edge_list(self):
        return list(self._edges)

    def set_weight(self, edge, new_weight):
        edge.weight = new_weight

    def copy(self):
        return self.subgraph_from_edges(self._edges)

    def is_connected(self):
        if not self._names:
            return True
        seen = [False] * len(self._names)
        stack = [0]
        seen[0] = True
        while stack:
            current = stack.pop()
            for neighbor, _edge in self._adjacency[current]:
                if not seen[neighbor]:
                    seen[neighbor] = True
                    stack.append(neighbor)
        return all(seen)

    def subgraph_from_edges(self, edges):
        new_graph = FakeGraph()
        for name in self._names:
            new_graph.add_node(name)
        for edge in edges:
            new_graph.add_edge(edge.u, edge.v, edge.weight, edge.distance_km)
        return new_graph


# --------------------------------------------------------------
# SECTION: Fake network (same attributes as src.network.Network)
# --------------------------------------------------------------
FAKE_LOOKUP_CAPACITY = 17      # 7 facility + 7 city + 1 short city key


def city_keys(city):
    """'Davao City' -> ['Davao City', 'Davao']; 'Tagum' -> ['Tagum']."""
    keys = [city]
    if city.endswith(" City") and len(city) > len(" City"):
        keys.append(city[:-len(" City")])
    return keys


class FakeNodeInfo:
    def __init__(self, index, record):
        self.index = index
        self.record = record


class FakeNetwork:
    def __init__(self, nodes, edges, config):
        self.nodes = nodes
        self.edges = edges
        self.config = config
        self.graph = FakeGraph()
        self.lookup = FakeHashTable(FAKE_LOOKUP_CAPACITY)
        for record in nodes:
            index = self.graph.add_node(record.name)
            self.lookup.put(record.name, FakeNodeInfo(index, record))
        # D-024: city names (and "X City" -> "X") are extra keys for the
        # same NodeInfo, added only if not already a key (facility wins).
        for record in nodes:
            info = self.lookup.get(record.name)
            for city_key in city_keys(record.city):
                if not self.lookup.contains(city_key):
                    self.lookup.put(city_key, info)
        for edge_record in edges:
            u = self.lookup.get(edge_record.from_name).index
            v = self.lookup.get(edge_record.to_name).index
            weight = fake_cost_per_ton(edge_record.distance_km, config)
            self.graph.add_edge(u, v, weight, edge_record.distance_km)

    def find(self, name):
        return self.lookup.get(name)

    def indices_of_type(self, node_type):
        return [i for i in range(len(self.nodes))
                if self.nodes[i].node_type == node_type]

    def reweighted(self, config):
        return FakeNetwork(self.nodes, self.edges, config)


FAKE_NODES = [
    # name, type, city, province, lat, lon, materials, capacity
    ("Davao Main Supply", "Supplier", "Davao City", "Davao del Sur",
     7.07, 125.61, ["cement", "steel bars", "plywood"], 5000.0),
    ("CDO North Supply", "Supplier", "Cagayan de Oro", "Misamis Oriental",
     8.48, 124.65, ["cement", "gravel", "roofing"], 4200.0),
    ("Tagum Hardware Branch", "Branch", "Tagum", "Davao del Norte",
     7.45, 125.81, ["cement", "paint"], 900.0),
    ("Butuan Hardware Branch", "Branch", "Butuan", "Agusan del Norte",
     8.95, 125.54, ["steel bars", "plywood"], 850.0),
    ("Valencia Transit Depot", "Depot", "Valencia", "Bukidnon",
     7.91, 125.09, ["cement", "gravel"], 2500.0),
    ("Mati Coastal Project", "Project site", "Mati", "Davao Oriental",
     6.95, 126.22, ["cement", "steel bars"], 300.0),
    ("Kidapawan School Project", "Project site", "Kidapawan", "Cotabato",
     7.01, 125.09, ["plywood", "roofing"], 250.0),
]

FAKE_EDGES = [
    ("Davao Main Supply", "Tagum Hardware Branch", 55.0),
    ("Davao Main Supply", "Valencia Transit Depot", 150.0),
    ("Davao Main Supply", "Kidapawan School Project", 110.0),
    ("Tagum Hardware Branch", "Mati Coastal Project", 90.0),
    ("Tagum Hardware Branch", "Butuan Hardware Branch", 230.0),
    ("Mati Coastal Project", "Butuan Hardware Branch", 280.0),
    ("Butuan Hardware Branch", "CDO North Supply", 190.0),
    ("CDO North Supply", "Valencia Transit Depot", 90.0),
    ("Kidapawan School Project", "Valencia Transit Depot", 160.0),
]


def build_fake_network():
    """Small hard-coded network: 7 nodes, 9 edges, all four node types."""
    nodes = [FakeNodeRecord(*row) for row in FAKE_NODES]
    edges = [FakeEdgeRecord(a, b, km) for (a, b, km) in FAKE_EDGES]
    config = FakeCostConfig(diesel_price_php_per_liter=60.0,
                            truck_km_per_liter=3.5,
                            other_cost_php_per_km=25.0,
                            payload_tons=15.0)
    return FakeNetwork(nodes, edges, config)


# --------------------------------------------------------------
# SECTION: Fake algorithm results (copies of kruskal/dijkstra/routing)
# --------------------------------------------------------------
class FakeKruskalStep:
    def __init__(self, edge, accepted, reason, running_total):
        self.edge = edge
        self.accepted = accepted
        self.reason = reason
        self.running_total = running_total


class FakeMSTResult:
    def __init__(self, edges, total_cost, total_distance_km, steps):
        self.edges = edges
        self.total_cost = total_cost
        self.total_distance_km = total_distance_km
        self.steps = steps


class FakePathResult:
    def __init__(self, node_indices, edges, total_cost, total_distance_km):
        self.node_indices = node_indices
        self.edges = edges
        self.total_cost = total_cost
        self.total_distance_km = total_distance_km


class FakeRouteComparison:
    def __init__(self, cheapest, contracted_only, extra_cost, extra_percent):
        self.cheapest = cheapest
        self.contracted_only = contracted_only
        self.extra_cost = extra_cost
        self.extra_percent = extra_percent


# The fixture MST is hard-coded (edge pairs by name), not computed.
FAKE_MST_PAIRS = [
    ("Davao Main Supply", "Tagum Hardware Branch"),
    ("CDO North Supply", "Valencia Transit Depot"),
    ("Tagum Hardware Branch", "Mati Coastal Project"),
    ("Davao Main Supply", "Kidapawan School Project"),
    ("Davao Main Supply", "Valencia Transit Depot"),
    ("Butuan Hardware Branch", "CDO North Supply"),
]


def _is_fake_mst_edge(graph, edge):
    names = (graph.name_of(edge.u), graph.name_of(edge.v))
    for a, b in FAKE_MST_PAIRS:
        if names == (a, b) or names == (b, a):
            return True
    return False


def fake_kruskal_mst(graph):
    ordered = sorted(graph.edge_list(), key=lambda e: (e.weight, e.u, e.v))
    chosen, steps, running_total = [], [], 0.0
    for edge in ordered:
        accepted = _is_fake_mst_edge(graph, edge)
        if accepted:
            chosen.append(edge)
            running_total = round(running_total + edge.weight, 2)
        steps.append(FakeKruskalStep(edge, accepted,
                                     "added" if accepted else "would form a cycle",
                                     running_total))
    total_km = sum(edge.distance_km for edge in chosen)
    return FakeMSTResult(chosen, running_total, total_km, steps)


def fake_shortest_path(graph, source, target):
    """Stand-in: tries every simple path (fine for 7 nodes)."""
    best = [None]

    def explore(current, visited, edges, cost):
        if best[0] is not None and cost >= best[0].total_cost:
            return
        if current == target:
            best[0] = FakePathResult(list(visited), list(edges), round(cost, 2),
                                     sum(edge.distance_km for edge in edges))
            return
        for neighbor, edge in graph.neighbors(current):
            if neighbor not in visited:
                explore(neighbor, visited + [neighbor], edges + [edge],
                        cost + edge.weight)

    explore(source, [source], [], 0.0)
    return best[0]


def fake_compare_routes(graph, mst, source, target):
    cheapest = fake_shortest_path(graph, source, target)
    contracted = fake_shortest_path(graph.subgraph_from_edges(mst.edges),
                                    source, target)
    extra = round(contracted.total_cost - cheapest.total_cost, 2)
    percent = 0.0
    if cheapest.total_cost > 0:
        percent = round(extra / cheapest.total_cost * 100.0, 2)
    return FakeRouteComparison(cheapest, contracted, extra, percent)


def fake_cheapest_supplier(graph, destination, supplier_indices):
    results = []
    for supplier in supplier_indices:
        path = fake_shortest_path(graph, supplier, destination)
        if path is not None:
            results.append((supplier, path))
    return sorted(results, key=lambda pair: pair[1].total_cost)


def fake_order_total(path, tons):
    return round(path.total_cost * tons, 2)
