# dino.markets MCP server

[![dino-markets/dino-markets-mcp MCP server](https://glama.ai/mcp/servers/dino-markets/dino-markets-mcp/badges/score.svg)](https://glama.ai/mcp/servers/dino-markets/dino-markets-mcp)

Sports odds API for developers and AI agents, with prices from sportsbooks and prediction markets. Connect it over REST or MCP, free to start.

This repository holds the setup for the hosted MCP server and a small program that gives you the same tools from your own computer. Use whichever your AI app supports.

**Have a saved odds file?** [Build an NBA dashboard or compare Premier League prices offline](#offline-skills). Both skills include fictional data and run without an account or an MCP connection.

## Install it locally

You need Node.js 20 or newer, git, and a dino.markets API key. Get a free key at https://dino.markets/signup/. One command starts the program, with the key in `DINO_API_KEY`:

```bash
npx -y --allow-git=all github:dino-markets/dino-markets-mcp
```

Your AI app runs this command for you, so add it with one of the blocks below. `--allow-git=all` is there because npm 12 does not install from GitHub without it.

The local program and the hosted server give the same tools (`get_odds`, `list_events`, `list_coverage`) and spend the same credits.

**Claude Desktop:** open Settings, Developer, Edit Config, and add this to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "dino": {
      "command": "npx",
      "args": ["-y", "--allow-git=all", "github:dino-markets/dino-markets-mcp"],
      "env": { "DINO_API_KEY": "your API key" }
    }
  }
}
```

If the app cannot find `npx`, put the full path to `npx` in `command`.

**Claude Code:** put your key in `DINO_API_KEY` first, so the server is not added with an empty key.

```bash
export DINO_API_KEY=your-api-key
claude mcp add dino -e DINO_API_KEY="$DINO_API_KEY" -- npx -y --allow-git=all github:dino-markets/dino-markets-mcp
```

**Cursor** (`~/.cursor/mcp.json`). Start Cursor from a terminal where `DINO_API_KEY` is set, or paste the key into the file.

```json
{
  "mcpServers": {
    "dino": {
      "command": "npx",
      "args": ["-y", "--allow-git=all", "github:dino-markets/dino-markets-mcp"],
      "env": { "DINO_API_KEY": "${env:DINO_API_KEY}" }
    }
  }
}
```

**VS Code** (`.vscode/mcp.json`). VS Code asks for the key when it starts the server.

```json
{
  "inputs": [
    { "type": "promptString", "id": "dino-key", "description": "dino.markets API key", "password": true }
  ],
  "servers": {
    "dino": {
      "type": "stdio",
      "command": "npx",
      "args": ["-y", "--allow-git=all", "github:dino-markets/dino-markets-mcp"],
      "env": { "DINO_API_KEY": "${input:dino-key}" }
    }
  }
}
```

### What the program does with your key

- It reads the key from the `DINO_API_KEY` environment variable and from nowhere else.
- It sends the key only to `https://api.dino.markets/mcp`, in the `Authorization` header.
- It does not print the key, log it or write it to a file. If you type the key into your AI app's settings, the app stores it there, so keep that file private.
- It calls dino.markets only when your AI app asks for the tool list or runs a tool. It sends each tool call once and never retries it.
- With no key it still lists the tools, from a saved copy. A tool call then answers with an error that says where to get a key.

## Hosted server

The hosted server runs at:

```
https://api.dino.markets/mcp
```

Transport is Streamable HTTP. Sign in with a dino.markets account when your AI app asks (OAuth), or send your API key as `Authorization: Bearer <key>`. Get a free key at https://dino.markets/signup. The free plan needs no card.

## Connect

**Claude:** Settings, Connectors, Add custom connector, then paste `https://api.dino.markets/mcp`.

**Cursor** (`~/.cursor/mcp.json`):

```json
{
  "mcpServers": {
    "dino": { "url": "https://api.dino.markets/mcp" }
  }
}
```

**VS Code** (`.vscode/mcp.json`):

```json
{
  "servers": {
    "dino": { "type": "http", "url": "https://api.dino.markets/mcp" }
  }
}
```

**Kiro:** [![Add to Kiro](https://kiro.dev/images/add-to-kiro.svg)](https://kiro.dev/launch/mcp/add?name=dino&config=%7B%22url%22%3A%22https%3A%2F%2Fapi.dino.markets%2Fmcp%22%7D)

**Gemini CLI:** `gemini extensions install https://github.com/dino-markets/dino-markets-mcp`

**Any other client:** point it at `https://api.dino.markets/mcp` with the header `Authorization: Bearer <your API key>`.

## Skills

Connecting the MCP server gives your agent API tools. Install skills separately to give it instructions and local scripts for specific tasks.

### Offline skills

| Task | Example result | Download | Getting started |
| --- | --- | --- | --- |
| [Build an NBA comparison dashboard](skills/build-odds-dashboard/SKILL.md) | [Line movement](https://dino.markets/odds/nba/line-movement/) | [Older two-book ZIP](https://dino.markets/downloads/odds/build-odds-dashboard-1.0.0-rc.1.zip) | [NBA guide](https://dino.markets/guides/build-an-odds-comparison-website/?utm_source=github&utm_medium=skill&utm_campaign=build-odds-dashboard) |
| [Compare Premier League full-time odds](skills/compare-sports-odds/SKILL.md) | [Markdown](https://dino.markets/downloads/odds/epl.md) or [JSON](https://dino.markets/downloads/odds/epl.json) | [Comparison ZIP](https://dino.markets/downloads/odds/compare-sports-odds-1.0.0-rc.1.zip) | [Comparison guide](https://dino.markets/guides/sports-odds-in-claude-through-mcp/?utm_source=github&utm_medium=skill&utm_campaign=compare-sports-odds) |

Try either example from the repository root with Python 3.9 or newer. Choose a new filename for the dashboard. The comparison prints a report to the terminal.

```sh
python3 -B skills/build-odds-dashboard/scripts/build_dashboard.py --output nba.html
python3 -B skills/compare-sports-odds/scripts/compare.py skills/compare-sports-odds/assets/epl-ties.json
```

In the NBA file, open **3 books**, add the fourth source and choose **Apply**. Select a book name to highlight its line. Switch markets and compare decimal or American odds. The source folder includes the interactive renderer. The older ZIP contains the script-free moneyline sheet. In the Premier League example, Acorn and Fir share the highest home price and Maple is paused. Both examples are fictional.

For your own games, use a compatible per-book export that you have permission to use. Keep API keys out of files and prompts. Both skills evaluate freshness at capture time and exclude prices older than 60 minutes by default. Add a matching main-line history export with `--history` for movement, or use `--simple` for a two-book moneyline sheet. A saved dashboard works offline. [Refresh from local files or preview a capped API run](skills/build-odds-dashboard/REFRESH.md). Current and historical API calls require authorization and may spend credits.

[Odds file tools](tools/odds-files/README.md) turn NBA or Premier League exports into an editable workbook, a quality report or a CSV of price changes. They run locally with Python's standard library.

### Other skills

- [sports-odds](skills/sports-odds/SKILL.md) retrieves odds, games, leagues and books.
- [line-shopping](skills/line-shopping/SKILL.md) finds the best price on each side across books.
- [arbitrage-finder](skills/arbitrage-finder/SKILL.md) identifies price gaps and calculates the stake split.
- [bet-calculator](skills/bet-calculator/SKILL.md) covers parlays, round robins, teasers, hedges, Kelly, expected value, arbitrage and no-vig math. [Try the free calculators](https://dino.markets/tools/).

### Install skills

For a client that supports skill folders, copy the desired folder from [skills/](skills/) or extract the individual ZIP. Keep the scripts, assets and agent metadata alongside `SKILL.md`. Review the scripts before enabling them. The two offline skills require a client that can run Python, or you can run the commands above yourself.

To select one with the [skills CLI](https://github.com/vercel-labs/skills), run the corresponding command.

```sh
npx skills add dino-markets/dino-markets-mcp --skill build-odds-dashboard
npx skills add dino-markets/dino-markets-mcp --skill compare-sports-odds
```

For the full Claude Code plugin, run `/plugin marketplace add dino-markets/dino-markets-mcp`, then `/plugin install dino-markets@dino-markets`. [Claude Code plugin reference](https://code.claude.com/docs/en/plugins/manifest-reference).

## What you can ask

With the offline skills installed, try either prompt.

- “Use the fictional NBA sample to build a dashboard. Compare four books and show where the history ends.”
- “Compare the Premier League example in epl-ties.json. Keep every tied leader and explain the gaps.”

With an authorized API connection, you can ask for current information.

- "What are the odds for tonight's NBA games?"
- "Compare the moneyline for this game across books."
- "Which leagues does dino.markets cover?"

The tools only read odds. dino.markets does not take bets.

## Pricing

A call for current prices costs 1 credit for each game it returns with prices. The list of games costs 1 credit for each game listed. The lists of leagues and books are free. Plans: https://dino.markets/pricing

## Links

- Docs: https://dino.markets/docs/mcp
- REST API reference: https://dino.markets/docs
- OpenAPI: https://api.dino.markets/v2/openapi.json
- Official MCP Registry: `markets.dino/mcp`
- Support: support@dino.markets
- Privacy policy: https://dino.markets/privacy

## License

MIT for the files in this repository, skills included.
