"""Bind a selected operation to the literal scope."""
from .accounts import OPTIONS, COUNTRIES
from .finance import TOOLS
from .registry import validate


GROUP_TOOLS = {"help", "explain_planner", "plan_cost", "plan_shortfall", "closest"}


def bind(operation, scope):
    tool = operation.removeprefix("funded_")
    funded = operation != tool
    countries, week = scope.countries, scope.week
    if any(c not in COUNTRIES for c in countries):
        raise ValueError(f"Choose {OPTIONS}.")
    if tool in ("transfer", "received"):
        if len(countries) != 2 or not week:
            raise ValueError("Specify sender, recipient and week.")
        received = tool == "received"
        sender, recipient = reversed(countries) if received else countries
        return [dict(tool="transfer", arguments=dict(sender=sender, recipient=recipient,
                                                     week=week, received=received))]
    if tool in GROUP_TOOLS:
        if countries or (week and tool != "closest"):
            raise ValueError("This operation is group-wide. Please clarify the scope.")
    elif not countries and tool not in ("first_breach", "cost_breakdown"):
        raise ValueError(f"Specify a subsidiary. Choose {OPTIONS}.")
    if not week and tool in ("opening", "balance", "shortfall", "closest", "explain_cash", "explain_funding"):
        raise ValueError("Which forecast week or Friday closing date should I use?")
    calls = []
    for country in countries or [None]:
        args = {}
        if country:
            args["subsidiary"] = country
        if week:
            args["week"] = week
        if tool == "breach_weeks":
            if week:
                raise ValueError("Breach history covers the entire forecast.")
            args["after_funding"] = funded
        elif funded:
            args["funded"] = True
        if tool not in TOOLS and tool != "help":
            validate(tool, args)
        calls.append(dict(tool=tool, arguments=args))
    return calls
