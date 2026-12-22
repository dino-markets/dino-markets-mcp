"""Rebuild one NBA dashboard on a finite schedule. API mode previews until confirmed."""
import argparse
from datetime import datetime, timezone
import http.client
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlencode

sys.dont_write_bytecode = True
import current
from snapshot import event_issue, select
from market_data import ALTS, LAY, NAMES, NoEligiblePrices, normalize

BUILDER = Path(__file__).resolve().with_name("build_dashboard.py")
DEFAULT_BOOKS = "bet365,draftkings,fanduel"
MAIN = tuple(k for k in NAMES if k not in ALTS and k not in LAY and k != "player_first_basket")
LOCAL_LIMIT = 32 * 1024 * 1024


class Stop(Exception):
    """Only fixed, safe messages leave this script."""


def options():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--input", type=Path, help="Re-read this local JSON file each cycle.")
    mode.add_argument("--dino", action="store_true", help="Plan a single-event Dino API refresh.")
    history = p.add_mutually_exclusive_group()
    history.add_argument("--history", type=Path, help="Local Dino history file alongside --input.")
    history.add_argument("--with-history", action="store_true",
                         help="Also request paid history each cycle. Adds up to ten credits.")
    p.add_argument("--event", help="Exact NBA event ID. Required for --dino or multiple games.")
    p.add_argument("--books", help="Comma-separated keys. API default: " + DEFAULT_BOOKS)
    p.add_argument("--output", type=Path, required=True, help="New .html path for this run.")
    p.add_argument("--cycles", type=int, default=1)
    p.add_argument("--interval-seconds", type=int, default=300)
    p.add_argument("--max-age-minutes", "--max-age", type=int, default=60)
    p.add_argument("--confirm-live", action="store_true", help="Authorize the previewed requests.")
    p.add_argument("--max-credits", type=int, help="Maximum credits authorized for this entire run.")
    a = p.parse_args()
    if not 1 <= a.cycles <= 288 or not (60 if a.dino else 5) <= a.interval_seconds <= 86400:
        p.error("Use 1–288 cycles at intervals of 5–86400 seconds (60 minimum for Dino).")
    if a.max_age_minutes < 0 or (a.dino and not 1 <= a.max_age_minutes <= 60):
        p.error("Use a nonnegative age in minutes (1–60 for Dino).")
    if a.dino:
        if a.history or not current.valid_event(a.event):
            p.error("Use --dino with a 32-character lowercase hex event ID and no local history file.")
        if a.books is None:
            a.books = DEFAULT_BOOKS
        keys = a.books.split(",")
        if (len(keys) > 4 or len(set(keys)) != len(keys) or
                any(not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", k)
                    or k.startswith(("demo_", "dino_")) for k in keys)):
            p.error("Choose one to four distinct real Dino book keys.")
    elif a.with_history or a.confirm_live or a.max_credits is not None:
        p.error("Use API options only with --dino.")
    if a.output.suffix.lower() != ".html" or not a.output.parent.is_dir() or os.path.lexists(a.output):
        p.error("Choose a new .html path in an existing directory.")
    return a


def plan(a):
    # Both paths are fixed. No event search, pagination, retries, or configurable host.
    def params(keys, alternates):
        return urlencode(dict(books=a.books, period="all", alternates=alternates,
                              markets=",".join(keys)), safe=",")
    prices = "/v2/odds?league=nba&event_ids=" + a.event + "&limit=1&" + params(NAMES, "true")
    history = "/v2/events/" + a.event + "/odds/history?" + params(MAIN, "false") if a.with_history else None
    cost = a.cycles * (11 if history else 1)
    for path in (prices, history):
        if path:
            print("GET https://" + current.HOST + path)
    print(f"{a.cycles} cycle(s), {a.interval_seconds}s between cycles, up to {cost} credits total.", flush=True)
    if not a.confirm_live:
        print("Preview only. No requests sent. After authorization add --confirm-live --max-credits", cost)
        return None
    if a.max_credits is None or a.max_credits < cost:
        raise Stop("No requests sent. The planned cost exceeds the supplied budget or no budget was given.")
    token = os.environ.get("DINO_API_KEY", "")
    if not current.KEY.fullmatch(token):
        raise Stop("No requests sent. Configure DINO_API_KEY privately.")
    return prices, history, token


def fetch(path, token, limit):
    try:
        # current.read_once uses verified HTTPS, a 15s socket timeout, no redirects and a 4 MiB cap.
        data = current.read_once(path, token, max_charge=limit)
    except current.UnexpectedCharge as err:
        raise Stop(str(err)) from None
    except ValueError as err:
        code = re.match(r"Dino returned HTTP ([0-9]{3})\.", str(err))
        if code:
            raise Stop(f"Dino returned HTTP {code[1]}. No automatic retry.") from None
        raise Stop("Invalid or oversized API response. Try fewer books.") from None
    if (not isinstance(data, dict) or data.get("sample") or data.get("error")
            or token in json.dumps(data)):
        raise Stop("Unexpected API response.")
    return data


def local_json(path):
    if not path.is_file() or path.is_symlink():
        raise Stop("A supplied file is missing or is not a regular file.")
    with path.open("rb") as f:
        raw = f.read(LOCAL_LIMIT + 1)
    if len(raw) > LOCAL_LIMIT:
        raise Stop("Local JSON exceeds 32 MiB.")
    return json.loads(raw)


