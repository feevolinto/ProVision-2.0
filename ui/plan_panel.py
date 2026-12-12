# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        ui/plan_panel.py
# Description: "Plan a delivery" panel (D-040..D-043): ① From supplier,
#              ② Via depot (optional), ③ To branch / project site,
#              ④ Load, the cost rates, Reset rates and Generate plan.
#              Nothing is recomputed until Generate plan is pressed.
# Group members: Feevol Into
# ==============================================================

import streamlit as st

from ui import state
from ui.formatters import truck_text
from ui.logic import DELIVERY_TYPES, names_of_type, pick_default, via_choices
from ui.theme import render_html, section_label


# --------------------------------------------------------------
# SECTION: Keep selections valid for their option lists
# --------------------------------------------------------------
def _keep_in(key, choices, preferred=None):
    """Widget values must be in their options before the widget is drawn."""
    if st.session_state.get(key) not in choices:
        st.session_state[key] = pick_default(choices, preferred)


def _on_delivery_change():
    network = state.get_base_network()
    _keep_in(state.KEY_TARGET, names_of_type(network, st.session_state[state.KEY_DELIVERY]))


def _card_title(number, text):
    render_html(f'<div class="pv-heading" style="font-size:1rem;margin-bottom:2px;">'
                f'{number} {text}</div>')


def _arrow():
    render_html('<div class="pv-arrow">›</div>')


# --------------------------------------------------------------
# SECTION: Panel
# --------------------------------------------------------------
def render_plan_panel():
    network = state.get_base_network()
    suppliers = names_of_type(network, "Supplier")
    vias = via_choices(network)
    _keep_in(state.KEY_SOURCE, suppliers)
    _keep_in(state.KEY_VIA, vias)
    if st.session_state.get(state.KEY_DELIVERY) not in DELIVERY_TYPES:
        st.session_state[state.KEY_DELIVERY] = DELIVERY_TYPES[0]
    destinations = names_of_type(network, st.session_state[state.KEY_DELIVERY])
    _keep_in(state.KEY_TARGET, destinations)

    section_label("Plan a delivery")
    with st.container(key="plan_cards"):
        columns = st.columns([3, 0.35, 3, 0.35, 4, 2])
        with columns[0], st.container(border=True):
            _card_title("①", "From")
            st.selectbox("Supplier", suppliers, key=state.KEY_SOURCE)
        with columns[1]:
            _arrow()
        with columns[2], st.container(border=True):
            _card_title("②", "Via (optional)")
            st.selectbox("Depot", vias, key=state.KEY_VIA)
        with columns[3]:
            _arrow()
        with columns[4], st.container(border=True):
            _card_title("③", "To")
            st.radio("Delivery type", DELIVERY_TYPES, key=state.KEY_DELIVERY, horizontal=True,
                     on_change=_on_delivery_change)
            st.selectbox("Destination", destinations, key=state.KEY_TARGET)
        with columns[5], st.container(border=True):
            _card_title("④", "Load")
            st.number_input("Tons", min_value=0.1, step=1.0, key=state.KEY_TONS)

    render_rates()


# --------------------------------------------------------------
# SECTION: Cost rates + buttons (D-042)
# --------------------------------------------------------------
def render_rates():
    trucks = state.truck_types()
    truck_names = [truck.name for truck in trucks]
    _keep_in(state.KEY_TRUCK, truck_names)

    section_label("Cost rates")
    with st.container(border=True):
        fuel = st.columns([0.7, 2.2, 2.2, 2.4], vertical_alignment="bottom")
        fuel[0].markdown("**Fuel**")
        fuel[1].number_input("Diesel ₱/L", min_value=state.MIN_RATE, step=0.5, format="%.2f",
                             key=state.KEY_DIESEL)
        fuel[2].selectbox("Truck", truck_names, key=state.KEY_TRUCK)
        truck = state.truck_named(st.session_state[state.KEY_TRUCK])
        fuel[3].markdown(f'<div class="pv-muted" style="padding-bottom:12px;">'
                         f'{truck_text(truck.payload_tons, truck.km_per_liter)}</div>',
                         unsafe_allow_html=True)

        other = st.columns([0.7, 2.2, 2.2, 2.4], vertical_alignment="bottom")
        other[0].markdown("**Other**")
        other[1].number_input("Driver & helper ₱/km", min_value=state.MIN_RATE, step=1.0,
                              format="%.2f", key=state.KEY_DRIVER)
        other[2].number_input("Tolls & fees ₱/km", min_value=state.MIN_RATE, step=1.0,
                              format="%.2f", key=state.KEY_TOLLS)
        other[3].number_input("Maintenance ₱/km", min_value=state.MIN_RATE, step=1.0,
                              format="%.2f", key=state.KEY_MAINTENANCE)

        buttons = st.columns([4, 1.5, 1.5, 2.2])
        buttons[0].caption("Rates are estimates from data/config.json; changes apply when you "
                           "press Generate plan.")
        buttons[1].button("Reset rates", key="reset_rates", on_click=state.reset_rates,
                          width="stretch")
        if state.has_plan():                     # SP12: only when there is a route to clear
            buttons[2].button("Clear route", key="clear_route", on_click=state.clear_plan,
                              type="secondary", width="stretch")
        buttons[3].button("Generate plan", key="generate_plan", type="primary",
                          on_click=state.generate_plan, width="stretch")
