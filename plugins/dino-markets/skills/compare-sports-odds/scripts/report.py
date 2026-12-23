#!/usr/bin/env python3
"""Compare EPL game 1X2 prices in one local snapshot. Python 3.9+."""
import argparse
import sys
from datetime import timezone
from html import escape
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

SAMPLE = Path(__file__).resolve().parents[1] / "assets" / "epl.json"


sys.dont_write_bytecode = True
from snapshot import age_text, book_rows, flags, instant, select


def compare(event, source, tz):
    home, away = event["home"], event["away"]
    books = book_rows(event, source)
    comparison = []
    for side, team in [("home", home), ("draw", {"name": "Draw"}), ("away", away)]:
        offers = []
        for row in books:
            raw = row["prices"][side]
            stamp = row["updated_at"]
            offer = dict(book=row["book"], name=row["name"], price=float(raw) if raw else None,
                         updated_at=stamp.astimezone(tz).isoformat() if stamp else None,
                         age_seconds=row["age_seconds"], status=row["status"])
            if raw is None:
                offer["reason"] = row["reasons"][side]
            offers.append(offer)
        prices = [o["price"] for o in offers if o["price"] is not None]
        highest = max(prices) if len(prices) >= 2 else None
        winners = [o["book"] for o in offers if highest is not None and o["price"] == highest]
        comparison.append(dict(side=side, name=team["name"], offers=offers,
                               highest_price=highest, best_books=winners))
    return dict(id=event["id"], start_time=instant(event["start_time"]).astimezone(tz).isoformat(),
                home=home["name"], away=away["name"], comparison=comparison)


def cell(text):
    plain = escape(" ".join(str(text).split()))
    return re.sub(r"[|\\*~_`\[\]]", lambda m: f"&#{ord(m[0])};", plain)


def formatted(offer, row):
    if offer["price"] is None:
        return offer["reason"]
    value = str(offer["price"])
    if len(value.partition(".")[-1]) < 3:
        value = f"{offer['price']:.3f}"
    return f"**{value}**" if offer["book"] in row["best_books"] else value


def leader(labels):
    if not labels:
        return "Insufficient quotes"
    return ("Tie · " if len(labels) > 1 else "") + ", ".join(labels)


def markdown(data):
    label = "Fictional example" if data["sample"] else "Supplied snapshot"
    print(f"# EPL full-time 1X2 · {label}\n")
    print("These prices describe a snapshot. Current availability is unverified.\n")
    print(f"Snapshot {data['as_of']} · {data['timezone']} · Decimal odds\n")
    print(f"Quote ages are measured at snapshot time. Updates older than {data['max_age_minutes']} minutes are stale and excluded.\n")
    for note in data["notes"]:
        print(f"Source note · {cell(note)}\n")
    if data["partial"]:
        print("Partial snapshot. Additional rows may be missing.\n")
    for event in data["events"]:
        print(f"## {cell(event['home'])} v {cell(event['away'])}\n")
        print(f"Kickoff {event['start_time']} · Event {cell(event['id'])}\n")
        rows = event["comparison"]
        names = [cell(o["name"]) for o in rows[0]["offers"]]
        labels = [name if names.count(name) == 1 else f"{name} ({cell(offer['book'])})"
                  for name, offer in zip(names, rows[0]["offers"])]
        if not names:
            print("No sportsbook prices in this snapshot. No comparison is possible.\n")
            continue
        if len(names) > 5:
            print("| Sportsbook | Home | Draw | Away | Last update | Age at snapshot |")
            print("|---|---:|---:|---:|---|---|")
            for i, label in enumerate(labels):
                offers = [row["offers"][i] for row in rows]
                values = [formatted(offer, row) for offer, row in zip(offers, rows)]
                print("| " + " | ".join([label, *values, offers[0]["updated_at"] or "Unknown",
                                          age_text(offers[0]["age_seconds"])]) + " |")
            print()
            for row in rows:
                winners = [k for k, o in zip(labels, row["offers"]) if o["book"] in row["best_books"]]
                print(f"- {row['side'].title()} · Highest observed · {leader(winners)}")
            print()
            continue
        print("| " + " | ".join(["Full-time result", *labels, "Highest observed"]) + " |")
        print("|" + "---|" + "---:|" * len(labels) + "---|")
        for row in rows:
            title = "Draw" if row["side"] == "draw" else f"{row['side'].title()} · {cell(row['name'])}"
            prices, leaders = [], []
            for label, offer in zip(labels, row["offers"]):
                prices.append(formatted(offer, row))
                if offer["book"] in row["best_books"]:
                    leaders.append(label)
            top = leader(leaders)
            print("| " + " | ".join([title, *prices, top]) + " |")
        print()
        for label, offer in zip(labels, rows[0]["offers"]):
            print(f"- {label} · Last update {offer['updated_at'] or 'unknown'} · {age_text(offer['age_seconds'])} · {offer['status']}")
        print()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", nargs="?", type=Path, default=SAMPLE)
    flags(parser)
    parser.add_argument("--timezone", default="UTC", help="IANA time zone")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        tz = timezone.utc if args.timezone == "UTC" else ZoneInfo(args.timezone)
        raw = json.loads(args.file.read_text(encoding="utf-8"))
        source = select(raw, "epl", args.event, args.books, args.max_age_minutes)
        result = dict(sample=source["sample"] or args.file.resolve() == SAMPLE,
                      partial=source["partial"], timezone=args.timezone, notes=source["notes"],
                      max_age_minutes=args.max_age_minutes, as_of=source["as_of"].astimezone(tz).isoformat(),
                      events=[compare(e, source, tz) for e in source["events"]])
    except (ValueError, KeyError, TypeError, AttributeError, OSError, OverflowError, ZoneInfoNotFoundError) as err:
        parser.error(f"Invalid snapshot or timezone ({err})")
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        markdown(result)


if __name__ == "__main__":
    main()
