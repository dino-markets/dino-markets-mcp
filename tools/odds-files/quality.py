"""Diagnostics for a single per-book file, including partial and historical captures."""

from collections import Counter
from datetime import datetime, timezone
import snapshot as snap

_LEAGUES = {"nba": "moneyline", "epl": "moneyline_3way"}


def _stamp(t):
    return t.isoformat().replace("+00:00", "Z") if t else None


def _index(event):
    index = {}
    for book in event.get("books") or []:
        if not isinstance(book, dict):
            book = {}
        index.setdefault(snap.clean(book.get("key")).lower(), []).append(book)
    return index


def _all_books(event, source, keys=None):
    index = _index(event)
    return [
        snap.read_book(event, key, index.get(key, []), source["as_of"], source["max_age_minutes"])
        for key in (keys or list(index))
    ]


def capture_status(instant, age, sample):
    if sample:
        return "fictional"
    seconds = (datetime.now(timezone.utc) - instant).total_seconds()
    if seconds < 0:
        return "future timestamp"
    return "historical" if seconds > min(age, 60) * 60 else "recent capture"


def _advice(reason):
    if reason in ("Closed or unsupported event", "Inconsistent live status", "Scheduled start has passed"):
        return "Check the event status at capture and supply a snapshot from an active period."
    if "old" in reason or "Stale" in reason:
        return "Use a more recent observation for this market."
    if "time" in reason or "after snapshot" in reason:
        return "Check the quote timestamp and time zone against as_of."
    if reason == "Paused":
        return "Exclude until the book publishes an active quote."
    if "sportsbook" in reason:
        return "Keep prediction markets and exchanges separate."
    if "market" in reason or "game" in reason or "moneyline" in reason:
        return "Use one main market for the full game without a line."
    if "book" in reason:
        return "Check book IDs and remove duplicates."
    if "status" in reason:
        return "Include a boolean paused field."
    if "price" in reason:
        return "Check decimal price and missing sides. Leave gaps empty."
    return "Verify one outcome per side with matching participant IDs."


def _check_export(game, event, league, age, capture, result, add):
    """Check common h2h files without inferring participant IDs, market status or live eligibility."""
    if game.get("sport_key") != ("basketball_nba" if league == "nba" else "soccer_epl"):
        add("League mismatch", "Check sport_key for the chosen league.", event)
        return
    result["events"] += 1
    home, away = (snap.clean(game.get(k)) for k in ("home_team", "away_team"))
    if not home or not away or len({home, away, "Draw"}) != 3:
        add("Missing or conflicting teams", "Check home_team and away_team.", event)
        return
    expected = {home: "home", away: "away"}
    if league == "epl":
        expected["Draw"] = "draw"
    try:
        snap.instant(game.get("commence_time"))
    except (ValueError, OverflowError):
        add("Invalid start time", "Supply commence_time with a time zone.", event)
    books = game.get("bookmakers")
    if not isinstance(books, list) or not books or not all(isinstance(b, dict) for b in books):
        add("Missing or invalid book rows", "Supply a bookmakers array for this game.", event)
        return
    counts = Counter(snap.clean(b.get("key")).lower() for b in books)
    valid_sides = Counter()
    for book in books:
        key = snap.clean(book.get("key")).lower()
        if key in snap.NON_BOOKS or any(
            book.get(k, "sportsbook") not in ("sportsbook", "book") for k in ("kind", "type")
        ):
            result["excluded"] += 1
            add("Not a sportsbook", "Keep exchanges separate.", event, key)
            continue
        result["books"] += 1
        result["expected"] += len(expected)
        if not key or counts[key] != 1:
            if counts[key]:
                result["excluded"] += 1
                add(
                    "Missing or duplicate book key",
                    "Check repeated bookmaker keys in this event.",
                    event,
                    key,
                )
                counts[key] = 0
            continue
        markets = book.get("markets")
        valid = (
            [m for m in markets if isinstance(m, dict) and m.get("key") == "h2h"]
            if isinstance(markets, list)
            else []
        )
        if len(valid) != 1:
            add("Missing or duplicate h2h", "Use one full-game h2h market.", event, key)
            continue
        market = valid[0]
        if (market.get("period", "game") != "game" or market.get("main", True) is not True
                or market.get("line") is not None or market.get("result") is not None):
            add("Unexpected h2h terms", "Require one unsettled full-game market without a line.", event, key)
            continue
        try:
            updated = snap.instant(market.get("last_update", book.get("last_update")))
        except (ValueError, OverflowError):
            add("Invalid update time", "Supply last_update with a time zone.", event, key)
            continue
        stamp = _stamp(updated)
        reason = (
            "Paused"
            if market.get("paused", False) is not False
            else "Update after snapshot"
            if updated > capture
            else "Stale"
            if (capture - updated).total_seconds() > age * 60
            else None
        )
        if reason:
            add(reason, _advice(reason), event, key, updated=stamp)
        offers = market.get("outcomes")
        if not isinstance(offers, list) or any(
            not isinstance(o, dict)
            or snap.clean(o.get("name")) not in expected
            or o.get("point") is not None or o.get("result") is not None
            for o in offers
        ):
            add("Unexpected outcome", "Check names, draw and market type.", event, key, updated=stamp)
            continue
        complete = True
        for name, side in expected.items():
            values = [
                {"side": side, "price": o.get("price")} for o in offers if snap.clean(o.get("name")) == name
            ]
            _, problem = snap.price(values, side, "")
            if problem:
                complete = False
                add(problem, "Supply one decimal price per expected outcome.", event, key, side, stamp)
            elif not reason:
                valid_sides[side] += 1
                result["eligible"] += 1
        if complete and not reason:
            result["complete"] += 1
    for side in expected.values():
        if valid_sides[side] < 2:
            add("Insufficient quotes", "Compare only with two distinct eligible books.", event, side=side)


