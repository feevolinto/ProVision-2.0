# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        ui/intro.py
# Description: Intro splash "Mindanao draws itself" (D-055): a pure
#              SVG + CSS overlay. The outline draws, the hubs pop in,
#              the corridors connect them, the contracted network (MST)
#              glows, the wordmark rises, then the overlay fades away
#              and the dashboard underneath is clickable. No JavaScript,
#              no iframe, no external requests. Hubs, corridors and the
#              MST all come from the Network and kruskal_mst.
#              Builders are pure; only cached_outline, render_* and
#              _replay import Streamlit.
# Group members: Feevol Into
# ==============================================================
"""The opening animation "Mindanao draws itself" (UI layer).

Called by streamlit_app.py once per browser session (render_intro) and
from the footer (render_replay_link). It builds one block of HTML: an SVG
picture of the network plus a CSS stylesheet, put on the page with
st.markdown.

Key idea: the whole animation is a CSS timeline. Every SVG element gets
an animation-delay, so the browser plays outline -> hubs -> corridors ->
MST glow -> wordmark -> fade-out by itself, with no JavaScript and no
waiting in Python; the dashboard is drawn underneath at the same time.
Lines "draw" by animating stroke-dashoffset from 1 to 0 on paths with
pathLength="1". The "Skip intro" label ticks a hidden checkbox, and the
CSS rule "#pv-skip:checked ~ .pv-intro" hides the overlay.

Data comes from the core: hub positions from the network's node records,
corridor shapes from network.shape_of, the glowing corridors from
kruskal_mst, and the island outline from data_loader.load_outline.
"""

import math

from src.data_loader import load_outline
from src.kruskal import kruskal_mst

# --------------------------------------------------------------
# SECTION: Constants
# --------------------------------------------------------------
# Session/URL switches, SVG canvas size, colours, texts and the timeline.
# Session-state flag (shown already?) and the URL switch (?intro=off).
INTRO_SHOWN_KEY = "intro_shown"
INTRO_QUERY_PARAM = "intro"
OUTLINE_PATH = "data/mindanao_outline.json"

# SVG canvas in its own units; corridor shapes are thinned to keep it small.
VIEW_WIDTH = 1000
VIEW_HEIGHT = 800
VIEW_PADDING = 40
MAX_CORRIDOR_POINTS = 40

# Dark green overlay colours (a darker version of the app palette).
BG_TOP = "#1E3326"
BG_BOTTOM = "#13241A"
OUTLINE_STROKE = "#A9C4AE"
OUTLINE_FILL = "rgba(169,196,174,0.06)"
CORRIDOR_STROKE = "#DDE7DA"
GLOW_STROKE = "#F2F7EF"
VERSION_COLOR = "#9FCBAE"
SUBTITLE_COLOR = "#B9D3BF"
HUB_COLORS = [
    ("Supplier", "#7FB08F"),
    ("Depot", "#D9B46A"),
    ("Branch", "#B9D3BF"),
    ("Project site", "#E08A6E"),
]                                   # also the pop-in order (suppliers first)
DEFAULT_HUB_COLOR = "#B9D3BF"

WORDMARK = "ProVision"
WORDMARK_GLYPH = "⬢"
WORDMARK_VERSION = "2.0"
SUBTITLE = "Mindanao Construction Supply Network Mapping System"

# Easing curve: fast start, slow finish, for every "draw" animation.
EASE_DRAW = "cubic-bezier(0.22, 1, 0.36, 1)"

# Timeline (seconds), docs/INTRO_ANIMATION_PROMPT.md §3.4
OUTLINE_DRAW = 1.6
OUTLINE_FILL_AT = 1.4
HUB_START = 1.3
HUB_STAGGER = 0.06
HUB_POP = 0.4
CORRIDOR_START = 2.2
CORRIDOR_SPREAD = 0.9               # last corridor starts at 2.2 + 0.9
CORRIDOR_DRAW = 0.7                 # so every line is drawn by 3.8 s
GLOW_AT = 3.4
GLOW_TIME = 0.5
DIM_AT = 3.6
DIM_TIME = 0.8
SUBTITLE_LAG = 0.25
FADE_AT = 4.9
FADE_TIME = 0.6
REDUCED_HOLD = 1.2
REDUCED_FADE = 0.4


