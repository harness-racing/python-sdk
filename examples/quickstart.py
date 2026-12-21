"""Yesterday's Swedish results, every runner: works on the free key.

Run: HARNESS_RACING_API_KEY=your-key python examples/quickstart.py
"""

from harness_racing import Client

with Client() as hr:
    for race in hr.results.yesterday(country="SE").items():
        print(f"{race['date']} {race['racecourse']['name']} R{race['number']} {race.get('name') or ''}, {race.get('distance_m')} m")
        for r in race["runners"]:
            print(f"   {r.get('place') or '-':<3} {r['number']:>2} {r['horse']['name']:<24} km {r.get('km_time') or '':<7} odds {r.get('odds') or ''}")
