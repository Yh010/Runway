"""Print the dated funding actions, costs and funded balances as JSON."""
import json

from runway.forecast import baseline
from runway.funding import plan, replay

__all__ = ["plan", "replay"]


if __name__ == "__main__":
    print(json.dumps(plan(baseline()), indent=2, allow_nan=False))
