from dataclasses import dataclass

import pandas as pd


@dataclass
class ModelData:
    warehouses: list[str]
    regions: list[str]
    days: list[int]
    demand: dict[tuple[str, int], float]  # (region, day) -> d_rt
    supply: dict[tuple[str, int], float]  # (warehouse, day) -> s_wt
    initial_stock: dict[str, float]  # warehouse -> I_w0
    handling_capacity: dict[str, float]  # warehouse -> H_w
    holding_cost: dict[str, float]  # warehouse -> h_w
    truck_cost: dict[tuple[str, str], float]  # (origin, destination) -> f
    truck_capacity: float  # Q
    penalty: float  # p

    @classmethod
    def from_instance(cls, instance: dict) -> "ModelData":
        wh = instance["warehouses"].set_index("warehouse")
        warehouses = wh.index.tolist()
        regions = instance["regions"]["region"].tolist()
        days = list[int](range(1, instance["params"]["n_days"] + 1))

        demand = instance["demand"].set_index(["region", "day"])["demand"].to_dict()

        supply = instance["supply"].set_index(["warehouse", "day"])["supply"].to_dict()

        initial_stock = wh["initial_stock"].to_dict()

        handling_capacity = wh["handling_capacity"].to_dict()

        holding_cost = wh["holding_cost"].to_dict()

        truck_cost = (
            instance["lanes"]
            .set_index(["origin", "destination"])["truck_cost"]
            .to_dict()
        )

        truck_capacity = instance["params"]["truck_capacity"]
        penalty = instance["params"]["penalty"]

        return cls(
            warehouses=warehouses,
            regions=regions,
            days=days,
            demand=demand,
            supply=supply,
            initial_stock=initial_stock,
            handling_capacity=handling_capacity,
            holding_cost=holding_cost,
            truck_cost=truck_cost,
            truck_capacity=truck_capacity,
            penalty=penalty,
        )
