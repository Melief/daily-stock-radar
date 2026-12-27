import base64
import csv
import json
import os
import re
import sys
import urllib.parse
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from scripts.source_status import record_status

SOURCE_IDS = {
    "Simpel Monsters": "simpel_monsters",
    "Follow Thrue": "follow_thrue",
}
URL_FILE = ROOT / "tv_screener_urls.txt"
SCREENER_SCAN_PATH = "/screener-facade/api/v1/standalone-screener/scan"


def is_screener_scan_path(path):
    """Accept only the standalone stock-screener scan, never unrelated scan APIs."""
    return path == SCREENER_SCAN_PATH
DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)


def has_screener_results(captured):
    return any((isinstance(result, list) and bool(result)) or is_valid_empty_payload(result) for result in captured)


def ensure_results_visible(label, visible_text, has_results=False):
    text = str(visible_text or "").lower()
    restricted = (
        "log in to see the results" in text
        or "this screen is using some filters for registered users only" in text
    )
    if restricted and not has_results:
        raise RuntimeError(
            f"{label}: TradingView verbergt screenerresultaten achter een login; "
            "laatste gevalideerde CSV blijft behouden."
        )


def read_ticker_rows(path):
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_ticker_rows(path, rows):
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=["ticker", "exchange", "symbol", "description", "retrieved_at"])
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(path)


def unique_ticker_rows(*groups):
    result, seen = [], set()
    for group in groups:
        for row in group:
            ticker = str(row.get("ticker", "")).strip().upper()
            if ticker and ticker not in seen:
                seen.add(ticker)
                result.append(row)
    return result


def is_valid_empty_payload(payload):
    return (
        isinstance(payload, dict)
        and type(payload.get("totalCount")) is int
        and payload.get("totalCount") == 0
        and isinstance(payload.get("symbols"), list) and not payload["symbols"]
        and isinstance(payload.get("data"), list)
        and all(isinstance(row, dict) and isinstance(row.get("rawValues"), list)
                and not row["rawValues"] for row in payload["data"])
    )


def save_rows(label, rows):
    explicit_empty = is_valid_empty_payload(rows)
    if isinstance(rows, dict):
        rows = [] if explicit_empty else (rows.get("symbols") or rows.get("data") or [])
    slug = re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")
    output = DATA_DIR / f"{slug}_tickers.csv"
    current_path = DATA_DIR / f"{slug}_current.csv"
    previous_path = DATA_DIR / f"{slug}_previous.csv"
    retrieved_at = datetime.now(ZoneInfo("Europe/Amsterdam")).isoformat(timespec="seconds")
    parsed = []

    def add_symbol(symbol, description="", exchange=""):
        symbol = str(symbol or "").strip()
        if not symbol:
            return
        if ":" in symbol:
            exchange, ticker = symbol.split(":", 1)
        else:
            ticker = symbol
        ticker = ticker.strip().upper()
        if ticker and ticker not in {"TICKER", "SYMBOL", "NONE", "NAN"}:
            parsed.append({"ticker": ticker, "exchange": str(exchange or "").strip(),
                           "symbol": symbol, "description": str(description or "").strip(),
                           "retrieved_at": retrieved_at})

    for row in rows:
        if isinstance(row, str):
            add_symbol(row)
        elif isinstance(row, dict):
            symbol = row.get("s") or row.get("symbol") or row.get("ticker") or ""
            if symbol:
                add_symbol(symbol, row.get("description", ""), row.get("exchange", ""))
            elif isinstance(row.get("rawValues"), list):
                for value in row["rawValues"]:
                    if isinstance(value, dict):
                        name = value.get("name") or value.get("symbol") or value.get("ticker")
                        exchange = value.get("exchange", "")
                        if name:
                            add_symbol(f"{exchange}:{name}" if exchange else name,
                                       value.get("description", ""), exchange)

    current_rows = unique_ticker_rows(parsed)
    if not current_rows and not explicit_empty:
        raise RuntimeError(f"{label}: TradingView retourneerde geen herkenbare tickers; bestaande snapshots blijven behouden.")

    # First rollout seeds from the existing validated CSV; later runs rotate actual snapshots.
    prior_rows = read_ticker_rows(current_path) if current_path.exists() else read_ticker_rows(output)
    write_ticker_rows(previous_path, prior_rows)
    write_ticker_rows(current_path, current_rows)
    merged = unique_ticker_rows(current_rows, prior_rows)
    write_ticker_rows(output, merged)
    print(f"{label}: {len(current_rows)} actueel + {len(merged)-len(current_rows)} alleen vorige run = {len(merged)} unieke tickers.")
    return output

