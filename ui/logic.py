# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        ui/logic.py
# Description: Pure view helpers for the single page (D-040): turn core
#              results (network, MST, paths, cost breakdowns, hash
#              table) into lists, rows and choices the page shows.
#              Also the rate-table helpers (D-050): apply editor edits,
#              filter corridors, validate values, rows -> records, and
#              the zip of 3 CSVs. Computes no paths, trees, hashes or
#              cost formulas. Standard library only (also used by
#              main.py --selftest).
# Group members: Feevol Into
# ==============================================================
"""Pure view helpers: core results in, plain lists and rows out (UI layer).

Used by the ui/ render functions, ui/state.py and main.py --selftest, and
unit-tested in tests/test_ui_logic.py. "Pure" means no Streamlit calls and
no session state: each function takes values and returns values, so it
can be tested without a browser.

The data these helpers read is always produced by the core: the network
(build_network), the MST and Kruskal steps (kruskal_mst), paths and route
comparisons (Dijkstra via compare_routes / cheapest_supplier), cost
breakdowns (src/planner.py) and the hash table (network.lookup). The
helpers only sort, filter, label and format; they compute no paths,
spanning trees, hashes or cost formulas. The rate-table helpers check the
user's edits and turn table rows back into the core's record types.
"""

import csv
import io
import math
import zipfile

from ui.formatters import km, peso, percent, trips_days_text
from ui.theme import CREW_COLOR, FUEL_COLOR, MAINTENANCE_COLOR, TOLLS_COLOR


# --------------------------------------------------------------
# SECTION: Node lists, delivery types and click-to-fill (D-044)
# --------------------------------------------------------------
# Option lists for the Plan panel and the search box, and which Plan field
# a clicked map marker fills.
DELIVERY_TYPES = ["Branch", "Project site"]
DIRECT_LABEL = "Direct (no depot)"
# (session-state value, label shown in the map layer picker)
LAYERS = [("all", "All corridors"), ("contracted", "Contracted network"), ("route", "My route")]


def layer_label(layer):
    """Picker label for a layer value, e.g. "route" -> "My route"
    (unknown values are returned unchanged)."""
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


# Order of the groups in the top-bar hub dropdown.
SEARCH_TYPE_ORDER = ["Supplier", "Depot", "Branch", "Project site"]


def hub_types(network):
    """Facility name -> node type (for the search dropdown labels)."""
    return {record.name: record.node_type for record in network.nodes}


def search_options(network):
    """Every facility name for the top-bar dropdown: suppliers, depots,
    branches, project sites, each group alphabetical (SP13)."""
    types = hub_types(network)

    def order(name):
        """Sort key: (group position, name); unknown types go last."""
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
# The same corridor can appear as different Edge objects (the full graph
# and the contracted-only copy), so edges are compared by their endpoints.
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
    """True when two Dijkstra paths visit the same nodes in the same order."""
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
# kruskal_mst records every edge it looked at (accepted or rejected); the
# slider shows the first N of those steps.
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
# The box the map zooms to so every given point is visible.
def bounds_of(points):
    """[(south, west), (north, east)] around (lat, lon) points, or None."""
    if not points:
        return None
    lats = [float(point[0]) for point in points]
    lons = [float(point[1]) for point in points]
    return [(min(lats), min(lons)), (max(lats), max(lons))]


# --------------------------------------------------------------
# SECTION: 3D map text and timing (D-057; drawing only)
# --------------------------------------------------------------
# Short labels and per-point numbers the 3D map needs to animate. The peso
# amounts come from Dijkstra; here they are only spread along the line.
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
# Lists of dicts (one dict per table row) for st.dataframe and the CSV
# downloads. Keys are the column headings.
def mst_rows(graph, mst):
    """Contracted corridors sorted by cost (cheapest first)."""
    rows = []
    for edge in mst.edges:
        rows.append({"From": graph.name_of(edge.u), "To": graph.name_of(edge.v),
                     "km": round(edge.distance_km, 1), "₱/ton": round(edge.weight, 2)})
    rows.sort(key=lambda row: (row["₱/ton"], row["From"], row["To"]))
    return rows


