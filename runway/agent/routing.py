"""Ollama selects operations. No keyword routing or local substitute."""
import json
import os
from urllib.request import Request, urlopen

from .accounts import OPTIONS

CATALOG = {
    "balance": "closing cash before funding (default)",
    "funded_balance": "closing cash AFTER funding",
    "opening": "starting cash",
    "funded_opening": "starting cash after funding",
    "shortfall": "amount below the buffer before funding",
    "funded_shortfall": "amount only of weekly deficit AFTER funding",
    "closest": "subsidiary nearest its minimum",
    "first_breach": "earliest violation of minimum",
    "breach_weeks": "list all violation weeks before funding",
    "funded_breach_weeks": "list violations after funding",
    "credit_limit": "maximum borrowing capacity",
    "credit_rate": "contract annual percentage rate only",
    "buffer": "minimum required cash",
    "interest": "total money paid in loan or credit line interest",
    "sales": "which investments to sell and when",
    "transfer": "money sent from first company to second",
    "received": "money received by first company from second",
    "explain_cash": "explain WHY cash is low, deficit causes and transaction details",
    "explain_funding": "explain HOW the deficit was reduced or covered, including sources of funds",
    "explain_planner": "how funding optimization works",
    "cost_breakdown": "itemized funding costs by category",
    "plan_cost": "total cost of the funding plan",
    "plan_shortfall": "unavoidable remaining group gap after funding",
    "scenario": "hypothetical change to a payment or receipt, even if asking about cost or cash",
    "followup": "continuation naming just a subsidiary, time or funding phase",
    "help": "assistant capabilities only",
    "unsupported": "unrelated, unavailable subsidiary or impossible request",
}
PROMPT = f"""Select a tool. Never calculate. Return JSON with primary and additional.
Subsidiaries: {OPTIONS}. Each operation covers ALL companies named in a comparison.
Use additional=none for a single question. Select only the requested funding phase.
Use scenario alone for hypothetical changes. Prioritize the explanation tools for
questions about causes and methods, even if a target amount appears.
A fragment missing a metric requires followup. Non-financial topics require unsupported.
""" + "\n".join(f"{key} = {desc}" for key, desc in CATALOG.items())


def schema(**fields):
    return dict(type="object", required=list(fields), additionalProperties=False,
                properties=fields)


SCHEMA = schema(primary=dict(type="string", enum=list(CATALOG)),
                additional=dict(type="string", enum=["none", *CATALOG]))


def model_route(question, model):
    draft = generate(model, PROMPT, question, SCHEMA)
    if not isinstance(draft, dict) or set(draft) != set(SCHEMA["required"]):
        raise ValueError("Incomplete model plan.")
    steps = [draft["primary"]]
    if draft["additional"] != "none":
        steps.append(draft["additional"])
    from .details import refine
    if any(not isinstance(step, str) or step not in CATALOG for step in steps):
        raise ValueError("Invalid model operation.")
    return dict(steps=refine(model, question, steps), initial=steps, inherit=False)


def generate(model, prompt, question, schema):
    host = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
    payload = dict(model=model, stream=False, format=schema, think=False,
                   messages=[{"role": "system", "content": prompt},
                             {"role": "user", "content": question + " /no_think"}],
                   options={"temperature": 0, "num_predict": 128})
    request = Request(host + "/api/chat", data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=180) as response:
        data = json.load(response)
    content = data["message"]["content"]
    try:
        return json.loads(content)
    except json.JSONDecodeError as error:
        raise RuntimeError("Ollama returned an incomplete plan.") from error