def quality(raw, league, age):
    rows = []
    result = dict(
        sample=raw.get("sample") is True,
        league=league,
        market=_LEAGUES[league],
        as_of=None,
        events=0,
        books=0,
        complete=0,
        eligible=0,
        expected=0,
        excluded=0,
        partial=False,
        current_eligible=0,
        capture_status="unknown",
        max_age_minutes=age,
        rows=rows,
    )

    def add(issue, fix, event="", book="", side="", updated=None):
        rows.append(dict(issue=issue, event=event, book=book, side=side, updated_at=updated, action=fix))

    try:
        data, _, result["sample"] = snap.unwrap(raw)
    except (ValueError, TypeError, RecursionError):
        add("Unrecognized response", "Supply one full odds response with as_of, events and books.")
        return result
    if data.get("view") in ("best", "summary", "best_price", "best_prices"):
        add("Summary only", "Use view=books. Per-book rows cannot be recovered from a summary.")
        return result
    if data.get("partial") or data.get("next_cursor"):
        result["partial"] = True
        add("Partial file", "Include all intended pages before comparing coverage.")
    try:
        capture = snap.instant(data.get("as_of"))
        result["as_of"] = _stamp(capture)
        result["capture_status"] = capture_status(capture, age, result["sample"])
        if result["capture_status"] == "future timestamp":
            add("Future capture", "Check as_of and the system clock. Do not use as current prices.")
        if result["capture_status"] == "historical":
            add(
                "Historical file",
                "Use only for dated analysis. Obtain a fresh export before quoting current prices.",
            )
    except (ValueError, OverflowError):
        add("Missing or invalid capture time", "Set as_of with a date, time and UTC offset.")
    events = data.get("events")
    if not isinstance(events, list) or not events:
        add("No events", "Check the filters and supply a populated events array.")
        return result
    ids = Counter(snap.clean(e.get("id")) for e in events if isinstance(e, dict))
    if any(isinstance(e, dict) and "bookmakers" in e for e in events):
        result["diagnostic_only"] = True
        if data.get("odds_format") != "decimal" or any(
            isinstance(e, dict) and "books" in e for e in events
        ):
            add("Check JSON envelope", "Use odds_format set to decimal and only bookmaker h2h records.")
            return result
    for index, game in enumerate(events, 1):
        ident = snap.clean(game.get("id")) if isinstance(game, dict) else ""
        event = ident or f"Row {index}"
        valid_id = bool(ident and ids[ident] == 1)
        if not valid_id:
            add("Missing or duplicate event ID", "Use a unique event ID for each game.", event)
        if not isinstance(game, dict):
            continue
        if result.get("diagnostic_only"):
            if result["as_of"] and valid_id:
                _check_export(game, event, league, age, capture, result, add)
            continue
        if game.get("league") != league:
            add("League mismatch", "Choose the matching league or split the export.", event)
            continue
        result["events"] += 1
        if not isinstance(game.get("books"), list) or not game["books"]:
            add("No book rows", "Provide full book rows for this fixture.", event)
        if not result["as_of"] or not valid_id:
            continue
        try:
            src = snap.select(dict(as_of=data.get("as_of"), events=[game]), league, None, None, age)
        except (ValueError, TypeError, OverflowError):
            add("Invalid fixture", "Check team IDs, names, fixture time and full book rows.", event)
            continue
        valid = Counter()
        now = datetime.now(timezone.utc)
        open_now = result["capture_status"] == "recent capture" and not snap.event_issue(game, now)
        if not open_now and result["capture_status"] == "recent capture":
            add("Inactive event", "Check current status before using this game.", event)
        for b in _all_books(game, src):
            if b["status"] in ("Not a sportsbook", "Missing or duplicate book key"):
                result["excluded"] += 1
                add(b["status"], _advice(b["status"]), event, b["book"])
                continue
            result["books"] += 1
            result["expected"] += len(b["prices"])
            if b["status"] == "Available":
                result["complete"] += 1
            for side, value in b["prices"].items():
                if value:
                    valid[side] += 1
                    result["eligible"] += 1
                    if open_now and (now - b["updated_at"]).total_seconds() <= min(age, 60) * 60:
                        result["current_eligible"] += 1
            reasons = set(b["reasons"].values())
            if len(reasons) == 1 and None not in reasons:
                add(
                    b["status"] if b["status"] != "Unavailable" else next(iter(reasons)),
                    _advice(next(iter(reasons))),
                    event,
                    b["book"],
                    updated=_stamp(b["updated_at"]),
                )
            else:
                for side, reason in b["reasons"].items():
                    if reason:
                        add(reason, _advice(reason), event, b["book"], side, _stamp(b["updated_at"]))
        for side in ["home", "draw", "away"] if league == "epl" else ["home", "away"]:
            if valid[side] < 2:
                add(
                    "Insufficient quotes",
                    "Compare only with two distinct eligible books.",
                    event,
                    side=side,
                )
    return result
