"""Select an allowlisted Python tool with Ollama or a local keyword router."""
import json
import os
import re
import time
from datetime import timedelta
from decimal import Decimal
from urllib.request import Request, urlopen

from forecast import START, forecast, parse_date, read_csv

COUNTRIES = ("US", "UK", "India")
CHANGES = ("payroll_earlier", "receipts_late")
TOOLS = {
    "balance": ("subsidiary", "week"),
    "shortfall": ("subsidiary", "week"),
    "first_breach": (),  # Optional subsidiary
    "closest": ("week",),
    "plan_cost": (),
    "plan_shortfall": (),
    "scenario": ("subsidiary", "week", "change"),
    "unsupported": (),
}
PROMPT = """Select exactly one tool. Return JSON only. Do not calculate anything.
balance: Friday closing cash. shortfall: cash needed to reach the buffer.
Both need subsidiary (US, UK, India) and week (1-13).
first_breach: when or who first falls below the buffer. Only include subsidiary if specified.
closest: nearest to breaching, requires week.
plan_cost: total funding cost. plan_shortfall: unavoidable gap after funding.
scenario: what if payroll moves one week earlier (payroll_earlier) or expected
receipts arrive two weeks late (receipts_late). Needs subsidiary, change, week (default 13).
Other questions: unsupported. Omit irrelevant fields.
Example: US cash week 3? {"tool":"balance","subsidiary":"US","week":3}
Example: What if India's payroll moves a week earlier?
{"tool":"scenario","subsidiary":"India","week":13,"change":"payroll_earlier"}
Example: How much does the plan cost? {"tool":"plan_cost"}"""
SCHEMA = {
    "type": "object", "required": ["tool"], "additionalProperties": False,
    "properties": {
        "tool": {"type": "string", "enum": list(TOOLS)},
        "subsidiary": {"type": "string", "enum": list(COUNTRIES)},
        "week": {"type": "integer", "minimum": 1, "maximum": 13},
        "change": {"type": "string", "enum": list(CHANGES)},
    },
}


def model_route(question, model):
    # Only send the question and tool descriptions. Do not silently fall back on errors.
    host = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
    payload = dict(model=model, stream=False, format=SCHEMA, think=False,
                   messages=[{"role": "system", "content": PROMPT},
                             {"role": "user", "content": question + " /no_think"}],
                   options={"temperature": 0, "num_predict": 128})
    request = Request(host + "/api/chat", data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=180) as response:
        data = json.load(response)
    return json.loads(data["message"]["content"])


def offline_route(question):
    text = question.lower()
    args = {}
    match = re.search(r"\bweek\s*#?\s*(\d+)", text)
    if match:
        args["week"] = int(match[1])
    for country in COUNTRIES:
        if re.search(rf"\b{country.lower()}\b", text):
            args["subsidiary"] = country
            break
    if re.search("earl|late|delay|what if|move", text):
        if "payroll" in text and "earl" in text and not re.search(r"(two|[2-9]) weeks?", text):
            change = "payroll_earlier"
        elif re.search("receipt|expected|customer", text) and re.search("(two|2) weeks?", text):
            change = "receipts_late"
        else:
            return {"tool": "unsupported"}
        return dict(args, tool="scenario", change=change, week=args.get("week", 13))
    if re.search("closest|nearest", text):
        return dict(args, tool="closest")
    if re.search("cost|fees", text):
        return dict(args, tool="plan_cost")
    if re.search("unavoidable|after funding|remaining gap|plan shortfall", text):
        return dict(args, tool="plan_shortfall")
    if re.search("first|when", text) and re.search("breach|below|short|buffer", text):
        return dict(args, tool="first_breach")
    if re.search("short|gap|deficit|need", text):
        return dict(args, tool="shortfall")
    if re.search("balance|cash|closing", text):
        return dict(args, tool="balance")
    return {"tool": "unsupported"}


