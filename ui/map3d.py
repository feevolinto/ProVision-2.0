# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        ui/map3d.py
# Description: 3D view of the network (D-057 to D-060). build_payload()
#              turns the core's results (network, MST, Dijkstra route)
#              into one plain dict; render_map3d() hands that dict to our
#              own Streamlit component, whose JavaScript (ui/map3d.js)
#              only draws it with MapLibre GL JS and the hub models with
#              deck.gl. No route, tree, hash or cost is computed here.
# Group members: Feevol Into
# ==============================================================
"""The 3D map (UI layer), used by streamlit_app.py when "3D view" is on.

Python and the browser share the work. build_payload() is pure: it takes
the Network, the MST and the stored plan and returns a dict of plain
numbers, texts and colours. Streamlit sends that dict to the browser as
JSON, where ui/map3d.js draws and animates it.

Key ideas:
- Every hub record comes from network.find() (our hash table), the
  contracted corridors from kruskal_mst and the route from Dijkstra.
- Since D-052 a plan has its own truck, so its route is priced with the
  plan's own network. The corridors at rest are priced for the planning
  truck, like the MST.
- The drawing libraries are large, so they travel in a component of
  their own that never changes and is therefore sent only once.
"""

import json
import os

import streamlit as st

from ui.formatters import km, peso, tons
from ui.logic import (bounds_of, costs_along, edge_key, length_shares, oriented_leg_points,
                      same_route, short_city)
from ui.map_view import corridor_points, network_points, path_points
from ui.theme import MAP3D_COLORS, map3d_css, node_style

# The 3D model of each node type (D-049, D-060): files built by
# tools/build_hub_models.py and served by Streamlit itself.
MODEL_URLS = {
    "supplier": "app/static/models/supplier.glb",
    "branch": "app/static/models/branch.glb",
    "depot": "app/static/models/depot.glb",
    "project_site": "app/static/models/project_site.glb",
}
MIN_SCALE = 0.6               # model size of a hub without stock
MAX_SCALE = 1.4               # model size of the largest stock capacity

# Fallback columns, when a model cannot load: heights in metres. ui/map3d.js
# rescales them a little with the zoom.
MIN_COLUMN_M = 11000          # smallest hub still clearly a column
MAX_COLUMN_M = 46000          # largest stock capacity
COORDINATE_DECIMALS = 5       # about 1 metre; keeps the message small


# --------------------------------------------------------------
# SECTION: Small pure helpers
# --------------------------------------------------------------
# Change points, sizes and texts into the form the 3D map needs.
def lon_lat(point):
    """(lat, lon) as used in src/ -> [lon, lat] as the 3D map wants it."""
    return [round(float(point[1]), COORDINATE_DECIMALS),
            round(float(point[0]), COORDINATE_DECIMALS)]


def lon_lat_list(points):
    """lon_lat for every point of a line."""
    return [lon_lat(point) for point in points]


def lon_lat_bounds(points):
    """[[west, south], [east, north]] around (lat, lon) points."""
    (south, west), (north, east) = bounds_of(points)
    return [lon_lat((south, west)), lon_lat((north, east))]


def capacity_share(capacity, largest_capacity):
    """Stock capacity as a share (0.0 to 1.0) of the largest hub's."""
    if largest_capacity <= 0:
        return 0.0
    return max(0.0, min(1.0, float(capacity) / float(largest_capacity)))


def model_scale(capacity, largest_capacity):
    """Model size, linear in stock capacity, from MIN_SCALE to MAX_SCALE."""
    return MIN_SCALE + capacity_share(capacity, largest_capacity) * (MAX_SCALE - MIN_SCALE)


def column_elevation(capacity, largest_capacity):
    """Fallback column height in metres, linear in stock capacity, from
    MIN_COLUMN_M to MAX_COLUMN_M."""
    share = capacity_share(capacity, largest_capacity)
    return MIN_COLUMN_M + share * (MAX_COLUMN_M - MIN_COLUMN_M)


def model_url(node_type):
    """'Project site' -> address of its model file."""
    return MODEL_URLS[node_type.lower().replace(" ", "_")]


def rate_note(truck_name):
    """What the ₱/ton of a route is based on (D-060): a full truck, with the
    crew's pay spread over the kilometres (cost_model.crew_cost_per_km)."""
    return f"full {truck_name}, crew pay by km"


