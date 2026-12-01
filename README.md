# dino.markets MCP server

Sports odds API for developers and AI agents, with prices from sportsbooks and prediction markets. Connect it over REST or MCP, free to start.

This repository holds the setup for the hosted MCP server. The server itself runs at:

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

**Gemini CLI:** `gemini extensions install https://github.com/michaelmustopo/dino-markets-mcp`

**Any other client:** point it at `https://api.dino.markets/mcp` with the header `Authorization: Bearer <your API key>`.

## Skills

Agent skills that work with the same API key:

- `sports-odds`: get odds, games, leagues and books.
- `line-shopping`: the best price on each side across books.
- `arbitrage-finder`: price gaps between books and the stake split.
- `bet-calculator`: parlay, round robin, teaser, hedge, Kelly, expected value and no-vig maths, each with a free calculator at https://dino.markets/tools/odds-calculator/

**Claude Code:** `/plugin marketplace add michaelmustopo/dino-markets-mcp`, then `/plugin install dino-markets@dino-markets`.

**Any agent that reads skills:** `npx skills add michaelmustopo/dino-markets-mcp`, or copy a folder from `skills/` into your agent's skills folder.

## What you can ask

- "What are the odds for tonight's NBA games?"
- "Compare the moneyline for this game across books."
- "Which leagues does dino.markets cover?"

The tools only read odds. dino.markets does not take bets.

## Pricing

A call that returns prices costs one credit. Lists of leagues, books and games are free. Plans: https://dino.markets/pricing

## Links

- Docs: https://dino.markets/docs/mcp
- REST API reference: https://dino.markets/docs
- OpenAPI: https://api.dino.markets/v2/openapi.json
- Official MCP Registry: `markets.dino/mcp`
- Support: support@dino.markets
- Privacy policy: https://dino.markets/privacy

## License

MIT for the files in this repository, skills included.
