# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        app_pages/settings.py
# Description: Settings page: cost parameters -> Recompute (a NEW
#              reweighted network, D-018), before/after contracted
#              cost, reset to file values, and map tiles choice.
# Group members: Feevol Into
# ==============================================================

import streamlit as st

from src.data_loader import CostConfig
from ui import state
from ui.formatters import peso

base_network = state.get_base_network()

FIELDS = [
    # (session key, label, config attribute, step)
    ("set_diesel", "Diesel price (₱ per liter)", "diesel_price_php_per_liter", 1.0),
    ("set_km_per_liter", "Truck fuel economy (km per liter)", "truck_km_per_liter", 0.1),
    ("set_other", "Other costs (₱ per km)", "other_cost_php_per_km", 1.0),
    ("set_payload", "Payload (tons per truck)", "payload_tons", 1.0),
]
CHANGE_KEY = "settings_last_change"     # (contracted cost before, after)

st.subheader("Settings")


# --------------------------------------------------------------
# SECTION: Callbacks (run before the page redraws)
# --------------------------------------------------------------
def load_fields(config):
    for key, _label, attribute, _step in FIELDS:
        st.session_state[key] = float(getattr(config, attribute))


def apply_config(new_config):
    before = state.get_mst().total_cost
    state.set_cost_config(new_config)
    after = state.get_mst().total_cost
    st.session_state[CHANGE_KEY] = (before, after)
    load_fields(new_config)


def on_recompute():
    values = {attribute: float(st.session_state[key]) for key, _l, attribute, _s in FIELDS}
    apply_config(CostConfig(**values))


def on_reset():
    apply_config(base_network.config)


# --------------------------------------------------------------
# SECTION: Cost inputs
# --------------------------------------------------------------
if FIELDS[0][0] not in st.session_state:
    load_fields(state.get_cost_config())

input_column, result_column = st.columns([2, 3])
with input_column:
    with st.form("cost_form", border=True):
        st.markdown("**Delivery cost model** (₱ per ton per corridor)")
        for key, label, _attribute, step in FIELDS:
            st.number_input(label, min_value=0.01, step=step, format="%.2f", key=key)
        st.form_submit_button("Recompute", type="primary", on_click=on_recompute,
                              width="stretch")
    st.button("Reset to file values", on_click=on_reset, key="settings_reset",
              width="stretch")

with result_column:
    current = state.get_network().config
    st.markdown("**Current settings**")
    st.markdown(f"- Diesel: {peso(current.diesel_price_php_per_liter)}/L\n"
                f"- Fuel economy: {current.truck_km_per_liter:g} km/L\n"
                f"- Other costs: {peso(current.other_cost_php_per_km)}/km\n"
                f"- Payload: {current.payload_tons:g} tons\n\n"
                "₱/ton = distance × (diesel ÷ km per liter + other ₱/km) ÷ payload")
    change = st.session_state.get(CHANGE_KEY)
    if change is not None:
        before, after = change
        columns = st.columns(2)
        columns[0].metric("Contracted cost before", f"{peso(before)}/ton", border=True)
        columns[1].metric("Contracted cost after", f"{peso(after)}/ton",
                          delta=f"{peso(after - before)}", delta_color="inverse", border=True)
        st.caption("Overview KPIs, the contracted network and every route now use these values.")
    file_cost = state.get_file_mst().total_cost
    st.caption(f"Contracted cost with the file values: {peso(file_cost)}/ton")

# --------------------------------------------------------------
# SECTION: Map tiles (D-029)
# --------------------------------------------------------------
st.markdown("#### Map")
tiles = st.radio("Map tiles", state.TILE_CHOICES, horizontal=True,
                 index=state.TILE_CHOICES.index(state.get_tiles()),
                 format_func=lambda name: {"CartoDB positron": "CartoDB Positron"}.get(name, name))
state.set_tiles(tiles)
