"""Tests for DSR stop and 2R calculations."""
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

from scripts import entry_risk as er


class EntryRiskTests(unittest.TestCase):
    def test_long_stop_risk_and_2r_target(self):
        result = er.calculate_entry_risk("LONG", 100, 95, 102, "2026-11-20", 1000000, consolidation_pivot_status="OK")
        self.assertEqual(result["risk_per_share"], 5)
        self.assertEqual(result["risk_pct"], 5)
        self.assertEqual(result["target_2r"], 110)
        self.assertEqual(result["breakout_reference_status"], "GEEN_BREAKOUT")
        self.assertEqual(result["action"], "WACHTEN OP ACTUELE CONSOLIDATIEPIVOT")

    def test_long_buy_zone_is_limited_to_five_percent_above_reference(self):
        within = er.calculate_entry_risk("LONG", 104, 95, 100, "2026-11-20", 1000000, consolidation_pivot_status="OK", current_ha_close=101, current_close=101)
        extended = er.calculate_entry_risk("LONG", 106, 95, 100, "2026-11-20", 1000000, consolidation_pivot_status="OK", current_ha_close=101, current_close=101)
        self.assertEqual(within["long_buy_zone_status"], "WITHIN_5PCT")
        self.assertEqual(extended["long_buy_zone_status"], "EXTENDED")

    def test_regular_close_above_pivot_does_not_confirm_without_ha_close(self):
        result = er.calculate_entry_risk("LONG", 104, 95, 100, "2026-11-20", 1800,
                                         consolidation_pivot_status="OK")
        self.assertEqual(result["breakout_reference_status"], "GEEN_BREAKOUT")
        self.assertEqual(result["long_buy_zone_status"], "NOT_BROKEN")

    def test_official_close_confirms_current_breakout_not_heikin_ashi_close(self):
        result = er.calculate_entry_risk(
            "LONG", 104, 95, 100, "2026-11-20", 1800,
            consolidation_pivot_status="OK", current_ha_close=99, current_close=101,
        )
        self.assertEqual(result["breakout_reference_status"], "BREAKOUT_BEVESTIGD")
        self.assertEqual(result["breakout_reference_close"], 104)
        self.assertEqual(result["breakout_reference_ha_close"], 99)
    def test_historical_breakout_that_falls_back_below_ha_pivot_is_not_active(self):
        result = er.calculate_entry_risk("LONG", 99, 95, 100, "2026-11-20", 1800,
                                         consolidation_pivot_status="OK",
                                         prior_breakout_date="2026-11-18",
                                         prior_breakout_close=102, prior_breakout_ha_close=101,
                                         current_ha_close=99, current_close=99)
        self.assertEqual(result["breakout_reference_status"], "BREAKOUT_TERUGGEVALLEN")
        self.assertEqual(result["long_buy_zone_status"], "NOT_BROKEN")

    def test_long_uses_earlier_confirmed_breakout_evidence(self):
        result = er.calculate_entry_risk(
            "LONG", 104, 95, 100, "2026-11-20", 1800,
            consolidation_pivot_status="OK",
            prior_breakout_date="2026-11-18",
            prior_breakout_close=102.5,
            prior_breakout_volume=3200, current_ha_close=101.5, prior_breakout_ha_close=102.8, current_close=101.5,
        )
        self.assertEqual(result["breakout_reference_status"], "BREAKOUT_BEVESTIGD")
        self.assertEqual(result["breakout_reference_date"], "2026-11-18")
        self.assertEqual(result["breakout_reference_close"], 102.5)
        self.assertEqual(result["breakout_reference_volume"], 3200)
        self.assertEqual(result["long_buy_zone_status"], "WITHIN_5PCT")

    def test_short_stop_risk_and_2r_target(self):
        result = er.calculate_entry_risk("SHORT", 100, 105, 95, "2026-11-20", 1000000,
                                         news_status="CHECKED", borrow_status="AVAILABLE", consolidation_pivot_status="OK")
        self.assertEqual(result["risk_per_share"], 5)
        self.assertEqual(result["risk_pct"], 5)
        self.assertEqual(result["target_2r"], 90)
        self.assertEqual(result["breakout_reference_status"], "GEEN_DOORBRAAK")
        self.assertEqual(result["action"], "WACHTEN OP ACTUELE CONSOLIDATIEPIVOT")

    def test_long_2r_target_is_compared_with_confirmed_resistance(self):
        result = er.calculate_entry_risk(
            "LONG", 100, 95, 102, "2026-11-20", 1000000,
            news_status="CHECKED", nearest_resistance=108, consolidation_pivot_status="OK"
        )
        self.assertEqual(result["target_2r"], 110)
        self.assertEqual(result["target_feasibility"], "2R_DOEL_BOVEN_WEERSTAND")

    def test_short_2r_target_is_compared_with_confirmed_support(self):
        result = er.calculate_entry_risk(
            "SHORT", 100, 105, 95, "2026-11-20", 1000000,
            news_status="CHECKED", borrow_status="AVAILABLE", nearest_support=92, consolidation_pivot_status="OK"
        )
        self.assertEqual(result["target_2r"], 90)
        self.assertEqual(result["target_feasibility"], "2R_DOEL_ONDER_STEUN")

    def test_missing_swing_level_keeps_target_feasibility_unknown(self):
        result = er.calculate_entry_risk("LONG", 100, 95, 102, "2026-11-20", 1000000, consolidation_pivot_status="OK")
        self.assertEqual(result["target_feasibility"], "ONBEKEND")

    def test_invalid_stop_is_not_used(self):
        result = er.calculate_entry_risk("LONG", 100, 105, 110, "2026-11-20", 1000)
        self.assertEqual(result["entry_status"], "WACHTEN_OP_EMA8")
        self.assertEqual(result["action"], "WACHTEN OP EMA8-BEVESTIGING")
        self.assertEqual(result["risk_per_share"], "")
        self.assertEqual(result["target_2r"], "")

    def test_missing_stop_remains_unknown(self):
        result = er.calculate_entry_risk("SHORT", 100, None, 90, "2026-11-20", 1000)
        self.assertEqual(result["entry_status"], "ONBEKEND_STOP_OF_ENTRY")
        self.assertEqual(result["action"], "WACHTEN OP BEVESTIGING")

    def test_nan_prior_breakout_date_is_not_treated_as_confirmed_breakout(self):
        result = er.calculate_entry_risk(
            "LONG", 100, 95, 100, "2026-11-20", 1800,
            consolidation_pivot_status="OK",
            prior_breakout_date=float("nan"),
            prior_breakout_close=None,
            prior_breakout_volume=None,
        )
        self.assertEqual(result["breakout_reference_status"], "GEEN_BREAKOUT")
        self.assertEqual(result["breakout_reference_date"], "")
        self.assertEqual(result["breakout_reference_close"], "")
        self.assertEqual(result["breakout_reference_volume"], "")

    def test_missing_prior_breakout_values_do_not_crash_output_rounding(self):
        result = er.calculate_entry_risk(
            "LONG", 104, 95, 100, "2026-11-20", 1800,
            consolidation_pivot_status="OK",
            prior_breakout_date="2026-11-18",
            prior_breakout_close=None,
            prior_breakout_volume=None, current_ha_close=101, prior_breakout_ha_close=101.5, current_close=101,
        )
        self.assertEqual(result["breakout_reference_status"], "BREAKOUT_BEVESTIGD")
        self.assertEqual(result["breakout_reference_date"], "2026-11-18")
        self.assertEqual(result["breakout_reference_close"], "")
        self.assertEqual(result["breakout_reference_volume"], "")

    def test_missing_borrow_does_not_override_technical_entry_status(self):
        result = er.calculate_entry_risk("SHORT", 100, 105, 95, "2026-11-20", 1000,
                                         news_status="UNKNOWN", borrow_status="ONBEKEND",
                                         consolidation_pivot_status="OK", current_ha_close=94, current_close=94)
        self.assertEqual(result["breakout_reference_status"], "DOORBRAAK_BEVESTIGD")
        self.assertEqual(result["action"], "WACHTEN OP ACTUELE CONSOLIDATIEPIVOT")


    def test_build_rows_uses_ema8_for_long_and_short_stops(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            technical = root / "technical_scores.csv"
            long_sw = root / "long_sw_status.csv"
            technical.write_text(
                "ticker,score_status,long_score,short_score,sma20,sma50,close_completed,ema8,"
                "last_ha_long_stop,last_ha_short_stop,last_ha_long_stop_date,"
                "last_ha_short_stop_date,score_date\n"
                "LONG,OK,4,0,90,95,100,95,80,120,2026-11-20,2026-11-20,2026-11-27\n"
                "SHORT,OK,0,4,110,115,100,105,80,90,2026-11-20,2026-11-20,2026-11-27\n",
                encoding="utf-8",
            )
            long_sw.write_text(
                "ticker,fundamental_status,sw_status\nLONG,PASS,PASS\n",
                encoding="utf-8",
            )
            with patch.object(er, "TECHNICAL", technical), patch.object(er, "LONG_SW", long_sw), \
                 patch.object(er, "BORROW", root / "missing_borrow.csv"), \
                 patch.object(er, "RISK_NEWS", root / "missing_news.csv"):
                rows = er.build_rows()

        by_side = {row["candidate_type"]: row for row in rows}
        self.assertEqual(by_side["LONG"]["stop"], 95)
        self.assertEqual(by_side["LONG"]["risk_per_share"], 5)
        self.assertEqual(by_side["LONG"]["target_2r"], 110)
        self.assertEqual(by_side["SHORT"]["stop"], 105)
        self.assertEqual(by_side["SHORT"]["risk_per_share"], 5)
        self.assertEqual(by_side["SHORT"]["target_2r"], 90)
        self.assertEqual(by_side["LONG"]["stop_date"], "2026-11-27")
        self.assertEqual(by_side["SHORT"]["stop_date"], "2026-11-27")

    def test_long_entry_gate_uses_ordinary_candle_rules_and_ema8_under_five_percent(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            technical, long_sw, ha_signals, risk_news = (root / name for name in
                ("technical.csv", "long_sw.csv", "ha.csv", "risk_news.csv"))
            technical.write_text(
                "ticker,score_status,long_score,short_score,sma20,sma50,close_completed,ema8,score_date\n"
                "PASS,OK,4,0,90,95,104,100,2026-11-27\n"
                "AT5,OK,4,0,90,95,105,100,2026-11-27\n"
                "BELOW,OK,4,0,90,95,99,100,2026-11-27\n"
                "ROUND5,OK,4,0,90,95,105.0004,100,2026-11-27\n"
                "HAFAIL,OK,4,0,90,95,104,100,2026-11-27\n", encoding="utf-8")
            long_sw.write_text(
                "ticker,fundamental_status,sw_status\nPASS,PASS,PASS\nAT5,PASS,PASS\n"
                "BELOW,PASS,PASS\nROUND5,PASS,PASS\nHAFAIL,PASS,PASS\n", encoding="utf-8")
            ha_signals.write_text(
                "ticker,ha_day_type,ha_open_equals_low,ha_strong_signal\n"
                "PASS,UP,True,True\nAT5,UP,True,True\nBELOW,UP,True,True\n"
                "ROUND5,UP,True,True\nHAFAIL,DOWN,False,False\n", encoding="utf-8")
            risk_news.write_text(
                "ticker,candidate_type,long_ath_within_21_sessions,long_up_day,long_open_equals_low\\n"
                "PASS,LONG,True,True,True\\nAT5,LONG,True,True,True\\n"
                "BELOW,LONG,True,True,True\\nROUND5,LONG,True,True,True\\n"
                "HAFAIL,LONG,True,False,True\\n", encoding="utf-8")
            with patch.object(er, "TECHNICAL", technical), patch.object(er, "LONG_SW", long_sw), patch.object(er, "HA_SIGNALS", ha_signals), patch.object(er, "BORROW", root / "missing_borrow.csv"), patch.object(er, "RISK_NEWS", risk_news):
                rows = er.build_rows()
        by_ticker = {row["ticker"]: row for row in rows}
        self.assertEqual(by_ticker["PASS"]["entry_eligibility"], "ENTRYWAARDIG")
        self.assertEqual(by_ticker["PASS"]["ema8_distance_pct"], 4.0)
        self.assertEqual(by_ticker["AT5"]["entry_eligibility"], "WATCHLIST_EMA8")
        self.assertEqual(by_ticker["BELOW"]["entry_eligibility"], "WATCHLIST_EMA8")
        self.assertEqual(by_ticker["ROUND5"]["ema8_distance_pct"], 5.0)
        self.assertEqual(by_ticker["ROUND5"]["entry_eligibility"], "WATCHLIST_EMA8")
        self.assertEqual(by_ticker["HAFAIL"]["entry_eligibility"], "WATCHLIST_LONG_CONDITIONS")
        self.assertEqual(len(rows), 5)

    def test_entry_risk_build_rows_does_not_require_optional_borrow_file(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            technical = root / "technical_scores.csv"
            long_sw = root / "long_sw_status.csv"
            technical.write_text(
                "ticker,score_status,long_score,short_score,sma20,sma50\n",
                encoding="utf-8",
            )
            long_sw.write_text("ticker,fundamental_status,sw_status\n", encoding="utf-8")
            with patch.object(er, "TECHNICAL", technical), patch.object(er, "LONG_SW", long_sw), \
                 patch.object(er, "BORROW", root / "missing_borrow.csv"), \
                 patch.object(er, "RISK_NEWS", root / "missing_news.csv"):
                self.assertEqual(er.build_rows(), [])


    def test_invalid_stop_still_reports_ha_breakout_evidence(self):
        result = er.calculate_entry_risk(
            "LONG", 100, 105, 95, "2026-11-20", 1200,
            consolidation_pivot_status="OK",
            consolidation_pivot_date="2026-11-10",
            current_ha_close=96, current_close=96,
        )
        self.assertEqual(result["entry_status"], "WACHTEN_OP_EMA8")
        self.assertEqual(result["action"], "WACHTEN OP EMA8-BEVESTIGING")
        self.assertEqual(result["risk_per_share"], "")
        self.assertEqual(result["consolidation_pivot_status"], "OK")
        self.assertEqual(result["breakout_reference_status"], "BREAKOUT_BEVESTIGD")
        self.assertEqual(result["breakout_reference_date"], "2026-11-20")
        self.assertEqual(result["breakout_reference_close"], 100)
        self.assertEqual(result["breakout_reference_ha_close"], 96)
        self.assertEqual(result["breakout_reference_volume"], 1200)


    def test_short_waits_for_ema8_to_become_a_valid_stop(self):
        result = er.calculate_entry_risk(
            "SHORT", 100, 95, 90, "2026-11-27", 1000,
            consolidation_pivot_status="OK",
        )
        self.assertEqual(result["entry_status"], "WACHTEN_OP_EMA8")
        self.assertEqual(result["action"], "WACHTEN OP EMA8-BEVESTIGING")
        self.assertEqual(result["stop"], 95)
        self.assertEqual(result["risk_per_share"], "")
        self.assertEqual(result["target_2r"], "")
        self.assertEqual(result["target_feasibility"], "NVT_WACHTEN_OP_EMA8")

if __name__ == "__main__":
    unittest.main()
