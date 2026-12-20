"""Evidence-backed finance questions whose answers span multiple source tables."""

from runway.data import read_csv
from runway.forecast import WEEKS, baseline

from . import ledger
from .accounts import ACCOUNTS

TOOLS = (
    "credit_rate", "credit_limit", "buffer", "interest", "sales", "transfer",
    "cost_breakdown", "explain_cash", "explain_funding", "explain_planner", "breach_weeks",
)


def _funding(funding):
    if funding is None:
        from runway.funding import plan

        return plan(baseline())
    return funding


def _attribute(metric, name, funding, week):
    account = next(row for row in read_csv("cash_balances.csv") if row["subsidiary"] == name)
    currency = account["currency"]
    if metric == "interest":
        entries = ledger.actions(_funding(funding), "interest", name, week)
        value = round(sum(a["amount"] for a in entries), 2)
        period = f"week {week}" if week else f"{WEEKS} weeks"
        return value, f"{name} pays {currency} {value:,.2f} in credit interest over {period}."
    if metric == "sales":
        return ledger.sales(name, _funding(funding), week)
    if metric == "buffer":
        value = float(account["min_buffer"])
        return value, f"{name} must keep a minimum buffer of {currency} {value:,.2f} each Friday."
    credit = next(row for row in read_csv("credit_lines.csv") if row["subsidiary"] == name)
    if metric == "credit_rate":
        value = float(credit["annual_rate"])
        return value, f"{name}'s annual credit rate is {value:g}%."
    value = float(credit["limit"])
    return value, f"{name}'s credit limit is {currency} {value:,.2f}."


def _result(tool, arguments, pair):
    value, answer = pair
    return dict(tool=tool, arguments=arguments, value=value, answer=answer)


def execute(step, funding=None):
    """Run a previously prepared, validated finance operation."""
    tool, args = step["tool"], step["arguments"]
    if tool not in TOOLS:
        raise ValueError("Unknown finance tool.")
    week = args.get("week")
    name = ACCOUNTS[args["subsidiary"]] if "subsidiary" in args else None
    if tool == "explain_planner":
        answer = (
            "The planner first minimizes the sum of Friday buffer shortfalls in USD across all "
            "subsidiaries, then finds the lowest cost for that minimum. It compares investment sales "
            "after haircuts and settlement delays, borrowing within credit limits with weekly interest, "
            "and transfers after fees, FX and transit delays. Senders must retain their Friday buffers."
        )
        return _result("explain_planner", {}, (None, answer))

    if tool == "cost_breakdown":
        return _result(tool, args, ledger.cost_breakdown(_funding(funding), name, week))
    if tool == "transfer":
        result = ledger.transfer(
            ACCOUNTS[args["sender"]], ACCOUNTS[args["recipient"]],
            _funding(funding), week, args.get("received", False),
        )
        return _result(tool, args, result)
    if tool == "breach_weeks":
        after = args["after_funding"]
        rows = _funding(funding)["weekly"] if after else baseline()
        weeks = [r["week"] for r in rows if r["subsidiary"] == name and r["shortfall"] > 0]
        phase = "after" if after else "before"
        answer = f"{name} breach weeks {phase} funding: {', '.join(map(str, weeks)) or 'none'}."
        return _result(tool, args, (weeks, answer))
    if tool in ("explain_cash", "explain_funding"):
        facts = {}
        pair = (ledger.explain_cash(name, week, facts=facts) if tool == "explain_cash"
                else ledger.explain_funding(name, week, _funding(funding), facts=facts))
        return dict(_result(tool, args, pair), facts=facts)
    return _result(tool, args, _attribute(tool, name, funding, week))
