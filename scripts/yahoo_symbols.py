"""Yahoo Finance symbol fallback for Korean six-digit exchange tickers."""
from __future__ import annotations


def yahoo_symbol_candidates(ticker: str) -> list[str]:
    """Return the original symbol, then KOSPI/KOSDAQ Yahoo suffixes if needed."""
    symbol = str(ticker).strip().upper()
    candidates = [symbol]
    if symbol.isdigit() and len(symbol) == 6:
        candidates.extend([f"{symbol}.KS", f"{symbol}.KQ"])
    return candidates


def download_with_fallback(ticker: str, downloader, **kwargs):
    """Return (symbol_used, data); never accept an empty Yahoo response."""
    errors = []
    for symbol in yahoo_symbol_candidates(ticker):
        try:
            data = downloader(symbol, **kwargs)
            if data is not None and not data.empty:
                return symbol, data
            errors.append(f"{symbol}: geen koersdata")
        except Exception as exc:
            errors.append(f"{symbol}: {exc}")
    raise ValueError("Yahoo Finance: geen koersdata voor " + str(ticker) + " (" + "; ".join(errors) + ")")
