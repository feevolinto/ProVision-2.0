# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/canvas_view.py
# Description: Draws the network on a Tkinter Canvas: lat/lon
#              projection, node shapes by type, edge labels, legend,
#              and highlights for the MST, routes and Kruskal steps.
# Group members: Feevol Into
# ==============================================================
#
# This file only calls methods on the canvas object it is given
# (create_line, create_text, ...), so it needs no tkinter import.
# The projection and hit-test maths are plain functions at the top so
# they can be unit-tested and copied to a web front end (D-018).

import math

# --------------------------------------------------------------
# SECTION: Visual style (SPEC §8)
# --------------------------------------------------------------
NODE_RADIUS = 9
MAP_PADDING = 60
CLICK_RADIUS = 14
LABEL_FONT = ("Helvetica", 9)
EDGE_LABEL_FONT = ("Helvetica", 8)
TITLE_FONT = ("Helvetica", 10, "bold")

NODE_STYLES = [
    # (node_type, shape, fill colour, legend text)
    ("Supplier", "square", "#1f5fbf", "Supplier"),
    ("Branch", "circle", "#2e9d48", "Branch"),
    ("Depot", "diamond", "#f08c00", "Depot"),
    ("Project site", "triangle", "#d62828", "Project site"),
]

EDGE_COLOUR = "#b8b8b8"
EDGE_DIMMED_COLOUR = "#e4e4e4"
EDGE_LABEL_COLOUR = "#555555"
MST_COLOUR = "#009688"            # thick teal
ROUTE_COLOUR = "#d0108a"          # thick magenta with arrows
CONTRACTED_COLOUR = "#00585a"     # dashed dark teal
REJECTED_COLOUR = "#e07070"
CURRENT_STEP_COLOUR = "#ffb000"
SELECTED_COLOUR = "#222222"


# --------------------------------------------------------------
# SECTION: Projection maths (pure functions)
# --------------------------------------------------------------
def compute_bounds(lat_lon_points):
    """(min_lat, max_lat, min_lon, max_lon) of a list of (lat, lon)."""
    lats = [point[0] for point in lat_lon_points]
    lons = [point[1] for point in lat_lon_points]
    return (min(lats), max(lats), min(lons), max(lons))


def project_point(lat, lon, bounds, width, height, padding=MAP_PADDING):
    """Map (lat, lon) to canvas (x, y).

    Longitude grows to the right, latitude grows upwards (so y is
    inverted). One scale is used for both axes so the island keeps its
    shape, and the map is centred in the free space.
    """
    min_lat, max_lat, min_lon, max_lon = bounds
    lon_span = max(max_lon - min_lon, 1e-9)
    lat_span = max(max_lat - min_lat, 1e-9)
    usable_width = max(width - 2 * padding, 1)
    usable_height = max(height - 2 * padding, 1)
    scale = min(usable_width / lon_span, usable_height / lat_span)
    offset_x = padding + (usable_width - lon_span * scale) / 2
    offset_y = padding + (usable_height - lat_span * scale) / 2
    x = offset_x + (lon - min_lon) * scale
    y = offset_y + (max_lat - lat) * scale
    return (x, y)


def nearest_node(positions, x, y, radius=CLICK_RADIUS):
    """Index of the node closest to (x, y) within radius, else None."""
    best_index = None
    best_distance = radius
    for index in range(len(positions)):
        node_x, node_y = positions[index]
        distance = math.hypot(node_x - x, node_y - y)
        if distance <= best_distance:
            best_index = index
            best_distance = distance
    return best_index


def edge_key(edge):
    """(smaller index, larger index): identifies a corridor even after
    the network is re-weighted and new Edge objects are created."""
    return (min(edge.u, edge.v), max(edge.u, edge.v))


def edge_label_text(edge, mode):
    """Label shown at an edge midpoint: '₱123.45/t' or '55 km'."""
    if mode == "km":
        return f"{edge.distance_km:,.0f} km"
    return f"₱{edge.weight:,.2f}/t"


def shorten_segment(x1, y1, x2, y2, gap):
    """Pull both ends of a segment in by `gap` pixels (so arrowheads
    stop at the edge of the node shape instead of under it)."""
    length = math.hypot(x2 - x1, y2 - y1)
    if length <= 2 * gap:
        return (x1, y1, x2, y2)
    dx = (x2 - x1) / length * gap
    dy = (y2 - y1) / length * gap
    return (x1 + dx, y1 + dy, x2 - dx, y2 - dy)


