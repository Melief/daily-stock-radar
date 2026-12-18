"""Tests for the DSR Long fundamental checks."""
import tempfile
import unittest
import pandas as pd
from pathlib import Path

from scripts import long_fundamental_screen as lf


class LongFundamentalTests(unittest.TestCase):

    def test_annual_eps_growth_uses_latest_two_reported_years(self):
        class FakeTicker:
            income_stmt = pd.DataFrame(
                [[2.42, 2.26, 1.90]],
                index=["Diluted EPS"],
                columns=pd.to_datetime(["2025-12-31", "2024-12-31", "2023-12-31"]),
            )
        result = lf.annual_eps_metrics(FakeTicker())
        self.assertEqual(result["diluted_eps_latest"], 2.42)
        self.assertEqual(result["diluted_eps_previous"], 2.26)
        self.assertAlmostEqual(result["eps_growth_pct"], 7.079646, places=4)
        self.assertEqual(result["eps_growth_status"], "CURRENT")

    def test_annual_eps_missing_data_remains_unknown(self):
        class FakeTicker:
            income_stmt = pd.DataFrame()
        result = lf.annual_eps_metrics(FakeTicker())
        self.assertIsNone(result["eps_growth_pct"])
        self.assertEqual(result["eps_growth_status"], "UNKNOWN")

    def test_nonpositive_prior_eps_does_not_create_growth_percentage(self):
        class FakeTicker:
            income_stmt = pd.DataFrame(
                [[1.0, -0.5]],
                index=["Diluted EPS"],
                columns=pd.to_datetime(["2025-12-31", "2024-12-31"]),
            )
        result = lf.annual_eps_metrics(FakeTicker())
        self.assertIsNone(result["eps_growth_pct"])
        self.assertEqual(result["eps_growth_status"], "UNKNOWN")

    def passing_info(self):
        return {
            "marketCap": 3_000_000_000,
            "averageVolume": 800_000,
            "operatingMargins": 0.15,
            "returnOnEquity": 0.12,
            "revenueGrowth": 0.08,
            "debtToEquity": 50.0,
        }

    def test_all_fundamental_checks_pass(self):
        result = lf.evaluate_fundamentals(self.passing_info(), "Technology", "Software")
        self.assertEqual(result["fundamental_status"], "PASS")
        self.assertEqual(result["debt_to_equity_ratio"], 0.5)

    def test_missing_value_is_unknown_not_pass(self):
        info = self.passing_info()
        info.pop("returnOnEquity")
        result = lf.evaluate_fundamentals(info, "Technology", "Software")
        self.assertEqual(result["checks"]["roe"], "UNKNOWN")
        self.assertEqual(result["fundamental_status"], "UNKNOWN")

    def test_confirmed_failure_excludes_candidate(self):
        info = self.passing_info()
        info["marketCap"] = 1_000_000_000
        result = lf.evaluate_fundamentals(info, "Technology", "Software")
        self.assertEqual(result["checks"]["market_cap"], "FAIL")
        self.assertEqual(result["fundamental_status"], "FAIL")

    def test_debt_equity_is_not_applied_to_financial_sector(self):
        info = self.passing_info()
        info["debtToEquity"] = 450.0
        result = lf.evaluate_fundamentals(info, "Financial Services", "Insurance")
        self.assertEqual(result["checks"]["debt_to_equity"], "NVT")
        self.assertEqual(result["fundamental_status"], "PASS")

    def test_biotech_is_flagged_for_review_not_automatically_excluded(self):
        result = lf.evaluate_fundamentals(self.passing_info(), "Healthcare", "Biotechnology")
        self.assertEqual(result["biotech_clinical_risk_review"], "REVIEW")
        drug_maker = lf.evaluate_fundamentals(self.passing_info(), "Healthcare", "Drug Manufacturers - Specialty & Generic")
        self.assertEqual(drug_maker["biotech_clinical_risk_review"], "REVIEW")
        self.assertEqual(result["fundamental_status"], "PASS")

    def test_candidate_requires_close_above_sma20_and_sma50_without_sma_alignment(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "scores.csv"
            path.write_text(
                "ticker,score_status,long_score,close_completed,sma50,above_sma20_completed,above_sma50_completed,sources,sector,industry,score_date\n"
                "AAA,OK,4,110,100,True,True,FV,Technology,Software,2026-11-20\n"
                "BBB,OK,4,110,100,False,True,FV,Technology,Software,2026-11-20\n"
                "CCC,OK,4,110,100,True,False,FV,Technology,Software,2026-11-20\n"
                "DDD,OK,4,110,100,,True,FV,Technology,Software,2026-11-20\n",
                encoding="utf-8",
            )
            self.assertEqual(lf.load_candidates(path)["ticker"].tolist(), ["AAA"])

    def test_candidate_requires_technical_score_and_close_above_sma50(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "scores.csv"
            path.write_text(
                "ticker,score_status,long_score,close_completed,sma50,above_sma20_completed,above_sma50_completed,sources,sector,industry,score_date\n"
                "AAA,OK,4,110,100,True,True,FV,Technology,Software,2026-11-20\n"
                "BBB,OK,4,90,100,False,False,VYUS,Technology,Software,2026-11-20\n"
                "CCC,ONBEKEND,5,110,100,True,True,VYUS,Technology,Software,2026-11-20\n"
                "DDD,OK,2,110,100,True,True,VYUS,Technology,Software,2026-11-20\n",
                encoding="utf-8",
            )
            self.assertEqual(lf.load_candidates(path)["ticker"].tolist(), ["AAA"])


if __name__ == "__main__":
    unittest.main()
