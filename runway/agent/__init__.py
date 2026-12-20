"""Understand, plan, validate, execute, explain and verify a cash question."""
import time

from . import details, execution, grounding, planning
from .registry import CHANGES, COUNTRIES, REGISTRY, TOOLS, run_tool
from .routing import PROMPT, SCHEMA, model_route
from runway.settings import DEFAULT_MODEL


def ask(question, model=DEFAULT_MODEL, *, funding=None, context=None):
    start = time.perf_counter()
    if not isinstance(question, str) or not 0 < len(question.strip()) <= 1000:
        raise ValueError("Enter a question of up to 1,000 characters.")
    resolved = question.strip()
    plans = planning.build(resolved, model, model_route, context)
    result = execution.execute(plans, funding)
    result["evidence"] = result["answer"]
    if result["tool"] == "help":
        result["verification"] = {"status": "help"}
    else:
        grounding.explain(resolved, result, model)
    # Preserve the validated scope across consecutive follow-ups.
    if len(plans) == 1 and len(plans[0].calls) == 1:
        args = plans[0].calls[0]["arguments"]
        if "subsidiary" in args and "week" in args:
            resolved = f"{plans[0].intent} {args['subsidiary']} week {args['week']}"
    return dict(result, model=model, detail_model=details.detail_model(model), context={"question": resolved},
                plan=[p.trace() for p in plans],
                latency_ms=round((time.perf_counter() - start) * 1000, 2), cost_usd=0.0)
