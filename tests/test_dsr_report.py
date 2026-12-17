"""Tests for the DSR consolidated report."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from scripts import dsr_report as report


class DsrReportTests(unittest.TestCase):
    def test_long_requires_fundamental_technical_gate_and_ordinary_candle_rules_but_not_sw(self):
        tickers = ("PASS", "NO_ATH", "DOWN_DAY", "NO_OPEN_LOW", "BELOW_SMA", "LOW_SCORE",
                   "SW_LOW", "SW_UNKNOWN", "FUND_FAIL")
        fundamental_rows = [{"ticker": t, "fundamental_status": "PASS"} for t in tickers]
        fundamental_rows[-1]["fundamental_status"] = "FAIL"
        sw_rows = [{"ticker": t, "sw_status": "PASS", "financial_health_score": "5"} for t in tickers]
        sw_rows[6].update({"sw_status": "EXCLUDED", "financial_health_score": "2"})
        sw_rows.pop(7)  # No SW record is also non-blocking.
        technical_rows = [{"ticker": t, "score_status": "OK", "long_score": "4",
            "above_sma20_completed": "True", "above_sma50_completed": "True"} for t in tickers]
        technical_rows[4]["above_sma20_completed"] = "False"
        technical_rows[5]["long_score"] = "2"
        risk_rows = [{"ticker": t, "candidate_type": "LONG", "long_ath_within_21_sessions": "True",
            "long_up_day": "True", "long_open_equals_low": "True"} for t in tickers]
        risk_rows[1]["long_ath_within_21_sessions"] = "False"
        risk_rows[2]["long_up_day"] = "False"
        risk_rows[3]["long_open_equals_low"] = "False"
        selected = report.select_long_candidates(fundamental_rows, sw_rows, technical_rows, risk_rows)
        self.assertEqual([r["ticker"] for r in selected], ["PASS", "SW_LOW", "SW_UNKNOWN"])
        self.assertEqual(selected[1]["sw_status"], "EXCLUDED")
        self.assertEqual(selected[2]["sw_status"], "ONBEKEND")

    def test_short_requires_technical_score_and_existing_sma_alignment(self):
        rows = [
            {"ticker": "AAA", "score_status": "OK", "short_score": "4", "sma20": "90", "sma50": "100"},
            {"ticker": "BBB", "score_status": "OK", "short_score": "4", "sma20": "110", "sma50": "100"},
            {"ticker": "CCC", "score_status": "OK", "short_score": "2", "sma20": "90", "sma50": "100"},
            {"ticker": "DDD", "score_status": "ONBEKEND", "short_score": "5", "sma20": "90", "sma50": "100"},
        ]
        self.assertEqual([r["ticker"] for r in report.select_short_candidates(rows)], ["AAA"])

    def test_52_week_and_ath_proximity_thresholds(self):
        self.assertTrue(report.proximity_bar(4, "52w").startswith("🟠 96.0%"))
        self.assertTrue(report.proximity_bar(-2, "52w").startswith("🟢 102.0%"))
        self.assertTrue(report.proximity_bar(12, "ath").startswith("🟠 88.0%"))
        self.assertTrue(report.proximity_bar(20, "ath").startswith("🔴 80.0%"))

    def test_ha_lists_use_confirmed_21_8_pivot_flags(self):
        rows = [
            {"ticker": "OLD", "ha_pivot_up": "False", "ha_pivot_down": "False"},
            {"ticker": "LONG", "ha_pivot_up": "True", "ha_pivot_down": "False"},
            {"ticker": "SHORT", "ha_pivot_up": "False", "ha_pivot_down": "True"},
            {"ticker": "ORDINARY", "ha_strong_signal": "True", "ha_strong_down_signal": "True"},
        ]
        self.assertEqual([r["ticker"] for r in report.select_ha_long_signals(rows)], ["LONG"])
        self.assertEqual([r["ticker"] for r in report.select_ha_short_signals(rows)], ["SHORT"])

    def test_long_technical_gate_requires_close_above_both_smas_not_sma_alignment(self):
        rows = [
            {"ticker": "PASS", "score_status": "OK", "long_score": "4",
             "above_sma20_completed": "True", "above_sma50_completed": "True"},
            {"ticker": "BELOW20", "score_status": "OK", "long_score": "4",
             "above_sma20_completed": "False", "above_sma50_completed": "True"},
            {"ticker": "BELOW50", "score_status": "OK", "long_score": "4",
             "above_sma20_completed": "True", "above_sma50_completed": "False"},
            {"ticker": "UNKNOWN", "score_status": "OK", "long_score": "4",
             "above_sma20_completed": "", "above_sma50_completed": "True"},
        ]
        self.assertEqual([r["ticker"] for r in report.select_long_technical_candidates(rows)], ["PASS"])

    def test_empty_table_is_explicit(self):
        self.assertEqual(report._table(["Ticker"], []), "_Geen kandidaten._")

    def test_short_sw_alignment_cell_can_remain_blank(self):
        rendered = report._table(["Ticker", "SW", "Borrow"], [["AAA", "__EMPTY__", "AVAILABLE"]])
        self.assertIn("| AAA |  | AVAILABLE |", rendered)

    def test_report_never_claims_full_when_market_regime_is_unknown(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "data").mkdir()
            files = {
                "technical_scores.csv": "ticker,score_status,long_score,close_completed,sma50,short_score,sma20\n",
                "ha_signals.csv": "ticker,ha_strong_signal,ha_strong_down_signal,above_sma20,above_sma50\n",
                "dsr_source_status.csv": "source,status,ticker_count,last_success_at,age_hours,detail\n",
                "long_fundamentals.csv": "ticker,fundamental_status\n",
                "long_sw_status.csv": "ticker,fundamental_status,sw_status\n",
                "short_borrow.csv": "ticker,status\n",
                "candidate_risk_news.csv": "ticker,risk_status,news_items\n",
            }
            for name, content in files.items():
                (root / "data" / name).write_text(content, encoding="utf-8")
            (root / "data" / "market_context.json").write_text(
                '{"session_date":"2026-11-20","market_regime":"ONBEKEND","symbols":{}}',
                encoding="utf-8",
            )
            for name in ("technical_score_status.json", "long_fundamental_status.json",
                         "long_sw_status.json", "short_borrow_status.json",
                         "candidate_risk_news_status.json", "dsr_run_status.json"):
                (root / "data" / name).write_text("{}", encoding="utf-8")
            with patch.object(report, "DATA", root / "data"), patch.object(report, "ROOT", root):
                text, details = report.build_report()
            self.assertIn("GEDEELTELIJKE DSR", text)
            self.assertEqual(details["status"], "PARTIAL")
            self.assertTrue(any("SPX/QQQ-marktcontext" in item for item in details["pending_components"]))


    def test_optional_borrow_partial_does_not_block_full_report(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            data = root / "data"
            data.mkdir()
            csv_files = {
                "technical_scores.csv": "ticker,score_status,long_score,close_completed,sma50,short_score,sma20,above_sma20_completed,above_sma50_completed\n",
                "ha_signals.csv": "ticker,ha_pivot_up,ha_pivot_down\n",
                "dsr_source_status.csv": "source,status,ticker_count,last_success_at,age_hours,detail\nManual,MANUAL,1,,,manual\n",
                "long_fundamentals.csv": "ticker,fundamental_status\n",
                "long_sw_status.csv": "ticker,fundamental_status,sw_status\n",
                "short_borrow.csv": "ticker,status\n",
                "candidate_risk_news.csv": "ticker,candidate_type,risk_status,news_items\n",
                "entry_risk.csv": "ticker,candidate_type,entry_status,target_feasibility\n",
            }
            for name, content in csv_files.items():
                (data / name).write_text(content, encoding="utf-8")
            (data / "market_context.json").write_text(
                '{"status":"FULL","data_status":"FULL","session_date":"2026-11-20","market_regime":"RISK-OFF","symbols":{}}',
                encoding="utf-8",
            )
            statuses = {
                "technical_score_status.json": {"status": "FULL"},
                "long_fundamental_status.json": {"status": "FULL", "unknown": 0, "passed": 0, "failed": 0},
                "long_sw_status.json": {"status": "FULL", "unknown": 0, "passed": 0, "excluded_sw": 0},
                "short_borrow_status.json": {"status": "PARTIAL", "unknown": 4},
                "candidate_risk_news_status.json": {"status": "FULL", "unknown": 0, "review_required": 3},
                "entry_risk_status.json": {"status": "FULL", "unknown": 0},
                "dsr_run_status.json": {},
            }
            import json
            for name, payload in statuses.items():
                (data / name).write_text(json.dumps(payload), encoding="utf-8")
            with patch.object(report, "DATA", data), patch.object(report, "ROOT", root):
                rendered, details = report.build_report()
            self.assertEqual(details["status"], "FULL")
            self.assertIn("VOLLEDIGE DSR", rendered)
            self.assertFalse(details["pending_components"])
            self.assertTrue(any("News/event review" in item for item in details["non_blocking_components"]))


    def test_optional_news_unknowns_are_reported_as_non_blocking(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            data = root / "data"
            data.mkdir()
            csv_files = {
                "technical_scores.csv": "ticker,score_status,long_score,close_completed,sma50,short_score,sma20,above_sma20_completed,above_sma50_completed\n",
                "ha_signals.csv": "ticker,ha_pivot_up,ha_pivot_down\n",
                "dsr_source_status.csv": "source,status,ticker_count,last_success_at,age_hours,detail\nManual,MANUAL,1,,,manual\n",
                "long_fundamentals.csv": "ticker,fundamental_status\n",
                "long_sw_status.csv": "ticker,fundamental_status,sw_status\n",
                "short_borrow.csv": "ticker,status\n",
                "candidate_risk_news.csv": "ticker,candidate_type,risk_status,news_items\n",
                "entry_risk.csv": "ticker,candidate_type,entry_status,target_feasibility\n",
            }
            for name, content in csv_files.items():
                (data / name).write_text(content, encoding="utf-8")
            (data / "market_context.json").write_text(
                '{"status":"FULL","data_status":"FULL","session_date":"2026-11-20","market_regime":"RISK-OFF","symbols":{}}',
                encoding="utf-8",
            )
            statuses = {
                "technical_score_status.json": {"status": "FULL"},
                "long_fundamental_status.json": {"status": "FULL", "unknown": 0},
                "long_sw_status.json": {"status": "FULL", "unknown": 0},
                "short_borrow_status.json": {"status": "FULL", "unknown": 0},
                "candidate_risk_news_status.json": {
                    "status": "FULL", "unknown": 0, "history_pivot_unknown": 0,
                    "risk_unknown": 4, "news_unknown": 3, "review_required": 2,
                },
                "entry_risk_status.json": {"status": "FULL", "unknown": 0},
                "dsr_run_status.json": {},
            }
            import json
            for name, payload in statuses.items():
                (data / name).write_text(json.dumps(payload), encoding="utf-8")
            with patch.object(report, "DATA", data), patch.object(report, "ROOT", root):
                rendered, details = report.build_report()
            self.assertEqual(details["status"], "FULL")
            self.assertEqual(details["candidate_risk_unknown"], 4)
            self.assertEqual(details["candidate_news_unknown"], 3)
            self.assertTrue(any("News/event review" in item for item in details["non_blocking_components"]))
            self.assertIn("risk UNKNOWN", rendered)

    def test_unknown_fundamentals_remain_unapproved_regardless_of_sw_score(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            data = root / "data"
            data.mkdir()
            csv_files = {
                "technical_scores.csv": "ticker,score_status,long_score,close_completed,sma50,short_score,sma20,above_sma20_completed,above_sma50_completed\n",
                "ha_signals.csv": "ticker,ha_pivot_up,ha_pivot_down\n",
                "dsr_source_status.csv": "source,status,ticker_count,last_success_at,age_hours,detail\nManual,MANUAL,1,,,manual\n",
                "long_fundamentals.csv": "ticker,fundamental_status\nMCK,UNKNOWN\n",
                "long_sw_status.csv": "ticker,fundamental_status,sw_status,financial_health_score\nMCK,UNKNOWN,EXCLUDED,2\n",
                "short_borrow.csv": "ticker,status\n",
                "candidate_risk_news.csv": "ticker,candidate_type,risk_status,news_items\n",
                "entry_risk.csv": "ticker,candidate_type,entry_status,target_feasibility\n",
            }
            for name, content in csv_files.items():
                (data / name).write_text(content, encoding="utf-8")
            (data / "market_context.json").write_text(
                '{"status":"FULL","data_status":"FULL","session_date":"2026-11-20","market_regime":"RISK-OFF","symbols":{}}',
                encoding="utf-8",
            )
            statuses = {
                "technical_score_status.json": {"status": "FULL"},
                "long_fundamental_status.json": {"status": "PARTIAL", "unknown": 1, "errors": []},
                "long_sw_status.json": {"status": "FULL", "unknown": 0, "passed": 0, "excluded_sw": 1},
                "short_borrow_status.json": {"status": "PARTIAL", "unknown": 4},
                "candidate_risk_news_status.json": {"status": "FULL", "unknown": 0},
                "entry_risk_status.json": {"status": "FULL", "unknown": 0},
                "dsr_run_status.json": {},
            }
            import json
            for name, payload in statuses.items():
                (data / name).write_text(json.dumps(payload), encoding="utf-8")
            with patch.object(report, "DATA", data), patch.object(report, "ROOT", root):
                rendered, details = report.build_report()
            self.assertEqual(details["status"], "FULL")
            self.assertEqual(details["unresolved_fundamental_unknown"], ["MCK"])
            self.assertIn("Fundamenteel ONBEKEND (niet goedgekeurd): MCK", rendered)

    def test_unknown_fundamentals_are_nonblocking_when_sw_does_not_exclude(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            data = root / "data"
            data.mkdir()
            files = {
                "technical_scores.csv": "ticker,score_status,long_score,close_completed,sma50,short_score,sma20,above_sma20_completed,above_sma50_completed\n",
                "ha_signals.csv": "ticker,ha_pivot_up,ha_pivot_down\n",
                "dsr_source_status.csv": "source,status,ticker_count,last_success_at,age_hours,detail\nManual,MANUAL,1,,,manual\n",
                "long_fundamentals.csv": "ticker,fundamental_status\nMCK,UNKNOWN\n",
                "long_sw_status.csv": "ticker,fundamental_status,sw_status,financial_health_score\nMCK,UNKNOWN,ONBEKEND_FUNDAMENTALS,\n",
                "short_borrow.csv": "ticker,status\n",
                "candidate_risk_news.csv": "ticker,candidate_type,risk_status,news_items\n",
                "entry_risk.csv": "ticker,candidate_type,entry_status,target_feasibility\n",
            }
            for name, content in files.items():
                (data / name).write_text(content, encoding="utf-8")
            (data / "market_context.json").write_text(
                '{"status":"FULL","data_status":"FULL","session_date":"2026-11-20","market_regime":"RISK-OFF","symbols":{}}',
                encoding="utf-8",
            )
            statuses = {
                "technical_score_status.json": {"status": "FULL"},
                "long_fundamental_status.json": {"status": "PARTIAL", "unknown": 1},
                "long_sw_status.json": {"status": "PARTIAL", "unknown": 1},
                "short_borrow_status.json": {"status": "PARTIAL", "unknown": 4},
                "candidate_risk_news_status.json": {"status": "FULL", "unknown": 0},
                "entry_risk_status.json": {"status": "FULL", "unknown": 0},
                "dsr_run_status.json": {},
            }
            import json
            for name, payload in statuses.items():
                (data / name).write_text(json.dumps(payload), encoding="utf-8")
            with patch.object(report, "DATA", data), patch.object(report, "ROOT", root):
                _, details = report.build_report()
            self.assertEqual(details["status"], "FULL")
            self.assertEqual(details["unresolved_fundamental_unknown"], ["MCK"])
            self.assertFalse(details["pending_components"])
            self.assertTrue(any("Long fundamentals" in item for item in details["non_blocking_components"]))
            self.assertTrue(any("Simply Wall St" in item for item in details["non_blocking_components"]))


    def test_stale_fundamental_fallback_is_nonblocking_but_not_approved(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            data = root / "data"
            data.mkdir()
            files = {
                "technical_scores.csv": "ticker,score_status,long_score,close_completed,sma50,short_score,sma20,above_sma20_completed,above_sma50_completed\n",
                "ha_signals.csv": "ticker,ha_pivot_up,ha_pivot_down\n",
                "dsr_source_status.csv": "source,status,ticker_count,last_success_at,age_hours,detail\nManual,MANUAL,1,,,manual\n",
                "long_fundamentals.csv": "ticker,fundamental_status\nMCK,UNKNOWN\n",
                "long_sw_status.csv": "ticker,fundamental_status,sw_status,financial_health_score\nMCK,UNKNOWN,EXCLUDED,2\n",
                "short_borrow.csv": "ticker,status\n",
                "candidate_risk_news.csv": "ticker,candidate_type,risk_status,news_items\n",
                "entry_risk.csv": "ticker,candidate_type,entry_status,target_feasibility\n",
            }
            for name, content in files.items():
                (data / name).write_text(content, encoding="utf-8")
            (data / "market_context.json").write_text(
                '{"status":"FULL","data_status":"FULL","session_date":"2026-11-20","market_regime":"RISK-OFF","symbols":{}}',
                encoding="utf-8",
            )
            statuses = {
                "technical_score_status.json": {"status": "FULL"},
                "long_fundamental_status.json": {"status": "PARTIAL", "data_status": "STALE_FALLBACK", "unknown": 1},
                "long_sw_status.json": {"status": "PARTIAL", "data_status": "STALE_FALLBACK", "unknown": 0},
                "short_borrow_status.json": {"status": "PARTIAL", "unknown": 4},
                "candidate_risk_news_status.json": {"status": "FULL", "unknown": 0},
                "entry_risk_status.json": {"status": "FULL", "unknown": 0},
                "dsr_run_status.json": {},
            }
            import json
            for name, payload in statuses.items():
                (data / name).write_text(json.dumps(payload), encoding="utf-8")
            with patch.object(report, "DATA", data), patch.object(report, "ROOT", root):
                _, details = report.build_report()
            self.assertEqual(details["status"], "FULL")
            self.assertEqual(details["long_fundamental_data_status"], "STALE_FALLBACK")
            self.assertFalse(details["pending_components"])
            self.assertTrue(any("STALE_FALLBACK" in item for item in details["non_blocking_components"]))


    def test_pivot_and_breakout_status_are_reported_separately(self):
        cells = report.pivot_audit_cells({
            "consolidation_pivot": 95,
            "consolidation_pivot_date": "2026-11-10",
            "consolidation_pivot_status": "OK",
            "breakout_reference_status": "BREAKOUT_BEVESTIGD",
            "breakout_reference_date": "2026-11-20",
            "breakout_reference_close": 100,
            "breakout_reference_ha_close": 96,
            "breakout_reference_volume": 1200,
        })
        self.assertEqual(cells, [95, "2026-11-10", "OK", "BREAKOUT_BEVESTIGD",
                                 "2026-11-20", 100, 96, 1200])


    def test_entry_risk_unknown_still_blocks_full_report(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            data = root / "data"
            data.mkdir()
            files = {
                "technical_scores.csv": "ticker,score_status,long_score,close_completed,sma50,short_score,sma20,above_sma20_completed,above_sma50_completed\n",
                "ha_signals.csv": "ticker,ha_pivot_up,ha_pivot_down\n",
                "dsr_source_status.csv": "source,status,ticker_count,last_success_at,age_hours,detail\nManual,MANUAL,1,,,manual\n",
                "long_fundamentals.csv": "ticker,fundamental_status\n",
                "long_sw_status.csv": "ticker,fundamental_status,sw_status\n",
                "short_borrow.csv": "ticker,status\n",
                "candidate_risk_news.csv": "ticker,candidate_type,risk_status,news_items\n",
                "entry_risk.csv": "ticker,candidate_type,entry_status,target_feasibility\n",
            }
            for name, content in files.items():
                (data / name).write_text(content, encoding="utf-8")
            (data / "market_context.json").write_text(
                '{"status":"FULL","data_status":"FULL","session_date":"2026-11-20","market_regime":"RISK-OFF","symbols":{}}',
                encoding="utf-8",
            )
            statuses = {
                "technical_score_status.json": {"status": "FULL"},
                "long_fundamental_status.json": {"status": "PARTIAL", "data_status": "STALE_FALLBACK", "unknown": 10},
                "long_sw_status.json": {"status": "PARTIAL", "data_status": "STALE_FALLBACK", "unknown": 10},
                "short_borrow_status.json": {"status": "PARTIAL", "unknown": 4},
                "candidate_risk_news_status.json": {"status": "PARTIAL", "unknown": 5},
                "entry_risk_status.json": {"status": "PARTIAL", "unknown": 3},
                "dsr_run_status.json": {},
            }
            import json
            for name, payload in statuses.items():
                (data / name).write_text(json.dumps(payload), encoding="utf-8")
            with patch.object(report, "DATA", data), patch.object(report, "ROOT", root):
                _, details = report.build_report()
            self.assertEqual(details["status"], "PARTIAL")
            self.assertTrue(any("Entry, EMA8-stop, risico%" in item for item in details["pending_components"]))
            self.assertTrue(details["non_blocking_components"])


    def test_missing_history_for_pivot_validation_still_blocks_full(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            data = root / "data"
            data.mkdir()
            files = {
                "technical_scores.csv": "ticker,score_status,long_score,close_completed,sma50,short_score,sma20,above_sma20_completed,above_sma50_completed\n",
                "ha_signals.csv": "ticker,ha_pivot_up,ha_pivot_down\n",
                "dsr_source_status.csv": "source,status,ticker_count,last_success_at,age_hours,detail\nManual,MANUAL,1,,,manual\n",
                "long_fundamentals.csv": "ticker,fundamental_status\n",
                "long_sw_status.csv": "ticker,fundamental_status,sw_status\n",
                "short_borrow.csv": "ticker,status\n",
                "candidate_risk_news.csv": "ticker,candidate_type,risk_status,news_items\n",
                "entry_risk.csv": "ticker,candidate_type,entry_status,target_feasibility\n",
            }
            for name, content in files.items():
                (data / name).write_text(content, encoding="utf-8")
            (data / "market_context.json").write_text(
                '{"status":"FULL","data_status":"FULL","session_date":"2026-11-20","market_regime":"RISK-OFF","symbols":{}}',
                encoding="utf-8",
            )
            statuses = {
                "technical_score_status.json": {"status": "FULL"},
                "long_fundamental_status.json": {"status": "PARTIAL", "data_status": "STALE_FALLBACK", "unknown": 10},
                "long_sw_status.json": {"status": "PARTIAL", "data_status": "STALE_FALLBACK", "unknown": 10},
                "short_borrow_status.json": {"status": "PARTIAL", "unknown": 4},
                "candidate_risk_news_status.json": {"status": "PARTIAL", "unknown": 2, "review_required": 3},
                "entry_risk_status.json": {"status": "FULL", "unknown": 0},
                "dsr_run_status.json": {},
            }
            import json
            for name, payload in statuses.items():
                (data / name).write_text(json.dumps(payload), encoding="utf-8")
            with patch.object(report, "DATA", data), patch.object(report, "ROOT", root):
                _, details = report.build_report()
            self.assertEqual(details["status"], "PARTIAL")
            self.assertTrue(any("Historische koersdata voor HA-pivotvalidatie" in item
                                for item in details["pending_components"]))


class QualityScoreTests(unittest.TestCase):
    def test_core_and_coverage_scores_are_separate_and_unknown_is_not_pass(self):
        scores = report.calculate_quality_scores(
            {"status": "FULL", "data_status": "FULL"},
            {"status": "FULL", "total_tickers": 84, "scored": 84, "unknown": 0},
            [{"status": "CURRENT"} for _ in range(5)] + [{"status": "MANUAL"}],
            {"candidate_count": 36, "passed": 26, "failed": 8, "unknown": 2},
            {"long_candidates": 36, "passed": 6, "excluded_sw": 3, "unknown": 19},
            (
                [{"fundamental_status": "PASS", "sw_status": "PASS"} for _ in range(6)]
                + [{"fundamental_status": "PASS", "sw_status": "EXCLUDED"} for _ in range(3)]
                + [{"fundamental_status": "PASS", "sw_status": "ONBEKEND"} for _ in range(17)]
                + [{"fundamental_status": "FAIL", "sw_status": "NIET_BEOORDEELD_FUNDAMENTEEL_UITGESLOTEN"} for _ in range(8)]
                + [{"fundamental_status": "UNKNOWN", "sw_status": "ONBEKEND_FUNDAMENTALS"} for _ in range(2)]
            ),
            {"candidate_count": 19, "checked": 18, "unknown": 1},
            {"candidate_count": 25, "risk_unknown": 16, "news_unknown": 0},
        )
        self.assertEqual(scores["core_quality"]["score"], 100.0)
        self.assertEqual(scores["data_coverage"]["score"], 72.9)
        sw_component = next(item for item in scores["data_coverage"]["components"]
                            if item["name"] == "Long Simply Wall St")
        self.assertEqual(sw_component["coverage_pct"], 34.6)
        self.assertEqual(scores["core_quality"]["band"], "ZEER GOED BRUIKBAAR")
        self.assertEqual(scores["data_coverage"]["band"], "BEPERKT BRUIKBAAR")

    def test_core_score_is_reduced_by_source_failure_not_masked_by_coverage(self):
        scores = report.calculate_quality_scores(
            {"status": "FULL", "data_status": "FULL"},
            {"status": "FULL", "total_tickers": 10, "scored": 10, "unknown": 0},
            [{"status": "CURRENT"}] * 5 + [{"status": "FILE_ERROR"}],
            {"candidate_count": 0, "unknown": 0},
            {"long_candidates": 0, "unknown": 0},
            [],
            {"candidate_count": 0, "unknown": 0},
            {"candidate_count": 0, "risk_unknown": 0, "news_unknown": 0},
        )
        self.assertEqual(scores["core_quality"]["score"], 95.8)
        self.assertIsNone(scores["data_coverage"]["score"])

    def test_missing_risk_or_news_counts_are_treated_as_unknown(self):
        base_args = (
            {"status": "FULL", "data_status": "FULL"},
            {"status": "FULL", "total_tickers": 1, "scored": 1, "unknown": 0},
            [{"status": "CURRENT"}] * 6,
            {"candidate_count": 0, "unknown": 0},
            {"long_candidates": 0, "unknown": 0},
            [],
            {"candidate_count": 0, "unknown": 0},
        )

        scores = report.calculate_quality_scores(
            *base_args,
            {"candidate_count": 4, "risk_unknown": 0},
        )
        risk_component = next(
            item for item in scores["data_coverage"]["components"]
            if item["name"] == "Risico- en nieuwsdata"
        )
        self.assertEqual(risk_component["coverage_pct"], 50.0)

        scores = report.calculate_quality_scores(
            *base_args,
            {"candidate_count": 4},
        )
        risk_component = next(
            item for item in scores["data_coverage"]["components"]
            if item["name"] == "Risico- en nieuwsdata"
        )
        self.assertEqual(risk_component["coverage_pct"], 0.0)

    def test_missing_core_statuses_score_zero_and_candidate_groups_are_not_applicable(self):
        scores = report.calculate_quality_scores({}, {}, [], {}, {}, {}, {}, {})
        self.assertEqual(scores["core_quality"]["score"], 0.0)
        self.assertIsNone(scores["data_coverage"]["score"])
        self.assertEqual(scores["core_quality"]["band"], "ONVOLDOENDE BASIS")


if __name__ == "__main__":
    unittest.main()
