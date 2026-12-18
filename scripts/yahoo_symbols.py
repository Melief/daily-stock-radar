"""Explicit Yahoo Finance symbol mappings for verified non-US DSR tickers."""

# KRX is the exchange identifier used by TradingView. These two source tickers
# have been verified as KOSPI listings; Yahoo Finance uses the .KS suffix.
_KRX_YAHOO_SYMBOLS = {
    "008930": "008930.KS",
    "281820": "281820.KS",
}


def yahoo_symbol(ticker: str) -> str:
    """Return the Yahoo Finance symbol while preserving canonical DSR tickers."""
    canonical = str(ticker).strip().upper()
    return _KRX_YAHOO_SYMBOLS.get(canonical, canonical)


def is_krx_ticker(ticker: str) -> bool:
    """Whether a canonical DSR ticker has a verified KRX Yahoo mapping."""
    return str(ticker).strip().upper() in _KRX_YAHOO_SYMBOLS
