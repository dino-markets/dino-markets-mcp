"""Convert saved Dino v2 quotes and main-line changes to the portable board's data model."""
from collections import Counter, defaultdict
from decimal import Decimal
import math
import re

from current import COVERAGE_NOTE
from snapshot import clean, event_issue, instant, select

PERIODS = {"game": "Full game", "h1": "First half", "h2": "Second half",
           "q1": "1st quarter", "q2": "2nd quarter", "q3": "3rd quarter", "q4": "4th quarter"}
GAME = {"moneyline": "Moneyline", "spread": "Spread", "total": "Total",
        "team_total": "Team totals", "moneyline_3way": "Three-way moneyline"}
STATS = ("points", "rebounds", "assists", "threes", "points_rebounds_assists",
         "points_rebounds", "points_assists", "rebounds_assists")
PROPS = {"player_" + stat: stat.replace("_", " + ").capitalize() for stat in STATS}
ALTS = {key + "_alternate": label + " · Alt" for key, label in PROPS.items()}
YES_NO = {"player_double_double": "Double-double", "player_triple_double": "Triple-double",
          "player_first_basket": "First basket"}
LAY = {k + "_lay": GAME[k] + " · Lay" for k in ("moneyline", "spread", "total")}
GROUPS = {"Game": GAME, "Players": {**PROPS, **YES_NO}, "Player alternates": ALTS, "Exchange lay": LAY}
NAMES = {k: title for section in GROUPS.values() for k, title in section.items()}
EXCHANGES = {"betfair", "betfair_ex_eu", "betfair_ex_uk", "matchbook", "smarkets"}
PREDICTIONS = {"fanaticsmarkets", "kalshi", "limitless", "polymarket", "polymarket_us", "polymarketus"}


class NoEligiblePrices(ValueError):
    """Safe validation error containing only counts and the configured age limit."""


def _label(value):
    text = clean(value)
    if (not text or len(text) > 160 or re.search(r"[<>|\x00-\x1f\ud800-\udfff]", text)
            or re.search("dino_(live|test)_", text, re.I)):
        raise ValueError("Invalid or sensitive label in the supplied data.")
    return text


