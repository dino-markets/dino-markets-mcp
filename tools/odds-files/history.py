"""Single-game exports and changes within a saved series."""

import io
import re
import zipfile
from xml.sax.saxutils import escape
import snapshot as snap


def iso(t):
    return t.isoformat().replace("+00:00", "Z")


def read(raw, league, event_id, window):
    s = snap.select(raw, league, event_id=event_id, max_age=window)
    if len(s["events"]) != 1:
        raise ValueError("Select one event ID for this export.")
    e = s["events"][0]
    if len(e.get("books") or []) > 500:
        raise ValueError("Use at most 500 books per snapshot.")
    idx = {}
    for b in e["books"] or []:
        if not isinstance(b, dict):
            raise ValueError("Invalid book row.")
        k = snap.clean(b.get("key")).lower()
        if not re.fullmatch("[a-z0-9][a-z0-9_.-]{0,79}", k):
            raise ValueError("Expected a sportsbook key for each book.")
        idx.setdefault(k, []).append(b)
    rows = {k: snap.read_book(e, k, bs, s["as_of"], window) for k, bs in idx.items()}
    valid = {k: r for k, r in rows.items() if r["sportsbook"]}
    signature = (e["id"], e["home"]["id"], e["away"]["id"], snap.instant(e["start_time"]), s["sample"],
                 snap.clean(e["home"]["name"]), snap.clean(e["away"]["name"]))
    title = snap.clean(e["home"]["name"]) + " v " + snap.clean(e["away"]["name"])
    if len(title) > 240 or len(e["id"]) > 128:
        raise ValueError("Check the team names and event ID.")
    return dict(
        t=s["as_of"],
        event=e["id"],
        sides=["home", "draw", "away"] if league == "epl" else ["home", "away"],
        title=title,
        keys=valid,
        omitted={k: row["status"] for k, row in rows.items() if k not in valid},
        signature=signature,
        sample=s["sample"],
        partial=s["partial"],
        excluded=len(rows) - len(valid),
    )


def meta(o, league):
    return dict(
        league=league,
        event=o["event"],
        game=o["title"],
        sample=o["sample"],
        market="moneyline" if league == "nba" else "moneyline_3way",
        start_time=iso(o["signature"][3]),
    )


def move(p, league, e, window):
    if p.get("side") not in (["home", "away", "draw"] if league == "epl" else ["home", "away"]):
        raise ValueError("Choose a valid outcome for this league.")
    side = p["side"]
    src = p["snapshots"]
    if not isinstance(src, list) or not 2 <= len(src) <= 120:
        raise ValueError("Supply 2 to 120 dated snapshots.")
    obs = sorted((read(d, league, e, window) for d in src), key=lambda x: x["t"])
    if any(o["signature"] != obs[0]["signature"] for o in obs):
        raise ValueError("All snapshots must match the event ID, teams, kickoff and source type.")
    if len(set(o["t"] for o in obs)) != len(obs):
        raise ValueError("Two snapshots have the same capture time.")
    books = sorted(set().union(*(o["keys"] for o in obs)))
    if not books:
        raise ValueError("No distinct sportsbooks found.")
    book = p.get(
        "book",
        max(books, key=lambda k: sum(bool(o["keys"].get(k, {}).get("prices", {}).get(side)) for o in obs)),
    )
    if not isinstance(book, str) or book not in books:
        raise ValueError("Choose a sportsbook that appears in the supplied files.")
    rows = []
    previous = None
    compared = False
    changes = 0
    for o in obs:
        quotes = {k: float(v["prices"][side]) for k, v in o["keys"].items() if v["prices"][side]}
        best = max(quotes.values()) if len(quotes) >= 2 else None
        row = o["keys"].get(book)
        reason = (row["reasons"][side] or "Available") if row else o["omitted"].get(book, "Book missing")
        v = quotes.get(book)
        leaders = sorted(k for k, x in quotes.items() if x == best)
        changed = (previous != leaders) if previous and leaders else None
        if changed:
            changes += 1
        state = (
            "Insufficient quotes"
            if not leaders
            else "First comparison"
            if not compared
            else "Resumed"
            if not previous
            else "Changed"
            if changed
            else "Unchanged"
        )
        compared = compared or bool(leaders)
        previous = leaders
        rows.append(
            dict(
                event=o["event"],
                side=side,
                at=iso(o["t"]),
                book=book,
                decimal=v,
                implied_pct=round(100 / v, 4) if v else None,
                status=reason,
                updated_at=iso(row["updated_at"]) if row and row["updated_at"] else None,
                comparable=len(quotes),
                best=best,
                leaders=", ".join(leaders) or None,
                leader_status=state,
                leader_changed=changed,
                best_gap=round(best - v, 10) if best and v else None,
                capture_partial=o["partial"],
            )
        )

    def change(k):
        a, b = rows[0][k], rows[-1][k]
        return (
            dict(delta=round(b - a, 6), change_pp=round(100 / b - 100 / a, 4))
            if a and b
            else dict(delta=None, change_pp=None)
        )

    return dict(
        **meta(obs[0], league),
        side=side,
        books=books,
        book=book,
        rows=rows,
        partial=any(o["partial"] for o in obs),
        single_change=change("decimal"),
        best_change=change("best"),
        window=window,
        leader_changes=changes,
        book_gaps=sum(r["decimal"] is None for r in rows),
        comparison_gaps=sum(r["best"] is None for r in rows),
    )


