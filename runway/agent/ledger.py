"""Read the operating ledger and the planner's dated actions in local currency."""
from collections import defaultdict

from runway.data import parse_date, read_csv
from runway.forecast import START, WEEKS, baseline


def week_of(raw):
    return (parse_date(raw) - START).days // 7 + 1


def actions(funding, kind, name, week=None):
    return [
        a for a in funding["actions"]
        if a["action"] == kind and a["subsidiary"] == name
        and (week is None or week_of(a["date"]) == week)
    ]


def explain_cash(name, week, *, facts=None):
    row = next(r for r in baseline() if r["subsidiary"] == name and r["week"] == week)
    flows = [r for r in read_csv("cash_flows.csv") if r["subsidiary"] == name]
    transactions = [r for r in flows if week_of(r["date"]) == week]
    outflows = sorted((r for r in transactions if float(r["amount"]) < 0),
                      key=lambda r: float(r["amount"]))
    currency = row["currency"]
    answer = (
        f"{name} week {week} before funding ({currency}): {row['opening']:,.2f} opening "
        f"+ {row['received']:,.2f} received − {row['spent']:,.2f} spent = {row['closing']:,.2f}. "
        f"The {row['buffer']:,.2f} buffer leaves a shortfall of {row['shortfall']:,.2f}."
    )
    if facts is not None:
        facts.update(company=name, funding="before", buffer_breach=bool(row["shortfall"]))
    if outflows:
        biggest = outflows[0]
        if facts is not None:
            facts["largest payment"] = biggest["category"]
        answer += (f" The largest payment was {biggest['category']} "
                   f"of {-float(biggest['amount']):,.2f} on {parse_date(biggest['date'])}.")
    if row["shortfall"]:
        for flow in flows:
            if week_of(flow["date"]) == week + 1 and float(flow["amount"]) >= row["shortfall"]:
                if facts is not None:
                    facts["incoming after Friday deadline"] = flow["category"]
                answer += (f" The {currency} {float(flow['amount']):,.2f} {flow['category']} on "
                           f"{parse_date(flow['date'])} arrives after this Friday's deadline.")
                break
    return float(row["shortfall"]), answer


def explain_funding(name, week, funding, *, facts=None):
    """Use cumulative effects because proceeds may settle before the requested week."""
    before, cause = explain_cash(name, week)
    row = next(r for r in funding["weekly"] if r["subsidiary"] == name and r["week"] == week)
    totals = defaultdict(float)
    for action in funding["actions"]:
        kind = action["action"]
        if action["subsidiary"] == name and week_of(action["date"]) <= week:
            if kind in ("interest", "repay", "transfer"):
                totals[{"interest": "interest", "repay": "repayments", "transfer": "sent"}[kind]] -= action["amount"]
        recipient = action["target"] if kind == "transfer" else action["subsidiary"]
        if recipient == name and week_of(action["arrival_date"]) <= week and action["received"]:
            label = {"draw": "borrowing", "sell": "investment sales",
                     "transfer": f"transfer from {action['subsidiary']}"}[kind]
            totals[label] += action["received"]
    if facts is not None:
        facts.update(company=name, sources=[k for k, v in totals.items() if v > 0],
                     deductions=[k for k, v in totals.items() if v < 0],
                     shortfall_reduced=row["shortfall"] < before, remaining_gap=row["shortfall"] > 0)
    parts = ", ".join(f"{label} {amount:+,.2f}" for label, amount in totals.items())
    answer = (
        f"{cause} Through week {week}, net funding was {row['currency']} {row['funding']:,.2f} "
        f"({parts or 'no trades'}). After funding, cash closed at {row['closing']:,.2f} "
        f"with a remaining shortfall of {row['shortfall']:,.2f}."
    )
    if before and row["shortfall"]:
        donors = [r["subsidiary"] for r in funding["weekly"] if r["week"] == week
                  and r["subsidiary"] != name and r["shortfall"] == 0]
        buffers = {r["subsidiary"]: float(r["min_buffer"]) for r in read_csv("cash_balances.csv")}
        at_buffer = [r["subsidiary"] for r in funding["weekly"] if r["week"] == week
                     and r["subsidiary"] in donors and r["closing"] == buffers[r["subsidiary"]]]
        if at_buffer:
            answer += f" {' and '.join(at_buffer)} had no cash left above their own buffers."
    return row["shortfall"], answer


def sales(name, funding, week):
    trades = actions(funding, "sell", name, week)
    details = [
        f"{a['target']} on {a['date']} for {a['currency']} {a['amount']:,.2f} "
        f"(net {a['received']:,.2f} on {a['arrival_date']})" for a in trades
    ]
    period = f" in week {week}" if week else ""
    message = "Sell " + "; ".join(details) if details else "No sales"
    return trades, f"{name}{period}: {message}."


def transfer(sender, target, funding, week, received=False):
    date_key = "arrival_date" if received else "date"
    trades = [
        a for a in actions(funding, "transfer", sender)
        if a["target"] == target and (week is None or week_of(a[date_key]) == week)
    ]
    sent = round(sum(a["amount"] for a in trades), 2)
    period = f" in week {week}" if week else ""
    if not trades:
        return 0, f"No transfers from {sender} to {target}{period}."
    details = [
        f"{a['currency']} {a['amount']:,.2f} on {a['date']} "
        f"({a['received_currency']} {a['received']:,.2f} arrived on {a['arrival_date']})"
        for a in trades
    ]
    if received:
        net = round(sum(a["received"] for a in trades), 2)
        return net, (f"{target} received {trades[0]['received_currency']} {net:,.2f} from "
                     f"{sender}{period}. " + "; ".join(details) + ".")
    return sent, (f"{sender} sent {trades[0]['currency']} {sent:,.2f} to {target}{period}. "
                  + "; ".join(details) + ".")


def cost_breakdown(funding, name=None, week=None):
    kinds = {"interest": "interest", "transfer": "fees", "sell": "haircuts"}
    costs = dict.fromkeys(kinds.values(), 0.0)
    for a in funding["actions"]:
        if name and name != a["subsidiary"] or week and week_of(a["date"]) != week:
            continue
        if a["action"] in kinds:
            costs[kinds[a["action"]]] += a["cost_usd"]
    costs = {key: round(value, 2) for key, value in costs.items()}
    total = round(sum(costs.values()), 2) if name or week else funding["cost_usd"]
    parts = ", ".join(f"{key} {value:,.2f}" for key, value in costs.items())
    period = f"week {week}" if week else f"{WEEKS} weeks"
    return costs, f"{name or 'Group'} funding cost for {period} is USD {total:,.2f}: {parts}."
