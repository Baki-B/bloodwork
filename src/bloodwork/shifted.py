"""Rows in which a cell is missing or one too many, so that all the following ones stand under the wrong name."""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

from .dates import STYLES

FEW = 60  # so many rows are looked at


def shifted_rows(s):
    """Returns (row, first column, how far to the right its cells belong) for every such row. Three cells at least have to look out of
    place where they are, and all of them at home where they would go. One is enough in a row that has fewer cells than the others."""
    if not 4 <= len(s.columns) <= 500 or s.n < 30 and not s.short:
        return []
    homes = [_home(c) for c in s.columns]
    odd = np.zeros(s.n, np.int32)
    for c, (_, home) in zip(s.columns, homes):
        if home is not None and not home.all():
            odd += np.append(~home, False)[c.codes]
    rows = np.flatnonzero(odd >= 3)
    rows = [int(r) for r in rows[np.argsort(-odd[rows], kind="stable")] if r not in s.short]
    return sorted(x for r in [*s.short, *rows][:FEW] if (x := _shift(s, r, homes)))


def _home(c):
    """(what the column holds, for each of its values: does it look like the others?)"""
    if c.typed:
        return "number", None
    if c.is_number:
        return "number", np.isfinite(c.values) | c.disguised
    if c.dates:
        return "date", np.isfinite(c.dates.when) | c.disguised
    often = c.counts >= 2
    if c.filled and c.counts[often].sum() >= 0.9 * c.filled:
        return "word", often | c.disguised
    lone = np.isfinite(c.values)  # a number among the titles
    return "text", ~lone if c.counts[lone].sum() <= 0.02 * c.filled else None


def _fits(c, kind, text, own):
    """1 for a cell that would be at home in this column, 0.5 where the column cannot say, and 0. own: what the row has there now."""
    if kind == "number":
        return bool(re.fullmatch(r"\s*-?\d*\.?\d+(?:e[-+]?\d+)?\s*", text, re.I)) or bool(c.written) and _known(c, text, own)
    if kind == "date":
        return any(style.match(text) for style in STYLES.values())
    return _known(c, text, own) if kind == "word" else 0.5 * (not re.fullmatch(r"[\s\d.,-]+", text))


def _known(c, text, own):
    """Does another row have this text in this column?"""
    return text in c.texts and (text != own or c.counts[np.flatnonzero(c.texts == text)[0]] > 1)


def _shift(s, row, homes):
    at = [c.codes[row] for c in s.columns]
    cells = [str(c.text(i)) if i >= 0 else None for c, i in zip(s.columns, at)]
    now = np.array([i >= 0 and home is not None and not home[i] for i, (_, home) in zip(at, homes)])
    n, found, lost = len(cells), {}, len(cells) - s.short.get(row, len(cells))
    if lost > 3 or not lost and now.sum() < 0.4 * sum(x is not None for x in cells):
        return None
    for by in (lost,) if lost else (1, -1, 2, -2):
        good = np.ones(n)  # a blank is at home everywhere
        for j, text in enumerate(cells):
            if text is not None:
                good[j] = _fits(s.columns[j + by], homes[j + by][0], text, cells[j + by]) if 0 <= j + by < n else 0
        there = np.array([x is not None for x in cells])
        for first in range(max(0, -by), n - 1):
            cost = now[:first].sum() + (good[first:] == 0).sum() + (there[first + by : first].sum() if by < 0 else 0)
            found[first, by] = cost, (good[first:][there[first:]] == 1).sum(), there[first:].sum()
    (first, by), (cost, sure, moved) = min(found.items(), key=lambda x: x[1][0])
    if any(x[0] == cost and (k != by or there[first:i].any()) for (i, k), x in found.items() if (i, k) != (first, by)):
        return None  # among columns of the same kind nobody can say where the cell is missing
    least = 1 if lost else 3
    return (row, first, by) if now.sum() - cost >= least and cost <= 0.1 * moved and sure >= max(least, 0.6 * moved) else None


def straighten(frame, columns, shifted):
    """The table with every cell under its own name."""
    out = frame.copy()
    for i, c in enumerate(columns):
        new = {}
        for row, first, by in shifted:
            if i >= min(first, first + by):
                j = i - by
                code = columns[j].codes[row] if first <= j < len(columns) else -1
                new[row] = columns[j].text(code) if code >= 0 else None
        if new:
            values = out.iloc[:, i].astype(object).to_numpy(copy=True)
            for row, text in new.items():
                values[row] = np.nan if text is None else float(text) if c.typed else text
            out.isetitem(i, pd.Series(values, index=out.index).infer_objects())
    return out
