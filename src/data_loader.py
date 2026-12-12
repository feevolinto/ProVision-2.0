# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/data_loader.py
# Description: Reads nodes.csv, edges.csv, config.json, the rate
#              tables trucks.csv / crew_rates.csv / corridor_fees.csv
#              (D-050), corridor_shapes.geojson and mindanao_outline.json
#              (D-055) into plain record objects, and validates them.
#              The only module in src/ that opens files.
# Group members: Feevol Into
# ==============================================================
"""Reads and validates every data file of the project.

Layer: core (`src/`), standard library only. This is the ONLY module in
src/ that opens files (D-018), so every path problem shows up here.
Called by: `src/network.py` (nodes, edges, config, shapes), `src/rates.py`
(trucks, crew, fees and the shared validators) and the UI (the outline
for the intro animation and the 3D map's offline background).

Key idea: each loader turns rows of text into small record objects
(NodeRecord, EdgeRecord, TruckType, ...) and checks every value on the way.
Any problem raises DataError whose message names the file and the line,
e.g. "edges.csv line 7: distance_km must be positive, got -3.0", so the
user can fix the data without reading the code.
"""

import csv
import json
import math
import os
from dataclasses import dataclass, field


# --------------------------------------------------------------
# SECTION: Error type and record classes
# --------------------------------------------------------------
# The one error type for bad data, the expected column names of each file,
# and the plain record classes that hold one row each.
class DataError(Exception):
    """Raised when a data file is missing, malformed or inconsistent.
    The message always names the file and, when known, the line number."""


VALID_NODE_TYPES = ["Supplier", "Branch", "Depot", "Project site"]

NODE_COLUMNS = ["name", "node_type", "city", "province", "lat", "lon",
                "materials", "stock_capacity_tons"]
EDGE_COLUMNS = ["from_name", "to_name", "distance_km", "verified"]
# config.json keys (D-050..D-052). REMOVED_CONFIG_KEYS are the keys of the
# older config format; they are listed only so load_config can tell a user
# with an old file where those rates moved.
CONFIG_NUMBER_KEYS = ["diesel_price_php_per_liter", "average_speed_kph",
                      "driving_hours_per_day"]
REMOVED_CONFIG_KEYS = ["driver_php_per_km", "tolls_fees_php_per_km",
                       "maintenance_php_per_km", "truck_types", "default_truck",
                       "other_cost_php_per_km"]
TRUCK_COLUMNS = ["truck_type", "payload_tons", "km_per_liter",
                 "maintenance_php_per_km", "drivers", "helpers", "verified"]
CREW_COLUMNS = ["role", "daily_rate_php", "meal_allowance_php_per_day", "verified"]
REQUIRED_CREW_ROLES = ["Driver", "Helper"]
# corridor_fees.csv: these plus one fee_<truck> column per truck. 'note' may be empty.
FEE_FIXED_COLUMNS = ["from_name", "to_name", "verified"]
FEE_NOTE_COLUMN = "note"


@dataclass
class NodeRecord:
    """One row of nodes.csv: a facility (Supplier, Branch, Depot or Project
    site) with its location, the materials it handles and its stock in tons."""
    name: str
    node_type: str
    city: str
    province: str
    lat: float
    lon: float
    materials: list = field(default_factory=list)
    stock_capacity_tons: float = 0.0


@dataclass
class EdgeRecord:
    """One row of edges.csv: a road corridor between two facility names,
    its road distance in km, and whether the user has verified that km."""
    from_name: str
    to_name: str
    distance_km: float
    verified: bool
    # Optional (lat, lon) waypoints from the 'via' column (D-030). Used ONLY
    # by tools/fetch_road_geometry.py to force the intended road; costs ignore it.
    via: list = field(default_factory=list)


@dataclass
class CorridorShape:
    """Road shape of one corridor, for drawing only (D-030)."""
    from_name: str
    to_name: str
    coordinates: list          # (lat, lon) tuples, endpoints included
    source_km: float = None    # OSRM road km, for comparison only


