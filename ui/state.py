# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        ui/state.py
# Description: Session state for the single page (D-040): cached base
#              network, networks / MST / plans per cost config and
#              rate tables (D-050..D-053), plan inputs, the editable
#              rate tables, the generated plan, focused hub (search),
#              map layer and the 3D chart key (RM10). Cache keys carry a
#              data_version so a code/data update rebuilds the network.
#              Every node name is resolved through network.find().
# Group members: Feevol Into
# ==============================================================

import os

import streamlit as st

from src.cost_model import crew_cost_per_km
from src.data_loader import CostConfig, DataError
from src.kruskal import kruskal_mst
from src.network import build_network
from src.planner import plan_delivery, recommend_truck
from src.serializers import rate_tables_to_json
from ui.formatters import search_hit_text, search_miss_text
from ui.logic import (DELIVERY_TYPES, DIRECT_LABEL, crew_from_row, fee_from_row, names_of_type,
                      option_for_truck, pick_default, plan_field_for, rows_from_key, rows_key,
                      truck_from_row, validate_rate_tables, via_name)
from ui.map3d import chart_key

DATA_DIR = "data"
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Files whose changes must rebuild the cached network (see current_data_version).
VERSIONED_FOLDERS = [("data", (".csv", ".json", ".geojson")), ("src", (".py",))]

# --------------------------------------------------------------
# SECTION: Session-state keys (one place, so nothing is misspelled)
# --------------------------------------------------------------
KEY_SOURCE = "plan_source"
KEY_VIA = "plan_via"
KEY_DELIVERY = "plan_delivery"
KEY_TARGET = "plan_target"
KEY_TONS = "plan_tons"
KEY_DIESEL = "rate_diesel"
KEY_TRUCK = "rate_truck"
KEY_RECOMMEND = "rate_recommend"     # Recommend truck toggle (D-053)
KEY_SPEED = "rate_speed"             # average speed km/h (Crew pay tab, D-051)
KEY_HOURS = "rate_hours"             # driving hours per day (Crew pay tab, D-051)
KEY_TRUCK_ROWS = "table_trucks"      # edited rate tables: lists of row dicts (D-050)
KEY_CREW_ROWS = "table_crew"
KEY_FEE_ROWS = "table_fees"
KEY_TABLE_VERSION = "table_version"  # bumped by Reset tables -> fresh editors
KEY_FEE_FILTER = "fee_filter"
KEY_PLAN = "generated_plan"          # inputs stored by Generate plan (D-043)
KEY_ACTIVE_RATES = "active_rates"    # rates the map/stat strip use (last Generate)
KEY_GENERATE_ERROR = "generate_error"
KEY_LAYER = "map_layer"
KEY_3D = "map_3d"                    # 3D view toggle (SP14)
KEY_3D_REMOUNT = "map3d_remount"     # RM10: raised after a 3D pick is applied
KEY_FOCUS = "focus_hub"
KEY_SEARCH = "hub_search"
KEY_SEARCH_QUERY = "search_query"   # raw text of the last search (before resolving)
KEY_SEARCH_RESULT = "search_result"  # (message, found?, bucket or None)
KEY_LAST_CLICK = "last_map_click"
KEY_TOAST = "pending_toast"

DEFAULT_SOURCE = "Davao Main Supply"
DEFAULT_TARGET = "Butuan Branch"
DEFAULT_TONS = 20.0
MIN_RATE = 0.01                      # diesel / speed / hours inputs must be > 0


# --------------------------------------------------------------
# SECTION: Cached network, rate tables and algorithm results
# --------------------------------------------------------------
@st.cache_resource(show_spinner="Loading the network…")
def build_base_network(data_version):
    """Built once per data_version from data/ (never edited afterwards,
    D-018). data_version is only part of the cache key: when a data file
    or a core file changes, the key changes and the network is rebuilt.
    (Streamlit Cloud updates files without restarting the server, so a
    key without it could keep a Network made by older code.)"""
    return build_network(DATA_DIR)


def current_data_version():
    """Cheap fingerprint of data/ and src/: name, size and modification
    time of every file the network is built from (os.stat only)."""
    parts = []
    for folder, endings in VERSIONED_FOLDERS:
        folder_path = os.path.join(PROJECT_ROOT, folder)
        if not os.path.isdir(folder_path):
            continue
        for name in sorted(os.listdir(folder_path)):
            if name.endswith(endings):
                info = os.stat(os.path.join(folder_path, name))
                parts.append(f"{folder}/{name}:{info.st_size}:{info.st_mtime_ns}")
    return "|".join(parts)