def _book_key(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", value):
        raise ValueError("Expected a Dino book key.")
    return _label(value)


def _venue(book, key):
    kind = book.get("type", book.get("kind", "sportsbook"))
    if key in EXCHANGES or kind in ("exchange", "betting_exchange"):
        return "Exchanges"
    if key in PREDICTIONS or kind in ("prediction", "prediction_market"):
        return "Prediction"
    if kind in ("sportsbook", "book"):
        return "Books"
    raise ValueError("Unknown venue type.")


def _subject(row, key, game):
    player, team = row.get("player"), row.get("team")
    if key.startswith("player_") and isinstance(player, dict) and team is None:
        return _label(player.get("name"))
    if key == "team_total" and isinstance(team, dict) and player is None:
        name = _label(team.get("name"))
        for side in ("home", "away"):
            if name == clean(game[side]["name"]) and team.get("id") in (None, game[side]["id"]):
                return name
    if not key.startswith("player_") and key != "team_total" and player is None and team is None:
        return ""
    raise ValueError("Unmatched market participant.")


def _sides(key):
    key = key.removesuffix("_lay")
    if key in YES_NO:
        return ("Yes", "No")
    if key == "moneyline_3way":
        return ("home", "away", "draw")
    if key in ("moneyline", "spread"):
        return ("home", "away")
    return ("over", "under")


def _point(raw):
    if not re.fullmatch(r"[+-]?\d{1,5}(?:\.\d{1,5})?", str(raw), re.ASCII):
        raise ValueError("Expected a numeric point.")
    return Decimal(str(raw))


def american(raw):
    # Match Dino /v2 priceStrings, including its float64 and half-away rounding.
    value = float(f"{float(raw):.3f}")
    if value <= 1:
        return "Unavailable"
    us = (value - 1) * 100 if value >= 2 else -100 / (value - 1)
    return f"{math.copysign(math.floor(abs(us) + .5), us):+.0f}"


def _price(quote):
    raw = str(quote.get("price"))
    if not re.fullmatch(r"[0-9]{1,7}(?:\.[0-9]{1,10})?", raw) or not 1 < Decimal(raw) <= 1_000_000:
        raise ValueError("Invalid decimal price.")
    expected = american(raw)
    if expected == "Unavailable" or quote.get("american") not in (None, expected):
        raise ValueError("Inconsistent American and decimal prices.")
    return [raw, expected]


def _identity(m, key, game):
    period = m.get("period")
    if period not in PERIODS or not isinstance(m.get("main"), bool):
        raise ValueError("Unsupported market.")
    subject = _subject(m, key, game)
    has_point = key.startswith("spread") or "over" in _sides(key)
    line = _point(m.get("line")) if has_point else None
    if line is None and (m.get("line") is not None or not m["main"]):
        raise ValueError("Unexpected alternate.")
    if key in ALTS and line % 1 != Decimal(".5"):
        raise ValueError("Expected a player threshold.")
    return period, subject, line


def _outcomes(m, key, game, line):
    allowed = _sides(key)
    results, seen = {}, set()
    for outcome in m.get("outcomes") or []:
        side = outcome.get("side") or outcome.get("name")
        if side not in allowed or side in seen or outcome.get("result") is not None:
            raise ValueError("Ambiguous or settled outcome.")
        seen.add(side)
        if side in ("home", "away") and outcome.get("participant_id") != game[side]["id"]:
            raise ValueError("Outcome belongs to another participant.")
        point = outcome.get("point")
        if line is not None:
            if _point(point) != (-line if side == "away" else line):
                raise ValueError("Point and line disagree.")
        elif point is not None:
            raise ValueError("Unexpected point.")
        if outcome.get("price") is not None:
            results[side] = _price(outcome) + [str(point) if line is not None else None]
    if not results:
        raise ValueError("Missing prices.")
    return results


def _collect(game, source, requested, notes):
    books, selected = {}, {}
    captured = source["as_of"]
    entries = game["books"] or []
    keys = Counter(clean(b.get("key")) for b in entries if isinstance(b, dict))
    skipped = stale = repeats = 0
    for book in entries:
        try:
            bk = _book_key(book.get("key"))
            if requested and bk not in requested:
                continue
            if keys[bk] != 1 or not isinstance(book.get("markets"), list):
                raise ValueError("Duplicate book or missing markets.")
            label = _label(book.get("name") or bk)
            venue = _venue(book, bk)
        except (ValueError, AttributeError):
            skipped += 1
            continue
        for m in book["markets"]:
            try:
                k = m.get("key")
                if k not in NAMES or (k in LAY and venue != "Exchanges"):
                    skipped += 1
                    continue
                period, who, line = _identity(m, k, game)
                update = instant(m.get("updated_at"))
                age = (captured - update).total_seconds()
                if age > source["max_age_minutes"] * 60:
                    stale += 1
                    continue
                if age < 0:
                    raise ValueError("Update after capture.")
            except (ValueError, TypeError, OverflowError, AttributeError):
                skipped += 1
                continue
            identity = (k, period, who, line, bk)
            rank = (update, int(m["main"]))
            # A newer pause, settlement or withdrawal must supersede an older quote.
            row = None
            try:
                if m.get("paused") is not False:
                    raise ValueError("Paused or unknown market state.")
                results = _outcomes(m, k, game, line)
                row = [period, who, format(line.normalize(), "f") if line is not None else "",
                       bk, update.strftime("%H:%M:%S"), int(age), rank[1], results]
            except (ValueError, TypeError, AttributeError):
                skipped += 1
            # One vote per source and line. Prefer newest, then main at that instant. Omit unresolved conflicts.
            if identity in selected:
                repeats += 1
                previous, value = selected[identity]
                if rank < previous:
                    continue
                if rank == previous and row != value:
                    row = None
            selected[identity] = rank, row
            books[bk] = [label, venue, bk]
    markets = defaultdict(list)
    for (key, *_), (_, row) in selected.items():
        if row is not None:
            markets[key].append(row)
    if not markets:
        if stale:
            raise NoEligiblePrices(
                f"No eligible NBA prices. {stale} market updates exceeded the "
                f"{source['max_age_minutes']}-minute age limit at capture. Try fresher sources.")
        raise NoEligiblePrices("No usable NBA prices. Check event, book selection and market status.")
    used = {r[3] for rows in markets.values() for r in rows}
    if requested and not set(requested).issubset(used):
        notes.append("Some requested books have no eligible quotes.")
    if stale:
        notes.append(f"Excluded {stale} market updates older than {source['max_age_minutes']} minutes at capture.")
    if skipped:
        notes.append(f"Paused, unsupported or invalid records excluded: {skipped}.")
    if repeats:
        notes.append(f"Repeated source lines: {repeats}. Tied conflicts were omitted.")
    # Regional editions can share a display name, e.g. the two Betfair exchanges.
    labels = Counter(books[k][0].casefold() for k in used)
    for k in used:
        if labels[books[k][0].casefold()] > 1:
            books[k][0] += f" ({k})"
    return {k: books[k] for k in (requested or books) if k in used}, dict(markets)


def _history(raw, game, captured, books, markets, notes):
    capture = int(captured.timestamp())
    if raw is None:
        return {"cut": capture, "captured": capture, "series": {}}
    if not isinstance(raw, dict) or raw.get("error") or not isinstance(raw.get("history"), list):
        raise ValueError("Expected a /v2/events/{event_id}/odds/history response.")
    event = raw.get("event")
    if (not isinstance(event, dict) or event.get("id") != game["id"]
            or any(event.get(k) != game.get(k) for k in ("sport", "league", "kind"))
            or any(not isinstance(event.get(side), dict) or event[side].get("id") != game[side]["id"]
                   or clean(event[side].get("name")) != clean(game[side]["name"]) for side in ("home", "away"))
            or instant(event.get("start_time")) != instant(game["start_time"])):
        raise ValueError("History must match the selected event, tipoff and both participants.")
    cutoff = min(instant(raw.get("as_of")), captured)
    labels = {clean(game[s]["name"]): s for s in ("away", "home")}
    labels.update({"Draw": "draw", "Over": "over", "Under": "under", "Yes": "Yes", "No": "No"})
    eligible = {(k, r[0], r[1], r[3]) for k, rows in markets.items() for r in rows}
    series, seen = {}, set()
    omitted = 0
    for r in raw["history"]:
        if not isinstance(r, dict):
            omitted += 1
            continue
        k, period, bk = r.get("market"), r.get("period"), r.get("book")
        if not all(isinstance(s, str) for s in (k, period, bk)) or bk not in books or k not in markets:
            continue
        if k in LAY or k in ALTS or k == "player_first_basket":
            continue
        if r.get("line") is not None:
            raise ValueError("Use main-line history (alternates=false). Individual lines cannot be joined.")
        try:
            who = _subject(r, k, game)
            side = labels.get(clean(r.get("outcome")))
            if (k, period, who, bk) not in eligible or side not in _sides(k):
                continue
            # Totals share one main threshold on both sides. Follow Over once.
            if side == "under":
                continue
            lined = k == "spread" or side == "over"
            changes = r.get("changes") or []
            if not isinstance(changes, list):
                raise ValueError("Missing history changes.")
            observations = [r.get("open"), *changes]
            if r.get("close"):
                observations.append(r["close"])
            timeline = {}
            for p in observations:
                stamp = instant(p.get("at"))
                if stamp > cutoff:
                    continue
                # The chart joins consecutive points. Dropping a paused observation
                # alone would draw a continuous line through an unavailable interval.
                if p.get("paused") or p.get("result") is not None:
                    raise ValueError("Interrupted history.")
                prices = _price(p)
                epoch = int(stamp.timestamp())
                value = [float(_point(p.get("point")))] if lined else prices
                if epoch in timeline and timeline[epoch] != value:
                    raise ValueError("Conflicting observations.")
                timeline[epoch] = value
        except (ValueError, TypeError, OverflowError, AttributeError):
            omitted += 1
            continue
        if not timeline:
            continue
        token = "|".join([k, period, who])
        if (token, bk, side) in seen:
            raise ValueError("Ambiguous duplicate history. Supply one main line per outcome.")
        seen.add((token, bk, side))
        times = sorted(timeline)
        points = [[t, *timeline[t]] for i, t in enumerate(times)
                  if not i or t == times[-1] or timeline[t] != timeline[times[i - 1]]]
        series.setdefault(token, {}).setdefault(bk, {})[side] = points
    if omitted:
        notes.append(f"Interrupted or invalid history series excluded: {omitted}.")
    if not series:
        notes.append("No matching main-line history through this snapshot.")
    return {"cut": int(cutoff.timestamp()), "captured": capture, "series": series}


def normalize(prices, history=None, *, event=None, books=None, max_age=60):
    """Validate one NBA game at its recorded capture time. No network access."""
    if isinstance(prices, dict) and "event" in prices and "events" not in prices:
        prices = dict(prices, events=[prices["event"]])
    if isinstance(max_age, bool) or not isinstance(max_age, int) or max_age < 0:
        raise ValueError("Supply a nonnegative integer age limit in minutes.")
    if books is not None:
        if isinstance(books, str):
            books = books.split(",")
        if not isinstance(books, (tuple, list)) or not books:
            raise ValueError("Supply one or more book keys.")
        books = [_book_key(clean(b).lower()) for b in books]
        if len(set(books)) != len(books):
            raise ValueError("Supply distinct book keys.")
    source = select(prices, "nba", event_id=event, max_age=max_age)
    game, captured = source["events"][0], source["as_of"]
    issue = event_issue(game, captured)
    if issue:
        raise ValueError(issue + " at the recorded capture time.")
    away, home = (_label(game[side]["name"]) for side in ("away", "home"))
    if away == home:
        raise ValueError("The teams must be distinguishable.")
    notes = []
    if source["partial"]:
        notes.append("Partial export. Comparisons use only the supplied page.")
    # Repeat only our fixed coverage warning. Never quote arbitrary provider text.
    if COVERAGE_NOTE in source["notes"]:
        notes.append(COVERAGE_NOTE)
    if any(note != COVERAGE_NOTE for note in source["notes"]):
        notes.append("The export contains source notes. Review the original file for details.")
    if source["sample"] or (isinstance(history, dict) and history.get("sample")):
        notes.append("Fictional sample data.")
    registry, markets = _collect(game, source, books, notes)
    if isinstance(history, dict) and bool(history.get("sample")) != bool(source["sample"]):
        raise ValueError("Do not combine fictional examples and imported captures.")
    archive = _history(history, game, captured, registry, markets, notes)
    meta = {"event": _label(game["id"]), "home": home, "away": away, "status": game["status"],
            "start": instant(game["start_time"]).isoformat(), "asOf": captured.isoformat(),
            "sample": source["sample"] or bool(history and history.get("sample")), "notes": notes}
    return {"meta": meta, "books": registry, "markets": markets, "logos": {}, "periods": PERIODS,
            "groups": {name: [k for k in keys if k in markets] for name, keys in GROUPS.items()
                       if any(k in markets for k in keys)},
            "names": {k: name for k, name in NAMES.items() if k in markets}}, archive
