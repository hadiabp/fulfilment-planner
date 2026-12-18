from math import isfinite
from time import perf_counter

import pyomo.environ as pyo
from pyomo.opt import TerminationCondition


def solve(
    m: pyo.ConcreteModel,
    solver: str = "gurobi",
    time_limit: float = 60,
    mip_gap: float = 0.01,
) -> dict:
    """Solve the model and return a summary of the results."""

    # --- Choose solver and configure options ---

    if solver == "gurobi":
        opt = pyo.SolverFactory("gurobi_direct")
        opt.options["TimeLimit"] = time_limit
        opt.options["MIPGap"] = mip_gap

    elif solver == "highs":
        opt = pyo.SolverFactory("appsi_highs")
        opt.options["time_limit"] = time_limit
        opt.options["mip_rel_gap"] = mip_gap

    else:
        raise ValueError(f"Unknown solver: {solver}")

    # --- Check solver availability ---

    if not opt.available(exception_flag=False):
        raise RuntimeError(f"Solver '{solver}' is not available.")

    # --- Solve and measure time ---

    start = perf_counter()

    results = opt.solve(m, load_solutions=False)

    solve_time = perf_counter() - start

    # --- Check termination condition ---

    termination = results.solver.termination_condition

    has_solution = len(results.solution) > 0 and bool(results.solution[0].variable)

    if termination == TerminationCondition.infeasible:
        raise RuntimeError("The optimization model is infeasible.")

    elif termination == TerminationCondition.optimal:
        status = "within_gap"

    elif termination == TerminationCondition.maxTimeLimit:
        status = "time_limit"

    else:
        raise RuntimeError(f"Unexpected solver termination: {termination}")

    if not has_solution:
        raise RuntimeError(
            f"Solver terminated with status '{status}' "
            "without finding a feasible solution."
        )

    # --- Load the solution ---

    m.solutions.load_from(results)

    # --- Calculate achieved relative gap ---

    objective = float(pyo.value(m.obj))

    try:
        best_bound = float(results.problem.lower_bound)
    except (TypeError, ValueError):
        best_bound = None

    if best_bound is not None and not isfinite(best_bound):
        best_bound = None

    if best_bound is None:
        gap = None
    elif objective == 0:
        gap = 0.0 if best_bound == 0 else None
    else:
        gap = abs(objective - best_bound) / abs(objective)

    # --- Return the results ---

    return {
        "status": status,
        "objective": objective,
        "best_bound": best_bound,
        "mip_gap": gap,
        "solve_time": solve_time,
    }
