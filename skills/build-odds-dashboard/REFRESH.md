# Refresh one NBA dashboard

Run from the skill directory with Python 3.9 or newer. The command runs in the foreground, writes a self-contained HTML file and exits after the requested number of updates. Reload the file in your browser to see each new capture. The page itself never polls Dino.

## Use local files

Try two builds from the bundled fictional game. This uses no credentials or API credits.

```sh
python3 -B scripts/refresh.py --input assets/demo-prices.json \
  --history assets/demo-history.json --output demo-refresh.html \
  --cycles 2 --interval-seconds 5
```

Substitute your saved Dino v2 odds JSON with per-book rows. If the file contains multiple games, set `--event ID`. Optionally supply the matching single-game history response with `alternates=false`. Omit `--history` for a prices-only dashboard. Use `--books key1,key2` to filter the books.

Each cycle rereads the files. Have the source process replace complete JSON files between updates. Unchanged inputs keep the same capture time and prices. Running the loop alone cannot create historical observations. Each input must be a regular file up to 32 MiB. Quote age is measured at the recorded capture, even for old exports.

## Preview Dino requests

Set `EVENT_ID` to the exact 32-character lowercase hexadecimal Dino event ID. This example prints the request URLs and total budget without reading a key, contacting Dino or writing a file.

```sh
python3 -B scripts/refresh.py --dino --event "$EVENT_ID" \
  --books bet365,draftkings,fanduel --with-history \
  --output game-refresh.html --cycles 3 --interval-seconds 300
```

| Selection | Maximum per cycle | Maximum for three cycles |
| --- | ---: | ---: |
| Current prices | 1 credit | 3 credits |
| Current prices and `--with-history` | 11 credits | 33 credits |

Only after the user approves the event, books, cadence and total cost, configure `DINO_API_KEY` privately in the environment and append `--confirm-live --max-credits 33` to the example. For prices only, remove `--with-history`, preview again and use a cap of 3. A missing or insufficient cap prevents any requests.

The cap is a local check based on the current per-game rates. It does not reserve credits or control other clients using the account. After each successful HTTP response, the loop checks the reported charge in `X-Requests-Last` and stops if the header is missing, invalid or over the planned per-request maximum. The server has already processed that request at this point. Never put a key in the command, chat or HTML.

The API mode uses one to four canonical book keys. Default books may lack fresh quotes even for a scheduled game. If none qualify, the command reports the age limit and stops before requesting history. The current-price call can still cost a credit. Use the exact keys returned by Dino. The example shows the defaults. Each cycle requests all dashboard markets and periods for that game, including alternate prices. Actual coverage varies by book. Optional main-line [history](https://dino.markets/docs/history/) requires a paid plan, can lag by hours and excludes lay prices, alternate keys and first basket. It is requested only when an eligible main quote is present. A chargeable history response might still have no usable overlap. Each HTTPS response is limited to 4 MiB. If a response is too large, try fewer books after checking usage.

## Run limits and recovery

- Use a new `.html` name in an existing private directory on each run. The first write is exclusive. Subsequent updates atomically replace only the output tracked by this process. A detected outside change stops the run.
- The first update starts immediately. Defaults are one cycle and 300 seconds between completion and the next start. Choose 1–288 cycles and intervals of 5–86,400 seconds locally or 60–86,400 seconds for Dino. Press Ctrl+C to stop. No scheduler is installed.
- `--max-age-minutes` (also `--max-age`) defaults to 60. Local captures accept any nonnegative limit. API mode requires 1–60. It checks the capture and the oldest included quote against the current time before requesting history and again before saving each local file. Prices can go stale after the file is saved.
- Event ID, home and away participant IDs and fictional sample status must stay fixed after the first selection. Older captures, unusable prices, missing requested history, HTTP errors including rate limits, and failed builds stop the run. There are no redirects or automatic retries. Keep the last successful HTML and check [credit usage](https://dino.markets/docs/credits/) before starting again. Requests may have been charged even if a later step failed.
