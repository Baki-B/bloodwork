"""A made-up table of hospital visits with faults put in on purpose, to see what a report looks like."""

from __future__ import annotations

import numpy as np
import pandas as pd

TARGET = "came_back"


def table(rows=1200) -> pd.DataFrame:
    """Everything in it is invented. The answer: did the patient come back within 30 days?"""
    r = np.random.default_rng(7)
    people = int(rows * 0.45)
    who = np.r_[np.arange(people), r.integers(0, people, rows - people)]
    r.shuffle(who)
    age = np.clip(r.normal(58, 17, people), 18, 97).round()[who]
    sick = r.normal(0, 1, people)[who]
    pressure = (92 + r.gamma(6, 6, rows) + 7 * np.maximum(sick, 0)).round()
    sugar = np.minimum(64 + r.gamma(4, 11, rows) + 9 * np.maximum(sick, 0), 150).round(1)  # the device shows no more than 150
    nights = 1 + r.poisson(np.exp(0.9 + 0.35 * sick))
    risk = 0.03 * (age - 58) + 0.9 * sick + 0.018 * (pressure - 128) + r.normal(0, 1.1, rows) - 1.0
    back = risk > 0
    ward = r.choice(["Cardiology", "Surgery", "Orthopedics", "Neurology"], rows, p=[0.34, 0.3, 0.21, 0.15])
    admitted = pd.Timestamp("2025-01-06") + pd.to_timedelta(np.sort(r.integers(0, 420, rows)), unit="D")
    d = pd.DataFrame(
        {
            "patient": [f"P{1000 + i}" for i in who],
            "admitted": admitted.strftime("%Y-%m-%d"),
            "discharged": (admitted + pd.to_timedelta(nights, unit="D")).strftime("%Y-%m-%d"),
            "zip": [f"{z:05d}" for z in r.choice([1040, 1075, 2139, 4101, 6510, 10025], rows)],
            "age": age.astype(int),
            "ward": ward,
            "ward_code": pd.Series(ward).map({"Cardiology": 11, "Surgery": 24, "Orthopedics": 31, "Neurology": 42}),
            "blood_pressure": pressure.astype(int),
            "blood_sugar": sugar,
            "nights": nights,
            "bill": [f"${x:,.2f}" for x in 900 + 1400 * nights + r.normal(0, 260, rows).round(2)],
            "insurance": r.choice(["public", "private"], rows, p=[0.7, 0.3]),
            "doctor": r.choice(["Dr. Müller", "Dr. Okafor", "Dr. Silva", "Dr. Tan"], rows),
            "second_visit_days": np.where(back, r.integers(1, 31, rows), 0),
            TARGET: np.where(back, "yes", "no"),
        }
    ).astype(object)

    def some(k):
        return r.choice(rows, k, replace=False)

    d.loc[some(31), "blood_pressure"] = 0
    d.loc[some(38), "blood_sugar"] = "?"
    d.loc[some(17), "ward"] = "cardiology "
    d.loc[some(3), "ward"] = "Orthopedcis"
    d.loc[some(1), "age"] = 640
    d.loc[some(1), "bill"] = "$412,500.00"
    wrong = some(2)
    d.loc[wrong, ["admitted", "discharged"]] = d.loc[wrong, ["discharged", "admitted"]].to_numpy()
    d.loc[r.choice(d.index[d["doctor"] == "Dr. Müller"], 14, replace=False), "doctor"] = "Dr. MÃ¼ller"
    copies = d.iloc[some(44)]
    return pd.concat([d, copies]).sort_values("admitted", kind="stable").reset_index(drop=True)
