"""Scratchings, driver changes, off times and results as they happen, without fetching whole days again."""

from harness_racing import Client


def on_change(c: dict) -> None:
    line = f"{c['changed_at']} {c['racecourse']['name']} R{c['number']}: {', '.join(c['kinds'])}"
    if c["scratched"]:
        line += f" | scratched {c['scratched']}"
    if c["driver_changed"]:
        line += f" | new driver on {c['driver_changed']}"
    if c["off_was"]:
        line += f" | off was {c['off_was']}, now {c['off']}"
    print(line)


with Client() as hr:
    hr.changes.watch(on_change, country="SE", every=60)
