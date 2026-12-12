# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        ui/theme.py
# Description: ProVision 2.0 look (D-040): green workspace palette,
#              node/line styles, global CSS, top bar, stat strip,
#              legend, popups, stacked cost bar and bucket chart HTML.
#              Palette and HTML builders are pure; only the render_*
#              and inject_* functions import Streamlit (lazily, so
#              main.py and the tests can use the rest without it).
# Group members: Feevol Into
# ==============================================================
"""Look and feel of the dashboard: colours, styles, CSS and HTML snippets
(UI layer).

Used by every ui/ module and streamlit_app.py. Most of this file is pure:
constants and functions that return strings of HTML or CSS, so they can be
unit-tested without a browser (tests/test_ui_logic.py). Only the render_*
and inject_* functions at the bottom call Streamlit, and they import it
inside the function so the pure part stays importable without it.

Key idea: Streamlit draws our own HTML through st.markdown(...,
unsafe_allow_html=True). Markdown ends an HTML block at the first blank
line and prints the rest as text, so every builder here produces HTML
with no blank lines (single_block_html removes any). No data is computed
here; the numbers shown come from the core.
"""


# --------------------------------------------------------------
# SECTION: Branding and palette (SPEC §8, prompt §3.3)
# --------------------------------------------------------------
# App name texts and the green "workspace" colour palette. Every colour in
# the app comes from these constants, so the 2D map, 3D map and legend
# always agree.
APP_NAME = "ProVision 2.0"
APP_SUBTITLE_TOP = "Mindanao Construction Supply"
APP_SUBTITLE_BOTTOM = "Network Mapping System"
APP_SUBTITLE = f"{APP_SUBTITLE_TOP} {APP_SUBTITLE_BOTTOM}"
FOOTER_TEXT = "CMSC 122 · Feevol Into"
BRAND_GLYPH = "⬢"

# Page surfaces and text.
BG = "#F4F6F1"
PANEL = "#E3EAE0"
CARD = "#F7F9F5"
BORDER = "#D6DDD2"
WHITE = "#FFFFFF"
INK = "#1E3326"
TEXT = "#2B3A30"
MUTED = "#5F6E63"
PRIMARY = "#2F5D46"
ACCENT = "#C8742F"

# One colour per node type, plus plain corridors.
SUPPLIER_COLOR = "#1F4D36"
BRANCH_COLOR = "#5E8C6A"
DEPOT_COLOR = "#A98A3C"
PROJECT_COLOR = "#B5523B"
CORRIDOR_COLOR = "#A9B5AA"
REJECTED_COLOR = PROJECT_COLOR          # dashed terracotta (rejected Kruskal step)

# Cost breakdown bar colours (fuel, crew, maintenance, tolls & fees; SPEC §6.4).
FUEL_COLOR = PRIMARY
CREW_COLOR = BRANCH_COLOR
MAINTENANCE_COLOR = PROJECT_COLOR
TOLLS_COLOR = DEPOT_COLOR

# Order in which node types are listed in the legend.
NODE_TYPES = ["Supplier", "Branch", "Depot", "Project site"]


# --------------------------------------------------------------
# SECTION: Node and line styles (INTERFACES §11 map styles)
# --------------------------------------------------------------
# Marker colour/icon per node type and line styles per corridor role,
# looked up by name so a typo raises an error instead of drawing grey.
# Font Awesome 6 names (folium loads FA 6, which has helmet-safety).
NODE_STYLES = {
    "Supplier": {"color": SUPPLIER_COLOR, "icon": "industry", "hint": "Set as supplier (①)"},
    "Branch": {"color": BRANCH_COLOR, "icon": "store", "hint": "Set as destination (③)"},
    "Depot": {"color": DEPOT_COLOR, "icon": "warehouse", "hint": "Set as via depot (②)"},
    "Project site": {"color": PROJECT_COLOR, "icon": "helmet-safety",
                     "hint": "Set as destination (③)"},
}
DEFAULT_NODE_STYLE = {"color": MUTED, "icon": "circle", "hint": ""}


def node_style(node_type):
    """Colour, icon and click hint for a node type; unknown types get a grey dot."""
    return NODE_STYLES.get(node_type, DEFAULT_NODE_STYLE)


# Corridor lines: plain, dimmed (under a route), MST, and the Kruskal step
# being shown (added = orange, rejected = dashed terracotta).
CORRIDOR_STYLES = {
    "all": {"color": CORRIDOR_COLOR, "weight": 3, "opacity": 0.95},
    "dimmed": {"color": CORRIDOR_COLOR, "weight": 2, "opacity": 0.4},
    "mst": {"color": PRIMARY, "weight": 5, "opacity": 0.95},
    "kruskal_current_ok": {"color": ACCENT, "weight": 8, "opacity": 1.0},
    "kruskal_current_rejected": {"color": REJECTED_COLOR, "weight": 6, "opacity": 1.0,
                                 "dash_array": "8 8"},
}

