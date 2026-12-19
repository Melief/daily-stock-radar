#!/usr/bin/env python3
"""Calculate Inside Day and Up Day for every ticker in the technical DSR universe."""
from __future__ import annotations

import concurrent.futures
import json
from pathlib import Path

import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parents[1]
TECHNICAL = ROOT / "data" / "technical_scores.csv"
OUTPUT = ROOT / "data" / "inside_day.csv"
STATUS_OUTPUT = ROOT / "data" / "inside_day_status.json"


def normalise_history(frame: pd.DataFrame) -> pd.DataFrame:
    if frame is None or frame.empty:
        raise ValueError("geen OHLC-data ontvangen")
    data = frame.copy()
    if isinstance(data.columns, pd.MultiIndex):
        level = next((i for i in range(data.columns.nlevels)
                      if "Close" in data.columns.get_level_values(i)), None)
        if level is None:
            raise ValueError("Close-kolom ontbreekt")
        data.columns = data.columns.get_level_values(level)
    required = ["Open", "High", "Low", "Close"]
    if any(column not in data.columns for column in required):
        raise ValueError("Open/High/Low/Close ontbreken")
    idx = pd.DatetimeIndex(data.index)
    if idx.tz is not None:
        idx = idx.tz_convert("America/New_York").tz_localize(None)
    data.index = idx.normalize()
    data = data[~data.index.duplicated(keep="last")].sort_index()
    for column in required:
        data[column] = pd.to_numeric(data[column], errors="coerce")
    return data.dropna(subset=required)


def calculate_flags(frame: pd.DataFrame, expected_date: str) -> dict:
    data = normalise_history(frame)
    data = data.loc[data.index.strftime("%Y-%m-%d") <= expected_date]
    if data.empty:
        raise ValueError("geen koerssessie op of vóór de verwachte datum")
    actual_date = data.index[-1].strftime("%Y-%m-%d")
    if actual_date != expected_date:
        raise ValueError(f"koersdata loopt achter: verwacht {expected_date}, ontvangen {actual_date}")
    if len(data) < 2:
        raise ValueError("vorige dagsessie ontbreekt")
    today, previous = data.iloc[-1], data.iloc[-2]
    return {
        "session_date": actual_date,
        "inside_day": bool(today["High"] < previous["High"] and today["Low"] > previous["Low"]),
        "up_day": bool(today["Close"] > today["Open"]),
        "status": "OK",
        "error": "",
    }


def _fetch(row: dict) -> dict:
    ticker = str(row.get("ticker", "")).strip().upper()
    expected_date = str(row.get("score_date", "")).strip()
    if not ticker or not expected_date or expected_date.lower() == "nan":
        return {"ticker": ticker, "session_date": "", "inside_day": "", "up_day": "",
                "status": "ONBEKEND", "error": "ticker of score_date ontbreekt"}
    try:
        frame = yf.download(ticker, period="5d", interval="1d", auto_adjust=False,
                            progress=False, threads=False, timeout=25)
        return {"ticker": ticker, **calculate_flags(frame, expected_date)}
    except Exception as exc:
        return {"ticker": ticker, "session_date": expected_date, "inside_day": "",
                "up_day": "", "status": "ONBEKEND", "error": str(exc)}


def main() -> int:
    if not TECHNICAL.exists():
        raise FileNotFoundError("technical_scores.csv ontbreekt")
    technical = pd.read_csv(TECHNICAL, dtype={"ticker": str})
    if technical.empty:
        rows = []
    else:
        latest = technical.drop_duplicates(subset=["ticker"], keep="last")
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            rows = list(pool.map(_fetch, latest.to_dict("records")))
    rows.sort(key=lambda row: row["ticker"])
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows, columns=["ticker", "session_date", "inside_day", "up_day", "status", "error"]).to_csv(OUTPUT, index=False)
    unknown = sum(row["status"] != "OK" for row in rows)
    status = {"status": "FULL" if unknown == 0 else "PARTIAL",
              "ticker_count": len(rows), "checked": len(rows) - unknown,
              "unknown": unknown,
              "errors": [f"{row['ticker']}: {row['error']}" for row in rows if row["error"]]}
    STATUS_OUTPUT.write_text(json.dumps(status, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Inside Day: {status['checked']}/{status['ticker_count']} tickers gecontroleerd; {unknown} ONBEKEND.")
    return 0 if unknown == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
