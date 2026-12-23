# Dino Sports Odds Toolkit

Compare prices for the same market across sportsbooks, build a portable NBA dashboard or check the math behind a set of odds. Start with any of these examples without a Dino account. They use no Dino credits.

## Try a sample in Claude

- **NBA dashboard** — “Build the fictional four-book NBA dashboard. Give me the HTML file and explain the shaded gap.”
- **Premier League report** — “Run the fictional Premier League ties example. Which books share the highest prices, and which one is paused?”
- **Odds calculator** — “Convert +150 to decimal odds and implied probability.”
- **Price gap check** — “For a fictional two-outcome market, do decimal prices of 2.10 and 2.05 imply a total probability below 100%? Assume no fees or pushes.”

The first two examples use bundled data and Python 3.9 or later. Enable code execution and file creation in Claude for these examples. Open the saved HTML locally. It never refreshes automatically. The demo chart uses fictional history. A current lookup provides a snapshot only.

## Connect Dino for current prices

Use Claude’s sign-in prompt for dino.markets. If it is already connected, use that connection once. Never paste a key or login code into chat. Reconnect in Claude settings if needed.

- **Sports coverage** — “Which Winamax countries does Dino recognize? Use only the free coverage lookup.”
- **Line shopping** — “Compare the moneyline for one upcoming NBA game across the three Winamax books. Include timestamps. Use at most one credit and skip a separate fixture search.”

A coverage check is free and identifies supported keys. Prices may be missing, paused or limited to pregame markets. Check the timestamps and any warnings. Fixture listings cost one credit per game returned. Odds cost one credit per game with prices, regardless of how many books you compare for it. Empty results cost nothing. Confirm the maximum before requesting a lookup.

The connector receives the filters needed for your request. It cannot read your files or manage billing. These tools provide information only. They do not place wagers, make predictions or initiate payments.

[Documentation](https://dino.markets/docs/mcp) · [Privacy](https://dino.markets/privacy/) · [Terms](https://dino.markets/terms/) · [Support](mailto:support@dino.markets)
