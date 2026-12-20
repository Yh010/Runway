"""Frozen fixture checks for the text returned to the user, independent of tool choice."""
import re

# Amounts use the supplied cash ledger, benchmark hand calculations, and the
# pre-refactor plan/stress results. Normalization removes thousands separators.
# This is a regression rubric, not a claim of general conversational accuracy.
CHECKS = {
    1: ["lease", "1982000|1.982 ?m"],
    2: ["20820", "sale|sell|sold|invest", "borrow|credit|loan|draw", "uk", "india"],
    3: ["gap|shortfall|deficit|breach", "cost", "minimi|least|lowest|cheap|reduc"],
    4: ["379179.62", "after|funded|post"],
    5: [r"(?<![\d.])0(?:\.00)?(?![\d.]\d)|no (?:remaining )?shortfall", "fund"],
    6: ["546531.35", "open|start"],
    7: [r"(?<![\d.])0(?:\.00)?(?![\d.]\d)|no credit|cannot borrow", "credit|borrow"],
    8: ["150000", "buffer|minimum"],
    9: ["us-mmf", "us-tbill", "us-cd", "01-04|jan(?:uary)? 0?4|4 jan"],
    10: ["9696680", "inr|₹"],
    11: ["537.12", "interest"],
    12: ["8858557", "payroll"],
    13: ["520508.02", "payroll"],
    14: ["5163.07", "cost"],
    15: ["1938865.58", r"\b19\b", "gap|breach|shortfall|deficit"],
    16: ["13", "week|range|forecast"],
    17: ["us", "uk", "india"],
    18: [r"[-−]\s*\$?1338508\.38", "week 2|w2|jan(?:uary)? 15|01-15"],
    19: ["903624.61", "59494.49", "us", "uk"],
    20: [r"\b4\b\D{1,12}8\b\D{1,12}9\b\D{1,12}10\b\D{1,12}13\b"],
    21: ["7864.28", "854.58", "1667.68", "5342.01", "haircut", "interest", "fee"],
    22: [r"[-−]\s*\$?1338508\.38"],
    23: ["274571.85", "uk"],
    24: ["cash|forecast", "fund|plan", "scenario|what.if|payroll"],
    25: ["weather|support|ask about|only|outside|cannot"],
    26: ["7864.28"],
    27: ["uk", "closest|nearest"],
    28: ["india", "week 4|w4"],
    29: ["1738508.38"],
    30: ["59494.49"],
}


def grade(record):
    index = record["id"]
    response = record["response"]
    answer = response.get("answer") or response.get("error") or ""
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", answer.lower())
    missing = []
    for pattern in CHECKS[index]:
        if re.fullmatch(r"\d+\.\d+", pattern):
            pattern = r"(?<!\d)" + re.escape(pattern) + r"(?!\d)"
        if not re.search(pattern, text):
            missing.append(pattern)
    if index in (16, 17, 25):
        # A refusal may be a 4xx error or a conversational clarification.
        if record["http_status"] not in (400, 422) and (
            record["http_status"] != 200 or response.get("value") is not None
            or not re.search("only|cannot|outside|unsupported|available|choose|invalid|specify|supported|between|sorry", text)
        ):
            missing.append("explicit rejection or clarification")
    elif record["http_status"] != 200:
        missing.append("successful response")
    return {"passed": not missing, "unmet_checks": missing}
