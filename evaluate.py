"""Run python evaluate.py for a two-model local benchmark, or pass Ollama tags."""
import csv
import json
import sys
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from statistics import mean
from time import perf_counter

from agent import ask

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "takehome-B-data" / "takehome-B-data"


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


def evaluate(model, suite):
    records = []
    for question, tool, args, expected in suite:
        start = perf_counter()
        try:
            actual = ask(question, model=model)
        except Exception as exc:
            actual = dict(error=str(exc), latency_ms=round(1000*(perf_counter()-start), 2), cost_usd=0)
        correct = actual.get("value") == expected
        routed = actual.get("tool") == tool and actual.get("arguments") == args
        records.append(dict(question=question, expected=expected, expected_tool=tool,
                            expected_arguments=args, actual=actual, correct=correct, exact_call=routed))
        print(model, len(records), "OK" if correct and routed else actual, flush=True)
    summary = dict(questions=len(records), accuracy=mean(x["correct"] for x in records),
                   exact_call_rate=mean(x["exact_call"] for x in records),
                   mean_latency_ms=round(mean(x["actual"]["latency_ms"] for x in records), 2),
                   api_cost_usd=sum(x["actual"]["cost_usd"] for x in records),
                   errors=sum("error" in x["actual"] for x in records))
    print(model, summary, flush=True)
    return dict(summary=summary, results=records)


if __name__ == "__main__":
    from server import load_settings
    load_settings()
    suite = list(cases())
    models = sys.argv[1:] or ["qwen3:4b", "qwen2.5-coder:3b"]
    report = {m: evaluate(m, suite) for m in models}
    (ROOT / "evaluation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    if any(r["summary"]["errors"] == len(suite) for r in report.values()):
        raise SystemExit("No successful answers from at least one model. Check Ollama and installed tags.")
