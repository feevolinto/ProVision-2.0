# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        ui/under_the_hood.py
# Description: "Under the hood" expander (D-044): the hand-built hash
#              table (bucket chart, load factor, chains, last search)
#              and the three data files as tables. Reads the table
#              through its own methods; computes no hashes.
# Group members: Feevol Into
# ==============================================================

import pandas as pd
import streamlit as st

from src.serializers import lookup_to_json
from ui import state
from ui.formatters import number_text
from ui.logic import bucket_summary, edge_table_rows, node_table_rows, non_empty_bucket_rows
from ui.theme import bucket_chart_html, render_html, render_table


# --------------------------------------------------------------
# SECTION: Entry point
# --------------------------------------------------------------
def render_under_the_hood(network):
    with st.expander("Under the hood — hash table & data files"):
        hash_tab, files_tab = st.tabs(["Hash table", "Data files"])
        with hash_tab:
            _render_hash_table(network)
        with files_tab:
            _render_data_files(network)


# --------------------------------------------------------------
# SECTION: Hash table (chaining, D-022, D-024)
# --------------------------------------------------------------
def _render_hash_table(network):
    lookup = network.lookup
    summary = bucket_summary(lookup)
    result = st.session_state.get(state.KEY_SEARCH_RESULT)
    highlight = result[2] if result and result[1] else None

    numbers = st.columns(5)
    numbers[0].metric("Capacity (buckets)", str(summary["capacity"]))
    numbers[1].metric("Keys stored", str(summary["keys"]))
    numbers[2].metric("Load factor", f"{summary['load_factor']:.2f}")
    numbers[3].metric("Collided buckets", str(summary["collisions"]))
    numbers[4].metric("Longest chain", str(summary["longest"]))
    st.caption("Keys are facility names and their cities (D-024), normalised (trimmed, "
               "lower-case) and hashed with a base-37 polynomial into a prime number of "
               "buckets; collisions are chained in a linked list.")

    render_html(bucket_chart_html(lookup.bucket_lengths(), highlight))

    query = st.session_state.get(state.KEY_SEARCH_QUERY) or ""
    if highlight is not None and query:
        found = lookup_to_json(network, query)
        if found is not None:
            st.markdown(f"Last search `{query}` → normalised key `{found['normalized_key']}` → "
                        f"bucket **{found['bucket_index']}**, position "
                        f"**{found['chain_position']}** → **{found['name']}** "
                        f"({found['matched_key_kind']} key).")

    st.markdown("**Non-empty buckets and their chains**")
    st.dataframe(pd.DataFrame(non_empty_bucket_rows(lookup, highlight)), hide_index=True,
                 width="stretch")


# --------------------------------------------------------------
# SECTION: Data files (as loaded by src/data_loader.py)
# --------------------------------------------------------------
def _render_data_files(network):
    st.markdown("**data/nodes.csv**")
    render_table(node_table_rows(network))
    st.markdown("**data/edges.csv**")
    render_table(edge_table_rows(network))
    st.markdown("**data/config.json**")
    config = state.get_base_network().config
    rates = [("Diesel ₱/L", config.diesel_price_php_per_liter),
             ("Driver & helper ₱/km", config.driver_php_per_km),
             ("Tolls & fees ₱/km", config.tolls_fees_php_per_km),
             ("Maintenance ₱/km", config.maintenance_php_per_km),
             ("Default truck", config.truck_name)]
    columns = st.columns(2)
    columns[0].dataframe(pd.DataFrame([{"Setting": name, "Value": str(value)}
                                       for name, value in rates]),
                         hide_index=True, width="stretch")
    columns[1].dataframe(pd.DataFrame([{"Truck": truck.name,
                                        "Payload (t)": number_text(truck.payload_tons),
                                        "km/L": number_text(truck.km_per_liter)}
                                       for truck in network.truck_types]),
                         hide_index=True, width="stretch")
    st.caption("All rates are placeholder estimates to verify before the demo.")
