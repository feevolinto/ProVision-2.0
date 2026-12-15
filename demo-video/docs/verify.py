"""Recheck the film's numerical examples against ProVision's local files.

Run with .venv/bin/python demo-video/docs/verify.py from the repository root.
All edits are made in memory. A failed check means the corresponding scene
and voice line need review before a new render.
"""
import io
import sys
from dataclasses import replace
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.cost_model import leg_breakdowns
from src.metrics import compute_kpis
from src.network import build_network
from src.planner import plan_delivery, planning_mst, recommend_truck
from src.routing import cheapest_supplier
from src.serializers import mst_to_json, plan_to_json, rate_tables_to_json
from ui.logic import (bucket_summary, contracted_csv_rows, non_empty_bucket_rows,
                      rate_tables_zip_bytes, validate_rate_tables)


def check(label, observed, expected):
    """Print an expected/observed comparison that also runs in optimized Python."""
    if observed != expected:
        raise ValueError(f"{label} expected {expected!r}, observed {observed!r}")
    print(f"PASS  {label} = {observed}")


def audit():
    """Check all numbered examples with the same planner used by the dashboard."""
    net = build_network(str(ROOT / "data"))
    graph, rates, config = net.graph, net.rates, net.config
    check("network", (graph.node_count(), graph.edge_count(), graph.is_connected()),
          (15, 22, True))
    check("supplier, branch, depot, site",
          [len(net.indices_of_type(t)) for t in ["Supplier", "Branch", "Depot", "Project site"]],
          [3, 5, 3, 4])
    check("verified distances", sum(edge.verified for edge in net.edges), 0)
    check("road geometries", sum(bool(shape) for shape in net.shapes), 22)
    check("assumptions", (config.planning_truck, config.diesel_price_php_per_liter,
                          config.average_speed_kph, config.driving_hours_per_day),
          ("10-wheeler", 60, 40, 10))
    mst = planning_mst(net, config, rates)
    kpis = compute_kpis(graph, mst)
    check("MST", (len(mst.edges), len(mst.steps), mst.total_cost, mst.total_distance_km),
          (14, 22, 4278.61, 1805))
    check("all weights and savings %", (kpis.all_corridors_cost, round(kpis.savings_percent, 1)),
          (8623.32, 50.4))
    check("cycle steps", [i for i, step in enumerate(mst.steps, 1) if not step.accepted],
          [11, 14, 15, 17, 18, 19, 21, 22])
    source = net.find("Davao Main Supply").index
    target = net.find("Butuan Branch").index
    truck = config.planning_truck
    options = recommend_truck(net, config, rates, source, None, target, 20)
    check("truck ranking",
          [(o.truck_type, o.breakdown.trips, round(o.breakdown.total_cost, 2)) for o in options],
          [("Trailer", 1, 15200), ("10-wheeler", 2, 22885.71), ("6-wheeler", 3, 23700)])
    plan = plan_delivery(net, config, rates, source, None, target, 20, truck)
    bill, comparison = plan.breakdown, plan.comparison
    check("default route", [graph.name_of(i) for i in comparison.cheapest.node_indices],
          ["Davao Main Supply", "Tagum Branch", "Butuan Branch"])
    check("km, trips, days/trip", (bill.route_km, bill.trips, bill.trip_days), (300, 2, 1))
    check("fuel, crew, maintenance, fees, total, cost/ton",
          [round(v, 2) for v in (bill.fuel_cost, bill.crew_cost, bill.maintenance_cost,
                                 bill.tolls_fees_cost, bill.total_cost, bill.cost_per_ton)],
          [10285.71, 6600, 5400, 600, 22885.71, 1144.29])
    check("open, contracted weight, premium %",
          (comparison.cheapest.total_cost, comparison.contracted_only.total_cost,
           comparison.extra_percent), (707.86, 1096.18, 54.86))
    legs = leg_breakdowns(comparison.cheapest.edges, net, 20, truck, rates, config)
    check("leg total before display rounding", round(sum(b.total_cost for b in legs), 2), 22885.71)
    winner, _ = cheapest_supplier(graph, target, net.indices_of_type("Supplier"))[0]
    check("alternative supplier", graph.name_of(winner), "Cagayan de Oro Supply Hub")
    alternative = plan_delivery(net, config, rates, winner, None, target, 20, truck)
    check("alternative order", round(alternative.breakdown.total_cost, 2), 17095.71)
    fees = rates.fee_rows()
    for idx, row in enumerate(fees):
        if sorted([row.from_name, row.to_name]) == ["Butuan Branch", "Tagum Branch"]:
            fees[idx] = replace(row, fees=[(name, 100000 if name == truck else cost)
                                           for name, cost in row.fees])
    raised = rates.with_overrides(fees=fees)
    detour = plan_delivery(net, config, raised, source, None, target, 20, truck)
    check("detour", [graph.name_of(i) for i in detour.comparison.cheapest.node_indices],
          ["Davao Main Supply", "Valencia Depot", "Cagayan de Oro Supply Hub", "Butuan Branch"])
    check("detour km and total", (detour.breakdown.route_km, round(detour.breakdown.total_cost, 2)),
          (465, 38412.86))
    check("original fee still intact", rates.fee("Tagum Branch", "Butuan Branch", truck), 150)
    via = net.find("Valencia Depot").index
    site = net.find("Surigao Project Site").index
    project = plan_delivery(net, config, rates, source, via, site, 20, truck)
    check("site via Valencia, km", project.breakdown.route_km, 580)
    summary = bucket_summary(net.lookup)
    check("keys, capacity, collided buckets, longest chain",
          [summary[k] for k in ["keys", "capacity", "collisions", "longest"]], [34, 67, 5, 3])
    bucket = next(row for row in non_empty_bucket_rows(net.lookup) if row["Bucket"] == 8)
    check("bucket 8", bucket["Keys (chain order)"], "General Santos Supply Yard → Davao Main Supply")
    check("normalized search", net.lookup.locate("  DAVAO  main supply "), (8, 1))
    check("plan export rows", len(plan_to_json(net, comparison, 20)["legs"]), 2)
    check("network export rows", len(contracted_csv_rows(mst_to_json(graph, mst))), 14)
    tables = rate_tables_to_json(rates)
    with ZipFile(io.BytesIO(rate_tables_zip_bytes(tables))) as archive:
        check("archive contents", sorted(archive.namelist()),
              ["corridor_fees.csv", "crew_rates.csv", "trucks.csv"])
    tables["trucks"][0]["payload_tons"] = 0
    errors = validate_rate_tables(tables["trucks"], tables["crew"], tables["fees"], 60, 40, 10)
    check("zero payload rejected in Trucks", [tab for tab, message in errors], ["Trucks"])


if __name__ == "__main__":
    audit()
