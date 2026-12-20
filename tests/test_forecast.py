import unittest
from datetime import date, timedelta
from decimal import Decimal
from runway.forecast import forecast, parse_date, read_csv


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

    def test_all_fridays_against_cumulative_transactions(self):
        balances = read_csv("cash_balances.csv")
        flows = read_csv("cash_flows.csv")
        for row in self.rows:
            name = row["subsidiary"]
            friday = date(2027, 1, 8) + timedelta(weeks=row["week"] - 1)
            opening = next(b["opening_balance"] for b in balances if b["subsidiary"] == name)
            net = sum(Decimal(f["amount"]) for f in flows
                      if f["subsidiary"] == name and parse_date(f["date"]) <= friday)
            self.assertEqual(row["friday"], friday)
            self.assertEqual(row["closing"], Decimal(opening) + net)

    def test_invalid_cash_flows(self):
        account = read_csv("cash_balances.csv")[0]
        flow = dict(subsidiary=account["subsidiary"], currency=account["currency"],
                    amount="25", date="04-01-2027")
        for change, message in [({"subsidiary": "Other"}, "Unknown subsidiary"),
                                ({"currency": "XYZ"}, "Currency mismatch"),
                                ({"date": "2027-01-09"}, "Weekend"),
                                ({"date": "31-02-2027"}, "Invalid date"),
                                ({"date": None}, "Invalid date")]:
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, message):
                forecast([account], [flow | change])
        with self.assertRaisesRegex(ValueError, "Duplicate opening"):
            forecast([account, account], [])

    def test_supported_dates(self):
        for value in ["2027-01-04", "04-01-2027"]:
            self.assertEqual(parse_date(value), date(2027, 1, 4))
