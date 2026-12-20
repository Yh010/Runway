"""Extra live questions. Require the actual call trace, not a substring match."""
import json
from pathlib import Path

from ..agent import ask
from ..forecast import baseline
from ..funding import plan
from ..settings import DEFAULT_MODEL

EXTRA = [
    ("How much did the US receive from India in week 2?", ["transfer"], 111354.23),
    ("US opening and closing balances for week 2", ["opening", "balance"], [546531.35, -1338508.38]),
    ("UK cash on January 14, 2027", [], None),
    ("US cash in week 0", [], None),
    ("US cash week 1 on January 15", [], None),
    ("Compare Germany and UK closing balances in week 4", [], None),
    ("What if India's payroll decreases by 110%?", [], None),
    ("If India payroll moves earlier, what changes?", [], None),
    ("Tell me what the UK has left in the bank at the end of W4", ["balance"], 59494.49),
    ("Which weeks does India breach after funding?", ["breach_weeks"], []),
    ("What is the US shortfall after funding in week 2?", ["shortfall"], 20820.38),
    ("How much could the US borrow under its credit facility?", ["credit_limit"], 350000),
]


def check(model=DEFAULT_MODEL):
    funding = plan(baseline())
    records = []
    for question, expected_calls, expected_value in EXTRA:
        try:
            result = ask(question, model, funding=funding)
            actual = [step["tool"] for step in result["calls"]]
            passed = actual == expected_calls and result["value"] == expected_value
        except ValueError as exc:
            result = dict(error=str(exc))
            passed = not expected_calls and not isinstance(exc, json.JSONDecodeError)
        except (OSError, RuntimeError) as exc:
            result, passed = dict(error=str(exc)), False
        print("PASS" if passed else "FAIL", question, flush=True)
        records.append(dict(question=question, expected_calls=expected_calls,
                            expected_value=expected_value, passed=passed, response=result))
    return dict(model=model, passed=sum(r["passed"] for r in records), records=records)


if __name__ == "__main__":
    Path("reports").mkdir(exist_ok=True)
    Path("reports/edges.json").write_text(json.dumps(check(), indent=2), encoding="utf-8")
