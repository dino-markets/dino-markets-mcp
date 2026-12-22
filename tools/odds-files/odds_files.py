"""Generate spreadsheet and audit files from saved Dino responses without a connection."""

import argparse
import csv
import io
import json
import math
import unicodedata
from pathlib import Path

from history import move, sheets, workbook
from quality import quality

LIMIT = 8 * 1024 * 1024


def validate(data, depth=0):
    if depth > 28:
        raise ValueError("Input nested too deeply.")
    if isinstance(data, float) and not math.isfinite(data):
        raise ValueError("Use finite values.")
    if isinstance(data, (list, dict)):
        for value in data.values() if isinstance(data, dict) else data:
            validate(value, depth + 1)


def read_file(path):
    with path.open("rb") as source:
        data = source.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("Limit the input JSON to 8 MiB.")
    data = json.loads(data.decode("utf-8-sig"))
    validate(data)
    return data


def analyze(args, data):
    if not 0 <= args.max_age_minutes <= 525600:
        raise ValueError("Use a whole number of minutes from 0 through 525600.")
    if args.command != "movement" and not isinstance(data, dict):
        raise ValueError("Supply one snapshot object.")
    if args.command == "quality":
        return quality(data, args.league, args.max_age_minutes)
    if args.event is not None and not args.event.strip():
        raise ValueError("Supply an exact event ID.")
    if args.command == "sheets":
        return sheets({"snapshot": data}, args.league, args.event, args.max_age_minutes)
    payload = {"snapshots": data, "side": args.side}
    if args.book is not None:
        payload["book"] = args.book
    return move(payload, args.league, args.event, args.max_age_minutes)


def cell(value):
    # Price columns are numeric. Untrusted labels must stay text in spreadsheet apps.
    if isinstance(value, str):
        # Importers may strip a BOM or other invisible characters before parsing.
        for char in unicodedata.normalize("NFKC", value):
            if char.isspace() or unicodedata.category(char) in {"Cc", "Cf"}:
                continue
            if char in "=+-@":
                return "'" + value
            break
    return value


def encode(result, suffix):
    if suffix == ".xlsx":
        return workbook(result)
    if suffix == ".json":
        return (json.dumps(result, indent=2, allow_nan=False) + "\n").encode()
    stream = io.StringIO(newline="")
    rows = result["rows"]
    # A clean quality report still has column headings.
    fields = list(rows[0]) if rows else ["issue", "event", "book", "side", "updated_at", "action"]
    metadata = {
        k: result[k]
        for k in ("sample", "league", "partial", "as_of", "excluded", "capture_status", "diagnostic_only")
        if k in result and k not in fields
    }
    writer = csv.DictWriter(stream, fieldnames=fields + list(metadata))
    writer.writeheader()
    for row in rows:
        writer.writerow({k: cell(v) for k, v in {**row, **metadata}.items()})
    return stream.getvalue().encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, help_text in [
        ("quality", "Report snapshot issues and suggested corrections."),
        ("sheets", "Compare books for one game."),
        ("movement", "Follow one outcome over saved snapshots."),
    ]:
        cmd = commands.add_parser(name, help=help_text, description=help_text)
        cmd.add_argument("input", type=Path, help="UTF-8 JSON file")
        cmd.add_argument(
            "output",
            type=Path,
            help="New .csv or .json file" + (" or .xlsx workbook" if name == "sheets" else ""),
        )
        cmd.add_argument("--league", choices=("nba", "epl"), required=True)
        cmd.add_argument(
            "--max-age-minutes", type=int, default=60, help="Maximum quote age at capture (default 60)."
        )
        if name != "quality":
            cmd.add_argument("--event", help="Exact event ID for a multi-game file.")
        if name == "movement":
            cmd.add_argument("--side", choices=("home", "away", "draw"), required=True)
            cmd.add_argument("--book", help="Sportsbook key (default is most observations).")
    args = parser.parse_args()
    suffix = args.output.suffix.lower()
    if suffix not in (".csv", ".json") and not (suffix == ".xlsx" and args.command == "sheets"):
        parser.error("Use .csv or .json for all commands, or .xlsx for sheets.")
    try:
        result = analyze(args, read_file(args.input))
        content = encode(result, suffix)
        with args.output.open("xb") as dest:
            dest.write(content)
    except FileExistsError:
        parser.error("Output already exists. Choose another filename.")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    except (AttributeError, KeyError, IndexError, TypeError, OverflowError, RecursionError):
        parser.error("Check input structure, timestamps and book rows.")
    summary = {
        k: result[k]
        for k in (
            "sample",
            "partial",
            "capture_status",
            "diagnostic_only",
            "eligible",
            "book_gaps",
            "comparison_gaps",
        )
        if k in result
    }
    print(json.dumps(dict(output=str(args.output), rows=len(result["rows"]), **summary)))


if __name__ == "__main__":
    main()
