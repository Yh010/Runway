"""Rerun just the writer and verification layer on saved Python evidence."""
import argparse
import json
from pathlib import Path

from ..agent.grounding import explain
from .challenge_rubric import grade


def review(path):
    report = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(report, list):
        report = {"records": report}
    challenge = "endpoint" in report
    responses = "records" in report
    rows = report["records" if responses else "results"]
    for index, item in enumerate(rows, 1):
        result = item["response" if responses else "actual"]
        if "evidence" in result and result["tool"] != "help":
            question = item["request"]["question"] if challenge else item["question"]
            result["answer"] = result["evidence"]
            explain(question, result, result["model"])
            print(index, result["verification"]["status"], ascii(result["answer"].splitlines()[0])[:115],
                  flush=True)
        if challenge:
            item.update(grade(item))
    report["review"] = {
        "source": path.name,
        "method": "Live explanation and Python checks on saved calls and evidence. Latency is from the original run.",
        "passed": sum(r["passed"] if responses else r["correct"] and r["exact_call"] for r in rows),
        "summaries": sum(r["response" if responses else "actual"].get("verification", {}).get("status")
                         == "verified" for r in rows),
    }
    print(report["review"], flush=True)
    path.with_stem(path.stem + "-review").write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    review(parser.parse_args().input)
