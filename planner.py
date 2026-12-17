"""Two-stage Friday funding LP. All decision quantities are in local currency."""
import csv
from collections import defaultdict
from datetime import timedelta
from pathlib import Path

import numpy as np
from scipy.optimize import linprog

from forecast import DATA, parse_date


def _business_day(start, days):
    day = start
    for _ in range(abs(days)):
        step = timedelta(days=1 if days > 0 else -1)
        day += step
        while day.weekday() >= 5:
            day += step
    return day


def _read(folder, name):
    with (Path(folder) / name).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def _rates(folder):
    rates = {}
    for row in _read(folder, "fx_rates.csv"):
        day = parse_date(row["date"])
        rates[row["currency"], day] = float(row["rate_to_usd"])
    return rates


def replay(rows, original_plan, data_dir=DATA):
    """Hold all original trades fixed while changing operating flows only."""
    rates = _rates(data_dir)
    adjustments = {(r["subsidiary"], r["week"]): r["funding"]
                   for r in original_plan["weekly"]}
    weekly = []
    total_gap = 0.0
    for row in rows:
        s, w = row["subsidiary"], row["week"]
        funding = adjustments[s, w]
        closing = float(row["closing"]) + funding
        gap = max(0.0, float(row["buffer"]) - closing)
        rate = rates[row["currency"], row["friday"]]
        total_gap += gap * rate
        weekly.append(dict(subsidiary=s, week=w, closing=round(closing, 2),
                           shortfall=round(gap, 2), shortfall_usd=round(gap * rate, 2),
                           funding=funding, currency=row["currency"],
                           friday=row["friday"].isoformat()))
    return dict(original_plan, weekly=weekly, shortfall_usd=round(total_gap, 2))


