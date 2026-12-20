import json
import threading
from unittest.mock import patch
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from runway.api import create_server


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        server = create_server(0, "mock")
        cls.url = f"http://127.0.0.1:{server.server_port}"
        threading.Thread(target=server.serve_forever, daemon=True).start()
        cls.addClassCleanup(server.server_close)
        cls.addClassCleanup(server.shutdown)

    def post(self, question):
        req = Request(self.url + "/api/ask", json.dumps({"question": question}).encode(),
                      headers={"Content-Type": "application/json"})
        with urlopen(req, timeout=10) as response:
            return json.load(response)

    @patch("runway.agent.grounding.generate", return_value={})
    @patch("runway.agent.model_route", side_effect=[dict(steps=[op], inherit=False)
                                                   for op in ("plan_cost", "balance")])
    def test_dashboard_and_agent_agree(self, route, writer):
        with urlopen(self.url + "/api/data", timeout=10) as response:
            data = json.load(response)
        self.assertEqual(len(data["forecast"]), 39)
        self.assertEqual(len(data["plan"]["weekly"]), 39)
        self.assertEqual(self.post("How much does the plan cost?")["value"], data["plan"]["cost_usd"])
        self.assertEqual(self.post("US cash in week 2")["value"], data["forecast"][1]["closing"])

    @patch("runway.agent.model_route", return_value=dict(steps=["balance"], inherit=False))
    def test_bad_requests(self, route):
        for question, status in [("", 400), ("US balance in week 14", 422)]:
            with self.assertRaises(HTTPError) as error:
                self.post(question)
            self.assertEqual(error.exception.code, status)