# --------------------------------------------------------------
# SECTION: Projection (pure)
# --------------------------------------------------------------
# Turn (lat, lon) into (x, y) on the SVG canvas so the island fits.
def bounding_box(points):
    """(min_lat, min_lon, max_lat, max_lon) of (lat, lon) points."""
    lats = [p[0] for p in points]
    lons = [p[1] for p in points]
    return (min(lats), min(lons), max(lats), max(lons))


def project(lat, lon, bbox, width, height, padding):
    """Equirectangular projection into a width x height box (y down), x
    scaled by cos(mid-latitude); the bbox is centred and fits inside the
    padding on both axes."""
    min_lat, min_lon, max_lat, max_lon = bbox
    x_scale = math.cos(math.radians((min_lat + max_lat) / 2.0))
    span_x = max((max_lon - min_lon) * x_scale, 1e-9)
    span_y = max(max_lat - min_lat, 1e-9)
    scale = min((width - 2 * padding) / span_x, (height - 2 * padding) / span_y)
    offset_x = (width - span_x * scale) / 2.0
    offset_y = (height - span_y * scale) / 2.0
    x = offset_x + (lon - min_lon) * x_scale * scale
    y = offset_y + (max_lat - lat) * scale
    return (x, y)


# --------------------------------------------------------------
# SECTION: Geometry helpers (pure)
# --------------------------------------------------------------
# Small helpers on lists of points, used to build the SVG paths.
def thin_points(points, max_points):
    """Every k-th point, always keeping the first and the last."""
    if len(points) <= max_points:
        return list(points)
    step = (len(points) - 1) / (max_points - 1)
    return [points[round(i * step)] for i in range(max_points)]


def signed_area(xy_points):
    """Shoelace sum in screen coordinates (y down): > 0 means clockwise."""
    total = 0.0
    for i in range(len(xy_points)):
        x1, y1 = xy_points[i]
        x2, y2 = xy_points[(i + 1) % len(xy_points)]
        total += x1 * y2 - x2 * y1
    return total / 2.0


def path_data(xy_points, closed=False):
    """SVG path text "M x y L x y ..." through the points; " Z" closes
    the shape (used for the island outline)."""
    parts = [f"{x:.1f} {y:.1f}" for x, y in xy_points]
    return "M" + " L".join(parts) + (" Z" if closed else "")


# --------------------------------------------------------------
# SECTION: SVG builder (pure)
# --------------------------------------------------------------
# Build the <svg> element: outline, corridors, MST glow and hub dots, each
# with an animation-delay that places it on the timeline above.
def hub_color(node_type):
    """Intro colour for a node type (DEFAULT_HUB_COLOR if unknown)."""
    for name, color in HUB_COLORS:
        if name == node_type:
            return color
    return DEFAULT_HUB_COLOR


def hub_order(network):
    """Node indices in pop-in order: suppliers, depots, branches, project sites."""
    order = []
    for node_type, _ in HUB_COLORS:
        order += network.indices_of_type(node_type)
    order += [i for i in range(len(network.nodes)) if i not in order]
    return order


def _projector(network, outline_rings):
    """Return a function to_xy(lat, lon) -> (x, y) whose box fits every hub
    and every outline point on the canvas."""
    points = [(record.lat, record.lon) for record in network.nodes]
    for ring in outline_rings:
        points += [(lat, lon) for lat, lon in ring]
    bbox = bounding_box(points)

    def to_xy(lat, lon):
        """Project one point with the box computed above."""
        return project(lat, lon, bbox, VIEW_WIDTH, VIEW_HEIGHT, VIEW_PADDING)
    return to_xy


def _outline_paths(outline_rings, to_xy):
    """One closed <path> per outline ring (island and offshore pieces).
    Rings are turned clockwise so every piece draws the same way round."""
    paths = []
    for ring in outline_rings:
        xy = [to_xy(lat, lon) for lat, lon in ring]
        if len(xy) < 3:
            continue
        if signed_area(xy) < 0:
            xy.reverse()                       # draw clockwise on screen
        paths.append(f'<path class="pv-i-outline" pathLength="1" d="{path_data(xy, True)}"/>')
    return paths


def _hub_circles(network, to_xy):
    """One <circle> per hub, popping in one after another (HUB_STAGGER
    seconds apart) in hub_order."""
    circles = []
    for rank, index in enumerate(hub_order(network)):
        record = network.nodes[index]
        x, y = to_xy(record.lat, record.lon)
        delay = HUB_START + rank * HUB_STAGGER
        circles.append(f'<circle class="pv-i-hub" cx="{x:.1f}" cy="{y:.1f}" r="5" '
                       f'fill="{hub_color(record.node_type)}" '
                       f'style="animation-delay:{delay:.2f}s"/>')
    return circles


