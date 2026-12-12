# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        streamlit_app.py
# Description: ProVision 2.0 entry point: page config, branding header,
#              multipage navigation and footer.
#              Run: streamlit run streamlit_app.py
# Group members: Feevol Into
# ==============================================================

import streamlit as st

from ui.components import render_footer, render_header
from ui.theme import APP_NAME

# --------------------------------------------------------------
# SECTION: Page config (must be the first Streamlit call)
# --------------------------------------------------------------
st.set_page_config(page_title=APP_NAME, page_icon="🏗️", layout="wide")

# --------------------------------------------------------------
# SECTION: Navigation (D-032)
# --------------------------------------------------------------
PAGES = [
    st.Page("app_pages/overview.py", title="Overview", icon=":material/dashboard:", default=True),
    st.Page("app_pages/network_map.py", title="Network Map", icon=":material/map:"),
    st.Page("app_pages/contracted.py", title="Contracted Network", icon=":material/account_tree:"),
    st.Page("app_pages/route_planner.py", title="Route Planner", icon=":material/local_shipping:"),
    st.Page("app_pages/node_lookup.py", title="Node Lookup", icon=":material/search:"),
    st.Page("app_pages/settings.py", title="Settings", icon=":material/settings:"),
]

current_page = st.navigation(PAGES)

# --------------------------------------------------------------
# SECTION: Layout: header, page, footer
# --------------------------------------------------------------
render_header()
current_page.run()
render_footer()
