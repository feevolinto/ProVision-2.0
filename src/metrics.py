# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/metrics.py
# Description: Overview KPIs for the dashboard (D-032): size of the
#              network, cost of all corridors vs the contracted (MST)
#              network, and the savings between them.
# Group members: Feevol Into
# ==============================================================
"""Headline numbers (KPIs) for the dashboard.

Layer: core (standard library only, no dict/set).
Called by: streamlit_app.py and ui/network_plan.py (stat strip) and
main.py --selftest.

Key idea: compare the cost of contracting every corridor with the cost
of contracting only the MST corridors; the difference is the saving
the MST gives. One read-only pass over the edge list, no searching.
"""


# --------------------------------------------------------------
# SECTION: Result class
# --------------------------------------------------------------
# A plain-number container the UI can display directly.
class NetworkKpis:
    """Plain numbers only, so serializers/UI can show them directly.

    All money values are PHP per ton, rounded to 2 dp; see the inline
    comments in __init__ for what each attribute means.
    """

    def __init__(self, node_count, corridor_count, all_corridors_cost,
                 contracted_cost, savings, savings_percent,
                 average_cost_per_ton, contracted_km):
        """Store each KPI as a plain attribute (no computation here)."""
        self.node_count = node_count
        self.corridor_count = corridor_count
        self.all_corridors_cost = all_corridors_cost      # sum of every corridor's PHP/ton
        self.contracted_cost = contracted_cost            # MST total PHP/ton
        self.savings = savings                            # all - contracted
        self.savings_percent = savings_percent            # savings / all * 100
        self.average_cost_per_ton = average_cost_per_ton  # mean corridor weight
        self.contracted_km = contracted_km                # MST total km


# --------------------------------------------------------------
# SECTION: KPI computation
# --------------------------------------------------------------
# Sums the corridor weights once and derives every KPI from that sum
# and the MST totals Kruskal already computed.
def compute_kpis(graph, mst):
    """Compute the dashboard KPIs for a network and its MST.
    Read-only: the graph and the MST result are not changed.

    How:
      1. Count the corridors and add up all their weights.
      2. Take the contracted cost and km straight from the MSTResult.
      3. savings = all - contracted; savings_percent and the average
         weight are guarded so an empty or zero-cost graph gives 0
         instead of a division error.

    Parameters: graph - object with edge_list() and node_count();
        mst - MSTResult for that graph.
    Returns: NetworkKpis. Time: O(E).
    """
    edges = graph.edge_list()
    corridor_count = len(edges)

    # One pass over all corridors: running sum of weights.
    all_cost = 0.0
    for edge in edges:
        all_cost += edge.weight

    contracted_cost = mst.total_cost
    # The MST is a subset of the corridors and weights are >= 0,
    # so savings is never negative; max() guards rounding noise.
    savings = max(0.0, all_cost - contracted_cost)

    # Guards: no corridors or zero total cost -> 0, not a division error.
    if all_cost > 0:
        savings_percent = savings / all_cost * 100
    else:
        savings_percent = 0.0
    if corridor_count > 0:
        average = all_cost / corridor_count
    else:
        average = 0.0

    return NetworkKpis(
        graph.node_count(),
        corridor_count,
        round(all_cost, 2),
        round(contracted_cost, 2),
        round(savings, 2),
        round(savings_percent, 2),
        round(average, 2),
        round(mst.total_distance_km, 2),
    )
