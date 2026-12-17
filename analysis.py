"""Reproduce the fixed-plan stress and one-at-a-time input sensitivity."""
import csv
import tempfile
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from forecast import DATA, baseline, forecast, parse_date, read_csv
from planner import plan, replay


def stress(base):
    flows = read_csv("cash_flows.csv")
    for row in flows:
        if row["status"] == "expected" and Decimal(row["amount"]) > 0:
            row["date"] = (parse_date(row["date"]) + timedelta(days=14)).isoformat()
    late = forecast(read_csv("cash_balances.csv"), flows)
    return replay(late, base)


def sensitivity(base):
    # Each test changes one cell, holding the remaining inputs fixed.
    fields = {"cash_flows": ["amount"], "cash_balances": ["opening_balance", "min_buffer"],
              "credit_lines": ["annual_rate", "limit"], "investments": ["value", "haircut_pct"],
              "transfer_rules": ["fee_pct"]}
    data = {name: read_csv(name + ".csv") for name in fields}
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        for source in DATA.glob("*.csv"):
            (folder / source.name).write_bytes(source.read_bytes())

        def save(name):
            with (folder / (name + ".csv")).open("w", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=data[name][0].keys())
                writer.writeheader()
                writer.writerows(data[name])

        for name, keys in fields.items():
            for i, row in enumerate(data[name], 2):
                for key in keys:
                    original = row[key]
                    if not Decimal(original):
                        continue
                    for scale in ("0.9", "1.1"):
                        row[key] = str(Decimal(original) * Decimal(scale))
                        if name not in ("cash_balances", "cash_flows"):
                            save(name)
                        result = plan(forecast(data["cash_balances"], data["cash_flows"]), folder)
                        change = round(result["cost_usd"] - base["cost_usd"], 2)
                        yield (change, name, i, key, scale, result["cost_usd"], result["shortfall_usd"])
                    row[key] = original
            save(name)


if __name__ == "__main__":
    base = plan(baseline())
    for label, result in [("Baseline", base), ("Fixed trades, receipts +14 days", stress(base))]:
        gaps = [r for r in result["weekly"] if r["shortfall"]]
        print(label, "cost", result["cost_usd"], "summed gaps", result["shortfall_usd"],
              "breaches", len(gaps), "worst", max(gaps, key=lambda r: r["shortfall_usd"], default=None))
    trials = list(sensitivity(base))
    largest = max(trials, key=lambda t: abs(t[0]))
    print(len(trials), "trials. Most sensitive input (cost change, file, line, field, multiplier, cost, gap)")
    for trial in trials:
        if trial[1:4] == largest[1:4]:
            print(trial)
