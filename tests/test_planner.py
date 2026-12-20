import json
import unittest
from datetime import date, timedelta

from runway.forecast import baseline, forecast, read_csv, parse_date
from runway.funding import plan, replay


class FundingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = baseline()
        cls.result = plan(cls.rows)

    def test_week_two_bound(self):
        # Independent best-case liquidity by Jan 15, including interest
        # on both credit lines and fees on all available donor headroom.
        us = 174000 + 262000 * .998 + 291000 * .985 + 350000 * (1 - .0798 / 52)
        uk = 124571.85 + 63000 + 94000 * .997 + 140000 * (1 - .0927 / 52)
        india = 7904880 + 980000 + 820000 * .99
        gap = 1738508.38 - us - .9985 * (1.272 * uk + .011501 * india)
        self.assertAlmostEqual(self.result["shortfall_usd"], gap, places=2)
        breaches = [(r["subsidiary"], r["week"]) for r in self.result["weekly"]
                    if r["shortfall"] > 0]
        self.assertEqual(breaches, [("Halden US", 2)])
        json.dumps(self.result)

    def test_cash_ledger(self):
        actions = self.result["actions"]
        for before, after in zip(self.rows, self.result["weekly"]):
            cash = float(before["closing"])
            name, friday = before["subsidiary"], after["friday"]
            for a in actions:
                if a["date"] <= friday and name == a["subsidiary"]:
                    if a["action"] in {"transfer", "interest", "repay"}:
                        cash -= a["amount"]
                recipient = a["target"] if a["action"] == "transfer" else a["subsidiary"]
                if recipient == name and a["arrival_date"] <= friday:
                    cash += a["received"]
            self.assertAlmostEqual(after["closing"], cash, delta=.05)
        self.assertAlmostEqual(sum(a["cost_usd"] for a in actions),
                               self.result["cost_usd"], delta=.05)
        cd = next(a for a in actions if a["target"] == "US-CD")
        self.assertEqual(date.fromisoformat(cd["arrival_date"]), date(2027, 1, 11))

    def test_replay_keeps_actions(self):
        flows = read_csv("cash_flows.csv")
        for flow in flows:
            if flow["status"] == "expected":
                flow["date"] = (parse_date(flow["date"]) + timedelta(days=14)).isoformat()
        delayed = forecast(read_csv("cash_balances.csv"), flows)
        stress = replay(delayed, self.result)
        self.assertEqual(stress["actions"], self.result["actions"])
        self.assertGreater(stress["shortfall_usd"], self.result["shortfall_usd"])

    def test_no_funding_if_no_gap(self):
        safe = forecast(read_csv("cash_balances.csv"), [])
        self.assertEqual(plan(safe)["actions"], [])
