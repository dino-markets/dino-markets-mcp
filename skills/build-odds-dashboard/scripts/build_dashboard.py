"""Render one NBA snapshot as an offline, interactive HTML comparison."""
import argparse
import json
import re
import sys
from decimal import Decimal
from html import escape
from pathlib import Path
from string import Template

ASSETS = Path(__file__).resolve().parents[1] / "assets"
SIDES = ("away", "home")


sys.dont_write_bytecode = True
from snapshot import age_text, book_rows, instant, select
from market_data import american, normalize


def stamp(date):
    return date.strftime("%d %b %Y · %H:%M:%S UTC")


def render(data, bundled=False, event=None, books=None, max_age=60):
    source = select(data, "nba", event, books, max_age)
    game = source["events"][0]
    selected = book_rows(game, source)
    rows, gaps = [], []
    coverage = []
    total_books = len(game.get("books") or [])
    if not books and total_books > 2:
        coverage.append(f"Selected from {total_books} entries by shared outcome coverage, sportsbook status, newest update and book key.")
    if source["partial"]:
        coverage.append("Partial coverage. The source has another page or omitted rows.")
    if source["notes"]:
        coverage.append("The export contains source notes. Review the original file for details.")
    missing = 0
    for row in selected:
        name = escape(row["name"])
        if row["book"] and row["book"] != row["name"]:
            name += f' <small>{escape(row["book"])}</small>'
        updated = stamp(row["updated_at"]) if row["updated_at"] else "Update unknown"
        updated += "<br>" + age_text(row["age_seconds"]) + " · " + row["status"]
        prices = []
        cells = []
        for side in SIDES:
            dec = row["prices"][side]
            prices.append(dec)
            if dec is None:
                missing += 1
                reason = row["reasons"][side]
                cells.append(f'<td class="missing">Unavailable<small>{reason}</small></td>')
            else:
                valid = [Decimal(r["prices"][side]) for r in selected if r["prices"][side]]
                leader = ""
                if len(valid) == 2 and Decimal(dec) == max(valid):
                    leader = "<small>" + ("Tie" if valid[0] == valid[1] else "Highest shown") + "</small>"
                us = american(dec)
                cells.append(f'<td><span class="decimal">{dec}</span><span class="american">{us}</span>{leader}</td>')
        rows.append(f'<tr><th scope="row">{name}<small>{updated}</small></th>{"".join(cells)}</tr>')
        if all(prices):
            values = [100 / Decimal(p) for p in prices]
            total = sum(values)
            ratio = 100 * values[0] / total
            gaps.append(f'<section><h3>{name}</h3><div class="track" aria-hidden="true"><div style="width:{ratio:.4f}%"></div></div>'
                        f'<div class="split"><span>Away {ratio:.1f}%</span><span>Home {100-ratio:.1f}%</span></div>'
                        f'<p>Overround <strong>{total-100:+.2f}%</strong></p></section>')
        else:
            gaps.append(f'<section><h3>{name}</h3><p>Both prices are needed for a split.</p></section>')
    if not rows:
        rows.append('<tr><td colspan="3" class="missing">No sportsbook prices in this snapshot.</td></tr>')
    if len(selected) == 2:
        count = f"2 of 2 books · {missing} missing " + ("price" if missing == 1 else "prices")
        if not any(all(r["prices"][side] for r in selected) for side in SIDES):
            coverage.insert(0, "No outcome has two usable prices.")
    else:
        count = f"{len(selected)} of 2 books · No head-to-head comparison"
    if not rows or not any(all(r["prices"].values()) for r in selected):
        coverage.insert(0, "No complete two-sided market.")
    return Template((ASSETS / "dashboard.html").read_text(encoding="utf-8")).substitute(
        source="Demo data · Synthetic" if bundled or source["sample"] else "Supplied snapshot",
        event=escape(game["id"]), away=escape(game["away"]["name"]), home=escape(game["home"]["name"]),
        start=stamp(instant(game["start_time"])), snapshot=stamp(source["as_of"]),
        rows="".join(rows), splits="".join(gaps), count=count,
        coverage=" ".join(coverage), window=max_age)


def load(path):
    if not path.is_file():
        raise ValueError("Supply a regular JSON file.")
    limit = 64 * 1024 * 1024
    with path.open("rb") as f:
        raw = f.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Use a smaller export (64 MiB maximum per file).")
    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object.")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="Saved odds response. Defaults to a fictional example.")
    parser.add_argument("--history", type=Path, help="Optional main-line history for the same event.")
    parser.add_argument("--output", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--simple", action="store_true", help="Script-free two-book moneyline sheet.")
    mode.add_argument("--interactive", action="store_true", help="Interactive comparison (default).")
    parser.add_argument("--event", help="Exact event ID, required for multiple NBA games.")
    parser.add_argument("--books", help="Comma-separated sportsbook keys to include.")
    parser.add_argument("--max-age-minutes", "--max-age", type=int, default=60, help="Age limit at capture.")
    args = parser.parse_args()
    if args.history and (args.simple or not args.input):
        parser.error("--history needs --input and interactive mode.")
    try:
        if args.output.suffix.lower() != ".html":
            raise ValueError("Choose an unused .html output path.")
        if args.simple:
            path = args.input or ASSETS / "nba.json"
            page = render(load(path), path.resolve() == ASSETS / "nba.json",
                          args.event, args.books, args.max_age_minutes)
        else:
            import interactive
            data = load(args.input or ASSETS / "demo-prices.json")
            history = args.history if args.input else ASSETS / "demo-history.json"
            db, archive = normalize(data, load(history) if history else None, event=args.event,
                                    books=args.books, max_age=args.max_age_minutes)
            if args.books:
                db["defaults"] = list(db["books"])[:4]
            page = interactive.render(db, archive, args.max_age_minutes)
        if re.search(r"dino_(live|test)_", page, re.I):
            raise ValueError("Remove sensitive data from the input.")
        with args.output.open("x", encoding="utf-8") as f:
            f.write(page)
    except (OSError, ValueError, OverflowError, AttributeError, KeyError, TypeError, RecursionError) as error:
        # Never echo untrusted provider notes, raw IDs, timestamps or credentials.
        message = str(error).split(" Source note:", 1)[0].split(" Available events include ", 1)[0]
        if not isinstance(error, ValueError) or re.search(r"dino_(live|test)_|[\x00-\x1f]", message, re.I):
            message = "Unable to render. Check input files and choose a new writable HTML path."
        elif message.startswith("Invalid isoformat string"):
            message = "Invalid timestamp in the input file."
        parser.error(message)
    print(f"Saved {args.output} · Offline · 0 credits")


if __name__ == "__main__":
    main()