def retrieve_screener(context, label, url):
    captured = []
    diagnostics = []
    page = None
    source_id = SOURCE_IDS.get(label)
    if not source_id:
        raise ValueError(f"Onbekende TradingView-bron: {label}")

    def on_response(response):
        path = urllib.parse.urlsplit(response.url).path
        if not is_screener_scan_path(path):
            return
        content_type = response.headers.get("content-type", "")
        detail = {"path": path, "status": response.status, "content_type": content_type}
        try:
            payload = response.json()
            if isinstance(payload, dict):
                detail["keys"] = sorted(payload.keys())[:20]
                rows = payload.get("data", [])
                symbols = payload.get("symbols", [])
                if isinstance(rows, list):
                    detail["row_count"] = len(rows)
                    detail["total_count"] = payload.get("totalCount")
                    detail["symbols_count"] = len(symbols) if isinstance(symbols, list) else None
                    detail["symbols_preview"] = json.dumps(symbols[:25], ensure_ascii=False, default=str)[:1800] if isinstance(symbols, list) else str(type(symbols).__name__)
                    if rows:
                        detail["first_row_type"] = type(rows[0]).__name__
                        if isinstance(rows[0], dict):
                            detail["first_row_keys"] = sorted(rows[0].keys())[:30]
                        detail["first_row_preview"] = json.dumps(rows[0], ensure_ascii=False, default=str)[:1400]
                        detail["raw_values_summary"] = [
                            {"id": item.get("id"), "count": len(item.get("rawValues", [])),
                             "names": [v.get("name") for v in item.get("rawValues", [])[:8] if isinstance(v, dict)]}
                            for item in rows[:5] if isinstance(item, dict)
                        ]
                    if isinstance(symbols, list) and symbols:
                        captured.append(symbols)
                    elif is_valid_empty_payload(payload):
                        captured.append(payload)
                    elif rows:
                        captured.append(rows)
                else:
                    detail["data_type"] = type(rows).__name__
            else:
                detail["json_type"] = type(payload).__name__
        except Exception as exc:
            detail["parse_error"] = str(exc)[:180]
        diagnostics.append(detail)
        print(f"TradingView network response {label}: {json.dumps(detail, ensure_ascii=False)}")

    def on_request_failed(request):
        path = urllib.parse.urlsplit(request.url).path
        if is_screener_scan_path(path):
            detail = {"path": path, "failure": request.failure}
            diagnostics.append(detail)
            print(f"TradingView network request failed {label}: {json.dumps(detail, ensure_ascii=False)}")

    try:
        page = context.new_page()
        page.on("response", on_response)
        page.on("requestfailed", on_request_failed)
        print(f"Openen: {label} ({url})")
        response = page.goto(url, wait_until="domcontentloaded", timeout=90000)
        print(f"HTTP-status {label}: {response.status if response else 'geen response'}")
        page.wait_for_timeout(18000)
        try:
            visible_text = page.locator("body").inner_text(timeout=5000)
        except Exception as exc:
            visible_text = f"body niet leesbaar: {exc}"
        print(f"TradingView page summary {label}: title={page.title()!r}; "
              f"url={urllib.parse.urlsplit(page.url).path}; body={visible_text[:1400]!r}")
        # Temporary read-only diagnostics: compare the visible screener grid with the API payload.
        for selector in ('[role="row"]', 'table tr'):
            try:
                row_locator = page.locator(selector)
                row_count = row_locator.count()
                row_texts = row_locator.all_inner_texts() if row_count else []
                print(
                    f"TradingView visible rows {label}: "
                    f"{json.dumps({'selector': selector, 'count': row_count, 'rows': [text[:300] for text in row_texts[:50]]}, ensure_ascii=False)}"
                )
            except Exception as exc:
                print(f"TradingView visible rows diagnostic failed {label} ({selector}): {str(exc)[:180]}")
        ensure_results_visible(label, visible_text, has_results=has_screener_results(captured))
        if not captured:
            try:
                body_text = page.locator("body").inner_text(timeout=5000)
            except Exception as exc:
                body_text = f"body niet leesbaar: {exc}"
            print(f"TradingView diagnostic summary {label}: title={page.title()!r}; "
                  f"url={urllib.parse.urlsplit(page.url).path}; "
                  f"matching_responses={len(diagnostics)}; body={body_text[:1200]!r}")
            raise RuntimeError(f"Geen scannerresultaten ontvangen voor '{label}'. "
                               f"{len(diagnostics)} scan/screener netwerkreacties gelogd; CSV is niet overschreven.")
        output = save_rows(label, captured[-1])
        with output.open(encoding="utf-8-sig", newline="") as f:
            ticker_count = sum(1 for _ in csv.DictReader(f))
        current_count = len(read_ticker_rows(DATA_DIR / f"{re.sub(r'[^a-z0-9]+', '_', label.lower()).strip('_')}_current.csv"))
        record_status(source_id, "success", f"{current_count} actuele tickers; {ticker_count-current_count} uitsluitend behouden uit de vorige run; {ticker_count} unieke tickers in de DSR-bronlijst.")
    except Exception as exc:
        record_status(source_id, "failure", str(exc))
        raise
    finally:
        if page is not None:
            page.close()


