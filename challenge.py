"""Compare the same prompts on two Runway servers, preserving the raw replies."""
import argparse
import json
from pathlib import Path
from statistics import mean
from time import perf_counter
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from runway.evaluation.challenge_cases import REPORTED, CONTROLS


def collect(url):
    with urlopen(url + "/api/data", timeout=30) as response:
        model = json.load(response)["model"]
    records = []
    for index, question in enumerate(REPORTED + CONTROLS, start=1):
        body = {"question": question}
        if records:
            context = records[-1]["response"].get("context")
            if context:
                body["context"] = context
        request = Request(url + "/api/ask", json.dumps(body).encode(), {"Content-Type": "application/json"})
        start = perf_counter()
        try:
            response = urlopen(request, timeout=300)
        except HTTPError as error:
            response = error
        with response:
            result = json.load(response)
        record = {
            "id": index,
            "source": "reported" if index <= len(REPORTED) else "replacement",
            "request": body,
            "http_status": response.code,
            "latency_ms": round(1000 * (perf_counter() - start), 2),
            "response": result,
        }
        records.append(record)
        print(index, response.code, question, result.get("tool"), result.get("verification"), ascii(result.get("error", "")), flush=True)
    return {"model": model, "endpoint": url, "records": records}


def score(report):
    from runway.evaluation.challenge_rubric import grade

    records = report["records"]
    if [r["request"]["question"] for r in records] != REPORTED + CONTROLS:
        raise ValueError("The saved prompts differ from the current suite.")
    for row in records:
        row.update(grade(row))
        if not row["passed"]:
            print("FAIL", row["id"], ascii(row["unmet_checks"]))
    report["summary"] = {
        "passed": sum(r["passed"] for r in records),
        "total": len(records),
        "reported_passed": sum(r["passed"] for r in records if r["source"] == "reported"),
        "reported_total": len(REPORTED),
        "replacement_passed": sum(r["passed"] for r in records if r["source"] == "replacement"),
        "replacement_total": len(CONTROLS),
        "mean_latency_ms": round(mean(r["latency_ms"] for r in records), 2),
    }
    print(report["summary"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--output", type=Path, default=Path("reports/after.json"))
    parser.add_argument("--rescore", action="store_true", help="Grade the existing output without HTTP requests")
    args = parser.parse_args()
    report = json.loads(args.output.read_text(encoding="utf-8")) if args.rescore else collect(args.url.rstrip("/"))
    score(report)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
