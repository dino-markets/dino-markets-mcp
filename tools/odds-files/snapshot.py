"""Local /v2 and MCP file validation, adapted from the standalone skills."""
from datetime import datetime, timezone
import json
import re

# Dino registry exchange.go and books.json. Also honor explicit non-sportsbook types.
NON_BOOKS = frozenset("betfair betfair_ex_eu betfair_ex_uk fanaticsmarkets kalshi limitless matchbook "
                      "polymarket polymarket_us polymarketus smarkets".split())
SUMMARY = ("Best-price summary only. This comparison needs per-book rows (view=books) "
           "for the selected game and books. No new request was made.")


def flags(parser, nba=False):
    parser.add_argument("--event", metavar="ID", help="Exact event ID. " + (
        "Required for multiple NBA games." if nba else "Defaults to separate tables for all EPL fixtures."))
    parser.add_argument("--books", metavar="KEY,KEY", help="Comma-separated book keys in display order. " + (
        "Choose one or two. Defaults to up to two books." if nba else "Defaults to all books."))
    parser.add_argument("--max-age-minutes", default=60, type=int, metavar="N",
                        help="Exclude updates older than N minutes at snapshot time (default 60).")


def instant(value):
    if not isinstance(value, str):
        raise ValueError("Missing timestamp")
    # Earlier Python 3.9 releases only support 3 or 6 fractional digits.
    value = re.sub(r"(?<=:\d\d)\.(\d+)(?=Z|[+-])", lambda m: "." + (m[1]+"000000")[:6], value)
    date = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if date.tzinfo is None:
        raise ValueError("Timestamps must include a time zone")
    return date.astimezone(timezone.utc)


def clean(value):
    return " ".join(value.split()) if isinstance(value, str) else ""


def unwrap(data):
    """Accept JSON-RPC, MCP CallToolResult, structured content or a single text result."""
    notes = []
    partial = sample = False
    for _ in range(5):
        if not isinstance(data, dict):
            break
        if data.get("isError") or data.get("error"):
            raise ValueError("The supplied response reports an error. No new request was made.")
        partial = partial or bool(data.get("partial") or data.get("next_cursor"))
        sample = sample or data.get("sample") is True
        for key in ("note", "usage_note", "notes"):
            values = data.get(key)
            for value in (values if isinstance(values, list) else [values]):
                line = clean(value)
                if line and line not in notes:
                    notes.append(line)
        # /v2/events/{id}/odds returns one event. Preserve all envelope metadata.
        if "event" in data and "events" not in data and isinstance(data["event"], dict):
            data = dict(data, events=[data["event"]])
        if "events" in data or data.get("view") in ("best", "summary", "best_price", "best_prices"):
            return (dict(data, partial=True) if partial else data), notes, sample
        if isinstance(data.get("structuredContent"), dict):
            data = data["structuredContent"]
        elif isinstance(data.get("result"), dict):
            data = data["result"]
        elif isinstance(data.get("content"), list):
            parts = [p.get("text") for p in data["content"] if isinstance(p, dict) and p.get("type") == "text"]
            if len(parts) != 1 or not isinstance(parts[0], str):
                raise ValueError("Expected one JSON text response or MCP structuredContent.")
            data = json.loads(parts[0])
        elif "best" in data or "comparison" in data or "summary" in data:
            raise ValueError(SUMMARY)
        else:
            break
    raise ValueError("Expected a full odds snapshot with events and per-book rows.")


