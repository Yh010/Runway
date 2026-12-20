"""Checks independent of the wording used by the local models."""
import unittest
from decimal import Decimal
from unittest.mock import patch

from runway.agent.grounding import explain
from runway.agent.insights import summarize


class ExplanationTests(unittest.TestCase):
    @patch("runway.agent.insights.baseline")
    def test_buffer_relationship_depends_on_ledger(self, baseline):
        args = dict(week=7, subsidiary="UK")
        for minimum, comparison in [(200, "above"), (300, "at"), (400, "below")]:
            baseline.return_value = [dict(subsidiary="Halden UK", week=7, buffer=Decimal(minimum))]
            facts = summarize("balance", args, 300, None)
            self.assertEqual(facts["Friday closing cash vs required buffer"], comparison)
            self.assertEqual(facts["closing cash sign"], "positive")

    @patch("runway.agent.insights.baseline")
    def test_funded_cash_and_unfunded_cash_can_have_different_signs(self, baseline):
        row = dict(subsidiary="Halden US", week=1, buffer=100, closing=-30)
        baseline.return_value = [row]
        funded = dict(weekly=[dict(row, closing=75)])
        for phase, sign in [(True, "positive"), (False, "negative")]:
            args = dict(week=1, subsidiary="US", funded=phase)
            facts = summarize("shortfall", args, 25 if phase else 130, funded)
            self.assertEqual(facts["Friday closing cash vs required buffer"], "below")
            self.assertEqual(facts["closing cash sign"], sign)

    def test_tied_costs_come_from_input(self):
        facts = summarize("cost_breakdown", {}, {"a": 3, "b": 2, "c": 3}, None)
        self.assertEqual(facts["largest cost components"], ["a", "c"])

    @patch("runway.agent.grounding.generate")
    def test_absence_and_novel_paraphrase(self, generate):
        generate.side_effect = [{"takeaway": "The minimum was met."}, {"supported": True}]
        result = {"answer": "No buffer breach.", "facts": {"breaches": "none"}}
        explain("What happened?", result, "test")
        self.assertEqual(result["answer"], "The minimum was met.\nNo buffer breach.")
        self.assertEqual(generate.call_count, 2)
        self.assertNotIn("What happened?", generate.call_args.args[2])

    @patch("runway.agent.grounding.generate")
    def test_invalid_or_negative_review(self, generate):
        for verdict in (False, "true", 1, None):
            generate.side_effect = [{"takeaway": "The company breached its buffer."}, {"supported": verdict}] * 2
            result = {"answer": "No breach."}
            explain("What happened?", result, "test")
            self.assertEqual(result["answer"], "No breach.")
            self.assertEqual(result["verification"]["status"], "fallback")

    @patch("runway.agent.grounding.generate")
    def test_invented_numbers_blocked_before_model_review(self, generate):
        generate.return_value = {"takeaway": "The balance rose by 71%."}
        result = {"answer": "Balance USD 850."}
        explain("What happened?", result, "test")
        self.assertEqual(result["answer"], "Balance USD 850.")
        self.assertEqual(generate.call_count, 2)

    @patch("runway.agent.grounding.generate")
    def test_cash_sign_checked_even_when_positive_balance_breaches_buffer(self, generate):
        generate.side_effect = [
            {"takeaway": "Cash is negative and below the buffer."},
            {"takeaway": "Cash is positive but below the buffer."},
            {"supported": True},
        ]
        result = {"answer": "GBP 25.00", "facts": {
            "closing cash sign": "positive", "Friday closing cash vs required buffer": "below"}}
        explain("Where do we stand?", result, "test")
        self.assertEqual(result["verification"]["attempts"], 2)
        self.assertTrue(result["answer"].startswith("Cash is positive"))

    @patch("runway.agent.grounding.generate")
    def test_review_cannot_approve_unrelated_topics_or_invented_causes(self, generate):
        for text in ("A breach exposed a security vulnerability.",
                     "The original trades caused later receipts."):
            generate.side_effect = [{"takeaway": text}, {"supported": True}] * 2
            result = {"answer": "The buffer was breached with late receipts."}
            explain("What changed?", result, "test")
            self.assertEqual(result["verification"]["status"], "fallback")
            self.assertNotIn(text, result["answer"])
