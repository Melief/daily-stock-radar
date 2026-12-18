#!/usr/bin/env python3
"""Build DSR entry eligibility; no pivot, stop-loss, risk or 2R calculations."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
TECHNICAL = DATA / "technical_scores.csv"
FUNDAMENTALS = DATA / "long_fundamentals.csv"
BORROW = DATA / "short_borrow.csv"
RISK_NEWS = DATA / "candidate_risk_news.csv"
HA_SIGNALS = DATA / "ha_signals.csv"
OUTPUT = DATA / "entry_risk.csv"
STATUS_OUTPUT = DATA / "entry_risk_status.json"


def number(value):
    try:
        result = float(value)
        return result if pd.notna(result) else None
    except (TypeError, ValueError):
        return None


def as_bool(value):
    return str(value).strip().lower() in {"true", "1"}


def known_bool(value):
    return str(value).strip().lower() in {"true", "false", "1", "0"}


def evaluate_long_entry_eligibility(close, ema8, ema21, up_day, open_equals_low):
    """Require ordinary Close > Open, Open = Low, and price above EMA8 and EMA21."""
    close, ema8, ema21 = number(close), number(ema8), number(ema21)
    distance = ""
    if close is not None and ema8 is not None and ema8 > 0:
        distance = round((close / ema8 - 1) * 100, 2)
    if distance == "" or ema21 is None or not known_bool(up_day) or not known_bool(open_equals_low):
        status = "ONBEKEND"
    elif not as_bool(up_day) or not as_bool(open_equals_low):
        status = "WATCHLIST_LONG_CONDITIONS"
    elif close > ema8 and close > ema21:
        status = "ENTRYWAARDIG"
    else:
        status = "WATCHLIST_EMA8"
    return {"entry_eligibility": status, "ema8_distance_pct": distance}


def build_rows() -> list[dict]:
    technical = pd.read_csv(TECHNICAL, dtype={"ticker": str})
    fundamentals = pd.read_csv(FUNDAMENTALS, dtype={"ticker": str})
    borrow = pd.read_csv(BORROW, dtype={"ticker": str}) if BORROW.exists() else pd.DataFrame(columns=["ticker", "status"])
    news = pd.read_csv(RISK_NEWS, dtype={"ticker": str}) if RISK_NEWS.exists() else pd.DataFrame()
    ha = pd.read_csv(HA_SIGNALS, dtype={"ticker": str}) if HA_SIGNALS.exists() else pd.DataFrame()
    tech_map = {str(row["ticker"]).upper(): row for _, row in technical.iterrows()}
    borrow_map = {str(row["ticker"]).upper(): row for _, row in borrow.iterrows()}
    ha_map = {str(row["ticker"]).upper(): row for _, row in ha.iterrows()}
    news_map = {
        (str(row["ticker"]).upper(), str(row.get("candidate_type", "")).upper()): row
        for _, row in news.iterrows()
    } if not news.empty else {}
    # SW is optional enrichment and must never gate Long candidate visibility.
    long_tickers = {
        str(row["ticker"]).upper() for _, row in fundamentals.iterrows()
        if row.get("fundamental_status") == "PASS"
    }
    candidates = [(ticker, "LONG") for ticker in long_tickers]
    for _, row in technical.iterrows():
        ticker = str(row["ticker"]).upper()
        short_score = number(row.get("short_score"))
        sma20, sma50 = number(row.get("sma20")), number(row.get("sma50"))
        if (row.get("score_status") == "OK" and short_score is not None
                and short_score >= 3 and sma20 is not None and sma50 is not None
                and sma20 < sma50):
            candidates.append((ticker, "SHORT"))

    output = []
    for ticker, side in sorted(set(candidates)):
        tech = tech_map.get(ticker, {})
        borrow_row = borrow_map.get(ticker, {})
        ha_row = ha_map.get(ticker, {})
        news_row = news_map.get((ticker, side), {})
        eligibility = ""
        ema_distance = ""
        action = ""
        if side == "LONG":
            result = evaluate_long_entry_eligibility(
                tech.get("close_completed"), tech.get("ema8"), tech.get("ema21"),
                news_row.get("long_up_day"), news_row.get("long_open_equals_low"),
            )
            eligibility = result["entry_eligibility"]
            ema_distance = result["ema8_distance_pct"]
            action = (
                "WATCHLIST: Long-voorwaarden ontbreken" if eligibility == "WATCHLIST_LONG_CONDITIONS" else
                "WATCHLIST: koers niet boven EMA8 en EMA21" if eligibility == "WATCHLIST_EMA8" else
                "WATCHLIST: Long/EMA8-gegevens onbekend" if eligibility == "ONBEKEND" else
                "ENTRYWAARDIG"
            )
        output.append({
            "ticker": ticker,
            "candidate_type": side,
            "sector": tech.get("sector", ""),
            "industry": tech.get("industry", ""),
            "sources": tech.get("sources", ""),
            "technical_score": tech.get("long_score" if side == "LONG" else "short_score", ""),
            "ha_day_type": ha_row.get("ha_day_type", tech.get("ha_day_type", "")),
            "ha_open_equals_low": ha_row.get("ha_open_equals_low", ""),
            "ha_positive": ha_row.get("ha_strong_signal", ""),
            "ema8_distance_pct": ema_distance,
            "entry_eligibility": eligibility,
            "entry": tech.get("close_completed", ""),
            "borrow_status": borrow_row.get("status", "") if side == "SHORT" else "",
            "news_status": news_row.get("risk_status", "ONBEKEND"),
            "action": action,
            "score_date": tech.get("score_date", ""),
        })
    return output


def write_status(payload: dict):
    temporary = STATUS_OUTPUT.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(STATUS_OUTPUT)


def main() -> int:
    try:
        rows = build_rows()
    except Exception as exc:
        write_status({"status": "PARTIAL", "errors": [str(exc)]})
        print(f"Entry-eligibilitycontrole niet beschikbaar: {exc}", file=sys.stderr)
        return 1
    columns = [
        "ticker", "candidate_type", "sector", "industry", "sources", "technical_score",
        "ha_day_type", "ha_open_equals_low", "ha_positive", "ema8_distance_pct",
        "entry_eligibility", "entry", "borrow_status", "news_status", "action", "score_date",
    ]
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows, columns=columns).to_csv(OUTPUT, index=False)
    unknown = sum(row["entry_eligibility"] == "ONBEKEND" for row in rows if row["candidate_type"] == "LONG")
    payload = {
        "status": "FULL" if unknown == 0 else "PARTIAL",
        "candidate_count": len(rows),
        "long_entry_unknown": unknown,
        "long_entry_eligible": sum(row["entry_eligibility"] == "ENTRYWAARDIG" for row in rows),
        "note": "Entry eligibility requires ordinary Close > Open and Open = Low conditions plus the requirement that price is strictly above EMA8 and EMA21. EMA8 distance is displayed but does not block entry. HA direction is not an entry condition. No pivot, stop-loss, risk or 2R calculations are performed.",
    }
    write_status(payload)
    print(f"Entry eligibility: {payload['long_entry_eligible']} Long entrywaardig; {unknown} onbekend.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
