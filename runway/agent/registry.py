"""The allowlist for tool execution, including each tool's public arguments."""
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial

from runway.forecast import WEEKS
from runway.scenarios import SCENARIOS

from . import handlers
from .accounts import COUNTRIES, OPTIONS

CHANGES = tuple(SCENARIOS)


@dataclass(frozen=True)
class Tool:
    handler: Callable
    required: tuple[str, ...] = ()
    optional: tuple[str, ...] = ()
    uses_funding: bool = False


WEEKLY = ("subsidiary", "week")


def amount(label, field):
    return Tool(partial(handlers.weekly_amount, label, field), WEEKLY, ("funded",), uses_funding=True)


REGISTRY = {
    "opening": amount("opening balance", "opening"),
    "balance": amount("balance", "closing"),
    "shortfall": amount("shortfall", "shortfall"),
    "first_breach": Tool(handlers.first_breach, optional=("subsidiary",)),
    "closest": Tool(handlers.closest, ("week",)),
    "plan_cost": Tool(
        partial(handlers.funding_amount, "Funding cost", "cost_usd"), uses_funding=True,
    ),
    "plan_shortfall": Tool(
        partial(handlers.funding_amount, "Total remaining weekly shortfalls", "shortfall_usd"),
        uses_funding=True,
    ),
    "scenario": Tool(handlers.scenario, (*WEEKLY, "change")),
}
# The model may decline a question, but "unsupported" is never executable.
TOOLS = {name: spec.required for name, spec in REGISTRY.items()}
TOOLS["unsupported"] = ()


def validate(tool, args):
    spec = REGISTRY.get(tool) if isinstance(tool, str) else None
    if spec is None:
        raise ValueError("Ask about weekly cash, a breach, a funding cost or a supported scenario.")
    if not set(spec.required) <= set(args) <= set(spec.required + spec.optional):
        raise ValueError(f"Check the inputs for {tool}. Required fields: {spec.required}")
    if "week" in args and (type(args["week"]) is not int or not 1 <= args["week"] <= WEEKS):
        raise ValueError(f"Choose a week from 1 to {WEEKS}.")
    if "subsidiary" in args and args["subsidiary"] not in COUNTRIES:
        raise ValueError(f"Specify a subsidiary from {OPTIONS}.")
    if "change" in args and args["change"] not in CHANGES:
        raise ValueError("Choose earlier payroll or late receipts.")
    if "funded" in args and type(args["funded"]) is not bool:
        raise ValueError("Choose before or after funding.")
    return spec


def run_tool(tool, args, funding=None):
    spec = validate(tool, args)
    if spec.uses_funding:
        return spec.handler(**args, funding=funding)
    return spec.handler(**args)
