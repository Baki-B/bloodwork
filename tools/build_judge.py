"""Teaches bloodwork what wrong answers look like, and writes src/bloodwork/judge.json.

Public tables get a column to predict, and then some of its answers are swapped on purpose: any row for any other answer, for the
answer that looks most alike, or always one answer for one other. Numbers get the number of another row or a slipped decimal
point. The judge learns to tell such a table from an untouched one. It is examined on tables that are no relatives of those it
learnt from, and its limit is set so that it raises a false alarm in 10 of 100 untouched benchmark tables.

usage: BLOODWORK_DATA=folder python tools/build_judge.py       (needs scikit-learn; a quarter of an hour with a C compiler, see forest.c)"""

import collections
import ctypes
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import warnings
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "src"), str(HERE.parent / "audit")]

from corpus import load  # noqa: E402

from bloodwork.answer import Target  # noqa: E402
from bloodwork.forest import DEPTH, points, votes  # noqa: E402
from bloodwork.sample import Sample  # noqa: E402
from bloodwork.suspect import cautious, class_doubt, class_evidence, number_evidence  # noqa: E402

warnings.simplefilter("ignore")
CHECK = {
    "class": [("any", 0.02), ("any", 0.05), ("any", 0.1), ("one way", 0.05), ("near", 0.05)],
    "number": [("other row", 0.02), ("other row", 0.05), ("other row", 0.1), ("point", 0.02), ("point", 0.05)],
}
SIZES = (0, 1500, 600, 200)  # the same table in smaller pieces, because few rows look different from many
TREES = 160


def fast():
    """The same forest, compiled. None when there is no compiler."""
    if not shutil.which("cc"):
        return None
    made = Path(tempfile.gettempdir()) / f"bloodwork_forest_{zlib.crc32((HERE / 'forest.c').read_bytes())}.so"
    if not made.exists():
        subprocess.run(["cc", "-O3", "-shared", "-fPIC", "-o", f"{made}.{os.getpid()}", str(HERE / "forest.c"), "-lm"], check=True)
        os.replace(f"{made}.{os.getpid()}", made)
    return ctypes.CDLL(str(made)).votes


COMPILED = fast()


def ask(X, category, y, k, seed, trees=TREES):
    if COMPILED:
        X, n = np.ascontiguousarray(X, np.int16), len(y)
        said, count = np.zeros((n, max(k, 1))), np.zeros(n)
        classes, numbers = np.asarray(y if k else np.zeros(n), np.int32).copy(), np.asarray(y, float).copy()

        def at(a):
            return a.ctypes.data_as(ctypes.c_void_p)

        COMPILED(
            at(X),
            at(np.asarray(category, np.uint8).copy()),
            at(classes),
            at(numbers),
            n,
            len(X),
            k,
            ctypes.c_double(0.65),
            trees,
            int(np.clip(len(X), 6, 16)),
            DEPTH,
            ctypes.c_uint64(seed),
            at(said),
            at(count),
        )
        return said / np.maximum(count, 1)[:, None]
    rng = np.random.default_rng(seed)
    return votes(X, category, y, k, [rng.random(len(y)) < 0.65 for _ in range(trees)], rng)[0]


def answers(d):
    """The grids of one table: with its own answer column, or with up to one class and one number that the other columns say something about."""
    rng, f = np.random.default_rng(zlib.crc32(d["name"].encode())), d["frame"]
    f = f if len(f) <= 6000 else f.iloc[np.sort(rng.permutation(len(f))[:6000])]
    s, out = Sample(f, raw=True), {}
    names = [d["target"]] if d["target"] else [s.columns[i].name for i in rng.permutation(len(s.columns))]
    if len(f) < 100 or len(s.columns) < 4:
        return []
    for name in names[:12]:
        t = Target(s, name)
        kind = "class" if t.is_class else "number"
        if (
            kind in out
            or not t.usable
            or t.k > 30
            or t.is_class
            and np.sort(np.bincount(t.y))[-2] < 20
            or not t.is_class
            and t.column.distinct <= 25
            or t.column.is_label
        ):
            continue
        _, X, category = t._grid
        y = t.y[t.pick]
        if len(X) >= 3 and (d["target"] or 20 <= points(ask(X, category, y, t.k, 1, 40), np.ones(len(y), bool), y, t.k) <= 99.7):
            out[kind] = {
                "name": d["repo"] + "/" + d["name"],
                "bench": bool(d["target"]),
                "kind": kind,
                "X": X,
                "category": category,
                "y": y,
                "k": t.k,
                "values": None if t.is_class else t.values[t.pick],
            }
    return list(out.values())


