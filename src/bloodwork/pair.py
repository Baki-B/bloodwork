"""Tests on two files: the one a model learns from and the one it is examined on. known: what the tests before found."""

from __future__ import annotations

import numpy as np

from .answer import dates_of
from .forest import grid, points, votes
from .names import is_naming
from .sample import Column, Sample
from .table import by_coincidence, share, unlikely


def _common(s: Sample, other: Sample, target=None):
    return [c for c in s.columns if c.name in other.by_name and c.name != target]


def shared_rows(s, other, target=None, known=None):
    cols = [c for c in _common(s, other, target) if not c.is_label]
    if len(cols) < 2:
        return None
    answered = target in other.by_name and other.by_name[target].filled > 0.5 * other.n
    if answered:  # copies have the same answer too, look-alikes need not
        cols.append(s.by_name[target])
    a, b = s.parts(cols), other.parts([other.by_name[c.name] for c in cols])
    parts = [np.concatenate(x) for x in zip(a, b)]

    def equal(keys):
        left, m = np.unique(keys[: s.n], return_counts=True)
        right, k = np.unique(keys[s.n :], return_counts=True)
        _, i, j = np.intersect1d(left, right, assume_unique=True, return_indices=True)
        return float((m[i].astype(float) * k[j]).sum())

    keys = np.zeros(s.n + other.n, np.uint64)
    with np.errstate(over="ignore"):
        for p in parts:
            keys += p
    seen = np.isin(keys[s.n :], keys[: s.n])
    k = int(seen.sum())
    details = {"rows": k, "copies": False, "answered": answered, "at": [int(i) for i in np.flatnonzero(seen)[:6]]}
    if k:
        exact, expected = by_coincidence(parts, [equal(p) / (s.n * other.n) for p in parts], equal)
        details |= {"copies": unlikely(exact, expected), "explained": min(1.0, expected / exact)}
    return share(k, other.n), details


def new_categories(s, other, target=None, known=None):
    found, cells, new = [], 0, 0
    for c in _common(s, other):
        o = other.by_name[c.name]
        if c.is_number or c.dates or c.texts is None or o.texts is None or o.is_number or c.distinct > 0.5 * c.filled:
            continue
        known = {t.strip() for t in c.texts}
        fresh = np.fromiter((t.strip() not in known for t in o.texts), bool, len(o.texts))
        cells += o.filled
        k = int(o.counts[fresh].sum())
        if k:
            new += k
            found.append([c.name, str(o.texts[fresh][np.argmax(o.counts[fresh])]), k])
    if not cells:
        return None
    found.sort(key=lambda f: -f[2])
    return share(new, cells), {"columns": found}


def drift(s, other, target=None, known=None):
    """The biggest difference between the two files in one column, minus what chance alone would give."""
    found = []
    for c in _common(s, other):
        o = other.by_name[c.name]
        if c.is_row_number:
            continue
        gap = abs(c.missing / c.n - o.missing / o.n)
        both = (c.missing + o.missing) / (c.n + o.n)
        gap -= 2.6 * np.sqrt(both * (1 - both) * (1 / c.n + 1 / o.n))
        if gap > 0:
            found.append([c.name, float(gap), "blank", c.missing / c.n, o.missing / o.n])
        if min(c.filled, o.filled) < 30 or c.is_label or o.is_label or c.is_whole and is_naming(c.name):
            continue  # other customers have other numbers
        noise = 1.63 * np.sqrt((c.filled + o.filled) / (c.filled * o.filled))
        if c.is_number and o.is_number:
            a, b = (np.sort(x[np.isfinite(x)]) for x in (c.numbers(), o.numbers()))
            if not len(a) or not len(b):
                continue
            at = np.unique(np.concatenate([a, b]))
            d = np.abs(np.searchsorted(a, at, side="right") / len(a) - np.searchsorted(b, at, side="right") / len(b)).max()
            found.append([c.name, float(max(0, d - noise)), "number", float(np.median(a)), float(np.median(b))])
        elif not c.is_number and not o.is_number and c.texts is not None and o.texts is not None and c.distinct <= 50:
            p = {t.strip(): k / c.filled for t, k in zip(c.texts, c.counts)}
            q = {t.strip(): k / o.filled for t, k in zip(o.texts, o.counts)}
            d = sum(abs(p.get(x, 0) - q.get(x, 0)) for x in {*p, *q}) / 2
            most = max({*p, *q}, key=lambda x: abs(p.get(x, 0) - q.get(x, 0)))
            found.append([c.name, float(max(0, d - noise * max(1, np.sqrt(c.distinct / 4)))), most, p.get(most, 0), q.get(most, 0)])
    if not found:
        return None
    found.sort(key=lambda f: -f[1])
    return found[0][1], {"columns": found[:5], "moved": list(dict.fromkeys(f[0] for f in found if f[1] > 0.1))}


