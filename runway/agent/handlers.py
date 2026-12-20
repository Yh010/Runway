"""Compute answers in Python. Each handler returns a value and its explanation."""
from .accounts import ACCOUNTS, BY_NAME
from runway.forecast import WEEKS, baseline
from runway.scenarios import SCENARIOS, simulate


def _select(rows, country):
    if country is None:
        return rows
    return [r for r in rows if r["subsidiary"] == ACCOUNTS[country]]


def weekly_amount(label, field, *, subsidiary, week, funded=False, funding=None):
    rows = baseline()
    row = _select(rows, subsidiary)[week - 1]
    value = float(row[field])
    if funded:
        if funding is None:
            from runway.funding import plan
            funding = plan(rows)
        adjusted = _select(funding["weekly"], subsidiary)
        if field == "opening":
            if week > 1:
                value = adjusted[week - 2]["closing"]
        else:
            value = adjusted[week - 1][field]
    phase = "after" if funded else "before"
    return value, (f"{subsidiary} week {week} {label} {phase} funding is "
                   f"{row['currency']} {value:,.2f}.")


def first_breach(subsidiary=None):
    breaches = (r for r in _select(baseline(), subsidiary) if r["shortfall"])
    breach = min(breaches, key=lambda r: r["week"], default=None)
    if not breach:
        return None, "No buffer breach in the forecast."
    answer = (
        "{subsidiary} first breaches in week {week} ({friday}), "
        "short by {currency} {shortfall:,.2f} before funding."
    )
    return breach["week"], answer.format(**breach)


def closest(week):
    def margin(row):
        return (row["closing"] - row["buffer"]) / row["buffer"]

    candidates = (r for r in baseline() if r["week"] == week)
    row = min(candidates, key=lambda r: abs(margin(r)))
    side = "below" if margin(row) < 0 else "above"
    return BY_NAME[row["subsidiary"]], (
        f"{row['subsidiary']} is closest in week {week}, "
        f"{abs(margin(row)):.2%} {side} its buffer before funding."
    )


def funding_amount(label, field, *, funding):
    if funding is None:
        from runway.funding import plan

        funding = plan(baseline())
    value = round(float(funding[field]), 2)
    return value, f"{label} over {WEEKS} weeks is USD {value:,.2f}."


def scenario(subsidiary, week, change):
    original = _select(baseline(), subsidiary)
    revised = _select(simulate(change, ACCOUNTS[subsidiary]), subsidiary)
    current = revised[week - 1]
    changes = ", ".join(
        f"W{r['week']} {r['closing']:,.2f}"
        for r, base in zip(revised, original)
        if r["closing"] != base["closing"]
    )
    label = SCENARIOS[change][0]
    return float(current["closing"]), (
        f"With {label}, {subsidiary} closes week {week} at {current['currency']} "
        f"{current['closing']:,.2f} before funding. Changed Friday balances "
        f"({current['currency']}): {changes or 'none'}."
    )
