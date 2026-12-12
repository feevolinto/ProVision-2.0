# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        ui/theme.py
# Description: ProVision 2.0 branding: palette, node and line styles,
#              map legend HTML, page header and footer HTML (D-034).
#              Pure data and strings, no Streamlit import.
# Group members: Feevol Into
# ==============================================================


# --------------------------------------------------------------
# SECTION: Branding and palette (D-034)
# --------------------------------------------------------------
APP_NAME = "ProVision 2.0"
APP_SUBTITLE = "Mindanao Construction Supply Network Mapping System"
FOOTER_TEXT = "CMSC 122 · Feevol Into"

STEEL_BLUE = "#1F4E79"
SAFETY_ORANGE = "#F28C28"
LIGHT_STEEL = "#EEF3F8"
TEXT_COLOR = "#1B2A3A"
CORRIDOR_GREY = "#9AA5B1"
BRANCH_GREEN = "#2E8B57"
DEPOT_ORANGE = "#E07B00"
PROJECT_RED = "#C0392B"
REJECTED_RED = "#D62828"

NODE_TYPES = ["Supplier", "Branch", "Depot", "Project site"]


# --------------------------------------------------------------
# SECTION: Node styles (SPEC §8)
# --------------------------------------------------------------
# Font Awesome 6 icon names (folium loads FA 6.2, which has helmet-safety).
NODE_STYLES = {
    "Supplier": {"color": STEEL_BLUE, "icon": "industry"},
    "Branch": {"color": BRANCH_GREEN, "icon": "store"},
    "Depot": {"color": DEPOT_ORANGE, "icon": "warehouse"},
    "Project site": {"color": PROJECT_RED, "icon": "helmet-safety"},
}
DEFAULT_NODE_STYLE = {"color": "#555555", "icon": "circle"}


def node_style(node_type):
    """Colour and icon for a node type; unknown types get a grey dot."""
    return NODE_STYLES.get(node_type, DEFAULT_NODE_STYLE)


# --------------------------------------------------------------
# SECTION: Line styles (SPEC §8, D-036)
# --------------------------------------------------------------
CORRIDOR_STYLES = {
    "all": {"color": CORRIDOR_GREY, "weight": 3, "opacity": 0.9},
    "dimmed": {"color": CORRIDOR_GREY, "weight": 2, "opacity": 0.45},
    "mst": {"color": STEEL_BLUE, "weight": 6, "opacity": 0.9},
    "kruskal_current_ok": {"color": SAFETY_ORANGE, "weight": 8, "opacity": 1.0},
    "kruskal_current_rejected": {"color": REJECTED_RED, "weight": 6, "opacity": 1.0,
                                 "dash_array": "8 8"},
}

ROUTE_STYLES = {
    "route": {"color": SAFETY_ORANGE, "weight": 7, "opacity": 0.95},
    "contracted": {"color": STEEL_BLUE, "weight": 5, "opacity": 0.9, "dash_array": "10 8"},
}


def corridor_style(style):
    """Style dict for add_corridors; raises ValueError for an unknown name."""
    if style not in CORRIDOR_STYLES:
        raise ValueError(f"unknown corridor style: {style}")
    return CORRIDOR_STYLES[style]


def route_style(style):
    if style not in ROUTE_STYLES:
        raise ValueError(f"unknown route style: {style}")
    return ROUTE_STYLES[style]


# --------------------------------------------------------------
# SECTION: Legend HTML (drawn on the map)
# --------------------------------------------------------------
def _legend_dot(color, label):
    return (f'<div><span style="display:inline-block;width:12px;height:12px;'
            f'border-radius:50%;background:{color};margin-right:6px;"></span>{label}</div>')


def _legend_line(color, label, dashed=False):
    border = "dashed" if dashed else "solid"
    return (f'<div><span style="display:inline-block;width:22px;height:0;'
            f'border-top:4px {border} {color};margin-right:6px;vertical-align:middle;">'
            f'</span>{label}</div>')


def legend_html():
    """Fixed box in the map's bottom-left corner explaining colours."""
    rows = [_legend_dot(node_style(node_type)["color"], node_type) for node_type in NODE_TYPES]
    rows += [
        _legend_line(CORRIDOR_GREY, "Corridor"),
        _legend_line(STEEL_BLUE, "Contracted (MST)"),
        _legend_line(SAFETY_ORANGE, "Cheapest route"),
        _legend_line(STEEL_BLUE, "Contracted-only route", dashed=True),
    ]
    return ('<div style="position:fixed;bottom:24px;left:24px;z-index:9999;'
            f'background:white;border:1px solid {CORRIDOR_GREY};border-radius:6px;'
            f'padding:8px 10px;font-size:12px;color:{TEXT_COLOR};'
            'box-shadow:0 1px 4px rgba(0,0,0,0.2);">'
            f'<b style="color:{STEEL_BLUE};">Legend</b>' + "".join(rows) + "</div>")


# --------------------------------------------------------------
# SECTION: Page header and footer HTML
# --------------------------------------------------------------
def header_html():
    """Text-only logo: name in steel blue, orange accent bar, subtitle."""
    return (f'<div style="border-left:6px solid {SAFETY_ORANGE};padding:4px 0 4px 14px;'
            f'margin-bottom:8px;background:{LIGHT_STEEL};border-radius:4px;">'
            f'<div style="font-size:30px;font-weight:700;color:{STEEL_BLUE};'
            f'line-height:1.2;">{APP_NAME}</div>'
            f'<div style="font-size:15px;color:{TEXT_COLOR};">{APP_SUBTITLE}</div></div>')


def footer_html():
    return (f'<div style="margin-top:28px;padding-top:8px;border-top:1px solid {LIGHT_STEEL};'
            f'font-size:12px;color:{CORRIDOR_GREY};text-align:center;">'
            f'{APP_NAME} · {FOOTER_TEXT}</div>')
