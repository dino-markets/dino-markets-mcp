"""Export Dino's comparison board as one portable HTML file."""
import base64
import hashlib
import json
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from string import Template

ASSETS = Path(__file__).resolve().parents[1] / "assets" / "comparison"

# Same codes and names as Dino's NBA team registry. Unknown teams keep their full names.
TEAMS = {
    "Atlanta Hawks": ("ATL", "Hawks"),
    "Boston Celtics": ("BOS", "Celtics"),
    "Brooklyn Nets": ("BKN", "Nets"),
    "Charlotte Hornets": ("CHA", "Hornets"),
    "Chicago Bulls": ("CHI", "Bulls"),
    "Cleveland Cavaliers": ("CLE", "Cavaliers"),
    "Dallas Mavericks": ("DAL", "Mavericks"),
    "Denver Nuggets": ("DEN", "Nuggets"),
    "Detroit Pistons": ("DET", "Pistons"),
    "Golden State Warriors": ("GSW", "Warriors"),
    "Houston Rockets": ("HOU", "Rockets"),
    "Indiana Pacers": ("IND", "Pacers"),
    "LA Clippers": ("LAC", "Clippers"),
    "Los Angeles Lakers": ("LAL", "Lakers"),
    "Memphis Grizzlies": ("MEM", "Grizzlies"),
    "Miami Heat": ("MIA", "Heat"),
    "Milwaukee Bucks": ("MIL", "Bucks"),
    "Minnesota Timberwolves": ("MIN", "Timberwolves"),
    "New Orleans Pelicans": ("NOP", "Pelicans"),
    "New York Knicks": ("NYK", "Knicks"),
    "Oklahoma City Thunder": ("OKC", "Thunder"),
    "Orlando Magic": ("ORL", "Magic"),
    "Philadelphia 76ers": ("PHI", "76ers"),
    "Phoenix Suns": ("PHX", "Suns"),
    "Portland Trail Blazers": ("POR", "Trail Blazers"),
    "Sacramento Kings": ("SAC", "Kings"),
    "San Antonio Spurs": ("SAS", "Spurs"),
    "Toronto Raptors": ("TOR", "Raptors"),
    "Utah Jazz": ("UTA", "Jazz"),
    "Washington Wizards": ("WAS", "Wizards"),
    "Los Angeles Clippers": ("LAC", "Clippers"),
}


def read(name):
    return (ASSETS / name).read_text(encoding="utf-8")


def styles():
    faces = []
    for name, family in (("inter", "Inter Variable"), ("bricolage-grotesque", "Bricolage Grotesque Variable")):
        for subset in ("latin-ext", "latin"):
            font = base64.b64encode((ASSETS / f"{name}-{subset}.woff2").read_bytes()).decode()
            faces.append(f'@font-face{{font-family:"{family}";font-weight:100 900;font-display:swap;'
                         f'src:url(data:font/woff2;base64,{font}) format("woff2")}}')
    return "\n".join(faces + [read("base.css"), read("nba-comparison.css")])


def team(name, side, logo, label):
    initials = TEAMS[name][0] if name in TEAMS else "".join(part[0] for part in name.split()[:2]).upper()
    icon = f'<span class="logo-disc initials" aria-hidden="true">{escape(initials)}</span>'
    if logo:
        icon = (f'<img class="logo-disc" style="--disc:64px" src="{escape(logo)}" '
                f'width="64" height="64" alt="{escape(name)}">')
    location = name[:-len(label)].strip() if name.endswith(label) else ""
    caption = f"{location} · {side}" if location else side
    return (f'<div class="team">{icon}<div class="team-name">{escape(label)}'
            f'<small>{escape(caption)}</small></div></div>')


def summary(db, history):
    totals = {r[3]: r[2] for r in db["markets"].get("total", []) if r[0] == "game" and r[6]
              and db["books"][r[3]][1] == "Books"}
    archive = history["series"].get("total|game|", {})
    rows = []
    for book in dict.fromkeys([*db["defaults"], *totals]):
        if book in totals and len(rows) < len(db["defaults"]):
            points = archive.get(book, {}).get("over", [])
            opening = points[0][1] if points else "—"
            rows.append(f'<tr><th scope="row">{escape(db["books"][book][0])}</th>'
                        f'<td>{escape(str(opening))}</td><td>{escape(str(totals[book]))}</td></tr>')
    if not rows:
        return "<h2>Available markets</h2><p>" + escape(", ".join(db["names"].values())) + "</p>"
    return ('<h2>Full game total</h2><table><thead><tr><th>Sportsbook</th><th>First seen</th>'
            '<th>Snapshot</th></tr></thead><tbody>' + "".join(rows) + "</tbody></table>")


