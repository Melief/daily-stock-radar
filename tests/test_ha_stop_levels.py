"""Tests for latest completed Heikin-Ashi stop levels."""
import unittest

import pandas as pd

from scripts.ha_signals import latest_ha_stops, _merge_targeted_daily_bar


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

    def test_rising_ha_series_returns_latest_low_equals_open_stop(self):
        dates = pd.bdate_range("2026-10-01", periods=40)
        frame = pd.DataFrame({
            "Open": [100 + i for i in range(40)],
            "High": [102 + i for i in range(40)],
            "Low": [100 + i for i in range(40)],
            "Close": [100.5 + i for i in range(40)],
        }, index=dates)
        result = latest_ha_stops(frame)
        self.assertNotEqual(result["last_ha_long_stop"], "")
        self.assertEqual(result["last_ha_long_stop_date"], dates[-1].strftime("%Y-%m-%d"))
        self.assertEqual(result["last_ha_short_stop"], "")

    def test_falling_ha_series_returns_latest_high_equals_open_stop(self):
        dates = pd.bdate_range("2026-10-01", periods=40)
        frame = pd.DataFrame({
            "Open": [200 - i for i in range(40)],
            "High": [200 - i for i in range(40)],
            "Low": [198 - i for i in range(40)],
            "Close": [199.5 - i for i in range(40)],
        }, index=dates)
        result = latest_ha_stops(frame)
        self.assertNotEqual(result["last_ha_short_stop"], "")
        self.assertEqual(result["last_ha_short_stop_date"], dates[-1].strftime("%Y-%m-%d"))
        self.assertEqual(result["last_ha_long_stop"], "")

    def test_empty_frame_returns_explicit_unknown_stops(self):
        result = latest_ha_stops(pd.DataFrame())
        self.assertEqual(result["last_ha_long_stop"], "")
        self.assertEqual(result["last_ha_short_stop"], "")


if __name__ == "__main__":
    unittest.main()
