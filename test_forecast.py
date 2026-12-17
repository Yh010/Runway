import unittest
from decimal import Decimal
from forecast import forecast, read_csv


class ForecastTests(unittest.TestCase):
    def setUp(self):
        self.rows = forecast(read_csv("cash_balances.csv"), read_csv("cash_flows.csv"))

    def test_us_walkthrough(self):
        us = [r for r in self.rows if r["subsidiary"] == "Halden US"]
        self.assertEqual([r["closing"] for r in us[:3]],
                         list(map(Decimal, ["546531.35", "-1338508.38", "735985.23"])))
        self.assertEqual(us[1]["shortfall"], Decimal("1738508.38"))

    def test_first_breaches(self):
        self.assertEqual(len(self.rows), 39)
        for country, week in [("US", 2), ("UK", 4), ("India", 4)]:
            breaches = [r["week"] for r in self.rows
                        if r["subsidiary"] == "Halden " + country and r["shortfall"]]
            self.assertEqual(min(breaches), week)

    def test_exact_buffer_and_empty_weeks(self):
        rows = forecast([dict(subsidiary="Test", currency="USD",
                              opening_balance="400.00", min_buffer="400.00")], [])
        self.assertTrue(all(r["closing"] == 400 and r["shortfall"] == 0 for r in rows))
