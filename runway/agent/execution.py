"""Execute only prepared plans. The language model never supplies a numeric result."""
from . import finance, insights, whatif
from .registry import run_tool
from .accounts import OPTIONS

HELP = (f"I can compare {OPTIONS} cash balances before or after funding, explain "
        "shortfalls and transfers, and test what-if scenarios. Try 'Why does US cash drop "
        "in week 2?' or 'What if India payroll moves two weeks earlier?'")


def _run(step, funding):
    tool, args = step["tool"], step["arguments"]
    if tool == "help":
        return dict(**step, value=None, answer=HELP)
    if tool in finance.TOOLS:
        return finance.execute(step, funding)
    value, answer = run_tool(tool, args, funding)
    return dict(**step, value=value, answer=answer)


def execute(plans, funding):
    results = []
    for plan in plans:
        if plan.scenario:
            results.append(whatif.execute(plan.scenario, funding))
        else:
            for step in plan.calls:
                row = _run(step, funding)
                if "facts" not in row:
                    facts = insights.summarize(step["tool"], step["arguments"], row["value"], funding)
                    if facts:
                        row["facts"] = facts
                results.append(row)
    calls = [step for plan in plans for step in plan.calls]
    if len(results) == 1:
        return dict(results[0], calls=calls)
    return dict(tool="compare" if len(plans) == 1 else "multi", arguments={"steps": calls},
                facts=[row.get("facts", row["answer"]) for row in results],
                value=[row["value"] for row in results], calls=calls,
                answer="\n".join(row["answer"] for row in results))
