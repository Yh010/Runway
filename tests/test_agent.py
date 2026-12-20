import unittest
from unittest.mock import patch

from runway.agent import ask, run_tool


class AgentTests(unittest.TestCase):
    def test_core_tools(self):
        self.assertEqual(run_tool("closest", dict(week=6))[0], "UK")
        self.assertEqual(run_tool("first_breach", dict(subsidiary="India"))[0], 4)
        self.assertEqual(run_tool("shortfall", dict(subsidiary="US", week=2))[0], 1738508.38)

    def test_scenarios(self):
        for country, week, change, expected in [
            ("India", 3, "payroll_earlier", 10342625),
            ("India", 13, "receipts_late", -5342678),
            ("US", 1, "payroll_earlier", 546531.35),
        ]:
            args = dict(subsidiary=country, week=week, change=change)
            self.assertEqual(run_tool("scenario", args)[0], expected)

    @patch("runway.agent.grounding.generate", return_value={"takeaway": "Closing cash."})
    @patch("runway.agent.model_route")
    def test_model_selects_only_validated_inputs(self, route, explain):
        route.return_value = dict(steps=["balance"], inherit=False)
        self.assertEqual(ask("US cash week 3", "test-model")["value"], 735985.23)
        route.return_value = dict(tool="balance", subsidiary="US", week=14)
        with self.assertRaises(ValueError):
            ask("US cash week 14", "test-model")
        # Even a valid model-generated country/week must never invent missing inputs.
        route.return_value = dict(tool="balance", subsidiary="US", week=13)
        for query in ("question", "US cash?", "Germany cash week 4?"):
            with self.assertRaises(ValueError):
                ask(query, "test-model")

    def test_allowlist(self):
        for tool, args in [
            ("unsupported", {}),
            ("other", {}),
            ("balance", {"week": 1}),
            ("first_breach", {"week": 3}),
            ("scenario", {"subsidiary": "India", "week": 2, "change": "other"}),
            ("plan_cost", {"funding": {"cost_usd": 1}}),
        ]:
            with self.subTest(tool=tool), self.assertRaises(ValueError):
                run_tool(tool, args)

    def test_supplied_plan_and_optional_subsidiary(self):
        self.assertEqual(run_tool("plan_cost", {}, {"cost_usd": 123.45})[0], 123.45)
        self.assertEqual(run_tool("first_breach", {})[0], 2)
        self.assertEqual(run_tool("first_breach", {"subsidiary": "UK"})[0], 4)