def rank(v):
    _, i, c = np.unique(v, return_inverse=True, return_counts=True)
    return ((np.cumsum(c) - (c - 1) / 2) / len(v))[i]


def damage(y, k, how, dose, rng, said):
    """y: the class of every row, or its number. Returns the answers with some of them wrong."""
    y, n = y.copy(), len(y)
    at = rng.choice(n, max(2, round(dose * n)), replace=False)
    if how == "any":
        y[at] = (y[at] + rng.integers(1, k, len(at))) % k
    elif how == "near":
        y[at] = np.where(np.arange(k) == y[at][:, None], -1, said[at]).argmax(1)
    elif how == "one way":
        many = np.argsort(-np.bincount(y, minlength=k))
        a, b = many[:2] if rng.random() < 0.5 else many[1::-1]
        pool = np.flatnonzero(y == a)
        y[rng.choice(pool, min(len(at), int(0.4 * len(pool))), replace=False)] = b
    elif how == "other row":
        y[at] = rng.choice(y, len(at))
    elif how == "point":
        y[at] = y[at] * np.where(rng.random(len(at)) < 0.5, 10, 0.1)
    return y


def runs(d):
    """Evidence from one table, untouched and damaged, for learning (any dose) and for the exam (fixed doses)."""
    out = []
    for t in answers(d):
        for size in SIZES:
            rng, n = np.random.default_rng(zlib.crc32(f"{t['name']}{t['kind']}{size}".encode())), len(t["y"])
            if size and n < 1.4 * size:
                continue
            at = np.sort(rng.permutation(n)[:size]) if size else np.arange(n)
            X = t["X"][:, at]
            truth = np.unique(t["y"][at], return_inverse=True)[1] if t["k"] else t["values"][at]
            k = int(truth.max()) + 1 if t["k"] else 0
            if len(np.unique(truth)) < (2 if k else 10):
                continue
            said = ask(X, t["category"], truth, k, 5, 80) if k else None
            hows = ["any", "any", "near", "one way"] if k else ["other row", "other row", "point"]
            todo = [("", 0.0, "learn")] + [
                (str(rng.choice(hows)), float(np.exp(rng.uniform(np.log(0.01), np.log(0.25)))), "learn") for _ in range(4)
            ]
            todo += [("", 0.0, "exam")] + [(*x, "exam") for x in CHECK[t["kind"]]] if not size else []
            for how, dose, use in todo:
                y = damage(truth, k, how, dose, rng, said) if how else truth
                wrong = y != truth
                if how and wrong.sum() < 2:
                    continue
                ranks = y if k else rank(y)
                v = ask(X, t["category"], ranks, k, int(rng.integers(1 << 30)))
                doubt = class_doubt(v, y) if k else np.abs(ranks - v[:, 0])
                keep = doubt >= 0.2
                out.append(
                    {
                        "name": t["name"],
                        "bench": t["bench"],
                        "kind": t["kind"],
                        "use": use,
                        "how": how,
                        "dose": dose,
                        "wrong": int(wrong.sum()),
                        "doubt": doubt[keep].astype(np.float32),
                        "hit": wrong[keep],
                        "evidence": class_evidence(v, y, k) if k else number_evidence(v[:, 0], ranks),
                    }
                )
    return out


