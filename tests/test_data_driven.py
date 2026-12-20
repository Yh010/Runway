"""Exercise the application with different inputs and no evaluation fixtures."""
import csv
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from runway.settings import DATA, ROOT


class DataDrivenTests(unittest.TestCase):
    def test_alternate_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(ROOT / "runway", root / "runway",
                            ignore=shutil.ignore_patterns("evaluation", "__pycache__"))
            folder = root / DATA.relative_to(ROOT)
            folder.mkdir(parents=True)
            for source in DATA.glob("*.csv"):
                with source.open(encoding="utf-8-sig", newline="") as file:
                    rows = list(csv.DictReader(file))
                for row in rows:
                    for key, value in row.items():
                        if value == "Halden UK":
                            row[key] = "Halden Canada"
                    if source.name == "cash_balances.csv" and row["currency"] == "USD":
                        row["opening_balance"] = "752234.56"
                    if source.name == "credit_lines.csv" and row["subsidiary"] == "Halden Canada":
                        row["limit"] = "135678.90"
                    if "equipment lease" in row.get("category", "").lower():
                        row.update(subsidiary="Halden Canada", currency="GBP", amount="-1750000")
                with (folder / source.name).open("w", encoding="utf-8", newline="") as file:
                    writer = csv.DictWriter(file, fieldnames=rows[0])
                    writer.writeheader()
                    writer.writerows(rows)

            script = """
import json
from runway.agent import ask
from unittest.mock import patch
ops = ["opening", "credit_limit", "scenario", "balance", "explain_cash", "plan_cost"]
patch("runway.agent.model_route", side_effect=[dict(steps=[op], inherit=False) for op in ops]).start()
patch("runway.agent.whatif.propose", return_value=dict(event="equipment lease", action="decrease",
      source=False, group=False, funding="plan")).start()
patch("runway.agent.grounding.generate", return_value={}).start()
print(json.dumps([
    ask("US opening balance in week 1"),
    ask("What is the credit limit for Canada?"),
    ask("What if the equipment lease is 8% cheaper?"),
    ask("US closing cash in week 2"),
    ask("Explain why Canada has a shortfall in week 2"),
    ask("How much does the plan cost?"),
]))
"""
            raw = subprocess.check_output([sys.executable, "-B", "-c", script], cwd=root, text=True)
            opening, credit, lease, closing, cause, cost = json.loads(raw)
            self.assertEqual(opening["value"], 752234.56)
            self.assertEqual(credit["value"], 135678.90)
            self.assertEqual(lease["arguments"]["subsidiary"], "Canada")
            self.assertEqual(lease["arguments"]["percent"], -8)
            self.assertEqual(closing["value"], round(-1338508.38 + 1982000 + 21234.56, 2))
            self.assertIn("1,750,000.00", cause["answer"])
            self.assertNotEqual(cost["value"], 7864.28)
            self.assertNotEqual(lease["value"], cost["value"])