def _corridor_geometry(network, to_xy):
    """Per edge: (edge_id, xy points oriented away from the nearest supplier,
    distance of its start from the nearest supplier, in view units)."""
    suppliers = [to_xy(network.nodes[i].lat, network.nodes[i].lon)
                 for i in network.indices_of_type("Supplier")]

    def supplier_distance(point):
        """Straight distance (view units) from point to the nearest supplier."""
        if not suppliers:
            return 0.0
        return min(math.hypot(point[0] - sx, point[1] - sy) for sx, sy in suppliers)

    geometry = []
    for edge in network.graph.edge_list():
        shape = thin_points(network.shape_of(edge), MAX_CORRIDOR_POINTS)
        xy = [to_xy(lat, lon) for lat, lon in shape]
        start_gap = supplier_distance(xy[0])
        end_gap = supplier_distance(xy[-1])
        if end_gap < start_gap:
            xy.reverse()
            start_gap = end_gap
        geometry.append((edge.edge_id, xy, start_gap))
    return geometry


def _corridor_paths(geometry):
    """One <path> per corridor. Corridors nearer a supplier start earlier,
    so the network seems to grow outward from the suppliers."""
    far = max([gap for _, _, gap in geometry] + [1e-9])
    paths = []
    for _, xy, gap in sorted(geometry, key=lambda item: item[2]):
        delay = CORRIDOR_START + CORRIDOR_SPREAD * (gap / far)
        paths.append(f'<path class="pv-i-corridor" pathLength="1" d="{path_data(xy)}" '
                     f'style="animation-delay:{delay:.2f}s"/>')
    return paths


def _mst_paths(network, geometry):
    """Glow <path>s for the contracted corridors, chosen by kruskal_mst on
    the network's graph and matched by edge_id."""
    mst_ids = [edge.edge_id for edge in kruskal_mst(network.graph).edges]
    return [f'<path class="pv-i-mst" d="{path_data(xy)}"/>'
            for edge_id, xy, _ in geometry if edge_id in mst_ids]


def build_intro_svg(network, outline_rings):
    """The intro <svg>: outline rings (may be empty), corridors, MST glow and
    hubs, each with its own animation delay. One line, no blank lines."""
    to_xy = _projector(network, outline_rings)
    geometry = _corridor_geometry(network, to_xy)
    parts = [
        f'<svg class="pv-i-svg" viewBox="0 0 {VIEW_WIDTH} {VIEW_HEIGHT}" '
        f'preserveAspectRatio="xMidYMid meet" xmlns="http://www.w3.org/2000/svg" '
        f'role="img" aria-label="Map of Mindanao with {len(network.nodes)} hubs and '
        f'{len(geometry)} corridors">',
        '<defs><filter id="pv-i-glow" x="-200%" y="-200%" width="500%" height="500%">'
        '<feGaussianBlur stdDeviation="3" result="blur"/><feMerge><feMergeNode in="blur"/>'
        '<feMergeNode in="SourceGraphic"/></feMerge></filter></defs>',
        '<g class="pv-i-map">',
        '<g class="pv-i-outlines">', *_outline_paths(outline_rings, to_xy), '</g>',
        '<g class="pv-i-corridors">', *_corridor_paths(geometry), '</g>',
        '<g class="pv-i-msts">', *_mst_paths(network, geometry), '</g>',
        '<g class="pv-i-hubs" filter="url(#pv-i-glow)">', *_hub_circles(network, to_xy), '</g>',
        '</g></svg>',
    ]
    return "".join(parts)


