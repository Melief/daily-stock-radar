"""Tests for the all-ticker Inside Day calculation."""
import unittest
import pandas as pd

from scripts.inside_day import calculate_flags


class InsideDayTests(unittest.TestCase):
    def frame(self):
        return pd.DataFrame(
            {"Open": [10.0, 10.2], "High": [12.0, 11.5],
             "Low": [9.0, 9.5], "Close": [10.5, 10.8]},
            index=pd.to_datetime(["2026-12-17", "2026-12-18"]),
        )

    def test_inside_day_and_up_day(self):
        result = calculate_flags(self.frame(), "2026-12-18")
        self.assertTrue(result["inside_day"])
        self.assertTrue(result["up_day"])
        self.assertEqual(result["status"], "OK")

    def test_inside_day_without_up_day(self):
        frame = self.frame()
        frame.loc[frame.index[-1], "Close"] = 10.0
        result = calculate_flags(frame, "2026-12-18")
        self.assertTrue(result["inside_day"])
        self.assertFalse(result["up_day"])

    def test_equal_high_or_low_is_not_inside_day(self):
        frame = self.frame()
        frame.loc[frame.index[-1], "High"] = 12.0
        self.assertFalse(calculate_flags(frame, "2026-12-18")["inside_day"])

    def test_missing_expected_session_fails(self):
        with self.assertRaisesRegex(ValueError, "loopt achter"):
            calculate_flags(self.frame(), "2026-12-19")


if __name__ == "__main__":
    unittest.main()
