"""Wrong answers in tables that the judge never saw while it learnt (tools/build_judge.py): PMLB tables that are too large or
too wide for the corpus, and a few famous ones.

usage: python audit/run_unseen.py OUT.json          (the famous ones go into the folder famous of BLOODWORK_DATA)"""

import json
import sys
import warnings
import zlib
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from corpus import DATA, load

import bloodwork
from bloodwork.sample import read

warnings.simplefilter("ignore")
FAMOUS = {
    "banknote_authentication.csv": None,
    "mammography.csv": None,
    "telco.csv": "Churn",
    "hotels.csv": "is_canceled",
    "Churn_Modelling.csv": "Exited",
    "california.csv": "median_house_value",
    "diamonds.csv": "price",
    "melbourne.csv": "Price",
    "abalone.csv": None,
    "autompg.csv": "mpg",
}
DAMAGE = {
    "class": [("any other answer", 0.02), ("any other answer", 0.05), ("any other answer", 0.1)],
    "number": [
        ("the number of another row", 0.02),
        ("the number of another row", 0.05),
        ("the number of another row", 0.1),
        ("a slipped point", 0.02),
        ("a slipped point", 0.05),
    ],
}


def tables():
    known = {d["name"] for d in load()}
    for p in sorted((DATA / "src" / "pmlb_files").glob("*.tsv.gz")):
        if p.name not in known and not p.name.startswith(
            ("kddcup", "first_principles")
        ):  # the first is too large to be worth the wait, the others are formulas
            yield p, "target"
    for name, target in FAMOUS.items():
        if (DATA / "famous" / name).exists():
            yield DATA / "famous" / name, target


def one(job):
    path, target = job
    s = read(path)
    d = pd.DataFrame({c.name: ["" if k < 0 else c.text(k) for k in c.codes] for c in s.columns})
    d = d if len(d) <= 12_000 else d.sample(12_000, random_state=0).reset_index(drop=True)
    target = target or d.columns[-1]
    out = []
    first = bloodwork.check(d, target)
    if len(d) < 100 or not first.usable or not any(r.test == "wrong_answers" for r in first.results):
        return out
    kind = "class" if any(r.test == "class_balance" for r in first.results) else "number"
    for how, dose, seed in [("", 0, 0)] + [(how, dose, seed) for how, dose in DAMAGE[kind] for seed in range(3)]:
        r = np.random.default_rng(zlib.crc32(f"{path.name}{how}{dose}{seed}".encode()))
        v = d[target].to_numpy(dtype=object).copy()
        rows = np.flatnonzero(v != "")
        rows = r.choice(rows, max(1, round(dose * len(rows))), replace=False) if how else rows[:0]
        if how == "any other answer":
            kinds = np.unique(v[v != ""])
            v[rows] = [r.choice(kinds[kinds != x]) for x in v[rows]]
        elif how == "the number of another row":
            v[rows] = r.choice(v[v != ""], len(rows))
        elif how == "a slipped point":
            v[rows] = [f"{float(x) * r.choice([10, 0.1]):.6g}" for x in v[rows]]
        wrong = v != d[target].to_numpy()
        report = bloodwork.check(d.assign(**{target: v}), target) if how else first
        w = report["wrong_answers"]
        at = np.array(w.details["at"], int)
        out.append(
            {
                "table": path.name,
                "kind": kind,
                "how": how,
                "dose": dose,
                "found": bool(w.level),
                "rows": len(d),
                "points": report["signal"].value,
                "right": float(wrong[at].mean()) if len(at) else None,
                "first ten": float(wrong[at[:10]].mean()) if len(at) else None,
            }
        )
    return out


if __name__ == "__main__":
    with ProcessPoolExecutor() as pool:
        rows = [r for x in pool.map(one, list(tables())) for r in x]
    json.dump(rows, open(sys.argv[1], "w"))
    T = pd.DataFrame(rows)
    clean = T[T.how == ""].set_index("table").points
    T["knows"] = np.where(T.table.map(clean) >= 70, "test model knows 70 points or more", "less")
    for by in (["kind", "how", "dose"], ["kind", "knows", "how", "dose"]):
        print(
            T.groupby(by)
            .agg(tables=("table", "nunique"), found=("found", "mean"), first_ten_wrong=("first ten", "mean"))
            .round(2)
            .to_string(),
            "\n",
        )
    print("of the rows named in tables that were found, wrong:", T[T.found & (T.how != "")].groupby("kind").right.mean().round(2).to_dict())