# The planned route (orange) and the contracted-only route (dashed dark).
ROUTE_STYLES = {
    "route": {"color": ACCENT, "weight": 7, "opacity": 0.95},
    "contracted": {"color": INK, "weight": 4, "opacity": 0.85, "dash_array": "10 8"},
}


# 3D map colours (D-057, D-059), used only by the 3D view. They reach
# ui/map3d.js inside the payload, so no colour is written there.
LAND_COLOR = "#DDE6D6"                  # pale sage land
LAND_EDGE_COLOR = "#A7B8A3"             # subtle coast line
SEA_COLOR = "#D3E3E4"                   # soft water
ROUTE_PULSE_COLOR = "#FFFFFF"           # light that runs along the route
BUILDING_COLOR = "#F6F3E6"              # soft cream blocks
ROAD_MAJOR_COLOR = "#FFFDF6"            # streets: paler than every corridor
ROAD_MINOR_COLOR = "#F6F7F0"
CONTRACTED_HALO_COLOR = "#8DB59C"       # ribbon = halo + body + core
CONTRACTED_CORE_COLOR = "#CFE6D6"
ROUTE_HALO_COLOR = "#F2B27A"
ROUTE_CORE_COLOR = "#FFE3C2"

MAP3D_COLORS = {
    "land": LAND_COLOR, "land_edge": LAND_EDGE_COLOR, "sea": SEA_COLOR,
    "corridor": CORRIDOR_COLOR, "contracted": PRIMARY, "route": ACCENT,
    "route_pulse": ROUTE_PULSE_COLOR, "contracted_route": INK, "card": WHITE,
    "border": BORDER, "ink": INK, "text": TEXT, "muted": MUTED,
    "road_major": ROAD_MAJOR_COLOR, "road_minor": ROAD_MINOR_COLOR, "building": BUILDING_COLOR,
    "map_label": MUTED,
    "contracted_halo": CONTRACTED_HALO_COLOR, "contracted_core": CONTRACTED_CORE_COLOR,
    "route_halo": ROUTE_HALO_COLOR, "route_core": ROUTE_CORE_COLOR,
}


def corridor_style(style):
    """Style dict for corridors; raises ValueError for an unknown name."""
    if style not in CORRIDOR_STYLES:
        raise ValueError(f"unknown corridor style: {style}")
    return CORRIDOR_STYLES[style]


def route_style(style):
    """Style dict for a route line ("route" or "contracted"); raises
    ValueError for an unknown name."""
    if style not in ROUTE_STYLES:
        raise ValueError(f"unknown route style: {style}")
    return ROUTE_STYLES[style]


# --------------------------------------------------------------
# SECTION: Global CSS (fonts, cards, inputs, laptop fit)
# --------------------------------------------------------------
# One stylesheet for the whole page. Streamlit elements are targeted by
# their data-testid attributes, and our own keyed containers by the
# ".st-key-<key>" class Streamlit adds to them.
# Web fonts are fetched by the browser via @import; Python makes no call.
FONT_LINK = ("https://fonts.googleapis.com/css2?family=Inter+Tight:wght@600;700"
             "&family=Source+Sans+3:wght@400;600;700&display=swap")


