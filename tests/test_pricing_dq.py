import unittest

import pandas as pd

from pricing_dq import checks, generate, golden


class PricingDQ(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.master = generate.securities()
        cls.truth = generate.true_prices(cls.master)
        cls.dates = sorted(cls.truth.date.unique())
        cls.feeds, _ = generate.vendor_feeds(cls.master, cls.truth)
        cls.mapped, cls.unmapped = checks.map_identifiers(cls.feeds, cls.master)
        cls.checked = checks.run_checks(cls.mapped)

    def test_all_vendor_identifiers_map_to_master(self):
        self.assertEqual(len(self.unmapped), 0)

    def test_unknown_identifier_is_reported_not_dropped_silently(self):
        bad = pd.DataFrame([{"date": self.dates[0], "vendor": "VendorA", "vendor_id": "NOPE", "price": 1.0, "label": ""}])
        _, unmapped = checks.map_identifiers(bad, self.master)
        self.assertEqual(len(unmapped), 1)

    def test_checks_catch_most_errors_with_few_false_alarms(self):
        bad = self.checked.label != ""
        tp = (self.checked.flagged & bad).sum()
        self.assertGreater(tp / bad.sum(), 0.9)
        self.assertGreater(tp / self.checked.flagged.sum(), 0.95)

    def test_cross_vendor_check_flags_outlier(self):
        d = self.dates[0]
        df = pd.DataFrame({"date": [d] * 3, "vendor": ["VendorA", "VendorB", "VendorC"], "security_id": "S1",
                           "asset_class": "equity", "price": [100.0, 100.1, 130.0], "label": ""})
        out = checks.run_checks(df).set_index("vendor")
        self.assertTrue(out.loc["VendorC", "chk_cross_vendor"])
        self.assertFalse(out.loc["VendorA", "chk_cross_vendor"])

    def test_stale_price_flagged_when_market_moves(self):
        d0, d1 = self.dates[0], self.dates[1]
        rows = []
        for v, p0, p1 in [("VendorA", 100.0, 100.0), ("VendorB", 100.0, 103.0), ("VendorC", 100.0, 103.1)]:
            rows += [{"date": d0, "vendor": v, "security_id": "S1", "asset_class": "equity", "price": p0, "label": ""},
                     {"date": d1, "vendor": v, "security_id": "S1", "asset_class": "equity", "price": p1, "label": ""}]
        out = checks.run_checks(pd.DataFrame(rows))
        stale = out[(out.date == d1) & (out.vendor == "VendorA")].chk_stale.iloc[0]
        self.assertTrue(stale)

    def test_golden_copy_beats_unchecked_baselines(self):
        gold = golden.golden_copy(self.checked, self.master, self.dates)
        raw_avg = self.checked.groupby(["security_id", "date"]).price.mean().reset_index()
        self.assertGreater(golden.accuracy(gold, self.truth), golden.accuracy(raw_avg, self.truth))
        self.assertEqual(len(gold), len(self.master) * len(self.dates))

    def test_golden_copy_prefers_bond_specialist(self):
        gold = golden.golden_copy(self.checked, self.master, self.dates)
        bonds = gold.merge(self.master[["security_id", "asset_class"]])
        bonds = bonds[bonds.asset_class == "bond"]
        self.assertGreater((bonds.source == "VendorB").mean(), 0.9)


if __name__ == "__main__":
    unittest.main()
