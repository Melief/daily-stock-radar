"""Tests for the retained DSR Long entry eligibility rules."""
import unittest
from scripts import entry_risk as er


class EntryEligibilityTests(unittest.TestCase):
    def test_up_day_open_low_and_price_above_ema8_is_eligible(self):
        result = er.evaluate_long_entry_eligibility(104, 100, 100, True, True)
        self.assertEqual(result["entry_eligibility"], "ENTRYWAARDIG")
        self.assertEqual(result["ema8_distance_pct"], 4.0)

    def test_five_percent_or_more_above_ema8_remains_eligible_and_distance_is_shown(self):
        result = er.evaluate_long_entry_eligibility(105, 100, 100, True, True)
        self.assertEqual(result["entry_eligibility"], "ENTRYWAARDIG")
        self.assertEqual(result["ema8_distance_pct"], 5.0)

    def test_five_seven_and_ten_percent_above_ema8_remain_eligible(self):
        for close in (105, 107, 110):
            with self.subTest(close=close):
                result = er.evaluate_long_entry_eligibility(close, 100, 100, True, True)
                self.assertEqual(result["entry_eligibility"], "ENTRYWAARDIG")
                self.assertAlmostEqual(result["ema8_distance_pct"], (close / 100 - 1) * 100)

    def test_price_equal_to_or_below_either_ema_is_not_eligible(self):
        self.assertEqual(er.evaluate_long_entry_eligibility(100, 100, 99, True, True)["entry_eligibility"], "WATCHLIST_EMA8")
        self.assertEqual(er.evaluate_long_entry_eligibility(101, 100, 101, True, True)["entry_eligibility"], "WATCHLIST_EMA8")
        self.assertEqual(er.evaluate_long_entry_eligibility(99, 100, 100, True, True)["entry_eligibility"], "WATCHLIST_EMA8")

    def test_price_below_ema8_remains_watchlist(self):
        result = er.evaluate_long_entry_eligibility(99, 100, 100, True, True)
        self.assertEqual(result["entry_eligibility"], "WATCHLIST_EMA8")
        self.assertEqual(result["ema8_distance_pct"], -1.0)

    def test_missing_conditions_remain_unknown(self):
        result = er.evaluate_long_entry_eligibility(104, 100, 100, None, True)
        self.assertEqual(result["entry_eligibility"], "ONBEKEND")

    def test_ha_direction_is_not_an_entry_condition(self):
        result = er.evaluate_long_entry_eligibility(104, 100, 100, True, True)
        self.assertEqual(result["entry_eligibility"], "ENTRYWAARDIG")

    def test_down_day_or_open_not_equal_low_fails_entry_conditions(self):
        self.assertEqual(
            er.evaluate_long_entry_eligibility(104, 100, 100, False, True)["entry_eligibility"],
            "WATCHLIST_LONG_CONDITIONS",
        )
        self.assertEqual(
            er.evaluate_long_entry_eligibility(104, 100, 100, True, False)["entry_eligibility"],
            "WATCHLIST_LONG_CONDITIONS",
        )


if __name__ == "__main__":
    unittest.main()