def global_css():
    """One <style> block, no blank lines (a blank line would end a markdown
    HTML block and print the rest as text). Injected with st.html."""
    css = f"""
/* Fonts and page colours */
@import url("{FONT_LINK}");
html, body, [class*="css"], .stApp, .stMarkdown, input, textarea, button, select {{
  font-family: "Source Sans 3", "Source Sans Pro", system-ui, sans-serif;
}}
.stApp {{ background: {BG}; color: {TEXT}; }}
h1, h2, h3, h4, .pv-heading {{
  font-family: "Inter Tight", "Source Sans 3", sans-serif; font-weight: 700;
  letter-spacing: -0.02em; color: {INK};
}}
/* One page: no sidebar, no page nav, slim header */
[data-testid="stSidebar"], [data-testid="stSidebarNav"], [data-testid="stSidebarCollapsedControl"],
[data-testid="collapsedControl"] {{ display: none !important; }}
/* Header: transparent and click-through, because it overlaps the top bar; its own
   toolbar buttons (menu, Community Cloud "Manage app") stay clickable */
header[data-testid="stHeader"] {{ background: transparent; pointer-events: none; }}
header[data-testid="stHeader"] * {{ pointer-events: auto; }}
/* Top bar starts below the 60 px header on every host; content width capped */
.block-container {{ padding-top: 3.8rem; padding-bottom: 1.5rem; max-width: 1480px; }}

/* Cards and panels: bordered containers, expanders and st.metric tiles */
.pv-card {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 14px; padding: 14px 18px; }}
[data-testid="stVerticalBlockBorderWrapper"], [data-testid="stExpander"] details {{
  border-color: {BORDER} !important; border-radius: 14px !important; background: {CARD};
}}
[data-testid="stMetric"] {{ background: {WHITE}; border: 1px solid {BORDER}; border-radius: 14px;
  padding: 10px 14px; box-shadow: none; }}
[data-testid="stMetricValue"] {{ font-family: "Inter Tight", sans-serif; font-weight: 700;
  letter-spacing: -0.02em; color: {INK}; font-size: 1.55rem; }}
[data-testid="stMetricLabel"] {{ color: {MUTED}; }}

/* Inputs: white, 10px radius, about 44px tall */
[data-baseweb="input"], [data-baseweb="select"] > div, [data-baseweb="base-input"] {{
  background: {WHITE} !important; border-radius: 10px !important; min-height: 44px;
}}
[data-baseweb="input"] input {{ background: {WHITE} !important; }}

/* Buttons: secondary white with border, primary green and large */
.stButton > button, .stDownloadButton > button {{ border-radius: 10px; min-height: 44px;
  border: 1px solid {BORDER}; background: {WHITE}; color: {TEXT}; font-weight: 600; }}
.stButton > button[kind="primary"] {{ background: {PRIMARY}; border-color: {PRIMARY}; color: {WHITE};
  font-size: 1.05rem; min-height: 48px; }}
.stButton > button[kind="primary"]:hover {{ background: {INK}; border-color: {INK}; }}

/* Section labels */
.pv-label {{ font-size: 13px; font-weight: 700; letter-spacing: 0.18em; text-transform: uppercase;
  color: {MUTED}; margin: 6px 0 6px 0; }}
.pv-muted {{ color: {MUTED}; font-size: 0.92rem; }}
.pv-arrow {{ color: {MUTED}; font-size: 1.8rem; text-align: center; padding-top: 2.6rem; }}

/* Top bar and stat strip */
.pv-brand {{ display: flex; align-items: center; gap: 12px; }}
.pv-brand-name {{ font-family: "Inter Tight", sans-serif; font-weight: 700; letter-spacing: -0.02em;
  font-size: 1.6rem; color: {INK}; line-height: 1.1; white-space: nowrap; }}
.pv-brand-name .pv-glyph, .pv-brand-name .pv-version {{ color: {PRIMARY}; }}
.pv-brand-sub {{ font-size: 0.82rem; color: {MUTED}; line-height: 1.2; }}
.pv-strip {{ display: flex; flex-wrap: wrap; background: {PANEL}; border: 1px solid {BORDER};
  border-radius: 14px; padding: 8px 6px; margin: 4px 0 12px 0; }}
.pv-strip-item {{ padding: 2px 16px; border-right: 1px solid {BORDER}; color: {TEXT}; font-size: 0.95rem; }}
.pv-strip-item:last-child {{ border-right: none; }}
.pv-strip-item b {{ color: {INK}; }}

/* Map card */
.st-key-main_map_card, .st-key-kruskal_map_card {{ border: 1px solid {BORDER}; border-radius: 14px;
  overflow: hidden; background: {WHITE}; }}
.st-key-main_map_card iframe, .st-key-kruskal_map_card iframe {{ border-radius: 14px; }}
/* The 3D drawing library is code only: it must not take any space */
.st-key-map3d_library {{ display: none; }}

/* Results */
.pv-callout {{ background: {PANEL}; border-left: 5px solid {ACCENT}; border-radius: 10px;
  padding: 12px 16px; color: {TEXT}; }}
.pv-empty {{ background: {CARD}; border: 1px dashed {BORDER}; border-radius: 14px; padding: 26px;
  text-align: center; color: {MUTED}; font-size: 1.02rem; }}
.pv-bar {{ display: flex; height: 26px; border-radius: 8px; overflow: hidden; border: 1px solid {BORDER}; }}
.pv-bar-legend {{ display: flex; flex-wrap: wrap; gap: 18px; margin-top: 8px; font-size: 0.92rem; }}
.pv-swatch {{ display: inline-block; width: 12px; height: 12px; border-radius: 3px; margin-right: 6px;
  vertical-align: -1px; }}
.pv-footer {{ margin-top: 28px; padding-top: 10px; border-top: 1px solid {BORDER}; font-size: 12px;
  color: {MUTED}; text-align: center; }}

/* Rate tables: Streamlit tabs drawn as pill tabs (D-050; react-aria tabs in 1.68).
   The underline and its moving highlight are hidden; the selected pill is green */
.st-key-rate_tables [role="tablist"] {{ gap: 8px; flex-wrap: wrap; height: auto;
  border-bottom: none !important; box-shadow: none !important; padding-bottom: 4px; }}
.st-key-rate_tables [role="tablist"]::before, .st-key-rate_tables [role="tablist"]::after {{
  display: none !important; }}
.st-key-rate_tables [role="tab"] {{ border: 1px solid {BORDER}; border-radius: 999px;
  background: {WHITE}; padding: 3px 16px; height: auto; color: {TEXT}; margin: 0; }}
.st-key-rate_tables [role="tab"] > div:not([data-testid]) {{ display: none; }}
.st-key-rate_tables [role="tab"][aria-selected="true"] {{ background: {PRIMARY};
  border-color: {PRIMARY}; color: {WHITE}; }}
.st-key-rate_tables [role="tab"][aria-selected="true"] p {{ color: {WHITE}; font-weight: 600; }}
/* Small tags ("estimate", "Recommended") and the Maintenance bar chart */
.pv-tag {{ display: inline-block; border-radius: 999px; padding: 1px 9px; font-size: 11px;
  font-weight: 700; letter-spacing: 0.04em; vertical-align: 1px; }}
.pv-tag-muted {{ background: {PANEL}; color: {MUTED}; }}
.pv-tag-accent {{ background: {ACCENT}; color: {WHITE}; }}
.pv-hbar {{ display: flex; align-items: center; gap: 10px; margin: 4px 0; font-size: 0.92rem; }}
.pv-hbar-name {{ width: 92px; color: {TEXT}; }}
.pv-hbar-track {{ flex: 1; background: {PANEL}; border-radius: 6px; height: 16px; overflow: hidden; }}
.pv-hbar-fill {{ height: 16px; background: {MAINTENANCE_COLOR}; border-radius: 6px; }}
.pv-hbar-value {{ width: 90px; text-align: right; color: {INK}; font-weight: 600; }}
.pv-rec-head {{ color: {MUTED}; font-size: 0.85rem; font-weight: 700; }}

/* Laptop fit (1366x768): plan cards two per row, arrows hidden, shorter map (2D
   iframe and 3D map both forced to 460 px), layer buttons allowed to wrap */
@media (max-width: 1200px) {{
  .st-key-plan_cards [data-testid="stHorizontalBlock"] {{ flex-wrap: wrap; row-gap: 0.6rem; }}
  .st-key-plan_cards [data-testid="stColumn"] {{ flex: 1 1 calc(50% - 1rem) !important;
    min-width: calc(50% - 1rem) !important; }}
  .st-key-plan_cards .pv-arrow {{ display: none; }}
  .st-key-plan_cards [data-testid="stColumn"]:has(.pv-arrow) {{ display: none; }}
  .st-key-main_map_card iframe {{ height: 460px !important; }}
  .st-key-main_map_card [data-testid="stCustomComponentV1"] {{ height: 460px !important; }}
  .st-key-map_layer [data-testid="stButtonGroup"] > div {{ flex-wrap: wrap; row-gap: 4px; }}
  .st-key-map_layer button {{ padding-left: 8px; padding-right: 8px; font-size: 0.88rem; }}
  .st-key-main_map_card .st-key-main_map_3d {{ flex: 0 0 460px !important; height: 460px !important; }}
}}
"""
    # Remove blank lines (see the docstring) before wrapping in <style>.
    lines = [line for line in css.splitlines() if line.strip()]
    return "<style>\n" + "\n".join(lines) + "\n</style>"


