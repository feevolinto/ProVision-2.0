# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        ui/map_view.py
# Description: folium (Leaflet) maps for the single page (D-040):
#              build_map with the layers All / Contracted / My route,
#              popups from the hash lookup, the compact Kruskal map,
#              and the legend. Draws results only; corridor lines
#              come from network.shape_of (D-030).
# Group members: Feevol Into
# ==============================================================
"""The 2D Leaflet maps, built with folium (UI layer).

Called by streamlit_app.py (build_map, the big map) and ui/network_plan.py
(build_kruskal_map). The result is a folium.Map that st_folium shows in
the page as an HTML iframe.

Key idea: the maps only draw what the core already computed. Hub
positions come from the node records, corridor lines from
network.shape_of (real road shapes, or a straight line if none), the
contracted corridors from kruskal_mst, the routes from compare_routes
(Dijkstra), and each marker's popup from network.find() (the hash table).
Each marker's tooltip is the exact hub name, so a click can be resolved
back to a hub with network.find().
"""

import json

import folium
from branca.element import Element, MacroElement, Template
from folium.plugins import AntPath

from ui.formatters import corridor_tooltip, tons
from ui.logic import bounds_of, edges_not_in, oriented_leg_points, same_route
from ui.theme import (ACCENT, corridor_style, legend_html, node_style, pin_html, popup_html,
                      route_style)

# Starting view: centre of mainland Mindanao and zoom levels.
MAP_CENTER = (7.6, 124.9)
MAP_ZOOM = 7
FOCUS_ZOOM = 9
ZOOM_SNAP = 0.25          # fractional zoom so Mindanao fills the card
FIT_PADDING_PX = 12

# OpenStreetMap standard tiles (no API key). Tiles are fetched by the
# browser, not by Python. TILE_CSS softens them inside the map so the green
# and orange route lines still stand out. The half-pixel tile overlap with
# normal blending (Leaflet's default plus-lighter would brighten the overlap)
# hides the hairline seams browsers draw between tiles at fractional zoom.
TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
TILE_ATTRIBUTION = ('&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> '
                    'contributors')
TILE_CSS = ("<style>.leaflet-container .leaflet-tile-pane "
            "{ filter: saturate(0.55) brightness(1.04); } "
            ".leaflet-container img.leaflet-tile "
            "{ width: 256.5px !important; height: 256.5px !important; "
            "mix-blend-mode: normal; }</style>")


# --------------------------------------------------------------
# SECTION: Coordinates
# --------------------------------------------------------------
# Turn hubs, corridors and routes into lists of (lat, lon) points.
def node_point(network, index):
    """(lat, lon) of the hub with node index `index`."""
    record = network.nodes[index]
    return (record.lat, record.lon)


def corridor_points(network, edge):
    """Real road shape via network.shape_of(edge) (straight line if none)."""
    points = network.shape_of(edge)
    if points and len(points) >= 2:
        return [(float(lat), float(lon)) for lat, lon in points]
    return [node_point(network, edge.u), node_point(network, edge.v)]


def network_points(network):
    """Every hub plus every road-shape point (what the first view must show)."""
    points = [(record.lat, record.lon) for record in network.nodes]
    for edge in network.graph.edge_list():
        points += corridor_points(network, edge)
    return points


def path_points(network, path):
    """Points along a route in travel order (each leg oriented)."""
    points = []
    indices = path.node_indices
    for leg in range(len(path.edges)):
        leg_points = oriented_leg_points(corridor_points(network, path.edges[leg]),
                                         indices[leg], path.edges[leg])
        # Legs share their end point; skip the repeat so the line is clean.
        if points and leg_points and points[-1] == leg_points[0]:
            leg_points = leg_points[1:]
        points += leg_points
    return points


# --------------------------------------------------------------
# SECTION: Building blocks
# --------------------------------------------------------------
# Small functions that add one kind of thing to a folium map: the base
# tiles and zoom, corridors, hub pins, routes, the depot ring and legend.
class FitToNetwork(MacroElement):
    """fitBounds to the hubs and road shapes with small padding. Refits
    whenever the map card gets a new size (e.g. the Kruskal map inside a
    collapsed expander starts at 0 px) until the user pans or zooms."""
    # Jinja template folium renders into the page's JavaScript. "touched"
    # stops refitting once the user has moved the map; the ResizeObserver
    # calls fit() again when the map's box changes size.
    _template = Template("""
        {% macro script(this, kwargs) %}
        (function (map) {
            var bounds = {{ this.bounds_json }};
            var options = {padding: [{{ this.padding }}, {{ this.padding }}]};
            var box = map.getContainer();
            var touched = false;
            var lastSize = "";
            ["mousedown", "wheel", "touchstart", "keydown"].forEach(function (name) {
                box.addEventListener(name, function () { touched = true; }, {passive: true});
            });
            function fit() {
                var size = box.clientWidth + "x" + box.clientHeight;
                if (touched || !box.clientWidth || !box.clientHeight || size === lastSize) {
                    return;
                }
                lastSize = size;
                map.invalidateSize(false);
                map.fitBounds(bounds, options);
            }
            fit();
            if (window.ResizeObserver) { new ResizeObserver(fit).observe(box); }
        })({{ this._parent.get_name() }});
        {% endmacro %}
    """)

    def __init__(self, bounds, padding=FIT_PADDING_PX):
        """bounds: [(south, west), (north, east)] from bounds_of; padding in
        pixels. Both are stored as text the template can insert."""
        super().__init__()
        self._name = "FitToNetwork"
        self.bounds_json = json.dumps([list(bounds[0]), list(bounds[1])])
        self.padding = int(padding)


