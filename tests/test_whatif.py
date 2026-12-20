import unittest
from decimal import Decimal

from unittest.mock import patch

from runway.agent.whatif import prepare as bind, execute
from runway.evaluation.cases import cases
from runway.forecast import baseline
from runway.funding import plan
from runway.scenarios import Change, simulate


def prepare(question, country, week, action="earlier", event="payroll", funding="cash",
            group=False, source=False):
    fields = dict(action=action, event=event, funding=funding, group=group, source=source)
    return bind(fields, question, country, week)


def resolve(question, country, week, funding, *args, **kwargs):
    return execute(prepare(question, country, week, *args, **kwargs), funding)


class WhatIfTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.funding = plan(baseline())

    def test_prior_reference_cases(self):
        for question, tool, args, value in cases():
            if tool == "scenario":
                with self.subTest(question=question):
                    fields = ("earlier", "payroll") if args["change"] == "payroll_earlier" else ("later", "expected receipts")
                    result = resolve(question, args["subsidiary"], args["week"], self.funding, *fields)
                    self.assertEqual(result["arguments"], args)
                    self.assertEqual(result["value"], value)

    def test_shift_in_weeks(self):
        result = resolve("What if India's payroll moves two weeks earlier?", "India", None, self.funding)
        self.assertIn("W2 8,858,557.00", result["answer"])
        self.assertEqual(result["arguments"]["business_days"], -10)
        self.assertEqual(resolve("India payroll one week earlier", "India", 2, self.funding)["value"], 19904880)

    def test_week_specific_raise(self):
        result = resolve("What if US payroll increases by 10% in week 1?", "US", 1, self.funding, "increase", source=True)
        self.assertEqual(result["value"], 520508.02)
        week3 = simulate(Change("payroll", percent=Decimal(10), source_week=1), "Halden US")[2]
        self.assertEqual(week3["closing"], Decimal("709961.90"))

    def test_cheaper_lease_reoptimizes(self):
        result = resolve("What if the equipment lease is 10% cheaper?", None, None, self.funding, "decrease", "equipment lease", "plan")
        self.assertEqual(result["value"], 5163.07)
        self.assertEqual(result["calls"][-1]["tool"], "plan")

    def test_fixed_trades(self):
        result = resolve("What if every expected receipt arrives two weeks late? Does the plan survive?",
                         None, None, self.funding, "later", "expected receipts", "replay", group=True)
        self.assertEqual(result["value"], 1938865.58)
        self.assertIn("19 company-week breaches", result["answer"])
        self.assertEqual(result["calls"][-1]["tool"], "replay")

    def test_dates_and_days(self):
        shift = resolve("Move US week 1 payroll to January 11, 2027", "US", 1, self.funding, "date", source=True)
        self.assertEqual(shift["value"], 806764.66)
        late = resolve("What if US payroll is one business day later?", "US", 1, self.funding, "later")
        self.assertEqual(late["value"], shift["value"])

    def test_invalid_change_requires_clarification(self):
        for question in ["What if India payroll decreases 110%?", "Delay India payroll",
                         "India payroll 5% earlier", "Move India payroll to 2027-01-17",
                         "Move India payroll to January 15", "What if India payroll is 5.5 weeks late?"]:
            with self.subTest(question=question), self.assertRaises(ValueError):
                resolve(question, "India", None, self.funding)

    def test_validation_has_no_execution(self):
        with patch("runway.agent.whatif.simulate") as simulation, patch("runway.agent.whatif.plan") as solver:
            prepared = prepare("What if the lease is 10% cheaper?", None, None, "decrease", "equipment lease", "plan")
            self.assertEqual([step["tool"] for step in prepared.calls], ["scenario", "plan"])
            simulation.assert_not_called()
            solver.assert_not_called()
        result = execute(prepared, self.funding)
        self.assertEqual(result["calls"], prepared.calls)
        self.assertEqual(result["value"], 5163.07)

    def test_multiple_events_and_unsupported_country(self):
        with self.assertRaises(ValueError):
            prepare("What if UK payroll and rent increase by 10%?", "UK", None, "increase", "invalid")
        with self.assertRaises(ValueError):
            prepare("What if India's lease is 10% cheaper?", "India", None, "decrease", "equipment lease")

    def test_week_scope(self):
        source = prepare("Move US week 3 payroll one week later", "US", 3, "later", source=True)
        self.assertEqual(source.change.source_week, 3)
        output = prepare("What if US payroll rises by 5%? Give the closing cash in week 2", "US", 2, "increase")
        self.assertIsNone(output.change.source_week)
        self.assertEqual(output.week, 2)
