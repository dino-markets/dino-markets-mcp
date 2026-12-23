"""Save a fictional NBA dashboard or render a single Dino connector response."""
import argparse
import json
from pathlib import Path
import re
import sys

import interactive
from current import COVERAGE_NOTE
from market_data import normalize

ASSETS = Path(__file__).resolve().parents[1] / "assets"
MAX_BYTES = 1024 * 1024


def read_prices():
    raw = sys.stdin.buffer.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Response too large.")
    data = json.loads(raw)
    if (not isinstance(data, dict) or data.get("sample") or data.get("partial")
            or not isinstance(data.get("events"), list) or len(data["events"]) != 1
            or not isinstance(data["events"][0], dict) or data["events"][0].get("status") != "scheduled"):
        raise ValueError("Expected one complete scheduled event.")
    return data


def connector_notice(data):
    # Render fixed text only. The shared file importer refers to an original file,
    # but a Claude snapshot comes from stdin. Leave account-specific usage in chat.
    values = [data.pop("note", None), data.pop("notes", None)]
    data.pop("usage_note", None)
    text = " ".join(str(value) for value in values if value).lower()
    # MCP joins independent feed warnings into one field. Keep each applicable
    # disclosure even when a fallback and withheld prices occur together.
    warnings = []
    dk_fallback = "draftkings" in text and "pregame main lines only" in text
    if dk_fallback:
        warnings.append("DraftKings fallback covers pregame main lines only. "
                        "Live odds, player props and period lines may be missing.")
    if "pointsbet australia updates are paused" in text:
        warnings.append("PointsBet Australia updates are paused. Prices may be missing or out of date.")
    if "on polymarket international nba points, rebounds and assists" in text:
        warnings.append("On Polymarket international NBA points, rebounds and assists, Over is Yes "
                        "and Under is No. If the player never takes the court, No wins.")
    if "some requested games were omitted" in text:
        warnings.append("Some requested games were omitted because no prices matched the market filters.")
    if "some prices were withheld" in text:
        warnings.append("Some prices were withheld because feed freshness or quality could not be confirmed.")
    if "partial coverage" in text or ("fallback" in text and not dk_fallback):
        warnings.append(COVERAGE_NOTE)
    if text:
        warnings.append("See the original response in Claude for the full notes.")
        return " ".join(warnings)
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--connector", action="store_true", help="Read one MCP snapshot from stdin.")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--books", help="Comma-separated sportsbook keys to include.")
    parser.add_argument("--max-age-minutes", type=int, default=60)
    args = parser.parse_args()
    if args.output.suffix.lower() != ".html":
        parser.error("Choose an unused .html output path.")
    try:
        if args.connector:
            data, history = read_prices(), None
            label = "Connector snapshot · No history · Lookup credits apply separately"
        else:
            data = json.loads((ASSETS / "demo-prices.json").read_text(encoding="utf-8"))
            history = json.loads((ASSETS / "demo-history.json").read_text(encoding="utf-8"))
            label = "Fictional demo · Offline · 0 credits"
        notice = connector_notice(data) if args.connector else None
        db, archive = normalize(data, history, books=args.books, max_age=args.max_age_minutes)
        if notice:
            db["meta"]["notes"].append(notice)
        if args.books:
            db["defaults"] = list(db["books"])[:4]
        page = interactive.render(db, archive, args.max_age_minutes)
        if re.search(r"dino_(live|test)_", page, re.I):
            raise ValueError("Sensitive input.")
        with args.output.open("x", encoding="utf-8") as file:
            file.write(page)
    except FileExistsError:
        parser.error("File exists. Choose a new HTML filename.")
    except (OSError, ValueError, ArithmeticError, AttributeError, LookupError, TypeError, RecursionError):
        parser.error("Unable to render. Check the snapshot, book keys and output location.")
    print(f"Saved {args.output} · {label}")


if __name__ == "__main__":
    main()
