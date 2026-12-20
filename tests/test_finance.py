import unittest
from unittest.mock import patch

from runway.agent.finance import execute
from runway.agent.weekly import bind
from runway.agent.scope import Scope
from runway.forecast import baseline
from runway.funding import plan


def prepare(op, countries, week):
    return bind(op, Scope(countries, week))[0]


def resolve(op, countries, week, funding=None):
    return execute(prepare(op, countries, week), funding)


class FinanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.funding = plan(baseline())

    def test_operating_cause_and_recovery(self):
        why = resolve("explain_cash", ["US"], 2, self.funding)
        self.assertEqual(why["value"], 1738508.38)
        self.assertIn("equipment lease", why["answer"])
        how = resolve("explain_funding", ["US"], 2, self.funding)
        self.assertEqual(how["value"], 20820.38)
        for amount in ("722,111.00", "350,000.00", "537.12", "534,759.88", "111,354.23", "379,179.62"):
            self.assertIn(amount, how["answer"])
        explanation = resolve("explain_planner", [], None)
        self.assertIn("lowest cost", explanation["answer"])

    def test_data_and_actions(self):
        cases = [
            ("credit_limit", ["India"], None, 0),
            ("buffer", ["UK"], None, 150000),
            ("transfer", ["India", "US"], 2, 9696680),
            ("received", ["US", "India"], 2, 111354.23),
            ("interest", ["US"], None, 537.12),
            ("breach_weeks", ["India"], None, [4, 8, 9, 10, 13]),
            ("funded_breach_weeks", ["India"], None, []),
            ("cost_breakdown", [], None,
             {"interest": 854.58, "fees": 1667.68, "haircuts": 5342.01}),
        ]
        for question, countries, week, value in cases:
            with self.subTest(question=question):
                self.assertEqual(resolve(question, countries, week, self.funding)["value"], value)
        sales = resolve("sales", ["US"], None, self.funding)
        self.assertEqual([t["target"] for t in sales["value"]], ["US-MMF", "US-TBILL", "US-CD"])
        self.assertIn("2027-01-04", sales["answer"])

    def test_scope(self):
        with self.assertRaises(ValueError):
            resolve("credit_limit", [], None)
    def test_prepare_does_not_execute(self):
        with patch("runway.agent.finance.ledger.explain_funding") as handler:
            step = prepare("explain_funding", ["US"], 2)
            self.assertEqual(step, {"tool": "explain_funding", "arguments": {"subsidiary": "US", "week": 2}})
            with self.assertRaises(ValueError):
                prepare("explain_funding", ["Germany"], 2)
            handler.assert_not_called()
        self.assertEqual(execute(step, self.funding)["value"], 20820.38)
