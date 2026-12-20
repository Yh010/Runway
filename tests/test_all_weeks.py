"""Check every weekly tool input against the published dashboard snapshot."""
import unittest

from runway.agent import run_tool
from runway.agent.accounts import BY_NAME
from runway.forecast import baseline
from runway.funding import plan


class WeeklyGrid(unittest.TestCase):
    def test_every_company_week_metric_and_basis(self):
        rows = baseline()
        funding = plan(rows)
        for funded, series in [(False, rows), (True, funding["weekly"])]:
            previous = {}
            for row in series:
                name, week = row["subsidiary"], row["week"]
                opening = previous.get(name, next(r["opening"] for r in rows if r["subsidiary"] == name))
                previous[name] = row["closing"]
                args = dict(subsidiary=BY_NAME[name], week=week, funded=funded)
                for tool, value in [("opening", opening), ("balance", row["closing"]),
                                    ("shortfall", row["shortfall"])]:
                    with self.subTest(**args, tool=tool):
                        actual, evidence = run_tool(tool, args, funding)
                        self.assertAlmostEqual(actual, float(value), places=2)
                        self.assertIn(f"{float(value):,.2f}", evidence)
