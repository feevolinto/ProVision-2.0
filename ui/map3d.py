# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        ui/map3d.py
# Description: 3D view of the network (SP14) with pydeck (deck.gl):
#              hubs as small low-poly 3D models (D-049: factory,
#              warehouse, depot yard, backhoe; size = stock capacity),
#              corridors as paths along network.shape_of, the cheapest
#              route floating above the roads. Same layers as the 2D
#              map (All / Contracted / My route). Draws results only.
# Group members: Feevol Into
# ==============================================================
"""The 3D map, built with pydeck (deck.gl) (UI layer).

Called by streamlit_app.py when the "3D view" toggle is on: build_deck
returns a pdk.Deck that st.pydeck_chart draws, and selected_hub_name reads
back which hub was clicked. It shows the same three layers as the 2D map
(ui/map_view.py): hubs as small 3D models sized by stock capacity,
corridors as paths along network.shape_of, and the planned route lifted
above the roads so it stands out.

Key ideas:
- Data comes only from the core: hub records via network.find() (hash
  table), contracted corridors from kruskal_mst, routes from
  compare_routes (Dijkstra). This file only turns them into rows.
- pydeck sends each layer setting to deck.gl as JSON. A plain string such
  as "pixels" is read as the NAME of a data column (an accessor), so a
  value that must stay a string is wrapped in quotes by literal().
"""

import math

import pydeck as pdk

from ui.formatters import km, peso, tons
from ui.logic import bounds_of, edges_not_in, same_route
from ui.map_view import corridor_points, network_points, node_point, path_points
from ui.theme import ACCENT, BORDER, CORRIDOR_COLOR, INK, PRIMARY, TEXT, WHITE, node_style

# --------------------------------------------------------------
# SECTION: Settings (base map, camera, models, heights)
# --------------------------------------------------------------
# Fixed numbers for the 3D view, kept in one place so they can be tuned.
# Carto Positron vector style: no API key; tiles are fetched by the browser.
MAP_STYLE = "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json"
MAP_PROVIDER = "carto"

# Camera: tilt (degrees), rotation, zoom limits and the card size used to fit.
PITCH = 45
BEARING = -10
FOCUS_ZOOM = 8.6
MIN_ZOOM = 5
MAX_ZOOM = 14
VIEW_HEIGHT_PX = 540
VIEW_WIDTH_PX = 1200          # typical map card width on a laptop/desktop
TILE_SIZE_PX = 512            # deck.gl / MapLibre world size at zoom 0
FIT_MARGIN = 1.05             # the tilt shortens north-south, so fill a little more
TILT_SHIFT = 0.20             # share of the lat span the centre moves south (tilt)

# Hub models (D-049, INTERFACES §11): glTF, Y-up, ~1 x 1 unit footprint,
# served by Streamlit static serving; the browser fetches them.
MODEL_URLS = {
    "supplier": "app/static/models/supplier.glb",
    "branch": "app/static/models/branch.glb",
    "depot": "app/static/models/depot.glb",
    "project_site": "app/static/models/project_site.glb",
}
TYPE_KEYS = {"Supplier": "supplier", "Branch": "branch", "Depot": "depot",
             "Project site": "project_site"}
MODEL_SIZE_M = 18000          # base footprint of one model unit, in metres
MIN_SCALE = 0.6               # smallest hub (no stock)
MAX_SCALE = 1.4               # largest stock capacity
MODEL_ORIENTATION = [0, 0, 90]  # pitch, yaw, roll: glTF Y-up -> deck.gl Z-up
MODEL_COLOR = [255, 255, 255, 255]  # colours are baked into the models
DOT_RADIUS_M = 2500           # flat fallback dot under each model
# Ring sizes (metres) around a searched hub and around the via depot.
FOCUS_RING_M = 16000
VIA_RING_M = 14000

ROUTE_Z_M = 4000              # cheapest route floats this high above the roads
CONTRACTED_Z_M = 2000         # contracted-only route sits between roads and route
ROAD_Z_M = 0

# Line width in pixels for each line style.
PATH_WIDTHS_PX = {"all": 3, "dimmed": 2, "mst": 6, "route": 8, "contracted": 5}

# Hover box: deck.gl fills {title}, {line1}, {line2} from the hovered row.
TOOLTIP_HTML = "<b>{title}</b><br/>{line1}<br/>{line2}"
LAYER_HUBS = "hubs"           # prefix of every hub layer id (click selection)
LAYER_DOTS = "hubs_dots"      # flat fallback markers, also pickable

