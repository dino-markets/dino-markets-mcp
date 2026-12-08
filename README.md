# dino.markets MCP server

[![dino-markets/dino-markets-mcp MCP server](https://glama.ai/mcp/servers/dino-markets/dino-markets-mcp/badges/score.svg)](https://glama.ai/mcp/servers/dino-markets/dino-markets-mcp)

Sports odds API for developers and AI agents, with prices from sportsbooks and prediction markets. Connect it over REST or MCP, free to start.

This repository holds the setup for the hosted MCP server and a small program that gives you the same tools from your own computer. Use whichever your AI app supports.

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

Agent skills that work with the same API key:

- `sports-odds`: get odds, games, leagues and books.
- `line-shopping`: the best price on each side across books.
- `arbitrage-finder`: price gaps between books and the stake split.
- `bet-calculator`: parlay, round robin, teaser, hedge, Kelly, expected value and no-vig maths, each with a free calculator at https://dino.markets/tools/odds-calculator/

**Claude Code:** `/plugin marketplace add dino-markets/dino-markets-mcp`, then `/plugin install dino-markets@dino-markets`.

**Any agent that reads skills:** `npx skills add dino-markets/dino-markets-mcp`, or copy a folder from `skills/` into your agent's skills folder.

## What you can ask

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