def has_needed_parts(network):
    """False for a Network made by older code (no rates / planning truck)."""
    config = getattr(network, "config", None)
    return (getattr(config, "planning_truck", None) is not None
            and getattr(network, "rates", None) is not None)


def get_base_network():
    """The base network for the current data_version. If the cached object
    still lacks what this code needs, the cache is cleared and the network
    is rebuilt once."""
    network = build_base_network(current_data_version())
    if not has_needed_parts(network):
        build_base_network.clear()
        network = build_base_network(current_data_version())
    return network


# Every cached helper below takes data_version as its last argument, so its
# results are also rebuilt when the data or the core code changes.
@st.cache_resource(show_spinner=False)
def file_table_rows_for(data_version):
    """(truck rows, crew rows, fee rows) as loaded from data/ (the values
    Reset tables goes back to), via rate_tables_to_json."""
    tables = rate_tables_to_json(get_base_network().rates)
    return (rows_key(tables["trucks"]), rows_key(tables["crew"]), rows_key(tables["fees"]))


def file_table_rows():
    return file_table_rows_for(current_data_version())


@st.cache_resource(show_spinner=False)
def rates_for_version(tables_key, data_version):
    """RateTables for a hashable copy of the three tables. The file values
    give the base network's own RateTables; edits give a NEW object from
    RateTables.with_overrides (DataError if a value is rejected)."""
    base = get_base_network()
    if tables_key is None or tuple(tables_key) == file_table_rows():
        return base.rates
    truck_rows, crew_rows, fee_rows = [rows_from_key(part) for part in tables_key]
    truck_names = [str(row["truck_type"]) for row in truck_rows]
    return base.rates.with_overrides(
        trucks=[truck_from_row(row) for row in truck_rows],
        crew=[crew_from_row(row) for row in crew_rows],
        fees=[fee_from_row(row, truck_names) for row in fee_rows])


def rates_for(tables_key):
    return rates_for_version(tables_key, current_data_version())


@st.cache_resource(show_spinner=False)
def network_for_version(config, tables_key, truck_name, data_version):
    """A NEW Network weighted for one truck; the base network is unchanged."""
    return get_base_network().reweighted(config, rates_for(tables_key), truck_name)


def network_for(config, tables_key, truck_name):
    return network_for_version(config, tables_key, truck_name, current_data_version())


@st.cache_resource(show_spinner=False)
def mst_for_version(config, tables_key, data_version):
    """Contracted network: Kruskal on the planning-truck weights (D-052)."""
    return kruskal_mst(network_for(config, tables_key, config.planning_truck).graph)


def mst_for(config, tables_key):
    return mst_for_version(config, tables_key, current_data_version())


@st.cache_resource(show_spinner=False)
def option_for_version(config, tables_key, source, via, target, tons, truck_name, data_version):
    """One delivery priced for one truck (src.planner.plan_delivery)."""
    return plan_delivery(get_base_network(), config, rates_for(tables_key), source, via, target,
                         tons, truck_name)


def option_for(config, tables_key, source, via, target, tons, truck_name):
    return option_for_version(config, tables_key, source, via, target, tons, truck_name,
                              current_data_version())


@st.cache_resource(show_spinner=False)
def options_for_version(config, tables_key, source, via, target, tons, data_version):
    """The same delivery for every truck, cheapest first (recommend_truck)."""
    return recommend_truck(get_base_network(), config, rates_for(tables_key), source, via,
                           target, tons)


def options_for(config, tables_key, source, via, target, tons):
    return options_for_version(config, tables_key, source, via, target, tons,
                               current_data_version())


def active_tables_key():
    snapshot = st.session_state.get(KEY_ACTIVE_RATES)
    return snapshot["tables"] if snapshot else None


def get_network(config):
    """Planning-truck network for `config` with the rate tables of the last
    Generate (file tables before it)."""
    return network_for(config, active_tables_key(), config.planning_truck)


def get_mst(config):
    return mst_for(config, active_tables_key())


