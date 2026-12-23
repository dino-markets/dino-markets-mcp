---
name: bet-calculator
description: Calculate odds conversions, implied probability, no-vig splits, returns, parlays, round robins, teasers, expected value, Kelly or hedge examples from supplied numbers. Use for arithmetic without a live lookup.
---

# Odds arithmetic

Work offline from numbers given in the request. Use fictional examples for stake or payout math. Do not turn live quotes into wagering instructions or suggest a personal stake. Ask for missing inputs. Never fetch prices, sign in or spend credits for a calculation. Use finite decimal odds greater than one, positive stakes and probabilities from zero to one. Keep full precision until rounding the result. State assumptions, separate total return from profit and never give personalized wagering advice. Use independent inputs for hypothetical probability calculations. No-vig prices are market estimates, not forecasts.

### Parlay

1. Price every leg at one book, the one the user names. If they name none, give each book that prices all the legs its own total and say which is highest. Never mix books inside one parlay.
2. Payout = stake x every leg's decimal price multiplied together. Profit = payout - stake. Implied chance = 1 / that product.
3. A pushed or void leg drops out at most books. Many books refuse or reprice legs from the same game, so do not multiply those; say so. The book may price the parlay its own way: the figure is an estimate.

### Round robin

1. Get the legs (3 to 6), the parlay sizes (from 2 up to one fewer than the legs) and the stake on each parlay.
2. Price every leg at one book, as for a parlay.
3. List every way to pick each size from the legs. Bets = that count; total stake = bets x stake. Each parlay pays stake x its legs' prices multiplied together, only if all its legs win.
4. Show the bets, the total stake, the return if every leg wins, and the lowest and highest return if one leg loses (drop every parlay holding that leg).

### Teaser

1. Get the stake, the teaser points and each leg's spread or total. The teaser price is the book's own for that number of legs and points: ask for it, since the API returns single-game lines, not teaser prices.
2. Ask for any missing line.
3. Add the points to the spread number: -7.5 with 6 points becomes -1.5, and +2.5 becomes +8.5. An Over's total drops by the points and an Under's rises. Payout = stake x the teaser's decimal price.
4. Break-even per leg = (1 / price) to the power of 1 / legs. This assumes independent legs with equal chances and no pushes.

### Odds payout

1. Get the stake and the price; ask if either is missing.
2. Payout = stake x decimal price, stake included. Profit = payout - stake.
3. American +150 is the profit on 100; -110 is what is staked to win 100.

### Odds conversion

1. Reject American odds with magnitude below 100 and invalid fractions.
2. To decimal: plus American is 1 + price / 100, minus American is 1 + 100 / (price without its sign), a fraction a/b is 1 + a / b.
3. From decimal: 2.00 or more is +(decimal - 1) x 100 in American, under 2.00 is -100 / (decimal - 1). As a fraction, give the nearest common fraction to decimal - 1.

### Implied probability and no-vig

1. Implied chance = 1 / decimal price. A single price alone does not reveal the margin or fair chance. Never infer whether fair probability is higher or lower from that price alone.
2. For the margin, include every side of one market at one book and one line (home, away and draw where there is one) and add their implied chances; the excess over 1 is the margin.
3. No-vig chance of a side = its implied chance / that sum; fair odds = 1 / no-vig chance. This shares the margin in proportion, one of several methods.

### Expected value

1. Get the stake, the price and the user's own win chance. If the price is missing, ask for it. If only the stake or chance is missing, show the break-even threshold only.
2. EV = stake x (price - 1) x chance - stake x (1 - chance). Break-even chance = 1 / price.
3. EV is an average over many bets; a single bet can still lose.

### Kelly stake

1. Get the bankroll and the user's own win chance for a hypothetical example.
2. Use the supplied price.
3. Kelly share = (chance x price - 1) / (price - 1). The formula's stake = share x bankroll. At 0 or below the formula gives no stake: say it shows no edge at that chance.
4. Give half and quarter Kelly too (the share x 0.5 or 0.25), and say full Kelly assumes the chance is exactly right.

### Hedge

1. Require exactly two mutually exclusive and exhaustive outcomes under matching settlement rules. Exclude pushes, voids, fees and uncovered draws. For a parlay, all other legs must already have won.
2. Get the first bet's stake and decimal price (for a parlay, its stake and the legs' product), then the supplied opposite price.
3. Hedge stake = first stake x first price / hedge price. Either result pays about first stake x first price; profit either way = that - first stake - hedge stake. A negative result means a loss in either outcome.
4. Show what the first bet alone pays if it wins and loses, next to the hedged result.

### Arbitrage

Require mutually exclusive, exhaustive outcomes under identical rules, including a draw where relevant. Exclude pushes or voids unless modeled. Use finite decimal prices above one. For commission on winnings, use 1 + (price − 1) × (1 − commission rate) before choosing the best eligible price for each outcome. Exclude unknown or unsupported fees. If any outcome lacks a usable price, ask for it. Sum the reciprocals of the selected prices. Below one indicates a theoretical gap after modeled fees, before rounding. The probability gap is 1 − sum. The hypothetical return rate is 1 / sum − 1. Never imply a guaranteed return.
