# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        ui/state.py
# Description: Session state for the single page (D-040): cached base
#              network, network + MST per cost config, plan inputs,
#              the generated plan, focused hub (search) and map layer.
#              Every node name is resolved through network.find().
# Group members: Feevol Into
# ==============================================================

import os

import streamlit as st

from src.data_loader import CostConfig, load_land_outline
from src.kruskal import kruskal_mst
from src.network import build_network
from src.routing import compare_routes_via
from ui.formatters import search_hit_text, search_miss_text
from ui.logic import DELIVERY_TYPES, DIRECT_LABEL, names_of_type, pick_default, plan_field_for, via_name

DATA_DIR = "data"
OUTLINE_FILE = "mindanao_outline.geojson"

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
KEY_DRIVER = "rate_driver"
KEY_TOLLS = "rate_tolls"
KEY_MAINTENANCE = "rate_maintenance"
KEY_PLAN = "generated_plan"          # inputs stored by Generate plan (D-043)
KEY_PLAN_COUNT = "plan_count"        # plans generated so far = the newest plan_id (D-049)
KEY_ACTIVE_RATES = "active_rates"    # rates the map/stat strip use (last Generate)
KEY_LAYER = "map_layer"
KEY_3D = "map_3d"                    # 3D view toggle (SP14)
KEY_3D_USED = "map_3d_used"          # True once 3D was shown (drawing library sent)
KEY_FOCUS = "focus_hub"
KEY_SEARCH = "hub_search"
KEY_SEARCH_QUERY = "search_query"   # raw text of the last search (before resolving)
KEY_SEARCH_RESULT = "search_result"  # (message, found?, bucket or None)
KEY_LAST_CLICK = "last_map_click"
KEY_TOAST = "pending_toast"

DEFAULT_SOURCE = "Davao Main Supply"
DEFAULT_TARGET = "Butuan Branch"
DEFAULT_TONS = 20.0
MIN_RATE = 0.01                      # every rate must be > 0 (D-042)


# --------------------------------------------------------------
# SECTION: Cached network and algorithm results
# --------------------------------------------------------------
@st.cache_resource(show_spinner="Loading the network…")
def get_base_network():
    """Built once per server from data/ (never edited afterwards, D-018)."""
    return build_network(DATA_DIR)


@st.cache_resource(show_spinner=False)
def get_network(config):
    """A NEW Network weighted by `config` (CostConfig is frozen, so it is
    the cache key); the base network stays unchanged."""
    return get_base_network().reweighted(config)


@st.cache_resource(show_spinner=False)
def get_mst(config):
    return kruskal_mst(get_network(config).graph)


@st.cache_resource(show_spinner=False)
def get_land_outline():
    """Land rings behind the 3D map (D-049); [] when the file is missing."""
    return load_land_outline(os.path.join(DATA_DIR, OUTLINE_FILE))


# --------------------------------------------------------------
# SECTION: Rates <-> CostConfig
# --------------------------------------------------------------
def truck_types():
    return list(get_base_network().truck_types)


def truck_named(name):
    trucks = truck_types()
    for truck in trucks:
        if truck.name == name:
            return truck
    return trucks[0]


def default_rates():
    """(diesel, truck name, driver, tolls & fees, maintenance) from config.json."""
    config = get_base_network().config
    return (float(config.diesel_price_php_per_liter), config.truck_name,
            float(config.driver_php_per_km), float(config.tolls_fees_php_per_km),
            float(config.maintenance_php_per_km))


def make_config(rates):
    """Rates tuple -> NEW CostConfig; the truck sets km/L and payload."""
    diesel, truck_name, driver, tolls, maintenance = rates
    truck = truck_named(truck_name)
    return CostConfig(diesel_price_php_per_liter=float(diesel),
                      truck_km_per_liter=truck.km_per_liter, payload_tons=truck.payload_tons,
                      driver_php_per_km=float(driver), tolls_fees_php_per_km=float(tolls),
                      maintenance_php_per_km=float(maintenance), truck_name=truck.name)


def rates_from_widgets():
    state = st.session_state
    return (float(state[KEY_DIESEL]), state[KEY_TRUCK], float(state[KEY_DRIVER]),
            float(state[KEY_TOLLS]), float(state[KEY_MAINTENANCE]))


def active_config():
    """Config of the last Generate (or config.json before it). Rate edits
    change nothing until Generate plan is pressed (D-043)."""
    return make_config(st.session_state.get(KEY_ACTIVE_RATES, default_rates()))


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
    reset_rates(only_missing=True)
    state.setdefault(KEY_LAYER, "all")
    state.setdefault(KEY_3D, False)


def reset_rates(only_missing=False):
    diesel, truck_name, driver, tolls, maintenance = default_rates()
    values = [(KEY_DIESEL, diesel), (KEY_TRUCK, truck_name), (KEY_DRIVER, driver),
              (KEY_TOLLS, tolls), (KEY_MAINTENANCE, maintenance)]
    for key, value in values:
        if not only_missing or key not in st.session_state:
            st.session_state[key] = value


# --------------------------------------------------------------
# SECTION: Generate plan (button callback, runs before the page)
# --------------------------------------------------------------
def generate_plan():
    """Store the plan inputs (names resolved through the hash table) and
    switch the map to My route."""
    network = get_base_network()
    state = st.session_state
    names = [state.get(KEY_SOURCE), via_name(state.get(KEY_VIA)), state.get(KEY_TARGET)]
    resolved = [network.find(name) if name else None for name in names]
    rates = rates_from_widgets()
    state[KEY_PLAN_COUNT] = state.get(KEY_PLAN_COUNT, 0) + 1     # never reused
    state[KEY_PLAN] = {
        "plan_id": state[KEY_PLAN_COUNT],
        "source": resolved[0].record.name if resolved[0] else names[0],
        "via": resolved[1].record.name if resolved[1] else None,
        "target": resolved[2].record.name if resolved[2] else names[2],
        "tons": float(state[KEY_TONS]),
        "rates": rates,
    }
    state[KEY_ACTIVE_RATES] = rates
    state[KEY_LAYER] = "route"


def clear_plan():
    """'Clear route' (SP12): forget the generated plan, back to All
    corridors. Plan inputs and rates are left as they are."""
    st.session_state.pop(KEY_PLAN, None)
    st.session_state[KEY_LAYER] = "all"


def has_plan():
    return st.session_state.get(KEY_PLAN) is not None


def use_supplier(name):
    """'Use it' on the cheaper-supplier tip: swap the supplier, regenerate."""
    st.session_state[KEY_SOURCE] = name
    generate_plan()


def current_plan():
    """The generated plan recomputed from its stored inputs (cached network
    and MST), or None before the first Generate. Returns a dict with
    'error' set when a name is unknown or no route exists."""
    stored = st.session_state.get(KEY_PLAN)
    if stored is None:
        return None
    config = make_config(stored["rates"])
    network = get_network(config)
    mst = get_mst(config)
    plan = {"stored": stored, "plan_id": stored.get("plan_id", 0), "config": config,
            "network": network, "mst": mst, "tons": stored["tons"],
            "via": None, "comparison": None, "error": None}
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
        plan["comparison"] = compare_routes_via(network.graph, mst, source.index,
                                                plan["via"], target.index)
    except ValueError:
        plan["error"] = "No route between the chosen hubs."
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


def apply_map_click(tooltip):
    """Fill the Plan-panel field for a clicked marker. Must run before the
    plan widgets are drawn. Each click is applied once."""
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


def show_pending_toast():
    message = st.session_state.pop(KEY_TOAST, None)
    if message:
        st.toast(message)
