"""Finds answers that were written down wrong. The test model answers every row without having seen it, and where the file says
something else, either the row is unusual or the answer is wrong.

A few such rows are found in every table. What tells a damaged table from a natural one was learnt from public tables that were
damaged on purpose (tools/build_judge.py). judge.json holds what came out of it."""

from __future__ import annotations

import json
from functools import lru_cache
from importlib.resources import files

import numpy as np

from .forest import points


@lru_cache
def learnt():
    return json.loads(files("bloodwork").joinpath("judge.json").read_text())


def class_doubt(said, y):
    """How far is the model from the answer in the file? 1 is sure of another answer, -1 is sure of this one."""
    at = np.arange(len(y))
    other = said.copy()
    other[at, y] = -1
    return other.max(1) - said[at, y]


def class_evidence(said, y, k):
    """What the judge looks at when the answer is a class."""
    n, doubt, many = len(y), class_doubt(said, y), np.bincount(y, minlength=k)
    top, guess = said.max(1), said.argmax(1)
    wrong, half = guess != y, 0.5 / n
    sure = np.argsort(-top, kind="stable")  # the rows that the model finds easiest come first
    pairs = np.zeros((k, k))
    np.add.at(pairs, (y[doubt >= 0.5], guess[doubt >= 0.5]), 1)
    natural = said * many  # the model counts every class the same. Here each is as common as in the table
    natural = natural / np.maximum(natural.sum(1, keepdims=True), 1e-9)
    return {
        **{f"doubt {t}": np.log((doubt >= t).mean() + half) for t in (0, 0.6, 0.7, 0.8)},
        **{f"easy {q}": np.log(wrong[sure[: max(20, int(n * q))]].mean() + half / q) for q in (0.1, 0.2, 0.3)},
        "pair": np.log(pairs.max() / n + half),  # one answer written down as one other
        "calm": (1 - top).mean() - wrong.mean(),  # a model is more modest than it has to be, unless its lessons were wrong
        "points": points(said, np.ones(n, bool), y, k) / 100,
        "rows": np.log(n),
        **_heap("", said, y, many),
        **_heap("natural ", natural, y, many),
        "unsure": _unsure(top, guess, wrong),
    }


def _heap(name, said, y, many):
    """Unusual rows fade out: the less a model believes an answer, the fewer rows have it. Wrong answers heap up where it does not
    believe them at all. Counted over all rows, and in the class where it shows most."""
    own = said[np.arange(len(y)), y]
    end, before = (np.bincount(y[at], minlength=len(many)) for at in (own <= 0.1, (own > 0.1) & (own <= 0.5)))
    each = np.log((end + 1) / (before + 1))[many >= 20]
    return {name + "heap": np.log((end.sum() + 1) / (before.sum() + 1)), name + "heap of a class": each.max() if len(each) else 0.0}


def _unsure(top, guess, wrong):
    """Where do model and file disagree? 1 is only where the model is least sure, as nature has it. 0.5 is anywhere, as wrong answers have it."""
    if not wrong.any():
        return 0.5
    order = np.lexsort((-top, guess))
    first = np.flatnonzero(np.r_[True, np.diff(guess[order]) != 0])
    size = np.diff(np.r_[first, len(order)])
    place = np.empty(len(order))
    place[order] = (np.arange(len(order)) - np.repeat(first, size) + 1) / np.repeat(size, size)
    return place[wrong].mean()


def number_evidence(said, y):
    """The same for numbers. Both are ranks: 0 is the lowest answer of all, 1 the highest."""
    off = np.abs(y - said)
    return {
        **{f"off {t}": np.log((off >= t).mean() + 0.5 / len(y)) for t in (0.5, 0.6, 0.8)},
        "most": off.max(),
        "usual": np.quantile(off, 0.9),
    }


def cautious(points):
    """Where the model knows little, unusual rows look like wrong answers. Below 75 points it takes more evidence, below 60 the most."""
    return 0.4 * np.clip((0.75 - points) / 0.15, 0, 1)


def score(evidence, kind):
    """Above 0 there are more wrong answers in the table than nature explains. 8 of 100 untouched public tables get there."""
    j = learnt()[kind]
    x = np.array([evidence[name] for name in j["names"]])
    if "weights" in j:
        return float(x @ np.array(j["weights"]) + j["base"])
    out = j["base"] - cautious(evidence["points"])
    for feature, cut, left, right, value in j["trees"]:
        i = 0
        while feature[i] >= 0:
            i = left[i] if x[feature[i]] <= cut[i] else right[i]
        out += value[i]
    return float(out)


def pointed(doubt, total, kind):
    """The rows whose answer is more likely wrong than right, given the state of the whole table. The worst come first."""
    a, b, c = learnt()[kind]["row"]
    order = np.argsort(-doubt, kind="stable")
    return order[a * doubt[order] + b * total + c > 0]
