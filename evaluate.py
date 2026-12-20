"""Run the benchmark with default models or pass Ollama tags on the command line."""
import json
import sys

from runway.evaluation.cases import cases
from runway.evaluation.runner import evaluate
from runway.settings import MODELS, ROOT, load_settings


def main(models, output=ROOT / "evaluation.json"):
    load_settings()
    suite = list(cases())
    report = {model: evaluate(model, suite) for model in models}
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    if any(result["summary"]["errors"] == len(suite) for result in report.values()):
        raise SystemExit("No successful answers from at least one model. Check Ollama and installed tags.")


if __name__ == "__main__":
    main(sys.argv[1:] or MODELS)