# --------------------------------------------------------------
# SECTION: CSS (pure)
# --------------------------------------------------------------
# The stylesheet: overlay layout, one class per SVG element type, the
# @keyframes that animate them, and a short version for reduced motion.
def intro_css():
    """The <style> block: overlay look, timeline keyframes, reduced motion."""
    css = f"""
/* Overlay: fixed over the whole page, above Streamlit's own header; it fades
   out at FADE_AT and the fadeout keyframes turn off its clicks at the end */
.pv-i-root {{ position: fixed; inset: 0; z-index: 1000010; pointer-events: none; }}
.pv-i-skipbox {{ position: absolute; opacity: 0; width: 1px; height: 1px; pointer-events: none; }}
.pv-intro {{ position: fixed; inset: 0; z-index: 1000010; pointer-events: auto;
  display: flex; align-items: center; justify-content: center; overflow: hidden;
  background: radial-gradient(ellipse at 50% 45%, {BG_TOP} 0%, {BG_BOTTOM} 100%);
  animation: pv-i-fadeout {FADE_TIME}s ease-out {FADE_AT}s both; }}
#pv-skip:checked ~ .pv-intro {{ display: none; }}
/* Map: drawn at full brightness, then dimmed behind the wordmark */
.pv-i-svg {{ width: 78vw; height: 70vh; max-width: 78vw; max-height: 70vh; display: block;
  overflow: visible; }}
.pv-i-map {{ opacity: 0.4; transform: translateY(-4%); transform-box: view-box;
  animation: pv-i-dim {DIM_TIME}s {EASE_DRAW} {DIM_AT}s both; }}
/* Lines: stroke-dasharray 1 with pathLength 1 lets the offset "draw" each line */
.pv-i-outline {{ fill: {OUTLINE_FILL}; stroke: {OUTLINE_STROKE}; stroke-width: 1.4px;
  stroke-linejoin: round; stroke-dasharray: 1; stroke-dashoffset: 0;
  animation: pv-i-draw {OUTLINE_DRAW}s {EASE_DRAW} 0s both,
             pv-i-fill 0.5s ease-out {OUTLINE_FILL_AT}s both; }}
.pv-i-corridor {{ fill: none; stroke: {CORRIDOR_STROKE}; stroke-width: 0.8px; opacity: 0.55;
  stroke-linecap: round; stroke-linejoin: round; stroke-dasharray: 1; stroke-dashoffset: 0;
  animation: pv-i-draw {CORRIDOR_DRAW}s {EASE_DRAW} 0s both; }}
.pv-i-mst {{ fill: none; stroke: {GLOW_STROKE}; stroke-width: 1.5px; opacity: 0.35;
  stroke-linecap: round; stroke-linejoin: round;
  animation: pv-i-glow {GLOW_TIME}s ease-out {GLOW_AT}s both; }}
.pv-i-hub {{ transform-box: fill-box; transform-origin: center; opacity: 1; transform: scale(1);
  animation: pv-i-pop {HUB_POP}s {EASE_DRAW} 0s both; }}
/* Wordmark, subtitle and the Skip intro button */
.pv-i-brand {{ position: absolute; left: 0; right: 0; top: 50%; transform: translateY(-50%);
  text-align: center; pointer-events: none; }}
.pv-i-word {{ font-family: "Inter Tight", "Source Sans 3", system-ui, sans-serif;
  font-weight: 700; font-size: 64px; letter-spacing: -0.02em; color: #FFFFFF; line-height: 1.1;
  animation: pv-i-rise {DIM_TIME}s {EASE_DRAW} {DIM_AT}s both; }}
.pv-i-word .pv-i-ver {{ color: {VERSION_COLOR}; }}
.pv-i-sub {{ font-family: "Source Sans 3", "Source Sans Pro", system-ui, sans-serif;
  font-size: 20px; letter-spacing: 0.04em; color: {SUBTITLE_COLOR}; margin-top: 10px;
  animation: pv-i-rise {DIM_TIME}s {EASE_DRAW} {DIM_AT + SUBTITLE_LAG:.2f}s both; }}
.pv-i-skip {{ position: absolute; right: 22px; bottom: 18px; cursor: pointer;
  font-family: "Source Sans 3", system-ui, sans-serif; font-size: 13px; letter-spacing: 0.03em;
  color: {SUBTITLE_COLOR}; opacity: 0.75; padding: 6px 12px; border-radius: 999px;
  border: 1px solid rgba(185,211,191,0.35); user-select: none; }}
.pv-i-skip:hover {{ opacity: 1; border-color: {SUBTITLE_COLOR}; }}
/* Timeline steps; delays are set per element or per class above */
@keyframes pv-i-draw {{ from {{ stroke-dashoffset: 1; }} to {{ stroke-dashoffset: 0; }} }}
@keyframes pv-i-fill {{ from {{ fill-opacity: 0; }} to {{ fill-opacity: 1; }} }}
@keyframes pv-i-pop {{ 0% {{ transform: scale(0); opacity: 0; }}
  60% {{ transform: scale(1.25); opacity: 1; }} 100% {{ transform: scale(1); opacity: 1; }} }}
@keyframes pv-i-glow {{ 0% {{ opacity: 0; }} 50% {{ opacity: 0.9; }} 100% {{ opacity: 0.35; }} }}
@keyframes pv-i-dim {{ from {{ opacity: 1; transform: translateY(0); }}
  to {{ opacity: 0.4; transform: translateY(-4%); }} }}
@keyframes pv-i-rise {{ from {{ opacity: 0; transform: translateY(12px); }}
  to {{ opacity: 1; transform: translateY(0); }} }}
@keyframes pv-i-fadeout {{ 0% {{ opacity: 1; visibility: visible; pointer-events: auto; }}
  99% {{ opacity: 0; visibility: visible; pointer-events: none; }}
  100% {{ opacity: 0; visibility: hidden; pointer-events: none; }} }}
/* Visitors who ask for less motion get a still picture and a short fade */
@media (prefers-reduced-motion: reduce) {{
  .pv-i-map, .pv-i-outline, .pv-i-corridor, .pv-i-mst, .pv-i-hub, .pv-i-word, .pv-i-sub
    {{ animation: none !important; }}
  .pv-intro {{ animation: pv-i-fadeout {REDUCED_FADE}s ease-out {REDUCED_HOLD}s both; }}
}}
"""
    # No blank lines: markdown would end the HTML block there (see ui/theme.py).
    lines = [line.rstrip() for line in css.splitlines() if line.strip()]
    return "<style>\n" + "\n".join(lines) + "\n</style>"


