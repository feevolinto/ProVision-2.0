# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/gui.py
# Description: Tkinter window: control panels (Network, Contracted,
#              Route, Lookup, Settings), results box and the event
#              handlers that call the network and the algorithms.
# Group members: Feevol Into
# ==============================================================

import tkinter as tk
from tkinter import ttk

from src.canvas_view import CanvasView

# --------------------------------------------------------------
# SECTION: Constants
# --------------------------------------------------------------
WINDOW_TITLE = "Mindanao Construction Supply Network"
WINDOW_SIZE = "1340x680"          # fits a 1366x768 laptop screen
LEFT_PANEL_WIDTH = 460
RESULTS_FONT = "TkFixedFont"

# Delivery type radio label -> node type of the destinations (D-003)
DELIVERY_TYPES = [
    ("Branch restock", "Branch"),
    ("Project site", "Project site"),
]


# --------------------------------------------------------------
# SECTION: Backend (real core or fixtures)
# --------------------------------------------------------------
class Backend:
    """The network plus the four algorithm services the GUI calls.
    Normally filled from the real core (build_network, kruskal_mst,
    compare_routes, cheapest_supplier, order_total); with --fixtures
    from src.gui_fixtures instead."""

    def __init__(self, network, kruskal_mst, compare_routes,
                 cheapest_supplier, order_total, source_label):
        self.network = network
        self.kruskal_mst = kruskal_mst
        self.compare_routes = compare_routes
        self.cheapest_supplier = cheapest_supplier
        self.order_total = order_total
        self.source_label = source_label


def load_backend(data_dir="data", use_fixtures=False):
    """Imports are inside the function so the fixtures path never needs
    the real core modules and vice versa."""
    if use_fixtures:
        from src import gui_fixtures
        return Backend(gui_fixtures.build_fake_network(),
                       gui_fixtures.fake_kruskal_mst,
                       gui_fixtures.fake_compare_routes,
                       gui_fixtures.fake_cheapest_supplier,
                       gui_fixtures.fake_order_total,
                       "FIXTURES (fake data)")
    from src.network import build_network
    from src.kruskal import kruskal_mst
    from src.routing import compare_routes, cheapest_supplier, order_total
    return Backend(build_network(data_dir), kruskal_mst, compare_routes,
                   cheapest_supplier, order_total, f"real data: {data_dir}/")


# --------------------------------------------------------------
# SECTION: Pure logic (no Tkinter; unit-tested, web-portable)
# --------------------------------------------------------------
def destination_type_for(delivery_choice):
    """'Branch restock' -> 'Branch', 'Project site' -> 'Project site'."""
    for label, node_type in DELIVERY_TYPES:
        if label == delivery_choice:
            return node_type
    raise ValueError(f"Unknown delivery type: {delivery_choice}")


def names_of_type(network, node_type):
    """Facility names of one node type, alphabetical."""
    return sorted(network.nodes[i].name for i in network.indices_of_type(node_type))


def supplier_names(network):
    return names_of_type(network, "Supplier")


def destination_names(network, delivery_choice):
    """Destinations allowed for a delivery type (filtered dropdown)."""
    return names_of_type(network, destination_type_for(delivery_choice))


def parse_positive_number(text, field_name, default=None):
    """Turn entry text into a positive float. Blank -> default (if any)."""
    cleaned = text.strip().replace(",", "")
    if cleaned == "" and default is not None:
        return default
    try:
        value = float(cleaned)
    except ValueError:
        raise ValueError(f"{field_name} must be a number (got '{text}').")
    if not value > 0 or value == float("inf"):
        raise ValueError(f"{field_name} must be greater than 0.")
    return value


def parse_tons(text):
    """Order quantity; blank means 1 ton (SPEC §6.3)."""
    return parse_positive_number(text, "Order quantity (tons)", default=1.0)


def config_with_diesel(config, diesel_price):
    """A NEW config with only the diesel price changed (D-018: never
    edit the current one). Assumes the config class accepts its four
    fields as keyword arguments."""
    return type(config)(
        diesel_price_php_per_liter=diesel_price,
        truck_km_per_liter=config.truck_km_per_liter,
        other_cost_php_per_km=config.other_cost_php_per_km,
        payload_tons=config.payload_tons,
    )


