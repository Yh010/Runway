"""Extract explicit scenario parameters. Financial arithmetic stays in Python."""
import re
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from runway.data import read_csv
from runway.forecast import START, WEEKS, baseline
from runway.funding import plan, replay
from runway.scenarios import Change, EVENTS, SCENARIOS, simulate

from .accounts import ACCOUNTS, BY_NAME, OPTIONS
from .scope import DATE, WEEK
from .insights import relation
from . import details
from .routing import generate, schema

ACTIONS = ["earlier", "later", "increase", "decrease", "date", "invalid"]
METHODS = ["cash", "plan", "replay", "funded_cash"]
SPEC = schema(event=dict(type="string", enum=[*EVENTS, "invalid"]),
              action=dict(type="string", enum=ACTIONS),
              funding=dict(type="string", enum=METHODS),
              group=dict(type="boolean"), source=dict(type="boolean"))


def propose(question, model):
    fields = generate(model, """Choose one event and change. Multiple events or unclear direction = invalid.
Use date for a specific new payment date. group=true for every or all flows across companies.
source means the numbered week identifies which original payment to modify,
not merely the reporting week. Funding choice:
cash = default for timing changes or weekly cash;
plan = optimize for cost, or amount changes without a reporting week;
funded_cash = weekly cash after reoptimization;
replay = test survival of the existing plan under stress.""", question, SPEC)
    if not isinstance(fields, dict) or set(fields) != set(SPEC["required"]):
        raise ValueError("Incomplete scenario choice.")
    if WEEK.search(question):
        fields["source"] = not details.decide(model, question, details.REPORT, "report")
    elif fields["action"] in ("increase", "decrease") and fields["funding"] == "cash":
        if details.decide(model, question, details.OPTIMIZE, "optimize"):
            fields["funding"] = "plan"
    return fields


NUMBERS = "zero one two three four five six seven eight nine ten eleven twelve thirteen".split()
DURATION = re.compile(
    r"(?<![.\d])\b(\d+|a|an|" + "|".join(NUMBERS) + r")[ -]+(weeks?|(?:business )?days?)\b"
)
PERCENT = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)\s*(?:%|percent\b)")