def select(raw, league, event_id=None, books=None, max_age=60):
    if max_age < 0:
        raise ValueError("--max-age-minutes must be nonnegative.")
    requested = None
    if books is not None:
        requested = [b.strip().lower() for b in books.split(",")]
        if not all(requested) or len(requested) != len(set(requested)):
            raise ValueError("--books requires distinct, nonempty book keys.")
        if league == "nba" and len(requested) > 2:
            raise ValueError("Choose one or two sportsbook keys with --books.")
    data, notes, sample = unwrap(raw)
    events = data.get("events")
    detail = (" Source note: " + " ".join(notes)) if notes else ""
    if events == [] or ("events" in data and events is None):
        raise ValueError("No events in this snapshot. Check the original filters. No new request was made." + detail)
    if data.get("view") in ("best", "summary", "best_price", "best_prices"):
        raise ValueError(SUMMARY + detail)
    if not isinstance(events, list) or not all(isinstance(e, dict) for e in events):
        raise ValueError("Expected an events array.")
    if event_id is not None:
        events = [e for e in events if e.get("id") == event_id]
        if not events:
            raise ValueError("Requested event ID absent from this snapshot. No other game was substituted." + detail)
    if any(("markets" in e or "best" in e or "summary" in e or "comparison" in e)
           and not (isinstance(e.get("books"), list) and e["books"]) for e in events):
        raise ValueError(SUMMARY + detail)
    if any("books" not in e for e in events) and any("best-price view" in line.lower() for line in notes):
        raise ValueError(SUMMARY + detail)
    if not all(clean(e.get("id")) for e in events) or len(set(e["id"] for e in events)) != len(events):
        raise ValueError("Missing or duplicate event ID. Select a unique event with --event ID.")
    if league == "nba" and len(events) > 1:
        choices = ", ".join(clean(e["id"]) + " (" + clean(e.get("start_time")) + ")" for e in events[:10])
        raise ValueError("Multiple games. Use --event ID. Available events include " + choices)
    sport = "basketball" if league == "nba" else "soccer"
    for event in events:
        if (event.get("league"), event.get("sport"), event.get("kind")) != (league, sport, "game"):
            raise ValueError(f"Expected {league.upper()} game data. Select a matching event with --event ID.")
        teams = [event.get(side) for side in ("home", "away")]
        if not all(isinstance(t, dict) and clean(t.get("id")) and clean(t.get("name")) for t in teams) or teams[0]["id"] == teams[1]["id"]:
            raise ValueError("Expected team names and distinct home and away participant IDs.")
        if clean(teams[0]["name"]).casefold() == clean(teams[1]["name"]).casefold():
            raise ValueError("Indistinguishable home and away team names.")
        if "participants" in event:
            people = event["participants"]
            if not isinstance(people, list) or any(not isinstance(p, dict) for p in people):
                raise ValueError("Expected an array of participants.")
            for role in ("home", "away"):
                paired = [p for p in people if p.get("role") == role]
                if (len(paired) != 1 or paired[0].get("id") != event[role]["id"]
                        or clean(paired[0].get("name")) != clean(event[role]["name"])):
                    raise ValueError("Participants disagree with the team's name, role or ID.")
        instant(event.get("start_time"))
        if "books" not in event:
            raise ValueError("Missing per-book rows. Use a full odds response with view=books." + detail)
        if event["books"] is not None and not isinstance(event["books"], list):
            raise ValueError("Expected an array of books or an empty list.")
    return dict(as_of=instant(data.get("as_of")), events=events, requested=requested, sample=sample,
                notes=notes, partial=bool(data.get("next_cursor") or data.get("partial")), max_age_minutes=max_age)


def age_text(seconds):
    if seconds is None:
        return "Age unknown"
    seconds = int(seconds)
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, seconds = divmod(rem, 60)
    if days:
        return f"{days}d {hours}h old"
    if hours:
        return f"{hours}h {minutes}m old"
    return f"{minutes}m {seconds}s old"


def price(outcomes, side, identity):
    matches = [o for o in outcomes if o.get("side") == side]
    if not matches:
        return None, "Missing price"
    if len(matches) != 1 or matches[0].get("participant_id", "") != identity:
        return None, "Ambiguous outcome"
    value = matches[0].get("price")
    if value is None:
        return None, "Missing price"
    raw = str(value)
    if not re.fullmatch(r"[0-9]{1,8}(?:\.[0-9]{1,10})?", raw) or not 1 < float(raw) <= 1e6:
        return None, "Invalid price"
    return raw, None


def event_issue(event, at):
    status = event.get("status")
    if (status not in ("scheduled", "live") or event.get("ended_at") is not None
            or event.get("result") is not None or event.get("replaced_by") is not None):
        return "Closed or unsupported event"
    if event.get("live") is not (status == "live"):
        return "Inconsistent live status"
    if status == "scheduled" and instant(event["start_time"]) <= at:
        return "Scheduled start has passed"
    return None