# --------------------------------------------------------------
# SECTION: Rates <-> CostConfig
# --------------------------------------------------------------
def default_rates():
    """{diesel, speed, hours, tables} from data/ (config.json + rate tables)."""
    config = get_base_network().config
    return {"diesel": float(config.diesel_price_php_per_liter),
            "speed": float(config.average_speed_kph),
            "hours": float(config.driving_hours_per_day),
            "tables": file_table_rows()}


def make_config(snapshot):
    """Rates snapshot -> NEW CostConfig (planning truck from config.json)."""
    return CostConfig(diesel_price_php_per_liter=float(snapshot["diesel"]),
                      average_speed_kph=float(snapshot["speed"]),
                      driving_hours_per_day=float(snapshot["hours"]),
                      planning_truck=get_base_network().config.planning_truck)


def pending_tables_key():
    state = st.session_state
    return (rows_key(state[KEY_TRUCK_ROWS]), rows_key(state[KEY_CREW_ROWS]),
            rows_key(state[KEY_FEE_ROWS]))


def pending_snapshot():
    """The rates as currently edited (not applied until Generate)."""
    state = st.session_state
    return {"diesel": float(state[KEY_DIESEL]), "speed": float(state[KEY_SPEED]),
            "hours": float(state[KEY_HOURS]), "tables": pending_tables_key()}


def active_config():
    """Config of the last Generate (or data/ before it). Rate edits
    change nothing until Generate plan is pressed (D-043)."""
    return make_config(st.session_state.get(KEY_ACTIVE_RATES) or default_rates())


def truck_names():
    return [str(row["truck_type"]) for row in st.session_state[KEY_TRUCK_ROWS]]


def pending_truck_row(name):
    for row in st.session_state[KEY_TRUCK_ROWS]:
        if row["truck_type"] == name:
            return row
    return None


def validation_problems():
    """(tab, message) for every invalid value in the edited rates."""
    state = st.session_state
    return validate_rate_tables(state[KEY_TRUCK_ROWS], state[KEY_CREW_ROWS], state[KEY_FEE_ROWS],
                                state.get(KEY_DIESEL), state.get(KEY_SPEED),
                                state.get(KEY_HOURS))


def pending_rates():
    """RateTables of the edited tables, or None while they are invalid."""
    if validation_problems():
        return None
    try:
        return rates_for(pending_tables_key())
    except (DataError, ValueError):
        return None


def crew_line_values(truck_name):
    """(drivers, helpers, ₱/day, ₱/km) for the Crew pay line, from the core
    (daily_crew_cost, crew_cost_per_km) on the edited tables; None if the
    tables are invalid."""
    rates = pending_rates()
    if rates is None:
        return None
    try:
        truck = rates.truck(truck_name)
        config = make_config(pending_snapshot())
        return (truck.drivers, truck.helpers, rates.daily_crew_cost(truck),
                crew_cost_per_km(truck, rates, config))
    except (DataError, ValueError):
        return None


def pending_rates_json():
    """rate_tables_to_json of the edited tables (for the zip), or None."""
    rates = pending_rates()
    return rate_tables_to_json(rates) if rates is not None else None


# --------------------------------------------------------------
# SECTION: Defaults for every widget (set once, before drawing)
# --------------------------------------------------------------
def init_state():
    network = get_base_network()
    state = st.session_state
    state.setdefault(KEY_SOURCE, pick_default(names_of_type(network, "Supplier"), DEFAULT_SOURCE))
    state.setdefault(KEY_VIA, DIRECT_LABEL)
    state.setdefault(KEY_DELIVERY, DELIVERY_TYPES[0])
    state.setdefault(KEY_TARGET, pick_default(names_of_type(network, state[KEY_DELIVERY]),
                                              DEFAULT_TARGET))
    state.setdefault(KEY_TONS, DEFAULT_TONS)
    state.setdefault(KEY_TRUCK, network.config.planning_truck)
    state.setdefault(KEY_RECOMMEND, False)
    reset_tables(only_missing=True)
    state.setdefault(KEY_LAYER, "all")
    state.setdefault(KEY_3D, False)
    state.setdefault(KEY_3D_REMOUNT, 0)