# --------------------------------------------------------------
# SECTION: Overlay HTML (pure)
# --------------------------------------------------------------
# The hidden checkbox comes first so the CSS "~" (sibling) rule can hide the
# overlay when the Skip intro label ticks it.
def intro_html(network, outline_rings):
    """Style + overlay markup (skip checkbox, SVG, wordmark). No blank lines,
    no <script>."""
    html = (
        intro_css()
        + '<div class="pv-i-root">'
        + '<input type="checkbox" id="pv-skip" class="pv-i-skipbox" aria-label="Skip intro">'
        + '<div class="pv-intro" role="presentation">'
        + build_intro_svg(network, outline_rings)
        + '<div class="pv-i-brand">'
        + f'<div class="pv-i-word">{WORDMARK_GLYPH} {WORDMARK} '
        + f'<span class="pv-i-ver">{WORDMARK_VERSION}</span></div>'
        + f'<div class="pv-i-sub">{SUBTITLE}</div>'
        + '</div>'
        + '<label for="pv-skip" class="pv-i-skip">Skip intro</label>'
        + '</div></div>'
    )
    return "\n".join(line for line in html.splitlines() if line.strip())


# --------------------------------------------------------------
# SECTION: Streamlit renderers (Streamlit imported here only)
# --------------------------------------------------------------
# Put the overlay on the page and offer the footer replay button.
def cached_outline(path=OUTLINE_PATH):
    """Mindanao rings via data_loader.load_outline, read once per server."""
    import streamlit as st

    @st.cache_resource(show_spinner=False)
    def _load(file_path):
        """Cached read of the outline file (load_outline in the core)."""
        return load_outline(file_path)
    return _load(path)


def render_intro(network, outline_rings=None):
    """Draw the overlay. outline_rings=None -> read data/mindanao_outline.json;
    [] -> no outline step (the intro starts with the hubs)."""
    import streamlit as st
    if outline_rings is None:
        outline_rings = cached_outline()
    st.markdown(intro_html(network, outline_rings), unsafe_allow_html=True)


# Small-text styling for the footer button (keyed container "intro_replay").
REPLAY_CSS = ("<style>.st-key-intro_replay { align-items: center; margin-top: -6px; }"
              ".st-key-intro_replay button p { font-size: 12px; }</style>")


def _replay():
    """on_click of Replay intro: mark the intro as not shown, so the rerun
    that follows the click draws it again."""
    import streamlit as st
    st.session_state[INTRO_SHOWN_KEY] = False


def render_replay_link():
    """Footer "Replay intro": clears the flag; the click itself reruns."""
    import streamlit as st
    st.html(REPLAY_CSS)
    with st.container(key="intro_replay"):
        st.button("Replay intro", key="intro_replay_button", type="tertiary",
                  on_click=_replay)