@dataclass(frozen=True)
class TruckType:
    """One row of trucks.csv (D-050). Frozen so a UI edit makes a new one."""
    truck_type: str
    payload_tons: float
    km_per_liter: float
    maintenance_php_per_km: float
    drivers: int
    helpers: int
    verified: bool = False


@dataclass(frozen=True)
class CrewRate:
    """One row of crew_rates.csv: daily pay and meal allowance per role."""
    role: str
    daily_rate_php: float
    meal_allowance_php_per_day: float
    verified: bool = False


@dataclass
class CorridorFee:
    """One row of corridor_fees.csv: ₱ per trip for each truck type,
    as (truck_type, fee) pairs in trucks.csv order (a list, not a dict)."""
    from_name: str
    to_name: str
    fees: list = field(default_factory=list)
    note: str = ""
    verified: bool = False


@dataclass(frozen=True)
class CostConfig:
    """The global numbers of the cost model (D-050..D-052). Frozen
    (immutable and hashable) so the UI can cache results per config, and a
    what-if change always makes a NEW config (D-018). Truck, crew and fee
    rates live in the rate tables (src/rates.py), not here."""
    diesel_price_php_per_liter: float
    average_speed_kph: float = 40.0
    driving_hours_per_day: float = 10.0
    planning_truck: str = "10-wheeler"


# --------------------------------------------------------------
# SECTION: Small parsing helpers
# --------------------------------------------------------------
# Convert one text cell into a number, bool or waypoint list, and read a
# CSV file into checked rows. Each raises DataError naming file and line.
def _where(path, line_number):
    """Location text used in every error message, e.g. 'nodes.csv line 4'."""
    return f"{os.path.basename(path)} line {line_number}"


def _parse_float(text, column, path, line_number):
    """Return `text` as a float.

    Args:
        text: the cell text; column: its header (for the message);
        path, line_number: where it came from (for the message).
    Raises:
        DataError if the text is not a number.
    """
    try:
        return float(text)
    except ValueError:
        raise DataError(f"{_where(path, line_number)}: column '{column}' "
                        f"must be a number, got '{text}'") from None


def _parse_bool(text, column, path, line_number):
    """Return True for 'true' and False for 'false' (any case, spaces ignored).

    Args: as _parse_float.
    Raises:
        DataError for any other text, so a typo like 'yes' is not silently False.
    """
    cleaned = text.strip().lower()
    if cleaned == "true":
        return True
    if cleaned == "false":
        return False
    raise DataError(f"{_where(path, line_number)}: column '{column}' "
                    f"must be 'true' or 'false', got '{text}'")


def _parse_via(text, path, line_number):
    """'lat,lon;lat,lon' -> [(lat, lon), ...]. Empty text -> no waypoints."""
    waypoints = []
    for part in text.split(";"):
        if not part.strip():
            continue
        pieces = part.split(",")
        if len(pieces) != 2:
            raise DataError(f"{_where(path, line_number)}: column 'via' must look "
                            f"like 'lat,lon;lat,lon', got '{text}'")
        lat = _parse_float(pieces[0].strip(), "via", path, line_number)
        lon = _parse_float(pieces[1].strip(), "via", path, line_number)
        waypoints.append((lat, lon))
    return waypoints


def _read_csv_rows(path, expected_columns):
    """Open a CSV file, check its header, and return (line_number, row_dict)
    pairs. Line numbers count the header as line 1, like a text editor."""
    _header, rows = _read_csv(path, expected_columns)
    return rows


