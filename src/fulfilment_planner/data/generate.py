import json
from pathlib import Path

import numpy as np
import pandas as pd


def _split_total(shares: np.ndarray, total: int) -> np.ndarray:
    """Turn shares into integers that add up to total."""
    shares = np.asarray(shares, dtype=float)
    raw = shares * total
    amounts = np.floor(raw).astype(int)
    leftover = total - int(amounts.sum())
    order = np.argsort(-(raw - amounts))
    for i in range(leftover):
        amounts[order[i % len(amounts)]] += 1
    return amounts


def _lanes_from_points(
    origins: pd.DataFrame,
    origin_col: str,
    destinations: pd.DataFrame,
    destination_col: str,
    base_cost: float,
    cost_per_km: float,
    skip_same: bool = False,
) -> pd.DataFrame:
    """One lane per origin-destination pair, cost from straight-line distance."""
    ox = origins["x"].to_numpy()
    oy = origins["y"].to_numpy()
    dx = destinations["x"].to_numpy()
    dy = destinations["y"].to_numpy()
    distance = np.hypot(ox[:, None] - dx[None, :], oy[:, None] - dy[None, :])
    origin_idx, destination_idx = np.indices(distance.shape)
    origin_names = origins[origin_col].to_numpy()[origin_idx.ravel()]
    destination_names = destinations[destination_col].to_numpy()[
        destination_idx.ravel()
    ]
    truck_cost = (base_cost + cost_per_km * distance.ravel()).round(2)
    lanes = pd.DataFrame(
        {
            "origin": origin_names,
            "destination": destination_names,
            "truck_cost": truck_cost,
        }
    )
    if skip_same:
        lanes = lanes.loc[lanes["origin"] != lanes["destination"]].reset_index(
            drop=True
        )
    return lanes


def generate_instance(
    n_warehouses: int = 3,
    n_regions: int = 8,
    n_days: int = 14,
    seed: int = 0,
    tightness: float = 1.15,
) -> dict[str, pd.DataFrame | dict]:
    """Create a random but realistic instance.

    Returns a dict with keys "warehouses", "regions", "demand",
    "supply", "lanes" (DataFrames) and "params" (dict).
    """
    params = {
        "n_warehouses": n_warehouses,
        "n_regions": n_regions,
        "n_days": n_days,
        "seed": seed,
        "truck_capacity": 200,
        "penalty": 5,
        "tightness": tightness,
    }
    rng = np.random.default_rng(seed)
    # --- warehouses ---
    warehouses = pd.DataFrame(
        {
            "warehouse": [f"W{i + 1}" for i in range(n_warehouses)],
            "x": rng.uniform(0, 100, n_warehouses),
            "y": rng.uniform(0, 100, n_warehouses),
            "holding_cost": rng.uniform(0.1, 0.5, n_warehouses).round(2),
            "initial_stock": rng.integers(500, 1500, n_warehouses),
        }
    )
    regions = pd.DataFrame(
        {
            "region": [f"R{i + 1}" for i in range(n_regions)],
            "x": rng.uniform(0, 100, n_regions),
            "y": rng.uniform(0, 100, n_regions),
        }
    )
    # demand_rt = round(base_r * weekday_factor_t * noise_rt)
    # (t - 1) % 7 is 0 on Monday … 6 on Sunday. Weekends (5, 6) use 0.7.
    base = rng.integers(30, 121, n_regions)
    day = np.arange(1, n_days + 1)
    weekday_factor = np.where((day - 1) % 7 >= 5, 0.7, 1.0)
    noise = rng.normal(1.0, 0.15, size=(n_regions, n_days))
    demand_rt = np.maximum(
        0, np.round(base[:, None] * weekday_factor[None, :] * noise)
    ).astype(int)
    region_idx, day_idx = np.indices((n_regions, n_days))
    demand = pd.DataFrame(
        {
            "region": [f"R{i + 1}" for i in region_idx.ravel()],
            "day": day_idx.ravel() + 1,
            "demand": demand_rt.ravel(),
        }
    )
    avg_daily_demand = demand.groupby("day")["demand"].sum().mean()

    warehouses["handling_capacity"] = np.round(
        params["tightness"]
        * avg_daily_demand
        / n_warehouses
        * rng.uniform(0.8, 1.2, n_warehouses)
    ).astype(int)
    # Total supply matches total demand. Dirichlet shares make some warehouses
    # short, so the model has a reason to transfer stock. Deliveries land every
    # 3 or 4 days; other days are zero.
    total_demand = int(demand["demand"].sum())
    shares = rng.dirichlet(np.ones(n_warehouses))
    warehouse_total = _split_total(shares, total_demand)
    interval = int(rng.integers(3, 5))
    delivery_days = np.arange(1, n_days + 1, interval)
    supply_by_day = np.zeros((n_warehouses, n_days), dtype=int)
    for w, warehouse_supply in enumerate(warehouse_total):
        day_shares = rng.dirichlet(np.ones(len(delivery_days)))
        amounts = _split_total(day_shares, int(warehouse_supply))
        supply_by_day[w, delivery_days - 1] = amounts
    warehouse_idx, supply_day_idx = np.indices((n_warehouses, n_days))
    supply = pd.DataFrame(
        {
            "warehouse": [f"W{i + 1}" for i in warehouse_idx.ravel()],
            "day": supply_day_idx.ravel() + 1,
            "supply": supply_by_day.ravel(),
        }
    )

    # truck_cost = base_cost + cost_per_km * straight-line distance
    base_cost = 100
    cost_per_km = 2
    to_regions = _lanes_from_points(
        warehouses, "warehouse", regions, "region", base_cost, cost_per_km
    )
    to_warehouses = _lanes_from_points(
        warehouses,
        "warehouse",
        warehouses,
        "warehouse",
        base_cost,
        cost_per_km,
        skip_same=True,
    )
    lanes = pd.concat([to_regions, to_warehouses], ignore_index=True)

    return {
        "warehouses": warehouses,
        "regions": regions,
        "demand": demand,
        "supply": supply,
        "lanes": lanes,
        "params": params,
    }


def save_instance(instance: dict, folder: Path) -> None:
    """Write each table as CSV and params as JSON into folder."""
    folder.mkdir(parents=True, exist_ok=True)
    for key, value in instance.items():
        if isinstance(value, pd.DataFrame):
            value.to_csv(folder / f"{key}.csv", index=False)
        elif isinstance(value, dict):
            with open(folder / f"{key}.json", "w") as f:
                json.dump(value, f)
        else:
            raise TypeError(f"Unsupported type: {type(value)}")
