# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        ui/map_view.py
# Description: folium (Leaflet) map builders: base map, corridors,
#              node markers, routes and legend. Draws results only;
#              corridor lines come from network.shape_of (D-030).
# Group members: Feevol Into
# ==============================================================

import folium
from branca.element import Element
from folium.plugins import AntPath

from ui.formatters import corridor_tooltip
from ui.logic import oriented_leg_points
from ui.theme import corridor_style, legend_html, node_style, route_style

MAP_CENTER = (7.6, 124.9)
MAP_ZOOM = 7

# Tile layers by choice name. CartoDB is given as a plain URL because
# folium's built-in "CartoDB positron" now appends an API-key placeholder.
OSM_ATTRIBUTION = ('&copy; <a href="https://www.openstreetmap.org/copyright">'
                   "OpenStreetMap</a> contributors")
TILE_LAYERS = {
    "CartoDB positron": {
        "tiles": "https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png",
        "attr": OSM_ATTRIBUTION + ' &copy; <a href="https://carto.com/attributions">CARTO</a>',
        "subdomains": "abcd", "max_zoom": 20,
    },
    "OpenStreetMap": {
        "tiles": "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
        "attr": OSM_ATTRIBUTION, "subdomains": "abc", "max_zoom": 19,
    },
}


# --------------------------------------------------------------
# SECTION: Coordinates
# --------------------------------------------------------------
def node_point(network, index):
    record = network.nodes[index]
    return (record.lat, record.lon)


def corridor_points(network, edge):
    """Real road shape via network.shape_of(edge) when the core has it;
    otherwise a straight line between the two endpoints."""
    shape_of = getattr(network, "shape_of", None)
    if shape_of is not None:
        points = shape_of(edge)
        if points and len(points) >= 2:
            return [(float(lat), float(lon)) for lat, lon in points]
    return [node_point(network, edge.u), node_point(network, edge.v)]


def path_points(network, path):
    """Points along a route in travel order (each leg oriented)."""
    points = []
    indices = path.node_indices
    for leg in range(len(path.edges)):
        leg_points = oriented_leg_points(corridor_points(network, path.edges[leg]),
                                         indices[leg], path.edges[leg])
        if points and leg_points and points[-1] == leg_points[0]:
            leg_points = leg_points[1:]
        points += leg_points
    return points


# --------------------------------------------------------------
# SECTION: Map builders (INTERFACES §11)
# --------------------------------------------------------------
def tile_layer_options(tiles):
    """Options for folium.TileLayer; unknown names fall back to CartoDB."""
    return TILE_LAYERS.get(tiles, TILE_LAYERS["CartoDB positron"])


def build_base_map(network, tiles="CartoDB positron"):
    fmap = folium.Map(location=MAP_CENTER, zoom_start=MAP_ZOOM, tiles=None,
                      control_scale=True)
    options = tile_layer_options(tiles)
    folium.TileLayer(options["tiles"], attr=options["attr"], name=tiles,
                     subdomains=options["subdomains"], max_zoom=options["max_zoom"],
                     control=False).add_to(fmap)
    lats = [record.lat for record in network.nodes]
    lons = [record.lon for record in network.nodes]
    if lats:
        fmap.fit_bounds([(min(lats), min(lons)), (max(lats), max(lons))], padding=(20, 20))
    return fmap


def add_corridors(fmap, network, edges, style):
    """style: all | dimmed | mst | kruskal_current_ok | kruskal_current_rejected."""
    options = corridor_style(style)
    graph = network.graph
    for edge in edges:
        tooltip = corridor_tooltip(graph.name_of(edge.u), graph.name_of(edge.v),
                                   edge.distance_km, edge.weight)
        folium.PolyLine(corridor_points(network, edge), tooltip=tooltip, **options).add_to(fmap)


def add_nodes(fmap, network, selected=None, visible_types=None):
    """One marker per node; tooltip = exact name (resolves clicks, D-033).
    The selected node gets a halo and an open popup."""
    for record in network.nodes:
        if visible_types is not None and record.node_type not in visible_types:
            continue
        style = node_style(record.node_type)
        is_selected = selected is not None and record.name == selected
        point = (record.lat, record.lon)
        if is_selected:
            folium.CircleMarker(point, radius=22, color=style["color"], weight=3,
                                fill=True, fill_opacity=0.15).add_to(fmap)
        popup = folium.Popup(f"<b>{record.name}</b><br>{record.node_type}<br>"
                             f"{record.city}, {record.province}",
                             max_width=260, show=is_selected)
        folium.Marker(point, tooltip=record.name, popup=popup,
                      icon=folium.Icon(color=style["color"], icon=style["icon"],
                                       prefix="fa")).add_to(fmap)


def add_route(fmap, network, path, style):
    """'route' = animated orange AntPath; 'contracted' = dashed steel blue."""
    if path is None or not path.edges:
        return
    options = route_style(style)
    points = path_points(network, path)
    if style == "route":
        AntPath(points, delay=900, pulse_color="#FFFFFF", **options).add_to(fmap)
    else:
        folium.PolyLine(points, **options).add_to(fmap)


def add_legend(fmap):
    fmap.get_root().html.add_child(Element(legend_html()))