def card(title, line1="", line2=""):
    """Text of one hover card. JavaScript shows it as plain text."""
    return {"title": title, "line1": line1, "line2": line2}


# --------------------------------------------------------------
# SECTION: Parts of the payload (INTERFACES §11 "3D payload")
# --------------------------------------------------------------
# One function per part: hubs, corridors, cheapest and contracted route.
def hub_rows(network, route_indices):
    """One row per hub, in network.nodes order, filled from the hash lookup."""
    infos = [network.find(record.name) for record in network.nodes]    # hash lookup (D-044)
    largest = max([info.record.stock_capacity_tons for info in infos] or [0])
    rows = []
    for info in infos:
        record = info.record
        rows.append({
            "name": record.name,
            "label": short_city(record.city),
            "type": record.node_type,
            "color": node_style(record.node_type)["color"],
            "position": lon_lat((record.lat, record.lon)),
            "model": model_url(record.node_type),
            "scale": model_scale(record.stock_capacity_tons, largest),
            "elevation": column_elevation(record.stock_capacity_tons, largest),
            "on_route": info.index in route_indices,
            "card": card(record.name, f"{record.node_type} · {record.city}, {record.province}",
                         f"Stock capacity: {tons(record.stock_capacity_tons)}"),
        })
    return rows


def corridor_rows(network, mst):
    """One row per corridor, in edge_id order, along its real road shape.
    ₱/ton comes from `network`, so it is for that network's truck. `mst`
    tells which corridors are contracted (matched by their end points)."""
    graph = network.graph
    contracted_keys = [edge_key(edge) for edge in mst.edges]
    rows = []
    for edge in sorted(graph.edge_list(), key=lambda one: one.edge_id):
        points = corridor_points(network, edge)
        rows.append({
            "edge_id": edge.edge_id,
            "contracted": edge_key(edge) in contracted_keys,
            "path": lon_lat_list(points),
            "progress": length_shares(points),
            "card": card(f"{graph.name_of(edge.u)} – {graph.name_of(edge.v)}",
                         f"{km(edge.distance_km)} · {peso(edge.weight)}/ton",
                         f"Full {network.truck_name}"),
        })
    return rows


def cheapest_route_row(network, path):
    """The Dijkstra route in travel order, with the cumulative ₱/ton at every
    point. The costs only add up the weights of the edges Dijkstra returned."""
    labels = {record.name: short_city(record.city) for record in network.nodes}
    names = [network.graph.name_of(index) for index in path.node_indices]
    points, costs = [], []
    stops = [{"name": names[0], "label": labels[names[0]], "point_index": 0,
              "cumulative_cost": 0.0}]
    spent = 0.0
    for leg, edge in enumerate(path.edges):
        leg_points = oriented_leg_points(corridor_points(network, edge),
                                         path.node_indices[leg], edge)
        is_last = leg == len(path.edges) - 1
        arrival_cost = path.total_cost if is_last else spent + edge.weight
        leg_costs = costs_along(leg_points, spent, arrival_cost)
        if points and points[-1] == leg_points[0]:       # the shared hub is already there
            leg_points, leg_costs = leg_points[1:], leg_costs[1:]
        points += leg_points
        costs += leg_costs
        spent = arrival_cost
        stops.append({"name": names[leg + 1], "label": labels[names[leg + 1]],
                      "point_index": len(points) - 1, "cumulative_cost": spent})
    total_text = f"{peso(path.total_cost)}/ton"
    note = rate_note(network.truck_name)
    return {"path": lon_lat_list(points), "costs": costs, "stops": stops,
            "total_cost": path.total_cost, "total_text": total_text,
            "rate_note": note, "card": card("Cheapest route", total_text, note)}


def contracted_route_row(network, path):
    """The route over contracted corridors only (drawn still, so no costs list)."""
    return {"path": lon_lat_list(path_points(network, path)), "total_cost": path.total_cost,
            "card": card("Contracted-only route", f"{peso(path.total_cost)}/ton",
                         rate_note(network.truck_name))}