def sheets(p, league, e, window):
    s = read(p["snapshot"], league, e, window)
    if not s["keys"]:
        raise ValueError("This file has no usable sportsbook rows.")
    rows = []
    for k, r in s["keys"].items():
        row = {side: float(r["prices"][side]) if r["prices"][side] else None for side in s["sides"]}
        rows.append(
            dict(
                book=k,
                **row,
                status=r["status"],
                updated_at=iso(r["updated_at"]) if r["updated_at"] else None,
                as_of=iso(s["t"]),
                event=s["event"],
            )
        )
    leaders = []
    for side in s["sides"]:
        offers = {r["book"]: r[side] for r in rows if r[side] is not None}
        top = max(offers.values()) if len(offers) >= 2 else None
        leaders.append(
            dict(
                side=side,
                count=len(offers),
                highest=top,
                leaders=[k for k, v in offers.items() if v == top],
            )
        )
    result = dict(
        **meta(s, league),
        as_of=iso(s["t"]),
        rows=rows,
        leaders=leaders,
        excluded=s["excluded"],
        partial=s["partial"],
        window=window,
    )
    return result


# OOXML only. No external workbook links, macros or recalc fetches.
XML = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def txt(value):
    return escape(re.sub("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]", "", str(value)))


def tab(data, cols, freeze, merges, validation=""):
    body = []
    for i, (cells, style, height) in enumerate(data, 1):
        row = f'<row r="{i}" ht="{height}" customHeight="1">'
        for j, v in enumerate(cells):
            st = style[j] if isinstance(style, list) else style
            cell = f'<c r="{chr(65 + j)}{i}" s="{st}"'
            if isinstance(v, tuple):
                formula, cache = v
                typ = "str" if isinstance(cache, str) else "n"
                row += f'{cell} t="{typ}"><f>{txt(formula)}</f><v>{txt(cache)}</v></c>'
            elif v is None:
                row += cell + "/>"
            elif type(v) in (int, float):
                row += cell + "><v>" + str(v) + "</v></c>"
            else:
                row += cell + ' t="inlineStr"><is><t>' + txt(v) + "</t></is></c>"
        body.append(row + "</row>")
    widths = "".join(
        f'<col min="{i}" max="{i}" width="{n}" customWidth="1"/>' for i, n in enumerate(cols, 1)
    )
    merged = "".join(f'<mergeCell ref="{m}"/>' for m in merges)
    return f'<worksheet xmlns="{NS}"><sheetViews><sheetView showGridLines="0" workbookViewId="0"><pane ySplit="{freeze}" topLeftCell="A{freeze + 1}" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>{widths}</cols><sheetData>{"".join(body)}</sheetData><mergeCells count="{len(merges)}">{merged}</mergeCells>{validation}</worksheet>'


def styles():
    fonts = "".join(
        f'<font>{"<b/>" if bold else ""}<sz val="{size}"/><color rgb="FF{c}"/><name val="Calibri"/></font>'
        for c, size, bold in [
            ("183B37", 11, 0),
            ("FFFFFF", 17, 1),
            ("FFFFFF", 11, 1),
            ("07675F", 11, 1),
            ("184EB3", 11, 0),
        ]
    )
    fills = (
        '<fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'
        + "".join(
            f'<fill><patternFill patternType="solid"><fgColor rgb="FF{c}"/><bgColor indexed="64"/></patternFill></fill>'
            for c in ["123D39", "086955", "E3F4EC", "E9F3FF", "F4F7F7"]
        )
    )
    xfs = "".join(
        f'<xf numFmtId="{number}" fontId="{font}" fillId="{fill}" borderId="0" xfId="0" applyFont="1" applyFill="1" applyAlignment="1" applyNumberFormat="1"><alignment vertical="center" wrapText="1" indent="1" horizontal="{align}"/></xf>'
        for font, fill, number, align in [
            (0, 0, 0, "left"),
            (1, 2, 0, "left"),
            (2, 3, 0, "left"),
            (3, 4, 0, "left"),
            (4, 5, 164, "right"),
            (3, 4, 164, "right"),
            (0, 6, 0, "left"),
            (4, 5, 0, "left"),
            (3, 4, 10, "right"),
        ]
    )
    return f'<styleSheet xmlns="{NS}"><numFmts count="1"><numFmt numFmtId="164" formatCode="0.000#######"/></numFmts><fonts count="5">{fonts}</fonts><fills count="7">{fills}</fills><borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="9">{xfs}</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles><dxfs count="1"><dxf><font><b/><color rgb="FF123D39"/></font><fill><patternFill patternType="solid"><fgColor rgb="FF91E4BE"/><bgColor rgb="FF91E4BE"/></patternFill></fill></dxf></dxfs></styleSheet>'


