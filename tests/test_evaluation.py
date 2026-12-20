import unittest
from contextlib import redirect_stdout
from io import StringIO

from runway.evaluation.cases import cases
from runway.agent import run_tool
from runway.evaluation.runner import evaluate


class EvaluationTests(unittest.TestCase):
    def test_reference_answers_and_calls(self):
        suite = list(cases())
        self.assertGreaterEqual(len(suite), 15)
        for question, tool, args, expected in suite:
            with self.subTest(question=question):
                self.assertEqual(run_tool(tool, args)[0], expected)

    def test_correct_value_does_not_mask_wrong_tool(self):
        def incorrect_route(question, model):
            return dict(value=0, tool="balance", arguments={}, latency_ms=1, cost_usd=0)

        with redirect_stdout(StringIO()):
            report = evaluate("fake", [("shortfall?", "shortfall", {}, 0)], answer=incorrect_route)
        self.assertEqual(report["summary"]["accuracy"], 1)
        self.assertEqual(report["summary"]["exact_call_rate"], 0)
