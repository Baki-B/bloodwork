"""The real tables of the audit: the same public datasets as in docs/reference.md, as frames of raw text.

They are only parsed as CSV, never executed. BLOODWORK_DATA names the folder that holds the clones in src/ and the
measured.json that tools/build_reference.py writes."""

import gzip
import io
import json
import os
import pickle
import random
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
DATA = Path(os.environ.get("BLOODWORK_DATA", HERE / "data"))
CACHE = DATA / "corpus.pkl"
sys.path[:0] = [str(HERE.parent / "tools"), os.environ.get("BLOODWORK_SRC", str(HERE.parent / "src"))]


def build():
    """Tables with 100 to 20,000 rows and 3 to 60 columns."""
    import build_reference

    measured = {(r[0], r[1]): r for r in json.load(open(DATA / "measured.json"))["rows"]}
    out = []
    for repo, name, data, target in build_reference.files(DATA / "src"):
        r = measured.get((repo, name))
        if not r or not 100 <= r[2] <= 20000 or r[3] > 60:
            continue
        try:
            text = (gzip.decompress(data) if name.endswith(".gz") else data).decode("utf-8-sig")
            d = pd.read_csv(io.StringIO(text), sep="\t" if ".tsv" in name else ",", dtype=str, keep_default_na=False)
        except (UnicodeDecodeError, ValueError):
            continue
        if repo.endswith("Rdatasets") and "rownames" in d:
            d = d.drop(columns="rownames")
        if len(d) != r[2] or d.shape[1] < 3 or d.columns.duplicated().any() or any(str(c).startswith("Unnamed") for c in d.columns):
            continue
        out.append({"repo": repo, "name": name, "frame": d, "target": target, "kind": r[4]})
    pickle.dump(out, open(CACHE, "wb"))
    return out


def load():
    return pickle.load(open(CACHE, "rb")) if CACHE.exists() else build()


def pick(seed=11):
    """150 tables without a known answer column, spread over the sources, and every benchmark table with one.

    The rules were tuned while looking at the tables of seed 11. Another seed draws others."""
    every, chance, plain = load(), random.Random(seed), []
    for repo, k in (
        ("vincentarelbundock_Rdatasets", 70),
        ("rfordatascience_tidytuesday", 45),
        ("fivethirtyeight_data", 25),
        ("mwaskom_seaborn-data", 10),
    ):
        pool = [d for d in every if d["repo"] == repo]
        plain += chance.sample(pool, min(k, len(pool)))
    return plain, [d for d in every if d["target"]]
