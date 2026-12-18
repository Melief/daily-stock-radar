"""Tests for targeted daily-bar recovery."""
import unittest

import pandas as pd

from scripts.ha_signals import _merge_targeted_daily_bar


class HaStopLevelTests(unittest.TestCase):
    def test_targeted_yahoo_session_merges_timezone_aware_bar(self):
        base_dates = pd.bdate_range(end="2026-12-14", periods=60)
        base = pd.DataFrame({
            "Open": 100.0, "High": 102.0, "Low": 99.0,
            "Close": 101.0, "Volume": 1000,
        }, index=base_dates)
        targeted_index = pd.DatetimeIndex(["2026-12-15 21:00:00"], tz="UTC")
        targeted = pd.DataFrame({
            "Open": [101.0], "High": [103.0], "Low": [100.0],
            "Close": [102.0], "Volume": [1200],
        }, index=targeted_index)

        merged = _merge_targeted_daily_bar(base, targeted, pd.Timestamp("2026-12-15").date())

        self.assertEqual(merged.index[-1], pd.Timestamp("2026-12-15"))
        self.assertEqual(float(merged.iloc[-1]["Close"]), 102.0)
        self.assertEqual(len(merged), len(base) + 1)

    def test_targeted_yahoo_session_must_contain_expected_date(self):
        base = pd.DataFrame({
            "Open": [100.0], "High": [102.0], "Low": [99.0],
            "Close": [101.0], "Volume": [1000],
        }, index=pd.DatetimeIndex(["2026-12-14"]))
        targeted = base.copy()

        with self.assertRaisesRegex(ValueError, "vereiste sessie"):
            _merge_targeted_daily_bar(base, targeted, pd.Timestamp("2026-12-15").date())



if __name__ == "__main__":
    unittest.main()