def plan(rows, data_dir=DATA):
    """Minimize summed weekly USD gaps, then fees, haircuts and interest.

    Each column below tracks the *cumulative* effect of one decision on every
    Friday balance. Unfunded deficits are reported, never added back as cash.
    """
    rates = _rates(data_dir)
    currencies = {r["subsidiary"]: r["currency"] for r in rows}
    fridays = sorted({r["friday"] for r in rows})
    start = fridays[0] - timedelta(days=4)
    floor = np.array([float(r["closing"] - r["buffer"]) for r in rows])
    fx = np.array([rates[r["currency"], r["friday"]] for r in rows])
    columns, costs, bounds = [], [], []
    trades, debt = [], defaultdict(list)

    def variable(column, cost, limit=None):
        columns.append(column)
        costs.append(cost)
        bounds.append((0, limit))
        return len(columns) - 1

    def from_date(name, day):
        return np.array([float(r["subsidiary"] == name and r["friday"] >= day)
                         for r in rows])

    # Partial sales. Settling earlier is always safe with no holding costs.
    for asset in _read(data_dir, "investments.csv"):
        s = asset["subsidiary"]
        arrival = _business_day(start, int(asset["settlement_days"]))
        if arrival > fridays[-1]:
            continue
        haircut = float(asset["haircut_pct"]) / 100
        k = variable(from_date(s, arrival) * (1 - haircut),
                     haircut * rates[currencies[s], start], float(asset["value"]))
        trades.append((k, "sell", s, asset["investment_id"], start, arrival, 1 - haircut))

    # Outstanding principal changes Friday cash this week only. Interest paid
    # this Friday lowers every subsequent closing balance as well.
    for line in _read(data_dir, "credit_lines.csv"):
        s = line["subsidiary"]
        rate = float(line["annual_rate"]) / 5200
        for day in fridays:
            effect = from_date(s, day) * (1 - rate) - from_date(s, day + timedelta(days=1))
            k = variable(effect, rate * rates[currencies[s], day], float(line["limit"]))
            debt[s].append((k, day, rate))

    # Consider each possible business-day dispatch, locking FX when sent.
    for route in _read(data_dir, "transfer_rules.csv"):
        s, t = route["from_subsidiary"], route["to_subsidiary"]
        fee = float(route["fee_pct"]) / 100
        # Equal rates and equal Friday effects need only the latest dispatch.
        seen = set()
        for friday in reversed(fridays):
            for offset in range(5):
                day = friday - timedelta(days=offset)
                arrival = _business_day(day, int(route["transit_days"]))
                if arrival > fridays[-1]:
                    continue
                usd = rates[currencies[s], day]
                net = usd * (1 - fee) / rates[currencies[t], day]
                key = (friday, arrival.isocalendar()[:2], usd, net)
                if key in seen:
                    continue
                seen.add(key)
                effect = net * from_date(t, arrival) - from_date(s, day)
                k = variable(effect, usd * fee)
                trades.append((k, "transfer", s, t, day, arrival, net))

    cash = np.column_stack(columns)
    # closing + funding + slack >= buffer. Slack is specific to one Friday.
    constraints = -np.column_stack([cash, np.eye(len(rows))])
    slack_cost = np.r_[np.zeros(len(columns)), fx]
    bounds.extend([(0, None)] * len(rows))

    def solve(objective, matrix, limits, limits_by_variable):
        result = linprog(objective, A_ub=matrix, b_ub=limits,
                         bounds=limits_by_variable, method="highs")
        if result.status == 2:  # An enforced donor buffer can make a branch infeasible.
            return None
        if not result.success:
            raise RuntimeError(f"Funding optimization failed: {result.message}")
        return result

    # A sender must itself meet its Friday minimum, even when the group
    # cannot. Branch only if the relaxed LP actually violates this rule.
    outgoing = defaultdict(list)
    for k, kind, name, _, day, _, _ in trades:
        if kind == "transfer":
            outgoing[name, day + timedelta(days=4-day.weekday())].append(k)

    def optimize(limits):
        first = solve(slack_cost, constraints, floor, limits)
        if first is None:
            return None
        result = solve(np.r_[costs, np.zeros(len(rows))],
                       np.vstack([constraints, slack_cost]), np.r_[floor, first.fun], limits)
        if result is None:
            raise RuntimeError("Cannot reproduce minimum funding gap")
        for i, row in enumerate(rows):
            sends = outgoing[row["subsidiary"], row["friday"]]
            slack = len(columns) + i
            if result.x[slack] > 1e-6 and any(result.x[j] > 1e-6 for j in sends):
                choices = []
                for prohibited in (sends, [slack]):
                    branch = limits.copy()
                    for j in prohibited:
                        branch[j] = (0, 0)
                    candidate = optimize(branch)
                    if candidate is not None:
                        choices.append(candidate)
                return min(choices, key=lambda r: (round(slack_cost @ r.x, 6), r.fun),
                           default=None)
        return result

    optimum = optimize(bounds)
    if optimum is None:
        raise RuntimeError("No feasible funding allocation")
    x = optimum.x[:len(columns)]
    # HiGHS may choose an arbitrary amount of a free asset. Keep any unused
    # principal invested, leaving all Friday minima and transfers intact.
    for k, kind, *_ in trades:
        if kind == "sell" and costs[k] == 0:
            surplus = (floor + cash @ x)[cash[:, k] > 0]
            x[k] -= min(x[k], max(0, min(surplus)))
    actions = []

    def record(kind, name, target, day, arrival, amount, received, cost):
        if amount < 0.005:
            return
        actions.append(dict(action=kind, subsidiary=name, target=target,
                            date=day.isoformat(), arrival_date=arrival.isoformat(),
                            amount=round(float(amount), 2), currency=currencies[name],
                            received=round(float(received), 2),
                            received_currency=currencies.get(target, currencies[name]),
                            cost_usd=round(float(cost), 2)))

    for k, kind, name, target, day, arrival, net in trades:
        record(kind, name, target, day, arrival, x[k], x[k] * net, x[k] * costs[k])
    for name, weeks in debt.items():
        previous = 0
        for k, friday, rate in weeks:
            delta = x[k] - previous
            monday = friday - timedelta(days=4)
            record("draw", name, "Bank", monday, monday, delta, delta, 0)
            record("repay", name, "Bank", friday, friday, -delta, 0, 0)
            record("interest", name, "Bank", friday, friday, x[k] * rate, 0, costs[k] * x[k])
            previous = x[k]

    weekly = [dict(subsidiary=r["subsidiary"], week=r["week"], funding=float(change))
              for r, change in zip(rows, cash @ x)]
    return replay(rows, dict(cost_usd=round(float(optimum.fun), 2),
                             actions=sorted(actions, key=lambda a: a["date"]),
                             weekly=weekly), data_dir)
