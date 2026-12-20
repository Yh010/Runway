"""Reference answers computed directly from the input files."""
import csv
from datetime import date, datetime, timedelta
from decimal import Decimal

from ..settings import DATA


def read(name):
    with (DATA / name).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def cases():
    """Independent cumulative receipts through a cutoff, without the forecast engine."""
    accounts = {r["subsidiary"].split()[-1]: r for r in read("cash_balances.csv")}
    flows = read("cash_flows.csv")
    for row in flows:
        raw = row["date"]
        row["day"] = datetime.strptime(raw, "%d-%m-%Y" if raw[2] == "-" else "%Y-%m-%d").date()

    def cash(country, week, change=None):
        end = date(2027, 1, 8) + timedelta(weeks=week-1)
        total = Decimal(accounts[country]["opening_balance"])
        for r in flows:
            if r["subsidiary"] != accounts[country]["subsidiary"]:
                continue
            cutoff = end
            if change == "payroll_earlier" and "Payroll" in r["category"]:
                cutoff += timedelta(days=7)
            if change == "receipts_late" and r["status"] == "expected" and Decimal(r["amount"]) > 0:
                cutoff -= timedelta(days=14)
            if r["day"] <= cutoff:
                total += Decimal(r["amount"])
        return float(total)

    def margin(country, week):
        return cash(country, week) - float(accounts[country]["min_buffer"])

    for country, week in [("US", 1), ("UK", 4), ("India", 8), ("US", 13)]:
        yield (f"What is the {country} closing cash balance in week {week}?", "balance",
               dict(subsidiary=country, week=week), cash(country, week))
    for country, week in [("US", 2), ("India", 13), ("UK", 6)]:
        yield (f"How much is {country} short of its buffer in week {week}?", "shortfall",
               dict(subsidiary=country, week=week), round(max(0, -margin(country, week)), 2))
    for country in accounts:
        first = next(w for w in range(1, 14) if margin(country, w) < 0)
        yield (f"When does {country} first breach its buffer?", "first_breach",
               dict(subsidiary=country), first)
    for week in [6, 12]:
        closest = min(accounts, key=lambda c: abs(margin(c, week)) / float(accounts[c]["min_buffer"]))
        yield (f"Which subsidiary is closest to breaching in week {week}?", "closest",
               dict(week=week), closest)
    for country, week, change in [("India", 3, "payroll_earlier"), ("UK", 7, "payroll_earlier"),
                                  ("US", 9, "receipts_late"), ("India", 13, "receipts_late")]:
        event = "payroll moves one week earlier" if change == "payroll_earlier" else "expected receipts arrive two weeks late"
        yield (f"What if {country}'s {event}? Give the week {week} closing cash.", "scenario",
               dict(subsidiary=country, week=week, change=change), cash(country, week, change))

    # Manual liquidity bound for the supplied fixture. Week 2 consumes every asset
    # and line, with both donors remitting all spare funds after loan interest.
    us = margin("US", 2) + 174000 + 262000*.998 + 291000*.985 + 350000*(1-.0798/52)
    uk = margin("UK", 2) + 63000 + 94000*.997 + 140000*(1-.0927/52)
    india = margin("India", 2) + 980000 + 820000*.99
    gap = -us - .9985*(1.272*uk + .011501*india)
    yield ("What unavoidable shortfall remains after funding?", "plan_shortfall", {}, round(gap, 2))