def require_fresh(game, stamp, oldest_age, minutes):
    # The file renderer measures age at capture. During a paid refresh, also
    # account for feed lag and time spent fetching history or rendering.
    now = datetime.now(timezone.utc)
    elapsed = (now - stamp).total_seconds()
    if event_issue(game, now) or elapsed < 0 or elapsed + oldest_age > minutes * 60:
        raise Stop("The active game, capture or a book quote is outside the current window.")


def capture(a, api, event, saved_at, expected):
    prices = fetch(api[0], api[2], 1) if api else local_json(a.input)
    data = prices
    if isinstance(prices, dict) and "event" in prices and "events" not in prices:
        data = dict(prices, events=[prices["event"]])
    if api and (not isinstance(data.get("events"), list) or len(data["events"]) != 1):
        raise Stop("Expected one NBA game with per-book rows.")
    source = select(data, "nba", event_id=event, max_age=a.max_age_minutes)
    game, stamp = source["events"][0], source["as_of"]
    event = game["id"]
    if len(event) > 160 or "dino_live_" in event.lower() or "dino_test_" in event.lower():
        raise Stop("Invalid event ID.")
    if saved_at and stamp < saved_at:
        raise Stop("The new capture predates the displayed one.")
    identity = (game["home"]["id"], game["away"]["id"], source["sample"])
    if expected is not None and identity != expected:
        raise Stop("Participants, sides or sample status changed since the previous capture.")
    oldest_age = 0
    if api:
        rows = game.get("books")
        if not rows or any(b.get("key") not in a.books.split(",") for b in rows):
            raise Stop("Expected prices for the selected sources.")
        db, _ = normalize(prices, event=event, books=a.books, max_age=a.max_age_minutes)
        oldest_age = max(row[5] for records in db["markets"].values() for row in records)
        require_fresh(game, stamp, oldest_age, a.max_age_minutes)
    history = local_json(a.history) if a.history else None
    if api and api[1]:
        # Do not spend history credits when the current capture cannot be charted.
        if not any(row[6] for k, records in db["markets"].items() if k in MAIN for row in records):
            raise Stop("No eligible main market to pair with history.")
        history = fetch(api[1], api[2], 10)
    through = None
    if a.history or a.with_history:
        _, archive = normalize(prices, history, event=event, books=a.books, max_age=a.max_age_minutes)
        if not archive["series"]:
            raise Stop("No matching main-line history through this capture.")
        through = archive["cut"]
    return prices, history, game, stamp, through, identity, oldest_age


def fingerprint(path):
    if not os.path.lexists(path):
        return None
    st = path.lstat()
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns


def update(a, api):
    event, saved_at, saved_through, owned = a.event, None, None, None
    expected = None
    for n in range(a.cycles):
        if n:
            time.sleep(a.interval_seconds)
        if fingerprint(a.output) != owned:
            raise Stop("Output was changed by another writer.")
        # Private, same-volume staging. The renderer receives neither an API key nor the original paths.
        with tempfile.TemporaryDirectory(dir=a.output.parent) as directory:
            folder = Path(directory).resolve()
            prices, history, game, stamp, through, expected, oldest_age = capture(a, api, event, saved_at, expected)
            event = game["id"]
            if saved_through is not None and through < saved_through:
                raise Stop("New history ends earlier than the displayed history.")
            new = folder / "new.html"
            args = [sys.executable, "-B", str(BUILDER), "--interactive", "--output", str(new),
                    "--event=" + event, "--max-age-minutes", str(a.max_age_minutes)]
            if a.books:
                args.append("--books=" + a.books)
            for flag, obj in (("input", prices), ("history", history)):
                if obj is not None:
                    f = folder / (flag + ".json")
                    f.write_text(json.dumps(obj, ensure_ascii=False, allow_nan=False), encoding="utf-8")
                    args.extend(["--" + flag, str(f)])
            env = {k: v for k, v in os.environ.items() if k != "DINO_API_KEY"}
            completed = subprocess.run(args, env=env, timeout=90, stdin=subprocess.DEVNULL,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if completed.returncode or not new.is_file() or new.is_symlink() or not new.stat().st_size:
                raise Stop("No usable dashboard. Check the matching files, books and timestamps offline.")
            if api:
                require_fresh(game, stamp, oldest_age, a.max_age_minutes)
            new.chmod(0o600)
            candidate = fingerprint(new)
            if owned is None:
                os.link(new, a.output)  # Exclusive first publish: cannot replace another user's file.
            else:
                if fingerprint(a.output) != owned:
                    raise Stop("Output was changed during refresh.")
                os.replace(new, a.output)
            owned, saved_at, saved_through = candidate, stamp, through
        print(f"Updated {n + 1}/{a.cycles} from {stamp.isoformat()}. Reload the HTML to view.", flush=True)


def main():
    a = options()
    try:
        api = plan(a) if a.dino else None
        if a.dino and not api:
            return
        update(a, api)
        return
    except KeyboardInterrupt:
        reason = "Interrupted."
    except (Stop, NoEligiblePrices) as err:
        reason = str(err)
    except (ValueError, TypeError, LookupError, AttributeError, ArithmeticError, RecursionError, OSError,
            subprocess.SubprocessError, http.client.HTTPException):
        reason = "Could not read or render this update. Check the files and connection."
    sys.exit(reason + " Stopped. Any previous successful output was retained." +
             (" Check usage before a new run." if a.dino and a.confirm_live else ""))


if __name__ == "__main__":
    main()
