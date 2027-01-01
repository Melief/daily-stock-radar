"""Tests for the justETF Top 100 ISIN deduplication and 1M selection."""
import unittest

from scripts.justetf_top10 import parse_universe, rank_top10


def sample_html(count=100):
    rows = ["<table><tr><th>Fund name</th><th>Fund size</th><th>TER</th><th>1 month</th><th>1 year</th></tr>"]
    for index in range(count):
        isin = f"IE00TEST{index:04d}"
        rows.append(
            f'<tr><td><a href="/en/etf-profile.html?isin={isin}">ETF {index:03d}</a></td>'
            f"<td>{index + 10}</td><td>0.20%</td>"
            f"<td>+{index / 10:.2f}%</td><td>+10.00%</td></tr>"
        )
    rows.append("</table>")
    return "".join(rows)


class JustEtfParserTests(unittest.TestCase):
    def test_parses_100_rows_with_isin_and_original_justetf_rank(self):
        rows = parse_universe(sample_html())
        self.assertEqual(len(rows), 100)
        self.assertEqual(rows[0]["fund_name"], "ETF 000")
        self.assertEqual(rows[0]["justetf_rank"], 1)
        self.assertEqual(rows[-1]["justetf_rank"], 100)
        self.assertEqual(rows[0]["isin"], "IE00TEST0000")
        self.assertEqual(rows[-1]["return_1m_pct"], 9.9)
        self.assertEqual(rows[0]["ter_pct"], 0.2)

    def test_selects_and_displays_top_10_by_1m_descending_with_new_ranks(self):
        top = rank_top10(parse_universe(sample_html()))
        self.assertEqual(len(top), 10)
        self.assertEqual([row["rank"] for row in top], list(range(1, 11)))
        self.assertEqual([row["justetf_rank"] for row in top], list(range(100, 90, -1)))
        self.assertEqual([row["return_1m_pct"] for row in top], sorted([row["return_1m_pct"] for row in top], reverse=True))
        self.assertEqual(top[0]["fund_name"], "ETF 099")
        self.assertEqual(top[-1]["fund_name"], "ETF 090")

    def test_deduplicates_same_isin_before_selecting_top_10(self):
        html = sample_html().replace("IE00TEST0099", "IE00TEST0000")
        rows = parse_universe(html)
        top = rank_top10(rows)
        self.assertEqual(len(top), 10)
        self.assertEqual(len({row["isin"] for row in top}), 10)
        self.assertEqual([row["rank"] for row in top], list(range(1, 11)))
        self.assertEqual([row["justetf_rank"] for row in top], list(range(99, 89, -1)))

    def test_rejects_incomplete_universe(self):
        with self.assertRaisesRegex(ValueError, "Expected 100 ETF rows"):
            parse_universe(sample_html(99))

    def test_rejects_missing_isin(self):
        html = sample_html().replace('href="/en/etf-profile.html?isin=IE00TEST0000"', 'href="/en/etf-profile.html"')
        with self.assertRaisesRegex(ValueError, "Missing ISIN"):
            parse_universe(html)


if __name__ == "__main__":
    unittest.main()
