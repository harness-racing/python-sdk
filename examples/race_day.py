"""Tonight's card in one call: every meeting, race and runner with its form line and the latest price."""

from harness_racing import Client

with Client() as hr:
    for meeting in hr.days.get("today", country=["SE", "NO"]).items():
        print(f"\n== {meeting['racecourse']['name']} ({meeting['country']}), first off {meeting['first_off']}")
        for race in meeting["card"]:
            print(f"  R{race['number']} {race['off']}")
            for r in race["runners"]:
                print(f"    {r['number']:>2} {r['horse']['name']:<24} form {r.get('form_line') or '':<10} "
                      f"{r.get('days_since', '?')} days off, price {r.get('odds_now') or '-'}")
