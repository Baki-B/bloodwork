"""Runs the repair code of every finding on every real table and looks again.

usage: python audit/run_repairs.py OUT.json

Two questions for each finding: does the shown code run, and is the finding gone afterwards? And one for each table: does
the whole script run, and what is left after it?"""

import collections
import json
import os
import sys
import tempfile
import warnings
from concurrent.futures import ProcessPoolExecutor

import pandas as pd
from corpus import load

import bloodwork
from bloodwork.repair import LOOK, ORDER, code, reading

warnings.simplefilter("ignore")


def try_one(r, report, target):
    space = {"pd": pd}
    exec(reading(report.sample), space)
    lines = code(r, report.sample, target)
    if not lines:
        return "no code", ""
    try:
        exec(lines, space)
    except Exception as e:
        return "crash", f"{type(e).__name__}: {e}"[:200]
    if r.test in LOOK:
        return "shown", ""  # these are for a person to look at, nothing is changed
    if r.test == "codes_as_numbers":
        return ("gone" if all(f[1] in set(space["df"][f[0]]) for f in r.details["columns"]) else "left"), ""
    after = space["df"]
    if r.test != "date_trouble":  # dates would become text again in a file
        after.to_csv("after.csv", index=False)
        after = "after.csv"
    left = {x.test: x for x in bloodwork.check(after, target if target in space["df"] else None).findings}
    return ("left", f"{r.value:.4g} -> {left[r.test].value:.4g} | {lines[:200]}") if r.test in left else ("gone", "")


def one(table):
    out, here = [], os.getcwd()
    with tempfile.TemporaryDirectory() as folder:
        os.chdir(folder)
        try:
            table["frame"].to_csv("table.csv", index=False)
            report = bloodwork.check("table.csv", table["target"])
            target = report.target if report.usable else None
            out += [
                (r.test, *try_one(r, report, target), table["name"])
                for r in report.findings
                if r.test in (*ORDER, *LOOK, "codes_as_numbers")
            ]
            if report.findings:
                try:
                    exec(compile(report.script(), "script", "exec"), {})
                    out.append(("whole script", "runs", "", table["name"]))
                    out += [
                        ("after the script", x.test, "", table["name"])
                        for x in bloodwork.check("table.clean.csv", target).findings
                        if x.test in ORDER and x.test not in LOOK
                    ]
                except Exception as e:
                    out.append(("whole script", "crash", f"{type(e).__name__}: {e}"[:200], table["name"]))
        finally:
            os.chdir(here)
    return out


if __name__ == "__main__":
    tables = load()
    with ProcessPoolExecutor() as pool:
        rows = [r for found in pool.map(one, tables, chunksize=4) for r in found]
    json.dump(rows, open(sys.argv[1], "w"))
    print(len(tables), "tables")
    count = collections.Counter((a, b) for a, b, _, _ in rows)
    for test in dict.fromkeys(r[0] for r in rows):
        print(f"{test:20}", {b: k for (a, b), k in count.most_common() if a == test})
    for a, b, note, name in [r for r in rows if r[1] in ("crash", "left", "no code")][:60]:
        print(f"  {a} {b}: {name[-50:]} {note}".replace("\n", " ⏎ "))