def workbook(r):
    sides = [v["side"] for v in r["leaders"]]
    league = r["league"].upper()
    scope = "Fictional sample" if r["sample"] else "Imported snapshot"
    info = f"{scope}  /  {r['game']}  /  {r['as_of']}"
    if r["partial"]:
        info += "  /  Partial coverage"
    if r["excluded"]:
        info += f"  /  Excluded book keys: {r['excluded']}"
    title = f"Dino   /   {league}   /   " + ("Full game" if league == "NBA" else "Full time")
    n = max(20, len(r["rows"]) + 5)
    end = n + 4
    board = [
        ([title], 1, 38),
        ([info], 6, 42),
        (
            [
                "Edit the blue cells on Prices. Each row needs a unique book name. Results update with the inputs."
            ],
            0,
            33,
        ),
        (["Outcome", "Quotes", "Highest", "Implied", "Book or tie"], 2, 25),
    ]
    for j, item in enumerate(r["leaders"]):
        i = 5 + j
        col = chr(66 + j)
        area = f"Prices!{col}5:{col}{end}"
        labels = f"Prices!A5:A{end}"
        count = item["count"]
        top = item["highest"]
        names = item["leaders"]
        winner = names[0] if len(names) == 1 else "Tie" if names else "Need two prices"
        unique = f'COUNTIF(Prices!F5:F{end},"Check row")'
        board.append(
            (
                [
                    item["side"].title(),
                    (f"COUNT({area})", count),
                    (f'IF(OR(B{i}<2,{unique}>0),"",MAX({area}))', top or ""),
                    (f'IF(ISNUMBER(C{i}),1/C{i},"")', 1 / top if top else ""),
                    (
                        f'IF({unique}>0,"Check Prices",IF(B{i}<2,"Need two prices",IF(COUNTIF({area},C{i})>1,"Tie",INDEX({labels},MATCH(C{i},{area},0)))))',
                        winner,
                    ),
                ],
                [6, 0, 5, 8, 3],
                28,
            )
        )
    board.append(
        (
            [
                "Implied chance is the reciprocal of the highest decimal quote, before adjusting for margin. Read Guide for limits."
            ],
            6,
            40,
        )
    )
    tab1 = tab(board, [18, 14, 21, 16, 28], 4, ["A1:E1", "A2:E2", "A3:E3", f"A{len(board)}:E{len(board)}"])
    last = chr(65 + len(sides))
    prices = [
        (["Prices   /   Decimal inputs"], 1, 37),
        ([info], 6, 38),
        (
            [
                "One row per book. Clear a price to exclude it. Status and time describe the original capture only."
            ],
            0,
            31,
        ),
        (
            ["Book"]
            + [side.title() for side in sides]
            + [""] * (3 - len(sides))
            + ["Original status", "Check", "Original update UTC"],
            2,
            24,
        ),
    ]
    for k in range(n):
        i = k + 5
        row = r["rows"][k] if k < len(r["rows"]) else {}
        ran = f"B{i}:{last}{i}"
        check = f'IFERROR(IF(COUNTA({ran})=0,"",IF(OR(A{i}="",LEN(A{i})>80,LEN(A{i})<>LEN(TRIM(CLEAN(SUBSTITUTE(A{i},CHAR(160)," ")))),COUNTIF($A$5:$A${end},"="&SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(A{i},"~","~~"),"*","~*"),"?","~?"))>1,COUNT({ran})<>COUNTA({ran}),MIN({ran})<=1,MAX({ran})>1000000),"Check row","OK")),"Check row")'
        prices.append(
            (
                [row.get("book")]
                + [row.get(side) for side in sides]
                + [None] * (3 - len(sides))
                + [
                    row.get("status"),
                    (check, "OK" if any(row.get(side) for side in sides) else ""),
                    row.get("updated_at"),
                ],
                [7] + [4] * len(sides) + [0] * (3 - len(sides)) + [6, 3, 6],
                25,
            )
        )
    valid = f'<dataValidations count="1"><dataValidation type="decimal" operator="between" allowBlank="1" showErrorMessage="1" error="Use decimal prices above one and at most 1000000." sqref="B5:{last}{end}"><formula1>1.0000000001</formula1><formula2>1000000</formula2></dataValidation></dataValidations>'
    # Highlight every tied maximum and suppress highlights if Compare would reject the data.
    highlights = []
    for j in range(len(sides)):
        col = chr(66 + j)
        area = f"{col}$5:{col}${end}"
        formula = (
            f'AND(ISNUMBER({col}5),COUNT({area})>1,COUNTIF($F$5:$F${end},"Check row")=0,{col}5=MAX({area}))'
        )
        highlights.append(
            f'<conditionalFormatting sqref="{col}5:{col}{end}"><cfRule type="expression" dxfId="0" priority="{j + 1}"><formula>{txt(formula)}</formula></cfRule></conditionalFormatting>'
        )
    valid = "".join(highlights) + valid
    tab2 = tab(
        prices,
        [23, 21, 21, 21 if len(sides) == 3 else 2, 28, 18, 32],
        4,
        ["A1:G1", "A2:G2", "A3:G3"],
        valid,
    )
    guides = [
        ("Fixture", r["game"] + " · " + r["start_time"]),
        ("Event ID", r["event"]),
        ("Source", scope + " · " + r["as_of"]),
        ("Coverage", ("Partial export. " if r["partial"] else "") +
         f"{len(r['rows'])} sportsbook rows. {r['excluded']} keys excluded as duplicate or non-sportsbook."),
        (
            "01   Input",
            "Open Prices. Edit blue cells for one fixture at a time. Use unique names up to 80 characters and prices over 1 up to 1,000,000. Blank prices are unavailable.",
        ),
        (
            "02   Compare",
            "A side needs two valid quotes to rank. All leaders are highlighted on Prices, including ties. Resolve any Check row flags before comparing.",
        ),
        (
            "03   Check time",
            f"Quotes older than {r['window']} minutes at capture, paused prices and invalid outcomes were excluded. New manual inputs require your own time and identity checks.",
        ),
        (
            "04   Share",
            "This workbook contains plain cells and formulas. No key or request is required. Keep credentials outside the file.",
        ),
        (
            "05   Update",
            "Import into Google Sheets or open locally. Generate a new workbook for each capture so that the fixture and timestamps stay accurate. No automatic refresh.",
        ),
    ]
    tab3 = tab(
        [(["Dino   /   Workbook guide"], 1, 38)] + [([k, v], [3, 6], 53) for k, v in guides],
        [23, 80],
        1,
        ["A1:B1"],
    )
    sheets = "".join(
        f'<sheet name="{nm}" sheetId="{i}" r:id="rId{i}"/>'
        for i, nm in enumerate(["Compare", "Prices", "Guide"], 1)
    )
    wb = f'<workbook xmlns="{NS}" xmlns:r="{REL}"><sheets>{sheets}</sheets><calcPr calcId="191029" fullCalcOnLoad="1"/></workbook>'
    overrides = "".join(
        f'<Override PartName="/xl/{f}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.{t}+xml"/>'
        for f, t in [("workbook", "sheet.main"), ("styles", "styles")]
        + [(f"worksheets/sheet{i}", "worksheet") for i in range(1, 4)]
    )
    types = f'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>{overrides}</Types>'

    def links(seq):
        return (
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(
                f'<Relationship Id="rId{i}" Type="{REL}/{k}" Target="{f}.xml"/>'
                for i, (k, f) in enumerate(seq, 1)
            )
            + "</Relationships>"
        )

    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as z:
        for path, value in {
            "[Content_Types].xml": types,
            "_rels/.rels": links([("officeDocument", "xl/workbook")]),
            "xl/workbook.xml": wb,
            "xl/_rels/workbook.xml.rels": links(
                [("worksheet", f"worksheets/sheet{i}") for i in range(1, 4)] + [("styles", "styles")]
            ),
            "xl/styles.xml": styles(),
            "xl/worksheets/sheet1.xml": tab1,
            "xl/worksheets/sheet2.xml": tab2,
            "xl/worksheets/sheet3.xml": tab3,
        }.items():
            z.writestr(zipfile.ZipInfo(path), XML + value, compress_type=zipfile.ZIP_DEFLATED)
    return data.getvalue()