# --------------------------------------------------------------
# SECTION: CSS of the 3D map (lives inside the component, D-057)
# --------------------------------------------------------------
# The 3D component has its own closed-off page part (a shadow root), so the
# global CSS above does not reach it and this CSS does not leak out.
def map3d_css():
    """Styles for the boxes in ui/map3d.py MAP_HTML: city labels, counter,
    buttons, hover card and credit in the same white-card look as the page."""
    return f"""
:host {{ display: block; width: 100%; height: 100%; }}
.map3d {{ position: absolute; inset: 0; overflow: hidden; color: {TEXT}; background: {SEA_COLOR};
  font: 400 13px/1.35 "Source Sans 3", "Source Sans Pro", system-ui, sans-serif; }}
.map3d [hidden] {{ display: none; }}
/* ".map3d .stage" so it wins over the MapLibre style sheet */
.map3d .stage {{ position: absolute; inset: 0; isolation: isolate; }}
.stage canvas:focus-visible {{ outline: 3px solid {PRIMARY}; outline-offset: -3px; }}
.icons {{ display: none; }}

/* Far-away houses fade into a light haze */
.haze {{ position: absolute; inset: 0 0 auto 0; height: 34%; pointer-events: none;
  background: linear-gradient(rgba(221, 230, 214, 0.85), rgba(221, 230, 214, 0.35) 45%, rgba(221, 230, 214, 0)); }}

/* Hubs: each .hub is moved to its spot on the ground; --tall and --half are the
   height and half the width of what stands there */
.lights, .hubs, .hub, .label, .ring, .tip {{ position: absolute; left: 0; top: 0; }}
.lights {{ pointer-events: none; }}
.hubs {{ font-family: "Source Sans 3", "Source Sans Pro", system-ui, sans-serif; }}
.hub, .ring, .tip {{ width: 0; height: 0; }}
.hub {{ cursor: pointer; transition: opacity 0.35s; }}
.hub.faded {{ opacity: 0.5; }}
.column {{ position: absolute; left: -5px; bottom: -3px; width: 10px; height: calc(var(--tall) + 3px);
  border-radius: 5px / 3px; box-shadow: 0 0 0 1.2px rgba(255, 255, 255, 0.85);
  background: linear-gradient(90deg, rgba(255, 255, 255, 0.34), rgba(255, 255, 255, 0.05) 45%,
  rgba(0, 0, 0, 0.26)), var(--hub); }}
.column-shadow {{ position: absolute; left: -4px; top: -6px; width: calc(var(--tall) * 0.8 + 14px); height: 10px;
  transform: rotate(-16deg); transform-origin: 4px 5px; border-radius: 6px;
  background: linear-gradient(90deg, rgba(30, 51, 38, 0.34), rgba(30, 51, 38, 0)); filter: blur(1.5px); }}
/* A hub drawn as a 3D model: the column goes away, a clear area catches the pointer */
.model-area, .as-model .column, .as-model .column-shadow {{ display: none; }}
.as-model .model-area {{ display: block; position: absolute; left: calc(var(--half) * -1); bottom: -4px;
  width: calc(var(--half) * 2); height: var(--tall); }}
.badge {{ position: absolute; left: -12px; bottom: calc(var(--tall) - 3px); width: 24px; height: 24px;
  box-sizing: border-box; border: 2px solid {WHITE}; border-radius: 50%; background: var(--hub);
  box-shadow: 0 1px 4px rgba(30, 51, 38, 0.4); display: grid; place-items: center;
  transition: transform 0.15s; }}
.badge svg {{ width: 13px; height: 13px; fill: {WHITE}; }}
.hub:hover .badge {{ transform: scale(1.18); }}
.ring::before {{ content: ""; position: absolute; --wide: max(21px, var(--half) * 1.7); left: calc(var(--wide) * -1);
  top: calc(var(--wide) * -1); width: calc(var(--wide) * 2); height: calc(var(--wide) * 2);
  box-sizing: border-box; border-radius: 50%; }}
.ring.via::before {{ border: 3.5px solid {ACCENT}; }}
.ring.chosen::before {{ border: 3.5px solid {INK}; }}
.tip::before {{ content: ""; position: absolute; left: -8px; top: -8px; width: 16px; height: 16px;
  box-sizing: border-box; border: 4px solid {ACCENT}; border-radius: 50%; background: {WHITE};
  box-shadow: 0 0 0 5px rgba(200, 116, 47, 0.25); }}
.label {{ z-index: 6000; white-space: nowrap; font-size: 13px; font-weight: 700; color: {INK};
  cursor: pointer; transition: opacity 0.35s;
  text-shadow: 0 0 3px {WHITE}, 0 0 3px {WHITE}, 0 0 4px {WHITE}, 0 1px 2px {WHITE}, 0 -1px 2px {WHITE}; }}
.label.on-route {{ font-size: 14.5px; }}
.label.faded {{ opacity: 0.75; font-weight: 400; color: {TEXT}; }}
.label.no-room {{ opacity: 0; pointer-events: none; }}

.credit {{ position: absolute; right: 8px; bottom: 6px; padding: 1px 7px; border-radius: 8px; font-size: 11px;
  color: {MUTED}; background: rgba(255, 255, 255, 0.78); }}
.credit a {{ color: inherit; text-decoration: none; }}
.credit a:hover, .credit a:focus-visible {{ text-decoration: underline; }}

.counter, .hover-card, .buttons button {{ background: {WHITE}; border: 1px solid {BORDER};
  border-radius: 10px; box-shadow: 0 2px 8px rgba(30, 51, 38, 0.10); }}
.counter {{ position: absolute; left: 14px; top: 14px; padding: 10px 14px; max-width: 250px; }}
.counter-title {{ font-weight: 600; color: {TEXT}; }}
.counter-value {{ font: 700 25px/1.15 "Inter Tight", "Source Sans 3", sans-serif;
  letter-spacing: -0.02em; color: {INK}; font-variant-numeric: tabular-nums; }}
.counter-note {{ color: {MUTED}; font-size: 12px; }}
.counter-stops {{ margin-top: 6px; padding-top: 6px; border-top: 1px solid {BORDER}; font-size: 12.5px; }}
.counter-stops span {{ white-space: nowrap; color: {MUTED}; transition: color 0.3s; }}
.counter-stops .reached {{ color: {INK}; font-weight: 600; }}

.buttons {{ position: absolute; right: 14px; top: 14px; display: flex; gap: 6px; }}
.buttons button {{ min-height: 36px; padding: 0 12px; font: inherit; font-weight: 600;
  color: {TEXT}; cursor: pointer; }}
.buttons button:hover {{ border-color: {PRIMARY}; color: {PRIMARY}; }}
.buttons button:focus-visible {{ outline: 3px solid {PRIMARY}; outline-offset: 2px; }}
.buttons button[aria-pressed="true"] {{ background: {PRIMARY}; border-color: {PRIMARY}; color: {WHITE}; }}

.hover-card {{ position: absolute; left: 0; top: 0; padding: 7px 11px; max-width: 280px;
  pointer-events: none; }}
.hover-title {{ font-weight: 700; color: {INK}; }}
.hover-line2 {{ color: {MUTED}; }}

.message {{ position: absolute; inset: 0; display: flex; align-items: center;
  justify-content: center; padding: 24px; text-align: center; font-size: 15px; color: {MUTED}; }}
.spoken {{ position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }}

@media (max-width: 640px) {{
  .buttons {{ top: auto; bottom: 30px; right: 10px; }}
  .counter {{ left: 10px; top: 10px; padding: 8px 10px; max-width: 170px; }}
  .counter-value {{ font-size: 20px; }}
}}
"""