# --------------------------------------------------------------
# SECTION: The whole payload (pure: no Streamlit calls)
# --------------------------------------------------------------
# Decides what is shown (a route or the resting network) and whose prices.
def build_payload(network, layer, plan, mst, outline, focus=None):
    """Everything ui/map3d.js draws, as one JSON-ready dict.

    network, mst: the planning truck's (the resting state). layer: 'all' |
    'contracted' | 'route'. plan: state.current_plan() or None; its own
    'network' (D-052) prices the routes and, while a route is shown, the
    corridors too, so their hover cards add up to the route. outline: land
    rings from load_outline. focus: hub name, resolved with network.find."""
    comparison = plan.get("comparison") if plan and layer == "route" else None
    cheapest = comparison.cheapest if comparison is not None else None
    if cheapest is not None and not cheapest.edges:
        cheapest = None                                  # nothing to draw
    cheapest_route, contracted_route, route_bounds, via, plan_id = None, None, None, None, None
    priced = network                                     # whose ₱/ton the hover cards show
    if cheapest is not None:
        priced = plan["network"]
        cheapest_route = cheapest_route_row(priced, cheapest)
        shown_points = path_points(network, cheapest)
        if not same_route(cheapest, comparison.contracted_only):
            contracted_route = contracted_route_row(priced, comparison.contracted_only)
            shown_points = shown_points + path_points(network, comparison.contracted_only)
        route_bounds = lon_lat_bounds(shown_points)
        plan_id = plan.get("plan_id")
        if plan.get("via") is not None:
            via = network.nodes[plan["via"]].name
    focus_info = network.find(focus) if focus else None
    return {
        "layer": layer,
        "plan_id": plan_id,
        "hubs": hub_rows(network, cheapest.node_indices if cheapest is not None else []),
        "corridors": corridor_rows(priced, mst),
        "cheapest_route": cheapest_route,
        "contracted_route": contracted_route,
        "via": via,
        "focus": focus_info.record.name if focus_info else None,
        "outline": [lon_lat_list(ring) for ring in outline],
        "bounds": {"network": lon_lat_bounds(network_points(network)), "route": route_bounds},
        "theme": dict(MAP3D_COLORS),
    }


# --------------------------------------------------------------
# SECTION: The drawing libraries, MapLibre GL JS and deck.gl (D-058, D-060)
# --------------------------------------------------------------
# Streamlit sends a component's code in the same message as its data, and it
# only re-uses a message the browser already has when nothing in it changed.
# So there are two components: the drawing libraries alone (3.6 MB, never
# changes, sent once, then replaced by a short reference) and our map (small).
UI_DIR = os.path.dirname(os.path.abspath(__file__))
VENDOR_DIR = os.path.join(UI_DIR, "vendor")
LIBRARY_FILE = os.path.join(VENDOR_DIR, "maplibre-gl.mjs")
WORKER_FILE = os.path.join(VENDOR_DIR, "maplibre-gl-worker.mjs")
MODEL_LIBRARY_FILE = os.path.join(VENDOR_DIR, "deck.gl-9.4.2.min.js")
LIBRARY_CSS_FILE = os.path.join(VENDOR_DIR, "maplibre-gl.css")
DRAWING_FILE = os.path.join(UI_DIR, "map3d.js")


def read_text(path):
    """The text of a code file that belongs to the 3D map."""
    with open(path, encoding="utf-8") as file:
        return file.read()


# MapLibre is two files: the library, and a worker that reads map tiles in the
# background. Both must be opened from an address, so the browser gives each
# text a temporary address of its own (a "blob:" URL). Nothing is downloaded.
# The worker's address is kept: every new map starts its workers from it.
# deck.gl (hub models) puts itself on the page as window.deck. If only deck.gl
# fails, the map still works and shows columns instead of models.
LIBRARY_LOADER_JS = """
const addressOf = (code) => URL.createObjectURL(new Blob([code], { type: "text/javascript" }));

if (!window.provisionLibrary) {
  window.provisionLibrary = { maplibre: null, css: null, failed: false };
  const libraryAddress = addressOf(LIBRARY_CODE);
  const modelsAddress = addressOf(MODEL_LIBRARY_CODE);
  const modelsLoaded = import(modelsAddress)
    .catch((error) => console.warn("3D map: no hub models", error));
  Promise.all([import(libraryAddress), modelsLoaded]).then(([maplibre]) => {
    maplibre.setWorkerUrl(addressOf(WORKER_CODE));
    const css = new CSSStyleSheet();
    css.replaceSync(LIBRARY_CSS);
    window.provisionLibrary.css = css;
    window.provisionLibrary.maplibre = maplibre;
  }).catch((error) => {
    console.error("3D map library", error);
    window.provisionLibrary.failed = true;
  }).finally(() => {
    URL.revokeObjectURL(libraryAddress);
    URL.revokeObjectURL(modelsAddress);
    window.dispatchEvent(new Event("provision-library-ready"));
  });
}
export default function () {}
"""


