"""Derive qualitative facts alongside the original financial evidence."""
from decimal import Decimal

from runway.forecast import baseline

from .accounts import ACCOUNTS, BY_NAME


def relation(value, target):
    return "above" if value > target else "below" if value < target else "at"


def sign(value):
    return "positive" if value > 0 else "negative" if value < 0 else "zero"


def summarize(tool, args, value, funding):
    """Describe computed relationships, never a prepared answer or question match."""
    account = ACCOUNTS.get(args.get("subsidiary"))
    facts = {"metric": tool.replace("_", " ")}
    if account:
        facts["company"] = account
    if tool in ("opening", "balance", "shortfall"):
        phase = "after" if args.get("funded") else "before"
        facts["timing"] = phase + " funding"
        row = next(r for r in baseline() if r["subsidiary"] == account and r["week"] == args["week"])
        if tool == "opening":
            facts["opening cash"] = sign(value)
            facts["cash at start vs Friday minimum"] = relation(Decimal(str(value)), row["buffer"])
        else:
            closing = value
            if tool == "shortfall":
                if args.get("funded"):
                    if funding is None:
                        from .finance import _funding
                        funding = _funding(None)
                    closing = next(r["closing"] for r in funding["weekly"]
                                   if r["week"] == args["week"] and r["subsidiary"] == account)
                else:
                    closing = row["closing"]
            facts["Friday closing cash vs required buffer"] = relation(Decimal(str(closing)), row["buffer"])
            facts["closing cash sign"] = sign(closing)
            facts["buffer shortfall"] = "present" if Decimal(str(closing)) < row["buffer"] else "none"
        return facts
    if tool == "closest":
        row = next(r for r in baseline() if BY_NAME[r["subsidiary"]] == value and r["week"] == args["week"])
        facts.update(company=row["subsidiary"], metric="closest to minimum as a percentage of buffer",
                     position=relation(row["closing"], row["buffer"]) + " minimum")
    elif tool == "first_breach":
        rows = [r for r in baseline() if (account is None or r["subsidiary"] == account)
                and r["week"] == value and r["shortfall"] > 0]
        facts["first buffer breach by"] = [r["subsidiary"] for r in rows]
        facts["timing"] = "before funding"
    elif tool == "plan_cost":
        from .finance import _funding
        from .ledger import cost_breakdown
        totals, _ = cost_breakdown(_funding(funding))
        facts["cost components"] = [k for k, v in totals.items() if v]
        if any(totals.values()):
            facts["largest cost components"] = [k for k, v in totals.items() if v == max(totals.values())]
    elif tool == "sales":
        facts["planned investment sales"] = [trade["target"] for trade in value]
        if value:
            facts["sale dates"] = "same day" if len({a["date"] for a in value}) == 1 else "different days"
            facts["proceeds arrive"] = "same day" if len({a["arrival_date"] for a in value}) == 1 else "different days"
    elif tool == "transfer":
        facts.update(sender=ACCOUNTS[args["sender"]], recipient=ACCOUNTS[args["recipient"]],
                     measure="received" if args["received"] else "sent", amount=sign(value))
    elif tool == "breach_weeks":
        facts["Friday buffer breaches"] = "none" if not value else "multiple" if len(value) > 1 else "single"
        facts["timing"] = "after funding" if args["after_funding"] else "before funding"
    elif tool in ("credit_limit", "interest", "credit_rate", "buffer", "plan_shortfall"):
        facts["amount"] = sign(value)
        if tool == "plan_shortfall":
            facts["metric"] = "sum of remaining Friday buffer gaps after funding"
        if tool == "interest":
            facts["metric"] = "borrowing interest paid"
    elif tool == "cost_breakdown" and any(value.values()):
        facts["costs"] = list(value)
        facts["largest cost components"] = [k for k, v in value.items() if v == max(value.values())]
    else:
        return None
    return facts
