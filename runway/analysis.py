"""Fixed-plan stress tests and one-at-a-time input sensitivity."""
import csv
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import NamedTuple

from .data import DATA, read_csv
from .forecast import forecast
from .funding import plan, replay
from .scenarios import simulate

FIELDS = {
    "cash_flows": ("amount",),
    "cash_balances": ("opening_balance", "min_buffer"),
    "credit_lines": ("annual_rate", "limit"),
    "investments": ("value", "haircut_pct"),
    "transfer_rules": ("fee_pct",),
    "fx_rates": ("rate_to_usd",),
}


class Trial(NamedTuple):
    cost_change: float
    table: str
    line: int
    field: str
    scale: str
    cost: float
    gap: float


def stress(base):
    """Keep trades fixed so the result measures the original plan's resilience."""
    return replay(simulate("receipts_late"), base)


def _save(path, rows):
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def _variants(rows, fields):
    for index, row in enumerate(rows):
        for field in fields:
            # USD is the numeraire, so its rate to itself must stay at one.
            if field == "rate_to_usd" and row["currency"] == "USD":
                continue
            original = Decimal(row[field])
            if original == 0:
                continue
            for scale in ("0.9", "1.1"):
                variant = rows.copy()
                variant[index] = row | {field: str(original * Decimal(scale))}
                yield index + 2, field, scale, variant


def sensitivity(base):
    """Re-optimize each trial in isolation without editing the original CSVs."""
    data = {name: read_csv(name + ".csv") for name in FIELDS}
    operating_tables = {"cash_balances", "cash_flows"}
    with TemporaryDirectory() as temp:
        folder = Path(temp)
        for source in DATA.glob("*.csv"):
            (folder / source.name).write_bytes(source.read_bytes())

        for name, fields in FIELDS.items():
            path = folder / (name + ".csv")
            for line, field, scale, variant in _variants(data[name], fields):
                inputs = data | {name: variant}
                if name not in operating_tables:
                    _save(path, variant)
                rows = forecast(inputs["cash_balances"], inputs["cash_flows"])
                result = plan(rows, folder)
                change = round(result["cost_usd"] - base["cost_usd"], 2)
                yield Trial(change, name, line, field, scale, result["cost_usd"], result["shortfall_usd"])
            if name not in operating_tables:
                _save(path, data[name])
