"""How often did the favourite win yesterday, country by country? Works on the free key.

Run: HARNESS_RACING_API_KEY=your-key python examples/favourites_yesterday.py
"""

from collections import defaultdict

from harness_racing import Client

races = defaultdict(list)
with Client() as hr:
    for row in hr.results.yesterday().rows():
        if row["status"] == "finished" or row["place"]:
            races[row["country"], row["race_id"]].append(row)

won, run = defaultdict(int), defaultdict(int)
for (country, _), runners in races.items():
    priced = [r for r in runners if r["odds"]]
    if priced and any(r["place"] == 1 for r in runners):
        run[country] += 1
        won[country] += min(priced, key=lambda r: r["odds"])["place"] == 1

for country in sorted(run, key=lambda c: -run[c]):
    print(f"{country}: the favourite won {won[country]} of {run[country]} races")