def families(tables):
    """Versions of the same table stay together, or the judge would be examined on what it has learnt by heart."""
    names = [d["repo"] + "/" + d["name"] for d in tables]
    leader = {n: n for n in names}

    def root(n):
        while leader[n] != n:
            n = leader[n]
        return n

    columns = [frozenset(str(c).casefold() for c in d["frame"].columns) for d in tables]
    common, by, both = collections.Counter(c for x in columns for c in x), collections.defaultdict(list), collections.Counter()
    for i, x in enumerate(columns):
        for c in x:
            if common[c] <= 200:
                by[c].append(i)
    for group in by.values():
        both.update((a, b) for i, a in enumerate(group) for b in group[i + 1 :])
    for (a, b), k in both.items():
        if k >= 3 and k >= 0.4 * min(len(columns[a]), len(columns[b])) or k >= 2 and len(tables[a]["frame"]) == len(tables[b]["frame"]):
            leader[root(names[a])] = root(names[b])
    first = {}
    for n in names:  # benchmark sets about the same thing under other names
        for word in (
            "hypo|allbp|allrep|hyper|dis\\.|thyroid",
            "colic",
            "heart",
            "boxing",
            "waveform",
            "satimage|satellite",
            "breast_cancer",
            "led",
            "monk",
            "credit",
            "chess|kr_vs",
            "mushroom|agaricus",
            "cpu",
            "mfeat",
            "wine",
            "geyser",
            "titanic",
            "penguin",
            "iris",
            "cars|mpg",
        ):
            if re.search(word, n.split("/")[-1], re.I):
                leader[root(n)] = root(first.setdefault(word, n))
    return {n: root(n) for n in names}


def learn(kind, X, y, weight):
    if kind == "number":
        mean, sd = X.mean(0), X.std(0) + 1e-9
        m = LogisticRegression(C=100, max_iter=5000).fit((X - mean) / sd, y, sample_weight=weight)
        w = m.coef_[0] / sd
        return {"weights": [float(f"{v:.5g}") for v in w], "base": float(m.intercept_[0] - w @ mean)}
    m = HistGradientBoostingClassifier(
        max_iter=80,
        learning_rate=0.05,
        max_leaf_nodes=8,
        min_samples_leaf=300,
        l2_regularization=1,
        max_features=0.3,
        early_stopping=False,
        random_state=0,
    )
    m.fit(X, y, sample_weight=weight)
    trees = []
    for stage in m._predictors:
        nodes = stage[0].nodes
        leaf = nodes["is_leaf"].astype(bool)
        trees.append(
            [
                np.where(leaf, -1, nodes["feature_idx"]).tolist(),
                [float(f"{v:.5g}") for v in np.where(leaf, 0, nodes["num_threshold"])],
                nodes["left"].tolist(),
                nodes["right"].tolist(),
                [float(f"{v:.5g}") for v in np.where(leaf, nodes["value"], 0)],
            ]
        )
    return {"trees": trees, "base": float(np.ravel(m._baseline_prediction)[0])}


def judge(j, X):
    if "weights" in j:
        return X @ np.array(j["weights"]) + j["base"]
    out = np.full(len(X), j["base"])
    for feature, cut, left, right, value in j["trees"]:
        feature, cut, left, right, value = map(np.array, (feature, cut, left, right, value))
        at = np.zeros(len(X), int)
        while (feature[at] >= 0).any():
            go = feature[at] >= 0
            at[go] = np.where(X[go, feature[at[go]]] <= cut[at[go]], left[at[go]], right[at[go]])
        out += value[at]
    return out


def balance(family, y, bench):
    """Every family weighs the same, damaged and untouched tables weigh the same, and benchmark tables count ten times."""
    many = collections.Counter(zip(family, y))
    w = np.array([1 / many[f, v] for f, v in zip(family, y)]) * np.where(bench, 10, 1)
    return w / w.mean()