def reset_tables(only_missing=False):
    """'Reset tables': diesel, speed, hours and the three tables back to the
    values in data/ (session state only; the app never writes data/)."""
    defaults = default_rates()
    truck_rows, crew_rows, fee_rows = [rows_from_key(part) for part in defaults["tables"]]
    values = [(KEY_DIESEL, defaults["diesel"]), (KEY_SPEED, defaults["speed"]),
              (KEY_HOURS, defaults["hours"]), (KEY_TRUCK_ROWS, truck_rows),
              (KEY_CREW_ROWS, crew_rows), (KEY_FEE_ROWS, fee_rows)]
    for key, value in values:
        if not only_missing or key not in st.session_state:
            st.session_state[key] = value
    if not only_missing:
        # New editor keys, so the editors drop their pending edits.
        st.session_state[KEY_TABLE_VERSION] = st.session_state.get(KEY_TABLE_VERSION, 0) + 1
    st.session_state.setdefault(KEY_TABLE_VERSION, 0)


def apply_editor_edits(table_key, editor_key, row_indices=None):
    """on_change of a rate-table editor: copy its edits into the table rows."""
    from ui.logic import apply_edits
    edits = st.session_state.get(editor_key) or {}
    edited_rows = edits.get("edited_rows") if hasattr(edits, "get") else None
    if edited_rows:
        st.session_state[table_key] = apply_edits(st.session_state[table_key], edited_rows,
                                                  row_indices)


# --------------------------------------------------------------
# SECTION: Generate plan (button callback, runs before the page)
# --------------------------------------------------------------
def generate_plan():
    """Store the plan inputs (names resolved through the hash table) with a
    snapshot of the edited rates, and switch the map to My route. Does
    nothing while a rate value is invalid (the button is disabled then)."""
    state = st.session_state
    state.pop(KEY_GENERATE_ERROR, None)
    if validation_problems():
        return
    snapshot = pending_snapshot()
    try:
        rates_for(snapshot["tables"])
    except (DataError, ValueError) as error:
        state[KEY_GENERATE_ERROR] = f"The rate tables were not accepted: {error}"
        return
    network = get_base_network()
    names = [state.get(KEY_SOURCE), via_name(state.get(KEY_VIA)), state.get(KEY_TARGET)]
    resolved = [network.find(name) if name else None for name in names]
    state[KEY_PLAN] = {
        "source": resolved[0].record.name if resolved[0] else names[0],
        "via": resolved[1].record.name if resolved[1] else None,
        "target": resolved[2].record.name if resolved[2] else names[2],
        "tons": float(state[KEY_TONS]),
        "truck": state[KEY_TRUCK],
        "recommend": bool(state.get(KEY_RECOMMEND)),
        "rates": snapshot,
    }
    state[KEY_ACTIVE_RATES] = snapshot
    state[KEY_LAYER] = "route"


def clear_plan():
    """'Clear route' (SP12): forget the generated plan, back to All
    corridors. Plan inputs and rates are left as they are."""
    st.session_state.pop(KEY_PLAN, None)
    st.session_state[KEY_LAYER] = "all"


def has_plan():
    return st.session_state.get(KEY_PLAN) is not None


def use_supplier(name):
    """'Use it' on the cheaper-supplier tip: swap the supplier in the inputs
    and in the stored plan (same rates), so the plan is regenerated."""
    st.session_state[KEY_SOURCE] = name
    stored = st.session_state.get(KEY_PLAN)
    if stored is not None:
        info = get_base_network().find(name)
        st.session_state[KEY_PLAN] = dict(stored, source=info.record.name if info else name)


def use_truck(name):
    """'Use this truck' on the Recommend-truck table (D-053): set the truck
    and regenerate the stored plan with it (same rates)."""
    st.session_state[KEY_TRUCK] = name
    stored = st.session_state.get(KEY_PLAN)
    if stored is not None:
        st.session_state[KEY_PLAN] = dict(stored, truck=name)
    st.session_state[KEY_LAYER] = "route"


