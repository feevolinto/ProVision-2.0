# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        ui/map3d.py
# Description: 3D view of the network (SP14) with pydeck (deck.gl):
#              hubs as extruded columns (height = stock capacity),
#              corridors as paths along network.shape_of, the cheapest
#              route floating above the roads. Same layers as the 2D
#              map (All / Contracted / My route). Draws results only.
# Group members: Feevol Into
# ==============================================================

import math

import pydeck as pdk

from ui.formatters import km, peso, tons
from ui.logic import bounds_of, edges_not_in, same_route
from ui.map_view import corridor_points, network_points, node_point, path_points
from ui.theme import ACCENT, BORDER, CORRIDOR_COLOR, INK, PRIMARY, TEXT, WHITE, node_style

# Carto Positron vector style: no API key; tiles are fetched by the browser.
MAP_STYLE = "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json"
MAP_PROVIDER = "carto"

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

COLUMN_RADIUS_M = 7000
MIN_COLUMN_M = 4000           # smallest hub still visibly 3D
MAX_COLUMN_M = 70000          # tallest hub (largest stock capacity)
FOCUS_RING_M = 16000
VIA_RING_M = 14000

ROUTE_Z_M = 4000              # cheapest route floats this high above the roads
CONTRACTED_Z_M = 2000         # contracted-only route sits between roads and route
ROAD_Z_M = 0

PATH_WIDTHS_PX = {"all": 3, "dimmed": 2, "mst": 6, "route": 8, "contracted": 5}

TOOLTIP_HTML = "<b>{title}</b><br/>{line1}<br/>{line2}"
LAYER_HUBS = "hubs"           # layer id used by the click selection

# pydeck reads a plain string as a data accessor; a quoted string is a literal.
PIXELS = '"pixels"'


# --------------------------------------------------------------
# SECTION: Colours and sizes (pure helpers, unit-tested)
# --------------------------------------------------------------
def hex_to_rgba(hex_color, alpha=255):
    """'#2F5D46' -> [47, 93, 70, 255] (deck.gl colour list)."""
    text = hex_color.lstrip("#")
    return [int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16), int(alpha)]


PATH_COLORS = {
    "all": hex_to_rgba(CORRIDOR_COLOR, 240),
    "dimmed": hex_to_rgba(CORRIDOR_COLOR, 160),
    "mst": hex_to_rgba(PRIMARY, 245),
    "route": hex_to_rgba(ACCENT, 250),
    "contracted": hex_to_rgba(INK, 225),
}


def column_elevation(capacity, largest_capacity):
    """Column height in metres, proportional to stock capacity, between
    MIN_COLUMN_M (empty) and MAX_COLUMN_M (the largest hub)."""
    if largest_capacity <= 0:
        return float(MIN_COLUMN_M)
    share = max(0.0, min(1.0, float(capacity) / float(largest_capacity)))
    return MIN_COLUMN_M + share * (MAX_COLUMN_M - MIN_COLUMN_M)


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
    centre_lat = (south + north) / 2 - TILT_SHIFT * (north - south)
    return pdk.ViewState(latitude=centre_lat, longitude=(west + east) / 2,
                         zoom=fit_zoom(bounds), pitch=PITCH, bearing=BEARING)


def lifted(points, height_m):
    """[(lat, lon), ...] -> [[lon, lat, height], ...] for a PathLayer."""
    return [[float(lon), float(lat), float(height_m)] for lat, lon in points]


# --------------------------------------------------------------
# SECTION: Layer data (plain lists of dicts)
# --------------------------------------------------------------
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
        row = {
            "name": record.name,
            "position": [record.lon, record.lat],
            "elevation": column_elevation(record.stock_capacity_tons, largest),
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
    return {"title": title, "line1": line1, "line2": line2}


def corridor_rows(network, edges, style):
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
    if path is None or not path.edges:
        return []
    row = {"path": lifted(path_points(network, path), height_m), "color": PATH_COLORS[style]}
    row.update(tooltip_fields(label, f"{peso(path.total_cost)}/ton"))
    return [row]


def ring_rows(network, index, color_hex, label):
    lat, lon = node_point(network, index)
    row = {"position": [lon, lat], "color": hex_to_rgba(color_hex)}
    row.update(tooltip_fields(label))
    return [row]


# --------------------------------------------------------------
# SECTION: Layers
# --------------------------------------------------------------
def path_layer(layer_id, rows, style):
    return pdk.Layer("PathLayer", rows, id=layer_id, get_path="path", get_color="color",
                     get_width=PATH_WIDTHS_PX[style], width_units=PIXELS,
                     width_min_pixels=1, cap_rounded=True, joint_rounded=True,
                     pickable=True)


def hub_layer(rows):
    return pdk.Layer("ColumnLayer", rows, id=LAYER_HUBS, get_position="position",
                     get_elevation="elevation", elevation_scale=1, radius=COLUMN_RADIUS_M,
                     disk_resolution=24, extruded=True, get_fill_color="color",
                     auto_highlight=True, highlight_color=hex_to_rgba(ACCENT, 200),
                     pickable=True)


def ring_layer(layer_id, rows, radius_m):
    return pdk.Layer("ScatterplotLayer", rows, id=layer_id, get_position="position",
                     get_radius=radius_m, stroked=True, filled=False,
                     get_line_color="color", line_width_min_pixels=3, pickable=False)


# --------------------------------------------------------------
# SECTION: Deck builder (same layer modes as ui/map_view.build_map)
# --------------------------------------------------------------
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
    layers.append(hub_layer(hub_rows(network, focus_record.name if focus_record else None)))

    tooltip = {"html": TOOLTIP_HTML,
               "style": {"backgroundColor": WHITE, "color": TEXT, "border": f"1px solid {BORDER}",
                         "borderRadius": "10px", "fontSize": "12px", "padding": "6px 10px"}}
    return pdk.Deck(layers=layers, initial_view_state=view_for(network, focus_record),
                    map_provider=MAP_PROVIDER, map_style=MAP_STYLE, tooltip=tooltip)


# --------------------------------------------------------------
# SECTION: Click selection -> hub name
# --------------------------------------------------------------
def selected_hub_name(selection_state):
    """Hub name from st.pydeck_chart's selection state (or None). The page
    passes it to state.apply_map_click, which resolves it with network.find."""
    if not selection_state:
        return None
    selection = _get(selection_state, "selection")
    objects = _get(selection, "objects") if selection else None
    hubs = _get(objects, LAYER_HUBS) if objects else None
    if not hubs:
        return None
    first = hubs[0]
    return first.get("name") if isinstance(first, dict) else None


def _get(container, key):
    """Works for dicts and Streamlit's attribute-style state objects."""
    if container is None:
        return None
    try:
        return container[key]
    except (KeyError, TypeError, IndexError):
        return getattr(container, key, None)
