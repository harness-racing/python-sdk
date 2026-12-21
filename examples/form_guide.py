"""A form guide for one race, and the top-rated horses in a country (Analyst plan)."""

from harness_racing import Client

with Client() as hr:
    race = next(hr.racecards.list("tomorrow", country="SE").items(max=1))
    print(f"{race['racecourse']['name']} R{race['number']} {race.get('name', '')}")
    for r in hr.stats.form_guide(race["id"]):
        print(f"  {r['number']:>2} {r['horse']['name']:<24} form {r['form']:<10} last figure {r.get('last_figure', '-')}, "
              f"driver wins {r.get('driver_win_rate', 0):.1f}%, post wins {r.get('post_win_share', 0):.1f}%")

    print("\nTop rated in Sweden:")
    for h in hr.ratings.horses(country="SE", min_figures=3).items(max=10):
        print(f"  {h['rank']:>2} {h['horse']['name']:<24} {h['rating']} (best {h['best']}, {h['figures']} figures, last ran {h['last_run']})")