def retrieve_all_screeners(context, screeners):
    failures = []
    for label, url in screeners:
        try:
            retrieve_screener(context, label, url)
        except Exception as exc:
            failures.append((label, str(exc)))
            print(f"FOUT [{label}]: {exc}", file=sys.stderr)

    if failures:
        details = "; ".join(f"{label}: {error}" for label, error in failures)
        raise RuntimeError(
            f"TradingView-refresh gedeeltelijk mislukt ({len(failures)}/{len(screeners)}): {details}"
        )


def create_authenticated_context(browser):
    """Use an optional Playwright storage-state secret; never log its contents."""
    encoded = os.environ.get("TRADINGVIEW_STORAGE_STATE_B64", "").strip()
    viewport = {"width": 1600, "height": 1000}
    if not encoded:
        print("TradingView storage-state secret ontbreekt; openbare toegang wordt getest.")
        return browser.new_context(viewport=viewport)
    try:
        state_bytes = base64.b64decode(encoded, validate=True)
        state = json.loads(state_bytes.decode("utf-8"))
    except Exception as exc:
        raise RuntimeError("TRADINGVIEW_STORAGE_STATE_B64 is ongeldig; verwacht base64 van Playwright storage_state JSON.") from exc
    if not isinstance(state, dict) or not isinstance(state.get("cookies"), list):
        raise RuntimeError("TRADINGVIEW_STORAGE_STATE_B64 bevat geen geldige Playwright storage_state.")
    print("TradingView storage-state geladen.")
    return browser.new_context(storage_state=state, viewport=viewport)


def main():
    screeners = []
    for line in URL_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        label, url = line.split("|", 1)
        screeners.append((label.strip(), url.strip()))
    if not screeners:
        raise RuntimeError("Geen TradingView-screeners gevonden in tv_screener_urls.txt")

    # Import only at runtime so the independent-retrieval logic can be unit-tested
    # without installing a browser.
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = None
        try:
            context = create_authenticated_context(browser)
            retrieve_all_screeners(context, screeners)
        finally:
            if context is not None:
                context.close()
            browser.close()


if __name__ == "__main__":
    main()
