# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/data_loader.py
# Description: Reads nodes.csv, edges.csv, config.json (rates and
#              truck types, D-042) and corridor_shapes.geojson into
#              plain record objects.
#              The only module in src/ that opens files.
# Group members: Feevol Into
# ==============================================================

import csv
import dataclasses
import json
import os
from dataclasses import dataclass, field


# --------------------------------------------------------------
# SECTION: Error type and record classes
# --------------------------------------------------------------
class DataError(Exception):
    """Raised when a data file is missing, malformed or inconsistent.
    The message always names the file and, when known, the line number."""


VALID_NODE_TYPES = ["Supplier", "Branch", "Depot", "Project site"]

NODE_COLUMNS = ["name", "node_type", "city", "province", "lat", "lon",
                "materials", "stock_capacity_tons"]
EDGE_COLUMNS = ["from_name", "to_name", "distance_km", "verified"]
# Numeric rate keys in config.json (D-042). Truck km/L and payload come from
# the "truck_types" list instead, via "default_truck".
CONFIG_RATE_KEYS = ["diesel_price_php_per_liter", "driver_php_per_km",
                    "tolls_fees_php_per_km", "maintenance_php_per_km"]
TRUCK_NUMBER_KEYS = ["payload_tons", "km_per_liter"]


@dataclass
class NodeRecord:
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
    """One truck option from config.json (D-042)."""
    name: str
    payload_tons: float
    km_per_liter: float


@dataclass(frozen=True)
class CostConfig:
    """Every rate the cost model needs. Frozen (immutable and hashable) so
    the UI can cache results per config, and so a what-if change always
    makes a NEW config instead of editing a shared one (D-018)."""
    diesel_price_php_per_liter: float
    truck_km_per_liter: float          # from the chosen TruckType
    payload_tons: float                # from the chosen TruckType
    driver_php_per_km: float           # driver & helper
    tolls_fees_php_per_km: float
    maintenance_php_per_km: float
    truck_name: str = ""               # name of the TruckType used

    @property
    def other_cost_php_per_km(self):
        """Non-fuel ₱/km = driver + tolls/fees + maintenance (D-042).
        Read-only, so the ₱/ton formula (D-004) keeps using one number."""
        return (self.driver_php_per_km + self.tolls_fees_php_per_km
                + self.maintenance_php_per_km)


# --------------------------------------------------------------
# SECTION: Small parsing helpers
# --------------------------------------------------------------
def _where(path, line_number):
    """Location text used in every error message, e.g. 'nodes.csv line 4'."""
    return f"{os.path.basename(path)} line {line_number}"


def _parse_float(text, column, path, line_number):
    try:
        return float(text)
    except ValueError:
        raise DataError(f"{_where(path, line_number)}: column '{column}' "
                        f"must be a number, got '{text}'") from None


def _parse_bool(text, column, path, line_number):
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
        return rows


# --------------------------------------------------------------
# SECTION: Public loaders
# --------------------------------------------------------------
def load_nodes(path):
    """Read nodes.csv into a list of NodeRecord (file order)."""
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
    """Read edges.csv into a list of EdgeRecord (file order)."""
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
    """Open config.json and return its top-level dict (shared by
    load_config and load_truck_types so both report errors the same way)."""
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


def _parse_truck_types(raw, file_name):
    """Validate the "truck_types" list and "default_truck" (D-042).
    Returns (trucks in file order, the default TruckType)."""
    entries = raw.get("truck_types")
    if not isinstance(entries, list) or not entries:
        raise DataError(f"{file_name}: 'truck_types' must be a non-empty list")
    trucks = []
    for position, entry in enumerate(entries, start=1):
        where = f"truck_types[{position}]"
        if not isinstance(entry, dict):
            raise DataError(f"{file_name}: {where} must be an object")
        name = entry.get("name")
        if not isinstance(name, str) or not name.strip():
            raise DataError(f"{file_name}: {where} needs a 'name'")
        name = name.strip()
        for truck in trucks:
            if truck.name == name:
                raise DataError(f"{file_name}: duplicate truck name '{name}'")
        numbers = []
        for key in TRUCK_NUMBER_KEYS:
            if key not in entry:
                raise DataError(f"{file_name}: {where} missing key '{key}'")
            numbers.append(_positive_number(entry[key], f"{where}.{key}", file_name))
        trucks.append(TruckType(name=name, payload_tons=numbers[0],
                                km_per_liter=numbers[1]))

    default_name = raw.get("default_truck")
    for truck in trucks:
        if truck.name == default_name:
            return trucks, truck
    raise DataError(f"{file_name}: 'default_truck' {default_name!r} is not "
                    f"in truck_types")


def load_config(path):
    """Read config.json into a CostConfig. Keys starting with '_' are notes.
    km/L and payload come from the truck named by "default_truck" (D-042)."""
    file_name = os.path.basename(path)
    raw = _read_config_json(path)
    rates = []
    for key in CONFIG_RATE_KEYS:
        if key not in raw:
            hint = ""
            if "other_cost_php_per_km" in raw:
                # Old single-rate file (before D-042): say what replaced it.
                hint = (" ('other_cost_php_per_km' was split into driver_php_per_km, "
                        "tolls_fees_php_per_km and maintenance_php_per_km)")
            raise DataError(f"{file_name}: missing key '{key}'{hint}")
        rates.append(_positive_number(raw[key], key, file_name))
    _trucks, default_truck = _parse_truck_types(raw, file_name)
    return CostConfig(
        diesel_price_php_per_liter=rates[0],
        truck_km_per_liter=default_truck.km_per_liter,
        payload_tons=default_truck.payload_tons,
        driver_php_per_km=rates[1],
        tolls_fees_php_per_km=rates[2],
        maintenance_php_per_km=rates[3],
        truck_name=default_truck.name,
    )


def load_truck_types(path):
    """Read the "truck_types" list from config.json, in file order (D-042).
    DataError if it is empty, a name repeats, a value is not positive, or
    "default_truck" names no truck in the list."""
    file_name = os.path.basename(path)
    trucks, _default = _parse_truck_types(_read_config_json(path), file_name)
    return trucks


def config_for_truck(config, truck):
    """Return a NEW CostConfig with this truck's km/L, payload and name;
    every rate is kept. The input config is never changed (D-018)."""
    return dataclasses.replace(config, truck_km_per_liter=truck.km_per_liter,
                               payload_tons=truck.payload_tons,
                               truck_name=truck.name)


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