# --------------------------------------------------------------
# SECTION: Pure HTML builders
# --------------------------------------------------------------
# Each function returns one HTML string (no Streamlit), so tests can check
# the text. Values are passed in already formatted by ui/formatters.py.
def brand_html():
    """The "⬢ ProVision 2.0" logo with the two-line subtitle."""
    return (f'<div class="pv-brand"><div class="pv-brand-name">'
            f'<span class="pv-glyph">{BRAND_GLYPH}</span> ProVision '
            f'<span class="pv-version">2.0</span></div>'
            f'<div class="pv-brand-sub">{APP_SUBTITLE_TOP}<br>{APP_SUBTITLE_BOTTOM}</div></div>')


def section_label_html(text):
    """Small upper-case label above a section, e.g. "PLAN A DELIVERY"."""
    return f'<div class="pv-label">{text}</div>'


def stat_strip_html(items):
    """items: list of (bold value, rest of the text)."""
    cells = [f'<div class="pv-strip-item"><b>{value}</b> {rest}</div>' for value, rest in items]
    return '<div class="pv-strip">' + "".join(cells) + "</div>"


def empty_state_html():
    """Dashed box shown in the results area before the first plan."""
    return ('<div class="pv-empty">Choose a supplier and a destination, '
            'then press <b>Generate plan</b>.</div>')