# pydeck reads a plain string as a data accessor; a quoted string is a literal.
def literal(text):
    """'pixels' -> '"pixels"' so deck.gl receives the plain string.
    Without the quotes, width_units="pixels" would be read as the name of
    a row column instead of the unit, and the setting would be lost."""
    return f'"{text}"'


PIXELS = literal("pixels")       # line widths are given in screen pixels


# --------------------------------------------------------------
# SECTION: Colours and sizes (pure helpers, unit-tested)
# --------------------------------------------------------------
# deck.gl wants colours as [r, g, b, alpha] lists and positions as
# [lon, lat, height]; these helpers convert our theme values and points.
def hex_to_rgba(hex_color, alpha=255):
    """'#2F5D46' -> [47, 93, 70, 255] (deck.gl colour list)."""
    text = hex_color.lstrip("#")
    return [int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16), int(alpha)]


# Line colour for each style, from the shared theme palette.
PATH_COLORS = {
    "all": hex_to_rgba(CORRIDOR_COLOR, 240),
    "dimmed": hex_to_rgba(CORRIDOR_COLOR, 160),
    "mst": hex_to_rgba(PRIMARY, 245),
    "route": hex_to_rgba(ACCENT, 250),
    "contracted": hex_to_rgba(INK, 225),
}


def model_scale(capacity, largest_capacity):
    """Model size factor, linear in stock capacity, between MIN_SCALE (empty)
    and MAX_SCALE (the largest hub)."""
    if largest_capacity <= 0:
        return float(MIN_SCALE)
    share = max(0.0, min(1.0, float(capacity) / float(largest_capacity)))
    return MIN_SCALE + share * (MAX_SCALE - MIN_SCALE)


def type_key(node_type):
    """'Project site' -> 'project_site' (MODEL_URLS key); unknown -> None."""
    return TYPE_KEYS.get(node_type)


def fit_zoom(bounds, width_px=VIEW_WIDTH_PX, height_px=VIEW_HEIGHT_PX):
    """Web-Mercator zoom that fits bounds [(s, w), (n, e)] into the card."""
    (south, west), (north, east) = bounds
    lon_span = max(east - west, 0.01)
    lat_span = max(north - south, 0.01)
    zoom_x = math.log2(width_px * 360.0 / (TILE_SIZE_PX * lon_span))
    zoom_y = math.log2(height_px * 360.0 / (TILE_SIZE_PX * lat_span))
    zoom = min(zoom_x, zoom_y) + math.log2(FIT_MARGIN)
    return round(max(MIN_ZOOM, min(MAX_ZOOM, zoom)), 2)


def view_for(network, focus_record=None):
    """Whole Mindanao (same bounds as 2D), or a closer view on one hub."""
    if focus_record is not None:
        return pdk.ViewState(latitude=focus_record.lat, longitude=focus_record.lon,
                             zoom=FOCUS_ZOOM, pitch=PITCH, bearing=BEARING)
    bounds = bounds_of(network_points(network))
    (south, west), (north, east) = bounds
    # With the camera tilted, the middle of the screen shows a point further
    # north, so the centre is moved south to keep the island in view.
    centre_lat = (south + north) / 2 - TILT_SHIFT * (north - south)
    return pdk.ViewState(latitude=centre_lat, longitude=(west + east) / 2,
                         zoom=fit_zoom(bounds), pitch=PITCH, bearing=BEARING)


def lifted(points, height_m):
    """[(lat, lon), ...] -> [[lon, lat, height], ...] for a PathLayer."""
    return [[float(lon), float(lat), float(height_m)] for lat, lon in points]


# --------------------------------------------------------------
# SECTION: Layer data (plain lists of dicts)
# --------------------------------------------------------------
# Each deck.gl layer takes a list of rows; the layer settings name the row
# keys to read (e.g. get_path="path"). Every row also carries tooltip text.
def hub_rows(network, focus_name=None):
    """One row per hub; every record comes from the hash lookup."""
    records = []
    for record in network.nodes:
        info = network.find(record.name)          # hash lookup (D-044)
        if info is not None:
            records.append(info.record)
    largest = max([record.stock_capacity_tons for record in records] or [0])
    rows = []
    for record in records:
        is_focus = focus_name is not None and record.name == focus_name
        scale = model_scale(record.stock_capacity_tons, largest)
        row = {
            "name": record.name,
            "type_key": type_key(record.node_type),
            "position": [record.lon, record.lat],
            "scale": [scale, scale, scale],
            "color": hex_to_rgba(node_style(record.node_type)["color"], 255 if is_focus else 230),
        }
        row.update(tooltip_fields(*hub_tooltip(record)))
        rows.append(row)
    return rows