def base_map(network, focus_point=None):
    """Focused on a hub (search/click) or fitted to the whole network."""
    # tiles=None, then our own TileLayer, so we control the URL and attribution.
    fmap = folium.Map(location=focus_point or MAP_CENTER,
                      zoom_start=FOCUS_ZOOM if focus_point else MAP_ZOOM,
                      zoom_snap=ZOOM_SNAP, tiles=None, control_scale=True)
    folium.TileLayer(TILE_URL, attr=TILE_ATTRIBUTION, name="OpenStreetMap",
                     max_zoom=19, control=False).add_to(fmap)
    fmap.get_root().header.add_child(Element(TILE_CSS))
    bounds = bounds_of(network_points(network)) if focus_point is None else None
    if bounds is not None:
        fmap.add_child(FitToNetwork(bounds))
    return fmap


def add_corridors(fmap, network, edges, style):
    """style: all | dimmed | mst | kruskal_current_ok | kruskal_current_rejected."""
    options = corridor_style(style)
    graph = network.graph
    for edge in edges:
        tooltip = corridor_tooltip(graph.name_of(edge.u), graph.name_of(edge.v),
                                   edge.distance_km, edge.weight)
        folium.PolyLine(corridor_points(network, edge), tooltip=tooltip, **options).add_to(fmap)


def add_nodes(fmap, network, focus=None, with_popups=True):
    """One pin per hub; tooltip = exact name (clicks resolve through
    network.find). Popup content comes from the hash-table lookup."""
    for record in network.nodes:
        info = network.find(record.name)          # hash lookup (D-044)
        if info is None:
            continue
        found = info.record
        is_focus = focus is not None and found.name == focus
        point = (found.lat, found.lon)
        if is_focus:
            folium.CircleMarker(point, radius=22, color=node_style(found.node_type)["color"],
                                weight=3, fill=True, fill_opacity=0.15).add_to(fmap)
        popup = None
        if with_popups:
            popup = folium.Popup(popup_html(found.name, found.node_type, found.city,
                                            found.province, found.materials,
                                            tons(found.stock_capacity_tons)),
                                 max_width=280, show=is_focus)
        icon = folium.DivIcon(html=pin_html(found.node_type), icon_size=(28, 28),
                              icon_anchor=(14, 14), class_name="pv-pin")
        folium.Marker(point, tooltip=found.name, popup=popup, icon=icon).add_to(fmap)


def add_route(fmap, network, path, style):
    """'route' = animated ACCENT AntPath; 'contracted' = dashed INK."""
    if path is None or not path.edges:
        return
    options = route_style(style)
    points = path_points(network, path)
    if style == "route":
        AntPath(points, delay=900, pulse_color="#FFFFFF", **options).add_to(fmap)
    else:
        folium.PolyLine(points, **options).add_to(fmap)


def add_via_ring(fmap, network, via_index):
    """Dashed orange ring around the chosen via depot."""
    folium.CircleMarker(node_point(network, via_index), radius=20, color=ACCENT, weight=3,
                        fill=False, dash_array="4 4",
                        tooltip=None).add_to(fmap)


def add_legend(fmap, layer, planning_truck=None):
    """Add the legend box (legend_html) to the map's HTML, fixed in the
    bottom-left corner of the iframe."""
    fmap.get_root().html.add_child(Element(legend_html(layer, planning_truck)))


# --------------------------------------------------------------
# SECTION: Map builders (INTERFACES §11)
# --------------------------------------------------------------
# The two complete maps. The order matters: lines first, pins on top.
def build_map(network, layer, plan, mst, focus=None, height=540):
    """layer: 'all' | 'contracted' | 'route'. plan: dict with 'comparison'
    and 'via' (index or None), or None. focus: hub name to centre on with
    its popup open. height is set by st_folium; kept for the interface."""
    focus_info = network.find(focus) if focus else None
    focus_point = (focus_info.record.lat, focus_info.record.lon) if focus_info else None
    fmap = base_map(network, focus_point)
    all_edges = network.graph.edge_list()
    comparison = plan.get("comparison") if plan else None

    if layer == "contracted":
        add_corridors(fmap, network, edges_not_in(all_edges, mst.edges), "dimmed")
        add_corridors(fmap, network, mst.edges, "mst")
    elif layer == "route" and comparison is not None:
        add_corridors(fmap, network, all_edges, "dimmed")
        if not same_route(comparison.cheapest, comparison.contracted_only):
            add_route(fmap, network, comparison.contracted_only, "contracted")
        add_route(fmap, network, comparison.cheapest, "route")
        if plan.get("via") is not None:
            add_via_ring(fmap, network, plan["via"])
    else:
        add_corridors(fmap, network, all_edges, "all")

    # "My route" without a plan falls back to the plain legend.
    add_nodes(fmap, network, focus=focus_info.record.name if focus_info else None)
    add_legend(fmap, layer if (layer != "route" or comparison is not None) else "all",
               planning_truck=getattr(network, "truck_name", None))
    return fmap


def build_kruskal_map(network, accepted, current):
    """Compact map for the Network plan expander: accepted corridors so
    far, the current one ACCENT (added) or dashed terracotta (rejected)."""
    fmap = base_map(network)
    add_corridors(fmap, network, edges_not_in(network.graph.edge_list(), accepted), "dimmed")
    add_corridors(fmap, network, accepted, "mst")
    if current is not None:
        style = "kruskal_current_ok" if current.accepted else "kruskal_current_rejected"
        add_corridors(fmap, network, [current.edge], style)
    add_nodes(fmap, network, with_popups=False)
    add_legend(fmap, "kruskal")
    return fmap
