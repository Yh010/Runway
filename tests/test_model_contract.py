"""Exercise the real routing code with untrusted Ollama responses."""
from unittest import TestCase
from unittest.mock import patch

from runway.agent import ask, model_route
from runway.agent import whatif
from runway.agent.details import decide
from runway.agent.planning import build


class ModelContract(TestCase):
    @patch("runway.agent.details.generate")
    @patch("runway.agent.routing.generate")
    def test_phase_comes_from_detail_call(self, planner, detail):
        planner.return_value = dict(primary="funded_balance", additional="none")
        for funded in (False, True):
            detail.return_value = dict(phase="after" if funded else "before")
            plan, = build("US cash week 1", "mock", model_route)
            self.assertEqual(plan.trace()["adjusted"], not funded)
            self.assertEqual(plan.calls[0]["arguments"].get("funded", False), funded)

    @patch("runway.agent.details.generate")
    def test_detail_requires_boolean(self, detail):
        for response in ({"phase": "yes"}, {"phase": 1}, {"phase": True, "value": 100}, [], None):
            with self.subTest(response=response), self.assertRaises(ValueError):
                detail.return_value = response
                decide("mock", "test", "test", "phase")

    @patch("runway.agent.execution.execute")
    @patch("runway.agent.routing.generate")
    def test_model_cannot_pass_amount_or_tool_arguments(self, planner, execute):
        for primary, extra in (("plan_cost", {"arguments": {}}), ("balance", {"value": 2}),
                               ("invented", {}), ("scenario", {"action": "decrease"})):
            planner.return_value = dict(primary=primary, additional="none", **extra)
            with self.assertRaises(ValueError):
                ask("US balance week 1", "mock")
        execute.assert_not_called()

    @patch("runway.agent.whatif.generate")
    @patch("runway.agent.details.generate")
    def test_same_quantity_different_scope(self, detail, planner):
        for report in (True, False):
            planner.return_value = dict(event="payroll", funding="cash", group=False,
                                        source=False, action="increase")
            detail.return_value = dict(report=report)
            fields = whatif.propose("US payroll 7% week 3", "mock")
            change = whatif.prepare(fields, "US payroll 7% week 3", "US", 3).change
            self.assertEqual(change.source_week, None if report else 3)
            self.assertEqual(change.percent, 7)

    @patch("runway.agent.grounding.generate", return_value={})
    @patch("runway.agent.planning.generate", return_value={"primary": "balance", "additional": "none"})
    @patch("runway.agent.model_route", return_value={"steps": ["closest"], "inherit": False})
    def test_continuation_constrained_to_prior_metric(self, planner, clarify, writer):
        answer = ask("And the UK?", "mock", context={"question": "balance US week 2"})
        self.assertEqual(answer["value"], 274571.85)
        clarify.assert_called_once()
        clarify.return_value = {"primary": "shortfall", "additional": "none"}
        with self.assertRaises(ValueError):
            ask("And the UK?", "mock", context={"question": "balance US week 2"})