def _read_csv(path, expected_columns):
    """Like _read_csv_rows, but also returns the cleaned header, for files
    whose columns depend on other data (corridor_fees.csv, D-050).

    How: check the file exists and is not empty, check every expected column
    is in the header, then for each non-blank line check the value count
    and that no expected column is empty.

    Returns:
        (header list, list of (line_number, {column: text}) pairs).
    Raises:
        DataError naming the file and line of the first problem.
    """
    if not os.path.isfile(path):
        raise DataError(f"{os.path.basename(path)}: file not found ({path})")

    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.reader(handle)
        header = next(reader, None)
        if header is None:
            raise DataError(f"{_where(path, 1)}: file is empty")
        header = [column.strip() for column in header]
        for column in expected_columns:
            if column not in header:
                raise DataError(f"{_where(path, 1)}: missing column '{column}'")

        rows = []
        for row in reader:
            line_number = reader.line_num
            if not row or all(not cell.strip() for cell in row):
                continue  # skip blank lines
            if len(row) != len(header):
                raise DataError(f"{_where(path, line_number)}: expected "
                                f"{len(header)} values, found {len(row)}")
            values = {}
            for position, column in enumerate(header):
                values[column] = row[position].strip()
            for column in expected_columns:
                if values[column] == "":
                    raise DataError(f"{_where(path, line_number)}: "
                                    f"column '{column}' is empty")
            rows.append((line_number, values))
        return header, rows


# --------------------------------------------------------------
# SECTION: Public loaders
# --------------------------------------------------------------
# nodes.csv, edges.csv and config.json: the network itself and the global
# cost numbers.
def load_nodes(path):
    """Read nodes.csv into a list of NodeRecord (file order).

    Materials are split on ';' ("cement;steel bars" -> ["cement", "steel bars"]).
    Raises:
        DataError for a missing file/column, an unknown node_type or a bad number.
    """
    nodes = []
    for line_number, values in _read_csv_rows(path, NODE_COLUMNS):
        node_type = values["node_type"]
        if node_type not in VALID_NODE_TYPES:
            raise DataError(f"{_where(path, line_number)}: unknown node_type "
                            f"'{node_type}' (expected one of {VALID_NODE_TYPES})")
        materials = [item.strip() for item in values["materials"].split(";")
                     if item.strip()]
        nodes.append(NodeRecord(
            name=values["name"],
            node_type=node_type,
            city=values["city"],
            province=values["province"],
            lat=_parse_float(values["lat"], "lat", path, line_number),
            lon=_parse_float(values["lon"], "lon", path, line_number),
            materials=materials,
            stock_capacity_tons=_parse_float(values["stock_capacity_tons"],
                                             "stock_capacity_tons", path, line_number),
        ))
    return nodes


def load_edges(path):
    """Read edges.csv into a list of EdgeRecord (file order).

    Raises:
        DataError for a missing file/column, a non-positive distance, or a
        bad 'verified' / 'via' value. Unknown facility names are caught
        later by build_network, which has the hash table.
    """
    edges = []
    for line_number, values in _read_csv_rows(path, EDGE_COLUMNS):
        distance = _parse_float(values["distance_km"], "distance_km", path, line_number)
        if distance <= 0:
            raise DataError(f"{_where(path, line_number)}: distance_km must be "
                            f"positive, got {distance}")
        edges.append(EdgeRecord(
            from_name=values["from_name"],
            to_name=values["to_name"],
            distance_km=distance,
            verified=_parse_bool(values["verified"], "verified", path, line_number),
            # 'via' is an optional column: absent or empty means no waypoints.
            via=_parse_via(values.get("via", ""), path, line_number),
        ))
    return edges


def _read_config_json(path):
    """Open config.json and return its top-level dict.

    Raises:
        DataError if the file is missing, is not valid JSON, or is not an object.
    """
    file_name = os.path.basename(path)
    if not os.path.isfile(path):
        raise DataError(f"{file_name}: file not found ({path})")
    with open(path, encoding="utf-8") as handle:
        try:
            raw = json.load(handle)
        except json.JSONDecodeError as error:
            raise DataError(f"{file_name} line {error.lineno}: invalid JSON "
                            f"({error.msg})") from None
    if not isinstance(raw, dict):
        raise DataError(f"{file_name}: top level must be a JSON object")
    return raw


def _positive_number(value, label, file_name):
    """Check one config value is a positive number and return it as float."""
    # bool is a subclass of int in Python, so reject it explicitly.
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise DataError(f"{file_name}: '{label}' must be a number, got {value!r}")
    if value <= 0:
        raise DataError(f"{file_name}: '{label}' must be positive, got {value}")
    return float(value)