def pick_sample_route(network, mst, compare_routes):
    """(supplier name, destination name, comparison) for the self-test.
    Prefers the first pair (alphabetical suppliers, then branches, then
    project sites) whose contracted-only route differs from the
    cheapest, so the comparison shows something; else the first pair.
    Names are resolved through network.find() like the GUI does."""
    first = None
    for supplier_name in supplier_names(network):
        for delivery_choice, _node_type in DELIVERY_TYPES:
            for destination_name in destination_names(network, delivery_choice):
                source = network.find(supplier_name).index
                target = network.find(destination_name).index
                comparison = compare_routes(network.graph, mst, source, target)
                if first is None:
                    first = (supplier_name, destination_name, comparison)
                if not same_route(comparison.cheapest, comparison.contracted_only):
                    return (supplier_name, destination_name, comparison)
    return first


def format_php(value):
    return f"₱{value:,.2f}"


def format_km(value):
    return f"{value:,.1f} km"


def format_tons(value):
    return f"{value:,.2f}".rstrip("0").rstrip(".")


def format_network_summary(network, source_label=""):
    graph = network.graph
    lines = [
        "NETWORK",
        f"Nodes:      {graph.node_count()}",
        f"Corridors:  {graph.edge_count()}",
        f"Connected:  {'yes' if graph.is_connected() else 'NO'}",
    ]
    for node_type, plural in (("Supplier", "Suppliers"), ("Branch", "Branches"),
                              ("Depot", "Depots"), ("Project site", "Project sites")):
        lines.append(f"  {plural + ':':<15}{len(network.indices_of_type(node_type))}")
    lines.append(f"Diesel:     {format_php(network.config.diesel_price_php_per_liter)}/L")
    if source_label:
        lines.append(f"Data:       {source_label}")
    return lines


def format_mst(graph, mst):
    lines = [f"CONTRACTED CORRIDORS (Kruskal MST): {len(mst.edges)} of {graph.edge_count()}"]
    for edge in mst.edges:
        lines.append(f"  {graph.name_of(edge.u)} – {graph.name_of(edge.v)}")
        lines.append(f"      {format_php(edge.weight)}/ton, {format_km(edge.distance_km)}")
    lines.append(f"Total network cost: {format_php(mst.total_cost)}/ton (sum of corridor costs)")
    lines.append(f"Total length:       {format_km(mst.total_distance_km)}")
    return lines


def format_path_lines(graph, path):
    """One line per leg: 'A → B   ₱x/ton, y km'."""
    lines = []
    indices = path.node_indices
    for leg in range(len(path.edges)):
        edge = path.edges[leg]
        lines.append(f"  {leg + 1}. {graph.name_of(indices[leg])} → {graph.name_of(indices[leg + 1])}")
        lines.append(f"      {format_php(edge.weight)}/ton, {format_km(edge.distance_km)}")
    return lines


def same_route(path_a, path_b):
    return list(path_a.node_indices) == list(path_b.node_indices)


def format_route_result(graph, comparison, tons, order_total_value):
    cheapest = comparison.cheapest
    source = graph.name_of(cheapest.node_indices[0])
    target = graph.name_of(cheapest.node_indices[-1])
    lines = [f"CHEAPEST ROUTE: {source} → {target}"]
    lines += format_path_lines(graph, cheapest)
    lines.append(f"Total: {format_php(cheapest.total_cost)}/ton, {format_km(cheapest.total_distance_km)}")
    lines.append(f"Order: {format_tons(tons)} tons × {format_php(cheapest.total_cost)}/ton"
                 f" = {format_php(order_total_value)} total")
    lines.append("")
    contracted = comparison.contracted_only
    lines.append(f"Using contracted corridors only: {format_php(contracted.total_cost)}/ton"
                 f" (+{format_php(comparison.extra_cost)}, +{comparison.extra_percent:.1f}%)")
    if same_route(cheapest, contracted):
        lines.append("  Same route: every leg is already a contracted corridor.")
    else:
        lines.append("  Contracted-only route (dashed on map):")
        lines += format_path_lines(graph, contracted)
        lines.append(f"  {format_km(contracted.total_distance_km)}")
    return lines


def format_supplier_ranking(graph, destination_index, ranking, tons, order_total_fn):
    lines = [f"CHEAPEST SUPPLIER for {graph.name_of(destination_index)}",
             f"(order of {format_tons(tons)} tons)"]
    rank = 1
    for supplier_index, path in ranking:
        lines.append(f"  {rank}. {graph.name_of(supplier_index)}")
        lines.append(f"      {format_php(path.total_cost)}/ton, {format_km(path.total_distance_km)},"
                     f" {format_php(order_total_fn(path, tons))} total")
        rank += 1
    if not ranking:
        lines.append("  No supplier can reach this destination.")
    return lines


