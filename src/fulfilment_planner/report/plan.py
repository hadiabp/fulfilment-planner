import pandas as pd
import pyomo.environ as pyo

from fulfilment_planner.model.data import ModelData


def extract_plan(m: pyo.ConcreteModel) -> dict[str, pd.DataFrame]:
    """Extract the loaded solution, keeping only nonzero decision rows."""
    shipments = pd.DataFrame(
        [
            (
                w,
                r,
                t,
                round(pyo.value(m.x[w, r, t]), 6),
                round(pyo.value(m.n[w, r, t])),
            )
            for w in m.W
            for r in m.R
            for t in m.T
        ],
        columns=["warehouse", "region", "day", "units", "trucks"],
    )
    shipments = shipments.loc[
        (shipments["units"] != 0) | (shipments["trucks"] != 0)
    ].reset_index(drop=True)

    transfers = pd.DataFrame(
        [
            (
                a,
                b,
                t,
                round(pyo.value(m.y[a, b, t]), 6),
                round(pyo.value(m.mt[a, b, t])),
            )
            for a, b in m.WW
            for t in m.T
        ],
        columns=["origin", "destination", "day", "units", "trucks"],
    )
    transfers = transfers.loc[
        (transfers["units"] != 0) | (transfers["trucks"] != 0)
    ].reset_index(drop=True)

    stock = pd.DataFrame(
        [(w, t, round(pyo.value(m.I[w, t]), 6)) for w in m.W for t in m.T],
        columns=["warehouse", "day", "stock"],
    )
    stock = stock.loc[stock["stock"] != 0].reset_index(drop=True)

    backlog = pd.DataFrame(
        [(r, t, round(pyo.value(m.u[r, t]), 6)) for r in m.R for t in m.T],
        columns=["region", "day", "waiting"],
    )
    backlog = backlog.loc[backlog["waiting"] != 0].reset_index(drop=True)

    return {
        "shipments": shipments,
        "transfers": transfers,
        "stock": stock,
        "backlog": backlog,
    }


def compute_kpis(
    plan: dict[str, pd.DataFrame],
    data: ModelData,
) -> dict:
    """Summarize costs, fleet utilization and backlog from a plan.

    Waiting is measured in unit-days, and fleet utilization includes both
    customer shipments and warehouse transfers.
    """
    shipments = plan["shipments"]
    transfers = plan["transfers"]
    stock = plan["stock"]
    backlog = plan["backlog"]

    shipment_cost = sum(
        data.truck_cost[row.warehouse, row.region] * row.trucks
        for row in shipments.itertuples(index=False)
    )
    transfer_cost = sum(
        data.truck_cost[row.origin, row.destination] * row.trucks
        for row in transfers.itertuples(index=False)
    )
    truck_cost = float(shipment_cost + transfer_cost)

    holding_cost = float(
        sum(
            data.holding_cost[row.warehouse] * row.stock
            for row in stock.itertuples(index=False)
        )
    )

    waiting_unit_days = float(backlog["waiting"].sum())
    waiting_cost = data.penalty * waiting_unit_days

    total_cost = truck_cost + holding_cost + waiting_cost

    total_units = float(shipments["units"].sum() + transfers["units"].sum())
    total_trucks = int(shipments["trucks"].sum() + transfers["trucks"].sum())

    average_truck_fill = (
        total_units / (total_trucks * data.truck_capacity) if total_trucks > 0 else None
    )

    largest_backlog = float(backlog["waiting"].max()) if not backlog.empty else 0.0

    return {
        "total_cost": total_cost,
        "truck_cost": truck_cost,
        "holding_cost": holding_cost,
        "waiting_cost": waiting_cost,
        "average_truck_fill": average_truck_fill,
        "waiting_unit_days": waiting_unit_days,
        "largest_backlog": largest_backlog,
    }