def leg_rows(graph, path, legs):
    """One row per leg (legs = leg_breakdowns(path.edges, ...)), travel order:
    km · fuel · crew · maintenance · fees · subtotal (D-050)."""
    rows = []
    indices = path.node_indices
    for number in range(len(legs)):
        leg = legs[number]
        rows.append({"#": number + 1,
                     "From → To": f"{graph.name_of(indices[number])} → "
                                  f"{graph.name_of(indices[number + 1])}",
                     "km": round(leg.route_km, 1),
                     "Fuel ₱": round(leg.fuel_cost, 2),
                     "Crew ₱": round(leg.crew_cost, 2),
                     "Maintenance ₱": round(leg.maintenance_cost, 2),
                     "Fees ₱": round(leg.tolls_fees_cost, 2),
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
# Turn the planner's CostBreakdown / TruckOption objects and the route
# comparison into the labels, tiles and table rows of the results area.
def breakdown_segments(breakdown):
    """(label, amount text, value, colour) for the 4-part stacked cost bar."""
    return [
        ("Fuel", peso(breakdown.fuel_cost), breakdown.fuel_cost, FUEL_COLOR),
        ("Crew", peso(breakdown.crew_cost), breakdown.crew_cost, CREW_COLOR),
        ("Maintenance", peso(breakdown.maintenance_cost), breakdown.maintenance_cost,
         MAINTENANCE_COLOR),
        ("Tolls & fees", peso(breakdown.tolls_fees_cost), breakdown.tolls_fees_cost, TOLLS_COLOR),
    ]


def result_tiles(breakdown):
    """(label, value) for the seven result tiles (D-050)."""
    return [
        ("Total cost", peso(breakdown.total_cost)),
        ("Fuel", peso(breakdown.fuel_cost)),
        ("Crew", peso(breakdown.crew_cost)),
        ("Maintenance", peso(breakdown.maintenance_cost)),
        ("Tolls & fees", peso(breakdown.tolls_fees_cost)),
        ("Trips × days", trips_days_text(breakdown.trips, breakdown.trip_days)),
        ("₱ per ton", peso(breakdown.cost_per_ton)),
    ]


def recommend_rows(options, current_truck):
    """Rows of the Recommend-truck table from recommend_truck() (already
    sorted cheapest first): the first row is the recommended one."""
    rows = []
    for position in range(len(options)):
        option = options[position]
        breakdown = option.breakdown
        rows.append({"truck": option.truck_type, "trips": str(breakdown.trips),
                     "total": peso(breakdown.total_cost),
                     "per_ton": peso(breakdown.cost_per_ton),
                     "km": km(breakdown.route_km),
                     "recommended": position == 0,
                     "current": option.truck_type == current_truck})
    return rows


def option_for_truck(options, truck_name):
    """The TruckOption for one truck type, or None."""
    for option in options:
        if option.truck_type == truck_name:
            return option
    return None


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
# Rebuild a picture of the hand-built hash table (which key sits in which
# bucket, in which chain position) using only its public methods.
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
    """One row per bucket that holds at least one key: bucket number, chain
    length and the keys in chain order. The bucket of the last search
    (highlight_bucket) gets a "◀" marker."""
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
    """One row per node record, with the nodes.csv column names (for the
    Data files table in Under the hood)."""
    return [{"name": r.name, "node_type": r.node_type, "city": r.city, "province": r.province,
             "lat": r.lat, "lon": r.lon, "materials": "; ".join(r.materials),
             "stock_capacity_tons": r.stock_capacity_tons} for r in network.nodes]


def edge_table_rows(network):
    """One row per corridor record, with the edges.csv column names."""
    return [{"from_name": r.from_name, "to_name": r.to_name, "distance_km": r.distance_km,
             "verified": r.verified} for r in network.edges]


# --------------------------------------------------------------
# SECTION: Rate tables (D-050..D-054): rows, edits, validation, zip
# --------------------------------------------------------------
# The three rate tables are edited in the browser as lists of rows. These
# helpers apply edits, filter, validate, convert rows to the core's record
# types, and pack the tables into a zip of CSV files.
# Rows are plain dicts with the CSV headers as keys (rate_tables_to_json).
RATE_TABS = ["Trucks", "Crew pay", "Tolls & fees", "Maintenance"]
TRUCK_FIELDS = [("payload_tons", "Truck capacity (tons)"),
                ("km_per_liter", "Fuel economy (km per liter)"),
                ("maintenance_php_per_km", "Maintenance (₱ per km)"),
                ("drivers", "Drivers"), ("helpers", "Helpers")]
CREW_FIELDS = [("daily_rate_php", "Daily pay (₱)"),
               ("meal_allowance_php_per_day", "Meal allowance (₱ per day)")]
FEE_LABEL = "Toll & fees (₱ per trip)"
RATE_FILE_NAMES = ["trucks.csv", "crew_rates.csv", "corridor_fees.csv"]
ESTIMATE_TAG = "estimate"


def fee_column(truck_name):
    """'10-wheeler' -> 'fee_10_wheeler', 'Trailer' -> 'fee_trailer'."""
    return "fee_" + truck_name.strip().lower().replace(" ", "_").replace("-", "_")


def as_bool(value):
    """A CSV-style flag as a bool: True, "true", "1" or "yes" -> True."""
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("true", "1", "yes")


def number_or_none(value):
    """A finite number as float, else None (empty cell, text, NaN, bool)."""
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(number) or math.isinf(number):
        return None
    return number


def plain_value(value):
    """Editor values may be numpy scalars; keep plain Python values."""
    if hasattr(value, "item") and not isinstance(value, (str, bytes)):
        try:
            return value.item()
        except (TypeError, ValueError):
            return value
    return value


def apply_edits(rows, edited_rows, row_indices=None):
    """NEW list of rows with st.data_editor's 'edited_rows' applied.
    edited_rows = {shown position: {column: value}}; row_indices maps a shown
    position to its index in rows (filtered view). Unknown columns (e.g. the
    'estimate' status column) are ignored; rows itself is not changed."""
    new_rows = [dict(row) for row in rows]
    for position, changes in (edited_rows or {}).items():
        position = int(position)
        if row_indices is not None:
            if not 0 <= position < len(row_indices):
                continue
            index = row_indices[position]
        else:
            index = position
        if not 0 <= index < len(new_rows):
            continue
        for column, value in changes.items():
            if column in new_rows[index]:
                new_rows[index][column] = plain_value(value)
    return new_rows


def fee_row_indices(fee_rows, query):
    """Indices of the corridors whose names or note contain the filter text
    (case and spacing ignored); every index for an empty filter."""
    text = " ".join(str(query or "").lower().split())
    if not text:
        return list(range(len(fee_rows)))
    indices = []
    for index in range(len(fee_rows)):
        row = fee_rows[index]
        haystack = " ".join(f"{row.get('from_name', '')} {row.get('to_name', '')} "
                            f"{row.get('note', '')}".lower().split())
        if text in haystack:
            indices.append(index)
    return indices


def corridor_label(row):
    """"From – To" text for a fee row, used in validation messages."""
    return f"{row.get('from_name', '?')} – {row.get('to_name', '?')}"


def _check(problems, tab, where, label, value, allow_zero=False, whole=False, minimum=None):
    """Check one value and append (tab, message) to `problems` if it is bad.
    Rules: must be a number; whole=True -> a whole number >= minimum;
    allow_zero=True -> >= 0; otherwise > 0. `where` names the row (truck,
    role or corridor) at the start of the message."""
    number = number_or_none(value)
    prefix = f"{where}: " if where else ""
    if number is None:
        problems.append((tab, f"{prefix}{label} is missing or not a number."))
    elif whole and (number != int(number) or number < minimum):
        least = "at least 1" if minimum == 1 else "0 or more"
        problems.append((tab, f"{prefix}{label} must be a whole number, {least}."))
    elif not whole and allow_zero and number < 0:
        problems.append((tab, f"{prefix}{label} must be 0 or more."))
    elif not whole and not allow_zero and number <= 0:
        problems.append((tab, f"{prefix}{label} must be more than 0."))


def validate_rate_tables(truck_rows, crew_rows, fee_rows, diesel, speed, hours):
    """Problems as (tab, message); empty list = Generate allowed. Rules
    (D-050): payload, km/L, maintenance, daily pay, diesel, speed, hours > 0;
    meal allowance >= 0; drivers whole >= 1; helpers whole >= 0; fees >= 0."""
    problems = []
    _check(problems, "Cost rates", "", "Diesel price (₱ per liter)", diesel)
    _check(problems, "Crew pay", "", "Average speed (km/h)", speed)
    _check(problems, "Crew pay", "", "Driving hours per day", hours)
    for row in truck_rows:
        name = row.get("truck_type", "?")
        for field, label in TRUCK_FIELDS[:3]:
            _check(problems, "Trucks", name, label, row.get(field))
        _check(problems, "Trucks", name, "Drivers", row.get("drivers"), whole=True, minimum=1)
        _check(problems, "Trucks", name, "Helpers", row.get("helpers"), whole=True, minimum=0)
    for row in crew_rows:
        role = row.get("role", "?")
        _check(problems, "Crew pay", role, CREW_FIELDS[0][1], row.get(CREW_FIELDS[0][0]))
        _check(problems, "Crew pay", role, CREW_FIELDS[1][1], row.get(CREW_FIELDS[1][0]),
               allow_zero=True)
    truck_names = [row.get("truck_type", "?") for row in truck_rows]
    for row in fee_rows:
        for truck_name in truck_names:
            _check(problems, "Tolls & fees", corridor_label(row), f"{truck_name} fee",
                   row.get(fee_column(truck_name)), allow_zero=True)
    return problems


def problems_for(problems, tab):
    """The messages of the problems that belong to one tab."""
    return [message for problem_tab, message in problems if problem_tab == tab]


def rows_key(rows):
    """Hashable, ordered copy of table rows (for caching and the stored plan)."""
    return tuple(tuple((key, plain_value(value)) for key, value in row.items()) for row in rows)


def rows_from_key(key):
    """Undo rows_key: the hashable tuple back into a list of row dicts."""
    return [dict(pairs) for pairs in key]


def truck_from_row(row):
    """An edited Trucks row -> the core's TruckType record (numbers are
    converted back from the editor's floats; drivers/helpers to int)."""
    from src.data_loader import TruckType
    return TruckType(truck_type=str(row["truck_type"]), payload_tons=float(row["payload_tons"]),
                     km_per_liter=float(row["km_per_liter"]),
                     maintenance_php_per_km=float(row["maintenance_php_per_km"]),
                     drivers=int(float(row["drivers"])), helpers=int(float(row["helpers"])),
                     verified=as_bool(row.get("verified", False)))


def crew_from_row(row):
    """An edited Crew pay row -> the core's CrewRate record."""
    from src.data_loader import CrewRate
    return CrewRate(role=str(row["role"]), daily_rate_php=float(row["daily_rate_php"]),
                    meal_allowance_php_per_day=float(row["meal_allowance_php_per_day"]),
                    verified=as_bool(row.get("verified", False)))


def fee_from_row(row, truck_names):
    """An edited fee row -> the core's CorridorFee record, with one
    (truck name, ₱ per trip) pair per truck type."""
    from src.data_loader import CorridorFee
    fees = [(truck_name, float(row[fee_column(truck_name)])) for truck_name in truck_names]
    note = row.get("note")
    return CorridorFee(from_name=str(row["from_name"]), to_name=str(row["to_name"]), fees=fees,
                       note="" if note is None else str(note),
                       verified=as_bool(row.get("verified", False)))


def maintenance_items(truck_rows):
    """(truck, ₱/km value, text) for the Maintenance tab bar chart."""
    items = []
    for row in truck_rows:
        value = number_or_none(row.get("maintenance_php_per_km"))
        items.append((row.get("truck_type", "?"), value if value is not None else 0.0,
                      peso(value) if value is not None else "—"))
    return items


def _csv_cell(value):
    """A value as it should appear in a CSV cell: booleans as lowercase
    "true"/"false" (like the files in data/), numpy scalars as plain."""
    if isinstance(value, bool):
        return "true" if value else "false"
    return plain_value(value)


def rate_tables_zip_bytes(rates_json):
    """rate_tables_to_json(...) -> bytes of a zip with trucks.csv,
    crew_rates.csv and corridor_fees.csv (headers = the row keys, which are
    the exact file headers). Built in memory; nothing is written to data/."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for file_name, part in zip(RATE_FILE_NAMES, ["trucks", "crew", "fees"]):
            rows = rates_json.get(part, [])
            text = io.StringIO()
            if rows:
                writer = csv.DictWriter(text, fieldnames=list(rows[0].keys()),
                                        lineterminator="\n")
                writer.writeheader()
                for row in rows:
                    writer.writerow({key: _csv_cell(value) for key, value in row.items()})
            archive.writestr(file_name, text.getvalue())
    return buffer.getvalue()


# --------------------------------------------------------------
# SECTION: Self-test sample (main.py --selftest)
# --------------------------------------------------------------
# Picks an interesting supplier/destination pair for the headless test.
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
