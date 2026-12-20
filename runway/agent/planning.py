"""Validate model decisions and bind literal inputs before executing any operation."""
import json
from dataclasses import dataclass

from . import details, weekly, whatif
from .accounts import OPTIONS
from .routing import CATALOG, PROMPT, generate, schema
from .scope import extract

UNSUPPORTED = f"I only cover cash forecasts and funding for {OPTIONS}. Please specify a supported request."


@dataclass
class Plan:
    intent: str
    calls: list[dict]
    scenario: object = None
    initial: list[str] | None = None

    def trace(self):
        return dict(intent=self.intent, proposed=self.initial or [self.intent], steps=self.calls,
                    adjusted=bool(self.initial and self.intent not in self.initial))


def build(question, model, propose, context=None):
    if model == "offline":
        raise RuntimeError("Natural-language questions require a running Ollama model.")
    if context is not None and (not isinstance(context, dict) or
                                not isinstance(context.get("question"), str) or
                                len(context["question"]) > 1000):
        raise ValueError("Invalid conversation context.")
    plans = []
    parts = question.split(";")
    if len(parts) > 3:
        raise ValueError("Ask at most three separate questions.")
    for part in parts:
        if not part.strip():
            continue
        draft = propose(part, model)
        initial = draft.pop("initial", None) if isinstance(draft, dict) else None
        if initial is not None and (not isinstance(initial, list) or any(
                type(op) is not str or op not in CATALOG for op in initial)):
            raise ValueError("Invalid initial tool selection.")
        if context and any(draft == dict(steps=[op], inherit=False)
                           for op in weekly.GROUP_TOOLS | {"unsupported"}):
            # A group operation cannot consume an account scope. Ask the model
            # whether this is a continuation before rejecting the ambiguous plan.
            scope = extract(part)
            if scope.countries or (scope.week and draft["steps"] != ["closest"]):
                prior = context["question"].split(" ", 1)[0]
                if prior in CATALOG and prior not in ("scenario", "unsupported", "help", "followup"):
                    prompt = ("Select the correct operation for a follow-up from the previous question, "
                              "or unsupported for unrelated topics. Output JSON with primary and additional.\n"
                              + PROMPT)
                    choice = generate(
                        details.detail_model(model), prompt,
                        json.dumps({"previous": context["question"], "current": part}),
                        schema(primary=dict(type="string", enum=[prior, "unsupported"]),
                               additional=dict(type="string", enum=["none"])),
                    )
                    if choice == {"primary": prior, "additional": "none"}:
                        draft = dict(steps=[prior], inherit=True)
        if draft == dict(steps=["followup"], inherit=False):
            if not context:
                raise ValueError("Please include the metric, subsidiary and week.")
            prompt = json.dumps({"previous": context["question"], "current": part})
            draft = propose("Resolve this continuation using the previous metric. " + prompt, model)
            if isinstance(draft, dict):
                draft.pop("initial", None)
                draft = dict(draft, inherit=True)
        if (not isinstance(draft, dict) or set(draft) != {"steps", "inherit"}
                or type(draft["inherit"]) is not bool or not isinstance(draft["steps"], list)
                or not 1 <= len(draft["steps"]) <= 5
                or any(type(t) is not str or t not in CATALOG for t in draft["steps"])):
            raise ValueError("Invalid operation plan. Please rephrase.")
        steps = list(dict.fromkeys(draft["steps"]))
        if "followup" in steps or "unsupported" in steps or ("help" in steps and len(steps) > 1):
            raise ValueError(UNSUPPORTED)
        if "scenario" in steps:
            if len(steps) != 1:
                raise ValueError("Please submit one hypothetical change at a time.")
            fields = whatif.propose(part, model)
            if (not isinstance(fields, dict) or set(fields) != set(whatif.SPEC["required"])
                    or any(type(fields[k]) is not bool for k in ("source", "group"))):
                raise ValueError("Invalid scenario parameters.")
            scope = extract(part, target=fields["action"] == "date")
            if len(scope.countries) > 1:
                raise ValueError("Choose one subsidiary or the whole group.")
            scenario = whatif.prepare(fields, part, next(iter(scope.countries), None), scope.week)
            plans.append(Plan("scenario", scenario.calls, scenario, initial))
            continue
        scope = extract(part)
        if draft["inherit"] and context:
            previous = extract(context["question"])
            scope.week = scope.week or previous.week
            scope.countries = scope.countries or previous.countries
        for operation in steps:
            plans.append(Plan(operation, weekly.bind(operation, scope), initial=initial))
    if not plans or sum(len(p.calls) for p in plans) > 12:
        raise ValueError("Ask for one to twelve operations.")
    return plans