def library_js():
    """The loader above with the vendored files in front, as JS strings."""
    files = [("LIBRARY_CODE", LIBRARY_FILE), ("WORKER_CODE", WORKER_FILE),
             ("MODEL_LIBRARY_CODE", MODEL_LIBRARY_FILE), ("LIBRARY_CSS", LIBRARY_CSS_FILE)]
    strings = [f"const {name} = {json.dumps(read_text(path), ensure_ascii=False)};"
               for name, path in files]
    return "\n".join(strings) + LIBRARY_LOADER_JS


library_component = st.components.v2.component("provision_drawing_library", js=library_js())


def render_library():
    """Loads the drawing libraries into the page (invisible). The page keeps calling this
    after the first 3D view, even in 2D, so they are sent only once."""
    library_component(key="map3d_library", height=1)


# --------------------------------------------------------------
# SECTION: The component (registered once, when this file is imported)
# --------------------------------------------------------------
# Empty boxes that ui/map3d.js fills in, the map credit, and the four badge
# icons (drawn for this project, same meaning as the 2D icons). Buttons are
# real <button>s, so they work with the keyboard and screen readers.
MAP_HTML = """
<div class="map3d" role="region" aria-label="3D map of the Mindanao supply network">
  <div class="stage"></div>
  <div class="counter" hidden>
    <div class="counter-title">Cheapest route</div>
    <div class="counter-value"></div>
    <div class="counter-note"></div>
    <div class="counter-stops"></div>
  </div>
  <div class="spoken" role="status"></div>
  <div class="buttons">
    <button type="button" class="replay" hidden>Replay</button>
    <button type="button" class="pause" aria-pressed="false">Pause motion</button>
    <button type="button" class="reset">Reset view</button>
  </div>
  <div class="hover-card" hidden>
    <div class="hover-title"></div><div class="hover-line1"></div><div class="hover-line2"></div>
  </div>
  <div class="message">Loading the 3D map…</div>
  <div class="credit">
    <a href="https://openfreemap.org" target="_blank" rel="noopener">OpenFreeMap</a>
    <a href="https://www.openmaptiles.org/" target="_blank" rel="noopener">© OpenMapTiles</a>
    Data from <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a>
  </div>
  <div class="icons" aria-hidden="true">
    <svg data-type="Supplier" viewBox="0 0 16 16"><path d="M1 15V7l4 2.6V7l4 2.6V1.5h3.2L13 15z"/></svg>
    <svg data-type="Branch" viewBox="0 0 16 16"><path d="M2.4 1h11.2L15.5 6H.5zM2 7.2h12V15h-3.6v-5H7.4v5H2z"/></svg>
    <svg data-type="Depot" viewBox="0 0 16 16"><path d="M0 5.6 8 1l8 4.6V15h-2.6V7.8H2.6V15H0zM4 9.2h8v1.6H4zm0 2.7h8V15H4z"/></svg>
    <svg data-type="Project site" viewBox="0 0 16 16"><path d="M2 10.4a6 6 0 0 1 4-5.6V9h1V3h2v6h1V4.8a6 6 0 0 1 4 5.6zM.8 11.6h14.4v2H.8z"/></svg>
  </div>
</div>
"""

map_component = st.components.v2.component(
    "provision_map3d", html=MAP_HTML, css=map3d_css(), js=read_text(DRAWING_FILE))


def render_map3d(payload, height=540, key="main_map_3d"):
    """Show the payload. Returns the facility name of the hub clicked in this
    rerun, else None; the page resolves it with network.find()."""
    result = map_component(key=key, data=payload, height=height,
                           on_clicked_change=lambda: None)
    return result.clicked