def run_tool(tool, args, funding=None):
    if tool not in TOOLS or tool == "unsupported":
        raise ValueError("Ask about weekly cash, a breach, a funding cost or a supported scenario.")
    if set(args) != set(TOOLS[tool]) and not (tool == "first_breach" and set(args) == {"subsidiary"}):
        raise ValueError(f"Check the inputs for {tool}. Required fields: {TOOLS[tool]}")
    country = args.get("subsidiary")
    week = args.get("week")
    if "week" in args and (type(week) is not int or not 1 <= week <= 13):
        raise ValueError("Choose a week from 1 to 13.")
    if "subsidiary" in args and country not in COUNTRIES:
        raise ValueError("Specify US, UK or India.")
    balances = read_csv("cash_balances.csv")
    flows = read_csv("cash_flows.csv")
    rows = forecast(balances, flows)
    if tool in ("plan_cost", "plan_shortfall"):
        from planner import plan
        result = funding if funding is not None else plan(rows)
        field = "cost_usd" if tool == "plan_cost" else "shortfall_usd"
        label = "Funding cost" if tool == "plan_cost" else "Total remaining weekly shortfalls"
        value = round(float(result[field]), 2)
        return value, f"{label} over 13 weeks is USD {value:,.2f}."
    if country:
        rows = [r for r in rows if r["subsidiary"] == f"Halden {country}"]
    if tool == "first_breach":
        breach = min((r for r in rows if r["shortfall"]), key=lambda r: r["week"], default=None)
        if not breach:
            return None, "No buffer breach in the forecast."
        return breach["week"], ("{subsidiary} first breaches in week {week} ({friday}), "
                                "short by {currency} {shortfall:,.2f} before funding.").format(**breach)
    if tool == "closest":
        def margin(row):
            return (row["closing"] - row["buffer"]) / row["buffer"]
        row = min((r for r in rows if r["week"] == week), key=lambda r: abs(margin(r)))
        side = "below" if margin(row) < 0 else "above"
        return row["subsidiary"].split()[-1], (
            f"{row['subsidiary']} is closest in week {week}, "
            f"{abs(margin(row)):.2%} {side} its buffer before funding.")
    if tool == "scenario":
        change = args["change"]
        if change not in CHANGES:
            raise ValueError("Choose earlier payroll or late receipts.")
        earlier = change == "payroll_earlier"
        for flow in flows:
            if flow["subsidiary"] != f"Halden {country}":
                continue
            affected = (flow["category"].startswith("Payroll") if earlier else
                        flow["status"] == "expected" and Decimal(flow["amount"]) > 0)
            if affected:
                shifted = parse_date(flow["date"]) + timedelta(weeks=-1 if earlier else 2)
                if shifted < START:
                    account = next(b for b in balances if b["subsidiary"] == flow["subsidiary"])
                    account["opening_balance"] = Decimal(account["opening_balance"]) + Decimal(flow["amount"])
                flow["date"] = shifted.isoformat()
        revised = [r for r in forecast(balances, flows) if r["subsidiary"] == f"Halden {country}"]
        current = revised[week - 1]
        changes = ", ".join(f"W{r['week']} {r['closing']:,.2f}" for r, base in zip(revised, rows)
                            if r["closing"] != base["closing"])
        label = "payroll one week earlier" if earlier else "expected receipts two weeks late"
        return float(current["closing"]), (
            f"With {label}, {country} closes week {week} at {current['currency']} "
            f"{current['closing']:,.2f} before funding. Changed Friday balances "
            f"({current['currency']}): {changes or 'none'}.")
    row = rows[week - 1]
    field = "closing" if tool == "balance" else "shortfall"
    value = float(row[field])
    return value, f"{country} week {week} {tool} before funding is {row['currency']} {value:,.2f}."


def ask(question, model="offline", *, funding=None):
    start = time.perf_counter()
    if not isinstance(question, str) or not 0 < len(question.strip()) <= 1000:
        raise ValueError("Enter a question of up to 1,000 characters.")
    args = offline_route(question) if model == "offline" else model_route(question, model)
    tool = args.pop("tool")
    if model != "offline" and tool in TOOLS:
        allowed = ("subsidiary",) if tool == "first_breach" else TOOLS[tool]
        args = {key: args[key] for key in allowed if key in args}
    value, answer = run_tool(tool, args, funding)
    return dict(model=model, tool=tool, arguments=args, value=value, answer=answer,
                latency_ms=round((time.perf_counter() - start) * 1000, 2), cost_usd=0.0)
