import unittest

from runway.analysis import _variants, stress
from runway.forecast import baseline
from runway.funding import plan


class AnalysisTests(unittest.TestCase):
    def test_fx_sweep_holds_reporting_currency_fixed(self):
        rates = [{"currency": "USD", "rate_to_usd": "1"},
                 {"currency": "GBP", "rate_to_usd": "1.25"}]
        changes = list(_variants(rates, ("rate_to_usd",)))
        self.assertEqual([trial[0] for trial in changes], [3, 3])
        self.assertEqual([trial[-1][1]["rate_to_usd"] for trial in changes], ["1.125", "1.375"])
        self.assertEqual(rates[1]["rate_to_usd"], "1.25")

    def test_delayed_receipts_replay_original_trades(self):
        original = plan(baseline())
        delayed = stress(original)
        self.assertEqual(delayed["actions"], original["actions"])
        self.assertEqual(sum(r["shortfall"] > 0 for r in delayed["weekly"]), 19)
        self.assertEqual(delayed["shortfall_usd"], 1938865.58)
