"""Friday cash balances in local currency, before any funding."""
import csv
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

DATA = Path(__file__).parent / "takehome-B-data" / "takehome-B-data"
START = date(2027, 1, 4)
ZERO = Decimal("0.00")


def read_csv(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def parse_date(raw):
    """Read both the original ISO export and the local day-first CSV."""
    return datetime.strptime(raw, "%Y-%m-%d" if raw[:4].isdigit() else "%d-%m-%Y").date()


def baseline():
    return forecast(read_csv("cash_balances.csv"), read_csv("cash_flows.csv"))


def forecast(balances, flows):
    # Assume expected receipts arrive on time. Keep every supplied row.
    transactions = defaultdict(list)
    for flow in flows:
        day = parse_date(flow["date"])
        week = (day - START).days // 7 + 1
        transactions[flow["subsidiary"], week].append(Decimal(flow["amount"]))

    results = []
    for account in balances:
        name = account["subsidiary"]
        opening = Decimal(account["opening_balance"])
        buffer = Decimal(account["min_buffer"])
        for week in range(1, 14):
            amounts = transactions[name, week]
            received = sum((v for v in amounts if v > 0), ZERO)
            spent = sum((-v for v in amounts if v < 0), ZERO)
            closing = opening + received - spent
            shortfall = max(ZERO, buffer - closing)
            results.append(dict(subsidiary=name, currency=account["currency"],
                                week=week, friday=START + timedelta(weeks=week-1, days=4),
                                opening=opening, received=received, spent=spent,
                                closing=closing, buffer=buffer, shortfall=shortfall))
            opening = closing
    return results


if __name__ == "__main__":
    rows = baseline()
    for row in rows:
        if row["week"] == 1:
            print("\n{subsidiary} ({currency})    Minimum {buffer:,.2f}".format(**row))
            print("Wk  Friday             Opening        Received           Spent         Closing       Shortfall")
        print("{week:2}  {friday} {opening:15,.2f} {received:15,.2f} {spent:15,.2f} "
              "{closing:15,.2f} {shortfall:15,.2f}".format(**row))
    breaches = [r for r in rows if r["shortfall"] > 0]
    if breaches:
        first = min(breaches, key=lambda r: r["week"])
        print("\nFirst breach in week {week} ({friday})   {subsidiary} short by "
              "{currency} {shortfall:,.2f}".format(**first))
    else:
        print("All Friday balances meet the minimum.")
