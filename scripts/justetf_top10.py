#!/usr/bin/env python3
"""Fetch the justETF Top 100 universe and rank it by one-month return."""
from __future__ import annotations

import csv
import json
import sys
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CSV_OUTPUT = DATA / "justetf_top10_1m.csv"
STATUS_OUTPUT = DATA / "justetf_top10_1m_status.json"
SOURCE_URL = "https://www.justetf.com/en/market-overview/top-100-etfs"
EXPECTED_UNIVERSE = 100


class TableParser(HTMLParser):
    """Collect text cells from HTML table rows, including linked fund names."""

    def __init__(self):
        super().__init__()
        self.rows = []
        self._row = None
        self._cell = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._row = []
        elif tag in {"td", "th"} and self._row is not None:
            self._cell = []

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag):
        if tag in {"td", "th"} and self._cell is not None:
            self._row.append(" ".join(" ".join(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if self._row:
                self.rows.append(self._row)
            self._row = None
            self._cell = None


def number(value: str, percent: bool = False) -> float:
    cleaned = value.strip().replace("%", "").replace("€", "").replace(" ", "")
    # justETF displays fund sizes with comma thousands separators, while percentages use decimals.
    if not percent:
        cleaned = cleaned.replace(",", "")
    if cleaned in {"", "-", "–", "—"}:
        raise ValueError(f"Missing numeric value: {value!r}")
    return float(cleaned)


def parse_universe(html: str) -> list[dict]:
    parser = TableParser()
    parser.feed(html)
    parsed = []
    for cells in parser.rows:
        if len(cells) < 5:
            continue
        name = cells[0].strip()
        # The table has name, size, TER, 1-month and 1-year columns.
        if not name or name.lower() in {"fund name"}:
            continue
        try:
            row = {
                "fund_name": name,
                "fund_size_m_eur": number(cells[1]),
                "ter_pct": number(cells[2], percent=True),
                "return_1m_pct": number(cells[3], percent=True),
                "return_1y_pct": number(cells[4], percent=True),
            }
        except ValueError:
            continue
        parsed.append(row)

    unique = {row["fund_name"] for row in parsed}
    if len(parsed) != EXPECTED_UNIVERSE or len(unique) != EXPECTED_UNIVERSE:
        raise ValueError(
            f"Expected {EXPECTED_UNIVERSE} unique ETF rows, found {len(parsed)} "
            f"rows and {len(unique)} unique names."
        )
    return parsed


def rank_top10(universe: list[dict]) -> list[dict]:
    """Rank the supplied Top 100 universe by one-month return, highest first."""
    return sorted(universe, key=lambda row: row["return_1m_pct"], reverse=True)[:10]


def fetch_html() -> str:
    request = Request(
        SOURCE_URL,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; DailyStockRadar/1.0; +https://github.com/Melief/daily-stock-radar)",
            "Accept": "text/html,application/xhtml+xml",
        },
    )
    with urlopen(request, timeout=30) as response:
        if response.status != 200:
            raise RuntimeError(f"justETF returned HTTP {response.status}")
        return response.read().decode("utf-8", errors="replace")


def write_status(status: str, detail: str, source_count: int = 0):
    payload = {
        "status": status,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_url": SOURCE_URL,
        "universe": "justETF Top 100 ETFs ranked by 1-year return",
        "ranking": "Top 10 of that same universe, sorted by 1-month return descending",
        "source_count": source_count,
        "detail": detail,
    }
    STATUS_OUTPUT.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    DATA.mkdir(parents=True, exist_ok=True)
    try:
        universe = parse_universe(fetch_html())
        top10 = rank_top10(universe)
        temporary = CSV_OUTPUT.with_suffix(".csv.tmp")
        with temporary.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=[
                    "rank", "fund_name", "fund_size_m_eur", "ter_pct",
                    "return_1m_pct", "return_1y_pct",
                ],
            )
            writer.writeheader()
            for rank, row in enumerate(top10, start=1):
                writer.writerow({"rank": rank, **row})
        temporary.replace(CSV_OUTPUT)
        write_status("OK", "Successfully parsed and ranked 100 unique ETFs.", len(universe))
        print(f"justETF Top 10 updated from {len(universe)} ETFs.")
        return 0
    except Exception as exc:
        write_status("ERROR", f"{type(exc).__name__}: {exc}")
        print(f"justETF update failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
