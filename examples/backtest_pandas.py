"""A month of French results into pandas, one file per day (Archive plan): how often does the favourite win, by racecourse?"""

import io
from datetime import date, timedelta

import pandas as pd

from harness_racing import Client

frames = []
with Client() as hr:
    day = date(2025, 6, 1)
    while day <= date(2025, 6, 30):
        csv = hr.archive.download_day(day, "csv", country="FR")
        frames.append(pd.read_csv(io.BytesIO(csv)))
        day += timedelta(days=1)

runners = pd.concat(frames)
runners = runners[runners["odds"].notna() & (runners["odds"] > 0)]
fav = runners.loc[runners.groupby("race_id")["odds"].idxmin()]
by_course = fav.assign(won=fav["place"] == 1).groupby("racecourse")["won"].agg(["count", "mean"])
print(by_course.sort_values("count", ascending=False).head(15).to_string(float_format=lambda x: f"{100 * x:.1f}%"))
