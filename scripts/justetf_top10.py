#!/usr/bin/env python3
"""Fetch the justETF Top 100 universe, deduplicate by ISIN and rank by 1M return."""
from __future__ import annotations

import csv
import json
import re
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
    """Collect table cell text and the ETF profile link used to identify its ISIN."""

    def __init__(self):
        super().__init__()
        self.rows = []
        self.row_links = []
        self._row = None
        self._row_links = None
        self._cell = None
        self._cell_links = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._row = []
            self._row_links = []
        elif tag in {"td", "th"} and self._row is not None:
            self._cell = []
            self._cell_links = []
        elif tag == "a" and self._cell is not None:
            href = dict(attrs).get("href")
            if href:
                self._cell_links.append(href)

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag):
        if tag in {"td", "th"} and self._cell is not None:
            self._row.append(" ".join(" ".join(self._cell).split()))
            self._row_links.append(self._cell_links or [])
            self._cell = None
            self._cell_links = None
        elif tag == "tr" and self._row is not None:
            if self._row:
                self.rows.append(self._row)
                self.row_links.append(self._row_links or [])
            self._row = None
            self._row_links = None
            self._cell = None
            self._cell_links = None


def number(value: str, percent: bool = False) -> float:
    cleaned = value.strip().replace("%", "").replace("€", "").replace(" ", "")
    # justETF displays fund sizes with comma thousands separators, while percentages use decimals.
    if not percent:
        cleaned = cleaned.replace(",", "")
    if cleaned in {"", "-", "–", "—"}:
        raise ValueError(f"Missing numeric value: {value!r}")
    return float(cleaned)


def isin_from_href(href: str) -> str | None:
    match = re.search(r"(?:[?&]isin=)([A-Z0-9]{12})(?:&|$)", href, re.IGNORECASE)
    return match.group(1).upper() if match else None


def parse_universe(html: str) -> list[dict]:
    parser = TableParser()
    parser.feed(html)
    parsed = []
    for row_index, cells in enumerate(parser.rows):
        if len(cells) < 5:
            continue
        name = cells[0].strip()
        # The table has name, size, TER, 1-month and 1-year columns.
        if not name or name.lower() in {"fund name"}:
            continue
        links = parser.row_links[row_index] if row_index < len(parser.row_links) else []
        isin = None
        for href in (links[0] if links else []):
            isin = isin_from_href(href)
            if isin:
                break
        if not isin:
            raise ValueError(f"Missing ISIN in justETF Top 100 row: {name}")
        try:
            row = {
                "justetf_rank": len(parsed) + 1,
                "isin": isin,
                "fund_name": name,
                "fund_size_m_eur": number(cells[1]),
                "ter_pct": number(cells[2], percent=True),
                "return_1m_pct": number(cells[3], percent=True),
                "return_1y_pct": number(cells[4], percent=True),
            }
        except ValueError:
            continue
        parsed.append(row)

    if len(parsed) != EXPECTED_UNIVERSE:
        raise ValueError(
            f"Expected {EXPECTED_UNIVERSE} ETF rows, found {len(parsed)}."
        )
    return parsed


def rank_top10(universe: list[dict]) -> list[dict]:
    """Select and rank the ten strongest unique ISINs by 1M return."""
    unique_by_isin = {}
    for row in sorted(universe, key=lambda item: item["justetf_rank"]):
        isin = str(row.get("isin", "")).strip().upper()
        if not isin:
            raise ValueError(f"Missing ISIN for ETF: {row.get('fund_name', 'ONBEKEND')}")
        unique_by_isin.setdefault(isin, row)

    if len(unique_by_isin) < 10:
        raise ValueError(f"Only {len(unique_by_isin)} unique ISINs found; at least 10 required.")

    selected = sorted(
        unique_by_isin.values(),
        key=lambda row: (-row["return_1m_pct"], row["justetf_rank"]),
    )[:10]
    return [{"rank": rank, **row} for rank, row in enumerate(selected, start=1)]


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


def write_status(status: str, detail: str, source_count: int = 0, unique_count: int = 0):
    payload = {
        "status": status,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_url": SOURCE_URL,
        "universe": "justETF Top 100 ETFs ranked by 1-year return",
        "selection": "Top 10 unique ISINs by 1-month return; displayed by 1-month return descending with ranks 1-10",
        "source_count": source_count,
        "unique_count": unique_count,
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
        unique_count = len({row["isin"] for row in universe})
        top10 = rank_top10(universe)
        temporary = CSV_OUTPUT.with_suffix(".csv.tmp")
        with temporary.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=[
                    "rank", "justetf_rank", "isin", "fund_name", "fund_size_m_eur", "ter_pct",
                    "return_1m_pct", "return_1y_pct",
                ],
            )
            writer.writeheader()
            writer.writerows(top10)
        temporary.replace(CSV_OUTPUT)
        write_status(
            "OK",
            f"Parsed {len(universe)} ETF rows; deduplicated to {unique_count} unique ISINs; selected 10 by 1M return.",
            len(universe),
            unique_count,
        )
        print(f"justETF Top 10 updated from {len(universe)} rows and {unique_count} unique ISINs.")
        return 0
    except Exception as exc:
        write_status("ERROR", f"{type(exc).__name__}: {exc}")
        print(f"justETF update failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