def hub_tooltip(record):
    """(title, line 1, line 2) for the hover box. Plain text: Streamlit
    escapes HTML inside data values, so the markup lives in TOOLTIP_HTML."""
    return (record.name, f"{record.node_type} · {record.city}, {record.province}",
            f"Stock capacity: {tons(record.stock_capacity_tons)}")


def tooltip_fields(title, line1="", line2=""):
    """The three tooltip keys TOOLTIP_HTML reads, as a dict to merge into
    a row."""
    return {"title": title, "line1": line1, "line2": line2}


def corridor_rows(network, edges, style):
    """One row per corridor: its road shape at ground level, its colour for
    `style`, and a tooltip with km and ₱/ton (edge weight from the core)."""
    graph = network.graph
    rows = []
    for edge in edges:
        row = {"edge_id": getattr(edge, "edge_id", None),
               "path": lifted(corridor_points(network, edge), ROAD_Z_M),
               "color": PATH_COLORS[style]}
        row.update(tooltip_fields(f"{graph.name_of(edge.u)} – {graph.name_of(edge.v)}",
                                  f"{km(edge.distance_km)} · {peso(edge.weight)}/ton"))
        rows.append(row)
    return rows


def route_rows(network, path, style, height_m, label):
    """One row for a whole Dijkstra path, lifted height_m metres above the
    roads, with its ₱/ton in the tooltip. Empty list if there is no path."""
    if path is None or not path.edges:
        return []
    row = {"path": lifted(path_points(network, path), height_m), "color": PATH_COLORS[style]}
    row.update(tooltip_fields(label, f"{peso(path.total_cost)}/ton"))
    return [row]


def ring_rows(network, index, color_hex, label):
    """One row for a ring drawn around hub `index` (focus or via depot)."""
    lat, lon = node_point(network, index)
    row = {"position": [lon, lat], "color": hex_to_rgba(color_hex)}
    row.update(tooltip_fields(label))
    return [row]


# --------------------------------------------------------------
# SECTION: Layers
# --------------------------------------------------------------
# pdk.Layer objects. The id of each layer matters: click selection reports
# the picked object under its layer id (see selected_hub_name).
def path_layer(layer_id, rows, style):
    """A PathLayer of corridor or route rows, width in pixels for `style`."""
    return pdk.Layer("PathLayer", rows, id=layer_id, get_path="path", get_color="color",
                     get_width=PATH_WIDTHS_PX[style], width_units=PIXELS,
                     width_min_pixels=1, cap_rounded=True, joint_rounded=True,
                     pickable=True)


def hub_layers(rows):
    """One ScenegraphLayer per node type (each has its own model URL), id
    'hubs_<type>'. Rows of unknown types are only drawn as dots."""
    layers = []
    for key, url in MODEL_URLS.items():
        type_rows = [row for row in rows if row["type_key"] == key]
        if type_rows:
            layers.append(pdk.Layer("ScenegraphLayer", type_rows, id=f"{LAYER_HUBS}_{key}",
                                    scenegraph=literal(url), get_position="position",
                                    get_orientation=MODEL_ORIENTATION, get_scale="scale",
                                    size_scale=MODEL_SIZE_M, get_color=MODEL_COLOR,
                                    _lighting=literal("pbr"), auto_highlight=True,
                                    highlight_color=hex_to_rgba(ACCENT, 160), pickable=True))
    return layers


def dot_layer(rows):
    """Flat coloured dot under each hub: still visible (and clickable) if a
    model fails to load in the browser."""
    return pdk.Layer("ScatterplotLayer", rows, id=LAYER_DOTS, get_position="position",
                     get_radius=DOT_RADIUS_M, get_fill_color="color", stroked=False,
                     filled=True, radius_min_pixels=3, pickable=True)


def ring_layer(layer_id, rows, radius_m):
    """An outline-only circle of radius_m metres (not clickable)."""
    return pdk.Layer("ScatterplotLayer", rows, id=layer_id, get_position="position",
                     get_radius=radius_m, stroked=True, filled=False,
                     get_line_color="color", line_width_min_pixels=3, pickable=False)