def load_config(path):
    """Read config.json into a CostConfig (D-050..D-052).
    Keys starting with '_' are notes. Whether planning_truck exists in
    trucks.csv is checked by build_network, which has both files.

    Returns:
        CostConfig.
    Raises:
        DataError for a missing key, a non-positive number or an empty
        planning_truck.
    """
    file_name = os.path.basename(path)
    raw = _read_config_json(path)
    numbers = []
    for key in CONFIG_NUMBER_KEYS:
        if key not in raw:
            hint = ""
            old_keys = [old for old in REMOVED_CONFIG_KEYS if old in raw]
            if old_keys:
                # Old D-042 file: say where those rates went.
                hint = (f" (old keys {old_keys} were replaced by trucks.csv, "
                        "crew_rates.csv and corridor_fees.csv)")
            raise DataError(f"{file_name}: missing key '{key}'{hint}")
        numbers.append(_positive_number(raw[key], key, file_name))
    planning_truck = raw.get("planning_truck")
    if not isinstance(planning_truck, str) or not planning_truck.strip():
        raise DataError(f"{file_name}: 'planning_truck' must be a truck name "
                        f"from trucks.csv, got {planning_truck!r}")
    return CostConfig(
        diesel_price_php_per_liter=numbers[0],
        average_speed_kph=numbers[1],
        driving_hours_per_day=numbers[2],
        planning_truck=planning_truck.strip(),
    )


# --------------------------------------------------------------
# SECTION: Rate tables (D-050) - validation shared with RateTables
# --------------------------------------------------------------
# The validators below take records (not files) so src/rates.py can run the
# SAME rules on tables edited in the UI (RateTables.with_overrides). `where`
# is the text put in front of every message, e.g. "trucks.csv line 3".
def _same_name(a, b):
    """Names match ignoring case and extra spaces (same rule as HashTable)."""
    return " ".join(a.split()).lower() == " ".join(b.split()).lower()


def _require_number(value, label, where, allow_zero=False):
    """value as float; DataError if not a number, negative, or zero
    (zero only allowed when allow_zero, e.g. meal allowance or a fee)."""
    if isinstance(value, bool):
        raise DataError(f"{where}: '{label}' must be a number, got {value!r}")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise DataError(f"{where}: '{label}' must be a number, got {value!r}") from None
    if math.isnan(number) or math.isinf(number):
        raise DataError(f"{where}: '{label}' must be a number, got {value!r}")
    if number < 0 or (number == 0 and not allow_zero):
        rule = "zero or more" if allow_zero else "positive"
        raise DataError(f"{where}: '{label}' must be {rule}, got {value}")
    return number


def _require_whole(value, label, where, minimum):
    """Crew counts must be whole numbers (1, 2, ... or 1.0 from an editor)."""
    number = _require_number(value, label, where, allow_zero=True)
    if not number.is_integer() or number < minimum:
        raise DataError(f"{where}: '{label}' must be a whole number "
                        f">= {minimum}, got {value}")
    return int(number)


def fee_column_name(truck_type):
    """'10-wheeler' -> 'fee_10_wheeler', 'Trailer' -> 'fee_trailer' (D-050):
    lowercase, spaces and hyphens become '_'."""
    slug = truck_type.strip().lower().replace(" ", "_").replace("-", "_")
    return "fee_" + slug


def _clean_truck(truck, where):
    """One TruckType checked and converted (floats, int crew counts)."""
    name = str(truck.truck_type).strip()
    if not name:
        raise DataError(f"{where}: 'truck_type' is empty")
    return TruckType(
        truck_type=name,
        payload_tons=_require_number(truck.payload_tons, "payload_tons", where),
        km_per_liter=_require_number(truck.km_per_liter, "km_per_liter", where),
        maintenance_php_per_km=_require_number(
            truck.maintenance_php_per_km, "maintenance_php_per_km", where),
        drivers=_require_whole(truck.drivers, "drivers", where, minimum=1),
        helpers=_require_whole(truck.helpers, "helpers", where, minimum=0),
        verified=bool(truck.verified),
    )


