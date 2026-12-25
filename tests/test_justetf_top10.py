"""Tests for the justETF Top 100 one-month ranking parser."""
import unittest

from scripts.justetf_top10 import parse_universe, rank_top10


def sample_html(count=100):
    rows = ["<table><tr><th>Fund name</th><th>Fund size</th><th>TER</th><th>1 month</th><th>1 year</th></tr>"]
    for index in range(count):
        rows.append(
            f"<tr><td>ETF {index:03d}</td><td>{index + 10}</td>"
            f"<td>0.20%</td><td>+{index / 10:.2f}%</td><td>+10.00%</td></tr>"
        )
    rows.append("</table>")
    return "".join(rows)


class JustEtfParserTests(unittest.TestCase):
    def test_parses_100_unique_rows_and_monthly_return(self):
        rows = parse_universe(sample_html())
        self.assertEqual(len(rows), 100)
        self.assertEqual(rows[0]["fund_name"], "ETF 000")
        self.assertEqual(rows[-1]["return_1m_pct"], 9.9)
        self.assertEqual(rows[0]["ter_pct"], 0.2)

    def test_top10_is_sorted_by_monthly_return(self):
        top = rank_top10(parse_universe(sample_html()))
        self.assertEqual(len(top), 10)
        self.assertEqual(top[0]["fund_name"], "ETF 099")
        self.assertEqual(top[-1]["fund_name"], "ETF 090")

    def test_rejects_incomplete_universe(self):
        with self.assertRaisesRegex(ValueError, "Expected 100 unique ETF rows"):
            parse_universe(sample_html(99))

    def test_rejects_duplicate_fund_names(self):
        html = sample_html().replace("ETF 099", "ETF 000")
        with self.assertRaisesRegex(ValueError, "unique ETF rows"):
            parse_universe(html)


if __name__ == "__main__":
    unittest.main()