def current_plan():
    """The generated plan recomputed from its stored inputs (cached core
    results), or None before the first Generate. Returns a dict with
    'error' set when a name is unknown or no route exists. 'comparison' and
    'via' are what the maps draw; 'option' is the chosen truck's
    TruckOption; 'options' the recommend_truck list (or None)."""
    stored = st.session_state.get(KEY_PLAN)
    if stored is None:
        return None
    snapshot = stored["rates"]
    tables = snapshot["tables"]
    config = make_config(snapshot)
    plan = {"stored": stored, "config": config, "tables": tables, "tons": stored["tons"],
            "truck": stored["truck"], "via": None, "comparison": None, "option": None,
            "options": None, "network": None, "mst": None, "rates": None, "error": None}
    try:
        plan["rates"] = rates_for(tables)
        plan["network"] = network_for(config, tables, stored["truck"])
        plan["mst"] = mst_for(config, tables)
    except (DataError, ValueError) as error:
        plan["error"] = f"The rate tables were not accepted: {error}"
        return plan
    network = plan["network"]
    source = network.find(stored["source"])
    target = network.find(stored["target"])
    via = network.find(stored["via"]) if stored["via"] else None
    if source is None or target is None or (stored["via"] and via is None):
        plan["error"] = "Unknown supplier, depot or destination."
        return plan
    plan["source"] = source.index
    plan["target"] = target.index
    plan["via"] = via.index if via is not None else None
    try:
        if stored.get("recommend"):
            plan["options"] = options_for(config, tables, source.index, plan["via"],
                                          target.index, stored["tons"])
            plan["option"] = option_for_truck(plan["options"], stored["truck"])
        if plan["option"] is None:
            plan["option"] = option_for(config, tables, source.index, plan["via"],
                                        target.index, stored["tons"], stored["truck"])
    except ValueError:
        plan["error"] = "No route between the chosen hubs."
        return plan
    plan["comparison"] = plan["option"].comparison
    return plan


# --------------------------------------------------------------
# SECTION: Search and map clicks (hash table lookups, D-044)
# --------------------------------------------------------------
def run_search():
    """on_change of the top-bar hub dropdown (picked or typed). The text
    is resolved with network.find(); a hit puts the exact facility name
    back into the dropdown."""
    network = get_base_network()
    query = st.session_state.get(KEY_SEARCH) or ""
    st.session_state[KEY_SEARCH_QUERY] = query
    if not query.strip():
        st.session_state[KEY_SEARCH_RESULT] = None
        st.session_state[KEY_FOCUS] = None       # cleared search -> whole-island view
        return
    info = network.find(query)
    location = network.lookup.locate(query)
    if info is None or location is None:
        st.session_state[KEY_SEARCH_RESULT] = (search_miss_text(query), False, None)
        st.session_state[KEY_TOAST] = search_miss_text(query)
        return
    bucket, position = location
    message = search_hit_text(info.record.name, bucket, position)
    st.session_state[KEY_SEARCH] = info.record.name
    st.session_state[KEY_FOCUS] = info.record.name
    st.session_state[KEY_SEARCH_RESULT] = (message, True, bucket)
    st.session_state[KEY_TOAST] = message


def map3d_chart_key():
    """Key for st.pydeck_chart (RM10). Changes after each applied 3D pick,
    so the chart remounts without Streamlit's selection dimming."""
    return chart_key(st.session_state.get(KEY_3D_REMOUNT, 0))


def apply_map_click(tooltip):
    """Fill the Plan-panel field for a clicked marker. Must run before the
    plan widgets are drawn. Each click is applied once. In 3D the chart key
    changes afterwards and the page reruns (RM10)."""
    if not tooltip or tooltip == st.session_state.get(KEY_LAST_CLICK):
        return
    st.session_state[KEY_LAST_CLICK] = tooltip
    info = get_base_network().find(tooltip)
    if info is None:
        return
    record = info.record
    field = plan_field_for(record.node_type)
    if field == "source":
        st.session_state[KEY_SOURCE] = record.name
        st.session_state[KEY_TOAST] = f"Supplier set to {record.name}"
    elif field == "via":
        st.session_state[KEY_VIA] = record.name
        st.session_state[KEY_TOAST] = f"Via depot set to {record.name}"
    elif field == "target":
        st.session_state[KEY_DELIVERY] = record.node_type
        st.session_state[KEY_TARGET] = record.name
        st.session_state[KEY_TOAST] = f"Destination set to {record.name}"
    if st.session_state.get(KEY_3D):
        st.session_state[KEY_3D_REMOUNT] = st.session_state.get(KEY_3D_REMOUNT, 0) + 1
        st.rerun()


def show_pending_toast():
    message = st.session_state.pop(KEY_TOAST, None)
    if message:
        st.toast(message)