def _clean_crew_rate(rate, where):
    """One CrewRate checked: daily rate > 0, meal allowance >= 0."""
    role = str(rate.role).strip()
    if not role:
        raise DataError(f"{where}: 'role' is empty")
    return CrewRate(
        role=role,
        daily_rate_php=_require_number(rate.daily_rate_php, "daily_rate_php", where),
        meal_allowance_php_per_day=_require_number(
            rate.meal_allowance_php_per_day, "meal_allowance_php_per_day",
            where, allow_zero=True),
        verified=bool(rate.verified),
    )


def _check_trucks(clean, label):
    """Whole-list rules: at least one truck, no repeated name."""
    if not clean:
        raise DataError(f"{label}: needs at least one truck")
    for position, truck in enumerate(clean):
        for earlier in clean[:position]:
            if _same_name(earlier.truck_type, truck.truck_type):
                raise DataError(f"{label}: duplicate truck_type '{truck.truck_type}'")


def _check_crew(clean, label):
    """Whole-list rules: no repeated role, Driver and Helper present."""
    for position, rate in enumerate(clean):
        for earlier in clean[:position]:
            if _same_name(earlier.role, rate.role):
                raise DataError(f"{label}: duplicate role '{rate.role}'")
    for required in REQUIRED_CREW_ROLES:
        if not any(_same_name(rate.role, required) for rate in clean):
            raise DataError(f"{label}: missing role '{required}'")


def validate_trucks(trucks, where_prefix="trucks"):
    """Check a list of TruckType; return a NEW list with clean values.
    DataError on an empty list, a duplicate name, non-positive payload /
    km/L / maintenance, drivers < 1, helpers < 0, or a non-whole crew count."""
    clean = [_clean_truck(truck, f"{where_prefix} row {position}")
             for position, truck in enumerate(trucks, start=1)]
    _check_trucks(clean, where_prefix)
    return clean


def validate_crew_rates(crew, where_prefix="crew_rates"):
    """Check a list of CrewRate; return a NEW clean list. DataError on a
    duplicate role, non-positive daily rate, negative meal allowance, or a
    missing Driver / Helper row."""
    clean = [_clean_crew_rate(rate, f"{where_prefix} row {position}")
             for position, rate in enumerate(crew, start=1)]
    _check_crew(clean, where_prefix)
    return clean


def _fee_for_truck(fee_row, truck_type):
    """The fee of `truck_type` in one CorridorFee, or None if it has none."""
    for name, amount in fee_row.fees:
        if _same_name(name, truck_type):
            return amount
    return None


def validate_corridor_fees(fees, truck_types, corridors, where_prefix="corridor_fees"):
    """Check a list of CorridorFee against the truck names and the corridors
    (anything with from_name / to_name, e.g. EdgeRecord). Returns a NEW clean
    list in the same row order, each row's fees in truck_types order.
    DataError naming the missing truck or corridor; fees must be >= 0
    (0 is allowed, D-050); a row for an unknown or repeated corridor is an error."""
    clean = []
    for position, row in enumerate(fees, start=1):
        where = f"{where_prefix} row {position}"
        known = any((_same_name(row.from_name, c.from_name) and _same_name(row.to_name, c.to_name))
                    or (_same_name(row.from_name, c.to_name) and _same_name(row.to_name, c.from_name))
                    for c in corridors)
        if not known:
            raise DataError(f"{where}: corridor '{row.from_name}' - '{row.to_name}' "
                            f"is not in edges.csv")
        for earlier in clean:
            if ((_same_name(earlier.from_name, row.from_name) and _same_name(earlier.to_name, row.to_name))
                    or (_same_name(earlier.from_name, row.to_name)
                        and _same_name(earlier.to_name, row.from_name))):
                raise DataError(f"{where}: duplicate corridor '{row.from_name}' - '{row.to_name}'")
        pairs = []
        for truck_type in truck_types:
            amount = _fee_for_truck(row, truck_type)
            if amount is None:
                raise DataError(f"{where}: no fee for truck '{truck_type}' "
                                f"(column '{fee_column_name(truck_type)}')")
            pairs.append((truck_type, _require_number(
                amount, fee_column_name(truck_type), where, allow_zero=True)))
        clean.append(CorridorFee(from_name=row.from_name.strip(), to_name=row.to_name.strip(),
                                 fees=pairs, note=str(row.note or "").strip(),
                                 verified=bool(row.verified)))
    for corridor in corridors:
        found = any((_same_name(row.from_name, corridor.from_name) and _same_name(row.to_name, corridor.to_name))
                    or (_same_name(row.from_name, corridor.to_name)
                        and _same_name(row.to_name, corridor.from_name))
                    for row in clean)
        if not found:
            raise DataError(f"{where_prefix}: missing corridor "
                            f"'{corridor.from_name}' - '{corridor.to_name}'")
    return clean


