"""Minimize USD shortfalls first and USD funding costs second."""

from collections import defaultdict
from datetime import timedelta

import numpy as np
from scipy.optimize import linprog

from .model import FundingModel

TOLERANCE = 1e-6


def _solve(objective, matrix, limits, bounds):
    result = linprog(objective, A_ub=matrix, b_ub=limits, bounds=bounds, method="highs")
    if result.status == 2:  # Requiring the sender to keep its buffer can be infeasible.
        return None
    if not result.success:
        raise RuntimeError(f"Funding optimization failed: {result.message}")
    return result


def _sender_rules(model):
    """Pair each shortfall variable with transfers sent in that same week."""
    outgoing = defaultdict(list)
    for index, decision in enumerate(model.decisions):
        if decision.kind == "transfer":
            friday = decision.day + timedelta(days=4 - decision.day.weekday())
            outgoing[decision.subsidiary, friday].append(index)
    return [
        (index, outgoing[row["subsidiary"], row["friday"]])
        for index, row in enumerate(model.rows, start=len(model.decisions))
    ]


def optimize(model: FundingModel):
    """Return chosen local amounts and the cost of funding in USD."""
    n, m = model.cash.shape
    # One slack variable per Friday captures missing cash for that Friday only.
    # Cash effects + slack >= -headroom, expressed as upper bounds for SciPy.
    constraints = -np.column_stack([model.cash, np.eye(n)])
    gaps = np.r_[np.zeros(m), model.fx]
    costs = np.r_[[d.unit_cost_usd for d in model.decisions], np.zeros(n)]
    bounds = [(0, d.limit) for d in model.decisions] + [(0, None)] * n
    sender_rules = _sender_rules(model)

    def search(limits):
        minimum = _solve(gaps, constraints, model.headroom, limits)
        if minimum is None:
            return None
        # The second stage may not increase the minimum total shortfall.
        solution = _solve(
            costs, np.vstack([constraints, gaps]), np.r_[model.headroom, minimum.fun], limits
        )
        if solution is None:
            raise RuntimeError("Cannot reproduce minimum funding gap")

        # Only branch on a violation. Either cancel all outgoing transfers
        # for this week or enforce the sender's full Friday minimum.
        for slack, sends in sender_rules:
            if solution.x[slack] <= TOLERANCE or not any(solution.x[j] > TOLERANCE for j in sends):
                continue
            choices = []
            for prohibited in (sends, [slack]):
                branch = limits.copy()
                for index in prohibited:
                    branch[index] = (0, 0)
                candidate = search(branch)
                if candidate is not None:
                    choices.append(candidate)
            return min(choices, key=lambda r: (round(gaps @ r.x, 6), r.fun), default=None)
        return solution

    optimum = search(bounds)
    if optimum is None:
        raise RuntimeError("No feasible funding allocation")
    amounts = optimum.x[:m].copy()
    # HiGHS may sell arbitrary amounts of free assets. Keep unused principal invested.
    for index, decision in enumerate(model.decisions):
        if decision.kind == "sell" and decision.unit_cost_usd == 0:
            surplus = (model.headroom + model.cash @ amounts)[decision.effect > 0]
            amounts[index] -= min(amounts[index], max(0, min(surplus)))
    return amounts, float(optimum.fun)
