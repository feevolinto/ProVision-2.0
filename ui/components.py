# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        ui/components.py
# Description: Small Streamlit building blocks shared by the pages:
#              header/footer, showing a folium map, node details card
#              with "Route from here" / "Route to here" (D-033).
# Group members: Feevol Into
# ==============================================================

import streamlit as st
from streamlit_folium import st_folium

from ui import state
from ui.formatters import tons
from ui.logic import route_actions_for
from ui.theme import footer_html, header_html

ROUTE_PLANNER_PAGE = "app_pages/route_planner.py"


# --------------------------------------------------------------
# SECTION: Branding
# --------------------------------------------------------------
def render_header():
    st.markdown(header_html(), unsafe_allow_html=True)


def render_footer():
    st.markdown(footer_html(), unsafe_allow_html=True)


# --------------------------------------------------------------
# SECTION: Map display
# --------------------------------------------------------------
def show_map(fmap, key, height=520, clickable=False):
    """Draw a folium map. Static maps return nothing (no reruns on pan);
    clickable maps return the clicked marker's tooltip text or None."""
    returned = ["last_object_clicked_tooltip"] if clickable else []
    result = st_folium(fmap, key=key, height=height, use_container_width=True,
                       returned_objects=returned)
    if clickable and isinstance(result, dict):
        return result.get("last_object_clicked_tooltip")
    return None


# --------------------------------------------------------------
# SECTION: Node details card
# --------------------------------------------------------------
def _go_route(source, destination):
    state.set_route_prefill(source, destination)
    st.switch_page(ROUTE_PLANNER_PAGE)


def node_details(info, key_prefix):
    """Details of a node found through network.find(); route buttons
    for suppliers (from) and branches/project sites (to)."""
    record = info.record
    with st.container(border=True):
        st.markdown(f"#### {record.name}")
        st.markdown(f"**Type:** {record.node_type}  \n"
                    f"**Location:** {record.city}, {record.province}  \n"
                    f"**Stock capacity:** {tons(record.stock_capacity_tons)}  \n"
                    f"**Graph index:** {info.index}")
        st.markdown("**Materials:** " + ", ".join(record.materials))
        actions = route_actions_for(record.node_type)
        if "from" in actions and st.button("Route from here", key=f"{key_prefix}_from",
                                           type="primary"):
            _go_route(record.name, None)
        if "to" in actions and st.button("Route to here", key=f"{key_prefix}_to",
                                         type="primary"):
            _go_route(None, record.name)
        if not actions:
            st.caption("Depots are transit points: pick a supplier or destination to route.")
