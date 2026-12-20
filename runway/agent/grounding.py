"""Generate a takeaway from validated facts. Always retain Python's exact evidence."""
import json
import re

from .accounts import COUNTRY
from .routing import generate, schema

PROMPT = """You are a treasury analyst. Write one natural, complete sentence in plain English explaining only the supplied facts to a colleague. Lead with the most important outcome and its driver if given. No introductory filler, advice, assumptions, numbers or currency. Preserve comparison words. Return JSON with key takeaway."""
FORMAT = schema(takeaway=dict(type="string"))
REVIEW = """Check if the sentence is supported by the facts. A paraphrase is valid.
Reject contradictions or added claims about causes, trends, entities or timing.
Return JSON with supported true if fully supported and false otherwise."""
NUMBER = re.compile(r"[\d%$£₹]|\b(?:USD|GBP|INR|million|billion|thousand|one|two|three|four|five|six|seven|eight|nine|ten)\b", re.I)


def _directions(text, facts):
    """Check stated directions against the facts before asking for semantic review."""
    if not isinstance(facts, dict):
        return None
    words = set(re.findall(r"[a-z]+", text.casefold()))
    source = json.dumps(facts).casefold()
    # Guard distinct financial concepts. A subject absent from the tool
    # result cannot be introduced by the writer as a cause or effect.
    if {"buffer", "buffers"} & words and "buffer" not in source:
        return "unsupported buffer claim"
    if "flow" in facts and "timing" not in facts and {"timing", "earlier", "later", "delayed"} & words:
        return "unsupported change of date"
    sign = facts.get("closing cash sign", facts.get("opening cash"))
    if sign and (words & {"positive", "negative"}) - {sign}:
        return "cash sign conflict"
    position = facts.get("Friday closing cash vs required buffer", facts.get("cash at start vs Friday minimum"))
    if position:
        aligned = position in words or (position == "at" and "exactly" in words)
        if not aligned or (words & {"above", "below"}) - {position}:
            return "missing or conflicting buffer comparison"
    if facts.get("payment amount") == "unchanged":
        if words & {"shortfall", "gap", "deficit", "breach"} and "Friday shortfalls" not in facts:
            return "unsupported scenario gap"
    return None


def _check(text, source, evidence):
    if not isinstance(text, str) or not 0 < len(text.strip()) <= 400 or "\n" in text:
        return "invalid format"
    if NUMBER.search(text):
        return "numeric claim"
    accounts = {c.casefold() for c in COUNTRY.findall(evidence + " " + source)}
    if any(c.casefold() not in accounts for c in COUNTRY.findall(text)):
        return "unknown account"
    if text.strip().casefold() == evidence.strip().casefold():
        return "repeated evidence"
    return None


def final_check(sentence, result):
    """Fail closed on new subject matter or inferred causality.

    The tools describe outcomes. They do not certify a causal chain between
    arbitrary facts just because the writer put them in the same sentence.
    """
    if re.search(r"\b(?:caus\w+|leading to|resulting in|consequently|therefore|hence)\b", sentence, re.I):
        return "unproven causality"
    evidence = result.get("evidence", result["answer"])
    source = json.dumps(result.get("facts", {})) + " " + evidence
    # Reject consecutive unfamiliar content words, while permitting isolated
    # synonyms and ordinary grammatical changes.
    def tokens(text):
        return [w.rstrip("s") for w in re.findall(r"[a-z]+", text.casefold())]
    known = set(tokens(source))
    novel = 0
    for word in tokens(sentence):
        if len(word) < 5:
            continue
        novel = novel + 1 if word not in known else 0
        if novel >= 2:
            return "unsupported subject matter"
    return None


def explain(question, result, model, *, retry_reason=None):
    evidence = result["answer"]
    facts = result.get("facts", evidence)
    source = json.dumps(facts, ensure_ascii=False) if not isinstance(facts, str) else facts
    try:
        reason = retry_reason
        for attempt in range(int(reason is not None), 2):
            prompt = PROMPT if not attempt else PROMPT + "\nRevise using only the facts. Prior issue: " + reason
            draft = generate(model, prompt, source, FORMAT)
            sentence = draft.get("takeaway") if isinstance(draft, dict) else None
            reason = _check(sentence, source, evidence) or _directions(sentence, facts)
            if not reason:
                review = generate(model, REVIEW, json.dumps(dict(facts=facts, sentence=sentence)),
                                  schema(supported=dict(type="boolean")))
                if not isinstance(review, dict) or review.get("supported") is not True:
                    reason = "unsupported paraphrase"
            if not reason:
                reason = final_check(sentence, result)
            if not reason:
                result["answer"] = sentence.strip() + "\n" + evidence
                result["verification"] = {"status": "verified", "attempts": attempt + 1,
                                          "scope": "Python checks and model review"}
                return
    except (OSError, RuntimeError, ValueError, KeyError, TypeError):
        reason = "writer or review unavailable"
    result["verification"] = {"status": "fallback", "reason": reason}
