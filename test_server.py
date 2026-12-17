import json
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from forecast import baseline
from planner import plan
from server import Handler, ThreadingHTTPServer


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.url = f"http://127.0.0.1:{server.server_port}"
        rows = baseline()
        server.snapshot = {"forecast": rows, "plan": plan(rows)}
        server.model = "offline"
        threading.Thread(target=server.serve_forever, daemon=True).start()
        cls.addClassCleanup(server.server_close)
        cls.addClassCleanup(server.shutdown)

    def post(self, question):
        req = Request(self.url + "/api/ask", json.dumps({"question": question}).encode(),
                      headers={"Content-Type": "application/json"})
        with urlopen(req, timeout=10) as response:
            return json.load(response)

    def test_dashboard_and_agent_agree(self):
        with urlopen(self.url + "/api/data", timeout=10) as response:
            data = json.load(response)
        self.assertEqual(len(data["forecast"]), 39)
        self.assertEqual(len(data["plan"]["weekly"]), 39)
        self.assertEqual(self.post("How much does the plan cost?")["value"], data["plan"]["cost_usd"])
        self.assertEqual(self.post("US cash in week 2")["value"], data["forecast"][1]["closing"])

    def test_bad_requests(self):
        for question, status in [("", 400), ("US balance in week 14", 422)]:
            with self.assertRaises(HTTPError) as error:
                self.post(question)
            self.assertEqual(error.exception.code, status)
