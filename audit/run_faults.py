"""Puts every fault of faults.py into real tables and counts how often the report points at it.

usage: python audit/run_faults.py OUT.json [plain] [answer] [pair] [only=copied_rows,spelling] [seed=12]

A fault counts as found when a fitting test raises a flag and names the damaged column. "Other" are flags of tests that
have nothing to do with the fault and were quiet before (see CONSEQUENCES in faults.py)."""

import collections
import json
import sys
import tempfile
import time
import traceback
import warnings
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import faults as F
import numpy as np
from corpus import pick

import bloodwork

warnings.simplefilter("ignore")


def run(d, target=None, other=None):
    """Always through a real file, because that is where most faults live."""
    with tempfile.TemporaryDirectory() as folder:
        a, b = Path(folder) / "a.csv", None
        d.to_csv(a, index=False)
        if other is not None:
            b = Path(folder) / "b.csv"
            other.to_csv(b, index=False)
        return {r.test: (r.level, json.dumps(r.details, default=str)) for r in bloodwork.check(a, target, b).results}


def split(d, rng):
    order, cut = rng.permutation(len(d)), len(d) * 2 // 3
    return d.iloc[order[:cut]].reset_index(drop=True), d.iloc[order[cut:]].reset_index(drop=True)


def one(job):
    kind, table = job
    d, t, name = table["frame"], table["target"], table["name"]

    def chance(*what):
        return np.random.default_rng(zlib.crc32(repr((name, *what)).encode()))

    two = split(d, chance("split")) if kind == "pair" else None
    before = run(two[0], t, two[1]) if two else run(d, t)
    out = [{"fault": None, "data": name, "flags": [k for k, v in before.items() if v[0]]}]
    for fault, make, doses, expected in {"plain": F.PLAIN, "answer": F.ANSWER, "pair": F.PAIR}[kind]:
        for dose in doses:
            r = chance(fault, dose)
            got = make(*two, r, dose, t) if two else make(d, r, dose, t=t, kind=table["kind"])
            if got is None:
                continue  # this table has no column that the fault fits
            *frames, column = got
            if column is None and any(before.get(e, (0,))[0] for e in expected):
                continue  # already there, nothing to learn
            try:
                after = run(frames[0], t, frames[1] if two else None)
            except Exception:
                out.append({"fault": fault, "dose": dose, "data": name, "error": traceback.format_exc()[-400:]})
                continue
            flagged = [e for e in expected if after.get(e, (0,))[0]]
            named = column is None or any(
                json.dumps(str(column)) in after[e][1] or str(column).startswith("zz_") and "zz_" in after[e][1] for e in flagged
            )
            other = [
                k for k, v in after.items() if v[0] and not before.get(k, (0,))[0] and k not in expected | F.CONSEQUENCES.get(fault, set())
            ]
            out.append({"fault": fault, "dose": dose, "data": name, "found": bool(flagged) and named, "other": other})
    return out


def show(rows):
    keys = dict.fromkeys((r["kind"], r["fault"], r["dose"]) for r in rows if "found" in r)
    print(f"{'':8}{'fault':18}{'dose':>6}{'tables':>8}{'found':>8}{'other':>8}   other flags that came along")
    for k in keys:
        some = [r for r in rows if "found" in r and (r["kind"], r["fault"], r["dose"]) == k]
        other = collections.Counter(x for r in some for x in r["other"])
        print(
            f"{k[0]:8}{k[1]:18}{k[2]:>6}{len(some):8}{sum(r['found'] for r in some) / len(some):8.0%}{sum(bool(r['other']) for r in some) / len(some):8.0%}   "
            + " ".join(f"{a}:{b}" for a, b in other.most_common(4))
        )


if __name__ == "__main__":
    out, *words = sys.argv[1:]
    want = [w for w in words if "=" not in w] or ["plain", "answer", "pair"]
    only = next((w[5:].split(",") for w in words if w.startswith("only=")), None)
    if only:
        for kind in ("PLAIN", "ANSWER", "PAIR"):
            setattr(F, kind, [f for f in getattr(F, kind) if f[0] in only])
    plain, answer = pick(next((int(w[5:]) for w in words if w.startswith("seed=")), 11))
    jobs = [(kind, d) for kind, pool in (("plain", plain), ("answer", answer), ("pair", answer + plain[:60])) if kind in want for d in pool]
    start = time.time()
    with ProcessPoolExecutor() as pool:
        rows = [{**r, "kind": job[0]} for job, found in zip(jobs, pool.map(one, jobs, chunksize=2)) for r in found]
    json.dump(rows, open(out, "w"))
    show(rows)
    wrong = [r for r in rows if "error" in r]
    print(f"{len(jobs)} tables, {len(rows)} runs, {time.time() - start:.0f} s, {len(wrong)} errors")
    for r in wrong[:10]:
        print("  ", r["fault"], r["data"], r["error"].splitlines()[-1])
