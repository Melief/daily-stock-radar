#!/usr/bin/env python3
"""Build the auditable daily DSR report and aggregate component status."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from datetime import datetime, timezone

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUTPUT = DATA / "dsr_report.md"
STATUS_OUTPUT = DATA / "dsr_report_status.json"
RUN_STATUS = DATA / "dsr_run_status.json"


def read_csv(name: str) -> list[dict]:
    path = DATA / name
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def read_json(name: str) -> dict:
    path = DATA / name
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def as_float(value):
    try:
        result = float(value)
        return result if pd.notna(result) else None
    except (TypeError, ValueError):
        return None


def as_bool(value):
    if isinstance(value, bool):
        return value
    if str(value).strip().lower() in {"true", "1"}:
        return True
    if str(value).strip().lower() in {"false", "0"}:
        return False
    return None


def inside_day_up_day_label(risk: dict) -> str:
    inside_day = as_bool(risk.get("long_inside_day"))
    up_day = as_bool(risk.get("long_up_day"))
    if inside_day is None or up_day is None:
        return "ONBEKEND"
    return "JA" if inside_day and up_day else "NEE"


def clean(value) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "ONBEKEND"
    text = str(value).strip()
    if not text or text.lower() == "nan":
        return "ONBEKEND"
    return text.replace("|", "/")


def _coverage_ratio(total, unknown) -> float | None:
    total_value = as_float(total)
    if total_value is None or total_value <= 0:
        return None
    unknown_value = as_float(unknown)
    if unknown_value is None:
        unknown_value = total_value
    unknown_value = max(0.0, min(total_value, unknown_value))
    return (total_value - unknown_value) / total_value


def _technical_coverage_acceptable(tech_status: dict) -> bool:
    """Allow an operational DSR when at least 90% of technical ticker data is known."""
    coverage = _coverage_ratio(
        tech_status.get("total_tickers"), tech_status.get("unknown")
    )
    return coverage is not None and coverage >= 0.90


def _quality_band(score: float | None) -> str:
    if score is None:
        return "ONBEKEND"
    if score >= 90:
        return "ZEER GOED BRUIKBAAR"
    if score >= 75:
        return "GOED BRUIKBAAR"
    if score >= 60:
        return "BEPERKT BRUIKBAAR"
    return "ONVOLDOENDE BASIS"


def calculate_quality_scores(
    market: dict,
    tech_status: dict,
    source_rows: list[dict],
    fundamental_status: dict,
    borrow_status: dict,
    risk_status: dict,
) -> dict:
    """Calculate independent core-quality and enrichment-coverage scores.

    Unknown data earns no points. Not-applicable candidate groups are excluded
    from the coverage denominator. Candidate-level action gates remain separate.
    """
    market_ok = market.get("status") == "FULL" and market.get("data_status") == "FULL"
    technical_total = as_float(tech_status.get("total_tickers"))
    technical_scored = as_float(tech_status.get("scored"))
    technical_unknown = as_float(tech_status.get("unknown"))
    technical_coverage = _coverage_ratio(technical_total, technical_unknown)
    technical_ok = (
        tech_status.get("status") == "FULL"
        and technical_total is not None and technical_total > 0
        and technical_scored is not None and technical_scored >= technical_total
        and technical_unknown == 0
    )
    source_passed = sum(
        row.get("status") in {"CURRENT", "MANUAL"} for row in source_rows
    )
    source_ratio = min(1.0, source_passed / 6.0)

    core_components = [
        {"name": "Marktcontext", "weight": 20, "coverage_pct": 100.0 if market_ok else 0.0},
        {"name": "Technische analyse", "weight": 25,
         "coverage_pct": round(technical_coverage * 100.0, 1) if technical_coverage is not None else 0.0},
        {"name": "Bronintegriteit", "weight": 15, "coverage_pct": source_ratio * 100.0},
    ]
    core_score = round(sum(
        item["weight"] * item["coverage_pct"] / 100.0
        for item in core_components
    ) / 60.0 * 100.0, 1)

    coverage_components = []

    def add_coverage(name: str, weight: int, total, unknown):
        ratio = _coverage_ratio(total, unknown)
        if ratio is not None:
            coverage_components.append({
                "name": name, "weight": weight,
                "coverage_pct": round(ratio * 100.0, 1),
            })

    add_coverage(
        "Long fundamentals", 10,
        fundamental_status.get("candidate_count"),
        fundamental_status.get("unknown"),
    )
    add_coverage(
        "Short borrow", 10,
        borrow_status.get("candidate_count"),
        borrow_status.get("unknown"),
    )
    risk_total = as_float(risk_status.get("candidate_count"))
    if risk_total is not None and risk_total > 0:
        risk_unknown = as_float(risk_status.get("risk_unknown"))
        news_unknown = as_float(risk_status.get("news_unknown"))
        # A missing status count means that entire enrichment group is unknown.
        if risk_unknown is None:
            risk_unknown = risk_total
        if news_unknown is None:
            news_unknown = risk_total
        add_coverage(
            "Risico- en nieuwsdata", 10,
            risk_total * 2,
            risk_unknown + news_unknown,
        )

    coverage_weight = sum(item["weight"] for item in coverage_components)
    coverage_score = (
        round(sum(
            item["weight"] * item["coverage_pct"] / 100.0
            for item in coverage_components
        ) / coverage_weight * 100.0, 1)
        if coverage_weight else None
    )

    return {
        "core_quality": {
            "score": core_score,
            "band": _quality_band(core_score),
            "components": core_components,
        },
        "data_coverage": {
            "score": coverage_score,
            "band": _quality_band(coverage_score),
            "components": coverage_components,
        },
    }


def ema_summary(row: dict) -> str:
    status = clean(row.get("ema_momentum_status"))
    ema8, ema21 = as_float(row.get("ema8")), as_float(row.get("ema21"))
    gap = as_float(row.get("ema_gap_pct"))
    direction = clean(row.get("ema_gap_direction"))
    if status == "ONBEKEND" or ema8 is None or ema21 is None or gap is None or direction == "ONBEKEND":
        return "ONBEKEND"
    return f"{ema8:.2f}/{ema21:.2f} · {status} {gap:+.2f}% {direction}"


def proximity_bar(distance_to_high, kind: str) -> str:
    distance = as_float(distance_to_high)
    if distance is None:
        return "ONBEKEND"
    percent = 100.0 - distance
    if kind == "52w":
        marker = "🟢" if percent > 100 else "🟠" if percent >= 95 else "🔴"
    elif kind == "ath":
        marker = "🟢" if percent >= 90 else "🟠" if percent >= 85 else "🔴"
    else:
        raise ValueError("kind moet 52w of ath zijn")
    filled = max(0, min(10, round(max(0.0, min(100.0, percent)) / 10)))
    bar = "█" * filled + "░" * (10 - filled)
    return f"{marker} {percent:.1f}% {bar}"


def select_long_candidates(
    fundamental_rows: list[dict], technical_rows: list[dict], risk_rows: list[dict]
) -> list[dict]:
    """Require ordinary-candle, technical and fundamental Long rules."""
    tech_by_ticker = {str(row.get("ticker", "")).strip().upper(): row for row in technical_rows}
    risk_by_ticker = {
        str(row.get("ticker", "")).strip().upper(): row
        for row in risk_rows if str(row.get("candidate_type", "")).strip().upper() == "LONG"
    }
    approved = []
    for fundamental in fundamental_rows:
        ticker = str(fundamental.get("ticker", "")).strip().upper()
        tech, risk = tech_by_ticker.get(ticker), risk_by_ticker.get(ticker)
        score = as_float(tech.get("long_score")) if tech else None
        if (fundamental.get("fundamental_status") != "PASS"
                or tech is None or tech.get("score_status") != "OK" or score is None or score < 3
                or as_bool(tech.get("above_sma20_completed")) is not True
                or as_bool(tech.get("above_sma50_completed")) is not True
                or risk is None
                # ATH is enforced upstream by the screeners; do not re-check it here.
                or as_bool(risk.get("long_up_day")) is not True
                or as_bool(risk.get("long_open_equals_low")) is not True):
            continue
        candidate = dict(fundamental)
        approved.append(candidate)
    return approved


def long_candidate_reason(
    fundamental: dict, risk: dict, entry: dict, approved_by_existing_rules: bool
) -> tuple[str, bool]:
    """Explain existing Long gates and the separate EMA entry check."""
    fundamental_status = str(fundamental.get("fundamental_status", "ONBEKEND")).upper()
    if fundamental_status != "PASS":
        return f"Fundamenteel {fundamental_status}", False
    if not risk:
        return "OHLC-gegevens ONBEKEND", False
    if as_bool(risk.get("long_up_day")) is not True:
        return "Geen Up Day", False
    if as_bool(risk.get("long_open_equals_low")) is not True:
        return "Open ≠ Low", False
    if not approved_by_existing_rules:
        return "Niet door bestaande Long-selectie", False
    eligibility = str(entry.get("entry_eligibility", "ONBEKEND")).upper()
    if eligibility == "ENTRYWAARDIG":
        return "VOLLEDIG GEKWALIFICEERD", True
    if eligibility == "WATCHLIST_EMA8":
        return "Koers niet boven EMA8 en/of EMA21", False
    if eligibility == "WATCHLIST_LONG_CONDITIONS":
        return "Long-candlevoorwaarden ontbreken", False
    return "EMA-/entrygegevens ONBEKEND", False


def prioritize_long_candidates(
    candidates: list[dict], ha_by_ticker: dict, risk_by_key: dict
) -> list[dict]:
    """Promote HA UP + Inside Day + Up Day candidates; preserve all stable ordering."""
    def priority(candidate):
        ticker = str(candidate.get("ticker", "")).strip().upper()
        ha = ha_by_ticker.get(ticker) or candidate
        risk = risk_by_key.get((ticker, "LONG"), {})
        return 0 if (
            str(ha.get("ha_day_type", "")).strip().upper() == "UP"
            and inside_day_up_day_label(risk) == "JA"
        ) else 1

    return sorted(candidates, key=priority)


def select_short_candidates(technical_rows: list[dict]) -> list[dict]:
    """Require technical Short criteria and a confirmed DOWN Heikin-Ashi day."""
    result = []
    for row in technical_rows:
        short_score = as_float(row.get("short_score"))
        sma20, sma50 = as_float(row.get("sma20")), as_float(row.get("sma50"))
        ha_day_type = str(row.get("ha_day_type", "")).strip().upper()
        if (row.get("score_status") == "OK"
                and short_score is not None and short_score >= 3
                and sma20 is not None and sma50 is not None and sma20 < sma50
                and ha_day_type == "DOWN"):
            result.append(row)
    return result


def select_long_technical_candidates(technical_rows: list[dict]) -> list[dict]:
    return [
        row for row in technical_rows
        if row.get("score_status") == "OK"
        and (as_float(row.get("long_score")) is not None)
        and as_float(row.get("long_score")) >= 3
        and as_bool(row.get("above_sma20_completed")) is True
        and as_bool(row.get("above_sma50_completed")) is True
    ]


def select_ha_long_signals(ha_rows: list[dict]) -> list[dict]:
    return [
        row for row in ha_rows
        if as_bool(row.get("ha_pivot_up")) is True
        and as_bool(row.get("ema8_above_ema21_signal")) is True
    ]


def select_ha_short_signals(ha_rows: list[dict]) -> list[dict]:
    return [row for row in ha_rows if as_bool(row.get("ha_pivot_down")) is True]



def justetf_industry_match(industry: str, etf_rows: list[dict]) -> bool:
    """Match only explicit industry categories represented by thematic ETFs in the current Top 10."""
    industry_key = " ".join(str(industry or "").strip().casefold().split())
    if not industry_key or industry_key == "onbekend":
        return False

    for etf in etf_rows:
        fund_name = str(etf.get("fund_name", "")).casefold()
        if "cybersecurity" in fund_name and industry_key == "cybersecurity":
            return True
        if ("semiconductor" in fund_name or "quantum" in fund_name) and industry_key in {
            "semiconductors", "semiconductor equipment & materials"
        }:
            return True
        if "defense" in fund_name and industry_key == "aerospace & defense":
            return True
        if "banks" in fund_name and industry_key in {
            "banks", "banks - regional", "banks - diversified"
        }:
            return True
    return False


THEMATIC_TICKER_MAP = {
    "Cybersecurity": {"FTNT", "QLYS"},
    "AI-infrastructuur": {"ANET", "CSCO"},
    "Commodities": {"AM", "PBA", "NUE"},
}


def thematic_etf_match(theme: str, etf_rows: list[dict]) -> bool:
    """Check whether the current justETF Top 10 contains an ETF for this theme."""
    names = [str(row.get("fund_name", "")).casefold() for row in etf_rows]
    if theme == "Cybersecurity":
        return any("cybersecurity" in name for name in names)
    if theme == "AI-infrastructuur":
        return any("semiconductor" in name or "artificial intelligence" in name or " ai " in f" {name} " for name in names)
    if theme == "Commodities":
        return any("commodity" in name or "commodities" in name for name in names)
    return False


def thematic_overlap_rows(
    technical_rows: list[dict], etf_rows: list[dict]
) -> list[list[str]]:
    """Show curated thematic links only when both the ticker and ETF are current."""
    current_tickers = {
        str(row.get("ticker", "")).strip().upper()
        for row in technical_rows if str(row.get("ticker", "")).strip()
    }
    result = []
    for theme, mapped_tickers in THEMATIC_TICKER_MAP.items():
        if not thematic_etf_match(theme, etf_rows):
            continue
        matches = sorted(current_tickers & mapped_tickers)
        if matches:
            result.append([theme, ", ".join(matches)])
    return result


def ticker_label(ticker: str, industry: str, etf_rows: list[dict]) -> str:
    ticker_text = str(ticker or "").strip().upper()
    return f"{ticker_text} ⭐" if justetf_industry_match(industry, etf_rows) else ticker_text


def current_justetf_top10_rows() -> list[dict]:
    """Return only the current complete justETF Top 10 snapshot."""
    status = read_json("justetf_top10_1m_status.json")
    rows = read_csv("justetf_top10_1m.csv")
    try:
        timestamp = datetime.fromisoformat(str(status.get("generated_at")).replace("Z", "+00:00"))
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        age_hours = (datetime.now(timezone.utc) - timestamp.astimezone(timezone.utc)).total_seconds() / 3600
    except (TypeError, ValueError):
        return []
    if status.get("status") != "OK" or len(rows) != 10 or age_hours < 0 or age_hours > 6:
        return []
    return rows


def inside_day_report_rows(
    technical_rows: list[dict], inside_day_rows: list[dict], etf_rows: list[dict] | None = None
) -> list[list[str]]:
    """Show only confirmed Inside Day + Up Day tickers, with existing industry data."""
    tech_by_ticker = {row.get("ticker", "").upper(): row for row in technical_rows}
    inside_by_ticker = {row.get("ticker", "").upper(): row for row in inside_day_rows}
    result = []
    for ticker in sorted(tech_by_ticker):
        signal = inside_by_ticker.get(ticker, {})
        if as_bool(signal.get("inside_day")) is not True or as_bool(signal.get("up_day")) is not True:
            continue
        result.append([
            ticker_label(ticker, tech_by_ticker[ticker].get("industry"), etf_rows or []),
            clean(tech_by_ticker[ticker].get("industry")),
            clean(signal.get("session_date")),
            "JA",
            "JA",
        ])
    return result


def news_review_lines(
    risk_rows: list[dict], tech_by_ticker: dict, etf_rows: list[dict] | None = None
) -> list[str]:
    """Add the existing technical-score industry to each reviewed news event."""
    result = []
    for row in risk_rows:
        if row.get("risk_status") != "REVIEW":
            continue
        try:
            items = json.loads(row.get("news_items", "[]"))
        except (TypeError, json.JSONDecodeError):
            items = []
        ticker = str(row.get("ticker", "")).upper()
        industry = clean(tech_by_ticker.get(ticker, {}).get("industry"))
        display_ticker = ticker_label(ticker, industry, etf_rows or [])
        for item in items:
            if item.get("event_flags"):
                result.append(
                    f"- **{display_ticker} — {industry} ({row.get('candidate_type')}):** "
                    f"[{item.get('title', 'Nieuwsitem')}]({item.get('url', '')}) "
                    f"— {item.get('source', '')}, {item.get('published_at', '')}; "
                    f"signalen: {', '.join(item.get('event_flags', []))}"
                )
    return result


def _table(headers: list[str], rows: list[list[str]], left_align: bool = False) -> str:
    if not rows:
        return "_Geen kandidaten._"
    def cell(value):
        if value == "__EMPTY__":
            return ""
        return clean(value)

    lines = ["| " + " | ".join(headers) + " |",
             "| " + " | ".join(":---" if left_align else "---" for _ in headers) + " |"]
    lines.extend("| " + " | ".join(cell(value) for value in row) + " |" for row in rows)
    return "\n".join(lines)


def justetf_report_section() -> list[str]:
    """Show only a recent, complete justETF snapshot; never reuse stale rows."""
    status = read_json("justetf_top10_1m_status.json")
    rows = current_justetf_top10_rows()
    generated_at = status.get("generated_at")
    try:
        timestamp = datetime.fromisoformat(str(generated_at).replace("Z", "+00:00"))
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        age_hours = (datetime.now(timezone.utc) - timestamp.astimezone(timezone.utc)).total_seconds() / 3600
    except (TypeError, ValueError):
        age_hours = None

    if status.get("status") != "OK" or len(rows) != 10 or age_hours is None or age_hours < 0 or age_hours > 6:
        detail = status.get("detail") or "Geen actuele succesvolle brondata."
        return ["## 2. justETF — Wereldwijde ETF Top 10 (1M)", f"_Niet beschikbaar: {clean(detail)} (status/verversing niet actueel; maximaal 6 uur oud vereist)._"]

    table = []
    for row in rows:
        table.append([
            row.get("rank"), row.get("fund_name"),
            row.get("return_1m_pct") + "%", row.get("return_1y_pct") + "%",
            row.get("fund_size_m_eur"), row.get("ter_pct") + "%",
        ])
    return [
        "## 2. justETF — Wereldwijde ETF Top 10 (1M)",
        "Top 10 geselecteerd en gerangschikt op 1-maandsrendement binnen de 100 ETF’s van de justETF Top 100-pagina (universum gebaseerd op 1-jaarsrendement). Hoogste 1M-rendement bovenaan. Rendementen in EUR.",
        f"_Bronstatus OK; {status.get('source_count')} ETF’s verwerkt; {status.get('unique_count', 'ONBEKEND')} unieke ISIN’s; opgehaald {timestamp.astimezone(timezone.utc).isoformat()}._",
        _table(["Rang", "ETF", "1 maand", "1 jaar", "Fondsomvang (€ mln)", "TER"], table, left_align=True),
    ]


def build_report() -> tuple[str, dict]:
    technical = read_csv("technical_scores.csv")
    ha_rows = read_csv("ha_signals.csv")
    source_rows = read_csv("dsr_source_status.csv")
    fundamentals = read_csv("long_fundamentals.csv")
    borrow_rows = read_csv("short_borrow.csv")
    risk_rows = read_csv("candidate_risk_news.csv")
    inside_day_rows = read_csv("inside_day.csv")
    entry_risk_rows = read_csv("entry_risk.csv")
    market = read_json("market_context.json")
    run_status = read_json("dsr_run_status.json")
    tech_status = read_json("technical_score_status.json")
    fundamental_status = read_json("long_fundamental_status.json")
    borrow_status = read_json("short_borrow_status.json")
    risk_status = read_json("candidate_risk_news_status.json")

    tech_by_ticker = {row.get("ticker", "").upper(): row for row in technical}
    ha_by_ticker = {row.get("ticker", "").upper(): row for row in ha_rows}
    borrow_by_ticker = {row.get("ticker", "").upper(): row for row in borrow_rows}
    risk_by_key = {
        (row.get("ticker", "").upper(), row.get("candidate_type", "").upper()): row
        for row in risk_rows
    }
    inside_day_by_ticker = {row.get("ticker", "").upper(): row for row in inside_day_rows}
    entry_risk_by_key = {
        (row.get("ticker", "").upper(), row.get("candidate_type", "").upper()): row
        for row in entry_risk_rows
    }

    long_candidates = select_long_candidates(fundamentals, technical, risk_rows)
    long_technical_candidates = select_long_technical_candidates(technical)
    fundamental_by_ticker = {row.get("ticker", "").upper(): row for row in fundamentals}
    approved_long_tickers = {row.get("ticker", "").upper() for row in long_candidates}
    long_review_candidates = []
    for tech_candidate in long_technical_candidates:
        ticker = tech_candidate.get("ticker", "").upper()
        fundamental = fundamental_by_ticker.get(ticker, {})
        risk = risk_by_key.get((ticker, "LONG"), {})
        entry = entry_risk_by_key.get((ticker, "LONG"), {})
        reason, approved = long_candidate_reason(
            fundamental, risk, entry, ticker in approved_long_tickers
        )
        candidate = dict(tech_candidate)
        candidate.update(fundamental)
        candidate["qualification_reason"] = reason
        candidate["fully_qualified"] = approved
        long_review_candidates.append(candidate)
    long_review_candidates = prioritize_long_candidates(
        long_review_candidates, ha_by_ticker, risk_by_key
    )
    short_candidates = select_short_candidates(technical)
    session = (market.get("session_date") or
               (technical[0].get("score_date") if technical else "ONBEKEND"))
    justetf_rows = current_justetf_top10_rows()

    long_table = []
    for candidate in long_review_candidates:
        ticker = candidate.get("ticker", "").upper()
        tech = tech_by_ticker.get(ticker, {})
        ha = ha_by_ticker.get(ticker, {})
        risk = risk_by_key.get((ticker, "LONG"), {})
        entry = entry_risk_by_key.get((ticker, "LONG"), {})
        long_table.append([
            ("🟢 " if candidate.get("fully_qualified") else "⚪ ") + ticker_label(ticker, candidate.get("industry") or tech.get("industry"), justetf_rows),
            candidate.get("sources", ""), candidate.get("sector", ""),
            candidate.get("industry", "") or tech.get("industry", ""), ha.get("ha_day_type", tech.get("ha_day_type", "")),
            inside_day_up_day_label(risk), candidate.get("technical_score", ""), ema_summary(tech),
            entry.get("entry_eligibility", "ONBEKEND"), entry.get("ema8_distance_pct", ""),
            tech.get("ema21_distance_pct", ""), entry.get("entry", tech.get("close_completed", "")),
            risk.get("high_52w", ""), proximity_bar(risk.get("distance_to_52w_high_pct"), "52w"),
            risk.get("all_time_high", ""), proximity_bar(risk.get("distance_to_ath_pct"), "ath"),
            tech.get("rvol_5_21", ""), risk.get("risk_status", "ONBEKEND"),
            entry.get("action", "ONBEKEND"), candidate.get("qualification_reason", "ONBEKEND"),
        ])

    short_table = []
    for candidate in short_candidates:
        ticker = candidate.get("ticker", "").upper()
        ha = ha_by_ticker.get(ticker, {})
        borrow = borrow_by_ticker.get(ticker, {})
        risk = risk_by_key.get((ticker, "SHORT"), {})
        entry = entry_risk_by_key.get((ticker, "SHORT"), {})
        short_table.append([
            ticker_label(ticker, candidate.get("industry") or tech_by_ticker.get(ticker, {}).get("industry"), justetf_rows),
            candidate.get("sources", ""), candidate.get("sector", ""),
            candidate.get("industry", "") or tech_by_ticker.get(ticker, {}).get("industry", ""), ha.get("ha_day_type", candidate.get("ha_day_type", "")),
            candidate.get("short_score", ""), ema_summary(candidate), "__EMPTY__",
            entry.get("entry", candidate.get("close_completed", "")), borrow.get("status", "ONBEKEND"), borrow.get("fee_rate_pct", ""),
            borrow.get("available_shares", ""), risk.get("short_percent_of_float", ""),
            risk.get("days_to_cover", ""), risk.get("high_52w", ""),
            proximity_bar(risk.get("distance_to_52w_high_pct"), "52w"), risk.get("all_time_high", ""),
            proximity_bar(risk.get("distance_to_ath_pct"), "ath"), risk.get("risk_status", "ONBEKEND"),
            entry.get("action", "ONBEKEND"),
        ])

    inside_day_table = inside_day_report_rows(technical, inside_day_rows, justetf_rows)

    ha_long = select_ha_long_signals(ha_rows)
    ha_short = select_ha_short_signals(ha_rows)
    ha_long.sort(key=lambda row: (
        as_float(row.get("ha_pivot_distance_pct"))
        if as_float(row.get("ha_pivot_distance_pct")) is not None else float("inf")
    ))
    ha_short.sort(key=lambda row: (
        as_float(row.get("ha_pivot_distance_pct"))
        if as_float(row.get("ha_pivot_distance_pct")) is not None else float("inf")
    ))

    market_lines = []
    symbols = market.get("symbols", {})
    for label in ("SPX", "QQQ"):
        item = symbols.get(label, {})
        market_lines.append(
            f"- **{label}:** close {clean(item.get('close'))}; SMA20 {clean(item.get('sma20'))}; "
            f"SMA50 {clean(item.get('sma50'))}; positie {clean(item.get('position'))}; "
            f"EMA8 {clean(item.get('ema8'))}; EMA21 {clean(item.get('ema21'))}; "
            f"EMA-status {clean(item.get('ema_momentum_status'))}; "
            f"momentum 5d {clean(item.get('momentum_5d_pct'))}%; "
            f"21d {clean(item.get('momentum_21d_pct'))}%; "
            f"EMA-status {clean(item.get('ema_momentum_status'))}"
        )
    market_lines.append(f"- **Marktregime:** {clean(market.get('market_regime'))}")

    source_table_rows = []
    for row in source_rows:
        source_table_rows.append([
            row.get("source", ""), row.get("status", ""), row.get("ticker_count", ""),
            row.get("last_success_at", ""), row.get("age_hours", ""), row.get("detail", ""),
        ])

    risk_review = news_review_lines(risk_rows, tech_by_ticker, justetf_rows)

    long_tech_count = len(select_long_technical_candidates(technical))
    short_tech_count = len(short_candidates)
    borrow_available = sum(row.get("status") == "AVAILABLE" for row in borrow_rows)
    borrow_unknown = sum(row.get("status") == "ONBEKEND" for row in borrow_rows)
    source_warnings = [
        row for row in source_rows
        if row.get("status") not in {"CURRENT", "MANUAL"}
    ]
    quality_scores = calculate_quality_scores(
        market, tech_status, source_rows, fundamental_status,
        borrow_status, risk_status,
    )

    pending = []
    if market.get("status") != "FULL" or market.get("data_status") != "FULL":
        pending.append("SPX/QQQ-marktcontext ontbreekt of is verouderd.")
    technical_coverage_acceptable = _technical_coverage_acceptable(tech_status)
    if tech_status.get("status") != "FULL" and not technical_coverage_acceptable:
        pending.append("Technische Long/Short-scores hebben minder dan 90% datadekking.")
    if source_warnings:
        pending.append("Bronverversing/dekking bevat waarschuwingen of verouderde bronnen.")
    fundamental_unknown_tickers = {
        str(row.get("ticker", "")).strip().upper()
        for row in fundamentals if str(row.get("fundamental_status", "")).upper() == "UNKNOWN"
    }
    unresolved_fundamental_unknown = sorted(fundamental_unknown_tickers)
    # External financial, borrow and news data remain visible as non-blocking
    # enrichments. UNKNOWN never becomes PASS and therefore cannot approve a Long.
    non_blocking_components = []
    if tech_status.get("status") != "FULL" and technical_coverage_acceptable:
        total = as_float(tech_status.get("total_tickers")) or 0
        unknown = as_float(tech_status.get("unknown")) or 0
        coverage_pct = _coverage_ratio(total, unknown) * 100
        non_blocking_components.append(
            f"Technische analyse: {coverage_pct:.1f}% datadekking; "
            f"{int(unknown)} ticker(s) ONBEKEND en daarom niet goedgekeurd."
        )
    if (fundamental_status.get("status") != "FULL"
            or fundamental_status.get("data_status", "UNKNOWN") != "CURRENT"
            or fundamental_status.get("unknown", 0)
            or unresolved_fundamental_unknown):
        non_blocking_components.append(
            "Long fundamentals: " + str(fundamental_status.get("data_status", "UNKNOWN"))
            + f"; PASS={fundamental_status.get('passed', 0)}, FAIL={fundamental_status.get('failed', 0)}, "
              f"UNKNOWN={fundamental_status.get('unknown', 0)}."
        )
    if borrow_status.get("status") != "FULL" or borrow_status.get("unknown", 0):
        non_blocking_components.append(
            f"IBKR borrow: status={borrow_status.get('status', 'UNKNOWN')}, "
            f"unknown={borrow_status.get('unknown', 0)}."
        )
    if (risk_status.get("risk_unknown", 0) or risk_status.get("news_unknown", 0)
            or risk_status.get("review_required", 0)):
        non_blocking_components.append(
            "News/event review en risicoverrijking: "
            f"risk UNKNOWN={risk_status.get('risk_unknown', 0)}, "
            f"news UNKNOWN={risk_status.get('news_unknown', 0)}, "
            f"REVIEW={risk_status.get('review_required', 0)}; "
            "deze optionele gegevens worden niet als PASS behandeld."
        )

    report_status = "FULL" if not pending else "PARTIAL"
    details = {
        "status": report_status,
        "operational_status": "OK" if report_status == "FULL" else "PARTIAL",
        "technical_coverage_accepted": technical_coverage_acceptable,
        "session_date": session,
        "quality_scores": quality_scores,
        "technical_score_status": tech_status.get("status", "ONBEKEND"),
        "long_fundamental_status": fundamental_status.get("status", "ONBEKEND"),
        "long_fundamental_data_status": fundamental_status.get("data_status", "UNKNOWN"),
        "unresolved_fundamental_unknown": unresolved_fundamental_unknown,
        "short_borrow_status": borrow_status.get("status", "ONBEKEND"),
        "candidate_risk_news_status": risk_status.get("status", "ONBEKEND"),
        "candidate_risk_unknown": risk_status.get("risk_unknown", 0),
        "candidate_news_unknown": risk_status.get("news_unknown", 0),
        "long_technical_candidates": long_tech_count,
        "long_approved_candidates": len(long_candidates),
        "short_technical_candidates": short_tech_count,
        "short_borrow_available": borrow_available,
        "short_borrow_unknown": borrow_unknown,
        "ha_long_signals": len(ha_long),
        "ha_short_signals": len(ha_short),
        "pending_components": pending,
        "non_blocking_components": non_blocking_components,
    }

    long_summary = (
        f"Technisch gekwalificeerd: **{long_tech_count}**. Fundamenteel PASS: **{fundamental_status.get('passed', 0)}**; "
        f"FAIL: **{fundamental_status.get('failed', 0)}**; onbekend: **{fundamental_status.get('unknown', 0)}**; data: **{fundamental_status.get('data_status', 'UNKNOWN')}**. "
        f"Volledig gekwalificeerd (groen): **{sum(bool(row.get('fully_qualified')) for row in long_review_candidates)}**. Alle technisch gekwalificeerde kandidaten staan hieronder; de laatste kolom vermeldt de reden als ze niet volledig kwalificeren."
    )
    if unresolved_fundamental_unknown:
        long_summary += " Fundamenteel ONBEKEND (niet goedgekeurd): " + ", ".join(unresolved_fundamental_unknown) + "."
    lines = [
        f"# DAILY STOCK RADAR — {'OPERATIONEEL OK' if technical_coverage_acceptable and tech_status.get('status') != 'FULL' else ('VOLLEDIGE DSR' if report_status == 'FULL' else 'GEDEELTELIJKE DSR')}",
        f"**Gegevensdatum:** {session}  ",
        f"**Status:** {'OK' if technical_coverage_acceptable and tech_status.get('status') != 'FULL' and report_status == 'FULL' else report_status}",
        "",
        "## DSR-kwaliteit",
        f"- **Kernkwaliteit:** {quality_scores['core_quality']['score']}/100 — {quality_scores['core_quality']['band']}",
        f"- **Datadekking:** {quality_scores['data_coverage']['score'] if quality_scores['data_coverage']['score'] is not None else 'ONBEKEND'}/100 — {quality_scores['data_coverage']['band']}",
        "- De scores staan los van elkaar; onbekend telt niet als gecontroleerd. Harde kandidaatblokkades blijven gelden.",
        "",
        "## 1. Marktbeeld",
        *market_lines,
        "",
        *justetf_report_section(),
        "",
        "### Thematische raakvlakken DSR × justETF Top 10",
        "Thematische overlap is indicatief; tickers moeten in de actuele DSR staan en het thema moet vertegenwoordigd zijn in de actuele justETF Top 10. Dit is geen ETF-holdingsmatch en beïnvloedt geen selectie of kwalificatie.",
        _table(["Thema", "DSR-tickers"], thematic_overlap_rows(technical, justetf_rows)),
        "",
        "## 3. Brondekking",
        _table(["Bron", "Status", "Tickers", "Laatste succes", "Leeftijd (uur)", "Detail"], source_table_rows),
        "",
        "## 4. Long-kandidaten",
        long_summary,
        _table(["Ticker", "Bron", "Sector", "Industry", "HA", "Inside Day + Up Day", "Score", "EMA8/21", "Entrystatus", "Afstand EMA8 %", "Afstand EMA21 %", "Koers", "52w high (prior)", "Afstand %", "ATH (prior)", "Afstand %", "RVOL 5/21", "Nieuws", "Actie", "Long-kwalificatie"], long_table),
        "",
        "## 5. Short",
        f"Technisch gekwalificeerd: **{short_tech_count}**. IBKR beschikbaar: **{borrow_available}**; "
        f"IBKR onbekend: **{borrow_unknown}**.",
        _table(["Ticker", "Bron", "Sector", "Industry", "HA", "Score", "EMA8/21", "Koers", "Borrow", "Fee %", "Shares", "Short float %", "DTC", "52w high (prior)", "Afstand %", "ATH (prior)", "Afstand %", "Nieuws", "Actie"], short_table),
        "",
        "## Inside Day",
        "Alleen tickers waarbij zowel Inside Day als Up Day JA is. Dit overzicht is uitsluitend informatief en verandert de Long/Short-selectie niet.",
        _table(["Ticker", "Industry", "Koersdatum", "Inside Day", "Up Day"], inside_day_table),
        "",
        "## 6. HA-signalen",
        "De pivotleeftijd geeft aan hoeveel handelsdagen geleden het laagste/hoogste punt van de 21-daagse HA-pivotperiode lag; dit is niet de leeftijd van het actuele HA-signaal.",
        f"Long-signalen volgens HA 21/8 (actuele HA Low=Open; slotkoers boven SMA20 en SMA50): **{len(ha_long)}**.",
        _table(["Ticker", "Sector", "Industry", "Close", "Afstand HA Low %", "Pivotleeftijd (dagen)", "RVOL 5/21"], [
            [ticker_label(row.get("ticker"), row.get("industry"), justetf_rows), row.get("sector"), row.get("industry"), row.get("close"),
             row.get("ha_pivot_distance_pct"), row.get("ha_pivot_low_age"), row.get("rvol_5_21")]
            for row in ha_long
        ]),
        f"Short-signalen volgens HA 21/8 (actuele HA High=Open; slotkoers onder SMA20 en SMA50): **{len(ha_short)}**.",
        _table(["Ticker", "Sector", "Industry", "Close", "Afstand HA High %", "Pivotleeftijd (dagen)", "RVOL 5/21"], [
            [ticker_label(row.get("ticker"), row.get("industry"), justetf_rows), row.get("sector"), row.get("industry"), row.get("close"),
             row.get("ha_pivot_distance_pct"), row.get("ha_pivot_high_age"), row.get("rvol_5_21")]
            for row in ha_short
        ]),
        "",
        "## 7. Nieuws-/eventsignalen",
        f"Nieuws-/risicocontrole: **{clean(risk_status.get('status'))}**; "
        f"risk UNKNOWN: {clean(risk_status.get('risk_unknown', 0))}; "
        f"news UNKNOWN: {clean(risk_status.get('news_unknown', 0))}; "
        f"review vereist: {clean(risk_status.get('review_required'))}.",
        f"Long fundamentals: **{clean(fundamental_status.get('data_status', 'UNKNOWN'))}**; "
        f"IBKR borrow: **{clean(borrow_status.get('status'))}**. Deze externe verrijkingen blokkeren DSR FULL niet; UNKNOWN wordt niet als PASS gebruikt.",
        *(risk_review if risk_review else ["_Geen nieuwsitems met de ingestelde event-zoektermen aangetroffen. Dit is geen bewijs dat er geen risico bestaat._"]),
        "",
        "## 8. Nog niet volledig uitgevoerd",
        *[f"- {item}" for item in pending],
        "",
        "De DSR berekent geen pivot, stop-loss of 2R-koersdoel. De weergegeven entrystatus volgt uitsluitend uit de overgebleven selectievoorwaarden.",
        "",
    ]
    report = "\n".join(lines)
    return report, details


def update_run_status(details: dict):
    current = read_json("dsr_run_status.json")
    current["status"] = details["status"]
    current["report_status"] = details["status"]
    current["component_status"] = {
        "technical_scores": details["technical_score_status"],
        "long_fundamentals": details["long_fundamental_status"],
        "short_borrow": details["short_borrow_status"],
        "candidate_risk_news": details["candidate_risk_news_status"],
        "entry_eligibility": "FULL",
    }
    current["quality_scores"] = details.get("quality_scores", {})
    current["pending_components"] = details["pending_components"]
    current["non_blocking_components"] = details.get("non_blocking_components", [])
    temporary = RUN_STATUS.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(current, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(RUN_STATUS)


def main() -> int:
    report, details = build_report()
    OUTPUT.write_text(report, encoding="utf-8")
    STATUS_OUTPUT.write_text(json.dumps(details, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    update_run_status(details)
    print(f"DSR-rapport geschreven: {OUTPUT.relative_to(ROOT)}; status={details['status']}")
    print(
        f"Long technisch={details['long_technical_candidates']} goedgekeurd={details['long_approved_candidates']}; "
        f"Short technisch={details['short_technical_candidates']} borrow beschikbaar={details['short_borrow_available']}; "
        f"kernkwaliteit={details['quality_scores']['core_quality']['score']}/100; "
        f"datadekking={details['quality_scores']['data_coverage']['score']}"
    )
    # PARTIAL is a valid generated report state; exceptions during generation still fail the process.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
