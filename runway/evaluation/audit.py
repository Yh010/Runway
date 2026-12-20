"""Apply final prose checks to live writer outputs without redoing financial work."""
import json
import sys
from collections import Counter
from pathlib import Path

from ..agent.grounding import explain, final_check
from .challenge_rubric import grade


def audit(path):
    report = json.loads(path.read_text(encoding="utf-8"))
    rows = report.get("records", report.get("results"))
    statuses = Counter()
    retries = []
    for i, row in enumerate(rows, 1):
        result = row.get("response", row.get("actual"))
        verification = result.get("verification", {})
        if verification.get("status") == "verified":
            sentence = result["answer"].splitlines()[0]
            issue = final_check(sentence, result)
            if issue:
                result["answer"] = result["evidence"]
                if verification["attempts"] < 2:
                    retries.append(i)
                    question = row.get("request", row)["question"]
                    explain(question, result, result["model"], retry_reason=issue)
                else:
                    result["verification"] = {"status": "fallback", "reason": issue}
                print(path.name, i, result["verification"], flush=True)
        if "endpoint" in report:
            row.update(grade(row))
        statuses[result.get("verification", {}).get("status", "error")] += 1
    report["audit"] = dict(
        source=path.name,
        method="Checked all saved summaries. Retried failed first attempts live. Original latency excludes replay.",
        retries=retries, counts=statuses,
        passed=sum(row["passed"] if "passed" in row else row["correct"] and row["exact_call"] for row in rows),
        total=len(rows),
    )
    print(report["audit"], flush=True)
    path.with_stem(path.stem + "-audit").write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    for name in sys.argv[1:]:
        audit(Path(name))
