---
name: bet-calculator
description: Work out parlay, round robin, teaser, hedge, Kelly stake, expected value, implied probability, no-vig and odds conversion maths from live sportsbook and prediction market prices fetched from the dino.markets API. Use when the user asks what a bet pays, how to hedge, how much to stake, or what odds imply.
---

# Bet calculator with dino.markets prices

Fetch prices as in the `sports-odds` skill (`https://dino.markets/connect.md`), then do the sums below. Every sum has a free calculator page the user can check it on.

Work from the decimal `price`: what a stake of 1 returns, stake included. It is rounded to 3 decimals, so a result can differ from the calculator by a few cents: say "about".

- Only use books the user can bet at: pass `books` or `region` (`us`, `uk`, `eu`, `au`, `ca` and others). Name exchange and prediction market prices as such; they carry commission or fees.
- Fetching: one `GET https://api.dino.markets/v2/odds` with `event_ids` (up to 100 games, any leagues) returns every leg, at 1 credit for each game with prices. `GET https://api.dino.markets/v2/events` lists game ids at 1 credit for each game listed.
- dino has no win-chance forecasts. The no-vig chance from a sharp book is the market's view, not an edge; EV or Kelly built on it only measures price gaps between books.
- `updated_at` is when dino first saw that price, not when the book last confirmed it. Show the stake, the result and every price with its book and `updated_at`. Prices move before a bet is placed.
- The calculator pages open with sample prices that can be hours old. Tell the user to type in the prices you used; never call the pre-filled numbers live.

### Parlay

1. Price every leg at one book, the one the user names. If they name none, give each book that prices all the legs its own total and say which is highest. Never mix books inside one parlay.
2. Payout = stake x every leg's decimal price multiplied together. Profit = payout - stake. Implied chance = 1 / that product.
3. A pushed or void leg drops out at most books. Many books refuse or reprice legs from the same game, so do not multiply those; say so. The book may price the parlay its own way: the figure is an estimate.

The user can check it at `https://dino.markets/tools/parlay-calculator/`.

### Round robin

1. Get the legs (3 to 6), the parlay sizes (from 2 up to one fewer than the legs) and the stake on each parlay.
2. Price every leg at one book, as for a parlay.
3. List every way to pick each size from the legs. Bets = that count; total stake = bets x stake. Each parlay pays stake x its legs' prices multiplied together, only if all its legs win.
4. Show the bets, the total stake, the return if every leg wins, and the lowest and highest return if one leg loses (drop every parlay holding that leg).

The user can check it at `https://dino.markets/tools/round-robin-calculator/`.

### Teaser

1. Get the stake, the teaser points and each leg's spread or total. The teaser price is the book's own for that number of legs and points: ask for it, since the API returns single-game lines, not teaser prices.
2. Fill in each leg's current line from the API if the user has none.
3. Add the points to the spread number: -7.5 with 6 points becomes -1.5, and +2.5 becomes +8.5. An Over's total drops by the points and an Under's rises. Payout = stake x the teaser's decimal price.
4. Break-even per leg = (1 / price) to the power of 1 / legs. A teaser only pays off on average when the moved lines win more often than that.

The user can check it at `https://dino.markets/tools/teaser-calculator/`.

### Odds payout

1. Get the stake and the price; fetch it if the user names a game and side.
2. Payout = stake x decimal price, stake included. Profit = payout - stake.
3. American +150 is the profit on 100; -110 is what is staked to win 100.

The user can check it at `https://dino.markets/tools/odds-calculator/`.

### Odds conversion

1. The API already returns `price` (decimal) and `american` for every outcome: quote those rather than converting again.
2. To decimal: plus American is 1 + price / 100, minus American is 1 + 100 / (price without its sign), a fraction a/b is 1 + a / b.
3. From decimal: 2.00 or more is +(decimal - 1) x 100 in American, under 2.00 is -100 / (decimal - 1). As a fraction, give the nearest common fraction to decimal - 1.

The user can check it at `https://dino.markets/tools/odds-converter/`.

### Implied probability and no-vig

1. Implied chance = 1 / decimal price. It includes the book's margin.
2. For the margin, fetch every side of one market at one book and one line (home, away and draw where there is one) and add their implied chances; the excess over 1 is the margin.
3. No-vig chance of a side = its implied chance / that sum; fair odds = 1 / no-vig chance. This shares the margin in proportion, one of several methods.

The user can check it at `https://dino.markets/tools/no-vig-calculator/` and `https://dino.markets/tools/implied-probability-calculator/`.

### Expected value

1. Get the stake, the price and the user's own win chance. If they have none, offer the no-vig chance from a sharp book and say what it is.
2. EV = stake x (price - 1) x chance - stake x (1 - chance). Break-even chance = 1 / price.
3. EV is an average over many bets; a single bet can still lose.

The user can check it at `https://dino.markets/tools/expected-value-calculator/`.

### Kelly stake

1. Get the bankroll and the user's own win chance, or offer the no-vig chance as for expected value.
2. Take the price they would bet at, at a book they can use.
3. Kelly share = (chance x price - 1) / (price - 1). The formula's stake = share x bankroll. At 0 or below the formula gives no stake: say it shows no edge at that chance.
4. Give half and quarter Kelly too (the share x 0.5 or 0.25), and say full Kelly assumes the chance is exactly right.

The user can check it at `https://dino.markets/tools/kelly-criterion-calculator/`.

### Hedge

1. Only for a two-way market on the same line. A draw or an outright has more outcomes, and one hedge bet cannot cover them: say so.
2. Get the first bet's stake and decimal price (for a parlay, its stake and the legs' product), then the best current price on the other side at a book the user can use.
3. Hedge stake = first stake x first price / hedge price. Either result pays about first stake x first price; profit either way = that - first stake - hedge stake. Below 0 the hedge only shrinks the loss: say so.
4. Show what the first bet alone pays if it wins and loses, next to the hedged result.

The user can check it at `https://dino.markets/tools/hedge-calculator/`.

### Arbitrage

1. Fetch the games once and take the best price on each side of one market at the same line, across books the user can use (all three sides where there is a draw).
2. Sum = the sides' 1 / price. Under 1 is an arbitrage; at or over 1 is not.
3. Stake on a side = total stake x (1 / price) / sum, to the cent; every result then returns about total stake / sum.
4. A gap with an old `updated_at`, or in a game already under way, is likely stale. Prices move, books limit stakes and void mistakes, and two books may settle a result differently.

The user can check it at `https://dino.markets/tools/arbitrage-calculator/`.

## Never

- Tell the user what to bet or how much. Give the formula's result and what it assumes.
- Call a price live without its `updated_at`.
