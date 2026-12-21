"""Render one NBA snapshot as an offline, script-free HTML comparison."""
import argparse
import json
import math
import sys
from decimal import Decimal
from html import escape
from pathlib import Path
from string import Template

ASSETS = Path(__file__).resolve().parents[1] / "assets"
SIDES = ("away", "home")


sys.dont_write_bytecode = True
from snapshot import age_text, book_rows, flags, instant, select


def stamp(date):
    return date.strftime("%d %b %Y · %H:%M:%S UTC")


def american(raw):
    # Match Dino's priceStrings: format float64 to three places, then round half away from zero.
    value = float(f"{float(raw):.3f}")
    if value <= 1:
        return "Unavailable"
    us = (value - 1) * 100 if value >= 2 else -100 / (value - 1)
    return f"{math.copysign(math.floor(abs(us) + .5), us):+.0f}"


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
    for note in source["notes"]:
        coverage.append("Source note · " + escape(note))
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ASSETS / "nba.json")
    parser.add_argument("--output", type=Path, required=True)
    flags(parser, nba=True)
    args = parser.parse_args()
    try:
        if args.output.suffix.lower() != ".html":
            raise ValueError("Choose an unused .html output path.")
        data = json.loads(args.input.read_text(encoding="utf-8"))
        page = render(data, args.input.resolve() == ASSETS / "nba.json", args.event, args.books, args.max_age_minutes)
        with args.output.open("x", encoding="utf-8") as f:
            f.write(page)
    except (OSError, ValueError, OverflowError, AttributeError, KeyError, TypeError) as error:
        parser.error(str(error))
    print(f"Saved {args.output} · Offline · 0 credits")


if __name__ == "__main__":
    main()