def callout_html(text):
    """Highlighted note with an orange left border (route comparison text)."""
    return f'<div class="pv-callout">{text}</div>'


def stacked_bar_html(segments):
    """segments: list of (label, amount text, value, colour). One bar whose
    widths are each value's share of the total, plus a legend with amounts."""
    total = sum(value for _label, _amount, value, _color in segments)
    parts, legend = [], []
    for label, amount, value, color in segments:
        share = (value / total * 100) if total > 0 else 0
        parts.append(f'<div title="{label}: {amount}" '
                     f'style="width:{share:.2f}%;background:{color};"></div>')
        legend.append(f'<span><span class="pv-swatch" style="background:{color};"></span>'
                      f'{label} <b>{amount}</b> <span class="pv-muted">({share:.0f}%)</span></span>')
    return ('<div class="pv-bar">' + "".join(parts) + '</div><div class="pv-bar-legend">'
            + "".join(legend) + "</div>")


def tag_html(text, tone="muted"):
    """Small rounded tag: tone 'muted' (grey 'estimate') or 'accent' ('Recommended')."""
    return f'<span class="pv-tag pv-tag-{tone}">{text}</span>'


def hbar_chart_html(items, unit_text=""):
    """Horizontal bars: items = list of (label, value, value text). Widths are
    each value's share of the largest one (Maintenance tab)."""
    largest = max([value for _label, value, _text in items] + [0])
    rows = []
    for label, value, text in items:
        share = (value / largest * 100) if largest > 0 else 0
        rows.append(f'<div class="pv-hbar"><span class="pv-hbar-name">{label}</span>'
                    f'<span class="pv-hbar-track"><span class="pv-hbar-fill" '
                    f'style="display:block;width:{share:.1f}%;"></span></span>'
                    f'<span class="pv-hbar-value">{text}{unit_text}</span></div>')
    return "<div>" + "".join(rows) + "</div>"


def pill_html(text):
    """Small rounded label for one material in a marker popup."""
    return (f'<span style="display:inline-block;background:{PANEL};color:{INK};border-radius:999px;'
            f'padding:1px 8px;margin:2px 3px 0 0;font-size:11px;">{text}</span>')


def popup_html(name, node_type, city, province, materials, capacity_text):
    """Marker popup, filled from the hash-table lookup of the hub (D-044)."""
    style = node_style(node_type)
    pills = "".join(pill_html(material) for material in materials)
    return (f'<div style="font-family:Source Sans 3,sans-serif;color:{TEXT};min-width:190px;">'
            f'<div style="font-weight:700;font-size:14px;color:{INK};">{name}</div>'
            f'<div style="color:{style["color"]};font-weight:600;">{node_type}</div>'
            f'<div style="color:{MUTED};">{city}, {province}</div>'
            f'<div style="margin-top:4px;">{pills}</div>'
            f'<div style="margin-top:4px;">Capacity: <b>{capacity_text}</b></div>'
            f'<div style="margin-top:6px;color:{ACCENT};font-weight:600;">Click marker: '
            f'{style["hint"]}</div></div>')