def unmatched_columns(s, other, target=None, known=None):
    """A column the exam does not have cannot be used. A number in one file and a word in the other cannot be compared."""
    found = [[c.name, "missing", ""] for c in s.columns if c.name not in other.by_name and c.name != target]
    found += [[c.name, "extra", ""] for c in other.columns if c.name not in s.by_name]
    for c in _common(s, other):
        o = other.by_name[c.name]
        if c.filled and o.filled and c.is_number != o.is_number:
            word = o if c.is_number else c
            i = int(np.argmax(np.where(np.isfinite(word.values), 0, word.counts)))
            found.append([c.name, "type", str(word.text(i))])
    return len(found), {"columns": found}


def shared_groups(s, other, target=None, known=None):
    """The same patients in both files. Asked only where the answer tests have shown that rows of one patient belong together."""
    value, d = known.get("same_group") or (0, {})
    if value < 10 or d["column"] not in other.by_name:
        return None
    a, b = s.by_name[d["column"]], other.by_name[d["column"]]
    met = np.isin(b.keys(), a.keys()[a.codes >= 0]) & (b.codes >= 0)
    return share(met.sum(), other.n), {"column": a.name, "rows": int(met.sum()), "loss": value, "met": d["met"], "new": d["new"]}


def time_overlap(s, other, target=None, known=None):
    """The answer drifts with the date, and the training file holds days that come after the days the model is asked about."""
    value, d = known.get("time_order") or (0, {})
    if value < 10 or d["column"] not in other.by_name:
        return None
    a, b = dates_of(s.by_name[d["column"]]), dates_of(other.by_name[d["column"]])
    if a is None or b is None or not np.isfinite(b).any():
        return None
    return share((a > np.nanmedian(b)).sum(), np.isfinite(a).sum()), {
        "column": d["column"],
        "loss": value,
        "mixed": d["mixed"],
        "later": d["later"],
    }


class _Both:
    """A column of the two files, one below the other, as far as the test model needs to know it."""

    def __init__(self, a: Column, b: Column):
        x, y = a.scale(), b.scale()
        self.number = None if x is None else np.r_[x, y]
        if x is None:
            words = [np.array([t.strip() for t in c.texts], dtype=object) for c in (a, b)]
            place = {t: i for i, t in enumerate(dict.fromkeys(np.concatenate(words)))}
            self.texts, self.distinct = np.array(list(place), dtype=object), len(place)
            self.disguised = np.zeros(self.distinct, bool)
            self.codes = np.concatenate([np.append([place[t] for t in w], -1)[c.codes] for w, c in zip(words, (a, b))]).astype(int)

    def scale(self):
        return self.number


def told_apart(s, other, target=None, known=None):
    """Can the test model tell from which file a row comes, even without the columns that moved? Many small shifts add up."""
    late = (known.get("time_order") or (0, {"column": None}))[1]["column"]
    moved = (known.get("drift") or (0, {"moved": []}))[1]["moved"]
    cols = []
    for c in _common(s, other, target):
        o = other.by_name[c.name]
        if c.name in moved:
            continue
        same = c.is_number == o.is_number and bool(c.dates) == bool(o.dates)
        if (
            same
            and c.filled
            and o.filled
            and not (c.is_label or o.is_label or c.dates or c.name == late or c.is_row_number or o.is_row_number)
        ):
            cols.append(_Both(c, o))
    most = 1500
    if not cols or min(s.n, other.n) < 50:
        return None
    rng = np.random.default_rng(5)
    a, b = (np.sort(rng.choice(k, min(k, most), replace=False)) for k in (s.n, other.n))
    rows, y = np.r_[a, s.n + b], np.r_[np.zeros(len(a), int), np.ones(len(b), int)]
    X, category = grid(cols[:80], rows)
    said, seen = votes(X, category, y, 2, [rng.random(len(rows)) < 0.65 for _ in range(40)], rng)
    noise = 50 * np.sqrt(1 / len(a) + 1 / len(b))
    return points(said, seen, y, 2), {"limit": float(max(10, 3.3 * noise)), "without": moved}


PAIR = [shared_rows, shared_groups, time_overlap, new_categories, drift, told_apart, unmatched_columns]
