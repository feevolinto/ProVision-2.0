# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        ui/state.py
# Description: Session state for the dashboard: cached base network,
#              current cost config, reweighted network and MST per
#              config, KPIs, selected node and Route Planner prefill.
# Group members: Feevol Into
# ==============================================================

import streamlit as st

from src.data_loader import CostConfig
from src.kruskal import kruskal_mst
from src.network import build_network

DATA_DIR = "data"

# Session-state keys (one place, so pages never misspell them).
KEY_CONFIG = "cost_config_values"
KEY_SELECTED = "selected_node"
KEY_PREFILL = "route_prefill"
KEY_TILES = "map_tiles"

TILE_CHOICES = ["CartoDB positron", "OpenStreetMap"]


# --------------------------------------------------------------
# SECTION: Config <-> plain values (hashable cache key)
# --------------------------------------------------------------
def config_values(config):
    """CostConfig -> tuple of its four numbers (used as the cache key)."""
    return (float(config.diesel_price_php_per_liter), float(config.truck_km_per_liter),
            float(config.other_cost_php_per_km), float(config.payload_tons))


def config_from_values(values):
    diesel, km_per_liter, other, payload = values
    return CostConfig(diesel_price_php_per_liter=diesel, truck_km_per_liter=km_per_liter,
                      other_cost_php_per_km=other, payload_tons=payload)


# --------------------------------------------------------------
# SECTION: Cached network and algorithm results
# --------------------------------------------------------------
@st.cache_resource(show_spinner="Loading the network…")
def get_base_network():
    """Built once per server from data/ (never edited afterwards, D-018)."""
    return build_network(DATA_DIR)


@st.cache_resource(show_spinner=False)
def _network_for(values):
    # A NEW Network with weights from this config; the base stays unchanged.
    return get_base_network().reweighted(config_from_values(values))


@st.cache_resource(show_spinner=False)
def _mst_for(values):
    return kruskal_mst(_network_for(values).graph)


def get_cost_config():
    if KEY_CONFIG not in st.session_state:
        st.session_state[KEY_CONFIG] = config_values(get_base_network().config)
    return config_from_values(st.session_state[KEY_CONFIG])


def set_cost_config(config):
    st.session_state[KEY_CONFIG] = config_values(config)


def get_network():
    return _network_for(config_values(get_cost_config()))


def get_mst():
    return _mst_for(config_values(get_cost_config()))


def get_file_mst():
    """MST with the cost values from data/config.json (Settings comparison)."""
    return _mst_for(config_values(get_base_network().config))


def get_kpis():
    """compute_kpis on the current network + MST. Imported lazily so the
    pages still load if src/metrics.py is missing (returns None then)."""
    try:
        from src.metrics import compute_kpis
    except ImportError:
        return None
    return compute_kpis(get_network().graph, get_mst())


# --------------------------------------------------------------
# SECTION: Selections and Route Planner prefill (D-033)
# --------------------------------------------------------------
def get_selected_node():
    return st.session_state.get(KEY_SELECTED)


def set_selected_node(name):
    st.session_state[KEY_SELECTED] = name


def set_route_prefill(source, destination):
    st.session_state[KEY_PREFILL] = (source, destination)


def pop_route_prefill():
    """(source, destination) once, then cleared; None if nothing pending."""
    return st.session_state.pop(KEY_PREFILL, None)


def get_tiles():
    return st.session_state.get(KEY_TILES, TILE_CHOICES[0])


def set_tiles(tiles):
    st.session_state[KEY_TILES] = tiles
