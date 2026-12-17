import unittest
from unittest.mock import patch

from agent import ask


class AgentTests(unittest.TestCase):
    def test_offline(self):
        self.assertEqual(ask("Which subsidiary is closest to breaching in week 6?")["value"], "UK")
        self.assertEqual(ask("When does India first breach?")["value"], 4)
        self.assertEqual(ask("US shortfall in week 2")["value"], 1738508.38)

    def test_scenarios(self):
        self.assertEqual(ask("India payroll one week earlier in week 3")["value"], 10342625)
        self.assertEqual(ask("India expected receipts two weeks late")["value"], -5342678)
        # US Jan 8 payroll shifts before Jan 4. Deduct it from opening cash.
        self.assertEqual(ask("US payroll one week earlier in week 1")["value"], 546531.35)

    @patch("agent.model_route")
    def test_model_selects_only_validated_inputs(self, route):
        route.return_value = dict(tool="balance", subsidiary="US", week=3)
        self.assertEqual(ask("question", "test-model")["value"], 735985.23)
        route.return_value = dict(tool="balance", subsidiary="US", week=14)
        with self.assertRaises(ValueError):
            ask("question", "test-model")
