"""Render one of the two fictional Premier League reports."""
import argparse
from datetime import timezone
import json

from report import SAMPLE, compare, markdown, select


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ties", action="store_true", help="Include tied prices and a paused book.")
    args = parser.parse_args()
    path = SAMPLE.with_name("epl-ties.json") if args.ties else SAMPLE
    source = select(json.loads(path.read_text(encoding="utf-8")), "epl")
    markdown(dict(sample=True, partial=source["partial"], timezone="UTC", notes=source["notes"],
                  max_age_minutes=source["max_age_minutes"], as_of=source["as_of"].isoformat(),
                  events=[compare(e, source, timezone.utc) for e in source["events"]]))


if __name__ == "__main__":
    main()
