#!/usr/bin/env python3
"""Fetch the current justETF Top 10, ranked by one-year return."""
from __future__ import annotations

import json
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
URL = "https://www.justetf.com/en/market-overview/top-100-etfs"
OUTPUT = DATA / "justetf_top10.json"
STATUS = DATA / "justetf_top10_status.json"


def parse_pct(value: str):
    value = value.replace("%", "").replace("+", "").replace(",", ".").strip()
    try:
        return float(value)
    except ValueError:
        return None


class Parser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows, self.row, self.cell = [], None, None
        self.in_cell = False

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row = []
        elif tag in ("td", "th") and self.row is not None:
            self.cell = {"text": [], "href": ""}
            self.in_cell = True
        elif tag == "a" and self.in_cell:
            href = dict(attrs).get("href", "")
            if not self.cell["href"]:
                self.cell["href"] = href

    def handle_data(self, data):
        if self.in_cell and self.cell is not None:
            self.cell["text"].append(data)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.in_cell:
            self.cell["text"] = " ".join(" ".join(self.cell["text"]).split())
            self.row.append(self.cell)
            self.cell, self.in_cell = None, False
        elif tag == "tr" and self.row is not None:
            if self.row:
                self.rows.append(self.row)
            self.row = None


def extract(html: str):
    parser = Parser()
    parser.feed(html)
    headers, records = None, []
    for row in parser.rows:
        values = [cell["text"] for cell in row]
        lowered = [v.lower() for v in values]
        if any("fund name" in v for v in lowered) and any("1 year" in v for v in lowered):
            headers = lowered
            continue
        if not headers or len(row) < len(headers):
            continue
        cells = dict(zip(headers, row))
        name_key = next((k for k in headers if "fund name" in k), None)
        year_key = next((k for k in headers if "1 year" in k), None)
        if not name_key or not year_key:
            continue
        name = cells[name_key]["text"]
        one_year = parse_pct(cells[year_key]["text"])
        if not name or one_year is None:
            continue
        month_key = next((k for k in headers if "1 month" in k), None)
        size_key = next((k for k in headers if "fund size" in k), None)
        ter_key = next((k for k in headers if "ter" in k), None)
        href = cells[name_key].get("href", "")
        records.append({
            "name": name,
            "one_year_return_pct": one_year,
            "one_month_return_pct": parse_pct(cells[month_key]["text"]) if month_key else None,
            "fund_size_m_eur": cells[size_key]["text"] if size_key else "",
            "ter_pct": cells[ter_key]["text"] if ter_key else "",
            "url": "https://www.justetf.com" + href if href.startswith("/") else href,
        })
    return records


def main():
    DATA.mkdir(exist_ok=True)
    OUTPUT.unlink(missing_ok=True)
    now = datetime.now(timezone.utc).isoformat()
    try:
        req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0 (compatible; DSR/1.0)"})
        with urllib.request.urlopen(req, timeout=30) as response:
            html = response.read().decode("utf-8", errors="replace")
        rows = extract(html)
        if len(rows) < 10:
            raise RuntimeError(f"Expected at least 10 rows with one-year return; parsed {len(rows)}.")
        rows.sort(key=lambda x: x["one_year_return_pct"], reverse=True)
        payload = {
            "status": "CURRENT", "source": URL, "retrieved_at": now,
            "ranking_basis": "1-year return (%)", "count": 10, "etfs": rows[:10],
        }
        OUTPUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        STATUS.write_text(json.dumps({"status": "CURRENT", "retrieved_at": now, "count": 10}, indent=2) + "\n", encoding="utf-8")
        print(f"justETF Top 10 fetched; rows parsed={len(rows)}")
        return 0
    except Exception as exc:
        STATUS.write_text(json.dumps({"status": "UNAVAILABLE", "retrieved_at": now, "error": str(exc), "source": URL}, indent=2) + "\n", encoding="utf-8")
        print(f"justETF Top 10 unavailable: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