def teach(R, kind, family):
    names = list(R[0]["evidence"])
    X = np.array([[r["evidence"][n] for n in names] for r in R])
    y, use = np.array([bool(r["how"]) for r in R]).astype(int), np.array([r["use"] for r in R])
    bench, F = np.array([r["bench"] for r in R]), np.array([family[r["name"]] for r in R])
    unseen = np.zeros(len(R))
    for a, b in GroupKFold(8).split(X, y, F):  # what the judge says about tables it does not know
        a = a[use[a] == "learn"]
        unseen[b] = judge(learn(kind, X[a], y[a], balance(F[a], y[a], bench[a])), X[b])
    # 10 of 100 untouched tables may get above the limit. Benchmark tables decide, because they are what a model is really trained on
    clean, name = y == 0, pd.Series([r["name"] for r in R])
    of = clean & bench if name[clean & bench].nunique() >= 50 else clean
    weight, order = 1 / name[of].map(name[of].value_counts()).to_numpy(), np.argsort(unseen[of])
    limit = float(unseen[of][order][np.searchsorted(np.cumsum(weight[order]) / weight.sum(), 0.9)])
    if kind == "class":  # and more is asked for where the model knows little: there it was wrong three times as often
        unseen -= cautious(np.array([r["evidence"]["points"] for r in R]))
    clean &= use == "exam"
    print(f"\n{kind}: {len(R)} runs, {len(set(F))} families. Found among unseen tables, benchmark tables | others:")
    print("  untouched     ", *[f"{(unseen[clean & g] > limit).mean():6.0%}" for g in (bench, ~bench)])
    for how, dose in CHECK[kind]:
        at = np.array([(r["how"], r["dose"], r["use"]) == (how, dose, "exam") for r in R])
        print(f"  {how:10}{dose:4.0%}", *[f"{(unseen[at & g] > limit).mean():6.0%}" for g in (bench, ~bench)])
    if kind == "class":  # what the test model knows decides what it can see
        knows = pd.Series({r["name"]: 100 * r["evidence"]["points"] for r in R if r["use"] == "exam" and not r["how"]})
        at = np.array([(r["how"], r["dose"], r["use"]) == ("any", 0.05, "exam") for r in R])
        part = pd.cut(
            name[at].map(knows), [-1, 50, 60, 70, 80, 90, 100], labels=["under 50", "50-60", "60-70", "70-80", "80-90", "over 90"]
        )
        print(
            "  any 5%, by the points of the test model:",
            *[
                f"{k}: {v:.0%} of {n}"
                for k, v, n in pd.Series(unseen[at] > limit)
                .groupby(part.to_numpy(), observed=True)
                .agg(["mean", "size"])
                .loc[part.cat.categories]
                .itertuples()
            ],
            sep="  ",
        )
    everything = use == "learn"
    out = {"names": names, **learn(kind, X[everything], y[everything], balance(F[everything], y[everything], bench[everything]))}
    out["base"] -= limit
    # one row: how likely is this answer wrong, given its doubt and what the judge says about the table?
    at = np.repeat(np.arange(len(R)), [len(r["doubt"]) for r in R])
    A, hit = np.c_[np.concatenate([r["doubt"] for r in R]), (unseen - limit)[at]], np.concatenate([r["hit"] for r in R])
    w = (balance(F, y, bench) / np.maximum(np.bincount(at, minlength=len(R)), 1))[at]
    m = LogisticRegression(C=1e6, max_iter=1000).fit(A, hit, sample_weight=w / w.mean())
    out["row"] = [float(f"{v:.5g}") for v in (*m.coef_[0], m.intercept_[0])]
    said = m.decision_function(A) > 0
    for how, dose in CHECK[kind]:
        found = [i for i, r in enumerate(R) if (r["how"], r["dose"], r["use"]) == (how, dose, "exam") and unseen[i] > limit]
        right, named = np.bincount(at[said], hit[said], len(R))[found], np.bincount(at[said], minlength=len(R))[found]
        print(
            f"  rows pointed at, {how:10}{dose:4.0%}: {np.mean((right / np.maximum(named, 1))[named > 0]):4.0%} of them are wrong, and that is {np.mean(right / np.array([R[i]['wrong'] for i in found])):4.0%} of all wrong ones"
        )
    return out


if __name__ == "__main__":
    tables = load()
    with ProcessPoolExecutor(os.cpu_count()) as pool:
        R = [r for x in pool.map(runs, tables, chunksize=4) for r in x]
    related = families(tables)
    out = {kind: teach([r for r in R if r["kind"] == kind], kind, related) for kind in CHECK}
    to = HERE.parent / "src" / "bloodwork" / "judge.json"
    to.write_text(json.dumps(out, separators=(",", ":")))
    print(f"\n{to}, {to.stat().st_size:,} bytes")
