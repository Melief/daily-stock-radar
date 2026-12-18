"""Tests for the retained DSR Long entry eligibility rules."""
import unittest
from scripts import entry_risk as er


class EntryEligibilityTests(unittest.TestCase):
    def test_up_day_open_low_and_ema8_within_five_percent_is_eligible(self):
        result = er.evaluate_long_entry_eligibility(104, 100, True, True, "UP")
        self.assertEqual(result["entry_eligibility"], "ENTRYWAARDIG")
        self.assertEqual(result["ema8_distance_pct"], 4.0)

    def test_five_percent_or_more_above_ema8_is_watchlist(self):
        result = er.evaluate_long_entry_eligibility(105, 100, True, True, "UP")
        self.assertEqual(result["entry_eligibility"], "WATCHLIST_EMA8")

    def test_missing_conditions_remain_unknown(self):
        result = er.evaluate_long_entry_eligibility(104, 100, None, True, "UP")
        self.assertEqual(result["entry_eligibility"], "ONBEKEND")

    def test_ha_down_or_unknown_does_not_qualify(self):
        self.assertEqual(
            er.evaluate_long_entry_eligibility(104, 100, True, True, "DOWN")["entry_eligibility"],
            "WATCHLIST_LONG_CONDITIONS",
        )
        self.assertEqual(
            er.evaluate_long_entry_eligibility(104, 100, True, True, "")["entry_eligibility"],
            "ONBEKEND",
        )

    def test_down_day_or_open_not_equal_low_fails_entry_conditions(self):
        self.assertEqual(
            er.evaluate_long_entry_eligibility(104, 100, False, True, "UP")["entry_eligibility"],
            "WATCHLIST_LONG_CONDITIONS",
        )
        self.assertEqual(
            er.evaluate_long_entry_eligibility(104, 100, True, False, "UP")["entry_eligibility"],
            "WATCHLIST_LONG_CONDITIONS",
        )


if __name__ == "__main__":
    unittest.main()
