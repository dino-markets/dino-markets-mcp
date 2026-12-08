---
name: sports-odds
description: Get live sports betting odds (moneyline, spread, total, player props, futures) from sportsbooks and prediction markets through the dino.markets API, over REST or MCP. Use when a task needs current odds for a game or league, a list of upcoming games, or which leagues and books are covered.
---

# Sports odds from dino.markets

dino.markets is a sports odds API for developers and AI agents, with prices from sportsbooks and prediction markets in one response. One API key covers REST and MCP.

- REST base: `https://api.dino.markets/v2`
- MCP server: `https://api.dino.markets/mcp` (Streamable HTTP). Tools: `get_odds`, `list_events`, `list_coverage`.
- Full reference for agents: `https://dino.markets/.well-known/agent-skills/dino-markets/SKILL.md`

## Connect

1. Use the MCP tools if they are already connected. Otherwise read the key from `DINO_API_KEY`.
2. No key yet: the user gets a free one at `https://dino.markets/signup`, or you follow `https://dino.markets/auth.md` with their OK (they read you a 6 digit code from an email). Use only an email address the user gave you, and never read the code from their mailbox. This gives a Free key; changing plan, paying or revoking a key is the user's to do in the dashboard.
3. Setup for Claude Code, Cursor, VS Code and Codex: `https://dino.markets/connect.md`.

Never ask the user to paste a key into the chat, and never put a key in chat, a log, a URL or a committed file.

## Calls

| Call | What it returns | Cost |
|---|---|---|
| `GET /v2/leagues` | League values to pass as `league` | Free, with a key |
| `GET /v2/books` | Books and their regions | Free, with a key |
| `GET /v2/events?league=…` | Upcoming games with their ids | 1 credit for each game listed |
| `GET /v2/odds?league=…` | Prices per book, market and side (leave out `markets` for the main lines) | 1 credit for each game returned with prices |

Send `Authorization: Bearer $DINO_API_KEY`. Useful parameters on `/v2/odds`: `books` or `region` to limit books, `event_ids` (up to 100 games, any leagues), `limit` (up to 100), `markets` to pick markets (soccer's winner market is `moneyline_3way`), `period` for a half, quarter or period, `alternates=true` for other lines, and `player_…` keys in `markets` for props.

## Use the answer well

- Each game returned with prices costs 1 credit, whatever books and markets it holds, so `books` and `markets` do not save credits. Ask only for the games you need with `event_ids`, `limit` and the time filters. A call that costs more than the key has left is refused with `429 quota_exceeded` and nothing is taken.
- Every outcome has `price` (a decimal string) and `american` (empty at 1.000 or below). Quote the format the user thinks in.
- Tell the user how many credits a task used. On out of credits or a `429`, stop and tell them; never retry in a loop.
- Quote each price with its book and `updated_at`. Prices move.
- Prediction market prices come as books in the same format: a yes at 80 cents arrives as `price` 1.250 (`american` -400), an implied 80% (1 / price).
- No events means no games in the window: say so and never fill in a price.
- Check `/v2/leagues` before saying a league is covered. If it is not listed, say dino does not serve it.

For bet maths on these prices (parlay, hedge, Kelly, expected value, no-vig) use the `bet-calculator` skill; for best prices across books, `line-shopping`; for gaps between books, `arbitrage-finder`.