def pin_html(node_type):
    """Round coloured pin with a Font Awesome icon (DivIcon body)."""
    style = node_style(node_type)
    return (f'<div style="width:28px;height:28px;border-radius:50%;background:{style["color"]};'
            f'border:2px solid {WHITE};box-shadow:0 1px 3px rgba(0,0,0,0.35);display:flex;'
            f'align-items:center;justify-content:center;color:{WHITE};font-size:13px;">'
            f'<i class="fa-solid fa-{style["icon"]}"></i></div>')


def _legend_dot(color, label):
    """Legend row: a coloured circle and a label (node types)."""
    return (f'<div><span style="display:inline-block;width:11px;height:11px;border-radius:50%;'
            f'background:{color};margin-right:6px;"></span>{label}</div>')


def _legend_line(color, label, dashed=False):
    """Legend row: a short solid or dashed line and a label (corridors)."""
    border = "dashed" if dashed else "solid"
    return (f'<div><span style="display:inline-block;width:22px;height:0;'
            f'border-top:4px {border} {color};margin-right:6px;vertical-align:middle;">'
            f'</span>{label}</div>')


def planning_truck_note_html(planning_truck):
    """'Planned for: 10-wheeler (fleet planning truck)' as a muted legend row (D-052)."""
    from ui.formatters import planning_caption
    return f'<div style="color:{MUTED};">{planning_caption(planning_truck)}</div>'


def legend_rows(layer="all", dashed_contracted=True, planning_truck=None):
    """Legend rows (node dots + line keys) for the layer shown. The 3D map
    draws the contracted-only route solid (dashed_contracted=False). On the
    contracted layer, planning_truck adds the 'Planned for: …' note."""
    rows = [_legend_dot(node_style(node_type)["color"], node_type) for node_type in NODE_TYPES]
    if layer == "contracted":
        rows += [_legend_line(PRIMARY, "Contracted corridor (MST)"),
                 _legend_line(CORRIDOR_COLOR, "Other corridor")]
        if planning_truck:
            rows.append(planning_truck_note_html(planning_truck))
    elif layer == "route":
        rows += [_legend_line(ACCENT, "Cheapest route"),
                 _legend_line(INK, "Contracted-only route", dashed=dashed_contracted),
                 _legend_line(CORRIDOR_COLOR, "Other corridor")]
    elif layer == "kruskal":
        rows += [_legend_line(PRIMARY, "Accepted so far"),
                 _legend_line(ACCENT, "Current: added"),
                 _legend_line(REJECTED_COLOR, "Current: rejected", dashed=True)]
    else:
        rows += [_legend_line(CORRIDOR_COLOR, "Road corridor")]
    return rows


def legend_html(layer="all", planning_truck=None):
    """Legend box in the map's bottom-left corner, rows for the layer shown."""
    rows = legend_rows(layer, planning_truck=planning_truck)
    return ('<div style="position:fixed;bottom:22px;left:14px;z-index:9999;'
            f'background:{WHITE};border:1px solid {BORDER};border-radius:12px;'
            f'padding:8px 12px;font-size:12px;color:{TEXT};font-family:Source Sans 3,sans-serif;'
            'box-shadow:0 1px 3px rgba(0,0,0,0.08);line-height:1.6;">'
            f'<b style="color:{INK};">Legend</b>' + "".join(rows) + "</div>")


# Extra lines shown only under the 3D map.
LEGEND_3D_NOTE = "Model size = stock capacity (tons)"
ROTATE_HINT = "Right-drag / Ctrl-drag to rotate · scroll to zoom"


def legend_3d_html(layer="all", planning_truck=None):
    """Legend strip under the 3D map (in the page, not inside the chart):
    the same rows as the 2D legend, the model-size note and the rotate hint.
    At rest the 3D map shows the contracted corridors in green on "All
    corridors" too, so that layer gets the contracted legend rows."""
    rows = legend_rows("contracted" if layer == "all" else layer, dashed_contracted=False,
                       planning_truck=planning_truck)
    rows.append(f'<div style="color:{MUTED};">{LEGEND_3D_NOTE}</div>')
    return ('<div class="pv-legend3d" style="display:flex;flex-wrap:wrap;gap:4px 16px;'
            f'align-items:center;background:{WHITE};border:1px solid {BORDER};'
            f'border-radius:12px;padding:6px 12px;margin-top:6px;font-size:12px;color:{TEXT};">'
            f'<b style="color:{INK};">Legend</b>' + "".join(rows)
            + f'<div style="margin-left:auto;color:{MUTED};">{ROTATE_HINT}</div></div>')


