"""Narrow semantic decisions for the local planner, using structured model calls."""
import os

from .routing import generate, schema
from runway.settings import DEFAULT_MODEL, DEFAULT_DETAIL_MODEL

METRIC = ('Extract the requested types of cash balance. Return {"metric":"opening"} for start only, '
          '{"metric":"both"} for start and end together, {"metric":"closing"} for end only or unspecified.')
PHASE = ('Which phase of the funding plan? Output {"phase":"after"} if explicitly after the funding plan. '
         'Output {"phase":"both"} if both before and after are requested. '
         'Output {"phase":"before"} if before funding or funding is unspecified.')
INTEREST = ('Is the question about how much interest is paid? Return {"payment":true} '
            'for an amount of interest paid, {"payment":false} for annual rate.')
REPORT = ('Is the given week the week to REPORT closing cash? Return {"report":true} '
          'if asking for closing cash in that week or {"report":false} for changing that specific payment.')
OPTIMIZE = ('Is the user asking for the cost of an altered plan? Default to re-optimizing unscoped amount changes. '
            'Return {"optimize":true} for an amount change with no report week, {"optimize":false} for timing shifts.')
HELP = ('Is this a greeting or asking about your capabilities? Return {"help":true} '
        'for greeting or capabilities, {"help":false} for unrelated topics.')


def detail_model(model):
    return os.getenv("RUNWAY_DETAIL_MODEL") or (DEFAULT_DETAIL_MODEL if model == DEFAULT_MODEL else model)


def decide(model, question, prompt, field):
    data = generate(detail_model(model), prompt, question.upper(), schema(**{field: dict(type="boolean")}))
    if not isinstance(data, dict) or set(data) != {field} or type(data[field]) is not bool:
        raise ValueError("Incomplete tool arguments. Please clarify the request.")
    return data[field]


def refine(model, question, steps):
    """The first call selects metrics. A specialist resolves their parameters."""
    if any(type(step) is not str for step in steps):
        raise ValueError("Invalid operation.")
    if steps == ["help"]:
        return steps if decide(model, question, HELP, "help") else ["unsupported"]
    tools = {s.removeprefix("funded_") for s in steps}
    if tools <= {"credit_rate", "interest"} and len(steps) == 1:
        return ["interest" if decide(model, question, INTEREST, "payment") else "credit_rate"]
    weekly = {"opening", "balance", "shortfall", "breach_weeks"}
    if tools <= weekly:
        if tools == {"opening"} and len(steps) == 1:
            choice = generate(detail_model(model), METRIC, question.upper(),
                              schema(metric=dict(type="string", enum=["opening", "closing", "both"])))
            if choice == {"metric": "both"}:
                steps = ["opening", "balance"]
            elif choice != {"metric": "opening"}:
                raise ValueError("Please clarify the balance type.")
        choice = generate(detail_model(model), PHASE, question.upper(),
                          schema(phase=dict(type="string", enum=["before", "after", "both"])))
        if (not isinstance(choice, dict) or set(choice) != {"phase"}
                or choice["phase"] not in ("before", "after", "both")):
            raise ValueError("Please specify the funding phase.")
        phases = ("", "funded_") if choice["phase"] == "both" else (
            "funded_" if choice["phase"] == "after" else "",)
        metrics = dict.fromkeys(s.removeprefix("funded_") for s in steps)
        return [prefix + metric for metric in metrics for prefix in phases]
    return steps
