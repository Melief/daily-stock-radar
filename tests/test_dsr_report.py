"""Tests for the DSR consolidated report."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from scripts import dsr_report as report


class DsrReportTests(unittest.TestCase):
    def test_long_priority_promotes_only_ha_up_and_inside_day_up_day(self):
        candidates = [
            {"ticker": "A"},
            {"ticker": "B"},
            {"ticker": "C"},
            {"ticker": "D"},
        ]
        ha = {
            "A": {"ha_day_type": "UP"},
            "B": {"ha_day_type": "UP"},
            "C": {"ha_day_type": "DOWN"},
            "D": {"ha_day_type": "UP"},
        }
        risk = {
            ("A", "LONG"): {"long_inside_day": "True", "long_up_day": "True"},
            ("B", "LONG"): {"long_inside_day": "False", "long_up_day": "True"},
            ("C", "LONG"): {"long_inside_day": "True", "long_up_day": "True"},
            ("D", "LONG"): {"long_inside_day": "True", "long_up_day": "True"},
        }
        ordered = report.prioritize_long_candidates(candidates, ha, risk)
        self.assertEqual([row["ticker"] for row in ordered], ["A", "D", "B", "C"])
        # Stable ordering: candidates inside each priority group retain their prior order.
        self.assertEqual(
            [row["ticker"] for row in report.prioritize_long_candidates(
                [candidates[1], candidates[0], candidates[3], candidates[2]], ha, risk
            )],
            ["A", "D", "B", "C"],
        )

    def test_long_requires_ordinary_ohlc_not_ha_direction(self):
        tickers = ("PASS", "NO_ATH", "DOWN_DAY", "NO_OPEN_LOW", "BELOW_SMA",
                   "LOW_SCORE", "FUND_FAIL", "HA_DOWN", "HA_UNKNOWN")
        fundamentals = [{"ticker": t, "fundamental_status": "PASS"} for t in tickers]
        fundamentals[6]["fundamental_status"] = "FAIL"
        technical = [{"ticker": t, "score_status": "OK", "long_score": "4",
            "above_sma20_completed": "True", "above_sma50_completed": "True"} for t in tickers]
        technical[4]["above_sma20_completed"] = "False"
        technical[5]["long_score"] = "2"
        risk = [{"ticker": t, "candidate_type": "LONG", "long_up_day": "True",
            "long_open_equals_low": "True"} for t in tickers]
        risk[2]["long_up_day"] = "False"
        risk[3]["long_open_equals_low"] = "False"
        # HA direction is deliberately irrelevant to the ordinary-candle Long selection.
        selected = report.select_long_candidates(fundamentals, technical, risk)
        self.assertEqual(
            [row["ticker"] for row in selected],
            ["PASS", "NO_ATH", "HA_DOWN", "HA_UNKNOWN"],
        )

    def test_long_candidate_reason_matches_existing_entry_gates(self):
        base_fundamental = {"fundamental_status": "PASS"}
        passing_risk = {"long_up_day": "True", "long_open_equals_low": "True"}
        self.assertEqual(
            report.long_candidate_reason(base_fundamental, passing_risk,
                {"entry_eligibility": "ENTRYWAARDIG"}, True),
            ("VOLLEDIG GEKWALIFICEERD", True),
        )
        self.assertEqual(
            report.long_candidate_reason(base_fundamental, passing_risk,
                {"entry_eligibility": "ENTRYWAARDIG"}, False),
            ("Niet door bestaande Long-selectie", False),
        )
        self.assertEqual(
            report.long_candidate_reason(base_fundamental,
                {"long_up_day": "False", "long_open_equals_low": "True"}, {}, False),
            ("Geen Up Day", False),
        )
        self.assertEqual(
            report.long_candidate_reason(base_fundamental,
                {"long_up_day": "True", "long_open_equals_low": "False"}, {}, False),
            ("Open ≠ Low", False),
        )
        self.assertEqual(
            report.long_candidate_reason(base_fundamental, passing_risk,
                {"entry_eligibility": "WATCHLIST_EMA8"}, True),
            ("Koers niet boven EMA8 en/of EMA21", False),
        )
        self.assertEqual(
            report.long_candidate_reason({"fundamental_status": "FAIL"}, passing_risk, {}, False),
            ("Fundamenteel FAIL", False),
        )
        self.assertEqual(
            report.long_candidate_reason({"fundamental_status": "UNKNOWN"}, passing_risk, {}, False),
            ("Fundamenteel UNKNOWN", False),
        )

    def test_inside_day_report_shows_only_ja_ja_and_includes_industry(self):
        technical = [
            {"ticker": "AAA", "industry": "Software - Infrastructure"},
            {"ticker": "BBB", "industry": "Semiconductors"},
            {"ticker": "CCC", "industry": ""},
        ]
        signals = [
            {"ticker": "AAA", "inside_day": "True", "up_day": "True", "session_date": "2026-12-24"},
            {"ticker": "BBB", "inside_day": "False", "up_day": "True", "session_date": "2026-12-24"},
            {"ticker": "CCC", "inside_day": "True", "up_day": "False", "session_date": "2026-12-24"},
        ]
        self.assertEqual(
            report.inside_day_report_rows(technical, signals),
            [["AAA", "Software - Infrastructure", "2026-12-24", "JA", "JA"]],
        )

    def test_justetf_top10_industry_star_requires_exact_thematic_match(self):
        etfs = [
            {"fund_name": "Global X Cybersecurity UCITS ETF"},
            {"fund_name": "Global X AI Semiconductor & Quantum UCITS ETF"},
            {"fund_name": "State Street SPDR S&P Europe Defense Vision UCITS ETF"},
            {"fund_name": "Invesco EURO STOXX Optimised Banks UCITS ETF"},
            {"fund_name": "Amundi Core MSCI World UCITS ETF"},
        ]
        self.assertTrue(report.justetf_industry_match("Cybersecurity", etfs))
        self.assertTrue(report.justetf_industry_match("Semiconductors", etfs))
        self.assertTrue(report.justetf_industry_match("Aerospace & Defense", etfs))
        self.assertTrue(report.justetf_industry_match("Banks - Regional", etfs))
        self.assertTrue(report.justetf_industry_match("Banks - Diversified", etfs))
        self.assertFalse(report.justetf_industry_match("Software - Infrastructure", etfs))
        self.assertFalse(report.justetf_industry_match("Internet Content & Information", etfs))
        self.assertFalse(report.justetf_industry_match("Semiconductors", [
            {"fund_name": "Amundi Core MSCI World UCITS ETF"}
        ]))

    def test_ticker_label_adds_star_only_for_matching_top10_industry(self):
        etfs = [{"fund_name": "Global X AI Semiconductor & Quantum UCITS ETF"}]
        self.assertEqual(report.ticker_label("nvda", "Semiconductors", etfs), "NVDA ⭐")
        self.assertEqual(report.ticker_label("MSFT", "Software - Infrastructure", etfs), "MSFT")
        self.assertEqual(report.ticker_label("NVDA", "Semiconductors", []), "NVDA")

    def test_news_review_includes_industry_from_technical_scores(self):
        rows = [{
            "ticker": "AAA",
            "candidate_type": "LONG",
            "risk_status": "REVIEW",
            "news_items": '[{"title":"Test headline","url":"https://example.com","source":"Example","published_at":"2026-12-24","event_flags":["EARNINGS"]}]',
        }]
        rendered = report.news_review_lines(
            rows, {"AAA": {"industry": "Software - Infrastructure"}}
        )
        self.assertEqual(len(rendered), 1)
        self.assertIn("AAA — Software - Infrastructure (LONG)", rendered[0])
        self.assertIn("Test headline", rendered[0])

    def test_inside_day_up_day_is_display_only_and_unknown_is_explicit(self):
        self.assertEqual(report.inside_day_up_day_label({"long_inside_day": "True", "long_up_day": "True"}), "JA")
        self.assertEqual(report.inside_day_up_day_label({"long_inside_day": "False", "long_up_day": "True"}), "NEE")
        self.assertEqual(report.inside_day_up_day_label({"long_inside_day": "", "long_up_day": "True"}), "ONBEKEND")
        selected = report.select_long_candidates(
            [{"ticker": "AAA", "fundamental_status": "PASS"}],
            [{"ticker": "AAA", "score_status": "OK", "long_score": "4", "above_sma20_completed": "True", "above_sma50_completed": "True"}],
            [{"ticker": "AAA", "candidate_type": "LONG", "long_up_day": "True", "long_open_equals_low": "True", "long_inside_day": "False"}],
        )
        self.assertEqual([row["ticker"] for row in selected], ["AAA"])

    def test_short_requires_technical_score_sma_alignment_and_ha_down(self):
        rows = [
            {"ticker": "AAA", "score_status": "OK", "short_score": "4", "sma20": "90", "sma50": "100", "ha_day_type": "DOWN"},
            {"ticker": "HA_UP", "score_status": "OK", "short_score": "5", "sma20": "90", "sma50": "100", "ha_day_type": "UP"},
            {"ticker": "HA_UNKNOWN", "score_status": "OK", "short_score": "5", "sma20": "90", "sma50": "100", "ha_day_type": ""},
            {"ticker": "BBB", "score_status": "OK", "short_score": "4", "sma20": "110", "sma50": "100", "ha_day_type": "DOWN"},
            {"ticker": "CCC", "score_status": "OK", "short_score": "2", "sma20": "90", "sma50": "100", "ha_day_type": "DOWN"},
            {"ticker": "DDD", "score_status": "ONBEKEND", "short_score": "5", "sma20": "90", "sma50": "100", "ha_day_type": "DOWN"},
        ]
        self.assertEqual([r["ticker"] for r in report.select_short_candidates(rows)], ["AAA"])

    def test_52_week_and_ath_proximity_thresholds(self):
        self.assertTrue(report.proximity_bar(4, "52w").startswith("🟠 96.0%"))
        self.assertTrue(report.proximity_bar(-2, "52w").startswith("🟢 102.0%"))
        self.assertTrue(report.proximity_bar(12, "ath").startswith("🟠 88.0%"))
        self.assertTrue(report.proximity_bar(20, "ath").startswith("🔴 80.0%"))

    def test_ha_long_requires_pivot_and_ema8_above_ema21_on_signal_day(self):
        rows = [
            {"ticker": "PASS", "ha_pivot_up": "True", "ema8_above_ema21_signal": "True",
             "ha_pivot_down": "False"},
            {"ticker": "EQUAL", "ha_pivot_up": "True", "ema8_above_ema21_signal": "False",
             "ha_pivot_down": "False"},
            {"ticker": "BELOW", "ha_pivot_up": "True", "ema8_above_ema21_signal": "False",
             "ha_pivot_down": "False"},
            {"ticker": "UNKNOWN", "ha_pivot_up": "True", "ema8_above_ema21_signal": "",
             "ha_pivot_down": "False"},
            {"ticker": "NO_PIVOT", "ha_pivot_up": "False", "ema8_above_ema21_signal": "True",
             "ha_pivot_down": "False"},
            {"ticker": "SHORT", "ha_pivot_up": "False", "ema8_above_ema21_signal": "False",
             "ha_pivot_down": "True"},
        ]
        self.assertEqual([r["ticker"] for r in report.select_ha_long_signals(rows)], ["PASS"])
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

    def test_report_never_claims_full_when_market_regime_is_unknown(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "data").mkdir()
            files = {
                "technical_scores.csv": "ticker,score_status,long_score,close_completed,sma50,short_score,sma20\n",
                "ha_signals.csv": "ticker,ha_strong_signal,ha_strong_down_signal,above_sma20,above_sma50\n",
                "dsr_source_status.csv": "source,status,ticker_count,last_success_at,age_hours,detail\n",
                "long_fundamentals.csv": "ticker,fundamental_status\n",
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
                "short_borrow_status.json": {"status": "PARTIAL", "unknown": 4},
                "candidate_risk_news_status.json": {"status": "FULL", "unknown": 0, "review_required": 3},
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
                "short_borrow_status.json": {"status": "FULL", "unknown": 0},
                "candidate_risk_news_status.json": {
                    "status": "FULL", "unknown": 0,
                    "risk_unknown": 4, "news_unknown": 3, "review_required": 2,
                },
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



    def test_thematic_overlap_uses_current_dsr_tickers_and_top10_themes(self):
        technical = [
            {"ticker": ticker} for ticker in
            ["FTNT", "QLYS", "ANET", "CSCO", "AM", "PBA", "NUE", "MSFT"]
        ]
        etfs = [
            {"fund_name": "Global X Cybersecurity UCITS ETF"},
            {"fund_name": "Global X AI Semiconductor & Quantum UCITS ETF"},
            {"fund_name": "iShares Diversified Commodity Swap UCITS ETF"},
        ]
        self.assertEqual(
            report.thematic_overlap_rows(technical, etfs),
            [
                ["Cybersecurity", "FTNT, QLYS"],
                ["AI-infrastructuur", "ANET, CSCO"],
                ["Commodities", "AM, NUE, PBA"],
            ],
        )

    def test_thematic_overlap_omits_tickers_not_in_current_dsr_or_themes_not_in_top10(self):
        technical = [{"ticker": "FTNT"}, {"ticker": "ANET"}, {"ticker": "AM"}]
        etfs = [{"fund_name": "Global X Cybersecurity UCITS ETF"}]
        self.assertEqual(
            report.thematic_overlap_rows(technical, etfs),
            [["Cybersecurity", "FTNT"]],
        )



class QualityScoreTests(unittest.TestCase):
    def test_technical_coverage_90_percent_is_acceptable_but_below_is_not(self):
        self.assertTrue(report._technical_coverage_acceptable({
            "status": "PARTIAL", "total_tickers": 30, "scored": 27, "unknown": 3,
        }))
        self.assertFalse(report._technical_coverage_acceptable({
            "status": "PARTIAL", "total_tickers": 30, "scored": 26, "unknown": 4,
        }))
        self.assertFalse(report._technical_coverage_acceptable({
            "status": "PARTIAL", "total_tickers": 0, "unknown": 0,
        }))

    def test_core_and_coverage_scores_are_separate_and_unknown_is_not_pass(self):
        scores = report.calculate_quality_scores(
            {"status": "FULL", "data_status": "FULL"},
            {"status": "FULL", "total_tickers": 84, "scored": 84, "unknown": 0},
            [{"status": "CURRENT"} for _ in range(5)] + [{"status": "MANUAL"}],
            {"candidate_count": 36, "passed": 26, "failed": 8, "unknown": 2},
            {"candidate_count": 19, "checked": 18, "unknown": 1},
            {"candidate_count": 25, "risk_unknown": 16, "news_unknown": 0},
        )
        self.assertEqual(scores["core_quality"]["score"], 100.0)
        self.assertEqual(scores["data_coverage"]["score"], 85.7)
        self.assertEqual(scores["core_quality"]["band"], "ZEER GOED BRUIKBAAR")
        self.assertEqual(scores["data_coverage"]["band"], "GOED BRUIKBAAR")

    def test_partial_technical_scores_keep_proportional_quality_coverage(self):
        scores = report.calculate_quality_scores(
            {"status": "FULL", "data_status": "FULL"},
            {"status": "PARTIAL", "total_tickers": 30, "scored": 28, "unknown": 2},
            [{"status": "CURRENT"}] * 5 + [{"status": "ON_HOLD"}],
            {"candidate_count": 0, "unknown": 0},
            {"candidate_count": 0, "unknown": 0},
            {"candidate_count": 0, "risk_unknown": 0, "news_unknown": 0},
        )
        technical = next(
            item for item in scores["core_quality"]["components"]
            if item["name"] == "Technische analyse"
        )
        self.assertEqual(technical["coverage_pct"], 93.3)
        self.assertEqual(scores["core_quality"]["score"], 93.0)

    def test_core_score_is_reduced_by_source_failure_not_masked_by_coverage(self):
        scores = report.calculate_quality_scores(
            {"status": "FULL", "data_status": "FULL"},
            {"status": "FULL", "total_tickers": 10, "scored": 10, "unknown": 0},
            [{"status": "CURRENT"}] * 5 + [{"status": "FILE_ERROR"}],
            {"candidate_count": 0, "unknown": 0},
            {"candidate_count": 0, "checked": 0, "unknown": 0},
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
            {"candidate_count": 0, "checked": 0, "unknown": 0},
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
        scores = report.calculate_quality_scores({}, {}, [], {}, {}, {})
        self.assertEqual(scores["core_quality"]["score"], 0.0)
        self.assertIsNone(scores["data_coverage"]["score"])
        self.assertEqual(scores["core_quality"]["band"], "ONVOLDOENDE BASIS")


if __name__ == "__main__":
    unittest.main()