def bucket_chart_html(lengths, highlight_bucket=None, bar_px=18):
    """Vertical bar per bucket; chains longer than 1 (collisions) in ACCENT,
    the last-searched bucket outlined."""
    longest = max(lengths) if lengths else 1
    longest = max(longest, 1)
    bars = []
    for index in range(len(lengths)):
        length = lengths[index]
        color = ACCENT if length > 1 else (PRIMARY if length == 1 else BORDER)
        height = max(3, int(length / longest * 90))
        outline = f"outline:2px solid {INK};" if index == highlight_bucket else ""
        bars.append(f'<div title="bucket {index}: {length} key(s)" style="display:flex;'
                    f'flex-direction:column;justify-content:flex-end;align-items:center;'
                    f'width:{bar_px}px;"><div style="width:{bar_px - 4}px;height:{height}px;'
                    f'background:{color};border-radius:3px 3px 0 0;{outline}"></div>'
                    f'<div style="font-size:9px;color:{MUTED};">{index}</div></div>')
    return ('<div style="display:flex;gap:2px;align-items:flex-end;height:112px;overflow-x:auto;'
            f'padding:6px;background:{WHITE};border:1px solid {BORDER};border-radius:10px;">'
            + "".join(bars) + "</div>"
            + f'<div class="pv-bar-legend"><span><span class="pv-swatch" style="background:{PRIMARY};">'
            f'</span>1 key</span><span><span class="pv-swatch" style="background:{ACCENT};"></span>'
            f'collision (2+ keys)</span><span><span class="pv-swatch" style="background:{BORDER};">'
            f'</span>empty</span></div>')


def single_block_html(html):
    """Drop blank lines so markdown keeps the whole string as one HTML block."""
    return "\n".join(line for line in html.splitlines() if line.strip())


def footer_html():
    """The page footer: app name, course and group member."""
    return f'<div class="pv-footer">{APP_NAME} · {FOOTER_TEXT}</div>'


# --------------------------------------------------------------
# SECTION: Streamlit renderers (Streamlit imported here only)
# --------------------------------------------------------------
# Thin wrappers that put the HTML above on the page. Streamlit is imported
# inside each function, so importing ui.theme never needs Streamlit.
def inject_global_css():
    """st.html applies a style-only block without taking layout space and
    never runs it through the markdown parser (fix for CSS shown as text)."""
    import streamlit as st
    if hasattr(st, "html"):         # older Streamlit versions have no st.html
        st.html(global_css())
    else:
        st.markdown(global_css(), unsafe_allow_html=True)


def section_label(text):
    """Draw a section label (section_label_html) on the page."""
    import streamlit as st
    st.markdown(section_label_html(text), unsafe_allow_html=True)


def render_html(html):
    """Raw HTML via markdown; blank lines are stripped so the block stays HTML."""
    import streamlit as st
    st.markdown(single_block_html(html), unsafe_allow_html=True)


def render_table(rows):
    """st.dataframe of rows; peso/km columns are shown with the same text as
    the metric tiles (Styler keeps the numbers, so sorting stays numeric)."""
    import pandas as pd
    import streamlit as st
    from ui.formatters import column_formatters
    frame = pd.DataFrame(rows)
    formats = column_formatters(list(frame.columns))
    st.dataframe(frame.style.format(formats) if formats else frame, hide_index=True,
                 width="stretch")


def render_footer():
    """Draw the footer at the bottom of the page."""
    render_html(footer_html())


# Text shown in the empty hub search box.
SEARCH_PLACEHOLDER = "🔍 Find a hub — pick or type a name or city"


def render_top_bar():
    """Brand, hub search dropdown (hash table, D-044, SP13), layer selector
    and the 3D view toggle (SP14). The typed or picked name is resolved by
    state.run_search with network.find()."""
    import streamlit as st
    from ui import state
    from ui.logic import LAYERS, hub_types, layer_label, search_label, search_options

    network = state.get_base_network()
    types = hub_types(network)
    brand_column, search_column, layer_column = st.columns([2.9, 3.0, 4.1],
                                                           vertical_alignment="center")
    with brand_column:
        render_html(brand_html())
    with search_column:
        # accept_new_options lets the user type any text (e.g. a city); the
        # hash table then decides whether it matches a hub.
        st.selectbox("Find a hub", search_options(network), index=None, key=state.KEY_SEARCH,
                     placeholder=SEARCH_PLACEHOLDER, accept_new_options=True,
                     format_func=lambda name: search_label(name, types),
                     on_change=state.run_search, label_visibility="collapsed")
        result = st.session_state.get(state.KEY_SEARCH_RESULT)
        if result:
            st.caption(result[0])
    with layer_column:
        options = [key for key, _label in LAYERS]
        selector_column, toggle_column = st.columns([2.8, 1], vertical_alignment="center")
        with selector_column:
            if hasattr(st, "segmented_control"):   # newer Streamlit; radio otherwise
                st.segmented_control("Layers", options, key=state.KEY_LAYER,
                                     format_func=layer_label, selection_mode="single",
                                     label_visibility="collapsed")
            else:
                st.radio("Layers", options, key=state.KEY_LAYER, format_func=layer_label,
                         horizontal=True, label_visibility="collapsed")
        with toggle_column:
            st.toggle("3D view", key=state.KEY_3D)
