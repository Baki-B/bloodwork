"""A small forest of random trees, so that a finding can be expressed as points won or lost in an exam.

Extremely randomized trees in plain numpy: all nodes of a level are split at once. On 75 benchmark sets it reaches 60.2
points on average and the random forest of scikit-learn 59.5 (audit/run_forest.py)."""

from __future__ import annotations

import numpy as np
import pandas as pd

BINS = 32
DEPTH = 16
AT_ONCE = 24_000  # rows, counted once for every tree: as many as fit into the fast memory of a processor


def grid(columns, rows):
    """Every column as small whole numbers: numbers by size, categories by how common they are. 0 is blank."""
    X, category = [], []
    for c in columns:
        x = c.scale()
        if x is not None:
            x = x[rows]
            ok = np.isfinite(x)
            u = np.unique(x[ok])
            if len(u) > BINS:
                cuts = np.unique(np.quantile(x[ok], np.linspace(0, 1, BINS + 1)[1:-1]))
            else:
                cuts = (u[:-1] + u[1:]) / 2
            X.append(np.where(ok, np.searchsorted(cuts, x) + 1, 0))
        else:
            code = np.append(np.where(c.disguised, -1, np.arange(c.distinct)), -1)[c.codes[rows]] + 1
            many = np.bincount(code, minlength=c.distinct + 1)
            many[0] = len(rows) + 1
            # equally common ones go in the order of their hash: the order of the file would tell the model where a row stands
            mixed = np.r_[np.uint64(0), pd.util.hash_array(c.texts, categorize=False)]
            place = np.empty(len(many), int)
            place[np.lexsort((mixed, -many))] = np.arange(len(many))
            X.append(np.minimum(place[code], 250))
        category.append(x is None)
    return np.array(X, dtype=np.int16).reshape(len(X), len(rows)), np.array(category, bool)


def votes(X, category, y, classes, lessons, rng):
    """lessons: one mask per tree, the rows it may learn from. Every row gets the votes of the trees that never saw it.

    classes: how many, or 0 when y is a number. Returns (votes, which rows got any)."""
    p, n = X.shape
    K, flat = max(classes, 1), X.ravel()
    tries = int(np.clip(p, 6, 16))
    said, count = np.zeros((n, K)), np.zeros(n)
    batch = max(1, AT_ONCE // max(n, 1))
    for b in range(0, len(lessons), batch):  # the trees of a batch grow together: their roots are the nodes of the first level
        masks = lessons[b : b + batch]
        rows, values = [], []
        for mask in masks:
            L = rng.choice(np.flatnonzero(mask), int(mask.sum()))
            rows.append(L)
            # every class weighs the same, however rare it is
            values.append((len(L) / K / np.maximum(np.bincount(y[L], minlength=K), 1))[y[L]] if classes else y[L])
        L, value = np.concatenate(rows), np.concatenate(values)
        node, nodes, path = np.repeat(np.arange(len(masks)), [len(r) for r in rows]), len(masks), []
        for level in range(DEPTH):  # the rows stay sorted by node
            size = np.bincount(node, minlength=nodes)
            cell = node * K + y[L] if classes else node
            total = np.bincount(cell, value, nodes * K).reshape(nodes, K)
            mass = total.sum(1) if classes else size.astype(float)
            own = (total**2).sum(1) / np.maximum(mass, 1e-9)
            spread = (mass if classes else np.bincount(node, value**2, nodes)) - own
            open_ = (size >= 4) & (spread > 1e-9)
            best, feature, cut = np.full(nodes, 1e-9), np.zeros(nodes, int), np.zeros(nodes, int)
            if level < DEPTH - 1 and open_.any():
                first = np.cumsum(size) - size
                for _ in range(tries):
                    f = rng.integers(0, p, nodes)
                    c = flat[
                        f * n + L[np.minimum(first + (rng.random(nodes) * size).astype(int), len(L) - 1)]
                    ]  # a random row of every node gives the cut
                    x, at, named = flat[np.repeat(f * n, size) + L], np.repeat(c, size), category[f]
                    left = x <= at
                    if named.any():
                        left = np.where(np.repeat(named, size), x == at, left)
                    few = np.bincount(node, left, nodes)
                    there = np.bincount(cell, value * left, nodes * K).reshape(nodes, K)
                    weight = there.sum(1) if classes else few
                    gain = (
                        (there**2).sum(1) / np.maximum(weight, 1e-9) + ((total - there) ** 2).sum(1) / np.maximum(mass - weight, 1e-9) - own
                    )
                    better = open_ & (few >= 2) & (size - few >= 2) & (gain > best + 1e-12)
                    best[better], feature[better], cut[better] = gain[better], f[better], c[better]
            split = best > 1e-9
            path.append((split, feature, cut, total / np.maximum(mass, 1e-9)[:, None]))
            if not split.any():
                break
            go = np.repeat(split, size)
            L, value = L[go], value[go]
            node, nodes = _down(flat, n, category, node[go], L, split, feature, cut), int(split.sum() * 2)
            order = np.argsort(node.astype(np.uint16) if nodes < 65536 else node, kind="stable")
            L, node, value = L[order], node[order], value[order]
        asked = [np.flatnonzero(~mask) for mask in masks]
        R, node = np.concatenate(asked), np.repeat(np.arange(len(masks)), [len(r) for r in asked])
        for split, feature, cut, answer in path:
            stop = ~split[node]
            for k in range(K):
                said[:, k] += np.bincount(R[stop], answer[node[stop], k], n)
            count += np.bincount(R[stop], minlength=n)
            R, node = R[~stop], node[~stop]
            if not len(R):
                break
            node = _down(flat, n, category, node, R, split, feature, cut)
    return said / np.maximum(count, 1)[:, None], count > 0


def _down(flat, n, category, node, rows, split, feature, cut):
    child = np.cumsum(split) * 2 - 2
    f = feature[node]
    x = flat[f * n + rows]
    return child[node] + np.where(category[f], x != cut[node], x > cut[node])


def points(said, seen, y, classes):
    """0 is guessing, 100 is knowing."""
    y, said = y[seen], said[seen]
    if classes:
        many = np.bincount(y, minlength=classes)
        there = many > 0
        k = there.sum()
        if k < 2:
            return 0.0
        right = np.bincount(y, weights=said.argmax(1) == y, minlength=classes)[there] / many[there]
        score = (right.mean() - 1 / k) / (1 - 1 / k)
    else:
        rest = ((y - y.mean()) ** 2).sum()
        score = 1 - ((y - said[:, 0]) ** 2).sum() / rest if rest > 0 else 0.0
    return float(np.clip(score, 0, 1) * 100)
