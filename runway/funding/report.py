"""Convert solver quantities to dated trades and Friday balances."""

from collections import defaultdict
from datetime import timedelta

from .model import FundingModel


def action_list(model: FundingModel, amounts):
    actions = []
    previous_debt = defaultdict(float)

    def record(kind, name, target, day, arrival, amount, received, cost):
        if amount < 0.005:
            return
        currency = model.currencies[name]
        actions.append({
            "action": kind, "subsidiary": name, "target": target,
            "date": day.isoformat(), "arrival_date": arrival.isoformat(),
            "amount": round(float(amount), 2), "currency": currency,
            "received": round(float(received), 2),
            "received_currency": model.currencies.get(target, currency),
            "cost_usd": round(float(cost), 2),
        })

    # Report trades before bank events on equal dates.
    for d, amount in zip(model.decisions, amounts):
        if d.kind != "loan":
            record(d.kind, d.subsidiary, d.target, d.day, d.arrival,
                   amount, amount * d.rate, amount * d.unit_cost_usd)

    for d, amount in zip(model.decisions, amounts):
        if d.kind != "loan":
            continue
        name = d.subsidiary
        delta = amount - previous_debt[name]
        monday = d.day - timedelta(days=4)
        record("draw", name, "Bank", monday, monday, delta, delta, 0)
        record("repay", name, "Bank", d.day, d.day, -delta, 0, 0)
        record("interest", name, "Bank", d.day, d.day, amount * d.rate, 0, amount * d.unit_cost_usd)
        previous_debt[name] = amount

    return sorted(actions, key=lambda a: a["date"])


def funded_balances(rows, rates, adjustments):
    """Apply cumulative funding effects before rounding to cents for display."""
    weekly = []
    total_gap = 0.0
    for row, funding in zip(rows, adjustments, strict=True):
        closing = float(row["closing"]) + funding
        gap = max(0.0, float(row["buffer"]) - closing)
        usd_gap = gap * rates[row["currency"], row["friday"]]
        total_gap += usd_gap
        weekly.append({
            "subsidiary": row["subsidiary"], "week": row["week"],
            "closing": round(closing, 2), "shortfall": round(gap, 2),
            "shortfall_usd": round(usd_gap, 2), "funding": funding,
            "currency": row["currency"], "friday": row["friday"].isoformat(),
        })
    return {"weekly": weekly, "shortfall_usd": round(total_gap, 2)}
