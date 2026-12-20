import unittest
from unittest.mock import patch

from runway.agent import ask
from runway.agent.planning import build
from runway.forecast import baseline
from runway.funding import plan


def proposal(*steps, inherit=False):
    return dict(steps=list(steps), inherit=inherit)


@patch("runway.agent.grounding.generate", return_value={"takeaway": "See the calculated figures."})
class PipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.funding = plan(baseline())

    @patch("runway.agent.execution.execute")
    def test_entire_plan_validated_before_execution(self, execute, writer):
        with patch("runway.agent.model_route", return_value=proposal("balance")):
            with self.assertRaises(ValueError):
                ask("US balance week 2; UK balance week 14")
        execute.assert_not_called()

    def test_untrusted_proposal(self, writer):
        for draft in (proposal("execute_code"), proposal("balance", "execute_code"),
                      dict(proposal("balance"), value=99), proposal(), None):
            with self.assertRaises(ValueError):
                build("US balance week 2", "mock", lambda *_: draft)

    def test_no_keyword_override(self, writer):
        with patch("runway.agent.model_route", return_value=proposal("opening")):
            self.assertEqual(ask("US shortfall week 2")["tool"], "opening")
        with self.assertRaises(RuntimeError):
            ask("US balance week 2", "offline")

    def test_multi_and_followup(self, writer):
        with patch("runway.agent.model_route", side_effect=[
            proposal("opening", "balance"), proposal("balance"),
            proposal("funded_balance", inherit=True), proposal("funded_balance", inherit=True),
            proposal("credit_limit"), proposal("buffer")
        ]):
            result = ask("US opening and closing balance in week 2")
            self.assertEqual(result["value"], [546531.35, -1338508.38])
            result = ask("US cash week 2", funding=self.funding)
            revised = ask("After funding?", context=result["context"], funding=self.funding)
            self.assertEqual(revised["value"], 379179.62)
            uk = ask("And UK?", context=revised["context"], funding=self.funding)
            self.assertEqual(uk["value"], 150000)
            self.assertEqual(ask("US credit limit; UK minimum buffer")["value"], [350000, 150000])

    @patch("runway.agent.model_route", return_value=proposal("balance"))
    def test_bad_scopes(self, route, writer):
        for q in ("UK cash on January 14, 2027", "US cash in week 0", "Germany cash week 4",
                  "US cash week 1 on January 15", "And UK?", "US cash week 14"):
            with self.subTest(q=q), self.assertRaises(ValueError):
                ask(q)
