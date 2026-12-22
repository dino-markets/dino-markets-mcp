# Dino odds files

Compare one game's moneylines in an editable workbook, inspect data quality or follow a sportsbook through saved observations. The CLI runs offline with Python 3.9+ and its standard library. No account, key, package install or API credits are needed to run it.

## Try the fictional examples

Run from the folder containing `odds_files.py`. Choose a fresh filename for each output. Existing files are protected.

```sh
python3 odds_files.py sheets fixtures/nba.json prices.xlsx --league nba
python3 odds_files.py quality examples/quality.json issues.csv --league epl
python3 odds_files.py movement examples/movement.json changes.csv --league nba --side home --book acorn
```

- In **prices.xlsx**, open **Prices**, change a blue decimal price and check **Compare**. Each side needs two distinct books to show a highest price. Ties are highlighted. Fix any **Check row** warnings before comparing. **Guide** gives the capture time and event ID. Original status and time stay fixed when you edit. The Guide counts duplicate and non-sportsbook keys omitted from Prices.
- **issues.csv** has five findings across two games, including a duplicated bookmaker key, paused quotes and a missing away price. A clean file produces just the column headers. Use a `.json` output for totals and capture status.
- **changes.csv** follows Acorn over eight captures. Its paused observation at 11:00 UTC leaves a gap. Only one eligible quote remains, so the best-price series also has a gap. A resumed comparison starts a new run. The CLI never interpolates a price.

All commands support `.csv` for rows or `.json` for rows and summary fields. Only `sheets` writes `.xlsx`. Open it locally in a spreadsheet app or import it into Google Sheets if you can share the data with Google. The file contains formulas, with no macros, network connections or automatic refresh. Generate a new workbook for each capture. Import CSV event IDs as text to preserve leading zeros.

## Bring your own snapshots

Use UTF-8 JSON up to 8 MiB. Keep the original timestamps, source notes and `sample` flags. Files in `fixtures/` and `examples/` are entirely fictional. An unmarked input is treated as an imported file, with no verification of its provenance.

- **Sheets and quality** take one full Dino v2 per-book response (`view=books`) or a saved MCP result containing that response. Both the single-game `event` envelope and the `events` list work. See [NBA](fixtures/nba.json) and [Premier League](fixtures/epl.json) for the exact shape. Preserve `as_of`, `events`, team IDs, start times, statuses, book keys, main game markets, decimal outcomes and update times. Times need UTC offsets. A best-price summary cannot recover per-book quotes.
- **Movement** takes a JSON array of 2–120 such responses, with distinct capture times for the same event, participant IDs and names, scheduled start and sample status. Pick `--side home` or `--side away`, or `--side draw` for EPL. Omit `--book` to choose the sportsbook with the most valid prices. A tied count uses the alphabetically first key.
- **Multiple games** require an exact `--event` for sheets and movement. Quality checks all events in the file. For example, select the first EPL fixture with the command below.

```sh
python3 odds_files.py sheets fixtures/epl.json match.xlsx --league epl --event 00000000000000000000000000000002
```

Quality also recognizes an envelope containing `as_of`, `odds_format` set to `decimal`, and `events` with `bookmakers` and `h2h` markets. Those checks are diagnostic only. They cannot establish full Dino participant and status information. See `python3 odds_files.py quality --help` for command options.

## Reading the results

NBA covers full-game moneyline. EPL covers regulation 1X2. Paused, settled, ambiguous, stale and otherwise ineligible quotes leave gaps. Exchanges are excluded. The default quote age limit is 60 minutes at capture. Use `--max-age-minutes N` to change it. Quality separately compares the capture to the computer's UTC clock, capped at 60 minutes for recency. None of these outputs verifies a current price.

A partial flag or next cursor marks coverage as incomplete. The highest price refers only to eligible books in the supplied file. Movement's `implied_pct` is 100 divided by the decimal price, before any margin adjustment. JSON `change_pp` compares the first and last observations in percentage points, remaining empty if either is absent.

The [MIT license](LICENSE) covers the code adapted from [Dino's odds files](https://dino.markets/downloads/odds/odds-files.zip) and the shared Dino skill validator. Any provider terms, attribution and redistribution restrictions still apply to imported data and derived exports. Preserve required credits separately when sharing results. Keep credentials out of snapshots and workbooks.
