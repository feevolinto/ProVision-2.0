# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        app_pages/node_lookup.py
# Description: Node Lookup page: free-text search through the hand-
#              built hash table (facility or city names, D-024), the
#              result card with bucket/chain position, and a view of
#              every bucket so collisions are visible.
# Group members: Feevol Into
# ==============================================================

import pandas as pd
import streamlit as st

from src.serializers import lookup_to_json
from ui import map_view, state
from ui.components import node_details, show_map
from ui.logic import bucket_summary, non_empty_bucket_rows

network = state.get_network()
lookup = network.lookup

QUERY_KEY = "lookup_query"
DEMO_QUERY = "  davao MAIN supply "

st.subheader("Node Lookup (hash table with chaining)")

# --------------------------------------------------------------
# SECTION: Search
# --------------------------------------------------------------
st.session_state.setdefault(QUERY_KEY, DEMO_QUERY)
query = st.text_input("Facility or city name (case and extra spaces are ignored)",
                      key=QUERY_KEY,
                      help='Try "  davao MAIN supply ", "Davao", "cagayan de oro" or "Mati".')
st.caption(f'Normalized key: "{lookup.normalize_key(query)}" · hash = polynomial rolling '
           f"hash (base 37) mod {lookup.capacity()} buckets")

# --------------------------------------------------------------
# SECTION: Result card
# --------------------------------------------------------------
result = lookup_to_json(network, query) if query.strip() else None
highlight_bucket = None

if not query.strip():
    st.info("Type a facility or city name.")
elif result is None:
    st.error(f'No node found for "{query.strip()}".')
else:
    highlight_bucket = result["bucket_index"]
    info = network.find(query)
    state.set_selected_node(info.record.name)
    kind = "facility name" if result["matched_key_kind"] == "facility" else "city"
    card_column, where_column, map_column = st.columns([2, 1, 2])
    with card_column:
        node_details(info, key_prefix="lookup_details")
    with where_column:
        st.metric("Matched key", kind, border=True)
        st.metric("Bucket index", result["bucket_index"], border=True)
        st.metric("Position in chain", result["chain_position"], border=True,
                  help="0 = first node of the bucket's linked list")
    with map_column:
        fmap = map_view.build_base_map(network, state.get_tiles())
        map_view.add_corridors(fmap, network, network.graph.edge_list(), "dimmed")
        map_view.add_nodes(fmap, network, selected=info.record.name)
        show_map(fmap, key="lookup_map", height=330)

# --------------------------------------------------------------
# SECTION: Hash table view
# --------------------------------------------------------------
st.markdown("#### Inside the hash table")
summary = bucket_summary(lookup)
numbers = st.columns(5)
numbers[0].metric("Capacity (buckets)", summary["capacity"], border=True)
numbers[1].metric("Keys stored", summary["keys"], border=True,
                  help="Facility names and city names share one table")
numbers[2].metric("Load factor", f"{summary['load_factor']:.2f}", border=True,
                  help="keys ÷ buckets; the table resizes above 0.75")
numbers[3].metric("Buckets with a collision", summary["collisions"], border=True)
numbers[4].metric("Longest chain", summary["longest"], border=True)

lengths = lookup.bucket_lengths()
chart_data = pd.DataFrame({"Bucket": list(range(len(lengths))), "Chain length": lengths})
st.bar_chart(chart_data, x="Bucket", y="Chain length", color="#1F4E79", height=220)

st.markdown("**Non-empty buckets** (◀ = bucket of the last lookup)")
st.dataframe(pd.DataFrame(non_empty_bucket_rows(lookup, highlight_bucket)), hide_index=True,
             width="stretch")
