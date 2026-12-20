"""Score values and exact tool arguments independently for each question."""
from statistics import mean
from time import perf_counter

from ..agent import ask


def evaluate(model, suite, *, answer=ask):
    records = []
    for question, tool, args, expected in suite:
        start = perf_counter()
        try:
            actual = answer(question, model=model)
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
