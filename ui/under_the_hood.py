# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        ui/under_the_hood.py
# Description: "Under the hood" expander (D-044): the hand-built hash
#              table (bucket chart, load factor, chains, last search)
#              and the data files as tables (nodes, edges, config and
#              the three rate tables, D-050). Reads the table
#              through its own methods; computes no hashes.
# Group members: Feevol Into
# ==============================================================
"""The "Under the hood" expander: the hash table and the raw data files
(UI layer).

Called by streamlit_app.py with the current network. The Hash table tab
shows how network.lookup (the hand-built hash table with chaining in
src/hash_table.py) stores the hub names: bucket chart, load factor and the
chain in each bucket, plus how the last search was found
(lookup_to_json in src/serializers.py). The Data files tab shows the
loaded CSV/JSON files as tables.

Key idea: every number here is read from the table's own methods
(bucket_lengths, keys, locate, load_factor); nothing is hashed in the UI.
"""

import pandas as pd
import streamlit as st

from src.serializers import lookup_to_json, rate_tables_to_json
from ui import state
from ui.formatters import number_text
from ui.logic import (RATE_FILE_NAMES, bucket_summary, edge_table_rows, node_table_rows,
                      non_empty_bucket_rows)
from ui.theme import bucket_chart_html, render_html, render_table


# --------------------------------------------------------------
# SECTION: Entry point
# --------------------------------------------------------------
# One expander with two tabs.
def render_under_the_hood(network):
    """Draw the Under the hood expander with its Hash table and Data files
    tabs."""
    with st.expander("Under the hood — hash table & data files"):
        hash_tab, files_tab = st.tabs(["Hash table", "Data files"])
        with hash_tab:
            _render_hash_table(network)
        with files_tab:
            _render_data_files(network)


# --------------------------------------------------------------
# SECTION: Hash table (chaining, D-022, D-024)
# --------------------------------------------------------------
# Summary numbers, the bucket bar chart, how the last search was resolved,
# and the list of non-empty buckets with their chains.
def _render_hash_table(network):
    """Draw the Hash table tab. The bucket of the last successful search
    (stored by state.run_search) is highlighted in the chart and table."""
    lookup = network.lookup
    summary = bucket_summary(lookup)
    result = st.session_state.get(state.KEY_SEARCH_RESULT)
    # result = (message, found?, bucket); highlight only a successful search.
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
# The data files shown as tables, so the instructor can see the input data.
def _render_data_files(network):
    """Draw the Data files tab: nodes and edges of `network`, then the
    settings and rate tables of the base network as loaded from data/."""
    st.markdown("**data/nodes.csv**")
    render_table(node_table_rows(network))
    st.markdown("**data/edges.csv**")
    render_table(edge_table_rows(network))
    base = state.get_base_network()
    config = base.config
    st.markdown("**data/config.json**")
    settings = [("Diesel price (₱ per liter)", number_text(config.diesel_price_php_per_liter)),
                ("Average speed (km/h)", number_text(config.average_speed_kph)),
                ("Driving hours per day", number_text(config.driving_hours_per_day)),
                ("Planning truck (contracted network)", config.planning_truck)]
    st.dataframe(pd.DataFrame([{"Setting": name, "Value": value} for name, value in settings]),
                 hide_index=True, width="content")
    # The rate tables as loaded into RateTables (rate_tables_to_json, D-050).
    tables = rate_tables_to_json(base.rates)
    for file_name, part in zip(RATE_FILE_NAMES, ["trucks", "crew", "fees"]):
        st.markdown(f"**data/{file_name}**")
        st.dataframe(pd.DataFrame(tables[part]), hide_index=True, width="stretch")
    st.caption("All rates are placeholder estimates (verified = false) to check before the "
               "demo. Truck types and corridor fees are looked up through the same hand-built "
               "hash table (keys: truck name, and \"A|B\" for a corridor, D-054).")