def style_for_type(node_type):
    for style in NODE_STYLES:
        if style[0] == node_type:
            return style
    return (node_type, "circle", "#777777", node_type)


# --------------------------------------------------------------
# SECTION: CanvasView class
# --------------------------------------------------------------
class CanvasView:
    """Keeps the current highlight state and redraws the whole map
    from it. Redrawing everything is simple and fast for 15 nodes."""

    def __init__(self, canvas, network):
        self.canvas = canvas
        self.network = network
        self.width = 900
        self.height = 700
        self.label_mode = "cost"        # "cost" (₱/ton) or "km"
        self.positions = []             # positions[i] = (x, y) of node i
        self.mst_keys = None            # edge keys of the MST, or None
        self.kruskal_view = None        # (step_index, mst) or None
        self.paths = []                 # list of (path, style)
        self.selected_node = None

    # ---- state setters ----------------------------------------
    def set_network(self, network):
        """Used after a diesel-price change (new re-weighted network)."""
        self.network = network
        self.draw_network()

    def resize(self, width, height):
        self.width = width
        self.height = height
        self.draw_network()

    def set_label_mode(self, mode):
        self.label_mode = mode
        self.draw_network()

    def select_node(self, index):
        self.selected_node = index
        self.draw_network()

    # ---- interface methods (INTERFACES §11) -------------------
    def highlight_mst(self, mst):
        self.kruskal_view = None
        self.mst_keys = [edge_key(edge) for edge in mst.edges]
        self.draw_network()

    def highlight_path(self, path, style="route"):
        self.paths.append((path, style))
        self.draw_network()

    def show_kruskal_step(self, step_index, mst):
        self.mst_keys = None
        self.kruskal_view = (step_index, mst)
        self.draw_network()

    def clear_highlights(self):
        self.mst_keys = None
        self.kruskal_view = None
        self.paths = []
        self.selected_node = None
        self.draw_network()

    def node_at(self, x, y):
        return nearest_node(self.positions, x, y)

    def draw_network(self):
        self.canvas.delete("all")
        self._compute_positions()
        self._draw_edges()
        for path, style in self.paths:
            self._draw_path(path, style)
        self._draw_nodes()
        self._draw_legend()

    # ---- drawing helpers --------------------------------------
    def _compute_positions(self):
        nodes = self.network.nodes
        if not nodes:
            self.positions = []
            return
        bounds = compute_bounds([(node.lat, node.lon) for node in nodes])
        self.positions = [project_point(node.lat, node.lon, bounds,
                                        self.width, self.height)
                          for node in nodes]

    def _edge_style(self, edge):
        """(colour, width, dash, label colour) for one corridor."""
        key = edge_key(edge)
        if self.kruskal_view is not None:
            step_index, mst = self.kruskal_view
            for index in range(min(step_index + 1, len(mst.steps))):
                step = mst.steps[index]
                if edge_key(step.edge) != key:
                    continue
                if index == step_index:
                    return (CURRENT_STEP_COLOUR, 6, None, "#000000")
                if step.accepted:
                    return (MST_COLOUR, 5, None, EDGE_LABEL_COLOUR)
                return (REJECTED_COLOUR, 2, (4, 4), REJECTED_COLOUR)
            return (EDGE_DIMMED_COLOUR, 2, None, "#aaaaaa")
        if self.mst_keys is not None:
            if key in self.mst_keys:
                return (MST_COLOUR, 5, None, EDGE_LABEL_COLOUR)
            return (EDGE_DIMMED_COLOUR, 2, None, "#aaaaaa")
        return (EDGE_COLOUR, 2, None, EDGE_LABEL_COLOUR)

    def _draw_edges(self):
        for edge in self.network.graph.edge_list():
            x1, y1 = self.positions[edge.u]
            x2, y2 = self.positions[edge.v]
            colour, width, dash, label_colour = self._edge_style(edge)
            if dash:
                self.canvas.create_line(x1, y1, x2, y2, fill=colour,
                                        width=width, dash=dash)
            else:
                self.canvas.create_line(x1, y1, x2, y2, fill=colour,
                                        width=width)
            self._draw_edge_label(edge, (x1 + x2) / 2, (y1 + y2) / 2,
                                  label_colour)

    def _draw_edge_label(self, edge, x, y, colour):
        text_id = self.canvas.create_text(x, y, text=edge_label_text(edge, self.label_mode),
                                          fill=colour, font=EDGE_LABEL_FONT)
        box = self.canvas.bbox(text_id)
        if box:
            background = self.canvas.create_rectangle(box[0] - 2, box[1] - 1,
                                                      box[2] + 2, box[3] + 1,
                                                      fill="white", outline="")
            self.canvas.tag_raise(text_id, background)

    def _draw_path(self, path, style):
        if style == "contracted":
            colour, width, dash = CONTRACTED_COLOUR, 3, (8, 5)
        else:
            colour, width, dash = ROUTE_COLOUR, 6, None
        indices = path.node_indices
        for leg in range(len(indices) - 1):
            x1, y1 = self.positions[indices[leg]]
            x2, y2 = self.positions[indices[leg + 1]]
            x1, y1, x2, y2 = shorten_segment(x1, y1, x2, y2, NODE_RADIUS + 2)
            if dash:
                self.canvas.create_line(x1, y1, x2, y2, fill=colour, width=width,
                                        dash=dash, arrow="last", arrowshape=(12, 14, 5))
            else:
                self.canvas.create_line(x1, y1, x2, y2, fill=colour, width=width,
                                        arrow="last", arrowshape=(14, 16, 6))

    def _draw_shape(self, shape, x, y, r, fill, outline="white", width=1):
        if shape == "square":
            return self.canvas.create_rectangle(x - r, y - r, x + r, y + r,
                                                fill=fill, outline=outline, width=width)
        if shape == "diamond":
            points = [x, y - r - 2, x + r + 2, y, x, y + r + 2, x - r - 2, y]
            return self.canvas.create_polygon(points, fill=fill,
                                              outline=outline, width=width)
        if shape == "triangle":
            points = [x, y - r - 2, x + r + 2, y + r, x - r - 2, y + r]
            return self.canvas.create_polygon(points, fill=fill,
                                              outline=outline, width=width)
        return self.canvas.create_oval(x - r, y - r, x + r, y + r,
                                       fill=fill, outline=outline, width=width)

    def _draw_nodes(self):
        for index in range(len(self.network.nodes)):
            node = self.network.nodes[index]
            x, y = self.positions[index]
            _type, shape, colour, _legend = style_for_type(node.node_type)
            if index == self.selected_node:
                self.canvas.create_oval(x - NODE_RADIUS - 7, y - NODE_RADIUS - 7,
                                        x + NODE_RADIUS + 7, y + NODE_RADIUS + 7,
                                        outline=SELECTED_COLOUR, width=3)
            self._draw_shape(shape, x, y, NODE_RADIUS, colour)
            self.canvas.create_text(x, y + NODE_RADIUS + 9, text=node.name,
                                    fill="#222222", font=LABEL_FONT)

    def _draw_legend(self):
        # Top-left corner: open sea north of the Zamboanga peninsula.
        rows = len(NODE_STYLES) + 3
        x, y = 16, 18
        self.canvas.create_rectangle(x - 8, y - 12, x + 180, y + 22 * rows + 12,
                                     fill="#fafafa", outline="#cccccc")
        self.canvas.create_text(x, y, text="Legend", anchor="w", font=TITLE_FONT)
        for _type, shape, colour, text in NODE_STYLES:
            y += 22
            self._draw_shape(shape, x + 10, y, 7, colour)
            self.canvas.create_text(x + 28, y, text=text, anchor="w", font=LABEL_FONT)
        line_styles = [
            ("Contracted (MST)", MST_COLOUR, 5, None),
            ("Cheapest route", ROUTE_COLOUR, 5, None),
            ("Contracted-only route", CONTRACTED_COLOUR, 3, (8, 5)),
        ]
        for text, colour, width, dash in line_styles:
            y += 22
            if dash:
                self.canvas.create_line(x, y, x + 20, y, fill=colour, width=width, dash=dash)
            else:
                self.canvas.create_line(x, y, x + 20, y, fill=colour, width=width)
            self.canvas.create_text(x + 28, y, text=text, anchor="w", font=LABEL_FONT)
