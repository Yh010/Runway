import unittest
from unittest.mock import patch

from runway.agent.grounding import explain


class GroundingTests(unittest.TestCase):
    @patch("runway.agent.grounding.generate")
    def test_prose_and_exact_evidence(self, generate):
        generate.side_effect = [{"takeaway": "A lease payment was due."}, {"supported": True}]
        result = {"answer": "US closed at USD -1.50. A lease was due."}
        explain("Why?", result, "test")
        self.assertEqual(result["answer"], "A lease payment was due.\nUS closed at USD -1.50. A lease was due.")
        self.assertEqual(result["verification"]["status"], "verified")

    @patch("runway.agent.grounding.generate")
    def test_invalid_draft_preserves_evidence(self, generate):
        for text in ("USD 999", "The UK went bankrupt.", "Five million", None, ""):
            generate.return_value = {"takeaway": text}
            result = {"answer": "US cash USD 10.00"}
            explain("Cash?", result, "test")
            self.assertEqual(result["verification"]["status"], "fallback")
            self.assertEqual(result["answer"], "US cash USD 10.00")

    @patch("runway.agent.grounding.generate")
    def test_unsupported_claims(self, generate):
        for evidence, draft in [
            ("Halden US sales generate proceeds.", "US sales generated an outflow."),
            ("US closing cash is positive.", "The US government has positive cash."),
            ("India breach weeks after funding: none.", "India has a breach after funding."),
            ("UK closing balance is negative.", "The UK balance is positive."),
        ]:
            generate.return_value = {"takeaway": draft}
            result = dict(answer=evidence)
            explain("Cash?", result, "test")
            self.assertEqual(result["answer"], evidence)

    @patch("runway.agent.grounding.generate", side_effect=OSError)
    def test_unavailable_writer(self, generate):
        result = {"answer": "USD 10.00"}
        explain("Cash?", result, "test")
        self.assertEqual(result["verification"]["status"], "fallback")