# --------------------------------------------------------------
# SECTION: Deck builder (same layer modes as ui/map_view.build_map)
# --------------------------------------------------------------
# Puts the layers together in drawing order: lines first, then rings, dots
# and the 3D models on top.
def build_deck(network, layer, plan, mst, focus=None):
    """layer: 'all' | 'contracted' | 'route'. plan: dict with 'comparison'
    and 'via' (index or None), or None. focus: hub name (resolved with
    network.find) to centre on and ring."""
    focus_info = network.find(focus) if focus else None
    focus_record = focus_info.record if focus_info else None
    all_edges = network.graph.edge_list()
    comparison = plan.get("comparison") if plan else None
    layers = []

    if layer == "contracted":
        layers.append(path_layer("corridors_other",
                                 corridor_rows(network, edges_not_in(all_edges, mst.edges),
                                               "dimmed"), "dimmed"))
        layers.append(path_layer("corridors_mst", corridor_rows(network, mst.edges, "mst"),
                                 "mst"))
    elif layer == "route" and comparison is not None:
        layers.append(path_layer("corridors_other", corridor_rows(network, all_edges, "dimmed"),
                                 "dimmed"))
        if not same_route(comparison.cheapest, comparison.contracted_only):
            layers.append(path_layer("route_contracted",
                                     route_rows(network, comparison.contracted_only,
                                                "contracted", CONTRACTED_Z_M,
                                                "Contracted-only route"), "contracted"))
        layers.append(path_layer("route_cheapest",
                                 route_rows(network, comparison.cheapest, "route", ROUTE_Z_M,
                                            "Cheapest route"), "route"))
        if plan.get("via") is not None:
            layers.append(ring_layer("via_ring", ring_rows(network, plan["via"], ACCENT,
                                                           "Via depot"), VIA_RING_M))
    else:
        layers.append(path_layer("corridors_all", corridor_rows(network, all_edges, "all"),
                                 "all"))

    if focus_record is not None:
        layers.append(ring_layer("focus_ring", ring_rows(network, focus_info.index, INK,
                                                         focus_record.name), FOCUS_RING_M))
    rows = hub_rows(network, focus_record.name if focus_record else None)
    layers.append(dot_layer(rows))
    layers.extend(hub_layers(rows))

    tooltip = {"html": TOOLTIP_HTML,
               "style": {"backgroundColor": WHITE, "color": TEXT, "border": f"1px solid {BORDER}",
                         "borderRadius": "10px", "fontSize": "12px", "padding": "6px 10px"}}
    return pdk.Deck(layers=layers, initial_view_state=view_for(network, focus_record),
                    map_provider=MAP_PROVIDER, map_style=MAP_STYLE, tooltip=tooltip)


# --------------------------------------------------------------
# SECTION: Chart key (RM10: remount after a click)
# --------------------------------------------------------------
# A new widget key makes Streamlit create a new chart, which clears the
# selection highlight that would otherwise dim the rest of the map.
CHART_KEY = "main_map_3d"


def chart_key(remount_count):
    """Widget key of the 3D chart. ui/state.py raises remount_count after a
    picked hub is applied, so the chart is drawn fresh (no selection
    dimming). 0 -> 'main_map_3d', n -> 'main_map_3d_n'."""
    if not remount_count:
        return CHART_KEY
    return f"{CHART_KEY}_{int(remount_count)}"


# --------------------------------------------------------------
# SECTION: Click selection -> hub name
# --------------------------------------------------------------
# st.pydeck_chart(on_select="rerun") returns what was clicked; we only
# need the hub name, which is then looked up in the hash table.
def selected_hub_name(selection_state):
    """Hub name from st.pydeck_chart's selection state (or None). Objects are
    keyed by layer id; any hub layer ('hubs', 'hubs_<type>', 'hubs_dots')
    counts. The page passes the name to state.apply_map_click, which
    resolves it with network.find."""
    if not selection_state:
        return None
    selection = _get(selection_state, "selection")
    objects = _get(selection, "objects") if selection else None
    if not objects:
        return None
    try:
        layer_ids = list(objects.keys())
    except AttributeError:
        return None
    for layer_id in layer_ids:
        if not str(layer_id).startswith(LAYER_HUBS):
            continue
        hubs = _get(objects, layer_id)
        if hubs and isinstance(hubs[0], dict) and hubs[0].get("name"):
            return hubs[0]["name"]
    return None


def _get(container, key):
    """Works for dicts and Streamlit's attribute-style state objects."""
    if container is None:
        return None
    try:
        return container[key]
    except (KeyError, TypeError, IndexError):
        return getattr(container, key, None)
