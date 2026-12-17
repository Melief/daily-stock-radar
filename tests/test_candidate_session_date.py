"""Tests for candidate session-date alignment."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import candidate_risk_news as rn


class CandidateSessionDateTests(unittest.TestCase):
    def test_long_candidate_uses_fundamental_session_date(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            technical = root / "technical.csv"
            fundamentals = root / "long_fundamentals.csv"
            borrow = root / "borrow.csv"
            technical.write_text(
                "ticker,score_status,short_score,sma20,sma50,score_date,sector,industry\n"
                "AAA,OK,1,110,100,2026-11-20,Technology,Software\n",
                encoding="utf-8",
            )
            fundamentals.write_text(
                "ticker,sector,industry,technical_score,score_date,fundamental_status\\n"
                "AAA,Technology,Software,4,2026-11-20,PASS\\n",
                encoding="utf-8",
            )
            borrow.write_text("ticker,status,available_shares,fee_rate_pct\n", encoding="utf-8")
            with patch.object(rn, "TECHNICAL", technical), patch.object(rn, "FUNDAMENTALS", fundamentals), \
                 patch.object(rn, "BORROW", borrow):
                candidates = rn.load_candidates()
        self.assertEqual(len(candidates), 1)
        self.assertEqual(candidates[0]["candidate_type"], "LONG")
        self.assertEqual(candidates[0]["score_date"], "2026-11-20")


if __name__ == "__main__":
    unittest.main()