def format_lookup(info, location):
    """Lookup result. `location` = lookup.locate(name) -> (bucket, position)."""
    record = info.record
    lines = [
        "NODE LOOKUP (hash table)",
        f"Name:       {record.name}",
        f"Type:       {record.node_type}",
        f"Location:   {record.city}, {record.province}",
        f"Materials:  {', '.join(record.materials)}",
        f"Capacity:   {record.stock_capacity_tons:,.0f} tons",
        f"Graph index: {info.index}",
    ]
    if location is not None:
        lines.append(f"Bucket {location[0]}, position {location[1]} in its chain")
    return lines


# --------------------------------------------------------------
# SECTION: Application window
# --------------------------------------------------------------
class SupplyNetworkApp:
    def __init__(self, root, backend):
        self.root = root
        self.backend = backend
        self.network = backend.network
        self.mst = None
        self.last_route = None          # (supplier name, destination name, tons)

        root.title(f"{WINDOW_TITLE}  [{backend.source_label}]")
        root.geometry(WINDOW_SIZE)
        root.minsize(1100, 600)

        self._build_layout()
        self.view = CanvasView(self.canvas, self.network)
        self.view.draw_network()
        self.show_results(format_network_summary(self.network, backend.source_label))

    # ---- layout -----------------------------------------------
    def _build_layout(self):
        left = ttk.Frame(self.root, width=LEFT_PANEL_WIDTH, padding=6)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)

        self.notebook = ttk.Notebook(left)
        self.notebook.pack(side="top", fill="x")
        self._build_network_tab()
        self._build_contracted_tab()
        self._build_route_tab()
        self._build_lookup_tab()
        self._build_settings_tab()

        ttk.Label(left, text="Results").pack(side="top", anchor="w", pady=(8, 2))
        results_frame = ttk.Frame(left)
        results_frame.pack(side="top", fill="both", expand=True)
        scrollbar = ttk.Scrollbar(results_frame, orient="vertical")
        self.results_text = tk.Text(results_frame, wrap="word", font=RESULTS_FONT,
                                    height=12, yscrollcommand=scrollbar.set)
        scrollbar.config(command=self.results_text.yview)
        scrollbar.pack(side="right", fill="y")
        self.results_text.pack(side="left", fill="both", expand=True)
        self.results_text.config(state="disabled")

        self.canvas = tk.Canvas(self.root, background="white", highlightthickness=0,
                                width=900, height=680)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.bind("<Configure>", self.on_canvas_resized)
        self.canvas.bind("<Button-1>", self.on_canvas_clicked)

    def _new_tab(self, title):
        frame = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(frame, text=title)
        return frame

    def _build_network_tab(self):
        tab = self._new_tab("Network")
        ttk.Label(tab, text="All suppliers, branches, depots and project\n"
                            "sites with every road corridor.").pack(anchor="w")
        ttk.Label(tab, text="Edge labels show:").pack(anchor="w", pady=(8, 0))
        self.label_mode = tk.StringVar(value="cost")
        ttk.Radiobutton(tab, text="Cost (₱/ton)", value="cost", variable=self.label_mode,
                        command=self.on_label_mode_changed).pack(anchor="w")
        ttk.Radiobutton(tab, text="Distance (km)", value="km", variable=self.label_mode,
                        command=self.on_label_mode_changed).pack(anchor="w")
        buttons = ttk.Frame(tab)
        buttons.pack(anchor="w", pady=(8, 0))
        ttk.Button(buttons, text="Show summary",
                   command=self.on_summary_clicked).pack(side="left")
        ttk.Button(buttons, text="Clear highlights",
                   command=self.on_clear_clicked).pack(side="left", padx=(6, 0))

    def _build_contracted_tab(self):
        tab = self._new_tab("Contracted")
        ttk.Label(tab, text="Kruskal's MST picks the corridors to put under\n"
                            "long-term contract: every location connected\n"
                            "at the lowest total network cost.").pack(anchor="w")
        buttons = ttk.Frame(tab)
        buttons.pack(anchor="w", pady=(8, 0))
        ttk.Button(buttons, text="Compute contracted network",
                   command=self.on_compute_mst_clicked).pack(side="left")
        ttk.Button(buttons, text="Clear",
                   command=self.on_clear_clicked).pack(side="left", padx=(6, 0))

    def _build_route_tab(self):
        tab = self._new_tab("Route")
        tab.columnconfigure(1, weight=1)

        ttk.Label(tab, text="Supplier:").grid(row=0, column=0, sticky="w")
        self.supplier_var = tk.StringVar()
        self.supplier_box = ttk.Combobox(tab, textvariable=self.supplier_var,
                                         state="readonly", width=26)
        self.supplier_box.grid(row=0, column=1, sticky="ew", pady=2)

        ttk.Label(tab, text="Delivery type:").grid(row=1, column=0, sticky="nw")
        self.delivery_var = tk.StringVar(value=DELIVERY_TYPES[0][0])
        radios = ttk.Frame(tab)
        radios.grid(row=1, column=1, sticky="w")
        for label, _node_type in DELIVERY_TYPES:
            ttk.Radiobutton(radios, text=label, value=label, variable=self.delivery_var,
                            command=self.on_delivery_type_changed).pack(side="left", padx=(0, 8))

        ttk.Label(tab, text="Destination:").grid(row=2, column=0, sticky="w")
        self.destination_var = tk.StringVar()
        self.destination_box = ttk.Combobox(tab, textvariable=self.destination_var,
                                            state="readonly", width=26)
        self.destination_box.grid(row=2, column=1, sticky="ew", pady=2)

        ttk.Label(tab, text="Order (tons):").grid(row=3, column=0, sticky="w")
        self.tons_var = tk.StringVar(value="1")
        ttk.Entry(tab, textvariable=self.tons_var, width=10).grid(row=3, column=1,
                                                                   sticky="w", pady=2)

        ttk.Button(tab, text="Find cheapest route",
                   command=self.on_find_route_clicked).grid(row=4, column=0, columnspan=2,
                                                            sticky="ew", pady=(8, 2))
        ttk.Button(tab, text="Find cheapest supplier for this destination",
                   command=self.on_find_supplier_clicked).grid(row=5, column=0, columnspan=2,
                                                               sticky="ew")
        self._refresh_route_choices()

    def _build_lookup_tab(self):
        tab = self._new_tab("Lookup")
        ttk.Label(tab, text="Type a facility name (any case/spacing),\n"
                            "or click a node on the map.").pack(anchor="w")
        row = ttk.Frame(tab)
        row.pack(fill="x", pady=(8, 0))
        self.lookup_var = tk.StringVar()
        entry = ttk.Entry(row, textvariable=self.lookup_var)
        entry.pack(side="left", fill="x", expand=True)
        entry.bind("<Return>", self.on_lookup_clicked)
        ttk.Button(row, text="Look up", command=self.on_lookup_clicked).pack(side="left",
                                                                             padx=(6, 0))

    def _build_settings_tab(self):
        tab = self._new_tab("Settings")
        config = self.network.config
        ttk.Label(tab, text="Diesel price (₱/L):").grid(row=0, column=0, sticky="w")
        self.diesel_var = tk.StringVar(value=f"{config.diesel_price_php_per_liter:.2f}")
        diesel_entry = ttk.Entry(tab, textvariable=self.diesel_var, width=10)
        diesel_entry.grid(row=0, column=1, sticky="w", pady=2)
        diesel_entry.bind("<Return>", self.on_recompute_clicked)
        ttk.Button(tab, text="Recompute", command=self.on_recompute_clicked).grid(
            row=0, column=2, padx=(6, 0))
        self.settings_info = ttk.Label(tab, justify="left")
        self.settings_info.grid(row=1, column=0, columnspan=3, sticky="w", pady=(8, 0))
        self._refresh_settings_info()

    # ---- helpers ----------------------------------------------
    def show_results(self, lines):
        self.results_text.config(state="normal")
        self.results_text.delete("1.0", "end")
        self.results_text.insert("end", "\n".join(lines))
        self.results_text.config(state="disabled")

    def show_error(self, message):
        self.show_results([f"Error: {message}"])

    def _refresh_route_choices(self):
        suppliers = supplier_names(self.network)
        self.supplier_box["values"] = suppliers
        if self.supplier_var.get() not in suppliers:
            self.supplier_var.set(suppliers[0] if suppliers else "")
        self._refresh_destinations()

    def _refresh_destinations(self):
        destinations = destination_names(self.network, self.delivery_var.get())
        self.destination_box["values"] = destinations
        if self.destination_var.get() not in destinations:
            self.destination_var.set(destinations[0] if destinations else "")

    def _refresh_settings_info(self):
        config = self.network.config
        self.settings_info.config(text=(
            f"Truck efficiency: {config.truck_km_per_liter:g} km/L\n"
            f"Other costs: {format_php(config.other_cost_php_per_km)}/km\n"
            f"Payload: {config.payload_tons:g} tons\n\n"
            "Recompute builds a new re-weighted network,\n"
            "then recomputes the MST and the last route."))

    def _resolve(self, name, role):
        """Every selected/typed name goes through the hash table."""
        info = self.network.find(name)
        if info is None:
            raise ValueError(f"{role} '{name}' not found.")
        return info

    def _ensure_mst(self):
        if self.mst is None:
            self.mst = self.backend.kruskal_mst(self.network.graph)
        return self.mst

    def _run_route(self, supplier_name, destination_name, tons):
        source = self._resolve(supplier_name, "Supplier").index
        target = self._resolve(destination_name, "Destination").index
        if source == target:
            raise ValueError("Supplier and destination are the same.")
        comparison = self.backend.compare_routes(self.network.graph, self._ensure_mst(),
                                                 source, target)
        total = self.backend.order_total(comparison.cheapest, tons)
        self.view.clear_highlights()
        self.view.highlight_path(comparison.cheapest, "route")
        if not same_route(comparison.cheapest, comparison.contracted_only):
            self.view.highlight_path(comparison.contracted_only, "contracted")
        self.last_route = (supplier_name, destination_name, tons)
        return format_route_result(self.network.graph, comparison, tons, total)

    # ---- event handlers ---------------------------------------
    def on_canvas_resized(self, event):
        self.view.resize(event.width, event.height)

    def on_label_mode_changed(self):
        self.view.set_label_mode(self.label_mode.get())

    def on_summary_clicked(self):
        self.show_results(format_network_summary(self.network, self.backend.source_label))

    def on_clear_clicked(self):
        self.view.clear_highlights()
        self.show_results(format_network_summary(self.network, self.backend.source_label))

    def on_compute_mst_clicked(self):
        try:
            mst = self._ensure_mst()
        except Exception as error:
            self.show_error(error)
            return
        self.view.clear_highlights()
        self.view.highlight_mst(mst)
        self.show_results(format_mst(self.network.graph, mst))

    def on_delivery_type_changed(self):
        self._refresh_destinations()

    def on_find_route_clicked(self):
        try:
            tons = parse_tons(self.tons_var.get())
            lines = self._run_route(self.supplier_var.get(), self.destination_var.get(), tons)
        except Exception as error:
            self.show_error(error)
            return
        self.show_results(lines)

    def on_find_supplier_clicked(self):
        try:
            tons = parse_tons(self.tons_var.get())
            destination = self._resolve(self.destination_var.get(), "Destination").index
            suppliers = self.network.indices_of_type("Supplier")
            ranking = self.backend.cheapest_supplier(self.network.graph, destination, suppliers)
        except Exception as error:
            self.show_error(error)
            return
        self.view.clear_highlights()
        if ranking:
            self.view.highlight_path(ranking[0][1], "route")
            self.supplier_var.set(self.network.graph.name_of(ranking[0][0]))
        self.show_results(format_supplier_ranking(self.network.graph, destination, ranking,
                                                  tons, self.backend.order_total))

    def on_lookup_clicked(self, event=None):
        name = self.lookup_var.get()
        info = self.network.find(name)
        if info is None:
            self.show_results([f"'{name.strip()}' is not in the hash table.",
                               "Check the spelling (case and extra spaces are ignored)."])
            return
        self.view.select_node(info.index)
        self.show_results(format_lookup(info, self.network.lookup.locate(info.record.name)))

    def on_canvas_clicked(self, event):
        index = self.view.node_at(event.x, event.y)
        if index is None:
            return
        self.lookup_var.set(self.network.nodes[index].name)
        self.notebook.select(3)           # Lookup tab
        self.on_lookup_clicked()

    def on_recompute_clicked(self, event=None):
        try:
            price = parse_positive_number(self.diesel_var.get(), "Diesel price")
            new_config = config_with_diesel(self.network.config, price)
            self.network = self.network.reweighted(new_config)    # D-018: new network
            self.mst = None
            self.view.set_network(self.network)
            self.view.clear_highlights()
            lines = [f"Diesel price set to {format_php(price)}/L. Weights recomputed.", ""]
            mst = self._ensure_mst()
            lines.append(f"New contracted network cost: {format_php(mst.total_cost)}/ton")
            if self.last_route is not None:
                lines.append("")
                lines += self._run_route(*self.last_route)
            else:
                self.view.highlight_mst(mst)
        except Exception as error:
            self.show_error(error)
            return
        self._refresh_settings_info()
        self.show_results(lines)


# --------------------------------------------------------------
# SECTION: Entry point
# --------------------------------------------------------------
def run_app(data_dir="data", use_fixtures=False, backend=None):
    if backend is None:
        backend = load_backend(data_dir, use_fixtures)
    root = tk.Tk()
    SupplyNetworkApp(root, backend)
    root.mainloop()