def require_current(source, game, rows, now=None):
    """Current intent must never fall back to examples, historic data or empty rows."""
    now = now or datetime.now(timezone.utc)
    if source["sample"]:
        raise ValueError("A fictional example cannot supply current prices.")
    window = min(60, source["max_age_minutes"]) * 60
    age = (now - source["as_of"]).total_seconds()
    if age < 0 or age > window:
        raise ValueError("Capture is outside the current window. Use a fresh export or review it as historical data.")
    issue = event_issue(game, now)
    if issue:
        raise ValueError(issue + ". Use an active game.")
    if not any(any(r["prices"].values()) for r in rows):
        raise ValueError("No eligible sportsbook quotes. Check book coverage and freshness.")
    if any((now - r["updated_at"]).total_seconds() > window for r in rows if any(r["prices"].values())):
        raise ValueError("Some eligible quotes have since expired. Supply a fresh export or review the saved snapshot.")


def read_book(event, key, matches, as_of, max_age):
    nba = event["league"] == "nba"
    sides = ("away", "home") if nba else ("home", "draw", "away")
    row = dict(book=key, name=key or "Unnamed book", updated_at=None, age_seconds=None,
               prices={}, reasons={}, status="Unavailable", sportsbook=False)

    def gap(reason):
        row.update(status=reason, reasons=dict.fromkeys(sides, reason), prices=dict.fromkeys(sides))
        return row

    if not matches:
        return gap("Book absent from snapshot")
    if not key or len(matches) != 1:
        return gap("Missing or duplicate book key")
    book = matches[0]
    row["name"] = clean(book.get("name")) or key
    if key in NON_BOOKS or any(book.get(k, "sportsbook") not in ("sportsbook", "book") for k in ("kind", "type")):
        return gap("Not a sportsbook")
    row["sportsbook"] = True
    issue = event_issue(event, as_of)
    if issue:
        return gap(issue)
    markets = book.get("markets")
    target = "moneyline" if nba else "moneyline_3way"
    markets = [m for m in (markets if isinstance(markets, list) else []) if isinstance(m, dict)
               and m.get("key") == target and m.get("period") == "game" and m.get("line", 1) is None
               and m.get("main") is True and not m.get("player") and not m.get("team")]
    if not markets:
        return gap("Missing full-game moneyline" if nba else "Missing full-time 1X2 market")
    if len(markets) > 1:
        return gap("Ambiguous market")
    market = markets[0]
    state = market.get("paused")
    status = "Paused" if state is True else "Unknown status" if state is not False else ""
    try:
        update = instant(market.get("updated_at"))
    except (OverflowError, ValueError):
        return gap((status + " · " if status else "") + "Invalid update time")
    row["updated_at"] = update
    if update > as_of:
        return gap((status + " · " if status else "") + "Update after snapshot")
    age = (as_of - update).total_seconds()
    row["age_seconds"] = age
    if age > max_age * 60:
        status = (status + " · " if status else "") + "Stale"
    if status:
        return gap(status)
    offered = market.get("outcomes")
    if not isinstance(offered, list) or any(not isinstance(o, dict) or o.get("market_id")
            or o.get("point") is not None or o.get("side") not in sides for o in offered):
        return gap("Unexpected market outcome")
    names = {clean(event[side]["name"]): side for side in ("home", "away")}
    if any(names.get(clean(o.get("name")), o["side"]) != o["side"] for o in offered):
        return gap("Conflicting team and outcome side")
    if any(o.get("result") for o in offered):
        return gap("Settled market")
    for side in sides:
        identity = None if side == "draw" else event[side]["id"]
        row["prices"][side], row["reasons"][side] = price(offered, side, identity)
    row["status"] = "Available" if all(row["prices"].values()) else (
        "Partial" if any(row["prices"].values()) else "Unavailable")
    return row


def book_rows(event, source):
    index = {}
    for book in event["books"] or []:
        if not isinstance(book, dict):
            book = {}
        index.setdefault(clean(book.get("key")).lower(), []).append(book)
    keys = source["requested"] or list(index)
    rows = [read_book(event, k, index.get(k), source["as_of"], source["max_age_minutes"]) for k in keys]
    if event["league"] == "nba" and not source["requested"] and len(rows) > 2:
        def preference(row):
            return (-sum(bool(v) for v in row["prices"].values()), not row["sportsbook"],
                    row["age_seconds"] if row["age_seconds"] is not None else float("inf"), row["book"])
        ordered = sorted(rows, key=preference)
        # With partial markets, prefer a pair that can actually be compared on at least one side.
        by_side = {side: [r for r in ordered if r["prices"][side]][:2] for side in ("home", "away")}
        pairs = [pair for pair in by_side.values() if len(pair) == 2]
        rows = min(pairs, key=lambda pair: tuple(map(preference, pair))) if pairs else ordered[:2]
    return rows
