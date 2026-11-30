---
name: arbitrage-finder
description: Scan live odds across sportsbooks and prediction markets for arbitrage, where the best prices on every side of a market add up to less than 100% implied, and work out the stake split, using the dino.markets API. Use when the user asks to find arbs, sure bets or price gaps between books.
---

# Arbitrage finder with dino.markets

Connect and call the API as in the `sports-odds` skill (`https://dino.markets/connect.md`).

## Steps

1. Ask which books the user can bet at, or their region, and pass `books` or `region`. An arb at a book they cannot use is no arb.
2. Get game ids free (with a key) from `GET https://api.dino.markets/v2/events?league=…`, then one `GET https://api.dino.markets/v2/odds` with `event_ids` (up to 100 games) and `limit=100` (1 credit).
3. For each market and line, take the best `price` on each side across books (all three sides where there is a draw). Compare only the same line.
4. Sum = the sides' 1 / price. Under 1 is an arbitrage; the margin is 1 - sum.
5. Stake on a side = total stake x (1 / price) / sum, rounded to the cent. Every result then returns about total stake / sum.
6. Show each side's book, price, stake and `updated_at`, the return and the profit, as arithmetic, not as bets to place.

## Rules

- A gap with an old `updated_at`, or in a game already under way (`live: true`), is likely stale or about to move. Say so.
- Books limit stakes, void mistaken prices and may settle a result differently. Exchanges and prediction markets charge fees that can erase a thin margin.
- Never promise a profit and never tell the user what to bet.

The user can check the split at `https://dino.markets/tools/arbitrage-calculator/`.
