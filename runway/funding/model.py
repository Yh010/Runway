"""Translate local-currency transactions into columns of Friday cash effects."""

from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np

from runway.data import parse_date, read_csv


def load_rates(folder):
    return {
        (row["currency"], parse_date(row["date"])): float(row["rate_to_usd"])
        for row in read_csv("fx_rates.csv", folder)
    }


def _settlement(start, days):
    day = start
    for _ in range(days):
        day += timedelta(days=1)
        while day.weekday() >= 5:
            day += timedelta(days=1)
    return day


@dataclass(frozen=True)
class Decision:
    """A unit of sale, transfer or outstanding debt in the source currency."""

    kind: str
    subsidiary: str
    day: date
    effect: np.ndarray
    unit_cost_usd: float
    limit: float | None
    target: str
    arrival: date
    rate: float  # Net proceeds per unit for trades, weekly interest for debt.


class FundingModel:
    """Rows match the forecast order. Each column represents one decision."""

    def __init__(self, rows, folder):
        self.rows = rows
        self.rates = load_rates(folder)
        self.currencies = {r["subsidiary"]: r["currency"] for r in rows}
        self.fridays = sorted({r["friday"] for r in rows})
        self.headroom = np.array([float(r["closing"] - r["buffer"]) for r in rows])
        self.fx = np.array([self.rates[r["currency"], r["friday"]] for r in rows])
        self.decisions = [
            *self._sales(read_csv("investments.csv", folder)),
            *self._loans(read_csv("credit_lines.csv", folder)),
            *self._transfers(read_csv("transfer_rules.csv", folder)),
        ]
        self.cash = np.column_stack([d.effect for d in self.decisions])

    def _from_date(self, name, day):
        """A deposit changes every subsequent Friday balance at this company."""
        return np.array([
            float(r["subsidiary"] == name and r["friday"] >= day) for r in self.rows
        ])

    def _usd(self, name, day):
        return self.rates[self.currencies[name], day]

    def _sales(self, assets):
        # No holding costs, so any portion sold can settle as early as possible.
        start = self.fridays[0] - timedelta(days=4)
        for asset in assets:
            name = asset["subsidiary"]
            arrival = _settlement(start, int(asset["settlement_days"]))
            if arrival > self.fridays[-1]:
                continue
            haircut = float(asset["haircut_pct"]) / 100
            yield Decision(
                "sell", name, start, self._from_date(name, arrival) * (1 - haircut),
                haircut * self._usd(name, start), float(asset["value"]),
                asset["investment_id"], arrival, 1 - haircut,
            )

    def _loans(self, lines):
        for line in lines:
            name = line["subsidiary"]
            rate = float(line["annual_rate"]) / (100 * 52)
            for friday in self.fridays:
                # Principal affects only this Friday. Interest persists after repayment.
                effect = self._from_date(name, friday) * (1 - rate)
                effect -= self._from_date(name, friday + timedelta(days=1))
                yield Decision(
                    "loan", name, friday, effect, rate * self._usd(name, friday),
                    float(line["limit"]), "Bank", friday, rate,
                )

    def _transfers(self, routes):
        for route in routes:
            sender = route["from_subsidiary"]
            recipient = route["to_subsidiary"]
            fee = float(route["fee_pct"]) / 100
            # Keep the latest dispatch among equivalent rates and Friday effects.
            seen = set()
            for friday in reversed(self.fridays):
                for offset in range(5):
                    day = friday - timedelta(days=offset)
                    arrival = _settlement(day, int(route["transit_days"]))
                    if arrival > self.fridays[-1]:
                        continue
                    usd = self._usd(sender, day)
                    net = usd * (1 - fee) / self._usd(recipient, day)
                    key = (friday, arrival.isocalendar()[:2], usd, net)
                    if key in seen:
                        continue
                    seen.add(key)
                    effect = net * self._from_date(recipient, arrival) - self._from_date(sender, day)
                    yield Decision("transfer", sender, day, effect, usd * fee, None, recipient, arrival, net)
