"""Shared operating-flow scenarios for the agent and fixed-plan analysis."""
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from .data import parse_date, read_csv
from .forecast import START, WEEKS, forecast


def _payroll(row):
    return row["category"].startswith("Payroll")


def _expected_receipt(row):
    return row["status"] == "expected" and Decimal(row["amount"]) > 0


EVENTS = {
    "payroll": _payroll,
    "expected receipts": _expected_receipt,
    "equipment lease": lambda row: "equipment lease" in row["category"].lower(),
    "office rent": lambda row: row["category"] == "Office rent",
    "customer receipts": lambda row: row["category"] == "Customer receipts",
    "milestone payment": lambda row: "milestone" in row["category"].lower(),
}

SCENARIOS = {
    "payroll_earlier": ("payroll one week earlier", _payroll, -1),
    "receipts_late": ("expected receipts two weeks late", _expected_receipt, 2),
}


def _move(day, business_days):
    step = timedelta(days=1 if business_days > 0 else -1)
    for _ in range(abs(business_days)):
        day += step
        while day.weekday() >= 5:
            day += step
    return day


@dataclass(frozen=True)
class Change:
    """One adjustment. Source week filters original dates, not the output week."""
    event: str
    business_days: int = 0
    percent: Decimal | None = None
    target: date | None = None
    source_week: int | None = None

    def __post_init__(self):
        if self.event not in EVENTS:
            raise ValueError("Unknown cash flow category.")
        if sum((bool(self.business_days), self.percent is not None, self.target is not None)) != 1:
            raise ValueError("Choose exactly one amount change, delay or new date.")
        if abs(self.business_days) > WEEKS * 5:
            raise ValueError(f"Use a shift of at most {WEEKS} weeks.")
        if self.percent is not None and self.percent < -100:
            raise ValueError("Cannot reduce an amount by more than 100%.")
        if self.source_week is not None and not 1 <= self.source_week <= WEEKS:
            raise ValueError(f"Choose a week from 1 to {WEEKS}.")
        if self.target and (self.target.weekday() >= 5 or not START <= self.target < START + timedelta(weeks=WEEKS)):
            raise ValueError("Choose a weekday in the forecast window.")


def simulate(change, subsidiary=None):
    """Apply one scenario to fresh data. Preserve named presets for API callers."""
    if isinstance(change, str):
        _, predicate, weeks = SCENARIOS[change]
        event = next(name for name, rule in EVENTS.items() if rule is predicate)
        change = Change(event, business_days=weeks * 5)
    balances = read_csv("cash_balances.csv")
    accounts = {row["subsidiary"]: row for row in balances}
    flows = read_csv("cash_flows.csv")
    affected = 0
    for row in flows:
        name = row["subsidiary"]
        if subsidiary is not None and name != subsidiary:
            continue
        if not EVENTS[change.event](row):
            continue
        day = parse_date(row["date"])
        if change.source_week and (day - START).days // 7 + 1 != change.source_week:
            continue
        affected += 1
        if change.percent is not None:
            adjusted = Decimal(row["amount"]) * (1 + change.percent / 100)
            row["amount"] = adjusted.quantize(Decimal("0.01"))
            continue
        shifted = change.target or _move(day, change.business_days)
        if shifted < START:
            account = accounts[name]
            account["opening_balance"] = Decimal(account["opening_balance"]) + Decimal(row["amount"])
        row["date"] = shifted.isoformat()
    if not affected:
        raise ValueError(f"No matching {change.event} in that company or period.")
    if change.target and affected > 1:
        raise ValueError("Which payment should move? Specify its original week.")
    return forecast(balances, flows)
