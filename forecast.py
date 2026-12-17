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
    try:
        value = (raw or "").strip()
        fmt = "%Y-%m-%d" if value[:4].isdigit() else "%d-%m-%Y"
        return datetime.strptime(value, fmt).date()
    except (AttributeError, ValueError) as exc:
        raise ValueError(f"Invalid date {raw!r}, expected YYYY-MM-DD or DD-MM-YYYY") from exc


def baseline():
    return forecast(read_csv("cash_balances.csv"), read_csv("cash_flows.csv"))


def forecast(balances, flows):
    accounts = {}
    for account in balances:
        name = account.get("subsidiary")
        if not name or not name.strip() or not (account.get("currency") or "").strip():
            raise ValueError("Each opening balance needs a subsidiary and currency")
        if name in accounts:
            raise ValueError(f"Duplicate opening balance for {name}")
        accounts[name] = account

    # Assume expected receipts arrive on time. Keep every supplied row.
    transactions = defaultdict(list)
    for flow in flows:
        name = flow.get("subsidiary")
        if name not in accounts:
            raise ValueError(f"Unknown subsidiary {name!r} in cash flows")
        if flow.get("currency") != accounts[name]["currency"]:
            raise ValueError(f"Currency mismatch for {name}, expected {accounts[name]['currency']}")
        day = parse_date(flow.get("date"))
        if day.weekday() >= 5:
            raise ValueError(f"Weekend cash flow for {name} on {day}")
        # Scenarios may shift receipts beyond the last Friday or adjust opening cash.
        week = (day - START).days // 7 + 1
        if 1 <= week <= 13:
            transactions[name, week].append(Decimal(flow["amount"]))

    results = []
    for name, account in accounts.items():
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
