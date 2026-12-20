"""Calculate Friday cash balances in local currency, before funding."""
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from .data import DATA, parse_date, read_csv

START = date(2027, 1, 4)
WEEKS = 13
ZERO = Decimal("0.00")


def baseline():
    return forecast(read_csv("cash_balances.csv"), read_csv("cash_flows.csv"))


def _index_accounts(balances):
    accounts = {}
    for account in balances:
        name = account.get("subsidiary")
        if not name or not name.strip() or not (account.get("currency") or "").strip():
            raise ValueError("Each opening balance needs a subsidiary and currency")
        if name in accounts:
            raise ValueError(f"Duplicate opening balance for {name}")
        accounts[name] = account

    return accounts


def _group_transactions(accounts, flows):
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
        if 1 <= week <= WEEKS:
            transactions[name, week].append(Decimal(flow["amount"]))

    return transactions


def forecast(balances, flows):
    """Return one row per company and Friday. All receipts arrive as dated."""
    accounts = _index_accounts(balances)
    transactions = _group_transactions(accounts, flows)
    results = []
    for name, account in accounts.items():
        opening = Decimal(account["opening_balance"])
        buffer = Decimal(account["min_buffer"])
        for week in range(1, WEEKS + 1):
            amounts = transactions[name, week]
            received = sum((v for v in amounts if v > 0), ZERO)
            spent = sum((-v for v in amounts if v < 0), ZERO)
            closing = opening + received - spent
            shortfall = max(ZERO, buffer - closing)
            results.append({
                "subsidiary": name,
                "currency": account["currency"],
                "week": week,
                "friday": START + timedelta(weeks=week - 1, days=4),
                "opening": opening,
                "received": received,
                "spent": spent,
                "closing": closing,
                "buffer": buffer,
                "shortfall": shortfall,
            })
            opening = closing
    return results
