---
name: line-shopping
description: Compare one game's odds across many sportsbooks and prediction markets and find the best price on each side, using the dino.markets API. Use when the user asks where a bet pays most, wants the best line for a game, or wants a table of prices by book.
---

# Line shopping with dino.markets

Find the best available price on each side of a market by reading every book's price for the same game in one call. Connect and call the API as in the `sports-odds` skill (`https://dino.markets/connect.md`).

## Steps

1. Find the game: `GET https://api.dino.markets/v2/events?league=…` (1 credit for each game listed; narrow it with `limit` and the time filters). Match the teams and start time the user gave.
2. Ask which books the user can bet at, or their region. Pass `books` or `region` (`us`, `uk`, `eu`, `au`, `ca` and others) so you only compare prices they can take.
3. `GET https://api.dino.markets/v2/odds?event_ids=<id>` (1 credit for each game returned with prices). Leave out `markets` for the main lines; soccer's winner market is `moneyline_3way`. For a slate, put up to 100 ids in `event_ids` in the same call.
4. For each market, compare only outcomes on the same line: a spread of -3.5 and -3 are different bets.
5. The best price on a side is the highest decimal `price`. Show a table: book, price in the user's format, line, `updated_at`. Mark the best per side.
6. Say how much more the best price pays than the worst on a typical stake, for example "$100 at 2.10 returns $210, against $195 for $100 at 1.95".

## Rules

- Name exchange and prediction market prices as such; they carry commission or fees.
- Quote `updated_at` with each price and say prices move before a bet is placed.
- Never tell the user what to bet or how much.

The user can see prices for a game at `https://dino.markets/odds` and work out a payout at `https://dino.markets/tools/odds-calculator/`.
