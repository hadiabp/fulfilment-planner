import pyomo.environ as pyo

from fulfilment_planner.model.data import ModelData


def build_model(data: ModelData) -> pyo.ConcreteModel:
    m = pyo.ConcreteModel()

    # --- sets ---
    m.W = pyo.Set(initialize=data.warehouses)
    m.R = pyo.Set(initialize=data.regions)
    m.T = pyo.Set(initialize=data.days, ordered=True)
    m.WW = pyo.Set(
        initialize=[(a, b) for a in data.warehouses for b in data.warehouses if a != b]
    )

    # --- variables ---
    m.x = pyo.Var(m.W, m.R, m.T, domain=pyo.NonNegativeReals)
    m.y = pyo.Var(m.WW, m.T, domain=pyo.NonNegativeReals)
    m.I = pyo.Var(m.W, m.T, domain=pyo.NonNegativeReals)
    m.u = pyo.Var(m.R, m.T, domain=pyo.NonNegativeReals)
    m.n = pyo.Var(m.W, m.R, m.T, domain=pyo.NonNegativeIntegers)
    m.mt = pyo.Var(m.WW, m.T, domain=pyo.NonNegativeIntegers)

    # --- stock balance (worked example) ---
    def stock_rule(m, w, t):
        prev = data.initial_stock[w] if t == m.T.first() else m.I[w, m.T.prev(t)]
        inflow = sum(m.y[a, b, t] for (a, b) in m.WW if b == w)
        outflow = sum(m.y[a, b, t] for (a, b) in m.WW if a == w)
        shipped = sum(m.x[w, r, t] for r in m.R)
        return m.I[w, t] == prev + data.supply[w, t] + inflow - outflow - shipped

    m.stock = pyo.Constraint(m.W, m.T, rule=stock_rule)

    def demand_rule(m, r, t):

        prev = 0 if t == m.T.first() else m.u[r, m.T.prev(t)]

        shipped = sum(m.x[w, r, t] for w in m.W)

        return data.demand[r, t] + prev == shipped + m.u[r, t]

    m.demand = pyo.Constraint(m.R, m.T, rule=demand_rule)

    def handling_rule(m, w, t):
        shipped = sum(m.x[w, r, t] for r in m.R)

        outflow = sum(m.y[a, b, t] for (a, b) in m.WW if a == w)

        return shipped + outflow <= data.handling_capacity[w]

    m.handling = pyo.Constraint(m.W, m.T, rule=handling_rule)

    def truck_region_rule(m, w, r, t):
        return m.x[w, r, t] <= data.truck_capacity * m.n[w, r, t]

    m.truck_region = pyo.Constraint(m.W, m.R, m.T, rule=truck_region_rule)

    def truck_transfer_rule(m, a, b, t):
        return m.y[a, b, t] <= data.truck_capacity * m.mt[a, b, t]

    m.truck_transfer = pyo.Constraint(m.WW, m.T, rule=truck_transfer_rule)

    def objective_rule(m):

        transport_cost = sum(
            data.truck_cost[w, r] * m.n[w, r, t] for w in m.W for r in m.R for t in m.T
        )

        transfer_cost = sum(
            data.truck_cost[a, b] * m.mt[a, b, t] for (a, b) in m.WW for t in m.T
        )

        holding_cost = sum(data.holding_cost[w] * m.I[w, t] for w in m.W for t in m.T)

        penalty_cost = sum(data.penalty * m.u[r, t] for r in m.R for t in m.T)

        return transport_cost + transfer_cost + holding_cost + penalty_cost

    m.obj = pyo.Objective(rule=objective_rule, sense=pyo.minimize)

    return m
