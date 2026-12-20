"""Print the fixed-plan stress and largest sensitivity for the supplied data."""
from runway.analysis import sensitivity, stress
from runway.forecast import baseline
from runway.funding import plan


def main():
    base = plan(baseline())
    for label, result in [("Baseline", base), ("Fixed trades, receipts +14 days", stress(base))]:
        gaps = [r for r in result["weekly"] if r["shortfall"]]
        print(label, "cost", result["cost_usd"], "summed gaps", result["shortfall_usd"],
              "breaches", len(gaps), "worst", max(gaps, key=lambda r: r["shortfall_usd"], default=None))
    trials = list(sensitivity(base))
    largest = max(trials, key=lambda t: abs(t.cost_change))
    print(len(trials), "trials. Most sensitive input (cost change, file, line, field, multiplier, cost, gap)")
    for trial in trials:
        if trial[1:4] == largest[1:4]:
            print(tuple(trial))


if __name__ == "__main__":
    main()