def utc(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


def first_view(db, history):
    """Start where history is visible, even if only one period or subject has it."""
    markets, archive = db["markets"], history["series"]
    kinds = [k for k in dict.fromkeys(["total", "moneyline", "spread", *markets]) if k in markets]
    for kind in kinds:
        choices = []
        for key, sources in archive.items():
            market, period, subject = key.split("|", 2)
            if market != kind:
                continue
            for venue in ("Books", "Exchanges", "Prediction"):
                count = sum(db["books"][book][1] == venue for book in sources if book in db["books"])
                if count:
                    choices.append((period, subject, venue, count))
        if choices:
            period, subject, venue, _ = max(choices, key=lambda x: (x[0] == "game", x[2] == "Books", x[3]))
            return dict(kind=kind, period=period, person=subject, venue=venue)
    return dict(kind=kinds[0], period="game", person="", venue="Books")


def render(db, history, minutes, *, team_logos=(None, None), source=None):
    """Accept only normalized data. Asset code and any embedded logos must be trusted."""
    db = dict(db)
    meta, markets = db["meta"], db["markets"]
    has_history = bool(history["series"])
    db["initial"] = first_view(db, history)
    preferred = ("bet365", "draftkings", "fanduel")
    order = dict.fromkeys([*preferred, *db["books"]])
    db.setdefault("defaults", [key for key in order if key in db["books"]][:3])
    for side in ("away", "home"):
        code, label = TEAMS.get(meta[side], (side.title(), meta[side]))
        db[side + "Label"] = label
        db[side + "Code"] = code
    periods = {r[0] for rows in markets.values() for r in rows}
    players = {r[1] for k, rows in markets.items() if k.startswith("player_") for r in rows if r[1]}
    counts = [(len(db["books"]), "source"), (len(players), "player"), (len(periods), "period")]
    inventory = " · ".join(f"{n} {label}{'s' if n != 1 else ''}" for n, label in counts if n)
    captured = utc(meta["asOf"])
    heading = "NBA line movement" if has_history else "NBA odds comparison"
    notes = "".join(f"<p>{escape(note)}</p>" for note in meta["notes"] if note != "Fictional sample data.")
    fmt = "%d %b %Y · %H:%M UTC"
    detail = "Prices are fixed at the snapshot time. All times are UTC."
    if has_history:
        cutoff = datetime.fromtimestamp(history["cut"], timezone.utc)
        detail += " History through " + cutoff.strftime(fmt) + "."
    else:
        detail += " No matching main-line history was supplied."
    board = Template(read("board.html")).substitute(
        away=team(meta["away"], "Away", team_logos[0], db["awayLabel"]),
        home=team(meta["home"], "Home", team_logos[1], db["homeLabel"]),
        iso=escape(meta["asOf"]), captured=captured.strftime(fmt), start=utc(meta["start"]).strftime(fmt),
        heading=heading, source=escape(source or ("Fictional example" if meta["sample"] else "Saved snapshot")),
        market_count=len(markets), notes=f'<div class="notice">{notes}</div>' if notes else "",
        detail=escape(detail), inventory=inventory, minutes=minutes, snapshot_day=captured.strftime("%d %b"),
        summary=summary(db, history))
    data = json.dumps({"db": db, "history": history}, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    script = read("chart.js") + "\n" + read("board.js")
    digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    policy = (f"default-src 'none'; script-src 'sha256-{digest}'; style-src 'unsafe-inline'; "
              "img-src data:; font-src data:; base-uri 'none'; form-action 'none'")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{policy}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>{escape(meta["away"])} at {escape(meta["home"])} · {heading}</title>
<style>{styles()}</style></head>
<body><main id="main" class="wrap">{board}</main>
<template id="licenses"><pre>{escape(read("NOTICES.txt"))}</pre></template>
<script type="application/json" id="snapshotData">{data}</script>
<script type="module">{script}</script></body></html>
"""