def _target_date(raw):
    value = raw.replace(",", "")
    if not value[:1].isdigit() and len(value.split()) == 2:
        value += f" {START.year}"
    for fmt in ("%Y-%m-%d", "%B %d %Y", "%b %d %Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            pass
    raise ValueError("Specify a valid date, for example January 15, 2027.")


def _arguments(change, country, week):
    args = dict(subsidiary=country, week=week)
    if change.source_week:
        args["source_week"] = change.source_week
    if change.percent is not None:
        return dict(args, change=change.event, percent=float(change.percent))
    if change.target:
        return dict(args, change=change.event, target=change.target.isoformat())
    for key, (_, predicate, weeks) in SCENARIOS.items():
        if EVENTS[change.event] is predicate and change.business_days == weeks * 5:
            return dict(args, change=key)
    return dict(args, change=change.event, business_days=change.business_days)


def _cash(rows, base, name, week, label):
    selected = [r for r in rows if r["subsidiary"] == name]
    before = [r for r in base if r["subsidiary"] == name]
    current = selected[week - 1]
    changes = ", ".join(
        f"W{r['week']} {r['closing']:,.2f}"
        for r, original in zip(selected, before) if r["closing"] != original["closing"]
    )
    answer = (
        f"With {label}, {BY_NAME[name]} closes week {week} at {current['currency']} "
        f"{current['closing']:,.2f} before funding. Changed Friday balances "
        f"({current['currency']}): {changes or 'none'}."
    )
    return float(current["closing"]), answer


def _funded(result, original, label, fixed):
    gaps = [r for r in result["weekly"] if r["shortfall"] > 0]
    if fixed:
        verdict = "No, the original plan fails" if gaps else "Yes, the original plan holds"
        answer = f"{verdict} with {label}. Fixed trades leave {len(gaps)} company-week breaches."
        value = result["shortfall_usd"]
    else:
        value = result["cost_usd"]
        answer = (f"With {label}, re-optimized funding costs USD {value:,.2f} "
                  f"(original USD {original['cost_usd']:,.2f}).")
    answer += f" Summed Friday gaps are USD {result['shortfall_usd']:,.2f}."
    if gaps:
        worst = max(gaps, key=lambda r: r["shortfall_usd"])
        answer += " Largest gap: {subsidiary} in week {week}, {currency} {shortfall:,.2f}.".format(**worst)
    return value, answer


@dataclass(frozen=True)
class ScenarioPlan:
    change: Change
    country: str | None
    week: int | None
    label: str
    funding_tool: str | None
    after_funding: bool

    @property
    def calls(self):
        args = _arguments(self.change, self.country, self.week or WEEKS)
        steps = [dict(tool="scenario", arguments=args)]
        if self.funding_tool:
            steps.append(dict(tool=self.funding_tool, arguments={}))
        return steps


def prepare(fields, question, country, week):
    """Bind the model's selected operation to literal quantities from the request."""
    event = fields["event"]
    action = fields["action"]
    method = fields["funding"]
    if (not isinstance(event, str) or event not in EVENTS or action not in ACTIONS
            or action == "invalid" or method not in METHODS):
        raise ValueError("Specify one supported change and funding method.")
    owners = {row["subsidiary"] for row in read_csv("cash_flows.csv") if EVENTS[event](row)}
    if not owners:
        raise ValueError(f"No scheduled {event} in the supplied data.")
    if country and (country not in ACCOUNTS or ACCOUNTS[country] not in owners):
        raise ValueError(f"No scheduled {event} for {country}.")
    if country is None and not fields["group"]:
        if len(owners) != 1:
            raise ValueError(f"Specify a subsidiary from {OPTIONS} or all subsidiaries.")
        country = BY_NAME[next(iter(owners))]
    source = week if fields["source"] else None
    text = question.lower()
    amounts = PERCENT.findall(text)
    shifts = DURATION.findall(text)
    dates = DATE.findall(text)
    if len(amounts) + len(shifts) + len(dates) != 1:
        raise ValueError("Specify exactly one percentage, time shift or target date.")
    if action in ("increase", "decrease") and amounts:
        pct = Decimal(amounts[0]) * (1 if action == "increase" else -1)
        change = Change(event, percent=pct, source_week=source)
        label = f"{event} {pct:+}%"
    elif action in ("earlier", "later") and shifts:
        raw, unit = shifts[0]
        count = int(raw) if raw.isdigit() else NUMBERS.index(raw) if raw in NUMBERS else 1
        days = count * (5 if unit.startswith("week") else 1)
        change = Change(event, business_days=days if action == "later" else -days, source_week=source)
        label = f"{event} {count} {unit} {action}"
    elif action == "date" and dates:
        change = Change(event, target=_target_date(dates[0]), source_week=source)
        label = f"{event} moved to {change.target}"
    else:
        raise ValueError("The change does not match the supplied quantity.")
    if source:
        label += f" (week {source} payment)"
    if not country and method not in ("plan", "replay"):
        raise ValueError("Select a company or a group funding scenario.")
    if method == "funded_cash" and not week:
        raise ValueError("Specify the week for the funded balance.")
    return ScenarioPlan(change, country, week, label,
                        None if method == "cash" else "plan" if method == "funded_cash" else method,
                        method == "funded_cash")


def execute(prepared, funding):
    """Run only the validated scenario and its requested funding operation."""
    calls = prepared.calls
    args = calls[0]["arguments"]
    name = ACCOUNTS[prepared.country] if prepared.country else None
    base = baseline()
    rows = simulate(prepared.change, name)
    change = prepared.change
    facts = {"flow": change.event, "scope": name or "group"}
    if change.percent is None:
        facts["payment amount"] = "unchanged"
    if change.percent is not None:
        facts["amount vs original"] = relation(change.percent, 0)
    elif change.target:
        facts["timing"] = "rescheduled"
    else:
        facts["timing"] = "earlier" if change.business_days < 0 else "later"
    if name:
        value, answer = _cash(rows, base, name, args["week"], prepared.label)
        pairs = [(r["closing"], b["closing"]) for r, b in zip(rows, base) if r["subsidiary"] == name]
        if not prepared.funding_tool:
            facts["affected Friday cash balances vs baseline"] = sorted({relation(a, b) for a, b in pairs if a != b})
            facts["closing cash vs baseline for reported week"] = relation(*pairs[args["week"] - 1])
    if prepared.funding_tool:
        original = funding or plan(base)
        fixed = prepared.funding_tool == "replay"
        result = replay(rows, original) if fixed else plan(rows)
        facts["funding"] = "original trades replayed" if fixed else "reoptimized"
        facts["Friday shortfalls"] = "remain" if result["shortfall_usd"] else "none"
        if not fixed:
            facts["funding cost vs original"] = relation(result["cost_usd"], original["cost_usd"])
        value, summary = _funded(result, original, prepared.label, fixed)
        answer = summary + (" " + answer if name and prepared.week else "")
        if name and prepared.after_funding:
            row = next(r for r in result["weekly"]
                       if r["subsidiary"] == name and r["week"] == prepared.week)
            value = row["closing"]
            original_row = next(r for r in original["weekly"]
                                if r["subsidiary"] == name and r["week"] == prepared.week)
            facts["funded closing cash vs original"] = relation(value, original_row["closing"])
            answer += " After funding, {subsidiary} closes week {week} at {currency} {closing:,.2f}.".format(**row)
    return dict(tool="scenario", arguments=args, answer=answer, value=value, calls=calls, facts=facts)