# --------------------------------------------------------------
# SECTION: Rate table loaders (D-050)
# --------------------------------------------------------------
# Read the three rate files and run the validators above on every row, then
# load the optional drawing files (road shapes, Mindanao outline).
def load_trucks(path):
    """Read trucks.csv into a list of TruckType, in file order."""
    trucks = []
    for line_number, values in _read_csv_rows(path, TRUCK_COLUMNS):
        raw = TruckType(
            truck_type=values["truck_type"],
            payload_tons=values["payload_tons"],
            km_per_liter=values["km_per_liter"],
            maintenance_php_per_km=values["maintenance_php_per_km"],
            drivers=values["drivers"],
            helpers=values["helpers"],
            verified=_parse_bool(values["verified"], "verified", path, line_number),
        )
        trucks.append(_clean_truck(raw, _where(path, line_number)))
    _check_trucks(trucks, os.path.basename(path))
    return trucks


def load_crew_rates(path):
    """Read crew_rates.csv into a list of CrewRate (must have Driver and Helper)."""
    crew = []
    for line_number, values in _read_csv_rows(path, CREW_COLUMNS):
        raw = CrewRate(
            role=values["role"],
            daily_rate_php=values["daily_rate_php"],
            meal_allowance_php_per_day=values["meal_allowance_php_per_day"],
            verified=_parse_bool(values["verified"], "verified", path, line_number),
        )
        crew.append(_clean_crew_rate(raw, _where(path, line_number)))
    _check_crew(crew, os.path.basename(path))
    return crew


def load_corridor_fees(path, truck_types, corridors):
    """Read corridor_fees.csv (D-050). `truck_types` are the truck names from
    trucks.csv; `corridors` are the EdgeRecords from edges.csv. Every truck
    needs a fee_<truck> column and every corridor a row (either direction);
    otherwise DataError naming the missing truck or corridor."""
    file_name = os.path.basename(path)
    header, rows = _read_csv(path, FEE_FIXED_COLUMNS)
    if FEE_NOTE_COLUMN not in header:
        raise DataError(f"{_where(path, 1)}: missing column '{FEE_NOTE_COLUMN}'")
    for truck_type in truck_types:
        column = fee_column_name(truck_type)
        if column not in header:
            raise DataError(f"{_where(path, 1)}: missing fee column '{column}' "
                            f"for truck '{truck_type}'")

    fees = []
    line_numbers = []
    for line_number, values in rows:
        where = _where(path, line_number)
        pairs = []
        for truck_type in truck_types:
            column = fee_column_name(truck_type)
            if values[column] == "":
                raise DataError(f"{where}: column '{column}' is empty")
            pairs.append((truck_type, _require_number(values[column], column, where,
                                                      allow_zero=True)))
        fees.append(CorridorFee(
            from_name=values["from_name"],
            to_name=values["to_name"],
            fees=pairs,
            note=values[FEE_NOTE_COLUMN],
            verified=_parse_bool(values["verified"], "verified", path, line_number),
        ))
        line_numbers.append(line_number)
    try:
        return validate_corridor_fees(fees, truck_types, corridors, where_prefix=file_name)
    except DataError as error:
        # Turn "corridor_fees.csv row N" into the real file line number.
        message = str(error)
        for position, line_number in enumerate(line_numbers, start=1):
            row_text = f"{file_name} row {position}:"
            if message.startswith(row_text):
                message = f"{_where(path, line_number)}:" + message[len(row_text):]
                break
        raise DataError(message) from None


