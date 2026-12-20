"""Public entry points for funding optimization and fixed-trade stress tests."""

from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

from runway.settings import DATA

from .model import FundingModel, load_rates
from .report import action_list, funded_balances
from .solver import optimize


# Serve repeated HTTP re-optimizations from the same native solver thread.
_solver = ThreadPoolExecutor(max_workers=1, thread_name_prefix="runway-solver")


def plan(rows, data_dir=DATA):
    """Find the minimum total Friday shortfall, then the cheapest plan achieving it."""
    model = FundingModel(rows, Path(data_dir))
    amounts, cost = _solver.submit(optimize, model).result()
    adjustments = (model.cash @ amounts).tolist()
    return {
        "cost_usd": round(cost, 2),
        "actions": action_list(model, amounts),
        **funded_balances(rows, model.rates, adjustments),
    }


def replay(rows, original_plan, data_dir=DATA):
    """Recalculate balances with the same trades and new operating flows."""
    funding = {(r["subsidiary"], r["week"]): r["funding"] for r in original_plan["weekly"]}
    adjustments = (funding[r["subsidiary"], r["week"]] for r in rows)
    updated = funded_balances(rows, load_rates(Path(data_dir)), adjustments)
    return {**original_plan, **updated}
