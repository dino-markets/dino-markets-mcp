"""Offline capacity estimate for a repeated Dino current-price request. No fetch or scheduling."""
import argparse
import json
def estimate(games,updates,days,remaining,listed=0):
    if any(type(n)!=int or n<0 for n in (games,updates,days,remaining,listed)) or min(games,updates,days)<1:
        raise ValueError('Use whole counts, positive games, updates and days, and nonnegative headroom and listings.')
    rounds=updates*days
    per_round=games+listed
    cost=rounds*per_round
    return dict(priced_games_per_update=games,events_listed_per_update=listed,
                price_calls_minimum=rounds*((games+99)//100),estimated_credits=cost,
                fits_remaining=cost<=remaining,shortfall=max(0,cost-remaining),
                credits_left_if_affordable=remaining-cost if cost<=remaining else None,
                max_whole_updates_per_day=remaining//(days*per_round),
                assumption='One allowance window. Count priced games and each separately listed event. Excludes history and other usage.')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for field in ('games','updates','days','remaining','listed'):
        p.add_argument('--'+field,type=int,required=field!='listed',default=0)
    try:print(json.dumps(estimate(**vars(p.parse_args())),indent=2))
    except ValueError as e:p.error(str(e))