def load_corridor_shapes(path):
    """Read corridor_shapes.geojson into a list of CorridorShape (D-030).
    A missing file is NOT an error: it returns [] and the app draws straight
    lines. GeoJSON stores [lon, lat]; we convert to (lat, lon) like nodes.csv."""
    file_name = os.path.basename(path)
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as handle:
        try:
            raw = json.load(handle)
        except json.JSONDecodeError as error:
            raise DataError(f"{file_name} line {error.lineno}: invalid JSON "
                            f"({error.msg})") from None
    if not isinstance(raw, dict) or raw.get("type") != "FeatureCollection":
        raise DataError(f"{file_name}: top level must be a GeoJSON FeatureCollection")

    shapes = []
    for position, feature in enumerate(raw.get("features", []), start=1):
        where = f"{file_name} feature {position}"
        properties = feature.get("properties") or {}
        geometry = feature.get("geometry") or {}
        if geometry.get("type") != "LineString":
            raise DataError(f"{where}: geometry must be a LineString")
        from_name = properties.get("from_name")
        to_name = properties.get("to_name")
        if not from_name or not to_name:
            raise DataError(f"{where}: needs 'from_name' and 'to_name' properties")
        coordinates = []
        for point in geometry.get("coordinates", []):
            if not isinstance(point, list) or len(point) < 2:
                raise DataError(f"{where}: each point must be [lon, lat]")
            coordinates.append((float(point[1]), float(point[0])))
        if len(coordinates) < 2:
            raise DataError(f"{where}: a LineString needs at least 2 points")
        source_km = properties.get("source_km")
        shapes.append(CorridorShape(
            from_name=from_name,
            to_name=to_name,
            coordinates=coordinates,
            source_km=None if source_km is None else float(source_km),
        ))
    return shapes


# --------------------------------------------------------------
# SECTION: Mindanao outline for the intro and the 3D map (D-055, D-060)
# --------------------------------------------------------------
# The island's coastline: drawn by the intro animation, and the land behind
# the 3D map when its online tiles are missing. For drawing only.
def load_outline(path):
    """Read mindanao_outline.json into rings of (lat, lon) tuples.
    A missing file is NOT an error: it returns [] and the intro and the 3D
    map skip the outline. The first ring is the mainland (written that way
    by tools/build_mindanao_outline.py). A malformed file, a point that is
    not two numbers, or a ring that is not closed raises DataError."""
    file_name = os.path.basename(path)
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as handle:
        try:
            raw = json.load(handle)
        except json.JSONDecodeError as error:
            raise DataError(f"{file_name} line {error.lineno}: invalid JSON "
                            f"({error.msg})") from None
    if not isinstance(raw, dict) or not isinstance(raw.get("rings"), list):
        raise DataError(f"{file_name}: needs a 'rings' list")
    rings = []
    for ring_number, ring in enumerate(raw["rings"], start=1):
        if not isinstance(ring, list) or len(ring) < 4:
            raise DataError(f"{file_name}: ring {ring_number} needs at least 4 points")
        points = []
        for point in ring:
            if not isinstance(point, list) or len(point) != 2:
                raise DataError(f"{file_name}: ring {ring_number}: each point must be [lat, lon]")
            try:
                points.append((float(point[0]), float(point[1])))
            except (TypeError, ValueError):
                raise DataError(f"{file_name}: ring {ring_number}: point {point!r} "
                                f"must hold two numbers") from None
        # The maps fill each ring as land, so it must end where it starts.
        if points[0] != points[-1]:
            raise DataError(f"{file_name}: ring {ring_number} is not closed "
                            f"(its last point must repeat the first)")
        rings.append(points)
    return rings
