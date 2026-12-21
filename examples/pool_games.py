"""Yesterday's V75, V85 and V86: legs, winning numbers and payouts (payouts on the Analyst plan)."""

from harness_racing import Client

with Client() as hr:
    for game in hr.games.list(type=["V75", "V85", "V86"]):
        print(f"{game['type']} {game['date']}")
        for leg in game["legs"]:
            print(f"  leg {leg['leg']}: {leg['race']['racecourse']['name']} R{leg['race']['number']}, winners {leg.get('winners')}")
        payouts = game.get("payouts") or {}
        for t in payouts.get("tiers") or []:
            print(f"  {t['correct']} correct: {t['payout']} {payouts.get('currency')} ({t['winning_systems']} systems)")
